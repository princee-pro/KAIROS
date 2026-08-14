"""Partitioned official-JForex acquisition contracts and fail-closed validation."""

from __future__ import annotations

import csv
import gzip
import hashlib
import json
from collections import Counter
from collections.abc import Iterator, Mapping
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from decimal import Decimal, InvalidOperation
from enum import StrEnum
from itertools import pairwise
from pathlib import Path
from typing import Literal
from uuid import UUID

from pydantic import Field, ValidationError, computed_field, model_validator

from kairos.contracts import StrictContract
from kairos.contracts.types import NonEmptyString, UtcDatetime
from kairos.data.dukascopy_jforex import (
    EXPECTED_HEADER,
    DukascopyPilotFindingSeverity,
    DukascopyPilotRevisionStatus,
)
from kairos.data.manifest import sha256_file

EPOCH = datetime(1970, 1, 1, tzinfo=UTC)
MAX_PARTITIONS = 2_000
MAX_FINDING_SAMPLES = 3
PARTITION_ID_PATTERN = r"^p[0-9]{5}_[0-9]{8}_[0-9]{8}$"
TICKS_PATH_PATTERN = r"^partitions/p[0-9]{5}_[0-9]{8}_[0-9]{8}/ticks[.]csv[.]gz$"
MANIFEST_PATH_PATTERN = r"^partitions/p[0-9]{5}_[0-9]{8}_[0-9]{8}/partition-manifest[.]json$"


class DukascopyBatchInputError(ValueError):
    """Raised when a batch-level input cannot be safely opened or parsed."""


class DukascopyBatchFindingCode(StrEnum):
    PLAN_FILE_HASH_MISMATCH = "PLAN_FILE_HASH_MISMATCH"
    PLAN_BATCH_MISMATCH = "PLAN_BATCH_MISMATCH"
    ACQUISITION_PRECEDES_DATA = "ACQUISITION_PRECEDES_DATA"
    INCOMPLETE_BATCH = "INCOMPLETE_BATCH"
    UNKNOWN_VERSION = "UNKNOWN_VERSION"
    UNEXPECTED_PARTITION_ENTRY = "UNEXPECTED_PARTITION_ENTRY"
    PARTITION_SUMMARY_MISSING = "PARTITION_SUMMARY_MISSING"
    PARTITION_MANIFEST_INVALID = "PARTITION_MANIFEST_INVALID"
    PARTITION_MANIFEST_HASH_MISMATCH = "PARTITION_MANIFEST_HASH_MISMATCH"
    PARTITION_MANIFEST_MISMATCH = "PARTITION_MANIFEST_MISMATCH"
    PARTITION_INCOMPLETE = "PARTITION_INCOMPLETE"
    PROGRESS_INTERVAL_MISMATCH = "PROGRESS_INTERVAL_MISMATCH"
    TICKS_FILE_MISSING = "TICKS_FILE_MISSING"
    TICKS_FILE_SIZE_MISMATCH = "TICKS_FILE_SIZE_MISMATCH"
    TICKS_FILE_HASH_MISMATCH = "TICKS_FILE_HASH_MISMATCH"
    GZIP_OR_TEXT_INVALID = "GZIP_OR_TEXT_INVALID"
    HEADER_MISMATCH = "HEADER_MISMATCH"
    EMPTY_PARTITION = "EMPTY_PARTITION"
    ROW_SHAPE_INVALID = "ROW_SHAPE_INVALID"
    CALLBACK_SEQUENCE_INVALID = "CALLBACK_SEQUENCE_INVALID"
    EVENT_TIME_INVALID = "EVENT_TIME_INVALID"
    EVENT_TIME_MISMATCH = "EVENT_TIME_MISMATCH"
    EVENT_TIME_OUT_OF_RANGE = "EVENT_TIME_OUT_OF_RANGE"
    EVENT_TIME_REGRESSION = "EVENT_TIME_REGRESSION"
    INSTRUMENT_MISMATCH = "INSTRUMENT_MISMATCH"
    NUMERIC_VALUE_INVALID = "NUMERIC_VALUE_INVALID"
    NON_POSITIVE_VALUE = "NON_POSITIVE_VALUE"
    CROSSED_QUOTE = "CROSSED_QUOTE"
    PARTITION_COUNT_MISMATCH = "PARTITION_COUNT_MISMATCH"
    PARTITION_EVENT_RANGE_MISMATCH = "PARTITION_EVENT_RANGE_MISMATCH"
    BOUNDARY_ORDER_INVALID = "BOUNDARY_ORDER_INVALID"
    TOTAL_CALLBACK_COUNT_MISMATCH = "TOTAL_CALLBACK_COUNT_MISMATCH"
    BATCH_VALIDATION_FAILED = "BATCH_VALIDATION_FAILED"
    SAME_BATCH_RUN = "SAME_BATCH_RUN"
    PLAN_MISMATCH = "PLAN_MISMATCH"
    QUARANTINE_SCOPE_MISMATCH = "QUARANTINE_SCOPE_MISMATCH"
    SERIALIZATION_CHANGED = "SERIALIZATION_CHANGED"
    HISTORICAL_REVISION_DETECTED = "HISTORICAL_REVISION_DETECTED"
    EVIDENCE_FILE_MISSING = "EVIDENCE_FILE_MISSING"
    EVIDENCE_FILE_SIZE_MISMATCH = "EVIDENCE_FILE_SIZE_MISMATCH"
    EVIDENCE_FILE_HASH_MISMATCH = "EVIDENCE_FILE_HASH_MISMATCH"


class DukascopyEvidenceRole(StrEnum):
    PROVIDER_PERMISSION = "PROVIDER_PERMISSION"
    TERMS_OF_USE = "TERMS_OF_USE"
    HISTORICAL_EXPORT_DOCUMENTATION = "HISTORICAL_EXPORT_DOCUMENTATION"


