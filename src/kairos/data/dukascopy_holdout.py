"""Metadata-only, create-once commitment for the sealed Dukascopy holdout."""

from __future__ import annotations

import hashlib
import json
import os
import re
import subprocess
from contextlib import suppress
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path, PurePosixPath
from typing import Any, Literal
from uuid import UUID

from pydantic import Field, ValidationError, computed_field, model_validator

from kairos.contracts import StrictContract
from kairos.contracts.types import NonEmptyString, UtcDatetime
from kairos.data.dukascopy_batch import (
    MANIFEST_PATH_PATTERN,
    PARTITION_ID_PATTERN,
    TICKS_PATH_PATTERN,
    DukascopyAcquisitionPlanV1,
    DukascopyBatchManifestV1,
)
from kairos.data.dukascopy_derived import (
    APPROVED_FROM_UTC,
    APPROVED_TO_EXCLUSIVE_UTC,
    EXPECTED_HOLDOUT_PARTITIONS,
    EXPECTED_INCLUDED_PARTITIONS,
    EXPECTED_SOURCE_PARTITIONS,
    HOLDOUT_FROM_UTC,
)
from kairos.data.dukascopy_materialized import (
    APPROVED_CANONICAL_BATCH_DIRECTORY,
    APPROVED_DERIVED_DATASET_DIRECTORY,
    APPROVED_VALIDATION_REPORT_PATH,
    CANONICAL_BATCH_RUN_ID,
    CANONICAL_COMPARISON_FILE_SHA256,
    CANONICAL_DECISION_CONTRACT_SHA256,
    CANONICAL_DECISION_FILE_SHA256,
    CANONICAL_DERIVED_CALLBACK_COUNT,
    CANONICAL_INCLUDED_SOURCE_CALLBACK_COUNT,
    CANONICAL_LINEAGE_CONTRACT_SHA256,
    CANONICAL_LINEAGE_FILE_SHA256,
    CANONICAL_QUARANTINED_ROW_COUNT,
    CANONICAL_SOURCE_BATCH_CALLBACK_COUNT,
    CANONICAL_SOURCE_BATCH_MANIFEST_SHA256,
    CANONICAL_SOURCE_PLAN_FILE_SHA256,
    DukascopyMaterializedDatasetManifestV1,
    DukascopyMaterializedDatasetValidationReportV1,
)
from kairos.research.audit import RESERVED_DUKASCOPY_HOLDOUT_COMMITMENT_FILENAME
from kairos.research.contracts import HoldoutStatus

SHA256_PATTERN = r"^[0-9a-f]{64}$"
COMMIT_PATTERN = re.compile(r"^[0-9a-f]{40}$")
MATERIALIZATION_REPOSITORY_COMMIT = "fa4f7b3e79ea9833bd2429cfa08acb9f3f364ed5"
MATERIALIZED_VALIDATION_REPORT_SHA256 = (
    "ebf217d4a6d5154022a5e5b7616c6f2de9887121a4dc85dd402d728ce7cc13aa"
)
# Proposed only: a separate reviewed decision must approve this exact create-once destination.
PROPOSED_HOLDOUT_COMMITMENT_PATH = (
    r"D:\KAIROS_PRIVATE\validation\sealed-holdout-a050ef31-1133-4afe-b833-aecfc0cb6a1a"
    rf"\{RESERVED_DUKASCOPY_HOLDOUT_COMMITMENT_FILENAME}"
)


class DukascopyHoldoutCommitmentError(ValueError):
    """Raised when a sealed-holdout commitment cannot be proven safe."""


class DukascopySealedHoldoutPartitionV1(StrictContract):
    """Frozen source metadata for one holdout partition; no payload path is opened."""

    partition_index: int = Field(ge=0)
    partition_id: str = Field(pattern=PARTITION_ID_PATTERN)
    requested_from_utc: UtcDatetime
    requested_to_exclusive_utc: UtcDatetime
    source_ticks_path: str = Field(pattern=TICKS_PATH_PATTERN)
    source_ticks_size_bytes: int = Field(ge=0)
    source_ticks_sha256: str = Field(pattern=SHA256_PATTERN)
    source_manifest_path: str = Field(pattern=MANIFEST_PATH_PATTERN)
    source_manifest_sha256: str = Field(pattern=SHA256_PATTERN)
    source_callback_count: int = Field(ge=0)
    first_event_time_utc: UtcDatetime | None
    last_event_time_utc: UtcDatetime | None

    @model_validator(mode="after")
    def validate_identity(self) -> DukascopySealedHoldoutPartitionV1:
        expected_id = (
            f"p{self.partition_index:05d}_"
            f"{self.requested_from_utc:%Y%m%d}_{self.requested_to_exclusive_utc:%Y%m%d}"
        )
        if self.partition_id != expected_id:
            raise ValueError(f"partition_id must be {expected_id}")
        prefix = f"partitions/{expected_id}"
        if self.source_ticks_path != f"{prefix}/ticks.csv.gz":
            raise ValueError("holdout ticks metadata path changed or escaped")
        if self.source_manifest_path != f"{prefix}/partition-manifest.json":
            raise ValueError("holdout manifest metadata path changed or escaped")
        return self


