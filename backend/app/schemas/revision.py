"""Quiz, flashcards (Phase 6)."""

import uuid
from datetime import datetime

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


class FlashcardOut(BaseModel):
    id: uuid.UUID
    front: str
    back: str
    citations: list[dict]
    known: bool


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


class CardMark(BaseModel):
    known: bool


class RevisionListItem(BaseModel):
    summary_id: uuid.UUID
    summary_title: str
    language: str
    quiz_id: uuid.UUID
    questions: int
    best_score: int | None
    cards: int
    known_cards: int
    created_at: datetime
