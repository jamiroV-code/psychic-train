"""Architectural 'nothing gets worse' CI fitness guards (AC12, AC13).

Enforces:
1. Every page router maps to registered `DatasetSpec`(s) (including `observe_only`
   `pair_trading`) and emits `chart_health` / `ChartHealth` (or `no_verdict`-safe
   `sources`/`generated_at` for `pair_trading`).
2. Every `DatasetSpec` and `WorkerSpec` declares non-empty plain-English
   `display_name`, `report_group`, `serves_sections`, valid non-cyclic
   dependencies, and zero banned stance/verdict tokens.
3. Zero direct `api.telegram.org` references outside `api/data/telegram_notifier.py`.
4. Zero raw `os.replace(` or `.to_parquet(` outside `api/data/cache.py`.
5. Zero bare `cache.CACHE_ROOT` in `pair_trading` or outside the frozen legacy
   allowlist; zero new `Path(__file__).resolve().parents[...]` storage-path
   hacks; zero unapproved `sqlite3.connect(` / `duckdb.connect(` callers (and
   `bar_store.py` never calls `cache._connect()`).
6. Negative-case tests prove every guard fails red on violation.
"""
from __future__ import annotations

import ast
import os
import re
from pathlib import Path

import pytest

from api.data.dataset_registry import (
    DEFAULT_SPECS,
    DEFAULT_WORKERS,
    REGISTRY,
    CycleError,
    DatasetRegistry,
    DatasetSpec,
    WorkerSpec,
    resolve_system_states,
)
from api.analytics.catalog.registry import CATALOG_DOMAINS
from api.tests.tooling_guards._common import API_DIR, walk_py

BANNED_COPY_RE = re.compile(
    r"\b(?:aggressive|delta-neutral|delta\s+neutral|passive|bullish|bearish)\b",
    re.IGNORECASE,
)

# Page router files (relative to api/routers/) -> registered domain(s) + model/analytics modules
PAGE_ROUTER_CONTRACTS: dict[str, dict[str, object]] = {
    "catalog.py": {"domains": CATALOG_DOMAINS, "health_files": ("models/catalog.py",)},
    "war_room.py": {
        "domains": ("screener", "regime", "bitcoin_context", "research_lake"),
        "health_files": ("models/war_room.py",),
    },
    "direction.py": {"domains": ("direction",), "health_files": ("models/direction.py", "analytics/direction.py")},
    "backtest.py": {"domains": ("research_lake",), "health_files": ("models/backtest.py",)},
    "research_direction.py": {"domains": ("direction",), "health_files": ("models/research_direction.py",)},
    "screener.py": {"domains": ("screener",), "health_files": ("models/screener.py",)},
    "equities.py": {"domains": ("equities",), "health_files": ("models/screener.py",)},
    "regime.py": {"domains": ("regime",), "health_files": ("models/regime.py",)},
    "bitcoin_context.py": {"domains": ("bitcoin_context",), "health_files": ("models/htf.py",)},
    "narrative.py": {"domains": ("narrative",), "health_files": ("models/narrative.py", "routers/narrative.py")},
    "attention.py": {"domains": ("attention",), "health_files": ("models/attention.py",)},
    "discovery.py": {"domains": ("attention",), "health_files": ("models/discovery.py",)},
    "pairs.py": {"domains": ("pairs",), "health_files": ("models/pairs.py",)},
    "onchain_activity.py": {"domains": ("onchain",), "health_files": ("models/onchain_activity.py",)},
    "perp.py": {"domains": ("perp",), "health_files": ("models/perp.py",)},
    "pair_trading/screen.py": {"domains": ("pair_trading",), "observe_only_sources_files": ("models/pair_trading/screen.py",)},
    "pair_trading/pair.py": {"domains": ("pair_trading",), "observe_only_sources_files": ("models/pair_trading/pair.py",)},
    "pair_trading/supply.py": {"domains": ("pair_trading",), "observe_only_sources_files": ("models/pair_trading/supply.py",)},
    "pair_trading/conditions.py": {"domains": ("pair_trading",), "observe_only_sources_files": ("models/pair_trading/conditions.py",)},
    "pair_trading/headlines.py": {"domains": ("pair_trading",), "observe_only_sources_files": ("models/pair_trading/headlines.py",)},
    "pair_trading/timeline.py": {"domains": ("pair_trading",), "observe_only_sources_files": ("models/pair_trading/timeline.py",)},
}