class DukascopySealedHoldoutCommitmentV1(StrictContract):
    """Versioned metadata commitment for the untouched 52-week final holdout."""

    schema_version: Literal["dukascopy_sealed_holdout_commitment.v1"] = (
        "dukascopy_sealed_holdout_commitment.v1"
    )
    source: Literal["dukascopy-jforex-history"] = "dukascopy-jforex-history"
    instrument: Literal["EUR/USD"] = "EUR/USD"
    status: Literal[HoldoutStatus.SEALED] = HoldoutStatus.SEALED
    sealed_at: UtcDatetime
    commitment_repository_commit: str = Field(pattern=r"^[0-9a-f]{40}$")
    materialization_repository_commit: str = Field(pattern=r"^[0-9a-f]{40}$")
    canonical_batch_run_id: UUID
    canonical_batch_directory: NonEmptyString
    materialized_dataset_directory: NonEmptyString
    validation_report_path: NonEmptyString
    source_plan_file_sha256: str = Field(pattern=SHA256_PATTERN)
    source_batch_manifest_sha256: str = Field(pattern=SHA256_PATTERN)
    materialized_dataset_manifest_sha256: str = Field(pattern=SHA256_PATTERN)
    materialized_dataset_contract_sha256: str = Field(pattern=SHA256_PATTERN)
    materialized_validation_report_sha256: str = Field(pattern=SHA256_PATTERN)
    approved_from_utc: UtcDatetime
    holdout_from_utc: UtcDatetime
    holdout_to_exclusive_utc: UtcDatetime
    source_partition_count: int = Field(gt=0)
    included_partition_count: int = Field(gt=0)
    sealed_holdout_partition_count: int = Field(gt=0)
    holdout_partition_indices: tuple[int, ...] = Field(min_length=1)
    holdout_indices_sha256: str = Field(pattern=SHA256_PATTERN)
    source_batch_callback_count: int = Field(gt=0)
    included_source_callback_count: int = Field(ge=0)
    holdout_source_callback_count: int = Field(ge=0)
    derived_callback_count: int = Field(ge=0)
    quarantined_row_count: int = Field(ge=0)
    partitions: tuple[DukascopySealedHoldoutPartitionV1, ...] = Field(min_length=1)
    source_payload_read: Literal[False] = False
    holdout_payload_read: Literal[False] = False
    holdout_action: Literal["DO_NOT_READ_OR_MATERIALIZE"] = "DO_NOT_READ_OR_MATERIALIZE"
    performance_research_ready: Literal[False] = False

    @model_validator(mode="after")
    def validate_commitment(self) -> DukascopySealedHoldoutCommitmentV1:
        if (
            self.approved_from_utc,
            self.holdout_from_utc,
            self.holdout_to_exclusive_utc,
        ) != (APPROVED_FROM_UTC, HOLDOUT_FROM_UTC, APPROVED_TO_EXCLUSIVE_UTC):
            raise ValueError("approved holdout boundaries changed")
        if (
            self.source_partition_count,
            self.included_partition_count,
            self.sealed_holdout_partition_count,
        ) != (
            EXPECTED_SOURCE_PARTITIONS,
            EXPECTED_INCLUDED_PARTITIONS,
            EXPECTED_HOLDOUT_PARTITIONS,
        ):
            raise ValueError("approved holdout partition counts changed")
        expected_indices = tuple(range(EXPECTED_INCLUDED_PARTITIONS, EXPECTED_SOURCE_PARTITIONS))
        if self.holdout_partition_indices != expected_indices:
            raise ValueError("sealed holdout indices changed")
        expected_indices_sha256 = _sha256_document(expected_indices)
        if self.holdout_indices_sha256 != expected_indices_sha256:
            raise ValueError("sealed holdout index commitment changed")
        if (
            len(self.partitions) != EXPECTED_HOLDOUT_PARTITIONS
            or tuple(item.partition_index for item in self.partitions) != expected_indices
        ):
            raise ValueError("sealed holdout partition metadata is incomplete")
        if self.partitions[0].requested_from_utc != HOLDOUT_FROM_UTC:
            raise ValueError("sealed holdout does not begin at the approved boundary")
        if self.partitions[-1].requested_to_exclusive_utc != APPROVED_TO_EXCLUSIVE_UTC:
            raise ValueError("sealed holdout does not end at the approved boundary")
        for previous, current in zip(self.partitions, self.partitions[1:], strict=False):
            if previous.requested_to_exclusive_utc != current.requested_from_utc:
                raise ValueError("sealed holdout partitions are not exactly adjacent")
        if self.holdout_source_callback_count != sum(
            item.source_callback_count for item in self.partitions
        ):
            raise ValueError("sealed holdout callback count changed")
        if self.source_batch_callback_count != (
            self.included_source_callback_count + self.holdout_source_callback_count
        ):
            raise ValueError("source callback accounting does not isolate the sealed holdout")
        return self

    @computed_field  # type: ignore[prop-decorator]
    @property
    def commitment_contract_sha256(self) -> str:
        return _sha256_document(
            self.model_dump(
                mode="json",
                exclude={"commitment_contract_sha256"},
                exclude_computed_fields=True,
            )
        )


class DukascopyHoldoutCommitmentPinsV1(StrictContract):
    """Reviewed production identities; tests replace them only with synthetic fixtures."""

    materialization_repository_commit: str = Field(
        default=MATERIALIZATION_REPOSITORY_COMMIT, pattern=r"^[0-9a-f]{40}$"
    )
    canonical_batch_run_id: UUID = CANONICAL_BATCH_RUN_ID
    canonical_batch_directory: str = APPROVED_CANONICAL_BATCH_DIRECTORY
    materialized_dataset_directory: str = APPROVED_DERIVED_DATASET_DIRECTORY
    validation_report_path: str = APPROVED_VALIDATION_REPORT_PATH
    commitment_path: str = PROPOSED_HOLDOUT_COMMITMENT_PATH
    validation_report_sha256: str = Field(
        default=MATERIALIZED_VALIDATION_REPORT_SHA256, pattern=SHA256_PATTERN
    )
    canonical_decision_file_sha256: str = Field(
        default=CANONICAL_DECISION_FILE_SHA256, pattern=SHA256_PATTERN
    )
    canonical_decision_contract_sha256: str = Field(
        default=CANONICAL_DECISION_CONTRACT_SHA256, pattern=SHA256_PATTERN
    )
    comparison_report_sha256: str = Field(
        default=CANONICAL_COMPARISON_FILE_SHA256, pattern=SHA256_PATTERN
    )
    lineage_plan_sha256: str = Field(default=CANONICAL_LINEAGE_FILE_SHA256, pattern=SHA256_PATTERN)
    lineage_contract_sha256: str = Field(
        default=CANONICAL_LINEAGE_CONTRACT_SHA256, pattern=SHA256_PATTERN
    )
    source_plan_file_sha256: str = Field(
        default=CANONICAL_SOURCE_PLAN_FILE_SHA256, pattern=SHA256_PATTERN
    )
    source_batch_manifest_sha256: str = Field(
        default=CANONICAL_SOURCE_BATCH_MANIFEST_SHA256, pattern=SHA256_PATTERN
    )
    source_batch_callback_count: int = Field(default=CANONICAL_SOURCE_BATCH_CALLBACK_COUNT, gt=0)
    included_source_callback_count: int = Field(
        default=CANONICAL_INCLUDED_SOURCE_CALLBACK_COUNT, ge=0
    )
    derived_callback_count: int = Field(default=CANONICAL_DERIVED_CALLBACK_COUNT, ge=0)
    quarantined_row_count: int = Field(default=CANONICAL_QUARANTINED_ROW_COUNT, ge=0)


@dataclass(frozen=True)
class _MetadataSnapshot:
    path: Path
    label: str
    identity: tuple[int, int]
    state: tuple[int, int, int, int]
    sha256: str


