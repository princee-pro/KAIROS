"""Nested walk-forward evaluation through the existing cost-aware simulator."""

from __future__ import annotations

import hashlib
import json
from decimal import Decimal
from uuid import NAMESPACE_URL, uuid5

from kairos.contracts import MarketQuoteV1
from kairos.replay import canonical_event_key
from kairos.research.contracts import (
    CandidateSpecV1,
    DatasetKind,
    FeatureConfigV1,
    FoldResearchResultV1,
    LabelConfigV1,
    LabelDirection,
    PredictionV1,
    ResearchReportV1,
    ResearchSampleV1,
    ScenarioResultV1,
    WalkForwardConfigV1,
)
from kairos.research.dataset import build_research_samples
from kairos.research.diagnostics import calibration_report, regime_metrics
from kairos.research.model import predict_candidate, select_candidate_nested
from kairos.research.preprocess import fit_standardizer
from kairos.research.split import (
    build_walk_forward_folds,
    reserve_holdout,
    samples_for_indices,
)
from kairos.simulator import (
    BaselineConfigV1,
    BaselineKind,
    OrderRequestV1,
    OrderSide,
    SimulationConfigV1,
    SimulationEngine,
    SimulationReportV1,
    breakout_orders,
    mean_reversion_orders,
    momentum_orders,
    no_trade_orders,
)


class EvaluationError(ValueError):
    """Raised when a walk-forward evaluation would violate research boundaries."""


def predictions_to_orders(
    predictions: tuple[PredictionV1, ...], candidate: CandidateSpecV1
) -> tuple[OrderRequestV1, ...]:
    desired_position = 0
    orders: list[OrderRequestV1] = []
    for prediction in sorted(predictions, key=lambda item: (item.decision_time, item.row_index)):
        desired = {
            LabelDirection.BUY: candidate.target_units,
            LabelDirection.HOLD: 0,
            LabelDirection.SELL: -candidate.target_units,
        }[prediction.direction]
        delta = desired - desired_position
        if delta == 0:
            continue
        orders.append(
            OrderRequestV1(
                order_id=uuid5(
                    NAMESPACE_URL,
                    f"kairos:candidate:{candidate.candidate_sha256}:{prediction.row_id}:{delta}",
                ),
                strategy_id=f"RESEARCH_{candidate.candidate_id}",
                decision_time=prediction.decision_time,
                evidence_event_id=prediction.evidence_event_id,
                evidence_available_time=prediction.decision_time,
                side=OrderSide.BUY if delta > 0 else OrderSide.SELL,
                units=abs(delta),
            )
        )
        desired_position = desired
    return tuple(orders)


def _fold_quotes(
    quotes: tuple[MarketQuoteV1, ...],
    test: tuple[ResearchSampleV1, ...],
    baseline_config: BaselineConfigV1,
) -> tuple[MarketQuoteV1, ...]:
    ordered = tuple(sorted(quotes, key=canonical_event_key))
    first = min(item.feature.row_index for item in test)
    last = max(item.label.exit_index for item in test)
    start = max(0, first - baseline_config.lookback_quotes)
    end = min(len(ordered), last + 2)
    selected = ordered[start:end]
    if len(selected) < baseline_config.lookback_quotes + 2:
        raise EvaluationError("fold does not contain enough quotes for execution and baselines")
    return selected


def _baseline_reports(
    quotes: tuple[MarketQuoteV1, ...],
    test: tuple[ResearchSampleV1, ...],
    simulation_config: SimulationConfigV1,
    baseline_config: BaselineConfigV1,
) -> tuple[tuple[BaselineKind, SimulationReportV1], ...]:
    evidence_ids = {item.feature.evidence_event_id for item in test}
    builders = (
        (BaselineKind.NO_TRADE, no_trade_orders),
        (BaselineKind.MOMENTUM, momentum_orders),
        (BaselineKind.MEAN_REVERSION, mean_reversion_orders),
        (BaselineKind.BREAKOUT, breakout_orders),
    )
    result: list[tuple[BaselineKind, SimulationReportV1]] = []
    for kind, builder in builders:
        generated = builder(quotes, baseline_config)
        orders = tuple(item for item in generated if item.evidence_event_id in evidence_ids)
        result.append((kind, SimulationEngine(quotes, orders, simulation_config).run()))
    return tuple(result)


