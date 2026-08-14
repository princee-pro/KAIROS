# KAIROS Phase 1A causal research specification

Specification ID: `kairos_phase_1a_causal_research_specification.v1`
Status: `FROZEN`
Freeze date: 2026-08-15
Foundation base commit: `c62994cc4c5e09f8a13940cbfbc81ca31a975c42`
Research scope: `CANONICAL_PRE_HOLDOUT_PERFORMANCE_RESEARCH_ONLY`
Normative manifest: `policies/kairos-phase-1a-specification-manifest-v1.json`

## 1. Authority and non-authority

This document is the sole normative scientific policy for KAIROS Phase 1A. The companion manifest
binds these exact bytes, the frozen choices, and the Foundation evidence by deterministic SHA-256.
Supporting documents summarize this specification but do not override it.

The Foundation readiness attestation permits research only on the canonical PRE-HOLDOUT dataset.
It establishes no predictive value, profitable strategy, model-promotion right, paper or live
trading authority, broker connectivity, execution authority, or capital-deployment authority.
The 52-partition final holdout remains `SEALED` and `DO_NOT_READ_OR_MATERIALIZE`; it is not an input
to any contract, fold, registry, benchmark, stress, or API described here.

This freeze does not fit a model, calculate strategy profitability, select a feature, connect an
external source, or run production research. Phase 1B may implement and fixture-test the frozen
contracts only after separate review. No production model comparison may start until its finite
candidate grid, exact admissible feature registry, implementation hashes, and experiment budget
are pre-registered under this specification.

Normative words `MUST`, `MUST NOT`, `REQUIRED`, and `ONLY` are fail-closed requirements. A rule not
defined here is unavailable, not operator-discretionary.

## 2. Foundation mechanisms and explicit gaps

Phase 1B MUST reuse the sound Foundation mechanisms instead of creating parallel substitutes:

| Area | Classification | Phase 1A disposition |
| --- | --- | --- |
| Strict immutable Pydantic contracts and explicit schema versions | `EXISTING` | Reuse; breaking changes require a new schema version. |
| UTC normalization and availability-first deterministic replay | `EXISTING` | Reuse; extend with the factual ingestion clock below. |
| Dataset manifests, lineage, exact hashes, quarantine, and role boundaries | `EXISTING` | Reuse without reading the final holdout. |
| Side-correct simulator, cost attribution, reconciliation, latency, rejection, and risk state | `EXISTING` | Reuse; add versioned spread scaling and frozen scenarios. |
| Chronological folds, label-overlap purge, train-only preprocessing, and nested selection | `PARTIAL` | Replace sample-count policy with the elapsed-time calendar policy below. |
| Legacy quote-count executable BUY/HOLD/SELL label | `CONFLICTING` | Preserve as Foundation V1; do not use as the Phase 1 predictive target. |
| Synthetic LOW/NORMAL/HIGH `MarketRegime` | `CONFLICTING` | Preserve as a synthetic V1 diagnostic; do not alias to the five-dimensional causal regime. |
| Trial identity and internal append-only hash chain | `PARTIAL` | Extend with the specification, evidence-ledger, checkpoint, and governance identities below. |
| Multi-resolution state, feature registry, source reputation, stress suite, explicit abstention, and champion lifecycle | `MISSING/PARTIAL` | Implement only from the frozen contracts below. |

In particular, Phase 1B MUST NOT silently rename a legacy field, reinterpret a quote count as a
duration, treat a cost threshold as a realized class, or attach a completed day's regime to a
forecast made within that day.

## 3. Information-time contract

### 3.1 Three source clocks and one decision clock

Every Phase 1 source observation or immutable revision MUST carry these three reusable source
clocks:

- `event_time`: when the underlying real-world event occurred according to the source, preserving
  the source's stated precision and clock basis.
- `available_time`: the earliest instant at which a legitimate historical observer using the
  declared source product, delay, release, and revision policy could have obtained that exact
  version. This is the causal eligibility clock.
- `ingested_time`: the factual instant at which KAIROS durably received or stored the exact bytes or
  containing immutable partition. It MUST identify its factual basis, such as
  `RAW_RECORD_APPEND_TIME` or `PARTITION_PUBLISHED_TIME`; it is never a modeled historical latency.

Each research scheduled decision, observation, forecast, or abstention separately carries
`decision_time`: the exact simulated instant at which KAIROS commits the output using only
referenced evidence whose `available_time <= decision_time`. One immutable source event may support
many decisions and therefore has no source-level `decision_time` field.

There is no universal ordering between `available_time` and `ingested_time` for historical
backfills. A 2018 quote may have been historically available in 2018 but factually ingested by
KAIROS in 2026. Historical causal eligibility therefore uses `available_time`; `ingested_time`
preserves audit truth. A future captured paper/live source would additionally require factual
ingestion by decision time under its separately versioned source contract.

Legacy `TimedEventV1.received_time` remains unchanged. In historical Dukascopy V1 it is explicitly
modeled from provider event time, while `RawRecordV1.appended_at` is factual storage evidence.
Neither field may be silently renamed or universally mapped to `ingested_time`. A Phase 1 adapter
MUST create a new versioned clock contract and declare a source-specific legacy mapping. If no
factual ingestion basis exists, the adapter fails rather than fabricating one.

### 3.2 Precision, serialization, and clock policy

- Phase 1 instants serialize as UTC RFC 3339 with exactly six fractional digits and `Z`. The six
  digits are canonical representation, not a claim of six-digit measurement precision.
- Every record carries `source_time_precision`. Canonical Dukascopy event times remain millisecond
  precision and MUST be exact multiples of one millisecond.
- State boundaries and decision times are exact microsecond-representable UTC instants. Intervals
  are half-open `[from_utc, to_exclusive_utc)` unless an endpoint-selection rule explicitly says
  otherwise.
- Replay at an exact logical instant `t` has a fixed microstep order: ingest all source/revision
  evidence with `available_time <= t`; finalize and append due state buckets/revisions; append any
  resulting regime classification; then create scheduled decisions at `t`. Inclusive availability
  therefore permits a state whose watermark is exactly `decision_time`, but never evidence from a
  later microstep or instant.
- The default allowable negative source-clock skew is zero. A nonzero tolerance requires a frozen
  source-policy version and hash; a record beyond it is quarantined or rejected, never shifted.
- Missing `available_time` makes a record inadmissible. No code path may substitute `event_time`,
  `received_time`, `ingested_time`, file modification time, or download time.
- The Foundation Dukascopy modeled-availability policy remains mandatory in the exact order
  `LOWER_BOUND` (55 ms), `BASE` (260 ms), `ADVERSE` (1,025 ms), and `SEVERE` (5,050 ms), bound by
  policy SHA-256 `f1bd329ca6700bec297ba99ee81bfa45bc182017d6d402f0a131c68d6c200cbc`.
  It is a sensitivity grid, not measured latency. Every candidate and benchmark uses every
  scenario; favorable-scenario selection is prohibited.

`KAIROS_CANONICAL_JSON_V1` means: recursively normalize every string and object key to NFC; reject
duplicate keys and nonfinite numbers; convert UTC instants and Decimal values to their canonical
strings specified here; preserve declared array order; and serialize with Python 3.12
`json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=True, allow_nan=False)`.
Finite binary64 values use Python 3.12's shortest round-trip JSON number representation; integers
use ordinary base-10 JSON without leading zeroes. Solidus is not escaped. UTF-8 encoding has no BOM
or terminal newline unless an enclosing artifact rule explicitly adds one. Every canonical object
hash below uses this exact contract and a golden cross-platform serialization suite.

### 3.3 Delays, revisions, duplicates, and absence

- Delayed-feed `available_time` includes the declared publication/feed delay. Corrected data and
  revised macro releases append a new immutable revision with a new revision ID, payload hash,
  `available_time`, `ingested_time`, and `supersedes_id`. Earlier as-known versions remain intact.
- An exact duplicate with the same source identity, revision identity, and payload hash is
  idempotent and counted in source-health evidence. The same logical identity with different bytes
  is a conflict and stops the affected run. A genuine correction is a new revision, never a
  duplicate overwrite.
- A late arrival is invisible before its own `available_time`. A state already emitted from an
  earlier information set is not rewritten; a later state revision appends and links to it.
- All aggregation and decision clocks use UTC. No local session feature exists in V1. Any future
  local-calendar feature MUST pin an IANA timezone, tzdb release, holiday calendar, and ambiguous
  or nonexistent local-time policy in a new reviewed registry entry.
- A five-minute grid instant without a fresh eligible quote is retained in the decision-universe
  accounting as `NO_FRESH_QUOTE`; it is not forward-filled into an observation. Without a frozen
  calendar KAIROS does not guess whether the cause was a weekend, closure, or outage.
- Source outages, incomplete buckets, and quarantine intersections remain explicit missing states.
  No last observation, regime, price, or reputation value is silently carried forward.

## 4. Research observation and sample identity

### 4.1 Scheduled decision universe

The Phase 1 scheduled-decision universe contains every five-minute grid instant in the applicable
dataset role, for every timing scenario and horizon, at ten seconds after the UTC boundary:

```text
decision_time = 00:00:10Z + n * PT5M
```

The ten-second offset is fixed before results and exceeds the Foundation policy's 5.050-second
worst modeled availability delay. It creates processing room without asserting live latency. A
state is still usable only if its own `available_time <= decision_time`.

Each `scheduled_decision.v1` has an identity independent of quote presence, derived from the
specification, dataset role, timing scenario, horizon, and canonical `decision_time`. For each grid
instant and modeled-availability scenario, first select `q_candidate` as the latest source quote
record satisfying `event_time <= decision_time`, `available_time <= decision_time`, and event-time
age at most 30 seconds, using the canonical source ordering in Section 6. Validity is deliberately
not a selection filter. If there is no candidate, emit q0-less `ABSTAIN/SOURCE_STALE`. If the latest
candidate has nonpositive size/price, a nonfinite field, or `bid > ask`, emit q0-less
`ABSTAIN/DATA_QUALITY_FAILURE`; an older valid quote MUST NOT replace it. Only a valid, uncrossed
candidate becomes `q0`.

