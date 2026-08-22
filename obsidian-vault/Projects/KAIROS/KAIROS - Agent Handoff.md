---
type: agent-handoff
project: KAIROS
as_of: 2026-08-22
priority: critical
tags: [kairos, handoff, codex, chatgpt]
---
# KAIROS — Agent Handoff

## Read this before doing anything

You are joining an existing evidence-sensitive research project. Do not infer permission from technical capability. KAIROS intentionally separates what is possible from what is authorized.

### Current repository context at vault-seed time

- Repo: `princee-pro/KAIROS`
- Main active research branch: `agent/multiyear-jforex-acquisition`
- Draft PR: #2, **Complete Foundation and freeze Phase 1A causal research policy**
- PR head recorded when this vault was seeded: `465656c8a852cb2464063fb959bdf0aed5a4f546`
- Foundation 0.4: complete
- Phase 1A causal research specification: frozen
- Next possible package: Phase 1B contract and engine implementation, initially fixture-only and separately reviewed

## Mandatory first reads

In this vault:

1. [[KAIROS - Current State]]
2. [[KAIROS - Timeline]]
3. [[KAIROS - Architecture and Principles]]
4. [[KAIROS - Decisions and ADR Map]]
5. [[KAIROS - Bugs Incidents and Recoveries]]
6. [[../../System/AI Operating Rules]]

In the code repository:

1. `AGENTS.md`
2. `README.md`
3. `docs/DEVELOPMENT_ROADMAP.md`
4. `docs/NEXT_CODEX_PROMPT.md`
5. ADR-0009 through ADR-0017
6. `docs/PHASE_1A_CAUSAL_RESEARCH_SPECIFICATION.md`
7. `policies/kairos-phase-1a-specification-manifest-v1.json`
8. `docs/data-sources/dukascopy-foundation-closure-2026-08-14.md`
9. Relevant acquisition/materialization/validation/regime/holdout/readiness records

Then inspect the exact branch, commit, diff, PR, CI, and local working-tree state. Never assume this snapshot is still current.

## Hard boundaries

The following remain false unless newer explicit repository evidence says otherwise:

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

The 52 final-holdout partitions remain sealed. Do not open, resolve, enumerate, stat, hash, sample, chart, decompress, derive from, train on, tune on, or evaluate on them.

Do not rerun completed create-once production gates merely for reassurance. Do not mutate or replace immutable raw/derived evidence.

## Foundation facts to preserve

- Canonical run: `a050ef31-1133-4afe-b833-aecfc0cb6a1a`
- Corroborating run: `ea2f9510-7f20-4c6a-b3f7-c5c04c499685`
- Authorized quarantine: exactly `5,536` callbacks
- Eligible materialized pre-holdout partitions: `522`
- Materialized callbacks: `280,870,803`
- Final-holdout partitions: `52`, indices `522..573`
- Readiness scope: `CANONICAL_PRE_HOLDOUT_PERFORMANCE_RESEARCH_ONLY`

Preserve these regime warnings exactly and in order:

1. `KNOWN_QUARANTINE_DAYS_EXCLUDED_FROM_CLASSIFICATION_AND_CAUSAL_HISTORY:2024-10-09,2024-10-10`
2. `MISSING_WEEKDAY_BUCKETS:2`

## Phase 1A identity

- Specification: `kairos_phase_1a_causal_research_specification.v1`
- Semantic contract SHA-256: `20c61e8e526a64aa84c93987aadb6180674ab1587ae3c928c679b87b2e009855`
- Manifest-file SHA-256: `3ad00fc5ef2755f96783e5bf55aeacc7ee7e4d2f292db18840ec9e92a145d215`
- Normative-document SHA-256: `f232b716f9c27e13efa4c44393256e8de3627eabf5cfc0ebca95a03ab074f8c2`

Do not edit V1 scientific rules after observing results. Any semantic change requires a new specification version and rationale/ADR.

## What Phase 1B is supposed to do

Subject to separate authorization, Phase 1B should implement the frozen machinery using synthetic/fixture data first:

- four distinct clocks and point-in-time availability rules;
- regular five-minute decision observations;
- horizons PT5M, PT1H, PT4H, PT24H;
- future-mid-return labels;
- deterministic reusable state;
- causal feature registry;
- mandatory predictive/economic benchmarks;
- frozen metric, cost, fold, purge, and embargo rules;
- append-only Evidence Ledger;
- mistake taxonomy;
- champion/challenger governance;
- fixed Stress Laboratory;
- explicit `FORECAST | ABSTAIN` behavior;
- complete leakage and identity test plan.

Before any production fit, freeze and independently review `phase_1b_experiment_plan.v1` with a finite candidate/hyperparameter universe, seeds, feature versions, environment lock, implementation hashes, complexity order, and experiment budget.

## Known historical traps

- Repeated CI failures were once caused by formatting and mypy issues.
- A coverage-gate defect allowed `94.97%` to pass a `95%` target; never weaken fail-closed CI.
- The raw Dukascopy anomaly must remain visible; quarantine does not make raw evidence “clean.”
- Do not conflate causal regime state with older synthetic LOW/NORMAL/HIGH regime notions.
- Do not reuse legacy cost-conditioned BUY/HOLD/SELL labels where Phase 1A requires cost-independent future-mid labels.
- Do not alias modeled availability/received time to factual ingestion.

## Required end-of-session handoff

Before ending meaningful work:

1. Update [[KAIROS - Current State]] if state changed.
2. Add a dated entry to [[KAIROS - Timeline]] for major milestones.
3. Add incidents/lessons to [[KAIROS - Bugs Incidents and Recoveries]] if anything failed unexpectedly.
4. Add any new architectural decision to [[KAIROS - Decisions and ADR Map]] only after the repository ADR exists.
5. Record the exact branch, commit, PR, CI result, tests, unresolved blockers, and next safest action.
6. Never write a success claim that is stronger than the underlying evidence.

## Recovery principle

If all chat history is lost, this note plus the repository's Git/ADR history should be sufficient to restart safely. If something important is missing, recover it from authoritative commits, reports, CI, exported chats, or human confirmation rather than inventing the missing history.