@dataclass(frozen=True)
class _PreparedCommitment:
    repository_root: Path
    expected_repository_commit: str
    batch_directory: Path
    dataset_directory: Path
    validation_report_path: Path
    destination: Path
    destination_parent_identity: tuple[int, int]
    directory_identities: tuple[tuple[Path, tuple[int, int]], ...]
    snapshots: tuple[_MetadataSnapshot, ...]
    commitment: DukascopySealedHoldoutCommitmentV1


@dataclass(frozen=True)
class DukascopyHoldoutSealResult:
    """Exact committed contract and digest of the bytes written under the parent guard."""

    commitment: DukascopySealedHoldoutCommitmentV1
    commitment_file_sha256: str


@dataclass(frozen=True)
class _DestinationParentLock:
    windows_handle: int | None = None
    posix_fd: int | None = None


def _sha256_document(document: object) -> str:
    encoded = json.dumps(document, sort_keys=True, separators=(",", ":"), default=str)
    return hashlib.sha256(encoded.encode("utf-8")).hexdigest()


def _canonical_line(contract: StrictContract) -> bytes:
    document = contract.model_dump(mode="json", exclude_computed_fields=True)
    return (json.dumps(document, sort_keys=True, separators=(",", ":")) + "\n").encode("utf-8")


def _require_absolute_path(path: Path, label: str) -> None:
    if not path.is_absolute() or ".." in path.parts:
        raise DukascopyHoldoutCommitmentError(
            f"{label} must be an absolute path without parent traversal"
        )


def _reject_link_components(path: Path, label: str) -> None:
    current = Path(path.anchor)
    for part in path.parts[1:]:
        current /= part
        if os.path.lexists(current) and (current.is_symlink() or current.is_junction()):
            raise DukascopyHoldoutCommitmentError(f"{label} contains a symbolic link or junction")


def _resolve_existing_path(path: Path, label: str, *, directory: bool) -> Path:
    _require_absolute_path(path, label)
    _reject_link_components(path, label)
    try:
        resolved = path.resolve(strict=True)
    except (OSError, RuntimeError) as exc:
        raise DukascopyHoldoutCommitmentError(f"required {label} is missing: {exc}") from exc
    valid = resolved.is_dir() if directory else resolved.is_file()
    if not valid:
        kind = "directory" if directory else "file"
        raise DukascopyHoldoutCommitmentError(f"required {label} is not a {kind}")
    return resolved


def _resolve_new_destination(path: Path) -> Path:
    _require_absolute_path(path, "holdout commitment destination")
    _reject_link_components(path, "holdout commitment destination")
    if os.path.lexists(path):
        raise DukascopyHoldoutCommitmentError(
            "holdout is already sealed or commitment destination already exists, including a "
            "partial create that requires reviewed recovery"
        )
    parent = _resolve_existing_path(
        path.parent, "holdout commitment destination parent", directory=True
    )
    return parent / path.name


def _path_identity(path: Path) -> tuple[int, int]:
    try:
        status = path.stat()
    except OSError as exc:
        raise DukascopyHoldoutCommitmentError(
            f"cannot inspect path identity {path}: {exc}"
        ) from exc
    return status.st_dev, status.st_ino


def _path_state(path: Path) -> tuple[int, int, int, int]:
    try:
        status = path.stat()
    except OSError as exc:
        raise DukascopyHoldoutCommitmentError(
            f"cannot inspect metadata state {path}: {exc}"
        ) from exc
    return _path_state_from_stat(status)


def _path_state_from_stat(status: os.stat_result) -> tuple[int, int, int, int]:
    return status.st_dev, status.st_ino, status.st_size, status.st_mtime_ns


def _same_configured_path(actual: Path, approved: str) -> bool:
    return os.path.normcase(os.path.normpath(str(actual))) == os.path.normcase(
        os.path.normpath(approved)
    )


def _verify_configured_path(actual: Path, approved: str, label: str) -> None:
    if not _same_configured_path(actual, approved):
        raise DukascopyHoldoutCommitmentError(f"{label} is not the approved path")


def _git_read(repository_root: Path, *arguments: str) -> str:
    environment = os.environ.copy()
    for name in tuple(environment):
        if name.startswith("GIT_"):
            environment.pop(name)
    environment["GIT_OPTIONAL_LOCKS"] = "0"
    try:
        completed = subprocess.run(
            [
                "git",
                "--no-optional-locks",
                "-c",
                "core.fsmonitor=false",
                "-C",
                str(repository_root),
                *arguments,
            ],
            check=False,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="strict",
            env=environment,
            timeout=30,
        )
    except (OSError, subprocess.SubprocessError, UnicodeError) as exc:
        raise DukascopyHoldoutCommitmentError(f"cannot inspect repository: {exc}") from exc
    if completed.returncode != 0:
        detail = completed.stderr.strip() or "git command failed"
        raise DukascopyHoldoutCommitmentError(f"cannot inspect repository: {detail}")
    return completed.stdout.rstrip("\r\n")


def _verify_repository_state(repository_root: Path, expected_commit: str) -> None:
    if not COMMIT_PATTERN.fullmatch(expected_commit):
        raise DukascopyHoldoutCommitmentError("expected repository commit must be 40 lowercase hex")
    top_level = Path(_git_read(repository_root, "rev-parse", "--show-toplevel")).resolve(
        strict=True
    )
    if top_level != repository_root:
        raise DukascopyHoldoutCommitmentError("repository root identity changed")
    if _git_read(repository_root, "rev-parse", "HEAD") != expected_commit:
        raise DukascopyHoldoutCommitmentError("repository commit differs from the reviewed commit")
    index_entries = _git_read(repository_root, "ls-files", "-v", "-z")
    for entry in index_entries.split("\0"):
        if not entry:
            continue
        if len(entry) < 3 or entry[1] != " ":
            raise DukascopyHoldoutCommitmentError(
                "cannot verify repository index flags from git ls-files"
            )
        if entry[0] == "S" or entry[0].islower():
            raise DukascopyHoldoutCommitmentError(
                "repository index contains assume-unchanged or skip-worktree entries"
            )
    if _git_read(repository_root, "status", "--porcelain=v1", "--untracked-files=all"):
        raise DukascopyHoldoutCommitmentError("repository must be clean to use the holdout gate")


def _running_code_repository_root() -> Path:
    module_directory = Path(__file__).resolve(strict=True).parent
    top_level_text = _git_read(module_directory, "rev-parse", "--show-toplevel")
    try:
        return Path(top_level_text).resolve(strict=True)
    except (OSError, RuntimeError) as exc:
        raise DukascopyHoldoutCommitmentError(
            f"cannot resolve the running code repository: {exc}"
        ) from exc


