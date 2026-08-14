"""Fingerprint-bound adjudication for reproducible Dukascopy source anomalies."""

from __future__ import annotations

import csv
import gzip
import hashlib
import json
from collections import Counter
from datetime import UTC, datetime
from decimal import Decimal, InvalidOperation
from enum import StrEnum
from pathlib import Path
from typing import Literal
from uuid import UUID

from pydantic import Field, ValidationError, computed_field, model_validator

from kairos.contracts import StrictContract
from kairos.contracts.types import NonEmptyString, UtcDatetime
from kairos.data.dukascopy_batch import (
    PARTITION_ID_PATTERN,
    DukascopyAcquisitionPlanV1,
    DukascopyBatchFindingCode,
    DukascopyBatchManifestV1,
    DukascopyBatchReportV1,
)
from kairos.data.dukascopy_jforex import (
    EXPECTED_HEADER,
    DukascopyPilotFindingSeverity,
)
from kairos.data.manifest import sha256_file

SHA256_PATTERN = r"^[0-9a-f]{64}$"


class DukascopyQuarantineInputError(ValueError):
    """Raised when quarantine evidence cannot be parsed or safely related."""


class DukascopyAnomalyObservationKind(StrEnum):
    FULL_BATCH = "FULL_BATCH"
    TARGETED_REPEAT = "TARGETED_REPEAT"
    TARGETED_REPEAT_AFTER_CACHE_PURGE = "TARGETED_REPEAT_AFTER_CACHE_PURGE"


class DukascopyKnownAnomalyFindingV1(StrictContract):
    code: DukascopyBatchFindingCode
    severity: DukascopyPilotFindingSeverity
    count: int = Field(gt=0)

    @model_validator(mode="after")
    def validate_code(self) -> DukascopyKnownAnomalyFindingV1:
        permitted = {
            (
                DukascopyBatchFindingCode.CROSSED_QUOTE,
                DukascopyPilotFindingSeverity.BLOCK,
            ),
            (
                DukascopyBatchFindingCode.NON_POSITIVE_VALUE,
                DukascopyPilotFindingSeverity.BLOCK,
            ),
            (
                DukascopyBatchFindingCode.UNKNOWN_VERSION,
                DukascopyPilotFindingSeverity.WARN,
            ),
        }
        if (self.code, self.severity) not in permitted:
            raise ValueError("known source anomaly finding is outside the approved scope")
        return self


class DukascopyAnomalyObservationV1(StrictContract):
    batch_run_id: UUID
    kind: DukascopyAnomalyObservationKind
    callback_count: int = Field(gt=0)
    ticks_sha256: str = Field(pattern=SHA256_PATTERN)
    csv_sha256: str = Field(pattern=SHA256_PATTERN)
    evidence_container_sha256: str = Field(pattern=SHA256_PATTERN)
    validation_report_sha256: str | None = Field(default=None, pattern=SHA256_PATTERN)
    cache_purge_evidence_sha256: str | None = Field(default=None, pattern=SHA256_PATTERN)

    @model_validator(mode="after")
    def validate_cache_purge_evidence(self) -> DukascopyAnomalyObservationV1:
        requires_evidence = (
            self.kind is DukascopyAnomalyObservationKind.TARGETED_REPEAT_AFTER_CACHE_PURGE
        )
        if requires_evidence != (self.cache_purge_evidence_sha256 is not None):
            raise ValueError("cache-purge evidence is required only for the cache-purged repeat")
        return self


