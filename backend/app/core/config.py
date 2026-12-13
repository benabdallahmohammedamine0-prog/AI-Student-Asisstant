"""Application settings, loaded from environment variables (and .env in development).

Secrets (API keys, SMTP passwords) only ever live here, never in frontend code.
"""

from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    # General
    app_name: str = "AI Study Assistant"
    environment: Literal["development", "test", "production"] = "development"
    log_level: str = "INFO"
    api_prefix: str = "/api/v1"
    cors_origins: list[str] = Field(default_factory=lambda: ["http://localhost:3000"])

    # Database (PostgreSQL + pgvector)
    database_url: str = "postgresql+psycopg://study:study@localhost:5432/study"

    # Task queue (Celery + Redis)
    redis_url: str = "redis://localhost:6379/0"

    # AI layer — "mock" until a real provider is configured (spec §8.3)
    ai_provider: Literal["mock"] = "mock"
    embedding_provider: Literal["mock"] = "mock"
    embedding_dimension: int = 1024

    # File storage — "local" in development, "s3" in production (spec §8.4)
    storage_backend: Literal["local"] = "local"
    storage_local_root: Path = Path("data/storage")
    max_upload_mb: int = 50

    # PDF processing (spec §4.4). Extraction runs on CPU at roughly 3–5 s per page.
    pdf_max_pages: int = 300
    pdf_batch_pages: int = 8  # pages per Docling call; progress is reported between calls
    pdf_stale_minutes: int = 120  # a "running" extraction older than this may be taken over

    # Email — SMTP; Mailpit in development (spec §8.4)
    email_backend: Literal["smtp", "memory"] = "smtp"
    smtp_host: str = "localhost"
    smtp_port: int = 1025
    smtp_username: str | None = None
    smtp_password: str | None = None
    smtp_use_tls: bool = False
    email_from: str = "AI Study Assistant <no-reply@ai-study.local>"

    # Authentication (spec §4.1, §10.1; ADR 0007)
    web_url: str = "http://localhost:3000"  # used to build links in emails
    session_cookie_name: str = "ai_study_session"
    session_ttl_days: int = 30
    session_cookie_secure: bool = False  # must be true in production (HTTPS only)
    password_reset_ttl_minutes: int = 30
    rate_limit_backend: Literal["redis", "memory"] = "redis"


@lru_cache
def get_settings() -> Settings:
    return Settings()
