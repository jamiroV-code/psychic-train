"""PC attention refresh: text-shape and behaviour checks of the launcher and its task script.

No GitHub workflow collects attention data (owner decision 2026-12-07), so the launcher is the only collector: every
source set, the verifier and the probe recorder run here. Reddit and X stay off unless the owner switch is on.
"""
from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[3]
DEPLOY = REPO / "deploy"
# Pin move (P5 step 9): P5 adds `calibration` last after `shadow_signals`.
SOURCE_SETS = {"default", "categories", "xsearch", "exchange_volume", "hyperliquid_volume", "trends",
               "classify,resolve_wiki,resolve_trends", "venue_lists", "enrichment", "pit", "close_archive",
               "perp_oi", "dex_activity", "reddit", "shadow_signals", "calibration"}


def _code(name: str) -> str:
    out = []
    for line in (DEPLOY / name).read_text(encoding="utf-8").splitlines():
        stripped = line.split("#", 1)[0]
        if stripped.strip():
            out.append(stripped)
    return "\n".join(out)


def _launcher_source_sets() -> set[str]:
    sets = set()
    for line in _code("run-attention-refresh.ps1").splitlines():
        if "$script" not in line or "Args" not in line:
            continue
        m = re.search(r"'--sources',\s*'([^']+)'", line)
        sets.add(m.group(1) if m else "default")
    return sets


def test_launcher_runs_every_source_set_formerly_on_github():
    assert _launcher_source_sets() == SOURCE_SETS


def test_launcher_is_frozen_never_git_and_pins_pytrends():
    code = _code("run-attention-refresh.ps1")
    assert "git " not in code.lower()
    uv_lines = [ln for ln in code.splitlines() if "'run', '--project', 'api'" in ln]
    assert uv_lines and all("'--frozen'" in ln for ln in uv_lines)
    assert sum("'pytrends==4.9.2'" in ln for ln in uv_lines) == 2


def test_reddit_and_x_are_gated_by_the_owner_switch_and_keys_are_step_scoped():
    code = _code("run-attention-refresh.ps1")
    assert "api/scripts/social_gate.py" in code
    assert "if ($socialEnabled) { $keys = Import-AttentionKeys -Inherited $inherited }" in code
    assert "'disabled by owner'" in code
    for line in code.splitlines():
        if re.search(r"Name = '(reddit|xsearch)'", line):
            assert "Fatal = $false" in line and re.search(r"Gate = '(reddit|x)'", line), line
    assert "[string]$env:ATTENTION_X_LIVE -ne '1'" in code and "X_LIVE = '1'" in code


def test_verifier_gates_the_probe_recorder():
    code = _code("run-attention-refresh.ps1")
    assert "api/scripts/attention_extra.py', '--log-dir', $stepLogDir" in code
    assert "api/scripts/record_probe.py', '--sources', $ok" in code
    assert code.index("attention_extra.py") < code.index("record_probe.py', '--sources'")


def test_launcher_exports_data_roots_like_start_api():
    code = _code("run-attention-refresh.ps1")
    for token in ("$env:SCREENER_DATA_ROOT = $effectiveDataRoot", "$env:SCREENER_CACHE_ROOT = $effectiveCacheRoot",
                  "Join-Path $effectiveDataRoot 'cache'", "$config.CacheRoot"):
        assert token in code
    assert "if ($DryRun)" in code


def test_register_task_shape():
    code = _code("register-attention-refresh-task.ps1")
    for token in ("mysite-attention-refresh", "-Daily -At '07:40'", "-MultipleInstances IgnoreNew",
                  "-StartWhenAvailable", "-LogonType Interactive", "-RunLevel Limited", "-Force", "$Unregister",
                  "run-attention-refresh.ps1"):
        assert token in code, token
    assert "SYSTEM" not in code and "Highest" not in code


