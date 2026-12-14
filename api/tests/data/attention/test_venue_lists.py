"""Daily venue-list fetcher for Binance, Bybit and Hyperliquid (AC-B11, OT-23)."""
from __future__ import annotations

import json
from datetime import date
from pathlib import Path

import httpx
import pytest

from api.data import cache
from api.data.attention import tradeable_markets as tm
from api.data.pair_trading import budget, sources
from api.tests.network_guard import deny_network

TODAY = date(2026, 12, 12)


@pytest.fixture(autouse=True)
def _iso(isolated_cache, tmp_path, monkeypatch):
    deny_network(monkeypatch)
    # Copy sources.json to tmp so tests can mutate approvals safely
    src_copy = tmp_path / "sources.json"
    src_copy.write_text(sources.DEFAULT_PATH.read_text(encoding="utf-8"), encoding="utf-8")
    monkeypatch.setenv(sources.ENV, str(src_copy))
    return src_copy


def _binance_spot_payload(n: int = 210) -> list[dict]:
    rows = [
        {"symbol": "BTCUSDT", "quoteVolume": "1500000000.5"},
        {"symbol": "ETHUSDC", "quoteVolume": "500000000"},
        {"symbol": "SOLFDUSD", "quoteVolume": "80000000"},
        {"symbol": "ETHBTC", "quoteVolume": "999999"},   # non-USD quote -> ignored
        {"symbol": "DEADUSDT", "quoteVolume": "0"},
    ]
    rows += [{"symbol": f"FILL{i}USDT", "quoteVolume": "100000"} for i in range(n)]
    return rows


def _binance_usdm_payload() -> list[dict]:
    return [
        {"symbol": "1000PEPEUSDT", "quoteVolume": "250000000"},
        {"symbol": "BTCUSDT", "quoteVolume": "3000000000"},
        {"symbol": "ETHBUSD", "quoteVolume": "12345"},   # non-USD-like quote suffix -> ignored
    ]


def _bybit_payload(category: str, n: int = 160) -> dict:
    if category == "spot":
        lst = [
            {"symbol": "BTCUSDT", "turnover24h": "900000000"},
            {"symbol": "ETHBTC", "turnover24h": "99999"},   # non-USD quote -> ignored
        ] + [{"symbol": f"BFILL{i}USDT", "turnover24h": "50000"} for i in range(n)]
    else:
        lst = [
            {"symbol": "1000SHIBUSDT", "turnover24h": "120000000"},
            {"symbol": "SOLUSDC", "turnover24h": "75000000"},
        ]
    return {"retCode": 0, "result": {"category": category, "list": lst}}


def _hl_payload(n: int = 60) -> list:
    universe = [{"name": "BTC"}, {"name": "kPEPE"}] + [{"name": f"HFILL{i}"} for i in range(n)]
    ctxs = [{"dayNtlVlm": "800000000"}, {"dayNtlVlm": "45000000"}] + [{"dayNtlVlm": "10000"} for _ in range(n)]
    return [{"universe": universe}, ctxs]


def _ok_handler(request: httpx.Request) -> httpx.Response:
    url = str(request.url)
    if "api.binance.com/api/v3/ticker/24hr" in url:
        return httpx.Response(200, json=_binance_spot_payload(), headers={"X-MBX-USED-WEIGHT-1M": "80"})
    if "fapi.binance.com/fapi/v1/ticker/24hr" in url:
        return httpx.Response(200, json=_binance_usdm_payload(), headers={"X-MBX-USED-WEIGHT-1M": "40"})
    if "api.bybit.com/v5/market/tickers" in url:
        cat = request.url.params.get("category", "spot")
        return httpx.Response(200, json=_bybit_payload(cat))
    if "api.hyperliquid.xyz/info" in url:
        return httpx.Response(200, json=_hl_payload())
    return httpx.Response(404)


def _factory(handler):
    return lambda: httpx.Client(transport=httpx.MockTransport(handler))


