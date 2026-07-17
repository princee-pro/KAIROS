# KAIROS

KAIROS is an evidence-gated foreign-exchange research system. Its goal is to test whether a
selective EUR/USD strategy can produce positive expected value **after** spread, fees, slippage,
financing, uncertainty, and risk limits. It does not promise profit and it is not allowed to trade
live in this phase.

## Current checkpoint: Foundation 0.1

This repository currently contains only:

- immutable, versioned market, macro, signal, and risk contracts;
- UTC-only timestamp validation and point-in-time availability rules;
- a deterministic logical replay clock and event engine;
- canonical event and replay-chain hashes for auditability;
- tests for invalid prices, timestamp errors, duplicate events, unstable ordering, and risk increases;
- architecture decisions that explicitly prohibit broker/live-trading work at this stage.

There are no broker credentials, orders, strategies, predictive models, dashboards, or live-money
capabilities.

## The beginner explanation

Before KAIROS can learn anything, it needs a trustworthy way to answer three questions:

1. **What exactly did the system receive?** The contracts define valid records.
2. **When was that information actually available?** `available_time` prevents future information
   from silently entering a historical test.
3. **Will the same history always replay the same way?** The replay engine sorts events by a fixed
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
```

## One-command quality check

On systems with `make`:

```bash
make check
```

The quality gate requires at least 95% test coverage. A failed check blocks the next phase.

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
src/kairos/replay/     deterministic logical clock and replay engine
tests/                 invariant, ordering, hashing, and safety tests
scripts/               money-free local demonstrations
docs/adr/              architecture decisions and non-negotiable boundaries
```

## Next approved phase

Checkpoint 0.2 will add a raw append-only event store, JSONL/Parquet adapters, dataset manifests,
data-quality gates, and golden replay fixtures. It will still have no live trading and no model.

