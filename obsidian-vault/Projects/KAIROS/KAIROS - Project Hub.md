---
type: project-hub
project: KAIROS
status: active
updated: 2026-08-22
tags: [kairos, project]
---
# KAIROS — Project Hub

## What KAIROS is

KAIROS is an evidence-gated foreign-exchange research system focused on whether a selective EUR/USD strategy can demonstrate positive expected value after realistic costs, uncertainty, and risk controls. It is deliberately designed so attractive-looking results cannot bypass causality, data lineage, holdout protection, reproducibility, or governance.

## Current phase

Foundation 0.4 is complete and Phase 1A scientific policy is frozen. The next possible package is Phase 1B contract-and-engine implementation, initially fixture-only and subject to separate review before any production fitting.

## Core notes

- [[KAIROS - Current State]]
- [[KAIROS - Timeline]]
- [[KAIROS - Architecture and Principles]]
- [[KAIROS - Decisions and ADR Map]]
- [[KAIROS - Bugs Incidents and Recoveries]]
- [[KAIROS - Agent Handoff]]

## Repository anchors

- Repository: `princee-pro/KAIROS`
- Active research branch at seed time: `agent/multiyear-jforex-acquisition`
- Draft PR #2: **Complete Foundation and freeze Phase 1A causal research policy**
- PR #2 head at seed time: `465656c8a852cb2464063fb959bdf0aed5a4f546`
- Source-of-truth roadmap: `docs/DEVELOPMENT_ROADMAP.md`
- Agent continuation prompt: `docs/NEXT_CODEX_PROMPT.md`
- Frozen scientific policy: `docs/PHASE_1A_CAUSAL_RESEARCH_SPECIFICATION.md`

## Project philosophy

KAIROS is not built around the question “how can we make a profitable backtest?” It is built around the harder question: **what evidence would remain credible after accounting for leakage, revisions, costs, regime dependence, multiple testing, abstention, risk, and untouched holdout data?**

That philosophy explains why substantial effort has gone into contracts, replay, data provenance, source validation, guarded materialization, sealed holdout governance, evidence ledgers, deterministic costs, walk-forward evaluation, and fail-closed CI before predictive modeling.

## Long-term memory contract

A future agent should be able to enter through [[KAIROS - Agent Handoff]], recover the current constraints, then use GitHub history and linked repository documents to reconstruct deeper detail. After every major development session, this vault should be updated so the history becomes richer rather than being trapped in chat sessions.