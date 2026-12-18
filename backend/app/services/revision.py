"""Quiz and flashcards for a summary (spec §4.8, Phase 6).

Same flow as the visuals: the API checks access, consent and quota, then serves the
shared cache or queues `ai.revision`. The task makes one AI call; only checked items
(each traced to summary blocks) reach `quizzes` and `flashcards`. The student's scores
and review schedule are personal and never go into the shared cache.

Flashcards follow FSRS (py-fsrs, ADR 0018): each answer (again, hard, good, easy)
updates the card's memory state and its next review date, on the server clock, and is
kept in the history the student's own parameters are fitted to (services/schedule.py).
"""

from __future__ import annotations

import uuid
from datetime import datetime, timedelta

from fsrs import Card as FsrsCard
from fsrs import Scheduler, State
from sqlalchemy import delete, or_, select, update
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.orm import Session, sessionmaker

from app.ai import revision as spec
from app.ai.base import AIProvider, AIProviderError
from app.ai.cache import generation_cache_key
from app.ai.factory import ai_is_configured, ai_model_name
from app.core.config import Settings
from app.models.course import Document, StoredFile
from app.models.enums import SummaryStatus
from app.models.learning import Flashcard, Quiz, Summary
from app.models.operations import AIGenerationCache
from app.models.user import User
from app.services import schedule
from app.services.documents import NotFound
from app.services.locks import Locks
from app.services.summaries import (
    LOCK_TTL_SECONDS,
    SummaryRefused,
    _log_usage,
    _now,
    generations_used_today,
)

STALE_AFTER = timedelta(minutes=20)
RUNNING = (SummaryStatus.PENDING, SummaryStatus.RUNNING)


def _owned_summary(db: Session, user: User, summary_id: uuid.UUID) -> Summary:
    summary = db.scalar(select(Summary).where(Summary.id == summary_id, Summary.user_id == user.id))
    if summary is None:
        raise NotFound
    return summary


def revision_cache_key(db: Session, summary: Summary, settings: Settings) -> str:
    sha256 = db.scalar(
        select(StoredFile.sha256)
        .join(Document, Document.stored_file_id == StoredFile.id)
        .where(Document.id == summary.document_id)
    )
    _, model = ai_model_name(settings)
    return generation_cache_key(
        file_sha256=sha256 or "",
        task=spec.TASK,
        parameters={"summary": summary.cache_key or str(summary.id)},
        prompt_version=spec.PROMPT_VERSION,
        model=model,
    )


def _materialize(db: Session, summary_id: uuid.UUID, output: dict) -> None:
    """Replace the summary's quiz and cards with a checked output (fresh or cached)."""
    db.execute(delete(Quiz).where(Quiz.summary_id == summary_id))
    db.execute(delete(Flashcard).where(Flashcard.summary_id == summary_id))
    db.add(
        Quiz(
            summary_id=summary_id,
            title=(output.get("quiz_title") or "Quiz")[:300],
            questions=output.get("questions", []),
            attempts=0,
        )
    )
    for i, card in enumerate(output.get("flashcards", [])):
        db.add(
            Flashcard(
                summary_id=summary_id,
                front=card["front"],
                back=card["back"],
                citations=card.get("citations", []),
                position=i,
                known=False,
            )
        )


def request_revision(
    db: Session, user: User, summary_id: uuid.UUID, *, accept_data_use: bool, settings: Settings
) -> tuple[Summary, bool]:
    """Returns (summary, needs_task). Raises NotFound or SummaryRefused."""
    summary = _owned_summary(db, user, summary_id)
    if summary.status != SummaryStatus.DONE:
        raise SummaryRefused("summary_not_ready")
    if summary.revision_status in RUNNING or summary.revision_status == SummaryStatus.DONE:
        return summary, False
    if not ai_is_configured(settings):
        raise SummaryRefused("ai_not_configured")
    if settings.ai_provider_may_use_data and not accept_data_use:
        raise SummaryRefused("consent_required")

    key = revision_cache_key(db, summary, settings)
    summary.revision_cache_key = key
    summary.revision_error_code = None
    summary.revision_data_use_accepted_at = _now() if settings.ai_provider_may_use_data else None
    cached = db.scalar(select(AIGenerationCache).where(AIGenerationCache.cache_key == key))
    if cached is not None:
        _materialize(db, summary.id, cached.output)
        cached.hit_count += 1
        summary.revision_status = SummaryStatus.DONE
        summary.revision_finished_at = _now()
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
        .where(Summary.revision_cache_key == key, Summary.revision_status.in_(RUNNING))
        .limit(1)
    )
    if joins is None and generations_used_today(db, user.id) >= (
        settings.ai_daily_generations_per_user
    ):
        db.rollback()
        raise SummaryRefused("ai_quota_reached")
    summary.revision_status = SummaryStatus.PENDING
    db.commit()
    return summary, True


