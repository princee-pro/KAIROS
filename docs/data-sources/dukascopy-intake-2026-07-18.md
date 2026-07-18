# Dukascopy intake review - 2026-07-18

## Decision

**Rejected pending explicit written permission.** Do not automate further downloads, ingest these
files into a KAIROS research database, commit the raw files or captured terms to GitHub, or use this
source for model evidence.

This is a conservative project decision, not legal advice. The Terms of Use captured by the user on
2026-07-18 permit downloaded material only for the user's personal, non-commercial use. The same
terms state that website information may not be used to construct a database and prohibit automated
tools from accessing or acquiring website data without Dukascopy's prior express written consent.
Those restrictions conflict with the proposed automated downloader and KAIROS's append-only research
store.

## Supplied evidence

The user supplied the following files. They are retained outside Git and identified here by SHA-256:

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
and backtesting. The captured Terms of Use remain controlling for this intake decision.

## Format-only findings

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

Identical timestamp sequences make row-order pairing plausible, but not yet source-documented. The
one-second timestamp precision and missing sequence identifier require an explicit deterministic
tie-break and a documented proof that file order is source order. Missing receipt/availability and
revision semantics independently block KAIROS's point-in-time gate.

## Permission required to reconsider Dukascopy

Obtain written confirmation from Dukascopy that the user may, for a private non-commercial research
project:

1. download the specified historical EUR/USD BID/ASK data, including by an automated client;
2. retain the original files and construct a local research database;
3. transform the data into derived features, labels, simulations, and aggregate reports;
4. store private integrity hashes and source metadata in GitHub while keeping raw data private;
5. retain the data for reproducibility; and
6. use file order as quote sequence when multiple rows share a timestamp, or receive documentation
   of the correct sequence semantics.

The confirmation must also identify the applicable license, permitted retention period, attribution
requirements, redistribution restrictions, timestamp definition, timezone, correction/revision
policy, and whether historical files can change after first publication.

## Safe next step

Do not run the proposed `.bi5` downloader. Either obtain the written permission above or supply a
different provider agreement that expressly permits automated acquisition, local database storage,
private research transformations, and reproducible retention. The sealed holdout remains unopened
and Checkpoint 0.5 remains locked.
