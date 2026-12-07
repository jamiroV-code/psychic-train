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


def test_sync_records_old_head_before_pull_and_diffs_from_applied_head():
    lines = _code(SYNC)
    old = _idx(lines, "$oldHead = (git rev-parse HEAD)")
    pull = _line(lines, "git pull --ff-only origin main")
    diff = _idx(lines, "git diff --name-only $appliedHead $newHead", pull)
    assert 0 <= old < pull < diff


# Review P1 #1: failed post-pull steps are retried until they succeed.
def test_sync_retries_pending_steps_via_applied_head_file():
    text = SYNC.read_text(encoding="utf-8")
    lines = _code(SYNC)
    assert "[string]$AppliedFile = (Join-Path $env:LOCALAPPDATA 'my_site\\sync-applied.txt')" in text
    pull = _line(lines, "git pull --ff-only origin main")
    read = _idx(lines, "ReadAllText($AppliedFile)", pull)
    diff = _idx(lines, "git diff --name-only $appliedHead $newHead", pull)
    assert pull < read < diff
    # "no new commits" no longer short-circuits: only "nothing pending" against the applied HEAD does
    assert _idx(lines, "$newHead -eq $oldHead") == -1
    assert _idx(lines, "if ($appliedHead -eq $newHead)") > read
    # first run records the baseline so a first-run failure stays pending
    assert "Save-AppliedHead -Head $oldHead" in "\n".join(lines[read - 10:diff])
    # the new HEAD is recorded only after every step succeeded
    fail_exit = _idx(lines, "if ($failed) {")
    saves = [i for i, ln in enumerate(lines) if "Save-AppliedHead -Head $newHead" in ln]
    assert saves and fail_exit >= 0
    assert saves[-1] > fail_exit
    assert all(i < _idx(lines, ". (Join-Path $RepoPath 'deploy\\_common.ps1')") or i > fail_exit for i in saves)
    assert "exit 1" in lines[fail_exit]


def test_sync_web_builds_and_publishes_inside_the_lock():
    lines = _code(SYNC)
    step = _idx(lines, "$publishStep = { 'publish_' + (Publish-WebBuild -Config $config -Ip $ip) }")
    build = _idx(lines, "Invoke-LockedWebBuild -Config $config -AfterBuild $publishStep")
    assert 0 <= step < build
    ok = _idx(lines, "$built -eq 'publish_ok'", build)
    failed = _idx(lines, "$built -eq 'failed'", build)
    assert build < ok < failed
    branch = "\n".join(lines[failed:])
    assert "Set-WebRollbackPin" in branch and "Send-DeployAlert" in branch and "$failed = $true" in branch
    # every non-ok web outcome marks the run failed (so it is retried) and the catch-all alerts
    assert "\"sync_main_$built\"" in branch
    # no direct web restart in sync-main: Publish-WebBuild owns stop/swap/start/rollback
    assert _idx(lines, "Restart-MySiteTask -TaskName 'mysite-web'") == -1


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
    assert "$apiUp = Restart-MySiteTask" in lines[restart], "the restart result is checked"
    up_fail = _idx(lines, "'api_restart_failed'", restart)
    assert up_fail > restart


