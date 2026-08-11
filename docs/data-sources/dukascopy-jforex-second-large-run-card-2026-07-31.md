# Dukascopy JForex second large-acquisition run card

> Historical run card: the authorized second acquisition completed on 2026-08-04 as UUID
> `ea2f9510-7f20-4c6a-b3f7-c5c04c499685`. Do not run it again. Continue only with the
> [second-run validation and comparison record](dukascopy-jforex-large-run-2-validation-and-comparison-2026-08-04.md).

## Decision

The ADR-0010 logical lineage gate passed independent reconciliation. It contains exactly 522
pre-holdout partitions, excludes exactly 5,536 registered rows from partition
`p00509_20241007_20241014`, and contains no final-holdout partition. At issuance, no tick dataset
had been materialized and performance research remained blocked.

One independent second 574-partition acquisition may proceed only after the read-only Stage 7A
preflight below passes and its complete output is reviewed. This card does not authorize strategy
development, feature generation, model fitting, derived-data materialization, final-holdout
inspection, or any live or paper order activity.

## Frozen lineage evidence

| Field | Frozen value |
| --- | --- |
| Source batch UUID | `a050ef31-1133-4afe-b833-aecfc0cb6a1a` |
| Lineage-plan file SHA-256 | `101b31a51214514d7c3650f89e55151a8c9ac2d13a6386dc57014ff1f61ee668` |
| Lineage-contract SHA-256 | `7980ca27edc4f3f236bedeb21a397f86687e29ec7cc37740af0ed14f52abd582` |
| Source partitions | 574 |
| Included partitions | 522 |
| Development / pre-holdout validation | 469 / 53 |
| Sealed final-holdout partitions | 52, all absent from the development lineage |
| Included source callbacks | 280,876,339 |
| Authorized quarantine | 5,536 rows |
| Logical derived callbacks | 280,870,803 |
| Materialization state | `NOT_MATERIALIZED` |
| Raw evidence action | `PRESERVE_UNCHANGED` |
| Performance research ready | `false` |

Every included entry was reconciled field-by-field against the frozen acquisition plan and batch
manifest with zero mismatches. The registry file hash recorded on Windows reflects CRLF bytes;
the canonical registry-contract SHA-256 above matches the checked-in policy. This expected line-
ending representation is evidence metadata, not policy drift.

## Stage 7A — read-only second-run preflight

Keep JForex fully closed. Open a normal PowerShell window, paste this entire block at once, and do
not proceed if any line throws. The block fetches repository metadata but does not start JForex,
create acquisition folders, change the junction, or modify private evidence.

