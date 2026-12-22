# Register (or with -Unregister, delete) the nightly PC attention voices task: mysite-attention-voices.
# One task with six UTC daily triggers, hourly 00:30Z to 05:30Z, so none shifts with daylight saving. Every step
# resumes or skips a finished day, so the extra passes only spend the free hourly quotas (owner 22-12-26:
# "use the free daily quota to the full"; Monid allows 45 calls an hour).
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
$hours = @('00:30', '01:30', '02:30', '03:30', '04:30', '05:30')

if ($DryRun) {
    Write-Host "DRY RUN (nothing registered)"
    Write-Host "task          = $taskName ($(if ($Unregister) { 'remove' } else { 'register' }))"
    foreach ($h in $hours) { Write-Host "StartBoundary = ${utcDate}T${h}:00Z" }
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

$triggers = foreach ($h in $hours) {
    $t = New-ScheduledTaskTrigger -Daily -At $h
    $t.StartBoundary = "${utcDate}T${h}:00Z"
    $t
}

$principal = New-ScheduledTaskPrincipal -UserId $user -LogonType Interactive -RunLevel Limited
$settings = New-ScheduledTaskSettingsSet `
    -ExecutionTimeLimit (New-TimeSpan -Hours 2) `
    -MultipleInstances IgnoreNew `
    -StartWhenAvailable `
    -AllowStartIfOnBatteries `
    -DontStopIfGoingOnBatteries
$action = New-ScheduledTaskAction -Execute $wscriptExe -Argument $arguments -WorkingDirectory $workDir
Register-ScheduledTask -TaskName $taskName -Trigger $triggers -Principal $principal -Settings $settings -Action $action -Force | Out-Null
Write-MySiteLog "Registered scheduled task $taskName (hourly ${utcDate}T00:30Z to 05:30Z for $user, no elevation)"
exit 0
