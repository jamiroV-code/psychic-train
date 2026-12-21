"""Bybit / OKX perp open interest for coins without a Binance USD-M perp (owner approval 21-12-26). No network."""

from __future__ import annotations

import json
from datetime import date, datetime, timedelta, timezone

import httpx
import pytest

from api.data import cache
from api.data.attention import perp_oi_cex, source_halt, store, tradeable_markets as tm
from api.data.pair_trading import sources as pt_sources
from api.tests.network_guard import deny_network
from api.tests.p1b_support import FakeClock, approve_rows

TODAY = date(2026, 12, 21)
NOW = datetime(2026, 12, 21, 7, 30, tzinfo=timezone.utc)


@pytest.fixture(autouse=True)
def _no_network(monkeypatch):
    deny_network(monkeypatch)


def _ms(d: date) -> int:
    return int(datetime(d.year, d.month, d.day, tzinfo=timezone.utc).timestamp() * 1000)


def _venue(name: str, symbols: list[str]) -> None:
    path = cache.cache_root().joinpath(*tm.MARKETS_DIR, name, f"{TODAY.isoformat()}.json")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps({"status": "ok", "as_of": TODAY.isoformat(),
                                "markets": [{"symbol": s, "kind": "perp"} for s in symbols]}), encoding="utf-8")


def _bybit_days(n: int) -> list[date]:
    return [TODAY - timedelta(days=i) for i in range(0, n + 1)]   # newest first, includes today (dropped)


class _Venues:
    """A fake Bybit + OKX: Bybit pages 200 rows with a cursor, OKX pages 100 rows with `end`."""

    def __init__(self, bybit_days: int = 365, okx_days: int = 100, fail_page: int | None = None) -> None:
        self.bybit = _bybit_days(bybit_days)
        self.okx = _bybit_days(okx_days)
        self.fail_page = fail_page          # this Bybit page (0-based) answers 502
        self.urls: list[str] = []

    def __call__(self, req: httpx.Request) -> httpx.Response:
        self.urls.append(str(req.url))
        q = dict(req.url.params)
        if req.url.host == "api.bybit.com" and req.url.path.endswith("/open-interest"):
            start = int(q.get("cursor") or 0)
            if self.fail_page is not None and start == 200 * self.fail_page:
                return httpx.Response(502)
            page = self.bybit[start:start + 200]
            nxt = str(start + 200) if start + 200 < len(self.bybit) else ""
            return httpx.Response(200, json={"retCode": 0, "result": {
                "list": [{"openInterest": "10", "timestamp": str(_ms(d))} for d in page], "nextPageCursor": nxt}})
        if req.url.host == "api.bybit.com" and req.url.path.endswith("/kline"):
            return httpx.Response(200, json={"retCode": 0, "result": {
                "list": [[str(_ms(d)), "2.5", "3", "2", "9", "1", "1"] for d in self.bybit]}})
        if req.url.host == "www.okx.com" and req.url.path.endswith("/instruments"):
            return httpx.Response(200, json={"code": "0", "data": [
                {"instId": "PI-USDT-SWAP", "settleCcy": "USDT", "state": "live"},
                {"instId": "PI-USDC-SWAP", "settleCcy": "USDC", "state": "live"}]})
        if req.url.host == "www.okx.com" and req.url.path.endswith("/open-interest-history"):
            assert q["period"] == "1Dutc"                     # UTC daily bars, never the UTC+8 1D bars
            end = int(q["end"]) if "end" in q else None
            rows = [d for d in self.okx if end is None or _ms(d) <= end][:100]
            return httpx.Response(200, json={"code": "0", "data": [[str(_ms(d)), "5", "5", "1000"] for d in rows]})
        return httpx.Response(404)


def _run(handler, symbols, clock=None, **kw) -> str:
    clock = clock or FakeClock()
    with httpx.Client(transport=httpx.MockTransport(handler)) as client:
        return perp_oi_cex.run(symbols, client, TODAY, clock.sleep, now=NOW, clock=clock, **kw)


