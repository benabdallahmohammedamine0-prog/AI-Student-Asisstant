"""AI summaries (spec §4.5, §6) and search inside a document.

Someone else's summary or document answers 404 `not_found`.
"""

import uuid
from typing import Annotated

from fastapi import APIRouter, HTTPException, Query, Response, status

from app.api.deps import (
    AppSettings,
    CurrentUserDep,
    DbSession,
    Embedder,
    EnqueueEmbedding,
    EnqueueSummary,
    Limiter,
    Storage,
    enforce_limits,
)
from app.models.learning import Summary
from app.schemas.summaries import (
    AIStatusOut,
    BlockEdit,
    ReportCreate,
    SearchOut,
    SummaryCreate,
    SummaryItem,
    SummaryOut,
)
from app.services import embeddings as search_service
from app.services import summaries as service
from app.services.documents import NotFound
from app.services.rate_limit import REPORT_PER_USER, SEARCH_PER_USER, SUMMARY_PER_USER

router = APIRouter(tags=["summaries"])

NOT_FOUND = HTTPException(status.HTTP_404_NOT_FOUND, detail="not_found")
REFUSAL_STATUS = {
    "document_not_ready": status.HTTP_409_CONFLICT,
    "nothing_to_retry": status.HTTP_409_CONFLICT,
    "summary_not_ready": status.HTTP_409_CONFLICT,
    "ai_not_configured": status.HTTP_503_SERVICE_UNAVAILABLE,
    "consent_required": status.HTTP_422_UNPROCESSABLE_CONTENT,
    "ai_quota_reached": status.HTTP_429_TOO_MANY_REQUESTS,
    "export_not_ready": status.HTTP_409_CONFLICT,
    "answers_mismatch": status.HTTP_422_UNPROCESSABLE_CONTENT,
    "search_not_ready": status.HTTP_409_CONFLICT,
    "answer_not_ready": status.HTTP_409_CONFLICT,
    "tutor_busy": status.HTTP_409_CONFLICT,
    "question_required": status.HTTP_422_UNPROCESSABLE_CONTENT,
    "follow_up_required": status.HTTP_422_UNPROCESSABLE_CONTENT,
}


def _refused(exc: service.SummaryRefused) -> HTTPException:
    return HTTPException(REFUSAL_STATUS.get(exc.code, 400), detail=exc.code)


def _item(summary: Summary) -> dict:
    document = summary.document
    return dict(
        id=summary.id,
        document_id=summary.document_id,
        document_filename=document.original_filename,
        course_id=document.course_id,
        course_title=document.course.title,
        title=(summary.content or {}).get("title") or None,
        language=summary.language,
        level=summary.level,
        length=summary.length,
        status=summary.status,
        error_code=summary.error_code,
        from_cache=summary.from_cache,
        is_edited=summary.is_edited,
        is_mock=summary.provider == "mock",
        created_at=summary.created_at,
    )


def _out(summary: Summary) -> SummaryOut:
    return SummaryOut(
        **_item(summary),
        provider=summary.provider,
        model=summary.model,
        prompt_version=summary.prompt_version,
        finished_at=summary.finished_at,
        content=summary.content or {},
    )


@router.get("/ai/status", response_model=AIStatusOut)
def ai_status(db: DbSession, settings: AppSettings, user: CurrentUserDep) -> AIStatusOut:
    """What the UI must tell the user before a generation: provider, consent, quota."""
    return AIStatusOut(**service.ai_status(db, user, settings))


@router.post("/documents/{document_id}/summaries", response_model=SummaryOut)
def create_summary(
    document_id: uuid.UUID,
    body: SummaryCreate,
    response: Response,
    db: DbSession,
    settings: AppSettings,
    limiter: Limiter,
    enqueue: EnqueueSummary,
    user: CurrentUserDep,
) -> SummaryOut:
    """201 with a pending summary to poll, or 200 with a ready one (shared cache)."""
    enforce_limits(limiter, [(SUMMARY_PER_USER, str(user.id))])
    params = service.SummaryParams(
        language=body.language.value, level=body.level, length=body.length
    )
    try:
        summary, needs_task = service.request_summary(
            db,
            user,
            document_id,
            params,
            accept_data_use=body.accept_data_use,
            settings=settings,
        )
    except NotFound:
        raise NOT_FOUND from None
    except service.SummaryRefused as exc:
        raise _refused(exc) from None
    if needs_task:
        enqueue(summary.id)
        response.status_code = status.HTTP_201_CREATED
    return _out(service.get_summary(db, user, summary.id))


