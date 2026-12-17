"""Test fixtures.

Unit tests need nothing. Tests using `db` / `auth_client` run against a dedicated
PostgreSQL database (`<name>_test`) built with the real Alembic migrations, so the
migrations themselves are tested too. They are skipped if PostgreSQL is not running.
"""

import os
from collections.abc import Iterator
from pathlib import Path

# Tests never depend on the developer's backend/.env (a real AI key, consent mode, BGE-M3):
# environment variables win over the .env file in pydantic-settings.
os.environ.update(
    AI_PROVIDER="mock",
    EMBEDDING_PROVIDER="mock",
    AI_PROVIDER_MAY_USE_DATA="false",
    AI_DAILY_GENERATIONS_PER_USER="10",
)

import psycopg
import pytest
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, text
from sqlalchemy.engine import make_url
from sqlalchemy.orm import Session, sessionmaker

from app.ai.mock import MockEmbeddingProvider
from app.api.deps import (
    _email_provider,
    _embedding_provider,
    _enqueue_embedding,
    _enqueue_export,
    _enqueue_extraction,
    _enqueue_revision,
    _enqueue_summary,
    _enqueue_tutor,
    _enqueue_visuals,
    _storage,
)
from app.core.config import get_settings
from app.core.database import get_db
from app.email.providers import InMemoryEmailProvider
from app.main import create_app
from app.models import Base
from app.services.rate_limit import InMemoryRateLimiter, get_rate_limiter
from app.storage.local import LocalStorage

BACKEND_DIR = Path(__file__).resolve().parents[1]


@pytest.fixture
def client() -> TestClient:
    return TestClient(create_app())


@pytest.fixture(scope="session")
def test_database_url() -> str:
    url = make_url(get_settings().database_url)
    test_url = url.set(database=f"{url.database}_test")
    admin_dsn = url.set(drivername="postgresql", database="postgres").render_as_string(
        hide_password=False
    )
    try:
        with psycopg.connect(admin_dsn, autocommit=True, connect_timeout=3) as conn:
            conn.execute(f'DROP DATABASE IF EXISTS "{test_url.database}" WITH (FORCE)')
            conn.execute(f'CREATE DATABASE "{test_url.database}"')
    except psycopg.OperationalError:
        # In CI a missing database must fail the run, not turn half the suite green.
        if os.environ.get("CI"):
            raise
        pytest.skip("PostgreSQL is not running: `docker compose up -d postgres`")

    rendered = test_url.render_as_string(hide_password=False)
    cfg = Config(str(BACKEND_DIR / "alembic.ini"))
    cfg.set_main_option("script_location", str(BACKEND_DIR / "alembic"))
    cfg.attributes["database_url"] = rendered
    command.upgrade(cfg, "head")
    return rendered


@pytest.fixture(scope="session")
def session_factory(test_database_url: str) -> sessionmaker[Session]:
    engine = create_engine(test_database_url)
    return sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)


@pytest.fixture
def db(session_factory: sessionmaker[Session]) -> Iterator[Session]:
    session = session_factory()
    yield session
    session.close()
    tables = ", ".join(t.name for t in Base.metadata.sorted_tables)
    with session_factory() as cleanup:
        cleanup.execute(text(f"TRUNCATE {tables} CASCADE"))
        cleanup.commit()


@pytest.fixture
def outbox() -> InMemoryEmailProvider:
    return InMemoryEmailProvider()


@pytest.fixture
def limiter() -> InMemoryRateLimiter:
    return InMemoryRateLimiter()


@pytest.fixture
def storage(tmp_path: Path) -> LocalStorage:
    return LocalStorage(tmp_path / "storage")


@pytest.fixture
def enqueued() -> list:
    """Stored-file ids the API asked the worker to extract (nothing really runs)."""
    return []


@pytest.fixture
def queued() -> dict[str, list]:
    """Summary and embedding tasks the API asked for (nothing really runs)."""
    return {
        "summary": [],
        "embed": [],
        "visuals": [],
        "revision": [],
        "export": [],
        "tutor": [],
    }


@pytest.fixture
def settings():
    """A private copy of the settings; tests may change it (e.g. consent, quota)."""
    return get_settings().model_copy(
        update={"ai_provider": "mock", "embedding_provider": "mock", "gemini_api_key": None}
    )


@pytest.fixture
def auth_client(
    db: Session,
    session_factory: sessionmaker[Session],
    outbox: InMemoryEmailProvider,
    limiter: InMemoryRateLimiter,
    storage: LocalStorage,
    enqueued: list,
    queued: dict[str, list],
    settings,
) -> TestClient:
    app = create_app()

    def test_db() -> Iterator[Session]:
        with session_factory() as session:
            yield session

    app.dependency_overrides[get_db] = test_db
    app.dependency_overrides[_email_provider] = lambda: outbox
    app.dependency_overrides[get_rate_limiter] = lambda: limiter
    app.dependency_overrides[_storage] = lambda: storage
    app.dependency_overrides[_enqueue_extraction] = lambda: enqueued.append
    app.dependency_overrides[_enqueue_summary] = lambda: queued["summary"].append
    app.dependency_overrides[_enqueue_embedding] = lambda: queued["embed"].append
    app.dependency_overrides[_enqueue_visuals] = lambda: queued["visuals"].append
    app.dependency_overrides[_enqueue_revision] = lambda: queued["revision"].append
    app.dependency_overrides[_enqueue_tutor] = lambda: queued["tutor"].append
    app.dependency_overrides[_enqueue_export] = lambda: queued["export"].append
    app.dependency_overrides[_embedding_provider] = lambda: MockEmbeddingProvider(1024)
    app.dependency_overrides[get_settings] = lambda: settings
    return TestClient(app)
