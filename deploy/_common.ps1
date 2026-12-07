# Shared helpers for the my_site launchers. Dot-source it: . "$PSScriptRoot\_common.ps1"
#
# UNVERIFIED IN CI: this file was written in a container with no PowerShell. Parse it on the
# PC first (deploy\README.md, step B5) before trusting it.

Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'

$script:MySiteHome = Join-Path $env:LOCALAPPDATA 'my_site'
$script:MySiteConfigPath = Join-Path $script:MySiteHome 'deploy.psd1'
$script:MySiteLogDir = Join-Path $script:MySiteHome 'logs'
$script:MySiteLogName = 'deploy'

function Write-MySiteLog {
    param([Parameter(Mandatory)][string]$Message)
    if (-not (Test-Path $script:MySiteLogDir)) {
        New-Item -ItemType Directory -Force -Path $script:MySiteLogDir | Out-Null
    }
    $logPath = Join-Path $script:MySiteLogDir "$($script:MySiteLogName).log"
    $maxLogBytes = 5242880
    if (Test-Path -LiteralPath $logPath) {
        try {
            $info = Get-Item -LiteralPath $logPath -ErrorAction Stop
            if ($info.Length -ge $maxLogBytes) {
                for ($i = 5; $i -ge 1; $i--) {
                    $src = if ($i -eq 1) { $logPath } else { "$logPath.$($i - 1)" }
                    $dst = "$logPath.$i"
                    if (Test-Path -LiteralPath $src) {
                        for ($tryIdx = 0; $tryIdx -lt 3; $tryIdx++) {
                            try {
                                Move-Item -LiteralPath $src -Destination $dst -Force -ErrorAction Stop
                                break
                            } catch {
                                Start-Sleep -Milliseconds 50
                            }
                        }
                    }
                }
            }
        } catch {
            # Best-effort rotation; never fail logging if file handle is transiently held.
        }
    }
    $line = '{0} [{1}] {2}' -f (Get-Date -Format 'yyyy-MM-ddTHH:mm:ssK'), $script:MySiteLogName, $Message
    for ($tryWrite = 0; $tryWrite -lt 3; $tryWrite++) {
        try {
            Add-Content -Path $logPath -Value $line -ErrorAction Stop
            break
        } catch {
            if ($tryWrite -eq 2) { break }
            Start-Sleep -Milliseconds 50
        }
    }
    Write-Host $line
}

function Import-MySiteConfig {
    param([string]$LogName = 'deploy', [switch]$AllowMissingRepoRoot)
    $script:MySiteLogName = $LogName
    if (-not (Test-Path $script:MySiteConfigPath)) {
        Write-MySiteLog "Config file not found: $($script:MySiteConfigPath). Copy deploy\config.example.psd1 there and edit it (deploy\README.md, step B4)."
        exit 2
    }
    $config = Import-PowerShellDataFile -Path $script:MySiteConfigPath
    foreach ($key in 'RepoRoot', 'UvPath', 'PnpmPath', 'TailscaleExe', 'ApiPort', 'WebPort', 'MaxWaitSeconds') {
        if ($key -eq 'RepoRoot' -and $AllowMissingRepoRoot) {
            continue
        }
        if (-not $config.ContainsKey($key) -or [string]::IsNullOrWhiteSpace([string]$config[$key])) {
            Write-MySiteLog "Config key '$key' is missing or empty in $($script:MySiteConfigPath)."
            exit 2
        }
    }
    return $config
}

function Test-TailscaleIPv4 {
    # Accept only an IPv4 inside Tailscale's range, 100.64.0.0/10 (100.64.0.0 - 100.127.255.255).
    param([string]$Candidate)
    $ip = $null
    if (-not [System.Net.IPAddress]::TryParse($Candidate.Trim(), [ref]$ip)) { return $false }
    if ($ip.AddressFamily -ne [System.Net.Sockets.AddressFamily]::InterNetwork) { return $false }
    $bytes = $ip.GetAddressBytes()
    return ($bytes[0] -eq 100) -and ($bytes[1] -ge 64) -and ($bytes[1] -le 127)
}

function Wait-TailscaleIPv4 {
    # Bounded wait: poll `tailscale ip -4` every 5 seconds until a 100.64.0.0/10 IPv4 appears
    # or MaxWaitSeconds passes. On timeout, log and exit non-zero (Task Scheduler retries).
    param([Parameter(Mandatory)][hashtable]$Config)
    $deadline = (Get-Date).AddSeconds([int]$Config.MaxWaitSeconds)
    while ($true) {
        try {
            $lines = & $Config.TailscaleExe ip -4 2>$null
            foreach ($line in @($lines)) {
                if ($line -and (Test-TailscaleIPv4 -Candidate ([string]$line))) {
                    return ([string]$line).Trim()
                }
            }
        } catch {
            # Tailscale not running or logged out yet; keep waiting until the deadline.
        }
        if ((Get-Date) -ge $deadline) {
            Write-MySiteLog "Timed out waiting for Tailscale IP after $($Config.MaxWaitSeconds)s. Is Tailscale running and signed in?"
            exit 3
        }
        Start-Sleep -Seconds 5
    }
}

