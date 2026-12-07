"""Live-checkout safeguards: TEXT-SHAPE ONLY (sync-main safe update, web self-repair, uv sync groups).

These tests read PowerShell and docs as plain text; they never execute PowerShell. Green here
means certain text is present, absent or ordered; it does NOT prove any `.ps1` runs.
"""
from __future__ import annotations

import re
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[3]
DEPLOY = REPO_ROOT / "deploy"
SYNC = REPO_ROOT / "scripts" / "pc-sync" / "sync-main.ps1"


def _code(path: Path) -> list[str]:
    out = []
    for line in path.read_text(encoding="utf-8").splitlines():
        stripped = line.split("#", 1)[0]
        if stripped.strip():
            out.append(stripped)
    return out


def _idx(lines: list[str], needle: str, start: int = 0) -> int:
    for i in range(start, len(lines)):
        if needle in lines[i]:
            return i
    return -1


def _function_body(path: Path, name: str) -> str:
    code = "\n".join(_code(path))
    m = re.search(rf"^function {re.escape(name)}\b.*?(?=^function |\Z)", code, re.S | re.M)
    assert m, f"function {name} not found in {path.name}"
    return m.group(0)


# --- sync-main.ps1 safe update -------------------------------------------------------------

def _line(lines: list[str], exact: str) -> int:
    return next((i for i, ln in enumerate(lines) if ln.strip() == exact), -1)


def test_sync_records_old_head_before_pull_and_diffs_after():
    lines = _code(SYNC)
    old = _idx(lines, "$oldHead = (git rev-parse HEAD)")
    pull = _line(lines, "git pull --ff-only origin main")
    diff = _idx(lines, "git diff --name-only $oldHead $newHead", pull)
    assert 0 <= old < pull < diff


def test_sync_web_stages_build_then_publishes_only_on_success():
    lines = _code(SYNC)
    build = _idx(lines, "Invoke-LockedWebBuild")
    assert build >= 0
    fail = _idx(lines, "$built -ne 'ok'", build)
    publish = _idx(lines, "Publish-WebBuild -Config $config", build)
    assert build < fail < publish
    # the failure branch pins the still-serving build, alerts, marks failure; publish only in else
    branch = "\n".join(lines[fail:publish])
    assert "Set-WebRollbackPin" in branch
    assert "Send-DeployAlert" in branch
    assert "$failed = $true" in branch
    assert "} else {" in branch
    assert _idx(lines, "Publish-WebBuild") == publish
    # no direct web restart in sync-main: Publish-WebBuild owns stop/swap/start/rollback
    assert _idx(lines, "Restart-MySiteTask -TaskName 'mysite-web'") == -1
    after = "\n".join(lines[publish:])
    assert "$published -ne 'ok'" in after and "Send-DeployAlert" in after
    assert _idx(lines, "if ($failed) { exit 1 }", publish) > publish


def test_sync_api_deps_use_frozen_xreader_and_restart_only_on_success():
    lines = _code(SYNC)
    sync = _idx(lines, "'sync', '--project', 'api', '--frozen', '--group', 'xreader'")
    assert sync >= 0
    fail = _idx(lines, "$uvCode -ne 0", sync)
    restart = _idx(lines, "Restart-MySiteTask -TaskName 'mysite-api'", sync)
    assert sync < fail < restart
    branch = "\n".join(lines[fail:restart])
    assert "$failed = $true" in branch and "} else {" in branch
    assert "Send-DeployAlert -Config $config -Key 'api_sync_failed'" in branch
    assert _idx(lines, "Restart-MySiteTask -TaskName 'mysite-api'") == restart
    # a restart that does not come up also alerts
    up_fail = _idx(lines, "'api_restart_failed'", restart)
    assert up_fail > restart


def test_publish_stops_swaps_starts_checks_and_rolls_back():
    body = _function_body(DEPLOY / "_common.ps1", "Publish-WebBuild")
    order = [
        "Stop-ScheduledTask -TaskName 'mysite-web'",
        "Switch-WebBuild -Config $Config -Mode 'Promote'",
        "Wait-WebServing",
        "Switch-WebBuild -Config $Config -Mode 'Rollback'",
    ]
    idx = [body.index(token) for token in order]
    assert idx == sorted(idx)
    assert "return 'rolled_back'" in body and "return 'ok'" in body


def test_swap_renames_folders_and_pins_rollback():
    body = _function_body(DEPLOY / "_common.ps1", "Switch-WebBuild")
    assert "Rename-Item" in body
    assert "Set-WebRollbackPin" in body
    fresh = _function_body(DEPLOY / "_common.ps1", "Test-WebBuildFresh")
    assert "WebRollbackPinPath" in fresh


