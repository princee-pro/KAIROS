# Dukascopy JForex pilot acquisition contract

> Historical pilot contract. Both pilot acquisitions and all later scalable acquisitions are
> complete; do not run this exporter or validator again. The commands and approvals below preserve
> the original evidence procedure, not current authority. See the
> [final Foundation reconciliation](dukascopy-final-foundation-reconciliation-2026-08-11.md).

## Purpose and boundary

This document defines the only approved Dukascopy data handoff for KAIROS Foundation 0.4. It is a
historical-data export, not a trading integration. The acquisition component must never request an
engine, inspect an account, read order history, submit an order, or store credentials.

Use the checked-in historical-only exporter and instructions under
[`tools/dukascopy-jforex/`](../../tools/dukascopy-jforex/). It writes to JForex's approved private
files directory, creates a fresh UUID directory per run, and stops itself after the fixed pilot.

The user must never send a password, token, demo-account identifier, or live-account identifier to
KAIROS, ChatGPT, Codex, GitHub, or a raw-data folder. Authentication, if required by JForex, remains
inside the user's local JForex installation.

## Pilot interval

| Field | Required value |
| --- | --- |
| Instrument | EUR/USD |
| Data | Historical ticks, paired best BID and ASK |
| KAIROS interval | `[2024-01-08T00:00:00Z, 2024-01-15T00:00:00Z)` |
| JForex API request | `from=2024-01-08T00:00:00.000Z`, `to=2024-01-14T23:59:59.999Z` |
| Timezone | UTC |
| Transformations | None: no aggregation, interpolation, smoothing, deduplication, or gap filling |

The one-millisecond end adjustment is required because the official JForex interval is inclusive at
both ends while the KAIROS research interval is half-open.

## Required private handoff files

Place the following files together outside Git:

```text
data/raw/eur_usd/dukascopy/jforex-pilot-2024-01-08/
  <FIRST-ACQUISITION-UUID>/
    ticks.csv
    acquisition-manifest.json
    exporter.log
  <SECOND-ACQUISITION-UUID>/
    ticks.csv
    acquisition-manifest.json
    exporter.log
  permission-email.pdf
  terms-of-use.pdf
```

Only `ticks.csv`, `acquisition-manifest.json`, and `exporter.log` need to be newly generated. The
permission email and terms capture are private evidence copies. If files are attached directly in
ChatGPT Work instead, keep the same descriptive names; KAIROS can construct the private folder in
its scratch workspace.

## Exact tick schema

`ticks.csv` must be UTF-8 with this header and no additional columns:

```text
callback_sequence,event_time_epoch_ms,event_time_utc,instrument,bid,ask,bid_volume,ask_volume
```

Rules:

- `callback_sequence` starts at `1` and increments by exactly one in callback delivery order;
- `event_time_epoch_ms` is the unmodified JForex callback `time` value;
- `event_time_utc` is a lossless UTC rendering of that same value with millisecond precision;
- `instrument` is exactly `EUR/USD`;
- numeric values preserve the callback values without rounding; and
- every CSV row is written before the next callback is processed.

`callback_sequence` records delivery order; it must not be represented as a provider-issued market
sequence. KAIROS will keep those meanings separate.

## Acquisition manifest schema

`acquisition-manifest.json` must contain:

```json
{
  "schema_version": "dukascopy_jforex_acquisition.v1",
  "source": "dukascopy-jforex-history",
  "instrument": "EUR/USD",
  "acquisition_run_id": "<generated UUID>",
  "requested_from_utc": "2024-01-08T00:00:00.000Z",
  "requested_to_inclusive_utc": "2024-01-14T23:59:59.999Z",
  "acquisition_started_utc": "<actual UTC timestamp>",
  "acquisition_finished_utc": "<actual UTC timestamp>",
  "jforex_version": "<displayed version>",
  "jforex_api_version": "<displayed or build version>",
  "all_data_loaded": true,
  "callback_count": 0,
  "ticks_csv_sha256": "<64 lowercase hexadecimal characters>",
  "notes": "Unmodified IHistory.readTicks callback stream; no aggregation or gap filling."
}
```

