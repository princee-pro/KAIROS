"""Deterministic event-driven simulator with explicit costs and hard risk states."""

from __future__ import annotations

import hashlib
import json
import random
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from decimal import Decimal
from typing import cast
from uuid import NAMESPACE_URL, UUID, uuid5

from kairos.contracts import MarketQuoteV1, SourceStatus
from kairos.replay import canonical_event_key
from kairos.simulator.contracts import (
    CostAttributionV1,
    EquityPointV1,
    FillV1,
    OrderOutcomeV1,
    OrderRequestV1,
    OrderSide,
    OrderStatus,
    OrderType,
    RiskState,
    SimulationConfigV1,
    SimulationReason,
    SimulationReportV1,
)

TEN_THOUSAND = Decimal(10_000)
ONE_MILLION = Decimal(1_000_000)


class SimulationInputError(ValueError):
    """Raised when a simulation input violates causality or identity constraints."""


@dataclass(slots=True)
class _PendingOrder:
    order: OrderRequestV1
    triggered_at: datetime | None = None


def _signed_units(side: OrderSide, units: int) -> int:
    return units if side is OrderSide.BUY else -units


def _is_risk_reducing(position: int, projected: int) -> bool:
    if position > 0:
        return 0 <= projected < position
    if position < 0:
        return position < projected <= 0
    return False


def _net_mark(cash: Decimal, position: int, quote: MarketQuoteV1) -> Decimal:
    if position > 0:
        return cash + Decimal(position) * quote.bid
    if position < 0:
        return cash + Decimal(position) * quote.ask
    return cash


def _gross_mark(cash: Decimal, position: int, quote: MarketQuoteV1) -> Decimal:
    return cash + Decimal(position) * quote.mid


def _drawdown_bps(peak: Decimal, equity: Decimal) -> Decimal:
    if equity >= peak:
        return Decimal(0)
    return (peak - equity) / peak * TEN_THOUSAND


