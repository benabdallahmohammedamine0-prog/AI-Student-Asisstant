"""Runs the PDF extraction for one stored file and records it (spec §5, §8.6).

Called by the Celery task `pdf.extract`. Idempotent: the file is claimed with an
atomic UPDATE, so a duplicate or redelivered message does nothing, and results are
replaced as a whole inside one transaction.

Progress goes to every `processing_jobs` row waiting on this file, so two students
who upload the same PDF watch the same extraction.
"""

from __future__ import annotations

import logging
import tempfile
import uuid
from collections.abc import Callable
from datetime import UTC, datetime, timedelta
from pathlib import Path

from sqlalchemy import delete, or_, select, update
from sqlalchemy.orm import Session, sessionmaker

from app.models.course import Document, DocumentChunk, DocumentPage, StoredFile
from app.models.enums import DocumentStatus, ExtractionStatus, JobStatus, JobType
from app.models.operations import ProcessingJob
from app.pdf.extraction import EXTRACTOR_VERSION, ExtractionFailed, ExtractionResult, extract_pdf
from app.storage.base import StorageProvider

logger = logging.getLogger(__name__)

Extractor = Callable[..., ExtractionResult]


def _now() -> datetime:
    return datetime.now(UTC)


def _waiting_jobs(stored_file_id: uuid.UUID):
    documents = select(Document.id).where(Document.stored_file_id == stored_file_id)
    return (
        ProcessingJob.document_id.in_(documents),
        ProcessingJob.job_type == JobType.EXTRACTION,
        ProcessingJob.status.in_([JobStatus.QUEUED, JobStatus.RUNNING]),
    )


def claim(db: Session, stored_file_id: uuid.UUID, *, stale_minutes: int) -> bool:
    """Mark the file as running if nobody else is working on it. True = it's ours."""
    now = _now()
    claimed = db.scalar(
        update(StoredFile)
        .where(
            StoredFile.id == stored_file_id,
            or_(
                StoredFile.extraction_status == ExtractionStatus.PENDING,
                # A worker that died mid-way leaves "running" behind; take it over.
                (StoredFile.extraction_status == ExtractionStatus.RUNNING)
                & (StoredFile.extraction_started_at < now - timedelta(minutes=stale_minutes)),
            ),
        )
        .values(extraction_status=ExtractionStatus.RUNNING, extraction_started_at=now)
        .returning(StoredFile.id)
    )
    if claimed is not None:
        db.execute(
            update(ProcessingJob)
            .where(*_waiting_jobs(stored_file_id))
            .values(status=JobStatus.RUNNING, stage="starting", progress=1, started_at=now)
        )
    db.commit()
    return claimed is not None


def report_progress(db: Session, stored_file_id: uuid.UUID, stage: str, percent: int) -> None:
    db.execute(
        update(ProcessingJob)
        .where(*_waiting_jobs(stored_file_id))
        .values(status=JobStatus.RUNNING, stage=stage, progress=max(1, min(percent, 99)))
    )
    db.commit()


def save_result(db: Session, stored_file_id: uuid.UUID, result: ExtractionResult) -> None:
    """Replace pages and chunks, then release every document waiting on the file."""
    now = _now()
    db.execute(delete(DocumentChunk).where(DocumentChunk.stored_file_id == stored_file_id))
    db.execute(delete(DocumentPage).where(DocumentPage.stored_file_id == stored_file_id))
    db.add_all(
        DocumentPage(
            stored_file_id=stored_file_id,
            page_number=page.number,
            text=page.text or None,
            has_text_layer=page.has_text_layer,
            ocr_used=page.ocr_used,
            is_unreadable=page.is_unreadable,
            width=page.width,
            height=page.height,
            blocks=page.blocks,
        )
        for page in result.pages
    )
    db.add_all(
        DocumentChunk(
            stored_file_id=stored_file_id,
            chunk_index=chunk.index,
            page_start=chunk.page_start,
            page_end=chunk.page_end,
            bboxes=chunk.bboxes,
            text=chunk.text,
            content_hash=chunk.content_hash,
        )
        for chunk in result.chunks
    )
    db.execute(
        update(StoredFile)
        .where(StoredFile.id == stored_file_id)
        .values(
            extraction_status=ExtractionStatus.DONE,
            extracted_at=now,
            extraction_error=None,
            extractor_version=EXTRACTOR_VERSION,
            detected_language=result.language,
            # New passages: their embeddings must be computed again.
            embedding_status=ExtractionStatus.PENDING,
            embedding_error=None,
            page_count=len(result.pages),
        )
    )
    _finish(db, stored_file_id, DocumentStatus.READY, JobStatus.SUCCEEDED, None, result)
    db.commit()


def mark_failed(db: Session, stored_file_id: uuid.UUID, code: str) -> None:
    db.rollback()
    db.execute(
        update(StoredFile)
        .where(StoredFile.id == stored_file_id)
        .values(extraction_status=ExtractionStatus.FAILED, extraction_error=code)
    )
    _finish(db, stored_file_id, DocumentStatus.FAILED, JobStatus.FAILED, code, None)
    db.commit()


def _finish(
    db: Session,
    stored_file_id: uuid.UUID,
    document_status: DocumentStatus,
    job_status: JobStatus,
    error: str | None,
    result: ExtractionResult | None,
) -> None:
    now = _now()
    db.execute(
        update(ProcessingJob)
        .where(*_waiting_jobs(stored_file_id))
        .values(
            status=job_status,
            stage="done" if error is None else "failed",
            progress=100 if error is None else ProcessingJob.progress,
            error_message=error,
            finished_at=now,
        )
    )
    values: dict = {"status": document_status}
    if result is not None:
        values["detected_language"] = result.language
    db.execute(
        update(Document)
        .where(
            Document.stored_file_id == stored_file_id,
            Document.status == DocumentStatus.PROCESSING,
        )
        .values(**values)
    )


def run_extraction(
    session_factory: sessionmaker[Session],
    storage: StorageProvider,
    stored_file_id: uuid.UUID,
    *,
    stale_minutes: int = 60,
    batch_pages: int = 8,
    extractor: Extractor = extract_pdf,
) -> str:
    """Returns what happened: "skipped", "done" or "failed:<code>"."""
    with session_factory() as db:
        if not claim(db, stored_file_id, stale_minutes=stale_minutes):
            return "skipped"
        storage_key = db.scalar(
            select(StoredFile.storage_key).where(StoredFile.id == stored_file_id)
        )

    last: tuple[str, int] = ("", -1)

    def progress(stage: str, percent: int) -> None:
        nonlocal last
        if (stage, percent) == last:
            return
        last = (stage, percent)
        with session_factory() as db:
            report_progress(db, stored_file_id, stage, percent)

    with session_factory() as db:
        try:
            with tempfile.TemporaryDirectory(prefix="extract-") as tmp:
                # Docling reads from a path; storage may be remote (S3) in production.
                path = Path(tmp) / "document.pdf"
                path.write_bytes(storage.read(storage_key))
                result = extractor(path, batch_pages=batch_pages, on_progress=progress)
            save_result(db, stored_file_id, result)
            return "done"
        except ExtractionFailed as exc:
            mark_failed(db, stored_file_id, exc.code)
            return f"failed:{exc.code}"
        except Exception:
            logger.exception("Extraction crashed for stored file %s", stored_file_id)
            mark_failed(db, stored_file_id, "extraction_failed")
            return "failed:extraction_failed"
