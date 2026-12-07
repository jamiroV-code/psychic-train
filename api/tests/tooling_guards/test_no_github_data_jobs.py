"""Guard: no GitHub workflow collects data (owner decision 2026-12-07; all collection runs on the owner's PC).

Only `ci.yml` may exist, it has no `schedule:` trigger, and no workflow commits or pushes anything. Every former data
workflow has a PC owner: the attention launcher (deploy/run-attention-refresh.ps1) or a freshness-supervisor dataset.
"""
from __future__ import annotations

import re

from api.tests.tooling_guards._common import REPO_ROOT, WORKFLOWS

ALLOWED = {"ci.yml"}
# former workflow -> the PC path that replaced it (all must still exist)
PC_OWNERS = {
    "attention-refresh.yml": ("deploy/run-attention-refresh.ps1", None),
    "narrative-snapshot.yml": ("api/data/dataset_registry.py", "narrative_proxies"),
    "pairs-refresh-snapshot.yml": ("api/data/dataset_registry.py", "pairs_cointegration"),
    "liquidity-backfill-snapshot.yml": ("api/data/dataset_registry.py", "fred_liquidity"),
    "chain-growth-snapshot.yml": ("api/data/dataset_registry.py", "onchain_growth"),
    "liqtide-snapshot.yml": ("api/data/dataset_registry.py", "liqtide"),
}


def _workflows():
    return sorted(p for p in WORKFLOWS.glob("*") if p.suffix in (".yml", ".yaml"))


def test_only_ci_workflow_exists():
    assert {p.name for p in _workflows()} == ALLOWED


def test_no_workflow_is_scheduled_or_commits_data():
    for wf in _workflows():
        text = wf.read_text(encoding="utf-8")
        assert not re.search(r"^\s*schedule\s*:", text, re.M), wf.name
        assert not re.search(r"\bcron\s*:", text), wf.name
        for word in ("git add", "git commit", "git push", "contents: write"):
            assert word not in text, (wf.name, word)


def test_every_former_data_workflow_has_a_pc_owner():
    for name, (path, token) in PC_OWNERS.items():
        assert not (WORKFLOWS / name).exists(), name
        text = (REPO_ROOT / path).read_text(encoding="utf-8")
        assert token is None or f'"{token}"' in text, (name, token)