class DukascopyPartitionPlanV1(StrictContract):
    partition_index: int = Field(ge=0)
    partition_id: str = Field(pattern=PARTITION_ID_PATTERN)
    requested_from_utc: UtcDatetime
    requested_to_exclusive_utc: UtcDatetime
    requested_to_inclusive_utc: UtcDatetime

    @model_validator(mode="after")
    def validate_interval(self) -> DukascopyPartitionPlanV1:
        if self.requested_to_exclusive_utc <= self.requested_from_utc:
            raise ValueError("partition interval must be positive")
        if self.requested_to_inclusive_utc != self.requested_to_exclusive_utc - timedelta(
            milliseconds=1
        ):
            raise ValueError("inclusive partition end must be one millisecond before exclusive end")
        expected_id = (
            f"p{self.partition_index:05d}_"
            f"{self.requested_from_utc:%Y%m%d}_{self.requested_to_exclusive_utc:%Y%m%d}"
        )
        if self.partition_id != expected_id:
            raise ValueError(f"partition_id must be {expected_id}")
        return self


class DukascopyAcquisitionPlanV1(StrictContract):
    schema_version: Literal["dukascopy_jforex_plan.v1"] = "dukascopy_jforex_plan.v1"
    source: Literal["dukascopy-jforex-history"] = "dukascopy-jforex-history"
    instrument: Literal["EUR/USD"] = "EUR/USD"
    interval_semantics: Literal["[from,to)"] = "[from,to)"
    partition_scheme: Literal["FIXED_UTC_DAYS"] = "FIXED_UTC_DAYS"
    partition_days: int = Field(ge=1, le=31)
    compression: Literal["GZIP"] = "GZIP"
    tick_format: Literal["UTF-8 CSV"] = "UTF-8 CSV"
    requested_from_utc: UtcDatetime
    requested_to_exclusive_utc: UtcDatetime
    partitions: tuple[DukascopyPartitionPlanV1, ...] = Field(
        min_length=1,
        max_length=MAX_PARTITIONS,
    )

    @model_validator(mode="after")
    def validate_partition_grid(self) -> DukascopyAcquisitionPlanV1:
        if self.requested_to_exclusive_utc <= self.requested_from_utc:
            raise ValueError("plan interval must be positive")
        for value, name in (
            (self.requested_from_utc, "requested_from_utc"),
            (self.requested_to_exclusive_utc, "requested_to_exclusive_utc"),
        ):
            if value.time() != datetime.min.time():
                raise ValueError(f"{name} must be aligned to 00:00:00.000 UTC")
        expected_duration = timedelta(days=self.partition_days)
        for index, partition in enumerate(self.partitions):
            if partition.partition_index != index:
                raise ValueError("partition indices must be contiguous from zero")
            if partition.requested_to_exclusive_utc - partition.requested_from_utc != (
                expected_duration
            ):
                raise ValueError("every partition must match partition_days exactly")
            if index and self.partitions[index - 1].requested_to_exclusive_utc != (
                partition.requested_from_utc
            ):
                raise ValueError("partition intervals must be exactly adjacent")
        if self.partitions[0].requested_from_utc != self.requested_from_utc:
            raise ValueError("first partition must begin at the plan start")
        if self.partitions[-1].requested_to_exclusive_utc != self.requested_to_exclusive_utc:
            raise ValueError("last partition must end at the plan end")
        return self

    @computed_field  # type: ignore[prop-decorator]
    @property
    def plan_contract_sha256(self) -> str:
        document = self.model_dump(
            mode="json",
            exclude={"plan_contract_sha256"},
            exclude_computed_fields=True,
        )
        encoded = json.dumps(document, sort_keys=True, separators=(",", ":"))
        return hashlib.sha256(encoded.encode("utf-8")).hexdigest()


class DukascopyPartitionManifestV1(StrictContract):
    schema_version: Literal["dukascopy_jforex_partition.v1"]
    source: Literal["dukascopy-jforex-history"]
    instrument: Literal["EUR/USD"]
    batch_run_id: UUID
    plan_file_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    partition_index: int = Field(ge=0)
    partition_id: str = Field(pattern=PARTITION_ID_PATTERN)
    requested_from_utc: UtcDatetime
    requested_to_exclusive_utc: UtcDatetime
    requested_to_inclusive_utc: UtcDatetime
    acquisition_started_utc: UtcDatetime
    acquisition_finished_utc: UtcDatetime
    jforex_version: NonEmptyString
    jforex_api_version: NonEmptyString
    loading_progress_start: int = Field(ge=0)
    loading_progress_end: int = Field(ge=0)
    loading_progress_position: int = Field(ge=0)
    all_data_loaded: bool
    callback_count: int = Field(ge=0)
    first_event_time_utc: UtcDatetime | None
    last_event_time_utc: UtcDatetime | None
    ticks_file: Literal["ticks.csv.gz"]
    ticks_size_bytes: int = Field(ge=0)
    ticks_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    content_encoding: Literal["gzip+utf-8-csv"]
    notes: NonEmptyString

    @model_validator(mode="after")
    def validate_manifest_times(self) -> DukascopyPartitionManifestV1:
        if self.requested_to_inclusive_utc != self.requested_to_exclusive_utc - timedelta(
            milliseconds=1
        ):
            raise ValueError("partition manifest inclusive end is inconsistent")
        if self.acquisition_finished_utc < self.acquisition_started_utc:
            raise ValueError("partition acquisition finish cannot precede start")
        if self.callback_count == 0:
            if self.first_event_time_utc is not None or self.last_event_time_utc is not None:
                raise ValueError("empty partition cannot declare an event range")
        elif self.first_event_time_utc is None or self.last_event_time_utc is None:
            raise ValueError("non-empty partition must declare its event range")
        elif self.last_event_time_utc < self.first_event_time_utc:
            raise ValueError("partition event range is reversed")
        return self


class DukascopyBatchPartitionV1(StrictContract):
    partition_index: int = Field(ge=0)
    partition_id: str = Field(pattern=PARTITION_ID_PATTERN)
    ticks_path: str = Field(pattern=TICKS_PATH_PATTERN)
    manifest_path: str = Field(pattern=MANIFEST_PATH_PATTERN)
    ticks_size_bytes: int = Field(ge=0)
    ticks_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    partition_manifest_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    callback_count: int = Field(ge=0)
    first_event_time_utc: UtcDatetime | None
    last_event_time_utc: UtcDatetime | None
    all_data_loaded: bool


