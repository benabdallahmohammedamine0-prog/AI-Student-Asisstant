"""AI tutor (spec §4.7): questions on one course, answers proven with its pages.

Flow, like the other generations: the API checks access, readiness, consent and the
daily quota, stores a pending turn and queues `ai.tutor`. The task finds the passages
closest to the question (pgvector, BGE-M3), makes one AI call and keeps only checked
citations. Tutor answers are personal: never written to the shared generation cache.
"""

from __future__ import annotations

import uuid
from datetime import timedelta

from sqlalchemy import or_, select, update
from sqlalchemy.orm import Session, sessionmaker

from app.ai import tutor as spec
from app.ai.base import AIProvider, AIProviderError, EmbeddingProvider
from app.ai.factory import ai_is_configured
from app.ai.summary import PageInfo, Passage
from app.core.config import Settings
from app.models.course import Document, DocumentChunk, DocumentPage, StoredFile
from app.models.enums import ExtractionStatus, Language, SummaryStatus, TutorMode
from app.models.learning import TutorTurn
from app.models.user import User
from app.services.documents import NotFound
from app.services.summaries import SummaryRefused, _log_usage, _now, generations_used_today

PASSAGES = 6  # closest passages given to the AI
HISTORY = 2  # earlier answers of the same course reminded to the AI
LIST_LIMIT = 50
STALE_AFTER = timedelta(minutes=10)
RUNNING = (SummaryStatus.PENDING, SummaryStatus.RUNNING)


def _owned_document(db: Session, user: User, document_id: uuid.UUID) -> Document:
    document = db.scalar(
        select(Document).where(Document.id == document_id, Document.user_id == user.id)
    )
    if document is None:
        raise NotFound
    return document


def ask(
    db: Session,
    user: User,
    document_id: uuid.UUID,
    *,
    question: str,
    mode: TutorMode,
    follow_up_of: uuid.UUID | None,
    language: Language,
    accept_data_use: bool,
    settings: Settings,
) -> TutorTurn:
    """Store a pending turn. Raises NotFound or SummaryRefused (code for the UI)."""
    document = _owned_document(db, user, document_id)
    stored = db.get(StoredFile, document.stored_file_id)
    if stored is None or stored.embedding_status != ExtractionStatus.DONE:
        raise SummaryRefused("search_not_ready")
    if not ai_is_configured(settings):
        raise SummaryRefused("ai_not_configured")
    if settings.ai_provider_may_use_data and not accept_data_use:
        raise SummaryRefused("consent_required")

    parent = None
    if mode == TutorMode.ASK:
        question = question.strip()
        if not question:
            raise SummaryRefused("question_required")
    else:
        if follow_up_of is None:
            raise SummaryRefused("follow_up_required")
        parent = db.scalar(
            select(TutorTurn).where(
                TutorTurn.id == follow_up_of,
                TutorTurn.user_id == user.id,
                TutorTurn.document_id == document.id,
            )
        )
        if parent is None:
            raise NotFound
        if parent.status != SummaryStatus.DONE:
            raise SummaryRefused("answer_not_ready")
        question = parent.question  # the follow-up is about the same question

    busy = db.scalar(
        select(TutorTurn.id)
        .where(TutorTurn.user_id == user.id, TutorTurn.status.in_(RUNNING))
        .limit(1)
    )
    if busy is not None:  # one question at a time: answers come in order
        raise SummaryRefused("tutor_busy")
    if generations_used_today(db, user.id) >= settings.ai_daily_generations_per_user:
        raise SummaryRefused("ai_quota_reached")

    turn = TutorTurn(
        document_id=document.id,
        user_id=user.id,
        follow_up_of=parent.id if parent else None,
        mode=mode,
        question=question[: spec.MAX_QUESTION_CHARS],
        language=language,
        status=SummaryStatus.PENDING,
        passages=[],
        answer={},
        data_use_accepted_at=_now() if settings.ai_provider_may_use_data else None,
    )
    db.add(turn)
    db.commit()
    db.refresh(turn)
    return turn


