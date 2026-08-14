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

## Checkpoint 0.4 — walk-forward framework and Foundation closure (complete)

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
  At that checkpoint the gate authorized later materialization but correctly left
  `performance_research_ready=false`.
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
- The final `dukascopy_research_readiness_attestation.v1` was created at
  `2026-08-14T19:16:21.514Z` from repository commit
  `d771e8d8da9bc6e230863bb2999fecc92725b755` and independently reviewed contract-valid and
  unchanged. Its file SHA-256 is
  `b37a1ae2bbfb3998e2b57ea4850c5175c9083ac9df89c35c02e688f6347ee4be`; its contract SHA-256 is
  `0706ea7b63de2667db0d897c8bc76c91505080bb18e76647a11f3d897975f53c`.
- `REGIME_COVERAGE_REVIEW_REQUIRED`, `SEALED_HOLDOUT_COMMITMENT_REQUIRED`, and
  `RESEARCH_READINESS_ATTESTATION_REQUIRED` are closed. `performance_research_ready=true` with
  `performance_research_blockers=[]`, strictly for
  `CANONICAL_PRE_HOLDOUT_PERFORMANCE_RESEARCH_ONLY`.
- The non-sensitive reviewed facts are preserved in the
  [final Foundation closure record](data-sources/dukascopy-foundation-closure-2026-08-14.md); the
  private attestation itself is not checked in.
- Foundation readiness establishes no predictive value, profitable strategy, or promotion right.
  `final_holdout_open_authorized`, `predictive_value_established`,
  `profitable_strategy_established`, `model_promotion_authorized`, `live_trading_authorized`,
  `broker_connectivity_authorized`, `execution_authorized`, and
  `capital_deployment_authorized` all remain `false`. Completed production gates must not be rerun.
- A design-only proposal for a future append-only research journal and evidence ledger is recorded
  separately. It does not authorize implementation, model fitting, holdout access, or Checkpoint
  0.5 work.

## KAIROS INTELLIGENCE & PERFORMANCE RESEARCH — PHASE 1 (design only; not implemented)

Foundation is closed. Its readiness decision permits a separately scoped research package using
only the canonical pre-holdout dataset. It does not establish an edge and does not authorize model
promotion, trading, execution, capital deployment, or access to any of the 52 final-holdout
partitions. Phase 1 must be specified and independently reviewed before implementation.

### Track A — Point-in-Time Information Architecture

- Define `event_time`, `available_time`, and `ingested_time` semantics for every source and record.
- Enforce strict causal availability, explicit source revision handling, and stable source
  identity/provenance. Licensing, staleness, latency, and missingness remain source contracts.

### Track B — Multi-Horizon Market State Engine

- Specify deterministic tick state plus causal second-, minute-, and hour-level aggregations.
- Define rolling causal windows for volatility, spread/liquidity/activity, trend/range, and regime
  context. Every state output requires reproducible lineage.

### Track C — Causal Feature Registry

- Require every feature to declare a feature ID and version, source dependencies, availability
  rule, lookback, transformation, missing-data rule, leakage tests, and lineage hash.
- A feature is inadmissible unless its exact inputs were available by the historical decision time.

### Track D — Benchmark Library

- Establish strong causal benchmarks before sophisticated models: no-change/persistence,
  historical-conditional, simple autoregressive/time-series, simple linear/logistic, and carefully
  specified momentum/reversion research baselines.
- Treat every benchmark as an unproven hypothesis; none is assumed to have an edge.

### Track E — Research Journal / Evidence Ledger

- Design append-only records for forecast ID, timestamps, available evidence, feature/model/dataset
  versions, regime, probabilities, uncertainty, horizon, supporting and contradicting evidence,
  later realized outcome, forecast error, calibration, experiment, promotion/rejection,
  postmortem, and drift.
- Keep private artifacts out of the ledger and bind approved metadata through deterministic hashes.

### Track F — Mistake Taxonomy

- Define future error attribution using at least `DIRECTION_ERROR`, `MAGNITUDE_ERROR`,
  `TIMING_ERROR`, `REGIME_ERROR`, `DATA_LATENCY_ERROR`, `SOURCE_ERROR`, `CALIBRATION_ERROR`,
  `EVENT_SHOCK`, `STRUCTURAL_BREAK`, `COST_UNDERESTIMATION`, and `INSUFFICIENT_EVIDENCE`.

### Track G — Source Reputation / External Intelligence

- Specify future point-in-time contracts for legitimate macro releases, central banks, rates and
  yields, economic calendars, news, cross-assets, commodities, risk sentiment, and positioning.
- Track source ID/version, licensing, reliability, event/available/ingestion times, revision policy,
  latency, health, and historical usefulness. No external source enters research without a lawful,
  causal, reproducible history.

### Track H — Champion / Challenger Research

- Keep a frozen champion and immutable parallel challengers on the same evidence and evaluation
  windows. Prohibit silent self-modification.
- Require explicit reviewed promotion gates supported by calibration and drift evidence.

### Track I — Robustness / Stress Laboratory

- Specify bootstrap tests, heavy-tailed simulations, spread and latency shocks, liquidity
  deterioration, volatility shocks, structural breaks, regime stress, and sensitivity analysis.
- Evaluate all candidates after realistic costs and uncertainty; adverse evidence remains durable.

### Track J — Live Paper Observation (future only)

- A later separately reviewed mode may observe future real-time inputs and journal forecasts for
  human-reviewed research only.
- It may not access a broker account, automate execution, move capital, or imply authorization to
  open the final holdout.

Phase 1 design must freeze its data, state, feature, benchmark, evaluation, cost, journal, and
promotion contracts before implementation. Any eventual final-holdout opening remains a separate,
irreversible, independently reviewed decision after the complete research specification and all
choices are frozen. Checkpoint 0.5 remains locked.

## Checkpoint 0.5 — paper-production services (locked)

- Signal, independent risk, and demo execution services.
- Idempotent order state machine and reconciliation.
- Monitoring, signed model release, rollback, and incident runbooks.
- Three to six months of forward evidence before any live-capital discussion.
