# ADR-0003: Immutable versioned contracts

- Status: Accepted
- Date: 2026-07-15

## Context

Silent schema changes can make research irreproducible or cause production messages to be
misinterpreted.

## Decision

KAIROS messages use immutable Pydantic models with forbidden unknown fields and explicit version
strings such as `market_quote.v1`. Breaking changes create a new contract version. Unknown or
malformed messages fail closed.

Signal messages are forecasts only. Risk messages refer to a signal and may not approve more units
than the signal proposed. Neither contract has execution authority.

## Consequences

- Producers and consumers must upgrade deliberately.
- Extra fields are rejected rather than ignored.
- Stored messages retain their original schema identity for audit and replay.