def test_each_part_parser_on_a_recorded_shape():
    from api.data.attention import venue_lists as vl

    b_spot = vl.parse_binance(_binance_spot_payload(n=0), "spot")
    b_perp = vl.parse_binance(_binance_usdm_payload(), "perp")
    by_spot = vl.parse_bybit(_bybit_payload("spot", n=0), "spot")
    by_perp = vl.parse_bybit(_bybit_payload("linear", n=0), "perp")
    hl = vl.parse_hyperliquid(_hl_payload(n=0))

    assert any(m["symbol"] == "BTC" and m["kind"] == "spot" and m["volume_24h"] == 1500000000.5 for m in b_spot)
    assert any(m["symbol"] == "1000PEPE" and m["kind"] == "perp" and m["volume_24h"] == 250000000.0 for m in b_perp)
    assert any(m["symbol"] == "BTC" and m["kind"] == "spot" and m["volume_24h"] == 900000000.0 for m in by_spot)
    assert any(m["symbol"] == "1000SHIB" and m["kind"] == "perp" and m["volume_24h"] == 120000000.0 for m in by_perp)
    assert any(m["symbol"] == "kPEPE" and m["kind"] == "perp" and m["volume_24h"] == 45000000.0 for m in hl)


def test_quote_suffix_rule_and_usd_like_volume_only():
    from api.data.attention import venue_lists as vl

    rows = vl.parse_binance([
        {"symbol": "BTCUSDT", "quoteVolume": "100"},
        {"symbol": "ETHUSDC", "quoteVolume": "200"},
        {"symbol": "SOLFDUSD", "quoteVolume": "300"},
        {"symbol": "AVAXUSD", "quoteVolume": "400"},
        {"symbol": "ETHBTC", "quoteVolume": "999999"},
        {"symbol": "SOLBNB", "quoteVolume": "888888"},
        {"symbol": "BADUSDT", "quoteVolume": "not-a-number"},
    ], "spot")
    syms = {m["symbol"]: m["volume_24h"] for m in rows}
    assert syms == {"BTC": 100.0, "ETH": 200.0, "SOL": 300.0, "AVAX": 400.0}


def test_scaled_names_are_left_to_the_alias_table():
    from api.data.attention import venue_lists as vl

    b_perp = vl.parse_binance([{"symbol": "1000PEPEUSDT", "quoteVolume": "10"}], "perp")
    hl = vl.parse_hyperliquid([{"universe": [{"name": "kPEPE"}]}, [{"dayNtlVlm": "20"}]])
    assert b_perp[0]["symbol"] == "1000PEPE"
    assert hl[0]["symbol"] == "kPEPE"
    assert tm.canonical(b_perp[0]["symbol"]) == "PEPE"
    assert tm.canonical(hl[0]["symbol"]) == "PEPE"


def test_a_venue_file_is_written_only_when_all_its_parts_read():
    from api.data.attention import venue_lists as vl

    def half_binance(req: httpx.Request) -> httpx.Response:
        if "fapi.binance.com" in str(req.url):
            return httpx.Response(503)
        return _ok_handler(req)

    res = vl.refresh_all(TODAY, factory=_factory(half_binance))
    assert res["binance"].ok is False
    assert not vl.venue_path("binance", TODAY).exists()
    assert res["bybit"].ok is True and vl.venue_path("bybit", TODAY).exists()
    assert res["hyperliquid"].ok is True and vl.venue_path("hyperliquid", TODAY).exists()


def test_nothing_is_written_on_any_failure_and_the_old_file_stays():
    from api.data.attention import venue_lists as vl

    old_day = date(2026, 12, 11)
    old_path = vl.venue_path("binance", old_day)
    old_path.parent.mkdir(parents=True, exist_ok=True)
    old_path.write_text('{"venue":"binance","as_of":"2026-12-11","status":"ok","markets":[]}', encoding="utf-8")
    before = old_path.read_bytes()

    res = vl.refresh_all(TODAY, factory=_factory(lambda req: httpx.Response(500)))
    assert all(not r.ok for r in res.values())
    assert old_path.read_bytes() == before
    assert not vl.venue_path("binance", TODAY).exists()


def test_host_not_on_the_row_or_row_not_approved_is_refused_and_nothing_requested(_iso):
    from api.data.attention import venue_lists as vl

    doc = json.loads(_iso.read_text(encoding="utf-8"))
    for r in doc["sources"]:
        if r["id"] == "bybit-instruments":
            r["approval"]["status"] = "pending"
            r["approval"]["scope"]["collect"] = False
        if r["id"] == "hyperliquid-meta":
            r["hosts"] = ["other.example.com"]
    _iso.write_text(json.dumps(doc), encoding="utf-8")

    seen_hosts: list[str] = []

    def spy(req: httpx.Request) -> httpx.Response:
        seen_hosts.append(req.url.host)
        return _ok_handler(req)

    res = vl.refresh_all(TODAY, factory=_factory(spy))
    assert res["bybit"].ok is False and "api.bybit.com" not in seen_hosts
    assert res["hyperliquid"].ok is False and "api.hyperliquid.xyz" not in seen_hosts
    assert res["binance"].ok is True


