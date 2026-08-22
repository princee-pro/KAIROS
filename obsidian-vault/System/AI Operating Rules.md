---
type: system
created: 2026-08-22
updated: 2026-08-22
tags: [ai, agents, codex, workflow]
---
# AI Operating Rules

## Mission

Any ChatGPT, Codex, or other coding agent working with this vault should be able to recover context quickly, act conservatively, and leave the vault more useful than it found it.

## Required startup sequence

1. Read [[../00_HOME]].
2. Read [[../Projects/KAIROS/KAIROS - Agent Handoff]].
3. Read [[../Projects/KAIROS/KAIROS - Current State]].
4. Read the repository `AGENTS.md`, `README.md`, `docs/DEVELOPMENT_ROADMAP.md`, `docs/NEXT_CODEX_PROMPT.md`, all applicable ADRs, and any frozen specification referenced by the current work.
5. Inspect the exact Git branch, commit, CI state, open PRs, and working-tree status before changing code.
6. Treat repository artifacts and immutable evidence as source of truth when a vault summary conflicts with them.

## Required write-back after meaningful work

After a meaningful development session, update the relevant notes with:

- date and branch/commit;
- what was attempted;
- why it was attempted;
- files or components changed;
- tests/CI run and exact outcome;
- bugs or unexpected behavior;
- decisions made and alternatives rejected;
- unresolved questions/blockers;
- the next safest action;
- links to authoritative commits, PRs, ADRs, reports, or evidence.

## Never silently overwrite history

- Preserve failures as failures.
- Preserve rejected approaches and why they were rejected.
- Never convert a provisional hypothesis into a fact.
- Never claim predictive value, profitability, model promotion, live-trading readiness, or holdout authorization without explicit repository evidence.
- Do not duplicate or mutate create-once KAIROS evidence.

## Note style

Use small linked Markdown notes, descriptive headings, ISO dates (`YYYY-MM-DD`), YAML properties where useful, and Obsidian `[[wikilinks]]`. Prefer durable facts and decision rationale over chat-like prose.

## Source tags

When useful, mark statements as one of:

- `source: repository`
- `source: git-history`
- `source: chat-reconstruction`
- `source: human-note`
- `source: external-reference`

This makes uncertainty visible to later agents.