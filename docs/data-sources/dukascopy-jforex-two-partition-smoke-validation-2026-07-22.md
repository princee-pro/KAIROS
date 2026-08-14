# Dukascopy JForex two-partition boundary smoke validation

> Historical smoke evidence. Its scoped false readiness state and blocker list must remain
> unchanged, but its next-action language is superseded. Do not rerun JForex, this smoke, or any
> production gate. See the
> [final Foundation reconciliation](dukascopy-final-foundation-reconciliation-2026-08-11.md).

## Technical decision

Two private, independently generated two-partition runtime acquisitions from
`KairosPartitionedTickExporter` pass the KAIROS batch contract and revision gate. Each JForex demo
run reported `allPartitionsLoaded=true`, completed both expected seven-day partitions, delivered
963,951 callbacks, and stopped itself. The batch UUIDs and acquisition timestamps differ.

All four partition instances pass their independent schema, integrity, interval, ordering, book,
and manifest checks. Each validator pass checked the one adjacent boundary and found no overlap,
duplicate boundary event, or event-time reversal. The cross-batch comparator reports
`BYTE_IDENTICAL` for both compressed tick partitions. Its full keyed row comparison found 963,951
unchanged rows and zero revised, left-only, right-only, or callback-sequence-mismatched rows.

This passes the repeated runtime boundary smoke for the exact fourteen-day plan. It does not
authorize a multi-year acquisition, strategy fitting, model selection, or holdout access. Those
actions remain blocked by the resource/regime plan, private source-evidence manifest, derived-data
lineage, and later research gates.

## Gate decision

| Gate | Result | Evidence and implication |
| --- | --- | --- |
| Archive integrity | Pass | Both accepted private ZIPs have the expected tree and pass CRC testing. |
| Plan contract | Pass | Two fixed seven-day UTC partitions match the approved preflight hash. |
| Batch contract | Pass with warning | Every fail-closed check passes; application version is unavailable. |
| Partition 0 | Pass | 485,431 rows; bytes match all earlier one-week partitioned pulls. |
| Partition 1 | Pass | 478,520 rows; hashes, rows, range, and book invariants pass. |
| Adjacent boundary | Pass | One boundary checked with strict event-time increase. |
| Repeat boundary smoke | Pass | Distinct UUID batches are byte-identical in both tick partitions and row-identical on every stable key. |
| Source-evidence manifest | Blocked | Non-empty private source-document copies are still required. |
| Performance research | Blocked | Fourteen days do not provide adequate regime coverage. |

“Pass” means that the supplied acquisition is internally consistent for exporter and boundary
validation. It is not evidence of profitability, live execution quality, or future performance.

## Private evidence fingerprints

The raw ZIP, ticks, logs, screenshots, local paths, permission correspondence, and terms remain
outside Git. Only hashes and aggregate validation results are recorded.

### First acquisition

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

### Independent repeat

| Evidence | SHA-256 or value |
| --- | --- |
| Batch run ID | `c64094c6-d3cb-494e-9451-f98138300768` |
| Accepted private retry ZIP | `88c1070e6874c5716fc4dd74c6657bd132c3ffdc5761f79a76c985e6f9bd7115` |
| Final-console screenshot | `c082a64b1d5a0fc98a4e86d4cdf1fca67a595b25dfca74f560193d0fd2d0d454` |
| Acquisition-plan bytes | `a0dba65684567e09b65b6d4925c9bcdd88fc2f23bfd29f81d96580ca89d08933` |
| Semantic plan contract | `6cda63c923049f24a482abcef2feece9145535f7c132bba9d04f8dc4749e01c4` |
| Batch manifest | `f8531d4433d3f1bbb9fb4d7b13b7f56b6b3fcb38dbeef1894b0f21c5578abf3d` |
| Exporter log | `e5b3b088105f9185a5151b42f53eb1461ab7763bc62c82a8fd19a0e64b3a555b` |
| Partition 0 manifest | `9211fad81242ecb0f99e95d0f38cad4dbd12a88e8218729000410f75cc2b0be0` |
| Partition 0 compressed ticks | `a2a77bb1a0932fed54016ac2615e18f5e6c04318e407b92c0ccb85f68f8aa8cc` |
| Partition 0 decompressed ticks | `376ecf096d12ddb3082ced92dedfa75e06a4d8162303e8b82ea20dcf8f4a9e3a` |
| Partition 1 manifest | `ec3ce02b4251018280d2cac2c25fa2f884233994f106f6f287fb3518e4fb8d40` |
| Partition 1 compressed ticks | `6d07d0bb4ceb108048489d7c06569063011fd0328ee5d84c906d4325fb3cec67` |
| Partition 1 decompressed ticks | `4b4c3179015418d1596127a0fcfeb71e12f8c8d1562fe0f0d3a5c2619a8ed67b` |

