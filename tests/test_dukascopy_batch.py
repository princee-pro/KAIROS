"""Partitioned official-JForex acquisition and evidence tests."""

from __future__ import annotations

import copy
import csv
import gzip
import hashlib
import io
import json
from collections.abc import Iterable, Mapping
from contextlib import suppress
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest
from pydantic import ValidationError

from kairos.data import dukascopy_adjudicated_comparison as adjudicated_comparison
from kairos.data.dukascopy_adjudicated_comparison import (
    DukascopyAdjudicatedBatchComparisonV1,
    DukascopyAdjudicatedComparisonInputError,
    compare_adjudicated_dukascopy_batches,
    load_adjudicated_dukascopy_comparison,
)
from kairos.data.dukascopy_batch import (
    DukascopyAcquisitionPlanV1,
    DukascopyBatchFindingCode,
    DukascopyBatchInputError,
    DukascopyBatchManifestV1,
    DukascopyBatchPartitionV1,
    DukascopyEvidenceManifestV1,
    DukascopyEvidenceRole,
    DukascopyPartitionManifestV1,
    DukascopyPartitionPlanV1,
    build_dukascopy_acquisition_plan,
    compare_dukascopy_batches,
    freeze_dukascopy_evidence,
    validate_dukascopy_batch,
    validate_dukascopy_evidence,
    write_dukascopy_acquisition_plan,
)
from kairos.data.dukascopy_jforex import DukascopyPilotRevisionStatus
from kairos.data.dukascopy_quarantine import (
    DukascopyAnomalyObservationKind,
    DukascopyAnomalyObservationV1,
    DukascopyBatchQuarantineReportV1,
    DukascopyKnownAnomalyRegistryV1,
    DukascopyQuarantineInputError,
    adjudicate_dukascopy_batch_quarantine,
)
from kairos.data.manifest import sha256_file

HEADER = (
    "callback_sequence",
    "event_time_epoch_ms",
    "event_time_utc",
    "instrument",
    "bid",
    "ask",
    "bid_volume",
    "ask_volume",
)
START = datetime(2024, 1, 8, tzinfo=UTC)
END = datetime(2024, 1, 22, tzinfo=UTC)


def _utc_text(value: datetime) -> str:
    return value.strftime("%Y-%m-%dT%H:%M:%S.") + f"{value.microsecond // 1000:03d}Z"


def _epoch_ms(value: datetime) -> int:
    return int(value.timestamp() * 1_000)


def _rows(partition: DukascopyPartitionPlanV1) -> tuple[dict[str, str], ...]:
    result = []
    for sequence, seconds in enumerate((1, 2), start=1):
        event_time = partition.requested_from_utc + timedelta(seconds=seconds)
        result.append(
            {
                "callback_sequence": str(sequence),
                "event_time_epoch_ms": str(_epoch_ms(event_time)),
                "event_time_utc": _utc_text(event_time),
                "instrument": "EUR/USD",
                "bid": f"1.10{partition.partition_index}{sequence}0",
                "ask": f"1.10{partition.partition_index}{sequence}1",
                "bid_volume": "1.5",
                "ask_volume": "2.5",
            }
        )
    return tuple(result)


def _write_gzip_csv(
    path: Path,
    rows: Iterable[Mapping[str, str]],
    *,
    mtime: int = 0,
) -> tuple[Mapping[str, str], ...]:
    materialized = tuple(rows)
    with (
        path.open("wb") as raw,
        gzip.GzipFile(filename="", mode="wb", fileobj=raw, mtime=mtime) as compressed,
        io.TextIOWrapper(compressed, encoding="utf-8", newline="") as text,
    ):
        writer = csv.DictWriter(text, fieldnames=HEADER)
        writer.writeheader()
        writer.writerows(materialized)
    return materialized


def _write_json(path: Path, model) -> None:
    path.write_text(
        model.model_dump_json(indent=2, exclude_computed_fields=True) + "\n",
        encoding="utf-8",
    )


def _write_batch(
    tmp_path: Path,
    *,
    name: str,
    batch_run_id: str,
    plan: DukascopyAcquisitionPlanV1 | None = None,
    rows_by_partition: Mapping[int, Iterable[Mapping[str, str]]] | None = None,
    gzip_mtime: int = 0,
    jforex_version: str = "4.8-test",
    all_partitions_loaded: bool = True,
) -> Path:
    batch_dir = tmp_path / name
    (batch_dir / "partitions").mkdir(parents=True)
    plan = plan or build_dukascopy_acquisition_plan(START, END)
    plan_path = batch_dir / "acquisition-plan.json"
    plan_hash = write_dukascopy_acquisition_plan(plan_path, plan)
    summaries: list[DukascopyBatchPartitionV1] = []
    acquired = datetime(2026, 7, 23, 10, 0, tzinfo=UTC)
    for partition in plan.partitions:
        folder = batch_dir / "partitions" / partition.partition_id
        folder.mkdir()
        ticks_path = folder / "ticks.csv.gz"
        rows = _write_gzip_csv(
            ticks_path,
            (rows_by_partition or {}).get(partition.partition_index, _rows(partition)),
            mtime=gzip_mtime,
        )
        parsed_times = []
        for row in rows:
            with suppress(ValueError):
                parsed_times.append(datetime.fromisoformat(row["event_time_utc"][:-1] + "+00:00"))
        first_time = min(parsed_times) if parsed_times else None
        last_time = max(parsed_times) if parsed_times else None
        ticks_hash = sha256_file(ticks_path)
        manifest = DukascopyPartitionManifestV1(
            schema_version="dukascopy_jforex_partition.v1",
            source="dukascopy-jforex-history",
            instrument="EUR/USD",
            batch_run_id=batch_run_id,
            plan_file_sha256=plan_hash,
            partition_index=partition.partition_index,
            partition_id=partition.partition_id,
            requested_from_utc=partition.requested_from_utc,
            requested_to_exclusive_utc=partition.requested_to_exclusive_utc,
            requested_to_inclusive_utc=partition.requested_to_inclusive_utc,
            acquisition_started_utc=acquired,
            acquisition_finished_utc=acquired + timedelta(minutes=1),
            jforex_version=jforex_version,
            jforex_api_version="4.8.13-test",
            loading_progress_start=_epoch_ms(partition.requested_from_utc),
            loading_progress_end=_epoch_ms(partition.requested_to_inclusive_utc),
            loading_progress_position=_epoch_ms(partition.requested_to_inclusive_utc),
            all_data_loaded=all_partitions_loaded,
            callback_count=len(rows),
            first_event_time_utc=first_time,
            last_event_time_utc=last_time,
            ticks_file="ticks.csv.gz",
            ticks_size_bytes=ticks_path.stat().st_size,
            ticks_sha256=ticks_hash,
            content_encoding="gzip+utf-8-csv",
            notes="Unmodified test callbacks.",
        )
        manifest_path = folder / "partition-manifest.json"
        _write_json(manifest_path, manifest)
        summaries.append(
            DukascopyBatchPartitionV1(
                partition_index=partition.partition_index,
                partition_id=partition.partition_id,
                ticks_path=f"partitions/{partition.partition_id}/ticks.csv.gz",
                manifest_path=f"partitions/{partition.partition_id}/partition-manifest.json",
                ticks_size_bytes=ticks_path.stat().st_size,
                ticks_sha256=ticks_hash,
                partition_manifest_sha256=sha256_file(manifest_path),
                callback_count=len(rows),
                first_event_time_utc=first_time,
                last_event_time_utc=last_time,
                all_data_loaded=all_partitions_loaded,
            )
        )
    batch = DukascopyBatchManifestV1(
        schema_version="dukascopy_jforex_batch.v1",
        source="dukascopy-jforex-history",
        instrument="EUR/USD",
        batch_run_id=batch_run_id,
        plan_file="acquisition-plan.json",
        plan_file_sha256=plan_hash,
        requested_from_utc=plan.requested_from_utc,
        requested_to_exclusive_utc=plan.requested_to_exclusive_utc,
        partition_days=plan.partition_days,
        compression="GZIP",
        acquisition_started_utc=acquired,
        acquisition_finished_utc=acquired + timedelta(minutes=5),
        jforex_version=jforex_version,
        jforex_api_version="4.8.13-test",
        all_partitions_loaded=all_partitions_loaded,
        partition_count=len(summaries),
        total_callback_count=sum(item.callback_count for item in summaries),
        partitions=tuple(summaries),
    )
    _write_json(batch_dir / "batch-manifest.json", batch)
    return batch_dir


