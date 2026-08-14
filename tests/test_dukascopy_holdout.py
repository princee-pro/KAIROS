"""Fixture-only tests for the metadata-only sealed-holdout commitment gate."""

from __future__ import annotations

import hashlib
import json
import os
import stat
import subprocess
from collections.abc import Sequence
from dataclasses import dataclass, replace
from datetime import UTC, datetime, timedelta
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path
from typing import Any, Protocol, cast
from unittest.mock import patch
from uuid import UUID, uuid4

import pytest
from pydantic import ValidationError

import kairos.data.dukascopy_holdout as holdout_module
from kairos.data.dukascopy_batch import (
    DukascopyAcquisitionPlanV1,
    DukascopyBatchManifestV1,
    DukascopyBatchPartitionV1,
    DukascopyPartitionPlanV1,
)
from kairos.data.dukascopy_derived import (
    APPROVED_FROM_UTC,
    APPROVED_TO_EXCLUSIVE_UTC,
    DEVELOPMENT_TO_EXCLUSIVE_UTC,
    EXPECTED_INCLUDED_PARTITIONS,
    HOLDOUT_FROM_UTC,
    DukascopyDerivedPartitionAction,
    DukascopyPartitionResearchRole,
    DukascopyQuarantineTransformV1,
)
from kairos.data.dukascopy_holdout import (
    DukascopyHoldoutCommitmentError,
    DukascopyHoldoutCommitmentPinsV1,
    DukascopyHoldoutSealResult,
    DukascopySealedHoldoutCommitmentV1,
    _read_dukascopy_holdout_commitment_with_pins,
    _seal_dukascopy_holdout_commitment_with_pins,
)
from kairos.data.dukascopy_materialized import (
    CANONICAL_QUARANTINE_FROM_UTC,
    CANONICAL_QUARANTINE_PARTITION_ID,
    CANONICAL_QUARANTINE_TO_EXCLUSIVE_UTC,
    CORROBORATING_BATCH_RUN_ID,
    DukascopyMaterializedDatasetManifestV1,
    DukascopyMaterializedDatasetValidationReportV1,
    DukascopyMaterializedPartitionV1,
)
from kairos.data.manifest import sha256_file
from kairos.research.audit import AuditError, HoldoutLedger
from kairos.research.contracts import HoldoutStatus


class _ScriptModule(Protocol):
    def main(self, argv: Sequence[str] | None = None) -> int: ...


def _load_script(filename: str) -> _ScriptModule:
    script_path = Path(__file__).parent.parent / "scripts" / filename
    spec = spec_from_file_location(f"kairos_test_{script_path.stem}", script_path)
    if spec is None or spec.loader is None:
        raise AssertionError("cannot load sealed-holdout CLI for testing")
    module = module_from_spec(spec)
    spec.loader.exec_module(module)
    return cast(_ScriptModule, module)


def _digest(label: str) -> str:
    return hashlib.sha256(label.encode("utf-8")).hexdigest()


def _write_contract(path: Path, contract: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        contract.model_dump_json(indent=2, exclude_computed_fields=True) + "\n",
        encoding="utf-8",
        newline="",
    )


def _git(repository: Path, *arguments: str) -> str:
    completed = subprocess.run(
        ["git", "-C", str(repository), *arguments],
        check=True,
        capture_output=True,
        text=True,
        encoding="utf-8",
    )
    return completed.stdout.strip()


def _clean_repository(root: Path) -> tuple[Path, str]:
    repository = root / "repository"
    repository.mkdir(parents=True)
    _git(repository, "init", "-q")
    _git(repository, "config", "user.email", "fixture@example.invalid")
    _git(repository, "config", "user.name", "KAIROS fixture")
    (repository / "sentinel.txt").write_text("fixture\n", encoding="utf-8")
    _git(repository, "add", "sentinel.txt")
    _git(repository, "commit", "-q", "-m", "fixture")
    return repository.resolve(), _git(repository, "rev-parse", "HEAD")


@dataclass(frozen=True)
class HoldoutFixture:
    repository: Path
    repository_commit: str
    batch: Path
    plan_path: Path
    batch_manifest_path: Path
    dataset: Path
    dataset_manifest_path: Path
    validation_report: Path
    destination: Path
    pins: DukascopyHoldoutCommitmentPinsV1
    sealed_at: datetime