class DukascopyBatchManifestV1(StrictContract):
    schema_version: Literal["dukascopy_jforex_batch.v1"]
    source: Literal["dukascopy-jforex-history"]
    instrument: Literal["EUR/USD"]
    batch_run_id: UUID
    plan_file: Literal["acquisition-plan.json"]
    plan_file_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    requested_from_utc: UtcDatetime
    requested_to_exclusive_utc: UtcDatetime
    partition_days: int = Field(ge=1, le=31)
    compression: Literal["GZIP"]
    acquisition_started_utc: UtcDatetime
    acquisition_finished_utc: UtcDatetime
    jforex_version: NonEmptyString
    jforex_api_version: NonEmptyString
    all_partitions_loaded: bool
    partition_count: int = Field(ge=0, le=MAX_PARTITIONS)
    total_callback_count: int = Field(ge=0)
    partitions: tuple[DukascopyBatchPartitionV1, ...] = Field(max_length=MAX_PARTITIONS)

    @model_validator(mode="after")
    def validate_summary(self) -> DukascopyBatchManifestV1:
        if self.acquisition_finished_utc < self.acquisition_started_utc:
            raise ValueError("batch acquisition finish cannot precede start")
        if self.partition_count != len(self.partitions):
            raise ValueError("partition_count must equal the number of partition summaries")
        if self.total_callback_count != sum(item.callback_count for item in self.partitions):
            raise ValueError("total_callback_count must equal the partition summary total")
        if tuple(item.partition_index for item in self.partitions) != tuple(
            range(len(self.partitions))
        ):
            raise ValueError("batch partition summaries must be ordered from zero")
        if len({item.partition_id for item in self.partitions}) != len(self.partitions):
            raise ValueError("batch partition identifiers must be unique")
        return self


class DukascopyEvidenceFileV1(StrictContract):
    role: DukascopyEvidenceRole
    path: str = Field(pattern=r"^[^/\\]+$")
    size_bytes: int = Field(gt=0)
    sha256: str = Field(pattern=r"^[0-9a-f]{64}$")


class DukascopyEvidenceManifestV1(StrictContract):
    schema_version: Literal["dukascopy_source_evidence.v1"] = "dukascopy_source_evidence.v1"
    provider: Literal["Dukascopy Bank SA"] = "Dukascopy Bank SA"
    captured_at_utc: UtcDatetime
    purpose: Literal["KAIROS_PRIVATE_NON_COMMERCIAL_RESEARCH"] = (
        "KAIROS_PRIVATE_NON_COMMERCIAL_RESEARCH"
    )
    review_boundary: Literal["DOCUMENTS_RECORDED_NOT_LEGAL_OPINION"] = (
        "DOCUMENTS_RECORDED_NOT_LEGAL_OPINION"
    )
    files: tuple[DukascopyEvidenceFileV1, ...] = Field(min_length=3, max_length=3)

    @model_validator(mode="after")
    def validate_roles(self) -> DukascopyEvidenceManifestV1:
        if tuple(item.role for item in self.files) != tuple(DukascopyEvidenceRole):
            raise ValueError("evidence files must contain every role in canonical order")
        if len({item.path.casefold() for item in self.files}) != len(self.files):
            raise ValueError("evidence file paths must be unique")
        return self

    @computed_field  # type: ignore[prop-decorator]
    @property
    def evidence_contract_sha256(self) -> str:
        document = self.model_dump(
            mode="json",
            exclude={"evidence_contract_sha256"},
            exclude_computed_fields=True,
        )
        encoded = json.dumps(document, sort_keys=True, separators=(",", ":"))
        return hashlib.sha256(encoded.encode("utf-8")).hexdigest()


class DukascopyBatchFindingV1(StrictContract):
    code: DukascopyBatchFindingCode
    severity: DukascopyPilotFindingSeverity
    count: int = Field(gt=0)
    sample_messages: tuple[NonEmptyString, ...] = Field(
        min_length=1,
        max_length=MAX_FINDING_SAMPLES,
    )


class DukascopyBatchReportV1(StrictContract):
    schema_version: Literal["dukascopy_jforex_batch_report.v1"] = "dukascopy_jforex_batch_report.v1"
    batch_directory: str
    batch_run_id: UUID
    batch_manifest_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    plan_file_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    plan_contract_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    expected_partition_count: int = Field(gt=0)
    validated_partition_count: int = Field(ge=0)
    total_callback_count: int = Field(ge=0)
    first_event_time_utc: UtcDatetime | None
    last_event_time_utc: UtcDatetime | None
    boundary_pairs_checked: int = Field(ge=0)
    findings: tuple[DukascopyBatchFindingV1, ...]
    performance_research_ready: Literal[False] = False
    performance_research_blockers: tuple[NonEmptyString, ...] = (
        "SECOND_FULL_BATCH_REVISION_COMPARISON_REQUIRED",
        "SOURCE_EVIDENCE_MANIFEST_REQUIRED",
        "REGIME_COVERAGE_REVIEW_REQUIRED",
    )

    @computed_field  # type: ignore[prop-decorator]
    @property
    def batch_passed(self) -> bool:
        return not any(
            item.severity is DukascopyPilotFindingSeverity.BLOCK for item in self.findings
        )


class DukascopyPartitionComparisonV1(StrictContract):
    partition_index: int = Field(ge=0)
    partition_id: str = Field(pattern=PARTITION_ID_PATTERN)
    left_ticks_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    right_ticks_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    revision_status: DukascopyPilotRevisionStatus
    unchanged_key_rows: int = Field(ge=0)
    revised_key_rows: int = Field(ge=0)
    left_only_key_rows: int = Field(ge=0)
    right_only_key_rows: int = Field(ge=0)
    callback_sequence_mismatch_rows: int = Field(ge=0)


class DukascopyBatchComparisonV1(StrictContract):
    schema_version: Literal["dukascopy_jforex_batch_comparison.v1"] = (
        "dukascopy_jforex_batch_comparison.v1"
    )
    left_batch_run_id: UUID
    right_batch_run_id: UUID
    left_batch_manifest_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    right_batch_manifest_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    plan_contract_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    revision_status: DukascopyPilotRevisionStatus
    byte_identical_partitions: int = Field(ge=0)
    semantically_identical_partitions: int = Field(ge=0)
    revised_partitions: int = Field(ge=0)
    partitions: tuple[DukascopyPartitionComparisonV1, ...]
    findings: tuple[DukascopyBatchFindingV1, ...]
    performance_research_ready: Literal[False] = False
    performance_research_blockers: tuple[NonEmptyString, ...] = (
        "SOURCE_EVIDENCE_MANIFEST_REQUIRED",
        "REGIME_COVERAGE_REVIEW_REQUIRED",
        "DERIVED_DATASET_MANIFEST_REQUIRED",
    )

    @computed_field  # type: ignore[prop-decorator]
    @property
    def comparison_passed(self) -> bool:
        return not any(
            item.severity is DukascopyPilotFindingSeverity.BLOCK for item in self.findings
        )

    @computed_field  # type: ignore[prop-decorator]
    @property
    def revision_gate_passed(self) -> bool:
        return self.comparison_passed and self.revision_status in {
            DukascopyPilotRevisionStatus.BYTE_IDENTICAL,
            DukascopyPilotRevisionStatus.SEMANTICALLY_IDENTICAL,
        }


