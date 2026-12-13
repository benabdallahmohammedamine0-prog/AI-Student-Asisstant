"""PDF exports (Phase 6)."""

import uuid
from datetime import datetime

from pydantic import BaseModel


class ExportOut(BaseModel):
    id: uuid.UUID
    summary_id: uuid.UUID
    status: str  # queued | running | succeeded | failed
    error_code: str | None
    size_bytes: int | None
    page_count: int | None
    created_at: datetime
    finished_at: datetime | None


class ExportListItem(ExportOut):
    summary_title: str
    language: str
