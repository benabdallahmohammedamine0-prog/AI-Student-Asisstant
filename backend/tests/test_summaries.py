"""AI summaries through the API and the worker: cache, consent, quota, access, edits
(spec §4.5, §6, §8.7, §11.3). The mock provider stands in for Gemini."""

import json
import uuid

import pytest
from sqlalchemy import func, select

from app.ai.base import AIProvider, AIProviderError, GenerationResult
from app.ai.mock import MockAIProvider, MockEmbeddingProvider
from app.models.course import DocumentChunk, StoredFile
from app.models.enums import ExtractionStatus, Language
from app.models.learning import Summary
from app.models.operations import AIGenerationCache, AIUsageLog, ContentReport
from app.pdf.extraction import ChunkResult, ExtractionResult, PageResult
from app.services.embeddings import run_embeddings
from app.services.locks import InMemoryLocks
from app.services.summaries import run_summary
from tests.test_auth import register
from tests.test_documents import run_worker, upload

P1 = "La couche transport assure la communication de bout en bout entre deux applications."
P2 = "TCP est orienté connexion : il établit une session avec une poignée de main en trois temps."


def extractor(path, *, batch_pages, on_progress):
    pages = [
        PageResult(
            number=n,
            width=612,
            height=792,
            has_text_layer=True,
            ocr_used=False,
            blocks=[{"type": "paragraph", "text": t, "bbox": [64, 100, 500, 140]}],
            text=t,
        )
        for n, t in ((1, P1), (2, P2))
    ]
    chunks = [
        ChunkResult(i, t, i + 1, i + 1, [{"page": i + 1, "bbox": [64, 100, 500, 140]}], f"h{i}")
        for i, t in enumerate((P1, P2))
    ]
    return ExtractionResult(pages=pages, chunks=chunks, language=Language.FR, ocr_model="latin")


class Spy(AIProvider):
    """Counts real calls; answers like the mock unless told to fail."""

    name = "spy"
    model = "spy-1"

    def __init__(self, error: AIProviderError | None = None, text: str | None = None):
        self.calls = 0
        self.error = error
        self.text = text

    def generate(self, request):
        self.calls += 1
        if self.error:
            raise self.error
        out = MockAIProvider().generate(request)
        return GenerationResult(
            text=self.text or out.text,
            provider="mock",
            model="mock-1",
            input_tokens=120,
            output_tokens=80,
            latency_ms=5,
        )


BODY = {"language": "fr", "level": "normal", "length": "short"}


@pytest.fixture
def ready_doc(auth_client, session_factory, storage, db):
    assert register(auth_client).status_code == 201
    doc = upload(auth_client).json()
    stored_id = db.scalar(select(StoredFile.id))
    assert run_worker(session_factory, storage, stored_id, extractor=extractor) == "done"
    return doc["id"]


def second_student(client, email="sami@example.com"):
    client.cookies.clear()
    assert register(client, email=email).status_code == 201
    return client


def work(session_factory, settings, summary_id, provider=None, locks=None, final=True):
    return run_summary(
        session_factory,
        provider or Spy(),
        locks or InMemoryLocks(),
        uuid.UUID(str(summary_id)),
        settings=settings,
        final_attempt=final,
    )


def test_ai_status_tells_the_ui_what_it_needs(auth_client, ready_doc):
    body = auth_client.get("/api/v1/ai/status").json()
    assert body == {
        "configured": True,
        "provider": "mock",
        "model": "mock-1",
        "is_mock": True,
        "may_use_data": False,
        "daily_limit": 10,
        "used_today": 0,
    }


def test_summary_is_generated_with_checked_citations(
    auth_client, ready_doc, queued, session_factory, settings, db
):
    r = auth_client.post(f"/api/v1/documents/{ready_doc}/summaries", json=BODY)
    assert r.status_code == 201, r.text
    summary = r.json()
    assert (summary["status"], summary["is_mock"], summary["from_cache"]) == (
        "pending",
        True,
        False,
    )
    assert queued["summary"] == [uuid.UUID(summary["id"])]

    assert work(session_factory, settings, summary["id"]) == "done"
    done = auth_client.get(f"/api/v1/summaries/{summary['id']}").json()
    assert done["status"] == "done"
    sections = done["content"]["sections"]
    assert [s["key"] for s in sections] == [
        "overview",
        "definitions",
        "important_points",
        "final_revision",
    ]
    cited = [c for s in sections for b in s["blocks"] for c in b["citations"]]
    assert cited and all(c["page"] in (1, 2) and c["bbox"] == [64, 100, 500, 140] for c in cited)
    assert done["content"]["validation"]["reclassified"] == 0

    log = db.scalar(select(AIUsageLog))
    assert (log.cache_hit, log.input_tokens, log.output_tokens, log.task) == (
        False,
        120,
        80,
        "summary",
    )
    assert db.scalar(select(func.count()).select_from(AIGenerationCache)) == 1


