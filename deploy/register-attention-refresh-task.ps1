# Register (or with -Unregister, delete) the PC attention refresh task: mysite-attention-refresh, daily at 07:40
# local time (Europe/Brussels on the owner's PC), away from the 12:00 pair-trading archive. A start missed while the
# PC was off runs as soon as possible (StartWhenAvailable); a second start while one runs is ignored (IgnoreNew).
# Current user, Interactive logon, Limited run level, no elevation. Idempotent (-Force). Registering does not start it.
#
#   powershell -NoProfile -ExecutionPolicy Bypass -File deploy\register-attention-refresh-task.ps1 [-DryRun] [-Unregister]
#
# The owner runs this script; it is never run by an agent. After registering:
#   Start-ScheduledTask mysite-attention-refresh   (then check that ...\cache\attention\onboarding\ledger.json advanced)
param([switch]$Unregister, [switch]$DryRun)

. "$PSScriptRoot\_common.ps1"
$script:MySiteLogName = 'register-attention-refresh'

$taskName = 'mysite-attention-refresh'
$workDir = Split-Path $PSScriptRoot -Parent
$launcher = Join-Path $workDir 'deploy\run-attention-refresh.ps1'
$hiddenWrapper = Join-Path $workDir 'deploy\run-hidden.vbs'
$user = "$env:USERDOMAIN\$env:USERNAME"
$wscriptExe = Join-Path $env:SystemRoot 'System32\wscript.exe'
$arguments = "//B //Nologo `"$hiddenWrapper`" `"$launcher`""

if ($DryRun) {
    Write-Host "DRY RUN (nothing registered)"
    Write-Host "task      = $taskName ($(if ($Unregister) { 'remove' } else { 'register' }))"
    Write-Host "trigger   = daily at 07:40 local time, StartWhenAvailable"
    Write-Host "principal = $user, Interactive, RunLevel Limited (no elevation)"
    Write-Host "settings  = IgnoreNew, time limit 2 hours"
    Write-Host "action    = $wscriptExe $arguments  (in $workDir)"
    exit 0
}

if ($Unregister) {
    if (Get-ScheduledTask -TaskName $taskName -ErrorAction SilentlyContinue) {
        Unregister-ScheduledTask -TaskName $taskName -Confirm:$false
        Write-MySiteLog "Removed scheduled task $taskName"
    } else {
        Write-MySiteLog "Scheduled task $taskName not present; nothing to remove"
    }
    exit 0
}

$trigger = New-ScheduledTaskTrigger -Daily -At '07:40'
$principal = New-ScheduledTaskPrincipal -UserId $user -LogonType Interactive -RunLevel Limited
$settings = New-ScheduledTaskSettingsSet `
    -ExecutionTimeLimit (New-TimeSpan -Hours 2) `
    -MultipleInstances IgnoreNew `
    -StartWhenAvailable `
    -AllowStartIfOnBatteries `
    -DontStopIfGoingOnBatteries
$action = New-ScheduledTaskAction -Execute $wscriptExe -Argument $arguments -WorkingDirectory $workDir
Register-ScheduledTask -TaskName $taskName -Trigger $trigger -Principal $principal -Settings $settings -Action $action -Force | Out-Null
Write-MySiteLog "Registered scheduled task $taskName (daily 07:40 for $user, no elevation)"
exit 0
