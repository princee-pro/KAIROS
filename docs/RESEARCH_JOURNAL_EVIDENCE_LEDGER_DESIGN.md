# Research Journal and Evidence Ledger - design proposal

Status: Design only. This document does not authorize implementation, model fitting, final-holdout
access, model promotion, paper services, or live execution.

Foundation readiness is complete only for
`CANONICAL_PRE_HOLDOUT_PERFORMANCE_RESEARCH_ONLY`. The reviewed attestation does not establish
predictive value or profitability and does not authorize model promotion, execution, capital
deployment, or access to the 52-partition SEALED final holdout.

## Purpose

A future Research Journal and Evidence Ledger should make every research claim traceable to the
exact evidence available when it was made. It should preserve failed work as carefully as successful
work, prevent silent result replacement, and support an explicit champion-versus-challenger process
without allowing a model or agent to modify itself silently.

## Append-only, tamper-evident record

Each event should use a canonical versioned schema and include a monotonic sequence, event ID, UTC
recorded time, actor/tool identity, prior-event hash, and its own deterministic SHA-256. Periodic
signed or independently stored checkpoints can anchor the chain. Corrections should append a new
event that references the superseded claim; no event should be edited or deleted.

The ledger should record:

- forecast, prediction, and evidence IDs; `event_time`, `available_time`, `ingested_time`, decision
  time, and later outcome-availability time; exact feature/model/dataset versions and
  manifest/lineage hashes; regime; probabilities; uncertainty; forecast horizon; and decision
  threshold;
- supporting and contradicting evidence, assumptions, exclusions, missing coverage, and known
  limitations at prediction time;
- realized outcomes, forecast errors, mistake-taxonomy attributions, calibration bins, scoring
  rules, cost assumptions, and the time at which outcomes became observable;
- experiment definitions, candidate configurations, seeds, fold assignments, promotion and
  rejection decisions, failures, postmortems, and unresolved review findings; and
- drift observations for data, regime mix, calibration, costs, features, and model behavior.

Large or private artifacts should remain outside the ledger. The record should contain only their
approved content hashes, strict contract identifiers, access classification, and lineage pointers.
Sealed-holdout artifacts must remain absent until a separately authorized final-review event.

## Mistake taxonomy

Attribution should use a versioned, non-exclusive taxonomy so a single forecast can carry multiple
reviewed causes without rewriting its original record:

- `DIRECTION_ERROR`
- `MAGNITUDE_ERROR`
- `TIMING_ERROR`
- `REGIME_ERROR`
- `DATA_LATENCY_ERROR`
- `SOURCE_ERROR`
- `CALIBRATION_ERROR`
- `EVENT_SHOCK`
- `STRUCTURAL_BREAK`
- `COST_UNDERESTIMATION`
- `INSUFFICIENT_EVIDENCE`

Each attribution event should record its evidence, confidence, reviewer, taxonomy version, and UTC
time. `INSUFFICIENT_EVIDENCE` is a valid conclusion; the ledger must not force a directional story
when the available evidence does not support one.

## Champion versus challenger

- A champion is an immutable released snapshot referenced by an explicit pointer event. A challenger
  is a separate immutable candidate with a new ID; training or evaluation never mutates either.
- Champion and challengers must be compared under the same predeclared folds, costs, regimes,
  calibration metrics, uncertainty rules, and rejection thresholds. Failed challengers remain in
  the ledger.
- Promotion requires an append-only decision linking the complete evidence bundle, independent
  review, gate results, and rollback target. Rejection records the reason and contrary evidence.
- Changing a model, dataset, feature, threshold, or policy creates a new version and a new experiment.
  No LLM, model, background process, or operator shortcut may silently update the champion or erase
  an adverse result.
- Drift can trigger a review, demotion, or research stop, but cannot auto-promote a challenger or
  connect a model to execution.

## Relationship to the next intelligence phase

**KAIROS INTELLIGENCE & PERFORMANCE RESEARCH — PHASE 1** should place this ledger behind a
point-in-time information architecture, multi-horizon market-state engine, and versioned causal
feature registry. Tick, second, minute, and hour state must use rolling causal windows and retain
deterministic lineage for volatility, spread/liquidity/activity, trend/range, and regime context.
Every feature must bind its feature ID/version, source dependencies, availability rule, lookback,
transformation, missing-data rule, leakage-test result, and lineage hash.

Market, macro-release, central-bank, rates/yields, economic-calendar, news, cross-asset, commodity,
risk-sentiment, and legitimate positioning inputs need explicit source ID/version, licensing,
reliability, event/available/ingestion times, revision policy, latency, health, and historical
usefulness before they can support a forecast. Reputation changes must append new dated evidence;
they must never retroactively alter what was historically available.

The prediction journal should later reconcile each forecast to the outcome only when that outcome
became observable. Error attribution should separate data, availability, regime, calibration, cost,
feature, and model causes. Calibration and drift monitoring should remain regime-aware and feed
explicit review events, not silent parameter or model changes.

The research console may surface intelligence, forecasts, realized outcomes, error attribution,
experiments, champion/challenger comparisons, drift, and calibration. A future separately reviewed
live paper-observation mode may observe inputs and record forecasts only. It must not obtain broker
credentials or account access, submit an order, automate execution, or deploy capital.

Before sophisticated candidates, the journal must support causal no-change/persistence,
historical-conditional, simple autoregressive/time-series, simple linear/logistic, and carefully
specified momentum/reversion benchmarks. None is presumed to have an edge. Champion/challenger
evidence must also retain bootstrap and sensitivity results plus heavy-tail, spread, latency,
liquidity, volatility, structural-break, and regime stresses.

## Design gates before implementation

A separately reviewed implementation decision should define storage ownership, canonical
serialization, signing/checkpoint custody, concurrency, retention, privacy classifications,
outcome-finalization rules, metric contracts, independent-review roles, and recovery from a broken
hash chain. It must preserve KAIROS point-in-time semantics and the existing trial and holdout
ledgers rather than invent a parallel bypass.
