"""Diagrams and mind maps for a summary (spec §4.6, Phase 5).

Same shape as the summaries: the API checks access, consent and quota, then serves the
shared cache or queues `ai.visuals`. The task makes one AI call, compiles every Mermaid
diagram in Chromium, asks the AI to repair a failing one (2 tries at most) and hides
what still does not compile. Only checked output reaches `visual_content`.
"""

import json
import logging
import uuid
from dataclasses import asdict
from datetime import timedelta

from sqlalchemy import delete, or_, select, update
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.orm import Session, sessionmaker

from app.ai import visuals as spec
from app.ai.base import AIProvider, AIProviderError
from app.ai.cache import generation_cache_key
from app.ai.factory import ai_is_configured, ai_model_name
from app.core.config import Settings
from app.models.course import Document, StoredFile
from app.models.enums import SummaryStatus, VisualFormat, VisualKind
from app.models.learning import Summary, VisualContent
from app.models.operations import AIGenerationCache
from app.models.user import User
from app.render.browser import RenderUnavailable
from app.render.mermaid import MermaidValidator
from app.services.documents import NotFound
from app.services.locks import Locks
from app.services.summaries import (
    LOCK_TTL_SECONDS,
    SummaryRefused,
    _log_usage,
    _now,
    generations_used_today,
)

logger = logging.getLogger(__name__)

STALE_AFTER = timedelta(minutes=20)
RUNNING = (SummaryStatus.PENDING, SummaryStatus.RUNNING)


def _owned_summary(db: Session, user: User, summary_id: uuid.UUID) -> Summary:
    summary = db.scalar(select(Summary).where(Summary.id == summary_id, Summary.user_id == user.id))
    if summary is None:
        raise NotFound
    return summary


def visuals_cache_key(db: Session, summary: Summary, settings: Settings) -> str:
    sha256 = db.scalar(
        select(StoredFile.sha256)
        .join(Document, Document.stored_file_id == StoredFile.id)
        .where(Document.id == summary.document_id)
    )
    _, model = ai_model_name(settings)
    return generation_cache_key(
        file_sha256=sha256 or "",
        task=spec.TASK,
        # The summary's own key covers its language, level, length, prompt and model.
        parameters={"summary": summary.cache_key or str(summary.id)},
        prompt_version=spec.PROMPT_VERSION,
        model=model,
    )


def _materialize(db: Session, summary_id: uuid.UUID, output: dict) -> None:
    """Replace the summary's visuals with a checked output (fresh or from the cache)."""
    db.execute(delete(VisualContent).where(VisualContent.summary_id == summary_id))
    for i, diagram in enumerate(output.get("diagrams", [])):
        db.add(
            VisualContent(
                summary_id=summary_id,
                kind=VisualKind.DIAGRAM,
                format=VisualFormat.MERMAID,
                title=diagram.get("title") or None,
                caption=diagram.get("caption") or None,
                source=diagram.get("code", ""),
                is_valid=bool(diagram.get("is_valid")),
                validation_error=diagram.get("error"),
                citations=diagram.get("citations", []),
                position=i,
                attempts=diagram.get("attempts", 1),
            )
        )
    mind = output.get("mindmap") or {}
    tree = mind.get("tree")
    db.add(
        VisualContent(
            summary_id=summary_id,
            kind=VisualKind.MIND_MAP,
            format=VisualFormat.MARKMAP,
            title=mind.get("title") or None,
            source=json.dumps(tree, ensure_ascii=False) if tree else "",
            is_valid=tree is not None,
            validation_error=mind.get("error"),
            citations=mind.get("citations", []),
            position=100,
        )
    )


def request_visuals(
    db: Session, user: User, summary_id: uuid.UUID, *, accept_data_use: bool, settings: Settings
) -> tuple[Summary, bool]:
    """Returns (summary, needs_task). Raises NotFound or SummaryRefused."""
    summary = _owned_summary(db, user, summary_id)
    if summary.status != SummaryStatus.DONE:
        raise SummaryRefused("summary_not_ready")
    if summary.visuals_status in RUNNING or summary.visuals_status == SummaryStatus.DONE:
        return summary, False
    if not ai_is_configured(settings):
        raise SummaryRefused("ai_not_configured")
    if settings.ai_provider_may_use_data and not accept_data_use:
        raise SummaryRefused("consent_required")

    key = visuals_cache_key(db, summary, settings)
    summary.visuals_cache_key = key
    summary.visuals_error_code = None
    summary.visuals_data_use_accepted_at = _now() if settings.ai_provider_may_use_data else None
    cached = db.scalar(select(AIGenerationCache).where(AIGenerationCache.cache_key == key))
    if cached is not None:
        _materialize(db, summary.id, cached.output)
        cached.hit_count += 1
        summary.visuals_status = SummaryStatus.DONE
        summary.visuals_finished_at = _now()
        _log_usage(
            db,
            user_id=user.id,
            provider=cached.provider,
            model=cached.model,
            cache_hit=True,
            settings=settings,
            task=spec.TASK,
        )
        db.commit()
        return summary, False

    joins = db.scalar(
        select(Summary.id)
        .where(Summary.visuals_cache_key == key, Summary.visuals_status.in_(RUNNING))
        .limit(1)
    )
    if joins is None and generations_used_today(db, user.id) >= (
        settings.ai_daily_generations_per_user
    ):
        db.rollback()
        raise SummaryRefused("ai_quota_reached")
    summary.visuals_status = SummaryStatus.PENDING
    db.commit()
    return summary, True