class DukascopyEvidenceReportV1(StrictContract):
    schema_version: Literal["dukascopy_source_evidence_report.v1"] = (
        "dukascopy_source_evidence_report.v1"
    )
    manifest_path: str
    evidence_contract_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    verified_file_count: int = Field(ge=0, le=3)
    findings: tuple[DukascopyBatchFindingV1, ...]
    legal_opinion: Literal[False] = False

    @computed_field  # type: ignore[prop-decorator]
    @property
    def evidence_passed(self) -> bool:
        return not any(
            item.severity is DukascopyPilotFindingSeverity.BLOCK for item in self.findings
        )


class _Findings:
    def __init__(self) -> None:
        self.counts: Counter[tuple[DukascopyBatchFindingCode, DukascopyPilotFindingSeverity]] = (
            Counter()
        )
        self.samples: dict[
            tuple[DukascopyBatchFindingCode, DukascopyPilotFindingSeverity], list[str]
        ] = {}

    def add(
        self,
        code: DukascopyBatchFindingCode,
        severity: DukascopyPilotFindingSeverity,
        message: str,
    ) -> None:
        key = (code, severity)
        self.counts[key] += 1
        samples = self.samples.setdefault(key, [])
        if len(samples) < MAX_FINDING_SAMPLES:
            samples.append(message[:256])

    def models(self) -> tuple[DukascopyBatchFindingV1, ...]:
        return tuple(
            DukascopyBatchFindingV1(
                code=code,
                severity=severity,
                count=count,
                sample_messages=tuple(self.samples[(code, severity)]),
            )
            for (code, severity), count in sorted(
                self.counts.items(),
                key=lambda item: (item[0][1].value, item[0][0].value),
            )
        )


@dataclass(frozen=True)
class _PartitionStats:
    row_count: int
    first_event_time: datetime | None
    last_event_time: datetime | None


def _canonical_json(model: StrictContract) -> str:
    return model.model_dump_json(indent=2, exclude_computed_fields=True) + "\n"


def _epoch_milliseconds(value: datetime) -> int:
    delta = value - EPOCH
    return (delta.days * 86_400 + delta.seconds) * 1_000 + delta.microseconds // 1_000


def _parse_event_time(value: str) -> datetime:
    if len(value) != 24 or not value.endswith("Z") or value[19] != ".":
        raise ValueError("event_time_utc must use YYYY-MM-DDTHH:MM:SS.sssZ")
    return datetime.fromisoformat(value[:-1] + "+00:00").astimezone(UTC)


def _parse_decimal(value: str) -> Decimal:
    try:
        parsed = Decimal(value)
    except InvalidOperation as exc:
        raise ValueError("not a decimal") from exc
    if not parsed.is_finite():
        raise ValueError("not finite")
    return parsed


def build_dukascopy_acquisition_plan(
    requested_from_utc: datetime,
    requested_to_exclusive_utc: datetime,
    *,
    partition_days: int = 7,
) -> DukascopyAcquisitionPlanV1:
    """Build an exactly adjacent fixed-UTC partition plan without touching market data."""

    if requested_from_utc.tzinfo is None or requested_to_exclusive_utc.tzinfo is None:
        raise ValueError("plan boundaries must be timezone-aware")
    start = requested_from_utc.astimezone(UTC)
    end = requested_to_exclusive_utc.astimezone(UTC)
    if partition_days < 1 or partition_days > 31:
        raise ValueError("partition_days must be between 1 and 31")
    duration = timedelta(days=partition_days)
    if end <= start or (end - start) % duration:
        raise ValueError("plan interval must be positive and exactly divisible by partition_days")
    partition_count = (end - start) // duration
    if partition_count > MAX_PARTITIONS:
        raise ValueError(f"plan cannot exceed {MAX_PARTITIONS} partitions")
    partitions = tuple(
        DukascopyPartitionPlanV1(
            partition_index=index,
            partition_id=(
                f"p{index:05d}_{start + index * duration:%Y%m%d}_"
                f"{start + (index + 1) * duration:%Y%m%d}"
            ),
            requested_from_utc=start + index * duration,
            requested_to_exclusive_utc=start + (index + 1) * duration,
            requested_to_inclusive_utc=(start + (index + 1) * duration - timedelta(milliseconds=1)),
        )
        for index in range(partition_count)
    )
    return DukascopyAcquisitionPlanV1(
        partition_days=partition_days,
        requested_from_utc=start,
        requested_to_exclusive_utc=end,
        partitions=partitions,
    )


def write_dukascopy_acquisition_plan(path: Path, plan: DukascopyAcquisitionPlanV1) -> str:
    """Create a plan once and return its exact file hash; existing files are never replaced."""

    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("x", encoding="utf-8", newline="") as stream:
        stream.write(_canonical_json(plan))
    return sha256_file(path)


def freeze_dukascopy_evidence(
    *,
    captured_at_utc: datetime,
    files: Mapping[DukascopyEvidenceRole, Path],
) -> DukascopyEvidenceManifestV1:
    """Hash three private source-evidence files without copying or interpreting them."""

    if set(files) != set(DukascopyEvidenceRole):
        raise ValueError("exactly one file is required for every evidence role")
    items: list[DukascopyEvidenceFileV1] = []
    for role in DukascopyEvidenceRole:
        path = files[role]
        try:
            size = path.stat().st_size
            digest = sha256_file(path)
        except OSError as exc:
            raise DukascopyBatchInputError(f"cannot read evidence file {path}: {exc}") from exc
        items.append(
            DukascopyEvidenceFileV1(
                role=role,
                path=path.name,
                size_bytes=size,
                sha256=digest,
            )
        )
    return DukascopyEvidenceManifestV1(
        captured_at_utc=captured_at_utc,
        files=tuple(items),
    )


