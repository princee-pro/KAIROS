# Prompt for the next Codex session

Open the existing KAIROS repository. Read `AGENTS.md`, `README.md`, the roadmap, ADR-0007 through
ADR-0010, and the large-run validation record before changing anything. Preserve the completed
Foundation 0.4 contracts, replay, simulator, research gates, frontend, and private-data boundary.

The immediate work is the create-once pre-holdout lineage freeze—not strategy development and not
Checkpoint 0.5.
The first approved 574-partition official-JForex acquisition completed with 304,218,623 callbacks
and all 573 adjacent boundaries checked. Its raw gate correctly failed on one bounded malformed
quote interval in `p00509_20241007_20241014`. The affected gzip and decompressed CSV were reproduced
byte-for-byte in two targeted runs, including one after deleting the JForex local cache. The local
ADR-0009 adjudicator passed at commit `d58105bbe734087dfbc96a1e06237b1ed0f4733a`, authorizing only
an exact 5,536-row derived exclusion. Raw validation remains failed.

Use `scripts/plan_dukascopy_derived_dataset.py` against the frozen batch, passed adjudication report,
and checked-in anomaly registry. The output must be create-once, include exactly partitions 0–521,
record the exact exclusion, preserve source hashes, and keep materialization and performance
research blocked. Do not open or hash final-holdout tick files, weaken raw validation, edit raw
files, repair or impute rows, or reinterpret the raw batch as passed.

After the local lineage plan is frozen and verified, issue a separate controlled card for the
second 574-partition acquisition. Validate it independently, apply the registry only if every
fingerprint and count recurs exactly, and compare every partition. Any unregistered difference
blocks research. Do not physically materialize the derived dataset until canonical-source selection
has passed that comparison.

Keep all raw ticks, logs, validation reports, permission documents, and local paths private and out
of Git. Keep the 52-week final holdout sealed; integrity checks may stream it, but no feature,
label, return, chart, strategy, or performance inspection is allowed. Do not add credentials,
broker connectivity, executable orders, live services, or profitability claims. Maintain strict
typing, at least 95% branch coverage, lint, tests, package build, and frontend checks.
