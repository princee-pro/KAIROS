"""Fail-closed comparison of independently adjudicated Dukascopy batches."""

from __future__ import annotations

import json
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
    DukascopyBatchFindingV1,
    DukascopyBatchManifestV1,
    DukascopyPartitionComparisonV1,
    _compare_batch_payloads,
)
from kairos.data.dukascopy_jforex import (
    DukascopyPilotFindingSeverity,
    DukascopyPilotRevisionStatus,
)
from kairos.data.dukascopy_quarantine import (
    DukascopyBatchQuarantineReportV1,
    DukascopyKnownAnomalyRegistryV1,
    DukascopyQuarantineInputError,
    _load_batch_validation_report,
    adjudicate_dukascopy_batch_quarantine,
    load_dukascopy_quarantine_report,
)
from kairos.data.manifest import sha256_file

SHA256_PATTERN = r"^[0-9a-f]{64}$"


class DukascopyAdjudicatedComparisonInputError(ValueError):
    """Raised when adjudicated comparison evidence cannot be trusted."""


class DukascopyAdjudicatedBatchComparisonV1(StrictContract):
    """Complete raw-payload revision comparison under one exact quarantine policy."""

    schema_version: Literal["dukascopy_adjudicated_batch_comparison.v1"] = (
        "dukascopy_adjudicated_batch_comparison.v1"
    )
    comparison_scope: Literal["RAW_PROVIDER_PAYLOAD_INCLUDING_QUARANTINED_ROWS"] = (
        "RAW_PROVIDER_PAYLOAD_INCLUDING_QUARANTINED_ROWS"
    )
    left_batch_run_id: UUID
    right_batch_run_id: UUID
    left_batch_manifest_sha256: str = Field(pattern=SHA256_PATTERN)
    right_batch_manifest_sha256: str = Field(pattern=SHA256_PATTERN)
    left_validation_report_sha256: str = Field(pattern=SHA256_PATTERN)
    right_validation_report_sha256: str = Field(pattern=SHA256_PATTERN)
    left_adjudication_report_sha256: str = Field(pattern=SHA256_PATTERN)
    right_adjudication_report_sha256: str = Field(pattern=SHA256_PATTERN)
    registry_contract_sha256: str = Field(pattern=SHA256_PATTERN)
    plan_contract_sha256: str = Field(pattern=SHA256_PATTERN)
    anomaly_id: NonEmptyString
    partition_id: str = Field(pattern=PARTITION_ID_PATTERN)
    quarantine_from_utc: UtcDatetime
    quarantine_to_exclusive_utc: UtcDatetime
    quarantined_row_count_per_batch: int = Field(gt=0)
    left_raw_batch_passed: Literal[False] = False
    right_raw_batch_passed: Literal[False] = False
    left_adjudication_passed: Literal[True] = True
    right_adjudication_passed: Literal[True] = True
    raw_evidence_action: Literal["PRESERVE_UNCHANGED"] = "PRESERVE_UNCHANGED"
    revision_status: DukascopyPilotRevisionStatus
    byte_identical_partitions: int = Field(ge=0)
    semantically_identical_partitions: int = Field(ge=0)
    revised_partitions: int = Field(ge=0)
    partitions: tuple[DukascopyPartitionComparisonV1, ...]
    findings: tuple[DukascopyBatchFindingV1, ...]
    performance_research_ready: Literal[False] = False
    performance_research_blockers: tuple[NonEmptyString, ...] = (
        "DERIVED_QUARANTINE_DATASET_AND_LINEAGE_REQUIRED",
        "REGIME_COVERAGE_REVIEW_REQUIRED",
        "SEALED_HOLDOUT_COMMITMENT_REQUIRED",
    )

    @model_validator(mode="after")
    def validate_counts(self) -> DukascopyAdjudicatedBatchComparisonV1:
        compared = (
            self.byte_identical_partitions
            + self.semantically_identical_partitions
            + self.revised_partitions
        )
        if compared != len(self.partitions):
            raise ValueError("partition comparison counts must match the comparison rows")
        return self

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


def _load_contract(
    path: Path,
    model_type: type[StrictContract],
    label: str,
) -> StrictContract:
    try:
        return model_type.model_validate_json(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeError, ValidationError) as exc:
        raise DukascopyAdjudicatedComparisonInputError(f"invalid {label} {path}: {exc}") from exc


