# KAIROS

KAIROS is an evidence-gated foreign-exchange research system. Its goal is to test whether a
selective EUR/USD strategy can produce positive expected value **after** spread, fees, slippage,
financing, uncertainty, and risk limits. It does not promise profit and it is not allowed to trade
live in this phase.

## Current checkpoint: Foundation 0.2

This repository currently contains:

- immutable, versioned market, macro, signal, and risk contracts;
- UTC-only timestamp validation and point-in-time availability rules;
- a deterministic logical replay clock and event engine;
- canonical event and replay-chain hashes for auditability;
- an append-only raw-event store with a record hash chain and single-writer lock;
- strict canonical JSONL and Parquet interchange adapters;
- reproducible dataset manifests with file, configuration, schema, source, and time lineage;
- fail-closed checks for stale or future data, spread, source health, duplicates, gaps,
  regressions, source order, and conflicting feeds;
- a pinned golden fixture that proves data quality and deterministic replay end to end;
- a responsive React/TypeScript research console with overview, quality, replay, risk-sandbox,
  and evidence-gate views;
- architecture decisions that explicitly prohibit broker/live-trading work at this stage.

There are no broker credentials, orders, strategies, predictive models, live data, or live-money
capabilities. The frontend uses visibly labeled synthetic demonstration data and has no backend
execution path.

## The beginner explanation

Before KAIROS can learn anything, it needs a trustworthy way to answer three questions:

1. **What exactly did the system receive?** The contracts define valid records.
2. **When was that information actually available?** `available_time` prevents future information
   from silently entering a historical test.
3. **Can we prove the dataset was not silently changed?** The raw store, interchange hashes, and
   manifest provide an audit trail.
4. **Will the same history always replay the same way?** The replay engine sorts events by a fixed
   rule and produces an audit hash.

If these foundations are wrong, even an excellent-looking AI backtest can be fake.

## Requirements

- Python 3.12+
- [uv](https://docs.astral.sh/uv/) for the isolated environment
- Git

## Setup on Windows PowerShell

From the `KAIROS` folder:

```powershell
uv sync --extra dev
uv run ruff check .
uv run mypy
uv run pytest
uv run python scripts/demo_replay.py
cd frontend
npm install
npm run dev
```

If PowerShell says `uv` is unknown, install it first:

```powershell
winget install --id=astral-sh.uv -e
```

Close and reopen PowerShell, then repeat the setup commands.

## Setup on macOS or Linux

```bash
uv sync --extra dev
uv run ruff check .
uv run mypy
uv run pytest
uv run python scripts/demo_replay.py
cd frontend
npm install
npm run dev
```

## One-command quality check

On systems with `make`:

```bash
make check
```

The Python quality gate requires at least 95% test coverage. A failed check blocks the next phase.
The frontend has separate strict TypeScript and production-build checks:

```bash
cd frontend
npm run typecheck
npm run build
```

Open the local URL printed by `npm run dev`. The interface is a research control surface, not a
trading terminal.

## Validate a dataset

The checked-in golden JSONL fixture can be validated without a broker or network connection:

```bash
uv run python scripts/validate_dataset.py \
  tests/fixtures/golden/eurusd_quotes.jsonl \
  --format jsonl \
  --allow-source golden-synthetic
```

A zero exit code and `"passed": true` mean the configured data-quality checks passed. This does not
mean a strategy or model is profitable; neither exists yet.

## Safety boundary

The following are prohibited until separate, reviewed work packages authorize them:

- live broker credentials or live account IDs;
- code that submits, modifies, or cancels orders;
- martingale, grid recovery, averaging down, or leverage escalation;
- AI/LLM output connected directly to execution;
- model development before the cost simulator and leakage tests pass;
- claims of guaranteed returns, near-zero loss, or a proven edge.

`KAIROS_LIVE_TRADING_ENABLED=false` is documentary in this checkpoint because no execution code
exists at all. Later phases must enforce environment isolation in code, network policy, credentials,
and broker configuration—not only an environment variable.

## Repository map

```text
src/kairos/contracts/  strict versioned data and decision messages
src/kairos/data/       storage, adapters, manifests, and quality gates
src/kairos/replay/     deterministic logical clock and replay engine
tests/                 invariant, ordering, hashing, and safety tests
scripts/               money-free local demonstrations
docs/adr/              architecture decisions and non-negotiable boundaries
frontend/              local research console using synthetic UI data
```

## Next approved phase

Checkpoint 0.3 will add a cost-aware simulator with side-correct bid/ask fills, spread, slippage,
commission, financing, rejection, latency, and hard loss-state scenarios. It will still have no live
trading and will start with honest non-AI baselines.
