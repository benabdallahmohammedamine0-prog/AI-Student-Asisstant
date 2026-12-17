"""AI summaries (spec §4.5, §6): request, shared cache, generation, edits, reports.

Flow: the API checks access, consent and quota, then either serves the shared cache
at once (no AI call) or creates a pending summary for the Celery "ai" queue.
`run_summary` (the task body) holds a lock per cache key, so 30 students asking for
the same course with the same settings trigger one AI call.
"""

import copy
import uuid
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from decimal import Decimal

from sqlalchemy import func, or_, select, update
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.orm import Session, selectinload, sessionmaker

from app.ai import summary as spec
from app.ai.base import AIProvider, AIProviderError
from app.ai.cache import generation_cache_key
from app.ai.factory import ai_is_configured, ai_model_name
from app.core.config import Settings
from app.models.course import Document, DocumentChunk, DocumentPage, StoredFile
from app.models.enums import (
    DocumentStatus,
    ExtractionStatus,
    SummaryLength,
    SummaryLevel,
    SummaryMode,
    SummaryStatus,
)
from app.models.learning import Summary, TutorTurn
from app.models.operations import AIGenerationCache, AIUsageLog, ContentReport
from app.models.user import User
from app.services.documents import NotFound
from app.services.locks import Locks
from app.storage.base import StorageProvider

LOCK_TTL_SECONDS = 15 * 60
STALE_AFTER = timedelta(minutes=20)


class SummaryRefused(Exception):
    """A request the API answers with an error code (status chosen by the route)."""

    def __init__(self, code: str) -> None:
        super().__init__(code)
        self.code = code


@dataclass(frozen=True)
class SummaryParams:
    language: str
    level: SummaryLevel
    length: SummaryLength


def _now() -> datetime:
    return datetime.now(UTC)


# --- status and quota ---------------------------------------------------------------


def _start_of_day() -> datetime:
    now = _now()
    return now.replace(hour=0, minute=0, second=0, microsecond=0)


def generations_used_today(db: Session, user_id: uuid.UUID) -> int:
    """Real AI calls today (from ai_usage_logs) plus the ones still running."""
    logged = db.scalar(
        select(func.count())
        .select_from(AIUsageLog)
        .where(
            AIUsageLog.user_id == user_id,
            AIUsageLog.cache_hit.is_(False),
            AIUsageLog.created_at >= _start_of_day(),
            # Repairing a diagram that does not compile is our problem, not the student's.
            AIUsageLog.task != "visuals_repair",
        )
    )
    running = [SummaryStatus.PENDING, SummaryStatus.RUNNING]
    in_flight = db.scalar(
        select(func.count())
        .select_from(Summary)
        .where(Summary.user_id == user_id, Summary.status.in_(running))
    )
    visuals_in_flight = db.scalar(
        select(func.count())
        .select_from(Summary)
        .where(Summary.user_id == user_id, Summary.visuals_status.in_(running))
    )
    revision_in_flight = db.scalar(
        select(func.count())
        .select_from(Summary)
        .where(Summary.user_id == user_id, Summary.revision_status.in_(running))
    )
    tutor_in_flight = db.scalar(
        select(func.count())
        .select_from(TutorTurn)
        .where(TutorTurn.user_id == user_id, TutorTurn.status.in_(running))
    )
    return (
        int(logged or 0)
        + int(in_flight or 0)
        + int(visuals_in_flight or 0)
        + int(revision_in_flight or 0)
        + int(tutor_in_flight or 0)
    )


def ai_status(db: Session, user: User, settings: Settings) -> dict:
    provider, model = ai_model_name(settings)
    return {
        "configured": ai_is_configured(settings),
        "provider": provider,
        "model": model,
        "is_mock": provider == "mock",
        "may_use_data": settings.ai_provider_may_use_data,
        "daily_limit": settings.ai_daily_generations_per_user,
        "used_today": generations_used_today(db, user.id),
    }


# --- request ------------------------------------------------------------------------


def cache_key_for(stored: StoredFile, params: SummaryParams, settings: Settings) -> str:
    _, model = ai_model_name(settings)
    return generation_cache_key(
        file_sha256=stored.sha256,
        task=spec.TASK,
        parameters={
            "language": params.language,
            "level": params.level.value,
            "length": params.length.value,
            # New extraction code may change passages, so it is part of the key.
            "extractor": stored.extractor_version or "",
        },
        prompt_version=spec.PROMPT_VERSION,
        model=model,
    )