If `q0` exists, KAIROS creates a `research_observation.v1` and emits either `FORECAST` or
`ABSTAIN`. A q0-less abstention references the causal source-health or candidate evidence rather
than fabricating a quote or label. No grid instant disappears, and no interpolation or forward fill
is allowed.

### 4.2 Four disjoint concepts

- `INPUT_WINDOW`: the union of exact state dependencies declared by the feature set. Every state
  must be finalized and available no later than `decision_time`; raw evidence after that instant is
  inaccessible.
- `DECISION_TIME`: the grid instant above, when a `FORECAST` or `ABSTAIN` record is fixed.
- `FORECAST_HORIZON`: one of the four elapsed durations frozen in Section 5, measured from
  `decision_time`, never in quote counts.
- `OUTCOME_WINDOW`: `(decision_time, qh.event_time]`, where `qh` is selected by the label endpoint
  rule. `q0.event_time` is a known as-of price anchor and may precede the decision by at most 30
  seconds; it is not post-decision outcome evidence. The label records anchor age, endpoint
  overshoot, and actual measurement duration `qh.event_time - q0.event_time`.

Each q0-present grid instant creates a feature-independent `research_sample.v1`. Its
`research_sample_id` is the SHA-256 of a canonical JSON object containing these named fields:

```text
specification_contract_sha256
dataset_manifest_file_sha256
dataset_manifest_contract_sha256
dataset_role
timing_policy_sha256
timing_scenario
decision_time
decision_quote_event_id
decision_quote_payload_sha256
label_family_id
label_version
horizon
```

Identity bytes use `KAIROS_CANONICAL_JSON_V1`. Timestamps use the six-digit UTC representation from
Section 3; enums and hashes are lowercase/uppercase strings exactly as their contracts require;
arrays use canonical contract order; and an absent optional value is explicit JSON `null`. Hashing
named JSON fields, rather than delimiter-joined text, prevents framing ambiguity. The independent
`scheduled_decision.v1` identity in Section 4.1 uses the same serializer and its named identity
fields.

Each model input is a separate `feature_view.v1` whose identity binds `research_sample_id`, state
manifest hash, feature-set ID/version/hash, causal regime snapshot ID or explicit missing state,
input cutoff, feature values, and missingness. Different candidates may therefore use different
predeclared feature views without changing the paired outcome unit. The eventual immutable
`label_record.v1` binds `research_sample_id`, qh event/payload identities, outcome target time,
label availability, return/direction, and purge/embargo boundary. Metric pairing requires identical
`research_sample_id` and `label_record` hash; feature views and models are the treatment being
compared, not part of that pairing key.

Different horizons or timing scenarios cannot collide. `DEVELOPMENT` and
`PRE_HOLDOUT_VALIDATION` are distinct roles. A `FINAL_HOLDOUT` role or path is invalid at contract
construction, before filesystem access. Q0-less scheduled decisions retain their
`scheduled_decision_id` for coverage but have no fabricated research sample, feature view, or
label.

## 5. Frozen forecast horizons and labels

### 5.1 Initial horizon set

Phase 1 V1 contains exactly these ordered elapsed horizons:

| ID | Duration | Research reason |
| --- | ---: | --- |
| `PT5M` | 300 seconds | Shortest microstructure horizon; about 59 times the severe 5.050-second availability sensitivity and long enough to expose spread/slippage rather than claim sub-delay timing. |
| `PT1H` | 3,600 seconds | Short intraday behavior and the only explicit one-hour signal assumption already present in the Foundation signal envelope. |
| `PT4H` | 14,400 seconds | A distinct multi-hour/session-scale response without relying on a mutable named-session calendar. |
| `PT24H` | 86,400 seconds | Cross-session behavior, UTC-day financing sensitivity, and the existing maximum signal horizon. |

No Phase 1 V1 experiment may add, remove, merge, average away, or choose among horizons after seeing
results. A different horizon set requires a new specification version and cannot retroactively
alter V1 evidence.

### 5.2 Minimal label family

The only initial predictive label family is `future_mid_return.v1`, instantiated once per horizon
and timing scenario.

```text
mid(q) = (bid(q) + ask(q)) / 2
target_time(t, h) = t + h
raw_return_bps(t, h) = 10,000 * (mid(qh) / mid(q0) - 1)
return_bps(t, h) = quantize(raw_return_bps(t, h), 1e-12)
up(t, h) = 1 if return_bps(t, h) > 0, otherwise 0
```

All midpoint and return arithmetic uses Decimal precision 34 with `ROUND_HALF_EVEN`; source prices
retain source scale, and `return_bps` uses the exact `1e-12` quantization above. Canonical Decimal
serialization is the fixed-point rule in Section 6. Direction is derived from the quantized return,
so rounding ties and exact zero are deterministic and require golden tests.

`q0` is the known as-of decision quote from Section 4. Endpoint selection finalizes only at
`endpoint_selection_watermark = target_time + 30 seconds + timing_scenario_total_modeled_delay`.
At that replay instant, select `qh_candidate` as the first source quote record in canonical order
with `event_time >= target_time`, `event_time <= target_time + 30 seconds`, and
`available_time <= endpoint_selection_watermark`, without filtering on validity. A missing,
invalid, or crossed first candidate makes the label `MISSING_ENDPOINT`; a later valid quote MUST
NOT replace it. Only a valid, uncrossed candidate becomes `qh`.

Every label status records `label_available_time=endpoint_selection_watermark`, so absence is never
inferred from an eventual-data scan. A valid/invalid candidate also records its own availability;
the frozen timing policy guarantees that it is no later than the watermark. Any in-window event
arriving after that declared bound is a source-policy violation that stops the experiment rather
than revising an old label. A future source without a finite, reviewed endpoint-completeness bound
cannot produce this label. Valid labels additionally record qh source event/payload identity,
midpoint, and endpoint overshoot. Exact zero is `up=0` and its frequency is reported separately.

Midpoint is a predictive reference price, never a fill claim. Bid/ask execution, spread, slippage,
commission, financing, rejection, and latency are applied only in the simulator. They MUST NOT
change the label. The legacy cost-conditioned `ExecutableLabelV1` and its BUY/HOLD/SELL-to-1/0.5/0
mapping remain Foundation mechanics and are prohibited as Phase 1 predictive targets.

V1 has no competing volatility, thresholded movement, MFE, or MAE label. MFE and MAE may be
append-only outcome diagnostics computed over `(decision_time, qh.event_time]`; they are never
selection targets in V1.

If `q0` or `qh` is absent, stale, crossed, invalid, or outside its tolerance, the label is
`MISSING_ENDPOINT`; no interpolation or endpoint extension is allowed. A label is also missing if
its price-measurement interval `[q0.event_time, qh.event_time]` intersects the exact authorized
anomaly interval `[2024-10-09T23:05:00.000Z, 2024-10-10T01:00:00.055Z)`. Feature/state lookbacks do
not change label identity or missingness: a quarantined feature dependency is missing and may cause
abstention, while the independent target remains unchanged. The two affected UTC daily states
remain `INCOMPLETE_QUARANTINE` and receive neither classification nor rolling-history credit.
Overlapping valid labels are permitted statistically, but their actual outcome and availability
intervals drive purge and dependence-aware uncertainty.

## 6. Deterministic reusable market state

Phase 1 V1 permits exactly this state hierarchy:

| State ID | Boundary and purpose |
| --- | --- |
| `TICK` | Immutable canonical top-of-book event; source precision and modeled availability preserved. |
| `PT1S` | UTC epoch-aligned one-second microstructure compression for quote/spread/activity behavior. |
| `PT1M` | UTC epoch-aligned one-minute base for returns, realized movement, spread, and activity. |
| `PT5M` | UTC epoch-aligned decision-scale summary. |
| `PT1H` | UTC epoch-aligned short-intraday summary and basis for causal multi-hour rolling windows. |
| `P1D_UTC` | Completed UTC-day descriptive state and the exact hash-pinned ADR-0014 five-dimensional regime classification below. |

Four-hour and 24-hour feature windows roll over closed hourly/daily states; they are not additional
stored resolutions. V1 has no named session state because no versioned session calendar exists.

Every aggregate uses the frozen `phase_1a_state_aggregation_policy.v1`, a half-open UTC bucket, and
records:

- state schema/ID/version, bucket boundaries, timing scenario, information cutoff, state
  `available_time`, and source precision;
- midpoint open/high/low/close, terminal bid and ask, mean/median/p90/max spread in bps, quote count,
  and minimum/mean bid and ask quoted sizes;
- a clear warning that quote count and quoted size are activity/depth proxies, not traded volume,
  fill capacity, or market liquidity;
- one completeness value: `COMPLETE`, `EMPTY_NO_FRESH_QUOTE`, `INCOMPLETE_OUTAGE`, or
  `INCOMPLETE_QUARANTINE`;
- ordered source event IDs, source partition and dataset lineage, aggregation-policy and
  implementation hashes, prior revision hash, and deterministic content hash.

For historical Dukascopy V1, the causal watermark is exactly
`bucket_to_exclusive_utc + PT10S`. A streaming replay closes the as-known bucket only when its
logical clock reaches that watermark; it MUST NOT inspect eventual later events to decide
completeness. The state `available_time` is the maximum of the watermark and the included
dependency availability times. An event or source-health finding that becomes available later
appends a new state revision; it never rewrites the earlier as-known state.

At the watermark, `COMPLETE` requires at least one valid tick and no source-quality, outage, or
quarantine finding that was itself available by the watermark. Zero valid ticks is
`EMPTY_NO_FRESH_QUOTE` unless an available outage finding makes it `INCOMPLETE_OUTAGE`. A bucket
intersecting the authorized anomaly interval is `INCOMPLETE_QUARANTINE`. Later evidence may revise
an empty bucket to outage, but future evidence cannot change what the earlier state claimed to
know. Empty/incomplete buckets are not candles and are never forward-filled.