def _codes(report) -> set[DukascopyBatchFindingCode]:
    return {item.code for item in report.findings}


def _rewrite_manifest(path: Path, changes: Mapping[str, object]) -> None:
    payload = json.loads(path.read_text(encoding="utf-8"))
    payload.update(changes)
    path.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")


def _refresh_partition_summary(batch_dir: Path, partition_index: int) -> None:
    batch_path = batch_dir / "batch-manifest.json"
    batch = json.loads(batch_path.read_text(encoding="utf-8"))
    item = batch["partitions"][partition_index]
    manifest_path = batch_dir / item["manifest_path"]
    ticks_path = batch_dir / item["ticks_path"]
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    item.update(
        {
            "ticks_size_bytes": ticks_path.stat().st_size,
            "ticks_sha256": sha256_file(ticks_path),
            "partition_manifest_sha256": sha256_file(manifest_path),
            "callback_count": manifest["callback_count"],
            "first_event_time_utc": manifest["first_event_time_utc"],
            "last_event_time_utc": manifest["last_event_time_utc"],
            "all_data_loaded": manifest["all_data_loaded"],
        }
    )
    batch["total_callback_count"] = sum(part["callback_count"] for part in batch["partitions"])
    batch_path.write_text(json.dumps(batch, indent=2) + "\n", encoding="utf-8")


def _anomaly_rows(partition: DukascopyPartitionPlanV1) -> tuple[dict[str, str], ...]:
    result = []
    values = (
        ("1.1000", "1.1001", "0", "1"),
        ("1.1002", "1.1001", "1", "1"),
        ("1.1000", "1.1001", "1", "1"),
    )
    for sequence, (bid, ask, bid_volume, ask_volume) in enumerate(values, start=1):
        event_time = partition.requested_from_utc + timedelta(seconds=sequence)
        result.append(
            {
                "callback_sequence": str(sequence),
                "event_time_epoch_ms": str(_epoch_ms(event_time)),
                "event_time_utc": _utc_text(event_time),
                "instrument": "EUR/USD",
                "bid": bid,
                "ask": ask,
                "bid_volume": bid_volume,
                "ask_volume": ask_volume,
            }
        )
    return tuple(result)


def _write_anomaly_fixture(
    tmp_path: Path,
    *,
    policy_changes: Mapping[str, object] | None = None,
    serialized_batch_passed: bool | None = None,
) -> tuple[Path, Path, Path]:
    plan = build_dukascopy_acquisition_plan(START, END)
    batch_dir = _write_batch(
        tmp_path,
        name="anomaly",
        batch_run_id="32000000-0000-0000-0000-000000000001",
        plan=plan,
        rows_by_partition={0: _anomaly_rows(plan.partitions[0])},
    )
    report = validate_dukascopy_batch(batch_dir)
    assert not report.batch_passed
    report_path = tmp_path / "validation-report.json"
    _write_json(report_path, report)
    if serialized_batch_passed is not None:
        report_payload = json.loads(report_path.read_text(encoding="utf-8"))
        report_payload["batch_passed"] = serialized_batch_passed
        report_path.write_text(
            json.dumps(report_payload, indent=2) + "\n",
            encoding="utf-8",
        )
    batch = DukascopyBatchManifestV1.model_validate_json(
        (batch_dir / "batch-manifest.json").read_text(encoding="utf-8")
    )
    summary = batch.partitions[0]
    ticks = batch_dir / summary.ticks_path
    ticks_bytes = ticks.read_bytes()
    event_times = tuple(
        plan.partitions[0].requested_from_utc + timedelta(seconds=value) for value in (1, 2, 3)
    )
    entry: dict[str, object] = {
        "anomaly_id": "dukascopy-eurusd-20241009-source-quote-anomaly",
        "approved_plan_contract_sha256": plan.plan_contract_sha256,
        "partition_id": plan.partitions[0].partition_id,
        "partition_requested_from_utc": plan.partitions[0].requested_from_utc,
        "partition_requested_to_exclusive_utc": (plan.partitions[0].requested_to_exclusive_utc),
        "partition_ticks_size_bytes": len(ticks_bytes),
        "partition_ticks_sha256": hashlib.sha256(ticks_bytes).hexdigest(),
        "partition_csv_sha256": hashlib.sha256(gzip.decompress(ticks_bytes)).hexdigest(),
        "partition_callback_count": 3,
        "quarantine_from_utc": event_times[0],
        "quarantine_to_exclusive_utc": event_times[2],
        "first_invalid_event_time_utc": event_times[0],
        "last_invalid_event_time_utc": event_times[1],
        "first_post_quarantine_event_time_utc": event_times[2],
        "invalid_unique_row_count": 2,
        "expected_report_findings": (
            {
                "code": "CROSSED_QUOTE",
                "severity": "BLOCK",
                "count": 1,
            },
            {
                "code": "NON_POSITIVE_VALUE",
                "severity": "BLOCK",
                "count": 1,
            },
        ),
        "observations": (
            {
                "batch_run_id": "32000000-0000-0000-0000-000000000001",
                "kind": "FULL_BATCH",
                "callback_count": 3,
                "ticks_sha256": hashlib.sha256(ticks_bytes).hexdigest(),
                "csv_sha256": hashlib.sha256(gzip.decompress(ticks_bytes)).hexdigest(),
                "evidence_container_sha256": "1" * 64,
                "validation_report_sha256": sha256_file(report_path),
            },
            {
                "batch_run_id": "32000000-0000-0000-0000-000000000002",
                "kind": "TARGETED_REPEAT",
                "callback_count": 3,
                "ticks_sha256": hashlib.sha256(ticks_bytes).hexdigest(),
                "csv_sha256": hashlib.sha256(gzip.decompress(ticks_bytes)).hexdigest(),
                "evidence_container_sha256": "2" * 64,
            },
            {
                "batch_run_id": "32000000-0000-0000-0000-000000000003",
                "kind": "TARGETED_REPEAT_AFTER_CACHE_PURGE",
                "callback_count": 3,
                "ticks_sha256": hashlib.sha256(ticks_bytes).hexdigest(),
                "csv_sha256": hashlib.sha256(gzip.decompress(ticks_bytes)).hexdigest(),
                "evidence_container_sha256": "3" * 64,
                "cache_purge_evidence_sha256": "4" * 64,
            },
        ),
        "rationale": "Three exact observations reproduce a bounded provider anomaly.",
    }
    entry.update(policy_changes or {})
    registry = DukascopyKnownAnomalyRegistryV1(
        reviewed_at_utc=datetime(2026, 7, 31, tzinfo=UTC),
        entries=(entry,),
    )
    registry_path = tmp_path / "registry.json"
    _write_json(registry_path, registry)
    return batch_dir, report_path, registry_path


