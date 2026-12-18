"""Quiz and flashcards of a summary (spec §4.8). Someone else's answers 404."""

import uuid
from datetime import datetime

from fastapi import APIRouter, HTTPException, Response, status
from fsrs import Scheduler

from app.api.deps import (
    AppSettings,
    CurrentUserDep,
    DbSession,
    EnqueueFit,
    EnqueueRevision,
    Limiter,
    enforce_limits,
)
from app.api.routes.summaries import NOT_FOUND, _refused
from app.models.learning import Flashcard, Quiz, Summary
from app.schemas.revision import (
    CardReview,
    DueCard,
    DueOut,
    FlashcardOut,
    QuestionOut,
    QuizOut,
    QuizResult,
    QuizSubmit,
    RevisionCreate,
    RevisionListItem,
    RevisionOut,
)
from app.services import anki, schedule
from app.services import revision as service
from app.services.documents import NotFound
from app.services.rate_limit import QUIZ_PER_USER, SUMMARY_PER_USER
from app.services.summaries import SummaryRefused, _now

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


def _card_fields(card: Flashcard, now: datetime, scheduler: Scheduler) -> dict:
    return {
        "id": card.id,
        "front": card.front,
        "back": card.back,
        "citations": card.citations or [],
        "known": card.known,
        "is_due": service.is_due(card, now),
        "due_at": card.due_at,
        "reviews": card.reviews or 0,
        "next_intervals": service.next_intervals(card, now, scheduler),
    }


def _out(db: DbSession, summary: Summary, quiz: Quiz | None, cards: list[Flashcard]) -> RevisionOut:
    done = summary.revision_status is not None and summary.revision_status.value == "done"
    now = _now()
    scheduler = schedule.scheduler_for(db, summary.user_id)
    return RevisionOut(
        summary_id=summary.id,
        status=summary.revision_status.value if summary.revision_status else None,
        error_code=summary.revision_error_code,
        quiz=_quiz(quiz) if quiz is not None and done else None,
        flashcards=[FlashcardOut(**_card_fields(c, now, scheduler)) for c in cards] if done else [],
    )


@router.get("/summaries/{summary_id}/revision", response_model=RevisionOut)
def get_revision(summary_id: uuid.UUID, db: DbSession, user: CurrentUserDep) -> RevisionOut:
    try:
        return _out(db, *service.get_revision(db, user, summary_id))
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
    return _out(db, *service.get_revision(db, user, summary_id))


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
    return _out(db, *service.get_revision(db, user, summary_id))


@router.get("/summaries/{summary_id}/flashcards/anki")
def export_anki(summary_id: uuid.UUID, db: DbSession, user: CurrentUserDep) -> Response:
    """The summary's flashcards as an Anki text file (Fichier > Importer)."""
    try:
        summary, _quiz, cards = service.get_revision(db, user, summary_id)
    except NotFound:
        raise NOT_FOUND from None
    if not cards:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="no_flashcards")
    return Response(
        content=anki.anki_text(summary, cards).encode("utf-8"),
        media_type="text/plain; charset=utf-8",
        headers={
            "Content-Disposition": f'attachment; filename="{anki.file_name(summary)}"',
            "Cache-Control": "private, no-store",
            "X-Content-Type-Options": "nosniff",
        },
    )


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
            due_cards=due,
            created_at=q.created_at,
        )
        for s, q, cards, known, due in service.list_revision(db, user)
    ]


@router.get("/revision/due", response_model=DueOut)
def due_cards(db: DbSession, user: CurrentUserDep) -> DueOut:
    """Today's review session: the cards due now, from every course."""
    now = _now()
    total, rows = service.due_cards(db, user, now)
    scheduler = schedule.scheduler_for(db, user.id)
    personal, missing = schedule.progress(db, user.id)
    return DueOut(
        total=total,
        personal_schedule=personal,
        reviews_until_personal=missing,
        cards=[
            DueCard(
                **_card_fields(card, now, scheduler),
                summary_id=s.id,
                summary_title=(s.content or {}).get("title") or "",
                language=s.language.value,
                document_id=s.document_id,
            )
            for card, s in rows
        ],
    )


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


@router.post("/flashcards/{card_id}/reviews", response_model=FlashcardOut)
def review_card(
    card_id: uuid.UUID,
    body: CardReview,
    db: DbSession,
    limiter: Limiter,
    enqueue_fit: EnqueueFit,
    user: CurrentUserDep,
) -> FlashcardOut:
    """One answer to a flashcard; FSRS schedules its next review."""
    enforce_limits(limiter, [(QUIZ_PER_USER, str(user.id))])
    try:
        card, refit = service.review_card(db, user, card_id, body.rating)
    except NotFound:
        raise NOT_FOUND from None
    if refit:
        enqueue_fit(user.id)
    return FlashcardOut(**_card_fields(card, _now(), schedule.scheduler_for(db, user.id)))
