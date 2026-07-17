"""Strict, versioned contracts for money-free KAIROS simulation."""

from __future__ import annotations

import hashlib
import json
from decimal import Decimal
from enum import StrEnum
from typing import Literal
from uuid import UUID

from pydantic import Field, computed_field, model_validator

from kairos.contracts import StrictContract
from kairos.contracts.types import (
    Instrument,
    NonEmptyString,
    NonNegativeDecimal,
    PositiveDecimal,
    Probability,
    UtcDatetime,
)


class OrderSide(StrEnum):
    BUY = "BUY"
    SELL = "SELL"


class OrderType(StrEnum):
    MARKET = "MARKET"
    LIMIT = "LIMIT"
    STOP = "STOP"


class OrderStatus(StrEnum):
    FILLED = "FILLED"
    REJECTED = "REJECTED"
    EXPIRED = "EXPIRED"
    CANCELLED = "CANCELLED"


class RiskState(StrEnum):
    ACTIVE = "ACTIVE"
    DAILY_LOSS_BLOCK = "DAILY_LOSS_BLOCK"
    EMERGENCY_FLAT = "EMERGENCY_FLAT"


class SimulationReason(StrEnum):
    FILLED = "FILLED"
    END_LIQUIDATION = "END_LIQUIDATION"
    EMERGENCY_LIQUIDATION = "EMERGENCY_LIQUIDATION"
    RANDOM_REJECTION = "RANDOM_REJECTION"
    MAX_POSITION = "MAX_POSITION"
    DAILY_LOSS_BLOCK = "DAILY_LOSS_BLOCK"
    EMERGENCY_FLAT = "EMERGENCY_FLAT"
    EXPIRED = "EXPIRED"
    NO_FUTURE_QUOTE = "NO_FUTURE_QUOTE"


class BaselineKind(StrEnum):
    NO_TRADE = "NO_TRADE"
    MOMENTUM = "MOMENTUM"
    MEAN_REVERSION = "MEAN_REVERSION"
    BREAKOUT = "BREAKOUT"


class SimulationConfigV1(StrictContract):
    schema_version: Literal["simulation_config.v1"] = "simulation_config.v1"
    instrument: Instrument = "EUR_USD"
    initial_cash_usd: PositiveDecimal = Decimal("10000")
    max_abs_position_units: int = Field(default=10_000, gt=0)
    fixed_slippage_bps: NonNegativeDecimal = Decimal("0")
    stochastic_slippage_bps: NonNegativeDecimal = Decimal("0")
    commission_usd_per_million: NonNegativeDecimal = Decimal("0")
    financing_long_bps_per_day: NonNegativeDecimal = Decimal("0")
    financing_short_bps_per_day: NonNegativeDecimal = Decimal("0")
    latency_ms: int = Field(default=0, ge=0)
    rejection_probability: Probability = Decimal("0")
    random_seed: int = Field(default=7, ge=0)
    daily_loss_limit_bps: Decimal = Field(default=Decimal("200"), gt=0, le=10_000)
    emergency_drawdown_bps: Decimal = Field(default=Decimal("500"), gt=0, le=10_000)
    liquidate_at_end: Literal[True] = True

    @computed_field  # type: ignore[prop-decorator]
    @property
    def config_sha256(self) -> str:
        document = self.model_dump(
            mode="json", exclude={"config_sha256"}, exclude_computed_fields=True
        )
        encoded = json.dumps(document, sort_keys=True, separators=(",", ":"))
        return hashlib.sha256(encoded.encode("utf-8")).hexdigest()


class OrderRequestV1(StrictContract):
    schema_version: Literal["order_request.v1"] = "order_request.v1"
    order_id: UUID
    strategy_id: NonEmptyString
    decision_time: UtcDatetime
    evidence_event_id: UUID
    evidence_available_time: UtcDatetime
    side: OrderSide
    units: int = Field(gt=0)
    order_type: OrderType = OrderType.MARKET
    trigger_price: PositiveDecimal | None = None
    expires_at: UtcDatetime | None = None

    @model_validator(mode="after")
    def validate_order(self) -> OrderRequestV1:
        if self.evidence_available_time > self.decision_time:
            raise ValueError("evidence cannot become available after decision_time")
        if self.expires_at is not None and self.expires_at <= self.decision_time:
            raise ValueError("expires_at must be after decision_time")
        if self.order_type is OrderType.MARKET and self.trigger_price is not None:
            raise ValueError("market orders cannot define trigger_price")
        if self.order_type is not OrderType.MARKET and self.trigger_price is None:
            raise ValueError("limit and stop orders require trigger_price")
        return self


