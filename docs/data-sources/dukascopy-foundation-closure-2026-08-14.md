# Dukascopy Foundation closure - reviewed 2026-08-14

## Scope

This immutable repository record captures only non-sensitive facts supplied from the completed,
independently reviewed production readiness attestation. It does not include the private attestation
JSON, rerun any production gate, or access any final-holdout payload.

## Reviewed Foundation evidence

| Field | Reviewed result |
| --- | --- |
| `canonical_batch_run_id` | `a050ef31-1133-4afe-b833-aecfc0cb6a1a` |
| `schema_version` | `dukascopy_research_readiness_attestation.v1` |
| `readiness_scope` | `CANONICAL_PRE_HOLDOUT_PERFORMANCE_RESEARCH_ONLY` |
| `attested_at` | `2026-08-14T19:16:21.514Z` |
| `attestation_repository_commit` | `d771e8d8da9bc6e230863bb2999fecc92725b755` |
| `attestation_created` | `true` |
| `artifact_contract_valid` | `true` |
| Artifact unchanged after independent review | `true` |
| Attestation-file SHA-256 | `b37a1ae2bbfb3998e2b57ea4850c5175c9083ac9df89c35c02e688f6347ee4be` |
| `attestation_contract_sha256` | `0706ea7b63de2667db0d897c8bc76c91505080bb18e76647a11f3d897975f53c` |
| `validated_partition_count` | `522` |
| `validated_callback_count` | `280870803` |
| Exact approved derived exclusion | `5536` rows |
| `validation_passed` | `true` |
| `regime_coverage_passed` | `true` |
| `regime_underrepresented_regimes` | `[]` |
| `regime_findings` | `[]` |
| `holdout_commitment_verified` | `true` |
| `holdout_commitment_unchanged_after_verification` | `true` |
| `holdout_status` | `SEALED` |
| `sealed_holdout_partition_count` | `52` |
| `holdout_payload_read` | `false` |
| `holdout_action` | `DO_NOT_READ_OR_MATERIALIZE` |
| `performance_research_ready` | `true` |
| `performance_research_blockers` | `[]` |

The independent review represented the same attestation instant as
`2026-08-14T19:16:21.514000+00:00`. The attestation file SHA-256 was identical before and after
review.

## Foundation gate state

```text
REGIME_COVERAGE_REVIEW_REQUIRED = CLOSED
SEALED_HOLDOUT_COMMITMENT_REQUIRED = CLOSED
RESEARCH_READINESS_ATTESTATION_REQUIRED = CLOSED
performance_research_ready = true
performance_research_blockers = []
```

Readiness is restricted to `CANONICAL_PRE_HOLDOUT_PERFORMANCE_RESEARCH_ONLY`. It authorizes no
other scope.

## Authority that remains absent

```text
final_holdout_open_authorized = false
predictive_value_established = false
profitable_strategy_established = false
model_promotion_authorized = false
live_trading_authorized = false
broker_connectivity_authorized = false
execution_authorized = false
capital_deployment_authorized = false
```

The final 52-partition holdout remains SEALED and must not be opened, hashed, statted, enumerated,
sampled, decompressed, materialized, trained on, tuned on, or evaluated on. The completed
attestation and every upstream create-once artifact must remain unchanged and must not be rerun or
replaced.

Related records:

- [ADR-0016](../adr/0016-final-dukascopy-research-readiness-attestation.md)
- [2026-08-11 final Foundation reconciliation](dukascopy-final-foundation-reconciliation-2026-08-11.md)
- [Post-materialization validation handoff](dukascopy-canonical-materialization-validation-handoff-2026-08-11.md)