def _write_saved_model(path: Path, model) -> None:
    path.write_text(model.model_dump_json(indent=2) + "\n", encoding="utf-8")


def _write_adjudicated_repeat(
    tmp_path: Path,
    *,
    name: str,
    batch_run_id: str,
    plan: DukascopyAcquisitionPlanV1,
    registry_path: Path,
    rows_by_partition: Mapping[int, Iterable[Mapping[str, str]]] | None = None,
) -> tuple[Path, Path, Path]:
    rows = {0: _anomaly_rows(plan.partitions[0])}
    rows.update(rows_by_partition or {})
    batch_dir = _write_batch(
        tmp_path,
        name=name,
        batch_run_id=batch_run_id,
        plan=plan,
        rows_by_partition=rows,
    )
    validation = validate_dukascopy_batch(batch_dir)
    assert not validation.batch_passed
    validation_path = tmp_path / f"{name}-validation-report.json"
    _write_saved_model(validation_path, validation)
    adjudication = adjudicate_dukascopy_batch_quarantine(
        batch_dir,
        validation_path,
        registry_path,
    )
    assert adjudication.adjudication_passed
    adjudication_path = tmp_path / f"{name}-quarantine-adjudication-report.json"
    _write_saved_model(adjudication_path, adjudication)
    return batch_dir, validation_path, adjudication_path


def _write_adjudicated_pair(
    tmp_path: Path,
    *,
    right_rows_by_partition: Mapping[int, Iterable[Mapping[str, str]]] | None = None,
) -> tuple[Path, Path, Path, Path, Path, Path, Path]:
    left_batch, left_validation, registry = _write_anomaly_fixture(tmp_path / "left")
    left_adjudication = adjudicate_dukascopy_batch_quarantine(
        left_batch,
        left_validation,
        registry,
    )
    assert left_adjudication.adjudication_passed
    left_adjudication_path = tmp_path / "left-adjudication-report.json"
    _write_saved_model(left_adjudication_path, left_adjudication)
    plan = DukascopyAcquisitionPlanV1.model_validate_json(
        (left_batch / "acquisition-plan.json").read_text(encoding="utf-8")
    )
    right_batch, right_validation, right_adjudication = _write_adjudicated_repeat(
        tmp_path / "right",
        name="anomaly-repeat",
        batch_run_id="42000000-0000-0000-0000-000000000002",
        plan=plan,
        registry_path=registry,
        rows_by_partition=right_rows_by_partition,
    )
    return (
        left_batch,
        left_validation,
        left_adjudication_path,
        right_batch,
        right_validation,
        right_adjudication,
        registry,
    )


def test_plan_is_exact_adjacent_hashed_and_create_once(tmp_path: Path) -> None:
    plan = build_dukascopy_acquisition_plan(START, END)

    assert plan.partition_days == 7
    assert tuple(item.partition_id for item in plan.partitions) == (
        "p00000_20240108_20240115",
        "p00001_20240115_20240122",
    )
    assert len(plan.plan_contract_sha256) == 64
    java_style = plan.model_dump(mode="json", exclude_computed_fields=True)
    java_style["requested_from_utc"] = "2024-01-08T00:00:00.000Z"
    java_style["requested_to_exclusive_utc"] = "2024-01-22T00:00:00.000Z"
    for index, partition in enumerate(java_style["partitions"]):
        source = plan.partitions[index]
        partition["requested_from_utc"] = _utc_text(source.requested_from_utc)
        partition["requested_to_exclusive_utc"] = _utc_text(source.requested_to_exclusive_utc)
        partition["requested_to_inclusive_utc"] = _utc_text(source.requested_to_inclusive_utc)
    assert (
        DukascopyAcquisitionPlanV1.model_validate(java_style).plan_contract_sha256
        == plan.plan_contract_sha256
    )
    path = tmp_path / "plan.json"
    assert len(write_dukascopy_acquisition_plan(path, plan)) == 64
    with pytest.raises(FileExistsError):
        write_dukascopy_acquisition_plan(path, plan)

    with pytest.raises(ValueError, match="timezone-aware"):
        build_dukascopy_acquisition_plan(START.replace(tzinfo=None), END)
    with pytest.raises(ValueError, match="exactly divisible"):
        build_dukascopy_acquisition_plan(START, END + timedelta(days=1))
    with pytest.raises(ValueError, match="between 1 and 31"):
        build_dukascopy_acquisition_plan(START, END, partition_days=0)


def test_plan_and_manifest_models_reject_inconsistent_shapes() -> None:
    plan = build_dukascopy_acquisition_plan(START, END)
    payload = plan.model_dump(exclude_computed_fields=True)
    with pytest.raises(ValidationError, match="aligned"):
        DukascopyAcquisitionPlanV1(
            **{
                **payload,
                "requested_from_utc": START + timedelta(hours=1),
            }
        )
    reversed_parts = tuple(reversed(plan.partitions))
    with pytest.raises(ValidationError, match="contiguous"):
        DukascopyAcquisitionPlanV1(**{**payload, "partitions": reversed_parts})
    changed = plan.partitions[0].model_dump()
    with pytest.raises(ValidationError, match="partition_id"):
        DukascopyPartitionPlanV1(**{**changed, "partition_id": plan.partitions[1].partition_id})

    with pytest.raises(ValidationError, match="partition_count"):
        DukascopyBatchManifestV1(
            schema_version="dukascopy_jforex_batch.v1",
            source="dukascopy-jforex-history",
            instrument="EUR/USD",
            batch_run_id="32000000-0000-0000-0000-000000000001",
            plan_file="acquisition-plan.json",
            plan_file_sha256="0" * 64,
            requested_from_utc=START,
            requested_to_exclusive_utc=END,
            partition_days=7,
            compression="GZIP",
            acquisition_started_utc=END,
            acquisition_finished_utc=END,
            jforex_version="test",
            jforex_api_version="test",
            all_partitions_loaded=False,
            partition_count=1,
            total_callback_count=0,
            partitions=(),
        )


