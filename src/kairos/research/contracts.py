"""Strict contracts for leakage-resistant KAIROS walk-forward research."""

from __future__ import annotations

import hashlib
import json
from decimal import Decimal
from enum import StrEnum
from typing import Literal
from uuid import UUID

from pydantic import Field, computed_field, model_validator

from kairos.contracts import StrictContract
from kairos.contracts.types import NonEmptyString, NonNegativeDecimal, Probability, UtcDatetime
from kairos.simulator import BaselineKind, SimulationReportV1


def _sha256(document: object) -> str:
    encoded = json.dumps(document, sort_keys=True, separators=(",", ":"), default=str)
    return hashlib.sha256(encoded.encode("utf-8")).hexdigest()


class LabelDirection(StrEnum):
    BUY = "BUY"
    HOLD = "HOLD"
    SELL = "SELL"


class MarketRegime(StrEnum):
    LOW = "LOW"
    NORMAL = "NORMAL"
    HIGH = "HIGH"


class DatasetKind(StrEnum):
    SYNTHETIC = "SYNTHETIC"
    LICENSED_POINT_IN_TIME = "LICENSED_POINT_IN_TIME"


class HoldoutStatus(StrEnum):
    SEALED = "SEALED"
    OPENED = "OPENED"


class FeatureConfigV1(StrictContract):
    schema_version: Literal["feature_config.v1"] = "feature_config.v1"
    lookback_quotes: int = Field(default=4, ge=2)
    low_regime_bps: NonNegativeDecimal = Decimal("0.75")
    high_regime_bps: Decimal = Field(default=Decimal("2.5"), gt=0)

    @model_validator(mode="after")
    def validate_regime_thresholds(self) -> FeatureConfigV1:
        if self.low_regime_bps >= self.high_regime_bps:
            raise ValueError("low_regime_bps must be below high_regime_bps")
        return self

    @computed_field  # type: ignore[prop-decorator]
    @property
    def config_sha256(self) -> str:
        return _sha256(self.model_dump(mode="json", exclude_computed_fields=True))


class LabelConfigV1(StrictContract):
    schema_version: Literal["label_config.v1"] = "label_config.v1"
    horizon_quotes: int = Field(default=2, ge=1)
    minimum_edge_bps: NonNegativeDecimal = Decimal("1")
    extra_round_trip_cost_bps: NonNegativeDecimal = Decimal("0")

    @computed_field  # type: ignore[prop-decorator]
    @property
    def config_sha256(self) -> str:
        return _sha256(self.model_dump(mode="json", exclude_computed_fields=True))


class WalkForwardConfigV1(StrictContract):
    schema_version: Literal["walk_forward_config.v1"] = "walk_forward_config.v1"
    initial_train_size: int = Field(default=12, ge=4)
    test_size: int = Field(default=4, ge=1)
    step_size: int = Field(default=4, ge=1)
    purge_size: int = Field(default=2, ge=0)
    embargo_size: int = Field(default=1, ge=0)
    holdout_size: int = Field(default=4, ge=1)
    inner_min_train_size: int = Field(default=5, ge=3)
    calibration_bins: int = Field(default=5, ge=2, le=20)

    @computed_field  # type: ignore[prop-decorator]
    @property
    def config_sha256(self) -> str:
        return _sha256(self.model_dump(mode="json", exclude_computed_fields=True))


class NamedValueV1(StrictContract):
    name: NonEmptyString
    value: Decimal


class FeatureRowV1(StrictContract):
    schema_version: Literal["feature_row.v1"] = "feature_row.v1"
    row_id: UUID
    row_index: int = Field(ge=0)
    evidence_event_id: UUID
    decision_time: UtcDatetime
    latest_source_available_time: UtcDatetime
    source_event_ids: tuple[UUID, ...] = Field(min_length=2)
    values: tuple[NamedValueV1, ...] = Field(min_length=1)
    regime: MarketRegime

    @model_validator(mode="after")
    def validate_information_time(self) -> FeatureRowV1:
        if self.latest_source_available_time > self.decision_time:
            raise ValueError("feature sources cannot become available after decision_time")
        if self.source_event_ids[-1] != self.evidence_event_id:
            raise ValueError("last feature source must be the evidence event")
        if len(set(self.source_event_ids)) != len(self.source_event_ids):
            raise ValueError("feature source_event_ids must be unique")
        names = tuple(item.name for item in self.values)
        if names != tuple(sorted(set(names))):
            raise ValueError("feature values must have unique sorted names")
        return self


