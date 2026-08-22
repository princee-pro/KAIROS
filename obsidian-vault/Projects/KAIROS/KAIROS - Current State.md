---
type: project-state
project: KAIROS
as_of: 2026-08-22
source: repository-and-chat-reconstruction
tags: [kairos, status, checkpoint]
---
# KAIROS — Current State

> Snapshot date: **2026-08-22**. Repository facts should be revalidated against GitHub before acting.

## Executive state

KAIROS has completed Foundation 0.4 and frozen its Phase 1A causal research specification. Draft PR #2 is open and mergeable on `agent/multiyear-jforex-acquisition`, with head commit `465656c8a852cb2464063fb959bdf0aed5a4f546` at the time this note was seeded.

The project is **not** a live-trading system. It currently authorizes only a narrowly defined pre-holdout research scope.

## Foundation gates

```text
REGIME_COVERAGE_REVIEW_REQUIRED = CLOSED
SEALED_HOLDOUT_COMMITMENT_REQUIRED = CLOSED
RESEARCH_READINESS_ATTESTATION_REQUIRED = CLOSED
performance_research_ready = true
performance_research_blockers = []
readiness_scope = CANONICAL_PRE_HOLDOUT_PERFORMANCE_RESEARCH_ONLY
```

## What remains explicitly false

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

These are not wording details. They are hard governance boundaries.

## Canonical Dukascopy foundation

- Canonical source run: `a050ef31-1133-4afe-b833-aecfc0cb6a1a`.
- Corroborating second run: `ea2f9510-7f20-4c6a-b3f7-c5c04c499685`.
- Both raw runs remain immutable and strictly failed on the same independently reproduced provider anomaly.
- Exactly `5,536` rows/callbacks are excluded by the sole fingerprint-bound authorized quarantine.
- Production materialization passed for `522` eligible pre-holdout partitions and `280,870,803` callbacks.
- Independent validation passed with `findings=[]`, `raw_evidence_read=false`, and `holdout_payload_read=false`.
- Final holdout contains `52` partitions, indices `522..573`, and remains `SEALED` / `DO_NOT_READ_OR_MATERIALIZE`.

## Regime and readiness evidence

- ADR-0014 regime review: `3,128` daily observations, `underrepresented_regimes=[]`, `findings=[]`.
- Preserved warnings:
  1. `KNOWN_QUARANTINE_DAYS_EXCLUDED_FROM_CLASSIFICATION_AND_CAUSAL_HISTORY:2024-10-09,2024-10-10`
  2. `MISSING_WEEKDAY_BUCKETS:2`
- ADR-0015 holdout commitment created `2026-08-11T12:59:52.421Z`, remains SEALED.
- ADR-0016 research-readiness attestation created `2026-08-14T19:16:21.514Z` and independently reviewed unchanged.

## Phase 1A

Phase 1A is complete. `kairos_phase_1a_causal_research_specification.v1` is frozen. It defines the causal clocks, decision grid, four horizons, future-mid label family, reusable market state, feature registry, benchmark library, cost policy, walk-forward evaluation, evidence ledger, mistake taxonomy, champion/challenger governance, stress laboratory, and abstention rules.

Any semantic change requires a new version and explicit rationale/ADR. V1 must not be edited after results.

## Next possible work

The next possible package is **Phase 1B — contract and engine implementation**. The roadmap currently says this package is locked pending separate review. Its intended first stage is fixture-only implementation of the frozen contracts and deterministic machinery, without connecting external sources or reading production payloads.

Before any production fit, KAIROS requires a separately frozen and independently reviewed `phase_1b_experiment_plan.v1` that binds candidate families, hyperparameter grids, feature versions, seeds, environment/dependency lock, implementation hashes, complexity order, and experiment budget.

## Quality posture

At the Phase 1A checkpoint, the repository recorded strict quality checks including Ruff, strict mypy, package/frontend builds, and a full Python test suite with at least 95% branch coverage. The exact CI state must always be rechecked before new work.

## Never rerun completed production gates casually

Do not rerun the completed acquisition, JForex exporter, production materialization, validation, regime review, holdout sealing, holdout verification, or readiness attestation simply to “see if it still works.” These create-once/evidence-bearing actions are part of the frozen history.

## Related

- [[KAIROS - Timeline]]
- [[KAIROS - Decisions and ADR Map]]
- [[KAIROS - Bugs Incidents and Recoveries]]
- [[KAIROS - Agent Handoff]]