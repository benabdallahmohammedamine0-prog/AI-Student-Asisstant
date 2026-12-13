"""PDF export of a summary (spec §4.9). Someone else's export 404s."""

import re
import unicodedata
import uuid

from fastapi import APIRouter, Response, status

from app.api.deps import CurrentUserDep, DbSession, EnqueueExport, Limiter, Storage, enforce_limits
from app.api.routes.summaries import NOT_FOUND, _refused
from app.models.learning import SummaryExport
from app.schemas.exports import ExportListItem, ExportOut
from app.services import exports as service
from app.services.documents import NotFound
from app.services.rate_limit import EXPORT_PER_USER
from app.services.summaries import SummaryRefused

router = APIRouter(tags=["exports"])


def _out(export: SummaryExport) -> ExportOut:
    return ExportOut(
        id=export.id,
        summary_id=export.summary_id,
        status=export.status.value,
        error_code=export.error_code,
        size_bytes=export.size_bytes,
        page_count=export.page_count,
        created_at=export.created_at,
        finished_at=export.finished_at,
    )


def _filename(title: str) -> str:
    """ASCII file name for the download header (the full title stays in the PDF)."""
    ascii_title = unicodedata.normalize("NFKD", title).encode("ascii", "ignore").decode()
    slug = re.sub(r"[^A-Za-z0-9]+", "-", ascii_title).strip("-").lower()[:80]
    return f"{slug or 'resume'}.pdf"


@router.post(
    "/summaries/{summary_id}/exports",
    response_model=ExportOut,
    status_code=status.HTTP_202_ACCEPTED,
)
def request_export(
    summary_id: uuid.UUID,
    db: DbSession,
    enqueue: EnqueueExport,
    limiter: Limiter,
    user: CurrentUserDep,
) -> ExportOut:
    enforce_limits(limiter, [(EXPORT_PER_USER, str(user.id))])
    try:
        export, needs_task = service.request_export(db, user, summary_id)
    except NotFound:
        raise NOT_FOUND from None
    except SummaryRefused as exc:
        raise _refused(exc) from None
    if needs_task:
        enqueue(export.id)
    return _out(export)


@router.get("/summaries/{summary_id}/exports/latest", response_model=ExportOut | None)
def latest_export(summary_id: uuid.UUID, db: DbSession, user: CurrentUserDep) -> ExportOut | None:
    try:
        export = service.latest_export(db, user, summary_id)
    except NotFound:
        raise NOT_FOUND from None
    return _out(export) if export else None


@router.get("/exports", response_model=list[ExportListItem])
def list_exports(db: DbSession, user: CurrentUserDep) -> list[ExportListItem]:
    return [
        ExportListItem(
            **_out(e).model_dump(),
            summary_title=(s.content or {}).get("title") or "",
            language=s.language.value,
        )
        for e, s in service.list_exports(db, user)
    ]


@router.get("/exports/{export_id}", response_model=ExportOut)
def get_export(export_id: uuid.UUID, db: DbSession, user: CurrentUserDep) -> ExportOut:
    try:
        return _out(service.get_export(db, user, export_id))
    except NotFound:
        raise NOT_FOUND from None


@router.get("/exports/{export_id}/file")
def download_export(
    export_id: uuid.UUID, db: DbSession, storage: Storage, user: CurrentUserDep
) -> Response:
    try:
        _export, summary, data = service.read_export(db, user, storage, export_id)
    except NotFound:
        raise NOT_FOUND from None
    except SummaryRefused as exc:
        raise _refused(exc) from None
    title = (summary.content or {}).get("title") or "resume"
    return Response(
        content=data,
        media_type="application/pdf",
        headers={
            "Content-Disposition": f'attachment; filename="{_filename(title)}"',
            "Cache-Control": "private, no-store",
            "X-Content-Type-Options": "nosniff",
        },
    )
