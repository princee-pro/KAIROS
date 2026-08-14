# KAIROS

KAIROS is an evidence-gated foreign-exchange research system. Its goal is to test whether a
selective EUR/USD strategy can produce positive expected value **after** spread, fees, slippage,
financing, uncertainty, and risk limits. It does not promise profit and it is not allowed to trade
live in this phase.

## Current checkpoint: Foundation 0.4 complete; Phase 1A specification frozen

This repository currently contains:

- immutable, versioned market, macro, signal, and risk contracts;
- UTC-only timestamp validation and point-in-time availability rules;
- a deterministic logical replay clock and event engine;
- canonical event and replay-chain hashes for auditability;
- an append-only raw-event store with a record hash chain and single-writer lock;
- strict canonical JSONL and Parquet interchange adapters;
- reproducible dataset manifests with file, configuration, schema, source, and time lineage;
- fail-closed checks for stale or future data, spread, source health, duplicates, gaps,
  regressions, source order, and conflicting feeds;
- a pinned golden fixture that proves data quality and deterministic replay end to end;
- a deterministic event-driven simulator with side-correct bid/ask fills;
- explicit spread, seeded slippage, commission, financing, latency, rejection, and gap costs;
- maximum-position, daily-loss, and emergency-flat risk states;
- honest no-trade, momentum, mean-reversion, and breakout baselines;
- exact gross-to-net P&L reconciliation and pinned simulation audit hashes;
- executable bid/ask labels and backward-looking point-in-time features;
- expanding chronological folds with label-overlap purging and an explicit embargo;
- nested candidate selection and preprocessing fitted only inside each training partition;
- calibration bins, volatility/spread regime reporting, and adverse-cost scenarios;
- a write-once final-holdout ledger and append-only hash-chained trial registry;
- synthetic walk-forward verification that correctly blocks promotion and reports losing folds;
- official-JForex acquisition contracts with immutable gzip partitions, exact boundary checks,
  repeated-batch revision comparison, and private source-evidence hashes;
- fingerprint-bound adjudication for one independently reproduced historical-source anomaly,
  without weakening or rewriting the failed raw evidence;
- create-once logical lineage for the authorized exclusion, with development, pre-holdout, and
  sealed-holdout roles enforced before any derived tick materialization;
- read-only verification of the create-once canonical-source decision plus a repository-pinned,
  destination-safe materialization preflight that never opens tick payloads;
- an ADR-0013 guarded production materializer that reruns that full guard in-process, rechecks
  immutable state immediately before staging, and publishes create-once output without replacement;
- a verified post-materialization record for 522 canonical pre-holdout partitions and an
  independently passed validation report, while all 52 final-holdout partitions remain sealed;
- a passed ADR-0014 causal descriptive regime-coverage review with a hash-frozen policy and
  conservative treatment of the two UTC dates touched by the registered quarantine;
- an ADR-0015 metadata-only production holdout commitment, created SEALED and independently
  verified unchanged without opening, resolving, statting, or hashing a final-holdout tick payload;
- an ADR-0016 metadata-only final readiness attestation, created once and independently reviewed as
  contract-valid and unchanged, authorizing only canonical pre-holdout performance research;
- a hash-frozen Phase 1A causal research specification covering clocks, elapsed horizons, labels,
  feature admission, benchmarks, metrics, costs, walk-forward folds, evidence governance, stress,
  abstention, and leakage tests before any model comparison;
- a responsive React/TypeScript research console with overview, quality, replay, risk-sandbox,
  simulator, walk-forward, and evidence-gate views;
- architecture decisions that explicitly prohibit broker/live-trading work at this stage.

There are no broker credentials, executable orders, promoted predictive models, live data, or
live-money capabilities. Simulation orders exist only as immutable research messages. The
transparent score candidates exercise the evaluation framework on synthetic data; they are not
validated market models. The frontend has no backend execution path.

## The beginner explanation

Before KAIROS can learn anything, it needs trustworthy answers to six questions:

1. **What exactly did the system receive?** The contracts define valid records.
2. **When was that information actually available?** `available_time` prevents future information
   from silently entering a historical test.
