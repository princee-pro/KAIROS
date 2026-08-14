# Dukascopy JForex one-week pilot validation

> Historical pilot evidence. Its `performance_research_ready=false` and blocker values describe
> this one-week artifact and remain correct; its “next” steps and commands are not current authority.
> Do not rerun the acquisition or production validators. See the
> [final Foundation reconciliation](dukascopy-final-foundation-reconciliation-2026-08-11.md).

## Technical summary

The two private JForex acquisitions pass the KAIROS acquisition contract. Each contains exactly
485,431 ordered EUR/USD callback rows, reports `allDataLoaded=true`, and matches its manifest hash.
The two `ticks.csv` files are byte-for-byte identical, so no historical revision was observed in
the repeat acquisition made 943.737 seconds after the first acquisition started.

The acquisition, integrity, structure, repeatability, modeled-availability, and adapter gates pass
for pilot replay. [ADR-0007](../adr/0007-modeled-historical-quote-availability.md) resolves the
missing historical receipt time with four explicit sensitivity scenarios; it does not claim those
delays were observed live. All 485,431 rows replay deterministically in every scenario.

Performance research remains blocked because one week cannot cover enough market regimes to fit or
evaluate a strategy. Checkpoint 0.5 remains locked, and the sealed final holdout remains unopened.

## Gate decision

| Gate | Result | Evidence and implication |
| --- | --- | --- |
| Archive integrity | Pass | Both ZIP containers pass CRC validation and have distinct SHA-256 hashes. |
| Acquisition contract | Pass | Both manifests validate; both runs finished with `allDataLoaded=true`. |
| Row integrity | Pass | Hash, header, count, sequence, timestamp, instrument, numeric, and book invariants pass. |
| Repeat acquisition | Pass | All 485,431 keyed rows and all file bytes are identical. |
| Descriptive quality | Pass with warnings | Gaps and spread extremes are reported and preserved; the JForex application version is unknown. |
| Point-in-time pilot replay | Pass with modeled timing | Four non-negative sensitivity scenarios are explicit, hashed, and self-describing. |
| Adapter and deterministic replay | Pass | Every scenario converts and hashes all 485,431 events without a row-count or timing failure. |
| Performance research | Blocked | One pilot week cannot establish a profitable or generalizable edge. |

Here, “pass” means only that the supplied evidence is internally consistent for its stated purpose.
It is not evidence of profitability, execution quality, or future performance.

## Scope and metric definitions

- Instrument: EUR/USD.
- Requested KAIROS interval: `[2024-01-08T00:00:00Z, 2024-01-15T00:00:00Z)`.
- JForex request: inclusive end at `2024-01-14T23:59:59.999Z`.
- Unit of analysis: one unmodified `IHistory.readTicks` callback row containing paired bid, ask,
  bid volume, and ask volume.
- Revision key: provider event epoch milliseconds plus the zero-based occurrence ordinal when a
  timestamp repeats. Callback sequence is compared separately because it is acquisition delivery
  order, not a provider market identifier.
- Gap: elapsed event time between adjacent callback rows. Threshold counts use a strict `>` test.
- Spread in basis points: `(ask - bid) / midpoint * 10,000`.
- Percentiles: linear interpolation over all 485,431 row values in one acquisition. The second
  acquisition is identical and therefore has the same distribution.

