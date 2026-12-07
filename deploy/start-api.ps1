# Start the my_site API bound to this PC's Tailscale IPv4 only.
#
#   powershell -NoProfile -ExecutionPolicy Bypass -File deploy\start-api.ps1 [-DryRun]
#
# Order: wait for the Tailscale address -> stage A pull (if AutoPull) -> set the
# environment the API reads at import -> run the API in the foreground (no reload).
# -DryRun prints what would run and exits 0 without starting anything.
#
# UNVERIFIED IN CI: written without PowerShell available; see deploy\README.md steps B5/B6.
param([switch]$DryRun)

. "$PSScriptRoot\_common.ps1"
Remove-Item Env:PAIR_TRADING_COINGECKO_DEMO_KEY -ErrorAction SilentlyContinue

$config = Import-MySiteConfig -LogName 'api'
$ip = Wait-TailscaleIPv4 -Config $config

if ($config.AutoPull -and -not $DryRun) {
    Invoke-StageAPull -Config $config
}

# The API reads these at import, so they must be in the process environment first.
$origins = @("http://${ip}:$($config.WebPort)") + @($config.ExtraCorsOrigins | Where-Object { $_ })
$env:SCREENER_CORS_ORIGINS = ($origins -join ',')
$configuredDataRoot = if ($config.ContainsKey('DataRoot')) { [string]$config['DataRoot'] } else { '' }
if (-not [string]::IsNullOrWhiteSpace($configuredDataRoot)) {
    $effectiveDataRoot = $configuredDataRoot
    $env:SCREENER_DATA_ROOT = $effectiveDataRoot
} elseif (-not [string]::IsNullOrWhiteSpace([string]$env:SCREENER_DATA_ROOT)) {
    $effectiveDataRoot = [string]$env:SCREENER_DATA_ROOT
} else {
    $effectiveDataRoot = ''
}

if (-not [string]::IsNullOrWhiteSpace([string]$config.CacheRoot)) {
    $effectiveCacheRoot = [string]$config.CacheRoot
} elseif (-not [string]::IsNullOrWhiteSpace($effectiveDataRoot)) {
    $effectiveCacheRoot = Join-Path $effectiveDataRoot 'cache'
} elseif (-not [string]::IsNullOrWhiteSpace([string]$env:SCREENER_CACHE_ROOT)) {
    $effectiveCacheRoot = [string]$env:SCREENER_CACHE_ROOT
} else {
    $effectiveCacheRoot = Join-Path $config.RepoRoot 'api\data\cache'
}
$env:SCREENER_CACHE_ROOT = $effectiveCacheRoot
if ($config.WatchlistPath) { $env:SCREENER_WATCHLIST_PATH = [string]$config.WatchlistPath }

# `python -m uvicorn`, NOT `uvicorn` -- verified on the user's Windows PC 01-10-26.
# `uv run --project api uvicorn ...` fails there with "uv trampoline failed to canonicalize
# script path": uv installs console scripts as Windows trampoline .exe shims, and launching that
# shim through `uv run` could not resolve its own path. Going through the module entry point skips
# the shim entirely and works. Same process, same binding -- this is a launcher-only change.
# Pinned by api/tests/deploy/test_deploy_config_shape.py so it cannot regress.
$apiArgs = @('run', '--project', 'api', 'python', '-m', 'uvicorn', 'api.main:app', '--host', $ip, '--port', [string]$config.ApiPort, '--workers', '1')

if ($DryRun) {
    Write-Host "DRY RUN (nothing started)"
    Write-Host "host                    = $ip"
    Write-Host "port                    = $($config.ApiPort)"
    Write-Host "SCREENER_CORS_ORIGINS   = $env:SCREENER_CORS_ORIGINS"
    Write-Host "SCREENER_DATA_ROOT      = $(if ($effectiveDataRoot) { $effectiveDataRoot } else { '(default: user-local data root)' })"
    Write-Host "SCREENER_CACHE_ROOT     = $effectiveCacheRoot"
    Write-Host "SCREENER_WATCHLIST_PATH = $(if ($config.WatchlistPath) { $config.WatchlistPath } else { '(default: api\data\watchlist.json)' })"
    Write-Host "AutoPull                = $($config.AutoPull) (skipped in dry run)"
    Write-Host "LSE key source          = $(Get-LseKeySource) (not read in dry run)"
    Write-Host "Telegram config source  = $(Get-TelegramConfigSource) (not read in dry run)"
    Write-Host "command                 = $($config.UvPath) $($apiArgs -join ' ')  (in $($config.RepoRoot))"
    exit 0
}

# LSE_API_KEY: kept if already set, else decrypted from the DPAPI key file (set-lse-key.ps1).
Import-LseApiKey
# Telegram config: kept if already set, else decrypted from the DPAPI file (set-telegram-key.ps1).
Import-TelegramConfig

Stop-ApiPortListener -Config $config -ListenIp $ip

Write-MySiteLog "Starting API on ${ip}:$($config.ApiPort); CORS origins: $env:SCREENER_CORS_ORIGINS"
Set-Location $config.RepoRoot
$env:PYTHONUNBUFFERED = '1'
$tail = New-Object 'System.Collections.Generic.Queue[string]'
$prevEap = $ErrorActionPreference
$ErrorActionPreference = 'Continue'
$code = 0
try {
    & $config.UvPath @apiArgs 2>&1 | ForEach-Object {
        $line = [string]$_
        Write-Host $line
        if ($tail.Count -ge 20) { $null = $tail.Dequeue() }
        $tail.Enqueue($line)
    }
    $code = $LASTEXITCODE
} finally {
    $ErrorActionPreference = $prevEap
}
if ($code -ne 0 -and $tail.Count -gt 0) {
    Write-MySiteLog ('API exit tail: ' + (($tail.ToArray()) -join ' | '))
}
Write-MySiteLog "API process exited with code $code"
exit $code
