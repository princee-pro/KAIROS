"""Create-once, fail-closed materialization of the canonical Dukascopy research view."""

from __future__ import annotations

import csv
import gzip
import hashlib
import io
import json
import os
import re
import shutil
import subprocess
from datetime import UTC, datetime
from decimal import Decimal, InvalidOperation
from pathlib import Path, PurePosixPath
from typing import Literal
from uuid import UUID, uuid4

from pydantic import Field, ValidationError, computed_field, model_validator

from kairos.contracts import StrictContract
from kairos.contracts.types import UtcDatetime
from kairos.data.dukascopy_batch import (
    DukascopyAcquisitionPlanV1,
    DukascopyBatchManifestV1,
    DukascopyBatchPartitionV1,
    DukascopyPartitionManifestV1,
    DukascopyPartitionPlanV1,
)
from kairos.data.dukascopy_canonical import (
    DukascopyCanonicalSelectionInputError,
    DukascopyCanonicalSourceDecisionV1,
    verify_dukascopy_canonical_source_decision,
)
from kairos.data.dukascopy_derived import (
    APPROVED_FROM_UTC,
    APPROVED_TO_EXCLUSIVE_UTC,
    DEVELOPMENT_TO_EXCLUSIVE_UTC,
    EXPECTED_DEVELOPMENT_PARTITIONS,
    EXPECTED_HOLDOUT_PARTITIONS,
    EXPECTED_INCLUDED_PARTITIONS,
    EXPECTED_PRE_HOLDOUT_PARTITIONS,
    EXPECTED_SOURCE_PARTITIONS,
    HOLDOUT_FROM_UTC,
    DukascopyDerivedLineageInputError,
    DukascopyDerivedLineagePlanV1,
    DukascopyDerivedPartitionAction,
    DukascopyDerivedPartitionLineageV1,
    DukascopyPartitionResearchRole,
    DukascopyQuarantineTransformV1,
    load_dukascopy_derived_lineage_plan,
)
from kairos.data.dukascopy_jforex import EXPECTED_HEADER
from kairos.data.manifest import sha256_file

SHA256_PATTERN = r"^[0-9a-f]{64}$"
CANONICAL_BATCH_RUN_ID = UUID("a050ef31-1133-4afe-b833-aecfc0cb6a1a")
CORROBORATING_BATCH_RUN_ID = UUID("ea2f9510-7f20-4c6a-b3f7-c5c04c499685")
CANONICAL_DECISION_FILE_SHA256 = "69e4c814e54472a679f55f483fac4f59c72a517c679d42de192437b601613863"
CANONICAL_COMPARISON_FILE_SHA256 = (
    "e6c1538059a6d3f842fafc7e135bf2219225d441b074dc9e108f15c5c345294b"
)
CANONICAL_LINEAGE_FILE_SHA256 = "101b31a51214514d7c3650f89e55151a8c9ac2d13a6386dc57014ff1f61ee668"
CANONICAL_LINEAGE_CONTRACT_SHA256 = (
    "7980ca27edc4f3f236bedeb21a397f86687e29ec7cc37740af0ed14f52abd582"
)
CANONICAL_DECISION_CONTRACT_SHA256 = (
    "c560a2abb4ded26c1432ddec4f0ec36a8c22e84645d6b841110b612a892e407f"
)
CANONICAL_SOURCE_BATCH_MANIFEST_SHA256 = (
    "18a3cc1699eff7387a173aee80d05912405c572b0acaa6d7b9cf8d87e5578563"
)
CANONICAL_SOURCE_PLAN_FILE_SHA256 = (
    "8bc559e0c3869d043777c268dead55011083ace84176f4448d31ef288a704393"
)
CANONICAL_QUARANTINE_PARTITION_ID = "p00509_20241007_20241014"
CANONICAL_QUARANTINE_FROM_UTC = datetime(2024, 10, 9, 23, 5, tzinfo=UTC)
CANONICAL_QUARANTINE_TO_EXCLUSIVE_UTC = datetime(2024, 10, 10, 1, 0, 0, 55_000, tzinfo=UTC)
CANONICAL_QUARANTINED_ROW_COUNT = 5_536
CANONICAL_SOURCE_BATCH_CALLBACK_COUNT = 304_218_623
CANONICAL_INCLUDED_SOURCE_CALLBACK_COUNT = 280_876_339
CANONICAL_DERIVED_CALLBACK_COUNT = 280_870_803
CANONICAL_DECISION_SERIALIZATION = "LEGACY_WINDOWS_CRLF_EQUIVALENT"
CANONICAL_BATCH_INTERVAL_DIRECTORY = "20150105_20260105_p7d"


class DukascopyMaterializationInputError(ValueError):
    """Raised when canonical materialization cannot be proven safe."""


class DukascopyMaterializationPinsV1(StrictContract):
    canonical_batch_run_id: UUID = CANONICAL_BATCH_RUN_ID
    corroborating_batch_run_id: UUID = CORROBORATING_BATCH_RUN_ID
    canonical_decision_file_sha256: str = Field(
        default=CANONICAL_DECISION_FILE_SHA256, pattern=SHA256_PATTERN
    )
    comparison_report_sha256: str = Field(
        default=CANONICAL_COMPARISON_FILE_SHA256, pattern=SHA256_PATTERN
    )
    lineage_plan_sha256: str = Field(default=CANONICAL_LINEAGE_FILE_SHA256, pattern=SHA256_PATTERN)
    lineage_contract_sha256: str = Field(
        default=CANONICAL_LINEAGE_CONTRACT_SHA256, pattern=SHA256_PATTERN
    )
    canonical_decision_contract_sha256: str = Field(
        default=CANONICAL_DECISION_CONTRACT_SHA256, pattern=SHA256_PATTERN
    )
    source_batch_manifest_sha256: str = Field(
        default=CANONICAL_SOURCE_BATCH_MANIFEST_SHA256, pattern=SHA256_PATTERN
    )
    source_plan_file_sha256: str = Field(
        default=CANONICAL_SOURCE_PLAN_FILE_SHA256, pattern=SHA256_PATTERN
    )
    quarantine_partition_id: str = CANONICAL_QUARANTINE_PARTITION_ID
    quarantine_from_utc: UtcDatetime = CANONICAL_QUARANTINE_FROM_UTC
    quarantine_to_exclusive_utc: UtcDatetime = CANONICAL_QUARANTINE_TO_EXCLUSIVE_UTC
    quarantined_row_count: int = Field(default=CANONICAL_QUARANTINED_ROW_COUNT, gt=0)
    source_batch_callback_count: int = Field(default=CANONICAL_SOURCE_BATCH_CALLBACK_COUNT, gt=0)
    included_source_callback_count: int = Field(
        default=CANONICAL_INCLUDED_SOURCE_CALLBACK_COUNT, gt=0
    )
    derived_callback_count: int = Field(default=CANONICAL_DERIVED_CALLBACK_COUNT, gt=0)

    @model_validator(mode="after")
    def validate_quarantine_pin(self) -> DukascopyMaterializationPinsV1:
        if self.quarantine_to_exclusive_utc <= self.quarantine_from_utc:
            raise ValueError("quarantine pin must define a positive interval")
        if self.derived_callback_count != (
            self.included_source_callback_count - self.quarantined_row_count
        ):
            raise ValueError("pinned callback totals do not match quarantine row count")
        if self.source_batch_callback_count <= self.included_source_callback_count:
            raise ValueError("source callback total must include the sealed holdout")
        return self


