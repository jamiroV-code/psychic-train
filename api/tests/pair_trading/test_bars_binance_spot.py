"""Binance spot bar adapter (Phase 02 Step D2/D4) on the recorded kline shape; no network by default."""
from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone
from pathlib import Path

import httpx
import pytest

from api.data.pair_trading import bar_store, bars_binance_spot as adapter, budget
from api.models.pair_trading.universe import Market
from api.tests.pair_trading.fixtures.bars.helpers import install

FX = Path(__file__).parent / "fixtures" / "bars" / "binance_spot_klines_1m.json"
T0 = datetime(2025, 11, 20, 1, 57, tzinfo=timezone.utc)
NOW = T0 + timedelta(seconds=150)                        # the third bar (01:59) is still open


def _market(market="BTCUSDT", mult=1):
    return Market(source_id="binance-spot", market=market, kind="spot", quote="USDT", multiplier=mult,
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
        if self.resp is not None:
            return self.resp
        return httpx.Response(200, json=json.loads(FX.read_text()), headers={"X-MBX-USED-WEIGHT-1M": "37"})


def _fetch(rec, market=None, **kw):
    return adapter.fetch_bars(market or _market(), "1m", T0, T0 + timedelta(hours=1), now=NOW,
                              client_factory=lambda: httpx.Client(transport=httpx.MockTransport(rec)), **kw)


def test_projection_keeps_only_allow_listed_fields_and_drops_the_open_bar():
    rec = Rec()
    res = _fetch(rec)
    assert res.state == "ok" and len(res.rows) == 2
    assert all(set(r) == set(bar_store.COLUMNS) for r in res.rows)
    r = res.rows[0]
    assert (r["ts_open"], r["open"], r["close"], r["volume_base"], r["volume_quote"], r["trade_count"],
            r["taker_buy_base"]) == (T0, 100.10, 100.60, 12.5, 1250.0, 40, 6.25)
    p = rec.calls[0].url.params
    assert (p["symbol"], p["interval"], p["limit"]) == ("BTCUSDT", "1m", "1000")
    bar_store.write_bars("bitcoin", "binance-spot", "BTCUSDT", "1m", res.rows, now=NOW)   # store accepts the rows


def test_thousand_unit_market_is_stored_per_one_coin():
    r = _fetch(Rec(), _market("1000SATSUSDT", 1000)).rows[0]
    assert r["open"] == pytest.approx(0.1001) and r["close"] == pytest.approx(0.1006)
    assert r["volume_base"] == pytest.approx(12500.0) and r["taker_buy_base"] == pytest.approx(6250.0)
    assert r["volume_quote"] == 1250.0


def test_unapproved_source_constructs_no_client(tmp_path, monkeypatch):
    install(tmp_path, monkeypatch, approved=("bybit-spot",))
    made = []
    res = adapter.fetch_bars(_market(), "1m", T0, NOW, now=NOW, client_factory=lambda: made.append(1))
    assert res.state == "source-not-approved" and made == []


def test_acquire_before_request_and_report_after_with_the_header(monkeypatch):
    order = []
    monkeypatch.setattr(budget, "acquire", lambda h, w, **k: order.append(("acquire", h, w)) or budget.Grant(h, w, "t", 0))
    monkeypatch.setattr(budget, "report", lambda h, **k: order.append(("report", h, k["status"], k["used_weight_header"])))
    rec = Rec()
    _fetch(rec)
    assert order == [("acquire", "api.binance.com", 2), ("report", "api.binance.com", 200, 37)]
    order.clear()
    _fetch(Rec(httpx.Response(500)))
    assert order == [("acquire", "api.binance.com", 2), ("report", "api.binance.com", 500, None)]


def test_refused_grant_makes_no_request(monkeypatch):
    monkeypatch.setattr(budget, "acquire", lambda h, w, **k: budget.Refused(h, "halted", None))
    rec = Rec()
    res = _fetch(rec)
    assert rec.calls == [] and res.state == "source-unavailable"


@pytest.mark.parametrize("status", [429, 418])
def test_rate_limit_is_reported_and_returns_source_unavailable(status):
    res = _fetch(Rec(httpx.Response(status)))
    assert (res.state, res.reason) == ("source-unavailable", "rate-limited")
    assert budget.snapshot()["api.binance.com"].halted_until is not None


@pytest.mark.integration
def test_real_shape_pin():
    """Opt-in (`-m integration`, owner PC): one real kline row has the twelve documented fields."""
    now = datetime.now(timezone.utc)
    res = adapter.fetch_bars(_market(), "1m", now - timedelta(minutes=5), now, now=now)
    assert res.state == "ok" and res.rows and set(res.rows[0]) == set(bar_store.COLUMNS)
