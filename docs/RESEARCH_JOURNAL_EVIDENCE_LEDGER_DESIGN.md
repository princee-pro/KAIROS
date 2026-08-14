# Research Journal and Evidence Ledger - design proposal

Status: Design only. This document does not authorize implementation, model fitting, final-holdout
access, model promotion, paper services, or live execution.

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

- prediction and evidence IDs, exact model/version, dataset/manifest/lineage hashes, regime label,
  event availability cutoff, probabilities, uncertainty, forecast horizon, and decision threshold;
- supporting and contradicting evidence, assumptions, exclusions, missing coverage, and known
  limitations at prediction time;
- realized outcomes, attribution errors, calibration bins, scoring rules, cost assumptions, and the
  time at which outcomes became observable;
- experiment definitions, candidate configurations, seeds, fold assignments, promotion and
  rejection decisions, failures, postmortems, and unresolved review findings; and
- drift observations for data, regime mix, calibration, costs, features, and model behavior.

Large or private artifacts should remain outside the ledger. The record should contain only their
approved content hashes, strict contract identifiers, access classification, and lineage pointers.
Sealed-holdout artifacts must remain absent until a separately authorized final-review event.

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

The broader next-phase design should place this ledger behind a point-in-time market-intelligence
layer, multi-source real-time ingestion architecture, and versioned causal feature registry.
Market, news, macro, rates, and cross-asset inputs need explicit source identity, licensing,
availability, revision, staleness, and missingness contracts before they can support a forecast.
Every feature must bind its source IDs, availability cutoff, lookback, code/configuration hash, and
leakage-test result.

The prediction journal should later reconcile each forecast to the outcome only when that outcome
became observable. Error attribution should separate data, availability, regime, calibration, cost,
feature, and model causes. Calibration and drift monitoring should remain regime-aware and feed
explicit review events, not silent parameter or model changes.

The research console may surface intelligence, forecasts, realized outcomes, error attribution,
experiments, champion/challenger comparisons, drift, and calibration. A future separately reviewed
live paper-observation mode may observe inputs and record forecasts only. It must not obtain broker
credentials or account access, submit an order, automate execution, or deploy capital.

## Design gates before implementation

A separately reviewed implementation decision should define storage ownership, canonical
serialization, signing/checkpoint custody, concurrency, retention, privacy classifications,
outcome-finalization rules, metric contracts, independent-review roles, and recovery from a broken
hash chain. It must preserve KAIROS point-in-time semantics and the existing trial and holdout
ledgers rather than invent a parallel bypass.