class DukascopyMaterializedPartitionV1(StrictContract):
    partition_index: int = Field(ge=0)
    partition_id: str
    requested_from_utc: UtcDatetime
    requested_to_exclusive_utc: UtcDatetime
    research_role: DukascopyPartitionResearchRole
    action: DukascopyDerivedPartitionAction
    ticks_path: str
    ticks_size_bytes: int = Field(ge=0)
    ticks_sha256: str = Field(pattern=SHA256_PATTERN)
    source_ticks_sha256: str = Field(pattern=SHA256_PATTERN)
    source_manifest_sha256: str = Field(pattern=SHA256_PATTERN)
    source_callback_count: int = Field(ge=0)
    derived_callback_count: int = Field(ge=0)

    @model_validator(mode="after")
    def validate_partition(self) -> DukascopyMaterializedPartitionV1:
        expected_id = (
            f"p{self.partition_index:05d}_"
            f"{self.requested_from_utc:%Y%m%d}_{self.requested_to_exclusive_utc:%Y%m%d}"
        )
        if self.partition_id != expected_id:
            raise ValueError(f"partition_id must be {expected_id}")
        expected_path = f"partitions/{self.partition_id}/ticks.csv.gz"
        if self.ticks_path != expected_path:
            raise ValueError(f"ticks_path must be {expected_path}")
        if self.action is DukascopyDerivedPartitionAction.PASS_THROUGH:
            if self.source_callback_count != self.derived_callback_count:
                raise ValueError("pass-through callback counts must match")
            if self.ticks_sha256 != self.source_ticks_sha256:
                raise ValueError("pass-through ticks must remain byte-identical")
        elif self.derived_callback_count >= self.source_callback_count:
            raise ValueError("quarantined partition must exclude callbacks")
        return self


class DukascopyMaterializedDatasetManifestV1(StrictContract):
    schema_version: Literal["dukascopy_canonical_derived_dataset.v1"] = (
        "dukascopy_canonical_derived_dataset.v1"
    )
    source: Literal["dukascopy-jforex-history"] = "dukascopy-jforex-history"
    instrument: Literal["EUR/USD"] = "EUR/USD"
    materialization_state: Literal["MATERIALIZED"] = "MATERIALIZED"
    canonical_batch_run_id: UUID
    corroborating_batch_run_id: UUID
    canonical_decision_file_sha256: str = Field(pattern=SHA256_PATTERN)
    canonical_decision_contract_sha256: str = Field(pattern=SHA256_PATTERN)
    comparison_report_sha256: str = Field(pattern=SHA256_PATTERN)
    lineage_plan_sha256: str = Field(pattern=SHA256_PATTERN)
    lineage_contract_sha256: str = Field(pattern=SHA256_PATTERN)
    source_batch_manifest_sha256: str = Field(pattern=SHA256_PATTERN)
    source_plan_file_sha256: str = Field(pattern=SHA256_PATTERN)
    approved_from_utc: UtcDatetime
    holdout_from_utc: UtcDatetime
    approved_to_exclusive_utc: UtcDatetime
    source_partition_count: int = Field(gt=0)
    included_partition_count: int = Field(gt=0)
    sealed_holdout_partition_count: int = Field(gt=0)
    source_batch_callback_count: int = Field(gt=0)
    included_source_callback_count: int = Field(ge=0)
    derived_callback_count: int = Field(ge=0)
    quarantine_transform: DukascopyQuarantineTransformV1
    partitions: tuple[DukascopyMaterializedPartitionV1, ...] = Field(min_length=1)
    raw_evidence_action: Literal["PRESERVE_BOTH_UNCHANGED"] = "PRESERVE_BOTH_UNCHANGED"
    holdout_action: Literal["DO_NOT_READ_OR_MATERIALIZE"] = "DO_NOT_READ_OR_MATERIALIZE"
    interpolation_applied: Literal[False] = False
    forward_fill_applied: Literal[False] = False
    synthetic_replacement_applied: Literal[False] = False
    quote_repair_applied: Literal[False] = False
    time_compression_applied: Literal[False] = False
    performance_research_ready: Literal[False] = False
    performance_research_blockers: tuple[str, ...] = (
        "DERIVED_DATASET_INDEPENDENT_VALIDATION_REQUIRED",
        "REGIME_COVERAGE_REVIEW_REQUIRED",
        "SEALED_HOLDOUT_COMMITMENT_REQUIRED",
    )

    @model_validator(mode="after")
    def validate_manifest(self) -> DukascopyMaterializedDatasetManifestV1:
        if (self.approved_from_utc, self.holdout_from_utc, self.approved_to_exclusive_utc) != (
            APPROVED_FROM_UTC,
            HOLDOUT_FROM_UTC,
            APPROVED_TO_EXCLUSIVE_UTC,
        ):
            raise ValueError("approved dataset boundaries changed")
        if (
            self.source_partition_count,
            self.included_partition_count,
            self.sealed_holdout_partition_count,
        ) != (
            EXPECTED_SOURCE_PARTITIONS,
            EXPECTED_INCLUDED_PARTITIONS,
            EXPECTED_HOLDOUT_PARTITIONS,
        ):
            raise ValueError("approved partition counts changed")
        if len(self.partitions) != EXPECTED_INCLUDED_PARTITIONS:
            raise ValueError("materialized dataset must contain 522 partitions")
        if tuple(item.partition_index for item in self.partitions) != tuple(
            range(EXPECTED_INCLUDED_PARTITIONS)
        ):
            raise ValueError("materialized partition indices must be contiguous")
        if self.partitions[0].requested_from_utc != APPROVED_FROM_UTC:
            raise ValueError("materialized dataset must begin at the approved start")
        if self.partitions[-1].requested_to_exclusive_utc != HOLDOUT_FROM_UTC:
            raise ValueError("materialized dataset must stop at the sealed holdout")
        for previous, current in zip(self.partitions, self.partitions[1:], strict=False):
            if previous.requested_to_exclusive_utc != current.requested_from_utc:
                raise ValueError("materialized partitions must be exactly adjacent")
        if any(item.requested_from_utc >= HOLDOUT_FROM_UTC for item in self.partitions):
            raise ValueError("sealed holdout partition entered materialized manifest")
        development_count = sum(
            item.research_role is DukascopyPartitionResearchRole.DEVELOPMENT
            for item in self.partitions
        )
        pre_holdout_count = sum(
            item.research_role is DukascopyPartitionResearchRole.PRE_HOLDOUT_VALIDATION
            for item in self.partitions
        )
        if (development_count, pre_holdout_count) != (
            EXPECTED_DEVELOPMENT_PARTITIONS,
            EXPECTED_PRE_HOLDOUT_PARTITIONS,
        ):
            raise ValueError("materialized research-role partition counts changed")
        for item in self.partitions:
            expected_role = (
                DukascopyPartitionResearchRole.DEVELOPMENT
                if item.requested_to_exclusive_utc <= DEVELOPMENT_TO_EXCLUSIVE_UTC
                else DukascopyPartitionResearchRole.PRE_HOLDOUT_VALIDATION
            )
            if item.research_role is not expected_role:
                raise ValueError("materialized partition role does not match its interval")
        if self.included_source_callback_count != sum(
            item.source_callback_count for item in self.partitions
        ):
            raise ValueError("included source callback total is inconsistent")
        if self.source_batch_callback_count <= self.included_source_callback_count:
            raise ValueError("source callback total must include the sealed holdout")
        if self.derived_callback_count != sum(
            item.derived_callback_count for item in self.partitions
        ):
            raise ValueError("derived callback total is inconsistent")
        transformed = tuple(
            item
            for item in self.partitions
            if item.action is DukascopyDerivedPartitionAction.EXCLUDE_HALF_OPEN_INTERVAL
        )
        if len(transformed) != 1 or transformed[0].partition_id != (
            self.quarantine_transform.partition_id
        ):
            raise ValueError("materialized quarantine transform differs from lineage")
        excluded = transformed[0].source_callback_count - transformed[0].derived_callback_count
        if excluded != self.quarantine_transform.excluded_row_count:
            raise ValueError("materialized quarantine exclusion count differs from lineage")
        return self

    @computed_field  # type: ignore[prop-decorator]
    @property
    def dataset_contract_sha256(self) -> str:
        document = self.model_dump(
            mode="json",
            exclude={"dataset_contract_sha256"},
            exclude_computed_fields=True,
        )
        encoded = json.dumps(document, sort_keys=True, separators=(",", ":"))
        return hashlib.sha256(encoded.encode("utf-8")).hexdigest()