# Non-page utility/mutation/status routers explicitly excluded from page chart_health checks
UTILITY_ROUTERS: frozenset[str] = frozenset({
    "__init__.py",
    "baskets.py",
    "chart_markers.py",
    "freshness.py",
    "layout.py",
    "observations.py",
    "refresh.py",
    "symbols.py",
    "system.py",
    "watchlist.py",
    "pair_trading/__init__.py",
    "pair_trading/collection.py",
    "pair_trading/export.py",             # PT-UI-5 (UI spec 8.6): a zip download, not a page
    "pair_trading/universe.py",
})

# Frozen legacy allowlist for `cache.CACHE_ROOT` (must NEVER grow; `pair_trading` must have 0)
LEGACY_CACHE_ROOT_ALLOWLIST: frozenset[str] = frozenset({
    "api/data/cache.py",
    "api/data/direction_store.py",
    "api/data/equities_hyperliquid.py",
    "api/data/etf_flows_adapter.py",
    "api/data/fred_adapter.py",
    "api/data/htf_store.py",
    "api/data/lse_adapter.py",
    "api/data/perp/paths.py",
    "api/data/refresh_worker.py",
    "api/data/symbol_index.py",
    "api/data/watchlist.py",
    "api/data/attention_pc_live.py",
    "api/data/attention_pc_refresh.py",
    "api/data/attention/browser_session.py",
    "api/data/attention/categories_store.py",
    "api/data/attention/collector_heartbeat.py",
    "api/data/attention/daily_facts.py",
    "api/data/attention/defillama.py",
    "api/data/attention/onboarding_store.py",
    "api/data/attention/pc_adapter.py",
    "api/data/attention/pc_pace.py",
    "api/data/attention/reddit_accounts.py",
    "api/data/attention/reddit_browser.py",
    "api/data/attention/reddit_core.py",
    "api/data/attention/reddit_gql.py",
    "api/data/attention/reddit_items.py",
    "api/data/attention/reddit_live.py",
    "api/data/attention/reddit_stream.py",
    "api/data/attention/reddit_surface.py",
    "api/data/attention/reddit_web.py",
    "api/data/attention/route_source.py",
    "api/data/attention/spot_volume.py",
    "api/data/attention/store.py",
    "api/data/attention/surface_history.py",
    "api/data/attention/tradeable_markets.py",
    "api/data/attention/trends_keywords.py",
    "api/data/attention/trends_runs.py",
    "api/data/attention/twscrape_reader.py",
    "api/data/attention/universe_store.py",
    "api/data/attention/web_evidence.py",
    "api/data/attention/web_queries.py",
    "api/data/attention/x_behaviour.py",
    "api/data/attention/x_pool.py",
    "api/data/attention/x_proxy_private.py",
    "api/data/attention/x_proxy_runtime.py",
    "api/data/attention/x_raw.py",
    "api/data/attention/xsearch.py",
    "api/analytics/attention/daily_report.py",
    "api/analytics/attention/sources.py",
    "api/analytics/cointegration/pairs_response.py",
})

