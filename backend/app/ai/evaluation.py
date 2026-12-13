"""Quality checks for generated summaries (spec §6.5).

Structural checks must always pass (they run in CI with the mock provider).
Quality metrics are reported, and compared between runs of the real provider before a
prompt or model change ships.
"""

from dataclasses import dataclass, field
from typing import Any

from app.ai.summary import SECTIONS_BY_LENGTH, match_quote, normalize
from app.pdf.extraction import detect_language


@dataclass
class EvalResult:
    checks: dict[str, tuple[bool, str]] = field(default_factory=dict)
    metrics: dict[str, float] = field(default_factory=dict)

    @property
    def passed(self) -> bool:
        return all(ok for ok, _ in self.checks.values())


def _blocks(content: dict[str, Any]):
    for section in content.get("sections", []):
        for block in section.get("blocks", []):
            yield section, block


def _written_text(content: dict[str, Any]) -> str:
    """Text written by the summary itself (quotes excluded: they stay in the source)."""
    parts = [content.get("title") or ""]
    for section, block in _blocks(content):
        parts += [section.get("title") or "", block.get("text") or "", *block.get("items", [])]
    return "\n".join(p for p in parts if p)


def evaluate(
    content: dict[str, Any],
    *,
    language: str,
    length: str,
    page_texts: dict[int, str],
    expected_concepts: list[str],
) -> EvalResult:
    result = EvalResult()

    present = {s["key"] for s in content.get("sections", [])}
    missing = [k for k in SECTIONS_BY_LENGTH[length] if k not in present]
    result.checks["required_sections"] = (not missing, ", ".join(missing))

    detected = detect_language(_written_text(content))
    result.checks["output_language"] = (
        detected is None or detected.value == language,
        f"detected {detected.value if detected else 'unknown'}",
    )

    bad_pages, bad_quotes, uncited = [], [], []
    documents = supplements = citations = 0
    for _, block in _blocks(content):
        if block["origin"] == "document":
            documents += 1
            if not block["citations"]:
                uncited.append(block["id"])
        else:
            supplements += 1
        for cit in block["citations"]:
            citations += 1
            page_text = page_texts.get(cit["page"])
            if page_text is None:
                bad_pages.append(cit["page"])
            elif match_quote(cit["quote"], page_text) is None:
                bad_quotes.append(f"p.{cit['page']}")
    result.checks["cited_pages_exist"] = (not bad_pages, str(bad_pages or ""))
    result.checks["quotes_found_on_cited_page"] = (not bad_quotes, ", ".join(bad_quotes))
    result.checks["document_blocks_have_citations"] = (not uncited, ", ".join(uncited))

    summary_text = normalize(_written_text(content))
    found = [c for c in expected_concepts if normalize(c) in summary_text]
    total = documents + supplements
    validation = content.get("validation", {})
    result.metrics = {
        "concept_coverage": round(len(found) / len(expected_concepts), 2)
        if expected_concepts
        else 1.0,
        "document_block_share": round(documents / total, 2) if total else 0.0,
        "citations_per_document_block": round(citations / documents, 2) if documents else 0.0,
        "reclassified_blocks": float(validation.get("reclassified", 0)),
        "invalid_citations": float(validation.get("invalid_citations", 0)),
    }
    return result