def _verify_running_code_repository(repository_root: Path) -> None:
    if _running_code_repository_root() != repository_root:
        raise DukascopyHoldoutCommitmentError(
            "running holdout gate code is not loaded from the verified repository"
        )


def _load_metadata[ContractT: StrictContract](
    path: Path,
    contract_type: type[ContractT],
    label: str,
) -> tuple[ContractT, _MetadataSnapshot]:
    try:
        payload = path.read_bytes()
    except OSError as exc:
        raise DukascopyHoldoutCommitmentError(f"cannot read {label}: {exc}") from exc
    digest = hashlib.sha256(payload).hexdigest()
    try:
        contract = contract_type.model_validate_json(payload)
    except (UnicodeError, ValidationError) as exc:
        raise DukascopyHoldoutCommitmentError(f"invalid {label}: {exc}") from exc
    return contract, _MetadataSnapshot(
        path=path,
        label=label,
        identity=_path_identity(path),
        state=_path_state(path),
        sha256=digest,
    )


def _verify_metadata_snapshot(snapshot: _MetadataSnapshot) -> None:
    resolved = _resolve_existing_path(snapshot.path, snapshot.label, directory=False)
    if resolved != snapshot.path or _path_identity(resolved) != snapshot.identity:
        raise DukascopyHoldoutCommitmentError(f"{snapshot.label} identity changed before sealing")
    if _path_state(resolved) != snapshot.state:
        raise DukascopyHoldoutCommitmentError(f"{snapshot.label} state changed before sealing")
    try:
        digest = hashlib.sha256(resolved.read_bytes()).hexdigest()
    except OSError as exc:
        raise DukascopyHoldoutCommitmentError(
            f"cannot re-read {snapshot.label} before sealing: {exc}"
        ) from exc
    if digest != snapshot.sha256:
        raise DukascopyHoldoutCommitmentError(f"{snapshot.label} changed before sealing")


def _verify_materialized_evidence(
    manifest: DukascopyMaterializedDatasetManifestV1,
    manifest_sha256: str,
    report: DukascopyMaterializedDatasetValidationReportV1,
    report_sha256: str,
    pins: DukascopyHoldoutCommitmentPinsV1,
) -> None:
    if report_sha256 != pins.validation_report_sha256:
        raise DukascopyHoldoutCommitmentError("validation report SHA-256 differs from the pin")
    if (
        not report.validation_passed
        or report.findings
        or report.dataset_manifest_sha256 != manifest_sha256
        or report.dataset_contract_sha256 != manifest.dataset_contract_sha256
        or report.validated_partition_count != EXPECTED_INCLUDED_PARTITIONS
        or report.validated_callback_count != pins.derived_callback_count
        or report.quarantined_row_count != pins.quarantined_row_count
        or report.raw_evidence_read
        or report.holdout_payload_read
        or report.performance_research_ready
    ):
        raise DukascopyHoldoutCommitmentError(
            "materialized dataset validation evidence is not the approved passing result"
        )
    if (
        manifest.canonical_batch_run_id != pins.canonical_batch_run_id
        or manifest.canonical_decision_file_sha256 != pins.canonical_decision_file_sha256
        or manifest.canonical_decision_contract_sha256 != pins.canonical_decision_contract_sha256
        or manifest.comparison_report_sha256 != pins.comparison_report_sha256
        or manifest.lineage_plan_sha256 != pins.lineage_plan_sha256
        or manifest.lineage_contract_sha256 != pins.lineage_contract_sha256
        or manifest.source_plan_file_sha256 != pins.source_plan_file_sha256
        or manifest.source_batch_manifest_sha256 != pins.source_batch_manifest_sha256
        or manifest.source_batch_callback_count != pins.source_batch_callback_count
        or manifest.included_source_callback_count != pins.included_source_callback_count
        or manifest.derived_callback_count != pins.derived_callback_count
        or manifest.quarantine_transform.excluded_row_count != pins.quarantined_row_count
        or manifest.holdout_action != "DO_NOT_READ_OR_MATERIALIZE"
        or manifest.performance_research_ready
    ):
        raise DukascopyHoldoutCommitmentError("materialized dataset identity differs from the pins")


def _validate_metadata_path(path: str, expected: str, label: str) -> None:
    parsed = PurePosixPath(path)
    if parsed.is_absolute() or ".." in parsed.parts or path != expected:
        raise DukascopyHoldoutCommitmentError(f"{label} changed or escaped the source batch")


def _holdout_partitions(
    plan: DukascopyAcquisitionPlanV1,
    batch: DukascopyBatchManifestV1,
    pins: DukascopyHoldoutCommitmentPinsV1,
) -> tuple[DukascopySealedHoldoutPartitionV1, ...]:
    if (
        plan.requested_from_utc != APPROVED_FROM_UTC
        or plan.requested_to_exclusive_utc != APPROVED_TO_EXCLUSIVE_UTC
        or plan.partition_days != 7
        or len(plan.partitions) != EXPECTED_SOURCE_PARTITIONS
        or batch.batch_run_id != pins.canonical_batch_run_id
        or batch.plan_file_sha256 != pins.source_plan_file_sha256
        or batch.requested_from_utc != APPROVED_FROM_UTC
        or batch.requested_to_exclusive_utc != APPROVED_TO_EXCLUSIVE_UTC
        or batch.partition_days != 7
        or not batch.all_partitions_loaded
        or batch.partition_count != EXPECTED_SOURCE_PARTITIONS
        or batch.total_callback_count != pins.source_batch_callback_count
    ):
        raise DukascopyHoldoutCommitmentError(
            "canonical source metadata boundaries or identity changed"
        )
    for planned, summary in zip(plan.partitions, batch.partitions, strict=True):
        prefix = f"partitions/{planned.partition_id}"
        _validate_metadata_path(summary.ticks_path, f"{prefix}/ticks.csv.gz", "ticks metadata path")
        _validate_metadata_path(
            summary.manifest_path,
            f"{prefix}/partition-manifest.json",
            "partition-manifest metadata path",
        )
        if planned.partition_index != summary.partition_index or (
            planned.partition_id != summary.partition_id
        ):
            raise DukascopyHoldoutCommitmentError("source plan and batch identities diverged")
        if not summary.all_data_loaded:
            raise DukascopyHoldoutCommitmentError(
                "source metadata contains an incomplete partition"
            )
    expected_indices = tuple(range(EXPECTED_INCLUDED_PARTITIONS, EXPECTED_SOURCE_PARTITIONS))
    planned_holdout = plan.partitions[EXPECTED_INCLUDED_PARTITIONS:]
    summarized_holdout = batch.partitions[EXPECTED_INCLUDED_PARTITIONS:]
    if (
        len(planned_holdout) != EXPECTED_HOLDOUT_PARTITIONS
        or len(summarized_holdout) != EXPECTED_HOLDOUT_PARTITIONS
        or tuple(item.partition_index for item in planned_holdout) != expected_indices
        or tuple(item.partition_index for item in summarized_holdout) != expected_indices
        or planned_holdout[0].requested_from_utc != HOLDOUT_FROM_UTC
        or planned_holdout[-1].requested_to_exclusive_utc != APPROVED_TO_EXCLUSIVE_UTC
    ):
        raise DukascopyHoldoutCommitmentError(
            "sealed holdout boundaries, count, or indices changed"
        )
    return tuple(
        DukascopySealedHoldoutPartitionV1(
            partition_index=planned.partition_index,
            partition_id=planned.partition_id,
            requested_from_utc=planned.requested_from_utc,
            requested_to_exclusive_utc=planned.requested_to_exclusive_utc,
            source_ticks_path=summary.ticks_path,
            source_ticks_size_bytes=summary.ticks_size_bytes,
            source_ticks_sha256=summary.ticks_sha256,
            source_manifest_path=summary.manifest_path,
            source_manifest_sha256=summary.partition_manifest_sha256,
            source_callback_count=summary.callback_count,
            first_event_time_utc=summary.first_event_time_utc,
            last_event_time_utc=summary.last_event_time_utc,
        )
        for planned, summary in zip(planned_holdout, summarized_holdout, strict=True)
    )


