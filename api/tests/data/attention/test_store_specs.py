"""WP1 Steps 11 & 13: StoreSpec registry derivation and write-site AST guards (P0-3.1c)."""
from __future__ import annotations

import ast
from pathlib import Path

import pytest

from api.tests.network_guard import deny_network

TODAY_PC_STORES = frozenset({"xsearch_web", "reddit_web", "reddit_stream", "reddit_live_browser", "reddit_live_gql",
                             "reddit_monid"})   # Q6 B (owner 20-12-26): Reddit through Monid, PC side
TODAY_WORKER_STORES = frozenset({"exchange_volume", "coinbase_volume", "kraken_volume", "defillama"})
TODAY_PROBE_EXEMPT = TODAY_PC_STORES | TODAY_WORKER_STORES
P0_NEW_STORES = frozenset({"close_1d"})
P1A_NEW_STORES = frozenset({
    "perp_oi_binance",
    "perp_oi_hyperliquid",
    "funding_binance",
    "funding_hyperliquid",
    "hl_volume_ctx",
    "dex_activity",
    "taker_ratio_binance",
    "long_short_ratio_binance",
})
P1B_NEW_STORES = frozenset({"telegram_channels", "news_gov"})
P1C_NEW_STORES = frozenset({"dex_volume_ctx"})
OI_CEX_STORES = frozenset({"perp_oi_cex"})   # Bybit / OKX open interest (owner approval 21-12-26)
P2_NEW_STORES = frozenset({"github_dev_ev", "youtube_channels", "farcaster", "tiktok_rotated"})
V3_STORES = frozenset({"wikipedia", "coingecko", "trends", "reddit", "xsearch", "hyperliquid_volume", "github_dev"})


@pytest.fixture(autouse=True)
def _no_network(monkeypatch):
    deny_network(monkeypatch)


def test_derived_probe_exempt_equals_todays_set_plus_declared_new_stores():
    from api.data.attention import registry

    assert hasattr(registry, "STORE_SPECS")
    assert TODAY_PROBE_EXEMPT <= registry.PROBE_EXEMPT
    assert (registry.PROBE_EXEMPT - TODAY_PROBE_EXEMPT) <= (
        P0_NEW_STORES | P1A_NEW_STORES | P1B_NEW_STORES | P1C_NEW_STORES | P2_NEW_STORES | OI_CEX_STORES
    )


def test_derived_pc_stores_and_worker_stores_equal_todays_frozensets():
    from api.data.attention import registry

    assert hasattr(registry, "STORE_SPECS")
    assert registry.PC_STORES == TODAY_PC_STORES
    assert registry.WORKER_FETCHED_STORES == TODAY_WORKER_STORES


def test_derived_known_lag_days_equals_todays_dict():
    from api.data.attention import registry

    assert hasattr(registry, "STORE_SPECS")
    assert registry.KNOWN_LAG_DAYS == {"reddit_live_browser": 1, "reddit_live_gql": 1, "close_1d": 1}
    assert registry.DEFAULT_KNOWN_LAG_DAYS == 1


def test_evidence_required_is_disjoint_from_the_v3_stores():
    from api.data.attention import registry

    assert hasattr(registry, "EVIDENCE_REQUIRED")
    # reddit_monid (Q6 B) is a PC store that writes evidence rows like the other P2 voice stores.
    assert not (registry.EVIDENCE_REQUIRED & (V3_STORES | TODAY_PROBE_EXEMPT)) - {"reddit_monid"}


def test_every_store_in_source_impls_and_exchange_series_has_a_spec():
    from api.analytics.attention import discovery
    from api.data.attention import registry

    spec_names = {s.name for s in registry.STORE_SPECS}
    for stores in registry.SOURCE_IMPLS.values():
        for name in stores:
            assert name in spec_names, name
    for name in discovery.EXCHANGE_SERIES.values():
        assert name in spec_names, name