def test_attention_keys_isolated_to_the_attention_launcher():
    assert "function Import-AttentionKeys" in _code("_common.ps1") and "attention_keys.dat" in _code("_common.ps1")
    for path in DEPLOY.rglob("*.ps1"):
        if path.name in ("_common.ps1", "run-attention-refresh.ps1", "set-attention-keys.ps1"):
            continue
        text = path.read_text(encoding="utf-8")
        assert "Import-AttentionKeys" not in text and "attention_keys.dat" not in text, path.name
        assert "REDDIT_CLIENT_SECRET" not in text and "X_BEARER_TOKEN" not in text, path.name


def test_readme_documents_the_pc_only_collection_and_the_owner_switch():
    readme = (DEPLOY / "README.md").read_text(encoding="utf-8")
    section = readme[readme.index("## PC attention refresh"):]
    section = section[:section.index("\n## ", 1)]
    for token in ("social_gate.py", "mysite_collector", "system_toggles.json", "set-attention-keys.ps1",
                  "disabled by owner", "record_probe", "uv sync --project api --frozen --group xreader"):
        assert token in section, token


def _ps_literal(value: str) -> str:
    return "'" + value.replace("'", "''") + "'"


def _run_launcher(tmp_path: Path, gate_rc: int, fail_default: bool = False,
                  with_keys: bool = True, dry_run: bool = False,
                  demo_key: str | None = "dummy-cg-demo-not-real") -> tuple[subprocess.CompletedProcess, list[dict]]:
    powershell = shutil.which("powershell.exe") or shutil.which("powershell")
    if powershell is None:
        pytest.skip("Windows PowerShell is not installed")
    local = tmp_path / "localappdata"
    (local / "my_site").mkdir(parents=True)
    fake_bin = tmp_path / "fake-bin"
    fake_bin.mkdir(parents=True)
    (fake_bin / "fake_uv.py").write_text(
        "import json, os, sys\n"
        "args = sys.argv[1:]\n"
        "rec = {'args': args, 'env': {k: os.environ.get(k) for k in ('REDDIT_CLIENT_ID', 'REDDIT_CLIENT_SECRET',"
        " 'X_BEARER_TOKEN', 'X_LIVE', 'PAIR_TRADING_COINGECKO_DEMO_KEY')}}\n"
        "open(os.environ['FAKE_UV_RECORD'], 'a', encoding='utf-8').write(json.dumps(rec) + '\\n')\n"
        "fail = os.environ.get('FAKE_FAIL_DEFAULT') == '1' and 'refresh_attention.py' in ' '.join(args)"
        " and '--sources' not in args\n"
        "sys.exit(1 if fail else int(os.environ['FAKE_GATE_RC']) if 'api/scripts/social_gate.py' in args else 0)\n",
        encoding="ascii")
    fake_uv = fake_bin / "uv.cmd"
    fake_uv.write_text('@echo off\n"%FAKE_UV_PYTHON%" "%FAKE_UV_SCRIPT%" %*\nexit /b %errorlevel%\n', encoding="ascii")
    (local / "my_site" / "deploy.psd1").write_text(
        "@{\n"
        f"    RepoRoot = {_ps_literal(str(tmp_path))}\n"
        f"    UvPath = {_ps_literal(str(fake_uv))}\n"
        "    PnpmPath = 'x'\n    TailscaleExe = 'x'\n    ApiPort = 18123\n    WebPort = 18124\n    MaxWaitSeconds = 1\n"
        f"    DataRoot = {_ps_literal(str(tmp_path / 'data'))}\n    CacheRoot = ''\n"
        "}\n", encoding="utf-8-sig")
    record = tmp_path / "uv.jsonl"
    env = {**os.environ, "LOCALAPPDATA": str(local), "TEMP": str(tmp_path), "TMP": str(tmp_path),
           "FAKE_UV_PYTHON": sys.executable, "FAKE_UV_SCRIPT": str(fake_bin / "fake_uv.py"),
           "FAKE_UV_RECORD": str(record), "FAKE_GATE_RC": str(gate_rc), "FAKE_FAIL_DEFAULT": "1" if fail_default else "0",
           # keys present in the environment and X marked live: they must not turn the steps on by themselves
           "REDDIT_CLIENT_ID": "dummy-id-not-real", "REDDIT_CLIENT_SECRET": "dummy-value-not-real",
           "X_BEARER_TOKEN": "dummy-x-not-real", "ATTENTION_X_LIVE": "1"}
    if demo_key is not None:
        env["PAIR_TRADING_COINGECKO_DEMO_KEY"] = demo_key
    else:
        env.pop("PAIR_TRADING_COINGECKO_DEMO_KEY", None)
    if not with_keys:
        for k in ("REDDIT_CLIENT_ID", "REDDIT_CLIENT_SECRET", "X_BEARER_TOKEN"):
            env.pop(k)
    cmd = [powershell, "-NoProfile", "-NonInteractive", "-ExecutionPolicy", "Bypass", "-File",
           str(DEPLOY / "run-attention-refresh.ps1")]
    if dry_run:
        cmd.append("-DryRun")
    proc = subprocess.run(cmd, cwd=tmp_path, env=env, capture_output=True, text=True, timeout=120, check=False)
    calls = [json.loads(ln) for ln in record.read_text(encoding="utf-8").splitlines()] if record.exists() else []
    return proc, calls


