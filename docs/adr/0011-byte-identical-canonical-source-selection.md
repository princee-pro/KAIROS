# ADR-0011: Byte-identical canonical-source selection

## Status

Accepted for the private Dukascopy research-data gate.

## Context

Two independent official JForex acquisitions cover the approved 574-partition interval. After the
same fingerprint-bound quarantine adjudication, the comparison passed with all 574 partition
payloads byte-identical, no revised partitions, no semantic-only matches, and no findings.

The frozen ADR-0010 lineage already names run
`a050ef31-1133-4afe-b833-aecfc0cb6a1a`. Rebinding that lineage without need would create a second
lineage decision while adding no market information. The independent run
`ea2f9510-7f20-4c6a-b3f7-c5c04c499685` remains equally valid corroborating evidence.

## Decision

KAIROS selects the lineage-bound left batch as the canonical materialization source only when a
create-once decision proves all of the following:

- the adjudicated comparison and revision gates passed;
- every one of the 574 partitions is byte-identical;
- no revised, left-only, right-only, or callback-sequence-mismatch rows exist;
- the comparison's left run is the ADR-0010 lineage source;
- the right run has a different UUID;
- the approved counts remain 574 source, 522 included, and 52 sealed-holdout partitions.

This choice is administrative lineage continuity, not evidence that one acquisition is better.
Both raw batches and all validation evidence remain immutable. The decision authorizes only a
future pre-holdout derived materialization. It does not authorize opening, reading for research, or
materializing any sealed-holdout partition.

## Consequences

- Canonical selection is deterministic and auditably bound to the comparison and lineage hashes.
- The independent run remains preserved as byte-identical corroboration.
- Any comparison finding, revision, count drift, run-ID collision, or lineage mismatch fails closed.
- Performance research remains blocked until canonical derived bytes and their manifest exist,
  regime coverage is reviewed, and the sealed-holdout commitment is separately frozen.
- This decision is evidence about reproducibility and lineage only; it is not evidence of an edge
  or profitability.
