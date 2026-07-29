# Prompt for the next Codex session

Open the existing KAIROS repository; do not create a new project or start from an archive. Read
`AGENTS.md`, `README.md`, `docs/DEVELOPMENT_ROADMAP.md`, `docs/WALK_FORWARD_DESIGN.md`, and all
accepted ADRs first. Preserve the completed Foundation 0.4 data, simulator, research, audit,
tests, and frontend.

The next approved work is licensed-data onboarding for Foundation 0.4 evidence, not Checkpoint 0.5.
First verify the Dukascopy permission and pilot status recorded in
`docs/data-sources/dukascopy-intake-2026-07-18.md` and
`docs/data-sources/dukascopy-jforex-pilot-validation-2026-07-22.md`, plus the partitioned runtime
record in
`docs/data-sources/dukascopy-jforex-partitioned-pilot-validation-2026-07-22.md` and the boundary
record in
`docs/data-sources/dukascopy-jforex-two-partition-smoke-validation-2026-07-22.md`. Dukascopy Support
supplied written permission for the private research uses described by the user and directed the
project to its official JForex Strategy API. Two separately generated one-week acquisitions passed
the technical contract, and their 485,431-row tick files were byte-identical. The acquisition and
repeatability gates pass. ADR-0007 and `historical_market_quote.v1` explicitly model receipt and
processing uncertainty; all four required pilot scenarios replay deterministically. This unlocks
adapter validation only, not performance research.

Do not use the separate one-hour website BID/ASK CSVs as research evidence and do not run the
unofficial `.bi5` downloader. They lose sub-second ordering and lack defensible receipt,
availability, and revision semantics. Acquire only the official JForex `IHistory.readTicks` pilot
defined by the acquisition contract. Keep raw ticks, permission evidence, terms, credentials, and
account information outside Git. Never request or store user credentials.

Preserve the two private acquisitions and their hashes without transformation; never commit them.
Use the checked-in validators, replay gate, ADR-0007, and ADR-0008 when rechecking evidence. The
partitioned official-JForex exporter and Python batch/evidence validators are implemented. The
exporter compiled successfully in JForex demo. Two controlled one-week partitioned batches passed
independently with 485,431 rows each, their partition bytes were identical, and their decompressed
bytes matched both earlier pilots. The repeat comparison passes with no revised, missing, extra, or
sequence-mismatched row. The first controlled two-partition boundary smoke for
`[2024-01-08T00:00:00Z, 2024-01-22T00:00:00Z)` also passed: both partitions validate, one adjacent
boundary is strictly increasing, and partition 0 remains byte-identical to the earlier one-week
pulls. Its independent repeat also passes: the UUIDs differ, both compressed partitions are
byte-identical, all 963,951 keyed rows are unchanged, and no revised, missing, extra, or
sequence-mismatched row was found. No multi-year batch has been acquired. On 2026-07-29 the user
approved the exact 574-week range, chronological roles, and 52-week sealed final holdout; confirmed
931.47 GB free on dedicated external `E:`; and supplied a complete non-empty permission PDF. The
three-document private evidence manifest validates with zero findings. Keep every raw partition and
evidence file private. The next gate is the staged, reversible routing procedure in
`docs/data-sources/dukascopy-jforex-storage-routing-2026-07-29.md`. Keep the Java exporter unchanged.
The first read-only inspection found that `E:` is healthy with 931.47 GB free but formatted as
exFAT; the source is a normal directory and the target is absent. No write occurred. Reject direct
exFAT routing, an NTFS VHDX on exFAT, and third-party conversion. The read-only physical-disk safety
sub-gate passes. Stage 0B.1 identified an unsigned `USB-Explorer.exe` and a byte-identical nested
copy whose exact SHA-256 has a public malicious-behavior report. No ordinary personal or work data
was inventoried, so both top-level entries are safe-discard candidates, but they must not be opened,
executed, moved, renamed, or manually deleted. Complete only the documented Stage 0B.2 read-only
known host-persistence indicator check. Formatting remains blocked until that result is reviewed
and the user separately authorizes erasing the exact re-resolved external volume. After a native
NTFS target passes, install the narrow `jforex-partitioned` junction, pass the byte probe, and pass
one default-week JForex route smoke. Do not issue or run the first 574-partition card until that
evidence is reviewed. Do not fit, tune, rank, or promote a strategy using the pilot. Only two clean
repeated multi-year batches may proceed to derived-data design, and every candidate must
later survive the full modeled-availability grid plus separate adverse execution-cost scenarios.

Do not open the sealed final holdout during exploratory work. Do not add broker connectivity,
credentials, executable orders, live data, paper-production services, or profitability claims.
Maintain at least 95% branch coverage, strict typing, formatting, lint, and successful Python and
frontend builds. Commit only a verified, reproducible data-onboarding checkpoint and report every
remaining evidence blocker honestly.