function Invoke-StageAPull {
    # Stage A auto-resume: a single fast-forward-only pull. Never fatal: any failure
    # (no network, local edits, divergence, no upstream) is logged and the app still starts
    # on the code it already has. Never touches any parquet cache.
    param([Parameter(Mandatory)][hashtable]$Config)
    try {
        $output = & git -C $Config.RepoRoot pull --ff-only 2>&1
        if ($LASTEXITCODE -eq 0) {
            Write-MySiteLog "Stage A: git pull --ff-only ok. $($output -join ' ')"
        } else {
            Write-MySiteLog "Stage A: git pull --ff-only refused (exit $LASTEXITCODE), starting on current code. $($output -join ' ')"
        }
    } catch {
        Write-MySiteLog "Stage A: git pull --ff-only failed, starting on current code. $($_.Exception.Message)"
    }
}

function Get-WebPortListenerIds {
    # Unique PIDs listening on a local TCP port, optionally scoped by LocalAddress or excluding
    # loopback addresses. Nothing returned means the port is free. SilentlyContinue keeps a
    # no-match quiet under the global Stop preference; a real failure is thrown to the caller.
    param(
        [Parameter(Mandatory)][int]$Port,
        [string]$LocalAddress = '',
        [switch]$ExcludeLoopback
    )
    $ids = @()
    try {
        $conns = @(Get-NetTCPConnection -State Listen -LocalPort $Port -ErrorAction SilentlyContinue)
    } catch {
        throw ('Get-NetTCPConnection failed: ' + $_.Exception.Message)
    }
    foreach ($conn in $conns) {
        if ($null -eq $conn) { continue }
        $addr = [string]$conn.LocalAddress
        if ($LocalAddress -and $addr -ne $LocalAddress) { continue }
        if ($ExcludeLoopback) {
            $parsed = $null
            if ([System.Net.IPAddress]::TryParse($addr, [ref]$parsed) -and [System.Net.IPAddress]::IsLoopback($parsed)) {
                continue
            }
        }
        $ids += [int]$conn.OwningProcess
    }
    return @($ids | Sort-Object -Unique)
}

function Stop-WebPortListener {
    # Stop whatever listens on the configured web port, by PID only, then wait (bounded) for
    # the port to clear. Refuses System/Idle (PID 4 or less) and this script itself. Any
    # failure is fail-closed: log and exit 5. With -ReportOnly nothing is stopped or logged
    # to the file; it only prints what would happen and never exits.
    param(
        [Parameter(Mandatory)][hashtable]$Config,
        [switch]$ReportOnly
    )
    $port = 0
    $valid = [int]::TryParse([string]$Config.WebPort, [ref]$port)
    if (-not $valid -or $port -lt 1 -or $port -gt 65535 -or [string]$port -eq [string]$Config.ApiPort) {
        $message = "WebPort $($Config.WebPort) is not a usable port: it must be 1-65535 and differ from ApiPort."
        if ($ReportOnly) { Write-Host "DRY RUN: $message" } else { Write-MySiteLog $message }
        exit 2
    }
    try {
        $ids = @(Get-WebPortListenerIds -Port $port)
    } catch {
        $reason = $_.Exception.Message
        if ($ReportOnly) {
            Write-Host "DRY RUN: cannot list listeners: $reason"
            return
        }
        Write-MySiteLog "Port ${port}: cannot list listeners, not continuing: $reason"
        exit 5
    }
    if ($ids.Count -eq 0) {
        if ($ReportOnly) {
            Write-Host "DRY RUN: port $port is free; nothing would be stopped."
        } else {
            Write-MySiteLog "Port ${port}: nothing listening; nothing to stop."
        }
        return
    }
    foreach ($listenerId in $ids) {
        $name = '(unknown)'
        $proc = Get-Process -Id $listenerId -ErrorAction SilentlyContinue
        if ($null -ne $proc) { $name = [string]$proc.ProcessName }
        if ($listenerId -le 4 -or $listenerId -eq $PID) {
            if ($ReportOnly) {
                Write-Host "DRY RUN: would refuse to stop PID $listenerId (protected)"
                continue
            }
            Write-MySiteLog "Port ${port}: PID $listenerId ($name) is protected; refusing to stop it."
            exit 5
        }
        if ($ReportOnly) {
            Write-Host "DRY RUN: would stop PID $listenerId ($name) listening on port $port (nothing stopped)."
            continue
        }
        Write-MySiteLog "Port ${port}: stopping PID $listenerId ($name) listening on it."
        try {
            Stop-Process -Id $listenerId -ErrorAction Stop
        } catch {
            $reason = $_.Exception.Message
            $still = Get-Process -Id $listenerId -ErrorAction SilentlyContinue
            if ($null -ne $still) {
                Write-MySiteLog "Port ${port}: could not stop PID ${listenerId}: $reason."
                exit 5
            }
        }
    }
    if ($ReportOnly) { return }
    $deadline = (Get-Date).AddSeconds(10)
    while ($true) {
        try {
            $left = @(Get-WebPortListenerIds -Port $port)
        } catch {
            Write-MySiteLog "Port ${port}: cannot list listeners, not continuing: $($_.Exception.Message)"
            exit 5
        }
        if ($left.Count -eq 0) { break }
        if ((Get-Date) -ge $deadline) {
            Write-MySiteLog "Port ${port}: still in use after 10s; not continuing."
            exit 5
        }
        Start-Sleep -Milliseconds 500
    }
    Write-MySiteLog "Port ${port}: free."
}

