"""Final metadata-only readiness attestation for canonical Dukascopy research."""

from __future__ import annotations

import hashlib
import json
import os
import re
import subprocess
import sys
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path, PureWindowsPath
from typing import Literal
from uuid import UUID

from pydantic import Field, ValidationError, computed_field, model_validator

import kairos.contracts.base as contracts_base_module
import kairos.contracts.types as contract_types_module
import kairos.data.dukascopy_derived as derived_module
import kairos.research.contracts as research_contracts_module
from kairos.contracts import StrictContract
from kairos.contracts.types import NonEmptyString, UtcDatetime
from kairos.data.dukascopy_derived import (
    APPROVED_FROM_UTC,
    APPROVED_TO_EXCLUSIVE_UTC,
    EXPECTED_HOLDOUT_PARTITIONS,
    HOLDOUT_FROM_UTC,
)
from kairos.data.dukascopy_holdout import (
    DukascopyHoldoutCommitmentError,
    DukascopyHoldoutCommitmentPinsV1,
    DukascopySealedHoldoutCommitmentV1,
    _canonical_line,
    _resolve_existing_path,
    _resolve_new_destination,
    _verify_materialized_evidence,
    _verify_read_commitment_pins,
)
from kairos.data.dukascopy_materialized import (
    APPROVED_DERIVED_DATASET_DIRECTORY,
    APPROVED_VALIDATION_REPORT_PATH,
    CANONICAL_BATCH_RUN_ID,
    DukascopyMaterializedDatasetManifestV1,
    DukascopyMaterializedDatasetValidationReportV1,
)
from kairos.research.contracts import HoldoutStatus
from kairos.research.regime_coverage import (
    APPROVED_REGIME_COVERAGE_REPORT_PATH,
    FROZEN_REGIME_COVERAGE_POLICY_FILE_SHA256,
    FROZEN_REGIME_COVERAGE_POLICY_SHA256,
    REGIME_COVERAGE_POLICY_RELATIVE_PATH,
    DukascopyRegimeCoverageReportV1,
    RegimeCoverageInputError,
    RegimeCoveragePolicyV1,
    _acquire_dataset_root_lock,
    _acquire_report_parent_lock,
    _close_dataset_root_lock,
    _close_report_parent_lock,
    _FileState,
    _open_anchored_dataset_payload,
    _write_report_under_lock,
)

SHA256_PATTERN = r"^[0-9a-f]{64}$"
COMMIT_PATTERN = re.compile(r"^[0-9a-f]{40}$")
EVIDENCE_REPOSITORY_COMMIT = "a6bb2cb45b2ce3f631652d599b46ad04a86341c7"
MATERIALIZATION_REPOSITORY_COMMIT = "fa4f7b3e79ea9833bd2429cfa08acb9f3f364ed5"
DATASET_MANIFEST_FILE_SHA256 = "49d97aa67842d7c65fc16d2c0bbfc4e05245d656055ec9ec525021e7a7ddd90b"
VALIDATION_REPORT_FILE_SHA256 = "ebf217d4a6d5154022a5e5b7616c6f2de9887121a4dc85dd402d728ce7cc13aa"
REGIME_REPORT_FILE_SHA256 = "c61e9efa3842cbc72b22f5f31864733353a61e75adfcb75971f69c4b5d975a16"
REGIME_REPORT_CONTRACT_SHA256 = "7e6267d5ca73d27c168b1496089b2f1633f12c14a294da181a4fb33159e3302f"
HOLDOUT_COMMITMENT_FILE_SHA256 = "16229b6e423ce0bef374d0ff41a1b25e44db1d7bceb969bf7ee26990d7e247e0"
HOLDOUT_COMMITMENT_CONTRACT_SHA256 = (
    "361c74f01e5577f0851b94b4d1882c05446960c068d87c8b7ede12595ad81b85"
)
HOLDOUT_SEALED_AT = datetime(2026, 8, 11, 12, 59, 52, 421_000, tzinfo=UTC)
EXPECTED_REGIME_DAILY_OBSERVATION_COUNT = 3_128
EXPECTED_REGIME_WARNINGS = (
    "KNOWN_QUARANTINE_DAYS_EXCLUDED_FROM_CLASSIFICATION_AND_CAUSAL_HISTORY:2024-10-09,2024-10-10",
    "MISSING_WEEKDAY_BUCKETS:2",
)
DATASET_MANIFEST_PATH = rf"{APPROVED_DERIVED_DATASET_DIRECTORY}\dataset-manifest.json"
PROPOSED_RESEARCH_READINESS_ATTESTATION_PATH = (
    r"D:\KAIROS_PRIVATE\validation\canonical-derived-"
    r"a050ef31-1133-4afe-b833-aecfc0cb6a1a\research-readiness-attestation.json"
)
READINESS_BLOCKER = "RESEARCH_READINESS_ATTESTATION_REQUIRED"
MAX_METADATA_FILE_BYTES = 64 * 1024 * 1024


class DukascopyResearchReadinessError(ValueError):
    """Raised when final research readiness cannot be proven without payload access."""


