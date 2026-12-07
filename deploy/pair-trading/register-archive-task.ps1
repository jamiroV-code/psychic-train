# Register (or with -Remove, delete) the Task Scheduler task that runs the Pair Trading daily archive once a day at
# 12:00 local time: mysite-pair-archive. A start missed while the PC was off or you were logged off runs as soon as
# possible afterwards (StartWhenAvailable). Runs as the current user only (the archive reads the collector's
# DPAPI-encrypted CoinGecko store, which only that user can decrypt), no elevation. Idempotent: re-running replaces
# the task with the same definition. -DryRun prints the definition and registers nothing.
#
#   powershell -NoProfile -ExecutionPolicy Bypass -File deploy\pair-trading\register-archive-task.ps1 [-RepoRoot <path>] [-CacheRoot <path>] [-DryRun] [-Remove]
#
# -RepoRoot (go-live B-h): the code checkout the task runs; its own deploy\pair-trading\start-pair-archive.ps1 is the
# action, started in that folder, and gets -RepoRoot. -CacheRoot: passed to the launcher as given. Without them the
# task runs the launcher next to this script and the launcher reads the roots from the config, as before B-h. Use
# the same -RepoRoot and -CacheRoot as the collector task.
#
# The owner runs this script; it is never run by an agent. NOT RUN: registration waits until the code the live site
# runs contains Phase 02 and Phase 06 Stage 1 (owner O-18, step S1-H7, B-h). See README-archive.md.
param(
    [string]$RepoRoot,
    [string]$CacheRoot,
    [switch]$Remove,
    [switch]$DryRun
)

. "$PSScriptRoot\..\_common.ps1"
$script:MySiteLogName = 'register-pair-archive'

$taskName = 'mysite-pair-archive'
$workDir = if (-not [string]::IsNullOrWhiteSpace($RepoRoot)) { $RepoRoot.TrimEnd('\', '/') } else { Split-Path (Split-Path $PSScriptRoot -Parent) -Parent }
$launcher = Join-Path $workDir 'deploy\pair-trading\start-pair-archive.ps1'
$hiddenWrapper = Join-Path $workDir 'deploy\run-hidden.vbs'
$user = "$env:USERDOMAIN\$env:USERNAME"
$wscriptExe = Join-Path $env:SystemRoot 'System32\wscript.exe'
$arguments = "//B //Nologo `"$hiddenWrapper`" `"$launcher`""
if (-not [string]::IsNullOrWhiteSpace($RepoRoot)) { $arguments += " -RepoRoot `"$workDir`"" }
if (-not [string]::IsNullOrWhiteSpace($CacheRoot)) { $arguments += " -CacheRoot `"$($CacheRoot.TrimEnd('\', '/'))`"" }

if (-not $Remove -and -not (Test-Path -LiteralPath $launcher)) {
    Write-Host "Launcher not found: $launcher (check -RepoRoot); nothing registered"
    exit 2
}

if ($DryRun) {
    Write-Host "DRY RUN (nothing registered)"
    Write-Host "task      = $taskName ($(if ($Remove) { 'remove' } else { 'register' }))"
    Write-Host "trigger   = daily at 12:00 local time, StartWhenAvailable (a missed start runs at the next chance)"
    Write-Host "principal = $user, Interactive, RunLevel Limited (no elevation)"
    Write-Host "settings  = time limit 1 hour"
    Write-Host "action    = $wscriptExe $arguments  (in $workDir)"
    exit 0
}

if ($Remove) {
    if (Get-ScheduledTask -TaskName $taskName -ErrorAction SilentlyContinue) {
        Unregister-ScheduledTask -TaskName $taskName -Confirm:$false
        Write-MySiteLog "Removed scheduled task $taskName"
    } else {
        Write-MySiteLog "Scheduled task $taskName not present; nothing to remove"
    }
    exit 0
}

$trigger = New-ScheduledTaskTrigger -Daily -At '12:00'
$principal = New-ScheduledTaskPrincipal -UserId $user -LogonType Interactive -RunLevel Limited
$settings = New-ScheduledTaskSettingsSet `
    -ExecutionTimeLimit (New-TimeSpan -Hours 1) `
    -StartWhenAvailable `
    -AllowStartIfOnBatteries `
    -DontStopIfGoingOnBatteries
$action = New-ScheduledTaskAction -Execute $wscriptExe -Argument $arguments -WorkingDirectory $workDir
Register-ScheduledTask -TaskName $taskName -Trigger $trigger -Principal $principal -Settings $settings -Action $action -Force | Out-Null
Write-MySiteLog "Registered scheduled task $taskName (daily 12:00 for $user, no elevation)"
exit 0
