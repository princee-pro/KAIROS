"""KAIROS: evidence-gated foundations for FX research."""

from kairos.contracts import (
    EconomicReleaseV1,
    MarketQuoteV1,
    RiskDecisionV1,
    SignalEnvelopeV1,
)
from kairos.replay import ReplayClock, ReplayEngine
from kairos.research import ResearchReportV1, run_walk_forward_research
from kairos.simulator import SimulationConfigV1, SimulationEngine

__all__ = [
    "EconomicReleaseV1",
    "MarketQuoteV1",
    "ReplayClock",
    "ReplayEngine",
    "ResearchReportV1",
    "RiskDecisionV1",
    "SignalEnvelopeV1",
    "SimulationConfigV1",
    "SimulationEngine",
    "run_walk_forward_research",
]

__version__ = "0.4.0"
