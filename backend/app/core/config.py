"""Application settings, loaded from environment variables (and .env in development).

Secrets (API keys, SMTP passwords) only ever live here, never in frontend code.
"""

from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import Field, SecretStr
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

    # AI layer (spec §8.3). "mock" works without any key and says so in every output.
    ai_provider: Literal["mock", "gemini"] = "mock"
    gemini_api_key: SecretStr | None = None  # never sent to the browser
    gemini_model: str = "gemini-3.8-flash"
    ai_timeout_seconds: int = 240
    # Must be true when the provider's terms let it reuse the content it receives
    # (e.g. the Gemini free tier). Users then see a warning and must accept it before
    # anything is sent (spec §10.2: no training on user PDFs without explicit consent).
    ai_provider_may_use_data: bool = False
    # Generations that really call the provider, per user and per day (cache hits are free).
    ai_daily_generations_per_user: int = 10
    # Rough cost per million tokens, for ai_usage_logs (0 on a free tier).
    ai_input_usd_per_mtok: float = 0.0
    ai_output_usd_per_mtok: float = 0.0
    ai_max_input_chars: int = 600_000  # ~150k tokens: whole course in one call

    # Embeddings (spec §16 n° 3: BGE-M3, local, multilingual, 1024 dimensions)
    embedding_provider: Literal["mock", "bge-m3"] = "mock"
    embedding_model_name: str = "BAAI/bge-m3"
    embedding_dimension: int = 1024
    embedding_batch_size: int = 8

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
