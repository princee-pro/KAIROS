# KAIROS contributor instructions

## Mission

Build an evidence-gated EUR/USD research system that tests for positive expected value after all
realistic costs and uncertainty. Never claim guaranteed profit, near-zero loss, or a proven edge
without valid out-of-sample evidence.

## Current boundary

- Foundation 0.4 contains contracts, deterministic replay, trustworthy-data components, a
  cost-aware simulator, transparent baselines, leakage-resistant walk-forward research, sealed
  holdout and trial-audit controls, and a local research console.
- Do not add broker credentials, account identifiers, broker connectivity, or code that submits,
  modifies, or cancels an order.
- Do not connect an LLM or predictive model to execution.
- Do not implement martingale, grid recovery, averaging down, or leverage escalation.
- Only synthetic data are checked in. They may verify mechanics but can never promote a model.
- Dukascopy permission is recorded for the user's private research use. Two official JForex API
  pilot acquisitions passed technical validation and were byte-identical on 2026-07-22. The
  offline modeled-availability adapter passes all required pilot scenarios. The partitioned batch
  exporter compiled in JForex demo, and two controlled one-week runtime batches passed with
  byte-identical partitions and payload bytes identical to both earlier pilots. Two independent
  two-partition boundary-smoke batches passed with byte-identical partitions, 963,951 unchanged
  keyed rows, and one clean adjacent boundary per batch. On 2026-07-29 the user approved the exact
  574-week range and sealed holdout. After a clean Windows reinstall, the dedicated Seagate disk
  was explicitly authorized, formatted as native NTFS, verified healthy, and routed through a
  narrow junction. The routed byte probe and one-week smoke passed. The first 574-partition batch
  then completed with 304,218,623 callbacks and 573 checked boundaries. Strict raw validation
  failed only on a bounded quote anomaly in `p00509_20241007_20241014`: 5,536 unique invalid rows
  in `[2024-10-09T23:05:00.000Z, 2024-10-10T01:00:00.055Z)`. Two targeted repeats—including one
  after deleting the JForex local cache—reproduced byte-identical compressed and decompressed
  payloads. ADR-0009 permits only an exact fingerprint-bound derived exclusion; the raw batch
  remains failed and immutable. The local adjudicator passed against the frozen evidence, removed
  exactly 5,536 callbacks in its authorized accounting view, and left 304,213,087 callbacks in the
  full-batch accounting. ADR-0010 implements the next gate as a create-once logical lineage plan:
  469 development partitions and 53 pre-holdout-validation partitions are eligible, while all 52
  final-holdout partitions remain outside the development lineage. The private ADR-0010 plan then
  passed independent reconciliation with zero entry mismatches, exactly 5,536 quarantined rows,
  and no holdout leakage. A second independent 574-partition acquisition completed with the same
  304,218,623 callbacks, the same two raw block findings, and the same one version warning. Its
  ADR-0009 adjudication independently passed against the identical frozen anomaly scope and
  authorized the same 5,536-row derived exclusion while keeping the raw batch failed. The
  quarantine-aware comparison passed: all 574 provider payloads were byte-identical, with zero
  revisions and zero findings. ADR-0011 binds the first batch as canonical only because the frozen
  lineage already references it; the second batch remains immutable independent corroboration. On
  2026-08-08 the unchanged private canonical-source decision passed read-only verification at
  repository commit `4ce673c8b76d4a4f2dd9bd588b3976f959ef7d1a`; its SHA-256 is
  `69e4c814e54472a679f55f483fac4f59c72a517c679d42de192437b601613863`, its
  serialization is `LEGACY_WINDOWS_CRLF_EQUIVALENT`, and all 574 partitions remain
  `BYTE_IDENTICAL`. That gate authorized later materialization; raw evidence remains immutable, and
  the holdout remains `DO_NOT_READ_OR_MATERIALIZE`. The post-materialization handoff received on
  2026-08-11 records a production materialization `PASS` at repository commit
  `fa4f7b3e79ea9833bd2429cfa08acb9f3f364ed5`. The canonical run produced 522 derived
  partitions and 280,870,803 callbacks after the exact approved 5,536-row exclusion; all 52
  final-holdout partitions remained sealed. Independent validation also passed for all 522
  partitions and 280,870,803 callbacks, with exactly 5,536 quarantined rows, `findings=[]`,
  `raw_evidence_read=false`, and `holdout_payload_read=false`. The validation-report SHA-256 is
  `ebf217d4a6d5154022a5e5b7616c6f2de9887121a4dc85dd402d728ce7cc13aa`.
  `performance_research_ready` remains false with exactly two blockers:
  `REGIME_COVERAGE_REVIEW_REQUIRED` and `SEALED_HOLDOUT_COMMITMENT_REQUIRED`.
  ADR-0014 and ADR-0015 now implement fixture-tested, production-pinned gates for those two
  blockers. The real production regime review has not run and the real sealed-holdout commitment
  has not been created; implementation alone closes neither blocker.
- Licensed point-in-time data, independent review, and all research gates must pass before model
  promotion or Checkpoint 0.5 work.
- Preserve point-in-time availability and never use future information in historical features.

## Engineering rules

- Use Python 3.12+, strict Pydantic contracts, UTC-aware timestamps, and deterministic hashes.
- Breaking message changes require a new explicit schema version.
- New Python behavior requires tests; total branch coverage must remain at least 95%.
- Frontend content must distinguish synthetic, delayed, paper, and live data without ambiguity.
- The frontend must not invent backend capabilities or imply that a research result is a live signal.
- Keep raw inputs immutable. Derived datasets must have manifests and lineage.
- Keep commits scoped and do not discard unrelated local changes.

## Verification

Run from the repository root:

```bash
uv sync --extra dev
uv run ruff format --check .
uv run ruff check .
uv run mypy
uv run pytest -W error
uv build
cd frontend
npm ci
npm run typecheck
npm run build
```

## Next approved work package

Preserve both full batches, both failed raw validation reports, both passed adjudication reports,
the adjudicated comparison, three targeted anomaly observations, frozen lineage plan, storage
route, unchanged Java exporter, verified canonical decision, canonical derived dataset and
manifest, and passed independent validation report. Do not rerun the production preflight,
materializer, or validator as routine work, and do not replace or mutate any create-once output.

The only remaining performance-research blockers are
`REGIME_COVERAGE_REVIEW_REQUIRED` and `SEALED_HOLDOUT_COMMITMENT_REQUIRED`. Their implementation is
complete. The next work is limited to separate human review of the final committed gates, frozen
policy, exact commands, approved host and proposed create-once destinations. Do not run either
production gate without that explicit approval, and do not inspect final-holdout payloads. Keep all
52 final-holdout partitions sealed. Do not start another acquisition, run JForex, weaken raw
validation, edit or delete raw evidence, impute the bad interval, fit or tune a strategy, implement
Checkpoint 0.5 services, open the final holdout, or promote a model without a separate reviewed
decision.