def _build_fixture(
    tmp_path: Path,
    *,
    source_partition_count: int = 574,
    source_start: datetime = APPROVED_FROM_UTC,
    batch_run_id: UUID | None = None,
) -> HoldoutFixture:
    repository, repository_commit = _clean_repository(tmp_path)
    batch = (tmp_path / "canonical-batch").resolve()
    dataset = (tmp_path / "materialized-dataset").resolve()
    validation_report = (tmp_path / "validation" / "validation-report.json").resolve()
    destination = (tmp_path / "commitment" / "holdout-commitment.jsonl").resolve()
    batch.mkdir()
    dataset.mkdir()
    validation_report.parent.mkdir()
    destination.parent.mkdir()
    canonical_id = batch_run_id or UUID("a050ef31-1133-4afe-b833-aecfc0cb6a1a")

    planned: list[DukascopyPartitionPlanV1] = []
    summaries: list[DukascopyBatchPartitionV1] = []
    for index in range(source_partition_count):
        lower = source_start + timedelta(days=7 * index)
        upper = lower + timedelta(days=7)
        partition_id = f"p{index:05d}_{lower:%Y%m%d}_{upper:%Y%m%d}"
        planned.append(
            DukascopyPartitionPlanV1(
                partition_index=index,
                partition_id=partition_id,
                requested_from_utc=lower,
                requested_to_exclusive_utc=upper,
                requested_to_inclusive_utc=upper - timedelta(milliseconds=1),
            )
        )
        callbacks = 5_537 if index == 509 else 1
        summaries.append(
            DukascopyBatchPartitionV1(
                partition_index=index,
                partition_id=partition_id,
                ticks_path=f"partitions/{partition_id}/ticks.csv.gz",
                manifest_path=f"partitions/{partition_id}/partition-manifest.json",
                ticks_size_bytes=100 + index,
                ticks_sha256=_digest(f"ticks-{index}"),
                partition_manifest_sha256=_digest(f"manifest-{index}"),
                callback_count=callbacks,
                first_event_time_utc=lower,
                last_event_time_utc=upper - timedelta(milliseconds=1),
                all_data_loaded=True,
            )
        )
    plan = DukascopyAcquisitionPlanV1(
        partition_days=7,
        requested_from_utc=source_start,
        requested_to_exclusive_utc=source_start + timedelta(days=7 * source_partition_count),
        partitions=tuple(planned),
    )
    plan_path = batch / "acquisition-plan.json"
    _write_contract(plan_path, plan)
    plan_sha256 = sha256_file(plan_path)
    source_total = sum(item.callback_count for item in summaries)
    batch_manifest = DukascopyBatchManifestV1(
        schema_version="dukascopy_jforex_batch.v1",
        source="dukascopy-jforex-history",
        instrument="EUR/USD",
        batch_run_id=canonical_id,
        plan_file="acquisition-plan.json",
        plan_file_sha256=plan_sha256,
        requested_from_utc=source_start,
        requested_to_exclusive_utc=source_start + timedelta(days=7 * source_partition_count),
        partition_days=7,
        compression="GZIP",
        acquisition_started_utc=datetime(2026, 8, 1, tzinfo=UTC),
        acquisition_finished_utc=datetime(2026, 8, 2, tzinfo=UTC),
        jforex_version="fixture",
        jforex_api_version="fixture",
        all_partitions_loaded=True,
        partition_count=source_partition_count,
        total_callback_count=source_total,
        partitions=tuple(summaries),
    )
    batch_manifest_path = batch / "batch-manifest.json"
    _write_contract(batch_manifest_path, batch_manifest)
    batch_sha256 = sha256_file(batch_manifest_path)

    materialized: list[DukascopyMaterializedPartitionV1] = []
    for index in range(EXPECTED_INCLUDED_PARTITIONS):
        source = summaries[index]
        lower = APPROVED_FROM_UTC + timedelta(days=7 * index)
        upper = lower + timedelta(days=7)
        action = (
            DukascopyDerivedPartitionAction.EXCLUDE_HALF_OPEN_INTERVAL
            if index == 509
            else DukascopyDerivedPartitionAction.PASS_THROUGH
        )
        source_callbacks = 5_537 if index == 509 else 1
        derived_callbacks = 1
        source_hash = source.ticks_sha256
        materialized.append(
            DukascopyMaterializedPartitionV1(
                partition_index=index,
                partition_id=f"p{index:05d}_{lower:%Y%m%d}_{upper:%Y%m%d}",
                requested_from_utc=lower,
                requested_to_exclusive_utc=upper,
                research_role=(
                    DukascopyPartitionResearchRole.DEVELOPMENT
                    if upper <= DEVELOPMENT_TO_EXCLUSIVE_UTC
                    else DukascopyPartitionResearchRole.PRE_HOLDOUT_VALIDATION
                ),
                action=action,
                ticks_path=(f"partitions/p{index:05d}_{lower:%Y%m%d}_{upper:%Y%m%d}/ticks.csv.gz"),
                ticks_size_bytes=source.ticks_size_bytes,
                ticks_sha256=(_digest("quarantined-materialized") if index == 509 else source_hash),
                source_ticks_sha256=source_hash,
                source_manifest_sha256=source.partition_manifest_sha256,
                source_callback_count=source_callbacks,
                derived_callback_count=derived_callbacks,
            )
        )
    included_source = sum(item.source_callback_count for item in materialized)
    derived_total = sum(item.derived_callback_count for item in materialized)
    manifest = DukascopyMaterializedDatasetManifestV1(
        canonical_batch_run_id=canonical_id,
        corroborating_batch_run_id=CORROBORATING_BATCH_RUN_ID,
        canonical_decision_file_sha256=_digest("decision-file"),
        canonical_decision_contract_sha256=_digest("decision-contract"),
        comparison_report_sha256=_digest("comparison"),
        lineage_plan_sha256=_digest("lineage-file"),
        lineage_contract_sha256=_digest("lineage-contract"),
        source_batch_manifest_sha256=batch_sha256,
        source_plan_file_sha256=plan_sha256,
        approved_from_utc=APPROVED_FROM_UTC,
        holdout_from_utc=HOLDOUT_FROM_UTC,
        approved_to_exclusive_utc=APPROVED_TO_EXCLUSIVE_UTC,
        source_partition_count=574,
        included_partition_count=522,
        sealed_holdout_partition_count=52,
        source_batch_callback_count=source_total,
        included_source_callback_count=included_source,
        derived_callback_count=derived_total,
        quarantine_transform=DukascopyQuarantineTransformV1(
            anomaly_id="fixture-anomaly",
            partition_id=CANONICAL_QUARANTINE_PARTITION_ID,
            quarantine_from_utc=CANONICAL_QUARANTINE_FROM_UTC,
            quarantine_to_exclusive_utc=CANONICAL_QUARANTINE_TO_EXCLUSIVE_UTC,
            excluded_row_count=5_536,
        ),
        partitions=tuple(materialized),
    )
    dataset_manifest_path = dataset / "dataset-manifest.json"
    _write_contract(dataset_manifest_path, manifest)
    dataset_manifest_sha256 = sha256_file(dataset_manifest_path)
    report = DukascopyMaterializedDatasetValidationReportV1(
        dataset_manifest_sha256=dataset_manifest_sha256,
        dataset_contract_sha256=manifest.dataset_contract_sha256,
        validated_partition_count=522,
        validated_callback_count=derived_total,
        quarantined_row_count=5_536,
        validation_passed=True,
    )
    _write_contract(validation_report, report)
    report_sha256 = sha256_file(validation_report)
    pins = DukascopyHoldoutCommitmentPinsV1(
        materialization_repository_commit="a" * 40,
        canonical_batch_run_id=UUID("a050ef31-1133-4afe-b833-aecfc0cb6a1a"),
        canonical_batch_directory=str(batch),
        materialized_dataset_directory=str(dataset),
        validation_report_path=str(validation_report),
        commitment_path=str(destination),
        validation_report_sha256=report_sha256,
        canonical_decision_file_sha256=_digest("decision-file"),
        canonical_decision_contract_sha256=_digest("decision-contract"),
        comparison_report_sha256=_digest("comparison"),
        lineage_plan_sha256=_digest("lineage-file"),
        lineage_contract_sha256=_digest("lineage-contract"),
        source_plan_file_sha256=plan_sha256,
        source_batch_manifest_sha256=batch_sha256,
        source_batch_callback_count=source_total,
        included_source_callback_count=included_source,
        derived_callback_count=derived_total,
        quarantined_row_count=5_536,
    )
    return HoldoutFixture(
        repository=repository,
        repository_commit=repository_commit,
        batch=batch,
        plan_path=plan_path,
        batch_manifest_path=batch_manifest_path,
        dataset=dataset,
        dataset_manifest_path=dataset_manifest_path,
        validation_report=validation_report,
        destination=destination,
        pins=pins,
        sealed_at=datetime(2026, 8, 11, 12, 0, tzinfo=UTC),
    )


