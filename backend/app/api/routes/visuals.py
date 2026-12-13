"""Diagrams and mind maps of a summary (spec §4.6). Someone else's answers 404."""

import json
import uuid

from fastapi import APIRouter, HTTPException, Response, status

from app.ai.visuals import MindMapError
from app.api.deps import (
    AppSettings,
    CurrentUserDep,
    DbSession,
    EnqueueVisuals,
    Limiter,
    enforce_limits,
)
from app.api.routes.summaries import NOT_FOUND, _refused
from app.models.enums import VisualKind
from app.models.learning import Summary, VisualContent
from app.schemas.visuals import MindMapEdit, VisualListItem, VisualOut, VisualsCreate, VisualsOut
from app.services import visuals as service
from app.services.documents import NotFound
from app.services.rate_limit import SUMMARY_PER_USER
from app.services.summaries import SummaryRefused

router = APIRouter(tags=["visuals"])


def _visual(v: VisualContent) -> VisualOut:
    is_map = v.kind == VisualKind.MIND_MAP
    tree = None
    if is_map:
        tree = json.loads(v.edited_source or v.source or "null")
    return VisualOut(
        id=v.id,
        kind=v.kind.value,
        format=v.format.value,
        title=v.title,
        caption=v.caption,
        source=None if is_map else v.source,
        tree=tree,
        edited=v.edited_source is not None,
        citations=v.citations or [],
    )


def _out(summary: Summary, rows: list[VisualContent]) -> VisualsOut:
    return VisualsOut(
        summary_id=summary.id,
        status=summary.visuals_status.value if summary.visuals_status else None,
        error_code=summary.visuals_error_code,
        items=[_visual(v) for v in rows if v.is_valid],
        hidden=sum(1 for v in rows if not v.is_valid and v.kind == VisualKind.DIAGRAM),
    )


@router.get("/summaries/{summary_id}/visuals", response_model=VisualsOut)
def get_visuals(summary_id: uuid.UUID, db: DbSession, user: CurrentUserDep) -> VisualsOut:
    try:
        return _out(*service.get_visuals(db, user, summary_id))
    except NotFound:
        raise NOT_FOUND from None


@router.post("/summaries/{summary_id}/visuals", response_model=VisualsOut)
def request_visuals(
    summary_id: uuid.UUID,
    body: VisualsCreate,
    response: Response,
    db: DbSession,
    settings: AppSettings,
    enqueue: EnqueueVisuals,
    limiter: Limiter,
    user: CurrentUserDep,
) -> VisualsOut:
    enforce_limits(limiter, [(SUMMARY_PER_USER, str(user.id))])
    try:
        summary, needs_task = service.request_visuals(
            db, user, summary_id, accept_data_use=body.accept_data_use, settings=settings
        )
    except NotFound:
        raise NOT_FOUND from None
    except SummaryRefused as exc:
        raise _refused(exc) from None
    if needs_task:
        enqueue(summary.id)
        response.status_code = status.HTTP_202_ACCEPTED
    return _out(*service.get_visuals(db, user, summary_id))


@router.post("/summaries/{summary_id}/visuals/retry", response_model=VisualsOut)
def retry_visuals(
    summary_id: uuid.UUID,
    db: DbSession,
    settings: AppSettings,
    enqueue: EnqueueVisuals,
    user: CurrentUserDep,
) -> VisualsOut:
    try:
        service.retry_visuals(db, user, summary_id, settings)
    except NotFound:
        raise NOT_FOUND from None
    except SummaryRefused as exc:
        raise _refused(exc) from None
    enqueue(summary_id)
    return _out(*service.get_visuals(db, user, summary_id))


@router.get("/visuals", response_model=list[VisualListItem])
def list_visuals(db: DbSession, user: CurrentUserDep) -> list[VisualListItem]:
    return [
        VisualListItem(
            id=v.id,
            kind=v.kind.value,
            title=v.title,
            summary_id=s.id,
            summary_title=(s.content or {}).get("title") or "",
            language=s.language.value,
            created_at=v.created_at,
        )
        for v, s in service.list_visuals(db, user)
    ]


@router.put("/visuals/{visual_id}/tree", response_model=VisualOut)
def edit_mindmap(
    visual_id: uuid.UUID, body: MindMapEdit, db: DbSession, user: CurrentUserDep
) -> VisualOut:
    try:
        return _visual(service.edit_mindmap(db, user, visual_id, body.tree))
    except NotFound:
        raise NOT_FOUND from None
    except SummaryRefused as exc:
        raise HTTPException(status.HTTP_409_CONFLICT, detail=exc.code) from None
    except MindMapError as exc:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, detail=exc.code) from None


@router.delete("/visuals/{visual_id}/tree", response_model=VisualOut)
def reset_mindmap(visual_id: uuid.UUID, db: DbSession, user: CurrentUserDep) -> VisualOut:
    try:
        return _visual(service.reset_mindmap(db, user, visual_id))
    except NotFound:
        raise NOT_FOUND from None
