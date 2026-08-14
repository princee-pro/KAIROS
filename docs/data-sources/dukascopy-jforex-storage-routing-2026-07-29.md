# Dukascopy JForex external-drive storage routing

> Historical routing record. After a clean reinstall, the dedicated disk was separately approved,
> formatted as native NTFS, verified healthy, routed through the narrow junction, and passed its byte
> probe and one-week smoke. Both full acquisitions and all later Foundation data gates are complete.
> Do not execute the staged commands below or rerun JForex. See the
> [final Foundation reconciliation](dukascopy-final-foundation-reconciliation-2026-08-11.md).

## Historical decision state before the clean reinstall

**Capacity, physical-disk safety, and safe-discard pass; host-exposure and filesystem preparation
remain blocked; no filesystem write or JForex run is authorized.**

The user confirmed on 2026-07-29 that `C:` has only 11.70 GB free and that the dedicated external
`E:` drive has 931.47 GB free. `C:` is prohibited as the target for either multi-year acquisition.
The intended private target remains:

```text
E:\KAIROS_PRIVATE\raw\eur_usd\dukascopy\jforex-partitioned
```

The completed read-only routing preflight subsequently established that `E:` is healthy and
operational but formatted as exFAT. The existing JForex-facing source is a normal directory, not a
link, and the intended target does not yet exist. The physical-disk follow-up resolved the intended
healthy, online, writable, non-boot, non-system USB HDD. The bounded item inventory then identified
an unsigned `USB-Explorer.exe` and a directory containing a byte-identical executable. The exact
payload SHA-256 has a public malicious-behavior report. No ordinary personal, work, or backup data
was inventoried, so the two top-level entries are safe-discard candidates. KAIROS still rejects
route installation and formatting until the known Windows persistence indicators are checked and
the user separately authorizes erasing the re-resolved external volume.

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

### Stage 0B - read-only physical-disk and emptiness preflight (complete)

The user ran this block with JForex closed and made no filesystem changes:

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

The result is frozen privately by screenshot SHA-256
`a7f38e4b1483f9063d7d80cc276f33e6480c81a3c62ca8c3ae11342ee651ffd2`.
Only aggregate findings are recorded in Git:

- the resolved device is the intended external USB HDD with approximately 931.48 GB capacity;
- the volume and disk are healthy, online, and writable;
- neither the disk nor partition is a boot or system device;
- the volume remains exFAT; and
- exactly two non-system top-level items exist.

The physical identity and safety sub-gates pass. The initial emptiness sub-gate found two entries
and correctly deferred their classification to Stage 0B.1.

### Stage 0B.1 - bounded read-only item inventory (complete)

The user ran the following block with JForex closed. It made no filesystem changes:

