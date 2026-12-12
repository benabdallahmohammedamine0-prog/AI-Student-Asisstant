"""Celery tasks. Phase 1 only ships a health-check task; processing comes in Phase 3."""

from datetime import UTC, datetime

from app.workers.celery_app import celery_app


@celery_app.task(name="system.ping")
def ping() -> dict:
    """Proves a worker is consuming the queue."""
    return {"pong": True, "at": datetime.now(UTC).isoformat()}