function Get-WebBuildMarkerPath {
    # Inside the build output: every next build clears it, and git already ignores it.
    # Absolute, because the stale check runs before any Set-Location.
    param([Parameter(Mandatory)][hashtable]$Config)
    return (Join-Path $Config.RepoRoot 'web\.next\static\build-marker.json')
}

function Get-WebBuildIdPath {
    param([Parameter(Mandatory)][hashtable]$Config)
    return (Join-Path $Config.RepoRoot 'web\.next\BUILD_ID')
}

function Get-ShortSha {
    param([string]$Sha)
    if ($null -eq $Sha) { return '' }
    $text = $Sha.Trim()
    if ($text.Length -gt 7) { return $text.Substring(0, 7) }
    return $text
}

function ConvertTo-MySiteEpoch {
    # Whole UTC seconds since 1970, floored (file times have 100 ns resolution).
    param([Parameter(Mandatory)][DateTime]$Utc)
    $origin = New-Object DateTime 1970, 1, 1, 0, 0, 0, ([DateTimeKind]::Utc)
    return [int64][Math]::Floor(($Utc - $origin).TotalSeconds)
}

function Invoke-MySiteGit {
    # One read-only git call in the repo: git -C RepoRoot <GitArgs>. Returns the output lines
    # and throws when git is missing or exits non-zero. Stderr is left alone on purpose: under
    # the global Stop preference, PowerShell 5.1 turns redirected stderr text into an error.
    param(
        [Parameter(Mandatory)][hashtable]$Config,
        [Parameter(Mandatory)][string[]]$GitArgs
    )
    $out = @(& git -C $Config.RepoRoot @GitArgs)
    if ($LASTEXITCODE -ne 0) {
        throw ('git ' + ($GitArgs -join ' ') + ' exited with code ' + $LASTEXITCODE)
    }
    return $out
}

function Remove-WebBuildMarker {
    # Called before a build: a failed or running build must leave no marker behind.
    param([Parameter(Mandatory)][hashtable]$Config)
    $markerPath = Get-WebBuildMarkerPath -Config $Config
    if (Test-Path -LiteralPath $markerPath) {
        Remove-Item -LiteralPath $markerPath
        Write-MySiteLog 'Build marker removed before the build.'
    }
}

function Write-WebBuildMarker {
    # Called only after a successful build, as the last step. Records what was built so
    # start-web.ps1 can refuse a stale build. Nothing secret goes in it. Any failure: exit 7.
    param([Parameter(Mandatory)][hashtable]$Config)
    $now = [DateTime]::UtcNow
    $epoch = ConvertTo-MySiteEpoch -Utc $now
    $markerPath = Get-WebBuildMarkerPath -Config $Config
    $buildIdPath = Get-WebBuildIdPath -Config $Config
    try {
        if (-not (Test-Path -LiteralPath $buildIdPath)) { throw 'BUILD_ID not found after the build' }
        $buildId = ([System.IO.File]::ReadAllText($buildIdPath)).Trim()
        $commit = ([string](@(Invoke-MySiteGit -Config $Config -GitArgs @('rev-parse', 'HEAD'))[0])).Trim()
        $webTree = ([string](@(Invoke-MySiteGit -Config $Config -GitArgs @('rev-parse', 'HEAD:web'))[0])).Trim()
        $changes = @(Invoke-MySiteGit -Config $Config -GitArgs @('status', '--porcelain', '--', 'web') | Where-Object { $_ })
        if (-not $buildId -or -not $commit -or -not $webTree) { throw 'empty BUILD_ID or git output' }
        $marker = [ordered]@{
            schema         = 1
            commit         = $commit
            web_tree       = $webTree
            dirty          = ($changes.Count -gt 0)
            build_id       = $buildId
            built_at_epoch = $epoch
            built_at_utc   = $now.ToString('yyyy-MM-ddTHH:mm:ss', [System.Globalization.CultureInfo]::InvariantCulture) + 'Z'
        }
        $json = ConvertTo-Json -InputObject $marker -Compress
        $markerDir = Split-Path -Parent $markerPath
        if (-not (Test-Path -LiteralPath $markerDir)) {
            New-Item -ItemType Directory -Path $markerDir | Out-Null
        }
        [System.IO.File]::WriteAllText($markerPath, $json, (New-Object System.Text.UTF8Encoding($false)))
    } catch {
        Write-MySiteLog "Build marker not written: $($_.Exception.Message)"
        exit 7
    }
    Write-MySiteLog "Build marker written: commit $(Get-ShortSha $commit) web tree $(Get-ShortSha $webTree) build id $buildId"
}