def _sources(calls: list[dict]) -> list[str]:
    return [c["args"][c["args"].index("--sources") + 1] for c in calls
            if "--sources" in c["args"] and "api/scripts/refresh_attention.py" in c["args"]]


@pytest.mark.skipif(os.name != "nt", reason="the launcher behaviour test requires Windows PowerShell")
def test_keys_present_but_switch_off_never_runs_reddit_or_x(tmp_path):
    proc, calls = _run_launcher(tmp_path, gate_rc=3)
    assert proc.returncode == 0, proc.stdout + proc.stderr
    sources = _sources(calls)
    assert "reddit" not in sources and "xsearch" not in sources
    assert "exchange_volume" in sources and "trends" in sources
    assert "attention refresh step reddit: skipped: disabled by owner" in proc.stdout
    assert "attention refresh step xsearch: skipped: disabled by owner" in proc.stdout
    assert all(
        c["env"][k] is None
        for c in calls
        for k in ("REDDIT_CLIENT_ID", "REDDIT_CLIENT_SECRET", "X_BEARER_TOKEN", "X_LIVE")
    ), "no social key reaches any step while switched off"
    assert "dummy" not in proc.stdout


@pytest.mark.skipif(os.name != "nt", reason="the launcher behaviour test requires Windows PowerShell")
def test_switch_on_runs_reddit_and_x_with_step_scoped_keys(tmp_path):
    proc, calls = _run_launcher(tmp_path, gate_rc=0)
    assert proc.returncode == 0, proc.stdout + proc.stderr
    by_source = {c["args"][c["args"].index("--sources") + 1]: c["env"] for c in calls
                 if "--sources" in c["args"] and "api/scripts/refresh_attention.py" in c["args"]}
    assert by_source["reddit"]["REDDIT_CLIENT_ID"] == "dummy-id-not-real"
    assert by_source["reddit"]["X_BEARER_TOKEN"] is None
    assert by_source["xsearch"]["X_BEARER_TOKEN"] == "dummy-x-not-real" and by_source["xsearch"]["X_LIVE"] == "1"
    assert by_source["trends"] == {k: None for k in by_source["trends"]}
    assert "dummy" not in proc.stdout


def _alerts(calls: list[dict]) -> list[list[str]]:
    return [c["args"][c["args"].index("--key") + 1:] for c in calls if "api.scripts.deploy_alert" in c["args"]]


@pytest.mark.skipif(os.name != "nt", reason="the launcher behaviour test requires Windows PowerShell")
def test_fatal_step_failure_sends_one_telegram_alert_and_success_resolves(tmp_path):
    proc, calls = _run_launcher(tmp_path / "fail", gate_rc=3, fail_default=True)
    assert proc.returncode == 1, proc.stdout + proc.stderr
    assert _alerts(calls) == [["attention_refresh_failed", "--reason", "step_default_exit_1"]]
    proc, calls = _run_launcher(tmp_path / "ok", gate_rc=3)
    assert proc.returncode == 0
    assert _alerts(calls) == [["attention_refresh_failed", "--resolve"]]


