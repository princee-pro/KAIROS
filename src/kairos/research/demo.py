"""Pinned synthetic inputs for verifying the walk-forward framework and console."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from decimal import Decimal
from uuid import UUID

from kairos.contracts import MarketQuoteV1, SourceStatus
from kairos.research.contracts import (
    CandidateSpecV1,
    DatasetKind,
    FeatureConfigV1,
    LabelConfigV1,
    NamedValueV1,
    ResearchReportV1,
    WalkForwardConfigV1,
)
from kairos.research.evaluation import adverse_cost_config, run_walk_forward_research
from kairos.simulator import BaselineConfigV1, SimulationConfigV1


def demo_quotes() -> tuple[MarketQuoteV1, ...]:
    origin = datetime(2026, 7, 1, 9, 0, tzinfo=UTC)
    moves = (0, 1, 2, -1, 3, -2, 1, 4, -3, 0, 2, -2)
    mid = Decimal("1.10000")
    quotes: list[MarketQuoteV1] = []
    for index in range(48):
        event_time = origin + timedelta(minutes=index)
        mid += Decimal(moves[index % len(moves)]) * Decimal("0.00005")
        spread = Decimal("0.00010") if index % 9 else Decimal("0.00030")
        quotes.append(
            MarketQuoteV1(
                event_id=UUID(f"71000000-0000-0000-0000-{index + 1:012d}"),
                source="research-synthetic",
                sequence_id=str(index + 1),
                event_time=event_time,
                received_time=event_time + timedelta(milliseconds=1),
                available_time=event_time + timedelta(milliseconds=3),
                raw_record_id=f"research-{index + 1}",
                instrument="EUR_USD",
                bid=mid - spread / 2,
                ask=mid + spread / 2,
                tradeable=True,
                source_status=SourceStatus.HEALTHY,
            )
        )
    return tuple(quotes)


def demo_candidates() -> tuple[CandidateSpecV1, ...]:
    return (
        CandidateSpecV1(
            candidate_id="MOMENTUM_SCORE",
            weights=(
                NamedValueV1(name="spread_bps", value=Decimal("-0.2")),
                NamedValueV1(name="trend_bps", value=Decimal("0.9")),
            ),
            entry_probability=Decimal("0.58"),
        ),
        CandidateSpecV1(
            candidate_id="REVERSION_SCORE",
            weights=(
                NamedValueV1(name="spread_bps", value=Decimal("-0.2")),
                NamedValueV1(name="trend_bps", value=Decimal("-0.9")),
            ),
            entry_probability=Decimal("0.58"),
        ),
    )


def demo_walk_config() -> WalkForwardConfigV1:
    return WalkForwardConfigV1(
        initial_train_size=12,
        test_size=4,
        step_size=4,
        purge_size=2,
        embargo_size=1,
        holdout_size=4,
        inner_min_train_size=5,
        calibration_bins=4,
    )


def build_demo_report() -> ResearchReportV1:
    base = SimulationConfigV1(
        max_abs_position_units=2_000,
        fixed_slippage_bps=Decimal("0.2"),
        commission_usd_per_million=Decimal(15),
        random_seed=19,
        emergency_drawdown_bps=Decimal(9_000),
        daily_loss_limit_bps=Decimal(9_000),
    )
    return run_walk_forward_research(
        quotes=demo_quotes(),
        dataset_kind=DatasetKind.SYNTHETIC,
        feature_config=FeatureConfigV1(),
        label_config=LabelConfigV1(),
        walk_forward_config=demo_walk_config(),
        candidates=demo_candidates(),
        base_simulation_config=base,
        adverse_simulation_config=adverse_cost_config(base),
        baseline_config=BaselineConfigV1(lookback_quotes=3, threshold_bps=Decimal("0.5")),
    )


def summarize_report(report: ResearchReportV1) -> dict[str, object]:
    return {
        "researchOnly": True,
        "datasetKind": report.dataset_kind,
        "quoteCount": len(demo_quotes()),
        "developmentSampleCount": report.development_sample_count,
        "holdoutSampleCount": report.holdout_sample_count,
        "holdoutStatus": "SEALED",
        "foldCount": len(report.folds),
        "promotionEligible": report.promotion_eligible,
        "promotionBlockers": report.promotion_blockers,
        "reportSha256": report.report_sha256,
        "folds": [
            {
                "fold": item.fold.fold_number + 1,
                "trainCount": len(item.fold.train_indices),
                "testCount": len(item.fold.test_indices),
                "candidate": item.selected_candidate_id,
                "innerBrier": float(item.inner_brier_score),
                "baseNetPnlUsd": float(item.scenarios[0].candidate_report.net_pnl_usd),
                "adverseNetPnlUsd": float(item.scenarios[1].candidate_report.net_pnl_usd),
                "calibrationError": float(item.calibration.expected_calibration_error),
            }
            for item in report.folds
        ],
    }