def retry_revision(db: Session, user: User, summary_id: uuid.UUID, settings: Settings) -> Summary:
    summary = _owned_summary(db, user, summary_id)
    if summary.revision_status != SummaryStatus.FAILED:
        raise SummaryRefused("nothing_to_retry")
    if generations_used_today(db, user.id) >= settings.ai_daily_generations_per_user:
        raise SummaryRefused("ai_quota_reached")
    summary.revision_status = SummaryStatus.PENDING
    summary.revision_error_code = None
    db.commit()
    return summary


def get_revision(
    db: Session, user: User, summary_id: uuid.UUID
) -> tuple[Summary, Quiz | None, list[Flashcard]]:
    summary = _owned_summary(db, user, summary_id)
    quiz = db.scalar(select(Quiz).where(Quiz.summary_id == summary.id))
    cards = db.scalars(
        select(Flashcard).where(Flashcard.summary_id == summary.id).order_by(Flashcard.position)
    ).all()
    return summary, quiz, list(cards)


def list_revision(
    db: Session, user: User, now: datetime | None = None
) -> list[tuple[Summary, Quiz, int, int, int]]:
    """(summary, quiz, cards, known cards, due cards) for every summary with a quiz."""
    from sqlalchemy import func

    now = now or _now()

    rows = db.execute(
        select(
            Summary,
            Quiz,
            select(func.count())
            .select_from(Flashcard)
            .where(Flashcard.summary_id == Summary.id)
            .scalar_subquery(),
            select(func.count())
            .select_from(Flashcard)
            .where(Flashcard.summary_id == Summary.id, Flashcard.known.is_(True))
            .scalar_subquery(),
            select(func.count())
            .select_from(Flashcard)
            .where(Flashcard.summary_id == Summary.id, _due_filter(now))
            .scalar_subquery(),
        )
        .join(Quiz, Quiz.summary_id == Summary.id)
        .where(Summary.user_id == user.id)
        .order_by(Summary.created_at.desc())
    ).all()
    return [(s, q, int(n or 0), int(k or 0), int(d or 0)) for s, q, n, k, d in rows]


def _owned_quiz(db: Session, user: User, quiz_id: uuid.UUID) -> Quiz:
    quiz = db.scalar(
        select(Quiz)
        .join(Summary, Summary.id == Quiz.summary_id)
        .where(Quiz.id == quiz_id, Summary.user_id == user.id)
    )
    if quiz is None:
        raise NotFound
    return quiz


def submit_quiz(
    db: Session, user: User, quiz_id: uuid.UUID, answers: list[int | None]
) -> tuple[Quiz, int, list[bool]]:
    """Score answers on the server (the client never decides what is right)."""
    quiz = _owned_quiz(db, user, quiz_id)
    if len(answers) != len(quiz.questions):
        raise SummaryRefused("answers_mismatch")
    results = [a == q["answer"] for a, q in zip(answers, quiz.questions, strict=True)]
    score = sum(results)
    quiz.last_score = score
    quiz.best_score = max(score, quiz.best_score or 0)
    quiz.attempts = (quiz.attempts or 0) + 1
    db.commit()
    return quiz, score, results


# --- spaced repetition (FSRS) -----------------------------------------------------------

DUE_PAGE = 50


def _memory(card: Flashcard) -> FsrsCard:
    return FsrsCard.from_dict(card.fsrs_card) if card.fsrs_card else FsrsCard()


def is_due(card: Flashcard, now: datetime) -> bool:
    return card.due_at is None or card.due_at <= now


def next_intervals(card: Flashcard, now: datetime, scheduler: Scheduler) -> dict[str, int]:
    """Seconds until the next review for each possible answer."""
    out = {}
    for name, rating in schedule.RATINGS.items():
        after, _ = scheduler.review_card(_memory(card), rating, now)
        out[name] = max(0, round((after.due - now).total_seconds()))
    return out


