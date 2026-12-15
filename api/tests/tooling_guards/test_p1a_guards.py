"""Tooling guards for narrative-zero-cost-pipeline-p1a (WP7 step 47, AC-17, AC-18, PL-12)."""

from __future__ import annotations

import ast
from pathlib import Path

import pytest

from api.tests.network_guard import deny_network
from api.tests.tooling_guards._common import API_DIR
from api.tests.tooling_guards.test_pc_collector_guards import PURE_MODULES

ATTN_DIR = API_DIR / "data" / "attention"
P1A_MODULE_NAMES = (
    "source_halt.py",
    "perp_symbols.py",
    "perp_fetch.py",
    "perp_oi.py",
    "dex_pools.py",
    "dex_fetch.py",
    "dex_activity.py",
    "dex_contracts.py",
)
P1A_MODULES = [ATTN_DIR / n for n in P1A_MODULE_NAMES]
P1A_FETCH_MODULES = [ATTN_DIR / n for n in ("perp_fetch.py", "dex_fetch.py", "dex_contracts.py")]
P1A_RUNNER_MODULES = [ATTN_DIR / n for n in ("perp_oi.py", "dex_activity.py")]
P1A_COLLECTOR_MODS = frozenset({"perp_symbols", "perp_fetch", "perp_oi", "dex_pools", "dex_fetch", "dex_activity", "dex_contracts"})


@pytest.fixture(autouse=True)
def _no_net(monkeypatch):
    deny_network(monkeypatch)


def _check_perp_boundary(src: str) -> list[str]:
    bad: list[str] = []
    if "perp_positioning" in src:
        bad.append("references perp_positioning")
    tree = ast.parse(src)
    for node in ast.walk(tree):
        if isinstance(node, ast.BinOp) and isinstance(node.op, ast.Div):
            if isinstance(node.right, ast.Constant) and node.right.value == "perp":
                bad.append(f"path join '/ \"perp\"' at line {node.lineno}")
    return bad


def _check_no_cache_root_const(src: str) -> list[str]:
    return ["CACHE_ROOT constant used"] if "CACHE_ROOT" in src else []


def _check_no_raw_atomic_write(src: str) -> list[str]:
    bad: list[str] = []
    if "os.replace(" in src:
        bad.append("os.replace(")
    if ".to_parquet(" in src:
        bad.append(".to_parquet(")
    return bad


def _check_no_db_connect(src: str) -> list[str]:
    bad: list[str] = []
    for token in ("sqlite3", "duckdb"):
        if token in src:
            bad.append(token)
    return bad


def _check_no_first_seen(src: str) -> list[str]:
    return ["first_seen"] if "first_seen" in src else []


def _check_no_bare_http(src: str) -> list[str]:
    bad: list[str] = []
    tree = ast.parse(src)
    for node in ast.walk(tree):
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute):
            if node.func.attr in ("get", "post") and isinstance(node.func.value, ast.Name):
                if node.func.value.id in ("client", "httpx", "gated", "cg_client"):
                    bad.append(f"bare {node.func.value.id}.{node.func.attr}( at line {node.lineno}")
    return bad


def _check_honest_ua(src: str) -> list[str]:
    if "USER_AGENT" not in src:
        return ["missing USER_AGENT"]
    if "Mozilla/" in src:
        return ["dishonest Mozilla/ UA"]
    return []


def _check_no_exc_in_log_or_print(src: str) -> list[str]:
    bad: list[str] = []
    tree = ast.parse(src)
    for node in ast.walk(tree):
        if isinstance(node, ast.Call):
            is_print = isinstance(node.func, ast.Name) and node.func.id == "print"
            is_log = isinstance(node.func, ast.Attribute) and isinstance(node.func.value, ast.Name) and node.func.value.id == "logger"
            if is_print or is_log:
                for arg in node.args:
                    if isinstance(arg, ast.JoinedStr):
                        for v in arg.values:
                            if isinstance(v, ast.FormattedValue) and isinstance(v.value, ast.Name):
                                if v.value.id in ("exc", "e", "err", "resp", "response"):
                                    bad.append(f"formatted {v.value.id} in log/print at line {node.lineno}")
    return bad


