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


def test_sync_records_old_head_before_pull_and_diffs_per_step_after():
    lines = _code(SYNC)
    old = _idx(lines, "$oldHead = (git rev-parse HEAD)")
    pull = _line(lines, "git pull --ff-only origin main")
    base = _idx(lines, "Get-StepBase -Path $WebAppliedFile -OldHead $oldHead -NewHead $newHead", pull)
    assert 0 <= old < pull < base
    assert "git diff --name-only $Base $NewHead" in _function_body(SYNC, "Test-StepPending")


# Review P1: failed post-pull steps are retried, per step, without repeating the other step.
def test_sync_tracks_each_step_in_its_own_progress_file():
    text = SYNC.read_text(encoding="utf-8")
    lines = _code(SYNC)
    assert "$WebAppliedFile = Join-Path $StateDir 'sync-applied-web.txt'" in text
    assert "$ApiAppliedFile = Join-Path $StateDir 'sync-applied-api.txt'" in text
    pull = _line(lines, "git pull --ff-only origin main")
    web_base = _idx(lines, "$webBase = Get-StepBase -Path $WebAppliedFile", pull)
    api_base = _idx(lines, "$apiBase = Get-StepBase -Path $ApiAppliedFile", pull)
    web_pending = _idx(lines, "$webChanged = Test-StepPending -Base $webBase", pull)
    api_pending = _idx(lines, "$apiDepsChanged = Test-StepPending -Base $apiBase", pull)
    assert pull < web_base < web_pending and pull < api_base < api_pending
    # "no new commits" never short-circuits the retry of a pending step
    assert _idx(lines, "$newHead -eq $oldHead") == -1
    # first run records the baseline so a first-run failure stays pending
    base_fn = _function_body(SYNC, "Get-StepBase")
    assert "Save-StepHead -Path $Path -Head $OldHead" in base_fn
    # each step records ITS OWN file as soon as it succeeds, inside its own success branch
    api_ok = _idx(lines, "Write-SyncLog 'step: mysite-api restarted and listening'")
    assert "Save-StepHead -Path $ApiAppliedFile -Head $newHead" in lines[api_ok + 1]
    web_ok = _idx(lines, "if ($built -eq 'publish_ok' -or $built -eq 'publish_retry_ok')")
    assert any("Save-StepHead -Path $WebAppliedFile -Head $newHead" in ln for ln in lines[web_ok:web_ok + 3])
    # the web step never writes the api file and vice versa; no global "all steps ok" record
    web_section = "\n".join(lines[_idx(lines, "if ($webChanged) {", api_ok):])
    assert "$ApiAppliedFile" not in web_section
    api_section = "\n".join(lines[_idx(lines, "if ($apiDepsChanged) {", web_pending):_idx(lines, "if ($webChanged) {", api_ok)])
    assert "$WebAppliedFile" not in api_section
    assert "sync-applied.txt" not in text


def test_sync_web_failure_backs_off_15m_1h_4h_daily():
    text = SYNC.read_text(encoding="utf-8")
    assert "$WebBackoffSeconds = @(900, 3600, 14400, 86400)" in text
    lines = _code(SYNC)
    active = _idx(lines, "Test-WebBackoffActive -Head $newHead")
    dot = _idx(lines, ". (Join-Path $RepoPath 'deploy\\_common.ps1')")
    assert 0 <= active < dot, "backoff is decided before any build"
    register = _function_body(SYNC, "Register-WebFailure")
    assert "$failures++" in register and "[Math]::Min($failures, $WebBackoffSeconds.Count)" in register
    check = _function_body(SYNC, "Test-WebBackoffActive")
    assert "$parts[0] -ne $Head" in check, "a new HEAD resets the backoff"
    web_ok = _idx(lines, "if ($built -eq 'publish_ok' -or $built -eq 'publish_retry_ok')")
    assert any("Remove-Item -LiteralPath $WebBackoffFile" in ln for ln in lines[web_ok:web_ok + 4])
    assert _idx(lines, "Register-WebFailure -Head $newHead", web_ok) > web_ok


def test_sync_web_builds_and_publishes_inside_the_lock_and_retries_broken_once():
    lines = _code(SYNC)
    code = "\n".join(lines)
    step = code.index("$publishStep = {")
    build = code.index("Invoke-LockedWebBuild -Config $config -AfterBuild $publishStep")
    block = code[step:build]
    assert block.count("Publish-WebBuild -Config $config -Ip $ip") == 2
    broken = block.index("-like '*_broken'")
    rebuild = block.index("Invoke-WebStageBuild -Config $config")
    second = block.rindex("Publish-WebBuild")
    assert broken < rebuild < second
    ok = code.index("$built -eq 'publish_ok' -or $built -eq 'publish_retry_ok'", build)
    failed = code.index("$built -eq 'failed'", ok)
    branch = code[failed:]
    assert "Set-WebRollbackPin" in branch and "Send-DeployAlert" in branch and "$failed = $true" in branch
    assert "\"sync_main_$built\"" in branch
    # no direct web restart in sync-main: Publish-WebBuild owns stop/swap/start/rollback
    assert "Restart-MySiteTask -TaskName 'mysite-web'" not in code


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
    assert body.index("Invoke-WebStageBuild") < run_after < dispose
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
    # Next 15.5 writes <distDir>/types into next-env.d.ts on every build, so that file must stay out of git
    assert "web/next-env.d.ts" in (REPO_ROOT / ".gitignore").read_text(encoding="utf-8").splitlines()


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
    run = body.index("Invoke-WebStageBuild")
    assert "-StageOnly" in _function_body(DEPLOY / "_common.ps1", "Invoke-WebStageBuild")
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


def test_sync_main_installs_locked_web_deps_before_building():
    text = (Path(__file__).resolve().parents[3] / "scripts" / "pc-sync" / "sync-main.ps1").read_text(encoding="utf-8")
    assert "'^web/(package\\.json|pnpm-lock\\.yaml)$'" in text, "detect web dependency changes"
    install = text.index("& $config.PnpmPath install --frozen-lockfile")
    build = text.index("Invoke-LockedWebBuild -Config $config -AfterBuild")
    assert install < build, "install the locked web deps before the build"
    block = text[install:build]
    assert "$webChanged = $false" in block, "a failed install must skip the build"
    assert "Register-WebFailure" in block and "web_build_failed" in block, "a failed install backs off and alerts"
