# Dukascopy JForex partitioned one-week pilot validation

> Historical pilot evidence. Its scoped false readiness state and blocker list must remain
> unchanged, but its next-action language is superseded. Do not rerun JForex, the acquisition, or
> production validation. See the
> [final Foundation reconciliation](dukascopy-final-foundation-reconciliation-2026-08-11.md).

## Technical decision

Two private runtime acquisitions from `KairosPartitionedTickExporter` pass the KAIROS batch
contract. JForex compiled the checked-in source successfully, ran it only in the demo environment,
reported `allPartitionsLoaded=true` twice, completed the expected single partition in each run, and
stopped itself.

Both gzip payloads are byte-identical to one another and expand to bytes that are exactly identical
to both earlier official-JForex pilot acquisitions. The partitioned exporter therefore changed
storage and audit controls without changing a single callback row. The runtime-compatibility and
repeated-partitioned-batch gates pass; the multi-partition-boundary gate has not yet been exercised.

No multi-year acquisition, strategy fitting, model selection, or holdout access is authorized by
this result.

## Gate decision

| Gate | Result | Evidence and implication |
| --- | --- | --- |
| JForex compilation | Pass | The exact checked-in class compiled successfully in JForex demo. |
| Controlled runtime | Pass | The strategy stopped after one seven-day partition and reported full loading. |
| Archive integrity | Pass | The ZIP is unencrypted, has no traversal/link entries, and passes CRC testing. |
| Batch contract | Pass with warning | All fail-closed checks pass; the application version property is unavailable. |
| Cross-exporter row identity | Pass | Decompressed bytes equal both earlier 485,431-row official-JForex files. |
| Runtime partition boundary | Not exercised | A one-partition pilot has no adjacent boundary pair. |
| Repeat partitioned acquisition | Pass | Two distinct UUID batches independently pass. |
| Historical-revision comparison | Pass | The partition is byte-identical across both runs. |
| Source-evidence manifest | Blocked | The current workspace PDF copies are zero-byte placeholders; originals remain private. |
| Performance research | Blocked | One week has inadequate regime coverage and is not performance evidence. |

Here, “pass” means that the supplied acquisition is internally consistent for exporter
validation. It is not evidence of profitability, live execution quality, or future performance.

## Private evidence fingerprints

The raw ZIP, extracted ticks, logs, screenshots, local paths, permission correspondence, and terms
remain outside Git. Only cryptographic fingerprints and aggregate validation results are recorded.

| Evidence | SHA-256 or value |
| --- | --- |
| First batch run ID | `23162d21-5b9b-49e5-81e4-4d5b3eb64d9b` |
| First private ZIP | `62d13ac8b2ba150011851d66a3bb247ed19cffa1cdd5dce38681faa261e8f967` |
| Compile-success screenshot | `4c7d0aa3df6cf0061c25d9d49d9300b39cb568b106de3f286da670a0fbdb5fbb` |
| First stopped-strategy screenshot | `fb99473d39ed65026dcd04b2dcbb41318278535dff74d008e751e277db60107d` |
| First final-console screenshot | `f213b4dd5d936822053e5befd1c6d446cfc365f7346d52117ee07534d5597c24` |
| Second batch run ID | `11c0f76a-0251-4e10-8f08-99207f92a18a` |
| Second private ZIP | `14174f5c64d2fab3b075cb3745774a33da5eeaa2cad936c99a72c9101c5409e9` |
| Second stopped-strategy screenshot | `fab66e2d69019dee7c77cde0deb1853d607e8c6162f001c2c0883d401beb05a9` |
| Second final-console screenshot | `4739c1b5c7a06b02fc081f2ef9cbc2df462d1baf68927acd7447fa0805161f81` |
| Acquisition-plan bytes | `bd0d0da5670ce1af1c8166887daff30e3e3d396bda85ec51dff44517b3b3e1c8` |
| Semantic plan contract | `7bcb88c83e8958b7605e3e8cdaf9b40535915e7dad4d940a29a903053e4c61c5` |
| First batch manifest | `b255e6c902fa48a6b0bbe8f5212cf0fd966af7cebbe060bb2299094a1bd73c43` |
| Second batch manifest | `8d217969bfcc9cf8e3000166ebb934e39f6ff28db422631827834a2c723a291c` |
| First partition manifest | `8aafce25a2baf2a45ec8a0e82caea75a2ff01509709dff86ed3ae99c1b5e6717` |
| Second partition manifest | `9d9ca1d7c50b9c94925c23d82f0b05ff23c904ba99247b150e4590fd90690250` |
| Compressed tick payload | `a2a77bb1a0932fed54016ac2615e18f5e6c04318e407b92c0ccb85f68f8aa8cc` |
| Decompressed tick payload | `376ecf096d12ddb3082ced92dedfa75e06a4d8162303e8b82ea20dcf8f4a9e3a` |

