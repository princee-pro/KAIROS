"""Public contract surface for KAIROS."""

from kairos.contracts.base import StrictContract, TimedEventV1
from kairos.contracts.decision import (
    ReturnQuantilesBpsV1,
    RiskDecisionV1,
    SignalEnvelopeV1,
)
from kairos.contracts.enums import (
    EventKind,
    ReasonCode,
    RiskDecisionStatus,
    Side,
    SignalAction,
    SourceStatus,
)
from kairos.contracts.macro import EconomicReleaseV1
from kairos.contracts.market import HistoricalMarketQuoteV1, MarketQuoteV1

ReplayEventV1 = MarketQuoteV1 | HistoricalMarketQuoteV1 | EconomicReleaseV1

__all__ = [
    "EconomicReleaseV1",
    "EventKind",
    "HistoricalMarketQuoteV1",
    "MarketQuoteV1",
    "ReasonCode",
    "ReplayEventV1",
    "ReturnQuantilesBpsV1",
    "RiskDecisionStatus",
    "RiskDecisionV1",
    "Side",
    "SignalAction",
    "SignalEnvelopeV1",
    "SourceStatus",
    "StrictContract",
    "TimedEventV1",
]
