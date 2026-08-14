# ADR-0017: Freeze the Phase 1A causal research specification

- Status: Accepted; specification frozen, implementation not authorized by this decision
- Date: 2026-08-15

## Context

Foundation 0.4 is complete. The reviewed readiness attestation authorizes research only on the
canonical PRE-HOLDOUT dataset under
`CANONICAL_PRE_HOLDOUT_PERFORMANCE_RESEARCH_ONLY`. It does not establish predictive value or
profitability, authorize model promotion, or open the 52-partition final holdout.

KAIROS already has strong causal primitives: UTC and availability-first replay, strict contracts,
immutable dataset lineage, a side-correct cost-aware simulator, chronological purged folds,
train-only preprocessing, deterministic trial identities, a hash-chained registry, and a causal
daily regime policy. Those primitives do not yet freeze the production research observation,
elapsed horizons, predictive target, feature admission, benchmark strength, metrics, costs,
calendar folds, experiment ledger, stress suite, abstention, or research champion transitions.

Three inherited semantics cannot be reused by renaming them:

1. historical `received_time` is modeled from provider time and is not factual KAIROS ingestion;
2. the legacy executable BUY/HOLD/SELL label embeds bid/ask and a configurable cost threshold, and
   its soft HOLD target is not a binary calibration outcome; and
3. synthetic LOW/NORMAL/HIGH `MarketRegime` is not the ADR-0014 five-dimensional causal daily
   regime classification.

Without one frozen specification, model work could select horizons, labels, metrics, baselines,
costs, folds, or stresses after seeing results.

## Decision

KAIROS adopts
[`kairos_phase_1a_causal_research_specification.v1`](../PHASE_1A_CAUSAL_RESEARCH_SPECIFICATION.md)
as the sole normative Phase 1A research policy. Its tracked manifest is
[`kairos_phase_1a_specification_manifest.v1`](../../policies/kairos-phase-1a-specification-manifest-v1.json).

The frozen identity is:

| Field | SHA-256 |
| --- | --- |
| Specification semantic contract | `20c61e8e526a64aa84c93987aadb6180674ab1587ae3c928c679b87b2e009855` |
| Manifest file | `3ad00fc5ef2755f96783e5bf55aeacc7ee7e4d2f292db18840ec9e92a145d215` |
| Normative document | `f232b716f9c27e13efa4c44393256e8de3627eabf5cfc0ebca95a03ab074f8c2` |

The decision freezes, before any model comparison:

- factual `event_time`, observer `available_time`, factual `ingested_time`, and exact
  `decision_time` semantics without mutating legacy contracts;
- a five-minute UTC decision grid offset by ten seconds, a 30-second quote freshness/label endpoint
  tolerance, and exact observation identity;
- elapsed horizons `PT5M`, `PT1H`, `PT4H`, and `PT24H`;
- one cost-independent `future_mid_return.v1` label family plus a genuinely binary `up` projection;
- a reusable tick/one-second/one-minute/five-minute/one-hour/completed-day state hierarchy and the
  prior-completed causal regime rule;
- a status-gated, hash-bound causal feature registry and six initial research feature families;
- future-only external-source and point-in-time vector reputation contracts, with no source
  connection authorized now;
- seven mandatory predictive benchmarks and three mandatory economic controls;
- binary Brier score as the sole primary predictive metric, with separately frozen predictive,
  calibration, economic, and safety diagnostics;
- componentwise ordered BASE, ADVERSE, and STRESS cost assumptions;
- six expanding annual outer tests from 2018 through 2023, three 26-week inner validations per
  cutoff, actual-time purge, a 24-hour embargo, and one irreversible 2024 pre-holdout confirmation;
- append-only forecast/outcome evidence, Mistake Taxonomy V1, immutable research
  champion/challenger governance, the mandatory Stress Laboratory, and explicit abstention; and
- deterministic specification identity, versioned change control, and a complete implementation
  test plan.

The existing four Dukascopy modeled-availability scenarios remain mandatory. Costs never redefine
labels. No cross-horizon average may hide a failed horizon. The 2024–2025 pre-holdout-validation
role may be evaluated once only after all choices freeze and can never become tuning data. The
final holdout is structurally absent.

## Identity and change control

The manifest is canonical UTF-8 sorted-key JSON with LF endings. Its semantic hash excludes only
its own hash field and pins the canonical normative-document hash. A repository test verifies both
contract and exact file bytes. The eventual Git commit is publication evidence and is deliberately
not self-referenced by the manifest.

Any normative change after this freeze creates a new explicit specification version and a new ADR;
V1 evidence remains immutable and separate. Changing only a summary document cannot change the
normative rules.

## Implementation boundary

This ADR does not authorize fitting, tuning, production-state construction, external-data access,
profitability calculation, model promotion, final-holdout access, paper/live services, broker
connectivity, execution, or capital deployment.

The next possible package is separately reviewed Phase 1B implementation and fixture validation.
Before any production fit, that package must pre-register the exact admissible feature versions,
finite model/hyperparameter grid, seeds, environment lock, implementation hashes, and experiment
budget. Production model comparison then requires another explicit authorization.

## Consequences

- Research rules can be checked before results rather than reconstructed afterward.
- Existing Foundation schemas retain their historical meanings; Phase 1B must introduce new
  versions where semantics differ.
- Strong transparent benchmarks, identical evidence windows, realistic costs, and dependence-aware
  uncertainty are mandatory rather than optional comparisons.
- Failed experiments, abstentions, adverse stresses, rejected challengers, and later corrections
  remain durable evidence.
- No specification outcome can change any Foundation negative-authority flag. The final holdout
  remains SEALED and Checkpoint 0.5 remains locked.

## Rejected alternatives

- Reuse the legacy executable action label: it couples the target to mutable costs and makes HOLD a
  soft outcome.
- Treat ingestion as historical availability: factual backfill storage occurred years after the
  market event and is an audit clock, not a causal-observer clock.
- Evaluate dozens of horizons or indicators: this creates an avoidable multiple-testing surface.
- Choose one favorable timing or cost scenario: this hides known uncertainty.
- Tune on the pre-holdout validation role or repeatedly open the final holdout: this destroys the
  evidential boundary.
- Let drift or a classified mistake update a model automatically: this erases experiment identity
  and bypasses reviewed governance.
