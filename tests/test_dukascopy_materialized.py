from __future__ import annotations

import csv
import gzip
import io
import json
import os
import shutil
import subprocess
from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any, cast
from uuid import UUID

import pytest
from pydantic import ValidationError

import kairos.data.dukascopy_materialized as materialized_module
from kairos.data.dukascopy_batch import (
    DukascopyBatchManifestV1,
    DukascopyBatchPartitionV1,
    DukascopyPartitionManifestV1,
    build_dukascopy_acquisition_plan,
    write_dukascopy_acquisition_plan,
)
from kairos.data.dukascopy_canonical import canonical_decision_bytes
from kairos.data.dukascopy_derived import (
    APPROVED_FROM_UTC,
    APPROVED_TO_EXCLUSIVE_UTC,
    DEVELOPMENT_TO_EXCLUSIVE_UTC,
    EXPECTED_HOLDOUT_PARTITIONS,
    EXPECTED_INCLUDED_PARTITIONS,
    EXPECTED_SOURCE_PARTITIONS,
    HOLDOUT_FROM_UTC,
    DukascopyDerivedLineagePlanV1,
    DukascopyDerivedPartitionAction,
    DukascopyDerivedPartitionLineageV1,
    DukascopyPartitionResearchRole,
    DukascopyQuarantineTransformV1,
    DukascopySourceIntegrityState,
    write_dukascopy_derived_lineage_plan,
)
from kairos.data.dukascopy_jforex import EXPECTED_HEADER
from kairos.data.dukascopy_materialized import (
    CANONICAL_QUARANTINE_FROM_UTC,
    CANONICAL_QUARANTINE_PARTITION_ID,
    CANONICAL_QUARANTINE_TO_EXCLUSIVE_UTC,
    DukascopyMaterializationInputError,
    DukascopyMaterializationPinsV1,
    DukascopyMaterializationPreflightV1,
    DukascopyMaterializedDatasetManifestV1,
    DukascopyMaterializedDatasetValidationReportV1,
    DukascopyMaterializedPartitionV1,
    _expected_decision,
    _load_json_contract,
    _load_source_metadata,
    _parse_decimal,
    _parse_epoch,
    _parse_event_time,
    _safe_path,
    _validate_ticks,
    _verify_lineage_pins,
    _verify_manifest_pins,
    _verify_preflight_source_metadata,
    _write_manifest,
    _write_quarantined_ticks,
    materialize_dukascopy_canonical_dataset,
    preflight_dukascopy_canonical_dataset,
    validate_dukascopy_materialized_dataset,
    write_dukascopy_materialized_validation_report,
)
from kairos.data.manifest import sha256_file

RUN_ID = UUID("a050ef31-1133-4afe-b833-aecfc0cb6a1a")
OTHER_RUN_ID = UUID("ea2f9510-7f20-4c6a-b3f7-c5c04c499685")
QUARANTINED_ROWS = 5_536
HEX_A = "a" * 64
HEX_B = "b" * 64
HEX_C = "c" * 64
SOURCE_INTERVAL = "20150105_20260105_p7d"


@dataclass(frozen=True)
class Fixture:
    source: Path
    lineage: Path
    decision: Path
    dataset: Path
    pins: DukascopyMaterializationPinsV1


def _iso(value: datetime) -> str:
    return value.astimezone(UTC).isoformat(timespec="milliseconds").replace("+00:00", "Z")


def _row(sequence: int, value: datetime) -> tuple[str, ...]:
    epoch = int(value.timestamp() * 1000)
    return (str(sequence), str(epoch), _iso(value), "EUR/USD", "1.1", "1.2", "1", "1")


def _ticks_bytes(rows: list[tuple[str, ...]]) -> bytes:
    raw = io.StringIO(newline="")
    writer = csv.writer(raw, lineterminator="\n")
    writer.writerow(EXPECTED_HEADER)
    writer.writerows(rows)
    output = io.BytesIO()
    with gzip.GzipFile(fileobj=output, mode="wb", mtime=0) as stream:
        stream.write(raw.getvalue().encode())
    return output.getvalue()


def _write_json(path: Path, model: object) -> str:
    rendered = model.model_dump_json(indent=2, exclude_computed_fields=True) + "\n"  # type: ignore[attr-defined]
    path.write_text(rendered, encoding="utf-8", newline="")
    return sha256_file(path)


