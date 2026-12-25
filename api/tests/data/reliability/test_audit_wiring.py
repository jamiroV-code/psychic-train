"""Step R R1: each wired write path refuses through its own adapter, not only through `audit_batch` (review finding 2).

Every provider call is a fake; every write goes to `isolated_cache`. A refused batch must never reach the writer.
"""
from __future__ import annotations

import os
import time

import pandas as pd
import pytest

from api.data import (
    cache,
    defillama_adapter,
    equities_dxy,
    equities_hyperliquid as native,
    equities_prices,
    etf_flows_adapter,
    liqtide_adapter,
    lse_adapter,
)
from api.data.reliability import audit
from api.scripts import snapshot_chain_growth
from api.tests.data.test_equities_hyperliquid import FixtureExchange

CHALLENGE = "<!DOCTYPE html><html><head><title>Just a moment...</title></head></html>"


def _never(*a, **k):
    raise AssertionError("a refused batch reached the writer")


def _make_old(path) -> None:
    then = time.time() - 3 * 86400
    os.utime(path, (then, then))


# ------------------------------------------------------------------ DefiLlama


def test_defillama_challenge_page_keeps_the_file_and_serves_it_stale(isolated_cache, monkeypatch):
    stored = pd.DataFrame({"date": pd.date_range("2026-10-01", periods=40, tz="UTC"), "value": [180e9] * 40})
    cache.write_liquidity_series(defillama_adapter.SERIES_ID, stored)
    path = cache.liquidity_series_path(defillama_adapter.SERIES_ID)
    _make_old(path)
    before = path.read_bytes()
    monkeypatch.setattr(defillama_adapter, "_fetch_with_backoff", lambda client: (None, CHALLENGE))
    monkeypatch.setattr(defillama_adapter.cache, "write_liquidity_series", _never)
    r = defillama_adapter.fetch_stablecoin_supply()
    assert r.status == "stale" and path.read_bytes() == before


# ------------------------------------------------------------------ ETF flows


def test_etf_flows_refused_batch_is_the_days_failed_attempt(isolated_cache, monkeypatch):
    monkeypatch.setattr(etf_flows_adapter, "_fetch_html", lambda client, sleep=None: ("<table></table>", None))
    bad = pd.DataFrame({"date": pd.date_range("2026-11-01", periods=5), "net_flow_usd_m": [float("inf")] * 5})
    monkeypatch.setattr(etf_flows_adapter, "parse_flows_html", lambda html: bad)
    monkeypatch.setattr(etf_flows_adapter, "merge_into_cache", _never)
    r = etf_flows_adapter.fetch_btc_spot_flows(force=True)
    assert r.status == "unavailable" and "audit:contract" in (r.reason or "")
    assert etf_flows_adapter._todays_attempt()[1] == "audit:contract"


# ------------------------------------------------------------------ LiqTide


def test_liqtide_malformed_latest_is_never_archived(isolated_cache, monkeypatch):
    payload = liqtide_adapter.LiqTidePayload(
        generated_utc="2026-11-20T06:00:00Z", date="2026-11-20", tide_score=7.5,
        metrics={k: 1.0 for k in liqtide_adapter.METRIC_KEYS},
        status="ok",
    )
    monkeypatch.setattr(liqtide_adapter, "_fetch_with_backoff", lambda client: {"stub": True})
    monkeypatch.setattr(liqtide_adapter, "_parse_payload", lambda raw: payload)
    monkeypatch.setattr(liqtide_adapter.cache, "write_liqtide_payload", _never)
    r = liqtide_adapter.fetch_latest()
    assert r.status == "unavailable"


# ------------------------------------------------------------------ on-chain


def test_onchain_refused_batch_is_not_merged(isolated_cache, monkeypatch):
    monkeypatch.setattr(snapshot_chain_growth.cache, "merge_onchain_series", _never)
    s = snapshot_chain_growth._merge("l2beat", "base", "uops", [("2026-11-18", 10.0), ("2026-11-19", -3.0)],
                                     "2026-11-20", "2026-11-20T06:00:00Z", 14)
    assert not s.ok and s.reason == "audit:contract"


