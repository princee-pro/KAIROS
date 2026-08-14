# ADR-0010: Pre-holdout logical lineage freeze

- Status: Accepted
- Date: 2026-07-31

## Context

The first 574-partition JForex batch is complete and immutable, but strict raw validation remains
failed because of the fingerprint-bound anomaly accepted by ADR-0009. The local adjudicator passed
against the frozen batch, validation report, and anomaly registry. It authorizes exclusion of
exactly 5,536 callbacks from `p00509_20241007_20241014` and leaves 304,213,087 callbacks in its
full-batch accounting view. It explicitly keeps `raw_batch_passed=false` and
`performance_research_ready=false`.

Copying and rewriting more than 300 million callbacks at this point would be premature. KAIROS has
not yet acquired and compared the independently repeated full batch, so it has not selected a
canonical physical source. Physical materialization would also create a risk of accidentally
including the sealed final holdout in development artifacts.

## Decision

KAIROS freezes a create-once **logical** lineage plan before materializing derived ticks. The plan:

1. binds the acquisition plan, batch manifest, adjudication report, and anomaly registry by
   SHA-256 and semantic contract hashes;
2. includes only partitions 0–521: 469 development partitions and 53 pre-holdout-validation
   partitions;
3. excludes partitions 522–573 from the development lineage, preserving the 52-week final holdout;
4. records exactly one transformation: exclusion of
   `[2024-10-09T23:05:00.000Z, 2024-10-10T01:00:00.055Z)` from
   `p00509_20241007_20241014`, totaling exactly 5,536 callbacks;
5. verifies the affected tick payload by SHA-256 immediately and freezes every included source
   tick hash for verification before later use;
6. verifies each included partition-manifest hash and tick-file size without opening holdout tick
   or partition-manifest files;
7. prohibits interpolation, forward fill, synthetic replacement, quote repair, and time
   compression; and
8. records `materialization_state=NOT_MATERIALIZED` and
   `performance_research_ready=false`.

The planner writes its JSON output with create-new semantics. It never overwrites an existing plan.
The authoritative raw batch, its failed validation report, and all acquisition evidence remain
unchanged.

Physical derived-data materialization is deferred until a second independent 574-partition batch is
validated, any exact recurrence is separately adjudicated, all partitions are compared, and a
canonical source is selected. Every pass-through tick payload must then be SHA-256 verified before
being read into a derived artifact.

## Consequences

- A logical plan is an evidence and access contract, not a usable performance dataset.
- The 52 holdout partitions cannot enter feature, label, strategy, chart, or performance work
  through this lineage.
- The 5,536-row gap must remain visible in later coverage and regime diagnostics.
- Any changed batch, report, registry, manifest, size, hash, count, partition grid, or boundary
  blocks the plan.
- At the freeze gate, a second complete acquisition and revision comparison remained mandatory.
- No profitability claim, model promotion, Checkpoint 0.5 service, or live execution is authorized.

## Subsequent status received 2026-08-11

The plan's create-once `materialization_state=NOT_MATERIALIZED` value remains an immutable record of
the freeze gate and is not rewritten. The post-materialization handoff records that its 522
authorized pre-holdout entries were later materialized and independently validated at 280,870,803
callbacks after the exact 5,536-row exclusion. All 52 final-holdout partitions remain sealed. See
the [post-materialization validation handoff](../data-sources/dukascopy-canonical-materialization-validation-handoff-2026-08-11.md).

## Rejected alternatives

- Materialize immediately from batch one: canonical-source selection has not passed.
- Include holdout hashes in the development lineage: expands access to sealed evidence without a
  final-review decision.
- Omit pass-through tick hashes: would allow silent source substitution during materialization.
- Rewrite the raw batch as clean: contradicts the strict validator and destroys provenance.
- Fill the excluded interval: invents unobserved market evidence.
