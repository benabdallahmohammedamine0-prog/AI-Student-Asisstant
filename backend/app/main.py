"""FastAPI entry point: `uv run uvicorn app.main:app --reload`."""

import logging
import threading
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app import __version__
from app.api.router import api_router
from app.core.body_limit import BodySizeLimitMiddleware
from app.core.config import check_production, get_settings
from app.core.csrf import OriginCheckMiddleware
from app.core.logging import configure_logging
from app.core.security_headers import SecurityHeadersMiddleware


def _warm_up_embeddings() -> None:
    """Load the local embedding model once, in the background, so the first search
    does not wait ~60 s for it (and does not run past the web proxy's timeout)."""
    try:
        from app.ai.factory import get_embedding_provider

        get_embedding_provider().embed_query("warm-up")
    except Exception:  # search will report its own error; the API keeps running
        logging.getLogger(__name__).exception("embedding model warm-up failed")


@asynccontextmanager
async def lifespan(_app: FastAPI) -> AsyncIterator[None]:
    if get_settings().embedding_provider != "mock":
        threading.Thread(target=_warm_up_embeddings, daemon=True, name="embed-warmup").start()
    yield


def create_app() -> FastAPI:
    settings = get_settings()
    configure_logging(settings.log_level)
    check_production(settings)

    production = settings.environment == "production"
    app = FastAPI(
        title=settings.app_name,
        version=__version__,
        lifespan=lifespan,
        # The API description stays private in production (less to map for an attacker).
        docs_url=None if production else "/docs",
        redoc_url=None if production else "/redoc",
        openapi_url=None if production else "/openapi.json",
    )
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )
    app.add_middleware(OriginCheckMiddleware, allowed_origins=settings.cors_origins)
    # The largest body is a PDF upload; 1 MB of margin covers the multipart envelope.
    app.add_middleware(
        BodySizeLimitMiddleware, max_bytes=(settings.max_upload_mb + 1) * 1024 * 1024
    )
    # Outermost: also covers the CORS preflight answers and the refusals above.
    app.add_middleware(SecurityHeadersMiddleware, hsts=production)
    app.include_router(api_router, prefix=settings.api_prefix)
    return app


app = create_app()
