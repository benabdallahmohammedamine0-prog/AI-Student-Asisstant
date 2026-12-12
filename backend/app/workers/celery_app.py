"""Celery application (spec §8.6).

Four queues: `default` (light tasks), `pdf` (CPU-heavy extraction/OCR),
`ai` (provider calls), `render` (PDF export, Mermaid validation).
Job state is persisted in `processing_jobs`.
Run the worker in Docker: Celery is not officially supported on Windows
(locally on Windows, use `--pool=solo`).
"""

from celery import Celery
from kombu import Exchange, Queue

from app.core.config import get_settings

settings = get_settings()

celery_app = Celery(
    "ai_study_assistant",
    broker=settings.redis_url,
    include=["app.workers.tasks"],
)

QUEUE_NAMES = ("default", "pdf", "ai", "render")

celery_app.conf.update(
    # Each queue gets its own exchange and routing key. A bare Queue("pdf") would be
    # bound with the default key "default", so every task would be copied to all four
    # queues and run four times.
    task_queues=tuple(Queue(name, Exchange(name), routing_key=name) for name in QUEUE_NAMES),
    task_default_queue="default",
    task_default_exchange="default",
    task_default_routing_key="default",
    task_acks_late=True,  # a task lost when a worker dies is redelivered
    worker_prefetch_multiplier=1,  # long CPU tasks: don't hoard messages
    task_ignore_result=True,  # results go to PostgreSQL, not Redis
    task_serializer="json",
    accept_content=["json"],
    timezone="UTC",
    broker_connection_retry_on_startup=True,
)