Aggregation first filters events by bucket event time and watermark availability, then orders them
by `(event_time, source_partition_index, callback_sequence, event_id)`. Open/close use the first/
last canonical events. Every mean is quote-sample-weighted, not time-weighted. Median and p90 use
Hyndman-Fan Type 7 linear interpolation on canonically sorted Decimal samples:
`h=(n-1)*p`, interpolate between `floor(h)` and `ceil(h)`. Midpoint is `(bid+ask)/2`; spread bps is
`10000*(ask-bid)/mid`. Decimal operations use precision 34 and `ROUND_HALF_EVEN`; derived means,
quantiles, ratios, and bps quantize to `1e-12`, while exact source prices/sizes retain source scale.
Canonical Decimal JSON uses fixed-point form, no exponent, no insignificant trailing zero, and `0`
for any signed zero.

The state content hash uses `KAIROS_CANONICAL_JSON_V1`, explicit nulls, canonical event-ID order,
and six-digit UTC timestamps, excluding only the content-hash field. Permutation, timestamp ties,
one-element quantiles, Decimal rounding, and serialization MUST have golden tests.

The daily regime feature reuses exactly the tracked
`dukascopy_regime_coverage_policy.v1`: policy-file SHA-256
`fbc6c7ab9850b519427d9d25649e9c9956c2908f4bab164f8fc6d1c2adc3e22c` and policy-contract
SHA-256 `f1365d8d926597c17aa92377667e2d0fa6ec8023d91899597d5ebb03af70808a`. Its dimensions are exactly
`VOLATILITY`, `SPREAD`, `LIQUIDITY_ACTIVITY`, `TREND_RANGE`, and `STRESS`; it uses 60 prior eligible
days for warm-up, at most 252 prior eligible days, and causal 20th/80th/95th-percentile rules.

A decision may use only the immediately preceding UTC calendar day's classification when that day
is `COMPLETE`, classified, and its snapshot `available_time <= decision_time`. V1 does not skip an
empty or incomplete intervening day or infer a weekend/session calendar; the regime dependency is
then missing. It MUST NOT attach the current day's eventual completed regime to an intraday
decision. Synthetic LOW/NORMAL/HIGH `MarketRegime` is a different V1 type and cannot be mapped by
name.

## 7. Causal feature registry and initial families

### 7.1 Required contracts

Phase 1B MUST implement strict `FeatureDefinitionV1`, `FeatureRegistryManifestV1`, and
`FeatureSetManifestV1` contracts before a production feature is computed. Every feature definition
contains at least:

```text
feature_id
feature_version
description
economic_or_research_rationale
output_type
unit
source_dependencies
state_dependencies
resolution
lookback
event_time_rule
available_time_rule
transformation
parameters
missing_data_rule
warmup_requirement
expected_range_or_explicit_not_applicable
lineage_hash
implementation_hash
leakage_test_identity
causal_review_identity
causal_reviewer
causal_reviewed_at
specification_contract_sha256
status
supersedes_feature_identity
```

Allowed status transitions are only `PROPOSED -> ADMISSIBLE`, `PROPOSED -> REJECTED`, and
`ADMISSIBLE -> RETIRED`. `REJECTED` and `RETIRED` are terminal for that version. Reconsideration or
any change to formula, input, window, parameter, missingness, code, or review creates a new feature
version; history is not edited.

A feature set contains only exact `ADMISSIBLE` feature versions reviewed under this specification.
It binds canonical sorted membership, registry hash, dataset/timing dependencies, feature-order
policy, and its own SHA-256. A model cannot consume an unregistered column. Feature selection may
choose only among a predeclared set inside inner training folds; it never changes registry status.

### 7.2 Permitted initial families

These families are admissibility envelopes, not selected winners. Every concrete member still
requires the registry contract and causal review.

- **Price/return state:** lagged midpoint simple and log returns over exact closed windows from
  `PT5M`, `PT1H`, `PT4H`, and `PT24H`; completed-bucket high/low range. Rationale: price change and
  path displacement are the primitive forecast quantities.
- **Volatility state:** realized absolute and squared one-minute log-return movement over those
  windows; Parkinson high/low estimates only for complete positive-price buckets. Rationale:
  conditional dispersion changes forecast uncertainty and cost sensitivity.
- **Spread/activity state:** current, mean, p90, and maximum spread; spread change; quote count and
  minimum/mean quoted-size proxies over `PT5M`, `PT1H`, and `PT4H`. Rationale: observable
  top-of-book friction and quoting intensity affect evidence quality and executability. These are
  never called traded liquidity or capacity.
- **Trend/range state:** causal cumulative return, return-sign persistence, path efficiency
  `abs(sum(r))/sum(abs(r))`, and range ratios `PT5M/PT1H`, `PT1H/PT4H`, and `PT4H/PT24H` with
  explicit zero-denominator missingness. Rationale: distinguish directional displacement from
  oscillatory movement and compression/expansion.
- **Time state:** sine/cosine encodings of UTC minute-of-day and UTC weekday. Rationale: represent
  periodic market participation without imposing discontinuous ordinals. No named session,
  holiday, or local/DST feature is in V1.
- **Regime state:** the immediately preceding UTC-day five-dimensional regime bands, history depth,
  staleness, or explicit missing/warm-up state; V1 never skips backward over an intervening
  incomplete day. Rationale: condition evaluation on causally known market context without using
  the current day's completed outcome.

RSI, MACD, Bollinger-style bands, chart patterns, and other conventional indicators are not
implicitly admitted. A new family requires a new specification version before results.

## 8. Future external information and source reputation

No external source is connected or authorized by this specification. Phase 1B MUST NOT fetch live
or historical macro, news, rates, cross-asset, commodity, sentiment, or positioning data.

Any later source proposal requires `ExternalSourceDefinitionV1`, `ExternalObservationV1`,
`SourceHealthSnapshotV1`, `SourceReputationPolicyV1`, and `SourceReputationSnapshotV1`. The source
definition binds source/provider/version, lawful research license and retention terms, instruments
and fields, source precision and clock basis, the three clocks, revision and duplicate policy,
observed/modeled latency basis, health and missingness rules, immutable coverage boundaries,
historical replay method, payload/content hashes, and responsible reviewer.

Historical admission requires reproducible as-known bytes and revisions. Missing
`available_time`, retrospective-only archives, unverifiable timestamp semantics, or incompatible
license terms fail closed. Initial/revised macro values are separate immutable observations linked
by revision IDs; the latest revised value cannot replace the value known at an earlier decision.

Source reputation is a vector, not one gameable score. Each append-only snapshot binds its source
and policy versions, exact evidence IDs/hashes, evidence interval, cutoff, snapshot
`available_time`, sample counts, uncertainty, and prior snapshot hash. It reports factual
reliability, latency distribution, revision frequency, stale-event rate, missingness, false-event
rate, pre-response availability rate under a separately frozen response-onset rule, and separately
measured usefulness by source type and causal regime. Reliability and predictive usefulness are
never conflated.

Only evidence and adjudicated outcomes whose own `available_time <= snapshot cutoff` may update a
snapshot. New future evidence MUST leave every earlier snapshot byte-identical. New sources begin
`UNASSESSED`; insufficient samples remain `INSUFFICIENT_HISTORY`. Reputation may condition a
future forecast only through the exact snapshot available at its decision time.

## 9. Frozen benchmark library

Every mandatory benchmark uses the same scheduled-decision universe, eligible
`research_sample_id`/label-record pairs, timing scenarios, horizons, fold boundaries, cost
scenarios, and data-quality missingness policy as the candidate. Each uses its exact predeclared
feature opportunity, strict schema, immutable configuration and implementation hashes, fitted-row
IDs, and specification hash. A candidate may test a different predeclared feature view; no baseline
may be renamed, weakened, omitted, or retuned after an outer result.

### 9.1 Predictive benchmarks

`BENCHMARK_CORE_V1` is the exact ordered feature opportunity for the trainable Ridge and Logistic
benchmarks: lagged midpoint return at `PT5M`, `PT1H`, `PT4H`, and `PT24H`; one-hour realized
absolute one-minute-return movement; five-minute mean spread; five-minute quote count; UTC
minute-of-day sine/cosine; and UTC weekday sine/cosine. Each item must be an independently
`ADMISSIBLE` registry version with that semantic definition. The resulting feature-set manifest
hash is frozen in the Phase 1B experiment plan before any fit; no other feature may enter these
benchmarks.

1. `ZERO_CHANGE_V1`: `expected_return_bps=0` and `p_up=0.5` for every valid observation.
2. `LAST_COMPLETED_HORIZON_PERSISTENCE_V1`: predicts the sign and return of the most recent
   same-horizon label whose `label_available_time <= decision_time`; positive maps to `p_up=1`,
   nonpositive to `p_up=0`. Warm-up falls back to `ZERO_CHANGE_V1`.
3. `EXPANDING_UNCONDITIONAL_V1`: train-only arithmetic mean return and Laplace-smoothed up rate
   `(up_count + 1)/(count + 2)`. It requires at least one valid train label; otherwise it falls
   back to `ZERO_CHANGE_V1`.
4. `EXPANDING_CONDITIONAL_V1`: the same estimates by UTC six-hour bin and exact prior-completed
   five-dimensional regime tuple. Bins are exactly `[00:00,06:00)`, `[06:00,12:00)`,
   `[12:00,18:00)`, and `[18:00,24:00)` UTC by decision time. A missing regime has no tuple cell. A
   cell requires 200 train labels; otherwise it falls back to the UTC bin if that has 500 labels,
   then to the unconditional estimate. Only labels available by the fit cutoff count. Its
   `hard_regime_required` flag is `false`, so this explicit fallback is used rather than
   `REGIME_UNSUPPORTED` abstention.
