"""Generated learning materials: summaries, chapters, visuals, quizzes, flashcards."""

import uuid
from datetime import datetime

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, CreatedAt, Timestamps, UUIDPrimaryKey, enum_column
from app.models.enums import (
    JobStatus,
    Language,
    SummaryLength,
    SummaryLevel,
    SummaryMode,
    SummaryStatus,
    TutorMode,
    VisualFormat,
    VisualKind,
)


class Summary(UUIDPrimaryKey, Timestamps, Base):
    """`content` holds the structured blocks of spec §6.4 (origin + citations).

    Generated asynchronously (Celery "ai" queue): `status` is polled by the clients.
    """

    __tablename__ = "summaries"

    document_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("documents.id", ondelete="CASCADE"), index=True
    )
    user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), index=True
    )
    language: Mapped[Language] = mapped_column(enum_column(Language))
    level: Mapped[SummaryLevel] = mapped_column(enum_column(SummaryLevel))
    length: Mapped[SummaryLength] = mapped_column(enum_column(SummaryLength))
    mode: Mapped[SummaryMode] = mapped_column(enum_column(SummaryMode))
    content: Mapped[dict] = mapped_column(JSONB, default=dict)
    # Edited summaries are never written back to the shared generation cache.
    is_edited: Mapped[bool] = mapped_column(Boolean, default=False)
    prompt_version: Mapped[str] = mapped_column(String(40))
    provider: Mapped[str] = mapped_column(String(60))
    model: Mapped[str] = mapped_column(String(120))
    status: Mapped[SummaryStatus] = mapped_column(
        enum_column(SummaryStatus), default=SummaryStatus.PENDING
    )
    error_code: Mapped[str | None] = mapped_column(String(60))
    # Shared cache (spec §8.7, §16 n° 6): same file + settings + prompt + model.
    cache_key: Mapped[str | None] = mapped_column(String(64), index=True)
    from_cache: Mapped[bool] = mapped_column(Boolean, default=False)
    # When the user accepted that the course is sent to a provider that may reuse it.
    data_use_accepted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    # Diagrams and mind map (Phase 5): one generation per summary, cached like the summary.
    visuals_status: Mapped[SummaryStatus | None] = mapped_column(
        enum_column(SummaryStatus, name="visuals_status")
    )
    visuals_error_code: Mapped[str | None] = mapped_column(String(60))
    visuals_cache_key: Mapped[str | None] = mapped_column(String(64), index=True)
    visuals_data_use_accepted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    visuals_started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    visuals_finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    # Quiz + flashcards (Phase 6): one generation per summary, cached like the visuals.
    revision_status: Mapped[SummaryStatus | None] = mapped_column(
        enum_column(SummaryStatus, name="revision_status")
    )
    revision_error_code: Mapped[str | None] = mapped_column(String(60))
    revision_cache_key: Mapped[str | None] = mapped_column(String(64), index=True)
    revision_data_use_accepted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    revision_started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    revision_finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    document: Mapped["Document"] = relationship()  # noqa: F821 (string: avoids an import cycle)


class Chapter(UUIDPrimaryKey, Timestamps, Base):
    __tablename__ = "chapters"

    summary_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("summaries.id", ondelete="CASCADE"), index=True
    )
    position: Mapped[int] = mapped_column(Integer)
    title: Mapped[str] = mapped_column(String(300))
    page_start: Mapped[int | None] = mapped_column(Integer)
    page_end: Mapped[int | None] = mapped_column(Integer)
    content: Mapped[dict] = mapped_column(JSONB, default=dict)


class VisualContent(UUIDPrimaryKey, Timestamps, Base):
    """Diagrams and mind maps. Invalid ones are stored for debugging, never displayed."""

    __tablename__ = "visual_content"

    summary_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("summaries.id", ondelete="CASCADE"), index=True
    )
    kind: Mapped[VisualKind] = mapped_column(enum_column(VisualKind))
    format: Mapped[VisualFormat] = mapped_column(enum_column(VisualFormat))
    title: Mapped[str | None] = mapped_column(String(300))
    source: Mapped[str] = mapped_column(Text)
    is_valid: Mapped[bool] = mapped_column(Boolean, default=False)
    validation_error: Mapped[str | None] = mapped_column(Text)
    citations: Mapped[list[dict]] = mapped_column(JSONB, default=list)
    position: Mapped[int] = mapped_column(Integer, default=0)
    caption: Mapped[str | None] = mapped_column(Text)
    # Mind map edited by the student (tree JSON); `source` keeps the generated one.
    edited_source: Mapped[str | None] = mapped_column(Text)
    # Compilations tried (1 = valid at once; up to 1 + 2 repairs for Mermaid).
    attempts: Mapped[int] = mapped_column(Integer, default=1)


class Quiz(UUIDPrimaryKey, Timestamps, Base):
    __tablename__ = "quizzes"

    summary_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("summaries.id", ondelete="CASCADE"), index=True
    )
    title: Mapped[str] = mapped_column(String(300))
    # [{id, question, options[4], answer, explanation, citations}], checked by the server.
    questions: Mapped[list[dict]] = mapped_column(JSONB, default=list)
    # Correct answers out of len(questions); None until the student finishes once.
    last_score: Mapped[int | None] = mapped_column(Integer)
    best_score: Mapped[int | None] = mapped_column(Integer)
    attempts: Mapped[int] = mapped_column(Integer, default=0)