def _verify_payload_files(
    batch_directory: Path,
    batch: DukascopyBatchManifestV1,
) -> None:
    """Bind every compared payload to the frozen batch manifest before comparison."""

    try:
        for item in batch.partitions:
            ticks = batch_directory / item.ticks_path
            manifest = batch_directory / item.manifest_path
            if not ticks.is_file():
                raise DukascopyAdjudicatedComparisonInputError(
                    f"missing tick payload for {item.partition_id}"
                )
            if not manifest.is_file():
                raise DukascopyAdjudicatedComparisonInputError(
                    f"missing partition manifest for {item.partition_id}"
                )
            if ticks.stat().st_size != item.ticks_size_bytes:
                raise DukascopyAdjudicatedComparisonInputError(
                    f"tick size differs from the batch manifest for {item.partition_id}"
                )
            if sha256_file(ticks) != item.ticks_sha256:
                raise DukascopyAdjudicatedComparisonInputError(
                    f"tick SHA-256 differs from the batch manifest for {item.partition_id}"
                )
            if sha256_file(manifest) != item.partition_manifest_sha256:
                raise DukascopyAdjudicatedComparisonInputError(
                    "partition-manifest SHA-256 differs from the batch manifest "
                    f"for {item.partition_id}"
                )
    except OSError as exc:
        raise DukascopyAdjudicatedComparisonInputError(
            f"cannot verify batch payload files under {batch_directory}: {exc}"
        ) from exc


