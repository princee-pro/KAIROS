# Prompt for the next Codex session

Continue from the exact current KAIROS repository state. Read `AGENTS.md`, `README.md`, the roadmap,
ADR-0009 through ADR-0017, the
[frozen Phase 1A specification](PHASE_1A_CAUSAL_RESEARCH_SPECIFICATION.md), its
[tracked manifest](../policies/kairos-phase-1a-specification-manifest-v1.json), the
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

Phase 1A is complete. `kairos_phase_1a_causal_research_specification.v1` is `FROZEN`; its semantic
contract SHA-256 is `20c61e8e526a64aa84c93987aadb6180674ab1587ae3c928c679b87b2e009855`,
its manifest-file SHA-256 is
`3ad00fc5ef2755f96783e5bf55aeacc7ee7e4d2f292db18840ec9e92a145d215`, and its normative-document
SHA-256 is `f232b716f9c27e13efa4c44393256e8de3627eabf5cfc0ebca95a03ab074f8c2`.
Do not edit V1 research rules after results; a normative change requires V2 and a new ADR.

The next possible package is **Phase 1B contract and engine implementation**, but it requires a
separate reviewed authorization. Keep it fixture-only initially. Implement the frozen clocks,
five-minute decision observations, four elapsed horizons, future-mid labels, reusable state,
feature registry, mandatory benchmarks, metric/cost/fold policies, Evidence Ledger, taxonomy,
research champion governance, Stress Laboratory, and explicit abstention exactly as specified.
Do not silently reuse the legacy cost-conditioned BUY/HOLD/SELL label, alias modeled
`received_time` to factual ingestion, or conflate synthetic LOW/NORMAL/HIGH regime with the causal
five-dimensional daily regime.

Before any production fit or comparison, create and independently review a finite
`phase_1b_experiment_plan.v1` binding exact admissible feature versions, candidate families and
hyperparameter grids, seeds, dependency/environment lock, implementation hashes, complexity order,
and experiment budget. Production data access and fitting require another explicit authorization.
The 2024–2025 PRE_HOLDOUT_VALIDATION role is one-shot confirmation only and cannot tune anything.

Do not connect an external or live source, calculate strategy profitability in an implementation
package, claim an edge, promote a candidate, connect a broker, add execution, or move capital. Run
strict typing, at least 95% branch coverage, lint, tests, package build, and frontend checks. The
final holdout can be opened only by a later, separately reviewed irreversible decision after every
data, feature, model, evaluation, cost, and policy choice is frozen. Checkpoint 0.5 remains locked.