class Flashcard(UUIDPrimaryKey, Timestamps, Base):
    __tablename__ = "flashcards"

    summary_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("summaries.id", ondelete="CASCADE"), index=True
    )
    front: Mapped[str] = mapped_column(Text)
    back: Mapped[str] = mapped_column(Text)
    citations: Mapped[list[dict]] = mapped_column(JSONB, default=list)
    position: Mapped[int] = mapped_column(Integer, default=0)
    # Spaced repetition (FSRS, ADR 0018). `fsrs_card` is py-fsrs's card state; `due_at`
    # is None until the first review (a new card is due at once).
    fsrs_card: Mapped[dict | None] = mapped_column(JSONB)
    due_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), index=True)
    last_reviewed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    reviews: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
    # Set by the scheduler: the card has left the learning steps (FSRS "Review" state).
    known: Mapped[bool] = mapped_column(Boolean, default=False)


class FlashcardReview(UUIDPrimaryKey, Base):
    """One answer to a flashcard: what FSRS learns the student's memory from (ADR 0020).

    No course content, only dates and answers. Goes away with its card, like the scores.
    """

    __tablename__ = "flashcard_reviews"
    __table_args__ = (
        UniqueConstraint("flashcard_id", "number", name="uq_flashcard_reviews_flashcard_id"),
        CheckConstraint("rating BETWEEN 1 AND 4", name="rating"),
        Index("ix_flashcard_reviews_user_id_reviewed_at", "user_id", "reviewed_at"),
    )

    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    flashcard_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("flashcards.id", ondelete="CASCADE"))
    number: Mapped[int] = mapped_column(Integer)  # 1 = the card's first review
    rating: Mapped[int] = mapped_column(Integer)  # FSRS: 1 again, 2 hard, 3 good, 4 easy
    days_since_last: Mapped[int | None] = mapped_column(Integer)
    reviewed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))


class FsrsProfile(Base):
    """FSRS parameters fitted to one student (ADR 0020)."""

    __tablename__ = "fsrs_profiles"

    user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), primary_key=True
    )
    # None: the last fit did no better than the default parameters.
    parameters: Mapped[list[float] | None] = mapped_column(JSONB(none_as_null=True))
    reviews_used: Mapped[int] = mapped_column(Integer)
    fitted_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))


class SummaryExport(UUIDPrimaryKey, CreatedAt, Base):
    """A PDF export (spec §4.9). Only the latest one per summary is kept."""

    __tablename__ = "summary_exports"

    summary_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("summaries.id", ondelete="CASCADE"), index=True
    )
    user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), index=True
    )
    status: Mapped[JobStatus] = mapped_column(enum_column(JobStatus), default=JobStatus.QUEUED)
    error_code: Mapped[str | None] = mapped_column(String(60))
    storage_key: Mapped[str | None] = mapped_column(String(300))
    size_bytes: Mapped[int | None] = mapped_column(Integer)
    page_count: Mapped[int | None] = mapped_column(Integer)
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class TutorTurn(UUIDPrimaryKey, CreatedAt, Base):
    """One question to the AI tutor and its answer (spec §4.7).

    Answered asynchronously (Celery "ai" queue) and polled, like a summary. The
    passages the worker retrieved are stored with the turn, so every page shown can be
    traced back to what the AI read. Never written to the shared generation cache:
    a free-text question is personal.
    """

    __tablename__ = "tutor_turns"
    __table_args__ = (
        CheckConstraint("num_nonnulls(document_id, course_id) = 1", name="one_target"),
    )

    # What the question is about: one PDF, or every PDF of a course. Never both.
    document_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("documents.id", ondelete="CASCADE"), index=True
    )
    course_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("courses.id", ondelete="CASCADE"), index=True
    )
    user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), index=True
    )
    # "simpler" and "example" continue an earlier answer and reuse its passages.
    follow_up_of: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("tutor_turns.id", ondelete="SET NULL")
    )
    mode: Mapped[TutorMode] = mapped_column(enum_column(TutorMode))
    question: Mapped[str] = mapped_column(Text)
    language: Mapped[Language] = mapped_column(enum_column(Language))
    status: Mapped[SummaryStatus] = mapped_column(
        enum_column(SummaryStatus), default=SummaryStatus.PENDING
    )
    error_code: Mapped[str | None] = mapped_column(String(60))
    # Passages given to the AI, best match first: [{"document_id": "...", "chunk": 4}, ...]
    passages: Mapped[list[dict]] = mapped_column(JSONB, default=list)
    # {"in_course": bool, "blocks": [...]} — same block and citation shape as summaries.
    answer: Mapped[dict] = mapped_column(JSONB, default=dict)
    provider: Mapped[str | None] = mapped_column(String(60))
    model: Mapped[str | None] = mapped_column(String(120))
    data_use_accepted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
