"""Fail-closed canonical-source selection for adjudicated Dukascopy batches."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any, Literal
from uuid import UUID

from pydantic import Field, ValidationError, computed_field, model_validator

from kairos.contracts import StrictContract
from kairos.data.dukascopy_derived import (
    EXPECTED_HOLDOUT_PARTITIONS,
    EXPECTED_INCLUDED_PARTITIONS,
    EXPECTED_SOURCE_PARTITIONS,
    DukascopyDerivedLineagePlanV1,
)
from kairos.data.manifest import sha256_file

SHA256_PATTERN = r"^[0-9a-f]{64}$"


class DukascopyCanonicalSelectionInputError(ValueError):
    """Raised when canonical selection cannot be proven from frozen evidence."""


class DukascopyCanonicalSourceDecisionV1(StrictContract):
    schema_version: Literal["dukascopy_canonical_source_decision.v1"] = (
        "dukascopy_canonical_source_decision.v1"
    )
    canonical_batch_run_id: UUID
    corroborating_batch_run_id: UUID
    canonical_selection_rule: Literal["LINEAGE_BOUND_LEFT_BATCH_BYTE_IDENTICAL"] = (
        "LINEAGE_BOUND_LEFT_BATCH_BYTE_IDENTICAL"
    )
    revision_status: Literal["BYTE_IDENTICAL"] = "BYTE_IDENTICAL"
    byte_identical_partition_count: int = Field(ge=1)
    source_partition_count: int = Field(ge=1)
    included_partition_count: int = Field(ge=1)
    sealed_holdout_partition_count: int = Field(ge=1)
    comparison_report_sha256: str = Field(pattern=SHA256_PATTERN)
    lineage_plan_sha256: str = Field(pattern=SHA256_PATTERN)
    lineage_contract_sha256: str = Field(pattern=SHA256_PATTERN)
    raw_evidence_action: Literal["PRESERVE_BOTH_UNCHANGED"] = "PRESERVE_BOTH_UNCHANGED"
    holdout_action: Literal["DO_NOT_READ_OR_MATERIALIZE"] = "DO_NOT_READ_OR_MATERIALIZE"
    materialization_authorized: Literal[True] = True
    performance_research_ready: Literal[False] = False
    performance_research_blockers: tuple[str, ...] = (
        "CANONICAL_DERIVED_DATASET_MATERIALIZATION_REQUIRED",
        "REGIME_COVERAGE_REVIEW_REQUIRED",
        "SEALED_HOLDOUT_COMMITMENT_REQUIRED",
    )

    @model_validator(mode="after")
    def validate_decision(self) -> DukascopyCanonicalSourceDecisionV1:
        if self.canonical_batch_run_id == self.corroborating_batch_run_id:
            raise ValueError("canonical and corroborating batches must be independent")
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
        if self.byte_identical_partition_count != self.source_partition_count:
            raise ValueError("every source partition must be byte-identical")
        return self

    @computed_field  # type: ignore[prop-decorator]
    @property
    def decision_contract_sha256(self) -> str:
        document = self.model_dump(
            mode="json",
            exclude={"decision_contract_sha256"},
            exclude_computed_fields=True,
        )
        encoded = json.dumps(document, sort_keys=True, separators=(",", ":"))
        return hashlib.sha256(encoded.encode("utf-8")).hexdigest()


def _load_json(path: Path, label: str) -> dict[str, Any]:
    try:
        value = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeError, json.JSONDecodeError) as exc:
        raise DukascopyCanonicalSelectionInputError(
            f"invalid {label} {path}: {exc}"
        ) from exc
    if not isinstance(value, dict):
        raise DukascopyCanonicalSelectionInputError(
            f"invalid {label} {path}: expected object"
        )
    return value


def build_dukascopy_canonical_source_decision(
    comparison_report_path: Path,
    lineage_plan_path: Path,
) -> DukascopyCanonicalSourceDecisionV1:
    """Select the lineage-bound batch only after a perfect independent comparison."""

    comparison = _load_json(comparison_report_path, "comparison report")
    try:
        lineage = DukascopyDerivedLineagePlanV1.model_validate_json(
            lineage_plan_path.read_text(encoding="utf-8")
        )
    except (OSError, UnicodeError, ValidationError) as exc:
        raise DukascopyCanonicalSelectionInputError(
            f"invalid lineage plan {lineage_plan_path}: {exc}"
        ) from exc

    def require(condition: bool, message: str) -> None:
        if not condition:
            raise DukascopyCanonicalSelectionInputError(message)

    left = comparison.get("left_batch_run_id")
    right = comparison.get("right_batch_run_id")
    require(comparison.get("comparison_passed") is True, "comparison did not pass")
    require(
        comparison.get("revision_gate_passed") is True, "revision gate did not pass"
    )
    require(
        comparison.get("revision_status") == "BYTE_IDENTICAL",
        "payloads are not byte-identical",
    )
    require(comparison.get("findings") == [], "comparison contains findings")
    require(
        left == str(lineage.source_batch_run_id),
        "lineage is not bound to the left batch",
    )
    require(
        isinstance(right, str) and right != left,
        "corroborating batch is not independent",
    )
    require(
        comparison.get("byte_identical_partitions") == EXPECTED_SOURCE_PARTITIONS,
        "not every source partition is byte-identical",
    )
    require(
        comparison.get("semantically_identical_partitions") == 0,
        "serialization changed",
    )
    require(
        comparison.get("revised_partitions") == 0, "historical revisions were detected"
    )
    partitions = comparison.get("partitions")
    if not isinstance(partitions, list):
        raise DukascopyCanonicalSelectionInputError(
            "comparison partition evidence is missing"
        )
    require(
        len(partitions) == EXPECTED_SOURCE_PARTITIONS,
        "comparison partition count changed",
    )
    require(
        all(
            isinstance(item, dict)
            and item.get("partition_index") == index
            and item.get("revision_status") == "BYTE_IDENTICAL"
            and item.get("revised_key_rows") == 0
            and item.get("left_only_key_rows") == 0
            and item.get("right_only_key_rows") == 0
            and item.get("callback_sequence_mismatch_rows") == 0
            for index, item in enumerate(partitions)
        ),
        "partition-level comparison is not perfectly byte-identical",
    )
    try:
        canonical_id = UUID(left)
        corroborating_id = UUID(right)
    except (TypeError, ValueError) as exc:
        raise DukascopyCanonicalSelectionInputError(
            "comparison run IDs are invalid"
        ) from exc
    return DukascopyCanonicalSourceDecisionV1(
        canonical_batch_run_id=canonical_id,
        corroborating_batch_run_id=corroborating_id,
        byte_identical_partition_count=EXPECTED_SOURCE_PARTITIONS,
        source_partition_count=lineage.source_partition_count,
        included_partition_count=lineage.included_partition_count,
        sealed_holdout_partition_count=lineage.sealed_holdout_partition_count,
        comparison_report_sha256=sha256_file(comparison_report_path),
        lineage_plan_sha256=sha256_file(lineage_plan_path),
        lineage_contract_sha256=lineage.lineage_contract_sha256,
    )


def canonical_decision_bytes(decision: DukascopyCanonicalSourceDecisionV1) -> bytes:
    """Serialize decision evidence identically on every operating system."""

    return (decision.model_dump_json(indent=2) + "\n").encode("utf-8")


def verify_dukascopy_canonical_source_decision(
    path: Path, expected: DukascopyCanonicalSourceDecisionV1
) -> tuple[Literal["CANONICAL_LF", "LEGACY_WINDOWS_CRLF_EQUIVALENT"], str]:
    """Verify existing decision bytes without rewriting create-once evidence."""

    try:
        actual = path.read_bytes()
    except OSError as exc:
        raise DukascopyCanonicalSelectionInputError(
            f"cannot read decision {path}: {exc}"
        ) from exc
    canonical = canonical_decision_bytes(expected)
    if actual == canonical:
        serialization = "CANONICAL_LF"
    elif actual == canonical.replace(b"\n", b"\r\n"):
        serialization = "LEGACY_WINDOWS_CRLF_EQUIVALENT"
    else:
        raise DukascopyCanonicalSelectionInputError(
            "existing decision is not the exact canonical LF or legacy Windows CRLF representation"
        )
    return serialization, hashlib.sha256(actual).hexdigest()


def write_dukascopy_canonical_source_decision(
    path: Path, decision: DukascopyCanonicalSourceDecisionV1
) -> str:
    """Create platform-independent canonical bytes once; never overwrite evidence."""

    path.parent.mkdir(parents=True, exist_ok=True)
    try:
        with path.open("xb") as stream:
            stream.write(canonical_decision_bytes(decision))
    except OSError as exc:
        raise DukascopyCanonicalSelectionInputError(
            f"cannot create decision {path}: {exc}"
        ) from exc
    return sha256_file(path)
