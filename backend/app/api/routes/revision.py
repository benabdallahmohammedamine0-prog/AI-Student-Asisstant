"""Quiz and flashcards of a summary (spec §4.8). Someone else's answers 404."""

import uuid

from fastapi import APIRouter, Response, status

from app.api.deps import (
    AppSettings,
    CurrentUserDep,
    DbSession,
    EnqueueRevision,
    Limiter,
    enforce_limits,
)
from app.api.routes.summaries import NOT_FOUND, _refused
from app.models.learning import Flashcard, Quiz, Summary
from app.schemas.revision import (
    CardMark,
    FlashcardOut,
    QuestionOut,
    QuizOut,
    QuizResult,
    QuizSubmit,
    RevisionCreate,
    RevisionListItem,
    RevisionOut,
)
from app.services import revision as service
from app.services.documents import NotFound
from app.services.rate_limit import QUIZ_PER_USER, SUMMARY_PER_USER
from app.services.summaries import SummaryRefused

router = APIRouter(tags=["revision"])


def _quiz(quiz: Quiz) -> QuizOut:
    return QuizOut(
        id=quiz.id,
        title=quiz.title,
        questions=[QuestionOut(**q) for q in quiz.questions],
        last_score=quiz.last_score,
        best_score=quiz.best_score,
        attempts=quiz.attempts or 0,
    )


def _card(card: Flashcard) -> FlashcardOut:
    return FlashcardOut(
        id=card.id,
        front=card.front,
        back=card.back,
        citations=card.citations or [],
        known=card.known,
    )


def _out(summary: Summary, quiz: Quiz | None, cards: list[Flashcard]) -> RevisionOut:
    done = summary.revision_status is not None and summary.revision_status.value == "done"
    return RevisionOut(
        summary_id=summary.id,
        status=summary.revision_status.value if summary.revision_status else None,
        error_code=summary.revision_error_code,
        quiz=_quiz(quiz) if quiz is not None and done else None,
        flashcards=[_card(c) for c in cards] if done else [],
    )


@router.get("/summaries/{summary_id}/revision", response_model=RevisionOut)
def get_revision(summary_id: uuid.UUID, db: DbSession, user: CurrentUserDep) -> RevisionOut:
    try:
        return _out(*service.get_revision(db, user, summary_id))
    except NotFound:
        raise NOT_FOUND from None


@router.post("/summaries/{summary_id}/revision", response_model=RevisionOut)
def request_revision(
    summary_id: uuid.UUID,
    body: RevisionCreate,
    response: Response,
    db: DbSession,
    settings: AppSettings,
    enqueue: EnqueueRevision,
    limiter: Limiter,
    user: CurrentUserDep,
) -> RevisionOut:
    enforce_limits(limiter, [(SUMMARY_PER_USER, str(user.id))])
    try:
        summary, needs_task = service.request_revision(
            db, user, summary_id, accept_data_use=body.accept_data_use, settings=settings
        )
    except NotFound:
        raise NOT_FOUND from None
    except SummaryRefused as exc:
        raise _refused(exc) from None
    if needs_task:
        enqueue(summary.id)
        response.status_code = status.HTTP_202_ACCEPTED
    return _out(*service.get_revision(db, user, summary_id))


@router.post("/summaries/{summary_id}/revision/retry", response_model=RevisionOut)
def retry_revision(
    summary_id: uuid.UUID,
    db: DbSession,
    settings: AppSettings,
    enqueue: EnqueueRevision,
    user: CurrentUserDep,
) -> RevisionOut:
    try:
        service.retry_revision(db, user, summary_id, settings)
    except NotFound:
        raise NOT_FOUND from None
    except SummaryRefused as exc:
        raise _refused(exc) from None
    enqueue(summary_id)
    return _out(*service.get_revision(db, user, summary_id))


@router.get("/revision", response_model=list[RevisionListItem])
def list_revision(db: DbSession, user: CurrentUserDep) -> list[RevisionListItem]:
    return [
        RevisionListItem(
            summary_id=s.id,
            summary_title=(s.content or {}).get("title") or "",
            language=s.language.value,
            quiz_id=q.id,
            questions=len(q.questions or []),
            best_score=q.best_score,
            cards=cards,
            known_cards=known,
            created_at=q.created_at,
        )
        for s, q, cards, known in service.list_revision(db, user)
    ]


@router.post("/quizzes/{quiz_id}/attempts", response_model=QuizResult)
def submit_quiz(
    quiz_id: uuid.UUID, body: QuizSubmit, db: DbSession, limiter: Limiter, user: CurrentUserDep
) -> QuizResult:
    enforce_limits(limiter, [(QUIZ_PER_USER, str(user.id))])
    try:
        quiz, score, results = service.submit_quiz(db, user, quiz_id, body.answers)
    except NotFound:
        raise NOT_FOUND from None
    except SummaryRefused as exc:
        raise _refused(exc) from None
    return QuizResult(
        score=score,
        total=len(results),
        results=results,
        best_score=quiz.best_score,
        attempts=quiz.attempts,
    )


@router.put("/flashcards/{card_id}/known", response_model=FlashcardOut)
def mark_card(
    card_id: uuid.UUID, body: CardMark, db: DbSession, limiter: Limiter, user: CurrentUserDep
) -> FlashcardOut:
    enforce_limits(limiter, [(QUIZ_PER_USER, str(user.id))])
    try:
        return _card(service.mark_card(db, user, card_id, body.known))
    except NotFound:
        raise NOT_FOUND from None
