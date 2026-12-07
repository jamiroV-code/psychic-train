# Register (or with -Unregister, delete) the narrative bot task: mysite-narrative-bot, at YOUR logon, running
# deploy\start-narrative-bot.ps1 hidden. Restarts 3 times, 1 minute apart; no time limit; a second start while one
# runs is ignored (IgnoreNew; the bot's own lock is the real single-instance guard). Current user, Interactive logon,
# Limited run level, no elevation. Idempotent (-Force). Registering does not start it.
#
#   powershell -NoProfile -ExecutionPolicy Bypass -File deploy\register-narrative-bot-task.ps1 [-DryRun] [-Unregister]
#
# The owner runs this script; it is never run by an agent. After registering:
#   Start-ScheduledTask mysite-narrative-bot
param([switch]$Unregister, [switch]$DryRun)

. "$PSScriptRoot\_common.ps1"
$script:MySiteLogName = 'register-narrative-bot'

$taskName = 'mysite-narrative-bot'
$workDir = Split-Path $PSScriptRoot -Parent
$launcher = Join-Path $workDir 'deploy\start-narrative-bot.ps1'
$hiddenWrapper = Join-Path $workDir 'deploy\run-hidden.vbs'
$user = "$env:USERDOMAIN\$env:USERNAME"
$wscriptExe = Join-Path $env:SystemRoot 'System32\wscript.exe'
$arguments = "//B //Nologo `"$hiddenWrapper`" `"$launcher`""

if ($DryRun) {
    Write-Host "DRY RUN (nothing registered)"
    Write-Host "task      = $taskName ($(if ($Unregister) { 'remove' } else { 'register' }))"
    Write-Host "trigger   = at logon of $user"
    Write-Host "principal = $user, Interactive, RunLevel Limited (no elevation)"
    Write-Host "settings  = IgnoreNew, restart 3 x 1 minute, no time limit"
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

$trigger = New-ScheduledTaskTrigger -AtLogOn -User $user
$principal = New-ScheduledTaskPrincipal -UserId $user -LogonType Interactive -RunLevel Limited
$settings = New-ScheduledTaskSettingsSet `
    -RestartCount 3 `
    -RestartInterval (New-TimeSpan -Minutes 1) `
    -ExecutionTimeLimit ([TimeSpan]::Zero) `
    -MultipleInstances IgnoreNew `
    -StartWhenAvailable `
    -AllowStartIfOnBatteries `
    -DontStopIfGoingOnBatteries
$action = New-ScheduledTaskAction -Execute $wscriptExe -Argument $arguments -WorkingDirectory $workDir
Register-ScheduledTask -TaskName $taskName -Trigger $trigger -Principal $principal -Settings $settings -Action $action -Force | Out-Null
Write-MySiteLog "Registered scheduled task $taskName (at logon of $user, no elevation)"
exit 0
