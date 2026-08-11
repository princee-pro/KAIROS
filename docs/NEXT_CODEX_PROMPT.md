# Prompt for the next Codex session

Open the existing KAIROS repository. Read `AGENTS.md`, `README.md`, the roadmap, ADR-0009 through
ADR-0015, the acquisition/comparison records, and
`docs/data-sources/dukascopy-canonical-materialization-validation-handoff-2026-08-11.md` before
changing anything. Preserve Foundation 0.4, the private-data boundary, both immutable raw
acquisitions and their failed raw reports, every frozen evidence file, the create-once canonical
derived dataset and manifest, and the passed independent validation report.

The canonical source remains run `a050ef31-1133-4afe-b833-aecfc0cb6a1a`; run
`ea2f9510-7f20-4c6a-b3f7-c5c04c499685` remains immutable byte-identical corroboration. The exact
registered 5,536-row exclusion remains the only authorized source transformation. Both strict raw
acquisitions remain failed and immutable.

The post-materialization handoff received on 2026-08-11 records production materialization `PASS`
at exact repository commit `fa4f7b3e79ea9833bd2429cfa08acb9f3f364ed5`. The result contains
522 derived partitions and 280,870,803 callbacks. All 52 final-holdout partitions remain
`DO_NOT_READ_OR_MATERIALIZE`.

Independent validation also passed: 522 validated partitions, 280,870,803 validated callbacks,
exactly 5,536 quarantined rows, `findings=[]`, `raw_evidence_read=false`, and
`holdout_payload_read=false`. The validation-report SHA-256 is
`ebf217d4a6d5154022a5e5b7616c6f2de9887121a4dc85dd402d728ce7cc13aa`.
`performance_research_ready=false`.

There are exactly two remaining performance-research blockers:

1. `REGIME_COVERAGE_REVIEW_REQUIRED`
2. `SEALED_HOLDOUT_COMMITMENT_REQUIRED`

ADR-0014 and ADR-0015 now implement and fixture-test those gates. The production regime review has
**not** run, and the real SEALED holdout commitment has **not** been created. Implementation closes
neither blocker. Begin by independently reviewing the final committed code, frozen policy, exact
repository commit, proposed paths and no-holdout-read tests. Do not edit the policy after seeing a
production result.

Only after a separate human approval may the exact future regime-review command be run on the
authorized Windows host:

```powershell
uv run --no-sync python -B scripts/review_dukascopy_regime_coverage.py `
  --repository-root "." `
  --expected-repository-commit "<FINAL_GATE_COMMIT>"
```

Its only proposed output is
`D:\KAIROS_PRIVATE\validation\canonical-derived-a050ef31-1133-4afe-b833-aecfc0cb6a1a\regime-coverage-report.json`.
It reads only the 522 manifested pre-holdout derived payloads, calculates no strategy metric, and
records the two quarantine-affected UTC dates as incomplete with no classification or causal-
history credit. The full review is long-running and has no resume or checkpoint mode. Do not start
a second copy. If an interruption leaves any artifact at the proposed path, preserve it for
reviewed recovery; do not delete, repair, replace or retry it. Review a completed create-once report
independently and do not tune the policy in response.

The real holdout commitment requires a separate human approval of the exact UTC timestamp and this
exact metadata-only command:

```powershell
uv run --no-sync python -B scripts/seal_dukascopy_holdout_commitment.py `
  --repository-root "." `
  --expected-repository-commit "<FINAL_GATE_COMMIT>" `
  --sealed-at "<APPROVED_UTC_SEAL_TIMESTAMP>"
```

Its only proposed output is
`D:\KAIROS_PRIVATE\validation\sealed-holdout-a050ef31-1133-4afe-b833-aecfc0cb6a1a\holdout-commitment.jsonl`.
The code may read only the frozen plan, source batch manifest, derived dataset manifest and passed
validation report. It must not open, resolve, stat, enumerate or hash a final-holdout tick payload.
Any partial commitment is a reviewed-recovery artifact; never delete, repair, overwrite or silently
retry it. After a different reviewer records the exact file SHA-256, verify metadata only:

```powershell
uv run --no-sync python -B scripts/verify_dukascopy_holdout_commitment.py `
  --reviewed-file-sha256 "<INDEPENDENTLY_REVIEWED_COMMITMENT_FILE_SHA256>" `
  --expected-gate-repository-commit "<FINAL_GATE_COMMIT>"
```

Do not rerun the production preflight, materializer, or validator as routine work; do not replace
any create-once output; and do not open or inspect final-holdout payloads. Do not fit or tune a
strategy, implement Checkpoint 0.5 services, add credentials or broker connectivity, create
executable orders, promote a model, or make profitability claims.

`docs/RESEARCH_JOURNAL_EVIDENCE_LEDGER_DESIGN.md` is a design-only proposal for an append-only,
tamper-evident research journal and champion-versus-challenger evidence ledger. It is not an
implementation authorization. Any implementation requires a separate reviewed decision and must
prohibit silent self-modification.

Maintain strict typing, at least 95% branch coverage, lint, tests, package build, and frontend
checks for any separately authorized repository changes.
