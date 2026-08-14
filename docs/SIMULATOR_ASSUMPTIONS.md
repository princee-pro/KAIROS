# KAIROS simulator assumptions and limitations

## Accounting unit

The current instrument is EUR/USD. `units` represent euros and cash, equity, P&L, and costs are
reported in US dollars. Every run starts with configured USD cash and must end with zero position.

## Fill rules

- Market buy: current ask plus adverse slippage.
- Market sell: current bid minus adverse slippage.
- Limit buy: triggers when ask is at or below the limit and never fills above the limit.
- Limit sell: triggers when bid is at or above the limit and never fills below the limit.
- Stop buy: triggers from ask; stop sell triggers from bid. The fill occurs after configured latency,
  so a gap can produce a worse price than the stop trigger.
- A strategy cannot fill from the same quote used as its evidence. With zero configured latency, the
  earliest strategy fill is a later eligible quote.

## Cost attribution

Gross P&L uses mid-prices. Net P&L uses executable bid/ask prices and subtracts adverse slippage,
commission, and financing. Because every run is liquidated, the invariant is exact:

`net P&L = gross P&L - spread - slippage - commission - financing`

Financing is charged when the UTC date changes, using the configured long or short basis points per
day and the new quote's mid-price. Stochastic slippage and order rejection use separate seeded random
streams so a repeated run is identical.

## Risk behavior

- Orders exceeding maximum absolute position are rejected.
- A UTC daily-loss breach blocks new exposure until the next UTC date but permits genuine reduction
  of an existing position.
- An emergency drawdown breach is permanent for the run: pending orders are cancelled, new orders
  are rejected, and the position is flattened on the next healthy tradeable quote.
- Fill costs are measured immediately, so multiple orders on the same quote cannot bypass a newly
  triggered loss block.

## Not modeled yet

The current checkpoint does not model partial fills, order-book depth, volume participation, market
impact, queue position, broker-specific minimum sizes, margin calls, swaps by currency pair and
weekday, venue outages, price improvement probability, or real network timing. It uses synthetic
golden data for verification and makes no profitability claim.

## Frozen Phase 1A research extension (not implemented here)

The
[`kairos_phase_1a_causal_research_specification.v1`](PHASE_1A_CAUSAL_RESEARCH_SPECIFICATION.md)
freezes three future research scenarios before results: BASE uses observed spread x1.0, 0.20 bps
fixed slippage, USD 15 per million per fill, zero additional latency, zero rejection, and symmetric
0.50 bps financing per crossed UTC date; ADVERSE uses x1.5, 0.90 bps, USD 40, 250 ms, 5%, and
1.00 bps; STRESS uses x2.0, 2.30 bps, USD 90, 1,000 ms, 10%, and 2.00 bps. Primary scenarios use
zero stochastic slippage. BASE is deterministic; ADVERSE and STRESS average 256 model-independent
common rejection-seed realizations before economic uncertainty tests.

These values are conservative research assumptions rather than broker claims. The current
simulator does not yet implement spread multipliers or the complete Phase 1 scenario contract;
Phase 1B must add and fixture-test those versioned mechanics before any production evaluation.
Costs may not redefine the predictive label or be reduced after results.
