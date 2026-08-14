# Dukascopy JForex multi-year acquisition preflight

## Decision state

**Both multi-year acquisitions are complete; strict raw validation failed both on the same
independently reproduced source anomaly.** The clean-host, native-NTFS storage, reversible route,
routed smoke, range, holdout, capacity, and private-evidence gates passed before launch. Each
unchanged-exporter run completed 574 partitions and 304,218,623 callbacks. Two targeted
repeats—including one after a JForex cache purge—also reproduced the affected partition
byte-for-byte. ADR-0009 permits only a fingerprint-bound derived exclusion after local
adjudication. Both adjudications passed against the exact frozen scope, and the ADR-0010 logical
lineage remains frozen. The quarantine-aware comparison subsequently passed with all 574
partitions byte-identical. The ADR-0011 canonical-source decision then passed read-only verification
on 2026-08-08 as an exact `LEGACY_WINDOWS_CRLF_EQUIVALENT` file. This historical acquisition
preflight is superseded for current status by the
[post-materialization validation handoff](dukascopy-canonical-materialization-validation-handoff-2026-08-11.md).

This is an acquisition and evidence plan, not a claim that EUR/USD is predictable or profitable.
The final holdout remains unopened, and no pilot data may be used to fit, tune, rank, or promote a
strategy.

## Approved immutable interval

| Field | Approved value |
| --- | --- |
| Instrument | EUR/USD |
| Source | Official Dukascopy JForex `IHistory.readTicks` |
| Overall interval | `[2015-01-05T00:00:00.000Z, 2026-01-05T00:00:00.000Z)` |
| Partition scheme | Fixed seven-day UTC partitions |
| Partition count | 574 |
| Expected independent acquisitions | 2, with different UUIDs |
| Locked semantic plan hash | `3c9bc52145942fcbb6d3d60679a9cf3d12c3812a251682abd1a92ddc5b7a8478` |
| Authorization | Both runs complete; no further acquisition authorized |

The checked-in planner accepts this interval and produces exactly adjacent Monday-to-Monday
partitions. The first partition is `p00000_20150105_20150112`; the final partition is
`p00573_20251229_20260105`. The planner was regenerated on 2026-07-29 and reproduced the same
574 partitions and semantic plan hash.

## Predeclared chronological roles

| Role | Half-open interval | Weeks | Permitted use before final review |
| --- | --- | ---: | --- |
| Development | `[2015-01-05, 2024-01-01)` | 469 | Feature design, inner selection, expanding walk-forward folds |
| Pre-holdout validation | `[2024-01-01, 2025-01-06)` | 53 | Outer diagnostics and policy decisions; never final promotion evidence |
| Sealed final holdout | `[2025-01-06, 2026-01-05)` | 52 | Integrity/hash quarantine only until an explicit final-review opening |

The January 2024 pilot lies in the declared pre-holdout block, not the final holdout. Its prior
inspection therefore cannot contaminate the proposed final block. The boundaries are aligned to
the acquisition grid, so no weekly partition is split across roles.

The eleven-year span is intended to support empirical coverage of different volatility, spread,
liquidity, trend, and stress conditions. Regime labels must still be calculated causally from the
licensed data. Calendar event names may be used only as descriptive audit context, never as a
shortcut for feature construction or as proof of adequate coverage.

## Storage estimate

The estimate is based on the accepted two-week smoke: 15,283,227 compressed tick bytes, or about
7.64 MB per observed week. Actual historical activity and compression ratios vary, so these are
planning estimates rather than quotas.

| Storage item | Estimated size |
| --- | ---: |
| One 574-week gzip acquisition | 4.39 GB (4.09 GiB) |
| Two immutable gzip acquisitions | 8.77 GB (8.17 GiB) |
| Both ZIP transfers plus both extracted gzip trees | 17.55 GB (16.34 GiB) |
| Two fully expanded raw CSV streams, if retained | 43.57 GB (40.58 GiB) |
| Required free space on the target drive | At least 50 GB |
| Preferred free space for derived data and safe working headroom | 100 GB or more |

KAIROS should normally retain gzip partitions and stream them during validation instead of keeping
expanded CSV copies. The 50 GB minimum assumes temporary files are cleaned only after their hashes
and accepted private copies are verified. Less than 50 GB blocks the plan or requires a separately
reviewed external drive.

The user's storage evidence reports:

| Drive | Used | Free | Decision |
| --- | ---: | ---: | --- |
| `C:` | Historical pre-reinstall observation | Historical pre-reinstall observation | Prohibited as the authoritative large-acquisition target |
| Dedicated Seagate volume | 0.13 GB after NTFS preparation | 931.38 GB before acquisition | Native NTFS route passed; authoritative private target |

