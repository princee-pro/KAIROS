# ADR 0015: Metadata-only production sealed-holdout commitment

Date: 2026-08-11
Status: Accepted; production commitment not created

## Context

The existing `HoldoutRecordV1` ledger is sufficient for synthetic Foundation 0.4 exercises, but it
does not carry the complete identity of the production Dukascopy holdout. The production gate must
commit to the exact 52 partitions, boundaries and source metadata without opening, resolving or
statting a final-holdout tick payload. It must also be impossible for the generic ledger's existing
`open()` operation to consume or append to this production artifact.

The commitment is governance evidence only. `SEALED` must not imply permission to read,
materialize, chart, fit against or open the holdout.

## Decision

KAIROS introduces the separate, strict
`dukascopy_sealed_holdout_commitment.v1` contract and a dedicated production entry point. Existing
`HoldoutRecordV1` serialization and behavior remain unchanged for all non-reserved ledger names.

The gate:

1. reads only the canonical acquisition plan, source batch manifest, materialized dataset manifest
   and passed independent-validation report;
2. never opens, resolves, stats, enumerates or hashes a `ticks.csv.gz` payload;
3. binds the exact canonical batch UUID, approved 574-week interval, materialization commit,
   validation-report SHA-256, decision/comparison/lineage hashes, source plan and batch hashes, and
   reconciled callback counts;
4. records metadata for exactly partitions 522 through 573, including each ID, half-open UTC
   boundary, source tick metadata path, byte size, SHA-256, partition-manifest metadata path and
   SHA-256, callback count, and first/last event timestamps already present in the source manifest;
5. records `status=SEALED`, `holdout_payload_read=false`,
   `holdout_action=DO_NOT_READ_OR_MATERIALIZE`, and `performance_research_ready=false` as literal
   contract fields. The V1 contract has no `OPENED` state;
6. requires an explicit UTC `sealed_at`, the exact clean gate repository commit, the running code
   from that repository, frozen absolute input paths and the exact proposed destination;
7. rechecks repository, metadata hashes, file states, directory identities and destination absence
   immediately before writing;
8. performs exclusive create-once publication relative to a locked native parent handle, fsyncs,
   rereads the exact bytes through the still-open file handle, verifies their digest and size, and
   confirms that the destination still names the created file. Any partial create remains for
   reviewed recovery and is never silently deleted or overwritten; and
9. provides a separate read-only verifier that requires an independently reviewed file SHA-256 and
   the exact gate repository commit, accepts exactly one canonical SEALED record, and rejects any
   append, replacement or identity drift.

The proposed production commitment path is:

```text
D:\KAIROS_PRIVATE\validation\sealed-holdout-a050ef31-1133-4afe-b833-aecfc0cb6a1a\holdout-commitment.jsonl
```

`holdout-commitment.jsonl` is reserved for this contract. The generic `HoldoutLedger` rejects that
filename, including Windows-equivalent case and trailing-dot/space spellings, for `read`, `seal`
and `open`. It therefore cannot pre-create, parse or append an `OPENED` record to the production
commitment.

## Consequences

The artifact commits to the sealed holdout using metadata already present in previously reviewed
manifests. Its code path contains no operation on a holdout payload. An independent reviewer can
bind the resulting canonical bytes by file SHA-256 without gaining any permission to inspect tick
data.

Creating the artifact is irreversible under normal operation. It requires separate human approval
of the final committed implementation, exact path, exact command, UTC seal timestamp and operating
host. Independent review of the resulting digest is a distinct follow-up step. Any partial or
unexpected artifact remains in place for reviewed recovery; it must not be deleted, repaired,
overwritten or silently retried.

This decision implements and tests the gate using synthetic fixtures. It does **not** create the
real commitment, approve the proposed destination, close
`SEALED_HOLDOUT_COMMITMENT_REQUIRED`, open the holdout, authorize model fitting, or establish a
trading edge.
