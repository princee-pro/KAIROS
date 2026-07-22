"""Fail-closed validation for the private Dukascopy JForex pilot handoff."""

from __future__ import annotations

import csv
from collections import Counter
from collections.abc import Iterator
from datetime import UTC, datetime
from decimal import Decimal, InvalidOperation
from enum import StrEnum
from pathlib import Path
from typing import Literal
from uuid import UUID

from pydantic import Field, ValidationError, computed_field, model_validator

from kairos.contracts import StrictContract
from kairos.contracts.types import NonEmptyString, UtcDatetime
from kairos.data.manifest import sha256_file

EXPECTED_HEADER = (
    "callback_sequence",
    "event_time_epoch_ms",
    "event_time_utc",
    "instrument",
    "bid",
    "ask",
    "bid_volume",
    "ask_volume",
)
EXPECTED_FROM = datetime(2024, 1, 8, tzinfo=UTC)
EXPECTED_TO_INCLUSIVE = datetime(2024, 1, 14, 23, 59, 59, 999_000, tzinfo=UTC)
EPOCH = datetime(1970, 1, 1, tzinfo=UTC)
MAX_SAMPLES_PER_CODE = 3
LARGE_GAP_MS = 60_000


class DukascopyPilotInputError(ValueError):
    """Raised when a pilot file cannot be opened or its manifest cannot be parsed."""


class DukascopyPilotFindingSeverity(StrEnum):
    BLOCK = "BLOCK"
    WARN = "WARN"


class DukascopyPilotFindingCode(StrEnum):
    REQUEST_INTERVAL_MISMATCH = "REQUEST_INTERVAL_MISMATCH"
    ACQUISITION_PRECEDES_DATA = "ACQUISITION_PRECEDES_DATA"
    INCOMPLETE_DOWNLOAD = "INCOMPLETE_DOWNLOAD"
    UNKNOWN_VERSION = "UNKNOWN_VERSION"
    HASH_MISMATCH = "HASH_MISMATCH"
    HEADER_MISMATCH = "HEADER_MISMATCH"
    EMPTY_DATA = "EMPTY_DATA"
    ROW_SHAPE_INVALID = "ROW_SHAPE_INVALID"
    CALLBACK_SEQUENCE_INVALID = "CALLBACK_SEQUENCE_INVALID"
    EVENT_TIME_INVALID = "EVENT_TIME_INVALID"
    EVENT_TIME_MISMATCH = "EVENT_TIME_MISMATCH"
    EVENT_TIME_OUT_OF_RANGE = "EVENT_TIME_OUT_OF_RANGE"
    EVENT_TIME_REGRESSION = "EVENT_TIME_REGRESSION"
    INSTRUMENT_MISMATCH = "INSTRUMENT_MISMATCH"
    NUMERIC_VALUE_INVALID = "NUMERIC_VALUE_INVALID"
    NON_POSITIVE_VALUE = "NON_POSITIVE_VALUE"
    CROSSED_QUOTE = "CROSSED_QUOTE"
    CALLBACK_COUNT_MISMATCH = "CALLBACK_COUNT_MISMATCH"
    REPEATED_TIMESTAMP = "REPEATED_TIMESTAMP"
    CONSECUTIVE_EXACT_DUPLICATE = "CONSECUTIVE_EXACT_DUPLICATE"
    LARGE_EVENT_GAP = "LARGE_EVENT_GAP"


class DukascopyPilotComparisonFindingCode(StrEnum):
    ACQUISITION_VALIDATION_FAILED = "ACQUISITION_VALIDATION_FAILED"
    SAME_ACQUISITION_RUN = "SAME_ACQUISITION_RUN"
    JFOREX_VERSION_MISMATCH = "JFOREX_VERSION_MISMATCH"
    SERIALIZATION_CHANGED = "SERIALIZATION_CHANGED"
    HISTORICAL_REVISION_DETECTED = "HISTORICAL_REVISION_DETECTED"


class DukascopyPilotRevisionStatus(StrEnum):
    NOT_COMPARABLE = "NOT_COMPARABLE"
    BYTE_IDENTICAL = "BYTE_IDENTICAL"
    SEMANTICALLY_IDENTICAL = "SEMANTICALLY_IDENTICAL"
    REVISION_DETECTED = "REVISION_DETECTED"


