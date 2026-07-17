# KAIROS contributor instructions

## Mission

Build an evidence-gated EUR/USD research system that tests for positive expected value after all
realistic costs and uncertainty. Never claim guaranteed profit, near-zero loss, or a proven edge
without valid out-of-sample evidence.

## Current boundary

- Foundation 0.3 contains contracts, deterministic replay, trustworthy-data components, a
  cost-aware money-free simulator, transparent baselines, and a local research console.
- Do not add broker credentials, account identifiers, broker connectivity, or code that submits,
  modifies, or cancels an order.
- Do not connect an LLM or predictive model to execution.
- Do not implement martingale, grid recovery, averaging down, or leverage escalation.
- Data and simulation gates must pass before model development.
- Preserve point-in-time availability and never use future information in historical features.

## Engineering rules

- Use Python 3.12+, strict Pydantic contracts, UTC-aware timestamps, and deterministic hashes.
- Breaking message changes require a new explicit schema version.
- New Python behavior requires tests; total branch coverage must remain at least 95%.
- Frontend content must distinguish synthetic, delayed, paper, and live data without ambiguity.
- The frontend must not invent backend capabilities or imply that a research result is a live signal.
- Keep raw inputs immutable. Derived datasets must have manifests and lineage.
- Keep commits scoped and do not discard unrelated local changes.

## Verification

Run from the repository root:

```bash
uv sync --extra dev
uv run ruff format --check .
uv run ruff check .
uv run mypy
uv run pytest -W error
uv build
cd frontend
npm ci
npm run typecheck
npm run build
```

## Next approved checkpoint

Checkpoint 0.4 is walk-forward research. Add executable labels, leakage-safe features, purged and
embargoed folds, nested tuning, an untouched final holdout, calibration, regime analysis, adverse
cost scenarios, and a trial registry. Do not promote a model unless it beats no-trade and transparent
baselines after costs across credible out-of-sample regimes.
