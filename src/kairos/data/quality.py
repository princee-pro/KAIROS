"""Fail-closed data-quality policy for historical and online events."""

from __future__ import annotations

from datetime import datetime, timedelta
from decimal import Decimal
from enum import StrEnum
from itertools import combinations
from typing import Literal
from uuid import UUID

from pydantic import Field, computed_field

from kairos.contracts import MarketQuoteV1, ReplayEventV1, SourceStatus, StrictContract
from kairos.contracts.types import Instrument, NonNegativeDecimal, UtcDatetime, normalize_utc


class QualitySeverity(StrEnum):
    BLOCK = "BLOCK"
    WARN = "WARN"


class QualityCode(StrEnum):
    FUTURE_EVENT = "FUTURE_EVENT"
    STALE_QUOTE = "STALE_QUOTE"
    WIDE_SPREAD = "WIDE_SPREAD"
    SOURCE_NOT_ALLOWED = "SOURCE_NOT_ALLOWED"
    INSTRUMENT_MISMATCH = "INSTRUMENT_MISMATCH"
    SOURCE_UNHEALTHY = "SOURCE_UNHEALTHY"
    NOT_TRADEABLE = "NOT_TRADEABLE"
    DUPLICATE_EVENT_ID = "DUPLICATE_EVENT_ID"
    DUPLICATE_SOURCE_SEQUENCE = "DUPLICATE_SOURCE_SEQUENCE"
    OUT_OF_ORDER_AVAILABILITY = "OUT_OF_ORDER_AVAILABILITY"
    SOURCE_SEQUENCE_REGRESSION = "SOURCE_SEQUENCE_REGRESSION"
    SOURCE_SEQUENCE_GAP = "SOURCE_SEQUENCE_GAP"
    FEED_CONFLICT = "FEED_CONFLICT"


class QualityPolicyV1(StrictContract):
    schema_version: Literal["quality_policy.v1"] = "quality_policy.v1"
    expected_instrument: Instrument
    allowed_sources: tuple[str, ...] = Field(min_length=1)
    max_quote_age_ms: int = Field(gt=0)
    max_spread_bps: NonNegativeDecimal
    max_feed_mid_deviation_bps: NonNegativeDecimal
    max_feed_alignment_ms: int = Field(ge=0)
    require_tradeable: bool = True
    sequence_gaps_block: bool = True


class QualityFindingV1(StrictContract):
    code: QualityCode
    severity: QualitySeverity
    message: str = Field(min_length=1)
    event_id: UUID | None = None
    related_event_id: UUID | None = None


class QualityReportV1(StrictContract):
    schema_version: Literal["quality_report.v1"] = "quality_report.v1"
    assessed_at: UtcDatetime
    event_count: int = Field(ge=0)
    findings: tuple[QualityFindingV1, ...]

    @computed_field  # type: ignore[prop-decorator]
    @property
    def passed(self) -> bool:
        return not any(item.severity is QualitySeverity.BLOCK for item in self.findings)


