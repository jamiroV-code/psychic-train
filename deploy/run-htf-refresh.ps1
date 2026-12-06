# One bounded Bitcoin Context refresh. No registration, retries, pull, or owner decisions.
param(
    [string]$RepoRoot,
    [string]$HtfRoot,
    [switch]$DryRun
)

. "$PSScriptRoot\_common.ps1"
$config = Import-MySiteConfig -LogName 'htf-refresh'
if ([string]::IsNullOrWhiteSpace($RepoRoot)) { $RepoRoot = Split-Path -Parent $PSScriptRoot }
if ([string]::IsNullOrWhiteSpace($HtfRoot)) { $HtfRoot = Join-Path $env:LOCALAPPDATA 'my_site\htf' }
$env:SCREENER_HTF_ROOT = $HtfRoot
$refreshArgs = @('run', '--project', 'api', '--frozen', 'python', '-m', 'api.scripts.refresh_htf', '--root', ('"' + $HtfRoot + '"'))
if ($DryRun) {
    [pscustomobject]@{RepoRoot=$RepoRoot;HtfRoot=$HtfRoot;Executable=$config.UvPath;Arguments=$refreshArgs;Retries=0;OwnerDecisions='untouched'} | ConvertTo-Json
    exit 0
}

New-Item -ItemType Directory -Force -Path $script:MySiteLogDir | Out-Null
$stdout = Join-Path $script:MySiteLogDir 'htf-refresh.last.stdout.log'
$stderr = Join-Path $script:MySiteLogDir 'htf-refresh.last.stderr.log'
Write-MySiteLog "Starting bounded Bitcoin Context refresh from $RepoRoot; private root $HtfRoot."
$proc = Start-Process -FilePath $config.UvPath -ArgumentList $refreshArgs -WorkingDirectory $RepoRoot -RedirectStandardOutput $stdout -RedirectStandardError $stderr -PassThru -NoNewWindow
$null = $proc.Handle
$proc.WaitForExit()
$code = $proc.ExitCode
if ($null -eq $code) { $code = 1 }
foreach ($path in @($stdout, $stderr)) {
    $text = [System.IO.File]::ReadAllText($path).Trim()
    if ($text) { Write-MySiteLog $text }
}
Write-MySiteLog "Bitcoin Context refresh exited with code $code; no automatic retry."
exit $code
