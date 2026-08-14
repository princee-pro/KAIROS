# Dukascopy intake review - opened 2026-07-18, revised 2026-07-22

> Historical decision record. The pilot, scalable acquisitions, materialization, validation, regime
> review, and SEALED commitment described as future gates below all have later evidence. Do not use
> this record as authority to rerun JForex or any production gate. See the
> [final Foundation reconciliation](dukascopy-final-foundation-reconciliation-2026-08-11.md).

## Decision

**Permission gate passed for the private research uses described in the user's request. Technical
evidence gate remains blocked.** An official JForex API pilot may now be acquired and evaluated, but
the supplied one-hour website CSVs must not be promoted into a KAIROS research dataset.

This is a conservative project decision, not legal advice. Dukascopy Support replied from
`support@dukascopy.com` on 2026-07-21 at 10:27:43 UTC to the user's detailed permission request. The
request expressly covered automated EUR/USD BID/ASK acquisition, retaining immutable originals,
building a private local database, creating derived research artifacts, keeping private hashes and
metadata in GitHub, and retaining data for reproducibility. The reply stated:

> At the moment, publicly available data has no limitations regarding usage.

Support also directed the user to Dukascopy's official Strategy API documentation. KAIROS treats
that direct reply to the enumerated request as the written permission previously required for this
private project. The message remains privately preserved in the user's Gmail account; it and the
raw provider material are not committed to GitHub.

This acceptance is deliberately narrower than the reply:

- acquire data only through the official JForex Strategy API path supplied by Support;
- keep source data, credentials, account identifiers, terms captures, and correspondence private;
- commit only code, aggregate validation results, manifests, and cryptographic hashes;
- do not redistribute raw or reconstructed Dukascopy data;
- identify Dukascopy as the source in private manifests and research records; and
- re-review permission if Dukascopy's terms, API, or Support guidance changes.

## Evidence supplied and verified

The user supplied the following non-email files. They are retained outside Git and identified here
by SHA-256:

| Evidence | SHA-256 |
| --- | --- |
| `EUR-USD_1Tick_ASK_2024-01-08_00_00-00_00_Etc_UTC.csv` | `2c325ade3bb44840a222962fb7964af6d661136ff16ce83d6e6b361f33a6be64` |
| `EUR-USD_1Tick_BID_2024-01-08_00_00-00_00_Etc_UTC.csv` | `da91ad818eecbc8c133cca0266842dcad8734dd74e8f7d6a5c177e6e41c3ba22` |
| `Forex Historical Data Export__ Dukascopy Bank SA.pdf` | `1dd527ff663cd6e7885ba4db786368ed1024938eea713dbe5c0ec0c8833dc332` |
| `Terms of Use __ Dukascopy Bank SA.pdf` | `b6598dd4396d8f3e22bfbfa5dc90b2d05d5c2901bd40c19d4127d83c6aac451d` |
| BID export-settings screenshot | `3778c052fedc9b75d15e38b6a0717f6f660c80d59777bfa0898f94fe193a1b36` |
| ASK export-settings screenshot | `5ad1799e34bc1fef13fc96cefd02614535d234a044d859744ab82955772a0270` |

The screenshots show EUR/USD, period `1 Tick`, 2024-01-08 at 00:00, timezone UTC, and separate BID
and ASK downloads. The captured Historical Data Export page describes free CSV exports for analysis
and backtesting. The captured Terms of Use motivated the original hold; the later direct Support
reply resolves that permission hold for the specifically described private project.

The initial PDF copy of the Support email arrived empty and was rejected. On 2026-07-29 the user
supplied a complete 115,130-byte replacement. It opens as one unencrypted page, visibly contains the
Support reply and the enumerated request, and has SHA-256
`60795a374b90edca97d3d42c0f763cde8d7f1c7258c7e8c25791ca6a6d4d199d`. Together with the existing
Terms and export-documentation PDFs, the private evidence manifest validates all three files with
zero findings. Its evidence-contract SHA-256 is
`b82a9ecd46a6185886457cea2ad7f4c4db1557f941923bbd27d21170d4b44b39`. The email, PDFs, and manifest
remain private and outside Git.