function Test-WebBuildFresh {
    # Refuse to start a missing or stale build. First failing check wins: marker present,
    # marker readable, build output matches it, git readable, web/ tree unchanged, no tracked
    # web file newer than the build. HEAD alone moving is only a note. Refusal: exit 4.
    # With -ReportOnly it prints the result and returns; it never exits.
    # With -PassThru it returns $false instead of exiting 4, and $true when the build is current.
    param(
        [Parameter(Mandatory)][hashtable]$Config,
        [switch]$ReportOnly,
        [switch]$PassThru
    )
    $reason = $null
    $marker = $null
    $headCommit = ''
    $webTree = ''
    $notes = @()
    $markerPath = Get-WebBuildMarkerPath -Config $Config
    $buildIdPath = Get-WebBuildIdPath -Config $Config
    if (-not (Test-Path -LiteralPath $markerPath)) {
        $reason = 'no build marker'
    }
    if ($null -eq $reason) {
        try {
            $marker = [System.IO.File]::ReadAllText($markerPath) | ConvertFrom-Json
            $names = @($marker.PSObject.Properties | ForEach-Object { $_.Name })
            foreach ($field in 'schema', 'commit', 'web_tree', 'dirty', 'build_id', 'built_at_epoch') {
                if ($names -notcontains $field) { throw ('missing field ' + $field) }
            }
        } catch {
            $reason = 'build marker unreadable'
        }
    }
    if ($null -eq $reason) {
        $currentBuildId = ''
        if (Test-Path -LiteralPath $buildIdPath) {
            $currentBuildId = ([System.IO.File]::ReadAllText($buildIdPath)).Trim()
        }
        if (-not $currentBuildId -or $currentBuildId -ne [string]$marker.build_id) {
            $reason = 'build output missing or differs from the marker'
        }
    }
    if ($null -eq $reason) {
        try {
            $headCommit = ([string](@(Invoke-MySiteGit -Config $Config -GitArgs @('rev-parse', 'HEAD'))[0])).Trim()
            $webTree = ([string](@(Invoke-MySiteGit -Config $Config -GitArgs @('rev-parse', 'HEAD:web'))[0])).Trim()
            if (-not $headCommit -or -not $webTree) { throw 'empty git output' }
        } catch {
            $reason = 'cannot read git state'
        }
    }
    if ($null -eq $reason -and $webTree -ne [string]$marker.web_tree) {
        $builtTree = Get-ShortSha ([string]$marker.web_tree)
        $currentTree = Get-ShortSha $webTree
        $reason = "web/ sources changed since the build (built tree $builtTree, current $currentTree)"
    }
    if ($null -eq $reason) {
        $files = @()
        try {
            $files = @(Invoke-MySiteGit -Config $Config -GitArgs @('-c', 'core.quotepath=off', 'ls-files', '--', 'web'))
        } catch {
            $reason = 'cannot read git state'
        }
        $builtAt = [int64][Math]::Floor([double]$marker.built_at_epoch)
        $newest = [int64]0
        $newestPath = ''
        foreach ($relative in $files) {
            if (-not $relative) { continue }
            $full = Join-Path $Config.RepoRoot ([string]$relative)
            if (-not [System.IO.File]::Exists($full)) { continue }
            $written = ConvertTo-MySiteEpoch -Utc ([System.IO.File]::GetLastWriteTimeUtc($full))
            if ($written -gt $newest) {
                $newest = $written
                $newestPath = [string]$relative
            }
        }
        if ($null -eq $reason -and $newest -gt $builtAt) {
            $reason = "tracked web file newer than the build: $newestPath"
        }
    }
    if ($null -ne $reason) {
        $line = "Stale build: $reason. Run deploy\build-web.ps1, then start again."
        if ($ReportOnly) {
            Write-Host "DRY RUN: $line"
            return
        }
        Write-MySiteLog $line
        if ($PassThru) { return $false }
        exit 4
    }
    if ($headCommit -ne [string]$marker.commit) {
        $notes += "Note: HEAD $(Get-ShortSha $headCommit) differs from the build commit $(Get-ShortSha ([string]$marker.commit)); web/ is unchanged."
    }
    if ($marker.dirty -eq $true) {
        $notes += 'Note: built from uncommitted web/ changes.'
    }
    $result = @("Build is current: commit $(Get-ShortSha ([string]$marker.commit)) web tree $(Get-ShortSha $webTree) build id $($marker.build_id)") + $notes
    foreach ($text in $result) {
        if ($ReportOnly) { Write-Host "DRY RUN: $text" } else { Write-MySiteLog $text }
    }
    if ($PassThru) { return $true }
}