5. `AR1_V1`: train-only ordinary least-squares intercept and coefficient. For each current training
   observation, pair its `current_return_bps` only with the most recent prior same-horizon label
   whose `label_available_time <= current_observation.decision_time`; the current label itself must
   be available by the fit cutoff. An adjacent but not-yet-available label is never a predictor. It
   uses at least 30 fitted pairs; otherwise it falls back to the unconditional benchmark. At
   inference, `previous_return_bps` uses the identical as-of-decision rule; if none exists, fall
   back to unconditional. The point estimate is exactly
   `expected_return_bps=intercept+coefficient*previous_return_bps`. Residual scale is
   `sigma=sqrt(sum(residual^2)/(n-2))`. With expected return `mu`, `p_up=Phi(mu/sigma)` where `Phi`
   is the standard normal CDF. If `sigma=0`, use 1, 0, or 0.5 according as `mu` is positive,
   negative, or zero; any other undefined fit falls back to unconditional.
6. `RIDGE_RETURN_V1`: standardized train-only `BENCHMARK_CORE_V1`, intercept unpenalized, fixed L2
   penalty `alpha=1.0`, predicting return bps. With `k` fitted features, residual scale is
   `sigma=sqrt(sum(residual^2)/(n-k-1))`; the fit requires `n >= max(30,k+2)`. Direction probability
   is `Phi(expected_return_bps/sigma)` with the exact zero-scale rule above; an undefined fit falls
   back to unconditional.
7. `LOGISTIC_DIRECTION_V1`: the identical standardized inputs, intercept unpenalized, fixed L2
   penalty with `C=1.0`, predicting binary `up`. Its return point estimate is
   `p_up * mean_train(return_bps | up=1) + (1-p_up) * mean_train(return_bps | up=0)`, with both
   conditional means fitted only on the same training IDs. It requires `n >= max(30,k+2)`, both
   realized classes, finite inputs, and optimizer convergence; otherwise it falls back to
   unconditional. Optimizer tolerances, iteration ceiling, and package implementation are frozen
   in the Phase 1B implementation manifest before fitting.

`Phi`, OLS, Ridge, Logistic, standardization, and optimizer numeric behavior use binary64 only at
the model boundary and require a locked library version plus golden coefficient/probability hashes
before fitting. This implementation identity cannot vary by candidate or outer result.

These are pre-abstention benchmark scores. Every benchmark then applies the exact Section 17
abstention policy to itself. In particular, `ZERO_CHANGE_V1` produces raw `p_up=0.5` and therefore
emits `ABSTAIN/HIGH_UNCERTAINTY` after earlier predicates pass; its full-population score uses
neutral `p_up=0.5` (Brier contribution `0.25` for either binary outcome), and its economic action
remains flat.

### 9.2 Economic controls

- `NO_TRADE_V1` is the zero-action control.
- `CAUSAL_MOMENTUM_V1` targets +10,000 EUR when the immediately prior complete same-horizon label
  with `label_available_time <= decision_time` has positive midpoint return, -10,000 when negative,
  and flat when zero or unavailable.
- `CAUSAL_MEAN_REVERSION_V1` uses the exact opposite target.
- Existing quote-count `BREAKOUT` remains a labeled legacy diagnostic and is not a mandatory
  predictive comparator until a duration-based V2 is separately frozen.

Predictive candidates must outperform every applicable predictive benchmark under Section 15.
Every predictive benchmark's post-abstention target path is also run through the identical
simulator and costs. Economic hypotheses compare the candidate with all seven predictive
benchmarks and all three economic controls; `ZERO_CHANGE_V1` and `NO_TRADE_V1` share the zero-action
path but retain distinct predictive/economic identities and are not double-counted statistically.
No benchmark is assumed to have an edge.

## 10. Metrics and decision statistics

### 10.1 Primary metric

The single primary predictive metric is the Section 17 **full-population** Brier score on the binary
`up` outcome: every valid-label research sample is included, and an abstention contributes neutral
`p_up=0.5` for scoring only. Per-sample loss is exactly `(p_up-up)^2`; pooled Brier is the arithmetic
mean of those losses, weighted by observations rather than folds or days. It is reported separately
for every horizon and every one of the four timing scenarios. Candidate-minus-benchmark differences
use exact paired `research_sample_id` and label-record hashes. Selective Brier is diagnostic only.
Horizons are never averaged into one promotion statistic.

For each configuration and timing scenario, inner selection pools observation-weighted Brier losses
across all three inner validation windows. It then minimizes the worst (maximum) of those four
pooled timing-scenario scores for that horizon. Ties within `1e-12` choose lower declared model
complexity, then the lexicographically smallest canonical candidate ID. Outer results do not
influence selection.

### 10.2 Secondary predictive metrics

- binary log loss, clipping probabilities to `[1e-15, 1-1e-15]` for calculation only while
  retaining the raw prediction, then computing
  `-mean(up*ln(p)+(1-up)*ln(1-p))`;
- MAE `mean(abs(expected_return_bps-return_bps))` and RMSE
  `sqrt(mean((expected_return_bps-return_bps)^2))`;
- balanced directional accuracy at `p_up > 0.5`, with `p_up=0.5` and exact-zero outcomes both
  classified `up=0`, calculated as `(true_positive_rate+true_negative_rate)/2` and `UNDEFINED` if
  either realized class is absent;
- ten fixed equal-width probability bins `[0.0,0.1) ... [0.9,1.0]`, retaining empty bins. For each
  nonempty bin `gap=abs(mean(p_up)-mean(up))`; ECE is `sum(n_bin/N * gap)` and maximum calibration
  gap is `max(gap)`. Empty bins carry count zero and null means/gap;
- calibration intercept/slope from unpenalized logistic maximum likelihood of `up` on
  `logit(clip(p_up,1e-15,1-1e-15))`, initialized at intercept 0/slope 1, Newton-Raphson maximum 100
  iterations, absolute coefficient-change tolerance `1e-12`. Fewer than 30 rows, one realized
  class, singular Hessian, overflow, separation, or nonconvergence reports `UNDEFINED` and never a
  substituted coefficient;
- every metric by outer fold/year and by admissible prior-completed regime, with sample counts and
  undefined states explicit.

Each secondary predictive metric is reported in `FULL_POPULATION` and `FORECAST_ONLY` form where
mathematically defined. Full-population scoring uses `p_up=0.5` and `expected_return_bps=0` for an
abstention only during metric calculation; forecast fields remain null. Forecast-only results carry
their attained coverage and can never replace a full-population result. Names without an explicit
`FORECAST_ONLY` suffix mean full-population in governance evidence.

No fitted probability recalibrator is allowed in V1. Calibration is an out-of-sample diagnostic.
Adding Platt, isotonic, or another calibrator requires a new specification version and train-only
fitting policy.

### 10.3 Economic and safety diagnostics

Economic diagnostics are never label definitions or alternate hyperparameter objectives. They
include gross and net USD P&L, net return on fixed initial cash, complete spread/slippage/
commission/financing attribution, maximum drawdown, downside deviation, turnover, hit rate,
exposure fraction, mean absolute position fraction, fill/rejection counts, and BASE/ADVERSE/STRESS
sensitivity. Net return is `net_PnL/USD_10000`. On the chronological mark-to-mid equity series after
each event and cost, maximum drawdown bps is
`10000*max_t((running_peak_equity_t-equity_t)/USD_10000)`. With UTC-day normalized net-equity
increments `r_d`, downside deviation is `sqrt(mean(min(r_d,0)^2))`. Turnover is total absolute
filled EUR notional divided by 10,000 EUR. Exposure fraction is quote-to-quote elapsed time with a
nonzero position divided by total elapsed quote time; mean absolute position fraction is the
time-weighted mean of `abs(position_EUR)/10000`. Hit rate is profitable closed round trips over all
closed round trips and is `UNDEFINED` when none closes.

Safety reporting includes worst fold/year/regime primary delta, missing-label and state rates,
abstention coverage and reasons, the fixed coverage-risk curve, block-bootstrap intervals, every
mandatory stress result, data-quality findings, and exact reconciliation failures. There is no
composite score, Sharpe-only gate, or metric substitution after results.

## 11. Frozen cost and simulation policy

These are conservative research assumptions, not broker quotes or fill promises. A later verified
venue schedule may only replace a component with the componentwise maximum of the frozen value and
the documented venue value. No cost may be reduced after any result without a new specification
version whose V1 evidence remains intact.

| Component | `BASE_V1` | `ADVERSE_V1` | `STRESS_V1` |
| --- | ---: | ---: | ---: |
| Observed spread multiplier | 1.0x | 1.5x | 2.0x |
| Fixed adverse slippage per fill | 0.20 bps | 0.90 bps | 2.30 bps |
| Stochastic slippage in primary scenario | 0.00 bps | 0.00 bps | 0.00 bps |
| Commission per million EUR per fill | USD 15 | USD 40 | USD 90 |
| Additional execution latency | 0 ms; still next eligible quote | 250 ms | 1,000 ms |
| Rejection probability | 0% | 5% | 10% |
| Long financing per crossed UTC date | 0.50 bps | 1.00 bps | 2.00 bps |
| Short financing per crossed UTC date | 0.50 bps | 1.00 bps | 2.00 bps |

Spread scaling is symmetric about the observed midpoint and MUST preserve a positive uncrossed
book; raw bid/ask bytes are never changed. Slippage is adverse to order direction. A zero-latency
market order still cannot fill from its evidence quote and uses the next eligible quote. Financing
retains the Foundation V1 UTC-date transition rule; it is not represented as a broker-specific
swap calendar. Any weekday/triple-swap model requires a new version.

Each horizon is simulated separately with initial cash USD 10,000, maximum absolute position
10,000 EUR, target positions in `{-10,000, 0, +10,000}`, daily loss limit 200 bps, emergency
drawdown 500 bps, and liquidation at fold end. A `FORECAST` targets long for `p_up > 0.5`, short for
`p_up < 0.5`, and flat for exactly 0.5; `ABSTAIN` targets no new exposure. Risk-reducing closes
remain permitted and costed.