def _prepare_commitment(
    repository_root: Path,
    expected_repository_commit: str,
    batch_directory: Path,
    dataset_directory: Path,
    validation_report_path: Path,
    destination: Path,
    sealed_at: datetime,
    pins: DukascopyHoldoutCommitmentPinsV1,
) -> _PreparedCommitment:
    _verify_configured_path(batch_directory, pins.canonical_batch_directory, "canonical batch")
    _verify_configured_path(
        dataset_directory, pins.materialized_dataset_directory, "materialized dataset"
    )
    _verify_configured_path(
        validation_report_path, pins.validation_report_path, "validation report"
    )
    _verify_configured_path(destination, pins.commitment_path, "holdout commitment destination")
    resolved_repository = _resolve_existing_path(repository_root, "repository root", directory=True)
    resolved_batch = _resolve_existing_path(
        batch_directory, "canonical batch directory", directory=True
    )
    resolved_dataset = _resolve_existing_path(
        dataset_directory, "materialized dataset directory", directory=True
    )
    resolved_validation = _resolve_existing_path(
        validation_report_path, "validation report", directory=False
    )
    resolved_destination = _resolve_new_destination(destination)
    if resolved_destination.is_relative_to(resolved_batch) or resolved_destination.is_relative_to(
        resolved_dataset
    ):
        raise DukascopyHoldoutCommitmentError(
            "holdout commitment destination must not overlap source or derived data"
        )
    _verify_repository_state(resolved_repository, expected_repository_commit)
    _verify_running_code_repository(resolved_repository)

    plan_path = _resolve_existing_path(
        resolved_batch / "acquisition-plan.json", "source acquisition plan", directory=False
    )
    batch_manifest_path = _resolve_existing_path(
        resolved_batch / "batch-manifest.json", "source batch manifest", directory=False
    )
    dataset_manifest_path = _resolve_existing_path(
        resolved_dataset / "dataset-manifest.json", "materialized dataset manifest", directory=False
    )
    plan, plan_snapshot = _load_metadata(
        plan_path, DukascopyAcquisitionPlanV1, "source acquisition plan"
    )
    batch, batch_snapshot = _load_metadata(
        batch_manifest_path, DukascopyBatchManifestV1, "source batch manifest"
    )
    manifest, manifest_snapshot = _load_metadata(
        dataset_manifest_path,
        DukascopyMaterializedDatasetManifestV1,
        "materialized dataset manifest",
    )
    report, report_snapshot = _load_metadata(
        resolved_validation,
        DukascopyMaterializedDatasetValidationReportV1,
        "materialized validation report",
    )
    if plan_snapshot.sha256 != pins.source_plan_file_sha256:
        raise DukascopyHoldoutCommitmentError("source plan SHA-256 differs from the pin")
    if batch_snapshot.sha256 != pins.source_batch_manifest_sha256:
        raise DukascopyHoldoutCommitmentError("source batch manifest SHA-256 differs from the pin")
    _verify_materialized_evidence(
        manifest,
        manifest_snapshot.sha256,
        report,
        report_snapshot.sha256,
        pins,
    )
    partitions = _holdout_partitions(plan, batch, pins)
    holdout_callbacks = sum(item.source_callback_count for item in partitions)
    commitment = DukascopySealedHoldoutCommitmentV1(
        sealed_at=sealed_at,
        commitment_repository_commit=expected_repository_commit,
        materialization_repository_commit=pins.materialization_repository_commit,
        canonical_batch_run_id=pins.canonical_batch_run_id,
        canonical_batch_directory=str(resolved_batch),
        materialized_dataset_directory=str(resolved_dataset),
        validation_report_path=str(resolved_validation),
        source_plan_file_sha256=plan_snapshot.sha256,
        source_batch_manifest_sha256=batch_snapshot.sha256,
        materialized_dataset_manifest_sha256=manifest_snapshot.sha256,
        materialized_dataset_contract_sha256=manifest.dataset_contract_sha256,
        materialized_validation_report_sha256=report_snapshot.sha256,
        approved_from_utc=APPROVED_FROM_UTC,
        holdout_from_utc=HOLDOUT_FROM_UTC,
        holdout_to_exclusive_utc=APPROVED_TO_EXCLUSIVE_UTC,
        source_partition_count=EXPECTED_SOURCE_PARTITIONS,
        included_partition_count=EXPECTED_INCLUDED_PARTITIONS,
        sealed_holdout_partition_count=EXPECTED_HOLDOUT_PARTITIONS,
        holdout_partition_indices=tuple(
            range(EXPECTED_INCLUDED_PARTITIONS, EXPECTED_SOURCE_PARTITIONS)
        ),
        holdout_indices_sha256=_sha256_document(
            tuple(range(EXPECTED_INCLUDED_PARTITIONS, EXPECTED_SOURCE_PARTITIONS))
        ),
        source_batch_callback_count=pins.source_batch_callback_count,
        included_source_callback_count=pins.included_source_callback_count,
        holdout_source_callback_count=holdout_callbacks,
        derived_callback_count=pins.derived_callback_count,
        quarantined_row_count=pins.quarantined_row_count,
        partitions=partitions,
    )
    directories = (resolved_batch, resolved_dataset, resolved_validation.parent)
    return _PreparedCommitment(
        repository_root=resolved_repository,
        expected_repository_commit=expected_repository_commit,
        batch_directory=resolved_batch,
        dataset_directory=resolved_dataset,
        validation_report_path=resolved_validation,
        destination=resolved_destination,
        destination_parent_identity=_path_identity(resolved_destination.parent),
        directory_identities=tuple((path, _path_identity(path)) for path in directories),
        snapshots=(plan_snapshot, batch_snapshot, manifest_snapshot, report_snapshot),
        commitment=commitment,
    )


