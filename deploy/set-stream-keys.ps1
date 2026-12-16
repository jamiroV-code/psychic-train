# Store keyed narrative stream API keys once for the night voices runner, protected by Windows DPAPI.
#
#   powershell -NoProfile -ExecutionPolicy Bypass -File deploy\set-stream-keys.ps1 [-Source github|youtube|neynar|monid] [-Status] [-Remove]
#
# -Source github|youtube|neynar|monid: prompts for that provider's key (hidden input).
# -Status: say which values are present (never prints values).
# -Remove: delete the key file.
#
# The file is %LOCALAPPDATA%\my_site\stream_keys.dat, written with ConvertFrom-SecureString: only this Windows user on
# this PC can decrypt it. It is outside the repo. Only deploy\run-attention-voices.ps1 reads it.
# Storing keys does NOT turn any step on: each step stays off until its terms row is approved and its switch is on.
param(
    [ValidateSet('github', 'youtube', 'neynar', 'monid')][string]$Source = 'github',
    [switch]$Status,
    [switch]$Remove
)

. "$PSScriptRoot\_common.ps1"

$keyPath = $script:StreamKeyPath
$fields = @('github', 'youtube', 'neynar', 'monid')

function ConvertFrom-StreamSecure {
    param([Parameter(Mandatory)][System.Security.SecureString]$Secret)
    $bstr = [System.Runtime.InteropServices.Marshal]::SecureStringToBSTR($Secret)
    try {
        return [System.Runtime.InteropServices.Marshal]::PtrToStringBSTR($bstr)
    } finally {
        [System.Runtime.InteropServices.Marshal]::ZeroFreeBSTR($bstr)
    }
}

function Read-StreamKeyFile {
    if (-not (Test-Path -LiteralPath $keyPath)) { return @{} }
    $blob = ([System.IO.File]::ReadAllText($keyPath)).Trim()
    $raw = ConvertFrom-StreamSecure -Secret (ConvertTo-SecureString -String $blob)
    $parsed = $raw | ConvertFrom-Json
    $raw = $null
    $out = @{}
    foreach ($name in $fields) {
        $prop = $parsed.PSObject.Properties[$name]
        $tok = if ($prop) { [string]$prop.Value } else { '' }
        if (-not [string]::IsNullOrWhiteSpace($tok)) { $out[$name] = $tok.Trim() }
        $tok = $null
    }
    return $out
}

function Test-StreamKeyShape {
    param([string]$Tok)
    return ($Tok.Length -ge 8 -and $Tok -notmatch '[\s''"]')
}

if ($Remove) {
    if (Test-Path -LiteralPath $keyPath) {
        Remove-Item -LiteralPath $keyPath -Force
        Write-Host "Stream key file removed: $keyPath"
    } else {
        Write-Host "Stream key file: absent (nothing to remove)"
    }
    exit 0
}

if ($Status) {
    if (-not (Test-Path -LiteralPath $keyPath)) {
        Write-Host "Stream key file: absent"
        exit 0
    }
    try {
        $doc = Read-StreamKeyFile
        Write-Host ("Stream key file: present (github={0}, youtube={1}, neynar={2}, monid={3})" -f `
            $doc.ContainsKey('github'), $doc.ContainsKey('youtube'), $doc.ContainsKey('neynar'), $doc.ContainsKey('monid'))
        $doc = $null
        exit 0
    } catch {
        Write-Host "Stream key file: present but unreadable for this user on this PC; re-run deploy\set-stream-keys.ps1"
        exit 1
    }
}

try {
    $doc = Read-StreamKeyFile
} catch {
    Write-Host "Existing stream key file is unreadable for this user; it will be replaced."
    $doc = @{}
}

$secret = Read-Host -Prompt "Enter $Source stream key (input hidden)" -AsSecureString
$tok = (ConvertFrom-StreamSecure -Secret $secret).Trim()
$secret = $null
if (-not (Test-StreamKeyShape -Tok $tok)) {
    $tok = $null
    Write-Host "Not stored: the key must be at least 8 characters without spaces or quotes."
    exit 1
}
$doc[$Source] = $tok
$tok = $null

if (-not (Test-Path -LiteralPath $script:MySiteHome)) {
    New-Item -ItemType Directory -Force -Path $script:MySiteHome | Out-Null
}
$payload = ($doc | ConvertTo-Json -Compress)
$doc = $null
$secPayload = ConvertTo-SecureString -String $payload -AsPlainText -Force
$payload = $null
$encrypted = ConvertFrom-SecureString -SecureString $secPayload
$secPayload = $null
$tmpPath = "$keyPath.tmp"
[System.IO.File]::WriteAllText($tmpPath, $encrypted)
$encrypted = $null
Move-Item -LiteralPath $tmpPath -Destination $keyPath -Force
Write-Host "Stream key stored for $Source in $keyPath (DPAPI-protected; never printed)."
