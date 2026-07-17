"""KAIROS: evidence-gated foundations for FX research."""

from kairos.contracts import (
    EconomicReleaseV1,
    MarketQuoteV1,
    RiskDecisionV1,
    SignalEnvelopeV1,
)
from kairos.replay import ReplayClock, ReplayEngine
from kairos.simulator import SimulationConfigV1, SimulationEngine

__all__ = [
    "EconomicReleaseV1",
    "MarketQuoteV1",
    "ReplayClock",
    "ReplayEngine",
    "RiskDecisionV1",
    "SignalEnvelopeV1",
    "SimulationConfigV1",
    "SimulationEngine",
]

__version__ = "0.3.0"
