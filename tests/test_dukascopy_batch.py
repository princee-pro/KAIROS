"""Partitioned official-JForex acquisition and evidence tests."""

from __future__ import annotations

import csv
import gzip
import io
import json
from collections.abc import Iterable, Mapping
from contextlib import suppress
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest
from pydantic import ValidationError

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