def list_turns(db: Session, user: User, document_id: uuid.UUID) -> list[TutorTurn]:
    document = _owned_document(db, user, document_id)
    rows = db.scalars(
        select(TutorTurn)
        .where(TutorTurn.document_id == document.id, TutorTurn.user_id == user.id)
        .order_by(TutorTurn.created_at.desc())
        .limit(LIST_LIMIT)
    ).all()
    return list(reversed(rows))


def get_turn(db: Session, user: User, turn_id: uuid.UUID) -> TutorTurn:
    turn = db.scalar(select(TutorTurn).where(TutorTurn.id == turn_id, TutorTurn.user_id == user.id))
    if turn is None:
        raise NotFound
    return turn


def retry_turn(db: Session, user: User, turn_id: uuid.UUID, settings: Settings) -> TutorTurn:
    turn = get_turn(db, user, turn_id)
    if turn.status != SummaryStatus.FAILED:
        raise SummaryRefused("nothing_to_retry")
    if generations_used_today(db, user.id) >= settings.ai_daily_generations_per_user:
        raise SummaryRefused("ai_quota_reached")
    turn.status = SummaryStatus.PENDING
    turn.error_code = None
    db.commit()
    return turn


def clear_turns(db: Session, user: User, document_id: uuid.UUID) -> None:
    """Forget the conversation of one course (questions are personal data)."""
    document = _owned_document(db, user, document_id)
    for turn in db.scalars(
        select(TutorTurn).where(
            TutorTurn.document_id == document.id,
            TutorTurn.user_id == user.id,
            TutorTurn.status.not_in(RUNNING),
        )
    ):
        db.delete(turn)
    db.commit()


# --- task body --------------------------------------------------------------------------


def fail_turn(db: Session, turn_id: uuid.UUID, code: str) -> None:
    db.execute(
        update(TutorTurn)
        .where(TutorTurn.id == turn_id)
        .values(status=SummaryStatus.FAILED, error_code=code, finished_at=_now())
    )
    db.commit()


def _chunk_rows(db: Session, stored_file_id: uuid.UUID, indexes: list[int]) -> list[tuple]:
    rows = db.execute(
        select(
            DocumentChunk.chunk_index,
            DocumentChunk.page_start,
            DocumentChunk.page_end,
            DocumentChunk.text,
            DocumentChunk.bboxes,
        ).where(
            DocumentChunk.stored_file_id == stored_file_id,
            DocumentChunk.chunk_index.in_(indexes),
        )
    ).all()
    by_index = {r[0]: r for r in rows}
    return [by_index[i] for i in indexes if i in by_index]  # best match first


def _closest(
    db: Session, stored_file_id: uuid.UUID, question: str, embedder: EmbeddingProvider
) -> list[int]:
    distance = DocumentChunk.embedding.cosine_distance(embedder.embed_query(question))
    return list(
        db.scalars(
            select(DocumentChunk.chunk_index)
            .where(
                DocumentChunk.stored_file_id == stored_file_id,
                DocumentChunk.embedding.is_not(None),
                DocumentChunk.embedding_model == embedder.model,
            )
            .order_by(distance)
            .limit(PASSAGES)
        )
    )


def _history(db: Session, turn: TutorTurn) -> list[spec.PreviousTurn]:
    if turn.follow_up_of is not None:
        parent = db.get(TutorTurn, turn.follow_up_of)
        earlier = [parent] if parent is not None else []
    else:
        earlier = list(
            db.scalars(
                select(TutorTurn)
                .where(
                    TutorTurn.document_id == turn.document_id,
                    TutorTurn.user_id == turn.user_id,
                    TutorTurn.status == SummaryStatus.DONE,
                    TutorTurn.created_at < turn.created_at,
                )
                .order_by(TutorTurn.created_at.desc())
                .limit(HISTORY)
            )
        )[::-1]
    return [spec.PreviousTurn(t.question, spec.answer_text(t.answer or {})) for t in earlier]


