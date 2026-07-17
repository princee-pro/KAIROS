"""Transparent baseline generation and comparison tests."""

from datetime import UTC, datetime, timedelta
from decimal import Decimal

from kairos.simulator import (
    BaselineConfigV1,
    BaselineKind,
    OrderSide,
    SimulationConfigV1,
    breakout_orders,
    mean_reversion_orders,
    momentum_orders,
    no_trade_orders,
    run_baseline_suite,
)


def _quotes(quote_factory, mids: list[str]):
    origin = datetime(2026, 7, 15, 10, 0, tzinfo=UTC)
    result = []
    for index, mid_text in enumerate(mids, start=1):
        mid = Decimal(mid_text)
        result.append(
            quote_factory(
                event_id=f"51000000-0000-0000-0000-{index:012d}",
                sequence_id=str(index),
                timestamp=origin + timedelta(seconds=index - 1),
                bid=str(mid - Decimal("0.00005")),
                ask=str(mid + Decimal("0.00005")),
                source="golden-synthetic",
            )
        )
    return tuple(result)


def test_baselines_use_only_current_or_prior_evidence(quote_factory) -> None:
    quotes = _quotes(
        quote_factory,
        ["1.1000", "1.1001", "1.1002", "1.1010", "1.1020", "1.1000"],
    )
    config = BaselineConfigV1(units=1_000, lookback_quotes=2, threshold_bps=Decimal("1"))
    momentum = momentum_orders(quotes, config)
    reversion = mean_reversion_orders(quotes, config)
    breakout = breakout_orders(quotes, config)
    assert momentum[0].side is OrderSide.BUY
    assert reversion[0].side is OrderSide.SELL
    assert breakout[0].side is OrderSide.BUY
    for order in (*momentum, *reversion, *breakout):
        assert order.evidence_available_time <= order.decision_time
        assert order.evidence_event_id in {quote.event_id for quote in quotes}


def test_no_trade_and_high_threshold_generate_no_orders(quote_factory) -> None:
    quotes = _quotes(quote_factory, ["1.1000", "1.1001", "1.1002", "1.1003"])
    config = BaselineConfigV1(lookback_quotes=2, threshold_bps=Decimal("100"))
    assert no_trade_orders(quotes, config) == ()
    assert momentum_orders(quotes, config) == ()
    assert mean_reversion_orders(quotes, config) == ()
    assert breakout_orders(quotes, config) == ()


def test_baseline_suite_runs_same_cost_model_for_all_strategies(quote_factory) -> None:
    quotes = _quotes(
        quote_factory,
        ["1.1000", "1.1002", "1.1004", "1.1010", "1.1015", "1.1005", "1.0995"],
    )
    comparison = run_baseline_suite(
        quotes,
        SimulationConfigV1(
            fixed_slippage_bps=Decimal("0.5"), commission_usd_per_million=Decimal("20")
        ),
        BaselineConfigV1(lookback_quotes=2, threshold_bps=Decimal("1")),
    )
    assert {item.strategy for item in comparison.results} == set(BaselineKind)
    no_trade = next(item for item in comparison.results if item.strategy is BaselineKind.NO_TRADE)
    assert no_trade.generated_order_count == 0
    assert no_trade.report.net_pnl_usd == 0
    assert all(
        item.report.config_sha256 == comparison.results[0].report.config_sha256
        for item in comparison.results
    )
