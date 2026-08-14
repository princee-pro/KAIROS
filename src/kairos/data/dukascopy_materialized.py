"""Create-once, fail-closed materialization of the canonical Dukascopy research view."""

from __future__ import annotations

import csv
import errno
import gzip
import hashlib
import io
import json
import os
import re
import shutil
import subprocess
from collections.abc import Iterator
from contextlib import contextmanager, suppress
from dataclasses import dataclass
from datetime import UTC, datetime
from decimal import Decimal, InvalidOperation
from pathlib import Path, PurePosixPath
from typing import Any, BinaryIO, Literal, cast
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
    DukascopyCanonicalSourceDecisionV1,
    canonical_decision_bytes,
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
    DukascopyDerivedLineagePlanV1,
    DukascopyDerivedPartitionAction,
    DukascopyDerivedPartitionLineageV1,
    DukascopyPartitionResearchRole,
    DukascopyQuarantineTransformV1,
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
APPROVED_RAW_ACQUISITION_ROOT = r"D:\KAIROS_PRIVATE\raw\eur_usd\dukascopy\jforex-partitioned"
APPROVED_CANONICAL_BATCH_DIRECTORY = (
    APPROVED_RAW_ACQUISITION_ROOT + r"\20150105_20260105_p7d\a050ef31-1133-4afe-b833-aecfc0cb6a1a"
)
APPROVED_LINEAGE_PLAN_PATH = (
    r"D:\KAIROS_PRIVATE\validation\large-run-1-a050ef31-1133-4afe-b833-aecfc0cb6a1a"
    r"\derived-lineage-plan.json"
)
APPROVED_CANONICAL_DECISION_PATH = (
    r"D:\KAIROS_PRIVATE\validation\large-run-comparison-a050ef31-ea2f9510"
    r"\canonical-source-decision.json"
)
APPROVED_DERIVED_DATASET_DIRECTORY = (
    r"D:\KAIROS_PRIVATE\derived\eur_usd\dukascopy\jforex-canonical"
    r"\20150105_20250106_p7d\a050ef31-1133-4afe-b833-aecfc0cb6a1a"
)
APPROVED_VALIDATION_REPORT_PATH = (
    r"D:\KAIROS_PRIVATE\validation\canonical-derived-a050ef31-1133-4afe-b833-aecfc0cb6a1a"
    r"\validation-report.json"
)


class DukascopyMaterializationInputError(ValueError):
    """Raised when canonical materialization cannot be proven safe."""


def _windows_ctypes_attribute(name: str) -> Any:  # pragma: no cover - platform adapter
    """Load a Windows-only ctypes attribute without platform-specific stub leakage."""

    import ctypes

    attribute = getattr(ctypes, name, None)
    if attribute is None:
        raise DukascopyMaterializationInputError(
            f"required Windows ctypes attribute {name} is unavailable"
        )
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
        raise DukascopyMaterializationInputError("required Windows binary-open flag is unavailable")

    import msvcrt

    opener = getattr(msvcrt, "open_osfhandle", None)
    if opener is None:
        raise DukascopyMaterializationInputError(
            "required Windows CRT handle adapter is unavailable"
        )
    return int(opener(handle, flags | binary_flag))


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


class DukascopyMaterializationPinsV2(DukascopyMaterializationPinsV1):
    """Frozen evidence pins plus the approved production path policy."""

    raw_acquisition_root: str = APPROVED_RAW_ACQUISITION_ROOT
    canonical_batch_directory: str = APPROVED_CANONICAL_BATCH_DIRECTORY
    lineage_plan_path: str = APPROVED_LINEAGE_PLAN_PATH
    canonical_decision_path: str = APPROVED_CANONICAL_DECISION_PATH
    derived_dataset_directory: str = APPROVED_DERIVED_DATASET_DIRECTORY
    validation_report_path: str = APPROVED_VALIDATION_REPORT_PATH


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


@dataclass(frozen=True)
class _MaterializationRequest:
    repository_root: Path
    expected_repository_commit: str
    raw_acquisition_root: Path
    batch_directory: Path
    lineage_plan_path: Path
    canonical_decision_path: Path
    output_directory: Path
    validation_report_path: Path


@dataclass(frozen=True)
class _PreparedSourcePartition:
    directory_path: Path
    directory_identity: tuple[int, int]
    ticks_path: Path
    ticks_state: tuple[int, int, int, int]
    manifest_path: Path
    manifest_state: tuple[int, int, int, int]
    manifest: DukascopyPartitionManifestV1 | None


@dataclass(frozen=True)
class _PreparedMaterialization:
    """Private, non-serializable result of a live materialization preflight."""

    request: _MaterializationRequest
    pins: DukascopyMaterializationPinsV2
    report: DukascopyMaterializationPreflightV1
    repository_root: Path
    raw_acquisition_root: Path
    batch_directory: Path
    lineage_plan_path: Path
    canonical_decision_path: Path
    source_plan_path: Path
    source_batch_manifest_path: Path
    output_directory: Path
    validation_report_path: Path
    repository_identity: tuple[int, int]
    output_parent_identity: tuple[int, int] | None
    validation_parent_identity: tuple[int, int] | None
    raw_root_identity: tuple[int, int]
    batch_identity: tuple[int, int]
    lineage_identity: tuple[int, int]
    decision_identity: tuple[int, int]
    source_plan_identity: tuple[int, int]
    source_batch_manifest_identity: tuple[int, int]
    lineage: DukascopyDerivedLineagePlanV1
    plan_by_index: dict[int, DukascopyPartitionPlanV1]
    batch_by_index: dict[int, DukascopyBatchPartitionV1]
    source_partitions: dict[int, _PreparedSourcePartition]


@dataclass(frozen=True)
class _OutputParentLock:
    windows_handle: int | None = None
    posix_fd: int | None = None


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
    if current.is_symlink() or current.is_junction():
        raise DukascopyMaterializationInputError(
            f"source root contains a symbolic link or junction: {root}"
        )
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


def _read_bytes(path: Path, label: str) -> bytes:
    try:
        return path.read_bytes()
    except OSError as exc:
        raise DukascopyMaterializationInputError(f"cannot read {label}: {exc}") from exc