def test_same_pdf_same_settings_is_served_from_the_shared_cache(
    auth_client, ready_doc, queued, session_factory, settings, db
):
    first = auth_client.post(f"/api/v1/documents/{ready_doc}/summaries", json=BODY).json()
    spy = Spy()
    work(session_factory, settings, first["id"], provider=spy)

    other = second_student(auth_client)
    doc = upload(other, name="copie.pdf").json()  # same bytes: reused extraction
    assert doc["status"] == "ready"
    r = other.post(f"/api/v1/documents/{doc['id']}/summaries", json=BODY)
    assert r.status_code == 200
    body = r.json()
    assert (body["status"], body["from_cache"]) == ("done", True)
    with session_factory() as check:
        original = check.get(Summary, uuid.UUID(first["id"])).content
    assert body["content"]["sections"] == original["sections"]
    assert len(queued["summary"]) == 1  # no new task
    assert spy.calls == 1
    hits = db.scalars(select(AIUsageLog.cache_hit).order_by(AIUsageLog.created_at)).all()
    assert hits == [False, True]  # verifiable in ai_usage_logs (spec §11.3)
    assert db.scalar(select(AIGenerationCache.hit_count)) == 1


def test_asking_twice_returns_the_same_summary(auth_client, ready_doc, queued):
    a = auth_client.post(f"/api/v1/documents/{ready_doc}/summaries", json=BODY).json()
    b = auth_client.post(f"/api/v1/documents/{ready_doc}/summaries", json=BODY)
    assert (b.status_code, b.json()["id"]) == (200, a["id"])
    other = auth_client.post(
        f"/api/v1/documents/{ready_doc}/summaries", json={**BODY, "language": "ar"}
    )
    assert other.status_code == 201 and other.json()["id"] != a["id"]
    assert len(queued["summary"]) == 2


def test_waiting_worker_reuses_the_output_of_the_one_holding_the_lock(
    auth_client, ready_doc, session_factory, settings
):
    first = auth_client.post(f"/api/v1/documents/{ready_doc}/summaries", json=BODY).json()
    other = second_student(auth_client)
    doc = upload(other, name="copie.pdf").json()
    second = other.post(f"/api/v1/documents/{doc['id']}/summaries", json=BODY).json()
    assert second["status"] == "pending"  # first one not generated yet

    locks = InMemoryLocks()
    key = f"ai:{first and _key(session_factory, first['id'])}"
    token = locks.acquire(key, 60)
    assert work(session_factory, settings, second["id"], locks=locks) == "wait"
    locks.release(key, token)
    spy = Spy()
    assert work(session_factory, settings, first["id"], provider=spy, locks=locks) == "done"
    assert work(session_factory, settings, second["id"], provider=spy, locks=locks) == "cached"
    assert spy.calls == 1


def _key(session_factory, summary_id):
    with session_factory() as db:
        return db.get(Summary, uuid.UUID(summary_id)).cache_key


def test_document_must_be_ready(auth_client, db):
    assert register(auth_client).status_code == 201
    doc = upload(auth_client).json()
    r = auth_client.post(f"/api/v1/documents/{doc['id']}/summaries", json=BODY)
    assert (r.status_code, r.json()["detail"]) == (409, "document_not_ready")


def test_consent_is_required_when_the_provider_may_reuse_data(auth_client, ready_doc, settings, db):
    settings.ai_provider_may_use_data = True
    assert auth_client.get("/api/v1/ai/status").json()["may_use_data"] is True
    r = auth_client.post(f"/api/v1/documents/{ready_doc}/summaries", json=BODY)
    assert (r.status_code, r.json()["detail"]) == (422, "consent_required")
    assert db.scalar(select(func.count()).select_from(Summary)) == 0

    r = auth_client.post(
        f"/api/v1/documents/{ready_doc}/summaries", json={**BODY, "accept_data_use": True}
    )
    assert r.status_code == 201
    assert db.scalar(select(Summary.data_use_accepted_at)) is not None


