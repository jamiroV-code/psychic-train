"""WP6 Step 45: Night voice launcher shape and Windows behaviour tests (AC-19, FR-18)."""
from __future__ import annotations

import os
from pathlib import Path
import re
import subprocess

import pytest

from api.tests.network_guard import deny_network

REPO_ROOT = Path(__file__).resolve().parents[3]
DEPLOY = REPO_ROOT / "deploy"
VOICES = DEPLOY / "run-attention-voices.ps1"
MORNING = DEPLOY / "run-attention-refresh.ps1"


@pytest.fixture(autouse=True)
def _no_net(monkeypatch):
    deny_network(monkeypatch)


def _read() -> str:
    return VOICES.read_text(encoding="utf-8")


def test_voices_launcher_has_exactly_the_two_steps_in_order_both_non_fatal_and_gated():
    # Pin move (P2 step 12): append github_dev, youtube_channels, farcaster, tiktok_rotated after news_gov.
    text = _read()
    names = re.findall(r"Name\s*=\s*'([^']+)'", text)
    assert names == [
        "telegram_channels", "news_gov",
        "github_dev", "youtube_channels", "farcaster", "reddit_monid", "tiktok_rotated",   # Reddit first (23-12-26)
    ]
    systems = re.findall(r"System\s*=\s*'([^']+)'", text)
    assert systems == [
        "attention_telegram_channels", "attention_news_gov",
        "attention_github_dev", "attention_youtube_channels",
        "attention_farcaster", "attention_tiktok_rotated", "attention_tiktok_rotated",   # Reddit shares the Monid switch
    ]
    fatals = re.findall(r"Fatal\s*=\s*(\$(?:true|false))", text, re.IGNORECASE)
    assert [f.lower() for f in fatals] == ["$false"] * 7
    assert "api/scripts/social_gate.py" in text
    assert "--system" in text
    assert "skipped: disabled by owner" in text
    assert "Import-StreamKeys" in text


def test_voices_launcher_passes_no_key_has_no_stepenv_and_never_calls_the_social_gate_or_verify():
    text = _read()
    low = text.lower()
    assert "stepenv" not in low
    assert "attention_keys.dat" not in low
    assert "attention_extra.py" not in low
    assert "record_probe.py" not in low
    assert "https://" not in low
    for banned in ("merge", "stash", "rebase", "authorization", "bearer", "credential", "password"):
        assert banned not in low, f"banned word {banned!r} found"


def test_voices_launcher_dry_run_lists_the_two_gates():
    text = _read()
    assert "if ($DryRun)" in text
    assert "attention_telegram_channels" in text
    assert "attention_news_gov" in text


def test_voices_launcher_skips_when_another_run_holds_its_lock():
    text = _read()
    assert "attention-voices.lock" in text
    assert "FileShare]::None" in text
    assert "skipped: already running" in text


def test_voices_launcher_exit_code_is_0_unless_the_config_cannot_load():
    text = _read()
    assert "Import-MySiteConfig -LogName 'attention-voices'" in text
    assert text.rstrip().endswith("exit 0")


def test_voices_launcher_is_lf_only_and_uses_uv_frozen():
    raw = VOICES.read_bytes()
    assert b"\r\n" not in raw
    text = raw.decode("utf-8")
    assert "'--frozen'" in text


def test_the_morning_launcher_is_unchanged():
    text = MORNING.read_text(encoding="utf-8")
    assert "telegram_channels" not in text
    assert "news_gov" not in text
    for name in ("github_dev", "youtube_channels", "farcaster", "tiktok_rotated"):
        assert name not in text, name


@pytest.mark.skipif(os.name != "nt", reason="Windows PowerShell behaviour test")
def test_voices_launcher_windows_gate_behaviour(tmp_path):
    # Fake uv.cmd: gate for attention_telegram_channels -> rc 0, attention_news_gov -> rc 3; records calls
    log_calls = tmp_path / "uv_calls.log"
    fake_uv = tmp_path / "fake_uv.cmd"
    fake_uv.write_text(
        "@echo off\r\n"
        f"echo %*>> \"{log_calls}\"\r\n"
        "echo %* | findstr /C:\"attention_news_gov\" >nul && exit /b 3\r\n"
        "exit /b 0\r\n",
        encoding="ascii",
    )
    site_home = tmp_path / "my_site"
    site_home.mkdir()
    cfg = site_home / "deploy.psd1"
    data_dir = tmp_path / "data"
    data_dir.mkdir()
    cfg.write_text(
        "@{\n"
        f"  RepoRoot = '{REPO_ROOT}'\n"
        f"  UvPath = '{fake_uv}'\n"
        "  PnpmPath = 'x'\n"
        "  TailscaleExe = 'x'\n"
        "  ApiPort = 18123\n"
        "  WebPort = 18124\n"
        "  MaxWaitSeconds = 1\n"
        f"  DataRoot = '{data_dir}'\n"
        "  CacheRoot = ''\n"
        "}\n",
        encoding="utf-8",
    )
    env = dict(os.environ)
    env["LOCALAPPDATA"] = str(tmp_path)
    env["PAIR_TRADING_SOURCES_PATH"] = str(tmp_path / "pending_sources.json")
    proc = subprocess.run(
        ["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(VOICES)],
        capture_output=True,
        text=True,
        env=env,
        timeout=30,
    )
    assert proc.returncode == 0, proc.stderr
    calls = log_calls.read_text(encoding="utf-8")
    assert "--sources telegram_channels" in calls
    assert "--sources news_gov" not in calls
    assert "news_gov: skipped: disabled by owner" in proc.stdout
