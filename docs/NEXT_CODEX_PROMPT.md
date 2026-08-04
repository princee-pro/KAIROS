# Prompt for the next Codex session

Open the existing KAIROS repository. Read `AGENTS.md`, `README.md`, the roadmap, ADR-0007 through
ADR-0010, and both large-run validation records before changing anything. Preserve the completed
Foundation 0.4 contracts, replay, simulator, research gates, frontend, and private-data boundary.

The immediate work is the quarantine-aware comparison of the two completed full acquisitions—not
another JForex run, strategy development, or Checkpoint 0.5. Both official-JForex acquisitions
contain 574 partitions, 304,218,623 callbacks, and 573 adjacent boundaries. Strict raw validation
correctly failed both on the same registered interval in `p00509_20241007_20241014`: 3,464 crossed
quotes, 3,901 non-positive values, and one unknown-version warning. Both ADR-0009 adjudications
independently passed, each authorizing exactly 5,536 rows for exclusion in a future derived dataset
while keeping the raw batch failed and immutable.

Use only `scripts/compare_adjudicated_dukascopy_batches.py` and the exact command in
[`dukascopy-jforex-large-run-2-validation-and-comparison-2026-08-04.md`](data-sources/dukascopy-jforex-large-run-2-validation-and-comparison-2026-08-04.md).
The comparator must re-adjudicate both batches, bind every raw payload to its frozen manifest, and
compare all 574 provider payloads byte-by-byte and row-by-row where needed. Any changed evidence,
quarantine scope, plan, partition, or row blocks the gate. Do not use the ordinary strict batch
comparator here because both raw batches correctly remain failed.

Do not select a canonical source or physically materialize derived data until the comparison report
passes and is reviewed. Keep all raw ticks, logs, validation reports, permission documents, and
local paths private and out of Git. Keep the 52-week final holdout sealed; integrity and revision
checks may stream it, but no feature, label, return, chart, strategy, or performance inspection is
allowed. Do not add credentials, broker connectivity, executable orders, live services, or
profitability claims. Maintain strict typing, at least 95% branch coverage, lint, tests, package
build, and frontend checks.
