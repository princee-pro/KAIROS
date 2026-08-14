# ADR 0014: Causal pre-holdout regime-coverage gate

Date: 2026-08-11
Status: Accepted; production review passed, with reviewed evidence received 2026-08-11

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

The implementation work package for this decision implemented and tested the gate against synthetic
fixtures. At that point it did **not** record a production regime result, approve the proposed output
path, close either blocker, authorize model fitting, or establish a trading edge. The later reviewed
production outcome is recorded below and does not change those implementation-time facts.

The production review is intentionally a long-running, single-process scan and recheck of all 522
manifested payloads. It has no resume or checkpoint mode. An interruption never authorizes a second
writer: any partial or unexpected output at the proposed path must remain untouched for reviewed
recovery, and the operator must not delete, repair, overwrite or silently retry it.

## Production outcome received 2026-08-11

Reviewed external production evidence records that the create-once review ran at exact repository
commit `a6bb2cb45b2ce3f631652d599b46ad04a86341c7` and passed:

- dataset-manifest file SHA-256:
  `49d97aa67842d7c65fc16d2c0bbfc4e05245d656055ec9ec525021e7a7ddd90b`;
- validation-report file SHA-256:
  `ebf217d4a6d5154022a5e5b7616c6f2de9887121a4dc85dd402d728ce7cc13aa`;
- policy-file SHA-256:
  `fbc6c7ab9850b519427d9d25649e9c9956c2908f4bab164f8fc6d1c2adc3e22c`;
- policy-contract SHA-256:
  `f1365d8d926597c17aa92377667e2d0fa6ec8023d91899597d5ebb03af70808a`;
- report-contract SHA-256:
  `7e6267d5ca73d27c168b1496089b2f1633f12c14a294da181a4fb33159e3302f`;
- report-file SHA-256:
  `c61e9efa3842cbc72b22f5f31864733353a61e75adfcb75971f69c4b5d975a16`;
- reviewed interval:
  `[2015-01-05T00:00:00+00:00, 2025-01-06T00:00:00+00:00)`;
- daily observations: `3,128`;
- `coverage_passed=true`, `underrepresented_regimes=[]`, and `findings=[]`.

The report preserves these warnings exactly and in order:

1. `KNOWN_QUARANTINE_DAYS_EXCLUDED_FROM_CLASSIFICATION_AND_CAUSAL_HISTORY:2024-10-09,2024-10-10`
2. `MISSING_WEEKDAY_BUCKETS:2`

They did not invalidate the frozen policy and must not be removed, renamed, reordered, reclassified,
or used to justify a rerun. The accepted result closes `REGIME_COVERAGE_REVIEW_REQUIRED`. At that
point the report correctly retained only `SEALED_HOLDOUT_COMMITMENT_REQUIRED`; ADR-0015 later closed
that separate blocker. Neither result authorizes final-holdout access or independently establishes
research readiness. See the
[final Foundation reconciliation](../data-sources/dukascopy-final-foundation-reconciliation-2026-08-11.md).
