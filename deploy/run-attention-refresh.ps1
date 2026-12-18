# Run the daily attention refresh ON THIS PC: every refresh_attention.py step, its verifier and the probe recorder,
# written to the PC data root the API reads. No GitHub workflow collects data (owner decision 2026-12-07); this task is
# the only collector of the attention store.
#
#   powershell -NoProfile -ExecutionPolicy Bypass -File deploy\run-attention-refresh.ps1 [-DryRun]
#
# Steps, in order:
#   1 default sources (fatal)       2 categories (fatal)
#   3 xsearch (non-fatal; owner switch AND an X token AND ATTENTION_X_LIVE=1)
#   4 exchange_volume  5 hyperliquid_volume  6 trends (with pytrends)  7 classify,resolve_wiki,resolve_trends
#   8 reddit (non-fatal; owner switch AND both Reddit keys)
#   9 shadow_signals (non-fatal; freezes v4 shadow profiles into signals_shadow/<profile>/)
#  10 calibration (non-fatal; weekly offline calibration on Sundays UTC; reads frozen records only)
#  11 verify (fatal): api\scripts\attention_extra.py reads the step logs, checks freshness, lists the ok sources
#  12 record_probe (non-fatal): records only the sources the verifier passed, into <DataRoot>\attention\
# The Reddit and X steps are OFF by default: the owner switch is the existing creator pause of the `mysite_collector`
# system (api\scripts\social_gate.py). Stored keys alone never turn them on; each run logs "skipped: disabled by owner".
# Keys come from attention_keys.dat (deploy\set-attention-keys.ps1, DPAPI) and are set only around their own step.
# Every uv call uses --frozen so the auto-pulled checkout is never re-locked. No git command runs here.
#
# Exit code: 0 when the fatal steps succeed (non-fatal step failures are logged only), else the first fatal code.
param([switch]$DryRun)

. "$PSScriptRoot\_common.ps1"

$config = Import-MySiteConfig -LogName 'attention-refresh'

# Same data/cache root precedence as start-api.ps1, so cache.data_root() resolves to the API's root.
$configuredDataRoot = if ($config.ContainsKey('DataRoot')) { [string]$config['DataRoot'] } else { '' }
if (-not [string]::IsNullOrWhiteSpace($configuredDataRoot)) {
    $effectiveDataRoot = $configuredDataRoot
    $env:SCREENER_DATA_ROOT = $effectiveDataRoot
} elseif (-not [string]::IsNullOrWhiteSpace([string]$env:SCREENER_DATA_ROOT)) {
    $effectiveDataRoot = [string]$env:SCREENER_DATA_ROOT
} else {
    $effectiveDataRoot = ''
}
if (-not [string]::IsNullOrWhiteSpace([string]$config.CacheRoot)) {
    $effectiveCacheRoot = [string]$config.CacheRoot
} elseif (-not [string]::IsNullOrWhiteSpace($effectiveDataRoot)) {
    $effectiveCacheRoot = Join-Path $effectiveDataRoot 'cache'
} elseif (-not [string]::IsNullOrWhiteSpace([string]$env:SCREENER_CACHE_ROOT)) {
    $effectiveCacheRoot = [string]$env:SCREENER_CACHE_ROOT
} else {
    $effectiveCacheRoot = Join-Path $config.RepoRoot 'api\data\cache'
}
$env:SCREENER_CACHE_ROOT = $effectiveCacheRoot

