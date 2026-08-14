"""Deterministic, causal regime-coverage review for canonical pre-holdout history."""

from __future__ import annotations

import csv
import gzip
import hashlib
import io
import json
import os
import stat
import subprocess
from collections import Counter, defaultdict, deque
from collections.abc import Callable, Iterator
from contextlib import contextmanager, suppress
from dataclasses import dataclass
from datetime import UTC, date, datetime, time, timedelta
from decimal import Decimal, InvalidOperation
from enum import StrEnum
from itertools import pairwise
from pathlib import Path, PurePosixPath
from typing import Any, BinaryIO, Literal, cast

from pydantic import Field, ValidationError, computed_field, model_validator

from kairos.contracts import StrictContract
from kairos.contracts.types import NonNegativeDecimal, PositiveDecimal, UtcDatetime
from kairos.data.dukascopy_derived import (
    APPROVED_FROM_UTC,
    EXPECTED_HOLDOUT_PARTITIONS,
    EXPECTED_INCLUDED_PARTITIONS,
    HOLDOUT_FROM_UTC,
)
from kairos.data.dukascopy_jforex import EXPECTED_HEADER
from kairos.data.dukascopy_materialized import (
    APPROVED_DERIVED_DATASET_DIRECTORY,
    APPROVED_VALIDATION_REPORT_PATH,
    CANONICAL_QUARANTINE_FROM_UTC,
    CANONICAL_QUARANTINE_PARTITION_ID,
    CANONICAL_QUARANTINE_TO_EXCLUSIVE_UTC,
    DukascopyMaterializationInputError,
    DukascopyMaterializedDatasetManifestV1,
    DukascopyMaterializedDatasetValidationReportV1,
)
from kairos.data.dukascopy_materialized import (
    _close_windows_handle as _materialized_close_windows_handle,
)
from kairos.data.dukascopy_materialized import (
    _open_windows_relative_payload as _materialized_open_windows_relative_payload,
)
from kairos.data.dukascopy_materialized import (
    _windows_handle_attributes as _materialized_windows_handle_attributes,
)
from kairos.data.dukascopy_materialized import (
    _windows_handle_identity as _materialized_windows_handle_identity,
)

SHA256_PATTERN = r"^[0-9a-f]{64}$"
EXPECTED_VALIDATION_REPORT_SHA256 = (
    "ebf217d4a6d5154022a5e5b7616c6f2de9887121a4dc85dd402d728ce7cc13aa"
)
EXPECTED_DERIVED_CALLBACK_COUNT = 280_870_803
EXPECTED_QUARANTINED_ROW_COUNT = 5_536
APPROVED_REGIME_COVERAGE_REPORT_PATH = (
    "D:\\KAIROS_PRIVATE\\validation\\canonical-derived-"
    "a050ef31-1133-4afe-b833-aecfc0cb6a1a\\regime-coverage-report.json"
)
REGIME_COVERAGE_POLICY_RELATIVE_PATH = Path("policies/dukascopy-regime-coverage-policy-v1.json")
FROZEN_REGIME_COVERAGE_POLICY_FILE_SHA256 = (
    "fbc6c7ab9850b519427d9d25649e9c9956c2908f4bab164f8fc6d1c2adc3e22c"
)
TEN_THOUSAND = Decimal(10_000)


class RegimeCoverageInputError(ValueError):
    """Raised when a coverage review cannot prove its inputs and causal boundary."""


class RegimeDimension(StrEnum):
    VOLATILITY = "VOLATILITY"
    SPREAD = "SPREAD"
    LIQUIDITY_ACTIVITY = "LIQUIDITY_ACTIVITY"
    TREND_RANGE = "TREND_RANGE"
    STRESS = "STRESS"


class VolatilityBand(StrEnum):
    LOW = "LOW"
    NORMAL = "NORMAL"
    HIGH = "HIGH"


class SpreadBand(StrEnum):
    TIGHT = "TIGHT"
    TYPICAL = "TYPICAL"
    WIDE = "WIDE"


class ActivityBand(StrEnum):
    THIN = "THIN"
    NORMAL = "NORMAL"
    ACTIVE = "ACTIVE"


class TrendBand(StrEnum):
    RANGE = "RANGE"
    MIXED = "MIXED"
    TREND = "TREND"


class StressBand(StrEnum):
    CALM = "CALM"
    ORDINARY = "ORDINARY"
    STRESS = "STRESS"


class RequiredRegimeCoverageV1(StrictContract):
    dimension: RegimeDimension
    regime: str = Field(min_length=1, max_length=32)
    minimum_observation_count: int = Field(ge=1)
    minimum_share_bps: int = Field(ge=1, le=10_000)
    minimum_calendar_year_count: int = Field(ge=1)


def _required_regimes() -> tuple[RequiredRegimeCoverageV1, ...]:
    requirements: list[RequiredRegimeCoverageV1] = []
    labels = {
        RegimeDimension.VOLATILITY: tuple(VolatilityBand),
        RegimeDimension.SPREAD: tuple(SpreadBand),
        RegimeDimension.LIQUIDITY_ACTIVITY: tuple(ActivityBand),
        RegimeDimension.TREND_RANGE: tuple(TrendBand),
    }
    for dimension, bands in labels.items():
        for band in bands:
            is_middle = band.value in {"NORMAL", "TYPICAL", "MIXED"}
            requirements.append(
                RequiredRegimeCoverageV1(
                    dimension=dimension,
                    regime=band.value,
                    minimum_observation_count=200 if is_middle else 50,
                    minimum_share_bps=3_000 if is_middle else 500,
                    minimum_calendar_year_count=8 if is_middle else 5,
                )
            )
    requirements.extend(
        (
            RequiredRegimeCoverageV1(
                dimension=RegimeDimension.STRESS,
                regime=StressBand.CALM,
                minimum_observation_count=30,
                minimum_share_bps=200,
                minimum_calendar_year_count=5,
            ),
            RequiredRegimeCoverageV1(
                dimension=RegimeDimension.STRESS,
                regime=StressBand.ORDINARY,
                minimum_observation_count=500,
                minimum_share_bps=4_000,
                minimum_calendar_year_count=8,
            ),
            RequiredRegimeCoverageV1(
                dimension=RegimeDimension.STRESS,
                regime=StressBand.STRESS,
                minimum_observation_count=30,
                minimum_share_bps=100,
                minimum_calendar_year_count=5,
            ),
        )
    )
    return tuple(requirements)


class RegimeCoveragePolicyV1(StrictContract):
    """Frozen descriptive policy; thresholds use only completed prior UTC days."""

    schema_version: Literal["dukascopy_regime_coverage_policy.v1"] = (
        "dukascopy_regime_coverage_policy.v1"
    )
    bucket_hours: Literal[24] = 24
    minimum_causal_history_days: Literal[60] = 60
    rolling_history_days: Literal[252] = 252
    lower_quantile_bps: Literal[2000] = 2000
    upper_quantile_bps: Literal[8000] = 8000
    extreme_quantile_bps: Literal[9500] = 9500
    minimum_years_meeting_observation_floor: Literal[10] = 10
    minimum_classified_days_per_year: Literal[180] = 180
    maximum_missing_weekdays_per_year: Literal[8] = 8
    maximum_consecutive_missing_weekdays: Literal[3] = 3
    known_quarantine_action: Literal[
        "EXCLUDE_AFFECTED_UTC_DAYS_FROM_CLASSIFICATION_AND_CAUSAL_HISTORY"
    ] = "EXCLUDE_AFFECTED_UTC_DAYS_FROM_CLASSIFICATION_AND_CAUSAL_HISTORY"
    known_quarantine_partition_id: Literal["p00509_20241007_20241014"] = "p00509_20241007_20241014"
    known_quarantine_from_utc: UtcDatetime = CANONICAL_QUARANTINE_FROM_UTC
    known_quarantine_to_exclusive_utc: UtcDatetime = CANONICAL_QUARANTINE_TO_EXCLUSIVE_UTC
    known_quarantined_row_count: Literal[5536] = 5_536
    required_regimes: tuple[RequiredRegimeCoverageV1, ...] = Field(
        default_factory=_required_regimes, min_length=15, max_length=15
    )

    @model_validator(mode="after")
    def validate_policy(self) -> RegimeCoveragePolicyV1:
        if not (
            0
            < self.lower_quantile_bps
            < self.upper_quantile_bps
            < self.extreme_quantile_bps
            < 10_000
        ):
            raise ValueError("causal quantiles must be strictly ordered inside (0, 10000)")
        if (
            self.known_quarantine_from_utc,
            self.known_quarantine_to_exclusive_utc,
        ) != (CANONICAL_QUARANTINE_FROM_UTC, CANONICAL_QUARANTINE_TO_EXCLUSIVE_UTC):
            raise ValueError("known quarantine interval differs from frozen evidence")
        identities = tuple((item.dimension, item.regime) for item in self.required_regimes)
        if len(identities) != len(set(identities)):
            raise ValueError("required regime identities must be unique")
        expected = {
            *((RegimeDimension.VOLATILITY, item.value) for item in VolatilityBand),
            *((RegimeDimension.SPREAD, item.value) for item in SpreadBand),
            *((RegimeDimension.LIQUIDITY_ACTIVITY, item.value) for item in ActivityBand),
            *((RegimeDimension.TREND_RANGE, item.value) for item in TrendBand),
            *((RegimeDimension.STRESS, item.value) for item in StressBand),
        }
        if set(identities) != expected:
            raise ValueError("required regime policy must cover every declared dimension and band")
        return self

    @computed_field  # type: ignore[prop-decorator]
    @property
    def policy_sha256(self) -> str:
        return _contract_sha256(self)


FROZEN_REGIME_COVERAGE_POLICY_SHA256 = (
    "f1365d8d926597c17aa92377667e2d0fa6ec8023d91899597d5ebb03af70808a"
)


class RegimeDailyObservationV1(StrictContract):
    schema_version: Literal["regime_daily_observation.v1"] = "regime_daily_observation.v1"
    bucket_date: date
    bucket_from_utc: UtcDatetime
    bucket_to_exclusive_utc: UtcDatetime
    first_event_time: UtcDatetime
    last_event_time: UtcDatetime
    source_partition_indices: tuple[int, ...] = Field(min_length=1)
    tick_count: int = Field(gt=0)
    observed_duration_seconds: NonNegativeDecimal
    open_mid: PositiveDecimal
    close_mid: PositiveDecimal
    high_mid: PositiveDecimal
    low_mid: PositiveDecimal
    mean_spread_bps: NonNegativeDecimal
    maximum_spread_bps: NonNegativeDecimal
    mean_min_quote_volume: PositiveDecimal
    quote_activity: PositiveDecimal
    range_bps: NonNegativeDecimal
    absolute_return_bps: NonNegativeDecimal
    trend_efficiency: Decimal = Field(ge=0, le=1)

    @model_validator(mode="after")
    def validate_observation(self) -> RegimeDailyObservationV1:
        expected_from = datetime.combine(self.bucket_date, time.min, tzinfo=UTC)
        if self.bucket_from_utc != expected_from or self.bucket_to_exclusive_utc != (
            expected_from + timedelta(days=1)
        ):
            raise ValueError("regime observation must be one exact UTC calendar day")
        if not (
            self.bucket_from_utc
            <= self.first_event_time
            <= self.last_event_time
            < self.bucket_to_exclusive_utc
            <= HOLDOUT_FROM_UTC
        ):
            raise ValueError("observation evidence crosses its bucket or sealed-holdout boundary")
        if self.source_partition_indices != tuple(sorted(set(self.source_partition_indices))):
            raise ValueError("source partition indices must be unique and sorted")
        if any(
            index < 0 or index >= EXPECTED_INCLUDED_PARTITIONS
            for index in self.source_partition_indices
        ):
            raise ValueError("sealed-holdout partition entered regime observation")
        if (
            not self.low_mid
            <= min(self.open_mid, self.close_mid)
            <= max(self.open_mid, self.close_mid)
            <= self.high_mid
        ):
            raise ValueError("daily OHLC midpoint range is inconsistent")
        if self.maximum_spread_bps < self.mean_spread_bps:
            raise ValueError("maximum spread cannot be below mean spread")
        return self


