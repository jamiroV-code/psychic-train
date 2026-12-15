"""WP7 Step 49: Static tooling guards for P1b keyless voice modules (AC-17, AC-18)."""
from __future__ import annotations

import ast
from pathlib import Path
import re

import pytest

from api.tests.network_guard import deny_network
from api.tests.tooling_guards import test_pc_collector_guards as pc_guards
from api.tests.tooling_guards._common import API_DIR, REPO_ROOT

ATTN_DIR = API_DIR / "data" / "attention"
SCRIPTS_DIR = API_DIR / "scripts"

P1B_PURE = (
    ATTN_DIR / "tg_parse.py",
    ATTN_DIR / "news_parse.py",
    ATTN_DIR / "voice_day.py",
)
P1B_FETCH = (
    ATTN_DIR / "tg_fetch.py",
    ATTN_DIR / "news_fetch.py",
)
P1B_CORE = P1B_PURE + P1B_FETCH + (
    ATTN_DIR / "voice_commit.py",
    ATTN_DIR / "voice_lists.py",
    ATTN_DIR / "telegram_channels.py",
    ATTN_DIR / "news_gov.py",
    SCRIPTS_DIR / "propose_list_change.py",
)


@pytest.fixture(autouse=True)
def _no_net(monkeypatch):
    deny_network(monkeypatch)


def _read(path: Path) -> str:
    return path.read_text(encoding="utf-8")


def _imports(src: str) -> set[str]:
    mods: set[str] = set()
    for node in ast.walk(ast.parse(src)):
        if isinstance(node, ast.Import):
            mods.update(a.name for a in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module:
            mods.add(node.module)
    return mods


def _check_no_perp_cache(src: str) -> list[str]:
    return [tok for tok in ("perp_positioning", "pair_trading/cache") if tok in src]


def _check_no_cache_root_const(src: str) -> list[str]:
    return ["CACHE_ROOT"] if re.search(r"\bCACHE_ROOT\b", src) else []


def _check_no_raw_atomic_write(src: str) -> list[str]:
    return [tok for tok in ("os.replace(", ".to_parquet(") if tok in src]


def _check_no_sqlite_or_duckdb(src: str) -> list[str]:
    mods = _imports(src)
    return [m for m in sorted(mods) if m in ("sqlite3", "duckdb") or m.startswith(("sqlite3.", "duckdb."))]


def _check_no_first_seen(src: str) -> list[str]:
    return ["first_seen"] if "first_seen" in src else []


def _check_http_calls_via_retry(src: str) -> list[str]:
    tree = ast.parse(src)
    bad: list[str] = []

    class _V(ast.NodeVisitor):
        def __init__(self) -> None:
            self.in_bounded_get = False

        def visit_ClassDef(self, node: ast.ClassDef) -> None:
            if node.name == "BoundedClient":
                for item in node.body:
                    if isinstance(item, ast.FunctionDef) and item.name == "get":
                        prev = self.in_bounded_get
                        self.in_bounded_get = True
                        self.generic_visit(item)
                        self.in_bounded_get = prev
                    else:
                        self.visit(item)
                return
            self.generic_visit(node)

        def visit_Call(self, node: ast.Call) -> None:
            if not self.in_bounded_get and isinstance(node.func, ast.Attribute):
                if node.func.attr in ("get", "post", "stream"):
                    target = node.func.value
                    if isinstance(target, ast.Name) and target.id in ("client", "gated", "httpx", "cli"):
                        bad.append(f"{target.id}.{node.func.attr}:{node.lineno}")
            self.generic_visit(node)

    _V().visit(tree)
    return bad


def _check_no_third_party_parsers(src: str) -> list[str]:
    banned = ("bs4", "lxml", "defusedxml", "feedparser", "selectolax")
    mods = _imports(src)
    return [m for m in sorted(mods) if any(m == b or m.startswith(b + ".") for b in banned)]


def _check_no_verdict_words(src: str) -> list[str]:
    return [w for w in ("triggered", "confirmed") if re.search(rf"\b{w}\b", src, re.IGNORECASE)]


def _check_commit_points_literal_or_const(src: str) -> list[str]:
    bad: list[str] = []
    for node in ast.walk(ast.parse(src)):
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute) and node.func.attr == "commit_points":
            if not node.args:
                bad.append(f"missing store arg:{node.lineno}")
                continue
            arg0 = node.args[0]
            ok_lit = isinstance(arg0, ast.Constant) and isinstance(arg0.value, str)
            ok_const = isinstance(arg0, ast.Name) and arg0.id.isupper()
            if not (ok_lit or ok_const):
                bad.append(f"non-constant store arg:{node.lineno}")
    return bad


def test_new_modules_never_write_under_the_perp_cache_or_name_perp_positioning():
    for p in P1B_CORE:
        assert _check_no_perp_cache(_read(p)) == [], p.name