def _load_pinned_json_contract[ContractT: StrictContract](
    path: Path,
    expected_sha256: str,
    contract_type: type[ContractT],
    label: str,
    *,
    sha256_error: str | None = None,
) -> ContractT:
    """Hash and parse the same immutable in-memory byte sequence."""

    payload = _read_bytes(path, label)
    if hashlib.sha256(payload).hexdigest() != expected_sha256:
        raise DukascopyMaterializationInputError(
            sha256_error or f"{label} file SHA-256 differs from the pin"
        )
    try:
        return contract_type.model_validate_json(payload)
    except (UnicodeError, ValidationError) as exc:
        raise DukascopyMaterializationInputError(f"invalid {label}: {exc}") from exc


def _verify_decision_bytes(
    path: Path,
    expected: DukascopyCanonicalSourceDecisionV1,
) -> tuple[Literal["CANONICAL_LF", "LEGACY_WINDOWS_CRLF_EQUIVALENT"], str]:
    payload = _read_bytes(path, "canonical decision")
    canonical = canonical_decision_bytes(expected)
    serialization: Literal["CANONICAL_LF", "LEGACY_WINDOWS_CRLF_EQUIVALENT"]
    if payload == canonical:
        serialization = "CANONICAL_LF"
    elif payload == canonical.replace(b"\n", b"\r\n"):
        serialization = "LEGACY_WINDOWS_CRLF_EQUIVALENT"
    else:
        raise DukascopyMaterializationInputError(
            "existing decision is not the exact canonical LF or legacy Windows CRLF representation"
        )
    return serialization, hashlib.sha256(payload).hexdigest()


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
    plan = _load_pinned_json_contract(
        plan_path,
        pins.source_plan_file_sha256,
        DukascopyAcquisitionPlanV1,
        "canonical source plan",
        sha256_error="canonical source plan file changed",
    )
    batch = _load_pinned_json_contract(
        manifest_path,
        pins.source_batch_manifest_sha256,
        DukascopyBatchManifestV1,
        "canonical source batch manifest",
        sha256_error="canonical source batch manifest changed",
    )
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
    if len(plan_by_index) != EXPECTED_SOURCE_PARTITIONS or len(
        batch_by_index
    ) != (  # pragma: no cover - validated contract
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
    for name in tuple(environment):
        if name.startswith("GIT_"):
            environment.pop(name)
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
        if ancestor == ancestor.parent:  # pragma: no cover - absolute paths have a volume root
            raise DukascopyMaterializationInputError(
                f"cannot resolve an existing parent for {label}"
            )
        ancestor = ancestor.parent
    current = ancestor
    while current != current.parent:
        if current.is_symlink() or current.is_junction():
            raise DukascopyMaterializationInputError(
                f"existing path for {label} contains a symbolic link or junction"
            )
        current = current.parent
    try:
        resolved_ancestor = ancestor.resolve(strict=True)
        resolved = path.resolve(strict=False)
    except (OSError, RuntimeError) as exc:
        raise DukascopyMaterializationInputError(f"cannot resolve {label}: {exc}") from exc
    if not resolved_ancestor.is_dir():
        raise DukascopyMaterializationInputError(f"existing parent for {label} is not a directory")
    return resolved


def _path_identity(path: Path) -> tuple[int, int]:
    try:
        status = path.stat()
    except OSError as exc:
        raise DukascopyMaterializationInputError(
            f"cannot inspect path identity {path}: {exc}"
        ) from exc
    return status.st_dev, status.st_ino


def _path_state(path: Path) -> tuple[int, int, int, int]:
    try:
        status = path.stat()
    except OSError as exc:
        raise DukascopyMaterializationInputError(
            f"cannot inspect path state {path}: {exc}"
        ) from exc
    return status.st_dev, status.st_ino, status.st_size, status.st_mtime_ns


def _reject_staging_debris(output_directory: Path) -> None:
    if not output_directory.parent.is_dir():
        return
    try:
        debris = next(
            output_directory.parent.glob(f".{output_directory.name}.staging-*"),
            None,
        )
    except OSError as exc:
        raise DukascopyMaterializationInputError(
            f"cannot inspect materialization staging siblings: {exc}"
        ) from exc
    if debris is not None:
        raise DukascopyMaterializationInputError(
            f"stale materialization staging requires reviewed recovery: {debris}"
        )


def _paths_overlap(left: Path, right: Path) -> bool:
    return left == right or left.is_relative_to(right) or right.is_relative_to(left)


def _verify_approved_physical_path(actual: Path, approved: str, label: str) -> None:
    actual_text = os.path.normcase(os.path.normpath(str(actual)))
    approved_text = os.path.normcase(os.path.normpath(approved))
    if actual_text != approved_text:
        raise DukascopyMaterializationInputError(
            f"{label} is not the frozen approved production path"
        )


def _verify_partition_manifest_contract(
    parsed: DukascopyPartitionManifestV1,
    partition: DukascopyDerivedPartitionLineageV1,
    plan_sha256: str,
    batch_run_id: UUID,
) -> None:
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


def _verify_preflight_source_metadata(
    batch_directory: Path,
    lineage: DukascopyDerivedLineagePlanV1,
    plan_by_index: dict[int, DukascopyPartitionPlanV1],
    batch_by_index: dict[int, DukascopyBatchPartitionV1],
    *,
    verify_partition_manifests: bool = False,
) -> dict[int, _PreparedSourcePartition]:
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

    prepared_partitions: dict[int, _PreparedSourcePartition] = {}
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
        manifest_path = _safe_path(batch_directory, partition.source_manifest_path)
        directory_path = ticks.parent
        if manifest_path.parent != directory_path:  # pragma: no cover - fixed canonical prefix
            raise DukascopyMaterializationInputError(
                f"included source paths diverge for {partition.partition_id}"
            )
        ticks_state = _path_state(ticks)
        if ticks_state[2] != partition.source_ticks_size_bytes:
            raise DukascopyMaterializationInputError(
                f"included source tick size changed for {partition.partition_id}"
            )
        parsed_manifest: DukascopyPartitionManifestV1 | None = None
        if verify_partition_manifests:
            parsed_manifest = _load_pinned_json_contract(
                manifest_path,
                partition.source_manifest_sha256,
                DukascopyPartitionManifestV1,
                f"source manifest for {partition.partition_id}",
            )
            _verify_partition_manifest_contract(
                parsed_manifest,
                partition,
                lineage.source_plan_file_sha256,
                lineage.source_batch_run_id,
            )
        prepared_partitions[partition.partition_index] = _PreparedSourcePartition(
            directory_path=directory_path,
            directory_identity=_path_identity(directory_path),
            ticks_path=ticks,
            ticks_state=ticks_state,
            manifest_path=manifest_path,
            manifest_state=_path_state(manifest_path),
            manifest=parsed_manifest,
        )
    return prepared_partitions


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


def _prepare_materialization(
    request: _MaterializationRequest,
    pins: DukascopyMaterializationPinsV2,
    *,
    verify_partition_manifests: bool = False,
) -> _PreparedMaterialization:
    """Run the complete read-only guard and retain only resolved, verified state."""

    resolved_repository, repository_commit = _verify_repository_state(
        request.repository_root, request.expected_repository_commit
    )
    resolved_raw_root = _resolve_existing_path(
        request.raw_acquisition_root, "raw acquisition root", directory=True
    )
    resolved_batch = _resolve_existing_path(
        request.batch_directory, "canonical batch directory", directory=True
    )
    _verify_approved_physical_path(
        resolved_raw_root, pins.raw_acquisition_root, "raw acquisition root"
    )
    _verify_approved_physical_path(
        resolved_batch, pins.canonical_batch_directory, "canonical batch directory"
    )
    expected_batch = (
        resolved_raw_root / CANONICAL_BATCH_INTERVAL_DIRECTORY / str(pins.canonical_batch_run_id)
    )
    if resolved_batch != expected_batch:
        raise DukascopyMaterializationInputError(
            "canonical batch directory is not the pinned interval and UUID under the raw "
            "acquisition root"
        )

    resolved_output = _resolve_new_destination(
        request.output_directory, "derived dataset destination"
    )
    _reject_staging_debris(resolved_output)
    resolved_validation = _resolve_new_destination(
        request.validation_report_path, "independent validation report destination"
    )
    _verify_approved_physical_path(
        resolved_output, pins.derived_dataset_directory, "derived dataset destination"
    )
    _verify_approved_physical_path(
        resolved_validation,
        pins.validation_report_path,
        "independent validation report destination",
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

    resolved_lineage = _resolve_existing_path(
        request.lineage_plan_path, "lineage plan", directory=False
    )
    resolved_decision = _resolve_existing_path(
        request.canonical_decision_path, "canonical decision", directory=False
    )
    _verify_approved_physical_path(resolved_lineage, pins.lineage_plan_path, "lineage plan")
    _verify_approved_physical_path(
        resolved_decision, pins.canonical_decision_path, "canonical decision"
    )
    for evidence, label in (
        (resolved_lineage, "lineage plan"),
        (resolved_decision, "canonical decision"),
    ):
        if evidence.is_relative_to(resolved_raw_root):
            raise DukascopyMaterializationInputError(f"{label} must remain outside raw storage")

    lineage = _load_pinned_json_contract(
        resolved_lineage,
        pins.lineage_plan_sha256,
        DukascopyDerivedLineagePlanV1,
        "lineage plan",
    )
    if lineage.lineage_contract_sha256 != pins.lineage_contract_sha256:
        raise DukascopyMaterializationInputError("lineage contract SHA-256 differs from the pin")
    if lineage.source_batch_run_id != pins.canonical_batch_run_id:
        raise DukascopyMaterializationInputError("lineage is not bound to the canonical batch")
    _verify_lineage_pins(lineage, pins)

    expected_decision = _expected_decision(pins)
    if expected_decision.decision_contract_sha256 != (pins.canonical_decision_contract_sha256):
        raise DukascopyMaterializationInputError(
            "canonical decision contract SHA-256 differs from the pin"
        )
    serialization, decision_sha256 = _verify_decision_bytes(resolved_decision, expected_decision)
    if serialization != CANONICAL_DECISION_SERIALIZATION:
        raise DukascopyMaterializationInputError(
            "canonical decision serialization is not LEGACY_WINDOWS_CRLF_EQUIVALENT"
        )
    if decision_sha256 != pins.canonical_decision_file_sha256:
        raise DukascopyMaterializationInputError(
            "canonical decision file SHA-256 differs from the pin"
        )

    plan_by_index, batch_by_index = _load_source_metadata(resolved_batch, lineage, pins)
    source_partitions = _verify_preflight_source_metadata(
        resolved_batch,
        lineage,
        plan_by_index,
        batch_by_index,
        verify_partition_manifests=verify_partition_manifests,
    )
    _verify_repository_state(resolved_repository, request.expected_repository_commit)
    final_output = _resolve_new_destination(request.output_directory, "derived dataset destination")
    _reject_staging_debris(final_output)
    final_validation = _resolve_new_destination(
        request.validation_report_path, "independent validation report destination"
    )
    if final_output != resolved_output or final_validation != resolved_validation:
        raise DukascopyMaterializationInputError(
            "destination physical path changed while the preflight was running"
        )

    report = DukascopyMaterializationPreflightV1(
        repository_commit=repository_commit,
        canonical_decision_file_sha256=decision_sha256,
        canonical_decision_serialization=serialization,
        canonical_batch_run_id=pins.canonical_batch_run_id,
        corroborating_batch_run_id=pins.corroborating_batch_run_id,
        repository_root=str(resolved_repository),
        raw_acquisition_root=str(resolved_raw_root),
        canonical_batch_directory=str(resolved_batch),
        lineage_plan=str(resolved_lineage),
        canonical_decision=str(resolved_decision),
        derived_dataset_destination=str(resolved_output),
        independent_validation_report_destination=str(resolved_validation),
    )
    output_parent_identity = (
        _path_identity(resolved_output.parent) if resolved_output.parent.is_dir() else None
    )
    validation_parent_identity = (
        _path_identity(resolved_validation.parent) if resolved_validation.parent.is_dir() else None
    )
    source_plan_path = _safe_path(resolved_batch, "acquisition-plan.json")
    source_batch_manifest_path = _safe_path(resolved_batch, "batch-manifest.json")
    return _PreparedMaterialization(
        request=request,
        pins=pins,
        report=report,
        repository_root=resolved_repository,
        raw_acquisition_root=resolved_raw_root,
        batch_directory=resolved_batch,
        lineage_plan_path=resolved_lineage,
        canonical_decision_path=resolved_decision,
        source_plan_path=source_plan_path,
        source_batch_manifest_path=source_batch_manifest_path,
        output_directory=resolved_output,
        validation_report_path=resolved_validation,
        repository_identity=_path_identity(resolved_repository),
        output_parent_identity=output_parent_identity,
        validation_parent_identity=validation_parent_identity,
        raw_root_identity=_path_identity(resolved_raw_root),
        batch_identity=_path_identity(resolved_batch),
        lineage_identity=_path_identity(resolved_lineage),
        decision_identity=_path_identity(resolved_decision),
        source_plan_identity=_path_identity(source_plan_path),
        source_batch_manifest_identity=_path_identity(source_batch_manifest_path),
        lineage=lineage,
        plan_by_index=plan_by_index,
        batch_by_index=batch_by_index,
        source_partitions=source_partitions,
    )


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
    pins: DukascopyMaterializationPinsV2 | None = None,
) -> DukascopyMaterializationPreflightV1:
    """Verify pinned metadata and physical paths without opening any tick payload."""

    request = _MaterializationRequest(
        repository_root=repository_root,
        expected_repository_commit=expected_repository_commit,
        raw_acquisition_root=raw_acquisition_root,
        batch_directory=batch_directory,
        lineage_plan_path=lineage_plan_path,
        canonical_decision_path=canonical_decision_path,
        output_directory=output_directory,
        validation_report_path=validation_report_path,
    )
    return _prepare_materialization(request, pins or DukascopyMaterializationPinsV2()).report


def _running_code_repository_root() -> Path:
    module_directory = Path(__file__).resolve(strict=True).parent
    top_level_text = _git_read(module_directory, "rev-parse", "--show-toplevel")
    try:
        return Path(top_level_text).resolve(strict=True)
    except (OSError, RuntimeError) as exc:
        raise DukascopyMaterializationInputError(
            f"cannot resolve the running code repository: {exc}"
        ) from exc


def _verify_running_code_repository(repository_root: Path) -> None:
    if _running_code_repository_root() != repository_root:
        raise DukascopyMaterializationInputError(
            "running materializer code is not loaded from the verified repository"
        )


def _verify_prepared_state_unchanged(
    initial: _PreparedMaterialization,
    final: _PreparedMaterialization,
) -> None:
    if initial != final:
        raise DukascopyMaterializationInputError(
            "materialization inputs changed between the initial and final preflight"
        )


def _recheck_immediately_before_staging(prepared: _PreparedMaterialization) -> None:
    """Recheck compact immutable facts, then let the caller create staging immediately."""

    request = prepared.request
    pins = prepared.pins
    resolved_repository, _ = _verify_repository_state(
        request.repository_root, request.expected_repository_commit
    )
    _verify_running_code_repository(resolved_repository)
    if _path_identity(resolved_repository) != prepared.repository_identity:
        raise DukascopyMaterializationInputError(
            "repository physical target changed before staging"
        )

    existing_paths = (
        (
            request.raw_acquisition_root,
            "raw acquisition root",
            True,
            prepared.raw_acquisition_root,
            prepared.raw_root_identity,
        ),
        (
            request.batch_directory,
            "canonical batch directory",
            True,
            prepared.batch_directory,
            prepared.batch_identity,
        ),
        (
            request.lineage_plan_path,
            "lineage plan",
            False,
            prepared.lineage_plan_path,
            prepared.lineage_identity,
        ),
        (
            request.canonical_decision_path,
            "canonical decision",
            False,
            prepared.canonical_decision_path,
            prepared.decision_identity,
        ),
    )
    for requested, label, directory, expected_path, expected_identity in existing_paths:
        resolved = _resolve_existing_path(requested, label, directory=directory)
        if resolved != expected_path or _path_identity(resolved) != expected_identity:
            raise DukascopyMaterializationInputError(
                f"{label} physical target changed before staging"
            )

    for partition in prepared.lineage.partitions:
        prepared_source = prepared.source_partitions[partition.partition_index]
        ticks = _safe_path(prepared.batch_directory, partition.source_ticks_path)
        manifest_path = _safe_path(prepared.batch_directory, partition.source_manifest_path)
        if (
            ticks.parent != prepared_source.directory_path
            or manifest_path.parent != prepared_source.directory_path
            or _path_identity(prepared_source.directory_path) != prepared_source.directory_identity
        ):
            raise DukascopyMaterializationInputError(
                f"included source directory changed before staging: {partition.partition_id}"
            )
        if ticks != prepared_source.ticks_path or _path_state(ticks) != prepared_source.ticks_state:
            raise DukascopyMaterializationInputError(
                f"included source tick target changed before staging: {partition.partition_id}"
            )
        if manifest_path != prepared_source.manifest_path or (
            _path_state(manifest_path) != prepared_source.manifest_state
        ):
            raise DukascopyMaterializationInputError(
                f"included source manifest target changed before staging: {partition.partition_id}"
            )
        parsed_manifest = _load_pinned_json_contract(
            manifest_path,
            partition.source_manifest_sha256,
            DukascopyPartitionManifestV1,
            f"source manifest for {partition.partition_id}",
        )
        _verify_partition_manifest_contract(
            parsed_manifest,
            partition,
            prepared.lineage.source_plan_file_sha256,
            pins.canonical_batch_run_id,
        )

    final_raw_root = _resolve_existing_path(
        request.raw_acquisition_root, "raw acquisition root", directory=True
    )
    final_batch = _resolve_existing_path(
        request.batch_directory, "canonical batch directory", directory=True
    )
    final_lineage = _resolve_existing_path(
        request.lineage_plan_path, "lineage plan", directory=False
    )
    final_decision = _resolve_existing_path(
        request.canonical_decision_path, "canonical decision", directory=False
    )
    final_existing = (
        (final_raw_root, prepared.raw_acquisition_root, prepared.raw_root_identity, "raw root"),
        (final_batch, prepared.batch_directory, prepared.batch_identity, "canonical batch"),
        (final_lineage, prepared.lineage_plan_path, prepared.lineage_identity, "lineage plan"),
        (
            final_decision,
            prepared.canonical_decision_path,
            prepared.decision_identity,
            "canonical decision",
        ),
    )
    for actual_path, expected_path, expected_identity, label in final_existing:
        if actual_path != expected_path or _path_identity(actual_path) != expected_identity:
            raise DukascopyMaterializationInputError(f"{label} changed before staging")
    expected_decision = _expected_decision(pins)
    serialization, decision_sha256 = _verify_decision_bytes(final_decision, expected_decision)
    if (
        serialization != CANONICAL_DECISION_SERIALIZATION
        or decision_sha256 != pins.canonical_decision_file_sha256
    ):
        raise DukascopyMaterializationInputError("canonical decision changed before staging")
    if hashlib.sha256(_read_bytes(final_lineage, "lineage plan")).hexdigest() != (
        pins.lineage_plan_sha256
    ):
        raise DukascopyMaterializationInputError("lineage plan changed before staging")
    final_source_plan = _safe_path(final_batch, "acquisition-plan.json")
    final_batch_manifest = _safe_path(final_batch, "batch-manifest.json")
    if (
        final_source_plan != prepared.source_plan_path
        or _path_identity(final_source_plan) != prepared.source_plan_identity
        or hashlib.sha256(_read_bytes(final_source_plan, "canonical source plan")).hexdigest()
        != pins.source_plan_file_sha256
    ):
        raise DukascopyMaterializationInputError("canonical source plan changed before staging")
    if (
        final_batch_manifest != prepared.source_batch_manifest_path
        or _path_identity(final_batch_manifest) != prepared.source_batch_manifest_identity
        or hashlib.sha256(
            _read_bytes(final_batch_manifest, "canonical source batch manifest")
        ).hexdigest()
        != pins.source_batch_manifest_sha256
    ):
        raise DukascopyMaterializationInputError(
            "canonical source batch manifest changed before staging"
        )

    resolved_output = _resolve_new_destination(
        request.output_directory, "derived dataset destination"
    )
    _reject_staging_debris(resolved_output)
    resolved_validation = _resolve_new_destination(
        request.validation_report_path, "independent validation report destination"
    )
    if (
        resolved_output != prepared.output_directory
        or resolved_validation != prepared.validation_report_path
    ):
        raise DukascopyMaterializationInputError("destination physical path changed before staging")
    if prepared.output_parent_identity is None or not resolved_output.parent.is_dir():
        raise DukascopyMaterializationInputError(
            "derived dataset destination parent must exist before materialization"
        )
    if _path_identity(resolved_output.parent) != prepared.output_parent_identity:
        raise DukascopyMaterializationInputError(
            "derived dataset destination parent changed before staging"
        )
    if prepared.validation_parent_identity is not None:
        if not resolved_validation.parent.is_dir() or (
            _path_identity(resolved_validation.parent) != prepared.validation_parent_identity
        ):
            raise DukascopyMaterializationInputError(
                "independent validation report destination parent changed before staging"
            )
    elif resolved_validation.parent.is_dir():
        raise DukascopyMaterializationInputError(
            "independent validation report destination parent changed before staging"
        )
    _verify_repository_state(resolved_repository, request.expected_repository_commit)


def _acquire_output_parent_lock(prepared: _PreparedMaterialization) -> _OutputParentLock:
    parent = prepared.output_directory.parent
    if prepared.output_parent_identity is None:
        raise DukascopyMaterializationInputError(
            "derived dataset destination parent must exist before materialization"
        )
    if parent.is_symlink() or parent.is_junction():
        raise DukascopyMaterializationInputError(
            "derived dataset destination parent is a symbolic link or junction"
        )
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
            str(parent),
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
            raise DukascopyMaterializationInputError(
                f"cannot lock destination parent: {_windows_error_message(error_number)}"
            )
        lock = _OutputParentLock(windows_handle=int(handle))
    elif os.name == "posix":  # pragma: no cover - platform adapter
        flags = os.O_RDONLY | getattr(os, "O_DIRECTORY", 0) | getattr(os, "O_NOFOLLOW", 0)
        try:
            descriptor = os.open(parent, flags)
        except OSError as exc:
            raise DukascopyMaterializationInputError(
                f"cannot lock destination parent: {exc}"
            ) from exc
        lock = _OutputParentLock(posix_fd=descriptor)
    else:  # pragma: no cover - unsupported platform
        raise DukascopyMaterializationInputError(
            "destination-parent locking is unsupported on this operating system"
        )
    try:
        if lock.posix_fd is not None:
            status = os.fstat(lock.posix_fd)
            locked_identity = (status.st_dev, status.st_ino)
        else:
            locked_identity = _path_identity(parent)
        if locked_identity != prepared.output_parent_identity:
            raise DukascopyMaterializationInputError(
                "derived dataset destination parent changed before locking"
            )
    except BaseException:
        _close_output_parent_lock(lock)
        raise
    return lock


def _close_output_parent_lock(lock: _OutputParentLock) -> None:
    """Release a namespace guard without changing an already-committed outcome.

    A close failure cannot safely turn a successful atomic publication into a reported
    materialization failure.  The operating system will release the process-owned handle on
    exit, so release is deliberately best-effort at this irreversible boundary.
    """

    if lock.windows_handle is not None:  # pragma: no cover - platform adapter
        import ctypes

        kernel32 = _windows_library("kernel32")
        kernel32.CloseHandle(ctypes.c_void_p(lock.windows_handle))
    elif lock.posix_fd is not None:  # pragma: no cover - platform adapter
        with suppress(OSError):
            os.close(lock.posix_fd)


def _create_guarded_staging_directory(
    prepared: _PreparedMaterialization,
) -> tuple[Path, tuple[int, int], _OutputParentLock]:
    staging = prepared.output_directory.parent / (
        f".{prepared.output_directory.name}.staging-{uuid4()}"
    )
    parent_lock = _acquire_output_parent_lock(prepared)
    staging_identity: tuple[int, int] | None = None
    staging_created = False
    try:
        _recheck_immediately_before_staging(prepared)
        if os.path.lexists(staging):
            raise DukascopyMaterializationInputError("unexpected staging collision")
        if parent_lock.posix_fd is None:  # pragma: no cover - platform adapter
            staging.mkdir(parents=False, exist_ok=False)
            staging_created = True
        else:  # pragma: no cover - platform adapter
            descriptor_root = Path("/proc/self/fd")
            if not descriptor_root.is_dir():
                descriptor_root = Path("/dev/fd")
            if not descriptor_root.is_dir():
                raise DukascopyMaterializationInputError(
                    "cannot address locked destination parent by descriptor"
                )
            os.mkdir(staging.name, dir_fd=parent_lock.posix_fd)
            staging_created = True
            staging = descriptor_root / str(parent_lock.posix_fd) / staging.name
        staging_identity = _path_identity(staging)
        current_parent = prepared.request.output_directory.parent.resolve(strict=True)
        resolved_staging = staging.resolve(strict=True)
        if (
            current_parent != prepared.output_directory.parent
            or _path_identity(current_parent) != prepared.output_parent_identity
            or resolved_staging.parent != prepared.output_directory.parent
            or staging.is_symlink()
            or staging.is_junction()
        ):
            raise DukascopyMaterializationInputError(
                "derived dataset destination parent changed during staging creation"
            )
        if os.path.lexists(prepared.output_directory) or os.path.lexists(
            prepared.validation_report_path
        ):
            raise DukascopyMaterializationInputError(
                "a create-once destination appeared during staging creation"
            )
    except OSError as exc:
        error = DukascopyMaterializationInputError(f"cannot create staging directory: {exc}")
        try:
            if staging_identity is not None:
                _remove_empty_owned_staging(staging, staging_identity)
            elif staging_created:
                _remove_fresh_empty_staging(staging, parent_lock)
        finally:
            _close_output_parent_lock(parent_lock)
        raise error from exc
    except BaseException:
        try:
            if staging_identity is not None:
                _remove_empty_owned_staging(staging, staging_identity)
            elif staging_created:
                _remove_fresh_empty_staging(staging, parent_lock)
        finally:
            _close_output_parent_lock(parent_lock)
        raise
    assert staging_identity is not None
    return staging, staging_identity, parent_lock


def _remove_fresh_empty_staging(staging: Path, parent_lock: _OutputParentLock) -> None:
    """Remove the fresh UUID entry when identity capture itself failed."""

    try:
        if parent_lock.posix_fd is not None:  # pragma: no cover - platform adapter
            os.rmdir(staging.name, dir_fd=parent_lock.posix_fd)
        elif os.path.lexists(staging) and not staging.is_symlink() and not staging.is_junction():
            staging.rmdir()
    except OSError as exc:
        raise DukascopyMaterializationInputError(
            f"cannot clean unidentified failed staging directory: {exc}"
        ) from exc


def _remove_empty_owned_staging(staging: Path, identity: tuple[int, int]) -> None:
    if not os.path.lexists(staging):
        return
    if staging.is_symlink() or staging.is_junction() or _path_identity(staging) != identity:
        raise DukascopyMaterializationInputError(
            "staging identity changed; refusing unsafe cleanup"
        )
    try:
        staging.rmdir()
    except OSError as exc:
        raise DukascopyMaterializationInputError(
            f"cannot clean empty failed staging directory: {exc}"
        ) from exc


def _verify_source_partition(
    batch_directory: Path,
    partition: DukascopyDerivedPartitionLineageV1,
    prepared_source: _PreparedSourcePartition,
    planned: DukascopyPartitionPlanV1,
    summary: DukascopyBatchPartitionV1,
    plan_sha256: str,
    batch_run_id: UUID,
) -> Path:
    ticks = _safe_path(batch_directory, partition.source_ticks_path)
    manifest = _safe_path(batch_directory, partition.source_manifest_path)
    if (
        ticks.parent != prepared_source.directory_path
        or manifest.parent != prepared_source.directory_path
        or _path_identity(prepared_source.directory_path) != prepared_source.directory_identity
    ):
        raise DukascopyMaterializationInputError(
            f"source directory changed for {partition.partition_id}"
        )
    if ticks != prepared_source.ticks_path or _path_state(ticks) != prepared_source.ticks_state:
        raise DukascopyMaterializationInputError(
            f"source tick target changed for {partition.partition_id}"
        )
    if manifest != prepared_source.manifest_path or (
        _path_state(manifest) != prepared_source.manifest_state
    ):
        raise DukascopyMaterializationInputError(
            f"source manifest target changed for {partition.partition_id}"
        )
    if _path_state(ticks)[2] != partition.source_ticks_size_bytes:
        raise DukascopyMaterializationInputError(
            f"source tick size changed for {partition.partition_id}"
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
    parsed = _load_pinned_json_contract(
        manifest,
        partition.source_manifest_sha256,
        DukascopyPartitionManifestV1,
        f"source manifest for {partition.partition_id}",
    )
    _verify_partition_manifest_contract(parsed, partition, plan_sha256, batch_run_id)
    return ticks


def _windows_handle_identity(handle: int) -> tuple[int, int]:  # pragma: no cover
    import ctypes

    class FileId128(ctypes.Structure):
        _fields_ = (("identifier", ctypes.c_ubyte * 16),)

    class FileIdInformation(ctypes.Structure):
        _fields_ = (
            ("volume_serial_number", ctypes.c_ulonglong),
            ("file_id", FileId128),
        )

    information = FileIdInformation()
    kernel32 = _windows_library("kernel32")
    get_information = kernel32.GetFileInformationByHandleEx
    get_information.argtypes = (
        ctypes.c_void_p,
        ctypes.c_int,
        ctypes.c_void_p,
        ctypes.c_uint32,
    )
    get_information.restype = ctypes.c_int
    if not get_information(
        ctypes.c_void_p(handle),
        18,
        ctypes.byref(information),
        ctypes.sizeof(information),
    ):
        error_number = _windows_last_error()
        raise OSError(error_number, _windows_error_message(error_number))
    identifier = int.from_bytes(bytes(information.file_id.identifier), "little")
    return int(information.volume_serial_number), identifier


def _windows_handle_attributes(handle: int) -> int:  # pragma: no cover
    import ctypes

    class FileAttributeTagInformation(ctypes.Structure):
        _fields_ = (
            ("file_attributes", ctypes.c_uint32),
            ("reparse_tag", ctypes.c_uint32),
        )

    information = FileAttributeTagInformation()
    kernel32 = _windows_library("kernel32")
    get_information = kernel32.GetFileInformationByHandleEx
    get_information.argtypes = (
        ctypes.c_void_p,
        ctypes.c_int,
        ctypes.c_void_p,
        ctypes.c_uint32,
    )
    get_information.restype = ctypes.c_int
    if not get_information(
        ctypes.c_void_p(handle),
        9,
        ctypes.byref(information),
        ctypes.sizeof(information),
    ):
        error_number = _windows_last_error()
        raise OSError(error_number, _windows_error_message(error_number))
    return int(information.file_attributes)


def _close_windows_handle(handle: int) -> None:  # pragma: no cover
    import ctypes

    kernel32 = _windows_library("kernel32")
    kernel32.CloseHandle(ctypes.c_void_p(handle))


def _open_windows_source_directory(  # pragma: no cover
    directory: Path, expected_identity: tuple[int, int]
) -> int:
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
        str(directory),
        0x0080,
        0x00000001,
        None,
        3,
        0x02000000 | 0x00200000,
        None,
    )
    invalid_handle = ctypes.c_void_p(-1).value
    if handle in (None, invalid_handle):
        error_number = _windows_last_error()
        raise OSError(error_number, _windows_error_message(error_number), str(directory))
    native_handle = int(handle)
    try:
        attributes = _windows_handle_attributes(native_handle)
        if (
            attributes & 0x00000400
            or not attributes & 0x00000010
            or _windows_handle_identity(native_handle) != expected_identity
        ):
            raise DukascopyMaterializationInputError(
                "included source directory changed before payload open"
            )
    except BaseException:
        _close_windows_handle(native_handle)
        raise
    return native_handle


def _open_windows_relative_payload(
    directory_handle: int,
    filename: str,
) -> int:  # pragma: no cover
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
        raise DukascopyMaterializationInputError("unsupported Windows native source-open ABI")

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
        0x00000001 | 0x00000080 | 0x00100000,
        ctypes.byref(object_attributes),
        ctypes.byref(io_status),
        None,
        0x00000080,
        0x00000001,
        1,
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
        attributes = _windows_handle_attributes(native_handle)
        if attributes & 0x00000400 or attributes & 0x00000010:
            raise DukascopyMaterializationInputError("included source payload is a reparse point")
        return _windows_open_osfhandle(native_handle, os.O_RDONLY)
    except BaseException:
        _close_windows_handle(native_handle)
        raise


@contextmanager
def _open_anchored_source_payload(
    source: Path,
    expected_directory_identity: tuple[int, int],
    expected_state: tuple[int, int, int, int],
) -> Iterator[BinaryIO]:
    directory_handle: int | None = None
    descriptor: int | None = None
    try:
        if os.name == "nt":  # pragma: no cover - platform adapter
            directory_handle = _open_windows_source_directory(
                source.parent, expected_directory_identity
            )
            descriptor = _open_windows_relative_payload(directory_handle, source.name)
        elif os.name == "posix":  # pragma: no cover - platform adapter
            directory_flags = (
                os.O_RDONLY | getattr(os, "O_DIRECTORY", 0) | getattr(os, "O_NOFOLLOW", 0)
            )
            directory_handle = os.open(source.parent, directory_flags)
            directory_status = os.fstat(directory_handle)
            if (directory_status.st_dev, directory_status.st_ino) != expected_directory_identity:
                raise DukascopyMaterializationInputError(
                    "included source directory changed before payload open"
                )
            descriptor = os.open(
                source.name,
                os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0),
                dir_fd=directory_handle,
            )
        else:  # pragma: no cover - unsupported platform
            raise DukascopyMaterializationInputError(
                "anchored source payload access is unsupported on this operating system"
            )
        status = os.fstat(descriptor)
        actual_state = (status.st_dev, status.st_ino, status.st_size, status.st_mtime_ns)
        if actual_state != expected_state:
            raise DukascopyMaterializationInputError(
                f"source tick target changed before reading {source.name}"
            )
        with os.fdopen(descriptor, "rb") as stream:
            descriptor = None
            yield cast(BinaryIO, stream)
    finally:
        if descriptor is not None:
            with suppress(OSError):
                os.close(descriptor)
        if directory_handle is not None:
            if os.name == "nt":  # pragma: no cover - platform adapter
                _close_windows_handle(directory_handle)
            else:
                with suppress(OSError):
                    os.close(directory_handle)


