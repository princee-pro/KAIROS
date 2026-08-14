# Dukascopy final Foundation reconciliation - received 2026-08-11

## Scope

This record captures non-sensitive results supplied as reviewed external production evidence on
2026-08-11. It does not rerun or replace any acquisition, materialization, validation, regime
review, holdout sealing, or holdout verification. Private JSON artifacts and tick payloads remain
outside Git. Except for the explicitly approved holdout seal time below, the receipt date is not an
inferred execution timestamp.

## Subsequent Foundation closure - reviewed 2026-08-14

This file preserves the 2026-08-11 checkpoint below. A later separately approved create-once
`dukascopy_research_readiness_attestation.v1` was created at `2026-08-14T19:16:21.514Z` from
repository commit `d771e8d8da9bc6e230863bb2999fecc92725b755` and independently reviewed as
contract-valid and unchanged. Its file SHA-256 is
`b37a1ae2bbfb3998e2b57ea4850c5175c9083ac9df89c35c02e688f6347ee4be`; its contract SHA-256 is
`0706ea7b63de2667db0d897c8bc76c91505080bb18e76647a11f3d897975f53c`.

All three Foundation blockers are now `CLOSED`, `performance_research_ready=true`, and
`performance_research_blockers=[]` only for
`CANONICAL_PRE_HOLDOUT_PERFORMANCE_RESEARCH_ONLY`. The final 52-partition holdout remains `SEALED`;
`holdout_payload_read=false`, and all holdout-open, predictive-value, profitability, model-promotion,
live-trading, broker-connectivity, execution, and capital-deployment authorizations remain `false`.
See the immutable non-sensitive
[Foundation closure record](dukascopy-foundation-closure-2026-08-14.md). The remaining sections
continue to state what was true at the earlier 2026-08-11 checkpoint and are not current status.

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

## Reconciled blocker state at the 2026-08-11 checkpoint

At that checkpoint, the two upstream blockers were closed:

```text
REGIME_COVERAGE_REVIEW_REQUIRED = CLOSED
SEALED_HOLDOUT_COMMITMENT_REQUIRED = CLOSED
```

The immutable dataset manifest, independent validation report, regime report, and commitment retain
the state each recorded at its own gate and must not be edited to manufacture a later status.
Repository-wide authorization had not yet transitioned to ready because the final create-once
`dukascopy_research_readiness_attestation.v1` had not been created. The status at that checkpoint
was therefore:

```text
performance_research_ready = false
performance_research_blockers = [RESEARCH_READINESS_ATTESTATION_REQUIRED]
```

ADR-0016 implemented a strict metadata-only reconciliation gate for that final transition. Its
production preflight and writer had not run in that work package. Their then-proposed output
remained subject to separate review and approval:

```text
D:\KAIROS_PRIVATE\validation\canonical-derived-a050ef31-1133-4afe-b833-aecfc0cb6a1a\research-readiness-attestation.json
```

The later passing attestation means only that the canonical PRE-HOLDOUT development dataset is
authorized for the next performance-research work package. It does not authorize final-holdout
opening, establish predictive value or profitability, promote a model, connect a broker, submit an
order, execute a trade, or deploy capital.

## Preservation and stop rules

- Do not rerun any completed production acquisition or evidence gate.
- Do not delete, overwrite, repair, or replace any create-once artifact.
- Do not open or inspect any final-holdout tick payload; all 52 partitions remain SEALED.
- Do not rerun the completed readiness attestation.
- Do not begin model fitting or the next intelligence/research phase in this work package.

Related records:

- [Post-materialization validation handoff](dukascopy-canonical-materialization-validation-handoff-2026-08-11.md)
- [ADR-0014](../adr/0014-causal-regime-coverage-gate.md)
- [ADR-0015](../adr/0015-metadata-only-sealed-holdout-commitment.md)
- [ADR-0016](../adr/0016-final-dukascopy-research-readiness-attestation.md)
- [Foundation closure record](dukascopy-foundation-closure-2026-08-14.md)
