"""`/collection` (Phase 02 Steps G1-G3): store, ledger and heartbeat reads only."""
from __future__ import annotations

from datetime import datetime, timedelta, timezone

import pytest
from fastapi.testclient import TestClient

from api.data.pair_trading import bar_store, budget, collector_heartbeat, sources
from api.main import app
from api.tests.pair_trading.fixtures.bars.helpers import APPROVED, bars, install

client = TestClient(app)
NOW = datetime.now(timezone.utc).replace(second=0, microsecond=0)
DAY = (NOW - timedelta(days=1)).replace(hour=0, minute=0)


@pytest.fixture(autouse=True)
def _setup(tmp_path, monkeypatch, isolated_cache):
    global NOW, DAY                                   # per test: /collection reads the real clock
    NOW = datetime.now(timezone.utc).replace(second=0, microsecond=0)
    DAY = (NOW - timedelta(days=1)).replace(hour=0, minute=0)
    install(tmp_path, monkeypatch, approved=(*APPROVED, "kraken-spot"))
    monkeypatch.setattr(budget, "SHARES_PATH", budget.DEFAULT_SHARES_PATH)


def _iso(t):
    return t.strftime("%Y-%m-%dT%H:%M:%SZ")


def _get():
    r = client.get("/api/pair-trading/collection")
    assert r.status_code == 200
    return r.json()


def _src(body, sid):
    return next(s for s in body["bar_sources"] if s["source_id"] == sid)


def _iv(src, interval):
    return next(i for i in src["intervals"] if i["interval"] == interval)


def test_shape_and_a_source_with_no_bars_reads_not_collected_yet():
    body = _get()
    assert body["generated_at"].endswith("Z") and body["sources"]
    assert {s["source_id"] for s in body["bar_sources"]} >= {"binance-spot", "bybit-spot"}
    one = _iv(_src(body, "bybit-spot"), "1m")
    assert one["covered"] == 0 and one["first_bar"]["state"] == "not-collected-yet"
    assert one["gap_count"] == {"value": None, "state": "not-collected-yet", "reason": "no bars stored yet",
                                "prov": None, "unavailable_since": None}
    assert body["collector"] == {"state": "not-started", "placement": None, "last_tick": None, "last_sweep": {},
                                 "last_error": None, "last_notice": None}


def test_covered_counts_first_last_and_gaps():
    bar_store.write_bars("bitcoin", "binance-spot", "BTCUSDT", "1m", bars(DAY, 10, skip={4, 5}), now=NOW)
    sources.record_status("binance-spot", ok=True, at=_iso(NOW))
    iv = _iv(_src(_get(), "binance-spot"), "1m")
    assert (iv["covered"], iv["total"]) == (1, 3)                # bitcoin, usd-coin-fixture, quiet-fixture
    assert iv["first_bar"]["value"] == _iso(DAY) and iv["last_bar"]["value"] == _iso(DAY + timedelta(minutes=9))
    assert iv["gap_count"]["value"] == 1 and iv["last_bar"]["state"] == "ok"


def test_a_failed_source_keeps_its_last_good_bar_dated_and_others_are_unaffected():
    bar_store.write_bars("bitcoin", "binance-spot", "BTCUSDT", "1m", bars(DAY, 3), now=NOW)
    bar_store.write_bars("bitcoin", "bybit-spot", "BTCUSDT", "1m", bars(DAY, 3, source_id="bybit-spot"), now=NOW)
    sources.record_status("binance-spot", ok=True, at=_iso(NOW - timedelta(minutes=20)))
    sources.record_status("binance-spot", ok=False, at=_iso(NOW - timedelta(minutes=10)), reason="HTTP 500")
    sources.record_status("bybit-spot", ok=True, at=_iso(NOW))
    body = _get()
    bn = _src(body, "binance-spot")
    assert bn["state"] == "unavailable" and bn["unavailable_since"] == _iso(NOW - timedelta(minutes=10))
    last = _iv(bn, "1m")["last_bar"]
    assert (last["state"], last["value"], last["unavailable_since"]) == (
        "source-unavailable", _iso(DAY + timedelta(minutes=2)), _iso(NOW - timedelta(minutes=10)))
    assert _src(body, "bybit-spot")["state"] == "ok" and _iv(_src(body, "bybit-spot"), "1m")["last_bar"]["state"] == "ok"


def test_a_halted_host_is_shown_with_its_time():
    budget.report("api.bybit.com", used_weight_header=None, status=403)
    hosts = {h["host"]: h for h in _get()["budget"]}
    assert hosts["api.bybit.com"]["halted_until"] is not None and hosts["api.bybit.com"]["last_status"] == 403
    assert hosts["api.binance.com"]["halted_until"] is None and hosts["api.binance.com"]["share"] == 1200
    assert hosts["api.coingecko.com"]["month_share"] == 9500


def test_a_stopped_collector_reads_not_running_with_its_last_tick():
    collector_heartbeat.beat(NOW - timedelta(minutes=1), started_at=NOW - timedelta(minutes=5))
    assert _get()["collector"]["state"] == "running"
    collector_heartbeat.mark_stopped(NOW)
    c = _get()["collector"]
    assert c["state"] == "not-running" and c["last_tick"] == _iso(NOW - timedelta(minutes=1))
    assert c["placement"] == "process"


def test_conversion_coverage_shows_the_quote_with_a_missing_conversion_bar():
    bar_store.write_bars("usdt-usd", "bitstamp-spot", "usdtusd", "1m",
                         bars(DAY, 5, source_id="bitstamp-spot", market="usdtusd", quote="USD", skip={2}), now=NOW)
    conv = {c["quote"]: c for c in _get()["conversion"]}
    usdt = _iv(conv["USDT"], "1m")
    assert conv["USDT"]["reference_id"] == "usdt-usd" and usdt["covered"] == 1 and usdt["gap_count"]["value"] == 1
    assert _iv(conv["USDC"], "1m")["first_bar"]["state"] == "not-collected-yet"


def test_the_paths_are_the_phase_01_paths_plus_collection():
    paths = {p for p in app.openapi()["paths"] if p.startswith("/api/pair-trading")}
    assert paths == {"/api/pair-trading/section", "/api/pair-trading/universe", "/api/pair-trading/identity",
                     "/api/pair-trading/collection"}


def test_the_collector_notice_is_shown_apart_from_the_last_error():
    """Review re-check: a missing Demo key is a notice, not an error, and /collection carries it."""
    collector_heartbeat.beat(NOW, started_at=NOW, notice="identity-probe-weekly: Demo key missing")
    c = _get()["collector"]
    assert c["last_notice"] == f"{_iso(NOW)}: identity-probe-weekly: Demo key missing" and c["last_error"] is None


def test_sources_count_coins_with_stored_bars_never_a_false_zero():
    """Preview fix 2026-11-21: `sources[]` covered = coins with at least one stored bar on that source."""
    bar_store.write_bars("bitcoin", "binance-spot", "BTCUSDT", "1m", bars(DAY, 3), now=NOW)
    bar_store.write_bars("bitcoin", "binance-spot", "BTCUSDT", "1h", bars(DAY, 2, "1h"), now=NOW)
    body = _get()
    rows = {s["source_id"]: s for s in body["sources"]}
    assert rows["binance-spot"]["covered"] == 1
    assert rows["bybit-spot"]["covered"] == 0                   # truly none stored
    assert rows["binance-spot"]["total"] == rows["bybit-spot"]["total"]