def _seal(fixture: HoldoutFixture) -> DukascopySealedHoldoutCommitmentV1:
    return _seal_request(fixture)


def _seal_result(
    fixture: HoldoutFixture,
    *,
    repository_commit: str | None = None,
    validation_report: Path | None = None,
    destination: Path | None = None,
    pins: DukascopyHoldoutCommitmentPinsV1 | None = None,
) -> DukascopyHoldoutSealResult:
    with patch.object(
        holdout_module, "_running_code_repository_root", return_value=fixture.repository
    ):
        return _seal_dukascopy_holdout_commitment_with_pins(
            fixture.repository,
            repository_commit or fixture.repository_commit,
            fixture.batch,
            fixture.dataset,
            validation_report or fixture.validation_report,
            destination or fixture.destination,
            fixture.sealed_at,
            pins=pins or fixture.pins,
        )


def _seal_request(
    fixture: HoldoutFixture,
    *,
    repository_commit: str | None = None,
    validation_report: Path | None = None,
    destination: Path | None = None,
    pins: DukascopyHoldoutCommitmentPinsV1 | None = None,
) -> DukascopySealedHoldoutCommitmentV1:
    return _seal_result(
        fixture,
        repository_commit=repository_commit,
        validation_report=validation_report,
        destination=destination,
        pins=pins,
    ).commitment


def _prepare(fixture: HoldoutFixture) -> Any:
    with patch.object(
        holdout_module, "_running_code_repository_root", return_value=fixture.repository
    ):
        return holdout_module._prepare_commitment(
            fixture.repository,
            fixture.repository_commit,
            fixture.batch,
            fixture.dataset,
            fixture.validation_report,
            fixture.destination,
            fixture.sealed_at,
            fixture.pins,
        )


def _read(
    fixture: HoldoutFixture,
    *,
    path: Path | None = None,
    expected_sha256: str | None = None,
    expected_repository_commit: str | None = None,
    pins: DukascopyHoldoutCommitmentPinsV1 | None = None,
) -> DukascopySealedHoldoutCommitmentV1:
    active_path = path or fixture.destination
    active_pins = pins or fixture.pins.model_copy(update={"commitment_path": str(active_path)})
    return _read_dukascopy_holdout_commitment_with_pins(
        active_path,
        expected_sha256 or sha256_file(active_path),
        expected_repository_commit or fixture.repository_commit,
        pins=active_pins,
    )