# Frozen legacy allowlist for `Path(__file__).resolve().parents[...]` in api/data & api/analytics
LEGACY_PARENTS_ALLOWLIST: frozenset[str] = frozenset({
    "api/data/cache.py",
    "api/data/direction_store.py",
    "api/data/htf_store.py",
    "api/data/perp/confirmation_log.py",
    "api/data/perp/paths.py",
    "api/data/attention/browser_profile.py",
    "api/data/attention/collector_heartbeat.py",
    "api/data/attention/narrative_proposals.py",
    "api/data/attention/onboarding_settings.py",
    "api/data/attention/pc_adapter.py",
    "api/data/attention/reddit_browser.py",
    "api/data/attention/reddit_items.py",
    "api/data/attention/trends_keywords.py",
    "api/data/attention/twscrape_reader.py",
    "api/data/attention/web_queries.py",
    "api/analytics/attention/discovery.py",
    "api/analytics/attention/narratives.py",
    "api/analytics/attention/onboarding.py",
    "api/analytics/attention/score.py",
    "api/analytics/attention/universe.py",
    "api/analytics/narrative/mapping.py",
    "api/analytics/narrative/narrative_config.py",
})

SQLITE_CONNECT_ALLOWLIST: frozenset[str] = frozenset({
    "api/data/cache.py",
    "api/data/catalog_store.py",  # D-39: journal mode of a new catalog
    "api/data/direction_store.py",
    "api/data/experiments_queue.py",  # D-39: the research queue
    "api/data/htf_checkpoint.py",
    "api/data/htf_store.py",
    "api/data/portfolio/store.py",
    "api/data/supervisor_store.py",
    "api/execution/ledger.py",  # D-42: the ledger of the order program
    "api/scripts/refresh_htf.py",
})

# Outside the frozen lists: these never write the site's own data. They make a copy in a folder of their own (`os.replace`, and
# SQLite's own backup of a source that is opened read-only), also on a server where only Python's standard library is there yet.
STANDALONE_ALLOWLIST: frozenset[str] = frozenset({"api/scripts/data_set.py", "api/scripts/data_send.py", "api/scripts/backup.py"})

DUCKDB_CONNECT_ALLOWLIST: frozenset[str] = frozenset({
    "api/data/cache.py",
    "api/data/catalog_store.py",  # D-39: the only lake connection
    "api/data/pair_trading/bar_store.py",
})


def _rel_posix(path: Path, root: Path) -> str:
    return path.relative_to(root).as_posix()


def find_unregistered_page_routers(api_root: Path, registry: DatasetRegistry = REGISTRY) -> list[str]:
    routers_dir = api_root / "routers"
    violations: list[str] = []
    registered_domains = {spec.domain for spec in registry.all()}

    for py_path in sorted(walk_py(routers_dir)):
        rel = _rel_posix(py_path, routers_dir)
        if rel in UTILITY_ROUTERS:
            continue
        contract = PAGE_ROUTER_CONTRACTS.get(rel)
        if contract is None:
            violations.append(f"unregistered router: api/routers/{rel}")
            continue
        for dom in contract["domains"]:  # type: ignore[index]
            if dom not in registered_domains:
                violations.append(f"router {rel} references unregistered domain {dom}")
        health_files = contract.get("health_files")
        if health_files:
            combined = "\n".join((api_root / f).read_text(encoding="utf-8") for f in health_files)  # type: ignore[arg-type]
            if "ChartHealth" not in combined and "chart_health" not in combined:
                violations.append(f"router {rel} health files missing ChartHealth/chart_health")
        observe_files = contract.get("observe_only_sources_files")
        if observe_files:
            combined = "\n".join((api_root / f).read_text(encoding="utf-8") for f in observe_files)  # type: ignore[arg-type]
            if "generated_at" not in combined or "sources" not in combined:
                violations.append(f"observe_only router {rel} missing generated_at/sources contract")
    return violations


