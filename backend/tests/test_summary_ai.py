"""Summary prompt and server-side validation rules (spec §6.4). Pure: no database."""

import json

import pytest

from app.ai.mock import MockAIProvider
from app.ai.summary import (
    PageInfo,
    SummaryError,
    build_request,
    match_quote,
    normalize,
    passages_from_rows,
    validate,
)

PASSAGES = passages_from_rows(
    [
        (
            0,
            1,
            1,
            "Chapitre 3 — La couche transport\nLa couche transport assure la communication "
            "de bout en bout entre deux applications.",
            [{"page": 1, "bbox": [64, 60, 500, 90]}],
        ),
        (
            1,
            2,
            2,
            "TCP est orienté connexion : il établit une session avec une poignée de main "
            "en trois temps.",
            [{"page": 2, "bbox": [64, 100, 500, 140]}],
        ),
    ]
)
PAGES = [
    PageInfo(
        1,
        [
            {
                "type": "heading",
                "text": "Chapitre 3 — La couche transport",
                "bbox": [64, 60, 400, 80],
            },
            {
                "type": "paragraph",
                "text": "La couche transport assure la communication de bout en bout "
                "entre deux applications.",
                "bbox": [64, 82, 500, 110],
            },
        ],
    ),
    PageInfo(
        2,
        [
            {
                "type": "paragraph",
                "text": "TCP est orienté connexion : il établit une session avec une poignée "
                "de main en trois temps.",
                "bbox": [64, 100, 500, 140],
            }
        ],
    ),
    PageInfo(3, [], is_unreadable=True),
]


def output(*blocks, key="overview", gaps=()):
    return json.dumps(
        {
            "title": "Couche transport",
            "sections": [{"key": key, "title": "Vue d'ensemble", "blocks": list(blocks)}],
            "gaps": list(gaps),
        }
    )


def block(origin="document", citations=(), text="La couche transport relie deux applications."):
    return {"type": "paragraph", "origin": origin, "text": text, "citations": list(citations)}


def run(raw):
    return validate(raw, PASSAGES, PAGES, language="fr")


def test_valid_citation_gets_page_and_box_from_the_extraction_not_the_ai():
    result = run(
        output(block(citations=[{"chunk": "c2", "quote": "poignée de main en trois temps"}]))
    )
    (b,) = result.content["sections"][0]["blocks"]
    assert b["origin"] == "document"
    (c,) = b["citations"]
    assert (c["page"], c["bbox"], c["chunk_index"], c["match"]) == (
        2,
        [64, 100, 500, 140],
        1,
        "exact",
    )


def test_the_highlight_box_is_the_paragraph_containing_the_quote():
    result = run(
        output(block(citations=[{"chunk": "c1", "quote": "communication de bout en bout"}]))
    )
    assert result.content["sections"][0]["blocks"][0]["citations"][0]["bbox"] == [64, 82, 500, 110]


@pytest.mark.parametrize(
    "citation",
    [
        {"chunk": "c99", "quote": "communication de bout en bout"},  # passage does not exist
        {"chunk": "c1", "quote": "le protocole UDP ne garantit rien"},  # not in the passage
        {"chunk": "c2", "quote": "communication de bout en bout"},  # quote from another passage
        {"chunk": "c1", "quote": "la"},  # too short to prove anything
    ],
)
def test_document_block_without_valid_citation_is_never_shown_as_from_the_course(citation):
    result = run(output(block(citations=[citation])))
    (b,) = result.content["sections"][0]["blocks"]
    assert b["origin"] == "ai_supplement"
    assert b["reclassified"] is True
    assert b["citations"] == []
    assert result.stats["reclassified"] == 1
    assert result.stats["invalid_citations"] == 1


def test_document_block_with_no_citation_at_all_is_reclassified():
    (b,) = run(output(block())).content["sections"][0]["blocks"]
    assert b["origin"] == "ai_supplement"


def test_ai_supplement_never_carries_citations():
    raw = output(
        block(
            origin="ai_supplement", citations=[{"chunk": "c1", "quote": "couche transport assure"}]
        )
    )
    (b,) = run(raw).content["sections"][0]["blocks"]
    assert (b["origin"], b["citations"]) == ("ai_supplement", [])


