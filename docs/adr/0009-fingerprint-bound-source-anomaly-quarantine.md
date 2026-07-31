# ADR-0009: Fingerprint-bound source-anomaly quarantine

- Status: Accepted
- Date: 2026-07-31

## Context

The first approved 574-partition EUR/USD JForex acquisition completed with 304,218,623 callbacks,
all partitions loaded, every manifest present, and all 573 adjacent boundaries checked. The strict
raw validator nevertheless failed because partition `p00509_20241007_20241014` contains 3,901
non-positive book values and 3,464 crossed quotes.

Forensics identified 5,536 unique invalid rows in exactly one half-open interval:
`[2024-10-09T23:05:00.000Z, 2024-10-10T01:00:00.055Z)`. Every row in that interval violates the
quote contract, no valid-looking row is inside it, and no invalid row is outside it in the
partition. The partition was acquired three times with distinct run UUIDs. The second acquisition
was targeted, and the third was targeted after the JForex local cache was explicitly deleted.
All three produced byte-identical gzip and decompressed CSV payloads.

This evidence rules out an isolated disk error, exporter nondeterminism, and a stale local cache.
It does not turn invalid quotes into valid quotes and does not make the failed raw batch pass.

## Decision

KAIROS preserves the strict raw validator and the original batch unchanged. A separate adjudicator
may authorize a derived-data exclusion only when all of these conditions match a reviewed registry
entry exactly:

1. acquisition-plan contract hash;
2. complete batch and validation-report relationship;
3. complete set of raw report finding codes, severities, and counts;
4. partition ID, interval, callback count, gzip size, gzip SHA-256, and decompressed CSV SHA-256;
5. exact first invalid, last invalid, and first post-quarantine timestamps;
6. exact count of unique invalid rows and exact finding counts from a fresh streamed scan;
7. no invalid quote outside the interval and no valid-looking quote inside it;
8. at least three matching observations, including a full batch and an independent targeted repeat
   after a documented cache purge.

The only permitted transformation is exclusion of the registered half-open interval from a new
derived dataset. Raw files, manifests, logs, and the failed validation report remain immutable.
The derived dataset must record the registry contract hash, adjudication report hash, raw input
hashes, exclusion interval, excluded-row count, and resulting-row count. No interpolation,
forward-fill, synthetic replacement, quote repair, or time compression is allowed.

The adjudication report always keeps `raw_batch_passed=false` and
`performance_research_ready=false`. Passing adjudication permits construction of a traceable
derived dataset; it does not establish a trading edge or permit model promotion.

## Consequences

- An unregistered anomaly or any one-byte/count/time mismatch still blocks processing.
- A future provider revision cannot silently inherit this exception.
- The second full acquisition remains required. It must be validated independently and compared
  against the first before performance research.
- The sealed final holdout remains closed. This anomaly occurs in pre-holdout validation history,
  not in the final holdout.
- Source-quality exclusions must be reported as missing market coverage in regime and performance
  diagnostics; they cannot be hidden by concatenating the surrounding timestamps.

## Rejected alternatives

- Relaxing positivity or crossed-quote validation globally: converts malformed book states into
  admissible evidence.
- Deleting or editing raw rows: destroys provenance and repeatability.
- Imputing prices or volumes: invents market evidence.
- Trusting one targeted rerun: does not rule out cache contamination or transient acquisition
  failure.
- Treating reproducibility as proof of correctness: a provider can reproducibly serve invalid
  historical data.

