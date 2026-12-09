"""Bybit announcements and instruments diff (Phase 05a Step I1; REF 6, 9, 11.1; CR-P05-1, CR-P05-5, PVL-05a-8).

Recorded-shape fixtures, an injected transport and a fake ledger: zero network.
"""
from __future__ import annotations

import json
from pathlib import Path

import httpx
import pytest

from api.data.pair_trading import announcements_bybit as ab
from api.data.pair_trading import budget, collector
from api.data.supervisor_adapters import PAIR_TRADING_CLOSED_CODES

FIX = Path(__file__).parent / "fixtures" / "headlines"
NOW = 1796817600.0                                  # 2026-12-09T12:00:00Z


class Ledger:
    def __init__(self, refuse: str | None = None):
        self.refuse, self.acquired, self.reports = refuse, [], []

    def acquire(self, host, weight, *, caller, timeout_s, clock=None, sleep=None):
        self.acquired.append((host, weight, caller))
        if self.refuse:
            return budget.Refused(host, self.refuse, None)
        return budget.Grant(host, weight, caller, NOW)

    def report(self, host, *, used_weight_header, status, clock=None):
        self.reports.append((host, status))


def _approve(tmp_path, monkeypatch, *ids):
    rows = [{"id": sid, "label": sid, "family": "announcements", "hosts": ["api.bybit.com"], "docs_url": None,
             "key_required": False, "phase": "05",
             "approval": {"status": "approved", "date": "2026-12-09", "record_ref": "test",
                          "scope": {"collect": True, "retain": True, "display": True, "retain_raw": False}},
             "stale_after_seconds": 900} for sid in ids]
    p = tmp_path / "sources-bybit.json"
    p.write_text(json.dumps({"sources": rows}))
    monkeypatch.setenv("PAIR_TRADING_SOURCES_PATH", str(p))


def _ctx(ledger):
    return collector.Context(clock=lambda: NOW, sleep=lambda s: None, ledger=ledger)


def _transport(status=200, body=None, calls=None):
    def handler(request):
        if calls is not None:
            calls.append(request)
        return httpx.Response(status, json=body) if body is not None else httpx.Response(status, text="<html>")
    return httpx.Client(transport=httpx.MockTransport(handler))


def _fixture(name):
    return json.loads((FIX / name).read_text())


def test_not_approved_builds_no_client_and_asks_no_budget(tmp_path, monkeypatch):
    _approve(tmp_path, monkeypatch)                       # empty registry
    ledger, made = Ledger(), []
    res = ab.fetch_announcements(_ctx(ledger), client_factory=lambda: made.append(1))
    assert (res.ok, res.reason, res.requests) == (False, "source_not_approved", 0)
    assert made == [] and ledger.acquired == []


def test_budget_refusal_sends_nothing(tmp_path, monkeypatch):
    _approve(tmp_path, monkeypatch, ab.SOURCE_ID)
    calls = []
    res = ab.fetch_announcements(_ctx(Ledger("share-exhausted")), client_factory=lambda: _transport(calls=calls))
    assert (res.ok, res.reason, res.requests, calls) == (False, "budget_exhausted", 0, [])
    res = ab.fetch_announcements(_ctx(Ledger("halted")), client_factory=lambda: _transport(calls=calls))
    assert res.reason == "halted" and calls == []


@pytest.mark.parametrize("status,reason", [(403, "halted"), (429, "rate_limited"), (404, "http_4xx"),
                                           (502, "http_5xx")])
def test_http_errors_are_reported_to_the_ledger(tmp_path, monkeypatch, status, reason):
    _approve(tmp_path, monkeypatch, ab.SOURCE_ID)
    ledger = Ledger()
    res = ab.fetch_announcements(_ctx(ledger), client_factory=lambda: _transport(status, {"retCode": 0}))
    assert (res.ok, res.reason, res.requests) == (False, reason, 1)
    assert ledger.reports == [("api.bybit.com", status)] and ledger.acquired == [("api.bybit.com", 1, ab.SOURCE_ID)]


def test_rate_limit_ret_code_reports_429(tmp_path, monkeypatch):
    _approve(tmp_path, monkeypatch, ab.SOURCE_ID)
    ledger = Ledger()
    res = ab.fetch_announcements(_ctx(ledger), client_factory=lambda: _transport(200, {"retCode": 10006}))
    assert res.reason == "rate_limited" and ledger.reports[-1] == ("api.bybit.com", 429)


