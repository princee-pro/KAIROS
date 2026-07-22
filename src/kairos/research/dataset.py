"""Point-in-time feature and executable-label construction."""

from __future__ import annotations

from decimal import Decimal
from uuid import NAMESPACE_URL, uuid5

from kairos.contracts import HistoricalMarketQuoteV1, MarketQuoteV1
from kairos.replay import canonical_event_key
from kairos.research.contracts import (
    ExecutableLabelV1,
    FeatureConfigV1,
    FeatureRowV1,
    LabelConfigV1,
    LabelDirection,
    MarketRegime,
    NamedValueV1,
    ResearchSampleV1,
)

TEN_THOUSAND = Decimal(10_000)


class ResearchDataError(ValueError):
    """Raised when point-in-time research data cannot be constructed safely."""


def _return_bps(current: Decimal, previous: Decimal) -> Decimal:
    return (current - previous) / previous * TEN_THOUSAND


def _regime(volatility_bps: Decimal, spread_bps: Decimal, config: FeatureConfigV1) -> MarketRegime:
    stress = max(volatility_bps, spread_bps)
    if stress < config.low_regime_bps:
        return MarketRegime.LOW
    if stress >= config.high_regime_bps:
        return MarketRegime.HIGH
    return MarketRegime.NORMAL


def build_feature_rows(
    quotes: tuple[MarketQuoteV1, ...], config: FeatureConfigV1
) -> tuple[FeatureRowV1, ...]:
    if any(isinstance(quote, HistoricalMarketQuoteV1) for quote in quotes):
        raise ResearchDataError(
            "historical_market_quote.v1 is pilot-replay evidence only; "
            "an approved multi-year performance dataset manifest is required"
        )
    ordered = tuple(sorted(quotes, key=canonical_event_key))
    if len(ordered) < config.lookback_quotes:
        raise ResearchDataError("not enough quotes for the configured feature lookback")
    if len({quote.event_id for quote in ordered}) != len(ordered):
        raise ResearchDataError("feature input quote event identifiers must be unique")

    rows: list[FeatureRowV1] = []
    for index in range(config.lookback_quotes - 1, len(ordered)):
        window = ordered[index - config.lookback_quotes + 1 : index + 1]
        returns = tuple(
            _return_bps(window[i].mid, window[i - 1].mid) for i in range(1, len(window))
        )
        volatility = sum((abs(value) for value in returns), Decimal(0)) / Decimal(len(returns))
        current = window[-1]
        spread = (current.ask - current.bid) / current.mid * TEN_THOUSAND
        values = (
            NamedValueV1(name="return_1_bps", value=returns[-1]),
            NamedValueV1(name="spread_bps", value=spread),
            NamedValueV1(name="trend_bps", value=_return_bps(current.mid, window[0].mid)),
            NamedValueV1(name="volatility_bps", value=volatility),
        )
        row_id = uuid5(
            NAMESPACE_URL,
            f"kairos:feature:{config.config_sha256}:{current.event_id}:{index}",
        )
        rows.append(
            FeatureRowV1(
                row_id=row_id,
                row_index=index,
                evidence_event_id=current.event_id,
                decision_time=current.available_time,
                latest_source_available_time=max(item.available_time for item in window),
                source_event_ids=tuple(item.event_id for item in window),
                values=values,
                regime=_regime(volatility, spread, config),
            )
        )
    return tuple(rows)


def build_research_samples(
    quotes: tuple[MarketQuoteV1, ...],
    feature_config: FeatureConfigV1,
    label_config: LabelConfigV1,
) -> tuple[ResearchSampleV1, ...]:
    ordered = tuple(sorted(quotes, key=canonical_event_key))
    rows = build_feature_rows(ordered, feature_config)
    by_index = {row.row_index: row for row in rows}
    samples: list[ResearchSampleV1] = []
    last_decision_index = len(ordered) - label_config.horizon_quotes - 2
    for index in range(feature_config.lookback_quotes - 1, last_decision_index + 1):
        row = by_index[index]
        entry_index = index + 1
        exit_index = entry_index + label_config.horizon_quotes
        entry = ordered[entry_index]
        exit_quote = ordered[exit_index]
        long_return = (
            exit_quote.bid - entry.ask
        ) / entry.ask * TEN_THOUSAND - label_config.extra_round_trip_cost_bps
        short_return = (
            entry.bid - exit_quote.ask
        ) / entry.bid * TEN_THOUSAND - label_config.extra_round_trip_cost_bps
        if long_return >= label_config.minimum_edge_bps and long_return > short_return:
            direction = LabelDirection.BUY
            target = Decimal(1)
        elif short_return >= label_config.minimum_edge_bps and short_return > long_return:
            direction = LabelDirection.SELL
            target = Decimal(0)
        else:
            direction = LabelDirection.HOLD
            target = Decimal("0.5")
        samples.append(
            ResearchSampleV1(
                feature=row,
                label=ExecutableLabelV1(
                    row_id=row.row_id,
                    row_index=row.row_index,
                    decision_time=row.decision_time,
                    label_available_time=exit_quote.available_time,
                    entry_quote_event_id=entry.event_id,
                    exit_quote_event_id=exit_quote.event_id,
                    entry_index=entry_index,
                    exit_index=exit_index,
                    direction=direction,
                    target_probability_up=target,
                    net_long_return_bps=long_return,
                    net_short_return_bps=short_return,
                ),
            )
        )
    if not samples:
        raise ResearchDataError("not enough quotes for causal features and executable labels")
    return tuple(samples)
