"""Courses, uploaded documents and the shared (content-addressed) file layer.

Access rule (spec §9): stored_files, document_pages and document_chunks are shared
between users and identified by the file's SHA-256. They are NEVER queried directly;
always go through a `documents` row owned by the current user.
"""

import uuid
from datetime import datetime

from pgvector.sqlalchemy import Vector
from sqlalchemy import (
    BigInteger,
    Boolean,
    DateTime,
    Float,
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
from app.models.enums import DocumentStatus, ExtractionStatus, Language

# Fixed by migration 0004; changing the model means a new migration and re-embedding.
EMBEDDING_DIMENSION = 1024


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

    # Extraction is done once per file and shared by every document that points to it.
    extraction_status: Mapped[ExtractionStatus] = mapped_column(
        enum_column(ExtractionStatus), default=ExtractionStatus.PENDING
    )
    extraction_started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    extracted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    # Short machine-readable code (e.g. "pdf_unreadable"), never a stack trace.
    extraction_error: Mapped[str | None] = mapped_column(String(60))
    # Bumped when the extraction code changes, so old results can be recomputed.
    extractor_version: Mapped[str | None] = mapped_column(String(40))
    detected_language: Mapped[Language | None] = mapped_column(
        enum_column(Language, name="detected_language")
    )
    # Embeddings run after extraction (phase 4); search waits for "done".
    embedding_status: Mapped[ExtractionStatus] = mapped_column(
        enum_column(ExtractionStatus, name="embedding_status"), default=ExtractionStatus.PENDING
    )
    embedding_error: Mapped[str | None] = mapped_column(String(60))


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
    # Page size in PDF points; block boxes below use a top-left origin (spec §4.4).
    width: Mapped[float | None] = mapped_column(Float)
    height: Mapped[float | None] = mapped_column(Float)
    # [{"type": "heading", "text": "...", "level": 2, "bbox": [l, t, r, b]}, ...]
    blocks: Mapped[list[dict]] = mapped_column(JSONB, default=list)


class DocumentChunk(UUIDPrimaryKey, CreatedAt, Base):
    """A passage of the course linked to its pages and positions.

    `embedding` is BGE-M3 (1024 dimensions, unit length; spec §16 n° 3), searched with
    cosine distance through an HNSW index.
    """

    __tablename__ = "document_chunks"
    __table_args__ = (
        UniqueConstraint("stored_file_id", "chunk_index"),
        Index(
            "ix_document_chunks_embedding",
            "embedding",
            postgresql_using="hnsw",
            postgresql_ops={"embedding": "vector_cosine_ops"},
        ),
    )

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
    embedding: Mapped[list[float] | None] = mapped_column(Vector(EMBEDDING_DIMENSION))
