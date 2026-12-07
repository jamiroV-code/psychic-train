# Store the Reddit and X API keys once for the PC attention refresh, protected by Windows DPAPI.
#
#   powershell -NoProfile -ExecutionPolicy Bypass -File deploy\set-attention-keys.ps1 [-Source reddit|x] [-Status] [-Remove]
#
# -Source reddit (default): prompts for the Reddit client id and client secret (hidden input).
# -Source x: prompts for the X API token (hidden input).
# -Status: say which values are present (never prints values).
# -Remove: delete the key file.
#
# The file is %LOCALAPPDATA%\my_site\attention_keys.dat, written with ConvertFrom-SecureString: only this Windows user on
# this PC can decrypt it. It is outside the repo. Only deploy\run-attention-refresh.ps1 reads it (Import-AttentionKeys).
# Storing keys does NOT turn the Reddit/X steps on: they stay off until the owner enables the switch (deploy\README.md,
# "PC attention refresh").
param(
    [ValidateSet('reddit', 'x')][string]$Source = 'reddit',
    [switch]$Status,
    [switch]$Remove
)

. "$PSScriptRoot\_common.ps1"

$keyPath = $script:AttentionKeyPath
$fields = @('reddit_client_id', 'reddit_client_secret', 'x_bearer_token')

function ConvertFrom-AttentionSecure {
    param([Parameter(Mandatory)][System.Security.SecureString]$Secure)
    $bstr = [System.Runtime.InteropServices.Marshal]::SecureStringToBSTR($Secure)
    try {
        return [System.Runtime.InteropServices.Marshal]::PtrToStringBSTR($bstr)
    } finally {
        [System.Runtime.InteropServices.Marshal]::ZeroFreeBSTR($bstr)
    }
}

function Read-AttentionKeyFile {
    if (-not (Test-Path -LiteralPath $keyPath)) { return @{} }
    $blob = ([System.IO.File]::ReadAllText($keyPath)).Trim()
    $raw = ConvertFrom-AttentionSecure -Secure (ConvertTo-SecureString -String $blob)
    $parsed = $raw | ConvertFrom-Json
    $raw = $null
    $out = @{}
    foreach ($name in $fields) {
        $prop = $parsed.PSObject.Properties[$name]
        $value = if ($prop) { [string]$prop.Value } else { '' }
        if (-not [string]::IsNullOrWhiteSpace($value)) { $out[$name] = $value.Trim() }
    }
    return $out
}

function Test-KeyShape {
    param([string]$Value)
    return ($Value.Length -ge 8 -and $Value -notmatch '[\s''"]')
}

if ($Remove) {
    if (Test-Path -LiteralPath $keyPath) {
        Remove-Item -LiteralPath $keyPath -Force
        Write-Host "Attention key file removed: $keyPath"
    } else {
        Write-Host "Attention key file: absent (nothing to remove)"
    }
    exit 0
}

if ($Status) {
    if (-not (Test-Path -LiteralPath $keyPath)) {
        Write-Host "Attention key file: absent"
        exit 0
    }
    try {
        $doc = Read-AttentionKeyFile
        Write-Host ("Attention key file: present (reddit id set={0}, reddit secret set={1}, x token set={2})" -f `
            $doc.ContainsKey('reddit_client_id'), $doc.ContainsKey('reddit_client_secret'), $doc.ContainsKey('x_bearer_token'))
        $doc = $null
        exit 0
    } catch {
        Write-Host "Attention key file: present but unreadable for this user on this PC; re-run deploy\set-attention-keys.ps1"
        exit 1
    }
}

try {
    $doc = Read-AttentionKeyFile
} catch {
    Write-Host "Existing attention key file is unreadable for this user; it will be replaced."
    $doc = @{}
}

if ($Source -eq 'reddit') {
    $secId = Read-Host -Prompt 'Reddit client id (input hidden)' -AsSecureString
    $secValue = Read-Host -Prompt 'Reddit client secret (input hidden)' -AsSecureString
    $id = (ConvertFrom-AttentionSecure -Secure $secId).Trim()
    $value = (ConvertFrom-AttentionSecure -Secure $secValue).Trim()
    if (-not (Test-KeyShape $id) -or -not (Test-KeyShape $value)) {
        $id = $null
        $value = $null
        Write-Host "Not stored: each value must be at least 8 characters without spaces or quotes."
        exit 1
    }
    $doc['reddit_client_id'] = $id
    $doc['reddit_client_secret'] = $value
    $id = $null
    $value = $null
} else {
    $secValue = Read-Host -Prompt 'X API token (input hidden)' -AsSecureString
    $value = (ConvertFrom-AttentionSecure -Secure $secValue).Trim()
    if (-not (Test-KeyShape $value)) {
        $value = $null
        Write-Host "Not stored: the token must be at least 8 characters without spaces or quotes."
        exit 1
    }
    $doc['x_bearer_token'] = $value
    $value = $null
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

Write-Host "Attention keys stored: $keyPath (DPAPI, this Windows user on this PC; file access: $acl)."
Write-Host "They are used from the next mysite-attention-refresh run, only if the owner switch is on (deploy\README.md)."
exit 0