def test_budget_ledger_is_acquired_and_reported_per_request(monkeypatch):
    from api.data.attention import venue_lists as vl

    acquired: list[tuple[str, int]] = []
    reported: list[tuple[str, int]] = []
    real_acq = budget.acquire
    real_rep = budget.report

    def spy_acq(host, weight, **kw):
        acquired.append((host, weight))
        return real_acq(host, weight, **kw)

    def spy_rep(host, **kw):
        reported.append((host, kw.get("status", 0)))
        return real_rep(host, **kw)

    monkeypatch.setattr(budget, "acquire", spy_acq)
    monkeypatch.setattr(budget, "report", spy_rep)

    res = vl.refresh_all(TODAY, factory=_factory(_ok_handler))
    assert all(r.ok for r in res.values())
    # Pinned documented weights: binance spot 80, binance usdm 40, bybit 1 x2, hyperliquid 20
    assert ("api.binance.com", 80) in acquired
    assert ("fapi.binance.com", 40) in acquired
    assert acquired.count(("api.bybit.com", 1)) == 2
    assert ("api.hyperliquid.xyz", 20) in acquired
    assert len(reported) == 5


def test_a_429_stops_the_run_and_writes_nothing_for_that_venue():
    from api.data.attention import venue_lists as vl

    calls: list[str] = []

    def handler(req: httpx.Request) -> httpx.Response:
        calls.append(str(req.url))
        if "api.bybit.com" in str(req.url):
            return httpx.Response(429)
        return _ok_handler(req)

    res = vl.refresh_all(TODAY, factory=_factory(handler))
    assert res["bybit"].ok is False and res["bybit"].rate_limited is True
    assert not vl.venue_path("bybit", TODAY).exists()
    # Bybit stopped after the first 429 part, did not call the second part
    assert sum(1 for c in calls if "api.bybit.com" in c) == 1


def test_file_format_matches_the_reader():
    from api.data.attention import venue_lists as vl

    res = vl.refresh_all(TODAY, factory=_factory(_ok_handler))
    assert all(r.ok for r in res.values())
    loaded = tm.load_venues(TODAY)
    assert loaded["binance"].state == "ok"
    assert loaded["bybit"].state == "ok"
    assert loaded["hyperliquid"].state == "ok"
    assert tm.tradeability("PEPE", loaded).status == "tradeable"
    assert tm.tradeability("SHIB", loaded).status == "tradeable"
    assert tm.tradeability("NOTLISTED", loaded, 1e6) == tm.Verdict("not_tradeable", tm.NO_MARKET)


def test_truncated_list_below_min_symbols_reads_failed():
    from api.data.attention import venue_lists as vl

    def tiny(req: httpx.Request) -> httpx.Response:
        if "api.bybit.com" in str(req.url):
            return httpx.Response(200, json=_bybit_payload(req.url.params.get("category", "spot"), n=5))
        return _ok_handler(req)

    res = vl.refresh_all(TODAY, factory=_factory(tiny))
    assert res["bybit"].ok is True
    loaded = tm.load_venues(TODAY)
    assert loaded["bybit"].state == "failed"


def test_busd_and_tusd_quotes_strip_cleanly_before_usd():
    from api.data.attention import venue_lists as vl

    assert vl._strip_usd_quote("ETHBUSD") == "ETH"
    assert vl._strip_usd_quote("BTCBUSD") == "BTC"
    assert vl._strip_usd_quote("SOLTUSD") == "SOL"


def test_the_budget_rows_for_the_venue_list_hosts_record_the_owner_approval():
    raw = json.loads(budget.DEFAULT_SHARES_PATH.read_text(encoding="utf-8"))
    for host, expected in (("fapi.binance.com", (240, 60, "weight")),
                           ("api.hyperliquid.xyz", (120, 60, "weight"))):
        row = raw["hosts"][host]
        ref = row["approval_ref"]
        assert "OD-B6" in ref and "OD-B14" in ref and "daily venue-list reads" in ref
        assert (row["share"], row["window_seconds"], row["unit"]) == expected