def test_real_provider_without_key_is_reported_not_faked(auth_client, ready_doc, settings):
    settings.ai_provider = "gemini"
    settings.gemini_api_key = None
    status = auth_client.get("/api/v1/ai/status").json()
    assert (status["configured"], status["provider"], status["is_mock"]) == (False, "gemini", False)
    r = auth_client.post(f"/api/v1/documents/{ready_doc}/summaries", json=BODY)
    assert (r.status_code, r.json()["detail"]) == (503, "ai_not_configured")


def test_daily_quota_counts_real_calls_only(auth_client, ready_doc, session_factory, settings):
    settings.ai_daily_generations_per_user = 1
    first = auth_client.post(f"/api/v1/documents/{ready_doc}/summaries", json=BODY).json()
    r = auth_client.post(
        f"/api/v1/documents/{ready_doc}/summaries", json={**BODY, "length": "complete"}
    )
    assert (r.status_code, r.json()["detail"]) == (429, "ai_quota_reached")
    work(session_factory, settings, first["id"])
    assert auth_client.get("/api/v1/ai/status").json()["used_today"] == 1

    other = second_student(auth_client)  # a cache hit is free, even for a new account
    settings.ai_daily_generations_per_user = 0
    doc = upload(other, name="copie.pdf").json()
    r = other.post(f"/api/v1/documents/{doc['id']}/summaries", json=BODY)
    assert (r.status_code, r.json()["from_cache"]) == (200, True)


def test_other_accounts_cannot_see_or_touch_a_summary(
    auth_client, ready_doc, session_factory, settings
):
    s = auth_client.post(f"/api/v1/documents/{ready_doc}/summaries", json=BODY).json()
    work(session_factory, settings, s["id"])
    other = second_student(auth_client)
    for method, path, kw in [
        ("get", f"/api/v1/summaries/{s['id']}", {}),
        ("delete", f"/api/v1/summaries/{s['id']}", {}),
        ("post", f"/api/v1/summaries/{s['id']}/retry", {}),
        ("patch", f"/api/v1/summaries/{s['id']}/blocks/b1", {"json": {"text": "x"}}),
        ("post", f"/api/v1/summaries/{s['id']}/reports", {"json": {"message": "faux"}}),
        ("post", f"/api/v1/documents/{ready_doc}/summaries", {"json": BODY}),
        ("get", f"/api/v1/documents/{ready_doc}/search?q=transport", {}),
    ]:
        r = getattr(other, method)(path, **kw)
        assert (r.status_code, r.json()["detail"]) == (404, "not_found"), path
    assert other.get("/api/v1/summaries").json() == []
    assert other.get(f"/api/v1/documents/{ready_doc}/summaries").json() == []


def test_edits_stay_in_the_users_copy(auth_client, ready_doc, session_factory, settings, db):
    s = auth_client.post(f"/api/v1/documents/{ready_doc}/summaries", json=BODY).json()
    work(session_factory, settings, s["id"])
    r = auth_client.patch(f"/api/v1/summaries/{s['id']}/blocks/b1", json={"text": "Ma version"})
    assert r.status_code == 200 and r.json()["edited"] is True
    body = auth_client.get(f"/api/v1/summaries/{s['id']}").json()
    assert body["is_edited"] is True
    assert body["content"]["sections"][0]["blocks"][0]["text"] == "Ma version"
    cached = db.scalar(select(AIGenerationCache.output))
    assert "Ma version" not in json.dumps(cached, ensure_ascii=False)
    missing = auth_client.patch(f"/api/v1/summaries/{s['id']}/blocks/b999", json={"text": "x"})
    assert missing.status_code == 404


def test_reporting_an_error_is_stored(auth_client, ready_doc, session_factory, settings, db):
    s = auth_client.post(f"/api/v1/documents/{ready_doc}/summaries", json=BODY).json()
    work(session_factory, settings, s["id"])
    r = auth_client.post(
        f"/api/v1/summaries/{s['id']}/reports",
        json={"block_id": "b1", "message": "La page citée est fausse"},
    )
    assert r.status_code == 201
    report = db.scalar(select(ContentReport))
    assert (report.block_id, report.message) == ("b1", "La page citée est fausse")


