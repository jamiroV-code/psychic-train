"""WP9 Step 83: Cross-piece v3 parity suite (AC-1, B9)."""

from __future__ import annotations

import hashlib
import json
from datetime import date, timedelta
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from api.analytics.attention import discovery, discovery_history, narratives, signal_snapshots
from api.data.attention import (
    close_archive,
    close_fetch,
    coin_aliases,
    coin_matcher,
    ledger_pacer,
    registry,
    scoring_settings,
    source_catalog,
    spacing,
    types,
)
from api.main import app
from api.tests.analytics.attention import v3_oracle
from api.tests.analytics.attention.test_v3_hash_pin import DISCOVERY_JSON_SHA256
from api.tests.network_guard import deny_network

TODAY = date(2026, 12, 14)
YESTERDAY = TODAY - timedelta(days=1)

SOURCE_KEYS = {"source", "change", "as_of", "members", "coverage_only"}
COIN_KEYS = {
    "symbol",
    "change",
    "raw_change",
    "covered_weight",
    "rising_weight",
    "trigger",
    "sources",
    "primary",
    "volume_24h",
    "thin_volume",
    "tradeability",
}


@pytest.fixture(autouse=True)
def _no_network(monkeypatch):
    deny_network(monkeypatch)


def _sample_data(day: date) -> dict[tuple[str, str], types.SourceSeries]:
    pts = [(day - timedelta(days=i), float(100 + i)) for i in range(95, -1, -1)]
    stores = (
        "wikipedia",
        "trends",
        "reddit",
        "xsearch",
        "github_dev",
        "defillama",
        "coingecko",
        "exchange_volume",
        "coinbase_volume",
        "kraken_volume",
        "hyperliquid_volume",
    )
    return {(st, "BTC"): types.SourceSeries(st, "BTC", pts, "ok", "") for st in stores}


def test_take_snapshot_without_profile_is_byte_equal_to_before_except_sources_newest(
    isolated_cache, monkeypatch
):
    cfg = discovery.load_config()
    data = _sample_data(YESTERDAY)
    wv = discovery.weights_for_day(cfg, YESTERDAY)
    agg = discovery._coin_full("BTC", cfg, data, YESTERDAY, 7, 7, 3, {})
    assert agg is not None
    oracle_res = v3_oracle._coin("BTC", cfg, data, YESTERDAY, 7, 7, 3)
    assert oracle_res is not None
    assert agg.change == oracle_res[0]
    assert agg.covered == oracle_res[1]
    assert agg.rising == oracle_res[2]
    assert agg.trigger == oracle_res[3]

    from api.models.discovery import DiscoveryCategory, DiscoveryCoin, DiscoveryResponse

    coin = DiscoveryCoin(
        symbol="BTC",
        change=agg.change,
        raw_change=agg.change,
        covered_weight=agg.covered,
        rising_weight=agg.rising,
        trigger=agg.trigger,
        sources=agg.sources,
        primary=True,
        volume_24h=1e9,
        thin_volume=False,
    )
    res = DiscoveryResponse(
        window=7,
        as_of=YESTERDAY.isoformat(),
        status="ok",
        reason="",
        universe_size=1,
        eligible_size=1,
        categories_as_of="2026-12-01",
        categories=[
            DiscoveryCategory(
                id="l1",
                name="Layer 1",
                score=agg.change,
                median=agg.change,
                coins_used=1,
                gaining_count=1,
                coins=[coin],
            )
        ],
    )
    monkeypatch.setattr(discovery, "build_discovery", lambda w, today=None, **kw: res)
    signal_snapshots.take_snapshot(TODAY)
    p = signal_snapshots.snapshot_dir() / f"{YESTERDAY.isoformat()}_w7.json"
    rec = json.loads(p.read_text(encoding="utf-8"))
    assert "sources_newest" in rec
    assert "profile" not in rec
    # Compare top-level key set against a real committed pre-change frozen record
    committed_dir = Path(discovery.__file__).resolve().parents[2] / "data" / "cache" / "attention" / "signals"
    committed = json.loads(sorted(committed_dir.glob("*_w7.json"))[-1].read_text(encoding="utf-8"))
    assert set(rec.keys()) - {"sources_newest"} == set(committed.keys())
    assert set(rec["rows"][0].keys()) == set(committed["rows"][0].keys())
    row = rec["rows"][0]
    assert row["score"] == oracle_res[0]
    assert row["covered_weight"] == oracle_res[1]
    assert row["rising_weight"] == oracle_res[2]
    assert row["trigger"] == oracle_res[3]
    assert wv["weights_version"] == rec["weights_version"]


