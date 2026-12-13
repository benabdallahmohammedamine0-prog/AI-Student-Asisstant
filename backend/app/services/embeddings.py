"""Passage embeddings (BGE-M3, spec §16 n° 3) and semantic search in a document.

Embeddings are computed once per stored file, after extraction, and shared by every
document pointing to that file — like the extraction itself.
"""

import uuid

from sqlalchemy import select, update
from sqlalchemy.orm import Session, sessionmaker

from app.ai.base import EmbeddingProvider
from app.models.course import Document, DocumentChunk, StoredFile
from app.models.enums import ExtractionStatus
from app.models.user import User
from app.services.documents import NotFound

SNIPPET_CHARS = 420


class SearchNotReady(Exception):
    pass


def run_embeddings(
    session_factory: sessionmaker[Session], provider: EmbeddingProvider, stored_file_id: uuid.UUID
) -> str:
    """Embed every passage of one file. Returns "done", "skipped" or "failed:<code>"."""
    with session_factory() as db:
        claimed = db.execute(
            update(StoredFile)
            .where(
                StoredFile.id == stored_file_id,
                StoredFile.extraction_status == ExtractionStatus.DONE,
                StoredFile.embedding_status.in_(
                    [ExtractionStatus.PENDING, ExtractionStatus.FAILED]
                ),
            )
            .values(embedding_status=ExtractionStatus.RUNNING, embedding_error=None)
            .returning(StoredFile.id)
        ).first()
        db.commit()
        if claimed is None:
            return "skipped"
        rows = db.execute(
            select(DocumentChunk.id, DocumentChunk.text)
            .where(DocumentChunk.stored_file_id == stored_file_id)
            .order_by(DocumentChunk.chunk_index)
        ).all()

    try:
        vectors = provider.embed([text for _, text in rows]) if rows else []
    except Exception:  # model download or inference failure: keep the code, not the trace
        with session_factory() as db:
            db.execute(
                update(StoredFile)
                .where(StoredFile.id == stored_file_id)
                .values(
                    embedding_status=ExtractionStatus.FAILED, embedding_error="embedding_failed"
                )
            )
            db.commit()
        return "failed:embedding_failed"

    with session_factory() as db:
        for (chunk_id, _), vector in zip(rows, vectors, strict=True):
            db.execute(
                update(DocumentChunk)
                .where(DocumentChunk.id == chunk_id)
                .values(embedding=vector, embedding_model=provider.model)
            )
        db.execute(
            update(StoredFile)
            .where(StoredFile.id == stored_file_id)
            .values(embedding_status=ExtractionStatus.DONE)
        )
        db.commit()
    return "done"


def search_document(
    db: Session,
    user: User,
    document_id: uuid.UUID,
    query: str,
    provider: EmbeddingProvider,
    *,
    limit: int = 8,
) -> list[dict]:
    document = db.scalar(
        select(Document).where(Document.id == document_id, Document.user_id == user.id)
    )
    if document is None:
        raise NotFound
    stored = db.get(StoredFile, document.stored_file_id)
    if stored is None or stored.embedding_status != ExtractionStatus.DONE:
        raise SearchNotReady
    vector = provider.embed_query(query)
    distance = DocumentChunk.embedding.cosine_distance(vector)
    rows = db.execute(
        select(
            DocumentChunk.chunk_index,
            DocumentChunk.page_start,
            DocumentChunk.page_end,
            DocumentChunk.text,
            DocumentChunk.bboxes,
            distance.label("distance"),
        )
        .where(
            DocumentChunk.stored_file_id == stored.id,
            DocumentChunk.embedding.is_not(None),
            DocumentChunk.embedding_model == provider.model,
        )
        .order_by(distance)
        .limit(limit)
    ).all()
    return [
        {
            "chunk_index": r.chunk_index,
            "page_start": r.page_start,
            "page_end": r.page_end,
            "text": r.text[:SNIPPET_CHARS],
            "bbox": (r.bboxes or [None])[0],
            "score": round(1 - float(r.distance), 4),
        }
        for r in rows
    ]


def embedding_status(db: Session, stored_file_id: uuid.UUID) -> ExtractionStatus:
    return db.scalar(select(StoredFile.embedding_status).where(StoredFile.id == stored_file_id))
