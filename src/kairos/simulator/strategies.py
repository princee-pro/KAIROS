"""Transparent non-AI baselines for simulator comparison."""

from __future__ import annotations

from collections.abc import Callable
from decimal import Decimal
from uuid import NAMESPACE_URL, uuid5

from kairos.contracts import MarketQuoteV1
from kairos.replay import canonical_event_key
from kairos.simulator.contracts import (
    BaselineComparisonV1,
    BaselineConfigV1,
    BaselineKind,
    BaselineResultV1,
    OrderRequestV1,
    OrderSide,
    SimulationConfigV1,
)
from kairos.simulator.engine import SimulationEngine

TEN_THOUSAND = Decimal(10_000)


def no_trade_orders(
    quotes: tuple[MarketQuoteV1, ...], config: BaselineConfigV1
) -> tuple[OrderRequestV1, ...]:
    """Return the essential zero-action control."""
    del quotes, config
    return ()


def _market_order(
    strategy: BaselineKind,
    quote: MarketQuoteV1,
    delta_units: int,
    index: int,
) -> OrderRequestV1:
    side = OrderSide.BUY if delta_units > 0 else OrderSide.SELL
    order_id = uuid5(
        NAMESPACE_URL,
        f"kairos:baseline:{strategy}:{quote.event_id}:{delta_units}:{index}",
    )
    return OrderRequestV1(
        order_id=order_id,
        strategy_id=f"BASELINE_{strategy}",
        decision_time=quote.available_time,
        evidence_event_id=quote.event_id,
        evidence_available_time=quote.available_time,
        side=side,
        units=abs(delta_units),
    )


def _directional_orders(
    quotes: tuple[MarketQuoteV1, ...],
    config: BaselineConfigV1,
    strategy: BaselineKind,
    desired_position: Callable[[tuple[MarketQuoteV1, ...], int, BaselineConfigV1], int],
) -> tuple[OrderRequestV1, ...]:
    ordered = tuple(sorted(quotes, key=canonical_event_key))
    ideal_position = 0
    orders: list[OrderRequestV1] = []
    for index in range(config.lookback_quotes, len(ordered)):
        desired = desired_position(ordered, index, config)
        delta = desired - ideal_position
        if delta != 0:
            orders.append(_market_order(strategy, ordered[index], delta, len(orders)))
            ideal_position = desired
    return tuple(orders)


def _momentum_target(
    quotes: tuple[MarketQuoteV1, ...], index: int, config: BaselineConfigV1
) -> int:
    past = quotes[index - config.lookback_quotes].mid
    change_bps = (quotes[index].mid - past) / past * TEN_THOUSAND
    if change_bps > config.threshold_bps:
        return config.units
    if change_bps < -config.threshold_bps:
        return -config.units
    return 0


def momentum_orders(
    quotes: tuple[MarketQuoteV1, ...], config: BaselineConfigV1
) -> tuple[OrderRequestV1, ...]:
    return _directional_orders(quotes, config, BaselineKind.MOMENTUM, _momentum_target)


def _mean_reversion_target(
    quotes: tuple[MarketQuoteV1, ...], index: int, config: BaselineConfigV1
) -> int:
    return -_momentum_target(quotes, index, config)


def mean_reversion_orders(
    quotes: tuple[MarketQuoteV1, ...], config: BaselineConfigV1
) -> tuple[OrderRequestV1, ...]:
    return _directional_orders(
        quotes,
        config,
        BaselineKind.MEAN_REVERSION,
        _mean_reversion_target,
    )


def _breakout_target(
    quotes: tuple[MarketQuoteV1, ...], index: int, config: BaselineConfigV1
) -> int:
    history = quotes[index - config.lookback_quotes : index]
    current = quotes[index].mid
    upper = max(item.mid for item in history) * (Decimal(1) + config.threshold_bps / TEN_THOUSAND)
    lower = min(item.mid for item in history) * (Decimal(1) - config.threshold_bps / TEN_THOUSAND)
    if current > upper:
        return config.units
    if current < lower:
        return -config.units
    return 0


def breakout_orders(
    quotes: tuple[MarketQuoteV1, ...], config: BaselineConfigV1
) -> tuple[OrderRequestV1, ...]:
    return _directional_orders(quotes, config, BaselineKind.BREAKOUT, _breakout_target)


def run_baseline_suite(
    quotes: tuple[MarketQuoteV1, ...],
    simulation_config: SimulationConfigV1,
    baseline_config: BaselineConfigV1,
) -> BaselineComparisonV1:
    builders = (
        (BaselineKind.NO_TRADE, no_trade_orders),
        (BaselineKind.MOMENTUM, momentum_orders),
        (BaselineKind.MEAN_REVERSION, mean_reversion_orders),
        (BaselineKind.BREAKOUT, breakout_orders),
    )
    results: list[BaselineResultV1] = []
    for strategy, builder in builders:
        orders = builder(quotes, baseline_config)
        report = SimulationEngine(quotes, orders, simulation_config).run()
        results.append(
            BaselineResultV1(
                strategy=strategy,
                generated_order_count=len(orders),
                report=report,
            )
        )
    return BaselineComparisonV1(results=tuple(results))
