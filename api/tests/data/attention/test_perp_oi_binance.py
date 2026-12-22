"""Tests for api.data.attention.perp_oi Binance collector & context stores (WP2 steps 19-21, AC-10, AC-11)."""

from __future__ import annotations

import json
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

import httpx
import pytest

from api.data.attention import registry, source_catalog, store, web_evidence
from api.data.pair_trading import sources
from api.tests.network_guard import deny_network


@pytest.fixture(autouse=True)
def _no_net(monkeypatch):
    deny_network(monkeypatch)


def _approved_binance(tmp_path, monkeypatch):
    rows = json.loads(Path(sources.__file__).with_name("sources.json").read_text(encoding="utf-8"))
    for row in rows.get("sources", []):
        if row.get("id") in ("binance-usdm-activity", "hyperliquid-activity"):
            scope = dict((row.get("approval") or {}).get("scope") or {})
            scope["collect"] = True
            row["approval"] = {
                "status": "approved",
                "date": "2026-12-14",
                "scope": scope,
                "record_ref": "test-approval",
            }
    p = tmp_path / "sources.json"
    p.write_text(json.dumps(rows), encoding="utf-8")
    monkeypatch.setenv("PAIR_TRADING_SOURCES_PATH", str(p))


def _ts(d: date) -> int:
    return int(datetime(d.year, d.month, d.day, 0, 0, tzinfo=timezone.utc).timestamp() * 1000)


def _make_binance_transport(
    *,
    premium: list[dict],
    oi_by_sym: dict[str, list[dict]],
    taker_by_sym: dict[str, list[dict]] | None = None,
    ls_by_sym: dict[str, list[dict]] | None = None,
    seen_limits: list[tuple[str, int]] | None = None,
):
    taker_map = taker_by_sym or {}
    ls_map = ls_by_sym or {}

    def handler(req: httpx.Request) -> httpx.Response:
        path = req.url.path
        sym = req.url.params.get("symbol", "")
        lim = req.url.params.get("limit")
        if path.endswith("/premiumIndex"):
            return httpx.Response(200, json=premium, headers={"content-type": "application/json"})
        if path.endswith("/openInterestHist"):
            if seen_limits is not None and lim is not None:
                seen_limits.append((sym, int(lim)))
            return httpx.Response(200, json=oi_by_sym.get(sym, []), headers={"content-type": "application/json"})
        if path.endswith("/takerlongshortRatio"):
            return httpx.Response(200, json=taker_map.get(sym, []), headers={"content-type": "application/json"})
        if path.endswith("/globalLongShortAccountRatio"):
            return httpx.Response(200, json=ls_map.get(sym, []), headers={"content-type": "application/json"})
        return httpx.Response(404, json={"error": "unknown"})

    return httpx.MockTransport(handler)


def test_yesterday_is_a_live_row_and_older_rows_are_backfilled(isolated_cache, tmp_path, monkeypatch):
    from api.data.attention import perp_oi

    _approved_binance(tmp_path, monkeypatch)
    today = date(2026, 12, 15)
    now = datetime(2026, 12, 15, 7, 30, tzinfo=timezone.utc)
    d1, d2, d3 = date(2026, 12, 14), date(2026, 12, 13), date(2026, 12, 12)
    transport = _make_binance_transport(
        premium=[{"symbol": "BTCUSDT", "lastFundingRate": "0.0001"}],
        oi_by_sym={
            "BTCUSDT": [
                {"symbol": "BTCUSDT", "sumOpenInterest": "100", "sumOpenInterestValue": "9000000", "timestamp": _ts(d1)},
                {"symbol": "BTCUSDT", "sumOpenInterest": "95", "sumOpenInterestValue": "8500000", "timestamp": _ts(d2)},
                {"symbol": "BTCUSDT", "sumOpenInterest": "90", "sumOpenInterestValue": "8000000", "timestamp": _ts(d3)},
            ]
        },
    )
    with httpx.Client(transport=transport) as client:
        res = perp_oi.collect_binance(["BTC"], today, now, client=client, sleep=lambda _: None)

    assert res.written == 3
    assert res.eligible == 1
    ev = web_evidence.read_rows("perp_oi_binance", "BTC")
    assert ev[d1].backfilled is False
    assert ev[d2].backfilled is True
    assert ev[d3].backfilled is True
    assert ev[d1].method == "binance-oi-hist-1d"
    assert ev[d1].collected_at == now


