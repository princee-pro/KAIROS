---
type: source-map
project: KAIROS
updated: 2026-08-22
tags: [kairos, sources, provenance]
---
# KAIROS — Source Map

Use this page to distinguish durable source material from summaries.

## Tier 1 — normative / authoritative repository material

- `AGENTS.md`
- `README.md`
- `docs/DEVELOPMENT_ROADMAP.md`
- `docs/NEXT_CODEX_PROMPT.md`
- `docs/PHASE_1A_CAUSAL_RESEARCH_SPECIFICATION.md`
- `policies/kairos-phase-1a-specification-manifest-v1.json`
- `docs/adr/0007-...` through `docs/adr/0017-...`

When these conflict with a vault summary, the repository material wins unless a newer explicit decision supersedes it.

## Tier 2 — frozen evidence records and validation handoffs

Important examples include:

- Dukascopy intake records
- pilot and partitioned acquisition validation records
- large-run validation and comparison records
- canonical-source decision/verification records
- materialization preflight and validation handoff
- final Foundation reconciliation
- Foundation closure record
- regime review
- sealed holdout commitment metadata
- readiness-attestation review facts

Some private evidence is intentionally not committed to GitHub. Never copy private payloads into the vault merely for convenience.

## Tier 3 — Git history / pull requests / CI

Use commits, PR #2, workflow runs, diffs, and review discussions to reconstruct how the implementation changed and why a checkpoint was accepted.

## Tier 4 — reconstructed chat/project memory

This vault contains useful reconstructed history from prior project discussions, but chat reconstruction is secondary evidence. Where exact commands, values, or dates matter, verify against Git, reports, CI, or source transcripts.

## Tier 5 — human notes / ideas

Ideas and hypotheses are valuable but should remain labeled as such until implementation or evidence makes them factual.

## Rule for importing old chats

Do not paste thousands of messages into one giant note and call it a second brain. Preserve source transcripts in an archive, then extract:

- decisions and rationale;
- milestones;
- failures and recoveries;
- unresolved questions;
- prompts that materially changed the project;
- important code/commands only when not already represented in Git;
- emotional/contextual turning points when they explain a decision or risk posture.

Link the distilled note back to the archived transcript so future agents can inspect source context when necessary.

## Related

- [[KAIROS - Project Hub]]
- [[KAIROS - Agent Handoff]]
- [[KAIROS - Timeline]]