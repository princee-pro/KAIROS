# Prompt for the next Codex session

Open the existing KAIROS repository; do not create a new project or start from an archive. Read
`AGENTS.md`, `README.md`, `docs/DEVELOPMENT_ROADMAP.md`, `docs/WALK_FORWARD_DESIGN.md`, and all
accepted ADRs first. Preserve the completed Foundation 0.4 data, simulator, research, audit,
tests, and frontend.

The next approved work is licensed-data onboarding for Foundation 0.4 evidence, not Checkpoint 0.5.
First verify that the user has a lawful, licensed, point-in-time EUR/USD historical dataset and its
documentation. If it is absent, stop and provide the exact acquisition and file-placement checklist;
do not download questionable data or fabricate results.

The Dukascopy sample reviewed on 2026-07-18 did not pass the license or point-in-time gates. Read
`docs/data-sources/dukascopy-intake-2026-07-18.md`. Do not automate more Dukascopy downloads or ingest
that source unless explicit written permission resolves every listed restriction and sequencing,
availability, and revision semantics are documented.

When licensed data are supplied, ingest them through the existing append-only store and strict
interchange adapters. Document source, license, timezone, event time, receipt/publication time,
availability time, revisions, spread representation, gaps, and trading-session rules. Build a
manifest, run the full quality gate, and stop on any future timestamp, stale or unhealthy record,
source-order failure, unexplained gap, duplicate, or missing availability semantics.

Do not open the sealed final holdout during exploratory work. Do not add broker connectivity,
credentials, executable orders, live data, paper-production services, or profitability claims.
Maintain at least 95% branch coverage, strict typing, formatting, lint, and successful Python and
frontend builds. Commit only a verified, reproducible data-onboarding checkpoint and report every
remaining evidence blocker honestly.
