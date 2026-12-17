"""Courses and PDF documents (spec §4.3, §4.4).

Someone else's course or document answers 404 `not_found`, exactly like one that
does not exist: ids cannot be used to probe other accounts.
"""

import uuid
from typing import Annotated
from urllib.parse import quote

from fastapi import APIRouter, File, Form, HTTPException, Path, Query, Response, UploadFile, status

from app.api.deps import (
    AppSettings,
    CurrentUserDep,
    DbSession,
    EnqueueEmbedding,
    EnqueueExtraction,
    Limiter,
    Storage,
    enforce_limits,
)
from app.models.course import Course, Document
from app.models.enums import ExtractionStatus
from app.models.operations import ProcessingJob
from app.pdf.render import pick_width, render_page
from app.pdf.validation import PdfRejected, inspect_pdf
from app.schemas.documents import (
    CourseOut,
    CourseUpdate,
    DocumentOut,
    DocumentSummary,
    JobOut,
    PageOut,
    PagesOut,
)
from app.services import documents as service
from app.services.rate_limit import UPLOAD_PER_USER

router = APIRouter(tags=["courses"])

NOT_FOUND = HTTPException(status.HTTP_404_NOT_FOUND, detail="not_found")
MAX_PAGES_PER_REQUEST = 50


def _job(job: ProcessingJob | None) -> JobOut | None:
    if job is None:
        return None
    return JobOut(
        status=job.status, stage=job.stage, progress=job.progress, error=job.error_message
    )


def _summary(document: Document, job: ProcessingJob | None) -> DocumentSummary:
    return DocumentSummary(
        id=document.id,
        filename=document.original_filename,
        status=document.status,
        page_count=document.stored_file.page_count,
        created_at=document.created_at,
        job=_job(job),
    )


def _course(db: DbSession, course: Course) -> CourseOut:
    jobs = service.latest_jobs(db, [d.id for d in course.documents])
    documents = sorted(course.documents, key=lambda d: d.created_at, reverse=True)
    return CourseOut(
        id=course.id,
        title=course.title,
        subject=course.subject,
        created_at=course.created_at,
        updated_at=course.updated_at,
        documents=[_summary(d, jobs.get(d.id)) for d in documents],
    )


def _document(db: DbSession, document: Document) -> DocumentOut:
    unreadable, ocr_pages = service.page_flags(db, document.stored_file_id)
    return DocumentOut(
        **_summary(document, service.latest_job(db, document.id)).model_dump(),
        course_id=document.course_id,
        course_title=document.course.title,
        size_bytes=document.stored_file.size_bytes,
        language=document.detected_language,
        unreadable_pages=unreadable,
        ocr_pages=ocr_pages,
        search_ready=document.stored_file.embedding_status == ExtractionStatus.DONE,
    )


# --- courses ------------------------------------------------------------------------


@router.get("/courses", response_model=list[CourseOut])
def list_courses(db: DbSession, user: CurrentUserDep) -> list[CourseOut]:
    return [_course(db, c) for c in service.list_courses(db, user)]


@router.get("/courses/{course_id}", response_model=CourseOut)
def get_course(course_id: uuid.UUID, db: DbSession, user: CurrentUserDep) -> CourseOut:
    try:
        return _course(db, service.get_course(db, user, course_id))
    except service.NotFound:
        raise NOT_FOUND from None


@router.patch("/courses/{course_id}", response_model=CourseOut)
def update_course(
    course_id: uuid.UUID, body: CourseUpdate, db: DbSession, user: CurrentUserDep
) -> CourseOut:
    try:
        course = service.update_course(db, user, course_id, title=body.title, subject=body.subject)
    except service.NotFound:
        raise NOT_FOUND from None
    return _course(db, course)


@router.delete("/courses/{course_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_course(
    course_id: uuid.UUID, db: DbSession, storage: Storage, user: CurrentUserDep
) -> Response:
    try:
        service.delete_course(db, storage, user, course_id)
    except service.NotFound:
        raise NOT_FOUND from None
    return Response(status_code=status.HTTP_204_NO_CONTENT)


# --- documents ----------------------------------------------------------------------