def retry_visuals(db: Session, user: User, summary_id: uuid.UUID, settings: Settings) -> Summary:
    summary = _owned_summary(db, user, summary_id)
    if summary.visuals_status != SummaryStatus.FAILED:
        raise SummaryRefused("nothing_to_retry")
    if generations_used_today(db, user.id) >= settings.ai_daily_generations_per_user:
        raise SummaryRefused("ai_quota_reached")
    summary.visuals_status = SummaryStatus.PENDING
    summary.visuals_error_code = None
    db.commit()
    return summary


def get_visuals(db: Session, user: User, summary_id: uuid.UUID) -> tuple[Summary, list]:
    summary = _owned_summary(db, user, summary_id)
    rows = db.scalars(
        select(VisualContent)
        .where(VisualContent.summary_id == summary.id)
        .order_by(VisualContent.position)
    ).all()
    return summary, list(rows)


def list_visuals(db: Session, user: User) -> list[tuple[VisualContent, Summary]]:
    rows = db.execute(
        select(VisualContent, Summary)
        .join(Summary, Summary.id == VisualContent.summary_id)
        .where(Summary.user_id == user.id, VisualContent.is_valid.is_(True))
        .order_by(Summary.created_at.desc(), VisualContent.position)
    ).all()
    return [(v, s) for v, s in rows]


def _owned_visual(db: Session, user: User, visual_id: uuid.UUID) -> VisualContent:
    visual = db.scalar(
        select(VisualContent)
        .join(Summary, Summary.id == VisualContent.summary_id)
        .where(VisualContent.id == visual_id, Summary.user_id == user.id)
    )
    if visual is None:
        raise NotFound
    return visual


def edit_mindmap(db: Session, user: User, visual_id: uuid.UUID, tree: object) -> VisualContent:
    """Raises NotFound, SummaryRefused("not_a_mind_map") or MindMapError."""
    visual = _owned_visual(db, user, visual_id)
    if visual.kind != VisualKind.MIND_MAP or not visual.is_valid:
        raise SummaryRefused("not_a_mind_map")
    spec.validate_tree(tree)
    visual.edited_source = json.dumps(tree, ensure_ascii=False)
    db.commit()
    return visual


def reset_mindmap(db: Session, user: User, visual_id: uuid.UUID) -> VisualContent:
    visual = _owned_visual(db, user, visual_id)
    visual.edited_source = None
    db.commit()
    return visual


# --- task body --------------------------------------------------------------------------


def fail_visuals(db: Session, summary_id: uuid.UUID, code: str) -> None:
    db.execute(
        update(Summary)
        .where(Summary.id == summary_id)
        .values(
            visuals_status=SummaryStatus.FAILED,
            visuals_error_code=code,
            visuals_finished_at=_now(),
        )
    )
    db.commit()


def _compile_all(
    draft: spec.VisualsDraft,
    provider: AIProvider,
    validator: MermaidValidator,
    log,
) -> dict:
    """Compile each diagram; ask for a repair when it fails (spec: 2 tries, then hidden)."""
    diagrams = []
    for diagram in draft.diagrams:
        code, error = diagram.code, diagram.error
        attempts = 1
        if error is None:
            error = validator.validate(code)
        while error is not None and attempts <= spec.MAX_REPAIRS:
            attempts += 1
            try:
                result = provider.generate(spec.build_repair_request(code, error))
            except AIProviderError:
                break  # keep the last error: the diagram stays hidden
            log(result, spec.REPAIR_TASK)
            code = spec.parse_repair(result.text)
            error = spec.check_mermaid(code) or validator.validate(code)
        diagram.code, diagram.error, diagram.attempts = code, error, attempts
        diagram.is_valid = error is None
        diagrams.append(asdict(diagram))
    return {
        "diagrams": diagrams,
        "mindmap": {
            "title": draft.mindmap_title,
            "tree": draft.mindmap_tree,
            "citations": draft.mindmap_citations,
            "error": draft.mindmap_error,
        },
    }


