"""Kraken conversion source (Phase 02 Step D3, owner O-12/O-13): OHLC adapter, trades to bars, backfill, estimate.

Recorded response shapes (docs.kraken.com `GET /0/public/OHLC`, `GET /0/public/Trades`, `GET /0/public/AssetPairs`,
read 2026-11-20) through httpx MockTransport; no network.
"""
from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone

import httpx
import pytest

from api.data.pair_trading import bar_store, budget, fx_kraken
from api.tests.pair_trading.fixtures.bars.helpers import install, ts

NOW = datetime(2026, 11, 20, 6, 0, 30, tzinfo=timezone.utc)
T0 = int(datetime(2026, 11, 20, 4, 0, tzinfo=timezone.utc).timestamp())


@pytest.fixture(autouse=True)
def _setup(tmp_path, monkeypatch, isolated_cache):
    install(tmp_path, monkeypatch, approved=("binance-spot", "bybit-spot", "kraken-spot"))
    doc = json.loads(budget.DEFAULT_SHARES_PATH.read_text())
    doc["hosts"]["api.kraken.com"].update(documented_limit=100000, share=100000)   # tests never wait on the clock
    p = tmp_path / "shares.json"
    p.write_text(json.dumps(doc))
    monkeypatch.setattr(budget, "SHARES_PATH", p)


def _t(price, vol, t, side="s"):
    return [f"{price:.4f}", f"{vol:.8f}", t, side, "l", "", 1]


# --- trades -> bars --------------------------------------------------------------------------------------------------

def test_trades_to_1m_bars_hand_computed():
    trades = [_t(1.0002, 100, T0 + 1.5, "b"), _t(1.0005, 50, T0 + 20), _t(0.9999, 10, T0 + 59.999, "b"),
              _t(1.0001, 7, T0 + 60)]                                   # boundary: 60.0 opens the next minute
    rows = fx_kraken.trades_to_bars(trades, "1m", covered_from=T0, covered_until=T0 + 120, market="USDTUSD",
                                    fetched_at=NOW)
    assert [r["ts_open"] for r in rows] == [ts("2026-11-20 04:00"), ts("2026-11-20 04:01")]
    r = rows[0]
    assert (r["open"], r["high"], r["low"], r["close"]) == (1.0002, 1.0005, 0.9999, 0.9999)
    assert r["volume_base"] == pytest.approx(160.0)
    assert r["volume_quote"] == pytest.approx(100 * 1.0002 + 50 * 1.0005 + 10 * 0.9999)
    assert (r["trade_count"], r["taker_buy_base"]) == (3, pytest.approx(110.0))
    assert (r["source_id"], r["market"], r["quote"]) == ("kraken-spot", "USDTUSD", "USD")
    assert rows[1]["open"] == rows[1]["close"] == 1.0001 and rows[1]["trade_count"] == 1


def test_a_minute_without_trades_is_a_gap_and_an_uncovered_minute_is_not_emitted():
    trades = [_t(1.0, 1, T0 + 5), _t(1.0, 1, T0 + 125)]
    rows = fx_kraken.trades_to_bars(trades, "1m", covered_from=T0, covered_until=T0 + 170, market="USDTUSD",
                                    fetched_at=NOW)
    assert [r["ts_open"] for r in rows] == [ts("2026-11-20 04:00")]          # 04:01 no trade; 04:02 not complete
    rows = fx_kraken.trades_to_bars(trades, "1m", covered_from=T0 + 30, covered_until=T0 + 180,
                                    market="USDTUSD", fetched_at=NOW)
    assert [r["ts_open"] for r in rows] == [ts("2026-11-20 04:02")]          # 04:00 starts before coverage


def test_trades_to_15m_and_1h_aggregate_the_same_trades():
    trades = [_t(1.0 + i / 10000, 1, T0 + i * 300) for i in range(12)]       # one trade every 5 minutes
    h = fx_kraken.trades_to_bars(trades, "1h", covered_from=T0, covered_until=T0 + 3600, market="USDCUSD",
                                 fetched_at=NOW)
    q = fx_kraken.trades_to_bars(trades, "15m", covered_from=T0, covered_until=T0 + 3600, market="USDCUSD",
                                 fetched_at=NOW)
    assert len(h) == 1 and h[0]["trade_count"] == 12 and h[0]["close"] == pytest.approx(1.0011)
    assert len(q) == 4 and [r["trade_count"] for r in q] == [3, 3, 3, 3]


# --- OHLC adapter ----------------------------------------------------------------------------------------------------

def _ohlc(rows):
    return {"error": [], "result": {"USDTZUSD": rows, "last": rows[-1][0] if rows else 0}}


class Kraken:
    def __init__(self, handler):
        self.handler, self.calls = handler, []

    def __call__(self, req):
        self.calls.append(req)
        return self.handler(req)