def test_alert_goes_only_through_send_deploy_alert():
    code = _code("run-attention-refresh.ps1")
    assert "Send-DeployAlert -Config $config -Key 'attention_refresh_failed'" in code
    assert "Import-TelegramConfig" not in code and "TELEGRAM_" not in code


@pytest.mark.skipif(os.name != "nt", reason="the launcher behaviour test requires Windows PowerShell")
def test_switch_on_without_keys_alerts_and_keys_resolve_it(tmp_path):
    proc, calls = _run_launcher(tmp_path / "missing", gate_rc=0, with_keys=False)
    assert proc.returncode == 0, proc.stdout + proc.stderr
    assert "reddit" not in _sources(calls) and "xsearch" not in _sources(calls)
    assert ["attention_social_keys_missing", "--reason", "keys_missing_reddit_x"] in _alerts(calls)
    proc, calls = _run_launcher(tmp_path / "present", gate_rc=0)
    assert ["attention_social_keys_missing", "--resolve"] in _alerts(calls)
    proc, calls = _run_launcher(tmp_path / "off", gate_rc=3, with_keys=False)
    assert not any(a[0] == "attention_social_keys_missing" for a in _alerts(calls)), "switch off: no key alert"


def test_every_new_step_is_non_fatal_and_frozen():
    code = _code("run-attention-refresh.ps1")
    for name in ("venue_lists", "enrichment", "pit", "close_archive", "perp_oi", "dex_activity"):
        matches = [ln for ln in code.splitlines() if re.search(rf"Name\s*=\s*'{name}'", ln)]
        assert len(matches) == 1, name
        ln = matches[0]
        assert "Fatal = $false" in ln and "'--frozen'" in ln and f"'--sources', '{name}'" in ln, ln
    assert code.index("Name = 'onboarding'") < code.index("Name = 'venue_lists'")
    assert code.index("Name = 'venue_lists'") < code.index("Name = 'enrichment'")
    assert code.index("Name = 'enrichment'") < code.index("Name = 'pit'")
    assert code.index("Name = 'pit'") < code.index("Name = 'close_archive'")
    assert code.index("Name = 'close_archive'") < code.index("Name = 'perp_oi'")
    assert code.index("Name = 'perp_oi'") < code.index("Name = 'dex_activity'")
    assert code.index("Name = 'dex_activity'") < code.index("Name = 'reddit'")


def test_perp_oi_and_dex_activity_steps_are_gated_per_source():
    code = _code("run-attention-refresh.ps1")
    assert "Gate = 'perp_oi'" in code
    assert "Gate = 'dex_activity'" in code
    assert "if ($s.Gate -in 'perp_oi', 'dex_activity')" in code
    p1a_idx = code.index("if ($s.Gate -in 'perp_oi', 'dex_activity')")
    social_idx = code.index("if (-not $socialEnabled)")
    assert p1a_idx < social_idx, "per-source P1a gate must sit before the $socialEnabled check"
    assert "Invoke-AttentionStep -Name \"gate_$($s.Name)\"" in code


def test_launcher_text_has_lf_endings_in_the_repo():
    raw = (DEPLOY / "run-attention-refresh.ps1").read_bytes()
    assert b"\r" not in raw


def test_launcher_dry_run_lists_the_gates_and_the_real_sources_json_permits_collect_only(tmp_path):
    from api.data.pair_trading import sources as pt_sources

    rows = pt_sources.load()
    # Owner approved these terms on 20-12-26 for collection only (record owner-v4-terms-approval-20-12-26).
    for sid in ("binance-usdm-activity", "hyperliquid-activity", "dexscreener-pairs"):
        assert pt_sources.permits(sid, "collect", rows) is True
        assert pt_sources.permits(sid, "display", rows) is False
    if os.name == "nt":
        proc, _ = _run_launcher(tmp_path / "dry", gate_rc=3, dry_run=True)
        assert proc.returncode == 0, proc.stdout + proc.stderr
        assert "attention_perp_oi" in proc.stdout
        assert "attention_dex_activity" in proc.stdout


