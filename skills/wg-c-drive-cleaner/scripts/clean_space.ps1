# clean_space.ps1 - Category-based C: drive cleaner with DRY-RUN DEFAULT.
# DRY-RUN (default): lists what WOULD be deleted. Pass -Execute to actually delete.
# Only deletes from a fixed whitelist of junk locations. Never touches user documents,
# source code, program files or Windows system files.
param(
    [string]$Categories = 'temp',
    [switch]$Execute,
    [int]$OlderThanDays = 0
)

$ErrorActionPreference = 'SilentlyContinue'
try { [Console]::OutputEncoding = [System.Text.Encoding]::UTF8 } catch {}
$script:Freed = [long]0
$script:Skipped = New-Object System.Collections.Generic.List[string]

$script:Deleted = 0

function Test-SkippableFileError($record) {
    $details = "$($record.FullyQualifiedErrorId) $($record.Exception.Message) $($record.ErrorDetails)"
    if ($details -match 'cancel|abort|denied by|approval|policy|threshold|guard|取消|审批|拦截|阈值|批量删除') {
        return $false
    }
    $exception = $record.Exception
    while ($exception) {
        if ($exception -is [UnauthorizedAccessException]) { return $true }
        if ($exception -is [IO.IOException] -and ($exception.HResult -band 0xffff) -in @(32,33)) {
            return $true
        }
        $exception = $exception.InnerException
    }
    return $false
}

function Get-FilesInTree([string]$Path) {
    # Stack-based enumeration. Skips junctions/symlinks to avoid loops.
    if (-not (Test-Path -LiteralPath $Path)) { return @() }
    $stack = New-Object System.Collections.Generic.Stack[string]
    $stack.Push($Path)
    $files = New-Object System.Collections.Generic.List[object]
    while ($stack.Count -gt 0) {
        $dir = $stack.Pop()
        $items = Get-ChildItem -LiteralPath $dir -Force -ErrorAction SilentlyContinue
        if (-not $items) { continue }
        foreach ($i in $items) {
            if ($i.PSIsContainer) {
                if (-not ($i.Attributes -band [System.IO.FileAttributes]::ReparsePoint)) {
                    $stack.Push($i.FullName)
                }
            } else {
                $files.Add($i)
            }
        }
    }
    return $files
}

function Remove-FileSet([string]$Cat, [object[]]$Files) {
    $cutoff = (Get-Date).AddDays(-$OlderThanDays)
    $total = [long]0
    $count = 0
    $selected = New-Object System.Collections.Generic.List[object]
    foreach ($f in $Files) {
        if ($OlderThanDays -gt 0 -and $f.LastWriteTime -gt $cutoff) { continue }
        $selected.Add($f)
    }
    $count = $selected.Count
    $mode = 'DRY-RUN (nothing deleted)'
    if ($Execute) { $mode = 'EXECUTE' }
    if ($count -eq 0) {
        Write-Host ("  [{0}] nothing to remove (0 files match)  [{1}]" -f $Cat, $mode)
        return [long]0
    }
    foreach ($f in $selected) {
        if (-not $Execute) {
            $total += $f.Length
            continue
        }
        try {
            Remove-Item -LiteralPath $f.FullName -Force -ErrorAction Stop
            if (Test-Path -LiteralPath $f.FullName -ErrorAction Stop) {
                throw "Deletion could not be verified for $($f.FullName). Stopping before attempting another file."
            }
        } catch {
            if (-not (Test-SkippableFileError $_)) { throw }
            $script:Skipped.Add("$($f.FullName): $($_.Exception.Message)")
            continue
        }
        $script:Deleted++
        $script:Freed += $f.Length
        $total += $f.Length
    }
    Write-Host ("  [{0}] {1:N1} MB, {2} candidate(s) [{3}]" -f $Cat, ($total/1MB), $count, $mode)
    $selected | Select-Object -First 10 | ForEach-Object { Write-Host ("      " + $_.FullName) }
    if ($count -gt 10) { Write-Host ("      ... and " + ($count - 10) + " more") }
    return $total
}

function Get-BrowserCacheFiles {
    $files = @()
    foreach ($root in @(
        (Join-Path $env:LOCALAPPDATA 'Google\Chrome\User Data'),
        (Join-Path $env:LOCALAPPDATA 'Microsoft\Edge\User Data'))) {
        if (-not (Test-Path -LiteralPath $root)) { continue }
        $profiles = Get-ChildItem -LiteralPath $root -Directory -Force -ErrorAction SilentlyContinue |
            Where-Object { $_.Name -eq 'Default' -or $_.Name -like 'Profile *' }
        foreach ($p in $profiles) {
            foreach ($sub in @('Cache','Code Cache','GPUCache')) {
                $dir = Join-Path $p.FullName $sub
                if (Test-Path -LiteralPath $dir) { $files += Get-FilesInTree $dir }
            }
        }
    }
    return $files
}

$drive = Get-PSDrive C
$before = $drive.Free
"=== C: DRIVE FREE BEFORE: {0:N2} GB ===" -f ($before/1GB)
"Mode: $(if ($Execute) { 'EXECUTE (real deletion)' } else { 'DRY-RUN (nothing deleted; pass -Execute to delete)' })"
if ($OlderThanDays -gt 0) { "Age filter: only files not modified in the last $OlderThanDays day(s)" }
""