def _client(rec):
    return lambda: httpx.Client(transport=httpx.MockTransport(rec))


def test_ohlc_drops_the_open_bar_and_minutes_without_trades():
    now_open = int(NOW.timestamp()) // 60 * 60
    rows = [[now_open - 180, "1.0001", "1.0002", "1.0000", "1.0001", "1.00012", "500.0", 4],
            [now_open - 120, "1.0001", "1.0001", "1.0001", "1.0001", "0.0", "0.0", 0],
            [now_open - 60, "1.0003", "1.0004", "1.0002", "1.0004", "1.0003", "200.0", 2],
            [now_open, "1.0004", "1.0004", "1.0004", "1.0004", "1.0004", "1.0", 1]]   # current, not committed
    rec = Kraken(lambda req: httpx.Response(200, json=_ohlc(rows)))
    res = fx_kraken.fetch_bars("USDTUSD", "1m", now=NOW, client_factory=_client(rec))
    assert res.state == "ok" and [r["ts_open"] for r in res.rows] == [
        datetime.fromtimestamp(now_open - 180, timezone.utc), datetime.fromtimestamp(now_open - 60, timezone.utc)]
    r = res.rows[0]
    assert set(r) == set(bar_store.COLUMNS)                                 # allow-list projection
    assert (r["volume_base"], r["volume_quote"], r["trade_count"], r["taker_buy_base"]) == (
        500.0, pytest.approx(500.0 * 1.00012), 4, None)
    assert rec.calls[0].url.params["interval"] == "1" and rec.calls[0].url.params["pair"] == "USDTUSD"


def test_unapproved_source_constructs_no_client(tmp_path, monkeypatch):
    install(tmp_path, monkeypatch, approved=("binance-spot",))
    made = []
    res = fx_kraken.fetch_bars("USDTUSD", "1m", now=NOW, client_factory=lambda: made.append(1))
    assert res.state == "source-not-approved" and made == []


def test_acquire_before_and_report_after_even_on_error(monkeypatch):
    order = []
    monkeypatch.setattr(budget, "acquire", lambda host, w, **k: order.append(("acquire", host)) or
                        budget.Grant(host, w, "t", 0.0))
    monkeypatch.setattr(budget, "report", lambda host, **k: order.append(("report", host, k["status"])))
    rec = Kraken(lambda req: order.append(("request",)) or httpx.Response(500))
    res = fx_kraken.fetch_bars("USDTUSD", "1m", now=NOW, client_factory=_client(rec))
    assert order == [("acquire", "api.kraken.com"), ("request",), ("report", "api.kraken.com", 500)]
    assert res.state == "source-unavailable"


def test_refused_grant_makes_no_request(monkeypatch):
    monkeypatch.setattr(budget, "acquire", lambda host, w, **k: budget.Refused(host, "halted", None))
    rec = Kraken(lambda req: httpx.Response(200, json=_ohlc([])))
    res = fx_kraken.fetch_bars("USDTUSD", "1m", now=NOW, client_factory=_client(rec))
    assert rec.calls == [] and res.state == "source-unavailable" and "halted" in res.reason


@pytest.mark.parametrize("resp", [httpx.Response(429), httpx.Response(200, json={"error": ["EAPI:Rate limit exceeded"]})])
def test_rate_limit_is_reported_as_429_and_returns_source_unavailable(resp):
    rec = Kraken(lambda req: resp)
    res = fx_kraken.fetch_bars("USDTUSD", "1m", now=NOW, client_factory=_client(rec))
    assert res.state == "source-unavailable" and res.reason == "rate-limited"
    assert budget.snapshot()["api.kraken.com"].halted_until is not None


# --- backfill from trades --------------------------------------------------------------------------------------------

def _trades_server(trades, *, fail_after=None):
    """Kraken Trades paging: `since` in ns (or s), up to 1000 trades per page, `last` in ns."""
    state = {"n": 0}

    def handler(req):
        state["n"] += 1
        if fail_after is not None and state["n"] > fail_after:
            return httpx.Response(503)
        since = int(req.url.params["since"])
        since_s = since / 1e9 if since > 10**12 else since
        page = [t for t in trades if t[2] > since_s][: int(req.url.params.get("count", 1000))]
        last = int(page[-1][2] * 1e9) if page else since
        return httpx.Response(200, json={"error": [], "result": {"USDTZUSD": page, "last": str(last)}})
    return handler