@router.post("/documents", response_model=DocumentOut, status_code=status.HTTP_201_CREATED)
def upload_document(
    file: Annotated[UploadFile, File()],
    db: DbSession,
    storage: Storage,
    settings: AppSettings,
    limiter: Limiter,
    enqueue: EnqueueExtraction,
    enqueue_embedding: EnqueueEmbedding,
    user: CurrentUserDep,
    course_id: Annotated[uuid.UUID | None, Form()] = None,
) -> DocumentOut:
    """Upload a PDF. A new course named after the file is created unless `course_id` is given."""
    enforce_limits(limiter, [(UPLOAD_PER_USER, str(user.id))])
    max_bytes = settings.max_upload_mb * 1024 * 1024
    # The body-size middleware already stops oversized requests; read one byte more
    # than allowed so a file of exactly max_bytes + 1 is still caught here.
    data = file.file.read(max_bytes + 1)
    try:
        info = inspect_pdf(data, max_bytes=max_bytes, max_pages=settings.pdf_max_pages)
    except PdfRejected as exc:
        code = status.HTTP_413_CONTENT_TOO_LARGE if exc.code == "file_too_large" else 422
        raise HTTPException(code, detail=exc.code) from None

    try:
        outcome = service.upload_document(
            db,
            storage,
            user=user,
            filename=file.filename or "document.pdf",
            data=data,
            info=info,
            course_id=course_id,
        )
    except service.NotFound:
        raise NOT_FOUND from None
    if outcome.needs_extraction:
        enqueue(outcome.document.stored_file_id)
    elif outcome.document.stored_file.embedding_status == ExtractionStatus.FAILED:
        enqueue_embedding(outcome.document.stored_file_id)
    return _document(db, service.get_document(db, user, outcome.document.id))


@router.get("/documents/{document_id}", response_model=DocumentOut)
def get_document(document_id: uuid.UUID, db: DbSession, user: CurrentUserDep) -> DocumentOut:
    """Status and progress; the web and mobile apps poll this every 2–3 s (spec §5)."""
    try:
        return _document(db, service.get_document(db, user, document_id))
    except service.NotFound:
        raise NOT_FOUND from None


@router.get("/documents/{document_id}/pages", response_model=PagesOut)
def get_pages(
    document_id: uuid.UUID,
    db: DbSession,
    user: CurrentUserDep,
    first: Annotated[int, Query(ge=1)] = 1,
    last: Annotated[int | None, Query(ge=1)] = None,
) -> PagesOut:
    last = min(last or first + MAX_PAGES_PER_REQUEST - 1, first + MAX_PAGES_PER_REQUEST - 1)
    try:
        document, pages = service.get_pages(db, user, document_id, first, last)
    except service.NotFound:
        raise NOT_FOUND from None
    return PagesOut(
        document_id=document.id,
        page_count=document.stored_file.page_count,
        pages=[
            PageOut(
                number=p.page_number,
                width=p.width,
                height=p.height,
                text=p.text,
                has_text_layer=p.has_text_layer,
                ocr_used=p.ocr_used,
                is_unreadable=p.is_unreadable,
                blocks=p.blocks,
            )
            for p in pages
        ],
    )


@router.get("/documents/{document_id}/file")
def get_document_file(
    document_id: uuid.UUID, db: DbSession, storage: Storage, user: CurrentUserDep
) -> Response:
    try:
        document, data = service.read_document_file(db, storage, user, document_id)
    except service.NotFound:
        raise NOT_FOUND from None
    name = quote(document.original_filename)
    return Response(
        content=data,
        media_type="application/pdf",
        headers={
            "Content-Disposition": f"inline; filename*=UTF-8''{name}",
            "Cache-Control": "private, max-age=3600",
            "X-Content-Type-Options": "nosniff",
        },
    )


@router.get("/documents/{document_id}/pages/{number}/image")
def get_page_image(
    document_id: uuid.UUID,
    number: Annotated[int, Path(ge=1)],
    db: DbSession,
    storage: Storage,
    user: CurrentUserDep,
    width: Annotated[int, Query(ge=1, le=4000)] = 720,
) -> Response:
    """One page as a JPEG, for the mobile viewer (the website renders the PDF itself)."""
    try:
        _document, data = service.read_document_file(db, storage, user, document_id)
    except service.NotFound:
        raise NOT_FOUND from None
    image = render_page(data, number, pick_width(width))
    if image is None:
        raise NOT_FOUND
    return Response(
        content=image,
        media_type="image/jpeg",
        headers={"Cache-Control": "private, max-age=3600", "X-Content-Type-Options": "nosniff"},
    )


@router.post("/documents/{document_id}/retry", response_model=DocumentOut)
def retry_document(
    document_id: uuid.UUID,
    db: DbSession,
    settings: AppSettings,
    enqueue: EnqueueExtraction,
    user: CurrentUserDep,
) -> DocumentOut:
    try:
        retried = service.retry_document(
            db, user, document_id, stale_minutes=settings.pdf_stale_minutes
        )
    except service.NotFound:
        raise NOT_FOUND from None
    if retried is None:
        raise HTTPException(status.HTTP_409_CONFLICT, detail="nothing_to_retry")
    document, _job = retried
    if document.stored_file.extraction_status == "pending":
        enqueue(document.stored_file_id)
    return _document(db, service.get_document(db, user, document_id))


@router.delete("/documents/{document_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_document(
    document_id: uuid.UUID, db: DbSession, storage: Storage, user: CurrentUserDep
) -> Response:
    try:
        service.delete_document(db, storage, user, document_id)
    except service.NotFound:
        raise NOT_FOUND from None
    return Response(status_code=status.HTTP_204_NO_CONTENT)