def test_new_modules_use_cache_root_function_not_the_constant():
    for p in P1B_CORE:
        assert _check_no_cache_root_const(_read(p)) == [], p.name


def test_no_raw_atomic_write_strings():
    for p in P1B_CORE:
        assert _check_no_raw_atomic_write(_read(p)) == [], p.name


def test_no_sqlite_or_duckdb():
    for p in P1B_CORE:
        assert _check_no_sqlite_or_duckdb(_read(p)) == [], p.name


def test_no_first_seen():
    for p in P1B_CORE:
        assert _check_no_first_seen(_read(p)) == [], p.name


def test_every_http_call_goes_through_get_with_retry_and_a_pacer():
    for p in P1B_FETCH:
        assert _check_http_calls_via_retry(_read(p)) == [], p.name


def test_every_fetch_module_names_the_honest_user_agent():
    for p in P1B_FETCH:
        src = _read(p)
        assert "USER_AGENT =" in src, p.name
        assert "my-site-" in src, p.name


def test_no_secret_or_response_text_in_any_log_or_print():
    for p in P1B_CORE:
        src = _read(p)
        for node in ast.walk(ast.parse(src)):
            if isinstance(node, ast.Call):
                fn = node.func
                is_print = isinstance(fn, ast.Name) and fn.id == "print"
                is_log = isinstance(fn, ast.Attribute) and fn.attr in ("info", "warning", "error", "debug")
                if is_print or is_log:
                    seg = ast.get_source_segment(src, node) or ""
                    assert "resp.text" not in seg and "resp.content" not in seg, f"{p.name}:{node.lineno}"


def test_every_commit_points_call_names_a_literal_or_module_constant_store():
    for p in P1B_CORE:
        assert _check_commit_points_literal_or_const(_read(p)) == [], p.name


def test_html_and_xml_use_the_standard_library_only():
    for p in P1B_CORE:
        assert _check_no_third_party_parsers(_read(p)) == [], p.name


def test_api_telegram_org_appears_only_in_the_notifier():
    for p in P1B_CORE:
        assert "api.telegram.org" not in _read(p), p.name


def test_author_and_username_strings_appear_only_in_news_parse():
    for p in P1B_CORE:
        if p.name == "news_parse.py":
            continue
        src = _read(p)
        # Allow density.MAX_PER_AUTHOR constant name, forbid raw JSON keys "author" / "username"
        assert '"author"' not in src and "'author'" not in src, p.name
        assert '"username"' not in src and "'username'" not in src, p.name


def test_collectors_never_read_the_list_seed_files():
    allowed = {"voice_lists.py", "propose_list_change.py"}
    for p in P1B_CORE:
        if p.name in allowed:
            continue
        assert "list_seeds" not in _read(p), p.name


def test_router_and_main_never_import_the_new_collectors():
    targets = [API_DIR / "main.py"] + sorted((API_DIR / "routers").glob("*.py"))
    banned = {"telegram_channels", "news_gov", "tg_fetch", "news_fetch"}
    for p in targets:
        mods = _imports(_read(p))
        for b in banned:
            assert not any(m == b or m.endswith("." + b) for m in mods), f"{p.name} imports {b}"


def test_only_the_initial_seeding_script_creates_list_cards():
    for p in sorted(SCRIPTS_DIR.glob("*.py")):
        if p.name == "propose_list_change.py":
            continue
        src = _read(p)
        assert '"channel-list"' not in src and "'channel-list'" not in src, p.name
        assert '"feed-list"' not in src and "'feed-list'" not in src, p.name


def test_only_news_parse_imports_xml():
    for p in P1B_CORE:
        if p.name == "news_parse.py":
            continue
        mods = _imports(_read(p))
        assert not any(m == "xml" or m.startswith("xml.") for m in mods), p.name


def test_no_verdict_words_in_new_modules():
    for p in P1B_CORE:
        assert _check_no_verdict_words(_read(p)) == [], p.name


def test_pure_modules_are_on_the_list():
    pure_names = {p.name for p in pc_guards.PURE_MODULES}
    for p in P1B_PURE:
        assert p.name in pure_names


def test_planted_negative_for_each_guard():
    assert _check_no_perp_cache("x = 'perp_positioning'")
    assert _check_no_cache_root_const("x = cache.CACHE_ROOT")
    assert _check_no_raw_atomic_write("os.replace(a, b)")
    assert _check_no_raw_atomic_write("df.to_parquet(p)")
    assert _check_no_sqlite_or_duckdb("import sqlite3\n")
    assert _check_no_sqlite_or_duckdb("import duckdb\n")
    assert _check_no_first_seen("first_seen = 1")
    assert _check_http_calls_via_retry("client.get('https://x')\n")
    assert _check_no_third_party_parsers("import bs4\n")
    assert _check_no_verdict_words("status = 'confirmed'")
    assert _check_commit_points_literal_or_const("web_evidence.commit_points(store_var, sym, rows)\n")
