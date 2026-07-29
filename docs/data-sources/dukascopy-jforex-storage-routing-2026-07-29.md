# Dukascopy JForex external-drive storage routing

## Decision state

**Capacity passes; filesystem suitability fails; no filesystem write or JForex run is authorized.**

The user confirmed on 2026-07-29 that `C:` has only 11.70 GB free and that the dedicated external
`E:` drive has 931.47 GB free. `C:` is prohibited as the target for either multi-year acquisition.
The intended private target remains:

```text
E:\KAIROS_PRIVATE\raw\eur_usd\dukascopy\jforex-partitioned
```

The completed read-only routing preflight subsequently established that `E:` is healthy and
operational but formatted as exFAT. The existing JForex-facing source is a normal directory, not a
link, and the intended target does not yet exist. KAIROS therefore rejected route installation
before any write occurred.

The checked-in Java exporter remains byte-for-byte unchanged. It resolves its output under:

```text
<JForex files>\KAIROS\jforex-partitioned
```

Once a dedicated NTFS target exists, the safe routing design remains a Windows directory junction at
only the `jforex-partitioned` directory. The junction preserves the path expected by JForex while
Windows redirects the bytes to `E:`. It does not redirect the whole JForex profile, strategy source,
logs, or account configuration.

Microsoft documents directory junction creation through PowerShell `New-Item -ItemType Junction`
and exposes the target through filesystem link properties. Microsoft also records that NTFS
supports metadata journaling, a change log, soft links, and mount points while exFAT does not:

- [PowerShell `New-Item`](https://learn.microsoft.com/powershell/module/microsoft.powershell.management/new-item)
- [PowerShell junction inspection](https://learn.microsoft.com/powershell/module/microsoft.powershell.management/get-childitem)
- [Windows hard links and junctions](https://learn.microsoft.com/windows/win32/fileio/hard-links-and-junctions)
- [Windows filesystem functionality comparison](https://learn.microsoft.com/windows/win32/fileio/filesystem-functionality-comparison)
- [PowerShell `Format-Volume`](https://learn.microsoft.com/powershell/module/storage/format-volume)

## exFAT decision

| Option | Decision | Reason |
| --- | --- | --- |
| Direct acquisition on exFAT | Rejected | The authoritative raw store would have no metadata-only journal or file change log. |
| Junction from `C:` to the exFAT directory | Rejected | Path redirection does not change the target filesystem's durability properties. |
| NTFS VHDX file stored on exFAT | Rejected | The outer non-journaled filesystem remains a single-container failure domain and adds mount-state complexity. |
| Third-party in-place exFAT-to-NTFS conversion | Prohibited | It is outside the supported KAIROS toolchain and creates unnecessary evidence-loss risk. |
| A different dedicated NTFS drive | Acceptable | It satisfies the storage contract without modifying `E:`. |
| Reformat the confirmed-empty dedicated `E:` volume as NTFS | Preferred | It provides a simple native NTFS target with no virtual-container layer. This operation is destructive and requires a separate explicit authorization. |

The Windows non-destructive conversion path is documented for FAT/FAT32, not exFAT. KAIROS will not
attempt an undocumented conversion. Reformatting creates a new filesystem and erases the existing
volume contents, so neither a format command nor a route-installation command is issued at this
stage.

The preferred preparation, if the physical disk and empty-volume checks pass and the user explicitly
authorizes erasure, is a full NTFS format with the default 4 KiB allocation unit and a dedicated
label. Microsoft documents that a full format writes every sector and takes substantially longer
than a quick format. KAIROS prefers the full pass for this dedicated HDD before relying on it for
long-running immutable acquisition.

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

### Stage 0A - read-only route preflight (complete)

The user ran this block with JForex closed and made no filesystem changes:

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

The result is frozen privately by screenshot SHA-256
`eb38b59dbfefca91088fe3c16d86881929285a11eaae3b102d264964a408526a`.
Only aggregate findings are recorded in Git:

- the source exists as a normal directory;
- no link type or link target is present;
- the intended target does not exist;
- `E:` is healthy and operational with 931.47 GB free; and
- `E:` is exFAT, so the NTFS gate fails.

### Stage 0B - read-only physical-disk and emptiness preflight

This is the only currently authorized Windows action. Keep JForex closed and run:

```powershell
$ErrorActionPreference = 'Stop'
$DriveLetter = 'E'
$Volume = Get-Volume -DriveLetter $DriveLetter
$Partition = Get-Partition -DriveLetter $DriveLetter
$Disk = $Partition | Get-Disk
$Logical = Get-CimInstance Win32_LogicalDisk -Filter "DeviceID='$($DriveLetter):'"
$IgnoredTopLevelNames = @('$RECYCLE.BIN', 'System Volume Information')
$TopLevelItems = @(Get-ChildItem -LiteralPath "$($DriveLetter):\" -Force)
$NonSystemTopLevelItems = @(
    $TopLevelItems | Where-Object { $IgnoredTopLevelNames -notcontains $_.Name }
)

[pscustomobject]@{
    DriveLetter                = $Volume.DriveLetter
    FileSystem                 = $Volume.FileSystem
    FileSystemLabel            = $Volume.FileSystemLabel
    VolumeHealthStatus         = $Volume.HealthStatus
    VolumeOperationalStatus    = $Volume.OperationalStatus
    VolumeSerialNumber         = $Logical.VolumeSerialNumber
    VolumeFreeGB               = [math]::Round($Volume.SizeRemaining / 1GB, 2)
    VolumeSizeGB               = [math]::Round($Volume.Size / 1GB, 2)
    DiskNumber                 = $Disk.Number
    PartitionNumber            = $Partition.PartitionNumber
    DiskFriendlyName           = $Disk.FriendlyName
    DiskSerialNumber           = $Disk.SerialNumber
    DiskUniqueId               = $Disk.UniqueId
    DiskBusType                = $Disk.BusType
    DiskPartitionStyle         = $Disk.PartitionStyle
    DiskHealthStatus           = $Disk.HealthStatus
    DiskOperationalStatus      = $Disk.OperationalStatus
    DiskIsBoot                 = $Disk.IsBoot
    DiskIsSystem               = $Disk.IsSystem
    DiskIsOffline              = $Disk.IsOffline
    DiskIsReadOnly             = $Disk.IsReadOnly
    PartitionIsBoot            = $Partition.IsBoot
    PartitionIsSystem          = $Partition.IsSystem
    PartitionSizeGB            = [math]::Round($Partition.Size / 1GB, 2)
    NonSystemTopLevelItemCount = $NonSystemTopLevelItems.Count
} | Format-List
```

Return the complete output. This block only reads metadata and counts non-system top-level entries;
it does not expose their names. Do not format, convert, partition, shrink, initialize, label, or
write to `E:`. Do not create the target directory, rename the source, create a junction, or start
JForex.

Stage 0B passes only if the resolved object is the intended external disk, is not boot/system,
is online and writable, remains healthy, still has the expected approximate size and private volume
identity, and has zero non-system top-level items. A pass still does not authorize formatting. The
user must separately confirm that every existing byte on `E:` may be erased.

### Stage 0C - NTFS volume preparation

Blocked. After Stage 0B and explicit destructive-action approval, KAIROS will issue a guarded
PowerShell block that re-resolves and rechecks the exact disk and partition before formatting only
that partition as NTFS. It will not use `Clear-Disk`, delete partitions, initialize the disk, or
operate on another drive. After completion, KAIROS will record the new NTFS volume identity and
recheck capacity and health before route installation.

### Stage 1 - route installation and byte probe

After Stage 0C passes, KAIROS will issue a machine-specific PowerShell block that:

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