def validate_dukascopy_evidence(manifest_path: Path) -> DukascopyEvidenceReportV1:
    """Verify that private evidence files still match their frozen manifest."""

    try:
        manifest = DukascopyEvidenceManifestV1.model_validate_json(
            manifest_path.read_text(encoding="utf-8")
        )
    except (OSError, ValidationError) as exc:
        raise DukascopyBatchInputError(f"invalid evidence manifest {manifest_path}: {exc}") from exc
    findings = _Findings()
    verified = 0
    for item in manifest.files:
        path = manifest_path.parent / item.path
        if not path.is_file():
            findings.add(
                DukascopyBatchFindingCode.EVIDENCE_FILE_MISSING,
                DukascopyPilotFindingSeverity.BLOCK,
                f"missing {item.role.value} file {item.path}",
            )
            continue
        if path.stat().st_size != item.size_bytes:
            findings.add(
                DukascopyBatchFindingCode.EVIDENCE_FILE_SIZE_MISMATCH,
                DukascopyPilotFindingSeverity.BLOCK,
                f"size changed for {item.path}",
            )
        if sha256_file(path) != item.sha256:
            findings.add(
                DukascopyBatchFindingCode.EVIDENCE_FILE_HASH_MISMATCH,
                DukascopyPilotFindingSeverity.BLOCK,
                f"SHA-256 changed for {item.path}",
            )
        else:
            verified += 1
    return DukascopyEvidenceReportV1(
        manifest_path=str(manifest_path),
        evidence_contract_sha256=manifest.evidence_contract_sha256,
        verified_file_count=verified,
        findings=findings.models(),
    )


def _load_model(path: Path, model_type: type[StrictContract], label: str) -> StrictContract:
    try:
        return model_type.model_validate_json(path.read_text(encoding="utf-8"))
    except (OSError, ValidationError) as exc:
        raise DukascopyBatchInputError(f"invalid {label} {path}: {exc}") from exc


def _validate_partition_rows(
    path: Path,
    plan: DukascopyPartitionPlanV1,
    findings: _Findings,
) -> _PartitionStats:
    row_count = 0
    first_event_time: datetime | None = None
    last_event_time: datetime | None = None
    previous_event_time: datetime | None = None
    try:
        with gzip.open(path, "rt", encoding="utf-8-sig", newline="") as stream:
            reader = csv.DictReader(stream)
            if tuple(reader.fieldnames or ()) != EXPECTED_HEADER:
                findings.add(
                    DukascopyBatchFindingCode.HEADER_MISMATCH,
                    DukascopyPilotFindingSeverity.BLOCK,
                    f"{plan.partition_id} has an unexpected CSV header",
                )
                return _PartitionStats(0, None, None)
            for csv_row_number, row in enumerate(reader, start=2):
                row_count += 1
                if None in row or any(row.get(column) is None for column in EXPECTED_HEADER):
                    findings.add(
                        DukascopyBatchFindingCode.ROW_SHAPE_INVALID,
                        DukascopyPilotFindingSeverity.BLOCK,
                        f"{plan.partition_id} row {csv_row_number} has missing or extra fields",
                    )
                    continue
                try:
                    callback_sequence = int(row["callback_sequence"])
                except ValueError:
                    callback_sequence = -1
                if callback_sequence != row_count:
                    findings.add(
                        DukascopyBatchFindingCode.CALLBACK_SEQUENCE_INVALID,
                        DukascopyPilotFindingSeverity.BLOCK,
                        f"{plan.partition_id} row {csv_row_number} sequence is invalid",
                    )
                event_time: datetime | None = None
                epoch_ms: int | None = None
                try:
                    epoch_ms = int(row["event_time_epoch_ms"])
                    event_time = _parse_event_time(row["event_time_utc"])
                except ValueError as exc:
                    findings.add(
                        DukascopyBatchFindingCode.EVENT_TIME_INVALID,
                        DukascopyPilotFindingSeverity.BLOCK,
                        f"{plan.partition_id} row {csv_row_number}: {exc}",
                    )
                if event_time is not None and epoch_ms is not None:
                    if _epoch_milliseconds(event_time) != epoch_ms:
                        findings.add(
                            DukascopyBatchFindingCode.EVENT_TIME_MISMATCH,
                            DukascopyPilotFindingSeverity.BLOCK,
                            f"{plan.partition_id} row {csv_row_number} timestamps disagree",
                        )
                    if not plan.requested_from_utc <= event_time < plan.requested_to_exclusive_utc:
                        findings.add(
                            DukascopyBatchFindingCode.EVENT_TIME_OUT_OF_RANGE,
                            DukascopyPilotFindingSeverity.BLOCK,
                            f"{plan.partition_id} row {csv_row_number} is outside its interval",
                        )
                    if previous_event_time is not None and event_time < previous_event_time:
                        findings.add(
                            DukascopyBatchFindingCode.EVENT_TIME_REGRESSION,
                            DukascopyPilotFindingSeverity.BLOCK,
                            f"{plan.partition_id} row {csv_row_number} moved backwards",
                        )
                    if first_event_time is None:
                        first_event_time = event_time
                    last_event_time = event_time
                    previous_event_time = event_time
                if row["instrument"] != "EUR/USD":
                    findings.add(
                        DukascopyBatchFindingCode.INSTRUMENT_MISMATCH,
                        DukascopyPilotFindingSeverity.BLOCK,
                        f"{plan.partition_id} row {csv_row_number} is not EUR/USD",
                    )
                numeric: dict[str, Decimal] = {}
                for column in ("bid", "ask", "bid_volume", "ask_volume"):
                    try:
                        numeric[column] = _parse_decimal(row[column])
                    except ValueError as exc:
                        findings.add(
                            DukascopyBatchFindingCode.NUMERIC_VALUE_INVALID,
                            DukascopyPilotFindingSeverity.BLOCK,
                            f"{plan.partition_id} row {csv_row_number} {column}: {exc}",
                        )
                if len(numeric) != 4:
                    continue
                if any(value <= 0 for value in numeric.values()):
                    findings.add(
                        DukascopyBatchFindingCode.NON_POSITIVE_VALUE,
                        DukascopyPilotFindingSeverity.BLOCK,
                        f"{plan.partition_id} row {csv_row_number} contains a non-positive value",
                    )
                if numeric["bid"] > numeric["ask"]:
                    findings.add(
                        DukascopyBatchFindingCode.CROSSED_QUOTE,
                        DukascopyPilotFindingSeverity.BLOCK,
                        f"{plan.partition_id} row {csv_row_number} has bid above ask",
                    )
    except (OSError, UnicodeError, gzip.BadGzipFile, EOFError) as exc:
        findings.add(
            DukascopyBatchFindingCode.GZIP_OR_TEXT_INVALID,
            DukascopyPilotFindingSeverity.BLOCK,
            f"cannot stream {plan.partition_id}: {exc}",
        )
    if row_count == 0:
        findings.add(
            DukascopyBatchFindingCode.EMPTY_PARTITION,
            DukascopyPilotFindingSeverity.BLOCK,
            f"{plan.partition_id} contains no tick rows",
        )
    return _PartitionStats(row_count, first_event_time, last_event_time)