class DukascopyKnownAnomalyV1(StrictContract):
    anomaly_id: str = Field(pattern=r"^[a-z0-9][a-z0-9-]{7,127}$")
    source: Literal["dukascopy-jforex-history"] = "dukascopy-jforex-history"
    instrument: Literal["EUR/USD"] = "EUR/USD"
    approved_plan_contract_sha256: str = Field(pattern=SHA256_PATTERN)
    partition_id: str = Field(pattern=PARTITION_ID_PATTERN)
    partition_requested_from_utc: UtcDatetime
    partition_requested_to_exclusive_utc: UtcDatetime
    partition_ticks_size_bytes: int = Field(gt=0)
    partition_ticks_sha256: str = Field(pattern=SHA256_PATTERN)
    partition_csv_sha256: str = Field(pattern=SHA256_PATTERN)
    partition_callback_count: int = Field(gt=0)
    quarantine_from_utc: UtcDatetime
    quarantine_to_exclusive_utc: UtcDatetime
    first_invalid_event_time_utc: UtcDatetime
    last_invalid_event_time_utc: UtcDatetime
    first_post_quarantine_event_time_utc: UtcDatetime
    invalid_unique_row_count: int = Field(gt=0)
    expected_report_findings: tuple[DukascopyKnownAnomalyFindingV1, ...] = Field(
        min_length=1,
        max_length=3,
    )
    observations: tuple[DukascopyAnomalyObservationV1, ...] = Field(min_length=3)
    raw_evidence_action: Literal["PRESERVE_UNCHANGED"] = "PRESERVE_UNCHANGED"
    derived_data_action: Literal["EXCLUDE_HALF_OPEN_INTERVAL"] = "EXCLUDE_HALF_OPEN_INTERVAL"
    rationale: NonEmptyString

    @model_validator(mode="after")
    def validate_scope_and_reproducibility(self) -> DukascopyKnownAnomalyV1:
        if not (
            self.partition_requested_from_utc
            <= self.quarantine_from_utc
            == self.first_invalid_event_time_utc
            <= self.last_invalid_event_time_utc
            < self.quarantine_to_exclusive_utc
            == self.first_post_quarantine_event_time_utc
            <= self.partition_requested_to_exclusive_utc
        ):
            raise ValueError("quarantine interval and observed event boundaries are inconsistent")
        codes = tuple(item.code for item in self.expected_report_findings)
        if len(set(codes)) != len(codes):
            raise ValueError("expected finding codes must be unique")
        if codes != tuple(sorted(codes, key=lambda value: value.value)):
            raise ValueError("expected finding codes must use canonical lexical order")
        if self.invalid_unique_row_count > sum(
            item.count
            for item in self.expected_report_findings
            if item.severity is DukascopyPilotFindingSeverity.BLOCK
        ):
            raise ValueError("unique invalid rows cannot exceed summed finding counts")
        run_ids = {item.batch_run_id for item in self.observations}
        if len(run_ids) != len(self.observations):
            raise ValueError("observations must use distinct batch run IDs")
        kinds = {item.kind for item in self.observations}
        if DukascopyAnomalyObservationKind.FULL_BATCH not in kinds:
            raise ValueError("at least one full-batch observation is required")
        if DukascopyAnomalyObservationKind.TARGETED_REPEAT_AFTER_CACHE_PURGE not in kinds:
            raise ValueError("a targeted observation after cache purge is required")
        for observation in self.observations:
            if (
                observation.callback_count != self.partition_callback_count
                or observation.ticks_sha256 != self.partition_ticks_sha256
                or observation.csv_sha256 != self.partition_csv_sha256
            ):
                raise ValueError("every observation must match the frozen partition fingerprint")
        return self


class DukascopyKnownAnomalyRegistryV1(StrictContract):
    schema_version: Literal["dukascopy_known_anomaly_registry.v1"] = (
        "dukascopy_known_anomaly_registry.v1"
    )
    reviewed_at_utc: UtcDatetime
    entries: tuple[DukascopyKnownAnomalyV1, ...] = Field(min_length=1)

    @model_validator(mode="after")
    def validate_entries(self) -> DukascopyKnownAnomalyRegistryV1:
        anomaly_ids = {item.anomaly_id for item in self.entries}
        if len(anomaly_ids) != len(self.entries):
            raise ValueError("anomaly IDs must be unique")
        scopes = {(item.approved_plan_contract_sha256, item.partition_id) for item in self.entries}
        if len(scopes) != len(self.entries):
            raise ValueError("plan and partition scopes must be unique")
        return self

    @computed_field  # type: ignore[prop-decorator]
    @property
    def registry_contract_sha256(self) -> str:
        document = self.model_dump(
            mode="json",
            exclude={"registry_contract_sha256"},
            exclude_computed_fields=True,
        )
        encoded = json.dumps(document, sort_keys=True, separators=(",", ":"))
        return hashlib.sha256(encoded.encode("utf-8")).hexdigest()


