# scan_space.ps1 - READ-ONLY disk space scan for the Windows C: drive.
# Never deletes anything. Reports known cleanup targets, top dirs and optional large files.
param(
    [switch]$LargeFiles,
    [int]$TopN = 15
)

$ErrorActionPreference = 'SilentlyContinue'
try { [Console]::OutputEncoding = [System.Text.Encoding]::UTF8 } catch {}

function Get-TreeSize([string]$Path) {
    # Stack-based size calculation. Skips junctions/symlinks to avoid loops.
    if (-not (Test-Path -LiteralPath $Path)) { return -1 }
    $stack = New-Object System.Collections.Generic.Stack[string]
    $stack.Push($Path)
    $sum = [long]0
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
                $sum += $i.Length
            }
        }
    }
    return $sum
}

function Format-MB([long]$bytes) {
    if ($bytes -lt 0) { return '   N/A' }
    return ('{0,8:N0}' -f [math]::Round($bytes / 1MB))
}

$drive = Get-PSDrive C

# Get-PSDrive may report 0 for some drives; fall back to CIM for reliable size info.
$disk = Get-CimInstance Win32_LogicalDisk -Filter "DeviceID='C:'"
$diskSize = if ($disk) { $disk.Size } else { $drive.Used + $drive.Free }
$diskFree = if ($disk) { $disk.FreeSpace } else { $drive.Free }
$diskUsed = $diskSize - $diskFree

"=== C: DRIVE ==="
"Total: {0:N1} GB   Used: {1:N1} GB   FREE: {2:N1} GB" -f ($diskSize/1GB), ($diskUsed/1GB), ($diskFree/1GB)
""

"=== KNOWN CLEANUP TARGETS ==="
$targets = @(
    @{ Cat='temp';            Risk='GREEN';  Path=$env:TEMP },
    @{ Cat='temp';            Risk='GREEN';  Path='C:\Windows\Temp' },
    @{ Cat='windows-update';  Risk='GREEN';  Path='C:\Windows\SoftwareDistribution\Download' },
    @{ Cat='crashdumps';      Risk='GREEN';  Path=(Join-Path $env:LOCALAPPDATA 'CrashDumps') },
    @{ Cat='dev-caches';      Risk='YELLOW'; Path=(Join-Path $env:LOCALAPPDATA 'pip\cache') },
    @{ Cat='dev-caches';      Risk='YELLOW'; Path=(Join-Path $env:LOCALAPPDATA 'npm-cache') },
    @{ Cat='dev-caches';      Risk='YELLOW'; Path=(Join-Path $env:APPDATA 'npm-cache') },
    @{ Cat='dev-caches';      Risk='YELLOW'; Path=(Join-Path $env:USERPROFILE '.gradle\caches') },
    @{ Cat='dev-caches';      Risk='YELLOW'; Path=(Join-Path $env:USERPROFILE '.m2\repository') },
    @{ Cat='dev-caches';      Risk='YELLOW'; Path=(Join-Path $env:USERPROFILE '.nuget\packages') },
    @{ Cat='dev-caches';      Risk='YELLOW'; Path=(Join-Path $env:USERPROFILE '.cargo\registry') },
    @{ Cat='dev-caches';      Risk='YELLOW'; Path=(Join-Path $env:LOCALAPPDATA 'Yarn\Cache') },
    @{ Cat='browser-cache';   Risk='YELLOW'; Path=(Join-Path $env:LOCALAPPDATA 'Google\Chrome\User Data') },
    @{ Cat='browser-cache';   Risk='YELLOW'; Path=(Join-Path $env:LOCALAPPDATA 'Microsoft\Edge\User Data') },
    @{ Cat='thumbnails';      Risk='YELLOW'; Path=(Join-Path $env:LOCALAPPDATA 'Microsoft\Windows\Explorer') },
    @{ Cat='recyclebin';      Risk='YELLOW'; Path='C:\$Recycle.Bin' }
)
foreach ($t in $targets) {
    $sz = Get-TreeSize $t.Path
    "{0} MB  [{1}]  {2,-15} {3}" -f (Format-MB $sz), $t.Risk, $t.Cat, $t.Path
}
""
"=== INFO (system files, report only) ==="
foreach ($f in @('C:\hiberfil.sys','C:\pagefile.sys','C:\swapfile.sys')) {
    if (Test-Path -LiteralPath $f) {
        $item = Get-Item -LiteralPath $f -Force
        "{0} MB  {1}" -f (Format-MB $item.Length), $f
    }
}
""

"=== TOP $TopN DIRS UNDER LOCALAPPDATA ==="
$local = Get-ChildItem (Join-Path $env:LOCALAPPDATA '') -Directory -Force -ErrorAction SilentlyContinue |
    Where-Object { -not ($_.Attributes -band [System.IO.FileAttributes]::ReparsePoint) }
$rows = @()
foreach ($d in $local) {
    $s = Get-TreeSize $d.FullName
    if ($s -gt 0) { $rows += [PSCustomObject]@{ MB = [math]::Round($s/1MB); Path = $d.FullName } }
}
$rows | Sort-Object MB -Descending | Select-Object -First $TopN | ForEach-Object {
    "{0} MB  {1}" -f (Format-MB ($_.MB * 1MB)), $_.Path
}
""

if ($LargeFiles) {
    "=== LARGE FILES (>500MB) UNDER USER PROFILE (depth<=3, report only) ==="
    $skipNames = @('AppData')
    $rootDirs = Get-ChildItem $env:USERPROFILE -Directory -Force -ErrorAction SilentlyContinue |
        Where-Object { -not ($_.Attributes -band [System.IO.FileAttributes]::ReparsePoint) -and $skipNames -notcontains $_.Name }
    foreach ($d in $rootDirs) {
        $files = Get-ChildItem -LiteralPath $d.FullName -Recurse -File -Force -ErrorAction SilentlyContinue |
            Where-Object { $_.Length -gt 500MB }
        foreach ($f in $files) {
            "{0,8:N0} MB  {1}" -f ($f.Length/1MB), $f.FullName
        }
    }
}