def _copy_verified_payload(
    source: Path,
    destination: Path,
    expected_directory_identity: tuple[int, int],
    expected_state: tuple[int, int, int, int],
    expected_size: int,
    expected_sha256: str,
) -> tuple[int, str]:
    """Copy once from a single source handle and verify the exact bytes consumed."""

    destination.parent.mkdir(parents=True, exist_ok=False)
    digest = hashlib.sha256()
    size = 0
    try:
        with (
            _open_anchored_source_payload(
                source, expected_directory_identity, expected_state
            ) as input_stream,
            destination.open("xb") as output_stream,
        ):
            while chunk := input_stream.read(1024 * 1024):
                output_stream.write(chunk)
                digest.update(chunk)
                size += len(chunk)
    except OSError as exc:
        raise DukascopyMaterializationInputError(
            f"cannot copy verified source payload {source}: {exc}"
        ) from exc
    actual_sha256 = digest.hexdigest()
    if size != expected_size:
        raise DukascopyMaterializationInputError(
            f"source tick size changed while reading {source.name}"
        )
    if actual_sha256 != expected_sha256:
        raise DukascopyMaterializationInputError(
            f"source tick SHA-256 changed while reading {source.name}"
        )
    return size, actual_sha256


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


def _publish_posix_staging_no_replace(  # pragma: no cover - platform adapter
    staging: Path,
    destination: Path,
    parent_lock: _OutputParentLock,
) -> None:
    import ctypes

    renameat2 = getattr(ctypes.CDLL(None, use_errno=True), "renameat2", None)
    if renameat2 is None:
        raise DukascopyMaterializationInputError(
            "atomic renameat2(RENAME_NOREPLACE) is unavailable"
        )
    renameat2.argtypes = (
        ctypes.c_int,
        ctypes.c_char_p,
        ctypes.c_int,
        ctypes.c_char_p,
        ctypes.c_uint,
    )
    renameat2.restype = ctypes.c_int
    if parent_lock.posix_fd is None:
        raise DukascopyMaterializationInputError("locked POSIX destination parent is unavailable")
    result = renameat2(
        parent_lock.posix_fd,
        os.fsencode(staging.name),
        parent_lock.posix_fd,
        os.fsencode(destination.name),
        1,
    )
    if result != 0:
        error_number = ctypes.get_errno()
        if error_number == errno.EEXIST:
            raise DukascopyMaterializationInputError(
                "derived dataset destination appeared before publication"
            )
        raise OSError(error_number, os.strerror(error_number), str(destination))