@pytest.mark.skipif(os.name != "nt", reason="the launcher behaviour test requires Windows PowerShell")
def test_mysite_collector_off_does_not_block_perp_oi_when_its_gate_is_on(tmp_path):
    powershell = shutil.which("powershell.exe") or shutil.which("powershell")
    if powershell is None:
        pytest.skip("Windows PowerShell is not installed")
    local = tmp_path / "localappdata"
    (local / "my_site").mkdir(parents=True)
    fake_bin = tmp_path / "fake-bin"
    fake_bin.mkdir(parents=True)
    (fake_bin / "fake_uv.py").write_text(
        "import json, os, sys\n"
        "args = sys.argv[1:]\n"
        "rec = {'args': args, 'env': {k: os.environ.get(k) for k in ('REDDIT_CLIENT_ID', 'REDDIT_CLIENT_SECRET',"
        " 'X_BEARER_TOKEN', 'X_LIVE', 'PAIR_TRADING_COINGECKO_DEMO_KEY')}}\n"
        "open(os.environ['FAKE_UV_RECORD'], 'a', encoding='utf-8').write(json.dumps(rec) + '\\n')\n"
        "if 'api/scripts/social_gate.py' in args:\n"
        "    if 'attention_perp_oi' in args:\n"
        "        sys.exit(0)\n"
        "    sys.exit(3)\n"
        "sys.exit(0)\n",
        encoding="ascii",
    )
    fake_uv = fake_bin / "uv.cmd"
    fake_uv.write_text('@echo off\n"%FAKE_UV_PYTHON%" "%FAKE_UV_SCRIPT%" %*\nexit /b %errorlevel%\n', encoding="ascii")
    (local / "my_site" / "deploy.psd1").write_text(
        "@{\n"
        f"    RepoRoot = {_ps_literal(str(tmp_path))}\n"
        f"    UvPath = {_ps_literal(str(fake_uv))}\n"
        "    PnpmPath = 'x'\n    TailscaleExe = 'x'\n    ApiPort = 18123\n    WebPort = 18124\n    MaxWaitSeconds = 1\n"
        f"    DataRoot = {_ps_literal(str(tmp_path / 'data'))}\n    CacheRoot = ''\n"
        "}\n",
        encoding="utf-8-sig",
    )
    record = tmp_path / "uv.jsonl"
    env = {
        **os.environ,
        "LOCALAPPDATA": str(local),
        "TEMP": str(tmp_path),
        "TMP": str(tmp_path),
        "FAKE_UV_PYTHON": sys.executable,
        "FAKE_UV_SCRIPT": str(fake_bin / "fake_uv.py"),
        "FAKE_UV_RECORD": str(record),
        "PAIR_TRADING_COINGECKO_DEMO_KEY": "dummy-cg-demo-not-real",
    }
    cmd = [powershell, "-NoProfile", "-NonInteractive", "-ExecutionPolicy", "Bypass", "-File", str(DEPLOY / "run-attention-refresh.ps1")]
    proc = subprocess.run(cmd, cwd=tmp_path, env=env, capture_output=True, text=True, timeout=120, check=False)
    assert proc.returncode == 0, proc.stdout + proc.stderr
    calls = [json.loads(ln) for ln in record.read_text(encoding="utf-8").splitlines() if ln.strip()]
    ran_sources = _sources(calls)
    assert "perp_oi" in ran_sources
    assert "dex_activity" not in ran_sources
    assert "reddit" not in ran_sources
    perp_call = next(c for c in calls if "perp_oi" in c["args"] and "refresh_attention.py" in " ".join(c["args"]))
    assert perp_call["env"]["PAIR_TRADING_COINGECKO_DEMO_KEY"] is None
    assert perp_call["env"]["X_BEARER_TOKEN"] is None


def test_demo_key_is_taken_out_of_the_task_environment_first():
    code = _code("run-attention-refresh.ps1")
    assert "PAIR_TRADING_COINGECKO_DEMO_KEY" in code
    clear_idx = code.index("SetEnvironmentVariable('PAIR_TRADING_COINGECKO_DEMO_KEY', $null, 'Process')")
    gate_idx = code.index("Invoke-AttentionStep -Name 'social_gate'")
    assert clear_idx < gate_idx