def _verify_adjudication(
    batch_directory: Path,
    validation_report_path: Path,
    adjudication_report_path: Path,
    registry_path: Path,
) -> tuple[
    DukascopyAcquisitionPlanV1,
    DukascopyBatchManifestV1,
    DukascopyBatchQuarantineReportV1,
]:
    try:
        saved = load_dukascopy_quarantine_report(adjudication_report_path)
        recomputed = adjudicate_dukascopy_batch_quarantine(
            batch_directory,
            validation_report_path,
            registry_path,
        )
        raw_report = _load_batch_validation_report(validation_report_path)
    except DukascopyQuarantineInputError as exc:
        raise DukascopyAdjudicatedComparisonInputError(str(exc)) from exc
    if saved != recomputed:
        raise DukascopyAdjudicatedComparisonInputError(
            f"saved adjudication does not match independent recomputation for {batch_directory}"
        )
    if not recomputed.adjudication_passed or not recomputed.derived_quarantine_authorized:
        raise DukascopyAdjudicatedComparisonInputError(
            f"quarantine adjudication did not pass for {batch_directory}"
        )
    if recomputed.raw_batch_passed or raw_report.batch_passed:
        raise DukascopyAdjudicatedComparisonInputError(
            f"raw batch unexpectedly passed for {batch_directory}"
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
    assert isinstance(plan, DukascopyAcquisitionPlanV1)
    assert isinstance(batch, DukascopyBatchManifestV1)
    _verify_payload_files(batch_directory, batch)
    return plan, batch, recomputed


def _finding(
    code: DukascopyBatchFindingCode,
    message: str,
) -> DukascopyBatchFindingV1:
    return DukascopyBatchFindingV1(
        code=code,
        severity=DukascopyPilotFindingSeverity.BLOCK,
        count=1,
        sample_messages=(message,),
    )


def compare_adjudicated_dukascopy_batches(
    left_batch_directory: Path,
    left_validation_report_path: Path,
    left_adjudication_report_path: Path,
    right_batch_directory: Path,
    right_validation_report_path: Path,
    right_adjudication_report_path: Path,
    registry_path: Path,
) -> DukascopyAdjudicatedBatchComparisonV1:
    """Compare two raw acquisitions after exact, independently rechecked adjudication."""

    registry = _load_contract(
        registry_path,
        DukascopyKnownAnomalyRegistryV1,
        "known anomaly registry",
    )
    assert isinstance(registry, DukascopyKnownAnomalyRegistryV1)
    left_plan, left_batch, left_adjudication = _verify_adjudication(
        left_batch_directory,
        left_validation_report_path,
        left_adjudication_report_path,
        registry_path,
    )
    right_plan, right_batch, right_adjudication = _verify_adjudication(
        right_batch_directory,
        right_validation_report_path,
        right_adjudication_report_path,
        registry_path,
    )

    findings: list[DukascopyBatchFindingV1] = []
    if left_batch.batch_run_id == right_batch.batch_run_id:
        findings.append(
            _finding(
                DukascopyBatchFindingCode.SAME_BATCH_RUN,
                "repeat comparison requires distinct batch_run_id values",
            )
        )
    if left_plan.plan_contract_sha256 != right_plan.plan_contract_sha256:
        findings.append(
            _finding(
                DukascopyBatchFindingCode.PLAN_MISMATCH,
                "batch acquisition plans are not semantically identical",
            )
        )
    quarantine_scope = (
        "registry_contract_sha256",
        "anomaly_id",
        "partition_id",
        "partition_ticks_sha256",
        "quarantine_from_utc",
        "quarantine_to_exclusive_utc",
        "quarantined_row_count",
        "invalid_unique_row_count",
    )
    if any(
        getattr(left_adjudication, name) != getattr(right_adjudication, name)
        for name in quarantine_scope
    ):
        findings.append(
            _finding(
                DukascopyBatchFindingCode.QUARANTINE_SCOPE_MISMATCH,
                "batch adjudications do not use one exact quarantine scope",
            )
        )

    partitions: tuple[DukascopyPartitionComparisonV1, ...] = ()
    byte_identical = semantically_identical = revised = 0
    if findings:
        revision_status = DukascopyPilotRevisionStatus.NOT_COMPARABLE
    else:
        try:
            (
                revision_status,
                byte_identical,
                semantically_identical,
                revised,
                partitions,
                payload_findings,
            ) = _compare_batch_payloads(
                left_batch_directory,
                left_batch,
                right_batch_directory,
                right_batch,
            )
        except ValueError as exc:
            raise DukascopyAdjudicatedComparisonInputError(str(exc)) from exc
        findings.extend(payload_findings)

    return DukascopyAdjudicatedBatchComparisonV1(
        left_batch_run_id=left_batch.batch_run_id,
        right_batch_run_id=right_batch.batch_run_id,
        left_batch_manifest_sha256=sha256_file(left_batch_directory / "batch-manifest.json"),
        right_batch_manifest_sha256=sha256_file(right_batch_directory / "batch-manifest.json"),
        left_validation_report_sha256=sha256_file(left_validation_report_path),
        right_validation_report_sha256=sha256_file(right_validation_report_path),
        left_adjudication_report_sha256=sha256_file(left_adjudication_report_path),
        right_adjudication_report_sha256=sha256_file(right_adjudication_report_path),
        registry_contract_sha256=registry.registry_contract_sha256,
        plan_contract_sha256=left_plan.plan_contract_sha256,
        anomaly_id=left_adjudication.anomaly_id,
        partition_id=left_adjudication.partition_id,
        quarantine_from_utc=left_adjudication.quarantine_from_utc,
        quarantine_to_exclusive_utc=left_adjudication.quarantine_to_exclusive_utc,
        quarantined_row_count_per_batch=left_adjudication.quarantined_row_count,
        revision_status=revision_status,
        byte_identical_partitions=byte_identical,
        semantically_identical_partitions=semantically_identical,
        revised_partitions=revised,
        partitions=partitions,
        findings=tuple(findings),
    )


def load_adjudicated_dukascopy_comparison(
    path: Path,
) -> DukascopyAdjudicatedBatchComparisonV1:
    """Load a saved comparison and verify its serialized computed outcomes."""

    sentinel = object()
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
        if not isinstance(payload, dict):
            raise ValueError("comparison root must be a JSON object")
        serialized_comparison = payload.pop("comparison_passed", sentinel)
        serialized_revision = payload.pop("revision_gate_passed", sentinel)
        report = DukascopyAdjudicatedBatchComparisonV1.model_validate(payload)
        for name, serialized, recomputed in (
            ("comparison_passed", serialized_comparison, report.comparison_passed),
            ("revision_gate_passed", serialized_revision, report.revision_gate_passed),
        ):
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
        raise DukascopyAdjudicatedComparisonInputError(
            f"invalid adjudicated batch comparison {path}: {exc}"
        ) from exc
