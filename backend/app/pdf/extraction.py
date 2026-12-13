"""PDF extraction (spec §4.4, §5): text layer check, OCR, structure, positions, chunks.

Pipeline for one file:
1. pypdfium2 reads each page's text layer and decides whether it is usable.
2. If some pages have no usable text, page 1 of those is OCR'd with the Arabic model
   to tell Arabic script from Latin (the Arabic model also reads Latin; the Latin one
   cannot read Arabic). Bilingual French/Arabic courses therefore get the Arabic model.
3. Docling (layout model + RapidOCR) extracts blocks in reading order, in batches so
   progress can be reported. Pages with a broken text layer are OCR'd in full.
4. Blocks become chunks (by section, with their page boxes) and the language is detected.

Positions: PDF points, top-left origin, [left, top, right, bottom].
This module is pure: no database, no storage. The Celery task wires it up.
"""

from __future__ import annotations

import hashlib
import logging
import re
import unicodedata
from collections.abc import Callable, Iterable
from dataclasses import dataclass, field
from functools import lru_cache
from pathlib import Path
from typing import Any

import pypdfium2 as pdfium

from app.models.enums import Language

logger = logging.getLogger(__name__)

# Bump when the output of this module changes: stored results then get recomputed.
EXTRACTOR_VERSION = "docling-2.158/rapidocr-1"

MIN_LETTERS = 20  # fewer letters than this on a page = no usable text
MAX_BAD_RATIO = 0.2  # share of replacement / private-use / control characters
CHUNK_MIN_CHARS = 300
CHUNK_MAX_CHARS = 1800
ARABIC_RE = re.compile(r"[؀-ۿݐ-ݿࢠ-ࣿ]")
LATIN_RE = re.compile(r"[A-Za-zÀ-ɏ]")

ProgressFn = Callable[[str, int], None]


class ExtractionFailed(RuntimeError):
    """Docling could not process the file. `code` is stored and shown (translated)."""

    def __init__(self, code: str) -> None:
        super().__init__(code)
        self.code = code


@dataclass
class PageResult:
    number: int
    width: float
    height: float
    has_text_layer: bool
    ocr_used: bool
    blocks: list[dict[str, Any]] = field(default_factory=list)
    text: str = ""
    is_unreadable: bool = False


@dataclass
class ChunkResult:
    index: int
    text: str
    page_start: int
    page_end: int
    bboxes: list[dict[str, Any]]
    content_hash: str


@dataclass
class ExtractionResult:
    pages: list[PageResult]
    chunks: list[ChunkResult]
    language: Language | None
    ocr_model: str | None


# --- 1. text layer ------------------------------------------------------------------


def clean_text(text: str) -> str:
    # NFKC folds Arabic presentation forms (U+FB50–U+FEFF) and ligatures into plain
    # letters, so search and the AI see the same text as a human reader.
    text = unicodedata.normalize("NFKC", text).replace("\r", "")
    text = re.sub(r"[ \t ]+", " ", text)
    return re.sub(r"\n{3,}", "\n\n", text).strip()


def text_layer_is_usable(text: str) -> bool:
    chars = [c for c in text if not c.isspace()]
    if sum(c.isalpha() for c in chars) < MIN_LETTERS:
        return False
    bad = sum(c == "�" or "" <= c <= "" or unicodedata.category(c) == "Cc" for c in chars)
    return bad / len(chars) < MAX_BAD_RATIO


def read_text_layer(path: Path) -> list[tuple[float, float, str]]:
    """(width, height, text) for every page, from the PDF's own text layer."""
    pdf = pdfium.PdfDocument(path)
    try:
        pages = []
        for page in pdf:
            width, height = page.get_size()
            textpage = page.get_textpage()
            pages.append((width, height, textpage.get_text_range()))
            textpage.close()
            page.close()
        return pages
    finally:
        pdf.close()


def script_of(text: str) -> str:
    """'arabic' if Arabic letters are a real part of the text, else 'latin'."""
    arabic = len(ARABIC_RE.findall(text))
    latin = len(LATIN_RE.findall(text))
    if arabic + latin == 0:
        return "latin"
    return "arabic" if arabic / (arabic + latin) >= 0.1 else "latin"


# --- 2/3. Docling -------------------------------------------------------------------


