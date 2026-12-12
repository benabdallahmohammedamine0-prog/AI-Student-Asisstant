"""AI provider abstraction (spec §8.3).

Business services depend only on these interfaces. Swapping the external API for an
open-source or local model means adding a new implementation, not rewriting services.
"""

from abc import ABC, abstractmethod
from dataclasses import dataclass, field


@dataclass(frozen=True)
class GenerationRequest:
    task: str  # e.g. "summary", "simplify", "translate", "diagram", "mind_map", "quiz"
    prompt: str
    system: str | None = None
    prompt_version: str = "v0"
    max_output_tokens: int = 2048
    json_output: bool = True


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

    @abstractmethod
    def generate(self, request: GenerationRequest) -> GenerationResult:
        """Run one generation. Implementations must raise AIProviderError on failure."""


class EmbeddingProvider(ABC):
    name: str
    model: str
    dimension: int

    @abstractmethod
    def embed(self, texts: list[str]) -> list[list[float]]:
        """Return one vector per input text. Must support Arabic (spec §8.3)."""


class AIProviderError(RuntimeError):
    """Raised for provider failures; Celery tasks retry with backoff on this error."""
