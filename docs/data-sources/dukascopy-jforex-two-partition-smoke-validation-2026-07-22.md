# Dukascopy JForex two-partition boundary smoke validation

## Technical decision

The first private two-partition runtime acquisition from `KairosPartitionedTickExporter` passes the
KAIROS batch contract. JForex demo reported `allPartitionsLoaded=true`, completed both expected
seven-day partitions, delivered 963,951 callbacks, and stopped itself.

Both partitions pass their independent schema, integrity, interval, ordering, book, and manifest
checks. The validator checked the one adjacent boundary and found no overlap or event-time reversal.
Partition 0 is also byte-identical to every previously validated one-week partitioned pull.

This passes the first runtime boundary smoke. A second independent two-partition acquisition is
still required for partition-by-partition revision comparison. No multi-year acquisition, strategy
fitting, model selection, or holdout access is authorized by this result.

## Gate decision

| Gate | Result | Evidence and implication |
| --- | --- | --- |
| Archive integrity | Pass | The private ZIP has the expected tree and passes CRC testing. |
| Plan contract | Pass | Two fixed seven-day UTC partitions match the approved preflight hash. |
| Batch contract | Pass with warning | Every fail-closed check passes; application version is unavailable. |
| Partition 0 | Pass | 485,431 rows; bytes match all earlier one-week partitioned pulls. |
| Partition 1 | Pass | 478,520 rows; hashes, rows, range, and book invariants pass. |
| Adjacent boundary | Pass | One boundary checked with strict event-time increase. |
| Repeat boundary smoke | Blocked | A second independent two-partition UUID batch is required. |
| Source-evidence manifest | Blocked | Non-empty private source-document copies are still required. |
| Performance research | Blocked | Fourteen days do not provide adequate regime coverage. |

“Pass” means that the supplied acquisition is internally consistent for exporter and boundary
validation. It is not evidence of profitability, live execution quality, or future performance.

## Private evidence fingerprints

The raw ZIP, ticks, logs, screenshots, local paths, permission correspondence, and terms remain
outside Git. Only hashes and aggregate validation results are recorded.

| Evidence | SHA-256 or value |
| --- | --- |
| Batch run ID | `47d606b1-f82f-4be1-8e8e-f92f5f390563` |
| Private ZIP | `92c6a03126734462dffc59c78c0c513dbaa252cc020a78f07b2473463344df3a` |
| Stopped-strategy screenshot | `1619bf443fdfc0b669c06aa702136134a67435e0f41f0c9581e30fa4eb24d138` |
| Final-console screenshot | `23f47ffed8c43dd7ba7d51c577cfcf5206fbe0c10c1784293509f7f11acd3b42` |
| Parameter/engine screenshot | `47db52833d6a485d2b18087d4437d1cfac0d4033da954c9c0c3be71f10dfe0a9` |
| Acquisition-plan bytes | `a0dba65684567e09b65b6d4925c9bcdd88fc2f23bfd29f81d96580ca89d08933` |
| Semantic plan contract | `6cda63c923049f24a482abcef2feece9145535f7c132bba9d04f8dc4749e01c4` |
| Batch manifest | `73da9739979deb99b3f503ececa01840d55252b9aa678ef329e0cf8fc68abe44` |
| Exporter log | `d11fecc38af1635fbd27d1a773a2ce5e0b21b3467bd9158a930fd3c3a7356f0b` |
| Partition 0 manifest | `e0e70579c3f123a6cabd55153bc7b2a9aecc29a2bee1168f2f03086d83bf9ea1` |
| Partition 0 compressed ticks | `a2a77bb1a0932fed54016ac2615e18f5e6c04318e407b92c0ccb85f68f8aa8cc` |
| Partition 0 decompressed ticks | `376ecf096d12ddb3082ced92dedfa75e06a4d8162303e8b82ea20dcf8f4a9e3a` |
| Partition 1 manifest | `0fc176222a8cb6c7fb01c5e8c7b96277418b967af530d243109ba870be0eb839` |
| Partition 1 compressed ticks | `6d07d0bb4ceb108048489d7c06569063011fd0328ee5d84c906d4325fb3cec67` |
| Partition 1 decompressed ticks | `4b4c3179015418d1596127a0fcfeb71e12f8c8d1562fe0f0d3a5c2619a8ed67b` |

## Validated batch profile

| Field | Result |
| --- | --- |
| Instrument | EUR/USD |
| Requested interval | `[2024-01-08T00:00:00Z, 2024-01-22T00:00:00Z)` |
| Partition days | 7 |
| Acquisition start | 2026-07-22 21:23:38.599 UTC |
| Acquisition finish | 2026-07-22 21:23:50.702 UTC |
| API version | 4.8.13 |
| JForex application version | `unknown` (warning) |
| Expected/validated partitions | 2 / 2 |
| Total callback rows | 963,951 |
| First event | 2024-01-08 00:00:01.384 UTC |
| Last event | 2024-01-21 23:59:59.168 UTC |
| Adjacent boundary pairs checked | 1 |

| Partition | Callback rows | Compressed bytes | First event UTC | Last event UTC |
| --- | ---: | ---: | --- | --- |
| `p00000_20240108_20240115` | 485,431 | 7,707,494 | 2024-01-08 00:00:01.384 | 2024-01-14 23:59:59.980 |
| `p00001_20240115_20240122` | 478,520 | 7,575,733 | 2024-01-15 00:00:00.287 | 2024-01-21 23:59:59.168 |

The checked-in validator streamed all rows and found no blocking schema, hash, path, count,
callback-sequence, timestamp-rendering, interval, ordering, instrument, numeric, volume,
crossed-book, partition-directory, or manifest-consistency error. Its only finding was the existing
`UNKNOWN_VERSION` warning. The API version remains recorded as 4.8.13.

## The adjacent boundary is clean

The logical partition boundary is `2024-01-15T00:00:00.000Z`:

| Boundary measure | Value |
| --- | --- |
| Last partition-0 event | 2024-01-14 23:59:59.980 UTC |
| First partition-1 event | 2024-01-15 00:00:00.287 UTC |
| Observed event-time difference | 307 ms |
| Overlap | No |
| Event-time reversal | No |
| Boundary equality/duplicate | No |

The 307 ms interval is an observed gap between callbacks, not proof that no provider event existed
inside that interval. KAIROS preserves it without filling or interpolation. Both JForex partition
callbacks reported `all_data_loaded=true` for their requested ranges.

## Partition 0 remains reproducible inside a larger plan

Partition 0 has compressed SHA-256
`a2a77bb1a0932fed54016ac2615e18f5e6c04318e407b92c0ccb85f68f8aa8cc`, exactly matching both
earlier one-week partitioned acquisitions. Its decompressed bytes also match the two original
plain-CSV JForex pilots. This confirms that requesting a following partition did not alter the
first partition's callback serialization or contents.

## Remaining blockers and next gate

The batch remains `performance_research_ready=false` with these blockers:

- `SECOND_FULL_BATCH_REVISION_COMPARISON_REQUIRED`;
- `SOURCE_EVIDENCE_MANIFEST_REQUIRED`; and
- `REGIME_COVERAGE_REVIEW_REQUIRED`.

The next approved external action is one second, separate two-partition run with the exact same
approved plan. Its UUID must differ. KAIROS must validate it independently and compare both
partitions before the resource, regime-coverage, and sealed-holdout design for a large acquisition
can be reviewed.