class RegimeThresholdsV1(StrictContract):
    volatility_low_bps: NonNegativeDecimal
    volatility_high_bps: NonNegativeDecimal
    spread_low_bps: NonNegativeDecimal
    spread_high_bps: NonNegativeDecimal
    activity_low: PositiveDecimal
    activity_high: PositiveDecimal
    efficiency_low: Decimal = Field(ge=0, le=1)
    efficiency_high: Decimal = Field(ge=0, le=1)
    absolute_return_extreme_bps: NonNegativeDecimal


class RegimeDailyClassificationV1(StrictContract):
    schema_version: Literal["regime_daily_classification.v1"] = "regime_daily_classification.v1"
    observation: RegimeDailyObservationV1
    causal_history_count: int = Field(ge=0)
    causal_history_from_date: date | None = None
    causal_history_through_date: date | None = None
    thresholds: RegimeThresholdsV1 | None = None
    volatility: str
    spread: str
    liquidity_activity: str
    trend_range: str
    stress: str

    @model_validator(mode="after")
    def validate_causality(self) -> RegimeDailyClassificationV1:
        bands = (
            self.volatility,
            self.spread,
            self.liquidity_activity,
            self.trend_range,
            self.stress,
        )
        if self.thresholds is None:
            if set(bands) != {"WARMUP"} or any(
                value is not None
                for value in (self.causal_history_from_date, self.causal_history_through_date)
            ):
                raise ValueError("unclassified warm-up observations must be explicit")
        elif (
            "WARMUP" in bands
            or self.causal_history_from_date is None
            or self.causal_history_through_date is None
            or self.causal_history_through_date >= self.observation.bucket_date
            or self.causal_history_from_date > self.causal_history_through_date
        ):
            raise ValueError("regime thresholds may use only completed prior-day history")
        return self


class RegimeSummaryV1(StrictContract):
    dimension: RegimeDimension
    regime: str
    observation_count: int = Field(ge=0)
    share_bps: int = Field(ge=0, le=10_000)
    observed_duration_seconds: NonNegativeDecimal
    calendar_year_count: int = Field(ge=0)


class RegimeTransitionV1(StrictContract):
    dimension: RegimeDimension
    from_regime: str
    to_regime: str
    transition_count: int = Field(gt=0)


class YearRegimeCountV1(StrictContract):
    dimension: RegimeDimension
    regime: str
    observation_count: int = Field(ge=0)


class RegimeYearDistributionV1(StrictContract):
    year: int = Field(ge=2015, le=2025)
    active_day_count: int = Field(ge=0)
    classified_day_count: int = Field(ge=0)
    missing_weekday_count: int = Field(ge=0)
    regimes: tuple[YearRegimeCountV1, ...]


class IncompleteRegimeObservationV1(StrictContract):
    bucket_date: date
    reason: Literal["KNOWN_FINGERPRINT_BOUND_QUARANTINE"] = "KNOWN_FINGERPRINT_BOUND_QUARANTINE"
    classification_credit: Literal[False] = False
    rolling_history_credit: Literal[False] = False


class DukascopyRegimeCoverageReportV1(StrictContract):
    schema_version: Literal["dukascopy_regime_coverage_report.v1"] = (
        "dukascopy_regime_coverage_report.v1"
    )
    review_scope: Literal["CANONICAL_PRE_HOLDOUT_DESCRIPTIVE_ONLY"] = (
        "CANONICAL_PRE_HOLDOUT_DESCRIPTIVE_ONLY"
    )
    dataset_manifest_file_sha256: str = Field(pattern=SHA256_PATTERN)
    dataset_contract_sha256: str = Field(pattern=SHA256_PATTERN)
    validation_report_file_sha256: str = Field(pattern=SHA256_PATTERN)
    repository_commit: str = Field(pattern=r"^[0-9a-f]{40}$")
    policy_schema_version: Literal["dukascopy_regime_coverage_policy.v1"]
    policy_file_sha256: str = Field(pattern=SHA256_PATTERN)
    policy_contract_sha256: str = Field(pattern=SHA256_PATTERN)
    reviewed_from_utc: UtcDatetime
    reviewed_to_exclusive_utc: UtcDatetime
    included_partition_count: Literal[522] = 522
    sealed_holdout_partition_count: Literal[52] = 52
    derived_callback_count: Literal[280870803] = 280_870_803
    quarantined_row_count: Literal[5536] = 5_536
    quarantine_partition_id: Literal["p00509_20241007_20241014"] = "p00509_20241007_20241014"
    quarantine_from_utc: UtcDatetime
    quarantine_to_exclusive_utc: UtcDatetime
    quarantine_interval_duration_seconds: PositiveDecimal
    quarantine_row_date_attribution: Literal["INTERVAL_TOTAL_NOT_APPORTIONED_BY_DAY"] = (
        "INTERVAL_TOTAL_NOT_APPORTIONED_BY_DAY"
    )
    quarantine_affected_utc_dates: tuple[date, ...] = Field(min_length=1)
    daily_observation_count: int = Field(gt=0)
    incomplete_observation_count: int = Field(ge=0)
    eligible_observation_count: int = Field(ge=0)
    warmup_observation_count: int = Field(ge=0)
    classified_observation_count: int = Field(ge=0)
    incomplete_observations: tuple[IncompleteRegimeObservationV1, ...]
    classifications: tuple[RegimeDailyClassificationV1, ...] = Field(min_length=1)
    regime_summaries: tuple[RegimeSummaryV1, ...]
    year_distributions: tuple[RegimeYearDistributionV1, ...]
    transitions: tuple[RegimeTransitionV1, ...]
    missing_weekday_dates: tuple[date, ...]
    underrepresented_regimes: tuple[str, ...]
    warnings: tuple[str, ...]
    findings: tuple[str, ...]
    coverage_passed: bool
    strategy_metrics_calculated: Literal[False] = False
    holdout_payload_read: Literal[False] = False
    performance_research_ready: Literal[False] = False
    performance_research_blockers: tuple[str, ...]

    @model_validator(mode="after")
    def validate_report(self) -> DukascopyRegimeCoverageReportV1:
        if (self.reviewed_from_utc, self.reviewed_to_exclusive_utc) != (
            APPROVED_FROM_UTC,
            HOLDOUT_FROM_UTC,
        ):
            raise ValueError("regime review boundary differs from canonical pre-holdout history")
        if (
            self.quarantine_from_utc,
            self.quarantine_to_exclusive_utc,
        ) != (CANONICAL_QUARANTINE_FROM_UTC, CANONICAL_QUARANTINE_TO_EXCLUSIVE_UTC):
            raise ValueError("regime report quarantine interval differs from frozen evidence")
        expected_duration = Decimal(
            str((self.quarantine_to_exclusive_utc - self.quarantine_from_utc).total_seconds())
        )
        if self.quarantine_interval_duration_seconds != expected_duration:
            raise ValueError("quarantine interval duration does not reconcile")
        expected_dates = _quarantine_affected_dates(
            self.quarantine_from_utc, self.quarantine_to_exclusive_utc
        )
        if self.quarantine_affected_utc_dates != expected_dates:
            raise ValueError("quarantine-affected UTC dates are inconsistent")
        if tuple(item.bucket_date for item in self.incomplete_observations) != expected_dates:
            raise ValueError("quarantine-incomplete observations are inconsistent")
        if self.incomplete_observation_count != len(self.incomplete_observations):
            raise ValueError("incomplete observation count does not reconcile")
        if self.daily_observation_count != (
            self.eligible_observation_count + self.incomplete_observation_count
        ):
            raise ValueError("daily observation eligibility counts do not reconcile")
        if self.eligible_observation_count != len(self.classifications):
            raise ValueError("eligible observation count differs from classifications")
        if self.warmup_observation_count + self.classified_observation_count != len(
            self.classifications
        ):
            raise ValueError("warm-up and classified counts do not reconcile")
        expected_pass = not self.findings and not self.underrepresented_regimes
        if self.coverage_passed != expected_pass:
            raise ValueError("coverage_passed must reflect findings and underrepresented regimes")
        expected_blockers = (
            ("SEALED_HOLDOUT_COMMITMENT_REQUIRED",)
            if self.coverage_passed
            else ("REGIME_COVERAGE_REVIEW_REQUIRED", "SEALED_HOLDOUT_COMMITMENT_REQUIRED")
        )
        if self.performance_research_blockers != expected_blockers:
            raise ValueError("performance blockers do not match regime coverage state")
        return self

    @computed_field  # type: ignore[prop-decorator]
    @property
    def report_sha256(self) -> str:
        return _contract_sha256(self)


@dataclass(frozen=True)
class _EvidencePins:
    validation_report_sha256: str = EXPECTED_VALIDATION_REPORT_SHA256
    derived_callback_count: int = EXPECTED_DERIVED_CALLBACK_COUNT
    quarantined_row_count: int = EXPECTED_QUARANTINED_ROW_COUNT
    quarantine_partition_id: str = CANONICAL_QUARANTINE_PARTITION_ID
    quarantine_from_utc: datetime = CANONICAL_QUARANTINE_FROM_UTC
    quarantine_to_exclusive_utc: datetime = CANONICAL_QUARANTINE_TO_EXCLUSIVE_UTC


@dataclass
class _DailyAccumulator:
    bucket_date: date
    first_event_time: datetime
    last_event_time: datetime
    source_partition_indices: set[int]
    tick_count: int
    open_mid: Decimal
    close_mid: Decimal
    high_mid: Decimal
    low_mid: Decimal
    spread_sum_bps: Decimal
    maximum_spread_bps: Decimal
    min_quote_volume_sum: Decimal


@dataclass(frozen=True)
class _FileState:
    device: int
    inode: int
    size: int
    modified_ns: int


@dataclass
class _DatasetRootLock:
    root: Path
    identity: tuple[int, int]
    windows_handle: int | None = None
    posix_fd: int | None = None
    closed: bool = False


