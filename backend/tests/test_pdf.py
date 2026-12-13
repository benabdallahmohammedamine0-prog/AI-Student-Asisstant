"""PDF validation and extraction helpers.

Fast unit tests run always. Tests marked `slow` load the real Docling and OCR models
(about a minute the first time): `uv run pytest -m slow`.
"""

from pathlib import Path

import pytest

from app.models.enums import Language
from app.pdf.extraction import (
    PageResult,
    build_chunks,
    clean_text,
    detect_language,
    extract_pdf,
    script_of,
    text_layer_is_usable,
)
from app.pdf.validation import PdfRejected, inspect_pdf

FIXTURES = Path(__file__).parent / "fixtures"
MB = 1024 * 1024


def test_inspect_reads_pages_and_hash():
    info = inspect_pdf((FIXTURES / "fr_text.pdf").read_bytes(), max_bytes=50 * MB, max_pages=300)
    assert info.page_count == 2
    assert len(info.sha256) == 64


def test_size_limit():
    with pytest.raises(PdfRejected) as exc:
        inspect_pdf((FIXTURES / "fr_text.pdf").read_bytes(), max_bytes=1000, max_pages=300)
    assert exc.value.code == "file_too_large"


def test_text_layer_usability():
    assert text_layer_is_usable("La couche transport assure une communication fiable.")
    assert not text_layer_is_usable("   12  ")
    assert not text_layer_is_usable("�" * 40 + "abcdefghijklmnopqrstuvwxyz")


def test_clean_text_folds_arabic_presentation_forms():
    # "ﻟﺎ" (presentation-form lam-alef) must become plain letters.
    assert clean_text("ﻻ  \n\n\n\nx") == "لا \n\nx"


def test_script_detection():
    assert script_of("الخلية هي الوحدة الأساسية") == "arabic"
    assert script_of("La couche transport") == "latin"
    assert script_of("TCP بروتوكول موثوق") == "arabic"  # bilingual: Arabic model reads both


def test_language_detection():
    assert (
        detect_language("La couche transport assure une communication de bout en bout fiable.")
        == Language.FR
    )
    assert (
        detect_language("الخلية هي الوحدة الأساسية في بناء جميع الكائنات الحية والنباتات")
        == Language.AR
    )
    assert detect_language("ok") is None


def _page(number, blocks):
    return PageResult(
        number=number, width=600, height=800, has_text_layer=True, ocr_used=False, blocks=blocks
    )


def test_chunks_follow_sections_and_keep_every_box():
    long = "Une phrase assez longue pour remplir le passage. " * 8
    pages = [
        _page(
            1,
            [
                {"type": "heading", "text": "1. Introduction", "bbox": [0, 0, 10, 10]},
                {"type": "paragraph", "text": long, "bbox": [0, 20, 10, 30]},
                {"type": "heading", "text": "2. Suite", "bbox": [0, 40, 10, 50]},
                {"type": "paragraph", "text": "Début de la suite.", "bbox": [0, 60, 10, 70]},
            ],
        ),
        _page(2, [{"type": "paragraph", "text": "Fin de la suite.", "bbox": [0, 0, 10, 10]}]),
    ]
    chunks = build_chunks(pages)
    assert len(chunks) == 2
    assert chunks[0].text.startswith("1. Introduction")
    assert chunks[1].text.startswith("2. Suite")
    assert (chunks[1].page_start, chunks[1].page_end) == (1, 2)
    assert [b["page"] for b in chunks[1].bboxes] == [1, 1, 2]


def test_chunk_starting_mid_section_repeats_its_heading():
    sentence = "Phrase de remplissage pour dépasser la taille maximale. "
    pages = [
        _page(
            1,
            [
                {"type": "heading", "text": "3. Débit", "bbox": [0, 0, 1, 1]},
                {"type": "paragraph", "text": sentence * 30, "bbox": [0, 2, 1, 3]},
                {"type": "paragraph", "text": sentence * 30, "bbox": [0, 4, 1, 5]},
            ],
        )
    ]
    chunks = build_chunks(pages)
    assert len(chunks) >= 2
    assert all(c.text.startswith("3. Débit") for c in chunks)


# --- real models ---------------------------------------------------------------------


@pytest.mark.slow
@pytest.mark.parametrize(
    ("name", "language", "ocr_model", "ocr_used", "expected"),
    [
        ("fr_text.pdf", Language.FR, "latin", False, "poignée de main en trois temps"),
        ("fr_scanned.pdf", Language.FR, "latin", True, "poignée de main en trois temps"),
        ("ar_text.pdf", Language.AR, "arabic", False, "الخلية هي الوحدة الأساسية"),
        ("ar_scanned.pdf", Language.AR, "arabic", True, "الخلية هي الوحدة الأساسية"),
    ],
)
def test_real_extraction(name, language, ocr_model, ocr_used, expected):
    result = extract_pdf(FIXTURES / name)
    assert result.language == language
    assert result.ocr_model == ocr_model
    assert all(p.ocr_used == ocr_used for p in result.pages)
    assert not any(p.is_unreadable for p in result.pages)
    text = " ".join(p.text for p in result.pages)
    assert expected in text
    first = result.pages[0].blocks[0]
    assert first["type"] in ("heading", "title")
    left, top, right, bottom = first["bbox"]
    assert 0 <= left < right <= result.pages[0].width
    assert 0 <= top < bottom <= 150  # top-left origin: the title is near the top
    if name.startswith("fr"):
        table = next(b for p in result.pages for b in p.blocks if b["type"] == "table")
        assert table["rows"][0][:2] == ["Critère", "TCP"]
