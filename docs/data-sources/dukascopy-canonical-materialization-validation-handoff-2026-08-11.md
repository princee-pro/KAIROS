# Dukascopy canonical materialization and validation handoff - received 2026-08-11

## Scope

This record captures the non-sensitive results reported in the reviewed post-materialization
handoff received on 2026-08-11. The date is the handoff receipt date; this document does not infer
or assert the execution time of either external operation. Private paths, payloads, manifests, and
report contents remain outside Git.

## Verified outcome

| Field | Reported result |
| --- | --- |
| Production materialization | `PASS` |
| Exact repository commit used | `fa4f7b3e79ea9833bd2429cfa08acb9f3f364ed5` |
| Canonical run | `a050ef31-1133-4afe-b833-aecfc0cb6a1a` |
| Derived partitions | `522` |
| Derived callbacks | `280,870,803` |
| Authorized quarantined rows | `5,536` |
| Sealed final-holdout partitions | `52` |
| Holdout policy | `DO_NOT_READ_OR_MATERIALIZE` |
| Independent validation | `PASS` |
| Validated partitions | `522` |
| Validated callbacks | `280,870,803` |
| Validated quarantined rows | `5,536` |
| Validation findings | `[]` |
| Independent validator read raw evidence | `false` |
| Independent validator read holdout payloads | `false` |
| Validation-report SHA-256 | `ebf217d4a6d5154022a5e5b7616c6f2de9887121a4dc85dd402d728ce7cc13aa` |
| Performance research ready | `false` |

The 522-partition derived dataset is the pre-holdout lineage authorized by ADR-0010 and selected
under ADR-0011. It contains 280,870,803 callbacks after the exact approved 5,536-row exclusion.
This closes the guarded materialization and independent-validation gates. It does not change either
failed raw validation result, rewrite raw evidence, authorize final-holdout access, establish
predictive value, or demonstrate an after-cost edge.

## Remaining blockers

Exactly two blockers remain before performance research:

1. `REGIME_COVERAGE_REVIEW_REQUIRED`
2. `SEALED_HOLDOUT_COMMITMENT_REQUIRED`

The regime-coverage review must remain evidence-based and must not use final-holdout payloads. The
sealed-holdout commitment is a separate governance gate; it is not permission to open, materialize,
inspect, chart, tune against, or otherwise consume the 52 holdout partitions.

## Post-handoff gate implementation status

ADR-0014 and ADR-0015 implement the two remaining gates in repository code with synthetic and
adversarial fixture tests. This is an implementation record only:

- the production regime-coverage review has not run and no production report result is recorded;
- the production SEALED holdout commitment has not been created;
- neither proposed production destination is approved by this handoff record;
- both blockers remain open and `performance_research_ready=false`.

The proposed create-once regime report is
`D:\KAIROS_PRIVATE\validation\canonical-derived-a050ef31-1133-4afe-b833-aecfc0cb6a1a\regime-coverage-report.json`.
The proposed create-once metadata commitment is
`D:\KAIROS_PRIVATE\validation\sealed-holdout-a050ef31-1133-4afe-b833-aecfc0cb6a1a\holdout-commitment.jsonl`.
Each requires a separate human review of the final commit, exact command, approved host and
destination. The holdout command additionally requires an explicitly approved UTC seal timestamp,
and its resulting file digest must be independently reviewed before the metadata-only verifier is
used. The exact command templates are recorded in the repository `README.md` and next-session
prompt; they use `uv run --no-sync python -B`, and angle-bracket values are deliberately unresolved
approvals, not defaults. The regime review is long-running and has no resume/checkpoint mode. Any
partial or unexpected regime report or holdout commitment remains untouched for reviewed recovery;
it must not be deleted, repaired, replaced or silently retried.

## Preservation requirements

- Preserve both raw acquisitions, their failed raw validation reports, both passed adjudication
  reports, the adjudicated comparison, the frozen lineage, and the canonical-source decision.
- Preserve the canonical derived dataset and manifest and the independent validation report as
  create-once evidence.
- Do not rerun a production writer or replace an existing dataset or validation report as routine
  follow-up work.
- Keep `performance_research_ready=false` until both named blockers close through separately
  reviewed decisions.

Related records:

- [ADR-0010](../adr/0010-pre-holdout-logical-lineage-freeze.md)
- [ADR-0011](../adr/0011-byte-identical-canonical-source-selection.md)
- [ADR-0013](../adr/0013-guarded-canonical-materialization.md)
- [ADR-0014](../adr/0014-causal-regime-coverage-gate.md)
- [ADR-0015](../adr/0015-metadata-only-sealed-holdout-commitment.md)
- [Read-only preflight record](dukascopy-canonical-materialization-preflight-2026-08-08.md)