Rejection draws are paired by a model-independent `execution_opportunity.v1` identity whose
canonical key is `(specification_contract_sha256, evaluation_segment_id, timing_scenario, horizon,
decision_time, transition_leg, stream_id, seed_index)`, where
`evaluation_segment_id` is an outer-fold ID or `PRE_HOLDOUT_VALIDATION`. A target-position change is
canonically decomposed into at most two within-decision slots: `REDUCE_OR_CLOSE=0`, then
`OPEN_OR_INCREASE=1`; a one-leg increase uses slot 1 and a one-leg reduction uses slot 0. This is
never a cumulative, model-path-dependent order ordinal. Candidate, benchmark, model-order, and fill
IDs and cost-scenario ID MUST NOT enter the random key; they are recorded separately. The same
uniform value applies across models and BASE/ADVERSE/STRESS at a shared opportunity, while the
frozen rejection thresholds 0%, 5%, and 10% create nested scenario outcomes. A model or scenario
that emits no order simply leaves that draw unused. Uniforms come from the counter-based generator
frozen in the Phase 1B implementation manifest, with golden vectors reviewed before any fit.

`BASE_V1` is deterministic. `ADVERSE_V1` and `STRESS_V1` each use exactly 256 predeclared common
seed indices `0..255`; daily net-equity increments are averaged across those 256 realizations before
economic uncertainty or promotion tests. A single rejection realization therefore cannot decide a
promotion. The primary scenarios contain no stochastic slippage. Any later stochastic-slippage
study is a separately versioned diagnostic and cannot replace these results.

Every nonlinear diagnostic is first computed on each complete chronological seed path. Reports
retain all 256 seed-indexed values plus arithmetic mean, minimum, maximum, and Type-7 p05, median,
and p95. Max drawdown, downside deviation, hit rate, exposure, turnover, fill/rejection counts, and
other path-dependent values MUST NOT be computed from a seed-mean equity curve. Only additive daily
net-equity increments are seed-averaged for the promotion statistic and its bootstrap. BASE reports
the single deterministic value.

## 12. Frozen walk-forward evaluation

### 12.1 Data roles

- `DEVELOPMENT`: `[2015-01-05T00:00:00Z, 2024-01-01T00:00:00Z)`, 469 source partitions. This is
  the only role used for fitting, inner selection, and six outer evaluations.
- `PRE_HOLDOUT_VALIDATION`: `[2024-01-01T00:00:00Z, 2025-01-06T00:00:00Z)`, 53 partitions. It is a
  one-shot terminal confirmation after every candidate and policy choice is frozen.
- `FINAL_HOLDOUT`: `[2025-01-06T00:00:00Z, 2026-01-05T00:00:00Z)`, 52 partitions. It is excluded
  structurally and MUST NOT appear as an input, path, role option, fold, or diagnostic.

The generic synthetic `reserve_holdout` helper is not the production boundary.

### 12.2 Outer and inner folds

There are exactly six non-overlapping annual outer tests:

| Fold | Expanding train interval | Test interval |
| --- | --- | --- |
| `OUTER_2018` | `[2015-01-05, 2018-01-01)` | `[2018-01-01, 2019-01-01)` |
| `OUTER_2019` | `[2015-01-05, 2019-01-01)` | `[2019-01-01, 2020-01-01)` |
| `OUTER_2020` | `[2015-01-05, 2020-01-01)` | `[2020-01-01, 2021-01-01)` |
| `OUTER_2021` | `[2015-01-05, 2021-01-01)` | `[2021-01-01, 2022-01-01)` |
| `OUTER_2022` | `[2015-01-05, 2022-01-01)` | `[2022-01-01, 2023-01-01)` |
| `OUTER_2023` | `[2015-01-05, 2023-01-01)` | `[2023-01-01, 2024-01-01)` |

For an outer cutoff `C`, the three expanding inner validation windows are exactly
`[C-78 weeks,C-52 weeks)`, `[C-52 weeks,C-26 weeks)`, and `[C-26 weeks,C)`. Each inner training
window begins at 2015-01-05 and ends at its validation start after the purge and embargo below. The
minimum unpurged inner-train span is 52 weeks; otherwise the fold fails.

### 12.3 Leakage boundaries and fitting scope

At every inner or outer boundary `B`, a training sample is admissible only when both its actual
outcome endpoint and `label_available_time` are strictly earlier than `B - PT24H`. This is a
time-based purge plus an embargo equal to the maximum approved horizon; row-count gaps are invalid.
A test decision is included only when its full endpoint tolerance ends inside that test interval.

All transformations, missingness statistics, standardization, feature selection, model fitting,
and hyperparameter selection fit only on the current inner-training IDs. The selected frozen
pipeline is refit on that outer training interval and evaluated once on the outer test. Fitted-row
IDs, fit cutoffs, component hashes, and selection evidence are recorded. Mutating an outer label
cannot change an inner choice.

Candidate families, finite hyperparameter grids, feature-set opportunities, seeds, and model
complexity ordering require a separate immutable `phase_1b_experiment_plan.v1` reviewed before the
first fit. Selection uses only the primary rule in Section 10. No candidate may be added after an
outer result. No fitted probability calibration is permitted in V1.

Each horizon-scoped predeclared challenger is a pipeline plus a finite inner-selected configuration
grid, not one configuration chosen from outer results. After DEVELOPMENT evaluation nominates a
challenger, its final all-DEVELOPMENT configuration is selected by rerunning the same three 26-week
inner windows at cutoff `C=2024-01-01T00:00:00Z`, with the same primary score, complexity, and
canonical-ID tie rules. The chosen pipeline is then refit once on all admissible purged DEVELOPMENT
IDs. No outer test statistic chooses that configuration.

After DEVELOPMENT selection, at most one nominated challenger pipeline per approved horizon is
refit as above. Candidate, feature set, abstention policy, costs, metrics, comparator set,
implementation hashes, and the exact Section 15 hypothesis family are then frozen before
`PRE_HOLDOUT_VALIDATION` is opened. That interval is evaluated exactly once using the same paired-
bootstrap and Holm decision procedure as DEVELOPMENT, in a separate confirmation family containing
every nominated horizon, timing-scenario, predictive-comparator, BASE, and ADVERSE hypothesis.
Every required statistic for a horizon MUST be defined, have the required sign, and have Holm-
adjusted `p < 0.05`; otherwise that horizon-scoped confirmation fails terminally.

The pre-validation outcome cannot select, tune, repair, refit, or add a candidate. Once revealed,
it remains permanently observed and cannot be relabeled as untouched validation for a later
version. A failed horizon appends `REJECTED` for that V1 challenger and stops that horizon's claim;
it does not invalidate an independently passing predeclared horizon, authorize the final holdout,
or permit a same-data retry. A research-champion pointer is created or moved only after that
horizon's confirmation and the independent approval in Section 15.

## 13. Research Journal and Evidence Ledger

Phase 1B MUST implement a canonical append-only event envelope containing schema version,
monotonic sequence, event ID, event kind, UTC recorded time, actor/tool identity, specification
hash, experiment identity, previous-event hash, and event hash. Allowed initial event kinds are:

```text
FORECAST_RECORDED
OUTCOME_RECONCILED
MISTAKE_ATTRIBUTED
EXPERIMENT_STATUS_RECORDED
MODEL_GOVERNANCE_DECIDED
CORRECTION_RECORDED
CHECKPOINT_ANCHORED
```

The ledger is single-writer JSONL: each record is `KAIROS_CANONICAL_JSON_V1` bytes plus exactly one
LF, with no BOM, blank lines, or alternate escaping. `sequence` is contiguous and equals the
one-based physical record number. `event_id` is globally unique within the ledger; duplicate IDs,
duplicate sequences, or a sequence gap stop validation. The first record uses 64 lowercase zeroes
as `previous_event_hash`; every later record uses the exact prior `event_hash`. Each event binds a
strict payload schema and `payload_contract_sha256`. `event_hash` is SHA-256 of
`KAIROS_CANONICAL_JSON_V1` for the event object after removing only `event_hash`; all remaining
envelope and payload fields, including `previous_event_hash`, are hash material. A lock, flush,
fsync, same-handle readback, and exclusive append protocol is mandatory; a partial or conflicting
append stops the ledger and is never auto-repaired.

Every scheduled decision emits exactly one immutable `FORECAST` or `ABSTAIN` record per horizon,
candidate, and timing scenario, including q0-less decisions. A forecast binds forecast/experiment/
model/feature-set/dataset IDs and versions; decision and evidence clocks; exact evidence, state,
regime, source, and source-reputation snapshot identities; horizon; `p_up`; expected return;
uncertainty method and interval; supporting and contradicting evidence; abstention state; code
commit; locked dependency and environment identity; seeds; and all policy hashes.

Outcome reconciliation appends after `label_available_time` and references the forecast. It binds
the realized return and binary direction, prediction error, direction/magnitude/timing result,
calibration contribution, MFE, MAE, realized cost-scenario identity and attribution, postmortem
identity, and source/label hashes. Corrections append and link to the prior reconciliation; nothing
edits or erases the original forecast or outcome record.

Experiment status records cover `REGISTERED`, `RUNNING`, `COMPLETED`, `FAILED`, `ABANDONED`, and
`REJECTED`; every registered experiment eventually receives one terminal event. Failures and
adverse results remain. Large/private artifacts stay outside Git and the ledger; only approved
non-sensitive contract IDs and hashes may be recorded. Final-holdout evidence is prohibited.

The internal hash chain is periodically anchored as `(ledger_id, sequence, head_hash, byte_length,
checkpoint_time, custodian)` in an independently retained checkpoint. Validation against that
anchor rejects modified records, reordered records, concurrent forks, and silent terminal-record
deletion. Storage ownership, lock protocol, retention, privacy classification, and checkpoint
custody MUST be independently approved before production use.

## 14. Mistake Taxonomy V1

Attribution is append-only, evidence-backed, and non-exclusive except as stated:

