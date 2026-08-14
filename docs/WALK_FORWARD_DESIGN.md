# KAIROS walk-forward research design

## Purpose and boundary

Foundation 0.4 provides a deterministic framework for testing research candidates without leaking
future information. The production Foundation gates are complete, and the canonical pre-holdout
dataset is ready only for a separately scoped performance-research package. No predictive value,
profitable strategy, or promotion right has been established. The checked-in synthetic data still
cannot promote a model, and any candidate must produce credible after-cost out-of-sample evidence
under the existing provenance, quality, uncertainty, and review gates.

## Foundation V1 information-time mechanics

Every feature row records the evidence quote, the source event identifiers used to calculate it, and
the latest `available_time` among those sources. A row is usable only when every source was available
at or before the row's decision time. Feature construction is backward-looking and never reads the
label horizon.

Every legacy label records both its decision time and its later `label_available_time`. The
Foundation executable label compares a later bid/ask entry and exit plus a configurable cost buffer
before assigning BUY, SELL, or HOLD. A training fold may use it only after the label became
available. This remains valid synthetic-framework history, but it is not the Phase 1 predictive
target: costs would redefine its class and HOLD's soft 0.5 target is not a binary calibration
outcome.

## Frozen Phase 1A replacement

The normative
[`kairos_phase_1a_causal_research_specification.v1`](PHASE_1A_CAUSAL_RESEARCH_SPECIFICATION.md)
preserves Foundation V1 and introduces new versioned semantics. It distinguishes real-world
`event_time`, legitimate historical `available_time`, factual KAIROS `ingested_time`, and a
five-minute-grid `decision_time`; modeled legacy `received_time` is not renamed as ingestion.

Phase 1 uses elapsed `PT5M`, `PT1H`, `PT4H`, and `PT24H` horizons. Its sole initial label is the
cost-independent future midpoint return in bps plus binary `up = 1[return_bps > 0]`. Bid/ask and
all costs remain in economic simulation. Actual outcome and label-availability intervals drive
time-based purge, and the embargo is 24 hours.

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

Foundation development folds are chronological and expanding. Phase 1A freezes six annual outer
tests for 2018–2023 on the DEVELOPMENT role, three trailing 26-week inner validations per cutoff,
actual-time purge, and a 24-hour embargo. The 2024-01-01 through 2025-01-06
PRE_HOLDOUT_VALIDATION role is one-shot terminal confirmation after every choice freezes. The
production final holdout never enters an API or fold.

## Nested selection and preprocessing

Candidate configuration occurs only inside each active training block. For each outer cutoff, the
three chronological inner windows pool full-population Brier by observation within each timing
scenario; selection minimizes the worst of the four timing scores, then breaks exact ties by lower
declared complexity and canonical ID. The deterministic standardizer and every fitted abstention or
feature-selection statistic use only that inner train and retain hashes of the exact fitted rows.
Transforming validation or test rows cannot mutate this state.

Foundation 0.4 supplies transparent linear score candidates solely to exercise the framework on
synthetic fixtures. Candidate weights are declared, not optimized against the outer test or holdout.
For a nominated horizon-scoped challenger, the same three-window rule runs once at the 2024 cutoff
to select its final all-DEVELOPMENT configuration before the one-shot pre-holdout confirmation.
Outer results never select that configuration.

## Calibration, regimes, costs, and baselines

Foundation predicted probabilities are reported in reliability bins with Brier score and expected
calibration error, including its synthetic LOW/NORMAL/HIGH regime diagnostic. Phase 1A instead
freezes full-population genuinely binary Brier score as the sole primary metric, ten fixed bins, no
fitted V1 calibrator, and only the immediately preceding available five-dimensional daily regime
snapshot or an explicit missing state. The two regime identities are not aliases.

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

Each future selected candidate is converted to a fixed target-position research policy and passed
through the existing simulator. Phase 1A requires seven predictive benchmarks, no-trade plus causal
momentum/reversion economic controls, and exact BASE, ADVERSE, and STRESS costs on identical
windows. Gross P&L, net P&L, every cost category, and audit hashes remain diagnostics; they cannot
change the predictive label or replace the primary metric.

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

Phase 1A is frozen under [ADR-0017](adr/0017-phase-1a-causal-research-specification-freeze.md),
semantic SHA-256 `20c61e8e526a64aa84c93987aadb6180674ab1587ae3c928c679b87b2e009855`.
It specifies but does not implement the state engine, feature registry, Evidence Ledger, source
reputation, taxonomy, research champion lifecycle, stress suite, or abstention contracts.

Phase 1B implementation and fixture validation require separate review. Before production fitting,
an immutable experiment plan must bind the exact admissible features, finite candidates and
hyperparameters, code/environment, seeds, and budget. Future external sources and live paper
observation remain outside Phase 1A. No failure may cause silent modification, no research champion
pointer grants model-promotion authority, and final-holdout use remains a later separately reviewed
irreversible decision.
