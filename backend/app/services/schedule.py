"""Personal FSRS parameters (ADR 0020).

FSRS predicts when a student is about to forget a card. It starts with parameters that
fit most people; once a student has enough reviews, the worker fits the parameters to
their own answers. Only the student's own history is used, and only for them.
"""

from __future__ import annotations

import math
import uuid
from collections.abc import Sequence
from datetime import datetime
from statistics import mean

from fsrs import Card as FsrsCard
from fsrs import Rating, Scheduler
from sqlalchemy import func, select
from sqlalchemy.orm import Session, sessionmaker

from app.models.learning import Flashcard, FlashcardReview, FsrsProfile

RATINGS = {"again": Rating.Again, "hard": Rating.Hard, "good": Rating.Good, "easy": Rating.Easy}

# py-fsrs fits nothing below 512 reviews made on a later day than the card's previous one
# (a same-day review says little about long-term memory), and a quarter is kept aside.
MIN_REVIEWS = 720
# Refit after this many new ones, or a quarter more than last time if that is larger.
REFIT_EVERY = 128
# Fitting time grows with the history: the latest reviews say the most about today.
MAX_REVIEWS = 3000
# With one student's data, py-fsrs also learns noise: on simulated average students its
# raw result predicted worse than the default. So the change is halved, and kept only if
# it predicts cards kept aside better by this much (measurements in ADR 0020).
BLEND = 0.5
FOLDS = 4
MIN_GAIN = 0.001

# (when, rating 1-4) per card, oldest first.
History = dict[int, list[tuple[datetime, int]]]

# No fuzzing: the interval shown on a button is exactly the one the answer gives.
DEFAULT_SCHEDULER = Scheduler(enable_fuzzing=False)


def _scheduler(parameters: Sequence[float] | None) -> Scheduler:
    if not parameters:
        return DEFAULT_SCHEDULER
    return Scheduler(parameters=tuple(parameters), enable_fuzzing=False)


def scheduler_for(db: Session, user_id: uuid.UUID) -> Scheduler:
    """The student's own scheduler, or the default one until it has been fitted."""
    return _scheduler(
        db.scalar(select(FsrsProfile.parameters).where(FsrsProfile.user_id == user_id))
    )


def _useful(user_id: uuid.UUID):
    """Reviews the fit can learn from: a later day, on a card followed from the start.

    Cards reviewed before the history existed have no first review in it.
    """
    followed = select(FlashcardReview.flashcard_id).where(
        FlashcardReview.user_id == user_id, FlashcardReview.number == 1
    )
    return (
        FlashcardReview.user_id == user_id,
        FlashcardReview.days_since_last >= 1,
        FlashcardReview.flashcard_id.in_(followed),
    )


def progress(db: Session, user_id: uuid.UUID) -> tuple[bool, int]:
    """(is the schedule personal, reviews still needed before the first fit)."""
    personal = db.scalar(select(FsrsProfile.parameters).where(FsrsProfile.user_id == user_id))
    if personal:
        return True, 0
    done = db.scalar(select(func.count()).select_from(FlashcardReview).where(*_useful(user_id)))
    return False, max(0, MIN_REVIEWS - int(done or 0))