function Test-WebBuildLockHeld {
    # True while a web build holds the build lock (Invoke-LockedWebBuild). Never throws.
    $lockPath = Join-Path $script:MySiteHome 'web-build.lock'
    if (-not (Test-Path -LiteralPath $lockPath)) { return $false }
    try {
        $probe = [System.IO.File]::Open($lockPath, [System.IO.FileMode]::Open, [System.IO.FileAccess]::ReadWrite, [System.IO.FileShare]::None)
        $probe.Dispose()
        return $false
    } catch {
        return $true
    }
}

function Invoke-LockedWebBuild {
    # Run deploy\build-web.ps1 under an exclusive lock file, so two builds never overlap.
    # -OncePerTree (watchdog self-repair): at most one attempt per web/ tree hash. The attempted
    # tree is recorded BEFORE building, so a crashed or failing build is never retried in a loop.
    # Returns 'ok' (build exited 0), 'failed' (build ran and failed) or 'skipped' (lock busy,
    # tree already attempted, or git unreadable). Never exits.
    param(
        [Parameter(Mandatory)][hashtable]$Config,
        [switch]$OncePerTree
    )
    if (-not (Test-Path $script:MySiteHome)) { New-Item -ItemType Directory -Force -Path $script:MySiteHome | Out-Null }
    $lockPath = Join-Path $script:MySiteHome 'web-build.lock'
    $attemptPath = Join-Path $script:MySiteHome 'web-build-attempt.txt'
    $lock = $null
    try {
        $lock = [System.IO.File]::Open($lockPath, [System.IO.FileMode]::OpenOrCreate, [System.IO.FileAccess]::ReadWrite, [System.IO.FileShare]::None)
    } catch {
        Write-MySiteLog 'Web build: another build holds the lock; not starting a second one.'
        return 'skipped'
    }
    try {
        $tree = ''
        try {
            $tree = ([string](@(Invoke-MySiteGit -Config $Config -GitArgs @('rev-parse', 'HEAD:web'))[0])).Trim()
        } catch {
            $tree = ''
        }
        if ($OncePerTree) {
            if (-not $tree) {
                Write-MySiteLog 'Web build: cannot read the web/ tree; self-repair build skipped.'
                return 'skipped'
            }
            $last = ''
            if (Test-Path -LiteralPath $attemptPath) { $last = ([System.IO.File]::ReadAllText($attemptPath)).Trim() }
            if ($last -eq $tree) {
                Write-MySiteLog "Web build: web tree $(Get-ShortSha $tree) was already attempted; not building again."
                return 'skipped'
            }
        }
        if ($tree) { Set-Content -LiteralPath $attemptPath -Value $tree -Encoding ASCII }
        $buildScript = Join-Path $Config.RepoRoot 'deploy\build-web.ps1'
        Write-MySiteLog "Web build: starting $buildScript (web tree $(Get-ShortSha $tree))."
        & powershell.exe -NoProfile -ExecutionPolicy Bypass -File $buildScript | Out-Host
        $code = $LASTEXITCODE
        Write-MySiteLog "Web build: exited with code $code."
        if ($code -eq 0) { return 'ok' }
        return 'failed'
    } finally {
        $lock.Dispose()
    }
}

function Send-DeployAlert {
    # One urgent Telegram alert through the Python notifier (api.scripts.deploy_alert), which
    # deduplicates per key: a repeated failure sends one message, not a loop. -Resolve clears it.
    # Telegram values are loaded for the alert only and removed again unless they were already
    # in the environment, so a web server started later never inherits them. Never throws.
    param(
        [Parameter(Mandatory)][hashtable]$Config,
        [Parameter(Mandatory)][ValidateSet('web_build_failed')][string]$Key,
        [string]$Reason = 'unknown_error',
        [switch]$Resolve
    )
    $hadTelegram = (Get-TelegramConfigSource) -eq 'environment'
    try {
        Import-TelegramConfig
        if ($Config.ContainsKey('DataRoot') -and -not [string]::IsNullOrWhiteSpace([string]$Config['DataRoot'])) {
            $env:SCREENER_DATA_ROOT = [string]$Config['DataRoot']
        }
        $alertArgs = @('run', '--project', 'api', '--frozen', 'python', '-m', 'api.scripts.deploy_alert', '--key', $Key)
        if ($Resolve) { $alertArgs += '--resolve' } else { $alertArgs += @('--reason', $Reason) }
        Push-Location $Config.RepoRoot
        try {
            & $Config.UvPath @alertArgs | ForEach-Object { Write-MySiteLog ([string]$_) }
            $code = $LASTEXITCODE
        } finally {
            Pop-Location
        }
        if ($code -ne 0) { Write-MySiteLog "Deploy alert ${Key}: notifier exited with code $code." }
    } catch {
        Write-MySiteLog "Deploy alert ${Key} not sent: $($_.Exception.Message)"
    } finally {
        if (-not $hadTelegram) {
            Remove-Item Env:TELEGRAM_BOT_TOKEN -ErrorAction SilentlyContinue
            Remove-Item Env:TELEGRAM_CHAT_ID -ErrorAction SilentlyContinue
        }
    }
}

