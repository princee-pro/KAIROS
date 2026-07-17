# ADR-0005: Cost-aware event-driven simulation before predictive AI

- Status: Accepted
- Date: 2026-07-17

## Context

A strategy can appear profitable when a backtest fills at mid-price, ignores latency and rejection,
or omits spread, slippage, commission, financing, and forced risk exits. Predictive modeling before
correct execution accounting would optimize an unreliable objective.

## Decision

KAIROS uses a deterministic, money-free event-driven simulator before any predictive model. Market
buys fill from ask and sells from bid. Adverse fixed and seeded stochastic slippage, per-million
commission, UTC day financing, latency, random rejection, source health, and tradeability are
explicit configuration. Limit orders cannot fill worse than their limit. Stop orders trigger from
the executable side and fill after latency, including adverse gaps.

Every order identifies the exact evidence event and availability time used by its decision. The
engine rejects missing, mismatched, or future evidence and never fills a strategy order from its own
evidence quote. Maximum position, UTC daily-loss blocking, and permanent emergency-flat drawdown
states are independent of strategy intent. All simulations end flat so gross P&L reconciles exactly
to net P&L plus attributed costs.

No-trade, momentum, mean-reversion, and breakout controls run through the identical simulator. Their
results are audit-hashed and a pinned synthetic golden scenario protects deterministic behavior.

## Consequences

- Every reported result separates gross P&L, net P&L, and each cost category.
- The simulator can show losses and reject strategies; it is not designed to manufacture profit.
- Pinned synthetic results validate mechanics, not market edge or future performance.
- Partial fills, market impact, queue position, broker-specific rules, and licensed historical data
  remain future work and must not be implied by the current interface.
- Predictive research remains locked until walk-forward and leakage controls are implemented.