3. **Can we prove the dataset was not silently changed?** The raw store, interchange hashes, and
   manifest provide an audit trail.
4. **Will the same history always replay the same way?** The replay engine sorts events by a fixed
   rule and produces an audit hash.
5. **Does an apparent gain survive realistic execution costs and risk limits?** The simulator uses
   executable bid/ask prices, attributes costs, and can reject or forcibly flatten exposure.
6. **Did the research learn from the future or repeatedly inspect its final exam?** Purging,
   embargo, nested selection, train-only preprocessing, and the sealed holdout prevent those errors.

If these foundations are wrong, even an excellent-looking AI backtest can be fake.

## Requirements

- Python 3.12+
- [uv](https://docs.astral.sh/uv/) for the isolated environment
- Git
- Node.js 22+ for the local research console

## Setup on Windows PowerShell

From the `KAIROS` folder:

```powershell
uv sync --extra dev
uv run ruff check .
uv run mypy
uv run pytest
uv run python scripts/demo_replay.py
uv run python scripts/demo_simulator.py
uv run python scripts/demo_walk_forward.py
cd frontend
npm install
npm run dev
```

If PowerShell says `uv` is unknown, install it first:

```powershell
winget install --id=astral-sh.uv -e
```

Close and reopen PowerShell, then repeat the setup commands.

## Setup on macOS or Linux

```bash
uv sync --extra dev
uv run ruff check .
uv run mypy
uv run pytest
uv run python scripts/demo_replay.py
uv run python scripts/demo_simulator.py
uv run python scripts/demo_walk_forward.py
cd frontend
npm install
npm run dev
```

## One-command quality check

On systems with `make`:

```bash
make check
```

The Python quality gate requires at least 95% test coverage. A failed check blocks the next phase.
The frontend has separate strict TypeScript and production-build checks:

```bash
cd frontend
npm run typecheck
npm run build
```

Open the local URL printed by `npm run dev`. The interface is a research control surface, not a
trading terminal.

## Validate a dataset

The checked-in golden JSONL fixture can be validated without a broker or network connection:

```bash
uv run python scripts/validate_dataset.py \
  tests/fixtures/golden/eurusd_quotes.jsonl \
  --format jsonl \
  --allow-source golden-synthetic
```

A zero exit code and `"passed": true` mean the configured data-quality checks passed. This does not
mean a strategy or model is profitable.

## Adjudicate the registered Dukascopy source anomaly

The raw large-batch validator must be run first and is expected to remain failed for the registered
2024-10-09/10 quote anomaly. From the repository root, use the private unchanged batch and frozen
report paths:

```powershell
uv run python scripts/adjudicate_dukascopy_batch.py `
  "D:\KAIROS_PRIVATE\raw\eur_usd\dukascopy\jforex-partitioned\20150105_20260105_p7d\a050ef31-1133-4afe-b833-aecfc0cb6a1a" `
  "D:\KAIROS_PRIVATE\validation\large-run-1-a050ef31-1133-4afe-b833-aecfc0cb6a1a\validation-report.json" `
  --output "D:\KAIROS_PRIVATE\validation\large-run-1-a050ef31-1133-4afe-b833-aecfc0cb6a1a\quarantine-adjudication-report.json"
```

Exit code zero and `"adjudication_passed": true` authorize only creation of a separately manifested
derived dataset that excludes the exact registered half-open interval. They do not make the raw
batch pass, authorize performance research, or establish an edge. The output is create-once and is
never overwritten.

## Freeze the pre-holdout derived lineage

After the adjudication report passes, freeze the logical research view before copying or rewriting
any tick data:

```powershell
uv run python scripts/plan_dukascopy_derived_dataset.py `
  "D:\KAIROS_PRIVATE\raw\eur_usd\dukascopy\jforex-partitioned\20150105_20260105_p7d\a050ef31-1133-4afe-b833-aecfc0cb6a1a" `
  "D:\KAIROS_PRIVATE\validation\large-run-1-a050ef31-1133-4afe-b833-aecfc0cb6a1a\quarantine-adjudication-report.json" `
  --output "D:\KAIROS_PRIVATE\validation\large-run-1-a050ef31-1133-4afe-b833-aecfc0cb6a1a\derived-lineage-plan.json"
```

The planner is fail-closed and create-once. It includes 469 development and 53 pre-holdout
validation partitions, excludes all 52 sealed-holdout partitions, and records the exact 5,536-row
quarantine. It does not materialize a new tick dataset, open holdout tick files, make the raw batch
pass, or authorize performance research. See
[`ADR-0010`](docs/adr/0010-pre-holdout-logical-lineage-freeze.md).

## Reviewed production gates and completed readiness attestation

Reviewed external evidence records that the ADR-0014 production regime review passed at repository
commit `a6bb2cb45b2ce3f631652d599b46ad04a86341c7`. It covers 3,128 daily observations over
`[2015-01-05T00:00:00+00:00, 2025-01-06T00:00:00+00:00)`, with
`underrepresented_regimes=[]`, `findings=[]`, and report SHA-256
`c61e9efa3842cbc72b22f5f31864733353a61e75adfcb75971f69c4b5d975a16`. Its two warnings
remain evidence and must be preserved exactly and in order:

1. `KNOWN_QUARANTINE_DAYS_EXCLUDED_FROM_CLASSIFICATION_AND_CAUSAL_HISTORY:2024-10-09,2024-10-10`
2. `MISSING_WEEKDAY_BUCKETS:2`

The ADR-0015 commitment was then created at approved UTC time `2026-08-11T12:59:52.421Z` and
independently verified unchanged. It remains `SEALED`, covers exactly partitions 522 through 573,
records `holdout_payload_read=false`, and has file SHA-256
`16229b6e423ce0bef374d0ff41a1b25e44db1d7bceb969bf7ee26990d7e247e0` and contract
SHA-256 `361c74f01e5577f0851b94b4d1882c05446960c068d87c8b7ede12595ad81b85`.
Accordingly, `REGIME_COVERAGE_REVIEW_REQUIRED` and `SEALED_HOLDOUT_COMMITMENT_REQUIRED` are
closed. Do not rerun either gate or its verifier. The complete non-sensitive evidence is recorded in
the [final Foundation reconciliation](docs/data-sources/dukascopy-final-foundation-reconciliation-2026-08-11.md).

ADR-0016 implements a final metadata-only reconciliation. It reads only the frozen policy, canonical
dataset manifest, validation report, regime report, and one-record SEALED commitment. Its public
entry points accept no tick, partition, raw, feature, label, strategy, trade, or P&L path. The
separately approved create-once production attestation was created at
`2026-08-14T19:16:21.514Z` from exact repository commit
`d771e8d8da9bc6e230863bb2999fecc92725b755`. Independent post-creation review found the
`dukascopy_research_readiness_attestation.v1` contract valid and the artifact unchanged. The file
SHA-256 is `b37a1ae2bbfb3998e2b57ea4850c5175c9083ac9df89c35c02e688f6347ee4be`; the contract SHA-256
is `0706ea7b63de2667db0d897c8bc76c91505080bb18e76647a11f3d897975f53c`.

All three Foundation blockers are now closed, `performance_research_ready=true`, and
`performance_research_blockers=[]` for the narrow scope
`CANONICAL_PRE_HOLDOUT_PERFORMANCE_RESEARCH_ONLY`. This does not open the final holdout or
establish predictive value or profitability. `final_holdout_open_authorized`,
`predictive_value_established`, `profitable_strategy_established`, `model_promotion_authorized`,
`live_trading_authorized`, `broker_connectivity_authorized`, `execution_authorized`, and
`capital_deployment_authorized` all remain `false`. The final 52-partition holdout remains `SEALED`,
with `holdout_payload_read=false` and `holdout_action=DO_NOT_READ_OR_MATERIALIZE`. Do not rerun the
attestation. See [`ADR-0016`](docs/adr/0016-final-dukascopy-research-readiness-attestation.md) and the
[Foundation closure record](docs/data-sources/dukascopy-foundation-closure-2026-08-14.md).

## Run the cost-aware golden scenario

```bash
uv run python scripts/demo_simulator.py
```

The demonstration compares four non-AI controls on eight synthetic quotes. The expected output
contains both gains and losses. Its purpose is to verify execution accounting, deterministic audit
hashes, and transparent cost attribution—not to estimate future returns. See
`docs/SIMULATOR_ASSUMPTIONS.md` for the exact rules and current limitations.

## Run the synthetic walk-forward proof

```bash
uv run python scripts/demo_walk_forward.py
```

The demonstration creates five purged and embargoed outer folds, selects a transparent score rule
inside each outer training block, reports calibration, and evaluates base and adverse execution
costs through the simulator. All displayed folds lose money after costs. This is a successful safety
result: the framework reports failure instead of manufacturing an edge. The four-row final holdout
remains sealed, and synthetic data permanently block promotion.

## Safety boundary

The following are prohibited until separate, reviewed work packages authorize them:

- live broker credentials or live account IDs;
- code that submits, modifies, or cancels orders;
- martingale, grid recovery, averaging down, or leverage escalation;
- AI/LLM output connected directly to execution;
- model promotion before leakage, walk-forward, and adverse-cost tests pass;
- opening the final holdout for exploratory tuning or repeated inspection;
- claims of guaranteed returns, near-zero loss, or a proven edge.

`KAIROS_LIVE_TRADING_ENABLED=false` is documentary in this checkpoint because no execution code
exists at all. Later phases must enforce environment isolation in code, network policy, credentials,
and broker configuration—not only an environment variable.

## Repository map

```text
src/kairos/contracts/  strict versioned data and decision messages
src/kairos/data/       storage, adapters, manifests, and quality gates
src/kairos/replay/     deterministic logical clock and replay engine
src/kairos/simulator/  order, fill, cost, risk, and baseline simulation
src/kairos/research/   causal features, labels, folds, diagnostics, audits, and evaluation
tests/                 invariant, ordering, hashing, and safety tests
scripts/               money-free local demonstrations
docs/adr/              architecture decisions and non-negotiable boundaries
frontend/              local research console using synthetic UI data
tools/dukascopy-jforex/ historical-only official-API pilot and partitioned exporters; no order engine
```

## Next approved work

Foundation 0.4 is complete. The canonical pre-holdout Dukascopy dataset has been materialized,
independently validated, and narrowly authorized for the next performance-research phase by the
completed readiness attestation.
Dukascopy Support supplied written permission on 2026-07-21 for the private research uses described
by the user and directed the project to its official JForex Strategy API. Two private one-week API
acquisitions passed the technical contract on 2026-07-22 and returned byte-identical tick payloads;
the acquisition and repeatability gates now pass. The supplied website CSVs still remain format
samples rather than research evidence. See the
[`intake decision`](docs/data-sources/dukascopy-intake-2026-07-18.md) and
[`official API pilot validation`](docs/data-sources/dukascopy-jforex-pilot-validation-2026-07-22.md).

The historical replay policy and versioned JForex adapter gate pass under the explicitly
modeled sensitivity policy in
[`ADR-0007`](docs/adr/0007-modeled-historical-quote-availability.md); the delays are not represented
as observed live latency. The scalable official-JForex acquisition path is now implemented under
[`ADR-0008`](docs/adr/0008-partitioned-jforex-acquisition.md): fixed UTC partitions, immutable gzip
callbacks, frozen manifests, exact boundary reconciliation, repeated-batch revision comparison, and
private evidence hashing. The external-drive and clean-host gates passed: the dedicated Seagate
volume is native NTFS, the narrow JForex junction passed its byte probe, and the routed one-week
smoke passed. The unchanged exporter then completed the first 574-partition acquisition with
304,218,623 callbacks and all 573 boundaries checked.

Strict raw validation found one bounded malformed-quote interval in
`p00509_20241007_20241014`. Two targeted official-JForex repeats—including one after the local
cache was deleted—reproduced byte-identical compressed and decompressed payloads. The raw batch
therefore remains failed and immutable, while
[`ADR-0009`](docs/adr/0009-fingerprint-bound-source-anomaly-quarantine.md) permits only an exact,
registry-bound exclusion in a new derived dataset. See the
[`first large-run validation`](docs/data-sources/dukascopy-jforex-large-run-1-validation-2026-07-31.md).

The local ADR-0009 adjudications authorize the same exact 5,536-row derived exclusion while
leaving both raw batches failed. The ADR-0010 create-once plan passed independent reconciliation:
all 522 pre-holdout entries match the frozen source manifests, the exclusion count is exact, and all
52 holdout partitions are absent. The quarantine-aware comparison then passed on 2026-08-04:
574/574 partitions are byte-identical, with zero revisions, sequence mismatches, or findings. See
the [`comparison record`](docs/data-sources/dukascopy-jforex-adjudicated-comparison-2026-08-04.md).

Under [`ADR-0011`](docs/adr/0011-byte-identical-canonical-source-selection.md), the first
acquisition is canonical only because the frozen lineage already references it; the second remains
immutable byte-identical corroborating evidence. On 2026-08-08 the unchanged private decision
passed read-only verification at commit `4ce673c8b76d4a4f2dd9bd588b3976f959ef7d1a`: its SHA-256 is
`69e4c814e54472a679f55f483fac4f59c72a517c679d42de192437b601613863`, its serialization is
`LEGACY_WINDOWS_CRLF_EQUIVALENT`, and all 574 partitions remain `BYTE_IDENTICAL`. The canonical
batch is `a050ef31-1133-4afe-b833-aecfc0cb6a1a`; the corroborating batch is
`ea2f9510-7f20-4c6a-b3f7-c5c04c499685`. Raw evidence remains immutable and the holdout remains
`DO_NOT_READ_OR_MATERIALIZE`.

The post-materialization handoff received on 2026-08-11 records production materialization `PASS`
at exact repository commit `fa4f7b3e79ea9833bd2429cfa08acb9f3f364ed5`. The canonical run
produced 522 derived partitions and 280,870,803 callbacks after exactly 5,536 registered rows were
excluded. Independent validation passed for the same 522 partitions and 280,870,803 callbacks,
with `findings=[]`, `raw_evidence_read=false`, and `holdout_payload_read=false`. The validation
report SHA-256 is
`ebf217d4a6d5154022a5e5b7616c6f2de9887121a4dc85dd402d728ce7cc13aa`. See the
[`post-materialization validation record`](docs/data-sources/dukascopy-canonical-materialization-validation-handoff-2026-08-11.md).

The separately reviewed ADR-0014 production regime report passed, the ADR-0015 commitment was
created SEALED and independently verified unchanged, and the ADR-0016 production readiness
attestation was created once and independently reviewed as contract-valid and unchanged. All three
Foundation blockers are closed. `performance_research_ready=true` and
`performance_research_blockers=[]` apply only to
`CANONICAL_PRE_HOLDOUT_PERFORMANCE_RESEARCH_ONLY`; they do not establish a trading edge or authorize
the final holdout, model promotion, broker connectivity, execution, or capital deployment.

Phase 1A is now frozen in the
[`causal research specification`](docs/PHASE_1A_CAUSAL_RESEARCH_SPECIFICATION.md) and
[`ADR-0017`](docs/adr/0017-phase-1a-causal-research-specification-freeze.md). The specification
semantic SHA-256 is `20c61e8e526a64aa84c93987aadb6180674ab1587ae3c928c679b87b2e009855`;
the tracked manifest-file SHA-256 is
`3ad00fc5ef2755f96783e5bf55aeacc7ee7e4d2f292db18840ec9e92a145d215`. It freezes the scientific
rules but fits no model and calculates no profitability. The next possible package is separately
reviewed Phase 1B contract/engine implementation and fixture testing. Production fitting remains
unauthorized until an exact feature registry and finite experiment plan are independently frozen.
The 52-partition final holdout remains SEALED.

The supporting, non-authorizing proposal for the future append-only research journal and evidence
ledger is recorded in
[`RESEARCH_JOURNAL_EVIDENCE_LEDGER_DESIGN.md`](docs/RESEARCH_JOURNAL_EVIDENCE_LEDGER_DESIGN.md).
The approved interval, capacity, evidence, and holdout roles remain recorded in the
[`multi-year preflight`](docs/data-sources/dukascopy-jforex-multiyear-preflight-2026-07-22.md).
