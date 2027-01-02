# Brings the keys of this PC to the home server, without showing them (plan S7, P7). The owner runs it.
#   powershell -NoProfile -ExecutionPolicy Bypass -File deploy\pc\send-keys.ps1 -Server <you>@<server>
#   ... -Heartbeat     asks only for the ping key of Healthchecks.io, and sends that
#   ... -Solana        sends only the two keys of the Solana providers
# They go over ssh into a file that only you can read. Then, on the server: install.py --take-keys, which wipes that file.
param([Parameter(Mandatory = $true)][string]$Server, [switch]$Heartbeat, [switch]$Solana)
$ErrorActionPreference = "Stop"
. (Join-Path (Split-Path -Parent $PSScriptRoot) "_common.ps1")
$names = @()
if ($Heartbeat) {
    $secure = Read-Host "Paste the ping key of Healthchecks.io (it is not shown)" -AsSecureString
    $env:HEARTBEAT_PING_KEY = (New-Object System.Net.NetworkCredential("", $secure)).Password.Trim()
    $names = @("HEARTBEAT_PING_KEY")
} elseif ($Solana) {
    $files = [ordered]@{ "SOLANA_PINAX_KEY" = "pinax-key.dat"; "SOLANA_MARKET_KEY" = "graph-market-key.dat" }
    foreach ($n in $files.Keys) {
        $path = Join-Path $env:LOCALAPPDATA "my_site\$($files[$n])"
        if (Test-Path -LiteralPath $path) {
            $secure = ConvertTo-SecureString -String ([IO.File]::ReadAllText($path).Trim())
            [Environment]::SetEnvironmentVariable($n, (New-Object System.Net.NetworkCredential("", $secure)).Password.Trim(), "Process")
        }
    }
    $names = @($files.Keys)
} else {
    Import-TelegramConfig; Import-FredApiKey; Import-LseApiKey; Import-LlmKeys
    $stream = Import-StreamKeys
    foreach ($k in $stream.Keys) { [Environment]::SetEnvironmentVariable($k, $stream[$k], "Process") }
    foreach ($n in "PAIR_TRADING_COINGECKO_DEMO_KEY", "SEC_EDGAR_USER_AGENT") {
        if (-not [Environment]::GetEnvironmentVariable($n, "Process")) {
            [Environment]::SetEnvironmentVariable($n, [Environment]::GetEnvironmentVariable($n, "User"), "Process")
        }
    }
    $names = @("TELEGRAM_BOT_TOKEN", "TELEGRAM_CHAT_ID", "FRED_API_KEY", "LSE_API_KEY", "PAIR_TRADING_COINGECKO_DEMO_KEY", "CLOUDFLARE_ACCOUNT_ID",
        "CLOUDFLARE_AI_TOKEN", "GROQ_API_KEY", "NARRATIVE_GITHUB_TOKEN", "NARRATIVE_YOUTUBE_KEY", "NARRATIVE_NEYNAR_KEY", "NARRATIVE_MONID_KEY",
        "SEC_EDGAR_USER_AGENT")
}
$lines = foreach ($n in $names) {
    $value = [Environment]::GetEnvironmentVariable($n, "Process")
    if ([string]::IsNullOrWhiteSpace($value)) { Write-Host "not on this PC: $n" -ForegroundColor Yellow } else { "$n=$($value.Trim())" }
}
$lines | & ssh $Server "umask 077; rm -f .mysite-keys; cat > .mysite-keys"
$code = $LASTEXITCODE
$count = @($lines).Count
$lines = $null
foreach ($n in $names) { [Environment]::SetEnvironmentVariable($n, $null, "Process") }
if ($code -ne 0) { Write-Host "Not sent (ssh said $code)." -ForegroundColor Red; exit 1 }
Write-Host "$count keys are on the server. NOW, on the server:"
Write-Host "  sudo /usr/bin/python3 /opt/my_site/deploy/linux/install.py --take-keys ~/.mysite-keys"
