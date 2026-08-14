"""Fail-closed lineage planning for quarantined Dukascopy research views."""

from __future__ import annotations

import hashlib
import json
from datetime import UTC, datetime
from enum import StrEnum
from pathlib import Path
from typing import Literal
from uuid import UUID

from pydantic import Field, ValidationError, computed_field, model_validator

from kairos.contracts import StrictContract
from kairos.contracts.types import UtcDatetime
from kairos.data.dukascopy_batch import (
    MANIFEST_PATH_PATTERN,
    PARTITION_ID_PATTERN,
    TICKS_PATH_PATTERN,
    DukascopyAcquisitionPlanV1,
    DukascopyBatchManifestV1,
)
from kairos.data.dukascopy_quarantine import (
    DukascopyKnownAnomalyRegistryV1,
    DukascopyQuarantineInputError,
    load_dukascopy_quarantine_report,
)
from kairos.data.manifest import sha256_file

SHA256_PATTERN = r"^[0-9a-f]{64}$"
APPROVED_FROM_UTC = datetime(2015, 1, 5, tzinfo=UTC)
DEVELOPMENT_TO_EXCLUSIVE_UTC = datetime(2024, 1, 1, tzinfo=UTC)
HOLDOUT_FROM_UTC = datetime(2025, 1, 6, tzinfo=UTC)
APPROVED_TO_EXCLUSIVE_UTC = datetime(2026, 1, 5, tzinfo=UTC)
EXPECTED_SOURCE_PARTITIONS = 574
EXPECTED_DEVELOPMENT_PARTITIONS = 469
EXPECTED_PRE_HOLDOUT_PARTITIONS = 53
EXPECTED_INCLUDED_PARTITIONS = 522
EXPECTED_HOLDOUT_PARTITIONS = 52


class DukascopyDerivedLineageInputError(ValueError):
    """Raised when a derived lineage plan cannot be proven from frozen evidence."""


class DukascopyPartitionResearchRole(StrEnum):
    DEVELOPMENT = "DEVELOPMENT"
    PRE_HOLDOUT_VALIDATION = "PRE_HOLDOUT_VALIDATION"


class DukascopyDerivedPartitionAction(StrEnum):
    PASS_THROUGH = "PASS_THROUGH"
    EXCLUDE_HALF_OPEN_INTERVAL = "EXCLUDE_HALF_OPEN_INTERVAL"


class DukascopySourceIntegrityState(StrEnum):
    MANIFEST_AND_SIZE_VERIFIED = "MANIFEST_AND_SIZE_VERIFIED"
    TICKS_SHA256_VERIFIED = "TICKS_SHA256_VERIFIED"


class DukascopyDerivedPartitionLineageV1(StrictContract):
    partition_index: int = Field(ge=0)
    partition_id: str = Field(pattern=PARTITION_ID_PATTERN)
    requested_from_utc: UtcDatetime
    requested_to_exclusive_utc: UtcDatetime
    research_role: DukascopyPartitionResearchRole
    action: DukascopyDerivedPartitionAction
    source_ticks_path: str = Field(pattern=TICKS_PATH_PATTERN)
    source_ticks_size_bytes: int = Field(ge=0)
    source_ticks_sha256: str = Field(pattern=SHA256_PATTERN)
    source_manifest_path: str = Field(pattern=MANIFEST_PATH_PATTERN)
    source_manifest_sha256: str = Field(pattern=SHA256_PATTERN)
    source_integrity_state: DukascopySourceIntegrityState
    source_callback_count: int = Field(ge=0)
    derived_callback_count: int = Field(ge=0)

    @model_validator(mode="after")
    def validate_partition(self) -> DukascopyDerivedPartitionLineageV1:
        expected_id = (
            f"p{self.partition_index:05d}_"
            f"{self.requested_from_utc:%Y%m%d}_{self.requested_to_exclusive_utc:%Y%m%d}"
        )
        if self.partition_id != expected_id:
            raise ValueError(f"partition_id must be {expected_id}")
        if self.action is DukascopyDerivedPartitionAction.PASS_THROUGH:
            if self.derived_callback_count != self.source_callback_count:
                raise ValueError("pass-through partition callback counts must match")
        elif self.derived_callback_count >= self.source_callback_count:
            raise ValueError("quarantined partition must exclude at least one callback")
        return self