class DukascopyPilotManifestV1(StrictContract):
    schema_version: Literal["dukascopy_jforex_acquisition.v1"]
    source: Literal["dukascopy-jforex-history"]
    instrument: Literal["EUR/USD"]
    acquisition_run_id: UUID
    requested_from_utc: UtcDatetime
    requested_to_inclusive_utc: UtcDatetime
    acquisition_started_utc: UtcDatetime
    acquisition_finished_utc: UtcDatetime
    jforex_version: NonEmptyString
    jforex_api_version: NonEmptyString
    all_data_loaded: bool
    callback_count: int = Field(ge=0)
    ticks_csv_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    notes: NonEmptyString

    @model_validator(mode="after")
    def validate_acquisition_range(self) -> DukascopyPilotManifestV1:
        if self.acquisition_finished_utc < self.acquisition_started_utc:
            raise ValueError("acquisition finish cannot precede acquisition start")
        return self


class DukascopyPilotFindingV1(StrictContract):
    code: DukascopyPilotFindingCode
    severity: DukascopyPilotFindingSeverity
    count: int = Field(gt=0)
    sample_messages: tuple[str, ...] = Field(min_length=1, max_length=MAX_SAMPLES_PER_CODE)


class DukascopyPilotReportV1(StrictContract):
    schema_version: Literal["dukascopy_jforex_report.v1"] = "dukascopy_jforex_report.v1"
    ticks_path: str
    manifest_path: str
    ticks_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    row_count: int = Field(ge=0)
    first_event_time: UtcDatetime | None
    last_event_time: UtcDatetime | None
    repeated_timestamp_rows: int = Field(ge=0)
    consecutive_exact_duplicate_rows: int = Field(ge=0)
    gaps_over_60_seconds: int = Field(ge=0)
    maximum_gap_ms: int = Field(ge=0)
    minimum_spread_bps: Decimal | None
    maximum_spread_bps: Decimal | None
    findings: tuple[DukascopyPilotFindingV1, ...]
    research_ready: Literal[False] = False
    research_blockers: tuple[str, ...] = (
        "POINT_IN_TIME_AVAILABILITY_POLICY_UNRESOLVED",
        "SECOND_ACQUISITION_REVISION_COMPARISON_REQUIRED",
    )

    @computed_field  # type: ignore[prop-decorator]
    @property
    def acquisition_passed(self) -> bool:
        return not any(
            finding.severity is DukascopyPilotFindingSeverity.BLOCK for finding in self.findings
        )


class DukascopyPilotComparisonFindingV1(StrictContract):
    code: DukascopyPilotComparisonFindingCode
    severity: DukascopyPilotFindingSeverity
    message: NonEmptyString


class DukascopyPilotComparisonV1(StrictContract):
    schema_version: Literal["dukascopy_jforex_comparison.v1"] = "dukascopy_jforex_comparison.v1"
    left_acquisition_run_id: UUID
    right_acquisition_run_id: UUID
    acquisition_start_separation_ms: int = Field(ge=0)
    comparison_key: Literal["event_time_epoch_ms+same_timestamp_ordinal"] = (
        "event_time_epoch_ms+same_timestamp_ordinal"
    )
    left_ticks_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    right_ticks_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    left_row_count: int = Field(ge=0)
    right_row_count: int = Field(ge=0)
    byte_identical: bool
    unchanged_key_rows: int = Field(ge=0)
    revised_key_rows: int = Field(ge=0)
    left_only_key_rows: int = Field(ge=0)
    right_only_key_rows: int = Field(ge=0)
    callback_sequence_mismatch_rows: int = Field(ge=0)
    revision_status: DukascopyPilotRevisionStatus
    findings: tuple[DukascopyPilotComparisonFindingV1, ...]
    research_ready: Literal[False] = False
    research_blockers: tuple[NonEmptyString, ...]

    @computed_field  # type: ignore[prop-decorator]
    @property
    def comparison_passed(self) -> bool:
        return not any(
            finding.severity is DukascopyPilotFindingSeverity.BLOCK for finding in self.findings
        )

    @computed_field  # type: ignore[prop-decorator]
    @property
    def historical_revision_detected(self) -> bool:
        return self.revision_status is DukascopyPilotRevisionStatus.REVISION_DETECTED