@dataclass
class _ReportParentLock:
    resolved_parent: Path
    identity: tuple[int, int]
    windows_handle: int | None = None
    posix_fd: int | None = None
    closed: bool = False


def _file_state(stat_result: os.stat_result) -> _FileState:
    return _FileState(
        device=stat_result.st_dev,
        inode=stat_result.st_ino,
        size=stat_result.st_size,
        modified_ns=stat_result.st_mtime_ns,
    )


def _windows_ctypes_attribute(name: str) -> Any:  # pragma: no cover - platform adapter
    import ctypes

    attribute = getattr(ctypes, name, None)
    if attribute is None:
        raise RegimeCoverageInputError(f"required Windows ctypes attribute {name} is unavailable")
    return attribute


def _windows_library(name: str) -> Any:  # pragma: no cover - platform adapter
    return _windows_ctypes_attribute("WinDLL")(name, use_last_error=True)


def _windows_last_error() -> int:  # pragma: no cover - platform adapter
    return int(_windows_ctypes_attribute("get_last_error")())


def _windows_error_message(error_number: int) -> str:  # pragma: no cover - platform adapter
    return str(_windows_ctypes_attribute("FormatError")(error_number))


def _windows_open_osfhandle(handle: int, flags: int) -> int:  # pragma: no cover
    binary_flag = getattr(os, "O_BINARY", None)
    if not isinstance(binary_flag, int):
        raise RegimeCoverageInputError("required Windows binary-open flag is unavailable")

    import msvcrt

    opener = getattr(msvcrt, "open_osfhandle", None)
    if opener is None:
        raise RegimeCoverageInputError("required Windows CRT handle adapter is unavailable")
    return int(opener(handle, flags | binary_flag))


def _canonical(document: object) -> bytes:
    return json.dumps(document, sort_keys=True, separators=(",", ":"), default=str).encode("utf-8")


def _contract_sha256(contract: StrictContract) -> str:
    document = contract.model_dump(mode="json", exclude_computed_fields=True)
    return hashlib.sha256(_canonical(document)).hexdigest()


def _quantile(values: tuple[Decimal, ...], quantile_bps: int) -> Decimal:
    ordered = tuple(sorted(values))
    if not ordered:
        raise RegimeCoverageInputError("causal quantile requires prior observations")
    numerator = (len(ordered) - 1) * quantile_bps
    lower_index, remainder = divmod(numerator, 10_000)
    upper_index = min(lower_index + 1, len(ordered) - 1)
    if lower_index == upper_index:
        return ordered[lower_index]
    fraction = Decimal(remainder) / TEN_THOUSAND
    return ordered[lower_index] + (ordered[upper_index] - ordered[lower_index]) * fraction


def _three_way(value: Decimal, low: Decimal, high: Decimal, labels: tuple[str, str, str]) -> str:
    if value <= low:
        return labels[0]
    if value >= high:
        return labels[2]
    return labels[1]


def _quarantine_affected_dates(from_utc: datetime, to_exclusive_utc: datetime) -> tuple[date, ...]:
    if to_exclusive_utc <= from_utc:
        raise RegimeCoverageInputError("known quarantine interval must be positive")
    first = from_utc.date()
    last = (to_exclusive_utc - timedelta(microseconds=1)).date()
    return tuple(first + timedelta(days=index) for index in range((last - first).days + 1))


def _thresholds(
    history: tuple[RegimeDailyObservationV1, ...], policy: RegimeCoveragePolicyV1
) -> RegimeThresholdsV1:
    lower = policy.lower_quantile_bps
    upper = policy.upper_quantile_bps
    return RegimeThresholdsV1(
        volatility_low_bps=_quantile(tuple(item.range_bps for item in history), lower),
        volatility_high_bps=_quantile(tuple(item.range_bps for item in history), upper),
        spread_low_bps=_quantile(tuple(item.mean_spread_bps for item in history), lower),
        spread_high_bps=_quantile(tuple(item.mean_spread_bps for item in history), upper),
        activity_low=_quantile(tuple(item.quote_activity for item in history), lower),
        activity_high=_quantile(tuple(item.quote_activity for item in history), upper),
        efficiency_low=_quantile(tuple(item.trend_efficiency for item in history), lower),
        efficiency_high=_quantile(tuple(item.trend_efficiency for item in history), upper),
        absolute_return_extreme_bps=_quantile(
            tuple(item.absolute_return_bps for item in history), policy.extreme_quantile_bps
        ),
    )


def classify_regime_observations(
    observations: tuple[RegimeDailyObservationV1, ...],
    policy: RegimeCoveragePolicyV1,
) -> tuple[RegimeDailyClassificationV1, ...]:
    """Classify each daily bucket using strictly earlier completed buckets."""

    if policy.policy_sha256 != FROZEN_REGIME_COVERAGE_POLICY_SHA256:
        raise RegimeCoverageInputError("regime coverage policy drifted from its frozen hash")
    dates = tuple(item.bucket_date for item in observations)
    if dates != tuple(sorted(set(dates))):
        raise RegimeCoverageInputError("regime observations must be unique and chronological")
    if not observations or observations[0].bucket_from_utc < APPROVED_FROM_UTC:
        raise RegimeCoverageInputError("regime observations begin outside the approved interval")
    if observations[-1].bucket_to_exclusive_utc > HOLDOUT_FROM_UTC:
        raise RegimeCoverageInputError("sealed-holdout rows entered regime review")

    affected_dates = set(
        _quarantine_affected_dates(
            policy.known_quarantine_from_utc,
            policy.known_quarantine_to_exclusive_utc,
        )
    )
    eligible = tuple(item for item in observations if item.bucket_date not in affected_dates)

    history: deque[RegimeDailyObservationV1] = deque(maxlen=policy.rolling_history_days)
    classifications: list[RegimeDailyClassificationV1] = []
    for observation in eligible:
        if len(history) < policy.minimum_causal_history_days:
            classification = RegimeDailyClassificationV1(
                observation=observation,
                causal_history_count=len(history),
                volatility="WARMUP",
                spread="WARMUP",
                liquidity_activity="WARMUP",
                trend_range="WARMUP",
                stress="WARMUP",
            )
        else:
            prior = tuple(history)
            thresholds = _thresholds(prior, policy)
            volatility = _three_way(
                observation.range_bps,
                thresholds.volatility_low_bps,
                thresholds.volatility_high_bps,
                (
                    VolatilityBand.LOW.value,
                    VolatilityBand.NORMAL.value,
                    VolatilityBand.HIGH.value,
                ),
            )
            spread = _three_way(
                observation.mean_spread_bps,
                thresholds.spread_low_bps,
                thresholds.spread_high_bps,
                (SpreadBand.TIGHT.value, SpreadBand.TYPICAL.value, SpreadBand.WIDE.value),
            )
            activity = _three_way(
                observation.quote_activity,
                thresholds.activity_low,
                thresholds.activity_high,
                (ActivityBand.THIN.value, ActivityBand.NORMAL.value, ActivityBand.ACTIVE.value),
            )
            trend = _three_way(
                observation.trend_efficiency,
                thresholds.efficiency_low,
                thresholds.efficiency_high,
                (TrendBand.RANGE.value, TrendBand.MIXED.value, TrendBand.TREND.value),
            )
            stress = StressBand.ORDINARY.value
            if observation.absolute_return_bps >= thresholds.absolute_return_extreme_bps or (
                volatility == VolatilityBand.HIGH
                and (spread == SpreadBand.WIDE or activity == ActivityBand.THIN)
            ):
                stress = StressBand.STRESS.value
            elif volatility == VolatilityBand.LOW and spread == SpreadBand.TIGHT:
                stress = StressBand.CALM.value
            classification = RegimeDailyClassificationV1(
                observation=observation,
                causal_history_count=len(prior),
                causal_history_from_date=prior[0].bucket_date,
                causal_history_through_date=prior[-1].bucket_date,
                thresholds=thresholds,
                volatility=volatility,
                spread=spread,
                liquidity_activity=activity,
                trend_range=trend,
                stress=stress,
            )
        classifications.append(classification)
        history.append(observation)
    return tuple(classifications)


def _dimension_value(item: RegimeDailyClassificationV1, dimension: RegimeDimension) -> str:
    return {
        RegimeDimension.VOLATILITY: item.volatility,
        RegimeDimension.SPREAD: item.spread,
        RegimeDimension.LIQUIDITY_ACTIVITY: item.liquidity_activity,
        RegimeDimension.TREND_RANGE: item.trend_range,
        RegimeDimension.STRESS: item.stress,
    }[dimension]


def _missing_weekdays(observations: tuple[RegimeDailyObservationV1, ...]) -> tuple[date, ...]:
    present = {item.bucket_date for item in observations}
    missing: list[date] = []
    cursor = APPROVED_FROM_UTC.date()
    end = HOLDOUT_FROM_UTC.date()
    while cursor < end:
        if cursor.weekday() < 5 and cursor not in present:
            missing.append(cursor)
        cursor += timedelta(days=1)
    return tuple(missing)


def _longest_consecutive_weekday_gap(missing: tuple[date, ...]) -> int:
    if not missing:
        return 0
    longest = current = 1
    for previous, item in pairwise(missing):
        cursor = previous + timedelta(days=1)
        while cursor.weekday() >= 5:
            cursor += timedelta(days=1)
        if cursor == item:
            current += 1
            longest = max(longest, current)
        else:
            current = 1
    return longest