def _log_usage(
    db: Session,
    *,
    user_id: uuid.UUID | None,
    provider: str,
    model: str,
    input_tokens: int = 0,
    output_tokens: int = 0,
    latency_ms: int = 0,
    cache_hit: bool,
    settings: Settings,
    task: str = spec.TASK,
) -> None:
    cost = (
        Decimal(str(settings.ai_input_usd_per_mtok)) * input_tokens
        + Decimal(str(settings.ai_output_usd_per_mtok)) * output_tokens
    ) / Decimal(1_000_000)
    db.add(
        AIUsageLog(
            user_id=user_id,
            task=task,
            provider=provider,
            model=model,
            input_tokens=input_tokens,
            output_tokens=output_tokens,
            latency_ms=latency_ms,
            estimated_cost_usd=cost.quantize(Decimal("0.000001")),
            cache_hit=cache_hit,
        )
    )


def _fill_from_cache(summary: Summary, cached: AIGenerationCache) -> None:
    summary.content = copy.deepcopy(cached.output)
    summary.status = SummaryStatus.DONE
    summary.from_cache = True
    summary.provider = cached.provider
    summary.model = cached.model
    summary.error_code = None
    summary.finished_at = _now()


def request_summary(
    db: Session,
    user: User,
    document_id: uuid.UUID,
    params: SummaryParams,
    *,
    accept_data_use: bool,
    settings: Settings,
) -> tuple[Summary, bool]:
    """Returns (summary, needs_task). Raises NotFound or SummaryRefused."""
    document = db.scalar(
        select(Document)
        .where(Document.id == document_id, Document.user_id == user.id)
        .options(selectinload(Document.stored_file))
    )
    if document is None:
        raise NotFound
    if document.status != DocumentStatus.READY:
        raise SummaryRefused("document_not_ready")
    if not ai_is_configured(settings):
        raise SummaryRefused("ai_not_configured")
    if settings.ai_provider_may_use_data and not accept_data_use:
        raise SummaryRefused("consent_required")

    key = cache_key_for(document.stored_file, params, settings)
    existing = db.scalar(
        select(Summary).where(
            Summary.document_id == document.id,
            Summary.user_id == user.id,
            Summary.cache_key == key,
            Summary.status != SummaryStatus.FAILED,
        )
    )
    if existing is not None:  # same settings already asked: no duplicate, no new call
        return existing, False

    provider, model = ai_model_name(settings)
    summary = Summary(
        document_id=document.id,
        user_id=user.id,
        language=params.language,
        level=params.level,
        length=params.length,
        mode=SummaryMode.TEXT,
        content={},
        prompt_version=spec.PROMPT_VERSION,
        provider=provider,
        model=model,
        cache_key=key,
        status=SummaryStatus.PENDING,
        data_use_accepted_at=_now() if settings.ai_provider_may_use_data else None,
    )
    cached = db.scalar(select(AIGenerationCache).where(AIGenerationCache.cache_key == key))
    if cached is not None:
        _fill_from_cache(summary, cached)
        cached.hit_count += 1
        db.add(summary)
        _log_usage(
            db,
            user_id=user.id,
            provider=cached.provider,
            model=cached.model,
            cache_hit=True,
            settings=settings,
        )
        db.commit()
        return summary, False

    # Joining a generation another student already started costs no quota.
    joins = db.scalar(
        select(Summary.id)
        .where(
            Summary.cache_key == key,
            Summary.status.in_([SummaryStatus.PENDING, SummaryStatus.RUNNING]),
        )
        .limit(1)
    )
    if joins is None and generations_used_today(db, user.id) >= (
        settings.ai_daily_generations_per_user
    ):
        raise SummaryRefused("ai_quota_reached")
    db.add(summary)
    db.commit()
    return summary, True


def retry_summary(db: Session, user: User, summary_id: uuid.UUID, settings: Settings) -> Summary:
    summary = get_summary(db, user, summary_id)
    if summary.status != SummaryStatus.FAILED:
        raise SummaryRefused("nothing_to_retry")
    if not ai_is_configured(settings):
        raise SummaryRefused("ai_not_configured")
    if generations_used_today(db, user.id) >= settings.ai_daily_generations_per_user:
        raise SummaryRefused("ai_quota_reached")
    summary.status = SummaryStatus.PENDING
    summary.error_code = None
    summary.started_at = None
    db.commit()
    return summary