class DukascopyQuarantineTransformV1(StrictContract):
    anomaly_id: str
    partition_id: str = Field(pattern=PARTITION_ID_PATTERN)
    quarantine_from_utc: UtcDatetime
    quarantine_to_exclusive_utc: UtcDatetime
    excluded_row_count: int = Field(gt=0)
    action: Literal["EXCLUDE_HALF_OPEN_INTERVAL"] = "EXCLUDE_HALF_OPEN_INTERVAL"

    @model_validator(mode="after")
    def validate_interval(self) -> DukascopyQuarantineTransformV1:
        if self.quarantine_to_exclusive_utc <= self.quarantine_from_utc:
            raise ValueError("quarantine interval must be positive")
        return self


class DukascopyDerivedLineagePlanV1(StrictContract):
    schema_version: Literal["dukascopy_quarantined_development_lineage.v1"] = (
        "dukascopy_quarantined_development_lineage.v1"
    )
    source: Literal["dukascopy-jforex-history"] = "dukascopy-jforex-history"
    instrument: Literal["EUR/USD"] = "EUR/USD"
    view_scope: Literal["DEVELOPMENT_AND_PRE_HOLDOUT_VALIDATION"] = (
        "DEVELOPMENT_AND_PRE_HOLDOUT_VALIDATION"
    )
    materialization_state: Literal["NOT_MATERIALIZED"] = "NOT_MATERIALIZED"
    source_integrity_mode: Literal["VERIFY_SHA256_BEFORE_USE"] = "VERIFY_SHA256_BEFORE_USE"
    source_batch_run_id: UUID
    source_batch_manifest_sha256: str = Field(pattern=SHA256_PATTERN)
    source_plan_file_sha256: str = Field(pattern=SHA256_PATTERN)
    source_plan_contract_sha256: str = Field(pattern=SHA256_PATTERN)
    adjudication_report_sha256: str = Field(pattern=SHA256_PATTERN)
    anomaly_registry_file_sha256: str = Field(pattern=SHA256_PATTERN)
    anomaly_registry_contract_sha256: str = Field(pattern=SHA256_PATTERN)
    approved_from_utc: UtcDatetime
    development_to_exclusive_utc: UtcDatetime
    holdout_from_utc: UtcDatetime
    approved_to_exclusive_utc: UtcDatetime
    source_partition_count: int = Field(gt=0)
    included_partition_count: int = Field(gt=0)
    sealed_holdout_partition_count: int = Field(gt=0)
    source_batch_callback_count: int = Field(ge=0)
    source_batch_after_quarantine_callback_count: int = Field(ge=0)
    included_source_callback_count: int = Field(ge=0)
    derived_callback_count: int = Field(ge=0)
    quarantine_transform: DukascopyQuarantineTransformV1
    partitions: tuple[DukascopyDerivedPartitionLineageV1, ...] = Field(min_length=1)
    raw_evidence_action: Literal["PRESERVE_UNCHANGED"] = "PRESERVE_UNCHANGED"
    holdout_action: Literal["EXCLUDED_FROM_DEVELOPMENT_LINEAGE"] = (
        "EXCLUDED_FROM_DEVELOPMENT_LINEAGE"
    )
    interpolation_applied: Literal[False] = False
    forward_fill_applied: Literal[False] = False
    synthetic_replacement_applied: Literal[False] = False
    quote_repair_applied: Literal[False] = False
    time_compression_applied: Literal[False] = False
    performance_research_ready: Literal[False] = False
    performance_research_blockers: tuple[str, ...] = (
        "SECOND_FULL_BATCH_REVISION_COMPARISON_REQUIRED",
        "REGIME_COVERAGE_REVIEW_REQUIRED",
        "SEALED_HOLDOUT_COMMITMENT_REQUIRED",
        "CANONICAL_DERIVED_DATASET_MATERIALIZATION_REQUIRED",
    )

    @model_validator(mode="after")
    def validate_lineage(self) -> DukascopyDerivedLineagePlanV1:
        if (
            self.approved_from_utc,
            self.development_to_exclusive_utc,
            self.holdout_from_utc,
            self.approved_to_exclusive_utc,
        ) != (
            APPROVED_FROM_UTC,
            DEVELOPMENT_TO_EXCLUSIVE_UTC,
            HOLDOUT_FROM_UTC,
            APPROVED_TO_EXCLUSIVE_UTC,
        ):
            raise ValueError("approved development and holdout boundaries changed")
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
        if len(self.partitions) != self.included_partition_count:
            raise ValueError("included_partition_count must match lineage entries")
        if tuple(item.partition_index for item in self.partitions) != tuple(
            range(EXPECTED_INCLUDED_PARTITIONS)
        ):
            raise ValueError("included lineage must be contiguous from partition zero")
        if self.partitions[0].requested_from_utc != self.approved_from_utc:
            raise ValueError("included lineage does not begin at the approved start")
        if self.partitions[-1].requested_to_exclusive_utc != self.holdout_from_utc:
            raise ValueError("included lineage must end exactly at the sealed holdout")
        for previous, current in zip(self.partitions, self.partitions[1:], strict=False):
            if previous.requested_to_exclusive_utc != current.requested_from_utc:
                raise ValueError("included lineage partitions must be exactly adjacent")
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
            raise ValueError("research-role partition counts changed")
        for item in self.partitions:
            expected_role = (
                DukascopyPartitionResearchRole.DEVELOPMENT
                if item.requested_to_exclusive_utc <= self.development_to_exclusive_utc
                else DukascopyPartitionResearchRole.PRE_HOLDOUT_VALIDATION
            )
            if item.research_role is not expected_role:
                raise ValueError("partition research role does not match its interval")
        transformed = tuple(
            item
            for item in self.partitions
            if item.action is DukascopyDerivedPartitionAction.EXCLUDE_HALF_OPEN_INTERVAL
        )
        if len(transformed) != 1 or transformed[0].partition_id != (
            self.quarantine_transform.partition_id
        ):
            raise ValueError("lineage must contain exactly the approved quarantine transform")
        if transformed[0].source_integrity_state is not (
            DukascopySourceIntegrityState.TICKS_SHA256_VERIFIED
        ):
            raise ValueError("quarantined partition ticks must be SHA-256 verified")
        excluded = transformed[0].source_callback_count - transformed[0].derived_callback_count
        if excluded != self.quarantine_transform.excluded_row_count:
            raise ValueError("partition exclusion count differs from the quarantine transform")
        included_source = sum(item.source_callback_count for item in self.partitions)
        derived = sum(item.derived_callback_count for item in self.partitions)
        if self.included_source_callback_count != included_source:
            raise ValueError("included source callback total is inconsistent")
        if self.derived_callback_count != derived:
            raise ValueError("derived callback total is inconsistent")
        if self.source_batch_after_quarantine_callback_count != (
            self.source_batch_callback_count - self.quarantine_transform.excluded_row_count
        ):
            raise ValueError("full-batch quarantine callback total is inconsistent")
        return self

    @computed_field  # type: ignore[prop-decorator]
    @property
    def lineage_contract_sha256(self) -> str:
        document = self.model_dump(
            mode="json",
            exclude={"lineage_contract_sha256"},
            exclude_computed_fields=True,
        )
        encoded = json.dumps(document, sort_keys=True, separators=(",", ":"))
        return hashlib.sha256(encoded.encode("utf-8")).hexdigest()