def build_regime_coverage_report(
    *,
    observations: tuple[RegimeDailyObservationV1, ...],
    dataset_manifest_file_sha256: str,
    dataset_contract_sha256: str,
    validation_report_file_sha256: str,
    repository_commit: str,
    policy_file_sha256: str = FROZEN_REGIME_COVERAGE_POLICY_FILE_SHA256,
    policy: RegimeCoveragePolicyV1 | None = None,
) -> DukascopyRegimeCoverageReportV1:
    """Build a descriptive report; no label, model, candidate, or P&L input is accepted."""

    active_policy = policy or RegimeCoveragePolicyV1()
    affected_dates = _quarantine_affected_dates(
        active_policy.known_quarantine_from_utc,
        active_policy.known_quarantine_to_exclusive_utc,
    )
    observation_dates = {item.bucket_date for item in observations}
    if not set(affected_dates).issubset(observation_dates):
        raise RegimeCoverageInputError(
            "canonical observations do not expose every quarantine-affected UTC day"
        )
    incomplete = tuple(IncompleteRegimeObservationV1(bucket_date=item) for item in affected_dates)
    classifications = classify_regime_observations(observations, active_policy)
    classified = tuple(item for item in classifications if item.thresholds is not None)
    if not classified:
        raise RegimeCoverageInputError("no observation remains after causal warm-up")

    findings: list[str] = []
    warnings: list[str] = []
    for item in classified:
        assert item.thresholds is not None
        collapsed = {
            RegimeDimension.VOLATILITY: (
                item.thresholds.volatility_low_bps,
                item.thresholds.volatility_high_bps,
            ),
            RegimeDimension.SPREAD: (
                item.thresholds.spread_low_bps,
                item.thresholds.spread_high_bps,
            ),
            RegimeDimension.LIQUIDITY_ACTIVITY: (
                item.thresholds.activity_low,
                item.thresholds.activity_high,
            ),
            RegimeDimension.TREND_RANGE: (
                item.thresholds.efficiency_low,
                item.thresholds.efficiency_high,
            ),
        }
        for dimension, (low, high) in collapsed.items():
            if low >= high:
                findings.append(f"CAUSAL_THRESHOLD_COLLAPSED:{dimension.value}")

    summaries: list[RegimeSummaryV1] = []
    years_by_identity: dict[tuple[RegimeDimension, str], set[int]] = defaultdict(set)
    counts_by_identity: Counter[tuple[RegimeDimension, str]] = Counter()
    durations_by_identity: defaultdict[tuple[RegimeDimension, str], Decimal] = defaultdict(Decimal)
    for item in classified:
        for dimension in RegimeDimension:
            identity = (dimension, _dimension_value(item, dimension))
            counts_by_identity[identity] += 1
            years_by_identity[identity].add(item.observation.bucket_date.year)
            durations_by_identity[identity] += item.observation.observed_duration_seconds
    total = len(classified)
    for requirement in active_policy.required_regimes:
        identity = (requirement.dimension, requirement.regime)
        count = counts_by_identity[identity]
        summaries.append(
            RegimeSummaryV1(
                dimension=requirement.dimension,
                regime=requirement.regime,
                observation_count=count,
                share_bps=count * 10_000 // total,
                observed_duration_seconds=durations_by_identity[identity],
                calendar_year_count=len(years_by_identity[identity]),
            )
        )

    underrepresented: list[str] = []
    for requirement, summary in zip(active_policy.required_regimes, summaries, strict=True):
        reasons: list[str] = []
        if summary.observation_count < requirement.minimum_observation_count:
            reasons.append("COUNT")
        if summary.share_bps < requirement.minimum_share_bps:
            reasons.append("SHARE")
        if summary.calendar_year_count < requirement.minimum_calendar_year_count:
            reasons.append("YEARS")
        if reasons:
            underrepresented.append(
                f"{requirement.dimension.value}:{requirement.regime}:{'+'.join(reasons)}"
            )

    missing = _missing_weekdays(observations)
    missing_by_year = Counter(item.year for item in missing)
    if (
        _longest_consecutive_weekday_gap(missing)
        > active_policy.maximum_consecutive_missing_weekdays
    ):
        findings.append("CONSECUTIVE_WEEKDAY_COVERAGE_GAP")

    years = tuple(range(APPROVED_FROM_UTC.year, HOLDOUT_FROM_UTC.year + 1))
    year_distributions: list[RegimeYearDistributionV1] = []
    years_meeting_floor = 0
    for year in years:
        active = tuple(item for item in observations if item.bucket_date.year == year)
        selected = tuple(item for item in classified if item.observation.bucket_date.year == year)
        if len(selected) >= active_policy.minimum_classified_days_per_year:
            years_meeting_floor += 1
        if missing_by_year[year] > active_policy.maximum_missing_weekdays_per_year:
            findings.append(f"EXCESS_MISSING_WEEKDAYS:{year}")
        regime_counts: list[YearRegimeCountV1] = []
        for requirement in active_policy.required_regimes:
            regime_counts.append(
                YearRegimeCountV1(
                    dimension=requirement.dimension,
                    regime=requirement.regime,
                    observation_count=sum(
                        _dimension_value(item, requirement.dimension) == requirement.regime
                        for item in selected
                    ),
                )
            )
        year_distributions.append(
            RegimeYearDistributionV1(
                year=year,
                active_day_count=len(active),
                classified_day_count=len(selected),
                missing_weekday_count=missing_by_year[year],
                regimes=tuple(regime_counts),
            )
        )
    if years_meeting_floor < active_policy.minimum_years_meeting_observation_floor:
        findings.append("INSUFFICIENT_MULTI_YEAR_COVERAGE")

    transitions: list[RegimeTransitionV1] = []
    for dimension in RegimeDimension:
        counts: Counter[tuple[str, str]] = Counter()
        for previous, current in pairwise(classified):
            if (current.observation.bucket_date - previous.observation.bucket_date).days != 1:
                continue
            counts[
                (_dimension_value(previous, dimension), _dimension_value(current, dimension))
            ] += 1
        transitions.extend(
            RegimeTransitionV1(
                dimension=dimension,
                from_regime=source,
                to_regime=target,
                transition_count=count,
            )
            for (source, target), count in sorted(counts.items())
        )

    warnings.append(
        "KNOWN_QUARANTINE_DAYS_EXCLUDED_FROM_CLASSIFICATION_AND_CAUSAL_HISTORY:"
        + ",".join(item.isoformat() for item in affected_dates)
    )
    if missing:
        warnings.append(f"MISSING_WEEKDAY_BUCKETS:{len(missing)}")
    unique_findings = tuple(dict.fromkeys(findings))
    coverage_passed = not unique_findings and not underrepresented
    blockers = (
        ("SEALED_HOLDOUT_COMMITMENT_REQUIRED",)
        if coverage_passed
        else ("REGIME_COVERAGE_REVIEW_REQUIRED", "SEALED_HOLDOUT_COMMITMENT_REQUIRED")
    )
    return DukascopyRegimeCoverageReportV1(
        dataset_manifest_file_sha256=dataset_manifest_file_sha256,
        dataset_contract_sha256=dataset_contract_sha256,
        validation_report_file_sha256=validation_report_file_sha256,
        repository_commit=repository_commit,
        policy_schema_version=active_policy.schema_version,
        policy_file_sha256=policy_file_sha256,
        policy_contract_sha256=active_policy.policy_sha256,
        reviewed_from_utc=APPROVED_FROM_UTC,
        reviewed_to_exclusive_utc=HOLDOUT_FROM_UTC,
        quarantine_from_utc=active_policy.known_quarantine_from_utc,
        quarantine_to_exclusive_utc=active_policy.known_quarantine_to_exclusive_utc,
        quarantine_interval_duration_seconds=Decimal(
            str(
                (
                    active_policy.known_quarantine_to_exclusive_utc
                    - active_policy.known_quarantine_from_utc
                ).total_seconds()
            )
        ),
        quarantine_affected_utc_dates=affected_dates,
        daily_observation_count=len(observations),
        incomplete_observation_count=len(incomplete),
        eligible_observation_count=len(classifications),
        warmup_observation_count=len(classifications) - len(classified),
        classified_observation_count=len(classified),
        incomplete_observations=incomplete,
        classifications=classifications,
        regime_summaries=tuple(summaries),
        year_distributions=tuple(year_distributions),
        transitions=tuple(transitions),
        missing_weekday_dates=missing,
        underrepresented_regimes=tuple(underrepresented),
        warnings=tuple(warnings),
        findings=unique_findings,
        coverage_passed=coverage_passed,
        performance_research_blockers=blockers,
    )


def _is_link_or_junction(path: Path) -> bool:
    junction = getattr(path, "is_junction", None)
    return path.is_symlink() or bool(junction is not None and junction())


def _reject_link_ancestors(path: Path) -> None:
    cursor = path
    while True:
        if cursor.exists() and _is_link_or_junction(cursor):
            raise RegimeCoverageInputError("regime-review path cannot traverse a link or junction")
        if cursor.parent == cursor:
            return
        cursor = cursor.parent


def _after_source_path_verification_for_test(root: _DatasetRootLock, relative: str) -> None:
    """Private deterministic race-test seam; production intentionally does nothing."""

    _ = root, relative


def _close_dataset_root_lock(lock: _DatasetRootLock) -> None:
    if lock.closed:
        return
    if lock.windows_handle is not None:  # pragma: no cover - Windows adapter
        _materialized_close_windows_handle(lock.windows_handle)
    elif lock.posix_fd is not None:  # pragma: no cover - POSIX adapter
        with suppress(OSError):
            os.close(lock.posix_fd)
    lock.closed = True


def _acquire_dataset_root_lock(root: Path) -> _DatasetRootLock:
    """Open the dataset root itself without following its final path component."""

    absolute_root = Path(os.path.abspath(root))
    _reject_link_ancestors(absolute_root)
    try:
        lexical_status = absolute_root.stat()
    except OSError as exc:
        raise RegimeCoverageInputError(
            f"cannot capture canonical dataset root identity: {exc}"
        ) from exc
    expected_identity = (lexical_status.st_dev, lexical_status.st_ino)
    if os.name == "nt":  # pragma: no cover - Windows adapter
        import ctypes

        kernel32 = _windows_library("kernel32")
        create_file = kernel32.CreateFileW
        create_file.argtypes = (
            ctypes.c_wchar_p,
            ctypes.c_uint32,
            ctypes.c_uint32,
            ctypes.c_void_p,
            ctypes.c_uint32,
            ctypes.c_uint32,
            ctypes.c_void_p,
        )
        create_file.restype = ctypes.c_void_p
        handle = create_file(
            str(absolute_root),
            0x00000080,
            0x00000001,
            None,
            3,
            0x02000000 | 0x00200000,
            None,
        )
        invalid_handle = ctypes.c_void_p(-1).value
        if handle in (None, invalid_handle):
            error_number = _windows_last_error()
            raise RegimeCoverageInputError(
                "cannot anchor canonical dataset root: " + _windows_error_message(error_number)
            )
        native_handle = int(handle)
        try:
            attributes = _materialized_windows_handle_attributes(native_handle)
            if attributes & 0x00000400 or not attributes & 0x00000010:
                raise RegimeCoverageInputError(
                    "canonical dataset root handle is not a native directory"
                )
            identity = _materialized_windows_handle_identity(native_handle)
            if identity != expected_identity:
                raise RegimeCoverageInputError(
                    "canonical dataset root changed before handle acquisition"
                )
        except BaseException:
            _materialized_close_windows_handle(native_handle)
            raise
        return _DatasetRootLock(
            root=absolute_root,
            identity=identity,
            windows_handle=native_handle,
        )
    if os.name == "posix":  # pragma: no cover - POSIX adapter
        flags = os.O_RDONLY | getattr(os, "O_DIRECTORY", 0) | getattr(os, "O_NOFOLLOW", 0)
        try:
            descriptor = os.open(absolute_root, flags)
            status = os.fstat(descriptor)
        except OSError as exc:
            if "descriptor" in locals():
                with suppress(OSError):
                    os.close(descriptor)
            raise RegimeCoverageInputError(f"cannot anchor canonical dataset root: {exc}") from exc
        if not stat.S_ISDIR(status.st_mode):
            os.close(descriptor)
            raise RegimeCoverageInputError("canonical dataset root is not a directory")
        if (status.st_dev, status.st_ino) != expected_identity:
            os.close(descriptor)
            raise RegimeCoverageInputError(
                "canonical dataset root changed before handle acquisition"
            )
        return _DatasetRootLock(
            root=absolute_root,
            identity=(status.st_dev, status.st_ino),
            posix_fd=descriptor,
        )
    raise RegimeCoverageInputError("anchored dataset access is unsupported")


