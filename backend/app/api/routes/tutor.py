"""AI tutor (spec §4.7). Someone else's course or answers 404."""

import uuid
from collections.abc import Callable
from typing import Annotated

from fastapi import APIRouter, Depends, Response, status
from sqlalchemy.orm import Session

from app.api.deps import (
    AppSettings,
    CurrentUserDep,
    DbSession,
    EnqueueTutor,
    Limiter,
    enforce_limits,
)
from app.api.routes.summaries import NOT_FOUND, _refused
from app.core.config import Settings
from app.models.learning import TutorTurn
from app.models.user import User
from app.schemas.tutor import TutorAsk, TutorTurnOut
from app.services import tutor as service
from app.services.documents import NotFound
from app.services.rate_limit import TUTOR_PER_USER, RateLimiter
from app.services.summaries import SummaryRefused
from app.services.tutor import Scope

router = APIRouter(tags=["tutor"])


def _out(turn: TutorTurn) -> TutorTurnOut:
    answer = turn.answer or {}
    done = turn.status.value == "done"
    return TutorTurnOut(
        id=turn.id,
        document_id=turn.document_id,
        course_id=turn.course_id,
        follow_up_of=turn.follow_up_of,
        mode=turn.mode,
        question=turn.question,
        language=turn.language,
        status=turn.status,
        error_code=turn.error_code,
        in_course=answer.get("in_course") if done else None,
        blocks=answer.get("blocks", []) if done else [],
        is_mock=turn.provider == "mock",
        created_at=turn.created_at,
    )


def _document(document_id: uuid.UUID) -> Scope:
    return Scope(document_id=document_id)


def _course(course_id: uuid.UUID) -> Scope:
    return Scope(course_id=course_id)


DocumentScope = Annotated[Scope, Depends(_document)]
CourseScope = Annotated[Scope, Depends(_course)]


def _list(db: Session, user: User, scope: Scope) -> list[TutorTurnOut]:
    try:
        return [_out(t) for t in service.list_turns(db, user, scope)]
    except NotFound:
        raise NOT_FOUND from None


def _ask(
    db: Session,
    user: User,
    scope: Scope,
    body: TutorAsk,
    settings: Settings,
    enqueue: Callable[[uuid.UUID], None],
    limiter: RateLimiter,
) -> TutorTurnOut:
    enforce_limits(limiter, [(TUTOR_PER_USER, str(user.id))])
    try:
        turn = service.ask(
            db,
            user,
            scope,
            question=body.question,
            mode=body.mode,
            follow_up_of=body.follow_up_of,
            language=body.language,
            accept_data_use=body.accept_data_use,
            settings=settings,
        )
    except NotFound:
        raise NOT_FOUND from None
    except SummaryRefused as exc:
        raise _refused(exc) from None
    enqueue(turn.id)
    return _out(turn)


def _clear(db: Session, user: User, scope: Scope) -> Response:
    try:
        service.clear_turns(db, user, scope)
    except NotFound:
        raise NOT_FOUND from None
    return Response(status_code=status.HTTP_204_NO_CONTENT)


# --- one PDF ----------------------------------------------------------------------------


@router.get("/documents/{document_id}/tutor", response_model=list[TutorTurnOut])
def list_document_turns(
    scope: DocumentScope, db: DbSession, user: CurrentUserDep
) -> list[TutorTurnOut]:
    return _list(db, user, scope)


@router.post(
    "/documents/{document_id}/tutor",
    response_model=TutorTurnOut,
    status_code=status.HTTP_202_ACCEPTED,
)
def ask_document(
    scope: DocumentScope,
    body: TutorAsk,
    db: DbSession,
    settings: AppSettings,
    enqueue: EnqueueTutor,
    limiter: Limiter,
    user: CurrentUserDep,
) -> TutorTurnOut:
    return _ask(db, user, scope, body, settings, enqueue, limiter)


@router.delete("/documents/{document_id}/tutor", status_code=status.HTTP_204_NO_CONTENT)
def clear_document(scope: DocumentScope, db: DbSession, user: CurrentUserDep) -> Response:
    return _clear(db, user, scope)


# --- every PDF of a course --------------------------------------------------------------


@router.get("/courses/{course_id}/tutor", response_model=list[TutorTurnOut])
def list_course_turns(
    scope: CourseScope, db: DbSession, user: CurrentUserDep
) -> list[TutorTurnOut]:
    return _list(db, user, scope)


@router.post(
    "/courses/{course_id}/tutor",
    response_model=TutorTurnOut,
    status_code=status.HTTP_202_ACCEPTED,
)
def ask_course(
    scope: CourseScope,
    body: TutorAsk,
    db: DbSession,
    settings: AppSettings,
    enqueue: EnqueueTutor,
    limiter: Limiter,
    user: CurrentUserDep,
) -> TutorTurnOut:
    return _ask(db, user, scope, body, settings, enqueue, limiter)


@router.delete("/courses/{course_id}/tutor", status_code=status.HTTP_204_NO_CONTENT)
def clear_course(scope: CourseScope, db: DbSession, user: CurrentUserDep) -> Response:
    return _clear(db, user, scope)


# --- one question -----------------------------------------------------------------------


@router.get("/tutor/{turn_id}", response_model=TutorTurnOut)
def get_turn(turn_id: uuid.UUID, db: DbSession, user: CurrentUserDep) -> TutorTurnOut:
    try:
        return _out(service.get_turn(db, user, turn_id))
    except NotFound:
        raise NOT_FOUND from None


@router.post("/tutor/{turn_id}/retry", response_model=TutorTurnOut)
def retry(
    turn_id: uuid.UUID,
    db: DbSession,
    settings: AppSettings,
    enqueue: EnqueueTutor,
    user: CurrentUserDep,
) -> TutorTurnOut:
    try:
        turn = service.retry_turn(db, user, turn_id, settings)
    except NotFound:
        raise NOT_FOUND from None
    except SummaryRefused as exc:
        raise _refused(exc) from None
    enqueue(turn.id)
    return _out(turn)
