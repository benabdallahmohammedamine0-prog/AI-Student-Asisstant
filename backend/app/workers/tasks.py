"""Celery tasks. Job state lives in PostgreSQL (`processing_jobs`), not in Celery results."""

import uuid
from datetime import UTC, datetime

from app.core.config import get_settings
from app.core.database import SessionLocal
from app.services.extraction import run_extraction
from app.storage.factory import get_storage
from app.workers.celery_app import celery_app


@celery_app.task(name="system.ping")
def ping() -> dict:
    """Proves a worker is consuming the queue."""
    return {"pong": True, "at": datetime.now(UTC).isoformat()}


@celery_app.task(name="pdf.extract")  # routed to the "pdf" queue by task_routes
def extract_stored_file(stored_file_id: str) -> str:
    """Extract one stored PDF (text layer, OCR, structure, chunks). Idempotent."""
    settings = get_settings()
    return run_extraction(
        SessionLocal,
        get_storage(settings),
        uuid.UUID(stored_file_id),
        stale_minutes=settings.pdf_stale_minutes,
        batch_pages=settings.pdf_batch_pages,
    )