@pytest.mark.skipif(os.name != "nt", reason="the launcher behaviour test requires Windows PowerShell")
def test_demo_key_is_passed_only_to_the_enrichment_step_and_removed_after(tmp_path):
    proc, calls = _run_launcher(tmp_path, gate_rc=3, demo_key="dummy-cg-demo-not-real")
    assert proc.returncode == 0, proc.stdout + proc.stderr
    enrichment_calls = [c for c in calls if "--sources" in c["args"] and "enrichment" in c["args"]]
    other_calls = [c for c in calls if c not in enrichment_calls]
    assert len(enrichment_calls) == 1
    assert enrichment_calls[0]["env"]["PAIR_TRADING_COINGECKO_DEMO_KEY"] == "dummy-cg-demo-not-real"
    assert all(c["env"]["PAIR_TRADING_COINGECKO_DEMO_KEY"] is None for c in other_calls)
    assert "dummy-cg-demo-not-real" not in proc.stdout and "dummy-cg-demo-not-real" not in proc.stderr


@pytest.mark.skipif(os.name != "nt", reason="the launcher behaviour test requires Windows PowerShell")
def test_dry_run_prints_set_or_not_set_for_the_demo_key_never_the_value(tmp_path):
    proc_set, _ = _run_launcher(tmp_path / "set", gate_rc=3, dry_run=True, demo_key="secret-demo-val-123")
    assert proc_set.returncode == 0, proc_set.stdout + proc_set.stderr
    assert "Demo key variable = set" in proc_set.stdout
    assert "secret-demo-val-123" not in proc_set.stdout

    proc_unset, _ = _run_launcher(tmp_path / "unset", gate_rc=3, dry_run=True, demo_key=None)
    assert proc_unset.returncode == 0, proc_unset.stdout + proc_unset.stderr
    assert "Demo key variable = not set" in proc_unset.stdout


def test_demo_key_static_plumbing_is_enrichment_only_never_logged_and_cleared():
    code = _code("run-attention-refresh.ps1")
    step_env_hits = [ln for ln in code.splitlines() if "$stepEnv" in ln and "PAIR_TRADING_COINGECKO_DEMO_KEY" in ln]
    assert len(step_env_hits) == 1
    assert re.search(r"elseif\s*\(\$s\.Name\s*-eq\s*'enrichment'[^)]*\$demoKey", code)
    for ln in code.splitlines():
        if "Write-Host" in ln or "Write-MySiteLog" in ln:
            if "$demoKey" in ln:
                assert "IsNullOrWhiteSpace($demoKey)" in ln, ln
    assert "$demoKey = $null" in code
    assert code.index("foreach ($s in $steps) {") < code.index("$demoKey = $null")
    assert code.index("$demoKey = $null") < code.index("Invoke-AttentionStep -Name 'verify'")


def test_the_v3_freeze_stays_in_the_default_step_first():
    from api.scripts import refresh_attention

    code = _code("run-attention-refresh.ps1")
    names = re.findall(r"Name\s*=\s*'([^']+)'", code)
    assert names[0] == "default"
    assert "signals" in refresh_attention.DEFAULT_SOURCES


def test_shadow_freeze_and_calibration_steps_are_registered_last_and_non_fatal():
    from api.scripts import refresh_attention

    assert "shadow_signals" in refresh_attention.RUNNERS
    assert "calibration" in refresh_attention.RUNNERS
    code = _code("run-attention-refresh.ps1")
    names = re.findall(r"Name\s*=\s*'([^']+)'", code)
    assert names[-2] == "shadow_signals"
    assert names[-1] == "calibration"
    assert names.index("reddit") < names.index("shadow_signals") < names.index("calibration")
    for step_name in ("shadow_signals", "calibration"):
        line = next(ln for ln in code.splitlines() if f"Name = '{step_name}'" in ln)
        assert "Fatal = $false" in line
        assert "Gate = ''" in line
        assert step_name in _launcher_source_sets()

