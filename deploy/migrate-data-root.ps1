# Non-destructive robocopy data migration into external DataRoot (P15 + Pair Trading archive preservation).
#
#   powershell -NoProfile -ExecutionPolicy Bypass -File deploy\migrate-data-root.ps1 [-SourceRepoRoot <path>] [-TargetDataRoot <path>] [-DryRun]
#
# Preserves all original source files and timestamps (/COPY:DAT /DCOPY:T, critical for pair_trading/supply/archive).
# Preflight refuses if any mysite-* task is Running or if source/target paths cross a ReparsePoint (symlink/junction).
# Robocopy exit codes 0..7 succeed; 8+ fail.
param(
    [string]$SourceRepoRoot = '',
    [string]$TargetDataRoot = '',
    [switch]$DryRun
)

. "$PSScriptRoot\_common.ps1"
$script:MySiteLogName = 'migrate-data-root'

$config = Import-MySiteConfig -LogName 'migrate-data-root' -AllowMissingRepoRoot
$srcRepo = if (-not [string]::IsNullOrWhiteSpace($SourceRepoRoot)) { $SourceRepoRoot } elseif ($config.ContainsKey('RepoRoot') -and -not [string]::IsNullOrWhiteSpace([string]$config.RepoRoot)) { [string]$config.RepoRoot } else { Split-Path -Parent $PSScriptRoot }
$configuredDataRoot = if ($config.ContainsKey('DataRoot')) { [string]$config['DataRoot'] } else { '' }
$dstRoot = if (-not [string]::IsNullOrWhiteSpace($TargetDataRoot)) { $TargetDataRoot } elseif (-not [string]::IsNullOrWhiteSpace($configuredDataRoot)) { $configuredDataRoot } elseif (-not [string]::IsNullOrWhiteSpace([string]$env:SCREENER_DATA_ROOT)) { [string]$env:SCREENER_DATA_ROOT } else { Join-Path $script:MySiteHome 'data' }

function Assert-NoReparsePoint {
    param([Parameter(Mandatory)][string]$PathToCheck)
    $cur = [System.IO.Path]::GetFullPath($PathToCheck)
    while (-not [string]::IsNullOrWhiteSpace($cur)) {
        if (Test-Path -LiteralPath $cur) {
            $item = Get-Item -LiteralPath $cur -Force
            if (($item.Attributes -band [System.IO.FileAttributes]::ReparsePoint) -ne 0) {
                Write-MySiteLog "Refusing migration: path crosses a ReparsePoint (symlink or junction): $cur"
                exit 4
            }
        }
        $parent = Split-Path -Parent $cur
        if ($parent -eq $cur) { break }
        $cur = $parent
    }
}

# Preflight 1: require stopped mysite-* scheduled tasks and listeners (report-only in -DryRun)
$runningTasks = @(Get-ScheduledTask -TaskName 'mysite-*' -ErrorAction SilentlyContinue | Where-Object { $_.State -eq 'Running' })
if ($runningTasks.Count -gt 0) {
    $names = ($runningTasks | ForEach-Object { $_.TaskName }) -join ', '
    if ($DryRun) {
        Write-Host "DRY RUN PREFLIGHT: running mysite-* tasks detected (must stop before live migration): $names"
    } else {
        Write-MySiteLog "Refusing migration while scheduled tasks are running: $names. Stop all mysite-* tasks first."
        exit 3
    }
}
foreach ($portKey in 'ApiPort', 'WebPort') {
    if ($config.ContainsKey($portKey) -and $config[$portKey]) {
        $p = [int]$config[$portKey]
        $listeners = @(Get-WebPortListenerIds -Port $p)
        if ($listeners.Count -gt 0) {
            if ($DryRun) {
                Write-Host "DRY RUN PREFLIGHT: port $p active listener PID(s) $($listeners -join ', ') (must stop before live migration)"
            } else {
                Write-MySiteLog "Refusing migration while port $p has active listener PID(s): $($listeners -join ', ')."
                exit 3
            }
        }
    }
}

# Preflight 2: reject symlinks/junctions on source and destination trees
Assert-NoReparsePoint -PathToCheck $srcRepo
Assert-NoReparsePoint -PathToCheck $dstRoot

