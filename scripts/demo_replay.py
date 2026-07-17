"""Small, money-free demonstration of deterministic KAIROS replay."""

from datetime import UTC, datetime, timedelta
from decimal import Decimal
from uuid import UUID

from kairos.contracts import MarketQuoteV1, SourceStatus
from kairos.replay import ReplayEngine


def quote(index: int, bid: str, ask: str) -> MarketQuoteV1:
    event_time = datetime(2026, 7, 15, 10, 0, index, tzinfo=UTC)
    return MarketQuoteV1(
        event_id=UUID(f"00000000-0000-0000-0000-{index:012d}"),
        source="demo-practice-feed",
        sequence_id=str(index),
        event_time=event_time,
        received_time=event_time + timedelta(milliseconds=1),
        available_time=event_time + timedelta(milliseconds=3),
        raw_record_id=f"raw-{index}",
        instrument="EUR_USD",
        bid=Decimal(bid),
        ask=Decimal(ask),
        tradeable=True,
        source_status=SourceStatus.HEALTHY,
    )


def main() -> None:
    events = [quote(2, "1.10010", "1.10020"), quote(1, "1.10000", "1.10010")]
    engine = ReplayEngine(events)
    for emission in engine.replay():
        market_quote = emission.event
        print(
            emission.index,
            emission.clock_time.isoformat(),
            market_quote.sequence_id,
            market_quote.schema_version,
            emission.chain_sha256[:12],
        )


if __name__ == "__main__":
    main()
