# Dukascopy JForex large acquisition 1 validation

> Historical evidence record. Preserve this failed raw report and passed adjudication unchanged;
> do not rerun the acquisition, validator, or adjudicator. Current gate status is recorded in the
> [final Foundation reconciliation](dukascopy-final-foundation-reconciliation-2026-08-11.md).

## Decision

**The first full acquisition is complete and immutable, but its raw quality gate remains failed.**
The failure is localized to one reproducible provider interval. Three independent observations,
including one after deletion of the JForex local cache, support a narrowly fingerprinted derived
quarantine under [ADR-0009](../adr/0009-fingerprint-bound-source-anomaly-quarantine.md).

Do not delete, edit, rename, or overwrite the first batch. Do not start performance research or
open the sealed holdout. The checked-in adjudicator passed locally against the unchanged full batch
and frozen validation report. The create-once logical lineage plan subsequently passed independent
reconciliation; this does not change the raw failure or create a physical derived dataset. The
second full acquisition, its adjudication, and the quarantine-aware revision comparison subsequently
passed their applicable gates. The ADR-0011 canonical-source decision also passed read-only
verification on 2026-08-08. These later results do not change this raw failure or authorize
performance research.

## Full acquisition evidence

| Field | Result |
| --- | --- |
| Batch UUID | `a050ef31-1133-4afe-b833-aecfc0cb6a1a` |
| Interval | `[2015-01-05T00:00:00.000Z, 2026-01-05T00:00:00.000Z)` |
| Plan contract SHA-256 | `3c9bc52145942fcbb6d3d60679a9cf3d12c3812a251682abd1a92ddc5b7a8478` |
| Partitions loaded / expected | 574 / 574 |
| Adjacent boundaries checked | 573 |
| Callback count | 304,218,623 |
| Raw validation | Fail |
| Crossed quotes | 3,464 |
| Non-positive values | 3,901 |
| Version warning | 1 (`jforex_version=unknown`) |
| Validation-report SHA-256 | `36484bf4165ff635434ebbac5d0c807d1dc3c14b608a71391d9768d7fcd45975` |

## Localized anomaly

| Field | Frozen value |
| --- | --- |
| Partition | `p00509_20241007_20241014` |
| Partition callbacks | 395,309 |
| Gzip bytes | 6,284,026 |
| Gzip SHA-256 | `82334fe6ca840a231d25595524105bd67d211d46a3d6015d919072d5778024d2` |
| Decompressed CSV SHA-256 | `57bab9622d4e4d642018583a528341454a4aec6af78d441a16702cb7e7f9fe20` |
| Unique invalid rows | 5,536 |
| Both crossed and non-positive | 1,829 |
| First invalid event | `2024-10-09T23:05:00.000Z` |
| Last invalid event | `2024-10-10T00:59:57.362Z` |
| First valid event after interval | `2024-10-10T01:00:00.055Z` |
| Approved half-open exclusion | `[2024-10-09T23:05:00.000Z, 2024-10-10T01:00:00.055Z)` |

Every one of the 5,536 rows in the interval is invalid under the raw quote contract. There are no
valid-looking rows inside it and no invalid rows outside it in the partition.

## Independent reproduction

| Observation | Run UUID | Cache state | Evidence ZIP SHA-256 | Tick result |
| --- | --- | --- | --- | --- |
| Full acquisition | `a050ef31-1133-4afe-b833-aecfc0cb6a1a` | Existing runtime | `3412be2b3e1a75133fb7b2e32678efc01c51d588aa3b82eabe4fd95d059ff21e` | Byte-identical |
| Targeted repeat | `945c169e-c5ea-4b8a-9fed-6cab80d3c2e5` | Existing cache | `6c9f462089387ecd9b5a55c020963a7bbdccfbab38183d3507ba8e8be3c1d1b0` | Byte-identical |
| Targeted repeat | `3072eef4-742f-41b0-96cb-b6a0db9e3cbf` | Cache deleted first | `158ffdf5dfcaaa4188294fa96fc0d3b6b926e4a4b2cf7e4104ec35d810126409` | Byte-identical |

The cache-purge screenshot SHA-256 is
`257c3f92cab9298c5820cc5a4f91ab65fff254b113c0fe6ecdc9349bc89e18fa`. The screenshot and all raw
ZIPs remain private and outside Git.

## What this proves—and what it does not

The evidence supports classifying the interval as a reproducible Dukascopy historical-source
anomaly. It does not prove what happened in the live market, validate the malformed quotes, or
establish profitability. Raw validation remains failed by design.

The reviewed exception lives in `policies/dukascopy-known-anomalies.v1.json`; its canonical
registry-contract SHA-256 is
`759d2ec87d08ac9fc397eed433269365df88b853ba216c0e3a87d30be72dbd7f`. The adjudicator
re-streams the partition and rejects the exception if any frozen fingerprint, report finding,
count, boundary, or row-classification condition differs.

## Adjudication result

| Field | Frozen result |
| --- | --- |
| Adjudication | Pass |
| Raw batch | Remains failed |
| Derived quarantine | Authorized |
| Quarantined rows | 5,536 |
| Full-batch callbacks after accounting exclusion | 304,213,087 |
| Unresolved findings | 0 |
| Adjudication-report SHA-256 | `c457280b1dcc370282e5532118d85944c323b5e2d1d1edf66b12ab145efd4785` |
| Performance research | Blocked |

The report authorizes only the registered transformation. It does not select a canonical
acquisition, materialize derived ticks, inspect final-holdout performance, or validate an edge.

## Historical next gates at adjudication

1. Run the exact-commit, read-only canonical materialization preflight.
2. Materialize and independently validate a fully hashed 522-partition derived dataset only after a
   separate reviewed authorization.
3. Review regime coverage with the exclusion visible as missing coverage.
4. Freeze the sealed-holdout commitment and keep all 52 weeks sealed until the separately approved
   final evaluation.

The post-materialization handoff received on 2026-08-11 records that gates 1 and 2 subsequently
passed. At that handoff stage, exactly two blockers remained:
`REGIME_COVERAGE_REVIEW_REQUIRED` and `SEALED_HOLDOUT_COMMITMENT_REQUIRED`. Reviewed later evidence
closed both without changing this raw batch's failed status. The final readiness attestation was
subsequently created and independently reviewed as contract-valid, closing the last Foundation
blocker only for `CANONICAL_PRE_HOLDOUT_PERFORMANCE_RESEARCH_ONLY`. See the
[final Foundation closure record](dukascopy-foundation-closure-2026-08-14.md).
