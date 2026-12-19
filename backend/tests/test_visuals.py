"""Diagrams and mind maps (spec §4.6, Phase 5): safety checks, repairs, cache, edits.

A fake validator stands in for Chromium; the real one runs in the slow test at the end.
"""

import json
import uuid

import pytest
from sqlalchemy import func, select

from app.ai import visuals as spec
from app.ai.base import AIProvider, GenerationResult
from app.ai.mock import MockAIProvider
from app.models.learning import VisualContent
from app.models.operations import AIGenerationCache, AIUsageLog
from app.render.browser import RenderUnavailable
from app.services.locks import InMemoryLocks
from app.services.visuals import run_visuals
from tests.test_summaries import (
    BODY,
    ready_doc,  # noqa: F401  (fixture)
    second_student,
    work,
)

GOOD = 'flowchart TD\n  A["Client"] --> B["Serveur"]'
BAD = "flowchart TD\n  A[[[ --> "


class FakeValidator:
    def __init__(self):
        self.seen: list[str] = []

    def check_ready(self) -> None:
        pass

    def validate(self, code: str) -> str | None:
        self.seen.append(code)
        return "Parse error on line 2" if "[[[" in code else None


class Scripted(AIProvider):
    """Answers visuals with a scripted diagram, repairs with scripted codes."""

    name = "mock"
    model = "mock-1"

    def __init__(self, diagram: str, repairs: list[str]):
        self.diagram, self.repairs, self.calls = diagram, list(repairs), []

    def generate(self, request):
        self.calls.append(request.task)
        if request.task == "visuals_repair":
            text = json.dumps({"mermaid": self.repairs.pop(0)})
        else:
            out = json.loads(MockAIProvider().generate(request).text)
            out["diagrams"][0]["mermaid"] = self.diagram
            text = json.dumps(out)
        return GenerationResult(
            text=text,
            provider="mock",
            model="mock-1",
            input_tokens=50,
            output_tokens=40,
            latency_ms=3,
        )


# --- pure checks ----------------------------------------------------------------------


@pytest.mark.parametrize(
    ("code", "error"),
    [
        (GOOD, None),
        ("sequenceDiagram\n  C->>S: SYN", None),
        ('%%{init: {"securityLevel": "loose"}}%%\nflowchart TD\n A-->B', "directive"),
        ("---\nconfig:\n  securityLevel: loose\n---\nflowchart TD\n A-->B", "front_matter"),
        ('flowchart TD\n  A-->B\n  click A "https://evil.example"', "click"),
        ('flowchart TD\n  A["<img src=x onerror=alert(1)>"]', "html"),
        ('flowchart TD\n  A["ligne 1<br>ligne 2"]', None),
        ('pie\n  "a": 1', "diagram_type"),
        ("", "empty"),
    ],
)
def test_mermaid_static_checks(code, error):
    assert spec.check_mermaid(code) == error


def test_mindmap_markdown_becomes_a_checked_tree():
    tree = spec.parse_mindmap(
        "# Couche transport\n## TCP\n- **Fiable**\n- Connexion\n  - SYN\n## UDP\n- Rapide"
    )
    assert tree["text"] == "Couche transport"
    assert [c["text"] for c in tree["children"]] == ["TCP", "UDP"]
    assert tree["children"][0]["children"][1] == {
        "text": "Connexion",
        "children": [{"text": "SYN", "children": []}],
    }


@pytest.mark.parametrize(
    ("markdown", "code"),
    [("", "empty"), ("# A\n# B\n## C\n- d", "several_roots"), ("# A\n## B", "too_few_nodes")],
)
def test_bad_mindmaps_are_refused(markdown, code):
    with pytest.raises(spec.MindMapError) as exc:
        spec.parse_mindmap(markdown)
    assert exc.value.code == code


def test_edited_trees_are_checked_too():
    deep = {"text": "x", "children": []}
    node = deep
    for _ in range(7):
        node["children"] = [{"text": "y", "children": []}]
        node = node["children"][0]
    with pytest.raises(spec.MindMapError, match="too_deep"):
        spec.validate_tree(deep)
    with pytest.raises(spec.MindMapError, match="malformed"):
        spec.validate_tree({"text": "a", "children": [], "html": "<b>"})


def test_visual_citations_come_from_the_summary_blocks():
    content = {
        "sections": [
            {
                "blocks": [
                    {"id": "b1", "citations": [{"page": 2}, {"page": 1}]},
                    {"id": "b2", "citations": []},
                ]
            }
        ]
    }
    assert spec.citations_for(["b1", "b2", "b99"], content) == [
        {"block_id": "b1", "page": 1},
        {"block_id": "b1", "page": 2},
        {"block_id": "b2", "page": None},
    ]