def _publish_staging_no_replace(
    staging: Path,
    destination: Path,
    prepared: _PreparedMaterialization,
    staging_identity: tuple[int, int],
    parent_lock: _OutputParentLock,
) -> None:
    """Atomically publish without replacing a concurrently created destination."""

    try:
        current_parent = prepared.request.output_directory.parent.resolve(strict=True)
    except (OSError, RuntimeError) as exc:
        raise DukascopyMaterializationInputError(
            f"cannot resolve destination parent before publication: {exc}"
        ) from exc
    if (
        staging.is_symlink()
        or staging.is_junction()
        or _path_identity(staging) != staging_identity
        or current_parent != prepared.output_directory.parent
        or _path_identity(current_parent) != prepared.output_parent_identity
    ):
        raise DukascopyMaterializationInputError(
            "staging or destination parent changed before publication"
        )
    if os.path.lexists(destination):
        raise DukascopyMaterializationInputError(
            "derived dataset destination appeared before publication"
        )
    try:
        if os.name == "nt":  # pragma: no cover - platform adapter
            os.rename(staging, destination)
            return
        if os.name == "posix":  # pragma: no cover - platform adapter
            _publish_posix_staging_no_replace(staging, destination, parent_lock)
            return
        else:  # pragma: no cover - unsupported platform
            raise DukascopyMaterializationInputError(
                "atomic no-replace publication is unsupported on this operating system"
            )
    except DukascopyMaterializationInputError:
        raise
    except OSError as exc:
        raise DukascopyMaterializationInputError(
            f"cannot publish materialized dataset atomically: {exc}"
        ) from exc


