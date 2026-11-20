"""Conversion fill probe (Phase 02 Step D0; P-PT-FX): 90% threshold, no store write, no prices in the report."""
from __future__ import annotations

import json
from datetime import datetime, timezone

import httpx
import pytest

from api.data.pair_trading import budget
from api.scripts import pair_trading_probe_bars as probe
from api.tests.pair_trading.fixtures.bars.helpers import install

NOW = datetime(2026, 11, 20, 6, 0, 30, tzinfo=timezone.utc)
FIRST = {60: 1_600_000_020 // 60 * 60, 900: 1_500_000_000 // 900 * 900, 3600: 1_400_000_000 // 3600 * 3600,
         86400: 1_313_000_000 // 86400 * 86400}
PRICE = "1.000731"


@pytest.fixture(autouse=True)
def _sources(tmp_path, monkeypatch, isolated_cache):
    install(tmp_path, monkeypatch)
    monkeypatch.setattr(budget, "SHARES_PATH", budget.DEFAULT_SHARES_PATH)


class Bitstamp:
    """Recorded OHLC shape. A minute is traded unless `untraded(market, ts)`; with `ignore_start` the first-bar
    request returns the newest bars instead."""

    def __init__(self, untraded=lambda m, t: False, ignore_start=False, rate_limit_after=None):
        self.untraded, self.ignore_start, self.rate_limit_after = untraded, ignore_start, rate_limit_after
        self.calls: list[httpx.Request] = []

    def __call__(self, req: httpx.Request) -> httpx.Response:
        self.calls.append(req)
        if self.rate_limit_after is not None and len(self.calls) > self.rate_limit_after:
            return httpx.Response(429)
        assert req.url.host == "www.bitstamp.net" and req.url.params["exclude_current_candle"] == "true"
        market = req.url.path.strip("/").split("/")[-1]
        step, limit = int(req.url.params["step"]), int(req.url.params["limit"])
        now = int(NOW.timestamp()) // step * step - step                        # newest completed bar
        if "end" in req.url.params:
            hi = min(int(req.url.params["end"]), now)
            ts = list(range(hi - (limit - 1) * step, hi + 1, step))
        elif self.ignore_start:
            ts = list(range(now - (limit - 1) * step, now + 1, step))
        else:
            lo = max(int(req.url.params["start"]), FIRST[step])
            ts = list(range(lo, min(lo + limit * step, now + step), step))
        rows = [{"timestamp": str(t), "open": PRICE, "high": PRICE, "low": PRICE, "close": PRICE,
                 "volume": "0.00000000" if step == 60 and self.untraded(market, t) else "1520.5"}
                for t in ts if t >= FIRST[step]]
        return httpx.Response(200, json={"data": {"pair": market.upper(), "market": market.upper(), "ohlc": rows}})


def _run(rec, **kw):
    return probe.run_fx_fill(factory=lambda: httpx.Client(transport=httpx.MockTransport(rec)), now=NOW, **kw)


def test_fill_share_threshold_and_report_has_no_prices(isolated_cache):
    window_start = probe.window(NOW)[0]
    # usdtusd: every 10th minute untraded -> 9,072 of 10,080 = 90.0%; usdcusd: one more untraded minute -> 89.99%
    def untraded(market, t):
        k = (t - window_start) // 60
        return k % 10 == 0 or (market == "usdcusd" and k == 1)

    rec = Bitstamp(untraded)
    out = _run(rec)
    doc = json.loads((out / "report.json").read_text())
    usdt, usdc = doc["quotes"]["USDT"], doc["quotes"]["USDC"]
    assert (usdt["traded_minutes"], usdt["minutes"], usdt["share_percent"], usdt["source"]) == (
        9072, 10080, 90.0, "bitstamp-spot")
    assert (usdc["traded_minutes"], usdc["share_percent"], usdc["source"]) == (9071, 89.99, "kraken-spot")
    assert usdt["first_bar"] == {"1m": "2020-09-13T12:27:00Z", "15m": "2017-07-14T02:30:00Z",
                                 "1h": "2014-05-13T16:00:00Z", "1d": "2011-08-10T00:00:00Z"}
    assert doc["requests"] == {"www.bitstamp.net": len(rec.calls)} and len(rec.calls) <= 30
    text = (out / "report.md").read_text() + (out / "report.json").read_text()
    assert PRICE not in text and "1520.5" not in text
    for word in ('"open"', '"high"', '"low"', '"close"', '"volume"'):
        assert word not in text
    assert not (isolated_cache / "pair_trading" / "bars").exists()              # nothing goes to the bar store
    assert "Kraken" in (out / "report.md").read_text()                          # the fallback is named, not called


def test_threshold_is_90_percent_hand_computed():
    assert probe.fill_share(9072) == pytest.approx(0.9) and probe.choose(9072) == "bitstamp-spot"
    assert probe.choose(9071) == "kraken-spot"
    assert probe.percent(9071) == 89.99


def test_first_bar_not_determinable_when_start_is_ignored():
    doc = json.loads((_run(Bitstamp(ignore_start=True)) / "report.json").read_text())
    assert doc["quotes"]["USDT"]["first_bar"]["1d"] == "not determinable"


def test_unapproved_source_constructs_no_client(tmp_path, monkeypatch):
    install(tmp_path, monkeypatch, approved=("binance-spot", "bybit-spot"))
    made = []
    out = probe.run_fx_fill(factory=lambda: made.append(1) or httpx.Client(), now=NOW)
    assert made == [] and json.loads((out / "report.json").read_text())["refused"] == "bitstamp-spot not approved for collect"


def test_429_stops_the_run_and_halts_the_host_in_the_ledger():
    rec = Bitstamp(rate_limit_after=3)
    doc = json.loads((_run(rec) / "report.json").read_text())
    assert doc["stopped"] == "www.bitstamp.net answered 429" and len(rec.calls) == 4
    assert budget.snapshot()["www.bitstamp.net"].halted_until is not None


def test_requests_go_through_the_ledger(monkeypatch):
    seen = []
    real = budget.acquire

    def spy(host, weight, **kw):
        seen.append(host)
        return real(host, weight, **kw)

    monkeypatch.setattr(budget, "acquire", spy)
    rec = Bitstamp()
    _run(rec)
    assert seen and set(seen) == {"www.bitstamp.net"} and len(seen) == len(rec.calls)
