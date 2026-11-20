# Start the Pair Trading collector (bars and US-dollar conversion bars) as its own process, separate from the API.
#
#   powershell -NoProfile -ExecutionPolicy Bypass -File deploy\pair-trading\start-pair-collector.ps1 [-DryRun]
#
# Order: load the config -> set the environment the collector checks -> run
# `python -m api.data.pair_trading.collector` in the foreground until CTRL+C or the window closes.
# -DryRun prints what would run and exits 0 without starting anything.
#
# One collector per PC: the single-instance lock and the venue budget ledger live under the cache root, so this
# launcher uses the same cache root as the API (CacheRoot in the config, else api\data\cache in RepoRoot) and
# /api/pair-trading/collection reads this collector's heartbeat. A collector started from another checkout with
# another cache root is not seen by this one.
#
# DRY-RUN ONLY: `-DryRun` ran on the owner's PC 2026-11-20 (Windows PowerShell 5.1: parsed, printed, exit 0;
# nothing started or registered). A real start or registration has not run; registration waits until Phase 02
# is in the code the deployed checkout runs (owner O-18). See deploy\pair-trading\README-collector.md.
param([switch]$DryRun)

. "$PSScriptRoot\..\_common.ps1"

$config = Import-MySiteConfig -LogName 'pair-collector'

# The same cache as the API, so /api/pair-trading/collection reads this collector's heartbeat and ledger.
if ($config.CacheRoot) { $env:SCREENER_CACHE_ROOT = [string]$config.CacheRoot }

# The collector's own switch, for this process only (exactly 1 starts it; the API never sets it).
$env:PAIR_TRADING_COLLECTOR = '1'

$collectorArgs = @('run', '--project', 'api', 'python', '-m', 'api.data.pair_trading.collector')

if ($DryRun) {
    Write-Host "DRY RUN (nothing started)"
    Write-Host "SCREENER_CACHE_ROOT    = $(if ($config.CacheRoot) { $config.CacheRoot } else { '(default: api\data\cache)' })"
    Write-Host "PAIR_TRADING_COLLECTOR = $env:PAIR_TRADING_COLLECTOR"
    Write-Host "command                = $($config.UvPath) $($collectorArgs -join ' ')  (in $($config.RepoRoot))"
    exit 0
}

Write-MySiteLog "Starting Pair Trading collector"
Set-Location $config.RepoRoot
& $config.UvPath @collectorArgs
$code = $LASTEXITCODE
Write-MySiteLog "Pair Trading collector exited with code $code (0 stopped, 2 flag off, 3 another collector running, 4 start failed)"
exit $code
