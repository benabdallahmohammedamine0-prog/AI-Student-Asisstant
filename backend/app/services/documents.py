"""Courses and documents: upload with deduplication, access rules, deletion (spec §4.3, §4.4).

Access rule (spec §9): shared rows (`stored_files`, pages, chunks) are only ever
reached through a `documents` row whose `user_id` is the current user. Every
function here takes the user and filters on it; a document of someone else is
reported as "not found", never "forbidden", so ids cannot be probed.

Locking (see the tests in tests/test_documents.py):
- upload takes FOR SHARE on the stored file: the extraction task's final UPDATE waits
  for it, so a new document can never miss the "extraction finished" step;
- orphan collection takes FOR UPDATE and deletes the bytes before committing, so a
  concurrent upload of the same PDF waits on the unique index instead of losing them.
"""

from __future__ import annotations

import re
import unicodedata
import uuid
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta

from sqlalchemy import delete, func, select
from sqlalchemy.dialects.postgresql import distinct_on
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.orm import Session, selectinload

from app.core.security import verify_password
from app.models.course import Course, Document, DocumentPage, StoredFile
from app.models.enums import DocumentStatus, ExtractionStatus, JobStatus, JobType
from app.models.learning import Summary, SummaryExport, TutorTurn
from app.models.operations import ProcessingJob
from app.models.user import User
from app.pdf.extraction import EXTRACTOR_VERSION
from app.pdf.validation import PdfInfo
from app.storage.base import StorageProvider
from app.storage.local import key_for_sha256


class NotFound(Exception):
    pass


class WrongPassword(Exception):
    pass


def _now() -> datetime:
    return datetime.now(UTC)


# --- names --------------------------------------------------------------------------


def clean_filename(name: str | None) -> str:
    # Browsers send a bare name, but never trust it: drop any path and control chars.
    name = (name or "").replace("\\", "/").rsplit("/", 1)[-1]
    name = "".join(c for c in name if unicodedata.category(c)[0] != "C").strip()
    return (name or "document.pdf")[:255]


def course_title_from_filename(filename: str) -> str:
    stem = re.sub(r"\.pdf$", "", filename, flags=re.IGNORECASE)
    stem = re.sub(r"[_\s]+", " ", stem).strip(" -.")
    return (stem or "Cours")[:200]


# --- courses ------------------------------------------------------------------------


def _owned_course(db: Session, user: User, course_id: uuid.UUID) -> Course:
    course = db.scalar(select(Course).where(Course.id == course_id, Course.user_id == user.id))
    if course is None:
        raise NotFound
    return course


def list_courses(db: Session, user: User) -> list[Course]:
    return list(
        db.scalars(
            select(Course)
            .where(Course.user_id == user.id)
            .options(selectinload(Course.documents).selectinload(Document.stored_file))
            .order_by(Course.updated_at.desc())
        )
    )


def get_course(db: Session, user: User, course_id: uuid.UUID) -> Course:
    course = db.scalar(
        select(Course)
        .where(Course.id == course_id, Course.user_id == user.id)
        .options(selectinload(Course.documents).selectinload(Document.stored_file))
    )
    if course is None:
        raise NotFound
    return course


def update_course(
    db: Session, user: User, course_id: uuid.UUID, *, title: str | None, subject: str | None
) -> Course:
    course = _owned_course(db, user, course_id)
    if title is not None:
        course.title = title
    if subject is not None:
        course.subject = subject or None
    db.commit()
    return get_course(db, user, course_id)


def delete_course(db: Session, storage: StorageProvider, user: User, course_id: uuid.UUID) -> None:
    course = _owned_course(db, user, course_id)
    file_ids = set(
        db.scalars(select(Document.stored_file_id).where(Document.course_id == course.id))
    )
    delete_export_files(
        db,
        storage,
        Summary.document_id.in_(select(Document.id).where(Document.course_id == course.id)),
    )
    db.delete(course)  # documents and their jobs go with it (FK ON DELETE CASCADE)
    db.flush()
    collect_orphan_files(db, storage, file_ids)
    db.commit()


# --- upload -------------------------------------------------------------------------


@dataclass
class UploadOutcome:
    document: Document
    job: ProcessingJob
    needs_extraction: bool  # the caller must enqueue the extraction task after commit


