"""Shared FastAPI dependencies."""

import uuid
from collections.abc import Callable
from typing import Annotated

from fastapi import Depends, HTTPException, Request, status
from sqlalchemy.orm import Session

from app.ai.base import EmbeddingProvider
from app.ai.factory import get_embedding_provider
from app.core.config import Settings, get_settings
from app.core.database import get_db
from app.email.base import EmailProvider
from app.email.providers import get_email_provider
from app.models.user import User
from app.services.auth import user_for_session
from app.services.rate_limit import Limit, RateLimiter, RateLimitExceeded, get_rate_limiter
from app.storage.base import StorageProvider
from app.storage.factory import get_storage

DbSession = Annotated[Session, Depends(get_db)]
AppSettings = Annotated[Settings, Depends(get_settings)]
Limiter = Annotated[RateLimiter, Depends(get_rate_limiter)]


def _email_provider() -> EmailProvider:
    return get_email_provider()


Mailer = Annotated[EmailProvider, Depends(_email_provider)]


def client_ip(request: Request) -> str:
    # Uvicorn rewrites request.client from X-Forwarded-For only for trusted proxies
    # (--forwarded-allow-ips), so this value cannot be spoofed by the browser.
    return request.client.host if request.client else "unknown"


def session_token(request: Request, settings: AppSettings) -> str | None:
    """The web sends the HttpOnly cookie; the mobile app sends `Authorization: Bearer`.

    Both carry the same kind of server session (ADR 0007, ADR 0015). A bearer token is
    never attached by a browser on its own, so it needs no CSRF check.
    """
    cookie = request.cookies.get(settings.session_cookie_name)
    if cookie:
        return cookie
    scheme, _, value = request.headers.get("authorization", "").partition(" ")
    if scheme.lower() == "bearer" and 20 <= len(value.strip()) <= 200:
        return value.strip()
    return None


def get_current_user(db: DbSession, token: Annotated[str | None, Depends(session_token)]) -> User:
    user = user_for_session(db, token)
    if user is None:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, detail="not_authenticated")
    return user


CurrentUserDep = Annotated[User, Depends(get_current_user)]


def _storage() -> StorageProvider:
    return get_storage()


Storage = Annotated[StorageProvider, Depends(_storage)]


def _enqueue_extraction() -> Callable[[uuid.UUID], None]:
    def enqueue(stored_file_id: uuid.UUID) -> None:
        # Imported here so the API does not load Celery's task module at startup.
        from app.workers.tasks import extract_stored_file

        extract_stored_file.delay(str(stored_file_id))

    return enqueue


EnqueueExtraction = Annotated[Callable[[uuid.UUID], None], Depends(_enqueue_extraction)]


def _enqueue_summary() -> Callable[[uuid.UUID], None]:
    def enqueue(summary_id: uuid.UUID) -> None:
        from app.workers.tasks import generate_summary

        generate_summary.delay(str(summary_id))

    return enqueue


EnqueueSummary = Annotated[Callable[[uuid.UUID], None], Depends(_enqueue_summary)]


def _enqueue_visuals() -> Callable[[uuid.UUID], None]:
    def enqueue(summary_id: uuid.UUID) -> None:
        from app.workers.tasks import generate_visuals

        generate_visuals.delay(str(summary_id))

    return enqueue


EnqueueVisuals = Annotated[Callable[[uuid.UUID], None], Depends(_enqueue_visuals)]


def _enqueue_revision() -> Callable[[uuid.UUID], None]:
    def enqueue(summary_id: uuid.UUID) -> None:
        from app.workers.tasks import generate_revision

        generate_revision.delay(str(summary_id))

    return enqueue


EnqueueRevision = Annotated[Callable[[uuid.UUID], None], Depends(_enqueue_revision)]


def _enqueue_fit() -> Callable[[uuid.UUID], None]:
    def enqueue(user_id: uuid.UUID) -> None:
        from app.workers.tasks import fit_schedule

        fit_schedule.delay(str(user_id))

    return enqueue


EnqueueFit = Annotated[Callable[[uuid.UUID], None], Depends(_enqueue_fit)]


def _enqueue_tutor() -> Callable[[uuid.UUID], None]:
    def enqueue(turn_id: uuid.UUID) -> None:
        from app.workers.tasks import answer_tutor

        answer_tutor.delay(str(turn_id))

    return enqueue


EnqueueTutor = Annotated[Callable[[uuid.UUID], None], Depends(_enqueue_tutor)]


def _enqueue_export() -> Callable[[uuid.UUID], None]:
    def enqueue(export_id: uuid.UUID) -> None:
        from app.workers.tasks import export_pdf

        export_pdf.delay(str(export_id))

    return enqueue


EnqueueExport = Annotated[Callable[[uuid.UUID], None], Depends(_enqueue_export)]


def _enqueue_embedding() -> Callable[[uuid.UUID], None]:
    def enqueue(stored_file_id: uuid.UUID) -> None:
        from app.workers.tasks import embed_stored_file

        embed_stored_file.delay(str(stored_file_id))

    return enqueue


EnqueueEmbedding = Annotated[Callable[[uuid.UUID], None], Depends(_enqueue_embedding)]


def _embedding_provider() -> EmbeddingProvider:
    # BGE-M3 is loaded on the first search, once per API process (~2.3 GB of memory).
    return get_embedding_provider()


Embedder = Annotated[EmbeddingProvider, Depends(_embedding_provider)]


def enforce_limits(limiter: RateLimiter, checks: list[tuple[Limit, str]]) -> None:
    """Count one hit on each limit; 429 with Retry-After as soon as one is exceeded."""
    try:
        for limit, key in checks:
            limiter.hit(limit, key)
    except RateLimitExceeded as exc:
        raise HTTPException(
            status.HTTP_429_TOO_MANY_REQUESTS,
            detail="too_many_attempts",
            headers={"Retry-After": str(exc.retry_after)},
        ) from exc