def test_value_is_usd_and_base_oi_is_in_extra_in_coin_units(isolated_cache, tmp_path, monkeypatch):
    from api.data.attention import perp_oi

    _approved_binance(tmp_path, monkeypatch)
    today = date(2026, 12, 15)
    now = datetime(2026, 12, 15, 7, 30, tzinfo=timezone.utc)
    d1 = date(2026, 12, 14)
    transport = _make_binance_transport(
        premium=[{"symbol": "1000PEPEUSDT", "lastFundingRate": "0.0002"}],
        oi_by_sym={
            "1000PEPEUSDT": [
                {"symbol": "1000PEPEUSDT", "sumOpenInterest": "5000000000", "sumOpenInterestValue": "100000000.0", "timestamp": _ts(d1)},
            ]
        },
    )
    with httpx.Client(transport=transport) as client:
        perp_oi.collect_binance(["PEPE"], today, now, client=client, sleep=lambda _: None)

    pts = dict(store.read_points("perp_oi_binance", "PEPE"))
    assert pts[d1] == pytest.approx(100_000_000.0)
    ev = web_evidence.read_rows("perp_oi_binance", "PEPE")[d1]
    assert ev.extra["scale"] == 1000
    assert ev.extra["base_oi"] == pytest.approx(5e12)


def test_first_write_wins_and_a_rerun_writes_nothing(isolated_cache, tmp_path, monkeypatch):
    from api.data.attention import perp_oi

    _approved_binance(tmp_path, monkeypatch)
    today = date(2026, 12, 15)
    now = datetime(2026, 12, 15, 7, 30, tzinfo=timezone.utc)
    d1 = date(2026, 12, 14)
    t1 = _make_binance_transport(
        premium=[{"symbol": "BTCUSDT", "lastFundingRate": "0.0001"}],
        oi_by_sym={"BTCUSDT": [{"symbol": "BTCUSDT", "sumOpenInterest": "100", "sumOpenInterestValue": "9000", "timestamp": _ts(d1)}]},
    )
    t2 = _make_binance_transport(
        premium=[{"symbol": "BTCUSDT", "lastFundingRate": "0.0009"}],
        oi_by_sym={"BTCUSDT": [{"symbol": "BTCUSDT", "sumOpenInterest": "999", "sumOpenInterestValue": "99999", "timestamp": _ts(d1)}]},
    )
    with httpx.Client(transport=t1) as c1:
        r1 = perp_oi.collect_binance(["BTC"], today, now, client=c1, sleep=lambda _: None)
    with httpx.Client(transport=t2) as c2:
        r2 = perp_oi.collect_binance(["BTC"], today, now, client=c2, sleep=lambda _: None)

    assert r1.written == 1
    assert r2.written == 0
    assert dict(store.read_points("perp_oi_binance", "BTC"))[d1] == pytest.approx(9000.0)


def test_first_run_requests_30_days_and_a_later_run_requests_2(isolated_cache, tmp_path, monkeypatch):
    from api.data.attention import perp_oi

    _approved_binance(tmp_path, monkeypatch)
    today = date(2026, 12, 15)
    now = datetime(2026, 12, 15, 7, 30, tzinfo=timezone.utc)
    d1 = date(2026, 12, 14)
    seen: list[tuple[str, int]] = []
    transport = _make_binance_transport(
        premium=[{"symbol": "BTCUSDT", "lastFundingRate": "0.0001"}],
        oi_by_sym={"BTCUSDT": [{"symbol": "BTCUSDT", "sumOpenInterest": "100", "sumOpenInterestValue": "9000", "timestamp": _ts(d1)}]},
        seen_limits=seen,
    )
    with httpx.Client(transport=transport) as client:
        perp_oi.collect_binance(["BTC"], today, now, client=client, sleep=lambda _: None)
        perp_oi.collect_binance(["BTC"], today, now, client=client, sleep=lambda _: None)
    assert seen == [("BTCUSDT", 30), ("BTCUSDT", 2)]


def test_coin_without_a_binance_perp_writes_nothing_and_is_counted_not_applicable(isolated_cache, tmp_path, monkeypatch):
    from api.data.attention import perp_oi

    _approved_binance(tmp_path, monkeypatch)
    today = date(2026, 12, 15)
    now = datetime(2026, 12, 15, 7, 30, tzinfo=timezone.utc)
    transport = _make_binance_transport(
        premium=[{"symbol": "BTCUSDT", "lastFundingRate": "0.0001"}],
        oi_by_sym={},
    )
    with httpx.Client(transport=transport) as client:
        res = perp_oi.collect_binance(["NOPERP"], today, now, client=client, sleep=lambda _: None)
    assert res.eligible == 0
    assert res.written == 0
    assert res.na == 1
    assert store.read_points("perp_oi_binance", "NOPERP") == []


