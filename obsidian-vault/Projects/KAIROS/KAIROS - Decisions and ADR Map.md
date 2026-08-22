---
type: decision-map
project: KAIROS
updated: 2026-08-22
tags: [kairos, adr, decisions]
---
# KAIROS — Decisions and ADR Map

This page is a navigation layer. The ADR files themselves remain authoritative.

## Decision chain

### ADR-0007 — Modeled historical quote availability

Historical research must represent when data would actually have been available, not merely when an event occurred. This is foundational to leakage resistance.

### ADR-0008 — Partitioned JForex acquisition

Dukascopy historical data acquisition is partitioned, immutable, boundary-checked, and reproducible rather than downloaded as an opaque one-off file.

### ADR-0009 — Fingerprint-bound source anomaly quarantine

A reproduced provider anomaly may be excluded only through a narrowly fingerprint-bound rule. The raw evidence is not rewritten and does not become “passed.”

### ADR-0010 — Pre-holdout logical lineage freeze

The exact pre-holdout eligible universe is frozen before derived materialization. All final-holdout partitions are excluded from the derived research view.

### ADR-0011 — Byte-identical canonical source selection

When independent acquisitions are byte-identical, canonical source selection is bound to frozen lineage rather than chosen after results.

### ADR-0012 — Fail-closed CI quality gate

Quality gates must genuinely block work when format, typing, coverage, tests, or builds fail. This ADR is especially important because the project experienced a coverage-gate defect where `94.97%` could pass a `95%` requirement.

### ADR-0013 — Guarded canonical materialization

Materialization reruns the complete guard inside the production process, rechecks immutable state immediately before staging, validates destination identity/safety, and publishes create-once output atomically.

### ADR-0014 — Causal regime coverage gate

Regime coverage is reviewed using causal descriptive state, with the known quarantine days handled conservatively and warnings preserved as evidence.

### ADR-0015 — Metadata-only sealed holdout commitment

The final holdout is committed and verified using metadata-only mechanisms that do not read or fingerprint the tick payload itself.

### ADR-0016 — Final Dukascopy research-readiness attestation

A create-once metadata-only attestation reconciles the frozen Foundation evidence and authorizes only canonical pre-holdout performance research.

### ADR-0017 — Phase 1A causal research specification freeze

The scientific policy is frozen before predictive model comparison: clocks, observations, labels, states, features, benchmarks, metrics, costs, folds, evidence governance, stress tests, champion/challenger rules, and abstention are fixed in advance.

## Decision patterns worth preserving

### Pattern: narrow authorization

KAIROS repeatedly chooses the smallest authorization justified by evidence. Example: a quarantine can authorize a derived dataset without making raw acquisition valid; Foundation readiness can authorize pre-holdout research without establishing predictive value or live-trading readiness.

### Pattern: failure is evidence

Failed acquisitions, failed CI, rejected sources, warnings, and losing synthetic folds are retained rather than erased. The system is designed to learn from negative evidence.

### Pattern: freeze before seeing results

Material choices are frozen before model results whenever possible. This includes data lineage, costs, folds, labels, feature admissibility, stress roles, and future experiment budgets.

### Pattern: irreversible actions require explicit review

Opening the final holdout, connecting a broker, execution, model promotion, and capital deployment are not implied by earlier progress. They require separate future authorization.

## Repository locations

The canonical files are under `docs/adr/` and should be read directly before implementing any behavior governed by them.

## Related

- [[KAIROS - Architecture and Principles]]
- [[KAIROS - Current State]]
- [[KAIROS - Agent Handoff]]