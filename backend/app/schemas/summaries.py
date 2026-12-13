"""AI summaries and search as the API returns them (spec §6.4 blocks inside `content`)."""

import uuid
from datetime import datetime
from typing import Any

from pydantic import BaseModel, Field

from app.models.enums import Language, SummaryLength, SummaryLevel, SummaryStatus


class AIStatusOut(BaseModel):
    configured: bool
    provider: str
    model: str
    is_mock: bool
    may_use_data: bool  # the provider may reuse what it receives: consent required
    daily_limit: int
    used_today: int


class SummaryCreate(BaseModel):
    language: Language
    level: SummaryLevel = SummaryLevel.NORMAL
    length: SummaryLength = SummaryLength.MEDIUM
    accept_data_use: bool = False


class SummaryItem(BaseModel):
    id: uuid.UUID
    document_id: uuid.UUID
    document_filename: str
    course_id: uuid.UUID
    course_title: str
    title: str | None
    language: Language
    level: SummaryLevel
    length: SummaryLength
    status: SummaryStatus
    error_code: str | None
    from_cache: bool
    is_edited: bool
    is_mock: bool
    created_at: datetime


class SummaryOut(SummaryItem):
    provider: str
    model: str
    prompt_version: str
    finished_at: datetime | None
    content: dict[str, Any]


class BlockEdit(BaseModel):
    text: str | None = Field(default=None, max_length=4000)
    items: list[str] | None = Field(default=None, max_length=50)


class ReportCreate(BaseModel):
    block_id: str | None = Field(default=None, max_length=60)
    message: str = Field(min_length=3, max_length=1000)


class SearchHit(BaseModel):
    chunk_index: int
    page_start: int
    page_end: int
    text: str
    bbox: dict[str, Any] | None
    score: float


class SearchOut(BaseModel):
    query: str
    results: list[SearchHit]
