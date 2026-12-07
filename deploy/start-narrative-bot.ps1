# Start the narrative bot (LLM narrative onboarding): Telegram long-poll for approve/reject buttons plus the once-a-day
# proposal pass. Run by the mysite-narrative-bot task (deploy\register-narrative-bot-task.ps1).
#
#   powershell -NoProfile -ExecutionPolicy Bypass -File deploy\start-narrative-bot.ps1 [-DryRun]
#
# Loads the Telegram settings (telegram.dat) and the LLM keys (llm_keys.dat) into THIS process only, exports the same
# data/cache roots as start-api.ps1 (so approved choices land where the API reads them), sets
# SCREENER_NARRATIVE_BOT=1 (the bot refuses to start without it) and runs the bot with --frozen. The feature stays
# inactive while api\data\llm_onboarding.json says mode "off". No repository command runs here.
param([switch]$DryRun)

. "$PSScriptRoot\_common.ps1"

$config = Import-MySiteConfig -LogName 'narrative-bot'

# Same data/cache root precedence as start-api.ps1.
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

$botArgs = @('run', '--project', 'api', '--frozen', 'python', '-m', 'api.data.attention.llm_onboarding_bot')

if ($DryRun) {
    Write-Host "DRY RUN (nothing started)"
    Write-Host "SCREENER_DATA_ROOT  = $(if ($effectiveDataRoot) { $effectiveDataRoot } else { '(default: user-local data root)' })"
    Write-Host "SCREENER_CACHE_ROOT = $effectiveCacheRoot"
    Write-Host "Telegram config     = $(Get-TelegramConfigSource)"
    Write-Host "LLM key file        = $(if (Test-Path -LiteralPath $script:LlmKeyPath) { 'present' } else { 'absent' })"
    Write-Host "command             = $($config.UvPath) $($botArgs -join ' ')"
    exit 0
}

Import-TelegramConfig
Import-LlmKeys
$env:SCREENER_NARRATIVE_BOT = '1'
$env:SCREENER_REFRESH_WORKER = '0'

Set-Location $config.RepoRoot
Write-MySiteLog 'narrative bot: start'
& $config.UvPath @botArgs
$code = $LASTEXITCODE
Write-MySiteLog "narrative bot: exit $code"
exit $code