def find_registry_metadata_violations(
    specs: tuple[DatasetSpec, ...] = DEFAULT_SPECS,
    workers: tuple[WorkerSpec, ...] = DEFAULT_WORKERS,
) -> list[str]:
    violations: list[str] = []
    reg = DatasetRegistry(specs)
    resolve_system_states(registry=reg, workers=workers)

    for s in reg.all():
        if not s.display_name.strip():
            violations.append(f"{s.dataset_id}: empty display_name")
        if not s.report_group.strip():
            violations.append(f"{s.dataset_id}: empty report_group")
        if not s.serves_sections:
            violations.append(f"{s.dataset_id}: empty serves_sections")
        if BANNED_COPY_RE.search(f"{s.display_name} {s.report_group}"):
            violations.append(f"{s.dataset_id}: banned verdict token in display metadata")
    for w in workers:
        if not w.display_name.strip():
            violations.append(f"{w.worker_id}: empty display_name")
        if not w.report_group.strip():
            violations.append(f"{w.worker_id}: empty report_group")
        if not w.serves_sections:
            violations.append(f"{w.worker_id}: empty serves_sections")
        if BANNED_COPY_RE.search(f"{w.display_name} {w.report_group}"):
            violations.append(f"{w.worker_id}: banned verdict token in display metadata")
    return violations


def find_telegram_leaks(api_root: Path) -> list[str]:
    violations: list[str] = []
    tests_dir = api_root / "tests"
    notifier = (api_root / "data" / "telegram_notifier.py").resolve()
    for py_path in sorted(walk_py(api_root)):
        if tests_dir in py_path.parents or py_path.resolve() == notifier:
            continue
        text = py_path.read_text(encoding="utf-8", errors="ignore")
        if "api.telegram.org" in text:
            violations.append(_rel_posix(py_path, api_root.parent))
    return violations


def find_raw_atomic_write_violations(api_root: Path) -> list[str]:
    violations: list[str] = []
    cache_py = (api_root / "data" / "cache.py").resolve()
    for sub in ("data", "analytics", "execution", "routers", "scripts"):
        base = api_root / sub
        if not base.is_dir():
            continue
        for py_path in sorted(walk_py(base)):
            if py_path.resolve() == cache_py:
                continue
            text = py_path.read_text(encoding="utf-8", errors="ignore")
            rel = _rel_posix(py_path, api_root.parent)
            if "os.replace(" in text and rel not in STANDALONE_ALLOWLIST:
                violations.append(f"{rel}: raw os.replace(")
            # Exclude `_atomic_to_parquet(` helper calls while rejecting `.to_parquet(`.
            if re.search(r"(?<!_atomic)\.to_parquet\(", text):
                violations.append(f"{rel}: raw .to_parquet(")
    return violations


def find_storage_and_db_violations(api_root: Path) -> list[str]:
    violations: list[str] = []
    repo_root = api_root.parent
    for sub in ("data", "analytics", "execution", "routers", "scripts"):
        base = api_root / sub
        if not base.is_dir():
            continue
        for py_path in sorted(walk_py(base)):
            rel = _rel_posix(py_path, repo_root)
            text = py_path.read_text(encoding="utf-8", errors="ignore")
            if sub in ("data", "analytics"):
                if "cache.CACHE_ROOT" in text or re.search(r"from\s+api\.data\.cache\s+import\b[^\n]*\bCACHE_ROOT\b", text):
                    if "/pair_trading/" in rel or rel not in LEGACY_CACHE_ROOT_ALLOWLIST:
                        violations.append(f"{rel}: unapproved CACHE_ROOT reference")
                if re.search(r"Path\(__file__\)\.resolve\(\)\.parents\[", text) and rel not in LEGACY_PARENTS_ALLOWLIST:
                    violations.append(f"{rel}: unapproved Path(__file__).resolve().parents[...] path hack")
            if "sqlite3.connect(" in text and rel not in SQLITE_CONNECT_ALLOWLIST | STANDALONE_ALLOWLIST:
                violations.append(f"{rel}: unapproved sqlite3.connect(")
            if "duckdb.connect(" in text and rel not in DUCKDB_CONNECT_ALLOWLIST:
                violations.append(f"{rel}: unapproved duckdb.connect(")
            if rel == "api/data/pair_trading/bar_store.py":
                tree = ast.parse(text)
                for node in ast.walk(tree):
                    if (
                        isinstance(node, ast.Call)
                        and isinstance(node.func, ast.Attribute)
                        and isinstance(node.func.value, ast.Name)
                        and node.func.value.id == "cache"
                        and node.func.attr == "_connect"
                    ):
                        violations.append(f"{rel}: bar_store must never call cache._connect(")
    return violations


