"""Review history and personal FSRS parameters (ADR 0020)."""

import random
import uuid
from datetime import UTC, datetime, timedelta

import pytest
from fsrs import Card, Rating, Scheduler
from sqlalchemy import func, select

from app.models.learning import Flashcard, FlashcardReview, FsrsProfile, Summary
from app.models.user import User
from app.services import schedule
from app.services.revision import review_card
from tests.test_revision import _cards
from tests.test_summaries import ready_doc  # noqa: F401  (fixture)

START = datetime(2027, 1, 4, 9, 0, tzinfo=UTC)
DEFAULTS = schedule.DEFAULT_SCHEDULER.parameters


def simulated(parameters, cards: int, seed: int = 1) -> schedule.History:
    """A student whose memory follows `parameters`, reviewing on the default schedule."""
    rng = random.Random(seed)
    truth = Scheduler(parameters=parameters, enable_fuzzing=False)
    history = {}
    for n in range(1, cards + 1):
        memory, app, when, reviews = Card(), Card(), START + timedelta(days=n % 30), []
        while when < START + timedelta(weeks=26) and len(reviews) < 40:
            p = truth.get_card_retrievability(memory, when) if memory.last_review else 0.5
            rating = Rating.Good if rng.random() < p else Rating.Again
            reviews.append((when, int(rating)))
            memory, _ = truth.review_card(memory, rating, when)
            app, _ = schedule.DEFAULT_SCHEDULER.review_card(app, rating, when)
            when = app.due
        history[n] = reviews
    return history


def test_fit_follows_a_student_who_forgets_faster():
    forgetful = list(DEFAULTS)
    forgetful[8] -= 1.2  # memory grows much less with each success
    fitted = schedule.fit(simulated(forgetful, 130))
    assert fitted is not None and len(fitted) == len(DEFAULTS)
    # Better on another history of the same student, and shorter intervals.
    unseen = simulated(forgetful, 130, seed=2)
    assert schedule.prediction_error(unseen, fitted) < schedule.prediction_error(unseen, None)

    def third_interval(scheduler):
        card, when = Card(), START
        for _ in range(4):
            card, _ = scheduler.review_card(card, Rating.Good, when)
            last, when = when, card.due
        return when - last

    personal = Scheduler(parameters=fitted, enable_fuzzing=False)
    assert third_interval(personal) < third_interval(schedule.DEFAULT_SCHEDULER)


def test_fit_keeps_the_default_when_it_would_not_predict_better():
    assert schedule.fit(simulated(DEFAULTS, 130)) is None


@pytest.fixture
def student(auth_client, ready_doc, session_factory, settings, db):  # noqa: F811
    """(user, card ids) with a fresh deck."""
    _, cards = _cards(auth_client, session_factory, settings, ready_doc)
    ids = [uuid.UUID(c["id"]) for c in cards]
    summary = db.get(Summary, db.get(Flashcard, ids[0]).summary_id)
    return db.get(User, summary.user_id), ids


def test_every_answer_is_kept(student, db):
    user, (card_id, *_) = student
    review_card(db, user, card_id, "good", START)
    review_card(db, user, card_id, "good", START + timedelta(minutes=10))
    review_card(db, user, card_id, "again", START + timedelta(days=3))
    rows = db.scalars(select(FlashcardReview).order_by(FlashcardReview.number)).all()
    assert [(r.number, r.rating, r.days_since_last) for r in rows] == [
        (1, 3, None),
        (2, 3, 0),
        (3, 1, 2),
    ]
    assert all(r.user_id == user.id and r.flashcard_id == card_id for r in rows)
    # Only the review made on a later day teaches something.
    assert schedule.progress(db, user.id) == (False, schedule.MIN_REVIEWS - 1)

    db.delete(db.get(Flashcard, card_id))
    db.commit()
    assert db.scalar(select(func.count()).select_from(FlashcardReview)) == 0


def test_a_card_reviewed_before_the_history_existed_is_left_out(student, db):
    user, (card_id, *_) = student
    card = db.get(Flashcard, card_id)
    card.reviews, card.last_reviewed_at = 4, START - timedelta(days=9)
    db.commit()
    review_card(db, user, card_id, "good", START)
    assert schedule.progress(db, user.id) == (False, schedule.MIN_REVIEWS)
    assert schedule._history(db, user.id) == {}


def test_fitted_parameters_change_the_intervals_and_wait_before_the_next_fit(
    student, db, session_factory, auth_client, monkeypatch
):
    user, ids = student
    monkeypatch.setattr(schedule, "MIN_REVIEWS", 2)
    personal = list(DEFAULTS)
    personal[3] = 30.0  # "easy" on a new card: 30 days
    monkeypatch.setattr(schedule, "fit", lambda history: personal)

    _, refit = review_card(db, user, ids[0], "easy", START)
    assert not refit
    _, refit = review_card(db, user, ids[0], "good", START + timedelta(days=9))
    assert not refit  # one useful review, two needed
    _, refit = review_card(db, user, ids[0], "good", START + timedelta(days=40))
    assert refit

    now = START + timedelta(days=41)
    assert schedule.run_fit(session_factory, user.id, now) == "fitted"
    assert schedule.run_fit(session_factory, user.id, now) == "skipped"  # nothing new
    db.expire_all()
    assert db.get(FsrsProfile, user.id).reviews_used == 2
    assert schedule.progress(db, user.id) == (True, 0)

    due = auth_client.get("/api/v1/revision/due").json()
    assert (due["personal_schedule"], due["reviews_until_personal"]) == (True, 0)
    new_card = next(c for c in due["cards"] if c["reviews"] == 0)
    assert new_card["next_intervals"]["easy"] == 30 * 86_400


def test_no_better_parameters_means_the_default_ones(student, db, session_factory, monkeypatch):
    user, ids = student
    monkeypatch.setattr(schedule, "MIN_REVIEWS", 1)
    monkeypatch.setattr(schedule, "fit", lambda history: None)
    review_card(db, user, ids[0], "good", START)
    review_card(db, user, ids[0], "good", START + timedelta(days=2))
    assert schedule.run_fit(session_factory, user.id, START + timedelta(days=3)) == "default"
    db.expire_all()
    assert db.get(FsrsProfile, user.id).parameters is None
    assert schedule.scheduler_for(db, user.id) is schedule.DEFAULT_SCHEDULER


def test_due_says_how_many_reviews_are_missing(student, auth_client):
    due = auth_client.get("/api/v1/revision/due").json()
    assert due["personal_schedule"] is False
    assert due["reviews_until_personal"] == schedule.MIN_REVIEWS
