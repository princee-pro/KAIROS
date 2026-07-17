# ADR-0002: UTC, availability time, and replay semantics

- Status: Accepted
- Date: 2026-07-15

## Context

Forex data arrive from sources with different event, publication, receipt, and processing times.
Sorting only by a candle label or source timestamp can leak future information into a backtest.

## Decision

All timestamps must be timezone-aware and are normalized to UTC. Every replay event records:

- `event_time`: when the source says the event happened;
- `received_time`: when KAIROS received it;
- `available_time`: when it passed parsing and was eligible for a feature.

Replay order is `available_time`, `received_time`, `event_time`, `source`, normalized `sequence_id`,
then `event_id`. The clock is logical: it never sleeps and never moves backward. Every event receives
a canonical SHA-256 hash, and emissions form a cumulative replay-chain hash.

## Consequences

- A historical test sees an event only at `available_time`.
- Identical inputs generate identical order and hashes regardless of input iteration order.
- Wall-clock performance and real broker latency must be tested separately in later phases.

