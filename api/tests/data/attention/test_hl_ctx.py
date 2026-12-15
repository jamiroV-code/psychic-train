"""Tests for Hyperliquid metaAndAssetCtxs collector and rolling_points read-back (WP3 steps 22-24, AC-4, AC-11)."""

from __future__ import annotations

import json
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

import httpx
import pytest

from api.data import cache
from api.data.attention import registry, source_halt, store, web_evidence
from api.data.pair_trading import budget, sources
from api.tests.network_guard import deny_network


@pytest.fixture(autouse=True)
def _no_net(monkeypatch):
    deny_network(monkeypatch)


def _approved_hl(tmp_path, monkeypatch, *, approve: bool = True):
    rows = json.loads(Path(sources.__file__).with_name("sources.json").read_text(encoding="utf-8"))
    for row in rows.get("sources", []):
        if row.get("id") == "hyperliquid-activity":
            scope = dict((row.get("approval") or {}).get("scope") or {})
            scope["collect"] = bool(approve)
            if approve:
                row["approval"] = {
                    "status": "approved",
                    "date": "2026-12-14",
                    "scope": scope,
                    "record_ref": "test-approval",
                }
            else:
                row["approval"] = {"status": "pending", "date": None, "scope": scope, "record_ref": None}
    p = tmp_path / "sources.json"
    p.write_text(json.dumps(rows), encoding="utf-8")
    monkeypatch.setenv("PAIR_TRADING_SOURCES_PATH", str(p))


def _sample_payload():
    meta = {
        "universe": [
            {"name": "BTC", "szDecimals": 5},
            {"name": "kPEPE", "szDecimals": 0},
            {"name": "xyz:HIP3COIN", "szDecimals": 2},
            {"name": "OLD", "szDecimals": 2, "isDelisted": True},
            {"name": "BAD", "szDecimals": 2},
        ]
    }
    ctxs = [
        {"openInterest": "1000.0", "oraclePx": "95000.0", "funding": "-0.00015", "dayNtlVlm": "500000000.0"},
        {"openInterest": "2500000.0", "oraclePx": "0.02", "funding": "0.0002", "dayNtlVlm": "12000000.0"},
        {"openInterest": "500.0", "oraclePx": "10.0", "funding": "0.0001", "dayNtlVlm": "100000.0"},
        {"openInterest": "100.0", "oraclePx": "1.0", "funding": "0.0001", "dayNtlVlm": "1000.0"},
        {"openInterest": "NaN", "oraclePx": "1.0", "funding": "0.0", "dayNtlVlm": "10.0"},
    ]
    return [meta, ctxs]


# --- Parse tests ---


def test_parse_universe_and_ctxs_zip():
    from api.data.attention import perp_fetch

    parsed = perp_fetch.parse_hl_meta_and_ctxs(_sample_payload())
    assert parsed is not None
    assert "BTC" in parsed
    assert "kPEPE" in parsed
    assert parsed["BTC"].open_interest == pytest.approx(1000.0)
    assert parsed["BTC"].oracle_px == pytest.approx(95000.0)
    assert parsed["BTC"].funding == pytest.approx(-0.00015)
    assert parsed["BTC"].day_ntl_vlm == pytest.approx(500_000_000.0)


def test_hip3_and_delisted_names_are_dropped():
    from api.data.attention import perp_fetch

    parsed = perp_fetch.parse_hl_meta_and_ctxs(_sample_payload())
    assert parsed is not None
    assert "xyz:HIP3COIN" not in parsed
    assert "OLD" not in parsed


def test_usd_oi_is_open_interest_times_oracle_px(isolated_cache, tmp_path, monkeypatch):
    from api.data.attention import perp_oi

    _approved_hl(tmp_path, monkeypatch)
    today = date(2026, 12, 15)
    now = datetime(2026, 12, 15, 7, 30, tzinfo=timezone.utc)
    transport = httpx.MockTransport(lambda req: httpx.Response(200, json=_sample_payload(), headers={"content-type": "application/json"}))
    with httpx.Client(transport=transport) as client:
        perp_oi.collect_hyperliquid(["BTC"], today, now, client=client, sleep=lambda _: None)

    pts = dict(store.read_points("perp_oi_hyperliquid", "BTC"))
    assert pts[date(2026, 12, 14)] == pytest.approx(1000.0 * 95000.0)


def test_base_oi_is_open_interest_times_scale(isolated_cache, tmp_path, monkeypatch):
    from api.data.attention import perp_oi

    _approved_hl(tmp_path, monkeypatch)
    today = date(2026, 12, 15)
    now = datetime(2026, 12, 15, 7, 30, tzinfo=timezone.utc)
    transport = httpx.MockTransport(lambda req: httpx.Response(200, json=_sample_payload(), headers={"content-type": "application/json"}))
    with httpx.Client(transport=transport) as client:
        perp_oi.collect_hyperliquid(["PEPE"], today, now, client=client, sleep=lambda _: None)

    ev = web_evidence.read_rows("perp_oi_hyperliquid", "PEPE")[date(2026, 12, 14)]
    assert ev.extra["scale"] == 1000
    assert ev.extra["base_oi"] == pytest.approx(2_500_000.0 * 1000)


