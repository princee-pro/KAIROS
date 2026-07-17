"""Pinned frontend proof for the synthetic Foundation 0.4 demonstration."""

import json
from pathlib import Path

from kairos.research.demo import build_demo_report, summarize_report

FRONTEND_RESULTS = (
    Path(__file__).parents[1] / "frontend" / "src" / "data" / "walk-forward-results.json"
)


def test_frontend_walk_forward_fixture_is_exact_engine_output() -> None:
    expected = json.loads(json.dumps(summarize_report(build_demo_report()), default=str))
    displayed = json.loads(FRONTEND_RESULTS.read_text(encoding="utf-8"))
    assert displayed == expected
    assert displayed["promotionEligible"] is False
    assert all(item["baseNetPnlUsd"] < 0 for item in displayed["folds"])
    assert all(item["adverseNetPnlUsd"] < 0 for item in displayed["folds"])