def _cleanup_owned_staging(staging: Path, identity: tuple[int, int]) -> None:
    if not os.path.lexists(staging):
        return
    if staging.is_symlink() or staging.is_junction() or _path_identity(staging) != identity:
        raise DukascopyMaterializationInputError(
            "staging identity changed; refusing unsafe recursive cleanup"
        )
    try:
        shutil.rmtree(staging)
    except OSError as exc:
        raise DukascopyMaterializationInputError(
            f"cannot clean failed materialization staging: {exc}"
        ) from exc


def materialize_dukascopy_canonical_dataset(
    repository_root: Path,
    expected_repository_commit: str,
    raw_acquisition_root: Path,
    batch_directory: Path,
    lineage_plan_path: Path,
    canonical_decision_path: Path,
    output_directory: Path,
    validation_report_path: Path,
) -> DukascopyMaterializedDatasetManifestV1:
    """Materialize only the frozen production paths and evidence pins."""

    if os.name != "nt":
        raise DukascopyMaterializationInputError(
            "production canonical materialization is supported only on Windows; run it only on "
            "the separately authorized host"
        )
    return _materialize_dukascopy_canonical_dataset_with_pins(
        repository_root,
        expected_repository_commit,
        raw_acquisition_root,
        batch_directory,
        lineage_plan_path,
        canonical_decision_path,
        output_directory,
        validation_report_path,
        pins=DukascopyMaterializationPinsV2(),
    )


