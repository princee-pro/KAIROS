# Prompt for the next Codex session

Open the existing KAIROS repository. Read `AGENTS.md`, `README.md`, the roadmap, ADR-0007 through
ADR-0009, and the large-run validation record before changing anything. Preserve the completed
Foundation 0.4 contracts, replay, simulator, research gates, frontend, and private-data boundary.

The immediate work is source-anomaly adjudication—not strategy development and not Checkpoint 0.5.
The first approved 574-partition official-JForex acquisition completed with 304,218,623 callbacks
and all 573 adjacent boundaries checked. Its raw gate correctly failed on one bounded malformed
quote interval in `p00509_20241007_20241014`. The affected gzip and decompressed CSV were reproduced
byte-for-byte in two targeted runs, including one after deleting the JForex local cache.

Use `policies/dukascopy-known-anomalies.v1.json` and
`scripts/adjudicate_dukascopy_batch.py`. Do not weaken `validate_dukascopy_batch`, edit raw files,
repair or impute rows, or reinterpret the raw batch as passed. A successful ADR-0009 adjudication
authorizes only a new derived dataset that excludes the exact registered half-open interval and
records full hash lineage. Freeze the adjudication report before any second full acquisition.

After adjudication and derived-lineage design pass, issue a separate controlled card for the second
574-partition acquisition. Validate it independently, apply the registry only if every fingerprint
and count recurs exactly, and compare every partition. Any unregistered difference blocks research.

Keep all raw ticks, logs, validation reports, permission documents, and local paths private and out
of Git. Keep the 52-week final holdout sealed; integrity checks may stream it, but no feature,
label, return, chart, strategy, or performance inspection is allowed. Do not add credentials,
broker connectivity, executable orders, live services, or profitability claims. Maintain strict
typing, at least 95% branch coverage, lint, tests, package build, and frontend checks.
