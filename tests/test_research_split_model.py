"""Purging, holdout, preprocessing, and nested-selection tests."""

from decimal import Decimal

import pytest

from kairos.research import (
    CandidateError,
    CandidateSpecV1,
    FeatureConfigV1,
    LabelConfigV1,
    NamedValueV1,
    PreprocessingError,
    SplitError,
    WalkForwardConfigV1,
    build_inner_folds,
    build_research_samples,
    build_walk_forward_folds,
    fit_standardizer,
    predict_candidate,
    reserve_holdout,
    samples_for_indices,
    select_candidate_nested,
    transform_row,
)


def _config() -> WalkForwardConfigV1:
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


def _candidates() -> tuple[CandidateSpecV1, ...]:
    return (
        CandidateSpecV1(
            candidate_id="MOMENTUM_SCORE",
            weights=(NamedValueV1(name="trend_bps", value=Decimal("0.8")),),
        ),
        CandidateSpecV1(
            candidate_id="REVERSION_SCORE",
            weights=(NamedValueV1(name="trend_bps", value=Decimal("-0.8")),),
        ),
    )


def test_holdout_is_never_exposed_by_development_folds(research_quotes) -> None:
    samples = build_research_samples(research_quotes, FeatureConfigV1(), LabelConfigV1())
    development, holdout = reserve_holdout(samples, _config())
    folds = build_walk_forward_folds(development, _config())
    holdout_indices = {item.feature.row_index for item in holdout}
    assert holdout_indices
    for fold in folds:
        assert not holdout_indices.intersection(fold.train_indices)
        assert not holdout_indices.intersection(fold.test_indices)
        train = samples_for_indices(development, fold.train_indices)
        assert max(item.label.exit_index for item in train) < min(fold.test_indices)
        assert max(item.label.label_available_time for item in train) <= fold.train_cutoff
        assert fold.train_cutoff < fold.test_started_at


def test_preprocessor_is_fitted_only_on_train_and_is_immutable(research_quotes) -> None:
    samples = build_research_samples(research_quotes, FeatureConfigV1(), LabelConfigV1())
    development, _ = reserve_holdout(samples, _config())
    fold = build_walk_forward_folds(development, _config())[0]
    train = samples_for_indices(development, fold.train_indices)
    test = samples_for_indices(development, fold.test_indices)
    state = fit_standardizer(tuple(item.feature for item in train))
    before = state.model_dump_json()
    transformed = transform_row(test[0].feature, state)
    assert transformed
    assert state.model_dump_json() == before
    assert set(state.fitted_row_ids) == {item.feature.row_id for item in train}
    assert test[0].feature.row_id not in state.fitted_row_ids


def test_nested_selection_is_deterministic_and_outer_test_blind(research_quotes) -> None:
    samples = build_research_samples(research_quotes, FeatureConfigV1(), LabelConfigV1())
    development, _ = reserve_holdout(samples, _config())
    fold = build_walk_forward_folds(development, _config())[1]
    outer_train = samples_for_indices(development, fold.train_indices)
    first = select_candidate_nested(outer_train, _candidates(), _config())
    second = select_candidate_nested(tuple(reversed(outer_train)), _candidates(), _config())
    assert first == second
    assert build_inner_folds(outer_train, _config())


def test_candidate_and_preprocessing_shape_errors_fail_closed(research_quotes) -> None:
    samples = build_research_samples(research_quotes, FeatureConfigV1(), LabelConfigV1())
    state = fit_standardizer(tuple(item.feature for item in samples[:6]))
    missing = CandidateSpecV1(
        candidate_id="MISSING",
        weights=(NamedValueV1(name="future_price", value=Decimal(1)),),
    )
    with pytest.raises(CandidateError, match="missing features"):
        predict_candidate(missing, (samples[6].feature,), state)
    broken = samples[6].feature.model_copy(update={"values": samples[6].feature.values[:-1]})
    with pytest.raises(PreprocessingError, match="schema"):
        transform_row(broken, state)
    with pytest.raises(PreprocessingError, match="no rows"):
        fit_standardizer(())


def test_split_errors_are_explicit(research_quotes) -> None:
    samples = build_research_samples(research_quotes, FeatureConfigV1(), LabelConfigV1())
    with pytest.raises(SplitError, match="at least"):
        reserve_holdout(samples[:8], _config())
    with pytest.raises(SplitError, match="unknown"):
        samples_for_indices(samples, (999,))
    with pytest.raises(CandidateError, match="at least one"):
        select_candidate_nested(samples[:12], (), _config())