def _open_windows_relative_directory(  # pragma: no cover - Windows adapter
    directory_handle: int, name: str
) -> int:
    import ctypes

    class UnicodeString(ctypes.Structure):
        _fields_ = (
            ("length", ctypes.c_ushort),
            ("maximum_length", ctypes.c_ushort),
            ("buffer", ctypes.c_wchar_p),
        )

    class ObjectAttributes(ctypes.Structure):
        _fields_ = (
            ("length", ctypes.c_ulong),
            ("root_directory", ctypes.c_void_p),
            ("object_name", ctypes.POINTER(UnicodeString)),
            ("attributes", ctypes.c_ulong),
            ("security_descriptor", ctypes.c_void_p),
            ("security_quality_of_service", ctypes.c_void_p),
        )

    class IoStatusBlock(ctypes.Structure):
        _fields_ = (("status", ctypes.c_void_p), ("information", ctypes.c_size_t))

    if (
        ctypes.sizeof(ctypes.c_void_p) != 8
        or ctypes.sizeof(UnicodeString) != 16
        or ctypes.sizeof(ObjectAttributes) != 48
        or ctypes.sizeof(IoStatusBlock) != 16
    ):
        raise RegimeCoverageInputError("unsupported Windows native dataset-open ABI")
    encoded_length = len(name.encode("utf-16-le"))
    name_buffer = ctypes.create_unicode_buffer(name)
    unicode_name = UnicodeString(
        encoded_length,
        encoded_length + 2,
        ctypes.cast(name_buffer, ctypes.c_wchar_p),
    )
    object_attributes = ObjectAttributes(
        ctypes.sizeof(ObjectAttributes),
        ctypes.c_void_p(directory_handle),
        ctypes.pointer(unicode_name),
        0x00000040,
        None,
        None,
    )
    io_status = IoStatusBlock()
    file_handle = ctypes.c_void_p()
    ntdll = _windows_library("ntdll")
    nt_create_file = ntdll.NtCreateFile
    nt_create_file.argtypes = (
        ctypes.POINTER(ctypes.c_void_p),
        ctypes.c_uint32,
        ctypes.POINTER(ObjectAttributes),
        ctypes.POINTER(IoStatusBlock),
        ctypes.c_void_p,
        ctypes.c_uint32,
        ctypes.c_uint32,
        ctypes.c_uint32,
        ctypes.c_uint32,
        ctypes.c_void_p,
        ctypes.c_uint32,
    )
    nt_create_file.restype = ctypes.c_long
    status = nt_create_file(
        ctypes.byref(file_handle),
        0x00000080 | 0x00100000,
        ctypes.byref(object_attributes),
        ctypes.byref(io_status),
        None,
        0x00000080,
        0x00000001,
        1,
        0x00000001 | 0x00000020 | 0x00200000,
        None,
        0,
    )
    if status < 0 or file_handle.value is None:
        rtl_status_to_error = ntdll.RtlNtStatusToDosError
        rtl_status_to_error.argtypes = (ctypes.c_long,)
        rtl_status_to_error.restype = ctypes.c_ulong
        error_number = int(rtl_status_to_error(status))
        raise OSError(error_number, _windows_error_message(error_number), name)
    native_handle = int(file_handle.value)
    try:
        attributes = _materialized_windows_handle_attributes(native_handle)
        if attributes & 0x00000400 or not attributes & 0x00000010:
            raise RegimeCoverageInputError(
                "manifested dataset directory is a reparse point or non-directory"
            )
    except BaseException:
        _materialized_close_windows_handle(native_handle)
        raise
    return native_handle


def _validated_relative_parts(relative: str) -> tuple[str, ...]:
    candidate = PurePosixPath(relative)
    if (
        candidate.is_absolute()
        or candidate.as_posix() != relative
        or not candidate.parts
        or any(part in {"", ".", ".."} for part in candidate.parts)
        or "\\" in relative
    ):
        raise RegimeCoverageInputError("dataset manifest contains an escaping tick path")
    return candidate.parts


@contextmanager
def _open_anchored_dataset_payload(
    lock: _DatasetRootLock, relative: str
) -> Iterator[tuple[BinaryIO, _FileState]]:
    """Traverse below the anchored root without following a directory or file link."""

    parts = _validated_relative_parts(relative)
    _after_source_path_verification_for_test(lock, relative)
    opened_directories: list[int] = []
    descriptor: int | None = None
    try:
        if lock.windows_handle is not None:  # pragma: no cover - Windows adapter
            parent_handle = lock.windows_handle
            for part in parts[:-1]:
                parent_handle = _open_windows_relative_directory(parent_handle, part)
                opened_directories.append(parent_handle)
            descriptor = _materialized_open_windows_relative_payload(parent_handle, parts[-1])
        elif lock.posix_fd is not None:  # pragma: no cover - POSIX adapter
            parent_descriptor = lock.posix_fd
            directory_flags = (
                os.O_RDONLY | getattr(os, "O_DIRECTORY", 0) | getattr(os, "O_NOFOLLOW", 0)
            )
            for part in parts[:-1]:
                parent_descriptor = os.open(part, directory_flags, dir_fd=parent_descriptor)
                directory_status = os.fstat(parent_descriptor)
                if not stat.S_ISDIR(directory_status.st_mode):
                    raise RegimeCoverageInputError(
                        "manifested dataset path contains a non-directory"
                    )
                opened_directories.append(parent_descriptor)
            descriptor = os.open(
                parts[-1],
                os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0),
                dir_fd=parent_descriptor,
            )
        else:  # pragma: no cover - closed or impossible lock
            raise RegimeCoverageInputError("anchored dataset root is unavailable")
        status = os.fstat(descriptor)
        if not stat.S_ISREG(status.st_mode):
            raise RegimeCoverageInputError("manifested dataset payload is not a regular file")
        before = _file_state(status)
        with os.fdopen(descriptor, "rb") as stream:
            descriptor = None
            yield cast(BinaryIO, stream), before
            after = _file_state(os.fstat(stream.fileno()))
            if after != before:
                raise RegimeCoverageInputError(
                    f"manifested dataset payload changed while open: {relative}"
                )
    finally:
        if descriptor is not None:
            with suppress(OSError):
                os.close(descriptor)
        for directory in reversed(opened_directories):
            if lock.windows_handle is not None:  # pragma: no cover - Windows adapter
                _materialized_close_windows_handle(directory)
            else:  # pragma: no cover - POSIX adapter
                with suppress(OSError):
                    os.close(directory)


def _read_anchored_dataset_bytes(
    lock: _DatasetRootLock, relative: str
) -> tuple[bytes, str, _FileState]:
    try:
        with _open_anchored_dataset_payload(lock, relative) as (stream, state):
            payload = stream.read()
    except (OSError, DukascopyMaterializationInputError) as exc:
        raise RegimeCoverageInputError(f"cannot read anchored dataset payload: {relative}") from exc
    if len(payload) != state.size:
        raise RegimeCoverageInputError(f"dataset payload size changed while read: {relative}")
    return payload, hashlib.sha256(payload).hexdigest(), state


def _read_stable_bytes(path: Path) -> tuple[bytes, str, _FileState]:
    parent_lock = _acquire_dataset_root_lock(path.parent)
    try:
        return _read_anchored_dataset_bytes(parent_lock, path.name)
    finally:
        _close_dataset_root_lock(parent_lock)


def _stable_manifested_file_sha256(lock: _DatasetRootLock, relative: str) -> tuple[str, _FileState]:
    try:
        with _open_anchored_dataset_payload(lock, relative) as (stream, before):
            hasher = hashlib.sha256()
            while chunk := stream.read(1024 * 1024):
                hasher.update(chunk)
            digest = hasher.hexdigest()
    except (OSError, DukascopyMaterializationInputError) as exc:
        raise RegimeCoverageInputError(
            f"cannot hash anchored regime-review input: {relative}"
        ) from exc
    return digest, before


def _parse_decimal(value: str, label: str) -> Decimal:
    try:
        parsed = Decimal(value)
    except InvalidOperation as exc:
        raise RegimeCoverageInputError(f"tick {label} is not a decimal") from exc
    if not parsed.is_finite():
        raise RegimeCoverageInputError(f"tick {label} must be finite")
    return parsed


def _parse_event_time(value: str) -> datetime:
    if len(value) != 24 or not value.endswith("Z") or value[19] != ".":
        raise RegimeCoverageInputError("tick event time is not canonical UTC milliseconds")
    try:
        return datetime.fromisoformat(value[:-1] + "+00:00").astimezone(UTC)
    except ValueError as exc:
        raise RegimeCoverageInputError("tick event time is invalid") from exc


def _finish_day(accumulator: _DailyAccumulator) -> RegimeDailyObservationV1:
    count = Decimal(accumulator.tick_count)
    range_bps = (accumulator.high_mid - accumulator.low_mid) / accumulator.open_mid * TEN_THOUSAND
    absolute_return = (
        abs(accumulator.close_mid - accumulator.open_mid) / accumulator.open_mid * TEN_THOUSAND
    )
    efficiency = Decimal(0)
    if accumulator.high_mid > accumulator.low_mid:
        efficiency = abs(accumulator.close_mid - accumulator.open_mid) / (
            accumulator.high_mid - accumulator.low_mid
        )
    mean_volume = accumulator.min_quote_volume_sum / count
    bucket_from = datetime.combine(accumulator.bucket_date, time.min, tzinfo=UTC)
    return RegimeDailyObservationV1(
        bucket_date=accumulator.bucket_date,
        bucket_from_utc=bucket_from,
        bucket_to_exclusive_utc=bucket_from + timedelta(days=1),
        first_event_time=accumulator.first_event_time,
        last_event_time=accumulator.last_event_time,
        source_partition_indices=tuple(sorted(accumulator.source_partition_indices)),
        tick_count=accumulator.tick_count,
        observed_duration_seconds=Decimal(
            str((accumulator.last_event_time - accumulator.first_event_time).total_seconds())
        ),
        open_mid=accumulator.open_mid,
        close_mid=accumulator.close_mid,
        high_mid=accumulator.high_mid,
        low_mid=accumulator.low_mid,
        mean_spread_bps=accumulator.spread_sum_bps / count,
        maximum_spread_bps=accumulator.maximum_spread_bps,
        mean_min_quote_volume=mean_volume,
        quote_activity=mean_volume * count,
        range_bps=range_bps,
        absolute_return_bps=absolute_return,
        trend_efficiency=efficiency,
    )


