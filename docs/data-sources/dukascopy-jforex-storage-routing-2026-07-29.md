# Dukascopy JForex external-drive storage routing

## Decision state

**Capacity and route design pass; route installation and runtime smoke remain required.**

The user confirmed on 2026-07-29 that `C:` has only 11.70 GB free and that the dedicated external
`E:` drive has 931.47 GB free. `C:` is prohibited as the target for either multi-year acquisition.
The approved private target is:

```text
E:\KAIROS_PRIVATE\raw\eur_usd\dukascopy\jforex-partitioned
```

The checked-in Java exporter remains byte-for-byte unchanged. It resolves its output under:

```text
<JForex files>\KAIROS\jforex-partitioned
```

The safe design is a Windows directory junction at only the `jforex-partitioned` directory. The
junction preserves the path expected by JForex while Windows redirects the bytes to the dedicated
directory on `E:`. It does not redirect the whole JForex profile, strategy source, logs, or account
configuration.

Microsoft documents directory junction creation through PowerShell `New-Item -ItemType Junction`
and exposes the target through filesystem link properties. Reparse points are NTFS filesystem
objects used for directory junctions and volume mount points:

- [PowerShell `New-Item`](https://learn.microsoft.com/powershell/module/microsoft.powershell.management/new-item)
- [PowerShell junction inspection](https://learn.microsoft.com/powershell/module/microsoft.powershell.management/get-childitem)
- [Windows reparse points](https://learn.microsoft.com/windows-server/administration/windows-commands/fsutil-reparsepoint)

## Fail-closed routing rules

- Keep JForex fully closed while inspecting, copying, renaming, or creating the route.
- Require `E:` to be present, healthy, and NTFS before creating a junction.
- Record the `E:` volume label and serial number. Verify the same volume before every acquisition.
- Never create the junction over an existing real directory.
- Copy any existing pilot folders to `E:` and verify relative paths, sizes, and SHA-256 hashes before
  renaming the original directory on `C:`.
- Retain the original `C:` directory as a rollback copy until the route probe and one-week JForex
  smoke both pass. Do not delete it during routing.
- Create the junction only at
  `%USERPROFILE%\JForex4\Strategies\files\KAIROS\jforex-partitioned`.
- Create a uniquely named probe through the JForex-facing path, verify the same bytes and hash at the
  `E:` target, and then remove only that known probe file.
- Never disconnect, sleep, eject, or change the drive letter of `E:` while JForex or a validator is
  using the acquisition.
- If `E:` is absent, has a different serial number, has less than 100 GB free, or the junction points
  elsewhere, do not start JForex.
- A routing failure or interrupted write rejects the affected batch. Preserve the partial UUID
  folder unchanged for diagnosis.

## Staged procedure

### Stage 0 - read-only route preflight

This is the only currently authorized Windows action. With JForex closed, open PowerShell and run
the following block exactly:

```powershell
$Source = Join-Path $env:USERPROFILE 'JForex4\Strategies\files\KAIROS\jforex-partitioned'
$Target = 'E:\KAIROS_PRIVATE\raw\eur_usd\dukascopy\jforex-partitioned'
$Volume = Get-Volume -DriveLetter E -ErrorAction Stop
$Logical = Get-CimInstance Win32_LogicalDisk -Filter "DeviceID='E:'"
$SourceExists = Test-Path -LiteralPath $Source
$SourceItem = if ($SourceExists) { Get-Item -LiteralPath $Source -Force } else { $null }
$SourceTarget = if (
    $null -ne $SourceItem -and
    $SourceItem.PSObject.Properties.Name -contains 'Target'
) {
    $SourceItem.Target -join ';'
} else {
    $null
}

[pscustomobject]@{
    SourcePath         = $Source
    SourceExists       = $SourceExists
    SourceAttributes   = if ($SourceItem) { $SourceItem.Attributes } else { $null }
    SourceLinkType     = if ($SourceItem) { $SourceItem.LinkType } else { $null }
    SourceTarget       = $SourceTarget
    ProposedTarget     = $Target
    TargetExists       = Test-Path -LiteralPath $Target
    DriveLetter        = $Volume.DriveLetter
    FileSystem         = $Volume.FileSystem
    FileSystemLabel    = $Volume.FileSystemLabel
    HealthStatus       = $Volume.HealthStatus
    OperationalStatus  = $Volume.OperationalStatus
    FreeGB             = [math]::Round($Volume.SizeRemaining / 1GB, 2)
    SizeGB             = [math]::Round($Volume.Size / 1GB, 2)
    VolumeSerialNumber = $Logical.VolumeSerialNumber
    DriveType          = $Logical.DriveType
} | Format-List
```

Return the complete output. Do not create directories, rename the existing source, create a
junction, or start JForex yet. The output determines whether the existing source is a normal
directory, an existing route, or absent and confirms whether `E:` is suitable for the junction.

### Stage 1 - route installation and byte probe

After Stage 0 passes, KAIROS will issue a machine-specific PowerShell block that:

1. creates the private directory tree on the verified `E:` volume;
2. copies existing pilot material without deleting the source;
3. compares every copied relative path, file size, and SHA-256 hash;
4. renames the original normal directory on `C:` to a timestamped rollback path;
5. creates the directory junction;
6. verifies the junction target and reparse-point identity;
7. performs a write/read/hash/delete probe through the JForex-facing path; and
8. prints a route receipt for review.

The block must stop before the rename if any copy or hash differs. It must stop before the probe if
the junction target differs from the approved `E:` path.

### Stage 2 - one-week JForex route smoke

Only after Stage 1 passes, run `KairosPartitionedTickExporter` once with its already validated
defaults:

```text
From UTC (inclusive): 2024-01-08T00:00:00.000Z
To UTC (exclusive):   2024-01-15T00:00:00.000Z
Partition days:       7
```

Success requires:

- `allPartitionsLoaded=true`;
- `partitions=1`;
- `callbacks=485431`;
- one new UUID directory physically present below the approved `E:` target;
- the complete expected batch tree;
- independent batch validation passing; and
- no new multi-year plan-key directory.

The prior validated callback count is an exact smoke expectation, not a profitability result.

### Stage 3 - first multi-year run card

The first 574-partition acquisition remains blocked until Stage 2 is validated and a separate exact
run card is issued. The second independent multi-year acquisition must not begin until the first
batch has completed, remained unchanged, and passed independent validation.

## Holdout handling on the routed drive

The raw 574-partition UUID directory must remain intact because its batch manifest commits to the
complete tree. Do not move, rename, unzip, chart, or manually open final-holdout partitions
`p00522` through `p00573`.

Integrity validators may stream those partitions only for schema, hash, range, ordering, book, and
repeat-revision checks. Development and pre-holdout derived datasets must be written outside the raw
tree and must exclude those 52 final-holdout partitions. A later reviewed checkpoint will create
the sealed holdout manifest and write-once ledger commitment without inspecting performance.
