# Dukascopy final Foundation reconciliation - received 2026-08-11

## Scope

This record captures non-sensitive results supplied as reviewed external production evidence on
2026-08-11. It does not rerun or replace any acquisition, materialization, validation, regime
review, holdout sealing, or holdout verification. Private JSON artifacts and tick payloads remain
outside Git. Except for the explicitly approved holdout seal time below, the receipt date is not an
inferred execution timestamp.

## Production regime-coverage outcome

| Field | Reviewed result |
| --- | --- |
| Review completed | `true` |
| Coverage passed | `true` |
| Repository commit | `a6bb2cb45b2ce3f631652d599b46ad04a86341c7` |
| Dataset-manifest file SHA-256 | `49d97aa67842d7c65fc16d2c0bbfc4e05245d656055ec9ec525021e7a7ddd90b` |
| Validation-report file SHA-256 | `ebf217d4a6d5154022a5e5b7616c6f2de9887121a4dc85dd402d728ce7cc13aa` |
| Policy-file SHA-256 | `fbc6c7ab9850b519427d9d25649e9c9956c2908f4bab164f8fc6d1c2adc3e22c` |
| Policy-contract SHA-256 | `f1365d8d926597c17aa92377667e2d0fa6ec8023d91899597d5ebb03af70808a` |
| Report-contract SHA-256 | `7e6267d5ca73d27c168b1496089b2f1633f12c14a294da181a4fb33159e3302f` |
| Reviewed interval | `[2015-01-05T00:00:00+00:00, 2025-01-06T00:00:00+00:00)` |
| Daily observations | `3,128` |
| Underrepresented regimes | `[]` |
| Findings | `[]` |
| Report-file SHA-256 | `c61e9efa3842cbc72b22f5f31864733353a61e75adfcb75971f69c4b5d975a16` |

The report preserves these two warnings exactly and in this order:

1. `KNOWN_QUARANTINE_DAYS_EXCLUDED_FROM_CLASSIFICATION_AND_CAUSAL_HISTORY:2024-10-09,2024-10-10`
2. `MISSING_WEEKDAY_BUCKETS:2`

The warnings did not invalidate the frozen policy. They must not be removed, renamed, reordered,
reclassified, or used to justify rerunning or tuning the production review. This reviewed result
closes `REGIME_COVERAGE_REVIEW_REQUIRED`. Immediately after that report, the only upstream blocker
still recorded by the report was `SEALED_HOLDOUT_COMMITMENT_REQUIRED`.

## Production SEALED holdout commitment

| Field | Reviewed result |
| --- | --- |
| Commitment creation | `PASS` |
| Holdout commitment verified | `true` |
| Commitment unchanged | `true` |
| Approved `sealed_at` | `2026-08-11T12:59:52.421Z` |
| Status | `SEALED` |
| Commitment repository commit | `a6bb2cb45b2ce3f631652d599b46ad04a86341c7` |
| Materialization repository commit | `fa4f7b3e79ea9833bd2429cfa08acb9f3f364ed5` |
| Canonical batch | `a050ef31-1133-4afe-b833-aecfc0cb6a1a` |
| Holdout interval | `[2025-01-06T00:00:00+00:00, 2026-01-05T00:00:00+00:00)` |
| Holdout partitions | `52` |
| Partition indices | `522..573` |
| Holdout payload read | `false` |
| Commitment-file SHA-256 | `16229b6e423ce0bef374d0ff41a1b25e44db1d7bceb969bf7ee26990d7e247e0` |
| Commitment-contract SHA-256 | `361c74f01e5577f0851b94b4d1882c05446960c068d87c8b7ede12595ad81b85` |

Independent metadata-only verification passed against the exact reviewed file digest and contract
digest. The file SHA-256 before and after verification was identical, and the commitment remained
unchanged. This closes `SEALED_HOLDOUT_COMMITMENT_REQUIRED`. `SEALED` is a governance state, not
permission to open, stat, hash, sample, decompress, chart, materialize, fit against, or otherwise
consume a final-holdout tick payload.

## Reconciled blocker state

The two upstream blockers are closed:

```text
REGIME_COVERAGE_REVIEW_REQUIRED = CLOSED
SEALED_HOLDOUT_COMMITMENT_REQUIRED = CLOSED
```

The immutable dataset manifest, independent validation report, regime report, and commitment retain
the state each recorded at its own gate and must not be edited to manufacture a later status.
Repository-wide authorization has not yet transitioned to ready because the final create-once
`dukascopy_research_readiness_attestation.v1` has not been created. The current status is therefore:

```text
performance_research_ready = false
performance_research_blockers = [RESEARCH_READINESS_ATTESTATION_REQUIRED]
```

ADR-0016 implements a strict metadata-only reconciliation gate for that final transition. Its
production preflight and writer have not run in this work package. Their proposed output remains
subject to separate review and approval:

```text
D:\KAIROS_PRIVATE\validation\canonical-derived-a050ef31-1133-4afe-b833-aecfc0cb6a1a\research-readiness-attestation.json
```

A future passing attestation may mean only that the canonical PRE-HOLDOUT development dataset is
authorized for the next performance-research work package. It cannot authorize final-holdout
opening, establish predictive value or profitability, promote a model, connect a broker, submit an
order, execute a trade, or deploy capital.

## Preservation and stop rules

- Do not rerun any completed production acquisition or evidence gate.
- Do not delete, overwrite, repair, or replace any create-once artifact.
- Do not open or inspect any final-holdout tick payload; all 52 partitions remain SEALED.
- Do not run the real readiness attestation until its final commit, pins, commands, host,
  destination, and UTC attestation timestamp receive separate human approval.
- Do not begin model fitting or the next intelligence/research phase in this work package.

Related records:

- [Post-materialization validation handoff](dukascopy-canonical-materialization-validation-handoff-2026-08-11.md)
- [ADR-0014](../adr/0014-causal-regime-coverage-gate.md)
- [ADR-0015](../adr/0015-metadata-only-sealed-holdout-commitment.md)
- [ADR-0016](../adr/0016-final-dukascopy-research-readiness-attestation.md)