## Format-only findings for the website CSV sample

No KAIROS dataset was created. A read-only inspection of the two CSV files found:

- 1,229 BID rows and 1,229 ASK rows, spanning `2024-01-08T00:00:01+00:00` through
  `2024-01-08T00:59:32+00:00`;
- identical, nondecreasing timestamp sequences across both sides;
- `Etc/UTC, Open, High, Low, Close, Volume` columns, with OHLC equal on every row as expected for
  this tick export;
- no non-positive volumes, crossed quotes, or locked quotes when rows are paired in file order;
- observed row-paired spreads from 0.00001 to 0.00006, with median 0.00003;
- timestamps only to one-second precision: 521 rows repeat a timestamp, 302 seconds contain multiple
  rows, and one second contains as many as seven rows;
- 240 excess exact duplicate BID rows and 59 excess exact duplicate ASK rows; and
- no provider schema, sequence identifier, original receipt timestamp, revision policy, or
  point-in-time availability semantics supplied with the export.

Identical timestamp sequences make row-order pairing plausible, but not source-documented. The
one-second timestamp precision and missing sequence identifier prevent a defensible deterministic
tie-break. Missing receipt/availability and revision semantics independently block KAIROS's
point-in-time gate. The two files also cover only one hour, not the requested one-week pilot.

## Why the official API is the approved acquisition path

Dukascopy's official JForex documentation provides a single tick callback containing time, best
ask, best bid, ask volume, and bid volume. This removes the unsafe row-pairing assumption created by
separate website CSVs. Its asynchronous `IHistory.readTicks` API streams large intervals without
keeping every tick in memory, and its interval endpoint includes a tick exactly at the requested end
time. Official examples format tick times with milliseconds.

References:

- [Strategy API documentation](https://www.dukascopy.com/wiki/en/development/strategy-api/)
- [Historical tick guide](https://www.dukascopy.com/wiki/en/development/strategy-api/historical-data/history-ticks/)
- [`IHistory.readTicks` API](https://www.dukascopy.com/client/javadoc3/com/dukascopy/api/IHistory.html#readTicks-com.dukascopy.api.Instrument-long-long-com.dukascopy.api.LoadingDataListener-com.dukascopy.api.LoadingProgressListener-)
- [`LoadingDataListener.newTick` fields](https://www.dukascopy.com/client/javadoc/com/dukascopy/api/LoadingDataListener.html#newTick-com.dukascopy.api.Instrument-long-double-double-double-double-)

The API documentation does **not** establish original publication/receipt time, correction history,
or immutability of old ticks. KAIROS must therefore record acquisition time, API/JForex version,
requested interval, callback order, source hash, and any re-download comparison. A historical event
cannot be assigned a fabricated original receipt time.

## Approved next step

Acquire exactly one official API pilot for EUR/USD from `2024-01-08T00:00:00Z` through
`2024-01-15T00:00:00Z`, using half-open KAIROS bounds by requesting an inclusive API end of
`2024-01-14T23:59:59.999Z`. Export each callback as one paired record containing:

1. callback sequence number in the order delivered;
2. event time as the original API `long` plus an ISO-8601 UTC rendering;
3. best bid and ask;
4. bid and ask volume;
5. instrument and source identity; and
6. acquisition run identifier and acquisition timestamp in a separate manifest.

Do not use the unofficial `.bi5` script, do not use the one-hour website CSVs as research evidence,
do not share credentials, and do not commit raw ticks. After the official API pilot is supplied,
KAIROS must hash the immutable files, validate callback ordering, timestamps, duplicates, gaps,
crossed quotes, spread distribution, completeness, rerun stability, and availability policy. Only a
passed report may unlock real-market candidate research; it cannot by itself unlock Checkpoint 0.5.
