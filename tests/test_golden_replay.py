"""Pinned end-to-end replay proof over a checked-in golden dataset."""

from datetime import timedelta
from decimal import Decimal
from pathlib import Path

from kairos.data import DataQualityGate, QualityCode, QualityPolicyV1, iter_jsonl
from kairos.replay import ReplayEngine

FIXTURE = Path(__file__).parent / "fixtures" / "golden" / "eurusd_quotes.jsonl"
FINAL_CHAIN_SHA256 = "0e234cd5b41d0e8d7fb853c8a95a1e0829245af9ffca45da0a89070e740e0541"


def _policy() -> QualityPolicyV1:
    return QualityPolicyV1(
        expected_instrument="EUR_USD",
        allowed_sources=("golden-synthetic",),
        max_quote_age_ms=5_000,
        max_spread_bps=Decimal("2.0"),
        max_feed_mid_deviation_bps=Decimal("3.0"),
        max_feed_alignment_ms=50,
    )


def test_golden_fixture_proves_order_quality_and_final_hash() -> None:
    raw_events = tuple(iter_jsonl(FIXTURE))
    assert [event.sequence_id for event in raw_events] == ["1", "2", "3"]

    raw_report = DataQualityGate(_policy()).assess(
        raw_events,
        as_of=max(event.available_time for event in raw_events) + timedelta(milliseconds=1),
    )
    assert raw_report.passed
    assert raw_report.findings == ()

    shuffled_events = (raw_events[2], raw_events[0], raw_events[1])
    shuffled_report = DataQualityGate(_policy()).assess(
        shuffled_events,
        as_of=max(event.available_time for event in raw_events) + timedelta(milliseconds=1),
    )
    assert not shuffled_report.passed
    assert {finding.code for finding in shuffled_report.findings} == {
        QualityCode.OUT_OF_ORDER_AVAILABILITY,
        QualityCode.SOURCE_SEQUENCE_REGRESSION,
    }

    emissions = tuple(ReplayEngine(shuffled_events).replay())
    replayed_events = tuple(emission.event for emission in emissions)
    assert [event.sequence_id for event in replayed_events] == ["1", "2", "3"]
    assert [emission.clock_time for emission in emissions] == sorted(
        emission.clock_time for emission in emissions
    )
    assert emissions[-1].chain_sha256 == FINAL_CHAIN_SHA256

    replay_report = DataQualityGate(_policy()).assess(
        replayed_events,
        as_of=emissions[-1].clock_time + timedelta(milliseconds=1),
    )
    assert replay_report.passed
    assert replay_report.findings == ()