def _synthetic(start, minutes, every=37):
    """One trade every `every` seconds over `minutes` minutes, with whole silent minutes every 7th minute."""
    out, t = [], start + 0.25
    while t < start + minutes * 60:
        if int((t - start) // 60) % 7 != 6:
            out.append(_t(1.0 + (int(t) % 13) / 10000, 1.5, round(t, 3), "b" if int(t) % 2 else "s"))
        t += every
    return out


def test_backfill_writes_trade_bars_and_resumes_after_interruption(isolated_cache):
    end = datetime(2026, 11, 20, 6, 0, tzinfo=timezone.utc)
    start = end - timedelta(hours=3)
    trades = _synthetic(start.timestamp(), 180)
    rec1 = Kraken(_trades_server(trades, fail_after=2))
    r1 = fx_kraken.backfill("USDTUSD", start=start, end=end, now=NOW, client_factory=_client(rec1), page=40)
    assert r1["done"] is False
    rec2 = Kraken(_trades_server(trades))
    r2 = fx_kraken.backfill("USDTUSD", start=start, end=end, now=NOW, client_factory=_client(rec2), page=40)
    assert r2["done"] is True and int(rec2.calls[0].url.params["since"]) >= int(start.timestamp() * 1e9)
    assert len(rec1.calls) == 3                                              # two pages, then the failure
    one = bar_store._read_files(sorted(bar_store.series_dir("usdt-usd", "kraken-spot", "USDTUSD", "1m").glob("*.parquet")))
    expected = fx_kraken.trades_to_bars(trades, "1m", covered_from=start.timestamp(),
                                        covered_until=end.timestamp(), market="USDTUSD", fetched_at=NOW)
    assert list(one["ts_open"]) == [r["ts_open"] for r in expected]           # resume lost nothing
    assert list(one["close"]) == pytest.approx([r["close"] for r in expected])
    assert len(one) < 180                                                    # silent minutes stay gaps
    hours = bar_store._read_files(sorted(bar_store.series_dir("usdt-usd", "kraken-spot", "USDTUSD", "1h").glob("*.parquet")))
    assert len(hours) == 3
    manifest = json.loads(fx_kraken.manifest_path("USDTUSD").read_text())
    assert manifest["label"] == "kraken-spot trades" and manifest["done"] is True
    again = Kraken(_trades_server(trades))                                   # idempotent: a finished run is a no-op
    fx_kraken.backfill("USDTUSD", start=start, end=end, now=NOW, client_factory=_client(again), page=40)
    assert again.calls == []


def test_backfill_retention_per_interval(isolated_cache):
    end = datetime(2026, 11, 20, 6, 0, tzinfo=timezone.utc)
    start = end - timedelta(days=40)
    trades = [_t(1.0, 1, start.timestamp() + 3600 * h + 10) for h in range(40 * 24)]
    fx_kraken.backfill("USDTUSD", start=start, end=end, now=NOW, client_factory=_client(Kraken(_trades_server(trades))))
    one = bar_store._read_files(sorted(bar_store.series_dir("usdt-usd", "kraken-spot", "USDTUSD", "1m").glob("*.parquet")))
    hour = bar_store._read_files(sorted(bar_store.series_dir("usdt-usd", "kraken-spot", "USDTUSD", "1h").glob("*.parquet")))
    assert one["ts_open"].min() >= ts("2026-10-20 06:00") and len(hour) == 40 * 24


# --- estimate --------------------------------------------------------------------------------------------------------

def test_estimate_counts_trades_from_daily_ohlc():
    day0 = int(datetime(2025, 1, 1, tzinfo=timezone.utc).timestamp())
    daily = [[day0 + 86400 * i, "1", "1", "1", "1", "1", "1", 2500] for i in range(720)]

    def handler(req):
        if req.url.path.endswith("/AssetPairs"):
            return httpx.Response(200, json={"error": [], "result": {
                "USDTZUSD": {"altname": "USDTUSD", "base": "USDT", "quote": "ZUSD", "status": "online"},
                "USDCUSD": {"altname": "USDCUSD", "base": "USDC", "quote": "ZUSD", "status": "online"}}})
        return httpx.Response(200, json=_ohlc(daily))

    rec = Kraken(handler)
    est = fx_kraken.estimate_backfill(now=datetime(2026, 12, 21, tzinfo=timezone.utc), client_factory=_client(rec))
    usdt = est["markets"]["USDTUSD"]
    assert usdt["trades_per_day_mean"] == 2500 and usdt["days_counted"] <= 720
    assert usdt["requests"] == -(-2500 * 730 // 1000)                         # 730 days at 2,500 trades, 1,000/page
    assert est["requests_total"] == 2 * usdt["requests"] and est["requests_used"] == 3
    assert est["pairs"]["USDTUSD"] == {"base": "USDT", "quote": "ZUSD", "status": "online"}
    assert est["over_limit"] is (est["requests_total"] > 15000)


@pytest.mark.parametrize("resp", [httpx.Response(200, text="<html>maintenance</html>"),
                                  httpx.Response(200, json=["not", "a", "dict"])])
def test_a_non_json_or_non_object_reply_is_source_unavailable(resp):
    """L1."""
    res = fx_kraken.fetch_bars("USDTUSD", "1m", now=NOW, client_factory=_client(Kraken(lambda req: resp)))
    assert res.state == "source-unavailable"