The private storage-evidence screenshot has SHA-256
`a2b91d6fe68a345075ee7e1ae7c10e882b9a6db90f9e779efa4c5ee4906951ba`. The screenshot remains
outside Git. The approved routing design and next read-only Windows check are recorded in the
[external-drive routing gate](dukascopy-jforex-storage-routing-2026-07-29.md).

## Private source-evidence freeze

The complete permission PDF opens as one unencrypted page and contains Dukascopy Support's direct
reply to the user's enumerated private-research request. KAIROS records the reply conservatively:
the provider stated that publicly available data currently has no usage limitations and directed the
user to the Strategy API, but did not answer every requested technical-semantic question.

The three private files were frozen and validated together on 2026-07-29:

| Role | Size | SHA-256 |
| --- | ---: | --- |
| Provider permission | 115,130 bytes | `60795a374b90edca97d3d42c0f763cde8d7f1c7258c7e8c25791ca6a6d4d199d` |
| Terms of Use | 210,866 bytes | `b6598dd4396d8f3e22bfbfa5dc90b2d05d5c2901bd40c19d4127d83c6aac451d` |
| Historical-export documentation | 168,537 bytes | `1dd527ff663cd6e7885ba4db786368ed1024938eea713dbe5c0ec0c8833dc332` |

The private manifest validation verified all three files with zero findings. Its evidence-contract
SHA-256 is `b82a9ecd46a6185886457cea2ad7f4c4db1557f941923bbd27d21170d4b44b39`.
The PDFs and manifest remain outside Git. This is an evidence-integrity pass, not legal advice.

## Gates before either large run

| Gate | Current state | Pass condition |
| --- | --- | --- |
| Exporter compilation | Pass | Existing exact source remains unchanged and compiled |
| One-week repeat | Pass | Two byte-identical independent partitioned batches |
| Two-partition boundary repeat | Pass | Two byte-identical partitions; 963,951 unchanged keyed rows; clean boundary |
| Private source evidence | Pass | Three non-empty documents frozen; manifest validates with zero findings |
| Target-drive capacity | Pass | `E:` has 931.47 GB free; `C:` is explicitly prohibited |
| Range and role review | Pass | User accepted the exact interval and three chronological roles |
| External-drive route | Pass | Clean host, native NTFS, junction probe, and routed smoke passed |
| First large acquisition | Complete; raw fail | 574 partitions and all boundaries present; one bounded source anomaly found |
| Source-anomaly adjudication | Pass | Exact ADR-0009 registry, fingerprints, counts, and interval all matched |
| Pre-holdout logical lineage | Pass | 522 included partitions; exact 5,536-row exclusion; 52 holdout partitions absent |
| Second large acquisition | Complete; raw fail | Same 574 partitions, callbacks, boundaries, and registered anomaly |
| Second anomaly adjudication | Pass | Exact ADR-0009 registry, fingerprints, counts, and interval all matched |
| Two-run revision comparison | Pass | All 574 immutable payloads are byte-identical under independently rechecked adjudications |
| Canonical-source verification | Pass | Exact decision SHA and legacy CRLF serialization verified read-only |

## Holdout quarantine rules

- Predeclare the final-holdout interval before acquisition, as above.
- Do not open final-holdout tick partitions in spreadsheets, charts, notebooks, or exploratory code.
- Validators may stream them only for schema, integrity, range, ordering, book, and repeat-revision
  checks; they must not calculate strategy features, labels, returns, or performance.
- Derived development manifests must exclude partitions 522–573.
- A final-holdout dataset receives its own immutable manifest and write-once ledger commitment.
- Opening it later requires a separately reviewed purpose and produces the irreversible audit record
  required by the Foundation 0.4 holdout controls.

## Historical next external handoff

Keep JForex closed. Preserve both full batches, all targeted evidence packages, both passed
adjudication reports, the comparison, frozen lineage plan, and verified canonical decision
unchanged. Pull the reviewed branch and run only the exact-commit, read-only preflight in the
[canonical materialization preflight](dukascopy-canonical-materialization-preflight-2026-08-08.md).
Do not run the production materializer, edit raw rows, weaken the validator, impute the anomaly,
inspect holdout performance, or treat adjudication or repeatability as evidence of profitability.

Those instructions record the boundary before materialization authorization and are not a current
request to rerun either entry point. The production dataset and independent validation later passed;
at the later materialization-handoff stage only `REGIME_COVERAGE_REVIEW_REQUIRED` and
`SEALED_HOLDOUT_COMMITMENT_REQUIRED` remained. Reviewed production evidence subsequently closed
both. The separate final readiness attestation was subsequently created and independently reviewed
as contract-valid, closing the last Foundation blocker only for
`CANONICAL_PRE_HOLDOUT_PERFORMANCE_RESEARCH_ONLY`. See the
[final Foundation closure record](dukascopy-foundation-closure-2026-08-14.md).
