---
type: architecture
project: KAIROS
updated: 2026-08-22
tags: [kairos, architecture, principles]
---
# KAIROS — Architecture and Principles

## System intent

KAIROS is designed as an evidence-gated research system rather than a trading bot. Its architecture is intentionally layered so invalid data, causal leakage, optimistic execution assumptions, repeated holdout inspection, or governance shortcuts are blocked before they can create a convincing but false result.

## Architectural layers

### 1. Contracts and clocks

Versioned contracts define valid events, market records, signals, and risk messages. Time is UTC and point-in-time availability is explicit. Phase 1A distinguishes `event_time`, `available_time`, factual `ingested_time`, and contextual `decision_time`.

### 2. Immutable evidence and lineage

Raw evidence is append-only/immutable. Canonical JSONL/Parquet adapters, manifests, checksums, hash chains, and frozen source decisions make silent dataset mutation detectable.

### 3. Deterministic replay

Historical events replay in a deterministic order. Identical evidence and configuration should produce the same replay/audit identity.

### 4. Data-quality gates

Fail-closed checks cover stale/future data, gaps, duplicates, crossed markets, source ordering, conflicting feeds, schema violations, and provider anomalies. A failed raw source remains failed even if a narrowly authorized derived quarantine exists.

### 5. Guarded materialization

ADR-0013 prevents the derived research dataset from being produced through a loose copy script. Read-only preflight and same-process guards verify frozen inputs, destination safety, identity, and create-once publication before data is materialized.

### 6. Holdout isolation

The final holdout is not simply “unused in training.” It is structurally sealed and explicitly protected from opening, resolving, statting, hashing, sampling, charting, deriving, training, tuning, or evaluation until a future irreversible authorization.

### 7. Causal market state and features

Phase 1A freezes reusable deterministic state at tick, PT1S, PT1M, PT5M, PT1H, and completed UTC day resolutions. Features must enter through a registry with explicit dependency, lookback, timing, missingness, lineage, implementation identity, and leakage tests.

### 8. Benchmarks before sophistication

KAIROS requires strong simple benchmarks before complex models receive credit: zero-change, persistence, unconditional and conditional causal baselines, AR(1), Ridge, logistic direction, plus economic no-trade/momentum/mean-reversion controls.

### 9. Realistic simulation

The simulator uses executable bid/ask logic and explicit spread, slippage, commission, financing, latency, rejection, gap, position, and loss-state rules. Costs are not retroactively reduced because results are disappointing.

### 10. Walk-forward evaluation

Chronological expanding folds, purge based on actual outcome availability, embargo, train-only preprocessing, nested selection, and a one-shot pre-holdout validation are used to resist leakage and repeated testing.

### 11. Evidence Ledger and governance

The planned evidence ledger is append-only and hash chained. Forecasts and outcomes are separated. Failures remain immutable. Champion status is distinct from a current pointer, and promotion requires comparability, paired statistical evidence, multiple-comparison control, mandatory stress/cost evidence, human approval, and rollback.

### 12. Abstention is explicit

Every scheduled decision grid instant emits either `FORECAST` or `ABSTAIN`. Abstention is scored in the full population using frozen rules rather than allowing a model to hide difficult cases after seeing outcomes.

## Non-negotiable principles

1. **Evidence before models.**
2. **Point-in-time causality before apparent accuracy.**
3. **Raw failures remain visible.**
4. **No silent data repair.**
5. **Create-once evidence is not casually regenerated.**
6. **The holdout is a governance object, not merely a dataframe split.**
7. **Costs and risks are part of the research question.**
8. **Simple benchmarks must be beaten honestly.**
9. **CI must fail closed.**
10. **No live trading, broker connectivity, execution, or capital deployment without explicit future authorization.**

## Related

- [[KAIROS - Current State]]
- [[KAIROS - Decisions and ADR Map]]
- [[KAIROS - Bugs Incidents and Recoveries]]