def review_card(
    db: Session, user: User, card_id: uuid.UUID, rating: str, now: datetime | None = None
) -> tuple[Flashcard, bool]:
    """Returns (card, whether enough new answers came in to refit the parameters)."""
    card = db.scalar(
        select(Flashcard)
        .join(Summary, Summary.id == Flashcard.summary_id)
        .where(Flashcard.id == card_id, Summary.user_id == user.id)
        .with_for_update()
    )
    if card is None:
        raise NotFound
    now = now or _now()
    useful = schedule.record(db, card, user.id, rating, now)
    scheduler = schedule.scheduler_for(db, user.id)
    after, _ = scheduler.review_card(_memory(card), schedule.RATINGS[rating], now)
    card.fsrs_card = after.to_dict()
    card.due_at = after.due
    card.last_reviewed_at = now
    card.reviews = (card.reviews or 0) + 1
    card.known = after.state == State.Review
    db.commit()
    return card, useful and schedule.fit_is_due(db, user.id)


def _due_filter(now: datetime):
    return or_(Flashcard.due_at.is_(None), Flashcard.due_at <= now)


def due_cards(
    db: Session, user: User, now: datetime, limit: int = DUE_PAGE
) -> tuple[int, list[tuple[Flashcard, Summary]]]:
    """Cards due now across all the student's courses: reviews first, then new cards."""
    from sqlalchemy import func

    base = (
        select(Flashcard, Summary)
        .join(Summary, Summary.id == Flashcard.summary_id)
        .where(Summary.user_id == user.id, _due_filter(now))
    )
    total = db.scalar(select(func.count()).select_from(base.subquery())) or 0
    rows = db.execute(
        base.order_by(
            Flashcard.due_at.asc().nulls_last(), Summary.created_at, Flashcard.position
        ).limit(limit)
    ).all()
    return int(total), [(c, s) for c, s in rows]


# --- task body --------------------------------------------------------------------------


def fail_revision(db: Session, summary_id: uuid.UUID, code: str) -> None:
    db.execute(
        update(Summary)
        .where(Summary.id == summary_id)
        .values(
            revision_status=SummaryStatus.FAILED,
            revision_error_code=code,
            revision_finished_at=_now(),
        )
    )
    db.commit()


def run_revision(
    session_factory: sessionmaker[Session],
    provider: AIProvider,
    locks: Locks,
    summary_id: uuid.UUID,
    *,
    settings: Settings,
    final_attempt: bool = True,
) -> str:
    """Returns "done", "cached", "wait", "skipped" or "failed:<code>" (like run_visuals)."""
    with session_factory() as db:
        summary = db.get(Summary, summary_id)
        if summary is None:
            return "skipped"
        stale = summary.revision_status == SummaryStatus.RUNNING and (
            summary.revision_started_at is None
            or summary.revision_started_at < _now() - STALE_AFTER
        )
        if summary.revision_status != SummaryStatus.PENDING and not stale:
            return "skipped"
        key = summary.revision_cache_key or ""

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
                        Summary.revision_status == SummaryStatus.PENDING,
                        Summary.revision_status == SummaryStatus.RUNNING,
                    ),
                )
                .values(revision_status=SummaryStatus.RUNNING, revision_started_at=_now())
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
                    .values(revision_status=SummaryStatus.DONE, revision_finished_at=_now())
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

        try:  # no database connection held during the provider call
            result = provider.generate(spec.build_request(content, language=language.value))
        except AIProviderError as exc:
            with session_factory() as db:
                if exc.retryable and not final_attempt:
                    db.execute(
                        update(Summary)
                        .where(Summary.id == summary_id)
                        .values(revision_status=SummaryStatus.PENDING)
                    )
                    db.commit()
                    raise
                fail_revision(db, summary_id, exc.code)
            return f"failed:{exc.code}"

        try:
            output, _counts = spec.parse_output(result.text, content)
            error = None
        except spec.RevisionError as exc:
            output, error = None, exc.code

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
                task=spec.TASK,
            )
            if output is None:
                db.commit()
                fail_revision(db, summary_id, error)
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
                    revision_status=SummaryStatus.DONE,
                    revision_error_code=None,
                    revision_finished_at=_now(),
                )
            )
            db.commit()
        return "done"
    finally:
        locks.release(f"ai:{key}", token)