def test_valid_batch_passes_but_remains_performance_blocked(tmp_path: Path) -> None:
    batch_dir = _write_batch(
        tmp_path,
        name="valid",
        batch_run_id="32000000-0000-0000-0000-000000000001",
    )

    report = validate_dukascopy_batch(batch_dir)

    assert report.batch_passed
    assert report.expected_partition_count == 2
    assert len(report.batch_manifest_sha256) == 64
    assert report.validated_partition_count == 2
    assert report.total_callback_count == 4
    assert report.boundary_pairs_checked == 1
    assert report.first_event_time_utc == START + timedelta(seconds=1)
    assert report.last_event_time_utc == START + timedelta(days=7, seconds=2)
    assert not report.performance_research_ready
    assert report.findings == ()


def test_batch_plan_completion_version_and_directory_findings(tmp_path: Path) -> None:
    batch_dir = _write_batch(
        tmp_path,
        name="warnings",
        batch_run_id="32000000-0000-0000-0000-000000000001",
        jforex_version="unknown",
        all_partitions_loaded=False,
    )
    with (batch_dir / "acquisition-plan.json").open("a", encoding="utf-8") as stream:
        stream.write(" ")
    (batch_dir / "partitions" / "unexpected").mkdir()
    first_manifest = (
        batch_dir / "partitions" / "p00000_20240108_20240115" / "partition-manifest.json"
    )
    _rewrite_manifest(
        first_manifest,
        {
            "acquisition_started_utc": "2024-01-10T00:00:00.000Z",
            "acquisition_finished_utc": "2024-01-10T00:01:00.000Z",
        },
    )
    _refresh_partition_summary(batch_dir, 0)
    _rewrite_manifest(
        batch_dir / "batch-manifest.json",
        {
            "acquisition_started_utc": "2024-01-20T00:00:00.000Z",
            "acquisition_finished_utc": "2024-01-23T00:00:00.000Z",
        },
    )

    report = validate_dukascopy_batch(batch_dir)

    assert not report.batch_passed
    assert {
        DukascopyBatchFindingCode.PLAN_FILE_HASH_MISMATCH,
        DukascopyBatchFindingCode.INCOMPLETE_BATCH,
        DukascopyBatchFindingCode.UNKNOWN_VERSION,
        DukascopyBatchFindingCode.UNEXPECTED_PARTITION_ENTRY,
        DukascopyBatchFindingCode.PARTITION_MANIFEST_MISMATCH,
        DukascopyBatchFindingCode.PARTITION_INCOMPLETE,
        DukascopyBatchFindingCode.ACQUISITION_PRECEDES_DATA,
    } <= _codes(report)


def test_cross_partition_event_overlap_is_blocked(tmp_path: Path) -> None:
    plan = build_dukascopy_acquisition_plan(START, END)
    overlapping = list(_rows(plan.partitions[1]))
    prior_time = plan.partitions[0].requested_from_utc + timedelta(seconds=2)
    overlapping[0] = {
        **overlapping[0],
        "event_time_epoch_ms": str(_epoch_ms(prior_time)),
        "event_time_utc": _utc_text(prior_time),
    }
    batch_dir = _write_batch(
        tmp_path,
        name="overlap",
        batch_run_id="32000000-0000-0000-0000-000000000001",
        plan=plan,
        rows_by_partition={1: overlapping},
    )

    report = validate_dukascopy_batch(batch_dir)

    assert DukascopyBatchFindingCode.EVENT_TIME_OUT_OF_RANGE in _codes(report)
    assert DukascopyBatchFindingCode.BOUNDARY_ORDER_INVALID in _codes(report)


def test_partition_row_and_progress_failures_are_aggregated(tmp_path: Path) -> None:
    plan = build_dukascopy_acquisition_plan(START, END)
    bad_time = START - timedelta(seconds=1)
    bad_rows = (
        {
            "callback_sequence": "bad",
            "event_time_epoch_ms": "bad",
            "event_time_utc": "bad",
            "instrument": "GBP/USD",
            "bid": "NaN",
            "ask": "bad",
            "bid_volume": "0",
            "ask_volume": "2",
        },
        {
            "callback_sequence": "7",
            "event_time_epoch_ms": str(_epoch_ms(START + timedelta(seconds=2)) + 1),
            "event_time_utc": _utc_text(START + timedelta(seconds=2)),
            "instrument": "EUR/USD",
            "bid": "1.2",
            "ask": "1.1",
            "bid_volume": "0",
            "ask_volume": "2",
        },
        {
            "callback_sequence": "3",
            "event_time_epoch_ms": str(_epoch_ms(bad_time)),
            "event_time_utc": _utc_text(bad_time),
            "instrument": "EUR/USD",
            "bid": "1.1",
            "ask": "1.2",
            "bid_volume": "1",
            "ask_volume": "2",
        },
    )
    batch_dir = _write_batch(
        tmp_path,
        name="bad-rows",
        batch_run_id="32000000-0000-0000-0000-000000000001",
        plan=plan,
        rows_by_partition={0: bad_rows},
    )
    manifest_path = (
        batch_dir / "partitions" / plan.partitions[0].partition_id / "partition-manifest.json"
    )
    _rewrite_manifest(manifest_path, {"loading_progress_start": 0})
    _refresh_partition_summary(batch_dir, 0)

    report = validate_dukascopy_batch(batch_dir)

    assert not report.batch_passed
    assert {
        DukascopyBatchFindingCode.PROGRESS_INTERVAL_MISMATCH,
        DukascopyBatchFindingCode.CALLBACK_SEQUENCE_INVALID,
        DukascopyBatchFindingCode.EVENT_TIME_INVALID,
        DukascopyBatchFindingCode.EVENT_TIME_MISMATCH,
        DukascopyBatchFindingCode.EVENT_TIME_OUT_OF_RANGE,
        DukascopyBatchFindingCode.EVENT_TIME_REGRESSION,
        DukascopyBatchFindingCode.INSTRUMENT_MISMATCH,
        DukascopyBatchFindingCode.NUMERIC_VALUE_INVALID,
        DukascopyBatchFindingCode.NON_POSITIVE_VALUE,
        DukascopyBatchFindingCode.CROSSED_QUOTE,
    } <= _codes(report)


@pytest.mark.parametrize(
    "mutation",
    ["missing-ticks", "bad-gzip", "bad-manifest", "missing-summary", "bad-size"],
)
def test_partition_integrity_failures_block(tmp_path: Path, mutation: str) -> None:
    batch_dir = _write_batch(
        tmp_path,
        name=mutation,
        batch_run_id="32000000-0000-0000-0000-000000000001",
    )
    batch_path = batch_dir / "batch-manifest.json"
    batch = json.loads(batch_path.read_text(encoding="utf-8"))
    summary = batch["partitions"][0]
    ticks = batch_dir / summary["ticks_path"]
    manifest = batch_dir / summary["manifest_path"]
    if mutation == "missing-ticks":
        ticks.unlink()
    elif mutation == "bad-gzip":
        ticks.write_bytes(b"not-gzip")
        summary["ticks_size_bytes"] = ticks.stat().st_size
        summary["ticks_sha256"] = sha256_file(ticks)
        partition = json.loads(manifest.read_text(encoding="utf-8"))
        partition["ticks_size_bytes"] = ticks.stat().st_size
        partition["ticks_sha256"] = sha256_file(ticks)
        manifest.write_text(json.dumps(partition, indent=2) + "\n", encoding="utf-8")
        summary["partition_manifest_sha256"] = sha256_file(manifest)
    elif mutation == "bad-manifest":
        manifest.write_text("not-json", encoding="utf-8")
    elif mutation == "missing-summary":
        batch["partitions"] = batch["partitions"][:1]
        batch["partition_count"] = 1
        batch["total_callback_count"] = batch["partitions"][0]["callback_count"]
    else:
        summary["ticks_size_bytes"] += 1
    batch_path.write_text(json.dumps(batch, indent=2) + "\n", encoding="utf-8")

    report = validate_dukascopy_batch(batch_dir)

    assert not report.batch_passed