def test_rate_limit_from_provider_retries_then_fails_cleanly(
    auth_client, ready_doc, session_factory, settings, db
):
    s = auth_client.post(f"/api/v1/documents/{ready_doc}/summaries", json=BODY).json()
    busy = Spy(error=AIProviderError("ai_rate_limited", retryable=True))
    with pytest.raises(AIProviderError):
        work(session_factory, settings, s["id"], provider=busy, final=False)
    assert auth_client.get(f"/api/v1/summaries/{s['id']}").json()["status"] == "pending"
    assert (
        work(session_factory, settings, s["id"], provider=busy, final=True)
        == "failed:ai_rate_limited"
    )
    failed = auth_client.get(f"/api/v1/summaries/{s['id']}").json()
    assert (failed["status"], failed["error_code"]) == ("failed", "ai_rate_limited")
    assert db.scalar(select(func.count()).select_from(AIUsageLog)) == 0  # no tokens used

    r = auth_client.post(f"/api/v1/summaries/{s['id']}/retry")
    assert r.status_code == 200 and r.json()["status"] == "pending"
    assert work(session_factory, settings, s["id"]) == "done"


def test_unusable_ai_output_fails_but_is_logged(
    auth_client, ready_doc, session_factory, settings, db
):
    s = auth_client.post(f"/api/v1/documents/{ready_doc}/summaries", json=BODY).json()
    assert (
        work(session_factory, settings, s["id"], provider=Spy(text="désolé"))
        == "failed:ai_invalid_output"
    )
    assert db.scalar(select(func.count()).select_from(AIUsageLog)) == 1
    assert db.scalar(select(func.count()).select_from(AIGenerationCache)) == 0


def test_deleting_the_document_deletes_its_summaries(auth_client, ready_doc, db):
    auth_client.post(f"/api/v1/documents/{ready_doc}/summaries", json=BODY)
    assert auth_client.delete(f"/api/v1/documents/{ready_doc}").status_code == 204
    assert db.scalar(select(func.count()).select_from(Summary)) == 0


# --- embeddings and search ---------------------------------------------------------


def test_search_waits_for_embeddings_then_finds_the_passage(
    auth_client, ready_doc, queued, session_factory, db
):
    assert auth_client.get(f"/api/v1/documents/{ready_doc}").json()["search_ready"] is False
    r = auth_client.get(f"/api/v1/documents/{ready_doc}/search", params={"q": "poignée de main"})
    assert (r.status_code, r.json()["detail"]) == (409, "search_not_ready")
    stored_id = db.scalar(select(StoredFile.id))
    assert queued["embed"] == [stored_id]  # files from before phase 4 are caught up

    assert run_embeddings(session_factory, MockEmbeddingProvider(1024), stored_id) == "done"
    assert run_embeddings(session_factory, MockEmbeddingProvider(1024), stored_id) == "skipped"
    assert db.scalar(select(func.count()).where(DocumentChunk.embedding.is_not(None))) == 2
    assert auth_client.get(f"/api/v1/documents/{ready_doc}").json()["search_ready"] is True

    # the mock vectors only match identical text: enough to check ranking and payload
    hits = auth_client.get(f"/api/v1/documents/{ready_doc}/search", params={"q": P2}).json()[
        "results"
    ]
    assert hits[0]["page_start"] == 2 and hits[0]["score"] == pytest.approx(1.0)
    assert hits[0]["bbox"] == {"page": 2, "bbox": [64, 100, 500, 140]}


def test_embedding_failure_is_recorded_and_can_be_retried(
    auth_client, ready_doc, session_factory, db
):
    class Broken(MockEmbeddingProvider):
        def embed(self, texts):
            raise RuntimeError("model download failed")

    stored_id = db.scalar(select(StoredFile.id))
    assert run_embeddings(session_factory, Broken(1024), stored_id) == "failed:embedding_failed"
    db.expire_all()
    stored = db.get(StoredFile, stored_id)
    assert (stored.embedding_status, stored.embedding_error) == (
        ExtractionStatus.FAILED,
        "embedding_failed",
    )
    assert run_embeddings(session_factory, MockEmbeddingProvider(1024), stored_id) == "done"
