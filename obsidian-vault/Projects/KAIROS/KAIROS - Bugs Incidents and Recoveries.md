---
type: incident-log
project: KAIROS
updated: 2026-08-22
tags: [kairos, bugs, incidents, lessons]
---
# KAIROS — Bugs, Incidents and Recoveries

The purpose of this page is not to make the project look clean. It is to preserve the hard parts so future agents do not repeat them.

## CI failure cluster — 2026-08-05

### What happened

The `agent/multiyear-jforex-acquisition` branch and draft PR #2 experienced repeated fast GitHub Actions failures across multiple commits.

Reconstructed causes include:

- repeated Ruff formatting failures;
- a strict mypy failure;
- a separate fail-open coverage defect where `94.97%` could pass even though the required threshold was `95%`.

### Why it mattered

A research system that claims fail-closed evidence gates cannot tolerate a quality gate that accidentally passes below threshold. The CI infrastructure itself became part of the research-integrity surface.

### Recovery

The quality gate was hardened and ADR-0012 formalized the fail-closed expectation. Subsequent branch and PR runs returned green at later checkpoints.

### Lesson

Do not treat CI plumbing as “just DevOps.” If CI decides whether evidence is admissible, CI behavior is part of scientific governance.

---

## Reproduced Dukascopy source anomaly

### What happened

Strict validation of both independent 574-partition raw acquisitions failed on the same provider anomaly around 2024-10-09/10.

### Tempting but rejected response

A conventional pipeline might silently delete, repair, interpolate, or rewrite the bad rows and then call the source clean.

### KAIROS response

- Preserve both raw acquisitions unchanged and failed.
- Independently reproduce the anomaly.
- Freeze a fingerprint-bound authorization for exactly `5,536` affected callbacks.
- Allow only a separately manifested derived research dataset to exclude those rows.
- Preserve quarantine days in later regime logic with explicit warnings.

### Lesson

Derived admissibility does not retroactively make raw evidence valid.

---

## Guarded materialization risk

### Problem

Even with a correct preflight, a production materializer could become unsafe if inputs or destination identity changed between checking and writing, especially on Windows paths/reparse points or concurrent publication.

### Recovery/design response

ADR-0013 requires same-process guard reruns, frozen materialization pins, native-handle/reparse and identity checks, immediate pre-staging rechecks, and create-once atomic publication. Only the authorized 522 pre-holdout partitions can be processed; the 52 final-holdout partitions remain sealed.

### Lesson

A safe plan and a safe execution path are different things. Security/integrity checks must be carried into the writer, not merely documented before it.

---

## Holdout contamination risk

### Problem

A final holdout can be leaked without “training on it.” Merely listing, hashing, plotting, resolving paths, or repeatedly evaluating can influence research decisions.

### Response

KAIROS treats the final holdout as sealed evidence. ADR-0015 creates a metadata-only commitment and prohibits payload reads. Phase 1A further prevents final-holdout data from appearing in APIs, folds, diagnostics, or paths.

### Lesson

Holdout protection must cover researcher behavior and tooling, not only model-fit code.

---

## Synthetic walk-forward produced losing folds

### What happened

The early synthetic walk-forward proof intentionally produced losing folds after costs.

### Why this was a success

The framework reported failure rather than manufacturing an edge. That validated that KAIROS could represent “no evidence of profitability” honestly.

### Lesson

A research engine that cannot conclude “stop” is not trustworthy.

---

## Future incident-entry template

For every meaningful incident, record:

- Date/time
- Branch/commit
- Symptom
- Expected behavior
- Root cause or current hypothesis
- Evidence inspected
- Fix attempted
- Tests/CI results
- What was explicitly *not* changed
- Regression prevention
- Lesson
- Link to commit/PR/ADR/report

## Related

- [[KAIROS - Timeline]]
- [[KAIROS - Decisions and ADR Map]]
- [[KAIROS - Agent Handoff]]