class DukascopyMaterializedDatasetValidationReportV1(StrictContract):
    schema_version: Literal["dukascopy_materialized_validation.v1"] = (
        "dukascopy_materialized_validation.v1"
    )
    dataset_manifest_sha256: str = Field(pattern=SHA256_PATTERN)
    dataset_contract_sha256: str = Field(pattern=SHA256_PATTERN)
    validated_partition_count: int = Field(ge=0)
    validated_callback_count: int = Field(ge=0)
    quarantined_row_count: int = Field(ge=0)
    findings: tuple[str, ...] = ()
    validation_passed: bool
    raw_evidence_read: Literal[False] = False
    holdout_payload_read: Literal[False] = False
    performance_research_ready: Literal[False] = False
    performance_research_blockers: tuple[str, ...] = (
        "REGIME_COVERAGE_REVIEW_REQUIRED",
        "SEALED_HOLDOUT_COMMITMENT_REQUIRED",
    )

    @model_validator(mode="after")
    def validate_report(self) -> DukascopyMaterializedDatasetValidationReportV1:
        if self.validation_passed != (not self.findings):
            raise ValueError("validation_passed must reflect findings")
        if (
            self.validation_passed
            and self.validated_partition_count != EXPECTED_INCLUDED_PARTITIONS
        ):
            raise ValueError("passed validation must cover all 522 included partitions")
        return self


class DukascopyMaterializationPreflightV1(StrictContract):
    """Read-only proof that the pinned production inputs and destinations are safe."""

    schema_version: Literal["dukascopy_materialization_preflight.v1"] = (
        "dukascopy_materialization_preflight.v1"
    )
    preflight_passed: Literal[True] = True
    repository_commit: str = Field(pattern=r"^[0-9a-f]{40}$")
    repository_clean: Literal[True] = True
    canonical_decision_file_sha256: str = Field(pattern=SHA256_PATTERN)
    canonical_decision_serialization: Literal["LEGACY_WINDOWS_CRLF_EQUIVALENT"]
    canonical_batch_run_id: UUID
    corroborating_batch_run_id: UUID
    revision_status: Literal["BYTE_IDENTICAL"] = "BYTE_IDENTICAL"
    byte_identical_partition_count: Literal[574] = 574
    source_plan_partition_metadata_count: Literal[574] = 574
    source_batch_partition_metadata_count: Literal[574] = 574
    included_partition_count: Literal[522] = 522
    sealed_holdout_partition_count: Literal[52] = 52
    quarantined_row_count: Literal[5536] = 5536
    repository_root: str
    raw_acquisition_root: str
    canonical_batch_directory: str
    lineage_plan: str
    canonical_decision: str
    derived_dataset_destination: str
    independent_validation_report_destination: str
    raw_evidence_action: Literal["PRESERVE_BOTH_UNCHANGED"] = "PRESERVE_BOTH_UNCHANGED"
    holdout_action: Literal["DO_NOT_READ_OR_MATERIALIZE"] = "DO_NOT_READ_OR_MATERIALIZE"
    source_payload_read: Literal[False] = False
    holdout_payload_read: Literal[False] = False
    filesystem_changes_performed: Literal[False] = False
    materialization_authorized: Literal[True] = True
    production_materialization_executed: Literal[False] = False
    separate_materialization_review_required: Literal[True] = True
    performance_research_ready: Literal[False] = False


def _expected_decision(pins: DukascopyMaterializationPinsV1) -> DukascopyCanonicalSourceDecisionV1:
    return DukascopyCanonicalSourceDecisionV1(
        canonical_batch_run_id=pins.canonical_batch_run_id,
        corroborating_batch_run_id=pins.corroborating_batch_run_id,
        byte_identical_partition_count=EXPECTED_SOURCE_PARTITIONS,
        source_partition_count=EXPECTED_SOURCE_PARTITIONS,
        included_partition_count=EXPECTED_INCLUDED_PARTITIONS,
        sealed_holdout_partition_count=EXPECTED_HOLDOUT_PARTITIONS,
        comparison_report_sha256=pins.comparison_report_sha256,
        lineage_plan_sha256=pins.lineage_plan_sha256,
        lineage_contract_sha256=pins.lineage_contract_sha256,
    )


def _verify_lineage_pins(
    lineage: DukascopyDerivedLineagePlanV1, pins: DukascopyMaterializationPinsV1
) -> None:
    transform = lineage.quarantine_transform
    checks = (
        (lineage.source_batch_manifest_sha256, pins.source_batch_manifest_sha256, "batch manifest"),
        (lineage.source_plan_file_sha256, pins.source_plan_file_sha256, "source plan"),
        (transform.partition_id, pins.quarantine_partition_id, "quarantine partition"),
        (transform.quarantine_from_utc, pins.quarantine_from_utc, "quarantine lower bound"),
        (
            transform.quarantine_to_exclusive_utc,
            pins.quarantine_to_exclusive_utc,
            "quarantine upper bound",
        ),
        (transform.excluded_row_count, pins.quarantined_row_count, "quarantine row count"),
        (
            lineage.source_batch_callback_count,
            pins.source_batch_callback_count,
            "source batch callback count",
        ),
        (
            lineage.included_source_callback_count,
            pins.included_source_callback_count,
            "included source callback count",
        ),
        (lineage.derived_callback_count, pins.derived_callback_count, "derived callback count"),
    )
    for actual, expected, label in checks:
        if actual != expected:
            raise DukascopyMaterializationInputError(f"{label} differs from the frozen pin")


def _verify_manifest_pins(
    manifest: DukascopyMaterializedDatasetManifestV1,
    pins: DukascopyMaterializationPinsV1,
) -> None:
    transform = manifest.quarantine_transform
    checks = (
        (manifest.canonical_batch_run_id, pins.canonical_batch_run_id, "canonical batch"),
        (
            manifest.corroborating_batch_run_id,
            pins.corroborating_batch_run_id,
            "corroborating batch",
        ),
        (
            manifest.canonical_decision_file_sha256,
            pins.canonical_decision_file_sha256,
            "canonical decision file",
        ),
        (
            manifest.canonical_decision_contract_sha256,
            pins.canonical_decision_contract_sha256,
            "canonical decision contract",
        ),
        (manifest.comparison_report_sha256, pins.comparison_report_sha256, "comparison report"),
        (manifest.lineage_plan_sha256, pins.lineage_plan_sha256, "lineage plan"),
        (manifest.lineage_contract_sha256, pins.lineage_contract_sha256, "lineage contract"),
        (
            manifest.source_batch_manifest_sha256,
            pins.source_batch_manifest_sha256,
            "source batch manifest",
        ),
        (manifest.source_plan_file_sha256, pins.source_plan_file_sha256, "source plan"),
        (transform.partition_id, pins.quarantine_partition_id, "quarantine partition"),
        (transform.quarantine_from_utc, pins.quarantine_from_utc, "quarantine lower bound"),
        (
            transform.quarantine_to_exclusive_utc,
            pins.quarantine_to_exclusive_utc,
            "quarantine upper bound",
        ),
        (transform.excluded_row_count, pins.quarantined_row_count, "quarantine row count"),
        (
            manifest.source_batch_callback_count,
            pins.source_batch_callback_count,
            "source batch callback count",
        ),
        (
            manifest.included_source_callback_count,
            pins.included_source_callback_count,
            "included source callback count",
        ),
        (manifest.derived_callback_count, pins.derived_callback_count, "derived callback count"),
    )
    for actual, expected, label in checks:
        if actual != expected:
            raise DukascopyMaterializationInputError(f"{label} differs from the frozen pin")


