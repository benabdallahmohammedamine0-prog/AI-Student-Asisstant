"""Quiz and flashcards (spec §4.8, Phase 6): checks, server-side scoring, cache, access."""

import json
import uuid
from datetime import UTC, datetime, timedelta

import pytest
from sqlalchemy import func, select

from app.ai import revision as spec
from app.ai.base import AIProvider, GenerationResult
from app.models.learning import Flashcard, Summary
from app.models.operations import AIGenerationCache, AIUsageLog
from app.models.user import User
from app.services.locks import InMemoryLocks
from app.services.revision import review_card, run_revision
from tests.test_summaries import (
    BODY,
    ready_doc,  # noqa: F401  (fixture)
    second_student,
)
from tests.test_visuals import done_summary

CONTENT = {
    "title": "TCP",
    "sections": [
        {
            "key": "overview",
            "title": "Vue d'ensemble",
            "blocks": [
                {
                    "id": "b1",
                    "type": "paragraph",
                    "origin": "document",
                    "text": "TCP est fiable.",
                    "citations": [{"page": 1}],
                },
                {
                    "id": "b2",
                    "type": "paragraph",
                    "origin": "document",
                    "text": "UDP est rapide.",
                    "citations": [{"page": 2}],
                },
                {
                    "id": "b3",
                    "type": "example",
                    "origin": "ai_supplement",
                    "text": "Vidéo.",
                    "citations": [],
                },
            ],
        }
    ],
}


def q(text="Quel protocole est fiable ?", options=None, answer=0, sources=("b1",)):
    return {
        "question": text,
        "options": options or ["TCP", "UDP", "IP", "ARP"],
        "answer": answer,
        "explanation": "Le cours le dit.",
        "source_blocks": list(sources),
    }


def card(front="TCP ?", back="Fiable.", sources=("b1",)):
    return {"front": front, "back": back, "source_blocks": list(sources)}


def output(questions, cards, title="Quiz TCP"):
    return json.dumps({"quiz_title": title, "questions": questions, "flashcards": cards})


# --- pure checks -----------------------------------------------------------------------


def test_good_items_are_kept_with_pages_and_the_answer_moves():
    questions = [q(text=f"Question {i} ?") for i in range(5)]
    out, counts = spec.parse_output(output(questions, [card()] * 3), CONTENT)
    assert counts.questions_dropped == 0 and len(out["questions"]) == 5
    for item in out["questions"]:
        assert item["options"][item["answer"]] == "TCP"  # still the right one
        assert item["citations"] == [{"block_id": "b1", "page": 1}]
    # The server shuffles: the right answer is not always first.
    assert {item["answer"] for item in out["questions"]} != {0}
    # Deterministic, so the shared cache gives everyone the same order.
    again, _ = spec.parse_output(output(questions, [card()] * 3), CONTENT)
    assert again == out


@pytest.mark.parametrize(
    "bad",
    [
        q(options=["TCP", "UDP", "IP"]),  # 3 options
        q(options=["TCP", "tcp", "IP", "ARP"]),  # duplicates: two right answers
        q(answer=4),
        q(answer=True),
        q(sources=()),  # not traceable
        q(sources=("b99",)),  # unknown block
        q(text=""),
        q(options=["TCP", "UDP", "IP", "x" * 500]),
        "not an object",
    ],
)
def test_bad_questions_are_dropped(bad):
    good = [q(text=f"Q{i} ?") for i in range(3)]
    out, counts = spec.parse_output(output([*good, bad], [card()] * 3), CONTENT)
    assert len(out["questions"]) == 3 and counts.questions_dropped == 1


def test_too_few_valid_items_fail_the_generation():
    with pytest.raises(spec.RevisionError) as err:
        spec.parse_output(output([q()] * 2, [card()] * 3), CONTENT)
    assert err.value.code == "revision_invalid"
    with pytest.raises(spec.RevisionError) as err:
        spec.parse_output("not json", CONTENT)
    assert err.value.code == "ai_invalid_output"


def test_counts_grow_with_the_summary_within_bounds():
    assert spec.counts_for(CONTENT) == (5, 6)
    big = {"sections": [{"blocks": [{}] * 40}]}
    assert spec.counts_for(big) == (10, 15)