def test_missing_or_non_finite_fields_skip_the_coin():
    from api.data.attention import perp_fetch

    parsed = perp_fetch.parse_hl_meta_and_ctxs(_sample_payload())
    assert parsed is not None
    assert "BAD" not in parsed


# --- Fetch tests ---


def test_one_post_per_run_through_the_pacer_key_api_hyperliquid_weight_20(isolated_cache, tmp_path, monkeypatch):
    from api.data.attention import perp_fetch

    _approved_hl(tmp_path, monkeypatch)
    reqs = []

    def handler(req: httpx.Request) -> httpx.Response:
        reqs.append((req.method, str(req.url), json.loads(req.content.decode("utf-8"))))
        return httpx.Response(200, json=_sample_payload(), headers={"content-type": "application/json"})

    transport = httpx.MockTransport(handler)
    with httpx.Client(transport=transport) as client:
        out = perp_fetch.fetch_hl_ctx(client=client, sleep=lambda _: None)

    assert out is not None
    assert len(reqs) == 1
    assert reqs[0][0] == "POST"
    assert reqs[0][2] == {"type": "metaAndAssetCtxs"}
    assert budget.usage("api.hyperliquid.xyz")["used"] == 20


def test_429_stops_and_writes_the_halt_marker(isolated_cache, tmp_path, monkeypatch):
    from api.data.attention import perp_fetch

    _approved_hl(tmp_path, monkeypatch)
    now = datetime(2026, 12, 15, 7, 30, tzinfo=timezone.utc)
    calls = []
    transport = httpx.MockTransport(lambda req: (calls.append(req.url), httpx.Response(429, text="rate limited"))[1])
    with httpx.Client(transport=transport) as client:
        with pytest.raises(perp_fetch.SourceStopped) as ei:
            perp_fetch.fetch_hl_ctx(client=client, sleep=lambda _: None, now=now)
    assert ei.value.reason == "http-429"
    assert len(calls) == 1
    halted, reason = source_halt.is_halted("perp_oi", now=now)
    assert halted is True
    assert reason == "http-429"


def test_wrong_shape_counts_as_failure(isolated_cache, tmp_path, monkeypatch):
    from api.data.attention import perp_fetch

    _approved_hl(tmp_path, monkeypatch)
    transport = httpx.MockTransport(lambda req: httpx.Response(200, json={"unexpected": True}, headers={"content-type": "application/json"}))
    with httpx.Client(transport=transport) as client:
        assert perp_fetch.fetch_hl_ctx(client=client, sleep=lambda _: None) is None


# --- Commit tests ---


def test_rolling_value_carries_window_end_utc_and_is_keyed_yesterday(isolated_cache, tmp_path, monkeypatch):
    from api.data.attention import perp_oi

    _approved_hl(tmp_path, monkeypatch)
    today = date(2026, 12, 15)
    now = datetime(2026, 12, 15, 7, 30, tzinfo=timezone.utc)
    transport = httpx.MockTransport(lambda req: httpx.Response(200, json=_sample_payload(), headers={"content-type": "application/json"}))
    with httpx.Client(transport=transport) as client:
        perp_oi.collect_hyperliquid(["BTC"], today, now, client=client, sleep=lambda _: None)

    ev = web_evidence.read_rows("perp_oi_hyperliquid", "BTC")[date(2026, 12, 14)]
    assert ev.extra["window_end_utc"] == now.isoformat()


def test_a_second_run_the_same_day_writes_nothing(isolated_cache, tmp_path, monkeypatch):
    from api.data.attention import perp_oi

    _approved_hl(tmp_path, monkeypatch)
    today = date(2026, 12, 15)
    now1 = datetime(2026, 12, 15, 7, 30, tzinfo=timezone.utc)
    now2 = datetime(2026, 12, 15, 9, 30, tzinfo=timezone.utc)
    transport = httpx.MockTransport(lambda req: httpx.Response(200, json=_sample_payload(), headers={"content-type": "application/json"}))
    with httpx.Client(transport=transport) as client:
        r1 = perp_oi.collect_hyperliquid(["BTC"], today, now1, client=client, sleep=lambda _: None)
        r2 = perp_oi.collect_hyperliquid(["BTC"], today, now2, client=client, sleep=lambda _: None)

    assert r1.written == 1
    assert r2.written == 0
    ev = web_evidence.read_rows("perp_oi_hyperliquid", "BTC")[date(2026, 12, 14)]
    assert ev.extra["window_end_utc"] == now1.isoformat()