## Validated batch profile

| Field | First run | Second run |
| --- | --- | --- |
| Instrument | EUR/USD | EUR/USD |
| Requested interval | `[2024-01-08, 2024-01-15)` UTC | Same |
| Partition scheme | One fixed seven-day UTC partition | Same |
| Partition ID | `p00000_20240108_20240115` | Same |
| Acquisition start | 2026-07-22 20:28:32.229 UTC | 2026-07-22 21:06:27.718 UTC |
| Acquisition finish | 2026-07-22 20:28:38.592 UTC | 2026-07-22 21:06:34.018 UTC |
| API version | 4.8.13 | 4.8.13 |
| JForex application version | `unknown` (warning) | `unknown` (warning) |
| Callback rows | 485,431 | 485,431 |
| First event | 2024-01-08 00:00:01.384 UTC | Same |
| Last event | 2024-01-14 23:59:59.980 UTC | Same |
| `ticks.csv.gz` bytes | 7,707,494 | 7,707,494 |
| Loaded partitions | 1 of 1 | 1 of 1 |
| Adjacent boundary pairs checked | 0 | 0 |

The checked-in validator streamed every row in each run and found no blocking schema, hash, path,
count, callback-sequence, timestamp-rendering, interval, ordering, instrument, numeric, volume,
crossed-book, or manifest-consistency error. Its only finding in each run was `UNKNOWN_VERSION` for
the JForex application version. The API version remains recorded as 4.8.13, so the warning is
preserved rather than silently replaced with a guessed application version.

## The new exporter preserved every callback byte

The two original one-week acquisitions and both decompressed partitioned acquisitions have the same
eight-column header, 485,431 data rows, and exact file hash:

| Acquisition | Tick serialization | Decompressed SHA-256 |
| --- | --- | --- |
| Original run `9c884cb7-8c09-4770-bc5a-3bc49fef0552` | Plain UTF-8 CSV | `376ecf…f4a9e3a` |
| Original run `100601be-e755-459b-842c-d7b96405c6d2` | Plain UTF-8 CSV | `376ecf…f4a9e3a` |
| Partitioned run `23162d21-5b9b-49e5-81e4-4d5b3eb64d9b` | Gzip UTF-8 CSV | `376ecf…f4a9e3a` |
| Partitioned run `11c0f76a-0251-4e10-8f08-99207f92a18a` | Gzip UTF-8 CSV | `376ecf…f4a9e3a` |

This is stronger than a semantic comparison: headers, numeric rendering, callback order, line
endings, and every row byte agree after decompression. The two partitioned pulls extend the evidence
to four matching observations during 2026-07-22. This cannot prove that the provider will never
revise history.

## Repeat comparison passes without a historical revision

The checked-in comparator validated both batches first, required distinct UUIDs, confirmed an
identical plan contract, and then compared the partition payloads:

| Comparison field | Result |
| --- | --- |
| Status | `BYTE_IDENTICAL` |
| Byte-identical partitions | 1 |
| Unchanged keyed rows | 485,431 |
| Revised keyed rows | 0 |
| First-run-only keyed rows | 0 |
| Second-run-only keyed rows | 0 |
| Callback-sequence mismatches | 0 |
| Comparison passed | `true` |
| Revision gate passed | `true` |

## Remaining blockers and next gate

The comparison remains `performance_research_ready=false` with these blockers:

- `SOURCE_EVIDENCE_MANIFEST_REQUIRED`;
- `REGIME_COVERAGE_REVIEW_REQUIRED`; and
- `DERIVED_DATASET_MANIFEST_REQUIRED`.

The next approved external action is one controlled two-partition boundary smoke covering
`[2024-01-08T00:00:00Z, 2024-01-22T00:00:00Z)` with seven-day partitions. KAIROS must validate the
two individual partition files and their adjacent boundary before approving its repeat run or any
large-range decision.

The no-download preflight passes with partitions `p00000_20240108_20240115` and
`p00001_20240115_20240122`. Its semantic plan contract SHA-256 is
`6cda63c923049f24a482abcef2feece9145535f7c132bba9d04f8dc4749e01c4`.

The existing permission, Terms, and historical-export documentation were reviewed earlier and are
fingerprinted in the intake decision. Their current scratch copies are zero-byte placeholders, so
the new private evidence-manifest contract cannot honestly be marked complete from this workspace.
The original non-empty files must be retained or re-exported privately before that gate can pass.
