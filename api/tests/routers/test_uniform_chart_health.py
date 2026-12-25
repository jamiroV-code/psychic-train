"""Phase 3 tests for uniform additive `chart_health` across all 9 page domains + DAG overlay."""
from __future__ import annotations

from datetime import date, datetime, timedelta, timezone

import numpy as np
import pandas as pd
import pytest
from fastapi.testclient import TestClient

from api.analytics.cointegration import pairs_response
from api.analytics.regime import components as comp, leg_boundary, liquidity_composite
from api.data import (
    cache,
    ccxt_adapter,
    defillama_adapter,
    equities_store,
    etf_flows_adapter,
    fred_adapter,
    htf_store,
    liqtide_adapter,
    lse_adapter,
    refresh_worker,
)
from api.data.freshness_supervisor import FreshnessSupervisor
from api.data.supervisor_store import SupervisorStore, iso_z
from api.main import app
from api.tests import equities_fixtures as eq_fx
from api.tests.analytics.attention.conftest import TODAY as ATT_TODAY, make_layout, put, put_refs, write_configs
from api.tests.analytics.attention.test_discovery import gain, world as discovery_world
from api.tests.pairs_fixtures import seed_small_universe


def _assert_chart_health(obj: dict) -> None:
    assert isinstance(obj, dict)
    assert obj["state"] in ("current", "warning", "unavailable")
    assert isinstance(obj["reasons"], list)
    for k in ("source", "as_of", "fetched_at", "reason", "upstream_dataset", "next_attempt_utc"):
        assert k in obj


