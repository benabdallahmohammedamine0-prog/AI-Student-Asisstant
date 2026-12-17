"""AI tutor (spec §4.7). Someone else's course or answers 404."""

import uuid

from fastapi import APIRouter, Response, status

from app.api.deps import (
    AppSettings,
    CurrentUserDep,
    DbSession,
    EnqueueTutor,
    Limiter,
    enforce_limits,
)
from app.api.routes.summaries import NOT_FOUND, _refused
from app.models.learning import TutorTurn
from app.schemas.tutor import TutorAsk, TutorTurnOut
from app.services import tutor as service
from app.services.documents import NotFound
from app.services.rate_limit import TUTOR_PER_USER
from app.services.summaries import SummaryRefused

router = APIRouter(tags=["tutor"])


def _out(turn: TutorTurn) -> TutorTurnOut:
    answer = turn.answer or {}
    done = turn.status.value == "done"
    return TutorTurnOut(
        id=turn.id,
        document_id=turn.document_id,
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


@router.get("/documents/{document_id}/tutor", response_model=list[TutorTurnOut])
def list_turns(document_id: uuid.UUID, db: DbSession, user: CurrentUserDep) -> list[TutorTurnOut]:
    try:
        return [_out(t) for t in service.list_turns(db, user, document_id)]
    except NotFound:
        raise NOT_FOUND from None


@router.post(
    "/documents/{document_id}/tutor",
    response_model=TutorTurnOut,
    status_code=status.HTTP_202_ACCEPTED,
)
def ask(
    document_id: uuid.UUID,
    body: TutorAsk,
    db: DbSession,
    settings: AppSettings,
    enqueue: EnqueueTutor,
    limiter: Limiter,
    user: CurrentUserDep,
) -> TutorTurnOut:
    enforce_limits(limiter, [(TUTOR_PER_USER, str(user.id))])
    try:
        turn = service.ask(
            db,
            user,
            document_id,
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


@router.delete("/documents/{document_id}/tutor", status_code=status.HTTP_204_NO_CONTENT)
def clear(document_id: uuid.UUID, db: DbSession, user: CurrentUserDep) -> Response:
    try:
        service.clear_turns(db, user, document_id)
    except NotFound:
        raise NOT_FOUND from None
    return Response(status_code=status.HTTP_204_NO_CONTENT)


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