def _read_daily_observations_under_lock(
    root_lock: _DatasetRootLock, manifest: DukascopyMaterializedDatasetManifestV1
) -> tuple[RegimeDailyObservationV1, ...]:
    observations: list[RegimeDailyObservationV1] = []
    accumulator: _DailyAccumulator | None = None
    previous_event_time: datetime | None = None
    callback_count = 0
    for partition in manifest.partitions:
        if partition.partition_index >= EXPECTED_INCLUDED_PARTITIONS:
            raise RegimeCoverageInputError("sealed-holdout partition entered regime review")
        partition_count = 0
        try:
            with _open_anchored_dataset_payload(root_lock, partition.ticks_path) as (
                raw_stream,
                before,
            ):
                if before.size != partition.ticks_size_bytes:
                    raise RegimeCoverageInputError(f"tick size changed: {partition.partition_id}")
                hasher = hashlib.sha256()
                while chunk := raw_stream.read(1024 * 1024):
                    hasher.update(chunk)
                digest = hasher.hexdigest()
                if digest != partition.ticks_sha256:
                    raise RegimeCoverageInputError(f"tick hash changed: {partition.partition_id}")
                raw_stream.seek(0)
                compressed = gzip.GzipFile(fileobj=raw_stream, mode="rb")
                with io.TextIOWrapper(compressed, encoding="utf-8", newline="") as stream:
                    reader = csv.reader(stream)
                    if tuple(next(reader, ())) != EXPECTED_HEADER:
                        raise RegimeCoverageInputError(
                            f"tick header changed: {partition.partition_id}"
                        )
                    for row in reader:
                        if len(row) != len(EXPECTED_HEADER):
                            raise RegimeCoverageInputError(
                                f"tick row shape changed: {partition.partition_id}"
                            )
                        event_time = _parse_event_time(row[2])
                        if (
                            not partition.requested_from_utc
                            <= event_time
                            < partition.requested_to_exclusive_utc
                        ):
                            raise RegimeCoverageInputError(
                                f"tick crossed partition boundary: {partition.partition_id}"
                            )
                        if event_time >= HOLDOUT_FROM_UTC:
                            raise RegimeCoverageInputError(
                                "sealed-holdout row entered regime review"
                            )
                        if previous_event_time is not None and event_time < previous_event_time:
                            raise RegimeCoverageInputError(
                                "tick chronology regressed across canonical history"
                            )
                        if row[3] != "EUR/USD":
                            raise RegimeCoverageInputError("tick instrument changed")
                        bid = _parse_decimal(row[4], "bid")
                        ask = _parse_decimal(row[5], "ask")
                        bid_volume = _parse_decimal(row[6], "bid volume")
                        ask_volume = _parse_decimal(row[7], "ask volume")
                        if bid <= 0 or ask < bid or bid_volume <= 0 or ask_volume <= 0:
                            raise RegimeCoverageInputError("tick price or volume invariant failed")
                        mid = (bid + ask) / Decimal(2)
                        spread_bps = (ask - bid) / mid * TEN_THOUSAND
                        tick_day = event_time.date()
                        if accumulator is None or tick_day != accumulator.bucket_date:
                            if accumulator is not None:
                                observations.append(_finish_day(accumulator))
                            accumulator = _DailyAccumulator(
                                bucket_date=tick_day,
                                first_event_time=event_time,
                                last_event_time=event_time,
                                source_partition_indices={partition.partition_index},
                                tick_count=1,
                                open_mid=mid,
                                close_mid=mid,
                                high_mid=mid,
                                low_mid=mid,
                                spread_sum_bps=spread_bps,
                                maximum_spread_bps=spread_bps,
                                min_quote_volume_sum=min(bid_volume, ask_volume),
                            )
                        else:
                            accumulator.last_event_time = event_time
                            accumulator.source_partition_indices.add(partition.partition_index)
                            accumulator.tick_count += 1
                            accumulator.close_mid = mid
                            accumulator.high_mid = max(accumulator.high_mid, mid)
                            accumulator.low_mid = min(accumulator.low_mid, mid)
                            accumulator.spread_sum_bps += spread_bps
                            accumulator.maximum_spread_bps = max(
                                accumulator.maximum_spread_bps, spread_bps
                            )
                            accumulator.min_quote_volume_sum += min(bid_volume, ask_volume)
                        partition_count += 1
                        callback_count += 1
                        previous_event_time = event_time
                after = _file_state(os.fstat(raw_stream.fileno()))
                if after != before:
                    raise RegimeCoverageInputError(
                        f"tick changed while it was reviewed: {partition.partition_id}"
                    )
        except (
            OSError,
            EOFError,
            UnicodeError,
            csv.Error,
            DukascopyMaterializationInputError,
        ) as exc:
            raise RegimeCoverageInputError(
                f"cannot read canonical ticks for {partition.partition_id}: {type(exc).__name__}"
            ) from exc
        if partition_count != partition.derived_callback_count:
            raise RegimeCoverageInputError(
                f"partition callback count changed: {partition.partition_id}"
            )
    if accumulator is not None:
        observations.append(_finish_day(accumulator))
    if callback_count != manifest.derived_callback_count:
        raise RegimeCoverageInputError("canonical callback total changed during regime review")
    return tuple(observations)


def _read_daily_observations(
    dataset_directory: Path,
    manifest: DukascopyMaterializedDatasetManifestV1,
    *,
    _root_lock: _DatasetRootLock | None = None,
) -> tuple[RegimeDailyObservationV1, ...]:
    owns_lock = _root_lock is None
    root_lock = _root_lock or _acquire_dataset_root_lock(dataset_directory)
    try:
        return _read_daily_observations_under_lock(root_lock, manifest)
    finally:
        if owns_lock:
            _close_dataset_root_lock(root_lock)


def _load_evidence_under_lock(
    root_lock: _DatasetRootLock,
    validation_report_path: Path,
    pins: _EvidencePins,
) -> tuple[
    DukascopyMaterializedDatasetManifestV1,
    DukascopyMaterializedDatasetValidationReportV1,
    str,
    str,
]:
    manifest_payload, manifest_sha256, _ = _read_anchored_dataset_bytes(
        root_lock, "dataset-manifest.json"
    )
    validation_payload, validation_sha256, _ = _read_stable_bytes(validation_report_path)
    if validation_sha256 != pins.validation_report_sha256:
        raise RegimeCoverageInputError("independent validation report hash changed")
    try:
        manifest = DukascopyMaterializedDatasetManifestV1.model_validate_json(manifest_payload)
        validation = DukascopyMaterializedDatasetValidationReportV1.model_validate_json(
            validation_payload
        )
    except ValidationError as exc:
        raise RegimeCoverageInputError(f"invalid canonical review evidence: {exc}") from exc
    if validation.dataset_manifest_sha256 != manifest_sha256:
        raise RegimeCoverageInputError("validation report binds a different dataset manifest")
    if validation.dataset_contract_sha256 != manifest.dataset_contract_sha256:
        raise RegimeCoverageInputError("validation report binds a different dataset contract")
    if not validation.validation_passed or validation.findings:
        raise RegimeCoverageInputError("independent canonical validation did not pass cleanly")
    if validation.raw_evidence_read or validation.holdout_payload_read:
        raise RegimeCoverageInputError("validation report crossed an evidence boundary")
    quarantine = manifest.quarantine_transform
    if (
        quarantine.partition_id != pins.quarantine_partition_id
        or quarantine.quarantine_from_utc != pins.quarantine_from_utc
        or quarantine.quarantine_to_exclusive_utc != pins.quarantine_to_exclusive_utc
        or quarantine.excluded_row_count != pins.quarantined_row_count
    ):
        raise RegimeCoverageInputError("canonical quarantine identity changed")
    if (
        len(manifest.partitions) != EXPECTED_INCLUDED_PARTITIONS
        or manifest.sealed_holdout_partition_count != EXPECTED_HOLDOUT_PARTITIONS
        or manifest.derived_callback_count != pins.derived_callback_count
        or validation.validated_callback_count != pins.derived_callback_count
        or validation.quarantined_row_count != pins.quarantined_row_count
    ):
        raise RegimeCoverageInputError("canonical materialization totals changed")
    return manifest, validation, manifest_sha256, validation_sha256


def _load_evidence(
    dataset_directory: Path,
    validation_report_path: Path,
    pins: _EvidencePins,
    *,
    _root_lock: _DatasetRootLock | None = None,
) -> tuple[
    DukascopyMaterializedDatasetManifestV1,
    DukascopyMaterializedDatasetValidationReportV1,
    str,
    str,
]:
    owns_lock = _root_lock is None
    root_lock = _root_lock or _acquire_dataset_root_lock(dataset_directory)
    try:
        return _load_evidence_under_lock(root_lock, validation_report_path, pins)
    finally:
        if owns_lock:
            _close_dataset_root_lock(root_lock)


def _verify_repository(repository_root: Path, expected_commit: str) -> str:
    if len(expected_commit) != 40 or any(
        item not in "0123456789abcdef" for item in expected_commit
    ):
        raise RegimeCoverageInputError("expected repository commit must be a lowercase SHA-1")
    try:
        root = repository_root.resolve(strict=True)
        expected_code_path = root / "src" / "kairos" / "research" / "regime_coverage.py"
        if Path(__file__).resolve(strict=True) != expected_code_path.resolve(strict=True):
            raise RegimeCoverageInputError(
                "running regime-review code is outside the requested repository"
            )
        environment = {
            key: value for key, value in os.environ.items() if not key.upper().startswith("GIT_")
        }
        environment["GIT_OPTIONAL_LOCKS"] = "0"

        def git(*arguments: str) -> str:
            return subprocess.run(
                ["git", "-C", str(root), *arguments],
                check=True,
                capture_output=True,
                text=True,
                env=environment,
            ).stdout

        top_level = Path(git("rev-parse", "--show-toplevel").strip()).resolve(strict=True)
        head = git("rev-parse", "HEAD").strip()
        status = git("status", "--porcelain", "--untracked-files=all")
        index_flags = git("ls-files", "-t", "-v", "--full-name")
        tracked_code = git(
            "ls-files", "--error-unmatch", "src/kairos/research/regime_coverage.py"
        ).strip()
        tracked_policy = git(
            "ls-files",
            "--error-unmatch",
            REGIME_COVERAGE_POLICY_RELATIVE_PATH.as_posix(),
        ).strip()
    except RegimeCoverageInputError:
        raise
    except (OSError, subprocess.CalledProcessError) as exc:
        raise RegimeCoverageInputError("cannot verify repository identity") from exc
    if top_level != root:
        raise RegimeCoverageInputError("repository root differs from Git top-level")
    if tracked_code != "src/kairos/research/regime_coverage.py":
        raise RegimeCoverageInputError(
            "running regime-review code is not tracked at its pinned path"
        )
    if tracked_policy != REGIME_COVERAGE_POLICY_RELATIVE_PATH.as_posix():
        raise RegimeCoverageInputError(
            "frozen regime-review policy is not tracked at its pinned path"
        )
    if head != expected_commit:
        raise RegimeCoverageInputError("repository HEAD differs from the reviewed commit")
    if status:
        raise RegimeCoverageInputError("repository must be clean for a production regime review")
    if any(line and (line[0] == "S" or line[0].islower()) for line in index_flags.splitlines()):
        raise RegimeCoverageInputError(
            "repository uses skip-worktree or assume-unchanged index flags"
        )
    return head


