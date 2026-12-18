"""AI tutor (spec §4.7): questions on one PDF or a whole course, proven with its pages.

Flow, like the other generations: the API checks access, readiness, consent and the
daily quota, stores a pending turn and queues `ai.tutor`. The task finds the passages
closest to the question (pgvector, BGE-M3), makes one AI call and keeps only checked
citations. Tutor answers are personal: never written to the shared generation cache.
"""

from __future__ import annotations

import uuid
from dataclasses import dataclass
from datetime import timedelta

from sqlalchemy import ColumnElement, Row, or_, select, tuple_, update
from sqlalchemy.orm import Session, sessionmaker

from app.ai import tutor as spec
from app.ai.base import AIProvider, AIProviderError, EmbeddingProvider
from app.ai.factory import ai_is_configured
from app.ai.summary import PageInfo, Passage
from app.core.config import Settings
from app.models.course import Course, Document, DocumentChunk, DocumentPage, StoredFile
from app.models.enums import ExtractionStatus, Language, SummaryStatus, TutorMode
from app.models.learning import TutorTurn
from app.models.user import User
from app.services.documents import NotFound
from app.services.summaries import SummaryRefused, _log_usage, _now, generations_used_today

PASSAGES = 6  # closest passages given to the AI
COURSE_PASSAGES = 10  # more room when the answer may be spread over several PDFs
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


def _owned_course(db: Session, user: User, course_id: uuid.UUID) -> Course:
    course = db.scalar(select(Course).where(Course.id == course_id, Course.user_id == user.id))
    if course is None:
        raise NotFound
    return course


@dataclass(frozen=True)
class Scope:
    """What a conversation is about: one PDF, or every PDF of a course."""

    document_id: uuid.UUID | None = None
    course_id: uuid.UUID | None = None

    def check_owner(self, db: Session, user: User) -> None:
        if self.course_id is not None:
            _owned_course(db, user, self.course_id)
        else:
            _owned_document(db, user, self.document_id)

    @property
    def turns(self) -> ColumnElement[bool]:
        if self.course_id is not None:
            return TutorTurn.course_id == self.course_id
        return TutorTurn.document_id == self.document_id

    def files(self, db: Session, user_id: uuid.UUID) -> dict[uuid.UUID, uuid.UUID]:
        """Searchable files of this scope: {stored_file_id: document_id}.

        Goes through the student's own documents (access rule, spec §9). A file imported
        twice in a course is read once, under its first document.
        """
        wanted = (
            Document.course_id == self.course_id
            if self.course_id is not None
            else Document.id == self.document_id
        )
        rows = db.execute(
            select(Document.stored_file_id, Document.id)
            .join(StoredFile, StoredFile.id == Document.stored_file_id)
            .where(
                wanted,
                Document.user_id == user_id,
                StoredFile.embedding_status == ExtractionStatus.DONE,
            )
            .order_by(Document.created_at, Document.id)
        ).all()
        files: dict[uuid.UUID, uuid.UUID] = {}
        for stored_file_id, document_id in rows:
            files.setdefault(stored_file_id, document_id)
        return files


def ask(
    db: Session,
    user: User,
    scope: Scope,
    *,
    question: str,
    mode: TutorMode,
    follow_up_of: uuid.UUID | None,
    language: Language,
    accept_data_use: bool,
    settings: Settings,
) -> TutorTurn:
    """Store a pending turn. Raises NotFound or SummaryRefused (code for the UI)."""
    scope.check_owner(db, user)
    if not scope.files(db, user.id):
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
                scope.turns,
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
        document_id=scope.document_id,
        course_id=scope.course_id,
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


