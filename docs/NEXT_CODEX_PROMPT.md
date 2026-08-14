# Prompt for the next Codex session

Open the existing KAIROS repository. Read `AGENTS.md`, `README.md`, the roadmap, ADR-0009 through
ADR-0016, the final Foundation reconciliation, and the prior acquisition/materialization records
before changing anything. Preserve Foundation 0.4, the private-data boundary, both immutable raw
acquisitions and their failed raw reports, every frozen evidence file, the create-once canonical
derived dataset and manifest, passed independent validation report, passed regime report, and
verified SEALED holdout commitment.

Do not rerun any acquisition, JForex exporter, materialization preflight, materializer, validator,
regime review, holdout seal, or holdout verifier. Do not replace, repair, delete, or mutate any
create-once output. Do not open, stat, hash, sample, inspect, chart, decompress, or otherwise consume
a final-holdout tick payload.

The canonical source remains run `a050ef31-1133-4afe-b833-aecfc0cb6a1a`; run
`ea2f9510-7f20-4c6a-b3f7-c5c04c499685` remains immutable byte-identical corroboration. The exact
registered 5,536-row exclusion remains the only authorized source transformation. Both strict raw
acquisitions remain failed and immutable.

Production materialization passed at repository commit
`fa4f7b3e79ea9833bd2429cfa08acb9f3f364ed5`: 522 derived partitions and 280,870,803 callbacks.
Independent validation passed with exactly 5,536 quarantined rows, `findings=[]`,
`raw_evidence_read=false`, and `holdout_payload_read=false`. Its report SHA-256 is
`ebf217d4a6d5154022a5e5b7616c6f2de9887121a4dc85dd402d728ce7cc13aa`.

The separately reviewed ADR-0014 production regime report passed at repository commit
`a6bb2cb45b2ce3f631652d599b46ad04a86341c7`. It records 3,128 daily observations,
`underrepresented_regimes=[]`, `findings=[]`, and report SHA-256
`c61e9efa3842cbc72b22f5f31864733353a61e75adfcb75971f69c4b5d975a16`. Preserve these
warnings exactly and in order:

1. `KNOWN_QUARANTINE_DAYS_EXCLUDED_FROM_CLASSIFICATION_AND_CAUSAL_HISTORY:2024-10-09,2024-10-10`
2. `MISSING_WEEKDAY_BUCKETS:2`

The ADR-0015 commitment was created at approved UTC time `2026-08-11T12:59:52.421Z` and
independently verified unchanged. It remains `SEALED`, binds exactly holdout indices 522 through 573
over `[2025-01-06T00:00:00+00:00, 2026-01-05T00:00:00+00:00)`, and records
`holdout_payload_read=false`. Its file SHA-256 is
`16229b6e423ce0bef374d0ff41a1b25e44db1d7bceb969bf7ee26990d7e247e0`; its contract
SHA-256 is `361c74f01e5577f0851b94b4d1882c05446960c068d87c8b7ede12595ad81b85`.

These upstream blockers are closed:

```text
REGIME_COVERAGE_REVIEW_REQUIRED = CLOSED
SEALED_HOLDOUT_COMMITMENT_REQUIRED = CLOSED
```

ADR-0016 implements and fixture-tests the metadata-only final reconciliation. Its real create-once
`dukascopy_research_readiness_attestation.v1` has not been created. Until that separate production
transition is reviewed, run, and accepted:

```text
performance_research_ready = false
performance_research_blockers = [RESEARCH_READINESS_ATTESTATION_REQUIRED]
```

The next work is limited to independent review of the final committed ADR-0016 code, frozen pins,
authorized Windows host, exact commands, proposed destination, and UTC attestation timestamp. First,
only after that review authorizes it, run the read-only preflight:

```powershell
uv run --no-sync python -B scripts/preflight_dukascopy_research_readiness.py `
  --repository-root "." `
  --expected-repository-commit "<FINAL_GATE_COMMIT>"
```

Its proposed destination is:

```text
D:\KAIROS_PRIVATE\validation\canonical-derived-a050ef31-1133-4afe-b833-aecfc0cb6a1a\research-readiness-attestation.json
```

The preflight is read-only and is not write authority. Stop on any mismatch, warning drift, missing
artifact, changed repository, link/path anomaly, existing destination, or unexpected output. Do not
repair, delete, overwrite, recover, or retry automatically.

Only after the complete preflight output is independently reviewed and a separate human decision
approves the exact destination and UTC timestamp may the create-once writer be run:

```powershell
uv run --no-sync python -B scripts/attest_dukascopy_research_readiness.py `
  --repository-root "." `
  --expected-repository-commit "<FINAL_GATE_COMMIT>" `
  --attested-at "<APPROVED_UTC_ATTESTATION_TIMESTAMP>"
```

Angle-bracket values are unresolved approvals, not defaults. If any artifact already exists at the
destination, preserve it untouched and stop for reviewed recovery.

A later passing attestation means only that the canonical PRE-HOLDOUT development dataset is
authorized for a separately scoped performance-research work package. It does not authorize model
fitting in the attestation session, final-holdout opening, Checkpoint 0.5, broker access, execution,
model promotion, profitability claims, or capital deployment. All 52 final-holdout partitions remain
SEALED until a future, separate, irreversible decision after all research choices are frozen.

The roadmap and `docs/RESEARCH_JOURNAL_EVIDENCE_LEDGER_DESIGN.md` describe the next intelligence and
research phase only as a design. Do not implement it, fit or tune a strategy, or silently change a
model in the final-attestation work package. Maintain strict typing, at least 95% branch coverage,
lint, tests, package build, and frontend checks for any separately authorized repository change.
