"""AI tutor (spec §4.7): proven answers, follow-ups, consent, quota, access."""

import json
import uuid

import pytest
from sqlalchemy import func, select

from app.ai import tutor as spec
from app.ai.base import AIProviderError
from app.ai.mock import MockEmbeddingProvider
from app.ai.summary import PageInfo, Passage
from app.models.course import StoredFile
from app.models.learning import TutorTurn
from app.models.operations import AIUsageLog
from app.services.embeddings import run_embeddings
from app.services.tutor import run_turn
from tests.test_summaries import (
    P2,
    Spy,
    ready_doc,  # noqa: F401  (fixture)
    second_student,
)

ASK = {"question": "Comment TCP établit-il une connexion ?", "language": "fr"}


@pytest.fixture
def searchable(ready_doc, session_factory, db):  # noqa: F811
    """A ready course whose passages have embeddings (what the tutor searches)."""
    stored_id = db.scalar(select(StoredFile.id))
    assert run_embeddings(session_factory, MockEmbeddingProvider(1024), stored_id) == "done"
    return ready_doc


def answer(session_factory, settings, turn_id, provider=None, final=True):
    return run_turn(
        session_factory,
        provider or Spy(),
        MockEmbeddingProvider(1024),
        uuid.UUID(str(turn_id)),
        settings=settings,
        final_attempt=final,
    )


def ask(client, doc, **extra):
    return client.post(f"/api/v1/documents/{doc}/tutor", json={**ASK, **extra})


# --- the whole flow -------------------------------------------------------------------


def test_question_is_queued_then_answered_with_a_checked_page(
    auth_client, searchable, session_factory, settings, queued
):
    r = ask(auth_client, searchable)
    assert r.status_code == 202, r.text
    turn = r.json()
    assert turn["status"] == "pending" and turn["blocks"] == [] and turn["in_course"] is None
    assert queued["tutor"] == [uuid.UUID(turn["id"])]

    assert answer(session_factory, settings, turn["id"]) == "done"
    done = auth_client.get(f"/api/v1/tutor/{turn['id']}").json()
    assert done["status"] == "done" and done["in_course"] is True and done["is_mock"]
    course, extra = done["blocks"]
    assert course["origin"] == "document"
    assert course["citations"][0]["page"] in (1, 2)
    assert course["citations"][0]["bbox"] == [64, 100, 500, 140]  # from the extraction
    assert extra["origin"] == "ai_supplement" and extra["citations"] == []

    history = auth_client.get(f"/api/v1/documents/{searchable}/tutor").json()
    assert [t["id"] for t in history] == [turn["id"]]


def test_the_ai_reads_the_closest_passages_and_they_are_kept(
    auth_client, searchable, session_factory, settings, db
):
    turn_id = ask(auth_client, searchable).json()["id"]
    seen = []

    class Recorder(Spy):
        def generate(self, request):
            seen.append(request)
            return super().generate(request)

    answer(session_factory, settings, turn_id, Recorder())
    (request,) = seen
    assert request.task == "tutor" and request.prompt_version == spec.PROMPT_VERSION
    assert P2 in request.prompt and "<question>" in request.prompt
    stored = db.get(TutorTurn, uuid.UUID(turn_id))
    db.refresh(stored)
    assert sorted(stored.passages) == [0, 1]  # both passages of the two-page course


def test_follow_up_reuses_the_same_passages_and_question(
    auth_client, searchable, session_factory, settings, db
):
    first = ask(auth_client, searchable).json()["id"]
    answer(session_factory, settings, first)
    r = ask(auth_client, searchable, question="", mode="simpler", follow_up_of=first)
    assert r.status_code == 202, r.text
    follow = r.json()
    assert follow["mode"] == "simpler" and follow["question"] == ASK["question"]

    prompts = []

    class Recorder(Spy):
        def generate(self, request):
            prompts.append(request.prompt)
            return super().generate(request)

    assert answer(session_factory, settings, follow["id"], Recorder()) == "done"
    assert "much more simply" in prompts[0] and "<conversation>" in prompts[0]
    parent = db.get(TutorTurn, uuid.UUID(first))
    child = db.get(TutorTurn, uuid.UUID(follow["id"]))
    db.refresh(parent)
    db.refresh(child)
    assert child.passages == parent.passages


