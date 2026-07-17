"""Run the deterministic KAIROS baseline suite over synthetic golden quotes."""

from __future__ import annotations

import json
from decimal import Decimal
from pathlib import Path

from kairos.contracts import MarketQuoteV1
from kairos.data import iter_jsonl
from kairos.simulator import BaselineConfigV1, SimulationConfigV1, run_baseline_suite

FIXTURE = Path("tests/fixtures/golden/eurusd_simulation_quotes.jsonl")


def main() -> None:
    events = tuple(iter_jsonl(FIXTURE))
    if not all(isinstance(event, MarketQuoteV1) for event in events):
        raise ValueError("simulator fixture must contain only market quotes")
    quotes = tuple(event for event in events if isinstance(event, MarketQuoteV1))
    config = SimulationConfigV1(
        max_abs_position_units=2_000,
        fixed_slippage_bps=Decimal("0.5"),
        commission_usd_per_million=Decimal("20"),
        latency_ms=0,
        random_seed=17,
    )
    baselines = BaselineConfigV1(
        units=1_000,
        lookback_quotes=2,
        threshold_bps=Decimal("1"),
    )
    comparison = run_baseline_suite(quotes, config, baselines)
    output = {
        "fixture": str(FIXTURE),
        "research_only": True,
        "results": [
            {
                "audit_sha256": item.report.audit_sha256,
                "costs_usd": str(item.report.costs.total_usd),
                "fills": len(item.report.fills),
                "gross_pnl_usd": str(item.report.gross_pnl_usd),
                "net_pnl_usd": str(item.report.net_pnl_usd),
                "orders": item.generated_order_count,
                "strategy": item.strategy,
            }
            for item in comparison.results
        ],
    }
    print(json.dumps(output, indent=2))


if __name__ == "__main__":
    main()