def _module_constants(tree: ast.Module) -> dict[str, str]:
    consts: dict[str, str] = {}
    for node in tree.body:
        if isinstance(node, ast.Assign) and isinstance(node.value, ast.Constant) and isinstance(node.value.value, str):
            for target in node.targets:
                if isinstance(target, ast.Name):
                    consts[target.id] = node.value.value
    return consts


def _scan_commit_calls(roots: list[Path], spec_names: set[str]) -> tuple[list[str], dict[str, set[str]]]:
    from api.data.attention import reddit_core

    errors: list[str] = []
    resolved_by_file: dict[str, set[str]] = {}
    targets = {"commit_day", "commit_point", "commit_points"}
    for root in roots:
        for path in sorted(root.rglob("*.py")):
            src = path.read_text(encoding="utf-8")
            tree = ast.parse(src, filename=str(path))
            consts = _module_constants(tree)
            parent_params: dict[int, set[str]] = {}

            def _visit(node: ast.AST, params: set[str]) -> None:
                if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                    params = params | {a.arg for a in node.args.args}
                if isinstance(node, ast.Call):
                    parent_params[id(node)] = params
                for child in ast.iter_child_nodes(node):
                    _visit(child, params)

            _visit(tree, set())
            for node in ast.walk(tree):
                if not isinstance(node, ast.Call):
                    continue
                func = node.func
                call_name = (
                    func.attr
                    if isinstance(func, ast.Attribute)
                    and isinstance(func.value, ast.Name)
                    and func.value.id == "web_evidence"
                    and func.attr in targets
                    else None
                )
                if call_name is None:
                    continue
                if not node.args:
                    errors.append(f"{path}:{node.lineno}: {call_name}() missing source arg")
                    continue
                arg0 = node.args[0]
                fn_params = parent_params.get(id(node), set())
                if isinstance(arg0, ast.Constant) and isinstance(arg0.value, str):
                    names = {arg0.value}
                elif isinstance(arg0, ast.Name) and arg0.id in consts:
                    names = {consts[arg0.id]}
                elif (
                    path.name == "reddit_live.py"
                    and isinstance(arg0, ast.Name)
                    and arg0.id == "store_name"
                    and "store_name" in fn_params
                ):
                    assert set(reddit_core.STORES.values()) == set(reddit_core.METHOD_IDS)
                    names = set(reddit_core.STORES.values())
                else:
                    errors.append(f"{path}:{node.lineno}: unresolved {call_name}() source arg")
                    continue
                resolved_by_file.setdefault(path.name, set()).update(names)
                for name in sorted(names):
                    if name not in spec_names:
                        errors.append(f"{path}:{node.lineno}: {call_name}({name!r}) not in STORE_SPECS")
    return errors, resolved_by_file


def test_every_store_written_through_commit_day_or_commit_point_has_a_spec():
    from api.data.attention import registry

    api_root = Path(registry.__file__).resolve().parents[2]
    spec_names = {s.name for s in registry.STORE_SPECS}
    errors, resolved = _scan_commit_calls([api_root / "data", api_root / "scripts"], spec_names)
    assert not errors, "\n".join(errors)
    assert resolved["reddit_web.py"] == {"reddit_web"}
    assert resolved["reddit_stream.py"] == {"reddit_stream"}
    assert resolved["attention_pc_refresh.py"] == {"xsearch_web"}
    assert resolved["reddit_live.py"] == {"reddit_live_browser", "reddit_live_gql"}


def test_store_spec_guard_fails_on_a_planted_commit_points_call_with_an_unregistered_store(tmp_path):
    from api.data.attention import registry

    spec_names = {s.name for s in registry.STORE_SPECS}
    for fn_name in ("commit_points", "commit_point"):
        sub = tmp_path / fn_name
        sub.mkdir()
        planted = sub / "bad_caller.py"
        planted.write_text(f'web_evidence.{fn_name}("not_a_registered_store", "BTC", [])\n', encoding="utf-8")
        errors, _ = _scan_commit_calls([sub], spec_names)
        assert len(errors) == 1
        assert "bad_caller.py:1" in errors[0] and "not_a_registered_store" in errors[0]