class FillV1(StrictContract):
    schema_version: Literal["fill.v1"] = "fill.v1"
    fill_id: UUID
    order_id: UUID
    strategy_id: NonEmptyString
    quote_event_id: UUID
    side: OrderSide
    units: int = Field(gt=0)
    decision_time: UtcDatetime
    fill_time: UtcDatetime
    mid_price: PositiveDecimal
    base_price: PositiveDecimal
    fill_price: PositiveDecimal
    spread_cost_usd: NonNegativeDecimal
    slippage_cost_usd: NonNegativeDecimal
    commission_cost_usd: NonNegativeDecimal
    reason: SimulationReason

    @model_validator(mode="after")
    def validate_fill(self) -> FillV1:
        if self.fill_time < self.decision_time:
            raise ValueError("fill_time cannot precede decision_time")
        if self.side is OrderSide.BUY and self.fill_price < self.base_price:
            raise ValueError("buy slippage cannot improve price")
        if self.side is OrderSide.SELL and self.fill_price > self.base_price:
            raise ValueError("sell slippage cannot improve price")
        return self


class OrderOutcomeV1(StrictContract):
    schema_version: Literal["order_outcome.v1"] = "order_outcome.v1"
    order_id: UUID
    status: OrderStatus
    reason: SimulationReason
    decided_at: UtcDatetime
    fill_id: UUID | None = None

    @model_validator(mode="after")
    def validate_outcome(self) -> OrderOutcomeV1:
        if (self.status is OrderStatus.FILLED) != (self.fill_id is not None):
            raise ValueError("only filled outcomes must reference a fill_id")
        return self


class EquityPointV1(StrictContract):
    schema_version: Literal["equity_point.v1"] = "equity_point.v1"
    time: UtcDatetime
    gross_equity_usd: Decimal
    net_equity_usd: Decimal
    position_units: int
    drawdown_bps: NonNegativeDecimal
    risk_state: RiskState


class CostAttributionV1(StrictContract):
    schema_version: Literal["cost_attribution.v1"] = "cost_attribution.v1"
    spread_usd: NonNegativeDecimal
    slippage_usd: NonNegativeDecimal
    commission_usd: NonNegativeDecimal
    financing_usd: NonNegativeDecimal

    @computed_field  # type: ignore[prop-decorator]
    @property
    def total_usd(self) -> Decimal:
        return self.spread_usd + self.slippage_usd + self.commission_usd + self.financing_usd


class SimulationReportV1(StrictContract):
    schema_version: Literal["simulation_report.v1"] = "simulation_report.v1"
    instrument: Instrument
    config_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    started_at: UtcDatetime
    ended_at: UtcDatetime
    initial_cash_usd: PositiveDecimal
    gross_ending_cash_usd: Decimal
    net_ending_cash_usd: Decimal
    gross_pnl_usd: Decimal
    net_pnl_usd: Decimal
    costs: CostAttributionV1
    max_drawdown_bps: NonNegativeDecimal
    final_position_units: Literal[0]
    final_risk_state: RiskState
    fills: tuple[FillV1, ...]
    outcomes: tuple[OrderOutcomeV1, ...]
    equity_curve: tuple[EquityPointV1, ...] = Field(min_length=1)
    audit_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")

    @model_validator(mode="after")
    def validate_report(self) -> SimulationReportV1:
        if self.started_at > self.ended_at:
            raise ValueError("simulation time range is reversed")
        if self.gross_pnl_usd != self.gross_ending_cash_usd - self.initial_cash_usd:
            raise ValueError("gross P&L does not reconcile to cash")
        if self.net_pnl_usd != self.net_ending_cash_usd - self.initial_cash_usd:
            raise ValueError("net P&L does not reconcile to cash")
        if self.gross_pnl_usd - self.costs.total_usd != self.net_pnl_usd:
            raise ValueError("net P&L must equal gross P&L less attributed costs")
        return self


class BaselineConfigV1(StrictContract):
    schema_version: Literal["baseline_config.v1"] = "baseline_config.v1"
    units: int = Field(default=1_000, gt=0)
    lookback_quotes: int = Field(default=3, ge=2)
    threshold_bps: NonNegativeDecimal = Decimal("1")


class BaselineResultV1(StrictContract):
    schema_version: Literal["baseline_result.v1"] = "baseline_result.v1"
    strategy: BaselineKind
    generated_order_count: int = Field(ge=0)
    report: SimulationReportV1


class BaselineComparisonV1(StrictContract):
    schema_version: Literal["baseline_comparison.v1"] = "baseline_comparison.v1"
    results: tuple[BaselineResultV1, ...] = Field(min_length=4, max_length=4)

    @model_validator(mode="after")
    def validate_complete_suite(self) -> BaselineComparisonV1:
        actual = {item.strategy for item in self.results}
        if actual != set(BaselineKind):
            raise ValueError("baseline comparison must contain each strategy exactly once")
        return self
