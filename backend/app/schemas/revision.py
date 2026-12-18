"""Quiz, flashcards (Phase 6)."""

import uuid
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field


class RevisionCreate(BaseModel):
    accept_data_use: bool = False


class QuestionOut(BaseModel):
    id: str
    question: str
    options: list[str]
    # Sent with the quiz: the student checks each answer at once, as on paper. Scores
    # are still computed by the server from the stored quiz (QuizSubmit).
    answer: int
    explanation: str
    citations: list[dict]


class QuizOut(BaseModel):
    id: uuid.UUID
    title: str
    questions: list[QuestionOut]
    last_score: int | None
    best_score: int | None
    attempts: int


Rating = Literal["again", "hard", "good", "easy"]


class FlashcardOut(BaseModel):
    id: uuid.UUID
    front: str
    back: str
    citations: list[dict]
    known: bool
    # Decided by the server clock, so a wrong phone clock cannot change what is due.
    is_due: bool
    due_at: datetime | None
    reviews: int
    # Seconds until the next review for each answer, shown on the buttons ("10 min").
    next_intervals: dict[str, int]


class RevisionOut(BaseModel):
    summary_id: uuid.UUID
    status: str | None  # None = never asked
    error_code: str | None
    quiz: QuizOut | None
    flashcards: list[FlashcardOut]


class QuizSubmit(BaseModel):
    answers: list[int | None] = Field(max_length=50)


class QuizResult(BaseModel):
    score: int
    total: int
    results: list[bool]
    best_score: int | None
    attempts: int


class CardReview(BaseModel):
    rating: Rating


class DueCard(FlashcardOut):
    summary_id: uuid.UUID
    summary_title: str
    language: str
    document_id: uuid.UUID


class DueOut(BaseModel):
    total: int  # all cards due now; `cards` holds the first ones
    cards: list[DueCard]
    # FSRS parameters fitted to this student, and what is missing until then (ADR 0020).
    personal_schedule: bool
    reviews_until_personal: int


class RevisionListItem(BaseModel):
    summary_id: uuid.UUID
    summary_title: str
    language: str
    quiz_id: uuid.UUID
    questions: int
    best_score: int | None
    cards: int
    known_cards: int
    due_cards: int
    created_at: datetime
