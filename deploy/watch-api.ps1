# OS multi-service watchdog for my_site (AC14, AC19).
#
#   powershell -NoProfile -ExecutionPolicy Bypass -File deploy\watch-api.ps1 [-DryRun]
#
# Probes GET /api/health (+ supervisor_heartbeat age), optional Web GET /, and optional
# Pair Trading collector heartbeat/task state via Python (`api.scripts.probe_api_health`).
# On failure past hysteresis (default 1 = immediate escalation), Python sends an urgent
# Telegram alert and prints `DOWN: <target>` markers; this script restarts only the down
# scheduled task(s), waits briefly, and re-runs the probe once so [RECOVERED] is emitted.
# All Telegram HTTP calls stay in Python.
param([switch]$DryRun)

. "$PSScriptRoot\_common.ps1"
Remove-Item Env:PAIR_TRADING_COINGECKO_DEMO_KEY -ErrorAction SilentlyContinue

$config = Import-MySiteConfig -LogName 'watch-api'
$ip = Wait-TailscaleIPv4 -Config $config

$configuredDataRoot = if ($config.ContainsKey('DataRoot')) { [string]$config['DataRoot'] } else { '' }
if (-not [string]::IsNullOrWhiteSpace($configuredDataRoot)) {
    $env:SCREENER_DATA_ROOT = $configuredDataRoot
}

$configuredCacheRoot = if ($config.ContainsKey('CacheRoot')) { [string]$config['CacheRoot'] } else { '' }
if (-not [string]::IsNullOrWhiteSpace($configuredCacheRoot)) {
    $effectiveCacheRoot = $configuredCacheRoot
} elseif (-not [string]::IsNullOrWhiteSpace([string]$env:SCREENER_DATA_ROOT)) {
    $effectiveCacheRoot = Join-Path ([string]$env:SCREENER_DATA_ROOT) 'cache'
} else {
    $effectiveCacheRoot = Join-Path $config.RepoRoot 'api\data\cache'
}
$env:SCREENER_CACHE_ROOT = $effectiveCacheRoot

$apiUrl = "http://${ip}:$($config.ApiPort)"
$webUrl = "http://${ip}:$($config.WebPort)"

function Build-WatchProbeArgs {
    param(
        [Parameter(Mandatory)][string]$ApiUrl,
        [Parameter(Mandatory)][string]$WebUrl,
        [Parameter(Mandatory)][string]$CacheRoot
    )
    $argsList = @(
        'run', '--project', 'api', '--frozen', 'python', '-m', 'api.scripts.probe_api_health',
        '--url', $ApiUrl,
        '--web-url', $WebUrl
    )
    $pairTask = Get-ScheduledTask -TaskName 'mysite-pair-collector' -ErrorAction SilentlyContinue
    if ($null -ne $pairTask) {
        $pairState = [string]$pairTask.State
        if ($pairState -ne 'Disabled') {
            $argsList += @('--pair-cache-root', $CacheRoot, '--pair-task-state', $pairState)
        }
    }
    return $argsList
}

$probeArgs = Build-WatchProbeArgs -ApiUrl $apiUrl -WebUrl $webUrl -CacheRoot $effectiveCacheRoot

if ($DryRun) {
    $pairTask = Get-ScheduledTask -TaskName 'mysite-pair-collector' -ErrorAction SilentlyContinue
    $pairInfo = if ($null -ne $pairTask) { [string]$pairTask.State } else { 'not registered' }
    Write-Host "DRY RUN (nothing probed or restarted)"
    Write-Host "probe_url              = $apiUrl"
    Write-Host "web_url                = $webUrl"
    Write-Host "pair_collector_task    = $pairInfo"
    Write-Host "pair_cache_root        = $effectiveCacheRoot"
    Write-Host "SCREENER_DATA_ROOT     = $(if ($env:SCREENER_DATA_ROOT) { $env:SCREENER_DATA_ROOT } else { '(default)' })"
    Write-Host "Telegram config source = $(Get-TelegramConfigSource) (not read in dry run)"
    Write-Host "command                = $($config.UvPath) $($probeArgs -join ' ')  (in $($config.RepoRoot))"
    exit 0
}

Import-TelegramConfig
Set-Location $config.RepoRoot

function Invoke-WatchProbe {
    param([string[]]$ProbeArgs)
    $lines = @()
    $exitCode = 1
    $prevEap = $ErrorActionPreference
    $ErrorActionPreference = 'Continue'
    try {
        $lines = @(& $config.UvPath @ProbeArgs 2>&1 | ForEach-Object {
            $line = [string]$_
            if (-not [string]::IsNullOrWhiteSpace($line)) {
                Write-MySiteLog $line
            }
            $line
        })
        $exitCode = $LASTEXITCODE
    } catch {
        Write-MySiteLog "Watchdog probe invocation error: $($_.Exception.Message)"
        $exitCode = 1
    } finally {
        $ErrorActionPreference = $prevEap
    }
    return [pscustomobject]@{
        Code = $exitCode
        Lines = $lines
    }
}

