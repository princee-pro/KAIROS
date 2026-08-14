# KAIROS walk-forward research design

## Purpose and boundary

Foundation 0.4 provides a deterministic framework for testing research candidates without leaking
future information. The production Foundation gates are complete, and the canonical pre-holdout
dataset is ready only for a separately scoped performance-research package. No predictive value,
profitable strategy, or promotion right has been established. The checked-in synthetic data still
cannot promote a model, and any candidate must produce credible after-cost out-of-sample evidence
under the existing provenance, quality, uncertainty, and review gates.

## Information-time contract

Every feature row records the evidence quote, the source event identifiers used to calculate it, and
the latest `available_time` among those sources. A row is usable only when every source was available
at or before the row's decision time. Feature construction is backward-looking and never reads the
label horizon.

Every label records both its decision time and its later `label_available_time`. The label compares
an executable entry on the quote after the decision with an executable exit after the configured
horizon. Spread and the configured round-trip cost buffer are included before assigning BUY, SELL,
or HOLD. A training fold may use a label only after that label became available.

## Development, folds, and untouched holdout

The final chronological block is reserved as the holdout before any fold is created. The holdout
indices are not returned by the development splitter. A write-once holdout ledger records only a
sealed commitment during development. Opening the holdout requires an explicit purpose and produces
an irreversible audit record; a second opening attempt fails closed.

That generic `HoldoutRecordV1` lifecycle remains the synthetic Foundation 0.4 mechanism. The
production Dukascopy boundary uses the separate [ADR-0015](adr/0015-metadata-only-sealed-holdout-commitment.md)
`dukascopy_sealed_holdout_commitment.v1` contract. It commits to exact metadata for source
partitions 522-573 while performing no open, resolve, stat or hash operation on a holdout tick
payload. The production contract is SEALED-only; its reserved artifact cannot be read, created or
opened through the generic ledger. The real commitment was created at approved UTC time
`2026-08-11T12:59:52.421Z` and independently verified unchanged with
`holdout_payload_read=false`. Its `SEALED` state does not authorize holdout access.

Development folds are chronological and expanding. A purge removes training observations whose
label interval could overlap a test block. An embargo is an additional gap between the last eligible
training observation and the first test observation. Tests assert that train and test indices are
ordered, disjoint, non-overlapping by label horizon, and outside the holdout.

## Nested selection and preprocessing

Candidate selection occurs only inside each outer training block. Inner chronological folds use the
same causal rules. The deterministic standardizer is fitted once per training partition and stores
the latest feature availability time and a hash of the exact fitted rows. Transforming validation or
test rows cannot mutate this state.

Foundation 0.4 supplies transparent linear score candidates solely to exercise the framework on
synthetic fixtures. Candidate weights are declared, not optimized against the outer test or holdout.
Inner validation chooses among the declared candidates by Brier score, with candidate identifier as
the deterministic tie-breaker.

## Calibration, regimes, costs, and baselines

Predicted probabilities are reported in fixed reliability bins with Brier score and expected
calibration error. Results are also separated into declared LOW, NORMAL, and HIGH volatility/spread
regimes. Empty regimes remain explicit instead of being silently omitted.

Before those strategy-conditioned diagnostics may run on production data,
[ADR-0014](adr/0014-causal-regime-coverage-gate.md) requires a different, descriptive
regime-coverage gate over the canonical pre-holdout dataset. Its frozen
policy uses only completed prior eligible UTC days and receives no labels, candidates, trades or
P&L. Volatility, spread, liquidity/activity, trend/range and stress/calm bands must meet predeclared
count, share and multi-year floors. The two UTC dates touched by the known 5,536-row quarantine are
recorded as incomplete and receive neither classification nor causal-history credit. The gate
cannot inspect final-holdout payloads. The reviewed production report passed with 3,128 daily
observations, no underrepresented regime, no finding, and the exact warnings
`KNOWN_QUARANTINE_DAYS_EXCLUDED_FROM_CLASSIFICATION_AND_CAUSAL_HISTORY:2024-10-09,2024-10-10`
and `MISSING_WEEKDAY_BUCKETS:2`.

