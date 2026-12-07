# Run the daily attention refresh ON THIS PC (LLM narrative onboarding P-1 / F2): the same refresh_attention.py
# steps as .github/workflows/attention-refresh.yml, written to the PC data root the API reads. GitHub's committed
# copy never reaches the PC cache root, so without this task the PC coin ledger, CoinGecko/Wikipedia/volume series
# and the Trends store stay frozen.
#
#   powershell -NoProfile -ExecutionPolicy Bypass -File deploy\run-attention-refresh.ps1 [-DryRun]
#
# Steps, in workflow order (attention-refresh.yml lines 62, 68, 193, 200, 213, 234):
#   1 default sources (fatal)        2 categories (fatal)
#   3 exchange_volume (non-fatal)    4 hyperliquid_volume (non-fatal)
#   5 trends (non-fatal, with pytrends)   6 classify,resolve_wiki,resolve_trends (non-fatal, with pytrends)
# Never run here: the probe recorder (it writes a tracked repo file and would block the auto-pull), the Reddit step
# (stays on GitHub, see deploy\README.md) and the optional X step. Every uv call uses --frozen so the auto-pulled
# checkout is never re-locked. No git command runs here.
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
$steps = @(
    @{ Name = 'default';            Fatal = $true;  Args = @('run', '--project', 'api', '--frozen', 'python', $script) },
    @{ Name = 'categories';         Fatal = $true;  Args = @('run', '--project', 'api', '--frozen', 'python', $script, '--sources', 'categories') },
    @{ Name = 'exchange_volume';    Fatal = $false; Args = @('run', '--project', 'api', '--frozen', 'python', $script, '--sources', 'exchange_volume') },
    @{ Name = 'hyperliquid_volume'; Fatal = $false; Args = @('run', '--project', 'api', '--frozen', 'python', $script, '--sources', 'hyperliquid_volume') },
    @{ Name = 'trends';             Fatal = $false; Args = @('run', '--project', 'api', '--frozen', '--with', 'pytrends==4.9.2', 'python', $script, '--sources', 'trends') },
    @{ Name = 'onboarding';         Fatal = $false; Args = @('run', '--project', 'api', '--frozen', '--with', 'pytrends==4.9.2', 'python', $script, '--sources', 'classify,resolve_wiki,resolve_trends') }
)

if ($DryRun) {
    Write-Host "DRY RUN (nothing started)"
    Write-Host "SCREENER_DATA_ROOT  = $(if ($effectiveDataRoot) { $effectiveDataRoot } else { '(default: user-local data root)' })"
    Write-Host "SCREENER_CACHE_ROOT = $effectiveCacheRoot"
    foreach ($s in $steps) {
        Write-Host ("step {0,-18} fatal={1} : {2} {3}" -f $s.Name, $s.Fatal, $config.UvPath, ($s.Args -join ' '))
    }
    exit 0
}

Set-Location $config.RepoRoot
$exit = 0
foreach ($s in $steps) {
    Write-MySiteLog "attention refresh step $($s.Name): start"
    $stepArgs = $s.Args
    & $config.UvPath @stepArgs
    $code = $LASTEXITCODE
    Write-MySiteLog "attention refresh step $($s.Name): exit $code"
    if ($code -ne 0 -and $s.Fatal -and $exit -eq 0) { $exit = $code }
}
Write-MySiteLog "attention refresh finished with exit $exit"
exit $exit
