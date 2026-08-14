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

Decision evidence is serialized as explicit UTF-8 bytes with LF newlines so its file hash is
platform-independent. A decision created by the pre-fix Windows text writer is not rewritten:
it may be adopted only when a verifier rebuilds the expected decision from the frozen comparison
and lineage inputs and proves the existing bytes are exactly the CRLF transform of those canonical
bytes. Its original file SHA-256 remains the recorded evidence hash.

## Verification record — 2026-08-08

The unchanged private decision passed the strict read-only verifier on the authorized Windows host
using repository commit `4ce673c8b76d4a4f2dd9bd588b3976f959ef7d1a`.

- Decision SHA-256:
  `69e4c814e54472a679f55f483fac4f59c72a517c679d42de192437b601613863`.
- Serialization: `LEGACY_WINDOWS_CRLF_EQUIVALENT`.
- Canonical batch: `a050ef31-1133-4afe-b833-aecfc0cb6a1a`.
- Corroborating batch: `ea2f9510-7f20-4c6a-b3f7-c5c04c499685`.
- Revision result: all 574 partitions remain `BYTE_IDENTICAL`.
- Raw evidence: `PRESERVE_BOTH_UNCHANGED`.
- Holdout: `DO_NOT_READ_OR_MATERIALIZE`.
- Materialization authorized: `true`.
- Performance research ready: `false`.

Verification was read-only and left the decision file unchanged. It closes only the canonical-source
gate; no derived dataset exists as a result of this verification.

## Subsequent materialization evidence received 2026-08-11

The post-materialization handoff records that the selected canonical run was later materialized
through ADR-0013 at repository commit `fa4f7b3e79ea9833bd2429cfa08acb9f3f364ed5` and
independently validated. The result contains 522 derived partitions and 280,870,803 callbacks after
the exact 5,536-row exclusion. The corroborating run remains immutable, and all 52 final-holdout
partitions remain `DO_NOT_READ_OR_MATERIALIZE`. This subsequent evidence does not rewrite the
create-once selection decision.

## Consequences

- Canonical selection is deterministic and auditably bound to the comparison and lineage hashes.
- The independent run remains preserved as byte-identical corroboration.
- Any comparison finding, revision, count drift, run-ID collision, lineage mismatch, semantic
  decision change, or unexpected serialization fails closed.
- At selection time, performance research remained blocked until canonical derived bytes and their
  manifest existed, regime coverage was reviewed, and the sealed-holdout commitment was separately
  frozen. Materialization and validation later passed, and reviewed production evidence later closed
  both review gates. The separate final readiness attestation was subsequently created and
  independently reviewed as contract-valid, closing the last Foundation blocker only for
  `CANONICAL_PRE_HOLDOUT_PERFORMANCE_RESEARCH_ONLY`.
- This decision is evidence about reproducibility and lineage only; it is not evidence of an edge
  or profitability.

The later gate outcomes are recorded in the
[final Foundation reconciliation](../data-sources/dukascopy-final-foundation-reconciliation-2026-08-11.md)
and [final Foundation closure record](../data-sources/dukascopy-foundation-closure-2026-08-14.md).