def _safe_path(root: Path, relative: str) -> Path:
    posix_path = PurePosixPath(relative)
    if posix_path.is_absolute() or not posix_path.parts or ".." in posix_path.parts:
        raise DukascopyMaterializationInputError(f"unsafe source path: {relative}")
    candidate = root.joinpath(*posix_path.parts)
    current = root
    for part in posix_path.parts:
        current /= part
        if current.is_symlink() or current.is_junction():
            raise DukascopyMaterializationInputError(
                f"source path contains a symbolic link or junction: {relative}"
            )
    try:
        resolved_root = root.resolve(strict=True)
        resolved = candidate.resolve(strict=True)
    except OSError as exc:
        raise DukascopyMaterializationInputError(
            f"cannot resolve source path {relative}: {exc}"
        ) from exc
    if not resolved.is_relative_to(resolved_root) or not resolved.is_file():
        raise DukascopyMaterializationInputError(f"source path escapes batch root: {relative}")
    return resolved


def _load_json_contract[ContractT: StrictContract](
    path: Path, contract_type: type[ContractT], label: str
) -> ContractT:
    try:
        return contract_type.model_validate_json(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeError, ValidationError) as exc:
        raise DukascopyMaterializationInputError(f"invalid {label}: {exc}") from exc


def _load_source_metadata(
    batch_directory: Path,
    lineage: DukascopyDerivedLineagePlanV1,
    pins: DukascopyMaterializationPinsV1,
) -> tuple[
    dict[int, DukascopyPartitionPlanV1],
    dict[int, DukascopyBatchPartitionV1],
]:
    plan_path = _safe_path(batch_directory, "acquisition-plan.json")
    manifest_path = _safe_path(batch_directory, "batch-manifest.json")
    if sha256_file(plan_path) != pins.source_plan_file_sha256:
        raise DukascopyMaterializationInputError("canonical source plan file changed")
    if sha256_file(manifest_path) != pins.source_batch_manifest_sha256:
        raise DukascopyMaterializationInputError("canonical source batch manifest changed")
    plan = _load_json_contract(plan_path, DukascopyAcquisitionPlanV1, "source plan")
    batch = _load_json_contract(manifest_path, DukascopyBatchManifestV1, "source batch manifest")
    if (
        plan.plan_contract_sha256 != lineage.source_plan_contract_sha256
        or plan.requested_from_utc != APPROVED_FROM_UTC
        or plan.requested_to_exclusive_utc != APPROVED_TO_EXCLUSIVE_UTC
        or plan.partition_days != 7
        or len(plan.partitions) != EXPECTED_SOURCE_PARTITIONS
    ):
        raise DukascopyMaterializationInputError("source plan semantics changed")
    if (
        batch.batch_run_id != pins.canonical_batch_run_id
        or batch.plan_file_sha256 != pins.source_plan_file_sha256
        or batch.requested_from_utc != APPROVED_FROM_UTC
        or batch.requested_to_exclusive_utc != APPROVED_TO_EXCLUSIVE_UTC
        or batch.partition_days != 7
        or not batch.all_partitions_loaded
        or batch.partition_count != EXPECTED_SOURCE_PARTITIONS
        or batch.total_callback_count != pins.source_batch_callback_count
    ):
        raise DukascopyMaterializationInputError("source batch semantics changed")
    plan_by_index = {item.partition_index: item for item in plan.partitions}
    batch_by_index = {item.partition_index: item for item in batch.partitions}
    if len(plan_by_index) != EXPECTED_SOURCE_PARTITIONS or len(batch_by_index) != (
        EXPECTED_SOURCE_PARTITIONS
    ):
        raise DukascopyMaterializationInputError("source metadata partition indices changed")
    for index in range(EXPECTED_SOURCE_PARTITIONS):
        planned = plan_by_index[index]
        summary = batch_by_index[index]
        expected_prefix = f"partitions/{planned.partition_id}"
        if (
            planned.partition_id != summary.partition_id
            or summary.ticks_path != f"{expected_prefix}/ticks.csv.gz"
            or summary.manifest_path != f"{expected_prefix}/partition-manifest.json"
            or not summary.all_data_loaded
        ):
            raise DukascopyMaterializationInputError(
                f"source metadata mismatch for partition {index}"
            )
    return plan_by_index, batch_by_index


def _git_read(repository_root: Path, *arguments: str) -> str:
    environment = os.environ.copy()
    environment["GIT_OPTIONAL_LOCKS"] = "0"
    command = [
        "git",
        "--no-optional-locks",
        "-c",
        "core.fsmonitor=false",
        "-C",
        str(repository_root),
        *arguments,
    ]
    try:
        completed = subprocess.run(
            command,
            check=False,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="strict",
            env=environment,
            timeout=30,
        )
    except (OSError, subprocess.SubprocessError, UnicodeError) as exc:
        raise DukascopyMaterializationInputError(f"cannot inspect repository: {exc}") from exc
    if completed.returncode != 0:
        detail = completed.stderr.strip() or "git command failed"
        raise DukascopyMaterializationInputError(f"cannot inspect repository: {detail}")
    return completed.stdout.rstrip("\r\n")


def _require_absolute_path(path: Path, label: str) -> None:
    if not path.is_absolute() or ".." in path.parts:
        raise DukascopyMaterializationInputError(
            f"{label} must be an absolute path without parent traversal"
        )


def _resolve_existing_path(path: Path, label: str, *, directory: bool) -> Path:
    _require_absolute_path(path, label)
    try:
        resolved = path.resolve(strict=True)
    except (OSError, RuntimeError) as exc:
        raise DukascopyMaterializationInputError(f"required {label} is missing: {exc}") from exc
    valid = resolved.is_dir() if directory else resolved.is_file()
    if not valid:
        expected = "directory" if directory else "file"
        raise DukascopyMaterializationInputError(f"required {label} is not a {expected}")
    return resolved


def _resolve_new_destination(path: Path, label: str) -> Path:
    _require_absolute_path(path, label)
    if os.path.lexists(path):
        raise DukascopyMaterializationInputError(f"{label} already exists; refusing overwrite")
    ancestor = path.parent
    while not os.path.lexists(ancestor):
        if ancestor == ancestor.parent:
            raise DukascopyMaterializationInputError(
                f"cannot resolve an existing parent for {label}"
            )
        ancestor = ancestor.parent
    try:
        resolved_ancestor = ancestor.resolve(strict=True)
        resolved = path.resolve(strict=False)
    except (OSError, RuntimeError) as exc:
        raise DukascopyMaterializationInputError(f"cannot resolve {label}: {exc}") from exc
    if not resolved_ancestor.is_dir():
        raise DukascopyMaterializationInputError(f"existing parent for {label} is not a directory")
    return resolved