def test_byte_and_semantic_repeat_comparisons(tmp_path: Path) -> None:
    left = _write_batch(
        tmp_path,
        name="left",
        batch_run_id="32000000-0000-0000-0000-000000000001",
    )
    right = _write_batch(
        tmp_path,
        name="right",
        batch_run_id="32000000-0000-0000-0000-000000000002",
    )
    exact = compare_dukascopy_batches(left, right)

    assert exact.comparison_passed
    assert exact.revision_gate_passed
    assert exact.revision_status is DukascopyPilotRevisionStatus.BYTE_IDENTICAL
    assert exact.byte_identical_partitions == 2

    plan = build_dukascopy_acquisition_plan(START, END)
    formatted = {
        index: tuple({**row, "bid": str(float(row["bid"]))} for row in _rows(partition))
        for index, partition in enumerate(plan.partitions)
    }
    semantic = _write_batch(
        tmp_path,
        name="semantic",
        batch_run_id="32000000-0000-0000-0000-000000000003",
        rows_by_partition=formatted,
        gzip_mtime=1,
    )
    comparison = compare_dukascopy_batches(left, semantic)

    assert comparison.comparison_passed
    assert comparison.revision_gate_passed
    assert comparison.revision_status is DukascopyPilotRevisionStatus.SEMANTICALLY_IDENTICAL
    assert comparison.semantically_identical_partitions == 2
    assert DukascopyBatchFindingCode.SERIALIZATION_CHANGED in _codes(comparison)


def test_revision_same_run_plan_and_invalid_batch_comparisons_block(tmp_path: Path) -> None:
    plan = build_dukascopy_acquisition_plan(START, END)
    left = _write_batch(
        tmp_path,
        name="left",
        batch_run_id="32000000-0000-0000-0000-000000000001",
        plan=plan,
    )
    revised_rows = list(_rows(plan.partitions[0]))
    revised_rows[0] = {**revised_rows[0], "ask": "1.999"}
    revised = _write_batch(
        tmp_path,
        name="revised",
        batch_run_id="32000000-0000-0000-0000-000000000002",
        plan=plan,
        rows_by_partition={0: revised_rows},
    )
    comparison = compare_dukascopy_batches(left, revised)
    assert not comparison.revision_gate_passed
    assert comparison.revision_status is DukascopyPilotRevisionStatus.REVISION_DETECTED
    assert comparison.revised_partitions == 1

    extra_rows = list(_rows(plan.partitions[0]))
    extra_time = plan.partitions[0].requested_from_utc + timedelta(seconds=3)
    extra_rows.append(
        {
            **extra_rows[-1],
            "callback_sequence": "3",
            "event_time_epoch_ms": str(_epoch_ms(extra_time)),
            "event_time_utc": _utc_text(extra_time),
        }
    )
    extra = _write_batch(
        tmp_path,
        name="extra",
        batch_run_id="32000000-0000-0000-0000-000000000005",
        plan=plan,
        rows_by_partition={0: extra_rows},
    )
    right_only = compare_dukascopy_batches(left, extra)
    left_only = compare_dukascopy_batches(extra, left)
    assert right_only.partitions[0].right_only_key_rows == 1
    assert left_only.partitions[0].left_only_key_rows == 1

    same = _write_batch(
        tmp_path,
        name="same",
        batch_run_id="32000000-0000-0000-0000-000000000001",
        plan=plan,
    )
    same_report = compare_dukascopy_batches(left, same)
    assert not same_report.comparison_passed
    assert same_report.revision_status is DukascopyPilotRevisionStatus.NOT_COMPARABLE
    assert DukascopyBatchFindingCode.SAME_BATCH_RUN in _codes(same_report)

    other_plan = build_dukascopy_acquisition_plan(START, END, partition_days=14)
    other = _write_batch(
        tmp_path,
        name="other-plan",
        batch_run_id="32000000-0000-0000-0000-000000000004",
        plan=other_plan,
    )
    plan_report = compare_dukascopy_batches(left, other)
    assert DukascopyBatchFindingCode.PLAN_MISMATCH in _codes(plan_report)

    (revised / "partitions" / plan.partitions[0].partition_id / "ticks.csv.gz").unlink()
    invalid_report = compare_dukascopy_batches(left, revised)
    assert DukascopyBatchFindingCode.BATCH_VALIDATION_FAILED in _codes(invalid_report)


def test_private_evidence_freeze_and_validation(tmp_path: Path) -> None:
    names = {
        DukascopyEvidenceRole.PROVIDER_PERMISSION: "permission.pdf",
        DukascopyEvidenceRole.TERMS_OF_USE: "terms.pdf",
        DukascopyEvidenceRole.HISTORICAL_EXPORT_DOCUMENTATION: "export.pdf",
    }
    paths = {}
    for role, name in names.items():
        path = tmp_path / name
        path.write_bytes(f"private-{role.value}".encode())
        paths[role] = path
    manifest = freeze_dukascopy_evidence(
        captured_at_utc=datetime(2026, 7, 23, tzinfo=UTC),
        files=paths,
    )
    manifest_path = tmp_path / "source-evidence-manifest.json"
    _write_json(manifest_path, manifest)

    report = validate_dukascopy_evidence(manifest_path)
    assert report.evidence_passed
    assert report.verified_file_count == 3
    assert not report.legal_opinion

    paths[DukascopyEvidenceRole.TERMS_OF_USE].write_bytes(b"changed")
    changed = validate_dukascopy_evidence(manifest_path)
    assert not changed.evidence_passed
    assert {
        DukascopyBatchFindingCode.EVIDENCE_FILE_SIZE_MISMATCH,
        DukascopyBatchFindingCode.EVIDENCE_FILE_HASH_MISMATCH,
    } <= _codes(changed)
    paths[DukascopyEvidenceRole.PROVIDER_PERMISSION].unlink()
    missing = validate_dukascopy_evidence(manifest_path)
    assert DukascopyBatchFindingCode.EVIDENCE_FILE_MISSING in _codes(missing)

    with pytest.raises(ValueError, match="every evidence role"):
        freeze_dukascopy_evidence(
            captured_at_utc=datetime.now(UTC),
            files={DukascopyEvidenceRole.TERMS_OF_USE: tmp_path / "terms.pdf"},
        )
    with pytest.raises(ValidationError, match="canonical order"):
        DukascopyEvidenceManifestV1(
            captured_at_utc=datetime.now(UTC),
            files=tuple(reversed(manifest.files)),
        )
    manifest_path.write_text("not-json", encoding="utf-8")
    with pytest.raises(DukascopyBatchInputError, match="invalid evidence manifest"):
        validate_dukascopy_evidence(manifest_path)