# --- API + worker ---------------------------------------------------------------------


def done_summary(client, session_factory, settings, doc):
    summary = client.post(f"/api/v1/documents/{doc}/summaries", json=BODY).json()
    assert work(session_factory, settings, summary["id"]) == "done"
    return summary["id"]


def run(session_factory, settings, sid, provider=None, validator=None):
    return run_visuals(
        session_factory,
        provider or MockAIProvider(),
        validator or FakeValidator(),
        InMemoryLocks(),
        uuid.UUID(str(sid)),
        settings=settings,
    )


def test_visuals_need_a_finished_summary(auth_client, ready_doc, queued):
    summary = auth_client.post(f"/api/v1/documents/{ready_doc}/summaries", json=BODY).json()
    r = auth_client.post(f"/api/v1/summaries/{summary['id']}/visuals", json={})
    assert (r.status_code, r.json()["detail"]) == (409, "summary_not_ready")


def test_diagram_and_mindmap_are_generated_checked_and_cited(
    auth_client, ready_doc, queued, session_factory, settings
):
    sid = done_summary(auth_client, session_factory, settings, ready_doc)
    r = auth_client.post(f"/api/v1/summaries/{sid}/visuals", json={})
    assert r.status_code == 202 and r.json()["status"] == "pending"
    assert queued["visuals"] == [uuid.UUID(sid)]
    validator = FakeValidator()
    assert run(session_factory, settings, sid, validator=validator) == "done"

    body = auth_client.get(f"/api/v1/summaries/{sid}/visuals").json()
    assert (body["status"], body["hidden"]) == ("done", 0)
    diagram, mind = body["items"]
    assert diagram["kind"] == "diagram" and diagram["source"] in validator.seen
    pages = [c["page"] for c in diagram["citations"]]
    assert 1 in pages and set(pages) <= {1, 2, None}  # None: an "AI supplement" block
    assert mind["kind"] == "mind_map" and mind["source"] is None
    assert mind["tree"]["text"].startswith("[Mock]") and mind["tree"]["children"]


def test_failing_diagram_is_repaired(auth_client, ready_doc, session_factory, settings, db):
    sid = done_summary(auth_client, session_factory, settings, ready_doc)
    auth_client.post(f"/api/v1/summaries/{sid}/visuals", json={})
    provider = Scripted(BAD, repairs=[GOOD])
    assert run(session_factory, settings, sid, provider=provider) == "done"
    assert provider.calls == ["visuals", "visuals_repair"]
    diagram = db.scalar(select(VisualContent).where(VisualContent.kind == "diagram"))
    assert (diagram.is_valid, diagram.attempts, diagram.source) == (True, 2, GOOD)
    # Repairs are logged but never counted in the student's quota.
    tasks = sorted(db.scalars(select(AIUsageLog.task)).all())
    assert tasks == ["summary", "visuals", "visuals_repair"]
    assert auth_client.get("/api/v1/ai/status").json()["used_today"] == 2


class NoChromium(FakeValidator):
    """Chromium missing from the start, or only once the AI has answered."""

    def __init__(self, at_start: bool):
        super().__init__()
        self.at_start = at_start

    def check_ready(self) -> None:
        if self.at_start:
            raise RenderUnavailable("Executable doesn't exist")

    def validate(self, code: str) -> str | None:
        raise RenderUnavailable("Executable doesn't exist")


@pytest.mark.parametrize(("at_start", "calls"), [(True, []), (False, ["visuals"])])
def test_without_chromium_no_repair_is_paid_for_and_nothing_is_cached(
    auth_client, ready_doc, session_factory, settings, db, at_start, calls
):
    sid = done_summary(auth_client, session_factory, settings, ready_doc)
    auth_client.post(f"/api/v1/summaries/{sid}/visuals", json={})
    provider = Scripted(GOOD, [])
    outcome = run(session_factory, settings, sid, provider, NoChromium(at_start))
    assert outcome == "failed:render_unavailable"
    assert provider.calls == calls
    state = auth_client.get(f"/api/v1/summaries/{sid}/visuals").json()
    assert (state["status"], state["error_code"]) == ("failed", "render_unavailable")
    assert db.scalar(select(AIGenerationCache).where(AIGenerationCache.task == "visuals")) is None


def test_diagram_still_broken_after_two_repairs_is_never_shown(
    auth_client, ready_doc, session_factory, settings
):
    sid = done_summary(auth_client, session_factory, settings, ready_doc)
    auth_client.post(f"/api/v1/summaries/{sid}/visuals", json={})
    provider = Scripted(BAD, repairs=[BAD, BAD])
    assert run(session_factory, settings, sid, provider=provider) == "done"
    assert provider.calls == ["visuals", "visuals_repair", "visuals_repair"]
    body = auth_client.get(f"/api/v1/summaries/{sid}/visuals").json()
    assert body["hidden"] == 1
    assert [i["kind"] for i in body["items"]] == ["mind_map"]


