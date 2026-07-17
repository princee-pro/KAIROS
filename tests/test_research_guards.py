"""Adversarial tests proving Foundation 0.4 fails closed."""

from datetime import timedelta
from decimal import Decimal
from uuid import uuid4

import pytest
from pydantic import ValidationError

from kairos.research import (
    CalibrationBinV1,
    CalibrationReportV1,
    CandidateError,
    CandidateSpecV1,
    DiagnosticError,
    ExecutableLabelV1,
    FeatureConfigV1,
    FeatureRowV1,
    HoldoutRecordV1,
    HoldoutStatus,
    LabelConfigV1,
    NamedValueV1,
    PreprocessingError,
    ResearchSampleV1,
    SplitError,
    WalkForwardConfigV1,
    WalkForwardFoldV1,
    brier_score,
    build_research_samples,
    build_walk_forward_folds,
    calibration_report,
    fit_standardizer,
    predict_candidate,
    reserve_holdout,
    select_candidate_nested,
)


def _samples(research_quotes) -> tuple[ResearchSampleV1, ...]:
    return build_research_samples(research_quotes, FeatureConfigV1(), LabelConfigV1())


def test_feature_label_and_sample_identity_guards(research_quotes) -> None:
    sample = _samples(research_quotes)[0]
    row = sample.feature
    label = sample.label
    with pytest.raises(ValidationError, match="last feature source"):
        FeatureRowV1(**{**row.model_dump(), "evidence_event_id": uuid4()})
    with pytest.raises(ValidationError, match="must be unique"):
        FeatureRowV1(
            **{
                **row.model_dump(),
                "source_event_ids": (*row.source_event_ids[:-1], row.source_event_ids[0]),
                "evidence_event_id": row.source_event_ids[0],
            }
        )
    with pytest.raises(ValidationError, match="after decision_time"):
        ExecutableLabelV1(**{**label.model_dump(), "label_available_time": label.decision_time})
    with pytest.raises(ValidationError, match="exit must follow"):
        ExecutableLabelV1(**{**label.model_dump(), "exit_index": label.entry_index})
    with pytest.raises(ValidationError, match="must match label"):
        ExecutableLabelV1(**{**label.model_dump(), "target_probability_up": Decimal("0.25")})

    wrong_id = label.model_copy(update={"row_id": uuid4()})
    with pytest.raises(ValidationError, match="row_id"):
        ResearchSampleV1(feature=row, label=wrong_id)
    wrong_index = label.model_copy(update={"row_index": label.row_index + 1})
    with pytest.raises(ValidationError, match="row_index"):
        ResearchSampleV1(feature=row, label=wrong_index)
    wrong_time = label.model_copy(
        update={"decision_time": label.decision_time + timedelta(microseconds=1)}
    )
    with pytest.raises(ValidationError, match="decision_time"):
        ResearchSampleV1(feature=row, label=wrong_time)


@pytest.mark.parametrize(
    ("update", "message"),
    [
        ({"train_indices": (2, 1)}, "train_indices"),
        ({"test_indices": (5, 4)}, "test_indices"),
        ({"train_indices": (1, 4), "test_indices": (4, 5)}, "must precede"),
        ({"train_cutoff": None}, "Input should be a valid datetime"),
        ({"test_ended_at": None}, "Input should be a valid datetime"),
    ],
)
def test_fold_contract_rejects_bad_chronology(research_quotes, update, message) -> None:
    samples = _samples(research_quotes)
    config = WalkForwardConfigV1(initial_train_size=12, test_size=4, step_size=4, holdout_size=4)
    development, _ = reserve_holdout(samples, config)
    fold = build_walk_forward_folds(development, config)[0]
    document = fold.model_dump(exclude={"fold_sha256"})
    if update.get("train_cutoff") is None and "train_cutoff" in update:
        update = {"train_cutoff": fold.test_started_at}
        message = "must precede"
    if update.get("test_ended_at") is None and "test_ended_at" in update:
        update = {"test_ended_at": fold.test_started_at - timedelta(seconds=1)}
        message = "reversed"
    with pytest.raises(ValidationError, match=message):
        WalkForwardFoldV1(**{**document, **update})


