# Keep the PC's local main in step with origin/main. Fast-forward only.
# Never merges, rebases, resets or forces. On a dirty tree, another branch, or a diverged main
# it does nothing and writes one log line.
#
# This script is the ONLY thing that updates the live checkout. After a successful fast-forward
# it applies what changed, each step logged, and never restarts after a failed step:
#   - web/ changed: build the web (deploy\build-web.ps1, under the shared build lock); only on
#     success restart mysite-web. A failed build sends one Telegram alert and restarts nothing.
#     When web/package.json or web/pnpm-lock.yaml changed, pnpm install --frozen-lockfile runs
#     in web/ first; if it fails, nothing is built.
#   - api/pyproject.toml or api/uv.lock changed: uv sync --project api --frozen --group xreader
#     (keeps the owner's xreader group); only on success restart mysite-api.
#
# Exit codes: 0 ok or skipped (not on main, dirty tree, diverged); 1 real failure (not a git repo,
# fetch or pull failed, or a post-pull build/sync step failed).
#
# UNVERIFIED IN CI: written in a container with no PowerShell. Parse and dry-run it on the PC first:
#   .\sync-main.ps1 -WhatIf
param(
    [string]$RepoPath = (Resolve-Path (Join-Path $PSScriptRoot '..\..')).Path,
    [string]$LogFile = (Join-Path $env:LOCALAPPDATA 'my_site\logs\sync-main.log'),
    [string]$StateDir = (Join-Path $env:LOCALAPPDATA 'my_site'),
    [switch]$WhatIf
)

Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'

function Write-SyncLog {
    param([Parameter(Mandatory)][string]$Message)
    $dir = Split-Path -Parent $LogFile
    if (-not (Test-Path $dir)) { New-Item -ItemType Directory -Force -Path $dir | Out-Null }
    $line = '{0} [sync-main] {1}' -f (Get-Date -Format 'yyyy-MM-ddTHH:mm:ssK'), $Message
    Add-Content -Path $LogFile -Value $line
    Write-Host $line
}

# Per-step progress: the last HEAD whose web step / api step SUCCEEDED. Each step is tracked on
# its own, so a step that keeps failing never makes the other (successful) step run again.
$WebAppliedFile = Join-Path $StateDir 'sync-applied-web.txt'
$ApiAppliedFile = Join-Path $StateDir 'sync-applied-api.txt'
# Web build backoff: "<head> <failures> <next-try-epoch>". A failing web step for the same HEAD
# is retried after 15 min, 1 h, 4 h, then daily; a new HEAD or a success resets it.
$WebBackoffFile = Join-Path $StateDir 'sync-web-backoff.txt'
$WebBackoffSeconds = @(900, 3600, 14400, 86400)

function Save-StepHead {
    param(
        [Parameter(Mandatory)][string]$Path,
        [Parameter(Mandatory)][string]$Head
    )
    if (-not (Test-Path $StateDir)) { New-Item -ItemType Directory -Force -Path $StateDir | Out-Null }
    Set-Content -LiteralPath $Path -Value $Head -Encoding ASCII
}

function Get-StepBase {
    # The HEAD this step was last applied at. First run, or a recorded HEAD that is no longer an
    # ancestor: the pre-pull HEAD becomes the recorded baseline, so a first-run failure stays pending.
    param(
        [Parameter(Mandatory)][string]$Path,
        [Parameter(Mandatory)][string]$OldHead,
        [Parameter(Mandatory)][string]$NewHead
    )
    if (Test-Path -LiteralPath $Path) {
        $recorded = ([System.IO.File]::ReadAllText($Path)).Trim()
        if ($recorded -match '^[0-9a-f]{40}$') {
            git merge-base --is-ancestor $recorded $NewHead
            if ($LASTEXITCODE -eq 0) { return $recorded }
        }
        Write-SyncLog "note: recorded HEAD '$recorded' in $Path is not an ancestor of HEAD; using the pre-pull HEAD"
    }
    Save-StepHead -Path $Path -Head $OldHead
    return $OldHead
}