def _paths_overlap(left: Path, right: Path) -> bool:
    return left == right or left.is_relative_to(right) or right.is_relative_to(left)


def _verify_preflight_source_metadata(
    batch_directory: Path,
    lineage: DukascopyDerivedLineagePlanV1,
    plan_by_index: dict[int, DukascopyPartitionPlanV1],
    batch_by_index: dict[int, DukascopyBatchPartitionV1],
) -> None:
    source_indices = set(range(EXPECTED_SOURCE_PARTITIONS))
    included_indices = set(range(EXPECTED_INCLUDED_PARTITIONS))
    holdout_indices = set(range(EXPECTED_INCLUDED_PARTITIONS, EXPECTED_SOURCE_PARTITIONS))
    actual_included = {item.partition_index for item in lineage.partitions}
    if set(plan_by_index) != source_indices or set(batch_by_index) != source_indices:
        raise DukascopyMaterializationInputError(
            "source plan and batch must each contain exactly 574 metadata entries"
        )
    if actual_included != included_indices or source_indices - actual_included != holdout_indices:
        raise DukascopyMaterializationInputError(
            "lineage must include exactly 522 partitions and seal exactly 52 holdout partitions"
        )

    for partition in lineage.partitions:
        planned = plan_by_index[partition.partition_index]
        summary = batch_by_index[partition.partition_index]
        expected_prefix = f"partitions/{partition.partition_id}"
        if (
            planned.partition_id != partition.partition_id
            or planned.requested_from_utc != partition.requested_from_utc
            or planned.requested_to_exclusive_utc != partition.requested_to_exclusive_utc
            or summary.partition_id != partition.partition_id
            or partition.source_ticks_path != f"{expected_prefix}/ticks.csv.gz"
            or partition.source_manifest_path != f"{expected_prefix}/partition-manifest.json"
            or summary.ticks_path != partition.source_ticks_path
            or summary.manifest_path != partition.source_manifest_path
            or summary.ticks_size_bytes != partition.source_ticks_size_bytes
            or summary.ticks_sha256 != partition.source_ticks_sha256
            or summary.partition_manifest_sha256 != partition.source_manifest_sha256
            or summary.callback_count != partition.source_callback_count
            or partition.requested_from_utc >= lineage.holdout_from_utc
        ):
            raise DukascopyMaterializationInputError(
                f"included source metadata mismatch for partition {partition.partition_index}"
            )
        ticks = _safe_path(batch_directory, partition.source_ticks_path)
        _safe_path(batch_directory, partition.source_manifest_path)
        if ticks.stat().st_size != partition.source_ticks_size_bytes:
            raise DukascopyMaterializationInputError(
                f"included source tick size changed for {partition.partition_id}"
            )


def _verify_repository_state(
    repository_root: Path, expected_repository_commit: str
) -> tuple[Path, str]:
    if re.fullmatch(r"[0-9a-f]{40}", expected_repository_commit) is None:
        raise DukascopyMaterializationInputError(
            "expected repository commit must be an exact lowercase 40-character SHA"
        )
    resolved_repository = _resolve_existing_path(repository_root, "repository root", directory=True)
    top_level_text = _git_read(resolved_repository, "rev-parse", "--show-toplevel")
    try:
        top_level = Path(top_level_text).resolve(strict=True)
    except (OSError, RuntimeError) as exc:
        raise DukascopyMaterializationInputError(
            f"cannot resolve repository top level: {exc}"
        ) from exc
    if top_level != resolved_repository:
        raise DukascopyMaterializationInputError(
            "repository root must be the exact Git worktree top level"
        )
    actual_commit = _git_read(resolved_repository, "rev-parse", "HEAD")
    if actual_commit != expected_repository_commit:
        raise DukascopyMaterializationInputError(
            f"repository HEAD is {actual_commit}; expected {expected_repository_commit}"
        )
    index_entries = _git_read(resolved_repository, "ls-files", "-v", "-z")
    for entry in index_entries.split("\0"):
        if not entry:
            continue
        if len(entry) < 3 or entry[1] != " ":
            raise DukascopyMaterializationInputError(
                "cannot verify repository index flags from git ls-files"
            )
        if entry[0] == "S" or entry[0].islower():
            raise DukascopyMaterializationInputError(
                "repository index contains assume-unchanged or skip-worktree entries"
            )
    status = _git_read(
        resolved_repository,
        "status",
        "--porcelain=v1",
        "--untracked-files=all",
    )
    if status:
        raise DukascopyMaterializationInputError("repository is not clean")
    return resolved_repository, actual_commit


def preflight_dukascopy_canonical_dataset(
    repository_root: Path,
    expected_repository_commit: str,
    raw_acquisition_root: Path,
    batch_directory: Path,
    lineage_plan_path: Path,
    canonical_decision_path: Path,
    output_directory: Path,
    validation_report_path: Path,
    *,
    pins: DukascopyMaterializationPinsV1 | None = None,
) -> DukascopyMaterializationPreflightV1:
    """Verify pinned metadata and physical paths without opening any tick payload."""

    resolved_repository, repository_commit = _verify_repository_state(
        repository_root, expected_repository_commit
    )
    active_pins = pins or DukascopyMaterializationPinsV1()
    resolved_raw_root = _resolve_existing_path(
        raw_acquisition_root, "raw acquisition root", directory=True
    )
    resolved_batch = _resolve_existing_path(
        batch_directory, "canonical batch directory", directory=True
    )
    expected_batch = (
        resolved_raw_root
        / CANONICAL_BATCH_INTERVAL_DIRECTORY
        / str(active_pins.canonical_batch_run_id)
    )
    if resolved_batch != expected_batch:
        raise DukascopyMaterializationInputError(
            "canonical batch directory is not the pinned interval and UUID under the raw "
            "acquisition root"
        )

    resolved_output = _resolve_new_destination(output_directory, "derived dataset destination")
    resolved_validation = _resolve_new_destination(
        validation_report_path, "independent validation report destination"
    )
    for destination, label in (
        (resolved_output, "derived dataset destination"),
        (resolved_validation, "independent validation report destination"),
    ):
        if _paths_overlap(destination, resolved_raw_root):
            raise DukascopyMaterializationInputError(f"{label} overlaps raw or holdout storage")
        if _paths_overlap(destination, resolved_repository):
            raise DukascopyMaterializationInputError(f"{label} overlaps the repository")
    if _paths_overlap(resolved_output, resolved_validation):
        raise DukascopyMaterializationInputError(
            "derived dataset and independent validation report destinations overlap"
        )

    resolved_lineage = _resolve_existing_path(lineage_plan_path, "lineage plan", directory=False)
    resolved_decision = _resolve_existing_path(
        canonical_decision_path, "canonical decision", directory=False
    )
    for evidence, label in (
        (resolved_lineage, "lineage plan"),
        (resolved_decision, "canonical decision"),
    ):
        if evidence.is_relative_to(resolved_raw_root):
            raise DukascopyMaterializationInputError(f"{label} must remain outside raw storage")

    if sha256_file(resolved_lineage) != active_pins.lineage_plan_sha256:
        raise DukascopyMaterializationInputError("lineage plan file SHA-256 differs from the pin")
    try:
        lineage = load_dukascopy_derived_lineage_plan(resolved_lineage)
    except DukascopyDerivedLineageInputError as exc:
        raise DukascopyMaterializationInputError(str(exc)) from exc
    if lineage.lineage_contract_sha256 != active_pins.lineage_contract_sha256:
        raise DukascopyMaterializationInputError("lineage contract SHA-256 differs from the pin")
    if lineage.source_batch_run_id != active_pins.canonical_batch_run_id:
        raise DukascopyMaterializationInputError("lineage is not bound to the canonical batch")
    _verify_lineage_pins(lineage, active_pins)

    expected_decision = _expected_decision(active_pins)
    if expected_decision.decision_contract_sha256 != (
        active_pins.canonical_decision_contract_sha256
    ):
        raise DukascopyMaterializationInputError(
            "canonical decision contract SHA-256 differs from the pin"
        )
    try:
        serialization, decision_sha256 = verify_dukascopy_canonical_source_decision(
            resolved_decision, expected_decision
        )
    except DukascopyCanonicalSelectionInputError as exc:
        raise DukascopyMaterializationInputError(str(exc)) from exc
    if serialization != CANONICAL_DECISION_SERIALIZATION:
        raise DukascopyMaterializationInputError(
            "canonical decision serialization is not LEGACY_WINDOWS_CRLF_EQUIVALENT"
        )
    if decision_sha256 != active_pins.canonical_decision_file_sha256:
        raise DukascopyMaterializationInputError(
            "canonical decision file SHA-256 differs from the pin"
        )

    plan_by_index, batch_by_index = _load_source_metadata(resolved_batch, lineage, active_pins)
    _verify_preflight_source_metadata(resolved_batch, lineage, plan_by_index, batch_by_index)
    _verify_repository_state(resolved_repository, expected_repository_commit)
    final_output = _resolve_new_destination(output_directory, "derived dataset destination")
    final_validation = _resolve_new_destination(
        validation_report_path, "independent validation report destination"
    )
    if final_output != resolved_output or final_validation != resolved_validation:
        raise DukascopyMaterializationInputError(
            "destination physical path changed while the preflight was running"
        )

    return DukascopyMaterializationPreflightV1(
        repository_commit=repository_commit,
        canonical_decision_file_sha256=decision_sha256,
        canonical_decision_serialization=serialization,
        canonical_batch_run_id=active_pins.canonical_batch_run_id,
        corroborating_batch_run_id=active_pins.corroborating_batch_run_id,
        repository_root=str(resolved_repository),
        raw_acquisition_root=str(resolved_raw_root),
        canonical_batch_directory=str(resolved_batch),
        lineage_plan=str(resolved_lineage),
        canonical_decision=str(resolved_decision),
        derived_dataset_destination=str(resolved_output),
        independent_validation_report_destination=str(resolved_validation),
    )