def test_ai_supplement_items_are_kept_without_a_page():
    out, _ = spec.parse_output(
        output([q(sources=("b3",))] * 3, [card(sources=("b3",))] * 3), CONTENT
    )
    assert out["flashcards"][0]["citations"] == [{"block_id": "b3", "page": None}]


# --- API + worker ---------------------------------------------------------------------


def run(session_factory, settings, sid, provider=None):
    from app.ai.mock import MockAIProvider

    return run_revision(
        session_factory,
        provider or MockAIProvider(),
        InMemoryLocks(),
        uuid.UUID(str(sid)),
        settings=settings,
    )


def test_revision_needs_a_finished_summary(auth_client, ready_doc):
    summary = auth_client.post(f"/api/v1/documents/{ready_doc}/summaries", json=BODY).json()
    r = auth_client.post(f"/api/v1/summaries/{summary['id']}/revision", json={})
    assert (r.status_code, r.json()["detail"]) == (409, "summary_not_ready")


def test_quiz_and_cards_are_generated_and_scored_by_the_server(
    auth_client, ready_doc, queued, session_factory, settings
):
    sid = done_summary(auth_client, session_factory, settings, ready_doc)
    r = auth_client.post(f"/api/v1/summaries/{sid}/revision", json={})
    assert r.status_code == 202 and r.json()["status"] == "pending"
    assert r.json()["quiz"] is None  # nothing shown before it is done
    assert queued["revision"] == [uuid.UUID(sid)]
    assert run(session_factory, settings, sid) == "done"

    body = auth_client.get(f"/api/v1/summaries/{sid}/revision").json()
    quiz, cards = body["quiz"], body["flashcards"]
    assert body["status"] == "done" and len(quiz["questions"]) >= 3 and len(cards) >= 3
    assert all(c["citations"] for c in cards)
    assert quiz["title"].startswith("[Mock]")

    right = [question["answer"] for question in quiz["questions"]]
    wrong = [(a + 1) % 4 for a in right]
    r = auth_client.post(f"/api/v1/quizzes/{quiz['id']}/attempts", json={"answers": wrong})
    assert r.json()["score"] == 0
    r = auth_client.post(f"/api/v1/quizzes/{quiz['id']}/attempts", json={"answers": right})
    assert r.json() == {
        "score": len(right),
        "total": len(right),
        "results": [True] * len(right),
        "best_score": len(right),
        "attempts": 2,
    }
    r = auth_client.post(f"/api/v1/quizzes/{quiz['id']}/attempts", json={"answers": [0]})
    assert (r.status_code, r.json()["detail"]) == (422, "answers_mismatch")

    # New cards are due at once; "easy" sends one days away and out of today's list.
    assert all(c["is_due"] and c["reviews"] == 0 for c in cards)
    r = auth_client.post(f"/api/v1/flashcards/{cards[0]['id']}/reviews", json={"rating": "easy"})
    assert r.status_code == 200
    reviewed = r.json()
    assert (reviewed["is_due"], reviewed["reviews"], reviewed["known"]) == (False, 1, True)
    listed = auth_client.get("/api/v1/revision").json()
    assert len(listed) == 1
    assert (listed[0]["known_cards"], listed[0]["best_score"]) == (1, len(right))
    assert listed[0]["due_cards"] == len(cards) - 1


def test_same_summary_elsewhere_reuses_the_cache_but_not_the_scores(
    auth_client, ready_doc, session_factory, settings, db
):
    sid = done_summary(auth_client, session_factory, settings, ready_doc)
    auth_client.post(f"/api/v1/summaries/{sid}/revision", json={})
    assert run(session_factory, settings, sid) == "done"
    quiz = auth_client.get(f"/api/v1/summaries/{sid}/revision").json()["quiz"]
    auth_client.post(
        f"/api/v1/quizzes/{quiz['id']}/attempts",
        json={"answers": [x["answer"] for x in quiz["questions"]]},
    )

    other = second_student(auth_client)
    from tests.test_documents import upload

    doc2 = upload(other).json()["id"]
    sid2 = other.post(f"/api/v1/documents/{doc2}/summaries", json=BODY).json()["id"]
    r = other.post(f"/api/v1/summaries/{sid2}/revision", json={})
    assert r.status_code == 200 and r.json()["status"] == "done"
    assert r.json()["quiz"]["best_score"] is None  # scores are personal
    assert [x["options"] for x in r.json()["quiz"]["questions"]] == [
        x["options"] for x in quiz["questions"]
    ]
    assert db.scalar(select(func.count()).select_from(AIGenerationCache)) == 2
    hits = db.scalars(select(AIUsageLog.cache_hit).where(AIUsageLog.task == "revision")).all()
    assert sorted(hits) == [False, True]


