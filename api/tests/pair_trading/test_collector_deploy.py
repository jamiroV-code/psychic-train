"""Collector launcher and task registration scripts (Phase 02 Step F-B): read as text, never run."""
from __future__ import annotations

import re
from pathlib import Path

DEPLOY = Path(__file__).resolve().parents[3] / "deploy" / "pair-trading"
LAUNCHER = (DEPLOY / "start-pair-collector.ps1").read_text(encoding="utf-8")
REGISTER = (DEPLOY / "register-collector-task.ps1").read_text(encoding="utf-8")
SECRET = re.compile(r"(?i)(api[_-]?key|secret|token|password|DEMO_KEY|x-cg-demo)")


def test_launcher_sets_the_flag_for_itself_and_the_api_cache_root():
    assert "$env:PAIR_TRADING_COLLECTOR = '1'" in LAUNCHER
    assert "if ($config.CacheRoot) { $env:SCREENER_CACHE_ROOT = [string]$config.CacheRoot }" in LAUNCHER
    assert "'-m', 'api.data.pair_trading.collector'" in LAUNCHER
    assert "param([switch]$DryRun)" in LAUNCHER and "DRY-RUN ONLY" in LAUNCHER and "DRY-RUN ONLY" in REGISTER
    assert '. "$PSScriptRoot\\..\\_common.ps1"' in LAUNCHER


def test_registration_is_at_logon_without_elevation_and_has_a_dry_run():
    assert "New-ScheduledTaskTrigger -AtLogOn" in REGISTER
    assert "-RunLevel Limited" in REGISTER and "-LogonType Interactive" in REGISTER
    assert "-RestartCount 3" in REGISTER and "(New-TimeSpan -Minutes 1)" in REGISTER
    assert "-ExecutionTimeLimit ([TimeSpan]::Zero)" in REGISTER
    assert "[switch]$DryRun" in REGISTER and "start-pair-collector.ps1" in REGISTER


def test_no_key_or_secret_name_appears():
    assert not SECRET.search(LAUNCHER) and not SECRET.search(REGISTER)
