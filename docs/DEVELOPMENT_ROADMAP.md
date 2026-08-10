# KAIROS development roadmap

## Gate 0 — decisions and compliance

- Confirm the developer is researching with personal funds only.
- Confirm Rwanda legal/regulatory position and an eligible broker before any live connection.
- Keep data-source and license register.
- Define an independent risk owner and live-release authority.

## Checkpoint 0.1 — contracts and replay (complete)

- Strict versioned contracts.
- UTC and point-in-time invariants.
- Deterministic replay and audit chain.
- Minimum 95% test coverage.

## Checkpoint 0.2 — raw data, quality, and research console (complete)

- Append-only raw records with checksums.
- JSONL/Parquet research adapters.
- Dataset manifests and lineage.
- Staleness, gap, crossed-market, duplicate, and schema gates.
- Golden fixtures and replay-equality tests.
- Local synthetic-data research console with no execution connection.

## Checkpoint 0.3 — cost-aware simulator (complete)

- Side-correct bid/ask fills.
- Spread, slippage, commission, financing, rejection, and latency scenarios.
- No-trade, momentum, mean-reversion, and breakout baselines.
- Risk sizing and hard loss-state simulation.

## Checkpoint 0.4 — walk-forward framework (complete; evidence blocked)

- Executable labels and purged overlapping observations.
- Nested tuning and untouched final holdout.
- Trial registry, calibration, adverse costs, and regime reporting.
- Stop the project if no robust after-cost edge exists.
- Synthetic verification is complete. Dukascopy permission is recorded, and the official JForex
  acquisition path is validated.
- Two independent 574-partition acquisitions completed with 304,218,623 callbacks each and all 573
  adjacent boundaries checked. Strict raw validation correctly leaves both batches failed on the
  same independently reproduced provider anomaly.
- ADR-0009 authorizes only the exact fingerprint-bound exclusion of 5,536 callbacks in a separately
  manifested derived dataset. Both raw acquisitions and all evidence remain immutable.
- ADR-0010 freezes 522 eligible pre-holdout partitions and excludes all 52 sealed-holdout
  partitions. No holdout tick payload may be read for research or materialization.
- The quarantine-aware comparison passed on 2026-08-04: 574/574 partitions are byte-identical, with
  zero revisions, sequence mismatches, or findings.
- ADR-0011 binds canonical-source selection to the already frozen lineage. The first acquisition is
  canonical only because the lineage references it; the second remains byte-identical corroborating
  evidence.
- The unchanged create-once canonical-source decision passed read-only verification on 2026-08-08
  at repository commit `4ce673c8b76d4a4f2dd9bd588b3976f959ef7d1a`. Its SHA-256 is
  `69e4c814e54472a679f55f483fac4f59c72a517c679d42de192437b601613863`, its serialization is
  `LEGACY_WINDOWS_CRLF_EQUIVALENT`, and all 574 source partitions remain `BYTE_IDENTICAL`.
  Materialization is authorized, but `performance_research_ready=false`.
- All five production paths are approved. ADR-0013 makes production materialization a guarded
  same-process operation: it reruns the complete preflight, rechecks immediately before staging,
  consumes only verified resolved inputs, and atomically refuses to replace a concurrent target.
- Remaining gates are the repository-pinned read-only materialization preflight, create-once
  derived materialization and independent validation, regime-coverage review, and sealed-holdout
  commitment. Raw evidence remains immutable, all 52 holdout partitions remain
  `DO_NOT_READ_OR_MATERIALIZE`, and performance research stays blocked until every applicable gate
  passes.

## Checkpoint 0.5 — paper-production services (locked)

- Signal, independent risk, and demo execution services.
- Idempotent order state machine and reconciliation.
- Monitoring, signed model release, rollback, and incident runbooks.
- Three to six months of forward evidence before any live-capital discussion.
