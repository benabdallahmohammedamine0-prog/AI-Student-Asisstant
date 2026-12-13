"""Google Gemini provider (spec §16 n° 2: Gemini for testing).

The API key comes from the environment only. Nothing here runs in the browser.
"""

import time

from google import genai
from google.genai import errors, types

from app.ai.base import AIProvider, AIProviderError, GenerationRequest, GenerationResult

RETRYABLE_STATUS = {408, 429, 500, 502, 503, 504}
LONG_WAIT_SECONDS = 600  # beyond this, a 429 is a daily quota, not a burst


def _retry_delay_seconds(exc: Exception) -> float:
    """Google's RetryInfo ("retryDelay": "66781s") from a 429 body; 0 when absent."""
    import json
    import re

    body = json.dumps(getattr(exc, "details", None) or getattr(exc, "response_json", None) or {})
    match = re.search(r'"retryDelay":\s*"(\d+(?:\.\d+)?)s"', body)
    return float(match.group(1)) if match else 0.0


def _is_network_error(exc: Exception) -> bool:
    """Timeouts, refused or dropped connections. The SDK talks through httpx or its fork
    httpx2 (and httpcore underneath), whose classes are unrelated: match by name."""
    if isinstance(exc, (TimeoutError, ConnectionError)):
        return True
    for cls in type(exc).__mro__:
        root = cls.__module__.split(".")[0]
        if root in {"httpx", "httpx2", "httpcore", "httpcore2"} and cls.__name__ in {
            "TransportError",
            "TimeoutException",
            "NetworkError",
            "ProtocolError",
        }:
            return True
    return False


class GeminiProvider(AIProvider):
    name = "gemini"

    def __init__(self, api_key: str, model: str, timeout_seconds: int = 240) -> None:
        self.model = model
        self._client = genai.Client(
            api_key=api_key,
            # One retry policy only: the Celery task's (3 tries, visible to the student).
            # The SDK would otherwise retry 5 times on its own, up to 20 min per call.
            http_options=types.HttpOptions(
                timeout=timeout_seconds * 1000,
                retry_options=types.HttpRetryOptions(attempts=1),
            ),
        )

    def generate(self, request: GenerationRequest) -> GenerationResult:
        config = types.GenerateContentConfig(
            system_instruction=request.system,
            max_output_tokens=request.max_output_tokens,
            temperature=request.temperature,
            response_mime_type="application/json" if request.json_output else None,
            response_json_schema=request.json_schema if request.json_output else None,
        )
        started = time.monotonic()
        try:
            response = self._client.models.generate_content(
                model=self.model, contents=request.prompt, config=config
            )
        except errors.APIError as exc:
            status = getattr(exc, "code", None) or 0
            if status == 429 and _retry_delay_seconds(exc) > LONG_WAIT_SECONDS:
                # The daily quota: trying again in 30 s cannot work, say so at once.
                raise AIProviderError(
                    "ai_provider_quota", retryable=False, detail="HTTP 429 (daily quota)"
                ) from exc
            code = "ai_rate_limited" if status == 429 else "ai_unavailable"
            raise AIProviderError(
                code, retryable=status in RETRYABLE_STATUS, detail=f"HTTP {status}"
            ) from exc
        except Exception as exc:
            if _is_network_error(exc):  # timeout, connection refused, DNS…
                raise AIProviderError(
                    "ai_unavailable", retryable=True, detail=type(exc).__name__
                ) from exc
            raise
        latency_ms = int((time.monotonic() - started) * 1000)

        finish = ""
        if response.candidates:
            finish = str(response.candidates[0].finish_reason or "")
        text = response.text or ""
        if "MAX_TOKENS" in finish:
            raise AIProviderError("ai_output_truncated", detail=finish)
        if not text:
            raise AIProviderError("ai_empty_output", detail=finish or "no candidates")

        usage = response.usage_metadata
        output_tokens = 0
        input_tokens = 0
        if usage is not None:
            input_tokens = usage.prompt_token_count or 0
            output_tokens = (usage.candidates_token_count or 0) + (usage.thoughts_token_count or 0)
        return GenerationResult(
            text=text,
            provider=self.name,
            model=self.model,
            input_tokens=input_tokens,
            output_tokens=output_tokens,
            latency_ms=latency_ms,
            metadata={"finish_reason": finish},
        )