```powershell
$ErrorActionPreference = 'Stop'
$DriveLetter = 'E'
$Root = "$($DriveLetter):\"
$IgnoredTopLevelNames = @('$RECYCLE.BIN', 'System Volume Information')
$AuthenticodeExtensions = @(
    '.cat', '.dll', '.exe', '.msi', '.ps1', '.psd1', '.psm1', '.sys'
)

$Volume = Get-Volume -DriveLetter $DriveLetter
$Partition = Get-Partition -DriveLetter $DriveLetter
$Disk = $Partition | Get-Disk

if ($Volume.FileSystem -ne 'exFAT') {
    throw "STOP: E: is no longer the expected exFAT volume."
}
if ($Disk.FriendlyName -ne 'Seagate Expansion HDD' -or [string]$Disk.BusType -ne 'USB') {
    throw "STOP: E: no longer resolves to the expected external USB HDD."
}
if (
    $Disk.IsBoot -or
    $Disk.IsSystem -or
    $Disk.IsOffline -or
    $Disk.IsReadOnly -or
    $Partition.IsBoot -or
    $Partition.IsSystem
) {
    throw "STOP: disk or partition safety properties changed."
}
if (
    [string]$Volume.HealthStatus -ne 'Healthy' -or
    @($Volume.OperationalStatus) -notcontains 'OK' -or
    [string]$Disk.HealthStatus -ne 'Healthy' -or
    @($Disk.OperationalStatus) -notcontains 'Online'
) {
    throw "STOP: disk or volume health changed."
}

$VolumeSizeGB = [math]::Round($Volume.Size / 1GB, 2)
if ($VolumeSizeGB -lt 930 -or $VolumeSizeGB -gt 933) {
    throw "STOP: E: has an unexpected capacity."
}

$TopLevelItems = @(
    Get-ChildItem -LiteralPath $Root -Force |
        Where-Object { $IgnoredTopLevelNames -notcontains $_.Name }
)
if ($TopLevelItems.Count -ne 2) {
    throw "STOP: expected exactly two non-system top-level items."
}

$AllFiles = @()
$AllDirectories = @()
$TopLevelSummary = @()
foreach ($TopLevelItem in $TopLevelItems) {
    if (
        ($TopLevelItem.Attributes -band [IO.FileAttributes]::ReparsePoint) -ne 0
    ) {
        throw "STOP: a top-level reparse point requires separate review."
    }

    $Descendants = if ($TopLevelItem.PSIsContainer) {
        @(Get-ChildItem -LiteralPath $TopLevelItem.FullName -Force -Recurse)
    } else {
        @()
    }
    $ReparsePoints = @(
        $Descendants |
            Where-Object {
                ($_.Attributes -band [IO.FileAttributes]::ReparsePoint) -ne 0
            }
    )
    if ($ReparsePoints.Count -ne 0) {
        throw "STOP: a descendant reparse point requires separate review."
    }

    $Files = if ($TopLevelItem.PSIsContainer) {
        @($Descendants | Where-Object { -not $_.PSIsContainer })
    } else {
        @($TopLevelItem)
    }
    $Directories = @($Descendants | Where-Object { $_.PSIsContainer })
    $TotalBytes = ($Files | Measure-Object -Property Length -Sum).Sum
    if ($null -eq $TotalBytes) {
        $TotalBytes = 0
    }

    $AllFiles += $Files
    $AllDirectories += $Directories
    $TopLevelSummary += [pscustomobject]@{
        TopLevelName         = $TopLevelItem.Name
        ItemType             = if ($TopLevelItem.PSIsContainer) { 'Directory' } else { 'File' }
        Attributes           = [string]$TopLevelItem.Attributes
        LastWriteTimeUtc     = $TopLevelItem.LastWriteTimeUtc.ToString('o')
        FileCount            = $Files.Count
        NestedDirectoryCount = $Directories.Count
        TotalBytes           = [int64]$TotalBytes
    }
}

$GrandTotalBytes = ($AllFiles | Measure-Object -Property Length -Sum).Sum
if ($null -eq $GrandTotalBytes) {
    $GrandTotalBytes = 0
}
if (
    ($AllFiles.Count + $AllDirectories.Count) -gt 1000 -or
    $GrandTotalBytes -gt 1GB
) {
    throw "STOP: inventory exceeds the approved 1000-item or 1-GB bound."
}

$DirectoryInventory = foreach (
    $Directory in ($AllDirectories | Sort-Object -Property FullName)
) {
    [pscustomobject]@{
        ItemType           = 'Directory'
        RelativePath       = $Directory.FullName.Substring($Root.Length)
        LengthBytes        = $null
        Attributes         = [string]$Directory.Attributes
        LastWriteTimeUtc   = $Directory.LastWriteTimeUtc.ToString('o')
        SHA256             = $null
        AuthenticodeStatus = 'NotApplicable'
        SignerSubject      = $null
        CompanyName        = $null
        ProductName        = $null
    }
}

$FileInventory = foreach ($File in ($AllFiles | Sort-Object -Property FullName)) {
    $Hash = Get-FileHash -LiteralPath $File.FullName -Algorithm SHA256
    $Extension = $File.Extension.ToLowerInvariant()
    $Signature = if ($AuthenticodeExtensions -contains $Extension) {
        Get-AuthenticodeSignature -LiteralPath $File.FullName
    } else {
        $null
    }
    $VersionInfo = if ($Extension -in @('.dll', '.exe')) {
        $File.VersionInfo
    } else {
        $null
    }

    [pscustomobject]@{
        ItemType           = 'File'
        RelativePath       = $File.FullName.Substring($Root.Length)
        LengthBytes        = [int64]$File.Length
        Attributes         = [string]$File.Attributes
        LastWriteTimeUtc   = $File.LastWriteTimeUtc.ToString('o')
        SHA256             = $Hash.Hash
        AuthenticodeStatus = if ($Signature) { [string]$Signature.Status } else { 'NotChecked' }
        SignerSubject      = if ($Signature -and $Signature.SignerCertificate) {
            $Signature.SignerCertificate.Subject
        } else {
            $null
        }
        CompanyName        = if ($VersionInfo) { $VersionInfo.CompanyName } else { $null }
        ProductName        = if ($VersionInfo) { $VersionInfo.ProductName } else { $null }
    }
}

'KAIROS STAGE 0B.1 TOP-LEVEL SUMMARY'
$TopLevelSummary | Format-List
'KAIROS STAGE 0B.1 CONTENT INVENTORY'
$ContentInventory = @($DirectoryInventory) + @($FileInventory)
$ContentInventory |
    Sort-Object -Property RelativePath |
    Format-List
```