@lru_cache(maxsize=2)  # each converter holds its own models (~0.5–1 GB): keep few
def _converter(ocr_model: str, full_page_ocr: bool) -> Any:
    from docling.datamodel.base_models import InputFormat
    from docling.datamodel.pipeline_options import PdfPipelineOptions, RapidOcrOptions
    from docling.document_converter import DocumentConverter, PdfFormatOption

    options = PdfPipelineOptions(
        do_ocr=True,
        do_table_structure=True,
        # Formula → LaTeX needs an extra vision model that is very slow on CPU;
        # formulas are kept as plain text for now (see ADR 0008).
        do_formula_enrichment=False,
        ocr_options=RapidOcrOptions(lang=[ocr_model], force_full_page_ocr=full_page_ocr),
    )
    return DocumentConverter(
        format_options={InputFormat.PDF: PdfFormatOption(pipeline_options=options)}
    )


_BLOCK_TYPES = {
    "title": "title",
    "section_header": "heading",
    "text": "paragraph",
    "paragraph": "paragraph",
    "list_item": "list_item",
    "table": "table",
    "picture": "figure",
    "chart": "figure",
    "formula": "formula",
    "caption": "caption",
    "footnote": "footnote",
    "code": "code",
    "handwritten_text": "paragraph",
}


def _blocks_from_docling(document: Any) -> dict[int, list[dict[str, Any]]]:
    from docling_core.types.doc import SectionHeaderItem, TableItem

    by_page: dict[int, list[dict[str, Any]]] = {}
    for item, _level in document.iterate_items():
        kind = _BLOCK_TYPES.get(str(getattr(item.label, "value", item.label)))
        provs = getattr(item, "prov", None) or []
        if kind is None or not provs:
            continue

        block: dict[str, Any] = {"type": kind}
        if isinstance(item, TableItem):
            rows = [[clean_text(cell.text) for cell in row] for row in item.data.grid]
            block["rows"] = rows
            block["text"] = "\n".join(" | ".join(row) for row in rows)
        else:
            block["text"] = clean_text(getattr(item, "text", "") or "")
        if isinstance(item, SectionHeaderItem):
            block["level"] = item.level
        if kind == "figure" and hasattr(item, "caption_text"):
            block["text"] = clean_text(item.caption_text(document) or "")
        if kind not in ("figure", "table") and not block["text"]:
            continue

        # An item can run over several pages: the text goes with the first box.
        for i, prov in enumerate(provs):
            height = document.pages[prov.page_no].size.height
            box = prov.bbox.to_top_left_origin(height)
            entry = dict(block) if i == 0 else {"type": kind, "text": "", "continuation": True}
            entry["bbox"] = [round(box.l, 1), round(box.t, 1), round(box.r, 1), round(box.b, 1)]
            by_page.setdefault(prov.page_no, []).append(entry)
    return by_page


def _runs(pages: list[int], batch: int) -> Iterable[tuple[int, int]]:
    """Contiguous (first, last) ranges of at most `batch` pages."""
    start = prev = None
    for p in pages:
        if start is None:
            start = prev = p
        elif p == prev + 1 and p - start < batch:
            prev = p
        else:
            yield start, prev
            start = prev = p
    if start is not None:
        yield start, prev


def _convert(path: Path, ocr_model: str, full_page_ocr: bool, first: int, last: int) -> Any:
    from docling.datamodel.base_models import ConversionStatus

    result = _converter(ocr_model, full_page_ocr).convert(
        path, page_range=(first, last), raises_on_error=False
    )
    if result.status not in (ConversionStatus.SUCCESS, ConversionStatus.PARTIAL_SUCCESS):
        logger.error("Docling failed on pages %s-%s: %s", first, last, result.errors)
        raise ExtractionFailed("extraction_failed")
    return result.document


def choose_ocr_model(path: Path, layer_text: str, pages_without_text: list[int]) -> str:
    if not pages_without_text:
        return script_of(layer_text)
    probe = _convert(path, "arabic", True, pages_without_text[0], pages_without_text[0])
    text = " ".join(getattr(i, "text", "") or "" for i, _ in probe.iterate_items())
    return script_of(text + " " + layer_text)


# --- 4. language and chunks ---------------------------------------------------------


@lru_cache(maxsize=1)
def _language_detector() -> Any:
    from lingua import Language as L
    from lingua import LanguageDetectorBuilder

    return LanguageDetectorBuilder.from_languages(
        L.FRENCH, L.ARABIC, L.ENGLISH, L.GERMAN, L.ITALIAN, L.SPANISH
    ).build()


_LINGUA_TO_APP = {
    "FRENCH": Language.FR,
    "ARABIC": Language.AR,
    "ENGLISH": Language.EN,
    "GERMAN": Language.DE,
    "ITALIAN": Language.IT,
    "SPANISH": Language.ES,
}