@router.get("/documents/{document_id}/summaries", response_model=list[SummaryItem])
def list_document_summaries(
    document_id: uuid.UUID, db: DbSession, user: CurrentUserDep
) -> list[SummaryItem]:
    return [SummaryItem(**_item(s)) for s in service.list_summaries(db, user, document_id)]


@router.get("/summaries", response_model=list[SummaryItem])
def list_summaries(db: DbSession, user: CurrentUserDep) -> list[SummaryItem]:
    return [SummaryItem(**_item(s)) for s in service.list_summaries(db, user)]


@router.get("/summaries/{summary_id}", response_model=SummaryOut)
def get_summary(summary_id: uuid.UUID, db: DbSession, user: CurrentUserDep) -> SummaryOut:
    """Polled every 2.5 s while the status is pending or running."""
    try:
        return _out(service.get_summary(db, user, summary_id))
    except NotFound:
        raise NOT_FOUND from None


@router.post("/summaries/{summary_id}/retry", response_model=SummaryOut)
def retry_summary(
    summary_id: uuid.UUID,
    db: DbSession,
    settings: AppSettings,
    enqueue: EnqueueSummary,
    user: CurrentUserDep,
) -> SummaryOut:
    try:
        summary = service.retry_summary(db, user, summary_id, settings)
    except NotFound:
        raise NOT_FOUND from None
    except service.SummaryRefused as exc:
        raise _refused(exc) from None
    enqueue(summary.id)
    return _out(service.get_summary(db, user, summary_id))


@router.patch("/summaries/{summary_id}/blocks/{block_id}")
def edit_block(
    summary_id: uuid.UUID, block_id: str, body: BlockEdit, db: DbSession, user: CurrentUserDep
) -> dict:
    try:
        return service.edit_block(
            db, user, summary_id, block_id[:60], text=body.text, items=body.items
        )
    except NotFound:
        raise NOT_FOUND from None
    except service.SummaryRefused as exc:
        raise _refused(exc) from None


@router.post("/summaries/{summary_id}/reports", status_code=status.HTTP_201_CREATED)
def report_error(
    summary_id: uuid.UUID,
    body: ReportCreate,
    db: DbSession,
    limiter: Limiter,
    user: CurrentUserDep,
) -> dict:
    """'Signaler une erreur' (spec §6.3). Reports feed the evaluation set."""
    enforce_limits(limiter, [(REPORT_PER_USER, str(user.id))])
    try:
        report = service.report_block(db, user, summary_id, body.block_id, body.message)
    except NotFound:
        raise NOT_FOUND from None
    return {"id": str(report.id)}


@router.delete("/summaries/{summary_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_summary(
    summary_id: uuid.UUID, db: DbSession, user: CurrentUserDep, storage: Storage
) -> Response:
    try:
        service.delete_summary(db, storage, user, summary_id)
    except NotFound:
        raise NOT_FOUND from None
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get("/documents/{document_id}/search", response_model=SearchOut)
def search_document(
    document_id: uuid.UUID,
    db: DbSession,
    limiter: Limiter,
    embedder: Embedder,
    enqueue_embedding: EnqueueEmbedding,
    user: CurrentUserDep,
    q: Annotated[str, Query(min_length=2, max_length=300)],
) -> SearchOut:
    """Passages closest in meaning to the question, with their page and position."""
    enforce_limits(limiter, [(SEARCH_PER_USER, str(user.id))])
    try:
        results = search_service.search_document(db, user, document_id, q.strip(), embedder)
    except NotFound:
        raise NOT_FOUND from None
    except search_service.SearchNotReady:
        # Files extracted before embeddings existed: start them now (idempotent task).
        stored_id = service.get_document_stored_file(db, user, document_id)
        if stored_id is not None:
            enqueue_embedding(stored_id)
        raise HTTPException(status.HTTP_409_CONFLICT, detail="search_not_ready") from None
    return SearchOut(query=q.strip(), results=results)
