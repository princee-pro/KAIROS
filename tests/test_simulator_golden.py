"""Pinned simulator and baseline proof over checked-in synthetic quotes."""

import hashlib
import json
from decimal import Decimal
from pathlib import Path

from kairos.contracts import MarketQuoteV1
from kairos.data import DataQualityGate, QualityPolicyV1, iter_jsonl
from kairos.simulator import (
    BaselineConfigV1,
    BaselineKind,
    SimulationConfigV1,
    run_baseline_suite,
)

FIXTURE = Path(__file__).parent / "fixtures" / "golden" / "eurusd_simulation_quotes.jsonl"
FRONTEND_RESULTS = (
    Path(__file__).parents[1] / "frontend" / "src" / "data" / "simulation-results.json"
)
EXPECTED = {
    BaselineKind.NO_TRADE: (
        Decimal("0"),
        "d27a7f01f1c3dca2d36e150b7bb81c46f5ff6d7efa37239a0fe75992d21e01dd",
    ),
    BaselineKind.MOMENTUM: (
        Decimal("-2.5"),
        "41947de76a00dbe4089f91fa1c96e6de2efef280aa0945aa1da42f5fd6daafac",
    ),
    BaselineKind.MEAN_REVERSION: (
        Decimal("1.5"),
        "1da4eeeed98687e1815ce8706c54d52af71ba05fce2361935d768f2ff0790f43",
    ),
    BaselineKind.BREAKOUT: (
        Decimal("-2.5"),
        "244970f5aa3acb1e2ba67a203672f33b8571d79137533843e519c322dc8200fc",
    ),
}


def test_golden_baseline_suite_is_quality_gated_and_exact() -> None:
    events = tuple(iter_jsonl(FIXTURE))
    assert all(isinstance(event, MarketQuoteV1) for event in events)
    quotes = tuple(event for event in events if isinstance(event, MarketQuoteV1))
    quality = DataQualityGate(
        QualityPolicyV1(
            expected_instrument="EUR_USD",
            allowed_sources=("golden-synthetic",),
            max_quote_age_ms=10_000,
            max_spread_bps=Decimal("2"),
            max_feed_mid_deviation_bps=Decimal("3"),
            max_feed_alignment_ms=50,
        )
    ).assess(quotes, as_of=quotes[-1].available_time)
    assert quality.passed

    comparison = run_baseline_suite(
        quotes,
        SimulationConfigV1(
            max_abs_position_units=2_000,
            fixed_slippage_bps=Decimal("0.5"),
            commission_usd_per_million=Decimal("20"),
            random_seed=17,
        ),
        BaselineConfigV1(
            units=1_000,
            lookback_quotes=2,
            threshold_bps=Decimal("1"),
        ),
    )
    for result in comparison.results:
        expected_pnl, expected_hash = EXPECTED[result.strategy]
        assert result.report.net_pnl_usd == expected_pnl
        assert result.report.audit_sha256 == expected_hash
        assert result.report.gross_pnl_usd - result.report.costs.total_usd == expected_pnl


def test_frontend_fixture_is_exactly_the_pinned_engine_output() -> None:
    frontend = json.loads(FRONTEND_RESULTS.read_text(encoding="utf-8"))
    assert frontend["researchOnly"] is True
    assert frontend["fixtureSha256"] == hashlib.sha256(FIXTURE.read_bytes()).hexdigest()

    events = tuple(iter_jsonl(FIXTURE))
    quotes = tuple(event for event in events if isinstance(event, MarketQuoteV1))
    config = SimulationConfigV1(
        max_abs_position_units=2_000,
        fixed_slippage_bps=Decimal("0.5"),
        commission_usd_per_million=Decimal("20"),
        random_seed=17,
    )
    comparison = run_baseline_suite(
        quotes,
        config,
        BaselineConfigV1(units=1_000, lookback_quotes=2, threshold_bps=Decimal("1")),
    )
    assert frontend["configSha256"] == config.config_sha256
    displayed = {item["strategy"]: item for item in frontend["results"]}
    for result in comparison.results:
        item = displayed[str(result.strategy)]
        assert Decimal(str(item["grossPnlUsd"])) == result.report.gross_pnl_usd
        assert Decimal(str(item["netPnlUsd"])) == result.report.net_pnl_usd
        assert Decimal(str(item["totalCostsUsd"])) == result.report.costs.total_usd
        assert item["auditSha256"] == result.report.audit_sha256