The first upload of this repeat ZIP was a 12,582,912-byte truncated transport artifact with SHA-256
`b1362106fa7d3a59e9dad40d8ed7d1ceed3f963c16daf23c41deade289296e1c`. It was rejected before
extraction. The user re-zipped the unchanged UUID directory without rerunning JForex; the accepted
15,278,450-byte retry passes ZIP CRC testing and contains the complete expected tree.

## Validated batch profile

| Field | Result |
| --- | --- |
| Instrument | EUR/USD |
| Requested interval | `[2024-01-08T00:00:00Z, 2024-01-22T00:00:00Z)` |
| Partition days | 7 |
| First acquisition | 2026-07-22 21:23:38.599–21:23:50.702 UTC |
| Independent repeat | 2026-07-22 21:39:38.974–21:39:45.558 UTC |
| API version | 4.8.13 |
| JForex application version | `unknown` (warning) |
| Expected/validated partitions per batch | 2 / 2 |
| Total callback rows per batch | 963,951 |
| First event | 2024-01-08 00:00:01.384 UTC |
| Last event | 2024-01-21 23:59:59.168 UTC |
| Adjacent boundary pairs checked | 1 per batch |

| Partition | Callback rows | Compressed bytes | First event UTC | Last event UTC |
| --- | ---: | ---: | --- | --- |
| `p00000_20240108_20240115` | 485,431 | 7,707,494 | 2024-01-08 00:00:01.384 | 2024-01-14 23:59:59.980 |
| `p00001_20240115_20240122` | 478,520 | 7,575,733 | 2024-01-15 00:00:00.287 | 2024-01-21 23:59:59.168 |

The checked-in validator streamed every row in each batch and found no blocking schema, hash, path,
count, callback-sequence, timestamp-rendering, interval, ordering, instrument, numeric, volume,
crossed-book, partition-directory, or manifest-consistency error. Its only finding in either batch
was the existing `UNKNOWN_VERSION` warning. The API version remains recorded as 4.8.13.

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
inside that interval. KAIROS preserves it without filling or interpolation. All four JForex
partition instances reported `all_data_loaded=true` for their requested ranges.

## Partition 0 remains reproducible inside a larger plan

Partition 0 has compressed SHA-256
`a2a77bb1a0932fed54016ac2615e18f5e6c04318e407b92c0ccb85f68f8aa8cc`, exactly matching both
earlier one-week partitioned acquisitions in both two-partition runs. Its decompressed bytes also
match the two original plain-CSV JForex pilots. This confirms twice that requesting a following
partition did not alter the first partition's callback serialization or contents.

## Independent repeat comparison

The checked-in comparator first validated both batches, confirmed their semantic plan hashes were
equal, and then compared every partition. Compressed-byte identity is stronger than row-level
numeric equality; the keyed comparison was still executed and recorded as a separate guard.

| Comparison measure | Result |
| --- | ---: |
| Overall revision status | `BYTE_IDENTICAL` |
| Byte-identical partitions | 2 / 2 |
| Unchanged keyed rows | 963,951 |
| Revised keyed rows | 0 |
| First-batch-only keyed rows | 0 |
| Repeat-only keyed rows | 0 |
| Callback-sequence mismatches | 0 |
| Comparison findings | 0 |
| Revision gate | Pass |

The folders as wholes are intentionally not byte-identical: their UUIDs, acquisition timestamps,
exporter logs, batch manifests, and partition manifests preserve independent-run provenance. Their
acquisition plans are byte-identical, their semantic plan contract is identical, and both raw tick
partitions are byte-identical.

## Remaining blockers and next gate

The batch remains `performance_research_ready=false` with these blockers:

- `SOURCE_EVIDENCE_MANIFEST_REQUIRED`;
- `REGIME_COVERAGE_REVIEW_REQUIRED`; and
- `DERIVED_DATASET_MANIFEST_REQUIRED` after an approved larger acquisition.

No further JForex run is approved yet. The next work package is a no-download review that fixes the
exact historical interval, private storage budget, regime-coverage target, and sealed final-holdout
boundary. The private permission, Terms of Use, and historical-export documents must also be frozen
into and pass the source-evidence manifest. Only after those decisions are recorded may KAIROS
preflight and authorize two independent large acquisitions.
