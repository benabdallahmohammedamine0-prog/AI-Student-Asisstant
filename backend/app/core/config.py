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
    storage_backend: Literal["local", "s3"] = "local"
    storage_local_root: Path = Path("data/storage")
    # S3-compatible bucket — Cloudflare R2 in production (ADR 0013). The bucket stays
    # private; R2 endpoint: https://<account_id>.r2.cloudflarestorage.com, region "auto".
    s3_endpoint_url: str | None = None
    s3_bucket: str | None = None
    s3_region: str = "auto"
    s3_access_key_id: str | None = None
    s3_secret_access_key: SecretStr | None = None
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
    smtp_use_tls: bool = False  # STARTTLS (Brevo: smtp-relay.brevo.com:587, ADR 0013)
    smtp_ssl: bool = False  # implicit TLS (port 465) instead of STARTTLS
    email_from: str = "AI Study Assistant <no-reply@ai-study.local>"

    # Authentication (spec §4.1, §10.1; ADR 0007)
    web_url: str = "http://localhost:3000"  # used to build links in emails
    session_cookie_name: str = "ai_study_session"
    session_ttl_days: int = 30
    session_cookie_secure: bool = False  # must be true in production (HTTPS only)
    password_reset_ttl_minutes: int = 30
    rate_limit_backend: Literal["redis", "memory"] = "redis"


def production_problems(settings: Settings) -> list[str]:
    """Settings that are fine on a laptop but unsafe or fake in production.

    With ENVIRONMENT=production the API and the worker refuse to start while this list
    is not empty (spec §10.1; NF-12: no mock presented as a real service).
    """
    if settings.environment != "production":
        return []
    problems: list[str] = []
    local_hosts = ("localhost", "127.0.0.1", "mailpit")
    if not settings.session_cookie_secure:
        problems.append("SESSION_COOKIE_SECURE must be true (HTTPS only)")
    if not settings.web_url.startswith("https://"):
        problems.append("WEB_URL must be an https:// address")
    if any(not o.startswith("https://") for o in settings.cors_origins):
        problems.append("CORS_ORIGINS must only list https:// origins")
    if ":study@" in settings.database_url:
        problems.append("DATABASE_URL still uses the development password")
    if settings.ai_provider == "mock":
        problems.append("AI_PROVIDER=mock would present sample text as AI output")
    if settings.ai_provider == "gemini" and not settings.gemini_api_key:
        problems.append("GEMINI_API_KEY is empty")
    if settings.embedding_provider == "mock":
        problems.append("EMBEDDING_PROVIDER=mock would make search meaningless")
    if settings.storage_backend != "s3":
        problems.append("STORAGE_BACKEND must be s3 (Cloudflare R2, ADR 0013)")
    if settings.email_backend != "smtp":
        problems.append("EMAIL_BACKEND must be smtp (password reset emails)")
    elif settings.smtp_host in local_hosts:
        problems.append("SMTP_HOST points to a development server (Brevo: smtp-relay.brevo.com)")
    elif not (settings.smtp_use_tls or settings.smtp_ssl):
        problems.append("SMTP needs SMTP_USE_TLS=true (or SMTP_SSL=true)")
    elif not (settings.smtp_username and settings.smtp_password):
        problems.append("SMTP_USERNAME and SMTP_PASSWORD are required")
    if settings.rate_limit_backend != "redis":
        problems.append("RATE_LIMIT_BACKEND must be redis (shared between processes)")
    return problems


def check_production(settings: Settings) -> None:
    problems = production_problems(settings)
    if problems:
        raise RuntimeError("Unsafe production settings:\n- " + "\n- ".join(problems))


@lru_cache
def get_settings() -> Settings:
    return Settings()
