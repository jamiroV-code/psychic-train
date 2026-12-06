# Register (or with -Remove, delete) the Task Scheduler task that starts the Pair Trading collector when YOU log
# on: mysite-pair-collector. Runs as the current user only, no elevation, the settings of deploy\register-tasks.ps1
# (3 restarts 1 minute apart, no time limit). Idempotent: re-running replaces the task with the same definition.
# -DryRun prints the definition and registers nothing.
#
#   powershell -NoProfile -ExecutionPolicy Bypass -File deploy\pair-trading\register-collector-task.ps1 [-RepoRoot <path>] [-CacheRoot <path>] [-DryRun] [-Remove]
#
# -RepoRoot (go-live B-h): the code checkout the task runs; its own deploy\pair-trading\start-pair-collector.ps1 is
# the action, started in that folder, and gets -RepoRoot. -CacheRoot: passed to the launcher as given. Without them
# the task runs the launcher next to this script and the launcher reads the roots from the config, as before B-h.
# This mirrors the mysite-perp-collector task (run-perp-collector.ps1 -RepoRoot <code> -CacheRoot <live cache>).
#
# The owner runs this script; it is never run by an agent (Phase 02 stop S5).
# DRY-RUN ONLY: `-DryRun` ran on the owner's PC 2026-11-20 (Windows PowerShell 5.1: parsed, printed, exit 0;
# nothing started or registered); the -RepoRoot / -CacheRoot form ran only as -DryRun (2026-12-06). A real start
# or registration has not run; registration waits until Pair Trading is in the code the live site runs (owner O-18,
# B-h). See deploy\pair-trading\README-collector.md.
param(
    [string]$RepoRoot,
    [string]$CacheRoot,
    [switch]$Remove,
    [switch]$DryRun
)

. "$PSScriptRoot\..\_common.ps1"
$script:MySiteLogName = 'register-pair-collector'

$taskName = 'mysite-pair-collector'
$workDir = if (-not [string]::IsNullOrWhiteSpace($RepoRoot)) { $RepoRoot.TrimEnd('\', '/') } else { Split-Path (Split-Path $PSScriptRoot -Parent) -Parent }
$launcher = Join-Path $workDir 'deploy\pair-trading\start-pair-collector.ps1'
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
    Write-Host "trigger   = at logon of $user"
    Write-Host "principal = $user, Interactive, RunLevel Limited (no elevation)"
    Write-Host "settings  = RestartCount 3, RestartInterval 1 min, no time limit"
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

$trigger = New-ScheduledTaskTrigger -AtLogOn -User $user
$principal = New-ScheduledTaskPrincipal -UserId $user -LogonType Interactive -RunLevel Limited
$settings = New-ScheduledTaskSettingsSet `
    -RestartCount 3 `
    -RestartInterval (New-TimeSpan -Minutes 1) `
    -ExecutionTimeLimit ([TimeSpan]::Zero) `
    -StartWhenAvailable `
    -AllowStartIfOnBatteries `
    -DontStopIfGoingOnBatteries
$action = New-ScheduledTaskAction -Execute $wscriptExe -Argument $arguments -WorkingDirectory $workDir
Register-ScheduledTask -TaskName $taskName -Trigger $trigger -Principal $principal -Settings $settings -Action $action -Force | Out-Null
Write-MySiteLog "Registered scheduled task $taskName (at logon of $user, no elevation)"
exit 0