| Category | Minimum meaning and evidence |
| --- | --- |
| `DIRECTION_ERROR` | Forecast direction differs from the realized binary direction; exact label and forecast are required. |
| `MAGNITUDE_ERROR` | Absolute or interval error breaches a threshold frozen in the experiment plan; realized return and predictive distribution are required. |
| `TIMING_ERROR` | Directional thesis appears in an adjacent predeclared horizon but not the forecast horizon; all relevant frozen-horizon outcomes are required. |
| `REGIME_ERROR` | Error concentration is supported by an available-at-decision regime snapshot and cohort evidence; a single miss is insufficient. |
| `DATA_LATENCY_ERROR` | A declared timing-sensitivity scenario or factual capture audit causally explains evidence arriving too late; hindsight-only latency does not qualify. |
| `SOURCE_ERROR` | Source content was false, stale, missing, conflicting, or later corrected, with immutable source/revision evidence. |
| `CALIBRATION_ERROR` | A predeclared cohort shows probability-frequency miscalibration with uncertainty; a single outcome is insufficient. |
| `MODEL_DISAGREEMENT` | Frozen models materially disagreed at decision time under the experiment threshold; disagreement is diagnostic, not proof one was wrong. |
| `EVENT_SHOCK` | A material event unavailable at decision time explains the outcome, with event and availability evidence. |
| `STRUCTURAL_BREAK` | Predeclared drift/change diagnostics support a persistent relationship change across a cohort, not one surprising point. |
| `COST_UNDERESTIMATION` | Realized or documented cost evidence exceeds the frozen scenario assumption and changes the economic conclusion. |
| `INSUFFICIENT_EVIDENCE` | Available evidence cannot support the forecast or a more specific attribution. |
| `UNKNOWN_UNCLASSIFIED` | No substantive category is supportable after review; it cannot co-occur with another substantive category. |

Direction, magnitude, timing, regime, latency, source, cost, and event categories may co-occur when
each has independent evidence. Every attribution records taxonomy version, evidence references,
causal role (`PRIMARY`, `CONTRIBUTING`, or `CONTEXT`), reviewer, review time, and uncertainty or
confidence basis. No attribution, including a single error, may rewrite parameters, features, a
model, a source reputation snapshot, or the champion pointer automatically.

## 15. Research champion/challenger governance

Statuses are scoped to one specification hash, label version, and horizon:

- a registered immutable candidate starts `CHALLENGER`;
- a challenger may append-transition to `CHAMPION`, `REJECTED`, or `RETIRED`;
- `CHAMPION` means that immutable snapshot passed the research gate; it does not mean the snapshot
  is currently selected;
- replacing a current champion pointer does not retire the former champion;
- a champion may append-transition to `RETIRED` only through an explicit independent review;
- `REJECTED` and `RETIRED` are terminal, retained states; and
- exactly zero or one current champion pointer exists per scope.

Pointer transitions are append-only and are exactly `NONE -> CHAMPION`,
`CHAMPION_A -> CHAMPION_B`, `CHAMPION -> NONE`, or rollback
`CHAMPION_B -> CHAMPION_A`. Every pointer event contains `from_pointer`, `to_pointer`,
`transition_kind`, and `rollback_target_after_move`. Their only mappings are: any
`NONE -> CHAMPION_C` uses `(NONE,C,SELECT, NONE)`; ordinary replacement `A -> B` uses
`(A,B,REPLACE,A)`; reviewed rollback `B -> A` uses `(B,A,ROLLBACK,B)`; and `A -> NONE` uses
`(A,NONE,CLEAR,NONE)`. Any non-`NONE` destination or rollback target MUST already have historical
`CHAMPION` status and MUST NOT be `RETIRED` as of that pointer event's ledger sequence. A later
retirement blocks only future moves to that snapshot and does not retroactively invalidate an
earlier event. Rollback moves only the pointer and never reverses a status. Retiring the current
champion first moves the pointer to another independently reviewed, unretired champion or to
`NONE`. No metric, monitor, drift rule, or process may move a pointer automatically.

Exact comparability requires identical hashes for specification, dataset and scheduled/eligible
`research_sample_id` plus label-record sets, timing scenarios, observation grid, label/horizon,
feature-registry and feature-opportunity policy, folds, preprocessing/calibration policies,
candidate budget, costs, metrics, abstention, stresses, code, environment, and common seeds. The
predeclared candidate-specific selected feature set and model are allowed to differ because they
are the treatment under test; each remains immutable and fully identified. Any other mismatch
blocks a head-to-head claim.

A challenger is first nominated using DEVELOPMENT outer-OOS evidence, then must pass the one-shot
`PRE_HOLDOUT_VALIDATION` confirmation in Section 12. For the first champion,
`incumbent=NONE` and incumbent-only hypotheses are absent by construction. The exact statistical
procedure is:

1. Run each outer fold chronologically before resampling. Predictive paired contributions are
   per-decision full-population `challenger Brier - comparator Brier` values on identical valid-
   label research-sample/label-record pairs and belong to `UTC_DATE(decision_time)`, never the label
   endpoint or availability date. Economic
   contributions are additive UTC-day net-equity increments from each chronological simulator
   curve, including mark-to-mid change from the prior UTC close, spread, slippage, commission,
   financing, rejection, and terminal liquidation on the fold's final day. Divide increments by
   the fixed USD 10,000 initial cash; the promotion economic statistic is the arithmetic mean of
   those normalized daily increments over non-quarantine UTC dates. Never concatenate resampled
   prices, carry a resampled position across a block boundary, or rerun a trading path in bootstrap
   order.
2. For ADVERSE and STRESS, average each model/day increment across the 256 common rejection seeds
   before resampling. Candidate and control day vectors remain paired. BASE has one deterministic
   vector.
3. Within each fold, candidate blocks are every overlapping span of five consecutive UTC dates
   wholly within the test interval and containing neither authorized quarantine date. For each of
   exactly 10,000 replicates, sample blocks with replacement until reaching the fold's original
   non-quarantine UTC-date count and trim only the final block. The counter key is the canonical
   tuple `(specification_contract_sha256, experiment_plan_sha256, gate_role, replicate_index,
   evaluation_segment_id, stream_id=MBB_BLOCK_START, block_draw_ordinal)`. The frozen counter
   generator's unbiased bounded-integer mapping selects a candidate block and has reviewed golden
   vectors; every candidate, comparator, horizon, timing scenario, and economic vector uses the
   identical segment-local date indices. For DEVELOPMENT, pool predictive sums/counts and economic
   increments/day counts across all six resampled outer folds. If a required point estimate or any
   of its resampled statistics is undefined, retain that canonical hypothesis in the family with raw
   `p=1` and status `UNDEFINED`; its horizon fails, while other predeclared family members remain
   evaluable with the original family size.
4. For observed predictive loss difference `d_obs` and resampled `d_star`, test
   `H0: E[d] >= 0` against improvement `< 0` with centered-bootstrap raw
   `p=(1+count((d_star-d_obs) <= d_obs))/(10000+1)`. For observed economic return or paired return
   difference `g_obs`, test `H0: E[g] <= 0` against improvement `> 0` with
   `p=(1+count((g_star-g_obs) >= g_obs))/(10000+1)`. Point estimates MUST also have the required
   sign. Two-sided 95% Type-7 percentile intervals may be reported descriptively but never replace
   this decision rule.
5. DEVELOPMENT uses one global predeclared hypothesis family containing every challenger in the
   experiment plan that is evaluated, including failed or unnominated candidates, all four
   horizons, all four timing scenarios, every mandatory predictive
   benchmark, the comparable incumbent when one exists, and both BASE and ADVERSE economic tests.
   Economic tests are challenger expected net return against zero and challenger-minus-comparator
   net return against every mandatory predictive benchmark, `CAUSAL_MOMENTUM_V1`,
   `CAUSAL_MEAN_REVERSION_V1`, and the incumbent when one exists. The economically identical
   `ZERO_CHANGE_V1`/`NO_TRADE_V1` zero-action path contributes one hypothesis, not two. STRESS is
   mandatory safety evidence but not a positive return hypothesis. No cross-horizon average or
   global model claim is permitted. The canonical family MUST contain at most 500 hypotheses and
   be enumerated before any fit: with 10,000 plus-one bootstrap replicates, a larger Holm family
   cannot attain strict adjusted `p < 0.05` even at the minimum raw p-value. An oversized plan fails
   pre-registration; hypotheses cannot be dropped after results.
6. Apply Holm once to that family at family-wise alpha `0.05`: sort raw p-values ascending with
   canonical hypothesis ID as the tie-breaker. For sorted rank `i` of `m`, set
   `p_adjusted_i=max_{1<=j<=i}(min(1,(m-j+1)*p_j))`, then map adjusted values back to canonical
   hypothesis IDs. Every hypothesis required for a horizon MUST have the correct point-estimate
   sign and adjusted `p < 0.05` for that horizon to be nomination-eligible. If multiple challengers
   are eligible for one horizon, nominate exactly the one with the lowest worst-timing-scenario
   pooled outer-OOS full-population Brier; ties within `1e-12` choose lower declared complexity,
   then lexicographically smallest canonical challenger ID. Economic or stress results cannot
   override this ordering, and unnominated challengers never enter PRE_HOLDOUT validation.
7. The one-shot PRE_HOLDOUT confirmation applies the same formulas and block construction to one
   `PRE_HOLDOUT_VALIDATION` evaluation segment instead of six outer folds; no outer-fold evidence is
   pooled into its point estimates, resamples, or p-values. Its separate family contains only the
   already nominated immutable horizon-scoped challengers, their timing scenarios, comparators,
   and BASE/ADVERSE hypotheses. Every required hypothesis for a horizon must be defined, correctly
   signed, and Holm-pass for that horizon's pointer; a failed horizon is terminal under this
   specification and cannot trigger repair, replacement, or same-data retry.
8. All declared folds, benchmarks, costs, and stress cases must be present, and calibration,
   coverage, missingness, trial-budget, serialization, reconciliation, and causal/data-quality
   evidence must contain no unresolved finding. Finally, an independent human approval event binds
   the complete evidence bundle, multiplicity table, residual uncertainty, exact pointer-event
   fields above, and rollback target or explicit `NONE` before the pointer moves.

Stress results may be adverse and must remain visible; they cannot be deleted or tuned away. The
pointer means only “current research comparator.” It does not change
`model_promotion_authorized=false`, open the final holdout, or authorize paper/live execution.

## 16. Frozen Stress Laboratory V1

Stress cases are divided into four non-interchangeable classes:

