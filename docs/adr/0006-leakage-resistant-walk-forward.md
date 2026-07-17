# ADR-0006: Leakage-resistant walk-forward research before model promotion

- Status: Accepted
- Date: 2026-07-17

## Context

Random train/test splits, globally fitted preprocessing, overlapping outcome windows, repeated
holdout inspection, and cost-free scoring can all manufacture an apparent market edge. A model name
or a high in-sample score does not correct these failures.

## Decision

KAIROS reserves the final chronological holdout before development. Development uses expanding
walk-forward folds with explicit purging and embargo. Features declare their source events and
latest information time; executable labels declare when their future outcome becomes available.
Training rejects any row whose feature or label was not available by the fold cutoff.

Preprocessing is fitted inside each training partition. Candidate selection is nested inside the
outer training fold. Outer tests and the holdout cannot select parameters. Probabilities receive
calibration diagnostics, and results are separated by volatility/spread regime. Every candidate and
transparent baseline is evaluated by the existing cost-aware simulator under base and adverse costs.

Trial identity includes all data, feature, label, fold, candidate, simulator, seed, code, and metric
inputs and is stored in a hash-chained append-only registry. Holdout opening is a write-once audited
operation. Synthetic or unlicensed data can verify the framework but can never unlock promotion.

## Consequences

- Fewer observations remain available because causal labels, purge gaps, embargo, and holdout are
  deliberately expensive safeguards.
- Preprocessing and candidate selection repeat within folds instead of using one global fit.
- Synthetic demonstrations may show positive numbers but remain permanently marked non-promotable.
- A failed adverse-cost fold or missing regime evidence cannot be averaged away.
- Foundation 0.4 still has no broker, execution service, live signal, or profitability claim.
