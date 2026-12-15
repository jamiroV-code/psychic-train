"""WP6 Step 46: Scheduled task registration script shape tests (AC-19, FR-14)."""
from __future__ import annotations

import os
from pathlib import Path
import re
import subprocess

import pytest

from api.tests.network_guard import deny_network

REPO_ROOT = Path(__file__).resolve().parents[3]
REG = REPO_ROOT / "deploy" / "register-attention-voices-tasks.ps1"


@pytest.fixture(autouse=True)
def _no_net(monkeypatch):
    deny_network(monkeypatch)


def _read() -> str:
    return REG.read_text(encoding="utf-8")


def test_one_task_with_two_utc_triggers():
    raw = REG.read_bytes()
    assert b"\r\n" not in raw
    text = raw.decode("utf-8")
    assert "$taskName = 'mysite-attention-voices'" in text
    assert "T00:30:00Z" in text
    assert "T04:30:00Z" in text
    assert "[DateTime]::UtcNow.Date.AddDays(1).ToString('yyyy-MM-dd')" in text
    assert "https://" not in text.lower()
    for banned in ("merge", "stash", "rebase", "authorization", "bearer", "credential", "password"):
        assert banned not in text.lower(), banned

    if os.name == "nt":
        proc = subprocess.run(
            ["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(REG), "-DryRun"],
            capture_output=True,
            text=True,
            timeout=30,
        )
        assert proc.returncode == 0, proc.stderr
        boundaries = re.findall(r"StartBoundary\s*=\s*(\S+Z)", proc.stdout)
        assert len(boundaries) == 2
        assert boundaries[0].endswith("T00:30:00Z")
        assert boundaries[1].endswith("T04:30:00Z")


def test_same_principal_settings_and_wrapper_as_the_refresh_task():
    text = _read()
    assert "-LogonType Interactive" in text
    assert "-RunLevel Limited" in text
    assert "-StartWhenAvailable" in text
    assert "-MultipleInstances IgnoreNew" in text
    assert "run-hidden.vbs" in text
    assert "run-attention-voices.ps1" in text


def test_registration_is_idempotent_and_never_starts_the_task():
    text = _read()
    assert "Register-ScheduledTask" in text
    assert "-Force" in text
    assert "Start-ScheduledTask" not in text


def test_dry_run_registers_nothing():
    text = _read()
    dry_idx = text.index("if ($DryRun)")
    reg_idx = text.index("Register-ScheduledTask")
    assert dry_idx < reg_idx
    dry_block = text[dry_idx:reg_idx]
    assert "exit 0" in dry_block


def test_unregister_removes_the_single_task():
    text = _read()
    assert "if ($Unregister)" in text
    assert "Unregister-ScheduledTask -TaskName $taskName -Confirm:$false" in text