def _lock_or_create_stored_file(
    db: Session, storage: StorageProvider, info: PdfInfo, data: bytes
) -> StoredFile:
    key = key_for_sha256(info.sha256)
    for _ in range(3):
        db.execute(
            pg_insert(StoredFile)
            .values(
                id=uuid.uuid4(),
                sha256=info.sha256,
                size_bytes=info.size_bytes,
                mime_type="application/pdf",
                page_count=info.page_count,
                storage_key=key,
                extraction_status=ExtractionStatus.PENDING,
            )
            .on_conflict_do_nothing(index_elements=["sha256"])
        )
        stored = db.scalar(
            select(StoredFile)
            .where(StoredFile.sha256 == info.sha256)
            .with_for_update(read=True)  # FOR SHARE
            .execution_options(populate_existing=True)
        )
        if stored is not None:
            # Content-addressed: writing the same bytes again is harmless, and it
            # repairs a file whose bytes were lost (e.g. a failed orphan cleanup).
            if not storage.exists(stored.storage_key):
                storage.save(stored.storage_key, data)
            return stored
    raise RuntimeError("stored file vanished three times in a row")


def upload_document(
    db: Session,
    storage: StorageProvider,
    *,
    user: User,
    filename: str,
    data: bytes,
    info: PdfInfo,
    course_id: uuid.UUID | None,
) -> UploadOutcome:
    filename = clean_filename(filename)
    if course_id is not None:
        course = _owned_course(db, user, course_id)
    else:
        course = Course(user_id=user.id, title=course_title_from_filename(filename))
        db.add(course)
        db.flush()

    stored = _lock_or_create_stored_file(db, storage, info, data)

    outdated = (
        stored.extraction_status == ExtractionStatus.DONE
        and stored.extractor_version != EXTRACTOR_VERSION
    )
    if stored.extraction_status == ExtractionStatus.FAILED or outdated:
        # Another try: the file may have failed on an older version of the extractor.
        # The row is only share-locked here, so flip it with an UPDATE ... WHERE.
        db.execute(
            StoredFile.__table__.update()
            .where(
                StoredFile.id == stored.id,
                StoredFile.extraction_status.in_([ExtractionStatus.FAILED, ExtractionStatus.DONE]),
            )
            .values(extraction_status=ExtractionStatus.PENDING, extraction_error=None)
        )
        db.refresh(stored)

    now = _now()
    reused = stored.extraction_status == ExtractionStatus.DONE
    document = Document(
        user_id=user.id,
        course_id=course.id,
        stored_file_id=stored.id,
        original_filename=filename,
        status=DocumentStatus.READY if reused else DocumentStatus.PROCESSING,
        detected_language=stored.detected_language if reused else None,
    )
    db.add(document)
    db.flush()
    job = ProcessingJob(
        document_id=document.id,
        job_type=JobType.EXTRACTION,
        status=JobStatus.SUCCEEDED if reused else JobStatus.QUEUED,
        stage="reused" if reused else "queued",
        progress=100 if reused else 0,
        started_at=now if reused else None,
        finished_at=now if reused else None,
    )
    db.add(job)
    course.updated_at = now
    db.commit()
    db.refresh(document)
    return UploadOutcome(
        document=document,
        job=job,
        needs_extraction=stored.extraction_status == ExtractionStatus.PENDING,
    )


# --- documents ----------------------------------------------------------------------


def get_document(db: Session, user: User, document_id: uuid.UUID) -> Document:
    document = db.scalar(
        select(Document)
        .where(Document.id == document_id, Document.user_id == user.id)
        .options(selectinload(Document.stored_file), selectinload(Document.course))
    )
    if document is None:
        raise NotFound
    return document


def latest_job(db: Session, document_id: uuid.UUID) -> ProcessingJob | None:
    return db.scalar(
        select(ProcessingJob)
        .where(ProcessingJob.document_id == document_id)
        .order_by(ProcessingJob.created_at.desc())
        .limit(1)
    )


def latest_jobs(db: Session, document_ids: list[uuid.UUID]) -> dict[uuid.UUID, ProcessingJob]:
    if not document_ids:
        return {}
    jobs = db.scalars(
        select(ProcessingJob)
        .where(ProcessingJob.document_id.in_(document_ids))
        .order_by(ProcessingJob.document_id, ProcessingJob.created_at.desc())
        .ext(distinct_on(ProcessingJob.document_id))
    )
    return {job.document_id: job for job in jobs}


def page_flags(db: Session, stored_file_id: uuid.UUID) -> tuple[list[int], int]:
    """(unreadable page numbers, number of OCR'd pages) for a file."""
    rows = db.execute(
        select(DocumentPage.page_number, DocumentPage.is_unreadable, DocumentPage.ocr_used)
        .where(DocumentPage.stored_file_id == stored_file_id)
        .order_by(DocumentPage.page_number)
    ).all()
    return [r.page_number for r in rows if r.is_unreadable], sum(r.ocr_used for r in rows)