class DukascopyResearchReadinessPinsV1(StrictContract):
    """Externally reviewed identities and frozen production paths."""

    evidence_repository_commit: str = Field(
        default=EVIDENCE_REPOSITORY_COMMIT, pattern=r"^[0-9a-f]{40}$"
    )
    materialization_repository_commit: str = Field(
        default=MATERIALIZATION_REPOSITORY_COMMIT, pattern=r"^[0-9a-f]{40}$"
    )
    canonical_batch_run_id: UUID = CANONICAL_BATCH_RUN_ID
    dataset_manifest_path: NonEmptyString = DATASET_MANIFEST_PATH
    dataset_manifest_file_sha256: str = Field(
        default=DATASET_MANIFEST_FILE_SHA256, pattern=SHA256_PATTERN
    )
    validation_report_path: NonEmptyString = APPROVED_VALIDATION_REPORT_PATH
    validation_report_file_sha256: str = Field(
        default=VALIDATION_REPORT_FILE_SHA256, pattern=SHA256_PATTERN
    )
    regime_report_path: NonEmptyString = APPROVED_REGIME_COVERAGE_REPORT_PATH
    regime_report_file_sha256: str = Field(
        default=REGIME_REPORT_FILE_SHA256, pattern=SHA256_PATTERN
    )
    regime_report_contract_sha256: str = Field(
        default=REGIME_REPORT_CONTRACT_SHA256, pattern=SHA256_PATTERN
    )
    regime_policy_file_sha256: str = Field(
        default=FROZEN_REGIME_COVERAGE_POLICY_FILE_SHA256, pattern=SHA256_PATTERN
    )
    regime_policy_contract_sha256: str = Field(
        default=FROZEN_REGIME_COVERAGE_POLICY_SHA256, pattern=SHA256_PATTERN
    )
    regime_daily_observation_count: int = Field(
        default=EXPECTED_REGIME_DAILY_OBSERVATION_COUNT, gt=0
    )
    regime_warnings: tuple[str, ...] = EXPECTED_REGIME_WARNINGS
    holdout_commitment_path: NonEmptyString = DukascopyHoldoutCommitmentPinsV1().commitment_path
    holdout_commitment_file_sha256: str = Field(
        default=HOLDOUT_COMMITMENT_FILE_SHA256, pattern=SHA256_PATTERN
    )
    holdout_commitment_contract_sha256: str = Field(
        default=HOLDOUT_COMMITMENT_CONTRACT_SHA256, pattern=SHA256_PATTERN
    )
    holdout_sealed_at: UtcDatetime = HOLDOUT_SEALED_AT
    attestation_path: NonEmptyString = PROPOSED_RESEARCH_READINESS_ATTESTATION_PATH
    holdout_pins: DukascopyHoldoutCommitmentPinsV1 = Field(
        default_factory=DukascopyHoldoutCommitmentPinsV1
    )

    @model_validator(mode="after")
    def validate_pins(self) -> DukascopyResearchReadinessPinsV1:
        if self.evidence_repository_commit != EVIDENCE_REPOSITORY_COMMIT:
            raise ValueError("regime and commitment evidence repository commit changed")
        if self.materialization_repository_commit != MATERIALIZATION_REPOSITORY_COMMIT:
            raise ValueError("materialization repository commit changed")
        if self.canonical_batch_run_id != CANONICAL_BATCH_RUN_ID:
            raise ValueError("canonical batch run changed")
        if self.regime_policy_file_sha256 != FROZEN_REGIME_COVERAGE_POLICY_FILE_SHA256 or (
            self.regime_policy_contract_sha256 != FROZEN_REGIME_COVERAGE_POLICY_SHA256
        ):
            raise ValueError("frozen regime policy identity changed")
        if self.regime_warnings != EXPECTED_REGIME_WARNINGS:
            raise ValueError("reviewed regime warnings changed or were reordered")
        if self.holdout_sealed_at != HOLDOUT_SEALED_AT:
            raise ValueError("approved holdout seal timestamp changed")
        if self.holdout_pins.materialization_repository_commit != (
            self.materialization_repository_commit
        ):
            raise ValueError("holdout and readiness materialization commits diverged")
        if self.holdout_pins.canonical_batch_run_id != self.canonical_batch_run_id:
            raise ValueError("holdout and readiness canonical runs diverged")
        if _normalized(self.holdout_commitment_path) != _normalized(
            self.holdout_pins.commitment_path
        ):
            raise ValueError("holdout commitment path differs from its frozen pins")
        if _normalized(self.validation_report_path) != _normalized(
            self.holdout_pins.validation_report_path
        ):
            raise ValueError("validation report path differs from its frozen pins")
        if self.validation_report_file_sha256 != self.holdout_pins.validation_report_sha256:
            raise ValueError("validation report hashes diverged across readiness pins")
        dataset_directory = str(self.holdout_pins.materialized_dataset_directory)
        if re.match(r"^[A-Za-z]:[\\/]", dataset_directory):
            expected_manifest = str(PureWindowsPath(dataset_directory) / "dataset-manifest.json")
        else:
            expected_manifest = str(Path(dataset_directory) / "dataset-manifest.json")
        if _normalized(self.dataset_manifest_path) != _normalized(expected_manifest):
            raise ValueError("dataset manifest path differs from its frozen dataset directory")
        configured_paths = (
            self.dataset_manifest_path,
            self.validation_report_path,
            self.regime_report_path,
            self.holdout_commitment_path,
            self.attestation_path,
        )
        expected_names = (
            "dataset-manifest.json",
            "validation-report.json",
            "regime-coverage-report.json",
            "holdout-commitment.jsonl",
            "research-readiness-attestation.json",
        )
        for path, expected in zip(configured_paths, expected_names, strict=True):
            actual = _configured_name(path)
            if actual != expected:
                raise ValueError(f"configured readiness filename must be {expected}")
        if len(set(map(_normalized, configured_paths))) != len(configured_paths):
            raise ValueError("readiness evidence and output paths must be distinct")
        return self


