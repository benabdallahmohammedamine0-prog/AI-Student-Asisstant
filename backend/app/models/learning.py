"""Generated learning materials: summaries, chapters, visuals, quizzes, flashcards."""

import uuid

from sqlalchemy import Boolean, ForeignKey, Integer, String, Text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, Timestamps, UUIDPrimaryKey, enum_column
from app.models.enums import (
    Language,
    SummaryLength,
    SummaryLevel,
    SummaryMode,
    VisualFormat,
    VisualKind,
)


class Summary(UUIDPrimaryKey, Timestamps, Base):
    """`content` holds the structured blocks of spec §6.4 (origin + citations)."""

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


class Quiz(UUIDPrimaryKey, Timestamps, Base):
    __tablename__ = "quizzes"

    summary_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("summaries.id", ondelete="CASCADE"), index=True
    )
    title: Mapped[str] = mapped_column(String(300))
    questions: Mapped[list[dict]] = mapped_column(JSONB, default=list)


class Flashcard(UUIDPrimaryKey, Timestamps, Base):
    __tablename__ = "flashcards"

    summary_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("summaries.id", ondelete="CASCADE"), index=True
    )
    front: Mapped[str] = mapped_column(Text)
    back: Mapped[str] = mapped_column(Text)
    citations: Mapped[list[dict]] = mapped_column(JSONB, default=list)