# Review P1 #2: nothing dot-sourced into sync-main may exit it mid-publish.
def test_publish_and_restart_never_exit_and_always_start_again():
    common = DEPLOY / "_common.ps1"
    stop_body = _function_body(common, "Stop-WebPortListener")
    assert "[switch]$PassThru" in stop_body
    # every exit in Stop-WebPortListener is preceded by a PassThru return
    stop_lines = stop_body.splitlines()
    for i, ln in enumerate(stop_lines):
        if re.match(r"\s*exit [25]\s*$", ln):
            assert "if ($PassThru) { return $false }" in stop_lines[i - 1], ln
    for name in ("Publish-WebBuild", "Restart-MySiteTask"):
        body = _function_body(common, name)
        assert not re.search(r"^\s*exit\b", body, re.M), f"{name} must not exit"
        assert "-PassThru" in body or name == "Restart-MySiteTask"
        assert "finally {" in body, f"{name} must restart in finally"
        fin = body.index("finally {")
        assert "Start-MySiteTaskSafe" in body[fin:], f"{name} must start the task in finally"
        assert "Start-ScheduledTask" not in body, f"{name} must use the non-throwing start"
    safe = _function_body(common, "Start-MySiteTaskSafe")
    assert "-ErrorAction Stop" in safe and "catch" in safe
    publish = _function_body(common, "Publish-WebBuild")
    assert "Stop-WebPortListener -Config $Config -PassThru" in publish
    order = [
        "Stop-ScheduledTask -TaskName 'mysite-web'",
        "Switch-WebBuild -Config $Config -Mode 'Promote'",
        "Wait-WebServing",
        "Switch-WebBuild -Config $Config -Mode 'Rollback'",
    ]
    idx = [publish.index(token) for token in order]
    assert idx == sorted(idx)
    assert "return $result" in publish
    for status in ("'stop_failed'", "\"swap_$swap\"", "'rolled_back'", "\"rollback_$rollback\"", "'start_failed'"):
        assert status in publish


# Review P2 #3: a half-failed swap is detected, retried and reported distinctly.
def test_swap_retries_renames_and_reports_broken():
    common = DEPLOY / "_common.ps1"
    retry = _function_body(common, "Invoke-RenameWithRetry")
    assert "for ($try = 1; $try -le $Tries; $try++)" in retry and "Start-Sleep" in retry
    body = _function_body(common, "Switch-WebBuild")
    assert "Rename-Item" not in body, "every rename goes through Invoke-RenameWithRetry"
    assert body.count("Invoke-RenameWithRetry") == 3
    assert "return 'broken'" in body and "return 'failed'" in body and "return 'ok'" in body
    assert "left as they were" not in body
    pin = _function_body(common, "Set-WebRollbackPin")
    no_id = pin.index("if (-not $pinnedId)")
    assert no_id < pin.index("Set-Content"), "never pin an empty BUILD_ID"
    assert "return $false" in pin[no_id:pin.index("Set-Content")]
    fresh = _function_body(common, "Test-WebBuildFresh")
    assert "WebRollbackPinPath" in fresh
    # callers compare the status string, not a boolean
    assert "(Switch-WebBuild -Config $config -Mode 'Promote') -ne 'ok'" in (DEPLOY / "build-web.ps1").read_text(encoding="utf-8")


# Review P2 #4: the build lock is held across build AND swap/publish.
def test_lock_held_across_build_and_publish():
    body = _function_body(DEPLOY / "_common.ps1", "Invoke-LockedWebBuild")
    assert "[scriptblock]$AfterBuild" in body
    run_after = body.index("& $AfterBuild")
    dispose = body.index("$lock.Dispose()")
    assert body.index("build-web.ps1") < run_after < dispose
    start_web = "\n".join(_code(DEPLOY / "start-web.ps1"))
    assert "-AfterBuild $swapStep" in start_web
    step = start_web[start_web.index("$swapStep = {"):start_web.index("-AfterBuild $swapStep")]
    assert "Switch-WebBuild -Config $config -Mode 'Promote'" in step
    assert "Stop-WebPortListener -Config $config -PassThru" in step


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
    step = _idx(lines, "$swapStep = {", probe)
    promote = _idx(lines, "Switch-WebBuild -Config $config -Mode 'Promote'", step)
    build = _idx(lines, "Invoke-LockedWebBuild -Config $config -OncePerTree -AfterBuild $swapStep", promote)
    alert = _idx(lines, "Send-DeployAlert", build)
    stop = _line(lines, "Stop-WebPortListener -Config $config")
    recheck = _idx(lines, "Test-WebBuildFresh -Config $config", stop)
    start = _idx(lines, "Start-Process", recheck)
    assert probe < step < promote < build < alert < stop < recheck < start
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
