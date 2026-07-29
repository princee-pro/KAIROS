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
  574-week range and sealed holdout, confirmed 931.47 GB free on dedicated `E:`, and supplied a
  complete permission PDF. The three-document private evidence manifest validates with zero
  findings. The read-only route preflight found that `E:` is exFAT, so direct routing was rejected
  before any write. The physical-disk safety checks subsequently passed. The bounded inventory
  then identified an unsigned `USB-Explorer.exe` and a directory containing a byte-identical copy;
  their exact SHA-256 has a public malicious-behavior report. No ordinary personal or work data was
  inventoried, so the entries are safe-discard candidates. Formatting remains blocked until the
  known host-persistence indicators are checked and the user separately gives explicit erasure
  approval for the re-resolved external volume.
  No multi-year batch has been acquired. Performance research remains blocked until multi-year
  history is acquired and validated.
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

Preserve the validated pilot and the partitioned official-JForex design in ADR-0008. The exact
range, storage budget, regime-coverage target, sealed final-holdout boundary, target capacity, and
private evidence are approved. Keep the Java exporter unchanged. The first route preflight found
the dedicated `E:` volume is exFAT. Reject direct acquisition, a junction to exFAT, an NTFS VHDX on
exFAT, and third-party in-place conversion. The physical-disk safety sub-gate passes. The bounded
inventory identified a known malicious `USB-Explorer.exe` payload and an identical nested copy;
do not open, execute, move, rename, or manually delete them. Complete only the documented read-only
host-exposure indicator check. A destructive NTFS format requires a clean reviewed result and
separate explicit approval for the exact re-resolved external volume. Only after a native NTFS
target passes may KAIROS install the narrow reversible junction, pass its byte probe, and run one
routed default-week JForex smoke. Then issue a separate exact first-run card. Preserve
the passed compile, two byte-identical one-week runtime batches, and two byte-identical
two-partition boundary batches. Validate every large partition and boundary and compare every
repeated partition before derived records are permitted under ADR-0007. Do not fit or tune a
strategy on the pilot, use the website CSV sample, access unofficial `.bi5` files, implement
Checkpoint 0.5 services, open the final holdout, or promote a model without a separate reviewed
decision.
