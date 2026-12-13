"""Pick the configured providers. New providers are registered here only."""

from app.ai.base import AINotConfigured, AIProvider, EmbeddingProvider
from app.ai.mock import MockAIProvider, MockEmbeddingProvider
from app.core.config import Settings, get_settings


def get_ai_provider(settings: Settings | None = None) -> AIProvider:
    settings = settings or get_settings()
    if settings.ai_provider == "mock":
        return MockAIProvider()
    if settings.ai_provider == "gemini":
        key = settings.gemini_api_key.get_secret_value() if settings.gemini_api_key else ""
        if not key.strip():
            raise AINotConfigured("AI_PROVIDER=gemini but GEMINI_API_KEY is empty")
        from app.ai.gemini import GeminiProvider

        return GeminiProvider(key.strip(), settings.gemini_model, settings.ai_timeout_seconds)
    raise ValueError(f"Unknown AI provider: {settings.ai_provider}")


def ai_is_configured(settings: Settings | None = None) -> bool:
    settings = settings or get_settings()
    if settings.ai_provider == "gemini":
        return bool(settings.gemini_api_key and settings.gemini_api_key.get_secret_value().strip())
    return True


def ai_model_name(settings: Settings | None = None) -> tuple[str, str]:
    """(provider, model) without creating a client — used for cache keys and display."""
    settings = settings or get_settings()
    if settings.ai_provider == "gemini":
        return "gemini", settings.gemini_model
    return MockAIProvider.name, MockAIProvider.model


def get_embedding_provider(settings: Settings | None = None) -> EmbeddingProvider:
    settings = settings or get_settings()
    if settings.embedding_provider == "mock":
        return MockEmbeddingProvider(settings.embedding_dimension)
    if settings.embedding_provider == "bge-m3":
        from app.ai.bge_m3 import BgeM3EmbeddingProvider

        return BgeM3EmbeddingProvider(settings.embedding_model_name, settings.embedding_batch_size)
    raise ValueError(f"Unknown embedding provider: {settings.embedding_provider}")
