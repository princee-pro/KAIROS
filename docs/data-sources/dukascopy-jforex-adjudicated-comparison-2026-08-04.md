# Dukascopy JForex adjudicated full-batch comparison — 2026-08-04

> Historical comparison evidence. Preserve both acquisitions and this result unchanged; do not
> rerun the comparator or any later production gate. Current status is recorded in the
> [final Foundation reconciliation](dukascopy-final-foundation-reconciliation-2026-08-11.md).

## Outcome

The two independent 2015-01-05 through 2026-01-05 JForex acquisitions passed the adjudicated
revision comparison.

| Check | Result |
| --- | --- |
| Left run | `a050ef31-1133-4afe-b833-aecfc0cb6a1a` |
| Right run | `ea2f9510-7f20-4c6a-b3f7-c5c04c499685` |
| Compared partitions | 574 |
| Byte-identical partitions | 574 |
| Semantically identical only | 0 |
| Revised partitions | 0 |
| Comparison findings | 0 |
| Revision status | `BYTE_IDENTICAL` |
| Comparison gate | Pass |
| Revision gate | Pass |

The private comparison report SHA-256 is
`e6c1538059a6d3f842fafc7e135bf2219225d441b074dc9e108f15c5c345294b`. Raw data and private
reports remain outside Git.

## Interpretation

The result closes the acquisition reproducibility question for this source snapshot: both
independent acquisitions contain the same compressed tick payload for every partition. It does not
prove profitability, predictive value, or market completeness.

ADR-0011 chooses the already lineage-bound left run as the canonical source solely to preserve the
existing ADR-0010 chain. The right run remains immutable corroborating evidence. The 52-partition
final holdout remains unavailable to development, tuning, strategy selection, charting, return
inspection, and derived materialization.

## Canonical-source verification — 2026-08-08

The unchanged private canonical-source decision passed read-only verification on the authorized
Windows host using repository commit `4ce673c8b76d4a4f2dd9bd588b3976f959ef7d1a`.

| Check | Verified result |
| --- | --- |
| Decision SHA-256 | `69e4c814e54472a679f55f483fac4f59c72a517c679d42de192437b601613863` |
| Serialization | `LEGACY_WINDOWS_CRLF_EQUIVALENT` |
| Canonical batch | `a050ef31-1133-4afe-b833-aecfc0cb6a1a` |
| Corroborating batch | `ea2f9510-7f20-4c6a-b3f7-c5c04c499685` |
| Revision result | `574/574 BYTE_IDENTICAL` |
| Decision file | Unchanged |
| Raw evidence | `PRESERVE_BOTH_UNCHANGED` |
| Holdout | `DO_NOT_READ_OR_MATERIALIZE` |
| Materialization authorized | `true` |
| Performance research ready | `false` |

At that verification gate, no payload had been materialized and no holdout payload had been opened.
That historical statement remains part of the verification record.

## Historical next gates recorded on 2026-08-08

1. Run the exact-commit, read-only materialization preflight and preserve its stdout for review.
2. Materialize only the 522 pre-holdout lineage partitions, applying exactly the approved 5,536-row
   half-open exclusion and verifying every source hash before use.
3. Validate the derived manifest and prove that no holdout partition or row was read into the
   research dataset.
4. Review regime coverage and freeze the separate holdout commitment before performance research.

## Current status from the post-materialization handoff

The handoff received on 2026-08-11 records that historical gates 1 through 3 subsequently passed.
Production materialization at repository commit
`fa4f7b3e79ea9833bd2429cfa08acb9f3f364ed5` produced 522 derived partitions and
280,870,803 callbacks after the exact 5,536-row exclusion. Independent validation passed with the
same partition and callback counts, `findings=[]`, `raw_evidence_read=false`, and
`holdout_payload_read=false`.

At the post-materialization handoff stage, exactly two blockers remained:
`REGIME_COVERAGE_REVIEW_REQUIRED` and `SEALED_HOLDOUT_COMMITMENT_REQUIRED`. Reviewed production
evidence later closed both. The separate final readiness attestation was subsequently created and
independently reviewed as contract-valid, closing the last Foundation blocker only for
`CANONICAL_PRE_HOLDOUT_PERFORMANCE_RESEARCH_ONLY`. All 52 final-holdout partitions remain
`DO_NOT_READ_OR_MATERIALIZE`. See the
[final Foundation closure record](dukascopy-foundation-closure-2026-08-14.md).