def _recheck_prepared(prepared: _PreparedCommitment) -> None:
    _verify_repository_state(prepared.repository_root, prepared.expected_repository_commit)
    _verify_running_code_repository(prepared.repository_root)
    for path, identity in prepared.directory_identities:
        resolved = _resolve_existing_path(path, "prepared metadata directory", directory=True)
        if resolved != path or _path_identity(resolved) != identity:
            raise DukascopyHoldoutCommitmentError(
                "metadata directory identity changed before sealing"
            )
    for snapshot in prepared.snapshots:
        _verify_metadata_snapshot(snapshot)
    destination = _resolve_new_destination(prepared.destination)
    if destination != prepared.destination or (
        _path_identity(destination.parent) != prepared.destination_parent_identity
    ):
        raise DukascopyHoldoutCommitmentError(
            "holdout commitment destination parent changed before sealing"
        )


def _windows_ctypes_attribute(name: str) -> Any:  # pragma: no cover - platform adapter
    import ctypes

    attribute = getattr(ctypes, name, None)
    if attribute is None:
        raise DukascopyHoldoutCommitmentError(
            f"required Windows ctypes attribute {name} is unavailable"
        )
    return attribute


def _windows_library(name: str) -> Any:  # pragma: no cover - platform adapter
    return _windows_ctypes_attribute("WinDLL")(name, use_last_error=True)


def _windows_last_error() -> int:  # pragma: no cover - platform adapter
    return int(_windows_ctypes_attribute("get_last_error")())


def _windows_error_message(error_number: int) -> str:  # pragma: no cover - platform adapter
    return str(_windows_ctypes_attribute("FormatError")(error_number))


def _windows_handle_identity(handle: int) -> tuple[int, int]:  # pragma: no cover
    """Return the same volume/file identity that Windows exposes through ``Path.stat``."""

    import ctypes

    class FileId128(ctypes.Structure):
        _fields_ = (("identifier", ctypes.c_ubyte * 16),)

    class FileIdInfo(ctypes.Structure):
        _fields_ = (
            ("volume_serial_number", ctypes.c_ulonglong),
            ("file_id", FileId128),
        )

    kernel32 = _windows_library("kernel32")
    get_information = kernel32.GetFileInformationByHandleEx
    get_information.argtypes = (
        ctypes.c_void_p,
        ctypes.c_int,
        ctypes.POINTER(FileIdInfo),
        ctypes.c_uint32,
    )
    get_information.restype = ctypes.c_int
    information = FileIdInfo()
    if not get_information(
        ctypes.c_void_p(handle),
        18,  # FileIdInfo
        ctypes.byref(information),
        ctypes.sizeof(information),
    ):
        error_number = _windows_last_error()
        raise DukascopyHoldoutCommitmentError(
            "cannot identify locked holdout commitment parent: "
            f"{_windows_error_message(error_number)}"
        )
    identifier = int.from_bytes(bytes(information.file_id.identifier), "little")
    return int(information.volume_serial_number), identifier


def _windows_open_osfhandle(handle: int, flags: int) -> int:  # pragma: no cover
    binary_flag = getattr(os, "O_BINARY", None)
    if not isinstance(binary_flag, int):
        raise DukascopyHoldoutCommitmentError("required Windows binary-open flag is unavailable")

    import msvcrt

    opener = getattr(msvcrt, "open_osfhandle", None)
    if opener is None:
        raise DukascopyHoldoutCommitmentError("required Windows CRT handle adapter is unavailable")
    return int(opener(handle, flags | binary_flag))


def _close_destination_parent_lock(lock: _DestinationParentLock) -> None:
    if lock.windows_handle is not None:  # pragma: no cover - platform adapter
        import ctypes

        kernel32 = _windows_library("kernel32")
        kernel32.CloseHandle(ctypes.c_void_p(lock.windows_handle))
    elif lock.posix_fd is not None:  # pragma: no cover - platform adapter
        with suppress(OSError):
            os.close(lock.posix_fd)


