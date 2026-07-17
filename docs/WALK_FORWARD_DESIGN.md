# KAIROS walk-forward research design

## Purpose and boundary

Foundation 0.4 provides a deterministic framework for testing research candidates without leaking
future information. It does not train or promote a market model from the checked-in synthetic data.
Promotion remains blocked until a licensed, point-in-time dataset passes the existing provenance and
quality gates and produces credible after-cost out-of-sample evidence.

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
