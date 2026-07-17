# Prompt for the next Codex session

Open the existing KAIROS repository; do not create a new project or start from an archive. Read
`AGENTS.md`, `README.md`, `docs/DEVELOPMENT_ROADMAP.md`, `docs/SIMULATOR_ASSUMPTIONS.md`, and all
accepted ADRs first. Preserve the completed Foundation 0.3 data, simulator, tests, and frontend.

Implement Checkpoint 0.4 as a leakage-resistant walk-forward research framework, not as a claim of a
winning AI. Begin with a written design for executable labels, feature availability, purging,
embargo, nested tuning, calibration, trial identity, regime reporting, and the untouched final
holdout. Every feature and label must declare the information time at which it becomes usable.

Implement purged chronological folds with an embargo, train-only preprocessing, nested
hyperparameter selection, calibration diagnostics, and a write-once holdout state. Add a trial
registry that hashes dataset manifest, feature configuration, simulator configuration, code
version, seed, folds, parameters, and metrics. Evaluate every candidate through the existing
cost-aware simulator and compare it with no-trade, momentum, mean-reversion, and breakout under
base and adverse costs. Add tests that deliberately attempt leakage and must fail.

Do not fabricate performance from synthetic fixtures. If no licensed point-in-time historical
dataset is present, build and verify only the framework with synthetic tests, document the data
blocker, and do not train or promote a market model. Do not add broker connectivity, credentials,
live data, executable orders, or profitability claims. Maintain at least 95% branch coverage,
strict typing, formatting, lint, and successful Python and frontend builds. Commit the completed
framework as one reviewable Git commit and provide exact beginner run commands.