def test_committed_rows_record_the_owner_approval():
    rows = pt_sources.load()
    for rid, host in (("bybit-activity", "api.bybit.com"), ("okx-activity", "www.okx.com")):
        row = rows[rid]
        assert row.approval["status"] == "approved"
        assert row.approval["scope"] == {"collect": True, "retain": False, "display": False, "retain_raw": False}
        assert row.approval["record_ref"] == "owner-oi-terms-approval-21-12-26"
        assert host in row.hosts
    shares = json.loads(pt_sources.Path(pt_sources.__file__).with_name("budget_shares.json").read_text(encoding="utf-8"))
    hosts = shares.get("hosts", shares)
    assert "api.bybit.com" in hosts and "www.okx.com" in hosts


def test_unapproved_makes_no_request(isolated_cache, tmp_path, monkeypatch):
    approve_rows(tmp_path, monkeypatch, ["bybit-activity", "okx-activity"], status="pending", collect=False)
    _venue("binance", [])
    _venue("bybit", ["CRO"])
    fake = _Venues()
    assert _run(fake, ["CRO"]) == "skipped unapproved"
    assert fake.urls == []


def test_backfill_a_year_from_bybit_then_only_the_gap(isolated_cache, tmp_path, monkeypatch):
    approve_rows(tmp_path, monkeypatch, ["bybit-activity", "okx-activity"])
    _venue("binance", ["BTC"])
    _venue("bybit", ["BTC", "CRO"])
    fake = _Venues(bybit_days=400)
    line = _run(fake, ["BTC", "CRO"])
    assert line.startswith("ok bybit=1 okx=0 coins=1 written=365 ")
    pts = dict(store.read_points(perp_oi_cex.STORE_NAME, "CRO"))
    assert min(pts) == TODAY - timedelta(days=365) and max(pts) == TODAY - timedelta(days=1)
    assert pts[TODAY - timedelta(days=1)] == pytest.approx(25.0)          # 10 coins x open 2.5 (OI stamped 00:00)
    assert store.read_points(perp_oi_cex.STORE_NAME, "BTC") == []        # Binance lists BTC: not read here
    assert not any("symbol=BTCUSDT" in u for u in fake.urls)
    fake.urls.clear()
    assert _run(fake, ["CRO"]).startswith("ok bybit=0 ")                  # up to date: nothing fetched
    assert fake.urls == []


def test_okx_only_coin_is_read_from_okx_and_the_okx_list_is_written(isolated_cache, tmp_path, monkeypatch):
    approve_rows(tmp_path, monkeypatch, ["bybit-activity", "okx-activity"])
    _venue("binance", ["BTC"])
    _venue("bybit", ["BTC"])
    line = _run(_Venues(okx_days=150), ["PI", "LEO"])
    assert line.startswith("ok bybit=0 okx=1 coins=1 written=150 ")
    pts = dict(store.read_points(perp_oi_cex.STORE_NAME, "PI"))
    assert len(pts) == 150 and pts[TODAY - timedelta(days=1)] == pytest.approx(1000.0)
    assert store.read_points(perp_oi_cex.STORE_NAME, "LEO") == []
    from api.data.attention import perp_symbols
    assert "PI" in perp_symbols.perp_names("okx", TODAY)


def test_rate_limit_halts_the_source_for_the_day(isolated_cache, tmp_path, monkeypatch):
    approve_rows(tmp_path, monkeypatch, ["bybit-activity", "okx-activity"])
    _venue("binance", [])
    _venue("bybit", ["CRO"])
    line = _run(lambda req: httpx.Response(429), ["CRO"])
    assert line.endswith("stopped=bybit:http-429") and line.startswith("partial")
    assert source_halt.is_halted(perp_oi_cex.HALT_BYBIT, NOW)[0]
    assert not source_halt.is_halted(perp_oi_cex.HALT_OKX, NOW)[0]     # one venue's refusal never stops the other
    fake = _Venues()
    assert _run(fake, ["CRO"]).endswith("stopped=bybit:halted-http-429")
    assert fake.urls == []


