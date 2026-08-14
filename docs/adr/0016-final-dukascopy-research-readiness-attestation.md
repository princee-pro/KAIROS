# ADR 0016: Final metadata-only Dukascopy research-readiness attestation

Date: 2026-08-11
Status: Accepted; production attestation not created

## Context

Reviewed external production evidence closes the two blockers that remained after canonical
materialization and independent validation. The ADR-0014 report passed its frozen policy with 3,128
daily observations, no underrepresented regime, no finding, and two preserved warnings. The
ADR-0015 SEALED commitment was created and independently verified unchanged without reading a
holdout payload.

Those immutable artifacts correctly retain the state and blocker list that each recorded at its own
gate. They must not be edited to manufacture a later aggregate authorization. KAIROS therefore
needs one explicit final reconciliation before PRE-HOLDOUT performance research can begin. That
reconciliation must consume metadata only and must not turn a SEALED commitment into permission to
inspect the final holdout.

## Decision

KAIROS introduces the strict `dukascopy_research_readiness_attestation.v1` contract and a dedicated
production preflight and create-once writer. The gate:

1. pins the exact regime/commitment evidence commit
   `a6bb2cb45b2ce3f631652d599b46ad04a86341c7`, materialization commit
   `fa4f7b3e79ea9833bd2429cfa08acb9f3f364ed5`, canonical batch UUID, frozen production paths,
   and every reviewed file and contract hash;
2. reads only the repository-tracked regime policy and four bounded metadata artifacts: canonical
   dataset manifest, independent validation report, regime-coverage report, and SEALED holdout
   commitment;
3. accepts no raw-acquisition root, partition path, tick filename, directory enumeration, strategy
   input, feature, label, candidate, trade, return, or P&L argument;
4. verifies exact canonical identity, 522 validated partitions, 280,870,803 validated callbacks,
   validation `PASS`, empty validation findings, and both validation no-read declarations;
5. verifies the exact passed regime report and policy hashes, 3,128 daily observations, empty
   underrepresented regimes and findings, and these warnings without removal, drift, or reordering:
   `KNOWN_QUARANTINE_DAYS_EXCLUDED_FROM_CLASSIFICATION_AND_CAUSAL_HISTORY:2024-10-09,2024-10-10`
   and `MISSING_WEEKDAY_BUCKETS:2`;
6. verifies the exact independently reviewed commitment digest and contract digest, approved seal
   time, `SEALED` status, partitions 522 through 573, exact half-open holdout boundaries,
   `source_payload_read=false`, `holdout_payload_read=false`, and
   `holdout_action=DO_NOT_READ_OR_MATERIALIZE`;
7. verifies an exact clean repository commit and tracked implementation and policy, rejects hidden
   Git index state, link or path substitution, changed metadata, missing evidence, destination
   overlap, and an existing destination;
8. provides a Windows-only read-only preflight that reports the reconciled metadata and proposed
   destination while performing no filesystem change;
9. reruns the full reconciliation before and after acquiring the destination-parent lock, requires
   deterministic serialization, and publishes once through anchored exclusive creation with no
   overwrite, replacement, automatic deletion, repair, recovery, or retry; and
10. may emit `performance_research_ready=true` and `performance_research_blockers=[]` only inside
    the final attestation whose scope is
    `CANONICAL_PRE_HOLDOUT_PERFORMANCE_RESEARCH_ONLY`.

The proposed production destination is:

```text
D:\KAIROS_PRIVATE\validation\canonical-derived-a050ef31-1133-4afe-b833-aecfc0cb6a1a\research-readiness-attestation.json
```

The production preflight is read-only. After separate review of the final committed implementation,
frozen pins, approved Windows host, and exact command, its future command is:

```powershell
uv run --no-sync python -B scripts/preflight_dukascopy_research_readiness.py `
  --repository-root "." `
  --expected-repository-commit "<FINAL_GATE_COMMIT>"
```

The preflight result is not write authority. Only after its output receives independent review and
the destination plus exact UTC timestamp receive a separate approval may the future writer be run:

```powershell
uv run --no-sync python -B scripts/attest_dukascopy_research_readiness.py `
  --repository-root "." `
  --expected-repository-commit "<FINAL_GATE_COMMIT>" `
  --attested-at "<APPROVED_UTC_ATTESTATION_TIMESTAMP>"
```

Angle-bracket values are unresolved approvals, not defaults. Neither command was run against
production evidence in the implementation work package.

## Structural holdout exclusion

The public preflight and writer accept only a repository root, exact commit, and—for the writer—an
explicit UTC attestation time. Production evidence paths are frozen in the versioned pins. The only
holdout-related input is the one-record metadata commitment. The code has no configurable or
derived final-holdout tick path and performs no filesystem glob, walk, partition-directory
enumeration, payload open, stat, hash, sample, parse, or decompression. The attestation contract
itself fixes `final_holdout_open_authorized=false`.

Tests must fail if code attempts to access a `ticks.csv.gz` path or if any evidence hash, contract,
count, boundary, warning, status, repository identity, destination identity, or no-read declaration
drifts. This structural exclusion is stronger than an operator promise not to inspect the holdout.

## Narrow meaning of ready

A passing create-once attestation means only:

> The canonical PRE-HOLDOUT development dataset is authorized for the next performance-research
> work package.

It does not mean the final holdout may be opened, KAIROS has predictive value, a profitable strategy
exists, a model may be promoted, live trading or broker connectivity is authorized, execution is
authorized, or capital may be deployed. The final holdout remains SEALED until a future, separate,
irreversible decision made only after all feature, model, strategy, cost, and policy choices are
frozen.

## Consequences and stop conditions

- `REGIME_COVERAGE_REVIEW_REQUIRED` and `SEALED_HOLDOUT_COMMITMENT_REQUIRED` are closed by reviewed
  evidence; `RESEARCH_READINESS_ATTESTATION_REQUIRED` remains open until the real attestation is
  separately created and accepted.
- An absent destination is required. Any partial, unexpected, or concurrent artifact must remain
  untouched for reviewed recovery.
- A failed preflight or writer stops the transition. It does not authorize evidence mutation,
  rerunning an upstream gate, changing the frozen policy, or trying a second destination.
- This decision implements and fixture-tests the mechanism. It does not run the production
  preflight or writer, begin model fitting, open the final holdout, implement Checkpoint 0.5, or
  establish a trading edge.