The official [`IHistory.readTicks` API](https://www.dukascopy.com/client/javadoc3/com/dukascopy/api/IHistory.html#readTicks-com.dukascopy.api.Instrument-long-long-com.dukascopy.api.LoadingDataListener-com.dukascopy.api.LoadingProgressListener-)
documents the historical request and callbacks; the official
[`LoadingDataListener.newTick` API](https://www.dukascopy.com/client/javadoc/com/dukascopy/api/LoadingDataListener.html#newTick-com.dukascopy.api.Instrument-long-double-double-double-double-)
defines the callback time, ask, bid, and volume fields.

## Private acquisition evidence

The raw archives, extracted rows, manifests, and logs remain under ignored `data/raw/` storage and
must not be committed to GitHub.

| Evidence | First acquisition | Second acquisition |
| --- | --- | --- |
| Run ID | `9c884cb7-8c09-4770-bc5a-3bc49fef0552` | `100601be-e755-459b-842c-d7b96405c6d2` |
| ZIP SHA-256 | `d558f44c065665f7b75e7ce3e0cd431384fdc33f129000618971ecbea3050e92` | `44cd32d8eff1448cc64eb282c653c0f487e97975318c13cea7998c5d12a1d6e0` |
| Acquisition start | 2026-07-22 18:26:05.617 UTC | 2026-07-22 18:41:49.354 UTC |
| Acquisition finish | 2026-07-22 18:26:42.243 UTC | 2026-07-22 18:41:50.522 UTC |
| Duration | 36.626 seconds | 1.168 seconds |
| `allDataLoaded` | `true` | `true` |
| API version | 4.8.13 | 4.8.13 |
| JForex application version | `unknown` | `unknown` |
| Callback rows | 485,431 | 485,431 |
| `ticks.csv` bytes | 37,953,413 | 37,953,413 |
| `ticks.csv` SHA-256 | `376ecf096d12ddb3082ced92dedfa75e06a4d8162303e8b82ea20dcf8f4a9e3a` | Same |

The ZIP hashes differ because each archive contains a distinct acquisition manifest and log. The
tick payload hash is the same. No broker credential, API token, or account identifier was present
in the reviewed manifest or exporter log. The logs remain private because they contain a local
filesystem path.

## Structural and book-quality results

| Check | Result |
| --- | ---: |
| Header exactly matches the approved eight-column schema | Pass |
| Callback sequence exactly `1..485431` | Pass |
| Epoch milliseconds exactly match rendered UTC timestamp | Pass |
| Event-time regressions | 0 |
| Repeated event timestamps | 0 |
| Consecutive exact duplicate ticks | 0 |
| Wrong instruments | 0 |
| Non-finite or non-positive prices/volumes | 0 |
| Crossed quotes (`bid > ask`) | 0 |
| Locked quotes (`bid == ask`) | 0 |
| First event | 2024-01-08 00:00:01.384 UTC |
| Last event | 2024-01-14 23:59:59.980 UTC |

The first observed quote is 1.384 seconds after the requested start and the last is 19 milliseconds
before the inclusive request end. Those are event boundaries, not evidence of missing rows: the API
reported the requested range fully loaded, and KAIROS has no independent consolidated-tape count
against which to prove absolute market completeness.

## No historical revision was observed

The checked-in comparison performs individual fail-closed validation first, requires distinct run
IDs, compares file bytes, and falls back to a merge comparison by event-time key if bytes differ.
For these acquisitions it reports:

| Comparison metric | Result |
| --- | ---: |
| Acquisition start separation | 943,737 ms |
| Byte-identical files | Yes |
| Unchanged keyed rows | 485,431 |
| Revised keyed rows | 0 |
| First-acquisition-only rows | 0 |
| Second-acquisition-only rows | 0 |
| Callback-sequence mismatches | 0 |
| Status | `BYTE_IDENTICAL` |

This result establishes repeatability across these two pulls only. It cannot prove that Dukascopy
will never revise older history or that a later platform/API version will return identical bytes.

## Tick coverage is plausible but not independently complete

| UTC date | Callback rows |
| --- | ---: |
| 2024-01-08 | 87,873 |
| 2024-01-09 | 93,473 |
| 2024-01-10 | 78,696 |
| 2024-01-11 | 126,811 |
| 2024-01-12 | 96,395 |
| 2024-01-13 | 0 |
| 2024-01-14 | 2,183 |
| **Total** | **485,431** |

There are 66 adjacent event gaps greater than 60 seconds. One gap is 172,801,114 ms, from Friday
2024-01-12 21:59:59.733 UTC to Sunday 2024-01-14 22:00:00.847 UTC. Its timing and the zero-row
Saturday align with the normal weekly FX closure pattern; this is an inference from the data, not a
historical trading-calendar record bundled with the acquisition. Dukascopy's current
[`FX Market Hours`](https://www.dukascopy.com/swiss/english/marketwatch/fx-market-hours/) and
[`Trading Breaks Calendar`](https://www.dukascopy.com/swiss/english/marketwatch/trading-breaks-calendar/)
pages describe session and special-hours information but do not establish a frozen January 2024
calendar inside this handoff.

| Strict gap threshold | Adjacent gaps |
| --- | ---: |
| More than 60 seconds | 66 |
| More than 120 seconds | 6 |
| More than 180 seconds | 3 |
| More than 300 seconds | 1 |
| More than 1 hour | 1 |

After excluding the weekend-sized gap, the maximum observed gap is 200.761 seconds. KAIROS does not
fill, interpolate, smooth, or delete any of these intervals. A future importer must carry the gaps
into quality flags and prevent stale quotes from being treated as executable.

## Spread and volume extremes must remain visible to the simulator

| Distribution | Minimum | Median | 95th percentile | 99th percentile | 99.9th percentile | Maximum |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Spread (bps) | 0.0909 | 0.2733 | 0.3660 | 1.5522 | 2.8312 | 13.4934 |
| Bid volume | 0.09 | 3.60 | 7.74 | 10.44 | 13.59 | 21.16 |
| Ask volume | 0.09 | 1.35 | 8.64 | 12.69 | 20.88 | 32.04 |

There are 17 rows with spread above 5 bps and one above 10 bps. The maximum occurs at
2024-01-11 22:04:00.378 UTC with bid 1.09609 and ask 1.09757, after a 170.364-second event gap.
The value is unusual but internally valid, appears identically in both acquisitions, and occurs in
a low-activity period. It is preserved as a real cost observation rather than silently repaired.
The observed bid range is 1.09103–1.10000 and the ask range is 1.09105–1.10002.

## Modeled availability is causal but not observed latency

The callback `time` is a provider event timestamp. It is not the time KAIROS would have received
the quote in a live feed, and it is not the time parsing and feature computation would have
completed. The two 2026 acquisition timestamps describe when the historical file was fetched; using
them as 2024 replay availability would be wrong, while copying event time into receipt and
availability fields without declaration would fabricate precision.

KAIROS therefore uses the accepted offline-only policy in ADR-0007. It:

1. labels receipt and processing latency as modeled rather than factual;
2. uses strictly positive receipt delay and non-negative processing delay;
3. records the acquisition UUID, source hash, policy hash, scenario, delays, and both volumes in
   every `historical_market_quote.v1` event;
4. requires candidates to survive all timing scenarios plus separate execution-cost scenarios;
5. preserves raw callback lineage without filling or resampling; and
6. forbids using modeled timing as evidence of live latency or fillability.

The policy hash is
`f1bd329ca6700bec297ba99ee81bfa45bc182017d6d402f0a131c68d6c200cbc`.

| Scenario | Receipt delay | Processing delay | Total delay | Replay-chain SHA-256 |
| --- | ---: | ---: | ---: | --- |
| `LOWER_BOUND` | 50 ms | 5 ms | 55 ms | `0f8ea3232fc24f2a9c16cd935e1cd2097546b5a0c09a073e6ec68e6ec0b2f5c0` |
| `BASE` | 250 ms | 10 ms | 260 ms | `4f13dbd9ea08483238696e04e1e93e3c9ac4d0e4fb1a298c8637a040449c2d8b` |
| `ADVERSE` | 1,000 ms | 25 ms | 1,025 ms | `abd5c7b88afc0a7943be402aed5038f9701db3dbc928fbf67de10974744ab0d2` |
| `SEVERE` | 5,000 ms | 50 ms | 5,050 ms | `f3a12c00b6255db9e61f430defcc1d8faac15ba6ef32fecb1f5f4230e0dc0baf` |

Every scenario contains 485,431 events. The modeled delay can place the last quote's availability a
few milliseconds or seconds after the raw request boundary; this is expected because availability
follows the provider event and is never pulled backward to fit the interval.

## The pilot unlocks scale validation, not strategy fitting

The pilot gate now reports `pilot_replay_ready=true` and `performance_research_ready=false`, with
two explicit blockers: `MULTI_YEAR_HISTORY_NOT_ACQUIRED` and
`PILOT_ONLY_NOT_PERFORMANCE_EVIDENCE`. The next approved step is a scalable, official-API multi-year
acquisition plan with immutable partitions and repeated boundary checks. No strategy should be fit,
tuned, ranked, or promoted on this one week. The feature builder enforces this boundary by rejecting
the pilot historical-event contract until a reviewed multi-year dataset manifest and explicit
performance-research authorization exist.

## Reproducible commands

Run each acquisition validator and then the dual-acquisition comparison from the repository root:

```bash
uv run python scripts/validate_dukascopy_pilot.py \
  data/raw/eur_usd/dukascopy/jforex-pilot-2024-01-08/<RUN-1>/ticks.csv \
  data/raw/eur_usd/dukascopy/jforex-pilot-2024-01-08/<RUN-1>/acquisition-manifest.json

uv run python scripts/validate_dukascopy_pilot.py \
  data/raw/eur_usd/dukascopy/jforex-pilot-2024-01-08/<RUN-2>/ticks.csv \
  data/raw/eur_usd/dukascopy/jforex-pilot-2024-01-08/<RUN-2>/acquisition-manifest.json

uv run python scripts/compare_dukascopy_pilots.py \
  data/raw/eur_usd/dukascopy/jforex-pilot-2024-01-08/<RUN-1>/ticks.csv \
  data/raw/eur_usd/dukascopy/jforex-pilot-2024-01-08/<RUN-1>/acquisition-manifest.json \
  data/raw/eur_usd/dukascopy/jforex-pilot-2024-01-08/<RUN-2>/ticks.csv \
  data/raw/eur_usd/dukascopy/jforex-pilot-2024-01-08/<RUN-2>/acquisition-manifest.json

uv run python scripts/validate_dukascopy_replay.py \
  data/raw/eur_usd/dukascopy/jforex-pilot-2024-01-08/<RUN-1>/ticks.csv \
  data/raw/eur_usd/dukascopy/jforex-pilot-2024-01-08/<RUN-1>/acquisition-manifest.json \
  data/raw/eur_usd/dukascopy/jforex-pilot-2024-01-08/<RUN-2>/ticks.csv \
  data/raw/eur_usd/dukascopy/jforex-pilot-2024-01-08/<RUN-2>/acquisition-manifest.json
```

The comparator exit code `0` means the comparison itself completed without a blocking acquisition
error. Its `revision_status` and `research_blockers` still govern whether downstream use is allowed.
The replay validator then applies the accepted modeled-timing policy, streams every required
scenario, and emits aggregate counts and deterministic replay-chain hashes without writing derived
market data.