- `RESAMPLE_ONLY` reuses recorded forecasts, labels, and chronological daily simulator increments;
- `EXECUTION_ONLY` reuses recorded predictions and target-position requests but recomputes fills,
  holdings, costs, and equity under a cost scenario;
- `INPUT_PATH` keeps the trained artifact, code, registry, and policies fixed but constructs an
  immutable transformed OOS input manifest and reruns causal state, features, inference, endpoint
  selection, labels, and chronological simulation; and
- `PARAMETER_COUNTERFACTUAL` creates an explicitly labeled copy with one frozen parameter
  perturbation consumed at inference/action time, reruns inference/simulation, and never mutates or
  reselects the fitted base artifact; and
- `REFIT_COUNTERFACTUAL` changes exactly one predeclared training hyperparameter, refits a separate
  labeled artifact on the identical active-training IDs, preprocessing, feature set, and seed, and
  performs no selection. The original fitted artifact remains immutable and authoritative.

Thus “no retraining under input stress” never means that predictions are incorrectly held constant
under a changed input path. Conversely, resampling or execution-only cases MUST NOT recompute or
cherry-pick forecasts. Only the explicitly labeled `REFIT_COUNTERFACTUAL` may refit, and it cannot
change rows, features, preprocessing, seed, or any other parameter. Every transform is paired
across candidates and benchmarks. No result may trigger reselection, base-artifact mutation,
scenario deletion, or a changed amplitude.

In this section, `active training interval` means the current purged inner train for an inner
validation diagnostic, the current purged outer train for an outer test, and all admissible
DEVELOPMENT data for one-shot PRE_HOLDOUT_VALIDATION. A stress statistic or threshold MUST NOT use
any later interval.

The required evaluation role is part of every stress identity. Every listed stress except
`CALENDAR_EARLY_MIDDLE_LATE` runs once over each `DEVELOPMENT_OUTER_OOS` evaluation segment and,
after nomination is irreversibly frozen, once over the single `PRE_HOLDOUT_VALIDATION` segment.
`CALENDAR_EARLY_MIDDLE_LATE` is `DEVELOPMENT_OUTER_OOS_ONLY` because its fixed three subperiods are
defined by the six Development outer tests; there is no optional or fabricated PRE_HOLDOUT version.
Here and below, `evaluation_segment_id` means an outer-fold ID in Development or the literal
`PRE_HOLDOUT_VALIDATION`. Inner-validation stress runs may test implementation mechanics but are
not promotion evidence. A required role/case that is absent, undefined, or executed under another
role fails completeness; a PRE_HOLDOUT stress result cannot trigger tuning, replacement, or retry.

Every non-`EXECUTION_ONLY` stress case is evaluated predictively and is simulated economically
under each of BASE, ADVERSE, and STRESS; no cost overlay is optional or averaged across scenarios.
An `INPUT_PATH` spread transform changes the observed spread first, and the Section 11 multiplier
then applies to that transformed spread, so `SPREAD_X3` has effective execution multipliers 3.0x,
4.5x, and 6.0x relative to the original half-spread. `COST_BASE_ADVERSE_STRESS` is the untransformed
three-cost reference rather than a fourth overlay.

| Stress ID | Class | Required roles | Frozen method |
| --- | --- | --- | --- |
| `MBB_5D_10000` | `RESAMPLE_ONLY` | Development + PRE_HOLDOUT | The exact 10,000-replicate segment-local five-UTC-day procedure in Section 15, applied to paired predictive losses and additive daily net-equity increments. This supplies primary uncertainty. |
| `IID_10000_DIAGNOSTIC` | `RESAMPLE_ONLY` | Development + PRE_HOLDOUT | 10,000 paired resamples of individual valid-label decision IDs using a common counter stream; dependence-unsafe and descriptive only. |
| `CALENDAR_EARLY_MIDDLE_LATE` | `RESAMPLE_ONLY` | Development only | Report immutable outer OOS records separately for `[2018,2020)`, `[2020,2022)`, and `[2022,2024)`; no reweighting or refit. |
| `HEAVY_TAIL_T3` | `INPUT_PATH` | Development + PRE_HOLDOUT | Estimate the sample standard deviation (`n-1` divisor) of complete PT1M midpoint log returns from the active training interval only. Anchor at its final complete midpoint. For each complete evaluation PT1M bucket in time order, draw a common counter-based Student-t(3) variate, divide by `sqrt(3)`, and set the synthetic minute log return to `2*sigma*z`. At each original tick ordinal `j=1..n`, log-linearly interpolate `j/n` of that minute return; retain timestamps, original spread bps, and sizes. Missing buckets remain missing. |
| `VOLATILITY_X2_X4` | `INPUT_PATH` | Development + PRE_HOLDOUT | Anchor at the final complete active-training midpoint and recursively multiply every canonical evaluation tick-to-tick midpoint log-return increment by exactly 2 or 4. Preserve timestamps, spread bps, sizes, and ordering; rebuild all dependent evidence. |
| `SPREAD_X3` | `INPUT_PATH` | Development + PRE_HOLDOUT | Symmetrically triple each observed half-spread about the unchanged midpoint, preserving positive uncrossed prices or failing explicitly; rebuild spread-dependent state, inference, and execution. |
| `LIQUIDITY_HALF_QUARTER` | `INPUT_PATH` | Development + PRE_HOLDOUT | Within each complete PT1M bucket retain the first and last quote plus one-based ordinals divisible by 2 or 4, respectively; scale both quoted-size fields by exactly 0.5 or 0.25. Preserve retained event times/order and apply ordinary missing/stale rules. |
| `LATENCY_PLUS_1S_5S` | `INPUT_PATH` | Development + PRE_HOLDOUT | Add exactly 1,000 ms or 5,000 ms to every evidence `available_time` and to execution latency, then rerun eligibility and the frozen pipeline; nothing is shifted earlier. |
| `GAP_5M_60M` | `INPUT_PATH` | Development + PRE_HOLDOUT | For each evaluation segment/duration, enumerate PT5M-aligned starts whose full interval contains only complete PT1M buckets and stays inside the segment and outside quarantine. Rank starts by SHA-256 of canonical JSON `(specification hash, stress ID, evaluation_segment_id, timing, horizon, duration, start)` with start time as tie-breaker; take the first 100 distinct starts or fail. Each placement is a separate paired scenario that masks `[start,start+duration)`. |
| `STRUCTURAL_BREAK_MIDPOINT` | `INPUT_PATH` | Development + PRE_HOLDOUT | At the first PT1M boundary at or after the exact UTC midpoint of each evaluation segment, apply `VOLATILITY_X2` and a 2x spread transform jointly through segment end. |
| `REGIME_STRATA_AND_TAIL_WEIGHT` | `RESAMPLE_ONLY` | Development + PRE_HOLDOUT | Report each admissible prior-completed regime stratum. Separately define a complete day's market return as `10000*(P1D_UTC_close_d/P1D_UTC_close_(d-1)-1)` only when both exact consecutive UTC calendar days are COMPLETE; missing/incomplete predecessors make it ineligible, never skipped. Weight an eligible evaluation day 3x when the absolute value exceeds the Type-7 95th percentile of the identically defined active-training series; all other eligible days weight 1x. This is market return, not strategy/equity return. |
| `PARAMETER_SENSITIVITY` | `PARAMETER_COUNTERFACTUAL` + `REFIT_COUNTERFACTUAL` | Development + PRE_HOLDOUT | For every nonzero continuous inference/action constant, use the inference counterfactual; for every nonzero continuous training hyperparameter, use the separate same-training-IDs refit. In both cases set `v_counterfactual=v*(1+delta)` one at a time for `delta` in `{-0.20,-0.10,+0.10,+0.20}`. A zero value records four explicit `IDENTICAL_ZERO_BASELINE` cases rather than inventing an epsilon. Learned coefficients, intercepts, and scalers are never directly perturbed. Invalid domains fail explicitly; categorical values are unchanged. |
| `COST_BASE_ADVERSE_STRESS` | `EXECUTION_ONLY` | Development + PRE_HOLDOUT | Run the exact Section 11 BASE, ADVERSE, and STRESS scenarios with identical non-cost configuration, fixed target requests, and common opportunity draws. |

Before any fit, a tracked `phase_1b_stress_transform_policy.v1` MUST bind the counter generator and
golden vectors, Student-t inverse-CDF implementation, binary64/Decimal boundary, rounding, input
ordering, path reconstruction, derived-manifest schema, and implementation hashes. It may implement
only the rules and amplitudes above; any semantic choice or change requires Phase 1A V2. All
required stress IDs and their enumerated cases appear exactly once. Unsupported numerical
conditions produce an explicit failed result, not an omitted row. These are scientific sensitivity
tests, not claims about a probable future market path.

## 17. Abstention as a first-class output

Every scheduled grid instant emits a discriminated `FORECAST | ABSTAIN` union for every candidate,
horizon, and timing scenario, even when q0 is absent. `FORECAST` requires `p_up`, expected return,
uncertainty, and a null abstention reason. `ABSTAIN` has null forecast probability and point estimate
and requires exactly one primary reason, an optional canonical set of secondary reasons, causal
evidence IDs, the measured trigger value where one exists, and an abstention-policy hash. A
pre-abstention probability used by `HIGH_UNCERTAINTY` may be retained only as labeled trigger
evidence; it is not a forecast and is never substituted into scoring.

Allowed primary reasons are exactly:

```text
DATA_QUALITY_FAILURE
SOURCE_CONFLICT
SOURCE_STALE
REGIME_UNSUPPORTED
INSUFFICIENT_EVIDENCE
OUT_OF_DISTRIBUTION
HIGH_UNCERTAINTY
```

The mandatory priority and trigger policy is:

Every fitted abstention statistic uses only the active fit's admissible training IDs: current inner
train for inner validation, purged outer train for an outer test, and all admissible DEVELOPMENT
data for PRE_HOLDOUT_VALIDATION. No outer-test, later inner-validation, or pre-validation row may
enter an earlier threshold or support count.

1. `DATA_QUALITY_FAILURE`: a quote at the decision boundary is invalid/crossed or a required input
   intersects an as-known incomplete outage/quarantine state. A systemic hash, contract, lineage,
   or reconciliation failure stops the entire experiment instead of abstaining.