# --- reading, editing, reporting ----------------------------------------------------


def get_summary(db: Session, user: User, summary_id: uuid.UUID) -> Summary:
    summary = db.scalar(
        select(Summary)
        .where(Summary.id == summary_id, Summary.user_id == user.id)
        .options(selectinload(Summary.document).selectinload(Document.course))
    )
    if summary is None:
        raise NotFound
    return summary


def list_summaries(db: Session, user: User, document_id: uuid.UUID | None = None) -> list[Summary]:
    query = (
        select(Summary)
        .where(Summary.user_id == user.id)
        .options(selectinload(Summary.document).selectinload(Document.course))
        .order_by(Summary.created_at.desc())
    )
    if document_id is not None:
        query = query.where(Summary.document_id == document_id)
    return list(db.scalars(query))


def get_document_stored_file(db: Session, user: User, document_id: uuid.UUID) -> uuid.UUID | None:
    """Stored file of a document whose embeddings are still pending or failed."""
    return db.scalar(
        select(Document.stored_file_id)
        .join(StoredFile, StoredFile.id == Document.stored_file_id)
        .where(
            Document.id == document_id,
            Document.user_id == user.id,
            StoredFile.extraction_status == ExtractionStatus.DONE,
            StoredFile.embedding_status.in_([ExtractionStatus.PENDING, ExtractionStatus.FAILED]),
        )
    )


def delete_summary(
    db: Session, storage: StorageProvider, user: User, summary_id: uuid.UUID
) -> None:
    from app.services.documents import delete_export_files

    summary = get_summary(db, user, summary_id)
    delete_export_files(db, storage, Summary.id == summary.id)
    db.delete(summary)
    db.commit()


def edit_block(
    db: Session,
    user: User,
    summary_id: uuid.UUID,
    block_id: str,
    *,
    text: str | None,
    items: list[str] | None,
) -> dict:
    """User edits stay in their own summary; the shared cache is never touched."""
    summary = get_summary(db, user, summary_id)
    if summary.status != SummaryStatus.DONE:
        raise SummaryRefused("summary_not_ready")
    content = copy.deepcopy(summary.content)
    for section in content.get("sections", []):
        for block in section.get("blocks", []):
            if block.get("id") == block_id:
                if text is not None:
                    block["text"] = text.strip()[:4000]
                if items is not None and "items" in block:
                    block["items"] = [i.strip()[:1000] for i in items if i.strip()][:50]
                block["edited"] = True
                summary.content = content  # new object: SQLAlchemy sees the change
                summary.is_edited = True
                db.commit()
                return block
    raise NotFound


def report_block(
    db: Session, user: User, summary_id: uuid.UUID, block_id: str | None, message: str
) -> ContentReport:
    summary = get_summary(db, user, summary_id)
    report = ContentReport(
        user_id=user.id, summary_id=summary.id, block_id=block_id, message=message.strip()
    )
    db.add(report)
    db.commit()
    return report


# --- generation (Celery task body) --------------------------------------------------


def _load_inputs(db: Session, stored_file_id: uuid.UUID):
    chunks = db.execute(
        select(
            DocumentChunk.chunk_index,
            DocumentChunk.page_start,
            DocumentChunk.page_end,
            DocumentChunk.text,
            DocumentChunk.bboxes,
        )
        .where(DocumentChunk.stored_file_id == stored_file_id)
        .order_by(DocumentChunk.chunk_index)
    ).all()
    pages = db.execute(
        select(DocumentPage.page_number, DocumentPage.blocks, DocumentPage.is_unreadable)
        .where(DocumentPage.stored_file_id == stored_file_id)
        .order_by(DocumentPage.page_number)
    ).all()
    passages = spec.passages_from_rows([tuple(c) for c in chunks])
    page_infos = [spec.PageInfo(number=n, blocks=b or [], is_unreadable=u) for n, b, u in pages]
    return passages, page_infos


def fail_summary(db: Session, summary_id: uuid.UUID, code: str) -> None:
    db.execute(
        update(Summary)
        .where(Summary.id == summary_id)
        .values(status=SummaryStatus.FAILED, error_code=code, finished_at=_now())
    )
    db.commit()