def run_visuals(
    session_factory: sessionmaker[Session],
    provider: AIProvider,
    validator: MermaidValidator,
    locks: Locks,
    summary_id: uuid.UUID,
    *,
    settings: Settings,
    final_attempt: bool = True,
) -> str:
    """Returns "done", "cached", "wait", "skipped" or "failed:<code>" (like run_summary)."""
    with session_factory() as db:
        summary = db.get(Summary, summary_id)
        if summary is None:
            return "skipped"
        stale = summary.visuals_status == SummaryStatus.RUNNING and (
            summary.visuals_started_at is None or summary.visuals_started_at < _now() - STALE_AFTER
        )
        if summary.visuals_status != SummaryStatus.PENDING and not stale:
            return "skipped"
        key = summary.visuals_cache_key or ""

    token = locks.acquire(f"ai:{key}", LOCK_TTL_SECONDS)
    if token is None:
        return "wait"
    try:
        with session_factory() as db:
            claimed = db.execute(
                update(Summary)
                .where(
                    Summary.id == summary_id,
                    or_(
                        Summary.visuals_status == SummaryStatus.PENDING,
                        Summary.visuals_status == SummaryStatus.RUNNING,
                    ),
                )
                .values(visuals_status=SummaryStatus.RUNNING, visuals_started_at=_now())
                .returning(Summary.user_id, Summary.language, Summary.content)
            ).first()
            if claimed is None:
                db.rollback()
                return "skipped"
            user_id, language, content = claimed
            cached = db.scalar(select(AIGenerationCache).where(AIGenerationCache.cache_key == key))
            if cached is not None:  # written while we waited for the lock
                _materialize(db, summary_id, cached.output)
                cached.hit_count += 1
                db.execute(
                    update(Summary)
                    .where(Summary.id == summary_id)
                    .values(visuals_status=SummaryStatus.DONE, visuals_finished_at=_now())
                )
                _log_usage(
                    db,
                    user_id=user_id,
                    provider=cached.provider,
                    model=cached.model,
                    cache_hit=True,
                    settings=settings,
                    task=spec.TASK,
                )
                db.commit()
                return "cached"
            db.commit()
        request = spec.build_request(content, language=language.value)

        try:  # before the AI call: without Chromium its answer could not be checked
            validator.check_ready()
        except RenderUnavailable:
            logger.exception("Chromium cannot start: diagrams cannot be checked")
            with session_factory() as db:
                fail_visuals(db, summary_id, "render_unavailable")
            return "failed:render_unavailable"

        try:  # no database connection held during provider calls and compilation
            result = provider.generate(request)
        except AIProviderError as exc:
            with session_factory() as db:
                if exc.retryable and not final_attempt:
                    db.execute(
                        update(Summary)
                        .where(Summary.id == summary_id)
                        .values(visuals_status=SummaryStatus.PENDING)
                    )
                    db.commit()
                    raise
                fail_visuals(db, summary_id, exc.code)
            return f"failed:{exc.code}"

        calls = [(result, spec.TASK)]
        try:
            draft = spec.parse_output(result.text, content)
            output = _compile_all(
                draft, provider, validator, lambda r, task: calls.append((r, task))
            )
        except spec.VisualsError as exc:
            output, error = None, exc.code
        except RenderUnavailable:  # Chromium went away meanwhile: never cache this
            logger.exception("Chromium cannot start: diagrams cannot be checked")
            output, error = None, "render_unavailable"

        with session_factory() as db:
            for call, task in calls:  # every real call is logged, repairs included
                _log_usage(
                    db,
                    user_id=user_id,
                    provider=call.provider,
                    model=call.model,
                    input_tokens=call.input_tokens,
                    output_tokens=call.output_tokens,
                    latency_ms=call.latency_ms,
                    cache_hit=False,
                    settings=settings,
                    task=task,
                )
            if output is None:
                db.commit()
                fail_visuals(db, summary_id, error)
                return f"failed:{error}"
            db.execute(
                pg_insert(AIGenerationCache)
                .values(
                    cache_key=key,
                    task=spec.TASK,
                    output=output,
                    prompt_version=spec.PROMPT_VERSION,
                    provider=result.provider,
                    model=result.model,
                    hit_count=0,
                )
                .on_conflict_do_nothing(index_elements=["cache_key"])
            )
            _materialize(db, summary_id, output)
            db.execute(
                update(Summary)
                .where(Summary.id == summary_id)
                .values(
                    visuals_status=SummaryStatus.DONE,
                    visuals_error_code=None,
                    visuals_finished_at=_now(),
                )
            )
            db.commit()
        return "done"
    finally:
        locks.release(f"ai:{key}", token)
