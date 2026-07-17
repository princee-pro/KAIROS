"""Execution, cost, causality, and risk tests for deterministic simulation."""

from datetime import UTC, datetime, timedelta
from decimal import Decimal
from uuid import UUID

import pytest

from kairos.contracts import SourceStatus
from kairos.simulator import (
    OrderRequestV1,
    OrderSide,
    OrderStatus,
    OrderType,
    RiskState,
    SimulationConfigV1,
    SimulationEngine,
    SimulationInputError,
    SimulationReason,
)


def _quotes(quote_factory, mids: list[str], *, start: datetime | None = None):
    origin = start or datetime(2026, 7, 15, 10, 0, tzinfo=UTC)
    result = []
    for index, mid_text in enumerate(mids, start=1):
        mid = Decimal(mid_text)
        timestamp = origin + timedelta(seconds=index - 1)
        result.append(
            quote_factory(
                event_id=f"50000000-0000-0000-0000-{index:012d}",
                sequence_id=str(index),
                timestamp=timestamp,
                bid=str(mid - Decimal("0.00005")),
                ask=str(mid + Decimal("0.00005")),
                source="golden-synthetic",
            )
        )
    return tuple(result)


def _order(
    evidence,
    *,
    number: int = 1,
    side: OrderSide = OrderSide.BUY,
    units: int = 1_000,
    order_type: OrderType = OrderType.MARKET,
    trigger: str | None = None,
    expires_at=None,
):
    return OrderRequestV1(
        order_id=UUID(f"60000000-0000-0000-0000-{number:012d}"),
        strategy_id="TEST_STRATEGY",
        decision_time=evidence.available_time,
        evidence_event_id=evidence.event_id,
        evidence_available_time=evidence.available_time,
        side=side,
        units=units,
        order_type=order_type,
        trigger_price=Decimal(trigger) if trigger else None,
        expires_at=expires_at,
    )


def test_side_correct_round_trip_and_cost_reconciliation(quote_factory) -> None:
    quotes = _quotes(quote_factory, ["1.1000", "1.1010", "1.1020"])
    report = SimulationEngine(quotes, (_order(quotes[0]),), SimulationConfigV1()).run()
    assert [fill.side for fill in report.fills] == [OrderSide.BUY, OrderSide.SELL]
    assert report.fills[0].base_price == quotes[1].ask
    assert report.fills[1].base_price == quotes[2].bid
    assert report.gross_pnl_usd == Decimal("1.0000")
    assert report.costs.spread_usd == Decimal("0.10000")
    assert report.net_pnl_usd == Decimal("0.90000")
    assert report.final_position_units == 0


def test_slippage_commission_and_seeded_audit_are_deterministic(quote_factory) -> None:
    quotes = _quotes(quote_factory, ["1.1000", "1.1010", "1.1020"])
    config = SimulationConfigV1(
        fixed_slippage_bps=Decimal("1"),
        stochastic_slippage_bps=Decimal("2"),
        commission_usd_per_million=Decimal("25"),
        random_seed=99,
    )
    first = SimulationEngine(quotes, (_order(quotes[0]),), config).run()
    repeated = SimulationEngine(quotes, (_order(quotes[0]),), config).run()
    changed = SimulationEngine(
        quotes, (_order(quotes[0]),), config.model_copy(update={"random_seed": 100})
    ).run()
    assert first.audit_sha256 == repeated.audit_sha256
    assert first.fills[0].fill_price == repeated.fills[0].fill_price
    assert first.fills[0].fill_price != changed.fills[0].fill_price
    assert first.costs.commission_usd == Decimal("0.050")
    assert first.gross_pnl_usd - first.costs.total_usd == first.net_pnl_usd


def test_latency_uses_first_quote_after_eligibility(quote_factory) -> None:
    quotes = _quotes(quote_factory, ["1.1000", "1.1010", "1.1020", "1.1030"])
    config = SimulationConfigV1(latency_ms=1_500)
    report = SimulationEngine(quotes, (_order(quotes[0]),), config).run()
    assert report.fills[0].quote_event_id == quotes[2].event_id


def test_buy_limit_gets_price_improvement(quote_factory) -> None:
    quotes = _quotes(quote_factory, ["1.1000", "1.1005", "1.0990", "1.1000"])
    order = _order(quotes[0], order_type=OrderType.LIMIT, trigger="1.1000")
    report = SimulationEngine(quotes, (order,), SimulationConfigV1()).run()
    assert report.fills[0].quote_event_id == quotes[2].event_id
    assert report.fills[0].base_price == quotes[2].ask
    assert report.fills[0].base_price < Decimal("1.1000")


def test_limit_order_never_fills_worse_than_its_limit(quote_factory) -> None:
    quotes = _quotes(quote_factory, ["1.1000", "1.0999", "1.1000"])
    buy = _order(quotes[0], order_type=OrderType.LIMIT, trigger="1.1000")
    report = SimulationEngine(
        quotes,
        (buy,),
        SimulationConfigV1(fixed_slippage_bps=Decimal("10")),
    ).run()
    assert report.fills[0].fill_price == Decimal("1.1000")