LAKE_STORE = "api/data/catalog_store.py"
EXTENSION_INSTALLER = "api/scripts/install_duckdb_extensions.py"


def find_lake_violations(api_root: Path) -> list[str]:
    """D-39: one door to the lake, rows only added, extensions installed by hand, the catalog kept on spec 1.0."""
    violations: list[str] = []
    for sub in ("data", "analytics", "execution", "routers", "scripts"):
        for py_path in sorted(walk_py(api_root / sub)):
            rel = _rel_posix(py_path, api_root.parent)
            text = py_path.read_text(encoding="utf-8", errors="ignore")
            if rel != LAKE_STORE and re.search(r"ducklake:|\bINTO\s+lake\.|catalog_store\._(?:writer|attach|open)\b", text):
                violations.append(f"{rel}: only catalog_store opens or writes the lake")
            if re.search(r"\b(?:UPDATE|DELETE\s+FROM|TRUNCATE(?:\s+TABLE)?|DROP\s+TABLE|MERGE\s+INTO)\s+(?:IF\s+EXISTS\s+)?lake\.", text):
                violations.append(f"{rel}: a lake row is never changed or removed")
            if rel != EXTENSION_INSTALLER and re.search(r"[\"']\s*(?:FORCE\s+)?INSTALL\s", text):
                violations.append(f"{rel}: running code never installs an extension")
            if re.search(r"AUTOMATIC_MIGRATION|ducklake_default_version", text, re.I):
                violations.append(f"{rel}: the catalog stays on spec 1.0")
    return violations


# --- Positive guards (actual repo must pass cleanly) --------------------------

def test_all_page_routers_have_dataset_specs_and_chart_health():
    assert find_unregistered_page_routers(API_DIR) == []


def test_registry_and_workers_have_plain_english_metadata_and_no_cycles():
    assert find_registry_metadata_violations() == []


def test_no_direct_telegram_urls_outside_telegram_notifier():
    assert find_telegram_leaks(API_DIR) == []


def test_no_raw_os_replace_or_to_parquet_outside_cache():
    assert find_raw_atomic_write_violations(API_DIR) == []


def test_no_unapproved_cache_root_parents_or_db_connect():
    assert find_storage_and_db_violations(API_DIR) == []


def test_the_lake_has_one_door_and_only_grows():
    assert find_lake_violations(API_DIR) == []


# --- Negative-case fixture proofs (every guard MUST fail red on violation) ----

def test_negative_unregistered_page_router_fails_guard(tmp_path):
    fake_api = tmp_path / "api"
    (fake_api / "routers").mkdir(parents=True)
    (fake_api / "routers" / "new_unregistered_page.py").write_text("from fastapi import APIRouter\n", encoding="utf-8")
    violations = find_unregistered_page_routers(fake_api)
    assert any("new_unregistered_page.py" in v for v in violations)


def test_negative_missing_metadata_and_cycle_fail_guard():
    bad_spec = DatasetSpec(
        dataset_id="bad_ds",
        domain="screener",
        provider="ccxt",
        recovery_mode="backfillable",
        calendar_profile="crypto_24x7",
        freshness_ttl_seconds=60,
        stale_after_seconds=300,
        proactive_lead_seconds=10,
        priority=1,
    )
    violations = find_registry_metadata_violations(specs=(bad_spec,), workers=())
    assert len(violations) == 3

    cyc_w1 = WorkerSpec("w1", "W1", "G", ("/",), depends_on_systems=("w2",))
    cyc_w2 = WorkerSpec("w2", "W2", "G", ("/",), depends_on_systems=("w1",))
    with pytest.raises(CycleError):
        find_registry_metadata_violations(specs=DEFAULT_SPECS, workers=(cyc_w1, cyc_w2))


