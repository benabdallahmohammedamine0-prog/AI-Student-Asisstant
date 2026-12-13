"""Courses, documents and extracted pages as the API returns them."""

import uuid
from datetime import datetime
from typing import Any

from pydantic import BaseModel, Field

from app.models.enums import DocumentStatus, JobStatus, Language


class JobOut(BaseModel):
    status: JobStatus
    stage: str | None
    progress: int
    error: str | None = None


class DocumentSummary(BaseModel):
    id: uuid.UUID
    filename: str
    status: DocumentStatus
    page_count: int | None
    created_at: datetime
    job: JobOut | None = None


class DocumentOut(DocumentSummary):
    course_id: uuid.UUID
    course_title: str
    size_bytes: int
    language: Language | None
    unreadable_pages: list[int] = []
    ocr_pages: int = 0
    search_ready: bool = False


class CourseOut(BaseModel):
    id: uuid.UUID
    title: str
    subject: str | None
    created_at: datetime
    updated_at: datetime
    documents: list[DocumentSummary]


class CourseUpdate(BaseModel):
    title: str | None = Field(default=None, min_length=1, max_length=200)
    subject: str | None = Field(default=None, max_length=120)


class PageOut(BaseModel):
    number: int
    width: float | None
    height: float | None
    text: str | None
    has_text_layer: bool
    ocr_used: bool
    is_unreadable: bool
    blocks: list[dict[str, Any]]


class PagesOut(BaseModel):
    document_id: uuid.UUID
    page_count: int | None
    pages: list[PageOut]


class DeleteAccountRequest(BaseModel):
    password: str = Field(min_length=1, max_length=128)
