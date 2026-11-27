"""Archive launcher, task registration and README (Phase 06 Stage 1, S1-F2a, S1-H1): read as text, never run."""
from __future__ import annotations

import re
from pathlib import Path

DEPLOY = Path(__file__).resolve().parents[3] / "deploy" / "pair-trading"
LAUNCHER_PATH, REGISTER_PATH, README_PATH = (DEPLOY / "start-pair-archive.ps1", DEPLOY / "register-archive-task.ps1",
                                             DEPLOY / "README-archive.md")
LAUNCHER, REGISTER, README = (p.read_text(encoding="utf-8") for p in (LAUNCHER_PATH, REGISTER_PATH, README_PATH))
TASKS = (Path(__file__).resolve().parents[3] / "deploy" / "register-tasks.ps1").read_text(encoding="utf-8")
KEY_ENV = "PAIR_TRADING_COINGECKO_DEMO_KEY"


def test_launcher_shape_matches_the_collector_launcher():
    assert "param([switch]$DryRun)" in LAUNCHER
    assert '. "$PSScriptRoot\\..\\_common.ps1"' in LAUNCHER
    assert "Import-MySiteConfig -LogName 'pair-archive'" in LAUNCHER
    assert "if ($config.CacheRoot) { $env:SCREENER_CACHE_ROOT = [string]$config.CacheRoot }" in LAUNCHER
    assert "Set-Location $config.RepoRoot" in LAUNCHER
    assert "'run', '--project', 'api', 'python', 'api/scripts/pair_trading_archive_supply.py'" in LAUNCHER
    assert "DRY-RUN ONLY" not in LAUNCHER and "NOT RUN" in LAUNCHER


def test_dry_run_flag_is_passed_only_under_dry_run_and_exit_codes_are_logged():
    assert "if ($DryRun) { $archiveArgs += '--dry-run' }" in LAUNCHER
    assert LAUNCHER.count("--dry-run") == 1
    for meaning in ("0 done", "1 nothing written", "2 written with flagged items", "3 required source not approved"):
        assert meaning in LAUNCHER


def test_launcher_never_handles_the_key_value_or_a_hard_coded_path():
    assert f"{KEY_ENV} =" not in LAUNCHER and f"Write-Host $env:{KEY_ENV}" not in LAUNCHER
    assert f"if ($env:{KEY_ENV}) {{ 'set' }} else {{ 'not set' }}" in LAUNCHER
    assert not re.search(r"CG-[A-Za-z0-9]{10,}", LAUNCHER + REGISTER + README)
    for text in (LAUNCHER, REGISTER):
        assert "my_site-pair-trading" not in text and "C:\\Users" not in text and "C:/Users" not in text


def test_registration_is_daily_at_noon_current_user_without_elevation():
    assert "New-ScheduledTaskTrigger -Daily -At '12:00'" in REGISTER
    assert "-StartWhenAvailable" in REGISTER
    assert "New-ScheduledTaskPrincipal -UserId $user -LogonType Interactive -RunLevel Limited" in REGISTER
    for bad in ("S4U", "ServiceAccount", "SYSTEM", "-RunLevel Highest"):
        assert bad not in REGISTER
    assert "[switch]$DryRun" in REGISTER and "start-pair-archive.ps1" in REGISTER
    assert "$taskName = 'mysite-pair-archive'" in REGISTER
    assert "mysite-pair-archive" not in TASKS and "register-archive-task" not in TASKS


def test_readme_names_the_variable_never_a_value_and_states_the_rules():
    assert KEY_ENV in README and f"{KEY_ENV}=" not in README.replace(f"{KEY_ENV}=<", "")
    for phrase in ("not in git", "backup", "gaps(", "--review", "DPAPI", "%APPDATA%\\Microsoft\\Protect",
                   "stored CoinGecko file unreadable", "setx"):
        assert phrase in README, phrase


def test_files_are_ascii_and_lf():
    for p in (LAUNCHER_PATH, REGISTER_PATH, README_PATH):
        raw = p.read_bytes()
        raw.decode("ascii")
        assert b"\r\n" not in raw, p.name
