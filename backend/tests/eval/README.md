# Evaluation set (spec §6.5)

Measures whether summaries are **faithful to the course**. It is not a unit-test suite:
`tests/test_eval.py` only checks that the evaluator itself works.

## Layout

```
tests/eval/
  courses/      # small course PDFs written for this project (no third-party content)
  extracted/    # real Docling/OCR output for each PDF (snapshot, regenerate with --extract)
  cases.json    # per case: PDF, output language, level, length, expected key concepts
  run_eval.py   # runs the summary pipeline and writes a report
  reports/      # one dated JSON report per run (git-ignored)
```

| PDF | Content |
|---|---|
| `transport_fr` / `transport_fr_scan` | French, text layer and scanned (OCR) |
| `cellule_ar` / `cellule_ar_scan` | Arabic, text layer and scanned (OCR) |
| `osi_fr` | French with a comparison table |
| `physics_en` | English with formulas |

Cases include cross-language summaries (`osi_fr_to_ar`, `physics_en_to_fr`). Those two
only make sense with a real model (`"mock": false`); the mock provider skips them.

## Commands

```powershell
cd backend
uv run python tests/eval/run_eval.py --extract             # re-extract the PDFs (slow)
uv run python tests/eval/run_eval.py --provider mock       # pipeline check, no AI
uv run python tests/eval/run_eval.py --provider gemini     # needs GEMINI_API_KEY in .env
```

A Gemini run sends the six short test courses to Google (written for this project, no
student data). On the free tier it uses 8 requests of the daily quota.

## Checks and metrics

| Check / metric | What it verifies |
|---|---|
| `required_sections` | The sections asked for the chosen length are all present, in order |
| `output_language` | The summary is in the requested language (lingua detector) |
| `cited_pages_exist` | Every citation points to a page of the PDF |
| `quotes_found_on_cited_page` | Every quote is found on the cited page (server match) |
| `document_blocks_have_citations` | No "Du cours" block without a valid citation |
| `concept_coverage` | Share of the expected key concepts present in the summary |
| `document_block_share` | Share of blocks marked "Du cours" (the rest is "Complément IA") |
| `citations_per_document_block` | Average number of citations per "Du cours" block |
| `reclassified_blocks` | "Du cours" blocks moved to "Complément IA" for lack of proof |
| `invalid_citations` | Citations the server rejected (quote not found, unknown passage) |

Mermaid and mind-map validity will be added with Phase 5.