def run_turn(
    session_factory: sessionmaker[Session],
    provider: AIProvider,
    embedder: EmbeddingProvider,
    turn_id: uuid.UUID,
    *,
    settings: Settings,
    final_attempt: bool = True,
) -> str:
    """Returns "done", "skipped" or "failed:<code>". Re-raises retryable provider errors."""
    with session_factory() as db:
        claimed = db.execute(
            update(TutorTurn)
            .where(
                TutorTurn.id == turn_id,
                or_(
                    TutorTurn.status == SummaryStatus.PENDING,
                    (TutorTurn.status == SummaryStatus.RUNNING)
                    & (TutorTurn.started_at < _now() - STALE_AFTER),
                ),
            )
            .values(status=SummaryStatus.RUNNING, started_at=_now())
            .returning(TutorTurn.id)
        ).first()
        db.commit()
        if claimed is None:
            return "skipped"

        turn = db.get(TutorTurn, turn_id)
        stored_file_id = db.scalar(
            select(Document.stored_file_id).where(Document.id == turn.document_id)
        )
        parent = db.get(TutorTurn, turn.follow_up_of) if turn.follow_up_of else None
        try:
            if parent is not None and parent.passages:
                indexes = list(parent.passages)
            else:
                indexes = _closest(db, stored_file_id, turn.question, embedder)
        except Exception:  # model loading or inference failure: keep the code, not the trace
            fail_turn(db, turn_id, "search_failed")
            return "failed:search_failed"
        rows = _chunk_rows(db, stored_file_id, indexes)
        if not rows:
            fail_turn(db, turn_id, "no_text")
            return "failed:no_text"
        passages = [
            Passage(label=f"c{i + 1}", index=idx, page_start=ps, page_end=pe, text=t, bboxes=b)
            for i, (idx, ps, pe, t, b) in enumerate(rows)
        ]
        wanted = {n for p in passages for n in range(p.page_start, p.page_end + 1)}
        pages = [
            PageInfo(number=pg.page_number, blocks=pg.blocks or [], is_unreadable=pg.is_unreadable)
            for pg in db.scalars(
                select(DocumentPage).where(
                    DocumentPage.stored_file_id == stored_file_id,
                    DocumentPage.page_number.in_(wanted),
                )
            )
        ]
        request = spec.build_request(
            passages,
            turn.question,
            mode=turn.mode.value,
            language=turn.language.value,
            history=_history(db, turn),
        )
        user_id = turn.user_id
        db.execute(
            update(TutorTurn)
            .where(TutorTurn.id == turn_id)
            .values(passages=[p.index for p in passages])
        )
        db.commit()

    try:  # no database connection held during the provider call
        result = provider.generate(request)
    except AIProviderError as exc:
        with session_factory() as db:
            if exc.retryable and not final_attempt:
                db.execute(
                    update(TutorTurn)
                    .where(TutorTurn.id == turn_id)
                    .values(status=SummaryStatus.PENDING)
                )
                db.commit()
                raise
            fail_turn(db, turn_id, exc.code)
        return f"failed:{exc.code}"

    try:
        answer, error = spec.validate(result.text, passages, pages), None
    except spec.TutorError as exc:
        answer, error = None, exc.code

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
        if answer is None:
            db.commit()
            fail_turn(db, turn_id, error)
            return f"failed:{error}"
        db.execute(
            update(TutorTurn)
            .where(TutorTurn.id == turn_id)
            .values(
                status=SummaryStatus.DONE,
                error_code=None,
                answer=answer,
                provider=result.provider,
                model=result.model,
                finished_at=_now(),
            )
        )
        db.commit()
    return "done"
