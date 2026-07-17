"""Contract safety and invariant tests."""

from datetime import UTC, datetime, timedelta
from decimal import Decimal
from uuid import UUID

import pytest
from pydantic import ValidationError

from kairos.contracts import (
    EconomicReleaseV1,
    MarketQuoteV1,
    ReasonCode,
    ReturnQuantilesBpsV1,
    RiskDecisionStatus,
    RiskDecisionV1,
    SignalAction,
    SignalEnvelopeV1,
    SourceStatus,
)


def test_market_quote_computes_side_neutral_diagnostics(quote_factory) -> None:
    quote = quote_factory()
    assert quote.mid == Decimal("1.10005")
    assert quote.spread_bps > 0
    assert quote.schema_version == "market_quote.v1"


def test_market_quote_rejects_crossed_book(quote_factory) -> None:
    with pytest.raises(ValidationError, match="crossed quote"):
        quote_factory(bid="1.10020", ask="1.10010")


def test_market_quote_rejects_naive_timestamp() -> None:
    naive = datetime(2026, 7, 15, 10, 0)
    with pytest.raises(ValidationError, match="timezone-aware"):
        MarketQuoteV1(
            event_id=UUID("00000000-0000-0000-0000-000000000001"),
            source="practice-broker",
            sequence_id="1",
            event_time=naive,
            received_time=naive,
            available_time=naive,
            raw_record_id="raw-1",
            instrument="EUR_USD",
            bid=Decimal("1.1"),
            ask=Decimal("1.2"),
            tradeable=True,
            source_status=SourceStatus.HEALTHY,
        )


def test_market_quote_rejects_availability_before_receipt(quote_factory) -> None:
    quote = quote_factory()
    with pytest.raises(ValidationError, match="available_time cannot precede"):
        MarketQuoteV1(
            **{
                **quote.model_dump(exclude={"mid", "spread_bps"}),
                "available_time": quote.received_time - timedelta(milliseconds=1),
            }
        )


def test_market_quote_rejects_impossible_source_clock_skew(quote_factory) -> None:
    quote = quote_factory()
    with pytest.raises(ValidationError, match="source clocks"):
        MarketQuoteV1(
            **{
                **quote.model_dump(exclude={"mid", "spread_bps"}),
                "received_time": quote.event_time - timedelta(seconds=6),
                "available_time": quote.event_time,
            }
        )


def test_economic_release_requires_matching_release_and_event_time() -> None:
    now = datetime(2026, 7, 15, 10, 0, tzinfo=UTC)
    payload = {
        "event_id": UUID("30000000-0000-0000-0000-000000000001"),
        "source": "official-statistics",
        "sequence_id": "cpi-1",
        "event_time": now,
        "received_time": now + timedelta(milliseconds=100),
        "available_time": now + timedelta(milliseconds=200),
        "raw_record_id": "raw-cpi-1",
        "indicator": "CPI",
        "geography": "US",
        "unit": "percent",
        "actual": Decimal("2.4"),
        "revision_id": "initial",
    }
    release = EconomicReleaseV1(**payload, release_time=now)
    assert release.schema_version == "economic_release.v1"
    with pytest.raises(ValidationError, match="release_time and event_time"):
        EconomicReleaseV1(**payload, release_time=now + timedelta(seconds=1))


def _signal(*, action: SignalAction, units: int) -> SignalEnvelopeV1:
    now = datetime(2026, 7, 15, 10, 0, tzinfo=UTC)
    return SignalEnvelopeV1(
        signal_id=UUID("10000000-0000-0000-0000-000000000001"),
        instrument="EUR_USD",
        decision_time=now,
        expires_at=now + timedelta(seconds=15),
        horizon_seconds=3600,
        p_up=Decimal("0.61"),
        return_quantiles_bps=ReturnQuantilesBpsV1(
            q10=Decimal("-4.0"), q50=Decimal("1.5"), q90=Decimal("6.0")
        ),
        expected_cost_bps=Decimal("0.8"),
        uncertainty_bps=Decimal("1.2"),
        regime="ORDERLY_TREND",
        ood_score=Decimal("0.1"),
        action=action,
        proposed_units=units,
        reason_codes=(ReasonCode.EDGE_APPROVED,),
        model_bundle_id="model-001",
        feature_snapshot_id="feature-001",
        config_version="config-001",
    )