def fit_is_due(db: Session, user_id: uuid.UUID) -> bool:
    count = select(func.count()).select_from(FlashcardReview).where(*_useful(user_id))
    total = db.scalar(count) or 0
    if total < MIN_REVIEWS:
        return False
    profile = db.get(FsrsProfile, user_id)
    if profile is None:
        return True
    new = db.scalar(count.where(FlashcardReview.reviewed_at > profile.fitted_at)) or 0
    return new >= max(REFIT_EVERY, profile.reviews_used // 4)


def record(db: Session, card: Flashcard, user_id: uuid.UUID, rating: str, now: datetime) -> bool:
    """Add one answer to the history, before the card itself is updated (no commit).

    True if the answer can improve the student's parameters.
    """
    previous = card.last_reviewed_at
    days = (now - previous).days if previous else None
    db.add(
        FlashcardReview(
            user_id=user_id,
            flashcard_id=card.id,
            number=(card.reviews or 0) + 1,
            rating=int(RATINGS[rating]),
            days_since_last=days,
            reviewed_at=now,
        )
    )
    return bool(days)


def _history(db: Session, user_id: uuid.UUID) -> History:
    rows = db.execute(
        select(
            FlashcardReview.flashcard_id,
            FlashcardReview.number,
            FlashcardReview.reviewed_at,
            FlashcardReview.rating,
        )
        .where(FlashcardReview.user_id == user_id)
        .order_by(FlashcardReview.flashcard_id, FlashcardReview.number)
    ).all()
    cards: dict[uuid.UUID, list] = {}
    for card_id, number, when, rating in rows:
        if number == 1 or card_id in cards:
            cards.setdefault(card_id, []).append((when, rating))
    # Whole cards, the most recently reviewed first, up to the limit.
    kept: History = {}
    size = 0
    for reviews in sorted(cards.values(), key=lambda r: r[-1][0], reverse=True):
        if kept and size + len(reviews) > MAX_REVIEWS:
            break
        kept[len(kept) + 1] = reviews
        size += len(reviews)
    return kept


def prediction_error(history: History, parameters: Sequence[float] | None) -> float:
    """Mean log loss: how wrong the predicted chance of remembering was (lower is better)."""
    scheduler = _scheduler(parameters)
    losses = []
    for reviews in history.values():
        card = FsrsCard()
        for when, rating in reviews:
            if card.last_review and (when - card.last_review).days > 0:
                p = scheduler.get_card_retrievability(card, when)
                p = min(max(p, 1e-6), 1 - 1e-6)
                losses.append(-math.log(p if rating != Rating.Again else 1 - p))
            card, _ = scheduler.review_card(card, Rating(rating), when)
    return sum(losses) / len(losses) if losses else math.inf


def _fit_once(history: History) -> list[float]:
    """py-fsrs's parameters, moved halfway back to the default ones."""
    from fsrs import Optimizer, ReviewLog  # loads PyTorch: worker only

    logs = [
        ReviewLog(card_id=card, rating=Rating(rating), review_datetime=when, review_duration=None)
        for card, reviews in history.items()
        for when, rating in reviews
    ]
    fitted = Optimizer(logs).compute_optimal_parameters()
    return [
        default + BLEND * (float(p) - default)
        for default, p in zip(DEFAULT_SCHEDULER.parameters, fitted, strict=True)
    ]


def fit(history: History) -> list[float] | None:
    """Parameters that predict cards they were not fitted on better than the default
    ones, or None (cross-validation: each card is kept aside once)."""
    fits, gains = [], []
    for fold in range(FOLDS):
        parameters = _fit_once({c: r for c, r in history.items() if c % FOLDS != fold})
        if not all(math.isfinite(p) for p in parameters):
            return None
        aside = {c: r for c, r in history.items() if c % FOLDS == fold}
        fits.append(parameters)
        gains.append(prediction_error(aside, None) - prediction_error(aside, parameters))
    if not mean(gains) >= MIN_GAIN:  # also false for NaN (no useful review kept aside)
        return None
    return [mean(values) for values in zip(*fits, strict=True)]


def run_fit(session_factory: sessionmaker[Session], user_id: uuid.UUID, now: datetime) -> str:
    """Returns "fitted", "default" (no better than the default) or "skipped". Idempotent."""
    with session_factory() as db:
        if not fit_is_due(db, user_id):
            return "skipped"
        history = _history(db, user_id)
    # No database connection held while computing.
    parameters = fit(history)
    with session_factory() as db:
        from app.models.user import User

        if db.get(User, user_id) is None:  # account deleted meanwhile
            return "skipped"
        profile = db.get(FsrsProfile, user_id) or FsrsProfile(user_id=user_id)
        profile.parameters = parameters
        profile.reviews_used = (
            db.scalar(
                select(func.count())
                .select_from(FlashcardReview)
                .where(*_useful(user_id), FlashcardReview.reviewed_at <= now)
            )
            or 0
        )
        profile.fitted_at = now
        db.add(profile)
        db.commit()
    return "fitted" if parameters else "default"