def test_unreadable_body_is_a_format_failure(tmp_path, monkeypatch):
    _approve(tmp_path, monkeypatch, ab.SOURCE_ID)
    res = ab.fetch_announcements(_ctx(Ledger()), client_factory=lambda: _transport(200))
    assert (res.ok, res.reason, res.format_failed) == (False, "source_unavailable", True)
    res = ab.fetch_announcements(_ctx(Ledger()),
                                 client_factory=lambda: _transport(200, {"retCode": 0, "result": {"list": [{}]}}))
    assert res.format_failed


def test_announcements_projection_drops_body_and_maps_categories(tmp_path, monkeypatch):
    _approve(tmp_path, monkeypatch, ab.SOURCE_ID)
    calls = []
    res = ab.fetch_announcements(_ctx(Ledger()),
                                 client_factory=lambda: _transport(200, _fixture("bybit_announcements.json"), calls))
    assert res.ok and res.requests == 1 and res.status == 200
    assert res.body_keys == ("result", "retCode", "retExtInfo", "retMsg", "time")       # probe shape print
    assert dict(calls[0].url.params) == {"locale": "en-US", "page": "1", "limit": str(ab.PAGE_LIMIT)}
    first = res.records[0]
    assert set(first) == set(ab.RECORD_FIELDS)
    assert "BODY TEXT" not in json.dumps(res.records) and "97" not in json.dumps(res.records)
    assert first["published_at"] == "2025-12-09T09:00:05Z" and first["category"] == "new_crypto"
    assert first["starts_at"] == "2025-12-09T10:00:00Z" and first["source_tags"] == ["Derivatives", "Perpetual"]
    assert res.records[1]["starts_at"] is None
    assert [ab.event_type(r["category"]) for r in res.records] == ["listing", "other", "other"]
    assert ab.venue_wide("maintenance_updates") and not ab.venue_wide("new_crypto")


def test_instruments_request_is_one_page_per_category(tmp_path, monkeypatch):
    _approve(tmp_path, monkeypatch, ab.DIFF_SOURCE_ID)
    calls = []
    res = ab.fetch_instruments(_ctx(Ledger()), "linear",
                               client_factory=lambda: _transport(200, _fixture("bybit_instruments_linear.json"), calls))
    assert res.ok and dict(calls[0].url.params) == {"category": "linear", "limit": "1000"} and res.status == 200
    assert res.snapshot["PEPEUSDT"] == {"status": "Trading", "base": "PEPE", "quote": "USDT",
                                        "launch_ms": 1765274400000, "delivery_ms": 0}
    assert res.complete


def _paged(pages, calls):
    def handler(request):
        calls.append(request)
        return httpx.Response(200, json=pages[min(len(calls), len(pages)) - 1])
    return httpx.Client(transport=httpx.MockTransport(handler))


def _page(symbols, cursor=""):
    rows = [{"symbol": s, "status": "Trading", "baseCoin": s[:-4], "quoteCoin": "USDT"} for s in symbols]
    return {"retCode": 0, "result": {"list": rows, "nextPageCursor": cursor}}


def test_instruments_follow_the_cursor_until_the_last_page(tmp_path, monkeypatch):
    _approve(tmp_path, monkeypatch, ab.DIFF_SOURCE_ID)
    calls, ledger = [], Ledger()
    pages = [_page(["AAAUSDT"], "c1"), _page(["BBBUSDT"])]
    res = ab.fetch_instruments(_ctx(ledger), "linear", client_factory=lambda: _paged(pages, calls))
    assert res.ok and res.complete and res.requests == 2 and set(res.snapshot) == {"AAAUSDT", "BBBUSDT"}
    assert dict(calls[1].url.params) == {"category": "linear", "limit": "1000", "cursor": "c1"}
    assert len(ledger.acquired) == 2 == len(ledger.reports)


def test_instruments_paging_stops_at_the_page_cap_as_incomplete(tmp_path, monkeypatch):
    _approve(tmp_path, monkeypatch, ab.DIFF_SOURCE_ID)
    calls = []
    pages = [_page([f"S{i}USDT"], f"c{i}") for i in range(ab.INSTRUMENTS_MAX_PAGES + 2)]
    res = ab.fetch_instruments(_ctx(Ledger()), "linear", client_factory=lambda: _paged(pages, calls))
    assert res.ok and not res.complete and res.requests == ab.INSTRUMENTS_MAX_PAGES == len(calls)