def _acquire_verified_parent_lock(
    parent: Path,
    expected_identity: tuple[int, int],
) -> _DestinationParentLock:
    if parent.is_symlink() or parent.is_junction():
        raise DukascopyHoldoutCommitmentError(
            "holdout commitment destination parent is a symbolic link or junction"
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
            raise DukascopyHoldoutCommitmentError(
                "cannot lock holdout commitment destination parent: "
                f"{_windows_error_message(error_number)}"
            )
        lock = _DestinationParentLock(windows_handle=int(handle))
    elif os.name == "posix":  # pragma: no cover - platform adapter
        flags = os.O_RDONLY | getattr(os, "O_DIRECTORY", 0) | getattr(os, "O_NOFOLLOW", 0)
        try:
            descriptor = os.open(parent, flags)
        except OSError as exc:
            raise DukascopyHoldoutCommitmentError(
                f"cannot lock holdout commitment destination parent: {exc}"
            ) from exc
        lock = _DestinationParentLock(posix_fd=descriptor)
    else:  # pragma: no cover - unsupported platform
        raise DukascopyHoldoutCommitmentError(
            "destination-parent locking is unsupported on this operating system"
        )
    try:
        if lock.posix_fd is not None:
            status = os.fstat(lock.posix_fd)
            locked_identity = (status.st_dev, status.st_ino)
        elif lock.windows_handle is not None:
            locked_identity = _windows_handle_identity(lock.windows_handle)
        else:
            raise DukascopyHoldoutCommitmentError("locked destination parent handle is unavailable")
        if locked_identity != expected_identity:
            raise DukascopyHoldoutCommitmentError(
                "holdout commitment destination parent changed before locking"
            )
    except BaseException:
        _close_destination_parent_lock(lock)
        raise
    return lock


def _acquire_destination_parent_lock(
    prepared: _PreparedCommitment,
) -> _DestinationParentLock:
    return _acquire_verified_parent_lock(
        prepared.destination.parent,
        prepared.destination_parent_identity,
    )


def _open_windows_relative_file(  # pragma: no cover - Windows adapter
    directory_handle: int,
    filename: str,
    *,
    desired_access: int,
    share_access: int,
    create_disposition: int,
    os_flags: int,
) -> int:
    """Open relative to a verified parent handle, never a redirected pathname."""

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
        raise DukascopyHoldoutCommitmentError("unsupported Windows native commitment-create ABI")
    if PurePosixPath(filename).name != filename or "\\" in filename:
        raise DukascopyHoldoutCommitmentError("unsafe holdout commitment filename")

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
        desired_access,
        ctypes.byref(object_attributes),
        ctypes.byref(io_status),
        None,
        0x00000080,
        share_access,
        create_disposition,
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
        return _windows_open_osfhandle(native_handle, os_flags)
    except BaseException:
        kernel32 = _windows_library("kernel32")
        kernel32.CloseHandle(ctypes.c_void_p(native_handle))
        raise


def _open_windows_relative_new_file(  # pragma: no cover - Windows adapter
    directory_handle: int,
    filename: str,
) -> int:
    """Create once relative to the verified parent handle."""

    return _open_windows_relative_file(
        directory_handle,
        filename,
        desired_access=0x00000001 | 0x00000002 | 0x00000080 | 0x00100000,
        share_access=0,
        create_disposition=2,
        os_flags=os.O_RDWR,
    )


def _open_windows_relative_existing_file(  # pragma: no cover - Windows adapter
    directory_handle: int,
    filename: str,
) -> int:
    """Open an existing metadata file relative to the verified parent handle."""

    return _open_windows_relative_file(
        directory_handle,
        filename,
        desired_access=0x00000001 | 0x00000080 | 0x00100000,
        share_access=0x00000001,
        create_disposition=1,
        os_flags=os.O_RDONLY,
    )


def _write_commitment_under_lock(
    prepared: _PreparedCommitment,
    lock: _DestinationParentLock,
) -> str:
    payload = _canonical_line(prepared.commitment)
    payload_sha256 = hashlib.sha256(payload).hexdigest()
    if lock.posix_fd is not None:  # pragma: no cover - platform adapter
        flags = os.O_RDWR | os.O_CREAT | os.O_EXCL | getattr(os, "O_NOFOLLOW", 0)
        descriptor = os.open(
            prepared.destination.name,
            flags,
            0o600,
            dir_fd=lock.posix_fd,
        )
    elif lock.windows_handle is not None:  # pragma: no cover - Windows adapter
        descriptor = _open_windows_relative_new_file(
            lock.windows_handle,
            prepared.destination.name,
        )
    else:  # pragma: no cover - impossible after supported lock
        raise DukascopyHoldoutCommitmentError("locked destination parent is unavailable")

    try:
        with os.fdopen(descriptor, "w+b") as stream:
            written = stream.write(payload)
            if written != len(payload):
                raise DukascopyHoldoutCommitmentError(
                    "sealed holdout commitment write was incomplete"
                )
            stream.flush()
            os.fsync(stream.fileno())
            written_state = _path_state_from_stat(os.fstat(stream.fileno()))
            stream.seek(0)
            persisted_payload = stream.read()
            if (
                persisted_payload != payload
                or hashlib.sha256(persisted_payload).hexdigest() != payload_sha256
                or written_state[2] != len(payload)
            ):
                raise DukascopyHoldoutCommitmentError(
                    "sealed holdout commitment bytes changed during anchored publication"
                )
            _after_commitment_write_for_test(prepared, lock)
            _verify_commitment_publication_location(prepared, lock, written_state)
    except OSError as exc:
        raise DukascopyHoldoutCommitmentError(
            "cannot persist sealed holdout commitment bytes"
        ) from exc
    return payload_sha256


def _after_commitment_write_for_test(
    prepared: _PreparedCommitment,
    lock: _DestinationParentLock,
) -> None:
    """Private deterministic namespace-race seam; production intentionally does nothing."""

    _ = prepared, lock


def _verify_commitment_publication_location(
    prepared: _PreparedCommitment,
    lock: _DestinationParentLock,
    written_state: tuple[int, int, int, int],
) -> None:
    try:
        parent = prepared.destination.parent.resolve(strict=True)
    except (OSError, RuntimeError) as exc:
        raise DukascopyHoldoutCommitmentError(
            "commitment destination parent changed during sealing; the anchored partial create "
            "must remain for reviewed recovery"
        ) from exc
    if parent != prepared.destination.parent or (
        _path_identity(parent) != prepared.destination_parent_identity
    ):
        raise DukascopyHoldoutCommitmentError(
            "commitment destination parent changed during sealing; the anchored partial create "
            "must remain for reviewed recovery"
        )
    try:
        if lock.posix_fd is not None:  # pragma: no cover - platform adapter
            published = os.stat(
                prepared.destination.name,
                dir_fd=lock.posix_fd,
                follow_symlinks=False,
            )
        else:
            published = prepared.destination.stat(follow_symlinks=False)
    except OSError as exc:
        raise DukascopyHoldoutCommitmentError(
            "cannot verify sealed holdout commitment identity after create"
        ) from exc
    published_state = _path_state_from_stat(published)
    if published_state[:3] != written_state[:3]:
        raise DukascopyHoldoutCommitmentError(
            "sealed holdout commitment identity changed during publication"
        )


def _seal_dukascopy_holdout_commitment_with_pins(
    repository_root: Path,
    expected_repository_commit: str,
    batch_directory: Path,
    dataset_directory: Path,
    validation_report_path: Path,
    destination: Path,
    sealed_at: datetime,
    *,
    pins: DukascopyHoldoutCommitmentPinsV1,
) -> DukascopyHoldoutSealResult:
    """Test seam for synthetic paths; production callers use the frozen public wrapper."""

    prepared = _prepare_commitment(
        repository_root,
        expected_repository_commit,
        batch_directory,
        dataset_directory,
        validation_report_path,
        destination,
        sealed_at,
        pins,
    )
    parent_lock = _acquire_destination_parent_lock(prepared)
    try:
        _recheck_prepared(prepared)
        commitment_file_sha256 = _write_commitment_under_lock(prepared, parent_lock)
    except OSError as exc:
        raise DukascopyHoldoutCommitmentError(
            "cannot create sealed holdout commitment; any partial create must remain in place for "
            f"reviewed recovery: {exc}"
        ) from exc
    finally:
        _close_destination_parent_lock(parent_lock)
    return DukascopyHoldoutSealResult(
        commitment=prepared.commitment,
        commitment_file_sha256=commitment_file_sha256,
    )


def seal_dukascopy_holdout_commitment(
    repository_root: Path,
    expected_repository_commit: str,
    sealed_at: datetime,
) -> DukascopyHoldoutSealResult:
    """Create the exact proposed production SEALED commitment once.

    The proposed destination still requires a separate reviewed approval before this function or
    its CLI may be used on the authorized host.
    """

    pins = DukascopyHoldoutCommitmentPinsV1()
    return _seal_dukascopy_holdout_commitment_with_pins(
        repository_root,
        expected_repository_commit,
        Path(pins.canonical_batch_directory),
        Path(pins.materialized_dataset_directory),
        Path(pins.validation_report_path),
        Path(pins.commitment_path),
        sealed_at,
        pins=pins,
    )


def _verify_read_commitment_pins(
    commitment: DukascopySealedHoldoutCommitmentV1,
    expected_commitment_repository_commit: str,
    pins: DukascopyHoldoutCommitmentPinsV1,
) -> None:
    if not COMMIT_PATTERN.fullmatch(expected_commitment_repository_commit):
        raise DukascopyHoldoutCommitmentError(
            "expected commitment repository commit must be 40 lowercase hex"
        )
    if (
        commitment.commitment_repository_commit != expected_commitment_repository_commit
        or commitment.materialization_repository_commit != pins.materialization_repository_commit
        or commitment.canonical_batch_run_id != pins.canonical_batch_run_id
        or not _same_configured_path(
            Path(commitment.canonical_batch_directory), pins.canonical_batch_directory
        )
        or not _same_configured_path(
            Path(commitment.materialized_dataset_directory),
            pins.materialized_dataset_directory,
        )
        or not _same_configured_path(
            Path(commitment.validation_report_path), pins.validation_report_path
        )
        or commitment.source_plan_file_sha256 != pins.source_plan_file_sha256
        or commitment.source_batch_manifest_sha256 != pins.source_batch_manifest_sha256
        or commitment.materialized_validation_report_sha256 != pins.validation_report_sha256
        or commitment.source_batch_callback_count != pins.source_batch_callback_count
        or commitment.included_source_callback_count != pins.included_source_callback_count
        or commitment.derived_callback_count != pins.derived_callback_count
        or commitment.quarantined_row_count != pins.quarantined_row_count
    ):
        raise DukascopyHoldoutCommitmentError(
            "sealed holdout commitment identity differs from the frozen pins"
        )


def _read_anchored_commitment_bytes(path: Path) -> bytes:
    """Read only the file whose identity was verified under its held parent handle."""

    expected_parent_identity = _path_identity(path.parent)
    expected_file_identity = _path_identity(path)
    parent_lock = _acquire_verified_parent_lock(path.parent, expected_parent_identity)
    try:
        if parent_lock.posix_fd is not None:  # pragma: no cover - platform adapter
            flags = os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_CLOEXEC", 0)
            descriptor = os.open(path.name, flags, dir_fd=parent_lock.posix_fd)
        elif parent_lock.windows_handle is not None:  # pragma: no cover - platform adapter
            descriptor = _open_windows_relative_existing_file(
                parent_lock.windows_handle,
                path.name,
            )
        else:  # pragma: no cover - impossible after supported lock
            raise DukascopyHoldoutCommitmentError("locked holdout commitment parent is unavailable")
        try:
            stream = os.fdopen(descriptor, "rb")
        except BaseException:
            with suppress(OSError):
                os.close(descriptor)
            raise
        with stream:
            status = os.fstat(stream.fileno())
            if (status.st_dev, status.st_ino) != expected_file_identity:
                raise DukascopyHoldoutCommitmentError(
                    "holdout commitment identity changed before its metadata could be read"
                )
            payload = stream.read()
            current = _resolve_existing_path(
                path,
                "holdout commitment after read",
                directory=False,
            )
            if (
                current != path
                or _path_identity(current.parent) != expected_parent_identity
                or _path_identity(current) != expected_file_identity
            ):
                raise DukascopyHoldoutCommitmentError(
                    "holdout commitment location changed while its metadata was read"
                )
            return payload
    finally:
        _close_destination_parent_lock(parent_lock)


def _read_dukascopy_holdout_commitment_with_pins(
    path: Path,
    expected_file_sha256: str,
    expected_commitment_repository_commit: str,
    *,
    pins: DukascopyHoldoutCommitmentPinsV1,
) -> DukascopySealedHoldoutCommitmentV1:
    """Synthetic-path test seam for the production reader's frozen identity checks."""

    if re.fullmatch(SHA256_PATTERN, expected_file_sha256) is None:
        raise DukascopyHoldoutCommitmentError(
            "expected commitment file SHA-256 must be 64 lowercase hex"
        )
    _verify_configured_path(path, pins.commitment_path, "holdout commitment")

    resolved = _resolve_existing_path(path, "holdout commitment", directory=False)
    try:
        payload = _read_anchored_commitment_bytes(resolved)
    except OSError as exc:
        raise DukascopyHoldoutCommitmentError(f"cannot read holdout commitment: {exc}") from exc
    lines = payload.splitlines()
    if len(lines) != 1 or not lines[0]:
        raise DukascopyHoldoutCommitmentError(
            "holdout commitment must remain one SEALED record; OPEN requires future approval"
        )
    if hashlib.sha256(payload).hexdigest() != expected_file_sha256:
        raise DukascopyHoldoutCommitmentError(
            "holdout commitment file SHA-256 differs from the externally reviewed digest"
        )
    try:
        commitment = DukascopySealedHoldoutCommitmentV1.model_validate_json(lines[0])
    except ValidationError as exc:
        raise DukascopyHoldoutCommitmentError("invalid sealed holdout commitment") from exc
    if lines[0] + b"\n" != _canonical_line(commitment):
        raise DukascopyHoldoutCommitmentError("sealed holdout commitment bytes are not canonical")
    _verify_read_commitment_pins(
        commitment,
        expected_commitment_repository_commit,
        pins,
    )
    return commitment


def read_dukascopy_holdout_commitment(
    path: Path,
    expected_file_sha256: str,
    expected_commitment_repository_commit: str,
) -> DukascopySealedHoldoutCommitmentV1:
    """Verify the proposed production SEALED artifact and its reviewed external digest."""

    running_repository_root = _running_code_repository_root()
    _verify_repository_state(
        running_repository_root,
        expected_commitment_repository_commit,
    )
    return _read_dukascopy_holdout_commitment_with_pins(
        path,
        expected_file_sha256,
        expected_commitment_repository_commit,
        pins=DukascopyHoldoutCommitmentPinsV1(),
    )