def evaluate_scenario(
    *,
    scenario_name: str,
    quotes: tuple[MarketQuoteV1, ...],
    test: tuple[ResearchSampleV1, ...],
    predictions: tuple[PredictionV1, ...],
    candidate: CandidateSpecV1,
    simulation_config: SimulationConfigV1,
    baseline_config: BaselineConfigV1,
) -> ScenarioResultV1:
    selected_quotes = _fold_quotes(quotes, test, baseline_config)
    orders = predictions_to_orders(predictions, candidate)
    candidate_report = SimulationEngine(selected_quotes, orders, simulation_config).run()
    return ScenarioResultV1(
        scenario_name=scenario_name,
        candidate_report=candidate_report,
        baseline_reports=_baseline_reports(
            selected_quotes, test, simulation_config, baseline_config
        ),
    )


def run_walk_forward_research(
    *,
    quotes: tuple[MarketQuoteV1, ...],
    dataset_kind: DatasetKind,
    feature_config: FeatureConfigV1,
    label_config: LabelConfigV1,
    walk_forward_config: WalkForwardConfigV1,
    candidates: tuple[CandidateSpecV1, ...],
    base_simulation_config: SimulationConfigV1,
    adverse_simulation_config: SimulationConfigV1,
    baseline_config: BaselineConfigV1,
) -> ResearchReportV1:
    if base_simulation_config.config_sha256 == adverse_simulation_config.config_sha256:
        raise EvaluationError("base and adverse simulation scenarios must differ")
    samples = build_research_samples(quotes, feature_config, label_config)
    development, holdout = reserve_holdout(samples, walk_forward_config)
    folds = build_walk_forward_folds(development, walk_forward_config)
    fold_results: list[FoldResearchResultV1] = []
    for fold in folds:
        train = samples_for_indices(development, fold.train_indices)
        test = samples_for_indices(development, fold.test_indices)
        if max(item.label.label_available_time for item in train) > fold.train_cutoff:
            raise EvaluationError("outer training contains a label unavailable at its cutoff")
        selected, inner_score = select_candidate_nested(train, candidates, walk_forward_config)
        state = fit_standardizer(tuple(item.feature for item in train))
        if state.fitted_through >= fold.test_started_at:
            raise EvaluationError("outer preprocessing reached the test period")
        predictions = predict_candidate(selected, tuple(item.feature for item in test), state)
        fold_results.append(
            FoldResearchResultV1(
                fold=fold,
                selected_candidate_id=selected.candidate_id,
                inner_brier_score=inner_score,
                predictions=predictions,
                calibration=calibration_report(
                    predictions, test, walk_forward_config.calibration_bins
                ),
                regimes=regime_metrics(predictions, test),
                scenarios=(
                    evaluate_scenario(
                        scenario_name="BASE_COSTS",
                        quotes=quotes,
                        test=test,
                        predictions=predictions,
                        candidate=selected,
                        simulation_config=base_simulation_config,
                        baseline_config=baseline_config,
                    ),
                    evaluate_scenario(
                        scenario_name="ADVERSE_COSTS",
                        quotes=quotes,
                        test=test,
                        predictions=predictions,
                        candidate=selected,
                        simulation_config=adverse_simulation_config,
                        baseline_config=baseline_config,
                    ),
                ),
            )
        )
    blockers = ["FINAL_HOLDOUT_NOT_OPENED", "PROMOTION_POLICY_NOT_REVIEWED"]
    if dataset_kind is DatasetKind.SYNTHETIC:
        blockers.insert(0, "SYNTHETIC_DATA_CANNOT_ESTABLISH_MARKET_EDGE")
    document = {
        "dataset_kind": dataset_kind,
        "development_sample_count": len(development),
        "holdout_sample_count": len(holdout),
        "folds": [
            item.model_dump(mode="json", exclude_computed_fields=True) for item in fold_results
        ],
        "promotion_eligible": False,
        "promotion_blockers": blockers,
    }
    encoded = json.dumps(document, sort_keys=True, separators=(",", ":"), default=str)
    return ResearchReportV1(
        **document,
        report_sha256=hashlib.sha256(encoded.encode("utf-8")).hexdigest(),
    )


def adverse_cost_config(base: SimulationConfigV1) -> SimulationConfigV1:
    """Create a declared stress case without changing risk or random seed."""
    return base.model_copy(
        update={
            "fixed_slippage_bps": base.fixed_slippage_bps * Decimal(2) + Decimal("0.5"),
            "commission_usd_per_million": base.commission_usd_per_million * Decimal(2)
            + Decimal(10),
            "latency_ms": max(base.latency_ms, 250),
            "rejection_probability": max(base.rejection_probability, Decimal("0.05")),
        }
    )