def _audit_hash(
    config_sha256: str,
    fills: list[FillV1],
    outcomes: list[OrderOutcomeV1],
    curve: list[EquityPointV1],
) -> str:
    document = {
        "config_sha256": config_sha256,
        "fills": [item.model_dump(mode="json", exclude_computed_fields=True) for item in fills],
        "outcomes": [
            item.model_dump(mode="json", exclude_computed_fields=True) for item in outcomes
        ],
        "equity_curve": [
            item.model_dump(mode="json", exclude_computed_fields=True) for item in curve
        ],
    }
    encoded = json.dumps(document, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(encoded.encode("utf-8")).hexdigest()


class SimulationEngine:
    """Simulate orders over validated quotes without any execution capability."""

    def __init__(
        self,
        quotes: tuple[MarketQuoteV1, ...],
        orders: tuple[OrderRequestV1, ...],
        config: SimulationConfigV1,
    ) -> None:
        if not quotes:
            raise SimulationInputError("at least one market quote is required")
        self.quotes = tuple(sorted(quotes, key=canonical_event_key))
        self.orders = tuple(
            sorted(orders, key=lambda item: (item.decision_time, str(item.order_id)))
        )
        self.config = config
        self._validate_inputs()

    def _validate_inputs(self) -> None:
        quote_ids = [quote.event_id for quote in self.quotes]
        if len(quote_ids) != len(set(quote_ids)):
            raise SimulationInputError("quote event_id values must be unique")
        order_ids = [order.order_id for order in self.orders]
        if len(order_ids) != len(set(order_ids)):
            raise SimulationInputError("order_id values must be unique")
        evidence = {quote.event_id: quote for quote in self.quotes}
        for quote in self.quotes:
            if quote.instrument != self.config.instrument:
                raise SimulationInputError(
                    f"quote instrument {quote.instrument} does not match {self.config.instrument}"
                )
        for order in self.orders:
            source = evidence.get(order.evidence_event_id)
            if source is None:
                raise SimulationInputError(f"evidence quote not found for order {order.order_id}")
            if source.available_time != order.evidence_available_time:
                raise SimulationInputError(
                    f"evidence availability mismatch for order {order.order_id}"
                )
            if source.available_time > order.decision_time:
                raise SimulationInputError(f"future evidence used by order {order.order_id}")

    def run(self) -> SimulationReportV1:
        config = self.config
        gross_cash = config.initial_cash_usd
        net_cash = config.initial_cash_usd
        position = 0
        spread_cost = Decimal(0)
        slippage_cost = Decimal(0)
        commission_cost = Decimal(0)
        financing_cost = Decimal(0)
        fills: list[FillV1] = []
        outcomes: list[OrderOutcomeV1] = []
        curve: list[EquityPointV1] = []
        pending: list[_PendingOrder] = []
        next_order = 0
        risk_state = RiskState.ACTIVE
        peak_equity = config.initial_cash_usd
        max_drawdown = Decimal(0)
        current_day: date | None = None
        daily_start_equity = config.initial_cash_usd
        rejection_rng = random.Random(config.random_seed)
        slippage_rng = random.Random(config.random_seed + 1)

        def make_outcome(
            order: OrderRequestV1,
            status: OrderStatus,
            reason: SimulationReason,
            time: datetime,
            fill_id: UUID | None = None,
        ) -> None:
            outcomes.append(
                OrderOutcomeV1(
                    order_id=order.order_id,
                    status=status,
                    reason=reason,
                    decided_at=time,
                    fill_id=fill_id,
                )
            )

        def execute(
            order: OrderRequestV1,
            quote: MarketQuoteV1,
            reason: SimulationReason = SimulationReason.FILLED,
        ) -> FillV1:
            nonlocal gross_cash, net_cash, position
            nonlocal spread_cost, slippage_cost, commission_cost
            base = quote.ask if order.side is OrderSide.BUY else quote.bid
            random_bps = Decimal(str(slippage_rng.random())) * config.stochastic_slippage_bps
            total_slippage_bps = config.fixed_slippage_bps + random_bps
            multiplier = total_slippage_bps / TEN_THOUSAND
            fill_price = base * (
                Decimal(1) + multiplier if order.side is OrderSide.BUY else Decimal(1) - multiplier
            )
            if order.order_type is OrderType.LIMIT:
                limit_price = cast(Decimal, order.trigger_price)
                fill_price = (
                    min(fill_price, limit_price)
                    if order.side is OrderSide.BUY
                    else max(fill_price, limit_price)
                )
            units = Decimal(order.units)
            fill_spread = abs(base - quote.mid) * units
            fill_slippage = abs(fill_price - base) * units
            fill_commission = units / ONE_MILLION * config.commission_usd_per_million
            signed = _signed_units(order.side, order.units)
            gross_cash -= Decimal(signed) * quote.mid
            net_cash -= Decimal(signed) * fill_price + fill_commission
            position += signed
            spread_cost += fill_spread
            slippage_cost += fill_slippage
            commission_cost += fill_commission
            fill_id = uuid5(
                NAMESPACE_URL,
                f"kairos:fill:{order.order_id}:{quote.event_id}:{len(fills)}",
            )
            fill = FillV1(
                fill_id=fill_id,
                order_id=order.order_id,
                strategy_id=order.strategy_id,
                quote_event_id=quote.event_id,
                side=order.side,
                units=order.units,
                decision_time=order.decision_time,
                fill_time=quote.available_time,
                mid_price=quote.mid,
                base_price=base,
                fill_price=fill_price,
                spread_cost_usd=fill_spread,
                slippage_cost_usd=fill_slippage,
                commission_cost_usd=fill_commission,
                reason=reason,
            )
            fills.append(fill)
            return fill

        def system_flatten(quote: MarketQuoteV1, reason: SimulationReason) -> None:
            nonlocal position
            if position == 0:
                return
            side = OrderSide.SELL if position > 0 else OrderSide.BUY
            order_id = uuid5(
                NAMESPACE_URL,
                f"kairos:system:{reason}:{quote.event_id}:{position}",
            )
            order = OrderRequestV1(
                order_id=order_id,
                strategy_id="KAIROS_SYSTEM",
                decision_time=quote.available_time,
                evidence_event_id=quote.event_id,
                evidence_available_time=quote.available_time,
                side=side,
                units=abs(position),
            )
            fill = execute(order, quote, reason)
            make_outcome(order, OrderStatus.FILLED, reason, quote.available_time, fill.fill_id)

        def cancel_pending(quote: MarketQuoteV1) -> None:
            for item in pending:
                make_outcome(
                    item.order,
                    OrderStatus.CANCELLED,
                    SimulationReason.EMERGENCY_FLAT,
                    quote.available_time,
                )
            pending.clear()

        def measure_risk(quote: MarketQuoteV1) -> None:
            nonlocal risk_state, peak_equity, max_drawdown
            equity = _net_mark(net_cash, position, quote)
            peak_equity = max(peak_equity, equity)
            drawdown = _drawdown_bps(peak_equity, equity)
            max_drawdown = max(max_drawdown, drawdown)
            if drawdown >= config.emergency_drawdown_bps:
                risk_state = RiskState.EMERGENCY_FLAT
                return
            daily_loss = _drawdown_bps(daily_start_equity, equity)
            if daily_loss >= config.daily_loss_limit_bps:
                risk_state = RiskState.DAILY_LOSS_BLOCK

        def update_risk(quote: MarketQuoteV1) -> None:
            measure_risk(quote)
            if risk_state is RiskState.EMERGENCY_FLAT:
                cancel_pending(quote)
                if quote.tradeable and quote.source_status is SourceStatus.HEALTHY:
                    system_flatten(quote, SimulationReason.EMERGENCY_LIQUIDATION)

        for quote in self.quotes:
            quote_day = quote.available_time.date()
            if current_day is None:
                current_day = quote_day
            elif quote_day > current_day:
                days = (quote_day - current_day).days
                if position != 0:
                    rate = (
                        config.financing_long_bps_per_day
                        if position > 0
                        else config.financing_short_bps_per_day
                    )
                    charge = (
                        Decimal(abs(position)) * quote.mid * rate / TEN_THOUSAND * Decimal(days)
                    )
                    net_cash -= charge
                    financing_cost += charge
                current_day = quote_day
                daily_start_equity = _net_mark(net_cash, position, quote)
                if risk_state is RiskState.DAILY_LOSS_BLOCK:
                    risk_state = RiskState.ACTIVE

            update_risk(quote)
            if (
                risk_state is RiskState.EMERGENCY_FLAT
                and position != 0
                and quote.tradeable
                and quote.source_status is SourceStatus.HEALTHY
            ):
                system_flatten(quote, SimulationReason.EMERGENCY_LIQUIDATION)

            while next_order < len(self.orders) and (
                self.orders[next_order].decision_time <= quote.available_time
            ):
                order = self.orders[next_order]
                next_order += 1
                if risk_state is RiskState.EMERGENCY_FLAT:
                    make_outcome(
                        order,
                        OrderStatus.REJECTED,
                        SimulationReason.EMERGENCY_FLAT,
                        quote.available_time,
                    )
                elif rejection_rng.random() < float(config.rejection_probability):
                    make_outcome(
                        order,
                        OrderStatus.REJECTED,
                        SimulationReason.RANDOM_REJECTION,
                        quote.available_time,
                    )
                else:
                    pending.append(_PendingOrder(order))

            remaining: list[_PendingOrder] = []
            for item in pending:
                order = item.order
                if order.expires_at is not None and quote.available_time > order.expires_at:
                    make_outcome(
                        order,
                        OrderStatus.EXPIRED,
                        SimulationReason.EXPIRED,
                        quote.available_time,
                    )
                    continue
                if order.evidence_event_id == quote.event_id:
                    remaining.append(item)
                    continue
                if not quote.tradeable or quote.source_status is not SourceStatus.HEALTHY:
                    remaining.append(item)
                    continue

                latency = timedelta(milliseconds=config.latency_ms)
                ready = False
                if order.order_type is OrderType.MARKET:
                    ready = quote.available_time >= order.decision_time + latency
                elif order.order_type is OrderType.LIMIT:
                    trigger = cast(Decimal, order.trigger_price)
                    active = quote.available_time >= order.decision_time + latency
                    ready = active and (
                        (order.side is OrderSide.BUY and quote.ask <= trigger)
                        or (order.side is OrderSide.SELL and quote.bid >= trigger)
                    )
                else:
                    trigger = cast(Decimal, order.trigger_price)
                    if item.triggered_at is None and (
                        (order.side is OrderSide.BUY and quote.ask >= trigger)
                        or (order.side is OrderSide.SELL and quote.bid <= trigger)
                    ):
                        item.triggered_at = quote.available_time
                    ready = item.triggered_at is not None and (
                        quote.available_time >= item.triggered_at + latency
                    )

                if not ready:
                    remaining.append(item)
                    continue

                projected = position + _signed_units(order.side, order.units)
                if abs(projected) > config.max_abs_position_units:
                    make_outcome(
                        order,
                        OrderStatus.REJECTED,
                        SimulationReason.MAX_POSITION,
                        quote.available_time,
                    )
                    continue
                if risk_state is not RiskState.ACTIVE and not _is_risk_reducing(
                    position, projected
                ):
                    reason = (
                        SimulationReason.DAILY_LOSS_BLOCK
                        if risk_state is RiskState.DAILY_LOSS_BLOCK
                        else SimulationReason.EMERGENCY_FLAT
                    )
                    make_outcome(order, OrderStatus.REJECTED, reason, quote.available_time)
                    continue
                fill = execute(order, quote)
                make_outcome(
                    order,
                    OrderStatus.FILLED,
                    SimulationReason.FILLED,
                    quote.available_time,
                    fill.fill_id,
                )
                measure_risk(quote)
            pending = remaining
            update_risk(quote)
            if (
                risk_state is RiskState.EMERGENCY_FLAT
                and position != 0
                and quote.tradeable
                and quote.source_status is SourceStatus.HEALTHY
            ):
                system_flatten(quote, SimulationReason.EMERGENCY_LIQUIDATION)

            net_equity = _net_mark(net_cash, position, quote)
            gross_equity = _gross_mark(gross_cash, position, quote)
            point_drawdown = _drawdown_bps(peak_equity, net_equity)
            max_drawdown = max(max_drawdown, point_drawdown)
            curve.append(
                EquityPointV1(
                    time=quote.available_time,
                    gross_equity_usd=gross_equity,
                    net_equity_usd=net_equity,
                    position_units=position,
                    drawdown_bps=point_drawdown,
                    risk_state=risk_state,
                )
            )

        last_quote = self.quotes[-1]
        for item in pending:
            make_outcome(
                item.order,
                OrderStatus.EXPIRED,
                SimulationReason.NO_FUTURE_QUOTE,
                last_quote.available_time,
            )
        for order in self.orders[next_order:]:
            make_outcome(
                order,
                OrderStatus.EXPIRED,
                SimulationReason.NO_FUTURE_QUOTE,
                last_quote.available_time,
            )

        if position != 0:
            if not last_quote.tradeable or last_quote.source_status is not SourceStatus.HEALTHY:
                raise SimulationInputError(
                    "final position cannot be liquidated without a healthy tradeable final quote"
                )
            system_flatten(last_quote, SimulationReason.END_LIQUIDATION)
            final_drawdown = _drawdown_bps(peak_equity, net_cash)
            max_drawdown = max(max_drawdown, final_drawdown)
            curve.append(
                EquityPointV1(
                    time=last_quote.available_time,
                    gross_equity_usd=gross_cash,
                    net_equity_usd=net_cash,
                    position_units=0,
                    drawdown_bps=final_drawdown,
                    risk_state=risk_state,
                )
            )

        costs = CostAttributionV1(
            spread_usd=spread_cost,
            slippage_usd=slippage_cost,
            commission_usd=commission_cost,
            financing_usd=financing_cost,
        )
        gross_pnl = gross_cash - config.initial_cash_usd
        net_pnl = net_cash - config.initial_cash_usd
        audit = _audit_hash(config.config_sha256, fills, outcomes, curve)
        return SimulationReportV1(
            instrument=config.instrument,
            config_sha256=config.config_sha256,
            started_at=self.quotes[0].available_time,
            ended_at=last_quote.available_time,
            initial_cash_usd=config.initial_cash_usd,
            gross_ending_cash_usd=gross_cash,
            net_ending_cash_usd=net_cash,
            gross_pnl_usd=gross_pnl,
            net_pnl_usd=net_pnl,
            costs=costs,
            max_drawdown_bps=max_drawdown,
            final_position_units=0,
            final_risk_state=risk_state,
            fills=tuple(fills),
            outcomes=tuple(outcomes),
            equity_curve=tuple(curve),
            audit_sha256=audit,
        )