function Test-StepPending {
    # True when a path matching Pattern changed between Base and NewHead.
    param(
        [Parameter(Mandatory)][string]$Base,
        [Parameter(Mandatory)][string]$NewHead,
        [Parameter(Mandatory)][string]$Pattern
    )
    if ($Base -eq $NewHead) { return $false }
    $paths = @(git diff --name-only $Base $NewHead)
    if ($LASTEXITCODE -ne 0) { throw "git diff --name-only $Base $NewHead exited $LASTEXITCODE" }
    return (@($paths | Where-Object { $_ -match $Pattern }).Count -gt 0)
}

function Get-NowEpoch {
    return [int64][Math]::Floor(([DateTime]::UtcNow - (New-Object DateTime 1970, 1, 1, 0, 0, 0, ([DateTimeKind]::Utc))).TotalSeconds)
}

function Test-WebBackoffActive {
    # True while a failed web step for this same HEAD is still waiting for its next try.
    param([Parameter(Mandatory)][string]$Head)
    if (-not (Test-Path -LiteralPath $WebBackoffFile)) { return $false }
    $parts = ([System.IO.File]::ReadAllText($WebBackoffFile)).Trim() -split '\s+'
    if ($parts.Count -ne 3 -or $parts[0] -ne $Head) { return $false }
    return ((Get-NowEpoch) -lt [int64]$parts[2])
}

function Register-WebFailure {
    # Count another failed web step for Head and schedule the next try (15 min, 1 h, 4 h, daily).
    param([Parameter(Mandatory)][string]$Head)
    $failures = 0
    if (Test-Path -LiteralPath $WebBackoffFile) {
        $parts = ([System.IO.File]::ReadAllText($WebBackoffFile)).Trim() -split '\s+'
        if ($parts.Count -eq 3 -and $parts[0] -eq $Head) { $failures = [int]$parts[1] }
    }
    $failures++
    $delay = $WebBackoffSeconds[[Math]::Min($failures, $WebBackoffSeconds.Count) - 1]
    if (-not (Test-Path $StateDir)) { New-Item -ItemType Directory -Force -Path $StateDir | Out-Null }
    Set-Content -LiteralPath $WebBackoffFile -Value "$Head $failures $((Get-NowEpoch) + $delay)" -Encoding ASCII
    Write-SyncLog "web step failure $failures for $($Head.Substring(0, 7)); next try in $delay s"
}

