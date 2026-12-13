"""Run the summary evaluation set (spec §6.5).

    uv run python tests/eval/run_eval.py --extract          # refresh snapshots (real Docling)
    uv run python tests/eval/run_eval.py --provider mock     # what CI runs (tests/test_eval.py)
    uv run python tests/eval/run_eval.py --provider gemini   # real calls: uses the free quota

Only the courses in tests/eval/courses (written for this project) are ever sent.
A report is written to tests/eval/reports/ (git-ignored).
"""

import argparse
import json
import sys
import time
from dataclasses import asdict
from datetime import datetime
from pathlib import Path

EVAL_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(EVAL_DIR.parents[1]))  # backend/

from app.ai.base import AIProviderError  # noqa: E402
from app.ai.evaluation import EvalResult, evaluate  # noqa: E402
from app.ai.summary import PageInfo, SummaryError, build_request, passages_from_rows, validate  # noqa: E402

CASES = json.loads((EVAL_DIR / "cases.json").read_text(encoding="utf-8"))["cases"]


def snapshot_path(pdf: str) -> Path:
    return EVAL_DIR / "extracted" / (Path(pdf).stem + ".json")


def extract_all() -> None:
    from app.pdf.extraction import EXTRACTOR_VERSION, extract_pdf

    for pdf in sorted({c["pdf"] for c in CASES}):
        result = extract_pdf(EVAL_DIR / "courses" / pdf, batch_pages=8, on_progress=lambda *_: None)
        data = {
            "pdf": pdf,
            "extractor_version": EXTRACTOR_VERSION,
            "language": result.language.value if result.language else None,
            "pages": [
                {
                    "number": p.number,
                    "text": p.text,
                    "blocks": p.blocks,
                    "is_unreadable": p.is_unreadable,
                }
                for p in result.pages
            ],
            "chunks": [asdict(c) for c in result.chunks],
        }
        snapshot_path(pdf).write_text(
            json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8"
        )
        print(f"extracted {pdf}: {len(result.pages)} pages, {len(result.chunks)} passages")


def load(pdf: str):
    data = json.loads(snapshot_path(pdf).read_text(encoding="utf-8"))
    passages = passages_from_rows(
        [
            (c["index"], c["page_start"], c["page_end"], c["text"], c["bboxes"])
            for c in data["chunks"]
        ]
    )
    pages = [PageInfo(p["number"], p["blocks"], p["is_unreadable"]) for p in data["pages"]]
    page_texts = {p["number"]: p["text"] or "" for p in data["pages"]}
    return passages, pages, page_texts


def run_case(case: dict, provider) -> tuple[EvalResult | None, str]:
    passages, pages, page_texts = load(case["pdf"])
    request = build_request(
        passages,
        pages,
        language=case["language"],
        level=case["level"],
        length=case["length"],
        max_input_chars=600_000,
    )
    output = None
    for attempt in range(3):  # same policy as the Celery task: 3 tries, 30 s then 60 s
        try:
            output = provider.generate(request)
            break
        except AIProviderError as exc:
            if not exc.retryable or attempt == 2:
                return None, exc.code
            time.sleep(30 * 2**attempt)
    try:
        summary = validate(output.text, passages, pages, language=case["language"])
    except SummaryError as exc:
        return None, exc.code
    result = evaluate(
        summary.content,
        language=case["language"],
        length=case["length"],
        page_texts=page_texts,
        expected_concepts=case["expected_concepts"],
    )
    return result, f"{output.input_tokens}+{output.output_tokens} tokens, {output.latency_ms} ms"


def run(provider_name: str) -> list[tuple[dict, EvalResult | None, str]]:
    from app.ai.factory import get_ai_provider
    from app.core.config import get_settings

    settings = get_settings().model_copy(update={"ai_provider": provider_name})
    provider = get_ai_provider(settings)
    cases = [c for c in CASES if provider_name != "mock" or c["mock"]]
    rows = []
    for case in cases:
        result, note = run_case(case, provider)
        print(
            f"{case['id']}: {'ok' if result and result.passed else 'FAILED'} ({note})", flush=True
        )
        rows.append((case, result, note))
    return rows


def report(provider_name: str, rows) -> str:
    lines = [f"# Evaluation — {provider_name} — {datetime.now():%Y-%m-%d %H:%M}", ""]
    for case, result, note in rows:
        status = "FAILED" if result is None or not result.passed else "ok"
        lines.append(
            f"## {case['id']} ({case['language']}, {case['level']}, {case['length']}) — {status}"
        )
        lines.append(f"_{note}_")
        if result is not None:
            for name, (ok, detail) in result.checks.items():
                lines.append(f"- {'✔' if ok else '✘'} {name} {detail}".rstrip())
            lines.append("- metrics: " + ", ".join(f"{k}={v}" for k, v in result.metrics.items()))
        lines.append("")
    return "\n".join(lines)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--provider", default="mock", choices=["mock", "gemini"])
    parser.add_argument("--extract", action="store_true")
    args = parser.parse_args()
    if args.extract:
        extract_all()
        return 0
    rows = run(args.provider)
    text = report(args.provider, rows)
    out = EVAL_DIR / "reports" / f"{datetime.now():%Y%m%d-%H%M}-{args.provider}.md"
    out.parent.mkdir(exist_ok=True)
    out.write_text(text, encoding="utf-8")
    print(text)
    return 0 if all(r is not None and r.passed for _, r, _ in rows) else 1


if __name__ == "__main__":
    raise SystemExit(main())