def test_negative_direct_telegram_url_fails_guard(tmp_path):
    fake_api = tmp_path / "api"
    (fake_api / "data").mkdir(parents=True)
    (fake_api / "data" / "telegram_notifier.py").write_text("URL = 'https://api.telegram.org'\n", encoding="utf-8")
    (fake_api / "data" / "rogue_sender.py").write_text("URL = 'https://api.telegram.org/bot123'\n", encoding="utf-8")
    violations = find_telegram_leaks(fake_api)
    assert violations == ["api/data/rogue_sender.py"]


def test_negative_raw_atomic_writes_fail_guard(tmp_path):
    fake_api = tmp_path / "api"
    (fake_api / "data" / "pair_trading").mkdir(parents=True)
    (fake_api / "data" / "cache.py").write_text("os.replace(a, b)\ndf.to_parquet(fh)\n", encoding="utf-8")
    (fake_api / "data" / "pair_trading" / "bad_writer.py").write_text(
        "import os\nos.replace('a', 'b')\ndf.to_parquet('x.parquet')\n",
        encoding="utf-8",
    )
    violations = find_raw_atomic_write_violations(fake_api)
    assert len(violations) == 2
    assert all("bad_writer.py" in v for v in violations)


def test_negative_unapproved_cache_root_parents_and_db_connect_fail_guard(tmp_path):
    fake_api = tmp_path / "api"
    (fake_api / "data" / "pair_trading").mkdir(parents=True)
    (fake_api / "data" / "pair_trading" / "bad_pt.py").write_text(
        "p = cache.CACHE_ROOT / 'x'\nsqlite3.connect('x.db')\n",
        encoding="utf-8",
    )
    (fake_api / "data" / "pair_trading" / "bar_store.py").write_text(
        "conn = cache._connect()\n",
        encoding="utf-8",
    )
    (fake_api / "analytics").mkdir(parents=True)
    (fake_api / "analytics" / "bad_hack.py").write_text(
        "root = Path(__file__).resolve().parents[2] / 'cache'\nduckdb.connect()\n",
        encoding="utf-8",
    )
    violations = find_storage_and_db_violations(fake_api)
    assert any("bad_pt.py: unapproved CACHE_ROOT" in v for v in violations)
    assert any("bad_pt.py: unapproved sqlite3.connect(" in v for v in violations)
    assert any("bar_store.py: bar_store must never call cache._connect(" in v for v in violations)
    assert any("bad_hack.py: unapproved Path(__file__).resolve().parents" in v for v in violations)
    assert any("bad_hack.py: unapproved duckdb.connect(" in v for v in violations)


def test_negative_lake_guard(tmp_path):
    for sub in ("data", "analytics", "execution", "routers", "scripts"):
        (tmp_path / "api" / sub).mkdir(parents=True)
    planted = {
        "analytics/a.py": "con.execute(\"ATTACH 'ducklake:sqlite:x' AS lake\")\n",
        "data/b.py": "con.execute('INSERT INTO lake.obs_raw_exchange SELECT 1')\n",
        "data/catalog_store.py": "con.execute('DELETE FROM lake.obs_raw_exchange')\n",
        "data/c.py": "con.execute('INSTALL ducklake')\n",
        "scripts/d.py": "con.execute('SET ducklake_default_version = 1')\n",
        "scripts/install_duckdb_extensions.py": "con.execute(f'INSTALL {name}')\n",
    }
    for rel, text in planted.items():
        (tmp_path / "api" / rel).write_text(text, encoding="utf-8")
    got = {v.split(":")[0].removeprefix("api/") for v in find_lake_violations(tmp_path / "api")}
    assert got == set(planted) - {"scripts/install_duckdb_extensions.py"}


# --- LLM narrative onboarding guards (Phase 8; AC-19, AC-24, AC-25) ---------------------------------------------

