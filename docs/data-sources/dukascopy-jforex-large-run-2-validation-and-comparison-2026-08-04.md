# Dukascopy JForex large acquisition 2 validation and comparison

> Historical evidence and command record. Preserve the raw failure, passed adjudication, and
> comparison unchanged; do not execute the commands or rerun any acquisition or production gate.
> Current status is recorded in the
> [final Foundation reconciliation](dukascopy-final-foundation-reconciliation-2026-08-11.md).

## Decision

**The second full acquisition and its exact anomaly adjudication are complete.** Its raw batch
correctly remains failed. The comparison documented below subsequently passed with all 574
partitions byte-identical, and the ADR-0011 canonical decision passed read-only verification on
2026-08-08. See the
[adjudicated comparison record](dukascopy-jforex-adjudicated-comparison-2026-08-04.md) for the
recorded results.

At this gate, derived materialization was not yet authorized. The record therefore prohibited
starting JForex, creating a third acquisition, editing either raw batch, materializing derived
ticks, or inspecting final-holdout performance. Repeatability is a data-integrity gate, not
evidence of a trading edge. The later materialization outcome is recorded in the
[post-materialization validation handoff](dukascopy-canonical-materialization-validation-handoff-2026-08-11.md).

## Second acquisition evidence

| Field | Result |
| --- | --- |
| Batch UUID | `ea2f9510-7f20-4c6a-b3f7-c5c04c499685` |
| Interval | `[2015-01-05T00:00:00.000Z, 2026-01-05T00:00:00.000Z)` |
| Partitions loaded / expected | 574 / 574 |
| Adjacent boundaries checked | 573 |
| Callback count | 304,218,623 |
| Raw validation | Fail |
| Crossed quotes | 3,464 |
| Non-positive values | 3,901 |
| Version warning | 1 (`jforex_version=unknown`) |
| Batch-manifest SHA-256 | `bc513353840b4290c6c9c9d71d345a032d36ff0a83545819298bdca6ee541462` |
| Validation-report SHA-256 | `d73d0eeb0b12cefaaf35a8ffa7acfbb6c3db9daaab3f412d8c06905d82421e50` |

## Second adjudication evidence

The second report independently matches the same registry contract, anomaly ID, partition,
payload fingerprint, half-open interval, and row count as acquisition 1.

| Field | Frozen result |
| --- | --- |
| Adjudication | Pass |
| Raw batch | Remains failed |
| Derived quarantine | Authorized |
| Anomaly ID | `dukascopy-eurusd-20241009-2305-source-quote-anomaly` |
| Partition | `p00509_20241007_20241014` |
| Partition gzip SHA-256 | `82334fe6ca840a231d25595524105bd67d211d46a3d6015d919072d5778024d2` |
| Approved half-open exclusion | `[2024-10-09T23:05:00.000Z, 2024-10-10T01:00:00.055Z)` |
| Quarantined rows | 5,536 |
| Full-batch callbacks after accounting exclusion | 304,213,087 |
| Unresolved findings | 0 |
| Adjudication-report SHA-256 | `01472987c4d2969a842c761d7e066ec63e105f7eaa19aebe65b4385446849fcf` |
| Performance research | Blocked |

The raw validation and adjudication summaries are identical between acquisitions after excluding
run-specific UUIDs, timestamps, and manifest hashes. That is necessary but not sufficient: every
raw partition still has to be compared.

## Approved comparison gate

Keep JForex closed and the dedicated `D:` volume connected. Open a normal PowerShell window and
paste this entire block at once. It is read-only for both raw batches and creates exactly one
comparison report. It refuses to overwrite an existing report.

```powershell
& {
$ErrorActionPreference = 'Stop'

$Repo = 'C:\Users\princ\source\repos\KAIROS'
$Branch = 'agent/multiyear-jforex-acquisition'
$Run1 = 'a050ef31-1133-4afe-b833-aecfc0cb6a1a'
$Run2 = 'ea2f9510-7f20-4c6a-b3f7-c5c04c499685'
$Root = 'D:\KAIROS_PRIVATE\raw\eur_usd\dukascopy\jforex-partitioned\20150105_20260105_p7d'
$Run1ValidationRoot = "D:\KAIROS_PRIVATE\validation\large-run-1-$Run1"
$Run2ValidationRoot = "D:\KAIROS_PRIVATE\validation\large-run-2-$Run2"
$OutputRoot = 'D:\KAIROS_PRIVATE\validation\large-run-comparison-a050ef31-ea2f9510'
$Output = Join-Path $OutputRoot 'adjudicated-comparison-report.json'

if (@(Get-Process -ErrorAction SilentlyContinue | Where-Object ProcessName -Match 'JForex').Count -ne 0) {
    throw 'STOP: JForex must be closed.'
}
Set-Location -LiteralPath $Repo
if ((git status --porcelain).Count -ne 0) { throw 'STOP: Repository working tree is not clean.' }
if ((git branch --show-current).Trim() -ne $Branch) { throw 'STOP: Wrong repository branch.' }
git pull --ff-only origin $Branch
if ($LASTEXITCODE -ne 0) { throw 'STOP: git pull failed.' }
if ((git status --porcelain).Count -ne 0) { throw 'STOP: Repository changed during preflight.' }
if (Test-Path -LiteralPath $Output) { throw "STOP: Output already exists: $Output" }

uv run python scripts/compare_adjudicated_dukascopy_batches.py `
    (Join-Path $Root $Run1) `
    (Join-Path $Run1ValidationRoot 'validation-report.json') `
    (Join-Path $Run1ValidationRoot 'quarantine-adjudication-report.json') `
    (Join-Path $Root $Run2) `
    (Join-Path $Run2ValidationRoot 'validation-report.json') `
    (Join-Path $Run2ValidationRoot 'quarantine-adjudication-report.json') `
    --output $Output
if ($LASTEXITCODE -ne 0) { throw "STOP: Comparison failed with exit code $LASTEXITCODE." }

$Report = Get-Content -LiteralPath $Output -Raw | ConvertFrom-Json
[pscustomobject]@{
    Status = 'PASS'
    ComparisonPassed = $Report.comparison_passed
    RevisionGatePassed = $Report.revision_gate_passed
    RevisionStatus = $Report.revision_status
    ByteIdenticalPartitions = $Report.byte_identical_partitions
    SemanticallyIdenticalPartitions = $Report.semantically_identical_partitions
    RevisedPartitions = $Report.revised_partitions
    FindingCount = @($Report.findings).Count
    PerformanceResearchReady = $Report.performance_research_ready
    Output = $Output
    OutputSHA256 = (Get-FileHash -LiteralPath $Output -Algorithm SHA256).Hash
} | Format-List
}
```

The recorded integrity outcome is 574 byte-identical partitions, zero revised partitions, zero
findings, and `revision_gate_passed=true`. The canonical-source verification later passed with the
decision preserved unchanged as `LEGACY_WINDOWS_CRLF_EQUIVALENT`. The post-materialization handoff
then closed the preflight, derived-materialization, and independent-validation gates.
At that handoff stage, `performance_research_ready=false` had exactly two blockers:
`REGIME_COVERAGE_REVIEW_REQUIRED` and `SEALED_HOLDOUT_COMMITMENT_REQUIRED`. Reviewed production
evidence later closed both while leaving this dated comparison record unchanged. The separate final
readiness attestation was subsequently created and independently reviewed as contract-valid,
closing the last Foundation blocker only for
`CANONICAL_PRE_HOLDOUT_PERFORMANCE_RESEARCH_ONLY`. See the
[final Foundation closure record](dukascopy-foundation-closure-2026-08-14.md).
