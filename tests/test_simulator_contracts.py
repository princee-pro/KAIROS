"""Contract invariants for the money-free simulator."""

from datetime import UTC, datetime, timedelta
from decimal import Decimal
from uuid import UUID

import pytest
from pydantic import ValidationError

from kairos.simulator import (
    BaselineComparisonV1,
    BaselineConfigV1,
    BaselineKind,
    BaselineResultV1,
    OrderOutcomeV1,
    OrderRequestV1,
    OrderSide,
    OrderStatus,
    OrderType,
    SimulationConfigV1,
    SimulationReason,
)

NOW = datetime(2026, 7, 15, 10, 0, tzinfo=UTC)


def _order_payload() -> dict:
    return {
        "order_id": UUID("60000000-0000-0000-0000-000000000001"),
        "strategy_id": "TEST",
        "decision_time": NOW,
        "evidence_event_id": UUID("50000000-0000-0000-0000-000000000001"),
        "evidence_available_time": NOW,
        "side": OrderSide.BUY,
        "units": 1_000,
    }


def test_simulation_config_hash_is_stable_and_sensitive() -> None:
    first = SimulationConfigV1()
    repeated = SimulationConfigV1()
    changed = SimulationConfigV1(latency_ms=1)
    assert first.config_sha256 == repeated.config_sha256
    assert first.config_sha256 != changed.config_sha256
    assert len(first.config_sha256) == 64


@pytest.mark.parametrize(
    ("changes", "message"),
    [
        (
            {"evidence_available_time": NOW + timedelta(milliseconds=1)},
            "evidence cannot",
        ),
        ({"expires_at": NOW}, "expires_at"),
        ({"trigger_price": Decimal("1.1")}, "market orders"),
        ({"order_type": OrderType.LIMIT}, "require trigger"),
        ({"order_type": OrderType.STOP}, "require trigger"),
    ],
)
def test_order_contract_rejects_invalid_causality_and_shape(changes, message: str) -> None:
    payload = _order_payload()
    payload.update(changes)
    with pytest.raises(ValidationError, match=message):
        OrderRequestV1(**payload)


def test_limit_and_stop_orders_accept_positive_triggers() -> None:
    for order_type in (OrderType.LIMIT, OrderType.STOP):
        order = OrderRequestV1(
            **_order_payload(), order_type=order_type, trigger_price=Decimal("1.1")
        )
        assert order.trigger_price == Decimal("1.1")


def test_outcome_fill_reference_invariant() -> None:
    payload = {
        "order_id": UUID("60000000-0000-0000-0000-000000000001"),
        "status": OrderStatus.FILLED,
        "reason": SimulationReason.FILLED,
        "decided_at": NOW,
    }
    with pytest.raises(ValidationError, match="filled outcomes"):
        OrderOutcomeV1(**payload)
    payload["status"] = OrderStatus.REJECTED
    payload["fill_id"] = UUID("70000000-0000-0000-0000-000000000001")
    with pytest.raises(ValidationError, match="filled outcomes"):
        OrderOutcomeV1(**payload)


def test_baseline_config_bounds() -> None:
    with pytest.raises(ValidationError):
        BaselineConfigV1(lookback_quotes=1)


def test_baseline_comparison_requires_complete_suite() -> None:
    fake_report = object()
    result = BaselineResultV1.model_construct(
        strategy=BaselineKind.NO_TRADE,
        generated_order_count=0,
        report=fake_report,
    )
    with pytest.raises(ValidationError, match="each strategy"):
        BaselineComparisonV1(results=(result, result, result, result))
