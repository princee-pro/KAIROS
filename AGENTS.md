# KAIROS contributor instructions

## Mission

Build an evidence-gated EUR/USD research system that tests for positive expected value after all
realistic costs and uncertainty. Never claim guaranteed profit, near-zero loss, or a proven edge
without valid out-of-sample evidence.

## Current boundary

- Foundation 0.4 contains contracts, deterministic replay, trustworthy-data components, a
  cost-aware simulator, transparent baselines, leakage-resistant walk-forward research, sealed
  holdout and trial-audit controls, and a local research console.
- Do not add broker credentials, account identifiers, broker connectivity, or code that submits,
  modifies, or cancels an order.
- Do not connect an LLM or predictive model to execution.
- Do not implement martingale, grid recovery, averaging down, or leverage escalation.
- Only synthetic data are checked in. They may verify mechanics but can never promote a model.
- Dukascopy permission is recorded for the user's private research use. Two official JForex API
  pilot acquisitions passed technical validation and were byte-identical on 2026-07-22. The
  point-in-time availability gate remains blocked.
- Licensed point-in-time data, independent review, and all research gates must pass before model
  promotion or Checkpoint 0.5 work.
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

## Next approved work package

Use the validated private one-week Dukascopy JForex pilot recorded in
`docs/data-sources/dukascopy-jforex-pilot-validation-2026-07-22.md` without weakening the completed
Foundation 0.4 controls. Define and review an explicit modeled historical-replay availability
policy, then implement a versioned adapter and derived manifest that preserve raw lineage and make
every timing assumption auditable. Run quality, replay, and leakage gates before any candidate
research. Do not use the website CSV sample or unofficial `.bi5` access. Do not implement
Checkpoint 0.5 services, open the final holdout, or promote a model without a separate reviewed
decision.