def _verify_source_partition(
    batch_directory: Path,
    partition: DukascopyDerivedPartitionLineageV1,
    planned: DukascopyPartitionPlanV1,
    summary: DukascopyBatchPartitionV1,
    plan_sha256: str,
    batch_run_id: UUID,
) -> tuple[Path, Path]:
    ticks = _safe_path(batch_directory, partition.source_ticks_path)
    manifest = _safe_path(batch_directory, partition.source_manifest_path)
    if ticks.stat().st_size != partition.source_ticks_size_bytes:
        raise DukascopyMaterializationInputError(
            f"source tick size changed for {partition.partition_id}"
        )
    if sha256_file(ticks) != partition.source_ticks_sha256:
        raise DukascopyMaterializationInputError(
            f"source tick SHA-256 changed for {partition.partition_id}"
        )
    if sha256_file(manifest) != partition.source_manifest_sha256:
        raise DukascopyMaterializationInputError(
            f"source manifest SHA-256 changed for {partition.partition_id}"
        )
    if (
        planned.partition_index != partition.partition_index
        or planned.partition_id != partition.partition_id
        or planned.requested_from_utc != partition.requested_from_utc
        or planned.requested_to_exclusive_utc != partition.requested_to_exclusive_utc
        or summary.partition_id != partition.partition_id
        or summary.ticks_path != partition.source_ticks_path
        or summary.manifest_path != partition.source_manifest_path
        or summary.ticks_size_bytes != partition.source_ticks_size_bytes
        or summary.ticks_sha256 != partition.source_ticks_sha256
        or summary.partition_manifest_sha256 != partition.source_manifest_sha256
        or summary.callback_count != partition.source_callback_count
    ):
        raise DukascopyMaterializationInputError(
            f"source summary differs from lineage for {partition.partition_id}"
        )
    parsed = _load_json_contract(
        manifest, DukascopyPartitionManifestV1, f"partition manifest {partition.partition_id}"
    )
    if (
        parsed.batch_run_id != batch_run_id
        or parsed.plan_file_sha256 != plan_sha256
        or parsed.partition_index != partition.partition_index
        or parsed.partition_id != partition.partition_id
        or parsed.requested_from_utc != partition.requested_from_utc
        or parsed.requested_to_exclusive_utc != partition.requested_to_exclusive_utc
        or not parsed.all_data_loaded
        or parsed.callback_count != partition.source_callback_count
        or parsed.ticks_size_bytes != partition.source_ticks_size_bytes
        or parsed.ticks_sha256 != partition.source_ticks_sha256
    ):
        raise DukascopyMaterializationInputError(
            f"partition manifest differs from lineage for {partition.partition_id}"
        )
    return ticks, manifest


def _utc_to_epoch_ms(value: datetime) -> int:
    epoch = datetime(1970, 1, 1, tzinfo=UTC)
    delta = value.astimezone(UTC) - epoch
    return delta.days * 86_400_000 + delta.seconds * 1_000 + delta.microseconds // 1_000


def _write_quarantined_ticks(
    source: Path,
    destination: Path,
    transform: DukascopyQuarantineTransformV1,
) -> int:
    lower = _utc_to_epoch_ms(transform.quarantine_from_utc)
    upper = _utc_to_epoch_ms(transform.quarantine_to_exclusive_utc)
    excluded = 0
    destination.parent.mkdir(parents=True, exist_ok=False)
    try:
        with gzip.open(source, "rt", encoding="utf-8", newline="") as input_stream:
            reader = csv.reader(input_stream)
            header = next(reader, None)
            if tuple(header or ()) != EXPECTED_HEADER:
                raise DukascopyMaterializationInputError("quarantine source header changed")
            assert header is not None
            with (
                destination.open("xb") as raw_output,
                gzip.GzipFile(fileobj=raw_output, mode="wb", filename="", mtime=0) as zipped,
                io.TextIOWrapper(zipped, encoding="utf-8", newline="") as text_output,
            ):
                writer = csv.writer(text_output, lineterminator="\n")
                writer.writerow(header)
                for row in reader:
                    if len(row) != len(EXPECTED_HEADER):
                        raise DukascopyMaterializationInputError(
                            "quarantine source contains a malformed row"
                        )
                    try:
                        epoch_ms = int(row[1])
                    except ValueError as exc:
                        raise DukascopyMaterializationInputError(
                            "quarantine source contains an invalid event epoch"
                        ) from exc
                    if lower <= epoch_ms < upper:
                        excluded += 1
                        continue
                    writer.writerow(row)
    except (OSError, EOFError, UnicodeError, csv.Error) as exc:
        raise DukascopyMaterializationInputError(
            f"cannot transform quarantined source {source}: {exc}"
        ) from exc
    if excluded != transform.excluded_row_count:
        raise DukascopyMaterializationInputError(
            f"quarantine excluded {excluded} rows; expected {transform.excluded_row_count}"
        )
    return excluded


