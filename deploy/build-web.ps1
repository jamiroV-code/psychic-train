# Build the my_site web app with the API's Tailscale address baked in.
#
#   powershell -NoProfile -ExecutionPolicy Bypass -File deploy\build-web.ps1 [-DryRun] [-StageOnly]
#
# NEXT_PUBLIC_API_BASE_URL is inlined into the JavaScript at build time, so it must be
# set BEFORE the build. If the Tailscale address ever changes, rebuild with this script;
# restarting is not enough.
#
# The build goes into web\.next-staging (NEXT_DIST_DIR, read by web\next.config.mjs), so a
# running server keeps serving web\.next the whole time and a failed build changes nothing
# it serves. -StageOnly stops there (sync-main and the start-web self-repair swap the folders
# themselves). Without it, a successful build then frees the web port and swaps the staged
# build into web\.next (the previous build is kept as web\.next-previous); start the web next.
#
# UNVERIFIED IN CI: written without PowerShell available; see deploy\README.md steps B5/B7.
param(
    [switch]$DryRun,
    [switch]$StageOnly
)

. "$PSScriptRoot\_common.ps1"

$config = Import-MySiteConfig -LogName 'build-web'
$ip = Wait-TailscaleIPv4 -Config $config

$env:NEXT_PUBLIC_API_BASE_URL = "http://${ip}:$($config.ApiPort)"
$buildArgs = @('--filter', 'web', 'build')
$stagingPath = Get-WebDistPath -Config $config -DistDir $script:WebStagingDir

Write-Host "Baked API URL: $env:NEXT_PUBLIC_API_BASE_URL"
Write-Host "Reminder: changing the API address needs a rebuild (run this script again)."

if ($DryRun) {
    Write-Host "DRY RUN (nothing built)"
    Write-Host "command = NEXT_DIST_DIR=$($script:WebStagingDir) $($config.PnpmPath) $($buildArgs -join ' ')  (in $($config.RepoRoot))"
    Write-Host "staging = $stagingPath"
    Write-Host "swap    = $(if ($StageOnly) { 'none (-StageOnly)' } else { 'free the web port, then .next-staging -> .next' })"
    Stop-WebPortListener -Config $config -ReportOnly
    exit 0
}

# A half-written staging folder from an earlier failed build must not be promoted.
if (Test-Path -LiteralPath $stagingPath) {
    Remove-Item -LiteralPath $stagingPath -Recurse -Force
    Write-MySiteLog 'Old staging build removed before the build.'
}

Write-MySiteLog "Building web into $($script:WebStagingDir) with NEXT_PUBLIC_API_BASE_URL=$env:NEXT_PUBLIC_API_BASE_URL"
Set-Location $config.RepoRoot
$env:NEXT_DIST_DIR = $script:WebStagingDir
# Scheduled runs (sync-main, start-web self-repair) are hidden, so the build's own output
# was lost and a failure left no error text. Keep the full output of the latest build in
# logs\build-web-output.log and copy its tail into build-web.log when the build fails.
$buildOutputLog = Join-Path $script:MySiteLogDir 'build-web-output.log'
if (-not (Test-Path $script:MySiteLogDir)) { New-Item -ItemType Directory -Force -Path $script:MySiteLogDir | Out-Null }
$prevPref = $ErrorActionPreference
try {
    # Under Stop, 2>&1 turns pnpm/next stderr lines into terminating ErrorRecords.
    $ErrorActionPreference = 'Continue'
    & $config.PnpmPath @buildArgs 2>&1 | ForEach-Object { "$_" } | Tee-Object -FilePath $buildOutputLog
    $code = $LASTEXITCODE
} finally {
    $ErrorActionPreference = $prevPref
    Remove-Item Env:NEXT_DIST_DIR -ErrorAction SilentlyContinue
}
Write-MySiteLog "Web build exited with code $code (full output: $buildOutputLog)"
if ($code -ne 0 -and (Test-Path -LiteralPath $buildOutputLog)) {
    $tail = Get-Content -LiteralPath $buildOutputLog -Tail 40 -ErrorAction SilentlyContinue
    Write-MySiteLog "Web build output (last 40 lines):`r`n$($tail -join "`r`n")"
}
if ($code -eq 0) {
    Write-WebBuildMarker -Config $config -DistDir $script:WebStagingDir
    if (-not $StageOnly) {
        # The running server holds web\.next open; free the web port (by PID) before the swap.
        Stop-WebPortListener -Config $config
        if ((Switch-WebBuild -Config $config -Mode 'Promote') -ne 'ok') { exit 8 }
    }
}
exit $code
