"""Bybit spot bar adapter (Phase 02 Step D2/D4) on the recorded kline shape; no network by default."""
from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone
from pathlib import Path

import httpx
import pytest

from api.data.pair_trading import bar_store, bars_bybit_spot as adapter, budget
from api.models.pair_trading.universe import Market
from api.tests.pair_trading.fixtures.bars.helpers import install

FX = Path(__file__).parent / "fixtures" / "bars" / "bybit_spot_kline_1m.json"
T0 = datetime(2025, 11, 20, 1, 57, tzinfo=timezone.utc)
NOW = T0 + timedelta(seconds=150)


def _market(market="BTCUSDT", mult=1):
    return Market(source_id="bybit-spot", market=market, kind="spot", quote="USDT", multiplier=mult,
                  status="verified", evidence={"method": "third-party-mapping", "ref": "x", "checked_at": "2026-11-19"})


@pytest.fixture(autouse=True)
def _setup(tmp_path, monkeypatch, isolated_cache):
    install(tmp_path, monkeypatch)
    monkeypatch.setattr(budget, "SHARES_PATH", budget.DEFAULT_SHARES_PATH)


class Rec:
    def __init__(self, resp=None):
        self.calls, self.resp = [], resp

    def __call__(self, req):
        self.calls.append(req)
        return self.resp if self.resp is not None else httpx.Response(200, json=json.loads(FX.read_text()))


def _fetch(rec, market=None):
    return adapter.fetch_bars(market or _market(), "1m", T0, T0 + timedelta(hours=1), now=NOW,
                              client_factory=lambda: httpx.Client(transport=httpx.MockTransport(rec)))


def test_projection_orders_bars_drops_the_open_bar_and_has_no_trade_count():
    rec = Rec()
    res = _fetch(rec)
    assert res.state == "ok" and [r["ts_open"] for r in res.rows] == [T0, T0 + timedelta(minutes=1)]
    r = res.rows[0]
    assert set(r) == set(bar_store.COLUMNS)
    assert (r["open"], r["close"], r["volume_base"], r["volume_quote"], r["trade_count"], r["taker_buy_base"]) == (
        100.10, 100.60, 12.5, 1250.0, None, None)
    p = rec.calls[0].url.params
    assert (p["category"], p["symbol"], p["interval"], p["limit"]) == ("spot", "BTCUSDT", "1", "1000")
    bar_store.write_bars("bitcoin", "bybit-spot", "BTCUSDT", "1m", res.rows, now=NOW)


def test_thousand_unit_market_is_stored_per_one_coin():
    r = _fetch(Rec(), _market("SATS1000USDT", 1000)).rows[0]
    assert r["high"] == pytest.approx(0.101) and r["volume_base"] == pytest.approx(12500.0)


def test_unapproved_source_constructs_no_client(tmp_path, monkeypatch):
    install(tmp_path, monkeypatch, approved=("binance-spot",))
    made = []
    res = adapter.fetch_bars(_market(), "1m", T0, NOW, now=NOW, client_factory=lambda: made.append(1))
    assert res.state == "source-not-approved" and made == []


def test_acquire_before_request_and_report_after_even_on_error(monkeypatch):
    order = []
    monkeypatch.setattr(budget, "acquire", lambda h, w, **k: order.append(("acquire", h, w)) or budget.Grant(h, w, "t", 0))
    monkeypatch.setattr(budget, "report", lambda h, **k: order.append(("report", h, k["status"], k["used_weight_header"])))
    _fetch(Rec(httpx.Response(502)))
    assert order == [("acquire", "api.bybit.com", 1), ("report", "api.bybit.com", 502, None)]


def test_refused_grant_makes_no_request(monkeypatch):
    monkeypatch.setattr(budget, "acquire", lambda h, w, **k: budget.Refused(h, "halted", None))
    rec = Rec()
    assert _fetch(rec).state == "source-unavailable" and rec.calls == []


@pytest.mark.parametrize("resp,halt", [(httpx.Response(429), 60), (httpx.Response(403), 600),
                                       (httpx.Response(200, json={"retCode": 10006, "retMsg": "Too many visits"}), 60)])
def test_rate_limit_and_403_halt_the_host(resp, halt):
    res = _fetch(Rec(resp))
    assert res.state == "source-unavailable"
    until = budget.snapshot()["api.bybit.com"].halted_until
    assert until is not None and until - datetime.now(timezone.utc).timestamp() == pytest.approx(halt, abs=5)


@pytest.mark.integration
def test_real_shape_pin():
    now = datetime.now(timezone.utc)
    res = adapter.fetch_bars(_market(), "1m", now - timedelta(minutes=5), now, now=now)
    assert res.state == "ok" and res.rows and set(res.rows[0]) == set(bar_store.COLUMNS)


def test_exactly_one_page_with_an_off_grid_start_needs_one_request():
    """L5: 1,000 bars back to an off-grid start: no second request for an empty span."""
    now = T0 + timedelta(minutes=1000, seconds=10)
    start = T0 - timedelta(seconds=30)                        # off the grid, just before the first bar
    rows = [[str(int((T0 + timedelta(minutes=i)).timestamp() * 1000)), "1", "1", "1", "1", "1", "1"]
            for i in reversed(range(1000))]
    rec = Rec(httpx.Response(200, json={"retCode": 0, "result": {"list": rows}}))
    res = adapter.fetch_bars(_market(), "1m", start, now, now=now,
                             client_factory=lambda: httpx.Client(transport=httpx.MockTransport(rec)))
    assert res.state == "ok" and len(res.rows) == 1000 and len(rec.calls) == 1