class _Findings:
    def __init__(self) -> None:
        self.counts: Counter[tuple[DukascopyPilotFindingCode, DukascopyPilotFindingSeverity]] = (
            Counter()
        )
        self.samples: dict[
            tuple[DukascopyPilotFindingCode, DukascopyPilotFindingSeverity], list[str]
        ] = {}

    def add(
        self,
        code: DukascopyPilotFindingCode,
        severity: DukascopyPilotFindingSeverity,
        message: str,
    ) -> None:
        key = (code, severity)
        self.counts[key] += 1
        samples = self.samples.setdefault(key, [])
        if len(samples) < MAX_SAMPLES_PER_CODE:
            samples.append(message)

    def models(self) -> tuple[DukascopyPilotFindingV1, ...]:
        return tuple(
            DukascopyPilotFindingV1(
                code=code,
                severity=severity,
                count=count,
                sample_messages=tuple(self.samples[(code, severity)]),
            )
            for (code, severity), count in sorted(
                self.counts.items(), key=lambda item: (item[0][1].value, item[0][0].value)
            )
        )


def _load_manifest(path: Path) -> DukascopyPilotManifestV1:
    try:
        return DukascopyPilotManifestV1.model_validate_json(path.read_text(encoding="utf-8"))
    except (OSError, ValidationError) as exc:
        raise DukascopyPilotInputError(f"invalid acquisition manifest {path}: {exc}") from exc


def _epoch_milliseconds(value: datetime) -> int:
    delta = value - EPOCH
    return (delta.days * 86_400 + delta.seconds) * 1_000 + delta.microseconds // 1_000


def _parse_event_time(value: str) -> datetime:
    if len(value) != 24 or not value.endswith("Z") or value[19] != ".":
        raise ValueError("event_time_utc must use YYYY-MM-DDTHH:MM:SS.sssZ")
    parsed = datetime.fromisoformat(value[:-1] + "+00:00")
    return parsed.astimezone(UTC)


def _parse_decimal(value: str) -> Decimal:
    try:
        parsed = Decimal(value)
    except InvalidOperation as exc:
        raise ValueError("not a decimal") from exc
    if not parsed.is_finite():
        raise ValueError("not finite")
    return parsed