def _expected_paths(partition_id: str) -> tuple[str, str]:
    base = f"partitions/{partition_id}"
    return f"{base}/ticks.csv.gz", f"{base}/partition-manifest.json"


def validate_dukascopy_batch(batch_directory: Path) -> DukascopyBatchReportV1:
    """Validate a complete private partitioned acquisition without deriving research events."""

    plan_path = batch_directory / "acquisition-plan.json"
    batch_path = batch_directory / "batch-manifest.json"
    plan = _load_model(plan_path, DukascopyAcquisitionPlanV1, "acquisition plan")
    batch = _load_model(batch_path, DukascopyBatchManifestV1, "batch manifest")
    assert isinstance(plan, DukascopyAcquisitionPlanV1)
    assert isinstance(batch, DukascopyBatchManifestV1)
    findings = _Findings()
    plan_file_sha256 = sha256_file(plan_path)
    if batch.plan_file_sha256 != plan_file_sha256:
        findings.add(
            DukascopyBatchFindingCode.PLAN_FILE_HASH_MISMATCH,
            DukascopyPilotFindingSeverity.BLOCK,
            "batch manifest does not freeze the exact acquisition plan bytes",
        )
    if (
        batch.requested_from_utc != plan.requested_from_utc
        or batch.requested_to_exclusive_utc != plan.requested_to_exclusive_utc
        or batch.partition_days != plan.partition_days
        or batch.partition_count != len(plan.partitions)
    ):
        findings.add(
            DukascopyBatchFindingCode.PLAN_BATCH_MISMATCH,
            DukascopyPilotFindingSeverity.BLOCK,
            "batch summary does not match the acquisition plan",
        )
    if not batch.all_partitions_loaded:
        findings.add(
            DukascopyBatchFindingCode.INCOMPLETE_BATCH,
            DukascopyPilotFindingSeverity.BLOCK,
            "JForex did not report every partition fully loaded",
        )
    if batch.acquisition_started_utc <= plan.requested_to_exclusive_utc:
        findings.add(
            DukascopyBatchFindingCode.ACQUISITION_PRECEDES_DATA,
            DukascopyPilotFindingSeverity.BLOCK,
            "batch acquisition start must follow the complete historical interval",
        )
    for field_name, version in (
        ("jforex_version", batch.jforex_version),
        ("jforex_api_version", batch.jforex_api_version),
    ):
        if version.casefold() == "unknown":
            findings.add(
                DukascopyBatchFindingCode.UNKNOWN_VERSION,
                DukascopyPilotFindingSeverity.WARN,
                f"{field_name} is unknown",
            )

    partition_root = batch_directory / "partitions"
    try:
        actual_entries = {item.name for item in partition_root.iterdir()}
    except OSError as exc:
        raise DukascopyBatchInputError(f"cannot list partition directory: {exc}") from exc
    expected_entries = {item.partition_id for item in plan.partitions}
    for name in sorted(actual_entries ^ expected_entries):
        findings.add(
            DukascopyBatchFindingCode.UNEXPECTED_PARTITION_ENTRY,
            DukascopyPilotFindingSeverity.BLOCK,
            f"partition directory set differs at {name}",
        )

    summaries = {item.partition_id: item for item in batch.partitions}
    validated = 0
    total_rows = 0
    event_ranges: list[tuple[datetime, datetime, str]] = []
    for partition in plan.partitions:
        summary = summaries.get(partition.partition_id)
        if summary is None:
            findings.add(
                DukascopyBatchFindingCode.PARTITION_SUMMARY_MISSING,
                DukascopyPilotFindingSeverity.BLOCK,
                f"missing batch summary for {partition.partition_id}",
            )
            continue
        expected_ticks, expected_manifest = _expected_paths(partition.partition_id)
        if (
            summary.partition_index != partition.partition_index
            or summary.ticks_path != expected_ticks
            or summary.manifest_path != expected_manifest
        ):
            findings.add(
                DukascopyBatchFindingCode.PARTITION_MANIFEST_MISMATCH,
                DukascopyPilotFindingSeverity.BLOCK,
                f"summary paths or index differ for {partition.partition_id}",
            )
        manifest_path = batch_directory / expected_manifest
        ticks_path = batch_directory / expected_ticks
        try:
            manifest = DukascopyPartitionManifestV1.model_validate_json(
                manifest_path.read_text(encoding="utf-8")
            )
        except (OSError, ValidationError) as exc:
            findings.add(
                DukascopyBatchFindingCode.PARTITION_MANIFEST_INVALID,
                DukascopyPilotFindingSeverity.BLOCK,
                f"{partition.partition_id}: {exc}",
            )
            continue
        if sha256_file(manifest_path) != summary.partition_manifest_sha256:
            findings.add(
                DukascopyBatchFindingCode.PARTITION_MANIFEST_HASH_MISMATCH,
                DukascopyPilotFindingSeverity.BLOCK,
                f"manifest hash changed for {partition.partition_id}",
            )
        if (
            manifest.batch_run_id != batch.batch_run_id
            or manifest.plan_file_sha256 != plan_file_sha256
            or manifest.partition_index != partition.partition_index
            or manifest.partition_id != partition.partition_id
            or manifest.requested_from_utc != partition.requested_from_utc
            or manifest.requested_to_exclusive_utc != partition.requested_to_exclusive_utc
            or manifest.requested_to_inclusive_utc != partition.requested_to_inclusive_utc
        ):
            findings.add(
                DukascopyBatchFindingCode.PARTITION_MANIFEST_MISMATCH,
                DukascopyPilotFindingSeverity.BLOCK,
                f"partition manifest contract differs for {partition.partition_id}",
            )
        if not manifest.all_data_loaded or not summary.all_data_loaded:
            findings.add(
                DukascopyBatchFindingCode.PARTITION_INCOMPLETE,
                DukascopyPilotFindingSeverity.BLOCK,
                f"{partition.partition_id} was not fully loaded",
            )
        if manifest.acquisition_started_utc <= partition.requested_to_exclusive_utc:
            findings.add(
                DukascopyBatchFindingCode.ACQUISITION_PRECEDES_DATA,
                DukascopyPilotFindingSeverity.BLOCK,
                f"acquisition start does not follow {partition.partition_id}",
            )
        if manifest.loading_progress_start != _epoch_milliseconds(
            partition.requested_from_utc
        ) or manifest.loading_progress_end != _epoch_milliseconds(
            partition.requested_to_inclusive_utc
        ):
            findings.add(
                DukascopyBatchFindingCode.PROGRESS_INTERVAL_MISMATCH,
                DukascopyPilotFindingSeverity.BLOCK,
                f"JForex progress boundaries differ for {partition.partition_id}",
            )
        if not ticks_path.is_file():
            findings.add(
                DukascopyBatchFindingCode.TICKS_FILE_MISSING,
                DukascopyPilotFindingSeverity.BLOCK,
                f"missing tick file for {partition.partition_id}",
            )
            continue
        actual_size = ticks_path.stat().st_size
        if actual_size != manifest.ticks_size_bytes or actual_size != summary.ticks_size_bytes:
            findings.add(
                DukascopyBatchFindingCode.TICKS_FILE_SIZE_MISMATCH,
                DukascopyPilotFindingSeverity.BLOCK,
                f"tick file size changed for {partition.partition_id}",
            )
        actual_hash = sha256_file(ticks_path)
        if actual_hash != manifest.ticks_sha256 or actual_hash != summary.ticks_sha256:
            findings.add(
                DukascopyBatchFindingCode.TICKS_FILE_HASH_MISMATCH,
                DukascopyPilotFindingSeverity.BLOCK,
                f"tick file SHA-256 changed for {partition.partition_id}",
            )
        stats = _validate_partition_rows(ticks_path, partition, findings)
        total_rows += stats.row_count
        if stats.row_count != manifest.callback_count or stats.row_count != summary.callback_count:
            findings.add(
                DukascopyBatchFindingCode.PARTITION_COUNT_MISMATCH,
                DukascopyPilotFindingSeverity.BLOCK,
                f"callback count differs for {partition.partition_id}",
            )
        if (
            stats.first_event_time != manifest.first_event_time_utc
            or stats.last_event_time != manifest.last_event_time_utc
            or stats.first_event_time != summary.first_event_time_utc
            or stats.last_event_time != summary.last_event_time_utc
        ):
            findings.add(
                DukascopyBatchFindingCode.PARTITION_EVENT_RANGE_MISMATCH,
                DukascopyPilotFindingSeverity.BLOCK,
                f"event range differs for {partition.partition_id}",
            )
        if stats.first_event_time is not None and stats.last_event_time is not None:
            event_ranges.append(
                (stats.first_event_time, stats.last_event_time, partition.partition_id)
            )
        validated += 1

    for left, right in pairwise(event_ranges):
        if right[0] <= left[1]:
            findings.add(
                DukascopyBatchFindingCode.BOUNDARY_ORDER_INVALID,
                DukascopyPilotFindingSeverity.BLOCK,
                f"{left[2]} ends at or after the first event in {right[2]}",
            )
    if total_rows != batch.total_callback_count:
        findings.add(
            DukascopyBatchFindingCode.TOTAL_CALLBACK_COUNT_MISMATCH,
            DukascopyPilotFindingSeverity.BLOCK,
            "validated row total differs from the batch manifest",
        )
    return DukascopyBatchReportV1(
        batch_directory=str(batch_directory),
        batch_run_id=batch.batch_run_id,
        batch_manifest_sha256=sha256_file(batch_path),
        plan_file_sha256=plan_file_sha256,
        plan_contract_sha256=plan.plan_contract_sha256,
        expected_partition_count=len(plan.partitions),
        validated_partition_count=validated,
        total_callback_count=total_rows,
        first_event_time_utc=event_ranges[0][0] if event_ranges else None,
        last_event_time_utc=event_ranges[-1][1] if event_ranges else None,
        boundary_pairs_checked=max(0, len(event_ranges) - 1),
        findings=findings.models(),
    )