class ExecutableLabelV1(StrictContract):
    schema_version: Literal["executable_label.v1"] = "executable_label.v1"
    row_id: UUID
    row_index: int = Field(ge=0)
    decision_time: UtcDatetime
    label_available_time: UtcDatetime
    entry_quote_event_id: UUID
    exit_quote_event_id: UUID
    entry_index: int = Field(ge=0)
    exit_index: int = Field(gt=0)
    direction: LabelDirection
    target_probability_up: Probability
    net_long_return_bps: Decimal
    net_short_return_bps: Decimal

    @model_validator(mode="after")
    def validate_label_window(self) -> ExecutableLabelV1:
        if self.label_available_time <= self.decision_time:
            raise ValueError("label must become available after decision_time")
        if self.exit_index <= self.entry_index:
            raise ValueError("label exit must follow entry")
        targets = {
            LabelDirection.BUY: Decimal(1),
            LabelDirection.HOLD: Decimal("0.5"),
            LabelDirection.SELL: Decimal(0),
        }
        if self.target_probability_up != targets[self.direction]:
            raise ValueError("target_probability_up must match label direction")
        return self


class ResearchSampleV1(StrictContract):
    schema_version: Literal["research_sample.v1"] = "research_sample.v1"
    feature: FeatureRowV1
    label: ExecutableLabelV1

    @model_validator(mode="after")
    def validate_identity(self) -> ResearchSampleV1:
        if self.feature.row_id != self.label.row_id:
            raise ValueError("feature and label row_id must match")
        if self.feature.row_index != self.label.row_index:
            raise ValueError("feature and label row_index must match")
        if self.feature.decision_time != self.label.decision_time:
            raise ValueError("feature and label decision_time must match")
        return self


class WalkForwardFoldV1(StrictContract):
    schema_version: Literal["walk_forward_fold.v1"] = "walk_forward_fold.v1"
    fold_number: int = Field(ge=0)
    train_indices: tuple[int, ...] = Field(min_length=1)
    test_indices: tuple[int, ...] = Field(min_length=1)
    train_cutoff: UtcDatetime
    test_started_at: UtcDatetime
    test_ended_at: UtcDatetime
    purge_size: int = Field(ge=0)
    embargo_size: int = Field(ge=0)

    @model_validator(mode="after")
    def validate_chronology(self) -> WalkForwardFoldV1:
        if self.train_indices != tuple(sorted(set(self.train_indices))):
            raise ValueError("train_indices must be unique and sorted")
        if self.test_indices != tuple(sorted(set(self.test_indices))):
            raise ValueError("test_indices must be unique and sorted")
        if max(self.train_indices) >= min(self.test_indices):
            raise ValueError("training indices must precede test indices")
        if self.train_cutoff >= self.test_started_at:
            raise ValueError("train_cutoff must precede the test block")
        if self.test_started_at > self.test_ended_at:
            raise ValueError("test time range is reversed")
        return self

    @computed_field  # type: ignore[prop-decorator]
    @property
    def fold_sha256(self) -> str:
        return _sha256(self.model_dump(mode="json", exclude_computed_fields=True))


class FeatureStatisticV1(StrictContract):
    name: NonEmptyString
    mean: Decimal
    scale: Decimal = Field(gt=0)


class PreprocessorStateV1(StrictContract):
    schema_version: Literal["preprocessor_state.v1"] = "preprocessor_state.v1"
    statistics: tuple[FeatureStatisticV1, ...] = Field(min_length=1)
    fitted_row_ids: tuple[UUID, ...] = Field(min_length=1)
    fitted_through: UtcDatetime
    training_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")


class CandidateSpecV1(StrictContract):
    schema_version: Literal["candidate_spec.v1"] = "candidate_spec.v1"
    candidate_id: NonEmptyString
    weights: tuple[NamedValueV1, ...] = Field(min_length=1)
    bias: Decimal = Decimal(0)
    entry_probability: Decimal = Field(default=Decimal("0.6"), gt=Decimal("0.5"), lt=1)
    target_units: int = Field(default=1_000, gt=0)

    @model_validator(mode="after")
    def validate_weights(self) -> CandidateSpecV1:
        names = tuple(item.name for item in self.weights)
        if names != tuple(sorted(set(names))):
            raise ValueError("candidate weights must have unique sorted names")
        return self

    @computed_field  # type: ignore[prop-decorator]
    @property
    def candidate_sha256(self) -> str:
        return _sha256(self.model_dump(mode="json", exclude_computed_fields=True))


class PredictionV1(StrictContract):
    schema_version: Literal["prediction.v1"] = "prediction.v1"
    row_id: UUID
    row_index: int = Field(ge=0)
    candidate_id: NonEmptyString
    decision_time: UtcDatetime
    evidence_event_id: UUID
    probability_up: Probability
    direction: LabelDirection
    regime: MarketRegime


