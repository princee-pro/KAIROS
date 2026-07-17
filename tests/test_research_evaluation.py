"""End-to-end synthetic walk-forward and diagnostic tests."""

from decimal import Decimal

import pytest

from kairos.research import (
    CandidateSpecV1,
    DatasetKind,
    EvaluationError,
    FeatureConfigV1,
    LabelConfigV1,
    LabelDirection,
    NamedValueV1,
    WalkForwardConfigV1,
    adverse_cost_config,
    build_research_samples,
    build_trial_identity,
    calibration_report,
    predictions_to_orders,
    regime_metrics,
    run_walk_forward_research,
)
from kairos.simulator import BaselineConfigV1, BaselineKind, SimulationConfigV1


def _candidates() -> tuple[CandidateSpecV1, ...]:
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


def _walk_config() -> WalkForwardConfigV1:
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


def _base() -> SimulationConfigV1:
    return SimulationConfigV1(
        max_abs_position_units=2_000,
        fixed_slippage_bps=Decimal("0.2"),
        commission_usd_per_million=Decimal(15),
        random_seed=19,
        emergency_drawdown_bps=Decimal(9_000),
        daily_loss_limit_bps=Decimal(9_000),
    )


def _run(research_quotes):
    base = _base()
    return run_walk_forward_research(
        quotes=research_quotes,
        dataset_kind=DatasetKind.SYNTHETIC,
        feature_config=FeatureConfigV1(),
        label_config=LabelConfigV1(),
        walk_forward_config=_walk_config(),
        candidates=_candidates(),
        base_simulation_config=base,
        adverse_simulation_config=adverse_cost_config(base),
        baseline_config=BaselineConfigV1(lookback_quotes=3, threshold_bps=Decimal("0.5")),
    )


def test_walk_forward_runs_every_candidate_through_costs_and_baselines(research_quotes) -> None:
    report = _run(research_quotes)
    assert report.dataset_kind is DatasetKind.SYNTHETIC
    assert report.promotion_eligible is False
    assert "SYNTHETIC_DATA_CANNOT_ESTABLISH_MARKET_EDGE" in report.promotion_blockers
    assert report.holdout_sample_count == 4
    assert len(report.folds) >= 2
    for fold in report.folds:
        assert fold.predictions
        assert fold.calibration.observation_count == len(fold.predictions)
        assert {item.regime for item in fold.regimes} == set(item.regime for item in fold.regimes)
        assert {item.scenario_name for item in fold.scenarios} == {"BASE_COSTS", "ADVERSE_COSTS"}
        for scenario in fold.scenarios:
            assert {kind for kind, _ in scenario.baseline_reports} == set(BaselineKind)
            assert scenario.candidate_report.final_position_units == 0


def test_walk_forward_is_deterministic_and_trial_identity_pins_everything(research_quotes) -> None:
    first = _run(research_quotes)
    second = _run(tuple(reversed(research_quotes)))
    assert first == second
    base = _base()
    identity = build_trial_identity(
        dataset_manifest_sha256="a" * 64,
        dataset_kind=DatasetKind.SYNTHETIC,
        feature_config=FeatureConfigV1(),
        label_config=LabelConfigV1(),
        walk_forward_config=_walk_config(),
        simulation_configs=(base, adverse_cost_config(base)),
        candidates=_candidates(),
        report=first,
        code_version="0.4.0",
        random_seed=19,
    )
    assert len(identity.trial_sha256) == 64
    changed = build_trial_identity(
        dataset_manifest_sha256="b" * 64,
        dataset_kind=DatasetKind.SYNTHETIC,
        feature_config=FeatureConfigV1(),
        label_config=LabelConfigV1(),
        walk_forward_config=_walk_config(),
        simulation_configs=(base, adverse_cost_config(base)),
        candidates=_candidates(),
        report=first,
        code_version="0.4.0",
        random_seed=19,
    )
    assert changed.trial_sha256 != identity.trial_sha256


def test_predictions_change_target_position_instead_of_accumulating(research_quotes) -> None:
    report = _run(research_quotes)
    predictions = list(report.folds[0].predictions)
    candidate = next(
        item for item in _candidates() if item.candidate_id == report.folds[0].selected_candidate_id
    )
    predictions[0] = predictions[0].model_copy(update={"direction": LabelDirection.BUY})
    predictions[1] = predictions[1].model_copy(update={"direction": LabelDirection.SELL})
    predictions[2] = predictions[2].model_copy(update={"direction": LabelDirection.HOLD})
    orders = predictions_to_orders(tuple(predictions[:3]), candidate)
    assert [item.units for item in orders] == [1_000, 2_000, 1_000]


def test_identical_cost_scenarios_are_rejected(research_quotes) -> None:
    base = _base()
    with pytest.raises(EvaluationError, match="must differ"):
        run_walk_forward_research(
            quotes=research_quotes,
            dataset_kind=DatasetKind.SYNTHETIC,
            feature_config=FeatureConfigV1(),
            label_config=LabelConfigV1(),
            walk_forward_config=_walk_config(),
            candidates=_candidates(),
            base_simulation_config=base,
            adverse_simulation_config=base,
            baseline_config=BaselineConfigV1(),
        )


def test_diagnostics_preserve_empty_bins_and_regimes(research_quotes) -> None:
    report = _run(research_quotes)
    fold = report.folds[0]
    samples = build_research_samples(research_quotes, FeatureConfigV1(), LabelConfigV1())
    test = tuple(item for item in samples if item.feature.row_index in fold.fold.test_indices)
    calibration = calibration_report(fold.predictions, test, 10)
    assert len(calibration.bins) == 10
    assert any(item.count == 0 for item in calibration.bins)
    regimes = regime_metrics(fold.predictions, test)
    assert len(regimes) == 3