class DukascopyQuarantineFindingV1(StrictContract):
    message: NonEmptyString


class DukascopyBatchQuarantineReportV1(StrictContract):
    schema_version: Literal["dukascopy_batch_quarantine_report.v1"] = (
        "dukascopy_batch_quarantine_report.v1"
    )
    batch_directory: str
    batch_run_id: UUID
    batch_manifest_sha256: str = Field(pattern=SHA256_PATTERN)
    validation_report_sha256: str = Field(pattern=SHA256_PATTERN)
    registry_contract_sha256: str = Field(pattern=SHA256_PATTERN)
    anomaly_id: NonEmptyString
    partition_id: str = Field(pattern=PARTITION_ID_PATTERN)
    partition_ticks_sha256: str = Field(pattern=SHA256_PATTERN)
    raw_batch_passed: bool
    observation_count: int = Field(ge=0)
    quarantine_from_utc: UtcDatetime
    quarantine_to_exclusive_utc: UtcDatetime
    quarantined_row_count: int = Field(ge=0)
    invalid_unique_row_count: int = Field(ge=0)
    remaining_callback_count: int = Field(ge=0)
    findings: tuple[DukascopyQuarantineFindingV1, ...]
    raw_evidence_action: Literal["PRESERVE_UNCHANGED"] = "PRESERVE_UNCHANGED"
    derived_data_action: Literal["EXCLUDE_HALF_OPEN_INTERVAL"] = "EXCLUDE_HALF_OPEN_INTERVAL"
    performance_research_ready: Literal[False] = False
    performance_research_blockers: tuple[NonEmptyString, ...] = (
        "DERIVED_QUARANTINE_DATASET_AND_LINEAGE_REQUIRED",
        "SECOND_FULL_BATCH_REVISION_COMPARISON_REQUIRED",
        "REGIME_COVERAGE_REVIEW_REQUIRED",
        "SEALED_HOLDOUT_COMMITMENT_REQUIRED",
    )

    @computed_field  # type: ignore[prop-decorator]
    @property
    def adjudication_passed(self) -> bool:
        return not self.raw_batch_passed and not self.findings

    @computed_field  # type: ignore[prop-decorator]
    @property
    def derived_quarantine_authorized(self) -> bool:
        return self.adjudication_passed


class _PartitionAnomalyStats(StrictContract):
    callback_count: int = Field(ge=0)
    quarantined_row_count: int = Field(ge=0)
    invalid_unique_row_count: int = Field(ge=0)
    invalid_outside_quarantine_count: int = Field(ge=0)
    finding_counts: dict[DukascopyBatchFindingCode, int]
    first_invalid_event_time_utc: UtcDatetime | None
    last_invalid_event_time_utc: UtcDatetime | None
    first_post_quarantine_event_time_utc: UtcDatetime | None


def _load_contract(path: Path, model_type: type[StrictContract], label: str) -> StrictContract:
    try:
        return model_type.model_validate_json(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeError, ValidationError) as exc:
        raise DukascopyQuarantineInputError(f"invalid {label} {path}: {exc}") from exc


def _load_batch_validation_report(path: Path) -> DukascopyBatchReportV1:
    """Load a frozen validator report and verify its serialized computed result."""

    sentinel = object()
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
        if not isinstance(payload, dict):
            raise ValueError("report root must be a JSON object")
        serialized_batch_passed = payload.pop("batch_passed", sentinel)
        report = DukascopyBatchReportV1.model_validate(payload)
        if serialized_batch_passed is not sentinel:
            if type(serialized_batch_passed) is not bool:
                raise ValueError("serialized batch_passed must be a JSON boolean")
            if serialized_batch_passed != report.batch_passed:
                raise ValueError(
                    "serialized batch_passed does not match the independently recomputed result"
                )
        return report
    except (OSError, ValueError) as exc:
        raise DukascopyQuarantineInputError(
            f"invalid batch validation report {path}: {exc}"
        ) from exc