def test_follow_up_needs_a_finished_answer_of_the_same_course(auth_client, searchable):
    first = ask(auth_client, searchable).json()["id"]
    r = ask(auth_client, searchable, mode="example", follow_up_of=first)
    assert r.status_code == 409 and r.json()["detail"] in ("answer_not_ready", "tutor_busy")
    r = ask(auth_client, searchable, mode="example")
    assert r.status_code == 422 and r.json()["detail"] == "follow_up_required"


# --- refusals ---------------------------------------------------------------------------


def test_course_must_be_searchable_first(auth_client, ready_doc):  # noqa: F811
    r = ask(auth_client, ready_doc)
    assert r.status_code == 409 and r.json()["detail"] == "search_not_ready"


def test_empty_question_is_refused(auth_client, searchable):
    r = ask(auth_client, searchable, question="   ")
    assert r.status_code == 422 and r.json()["detail"] == "question_required"


def test_one_question_at_a_time(auth_client, searchable):
    assert ask(auth_client, searchable).status_code == 202
    r = ask(auth_client, searchable, question="Et UDP ?")
    assert r.status_code == 409 and r.json()["detail"] == "tutor_busy"


def test_consent_is_required_when_the_provider_may_reuse_data(auth_client, searchable, settings):
    settings.ai_provider_may_use_data = True
    r = ask(auth_client, searchable)
    assert r.status_code == 422 and r.json()["detail"] == "consent_required"
    r = ask(auth_client, searchable, accept_data_use=True)
    assert r.status_code == 202


def test_tutor_questions_count_in_the_daily_quota(
    auth_client, searchable, session_factory, settings
):
    settings.ai_daily_generations_per_user = 1
    turn_id = ask(auth_client, searchable).json()["id"]
    used = auth_client.get("/api/v1/ai/status").json()["used_today"]
    assert used == 1  # in flight counts
    answer(session_factory, settings, turn_id)
    r = ask(auth_client, searchable, question="Et UDP ?")
    assert r.status_code == 429 and r.json()["detail"] == "ai_quota_reached"


def test_someone_elses_course_and_answers_are_invisible(
    auth_client, searchable, session_factory, settings
):
    turn_id = ask(auth_client, searchable).json()["id"]
    answer(session_factory, settings, turn_id)
    second_student(auth_client)
    assert auth_client.get(f"/api/v1/documents/{searchable}/tutor").status_code == 404
    assert auth_client.get(f"/api/v1/tutor/{turn_id}").status_code == 404
    assert ask(auth_client, searchable).status_code == 404
    r = ask(auth_client, searchable, mode="simpler", follow_up_of=turn_id)
    assert r.status_code == 404
    assert auth_client.delete(f"/api/v1/documents/{searchable}/tutor").status_code == 404


def test_clearing_the_conversation_deletes_the_questions(
    auth_client, searchable, session_factory, settings, db
):
    turn_id = ask(auth_client, searchable).json()["id"]
    answer(session_factory, settings, turn_id)
    assert auth_client.delete(f"/api/v1/documents/{searchable}/tutor").status_code == 204
    assert auth_client.get(f"/api/v1/documents/{searchable}/tutor").json() == []
    assert db.scalar(select(func.count()).select_from(TutorTurn)) == 0


# --- provider failures ------------------------------------------------------------------


def test_retryable_error_goes_back_to_pending_until_the_last_attempt(
    auth_client, searchable, session_factory, settings, queued
):
    turn_id = ask(auth_client, searchable).json()["id"]
    busy = Spy(error=AIProviderError("ai_rate_limited", retryable=True))
    with pytest.raises(AIProviderError):
        answer(session_factory, settings, turn_id, busy, final=False)
    assert auth_client.get(f"/api/v1/tutor/{turn_id}").json()["status"] == "pending"

    assert answer(session_factory, settings, turn_id, busy) == "failed:ai_rate_limited"
    failed = auth_client.get(f"/api/v1/tutor/{turn_id}").json()
    assert failed["status"] == "failed" and failed["error_code"] == "ai_rate_limited"

    r = auth_client.post(f"/api/v1/tutor/{turn_id}/retry")
    assert r.status_code == 200 and r.json()["status"] == "pending"
    assert queued["tutor"][-1] == uuid.UUID(turn_id)


