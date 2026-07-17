# ADR-0004: Append-only provenance and fail-closed data quality

- Status: Accepted
- Date: 2026-07-15

## Context

A reproducible replay is still misleading when its input was altered, silently re-exported, stale,
out of source order, or taken from conflicting feeds. Research datasets therefore need provenance
and policy checks before they can reach a simulator or model.

## Decision

KAIROS stores validated canonical events in a single-writer append-only JSONL chain. Each raw record
contains the previous record hash, the canonical payload hash, and its own record hash. Research
interchange uses canonical JSONL or typed Parquet with payload hashes. A dataset manifest pins file
hashes, sizes, record counts, source and schema identities, event and availability ranges,
configuration hash, code version, and licensing note.

The quality gate blocks future or stale records, unapproved sources, wrong instruments, wide or
non-tradeable quotes, unhealthy sources, duplicate identifiers and sequences, availability-order
errors, numeric sequence gaps or regressions, and excessive disagreement between aligned feeds.
Warning severity is explicit and cannot be silently treated as a pass when a blocking finding is
present.

The local frontend may display only synthetic or clearly identified research data at this stage. It
has no broker adapter, credentials, execution API, or order controls.

## Consequences

- Corruption and most in-file mutation, insertion, deletion, and reordering are detected.
- A separately retained manifest or terminal hash is required to prove that the final tail of a raw
  file was not truncated.
- Data must pass an explicit policy before research results are trusted.
- Independent-feed agreement remains impossible until a licensed second source is configured.
- Passing data checks proves input integrity, not trading profitability.