$srcCache = if (-not [string]::IsNullOrWhiteSpace($SourceRepoRoot)) { Join-Path $srcRepo 'api\data\cache' } elseif ($config.ContainsKey('CacheRoot') -and -not [string]::IsNullOrWhiteSpace([string]$config.CacheRoot)) { [string]$config.CacheRoot } else { Join-Path $srcRepo 'api\data\cache' }
Assert-NoReparsePoint -PathToCheck $srcCache

$dirCopies = @(
    @{ Name = 'cache'; Src = $srcCache; Dst = (Join-Path $dstRoot 'cache') },
    @{ Name = 'htf'; Src = (Join-Path $script:MySiteHome 'htf'); Dst = (Join-Path $dstRoot 'htf') },
    @{ Name = 'htf-budget'; Src = (Join-Path $script:MySiteHome 'htf-budget'); Dst = (Join-Path $dstRoot 'htf-budget') },
    @{ Name = 'direction'; Src = (Join-Path $script:MySiteHome 'direction'); Dst = (Join-Path $dstRoot 'direction') }
)

$fileCopies = @(
    @{ Name = 'watchlist'; Src = (Join-Path $srcRepo 'api\data\watchlist.json'); DstDir = $dstRoot; FileName = 'watchlist.json' },
    @{ Name = 'equities'; Src = (Join-Path $srcRepo 'api\data\equities.json'); DstDir = $dstRoot; FileName = 'equities.json' }
)

function Invoke-RobocopyDir {
    param([string]$Src, [string]$Dst, [switch]$ListOnly)
    if (-not (Test-Path -LiteralPath $Src)) {
        Write-Host "Skip missing source directory: $Src"
        return
    }
    Assert-NoReparsePoint -PathToCheck $Src
    if (-not $ListOnly -and -not (Test-Path -LiteralPath $Dst)) {
        New-Item -ItemType Directory -Force -Path $Dst | Out-Null
    }
    $rcArgs = @($Src, $Dst, '/E', '/COPY:DAT', '/DCOPY:T', '/XJ', '/XF', '*.lock', '*.tmp', '/XD', '.staging', '_collector', '/R:2', '/W:1')
    if ($ListOnly) { $rcArgs += '/L' }
    Write-Host "robocopy $($rcArgs -join ' ')"
    if ($ListOnly) { return }
    & robocopy @rcArgs | Out-Null
    $rc = $LASTEXITCODE
    if ($rc -ge 8) {
        Write-MySiteLog "robocopy failed (exit $rc) copying $Src -> $Dst"
        exit 5
    }
    Write-MySiteLog "robocopy ok (exit $rc): $Src -> $Dst"
}

if ($DryRun) {
    Write-Host "DRY RUN (no files copied; originals untouched)"
    Write-Host "SourceRepoRoot = $srcRepo"
    Write-Host "TargetDataRoot = $dstRoot"
    foreach ($d in $dirCopies) {
        Invoke-RobocopyDir -Src $d.Src -Dst $d.Dst -ListOnly
    }
    foreach ($f in $fileCopies) {
        if (Test-Path -LiteralPath $f.Src) {
            Write-Host "robocopy $(Split-Path -Parent $f.Src) $($f.DstDir) $($f.FileName) /COPY:DAT /DCOPY:T /R:2 /W:1 /L"
        } else {
            Write-Host "Skip missing source file: $($f.Src)"
        }
    }
    exit 0
}

New-Item -ItemType Directory -Force -Path $dstRoot | Out-Null
foreach ($d in $dirCopies) {
    Invoke-RobocopyDir -Src $d.Src -Dst $d.Dst
}
foreach ($f in $fileCopies) {
    if (Test-Path -LiteralPath $f.Src) {
        $srcDir = Split-Path -Parent $f.Src
        $rcArgs = @($srcDir, $f.DstDir, $f.FileName, '/COPY:DAT', '/DCOPY:T', '/R:2', '/W:1')
        & robocopy @rcArgs | Out-Null
        $rc = $LASTEXITCODE
        if ($rc -ge 8) {
            Write-MySiteLog "robocopy failed (exit $rc) copying $($f.Src) -> $($f.DstDir)"
            exit 5
        }
        Write-MySiteLog "robocopy ok (exit $rc): $($f.Src) -> $($f.DstDir)"
    }
}
Write-MySiteLog "Migration into $dstRoot complete (originals preserved)."
exit 0
