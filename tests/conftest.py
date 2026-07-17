"""Shared KAIROS test fixtures."""

from datetime import UTC, datetime, timedelta
from decimal import Decimal
from uuid import UUID

import pytest

from kairos.contracts import MarketQuoteV1, SourceStatus


@pytest.fixture
def quote_factory():
    def factory(
        *,
        event_id: str = "00000000-0000-0000-0000-000000000001",
        sequence_id: str = "1",
        second: int = 0,
        available_offset_ms: int = 5,
        bid: str = "1.10000",
        ask: str = "1.10010",
        source: str = "practice-broker",
        instrument: str = "EUR_USD",
        tradeable: bool = True,
        source_status: SourceStatus = SourceStatus.HEALTHY,
        timestamp: datetime | None = None,
    ) -> MarketQuoteV1:
        event_time = timestamp or datetime(2026, 7, 15, 10, 0, second, tzinfo=UTC)
        received_time = event_time.replace(microsecond=1_000)
        available_time = event_time.replace(microsecond=available_offset_ms * 1_000)
        return MarketQuoteV1(
            event_id=UUID(event_id),
            source=source,
            sequence_id=sequence_id,
            event_time=event_time,
            received_time=received_time,
            available_time=available_time,
            raw_record_id=f"raw-{sequence_id}",
            instrument=instrument,
            bid=Decimal(bid),
            ask=Decimal(ask),
            tradeable=tradeable,
            source_status=source_status,
        )

    return factory


@pytest.fixture
def research_quotes(quote_factory):
    """Long deterministic synthetic series for framework verification only."""
    origin = datetime(2026, 7, 1, 9, 0, tzinfo=UTC)
    moves = (0, 1, 2, -1, 3, -2, 1, 4, -3, 0, 2, -2)
    mid = Decimal("1.10000")
    quotes = []
    for index in range(48):
        mid += Decimal(moves[index % len(moves)]) * Decimal("0.00005")
        spread = Decimal("0.00010") if index % 9 else Decimal("0.00030")
        quotes.append(
            quote_factory(
                event_id=f"71000000-0000-0000-0000-{index + 1:012d}",
                sequence_id=str(index + 1),
                timestamp=origin + timedelta(minutes=index),
                bid=str(mid - spread / 2),
                ask=str(mid + spread / 2),
                source="research-synthetic",
            )
        )
    return tuple(quotes)
