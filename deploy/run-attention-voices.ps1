# Run the nightly keyless voice collectors on this PC: telegram_channels then news_gov.
#
#   powershell -NoProfile -ExecutionPolicy Bypass -File deploy\run-attention-voices.ps1 [-DryRun]
#
# Both steps are non-fatal and gated by their own owner switch and terms record via
# api\scripts\social_gate.py --system <name>. No key is read or passed. Every uv call uses --frozen.
# An exclusive lock file (attention-voices.lock) prevents overlapping runs; a second start skips cleanly.
# Exit code: 0 unless the deploy config cannot load.
param([switch]$DryRun)

. "$PSScriptRoot\_common.ps1"

$config = Import-MySiteConfig -LogName 'attention-voices'

# Same data/cache root precedence as run-attention-refresh.ps1, so cache.data_root() resolves to the API root.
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
    @{
        Name   = 'telegram_channels'
        Fatal  = $false
        System = 'attention_telegram_channels'
        Args   = @('run', '--project', 'api', '--frozen', 'python', $script, '--sources', 'telegram_channels')
    },
    @{
        Name   = 'news_gov'
        Fatal  = $false
        System = 'attention_news_gov'
        Args   = @('run', '--project', 'api', '--frozen', 'python', $script, '--sources', 'news_gov')
    }
)
$stepLogDir = Join-Path $script:MySiteLogDir 'attention-voices-steps'
$lockPath = Join-Path $script:MySiteLogDir 'attention-voices.lock'

if ($DryRun) {
    Write-Host "DRY RUN (nothing started)"
    Write-Host "SCREENER_DATA_ROOT  = $(if ($effectiveDataRoot) { $effectiveDataRoot } else { '(default: user-local data root)' })"
    Write-Host "SCREENER_CACHE_ROOT = $effectiveCacheRoot"
    foreach ($s in $steps) {
        $gateArgs = $uvRun + @('python', 'api/scripts/social_gate.py', '--system', $s.System)
        Write-Host ("gate   {0,-28}: {1} {2}" -f $s.System, $config.UvPath, ($gateArgs -join ' '))
    }
    foreach ($s in $steps) {
        Write-Host ("step   {0,-28} fatal={1} : {2} {3} (gate={4})" -f $s.Name, $s.Fatal, $config.UvPath, ($s.Args -join ' '), $s.System)
    }
    exit 0
}

function Invoke-VoiceStep {
    param(
        [Parameter(Mandatory = $true)][string]$Name,
        [Parameter(Mandatory = $true)][string[]]$UvArgs
    )
    New-Item -ItemType Directory -Force -Path $stepLogDir | Out-Null
    $stepLog = Join-Path $stepLogDir "$Name.log"
    Write-MySiteLog "voice step start: $Name"
    Push-Location $config.RepoRoot
    try {
        $prevEap = $ErrorActionPreference
        $ErrorActionPreference = 'Continue'
        try {
            $output = & $config.UvPath @UvArgs 2>&1
            $code = $LASTEXITCODE
        } finally {
            $ErrorActionPreference = $prevEap
        }
        $lines = @($output | ForEach-Object { [string]$_ })
        Set-Content -Path $stepLog -Value $lines -Encoding UTF8
        foreach ($ln in $lines) {
            Write-MySiteLog "[$Name] $ln"
        }
        Write-MySiteLog "voice step done: $Name rc=$code"
        return $code
    } finally {
        Pop-Location
    }
}

function Test-VoiceGate {
    param([Parameter(Mandatory = $true)][string]$SystemId)
    Push-Location $config.RepoRoot
    try {
        $prevEap = $ErrorActionPreference
        $ErrorActionPreference = 'Continue'
        try {
            $gateArgs = $uvRun + @('python', 'api/scripts/social_gate.py', '--system', $SystemId)
            & $config.UvPath @gateArgs *> $null
            return $LASTEXITCODE
        } finally {
            $ErrorActionPreference = $prevEap
        }
    } finally {
        Pop-Location
    }
}

New-Item -ItemType Directory -Force -Path $script:MySiteLogDir | Out-Null
$lockStream = $null
try {
    $lockStream = [System.IO.File]::Open(
        $lockPath,
        [System.IO.FileMode]::OpenOrCreate,
        [System.IO.FileAccess]::ReadWrite,
        [System.IO.FileShare]::None
    )
} catch [System.IO.IOException] {
    Write-Host "skipped: already running"
    Write-MySiteLog "skipped: already running"
    exit 0
}

try {
    foreach ($s in $steps) {
        $gateRc = Test-VoiceGate -SystemId $s.System
        if ($gateRc -ne 0) {
            Write-Host "$($s.Name): skipped: disabled by owner"
            Write-MySiteLog "$($s.Name): skipped: disabled by owner (gate rc=$gateRc)"
            continue
        }
        Invoke-VoiceStep -Name $s.Name -UvArgs $s.Args | Out-Null
    }
} finally {
    if ($null -ne $lockStream) {
        $lockStream.Close()
        $lockStream.Dispose()
    }
    Remove-Item -Path $lockPath -Force -ErrorAction SilentlyContinue
}

exit 0
