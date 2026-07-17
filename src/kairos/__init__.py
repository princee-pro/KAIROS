"""KAIROS: evidence-gated foundations for FX research."""

from kairos.contracts import (
    EconomicReleaseV1,
    MarketQuoteV1,
    RiskDecisionV1,
    SignalEnvelopeV1,
)
from kairos.replay import ReplayClock, ReplayEngine

__all__ = [
    "EconomicReleaseV1",
    "MarketQuoteV1",
    "ReplayClock",
    "ReplayEngine",
    "RiskDecisionV1",
    "SignalEnvelopeV1",
]

__version__ = "0.1.0"