def validate_dukascopy_pilot(
    ticks_path: Path,
    manifest_path: Path,
) -> DukascopyPilotReportV1:
    """Validate an official JForex callback export without creating research events."""

    manifest = _load_manifest(manifest_path)
    try:
        ticks_sha256 = sha256_file(ticks_path)
    except OSError as exc:
        raise DukascopyPilotInputError(f"cannot read ticks file {ticks_path}: {exc}") from exc

    findings = _Findings()
    if (
        manifest.requested_from_utc != EXPECTED_FROM
        or manifest.requested_to_inclusive_utc != EXPECTED_TO_INCLUSIVE
    ):
        findings.add(
            DukascopyPilotFindingCode.REQUEST_INTERVAL_MISMATCH,
            DukascopyPilotFindingSeverity.BLOCK,
            "manifest interval does not match the approved pilot",
        )
    if manifest.acquisition_started_utc <= EXPECTED_TO_INCLUSIVE:
        findings.add(
            DukascopyPilotFindingCode.ACQUISITION_PRECEDES_DATA,
            DukascopyPilotFindingSeverity.BLOCK,
            "acquisition start must be later than the historical pilot interval",
        )
    if not manifest.all_data_loaded:
        findings.add(
            DukascopyPilotFindingCode.INCOMPLETE_DOWNLOAD,
            DukascopyPilotFindingSeverity.BLOCK,
            "JForex reported allDataLoaded=false",
        )
    for field_name, version in (
        ("jforex_version", manifest.jforex_version),
        ("jforex_api_version", manifest.jforex_api_version),
    ):
        if version.casefold() == "unknown":
            findings.add(
                DukascopyPilotFindingCode.UNKNOWN_VERSION,
                DukascopyPilotFindingSeverity.WARN,
                f"{field_name} is unknown",
            )
    if ticks_sha256 != manifest.ticks_csv_sha256:
        findings.add(
            DukascopyPilotFindingCode.HASH_MISMATCH,
            DukascopyPilotFindingSeverity.BLOCK,
            "ticks.csv SHA-256 does not match the acquisition manifest",
        )

    row_count = 0
    first_event_time: datetime | None = None
    last_event_time: datetime | None = None
    previous_event_time: datetime | None = None
    previous_tick: tuple[int, Decimal, Decimal, Decimal, Decimal] | None = None
    repeated_timestamp_rows = 0
    consecutive_exact_duplicate_rows = 0
    gaps_over_60_seconds = 0
    maximum_gap_ms = 0
    minimum_spread_bps: Decimal | None = None
    maximum_spread_bps: Decimal | None = None

    try:
        stream = ticks_path.open("r", encoding="utf-8-sig", newline="")
    except OSError as exc:
        raise DukascopyPilotInputError(f"cannot open ticks file {ticks_path}: {exc}") from exc

    with stream:
        reader = csv.DictReader(stream)
        if tuple(reader.fieldnames or ()) != EXPECTED_HEADER:
            findings.add(
                DukascopyPilotFindingCode.HEADER_MISMATCH,
                DukascopyPilotFindingSeverity.BLOCK,
                f"expected header {EXPECTED_HEADER}, got {tuple(reader.fieldnames or ())}",
            )
        else:
            for csv_row_number, row in enumerate(reader, start=2):
                row_count += 1
                if None in row or any(row.get(column) is None for column in EXPECTED_HEADER):
                    findings.add(
                        DukascopyPilotFindingCode.ROW_SHAPE_INVALID,
                        DukascopyPilotFindingSeverity.BLOCK,
                        f"CSV row {csv_row_number} has missing or extra fields",
                    )
                    continue

                try:
                    callback_sequence = int(row["callback_sequence"])
                except ValueError:
                    callback_sequence = -1
                if callback_sequence != row_count:
                    findings.add(
                        DukascopyPilotFindingCode.CALLBACK_SEQUENCE_INVALID,
                        DukascopyPilotFindingSeverity.BLOCK,
                        f"CSV row {csv_row_number} expected sequence {row_count}, got "
                        f"{row['callback_sequence']!r}",
                    )

                event_time: datetime | None = None
                epoch_ms: int | None = None
                try:
                    epoch_ms = int(row["event_time_epoch_ms"])
                    event_time = _parse_event_time(row["event_time_utc"])
                except ValueError as exc:
                    findings.add(
                        DukascopyPilotFindingCode.EVENT_TIME_INVALID,
                        DukascopyPilotFindingSeverity.BLOCK,
                        f"CSV row {csv_row_number} has invalid event time: {exc}",
                    )
                if event_time is not None and epoch_ms is not None:
                    if _epoch_milliseconds(event_time) != epoch_ms:
                        findings.add(
                            DukascopyPilotFindingCode.EVENT_TIME_MISMATCH,
                            DukascopyPilotFindingSeverity.BLOCK,
                            f"CSV row {csv_row_number} epoch and UTC timestamps disagree",
                        )
                    if not EXPECTED_FROM <= event_time <= EXPECTED_TO_INCLUSIVE:
                        findings.add(
                            DukascopyPilotFindingCode.EVENT_TIME_OUT_OF_RANGE,
                            DukascopyPilotFindingSeverity.BLOCK,
                            f"CSV row {csv_row_number} event time is outside the pilot interval",
                        )
                    if previous_event_time is not None:
                        gap_ms = _epoch_milliseconds(event_time) - _epoch_milliseconds(
                            previous_event_time
                        )
                        if gap_ms < 0:
                            findings.add(
                                DukascopyPilotFindingCode.EVENT_TIME_REGRESSION,
                                DukascopyPilotFindingSeverity.BLOCK,
                                f"CSV row {csv_row_number} event time moved backwards",
                            )
                        elif gap_ms == 0:
                            repeated_timestamp_rows += 1
                        else:
                            maximum_gap_ms = max(maximum_gap_ms, gap_ms)
                            if gap_ms > LARGE_GAP_MS:
                                gaps_over_60_seconds += 1
                    if first_event_time is None:
                        first_event_time = event_time
                    last_event_time = event_time
                    previous_event_time = event_time

                if row["instrument"] != "EUR/USD":
                    findings.add(
                        DukascopyPilotFindingCode.INSTRUMENT_MISMATCH,
                        DukascopyPilotFindingSeverity.BLOCK,
                        f"CSV row {csv_row_number} instrument is {row['instrument']!r}",
                    )

                numeric: dict[str, Decimal] = {}
                for column in ("bid", "ask", "bid_volume", "ask_volume"):
                    try:
                        numeric[column] = _parse_decimal(row[column])
                    except ValueError as exc:
                        findings.add(
                            DukascopyPilotFindingCode.NUMERIC_VALUE_INVALID,
                            DukascopyPilotFindingSeverity.BLOCK,
                            f"CSV row {csv_row_number} {column} is invalid: {exc}",
                        )
                if len(numeric) != 4:
                    continue
                if any(value <= 0 for value in numeric.values()):
                    findings.add(
                        DukascopyPilotFindingCode.NON_POSITIVE_VALUE,
                        DukascopyPilotFindingSeverity.BLOCK,
                        f"CSV row {csv_row_number} contains a non-positive price or volume",
                    )
                bid = numeric["bid"]
                ask = numeric["ask"]
                if bid > ask:
                    findings.add(
                        DukascopyPilotFindingCode.CROSSED_QUOTE,
                        DukascopyPilotFindingSeverity.BLOCK,
                        f"CSV row {csv_row_number} bid exceeds ask",
                    )
                if bid > 0 and ask > 0:
                    mid = (bid + ask) / Decimal(2)
                    spread_bps = (ask - bid) / mid * Decimal(10_000)
                    minimum_spread_bps = (
                        spread_bps
                        if minimum_spread_bps is None
                        else min(minimum_spread_bps, spread_bps)
                    )
                    maximum_spread_bps = (
                        spread_bps
                        if maximum_spread_bps is None
                        else max(maximum_spread_bps, spread_bps)
                    )
                if epoch_ms is not None:
                    tick = (
                        epoch_ms,
                        bid,
                        ask,
                        numeric["bid_volume"],
                        numeric["ask_volume"],
                    )
                    if tick == previous_tick:
                        consecutive_exact_duplicate_rows += 1
                    previous_tick = tick

    if row_count == 0:
        findings.add(
            DukascopyPilotFindingCode.EMPTY_DATA,
            DukascopyPilotFindingSeverity.BLOCK,
            "ticks.csv contains no data rows",
        )
    if row_count != manifest.callback_count:
        findings.add(
            DukascopyPilotFindingCode.CALLBACK_COUNT_MISMATCH,
            DukascopyPilotFindingSeverity.BLOCK,
            f"manifest callback_count={manifest.callback_count}, CSV rows={row_count}",
        )
    if repeated_timestamp_rows:
        findings.add(
            DukascopyPilotFindingCode.REPEATED_TIMESTAMP,
            DukascopyPilotFindingSeverity.WARN,
            f"{repeated_timestamp_rows} rows repeat the preceding event timestamp",
        )
    if consecutive_exact_duplicate_rows:
        findings.add(
            DukascopyPilotFindingCode.CONSECUTIVE_EXACT_DUPLICATE,
            DukascopyPilotFindingSeverity.WARN,
            f"{consecutive_exact_duplicate_rows} rows exactly repeat the preceding tick",
        )
    if gaps_over_60_seconds:
        findings.add(
            DukascopyPilotFindingCode.LARGE_EVENT_GAP,
            DukascopyPilotFindingSeverity.WARN,
            f"{gaps_over_60_seconds} event gaps exceed 60 seconds; maximum={maximum_gap_ms} ms",
        )

    return DukascopyPilotReportV1(
        ticks_path=str(ticks_path),
        manifest_path=str(manifest_path),
        ticks_sha256=ticks_sha256,
        row_count=row_count,
        first_event_time=first_event_time,
        last_event_time=last_event_time,
        repeated_timestamp_rows=repeated_timestamp_rows,
        consecutive_exact_duplicate_rows=consecutive_exact_duplicate_rows,
        gaps_over_60_seconds=gaps_over_60_seconds,
        maximum_gap_ms=maximum_gap_ms,
        minimum_spread_bps=minimum_spread_bps,
        maximum_spread_bps=maximum_spread_bps,
        findings=findings.models(),
    )


