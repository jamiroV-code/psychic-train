"""Tests for api.data.attention.perp_symbols (WP2 steps 15-16, FR-4, catch 3)."""

from __future__ import annotations

import json
from datetime import date

import pytest

from api.data import cache
from api.data.attention import tradeable_markets as tm
from api.tests.network_guard import deny_network
from api.tests.tooling_guards.test_pc_collector_guards import network_offenders


@pytest.fixture(autouse=True)
def _no_net(monkeypatch):
    deny_network(monkeypatch)


def _write_venue_list(root, venue: str, as_of: str, markets: list[dict], *, status: str = "ok", filename: str | None = None):
    vdir = root.joinpath(*tm.MARKETS_DIR, venue)
    vdir.mkdir(parents=True, exist_ok=True)
    doc = {"venue": venue, "as_of": as_of, "status": status, "markets": markets}
    (vdir / f"{filename or as_of}.json").write_text(json.dumps(doc), encoding="utf-8")


def test_scale_table_covers_every_alias_key():
    from api.data.attention import perp_symbols

    missing = set(tm.ALIASES.keys()) - set(perp_symbols.SCALE.keys())
    assert missing == set(), f"ALIASES keys missing from SCALE: {sorted(missing)}"


def test_scales():
    from api.data.attention import perp_symbols

    assert perp_symbols.scale_for("KPEPE") == 1000
    assert perp_symbols.scale_for("kPEPE") == 1000
    assert perp_symbols.scale_for("1000PEPE") == 1000
    assert perp_symbols.scale_for("1MBABYDOGE") == 1_000_000
    assert perp_symbols.scale_for("1000000MOG") == 1_000_000
    assert perp_symbols.scale_for("BTC") == 1


def test_binance_candidates_for_pepe_are_1000pepe_only_when_pepe_is_absent():
    from api.data.attention import perp_symbols

    assert perp_symbols.binance_candidates("PEPE", ["BTCUSDT", "1000PEPEUSDT"]) == ["1000PEPE"]
    assert perp_symbols.binance_candidates("PEPE", ["PEPEUSDT", "1000PEPEUSDT"]) == ["PEPE", "1000PEPE"]


def test_never_a_plain_symbol_plus_usdt_for_a_scaled_coin():
    from api.data.attention import perp_symbols

    res = perp_symbols.resolve("PEPE", "binance", ["BTCUSDT", "1000PEPEUSDT"])
    assert res is not None
    assert res.native == "1000PEPE"
    assert res.scale == 1000


def test_two_candidates_are_ambiguous_and_skipped():
    from api.data.attention import perp_symbols

    assert perp_symbols.resolve("PEPE", "binance", ["PEPEUSDT", "1000PEPEUSDT"]) is None
    assert perp_symbols.resolve("PEPE", "hyperliquid", ["PEPE", "kPEPE"]) is None


def test_hyperliquid_name_kpepe_maps_to_pepe_scale_1000():
    from api.data.attention import perp_symbols

    res = perp_symbols.resolve("PEPE", "hyperliquid", ["BTC", "kPEPE", "ETH"])
    assert res is not None
    assert res.native == "kPEPE"
    assert res.scale == 1000


def test_not_applicable_needs_both_fresh_lists_without_a_perp(isolated_cache):
    from api.data.attention import perp_symbols

    today = date(2026, 12, 15)
    root = cache.cache_root()

    # Neither list present -> unknown (None)
    assert perp_symbols.not_applicable("FOO", today) is None

    # Only binance present -> unknown
    _write_venue_list(root, "binance", "2026-12-15", [{"symbol": "BTC", "kind": "perp"}, {"symbol": "FOO", "kind": "spot"}])
    assert perp_symbols.not_applicable("FOO", today) is None

    # Hyperliquid stale -> unknown
    _write_venue_list(root, "hyperliquid", "2026-12-10", [{"symbol": "BTC", "kind": "perp"}])
    assert perp_symbols.not_applicable("FOO", today) is None

    # Hyperliquid failed -> unknown
    _write_venue_list(root, "hyperliquid", "2026-12-15", [], status="failed")
    assert perp_symbols.not_applicable("FOO", today) is None

    # Both fresh and ok; FOO only has a spot market -> not_applicable True; BTC has perp -> False
    _write_venue_list(root, "hyperliquid", "2026-12-15", [{"symbol": "BTC", "kind": "perp"}, {"symbol": "kPEPE", "kind": "perp"}])
    assert perp_symbols.not_applicable("FOO", today) is True
    assert perp_symbols.not_applicable("BTC", today) is False
    assert perp_symbols.not_applicable("PEPE", today) is False


def test_module_imports_no_network():
    from api.data.attention import perp_symbols
    from pathlib import Path

    src = Path(perp_symbols.__file__).read_text(encoding="utf-8")
    assert network_offenders(src) == []
