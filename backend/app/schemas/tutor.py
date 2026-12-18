"""AI tutor as the API returns it. Answer blocks use the summary block shape (§6.4)."""

import uuid
from datetime import datetime
from typing import Any

from pydantic import BaseModel, Field

from app.ai.tutor import MAX_QUESTION_CHARS
from app.models.enums import Language, SummaryStatus, TutorMode


class TutorAsk(BaseModel):
    question: str = Field(default="", max_length=MAX_QUESTION_CHARS)
    mode: TutorMode = TutorMode.ASK
    # Required for "simpler" and "example": the answer to continue.
    follow_up_of: uuid.UUID | None = None
    language: Language
    accept_data_use: bool = False


class TutorTurnOut(BaseModel):
    id: uuid.UUID
    document_id: uuid.UUID | None  # exactly one of the two is set
    course_id: uuid.UUID | None
    follow_up_of: uuid.UUID | None
    mode: TutorMode
    question: str
    language: Language
    status: SummaryStatus
    error_code: str | None
    in_course: bool | None  # None until answered
    blocks: list[dict[str, Any]]
    is_mock: bool
    created_at: datetime
