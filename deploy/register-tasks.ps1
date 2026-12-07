# Register (or with -Remove, delete) the consolidated single-checkout Task Scheduler tasks
# for my_site: core mysite-api and mysite-web, plus optional -IncludeCollector (mysite-collector)
# and -IncludeWatchdog (mysite-watch-api). Retires legacy %LOCALAPPDATA%\my_site\perp-site\ and
# unregisters standalone legacy tasks (mysite-htf-refresh, mysite-perp-collector, mysite-route-feeder).
# Pair Trading tasks remain separate; the Pair Trading archive task stays manual via deploy\pair-trading\.
# Runs as the current user only, no elevation.
#
#   powershell -NoProfile -ExecutionPolicy Bypass -File deploy\register-tasks.ps1 [-IncludeCollector] [-IncludeWatchdog] [-QueriesPath <abs>] [-DryRun] [-Remove]
param(
    [switch]$Remove,
    [switch]$IncludeCollector,
    [switch]$IncludeWatchdog,
    [string]$QueriesPath = '',
    [switch]$DryRun
)

. "$PSScriptRoot\_common.ps1"
$script:MySiteLogName = 'register-tasks'

$coreTaskNames = @('mysite-api', 'mysite-web')
$optionalTaskNames = @('mysite-collector', 'mysite-watch-api')
$legacyTaskNames = @('mysite-htf-refresh', 'mysite-perp-collector', 'mysite-route-feeder')
$perpSiteDir = Join-Path $script:MySiteHome 'perp-site'

if ($Remove) {
    foreach ($name in ($coreTaskNames + $optionalTaskNames)) {
        if ($DryRun) {
            Write-Host "DRY RUN: would remove scheduled task $name if present"
            continue
        }
        if (Get-ScheduledTask -TaskName $name -ErrorAction SilentlyContinue) {
            Unregister-ScheduledTask -TaskName $name -Confirm:$false
            Write-MySiteLog "Removed scheduled task $name"
        } else {
            Write-MySiteLog "Scheduled task $name not present; nothing to remove"
        }
    }
    exit 0
}

$user = "$env:USERDOMAIN\$env:USERNAME"
$wscriptExe = Join-Path $env:SystemRoot 'System32\wscript.exe'
$hiddenWrapper = Join-Path $PSScriptRoot 'run-hidden.vbs'
$repoRoot = Split-Path $PSScriptRoot -Parent

$scripts = [ordered]@{
    'mysite-api' = Join-Path $PSScriptRoot 'start-api.ps1'
    'mysite-web' = Join-Path $PSScriptRoot 'start-web.ps1'
}
$extraArgs = @{
    'mysite-api' = ''
    'mysite-web' = ''
}
if ($IncludeCollector) {
    $scripts['mysite-collector'] = Join-Path $PSScriptRoot 'start-collector.ps1'
    $extraArgs['mysite-collector'] = if (-not [string]::IsNullOrWhiteSpace($QueriesPath)) { " -QueriesPath `"$QueriesPath`"" } else { '' }
}
if ($IncludeWatchdog) {
    $scripts['mysite-watch-api'] = Join-Path $PSScriptRoot 'watch-api.ps1'
    $extraArgs['mysite-watch-api'] = ''
}

if ($DryRun) {
    Write-Host "DRY RUN (nothing registered or retired)"
    Write-Host "RepoRoot = $repoRoot"
    foreach ($name in $scripts.Keys) {
        Write-Host "register = $name -> $($scripts[$name])$($extraArgs[$name])"
    }
    Write-Host "unregister legacy = $($legacyTaskNames -join ', ')"
    Write-Host "retire legacy dir = $perpSiteDir"
    exit 0
}

foreach ($legacy in $legacyTaskNames) {
    if (Get-ScheduledTask -TaskName $legacy -ErrorAction SilentlyContinue) {
        Unregister-ScheduledTask -TaskName $legacy -Confirm:$false
        Write-MySiteLog "Unregistered legacy scheduled task $legacy"
    }
}
if (Test-Path -LiteralPath $perpSiteDir) {
    $retiredDir = "${perpSiteDir}.retired-$(Get-Date -Format 'yyyyMMddTHHmmss')"
    Move-Item -LiteralPath $perpSiteDir -Destination $retiredDir
    Write-MySiteLog "Retired legacy perp-site directory to $retiredDir"
}

$logonTrigger = New-ScheduledTaskTrigger -AtLogOn -User $user
$principal = New-ScheduledTaskPrincipal -UserId $user -LogonType Interactive -RunLevel Limited
$settings = New-ScheduledTaskSettingsSet `
    -RestartCount 3 `
    -RestartInterval (New-TimeSpan -Minutes 1) `
    -ExecutionTimeLimit ([TimeSpan]::Zero) `
    -StartWhenAvailable `
    -AllowStartIfOnBatteries `
    -DontStopIfGoingOnBatteries `
    -MultipleInstances IgnoreNew

foreach ($name in $scripts.Keys) {
    $arguments = "//B //Nologo `"$hiddenWrapper`" `"$($scripts[$name])`"$($extraArgs[$name])"
    $action = New-ScheduledTaskAction -Execute $wscriptExe -Argument $arguments -WorkingDirectory $repoRoot
    if ($name -eq 'mysite-watch-api') {
        $watchTrigger = New-ScheduledTaskTrigger -Once -At (Get-Date).AddMinutes(1) -RepetitionInterval (New-TimeSpan -Minutes 2)
        $watchSettings = New-ScheduledTaskSettingsSet -ExecutionTimeLimit (New-TimeSpan -Minutes 5) -StartWhenAvailable -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -MultipleInstances IgnoreNew
        Register-ScheduledTask -TaskName $name -Trigger $watchTrigger -Principal $principal -Settings $watchSettings -Action $action -Force | Out-Null
    } else {
        Register-ScheduledTask -TaskName $name -Trigger $logonTrigger -Principal $principal -Settings $settings -Action $action -Force | Out-Null
    }
    Write-MySiteLog "Registered scheduled task $name (at logon of $user, no elevation)"
}
exit 0
