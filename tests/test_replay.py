"""Deterministic replay and audit-chain tests."""

from datetime import UTC, datetime, timedelta, timezone

import pytest

from kairos.replay import ClockRegressionError, DuplicateEventError, ReplayClock, ReplayEngine


def test_clock_normalizes_utc_and_cannot_regress() -> None:
    clock = ReplayClock()
    local = datetime(2026, 7, 15, 12, 0, tzinfo=timezone(timedelta(hours=2)))
    assert clock.advance_to(local) == datetime(2026, 7, 15, 10, 0, tzinfo=UTC)
    with pytest.raises(ClockRegressionError):
        clock.advance_to(datetime(2026, 7, 15, 9, 59, tzinfo=UTC))
    clock.reset()
    assert clock.now is None


def test_replay_orders_by_availability_not_input_order(quote_factory) -> None:
    late = quote_factory(
        event_id="00000000-0000-0000-0000-000000000003",
        sequence_id="3",
        second=2,
    )
    early = quote_factory(
        event_id="00000000-0000-0000-0000-000000000001",
        sequence_id="1",
        second=0,
    )
    middle = quote_factory(
        event_id="00000000-0000-0000-0000-000000000002",
        sequence_id="2",
        second=1,
    )
    emissions = list(ReplayEngine([late, early, middle]).replay())
    assert [item.event.sequence_id for item in emissions] == ["1", "2", "3"]
    assert [item.index for item in emissions] == [0, 1, 2]


def test_replay_is_identical_for_shuffled_input(quote_factory) -> None:
    events = [
        quote_factory(
            event_id=f"00000000-0000-0000-0000-{index:012d}",
            sequence_id=str(index),
            second=index,
        )
        for index in range(1, 5)
    ]
    first = list(ReplayEngine(events).replay())
    second = list(ReplayEngine(reversed(events)).replay())
    assert [item.event_sha256 for item in first] == [item.event_sha256 for item in second]
    assert first[-1].chain_sha256 == second[-1].chain_sha256


def test_numeric_sequence_tie_breaker_is_numeric(quote_factory) -> None:
    event_10 = quote_factory(event_id="00000000-0000-0000-0000-000000000010", sequence_id="10")
    event_2 = quote_factory(event_id="00000000-0000-0000-0000-000000000002", sequence_id="2")
    emitted = list(ReplayEngine([event_10, event_2]).replay())
    assert [item.event.sequence_id for item in emitted] == ["2", "10"]


def test_text_sequence_tie_breaker_is_stable(quote_factory) -> None:
    event_b = quote_factory(event_id="00000000-0000-0000-0000-000000000011", sequence_id="b")
    event_a = quote_factory(event_id="00000000-0000-0000-0000-000000000012", sequence_id="a")
    engine = ReplayEngine([event_b, event_a])
    assert engine.event_count == 2
    assert [item.event.sequence_id for item in engine.replay()] == ["a", "b"]


def test_duplicate_event_ids_are_rejected(quote_factory) -> None:
    first = quote_factory(sequence_id="1")
    duplicate = quote_factory(sequence_id="2")
    with pytest.raises(DuplicateEventError, match="duplicate event_id"):
        ReplayEngine([first, duplicate])


def test_run_returns_final_chain_and_calls_handler(quote_factory) -> None:
    engine = ReplayEngine([quote_factory()])
    seen: list[int] = []
    final_hash = engine.run(lambda emission: seen.append(emission.index))
    assert seen == [0]
    assert len(final_hash) == 64


def test_empty_replay_has_stable_zero_chain() -> None:
    assert ReplayEngine([]).run(lambda _: None) == bytes(32).hex()
