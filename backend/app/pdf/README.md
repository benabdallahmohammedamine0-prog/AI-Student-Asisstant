# PDF engine (phase 3)

- `validation.py` — real file type, size, integrity, page count, SHA-256 (pypdfium2).
- `extraction.py` — text layer check, OCR model choice (Arabic / Latin), Docling
  structure in batches, positioned blocks, chunks, language detection. Pure: no
  database, no storage. `app/services/extraction.py` runs it for the Celery task.

Choices and measurements: `docs/decisions/0008-pdf-engine-pypdfium2-docling-rapidocr.md`.
PyMuPDF is not used (AGPL-3.0).

Tests: `tests/test_pdf.py` (fast) and `uv run pytest -m slow` (real models, minutes).
