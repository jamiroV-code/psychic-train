"""Bybit borrow sampling `bybit-margin` (Phase 06 Stage 2b, S2-E2): one keyless call a run, forward-only samples."""
from __future__ import annotations

import json
from datetime import date, datetime, timezone
from pathlib import Path

import httpx
import pytest

from api.data.pair_trading import budget, sources, supply_borrow_bybit as adapter, supply_store

FIX = Path(__file__).parent / "fixtures" / "supply" / "bybit_vip_margin.json"
NOW = datetime(2026, 12, 9, 12, 0, 5, tzinfo=timezone.utc)
COINS = [("bitcoin", "BTC"), ("ethereum", "ETH"), ("solana", "SOL")]


class Rec:
    def __init__(self, resp):
        self.resp, self.calls = resp, []

    def __call__(self, request):
        self.calls.append(request)
        return self.resp


def _factory(rec):
    return lambda: httpx.Client(transport=httpx.MockTransport(rec))


def _ok():
    return Rec(httpx.Response(200, content=FIX.read_bytes()))


def test_one_call_projects_the_allow_list_and_names_uncovered_coins(isolated_cache):
    rec = _ok()
    res = adapter.collect(COINS, now=NOW, client_factory=_factory(rec))
    assert res.ok and res.requests == 1 and len(rec.calls) == 1
    q = rec.calls[0].url
    assert q.host == "api.bybit.com" and q.path == "/v5/spot-margin-trade/data" and q.params["vipLevel"] == "No VIP"
    assert "currency" not in q.params
    by = {r["coin_id"]: r for r in res.rows}
    assert set(by) == {"bitcoin", "ethereum"} and res.not_covered == ["solana"]
    for r in res.rows:
        assert set(r) == {"coin_id", "symbol", "vipLevel", "currency", "borrowable", "hourlyBorrowRate",
                          "maxBorrowingAmount"}
    assert by["ethereum"]["borrowable"] is False and by["ethereum"]["hourlyBorrowRate"] == "0.0000027312500000"
    day, doc = supply_store.latest(adapter.SOURCE_ID)
    assert day == date(2026, 12, 9) and doc["rows"] == res.rows and doc["not_covered"] == ["solana"]
    assert "collateralRatio" not in json.dumps(doc) and "marginCollateral" not in json.dumps(doc)


def test_not_permitted_sends_nothing(isolated_cache, monkeypatch):
    monkeypatch.setattr(sources, "permits", lambda sid, action: False)
    rec = _ok()
    res = adapter.collect(COINS, now=NOW, client_factory=_factory(rec))
    assert (res.ok, res.reason, res.requests, rec.calls) == (False, adapter.NOT_APPROVED, 0, [])
    assert supply_store.latest(adapter.SOURCE_ID) is None


def test_refused_ledger_grant_sends_nothing(isolated_cache, monkeypatch):
    monkeypatch.setattr(budget, "acquire", lambda *a, **k: budget.Refused("api.bybit.com", "halted", None))
    rec = _ok()
    res = adapter.collect(COINS, now=NOW, client_factory=_factory(rec))
    assert (res.ok, res.reason, res.requests, rec.calls) == (False, adapter.BUDGET_REFUSED, 0, [])


def test_acquire_then_report_around_the_request(isolated_cache, monkeypatch):
    seen = []
    real_acquire, real_report = budget.acquire, budget.report
    monkeypatch.setattr(budget, "acquire", lambda host, w, **k: seen.append(("acquire", host, k["caller"]))
                        or real_acquire(host, w, **k))
    monkeypatch.setattr(budget, "report", lambda host, **k: seen.append(("report", host, k["status"]))
                        or real_report(host, **k))
    adapter.collect(COINS, now=NOW, client_factory=_factory(_ok()))
    assert seen == [("acquire", "api.bybit.com", "bybit-margin"), ("report", "api.bybit.com", 200)]


def test_403_is_source_unavailable_no_retry_and_halts_the_host(isolated_cache):
    rec = Rec(httpx.Response(403, text="access too frequent"))
    res = adapter.collect(COINS, now=NOW, client_factory=_factory(rec))
    assert (res.ok, res.state, res.reason, len(rec.calls)) == (False, "source-unavailable", adapter.ACCESS_DENIED, 1)
    assert budget.snapshot()["api.bybit.com"].halted_until is not None
    assert supply_store.latest(adapter.SOURCE_ID) is None


@pytest.mark.parametrize("resp,reason", [
    (httpx.Response(429), "rate-limited"),
    (httpx.Response(500), "http_5xx"),
    (httpx.Response(404), "http_4xx"),
    (httpx.Response(200, content=b"<html>"), "unreadable-body"),
    (httpx.Response(200, json={"retCode": 10001, "retMsg": "bad"}), "api-error"),
])
def test_failures_use_closed_reason_codes(isolated_cache, resp, reason):
    res = adapter.collect(COINS, now=NOW, client_factory=_factory(Rec(resp)))
    assert (res.ok, res.reason) == (False, reason) and reason in adapter.REASONS


@pytest.mark.parametrize("reason,code", [("http-403", "halted"), ("rate-limited", "rate_limited"),
                                         ("budget-refused", "budget_exhausted"), ("http_5xx", "http_5xx"),
                                         ("http_4xx", "http_4xx"), ("timeout", "timeout"),
                                         ("network_error", "network_error"),
                                         ("source-not-approved", "source_not_approved"),
                                         ("unreadable-body", "unreadable_store"), ("api-error", "unknown_error")])
def test_every_reason_maps_to_its_closed_code(reason, code):
    from api.data.supervisor_adapters import sanitize_pair_trading_reason
    assert reason in adapter.REASONS and sanitize_pair_trading_reason(reason) == code


def test_transport_error_names_the_type_only(isolated_cache):
    def boom(request):
        raise httpx.ConnectError("secret detail", request=request)
    res = adapter.collect(COINS, now=NOW, client_factory=_factory(boom))
    assert (res.ok, res.reason) == (False, "network_error") and "secret" not in res.reason


def test_timeout_is_named(isolated_cache):
    def slow(request):
        raise httpx.ReadTimeout("secret detail", request=request)
    res = adapter.collect(COINS, now=NOW, client_factory=_factory(slow))
    assert (res.ok, res.reason) == (False, "timeout")


@pytest.mark.integration
def test_real_shape_pin():
    res = adapter.fetch(COINS, client_factory=None)
    assert res.ok and res.requests == 1
    assert {"coin_id", "symbol", "vipLevel", "currency", "borrowable", "hourlyBorrowRate",
            "maxBorrowingAmount"} == set(res.rows[0])


def test_only_the_no_vip_tier_is_read_and_symbols_match_any_case(isolated_cache):
    doc = json.loads(FIX.read_bytes())
    doc["result"]["vipCoinList"].insert(0, {"vipLevel": "VIP 1", "list": [
        {"currency": "SOL", "borrowable": True, "hourlyBorrowRate": "0.1", "maxBorrowingAmount": "9"},
        {"currency": "BTC", "borrowable": False, "hourlyBorrowRate": "0.2", "maxBorrowingAmount": "99"}]})
    res = adapter.fetch([("bitcoin", "btc"), ("solana", "SOL")],
                        client_factory=_factory(Rec(httpx.Response(200, json=doc))))
    assert [r["coin_id"] for r in res.rows] == ["bitcoin"] and res.not_covered == ["solana"]
    assert (res.rows[0]["maxBorrowingAmount"], res.rows[0]["borrowable"]) == ("3", True)
