# ADR 0016: Final metadata-only Dukascopy research-readiness attestation

Date: 2026-08-11
Status: Accepted; production attestation created and independently reviewed
Production closure reviewed: 2026-08-14

## Context

Reviewed external production evidence closes the two blockers that remained after canonical
materialization and independent validation. The ADR-0014 report passed its frozen policy with 3,128
daily observations, no underrepresented regime, no finding, and two preserved warnings. The
ADR-0015 SEALED commitment was created and independently verified unchanged without reading a
holdout payload.

Those immutable artifacts correctly retain the state and blocker list that each recorded at its own
gate. They must not be edited to manufacture a later aggregate authorization. KAIROS therefore
required one explicit final reconciliation before PRE-HOLDOUT performance research could begin.
That reconciliation had to consume metadata only and could not turn a SEALED commitment into
permission to inspect the final holdout.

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

The production destination proposed and separately approved for create-once creation was:

```text
D:\KAIROS_PRIVATE\validation\canonical-derived-a050ef31-1133-4afe-b833-aecfc0cb6a1a\research-readiness-attestation.json
```

The production preflight is read-only. At the implementation checkpoint, its separately reviewed
command template was:

```powershell
uv run --no-sync python -B scripts/preflight_dukascopy_research_readiness.py `
  --repository-root "." `
  --expected-repository-commit "<FINAL_GATE_COMMIT>"
```

The preflight result is not write authority. At the implementation checkpoint, the writer command
template required a separately approved destination and exact UTC timestamp:

```powershell
uv run --no-sync python -B scripts/attest_dukascopy_research_readiness.py `
  --repository-root "." `
  --expected-repository-commit "<FINAL_GATE_COMMIT>" `
  --attested-at "<APPROVED_UTC_ATTESTATION_TIMESTAMP>"
```

Angle-bracket values were unresolved approvals, not defaults. Neither command was run against
production evidence in the implementation work package. The later approved production run is now
complete; these templates must not be rerun.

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

## Reviewed production closure

The separately approved create-once attestation was created and independently reviewed with these
non-sensitive results:

| Field | Reviewed result |
| --- | --- |
| Artifact contract valid | `true` |
| Schema version | `dukascopy_research_readiness_attestation.v1` |
| Readiness scope | `CANONICAL_PRE_HOLDOUT_PERFORMANCE_RESEARCH_ONLY` |
| Attested at | `2026-08-14T19:16:21.514Z` |
| Attestation repository commit | `d771e8d8da9bc6e230863bb2999fecc92725b755` |
| Attestation-file SHA-256 | `b37a1ae2bbfb3998e2b57ea4850c5175c9083ac9df89c35c02e688f6347ee4be` |
| Attestation-contract SHA-256 | `0706ea7b63de2667db0d897c8bc76c91505080bb18e76647a11f3d897975f53c` |
| Artifact unchanged after review | `true` |
| Performance research ready | `true` |
| Performance research blockers | `[]` |
| Holdout status | `SEALED` |
| Holdout payload read | `false` |

The independent review also confirmed `validation_passed=true` for 522 partitions and 280,870,803
callbacks, `regime_coverage_passed=true` with empty underrepresented regimes and findings, and the
52-partition commitment verified and unchanged. `final_holdout_open_authorized`,
`predictive_value_established`, `profitable_strategy_established`, `model_promotion_authorized`,
`live_trading_authorized`, `broker_connectivity_authorized`, `execution_authorized`, and
`capital_deployment_authorized` all remain `false`.

## Consequences and stop conditions

- `REGIME_COVERAGE_REVIEW_REQUIRED`, `SEALED_HOLDOUT_COMMITMENT_REQUIRED`, and
  `RESEARCH_READINESS_ATTESTATION_REQUIRED` are closed by reviewed evidence.
- `performance_research_ready=true` and `performance_research_blockers=[]` apply only within
  `CANONICAL_PRE_HOLDOUT_PERFORMANCE_RESEARCH_ONLY`.
- The create-once artifact must remain untouched; it must not be overwritten, replaced, repaired,
  regenerated, or rerun.
- A failed preflight or writer stops the transition. It does not authorize evidence mutation,
  rerunning an upstream gate, changing the frozen policy, or trying a second destination.
- The implementation work package only implemented and fixture-tested the mechanism. The later
  approved attestation is complete, but it did not begin model fitting, open the final holdout,
  implement Checkpoint 0.5, or establish a trading edge.

The immutable non-sensitive closure facts are recorded in the
[Foundation closure record](../data-sources/dukascopy-foundation-closure-2026-08-14.md).