function Restart-MySiteTask {
    # Stop one my_site scheduled task, free its port (by PID, port-scoped), then start it again.
    param(
        [Parameter(Mandatory)][hashtable]$Config,
        [Parameter(Mandatory)][ValidateSet('mysite-api', 'mysite-web')][string]$TaskName,
        [string]$ListenIp = ''
    )
    Write-MySiteLog "Restarting scheduled task $TaskName."
    Stop-ScheduledTask -TaskName $TaskName -ErrorAction SilentlyContinue
    Start-Sleep -Seconds 2
    if ($TaskName -eq 'mysite-api') {
        Stop-ApiPortListener -Config $Config -ListenIp $ListenIp
    } else {
        Stop-WebPortListener -Config $Config
    }
    Start-ScheduledTask -TaskName $TaskName
    Write-MySiteLog "Started scheduled task $TaskName."
}

function Get-WebSmokeResponse {
    # One GET with a 5 s timeout. Returns StatusCode (0 = no answer) and Body as text.
    # PowerShell 5.1 throws for any non-200 answer, so the code is read from the exception.
    param([Parameter(Mandatory)][string]$Url)
    $result = [pscustomobject]@{ StatusCode = 0; Body = '' }
    try {
        $response = Invoke-WebRequest -Uri $Url -UseBasicParsing -TimeoutSec 5
        $result.StatusCode = [int]$response.StatusCode
        $body = $response.Content
        if ($body -is [byte[]]) { $body = [System.Text.Encoding]::UTF8.GetString($body) }
        $result.Body = [string]$body
    } catch {
        $exception = $_.Exception
        if ($exception.PSObject.Properties['Response'] -and $null -ne $exception.Response) {
            $result.StatusCode = [int]$exception.Response.StatusCode
        }
    }
    return $result
}

function Invoke-WebSmokeCheck {
    # After start-web.ps1 starts next start: poll this PC's own Tailscale address every 2 s
    # until the root page answers 200 and the served build id matches the marker (evidence:
    # the served marker file, else the page HTML). Bounded by TimeoutSeconds; stops early
    # when the web process exits. Returns $true or $false; the caller decides the exit code.
    param(
        [Parameter(Mandatory)][hashtable]$Config,
        [Parameter(Mandatory)][string]$Ip,
        [Parameter(Mandatory)][System.Diagnostics.Process]$Process,
        [int]$TimeoutSeconds = 90
    )
    $ProgressPreference = 'SilentlyContinue'
    $baseUrl = "http://${Ip}:$($Config.WebPort)"
    $url = $baseUrl + '/'
    $markerUrl = $baseUrl + '/_next/static/build-marker.json'
    $expectedId = ''
    $markerPath = Get-WebBuildMarkerPath -Config $Config
    if (Test-Path -LiteralPath $markerPath) {
        try {
            $expectedId = [string](([System.IO.File]::ReadAllText($markerPath) | ConvertFrom-Json).build_id)
        } catch {
            $expectedId = ''
        }
    }
    $reason = 'no answer'
    $deadline = (Get-Date).AddSeconds($TimeoutSeconds)
    while ((Get-Date) -lt $deadline) {
        if ($Process.HasExited) {
            Write-MySiteLog "Smoke check FAILED: web process exited with code $($Process.ExitCode) before answering."
            return $false
        }
        $page = Get-WebSmokeResponse -Url $url
        if ($page.StatusCode -eq 200) {
            if (-not $expectedId) {
                Write-MySiteLog "Smoke check ok: $url returned 200 (no build marker, build id not checked)."
                return $true
            }
            $evidence = ''
            $served = Get-WebSmokeResponse -Url $markerUrl
            if ($served.StatusCode -eq 200) {
                try {
                    if ([string](($served.Body | ConvertFrom-Json).build_id) -eq $expectedId) { $evidence = 'marker-file' }
                } catch {
                    $evidence = ''
                }
            }
            if (-not $evidence -and $page.Body.Contains($expectedId)) { $evidence = 'html' }
            if ($evidence) {
                Write-MySiteLog "Smoke check ok: $url returned 200 and build id $expectedId matches the marker (evidence: $evidence)."
                return $true
            }
            $reason = 'served build id does not match the marker'
        } elseif ($page.StatusCode -gt 0) {
            $reason = "HTTP $($page.StatusCode)"
        } else {
            $reason = 'no answer'
        }
        Start-Sleep -Seconds 2
    }
    Write-MySiteLog "Smoke check FAILED: $reason after ${TimeoutSeconds}s."
    return $false
}