Push-Location $RepoPath
try {
    $branch = (git rev-parse --abbrev-ref HEAD)
    if ($LASTEXITCODE -ne 0 -or -not $branch) { Write-SyncLog "failed: git rev-parse could not read the current branch (exit $LASTEXITCODE); is '$RepoPath' a git repo?"; exit 1 }
    $branch = $branch.Trim()
    if ($branch -ne 'main') { Write-SyncLog "skipped: current branch is '$branch', not main"; return }

    $dirty = git status --porcelain
    if ($dirty) { Write-SyncLog 'skipped: working tree is not clean'; return }

    if ($WhatIf) { Write-SyncLog 'dry run: would run git fetch origin, then git pull --ff-only origin main'; return }

    git fetch origin
    if ($LASTEXITCODE -ne 0) { Write-SyncLog "failed: git fetch failed (exit $LASTEXITCODE)"; exit 1 }

    git merge-base --is-ancestor main origin/main
    if ($LASTEXITCODE -ne 0) { Write-SyncLog 'skipped: local main is not an ancestor of origin/main (diverged or ahead); nothing changed'; return }

    $oldHead = (git rev-parse HEAD)
    if ($LASTEXITCODE -ne 0 -or -not $oldHead) { Write-SyncLog "failed: git rev-parse HEAD failed (exit $LASTEXITCODE)"; exit 1 }
    $oldHead = $oldHead.Trim()

    git pull --ff-only origin main
    if ($LASTEXITCODE -ne 0) { Write-SyncLog "failed: fast-forward refused (exit $LASTEXITCODE); nothing changed"; exit 1 }
    Write-SyncLog 'ok: main is up to date with origin/main'
    $newHead = (git rev-parse HEAD).Trim()

    # Each post-pull step is tracked against the last HEAD at which THAT step succeeded, not the
    # pre-pull HEAD: a failed step is retried on later runs even when no new commits arrive, and
    # a step that keeps failing never repeats the other step.
    try {
        $webBase = Get-StepBase -Path $WebAppliedFile -OldHead $oldHead -NewHead $newHead
        $apiBase = Get-StepBase -Path $ApiAppliedFile -OldHead $oldHead -NewHead $newHead
        $webChanged = Test-StepPending -Base $webBase -NewHead $newHead -Pattern '^web/'
        $webDepsChanged = Test-StepPending -Base $webBase -NewHead $newHead -Pattern '^web/(package\.json|pnpm-lock\.yaml)$'
        $apiDepsChanged = Test-StepPending -Base $apiBase -NewHead $newHead -Pattern '^api/(pyproject\.toml|uv\.lock)$'
    } catch {
        Write-SyncLog "failed: cannot compute pending steps: $($_.Exception.Message); nothing built or restarted"
        exit 1
    }
    Write-SyncLog "pending: web $($webBase.Substring(0, 7))..$($newHead.Substring(0, 7)) changed: $webChanged; api deps $($apiBase.Substring(0, 7))..$($newHead.Substring(0, 7)) changed: $apiDepsChanged"
    # A step with nothing pending is up to date at the new HEAD.
    if (-not $webChanged -and $webBase -ne $newHead) { Save-StepHead -Path $WebAppliedFile -Head $newHead }
    if (-not $apiDepsChanged -and $apiBase -ne $newHead) { Save-StepHead -Path $ApiAppliedFile -Head $newHead }
    if ($webChanged -and (Test-WebBackoffActive -Head $newHead)) {
        Write-SyncLog "web step for $($newHead.Substring(0, 7)) failed before and is backing off; not rebuilding this run"
        $webChanged = $false
        $webDeferred = $true
    } else {
        $webDeferred = $false
    }
    if (-not $webChanged -and -not $apiDepsChanged) {
        if ($webDeferred) { exit 1 }
        Write-SyncLog 'nothing pending; no build or restart'
        return
    }

    . (Join-Path $RepoPath 'deploy\_common.ps1')
    $config = Import-MySiteConfig -LogName 'sync-main'
    $failed = $webDeferred
    $ip = Wait-TailscaleIPv4 -Config $config

    if ($apiDepsChanged) {
        $uvArgs = @('sync', '--project', 'api', '--frozen', '--group', 'xreader')
        Write-SyncLog "step: $($config.UvPath) $($uvArgs -join ' ')"
        Push-Location $config.RepoRoot
        try {
            & $config.UvPath @uvArgs | Out-Host
            $uvCode = $LASTEXITCODE
        } finally {
            Pop-Location
        }
        if ($uvCode -ne 0) {
            Write-SyncLog "failed: uv sync exited $uvCode; mysite-api NOT restarted (still running the old code)"
            Send-DeployAlert -Config $config -Key 'api_sync_failed' -Reason "uv_sync_exit_$uvCode"
            $failed = $true
        } else {
            Write-SyncLog 'step: uv sync ok; restarting mysite-api'
            $apiUp = Restart-MySiteTask -TaskName 'mysite-api' -Config $config -ListenIp $ip
            if ($apiUp) {
                $apiUp = $false
                $apiDeadline = (Get-Date).AddSeconds(90)
                while (-not $apiUp -and (Get-Date) -lt $apiDeadline) {
                    try {
                        $apiUp = @(Get-WebPortListenerIds -Port ([int]$config.ApiPort) -LocalAddress $ip).Count -gt 0
                    } catch {
                        $apiUp = $false
                    }
                    if (-not $apiUp) { Start-Sleep -Seconds 2 }
                }
            }
            if ($apiUp) {
                Write-SyncLog 'step: mysite-api restarted and listening'
                Save-StepHead -Path $ApiAppliedFile -Head $newHead
                Send-DeployAlert -Config $config -Key 'api_sync_failed' -Resolve
            } else {
                Write-SyncLog 'failed: mysite-api is not listening after the restart'
                Send-DeployAlert -Config $config -Key 'api_sync_failed' -Reason 'api_restart_failed'
                $failed = $true
            }
        }
    }

    if ($webChanged -and $webDepsChanged) {
        # A new or changed web dependency must be installed before the build, or the build
        # fails (19-12-26: @axe-core/playwright). Lockfile only: never upgrades anything.
        Write-SyncLog "step: $($config.PnpmPath) install --frozen-lockfile (in web)"
        Push-Location (Join-Path $config.RepoRoot 'web')
        try {
            & $config.PnpmPath install --frozen-lockfile | Out-Host
            $pnpmCode = $LASTEXITCODE
        } finally {
            Pop-Location
        }
        if ($pnpmCode -ne 0) {
            Write-SyncLog "failed: pnpm install exited $pnpmCode; web NOT rebuilt (old build still serving)"
            Register-WebFailure -Head $newHead
            Send-DeployAlert -Config $config -Key 'web_build_failed' -Reason "pnpm_install_exit_$pnpmCode"
            $failed = $true
            $webChanged = $false
        } else {
            Write-SyncLog 'step: pnpm install ok'
        }
    }

    if ($webChanged) {
        # Build into web\.next-staging while the old server keeps serving web\.next, then (still
        # holding the build lock, so the watchdog never restarts the web mid-swap) publish it.
        # A 'broken' swap leaves no web\.next and start-web cannot self-repair while this run
        # holds the lock, so rebuild and publish once more right here before giving up.
        Write-SyncLog 'step: building web into staging (old server keeps serving), then publishing'
        $publishStep = {
            $published = Publish-WebBuild -Config $config -Ip $ip
            if ($published -like '*_broken') {
                Write-SyncLog "web publish $published left no web\.next; rebuilding and publishing once more"
                if ((Invoke-WebStageBuild -Config $config) -eq 0) {
                    $published = 'retry_' + (Publish-WebBuild -Config $config -Ip $ip)
                } else {
                    $published = 'retry_build_failed'
                }
            }
            'publish_' + $published
        }
        $built = Invoke-LockedWebBuild -Config $config -AfterBuild $publishStep
        if ($built -eq 'publish_ok' -or $built -eq 'publish_retry_ok') {
            Write-SyncLog "step: new web build is serving ($built)"
            Save-StepHead -Path $WebAppliedFile -Head $newHead
            Remove-Item -LiteralPath $WebBackoffFile -ErrorAction SilentlyContinue
            Send-DeployAlert -Config $config -Key 'web_build_failed' -Resolve
        } elseif ($built -eq 'skipped') {
            Write-SyncLog 'failed: web build skipped (another build holds the lock); retried next run'
            $failed = $true
        } else {
            if ($built -eq 'failed') {
                Write-SyncLog 'failed: web build failed; mysite-web NOT restarted (old build still serving)'
                # Keep the old build acceptable to start-web after a crash or reboot.
                $null = Set-WebRollbackPin -Config $config
            } else {
                Write-SyncLog "failed: web $built; see the log above for what is serving"
            }
            Register-WebFailure -Head $newHead
            Send-DeployAlert -Config $config -Key 'web_build_failed' -Reason "sync_main_$built"
            $failed = $true
        }
    }

    if ($failed) { Write-SyncLog 'failed: post-pull steps incomplete; the failed step is retried on a later run'; exit 1 }
    Write-SyncLog 'ok: post-pull steps done'
}
finally {
    Pop-Location
}
