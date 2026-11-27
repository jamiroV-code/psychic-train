# Run the Pair Trading daily unlock and supply archive once (Phase 06 Stage 1), then exit.
#
#   powershell -NoProfile -ExecutionPolicy Bypass -File deploy\pair-trading\start-pair-archive.ps1 [-DryRun]
#
# Order: load the config -> use the same cache root as the API and the collector -> run
# `api/scripts/pair_trading_archive_supply.py` once in RepoRoot. -DryRun passes the one-shot's dry-run switch: it
# validates the curated files, prints the newest CoinGecko snapshot's age and the planned page checks, and writes
# nothing.
#
# The one-shot reads the collector's encrypted CoinGecko store (Windows DPAPI, per user), so this runs as the same
# Windows user as the collector and the API, on the same cache root.
#
# NOT RUN: written and text-guarded in Stage 1; neither run nor registered before the merge (owner O-18, step
# S1-H7). Until then the owner runs the one-shot by hand from the Stage 1 worktree on the pilot cache root.
# See deploy\pair-trading\README-archive.md.
param([switch]$DryRun)

. "$PSScriptRoot\..\_common.ps1"

$config = Import-MySiteConfig -LogName 'pair-archive'

# The same cache as the API and the collector: the archive lives there and the CoinGecko store is read there.
if ($config.CacheRoot) { $env:SCREENER_CACHE_ROOT = [string]$config.CacheRoot }

$archiveArgs = @('run', '--project', 'api', 'python', 'api/scripts/pair_trading_archive_supply.py')
if ($DryRun) { $archiveArgs += '--dry-run' }

if ($DryRun) {
    Write-Host "DRY RUN (the one-shot writes nothing)"
    Write-Host "SCREENER_CACHE_ROOT = $(if ($config.CacheRoot) { $config.CacheRoot } else { '(default: api\data\cache)' })"
    Write-Host "Demo key variable   = $(if ($env:PAIR_TRADING_COINGECKO_DEMO_KEY) { 'set' } else { 'not set' })"
    Write-Host "command             = $($config.UvPath) $($archiveArgs -join ' ')  (in $($config.RepoRoot))"
}

Write-MySiteLog "Starting Pair Trading archive one-shot"
Set-Location $config.RepoRoot
& $config.UvPath @archiveArgs
$code = $LASTEXITCODE
Write-MySiteLog "Pair Trading archive exited with code $code (0 done, 1 nothing written, 2 written with flagged items, 3 required source not approved)"
exit $code