# LSE API key (equities prices). Stored once by deploy\set-lse-key.ps1 as a Windows DPAPI blob
# (ConvertFrom-SecureString with no key): only this Windows user on this PC can decrypt it.
# It lives outside the repo, under LOCALAPPDATA. The key value and its length are never logged.
$script:LseKeyPath = Join-Path $script:MySiteHome 'lse-api-key.dat'

function Get-LseKeySource {
    # Where the key would come from, without decrypting anything: environment | key file | none.
    if (-not [string]::IsNullOrEmpty($env:LSE_API_KEY)) { return 'environment' }
    if (Test-Path -LiteralPath $script:LseKeyPath) { return 'key file' }
    return 'none'
}

function Import-LseApiKey {
    # Fill $env:LSE_API_KEY for THIS process only. An existing environment value wins. Any
    # failure reading the key file is logged in one line without detail and is not fatal: the
    # API starts without a key; native prices still refresh and the LSE secondary source stays off.
    $source = Get-LseKeySource
    if ($source -eq 'environment') {
        Write-MySiteLog 'LSE key: from environment'
        return
    }
    if ($source -eq 'none') {
        Write-MySiteLog 'LSE key: not set'
        return
    }
    $bstr = [IntPtr]::Zero
    try {
        $blob = ([System.IO.File]::ReadAllText($script:LseKeyPath)).Trim()
        $secure = ConvertTo-SecureString -String $blob
        $bstr = [System.Runtime.InteropServices.Marshal]::SecureStringToBSTR($secure)
        $env:LSE_API_KEY = [System.Runtime.InteropServices.Marshal]::PtrToStringBSTR($bstr)
        Write-MySiteLog 'LSE key: from key file'
    } catch {
        $env:LSE_API_KEY = $null
        Write-MySiteLog 'LSE key: could not read the LSE key file (re-run deploy\set-lse-key.ps1)'
    } finally {
        if ($bstr -ne [IntPtr]::Zero) { [System.Runtime.InteropServices.Marshal]::ZeroFreeBSTR($bstr) }
    }
}

# Telegram bot token and chat ID (API and dead-API watchdog only). Stored once by deploy\set-telegram-key.ps1
# as a Windows DPAPI blob outside the repo. Never read by start-web, start-collector, or pair-trading scripts,
# except transiently inside Send-DeployAlert, which removes the values again before returning.
$script:TelegramKeyPath = Join-Path $script:MySiteHome 'telegram.dat'

function Get-TelegramConfigSource {
    # Where Telegram settings would come from without decrypting anything: environment | key file | none.
    if (-not [string]::IsNullOrEmpty($env:TELEGRAM_BOT_TOKEN) -and -not [string]::IsNullOrEmpty($env:TELEGRAM_CHAT_ID)) {
        return 'environment'
    }
    if (Test-Path -LiteralPath $script:TelegramKeyPath) { return 'key file' }
    return 'none'
}

function Import-TelegramConfig {
    # Populate $env:TELEGRAM_BOT_TOKEN and $env:TELEGRAM_CHAT_ID for THIS process only.
    # An existing environment value wins. Never prints or logs values.
    $source = Get-TelegramConfigSource
    if ($source -eq 'environment') {
        Write-MySiteLog 'Telegram config: from environment'
        return
    }
    if ($source -eq 'none') {
        Write-MySiteLog 'Telegram config: not set'
        return
    }
    $bstr = [IntPtr]::Zero
    try {
        $blob = ([System.IO.File]::ReadAllText($script:TelegramKeyPath)).Trim()
        $secure = ConvertTo-SecureString -String $blob
        $bstr = [System.Runtime.InteropServices.Marshal]::SecureStringToBSTR($secure)
        $json = [System.Runtime.InteropServices.Marshal]::PtrToStringBSTR($bstr)
        $parsed = $json | ConvertFrom-Json
        $json = $null
        if (-not [string]::IsNullOrWhiteSpace([string]$parsed.bot_token) -and -not [string]::IsNullOrWhiteSpace([string]$parsed.chat_id)) {
            $env:TELEGRAM_BOT_TOKEN = ([string]$parsed.bot_token).Trim()
            $env:TELEGRAM_CHAT_ID = ([string]$parsed.chat_id).Trim()
            Write-MySiteLog 'Telegram config: from key file'
        } else {
            Write-MySiteLog 'Telegram config: key file missing required fields'
        }
    } catch {
        $env:TELEGRAM_BOT_TOKEN = $null
        $env:TELEGRAM_CHAT_ID = $null
        Write-MySiteLog 'Telegram config: could not read telegram.dat (re-run deploy\set-telegram-key.ps1)'
    } finally {
        if ($bstr -ne [IntPtr]::Zero) { [System.Runtime.InteropServices.Marshal]::ZeroFreeBSTR($bstr) }
    }
}

