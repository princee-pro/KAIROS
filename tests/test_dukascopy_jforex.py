"""Official Dukascopy JForex pilot validation tests."""

from __future__ import annotations

import csv
import json
from collections.abc import Iterable, Mapping
from pathlib import Path

import pytest

from kairos.data import (
    DukascopyPilotComparisonFindingCode,
    DukascopyPilotFindingCode,
    DukascopyPilotInputError,
    DukascopyPilotRevisionStatus,
    compare_dukascopy_pilots,
    sha256_file,
    validate_dukascopy_pilot,
)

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
BASE_ROW = {
    "callback_sequence": "1",
    "event_time_epoch_ms": "1704672000000",
    "event_time_utc": "2024-01-08T00:00:00.000Z",
    "instrument": "EUR/USD",
    "bid": "1.10000",
    "ask": "1.10010",
    "bid_volume": "1.5",
    "ask_volume": "2.5",
}


def _row(**changes: str) -> dict[str, str]:
    result = BASE_ROW.copy()
    result.update(changes)
    return result


def _write_pilot(
    tmp_path: Path,
    *,
    name: str = "pilot",
    rows: Iterable[Mapping[str, str]] = (BASE_ROW,),
    header: tuple[str, ...] = HEADER,
    manifest_changes: Mapping[str, object] | None = None,
) -> tuple[Path, Path]:
    folder = tmp_path / name
    folder.mkdir(parents=True, exist_ok=True)
    ticks = folder / "ticks.csv"
    materialized = tuple(rows)
    with ticks.open("w", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=header, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(materialized)

    manifest: dict[str, object] = {
        "schema_version": "dukascopy_jforex_acquisition.v1",
        "source": "dukascopy-jforex-history",
        "instrument": "EUR/USD",
        "acquisition_run_id": "32000000-0000-0000-0000-000000000001",
        "requested_from_utc": "2024-01-08T00:00:00.000Z",
        "requested_to_inclusive_utc": "2024-01-14T23:59:59.999Z",
        "acquisition_started_utc": "2026-07-22T10:00:00.000Z",
        "acquisition_finished_utc": "2026-07-22T10:01:00.000Z",
        "jforex_version": "4.0-test",
        "jforex_api_version": "2.13.99-test",
        "all_data_loaded": True,
        "callback_count": len(materialized),
        "ticks_csv_sha256": sha256_file(ticks),
        "notes": "Unmodified test callback stream.",
    }
    if manifest_changes:
        manifest.update(manifest_changes)
    manifest_path = folder / "acquisition-manifest.json"
    manifest_path.write_text(json.dumps(manifest), encoding="utf-8")
    return ticks, manifest_path


def _codes(report) -> set[DukascopyPilotFindingCode]:
    return {finding.code for finding in report.findings}


def test_valid_pilot_passes_acquisition_but_remains_research_blocked(tmp_path: Path) -> None:
    rows = (
        BASE_ROW,
        _row(callback_sequence="2"),
        _row(
            callback_sequence="3",
            event_time_epoch_ms="1704672061000",
            event_time_utc="2024-01-08T00:01:01.000Z",
            bid="1.10020",
            ask="1.10035",
        ),
    )
    ticks, manifest = _write_pilot(tmp_path, rows=rows)

    report = validate_dukascopy_pilot(ticks, manifest)

    assert report.acquisition_passed
    assert not report.research_ready
    assert report.research_blockers == (
        "POINT_IN_TIME_AVAILABILITY_POLICY_UNRESOLVED",
        "SECOND_ACQUISITION_REVISION_COMPARISON_REQUIRED",
    )
    assert report.row_count == 3
    assert report.repeated_timestamp_rows == 1
    assert report.consecutive_exact_duplicate_rows == 1
    assert report.gaps_over_60_seconds == 1
    assert report.maximum_gap_ms == 61_000
    assert report.first_event_time.isoformat() == "2024-01-08T00:00:00+00:00"
    assert report.last_event_time.isoformat() == "2024-01-08T00:01:01+00:00"
    assert report.minimum_spread_bps is not None
    assert report.maximum_spread_bps is not None
    assert _codes(report) == {
        DukascopyPilotFindingCode.REPEATED_TIMESTAMP,
        DukascopyPilotFindingCode.CONSECUTIVE_EXACT_DUPLICATE,
        DukascopyPilotFindingCode.LARGE_EVENT_GAP,
    }


def test_manifest_and_file_integrity_blockers_are_aggregated(tmp_path: Path) -> None:
    ticks, manifest = _write_pilot(
        tmp_path,
        manifest_changes={
            "requested_from_utc": "2024-01-09T00:00:00.000Z",
            "acquisition_started_utc": "2024-01-10T00:00:00.000Z",
            "acquisition_finished_utc": "2024-01-10T00:01:00.000Z",
            "jforex_version": "unknown",
            "jforex_api_version": "UNKNOWN",
            "all_data_loaded": False,
            "callback_count": 2,
            "ticks_csv_sha256": "0" * 64,
        },
    )

    report = validate_dukascopy_pilot(ticks, manifest)

    assert not report.acquisition_passed
    assert _codes(report) == {
        DukascopyPilotFindingCode.REQUEST_INTERVAL_MISMATCH,
        DukascopyPilotFindingCode.ACQUISITION_PRECEDES_DATA,
        DukascopyPilotFindingCode.INCOMPLETE_DOWNLOAD,
        DukascopyPilotFindingCode.UNKNOWN_VERSION,
        DukascopyPilotFindingCode.HASH_MISMATCH,
        DukascopyPilotFindingCode.CALLBACK_COUNT_MISMATCH,
    }
    unknown = next(
        finding
        for finding in report.findings
        if finding.code is DukascopyPilotFindingCode.UNKNOWN_VERSION
    )
    assert unknown.count == 2


@pytest.mark.parametrize(
    ("manifest_changes", "match"),
    [
        ({"source": "website"}, "source"),
        ({"instrument": "GBP/USD"}, "instrument"),
        (
            {
                "acquisition_started_utc": "2026-07-22T10:02:00.000Z",
                "acquisition_finished_utc": "2026-07-22T10:01:00.000Z",
            },
            "finish cannot precede",
        ),
    ],
)
def test_invalid_manifest_is_rejected(
    tmp_path: Path, manifest_changes: Mapping[str, object], match: str
) -> None:
    ticks, manifest = _write_pilot(tmp_path, manifest_changes=manifest_changes)

    with pytest.raises(DukascopyPilotInputError, match=match):
        validate_dukascopy_pilot(ticks, manifest)


def test_malformed_or_missing_inputs_are_rejected(tmp_path: Path) -> None:
    ticks, manifest = _write_pilot(tmp_path)
    manifest.write_text("not-json", encoding="utf-8")
    with pytest.raises(DukascopyPilotInputError, match="invalid acquisition manifest"):
        validate_dukascopy_pilot(ticks, manifest)

    _, valid_manifest = _write_pilot(tmp_path)
    ticks.unlink()
    with pytest.raises(DukascopyPilotInputError, match="cannot read ticks file"):
        validate_dukascopy_pilot(ticks, valid_manifest)


def test_wrong_header_and_empty_file_fail_closed(tmp_path: Path) -> None:
    ticks, manifest = _write_pilot(
        tmp_path,
        rows=(),
        header=("wrong",),
        manifest_changes={"callback_count": 1},
    )

    report = validate_dukascopy_pilot(ticks, manifest)

    assert not report.acquisition_passed
    assert report.row_count == 0
    assert _codes(report) == {
        DukascopyPilotFindingCode.HEADER_MISMATCH,
        DukascopyPilotFindingCode.EMPTY_DATA,
        DukascopyPilotFindingCode.CALLBACK_COUNT_MISMATCH,
    }


def test_bad_row_shape_fails_closed(tmp_path: Path) -> None:
    ticks, manifest = _write_pilot(tmp_path)
    ticks.write_text(
        ",".join(HEADER) + "\n" + ",".join(BASE_ROW.values()) + ",extra\n",
        encoding="utf-8",
    )
    payload = json.loads(manifest.read_text(encoding="utf-8"))
    payload["ticks_csv_sha256"] = sha256_file(ticks)
    manifest.write_text(json.dumps(payload), encoding="utf-8")

    report = validate_dukascopy_pilot(ticks, manifest)

    assert DukascopyPilotFindingCode.ROW_SHAPE_INVALID in _codes(report)


def test_sequence_time_instrument_and_price_failures_are_reported(tmp_path: Path) -> None:
    rows = (
        _row(
            callback_sequence="bad",
            event_time_epoch_ms="bad",
            event_time_utc="bad-time",
            instrument="GBP/USD",
            bid="NaN",
            ask="not-a-number",
        ),
        _row(
            callback_sequence="9",
            event_time_epoch_ms="1704672001001",
            event_time_utc="2024-01-08T00:00:01.000Z",
            bid="1.20000",
            ask="1.10000",
            bid_volume="0",
        ),
        _row(
            callback_sequence="3",
            event_time_epoch_ms="1704671999000",
            event_time_utc="2024-01-07T23:59:59.000Z",
        ),
    )
    ticks, manifest = _write_pilot(tmp_path, rows=rows)

    report = validate_dukascopy_pilot(ticks, manifest)

    assert not report.acquisition_passed
    assert {
        DukascopyPilotFindingCode.CALLBACK_SEQUENCE_INVALID,
        DukascopyPilotFindingCode.EVENT_TIME_INVALID,
        DukascopyPilotFindingCode.EVENT_TIME_MISMATCH,
        DukascopyPilotFindingCode.EVENT_TIME_OUT_OF_RANGE,
        DukascopyPilotFindingCode.EVENT_TIME_REGRESSION,
        DukascopyPilotFindingCode.INSTRUMENT_MISMATCH,
        DukascopyPilotFindingCode.NUMERIC_VALUE_INVALID,
        DukascopyPilotFindingCode.NON_POSITIVE_VALUE,
        DukascopyPilotFindingCode.CROSSED_QUOTE,
    } <= _codes(report)


def test_finding_samples_are_bounded(tmp_path: Path) -> None:
    rows = tuple(_row(callback_sequence="bad") for _ in range(5))
    ticks, manifest = _write_pilot(tmp_path, rows=rows)

    report = validate_dukascopy_pilot(ticks, manifest)
    finding = next(
        item
        for item in report.findings
        if item.code is DukascopyPilotFindingCode.CALLBACK_SEQUENCE_INVALID
    )

    assert finding.count == 5
    assert len(finding.sample_messages) == 3


def test_distinct_byte_identical_acquisitions_resolve_revision_gate(tmp_path: Path) -> None:
    rows = (
        BASE_ROW,
        _row(
            callback_sequence="2",
            event_time_epoch_ms="1704672001000",
            event_time_utc="2024-01-08T00:00:01.000Z",
        ),
    )
    left_ticks, left_manifest = _write_pilot(tmp_path, name="left", rows=rows)
    right_ticks, right_manifest = _write_pilot(
        tmp_path,
        name="right",
        rows=rows,
        manifest_changes={
            "acquisition_run_id": "32000000-0000-0000-0000-000000000002",
            "acquisition_started_utc": "2026-07-22T10:02:00.000Z",
            "acquisition_finished_utc": "2026-07-22T10:03:00.000Z",
        },
    )

    report = compare_dukascopy_pilots(
        left_ticks,
        left_manifest,
        right_ticks,
        right_manifest,
    )

    assert report.comparison_passed
    assert report.byte_identical
    assert report.revision_status is DukascopyPilotRevisionStatus.BYTE_IDENTICAL
    assert not report.historical_revision_detected
    assert report.acquisition_start_separation_ms == 120_000
    assert report.unchanged_key_rows == 2
    assert report.revised_key_rows == 0
    assert report.left_only_key_rows == 0
    assert report.right_only_key_rows == 0
    assert report.callback_sequence_mismatch_rows == 0
    assert report.research_blockers == ("POINT_IN_TIME_AVAILABILITY_POLICY_UNRESOLVED",)


def test_semantically_identical_ticks_report_serialization_change(tmp_path: Path) -> None:
    left_ticks, left_manifest = _write_pilot(
        tmp_path,
        name="left",
        rows=(
            BASE_ROW,
            _row(callback_sequence="2", bid="1.10001", ask="1.10011"),
        ),
    )
    right_ticks, right_manifest = _write_pilot(
        tmp_path,
        name="right",
        rows=(
            _row(bid="1.1000", ask="1.100100"),
            _row(callback_sequence="2", bid="1.100010", ask="1.100110"),
        ),
        manifest_changes={
            "acquisition_run_id": "32000000-0000-0000-0000-000000000002",
            "acquisition_started_utc": "2026-07-22T10:02:00.000Z",
            "acquisition_finished_utc": "2026-07-22T10:03:00.000Z",
            "jforex_api_version": "2.14-test",
        },
    )

    report = compare_dukascopy_pilots(
        left_ticks,
        left_manifest,
        right_ticks,
        right_manifest,
    )

    assert report.comparison_passed
    assert not report.byte_identical
    assert report.revision_status is DukascopyPilotRevisionStatus.SEMANTICALLY_IDENTICAL
    assert report.unchanged_key_rows == 2
    assert {finding.code for finding in report.findings} == {
        DukascopyPilotComparisonFindingCode.JFOREX_VERSION_MISMATCH,
        DukascopyPilotComparisonFindingCode.SERIALIZATION_CHANGED,
    }


def test_keyed_comparison_detects_revised_and_one_sided_rows(tmp_path: Path) -> None:
    left_rows = (
        BASE_ROW,
        _row(
            callback_sequence="2",
            event_time_epoch_ms="1704672002000",
            event_time_utc="2024-01-08T00:00:02.000Z",
        ),
        _row(
            callback_sequence="3",
            event_time_epoch_ms="1704672003000",
            event_time_utc="2024-01-08T00:00:03.000Z",
        ),
    )
    right_rows = (
        _row(ask="1.10020"),
        _row(
            callback_sequence="2",
            event_time_epoch_ms="1704672001000",
            event_time_utc="2024-01-08T00:00:01.000Z",
        ),
        _row(
            callback_sequence="3",
            event_time_epoch_ms="1704672002000",
            event_time_utc="2024-01-08T00:00:02.000Z",
        ),
    )
    left_ticks, left_manifest = _write_pilot(tmp_path, name="left", rows=left_rows)
    right_ticks, right_manifest = _write_pilot(
        tmp_path,
        name="right",
        rows=right_rows,
        manifest_changes={
            "acquisition_run_id": "32000000-0000-0000-0000-000000000002",
            "acquisition_started_utc": "2026-07-22T10:02:00.000Z",
            "acquisition_finished_utc": "2026-07-22T10:03:00.000Z",
        },
    )

    report = compare_dukascopy_pilots(
        left_ticks,
        left_manifest,
        right_ticks,
        right_manifest,
    )

    assert report.comparison_passed
    assert report.historical_revision_detected
    assert report.revision_status is DukascopyPilotRevisionStatus.REVISION_DETECTED
    assert report.unchanged_key_rows == 1
    assert report.revised_key_rows == 1
    assert report.left_only_key_rows == 1
    assert report.right_only_key_rows == 1
    assert report.callback_sequence_mismatch_rows == 1
    assert "HISTORICAL_REVISION_REVIEW_REQUIRED" in report.research_blockers


def test_comparison_fails_closed_for_same_or_invalid_acquisition(tmp_path: Path) -> None:
    left_ticks, left_manifest = _write_pilot(tmp_path, name="left")
    same_ticks, same_manifest = _write_pilot(tmp_path, name="same")

    same = compare_dukascopy_pilots(
        left_ticks,
        left_manifest,
        same_ticks,
        same_manifest,
    )

    assert not same.comparison_passed
    assert same.revision_status is DukascopyPilotRevisionStatus.NOT_COMPARABLE
    assert {finding.code for finding in same.findings} == {
        DukascopyPilotComparisonFindingCode.SAME_ACQUISITION_RUN
    }

    invalid_ticks, invalid_manifest = _write_pilot(
        tmp_path,
        name="invalid",
        manifest_changes={
            "acquisition_run_id": "32000000-0000-0000-0000-000000000002",
            "acquisition_started_utc": "2026-07-22T10:02:00.000Z",
            "acquisition_finished_utc": "2026-07-22T10:03:00.000Z",
            "all_data_loaded": False,
        },
    )
    invalid = compare_dukascopy_pilots(
        left_ticks,
        left_manifest,
        invalid_ticks,
        invalid_manifest,
    )

    assert not invalid.comparison_passed
    assert {finding.code for finding in invalid.findings} == {
        DukascopyPilotComparisonFindingCode.ACQUISITION_VALIDATION_FAILED
    }