`acquisition_run_id` must be a newly generated UUID. `callback_count` must be replaced with the
actual count. The two version values must be factual; use `"unknown"` rather than guessing.
`all_data_loaded` must come from the JForex loading-finished callback. If it is false, the pilot is
incomplete and must not be ingested.

## Export log requirements

`exporter.log` must record:

- start and finish UTC timestamps;
- requested interval and instrument;
- callback count;
- the loading progress result, including `allDataLoaded`;
- the first and last event timestamp;
- any error, cancellation, retry, or JForex warning; and
- the SHA-256 stored in the manifest.

The log must not contain authentication or account information.

## KAIROS acceptance gate

The future importer must fail closed unless all of the following pass:

1. manifest schema and source identity match this contract;
2. `ticks.csv` hash and row count match the manifest;
3. every callback sequence is present exactly once and strictly increments;
4. epoch and ISO timestamps agree exactly and stay inside the pilot interval;
5. event times never regress in callback order;
6. all quotes and volumes are finite and positive, with `bid <= ask`;
7. duplicates, gaps, weekend closure, and spread outliers are reported without silent repair;
8. acquisition and provider versions are recorded;
9. a second acquisition is compared by key and hash to detect historical revisions; and
10. the point-in-time availability policy is explicitly approved before the data reaches features,
    labels, simulation, or model selection.

A technically valid file is still not evidence of profitability. It only permits the next quality
and leakage review.

Run the checked-in validator from the KAIROS repository root after the private files are present:

```bash
uv run python scripts/validate_dukascopy_pilot.py \
  data/raw/eur_usd/dukascopy/jforex-pilot-2024-01-08/<RUN>/ticks.csv \
  data/raw/eur_usd/dukascopy/jforex-pilot-2024-01-08/<RUN>/acquisition-manifest.json
```

Exit code `0` means only that the acquisition contract passed. The JSON report intentionally keeps
`research_ready` false until the second acquisition is compared and the point-in-time availability
policy is approved.

Compare two separately generated acquisitions with:

```bash
uv run python scripts/compare_dukascopy_pilots.py \
  data/raw/eur_usd/dukascopy/jforex-pilot-2024-01-08/<RUN-1>/ticks.csv \
  data/raw/eur_usd/dukascopy/jforex-pilot-2024-01-08/<RUN-1>/acquisition-manifest.json \
  data/raw/eur_usd/dukascopy/jforex-pilot-2024-01-08/<RUN-2>/ticks.csv \
  data/raw/eur_usd/dukascopy/jforex-pilot-2024-01-08/<RUN-2>/acquisition-manifest.json
```

The comparator requires two distinct acquisition IDs, revalidates both inputs, checks exact bytes,
and, when bytes differ, compares canonical numeric values by event-time key while separately
counting callback-order changes. Its exit code `0` means that the comparison completed without a
blocking acquisition error; it does not mean that revisions were absent or that the data are
research-ready. Inspect `revision_status`, `historical_revision_detected`, and `research_blockers`.

After a clean comparison, apply the offline-only policy accepted in
[ADR-0007](../adr/0007-modeled-historical-quote-availability.md) and verify every required replay
scenario:

```bash
uv run python scripts/validate_dukascopy_replay.py \
  data/raw/eur_usd/dukascopy/jforex-pilot-2024-01-08/<RUN-1>/ticks.csv \
  data/raw/eur_usd/dukascopy/jforex-pilot-2024-01-08/<RUN-1>/acquisition-manifest.json \
  data/raw/eur_usd/dukascopy/jforex-pilot-2024-01-08/<RUN-2>/ticks.csv \
  data/raw/eur_usd/dukascopy/jforex-pilot-2024-01-08/<RUN-2>/acquisition-manifest.json
```

This gate permits deterministic adapter testing on the pilot only. It keeps
`performance_research_ready=false` until a separately validated multi-year history exists. The
modeled receipt and processing delays are sensitivity assumptions, not measured live latency.

The completed 2026-07-22 pilot result is recorded in the
[validation report](dukascopy-jforex-pilot-validation-2026-07-22.md). Raw files remain private.
