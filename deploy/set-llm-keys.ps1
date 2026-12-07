# Store the LLM provider keys once for the narrative bot (LLM narrative onboarding), protected by Windows DPAPI.
#
#   powershell -NoProfile -ExecutionPolicy Bypass -File deploy\set-llm-keys.ps1 [-Provider cloudflare|groq] [-Status] [-Remove]
#
# -Provider cloudflare (default): prompts for the Cloudflare Account ID and the Workers AI API token (hidden input).
# -Provider groq: prompts for the Groq API key (only used if Groq is enabled in api\data\llm_onboarding.json).
# -Status: say which values are present (never prints values).
# -Remove: delete the key file.
#
# The file is %LOCALAPPDATA%\my_site\llm_keys.dat, written with ConvertFrom-SecureString: only this Windows user on
# this PC can decrypt it. It is outside the repo. Only deploy\start-narrative-bot.ps1 reads it (Import-LlmKeys).
param(
    [ValidateSet('cloudflare', 'groq')][string]$Provider = 'cloudflare',
    [switch]$Status,
    [switch]$Remove
)

. "$PSScriptRoot\_common.ps1"

$keyPath = $script:LlmKeyPath

function ConvertFrom-LlmSecure {
    param([Parameter(Mandatory)][System.Security.SecureString]$Secure)
    $bstr = [System.Runtime.InteropServices.Marshal]::SecureStringToBSTR($Secure)
    try {
        return [System.Runtime.InteropServices.Marshal]::PtrToStringBSTR($bstr)
    } finally {
        [System.Runtime.InteropServices.Marshal]::ZeroFreeBSTR($bstr)
    }
}

function Read-LlmKeyFile {
    if (-not (Test-Path -LiteralPath $keyPath)) { return @{} }
    $blob = ([System.IO.File]::ReadAllText($keyPath)).Trim()
    $raw = ConvertFrom-LlmSecure -Secure (ConvertTo-SecureString -String $blob)
    $parsed = $raw | ConvertFrom-Json
    $raw = $null
    $out = @{}
    foreach ($name in @('cloudflare_account_id', 'cloudflare_ai_token', 'groq_api_key')) {
        $prop = $parsed.PSObject.Properties[$name]
        $value = if ($prop) { [string]$prop.Value } else { '' }
        if (-not [string]::IsNullOrWhiteSpace($value)) { $out[$name] = $value.Trim() }
        $value = $null
    }
    return $out
}

if ($Remove) {
    if (Test-Path -LiteralPath $keyPath) {
        Remove-Item -LiteralPath $keyPath -Force
        Write-Host "LLM key file removed: $keyPath"
    } else {
        Write-Host "LLM key file: absent (nothing to remove)"
    }
    exit 0
}

if ($Status) {
    if (-not (Test-Path -LiteralPath $keyPath)) {
        Write-Host "LLM key file: absent"
        exit 0
    }
    try {
        $doc = Read-LlmKeyFile
        Write-Host ("LLM key file: present (cloudflare account id set={0}, cloudflare token set={1}, groq key set={2})" -f `
            $doc.ContainsKey('cloudflare_account_id'), $doc.ContainsKey('cloudflare_ai_token'), $doc.ContainsKey('groq_api_key'))
        $doc = $null
        exit 0
    } catch {
        Write-Host "LLM key file: present but unreadable for this user on this PC; re-run deploy\set-llm-keys.ps1"
        exit 1
    }
}

try {
    $doc = Read-LlmKeyFile
} catch {
    Write-Host "Existing LLM key file is unreadable for this user; it will be replaced."
    $doc = @{}
}

if ($Provider -eq 'cloudflare') {
    $secAccount = Read-Host -Prompt 'Cloudflare Account ID (input hidden)' -AsSecureString
    $secToken = Read-Host -Prompt 'Cloudflare Workers AI API token (input hidden)' -AsSecureString
    $account = (ConvertFrom-LlmSecure -Secure $secAccount).Trim()
    $token = (ConvertFrom-LlmSecure -Secure $secToken).Trim()
    if ($account -notmatch '^[0-9a-fA-F]{32}$' -or $token.Length -lt 20 -or $token -match '[\s''"]') {
        $account = $null
        $token = $null
        Write-Host "Not stored: the account id must be 32 hex characters and the token at least 20 characters without spaces or quotes."
        exit 1
    }
    $doc['cloudflare_account_id'] = $account
    $doc['cloudflare_ai_token'] = $token
    $account = $null
    $token = $null
} else {
    $secKey = Read-Host -Prompt 'Groq API key (input hidden)' -AsSecureString
    $key = (ConvertFrom-LlmSecure -Secure $secKey).Trim()
    if ($key.Length -lt 20 -or $key -match '[\s''"]') {
        $key = $null
        Write-Host "Not stored: the key must be at least 20 characters without spaces or quotes."
        exit 1
    }
    $doc['groq_api_key'] = $key
    $key = $null
}

if (-not (Test-Path -LiteralPath $script:MySiteHome)) {
    New-Item -ItemType Directory -Force -Path $script:MySiteHome | Out-Null
}
$payload = ($doc | ConvertTo-Json -Compress)
$doc = $null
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

Write-Host "LLM keys stored: $keyPath (DPAPI, this Windows user on this PC; file access: $acl)."
Write-Host "Restart the narrative bot to use them: Stop-ScheduledTask mysite-narrative-bot; Start-ScheduledTask mysite-narrative-bot"
exit 0