def test_staging_dir_is_ignored_and_selected_by_env():
    ignore = (REPO_ROOT / ".gitignore").read_text(encoding="utf-8")
    for d in ("web/.next-staging/", "web/.next-previous/", "web/.next-failed/"):
        assert d in ignore
    assert "process.env.NEXT_DIST_DIR" in (REPO_ROOT / "web" / "next.config.mjs").read_text(encoding="utf-8")
    # next build adds <distDir>/types to tsconfig; keep it committed so a PC build leaves the tree clean
    assert ".next-staging/types/**/*.ts" in (REPO_ROOT / "web" / "tsconfig.json").read_text(encoding="utf-8")


def test_sync_triggers_only_on_matching_paths():
    text = SYNC.read_text(encoding="utf-8")
    assert "'^web/'" in text
    assert "'^api/(pyproject\\.toml|uv\\.lock)$'" in text


def test_sync_whatif_still_changes_nothing():
    lines = _code(SYNC)
    whatif = _idx(lines, "if ($WhatIf)")
    assert 0 <= whatif < _line(lines, "git fetch origin")


# --- self-repair build (start-web.ps1 / _common.ps1) ---------------------------------------

def test_locked_build_uses_exclusive_lock_and_once_per_tree():
    body = _function_body(DEPLOY / "_common.ps1", "Invoke-LockedWebBuild")
    assert "[System.IO.FileShare]::None" in body
    assert "OncePerTree" in body
    assert "HEAD:web" in body
    lock = body.index("[System.IO.FileShare]::None")
    record = body.index("Set-Content")
    run = body.index("build-web.ps1")
    assert "-StageOnly" in body
    # lock first, then record the attempted tree, then build: a crash cannot cause a retry loop
    assert lock < record < run
    assert "Dispose()" in body


def test_start_web_self_repairs_stale_build_once_then_alerts():
    lines = _code(DEPLOY / "start-web.ps1")
    probe = _idx(lines, "Test-WebBuildFresh -Config $config -PassThru")
    assert probe >= 0
    build = _idx(lines, "Invoke-LockedWebBuild -Config $config -OncePerTree", probe)
    alert = _idx(lines, "Send-DeployAlert", build)
    stop = _idx(lines, "Stop-WebPortListener -Config $config", probe)
    promote = _idx(lines, "Switch-WebBuild -Config $config -Mode 'Promote'", stop)
    recheck = _idx(lines, "Test-WebBuildFresh -Config $config", promote)
    start = _idx(lines, "Start-Process", recheck)
    assert probe < build < alert < stop < promote < recheck < start
    rollback = _idx(lines, "Switch-WebBuild -Config $config -Mode 'Rollback'", start)
    assert rollback > start
    assert _idx(lines, "Send-DeployAlert", rollback) > rollback
    # exactly one build attempt in start-web
    assert sum("Invoke-LockedWebBuild" in ln for ln in lines) == 1


def test_fresh_check_passthru_returns_instead_of_exit():
    body = _function_body(DEPLOY / "_common.ps1", "Test-WebBuildFresh")
    assert "[switch]$PassThru" in body
    assert "if ($PassThru) { return $false }" in body


def test_send_deploy_alert_goes_through_python_notifier_and_drops_secrets():
    body = _function_body(DEPLOY / "_common.ps1", "Send-DeployAlert")
    assert "api.scripts.deploy_alert" in body
    assert "Import-TelegramConfig" in body
    assert "Remove-Item Env:TELEGRAM_BOT_TOKEN" in body
    assert "api.telegram.org" not in body


def test_watchdog_does_not_restart_web_mid_build():
    lines = _code(DEPLOY / "watch-api.ps1")
    guard = _idx(lines, "Test-WebBuildLockHeld")
    restart = _idx(lines, "Start-ScheduledTask -TaskName 'mysite-web'")
    assert 0 <= guard < restart


# --- uv sync group guard --------------------------------------------------------------------

BARE_SYNC = re.compile(r"uv sync --project api(?![^\n`]*--group xreader)")


def test_no_bare_uv_sync_without_xreader():
    offenders = []
    roots = [DEPLOY, REPO_ROOT / "scripts"]
    for root in roots:
        for p in root.rglob("*"):
            if p.suffix.lower() not in {".md", ".ps1", ".psd1", ".sh", ".txt", ".py"} or not p.is_file():
                continue
            for n, line in enumerate(p.read_text(encoding="utf-8", errors="replace").splitlines(), 1):
                if BARE_SYNC.search(line):
                    offenders.append(f"{p.relative_to(REPO_ROOT)}:{n}: {line.strip()}")
    assert not offenders, "uv sync without --group xreader:\n" + "\n".join(offenders)


def test_rule_in_both_entry_docs():
    needle = "updated ONLY by `scripts/pc-sync/sync-main.ps1`"
    for name in ("CLAUDE.md", "AGENTS.md"):
        text = (REPO_ROOT / name).read_text(encoding="utf-8")
        assert needle in text, name
        assert "--group xreader" in text, name
