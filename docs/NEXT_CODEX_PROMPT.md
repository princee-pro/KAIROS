# Prompt for the next Codex session

Open the existing KAIROS repository. Read `AGENTS.md`, `README.md`, the roadmap, ADR-0007 through
ADR-0010, and the large-run validation record before changing anything. Preserve the completed
Foundation 0.4 contracts, replay, simulator, research gates, frontend, and private-data boundary.

The immediate work is the controlled second full acquisition—not strategy development and not
Checkpoint 0.5.
The first approved 574-partition official-JForex acquisition completed with 304,218,623 callbacks
and all 573 adjacent boundaries checked. Its raw gate correctly failed on one bounded malformed
quote interval in `p00509_20241007_20241014`. The affected gzip and decompressed CSV were reproduced
byte-for-byte in two targeted runs, including one after deleting the JForex local cache. The local
ADR-0009 adjudicator passed at commit `d58105bbe734087dfbc96a1e06237b1ed0f4733a`, authorizing only
an exact 5,536-row derived exclusion. Raw validation remains failed.

The private ADR-0010 lineage plan passed independent reconciliation. Its file SHA-256 is
`101b31a51214514d7c3650f89e55151a8c9ac2d13a6386dc57014ff1f61ee668`, its lineage-contract
SHA-256 is `7980ca27edc4f3f236bedeb21a397f86687e29ec7cc37740af0ed14f52abd582`, all 522 included
entries match their frozen source manifests, exactly 5,536 rows are excluded, and all 52 final-
holdout partitions remain absent. No derived ticks were materialized.

Follow the separate
[`second large-acquisition run card`](data-sources/dukascopy-jforex-second-large-run-card-2026-07-31.md).
First review its read-only Stage 7A output. Only after that gate passes may exactly one independent
574-partition Local Run be authorized. Validate it independently, apply the registry only if every
fingerprint and count recurs exactly, and compare every partition. Any unregistered difference
blocks research. Do not physically materialize the derived dataset until canonical-source selection
has passed that comparison. Do not open or inspect final-holdout prices except through the existing
integrity and revision validators.

Keep all raw ticks, logs, validation reports, permission documents, and local paths private and out
of Git. Keep the 52-week final holdout sealed; integrity checks may stream it, but no feature,
label, return, chart, strategy, or performance inspection is allowed. Do not add credentials,
broker connectivity, executable orders, live services, or profitability claims. Maintain strict
typing, at least 95% branch coverage, lint, tests, package build, and frontend checks.
