# PDF engine — Phase 3

Not implemented yet. Planned (spec §4.4, §5):

- PyMuPDF: real file-type check, page count, text-layer detection per page.
- Docling: structure, tables, formulas, reading order, element positions.
- OCR (PaddleOCR or equivalent) for pages without a usable text layer.
- Positions normalised to a top-left origin before storage (spec §16, point 8).

Heavy dependencies (Docling, OCR models) are added in Phase 3 only, after measuring
their CPU/RAM cost on the evaluation set (spec §16, point 7).