def load_dukascopy_quarantine_report(path: Path) -> DukascopyBatchQuarantineReportV1:
    """Load a frozen adjudication report and verify its serialized computed results."""

    sentinel = object()
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
        if not isinstance(payload, dict):
            raise ValueError("report root must be a JSON object")
        serialized_adjudication_passed = payload.pop("adjudication_passed", sentinel)
        serialized_derived_authorized = payload.pop(
            "derived_quarantine_authorized",
            sentinel,
        )
        report = DukascopyBatchQuarantineReportV1.model_validate(payload)
        serialized_results = (
            (
                "adjudication_passed",
                serialized_adjudication_passed,
                report.adjudication_passed,
            ),
            (
                "derived_quarantine_authorized",
                serialized_derived_authorized,
                report.derived_quarantine_authorized,
            ),
        )
        for name, serialized, recomputed in serialized_results:
            if serialized is sentinel:
                continue
            if type(serialized) is not bool:
                raise ValueError(f"serialized {name} must be a JSON boolean")
            if serialized != recomputed:
                raise ValueError(
                    f"serialized {name} does not match the independently recomputed result"
                )
        return report
    except (OSError, UnicodeError, ValueError) as exc:
        raise DukascopyQuarantineInputError(
            f"invalid quarantine adjudication report {path}: {exc}"
        ) from exc


def _parse_event_time(value: str) -> datetime:
    if len(value) != 24 or not value.endswith("Z") or value[19] != ".":
        raise ValueError("event time is not canonical millisecond UTC")
    return datetime.fromisoformat(value[:-1] + "+00:00").astimezone(UTC)


def _parse_decimal(value: str) -> Decimal:
    try:
        parsed = Decimal(value)
    except InvalidOperation as exc:
        raise ValueError("value is not a decimal") from exc
    if not parsed.is_finite():
        raise ValueError("value is not finite")
    return parsed


def _sha256_gzip_payload(path: Path) -> str:
    digest = hashlib.sha256()
    try:
        with gzip.open(path, "rb") as stream:
            while chunk := stream.read(1024 * 1024):
                digest.update(chunk)
    except (OSError, gzip.BadGzipFile, EOFError) as exc:
        raise DukascopyQuarantineInputError(
            f"cannot hash decompressed quarantine partition: {exc}"
        ) from exc
    return digest.hexdigest()


def _scan_partition(
    path: Path,
    policy: DukascopyKnownAnomalyV1,
) -> _PartitionAnomalyStats:
    finding_counts: Counter[DukascopyBatchFindingCode] = Counter()
    callback_count = quarantined = invalid_unique = invalid_outside = 0
    first_invalid: datetime | None = None
    last_invalid: datetime | None = None
    first_post: datetime | None = None
    try:
        with gzip.open(path, "rt", encoding="utf-8-sig", newline="") as stream:
            reader = csv.DictReader(stream)
            if tuple(reader.fieldnames or ()) != EXPECTED_HEADER:
                raise DukascopyQuarantineInputError("quarantine partition header is invalid")
            for row in reader:
                callback_count += 1
                try:
                    event_time = _parse_event_time(row["event_time_utc"])
                    bid = _parse_decimal(row["bid"])
                    ask = _parse_decimal(row["ask"])
                    bid_volume = _parse_decimal(row["bid_volume"])
                    ask_volume = _parse_decimal(row["ask_volume"])
                except (KeyError, ValueError) as exc:
                    raise DukascopyQuarantineInputError(
                        f"cannot classify quarantine row {callback_count}: {exc}"
                    ) from exc
                inside = (
                    policy.quarantine_from_utc <= event_time < (policy.quarantine_to_exclusive_utc)
                )
                if inside:
                    quarantined += 1
                elif first_post is None and event_time >= policy.quarantine_to_exclusive_utc:
                    first_post = event_time
                non_positive = any(value <= 0 for value in (bid, ask, bid_volume, ask_volume))
                crossed = bid > ask
                if non_positive:
                    finding_counts[DukascopyBatchFindingCode.NON_POSITIVE_VALUE] += 1
                if crossed:
                    finding_counts[DukascopyBatchFindingCode.CROSSED_QUOTE] += 1
                if non_positive or crossed:
                    invalid_unique += 1
                    first_invalid = first_invalid or event_time
                    last_invalid = event_time
                    if not inside:
                        invalid_outside += 1
    except (OSError, UnicodeError, gzip.BadGzipFile, EOFError) as exc:
        raise DukascopyQuarantineInputError(f"cannot stream quarantine partition: {exc}") from exc
    return _PartitionAnomalyStats(
        callback_count=callback_count,
        quarantined_row_count=quarantined,
        invalid_unique_row_count=invalid_unique,
        invalid_outside_quarantine_count=invalid_outside,
        finding_counts=dict(finding_counts),
        first_invalid_event_time_utc=first_invalid,
        last_invalid_event_time_utc=last_invalid,
        first_post_quarantine_event_time_utc=first_post,
    )


