"""Tests for api.data.attention.perp_oi.run runner and summary line (WP3 step 25, FR-14, AC-19)."""

from __future__ import annotations

import json
import re
from datetime import date, datetime, timezone
from pathlib import Path

import httpx
import pytest

from api.data.attention import perp_fetch, source_halt
from api.data.pair_trading import sources
from api.tests.network_guard import deny_network

SUMMARY_RE = re.compile(
    r"^(ok|partial|skipped|unavailable) binance=\d+/\d+ hl=\d+/\d+ context=\d+ na=\d+ ambig=\d+ stopped=(none|http-418|http-429|budget)$"
)


@pytest.fixture(autouse=True)
def _no_net(monkeypatch):
    deny_network(monkeypatch)


def _approved_both(tmp_path, monkeypatch):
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


def test_summary_line_is_fixed_tokens_only(isolated_cache, tmp_path, monkeypatch):
    from api.data.attention import perp_oi

    _approved_both(tmp_path, monkeypatch)
    today = date(2026, 12, 15)
    d1 = date(2026, 12, 14)

    def handler(req: httpx.Request) -> httpx.Response:
        if req.url.host == "fapi.binance.com":
            if req.url.path.endswith("/premiumIndex"):
                return httpx.Response(200, json=[{"symbol": "BTCUSDT", "lastFundingRate": "0.0001"}], headers={"content-type": "application/json"})
            if req.url.path.endswith("/openInterestHist"):
                return httpx.Response(200, json=[{"symbol": "BTCUSDT", "sumOpenInterest": "10", "sumOpenInterestValue": "1000", "timestamp": _ts(d1)}], headers={"content-type": "application/json"})
            return httpx.Response(200, json=[], headers={"content-type": "application/json"})
        if req.url.host == "api.hyperliquid.xyz":
            return httpx.Response(
                200,
                json=[{"universe": [{"name": "BTC"}]}, [{"openInterest": "10", "oraclePx": "90000", "funding": "0.0001", "dayNtlVlm": "500000"}]],
                headers={"content-type": "application/json"},
            )
        return httpx.Response(404)

    transport = httpx.MockTransport(handler)
    with httpx.Client(transport=transport) as client:
        line = perp_oi.run(["BTC"], client, today, lambda _: None, universe_counts={"BTC": 1})

    assert SUMMARY_RE.fullmatch(line), line
    assert line.startswith("ok binance=1/1 hl=1/1 ")


def test_partial_on_budget_and_the_second_venue_still_runs(isolated_cache, tmp_path, monkeypatch):
    from api.data.attention import perp_oi

    _approved_both(tmp_path, monkeypatch)
    today = date(2026, 12, 15)
    ticks = iter([0.0, 400.0, 400.0, 400.0])  # immediately past 300s budget on first Binance check
    hl_called = []

    def handler(req: httpx.Request) -> httpx.Response:
        if req.url.host == "api.hyperliquid.xyz":
            hl_called.append(True)
            return httpx.Response(
                200,
                json=[{"universe": [{"name": "BTC"}]}, [{"openInterest": "10", "oraclePx": "90000", "funding": "0.0001", "dayNtlVlm": "500000"}]],
                headers={"content-type": "application/json"},
            )
        return httpx.Response(200, json=[], headers={"content-type": "application/json"})

    transport = httpx.MockTransport(handler)
    with httpx.Client(transport=transport) as client:
        line = perp_oi.run(["BTC"], client, today, lambda _: None, monotonic=lambda: next(ticks, 400.0), universe_counts={"BTC": 1})

    assert SUMMARY_RE.fullmatch(line), line
    assert line.startswith("partial ")
    assert "hl=1/1" in line
    assert "stopped=budget" in line
    assert hl_called == [True]


