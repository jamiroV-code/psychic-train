# OS dead-API watchdog for my_site (AC14, AC19).
#
#   powershell -NoProfile -ExecutionPolicy Bypass -File deploy\watch-api.ps1 [-DryRun]
#
# Probes GET /api/health and supervisor_heartbeat age via Python (`api.scripts.probe_api_health`).
# If unhealthy past hysteresis, Python sends Telegram escalation and exits non-zero; this script
# then restarts the `mysite-api` scheduled task cleanly. All Telegram HTTP calls stay in Python.
param([switch]$DryRun)

. "$PSScriptRoot\_common.ps1"
Remove-Item Env:PAIR_TRADING_COINGECKO_DEMO_KEY -ErrorAction SilentlyContinue

$config = Import-MySiteConfig -LogName 'watch-api'
$ip = Wait-TailscaleIPv4 -Config $config

$configuredDataRoot = if ($config.ContainsKey('DataRoot')) { [string]$config['DataRoot'] } else { '' }
if (-not [string]::IsNullOrWhiteSpace($configuredDataRoot)) {
    $env:SCREENER_DATA_ROOT = $configuredDataRoot
}

$apiUrl = "http://${ip}:$($config.ApiPort)"
$probeArgs = @('run', '--project', 'api', '--frozen', 'python', '-m', 'api.scripts.probe_api_health', '--url', $apiUrl)

if ($DryRun) {
    Write-Host "DRY RUN (nothing probed or restarted)"
    Write-Host "probe_url              = $apiUrl"
    Write-Host "SCREENER_DATA_ROOT     = $(if ($env:SCREENER_DATA_ROOT) { $env:SCREENER_DATA_ROOT } else { '(default)' })"
    Write-Host "Telegram config source = $(Get-TelegramConfigSource) (not read in dry run)"
    Write-Host "command                = $($config.UvPath) $($probeArgs -join ' ')  (in $($config.RepoRoot))"
    exit 0
}

Import-TelegramConfig
Set-Location $config.RepoRoot
& $config.UvPath @probeArgs
$code = $LASTEXITCODE

if ($code -ne 0) {
    Write-MySiteLog "API probe failed (exit $code); restarting scheduled task mysite-api."
    try {
        Stop-ScheduledTask -TaskName 'mysite-api' -ErrorAction SilentlyContinue
        Start-Sleep -Seconds 2
        # Stopping mysite-api via Task Scheduler does not always end a child uvicorn listener on ApiPort.
        Stop-ApiPortListener -Config $config
        Start-Sleep -Seconds 1
        Start-ScheduledTask -TaskName 'mysite-api'
    } catch {
        Write-MySiteLog "Failed to restart mysite-api: $($_.Exception.Message)"
        exit 1
    }
}
exit $code