def _materialize_dukascopy_canonical_dataset_with_pins(
    repository_root: Path,
    expected_repository_commit: str,
    raw_acquisition_root: Path,
    batch_directory: Path,
    lineage_plan_path: Path,
    canonical_decision_path: Path,
    output_directory: Path,
    validation_report_path: Path,
    *,
    pins: DukascopyMaterializationPinsV2,
) -> DukascopyMaterializedDatasetManifestV1:
    """Rerun the full guard and materialize 522 partitions in the same process."""

    request = _MaterializationRequest(
        repository_root=repository_root,
        expected_repository_commit=expected_repository_commit,
        raw_acquisition_root=raw_acquisition_root,
        batch_directory=batch_directory,
        lineage_plan_path=lineage_plan_path,
        canonical_decision_path=canonical_decision_path,
        output_directory=output_directory,
        validation_report_path=validation_report_path,
    )
    active_pins = pins
    initial = _prepare_materialization(request, active_pins, verify_partition_manifests=True)
    _verify_running_code_repository(initial.repository_root)
    final = _prepare_materialization(request, active_pins, verify_partition_manifests=True)
    _verify_running_code_repository(final.repository_root)
    _verify_prepared_state_unchanged(initial, final)
    staging, staging_identity, parent_lock = _create_guarded_staging_directory(final)
    lineage = final.lineage
    materialized: list[DukascopyMaterializedPartitionV1] = []
    published = False
    try:
        for partition in lineage.partitions:
            if (
                partition.requested_from_utc >= lineage.holdout_from_utc
            ):  # pragma: no cover - validated lineage
                raise DukascopyMaterializationInputError(
                    "holdout partition entered included lineage"
                )
            source_ticks = _verify_source_partition(
                final.batch_directory,
                partition,
                final.source_partitions[partition.partition_index],
                final.plan_by_index[partition.partition_index],
                final.batch_by_index[partition.partition_index],
                lineage.source_plan_file_sha256,
                active_pins.canonical_batch_run_id,
            )
            relative_output = f"partitions/{partition.partition_id}/ticks.csv.gz"
            destination = staging.joinpath(*PurePosixPath(relative_output).parts)
            if partition.action is DukascopyDerivedPartitionAction.PASS_THROUGH:
                ticks_size_bytes, ticks_sha256 = _copy_verified_payload(
                    source_ticks,
                    destination,
                    final.source_partitions[partition.partition_index].directory_identity,
                    final.source_partitions[partition.partition_index].ticks_state,
                    partition.source_ticks_size_bytes,
                    partition.source_ticks_sha256,
                )
            else:
                snapshot = staging / ".verified-source" / f"{partition.partition_id}.csv.gz"
                _copy_verified_payload(
                    source_ticks,
                    snapshot,
                    final.source_partitions[partition.partition_index].directory_identity,
                    final.source_partitions[partition.partition_index].ticks_state,
                    partition.source_ticks_size_bytes,
                    partition.source_ticks_sha256,
                )
                _write_quarantined_ticks(snapshot, destination, lineage.quarantine_transform)
                snapshot.unlink()
                snapshot.parent.rmdir()
                ticks_size_bytes = destination.stat().st_size
                ticks_sha256 = sha256_file(destination)
            materialized.append(
                DukascopyMaterializedPartitionV1(
                    partition_index=partition.partition_index,
                    partition_id=partition.partition_id,
                    requested_from_utc=partition.requested_from_utc,
                    requested_to_exclusive_utc=partition.requested_to_exclusive_utc,
                    research_role=partition.research_role,
                    action=partition.action,
                    ticks_path=relative_output,
                    ticks_size_bytes=ticks_size_bytes,
                    ticks_sha256=ticks_sha256,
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
        if os.path.lexists(final.validation_report_path):
            raise DukascopyMaterializationInputError(
                "independent validation report destination appeared during materialization"
            )
        _publish_staging_no_replace(
            staging,
            final.output_directory,
            final,
            staging_identity,
            parent_lock,
        )
        published = True
        return manifest
    finally:
        try:
            if not published:
                _cleanup_owned_staging(staging, staging_identity)
        finally:
            _close_output_parent_lock(parent_lock)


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
    if (
        manifest.source_batch_callback_count != active_pins.source_batch_callback_count
    ):  # pragma: no cover - pin verifier
        findings.append("SOURCE_BATCH_CALLBACK_COUNT_MISMATCH")
    if (
        manifest.included_source_callback_count != active_pins.included_source_callback_count
    ):  # pragma: no cover - pin verifier
        findings.append("INCLUDED_SOURCE_CALLBACK_COUNT_MISMATCH")
    if (
        manifest.derived_callback_count != active_pins.derived_callback_count
    ):  # pragma: no cover - pin verifier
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
