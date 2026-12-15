# Register (or with -Unregister, delete) the nightly PC attention voices task: mysite-attention-voices.
# One task with two UTC daily triggers (00:30Z and 04:30Z) so neither shifts with daylight saving.
# Current user, Interactive logon, Limited run level, no elevation. Idempotent (-Force). Never starts the task.
#
#   powershell -NoProfile -ExecutionPolicy Bypass -File deploy\register-attention-voices-tasks.ps1 [-DryRun] [-Unregister]
#
# The owner runs this script; it is never run by an agent.
param([switch]$Unregister, [switch]$DryRun)

. "$PSScriptRoot\_common.ps1"
$script:MySiteLogName = 'register-attention-voices'

$taskName = 'mysite-attention-voices'
$workDir = Split-Path $PSScriptRoot -Parent
$launcher = Join-Path $workDir 'deploy\run-attention-voices.ps1'
$hiddenWrapper = Join-Path $workDir 'deploy\run-hidden.vbs'
$user = "$env:USERDOMAIN\$env:USERNAME"
$wscriptExe = Join-Path $env:SystemRoot 'System32\wscript.exe'
$arguments = "//B //Nologo `"$hiddenWrapper`" `"$launcher`""
$utcDate = [DateTime]::UtcNow.Date.AddDays(1).ToString('yyyy-MM-dd')
$boundaryPrimary = "${utcDate}T00:30:00Z"
$boundaryRetry = "${utcDate}T04:30:00Z"

if ($DryRun) {
    Write-Host "DRY RUN (nothing registered)"
    Write-Host "task          = $taskName ($(if ($Unregister) { 'remove' } else { 'register' }))"
    Write-Host "StartBoundary = $boundaryPrimary"
    Write-Host "StartBoundary = $boundaryRetry"
    Write-Host "principal     = $user, Interactive, RunLevel Limited (no elevation)"
    Write-Host "settings      = StartWhenAvailable, IgnoreNew, time limit 2 hours"
    Write-Host "action        = $wscriptExe $arguments  (in $workDir)"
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

$t1 = New-ScheduledTaskTrigger -Daily -At '00:30'
$t1.StartBoundary = $boundaryPrimary
$t2 = New-ScheduledTaskTrigger -Daily -At '04:30'
$t2.StartBoundary = $boundaryRetry
$triggers = @($t1, $t2)

$principal = New-ScheduledTaskPrincipal -UserId $user -LogonType Interactive -RunLevel Limited
$settings = New-ScheduledTaskSettingsSet `
    -ExecutionTimeLimit (New-TimeSpan -Hours 2) `
    -MultipleInstances IgnoreNew `
    -StartWhenAvailable `
    -AllowStartIfOnBatteries `
    -DontStopIfGoingOnBatteries
$action = New-ScheduledTaskAction -Execute $wscriptExe -Argument $arguments -WorkingDirectory $workDir
Register-ScheduledTask -TaskName $taskName -Trigger $triggers -Principal $principal -Settings $settings -Action $action -Force | Out-Null
Write-MySiteLog "Registered scheduled task $taskName (daily $boundaryPrimary and $boundaryRetry for $user, no elevation)"
exit 0
