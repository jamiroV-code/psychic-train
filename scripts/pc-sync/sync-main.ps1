# Keep the PC's local main in step with origin/main. Fast-forward only.
# Never merges, rebases, resets or forces. On a dirty tree, another branch, or a diverged main
# it does nothing and writes one log line.
#
# This script is the ONLY thing that updates the live checkout. After a successful fast-forward
# it applies what changed, each step logged, and never restarts after a failed step:
#   - web/ changed: build the web (deploy\build-web.ps1, under the shared build lock); only on
#     success restart mysite-web. A failed build sends one Telegram alert and restarts nothing.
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
    if ($newHead -eq $oldHead) { Write-SyncLog 'no new commits; nothing to build or restart'; return }
    $changed = @(git diff --name-only $oldHead $newHead)
    if ($LASTEXITCODE -ne 0) { Write-SyncLog "failed: git diff --name-only $oldHead $newHead (exit $LASTEXITCODE); nothing built or restarted"; exit 1 }
    $webChanged = @($changed | Where-Object { $_ -match '^web/' }).Count -gt 0
    $apiDepsChanged = @($changed | Where-Object { $_ -match '^api/(pyproject\.toml|uv\.lock)$' }).Count -gt 0
    Write-SyncLog "changed $($changed.Count) path(s) $($oldHead.Substring(0, 7))..$($newHead.Substring(0, 7)); web changed: $webChanged; api deps changed: $apiDepsChanged"
    if (-not $webChanged -and -not $apiDepsChanged) { return }

    . (Join-Path $RepoPath 'deploy\_common.ps1')
    $config = Import-MySiteConfig -LogName 'sync-main'
    $failed = $false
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
            $apiUp = $false
            try {
                Restart-MySiteTask -TaskName 'mysite-api' -Config $config -ListenIp $ip
                $apiDeadline = (Get-Date).AddSeconds(90)
                while (-not $apiUp -and (Get-Date) -lt $apiDeadline) {
                    $apiUp = @(Get-WebPortListenerIds -Port ([int]$config.ApiPort) -LocalAddress $ip).Count -gt 0
                    if (-not $apiUp) { Start-Sleep -Seconds 2 }
                }
            } catch {
                Write-SyncLog "failed: mysite-api restart threw: $($_.Exception.Message)"
            }
            if ($apiUp) {
                Write-SyncLog 'step: mysite-api restarted and listening'
                Send-DeployAlert -Config $config -Key 'api_sync_failed' -Resolve
            } else {
                Write-SyncLog 'failed: mysite-api is not listening after the restart'
                Send-DeployAlert -Config $config -Key 'api_sync_failed' -Reason 'api_restart_failed'
                $failed = $true
            }
        }
    }

    if ($webChanged) {
        # Build into web\.next-staging while the old server keeps serving web\.next.
        Write-SyncLog 'step: building web into staging (old server keeps serving)'
        $built = Invoke-LockedWebBuild -Config $config
        if ($built -ne 'ok') {
            Write-SyncLog "failed: web build $built; mysite-web NOT restarted (old build still serving)"
            if ($built -eq 'failed') {
                # Keep the old build acceptable to start-web after a crash or reboot.
                Set-WebRollbackPin -Config $config
                Send-DeployAlert -Config $config -Key 'web_build_failed' -Reason 'sync_main_build_failed'
            }
            $failed = $true
        } else {
            Write-SyncLog 'step: web build ok; swapping it in and restarting mysite-web'
            $published = Publish-WebBuild -Config $config -Ip $ip
            if ($published -ne 'ok') {
                Write-SyncLog "failed: web publish $published; the previous build is serving"
                Send-DeployAlert -Config $config -Key 'web_build_failed' -Reason "sync_main_publish_$published"
                $failed = $true
            } else {
                Write-SyncLog 'step: new web build is serving'
                Send-DeployAlert -Config $config -Key 'web_build_failed' -Resolve
            }
        }
    }

    if ($failed) { exit 1 }
    Write-SyncLog 'ok: post-pull steps done'
}
finally {
    Pop-Location
}