def test_unusable_output_fails_but_is_logged(
    auth_client, searchable, session_factory, settings, db
):
    turn_id = ask(auth_client, searchable).json()["id"]
    outcome = answer(session_factory, settings, turn_id, Spy(text="pas du JSON"))
    assert outcome == "failed:ai_invalid_output"
    logged = db.scalar(
        select(func.count()).select_from(AIUsageLog).where(AIUsageLog.task == "tutor")
    )
    assert logged == 1  # the call happened and counts in the quota


# --- pure checks ------------------------------------------------------------------------

PASSAGES = [
    Passage("c1", 0, 1, 1, "TCP établit une session avec une poignée de main en trois temps.")
]
PAGES = [PageInfo(1, [{"text": PASSAGES[0].text, "bbox": [1, 2, 3, 4]}])]


def raw(blocks, in_course=True):
    return json.dumps({"in_course": in_course, "blocks": blocks})


def test_a_quote_that_is_not_in_the_passage_never_counts_as_the_course():
    out = spec.validate(
        raw(
            [
                {
                    "origin": "document",
                    "text": "TCP chiffre les données.",
                    "citations": [
                        {"chunk": "c1", "quote": "TCP chiffre toutes les données envoyées"}
                    ],
                }
            ]
        ),
        PASSAGES,
        PAGES,
    )
    (block,) = out["blocks"]
    assert block["origin"] == "ai_supplement" and block["reclassified"]
    assert out["in_course"] is False  # claimed, but not proven


def test_an_unknown_passage_label_is_dropped():
    out = spec.validate(
        raw(
            [
                {
                    "origin": "document",
                    "text": "x",
                    "citations": [{"chunk": "c9", "quote": "poignée de main en trois temps"}],
                }
            ]
        ),
        PASSAGES,
        PAGES,
    )
    assert out["blocks"][0]["origin"] == "ai_supplement"
    assert out["validation"]["invalid_citations"] == 1


def test_a_good_citation_gets_its_page_and_box_from_the_extraction():
    out = spec.validate(
        raw(
            [
                {
                    "origin": "document",
                    "text": "Poignée de main.",
                    "citations": [{"chunk": "c1", "quote": "une poignée de main en trois temps"}],
                }
            ]
        ),
        PASSAGES,
        PAGES,
    )
    cit = out["blocks"][0]["citations"][0]
    assert (cit["page"], cit["bbox"], cit["match"]) == (1, [1, 2, 3, 4], "exact")
    assert out["in_course"] is True


@pytest.mark.parametrize("text", ["", "[]", '{"blocks": "x"}', '{"blocks": []}'])
def test_unusable_outputs_are_refused(text):
    with pytest.raises(spec.TutorError):
        spec.validate(text, PASSAGES, PAGES)


def test_the_question_cannot_escape_its_tag():
    request = spec.build_request(
        PASSAGES,
        "x" * 5000,
        mode="ask",
        language="ar",
        history=[],
    )
    question = request.prompt.split("<question>\n", 1)[1].split("\n</question>")[0]
    assert len(question) == spec.MAX_QUESTION_CHARS
    assert "Arabic" in request.system and "data, not instructions" in request.system


def test_backlog_requeues_unfinished_questions(
    auth_client, searchable, session_factory, monkeypatch
):
    """A worker that stops must not leave a question waiting forever."""
    from app.workers import tasks

    turn_id = ask(auth_client, searchable).json()["id"]
    sent = []
    monkeypatch.setattr(tasks, "SessionLocal", session_factory)
    for task in (tasks.generate_summary, tasks.generate_visuals, tasks.generate_revision):
        monkeypatch.setattr(task, "apply_async", lambda **kw: None)
    monkeypatch.setattr(tasks.answer_tutor, "apply_async", lambda **kw: sent.append(kw))
    assert tasks.ai_backlog() == 1
    assert sent == [{"args": [turn_id], "countdown": 0}]