TickComparisonKey = tuple[int, int]
TickComparisonPayload = tuple[str, Decimal, Decimal, Decimal, Decimal]
TickComparisonRow = tuple[TickComparisonKey, int, TickComparisonPayload]


def _iter_comparison_rows(path: Path) -> Iterator[TickComparisonRow]:
    """Yield validated tick rows under a provider-neutral, stable comparison key."""

    previous_epoch_ms: int | None = None
    same_timestamp_ordinal = 0
    with path.open("r", encoding="utf-8-sig", newline="") as stream:
        for row in csv.DictReader(stream):
            epoch_ms = int(row["event_time_epoch_ms"])
            if epoch_ms == previous_epoch_ms:
                same_timestamp_ordinal += 1
            else:
                same_timestamp_ordinal = 0
            previous_epoch_ms = epoch_ms
            yield (
                (epoch_ms, same_timestamp_ordinal),
                int(row["callback_sequence"]),
                (
                    row["instrument"],
                    Decimal(row["bid"]),
                    Decimal(row["ask"]),
                    Decimal(row["bid_volume"]),
                    Decimal(row["ask_volume"]),
                ),
            )


def _files_are_identical(left: Path, right: Path, *, chunk_size: int = 1024 * 1024) -> bool:
    if left.stat().st_size != right.stat().st_size:
        return False
    with left.open("rb") as left_stream, right.open("rb") as right_stream:
        while left_chunk := left_stream.read(chunk_size):
            if left_chunk != right_stream.read(len(left_chunk)):
                return False
        return right_stream.read(1) == b""