def _check_commit_points_store_literal(src: str) -> list[str]:
    bad: list[str] = []
    tree = ast.parse(src)
    consts = {
        node.targets[0].id
        for node in tree.body
        if isinstance(node, ast.Assign)
        and len(node.targets) == 1
        and isinstance(node.targets[0], ast.Name)
        and isinstance(node.value, ast.Constant)
        and isinstance(node.value.value, str)
    }
    for node in ast.walk(tree):
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute) and node.func.attr == "commit_points":
            if not node.args:
                bad.append(f"commit_points missing store arg at line {node.lineno}")
                continue
            a0 = node.args[0]
            ok = (isinstance(a0, ast.Constant) and isinstance(a0.value, str)) or (
                isinstance(a0, ast.Name) and a0.id in consts
            )
            if not ok:
                bad.append(f"non-literal store in commit_points at line {node.lineno}")
    return bad


def test_new_modules_never_write_under_the_perp_cache_or_name_perp_positioning():
    for path in P1A_MODULES:
        assert _check_perp_boundary(path.read_text(encoding="utf-8")) == [], path.name


def test_new_modules_use_cache_root_function_not_the_constant():
    for path in P1A_MODULES:
        assert _check_no_cache_root_const(path.read_text(encoding="utf-8")) == [], path.name


def test_no_raw_atomic_write_strings_in_new_modules():
    for path in P1A_MODULES:
        assert _check_no_raw_atomic_write(path.read_text(encoding="utf-8")) == [], path.name


def test_no_sqlite_or_duckdb_connect():
    for path in P1A_MODULES:
        assert _check_no_db_connect(path.read_text(encoding="utf-8")) == [], path.name


def test_no_first_seen_in_new_modules():
    for path in P1A_MODULES:
        assert _check_no_first_seen(path.read_text(encoding="utf-8")) == [], path.name


def test_every_new_http_call_goes_through_get_with_retry_and_a_pacer():
    for path in P1A_FETCH_MODULES:
        assert _check_no_bare_http(path.read_text(encoding="utf-8")) == [], path.name


def test_every_new_fetch_module_names_the_honest_user_agent():
    for path in P1A_FETCH_MODULES:
        assert _check_honest_ua(path.read_text(encoding="utf-8")) == [], path.name


def test_no_secret_or_response_text_in_any_log_or_print():
    for path in P1A_RUNNER_MODULES:
        assert _check_no_exc_in_log_or_print(path.read_text(encoding="utf-8")) == [], path.name


def test_pure_modules_are_on_the_list():
    names = {p.name for p in PURE_MODULES}
    assert "perp_symbols.py" in names
    assert "dex_pools.py" in names


def test_router_and_main_never_import_the_new_collectors():
    targets = [API_DIR / "main.py", *(API_DIR / "routers").rglob("*.py")]
    for path in targets:
        tree = ast.parse(path.read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            if isinstance(node, ast.ImportFrom) and node.module and "attention" in node.module:
                for alias in node.names:
                    assert alias.name not in P1A_COLLECTOR_MODS, f"{path}: imports {alias.name}"
            if isinstance(node, ast.Import):
                for alias in node.names:
                    for mod in P1A_COLLECTOR_MODS:
                        assert not alias.name.endswith("." + mod), f"{path}: imports {alias.name}"


def test_every_commit_points_call_names_a_literal_or_module_constant_store():
    for path in P1A_RUNNER_MODULES:
        assert _check_commit_points_store_literal(path.read_text(encoding="utf-8")) == [], path.name


def test_planted_negative_for_each_guard():
    assert _check_perp_boundary('x = root / "perp"\n')
    assert _check_perp_boundary('y = "perp_positioning"\n')
    assert _check_no_cache_root_const("p = cache.CACHE_ROOT / 'x'\n")
    assert _check_no_raw_atomic_write("os.replace(a, b)\n")
    assert _check_no_raw_atomic_write("df.to_parquet(p)\n")
    assert _check_no_db_connect("import sqlite3\n")
    assert _check_no_db_connect("import duckdb\n")
    assert _check_no_first_seen("first_seen = 1\n")
    assert _check_no_bare_http("client.get('https://example.com')\n")
    assert _check_honest_ua("USER_AGENT = 'Mozilla/5.0'\n")
    assert _check_honest_ua("x = 1\n")
    assert _check_no_exc_in_log_or_print("print(f'err {exc}')\n")
    assert _check_commit_points_store_literal("for s in stores:\n    web_evidence.commit_points(s, 'BTC', [])\n")