def test_sell_limit_and_sell_stop_trigger_on_correct_side(quote_factory) -> None:
    quotes = _quotes(quote_factory, ["1.1000", "1.1010", "1.0990", "1.0980"])
    sell_limit = _order(
        quotes[0], number=1, side=OrderSide.SELL, order_type=OrderType.LIMIT, trigger="1.1005"
    )
    sell_stop = _order(
        quotes[1], number=2, side=OrderSide.SELL, order_type=OrderType.STOP, trigger="1.0995"
    )
    report = SimulationEngine(
        quotes,
        (sell_limit, sell_stop),
        SimulationConfigV1(max_abs_position_units=2_000),
    ).run()
    assert report.fills[0].quote_event_id == quotes[1].event_id
    assert report.fills[1].quote_event_id == quotes[2].event_id


def test_stop_latency_models_adverse_gap(quote_factory) -> None:
    quotes = _quotes(quote_factory, ["1.1000", "1.1005", "1.1025", "1.1050", "1.1040"])
    order = _order(quotes[0], order_type=OrderType.STOP, trigger="1.1020")
    report = SimulationEngine(quotes, (order,), SimulationConfigV1(latency_ms=1_000)).run()
    assert report.fills[0].quote_event_id == quotes[3].event_id
    assert report.fills[0].base_price > Decimal("1.1020")


def test_random_rejection_is_seeded_and_fail_closed(quote_factory) -> None:
    quotes = _quotes(quote_factory, ["1.1000", "1.1010"])
    report = SimulationEngine(
        quotes,
        (_order(quotes[0]),),
        SimulationConfigV1(rejection_probability=Decimal("1")),
    ).run()
    assert report.fills == ()
    assert report.outcomes[0].status is OrderStatus.REJECTED
    assert report.outcomes[0].reason is SimulationReason.RANDOM_REJECTION


def test_long_financing_is_charged_at_utc_day_change(quote_factory) -> None:
    start = datetime(2026, 7, 15, 23, 59, 58, tzinfo=UTC)
    quotes = _quotes(quote_factory, ["1.1000", "1.1000"], start=start)
    third = quote_factory(
        event_id="50000000-0000-0000-0000-000000000003",
        sequence_id="3",
        timestamp=datetime(2026, 7, 16, 0, 0, 1, tzinfo=UTC),
        bid="1.09995",
        ask="1.10005",
        source="golden-synthetic",
    )
    report = SimulationEngine(
        (*quotes, third),
        (_order(quotes[0]),),
        SimulationConfigV1(financing_long_bps_per_day=Decimal("2")),
    ).run()
    assert report.costs.financing_usd == Decimal("0.22000")


def test_short_financing_uses_short_rate(quote_factory) -> None:
    start = datetime(2026, 7, 15, 23, 59, 58, tzinfo=UTC)
    quotes = _quotes(quote_factory, ["1.1000", "1.1000"], start=start)
    third = quote_factory(
        event_id="50000000-0000-0000-0000-000000000003",
        sequence_id="3",
        timestamp=datetime(2026, 7, 17, 0, 0, 1, tzinfo=UTC),
        bid="1.09995",
        ask="1.10005",
        source="golden-synthetic",
    )
    report = SimulationEngine(
        (*quotes, third),
        (_order(quotes[0], side=OrderSide.SELL),),
        SimulationConfigV1(financing_short_bps_per_day=Decimal("1")),
    ).run()
    assert report.costs.financing_usd == Decimal("0.22000")


def test_maximum_position_rejects_excess_exposure(quote_factory) -> None:
    quotes = _quotes(quote_factory, ["1.1000", "1.1010"])
    report = SimulationEngine(
        quotes,
        (_order(quotes[0], units=2_000),),
        SimulationConfigV1(max_abs_position_units=1_000),
    ).run()
    assert report.outcomes[0].reason is SimulationReason.MAX_POSITION
    assert report.fills == ()


def test_daily_loss_blocks_new_risk_but_allows_flattening(quote_factory) -> None:
    quotes = _quotes(quote_factory, ["1.1000", "1.1000", "1.0900", "1.0890"])
    add_risk = _order(quotes[2], number=2, side=OrderSide.BUY)
    blocked = SimulationEngine(
        quotes,
        (_order(quotes[0]), add_risk),
        SimulationConfigV1(daily_loss_limit_bps=Decimal("1"), emergency_drawdown_bps=9_000),
    ).run()
    assert any(item.reason is SimulationReason.DAILY_LOSS_BLOCK for item in blocked.outcomes)

    flatten = _order(quotes[2], number=2, side=OrderSide.SELL)
    allowed = SimulationEngine(
        quotes,
        (_order(quotes[0]), flatten),
        SimulationConfigV1(daily_loss_limit_bps=Decimal("1"), emergency_drawdown_bps=9_000),
    ).run()
    assert any(
        item.order_id == flatten.order_id and item.status is OrderStatus.FILLED
        for item in allowed.outcomes
    )