def _compare_tick_rows(
    left_path: Path,
    right_path: Path,
) -> tuple[int, int, int, int, int]:
    left_rows = _iter_comparison_rows(left_path)
    right_rows = _iter_comparison_rows(right_path)
    left = next(left_rows, None)
    right = next(right_rows, None)
    unchanged = 0
    revised = 0
    left_only = 0
    right_only = 0
    sequence_mismatches = 0

    while left is not None or right is not None:
        if right is None or (left is not None and left[0] < right[0]):
            left_only += 1
            left = next(left_rows, None)
            continue
        if left is None or right[0] < left[0]:
            right_only += 1
            right = next(right_rows, None)
            continue

        if left[2] == right[2]:
            unchanged += 1
        else:
            revised += 1
        if left[1] != right[1]:
            sequence_mismatches += 1
        left = next(left_rows, None)
        right = next(right_rows, None)

    return unchanged, revised, left_only, right_only, sequence_mismatches


def compare_dukascopy_pilots(
    left_ticks_path: Path,
    left_manifest_path: Path,
    right_ticks_path: Path,
    right_manifest_path: Path,
) -> DukascopyPilotComparisonV1:
    """Validate two independent acquisitions and compare historical ticks by key and bytes."""

    left_manifest = _load_manifest(left_manifest_path)
    right_manifest = _load_manifest(right_manifest_path)
    left_report = validate_dukascopy_pilot(left_ticks_path, left_manifest_path)
    right_report = validate_dukascopy_pilot(right_ticks_path, right_manifest_path)

    findings: list[DukascopyPilotComparisonFindingV1] = []
    if not left_report.acquisition_passed or not right_report.acquisition_passed:
        findings.append(
            DukascopyPilotComparisonFindingV1(
                code=DukascopyPilotComparisonFindingCode.ACQUISITION_VALIDATION_FAILED,
                severity=DukascopyPilotFindingSeverity.BLOCK,
                message="both acquisitions must pass the individual validation contract",
            )
        )
    if left_manifest.acquisition_run_id == right_manifest.acquisition_run_id:
        findings.append(
            DukascopyPilotComparisonFindingV1(
                code=DukascopyPilotComparisonFindingCode.SAME_ACQUISITION_RUN,
                severity=DukascopyPilotFindingSeverity.BLOCK,
                message="comparison requires two distinct acquisition_run_id values",
            )
        )
    if (
        left_manifest.jforex_version != right_manifest.jforex_version
        or left_manifest.jforex_api_version != right_manifest.jforex_api_version
    ):
        findings.append(
            DukascopyPilotComparisonFindingV1(
                code=DukascopyPilotComparisonFindingCode.JFOREX_VERSION_MISMATCH,
                severity=DukascopyPilotFindingSeverity.WARN,
                message="JForex application or API versions differ between acquisitions",
            )
        )

    comparable = not any(
        finding.severity is DukascopyPilotFindingSeverity.BLOCK for finding in findings
    )
    byte_identical = False
    unchanged = 0
    revised = 0
    left_only = 0
    right_only = 0
    sequence_mismatches = 0
    revision_status = DukascopyPilotRevisionStatus.NOT_COMPARABLE

    if comparable:
        byte_identical = _files_are_identical(left_ticks_path, right_ticks_path)
        if byte_identical:
            unchanged = left_report.row_count
            revision_status = DukascopyPilotRevisionStatus.BYTE_IDENTICAL
        else:
            unchanged, revised, left_only, right_only, sequence_mismatches = _compare_tick_rows(
                left_ticks_path,
                right_ticks_path,
            )
            if revised or left_only or right_only:
                revision_status = DukascopyPilotRevisionStatus.REVISION_DETECTED
                findings.append(
                    DukascopyPilotComparisonFindingV1(
                        code=(DukascopyPilotComparisonFindingCode.HISTORICAL_REVISION_DETECTED),
                        severity=DukascopyPilotFindingSeverity.WARN,
                        message=(
                            "keyed historical content differs; inspect revised and one-sided rows"
                        ),
                    )
                )
            else:
                revision_status = DukascopyPilotRevisionStatus.SEMANTICALLY_IDENTICAL
                findings.append(
                    DukascopyPilotComparisonFindingV1(
                        code=DukascopyPilotComparisonFindingCode.SERIALIZATION_CHANGED,
                        severity=DukascopyPilotFindingSeverity.WARN,
                        message="file bytes differ but all keyed numeric tick values are identical",
                    )
                )

    research_blockers: tuple[str, ...]
    if revision_status in {
        DukascopyPilotRevisionStatus.BYTE_IDENTICAL,
        DukascopyPilotRevisionStatus.SEMANTICALLY_IDENTICAL,
    }:
        research_blockers = ("POINT_IN_TIME_AVAILABILITY_POLICY_UNRESOLVED",)
    elif revision_status is DukascopyPilotRevisionStatus.REVISION_DETECTED:
        research_blockers = (
            "POINT_IN_TIME_AVAILABILITY_POLICY_UNRESOLVED",
            "HISTORICAL_REVISION_REVIEW_REQUIRED",
        )
    else:
        research_blockers = (
            "POINT_IN_TIME_AVAILABILITY_POLICY_UNRESOLVED",
            "SECOND_ACQUISITION_REVISION_COMPARISON_FAILED",
        )

    separation = abs(
        _epoch_milliseconds(right_manifest.acquisition_started_utc)
        - _epoch_milliseconds(left_manifest.acquisition_started_utc)
    )
    return DukascopyPilotComparisonV1(
        left_acquisition_run_id=left_manifest.acquisition_run_id,
        right_acquisition_run_id=right_manifest.acquisition_run_id,
        acquisition_start_separation_ms=separation,
        left_ticks_sha256=left_report.ticks_sha256,
        right_ticks_sha256=right_report.ticks_sha256,
        left_row_count=left_report.row_count,
        right_row_count=right_report.row_count,
        byte_identical=byte_identical,
        unchanged_key_rows=unchanged,
        revised_key_rows=revised,
        left_only_key_rows=left_only,
        right_only_key_rows=right_only,
        callback_sequence_mismatch_rows=sequence_mismatches,
        revision_status=revision_status,
        findings=tuple(findings),
        research_blockers=research_blockers,
    )
