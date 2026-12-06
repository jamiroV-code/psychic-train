# Store Telegram bot token and chat ID once for the my_site API and watchdog, protected by Windows DPAPI.
#
#   powershell -NoProfile -ExecutionPolicy Bypass -File deploy\set-telegram-key.ps1 [-FromClipboard] [-Prompt] [-Status] [-Remove]
#
# Default (or -FromClipboard): read "<bot_token>|<chat_id>" from the clipboard, then clear it.
# -Prompt: enter bot token and chat ID at hidden prompts instead.
# -Status: say whether the key file is present (never prints values).
# -Remove: delete the key file.
#
# The file is %LOCALAPPDATA%\my_site\telegram.dat, written with ConvertFrom-SecureString:
# only this Windows user on this PC can decrypt it. It is outside the repo.
param(
    [switch]$FromClipboard,
    [switch]$Prompt,
    [switch]$Status,
    [switch]$Remove
)

. "$PSScriptRoot\_common.ps1"

$keyPath = $script:TelegramKeyPath

function ConvertFrom-TelegramSecure {
    param([Parameter(Mandatory)][System.Security.SecureString]$Secure)
    $bstr = [System.Runtime.InteropServices.Marshal]::SecureStringToBSTR($Secure)
    try {
        return [System.Runtime.InteropServices.Marshal]::PtrToStringBSTR($bstr)
    } finally {
        [System.Runtime.InteropServices.Marshal]::ZeroFreeBSTR($bstr)
    }
}

if ($Remove) {
    if (Test-Path -LiteralPath $keyPath) {
        Remove-Item -LiteralPath $keyPath -Force
        Write-Host "Telegram config file removed: $keyPath"
    } else {
        Write-Host "Telegram config file: absent (nothing to remove)"
    }
    exit 0
}

if ($Status) {
    if (-not (Test-Path -LiteralPath $keyPath)) {
        Write-Host "Telegram config file: absent"
        exit 0
    }
    try {
        $blob = ([System.IO.File]::ReadAllText($keyPath)).Trim()
        $raw = ConvertFrom-TelegramSecure -Secure (ConvertTo-SecureString -String $blob)
        $parsed = $raw | ConvertFrom-Json
        $tokLen = if ($parsed.bot_token) { ([string]$parsed.bot_token).Length } else { 0 }
        $hasChat = -not [string]::IsNullOrWhiteSpace([string]$parsed.chat_id)
        $raw = $null
        Write-Host "Telegram config file: present (bot_token $tokLen chars, chat_id set=$hasChat)"
        exit 0
    } catch {
        Write-Host "Telegram config file: present but unreadable for this user on this PC; re-run deploy\set-telegram-key.ps1"
        exit 1
    }
}

if ($FromClipboard -and $Prompt) {
    Write-Host "Use either -FromClipboard or -Prompt, not both."
    exit 2
}

if ($Prompt) {
    $secToken = Read-Host -Prompt 'Telegram bot token (input hidden)' -AsSecureString
    $secChat = Read-Host -Prompt 'Telegram chat ID (input hidden)' -AsSecureString
    $botToken = (ConvertFrom-TelegramSecure -Secure $secToken).Trim()
    $chatId = (ConvertFrom-TelegramSecure -Secure $secChat).Trim()
} else {
    $clip = [string](Get-Clipboard -Raw)
    if ($null -eq $clip) { $clip = '' }
    $parts = $clip.Trim().Split('|', 2)
    $clip = $null
    if ($parts.Length -ne 2) {
        Write-Host "Clipboard must hold '<bot_token>|<chat_id>' (or use -Prompt)."
        exit 1
    }
    $botToken = $parts[0].Trim()
    $chatId = $parts[1].Trim()
}

if ($botToken.Length -lt 20 -or $botToken -match '[\s''"]' -or [string]::IsNullOrWhiteSpace($chatId) -or $chatId -match '[\s''"]') {
    $botToken = $null
    $chatId = $null
    Write-Host "Not stored: invalid bot_token or chat_id format (no spaces or quotes allowed)."
    exit 1
}

if (-not (Test-Path -LiteralPath $script:MySiteHome)) {
    New-Item -ItemType Directory -Force -Path $script:MySiteHome | Out-Null
}
$payload = (@{ bot_token = $botToken; chat_id = $chatId } | ConvertTo-Json -Compress)
$botToken = $null
$chatId = $null
$blob = ConvertFrom-SecureString -SecureString (ConvertTo-SecureString -String $payload -AsPlainText -Force)
$payload = $null
Set-Content -LiteralPath $keyPath -Value $blob -Encoding Ascii

$acl = 'not changed (DPAPI still protects the content)'
try {
    $null = & icacls $keyPath /inheritance:r /grant:r "$($env:USERDOMAIN)\$($env:USERNAME):(F)" 2>&1
    if ($LASTEXITCODE -eq 0) { $acl = 'current user only' }
} catch {
    $acl = 'not changed (DPAPI still protects the content)'
}

if (-not $Prompt) {
    Set-Clipboard -Value ' '
}
Write-Host "Telegram config stored: $keyPath (DPAPI, this Windows user on this PC; file access: $acl)."
Write-Host "Restart the API to use it: Stop-ScheduledTask mysite-api; Start-ScheduledTask mysite-api"
exit 0