```powershell
& {
$ErrorActionPreference = 'Stop'

$Repo = 'C:\Users\princ\source\repos\KAIROS'
$Branch = 'agent/multiyear-jforex-acquisition'
$Route = Join-Path $env:USERPROFILE 'JForex4\Strategies\files\KAIROS\jforex-partitioned'
$RouteTarget = 'D:\KAIROS_PRIVATE\raw\eur_usd\dukascopy\jforex-partitioned'
$RangeDirectory = Join-Path $RouteTarget '20150105_20260105_p7d'
$FirstRunId = 'a050ef31-1133-4afe-b833-aecfc0cb6a1a'
$FirstRun = Join-Path $RangeDirectory $FirstRunId
$Validation = 'D:\KAIROS_PRIVATE\validation\large-run-1-a050ef31-1133-4afe-b833-aecfc0cb6a1a'
$RawReport = Join-Path $Validation 'validation-report.json'
$Adjudication = Join-Path $Validation 'quarantine-adjudication-report.json'
$Lineage = Join-Path $Validation 'derived-lineage-plan.json'
$RepoExporter = Join-Path $Repo 'tools\dukascopy-jforex\KairosPartitionedTickExporter.java'
$InstalledExporter = Join-Path $env:USERPROFILE 'JForex4\Strategies\KairosPartitionedTickExporter.java'

$Expected = @{
    Exporter = 'A0F1246A36E34C8DE6D5F8BB77A42A8E3F6B873B9C8520FA0BF54E1B5968EC3B'
    Plan = '8BC559E0C3869D043777C268DEAD55011083ACE84176F4448D31EF288A704393'
    Manifest = '18A3CC1699EFF7387A173AEE80D05912405C572B0ACAA6D7B9CF8D87E5578563'
    RawReport = '36484BF4165FF635434EBBAC5D0C807D1DC3C14B608A71391D9768D7FCD45975'
    Adjudication = 'C457280B1DCC370282E5532118D85944C323B5E2D1D1EDF66B12AB145EFD4785'
    Lineage = '101B31A51214514D7C3650F89E55151A8C9AC2D13A6386DC57014FF1F61EE668'
}

if (@(Get-Process -ErrorAction SilentlyContinue | Where-Object ProcessName -Match 'JForex').Count -ne 0) {
    throw 'STOP: JForex must be closed.'
}
if (-not (Test-Path -LiteralPath $Repo -PathType Container)) { throw 'STOP: Repository missing.' }
Set-Location -LiteralPath $Repo
if ((git status --porcelain).Count -ne 0) { throw 'STOP: Repository working tree is not clean.' }
$ActualBranch = (git branch --show-current).Trim()
if ($ActualBranch -ne $Branch) { throw "STOP: Wrong branch: $ActualBranch" }
git fetch --prune origin
if ($LASTEXITCODE -ne 0) { throw 'STOP: git fetch failed.' }
$ActualCommit = (git rev-parse HEAD).Trim()
$RemoteCommit = (git rev-parse "origin/$Branch").Trim()
if ($ActualCommit -ne $RemoteCommit) { throw 'STOP: Local and remote commits differ.' }
if ((git status --porcelain).Count -ne 0) { throw 'STOP: Repository changed during preflight.' }

$Disk = Get-Disk -Number 1
$Partition = Get-Partition -DiskNumber 1 -PartitionNumber 1
$Volume = Get-Volume -DriveLetter D
$Serial = ([string]$Disk.SerialNumber).Trim()
if ($Disk.FriendlyName -ne 'Seagate Expansion HDD') { throw 'STOP: Wrong external disk.' }
if ($Serial -ne '00000000NACH4G68') { throw 'STOP: External-disk serial mismatch.' }
if ([string]$Disk.UniqueId -ne '5000000000000001') { throw 'STOP: External-disk unique ID mismatch.' }
if ($Partition.DriveLetter -ne 'D') { throw 'STOP: Expected partition is not D:.' }
if ($Volume.FileSystem -ne 'NTFS' -or $Volume.FileSystemLabel -ne 'KAIROS_PRIVATE') {
    throw 'STOP: D: is not the approved KAIROS NTFS volume.'
}
if ($Disk.IsOffline -or $Disk.IsReadOnly -or $Disk.HealthStatus -ne 'Healthy') {
    throw 'STOP: External disk is not healthy, online, and writable.'
}
if (@($Disk.OperationalStatus) -notcontains 'Online') { throw 'STOP: Disk is not online.' }
if ($Volume.HealthStatus -ne 'Healthy' -or @($Volume.OperationalStatus) -notcontains 'OK') {
    throw 'STOP: External volume is not healthy.'
}
$FreeGB = [math]::Round([double]$Volume.SizeRemaining / 1GB, 2)
if ($FreeGB -lt 100) { throw "STOP: Only $FreeGB GB free; 100 GB is required by this card." }

$RouteItem = Get-Item -LiteralPath $Route -Force
$Targets = @($RouteItem.Target | ForEach-Object { [string]$_ })
if ($RouteItem.LinkType -ne 'Junction' -or $Targets.Count -ne 1 -or $Targets[0] -ne $RouteTarget) {
    throw 'STOP: The JForex storage junction does not match the approved target.'
}
if (-not (Test-Path -LiteralPath $FirstRun -PathType Container)) { throw 'STOP: First run is missing.' }
$RunDirectories = @(Get-ChildItem -LiteralPath $RangeDirectory -Directory -Force)
if ($RunDirectories.Count -ne 1 -or $RunDirectories[0].Name -ne $FirstRunId) {
    throw 'STOP: The range directory must contain exactly the preserved first UUID before run 2.'
}

$Plan = Join-Path $FirstRun 'acquisition-plan.json'
$Manifest = Join-Path $FirstRun 'batch-manifest.json'
$Required = @($RepoExporter, $InstalledExporter, $Plan, $Manifest, $RawReport, $Adjudication, $Lineage)
foreach ($Path in $Required) {
    if (-not (Test-Path -LiteralPath $Path -PathType Leaf)) { throw "STOP: Missing file: $Path" }
}

$Hashes = @{
    RepoExporter = (Get-FileHash -LiteralPath $RepoExporter -Algorithm SHA256).Hash
    InstalledExporter = (Get-FileHash -LiteralPath $InstalledExporter -Algorithm SHA256).Hash
    Plan = (Get-FileHash -LiteralPath $Plan -Algorithm SHA256).Hash
    Manifest = (Get-FileHash -LiteralPath $Manifest -Algorithm SHA256).Hash
    RawReport = (Get-FileHash -LiteralPath $RawReport -Algorithm SHA256).Hash
    Adjudication = (Get-FileHash -LiteralPath $Adjudication -Algorithm SHA256).Hash
    Lineage = (Get-FileHash -LiteralPath $Lineage -Algorithm SHA256).Hash
}
if ($Hashes.RepoExporter -ne $Expected.Exporter -or $Hashes.InstalledExporter -ne $Expected.Exporter) {
    throw 'STOP: Exporter source hash mismatch.'
}
foreach ($Name in @('Plan', 'Manifest', 'RawReport', 'Adjudication', 'Lineage')) {
    if ($Hashes[$Name] -ne $Expected[$Name]) { throw "STOP: $Name hash mismatch." }
}

Write-Host "`n=== KAIROS STAGE 7A RESULT: PASS ===" -ForegroundColor Green
[pscustomobject]@{
    Status = 'PASS'
    NextAction = 'WAIT_FOR_EXPLICIT_RUN_2_AUTHORIZATION'
    RepositoryBranch = $ActualBranch
    RepositoryCommit = $ActualCommit
    WorkingTreeClean = $true
    JForexProcessCount = 0
    DiskNumber = $Disk.Number
    DiskSerialNumber = $Serial
    DriveLetter = $Partition.DriveLetter
    FileSystem = $Volume.FileSystem
    FileSystemLabel = $Volume.FileSystemLabel
    ExternalFreeGB = $FreeGB
    RouteType = $RouteItem.LinkType
    RouteTarget = $Targets[0]
    ExistingRunCount = $RunDirectories.Count
    PreservedFirstRunId = $RunDirectories[0].Name
    ExporterSHA256 = $Hashes.RepoExporter
    PlanSHA256 = $Hashes.Plan
    ManifestSHA256 = $Hashes.Manifest
    RawReportSHA256 = $Hashes.RawReport
    AdjudicationSHA256 = $Hashes.Adjudication
    LineageSHA256 = $Hashes.Lineage
} | Format-List
}
```

Stop after Stage 7A. Send the complete final object and any error text for review. A pass means the
host is ready; it does not itself start or authorize the second acquisition.

## Stage 7B — frozen run parameters (not yet executable)

After an explicit review of Stage 7A, the only permitted acquisition is one Local Run of the
already compiled `KairosPartitionedTickExporter` with:

| Parameter | Exact value |
| --- | --- |
| From UTC (inclusive) | `2015-01-05T00:00:00.000Z` |
| To UTC (exclusive) | `2026-01-05T00:00:00.000Z` |
| Partition days | `7` |
| Expected partitions | `574` |
| Expected destination | A new UUID beside the preserved first UUID |

Do not recompile or edit the exporter, delete the JForex cache, run more than one strategy
instance, rename generated files, or retry automatically. Keep the external disk connected and
prevent Windows sleep. The exporter must stop itself. Afterward, provide the final console
screenshot and new UUID; do not inspect holdout prices or upload the full private raw batch.

The second batch completed and independently reproduced the exact registered raw anomaly. Its
adjudication passed. At issuance, partition-by-partition revision comparison was still required.
That comparison and the later canonical-source verification subsequently passed; this historical
run card does not authorize materialization or performance research.

The separately authorized production materialization and independent validation later passed, as
recorded in the
[post-materialization validation handoff](dukascopy-canonical-materialization-validation-handoff-2026-08-11.md).
The table above remains the immutable logical-lineage state at issuance and is not rewritten.
