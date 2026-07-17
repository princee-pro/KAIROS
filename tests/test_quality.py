"""Fail-closed data-quality gate tests."""

from datetime import UTC, datetime, timedelta
from decimal import Decimal

import pytest

from kairos.contracts import SourceStatus
from kairos.data import (
    DataQualityGate,
    QualityCode,
    QualityPolicyV1,
    QualitySeverity,
)


def _policy(**changes) -> QualityPolicyV1:
    payload = {
        "expected_instrument": "EUR_USD",
        "allowed_sources": ("practice-broker", "reference-feed"),
        "max_quote_age_ms": 1_000,
        "max_spread_bps": Decimal("2.0"),
        "max_feed_mid_deviation_bps": Decimal("3.0"),
        "max_feed_alignment_ms": 50,
        "require_tradeable": True,
        "sequence_gaps_block": True,
    }
    payload.update(changes)
    return QualityPolicyV1(**payload)


def _codes(report) -> set[QualityCode]:
    return {finding.code for finding in report.findings}


def test_healthy_quote_passes(quote_factory) -> None:
    quote = quote_factory()
    report = DataQualityGate(_policy()).assess(
        (quote,), as_of=quote.available_time + timedelta(milliseconds=100)
    )
    assert report.passed
    assert report.findings == ()


def test_assessment_rejects_naive_time(quote_factory) -> None:
    with pytest.raises(ValueError, match="timezone-aware"):
        DataQualityGate(_policy()).assess((quote_factory(),), as_of=datetime(2026, 7, 15, 10, 0))


def test_event_and_quote_level_blockers(quote_factory) -> None:
    quote = quote_factory(
        source="unapproved-feed",
        instrument="GBP_USD",
        tradeable=False,
        source_status=SourceStatus.DEGRADED,
        bid="1.10000",
        ask="1.10100",
    )
    as_of = quote.available_time - timedelta(milliseconds=1)
    report = DataQualityGate(_policy()).assess((quote,), as_of=as_of)
    assert not report.passed
    assert _codes(report) == {
        QualityCode.FUTURE_EVENT,
        QualityCode.SOURCE_NOT_ALLOWED,
        QualityCode.INSTRUMENT_MISMATCH,
        QualityCode.WIDE_SPREAD,
        QualityCode.SOURCE_UNHEALTHY,
        QualityCode.NOT_TRADEABLE,
    }


def test_stale_quote_blocks(quote_factory) -> None:
    quote = quote_factory()
    report = DataQualityGate(_policy()).assess(
        (quote,), as_of=quote.available_time + timedelta(seconds=2)
    )
    assert QualityCode.STALE_QUOTE in _codes(report)


def test_stream_duplicates_order_and_gap_block(quote_factory) -> None:
    first = quote_factory(sequence_id="1", second=1)
    duplicate = quote_factory(sequence_id="1", second=0)
    gap = quote_factory(
        event_id="00000000-0000-0000-0000-000000000003",
        sequence_id="4",
        second=2,
    )
    report = DataQualityGate(_policy()).assess(
        (first, duplicate, gap),
        as_of=datetime(2026, 7, 15, 10, 0, 3, tzinfo=UTC),
    )
    assert {
        QualityCode.DUPLICATE_EVENT_ID,
        QualityCode.DUPLICATE_SOURCE_SEQUENCE,
        QualityCode.OUT_OF_ORDER_AVAILABILITY,
        QualityCode.SOURCE_SEQUENCE_REGRESSION,
        QualityCode.SOURCE_SEQUENCE_GAP,
    }.issubset(_codes(report))
    assert not report.passed


def test_sequence_gap_can_warn_and_text_sequences_skip_gap_logic(quote_factory) -> None:
    first = quote_factory(sequence_id="1")
    gap = quote_factory(
        event_id="00000000-0000-0000-0000-000000000003",
        sequence_id="3",
        second=1,
    )
    text = quote_factory(
        event_id="00000000-0000-0000-0000-000000000004",
        sequence_id="text",
        second=2,
    )
    report = DataQualityGate(_policy(sequence_gaps_block=False, max_quote_age_ms=5_000)).assess(
        (first, gap, text), as_of=text.available_time + timedelta(milliseconds=1)
    )
    gap_finding = next(
        item for item in report.findings if item.code is QualityCode.SOURCE_SEQUENCE_GAP
    )
    assert gap_finding.severity is QualitySeverity.WARN
    assert report.passed


def test_aligned_disagreeing_feeds_block(quote_factory) -> None:
    left = quote_factory(source="practice-broker", bid="1.10000", ask="1.10010")
    right = quote_factory(
        event_id="00000000-0000-0000-0000-000000000002",
        source="reference-feed",
        bid="1.10100",
        ask="1.10110",
    )
    report = DataQualityGate(_policy()).assess(
        (left, right), as_of=right.available_time + timedelta(milliseconds=1)
    )
    assert QualityCode.FEED_CONFLICT in _codes(report)


@pytest.mark.parametrize(
    "right",
    [
        {"instrument": "GBP_USD"},
        {"available_offset_ms": 500},
        {"bid": "1.10001", "ask": "1.10011"},
    ],
)
def test_feed_conflict_requires_same_instrument_alignment_and_large_deviation(
    quote_factory, right
) -> None:
    left = quote_factory(source="practice-broker")
    other = quote_factory(
        event_id="00000000-0000-0000-0000-000000000002",
        source="reference-feed",
        **right,
    )
    report = DataQualityGate(_policy()).assess(
        (left, other), as_of=other.available_time + timedelta(milliseconds=1)
    )
    assert QualityCode.FEED_CONFLICT not in _codes(report)
