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

## Checkpoint 0.4 — walk-forward framework (complete; final attestation pending)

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
  `DO_NOT_READ_OR_MATERIALIZE`.
- The separately reviewed ADR-0014 production report passed at repository commit
  `a6bb2cb45b2ce3f631652d599b46ad04a86341c7`: 3,128 daily observations,
  `underrepresented_regimes=[]`, `findings=[]`, and report SHA-256
  `c61e9efa3842cbc72b22f5f31864733353a61e75adfcb75971f69c4b5d975a16`. Its warnings
  remain exactly
  `KNOWN_QUARANTINE_DAYS_EXCLUDED_FROM_CLASSIFICATION_AND_CAUSAL_HISTORY:2024-10-09,2024-10-10`
  and `MISSING_WEEKDAY_BUCKETS:2`.
- The ADR-0015 commitment was created at `2026-08-11T12:59:52.421Z` and independently verified
  unchanged. It remains `SEALED`, binds exactly indices 522-573, records
  `holdout_payload_read=false`, and has file SHA-256
  `16229b6e423ce0bef374d0ff41a1b25e44db1d7bceb969bf7ee26990d7e247e0`.
- `REGIME_COVERAGE_REVIEW_REQUIRED` and `SEALED_HOLDOUT_COMMITMENT_REQUIRED` are closed. ADR-0016
  implements the metadata-only final reconciliation, but the real create-once attestation has not
  been created. `performance_research_ready=false` therefore retains only
  `RESEARCH_READINESS_ATTESTATION_REQUIRED`.
- The next operational decision is limited to separate review of the final ADR-0016 commit, frozen
  pins, read-only preflight, exact writer command, proposed destination, approved Windows host, and
  explicit UTC attestation time. No completed production gate may be rerun.
- A design-only proposal for a future append-only research journal and evidence ledger is recorded
  separately. It does not authorize implementation, model fitting, holdout access, or Checkpoint
  0.5 work.

## Next intelligence and PRE-HOLDOUT research phase (design only; locked)

- Entry requires a separately reviewed, create-once final readiness attestation. Passing authorizes
  only the canonical PRE-HOLDOUT dataset and never opens the sealed final holdout.
- Define a point-in-time market-intelligence layer and multi-source real-time ingestion architecture
  for market, news, macro, rates, and cross-asset evidence, with source-specific availability,
  staleness, provenance, revision, and licensing contracts.
- Build a versioned causal feature registry binding every feature to source IDs, availability
  cutoffs, lookback, missingness behavior, code and configuration hashes, and leakage tests.
- Add an append-only prediction and forecast journal, later realized-outcome reconciliation, and
  explicit error attribution using calibration, drift, and regime-aware evaluation.
- Extend the append-only Evidence Ledger and experiment registry so datasets, folds, costs, seeds,
  candidates, failures, promotions, and rejections remain reproducible and tamper-evident.
- Compare immutable champion and challenger versions under identical frozen policies. Every change
  is a new experiment with reviewed promotion gates. Individual errors or drift may trigger review
  but never silent self-modification or automatic promotion.
- Integrate evidence, forecasts, outcomes, attribution, calibration, drift, and regime diagnostics
  into the research console.
- Permit only separately reviewed live paper observation. Do not add brokerage credentials,
  account access, automated order submission, execution, or capital deployment.
- Freeze all data, feature, model, and policy choices before any future, separately authorized and
  irreversible final-holdout opening. Checkpoint 0.5 remains locked.

## Checkpoint 0.5 — paper-production services (locked)

- Signal, independent risk, and demo execution services.
- Idempotent order state machine and reconciliation.
- Monitoring, signed model release, rollback, and incident runbooks.
- Three to six months of forward evidence before any live-capital discussion.