Each selected candidate is converted to target-position research orders and passed through the
existing simulator. The same fold is also evaluated with no-trade, momentum, mean-reversion, and
breakout controls. Base and adverse cost configurations are separate, hashed scenarios. Gross P&L,
net P&L, every cost category, and audit hashes remain available in the simulator reports.

## Trial identity and promotion gate

The append-only trial registry hashes the dataset manifest, feature and label configuration,
simulation scenarios, code version, random seed, folds, candidate parameters, metrics, previous
record hash, and current record hash. Duplicate trial identities and broken chains fail closed.

A synthetic dataset always produces `promotion_eligible=false`, regardless of its numerical result.
For licensed data, promotion still requires all outer folds, adverse costs, calibration, regime
coverage, and transparent after-cost baselines to pass a separately reviewed policy. Foundation 0.4
does not authorize broker connectivity, paper execution, or live capital.

The production materialization, independent validation, passed ADR-0014 report, and verified
ADR-0015 commitment do not change the sealed-holdout or promotion boundaries. The final
`dukascopy_research_readiness_attestation.v1` was created at `2026-08-14T19:16:21.514Z` from
repository commit `d771e8d8da9bc6e230863bb2999fecc92725b755` and independently reviewed
contract-valid and unchanged. Its file SHA-256 is
`b37a1ae2bbfb3998e2b57ea4850c5175c9083ac9df89c35c02e688f6347ee4be`; its contract SHA-256 is
`0706ea7b63de2667db0d897c8bc76c91505080bb18e76647a11f3d897975f53c`.

All three Foundation blockers are closed. `performance_research_ready=true` with
`performance_research_blockers=[]` only for
`CANONICAL_PRE_HOLDOUT_PERFORMANCE_RESEARCH_ONLY`. It does not authorize a final-holdout opening,
model promotion, paper or live execution, broker connectivity, capital deployment, or a claim of
predictive value or profitability. The
[final Foundation closure record](data-sources/dukascopy-foundation-closure-2026-08-14.md) preserves
the non-sensitive reviewed facts. The final 52-partition holdout remains SEALED and untouched.

## Relationship to Intelligence & Performance Research — Phase 1

Phase 1 is design-only at this checkpoint. Its point-in-time information architecture must carry
`event_time`, `available_time`, and `ingested_time`, handle revisions explicitly, and preserve
source identity and provenance. A deterministic multi-horizon state engine may be specified for
tick, second, minute, and hour views, but every rolling window and derived state must remain causal.

The causal feature registry must bind each feature ID/version to source dependencies, availability
rule, lookback, transformation, missing-data rule, leakage tests, and lineage hash. A benchmark
library must establish causal persistence, historical-conditional, simple time-series,
linear/logistic, and carefully specified momentum/reversion controls before sophisticated models;
none is assumed to have an edge.

Research evaluations must append forecasts, evidence, versions, regimes, probabilities,
uncertainty, horizons, later outcomes, errors, calibration, experiments, promotion/rejection,
postmortems, and drift to the Research Journal and Evidence Ledger. Error review uses the versioned
mistake taxonomy, and future external intelligence requires source reputation, licensing,
availability, revision, latency, and health contracts.

Champion and challenger snapshots remain immutable and use identical evidence and evaluation
windows. Promotion requires explicit review of calibration, drift, realistic costs, and a
robustness package covering bootstrap and sensitivity analysis plus heavy-tail, spread, latency,
liquidity, volatility, structural-break, and regime stresses. No failure may trigger silent model
modification or automatic promotion.

Future live paper observation may record forward inputs and journaled forecasts only after separate
review. It cannot access a broker, automate execution, move capital, or open the final holdout by
implication. Any final-holdout use remains a later, separately reviewed irreversible decision after
the entire research specification and all choices are frozen.
