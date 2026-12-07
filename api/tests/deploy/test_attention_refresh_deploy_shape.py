"""PC attention refresh (LLM onboarding P-1): text-shape checks of the launcher and its task script.

The launcher must run the same `refresh_attention.py --sources` sets as the workflow (parsed from the yml, compared
as sets because the launcher adds `--frozen`), never the probe recorder, Reddit or X, and never git.
"""
from __future__ import annotations

import re
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]
DEPLOY = REPO / "deploy"
WORKFLOW = REPO / ".github" / "workflows" / "attention-refresh.yml"
EXCLUDED = {"reddit", "xsearch"}


def _code(name: str) -> str:
    out = []
    for line in (DEPLOY / name).read_text(encoding="utf-8").splitlines():
        stripped = line.split("#", 1)[0]
        if stripped.strip():
            out.append(stripped)
    return "\n".join(out)


def _workflow_source_sets() -> set[str]:
    sets = set()
    for line in WORKFLOW.read_text(encoding="utf-8").splitlines():
        if "refresh_attention.py" not in line:
            continue
        m = re.search(r"--sources\s+(\S+)", line)
        sets.add(m.group(1) if m else "default")
    return sets


def _launcher_source_sets() -> set[str]:
    sets = set()
    for line in _code("run-attention-refresh.ps1").splitlines():
        if "$script" not in line or "Args" not in line:
            continue
        m = re.search(r"'--sources',\s*'([^']+)'", line)
        sets.add(m.group(1) if m else "default")
    return sets


def test_launcher_runs_every_workflow_source_set_except_reddit_and_x():
    expected = {s for s in _workflow_source_sets() if s not in EXCLUDED}
    assert expected >= {"default", "categories", "exchange_volume", "hyperliquid_volume", "trends",
                        "classify,resolve_wiki,resolve_trends"}
    assert _launcher_source_sets() == expected


def test_launcher_never_runs_probe_recorder_reddit_x_or_git_and_is_frozen():
    code = _code("run-attention-refresh.ps1")
    lower = code.lower()
    for word in ("record_probe", "reddit", "xsearch", "git "):
        assert word not in lower, word
    uv_lines = [ln for ln in code.splitlines() if "'run', '--project', 'api'" in ln]
    assert len(uv_lines) == 6 and all("'--frozen'" in ln for ln in uv_lines)
    assert sum("'pytrends==4.9.2'" in ln for ln in uv_lines) == 2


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


def test_record_probe_never_on_pc_and_readme_documents_github_only_jobs():
    for path in DEPLOY.glob("*.ps1"):
        assert "record_probe" not in path.read_text(encoding="utf-8"), path.name
    readme = (DEPLOY / "README.md").read_text(encoding="utf-8")
    assert "## PC attention refresh" in readme
    section = readme[readme.index("## GitHub jobs that do not see approved placements"):]
    for name in ("narrative-snapshot.yml", "attention-refresh.yml", "reddit"):
        assert name in section