def test_hl_volume_ctx_and_funding_hyperliquid_are_written_from_the_same_call(isolated_cache, tmp_path, monkeypatch):
    from api.data.attention import perp_oi

    _approved_hl(tmp_path, monkeypatch)
    today = date(2026, 12, 15)
    now = datetime(2026, 12, 15, 7, 30, tzinfo=timezone.utc)
    posts = []

    def handler(req: httpx.Request) -> httpx.Response:
        posts.append(req.method)
        return httpx.Response(200, json=_sample_payload(), headers={"content-type": "application/json"})

    transport = httpx.MockTransport(handler)
    with httpx.Client(transport=transport) as client:
        res = perp_oi.collect_hyperliquid(["BTC", "PEPE"], today, now, client=client, sleep=lambda _: None)

    assert posts == ["POST"]
    assert res.written == 2
    assert res.context == 4  # funding + volume for BTC and PEPE
    assert dict(store.read_points("funding_hyperliquid", "BTC"))[date(2026, 12, 14)] == pytest.approx(-0.00015)
    assert dict(store.read_points("hl_volume_ctx", "BTC"))[date(2026, 12, 14)] == pytest.approx(500_000_000.0)


def test_hyperliquid_volume_store_is_not_written(isolated_cache, tmp_path, monkeypatch):
    from api.data.attention import perp_oi

    _approved_hl(tmp_path, monkeypatch)
    today = date(2026, 12, 15)
    now = datetime(2026, 12, 15, 7, 30, tzinfo=timezone.utc)
    transport = httpx.MockTransport(lambda req: httpx.Response(200, json=_sample_payload(), headers={"content-type": "application/json"}))
    with httpx.Client(transport=transport) as client:
        perp_oi.collect_hyperliquid(["BTC"], today, now, client=client, sleep=lambda _: None)

    assert store.read_points("hyperliquid_volume", "BTC") == []


# --- Step 24: Rolling read-back through real reader ---


def test_perp_oi_hyperliquid_reads_through_registry_rolling_points(isolated_cache, tmp_path, monkeypatch):
    from api.data.attention import perp_oi

    _approved_hl(tmp_path, monkeypatch)
    start_day = date(2026, 11, 1)
    current_ts = [datetime(2026, 11, 1, 7, 30, tzinfo=timezone.utc).timestamp()]
    monkeypatch.setattr("api.data.pair_trading.budget.time.time", lambda: current_ts[0])

    for i in range(30):
        day = start_day + timedelta(days=i)
        now = datetime(day.year, day.month, day.day, 7, 30, tzinfo=timezone.utc)
        current_ts[0] = now.timestamp()
        payload = [
            {"universe": [{"name": "BTC", "szDecimals": 5}]},
            [{"openInterest": str(1000 + i), "oraclePx": "90000.0", "funding": "0.0001", "dayNtlVlm": "1000000.0"}],
        ]
        transport = httpx.MockTransport(lambda req, p=payload: httpx.Response(200, json=p, headers={"content-type": "application/json"}))
        with httpx.Client(transport=transport) as client:
            perp_oi.collect_hyperliquid(["BTC"], day, now, client=client, sleep=lambda _: None)

    read_today = start_day + timedelta(days=30)
    pts = registry.rolling_points("perp_oi_hyperliquid", "BTC", read_today)
    assert len(pts) == 30

    # A run 3 hours late on day 30 (27h spacing) triggers the P0 spacing outcome (latest segment resets or skips)
    late_day = start_day + timedelta(days=30)
    late_now = datetime(late_day.year, late_day.month, late_day.day, 10, 30, tzinfo=timezone.utc)
    current_ts[0] = late_now.timestamp()
    payload_late = [
        {"universe": [{"name": "BTC", "szDecimals": 5}]},
        [{"openInterest": "2000", "oraclePx": "90000.0", "funding": "0.0001", "dayNtlVlm": "1000000.0"}],
    ]
    transport_late = httpx.MockTransport(lambda req: httpx.Response(200, json=payload_late, headers={"content-type": "application/json"}))
    with httpx.Client(transport=transport_late) as client:
        perp_oi.collect_hyperliquid(["BTC"], late_day, late_now, client=client, sleep=lambda _: None)

    pts_after_late = registry.rolling_points("perp_oi_hyperliquid", "BTC", late_day + timedelta(days=1))
    assert len(pts_after_late) != 31  # 27h gap is not counted as a contiguous 24h point

    # Missing window_end_utc in evidence raises ValueError
    ev_path = web_evidence.evidence_path("perp_oi_hyperliquid", "BTC")
    doc = json.loads(ev_path.read_text(encoding="utf-8"))
    doc["rows"][0]["extra"].pop("window_end_utc", None)
    cache._atomic_write_json(doc, ev_path)
    with pytest.raises(ValueError, match="window_end_utc"):
        registry.rolling_points("perp_oi_hyperliquid", "BTC", late_day + timedelta(days=1))