def _build_fixture(root: Path) -> Fixture:
    source = root / "raw" / SOURCE_INTERVAL / str(RUN_ID)
    source.mkdir(parents=True)
    plan = build_dukascopy_acquisition_plan(
        APPROVED_FROM_UTC, APPROVED_TO_EXCLUSIVE_UTC, partition_days=7
    )
    assert len(plan.partitions) == EXPECTED_SOURCE_PARTITIONS
    plan_hash = write_dukascopy_acquisition_plan(source / "acquisition-plan.json", plan)
    summaries: list[DukascopyBatchPartitionV1] = []
    lineage_entries: list[DukascopyDerivedPartitionLineageV1] = []
    included_source_count = 0
    total_source_count = 0
    started = datetime(2026, 1, 1, tzinfo=UTC)

    for partition in plan.partitions:
        holdout = partition.partition_index >= EXPECTED_INCLUDED_PARTITIONS
        if holdout:
            callbacks = 1
            first = partition.requested_from_utc + timedelta(seconds=1)
            summaries.append(
                DukascopyBatchPartitionV1(
                    partition_index=partition.partition_index,
                    partition_id=partition.partition_id,
                    ticks_path=f"partitions/{partition.partition_id}/ticks.csv.gz",
                    manifest_path=f"partitions/{partition.partition_id}/partition-manifest.json",
                    ticks_size_bytes=1,
                    ticks_sha256=HEX_A,
                    partition_manifest_sha256=HEX_B,
                    callback_count=callbacks,
                    first_event_time_utc=first,
                    last_event_time_utc=first,
                    all_data_loaded=True,
                )
            )
            total_source_count += callbacks
            continue

        if partition.partition_id == CANONICAL_QUARANTINE_PARTITION_ID:
            rows = [_row(1, partition.requested_from_utc + timedelta(seconds=1))]
            rows.extend(
                _row(index + 2, CANONICAL_QUARANTINE_FROM_UTC + timedelta(milliseconds=index))
                for index in range(QUARANTINED_ROWS)
            )
            rows.append(_row(QUARANTINED_ROWS + 2, CANONICAL_QUARANTINE_TO_EXCLUSIVE_UTC))
            action = DukascopyDerivedPartitionAction.EXCLUDE_HALF_OPEN_INTERVAL
        else:
            rows = [_row(1, partition.requested_from_utc + timedelta(seconds=1))]
            action = DukascopyDerivedPartitionAction.PASS_THROUGH
        callbacks = len(rows)
        included_source_count += callbacks
        total_source_count += callbacks
        payload_dir = source / "partitions" / partition.partition_id
        payload_dir.mkdir(parents=True)
        ticks = payload_dir / "ticks.csv.gz"
        ticks.write_bytes(_ticks_bytes(rows))
        ticks_hash = sha256_file(ticks)
        first_time = datetime.fromtimestamp(int(rows[0][1]) / 1000, tz=UTC)
        last_time = datetime.fromtimestamp(int(rows[-1][1]) / 1000, tz=UTC)
        partition_manifest = DukascopyPartitionManifestV1(
            schema_version="dukascopy_jforex_partition.v1",
            source="dukascopy-jforex-history",
            instrument="EUR/USD",
            batch_run_id=RUN_ID,
            plan_file_sha256=plan_hash,
            partition_index=partition.partition_index,
            partition_id=partition.partition_id,
            requested_from_utc=partition.requested_from_utc,
            requested_to_exclusive_utc=partition.requested_to_exclusive_utc,
            requested_to_inclusive_utc=partition.requested_to_inclusive_utc,
            acquisition_started_utc=started,
            acquisition_finished_utc=started,
            jforex_version="fixture",
            jforex_api_version="fixture",
            loading_progress_start=0,
            loading_progress_end=100,
            loading_progress_position=100,
            all_data_loaded=True,
            callback_count=callbacks,
            first_event_time_utc=first_time,
            last_event_time_utc=last_time,
            ticks_file="ticks.csv.gz",
            ticks_size_bytes=ticks.stat().st_size,
            ticks_sha256=ticks_hash,
            content_encoding="gzip+utf-8-csv",
            notes="Synthetic contract fixture.",
        )
        manifest_path = payload_dir / "partition-manifest.json"
        manifest_hash = _write_json(manifest_path, partition_manifest)
        summaries.append(
            DukascopyBatchPartitionV1(
                partition_index=partition.partition_index,
                partition_id=partition.partition_id,
                ticks_path=f"partitions/{partition.partition_id}/ticks.csv.gz",
                manifest_path=f"partitions/{partition.partition_id}/partition-manifest.json",
                ticks_size_bytes=ticks.stat().st_size,
                ticks_sha256=ticks_hash,
                partition_manifest_sha256=manifest_hash,
                callback_count=callbacks,
                first_event_time_utc=first_time,
                last_event_time_utc=last_time,
                all_data_loaded=True,
            )
        )
        derived_count = callbacks - (
            QUARANTINED_ROWS if action is not DukascopyDerivedPartitionAction.PASS_THROUGH else 0
        )
        role = (
            DukascopyPartitionResearchRole.DEVELOPMENT
            if partition.requested_to_exclusive_utc <= DEVELOPMENT_TO_EXCLUSIVE_UTC
            else DukascopyPartitionResearchRole.PRE_HOLDOUT_VALIDATION
        )
        lineage_entries.append(
            DukascopyDerivedPartitionLineageV1(
                partition_index=partition.partition_index,
                partition_id=partition.partition_id,
                requested_from_utc=partition.requested_from_utc,
                requested_to_exclusive_utc=partition.requested_to_exclusive_utc,
                research_role=role,
                action=action,
                source_ticks_path=summaries[-1].ticks_path,
                source_ticks_size_bytes=ticks.stat().st_size,
                source_ticks_sha256=ticks_hash,
                source_manifest_path=summaries[-1].manifest_path,
                source_manifest_sha256=manifest_hash,
                source_integrity_state=DukascopySourceIntegrityState.TICKS_SHA256_VERIFIED,
                source_callback_count=callbacks,
                derived_callback_count=derived_count,
            )
        )

    batch = DukascopyBatchManifestV1(
        schema_version="dukascopy_jforex_batch.v1",
        source="dukascopy-jforex-history",
        instrument="EUR/USD",
        batch_run_id=RUN_ID,
        plan_file="acquisition-plan.json",
        plan_file_sha256=plan_hash,
        requested_from_utc=APPROVED_FROM_UTC,
        requested_to_exclusive_utc=APPROVED_TO_EXCLUSIVE_UTC,
        partition_days=7,
        compression="GZIP",
        acquisition_started_utc=started,
        acquisition_finished_utc=started,
        jforex_version="fixture",
        jforex_api_version="fixture",
        all_partitions_loaded=True,
        partition_count=EXPECTED_SOURCE_PARTITIONS,
        total_callback_count=total_source_count,
        partitions=tuple(summaries),
    )
    batch_hash = _write_json(source / "batch-manifest.json", batch)
    derived_count = included_source_count - QUARANTINED_ROWS
    lineage = DukascopyDerivedLineagePlanV1(
        source_batch_run_id=RUN_ID,
        source_batch_manifest_sha256=batch_hash,
        source_plan_file_sha256=plan_hash,
        source_plan_contract_sha256=plan.plan_contract_sha256,
        adjudication_report_sha256=HEX_A,
        anomaly_registry_file_sha256=HEX_B,
        anomaly_registry_contract_sha256=HEX_C,
        approved_from_utc=APPROVED_FROM_UTC,
        development_to_exclusive_utc=DEVELOPMENT_TO_EXCLUSIVE_UTC,
        holdout_from_utc=HOLDOUT_FROM_UTC,
        approved_to_exclusive_utc=APPROVED_TO_EXCLUSIVE_UTC,
        source_partition_count=EXPECTED_SOURCE_PARTITIONS,
        included_partition_count=EXPECTED_INCLUDED_PARTITIONS,
        sealed_holdout_partition_count=EXPECTED_HOLDOUT_PARTITIONS,
        source_batch_callback_count=total_source_count,
        source_batch_after_quarantine_callback_count=total_source_count - QUARANTINED_ROWS,
        included_source_callback_count=included_source_count,
        derived_callback_count=derived_count,
        quarantine_transform=DukascopyQuarantineTransformV1(
            anomaly_id="fixture-anomaly",
            partition_id=CANONICAL_QUARANTINE_PARTITION_ID,
            quarantine_from_utc=CANONICAL_QUARANTINE_FROM_UTC,
            quarantine_to_exclusive_utc=CANONICAL_QUARANTINE_TO_EXCLUSIVE_UTC,
            excluded_row_count=QUARANTINED_ROWS,
        ),
        partitions=tuple(lineage_entries),
    )
    lineage_path = root / "lineage.json"
    lineage_hash = write_dukascopy_derived_lineage_plan(lineage_path, lineage)
    provisional = DukascopyMaterializationPinsV1(
        canonical_batch_run_id=RUN_ID,
        corroborating_batch_run_id=OTHER_RUN_ID,
        canonical_decision_file_sha256=HEX_A,
        comparison_report_sha256=HEX_B,
        lineage_plan_sha256=lineage_hash,
        lineage_contract_sha256=lineage.lineage_contract_sha256,
        canonical_decision_contract_sha256=_expected_decision(
            DukascopyMaterializationPinsV1(
                canonical_decision_file_sha256=HEX_A,
                comparison_report_sha256=HEX_B,
                lineage_plan_sha256=lineage_hash,
                lineage_contract_sha256=lineage.lineage_contract_sha256,
                canonical_decision_contract_sha256=HEX_C,
                source_batch_manifest_sha256=batch_hash,
                source_plan_file_sha256=plan_hash,
                source_batch_callback_count=total_source_count,
                included_source_callback_count=included_source_count,
                derived_callback_count=derived_count,
            )
        ).decision_contract_sha256,
        source_batch_manifest_sha256=batch_hash,
        source_plan_file_sha256=plan_hash,
        source_batch_callback_count=total_source_count,
        included_source_callback_count=included_source_count,
        derived_callback_count=derived_count,
    )
    decision = _expected_decision(provisional)
    decision_path = root / "decision.json"
    decision_path.write_bytes(canonical_decision_bytes(decision).replace(b"\n", b"\r\n"))
    pins = provisional.model_copy(
        update={"canonical_decision_file_sha256": sha256_file(decision_path)}
    )
    dataset = root / "dataset"
    materialize_dukascopy_canonical_dataset(source, lineage_path, decision_path, dataset, pins=pins)
    return Fixture(source, lineage_path, decision_path, dataset, pins)


@pytest.fixture(scope="module")
def fixture(tmp_path_factory: pytest.TempPathFactory) -> Fixture:
    return _build_fixture(tmp_path_factory.mktemp("dukascopy-materialized"))


def _clone_dataset(fixture: Fixture, tmp_path: Path) -> Path:
    destination = tmp_path / "dataset"
    shutil.copytree(fixture.dataset, destination)
    return destination


def _git(repository: Path, *arguments: str) -> str:
    completed = subprocess.run(
        ["git", "-C", str(repository), *arguments],
        check=True,
        capture_output=True,
        text=True,
        encoding="utf-8",
    )
    return completed.stdout.strip()


