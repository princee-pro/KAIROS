# Dukascopy JForex adjudicated full-batch comparison — 2026-08-04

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

## Remaining gates

1. Verify the already-created private Windows canonical-source decision against the frozen
   comparison and lineage inputs. Accept only exact canonical LF bytes or their exact legacy CRLF
   equivalent; do not rewrite the evidence file.
2. Materialize only the 522 pre-holdout lineage partitions, applying exactly the approved 5,536-row
   half-open exclusion and verifying every source hash before use.
3. Validate the derived manifest and prove that no holdout partition or row was read into the
   research dataset.
4. Review regime coverage and freeze the separate holdout commitment before performance research.
