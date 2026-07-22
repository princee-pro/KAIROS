# Dukascopy JForex multi-year acquisition preflight

## Decision state

**Proposed; no download authorized.** The repeated one-week and two-partition runtime gates pass,
but KAIROS must confirm private storage capacity and freeze the source-evidence manifest before the
user starts either large JForex run.

This is an acquisition and evidence plan, not a claim that EUR/USD is predictable or profitable.
The final holdout remains unopened, and no pilot data may be used to fit, tune, rank, or promote a
strategy.

## Proposed immutable interval

| Field | Proposed value |
| --- | --- |
| Instrument | EUR/USD |
| Source | Official Dukascopy JForex `IHistory.readTicks` |
| Overall interval | `[2015-01-05T00:00:00.000Z, 2026-01-05T00:00:00.000Z)` |
| Partition scheme | Fixed seven-day UTC partitions |
| Partition count | 574 |
| Expected independent acquisitions | 2, with different UUIDs |
| Proposed semantic plan hash | `3c9bc52145942fcbb6d3d60679a9cf3d12c3812a251682abd1a92ddc5b7a8478` |
| Authorization | Blocked pending the gates below |

The checked-in planner accepts this interval and produces exactly adjacent Monday-to-Monday
partitions. The first partition is `p00000_20150105_20150112`; the final partition is
`p00573_20251229_20260105`.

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

## Gates before either large run

| Gate | Current state | Pass condition |
| --- | --- | --- |
| Exporter compilation | Pass | Existing exact source remains unchanged and compiled |
| One-week repeat | Pass | Two byte-identical independent partitioned batches |
| Two-partition boundary repeat | Pass | Two byte-identical partitions; 963,951 unchanged keyed rows; clean boundary |
| Private source evidence | Blocked | Non-empty permission, terms, and export-documentation files freeze and validate |
| Target-drive capacity | Blocked | User confirms at least 50 GB free; 100 GB preferred |
| Range and role review | Proposed | Exact interval and three chronological roles are accepted without inspecting holdout outcomes |
| Large-run authorization | Blocked | All preceding gates pass and an explicit run card is issued |

## Holdout quarantine rules

- Predeclare the final-holdout interval before acquisition, as above.
- Do not open final-holdout tick partitions in spreadsheets, charts, notebooks, or exploratory code.
- Validators may stream them only for schema, integrity, range, ordering, book, and repeat-revision
  checks; they must not calculate strategy features, labels, returns, or performance.
- Derived development manifests must exclude partitions 522–573.
- A final-holdout dataset receives its own immutable manifest and write-once ledger commitment.
- Opening it later requires a separately reviewed purpose and produces the irreversible audit record
  required by the Foundation 0.4 holdout controls.

## Exact next external handoff

Do not run JForex. On the Windows computer that stores
`C:\Users\princ\JForex4\Strategies\files\KAIROS`, open PowerShell and run:

```powershell
Get-PSDrive -Name C | Select-Object Name,@{Name='UsedGB';Expression={[math]::Round($_.Used / 1GB,2)}},@{Name='FreeGB';Expression={[math]::Round($_.Free / 1GB,2)}}
```

Return the printed result or a screenshot. Also attach a complete, non-empty PDF of the Dukascopy
permission response; the earlier attachment available to this workspace has zero bytes. Do not send
credentials, account identifiers, or API tokens.

After those two inputs pass, KAIROS can freeze the private evidence, lock the plan, and issue a
separate step-by-step run card. Until then, the JForex parameters must remain unchanged and no
multi-year acquisition is approved.