def _load_frozen_policy(repository_root: Path) -> tuple[RegimeCoveragePolicyV1, str]:
    policy_path = repository_root / REGIME_COVERAGE_POLICY_RELATIVE_PATH
    policy_payload, file_sha256, _ = _read_stable_bytes(policy_path)
    if file_sha256 != FROZEN_REGIME_COVERAGE_POLICY_FILE_SHA256:
        raise RegimeCoverageInputError("regime coverage policy file hash changed")
    try:
        policy = RegimeCoveragePolicyV1.model_validate_json(policy_payload)
    except ValidationError as exc:
        raise RegimeCoverageInputError(f"invalid frozen regime coverage policy: {exc}") from exc
    if policy.policy_sha256 != FROZEN_REGIME_COVERAGE_POLICY_SHA256:
        raise RegimeCoverageInputError("regime coverage policy contract hash changed")
    return policy, file_sha256


def _review_with_pins(
    *,
    dataset_directory: Path,
    validation_report_path: Path,
    repository_commit: str,
    pins: _EvidencePins,
    policy: RegimeCoveragePolicyV1 | None = None,
    policy_file_sha256: str = FROZEN_REGIME_COVERAGE_POLICY_FILE_SHA256,
    _root_lock: _DatasetRootLock | None = None,
) -> DukascopyRegimeCoverageReportV1:
    owns_lock = _root_lock is None
    root_lock = _root_lock or _acquire_dataset_root_lock(dataset_directory)
    try:
        manifest, _, manifest_sha256, validation_sha256 = _load_evidence(
            dataset_directory,
            validation_report_path,
            pins,
            _root_lock=root_lock,
        )
        observations = _read_daily_observations(dataset_directory, manifest, _root_lock=root_lock)
    finally:
        if owns_lock:
            _close_dataset_root_lock(root_lock)
    return build_regime_coverage_report(
        observations=observations,
        dataset_manifest_file_sha256=manifest_sha256,
        dataset_contract_sha256=manifest.dataset_contract_sha256,
        validation_report_file_sha256=validation_sha256,
        repository_commit=repository_commit,
        policy_file_sha256=policy_file_sha256,
        policy=policy,
    )


def review_dukascopy_regime_coverage(  # pragma: no cover - approved-host production path
    *,
    dataset_directory: Path,
    validation_report_path: Path,
    repository_root: Path,
    expected_repository_commit: str,
) -> DukascopyRegimeCoverageReportV1:
    """Review only canonical pre-holdout ticks under frozen production evidence pins."""

    if os.name != "nt":
        raise RegimeCoverageInputError("production regime review is supported only on Windows")
    if os.path.normcase(str(dataset_directory.resolve(strict=False))) != os.path.normcase(
        str(Path(APPROVED_DERIVED_DATASET_DIRECTORY).resolve(strict=False))
    ):
        raise RegimeCoverageInputError("dataset path differs from the approved canonical path")
    if os.path.normcase(str(validation_report_path.resolve(strict=False))) != os.path.normcase(
        str(Path(APPROVED_VALIDATION_REPORT_PATH).resolve(strict=False))
    ):
        raise RegimeCoverageInputError("validation path differs from the approved evidence path")
    repository_commit = _verify_repository(repository_root, expected_repository_commit)
    policy, policy_file_sha256 = _load_frozen_policy(repository_root)
    return _review_with_pins(
        dataset_directory=dataset_directory,
        validation_report_path=validation_report_path,
        repository_commit=repository_commit,
        pins=_EvidencePins(),
        policy=policy,
        policy_file_sha256=policy_file_sha256,
    )


def _directory_identity(path: Path) -> tuple[int, int]:
    status = path.stat()
    return status.st_dev, status.st_ino


def _close_report_parent_lock(lock: _ReportParentLock) -> None:
    if lock.closed:
        return
    if lock.windows_handle is not None:  # pragma: no cover - platform adapter
        import ctypes

        kernel32 = _windows_library("kernel32")
        kernel32.CloseHandle(ctypes.c_void_p(lock.windows_handle))
    elif lock.posix_fd is not None:  # pragma: no cover - platform adapter
        with suppress(OSError):
            os.close(lock.posix_fd)
    lock.closed = True


def _acquire_report_parent_lock(destination: Path) -> _ReportParentLock:
    parent = destination.parent
    _reject_link_ancestors(parent)
    if not parent.is_dir() or _is_link_or_junction(parent):
        raise RegimeCoverageInputError("regime report parent must be a native existing directory")
    resolved_parent = parent.resolve(strict=True)
    expected_identity = _directory_identity(resolved_parent)
    if os.name == "nt":  # pragma: no cover - platform adapter
        import ctypes

        kernel32 = _windows_library("kernel32")
        create_file = kernel32.CreateFileW
        create_file.argtypes = (
            ctypes.c_wchar_p,
            ctypes.c_uint32,
            ctypes.c_uint32,
            ctypes.c_void_p,
            ctypes.c_uint32,
            ctypes.c_uint32,
            ctypes.c_void_p,
        )
        create_file.restype = ctypes.c_void_p
        handle = create_file(
            str(resolved_parent),
            0x0080,
            0x00000001 | 0x00000002,
            None,
            3,
            0x02000000 | 0x00200000,
            None,
        )
        invalid_handle = ctypes.c_void_p(-1).value
        if handle in (None, invalid_handle):
            error_number = _windows_last_error()
            raise RegimeCoverageInputError(
                "cannot lock regime report parent: " + _windows_error_message(error_number)
            )
        lock = _ReportParentLock(
            resolved_parent=resolved_parent,
            identity=expected_identity,
            windows_handle=int(handle),
        )
    elif os.name == "posix":  # pragma: no cover - platform adapter
        flags = os.O_RDONLY | getattr(os, "O_DIRECTORY", 0) | getattr(os, "O_NOFOLLOW", 0)
        try:
            descriptor = os.open(resolved_parent, flags)
        except OSError as exc:
            raise RegimeCoverageInputError(f"cannot lock regime report parent: {exc}") from exc
        lock = _ReportParentLock(
            resolved_parent=resolved_parent,
            identity=expected_identity,
            posix_fd=descriptor,
        )
    else:  # pragma: no cover - unsupported platform
        raise RegimeCoverageInputError("regime report parent locking is unsupported")
    try:
        if lock.windows_handle is not None:  # pragma: no cover - Windows adapter
            attributes = _materialized_windows_handle_attributes(lock.windows_handle)
            if attributes & 0x00000400 or not attributes & 0x00000010:
                raise RegimeCoverageInputError(
                    "regime report parent handle is not a native directory"
                )
            locked_identity = _materialized_windows_handle_identity(lock.windows_handle)
        elif lock.posix_fd is not None:
            locked_status = os.fstat(lock.posix_fd)
            locked_identity = (
                locked_status.st_dev,
                locked_status.st_ino,
            )
        else:  # pragma: no cover - impossible after supported lock
            raise RegimeCoverageInputError("regime report parent lock is unavailable")
        if locked_identity != expected_identity:
            raise RegimeCoverageInputError("regime report parent changed before locking")
    except BaseException:
        _close_report_parent_lock(lock)
        raise
    return lock


def _open_windows_relative_report(  # pragma: no cover - Windows adapter
    directory_handle: int, filename: str
) -> int:
    import ctypes

    class UnicodeString(ctypes.Structure):
        _fields_ = (
            ("length", ctypes.c_ushort),
            ("maximum_length", ctypes.c_ushort),
            ("buffer", ctypes.c_wchar_p),
        )

    class ObjectAttributes(ctypes.Structure):
        _fields_ = (
            ("length", ctypes.c_ulong),
            ("root_directory", ctypes.c_void_p),
            ("object_name", ctypes.POINTER(UnicodeString)),
            ("attributes", ctypes.c_ulong),
            ("security_descriptor", ctypes.c_void_p),
            ("security_quality_of_service", ctypes.c_void_p),
        )

    class IoStatusBlock(ctypes.Structure):
        _fields_ = (("status", ctypes.c_void_p), ("information", ctypes.c_size_t))

    if (
        ctypes.sizeof(ctypes.c_void_p) != 8
        or ctypes.sizeof(UnicodeString) != 16
        or ctypes.sizeof(ObjectAttributes) != 48
        or ctypes.sizeof(IoStatusBlock) != 16
    ):
        raise RegimeCoverageInputError("unsupported Windows native regime-report ABI")
    if PurePosixPath(filename).name != filename or "\\" in filename:
        raise RegimeCoverageInputError("unsafe regime report filename")
    encoded_length = len(filename.encode("utf-16-le"))
    filename_buffer = ctypes.create_unicode_buffer(filename)
    unicode_name = UnicodeString(
        encoded_length,
        encoded_length + 2,
        ctypes.cast(filename_buffer, ctypes.c_wchar_p),
    )
    object_attributes = ObjectAttributes(
        ctypes.sizeof(ObjectAttributes),
        ctypes.c_void_p(directory_handle),
        ctypes.pointer(unicode_name),
        0x00000040,
        None,
        None,
    )
    io_status = IoStatusBlock()
    file_handle = ctypes.c_void_p()
    ntdll = _windows_library("ntdll")
    nt_create_file = ntdll.NtCreateFile
    nt_create_file.argtypes = (
        ctypes.POINTER(ctypes.c_void_p),
        ctypes.c_uint32,
        ctypes.POINTER(ObjectAttributes),
        ctypes.POINTER(IoStatusBlock),
        ctypes.c_void_p,
        ctypes.c_uint32,
        ctypes.c_uint32,
        ctypes.c_uint32,
        ctypes.c_uint32,
        ctypes.c_void_p,
        ctypes.c_uint32,
    )
    nt_create_file.restype = ctypes.c_long
    status = nt_create_file(
        ctypes.byref(file_handle),
        0x00000001 | 0x00000002 | 0x00000080 | 0x00100000,
        ctypes.byref(object_attributes),
        ctypes.byref(io_status),
        None,
        0x00000080,
        0,
        2,
        0x00000040 | 0x00000020 | 0x00200000,
        None,
        0,
    )
    if status < 0 or file_handle.value is None:
        rtl_status_to_error = ntdll.RtlNtStatusToDosError
        rtl_status_to_error.argtypes = (ctypes.c_long,)
        rtl_status_to_error.restype = ctypes.c_ulong
        error_number = int(rtl_status_to_error(status))
        raise OSError(error_number, _windows_error_message(error_number), filename)
    native_handle = int(file_handle.value)
    try:
        return _windows_open_osfhandle(native_handle, os.O_RDWR)
    except BaseException:
        kernel32 = _windows_library("kernel32")
        kernel32.CloseHandle(ctypes.c_void_p(native_handle))
        raise


def _write_exact_report_payload(stream: BinaryIO, payload: bytes) -> None:
    written = stream.write(payload)
    if written != len(payload):
        raise RegimeCoverageInputError("regime report publication produced a short write")


