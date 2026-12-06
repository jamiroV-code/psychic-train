# Run the Pair Trading daily unlock and supply archive once (Phase 06 Stage 1), then exit.
#
#   powershell -NoProfile -ExecutionPolicy Bypass -File deploy\pair-trading\start-pair-archive.ps1 [-RepoRoot <path>] [-CacheRoot <path>] [-DryRun]
#
# Order: load the config -> resolve the code root and the cache root (the same as the API and the collector) -> run
# `api/scripts/pair_trading_archive_supply.py` once in the code root. -DryRun passes the one-shot's dry-run switch:
# it validates the curated files, prints the newest CoinGecko snapshot's age and the planned page checks, and
# writes nothing.
#
# Roots (go-live B-h; the same order as start-pair-collector.ps1 and deploy\run-perp-collector.ps1):
# - code root: -RepoRoot, else RepoRoot in the config, else the checkout that holds this script;
# - cache root: -CacheRoot, else CacheRoot in the config, else an inherited SCREENER_CACHE_ROOT, else api\data\cache
#   under the config's RepoRoot (the data checkout the live API reads), else under the code root.
# With neither parameter the result is what it was before B-h: the config decides.
#
# The one-shot reads the collector's encrypted CoinGecko store (Windows DPAPI, per user), so this runs as the same
# Windows user as the collector and the API, on the same cache root.
#
# NOT RUN: written and text-guarded in Stage 1; neither run nor registered before the merge (owner O-18, step
# S1-H7). Until then the owner runs the one-shot by hand from the Stage 1 worktree on the pilot cache root.
# See deploy\pair-trading\README-archive.md.
param(
    [string]$RepoRoot,
    [string]$CacheRoot,
    [switch]$DryRun
)

. "$PSScriptRoot\..\_common.ps1"

$config = Import-MySiteConfig -LogName 'pair-archive' -AllowMissingRepoRoot

$configuredRepoRoot = if ($config.ContainsKey('RepoRoot')) { [string]$config['RepoRoot'] } else { $null }
if (-not [string]::IsNullOrWhiteSpace($RepoRoot)) {
    $effectiveRepoRoot = $RepoRoot
} elseif (-not [string]::IsNullOrWhiteSpace($configuredRepoRoot)) {
    $effectiveRepoRoot = $configuredRepoRoot
} else {
    $effectiveRepoRoot = Split-Path -Parent (Split-Path -Parent $PSScriptRoot)
}

# The same cache as the API and the collector: the archive lives there and the CoinGecko store is read there.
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

$archiveArgs = @('run', '--project', 'api', 'python', 'api/scripts/pair_trading_archive_supply.py')
if ($DryRun) { $archiveArgs += '--dry-run' }

if ($DryRun) {
    Write-Host "DRY RUN (the one-shot writes nothing)"
    Write-Host "RepoRoot            = $effectiveRepoRoot"
    Write-Host "SCREENER_CACHE_ROOT = $effectiveCacheRoot"
    Write-Host "Demo key variable   = $(if ($env:PAIR_TRADING_COINGECKO_DEMO_KEY) { 'set' } else { 'not set' })"
    Write-Host "command             = $($config.UvPath) $($archiveArgs -join ' ')  (in $effectiveRepoRoot)"
}

Write-MySiteLog "Starting Pair Trading archive one-shot from $effectiveRepoRoot on cache root $effectiveCacheRoot"
Push-Location $effectiveRepoRoot
try {
    & $config.UvPath @archiveArgs
    $code = $LASTEXITCODE
} finally {
    Pop-Location
}
Write-MySiteLog "Pair Trading archive exited with code $code (0 done, 1 nothing written, 2 written with flagged items, 3 required source not approved)"
exit $code
