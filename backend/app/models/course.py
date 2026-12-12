"""Courses, uploaded documents and the shared (content-addressed) file layer.

Access rule (spec §9): stored_files, document_pages and document_chunks are shared
between users and identified by the file's SHA-256. They are NEVER queried directly;
always go through a `documents` row owned by the current user.
"""

import uuid

from sqlalchemy import BigInteger, Boolean, ForeignKey, Integer, String, Text, UniqueConstraint
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, CreatedAt, Timestamps, UUIDPrimaryKey, enum_column
from app.models.enums import DocumentStatus, Language


class Course(UUIDPrimaryKey, Timestamps, Base):
    __tablename__ = "courses"

    user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), index=True
    )
    title: Mapped[str] = mapped_column(String(200))
    subject: Mapped[str | None] = mapped_column(String(120))

    documents: Mapped[list["Document"]] = relationship(
        back_populates="course", cascade="all, delete-orphan"
    )


class StoredFile(UUIDPrimaryKey, CreatedAt, Base):
    """One physical PDF per unique SHA-256 (deduplication, spec §8.7)."""

    __tablename__ = "stored_files"

    sha256: Mapped[str] = mapped_column(String(64), unique=True)
    size_bytes: Mapped[int] = mapped_column(BigInteger)
    mime_type: Mapped[str] = mapped_column(String(100))
    page_count: Mapped[int | None] = mapped_column(Integer)
    storage_key: Mapped[str] = mapped_column(String(500))


class Document(UUIDPrimaryKey, Timestamps, Base):
    """A user's own view of a stored file inside one of their courses."""

    __tablename__ = "documents"

    # user_id is denormalised on purpose: every access check is a single WHERE clause.
    user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), index=True
    )
    course_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("courses.id", ondelete="CASCADE"), index=True
    )
    stored_file_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("stored_files.id", ondelete="RESTRICT"), index=True
    )
    original_filename: Mapped[str] = mapped_column(String(255))
    status: Mapped[DocumentStatus] = mapped_column(
        enum_column(DocumentStatus), default=DocumentStatus.UPLOADED
    )
    detected_language: Mapped[Language | None] = mapped_column(enum_column(Language))

    course: Mapped[Course] = relationship(back_populates="documents")
    stored_file: Mapped[StoredFile] = relationship()


class DocumentPage(UUIDPrimaryKey, CreatedAt, Base):
    __tablename__ = "document_pages"
    __table_args__ = (UniqueConstraint("stored_file_id", "page_number"),)

    stored_file_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("stored_files.id", ondelete="CASCADE"), index=True
    )
    page_number: Mapped[int] = mapped_column(Integer)
    text: Mapped[str | None] = mapped_column(Text)
    has_text_layer: Mapped[bool] = mapped_column(Boolean, default=False)
    ocr_used: Mapped[bool] = mapped_column(Boolean, default=False)
    is_unreadable: Mapped[bool] = mapped_column(Boolean, default=False)


class DocumentChunk(UUIDPrimaryKey, CreatedAt, Base):
    """A passage of the course linked to its pages and positions.

    The `embedding` vector column is added in Phase 4, once the embedding model
    (and therefore the vector dimension) is chosen — see spec §16, point 3.
    """

    __tablename__ = "document_chunks"
    __table_args__ = (UniqueConstraint("stored_file_id", "chunk_index"),)

    stored_file_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("stored_files.id", ondelete="CASCADE"), index=True
    )
    chunk_index: Mapped[int] = mapped_column(Integer)
    page_start: Mapped[int] = mapped_column(Integer)
    page_end: Mapped[int] = mapped_column(Integer)
    # [{"page": 3, "bbox": [l, t, r, b]}, ...] — top-left origin, PDF points.
    bboxes: Mapped[list[dict]] = mapped_column(JSONB, default=list)
    text: Mapped[str] = mapped_column(Text)
    content_hash: Mapped[str] = mapped_column(String(64), index=True)
    token_count: Mapped[int | None] = mapped_column(Integer)
    embedding_model: Mapped[str | None] = mapped_column(String(120))