def test_no_trade_must_have_zero_units() -> None:
    assert _signal(action=SignalAction.NO_TRADE, units=0).proposed_units == 0
    with pytest.raises(ValidationError, match="NO_TRADE must propose zero"):
        _signal(action=SignalAction.NO_TRADE, units=100)


def test_trade_signal_requires_positive_units() -> None:
    with pytest.raises(ValidationError, match="positive units"):
        _signal(action=SignalAction.LONG, units=0)


def test_return_quantiles_must_be_ordered() -> None:
    with pytest.raises(ValidationError, match="q10 <= q50 <= q90"):
        ReturnQuantilesBpsV1(q10=Decimal("1"), q50=Decimal("0"), q90=Decimal("2"))


def test_risk_engine_can_reduce_but_never_increase() -> None:
    now = datetime(2026, 7, 15, 10, 0, tzinfo=UTC)
    base = {
        "risk_decision_id": UUID("20000000-0000-0000-0000-000000000001"),
        "signal_id": UUID("10000000-0000-0000-0000-000000000001"),
        "decided_at": now,
        "expires_at": now + timedelta(seconds=10),
        "proposed_units": 100,
        "account_snapshot_id": "account-001",
        "limit_snapshot_id": "limits-001",
        "reason_codes": (ReasonCode.RISK_REDUCED,),
        "risk_engine_version": "risk-001",
    }
    reduced = RiskDecisionV1(**base, decision=RiskDecisionStatus.REDUCE, approved_units=40)
    assert reduced.approved_units == 40
    with pytest.raises(ValidationError, match="cannot increase"):
        RiskDecisionV1(**base, decision=RiskDecisionStatus.APPROVE, approved_units=101)


@pytest.mark.parametrize(
    ("decision", "approved_units", "message"),
    [
        (RiskDecisionStatus.VETO, 1, "VETO must approve zero"),
        (RiskDecisionStatus.APPROVE, 99, "APPROVE must preserve"),
        (RiskDecisionStatus.REDUCE, 0, "REDUCE must approve"),
    ],
)
def test_risk_decision_status_matches_units(
    decision: RiskDecisionStatus, approved_units: int, message: str
) -> None:
    now = datetime(2026, 7, 15, 10, 0, tzinfo=UTC)
    with pytest.raises(ValidationError, match=message):
        RiskDecisionV1(
            risk_decision_id=UUID("20000000-0000-0000-0000-000000000001"),
            signal_id=UUID("10000000-0000-0000-0000-000000000001"),
            decided_at=now,
            expires_at=now + timedelta(seconds=10),
            decision=decision,
            proposed_units=100,
            approved_units=approved_units,
            account_snapshot_id="account-001",
            limit_snapshot_id="limits-001",
            reason_codes=(ReasonCode.RISK_VETOED,),
            risk_engine_version="risk-001",
        )


def test_signal_and_risk_expiry_must_be_future() -> None:
    now = datetime(2026, 7, 15, 10, 0, tzinfo=UTC)
    signal = _signal(action=SignalAction.LONG, units=100)
    with pytest.raises(ValidationError, match="signal expiry"):
        SignalEnvelopeV1(**{**signal.model_dump(), "expires_at": signal.decision_time})
    with pytest.raises(ValidationError, match="risk decision expiry"):
        RiskDecisionV1(
            risk_decision_id=UUID("20000000-0000-0000-0000-000000000001"),
            signal_id=signal.signal_id,
            decided_at=now,
            expires_at=now,
            decision=RiskDecisionStatus.VETO,
            proposed_units=100,
            approved_units=0,
            account_snapshot_id="account-001",
            limit_snapshot_id="limits-001",
            reason_codes=(ReasonCode.RISK_VETOED,),
            risk_engine_version="risk-001",
        )