def test_a_bybit_halt_leaves_okx_coins_running(isolated_cache, tmp_path, monkeypatch):
    approve_rows(tmp_path, monkeypatch, ["bybit-activity", "okx-activity"])
    _venue("binance", [])
    _venue("bybit", ["CRO"])
    fake = _Venues(okx_days=10)

    def handler(req):
        return httpx.Response(403) if req.url.host == "api.bybit.com" else fake(req)
    line = _run(handler, ["CRO", "PI"])
    assert "okx=1 coins=1 written=10" in line and line.endswith("stopped=bybit:http-403")


def test_an_aliased_bybit_contract_is_read_under_its_own_name(isolated_cache, tmp_path, monkeypatch):
    approve_rows(tmp_path, monkeypatch, ["bybit-activity", "okx-activity"])
    _venue("binance", [])
    _venue("bybit", ["1000FLOKI"])
    fake = _Venues(bybit_days=5)
    assert _run(fake, ["FLOKI"]).startswith("ok bybit=1 okx=0 coins=1 written=5 ")
    assert all("symbol=1000FLOKIUSDT" in u for u in fake.urls)


def test_a_failed_later_page_commits_nothing_and_the_next_run_fills_the_year(isolated_cache, tmp_path, monkeypatch):
    approve_rows(tmp_path, monkeypatch, ["bybit-activity", "okx-activity"])
    _venue("binance", [])
    _venue("bybit", ["CRO"])
    line = _run(_Venues(bybit_days=400, fail_page=1), ["CRO"])
    assert line.startswith("partial bybit=0 okx=0 coins=0 written=0 incomplete=1 ")
    assert store.read_points(perp_oi_cex.STORE_NAME, "CRO") == []
    assert _run(_Venues(bybit_days=400), ["CRO"]).startswith("ok bybit=1 okx=0 coins=1 written=365 ")


def test_a_stale_bybit_list_never_falls_back_to_okx(isolated_cache, tmp_path, monkeypatch):
    approve_rows(tmp_path, monkeypatch, ["bybit-activity", "okx-activity"])
    _venue("binance", [])
    old = cache.cache_root().joinpath(*tm.MARKETS_DIR, "bybit", "2026-12-10.json")
    old.parent.mkdir(parents=True, exist_ok=True)
    old.write_text(json.dumps({"status": "ok", "as_of": "2026-12-10", "markets": [{"symbol": "CRO", "kind": "perp"}]}),
                   encoding="utf-8")
    fake = _Venues()
    assert _run(fake, ["CRO", "PI"]).startswith("ok bybit=0 okx=0 coins=0 ")
    assert fake.urls == []


def test_the_run_stops_at_its_time_budget(isolated_cache, tmp_path, monkeypatch):
    approve_rows(tmp_path, monkeypatch, ["bybit-activity", "okx-activity"])
    _venue("binance", [])
    _venue("bybit", ["CRO", "MNT"])
    fake = _Venues(bybit_days=5)
    line = _run(fake, ["CRO", "MNT"], budget_s=0)
    assert line.startswith("partial bybit=0 ") and line.endswith("stopped=time")
    assert fake.urls == []


def test_no_binance_list_means_no_guess(isolated_cache, tmp_path, monkeypatch):
    approve_rows(tmp_path, monkeypatch, ["bybit-activity", "okx-activity"])
    fake = _Venues()
    assert _run(fake, ["CRO"]) == "skipped no-venue-list"
    assert fake.urls == []


def test_perp_oi_source_reads_the_cex_store():
    from api.analytics.attention import discovery
    from api.data.attention import registry, source_catalog
    assert "perp_oi_cex" in source_catalog.by_id("perp_oi").stores
    assert "perp_oi_cex" in {s.name for s in registry.STORE_SPECS}
    for path in ("discovery.json", "discovery_v4.json"):
        cfg = json.loads(discovery.Path(discovery.__file__).parents[2].joinpath("data", path).read_text(encoding="utf-8"))
        assert cfg["source_impl"]["perp_oi"][-1] == "perp_oi_cex"