class CalibrationBinV1(StrictContract):
    lower: Probability
    upper: Probability
    count: int = Field(ge=0)
    mean_probability: Probability | None = None
    empirical_frequency: Probability | None = None

    @model_validator(mode="after")
    def validate_bin(self) -> CalibrationBinV1:
        if self.lower >= self.upper:
            raise ValueError("calibration bin lower bound must be below upper bound")
        if self.count == 0 and (
            self.mean_probability is not None or self.empirical_frequency is not None
        ):
            raise ValueError("empty calibration bins cannot report averages")
        if self.count > 0 and (self.mean_probability is None or self.empirical_frequency is None):
            raise ValueError("populated calibration bins require averages")
        return self


class CalibrationReportV1(StrictContract):
    schema_version: Literal["calibration_report.v1"] = "calibration_report.v1"
    observation_count: int = Field(ge=0)
    brier_score: NonNegativeDecimal
    expected_calibration_error: NonNegativeDecimal
    bins: tuple[CalibrationBinV1, ...] = Field(min_length=2)

    @model_validator(mode="after")
    def validate_counts(self) -> CalibrationReportV1:
        if sum(item.count for item in self.bins) != self.observation_count:
            raise ValueError("calibration bin counts must match observation_count")
        return self


class RegimeMetricV1(StrictContract):
    regime: MarketRegime
    observation_count: int = Field(ge=0)
    mean_probability_up: Probability | None = None
    observed_up_frequency: Probability | None = None


class ScenarioResultV1(StrictContract):
    scenario_name: NonEmptyString
    candidate_report: SimulationReportV1
    baseline_reports: tuple[tuple[BaselineKind, SimulationReportV1], ...] = Field(min_length=4)

    @model_validator(mode="after")
    def validate_baselines(self) -> ScenarioResultV1:
        if {kind for kind, _ in self.baseline_reports} != set(BaselineKind):
            raise ValueError("scenario must contain every transparent baseline")
        return self


class FoldResearchResultV1(StrictContract):
    schema_version: Literal["fold_research_result.v1"] = "fold_research_result.v1"
    fold: WalkForwardFoldV1
    selected_candidate_id: NonEmptyString
    inner_brier_score: NonNegativeDecimal
    predictions: tuple[PredictionV1, ...] = Field(min_length=1)
    calibration: CalibrationReportV1
    regimes: tuple[RegimeMetricV1, ...] = Field(min_length=3, max_length=3)
    scenarios: tuple[ScenarioResultV1, ...] = Field(min_length=2)


class TrialIdentityV1(StrictContract):
    schema_version: Literal["trial_identity.v1"] = "trial_identity.v1"
    dataset_manifest_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    dataset_kind: DatasetKind
    feature_config_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    label_config_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    walk_forward_config_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    simulation_config_sha256s: tuple[str, ...] = Field(min_length=2)
    code_version: NonEmptyString
    random_seed: int = Field(ge=0)
    fold_sha256s: tuple[str, ...] = Field(min_length=1)
    candidate_sha256s: tuple[str, ...] = Field(min_length=1)
    metrics_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")

    @computed_field  # type: ignore[prop-decorator]
    @property
    def trial_sha256(self) -> str:
        return _sha256(self.model_dump(mode="json", exclude_computed_fields=True))


class TrialRecordV1(StrictContract):
    schema_version: Literal["trial_record.v1"] = "trial_record.v1"
    sequence: int = Field(ge=1)
    recorded_at: UtcDatetime
    identity: TrialIdentityV1
    previous_record_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    record_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")


class HoldoutRecordV1(StrictContract):
    schema_version: Literal["holdout_record.v1"] = "holdout_record.v1"
    dataset_manifest_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    holdout_indices_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    status: HoldoutStatus
    sealed_at: UtcDatetime
    opened_at: UtcDatetime | None = None
    purpose: NonEmptyString | None = None

    @model_validator(mode="after")
    def validate_open_state(self) -> HoldoutRecordV1:
        if self.status is HoldoutStatus.SEALED and (
            self.opened_at is not None or self.purpose is not None
        ):
            raise ValueError("sealed holdout cannot contain opening details")
        if self.status is HoldoutStatus.OPENED and (self.opened_at is None or self.purpose is None):
            raise ValueError("opened holdout requires time and purpose")
        return self


class ResearchReportV1(StrictContract):
    schema_version: Literal["research_report.v1"] = "research_report.v1"
    dataset_kind: DatasetKind
    development_sample_count: int = Field(gt=0)
    holdout_sample_count: int = Field(gt=0)
    folds: tuple[FoldResearchResultV1, ...] = Field(min_length=1)
    promotion_eligible: bool
    promotion_blockers: tuple[NonEmptyString, ...]
    report_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")

    @model_validator(mode="after")
    def validate_promotion(self) -> ResearchReportV1:
        if self.dataset_kind is DatasetKind.SYNTHETIC and self.promotion_eligible:
            raise ValueError("synthetic data can never be promotion eligible")
        if self.promotion_eligible == bool(self.promotion_blockers):
            raise ValueError("promotion eligibility and blockers are inconsistent")
        return self
