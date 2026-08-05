# ADR 0012: Fail-closed CI quality gate

Date: 2026-08-05  
Status: Accepted

## Context

Nine consecutive KAIROS quality-gate runs failed while the multiyear JForex acquisition work was being integrated. The earlier failures were Ruff format-check failures in the new canonical-source code and tests. The latest failed run reached mypy and rejected an imprecise return type in the canonical-decision verifier.

The failed jobs exposed two recurring GitHub annotations:

1. `Process completed with exit code 1.`
2. A Node.js 20 deprecation warning for actions that GitHub was forcing to Node.js 24.

A later pull-request run also exposed a more important fail-open condition: pytest printed that the required 95% coverage floor was missed (94.97%) while the workflow job still completed successfully. A quality gate must not permit a coverage failure to be hidden by later test-runner output or exit-code behavior.

## Decision

The KAIROS quality gate is fail-closed:

- keep the existing 95% coverage requirement; never lower it to obtain a green build;
- run the workflow for pushes to `main` and `agent/multiyear-jforex-acquisition`, and for pull requests;
- keep frozen Python dependency installation with `uv sync --extra dev --frozen`;
- pin the CI uv version to the version verified in the failing-run investigation;
- use Node.js 24-native current major versions of the official checkout and Node setup actions, and a Node.js 24-capable setup-uv release;
- after pytest, run `coverage report --fail-under=95` as a separate command so the job cannot succeed if the coverage database is below the required floor;
- add fail-closed tests for malformed, missing, or invalid canonical-source evidence and exact serialization verification.

The existing type-safety correction in `dukascopy_canonical.py` is retained. No validation rule, raw-data rule, quarantine rule, or holdout rule is weakened.

## Consequences

Formatting, lint, typing, tests, explicit coverage enforcement, frontend type checking, and the production build must all succeed before CI is green. Branch and pull-request executions independently exercise the quality gate.

This CI correction is repository-only. It does not read, rewrite, materialize, or commit either private raw acquisition, frozen validation/comparison evidence, the approved quarantine, or the sealed holdout.