def test_seals_exact_metadata_without_opening_resolving_or_statting_payloads(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    fixture = _build_fixture(tmp_path)
    original_open = Path.open
    original_resolve = Path.resolve
    original_stat = Path.stat

    def guarded_open(path: Path, *args: Any, **kwargs: Any) -> Any:
        if path.name == "ticks.csv.gz":
            raise AssertionError("tick payload open attempted")
        return original_open(path, *args, **kwargs)

    def guarded_resolve(path: Path, *args: Any, **kwargs: Any) -> Path:
        if path.name == "ticks.csv.gz":
            raise AssertionError("tick payload resolve attempted")
        return original_resolve(path, *args, **kwargs)

    def guarded_stat(path: Path, *args: Any, **kwargs: Any) -> os.stat_result:
        if path.name == "ticks.csv.gz":
            raise AssertionError("tick payload stat attempted")
        return original_stat(path, *args, **kwargs)

    monkeypatch.setattr(Path, "open", guarded_open)
    monkeypatch.setattr(Path, "resolve", guarded_resolve)
    monkeypatch.setattr(Path, "stat", guarded_stat)

    result = _seal_result(fixture)
    commitment = result.commitment

    assert commitment.status is HoldoutStatus.SEALED
    assert commitment.holdout_partition_indices == tuple(range(522, 574))
    assert commitment.partitions[0].partition_id == "p00522_20250106_20250113"
    assert commitment.partitions[-1].partition_id == "p00573_20251229_20260105"
    assert commitment.holdout_payload_read is False
    assert len(commitment.commitment_contract_sha256) == 64
    assert result.commitment_file_sha256 == sha256_file(fixture.destination)
    assert _read(fixture) == commitment
    assert fixture.destination.read_bytes().count(b"\n") == 1


def test_write_time_digest_is_stable_after_return_and_cli_does_not_reopen_output(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    fixture = _build_fixture(tmp_path)
    seal_script = _load_script("seal_dukascopy_holdout_commitment.py")
    result = _seal_result(fixture)
    created_digest = hashlib.sha256(fixture.destination.read_bytes()).hexdigest()

    assert result.commitment_file_sha256 == created_digest

    fixture.destination.write_bytes(b'{"replacement":true}\n')
    replacement_digest = hashlib.sha256(fixture.destination.read_bytes()).hexdigest()
    assert replacement_digest != created_digest

    received_repository_roots: list[Path] = []

    def mocked_seal(repository_root: Path, *args: object, **kwargs: object) -> object:
        received_repository_roots.append(repository_root)
        return result

    monkeypatch.setattr(seal_script, "seal_dukascopy_holdout_commitment", mocked_seal)
    monkeypatch.chdir(fixture.repository)
    assert (
        seal_script.main(
            [
                "--repository-root",
                ".",
                "--expected-repository-commit",
                fixture.repository_commit,
                "--sealed-at",
                fixture.sealed_at.isoformat(),
            ]
        )
        == 0
    )
    assert received_repository_roots == [fixture.repository.resolve(strict=True)]
    output = json.loads(capsys.readouterr().out)
    assert output["commitment_file_sha256"] == created_digest
    assert output["commitment_file_sha256"] != replacement_digest


@pytest.mark.parametrize("mode", ["short", "mismatch"])
def test_seal_rejects_incomplete_or_changed_persisted_bytes(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    mode: str,
) -> None:
    fixture = _build_fixture(tmp_path)

    class AdversarialStream:
        def __init__(self, descriptor: int) -> None:
            self.descriptor = descriptor

        def __enter__(self) -> AdversarialStream:
            return self

        def __exit__(self, *args: object) -> None:
            os.close(self.descriptor)

        def write(self, payload: bytes) -> int:
            if mode == "short":
                return len(payload) - 1
            replacement = b"x" * len(payload)
            assert os.write(self.descriptor, replacement) == len(replacement)
            return len(payload)

        def flush(self) -> None:
            return None

        def fileno(self) -> int:
            return self.descriptor

        def seek(self, offset: int) -> int:
            return os.lseek(self.descriptor, offset, os.SEEK_SET)

        def read(self) -> bytes:
            return os.read(self.descriptor, 1024 * 1024)

    monkeypatch.setattr(
        holdout_module.os,
        "fdopen",
        lambda descriptor, *args, **kwargs: AdversarialStream(descriptor),
    )
    match = "write was incomplete" if mode == "short" else "bytes changed"
    with pytest.raises(DukascopyHoldoutCommitmentError, match=match):
        _seal(fixture)
    assert fixture.destination.exists()


def test_seal_never_succeeds_after_in_process_destination_replacement(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    fixture = _build_fixture(tmp_path)
    original_hook = holdout_module._after_commitment_write_for_test
    replacement_succeeded = False

    def replace_destination(prepared: Any, lock: Any) -> None:
        nonlocal replacement_succeeded
        replacement = prepared.destination.with_name("replacement.jsonl")
        replacement.write_bytes(b"x" * len(holdout_module._canonical_line(prepared.commitment)))
        try:
            os.replace(replacement, prepared.destination)
        except OSError:
            replacement.unlink(missing_ok=True)
        else:
            replacement_succeeded = True
        original_hook(prepared, lock)

    monkeypatch.setattr(
        holdout_module,
        "_after_commitment_write_for_test",
        replace_destination,
    )
    try:
        result = _seal_result(fixture)
    except DukascopyHoldoutCommitmentError as exc:
        assert replacement_succeeded
        assert "identity changed" in str(exc)
    else:
        assert not replacement_succeeded
        assert result.commitment_file_sha256 == sha256_file(fixture.destination)


@pytest.mark.parametrize("source_partition_count", [573, 575])
def test_rejects_51_or_53_holdout_partitions(tmp_path: Path, source_partition_count: int) -> None:
    fixture = _build_fixture(tmp_path, source_partition_count=source_partition_count)
    with pytest.raises(DukascopyHoldoutCommitmentError, match="boundaries or identity"):
        _seal(fixture)
    assert not fixture.destination.exists()


def test_rejects_wrong_source_boundaries(tmp_path: Path) -> None:
    fixture = _build_fixture(tmp_path, source_start=APPROVED_FROM_UTC + timedelta(days=7))
    with pytest.raises(DukascopyHoldoutCommitmentError, match="boundaries or identity"):
        _seal(fixture)


def test_rejects_wrong_source_and_dataset_identities(tmp_path: Path) -> None:
    fixture = _build_fixture(tmp_path, batch_run_id=uuid4())
    with pytest.raises(DukascopyHoldoutCommitmentError, match="dataset identity"):
        _seal(fixture)


def test_rejects_wrong_repository_and_evidence_hashes(tmp_path: Path) -> None:
    fixture = _build_fixture(tmp_path)
    with pytest.raises(DukascopyHoldoutCommitmentError, match="repository commit"):
        _seal_request(fixture, repository_commit="f" * 40)
    bad_pins = fixture.pins.model_copy(update={"validation_report_sha256": "f" * 64})
    with pytest.raises(DukascopyHoldoutCommitmentError, match="validation report SHA-256"):
        _seal_request(fixture, pins=bad_pins)


def test_rejects_second_seal_and_any_existing_destination(tmp_path: Path) -> None:
    fixture = _build_fixture(tmp_path)
    _seal(fixture)
    with pytest.raises(DukascopyHoldoutCommitmentError, match="already sealed"):
        _seal(fixture)

    other = _build_fixture(tmp_path / "other")
    other.destination.write_text("sentinel\n", encoding="utf-8")
    with pytest.raises(DukascopyHoldoutCommitmentError, match="already sealed"):
        _seal(other)


def test_rejects_changed_or_malformed_metadata(tmp_path: Path) -> None:
    changed = _build_fixture(tmp_path / "changed")
    changed.dataset_manifest_path.write_bytes(
        changed.dataset_manifest_path.read_bytes().rstrip(b"\n") + b"  \n"
    )
    with pytest.raises(DukascopyHoldoutCommitmentError, match="validation evidence"):
        _seal(changed)

    malformed = _build_fixture(tmp_path / "malformed")
    malformed.validation_report.write_text("[]\n", encoding="utf-8")
    with pytest.raises(DukascopyHoldoutCommitmentError, match="invalid materialized validation"):
        _seal(malformed)


def test_rejects_payload_path_escape_without_resolving_it(tmp_path: Path) -> None:
    fixture = _build_fixture(tmp_path)
    payload = json.loads(fixture.batch_manifest_path.read_text(encoding="utf-8"))
    payload["partitions"][522]["ticks_path"] = "../ticks.csv.gz"
    fixture.batch_manifest_path.write_text(json.dumps(payload), encoding="utf-8")
    with pytest.raises(DukascopyHoldoutCommitmentError, match="invalid source batch manifest"):
        _seal(fixture)


def test_rejects_parent_traversal_and_junction_components(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    fixture = _build_fixture(tmp_path)
    escaped = fixture.destination.parent / "child" / ".." / fixture.destination.name
    escaped_pins = fixture.pins.model_copy(update={"commitment_path": str(escaped)})
    with pytest.raises(DukascopyHoldoutCommitmentError, match="parent traversal"):
        _seal_request(fixture, destination=escaped, pins=escaped_pins)

    original_is_junction = Path.is_junction

    def pretend_junction(path: Path) -> bool:
        return path == fixture.dataset or original_is_junction(path)

    monkeypatch.setattr(Path, "is_junction", pretend_junction)
    with pytest.raises(DukascopyHoldoutCommitmentError, match="symbolic link or junction"):
        _seal(fixture)


def test_rejects_symlinked_metadata_path_when_supported(tmp_path: Path) -> None:
    fixture = _build_fixture(tmp_path)
    target = fixture.validation_report
    link = target.with_name("validation-link.json")
    try:
        link.symlink_to(target)
    except OSError:
        pytest.skip("symlink creation is unavailable")
    pins = fixture.pins.model_copy(update={"validation_report_path": str(link)})
    with pytest.raises(DukascopyHoldoutCommitmentError, match="symbolic link or junction"):
        _seal_request(fixture, validation_report=link, pins=pins)


def test_commitment_is_sealed_only_and_all_future_open_records_fail_closed(
    tmp_path: Path,
) -> None:
    fixture = _build_fixture(tmp_path)
    commitment = _seal(fixture)
    document = commitment.model_dump(mode="json", exclude_computed_fields=True)
    document["status"] = "OPENED"
    with pytest.raises(ValidationError):
        DukascopySealedHoldoutCommitmentV1.model_validate(document)

    with fixture.destination.open("ab") as stream:
        stream.write(b'{"status":"OPENED"}\n')
    with pytest.raises(DukascopyHoldoutCommitmentError, match="OPEN requires future approval"):
        _read(fixture)

    with fixture.destination.open("ab") as stream:
        stream.write(b'{"status":"OPENED","purpose":"second open"}\n')
    with pytest.raises(DukascopyHoldoutCommitmentError, match="OPEN requires future approval"):
        _read(fixture)


def test_partition_and_commitment_contracts_reject_every_identity_mutation(tmp_path: Path) -> None:
    fixture = _build_fixture(tmp_path)
    commitment = _seal(fixture)
    partition = commitment.partitions[0]
    partition_document = partition.model_dump(mode="json")
    for field, value, match in (
        ("partition_id", "p00522_20250107_20250113", "partition_id must be"),
        (
            "source_ticks_path",
            "partitions/p99999_20250106_20250113/ticks.csv.gz",
            "ticks metadata path",
        ),
        (
            "source_manifest_path",
            "partitions/p99999_20250106_20250113/partition-manifest.json",
            "manifest metadata path",
        ),
    ):
        mutated = {**partition_document, field: value}
        with pytest.raises(ValidationError, match=match):
            holdout_module.DukascopySealedHoldoutPartitionV1.model_validate(mutated)

    baseline = commitment.model_dump(mode="json", exclude_computed_fields=True)

    def rejected(document: dict[str, Any], match: str) -> None:
        with pytest.raises(ValidationError, match=match):
            DukascopySealedHoldoutCommitmentV1.model_validate(document)

    document = dict(baseline)
    document["holdout_from_utc"] = APPROVED_FROM_UTC.isoformat()
    rejected(document, "boundaries changed")
    document = dict(baseline)
    document["sealed_holdout_partition_count"] = 51
    rejected(document, "partition counts changed")
    document = dict(baseline)
    document["holdout_partition_indices"] = list(range(522, 573))
    rejected(document, "indices changed")
    document = dict(baseline)
    document["holdout_indices_sha256"] = "f" * 64
    rejected(document, "index commitment changed")
    document = dict(baseline)
    document["partitions"] = list(baseline["partitions"][:-1])
    rejected(document, "metadata is incomplete")

    document = dict(baseline)
    partitions = [dict(item) for item in baseline["partitions"]]
    partitions[0].update(
        partition_id="p00522_20241230_20250113",
        requested_from_utc="2024-12-30T00:00:00Z",
        source_ticks_path="partitions/p00522_20241230_20250113/ticks.csv.gz",
        source_manifest_path=("partitions/p00522_20241230_20250113/partition-manifest.json"),
    )
    document["partitions"] = partitions
    rejected(document, "does not begin")

    document = dict(baseline)
    partitions = [dict(item) for item in baseline["partitions"]]
    partitions[-1].update(
        partition_id="p00573_20251229_20260112",
        requested_to_exclusive_utc="2026-01-12T00:00:00Z",
        source_ticks_path="partitions/p00573_20251229_20260112/ticks.csv.gz",
        source_manifest_path=("partitions/p00573_20251229_20260112/partition-manifest.json"),
    )
    document["partitions"] = partitions
    rejected(document, "does not end")

    document = dict(baseline)
    partitions = [dict(item) for item in baseline["partitions"]]
    partitions[1].update(
        partition_id="p00523_20250114_20250121",
        requested_from_utc="2025-01-14T00:00:00Z",
        requested_to_exclusive_utc="2025-01-21T00:00:00Z",
        source_ticks_path="partitions/p00523_20250114_20250121/ticks.csv.gz",
        source_manifest_path=("partitions/p00523_20250114_20250121/partition-manifest.json"),
    )
    document["partitions"] = partitions
    rejected(document, "not exactly adjacent")
    document = dict(baseline)
    document["holdout_source_callback_count"] += 1
    rejected(document, "holdout callback count changed")
    document = dict(baseline)
    document["source_batch_callback_count"] += 1
    rejected(document, "callback accounting")


def test_low_level_guards_fail_closed_on_wrong_types_io_and_races(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    fixture = _build_fixture(tmp_path)
    with pytest.raises(DukascopyHoldoutCommitmentError, match="required missing is missing"):
        holdout_module._resolve_existing_path(tmp_path / "absent", "missing", directory=False)
    with pytest.raises(DukascopyHoldoutCommitmentError, match="is not a directory"):
        holdout_module._resolve_existing_path(
            fixture.validation_report, "validation", directory=True
        )
    with pytest.raises(DukascopyHoldoutCommitmentError, match="is not a file"):
        holdout_module._resolve_existing_path(fixture.dataset, "dataset", directory=False)
    with pytest.raises(DukascopyHoldoutCommitmentError, match="not the approved path"):
        holdout_module._verify_configured_path(fixture.dataset, "wrong", "dataset")
    with pytest.raises(DukascopyHoldoutCommitmentError, match="40 lowercase hex"):
        holdout_module._verify_repository_state(fixture.repository, "bad")
    with pytest.raises(DukascopyHoldoutCommitmentError, match="not loaded"):
        holdout_module._verify_running_code_repository(fixture.repository)

    fixture.repository.joinpath("dirty.txt").write_text("dirty\n", encoding="utf-8")
    with pytest.raises(DukascopyHoldoutCommitmentError, match="must be clean"):
        holdout_module._verify_repository_state(fixture.repository, fixture.repository_commit)
    fixture.repository.joinpath("dirty.txt").unlink()

    _git(fixture.repository, "update-index", "--assume-unchanged", "sentinel.txt")
    with pytest.raises(DukascopyHoldoutCommitmentError, match="assume-unchanged"):
        holdout_module._verify_repository_state(fixture.repository, fixture.repository_commit)
    _git(fixture.repository, "update-index", "--no-assume-unchanged", "sentinel.txt")

    _, snapshot = holdout_module._load_metadata(
        fixture.plan_path,
        DukascopyAcquisitionPlanV1,
        "source acquisition plan",
    )
    with pytest.raises(DukascopyHoldoutCommitmentError, match="identity changed"):
        holdout_module._verify_metadata_snapshot(
            replace(snapshot, identity=(snapshot.identity[0], snapshot.identity[1] + 1))
        )
    with pytest.raises(DukascopyHoldoutCommitmentError, match="state changed"):
        holdout_module._verify_metadata_snapshot(
            replace(snapshot, state=(*snapshot.state[:2], snapshot.state[2] + 1, snapshot.state[3]))
        )
    with pytest.raises(DukascopyHoldoutCommitmentError, match="changed before sealing"):
        holdout_module._verify_metadata_snapshot(replace(snapshot, sha256="f" * 64))

    original_read_bytes = Path.read_bytes

    def fail_read(path: Path) -> bytes:
        if path == fixture.plan_path:
            raise OSError("fixture read failure")
        return original_read_bytes(path)

    monkeypatch.setattr(Path, "read_bytes", fail_read)
    with pytest.raises(DukascopyHoldoutCommitmentError, match="cannot read source plan"):
        holdout_module._load_metadata(
            fixture.plan_path,
            DukascopyAcquisitionPlanV1,
            "source plan",
        )


def test_anchored_reader_rejects_handle_identity_and_publication_races(
    tmp_path: Path,
) -> None:
    fixture = _build_fixture(tmp_path)
    _seal(fixture)

    original_fstat = os.fstat

    def wrong_file_identity(descriptor: int) -> os.stat_result:
        status = original_fstat(descriptor)
        if not stat.S_ISREG(status.st_mode):
            return status
        values = list(status)
        values[1] += 1
        return os.stat_result(values)

    with (
        patch.object(os, "fstat", wrong_file_identity),
        pytest.raises(DukascopyHoldoutCommitmentError, match="identity changed"),
    ):
        holdout_module._read_anchored_commitment_bytes(fixture.destination)

    original_resolver = holdout_module._resolve_existing_path

    def redirected_after_read(path: Path, label: str, *, directory: bool) -> Path:
        if label == "holdout commitment after read":
            return path.with_name("redirected.jsonl")
        return original_resolver(path, label, directory=directory)

    with (
        patch.object(holdout_module, "_resolve_existing_path", redirected_after_read),
        pytest.raises(DukascopyHoldoutCommitmentError, match="location changed"),
    ):
        holdout_module._read_anchored_commitment_bytes(fixture.destination)

    with (
        patch.object(os, "fdopen", side_effect=OSError("fdopen failed")),
        pytest.raises(OSError, match="fdopen failed"),
    ):
        holdout_module._read_anchored_commitment_bytes(fixture.destination)

    with (
        patch.object(
            holdout_module,
            "_acquire_verified_parent_lock",
            return_value=holdout_module._DestinationParentLock(),
        ),
        pytest.raises(DukascopyHoldoutCommitmentError, match="parent is unavailable"),
    ):
        holdout_module._read_anchored_commitment_bytes(fixture.destination)

    class FailingInformationGetter:
        argtypes: object
        restype: object

        def __call__(self, *args: Any) -> int:
            return 0

    class FakeKernel32:
        GetFileInformationByHandleEx = FailingInformationGetter()

    with (
        patch.object(holdout_module, "_windows_library", return_value=FakeKernel32()),
        patch.object(holdout_module, "_windows_last_error", return_value=5),
        patch.object(holdout_module, "_windows_error_message", return_value="denied"),
        pytest.raises(DukascopyHoldoutCommitmentError, match="cannot identify locked"),
    ):
        holdout_module._windows_handle_identity(123)


def test_source_summary_cross_checks_and_destination_overlap(tmp_path: Path) -> None:
    fixture = _build_fixture(tmp_path)
    plan = DukascopyAcquisitionPlanV1.model_validate_json(fixture.plan_path.read_bytes())
    batch = DukascopyBatchManifestV1.model_validate_json(fixture.batch_manifest_path.read_bytes())
    first = batch.partitions[0]
    divergent = first.model_copy(update={"partition_id": batch.partitions[1].partition_id})
    with pytest.raises(DukascopyHoldoutCommitmentError, match="identities diverged"):
        holdout_module._holdout_partitions(
            plan,
            batch.model_copy(update={"partitions": (divergent, *batch.partitions[1:])}),
            fixture.pins,
        )
    incomplete = first.model_copy(update={"all_data_loaded": False})
    with pytest.raises(DukascopyHoldoutCommitmentError, match="incomplete partition"):
        holdout_module._holdout_partitions(
            plan,
            batch.model_copy(update={"partitions": (incomplete, *batch.partitions[1:])}),
            fixture.pins,
        )
    with pytest.raises(DukascopyHoldoutCommitmentError, match="escaped"):
        holdout_module._validate_metadata_path("../ticks.csv.gz", "expected", "ticks")

    destination = fixture.dataset / "commitment.jsonl"
    pins = fixture.pins.model_copy(update={"commitment_path": str(destination)})
    with pytest.raises(DukascopyHoldoutCommitmentError, match="must not overlap"):
        _seal_request(fixture, destination=destination, pins=pins)


@pytest.mark.skipif(os.name != "nt", reason="Windows parent-handle namespace guard")
def test_destination_parent_cannot_be_swapped_after_final_recheck(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    fixture = _build_fixture(tmp_path)
    original_recheck = holdout_module._recheck_prepared
    attempted_swap = False
    swap_blocked = False

    def recheck_then_try_swap(prepared: Any) -> None:
        nonlocal attempted_swap, swap_blocked
        original_recheck(prepared)
        attempted_swap = True
        try:
            prepared.destination.parent.rename(prepared.destination.parent.with_name("redirected"))
        except OSError:
            swap_blocked = True

    monkeypatch.setattr(holdout_module, "_recheck_prepared", recheck_then_try_swap)
    with pytest.raises(DukascopyHoldoutCommitmentError, match="changed during sealing"):
        _seal(fixture)
    assert attempted_swap is True
    assert swap_blocked is False
    assert not fixture.destination.exists()
    assert (
        fixture.destination.parent.with_name("redirected")
        .joinpath(fixture.destination.name)
        .exists()
    )


def test_defensive_git_and_metadata_io_errors_are_domain_failures(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    fixture = _build_fixture(tmp_path)
    monkeypatch.setenv("GIT_TEST_SENTINEL", "must-be-removed")

    def successful_git(*args: Any, **kwargs: Any) -> subprocess.CompletedProcess[str]:
        assert "GIT_TEST_SENTINEL" not in kwargs["env"]
        return subprocess.CompletedProcess(args[0], 0, stdout="ok\n", stderr="")

    monkeypatch.setattr(subprocess, "run", successful_git)
    assert holdout_module._git_read(fixture.repository, "status") == "ok"

    def failed_git(*args: Any, **kwargs: Any) -> subprocess.CompletedProcess[str]:
        return subprocess.CompletedProcess(args[0], 1, stdout="", stderr="failed")

    monkeypatch.setattr(subprocess, "run", failed_git)
    with pytest.raises(DukascopyHoldoutCommitmentError, match="cannot inspect repository: failed"):
        holdout_module._git_read(fixture.repository, "status")

    def broken_git(*args: Any, **kwargs: Any) -> subprocess.CompletedProcess[str]:
        raise OSError("git unavailable")

    monkeypatch.setattr(subprocess, "run", broken_git)
    with pytest.raises(DukascopyHoldoutCommitmentError, match="git unavailable"):
        holdout_module._git_read(fixture.repository, "status")

    original_stat = Path.stat

    def failed_stat(path: Path, *args: Any, **kwargs: Any) -> os.stat_result:
        if path == fixture.plan_path:
            raise OSError("stat failed")
        return original_stat(path, *args, **kwargs)

    monkeypatch.setattr(Path, "stat", failed_stat)
    with pytest.raises(DukascopyHoldoutCommitmentError, match="path identity"):
        holdout_module._path_identity(fixture.plan_path)
    with pytest.raises(DukascopyHoldoutCommitmentError, match="metadata state"):
        holdout_module._path_state(fixture.plan_path)


def test_recheck_lock_write_and_reader_failures_remain_fail_closed(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    fixture = _build_fixture(tmp_path)
    prepared = _prepare(fixture)
    first_path, first_identity = prepared.directory_identities[0]
    wrong_directories = replace(
        prepared,
        directory_identities=(
            (first_path, (first_identity[0], first_identity[1] + 1)),
            *prepared.directory_identities[1:],
        ),
    )
    with patch.object(
        holdout_module, "_running_code_repository_root", return_value=fixture.repository
    ):
        with pytest.raises(DukascopyHoldoutCommitmentError, match="directory identity changed"):
            holdout_module._recheck_prepared(wrong_directories)
        wrong_destination = replace(
            prepared,
            destination_parent_identity=(
                prepared.destination_parent_identity[0],
                prepared.destination_parent_identity[1] + 1,
            ),
        )
        with pytest.raises(DukascopyHoldoutCommitmentError, match="parent changed before sealing"):
            holdout_module._recheck_prepared(wrong_destination)
        with pytest.raises(DukascopyHoldoutCommitmentError, match="parent changed before locking"):
            holdout_module._acquire_destination_parent_lock(wrong_destination)

    with pytest.raises(DukascopyHoldoutCommitmentError, match="changed during sealing"):
        holdout_module._verify_commitment_publication_location(
            replace(
                prepared,
                destination_parent_identity=(
                    prepared.destination_parent_identity[0],
                    prepared.destination_parent_identity[1] + 1,
                ),
            ),
            holdout_module._DestinationParentLock(),
            (0, 0, 0, 0),
        )

    def fail_write(*args: Any, **kwargs: Any) -> None:
        raise OSError("write failed")

    monkeypatch.setattr(holdout_module, "_write_commitment_under_lock", fail_write)
    with pytest.raises(DukascopyHoldoutCommitmentError, match="partial create"):
        _seal(fixture)

    invalid = fixture.destination.with_name("invalid.jsonl")
    invalid.write_text('{"status":"SEALED"}\n', encoding="utf-8")
    with pytest.raises(DukascopyHoldoutCommitmentError, match="invalid sealed"):
        _read(fixture, path=invalid)

    valid_commitment = prepared.commitment
    noncanonical = fixture.destination.with_name("noncanonical.jsonl")
    noncanonical.write_text(
        json.dumps(valid_commitment.model_dump(mode="json", exclude_computed_fields=True)) + "\n",
        encoding="utf-8",
    )
    with pytest.raises(DukascopyHoldoutCommitmentError, match="not canonical"):
        _read(fixture, path=noncanonical)

    def fail_commitment_read(path: Path) -> bytes:
        if path == invalid:
            raise OSError("read failed")
        raise AssertionError("unexpected commitment read")

    monkeypatch.setattr(holdout_module, "_read_anchored_commitment_bytes", fail_commitment_read)
    with pytest.raises(DukascopyHoldoutCommitmentError, match="cannot read holdout"):
        _read(fixture, path=invalid, expected_sha256="a" * 64)


def test_wrong_source_metadata_hashes_and_public_wrapper_are_guarded(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    fixture = _build_fixture(tmp_path)
    with pytest.raises(DukascopyHoldoutCommitmentError, match="source plan SHA-256"):
        _seal_request(
            fixture,
            pins=fixture.pins.model_copy(update={"source_plan_file_sha256": "f" * 64}),
        )
    with pytest.raises(DukascopyHoldoutCommitmentError, match="batch manifest SHA-256"):
        _seal_request(
            fixture,
            pins=fixture.pins.model_copy(update={"source_batch_manifest_sha256": "f" * 64}),
        )

    returned_result = _seal_result(fixture)
    returned = returned_result.commitment
    captured: dict[str, Any] = {}

    def fake_private(*args: Any, **kwargs: Any) -> DukascopyHoldoutSealResult:
        captured["args"] = args
        captured.update(kwargs)
        return returned_result

    monkeypatch.setattr(
        holdout_module, "_seal_dukascopy_holdout_commitment_with_pins", fake_private
    )
    assert (
        holdout_module.seal_dukascopy_holdout_commitment(
            Path("repository"),
            "a" * 40,
            fixture.sealed_at,
        )
        == returned_result
    )
    production_pins = captured["pins"]
    assert captured["args"][2:6] == (
        Path(production_pins.canonical_batch_directory),
        Path(production_pins.materialized_dataset_directory),
        Path(production_pins.validation_report_path),
        Path(holdout_module.PROPOSED_HOLDOUT_COMMITMENT_PATH),
    )

    captured.clear()

    def fake_reader(*args: Any, **kwargs: Any) -> DukascopySealedHoldoutCommitmentV1:
        captured.update(kwargs)
        return returned

    monkeypatch.setattr(holdout_module, "_read_dukascopy_holdout_commitment_with_pins", fake_reader)
    monkeypatch.setattr(holdout_module, "_running_code_repository_root", lambda: fixture.repository)
    assert (
        holdout_module.read_dukascopy_holdout_commitment(
            Path("output"), "b" * 64, fixture.repository_commit
        )
        == returned
    )
    assert captured["pins"].commitment_path == holdout_module.PROPOSED_HOLDOUT_COMMITMENT_PATH


def test_read_only_verifier_cli_uses_frozen_path_and_reviewed_digest(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    fixture = _build_fixture(tmp_path)
    result = _seal_result(fixture)
    verifier = _load_script("verify_dukascopy_holdout_commitment.py")
    captured: dict[str, Any] = {}

    def fake_reader(
        path: Path,
        expected_file_sha256: str,
        expected_commitment_repository_commit: str,
    ) -> DukascopySealedHoldoutCommitmentV1:
        captured.update(
            path=path,
            expected_file_sha256=expected_file_sha256,
            expected_commitment_repository_commit=expected_commitment_repository_commit,
        )
        return result.commitment

    monkeypatch.setattr(verifier, "read_dukascopy_holdout_commitment", fake_reader)
    arguments = [
        "--reviewed-file-sha256",
        result.commitment_file_sha256,
        "--expected-gate-repository-commit",
        fixture.repository_commit,
    ]
    assert verifier.main(arguments) == 0
    output = json.loads(capsys.readouterr().out)

    assert captured == {
        "path": Path(holdout_module.PROPOSED_HOLDOUT_COMMITMENT_PATH),
        "expected_file_sha256": result.commitment_file_sha256,
        "expected_commitment_repository_commit": fixture.repository_commit,
    }
    assert output["holdout_commitment_verified"] is True
    assert output["reviewed_file_sha256"] == result.commitment_file_sha256
    assert output["holdout_payload_read"] is False

    def fail_reader(*args: Any, **kwargs: Any) -> DukascopySealedHoldoutCommitmentV1:
        raise DukascopyHoldoutCommitmentError("rejected fixture")

    monkeypatch.setattr(verifier, "read_dukascopy_holdout_commitment", fail_reader)
    assert verifier.main(arguments) == 2
    assert json.loads(capsys.readouterr().out) == {
        "holdout_commitment_verified": False,
        "error": "rejected fixture",
    }


def test_generic_holdout_ledger_cannot_touch_reserved_commitment_artifact(
    tmp_path: Path,
) -> None:
    fixture = _build_fixture(tmp_path)
    ledger = HoldoutLedger(fixture.destination)
    for operation in (
        lambda: ledger.read(),
        lambda: ledger.seal(
            dataset_manifest_sha256="a" * 64,
            holdout_indices=tuple(range(522, 574)),
            sealed_at=fixture.sealed_at,
        ),
        lambda: ledger.open(purpose="not authorized", opened_at=fixture.sealed_at),
    ):
        with pytest.raises(AuditError, match="reserved Dukascopy"):
            operation()
    assert not fixture.destination.exists()

    _seal(fixture)
    with pytest.raises(AuditError, match="reserved Dukascopy"):
        ledger.read()
    with pytest.raises(AuditError, match="reserved Dukascopy"):
        ledger.open(purpose="still not authorized", opened_at=fixture.sealed_at)
    with pytest.raises(AuditError, match="reserved Dukascopy"):
        HoldoutLedger(fixture.destination.with_name("HOLDOUT-COMMITMENT.JSONL.")).read()


@pytest.mark.parametrize(
    ("mutation", "use_forged_digest", "match"),
    [
        ("run", True, "frozen pins"),
        ("path", True, "frozen pins"),
        ("commit", True, "frozen pins"),
        ("hash", True, "frozen pins"),
        ("partition", False, "externally reviewed digest"),
    ],
)
def test_reader_rejects_canonical_forged_replacement_records(
    tmp_path: Path,
    mutation: str,
    use_forged_digest: bool,
    match: str,
) -> None:
    fixture = _build_fixture(tmp_path)
    _seal(fixture)
    reviewed_digest = sha256_file(fixture.destination)
    document = json.loads(fixture.destination.read_text(encoding="utf-8"))
    if mutation == "run":
        document["canonical_batch_run_id"] = str(uuid4())
    elif mutation == "path":
        document["canonical_batch_directory"] = str(fixture.batch.with_name("forged"))
    elif mutation == "commit":
        document["commitment_repository_commit"] = "b" * 40
    elif mutation == "hash":
        document["source_batch_manifest_sha256"] = "f" * 64
    else:
        document["partitions"][0]["source_ticks_sha256"] = "f" * 64
    fixture.destination.write_text(
        json.dumps(document, sort_keys=True, separators=(",", ":")) + "\n",
        encoding="utf-8",
        newline="",
    )
    forged_digest = sha256_file(fixture.destination)
    with pytest.raises(DukascopyHoldoutCommitmentError, match=match):
        _read(
            fixture,
            expected_sha256=forged_digest if use_forged_digest else reviewed_digest,
        )


def test_reader_requires_well_formed_reviewed_digest_and_repository_commit(tmp_path: Path) -> None:
    fixture = _build_fixture(tmp_path)
    _seal(fixture)
    with pytest.raises(DukascopyHoldoutCommitmentError, match="64 lowercase hex"):
        _read(fixture, expected_sha256="bad")
    with pytest.raises(DukascopyHoldoutCommitmentError, match="40 lowercase hex"):
        _read(fixture, expected_repository_commit="bad")
