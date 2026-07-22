# ADR-0008: Immutable partitioned JForex acquisition

- Status: Accepted
- Date: 2026-07-22

## Context

The validated one-week JForex pilot contains 485,431 callbacks and a 37,953,413-byte uncompressed
CSV. A multi-year export in one file would create a large failure domain: interruption near the end
could invalidate the entire acquisition, one corrupt byte would affect one enormous artifact, and a
repeat comparison would have no bounded unit for diagnosing a provider revision.

The official `IHistory.readTicks` method is asynchronous and streams callbacks without retaining the
whole request in memory. Its interval uses inclusive millisecond endpoints. KAIROS uses half-open
intervals everywhere else, so partition boundaries must be translated explicitly and without
duplicating the boundary millisecond.

The project also has private provider permission, Terms of Use, and historical-export documentation.
Those files must remain outside Git while their exact content hashes remain auditable. Recording
their presence is not a legal opinion.

## Decision

KAIROS historical acquisition uses the following fail-closed structure:

1. A run has one `dukascopy_jforex_plan.v1` file containing a half-open overall interval and an
   exactly adjacent, fixed-UTC partition grid.
2. The standard partition size is seven UTC days. The duration is configurable from 1–31 days, but
   every partition in one plan must have exactly the same duration and both overall boundaries must
   be midnight UTC.
3. The JForex request for a partition `[from, to)` is sent as `from` through `to - 1 ms`, matching
   the provider's inclusive API without overlap.
4. Partitions are requested sequentially. Each callback stream resets its sequence at one and is
   written directly to `ticks.csv.gz`; no callbacks are accumulated in memory.
5. Every tick file, partition manifest, plan, and batch manifest is created with `CREATE_NEW`.
   Existing evidence is never resumed, appended, or overwritten.
6. A partition manifest records its plan hash, batch UUID, exact interval, provider progress
   boundaries, versions, completion flag, callback count, event range, compressed size, and SHA-256.
7. The final `dukascopy_jforex_batch.v1` manifest freezes every tick and partition-manifest hash.
   It is written only after the strategy finishes or stops; incomplete batches remain evidence but
   fail validation.
8. The validator streams every gzip partition and checks hashes, sizes, schema, sequence, timestamp
   rendering, half-open range membership, monotonicity, instrument, finite positive book values,
   crossed quotes, manifest counts, and strict cross-partition event ordering.
9. Two complete acquisitions with distinct batch UUIDs and the same semantic plan are required.
   Every partition is compared by compressed bytes and, if needed, by the stable key
   `(event_time_epoch_ms, same_timestamp_ordinal)`. Any revised or one-sided row blocks the revision
   gate.
10. Provider permission, Terms of Use, and export documentation are recorded in a private
    `dukascopy_source_evidence.v1` manifest. Only filenames, sizes, roles, and hashes are modeled;
    the documents themselves remain private and the manifest states that it is not a legal opinion.

The checked-in exporter defaults to the already validated one-week pilot. A multi-year date range
is never silently hard-coded. The full range and predeclared holdout boundary require a separate
resource/regime review before the user launches a large acquisition.

## Output layout

```text
<batch UUID>/
  acquisition-plan.json
  batch-manifest.json
  exporter.log
  partitions/
    p00000_YYYYMMDD_YYYYMMDD/
      ticks.csv.gz
      partition-manifest.json
    p00001_YYYYMMDD_YYYYMMDD/
      ticks.csv.gz
      partition-manifest.json
```

Logs remain private because they contain local filesystem paths. Raw tick files and private source
evidence remain under ignored `data/raw/` storage and are never committed.

## Consequences

- Interrupted or incomplete runs fail closed and cannot be silently combined with successful data.
- A rerun always receives a new batch UUID; repeated acquisitions cannot overwrite one another.
- Weekly hashes localize corruption and provider revisions while gzip reduces private storage and
  transfer cost without aggregating or resampling ticks.
- The half-open plan and inclusive-provider translation prevent double-counting boundary
  milliseconds.
- Passing one batch proves acquisition integrity only. Passing two equal batches resolves the
  repeat-revision gate for that plan only.
- No batch becomes model-training evidence until source evidence, regime coverage, point-in-time
  modeled availability, derived lineage, leakage gates, and the predeclared holdout design pass.

## Rejected alternatives

- One multi-year CSV: excessive failure domain and poor revision localization.
- Parallel historical requests: higher resource pressure and ambiguous callback ownership.
- Appending to a partial run: destroys immutability and makes acquisition identity unclear.
- Overlapping boundary windows followed by deduplication: silently changes provider evidence.
- Uncompressed raw CSV only: unnecessary storage and transfer cost at multi-year scale.
- Committing permission documents or raw market data: violates the project's private-data boundary.