PROVIDER_HOSTS = ("api.cloudflare.com", "api.groq.com")
LLM_CLIENT = "api/data/attention/llm_client.py"
LOADER_IMPORT_RE = re.compile(
    r"^\s*(?:from|import)\s+[\w.]*\b(?:narratives|narrative_config|trends_keywords|onboarding_resolver|web_queries)\b"
    r"|^\s*from\s+api\.[\w.]+\s+import\s+[^\n]*\b(?:narratives|narrative_config|trends_keywords|onboarding_resolver"
    r"|web_queries)\b",
    re.M,
)
WORKFLOW_SCRIPT_RE = re.compile(r"python\s+(?:-m\s+(api\.scripts\.\w+)|(api/scripts/\w+\.py))")
PC_TASK_SCRIPTS = {"refresh_attention"}


def find_provider_host_leaks(api_root: Path) -> list[str]:
    """Provider hosts only in llm_client.py; openrouter.ai nowhere."""
    out = []
    for py in walk_py(api_root):
        rel = _rel_posix(py, api_root.parent)
        if rel.startswith("api/tests/"):
            continue
        text = py.read_text(encoding="utf-8", errors="ignore")
        if "openrouter.ai" in text:
            out.append(f"{rel}: openrouter.ai")
        if rel != LLM_CLIENT and any(h in text for h in PROVIDER_HOSTS):
            out.append(f"{rel}: provider host")
    for json_path in (api_root / "data").glob("*.json"):
        if "openrouter.ai" in json_path.read_text(encoding="utf-8", errors="ignore"):
            out.append(f"{_rel_posix(json_path, api_root.parent)}: openrouter.ai")
    return out


def find_llm_subprocess_or_git(api_root: Path) -> list[str]:
    """llm_onboarding_* and llm_client never import subprocess or mention git."""
    out = []
    for py in sorted((api_root / "data" / "attention").glob("llm_*.py")):
        text = py.read_text(encoding="utf-8", errors="ignore")
        if re.search(r"^\s*(?:import|from)\s+subprocess\b", text, re.M) or "os.system(" in text:
            out.append(f"{py.name}: subprocess")
        if re.search(r"\bgit\b", text, re.I):
            out.append(f"{py.name}: git")
    return out


def find_llm_tests_without_deny_network(api_root: Path) -> list[str]:
    tests = api_root / "tests" / "data" / "attention"
    return [p.name for p in sorted(tests.glob("test_llm_*.py"))
            if "deny_network(" not in p.read_text(encoding="utf-8", errors="ignore")]


def find_unlisted_loader_workflows(repo_root: Path) -> list[str]:
    """AC-25: every workflow step whose script imports a narrative/keyword/article loader runs on the PC task or is
    named in the deploy/README.md exception table."""
    readme = (repo_root / "deploy" / "README.md").read_text(encoding="utf-8")
    start = readme.find("## GitHub jobs that do not see approved placements")
    section = readme[start:readme.find("\n## ", start + 1)] if start >= 0 else ""
    out = []
    for wf in sorted((repo_root / ".github" / "workflows").glob("*.yml")):
        for m in WORKFLOW_SCRIPT_RE.finditer(wf.read_text(encoding="utf-8")):
            mod = m.group(1) or m.group(2)
            name = mod.rsplit(".", 1)[-1] if m.group(1) else Path(mod).stem
            script = repo_root / "api" / "scripts" / f"{name}.py"
            if not script.is_file() or not LOADER_IMPORT_RE.search(script.read_text(encoding="utf-8")):
                continue
            if name in PC_TASK_SCRIPTS and name in section:
                continue
            if name not in section and wf.name not in section:
                out.append(f"{wf.name}: {name}")
    return out


def test_provider_hosts_only_in_llm_client():
    assert find_provider_host_leaks(API_DIR) == []