def list_turns(db: Session, user: User, scope: Scope) -> list[TutorTurn]:
    scope.check_owner(db, user)
    rows = db.scalars(
        select(TutorTurn)
        .where(scope.turns, TutorTurn.user_id == user.id)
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


def clear_turns(db: Session, user: User, scope: Scope) -> None:
    """Forget one conversation (questions are personal data)."""
    scope.check_owner(db, user)
    for turn in db.scalars(
        select(TutorTurn).where(
            scope.turns,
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


# A passage in the shared file layer: (stored_file_id, chunk_index).
type ChunkKey = tuple[uuid.UUID, int]


def _chunk_rows(db: Session, keys: list[ChunkKey]) -> list[Row]:
    rows = db.execute(
        select(
            DocumentChunk.stored_file_id,
            DocumentChunk.chunk_index,
            DocumentChunk.page_start,
            DocumentChunk.page_end,
            DocumentChunk.text,
            DocumentChunk.bboxes,
        ).where(tuple_(DocumentChunk.stored_file_id, DocumentChunk.chunk_index).in_(keys))
    ).all()
    by_key = {(r.stored_file_id, r.chunk_index): r for r in rows}
    return [by_key[k] for k in keys if k in by_key]  # best match first


def _closest(
    db: Session,
    stored_file_ids: list[uuid.UUID],
    question: str,
    embedder: EmbeddingProvider,
    limit: int,
) -> list[ChunkKey]:
    distance = DocumentChunk.embedding.cosine_distance(embedder.embed_query(question))
    rows = db.execute(
        select(DocumentChunk.stored_file_id, DocumentChunk.chunk_index)
        .where(
            DocumentChunk.stored_file_id.in_(stored_file_ids),
            DocumentChunk.embedding.is_not(None),
            DocumentChunk.embedding_model == embedder.model,
        )
        .order_by(distance)
        .limit(limit)
    )
    return [(r.stored_file_id, r.chunk_index) for r in rows]


def _same_passages(parent: TutorTurn, files: dict[uuid.UUID, uuid.UUID]) -> list[ChunkKey]:
    """What the earlier answer read, minus PDFs that are gone since."""
    by_document = {str(document_id): stored for stored, document_id in files.items()}
    return [
        (by_document[p["document_id"]], p["chunk"])
        for p in parent.passages or []
        if p["document_id"] in by_document
    ]


def _scope_of(turn: TutorTurn) -> Scope:
    return Scope(document_id=turn.document_id, course_id=turn.course_id)


def _history(db: Session, turn: TutorTurn) -> list[spec.PreviousTurn]:
    if turn.follow_up_of is not None:
        parent = db.get(TutorTurn, turn.follow_up_of)
        earlier = [parent] if parent is not None else []
    else:
        earlier = list(
            db.scalars(
                select(TutorTurn)
                .where(
                    _scope_of(turn).turns,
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
        files = _scope_of(turn).files(db, turn.user_id)
        parent = db.get(TutorTurn, turn.follow_up_of) if turn.follow_up_of else None
        try:
            found = _same_passages(parent, files) if parent is not None else []
            if not found and files:
                limit = COURSE_PASSAGES if turn.course_id is not None else PASSAGES
                found = _closest(db, list(files), turn.question, embedder, limit)
        except Exception:  # model loading or inference failure: keep the code, not the trace
            fail_turn(db, turn_id, "search_failed")
            return "failed:search_failed"
        rows = _chunk_rows(db, found)
        if not rows:
            fail_turn(db, turn_id, "no_text")
            return "failed:no_text"
        passages = [
            Passage(
                label=f"c{i + 1}",
                index=r.chunk_index,
                page_start=r.page_start,
                page_end=r.page_end,
                text=r.text,
                bboxes=r.bboxes,
                source=str(files[r.stored_file_id]),
            )
            for i, r in enumerate(rows)
        ]
        wanted = {(r.stored_file_id, n) for r in rows for n in range(r.page_start, r.page_end + 1)}
        pages = [
            PageInfo(
                number=pg.page_number,
                blocks=pg.blocks or [],
                is_unreadable=pg.is_unreadable,
                source=str(files[pg.stored_file_id]),
            )
            for pg in db.scalars(
                select(DocumentPage).where(
                    tuple_(DocumentPage.stored_file_id, DocumentPage.page_number).in_(wanted)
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
            .values(passages=[{"document_id": p.source, "chunk": p.index} for p in passages])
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