def test_ids_are_assigned_by_the_server_and_junk_is_dropped():
    raw = json.dumps(
        {
            "title": "T",
            "sections": [
                {"key": "not_a_section", "title": "x", "blocks": [block()]},
                {
                    "key": "key_concepts",
                    "title": "Notions",
                    "blocks": [
                        {"type": "weird", "origin": "document", "text": "", "citations": []},
                        {
                            "type": "weird",
                            "origin": "??",
                            "text": "Une notion",
                            "citations": [],
                            "id": "evil",
                        },
                        {
                            "type": "table",
                            "origin": "ai_supplement",
                            "text": "",
                            "rows": [["A", "B"], ["1", "2"]],
                            "citations": [],
                        },
                    ],
                },
            ],
            "gaps": [{"page": 3, "note": "Page 3 illisible"}, {"page": 99, "note": "?"}],
        }
    )
    content = run(raw).content
    assert [s["key"] for s in content["sections"]] == ["key_concepts"]
    blocks = content["sections"][0]["blocks"]
    assert [b["id"] for b in blocks] == ["b1", "b2"]
    assert (blocks[0]["type"], blocks[0]["origin"]) == ("paragraph", "ai_supplement")
    assert blocks[1]["rows"] == [["A", "B"], ["1", "2"]]
    assert content["gaps"] == [{"page": 3, "note": "Page 3 illisible"}, {"page": None, "note": "?"}]


@pytest.mark.parametrize(
    "raw", ["not json", "[]", '{"title": "x"}', json.dumps({"title": "x", "sections": []})]
)
def test_unusable_output_is_an_error(raw):
    with pytest.raises(SummaryError) as exc:
        run(raw)
    assert exc.value.code == "ai_invalid_output"


def test_json_inside_a_code_fence_is_accepted():
    raw = "```json\n" + output(block(origin="ai_supplement")) + "\n```"
    assert run(raw).content["title"] == "Couche transport"


def test_quotes_survive_ocr_noise_and_arabic_diacritics():
    assert (
        match_quote("orienté-connexion, il établit", "TCP est orienté connexion : il établit")
        == "exact"
    )
    assert match_quote("الخليةُ هي الوحدةُ الأساسية", "الخلية هي الوحدة الأساسية في بناء") == "exact"
    # one OCR-garbled word out of five is still accepted, marked as approximate
    assert (
        match_quote("une poignée de mian en trois", "une poignée de main en trois temps")
        == "approx"
    )
    assert normalize("Ｃouche  TRANSPORT") == "couche transport"


def test_prompt_lists_passages_sections_and_unreadable_pages():
    req = build_request(
        PASSAGES, PAGES, language="ar", level="very_simple", length="short", max_input_chars=10_000
    )
    assert "[c1 | page 1]" in req.prompt and "[c2 | page 2]" in req.prompt
    assert (
        "Required sections, in this order: overview, definitions, important_points, final_revision."
        in req.prompt
    )
    assert "Pages with no readable text: 3." in req.prompt
    assert "Arabic" in req.system and "{language}" not in req.system
    assert req.json_schema["required"] == ["title", "sections", "gaps"]


def test_prompt_refuses_empty_or_too_long_courses():
    with pytest.raises(SummaryError, match="no_text"):
        build_request([], PAGES, language="fr", level="normal", length="short", max_input_chars=10)
    with pytest.raises(SummaryError, match="too_long_for_ai"):
        build_request(
            PASSAGES, PAGES, language="fr", level="normal", length="short", max_input_chars=50
        )


def test_mock_output_passes_validation_with_real_citations():
    req = build_request(
        PASSAGES, PAGES, language="fr", level="normal", length="medium", max_input_chars=10_000
    )
    result = run(MockAIProvider().generate(req).text)
    assert result.stats["document_blocks"] >= 1
    assert result.stats["reclassified"] == 0
    keys = [s["key"] for s in result.content["sections"]]
    assert keys[0] == "overview" and keys[-1] == "final_revision"