class DataQualityGate:
    def __init__(self, policy: QualityPolicyV1) -> None:
        self.policy = policy

    def _assess_event(self, event: ReplayEventV1, as_of: datetime) -> list[QualityFindingV1]:
        findings: list[QualityFindingV1] = []
        if event.available_time > as_of:
            findings.append(
                QualityFindingV1(
                    code=QualityCode.FUTURE_EVENT,
                    severity=QualitySeverity.BLOCK,
                    message="event was not available at assessment time",
                    event_id=event.event_id,
                )
            )
        if event.source not in self.policy.allowed_sources:
            findings.append(
                QualityFindingV1(
                    code=QualityCode.SOURCE_NOT_ALLOWED,
                    severity=QualitySeverity.BLOCK,
                    message=f"source is not approved: {event.source}",
                    event_id=event.event_id,
                )
            )
        if isinstance(event, MarketQuoteV1):
            findings.extend(self._assess_quote(event, as_of))
        return findings

    def _assess_quote(self, quote: MarketQuoteV1, as_of: datetime) -> list[QualityFindingV1]:
        findings: list[QualityFindingV1] = []
        maximum_age = timedelta(milliseconds=self.policy.max_quote_age_ms)
        if as_of - quote.available_time > maximum_age:
            findings.append(
                QualityFindingV1(
                    code=QualityCode.STALE_QUOTE,
                    severity=QualitySeverity.BLOCK,
                    message="quote age exceeds policy",
                    event_id=quote.event_id,
                )
            )
        if quote.instrument != self.policy.expected_instrument:
            findings.append(
                QualityFindingV1(
                    code=QualityCode.INSTRUMENT_MISMATCH,
                    severity=QualitySeverity.BLOCK,
                    message=f"expected {self.policy.expected_instrument}, got {quote.instrument}",
                    event_id=quote.event_id,
                )
            )
        if quote.spread_bps > self.policy.max_spread_bps:
            findings.append(
                QualityFindingV1(
                    code=QualityCode.WIDE_SPREAD,
                    severity=QualitySeverity.BLOCK,
                    message="spread exceeds policy",
                    event_id=quote.event_id,
                )
            )
        if quote.source_status is not SourceStatus.HEALTHY:
            findings.append(
                QualityFindingV1(
                    code=QualityCode.SOURCE_UNHEALTHY,
                    severity=QualitySeverity.BLOCK,
                    message=f"source status is {quote.source_status}",
                    event_id=quote.event_id,
                )
            )
        if self.policy.require_tradeable and not quote.tradeable:
            findings.append(
                QualityFindingV1(
                    code=QualityCode.NOT_TRADEABLE,
                    severity=QualitySeverity.BLOCK,
                    message="quote is not tradeable",
                    event_id=quote.event_id,
                )
            )
        return findings

    def assess(self, events: tuple[ReplayEventV1, ...], *, as_of: datetime) -> QualityReportV1:
        as_of = normalize_utc(as_of)
        findings: list[QualityFindingV1] = []
        seen_ids: set[UUID] = set()
        seen_source_sequences: set[tuple[str, str]] = set()
        last_available: dict[str, datetime] = {}
        last_numeric_sequence: dict[str, int] = {}

        for event in events:
            findings.extend(self._assess_event(event, as_of))
            if event.event_id in seen_ids:
                findings.append(
                    QualityFindingV1(
                        code=QualityCode.DUPLICATE_EVENT_ID,
                        severity=QualitySeverity.BLOCK,
                        message="event_id occurs more than once",
                        event_id=event.event_id,
                    )
                )
            seen_ids.add(event.event_id)

            source_sequence = (event.source, event.sequence_id)
            if source_sequence in seen_source_sequences:
                findings.append(
                    QualityFindingV1(
                        code=QualityCode.DUPLICATE_SOURCE_SEQUENCE,
                        severity=QualitySeverity.BLOCK,
                        message="source sequence occurs more than once",
                        event_id=event.event_id,
                    )
                )
            seen_source_sequences.add(source_sequence)

            previous_available = last_available.get(event.source)
            if previous_available is not None and event.available_time < previous_available:
                findings.append(
                    QualityFindingV1(
                        code=QualityCode.OUT_OF_ORDER_AVAILABILITY,
                        severity=QualitySeverity.BLOCK,
                        message="source availability time moved backwards in raw order",
                        event_id=event.event_id,
                    )
                )
            last_available[event.source] = event.available_time

            try:
                numeric_sequence = int(event.sequence_id)
            except ValueError:
                continue
            previous_sequence = last_numeric_sequence.get(event.source)
            if previous_sequence is not None and numeric_sequence <= previous_sequence:
                findings.append(
                    QualityFindingV1(
                        code=QualityCode.SOURCE_SEQUENCE_REGRESSION,
                        severity=QualitySeverity.BLOCK,
                        message=(
                            f"source sequence moved backward from {previous_sequence} "
                            f"to {numeric_sequence}"
                        ),
                        event_id=event.event_id,
                    )
                )
            if previous_sequence is not None and numeric_sequence > previous_sequence + 1:
                severity = (
                    QualitySeverity.BLOCK
                    if self.policy.sequence_gaps_block
                    else QualitySeverity.WARN
                )
                findings.append(
                    QualityFindingV1(
                        code=QualityCode.SOURCE_SEQUENCE_GAP,
                        severity=severity,
                        message=(
                            f"source sequence jumped from {previous_sequence} to {numeric_sequence}"
                        ),
                        event_id=event.event_id,
                    )
                )
            last_numeric_sequence[event.source] = numeric_sequence

        findings.extend(self._feed_conflicts(events))
        return QualityReportV1(
            assessed_at=as_of,
            event_count=len(events),
            findings=tuple(findings),
        )

    def _feed_conflicts(self, events: tuple[ReplayEventV1, ...]) -> list[QualityFindingV1]:
        latest_by_source: dict[str, MarketQuoteV1] = {}
        for event in events:
            if isinstance(event, MarketQuoteV1) and (
                event.source not in latest_by_source
                or event.available_time > latest_by_source[event.source].available_time
            ):
                latest_by_source[event.source] = event

        findings: list[QualityFindingV1] = []
        alignment = timedelta(milliseconds=self.policy.max_feed_alignment_ms)
        for left, right in combinations(latest_by_source.values(), 2):
            if left.instrument != right.instrument:
                continue
            if abs(left.available_time - right.available_time) > alignment:
                continue
            reference_mid = (left.mid + right.mid) / Decimal(2)
            deviation_bps = abs(left.mid - right.mid) / reference_mid * Decimal(10_000)
            if deviation_bps > self.policy.max_feed_mid_deviation_bps:
                findings.append(
                    QualityFindingV1(
                        code=QualityCode.FEED_CONFLICT,
                        severity=QualitySeverity.BLOCK,
                        message="aligned feed mid-prices disagree beyond policy",
                        event_id=left.event_id,
                        related_event_id=right.event_id,
                    )
                )
        return findings