def test_partitioned_java_exporter_is_historical_only_and_versioned() -> None:
    source = Path("tools/dukascopy-jforex/KairosPartitionedTickExporter.java").read_text(
        encoding="utf-8"
    )

    assert "@Configurable" in source
    assert "history.readTicks(" in source
    assert "GZIPOutputStream" in source
    assert "StandardOpenOption.CREATE_NEW" in source
    assert "dukascopy_jforex_plan.v1" in source
    assert "dukascopy_jforex_partition.v1" in source
    assert "dukascopy_jforex_batch.v1" in source
    assert "getEngine(" not in source
    assert "submitOrder(" not in source
    assert "getAccount(" not in source


def test_fingerprint_bound_quarantine_authorizes_only_derived_exclusion(
    tmp_path: Path,
) -> None:
    batch_dir, report_path, registry_path = _write_anomaly_fixture(tmp_path)

    report = adjudicate_dukascopy_batch_quarantine(
        batch_dir,
        report_path,
        registry_path,
    )

    assert report.adjudication_passed
    assert report.derived_quarantine_authorized
    assert not report.raw_batch_passed
    assert not report.performance_research_ready
    assert report.observation_count == 3
    assert report.quarantined_row_count == 2
    assert report.invalid_unique_row_count == 2
    assert report.remaining_callback_count == 3
    assert report.findings == ()
    assert len(report.registry_contract_sha256) == 64
    assert (
        DukascopyBatchQuarantineReportV1.model_validate_json(
            report.model_dump_json(exclude_computed_fields=True)
        )
        == report
    )


def test_quarantine_accepts_verified_serialized_batch_result(tmp_path: Path) -> None:
    batch_dir, report_path, registry_path = _write_anomaly_fixture(
        tmp_path,
        serialized_batch_passed=False,
    )

    report = adjudicate_dukascopy_batch_quarantine(
        batch_dir,
        report_path,
        registry_path,
    )

    assert report.adjudication_passed
    assert not report.raw_batch_passed


def test_adjudicated_repeat_comparison_is_byte_identical_and_still_blocked(
    tmp_path: Path,
) -> None:
    (
        left_batch,
        left_validation,
        left_adjudication,
        right_batch,
        right_validation,
        right_adjudication,
        registry,
    ) = _write_adjudicated_pair(tmp_path)

    comparison = compare_adjudicated_dukascopy_batches(
        left_batch,
        left_validation,
        left_adjudication,
        right_batch,
        right_validation,
        right_adjudication,
        registry,
    )

    assert comparison.comparison_passed
    assert comparison.revision_gate_passed
    assert comparison.revision_status is DukascopyPilotRevisionStatus.BYTE_IDENTICAL
    assert comparison.byte_identical_partitions == 2
    assert comparison.semantically_identical_partitions == 0
    assert comparison.revised_partitions == 0
    assert comparison.left_batch_run_id != comparison.right_batch_run_id
    assert not comparison.left_raw_batch_passed
    assert not comparison.right_raw_batch_passed
    assert not comparison.performance_research_ready
    assert "DERIVED_QUARANTINE_DATASET_AND_LINEAGE_REQUIRED" in (
        comparison.performance_research_blockers
    )

    saved = tmp_path / "adjudicated-comparison.json"
    _write_saved_model(saved, comparison)
    assert load_adjudicated_dukascopy_comparison(saved) == comparison


def test_adjudicated_repeat_comparison_detects_historical_revision(tmp_path: Path) -> None:
    plan = build_dukascopy_acquisition_plan(START, END)
    revised_rows = list(_rows(plan.partitions[1]))
    revised_rows[0] = {**revised_rows[0], "ask": "1.5000"}
    (
        left_batch,
        left_validation,
        left_adjudication,
        right_batch,
        right_validation,
        right_adjudication,
        registry,
    ) = _write_adjudicated_pair(tmp_path, right_rows_by_partition={1: revised_rows})

    comparison = compare_adjudicated_dukascopy_batches(
        left_batch,
        left_validation,
        left_adjudication,
        right_batch,
        right_validation,
        right_adjudication,
        registry,
    )

    assert not comparison.comparison_passed
    assert not comparison.revision_gate_passed
    assert comparison.revision_status is DukascopyPilotRevisionStatus.REVISION_DETECTED
    assert comparison.byte_identical_partitions == 1
    assert comparison.revised_partitions == 1
    assert DukascopyBatchFindingCode.HISTORICAL_REVISION_DETECTED in _codes(comparison)


def test_adjudicated_repeat_comparison_rejects_changed_evidence(tmp_path: Path) -> None:
    (
        left_batch,
        left_validation,
        left_adjudication,
        right_batch,
        right_validation,
        right_adjudication,
        registry,
    ) = _write_adjudicated_pair(tmp_path)

    adjudication_payload = json.loads(right_adjudication.read_text(encoding="utf-8"))
    adjudication_payload["remaining_callback_count"] += 1
    right_adjudication.write_text(
        json.dumps(adjudication_payload, indent=2) + "\n",
        encoding="utf-8",
    )
    with pytest.raises(
        DukascopyAdjudicatedComparisonInputError,
        match="saved adjudication does not match independent recomputation",
    ):
        compare_adjudicated_dukascopy_batches(
            left_batch,
            left_validation,
            left_adjudication,
            right_batch,
            right_validation,
            right_adjudication,
            registry,
        )


def test_adjudicated_repeat_comparison_rejects_payload_tamper(tmp_path: Path) -> None:
    (
        left_batch,
        left_validation,
        left_adjudication,
        right_batch,
        right_validation,
        right_adjudication,
        registry,
    ) = _write_adjudicated_pair(tmp_path)
    right_manifest = DukascopyBatchManifestV1.model_validate_json(
        (right_batch / "batch-manifest.json").read_text(encoding="utf-8")
    )
    ticks = right_batch / right_manifest.partitions[1].ticks_path
    with ticks.open("ab") as stream:
        stream.write(b"tamper")

    with pytest.raises(
        DukascopyAdjudicatedComparisonInputError,
        match="tick size differs from the batch manifest",
    ):
        compare_adjudicated_dukascopy_batches(
            left_batch,
            left_validation,
            left_adjudication,
            right_batch,
            right_validation,
            right_adjudication,
            registry,
        )


def test_adjudicated_comparison_loader_rejects_computed_result_tamper(
    tmp_path: Path,
) -> None:
    (
        left_batch,
        left_validation,
        left_adjudication,
        right_batch,
        right_validation,
        right_adjudication,
        registry,
    ) = _write_adjudicated_pair(tmp_path)
    comparison = compare_adjudicated_dukascopy_batches(
        left_batch,
        left_validation,
        left_adjudication,
        right_batch,
        right_validation,
        right_adjudication,
        registry,
    )
    saved = tmp_path / "adjudicated-comparison.json"
    payload = comparison.model_dump(mode="json")
    payload["revision_gate_passed"] = False
    saved.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")

    with pytest.raises(
        DukascopyAdjudicatedComparisonInputError,
        match="serialized revision_gate_passed does not match",
    ):
        load_adjudicated_dukascopy_comparison(saved)


