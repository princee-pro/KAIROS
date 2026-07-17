"""Future-facing signal and risk contracts without any execution capability."""

from decimal import Decimal
from typing import Literal
from uuid import UUID

from pydantic import Field, model_validator

from kairos.contracts.base import StrictContract
from kairos.contracts.enums import ReasonCode, RiskDecisionStatus, SignalAction
from kairos.contracts.types import (
    Instrument,
    NonEmptyString,
    NonNegativeDecimal,
    Probability,
    UtcDatetime,
)


class ReturnQuantilesBpsV1(StrictContract):
    q10: Decimal
    q50: Decimal
    q90: Decimal

    @model_validator(mode="after")
    def validate_order(self) -> "ReturnQuantilesBpsV1":
        if not self.q10 <= self.q50 <= self.q90:
            raise ValueError("return quantiles must satisfy q10 <= q50 <= q90")
        return self


class SignalEnvelopeV1(StrictContract):
    """A forecast proposal. It has no authority to place an order."""

    schema_version: Literal["signal_envelope.v1"] = "signal_envelope.v1"
    signal_id: UUID
    instrument: Instrument
    decision_time: UtcDatetime
    expires_at: UtcDatetime
    horizon_seconds: int = Field(gt=0, le=86_400)
    p_up: Probability
    return_quantiles_bps: ReturnQuantilesBpsV1
    expected_cost_bps: NonNegativeDecimal
    uncertainty_bps: NonNegativeDecimal
    regime: NonEmptyString
    ood_score: NonNegativeDecimal
    action: SignalAction
    proposed_units: int = Field(ge=0)
    reason_codes: tuple[ReasonCode, ...] = Field(min_length=1)
    model_bundle_id: NonEmptyString
    feature_snapshot_id: NonEmptyString
    config_version: NonEmptyString

    @model_validator(mode="after")
    def validate_signal(self) -> "SignalEnvelopeV1":
        if self.expires_at <= self.decision_time:
            raise ValueError("signal expiry must be after decision_time")
        if self.action is SignalAction.NO_TRADE and self.proposed_units != 0:
            raise ValueError("NO_TRADE must propose zero units")
        if self.action is not SignalAction.NO_TRADE and self.proposed_units <= 0:
            raise ValueError("trade actions must propose positive units")
        return self


class RiskDecisionV1(StrictContract):
    """Independent approval that may preserve or reduce, but never add, risk."""

    schema_version: Literal["risk_decision.v1"] = "risk_decision.v1"
    risk_decision_id: UUID
    signal_id: UUID
    decided_at: UtcDatetime
    expires_at: UtcDatetime
    decision: RiskDecisionStatus
    proposed_units: int = Field(ge=0)
    approved_units: int = Field(ge=0)
    account_snapshot_id: NonEmptyString
    limit_snapshot_id: NonEmptyString
    reason_codes: tuple[ReasonCode, ...] = Field(min_length=1)
    risk_engine_version: NonEmptyString

    @model_validator(mode="after")
    def validate_risk_decision(self) -> "RiskDecisionV1":
        if self.expires_at <= self.decided_at:
            raise ValueError("risk decision expiry must be after decided_at")
        if self.approved_units > self.proposed_units:
            raise ValueError("risk engine cannot increase proposed units")
        if self.decision is RiskDecisionStatus.VETO and self.approved_units != 0:
            raise ValueError("VETO must approve zero units")
        if self.decision is RiskDecisionStatus.APPROVE and (
            self.approved_units != self.proposed_units
        ):
            raise ValueError("APPROVE must preserve proposed units; use REDUCE otherwise")
        if self.decision is RiskDecisionStatus.REDUCE and not (
            0 < self.approved_units < self.proposed_units
        ):
            raise ValueError("REDUCE must approve a positive amount below proposed units")
        return self
