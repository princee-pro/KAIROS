"""Property checks for cash, cost, and deterministic simulation invariants."""

from datetime import UTC, datetime, timedelta
from decimal import Decimal
from uuid import UUID

from hypothesis import HealthCheck, given, settings
from hypothesis import strategies as st

from kairos.contracts import MarketQuoteV1, SourceStatus
from kairos.simulator import (
    OrderRequestV1,
    OrderSide,
    SimulationConfigV1,
    SimulationEngine,
)


def _quotes(mids: list[str]) -> tuple[MarketQuoteV1, ...]:
    origin = datetime(2026, 7, 15, 10, 0, tzinfo=UTC)
    result = []
    for index, mid_text in enumerate(mids, start=1):
        mid = Decimal(mid_text)
        event_time = origin + timedelta(seconds=index - 1)
        result.append(
            MarketQuoteV1(
                event_id=UUID(f"53000000-0000-0000-0000-{index:012d}"),
                source="property-synthetic",
                sequence_id=str(index),
                event_time=event_time,
                received_time=event_time + timedelta(milliseconds=1),
                available_time=event_time + timedelta(milliseconds=3),
                raw_record_id=f"property-{index}",
                instrument="EUR_USD",
                bid=mid - Decimal("0.00005"),
                ask=mid + Decimal("0.00005"),
                tradeable=True,
                source_status=SourceStatus.HEALTHY,
            )
        )
    return tuple(result)


def _order(evidence: MarketQuoteV1, side: OrderSide) -> OrderRequestV1:
    return OrderRequestV1(
        order_id=UUID("63000000-0000-0000-0000-000000000001"),
        strategy_id="PROPERTY_TEST",
        decision_time=evidence.available_time,
        evidence_event_id=evidence.event_id,
        evidence_available_time=evidence.available_time,
        side=side,
        units=100,
    )


@settings(
    max_examples=40,
    deadline=None,
    suppress_health_check=[HealthCheck.function_scoped_fixture],
)
@given(
    first_move_ticks=st.integers(min_value=-50, max_value=50),
    second_move_ticks=st.integers(min_value=-50, max_value=50),
    slippage_tenths=st.integers(min_value=0, max_value=20),
    side=st.sampled_from([OrderSide.BUY, OrderSide.SELL]),
)
def test_every_flat_run_reconciles_and_repeats(
    first_move_ticks: int,
    second_move_ticks: int,
    slippage_tenths: int,
    side: OrderSide,
) -> None:
    start = Decimal("1.1000")
    first = start + Decimal(first_move_ticks) * Decimal("0.0001")
    second = first + Decimal(second_move_ticks) * Decimal("0.0001")
    quotes = _quotes([str(start), str(first), str(second)])
    order = _order(quotes[0], side)
    config = SimulationConfigV1(
        max_abs_position_units=100,
        fixed_slippage_bps=Decimal(slippage_tenths) / Decimal(10),
        emergency_drawdown_bps=Decimal("9000"),
    )
    report = SimulationEngine(quotes, (order,), config).run()
    repeated = SimulationEngine(tuple(reversed(quotes)), (order,), config).run()
    assert report.final_position_units == 0
    assert report.gross_pnl_usd - report.costs.total_usd == report.net_pnl_usd
    assert report.audit_sha256 == repeated.audit_sha256
