"""Health endpoints.

`/health` is a cheap liveness probe. `/health/ready` checks real dependencies and
reports mocks honestly instead of pretending an AI provider is connected.
"""

import redis
from fastapi import APIRouter
from sqlalchemy import text

from app import __version__
from app.ai.factory import ai_is_configured, ai_model_name
from app.core.config import get_settings
from app.core.database import engine
from app.schemas.health import ComponentStatus, HealthResponse

router = APIRouter(tags=["health"])


@router.get("/health")
def health() -> dict:
    return {"status": "ok"}


@router.get("/health/ready", response_model=HealthResponse)
def readiness() -> HealthResponse:
    settings = get_settings()
    components: dict[str, ComponentStatus] = {}

    try:
        with engine.connect() as conn:
            conn.execute(text("SELECT 1"))
            has_vector = conn.execute(
                text("SELECT 1 FROM pg_extension WHERE extname = 'vector'")
            ).first()
        components["database"] = ComponentStatus(
            status="ok", detail="pgvector enabled" if has_vector else "pgvector NOT enabled"
        )
    except Exception as exc:  # noqa: BLE001 — report, don't crash the probe
        components["database"] = ComponentStatus(status="unavailable", detail=type(exc).__name__)

    try:
        redis.Redis.from_url(settings.redis_url, socket_connect_timeout=2).ping()
        components["redis"] = ComponentStatus(status="ok")
    except Exception as exc:  # noqa: BLE001
        components["redis"] = ComponentStatus(status="unavailable", detail=type(exc).__name__)

    if settings.ai_provider == "mock":
        components["ai_provider"] = ComponentStatus(status="mock", detail="mock")
    elif ai_is_configured(settings):
        components["ai_provider"] = ComponentStatus(
            status="ok", detail=":".join(ai_model_name(settings))
        )
    else:  # chosen but no key: say so, never pretend it is connected
        components["ai_provider"] = ComponentStatus(
            status="not_configured", detail=settings.ai_provider
        )
    components["embeddings"] = ComponentStatus(
        status="mock" if settings.embedding_provider == "mock" else "ok",
        detail=settings.embedding_provider,
    )

    degraded = any(c.status == "unavailable" for c in components.values())
    return HealthResponse(
        status="degraded" if degraded else "ok",
        version=__version__,
        environment=settings.environment,
        components=components,
    )