2. `SOURCE_CONFLICT`: an unresolved source conflict with `available_time <= decision_time` affects a
   required dependency.
3. `SOURCE_STALE`: no valid q0 satisfies the exact 30-second freshness rule.
4. `REGIME_UNSUPPORTED`: the immutable model/benchmark configuration sets
   `hard_regime_required=true` and the causal prior-day regime is missing or its exact
   five-dimensional tuple has fewer than 200 active-training observations. A model with a frozen
   explicit fallback sets that flag false and follows the fallback instead.
5. `INSUFFICIENT_EVIDENCE`: q0 exists, but a required non-regime admissible feature is missing or its
   frozen warm-up is incomplete.
6. `OUT_OF_DISTRIBUTION`: for any numeric model input, the active-training-only standardized absolute
   z-score exceeds 6. If train standard deviation is zero, an equal value has z=0 and a different
   value is OOD. Non-numeric registry features require predeclared train-only support rules in the
   experiment plan.
7. `HIGH_UNCERTAINTY`: after all earlier checks, a computed `p_up` lies in the closed interval
   `[0.45,0.55]`.

The first matched item is primary; every other matched item is retained as a secondary reason in
the exact enum order above. A future external-source policy may define a stricter, hash-bound
`SOURCE_CONFLICT` predicate but cannot weaken these rules or make a grid instant disappear. Every
candidate and benchmark applies this complete policy to its own pre-abstention score and feature
view. The data-quality, conflict, stale, and non-model-specific missing-evidence predicates are
shared; model-dependent OOD, regime-support, and uncertainty decisions remain visible in
full-population scoring.

Abstention means no new exposure/target flat; genuine risk-reducing closure remains allowed and all
costs remain counted. `ABSTAIN` is not the legacy label `HOLD` and not the economic `NO_TRADE`
control.

Reports reconcile exactly
`total scheduled grid = q0-less abstentions + q0-present forecasts + q0-present abstentions`. They
separately report observation-availability coverage (`q0-present / total scheduled`), total-grid
forecast coverage (`forecasts / total scheduled`), valid-label forecast coverage
(`valid-label forecasts / all valid-label scheduled decisions`), every reason rate, regime/fold/
horizon coverage, and longest abstention run.

Selective Brier uses only valid-label `FORECAST` records. Full-population Brier uses every valid-
label scheduled decision and substitutes neutral `p_up=0.5` only while scoring an `ABSTAIN`; the
neutral value is never written as its forecast. The fixed coverage-risk curve ranks valid-label
forecasts by descending `abs(p_up-0.5)`, ties by canonical forecast ID, and reports Brier at target
valid-label population coverage 10%, 20%, ..., 100%. A level above attained valid-label forecast
coverage is `UNSUPPORTED`; abstentions are never given an invented confidence rank. Economics
covers the complete chronological window, including flat periods and risk-reducing closes.
All-abstain is a valid, durable result but cannot pass the positive after-cost promotion boundary
or hide poor full-population calibration.

## 18. Specification identity and change control

The tracked manifest is canonical UTF-8 without BOM, sorted-key `ensure_ascii=True` JSON with
two-space indentation, LF line endings, and one final newline. Its
`specification_contract_sha256` is SHA-256 over `KAIROS_CANONICAL_JSON_V1` after removing only that
field. The manifest also pins the SHA-256 of this normative Markdown, whose canonical form is UTF-8
NFC, LF, no BOM, and one final newline.

The semantic contract hash is the Phase 1A specification identity. The raw manifest-file SHA-256
is separately reported so byte-format drift is detectable. Neither contains the eventual commit
that carries itself. Git commit identity and PR checks are independent publication evidence.

Any normative change to a horizon, label, clock, observation, state, admissibility rule, family,
benchmark, metric, cost, fold, journal, taxonomy, governance rule, stress, abstention rule, or hash
input requires a new explicit specification version and ADR. V1 remains immutable. Results under
one version cannot be silently pooled with another. Typographical supporting-document changes do
not change V1 only when neither normative document nor manifest changes.

## 19. Required implementation and leakage tests

Phase 1B is incomplete until all applicable tests below pass with at least 95% total branch
coverage:

| Test group | Required proof |
| --- | --- |
| Clocks and future leakage | Reject missing availability and event-time fallback; mutate every post-decision source without changing prior features; verify factual ingestion basis, all four timing scenarios, exact same-instant ingest/state/regime/decision precedence, and latest-invalid-versus-older-valid q0 selection. |
| Revisions and reputation | Initial as-known observations and reputation snapshots remain byte-identical after later corrections/outcomes; future evidence at the cutoff is rejected. |
| UTC, closure, and DST | Reject naive times; exercise exact grid/bucket boundaries, both IANA DST transitions for any future calendar, closure/outage missingness, late arrivals, and source-clock disagreement. |
| Labels | Verify exact elapsed endpoints, scenario-specific endpoint watermark and 30-second tolerance, no early absence finalization, late-after-bound source-policy failure, first-invalid-versus-later-valid qh selection, as-of q0 age, Decimal/tie rounding, zero direction, binary Brier target, missing/crossed/stale quotes, overlap, measurement-path quarantine intersection, feature-set-independent identity/missingness, and no bid/ask execution or cost term in the formula. |
| Purge and embargo | Property-test every horizon's actual outcome and availability intervals at all inner/outer boundaries; no row-count proxy or overlapping outer test. |
| Fold fitting | Mutating later inner, outer, or pre-validation outcomes cannot change earlier preprocessing, feature selection, candidate choice, abstention/OOD/regime-support thresholds, or fit IDs; every fitted statistic and ID uses the active admissible train subset. |
| State aggregation | Shuffled/tied input gives identical bytes/hash; exact ordering, watermark, half-open boundaries, Type-7 quantiles, Decimal rounding, empty/outage/quarantine buckets, late revisions, and all permitted resolutions are deterministic. Current/future day mutations cannot alter an earlier regime snapshot; exact ADR-0014 policy hashes and prior-calendar-day missingness are enforced. |
| Registry, identity, and specification drift | Every normative feature field, dependency, implementation, review, status, membership, document byte, or manifest semantic change changes identity or fails; changing feature view/model identity changes `feature_view_id` but not paired `research_sample_id`/label hash, while changing q0 payload, horizon, timing, or dataset role changes sample identity; V1 expected hashes remain pinned. |
| Benchmarks and metrics | Mandatory set appears exactly once; exact feature opportunity and formulas/fallbacks hold; AR1 rejects adjacent labels unavailable at the current training decision; fitted IDs are causal; row pairing and decision-date clustering are exact; binary scoring, pooled weighting, fold-order invariance, bin edges including 1.0, empty bins, ECE/maximum-gap weighting, and the frozen calibration estimator/undefined cases are correct. |
| Costs and simulator | `BASE < ADVERSE < STRESS` componentwise; spread scaling preserves midpoint/book validity; per-fill attribution, UTC-day financing, fixed initial cash, additive-only 256-seed averaging, exact per-seed nonlinear summaries, model-independent segment/decision/transition-leg draws remain paired across models with different histories/reversals, same scenario IDs, and exact reconciliation hold. |
| Journal immutability | Reject edit, reorder, duplicate, concurrent fork, correction overwrite, missing terminal event, and chain-tail truncation against an external `(sequence, head_hash)` anchor. |
| Statistical gate and pre-validation | Golden-test fold-local day blocks, pooled statistics, centered plus-one p-values and attainable minimum, `m<=500` preflight, Holm ordering/ties, global DEVELOPMENT family, deterministic nomination, separate one-shot confirmation family, undefined-as-p=1 handling, outer-outcome selection invariance, and terminal no-retry behavior. |
| Champion governance | Test every legal/illegal status and exact pointer-event mapping, `NONE` selection after initial/cleared state, replacement without retirement, reviewed rollback to a champion unretired at that sequence, later-retirement non-retroactivity, retirement to another/`NONE`, independent approval, and each comparability-hash mismatch; rejected/retired evidence remains readable. |
| Stress | Paired block IDs, transform placements/bytes, counter golden vectors, class-specific recomputation/refit boundaries, all three required cost overlays and spread-transform composition, and derived manifests are deterministic; base artifacts never mutate; every required stress/case appears once; missing/deleted results fail; parameter grid and costs cannot drift. |
| Abstention | Enforce total-grid identity and exact q0-less/q0-present reconciliation, reason exclusivity/priority/thresholds, active-fold fit scope, benchmark application including ZERO_CHANGE high-uncertainty abstention, causal evidence, no new risk, coverage denominators, fixed confidence ranking and unsupported levels, all-abstain behavior, neutral full-population scoring, and policy-hash drift. |
| Structural holdout exclusion | Production research APIs reject any final-holdout role/path before filesystem calls; traps prove no open, stat, resolve, enumerate, hash, sample, or decompression of a final-holdout payload. |

The repository contains a tiny static test for the manifest/document hashes and canonical bytes.
It is specification validation only, not a research engine.

## 20. Staged implementation and stop conditions

The only permissible Phase 1B order is:

1. implement strict clock, observation, state, registry, label, benchmark, metric, cost, journal,
   governance, stress, and abstention contracts plus synthetic/property tests;
2. implement deterministic adapters and state generation against synthetic fixtures, preserving the
   existing production-adapter guard and structural holdout exclusion;
3. pre-register the exact admissible feature versions, finite candidate and hyperparameter budget,
   environment lock, reviewer identities, and experiment-plan hash;
4. independently review causality, identity, costs, multiple-comparison policy, test coverage, and
   private-data access plan; and only then
5. seek separate authorization for production DEVELOPMENT-role model fitting.

Any ambiguity, drift, hash mismatch, missing benchmark/stress, unexpected data access, ledger
failure, or causal-review finding stops the work. It does not permit an operator default. The
PRE_HOLDOUT_VALIDATION role remains unopened until the one-shot confirmation; the final holdout
remains sealed until a much later, separate irreversible decision after all research choices are
frozen.
