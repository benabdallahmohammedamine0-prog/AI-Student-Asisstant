"""AI provider abstraction (spec §8.3).

Business services depend only on these interfaces. Swapping the external API for an
open-source or local model means adding a new implementation, not rewriting services.
"""

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Any


@dataclass(frozen=True)
class GenerationRequest:
    task: str  # e.g. "summary", "simplify", "translate", "diagram", "mind_map", "quiz"
    prompt: str
    system: str | None = None
    prompt_version: str = "v0"
    max_output_tokens: int = 2048
    json_output: bool = True
    # JSON Schema the output must follow (providers that support it enforce it).
    json_schema: dict[str, Any] | None = None
    temperature: float = 0.2


@dataclass(frozen=True)
class GenerationResult:
    text: str
    provider: str
    model: str
    input_tokens: int = 0
    output_tokens: int = 0
    latency_ms: int = 0
    metadata: dict = field(default_factory=dict)


class AIProvider(ABC):
    name: str
    model: str
    is_mock: bool = False

    @abstractmethod
    def generate(self, request: GenerationRequest) -> GenerationResult:
        """Run one generation. Implementations must raise AIProviderError on failure."""


class EmbeddingProvider(ABC):
    name: str
    model: str
    dimension: int
    is_mock: bool = False

    @abstractmethod
    def embed(self, texts: list[str]) -> list[list[float]]:
        """Return one unit vector per input text. Must support Arabic (spec §8.3)."""

    def embed_query(self, text: str) -> list[float]:
        """Vector for a search query (some models use a different prefix)."""
        return self.embed([text])[0]


class AIProviderError(RuntimeError):
    """A provider failure. `code` is safe to show; `retryable` drives Celery retries."""

    def __init__(self, code: str, *, retryable: bool = False, detail: str = "") -> None:
        super().__init__(f"{code}: {detail}" if detail else code)
        self.code = code
        self.retryable = retryable
        self.detail = detail


class AINotConfigured(RuntimeError):
    """The configured provider lacks its key: never pretend it is connected."""
