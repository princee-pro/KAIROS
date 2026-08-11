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
  That gate authorized later materialization but left `performance_research_ready=false`.
- All five ADR-0013 materialization paths were approved. ADR-0013 makes production materialization a guarded
  same-process operation: it reruns the complete preflight, rechecks immediately before staging,
  consumes only verified resolved inputs, and atomically refuses to replace a concurrent target.
- The post-materialization handoff received on 2026-08-11 records production materialization
  `PASS` at repository commit `fa4f7b3e79ea9833bd2429cfa08acb9f3f364ed5`: 522 derived
  partitions, 280,870,803 callbacks, and the exact approved 5,536-row exclusion. Independent
  validation passed for the same 522 partitions and callback count with `findings=[]`,
  `raw_evidence_read=false`, and `holdout_payload_read=false`.
- Raw evidence remains immutable and all 52 holdout partitions remain
  `DO_NOT_READ_OR_MATERIALIZE`. `performance_research_ready=false` now has exactly two blockers:
  `REGIME_COVERAGE_REVIEW_REQUIRED` and `SEALED_HOLDOUT_COMMITMENT_REQUIRED`.
- ADR-0014 implements the frozen causal regime-coverage policy and create-once report gate. The
  exact two quarantine-affected UTC dates receive neither classification nor rolling-history
  credit, and the gate structurally excludes the final holdout. The production review has not run.
- ADR-0015 implements the separate metadata-only SEALED commitment and read-only digest verifier.
  It commits to exactly source partitions 522-573 without opening, resolving, statting or hashing
  their tick payloads. The production commitment has not been created.
- Gate implementation does not close either blocker. The next step is separate human review of the
  final commit, policy, proposed paths, exact commands, UTC seal timestamp and operating host.
- A design-only proposal for a future append-only research journal and evidence ledger is recorded
  separately. It does not authorize implementation, model fitting, holdout access, or Checkpoint
  0.5 work.

## Checkpoint 0.5 — paper-production services (locked)

- Signal, independent risk, and demo execution services.
- Idempotent order state machine and reconciliation.
- Monitoring, signed model release, rollback, and incident runbooks.
- Three to six months of forward evidence before any live-capital discussion.