class DukascopyResearchReadinessAttestationV1(StrictContract):
    """Narrow authorization for canonical PRE-HOLDOUT performance research only."""

    schema_version: Literal["dukascopy_research_readiness_attestation.v1"] = (
        "dukascopy_research_readiness_attestation.v1"
    )
    readiness_scope: Literal["CANONICAL_PRE_HOLDOUT_PERFORMANCE_RESEARCH_ONLY"] = (
        "CANONICAL_PRE_HOLDOUT_PERFORMANCE_RESEARCH_ONLY"
    )
    attested_at: UtcDatetime
    attestation_repository_commit: str = Field(pattern=r"^[0-9a-f]{40}$")
    repository_clean: Literal[True] = True
    running_code_repository_verified: Literal[True] = True
    metadata_evidence_only: Literal[True] = True
    regime_repository_commit: Literal["a6bb2cb45b2ce3f631652d599b46ad04a86341c7"] = (
        "a6bb2cb45b2ce3f631652d599b46ad04a86341c7"
    )
    commitment_repository_commit: Literal["a6bb2cb45b2ce3f631652d599b46ad04a86341c7"] = (
        "a6bb2cb45b2ce3f631652d599b46ad04a86341c7"
    )
    materialization_repository_commit: Literal["fa4f7b3e79ea9833bd2429cfa08acb9f3f364ed5"] = (
        "fa4f7b3e79ea9833bd2429cfa08acb9f3f364ed5"
    )
    canonical_batch_run_id: UUID
    dataset_manifest_path: NonEmptyString
    dataset_manifest_file_sha256: str = Field(pattern=SHA256_PATTERN)
    dataset_contract_sha256: str = Field(pattern=SHA256_PATTERN)
    canonical_decision_file_sha256: str = Field(pattern=SHA256_PATTERN)
    canonical_decision_contract_sha256: str = Field(pattern=SHA256_PATTERN)
    comparison_report_sha256: str = Field(pattern=SHA256_PATTERN)
    lineage_plan_sha256: str = Field(pattern=SHA256_PATTERN)
    lineage_contract_sha256: str = Field(pattern=SHA256_PATTERN)
    source_plan_file_sha256: str = Field(pattern=SHA256_PATTERN)
    source_batch_manifest_sha256: str = Field(pattern=SHA256_PATTERN)
    validation_report_path: NonEmptyString
    validation_report_file_sha256: str = Field(pattern=SHA256_PATTERN)
    validation_passed: Literal[True] = True
    validation_findings: tuple[str, ...] = ()
    validated_partition_count: Literal[522] = 522
    validated_callback_count: Literal[280870803] = 280_870_803
    validation_raw_evidence_read: Literal[False] = False
    validation_holdout_payload_read: Literal[False] = False
    source_payload_read: Literal[False] = False
    regime_report_path: NonEmptyString
    regime_report_file_sha256: str = Field(pattern=SHA256_PATTERN)
    regime_report_contract_sha256: str = Field(pattern=SHA256_PATTERN)
    regime_policy_file_sha256: Literal[
        "fbc6c7ab9850b519427d9d25649e9c9956c2908f4bab164f8fc6d1c2adc3e22c"
    ] = "fbc6c7ab9850b519427d9d25649e9c9956c2908f4bab164f8fc6d1c2adc3e22c"
    regime_policy_contract_sha256: Literal[
        "f1365d8d926597c17aa92377667e2d0fa6ec8023d91899597d5ebb03af70808a"
    ] = "f1365d8d926597c17aa92377667e2d0fa6ec8023d91899597d5ebb03af70808a"
    regime_reviewed_from_utc: UtcDatetime
    regime_reviewed_to_exclusive_utc: UtcDatetime
    regime_daily_observation_count: Literal[3128] = 3_128
    regime_coverage_passed: Literal[True] = True
    regime_underrepresented_regimes: tuple[str, ...] = ()
    regime_findings: tuple[str, ...] = ()
    regime_warnings: tuple[str, ...] = EXPECTED_REGIME_WARNINGS
    holdout_commitment_path: NonEmptyString
    holdout_commitment_file_sha256: str = Field(pattern=SHA256_PATTERN)
    holdout_commitment_contract_sha256: str = Field(pattern=SHA256_PATTERN)
    holdout_commitment_verified: Literal[True] = True
    holdout_commitment_unchanged_after_verification: Literal[True] = True
    holdout_sealed_at: UtcDatetime
    holdout_status: Literal[HoldoutStatus.SEALED] = HoldoutStatus.SEALED
    holdout_from_utc: UtcDatetime
    holdout_to_exclusive_utc: UtcDatetime
    sealed_holdout_partition_count: Literal[52] = 52
    holdout_partition_indices: tuple[int, ...] = Field(min_length=52, max_length=52)
    holdout_payload_read: Literal[False] = False
    holdout_action: Literal["DO_NOT_READ_OR_MATERIALIZE"] = "DO_NOT_READ_OR_MATERIALIZE"
    closed_prior_blockers: tuple[str, ...] = (
        "REGIME_COVERAGE_REVIEW_REQUIRED",
        "SEALED_HOLDOUT_COMMITMENT_REQUIRED",
    )
    performance_research_ready: Literal[True] = True
    performance_research_blockers: tuple[str, ...] = ()
    authorization_statement: Literal[
        "THE_CANONICAL_PRE_HOLDOUT_DEVELOPMENT_DATASET_IS_AUTHORIZED_FOR_THE_NEXT_"
        "PERFORMANCE_RESEARCH_WORK_PACKAGE"
    ] = (
        "THE_CANONICAL_PRE_HOLDOUT_DEVELOPMENT_DATASET_IS_AUTHORIZED_FOR_THE_NEXT_"
        "PERFORMANCE_RESEARCH_WORK_PACKAGE"
    )
    final_holdout_open_authorized: Literal[False] = False
    predictive_value_established: Literal[False] = False
    profitable_strategy_established: Literal[False] = False
    model_promotion_authorized: Literal[False] = False
    live_trading_authorized: Literal[False] = False
    broker_connectivity_authorized: Literal[False] = False
    execution_authorized: Literal[False] = False
    capital_deployment_authorized: Literal[False] = False

    @model_validator(mode="after")
    def validate_attestation(self) -> DukascopyResearchReadinessAttestationV1:
        if self.canonical_batch_run_id != CANONICAL_BATCH_RUN_ID:
            raise ValueError("attestation canonical batch differs from the approved run")
        if self.attested_at < self.holdout_sealed_at:
            raise ValueError("readiness attestation predates the sealed commitment")
        if (self.regime_reviewed_from_utc, self.regime_reviewed_to_exclusive_utc) != (
            APPROVED_FROM_UTC,
            HOLDOUT_FROM_UTC,
        ):
            raise ValueError("readiness regime scope differs from the canonical pre-holdout range")
        if (self.holdout_from_utc, self.holdout_to_exclusive_utc) != (
            HOLDOUT_FROM_UTC,
            APPROVED_TO_EXCLUSIVE_UTC,
        ):
            raise ValueError("readiness holdout boundaries differ from the sealed range")
        if self.holdout_partition_indices != tuple(range(522, 574)):
            raise ValueError("readiness holdout indices must remain exactly 522 through 573")
        if self.regime_warnings != EXPECTED_REGIME_WARNINGS:
            raise ValueError("readiness attestation changed or hid regime warnings")
        if self.validation_findings or self.regime_underrepresented_regimes or self.regime_findings:
            raise ValueError("readiness attestation contains an unresolved evidence finding")
        if self.closed_prior_blockers != (
            "REGIME_COVERAGE_REVIEW_REQUIRED",
            "SEALED_HOLDOUT_COMMITMENT_REQUIRED",
        ):
            raise ValueError("readiness attestation did not close the exact prior blockers")
        if self.performance_research_blockers:
            raise ValueError("a ready attestation cannot retain performance blockers")
        return self

    @computed_field  # type: ignore[prop-decorator]
    @property
    def attestation_contract_sha256(self) -> str:
        return _contract_sha256(self)