# LLM provider keys (narrative bot only). Stored once by deploy\set-llm-keys.ps1 as a Windows DPAPI blob outside
# the repo. Never read by start-api, watch-api, start-web, the collectors or the attention refresh.
$script:LlmKeyPath = Join-Path $script:MySiteHome 'llm_keys.dat'

function Import-LlmKeys {
    # Populate $env:CLOUDFLARE_ACCOUNT_ID, $env:CLOUDFLARE_AI_TOKEN and (if stored) $env:GROQ_API_KEY for THIS
    # process only. An existing environment value wins. Never prints or logs values.
    if (-not (Test-Path -LiteralPath $script:LlmKeyPath)) {
        Write-MySiteLog 'LLM keys: not set'
        return
    }
    $bstr = [IntPtr]::Zero
    try {
        $blob = ([System.IO.File]::ReadAllText($script:LlmKeyPath)).Trim()
        $secure = ConvertTo-SecureString -String $blob
        $bstr = [System.Runtime.InteropServices.Marshal]::SecureStringToBSTR($secure)
        $json = [System.Runtime.InteropServices.Marshal]::PtrToStringBSTR($bstr)
        $parsed = $json | ConvertFrom-Json
        $json = $null
        $map = @{ cloudflare_account_id = 'CLOUDFLARE_ACCOUNT_ID'; cloudflare_ai_token = 'CLOUDFLARE_AI_TOKEN'; groq_api_key = 'GROQ_API_KEY' }
        foreach ($name in $map.Keys) {
            $envName = $map[$name]
            $value = [string]$parsed.$name
            if (-not [string]::IsNullOrWhiteSpace($value) -and [string]::IsNullOrEmpty([Environment]::GetEnvironmentVariable($envName, 'Process'))) {
                [Environment]::SetEnvironmentVariable($envName, $value.Trim(), 'Process')
            }
            $value = $null
        }
        $parsed = $null
        Write-MySiteLog 'LLM keys: from key file'
    } catch {
        Write-MySiteLog 'LLM keys: could not read llm_keys.dat (re-run deploy\set-llm-keys.ps1)'
    } finally {
        if ($bstr -ne [IntPtr]::Zero) { [System.Runtime.InteropServices.Marshal]::ZeroFreeBSTR($bstr) }
    }
}

function Stop-ApiPortListener {
    # Port-scoped cleanup for orphan uvicorn/python listeners on ApiPort before/after restart.
    # Scopes to ListenIp when given, otherwise excludes loopback dev servers. Waits up to 10s
    # for the port to become free. Refuses System/Idle (PID <= 4) and this process ($PID).
    param(
        [Parameter(Mandatory)][hashtable]$Config,
        [string]$ListenIp = ''
    )
    $port = 0
    $valid = [int]::TryParse([string]$Config.ApiPort, [ref]$port)
    if (-not $valid -or $port -lt 1 -or $port -gt 65535) {
        Write-MySiteLog "ApiPort $($Config.ApiPort) is invalid; skipping port cleanup."
        return
    }
    $useExcludeLoopback = [string]::IsNullOrWhiteSpace($ListenIp)
    try {
        $ids = @(Get-WebPortListenerIds -Port $port -LocalAddress $ListenIp -ExcludeLoopback:$useExcludeLoopback)
    } catch {
        Write-MySiteLog "ApiPort ${port}: cannot list listeners: $($_.Exception.Message)"
        return
    }
    if ($ids.Count -eq 0) {
        return
    }
    foreach ($listenerId in $ids) {
        if ($listenerId -le 4 -or $listenerId -eq $PID) {
            Write-MySiteLog "ApiPort ${port}: PID $listenerId is protected; refusing to stop it."
            continue
        }
        $name = '(unknown)'
        $proc = Get-Process -Id $listenerId -ErrorAction SilentlyContinue
        if ($null -ne $proc) { $name = [string]$proc.ProcessName }
        Write-MySiteLog "ApiPort ${port}: stopping orphan listener PID $listenerId ($name)."
        try {
            Stop-Process -Id $listenerId -ErrorAction Stop
        } catch {
            $still = Get-Process -Id $listenerId -ErrorAction SilentlyContinue
            if ($null -ne $still) {
                Write-MySiteLog "ApiPort ${port}: could not stop PID ${listenerId}: $($_.Exception.Message)"
            }
        }
    }
    $deadline = (Get-Date).AddSeconds(10)
    while ($true) {
        try {
            $left = @(Get-WebPortListenerIds -Port $port -LocalAddress $ListenIp -ExcludeLoopback:$useExcludeLoopback)
        } catch {
            Write-MySiteLog "ApiPort ${port}: cannot list listeners while waiting: $($_.Exception.Message)"
            throw
        }
        if ($left.Count -eq 0) { break }
        if ((Get-Date) -ge $deadline) {
            Write-MySiteLog "ApiPort ${port}: still in use after 10s."
            throw "ApiPort $port still in use after 10s"
        }
        Start-Sleep -Milliseconds 500
    }
    Write-MySiteLog "ApiPort ${port}: free."
}