def detect_language(text: str) -> Language | None:
    """Main language of the course, or None when the text is too short to say."""
    sample = text[:20_000]
    if sum(c.isalpha() for c in sample) < 50:
        return None
    found = _language_detector().detect_language_of(sample)
    return _LINGUA_TO_APP.get(found.name) if found else None


def _split_long(text: str) -> list[str]:
    if len(text) <= CHUNK_MAX_CHARS:
        return [text]
    parts, current = [], ""
    for sentence in re.split(r"(?<=[.!?؟])\s+", text):
        if current and len(current) + len(sentence) + 1 > CHUNK_MAX_CHARS:
            parts.append(current)
            current = sentence
        else:
            current = f"{current} {sentence}".strip()
    if current:
        parts.append(current)
    return parts


def build_chunks(pages: list[PageResult]) -> list[ChunkResult]:
    """Group blocks into passages by section, keeping every source box (spec §4.4)."""
    chunks: list[ChunkResult] = []
    heading = ""  # last heading seen
    context = ""  # heading in force when the current chunk started
    texts: list[str] = []
    boxes: list[dict[str, Any]] = []

    def flush() -> None:
        if not texts:
            return
        body = "\n\n".join(texts)
        # A chunk that starts mid-section repeats its heading, so it reads on its own.
        text = f"{context}\n\n{body}" if context else body
        page_numbers = [b["page"] for b in boxes]
        chunks.append(
            ChunkResult(
                index=len(chunks),
                text=text,
                page_start=min(page_numbers),
                page_end=max(page_numbers),
                bboxes=list(boxes),
                content_hash=hashlib.sha256(text.encode()).hexdigest(),
            )
        )
        texts.clear()
        boxes.clear()

    for page in pages:
        for block in page.blocks:
            box = {"page": page.number, "bbox": block["bbox"]}
            if block.get("continuation"):
                boxes.append(box)
                continue
            text = block["text"]
            if not text:
                continue
            if block["type"] in ("heading", "title"):
                if sum(len(t) for t in texts) >= CHUNK_MIN_CHARS:
                    flush()
            is_heading = block["type"] in ("heading", "title")
            for part in _split_long(text):
                if texts and sum(len(t) for t in texts) + len(part) > CHUNK_MAX_CHARS:
                    flush()
                if not texts:
                    context = "" if is_heading else heading
                texts.append(part)
                boxes.append(box)
            if is_heading:
                heading = text
    flush()
    return chunks


# --- orchestration ------------------------------------------------------------------


def extract_pdf(
    path: Path, *, batch_pages: int = 8, on_progress: ProgressFn | None = None
) -> ExtractionResult:
    report = on_progress or (lambda stage, percent: None)

    report("reading", 2)
    layer = read_text_layer(path)
    usable = [text_layer_is_usable(text) for _, _, text in layer]
    no_text = [i + 1 for i, ok in enumerate(usable) if not ok]
    layer_text = clean_text(" ".join(t for (_, _, t), ok in zip(layer, usable, strict=True) if ok))

    report("detecting_script", 5)
    ocr_model = choose_ocr_model(path, layer_text, no_text)

    pages = [
        PageResult(
            number=i + 1,
            width=round(w, 1),
            height=round(h, 1),
            has_text_layer=usable[i],
            ocr_used=not usable[i],
        )
        for i, (w, h, _) in enumerate(layer)
    ]

    # Pages without usable text (scans, broken fonts) are OCR'd in full. Docling's
    # region-only OCR returned Arabic words in reverse order on scans (measured).
    # Elsewhere Docling only OCRs the image regions it finds inside the page.
    with_text = [p.number for p in pages if p.has_text_layer]
    total = len(pages)
    done = 0
    for full_page_ocr, numbers in ((False, with_text), (True, no_text)):
        for first, last in _runs(numbers, batch_pages):
            document = _convert(path, ocr_model, full_page_ocr, first, last)
            for number, blocks in _blocks_from_docling(document).items():
                pages[number - 1].blocks = blocks
            done += last - first + 1
            report("structuring", 5 + int(85 * done / total))

    for page, (_, _, raw) in zip(pages, layer, strict=True):
        page.text = "\n\n".join(b["text"] for b in page.blocks if b.get("text"))
        if not page.text and page.has_text_layer:
            page.text = clean_text(raw)  # Docling found no block: keep the text layer
        page.is_unreadable = sum(c.isalpha() for c in page.text) < MIN_LETTERS

    report("chunking", 92)
    chunks = build_chunks(pages)

    report("detecting_language", 96)
    language = detect_language("\n".join(p.text for p in pages))

    return ExtractionResult(pages=pages, chunks=chunks, language=language, ocr_model=ocr_model)