ComparisonKey = tuple[int, int]
ComparisonPayload = tuple[str, Decimal, Decimal, Decimal, Decimal]
ComparisonRow = tuple[ComparisonKey, int, ComparisonPayload]


def _iter_comparison_rows(path: Path) -> Iterator[ComparisonRow]:
    previous_epoch_ms: int | None = None
    same_timestamp_ordinal = 0
    with gzip.open(path, "rt", encoding="utf-8-sig", newline="") as stream:
        for row in csv.DictReader(stream):
            epoch_ms = int(row["event_time_epoch_ms"])
            if epoch_ms == previous_epoch_ms:
                same_timestamp_ordinal += 1
            else:
                same_timestamp_ordinal = 0
            previous_epoch_ms = epoch_ms
            yield (
                (epoch_ms, same_timestamp_ordinal),
                int(row["callback_sequence"]),
                (
                    row["instrument"],
                    Decimal(row["bid"]),
                    Decimal(row["ask"]),
                    Decimal(row["bid_volume"]),
                    Decimal(row["ask_volume"]),
                ),
            )


def _compare_partition_rows(left_path: Path, right_path: Path) -> tuple[int, int, int, int, int]:
    left_rows = _iter_comparison_rows(left_path)
    right_rows = _iter_comparison_rows(right_path)
    left = next(left_rows, None)
    right = next(right_rows, None)
    unchanged = revised = left_only = right_only = sequence_mismatches = 0
    while left is not None or right is not None:
        if right is None or (left is not None and left[0] < right[0]):
            left_only += 1
            left = next(left_rows, None)
        elif left is None or right[0] < left[0]:
            right_only += 1
            right = next(right_rows, None)
        else:
            if left[2] == right[2]:
                unchanged += 1
            else:
                revised += 1
            if left[1] != right[1]:
                sequence_mismatches += 1
            left = next(left_rows, None)
            right = next(right_rows, None)
    return unchanged, revised, left_only, right_only, sequence_mismatches


