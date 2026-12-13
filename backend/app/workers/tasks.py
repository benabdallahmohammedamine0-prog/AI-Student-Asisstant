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
from app.models.enums import ExtractionStatus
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