def test_evidence_row_exists_before_the_value(isolated_cache, tmp_path, monkeypatch):
    from api.data.attention import perp_oi

    _approved_binance(tmp_path, monkeypatch)
    today = date(2026, 12, 15)
    now = datetime(2026, 12, 15, 7, 30, tzinfo=timezone.utc)
    d1 = date(2026, 12, 14)
    order: list[str] = []
    orig_write = store.write_series

    def spy_write(series, *args, **kwargs):
        if series.source == "perp_oi_binance":
            ev = web_evidence.read_rows("perp_oi_binance", series.symbol)
            assert d1 in ev, "evidence must exist before value is written"
            order.append("value_after_evidence")
        return orig_write(series, *args, **kwargs)

    monkeypatch.setattr(store, "write_series", spy_write)
    transport = _make_binance_transport(
        premium=[{"symbol": "BTCUSDT", "lastFundingRate": "0.0001"}],
        oi_by_sym={"BTCUSDT": [{"symbol": "BTCUSDT", "sumOpenInterest": "100", "sumOpenInterestValue": "9000", "timestamp": _ts(d1)}]},
    )
    with httpx.Client(transport=transport) as client:
        perp_oi.collect_binance(["BTC"], today, now, client=client, sleep=lambda _: None)
    assert order == ["value_after_evidence"]


def test_point_count_includes_the_binance_oi_seed_days(isolated_cache, tmp_path, monkeypatch):
    from api.data.attention import perp_oi

    _approved_binance(tmp_path, monkeypatch)
    today = date(2026, 12, 15)
    now = datetime(2026, 12, 15, 7, 30, tzinfo=timezone.utc)
    rows = [
        {"symbol": "BTCUSDT", "sumOpenInterest": "100", "sumOpenInterestValue": str(9000 + i), "timestamp": _ts(today - timedelta(days=i))}
        for i in range(1, 6)
    ]
    transport = _make_binance_transport(
        premium=[{"symbol": "BTCUSDT", "lastFundingRate": "0.0001"}],
        oi_by_sym={"BTCUSDT": rows},
    )
    with httpx.Client(transport=transport) as client:
        perp_oi.collect_binance(["BTC"], today, now, client=client, sleep=lambda _: None)

    # A-OI-1 (owner 21-12-26): the backfilled oi-hist seed days are the venue's own daily numbers and count for
    # the gate (5 days); calibration still skips them (test_oi_archive_scoring).
    insufficient = registry.read_series("perp_oi_binance", "BTC", today, min_days=6)
    assert insufficient.state == "insufficient-history"
    assert len(insufficient.points) == 5
    strict = registry.read_series("perp_oi_binance", "BTC", today, min_days=5)
    assert strict.state == "ok"
    assert [d for d, _ in strict.points] == [today - timedelta(days=i) for i in range(5, 0, -1)]


def test_a_never_zero_rule(isolated_cache, tmp_path, monkeypatch):
    from api.data.attention import perp_oi

    _approved_binance(tmp_path, monkeypatch)
    today = date(2026, 12, 15)
    now = datetime(2026, 12, 15, 7, 30, tzinfo=timezone.utc)
    transport = _make_binance_transport(
        premium=[{"symbol": "BTCUSDT", "lastFundingRate": "0.0001"}],
        oi_by_sym={"BTCUSDT": [{"symbol": "BTCUSDT", "sumOpenInterest": "0", "sumOpenInterestValue": "0", "timestamp": _ts(date(2026, 12, 14))}]},
    )
    with httpx.Client(transport=transport) as client:
        res = perp_oi.collect_binance(["BTC"], today, now, client=client, sleep=lambda _: None)
    assert res.written == 0
    assert store.read_points("perp_oi_binance", "BTC") == []


# --- Step 21: Context stores ---


