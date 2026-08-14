"""Synthetic and adversarial tests for the metadata-only final readiness gate."""

from __future__ import annotations

import argparse
import ast
import builtins
import gzip
import hashlib
import importlib.util
import inspect
import io
import json
import os
import subprocess
import sys
from collections.abc import Callable
from contextlib import contextmanager
from dataclasses import dataclass, replace
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from pathlib import Path
from types import ModuleType, SimpleNamespace
from typing import Any

import pytest
from pydantic import ValidationError

import kairos.research.dukascopy_readiness as readiness
from kairos.data.dukascopy_derived import (
    APPROVED_FROM_UTC,
    APPROVED_TO_EXCLUSIVE_UTC,
    DEVELOPMENT_TO_EXCLUSIVE_UTC,
    EXPECTED_HOLDOUT_PARTITIONS,
    EXPECTED_INCLUDED_PARTITIONS,
    EXPECTED_SOURCE_PARTITIONS,
    HOLDOUT_FROM_UTC,
    DukascopyDerivedPartitionAction,
    DukascopyPartitionResearchRole,
    DukascopyQuarantineTransformV1,
)
from kairos.data.dukascopy_holdout import (
    DukascopyHoldoutCommitmentPinsV1,
    DukascopySealedHoldoutCommitmentV1,
    DukascopySealedHoldoutPartitionV1,
)
from kairos.data.dukascopy_materialized import (
    CANONICAL_BATCH_RUN_ID,
    CANONICAL_DERIVED_CALLBACK_COUNT,
    CANONICAL_INCLUDED_SOURCE_CALLBACK_COUNT,
    CANONICAL_QUARANTINE_FROM_UTC,
    CANONICAL_QUARANTINE_PARTITION_ID,
    CANONICAL_QUARANTINE_TO_EXCLUSIVE_UTC,
    CANONICAL_QUARANTINED_ROW_COUNT,
    CANONICAL_SOURCE_BATCH_CALLBACK_COUNT,
    CORROBORATING_BATCH_RUN_ID,
    DukascopyMaterializedDatasetManifestV1,
    DukascopyMaterializedDatasetValidationReportV1,
    DukascopyMaterializedPartitionV1,
)
from kairos.research.contracts import HoldoutStatus
from kairos.research.dukascopy_readiness import (
    EVIDENCE_REPOSITORY_COMMIT,
    EXPECTED_REGIME_WARNINGS,
    HOLDOUT_SEALED_AT,
    MATERIALIZATION_REPOSITORY_COMMIT,
    READINESS_BLOCKER,
    DukascopyResearchReadinessAttestationV1,
    DukascopyResearchReadinessError,
    DukascopyResearchReadinessPinsV1,
    DukascopyResearchReadinessPreflightV1,
    DukascopyResearchReadinessResult,
    _attest_dukascopy_research_readiness_with_pins,
    _preflight_dukascopy_research_readiness_with_pins,
)
from kairos.research.regime_coverage import (
    FROZEN_REGIME_COVERAGE_POLICY_FILE_SHA256,
    FROZEN_REGIME_COVERAGE_POLICY_SHA256,
    DukascopyRegimeCoverageReportV1,
    IncompleteRegimeObservationV1,
    RegimeCoverageInputError,
    RegimeDailyClassificationV1,
    RegimeDailyObservationV1,
    RegimeThresholdsV1,
)

ATTESTED_AT = datetime(2026, 8, 12, 9, 30, tzinfo=UTC)
HEX_A = "a" * 64
HEX_B = "b" * 64
HEX_C = "c" * 64
HEX_D = "d" * 64


def _digest(value: str | bytes) -> str:
    payload = value.encode("utf-8") if isinstance(value, str) else value
    return hashlib.sha256(payload).hexdigest()


def _document_sha256(document: object) -> str:
    encoded = json.dumps(document, sort_keys=True, separators=(",", ":"), default=str)
    return hashlib.sha256(encoded.encode("utf-8")).hexdigest()


def _git(repository: Path, *arguments: str) -> str:
    completed = subprocess.run(
        ["git", "-C", str(repository), *arguments],
        check=True,
        capture_output=True,
        text=True,
        encoding="utf-8",
    )
    return completed.stdout.strip()