def run_summary(
    session_factory: sessionmaker[Session],
    provider: AIProvider,
    locks: Locks,
    summary_id: uuid.UUID,
    *,
    settings: Settings,
    final_attempt: bool = True,
) -> str:
    """Generate one summary. Returns "done", "cached", "wait", "skipped" or "failed:<code>".

    Raises AIProviderError when the provider failed in a retryable way and this is not
    the final attempt (the Celery task retries later).
    """
    with session_factory() as db:
        summary = db.get(Summary, summary_id)
        if summary is None:
            return "skipped"
        stale = summary.status == SummaryStatus.RUNNING and (
            summary.started_at is None or summary.started_at < _now() - STALE_AFTER
        )
        if summary.status != SummaryStatus.PENDING and not stale:
            return "skipped"
        key = summary.cache_key or ""
        cached = db.scalar(select(AIGenerationCache).where(AIGenerationCache.cache_key == key))
        if cached is not None:
            _fill_from_cache(summary, cached)
            cached.hit_count += 1
            _log_usage(
                db,
                user_id=summary.user_id,
                provider=cached.provider,
                model=cached.model,
                cache_hit=True,
                settings=settings,
            )
            db.commit()
            return "cached"

    token = locks.acquire(f"ai:{key}", LOCK_TTL_SECONDS)
    if token is None:
        return "wait"  # another worker is generating this exact output
    try:
        with session_factory() as db:
            claimed = db.execute(
                update(Summary)
                .where(
                    Summary.id == summary_id,
                    or_(
                        Summary.status == SummaryStatus.PENDING,
                        Summary.status == SummaryStatus.RUNNING,
                    ),
                )
                .values(status=SummaryStatus.RUNNING, started_at=_now())
                .returning(Summary.document_id, Summary.user_id, Summary.language)
            ).first()
            if claimed is None:
                db.rollback()
                return "skipped"
            db.commit()
            document_id, user_id, language = claimed
            cached = db.scalar(select(AIGenerationCache).where(AIGenerationCache.cache_key == key))
            if cached is not None:  # written while we waited for the lock
                summary = db.get(Summary, summary_id)
                _fill_from_cache(summary, cached)
                cached.hit_count += 1
                _log_usage(
                    db,
                    user_id=user_id,
                    provider=cached.provider,
                    model=cached.model,
                    cache_hit=True,
                    settings=settings,
                )
                db.commit()
                return "cached"
            summary = db.get(Summary, summary_id)
            stored_file_id = db.scalar(
                select(Document.stored_file_id).where(Document.id == document_id)
            )
            passages, pages = _load_inputs(db, stored_file_id)
            try:
                request = spec.build_request(
                    passages,
                    pages,
                    language=summary.language.value,
                    level=summary.level.value,
                    length=summary.length.value,
                    max_input_chars=settings.ai_max_input_chars,
                )
            except spec.SummaryError as exc:
                fail_summary(db, summary_id, exc.code)
                return f"failed:{exc.code}"

        # No database connection is held during the (slow) provider call.
        try:
            result = provider.generate(request)
        except AIProviderError as exc:
            with session_factory() as db:
                if exc.retryable and not final_attempt:
                    db.execute(
                        update(Summary)
                        .where(Summary.id == summary_id)
                        .values(status=SummaryStatus.PENDING)
                    )
                    db.commit()
                    raise
                fail_summary(db, summary_id, exc.code)
            return f"failed:{exc.code}"

        with session_factory() as db:
            _log_usage(
                db,
                user_id=user_id,
                provider=result.provider,
                model=result.model,
                input_tokens=result.input_tokens,
                output_tokens=result.output_tokens,
                latency_ms=result.latency_ms,
                cache_hit=False,
                settings=settings,
            )
            try:
                validated = spec.validate(result.text, passages, pages, language=language.value)
            except spec.SummaryError as exc:
                db.commit()  # keep the usage log: the call was made
                fail_summary(db, summary_id, exc.code)
                return f"failed:{exc.code}"
            db.execute(
                pg_insert(AIGenerationCache)
                .values(
                    cache_key=key,
                    task=spec.TASK,
                    output=validated.content,
                    prompt_version=spec.PROMPT_VERSION,
                    provider=result.provider,
                    model=result.model,
                    hit_count=0,
                )
                .on_conflict_do_nothing(index_elements=["cache_key"])
            )
            db.execute(
                update(Summary)
                .where(Summary.id == summary_id)
                .values(
                    content=validated.content,
                    status=SummaryStatus.DONE,
                    provider=result.provider,
                    model=result.model,
                    error_code=None,
                    finished_at=_now(),
                )
            )
            db.commit()
        return "done"
    finally:
        locks.release(f"ai:{key}", token)