def test_a_failed_later_page_fails_the_category(tmp_path, monkeypatch):
    _approve(tmp_path, monkeypatch, ab.DIFF_SOURCE_ID)
    calls = []
    pages = [_page(["AAAUSDT"], "c1"), {"retCode": 10006}]
    res = ab.fetch_instruments(_ctx(Ledger()), "linear", client_factory=lambda: _paged(pages, calls))
    assert (res.ok, res.reason, res.requests) == (False, "rate_limited", 2)


def test_one_unreadable_instrument_row_fails_the_category(tmp_path, monkeypatch):
    _approve(tmp_path, monkeypatch, ab.DIFF_SOURCE_ID)
    page = _page(["AAAUSDT"])
    page["result"]["list"].append({"symbol": "BBBUSDT"})                  # no status: shape changed
    res = ab.fetch_instruments(_ctx(Ledger()), "linear", client_factory=lambda: _paged([page], []))
    assert (res.ok, res.reason, res.format_failed) == (False, "source_unavailable", True)


def test_first_instruments_snapshot_is_baseline_only():
    cur = {"PEPEUSDT": {"status": "Trading", "base": "PEPE", "quote": "USDT", "launch_ms": 1, "delivery_ms": 0}}
    assert ab.diff(None, cur, "linear", "2026-12-09T12:00:00Z", complete=True) == []


def test_later_snapshot_emits_listing_and_delisting():
    prev = {"BTCUSDT": {"status": "Trading", "base": "BTC", "quote": "USDT", "launch_ms": 1, "delivery_ms": 0},
            "SUIUSDT": {"status": "Trading", "base": "SUI", "quote": "USDT", "launch_ms": 1, "delivery_ms": 0},
            "OLDUSDT": {"status": "Trading", "base": "OLD", "quote": "USDT", "launch_ms": 1, "delivery_ms": 0}}
    cur = {"BTCUSDT": prev["BTCUSDT"],
           "SUIUSDT": {"status": "Closed", "base": "SUI", "quote": "USDT", "launch_ms": 1,
                       "delivery_ms": 1765360800000},
           "PEPEUSDT": {"status": "Trading", "base": "PEPE", "quote": "USDT", "launch_ms": 1765274400000,
                        "delivery_ms": 0}}
    out = {r["title"]: r for r in ab.diff(prev, cur, "linear", "2026-12-09T12:00:00Z", complete=True)}
    assert set(out) == {"PEPEUSDT", "SUIUSDT", "OLDUSDT"}
    assert out["PEPEUSDT"]["category"] == "listing" and out["PEPEUSDT"]["published_at"] == "2025-12-09T10:00:00Z"
    assert out["PEPEUSDT"]["url"] == "https://www.bybit.com/trade/usdt/PEPEUSDT"
    assert out["SUIUSDT"]["category"] == "delisting" and out["SUIUSDT"]["scheduled_for"] == "2025-12-10T10:00:00Z"
    assert out["OLDUSDT"]["published_at"] == "2026-12-09T12:00:00Z" and out["OLDUSDT"]["scheduled_for"] is None
    assert out["PEPEUSDT"]["event_key"] != out["SUIUSDT"]["event_key"]


def test_incomplete_page_never_reads_a_missing_symbol_as_delisted():
    prev = {"OLDUSDT": {"status": "Trading", "base": "OLD", "quote": "USDT", "launch_ms": 1, "delivery_ms": 0}}
    assert ab.diff(prev, {}, "spot", "2026-12-09T12:00:00Z", complete=False) == []
    assert ab.merge_snapshot(prev, {}, complete=False) == prev


def test_spot_listing_links_the_spot_trade_page_and_uses_the_run_time():
    cur = {"PEPEUSDT": {"status": "Trading", "base": "PEPE", "quote": "USDT", "launch_ms": 0, "delivery_ms": 0}}
    (r,) = ab.diff({}, cur, "spot", "2026-12-09T12:00:00Z", complete=True)
    assert r["url"] == "https://www.bybit.com/en/trade/spot/PEPE/USDT" and r["published_at"] == "2026-12-09T12:00:00Z"


def test_every_reason_is_a_closed_code():
    assert set(ab.REASONS) <= PAIR_TRADING_CLOSED_CODES