$script = 'api/scripts/refresh_attention.py'
$uvRun = @('run', '--project', 'api', '--frozen')
$steps = @(
    @{ Name = 'default';            Fatal = $true;  Gate = '';       Args = @('run', '--project', 'api', '--frozen', 'python', $script) },
    @{ Name = 'categories';         Fatal = $true;  Gate = '';       Args = @('run', '--project', 'api', '--frozen', 'python', $script, '--sources', 'categories') },
    @{ Name = 'xsearch';            Fatal = $false; Gate = 'x';      Args = @('run', '--project', 'api', '--frozen', 'python', $script, '--sources', 'xsearch') },
    @{ Name = 'exchange_volume';    Fatal = $false; Gate = '';       Args = @('run', '--project', 'api', '--frozen', 'python', $script, '--sources', 'exchange_volume') },
    @{ Name = 'hyperliquid_volume'; Fatal = $false; Gate = '';       Args = @('run', '--project', 'api', '--frozen', 'python', $script, '--sources', 'hyperliquid_volume') },
    @{ Name = 'trends';             Fatal = $false; Gate = '';       Args = @('run', '--project', 'api', '--frozen', '--with', 'pytrends==4.9.2', 'python', $script, '--sources', 'trends') },
    @{ Name = 'onboarding';         Fatal = $false; Gate = '';       Args = @('run', '--project', 'api', '--frozen', '--with', 'pytrends==4.9.2', 'python', $script, '--sources', 'classify,resolve_wiki,resolve_trends') },
    @{ Name = 'venue_lists';        Fatal = $false; Gate = '';       Args = @('run', '--project', 'api', '--frozen', 'python', $script, '--sources', 'venue_lists') },
    @{ Name = 'enrichment';         Fatal = $false; Gate = '';       Args = @('run', '--project', 'api', '--frozen', 'python', $script, '--sources', 'enrichment') },
    @{ Name = 'pit';                Fatal = $false; Gate = '';       Args = @('run', '--project', 'api', '--frozen', 'python', $script, '--sources', 'pit') },
    @{ Name = 'close_archive';      Fatal = $false; Gate = '';       Args = @('run', '--project', 'api', '--frozen', 'python', $script, '--sources', 'close_archive') },
    @{ Name = 'perp_oi';            Fatal = $false; Gate = 'perp_oi';      Args = @('run', '--project', 'api', '--frozen', 'python', $script, '--sources', 'perp_oi') },
    @{ Name = 'dex_activity';       Fatal = $false; Gate = 'dex_activity'; Args = @('run', '--project', 'api', '--frozen', 'python', $script, '--sources', 'dex_activity') },
    @{ Name = 'reddit';             Fatal = $false; Gate = 'reddit'; Args = @('run', '--project', 'api', '--frozen', 'python', $script, '--sources', 'reddit') },
    @{ Name = 'shadow_signals';     Fatal = $false; Gate = '';       Args = @('run', '--project', 'api', '--frozen', 'python', $script, '--sources', 'shadow_signals') },
    @{ Name = 'calibration';        Fatal = $false; Gate = '';       Args = @('run', '--project', 'api', '--frozen', 'python', $script, '--sources', 'calibration') }
)
$stepLogDir = Join-Path $script:MySiteLogDir 'attention-refresh-steps'

# Demo key inherited from the task environment is captured and cleared immediately; it reaches only `enrichment`.
$demoKey = [Environment]::GetEnvironmentVariable('PAIR_TRADING_COINGECKO_DEMO_KEY', 'Process')
[Environment]::SetEnvironmentVariable('PAIR_TRADING_COINGECKO_DEMO_KEY', $null, 'Process')

if ($DryRun) {
    Write-Host "DRY RUN (nothing started)"
    Write-Host "SCREENER_DATA_ROOT  = $(if ($effectiveDataRoot) { $effectiveDataRoot } else { '(default: user-local data root)' })"
    Write-Host "SCREENER_CACHE_ROOT = $effectiveCacheRoot"
    Write-Host "Demo key variable = $(if (-not [string]::IsNullOrWhiteSpace($demoKey)) { 'set' } else { 'not set' })"
    Write-Host ("gate   social switch      : {0} {1}" -f $config.UvPath, (($uvRun + @('python', 'api/scripts/social_gate.py')) -join ' '))
    Write-Host ("gate   perp_oi switch     : {0} {1}" -f $config.UvPath, (($uvRun + @('python', 'api/scripts/social_gate.py', '--system', 'attention_perp_oi')) -join ' '))
    Write-Host ("gate   dex_activity switch: {0} {1}" -f $config.UvPath, (($uvRun + @('python', 'api/scripts/social_gate.py', '--system', 'attention_dex_activity')) -join ' '))
    foreach ($s in $steps) {
        $gateNote = if ($s.Gate) { " (only when the owner switch is on, gate=$($s.Gate))" } else { '' }
        Write-Host ("step {0,-18} fatal={1} : {2} {3}{4}" -f $s.Name, $s.Fatal, $config.UvPath, ($s.Args -join ' '), $gateNote)
    }
    Write-Host ("step {0,-18} fatal=True : {1} {2} --log-dir {3}" -f 'verify', $config.UvPath, (($uvRun + @('python', 'api/scripts/attention_extra.py')) -join ' '), $stepLogDir)
    Write-Host ("step {0,-18} fatal=False : {1} {2} --sources <verified ok sources>" -f 'record_probe', $config.UvPath, (($uvRun + @('python', 'api/scripts/record_probe.py')) -join ' '))
    exit 0
}