def _write_manifest(path: Path, manifest: DukascopyMaterializedDatasetManifestV1) -> None:
    rendered = manifest.model_dump_json(indent=2, exclude_computed_fields=True) + "\n"
    try:
        with path.open("x", encoding="utf-8", newline="") as stream:
            stream.write(rendered)
    except OSError as exc:
        raise DukascopyMaterializationInputError(f"cannot create dataset manifest: {exc}") from exc


def materialize_dukascopy_canonical_dataset(
    batch_directory: Path,
    lineage_plan_path: Path,
    canonical_decision_path: Path,
    output_directory: Path,
    *,
    pins: DukascopyMaterializationPinsV1 | None = None,
) -> DukascopyMaterializedDatasetManifestV1:
    """Materialize exactly 522 lineage entries without opening a holdout payload."""

    active_pins = pins or DukascopyMaterializationPinsV1()
    if output_directory.exists():
        raise DukascopyMaterializationInputError(
            "output directory already exists; refusing overwrite"
        )
    try:
        resolved_batch = batch_directory.resolve(strict=True)
        resolved_output_parent = output_directory.parent.resolve(strict=True)
    except OSError as exc:
        raise DukascopyMaterializationInputError(
            f"cannot resolve materialization paths: {exc}"
        ) from exc
    resolved_output = resolved_output_parent / output_directory.name
    if resolved_output.is_relative_to(resolved_batch) or resolved_batch.is_relative_to(
        resolved_output
    ):
        raise DukascopyMaterializationInputError("source and output paths must not overlap")
    if sha256_file(lineage_plan_path) != active_pins.lineage_plan_sha256:
        raise DukascopyMaterializationInputError("lineage plan file SHA-256 differs from the pin")
    lineage = load_dukascopy_derived_lineage_plan(lineage_plan_path)
    if lineage.lineage_contract_sha256 != active_pins.lineage_contract_sha256:
        raise DukascopyMaterializationInputError("lineage contract SHA-256 differs from the pin")
    if lineage.source_batch_run_id != active_pins.canonical_batch_run_id:
        raise DukascopyMaterializationInputError("lineage is not bound to the canonical batch")
    _verify_lineage_pins(lineage, active_pins)
    expected_decision = _expected_decision(active_pins)
    if expected_decision.decision_contract_sha256 != (
        active_pins.canonical_decision_contract_sha256
    ):
        raise DukascopyMaterializationInputError(
            "canonical decision contract SHA-256 differs from the pin"
        )
    try:
        _, decision_sha256 = verify_dukascopy_canonical_source_decision(
            canonical_decision_path, expected_decision
        )
    except DukascopyCanonicalSelectionInputError as exc:
        raise DukascopyMaterializationInputError(str(exc)) from exc
    if decision_sha256 != active_pins.canonical_decision_file_sha256:
        raise DukascopyMaterializationInputError(
            "canonical decision file SHA-256 differs from the pin"
        )

    plan_by_index, batch_by_index = _load_source_metadata(batch_directory, lineage, active_pins)

    staging = output_directory.parent / f".{output_directory.name}.staging-{uuid4()}"
    if staging.exists():
        raise DukascopyMaterializationInputError("unexpected staging collision")
    staging.mkdir(parents=True, exist_ok=False)
    materialized: list[DukascopyMaterializedPartitionV1] = []
    try:
        for partition in lineage.partitions:
            if partition.requested_from_utc >= lineage.holdout_from_utc:
                raise DukascopyMaterializationInputError(
                    "holdout partition entered included lineage"
                )
            source_ticks, _ = _verify_source_partition(
                batch_directory,
                partition,
                plan_by_index[partition.partition_index],
                batch_by_index[partition.partition_index],
                lineage.source_plan_file_sha256,
                active_pins.canonical_batch_run_id,
            )
            relative_output = f"partitions/{partition.partition_id}/ticks.csv.gz"
            destination = staging.joinpath(*PurePosixPath(relative_output).parts)
            if partition.action is DukascopyDerivedPartitionAction.PASS_THROUGH:
                destination.parent.mkdir(parents=True, exist_ok=False)
                shutil.copyfile(source_ticks, destination)
            else:
                _write_quarantined_ticks(source_ticks, destination, lineage.quarantine_transform)
            materialized.append(
                DukascopyMaterializedPartitionV1(
                    partition_index=partition.partition_index,
                    partition_id=partition.partition_id,
                    requested_from_utc=partition.requested_from_utc,
                    requested_to_exclusive_utc=partition.requested_to_exclusive_utc,
                    research_role=partition.research_role,
                    action=partition.action,
                    ticks_path=relative_output,
                    ticks_size_bytes=destination.stat().st_size,
                    ticks_sha256=sha256_file(destination),
                    source_ticks_sha256=partition.source_ticks_sha256,
                    source_manifest_sha256=partition.source_manifest_sha256,
                    source_callback_count=partition.source_callback_count,
                    derived_callback_count=partition.derived_callback_count,
                )
            )
        manifest = DukascopyMaterializedDatasetManifestV1(
            canonical_batch_run_id=active_pins.canonical_batch_run_id,
            corroborating_batch_run_id=active_pins.corroborating_batch_run_id,
            canonical_decision_file_sha256=active_pins.canonical_decision_file_sha256,
            canonical_decision_contract_sha256=(active_pins.canonical_decision_contract_sha256),
            comparison_report_sha256=active_pins.comparison_report_sha256,
            lineage_plan_sha256=active_pins.lineage_plan_sha256,
            lineage_contract_sha256=active_pins.lineage_contract_sha256,
            source_batch_manifest_sha256=lineage.source_batch_manifest_sha256,
            source_plan_file_sha256=lineage.source_plan_file_sha256,
            approved_from_utc=lineage.approved_from_utc,
            holdout_from_utc=lineage.holdout_from_utc,
            approved_to_exclusive_utc=lineage.approved_to_exclusive_utc,
            source_partition_count=lineage.source_partition_count,
            included_partition_count=lineage.included_partition_count,
            sealed_holdout_partition_count=lineage.sealed_holdout_partition_count,
            source_batch_callback_count=lineage.source_batch_callback_count,
            included_source_callback_count=lineage.included_source_callback_count,
            derived_callback_count=lineage.derived_callback_count,
            quarantine_transform=lineage.quarantine_transform,
            partitions=tuple(materialized),
        )
        _write_manifest(staging / "dataset-manifest.json", manifest)
        staging.rename(output_directory)
        return manifest
    except Exception:
        if staging.exists():
            shutil.rmtree(staging)
        raise


def _parse_epoch(value: str) -> int:
    try:
        return int(value)
    except ValueError as exc:
        raise DukascopyMaterializationInputError("derived row has invalid event epoch") from exc


def _parse_event_time(value: str) -> datetime:
    if (
        len(value) != 24
        or not value.endswith("Z")
        or value[19] != "."
        or not value[20:23].isdigit()
    ):
        raise DukascopyMaterializationInputError(
            "derived event_time_utc must use YYYY-MM-DDTHH:MM:SS.sssZ"
        )
    try:
        parsed = datetime.fromisoformat(value[:-1] + "+00:00").astimezone(UTC)
    except ValueError as exc:
        raise DukascopyMaterializationInputError("derived event_time_utc is invalid") from exc
    return parsed


def _parse_decimal(value: str) -> Decimal:
    try:
        parsed = Decimal(value)
    except InvalidOperation as exc:
        raise DukascopyMaterializationInputError("derived numeric value is invalid") from exc
    if not parsed.is_finite():
        raise DukascopyMaterializationInputError("derived numeric value must be finite")
    return parsed


