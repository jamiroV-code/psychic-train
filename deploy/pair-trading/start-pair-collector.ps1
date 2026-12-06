# Start the Pair Trading collector (bars and US-dollar conversion bars) as its own process, separate from the API.
#
#   powershell -NoProfile -ExecutionPolicy Bypass -File deploy\pair-trading\start-pair-collector.ps1 [-RepoRoot <path>] [-CacheRoot <path>] [-DryRun]
#
# Order: load the config -> resolve the code root and the cache root -> set the environment the collector checks ->
# run `python -m api.data.pair_trading.collector` in the code root, in the foreground until CTRL+C or the window
# closes. -DryRun prints what would run and exits 0 without starting anything.
#
# Roots (go-live B-h; the same order as deploy\run-perp-collector.ps1 and the perp-site API launcher):
# - code root: -RepoRoot, else RepoRoot in the config, else the checkout that holds this script;
# - cache root: -CacheRoot, else CacheRoot in the config, else an inherited SCREENER_CACHE_ROOT, else api\data\cache
#   under the config's RepoRoot (the data checkout the live API reads), else under the code root.
# With neither parameter the result is what it was before B-h: the config decides.
#
# One collector per PC: the single-instance lock and the venue budget ledger live under the cache root, so this
# launcher must use the same cache root as the API, and /api/pair-trading/collection reads this collector's
# heartbeat there. A collector started from another checkout with another cache root is not seen by this one.
#
# DRY-RUN ONLY: `-DryRun` ran on the owner's PC 2026-11-20 (Windows PowerShell 5.1: parsed, printed, exit 0;
# nothing started or registered); the -RepoRoot / -CacheRoot form ran only as -DryRun (2026-12-06). A real start
# or registration has not run; registration waits until Pair Trading is in the code the live site runs (owner O-18,
# B-h). See deploy\pair-trading\README-collector.md.
param(
    [string]$RepoRoot,
    [string]$CacheRoot,
    [switch]$DryRun
)

. "$PSScriptRoot\..\_common.ps1"

$config = Import-MySiteConfig -LogName 'pair-collector' -AllowMissingRepoRoot

$configuredRepoRoot = if ($config.ContainsKey('RepoRoot')) { [string]$config['RepoRoot'] } else { $null }
if (-not [string]::IsNullOrWhiteSpace($RepoRoot)) {
    $effectiveRepoRoot = $RepoRoot
} elseif (-not [string]::IsNullOrWhiteSpace($configuredRepoRoot)) {
    $effectiveRepoRoot = $configuredRepoRoot
} else {
    $effectiveRepoRoot = Split-Path -Parent (Split-Path -Parent $PSScriptRoot)
}

# The same cache as the API, so /api/pair-trading/collection reads this collector's heartbeat and ledger.
$configuredCacheRoot = if ($config.ContainsKey('CacheRoot')) { [string]$config['CacheRoot'] } else { $null }
$configuredDataRoot = if ($config.ContainsKey('DataRoot')) { [string]$config['DataRoot'] } else { $null }
$inheritedCacheRoot = $env:SCREENER_CACHE_ROOT
$inheritedDataRoot = $env:SCREENER_DATA_ROOT
if (-not [string]::IsNullOrWhiteSpace($CacheRoot)) {
    $effectiveCacheRoot = $CacheRoot
} elseif (-not [string]::IsNullOrWhiteSpace($configuredCacheRoot)) {
    $effectiveCacheRoot = $configuredCacheRoot
} elseif (-not [string]::IsNullOrWhiteSpace($configuredDataRoot)) {
    $env:SCREENER_DATA_ROOT = $configuredDataRoot
    $effectiveCacheRoot = Join-Path $configuredDataRoot 'cache'
} elseif (-not [string]::IsNullOrWhiteSpace($inheritedCacheRoot)) {
    $effectiveCacheRoot = $inheritedCacheRoot
} elseif (-not [string]::IsNullOrWhiteSpace($inheritedDataRoot)) {
    $effectiveCacheRoot = Join-Path $inheritedDataRoot 'cache'
} elseif (-not [string]::IsNullOrWhiteSpace($configuredRepoRoot)) {
    $effectiveCacheRoot = Join-Path $configuredRepoRoot 'api\data\cache'
} else {
    $effectiveCacheRoot = Join-Path $effectiveRepoRoot 'api\data\cache'
}
$env:SCREENER_CACHE_ROOT = $effectiveCacheRoot

# The collector's own switch, for this process only (exactly 1 starts it; the API never sets it).
$env:PAIR_TRADING_COLLECTOR = '1'

$collectorArgs = @('run', '--project', 'api', 'python', '-m', 'api.data.pair_trading.collector')

if ($DryRun) {
    Write-Host "DRY RUN (nothing started)"
    Write-Host "RepoRoot               = $effectiveRepoRoot"
    Write-Host "SCREENER_CACHE_ROOT    = $effectiveCacheRoot"
    Write-Host "PAIR_TRADING_COLLECTOR = $env:PAIR_TRADING_COLLECTOR"
    Write-Host "command                = $($config.UvPath) $($collectorArgs -join ' ')  (in $effectiveRepoRoot)"
    exit 0
}

Write-MySiteLog "Starting Pair Trading collector from $effectiveRepoRoot on cache root $effectiveCacheRoot"
Push-Location $effectiveRepoRoot
try {
    & $config.UvPath @collectorArgs
    $code = $LASTEXITCODE
} finally {
    Pop-Location
}
Write-MySiteLog "Pair Trading collector exited with code $code (0 stopped, 2 flag off, 3 another collector running, 4 start failed)"
exit $code
