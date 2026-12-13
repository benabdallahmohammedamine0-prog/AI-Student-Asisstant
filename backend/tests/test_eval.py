"""Evaluation set with the mock provider (spec §6.5, §11.3: must pass in CI).

Uses the extraction snapshots in tests/eval/extracted, so no model runs here.
"""

import json
from pathlib import Path

import pytest

from app.ai.mock import MockAIProvider
from tests.eval.run_eval import CASES, run_case

MOCK_CASES = [c for c in CASES if c["mock"]]


def test_eval_set_covers_the_cases_the_spec_asks_for():
    ids = {c["id"] for c in CASES}
    assert {
        "osi_fr",
        "cellule_ar",
        "transport_fr_scan",
        "physics_en",
    } <= ids  # OSI, Arabic, scan, formulas
    assert {c["language"] for c in CASES} >= {"fr", "ar", "en"}


@pytest.mark.parametrize("case", MOCK_CASES, ids=[c["id"] for c in MOCK_CASES])
def test_structural_checks_pass_with_the_mock_provider(case):
    result, note = run_case(case, MockAIProvider())
    assert result is not None, note
    failed = {k: d for k, (ok, d) in result.checks.items() if not ok}
    assert not failed
    assert result.metrics["reclassified_blocks"] == 0


def test_snapshots_match_the_courses():
    eval_dir = Path(__file__).parent / "eval"
    for case in CASES:
        snap = json.loads(
            (eval_dir / "extracted" / (Path(case["pdf"]).stem + ".json")).read_text("utf-8")
        )
        assert snap["pdf"] == case["pdf"] and snap["chunks"], case["id"]