def test_taker_ratio_and_long_short_are_stored_as_closed_day_context(isolated_cache, tmp_path, monkeypatch):
    from api.data.attention import perp_oi

    _approved_binance(tmp_path, monkeypatch)
    today = date(2026, 12, 15)
    now = datetime(2026, 12, 15, 7, 30, tzinfo=timezone.utc)
    d1, d2 = date(2026, 12, 14), date(2026, 12, 13)
    transport = _make_binance_transport(
        premium=[{"symbol": "BTCUSDT", "lastFundingRate": "0.0001"}],
        oi_by_sym={"BTCUSDT": [{"symbol": "BTCUSDT", "sumOpenInterest": "100", "sumOpenInterestValue": "9000", "timestamp": _ts(d1)}]},
        taker_by_sym={"BTCUSDT": [{"buySellRatio": "1.12", "timestamp": _ts(d1)}, {"buySellRatio": "0.95", "timestamp": _ts(d2)}]},
        ls_by_sym={"BTCUSDT": [{"longShortRatio": "1.55", "timestamp": _ts(d1)}]},
    )
    with httpx.Client(transport=transport) as client:
        res = perp_oi.collect_binance(["BTC"], today, now, client=client, sleep=lambda _: None)

    assert dict(store.read_points("taker_ratio_binance", "BTC")) == {d1: pytest.approx(1.12), d2: pytest.approx(0.95)}
    assert dict(store.read_points("long_short_ratio_binance", "BTC")) == {d1: pytest.approx(1.55)}
    ev_taker = web_evidence.read_rows("taker_ratio_binance", "BTC")
    assert ev_taker[d1].backfilled is False
    assert ev_taker[d2].backfilled is True
    assert res.context >= 3


def test_funding_binance_is_rolling_signed_with_window_end(isolated_cache, tmp_path, monkeypatch):
    from api.data.attention import perp_oi

    _approved_binance(tmp_path, monkeypatch)
    today = date(2026, 12, 15)
    now = datetime(2026, 12, 15, 7, 30, tzinfo=timezone.utc)
    yesterday = date(2026, 12, 14)
    transport = _make_binance_transport(
        premium=[{"symbol": "BTCUSDT", "lastFundingRate": "-0.00025"}],
        oi_by_sym={},
    )
    with httpx.Client(transport=transport) as client:
        perp_oi.collect_binance(["BTC"], today, now, client=client, sleep=lambda _: None)

    pts = dict(store.read_points("funding_binance", "BTC"))
    assert pts[yesterday] == pytest.approx(-0.00025)
    ev = web_evidence.read_rows("funding_binance", "BTC")[yesterday]
    assert ev.extra["window_end_utc"] == now.isoformat()


def test_context_stores_are_in_evidence_required_and_not_in_any_v3_read():
    ctx = {"funding_binance", "taker_ratio_binance", "long_short_ratio_binance", "funding_hyperliquid", "hl_volume_ctx"}
    all_ctx = {s for stores in source_catalog.CONTEXT_STORES.values() for s in stores}
    for name in ctx:
        assert name in registry.EVIDENCE_REQUIRED
        assert name in all_ctx
    v3_stores = {s for entry in source_catalog.CATALOG if entry.in_v3 for s in entry.stores}
    assert ctx.isdisjoint(v3_stores)


def test_gap_after_missed_days_requests_gap_limit_and_refills_as_backfilled(isolated_cache, tmp_path, monkeypatch):
    from api.data.attention import perp_oi

    _approved_binance(tmp_path, monkeypatch)
    # Seed day 2026-12-09 (6 days before 2026-12-15 -> gap=6 -> limit=7)
    d_old = date(2026, 12, 9)
    now_old = datetime(2026, 12, 10, 7, 30, tzinfo=timezone.utc)
    web_evidence.commit_point("perp_oi_binance", "BTC", d_old, 8000.0, now=now_old, method="binance-oi-hist-1d", positive=True)

    today = date(2026, 12, 15)
    now = datetime(2026, 12, 15, 7, 30, tzinfo=timezone.utc)
    seen: list[tuple[str, int]] = []
    rows = [
        {"symbol": "BTCUSDT", "sumOpenInterest": "100", "sumOpenInterestValue": str(9000 + i), "timestamp": _ts(today - timedelta(days=i))}
        for i in range(1, 6)
    ]
    transport = _make_binance_transport(
        premium=[{"symbol": "BTCUSDT", "lastFundingRate": "0.0001"}],
        oi_by_sym={"BTCUSDT": rows},
        seen_limits=seen,
    )
    with httpx.Client(transport=transport) as client:
        res = perp_oi.collect_binance(["BTC"], today, now, client=client, sleep=lambda _: None)

    assert seen == [("BTCUSDT", 7)]
    assert res.written == 5
    ev = web_evidence.read_rows("perp_oi_binance", "BTC")
    assert ev[date(2026, 12, 14)].backfilled is False
    assert ev[date(2026, 12, 12)].backfilled is True