def _write_report_under_lock(
    destination: Path,
    payload: bytes,
    lock: _ReportParentLock,
    *,
    before_create: Callable[[], None] | None = None,
    after_persist: Callable[[], None] | None = None,
) -> tuple[str, _FileState]:
    payload_sha256 = hashlib.sha256(payload).hexdigest()
    descriptor: int | None = None
    try:
        if before_create is not None:
            before_create()
        if lock.posix_fd is not None:  # pragma: no cover - platform adapter
            flags = os.O_RDWR | os.O_CREAT | os.O_EXCL | getattr(os, "O_NOFOLLOW", 0)
            descriptor = os.open(
                destination.name,
                flags,
                0o600,
                dir_fd=lock.posix_fd,
            )
        elif lock.windows_handle is not None:  # pragma: no cover - platform adapter
            descriptor = _open_windows_relative_report(lock.windows_handle, destination.name)
        else:  # pragma: no cover - impossible after supported lock
            raise RegimeCoverageInputError("locked regime report parent is unavailable")
        with os.fdopen(descriptor, "w+b") as stream:
            descriptor = None
            _write_exact_report_payload(cast(BinaryIO, stream), payload)
            stream.flush()
            os.fsync(stream.fileno())
            written_state = _file_state(os.fstat(stream.fileno()))
            stream.seek(0)
            persisted_payload = stream.read()
            if (
                persisted_payload != payload
                or hashlib.sha256(persisted_payload).hexdigest() != payload_sha256
            ):
                raise RegimeCoverageInputError(
                    "regime report bytes changed during anchored publication"
                )
            if written_state.size != len(payload):
                raise RegimeCoverageInputError(
                    "regime report size changed during anchored publication"
                )
            _after_report_write_for_test(destination, lock)
            _verify_report_publication_location(destination, lock, written_state)
            stream.seek(0)
            final_payload = stream.read()
            final_state = _file_state(os.fstat(stream.fileno()))
            if final_payload != payload or final_state != written_state:
                raise RegimeCoverageInputError(
                    "regime report changed before its anchored handle closed"
                )
            if after_persist is not None:
                after_persist()
    except OSError as exc:
        raise RegimeCoverageInputError(f"cannot create regime coverage report: {exc}") from exc
    finally:
        if descriptor is not None:
            with suppress(OSError):
                os.close(descriptor)
    return payload_sha256, written_state


def _verify_report_publication_location(
    destination: Path, lock: _ReportParentLock, written_state: _FileState
) -> None:
    try:
        current_parent = destination.parent.resolve(strict=True)
    except (OSError, RuntimeError) as exc:
        raise RegimeCoverageInputError(
            "regime report parent changed during publication; anchored output requires review"
        ) from exc
    if (
        current_parent != lock.resolved_parent
        or _directory_identity(current_parent) != lock.identity
    ):
        raise RegimeCoverageInputError(
            "regime report parent changed during publication; anchored output requires review"
        )
    if _is_link_or_junction(destination):
        raise RegimeCoverageInputError("published regime report became a link or junction")
    try:
        if lock.posix_fd is not None:  # pragma: no cover - POSIX adapter
            status = os.stat(
                destination.name,
                dir_fd=lock.posix_fd,
                follow_symlinks=False,
            )
        else:
            status = destination.stat()
        published_state = _file_state(status)
    except OSError as exc:
        raise RegimeCoverageInputError("cannot verify published regime report identity") from exc
    if (
        published_state.device,
        published_state.inode,
        published_state.size,
    ) != (written_state.device, written_state.inode, written_state.size):
        raise RegimeCoverageInputError("published regime report identity changed after create")


def _after_report_write_for_test(destination: Path, lock: _ReportParentLock) -> None:
    """Private deterministic namespace-swap test seam; production intentionally does nothing."""


def _render_regime_report(report: DukascopyRegimeCoverageReportV1) -> bytes:
    rendered = report.model_dump_json(indent=2, exclude_computed_fields=True) + "\n"
    try:
        provisional = DukascopyRegimeCoverageReportV1.model_validate_json(rendered)
    except ValidationError as exc:  # pragma: no cover - serialization invariant
        raise RegimeCoverageInputError("regime report failed pre-write round-trip") from exc
    if provisional != report or provisional.report_sha256 != report.report_sha256:
        raise RegimeCoverageInputError("regime report changed during deterministic serialization")
    return rendered.encode("utf-8")


def _write_dukascopy_regime_coverage_report(
    path: Path,
    report: DukascopyRegimeCoverageReportV1,
    *,
    dataset_directory: Path,
) -> str:
    """Create one deterministic report outside the immutable canonical dataset."""

    dataset_root = dataset_directory.resolve(strict=True)
    destination = path.resolve(strict=False)
    try:
        destination.relative_to(dataset_root)
    except ValueError:
        pass
    else:
        raise RegimeCoverageInputError("regime report cannot be written inside canonical data")
    payload = _render_regime_report(report)
    lock = _acquire_report_parent_lock(destination)
    try:
        if os.path.lexists(destination):
            raise RegimeCoverageInputError("regime coverage report destination already exists")
        file_sha256, _ = _write_report_under_lock(destination, payload, lock)
        return file_sha256
    finally:
        _close_report_parent_lock(lock)


def _final_production_recheck_under_lock(  # pragma: no cover - approved-host production path
    root_lock: _DatasetRootLock,
    *,
    report: DukascopyRegimeCoverageReportV1,
    dataset_directory: Path,
    validation_report_path: Path,
    repository_root: Path,
    expected_repository_commit: str,
    output_path: Path,
) -> None:
    repository_commit = _verify_repository(repository_root, expected_repository_commit)
    policy, policy_file_sha256 = _load_frozen_policy(repository_root)
    manifest, _, manifest_sha256, validation_sha256 = _load_evidence(
        dataset_directory,
        validation_report_path,
        _EvidencePins(),
        _root_lock=root_lock,
    )
    if (
        repository_commit != report.repository_commit
        or policy_file_sha256 != report.policy_file_sha256
        or policy.policy_sha256 != report.policy_contract_sha256
        or manifest_sha256 != report.dataset_manifest_file_sha256
        or manifest.dataset_contract_sha256 != report.dataset_contract_sha256
        or validation_sha256 != report.validation_report_file_sha256
    ):
        raise RegimeCoverageInputError("review identity changed before report publication")
    _reject_link_ancestors(output_path.parent)
    if not output_path.parent.is_dir() or _is_link_or_junction(output_path.parent):
        raise RegimeCoverageInputError("approved report parent is not a native existing directory")
    if os.path.lexists(output_path):
        raise RegimeCoverageInputError("regime coverage report destination already exists")
    _recheck_manifested_sources(dataset_directory, manifest, _root_lock=root_lock)
    final_repository_commit = _verify_repository(repository_root, expected_repository_commit)
    final_policy, final_policy_file_sha256 = _load_frozen_policy(repository_root)
    final_manifest, _, final_manifest_sha256, final_validation_sha256 = _load_evidence(
        dataset_directory,
        validation_report_path,
        _EvidencePins(),
        _root_lock=root_lock,
    )
    if (
        final_repository_commit != report.repository_commit
        or final_policy_file_sha256 != report.policy_file_sha256
        or final_policy.policy_sha256 != report.policy_contract_sha256
        or final_manifest_sha256 != report.dataset_manifest_file_sha256
        or final_manifest.dataset_contract_sha256 != report.dataset_contract_sha256
        or final_validation_sha256 != report.validation_report_file_sha256
    ):
        raise RegimeCoverageInputError("review identity changed after final source verification")
    _reject_link_ancestors(output_path.parent)
    if not output_path.parent.is_dir() or _is_link_or_junction(output_path.parent):
        raise RegimeCoverageInputError("approved report parent is not a native existing directory")
    if os.path.lexists(output_path):
        raise RegimeCoverageInputError("regime coverage report destination already exists")


def _final_production_recheck(  # pragma: no cover - approved-host production path
    *,
    report: DukascopyRegimeCoverageReportV1,
    dataset_directory: Path,
    validation_report_path: Path,
    repository_root: Path,
    expected_repository_commit: str,
    output_path: Path,
    _root_lock: _DatasetRootLock | None = None,
) -> None:
    owns_lock = _root_lock is None
    root_lock = _root_lock or _acquire_dataset_root_lock(dataset_directory)
    try:
        _final_production_recheck_under_lock(
            root_lock,
            report=report,
            dataset_directory=dataset_directory,
            validation_report_path=validation_report_path,
            repository_root=repository_root,
            expected_repository_commit=expected_repository_commit,
            output_path=output_path,
        )
    finally:
        if owns_lock:
            _close_dataset_root_lock(root_lock)


def _recheck_manifested_sources(
    dataset_directory: Path,
    manifest: DukascopyMaterializedDatasetManifestV1,
    *,
    _root_lock: _DatasetRootLock | None = None,
) -> None:
    owns_lock = _root_lock is None
    root_lock = _root_lock or _acquire_dataset_root_lock(dataset_directory)
    try:
        for partition in manifest.partitions:
            digest, state = _stable_manifested_file_sha256(root_lock, partition.ticks_path)
            if state.size != partition.ticks_size_bytes or digest != partition.ticks_sha256:
                raise RegimeCoverageInputError(
                    f"canonical tick identity changed before publication: {partition.partition_id}"
                )
    finally:
        if owns_lock:
            _close_dataset_root_lock(root_lock)


def run_and_write_dukascopy_regime_coverage(  # pragma: no cover - approved-host production path
    *,
    repository_root: Path,
    expected_repository_commit: str,
) -> tuple[DukascopyRegimeCoverageReportV1, str, Path]:
    """Run the pinned production review and publish once after immediate full rechecks."""

    dataset_directory = Path(APPROVED_DERIVED_DATASET_DIRECTORY)
    validation_report_path = Path(APPROVED_VALIDATION_REPORT_PATH)
    output_path = Path(APPROVED_REGIME_COVERAGE_REPORT_PATH)
    if os.name != "nt":
        raise RegimeCoverageInputError("production regime review is supported only on Windows")
    root_lock = _acquire_dataset_root_lock(dataset_directory)
    try:
        repository_commit = _verify_repository(repository_root, expected_repository_commit)
        policy, policy_file_sha256 = _load_frozen_policy(repository_root)
        report = _review_with_pins(
            dataset_directory=dataset_directory,
            validation_report_path=validation_report_path,
            repository_commit=repository_commit,
            pins=_EvidencePins(),
            policy=policy,
            policy_file_sha256=policy_file_sha256,
            _root_lock=root_lock,
        )
        payload = _render_regime_report(report)
        lock = _acquire_report_parent_lock(output_path)
        try:
            _final_production_recheck(
                report=report,
                dataset_directory=dataset_directory,
                validation_report_path=validation_report_path,
                repository_root=repository_root,
                expected_repository_commit=expected_repository_commit,
                output_path=output_path,
                _root_lock=root_lock,
            )
            output_sha256, _ = _write_report_under_lock(output_path, payload, lock)
        finally:
            _close_report_parent_lock(lock)
    finally:
        _close_dataset_root_lock(root_lock)
    return report, output_sha256, output_path