def _load_script(name: str) -> ModuleType:
    path = Path(__file__).parents[1] / "scripts" / name
    spec = importlib.util.spec_from_file_location(f"test_{path.stem}", path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _write_contract(path: Path, contract: Any) -> str:
    payload = readiness._render_contract(contract)
    path.write_bytes(payload)
    return _digest(payload)


def _allocate(total: int, count: int) -> tuple[int, ...]:
    quotient, remainder = divmod(total, count)
    return tuple(quotient + (index < remainder) for index in range(count))


def _manifest() -> DukascopyMaterializedDatasetManifestV1:
    derived_counts = _allocate(CANONICAL_DERIVED_CALLBACK_COUNT, EXPECTED_INCLUDED_PARTITIONS)
    partitions: list[DukascopyMaterializedPartitionV1] = []
    for index, derived_count in enumerate(derived_counts):
        from_utc = APPROVED_FROM_UTC + timedelta(days=7 * index)
        to_utc = from_utc + timedelta(days=7)
        partition_id = f"p{index:05d}_{from_utc:%Y%m%d}_{to_utc:%Y%m%d}"
        source_hash = _digest(f"source-{index}")
        quarantined = index == 509
        partitions.append(
            DukascopyMaterializedPartitionV1(
                partition_index=index,
                partition_id=partition_id,
                requested_from_utc=from_utc,
                requested_to_exclusive_utc=to_utc,
                research_role=(
                    DukascopyPartitionResearchRole.DEVELOPMENT
                    if to_utc <= DEVELOPMENT_TO_EXCLUSIVE_UTC
                    else DukascopyPartitionResearchRole.PRE_HOLDOUT_VALIDATION
                ),
                action=(
                    DukascopyDerivedPartitionAction.EXCLUDE_HALF_OPEN_INTERVAL
                    if quarantined
                    else DukascopyDerivedPartitionAction.PASS_THROUGH
                ),
                ticks_path=f"partitions/{partition_id}/ticks.csv.gz",
                ticks_size_bytes=1000 + index,
                ticks_sha256=_digest("derived-quarantine") if quarantined else source_hash,
                source_ticks_sha256=source_hash,
                source_manifest_sha256=_digest(f"source-manifest-{index}"),
                source_callback_count=(
                    derived_count + CANONICAL_QUARANTINED_ROW_COUNT
                    if quarantined
                    else derived_count
                ),
                derived_callback_count=derived_count,
            )
        )
    return DukascopyMaterializedDatasetManifestV1(
        canonical_batch_run_id=CANONICAL_BATCH_RUN_ID,
        corroborating_batch_run_id=CORROBORATING_BATCH_RUN_ID,
        canonical_decision_file_sha256=HEX_A,
        canonical_decision_contract_sha256=HEX_B,
        comparison_report_sha256=HEX_C,
        lineage_plan_sha256=HEX_D,
        lineage_contract_sha256=_digest("lineage-contract"),
        source_batch_manifest_sha256=_digest("source-batch"),
        source_plan_file_sha256=_digest("source-plan"),
        approved_from_utc=APPROVED_FROM_UTC,
        holdout_from_utc=HOLDOUT_FROM_UTC,
        approved_to_exclusive_utc=APPROVED_TO_EXCLUSIVE_UTC,
        source_partition_count=EXPECTED_SOURCE_PARTITIONS,
        included_partition_count=EXPECTED_INCLUDED_PARTITIONS,
        sealed_holdout_partition_count=EXPECTED_HOLDOUT_PARTITIONS,
        source_batch_callback_count=CANONICAL_SOURCE_BATCH_CALLBACK_COUNT,
        included_source_callback_count=CANONICAL_INCLUDED_SOURCE_CALLBACK_COUNT,
        derived_callback_count=CANONICAL_DERIVED_CALLBACK_COUNT,
        quarantine_transform=DukascopyQuarantineTransformV1(
            anomaly_id="fixture-anomaly",
            partition_id=CANONICAL_QUARANTINE_PARTITION_ID,
            quarantine_from_utc=CANONICAL_QUARANTINE_FROM_UTC,
            quarantine_to_exclusive_utc=CANONICAL_QUARANTINE_TO_EXCLUSIVE_UTC,
            excluded_row_count=CANONICAL_QUARANTINED_ROW_COUNT,
        ),
        partitions=tuple(partitions),
    )


def _classification() -> RegimeDailyClassificationV1:
    bucket = datetime(2015, 3, 6, tzinfo=UTC)
    observation = RegimeDailyObservationV1(
        bucket_date=bucket.date(),
        bucket_from_utc=bucket,
        bucket_to_exclusive_utc=bucket + timedelta(days=1),
        first_event_time=bucket,
        last_event_time=bucket + timedelta(hours=23),
        source_partition_indices=(8,),
        tick_count=100,
        observed_duration_seconds=Decimal(82_800),
        open_mid=Decimal("1.10"),
        close_mid=Decimal("1.11"),
        high_mid=Decimal("1.12"),
        low_mid=Decimal("1.09"),
        mean_spread_bps=Decimal("1.2"),
        maximum_spread_bps=Decimal("1.5"),
        mean_min_quote_volume=Decimal(1),
        quote_activity=Decimal(100),
        range_bps=Decimal(10),
        absolute_return_bps=Decimal(5),
        trend_efficiency=Decimal("0.5"),
    )
    return RegimeDailyClassificationV1(
        observation=observation,
        causal_history_count=60,
        causal_history_from_date=APPROVED_FROM_UTC.date(),
        causal_history_through_date=bucket.date() - timedelta(days=1),
        thresholds=RegimeThresholdsV1(
            volatility_low_bps=1,
            volatility_high_bps=2,
            spread_low_bps=1,
            spread_high_bps=2,
            activity_low=1,
            activity_high=2,
            efficiency_low=Decimal("0.2"),
            efficiency_high=Decimal("0.8"),
            absolute_return_extreme_bps=10,
        ),
        volatility="NORMAL",
        spread="TYPICAL",
        liquidity_activity="NORMAL",
        trend_range="MIXED",
        stress="ORDINARY",
    )


def _regime_report(
    manifest: DukascopyMaterializedDatasetManifestV1,
    manifest_sha256: str,
    validation_sha256: str,
) -> DukascopyRegimeCoverageReportV1:
    affected_dates = (date(2024, 10, 9), date(2024, 10, 10))
    return DukascopyRegimeCoverageReportV1(
        dataset_manifest_file_sha256=manifest_sha256,
        dataset_contract_sha256=manifest.dataset_contract_sha256,
        validation_report_file_sha256=validation_sha256,
        repository_commit=EVIDENCE_REPOSITORY_COMMIT,
        policy_schema_version="dukascopy_regime_coverage_policy.v1",
        policy_file_sha256=FROZEN_REGIME_COVERAGE_POLICY_FILE_SHA256,
        policy_contract_sha256=FROZEN_REGIME_COVERAGE_POLICY_SHA256,
        reviewed_from_utc=APPROVED_FROM_UTC,
        reviewed_to_exclusive_utc=HOLDOUT_FROM_UTC,
        quarantine_from_utc=CANONICAL_QUARANTINE_FROM_UTC,
        quarantine_to_exclusive_utc=CANONICAL_QUARANTINE_TO_EXCLUSIVE_UTC,
        quarantine_interval_duration_seconds=Decimal(
            str(
                (
                    CANONICAL_QUARANTINE_TO_EXCLUSIVE_UTC - CANONICAL_QUARANTINE_FROM_UTC
                ).total_seconds()
            )
        ),
        quarantine_affected_utc_dates=affected_dates,
        daily_observation_count=3,
        incomplete_observation_count=2,
        eligible_observation_count=1,
        warmup_observation_count=0,
        classified_observation_count=1,
        incomplete_observations=tuple(
            IncompleteRegimeObservationV1(bucket_date=item) for item in affected_dates
        ),
        classifications=(_classification(),),
        regime_summaries=(),
        year_distributions=(),
        transitions=(),
        missing_weekday_dates=(date(2015, 1, 6), date(2015, 1, 7)),
        underrepresented_regimes=(),
        warnings=EXPECTED_REGIME_WARNINGS,
        findings=(),
        coverage_passed=True,
        performance_research_blockers=("SEALED_HOLDOUT_COMMITMENT_REQUIRED",),
    )


def _holdout_partitions() -> tuple[DukascopySealedHoldoutPartitionV1, ...]:
    callback_total = (
        CANONICAL_SOURCE_BATCH_CALLBACK_COUNT - CANONICAL_INCLUDED_SOURCE_CALLBACK_COUNT
    )
    callbacks = _allocate(callback_total, EXPECTED_HOLDOUT_PARTITIONS)
    partitions: list[DukascopySealedHoldoutPartitionV1] = []
    for offset, callback_count in enumerate(callbacks):
        index = EXPECTED_INCLUDED_PARTITIONS + offset
        from_utc = HOLDOUT_FROM_UTC + timedelta(days=7 * offset)
        to_utc = from_utc + timedelta(days=7)
        partition_id = f"p{index:05d}_{from_utc:%Y%m%d}_{to_utc:%Y%m%d}"
        partitions.append(
            DukascopySealedHoldoutPartitionV1(
                partition_index=index,
                partition_id=partition_id,
                requested_from_utc=from_utc,
                requested_to_exclusive_utc=to_utc,
                source_ticks_path=f"partitions/{partition_id}/ticks.csv.gz",
                source_ticks_size_bytes=2000 + offset,
                source_ticks_sha256=_digest(f"holdout-ticks-{index}"),
                source_manifest_path=f"partitions/{partition_id}/partition-manifest.json",
                source_manifest_sha256=_digest(f"holdout-manifest-{index}"),
                source_callback_count=callback_count,
                first_event_time_utc=None,
                last_event_time_utc=None,
            )
        )
    return tuple(partitions)


@dataclass(frozen=True)
class ReadinessFixture:
    repository: Path
    repository_commit: str
    module_path: Path
    dataset_directory: Path
    dataset_manifest_path: Path
    validation_report_path: Path
    regime_report_path: Path
    commitment_path: Path
    destination: Path
    raw_batch: Path
    trap_payload: Path
    manifest: DukascopyMaterializedDatasetManifestV1
    validation: DukascopyMaterializedDatasetValidationReportV1
    regime: DukascopyRegimeCoverageReportV1
    commitment: DukascopySealedHoldoutCommitmentV1
    pins: DukascopyResearchReadinessPinsV1


def _build_fixture(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> ReadinessFixture:
    repository = (tmp_path / "repository").resolve()
    module_path = repository / "src" / "kairos" / "research" / "dukascopy_readiness.py"
    policy_path = repository / "policies" / "dukascopy-regime-coverage-policy-v1.json"
    module_path.parent.mkdir(parents=True)
    policy_path.parent.mkdir(parents=True)
    module_path.write_text("# tracked synthetic readiness module\n", encoding="utf-8")
    dependency_paths = {
        relative: repository / relative
        for relative in (
            "src/kairos/contracts/base.py",
            "src/kairos/contracts/types.py",
            "src/kairos/data/dukascopy_derived.py",
            "src/kairos/data/dukascopy_holdout.py",
            "src/kairos/data/dukascopy_materialized.py",
            "src/kairos/research/contracts.py",
            "src/kairos/research/regime_coverage.py",
        )
    }
    for relative, dependency_path in dependency_paths.items():
        dependency_path.parent.mkdir(parents=True, exist_ok=True)
        dependency_path.write_text(
            f"# tracked synthetic dependency: {relative}\n", encoding="utf-8"
        )
    source_policy = (
        Path(__file__).parents[1] / "policies" / "dukascopy-regime-coverage-policy-v1.json"
    )
    policy_path.write_bytes(source_policy.read_bytes())
    _git(repository, "init", "-q")
    _git(repository, "config", "user.email", "fixture@example.invalid")
    _git(repository, "config", "user.name", "KAIROS readiness fixture")
    _git(repository, "add", ".")
    _git(repository, "commit", "-q", "-m", "fixture")
    repository_commit = _git(repository, "rev-parse", "HEAD")

    dataset_directory = (tmp_path / "canonical-dataset").resolve()
    evidence_directory = (tmp_path / "validation").resolve()
    commitment_directory = (tmp_path / "sealed-holdout").resolve()
    destination_directory = (tmp_path / "readiness").resolve()
    raw_batch = (tmp_path / "raw-batch").resolve()
    dataset_directory.mkdir()
    evidence_directory.mkdir()
    commitment_directory.mkdir()
    destination_directory.mkdir()
    trap_payload = raw_batch / "partitions" / "p00522_20250106_20250113" / "ticks.csv.gz"
    trap_payload.parent.mkdir(parents=True)
    trap_payload.write_bytes(b"SEALED HOLDOUT PAYLOAD MUST NOT BE TOUCHED")

    dataset_manifest_path = dataset_directory / "dataset-manifest.json"
    validation_report_path = evidence_directory / "validation-report.json"
    regime_report_path = evidence_directory / "regime-coverage-report.json"
    commitment_path = commitment_directory / "holdout-commitment.jsonl"
    destination = destination_directory / "research-readiness-attestation.json"

    manifest = _manifest()
    manifest_sha256 = _write_contract(dataset_manifest_path, manifest)
    validation = DukascopyMaterializedDatasetValidationReportV1(
        dataset_manifest_sha256=manifest_sha256,
        dataset_contract_sha256=manifest.dataset_contract_sha256,
        validated_partition_count=EXPECTED_INCLUDED_PARTITIONS,
        validated_callback_count=CANONICAL_DERIVED_CALLBACK_COUNT,
        quarantined_row_count=CANONICAL_QUARANTINED_ROW_COUNT,
        validation_passed=True,
    )
    validation_sha256 = _write_contract(validation_report_path, validation)
    regime = _regime_report(manifest, manifest_sha256, validation_sha256)
    regime_sha256 = _write_contract(regime_report_path, regime)

    holdout_partitions = _holdout_partitions()
    indices = tuple(range(EXPECTED_INCLUDED_PARTITIONS, EXPECTED_SOURCE_PARTITIONS))
    commitment = DukascopySealedHoldoutCommitmentV1(
        sealed_at=HOLDOUT_SEALED_AT,
        commitment_repository_commit=EVIDENCE_REPOSITORY_COMMIT,
        materialization_repository_commit=MATERIALIZATION_REPOSITORY_COMMIT,
        canonical_batch_run_id=CANONICAL_BATCH_RUN_ID,
        canonical_batch_directory=str(raw_batch),
        materialized_dataset_directory=str(dataset_directory),
        validation_report_path=str(validation_report_path),
        source_plan_file_sha256=manifest.source_plan_file_sha256,
        source_batch_manifest_sha256=manifest.source_batch_manifest_sha256,
        materialized_dataset_manifest_sha256=manifest_sha256,
        materialized_dataset_contract_sha256=manifest.dataset_contract_sha256,
        materialized_validation_report_sha256=validation_sha256,
        approved_from_utc=APPROVED_FROM_UTC,
        holdout_from_utc=HOLDOUT_FROM_UTC,
        holdout_to_exclusive_utc=APPROVED_TO_EXCLUSIVE_UTC,
        source_partition_count=EXPECTED_SOURCE_PARTITIONS,
        included_partition_count=EXPECTED_INCLUDED_PARTITIONS,
        sealed_holdout_partition_count=EXPECTED_HOLDOUT_PARTITIONS,
        holdout_partition_indices=indices,
        holdout_indices_sha256=_document_sha256(indices),
        source_batch_callback_count=CANONICAL_SOURCE_BATCH_CALLBACK_COUNT,
        included_source_callback_count=CANONICAL_INCLUDED_SOURCE_CALLBACK_COUNT,
        holdout_source_callback_count=(
            CANONICAL_SOURCE_BATCH_CALLBACK_COUNT - CANONICAL_INCLUDED_SOURCE_CALLBACK_COUNT
        ),
        derived_callback_count=CANONICAL_DERIVED_CALLBACK_COUNT,
        quarantined_row_count=CANONICAL_QUARANTINED_ROW_COUNT,
        partitions=holdout_partitions,
    )
    commitment_payload = readiness._canonical_line(commitment)
    commitment_path.write_bytes(commitment_payload)
    commitment_sha256 = _digest(commitment_payload)

    holdout_pins = DukascopyHoldoutCommitmentPinsV1(
        materialization_repository_commit=MATERIALIZATION_REPOSITORY_COMMIT,
        canonical_batch_run_id=CANONICAL_BATCH_RUN_ID,
        canonical_batch_directory=str(raw_batch),
        materialized_dataset_directory=str(dataset_directory),
        validation_report_path=str(validation_report_path),
        commitment_path=str(commitment_path),
        validation_report_sha256=validation_sha256,
        canonical_decision_file_sha256=manifest.canonical_decision_file_sha256,
        canonical_decision_contract_sha256=manifest.canonical_decision_contract_sha256,
        comparison_report_sha256=manifest.comparison_report_sha256,
        lineage_plan_sha256=manifest.lineage_plan_sha256,
        lineage_contract_sha256=manifest.lineage_contract_sha256,
        source_plan_file_sha256=manifest.source_plan_file_sha256,
        source_batch_manifest_sha256=manifest.source_batch_manifest_sha256,
        source_batch_callback_count=CANONICAL_SOURCE_BATCH_CALLBACK_COUNT,
        included_source_callback_count=CANONICAL_INCLUDED_SOURCE_CALLBACK_COUNT,
        derived_callback_count=CANONICAL_DERIVED_CALLBACK_COUNT,
        quarantined_row_count=CANONICAL_QUARANTINED_ROW_COUNT,
    )
    pins = DukascopyResearchReadinessPinsV1(
        dataset_manifest_path=str(dataset_manifest_path),
        dataset_manifest_file_sha256=manifest_sha256,
        validation_report_path=str(validation_report_path),
        validation_report_file_sha256=validation_sha256,
        regime_report_path=str(regime_report_path),
        regime_report_file_sha256=regime_sha256,
        regime_report_contract_sha256=regime.report_sha256,
        regime_daily_observation_count=regime.daily_observation_count,
        holdout_commitment_path=str(commitment_path),
        holdout_commitment_file_sha256=commitment_sha256,
        holdout_commitment_contract_sha256=commitment.commitment_contract_sha256,
        attestation_path=str(destination),
        holdout_pins=holdout_pins,
    )
    monkeypatch.setattr(readiness, "_running_module_path", lambda: module_path)
    monkeypatch.setattr(
        readiness,
        "_running_dependency_paths",
        lambda: {relative: path for relative, path in dependency_paths.items()},
    )
    return ReadinessFixture(
        repository=repository,
        repository_commit=repository_commit,
        module_path=module_path,
        dataset_directory=dataset_directory,
        dataset_manifest_path=dataset_manifest_path,
        validation_report_path=validation_report_path,
        regime_report_path=regime_report_path,
        commitment_path=commitment_path,
        destination=destination,
        raw_batch=raw_batch,
        trap_payload=trap_payload,
        manifest=manifest,
        validation=validation,
        regime=regime,
        commitment=commitment,
        pins=pins,
    )


@pytest.fixture
def evidence(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> ReadinessFixture:
    return _build_fixture(tmp_path, monkeypatch)


def _preflight(
    fixture: ReadinessFixture,
    *,
    pins: DukascopyResearchReadinessPinsV1 | None = None,
    repository_commit: str | None = None,
) -> DukascopyResearchReadinessPreflightV1:
    return _preflight_dukascopy_research_readiness_with_pins(
        fixture.repository,
        repository_commit or fixture.repository_commit,
        pins=pins or fixture.pins,
    )


def _attest(
    fixture: ReadinessFixture,
    *,
    pins: DukascopyResearchReadinessPinsV1 | None = None,
    repository_commit: str | None = None,
    attested_at: datetime = ATTESTED_AT,
) -> DukascopyResearchReadinessResult:
    return _attest_dukascopy_research_readiness_with_pins(
        fixture.repository,
        repository_commit or fixture.repository_commit,
        attested_at,
        pins=pins or fixture.pins,
    )


def _replace_pin(
    fixture: ReadinessFixture,
    **updates: Any,
) -> DukascopyResearchReadinessPinsV1:
    return fixture.pins.model_copy(update=updates)


def _rewrite_json(path: Path, document: dict[str, Any], *, canonical_line: bool = False) -> str:
    if canonical_line:
        payload = (json.dumps(document, sort_keys=True, separators=(",", ":")) + "\n").encode()
    else:
        payload = (json.dumps(document, indent=2) + "\n").encode()
    path.write_bytes(payload)
    return _digest(payload)


def test_preflight_reconciles_metadata_without_claiming_or_creating_readiness(
    evidence: ReadinessFixture,
) -> None:
    before = {
        path: path.read_bytes()
        for path in (
            evidence.dataset_manifest_path,
            evidence.validation_report_path,
            evidence.regime_report_path,
            evidence.commitment_path,
        )
    }

    report = _preflight(evidence)

    assert report.preflight_passed is True
    assert report.evidence_reconciled is True
    assert report.metadata_evidence_only is True
    assert report.repository_commit == evidence.repository_commit
    assert report.regime_warnings == EXPECTED_REGIME_WARNINGS
    assert report.holdout_status is HoldoutStatus.SEALED
    assert report.source_payload_read is False
    assert report.holdout_payload_read is False
    assert report.destination_absent is True
    assert report.filesystem_changes_performed is False
    assert report.technical_reconciliation_complete is True
    assert report.separate_human_authorization_required is True
    assert report.production_attestation_authorized is False
    assert report.production_attestation_executed is False
    assert report.performance_research_ready is False
    assert report.performance_research_blockers == (READINESS_BLOCKER,)
    assert not evidence.destination.exists()
    assert {path: path.read_bytes() for path in before} == before


def test_writer_creates_exact_narrow_attestation_once_and_returns_same_handle_digest(
    evidence: ReadinessFixture,
) -> None:
    result = _attest(evidence)

    assert result.attestation_file_sha256 == _digest(evidence.destination.read_bytes())
    loaded = DukascopyResearchReadinessAttestationV1.model_validate_json(
        evidence.destination.read_bytes()
    )
    assert loaded == result.attestation
    assert loaded.attestation_repository_commit == evidence.repository_commit
    assert loaded.regime_repository_commit == EVIDENCE_REPOSITORY_COMMIT
    assert loaded.commitment_repository_commit == EVIDENCE_REPOSITORY_COMMIT
    assert loaded.materialization_repository_commit == MATERIALIZATION_REPOSITORY_COMMIT
    assert loaded.canonical_batch_run_id == CANONICAL_BATCH_RUN_ID
    assert loaded.regime_warnings == EXPECTED_REGIME_WARNINGS
    assert loaded.validation_findings == ()
    assert loaded.regime_underrepresented_regimes == ()
    assert loaded.regime_findings == ()
    assert loaded.holdout_status is HoldoutStatus.SEALED
    assert loaded.sealed_holdout_partition_count == 52
    assert loaded.holdout_partition_indices == tuple(range(522, 574))
    assert loaded.holdout_payload_read is False
    assert loaded.holdout_action == "DO_NOT_READ_OR_MATERIALIZE"
    assert loaded.performance_research_ready is True
    assert loaded.performance_research_blockers == ()
    assert loaded.final_holdout_open_authorized is False
    assert loaded.predictive_value_established is False
    assert loaded.profitable_strategy_established is False
    assert loaded.model_promotion_authorized is False
    assert loaded.live_trading_authorized is False
    assert loaded.broker_connectivity_authorized is False
    assert loaded.execution_authorized is False
    assert loaded.capital_deployment_authorized is False
    assert len(loaded.attestation_contract_sha256) == 64
    assert b'"attestation_contract_sha256"' not in evidence.destination.read_bytes()

    original = evidence.destination.read_bytes()
    with pytest.raises(DukascopyResearchReadinessError, match="already exists"):
        _attest(evidence)
    assert evidence.destination.read_bytes() == original


def test_attestation_contract_rejects_scope_boundary_warning_and_claim_drift(
    evidence: ReadinessFixture,
) -> None:
    attestation = _attest(evidence).attestation
    document = attestation.model_dump(mode="json", exclude_computed_fields=True)
    mutations = (
        ({"canonical_batch_run_id": "00000000-0000-0000-0000-000000000000"}, "canonical batch"),
        ({"attested_at": "2026-08-11T12:59:52.420Z"}, "predates"),
        ({"regime_reviewed_from_utc": "2015-01-06T00:00:00Z"}, "regime scope"),
        ({"holdout_from_utc": "2025-01-13T00:00:00Z"}, "holdout boundaries"),
        ({"holdout_partition_indices": list(range(521, 573))}, "522 through 573"),
        ({"regime_warnings": list(EXPECTED_REGIME_WARNINGS[:-1])}, "hid regime warnings"),
        ({"regime_findings": ["fixture"]}, "unresolved evidence finding"),
        ({"closed_prior_blockers": ["WRONG"]}, "exact prior blockers"),
        ({"performance_research_blockers": ["WRONG"]}, "cannot retain"),
        ({"final_holdout_open_authorized": True}, "Input should be False"),
        ({"predictive_value_established": True}, "Input should be False"),
        ({"model_promotion_authorized": True}, "Input should be False"),
        ({"live_trading_authorized": True}, "Input should be False"),
        ({"execution_authorized": True}, "Input should be False"),
    )
    for update, match in mutations:
        with pytest.raises(ValidationError, match=match):
            DukascopyResearchReadinessAttestationV1.model_validate({**document, **update})


def test_frozen_policy_legacy_millisecond_serialization_is_accepted_only_by_hash(
    evidence: ReadinessFixture,
) -> None:
    policy_path = evidence.repository / "policies" / "dukascopy-regime-coverage-policy-v1.json"
    assert b'"2024-10-10T01:00:00.055Z"' in policy_path.read_bytes()
    assert policy_path.read_bytes() != readiness._render_contract(
        readiness.RegimeCoveragePolicyV1()
    )
    assert _preflight(evidence).preflight_passed is True


def test_public_api_has_no_evidence_or_holdout_path_inputs_and_no_payload_reader_calls() -> None:
    assert tuple(
        inspect.signature(readiness.preflight_dukascopy_research_readiness).parameters
    ) == (
        "repository_root",
        "expected_repository_commit",
    )
    assert tuple(inspect.signature(readiness.attest_dukascopy_research_readiness).parameters) == (
        "repository_root",
        "expected_repository_commit",
        "attested_at",
    )
    source = inspect.getsource(readiness)
    tree = ast.parse(source)
    imported_roots = {
        alias.name.split(".", 1)[0]
        for node in ast.walk(tree)
        if isinstance(node, ast.Import)
        for alias in node.names
    }
    called_names = {
        node.func.id
        for node in ast.walk(tree)
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Name)
    }
    assert not ({"csv", "gzip", "pyarrow"} & imported_roots)
    assert (
        not {
            "review_dukascopy_regime_coverage",
            "run_and_write_dukascopy_regime_coverage",
            "validate_dukascopy_materialized_dataset",
            "_read_daily_observations",
            "_recheck_manifested_sources",
            "seal_dukascopy_holdout_commitment",
        }
        & called_names
    )
    assert "ticks.csv.gz" not in source


@pytest.mark.parametrize(
    ("pin_field", "error"),
    [
        ("dataset_manifest_file_sha256", "materialized dataset manifest SHA-256"),
        ("validation_report_file_sha256", "independent validation report SHA-256"),
        ("regime_report_file_sha256", "regime coverage report SHA-256"),
        ("holdout_commitment_file_sha256", "sealed holdout commitment SHA-256"),
        ("regime_policy_file_sha256", "frozen regime policy SHA-256"),
    ],
)
def test_every_reviewed_metadata_hash_mismatch_fails_closed(
    evidence: ReadinessFixture,
    pin_field: str,
    error: str,
) -> None:
    pins = _replace_pin(evidence, **{pin_field: "0" * 64})
    with pytest.raises(DukascopyResearchReadinessError, match=error):
        _preflight(evidence, pins=pins)
    assert not evidence.destination.exists()


def test_validation_must_be_the_exact_clean_pass(
    evidence: ReadinessFixture,
) -> None:
    cases = (
        evidence.validation.model_copy(
            update={"validation_passed": False, "findings": ("fixture finding",)}
        ),
        evidence.validation.model_copy(update={"validated_callback_count": 1}),
        evidence.validation.model_copy(update={"quarantined_row_count": 1}),
        evidence.validation.model_copy(update={"dataset_manifest_sha256": "0" * 64}),
        evidence.validation.model_copy(update={"dataset_contract_sha256": "0" * 64}),
        evidence.validation.model_copy(update={"holdout_payload_read": True}),
        evidence.validation.model_copy(update={"raw_evidence_read": True}),
    )
    for index, candidate in enumerate(cases):
        candidate_path = evidence.validation_report_path.with_name(
            f"validation-candidate-{index}.json"
        )
        candidate_path.write_bytes(readiness._render_contract(candidate))
        candidate_sha = _digest(candidate_path.read_bytes())
        holdout_pins = evidence.pins.holdout_pins.model_copy(
            update={
                "validation_report_path": str(candidate_path),
                "validation_report_sha256": candidate_sha,
            }
        )
        pins = _replace_pin(
            evidence,
            validation_report_path=str(candidate_path),
            validation_report_file_sha256=candidate_sha,
            holdout_pins=holdout_pins,
        )
        with pytest.raises(DukascopyResearchReadinessError):
            _preflight(evidence, pins=pins)


@pytest.mark.parametrize(
    "updates",
    [
        {
            "coverage_passed": False,
            "findings": ("fixture finding",),
            "performance_research_blockers": (
                "REGIME_COVERAGE_REVIEW_REQUIRED",
                "SEALED_HOLDOUT_COMMITMENT_REQUIRED",
            ),
        },
        {
            "coverage_passed": False,
            "underrepresented_regimes": ("VOLATILITY:HIGH:COUNT",),
            "performance_research_blockers": (
                "REGIME_COVERAGE_REVIEW_REQUIRED",
                "SEALED_HOLDOUT_COMMITMENT_REQUIRED",
            ),
        },
        {"warnings": EXPECTED_REGIME_WARNINGS[:-1]},
        {"warnings": tuple(reversed(EXPECTED_REGIME_WARNINGS))},
        {"warnings": (*EXPECTED_REGIME_WARNINGS, "UNREVIEWED_WARNING")},
        {"repository_commit": "0" * 40},
        {"dataset_manifest_file_sha256": "0" * 64},
        {"dataset_contract_sha256": "0" * 64},
        {"validation_report_file_sha256": "0" * 64},
        {"policy_file_sha256": "0" * 64},
        {"policy_contract_sha256": "0" * 64},
        {"daily_observation_count": 4, "eligible_observation_count": 2},
        {"holdout_payload_read": True},
        {"performance_research_ready": True},
        {"performance_research_blockers": ()},
    ],
)
def test_regime_result_must_preserve_every_reviewed_semantic(
    evidence: ReadinessFixture,
    updates: dict[str, Any],
) -> None:
    candidate = evidence.regime.model_copy(update=updates)
    candidate_sha = _write_contract(evidence.regime_report_path, candidate)
    pins = _replace_pin(
        evidence,
        regime_report_file_sha256=candidate_sha,
        regime_report_contract_sha256=candidate.report_sha256,
        regime_daily_observation_count=candidate.daily_observation_count,
    )
    with pytest.raises(DukascopyResearchReadinessError):
        _preflight(evidence, pins=pins)
    assert not evidence.destination.exists()


def test_regime_and_commitment_contract_hash_pins_are_independently_required(
    evidence: ReadinessFixture,
) -> None:
    with pytest.raises(DukascopyResearchReadinessError, match="regime coverage evidence"):
        _preflight(
            evidence,
            pins=_replace_pin(evidence, regime_report_contract_sha256="0" * 64),
        )
    with pytest.raises(DukascopyResearchReadinessError, match="sealed holdout evidence"):
        _preflight(
            evidence,
            pins=_replace_pin(evidence, holdout_commitment_contract_sha256="0" * 64),
        )


@pytest.mark.parametrize(
    ("mutation", "value"),
    [
        ("status", "OPENED"),
        ("sealed_holdout_partition_count", 51),
        ("holdout_partition_indices", list(range(522, 573))),
        ("holdout_from_utc", "2025-01-13T00:00:00Z"),
        ("holdout_to_exclusive_utc", "2026-01-12T00:00:00Z"),
        ("holdout_payload_read", True),
        ("source_payload_read", True),
        ("commitment_repository_commit", "0" * 40),
        ("materialization_repository_commit", "0" * 40),
        ("canonical_batch_run_id", "00000000-0000-0000-0000-000000000000"),
        ("sealed_at", "2026-08-11T12:59:53Z"),
        ("materialized_dataset_manifest_sha256", "0" * 64),
        ("materialized_dataset_contract_sha256", "0" * 64),
        ("materialized_validation_report_sha256", "0" * 64),
        ("holdout_action", "READ"),
        ("performance_research_ready", True),
    ],
)
def test_commitment_must_remain_the_exact_reviewed_sealed_record(
    evidence: ReadinessFixture,
    mutation: str,
    value: Any,
) -> None:
    document = evidence.commitment.model_dump(mode="json", exclude_computed_fields=True)
    document[mutation] = value
    candidate_sha = _rewrite_json(evidence.commitment_path, document, canonical_line=True)
    pins = _replace_pin(evidence, holdout_commitment_file_sha256=candidate_sha)
    with pytest.raises(DukascopyResearchReadinessError):
        _preflight(evidence, pins=pins)
    assert not evidence.destination.exists()


def test_commitment_rejects_wrong_interior_partition_boundary_and_appended_open_record(
    evidence: ReadinessFixture,
) -> None:
    document = evidence.commitment.model_dump(mode="json", exclude_computed_fields=True)
    partition = document["partitions"][1]
    partition.update(
        partition_id="p00523_20250114_20250121",
        requested_from_utc="2025-01-14T00:00:00Z",
        requested_to_exclusive_utc="2025-01-21T00:00:00Z",
        source_ticks_path="partitions/p00523_20250114_20250121/ticks.csv.gz",
        source_manifest_path=("partitions/p00523_20250114_20250121/partition-manifest.json"),
    )
    candidate_sha = _rewrite_json(evidence.commitment_path, document, canonical_line=True)
    with pytest.raises(DukascopyResearchReadinessError):
        _preflight(
            evidence,
            pins=_replace_pin(evidence, holdout_commitment_file_sha256=candidate_sha),
        )

    evidence.commitment_path.write_bytes(
        readiness._canonical_line(evidence.commitment) + b'{"status":"OPENED"}\n'
    )
    with pytest.raises(DukascopyResearchReadinessError, match="exactly one metadata record"):
        _preflight(
            evidence,
            pins=_replace_pin(
                evidence,
                holdout_commitment_file_sha256=_digest(evidence.commitment_path.read_bytes()),
            ),
        )


def test_modified_manifest_and_noncanonical_or_invalid_metadata_fail_closed(
    evidence: ReadinessFixture,
) -> None:
    evidence.dataset_manifest_path.write_bytes(evidence.dataset_manifest_path.read_bytes() + b" ")
    with pytest.raises(DukascopyResearchReadinessError, match="manifest SHA-256"):
        _preflight(evidence)


@pytest.mark.parametrize(
    "artifact",
    ["dataset_manifest_path", "validation_report_path", "regime_report_path", "commitment_path"],
)
def test_missing_metadata_artifact_fails_closed(
    evidence: ReadinessFixture,
    artifact: str,
) -> None:
    path = getattr(evidence, artifact)
    path.unlink()
    with pytest.raises(DukascopyResearchReadinessError, match="missing"):
        _preflight(evidence)
    assert not evidence.destination.exists()


def test_production_pins_match_the_reviewed_handoff_exactly() -> None:
    pins = DukascopyResearchReadinessPinsV1()

    assert pins.evidence_repository_commit == "a6bb2cb45b2ce3f631652d599b46ad04a86341c7"
    assert pins.materialization_repository_commit == ("fa4f7b3e79ea9833bd2429cfa08acb9f3f364ed5")
    assert pins.dataset_manifest_file_sha256 == (
        "49d97aa67842d7c65fc16d2c0bbfc4e05245d656055ec9ec525021e7a7ddd90b"
    )
    assert pins.validation_report_file_sha256 == (
        "ebf217d4a6d5154022a5e5b7616c6f2de9887121a4dc85dd402d728ce7cc13aa"
    )
    assert pins.regime_report_file_sha256 == (
        "c61e9efa3842cbc72b22f5f31864733353a61e75adfcb75971f69c4b5d975a16"
    )
    assert pins.regime_report_contract_sha256 == (
        "7e6267d5ca73d27c168b1496089b2f1633f12c14a294da181a4fb33159e3302f"
    )
    assert pins.holdout_commitment_file_sha256 == (
        "16229b6e423ce0bef374d0ff41a1b25e44db1d7bceb969bf7ee26990d7e247e0"
    )
    assert pins.holdout_commitment_contract_sha256 == (
        "361c74f01e5577f0851b94b4d1882c05446960c068d87c8b7ede12595ad81b85"
    )
    assert pins.regime_daily_observation_count == 3_128
    assert pins.holdout_sealed_at == HOLDOUT_SEALED_AT


def test_metadata_must_be_valid_bounded_and_canonical_even_with_a_matching_pin(
    evidence: ReadinessFixture,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    original = evidence.validation_report_path.read_bytes()
    document = json.loads(original)
    noncanonical = json.dumps(document, sort_keys=False, separators=(",", ":")).encode()
    evidence.validation_report_path.write_bytes(noncanonical)
    with pytest.raises(DukascopyResearchReadinessError, match="bytes are not canonical"):
        _preflight(
            evidence,
            pins=_replace_pin(
                evidence,
                validation_report_file_sha256=_digest(noncanonical),
            ),
        )

    malformed = b'{"not":"valid"'
    evidence.validation_report_path.write_bytes(malformed)
    with pytest.raises(DukascopyResearchReadinessError, match="invalid independent validation"):
        _preflight(
            evidence,
            pins=_replace_pin(
                evidence,
                validation_report_file_sha256=_digest(malformed),
            ),
        )

    evidence.validation_report_path.write_bytes(original)
    monkeypatch.setattr(readiness, "MAX_METADATA_FILE_BYTES", 1)
    with pytest.raises(DukascopyResearchReadinessError, match="bounded metadata size"):
        _preflight(evidence)


def test_repository_commit_cleanliness_and_loaded_code_are_fail_closed(
    evidence: ReadinessFixture,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    with pytest.raises(DukascopyResearchReadinessError, match="40 lowercase hex"):
        _preflight(evidence, repository_commit="A" * 40)
    with pytest.raises(DukascopyResearchReadinessError, match="HEAD differs"):
        _preflight(evidence, repository_commit="0" * 40)

    outside = evidence.repository.parent / "redirected-readiness.py"
    outside.write_text("# redirected\n", encoding="utf-8")
    with monkeypatch.context() as patcher:
        patcher.setattr(readiness, "_running_module_path", lambda: outside)
        with pytest.raises(
            DukascopyResearchReadinessError, match="outside the requested repository"
        ):
            _preflight(evidence)

    dependency = evidence.repository.parent / "redirected-holdout.py"
    dependency.write_text("# redirected\n", encoding="utf-8")
    with monkeypatch.context() as patcher:
        paths = readiness._running_dependency_paths()
        paths["src/kairos/data/dukascopy_holdout.py"] = dependency
        patcher.setattr(readiness, "_running_dependency_paths", lambda: paths)
        with pytest.raises(
            DukascopyResearchReadinessError,
            match="running readiness dependency is outside",
        ):
            _preflight(evidence)

    (evidence.repository / "untracked.txt").write_text("dirty\n", encoding="utf-8")
    with pytest.raises(DukascopyResearchReadinessError, match="repository must be clean"):
        _preflight(evidence)


def test_repository_rejects_hidden_index_flags(evidence: ReadinessFixture) -> None:
    relative = "src/kairos/research/dukascopy_readiness.py"
    _git(evidence.repository, "update-index", "--assume-unchanged", relative)

    with pytest.raises(
        DukascopyResearchReadinessError,
        match="assume-unchanged or skip-worktree",
    ):
        _preflight(evidence)


def test_running_dependency_without_a_loaded_file_is_rejected(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    module_name = DukascopySealedHoldoutCommitmentV1.__module__
    module = sys.modules[module_name]
    with monkeypatch.context() as patcher:
        patcher.setattr(module, "__file__", None)
        with pytest.raises(DukascopyResearchReadinessError, match="cannot bind loaded"):
            readiness._running_dependency_paths()


def test_git_subprocess_is_sanitized_and_errors_are_wrapped(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("gIt_DiR", "hostile")
    captured: dict[str, Any] = {}

    def successful_run(*args: Any, **kwargs: Any) -> subprocess.CompletedProcess[str]:
        captured.update(kwargs)
        return subprocess.CompletedProcess(args=args, returncode=0, stdout="ok\r\n", stderr="")

    monkeypatch.setattr(readiness.subprocess, "run", successful_run)
    assert readiness._git(Path("C:/synthetic-repository"), "status") == "ok"
    environment = captured["env"]
    assert environment["GIT_OPTIONAL_LOCKS"] == "0"
    assert "gIt_DiR" not in environment

    monkeypatch.setattr(
        readiness.subprocess,
        "run",
        lambda *args, **kwargs: subprocess.CompletedProcess(
            args=args,
            returncode=1,
            stdout="",
            stderr="synthetic git failure\n",
        ),
    )
    with pytest.raises(DukascopyResearchReadinessError, match="synthetic git failure"):
        readiness._git(Path("C:/synthetic-repository"), "status")

    def failed_spawn(*args: Any, **kwargs: Any) -> subprocess.CompletedProcess[str]:
        raise OSError("git unavailable")

    monkeypatch.setattr(readiness.subprocess, "run", failed_spawn)
    with pytest.raises(DukascopyResearchReadinessError, match="git unavailable"):
        readiness._git(Path("C:/synthetic-repository"), "status")


def test_destination_overlap_missing_parent_and_existing_path_fail_closed(
    evidence: ReadinessFixture,
) -> None:
    for destination in (
        evidence.repository / "research-readiness-attestation.json",
        evidence.dataset_directory / "research-readiness-attestation.json",
    ):
        with pytest.raises(DukascopyResearchReadinessError, match="destination overlaps"):
            _preflight(
                evidence,
                pins=_replace_pin(evidence, attestation_path=str(destination)),
            )

    missing_parent = evidence.repository.parent / "missing" / evidence.destination.name
    with pytest.raises(DukascopyResearchReadinessError, match="missing"):
        _preflight(
            evidence,
            pins=_replace_pin(evidence, attestation_path=str(missing_parent)),
        )

    evidence.destination.write_bytes(b"preserve existing record")
    with pytest.raises(DukascopyResearchReadinessError, match="already exists"):
        _preflight(evidence)
    assert evidence.destination.read_bytes() == b"preserve existing record"


def test_evidence_symlink_or_junction_component_is_rejected(
    evidence: ReadinessFixture,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    linked_directory = evidence.repository.parent / "linked-evidence"
    try:
        linked_directory.symlink_to(evidence.regime_report_path.parent, target_is_directory=True)
    except OSError:
        linked_directory.mkdir()
        (linked_directory / evidence.regime_report_path.name).write_bytes(
            evidence.regime_report_path.read_bytes()
        )
        original_is_junction = Path.is_junction

        def simulated_junction(path: Path) -> bool:
            return path == linked_directory or original_is_junction(path)

        monkeypatch.setattr(Path, "is_junction", simulated_junction)
    linked_report = linked_directory / evidence.regime_report_path.name

    with pytest.raises(DukascopyResearchReadinessError, match="symbolic link or junction"):
        _preflight(
            evidence,
            pins=_replace_pin(evidence, regime_report_path=str(linked_report)),
        )


def test_runtime_access_is_limited_to_five_metadata_files_and_never_holdout_payload(
    evidence: ReadinessFixture,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    trap_before = evidence.trap_payload.read_bytes()
    original_path_open = Path.open
    raw_root = os.path.normcase(os.path.abspath(evidence.raw_batch))
    anchored_reads: list[Path] = []
    original_anchored_open = readiness._open_anchored_dataset_payload

    def deny_holdout(value: object) -> None:
        if isinstance(value, int):
            return
        rendered = os.path.normcase(os.path.abspath(os.fsdecode(os.fspath(value))))
        if (
            rendered == raw_root
            or rendered.startswith(raw_root + os.sep)
            or os.path.basename(rendered).lower() in {"ticks.csv.gz", "partition-manifest.json"}
        ):
            raise AssertionError(f"sealed holdout payload path was touched: {rendered}")

    def guarded_anchored_open(lock: Any, relative: str) -> Any:
        candidate = lock.root / relative
        deny_holdout(candidate)
        anchored_reads.append(candidate)
        return original_anchored_open(lock, relative)

    monkeypatch.setattr(readiness, "_open_anchored_dataset_payload", guarded_anchored_open)

    for method_name in ("open", "read_bytes", "stat", "resolve", "exists", "is_file", "is_dir"):
        original = getattr(Path, method_name)

        def guarded_path_method(
            self: Path,
            *args: Any,
            _original: Callable[..., Any] = original,
            **kwargs: Any,
        ) -> Any:
            deny_holdout(self)
            return _original(self, *args, **kwargs)

        monkeypatch.setattr(Path, method_name, guarded_path_method)

    def forbidden_enumeration(*args: Any, **kwargs: Any) -> Any:
        raise AssertionError("readiness gate attempted filesystem enumeration")

    monkeypatch.setattr(Path, "glob", forbidden_enumeration)
    monkeypatch.setattr(Path, "rglob", forbidden_enumeration)
    monkeypatch.setattr(Path, "iterdir", forbidden_enumeration)
    monkeypatch.setattr(os, "scandir", forbidden_enumeration)
    monkeypatch.setattr(os, "walk", forbidden_enumeration)

    original_builtin_open = builtins.open

    def guarded_builtin_open(file: Any, *args: Any, **kwargs: Any) -> Any:
        deny_holdout(file)
        return original_builtin_open(file, *args, **kwargs)

    monkeypatch.setattr(builtins, "open", guarded_builtin_open)
    monkeypatch.setattr(gzip, "open", forbidden_enumeration)

    original_os_open = os.open

    def guarded_os_open(
        path: Any,
        flags: int,
        mode: int = 0o777,
        *,
        dir_fd: int | None = None,
    ) -> int:
        deny_holdout(path)
        return original_os_open(path, flags, mode, dir_fd=dir_fd)

    monkeypatch.setattr(os, "open", guarded_os_open)

    for function_name in ("stat", "lstat"):
        original = getattr(os, function_name)

        def guarded_os_stat(
            path: Any,
            *args: Any,
            _original: Callable[..., Any] = original,
            **kwargs: Any,
        ) -> Any:
            deny_holdout(path)
            return _original(path, *args, **kwargs)

        monkeypatch.setattr(os, function_name, guarded_os_stat)

    for function_name in ("exists", "lexists", "isfile", "getsize"):
        original = getattr(os.path, function_name)

        def guarded_os_path_query(
            path: Any,
            *args: Any,
            _original: Callable[..., Any] = original,
            **kwargs: Any,
        ) -> Any:
            deny_holdout(path)
            return _original(path, *args, **kwargs)

        monkeypatch.setattr(os.path, function_name, guarded_os_path_query)

    assert _preflight(evidence).preflight_passed is True
    assert _attest(evidence).attestation.performance_research_ready is True

    expected_metadata = {
        evidence.repository / "policies" / "dukascopy-regime-coverage-policy-v1.json",
        evidence.dataset_manifest_path,
        evidence.validation_report_path,
        evidence.regime_report_path,
        evidence.commitment_path,
    }
    assert set(anchored_reads) == expected_metadata
    with original_path_open(evidence.trap_payload, "rb") as stream:
        assert stream.read() == trap_before


@pytest.mark.parametrize("mutation", ["metadata", "repository"])
def test_final_prepublication_callback_detects_last_moment_mutation(
    evidence: ReadinessFixture,
    monkeypatch: pytest.MonkeyPatch,
    mutation: str,
) -> None:
    original_write = readiness._write_report_under_lock

    def mutate_then_write(
        destination: Path,
        payload: bytes,
        lock: Any,
        *,
        before_create: Callable[[], None] | None = None,
        after_persist: Callable[[], None] | None = None,
    ) -> tuple[str, Any]:
        if mutation == "metadata":
            original = evidence.dataset_manifest_path.read_bytes()
            evidence.dataset_manifest_path.write_bytes(original[:-1] + b" ")
        else:
            (evidence.repository / "late-untracked.txt").write_text("dirty\n", encoding="utf-8")
        return original_write(
            destination,
            payload,
            lock,
            before_create=before_create,
            after_persist=after_persist,
        )

    monkeypatch.setattr(readiness, "_write_report_under_lock", mutate_then_write)
    expected = "changed during readiness reconciliation|repository must be clean"
    with pytest.raises(DukascopyResearchReadinessError, match=expected):
        _attest(evidence)
    assert not evidence.destination.exists()


@pytest.mark.parametrize("mutation", ["metadata", "repository"])
def test_postpersist_recheck_detects_mutation_and_preserves_created_record(
    evidence: ReadinessFixture,
    monkeypatch: pytest.MonkeyPatch,
    mutation: str,
) -> None:
    original_write = readiness._write_report_under_lock

    def mutate_after_persist_then_write(
        destination: Path,
        payload: bytes,
        lock: Any,
        *,
        before_create: Callable[[], None] | None = None,
        after_persist: Callable[[], None] | None = None,
    ) -> tuple[str, Any]:
        def mutate_then_recheck() -> None:
            if mutation == "metadata":
                original = evidence.commitment_path.read_bytes()
                evidence.commitment_path.write_bytes(original[:-1] + b" ")
            else:
                (evidence.repository / "postpersist-untracked.txt").write_text(
                    "dirty\n",
                    encoding="utf-8",
                )
            assert after_persist is not None
            after_persist()

        return original_write(
            destination,
            payload,
            lock,
            before_create=before_create,
            after_persist=mutate_then_recheck,
        )

    monkeypatch.setattr(
        readiness,
        "_write_report_under_lock",
        mutate_after_persist_then_write,
    )
    expected = "changed during readiness reconciliation|repository must be clean"
    with pytest.raises(DukascopyResearchReadinessError, match=expected):
        _attest(evidence)
    assert evidence.destination.exists()
    assert evidence.destination.read_bytes().startswith(b"{")


@pytest.mark.parametrize("mutation", ["metadata", "repository"])
def test_render_time_mutation_is_caught_before_publication(
    evidence: ReadinessFixture,
    monkeypatch: pytest.MonkeyPatch,
    mutation: str,
) -> None:
    original_render = readiness._render_contract
    mutated = False

    def render_and_mutate(contract: Any) -> bytes:
        nonlocal mutated
        payload = original_render(contract)
        if isinstance(contract, DukascopyResearchReadinessAttestationV1) and not mutated:
            mutated = True
            if mutation == "metadata":
                original = evidence.regime_report_path.read_bytes()
                evidence.regime_report_path.write_bytes(original[:-1] + b" ")
            else:
                (evidence.repository / "render-untracked.txt").write_text(
                    "dirty\n",
                    encoding="utf-8",
                )
        return payload

    monkeypatch.setattr(readiness, "_render_contract", render_and_mutate)
    expected = "changed during readiness reconciliation|repository must be clean"
    with pytest.raises(DukascopyResearchReadinessError, match=expected):
        _attest(evidence)
    assert mutated is True
    assert not evidence.destination.exists()


def test_writer_rejects_bad_timestamps_and_wraps_lock_failure(
    evidence: ReadinessFixture,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    for invalid in (
        datetime(2026, 8, 12, 9, 30),
        datetime.fromisoformat("2026-08-12T10:30:00+01:00"),
    ):
        with pytest.raises(DukascopyResearchReadinessError, match="explicit UTC offset"):
            _attest(evidence, attested_at=invalid)

    with pytest.raises(DukascopyResearchReadinessError, match="invalid readiness attestation"):
        _attest(evidence, attested_at=HOLDOUT_SEALED_AT - timedelta(microseconds=1))

    def fail_lock(destination: Path) -> Any:
        raise RegimeCoverageInputError("synthetic lock failure")

    monkeypatch.setattr(readiness, "_acquire_report_parent_lock", fail_lock)
    with pytest.raises(
        DukascopyResearchReadinessError, match=r"cannot lock.*synthetic lock failure"
    ):
        _attest(evidence)


def test_public_wrappers_refuse_unapproved_platform_before_any_io(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(readiness.os, "name", "posix")

    with pytest.raises(DukascopyResearchReadinessError, match="Windows-only"):
        readiness.preflight_dukascopy_research_readiness(Path("C:/never-read"), "0" * 40)
    with pytest.raises(DukascopyResearchReadinessError, match="Windows-only"):
        readiness.attest_dukascopy_research_readiness(
            Path("C:/never-read"),
            "0" * 40,
            ATTESTED_AT,
        )


def test_cli_timestamp_parser_and_both_command_results(
    evidence: ReadinessFixture,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    preflight_script = _load_script("preflight_dukascopy_research_readiness.py")
    attest_script = _load_script("attest_dukascopy_research_readiness.py")

    assert attest_script._utc_timestamp("2026-08-12T09:30:00Z") == ATTESTED_AT.replace(second=0)
    assert attest_script._utc_timestamp("2026-08-12T09:30:00+00:00") == ATTESTED_AT.replace(
        second=0
    )
    for invalid in ("not-a-time", "2026-08-12T09:30:00", "2026-08-12T10:30:00+01:00"):
        with pytest.raises(argparse.ArgumentTypeError):
            attest_script._utc_timestamp(invalid)

    preflight_report = _preflight(evidence)
    preflight_calls: list[tuple[Path, str]] = []

    def fake_preflight(root: Path, commit: str) -> DukascopyResearchReadinessPreflightV1:
        preflight_calls.append((root, commit))
        return preflight_report

    monkeypatch.setattr(preflight_script, "preflight_dukascopy_research_readiness", fake_preflight)
    assert (
        preflight_script.main(
            [
                "--repository-root",
                str(evidence.repository),
                "--expected-repository-commit",
                evidence.repository_commit,
            ]
        )
        == 0
    )
    preflight_output = json.loads(capsys.readouterr().out)
    assert preflight_output["preflight_passed"] is True
    assert preflight_output["production_attestation_authorized"] is False
    assert preflight_output["production_attestation_executed"] is False
    assert preflight_calls == [(evidence.repository, evidence.repository_commit)]

    result = _attest(evidence)
    attest_calls: list[tuple[Path, str, datetime]] = []

    def fake_attest(
        root: Path, commit: str, timestamp: datetime
    ) -> DukascopyResearchReadinessResult:
        attest_calls.append((root, commit, timestamp))
        return result

    monkeypatch.setattr(attest_script, "attest_dukascopy_research_readiness", fake_attest)
    assert (
        attest_script.main(
            [
                "--repository-root",
                str(evidence.repository),
                "--expected-repository-commit",
                evidence.repository_commit,
                "--attested-at",
                "2026-08-12T09:30:00Z",
            ]
        )
        == 0
    )
    attest_output = json.loads(capsys.readouterr().out)
    assert attest_output["attestation_created"] is True
    assert attest_output["performance_research_ready"] is True
    assert attest_output["holdout_payload_read"] is False
    assert attest_output["final_holdout_open_authorized"] is False
    assert attest_calls == [
        (evidence.repository, evidence.repository_commit, ATTESTED_AT.replace(second=0))
    ]

    def fail(*args: Any, **kwargs: Any) -> Any:
        raise DukascopyResearchReadinessError("synthetic CLI failure")

    monkeypatch.setattr(preflight_script, "preflight_dukascopy_research_readiness", fail)
    assert (
        preflight_script.main(
            [
                "--repository-root",
                str(evidence.repository),
                "--expected-repository-commit",
                evidence.repository_commit,
            ]
        )
        == 2
    )
    assert json.loads(capsys.readouterr().out) == {
        "preflight_passed": False,
        "error": "synthetic CLI failure",
    }


def test_pin_contract_rejects_every_reviewed_identity_drift() -> None:
    base = DukascopyResearchReadinessPinsV1()
    other_batch = CORROBORATING_BATCH_RUN_ID
    nested_materialization = base.holdout_pins.model_copy(
        update={"materialization_repository_commit": "0" * 40}
    )
    nested_batch = base.holdout_pins.model_copy(update={"canonical_batch_run_id": other_batch})
    cases = (
        (
            base.model_copy(update={"evidence_repository_commit": "0" * 40}),
            "evidence repository commit changed",
        ),
        (
            base.model_copy(update={"materialization_repository_commit": "0" * 40}),
            "materialization repository commit changed",
        ),
        (
            base.model_copy(update={"canonical_batch_run_id": other_batch}),
            "canonical batch run changed",
        ),
        (
            base.model_copy(update={"regime_policy_file_sha256": "0" * 64}),
            "policy identity changed",
        ),
        (
            base.model_copy(update={"regime_policy_contract_sha256": "0" * 64}),
            "policy identity changed",
        ),
        (
            base.model_copy(update={"regime_warnings": tuple(reversed(EXPECTED_REGIME_WARNINGS))}),
            "warnings changed",
        ),
        (
            base.model_copy(update={"holdout_sealed_at": HOLDOUT_SEALED_AT + timedelta(seconds=1)}),
            "seal timestamp changed",
        ),
        (
            base.model_copy(update={"holdout_pins": nested_materialization}),
            "materialization commits diverged",
        ),
        (
            base.model_copy(update={"holdout_pins": nested_batch}),
            "canonical runs diverged",
        ),
        (
            base.model_copy(
                update={
                    "holdout_commitment_path": str(base.holdout_commitment_path).replace(
                        "sealed-holdout-", "alternate-sealed-holdout-"
                    )
                }
            ),
            "commitment path differs",
        ),
        (
            base.model_copy(
                update={
                    "validation_report_path": str(base.validation_report_path).replace(
                        "canonical-derived-", "alternate-canonical-derived-"
                    )
                }
            ),
            "validation report path differs",
        ),
        (
            base.model_copy(update={"validation_report_file_sha256": "0" * 64}),
            "validation report hashes diverged",
        ),
        (
            base.model_copy(
                update={
                    "dataset_manifest_path": str(base.dataset_manifest_path).replace(
                        "jforex-canonical", "alternate-canonical"
                    )
                }
            ),
            "manifest path differs",
        ),
        (
            base.model_copy(
                update={
                    "regime_report_path": str(base.regime_report_path).replace(
                        "regime-coverage-report.json", "different-report.json"
                    )
                }
            ),
            "configured readiness filename",
        ),
    )

    for candidate, expected in cases:
        with pytest.raises(ValueError, match=expected):
            candidate.validate_pins()


@pytest.mark.parametrize(
    ("failure", "expected"),
    [
        ("top-level", "Git top-level"),
        ("index", "index flags"),
        ("module", "implementation is not tracked"),
        ("dependency", "dependency is not tracked"),
        ("policy", "policy is not tracked"),
    ],
)
def test_repository_rejects_malformed_or_untracked_bindings(
    evidence: ReadinessFixture,
    monkeypatch: pytest.MonkeyPatch,
    failure: str,
    expected: str,
) -> None:
    original_git = readiness._git

    def altered_git(root: Path, *arguments: str) -> str:
        if failure == "top-level" and arguments == ("rev-parse", "--show-toplevel"):
            return str(root.parent)
        if failure == "index" and arguments == ("ls-files", "-v", "-z"):
            return "malformed-index-entry"
        if failure == "module" and arguments[-1:] == (
            "src/kairos/research/dukascopy_readiness.py",
        ):
            return "wrong"
        if failure == "dependency" and arguments[-1:] == ("src/kairos/contracts/base.py",):
            return "wrong"
        if failure == "policy" and arguments[-1:] == (
            "policies/dukascopy-regime-coverage-policy-v1.json",
        ):
            return "wrong"
        return original_git(root, *arguments)

    monkeypatch.setattr(readiness, "_git", altered_git)
    with pytest.raises(DukascopyResearchReadinessError, match=expected):
        _preflight(evidence)


def test_repository_and_anchored_reader_wrap_all_boundary_errors(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    with pytest.raises(DukascopyResearchReadinessError, match="missing"):
        readiness._verify_repository(tmp_path / "missing", "0" * 40)

    metadata = tmp_path / "metadata.json"
    metadata.write_bytes(b"x")

    with monkeypatch.context() as patcher:

        def fail_anchor(path: Path) -> Any:
            raise RegimeCoverageInputError("synthetic anchor failure")

        patcher.setattr(readiness, "_acquire_dataset_root_lock", fail_anchor)
        with pytest.raises(DukascopyResearchReadinessError, match="cannot anchor"):
            readiness._read_anchored_metadata(metadata, "synthetic metadata")

    state = readiness._FileState(device=1, inode=2, size=2, modified_ns=3)
    lock = object()
    with monkeypatch.context() as patcher:
        patcher.setattr(readiness, "_acquire_dataset_root_lock", lambda path: lock)
        patcher.setattr(readiness, "_close_dataset_root_lock", lambda value: None)

        @contextmanager
        def short_read(value: Any, relative: str) -> Any:
            yield io.BytesIO(b"x"), state

        patcher.setattr(readiness, "_open_anchored_dataset_payload", short_read)
        with pytest.raises(DukascopyResearchReadinessError, match="size changed"):
            readiness._read_anchored_metadata(metadata, "synthetic metadata")

    with monkeypatch.context() as patcher:
        patcher.setattr(readiness, "_acquire_dataset_root_lock", lambda path: lock)
        patcher.setattr(readiness, "_close_dataset_root_lock", lambda value: None)

        @contextmanager
        def fail_read(value: Any, relative: str) -> Any:
            raise RegimeCoverageInputError("synthetic read failure")
            yield

        patcher.setattr(readiness, "_open_anchored_dataset_payload", fail_read)
        with pytest.raises(DukascopyResearchReadinessError, match="cannot read anchored"):
            readiness._read_anchored_metadata(metadata, "synthetic metadata")

    assert readiness._configured_name("/tmp/metadata.json") == "metadata.json"
    assert readiness._running_module_path().name == "dukascopy_readiness.py"


def test_policy_contract_and_commitment_canonical_bytes_are_independently_required(
    evidence: ReadinessFixture,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    original_loader = readiness._load_json_contract

    def load_with_policy_contract_drift(*args: Any, **kwargs: Any) -> Any:
        contract, snapshot = original_loader(*args, **kwargs)
        if args[1] == "frozen regime policy":
            return SimpleNamespace(policy_sha256="0" * 64), snapshot
        return contract, snapshot

    with monkeypatch.context() as patcher:
        patcher.setattr(readiness, "_load_json_contract", load_with_policy_contract_drift)
        with pytest.raises(DukascopyResearchReadinessError, match="policy contract SHA-256"):
            _preflight(evidence)

    commitment_document = json.loads(evidence.commitment_path.read_bytes())
    noncanonical = (json.dumps(commitment_document) + "\n").encode()
    evidence.commitment_path.write_bytes(noncanonical)
    with pytest.raises(DukascopyResearchReadinessError, match="bytes are not canonical"):
        _preflight(
            evidence,
            pins=_replace_pin(
                evidence,
                holdout_commitment_file_sha256=_digest(noncanonical),
            ),
        )


@pytest.mark.parametrize(
    "stage",
    ["lock-identity", "second-pass", "existing", "serialization", "publication"],
)
def test_writer_fails_closed_at_every_final_publication_boundary(
    evidence: ReadinessFixture,
    monkeypatch: pytest.MonkeyPatch,
    stage: str,
) -> None:
    if stage == "lock-identity":
        original_acquire = readiness._acquire_report_parent_lock

        def acquire_wrong_identity(destination: Path) -> Any:
            lock = original_acquire(destination)
            lock.identity = (-1, -1)
            return lock

        monkeypatch.setattr(readiness, "_acquire_report_parent_lock", acquire_wrong_identity)
        expected = "parent changed before final"
    elif stage in {"second-pass", "existing"}:
        original_prepare = readiness._prepare_evidence
        calls = 0

        def alter_second_prepare(*args: Any, **kwargs: Any) -> Any:
            nonlocal calls
            calls += 1
            prepared = original_prepare(*args, **kwargs)
            if calls == 2 and stage == "second-pass":
                return replace(prepared, destination_parent_identity=(-1, -1))
            if calls == 2:
                evidence.destination.write_bytes(b"concurrent record")
            return prepared

        monkeypatch.setattr(readiness, "_prepare_evidence", alter_second_prepare)
        expected = "evidence changed" if stage == "second-pass" else "already exists"
    elif stage == "serialization":
        original_render = readiness._render_contract

        def render_changed(contract: Any) -> bytes:
            if isinstance(contract, DukascopyResearchReadinessAttestationV1):
                contract = contract.model_copy(
                    update={"attested_at": contract.attested_at + timedelta(microseconds=1)}
                )
            return original_render(contract)

        monkeypatch.setattr(readiness, "_render_contract", render_changed)
        expected = "changed during deterministic serialization"
    else:

        def fail_publication(*args: Any, **kwargs: Any) -> Any:
            raise RegimeCoverageInputError("synthetic publication failure")

        monkeypatch.setattr(readiness, "_write_report_under_lock", fail_publication)
        expected = "cannot create readiness attestation"

    with pytest.raises(DukascopyResearchReadinessError, match=expected):
        _attest(evidence)
    if stage == "existing":
        assert evidence.destination.read_bytes() == b"concurrent record"
    else:
        assert not evidence.destination.exists()


def test_public_windows_wrappers_construct_frozen_pins_and_delegate(
    evidence: ReadinessFixture,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    preflight = _preflight(evidence)
    result = _attest(evidence)
    captured: list[DukascopyResearchReadinessPinsV1] = []

    def fake_preflight(
        root: Path,
        commit: str,
        *,
        pins: DukascopyResearchReadinessPinsV1,
    ) -> DukascopyResearchReadinessPreflightV1:
        captured.append(pins)
        return preflight

    def fake_attest(
        root: Path,
        commit: str,
        timestamp: datetime,
        *,
        pins: DukascopyResearchReadinessPinsV1,
    ) -> DukascopyResearchReadinessResult:
        captured.append(pins)
        return result

    monkeypatch.setattr(readiness, "os", SimpleNamespace(name="nt", path=os.path))
    monkeypatch.setattr(
        readiness,
        "_preflight_dukascopy_research_readiness_with_pins",
        fake_preflight,
    )
    monkeypatch.setattr(
        readiness,
        "_attest_dukascopy_research_readiness_with_pins",
        fake_attest,
    )

    assert (
        readiness.preflight_dukascopy_research_readiness(
            evidence.repository,
            evidence.repository_commit,
        )
        is preflight
    )
    assert (
        readiness.attest_dukascopy_research_readiness(
            evidence.repository,
            evidence.repository_commit,
            ATTESTED_AT,
        )
        is result
    )
    assert len(captured) == 2
    assert all(item == DukascopyResearchReadinessPinsV1() for item in captured)