@pytest.fixture(scope="module")
def preflight_repository(tmp_path_factory: pytest.TempPathFactory) -> tuple[Path, str]:
    repository = tmp_path_factory.mktemp("dukascopy-preflight-repository")
    _git(repository, "init", "--quiet")
    _git(repository, "config", "user.name", "KAIROS Tests")
    _git(repository, "config", "user.email", "tests@example.invalid")
    _git(repository, "config", "core.autocrlf", "false")
    (repository / "tracked.txt").write_text("read-only preflight fixture\n", encoding="utf-8")
    _git(repository, "add", "tracked.txt")
    _git(repository, "commit", "--quiet", "-m", "preflight fixture")
    return repository, _git(repository, "rev-parse", "HEAD")


def _run_preflight(
    fixture: Fixture,
    repository: Path,
    commit: str,
    output: Path,
    validation_report: Path,
    *,
    source: Path | None = None,
    lineage: Path | None = None,
    decision: Path | None = None,
    pins: DukascopyMaterializationPinsV1 | None = None,
) -> DukascopyMaterializationPreflightV1:
    active_source = source or fixture.source
    return preflight_dukascopy_canonical_dataset(
        repository,
        commit,
        active_source.parents[1],
        active_source,
        lineage or fixture.lineage,
        decision or fixture.decision,
        output,
        validation_report,
        pins=pins or fixture.pins,
    )


def _tree_snapshot(root: Path) -> tuple[tuple[str, int, str], ...]:
    return tuple(
        (str(path.relative_to(root)), path.stat().st_size, sha256_file(path))
        for path in sorted(item for item in root.rglob("*") if item.is_file())
    )


