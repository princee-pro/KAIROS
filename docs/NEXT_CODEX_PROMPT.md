# Prompt for the next Codex session

Open the existing KAIROS repository; do not create a new project or start from an archive. Read
`AGENTS.md`, `README.md`, `docs/DEVELOPMENT_ROADMAP.md`, and all accepted ADRs first. Preserve the
completed Foundation 0.2 data and frontend work.

Implement Checkpoint 0.3 as a money-free, deterministic, cost-aware simulator. Begin with a written
design and strict contracts for simulation configuration, orders, fills, positions, cash/equity,
cost attribution, risk state, and final performance reports. Then implement side-correct bid/ask
fills, configurable spread, adverse and stochastic slippage with seeded reproducibility,
commission, overnight financing, latency, rejection, stop/limit gap behavior, maximum exposure,
drawdown blocks, daily loss blocks, and an emergency flat state.

Add honest no-trade, momentum, mean-reversion, and breakout baselines. Prevent lookahead by making a
decision eligible only from information whose `available_time` is at or before the decision time.
Report gross and net P&L separately and attribute every cost. Add deterministic golden scenarios,
property tests, boundary tests, and adverse-cost tests. Maintain at least 95% branch coverage, strict
typing, formatting, lint, and a successful package build. Update the existing frontend with real
local simulator outputs only after the simulator contracts are stable; retain the visible research,
synthetic-data, and no-live-execution labels.

Do not add broker connectivity, credentials, live data, orders, predictive AI, or profitability
claims. If the simple baselines have no robust after-cost edge, report that result instead of tuning
away the failure. Commit the completed checkpoint as one reviewable Git commit and provide the test
results and exact beginner run commands.