# ------------------------------------------------------------------ DXY (ECB reconstruction)


def test_dxy_malformed_newest_bar_is_refused_and_not_written(isolated_cache, monkeypatch):
    now = pd.Timestamp("2026-11-20T18:00Z")
    days = pd.bdate_range("2026-10-01", "2026-11-20", tz="UTC")
    daily = pd.DataFrame({"timestamp": days, "open": 100.0, "high": 100.0, "low": 100.0, "close": 100.0, "volume": 0.0,
                          "source": equities_dxy.SOURCE})
    daily.loc[daily.index[-1], ["open", "high", "low", "close"]] = -1.0
    monkeypatch.setattr(equities_dxy, "fetch_dxy_daily", lambda now, client=None: daily)
    monkeypatch.setattr(lse_adapter, "_write_cache", _never)
    r = equities_prices.refresh_synthetic("DXY", now=now)
    assert (r.status, r.reason) == ("unavailable", "bad-payload")


# ------------------------------------------------------------------ Hyperliquid equities


class BadExchange(FixtureExchange):
    """`bad` picks which of the two bars has its close above its high (both: the whole batch)."""

    def __init__(self, bad=(0, 1)):
        super().__init__()
        self.bad = bad

    def fetch_ohlcv(self, symbol, timeframe, since, limit):
        rows = [list(r) for r in super().fetch_ohlcv(symbol, timeframe, since, limit)]
        for i in self.bad:
            rows[i][4] = rows[i][2] + 50  # close above high; the adapter's own dropna never saw this
        return rows


@pytest.fixture
def stored(isolated_cache):
    ex = FixtureExchange()
    now = pd.Timestamp("2026-11-30T12:00Z")
    native.refresh_ticker("ACME", exchange=ex, now=now)
    return now


def test_hyperliquid_whole_batch_refused_keeps_every_stored_frame(stored):
    out = native.refresh_ticker("ACME", exchange=BadExchange(), now=stored + pd.Timedelta(minutes=15))
    meta, frames = native.capture("ACME")
    assert all(f.close.tolist() == [12, 13] for f in frames.values())
    assert all(meta["intervals"][tf]["error"] == "audit:contract" for tf in frames)
    assert out["status"] == "unavailable"


def test_hyperliquid_one_malformed_bar_keeps_its_stored_row(stored):
    ex = BadExchange(bad=(0,))
    ex.close = 40
    native.refresh_ticker("ACME", exchange=ex, now=stored + pd.Timedelta(minutes=15))
    meta, frames = native.capture("ACME")
    # The weekly bar is not too old (P8): the refused bar keeps its stored value, the good one comes in.
    assert frames["1w"].close.tolist() == [12, 41]
    assert meta["intervals"]["1w"]["error"] is None
    # On 15m the newest bar left is too old (P14): the interval counts as failed, its accepted rows are still written.
    assert frames["15m"].close.tolist() == [12, 41]
    assert meta["intervals"]["15m"]["error"] == "audit:contract"


def test_ticker_has_bars_reads_the_stored_frames(stored):
    from api.data import supervisor_adapters

    assert supervisor_adapters._ticker_has_bars("ACME", stored.to_pydatetime())
    assert not supervisor_adapters._ticker_has_bars("NOPE", stored.to_pydatetime())


def test_equities_handler_row_keeps_the_audit_reason_and_warning_when_bars_are_stored():
    rows = audit.merge_subsources(
        [{"subsource_id": "AAPL", "status": "unavailable", "reason": "unavailable"}],
        {"AAPL/hyperliquid/1h": {"status": "warning", "reason": "audit:contract", "audited": True,
                                 "last_bar_utc": "2026-11-30T11:00:00Z"}},
        ("AAPL",),
    )
    assert [(r["subsource_id"], r["status"], r["reason"], r["audited"]) for r in rows] == [
        ("AAPL", "warning", "audit:contract", True)
    ]
