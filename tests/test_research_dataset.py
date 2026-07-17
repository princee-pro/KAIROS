"""Causal feature and executable-label tests."""

from datetime import timedelta
from decimal import Decimal

import pytest
from pydantic import ValidationError

from kairos.research import (
    FeatureConfigV1,
    FeatureRowV1,
    LabelConfigV1,
    LabelDirection,
    MarketRegime,
    NamedValueV1,
    ResearchDataError,
    build_feature_rows,
    build_research_samples,
)


def test_feature_rows_are_causal_sorted_and_deterministic(research_quotes) -> None:
    config = FeatureConfigV1(lookback_quotes=4)
    forward = build_feature_rows(research_quotes, config)
    reversed_input = build_feature_rows(tuple(reversed(research_quotes)), config)
    assert forward == reversed_input
    assert forward[0].row_index == 3
    assert tuple(item.name for item in forward[0].values) == (
        "return_1_bps",
        "spread_bps",
        "trend_bps",
        "volatility_bps",
    )
    for row in forward:
        assert row.latest_source_available_time <= row.decision_time
        assert row.source_event_ids[-1] == row.evidence_event_id


def test_executable_labels_use_later_bid_ask_and_declare_availability(research_quotes) -> None:
    samples = build_research_samples(
        research_quotes,
        FeatureConfigV1(lookback_quotes=4),
        LabelConfigV1(horizon_quotes=2, minimum_edge_bps=Decimal("0.5")),
    )
    assert {item.label.direction for item in samples} <= set(LabelDirection)
    assert all(item.label.entry_index == item.feature.row_index + 1 for item in samples)
    assert all(item.label.exit_index == item.label.entry_index + 2 for item in samples)
    assert all(item.label.label_available_time > item.feature.decision_time for item in samples)
    assert all(
        item.label.net_long_return_bps + item.label.net_short_return_bps < Decimal(0)
        for item in samples
    )


def test_feature_contract_rejects_future_source_and_unsorted_values(research_quotes) -> None:
    row = build_feature_rows(research_quotes, FeatureConfigV1())[0]
    with pytest.raises(ValidationError, match="after decision_time"):
        FeatureRowV1(
            **{
                **row.model_dump(),
                "latest_source_available_time": row.decision_time + timedelta(microseconds=1),
            }
        )
    with pytest.raises(ValidationError, match="unique sorted"):
        FeatureRowV1(
            **{
                **row.model_dump(),
                "values": (
                    NamedValueV1(name="z", value=1),
                    NamedValueV1(name="a", value=2),
                ),
            }
        )


def test_feature_configuration_and_short_inputs_fail_closed(research_quotes) -> None:
    with pytest.raises(ValidationError, match="below"):
        FeatureConfigV1(low_regime_bps=Decimal(2), high_regime_bps=Decimal(1))
    with pytest.raises(ResearchDataError, match="not enough quotes"):
        build_feature_rows(research_quotes[:2], FeatureConfigV1(lookback_quotes=4))
    duplicate = (*research_quotes[:3], research_quotes[2])
    with pytest.raises(ResearchDataError, match="unique"):
        build_feature_rows(duplicate, FeatureConfigV1(lookback_quotes=2))
    with pytest.raises(ResearchDataError, match="causal features"):
        build_research_samples(
            research_quotes[:4], FeatureConfigV1(lookback_quotes=3), LabelConfigV1(horizon_quotes=2)
        )


def test_regimes_include_stress_from_spread(research_quotes) -> None:
    rows = build_feature_rows(
        research_quotes,
        FeatureConfigV1(low_regime_bps=Decimal("0.5"), high_regime_bps=Decimal("2")),
    )
    assert MarketRegime.HIGH in {item.regime for item in rows}