def test_telegram_host_still_only_in_notifier_with_bot_api():
    assert find_telegram_leaks(API_DIR) == []
    assert "class TelegramBotApi" in (API_DIR / "data" / "telegram_notifier.py").read_text(encoding="utf-8")


def test_llm_modules_no_subprocess_no_git():
    assert find_llm_subprocess_or_git(API_DIR) == []


def test_llm_test_modules_apply_deny_network():
    assert find_llm_tests_without_deny_network(API_DIR) == []


def test_overlay_location_outside_checkout_and_git_add_paths(monkeypatch):
    from api.data import cache
    from api.data.attention import llm_onboarding_overlay as ov

    monkeypatch.setattr(ov, "ROOT_OVERRIDE", None)
    monkeypatch.delenv("SCREENER_DATA_ROOT", raising=False)
    monkeypatch.setattr(cache, "CACHE_ROOT", cache.DEFAULT_CACHE_ROOT)
    repo = API_DIR.parent.resolve()
    root = ov.root().resolve()
    assert repo != root and repo not in root.parents, "approved root must be outside the checkout"
    for wf in (repo / ".github" / "workflows").glob("*.yml"):
        for line in wf.read_text(encoding="utf-8").splitlines():
            if "git add" in line:
                assert "llm_onboarding" not in line, wf.name


def test_consumer_inventory_workflows_listed():
    assert find_unlisted_loader_workflows(API_DIR.parent) == []


def test_negative_provider_host_and_openrouter_fail_guard(tmp_path):
    fake_api = tmp_path / "api"
    (fake_api / "data" / "attention").mkdir(parents=True)
    (fake_api / "data" / "attention" / "llm_client.py").write_text("H = 'api.cloudflare.com'\n", encoding="utf-8")
    (fake_api / "data" / "rogue.py").write_text("H = 'https://api.groq.com/x'\nO = 'openrouter.ai'\n", encoding="utf-8")
    v = find_provider_host_leaks(fake_api)
    assert "api/data/rogue.py: provider host" in v and "api/data/rogue.py: openrouter.ai" in v
    assert not any("llm_client" in x for x in v)


def test_negative_llm_subprocess_and_git_fail_guard(tmp_path):
    fake_api = tmp_path / "api"
    (fake_api / "data" / "attention").mkdir(parents=True)
    (fake_api / "data" / "attention" / "llm_onboarding_bad.py").write_text(
        "import subprocess\nCMD = ['git', 'commit']\nok = '1'.isdigit()\n", encoding="utf-8")
    (fake_api / "data" / "attention" / "llm_onboarding_ok.py").write_text("ok = '1'.isdigit()\n", encoding="utf-8")
    assert find_llm_subprocess_or_git(fake_api) == ["llm_onboarding_bad.py: subprocess", "llm_onboarding_bad.py: git"]


def test_negative_deny_network_missing_fails_guard(tmp_path):
    fake_api = tmp_path / "api"
    d = fake_api / "tests" / "data" / "attention"
    d.mkdir(parents=True)
    (d / "test_llm_onboarding_x.py").write_text("def test_x():\n    pass\n", encoding="utf-8")
    assert find_llm_tests_without_deny_network(fake_api) == ["test_llm_onboarding_x.py"]


def test_negative_unlisted_loader_workflow_fails_guard(tmp_path):
    (tmp_path / ".github" / "workflows").mkdir(parents=True)
    (tmp_path / "api" / "scripts").mkdir(parents=True)
    (tmp_path / "deploy").mkdir()
    (tmp_path / "deploy" / "README.md").write_text("## GitHub jobs that do not see approved placements\n\nnone\n",
                                                    encoding="utf-8")
    (tmp_path / "api" / "scripts" / "new_job.py").write_text(
        "from api.analytics.attention import narratives\n", encoding="utf-8")
    (tmp_path / ".github" / "workflows" / "new.yml").write_text("run: uv run python -m api.scripts.new_job\n",
                                                               encoding="utf-8")
    assert find_unlisted_loader_workflows(tmp_path) == ["new.yml: new_job"]
