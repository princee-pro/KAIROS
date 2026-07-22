# Prompt for the next Codex session

Open the existing KAIROS repository; do not create a new project or start from an archive. Read
`AGENTS.md`, `README.md`, `docs/DEVELOPMENT_ROADMAP.md`, `docs/WALK_FORWARD_DESIGN.md`, and all
accepted ADRs first. Preserve the completed Foundation 0.4 data, simulator, research, audit,
tests, and frontend.

The next approved work is licensed-data onboarding for Foundation 0.4 evidence, not Checkpoint 0.5.
First verify the Dukascopy permission and pilot status recorded in
`docs/data-sources/dukascopy-intake-2026-07-18.md` and
`docs/data-sources/dukascopy-jforex-pilot-validation-2026-07-22.md`. Dukascopy Support supplied
written permission for the private research uses described by the user and directed the project to
its official JForex Strategy API. Two separately generated one-week acquisitions passed the
technical contract, and their 485,431-row tick files were byte-identical. The acquisition and
repeatability gates pass; the point-in-time availability gate remains blocked.

Do not use the separate one-hour website BID/ASK CSVs as research evidence and do not run the
unofficial `.bi5` downloader. They lose sub-second ordering and lack defensible receipt,
availability, and revision semantics. Acquire only the official JForex `IHistory.readTicks` pilot
defined by the acquisition contract. Keep raw ticks, permission evidence, terms, credentials, and
account information outside Git. Never request or store user credentials.

Preserve the two private acquisitions and their hashes without transformation; never commit them.
Use the checked-in validators and comparator when rechecking evidence. The next implementation must
not fabricate a historical receipt time. Define and review a versioned historical-replay policy
that labels receipt and processing delays as modeled, uses only non-negative timing assumptions,
records the policy hash in every derived manifest, and requires adverse latency/cost sensitivity.
Only then implement the JForex adapter and allow approved derived records into the append-only store
and strict interchange formats.

Do not open the sealed final holdout during exploratory work. Do not add broker connectivity,
credentials, executable orders, live data, paper-production services, or profitability claims.
Maintain at least 95% branch coverage, strict typing, formatting, lint, and successful Python and
frontend builds. Commit only a verified, reproducible data-onboarding checkpoint and report every
remaining evidence blocker honestly.
