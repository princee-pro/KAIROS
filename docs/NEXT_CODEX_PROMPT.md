# Prompt for the next Codex session

Continue from the exact current KAIROS repository state. Read `AGENTS.md`, `README.md`, the roadmap,
ADR-0009 through ADR-0016, the
[final Foundation closure record](data-sources/dukascopy-foundation-closure-2026-08-14.md), and the
tracked acquisition, materialization, validation, regime, holdout-commitment, and
readiness-attestation records before changing anything. Preserve every immutable raw and derived
artifact and the private-data boundary; the private attestation JSON is not a repository input.

Foundation is complete. The reviewed final state is:

```text
REGIME_COVERAGE_REVIEW_REQUIRED = CLOSED
SEALED_HOLDOUT_COMMITMENT_REQUIRED = CLOSED
RESEARCH_READINESS_ATTESTATION_REQUIRED = CLOSED
performance_research_ready = true
performance_research_blockers = []
readiness_scope = CANONICAL_PRE_HOLDOUT_PERFORMANCE_RESEARCH_ONLY
```

The final `dukascopy_research_readiness_attestation.v1` was created at
`2026-08-14T19:16:21.514Z` from repository commit
`d771e8d8da9bc6e230863bb2999fecc92725b755` and independently reviewed contract-valid and
unchanged. Its file SHA-256 is
`b37a1ae2bbfb3998e2b57ea4850c5175c9083ac9df89c35c02e688f6347ee4be`; its contract SHA-256 is
`0706ea7b63de2667db0d897c8bc76c91505080bb18e76647a11f3d897975f53c`.

The canonical source remains run `a050ef31-1133-4afe-b833-aecfc0cb6a1a`; run
`ea2f9510-7f20-4c6a-b3f7-c5c04c499685` remains immutable byte-identical corroboration. The exact
registered 5,536-row exclusion remains the only authorized source transformation. Both strict raw
acquisitions remain failed and immutable.

Production materialization passed at repository commit
`fa4f7b3e79ea9833bd2429cfa08acb9f3f364ed5` for 522 eligible pre-holdout partitions and
280,870,803 callbacks. Independent validation passed with exactly 5,536 quarantined rows,
`findings=[]`, `raw_evidence_read=false`, and `holdout_payload_read=false`. Its report SHA-256 is
`ebf217d4a6d5154022a5e5b7616c6f2de9887121a4dc85dd402d728ce7cc13aa`.

The ADR-0014 regime report passed at repository commit
`a6bb2cb45b2ce3f631652d599b46ad04a86341c7` with 3,128 daily observations,
`underrepresented_regimes=[]`, `findings=[]`, and report SHA-256
`c61e9efa3842cbc72b22f5f31864733353a61e75adfcb75971f69c4b5d975a16`. Preserve its warnings
exactly and in order:

1. `KNOWN_QUARANTINE_DAYS_EXCLUDED_FROM_CLASSIFICATION_AND_CAUSAL_HISTORY:2024-10-09,2024-10-10`
2. `MISSING_WEEKDAY_BUCKETS:2`

The ADR-0015 commitment was created at `2026-08-11T12:59:52.421Z` and independently verified
unchanged. It remains `SEALED`, binds exactly indices 522 through 573 over
`[2025-01-06T00:00:00+00:00, 2026-01-05T00:00:00+00:00)`, and records
`holdout_payload_read=false`. Its file SHA-256 is
`16229b6e423ce0bef374d0ff41a1b25e44db1d7bceb969bf7ee26990d7e247e0`; its contract SHA-256 is
`361c74f01e5577f0851b94b4d1882c05446960c068d87c8b7ede12595ad81b85`. All 52 final-holdout
partitions remain `DO_NOT_READ_OR_MATERIALIZE`.

Do not rerun the readiness attestation or any acquisition, JForex exporter, completed production
preflight, materializer, validator, regime review, holdout seal, or holdout verifier. Do not
replace, repair, delete, or mutate any create-once output. Do not open, resolve, enumerate, stat,
hash, sample, inspect, chart, decompress, derive from, train on, tune on, or evaluate on a
final-holdout payload.

Readiness is narrow. The following remain `false`:

```text
final_holdout_open_authorized = false
predictive_value_established = false
profitable_strategy_established = false
model_promotion_authorized = false
live_trading_authorized = false
broker_connectivity_authorized = false
execution_authorized = false
capital_deployment_authorized = false
```

The next work package is **KAIROS INTELLIGENCE & PERFORMANCE RESEARCH — PHASE 1**. Begin with
reviewed specifications and architecture only; do not implement the phase, fit or tune a model,
claim an edge, promote a candidate, connect a broker, or add execution. Reconcile the design across
these tracks:

- **A — Point-in-Time Information Architecture:** `event_time`, `available_time`, `ingested_time`,
  causal availability, revisions, and source identity/provenance.
- **B — Multi-Horizon Market State Engine:** tick plus second/minute/hour state, causal rolling
  windows, volatility, spread/liquidity/activity, trend/range, regimes, and deterministic lineage.
- **C — Causal Feature Registry:** feature ID/version, source dependencies, availability rule,
  lookback, transformation, missing-data rule, leakage tests, and lineage hash.
- **D — Benchmark Library:** persistence, historical-conditional, simple time-series,
  linear/logistic, and carefully specified momentum/reversion baselines, with no presumed edge.
- **E — Research Journal / Evidence Ledger:** append-only forecasts, evidence, versions, regime,
  probabilities, uncertainty, horizon, later outcomes, errors, calibration, experiments,
  promotion/rejection, postmortems, and drift.
- **F — Mistake Taxonomy:** direction, magnitude, timing, regime, latency, source, calibration,
  event-shock, structural-break, cost-underestimation, and insufficient-evidence errors.
- **G — Source Reputation / External Intelligence:** future legitimate macro, central-bank, rates,
  calendar, news, cross-asset, commodity, risk-sentiment, and positioning sources with licensing,
  causal times, revisions, latency, health, reliability, and usefulness contracts.
- **H — Champion / Challenger Research:** frozen champion, parallel immutable challengers, identical
  evidence/windows, explicit promotion gates, calibration, drift, and no silent modification.
- **I — Robustness / Stress Laboratory:** bootstrap, heavy tails, spread/latency/liquidity/volatility
  shocks, structural breaks, regime stress, and sensitivity analysis.
- **J — Live Paper Observation (future only):** human-reviewed observation and journaled forecasts
  only; no broker account, automated execution, capital movement, or implied holdout opening.

Define dependencies, contracts, acceptance tests, independent-review points, and a staged
implementation order for those tracks. Preserve point-in-time causality and require realistic costs
and uncertainty. Any future implementation must be a separate reviewed work package with strict
typing, at least 95% branch coverage, lint, tests, package build, and frontend checks.

The final holdout can be opened only by a later, separately reviewed irreversible decision after
the complete research specification and every data, feature, model, evaluation, cost, and policy
choice is frozen. Checkpoint 0.5 remains locked.