def test_all_nine_domains_expose_uniform_chart_health_non_blocking(isolated_cache, tmp_path, monkeypatch):
    now = pd.Timestamp("2026-10-15T12:00:00Z")
    monkeypatch.setattr(ccxt_adapter, "_now", lambda: now)
    monkeypatch.setattr(lse_adapter, "_now", lambda: now)

    # Seed OHLCV for BTC, ETH, HYPE
    days = pd.date_range("2025-01-01", "2026-10-15", freq="D", tz="UTC")
    closes = np.linspace(100.0, 200.0, len(days))
    frame = pd.DataFrame({
        "timestamp": days,
        "open": closes,
        "high": closes + 1.0,
        "low": closes - 1.0,
        "close": closes,
        "volume": np.full(len(days), 1000.0),
        "source": "fixture",
    })
    for sym in ("BTC", "ETH", "HYPE", "SOL"):
        for tf in ("15m", "1h", "4h", "1d"):
            cache.write_ohlcv(sym, tf, frame, fetched_at=now)
        cache.write_ohlcv(sym, "1w", frame.iloc[::7].copy(), fetched_at=now)

    from api.data import watchlist as watchlist_store
    monkeypatch.setattr(watchlist_store, "DEFAULT_WATCHLIST_PATH", tmp_path / "watchlist.json")
    watchlist_store.add_coin("BTC")
    watchlist_store.add_coin("SOL")

    # Seed Equities
    monkeypatch.setenv("SCREENER_EQUITIES_PATH", str(tmp_path / "equities.json"))
    equities_store.add_ticker("AAPL")
    eq_fx.seed("AAPL", date(2026, 10, 15), 120)

    # Seed Regime (cached FRED + DefiLlama + LiqTide archive)
    for sid in (fred_adapter.WALCL, fred_adapter.TGA_WEDNESDAY, fred_adapter.RRP, fred_adapter.BROAD_DOLLAR):
        cache.write_liquidity_series(sid, pd.DataFrame({
            "date": pd.date_range("2026-06-01", "2026-10-14", freq="D"),
            "value": np.linspace(100.0, 120.0, 136),
        }))
    cache.write_liquidity_series(defillama_adapter.SERIES_ID, pd.DataFrame({
        "date": pd.date_range("2026-06-01", "2026-10-14", freq="D"),
        "value": np.linspace(2e11, 2.1e11, 136),
    }))
    cache.write_liqtide_payload("2026-10-14", pd.DataFrame({
        "date": ["2026-10-14"], "tide_value": [50.0], "tide_label": ["neutral"],
    }))

    # Seed Narrative
    for d in ("2026-10-13", "2026-10-14"):
        cache.write_narrative_point("coingecko-narrative", "ai", d, 3.0)
        cache.write_narrative_point("coingecko-narrative", "rwa", d, 1.0)

    # Seed Onchain
    cache.merge_onchain_series(
        "growthepie", "ethereum", "active_addresses",
        [(d.strftime("%Y-%m-%d"), 1000.0 + i) for i, d in enumerate(pd.date_range("2026-01-01", "2026-10-14", freq="D"))],
        today="2026-10-15", now_utc="2026-10-15T10:00:00Z",
    )

    # Seed Pairs
    seed_small_universe(tmp_path, monkeypatch)
    pairs_response.compute_and_persist()

    # Seed Discovery & Attention
    from api.analytics.attention import score as score_mod, universe as universe_mod
    from api.data.attention import registry as att_reg
    from api.routers import attention as att_router, discovery as disc_router
    probe, w_path, u_path = write_configs(tmp_path)
    monkeypatch.setattr(att_reg, "PROBE_RECORDS_PATH", probe)
    monkeypatch.setattr(score_mod, "WEIGHTS_PATH", w_path)
    monkeypatch.setattr(universe_mod, "UNIVERSE_PATH", u_path)
    monkeypatch.setattr(att_router, "utc_today", lambda: ATT_TODAY)
    monkeypatch.setattr(disc_router, "utc_today", lambda: ATT_TODAY)
    monkeypatch.setattr(att_router, "read_layout", lambda _sec: make_layout({"main": ["Z"], "alpha": ["A1", "A2"]}))
    put_refs()
    discovery_world(tmp_path, monkeypatch, {"A": 5e7, "B": 5e7}, cats={"ai": ["A", "B"]})
    gain("A")
    gain("B", factor=3.0)

    # Prove FRED & DefiLlama do NOT fetch on GET when supervisor is running
    monkeypatch.setattr(refresh_worker, "is_running", lambda: True)
    monkeypatch.setattr(fred_adapter, "_fetch_csv_with_backoff", lambda *a, **k: pytest.fail("FRED network call on GET"))
    monkeypatch.setattr(defillama_adapter, "_fetch_with_backoff", lambda *a, **k: pytest.fail("DefiLlama network call on GET"))
    monkeypatch.setattr(liqtide_adapter, "fetch_latest", lambda *a, **k: pytest.fail("LiqTide network call on GET"))
    # Farside is asked at most once per UTC day, also on a GET, so it is stubbed instead of forbidden.
    monkeypatch.setattr(etf_flows_adapter, "fetch_btc_spot_flows", lambda *a, **k: etf_flows_adapter.EtfFlowsResult(
        pd.DataFrame(columns=etf_flows_adapter.COLUMNS), "unavailable", "stubbed: no network in tests"))

    # Seed supervisor DAG failure overlay for regime_composite -> verifies AC11 propagation
    store = SupervisorStore()
    now_dt = datetime(2026, 10, 15, 12, 0, tzinfo=timezone.utc)
    next_att = iso_z(now_dt + timedelta(minutes=15))
    store.upsert_dataset_state(
        dataset_id="regime_composite",
        domain="regime",
        recovery_mode="derived",
        status="warning",
        reason="rate_limited",
        upstream_dataset_id="fred_liquidity",
        next_attempt_utc=next_att,
        now_utc=now_dt,
    )

    client = TestClient(app)

    # 1. Screener
    scr = client.get("/api/screener/board?timeframe=4h")
    assert scr.status_code == 200
    _assert_chart_health(scr.json()["coins"][0]["chart"]["health"])
    spag = client.get("/api/screener/spaghetti?timeframe=4h")
    assert spag.status_code == 200
    _assert_chart_health(spag.json()["series"][0]["health"])
    _assert_chart_health(spag.json()["references"][0]["health"])

    # 2. Equities
    eq = client.get("/api/equities/board?timeframe=1d")
    assert eq.status_code == 200
    _assert_chart_health(eq.json()["coins"][0]["chart"]["health"])

    # 3. Regime (BTC legs + Components with DAG overlay)
    legs = client.get("/api/regime/btc-legs")
    assert legs.status_code == 200
    _assert_chart_health(legs.json()["chart_health"])

    comps = client.get("/api/regime/components")
    assert comps.status_code == 200
    comps_json = comps.json()
    _assert_chart_health(comps_json["chart_health"])
    assert comps_json["chart_health"]["upstream_dataset"] == "fred_liquidity"
    assert comps_json["chart_health"]["next_attempt_utc"] == next_att
    assert comps_json["chart_health"]["state"] == "warning"
    _assert_chart_health(comps_json["components"][0]["chart_health"])

    # 4. Bitcoin Context (unavailable when unseeded, never silent current)
    btc_ctx = client.get("/api/bitcoin-context")
    assert btc_ctx.status_code == 200
    _assert_chart_health(btc_ctx.json()["chart_health"])
    assert btc_ctx.json()["chart_health"]["state"] == "unavailable"

    # 5. Narrative
    nh = client.get("/api/narrative/history")
    assert nh.status_code == 200
    _assert_chart_health(nh.json()["chart_health"])
    _assert_chart_health(nh.json()["categories"][0]["series"][0]["chart_health"])
    ms = client.get("/api/narrative/mindshare")
    assert ms.status_code == 200
    _assert_chart_health(ms.json()["chart_health"])

    # 6. Attention & Discovery (no collision with DiscoverySourceRow.health)
    att = client.get("/api/narrative/baskets/attention")
    assert att.status_code == 200
    _assert_chart_health(att.json()["chart_health"])
    _assert_chart_health(att.json()["baskets"][0]["chart_health"])
    disc = client.get("/api/narrative/discovery")
    assert disc.status_code == 200
    _assert_chart_health(disc.json()["chart_health"])
    srcs = client.get("/api/narrative/sources")
    assert srcs.status_code == 200
    _assert_chart_health(srcs.json()["chart_health"])
    _assert_chart_health(srcs.json()["sources"][0]["chart_health"])
    dhist = client.get("/api/narrative/discovery/history?symbol=A&window=30")
    assert dhist.status_code == 200
    _assert_chart_health(dhist.json()["chart_health"])

    # 7. Pairs
    prs = client.get("/api/pairs")
    assert prs.status_code == 200
    _assert_chart_health(prs.json()["chart_health"])
    if prs.json()["pairs"]:
        a, b = prs.json()["pairs"][0]["coin_a"], prs.json()["pairs"][0]["coin_b"]
        pdet = client.get(f"/api/pairs/{a}/{b}")
        assert pdet.status_code == 200
        _assert_chart_health(pdet.json()["chart_health"])

    # 8. Onchain
    onc = client.get("/api/onchain/growth?metric=active_addresses")
    assert onc.status_code == 200
    _assert_chart_health(onc.json()["chart_health"])
    _assert_chart_health(onc.json()["chains"][0]["chart_health"])

    # 9. Perp (extra="forbid" preserved)
    prp = client.get("/api/perp/series?symbol=BTC&start=2026-10-10&end=2026-10-14")
    assert prp.status_code == 200
    _assert_chart_health(prp.json()["chart_health"])
    _assert_chart_health(prp.json()["series"][0]["chart_health"])

    # 10. Direction
    dir_resp = client.get("/api/direction")
    assert dir_resp.status_code == 200
    _assert_chart_health(dir_resp.json()["chart_health"])
