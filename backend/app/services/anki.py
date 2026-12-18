"""Flashcards as an Anki text file (Fichier > Importer in Anki 2.1.55+).

Plain text with Anki's file headers, so Anki picks the note type, the deck and the tag
column by itself; no new dependency and no binary .apkg to build. Fields are quoted
CSV-style, so tabs or quotes in a card cannot break the columns.
"""

from __future__ import annotations

import re
import unicodedata

from app.models.learning import Flashcard, Summary

TAG = "AI-Study-Assistant"


def _field(text: str) -> str:
    """One quoted field on one line (html:false keeps Anki from reading markup)."""
    flat = re.sub(r"\s+", " ", text).strip()
    return '"' + flat.replace('"', '""') + '"'


def _pages(card: Flashcard) -> list[int]:
    return sorted({c["page"] for c in card.citations or [] if isinstance(c.get("page"), int)})


def deck_name(summary: Summary) -> str:
    title = (summary.content or {}).get("title") or "Flashcards"
    # "::" makes a sub-deck in Anki; keep the course title as one deck name.
    return "AI Study Assistant::" + re.sub(r"\s+", " ", title.replace("::", ":")).strip()


def anki_text(summary: Summary, cards: list[Flashcard]) -> str:
    lines = [
        "#separator:tab",
        "#html:false",
        "#notetype:Basic",
        f"#deck:{deck_name(summary)}",
        "#tags column:3",
    ]
    for card in cards:
        back = card.back
        pages = _pages(card)
        if pages:
            # The page stays with the answer, as in the app ("p. 2" in every language).
            back = f"{back} (p. {', '.join(map(str, pages))})"
        lines.append("\t".join([_field(card.front), _field(back), TAG]))
    return "\n".join(lines) + "\n"


def file_name(summary: Summary) -> str:
    """ASCII name for the download header."""
    title = (summary.content or {}).get("title") or "flashcards"
    ascii_title = unicodedata.normalize("NFKD", title).encode("ascii", "ignore").decode()
    slug = re.sub(r"[^A-Za-z0-9]+", "-", ascii_title).strip("-").lower()[:80]
    return f"{slug or 'flashcards'}-anki.txt"