def test_calibration_candidate_and_holdout_contract_guards() -> None:
    with pytest.raises(ValidationError, match="lower bound"):
        CalibrationBinV1(lower=Decimal("0.5"), upper=Decimal("0.5"), count=0)
    with pytest.raises(ValidationError, match="empty calibration"):
        CalibrationBinV1(lower=0, upper=Decimal("0.5"), count=0, mean_probability=Decimal("0.2"))
    with pytest.raises(ValidationError, match="require averages"):
        CalibrationBinV1(lower=0, upper=Decimal("0.5"), count=1)
    bins = (
        CalibrationBinV1(lower=0, upper=Decimal("0.5"), count=0),
        CalibrationBinV1(lower=Decimal("0.5"), upper=1, count=0),
    )
    with pytest.raises(ValidationError, match="counts"):
        CalibrationReportV1(
            observation_count=1,
            brier_score=0,
            expected_calibration_error=0,
            bins=bins,
        )
    with pytest.raises(ValidationError, match="unique sorted"):
        CandidateSpecV1(
            candidate_id="BAD",
            weights=(
                NamedValueV1(name="z", value=1),
                NamedValueV1(name="a", value=1),
            ),
        )
    with pytest.raises(ValidationError, match="sealed holdout"):
        HoldoutRecordV1(
            dataset_manifest_sha256="a" * 64,
            holdout_indices_sha256="b" * 64,
            status=HoldoutStatus.SEALED,
            sealed_at="2026-07-17T00:00:00Z",
            purpose="invalid",
        )
    with pytest.raises(ValidationError, match="requires time"):
        HoldoutRecordV1(
            dataset_manifest_sha256="a" * 64,
            holdout_indices_sha256="b" * 64,
            status=HoldoutStatus.OPENED,
            sealed_at="2026-07-17T00:00:00Z",
        )


def test_diagnostic_model_preprocessing_and_split_errors(research_quotes) -> None:
    samples = _samples(research_quotes)
    with pytest.raises(CandidateError, match="no predictions"):
        brier_score((), samples)
    state = fit_standardizer(tuple(item.feature for item in samples[:6]))
    candidate = CandidateSpecV1(
        candidate_id="OK", weights=(NamedValueV1(name="trend_bps", value=1),)
    )
    selection = select_candidate_nested(
        samples[:12], (candidate,), WalkForwardConfigV1(inner_min_train_size=5)
    )
    assert selection
    predictions = predict_candidate(candidate, (samples[6].feature,), state)
    with pytest.raises(DiagnosticError, match="requires predictions"):
        calibration_report((), samples, 4)
    with pytest.raises(DiagnosticError, match="at least two"):
        calibration_report(predictions, samples, 1)
    duplicate_rows = (samples[0].feature, samples[0].feature)
    with pytest.raises(PreprocessingError, match="unique"):
        fit_standardizer(duplicate_rows)
    malformed = samples[1].feature.model_copy(update={"values": samples[1].feature.values[:-1]})
    with pytest.raises(PreprocessingError, match="same feature schema"):
        fit_standardizer((samples[0].feature, malformed))
    duplicate_sample = samples[0].model_copy(
        update={
            "feature": samples[0].feature.model_copy(
                update={"row_index": samples[1].feature.row_index}
            )
        }
    )
    with pytest.raises(SplitError, match="unique"):
        reserve_holdout((samples[1], duplicate_sample, *samples[2:]), WalkForwardConfigV1())
    with pytest.raises(SplitError, match="too small"):
        select_candidate_nested(
            samples[:5], (candidate,), WalkForwardConfigV1(inner_min_train_size=5)
        )
    assert state.training_sha256