def test_cost_breach_blocks_second_order_on_same_quote(quote_factory) -> None:
    quotes = _quotes(quote_factory, ["1.1000", "1.1000", "1.1000"])
    first = _order(quotes[0], number=1)
    second = _order(quotes[0], number=2)
    report = SimulationEngine(
        quotes,
        (first, second),
        SimulationConfigV1(
            max_abs_position_units=2_000,
            daily_loss_limit_bps=Decimal("0.01"),
            emergency_drawdown_bps=9_000,
        ),
    ).run()
    first_outcome = next(item for item in report.outcomes if item.order_id == first.order_id)
    second_outcome = next(item for item in report.outcomes if item.order_id == second.order_id)
    assert first_outcome.status is OrderStatus.FILLED
    assert second_outcome.reason is SimulationReason.DAILY_LOSS_BLOCK


def test_emergency_drawdown_cancels_pending_and_flattens(quote_factory) -> None:
    quotes = _quotes(quote_factory, ["1.1000", "1.1000", "1.0800", "1.0790"])
    pending = _order(quotes[1], number=2, order_type=OrderType.LIMIT, trigger="1.0500")
    report = SimulationEngine(
        quotes,
        (_order(quotes[0]), pending),
        SimulationConfigV1(emergency_drawdown_bps=Decimal("1"), daily_loss_limit_bps=9_000),
    ).run()
    assert report.final_risk_state is RiskState.EMERGENCY_FLAT
    assert any(fill.reason is SimulationReason.EMERGENCY_LIQUIDATION for fill in report.fills)
    assert any(item.status is OrderStatus.CANCELLED for item in report.outcomes)


def test_expiration_and_no_future_quote_are_reported(quote_factory) -> None:
    quotes = _quotes(quote_factory, ["1.1000", "1.1010", "1.1020"])
    expiring = _order(
        quotes[0],
        number=1,
        order_type=OrderType.LIMIT,
        trigger="1.0000",
        expires_at=quotes[1].available_time,
    )
    late = OrderRequestV1(
        **{
            **_order(quotes[2], number=2).model_dump(),
            "decision_time": quotes[2].available_time + timedelta(seconds=1),
        }
    )
    report = SimulationEngine(quotes, (expiring, late), SimulationConfigV1()).run()
    assert {item.reason for item in report.outcomes} == {
        SimulationReason.EXPIRED,
        SimulationReason.NO_FUTURE_QUOTE,
    }


def test_unhealthy_quote_is_skipped(quote_factory) -> None:
    quotes = list(_quotes(quote_factory, ["1.1000", "1.1010", "1.1020"]))
    quotes[1] = quotes[1].model_copy(update={"source_status": SourceStatus.DEGRADED})
    report = SimulationEngine(tuple(quotes), (_order(quotes[0]),), SimulationConfigV1()).run()
    assert report.fills[0].quote_event_id == quotes[2].event_id


@pytest.mark.parametrize(
    ("quotes_builder", "orders_builder", "message"),
    [
        (lambda q: (), lambda q: (), "at least one"),
        (lambda q: (q[0], q[0]), lambda q: (), "quote event_id"),
        (lambda q: q, lambda q: (_order(q[0]), _order(q[0])), "order_id"),
    ],
)
def test_input_identity_errors(quote_factory, quotes_builder, orders_builder, message: str) -> None:
    base = _quotes(quote_factory, ["1.1000", "1.1010"])
    quotes = quotes_builder(base)
    orders = orders_builder(base)
    with pytest.raises(SimulationInputError, match=message):
        SimulationEngine(quotes, orders, SimulationConfigV1())


def test_evidence_and_instrument_mismatches_fail_closed(quote_factory) -> None:
    quotes = _quotes(quote_factory, ["1.1000", "1.1010"])
    missing = _order(quotes[0]).model_copy(
        update={"evidence_event_id": UUID("50000000-0000-0000-0000-999999999999")}
    )
    with pytest.raises(SimulationInputError, match="evidence quote not found"):
        SimulationEngine(quotes, (missing,), SimulationConfigV1())
    mismatch = _order(quotes[0]).model_copy(
        update={"evidence_available_time": quotes[0].available_time + timedelta(milliseconds=1)}
    )
    with pytest.raises(SimulationInputError, match="availability mismatch"):
        SimulationEngine(quotes, (mismatch,), SimulationConfigV1())
    with pytest.raises(SimulationInputError, match="instrument"):
        SimulationEngine(quotes, (), SimulationConfigV1(instrument="GBP_USD"))


def test_nontradeable_final_quote_cannot_hide_open_position(quote_factory) -> None:
    quotes = list(_quotes(quote_factory, ["1.1000", "1.1010", "1.1020"]))
    quotes[-1] = quotes[-1].model_copy(update={"tradeable": False})
    with pytest.raises(SimulationInputError, match="cannot be liquidated"):
        SimulationEngine(tuple(quotes), (_order(quotes[0]),), SimulationConfigV1()).run()