$cats = $Categories.Split(',') | ForEach-Object { $_.Trim().ToLower() } | Where-Object { $_ }

$completed = New-Object System.Collections.Generic.List[string]
$notRun = New-Object System.Collections.Generic.List[string]
$interrupted = $null
$cat = $null
try {
    foreach ($cat in $cats) {
        switch ($cat) {
            'temp' {
                foreach ($p in @($env:TEMP, 'C:\Windows\Temp')) {
                    $files = Get-FilesInTree $p
                    $amount = Remove-FileSet "temp ($p)" $files
                    if (-not $Execute) { $script:Freed += $amount }
                }
            }
            'windows-update' {
                $amount = Remove-FileSet 'windows-update' (Get-FilesInTree 'C:\Windows\SoftwareDistribution\Download')
                    if (-not $Execute) { $script:Freed += $amount }
            }
            'crashdumps' {
                $amount = Remove-FileSet 'crashdumps' (Get-FilesInTree (Join-Path $env:LOCALAPPDATA 'CrashDumps'))
                    if (-not $Execute) { $script:Freed += $amount }
            }
            'dev-caches' {
                foreach ($p in @(
                    (Join-Path $env:LOCALAPPDATA 'pip\cache'),
                    (Join-Path $env:LOCALAPPDATA 'npm-cache'),
                    (Join-Path $env:APPDATA 'npm-cache'),
                    (Join-Path $env:USERPROFILE '.gradle\caches'),
                    (Join-Path $env:USERPROFILE '.m2\repository'),
                    (Join-Path $env:USERPROFILE '.nuget\packages'),
                    (Join-Path $env:USERPROFILE '.cargo\registry'),
                    (Join-Path $env:LOCALAPPDATA 'Yarn\Cache'))) {
                    $files = Get-FilesInTree $p
                    if ($files.Count -gt 0) {
                        $amount = Remove-FileSet 'dev-caches' $files
                        if (-not $Execute) { $script:Freed += $amount }
                    }
                }
            }
            'browser-cache' {
                $running = Get-Process chrome, msedge -ErrorAction SilentlyContinue
                if ($running -and $Execute) {
                    $notRun.Add($cat)
                    "  [browser-cache] SKIPPED: Chrome/Edge is running. Close browsers and retry."
                } else {
                    if ($running) { "  [browser-cache] NOTE: browser is running; dry-run list may include locked files." }
                    $amount = Remove-FileSet 'browser-cache' (Get-BrowserCacheFiles)
                    if (-not $Execute) { $script:Freed += $amount }
                }
            }
            'thumbnails' {
                $tc = Get-ChildItem (Join-Path $env:LOCALAPPDATA 'Microsoft\Windows\Explorer') -Filter 'thumbcache_*.db' -Force -ErrorAction SilentlyContinue
                $amount = Remove-FileSet 'thumbnails' $tc
                    if (-not $Execute) { $script:Freed += $amount }
            }
            'recyclebin' {
                $rb = 'C:\$Recycle.Bin'
                $files = Get-FilesInTree $rb
                $size = ($files | Measure-Object -Property Length -Sum).Sum
                if ($Execute) {
                    Clear-RecycleBin -DriveLetter C -Force -ErrorAction Stop
                    "  [recyclebin] EMPTIED C: recycle bin ({0:N0} MB)" -f ($size/1MB)
                } else {
                    "  [recyclebin] DRY-RUN: would empty C: recycle bin ({0:N0} MB). This permanently removes restore options." -f ($size/1MB)
                }
                $script:Freed += $size
            }
            default {
                $notRun.Add($cat)
                "  [$cat] UNKNOWN CATEGORY - ignored. See references/targets.md."
            }
        }
        if ($cat -notin $notRun) { $completed.Add($cat) }
    }
} catch {
    $interrupted = $_
}

""
if ($Execute) {
    "=== SUMMARY ==="
    "Status: $(if ($interrupted) { 'INTERRUPTED' } elseif ($script:Skipped.Count -or $notRun.Count) { 'PARTIAL' } else { 'COMPLETED' })"
    "Deleted files (excluding Recycle Bin): $script:Deleted"
    "Processed categories: $($completed -join ', ')"
    if ($interrupted) {
        "Interrupted category: $cat"
        "Reason: $($interrupted.Exception.Message)"
    }
    "Not run: $(($cats | Where-Object { $_ -notin $completed -and $_ -ne $(if ($interrupted) { $cat }) }) -join ', ')"
    "Estimated deleted size: {0:N2} GB" -f ($script:Freed/1GB)
    $after = (Get-PSDrive C).Free
    "Free space after: {0:N2} GB" -f ($after/1GB)
    "Observed free-space change: {0:N2} MB" -f (($after-$before)/1MB)
    if ($script:Skipped.Count -gt 0) {
        "Skipped files: $($script:Skipped.Count) file(s)"
        $script:Skipped | ForEach-Object { "      $_" }
    }
} else {
    "=== DRY-RUN SUMMARY ==="
    "Would reclaim: {0:N2} GB. Review the list above, then re-run with -Execute to delete." -f ($script:Freed/1GB)
}

if ($interrupted) { exit 1 }
if ($Execute -and ($script:Skipped.Count -or $notRun.Count)) { exit 2 }