class Broken(AIProvider):
    name, model = "mock", "mock-1"

    def generate(self, request):
        return GenerationResult(text=output([q()], []), provider="mock", model="mock-1")


def test_unusable_output_fails_and_can_be_retried(
    auth_client, ready_doc, queued, session_factory, settings
):
    sid = done_summary(auth_client, session_factory, settings, ready_doc)
    auth_client.post(f"/api/v1/summaries/{sid}/revision", json={})
    assert run(session_factory, settings, sid, provider=Broken()) == "failed:revision_invalid"
    body = auth_client.get(f"/api/v1/summaries/{sid}/revision").json()
    assert (body["status"], body["error_code"]) == ("failed", "revision_invalid")
    r = auth_client.post(f"/api/v1/summaries/{sid}/revision/retry")
    assert r.json()["status"] == "pending"
    assert run(session_factory, settings, sid) == "done"


def test_consent_is_required_when_the_provider_may_reuse_data(
    auth_client, ready_doc, session_factory, settings
):
    sid = done_summary(auth_client, session_factory, settings, ready_doc)
    settings.ai_provider_may_use_data = True
    r = auth_client.post(f"/api/v1/summaries/{sid}/revision", json={})
    assert (r.status_code, r.json()["detail"]) == (422, "consent_required")
    r = auth_client.post(f"/api/v1/summaries/{sid}/revision", json={"accept_data_use": True})
    assert r.status_code == 202


def test_other_students_cannot_see_or_answer(auth_client, ready_doc, session_factory, settings, db):
    sid = done_summary(auth_client, session_factory, settings, ready_doc)
    auth_client.post(f"/api/v1/summaries/{sid}/revision", json={})
    run(session_factory, settings, sid)
    quiz = auth_client.get(f"/api/v1/summaries/{sid}/revision").json()["quiz"]
    card_id = db.scalar(select(Flashcard.id))

    other = second_student(auth_client)
    assert other.get(f"/api/v1/summaries/{sid}/revision").status_code == 404
    assert other.post(f"/api/v1/summaries/{sid}/revision", json={}).status_code == 404
    r = other.post(f"/api/v1/quizzes/{quiz['id']}/attempts", json={"answers": []})
    assert r.status_code == 404
    r = other.post(f"/api/v1/flashcards/{card_id}/reviews", json={"rating": "good"})
    assert r.status_code == 404
    assert other.get("/api/v1/revision").json() == []
    due = other.get("/api/v1/revision/due").json()
    assert (due["total"], due["cards"]) == (0, [])


# --- spaced repetition (FSRS) ---------------------------------------------------------


def _cards(auth_client, session_factory, settings, ready_doc):
    sid = done_summary(auth_client, session_factory, settings, ready_doc)
    auth_client.post(f"/api/v1/summaries/{sid}/revision", json={})
    assert run(session_factory, settings, sid) == "done"
    return sid, auth_client.get(f"/api/v1/summaries/{sid}/revision").json()["flashcards"]


def test_buttons_show_the_interval_each_answer_gives(
    auth_client, ready_doc, session_factory, settings
):
    _, cards = _cards(auth_client, session_factory, settings, ready_doc)
    shown = cards[0]["next_intervals"]
    assert list(shown) == ["again", "hard", "good", "easy"]
    # A new card: minutes for the learning steps, days for "easy".
    assert shown["again"] < shown["hard"] < shown["good"] < shown["easy"]
    assert shown["again"] == 60 and shown["easy"] >= 86_400

    r = auth_client.post(f"/api/v1/flashcards/{cards[0]['id']}/reviews", json={"rating": "good"})
    card = r.json()
    # No fuzzing: the answer gives exactly the interval its button showed.
    due = datetime.fromisoformat(card["due_at"])
    assert abs((due - datetime.now(UTC)).total_seconds() - shown["good"]) < 30
    assert card["known"] is False  # still in the learning steps