class DukascopyResearchReadinessPreflightV1(StrictContract):
    """Read-only reconciliation proof; it is not the final readiness transition."""

    schema_version: Literal["dukascopy_research_readiness_preflight.v1"] = (
        "dukascopy_research_readiness_preflight.v1"
    )
    preflight_passed: Literal[True] = True
    evidence_reconciled: Literal[True] = True
    repository_commit: str = Field(pattern=r"^[0-9a-f]{40}$")
    repository_clean: Literal[True] = True
    metadata_evidence_only: Literal[True] = True
    evidence_repository_commit: Literal["a6bb2cb45b2ce3f631652d599b46ad04a86341c7"] = (
        "a6bb2cb45b2ce3f631652d599b46ad04a86341c7"
    )
    materialization_repository_commit: Literal["fa4f7b3e79ea9833bd2429cfa08acb9f3f364ed5"] = (
        "fa4f7b3e79ea9833bd2429cfa08acb9f3f364ed5"
    )
    dataset_manifest_file_sha256: str = Field(pattern=SHA256_PATTERN)
    validation_report_file_sha256: str = Field(pattern=SHA256_PATTERN)
    regime_report_file_sha256: str = Field(pattern=SHA256_PATTERN)
    regime_report_contract_sha256: str = Field(pattern=SHA256_PATTERN)
    regime_warnings: tuple[str, ...] = EXPECTED_REGIME_WARNINGS
    holdout_commitment_file_sha256: str = Field(pattern=SHA256_PATTERN)
    holdout_commitment_contract_sha256: str = Field(pattern=SHA256_PATTERN)
    holdout_status: Literal[HoldoutStatus.SEALED] = HoldoutStatus.SEALED
    sealed_holdout_partition_count: Literal[52] = 52
    source_payload_read: Literal[False] = False
    holdout_payload_read: Literal[False] = False
    attestation_destination: NonEmptyString
    destination_absent: Literal[True] = True
    filesystem_changes_performed: Literal[False] = False
    technical_reconciliation_complete: Literal[True] = True
    separate_human_authorization_required: Literal[True] = True
    production_attestation_authorized: Literal[False] = False
    production_attestation_executed: Literal[False] = False
    performance_research_ready: Literal[False] = False
    performance_research_blockers: tuple[str, ...] = (READINESS_BLOCKER,)


@dataclass(frozen=True)
class DukascopyResearchReadinessResult:
    """The contract and digest produced from the same anchored output handle."""

    attestation: DukascopyResearchReadinessAttestationV1
    attestation_file_sha256: str


@dataclass(frozen=True)
class _MetadataSnapshot:
    path: Path
    label: str
    sha256: str
    state: _FileState


@dataclass(frozen=True)
class _ReconciledEvidence:
    repository_root: Path
    repository_commit: str
    destination: Path
    destination_parent_identity: tuple[int, int]
    manifest: DukascopyMaterializedDatasetManifestV1
    validation: DukascopyMaterializedDatasetValidationReportV1
    regime: DukascopyRegimeCoverageReportV1
    commitment: DukascopySealedHoldoutCommitmentV1
    snapshots: tuple[_MetadataSnapshot, ...]
    pins: DukascopyResearchReadinessPinsV1


def _normalized(path: str | Path) -> str:
    return os.path.normcase(os.path.normpath(str(path)))


def _configured_name(path: str | Path) -> str:
    rendered = str(path)
    if re.match(r"^[A-Za-z]:[\\/]", rendered):
        return PureWindowsPath(rendered).name
    return Path(rendered).name


