# Dukascopy canonical materialization preflight — 2026-08-08

## Subsequent gate status

The post-materialization handoff received on 2026-08-11 records that the separately authorized
ADR-0013 production materialization and its independent validation both passed. The current
non-sensitive outcome is recorded in the
[post-materialization validation handoff](dukascopy-canonical-materialization-validation-handoff-2026-08-11.md).
Reviewed later evidence also records the passed regime review and verified SEALED commitment in the
[final Foundation reconciliation](dukascopy-final-foundation-reconciliation-2026-08-11.md). The
separate final readiness attestation was subsequently created and independently reviewed as
contract-valid, closing the last Foundation blocker only for
`CANONICAL_PRE_HOLDOUT_PERFORMANCE_RESEARCH_ONLY`; see the
[final Foundation closure record](dukascopy-foundation-closure-2026-08-14.md).
The remainder of this document preserves the read-only preflight gate as it existed before those
operations; it is not a current instruction to rerun them.

## Preflight state recorded on 2026-08-08

The unchanged private canonical-source decision passed read-only verification on the authorized
Windows host using branch `agent/multiyear-jforex-acquisition` at repository commit
`4ce673c8b76d4a4f2dd9bd588b3976f959ef7d1a`.

| Field | Verified value |
| --- | --- |
| Decision verified | `true` |
| Canonical selection passed | `true` |
| Decision SHA-256 | `69e4c814e54472a679f55f483fac4f59c72a517c679d42de192437b601613863` |
| Serialization | `LEGACY_WINDOWS_CRLF_EQUIVALENT` |
| Canonical batch | `a050ef31-1133-4afe-b833-aecfc0cb6a1a` |
| Corroborating batch | `ea2f9510-7f20-4c6a-b3f7-c5c04c499685` |
| Revision status | `BYTE_IDENTICAL` |
| Byte-identical partitions | `574` |
| Raw evidence | `PRESERVE_BOTH_UNCHANGED` |
| Holdout | `DO_NOT_READ_OR_MATERIALIZE` |
| Materialization authorized | `true` |
| Performance research ready | `false` |

This result authorizes only the next materialization gate. It did not create derived data, open the
sealed holdout, authorize performance research, or establish an edge.

## Production paths

All five production paths were explicitly approved on 2026-08-10:

| Role | Status | Path |
| --- | --- | --- |
| Canonical batch directory | Approved | `D:\KAIROS_PRIVATE\raw\eur_usd\dukascopy\jforex-partitioned\20150105_20260105_p7d\a050ef31-1133-4afe-b833-aecfc0cb6a1a` |
| Derived lineage plan | Approved | `D:\KAIROS_PRIVATE\validation\large-run-1-a050ef31-1133-4afe-b833-aecfc0cb6a1a\derived-lineage-plan.json` |
| Canonical-source decision | Approved existing file | `D:\KAIROS_PRIVATE\validation\large-run-comparison-a050ef31-ea2f9510\canonical-source-decision.json` |
| Canonical derived dataset | Approved | `D:\KAIROS_PRIVATE\derived\eur_usd\dukascopy\jforex-canonical\20150105_20250106_p7d\a050ef31-1133-4afe-b833-aecfc0cb6a1a` |
| Independent validation report | Approved | `D:\KAIROS_PRIVATE\validation\canonical-derived-a050ef31-1133-4afe-b833-aecfc0cb6a1a\validation-report.json` |

The canonical-source decision is the exact existing file previously verified with SHA-256
`69e4c814e54472a679f55f483fac4f59c72a517c679d42de192437b601613863`. The derived interval ends
at `2025-01-06T00:00:00.000Z`, the sealed-holdout boundary. The approved
dataset path therefore cannot be confused with the full raw interval ending in 2026.

## Historical read-only preflight contract

`scripts/preflight_dukascopy_materialization.py` prints its strict preflight report to standard
output and never writes that report to disk. It performs no tick-payload hashing, copying,
transformation, creation, renaming, deletion, or overwrite. Its fail-closed sequence verifies:

- the exact caller-supplied repository commit, a clean worktree, and no tracked paths hidden by
  `assume-unchanged` or `skip-worktree`, with Git optional locks disabled;
- the pinned decision bytes, SHA-256, `LEGACY_WINDOWS_CRLF_EQUIVALENT` serialization, UUIDs, and
  `574/574 BYTE_IDENTICAL` decision semantics;
- 574 acquisition-plan and 574 batch-manifest partition metadata entries;
- exactly 522 contiguous lineage-authorized partitions and exactly 52 sealed holdout partitions;
- the exact 5,536-row quarantine and all frozen lineage/source metadata pins;
- existence and containment of tick and partition-manifest paths for only the 522 included
  partitions, without opening any tick payload;
- absence of both create-once destinations, checked initially and again immediately before return;
- physical-path separation from the repository and the entire raw acquisition root, including
  existing Windows junction or symbolic-link resolution; and
- unchanged repository HEAD and clean state again immediately before returning.

The reviewed command shape below records how the preflight was required to pin its repository
commit. It is retained for audit history, not as authorization to rerun the preflight or production
materializer:

```powershell
uv run --no-sync python -B scripts/preflight_dukascopy_materialization.py `
  --repository-root "C:\Users\princ\source\repos\KAIROS" `
  --expected-repository-commit "<APPROVED_PREFLIGHT_COMMIT>" `
  --raw-acquisition-root "D:\KAIROS_PRIVATE\raw\eur_usd\dukascopy\jforex-partitioned" `
  --batch-directory "D:\KAIROS_PRIVATE\raw\eur_usd\dukascopy\jforex-partitioned\20150105_20260105_p7d\a050ef31-1133-4afe-b833-aecfc0cb6a1a" `
  --lineage-plan "D:\KAIROS_PRIVATE\validation\large-run-1-a050ef31-1133-4afe-b833-aecfc0cb6a1a\derived-lineage-plan.json" `
  --canonical-decision "D:\KAIROS_PRIVATE\validation\large-run-comparison-a050ef31-ea2f9510\canonical-source-decision.json" `
  --output "D:\KAIROS_PRIVATE\derived\eur_usd\dukascopy\jforex-canonical\20150105_20250106_p7d\a050ef31-1133-4afe-b833-aecfc0cb6a1a" `
  --validation-report "D:\KAIROS_PRIVATE\validation\canonical-derived-a050ef31-1133-4afe-b833-aecfc0cb6a1a\validation-report.json"
```

Exit code zero and `"preflight_passed": true` prove only that the inspected state was safe at that
instant. Under [ADR-0013](../adr/0013-guarded-canonical-materialization.md), the production
materializer does not accept that report as write authority. It reruns the complete guard twice in
the same process, performs a final compact recheck immediately before exclusive staging, consumes
only resolved verified state, and publishes atomically without replacement. Production
materialization remained a separate reviewed action and was not run in this preflight work package.
Its later reported outcome is recorded in the subsequent gate status above.