This block uses Microsoft-documented read operations:
[`Get-ChildItem`](https://learn.microsoft.com/powershell/module/microsoft.powershell.management/get-childitem),
[`Get-FileHash`](https://learn.microsoft.com/powershell/module/microsoft.powershell.utility/get-filehash),
and
[`Get-AuthenticodeSignature`](https://learn.microsoft.com/powershell/module/microsoft.powershell.security/get-authenticodesignature).
It prints names, types, sizes, timestamps, SHA-256 values, version metadata, and applicable
signature status to the console. It creates no file and contains no copy, move, rename, remove,
format, partition, label, initialization, or junction operation.

The private screenshot has SHA-256
`48b8e75f753b4b5a436b0a20ae076aac5766f363c302b2b5f254842515c852b5`. Only
non-personal security findings are recorded in Git:

- the two non-system top-level entries are an `Explorer` directory and `USB-Explorer.exe`;
- the root executable is 7,546,516 bytes, unsigned, and has no company or product metadata;
- the directory contains a nested unsigned 7,546,516-byte executable with exactly the same
  SHA-256 as the root executable;
- that shared SHA-256 is
  `3f3e84744c41d44ce8ec2cbbb6e97b837b5ea9e18cadee57781497ad23d80e09`;
- the remaining nested payload is a 68-byte `.exe` plus a 129-byte `desktop.ini`; and
- no ordinary personal, work, backup, or KAIROS data was inventoried.

An [ANY.RUN public sandbox report](https://any.run/report/3f3e84744c41d44ce8ec2cbbb6e97b837b5ea9e18cadee57781497ad23d80e09/571931b5-0d6e-4bf7-9835-890e0585b3cd)
for the exact shared SHA-256 returns **Malicious activity** and observes the payload creating the
`GPLControl` current-user autorun value for
`C:\Users\Public\Libraries\GPLControl.exe`. This exact-hash match is much stronger evidence than a
filename-only match. The inventory script used only read operations and did not execute the
payload.

The entries are classified as safe-discard candidates. They are not manufacturer starter material
and must not be opened, executed, copied, moved, renamed, or manually deleted. Safe-discard status
does not authorize erasure. Because the known sample attempts host persistence when executed,
Stage 0B.2 must check those indicators before KAIROS requests formatting approval.

### Stage 0B.2 - read-only known host-persistence indicator check

This is the only currently authorized Windows action. Keep JForex closed. Do not browse `E:` in
File Explorer and do not open either executable. Run the following block in ordinary Windows
PowerShell; it reads known locations, process metadata, startup configuration, scheduled-task
metadata, and Microsoft Defender status without changing them:

```powershell
$ErrorActionPreference = 'Stop'
$KnownPayloadHash = '3F3E847444C41D44CE8EC2CBBB6E97B837B5EA9E18CADEE57781497AD23D80E09'
$KnownPersistencePath = 'C:\Users\Public\Libraries\GPLControl.exe'
$KnownRunKey = 'HKCU:\Software\Microsoft\Windows\CurrentVersion\Run'
$KnownRunValueName = 'GPLControl'

$RunProperties = Get-ItemProperty -LiteralPath $KnownRunKey -ErrorAction SilentlyContinue
$RunValue = if (
    $null -ne $RunProperties -and
    $RunProperties.PSObject.Properties.Name -contains $KnownRunValueName
) {
    [string]$RunProperties.$KnownRunValueName
} else {
    $null
}

$PersistenceFileExists = Test-Path -LiteralPath $KnownPersistencePath -PathType Leaf
$PersistenceHash = if ($PersistenceFileExists) {
    (Get-FileHash -LiteralPath $KnownPersistencePath -Algorithm SHA256).Hash
} else {
    $null
}
$PersistenceSignature = if ($PersistenceFileExists) {
    [string](Get-AuthenticodeSignature -LiteralPath $KnownPersistencePath).Status
} else {
    $null
}

$MatchingProcesses = @(
    Get-CimInstance Win32_Process -ErrorAction SilentlyContinue |
        Where-Object {
            $_.Name -in @('USB-Explorer.exe', 'GPLControl.exe') -or
            $_.ExecutablePath -eq $KnownPersistencePath
        } |
        Select-Object Name, ProcessId, ExecutablePath
)

$MatchingStartupCommands = @(
    Get-CimInstance Win32_StartupCommand -ErrorAction SilentlyContinue |
        Where-Object {
            "$($_.Name);$($_.Command);$($_.Location)" -match
                '(?i)USB-Explorer|GPLControl|Users\\Public\\Libraries'
        } |
        Select-Object Name, Command, Location
)

$MatchingScheduledTasks = @(
    Get-ScheduledTask -ErrorAction SilentlyContinue |
        Where-Object {
            $TaskText = @($_.TaskName, $_.TaskPath) + @(
                $_.Actions |
                    ForEach-Object { "$($_.Execute) $($_.Arguments)" }
            )
            ($TaskText -join ';') -match
                '(?i)USB-Explorer|GPLControl|Users\\Public\\Libraries'
        } |
        Select-Object TaskPath, TaskName, State
)

$DefenderStatus = if (
    Get-Command Get-MpComputerStatus -ErrorAction SilentlyContinue
) {
    Get-MpComputerStatus -ErrorAction SilentlyContinue
} else {
    $null
}
$DefenderPreference = if (
    Get-Command Get-MpPreference -ErrorAction SilentlyContinue
) {
    Get-MpPreference -ErrorAction SilentlyContinue
} else {
    $null
}
$SuspiciousDefenderExclusions = if ($DefenderPreference) {
    @(
        @($DefenderPreference.ExclusionPath) +
        @($DefenderPreference.ExclusionProcess) |
            Where-Object {
                $_ -and
                [string]$_ -match
                    '(?i)USB-Explorer|GPLControl|Users\\Public\\Libraries'
            }
    )
} else {
    @()
}
$RelevantDefenderDetections = if (
    Get-Command Get-MpThreatDetection -ErrorAction SilentlyContinue
) {
    @(
        Get-MpThreatDetection -ErrorAction SilentlyContinue |
            Where-Object {
                (@($_.Resources) -join ';') -match
                    '(?i)USB-Explorer|GPLControl|Users\\Public\\Libraries|E:\\'
            } |
            Select-Object InitialDetectionTime, ThreatID, ActionSuccess, Resources
    )
} else {
    @()
}

'KAIROS STAGE 0B.2 KNOWN-INDICATOR SUMMARY'
[pscustomobject]@{
    CheckTimeUtc                       = (Get-Date).ToUniversalTime().ToString('o')
    KnownPersistenceFileExists         = $PersistenceFileExists
    KnownPersistenceSHA256             = $PersistenceHash
    PersistenceMatchesKnownPayload     = $PersistenceHash -eq $KnownPayloadHash
    KnownPersistenceAuthenticodeStatus = $PersistenceSignature
    GPLControlRunValue                 = $RunValue
    MatchingProcessCount               = $MatchingProcesses.Count
    MatchingStartupCommandCount        = $MatchingStartupCommands.Count
    MatchingScheduledTaskCount         = $MatchingScheduledTasks.Count
    RelevantDefenderDetectionCount     = $RelevantDefenderDetections.Count
    SuspiciousDefenderExclusionCount   = $SuspiciousDefenderExclusions.Count
    DefenderAntivirusEnabled           = if ($DefenderStatus) {
        $DefenderStatus.AntivirusEnabled
    } else {
        $null
    }
    DefenderRealTimeProtectionEnabled  = if ($DefenderStatus) {
        $DefenderStatus.RealTimeProtectionEnabled
    } else {
        $null
    }
    DefenderSignatureLastUpdated       = if ($DefenderStatus) {
        $DefenderStatus.AntivirusSignatureLastUpdated
    } else {
        $null
    }
} | Format-List

'KAIROS STAGE 0B.2 MATCHING PROCESSES'
$MatchingProcesses | Format-List
'KAIROS STAGE 0B.2 MATCHING STARTUP COMMANDS'
$MatchingStartupCommands | Format-List
'KAIROS STAGE 0B.2 MATCHING SCHEDULED TASKS'
$MatchingScheduledTasks | Format-List
'KAIROS STAGE 0B.2 RELEVANT DEFENDER DETECTIONS'
$RelevantDefenderDetections | Format-List
'KAIROS STAGE 0B.2 SUSPICIOUS DEFENDER EXCLUSIONS'
$SuspiciousDefenderExclusions | Format-List
```

Microsoft documents the read operations used above through the
[Defender PowerShell module](https://learn.microsoft.com/powershell/module/defender/),
[`Get-ItemProperty`](https://learn.microsoft.com/powershell/module/microsoft.powershell.management/get-itemproperty),
and
[`Get-CimInstance`](https://learn.microsoft.com/powershell/module/cimcmdlets/get-ciminstance).
The block does not update signatures, start a scan, stop a process, remove a threat, edit the
registry, change Defender settings, or write a file.

Return the complete titled output and state whether `USB-Explorer.exe` was ever intentionally
double-clicked or run: **yes**, **no**, or **unsure**. Any positive indicator or a **yes/unsure**
answer switches the next step to host isolation and a Microsoft Defender Offline scan. A clean
result plus a confirmed **no** permits KAIROS to request—but does not itself grant—explicit NTFS
format authorization.

### Stage 0C - NTFS volume preparation

Blocked. After Stage 0B.2, a reviewed host-safety decision, and explicit destructive-action
approval, KAIROS will issue a guarded PowerShell block that re-resolves and rechecks the exact disk
and partition before formatting only that partition as NTFS. It will not use `Clear-Disk`, delete
partitions, initialize the disk, or operate on another drive. After completion, KAIROS will record
the new NTFS volume identity and recheck capacity and health before route installation.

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

### Historical Stage 3 - first multi-year run card

At issuance, the first 574-partition acquisition remained blocked until Stage 2 was validated and a
separate exact run card was issued. The second independent multi-year acquisition could not begin
until the first batch had completed, remained unchanged, and passed independent validation. Both
later completed; this paragraph is not authority to rerun either acquisition.

## Holdout handling on the routed drive

The raw 574-partition UUID directory must remain intact because its batch manifest commits to the
complete tree. Do not move, rename, unzip, chart, or manually open final-holdout partitions
`p00522` through `p00573`.

Integrity validators were permitted to stream those partitions only for schema, hash, range,
ordering, book, and repeat-revision checks. Development and pre-holdout derived datasets remain
outside the raw tree and exclude those 52 final-holdout partitions. The later metadata-only SEALED
commitment was created and independently verified with `holdout_payload_read=false`; it remains
unchanged and does not authorize any further payload access.