def test_adjudicated_comparison_model_rejects_partition_count_mismatch(
    tmp_path: Path,
) -> None:
    (
        left_batch,
        left_validation,
        left_adjudication,
        right_batch,
        right_validation,
        right_adjudication,
        registry,
    ) = _write_adjudicated_pair(tmp_path)
    comparison = compare_adjudicated_dukascopy_batches(
        left_batch,
        left_validation,
        left_adjudication,
        right_batch,
        right_validation,
        right_adjudication,
        registry,
    )
    payload = comparison.model_dump(exclude_computed_fields=True)
    payload["byte_identical_partitions"] += 1

    with pytest.raises(ValidationError, match="partition comparison counts"):
        DukascopyAdjudicatedBatchComparisonV1.model_validate(payload)


@pytest.mark.parametrize(
    ("mutation", "expected_message"),
    [
        ("missing-ticks", "missing tick payload"),
        ("missing-manifest", "missing partition manifest"),
        ("changed-ticks", "tick SHA-256 differs"),
        ("changed-manifest", "partition-manifest SHA-256 differs"),
    ],
)
def test_adjudicated_repeat_comparison_rejects_all_payload_integrity_failures(
    tmp_path: Path,
    mutation: str,
    expected_message: str,
) -> None:
    (
        left_batch,
        left_validation,
        left_adjudication,
        right_batch,
        right_validation,
        right_adjudication,
        registry,
    ) = _write_adjudicated_pair(tmp_path)
    right_manifest = DukascopyBatchManifestV1.model_validate_json(
        (right_batch / "batch-manifest.json").read_text(encoding="utf-8")
    )
    summary = right_manifest.partitions[1]
    ticks = right_batch / summary.ticks_path
    manifest = right_batch / summary.manifest_path
    if mutation == "missing-ticks":
        ticks.unlink()
    elif mutation == "missing-manifest":
        manifest.unlink()
    elif mutation == "changed-ticks":
        content = bytearray(ticks.read_bytes())
        content[-1] ^= 1
        ticks.write_bytes(content)
    else:
        with manifest.open("ab") as stream:
            stream.write(b" ")

    with pytest.raises(DukascopyAdjudicatedComparisonInputError, match=expected_message):
        compare_adjudicated_dukascopy_batches(
            left_batch,
            left_validation,
            left_adjudication,
            right_batch,
            right_validation,
            right_adjudication,
            registry,
        )


def test_adjudicated_repeat_comparison_rejects_invalid_contract_and_report(
    tmp_path: Path,
) -> None:
    (
        left_batch,
        left_validation,
        left_adjudication,
        right_batch,
        right_validation,
        right_adjudication,
        registry,
    ) = _write_adjudicated_pair(tmp_path)
    registry.write_text("not-json", encoding="utf-8")
    with pytest.raises(
        DukascopyAdjudicatedComparisonInputError,
        match="invalid known anomaly registry",
    ):
        compare_adjudicated_dukascopy_batches(
            left_batch,
            left_validation,
            left_adjudication,
            right_batch,
            right_validation,
            right_adjudication,
            registry,
        )