def _contract_sha256(contract: StrictContract) -> str:
    document = contract.model_dump(mode="json", exclude_computed_fields=True)
    encoded = json.dumps(document, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(encoded.encode("utf-8")).hexdigest()


def _render_contract(contract: StrictContract) -> bytes:
    return (contract.model_dump_json(indent=2, exclude_computed_fields=True) + "\n").encode("utf-8")


def _running_module_path() -> Path:
    return Path(__file__).resolve(strict=True)


def _running_dependency_paths() -> dict[str, Path]:
    modules = {
        "src/kairos/contracts/base.py": contracts_base_module.__name__,
        "src/kairos/contracts/types.py": contract_types_module.__name__,
        "src/kairos/data/dukascopy_derived.py": derived_module.__name__,
        "src/kairos/data/dukascopy_holdout.py": DukascopySealedHoldoutCommitmentV1.__module__,
        "src/kairos/data/dukascopy_materialized.py": (
            DukascopyMaterializedDatasetManifestV1.__module__
        ),
        "src/kairos/research/contracts.py": research_contracts_module.__name__,
        "src/kairos/research/regime_coverage.py": DukascopyRegimeCoverageReportV1.__module__,
    }
    paths: dict[str, Path] = {}
    for relative, module_name in modules.items():
        module = sys.modules.get(module_name)
        module_file = getattr(module, "__file__", None)
        if module_file is None:
            raise DukascopyResearchReadinessError(
                f"cannot bind loaded readiness dependency {module_name} to a file"
            )
        paths[relative] = Path(module_file).resolve(strict=True)
    return paths


def _git(repository_root: Path, *arguments: str) -> str:
    environment = {
        key: value for key, value in os.environ.items() if not key.upper().startswith("GIT_")
    }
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
        raise DukascopyResearchReadinessError(f"cannot inspect repository: {exc}") from exc
    if completed.returncode != 0:
        detail = completed.stderr.strip() or "git command failed"
        raise DukascopyResearchReadinessError(f"cannot inspect repository: {detail}")
    return completed.stdout.rstrip("\r\n")


def _verify_repository(repository_root: Path, expected_commit: str) -> Path:
    if COMMIT_PATTERN.fullmatch(expected_commit) is None:
        raise DukascopyResearchReadinessError("expected repository commit must be 40 lowercase hex")
    try:
        root = _resolve_existing_path(repository_root, "repository root", directory=True)
    except DukascopyHoldoutCommitmentError as exc:
        raise DukascopyResearchReadinessError(str(exc)) from exc
    expected_module = root / "src" / "kairos" / "research" / "dukascopy_readiness.py"
    if _running_module_path() != expected_module.resolve(strict=True):
        raise DukascopyResearchReadinessError(
            "running readiness code is outside the requested repository"
        )
    dependency_paths = _running_dependency_paths()
    for relative, running_path in dependency_paths.items():
        expected_path = (root / relative).resolve(strict=True)
        if running_path != expected_path:
            raise DukascopyResearchReadinessError(
                f"running readiness dependency is outside the requested repository: {relative}"
            )
    top_level = Path(_git(root, "rev-parse", "--show-toplevel")).resolve(strict=True)
    if top_level != root:
        raise DukascopyResearchReadinessError("repository root differs from Git top-level")
    if _git(root, "rev-parse", "HEAD") != expected_commit:
        raise DukascopyResearchReadinessError(
            "repository HEAD differs from the reviewed attestation commit"
        )
    if _git(root, "status", "--porcelain=v1", "--untracked-files=all"):
        raise DukascopyResearchReadinessError("repository must be clean for the readiness gate")
    index_entries = _git(root, "ls-files", "-v", "-z")
    for entry in index_entries.split("\0"):
        if not entry:
            continue
        if len(entry) < 3 or entry[1] != " ":
            raise DukascopyResearchReadinessError(
                "cannot verify repository index flags from git ls-files"
            )
        if entry[0] == "S" or entry[0].islower():
            raise DukascopyResearchReadinessError(
                "repository index contains assume-unchanged or skip-worktree entries"
            )
    tracked_module = _git(
        root,
        "ls-files",
        "--error-unmatch",
        "src/kairos/research/dukascopy_readiness.py",
    )
    tracked_policy = _git(
        root,
        "ls-files",
        "--error-unmatch",
        REGIME_COVERAGE_POLICY_RELATIVE_PATH.as_posix(),
    )
    if tracked_module != "src/kairos/research/dukascopy_readiness.py":
        raise DukascopyResearchReadinessError("readiness implementation is not tracked")
    for relative in dependency_paths:
        if _git(root, "ls-files", "--error-unmatch", relative) != relative:
            raise DukascopyResearchReadinessError(
                f"readiness dependency is not tracked at its pinned path: {relative}"
            )
    if tracked_policy != REGIME_COVERAGE_POLICY_RELATIVE_PATH.as_posix():
        raise DukascopyResearchReadinessError("frozen regime policy is not tracked")
    return root


def _read_anchored_metadata(path: Path, label: str) -> tuple[bytes, _MetadataSnapshot]:
    try:
        lock = _acquire_dataset_root_lock(path.parent)
    except (OSError, RegimeCoverageInputError) as exc:
        raise DukascopyResearchReadinessError(f"cannot anchor {label}: {exc}") from exc
    try:
        with _open_anchored_dataset_payload(lock, path.name) as (stream, state):
            if state.size > MAX_METADATA_FILE_BYTES:
                raise DukascopyResearchReadinessError(f"{label} exceeds the bounded metadata size")
            payload = stream.read(state.size + 1)
            if len(payload) != state.size:
                raise DukascopyResearchReadinessError(f"{label} size changed while read")
    except (OSError, RegimeCoverageInputError) as exc:
        raise DukascopyResearchReadinessError(f"cannot read anchored {label}: {exc}") from exc
    finally:
        _close_dataset_root_lock(lock)
    digest = hashlib.sha256(payload).hexdigest()
    return payload, _MetadataSnapshot(path=path, label=label, sha256=digest, state=state)


def _load_json_contract[ContractT: StrictContract](
    path: Path,
    label: str,
    expected_sha256: str,
    contract_type: type[ContractT],
    *,
    require_canonical_bytes: bool = True,
) -> tuple[ContractT, _MetadataSnapshot]:
    payload, snapshot = _read_anchored_metadata(path, label)
    if snapshot.sha256 != expected_sha256:
        raise DukascopyResearchReadinessError(f"{label} SHA-256 differs from the reviewed digest")
    try:
        contract = contract_type.model_validate_json(payload)
    except (UnicodeError, ValidationError) as exc:
        raise DukascopyResearchReadinessError(f"invalid {label}") from exc
    if require_canonical_bytes and payload != _render_contract(contract):
        raise DukascopyResearchReadinessError(f"{label} bytes are not canonical")
    return contract, snapshot


def _load_commitment(
    path: Path,
    pins: DukascopyResearchReadinessPinsV1,
) -> tuple[DukascopySealedHoldoutCommitmentV1, _MetadataSnapshot]:
    payload, snapshot = _read_anchored_metadata(path, "sealed holdout commitment")
    if snapshot.sha256 != pins.holdout_commitment_file_sha256:
        raise DukascopyResearchReadinessError(
            "sealed holdout commitment SHA-256 differs from the reviewed digest"
        )
    lines = payload.splitlines()
    if len(lines) != 1 or not lines[0]:
        raise DukascopyResearchReadinessError(
            "sealed holdout commitment must remain exactly one metadata record"
        )
    try:
        commitment = DukascopySealedHoldoutCommitmentV1.model_validate_json(lines[0])
    except (UnicodeError, ValidationError) as exc:
        raise DukascopyResearchReadinessError("invalid sealed holdout commitment") from exc
    if payload != _canonical_line(commitment):
        raise DukascopyResearchReadinessError("sealed holdout commitment bytes are not canonical")
    try:
        _verify_read_commitment_pins(
            commitment,
            pins.evidence_repository_commit,
            pins.holdout_pins,
        )
    except DukascopyHoldoutCommitmentError as exc:
        raise DukascopyResearchReadinessError(str(exc)) from exc
    return commitment, snapshot


def _verify_cross_evidence(
    manifest: DukascopyMaterializedDatasetManifestV1,
    validation: DukascopyMaterializedDatasetValidationReportV1,
    regime: DukascopyRegimeCoverageReportV1,
    commitment: DukascopySealedHoldoutCommitmentV1,
    snapshots: tuple[_MetadataSnapshot, ...],
    pins: DukascopyResearchReadinessPinsV1,
) -> None:
    by_label = {item.label: item for item in snapshots}
    try:
        _verify_materialized_evidence(
            manifest,
            by_label["materialized dataset manifest"].sha256,
            validation,
            by_label["independent validation report"].sha256,
            pins.holdout_pins,
        )
    except DukascopyHoldoutCommitmentError as exc:
        raise DukascopyResearchReadinessError(str(exc)) from exc
    if (
        regime.repository_commit != pins.evidence_repository_commit
        or regime.dataset_manifest_file_sha256 != pins.dataset_manifest_file_sha256
        or regime.dataset_contract_sha256 != manifest.dataset_contract_sha256
        or regime.validation_report_file_sha256 != pins.validation_report_file_sha256
        or regime.policy_file_sha256 != pins.regime_policy_file_sha256
        or regime.policy_contract_sha256 != pins.regime_policy_contract_sha256
        or regime.report_sha256 != pins.regime_report_contract_sha256
        or regime.reviewed_from_utc != APPROVED_FROM_UTC
        or regime.reviewed_to_exclusive_utc != HOLDOUT_FROM_UTC
        or regime.daily_observation_count != pins.regime_daily_observation_count
        or not regime.coverage_passed
        or regime.underrepresented_regimes
        or regime.findings
        or regime.warnings != pins.regime_warnings
        or regime.holdout_payload_read
        or regime.performance_research_ready
        or regime.performance_research_blockers != ("SEALED_HOLDOUT_COMMITMENT_REQUIRED",)
    ):
        raise DukascopyResearchReadinessError(
            "regime coverage evidence differs from the reviewed passing result"
        )
    if (
        commitment.commitment_contract_sha256 != pins.holdout_commitment_contract_sha256
        or commitment.commitment_repository_commit != pins.evidence_repository_commit
        or commitment.materialization_repository_commit != pins.materialization_repository_commit
        or commitment.canonical_batch_run_id != pins.canonical_batch_run_id
        or commitment.sealed_at != pins.holdout_sealed_at
        or commitment.status is not HoldoutStatus.SEALED
        or commitment.materialized_dataset_manifest_sha256 != pins.dataset_manifest_file_sha256
        or commitment.materialized_dataset_contract_sha256 != manifest.dataset_contract_sha256
        or commitment.materialized_validation_report_sha256 != pins.validation_report_file_sha256
        or commitment.sealed_holdout_partition_count != EXPECTED_HOLDOUT_PARTITIONS
        or commitment.holdout_partition_indices != tuple(range(522, 574))
        or commitment.holdout_from_utc != HOLDOUT_FROM_UTC
        or commitment.holdout_to_exclusive_utc != APPROVED_TO_EXCLUSIVE_UTC
        or commitment.holdout_payload_read
        or commitment.source_payload_read
        or commitment.holdout_action != "DO_NOT_READ_OR_MATERIALIZE"
        or commitment.performance_research_ready
    ):
        raise DukascopyResearchReadinessError(
            "sealed holdout evidence differs from the reviewed commitment"
        )


def _recheck_snapshots(snapshots: tuple[_MetadataSnapshot, ...]) -> None:
    for expected in snapshots:
        _, current = _read_anchored_metadata(expected.path, expected.label)
        if current.sha256 != expected.sha256 or current.state != expected.state:
            raise DukascopyResearchReadinessError(
                f"{expected.label} changed during readiness reconciliation"
            )


def _prepare_evidence(
    repository_root: Path,
    expected_repository_commit: str,
    pins: DukascopyResearchReadinessPinsV1,
) -> _ReconciledEvidence:
    root = _verify_repository(repository_root, expected_repository_commit)
    try:
        dataset_manifest_path = _resolve_existing_path(
            Path(pins.dataset_manifest_path), "materialized dataset manifest", directory=False
        )
        validation_report_path = _resolve_existing_path(
            Path(pins.validation_report_path), "independent validation report", directory=False
        )
        regime_report_path = _resolve_existing_path(
            Path(pins.regime_report_path), "regime coverage report", directory=False
        )
        commitment_path = _resolve_existing_path(
            Path(pins.holdout_commitment_path), "sealed holdout commitment", directory=False
        )
        destination = _resolve_new_destination(Path(pins.attestation_path))
    except DukascopyHoldoutCommitmentError as exc:
        raise DukascopyResearchReadinessError(str(exc)) from exc
    source_paths = (
        dataset_manifest_path,
        validation_report_path,
        regime_report_path,
        commitment_path,
    )
    if (
        destination in source_paths
        or destination.is_relative_to(dataset_manifest_path.parent)
        or destination.is_relative_to(root)
    ):
        raise DukascopyResearchReadinessError(
            "readiness attestation destination overlaps the repository, canonical data, or evidence"
        )
    policy_path = root / REGIME_COVERAGE_POLICY_RELATIVE_PATH
    policy, policy_snapshot = _load_json_contract(
        policy_path,
        "frozen regime policy",
        pins.regime_policy_file_sha256,
        RegimeCoveragePolicyV1,
        require_canonical_bytes=False,
    )
    if policy.policy_sha256 != pins.regime_policy_contract_sha256:
        raise DukascopyResearchReadinessError("frozen regime policy contract SHA-256 changed")
    manifest, manifest_snapshot = _load_json_contract(
        dataset_manifest_path,
        "materialized dataset manifest",
        pins.dataset_manifest_file_sha256,
        DukascopyMaterializedDatasetManifestV1,
    )
    validation, validation_snapshot = _load_json_contract(
        validation_report_path,
        "independent validation report",
        pins.validation_report_file_sha256,
        DukascopyMaterializedDatasetValidationReportV1,
    )
    regime, regime_snapshot = _load_json_contract(
        regime_report_path,
        "regime coverage report",
        pins.regime_report_file_sha256,
        DukascopyRegimeCoverageReportV1,
    )
    commitment, commitment_snapshot = _load_commitment(commitment_path, pins)
    snapshots = (
        policy_snapshot,
        manifest_snapshot,
        validation_snapshot,
        regime_snapshot,
        commitment_snapshot,
    )
    _verify_cross_evidence(manifest, validation, regime, commitment, snapshots, pins)
    _recheck_snapshots(snapshots)
    if _verify_repository(root, expected_repository_commit) != root:
        raise DukascopyResearchReadinessError("repository identity changed during reconciliation")
    try:
        final_destination = _resolve_new_destination(destination)
    except DukascopyHoldoutCommitmentError as exc:
        raise DukascopyResearchReadinessError(str(exc)) from exc
    if final_destination != destination:
        raise DukascopyResearchReadinessError("readiness destination changed during reconciliation")
    destination_parent = destination.parent.resolve(strict=True)
    status = destination_parent.stat()
    return _ReconciledEvidence(
        repository_root=root,
        repository_commit=expected_repository_commit,
        destination=destination,
        destination_parent_identity=(status.st_dev, status.st_ino),
        manifest=manifest,
        validation=validation,
        regime=regime,
        commitment=commitment,
        snapshots=snapshots,
        pins=pins,
    )


def _build_attestation(
    evidence: _ReconciledEvidence,
    attested_at: datetime,
) -> DukascopyResearchReadinessAttestationV1:
    manifest = evidence.manifest
    validation = evidence.validation
    regime = evidence.regime
    commitment = evidence.commitment
    pins = evidence.pins
    return DukascopyResearchReadinessAttestationV1(
        attested_at=attested_at,
        attestation_repository_commit=evidence.repository_commit,
        regime_repository_commit=regime.repository_commit,
        commitment_repository_commit=commitment.commitment_repository_commit,
        materialization_repository_commit=commitment.materialization_repository_commit,
        canonical_batch_run_id=manifest.canonical_batch_run_id,
        dataset_manifest_path=str(evidence.snapshots[1].path),
        dataset_manifest_file_sha256=pins.dataset_manifest_file_sha256,
        dataset_contract_sha256=manifest.dataset_contract_sha256,
        canonical_decision_file_sha256=manifest.canonical_decision_file_sha256,
        canonical_decision_contract_sha256=manifest.canonical_decision_contract_sha256,
        comparison_report_sha256=manifest.comparison_report_sha256,
        lineage_plan_sha256=manifest.lineage_plan_sha256,
        lineage_contract_sha256=manifest.lineage_contract_sha256,
        source_plan_file_sha256=manifest.source_plan_file_sha256,
        source_batch_manifest_sha256=manifest.source_batch_manifest_sha256,
        validation_report_path=str(evidence.snapshots[2].path),
        validation_report_file_sha256=pins.validation_report_file_sha256,
        validation_findings=validation.findings,
        regime_report_path=str(evidence.snapshots[3].path),
        regime_report_file_sha256=pins.regime_report_file_sha256,
        regime_report_contract_sha256=regime.report_sha256,
        regime_reviewed_from_utc=regime.reviewed_from_utc,
        regime_reviewed_to_exclusive_utc=regime.reviewed_to_exclusive_utc,
        regime_underrepresented_regimes=regime.underrepresented_regimes,
        regime_findings=regime.findings,
        regime_warnings=regime.warnings,
        holdout_commitment_path=str(evidence.snapshots[4].path),
        holdout_commitment_file_sha256=pins.holdout_commitment_file_sha256,
        holdout_commitment_contract_sha256=commitment.commitment_contract_sha256,
        holdout_sealed_at=commitment.sealed_at,
        holdout_status=commitment.status,
        holdout_from_utc=commitment.holdout_from_utc,
        holdout_to_exclusive_utc=commitment.holdout_to_exclusive_utc,
        holdout_partition_indices=commitment.holdout_partition_indices,
    )


def _preflight_from_evidence(
    evidence: _ReconciledEvidence,
) -> DukascopyResearchReadinessPreflightV1:
    pins = evidence.pins
    return DukascopyResearchReadinessPreflightV1(
        repository_commit=evidence.repository_commit,
        dataset_manifest_file_sha256=pins.dataset_manifest_file_sha256,
        validation_report_file_sha256=pins.validation_report_file_sha256,
        regime_report_file_sha256=pins.regime_report_file_sha256,
        regime_report_contract_sha256=pins.regime_report_contract_sha256,
        regime_warnings=evidence.regime.warnings,
        holdout_commitment_file_sha256=pins.holdout_commitment_file_sha256,
        holdout_commitment_contract_sha256=pins.holdout_commitment_contract_sha256,
        attestation_destination=str(evidence.destination),
    )


def _preflight_dukascopy_research_readiness_with_pins(
    repository_root: Path,
    expected_repository_commit: str,
    *,
    pins: DukascopyResearchReadinessPinsV1,
) -> DukascopyResearchReadinessPreflightV1:
    evidence = _prepare_evidence(repository_root, expected_repository_commit, pins)
    return _preflight_from_evidence(evidence)


def preflight_dukascopy_research_readiness(
    repository_root: Path,
    expected_repository_commit: str,
) -> DukascopyResearchReadinessPreflightV1:
    """Read-only production preflight over exact metadata; never inspect holdout payloads."""

    if os.name != "nt":  # pragma: no cover - approved production platform
        raise DukascopyResearchReadinessError(
            "production readiness preflight is Windows-only and must run on the separately "
            "authorized host"
        )
    return _preflight_dukascopy_research_readiness_with_pins(
        repository_root,
        expected_repository_commit,
        pins=DukascopyResearchReadinessPinsV1(),
    )


def _attest_dukascopy_research_readiness_with_pins(
    repository_root: Path,
    expected_repository_commit: str,
    attested_at: datetime,
    *,
    pins: DukascopyResearchReadinessPinsV1,
) -> DukascopyResearchReadinessResult:
    if attested_at.tzinfo is None or attested_at.utcoffset() != UTC.utcoffset(attested_at):
        raise DukascopyResearchReadinessError("attested_at must have an explicit UTC offset")
    normalized_attested_at = attested_at.astimezone(UTC)
    first = _prepare_evidence(repository_root, expected_repository_commit, pins)
    try:
        first_attestation = _build_attestation(first, normalized_attested_at)
    except ValidationError as exc:
        raise DukascopyResearchReadinessError("invalid readiness attestation inputs") from exc
    try:
        parent_lock = _acquire_report_parent_lock(first.destination)
    except RegimeCoverageInputError as exc:
        raise DukascopyResearchReadinessError(
            f"cannot lock readiness attestation parent: {exc}"
        ) from exc
    try:
        if parent_lock.identity != first.destination_parent_identity:
            raise DukascopyResearchReadinessError(
                "readiness destination parent changed before final reconciliation"
            )
        second = _prepare_evidence(repository_root, expected_repository_commit, pins)
        try:
            second_attestation = _build_attestation(second, normalized_attested_at)
        except ValidationError as exc:
            raise DukascopyResearchReadinessError("invalid readiness attestation inputs") from exc
        if (
            second_attestation != first_attestation
            or second.destination != first.destination
            or second.destination_parent_identity != first.destination_parent_identity
        ):
            raise DukascopyResearchReadinessError(
                "readiness evidence changed before create-once publication"
            )
        if os.path.lexists(first.destination):
            raise DukascopyResearchReadinessError(
                "readiness destination already exists; preserve it for reviewed recovery"
            )
        payload = _render_contract(first_attestation)
        provisional = DukascopyResearchReadinessAttestationV1.model_validate_json(payload)
        if provisional != first_attestation or (
            provisional.attestation_contract_sha256 != first_attestation.attestation_contract_sha256
        ):
            raise DukascopyResearchReadinessError(
                "readiness attestation changed during deterministic serialization"
            )

        def recheck_evidence_and_repository() -> None:
            _recheck_snapshots(second.snapshots)
            if (
                _verify_repository(
                    second.repository_root,
                    expected_repository_commit,
                )
                != second.repository_root
            ):
                raise DukascopyResearchReadinessError(
                    "repository identity changed immediately before readiness publication"
                )

        def recheck_immediately_before_create() -> None:
            recheck_evidence_and_repository()
            try:
                final_destination = _resolve_new_destination(second.destination)
            except DukascopyHoldoutCommitmentError as exc:
                raise DukascopyResearchReadinessError(str(exc)) from exc
            final_parent_status = final_destination.parent.stat()
            if (
                final_destination != second.destination
                or (final_parent_status.st_dev, final_parent_status.st_ino) != parent_lock.identity
            ):
                raise DukascopyResearchReadinessError(
                    "readiness destination changed immediately before create-once publication"
                )

        def recheck_before_success() -> None:
            recheck_evidence_and_repository()
            try:
                final_parent = second.destination.parent.resolve(strict=True)
                final_parent_status = final_parent.stat()
            except (OSError, RuntimeError) as exc:
                raise DukascopyResearchReadinessError(
                    "readiness destination parent changed before success"
                ) from exc
            if (
                final_parent != parent_lock.resolved_parent
                or (final_parent_status.st_dev, final_parent_status.st_ino) != parent_lock.identity
            ):
                raise DukascopyResearchReadinessError(
                    "readiness destination parent changed before success"
                )

        try:
            file_sha256, _ = _write_report_under_lock(
                first.destination,
                payload,
                parent_lock,
                before_create=recheck_immediately_before_create,
                after_persist=recheck_before_success,
            )
        except RegimeCoverageInputError as exc:
            raise DukascopyResearchReadinessError(
                "cannot create readiness attestation; any partial create must remain for "
                f"reviewed recovery: {exc}"
            ) from exc
    finally:
        _close_report_parent_lock(parent_lock)
    return DukascopyResearchReadinessResult(
        attestation=first_attestation,
        attestation_file_sha256=file_sha256,
    )


def attest_dukascopy_research_readiness(
    repository_root: Path,
    expected_repository_commit: str,
    attested_at: datetime,
) -> DukascopyResearchReadinessResult:
    """Create the proposed final readiness record once after a separate reviewed approval."""

    if os.name != "nt":  # pragma: no cover - approved production platform
        raise DukascopyResearchReadinessError(
            "production readiness attestation is Windows-only and must run on the separately "
            "authorized host"
        )
    return _attest_dukascopy_research_readiness_with_pins(
        repository_root,
        expected_repository_commit,
        attested_at,
        pins=DukascopyResearchReadinessPinsV1(),
    )
