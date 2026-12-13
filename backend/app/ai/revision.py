"""Quiz and flashcards from a validated summary (spec §4.8, Phase 6). Pure functions.

One AI call returns multiple-choice questions and flashcards. Each item names the
summary blocks it relies on; an item that names none of them is dropped, so every kept
item can be traced back to the course pages. The server, not the AI, decides where the
right answer sits among the options (models tend to put it first).
"""

from __future__ import annotations

import hashlib
import json
import random
from dataclasses import dataclass

from app.ai.base import GenerationRequest
from app.ai.summary import LANGUAGE_NAMES
from app.ai.visuals import citations_for, summary_as_text

PROMPT_VERSION = "revision-v1"
TASK = "revision"
MAX_OUTPUT_TOKENS = 8192
OPTIONS = 4
MIN_ITEMS = 3  # fewer valid questions or cards than this: the generation failed

MAX_QUESTION = 300
MAX_OPTION = 160
MAX_EXPLANATION = 600
MAX_FRONT = 200
MAX_BACK = 600
MAX_TITLE = 200


def counts_for(content: dict) -> tuple[int, int]:
    """(questions, flashcards): more for a longer summary, within fixed bounds."""
    blocks = sum(len(s.get("blocks", [])) for s in content.get("sections", []))
    return min(10, max(5, blocks // 2)), min(15, max(6, blocks))


SYSTEM = """You write revision material for students from a validated course summary.

Rules:
1. Use only facts stated in the summary. Never add facts from outside it.
2. Every item lists in "source_blocks" the ids (like "b3") of the summary blocks that
   contain its answer.
3. Questions: exactly {options} options, exactly one correct; "answer" is the index
   (0 to {last}) of the correct option. Wrong options must be plausible for someone who
   did not study, but clearly wrong according to the summary. No "all of the above" or
   "none of the above". "explanation" says in one or two sentences why the answer is
   right.
4. Flashcards: "front" is a short question, term or prompt; "back" is the answer in at
   most three sentences.
5. Cover the whole summary, not only its beginning. Prefer understanding over trivia.
6. Write everything in {language}.
"""


def output_schema() -> dict:
    sources = {"type": "array", "items": {"type": "string"}}
    return {
        "type": "object",
        "properties": {
            "quiz_title": {"type": "string"},
            "questions": {
                "type": "array",
                "items": {
                    "type": "object",
                    "properties": {
                        "question": {"type": "string"},
                        "options": {"type": "array", "items": {"type": "string"}},
                        "answer": {"type": "integer"},
                        "explanation": {"type": "string"},
                        "source_blocks": sources,
                    },
                    "required": ["question", "options", "answer", "explanation", "source_blocks"],
                },
            },
            "flashcards": {
                "type": "array",
                "items": {
                    "type": "object",
                    "properties": {
                        "front": {"type": "string"},
                        "back": {"type": "string"},
                        "source_blocks": sources,
                    },
                    "required": ["front", "back", "source_blocks"],
                },
            },
        },
        "required": ["quiz_title", "questions", "flashcards"],
    }


def build_request(content: dict, *, language: str) -> GenerationRequest:
    language_name = LANGUAGE_NAMES.get(language, language)
    questions, cards = counts_for(content)
    prompt = (
        f"Write {questions} questions and {cards} flashcards in {language_name}.\n\n"
        f"<summary>\n{summary_as_text(content)}\n</summary>"
    )
    return GenerationRequest(
        task=TASK,
        prompt=prompt,
        system=SYSTEM.format(options=OPTIONS, last=OPTIONS - 1, language=language_name),
        prompt_version=PROMPT_VERSION,
        json_schema=output_schema(),
        max_output_tokens=MAX_OUTPUT_TOKENS,
        temperature=0.4,
    )


class RevisionError(ValueError):
    def __init__(self, code: str) -> None:
        super().__init__(code)
        self.code = code


@dataclass
class RevisionCounts:
    questions_dropped: int = 0
    cards_dropped: int = 0


def _text(value: object, limit: int) -> str | None:
    if not isinstance(value, str):
        return None
    text = " ".join(value.split())
    return text if 0 < len(text) <= limit else None


def _shuffled(options: list[str], answer: int, seed: str) -> tuple[list[str], int]:
    """Deterministic shuffle (same output → same order, so the shared cache stays stable)."""
    order = list(range(len(options)))
    random.Random(hashlib.sha256(seed.encode()).hexdigest()).shuffle(order)
    return [options[i] for i in order], order.index(answer)


def _question(raw: object, content: dict, index: int) -> dict | None:
    if not isinstance(raw, dict):
        return None
    question = _text(raw.get("question"), MAX_QUESTION)
    explanation = _text(raw.get("explanation"), MAX_EXPLANATION) or ""
    options = raw.get("options")
    answer = raw.get("answer")
    if question is None or not isinstance(options, list) or len(options) != OPTIONS:
        return None
    cleaned = [_text(o, MAX_OPTION) for o in options]
    if any(o is None for o in cleaned):
        return None
    if len({o.casefold() for o in cleaned}) != OPTIONS:  # duplicates make two right answers
        return None
    if not isinstance(answer, int) or isinstance(answer, bool) or not 0 <= answer < OPTIONS:
        return None
    citations = citations_for(raw.get("source_blocks") or [], content)
    if not citations:
        return None  # not traceable to the summary
    shuffled, right = _shuffled(cleaned, answer, f"{index}:{question}")
    return {
        "id": f"q{index + 1}",
        "question": question,
        "options": shuffled,
        "answer": right,
        "explanation": explanation,
        "citations": citations,
    }


def _card(raw: object, content: dict, index: int) -> dict | None:
    if not isinstance(raw, dict):
        return None
    front = _text(raw.get("front"), MAX_FRONT)
    back = _text(raw.get("back"), MAX_BACK)
    citations = citations_for(raw.get("source_blocks") or [], content)
    if front is None or back is None or not citations:
        return None
    return {"id": f"c{index + 1}", "front": front, "back": back, "citations": citations}


def parse_output(text: str, content: dict) -> tuple[dict, RevisionCounts]:
    """Checked output for the cache, plus what was dropped. Raises RevisionError."""
    try:
        data = json.loads(text)
    except (TypeError, ValueError):
        raise RevisionError("ai_invalid_output") from None
    if not isinstance(data, dict):
        raise RevisionError("ai_invalid_output")
    max_questions, max_cards = counts_for(content)
    raw_questions = data.get("questions") if isinstance(data.get("questions"), list) else []
    raw_cards = data.get("flashcards") if isinstance(data.get("flashcards"), list) else []
    questions = [q for i, r in enumerate(raw_questions) if (q := _question(r, content, i))]
    cards = [c for i, r in enumerate(raw_cards) if (c := _card(r, content, i))]
    counts = RevisionCounts(
        questions_dropped=len(raw_questions) - len(questions),
        cards_dropped=len(raw_cards) - len(cards),
    )
    questions, cards = questions[:max_questions], cards[:max_cards]
    if len(questions) < MIN_ITEMS or len(cards) < MIN_ITEMS:
        raise RevisionError("revision_invalid")
    title = _text(data.get("quiz_title"), MAX_TITLE) or _text(content.get("title"), MAX_TITLE)
    return {"quiz_title": title or "Quiz", "questions": questions, "flashcards": cards}, counts
