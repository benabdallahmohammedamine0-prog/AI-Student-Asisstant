import json
import math

from app.ai.base import GenerationRequest
from app.ai.cache import generation_cache_key
from app.ai.mock import MockAIProvider, MockEmbeddingProvider


def test_mock_ai_output_is_labelled_as_mock():
    result = MockAIProvider().generate(
        GenerationRequest(task="quiz", prompt="Fais un quiz", prompt_version="v1", json_output=True)
    )
    payload = json.loads(result.text)
    assert payload["mock"] is True
    assert result.provider == "mock"


def test_mock_summary_says_it_is_not_ai():
    prompt = "Required sections, in this order: overview.\n<passages>\n[c1 | page 1]\n" + (
        "La cellule est l'unité de base du vivant. Elle contient un noyau.\n\n</passages>"
    )
    payload = json.loads(
        MockAIProvider().generate(GenerationRequest(task="summary", prompt=prompt)).text
    )
    assert payload["title"].startswith("[Mock]")
    texts = [b["text"] for s in payload["sections"] for b in s["blocks"]]
    assert any("sans IA" in t for t in texts)


def test_mock_embeddings_are_deterministic_unit_vectors():
    provider = MockEmbeddingProvider(dimension=64)
    first, again, other = provider.embed(["الخلية", "الخلية", "la cellule"])
    assert first == again
    assert first != other
    assert len(first) == 64
    assert math.isclose(sum(v * v for v in first), 1.0, rel_tol=1e-9)


def test_cache_key_ignores_parameter_order_but_not_values():
    base = dict(file_sha256="a" * 64, task="summary", prompt_version="v1", model="m")
    k1 = generation_cache_key(parameters={"level": "simple", "language": "ar"}, **base)
    k2 = generation_cache_key(parameters={"language": "ar", "level": "simple"}, **base)
    k3 = generation_cache_key(parameters={"language": "fr", "level": "simple"}, **base)
    assert k1 == k2
    assert k1 != k3


def test_cache_key_changes_with_prompt_version():
    params = dict(file_sha256="a" * 64, task="summary", parameters={}, model="m")
    assert generation_cache_key(prompt_version="v1", **params) != generation_cache_key(
        prompt_version="v2", **params
    )
