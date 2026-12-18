"""Celery tasks. Job state lives in PostgreSQL (`processing_jobs`, `summaries`,
`stored_files`), not in Celery results."""

import uuid
from datetime import UTC, datetime

from celery.signals import worker_ready
from sqlalchemy import select

from app.ai.base import AINotConfigured, AIProviderError
from app.ai.factory import get_ai_provider, get_embedding_provider
from app.core.config import get_settings
from app.core.database import SessionLocal
from app.models.course import StoredFile
from app.models.enums import ExtractionStatus, SummaryStatus
from app.services.embeddings import run_embeddings
from app.services.extraction import run_extraction
from app.services.locks import get_locks
from app.services.summaries import fail_summary, run_summary
from app.storage.factory import get_storage
from app.workers.celery_app import celery_app

PROVIDER_ATTEMPTS = 3  # retryable provider errors (rate limit, 5xx, timeout)
WAIT_SECONDS = 5  # another worker holds the lock for the same output


@celery_app.task(name="system.ping")
def ping() -> dict:
    """Proves a worker is consuming the queue."""
    return {"pong": True, "at": datetime.now(UTC).isoformat()}


@celery_app.task(name="pdf.extract")  # routed to the "pdf" queue by task_routes
def extract_stored_file(stored_file_id: str) -> str:
    """Extract one stored PDF (text layer, OCR, structure, chunks). Idempotent."""
    settings = get_settings()
    outcome = run_extraction(
        SessionLocal,
        get_storage(settings),
        uuid.UUID(stored_file_id),
        stale_minutes=settings.pdf_stale_minutes,
        batch_pages=settings.pdf_batch_pages,
    )
    if outcome == "done":
        embed_stored_file.delay(stored_file_id)
    return outcome


@celery_app.task(name="pdf.embed")  # CPU work: same "pdf" queue as extraction
def embed_stored_file(stored_file_id: str) -> str:
    """Compute BGE-M3 embeddings for every passage of one stored file. Idempotent."""
    return run_embeddings(SessionLocal, get_embedding_provider(), uuid.UUID(stored_file_id))


@celery_app.task(name="pdf.embed_backlog")
def embed_backlog() -> int:
    """Queue embeddings for extracted files that have none yet (older files, lost tasks)."""
    with SessionLocal() as db:
        ids = db.scalars(
            select(StoredFile.id).where(
                StoredFile.extraction_status == ExtractionStatus.DONE,
                StoredFile.embedding_status == ExtractionStatus.PENDING,
            )
        ).all()
    for stored_file_id in ids:
        embed_stored_file.delay(str(stored_file_id))
    return len(ids)


@worker_ready.connect
def _catch_up(sender=None, **_kwargs) -> None:
    # Only a worker that consumes the "pdf" queue does this, once at startup.
    queues = {q.name for q in getattr(sender.app.amqp, "queues", {}).values()} if sender else set()
    if not queues or "pdf" in queues:
        embed_backlog.delay()
    if not queues or "ai" in queues:
        ai_backlog.delay()
    if not queues or "render" in queues:
        export_backlog.delay()


@celery_app.task(name="ai.backlog")
def ai_backlog() -> int:
    """Re-queue generations left pending or running by a worker that stopped.

    A retry scheduled with a countdown lives in the stopped worker until Redis
    re-delivers it (hours later). Running twice is harmless: each task claims its row
    and holds a lock per cache key, so the second one returns "skipped" or "wait".
    """
    from app.models.learning import Summary, TutorTurn

    # "running" may still be running on another worker: it is taken over only once
    # stale (20 min without finishing), so that check is scheduled 21 min from now.
    delays = {SummaryStatus.PENDING: 0, SummaryStatus.RUNNING: 21 * 60}
    with SessionLocal() as db:
        summaries = db.execute(
            select(Summary.id, Summary.status).where(Summary.status.in_(delays))
        ).all()
        visuals = db.execute(
            select(Summary.id, Summary.visuals_status).where(Summary.visuals_status.in_(delays))
        ).all()
        revision = db.execute(
            select(Summary.id, Summary.revision_status).where(Summary.revision_status.in_(delays))
        ).all()
        tutor = db.execute(
            select(TutorTurn.id, TutorTurn.status).where(TutorTurn.status.in_(delays))
        ).all()
    for sid, state in summaries:
        generate_summary.apply_async(args=[str(sid)], countdown=delays[state])
    for sid, state in visuals:
        generate_visuals.apply_async(args=[str(sid)], countdown=delays[state])
    for sid, state in revision:
        generate_revision.apply_async(args=[str(sid)], countdown=delays[state])
    for tid, state in tutor:
        answer_tutor.apply_async(args=[str(tid)], countdown=min(delays[state], 11 * 60))
    return len(summaries) + len(visuals) + len(revision) + len(tutor)


