# Register (or with -Remove, delete) the Task Scheduler task that starts the Pair Trading collector when YOU log
# on: mysite-pair-collector. Runs as the current user only, no elevation, the settings of deploy\register-tasks.ps1
# (3 restarts 1 minute apart, no time limit). Idempotent: re-running replaces the task with the same definition.
# -DryRun prints the definition and registers nothing.
#
#   powershell -NoProfile -ExecutionPolicy Bypass -File deploy\pair-trading\register-collector-task.ps1 [-DryRun] [-Remove]
#
# The owner runs this script; it is never run by an agent (Phase 02 stop S5).
# DRY-RUN ONLY: `-DryRun` ran on the owner's PC 2026-11-20 (Windows PowerShell 5.1: parsed, printed, exit 0;
# nothing started or registered). A real start or registration has not run; registration waits until Phase 02
# is in the code the deployed checkout runs (owner O-18). See deploy\pair-trading\README-collector.md.
param([switch]$Remove, [switch]$DryRun)

. "$PSScriptRoot\..\_common.ps1"
$script:MySiteLogName = 'register-pair-collector'

$taskName = 'mysite-pair-collector'
$launcher = Join-Path $PSScriptRoot 'start-pair-collector.ps1'
$user = "$env:USERDOMAIN\$env:USERNAME"
$powershellExe = Join-Path $env:SystemRoot 'System32\WindowsPowerShell\v1.0\powershell.exe'
$arguments = "-NoProfile -ExecutionPolicy Bypass -File `"$launcher`""
$workDir = Split-Path (Split-Path $PSScriptRoot -Parent) -Parent

if ($DryRun) {
    Write-Host "DRY RUN (nothing registered)"
    Write-Host "task      = $taskName ($(if ($Remove) { 'remove' } else { 'register' }))"
    Write-Host "trigger   = at logon of $user"
    Write-Host "principal = $user, Interactive, RunLevel Limited (no elevation)"
    Write-Host "settings  = RestartCount 3, RestartInterval 1 min, no time limit"
    Write-Host "action    = $powershellExe $arguments  (in $workDir)"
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
$action = New-ScheduledTaskAction -Execute $powershellExe -Argument $arguments -WorkingDirectory $workDir
Register-ScheduledTask -TaskName $taskName -Trigger $trigger -Principal $principal -Settings $settings -Action $action -Force | Out-Null
Write-MySiteLog "Registered scheduled task $taskName (at logon of $user, no elevation)"
exit 0