function Invoke-AttentionStep {
    # Runs one uv call, keeps stdout+stderr in <step log dir>\<Name>.log (the verifier reads it) and echoes it.
    # StepEnv values are set for this call only and removed afterwards; they are never printed.
    param([Parameter(Mandatory)][string]$Name, [Parameter(Mandatory)][string[]]$UvArgs, [hashtable]$StepEnv = @{})
    foreach ($k in $StepEnv.Keys) { [Environment]::SetEnvironmentVariable($k, [string]$StepEnv[$k], 'Process') }
    $previous = $ErrorActionPreference
    $ErrorActionPreference = 'Continue'
    try {
        $lines = @(& $config.UvPath @UvArgs 2>&1 | ForEach-Object { "$_" })
        $code = $LASTEXITCODE
    } finally {
        $ErrorActionPreference = $previous
        foreach ($k in $StepEnv.Keys) { [Environment]::SetEnvironmentVariable($k, $null, 'Process') }
    }
    [System.IO.File]::WriteAllLines((Join-Path $stepLogDir "$Name.log"), [string[]]$lines)
    foreach ($line in $lines) { Write-Host $line }
    return $code
}

function Skip-AttentionStep {
    # A skipped gated step still leaves the not-probed line the verifier expects.
    param([Parameter(Mandatory)][string]$Name, [Parameter(Mandatory)][string]$Why)
    Write-MySiteLog "attention refresh step ${Name}: skipped: $Why"
    [System.IO.File]::WriteAllLines((Join-Path $stepLogDir "$Name.log"), [string[]]@("${Name}: not-probed $Why"))
}

Set-Location $config.RepoRoot
New-Item -ItemType Directory -Force -Path $stepLogDir | Out-Null
Get-ChildItem -LiteralPath $stepLogDir -File | Remove-Item -Force

# Keys inherited from the task environment are taken out of it first: they reach only their own step, never the gate.
$inherited = @{}
foreach ($envName in @('REDDIT_CLIENT_ID', 'REDDIT_CLIENT_SECRET', 'X_BEARER_TOKEN')) {
    $inherited[$envName] = [Environment]::GetEnvironmentVariable($envName, 'Process')
    [Environment]::SetEnvironmentVariable($envName, $null, 'Process')
}

# Owner switch for the Reddit and X steps (the `mysite_collector` creator pause). Exit 0 = on; anything else = off.
$gateArgs = $uvRun + @('python', 'api/scripts/social_gate.py')
$socialEnabled = (Invoke-AttentionStep -Name 'social_gate' -UvArgs $gateArgs) -eq 0
$keys = @{}
if ($socialEnabled) { $keys = Import-AttentionKeys -Inherited $inherited }
$inherited = $null

