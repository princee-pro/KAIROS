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
- Synthetic verification is complete. Dukascopy permission is recorded, and two official JForex
  pilot acquisitions passed integrity, structure, quality, and repeatability checks on 2026-07-22.
  The modeled-availability adapter passes all four offline pilot scenarios. Performance research
  remains blocked until a separately validated multi-year history covers enough market regimes.
- The ADR-0008 partitioned exporter, batch validator, boundary reconciler, repeat comparator, and
  private evidence hashes are implemented. Compilation and the first one-week partitioned runtime
  batch passed on 2026-07-22, including byte identity with the earlier pilots. The second independent
  one-week batch and its revision comparison also pass with byte-identical partitions. Two
  independent controlled two-partition smokes pass with byte-identical partitions, 963,951 unchanged
  keyed rows, and one clean adjacent boundary per batch. The clean-host, native-NTFS storage,
  junction, byte-probe, and routed-smoke gates subsequently passed. The first 574-partition
  acquisition completed with 304,218,623 callbacks and all 573 boundaries checked. Raw validation
  failed on exactly one bounded malformed-quote interval. Two targeted repeats, including one after
  a JForex cache purge, reproduced the partition byte-for-byte. ADR-0009 keeps raw validation failed
  while allowing only an exact fingerprint-bound derived exclusion. Local adjudication passed and
  authorizes exclusion of exactly 5,536 callbacks. The ADR-0010 create-once lineage plan passed
  independent reconciliation: 522 eligible partitions match the frozen manifests and all 52
  holdout partitions stay sealed. The second 574-partition acquisition and independent raw
  validation are complete; it reproduced the same callbacks and exact registered anomaly. Its
  quarantine adjudication passed without changing either raw failure. The quarantine-aware
  574-partition revision comparison, physical materialization, regime coverage, and the sealed-
  holdout commitment remain blocked.

## Checkpoint 0.5 — paper-production services (locked)

- Signal, independent risk, and demo execution services.
- Idempotent order state machine and reconciliation.
- Monitoring, signed model release, rollback, and incident runbooks.
- Three to six months of forward evidence before any live-capital discussion.
