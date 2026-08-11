# ADR 0014: Causal pre-holdout regime-coverage gate

Date: 2026-08-11
Status: Accepted; production review not run

## Context

The canonical Dukascopy materialization and its independent validation passed, but this did not
show that the 2015-2025 pre-holdout history contains enough distinct market conditions for later
performance research. A descriptive coverage review is required before strategy fitting. The
review must be fixed before observing its production result, use only causally available history,
remain independent of labels, candidates and P&L, and never inspect the 52-week final holdout.

The canonical lineage contains one approved fingerprint-bound exclusion: 5,536 callbacks in
`p00509_20241007_20241014` over
`[2024-10-09T23:05:00.000Z, 2024-10-10T01:00:00.055Z)`. Treating the first-to-last event span on
those dates as complete coverage would hide the known internal evidence gap.

## Decision

KAIROS implements a descriptive regime-coverage gate with a repository-tracked V1 policy whose
exact file and contract hashes are pinned in code. The policy is not a command-line input and
cannot be replaced for a production run.

The gate:

1. accepts no labels, candidates, model outputs, strategy returns, trade records or P&L metrics;
2. reads the canonical dataset manifest and only its 522 manifested pre-holdout tick payloads;
3. rejects any partition index or row at or beyond the sealed-holdout boundary;
4. binds the exact passed independent-validation report SHA-256,
   `ebf217d4a6d5154022a5e5b7616c6f2de9887121a4dc85dd402d728ce7cc13aa`, and reconciles its
   dataset hash, contract hash, counts, quarantine and no-boundary-read declarations;
5. creates exact UTC calendar-day observations and classifies volatility, spread,
   liquidity/activity, trend/range and stress/calm conditions;
6. uses only completed prior eligible days: 60 days of causal warm-up, at most 252 prior eligible
   days, and frozen 20th, 80th and 95th-percentile rules;
7. requires predeclared minimum counts, shares and calendar-year representation for every band,
   plus multi-year and missing-weekday coverage floors;
8. records both quarantine-affected UTC dates as incomplete and excludes them from classification
   credit and rolling causal history. The exact interval and total 5,536-row exclusion remain
   explicit; rows are not invented or apportioned between dates;
9. verifies that the running module and frozen policy belong to an exact clean repository commit,
   rejecting Git redirection, hidden index flags, link traversal, source mutation and unmanifested
   paths; and
10. writes one deterministic versioned report by exclusive, anchored creation outside the
    immutable canonical dataset. It never overwrites or replaces an existing report.

The proposed production report path is:

```text
D:\KAIROS_PRIVATE\validation\canonical-derived-a050ef31-1133-4afe-b833-aecfc0cb6a1a\regime-coverage-report.json
```

A passing report can remove only `REGIME_COVERAGE_REVIEW_REQUIRED` after separate review. It keeps
`performance_research_ready=false` and leaves `SEALED_HOLDOUT_COMMITMENT_REQUIRED` until the
separate ADR-0015 gate passes. A failing report retains both blockers and is evidence, not a prompt
to tune the policy.

## Consequences

The coverage policy is fixed before the production result exists, and all classifications expose
their prior-history interval and thresholds. Future observations cannot alter an earlier
classification. Known incomplete days receive no regime or history credit, while missing and
underrepresented periods fail closed.

The review reads pre-holdout derived ticks because their empirical distributions are the subject
of the gate. Structurally, it has no raw-source or final-holdout path input, iterates only the 522
manifest entries, rejects holdout indices and timestamps, and publishes only a descriptive report.

This decision implements and tests the gate against synthetic fixtures. It does **not** record a
production regime result, approve the proposed output path, close either blocker, authorize model
fitting, or establish a trading edge. Running the production command requires a separate human
review of the final committed code, policy hashes, exact command and destination.

The production review is intentionally a long-running, single-process scan and recheck of all 522
manifested payloads. It has no resume or checkpoint mode. An interruption never authorizes a second
writer: any partial or unexpected output at the proposed path must remain untouched for reviewed
recovery, and the operator must not delete, repair, overwrite or silently retry it.
