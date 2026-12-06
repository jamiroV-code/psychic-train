"""Collector launcher and task registration scripts (Phase 02 Step F-B): read as text, never run."""
from __future__ import annotations

import re
from pathlib import Path

DEPLOY = Path(__file__).resolve().parents[3] / "deploy" / "pair-trading"
LAUNCHER = (DEPLOY / "start-pair-collector.ps1").read_text(encoding="utf-8")
REGISTER = (DEPLOY / "register-collector-task.ps1").read_text(encoding="utf-8")
SECRET = re.compile(r"(?i)(api[_-]?key|secret|token|password|DEMO_KEY|x-cg-demo)")


ROOT_PARAMS = "param(\n    [string]$RepoRoot,\n    [string]$CacheRoot,\n"


def test_launcher_sets_the_flag_for_itself_and_the_api_cache_root():
    assert "$env:PAIR_TRADING_COLLECTOR = '1'" in LAUNCHER
    assert "$env:SCREENER_CACHE_ROOT = $effectiveCacheRoot" in LAUNCHER
    assert "'-m', 'api.data.pair_trading.collector'" in LAUNCHER
    assert "[switch]$DryRun" in LAUNCHER and "DRY-RUN ONLY" in LAUNCHER and "DRY-RUN ONLY" in REGISTER
    assert '. "$PSScriptRoot\\..\\_common.ps1"' in LAUNCHER


def test_launcher_takes_optional_roots_in_the_perp_collector_order():
    """B-h: -RepoRoot / -CacheRoot win, then the config, then (cache only) the inherited variable, then defaults."""
    assert LAUNCHER.startswith("#") and ROOT_PARAMS in LAUNCHER
    assert "Import-MySiteConfig -LogName 'pair-collector' -AllowMissingRepoRoot" in LAUNCHER
    code_order = ["if (-not [string]::IsNullOrWhiteSpace($RepoRoot))", "$effectiveRepoRoot = $configuredRepoRoot",
                  "$effectiveRepoRoot = Split-Path -Parent (Split-Path -Parent $PSScriptRoot)"]
    cache_order = ["$effectiveCacheRoot = $CacheRoot", "$effectiveCacheRoot = $configuredCacheRoot",
                   "$effectiveCacheRoot = $inheritedCacheRoot",
                   "$effectiveCacheRoot = Join-Path $configuredRepoRoot 'api\\data\\cache'",
                   "$effectiveCacheRoot = Join-Path $effectiveRepoRoot 'api\\data\\cache'"]
    for order in (code_order, cache_order):
        positions = [LAUNCHER.index(line) for line in order]
        assert positions == sorted(positions), order
    assert "Push-Location $effectiveRepoRoot" in LAUNCHER and "Set-Location $config.RepoRoot" not in LAUNCHER
    assert "RepoRoot               = $effectiveRepoRoot" in LAUNCHER
    assert "SCREENER_CACHE_ROOT    = $effectiveCacheRoot" in LAUNCHER


def test_registration_passes_the_roots_to_the_launcher_in_that_checkout():
    assert ROOT_PARAMS in REGISTER and "[switch]$Remove" in REGISTER
    assert "$launcher = Join-Path $workDir 'deploy\\pair-trading\\start-pair-collector.ps1'" in REGISTER
    assert "$arguments += \" -RepoRoot `\"$workDir`\"\"" in REGISTER
    assert "$arguments += \" -CacheRoot `\"$($CacheRoot.TrimEnd('\\', '/'))`\"\"" in REGISTER
    assert "-WorkingDirectory $workDir" in REGISTER
    assert "Launcher not found" in REGISTER


def test_registration_is_at_logon_without_elevation_and_has_a_dry_run():
    assert "New-ScheduledTaskTrigger -AtLogOn" in REGISTER
    assert "-RunLevel Limited" in REGISTER and "-LogonType Interactive" in REGISTER
    assert "-RestartCount 3" in REGISTER and "(New-TimeSpan -Minutes 1)" in REGISTER
    assert "-ExecutionTimeLimit ([TimeSpan]::Zero)" in REGISTER
    assert "[switch]$DryRun" in REGISTER and "start-pair-collector.ps1" in REGISTER


def test_no_key_or_secret_name_appears():
    assert not SECRET.search(LAUNCHER) and not SECRET.search(REGISTER)