def test_a_forgotten_card_comes_back_soon_and_a_known_one_later(
    auth_client, ready_doc, session_factory, settings, db
):
    _, cards = _cards(auth_client, session_factory, settings, ready_doc)
    card_id = uuid.UUID(cards[0]["id"])
    start = datetime(2027, 1, 4, 9, 0, tzinfo=UTC)
    summary = db.get(Summary, db.get(Flashcard, card_id).summary_id)
    user = db.get(User, summary.user_id)

    # Easy twice, a few days apart: the interval grows.
    # (one ORM object: keep the dates, not the card)
    due1 = review_card(db, user, card_id, "easy", start)[0].due_at
    due2 = review_card(db, user, card_id, "easy", due1)[0].due_at
    assert timedelta(days=1) <= due1 - start < due2 - due1

    # Forgotten: back within minutes, and no longer "known".
    lapse, _ = review_card(db, user, card_id, "again", due2)
    assert lapse.due_at - due2 <= timedelta(minutes=10)
    assert lapse.known is False and lapse.reviews == 3


def test_todays_session_lists_due_cards_from_every_course(
    auth_client, ready_doc, session_factory, settings
):
    sid, cards = _cards(auth_client, session_factory, settings, ready_doc)
    due = auth_client.get("/api/v1/revision/due").json()
    assert due["total"] == len(cards) == len(due["cards"])
    first = due["cards"][0]
    assert first["summary_id"] == sid and first["summary_title"] and first["document_id"]

    for card in cards[:2]:
        auth_client.post(f"/api/v1/flashcards/{card['id']}/reviews", json={"rating": "easy"})
    due = auth_client.get("/api/v1/revision/due").json()
    assert due["total"] == len(cards) - 2
    assert {c["id"] for c in due["cards"]}.isdisjoint({cards[0]["id"], cards[1]["id"]})


def test_review_rejects_unknown_answers(auth_client, ready_doc, session_factory, settings):
    _, cards = _cards(auth_client, session_factory, settings, ready_doc)
    r = auth_client.post(f"/api/v1/flashcards/{cards[0]['id']}/reviews", json={"rating": "meh"})
    assert r.status_code == 422


# --- Anki export ------------------------------------------------------------------------


def test_flashcards_export_to_anki(auth_client, ready_doc, session_factory, settings, db):
    sid, cards = _cards(auth_client, session_factory, settings, ready_doc)
    # A tab, a quote and a line break must not break the columns.
    card = db.get(Flashcard, uuid.UUID(cards[0]["id"]))
    card.front = 'TCP\tou "UDP" ?\nChoisis'
    db.commit()

    r = auth_client.get(f"/api/v1/summaries/{sid}/flashcards/anki")
    assert r.status_code == 200
    assert r.headers["content-type"].startswith("text/plain")
    disposition = r.headers["content-disposition"]
    assert disposition.startswith("attachment;") and disposition.endswith('-anki.txt"')
    lines = r.text.splitlines()
    headers = [line for line in lines if line.startswith("#")]
    assert headers[:3] == ["#separator:tab", "#html:false", "#notetype:Basic"]
    assert any(h.startswith("#deck:AI Study Assistant::") for h in headers)
    notes = [line for line in lines if not line.startswith("#")]
    assert len(notes) == len(cards)
    assert all(len(note.split("\t")) == 3 for note in notes)
    assert notes[0].split("\t")[0] == '"TCP ou ""UDP"" ? Choisis"'
    # An answer from a course block keeps its page, as in the app ("Complément IA"
    # blocks have none).
    for note, card in zip(notes, cards, strict=True):
        pages = sorted({c["page"] for c in card["citations"] if c["page"] is not None})
        if pages:
            assert note.split("\t")[1].endswith(f'(p. {", ".join(map(str, pages))})"')
        else:
            assert "(p. " not in note.split("\t")[1]


def test_anki_export_is_private_and_needs_cards(auth_client, ready_doc, session_factory, settings):
    sid = done_summary(auth_client, session_factory, settings, ready_doc)
    r = auth_client.get(f"/api/v1/summaries/{sid}/flashcards/anki")
    assert (r.status_code, r.json()["detail"]) == (404, "no_flashcards")
    auth_client.post(f"/api/v1/summaries/{sid}/revision", json={})
    run(session_factory, settings, sid)
    other = second_student(auth_client)
    assert other.get(f"/api/v1/summaries/{sid}/flashcards/anki").status_code == 404
