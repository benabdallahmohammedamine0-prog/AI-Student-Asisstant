# Evaluation set (spec §6.5)

This folder will hold the **quality evaluation** of the AI pipeline. It is not a
unit-test suite: it measures whether summaries are faithful to the course.

**Status: empty on purpose (Phase 1).** No real AI provider is connected yet, so there
is nothing meaningful to evaluate. The structure below is the contract for Phase 4.

## Planned layout

```
tests/eval/
  courses/        # 20–30 real course PDFs, with the authors' permission
                  # (fr, ar, en at minimum; text-based and scanned)
  expected/       # per course: key concepts, definitions, page of each fact
  run_eval.py     # runs the pipeline and writes a report
  reports/        # one dated report per run (git-ignored)
```

## Metrics

| Metric | What it checks |
|---|---|
| Citation validity | Every `document` block cites a page that really contains the fact |
| Coverage | Share of expected key concepts present in the summary |
| Hallucination rate | `document` blocks whose content is not found in the cited chunk |
| Origin honesty | AI-added content is marked `ai_supplement`, never `document` |
| Language fidelity | Summary is in the requested language (incl. Arabic RTL) |
| Mermaid / mind-map validity | Generated diagrams render without errors |

## Rules

- Course PDFs are used **only with explicit permission** and never to train a model.
- Each run records `prompt_version`, `provider` and `model`, so results stay comparable.
- A prompt change that lowers citation validity or raises the hallucination rate
  does not ship.
