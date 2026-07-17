"""Public API for deterministic, money-free KAIROS simulation."""

from kairos.simulator.contracts import (
    BaselineComparisonV1,
    BaselineConfigV1,
    BaselineKind,
    BaselineResultV1,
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
from kairos.simulator.engine import SimulationEngine, SimulationInputError
from kairos.simulator.strategies import (
    breakout_orders,
    mean_reversion_orders,
    momentum_orders,
    no_trade_orders,
    run_baseline_suite,
)

__all__ = [
    "BaselineComparisonV1",
    "BaselineConfigV1",
    "BaselineKind",
    "BaselineResultV1",
    "CostAttributionV1",
    "EquityPointV1",
    "FillV1",
    "OrderOutcomeV1",
    "OrderRequestV1",
    "OrderSide",
    "OrderStatus",
    "OrderType",
    "RiskState",
    "SimulationConfigV1",
    "SimulationEngine",
    "SimulationInputError",
    "SimulationReason",
    "SimulationReportV1",
    "breakout_orders",
    "mean_reversion_orders",
    "momentum_orders",
    "no_trade_orders",
    "run_baseline_suite",
]
