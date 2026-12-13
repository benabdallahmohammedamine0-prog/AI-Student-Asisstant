"""GeminiProvider against a fake SDK client: no network, no key (ADR 0009)."""

import httpx
import pytest
from google.genai import errors, types

from app.ai.base import AINotConfigured, AIProviderError, GenerationRequest
from app.ai.factory import ai_is_configured, get_ai_provider
from app.ai.gemini import GeminiProvider
from app.core.config import Settings

REQUEST = GenerationRequest(
    task="summary", prompt="cours", system="règles", json_schema={"type": "object"}
)


def provider_answering(answer):
    provider = GeminiProvider(api_key="test-key-not-real", model="gemini-test")
    calls = []

    def generate_content(*, model, contents, config):
        calls.append((model, contents, config))
        if isinstance(answer, Exception):
            raise answer
        return answer

    provider._client.models.generate_content = generate_content  # type: ignore[method-assign]
    return provider, calls


def response(text, finish="STOP"):
    return types.GenerateContentResponse(
        candidates=[
            types.Candidate(
                content=types.Content(parts=[types.Part(text=text)], role="model"),
                finish_reason=finish,
            )
        ],
        usage_metadata=types.GenerateContentResponseUsageMetadata(
            prompt_token_count=1200, candidates_token_count=300, thoughts_token_count=50
        ),
    )


def test_json_schema_and_system_rules_are_sent_and_usage_is_read():
    provider, calls = provider_answering(response('{"title": "x"}'))
    result = provider.generate(REQUEST)
    model, contents, config = calls[0]
    assert (model, contents) == ("gemini-test", "cours")
    assert config.response_mime_type == "application/json"
    assert config.response_json_schema == {"type": "object"}
    assert config.system_instruction == "règles"
    assert (result.text, result.input_tokens, result.output_tokens) == ('{"title": "x"}', 1200, 350)
    assert (result.provider, result.model) == ("gemini", "gemini-test")


@pytest.mark.parametrize(
    ("status", "code", "retryable"),
    [
        (429, "ai_rate_limited", True),
        (503, "ai_unavailable", True),
        (400, "ai_unavailable", False),
        (403, "ai_unavailable", False),
    ],
)
def test_http_errors_become_safe_codes(status, code, retryable):
    provider, _ = provider_answering(
        errors.APIError(status, {"error": {"message": "secret detail"}})
    )
    with pytest.raises(AIProviderError) as exc:
        provider.generate(REQUEST)
    assert (exc.value.code, exc.value.retryable) == (code, retryable)


def test_network_errors_are_retryable():
    provider, _ = provider_answering(httpx.ConnectTimeout("timeout"))
    with pytest.raises(AIProviderError) as exc:
        provider.generate(REQUEST)
    assert (exc.value.code, exc.value.retryable) == ("ai_unavailable", True)


def test_truncated_and_empty_outputs_are_errors():
    provider, _ = provider_answering(response('{"title": ', finish="MAX_TOKENS"))
    with pytest.raises(AIProviderError, match="ai_output_truncated"):
        provider.generate(REQUEST)
    provider, _ = provider_answering(response(""))
    with pytest.raises(AIProviderError, match="ai_empty_output"):
        provider.generate(REQUEST)


def test_no_key_means_not_configured_never_a_fake_success():
    settings = Settings(ai_provider="gemini", gemini_api_key=None)
    assert ai_is_configured(settings) is False
    with pytest.raises(AINotConfigured):
        get_ai_provider(settings)
    assert ai_is_configured(Settings(ai_provider="gemini", gemini_api_key="k")) is True


def test_dropped_connection_is_retryable():
    import httpx2

    provider, _ = provider_answering(
        httpx2.RemoteProtocolError("Server disconnected without sending a response.")
    )
    with pytest.raises(AIProviderError) as exc:
        provider.generate(REQUEST)
    assert (exc.value.code, exc.value.retryable) == ("ai_unavailable", True)


def test_sdk_does_not_retry_on_its_own():
    provider = GeminiProvider(api_key="test-key-not-real", model="gemini-test")
    assert provider._client._api_client._http_options.retry_options.attempts == 1


def _quota_error(delay: str) -> errors.APIError:
    body = {
        "error": {
            "code": 429,
            "status": "RESOURCE_EXHAUSTED",
            "details": [{"@type": "type.googleapis.com/google.rpc.RetryInfo", "retryDelay": delay}],
        }
    }
    return errors.APIError(429, body)


def test_daily_quota_fails_at_once_but_a_burst_is_retried():
    provider, _ = provider_answering(_quota_error("66781s"))
    with pytest.raises(AIProviderError) as exc:
        provider.generate(REQUEST)
    assert (exc.value.code, exc.value.retryable) == ("ai_provider_quota", False)
    provider, _ = provider_answering(_quota_error("12s"))
    with pytest.raises(AIProviderError) as exc:
        provider.generate(REQUEST)
    assert (exc.value.code, exc.value.retryable) == ("ai_rate_limited", True)
