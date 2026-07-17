# ADR-0001: Foundation scope and safety boundary

- Status: Accepted
- Date: 2026-07-15

## Context

The project objective is to investigate a selective, cost-aware EUR/USD decision system. A claimed
“winning bot” cannot be evaluated honestly until data timing, execution costs, experiment selection,
and operational risk are controlled.

## Decision

Checkpoint 0.1 implements only versioned contracts and deterministic event replay.

The project will not implement broker connectivity, orders, strategy logic, predictive models, or
live capital in this checkpoint. Research and execution will remain separate services in later
phases. The independent risk service will be allowed to preserve, reduce, or veto proposed exposure,
but never increase it.

## Consequences

- Development initially appears slower because no signals are produced.
- Data leakage and replay nondeterminism become testable before model work.
- The repository is safe to inspect and run without credentials or money.
- Any request to add live trading must be handled as a new, explicitly approved decision.