$probeResult = Invoke-WatchProbe -ProbeArgs $probeArgs
$probeLines = $probeResult.Lines
$code = $probeResult.Code

if ($code -ne 0) {
    $downApi = $probeLines -contains 'DOWN: api'
    $downWeb = $probeLines -contains 'DOWN: web'
    $downPair = $probeLines -contains 'DOWN: pair_collector'
    if (-not $downApi -and -not $downWeb -and -not $downPair) {
        $downApi = $true
    }

    if ($downApi) {
        Write-MySiteLog "API probe failed (exit $code); restarting scheduled task mysite-api."
        try {
            Stop-ScheduledTask -TaskName 'mysite-api' -ErrorAction SilentlyContinue
            Start-Sleep -Seconds 2
            # Stopping mysite-api via Task Scheduler does not always end a child uvicorn listener on ApiPort.
            Stop-ApiPortListener -Config $config -ListenIp $ip
            Start-Sleep -Seconds 1
            Start-ScheduledTask -TaskName 'mysite-api'
        } catch {
            Write-MySiteLog "Failed to restart mysite-api: $($_.Exception.Message)"
        }
    }

    # A web build (sync-main or the start-web self-repair) stops the server while it runs;
    # restarting mysite-web then would kill the build mid-way. Leave it to finish.
    if ($downWeb -and (Test-WebBuildLockHeld)) {
        Write-MySiteLog 'Web probe failed while a web build holds the build lock; not restarting mysite-web mid-build.'
        $downWeb = $false
    }

    if ($downWeb) {
        Write-MySiteLog "Web probe failed (exit $code); restarting scheduled task mysite-web."
        try {
            Stop-ScheduledTask -TaskName 'mysite-web' -ErrorAction SilentlyContinue
            Start-Sleep -Seconds 2
            $webPort = [int]$config.WebPort
            $webIds = @(Get-WebPortListenerIds -Port $webPort -LocalAddress $ip)
            foreach ($listenerId in $webIds) {
                if ($listenerId -le 4 -or $listenerId -eq $PID) { continue }
                Write-MySiteLog "WebPort ${webPort}: stopping listener PID $listenerId."
                Stop-Process -Id $listenerId -ErrorAction SilentlyContinue
            }
            $webFreeDeadline = (Get-Date).AddSeconds(10)
            while ((Get-Date) -lt $webFreeDeadline) {
                if (@(Get-WebPortListenerIds -Port $webPort -LocalAddress $ip).Count -eq 0) { break }
                Start-Sleep -Milliseconds 500
            }
            Start-ScheduledTask -TaskName 'mysite-web'
        } catch {
            Write-MySiteLog "Failed to restart mysite-web: $($_.Exception.Message)"
        }
    }

    if ($downPair) {
        Write-MySiteLog "Pair collector probe failed (exit $code); restarting scheduled task mysite-pair-collector."
        try {
            $pairTaskNow = Get-ScheduledTask -TaskName 'mysite-pair-collector' -ErrorAction SilentlyContinue
            if ($null -ne $pairTaskNow -and [string]$pairTaskNow.State -eq 'Running') {
                Stop-ScheduledTask -TaskName 'mysite-pair-collector' -ErrorAction SilentlyContinue
                Start-Sleep -Seconds 2
            }
            Start-ScheduledTask -TaskName 'mysite-pair-collector'
        } catch {
            Write-MySiteLog "Failed to restart mysite-pair-collector: $($_.Exception.Message)"
        }
    }

    Start-Sleep -Seconds 5
    # Allow restarted HTTP services a bounded window to finish binding before the single reprobe.
    $readyDeadline = (Get-Date).AddSeconds(30)
    while ((Get-Date) -lt $readyDeadline) {
        $apiReady = (-not $downApi) -or (@(Get-WebPortListenerIds -Port ([int]$config.ApiPort) -LocalAddress $ip).Count -gt 0)
        $webReady = (-not $downWeb) -or (@(Get-WebPortListenerIds -Port ([int]$config.WebPort) -LocalAddress $ip).Count -gt 0)
        if ($apiReady -and $webReady) { break }
        Start-Sleep -Seconds 1
    }

    $reprobeArgs = Build-WatchProbeArgs -ApiUrl $apiUrl -WebUrl $webUrl -CacheRoot $effectiveCacheRoot
    $reprobeResult = Invoke-WatchProbe -ProbeArgs $reprobeArgs
    $code = $reprobeResult.Code
}
exit $code