def adjudicate_dukascopy_batch_quarantine(
    batch_directory: Path,
    validation_report_path: Path,
    registry_path: Path,
) -> DukascopyBatchQuarantineReportV1:
    """Authorize an exact derived exclusion while leaving raw validation failed and immutable."""

    report = _load_batch_validation_report(validation_report_path)
    registry = _load_contract(
        registry_path,
        DukascopyKnownAnomalyRegistryV1,
        "known anomaly registry",
    )
    plan = _load_contract(
        batch_directory / "acquisition-plan.json",
        DukascopyAcquisitionPlanV1,
        "acquisition plan",
    )
    batch = _load_contract(
        batch_directory / "batch-manifest.json",
        DukascopyBatchManifestV1,
        "batch manifest",
    )
    assert isinstance(registry, DukascopyKnownAnomalyRegistryV1)
    assert isinstance(plan, DukascopyAcquisitionPlanV1)
    assert isinstance(batch, DukascopyBatchManifestV1)

    matching = [
        item
        for item in registry.entries
        if item.approved_plan_contract_sha256 == report.plan_contract_sha256
    ]
    if len(matching) != 1:
        raise DukascopyQuarantineInputError(
            "registry must contain exactly one entry for the validation report plan"
        )
    policy = matching[0]
    issues: list[str] = []

    def require(condition: bool, message: str) -> None:
        if not condition:
            issues.append(message)

    plan_path = batch_directory / "acquisition-plan.json"
    batch_path = batch_directory / "batch-manifest.json"
    validation_report_sha256 = sha256_file(validation_report_path)
    batch_manifest_sha256 = sha256_file(batch_path)
    require(not report.batch_passed, "raw batch unexpectedly passes; quarantine is not applicable")
    require(report.batch_run_id == batch.batch_run_id, "validation report batch UUID differs")
    require(
        report.batch_manifest_sha256 == batch_manifest_sha256,
        "validation report does not freeze the current batch manifest",
    )
    require(
        report.plan_file_sha256 == sha256_file(plan_path),
        "validation report does not freeze the current acquisition plan",
    )
    require(
        report.plan_contract_sha256 == plan.plan_contract_sha256,
        "validation report plan contract differs from the current plan",
    )
    require(
        report.expected_partition_count == len(plan.partitions)
        and report.validated_partition_count == len(plan.partitions),
        "validation report did not validate the complete partition grid",
    )
    require(
        report.boundary_pairs_checked == max(0, len(plan.partitions) - 1),
        "validation report did not check every adjacent partition boundary",
    )
    require(
        report.total_callback_count == batch.total_callback_count,
        "validation report callback count differs from the batch manifest",
    )

    actual_findings = {(item.code, item.severity): item.count for item in report.findings}
    expected_findings = {
        (item.code, item.severity): item.count for item in policy.expected_report_findings
    }
    expected_blocks = {
        item.code: item.count
        for item in policy.expected_report_findings
        if item.severity is DukascopyPilotFindingSeverity.BLOCK
    }
    require(
        actual_findings == expected_findings,
        "raw report findings do not exactly match policy",
    )

    summaries = {item.partition_id: item for item in batch.partitions}
    summary = summaries.get(policy.partition_id)
    if summary is None:
        raise DukascopyQuarantineInputError(
            f"batch is missing policy partition {policy.partition_id}"
        )
    planned = {item.partition_id: item for item in plan.partitions}.get(policy.partition_id)
    if planned is None:
        raise DukascopyQuarantineInputError(
            f"plan is missing policy partition {policy.partition_id}"
        )
    require(
        planned.requested_from_utc == policy.partition_requested_from_utc
        and planned.requested_to_exclusive_utc == policy.partition_requested_to_exclusive_utc,
        "policy partition interval differs from the acquisition plan",
    )
    ticks_path = batch_directory / summary.ticks_path
    require(ticks_path.is_file(), "policy partition tick file is missing")
    if not ticks_path.is_file():
        raise DukascopyQuarantineInputError("cannot scan missing policy partition tick file")
    actual_ticks_sha256 = sha256_file(ticks_path)
    require(
        actual_ticks_sha256 == policy.partition_ticks_sha256,
        "policy partition tick SHA-256 differs from the frozen anomaly fingerprint",
    )
    require(
        _sha256_gzip_payload(ticks_path) == policy.partition_csv_sha256,
        "policy partition decompressed SHA-256 differs from the frozen anomaly fingerprint",
    )
    require(
        ticks_path.stat().st_size == policy.partition_ticks_size_bytes,
        "policy partition compressed size differs from the frozen anomaly fingerprint",
    )
    require(
        summary.callback_count == policy.partition_callback_count,
        "policy partition callback count differs from the frozen anomaly fingerprint",
    )

    stats = _scan_partition(ticks_path, policy)
    require(
        stats.callback_count == policy.partition_callback_count,
        "streamed callback count differs from the policy",
    )
    require(
        stats.finding_counts == expected_blocks,
        "streamed quote-quality counts do not exactly match the policy",
    )
    require(
        stats.invalid_unique_row_count == policy.invalid_unique_row_count,
        "unique invalid-row count does not exactly match the policy",
    )
    require(
        stats.quarantined_row_count == policy.invalid_unique_row_count,
        "quarantine interval contains rows outside the exact invalid-row set",
    )
    require(
        stats.invalid_outside_quarantine_count == 0,
        "invalid rows exist outside the approved quarantine interval",
    )
    require(
        stats.first_invalid_event_time_utc == policy.first_invalid_event_time_utc,
        "first invalid event time differs from the policy",
    )
    require(
        stats.last_invalid_event_time_utc == policy.last_invalid_event_time_utc,
        "last invalid event time differs from the policy",
    )
    require(
        stats.first_post_quarantine_event_time_utc == policy.first_post_quarantine_event_time_utc,
        "first post-quarantine event time differs from the policy",
    )

    return DukascopyBatchQuarantineReportV1(
        batch_directory=str(batch_directory),
        batch_run_id=batch.batch_run_id,
        batch_manifest_sha256=batch_manifest_sha256,
        validation_report_sha256=validation_report_sha256,
        registry_contract_sha256=registry.registry_contract_sha256,
        anomaly_id=policy.anomaly_id,
        partition_id=policy.partition_id,
        partition_ticks_sha256=actual_ticks_sha256,
        raw_batch_passed=report.batch_passed,
        observation_count=len(policy.observations),
        quarantine_from_utc=policy.quarantine_from_utc,
        quarantine_to_exclusive_utc=policy.quarantine_to_exclusive_utc,
        quarantined_row_count=stats.quarantined_row_count,
        invalid_unique_row_count=stats.invalid_unique_row_count,
        remaining_callback_count=max(
            0,
            report.total_callback_count - stats.quarantined_row_count,
        ),
        findings=tuple(DukascopyQuarantineFindingV1(message=item) for item in issues),
    )