def test_same_summary_elsewhere_reuses_the_cached_visuals(
    auth_client, ready_doc, session_factory, settings, db
):
    sid = done_summary(auth_client, session_factory, settings, ready_doc)
    auth_client.post(f"/api/v1/summaries/{sid}/visuals", json={})
    assert run(session_factory, settings, sid) == "done"

    other = second_student(auth_client)
    from tests.test_documents import upload

    doc2 = upload(other).json()["id"]
    sid2 = other.post(f"/api/v1/documents/{doc2}/summaries", json=BODY).json()["id"]
    r = other.post(f"/api/v1/summaries/{sid2}/visuals", json={})
    assert r.status_code == 200 and r.json()["status"] == "done" and r.json()["items"]
    assert db.scalar(select(func.count()).select_from(AIGenerationCache)) == 2
    hits = db.scalars(select(AIUsageLog.cache_hit).where(AIUsageLog.task == "visuals")).all()
    assert sorted(hits) == [False, True]


def test_consent_is_required_for_visuals_too(auth_client, ready_doc, session_factory, settings):
    sid = done_summary(auth_client, session_factory, settings, ready_doc)
    settings.ai_provider_may_use_data = True
    r = auth_client.post(f"/api/v1/summaries/{sid}/visuals", json={})
    assert (r.status_code, r.json()["detail"]) == (422, "consent_required")
    r = auth_client.post(f"/api/v1/summaries/{sid}/visuals", json={"accept_data_use": True})
    assert r.status_code == 202


def test_mindmap_edit_is_checked_and_can_be_reset(
    auth_client, ready_doc, session_factory, settings
):
    sid = done_summary(auth_client, session_factory, settings, ready_doc)
    auth_client.post(f"/api/v1/summaries/{sid}/visuals", json={})
    run(session_factory, settings, sid)
    mind = auth_client.get(f"/api/v1/summaries/{sid}/visuals").json()["items"][-1]
    tree = {"text": "Ma carte", "children": [{"text": f"n{i}", "children": []} for i in range(4)]}
    r = auth_client.put(f"/api/v1/visuals/{mind['id']}/tree", json={"tree": tree})
    assert r.status_code == 200 and r.json()["edited"] and r.json()["tree"] == tree
    bad = auth_client.put(f"/api/v1/visuals/{mind['id']}/tree", json={"tree": {"text": ""}})
    assert (bad.status_code, bad.json()["detail"]) == (422, "bad_label")
    reset = auth_client.delete(f"/api/v1/visuals/{mind['id']}/tree").json()
    assert not reset["edited"] and reset["tree"] == mind["tree"]
    listed = auth_client.get("/api/v1/visuals").json()
    assert {i["kind"] for i in listed} == {"diagram", "mind_map"}


def test_other_accounts_cannot_see_or_edit_visuals(
    auth_client, ready_doc, session_factory, settings
):
    sid = done_summary(auth_client, session_factory, settings, ready_doc)
    auth_client.post(f"/api/v1/summaries/{sid}/visuals", json={})
    run(session_factory, settings, sid)
    mind = auth_client.get(f"/api/v1/summaries/{sid}/visuals").json()["items"][-1]
    other = second_student(auth_client, email="nour@example.com")
    assert other.get(f"/api/v1/summaries/{sid}/visuals").status_code == 404
    tree = {"text": "x", "children": [{"text": f"n{i}", "children": []} for i in range(4)]}
    assert other.put(f"/api/v1/visuals/{mind['id']}/tree", json={"tree": tree}).status_code == 404
    assert other.get("/api/v1/visuals").json() == []


def test_vendored_mermaid_is_the_version_the_web_displays():
    from pathlib import Path

    from app.render.mermaid import MERMAID_VERSION

    web = json.loads(
        (Path(__file__).parents[2] / "apps/web/package.json").read_text(encoding="utf-8")
    )
    assert web["dependencies"]["mermaid"].lstrip("^~") == MERMAID_VERSION


@pytest.mark.slow
def test_real_chromium_compiles_good_and_rejects_bad_diagrams():
    from app.render.mermaid import PlaywrightMermaidValidator

    validator = PlaywrightMermaidValidator()
    try:
        assert validator.validate(GOOD) is None
        assert validator.validate('flowchart TD\n  A["الخلية"] --> B["النواة"]') is None
        assert "Parse error" in validator.validate(BAD)
    finally:
        validator.close()