def test_a_failure_of_one_venue_does_not_stop_the_other(isolated_cache, tmp_path, monkeypatch):
    from api.data.attention import perp_oi

    _approved_both(tmp_path, monkeypatch)
    today = date(2026, 12, 15)

    def handler(req: httpx.Request) -> httpx.Response:
        if req.url.host == "fapi.binance.com":
            return httpx.Response(500, text="internal error")
        if req.url.host == "api.hyperliquid.xyz":
            return httpx.Response(
                200,
                json=[{"universe": [{"name": "BTC"}]}, [{"openInterest": "10", "oraclePx": "90000", "funding": "0.0001", "dayNtlVlm": "500000"}]],
                headers={"content-type": "application/json"},
            )
        return httpx.Response(404)

    transport = httpx.MockTransport(handler)
    with httpx.Client(transport=transport) as client:
        line = perp_oi.run(["BTC"], client, today, lambda _: None, universe_counts={"BTC": 1})

    assert SUMMARY_RE.fullmatch(line), line
    assert "binance=0/0" in line
    assert "hl=1/1" in line


def test_halted_source_skips_without_a_request(isolated_cache, tmp_path, monkeypatch):
    from api.data.attention import perp_oi

    _approved_both(tmp_path, monkeypatch)
    today = date(2026, 12, 15)
    now = datetime(2026, 12, 15, 7, 30, tzinfo=timezone.utc)
    source_halt.halt("perp_oi", now=now, reason="http-429")
    calls = []
    transport = httpx.MockTransport(lambda req: (calls.append(req.url), httpx.Response(200, json=[]))[1])
    with httpx.Client(transport=transport) as client:
        line = perp_oi.run(["BTC"], client, today, lambda _: None, now=now, universe_counts={"BTC": 1})

    assert SUMMARY_RE.fullmatch(line), line
    assert line.startswith("skipped ")
    assert calls == []


def test_run_refuses_when_universe_counts_is_none(isolated_cache, tmp_path, monkeypatch):
    from api.data.attention import perp_oi

    _approved_both(tmp_path, monkeypatch)
    calls = []
    transport = httpx.MockTransport(lambda req: (calls.append(req.url), httpx.Response(200, json=[]))[1])
    with httpx.Client(transport=transport) as client:
        line = perp_oi.run(["BTC"], client, date(2026, 12, 15), lambda _: None)
    assert SUMMARY_RE.fullmatch(line), line
    assert line.startswith("skipped ")
    assert calls == []


def test_na_is_intersection_of_unlisted_and_ambiguous_has_own_token(isolated_cache, tmp_path, monkeypatch):
    from api.data.attention import perp_oi

    _approved_both(tmp_path, monkeypatch)
    today = date(2026, 12, 15)
    d1 = date(2026, 12, 14)

    def handler(req: httpx.Request) -> httpx.Response:
        if req.url.host == "fapi.binance.com":
            if req.url.path.endswith("/premiumIndex"):
                return httpx.Response(
                    200,
                    json=[
                        {"symbol": "BNONLYUSDT", "lastFundingRate": "0.0001"},
                        {"symbol": "PEPEUSDT", "lastFundingRate": "0.0001"},
                        {"symbol": "1000PEPEUSDT", "lastFundingRate": "0.0001"},
                    ],
                    headers={"content-type": "application/json"},
                )
            return httpx.Response(200, json=[], headers={"content-type": "application/json"})
        if req.url.host == "api.hyperliquid.xyz":
            return httpx.Response(
                200,
                json=[
                    {"universe": [{"name": "HLONLY"}]},
                    [{"openInterest": "10", "oraclePx": "10", "funding": "0.0", "dayNtlVlm": "100"}],
                ],
                headers={"content-type": "application/json"},
            )
        return httpx.Response(404)

    transport = httpx.MockTransport(handler)
    syms = ["BNONLY", "HLONLY", "NEITHER", "PEPE"]
    with httpx.Client(transport=transport) as client:
        line = perp_oi.run(syms, client, today, lambda _: None, universe_counts={s: 1 for s in syms})
    assert SUMMARY_RE.fullmatch(line), line
    assert "na=1 " in line  # only NEITHER is unlisted on both venues
    assert "ambig=1 " in line  # PEPE is ambiguous on Binance (PEPEUSDT + 1000PEPEUSDT)