def _validate_ticks(
    path: Path,
    partition: DukascopyMaterializedPartitionV1,
    quarantine: DukascopyQuarantineTransformV1,
) -> tuple[int, list[str]]:
    findings: list[str] = []
    count = 0
    previous_sequence: int | None = None
    previous_epoch: int | None = None
    missing_sequences = 0
    lower = _utc_to_epoch_ms(quarantine.quarantine_from_utc)
    upper = _utc_to_epoch_ms(quarantine.quarantine_to_exclusive_utc)
    from_epoch = _utc_to_epoch_ms(partition.requested_from_utc)
    to_epoch = _utc_to_epoch_ms(partition.requested_to_exclusive_utc)
    try:
        with gzip.open(path, "rt", encoding="utf-8", newline="") as stream:
            reader = csv.reader(stream)
            if tuple(next(reader, [])) != EXPECTED_HEADER:
                return 0, [f"HEADER_MISMATCH:{partition.partition_id}"]
            for row in reader:
                count += 1
                if len(row) != len(EXPECTED_HEADER):
                    findings.append(f"ROW_SHAPE_INVALID:{partition.partition_id}")
                    continue
                try:
                    sequence = int(row[0])
                    epoch_ms = _parse_epoch(row[1])
                    event_time = _parse_event_time(row[2])
                    bid = _parse_decimal(row[4])
                    ask = _parse_decimal(row[5])
                    bid_volume = _parse_decimal(row[6])
                    ask_volume = _parse_decimal(row[7])
                except ValueError:
                    findings.append(f"ROW_VALUE_INVALID:{partition.partition_id}")
                    continue
                if previous_sequence is None:
                    if sequence != 1:
                        findings.append(f"CALLBACK_SEQUENCE_INVALID:{partition.partition_id}")
                elif sequence <= previous_sequence:
                    findings.append(f"CALLBACK_SEQUENCE_INVALID:{partition.partition_id}")
                else:
                    missing_sequences += sequence - previous_sequence - 1
                if previous_epoch is not None and epoch_ms < previous_epoch:
                    findings.append(f"EVENT_TIME_REGRESSION:{partition.partition_id}")
                if not from_epoch <= epoch_ms < to_epoch:
                    findings.append(f"EVENT_TIME_OUT_OF_RANGE:{partition.partition_id}")
                if _utc_to_epoch_ms(event_time) != epoch_ms:
                    findings.append(f"EVENT_TIME_ENCODING_MISMATCH:{partition.partition_id}")
                if row[3] != "EUR/USD":
                    findings.append(f"INSTRUMENT_MISMATCH:{partition.partition_id}")
                if bid <= 0 or ask <= 0 or bid_volume <= 0 or ask_volume <= 0:
                    findings.append(f"NON_POSITIVE_VALUE:{partition.partition_id}")
                if bid > ask:
                    findings.append(f"CROSSED_QUOTE:{partition.partition_id}")
                if (
                    partition.action is DukascopyDerivedPartitionAction.EXCLUDE_HALF_OPEN_INTERVAL
                    and lower <= epoch_ms < upper
                ):
                    findings.append(f"QUARANTINED_ROW_PRESENT:{partition.partition_id}")
                previous_sequence = sequence
                previous_epoch = epoch_ms
    except (OSError, EOFError, UnicodeError, csv.Error) as exc:
        findings.append(f"GZIP_OR_TEXT_INVALID:{partition.partition_id}:{type(exc).__name__}")
    if count != partition.derived_callback_count:
        findings.append(f"CALLBACK_COUNT_MISMATCH:{partition.partition_id}")
    if previous_sequence is not None and previous_sequence != partition.source_callback_count:
        findings.append(f"CALLBACK_SEQUENCE_END_MISMATCH:{partition.partition_id}")
    expected_missing = partition.source_callback_count - partition.derived_callback_count
    if missing_sequences != expected_missing:
        findings.append(f"CALLBACK_SEQUENCE_GAP_MISMATCH:{partition.partition_id}")
    return count, findings


def validate_dukascopy_materialized_dataset(
    dataset_directory: Path,
    *,
    pins: DukascopyMaterializationPinsV1 | None = None,
) -> DukascopyMaterializedDatasetValidationReportV1:
    """Validate derived bytes independently without accepting or opening a raw-data path."""

    manifest_path = _safe_path(dataset_directory, "dataset-manifest.json")
    try:
        manifest = DukascopyMaterializedDatasetManifestV1.model_validate_json(
            manifest_path.read_text(encoding="utf-8")
        )
    except (OSError, UnicodeError, ValidationError) as exc:
        raise DukascopyMaterializationInputError(f"invalid dataset manifest: {exc}") from exc
    _verify_manifest_pins(manifest, pins or DukascopyMaterializationPinsV1())
    findings: list[str] = []
    callbacks = 0
    expected_paths = {item.ticks_path for item in manifest.partitions}
    actual_paths = {
        path.relative_to(dataset_directory).as_posix()
        for path in dataset_directory.rglob("*")
        if path.is_file()
    }
    expected_paths.add("dataset-manifest.json")
    if actual_paths != expected_paths or any(
        path.is_symlink() for path in dataset_directory.rglob("*")
    ):
        findings.append("PARTITION_FILE_SET_MISMATCH")
    for partition in manifest.partitions:
        try:
            path = _safe_path(dataset_directory, partition.ticks_path)
        except DukascopyMaterializationInputError:
            findings.append(f"TICKS_FILE_MISSING:{partition.partition_id}")
            continue
        if path.stat().st_size != partition.ticks_size_bytes:
            findings.append(f"TICKS_SIZE_MISMATCH:{partition.partition_id}")
            continue
        if sha256_file(path) != partition.ticks_sha256:
            findings.append(f"TICKS_SHA256_MISMATCH:{partition.partition_id}")
            continue
        count, tick_findings = _validate_ticks(path, partition, manifest.quarantine_transform)
        callbacks += count
        findings.extend(tick_findings)
    if callbacks != manifest.derived_callback_count:
        findings.append("DATASET_CALLBACK_COUNT_MISMATCH")
    active_pins = pins or DukascopyMaterializationPinsV1()
    if manifest.source_batch_callback_count != active_pins.source_batch_callback_count:
        findings.append("SOURCE_BATCH_CALLBACK_COUNT_MISMATCH")
    if manifest.included_source_callback_count != active_pins.included_source_callback_count:
        findings.append("INCLUDED_SOURCE_CALLBACK_COUNT_MISMATCH")
    if manifest.derived_callback_count != active_pins.derived_callback_count:
        findings.append("DERIVED_CALLBACK_COUNT_MISMATCH")
    unique_findings = tuple(dict.fromkeys(findings))
    return DukascopyMaterializedDatasetValidationReportV1(
        dataset_manifest_sha256=sha256_file(manifest_path),
        dataset_contract_sha256=manifest.dataset_contract_sha256,
        validated_partition_count=len(manifest.partitions),
        validated_callback_count=callbacks,
        quarantined_row_count=manifest.quarantine_transform.excluded_row_count,
        findings=unique_findings,
        validation_passed=not unique_findings,
    )


def write_dukascopy_materialized_validation_report(
    path: Path, report: DukascopyMaterializedDatasetValidationReportV1
) -> str:
    """Write a validation report once; never replace research evidence."""

    path.parent.mkdir(parents=True, exist_ok=True)
    rendered = report.model_dump_json(indent=2) + "\n"
    try:
        with path.open("x", encoding="utf-8", newline="") as stream:
            stream.write(rendered)
    except OSError as exc:
        raise DukascopyMaterializationInputError(f"cannot create validation report: {exc}") from exc
    return sha256_file(path)