def get_pages(
    db: Session, user: User, document_id: uuid.UUID, first: int, last: int
) -> tuple[Document, list[DocumentPage]]:
    document = get_document(db, user, document_id)
    pages = list(
        db.scalars(
            select(DocumentPage)
            .where(
                DocumentPage.stored_file_id == document.stored_file_id,
                DocumentPage.page_number.between(first, last),
            )
            .order_by(DocumentPage.page_number)
        )
    )
    return document, pages


def read_document_file(
    db: Session, storage: StorageProvider, user: User, document_id: uuid.UUID
) -> tuple[Document, bytes]:
    document = get_document(db, user, document_id)
    return document, storage.read(document.stored_file.storage_key)


def delete_document(
    db: Session, storage: StorageProvider, user: User, document_id: uuid.UUID
) -> None:
    document = get_document(db, user, document_id)
    file_id = document.stored_file_id
    delete_export_files(db, storage, Summary.document_id == document.id)
    # Course-wide tutor answers that read this PDF quote it: they go with it. (Questions
    # about this PDF alone are removed by the foreign key.)
    db.execute(
        delete(TutorTurn).where(
            TutorTurn.course_id == document.course_id,
            TutorTurn.passages.contains([{"document_id": str(document.id)}]),
        )
    )
    db.delete(document)
    db.flush()
    collect_orphan_files(db, storage, {file_id})
    db.commit()


def retry_document(
    db: Session, user: User, document_id: uuid.UUID, *, stale_minutes: int
) -> tuple[Document, ProcessingJob] | None:
    """Queue a new extraction for a failed (or stuck) document. None = nothing to retry."""
    document = get_document(db, user, document_id)
    stored = document.stored_file
    stuck = (
        stored.extraction_status == ExtractionStatus.RUNNING
        and stored.extraction_started_at is not None
        and stored.extraction_started_at < _now() - timedelta(minutes=stale_minutes)
    )
    if document.status != DocumentStatus.FAILED and not stuck:
        return None
    if stored.extraction_status in (ExtractionStatus.FAILED, ExtractionStatus.RUNNING):
        stored.extraction_status = ExtractionStatus.PENDING
        stored.extraction_error = None
    document.status = (
        DocumentStatus.READY
        if stored.extraction_status == ExtractionStatus.DONE
        else DocumentStatus.PROCESSING
    )
    job = ProcessingJob(
        document_id=document.id,
        job_type=JobType.EXTRACTION,
        status=JobStatus.QUEUED,
        stage="queued",
        progress=0,
    )
    if document.status == DocumentStatus.READY:  # another upload finished it meanwhile
        job.status, job.stage, job.progress = JobStatus.SUCCEEDED, "reused", 100
    db.add(job)
    db.commit()
    return document, job


# --- cleanup ------------------------------------------------------------------------


def delete_export_files(db: Session, storage: StorageProvider, *where) -> None:
    """Delete the exported PDFs of the matching summaries (their rows go by cascade)."""
    keys = db.scalars(
        select(SummaryExport.storage_key)
        .join(Summary, Summary.id == SummaryExport.summary_id)
        .where(SummaryExport.storage_key.is_not(None), *where)
    ).all()
    for key in keys:
        storage.delete(key)


def collect_orphan_files(db: Session, storage: StorageProvider, file_ids: set[uuid.UUID]) -> None:
    """Delete stored files no document points to any more (bytes, pages, chunks).

    Runs inside the caller's transaction, after its documents were deleted and flushed.
    """
    for file_id in file_ids:
        stored = db.scalar(select(StoredFile).where(StoredFile.id == file_id).with_for_update())
        if stored is None:
            continue
        in_use = db.scalar(
            select(func.count()).select_from(Document).where(Document.stored_file_id == file_id)
        )
        if in_use:
            continue
        # Bytes first, row second, both before commit: see the module docstring.
        storage.delete(stored.storage_key)
        db.execute(delete(StoredFile).where(StoredFile.id == file_id))


def delete_account(db: Session, storage: StorageProvider, user: User, *, password: str) -> None:
    """Right to erasure (spec §10.1): the account, its courses, documents and files."""
    if not verify_password(password, user.password_hash):
        raise WrongPassword
    file_ids = set(db.scalars(select(Document.stored_file_id).where(Document.user_id == user.id)))
    delete_export_files(db, storage, Summary.user_id == user.id)
    db.delete(user)  # sessions, preferences, courses, documents… cascade in the database
    db.flush()
    collect_orphan_files(db, storage, file_ids)
    db.commit()