def test_preflight_is_read_only_and_never_opens_tick_payloads(
    fixture: Fixture,
    preflight_repository: tuple[Path, str],
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    repository, commit = preflight_repository
    output = tmp_path / "derived" / "dataset"
    validation_report = tmp_path / "validation" / "independent-validation-report.json"
    before = _tree_snapshot(fixture.source)
    original_open = Path.open
    opened_payloads: list[Path] = []

    def guarded_open(path: Path, *args: Any, **kwargs: Any) -> Any:
        if path.name == "ticks.csv.gz":
            opened_payloads.append(path)
            raise AssertionError(f"preflight opened a tick payload: {path}")
        return original_open(path, *args, **kwargs)

    monkeypatch.setattr(Path, "open", guarded_open)
    report = _run_preflight(fixture, repository, commit, output, validation_report)
    monkeypatch.undo()

    assert report.preflight_passed
    assert report.repository_commit == commit
    assert report.repository_clean
    assert report.canonical_decision_serialization == "LEGACY_WINDOWS_CRLF_EQUIVALENT"
    assert report.canonical_decision_file_sha256 == fixture.pins.canonical_decision_file_sha256
    assert report.canonical_batch_run_id == RUN_ID
    assert report.corroborating_batch_run_id == OTHER_RUN_ID
    assert report.revision_status == "BYTE_IDENTICAL"
    assert report.byte_identical_partition_count == 574
    assert report.source_plan_partition_metadata_count == 574
    assert report.source_batch_partition_metadata_count == 574
    assert report.included_partition_count == 522
    assert report.sealed_holdout_partition_count == 52
    assert report.quarantined_row_count == 5_536
    assert report.raw_evidence_action == "PRESERVE_BOTH_UNCHANGED"
    assert report.holdout_action == "DO_NOT_READ_OR_MATERIALIZE"
    assert report.source_payload_read is False
    assert report.holdout_payload_read is False
    assert report.filesystem_changes_performed is False
    assert report.materialization_authorized is True
    assert report.production_materialization_executed is False
    assert report.separate_materialization_review_required is True
    assert report.performance_research_ready is False
    assert not opened_payloads
    assert not output.exists()
    assert not validation_report.exists()
    assert _tree_snapshot(fixture.source) == before
    assert len(list((fixture.source / "partitions").iterdir())) == 522
    assert _git(repository, "status", "--porcelain=v1", "--untracked-files=all") == ""


@pytest.mark.parametrize(
    ("expected_commit", "message"),
    [
        ("not-a-commit", "lowercase 40-character SHA"),
        ("0" * 40, "repository HEAD"),
    ],
)
def test_preflight_rejects_invalid_or_wrong_repository_commit_before_inputs(
    preflight_repository: tuple[Path, str],
    expected_commit: str,
    message: str,
) -> None:
    repository, _ = preflight_repository
    unused = Path("unused")
    with pytest.raises(DukascopyMaterializationInputError, match=message):
        preflight_dukascopy_canonical_dataset(
            repository,
            expected_commit,
            unused,
            unused,
            unused,
            unused,
            unused,
            unused,
        )


def test_preflight_rejects_dirty_or_non_repository(
    fixture: Fixture,
    preflight_repository: tuple[Path, str],
    tmp_path: Path,
) -> None:
    repository, commit = preflight_repository
    dirty = repository / "untracked.txt"
    dirty.write_text("dirty\n", encoding="utf-8")
    try:
        with pytest.raises(DukascopyMaterializationInputError, match="repository is not clean"):
            _run_preflight(
                fixture,
                repository,
                commit,
                tmp_path / "output",
                tmp_path / "report.json",
            )
    finally:
        dirty.unlink()

    not_repository = tmp_path / "not-repository"
    not_repository.mkdir()
    with pytest.raises(DukascopyMaterializationInputError, match="cannot inspect repository"):
        _run_preflight(
            fixture,
            not_repository,
            commit,
            tmp_path / "other-output",
            tmp_path / "other-report.json",
        )


def test_preflight_requires_exact_repository_root(
    fixture: Fixture,
    preflight_repository: tuple[Path, str],
    tmp_path: Path,
) -> None:
    repository, commit = preflight_repository
    nested = repository / "nested"
    nested.mkdir()
    try:
        with pytest.raises(DukascopyMaterializationInputError, match="exact Git worktree"):
            _run_preflight(
                fixture,
                nested,
                commit,
                tmp_path / "output",
                tmp_path / "report.json",
            )
    finally:
        nested.rmdir()


@pytest.mark.parametrize(
    ("set_flag", "clear_flag"),
    [
        ("--assume-unchanged", "--no-assume-unchanged"),
        ("--skip-worktree", "--no-skip-worktree"),
    ],
)
def test_preflight_rejects_hidden_repository_index_flags(
    fixture: Fixture,
    preflight_repository: tuple[Path, str],
    tmp_path: Path,
    set_flag: str,
    clear_flag: str,
) -> None:
    repository, commit = preflight_repository
    _git(repository, "update-index", set_flag, "tracked.txt")
    try:
        with pytest.raises(DukascopyMaterializationInputError, match="repository index contains"):
            _run_preflight(
                fixture,
                repository,
                commit,
                tmp_path / "output",
                tmp_path / "report.json",
            )
    finally:
        _git(repository, "update-index", clear_flag, "tracked.txt")


@pytest.mark.parametrize("missing_kind", ["lineage", "decision", "batch-manifest", "ticks"])
def test_preflight_rejects_missing_evidence(
    fixture: Fixture,
    preflight_repository: tuple[Path, str],
    tmp_path: Path,
    missing_kind: str,
) -> None:
    repository, commit = preflight_repository
    source = fixture.source
    lineage = fixture.lineage
    decision = fixture.decision
    if missing_kind == "lineage":
        lineage = tmp_path / "missing-lineage.json"
    elif missing_kind == "decision":
        decision = tmp_path / "missing-decision.json"
    else:
        source = tmp_path / "raw" / SOURCE_INTERVAL / str(RUN_ID)
        shutil.copytree(fixture.source, source)
        if missing_kind == "batch-manifest":
            (source / "batch-manifest.json").unlink()
        else:
            next((source / "partitions").glob("*/ticks.csv.gz")).unlink()
    with pytest.raises(DukascopyMaterializationInputError, match=r"missing|cannot resolve"):
        _run_preflight(
            fixture,
            repository,
            commit,
            tmp_path / "output",
            tmp_path / "report.json",
            source=source,
            lineage=lineage,
            decision=decision,
        )


@pytest.mark.parametrize("existing_kind", ["output", "validation-report"])
def test_preflight_rejects_existing_destinations(
    fixture: Fixture,
    preflight_repository: tuple[Path, str],
    tmp_path: Path,
    existing_kind: str,
) -> None:
    repository, commit = preflight_repository
    output = tmp_path / "output"
    report = tmp_path / "validation-report.json"
    if existing_kind == "output":
        output.mkdir()
    else:
        report.write_text("existing\n", encoding="utf-8")
    with pytest.raises(DukascopyMaterializationInputError, match="already exists"):
        _run_preflight(fixture, repository, commit, output, report)


@pytest.mark.parametrize("created_kind", ["output", "validation-report"])
def test_preflight_rechecks_destination_absence_before_returning(
    fixture: Fixture,
    preflight_repository: tuple[Path, str],
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    created_kind: str,
) -> None:
    repository, commit = preflight_repository
    output = tmp_path / "output"
    report = tmp_path / "validation-report.json"
    original_verify = materialized_module._verify_preflight_source_metadata

    def create_destination(*args: Any, **kwargs: Any) -> None:
        original_verify(*args, **kwargs)
        if created_kind == "output":
            output.mkdir()
        else:
            report.write_text("concurrent creation\n", encoding="utf-8")

    monkeypatch.setattr(
        materialized_module, "_verify_preflight_source_metadata", create_destination
    )
    with pytest.raises(DukascopyMaterializationInputError, match="already exists"):
        _run_preflight(fixture, repository, commit, output, report)


@pytest.mark.parametrize("destination", ["output", "validation-report"])
def test_preflight_rejects_raw_and_holdout_destination_paths(
    fixture: Fixture,
    preflight_repository: tuple[Path, str],
    tmp_path: Path,
    destination: str,
) -> None:
    repository, commit = preflight_repository
    output = tmp_path / "output"
    report = tmp_path / "report.json"
    if destination == "output":
        output = fixture.source / "partitions" / "p00522_20250106_20250113" / "derived"
    else:
        report = fixture.source / "partitions" / "p00522_20250106_20250113" / "report.json"
    with pytest.raises(DukascopyMaterializationInputError, match="raw or holdout storage"):
        _run_preflight(fixture, repository, commit, output, report)


def test_preflight_rejects_wrong_batch_name_repository_output_and_raw_evidence(
    fixture: Fixture,
    preflight_repository: tuple[Path, str],
    tmp_path: Path,
) -> None:
    repository, commit = preflight_repository
    wrong_batch = tmp_path / "raw" / SOURCE_INTERVAL / "wrong-batch"
    shutil.copytree(fixture.source, wrong_batch)
    with pytest.raises(DukascopyMaterializationInputError, match="pinned interval and UUID"):
        _run_preflight(
            fixture,
            repository,
            commit,
            tmp_path / "wrong-batch-output",
            tmp_path / "wrong-batch-report.json",
            source=wrong_batch,
        )

    with pytest.raises(DukascopyMaterializationInputError, match="overlaps the repository"):
        _run_preflight(
            fixture,
            repository,
            commit,
            repository / "derived-output",
            tmp_path / "repository-report.json",
        )

    raw_lineage = fixture.source / "lineage-evidence.json"
    shutil.copyfile(fixture.lineage, raw_lineage)
    try:
        with pytest.raises(DukascopyMaterializationInputError, match="outside raw storage"):
            _run_preflight(
                fixture,
                repository,
                commit,
                tmp_path / "raw-evidence-output",
                tmp_path / "raw-evidence-report.json",
                lineage=raw_lineage,
            )
    finally:
        raw_lineage.unlink()


def test_preflight_rejects_path_escape_overlap_and_invalid_parent(
    fixture: Fixture,
    preflight_repository: tuple[Path, str],
    tmp_path: Path,
) -> None:
    repository, commit = preflight_repository
    with pytest.raises(DukascopyMaterializationInputError, match="absolute path"):
        _run_preflight(
            fixture, repository, commit, Path("relative-output"), tmp_path / "report.json"
        )
    traversal = tmp_path / "safe" / ".." / "escaped-output"
    with pytest.raises(DukascopyMaterializationInputError, match="parent traversal"):
        _run_preflight(fixture, repository, commit, traversal, tmp_path / "other-report.json")
    output = tmp_path / "overlap"
    with pytest.raises(DukascopyMaterializationInputError, match="destinations overlap"):
        _run_preflight(fixture, repository, commit, output, output / "validation-report.json")
    blocker = tmp_path / "blocker"
    blocker.write_text("not a directory\n", encoding="utf-8")
    with pytest.raises(DukascopyMaterializationInputError, match="not a directory"):
        _run_preflight(
            fixture,
            repository,
            commit,
            blocker / "dataset",
            tmp_path / "final-report.json",
        )


def test_preflight_helpers_fail_closed_on_type_resolution_and_git_errors(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    file_path = tmp_path / "file"
    file_path.write_text("file\n", encoding="utf-8")
    directory = tmp_path / "directory"
    directory.mkdir()
    with pytest.raises(DukascopyMaterializationInputError, match="not a directory"):
        materialized_module._resolve_existing_path(file_path, "fixture", directory=True)
    with pytest.raises(DukascopyMaterializationInputError, match="not a file"):
        materialized_module._resolve_existing_path(directory, "fixture", directory=False)

    original_resolve = Path.resolve

    def failed_resolve(path: Path, strict: bool = False) -> Path:
        if path == tmp_path:
            raise OSError("resolution denied")
        return original_resolve(path, strict=strict)

    monkeypatch.setattr(Path, "resolve", failed_resolve)
    with pytest.raises(DukascopyMaterializationInputError, match="cannot resolve destination"):
        materialized_module._resolve_new_destination(tmp_path / "destination", "destination")
    monkeypatch.undo()

    def failed_git(*args: Any, **kwargs: Any) -> subprocess.CompletedProcess[str]:
        raise OSError("git unavailable")

    monkeypatch.setattr(materialized_module.subprocess, "run", failed_git)
    with pytest.raises(DukascopyMaterializationInputError, match="cannot inspect repository"):
        materialized_module._git_read(tmp_path, "status")


def test_preflight_rejects_symlink_escape_into_raw_storage(
    fixture: Fixture,
    preflight_repository: tuple[Path, str],
    tmp_path: Path,
) -> None:
    repository, commit = preflight_repository
    safe_root = tmp_path / "safe"
    safe_root.mkdir()
    link = safe_root / "escape"
    try:
        link.symlink_to(fixture.source.parent, target_is_directory=True)
    except OSError as exc:
        pytest.skip(f"directory symlinks are unavailable: {exc}")
    with pytest.raises(DukascopyMaterializationInputError, match="raw or holdout storage"):
        _run_preflight(
            fixture,
            repository,
            commit,
            link / "dataset",
            tmp_path / "report.json",
        )


@pytest.mark.skipif(os.name != "nt", reason="Windows junction semantics")
def test_preflight_rejects_junction_escape_into_raw_storage(
    fixture: Fixture,
    preflight_repository: tuple[Path, str],
    tmp_path: Path,
) -> None:
    repository, commit = preflight_repository
    safe_root = tmp_path / "junction-safe"
    safe_root.mkdir()
    junction = safe_root / "escape"
    created = subprocess.run(
        ["cmd", "/c", "mklink", "/J", str(junction), str(fixture.source.parent)],
        check=False,
        capture_output=True,
        text=True,
        encoding="utf-8",
    )
    if created.returncode != 0:
        pytest.skip(f"junction creation is unavailable: {created.stderr.strip()}")
    try:
        with pytest.raises(DukascopyMaterializationInputError, match="raw or holdout storage"):
            _run_preflight(
                fixture,
                repository,
                commit,
                junction / "dataset",
                tmp_path / "junction-report.json",
            )
    finally:
        junction.rmdir()


@pytest.mark.skipif(os.name != "nt", reason="Windows junction semantics")
def test_preflight_rejects_source_junction_before_payload_access(
    fixture: Fixture,
    preflight_repository: tuple[Path, str],
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    repository, commit = preflight_repository
    source = tmp_path / "raw" / SOURCE_INTERVAL / str(RUN_ID)
    shutil.copytree(fixture.source, source)
    included = next(
        path for path in (source / "partitions").iterdir() if path.name.startswith("p00000_")
    )
    holdout = source / "partitions" / "p00522_20250106_20250113"
    shutil.copytree(included, holdout)
    shutil.rmtree(included)
    created = subprocess.run(
        ["cmd", "/c", "mklink", "/J", str(included), str(holdout)],
        check=False,
        capture_output=True,
        text=True,
        encoding="utf-8",
    )
    if created.returncode != 0:
        pytest.skip(f"junction creation is unavailable: {created.stderr.strip()}")

    original_open = Path.open
    opened_payloads: list[Path] = []

    def guarded_open(path: Path, *args: Any, **kwargs: Any) -> Any:
        if path.name == "ticks.csv.gz":
            opened_payloads.append(path)
            raise AssertionError(f"preflight opened a tick payload: {path}")
        return original_open(path, *args, **kwargs)

    monkeypatch.setattr(Path, "open", guarded_open)
    try:
        with pytest.raises(DukascopyMaterializationInputError, match="junction"):
            _run_preflight(
                fixture,
                repository,
                commit,
                tmp_path / "output",
                tmp_path / "report.json",
                source=source,
            )
        assert not opened_payloads
    finally:
        included.rmdir()


def test_preflight_rejects_pinned_contract_and_decision_corruption(
    fixture: Fixture,
    preflight_repository: tuple[Path, str],
    tmp_path: Path,
) -> None:
    repository, commit = preflight_repository
    pin_cases = (
        ({"lineage_plan_sha256": HEX_A}, "lineage plan file SHA-256"),
        ({"lineage_contract_sha256": HEX_A}, "lineage contract SHA-256"),
        ({"canonical_decision_contract_sha256": HEX_A}, "decision contract SHA-256"),
    )
    for index, (updates, message) in enumerate(pin_cases):
        pins = fixture.pins.model_copy(update=updates)
        with pytest.raises(DukascopyMaterializationInputError, match=message):
            _run_preflight(
                fixture,
                repository,
                commit,
                tmp_path / f"pin-output-{index}",
                tmp_path / f"pin-report-{index}.json",
                pins=pins,
            )

    corrupted_decision = tmp_path / "corrupted-decision.json"
    corrupted_decision.write_bytes(b"not-json\r\n")
    corrupted_pins = fixture.pins.model_copy(
        update={"canonical_decision_file_sha256": sha256_file(corrupted_decision)}
    )
    with pytest.raises(DukascopyMaterializationInputError, match="not the exact canonical"):
        _run_preflight(
            fixture,
            repository,
            commit,
            tmp_path / "corrupt-output",
            tmp_path / "corrupt-report.json",
            decision=corrupted_decision,
            pins=corrupted_pins,
        )


def test_preflight_rejects_wrong_decision_hash_and_serialization(
    fixture: Fixture,
    preflight_repository: tuple[Path, str],
    tmp_path: Path,
) -> None:
    repository, commit = preflight_repository
    wrong_hash_pins = fixture.pins.model_copy(update={"canonical_decision_file_sha256": HEX_A})
    with pytest.raises(DukascopyMaterializationInputError, match="decision file SHA-256"):
        _run_preflight(
            fixture,
            repository,
            commit,
            tmp_path / "wrong-hash-output",
            tmp_path / "wrong-hash-report.json",
            pins=wrong_hash_pins,
        )

    lf_decision = tmp_path / "canonical-lf-decision.json"
    lf_decision.write_bytes(fixture.decision.read_bytes().replace(b"\r\n", b"\n"))
    lf_pins = fixture.pins.model_copy(
        update={"canonical_decision_file_sha256": sha256_file(lf_decision)}
    )
    with pytest.raises(DukascopyMaterializationInputError, match="serialization"):
        _run_preflight(
            fixture,
            repository,
            commit,
            tmp_path / "lf-output",
            tmp_path / "lf-report.json",
            decision=lf_decision,
            pins=lf_pins,
        )


@pytest.mark.parametrize(
    ("mutation", "message"),
    [
        (lambda d: d.update(source_partition_count=573), "approved partition counts"),
        (lambda d: d.update(included_partition_count=521), "approved partition counts"),
        (lambda d: d.update(sealed_holdout_partition_count=53), "approved partition counts"),
        (
            lambda d: d["quarantine_transform"].update(excluded_row_count=5535),
            "partition exclusion count",
        ),
    ],
)
def test_preflight_rejects_incorrect_lineage_counts(
    fixture: Fixture,
    preflight_repository: tuple[Path, str],
    tmp_path: Path,
    mutation: Callable[[dict[str, Any]], None],
    message: str,
) -> None:
    repository, commit = preflight_repository
    document = json.loads(fixture.lineage.read_text(encoding="utf-8"))
    mutation(document)
    changed_lineage = tmp_path / "changed-lineage.json"
    changed_lineage.write_text(json.dumps(document, indent=2) + "\n", encoding="utf-8")
    pins = fixture.pins.model_copy(update={"lineage_plan_sha256": sha256_file(changed_lineage)})
    with pytest.raises(DukascopyMaterializationInputError, match=message):
        _run_preflight(
            fixture,
            repository,
            commit,
            tmp_path / "output",
            tmp_path / "report.json",
            lineage=changed_lineage,
            pins=pins,
        )


def test_preflight_rejects_incorrect_quarantine_pin(
    fixture: Fixture,
    preflight_repository: tuple[Path, str],
    tmp_path: Path,
) -> None:
    repository, commit = preflight_repository
    pins = fixture.pins.model_copy(update={"quarantined_row_count": 5_535})
    with pytest.raises(DukascopyMaterializationInputError, match="quarantine row count"):
        _run_preflight(
            fixture,
            repository,
            commit,
            tmp_path / "output",
            tmp_path / "report.json",
            pins=pins,
        )


def test_preflight_metadata_count_and_holdout_substitution_fail_before_path_resolution(
    fixture: Fixture,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    lineage = DukascopyDerivedLineagePlanV1.model_validate_json(fixture.lineage.read_text())
    plan_by_index, batch_by_index = _load_source_metadata(fixture.source, lineage, fixture.pins)
    incomplete_plan = dict(plan_by_index)
    incomplete_plan.pop(EXPECTED_SOURCE_PARTITIONS - 1)
    with pytest.raises(DukascopyMaterializationInputError, match="574 metadata entries"):
        _verify_preflight_source_metadata(fixture.source, lineage, incomplete_plan, batch_by_index)

    incomplete_lineage = lineage.model_copy(update={"partitions": lineage.partitions[:-1]})
    with pytest.raises(DukascopyMaterializationInputError, match="exactly 522 partitions"):
        _verify_preflight_source_metadata(
            fixture.source, incomplete_lineage, plan_by_index, batch_by_index
        )

    with pytest.raises(DukascopyMaterializationInputError, match="source plan file changed"):
        _load_source_metadata(
            fixture.source,
            lineage,
            fixture.pins.model_copy(update={"source_plan_file_sha256": HEX_A}),
        )
    with pytest.raises(DukascopyMaterializationInputError, match="batch manifest changed"):
        _load_source_metadata(
            fixture.source,
            lineage,
            fixture.pins.model_copy(update={"source_batch_manifest_sha256": HEX_A}),
        )

    document = lineage.model_dump(mode="json", exclude_computed_fields=True)
    holdout = plan_by_index[EXPECTED_INCLUDED_PARTITIONS]
    document["partitions"][0]["source_ticks_path"] = (
        f"partitions/{holdout.partition_id}/ticks.csv.gz"
    )
    substituted = DukascopyDerivedLineagePlanV1.model_validate(document)

    def forbidden_safe_path(root: Path, relative: str) -> Path:
        raise AssertionError(f"unsafe path resolution was attempted: {root} / {relative}")

    monkeypatch.setattr(materialized_module, "_safe_path", forbidden_safe_path)
    with pytest.raises(DukascopyMaterializationInputError, match="source metadata mismatch"):
        _verify_preflight_source_metadata(
            fixture.source, substituted, plan_by_index, batch_by_index
        )


def test_preflight_rejects_changed_included_tick_size(
    fixture: Fixture,
    preflight_repository: tuple[Path, str],
    tmp_path: Path,
) -> None:
    repository, commit = preflight_repository
    source = tmp_path / "raw" / SOURCE_INTERVAL / str(RUN_ID)
    shutil.copytree(fixture.source, source)
    ticks = next((source / "partitions").glob("*/ticks.csv.gz"))
    ticks.write_bytes(ticks.read_bytes() + b"changed")
    with pytest.raises(DukascopyMaterializationInputError, match="tick size changed"):
        _run_preflight(
            fixture,
            repository,
            commit,
            tmp_path / "output",
            tmp_path / "report.json",
            source=source,
        )


def test_materializes_exact_scope_and_keeps_holdout_unread(fixture: Fixture) -> None:
    manifest = json.loads((fixture.dataset / "dataset-manifest.json").read_text())
    report = validate_dukascopy_materialized_dataset(fixture.dataset, pins=fixture.pins)
    assert manifest["included_partition_count"] == 522
    assert manifest["sealed_holdout_partition_count"] == 52
    assert manifest["quarantine_transform"]["excluded_row_count"] == 5_536
    assert len(manifest["partitions"]) == 522
    assert report.validation_passed
    assert report.validated_partition_count == 522
    assert report.quarantined_row_count == 5_536
    assert report.raw_evidence_read is False
    assert report.holdout_payload_read is False
    assert not any(path.name.startswith("p00522_") for path in fixture.dataset.rglob("*"))
    assert len(list((fixture.source / "partitions").iterdir())) == 522


def test_source_paths_fail_closed(fixture: Fixture, tmp_path: Path) -> None:
    with pytest.raises(DukascopyMaterializationInputError, match="unsafe source path"):
        _safe_path(fixture.source, "../escape")
    source = tmp_path / "source"
    shutil.copytree(fixture.source, source)
    ticks = next((source / "partitions").glob("*/ticks.csv.gz"))
    target = next(path for path in (source / "partitions").glob("*/ticks.csv.gz") if path != ticks)
    ticks.unlink()
    try:
        ticks.symlink_to(target)
    except OSError as exc:
        pytest.skip(f"file symlinks are unavailable: {exc}")
    with pytest.raises(DukascopyMaterializationInputError, match="symbolic link"):
        materialize_dukascopy_canonical_dataset(
            source, fixture.lineage, fixture.decision, tmp_path / "output", pins=fixture.pins
        )


@pytest.mark.parametrize("kind", ["manifest", "ticks"])
def test_source_manifest_and_hash_tampering_fail_closed(
    fixture: Fixture, tmp_path: Path, kind: str
) -> None:
    source = tmp_path / "source"
    shutil.copytree(fixture.source, source)
    pattern = "*/partition-manifest.json" if kind == "manifest" else "*/ticks.csv.gz"
    path = next((source / "partitions").glob(pattern))
    path.write_bytes(path.read_bytes() + b"tamper")
    with pytest.raises(DukascopyMaterializationInputError, match=r"SHA-256|size"):
        materialize_dukascopy_canonical_dataset(
            source, fixture.lineage, fixture.decision, tmp_path / "output", pins=fixture.pins
        )


def test_validator_rejects_hash_and_unexpected_file(fixture: Fixture, tmp_path: Path) -> None:
    dataset = _clone_dataset(fixture, tmp_path)
    ticks = next((dataset / "partitions").glob("*/ticks.csv.gz"))
    payload = bytearray(ticks.read_bytes())
    payload[-1] ^= 1
    ticks.write_bytes(payload)
    (dataset / "rogue.txt").write_text("unexpected")
    report = validate_dukascopy_materialized_dataset(dataset, pins=fixture.pins)
    assert "PARTITION_FILE_SET_MISMATCH" in report.findings
    assert any(item.startswith("TICKS_SHA256_MISMATCH") for item in report.findings)
    assert not report.validation_passed


def test_validator_rejects_corruption_even_with_updated_hash(
    fixture: Fixture, tmp_path: Path
) -> None:
    dataset = _clone_dataset(fixture, tmp_path)
    manifest_path = dataset / "dataset-manifest.json"
    manifest = json.loads(manifest_path.read_text())
    partition = manifest["partitions"][0]
    ticks = dataset.joinpath(*partition["ticks_path"].split("/"))
    ticks.write_bytes(b"not-gzip")
    partition["ticks_size_bytes"] = ticks.stat().st_size
    partition["ticks_sha256"] = sha256_file(ticks)
    partition["source_ticks_sha256"] = partition["ticks_sha256"]
    manifest_path.write_text(json.dumps(manifest, indent=2) + "\n")
    report = validate_dukascopy_materialized_dataset(dataset, pins=fixture.pins)
    assert any(item.startswith("GZIP_OR_TEXT_INVALID") for item in report.findings)


def test_validator_rejects_count_and_symlink(fixture: Fixture, tmp_path: Path) -> None:
    dataset = _clone_dataset(fixture, tmp_path)
    manifest_path = dataset / "dataset-manifest.json"
    manifest = json.loads(manifest_path.read_text())
    partition = manifest["partitions"][0]
    ticks = dataset.joinpath(*partition["ticks_path"].split("/"))
    with gzip.open(ticks, "rt", encoding="utf-8", newline="") as stream:
        rows = list(csv.reader(stream))
    ticks.write_bytes(_ticks_bytes([tuple(row) for row in rows[1:-1]]))
    partition["ticks_size_bytes"] = ticks.stat().st_size
    partition["ticks_sha256"] = sha256_file(ticks)
    partition["source_ticks_sha256"] = partition["ticks_sha256"]
    manifest_path.write_text(json.dumps(manifest, indent=2) + "\n")
    report = validate_dukascopy_materialized_dataset(dataset, pins=fixture.pins)
    assert any(item.startswith("CALLBACK_COUNT_MISMATCH") for item in report.findings)
    ticks.unlink()
    try:
        ticks.symlink_to(manifest_path)
    except OSError as exc:
        pytest.skip(f"file symlinks are unavailable: {exc}")
    report = validate_dukascopy_materialized_dataset(dataset, pins=fixture.pins)
    assert "PARTITION_FILE_SET_MISMATCH" in report.findings
    assert any(item.startswith("TICKS_FILE_MISSING") for item in report.findings)


def test_validator_rejects_manifest_contract_tampering(fixture: Fixture, tmp_path: Path) -> None:
    dataset = _clone_dataset(fixture, tmp_path)
    manifest_path = dataset / "dataset-manifest.json"
    manifest = json.loads(manifest_path.read_text())
    manifest["included_partition_count"] = 521
    manifest_path.write_text(json.dumps(manifest, indent=2) + "\n")
    with pytest.raises(DukascopyMaterializationInputError, match="invalid dataset manifest"):
        validate_dukascopy_materialized_dataset(dataset, pins=fixture.pins)


def _manifest_document(fixture: Fixture) -> dict[str, Any]:
    return cast(
        dict[str, Any],
        json.loads((fixture.dataset / "dataset-manifest.json").read_text()),
    )


@pytest.mark.parametrize(
    ("field", "value", "message"),
    [
        ("quarantine_to_exclusive_utc", "2024-10-09T23:05:00.000Z", "positive interval"),
        ("derived_callback_count", 1, "callback totals"),
        ("source_batch_callback_count", 1, "sealed holdout"),
    ],
)
def test_pin_contract_rejects_inconsistent_values(
    fixture: Fixture, field: str, value: object, message: str
) -> None:
    document = fixture.pins.model_dump(mode="json")
    document[field] = value
    with pytest.raises(ValidationError, match=message):
        DukascopyMaterializationPinsV1.model_validate(document)


@pytest.mark.parametrize(
    ("mutation", "message"),
    [
        ({"partition_id": "wrong"}, "partition_id"),
        ({"ticks_path": "ticks.csv.gz"}, "ticks_path"),
        ({"derived_callback_count": 2}, "pass-through callback counts"),
        ({"ticks_sha256": HEX_C}, "byte-identical"),
    ],
)
def test_partition_contract_rejects_invalid_pass_through(
    fixture: Fixture, mutation: dict[str, object], message: str
) -> None:
    manifest = DukascopyMaterializedDatasetManifestV1.model_validate(_manifest_document(fixture))
    document = manifest.partitions[0].model_dump(mode="json")
    document.update(mutation)
    with pytest.raises(ValidationError, match=message):
        DukascopyMaterializedPartitionV1.model_validate(document)


def test_partition_contract_rejects_non_excluding_quarantine(fixture: Fixture) -> None:
    manifest = DukascopyMaterializedDatasetManifestV1.model_validate(_manifest_document(fixture))
    transformed = next(
        item
        for item in manifest.partitions
        if item.action is DukascopyDerivedPartitionAction.EXCLUDE_HALF_OPEN_INTERVAL
    )
    document = transformed.model_dump(mode="json")
    document["derived_callback_count"] = document["source_callback_count"]
    with pytest.raises(ValidationError, match="must exclude callbacks"):
        DukascopyMaterializedPartitionV1.model_validate(document)


@pytest.mark.parametrize(
    ("mutate", "message"),
    [
        (lambda d: d.update(approved_from_utc="2015-01-06T00:00:00.000Z"), "boundaries"),
        (lambda d: d.update(source_partition_count=573), "partition counts"),
        (lambda d: d["partitions"].pop(), "522 partitions"),
        (
            lambda d: d["partitions"][1].update(partition_index=2),
            "partition_id",
        ),
        (
            lambda d: d["partitions"][0].update(
                requested_from_utc="2015-01-04T00:00:00.000Z",
                partition_id="p00000_20150104_20150112",
            ),
            "ticks_path",
        ),
        (
            lambda d: d["partitions"][-1].update(
                requested_to_exclusive_utc="2025-01-05T00:00:00.000Z",
                partition_id="p00521_20241230_20250105",
            ),
            "ticks_path",
        ),
        (
            lambda d: d["partitions"][1].update(
                requested_from_utc="2015-01-13T00:00:00.000Z",
                partition_id="p00001_20150113_20150119",
            ),
            "ticks_path",
        ),
        (
            lambda d: d["partitions"][0].update(research_role="PRE_HOLDOUT_VALIDATION"),
            "research-role partition counts",
        ),
        (lambda d: d.update(included_source_callback_count=1), "source callback total"),
        (
            lambda d: d.update(source_batch_callback_count=d["included_source_callback_count"]),
            "sealed holdout",
        ),
        (lambda d: d.update(derived_callback_count=1), "derived callback total"),
        (
            lambda d: d["partitions"][0].update(
                action="EXCLUDE_HALF_OPEN_INTERVAL",
                derived_callback_count=0,
            ),
            "quarantine transform differs",
        ),
        (
            lambda d: d["quarantine_transform"].update(excluded_row_count=5535),
            "exclusion count",
        ),
    ],
)
def test_manifest_contract_fails_closed_on_structural_mutations(
    fixture: Fixture, mutate: Callable[[dict[str, Any]], None], message: str
) -> None:
    document = _manifest_document(fixture)
    if message == "quarantine transform differs":
        document["derived_callback_count"] -= 1
    mutate(document)
    with pytest.raises(ValidationError, match=message):
        DukascopyMaterializedDatasetManifestV1.model_validate(document)


def test_manifest_contract_rejects_role_for_wrong_interval(fixture: Fixture) -> None:
    document = _manifest_document(fixture)
    boundary = next(
        index
        for index, item in enumerate(document["partitions"])
        if item["research_role"] == "PRE_HOLDOUT_VALIDATION"
    )
    document["partitions"][boundary - 1]["research_role"] = "PRE_HOLDOUT_VALIDATION"
    document["partitions"][boundary]["research_role"] = "DEVELOPMENT"
    with pytest.raises(ValidationError, match="role does not match"):
        DukascopyMaterializedDatasetManifestV1.model_validate(document)


@pytest.mark.parametrize(
    ("value", "parser", "message"),
    [
        ("bad", _parse_epoch, "event epoch"),
        ("2024-01-01", _parse_event_time, "must use"),
        ("2024-99-01T00:00:00.000Z", _parse_event_time, "is invalid"),
        ("bad", _parse_decimal, "numeric value is invalid"),
        ("NaN", _parse_decimal, "must be finite"),
    ],
)
def test_row_parsers_fail_closed(value: str, parser: object, message: str) -> None:
    with pytest.raises(DukascopyMaterializationInputError, match=message):
        parser(value)  # type: ignore[operator]


def test_tick_validator_reports_adversarial_rows(fixture: Fixture, tmp_path: Path) -> None:
    manifest = DukascopyMaterializedDatasetManifestV1.model_validate(_manifest_document(fixture))
    partition = manifest.partitions[0].model_copy(
        update={"source_callback_count": 7, "derived_callback_count": 4}
    )
    start = partition.requested_from_utc
    rows = [
        _row(2, start + timedelta(seconds=2)),
        ("2", "bad", "bad", "GBP/USD", "-1", "-2", "0", "0"),
        (
            "5",
            str(int((start - timedelta(seconds=1)).timestamp() * 1000)),
            _iso(start + timedelta(seconds=3)),
            "GBP/USD",
            "2",
            "1",
            "1",
            "1",
        ),
        ("6", "0"),
    ]
    path = tmp_path / "ticks.csv.gz"
    path.write_bytes(_ticks_bytes(rows))
    count, findings = _validate_ticks(path, partition, manifest.quarantine_transform)
    assert count == 4
    assert {
        "CALLBACK_SEQUENCE_INVALID",
        "ROW_VALUE_INVALID",
        "EVENT_TIME_REGRESSION",
        "EVENT_TIME_OUT_OF_RANGE",
        "EVENT_TIME_ENCODING_MISMATCH",
        "INSTRUMENT_MISMATCH",
        "CROSSED_QUOTE",
        "ROW_SHAPE_INVALID",
        "CALLBACK_SEQUENCE_END_MISMATCH",
        "CALLBACK_SEQUENCE_GAP_MISMATCH",
    } <= {item.split(":", 1)[0] for item in findings}


def test_tick_validator_reports_header_nonpositive_and_quarantine(
    fixture: Fixture, tmp_path: Path
) -> None:
    manifest = DukascopyMaterializedDatasetManifestV1.model_validate(_manifest_document(fixture))
    transformed = next(
        item
        for item in manifest.partitions
        if item.action is DukascopyDerivedPartitionAction.EXCLUDE_HALF_OPEN_INTERVAL
    ).model_copy(update={"source_callback_count": 1, "derived_callback_count": 1})
    path = tmp_path / "ticks.csv.gz"
    row = list(_row(1, CANONICAL_QUARANTINE_FROM_UTC))
    row[4:] = ["0", "0", "0", "0"]
    path.write_bytes(_ticks_bytes([tuple(row)]))
    _, findings = _validate_ticks(path, transformed, manifest.quarantine_transform)
    assert any(item.startswith("NON_POSITIVE_VALUE") for item in findings)
    assert any(item.startswith("QUARANTINED_ROW_PRESENT") for item in findings)
    bad_header = tmp_path / "bad-header.csv.gz"
    with gzip.open(bad_header, "wt", encoding="utf-8") as stream:
        stream.write("wrong\n")
    assert _validate_ticks(bad_header, transformed, manifest.quarantine_transform)[1] == [
        f"HEADER_MISMATCH:{transformed.partition_id}"
    ]


def test_input_pins_and_create_once_paths_fail_closed(fixture: Fixture, tmp_path: Path) -> None:
    lineage = DukascopyDerivedLineagePlanV1.model_validate_json(fixture.lineage.read_text())
    with pytest.raises(DukascopyMaterializationInputError, match="batch manifest"):
        _verify_lineage_pins(
            lineage, fixture.pins.model_copy(update={"source_batch_manifest_sha256": HEX_C})
        )
    manifest = DukascopyMaterializedDatasetManifestV1.model_validate(_manifest_document(fixture))
    with pytest.raises(DukascopyMaterializationInputError, match="canonical batch"):
        _verify_manifest_pins(
            manifest, fixture.pins.model_copy(update={"canonical_batch_run_id": OTHER_RUN_ID})
        )
    with pytest.raises(DukascopyMaterializationInputError, match="already exists"):
        materialize_dukascopy_canonical_dataset(
            fixture.source,
            fixture.lineage,
            fixture.decision,
            fixture.dataset,
            pins=fixture.pins,
        )
    missing_parent = tmp_path / "missing" / "dataset"
    with pytest.raises(DukascopyMaterializationInputError, match="resolve materialization"):
        materialize_dukascopy_canonical_dataset(
            fixture.source,
            fixture.lineage,
            fixture.decision,
            missing_parent,
            pins=fixture.pins,
        )
    with pytest.raises(DukascopyMaterializationInputError, match="must not overlap"):
        materialize_dukascopy_canonical_dataset(
            fixture.source,
            fixture.lineage,
            fixture.decision,
            fixture.source / "derived",
            pins=fixture.pins,
        )


def test_validation_report_contract_and_create_once(fixture: Fixture, tmp_path: Path) -> None:
    report = validate_dukascopy_materialized_dataset(fixture.dataset, pins=fixture.pins)
    output = tmp_path / "report" / "validation.json"
    digest = write_dukascopy_materialized_validation_report(output, report)
    assert digest == sha256_file(output)
    with pytest.raises(DukascopyMaterializationInputError, match="cannot create"):
        write_dukascopy_materialized_validation_report(output, report)
    invalid = report.model_dump(mode="json")
    invalid["validation_passed"] = False
    with pytest.raises(ValidationError, match="must reflect findings"):
        DukascopyMaterializedDatasetValidationReportV1.model_validate(invalid)
    invalid = report.model_dump(mode="json")
    invalid["validated_partition_count"] = 521
    with pytest.raises(ValidationError, match="all 522"):
        DukascopyMaterializedDatasetValidationReportV1.model_validate(invalid)


def test_low_level_file_failures_are_closed(fixture: Fixture, tmp_path: Path) -> None:
    with pytest.raises(DukascopyMaterializationInputError, match="cannot resolve source path"):
        _safe_path(fixture.source, "missing.json")
    directory = fixture.source / "directory"
    directory.mkdir()
    with pytest.raises(DukascopyMaterializationInputError, match="escapes batch root"):
        _safe_path(fixture.source, "directory")
    malformed = tmp_path / "malformed.json"
    malformed.write_text("{", encoding="utf-8")
    with pytest.raises(DukascopyMaterializationInputError, match="invalid manifest"):
        _load_json_contract(malformed, DukascopyMaterializedDatasetManifestV1, "manifest")
    manifest = DukascopyMaterializedDatasetManifestV1.model_validate(_manifest_document(fixture))
    manifest_path = tmp_path / "manifest-dir"
    manifest_path.mkdir()
    with pytest.raises(DukascopyMaterializationInputError, match="cannot create dataset manifest"):
        _write_manifest(manifest_path, manifest)


@pytest.mark.parametrize("case", ["index", "start", "end", "adjacency", "holdout"])
def test_materialized_manifest_topology_fails_closed(fixture: Fixture, case: str) -> None:
    manifest = DukascopyMaterializedDatasetManifestV1.model_validate(_manifest_document(fixture))
    partitions = list(manifest.partitions)
    if case == "index":
        partitions[0] = partitions[0].model_copy(update={"partition_index": 1})
        message = "indices"
    elif case == "start":
        partitions[0] = partitions[0].model_copy(
            update={"requested_from_utc": APPROVED_FROM_UTC + timedelta(milliseconds=1)}
        )
        message = "approved start"
    elif case == "end":
        partitions[-1] = partitions[-1].model_copy(
            update={"requested_to_exclusive_utc": HOLDOUT_FROM_UTC - timedelta(milliseconds=1)}
        )
        message = "sealed holdout"
    elif case == "adjacency":
        partitions[1] = partitions[1].model_copy(
            update={
                "requested_from_utc": partitions[1].requested_from_utc + timedelta(milliseconds=1)
            }
        )
        message = "exactly adjacent"
    else:
        partitions[-2] = partitions[-2].model_copy(
            update={"requested_to_exclusive_utc": HOLDOUT_FROM_UTC}
        )
        partitions[-1] = partitions[-1].model_copy(update={"requested_from_utc": HOLDOUT_FROM_UTC})
        message = "holdout partition"
    changed = manifest.model_copy(update={"partitions": tuple(partitions)})
    with pytest.raises(ValueError, match=message):
        changed.validate_manifest()


@pytest.mark.parametrize("case", ["header", "shape", "epoch", "gzip", "count"])
def test_quarantine_transform_failures_are_closed(
    fixture: Fixture, tmp_path: Path, case: str
) -> None:
    lineage = DukascopyDerivedLineagePlanV1.model_validate_json(fixture.lineage.read_text())
    transform = lineage.quarantine_transform
    source = tmp_path / f"{case}.csv.gz"
    destination = tmp_path / f"out-{case}" / "ticks.csv.gz"
    if case == "header":
        with gzip.open(source, "wt", encoding="utf-8") as stream:
            stream.write("wrong\n")
        message = "header changed"
    elif case == "shape":
        with gzip.open(source, "wt", encoding="utf-8", newline="") as stream:
            writer = csv.writer(stream, lineterminator="\n")
            writer.writerow(EXPECTED_HEADER)
            writer.writerow(["1", "2"])
        message = "malformed row"
    elif case == "epoch":
        row = list(_row(1, CANONICAL_QUARANTINE_FROM_UTC))
        row[1] = "bad"
        source.write_bytes(_ticks_bytes([tuple(row)]))
        message = "invalid event epoch"
    elif case == "gzip":
        source.write_bytes(b"not gzip")
        message = "cannot transform"
    else:
        source.write_bytes(_ticks_bytes([]))
        message = "expected 5536"
    with pytest.raises(DukascopyMaterializationInputError, match=message):
        _write_quarantined_ticks(source, destination, transform)


def test_validator_reports_size_duplicate_and_pin_mismatches(
    fixture: Fixture, tmp_path: Path
) -> None:
    copied = tmp_path / "dataset"
    shutil.copytree(fixture.dataset, copied)
    manifest = DukascopyMaterializedDatasetManifestV1.model_validate_json(
        (copied / "dataset-manifest.json").read_text()
    )
    partition = manifest.partitions[0]
    ticks = copied / partition.ticks_path
    ticks.write_bytes(ticks.read_bytes() + b"x")
    report = validate_dukascopy_materialized_dataset(copied, pins=fixture.pins)
    assert any(item.startswith("TICKS_SIZE_MISMATCH") for item in report.findings)

    duplicate = tmp_path / "duplicate.csv.gz"
    duplicate.write_bytes(
        _ticks_bytes(
            [
                _row(1, partition.requested_from_utc + timedelta(seconds=1)),
                _row(1, partition.requested_from_utc + timedelta(seconds=2)),
            ]
        )
    )
    duplicate_partition = partition.model_copy(
        update={"source_callback_count": 2, "derived_callback_count": 2}
    )
    _, findings = _validate_ticks(duplicate, duplicate_partition, manifest.quarantine_transform)
    assert any(item.startswith("CALLBACK_SEQUENCE_INVALID") for item in findings)