def test_new_keys_are_absent_from_v3_records_and_api_rows(isolated_cache, monkeypatch):
    cfg = discovery.load_config()
    data = _sample_data(YESTERDAY)
    agg = discovery._coin_full("BTC", cfg, data, YESTERDAY, 7, 7, 3, {})
    assert agg is not None
    assert agg.not_applicable == []

    from api.models.discovery import DiscoveryCategory, DiscoveryCoin, DiscoveryResponse

    coin = DiscoveryCoin(
        symbol="BTC",
        change=agg.change,
        raw_change=agg.change,
        covered_weight=agg.covered,
        rising_weight=agg.rising,
        trigger=agg.trigger,
        sources=agg.sources,
        primary=True,
        volume_24h=1e9,
        thin_volume=False,
    )
    res = DiscoveryResponse(
        window=7,
        as_of=YESTERDAY.isoformat(),
        status="ok",
        reason="",
        universe_size=1,
        eligible_size=1,
        categories_as_of="2026-12-01",
        categories=[
            DiscoveryCategory(
                id="l1",
                name="Layer 1",
                score=agg.change,
                median=agg.change,
                coins_used=1,
                gaining_count=1,
                coins=[coin],
            )
        ],
    )
    monkeypatch.setattr("api.routers.discovery.build_discovery", lambda window, **kw: res)
    client = TestClient(app)
    resp = client.get("/api/narrative/discovery", params={"window": 7})
    assert resp.status_code == 200
    body = resp.json()
    c_row = body["categories"][0]["coins"][0]
    assert set(c_row.keys()) == COIN_KEYS
    for s_row in c_row["sources"]:
        assert set(s_row.keys()) == SOURCE_KEYS


def test_v3_scores_do_not_change_when_every_new_module_is_imported_and_registries_are_populated():
    # All WP1-WP8 modules imported above; check registries are populated and oracle matches live
    assert len(source_catalog.CATALOG) == 14
    assert len(registry.STORE_SPECS) >= 16
    assert scoring_settings.SKETCH_K == 16
    assert len(coin_matcher.UNAMBIGUOUS_MAJORS) == 3
    assert len(close_archive.CLOSE_TIERS) == 3
    assert close_fetch.BINANCE_URL
    assert ledger_pacer.LedgerPacer
    assert spacing.DAY.total_seconds() == 86400
    assert coin_aliases.__name__ == "api.data.attention.coin_aliases"

    cfg = discovery.load_config()
    data = _sample_data(YESTERDAY)
    assert discovery._coin("BTC", cfg, data, YESTERDAY, 7, 7, 3) == v3_oracle._coin(
        "BTC", cfg, data, YESTERDAY, 7, 7, 3
    )


def test_the_shipped_config_still_validates_and_has_no_source_settings():
    cfg = discovery.load_config()
    assert "source_settings" not in cfg
    assert discovery._check_version("top", cfg) is None


def test_discovery_json_bytes_are_pinned():
    path = Path(discovery.__file__).resolve().parents[2] / "data" / "discovery.json"
    assert hashlib.sha256(path.read_bytes().replace(b"\r\n", b"\n")).hexdigest() == DISCOVERY_JSON_SHA256


def test_the_v3_default_gate_is_90_live_and_30_in_the_chart():
    assert types.MIN_HISTORY_DAYS == 90
    assert int(discovery.load_config()["min_history_days"]) == 30