$exit = 0
$failedStep = ''
foreach ($s in $steps) {
    $stepEnv = @{}
    if ($s.Gate -in 'perp_oi', 'dex_activity') {
        $srcGateArgs = $uvRun + @('python', 'api/scripts/social_gate.py', '--system', "attention_$($s.Name)")
        if ((Invoke-AttentionStep -Name "gate_$($s.Name)" -UvArgs $srcGateArgs) -ne 0) {
            Skip-AttentionStep -Name $s.Name -Why 'disabled by owner'
            continue
        }
    } elseif ($s.Gate) {
        if (-not $socialEnabled) {
            Skip-AttentionStep -Name $s.Name -Why 'disabled by owner'
            continue
        }
        if ($s.Gate -eq 'reddit') {
            if (-not ($keys.ContainsKey('REDDIT_CLIENT_ID') -and $keys.ContainsKey('REDDIT_CLIENT_SECRET'))) {
                Skip-AttentionStep -Name $s.Name -Why 'no keys'
                continue
            }
            $stepEnv = @{ REDDIT_CLIENT_ID = $keys['REDDIT_CLIENT_ID']; REDDIT_CLIENT_SECRET = $keys['REDDIT_CLIENT_SECRET'] }
        } else {
            if (-not $keys.ContainsKey('X_BEARER_TOKEN') -or [string]$env:ATTENTION_X_LIVE -ne '1') {
                Skip-AttentionStep -Name $s.Name -Why 'X not live (needs the X token and ATTENTION_X_LIVE=1)'
                continue
            }
            $stepEnv = @{ X_BEARER_TOKEN = $keys['X_BEARER_TOKEN']; X_LIVE = '1' }
        }
    } elseif ($s.Name -eq 'enrichment' -and -not [string]::IsNullOrWhiteSpace($demoKey)) {
        $stepEnv = @{ PAIR_TRADING_COINGECKO_DEMO_KEY = $demoKey }
    }
    Write-MySiteLog "attention refresh step $($s.Name): start"
    $code = Invoke-AttentionStep -Name $s.Name -UvArgs $s.Args -StepEnv $stepEnv
    Write-MySiteLog "attention refresh step $($s.Name): exit $code"
    if ($code -ne 0 -and $s.Fatal -and $exit -eq 0) { $exit = $code; $failedStep = $s.Name }
}
# Owner switch on but keys missing or unreadable: Reddit (and X when ATTENTION_X_LIVE=1) cannot run. Never silent.
if ($socialEnabled) {
    $missing = @()
    if (-not ($keys.ContainsKey('REDDIT_CLIENT_ID') -and $keys.ContainsKey('REDDIT_CLIENT_SECRET'))) { $missing += 'reddit' }
    if ([string]$env:ATTENTION_X_LIVE -eq '1' -and -not $keys.ContainsKey('X_BEARER_TOKEN')) { $missing += 'x' }
    if ($missing.Count -gt 0) {
        Write-MySiteLog "attention refresh: owner switch is on but keys are missing for: $($missing -join ',')"
        Send-DeployAlert -Config $config -Key 'attention_social_keys_missing' -Reason "keys_missing_$($missing -join '_')"
    } else {
        Send-DeployAlert -Config $config -Key 'attention_social_keys_missing' -Resolve
    }
}
$keys = $null
$demoKey = $null

Write-MySiteLog "attention refresh step verify: start"
$code = Invoke-AttentionStep -Name 'verify' -UvArgs ($uvRun + @('python', 'api/scripts/attention_extra.py', '--log-dir', $stepLogDir))
Write-MySiteLog "attention refresh step verify: exit $code"
if ($code -ne 0 -and $exit -eq 0) { $exit = $code; $failedStep = 'verify' }

$okPath = Join-Path $stepLogDir 'probe-ok.txt'
$ok = if (Test-Path -LiteralPath $okPath) { ([System.IO.File]::ReadAllText($okPath)).Trim() } else { '' }
if ([string]::IsNullOrEmpty($ok)) {
    Write-MySiteLog "attention refresh step record_probe: skipped: no source verified ok"
} else {
    Write-MySiteLog "attention refresh step record_probe: start ($ok)"
    $code = Invoke-AttentionStep -Name 'record_probe' -UvArgs ($uvRun + @('python', 'api/scripts/record_probe.py', '--sources', $ok))
    Write-MySiteLog "attention refresh step record_probe: exit $code"
}
Write-MySiteLog "attention refresh finished with exit $exit"
# One deduplicated Telegram alert per failing kind (Send-DeployAlert loads the Telegram values for that call only and
# removes them again); a clean run resolves it.
if ($exit -ne 0) {
    Send-DeployAlert -Config $config -Key 'attention_refresh_failed' -Reason "step_$($failedStep)_exit_$exit"
} else {
    Send-DeployAlert -Config $config -Key 'attention_refresh_failed' -Resolve
}
exit $exit
