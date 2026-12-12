"""Pick the configured providers. New providers are registered here only."""

from app.ai.base import AIProvider, EmbeddingProvider
from app.ai.mock import MockAIProvider, MockEmbeddingProvider
from app.core.config import Settings, get_settings


def get_ai_provider(settings: Settings | None = None) -> AIProvider:
    settings = settings or get_settings()
    if settings.ai_provider == "mock":
        return MockAIProvider()
    raise ValueError(f"Unknown AI provider: {settings.ai_provider}")


def get_embedding_provider(settings: Settings | None = None) -> EmbeddingProvider:
    settings = settings or get_settings()
    if settings.embedding_provider == "mock":
        return MockEmbeddingProvider(settings.embedding_dimension)
    raise ValueError(f"Unknown embedding provider: {settings.embedding_provider}")