def _load_model(path: Path, model_type: type[StrictContract], label: str) -> StrictContract:
    try:
        return model_type.model_validate_json(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeError, ValidationError) as exc:
        raise DukascopyDerivedLineageInputError(f"invalid {label} {path}: {exc}") from exc


def _same_path(left: Path, right: Path) -> bool:
    try:
        return left.resolve(strict=False) == right.resolve(strict=False)
    except OSError:
        return False


def build_dukascopy_derived_lineage_plan(
    batch_directory: Path,
    adjudication_report_path: Path,
    registry_path: Path,
) -> DukascopyDerivedLineagePlanV1:
    """Freeze a logical, pre-holdout research view without writing derived market rows."""

    plan_path = batch_directory / "acquisition-plan.json"
    batch_manifest_path = batch_directory / "batch-manifest.json"
    plan = _load_model(plan_path, DukascopyAcquisitionPlanV1, "acquisition plan")
    batch = _load_model(batch_manifest_path, DukascopyBatchManifestV1, "batch manifest")
    registry = _load_model(
        registry_path,
        DukascopyKnownAnomalyRegistryV1,
        "known anomaly registry",
    )
    try:
        adjudication = load_dukascopy_quarantine_report(adjudication_report_path)
    except DukascopyQuarantineInputError as exc:
        raise DukascopyDerivedLineageInputError(str(exc)) from exc
    assert isinstance(plan, DukascopyAcquisitionPlanV1)
    assert isinstance(batch, DukascopyBatchManifestV1)
    assert isinstance(registry, DukascopyKnownAnomalyRegistryV1)

    def require(condition: bool, message: str) -> None:
        if not condition:
            raise DukascopyDerivedLineageInputError(message)

    plan_file_sha256 = sha256_file(plan_path)
    batch_manifest_sha256 = sha256_file(batch_manifest_path)
    adjudication_report_sha256 = sha256_file(adjudication_report_path)
    registry_file_sha256 = sha256_file(registry_path)
    require(adjudication.adjudication_passed, "quarantine adjudication did not pass")
    require(
        adjudication.derived_quarantine_authorized,
        "derived quarantine was not authorized",
    )
    require(not adjudication.raw_batch_passed, "raw batch must remain failed")
    require(not adjudication.findings, "adjudication report contains unresolved findings")
    require(
        _same_path(Path(adjudication.batch_directory), batch_directory),
        "adjudication report batch directory differs from the requested batch",
    )
    require(adjudication.batch_run_id == batch.batch_run_id, "batch UUID differs")
    require(
        adjudication.batch_manifest_sha256 == batch_manifest_sha256,
        "adjudication report does not freeze the current batch manifest",
    )
    require(
        adjudication.registry_contract_sha256 == registry.registry_contract_sha256,
        "adjudication registry contract differs from the current registry",
    )
    require(batch.plan_file_sha256 == plan_file_sha256, "batch plan file hash differs")
    require(
        (plan.requested_from_utc, plan.requested_to_exclusive_utc, plan.partition_days)
        == (APPROVED_FROM_UTC, APPROVED_TO_EXCLUSIVE_UTC, 7),
        "acquisition plan differs from the approved range or partition duration",
    )
    require(
        len(plan.partitions) == len(batch.partitions) == EXPECTED_SOURCE_PARTITIONS,
        "source batch must contain the approved 574 partitions",
    )
    require(batch.all_partitions_loaded, "source batch is not complete")
    require(
        batch.total_callback_count - adjudication.quarantined_row_count
        == adjudication.remaining_callback_count,
        "adjudication remaining callback count is inconsistent",
    )
    require(
        all(item.all_data_loaded for item in batch.partitions),
        "one or more source partitions are incomplete",
    )

    policies = [
        item
        for item in registry.entries
        if item.approved_plan_contract_sha256 == plan.plan_contract_sha256
        and item.partition_id == adjudication.partition_id
    ]
    require(len(policies) == 1, "registry must contain exactly one matching anomaly policy")
    policy = policies[0]
    require(policy.anomaly_id == adjudication.anomaly_id, "anomaly ID differs from registry")
    require(
        policy.partition_ticks_sha256 == adjudication.partition_ticks_sha256,
        "adjudicated tick fingerprint differs from registry",
    )
    require(
        policy.quarantine_from_utc == adjudication.quarantine_from_utc
        and policy.quarantine_to_exclusive_utc == adjudication.quarantine_to_exclusive_utc,
        "adjudicated quarantine interval differs from registry",
    )
    require(
        policy.invalid_unique_row_count == adjudication.quarantined_row_count,
        "adjudicated exclusion count differs from registry",
    )

    included: list[DukascopyDerivedPartitionLineageV1] = []
    for partition_plan, summary in zip(plan.partitions, batch.partitions, strict=True):
        require(
            partition_plan.partition_index == summary.partition_index
            and partition_plan.partition_id == summary.partition_id,
            "plan and batch partition grids differ",
        )
        if partition_plan.requested_from_utc >= HOLDOUT_FROM_UTC:
            continue
        ticks_path = batch_directory / summary.ticks_path
        manifest_path = batch_directory / summary.manifest_path
        require(ticks_path.is_file(), f"source ticks are missing for {summary.partition_id}")
        require(
            ticks_path.stat().st_size == summary.ticks_size_bytes,
            f"source tick size changed for {summary.partition_id}",
        )
        require(
            manifest_path.is_file(),
            f"source partition manifest is missing for {summary.partition_id}",
        )
        require(
            sha256_file(manifest_path) == summary.partition_manifest_sha256,
            f"source partition manifest hash changed for {summary.partition_id}",
        )
        is_quarantined = summary.partition_id == adjudication.partition_id
        if is_quarantined:
            require(
                sha256_file(ticks_path) == summary.ticks_sha256 == policy.partition_ticks_sha256,
                "quarantined partition tick SHA-256 changed",
            )
        action = (
            DukascopyDerivedPartitionAction.EXCLUDE_HALF_OPEN_INTERVAL
            if is_quarantined
            else DukascopyDerivedPartitionAction.PASS_THROUGH
        )
        integrity_state = (
            DukascopySourceIntegrityState.TICKS_SHA256_VERIFIED
            if is_quarantined
            else DukascopySourceIntegrityState.MANIFEST_AND_SIZE_VERIFIED
        )
        role = (
            DukascopyPartitionResearchRole.DEVELOPMENT
            if partition_plan.requested_to_exclusive_utc <= DEVELOPMENT_TO_EXCLUSIVE_UTC
            else DukascopyPartitionResearchRole.PRE_HOLDOUT_VALIDATION
        )
        excluded = adjudication.quarantined_row_count if is_quarantined else 0
        included.append(
            DukascopyDerivedPartitionLineageV1(
                partition_index=summary.partition_index,
                partition_id=summary.partition_id,
                requested_from_utc=partition_plan.requested_from_utc,
                requested_to_exclusive_utc=partition_plan.requested_to_exclusive_utc,
                research_role=role,
                action=action,
                source_ticks_path=summary.ticks_path,
                source_ticks_size_bytes=summary.ticks_size_bytes,
                source_ticks_sha256=summary.ticks_sha256,
                source_manifest_path=summary.manifest_path,
                source_manifest_sha256=summary.partition_manifest_sha256,
                source_integrity_state=integrity_state,
                source_callback_count=summary.callback_count,
                derived_callback_count=summary.callback_count - excluded,
            )
        )

    require(
        len(included) == EXPECTED_INCLUDED_PARTITIONS,
        "included lineage must contain exactly 522 pre-holdout partitions",
    )
    require(
        sum(
            item.action is DukascopyDerivedPartitionAction.EXCLUDE_HALF_OPEN_INTERVAL
            for item in included
        )
        == 1,
        "approved quarantine partition is missing or duplicated",
    )
    included_source_count = sum(item.source_callback_count for item in included)
    derived_count = sum(item.derived_callback_count for item in included)
    try:
        return DukascopyDerivedLineagePlanV1(
            source_batch_run_id=batch.batch_run_id,
            source_batch_manifest_sha256=batch_manifest_sha256,
            source_plan_file_sha256=plan_file_sha256,
            source_plan_contract_sha256=plan.plan_contract_sha256,
            adjudication_report_sha256=adjudication_report_sha256,
            anomaly_registry_file_sha256=registry_file_sha256,
            anomaly_registry_contract_sha256=registry.registry_contract_sha256,
            approved_from_utc=APPROVED_FROM_UTC,
            development_to_exclusive_utc=DEVELOPMENT_TO_EXCLUSIVE_UTC,
            holdout_from_utc=HOLDOUT_FROM_UTC,
            approved_to_exclusive_utc=APPROVED_TO_EXCLUSIVE_UTC,
            source_partition_count=len(batch.partitions),
            included_partition_count=len(included),
            sealed_holdout_partition_count=len(batch.partitions) - len(included),
            source_batch_callback_count=batch.total_callback_count,
            source_batch_after_quarantine_callback_count=adjudication.remaining_callback_count,
            included_source_callback_count=included_source_count,
            derived_callback_count=derived_count,
            quarantine_transform=DukascopyQuarantineTransformV1(
                anomaly_id=adjudication.anomaly_id,
                partition_id=adjudication.partition_id,
                quarantine_from_utc=adjudication.quarantine_from_utc,
                quarantine_to_exclusive_utc=adjudication.quarantine_to_exclusive_utc,
                excluded_row_count=adjudication.quarantined_row_count,
            ),
            partitions=tuple(included),
        )
    except ValidationError as exc:
        raise DukascopyDerivedLineageInputError(f"invalid derived lineage plan: {exc}") from exc


def write_dukascopy_derived_lineage_plan(
    path: Path,
    plan: DukascopyDerivedLineagePlanV1,
) -> str:
    """Create a logical lineage plan once and return its exact file SHA-256."""

    path.parent.mkdir(parents=True, exist_ok=True)
    rendered = plan.model_dump_json(indent=2, exclude_computed_fields=True) + "\n"
    try:
        with path.open("x", encoding="utf-8", newline="") as stream:
            stream.write(rendered)
    except OSError as exc:
        raise DukascopyDerivedLineageInputError(
            f"cannot create lineage plan {path}: {exc}"
        ) from exc
    return sha256_file(path)


def load_dukascopy_derived_lineage_plan(path: Path) -> DukascopyDerivedLineagePlanV1:
    """Load an immutable lineage plan and recompute all contract invariants."""

    model = _load_model(path, DukascopyDerivedLineagePlanV1, "derived lineage plan")
    assert isinstance(model, DukascopyDerivedLineagePlanV1)
    return model
