# ADR-0007: Modeled availability for historical market quotes

- Status: Accepted
- Date: 2026-07-22

## Context

The official Dukascopy JForex historical callback supplies a provider event timestamp, paired bid
and ask, and both volumes. It does not supply the factual time at which a hypothetical KAIROS live
service would have received, parsed, and admitted that event to a feature. The 2026 acquisition time
describes when the old file was fetched and cannot be used as a 2024 replay timestamp.

[ADR-0002](0002-time-and-replay-semantics.md) requires `received_time` and `available_time` so a
backtest cannot see an event before it is available. Copying provider event time into all three
fields without qualification would fabricate zero latency. Permanently rejecting all historical
quotes would prevent offline research even when timing uncertainty can be modeled conservatively.

## Decision

KAIROS may materialize a technically accepted historical tick as
`historical_market_quote.v1` for **offline research only** under these rules:

1. `event_time` remains the unmodified provider callback timestamp.
2. `received_time` equals `event_time` plus a declared, strictly positive modeled receipt delay.
3. `available_time` equals `received_time` plus a declared non-negative modeled processing delay.
4. Every event states `MODELED_FROM_PROVIDER_EVENT_TIME`, both delay values, the acquisition UUID,
   source-file SHA-256, policy SHA-256, paired volumes, and deterministic raw-record lineage.
5. The source name identifies the modeled policy and scenario. It must never be described as an
   observed live feed.
6. Quote presence makes the row eligible for simulation; it is not proof that a real order could
   fill. Spread, execution latency, slippage, rejection, commission, financing, and stale-data rules
   remain separate mandatory controls.
7. `HEALTHY` means that the historical acquisition passed its source-quality contract. It does not
   assert live connectivity or broker health.
8. A candidate must survive every required availability scenario and separately modeled base and
   adverse execution-cost scenarios. Selecting only the most favorable scenario is prohibited.
9. Paper or live evidence must use factual locally captured receipt and processing timestamps. It
   cannot inherit this historical timing model as evidence of operational latency.

The Foundation 0.4 policy grid is a sensitivity analysis, not a latency estimate:

| Scenario | Modeled receipt delay | Modeled processing delay | Total |
| --- | ---: | ---: | ---: |
| `LOWER_BOUND` | 50 ms | 5 ms | 55 ms |
| `BASE` | 250 ms | 10 ms | 260 ms |
| `ADVERSE` | 1,000 ms | 25 ms | 1,025 ms |
| `SEVERE` | 5,000 ms | 50 ms | 5,050 ms |

The canonical policy SHA-256 is
`f1bd329ca6700bec297ba99ee81bfa45bc182017d6d402f0a131c68d6c200cbc`. Any change to a delay,
assumption, scenario, or note changes that hash and requires a new review.

## Pilot and performance boundary

Passing this policy unlocks deterministic adapter and replay testing on the validated one-week
pilot. It does not make that week sufficient for feature selection, model fitting, expected-value
estimation, or promotion. Performance research remains blocked until a separately validated
multi-year dataset covers multiple volatility, liquidity, monetary-policy, and crisis regimes.
The feature builder rejects `historical_market_quote.v1` directly until a reviewed multi-year
dataset manifest and an explicit performance-research authorization path are implemented.

The sealed final holdout remains unopened. Checkpoint 0.5 remains locked.

## Subsequent data-gate status received 2026-08-11

The canonical multi-year PRE-HOLDOUT dataset was later materialized and independently validated,
the frozen descriptive regime policy passed, and the metadata-only SEALED holdout commitment was
created and independently verified. Those later results do not rewrite this modeled-availability
decision or make the pilot performance evidence. The separate ADR-0016 final readiness attestation
was subsequently created and independently reviewed as contract-valid, closing the final Foundation
blocker only for `CANONICAL_PRE_HOLDOUT_PERFORMANCE_RESEARCH_ONLY`. The final holdout remains
SEALED, and model promotion remains unauthorized. See the
[final Foundation closure record](../data-sources/dukascopy-foundation-closure-2026-08-14.md).

## Consequences

- Historical replay is causal under each declared scenario but does not claim to reconstruct actual
  network latency.
- Every scenario produces different event IDs, source identities, availability times, and replay
  hashes while retaining the same raw-record lineage.
- Bid/ask volume is preserved in the new explicit contract instead of being silently discarded by
  the older top-of-book contract.
- Derived dataset manifests must use the policy hash as their configuration lineage and retain the
  acquisition UUID and raw source-file hash.
- Research orchestration must aggregate results across the entire policy grid before a candidate can
  be considered robust.

## Rejected alternatives

- Treating `event_time` as factual receipt/availability: optimistic and falsely precise.
- Treating the 2026 download time as 2024 availability: temporally meaningless for replay.
- Estimating a single “true” latency from these files: impossible because receipt time is absent.
- Filling gaps or resampling ticks to hide timing uncertainty: destroys source evidence.