@celery_app.task(name="ai.summary", bind=True, max_retries=400)
def generate_summary(self, summary_id: str, provider_attempt: int = 1) -> str:
    settings = get_settings()
    sid = uuid.UUID(summary_id)
    try:
        provider = get_ai_provider(settings)
    except AINotConfigured:
        with SessionLocal() as db:
            fail_summary(db, sid, "ai_not_configured")
        return "failed:ai_not_configured"
    try:
        outcome = run_summary(
            SessionLocal,
            provider,
            get_locks(),
            sid,
            settings=settings,
            final_attempt=provider_attempt >= PROVIDER_ATTEMPTS,
        )
    except AIProviderError as exc:
        raise self.retry(
            kwargs={"summary_id": summary_id, "provider_attempt": provider_attempt + 1},
            countdown=30 * 2 ** (provider_attempt - 1),  # 30 s, then 60 s
            exc=exc,
        ) from exc
    if outcome == "wait":
        raise self.retry(
            kwargs={"summary_id": summary_id, "provider_attempt": provider_attempt},
            countdown=WAIT_SECONDS,
        )
    return outcome


@celery_app.task(name="ai.visuals", bind=True, max_retries=400)
def generate_visuals(self, summary_id: str, provider_attempt: int = 1) -> str:
    """Diagrams + mind map. Runs where Chromium is installed (Mermaid compilation)."""
    from app.render.mermaid import get_mermaid_validator
    from app.services.visuals import fail_visuals, run_visuals

    settings = get_settings()
    sid = uuid.UUID(summary_id)
    try:
        provider = get_ai_provider(settings)
    except AINotConfigured:
        with SessionLocal() as db:
            fail_visuals(db, sid, "ai_not_configured")
        return "failed:ai_not_configured"
    try:
        outcome = run_visuals(
            SessionLocal,
            provider,
            get_mermaid_validator(),
            get_locks(),
            sid,
            settings=settings,
            final_attempt=provider_attempt >= PROVIDER_ATTEMPTS,
        )
    except AIProviderError as exc:
        raise self.retry(
            kwargs={"summary_id": summary_id, "provider_attempt": provider_attempt + 1},
            countdown=30 * 2 ** (provider_attempt - 1),
            exc=exc,
        ) from exc
    if outcome == "wait":
        raise self.retry(
            kwargs={"summary_id": summary_id, "provider_attempt": provider_attempt},
            countdown=WAIT_SECONDS,
        )
    return outcome


@celery_app.task(name="ai.revision", bind=True, max_retries=400)
def generate_revision(self, summary_id: str, provider_attempt: int = 1) -> str:
    """Quiz + flashcards from a validated summary."""
    from app.services.revision import fail_revision, run_revision

    settings = get_settings()
    sid = uuid.UUID(summary_id)
    try:
        provider = get_ai_provider(settings)
    except AINotConfigured:
        with SessionLocal() as db:
            fail_revision(db, sid, "ai_not_configured")
        return "failed:ai_not_configured"
    try:
        outcome = run_revision(
            SessionLocal,
            provider,
            get_locks(),
            sid,
            settings=settings,
            final_attempt=provider_attempt >= PROVIDER_ATTEMPTS,
        )
    except AIProviderError as exc:
        raise self.retry(
            kwargs={"summary_id": summary_id, "provider_attempt": provider_attempt + 1},
            countdown=30 * 2 ** (provider_attempt - 1),
            exc=exc,
        ) from exc
    if outcome == "wait":
        raise self.retry(
            kwargs={"summary_id": summary_id, "provider_attempt": provider_attempt},
            countdown=WAIT_SECONDS,
        )
    return outcome


@celery_app.task(name="revision.fit_schedule")  # "default" queue, no provider call
def fit_schedule(user_id: str) -> str:
    """Fit the FSRS parameters to one student's own reviews. Skips if not due any more."""
    from app.services.schedule import run_fit

    return run_fit(SessionLocal, uuid.UUID(user_id), datetime.now(UTC))


@celery_app.task(name="ai.tutor", bind=True, max_retries=400)
def answer_tutor(self, turn_id: str, provider_attempt: int = 1) -> str:
    """One tutor answer: search the course (BGE-M3), one AI call, checked citations."""
    from app.services.tutor import fail_turn, run_turn

    settings = get_settings()
    tid = uuid.UUID(turn_id)
    try:
        provider = get_ai_provider(settings)
    except AINotConfigured:
        with SessionLocal() as db:
            fail_turn(db, tid, "ai_not_configured")
        return "failed:ai_not_configured"
    try:
        return run_turn(
            SessionLocal,
            provider,
            get_embedding_provider(settings),
            tid,
            settings=settings,
            final_attempt=provider_attempt >= PROVIDER_ATTEMPTS,
        )
    except AIProviderError as exc:
        raise self.retry(
            kwargs={"turn_id": turn_id, "provider_attempt": provider_attempt + 1},
            countdown=15 * 2 ** (provider_attempt - 1),  # 15 s, then 30 s: someone is waiting
            exc=exc,
        ) from exc


@celery_app.task(name="render.export_pdf")
def export_pdf(export_id: str) -> str:
    """Print a summary to PDF in Chromium (worker with Playwright installed)."""
    from app.render.export_pdf import render_pdf
    from app.services.exports import run_export

    return run_export(SessionLocal, get_storage(get_settings()), render_pdf, uuid.UUID(export_id))


@celery_app.task(name="render.export_backlog")
def export_backlog() -> int:
    """Re-queue exports left queued by a worker that stopped (running ones fail on reload)."""
    from app.models.enums import JobStatus
    from app.models.learning import SummaryExport

    with SessionLocal() as db:
        ids = db.scalars(
            select(SummaryExport.id).where(SummaryExport.status == JobStatus.QUEUED)
        ).all()
    for export_id in ids:
        export_pdf.delay(str(export_id))
    return len(ids)