def _compare_batch_payloads(
    left_directory: Path,
    left_batch: DukascopyBatchManifestV1,
    right_directory: Path,
    right_batch: DukascopyBatchManifestV1,
) -> tuple[
    DukascopyPilotRevisionStatus,
    int,
    int,
    int,
    tuple[DukascopyPartitionComparisonV1, ...],
    tuple[DukascopyBatchFindingV1, ...],
]:
    """Compare frozen tick payloads after the caller has established comparability."""

    comparisons: list[DukascopyPartitionComparisonV1] = []
    findings = _Findings()
    byte_identical = semantically_identical = revised_partitions = 0
    for left_item, right_item in zip(
        left_batch.partitions,
        right_batch.partitions,
        strict=True,
    ):
        if (
            left_item.partition_index != right_item.partition_index
            or left_item.partition_id != right_item.partition_id
        ):
            raise DukascopyBatchInputError(
                "comparable batch manifests must use the same ordered partition grid"
            )
        left_path = left_directory / left_item.ticks_path
        right_path = right_directory / right_item.ticks_path
        if left_item.ticks_sha256 == right_item.ticks_sha256:
            status = DukascopyPilotRevisionStatus.BYTE_IDENTICAL
            unchanged = left_item.callback_count
            changed = left_only = right_only = sequence_mismatches = 0
            byte_identical += 1
        else:
            try:
                unchanged, changed, left_only, right_only, sequence_mismatches = (
                    _compare_partition_rows(left_path, right_path)
                )
            except (OSError, UnicodeError, ValueError, gzip.BadGzipFile, EOFError) as exc:
                raise DukascopyBatchInputError(
                    f"cannot compare partition {left_item.partition_id}: {exc}"
                ) from exc
            if changed or left_only or right_only:
                status = DukascopyPilotRevisionStatus.REVISION_DETECTED
                revised_partitions += 1
            else:
                status = DukascopyPilotRevisionStatus.SEMANTICALLY_IDENTICAL
                semantically_identical += 1
        comparisons.append(
            DukascopyPartitionComparisonV1(
                partition_index=left_item.partition_index,
                partition_id=left_item.partition_id,
                left_ticks_sha256=left_item.ticks_sha256,
                right_ticks_sha256=right_item.ticks_sha256,
                revision_status=status,
                unchanged_key_rows=unchanged,
                revised_key_rows=changed,
                left_only_key_rows=left_only,
                right_only_key_rows=right_only,
                callback_sequence_mismatch_rows=sequence_mismatches,
            )
        )
    if revised_partitions:
        overall = DukascopyPilotRevisionStatus.REVISION_DETECTED
        findings.add(
            DukascopyBatchFindingCode.HISTORICAL_REVISION_DETECTED,
            DukascopyPilotFindingSeverity.BLOCK,
            f"{revised_partitions} partitions contain historical revisions",
        )
    elif semantically_identical:
        overall = DukascopyPilotRevisionStatus.SEMANTICALLY_IDENTICAL
        findings.add(
            DukascopyBatchFindingCode.SERIALIZATION_CHANGED,
            DukascopyPilotFindingSeverity.WARN,
            f"{semantically_identical} partitions differ only in serialization",
        )
    else:
        overall = DukascopyPilotRevisionStatus.BYTE_IDENTICAL
    return (
        overall,
        byte_identical,
        semantically_identical,
        revised_partitions,
        tuple(comparisons),
        findings.models(),
    )


def compare_dukascopy_batches(
    left_directory: Path,
    right_directory: Path,
) -> DukascopyBatchComparisonV1:
    """Validate and compare two complete acquisitions under one semantic plan."""

    left_report = validate_dukascopy_batch(left_directory)
    right_report = validate_dukascopy_batch(right_directory)
    left_batch = _load_model(
        left_directory / "batch-manifest.json", DukascopyBatchManifestV1, "left batch manifest"
    )
    right_batch = _load_model(
        right_directory / "batch-manifest.json", DukascopyBatchManifestV1, "right batch manifest"
    )
    assert isinstance(left_batch, DukascopyBatchManifestV1)
    assert isinstance(right_batch, DukascopyBatchManifestV1)
    findings = _Findings()
    if not left_report.batch_passed or not right_report.batch_passed:
        findings.add(
            DukascopyBatchFindingCode.BATCH_VALIDATION_FAILED,
            DukascopyPilotFindingSeverity.BLOCK,
            "both batches must pass individual validation",
        )
    if left_batch.batch_run_id == right_batch.batch_run_id:
        findings.add(
            DukascopyBatchFindingCode.SAME_BATCH_RUN,
            DukascopyPilotFindingSeverity.BLOCK,
            "repeat comparison requires distinct batch_run_id values",
        )
    if left_report.plan_contract_sha256 != right_report.plan_contract_sha256:
        findings.add(
            DukascopyBatchFindingCode.PLAN_MISMATCH,
            DukascopyPilotFindingSeverity.BLOCK,
            "batch acquisition plans are not semantically identical",
        )
    comparisons: tuple[DukascopyPartitionComparisonV1, ...] = ()
    byte_identical = semantically_identical = revised_partitions = 0
    if not any(item.severity is DukascopyPilotFindingSeverity.BLOCK for item in findings.models()):
        (
            overall,
            byte_identical,
            semantically_identical,
            revised_partitions,
            comparisons,
            payload_findings,
        ) = _compare_batch_payloads(
            left_directory,
            left_batch,
            right_directory,
            right_batch,
        )
        for item in payload_findings:
            for message in item.sample_messages:
                findings.add(item.code, item.severity, message)
    else:
        overall = DukascopyPilotRevisionStatus.NOT_COMPARABLE
    return DukascopyBatchComparisonV1(
        left_batch_run_id=left_batch.batch_run_id,
        right_batch_run_id=right_batch.batch_run_id,
        left_batch_manifest_sha256=left_report.batch_manifest_sha256,
        right_batch_manifest_sha256=right_report.batch_manifest_sha256,
        plan_contract_sha256=left_report.plan_contract_sha256,
        revision_status=overall,
        byte_identical_partitions=byte_identical,
        semantically_identical_partitions=semantically_identical,
        revised_partitions=revised_partitions,
        partitions=comparisons,
        findings=findings.models(),
    )