def test_adjudicated_comparison_defensively_blocks_mismatched_scopes(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    (
        left_batch,
        left_validation,
        left_adjudication_path,
        right_batch,
        right_validation,
        right_adjudication_path,
        registry,
    ) = _write_adjudicated_pair(tmp_path)
    original = adjudicated_comparison._verify_adjudication
    call_count = 0

    def mismatched(*args, **kwargs):
        nonlocal call_count
        call_count += 1
        plan, batch, report = original(*args, **kwargs)
        if call_count == 2:
            report = report.model_copy(update={"quarantined_row_count": 1})
        return plan, batch, report

    monkeypatch.setattr(adjudicated_comparison, "_verify_adjudication", mismatched)
    comparison = compare_adjudicated_dukascopy_batches(
        left_batch,
        left_validation,
        left_adjudication_path,
        right_batch,
        right_validation,
        right_adjudication_path,
        registry,
    )

    assert comparison.revision_status is DukascopyPilotRevisionStatus.NOT_COMPARABLE
    assert not comparison.comparison_passed
    assert DukascopyBatchFindingCode.QUARANTINE_SCOPE_MISMATCH in _codes(comparison)


@pytest.mark.parametrize("serialized", [[], {"comparison_passed": "true"}])
def test_adjudicated_comparison_loader_rejects_invalid_shapes(
    tmp_path: Path,
    serialized: object,
) -> None:
    saved = tmp_path / "invalid-comparison.json"
    saved.write_text(json.dumps(serialized), encoding="utf-8")

    with pytest.raises(DukascopyAdjudicatedComparisonInputError):
        load_adjudicated_dukascopy_comparison(saved)


@pytest.mark.parametrize(
    ("serialized_value", "expected_message"),
    [
        (True, "does not match the independently recomputed result"),
        ("false", "must be a JSON boolean"),
    ],
)
def test_quarantine_rejects_invalid_serialized_batch_result(
    tmp_path: Path,
    serialized_value: object,
    expected_message: str,
) -> None:
    batch_dir, report_path, registry_path = _write_anomaly_fixture(tmp_path)
    payload = json.loads(report_path.read_text(encoding="utf-8"))
    payload["batch_passed"] = serialized_value
    report_path.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")

    with pytest.raises(DukascopyQuarantineInputError, match=expected_message):
        adjudicate_dukascopy_batch_quarantine(batch_dir, report_path, registry_path)


def test_quarantine_report_loader_remains_strict_for_other_fields(tmp_path: Path) -> None:
    batch_dir, report_path, registry_path = _write_anomaly_fixture(tmp_path)
    payload = json.loads(report_path.read_text(encoding="utf-8"))
    payload["unexpected_field"] = "must fail closed"
    report_path.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")

    with pytest.raises(DukascopyQuarantineInputError, match="Extra inputs are not permitted"):
        adjudicate_dukascopy_batch_quarantine(batch_dir, report_path, registry_path)


@pytest.mark.parametrize(
    ("policy_changes", "expected_message"),
    [
        (
            {
                "partition_ticks_sha256": "f" * 64,
                "observations": (
                    {
                        "batch_run_id": "32000000-0000-0000-0000-000000000001",
                        "kind": "FULL_BATCH",
                        "callback_count": 3,
                        "ticks_sha256": "f" * 64,
                        "csv_sha256": "PLACEHOLDER",
                        "evidence_container_sha256": "1" * 64,
                    },
                ),
            },
            "tick SHA-256 differs",
        ),
    ],
)
def test_quarantine_fingerprint_mismatch_fails_closed(
    tmp_path: Path,
    policy_changes: Mapping[str, object],
    expected_message: str,
) -> None:
    batch_dir, report_path, registry_path = _write_anomaly_fixture(tmp_path)
    registry_payload = json.loads(registry_path.read_text(encoding="utf-8"))
    entry = registry_payload["entries"][0]
    entry["partition_ticks_sha256"] = policy_changes["partition_ticks_sha256"]
    for observation in entry["observations"]:
        observation["ticks_sha256"] = policy_changes["partition_ticks_sha256"]
    registry_path.write_text(json.dumps(registry_payload, indent=2) + "\n", encoding="utf-8")

    report = adjudicate_dukascopy_batch_quarantine(
        batch_dir,
        report_path,
        registry_path,
    )

    assert not report.adjudication_passed
    assert not report.derived_quarantine_authorized
    assert any(expected_message in item.message for item in report.findings)


def test_quarantine_interval_must_equal_complete_invalid_row_set(tmp_path: Path) -> None:
    partition = build_dukascopy_acquisition_plan(START, END).partitions[0]
    first = partition.requested_from_utc + timedelta(seconds=1)
    second = partition.requested_from_utc + timedelta(seconds=2)
    batch_dir, report_path, registry_path = _write_anomaly_fixture(
        tmp_path,
        policy_changes={
            "quarantine_to_exclusive_utc": second,
            "last_invalid_event_time_utc": first,
            "first_post_quarantine_event_time_utc": second,
            "invalid_unique_row_count": 1,
        },
    )

    report = adjudicate_dukascopy_batch_quarantine(
        batch_dir,
        report_path,
        registry_path,
    )

    assert not report.adjudication_passed
    assert report.quarantined_row_count == 1
    assert report.invalid_unique_row_count == 2
    assert {
        "unique invalid-row count does not exactly match the policy",
        "invalid rows exist outside the approved quarantine interval",
        "last invalid event time differs from the policy",
    } <= {item.message for item in report.findings}


def test_quarantine_report_findings_must_match_exactly(tmp_path: Path) -> None:
    batch_dir, report_path, registry_path = _write_anomaly_fixture(tmp_path)
    payload = json.loads(report_path.read_text(encoding="utf-8"))
    payload["findings"].append(
        {
            "code": "UNKNOWN_VERSION",
            "severity": "WARN",
            "count": 1,
            "sample_messages": ["jforex_version is unknown"],
        }
    )
    report_path.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")

    report = adjudicate_dukascopy_batch_quarantine(
        batch_dir,
        report_path,
        registry_path,
    )

    assert not report.adjudication_passed
    assert any("report findings" in item.message for item in report.findings)


def test_quarantine_registry_and_observations_reject_weak_evidence(tmp_path: Path) -> None:
    _, _, registry_path = _write_anomaly_fixture(tmp_path)
    payload = json.loads(registry_path.read_text(encoding="utf-8"))
    observation = payload["entries"][0]["observations"][2]
    observation.pop("cache_purge_evidence_sha256")
    with pytest.raises(ValidationError, match="cache-purge evidence"):
        DukascopyKnownAnomalyRegistryV1.model_validate(payload)

    payload = json.loads(registry_path.read_text(encoding="utf-8"))
    payload["entries"][0]["observations"][0]["cache_purge_evidence_sha256"] = "5" * 64
    with pytest.raises(ValidationError, match="cache-purge evidence"):
        DukascopyKnownAnomalyRegistryV1.model_validate(payload)

    with pytest.raises(ValidationError, match="outside the approved scope"):
        payload["entries"][0]["expected_report_findings"][0] = {
            "code": "HEADER_MISMATCH",
            "severity": "BLOCK",
            "count": 1,
        }
        DukascopyKnownAnomalyRegistryV1.model_validate(payload)


def test_quarantine_registry_rejects_inconsistent_reproducibility_contract(
    tmp_path: Path,
) -> None:
    _, _, registry_path = _write_anomaly_fixture(tmp_path)
    baseline = json.loads(registry_path.read_text(encoding="utf-8"))

    mutations = (
        (
            "event boundaries",
            lambda entry: entry.update(
                {"last_invalid_event_time_utc": entry["quarantine_to_exclusive_utc"]}
            ),
        ),
        (
            "finding codes",
            lambda entry: entry["expected_report_findings"][1].update({"code": "CROSSED_QUOTE"}),
        ),
        (
            "lexical order",
            lambda entry: entry.update(
                {"expected_report_findings": list(reversed(entry["expected_report_findings"]))}
            ),
        ),
        (
            "unique invalid rows",
            lambda entry: entry.update({"invalid_unique_row_count": 3}),
        ),
        (
            "distinct batch run IDs",
            lambda entry: entry["observations"][1].update(
                {"batch_run_id": entry["observations"][0]["batch_run_id"]}
            ),
        ),
        (
            "full-batch observation",
            lambda entry: entry["observations"][0].update({"kind": "TARGETED_REPEAT"}),
        ),
        (
            "after cache purge",
            lambda entry: (
                entry["observations"][2].update({"kind": "TARGETED_REPEAT"}),
                entry["observations"][2].pop("cache_purge_evidence_sha256"),
            ),
        ),
        (
            "frozen partition fingerprint",
            lambda entry: entry["observations"][0].update({"callback_count": 4}),
        ),
    )
    for expected_message, mutate in mutations:
        payload = copy.deepcopy(baseline)
        mutate(payload["entries"][0])
        with pytest.raises(ValidationError, match=expected_message):
            DukascopyKnownAnomalyRegistryV1.model_validate(payload)

    duplicate_id = copy.deepcopy(baseline)
    duplicate_id["entries"].append(copy.deepcopy(duplicate_id["entries"][0]))
    with pytest.raises(ValidationError, match="anomaly IDs"):
        DukascopyKnownAnomalyRegistryV1.model_validate(duplicate_id)

    duplicate_scope = copy.deepcopy(baseline)
    second = copy.deepcopy(duplicate_scope["entries"][0])
    second["anomaly_id"] = "different-anomaly-id"
    duplicate_scope["entries"].append(second)
    with pytest.raises(ValidationError, match="plan and partition scopes"):
        DukascopyKnownAnomalyRegistryV1.model_validate(duplicate_scope)


def test_quarantine_invalid_registry_and_unmatched_plan_raise(tmp_path: Path) -> None:
    batch_dir, report_path, registry_path = _write_anomaly_fixture(tmp_path)
    registry_path.write_text("not-json", encoding="utf-8")
    with pytest.raises(DukascopyQuarantineInputError, match="invalid known anomaly registry"):
        adjudicate_dukascopy_batch_quarantine(batch_dir, report_path, registry_path)

    _, _, registry_path = _write_anomaly_fixture(tmp_path / "other")
    payload = json.loads(registry_path.read_text(encoding="utf-8"))
    payload["entries"][0]["approved_plan_contract_sha256"] = "e" * 64
    registry_path.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
    with pytest.raises(DukascopyQuarantineInputError, match="exactly one entry"):
        adjudicate_dukascopy_batch_quarantine(batch_dir, report_path, registry_path)


def test_anomaly_observation_kind_is_explicit() -> None:
    assert (
        DukascopyAnomalyObservationKind.TARGETED_REPEAT_AFTER_CACHE_PURGE.value
        == "TARGETED_REPEAT_AFTER_CACHE_PURGE"
    )
    with pytest.raises(ValidationError, match="cache-purge evidence"):
        DukascopyAnomalyObservationV1(
            batch_run_id="32000000-0000-0000-0000-000000000003",
            kind="TARGETED_REPEAT_AFTER_CACHE_PURGE",
            callback_count=1,
            ticks_sha256="1" * 64,
            csv_sha256="2" * 64,
            evidence_container_sha256="3" * 64,
        )
