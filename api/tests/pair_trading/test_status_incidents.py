"""Service-status adapter (Phase 05a Step I2; CR-P05-1, CR-P05-4, PVL-05a-7): two shapes, same gate/ledger order."""
from __future__ import annotations

import json
from pathlib import Path

import httpx
import pytest

from api.data.pair_trading import budget, collector
from api.data.pair_trading import status_incidents as si
from api.data.supervisor_adapters import PAIR_TRADING_CLOSED_CODES

FIX = Path(__file__).parent / "fixtures" / "headlines"
NOW = 1796817600.0


class Ledger:
    def __init__(self, refuse=None):
        self.refuse, self.acquired, self.reports = refuse, [], []

    def acquire(self, host, weight, *, caller, timeout_s, clock=None, sleep=None):
        self.acquired.append(host)
        return budget.Refused(host, self.refuse, None) if self.refuse else budget.Grant(host, weight, caller, NOW)

    def report(self, host, *, used_weight_header, status, clock=None):
        self.reports.append((host, status))


def _approve(tmp_path, monkeypatch, *ids):
    rows = [{"id": sid, "label": sid, "family": "service-status", "hosts": [si.SOURCES[sid].host],
             "docs_url": None, "key_required": False, "phase": "05",
             "approval": {"status": "approved", "date": "2026-12-09", "record_ref": "test",
                          "scope": {"collect": True, "retain": True, "display": True, "retain_raw": False}},
             "stale_after_seconds": 900} for sid in ids]
    p = tmp_path / "sources-status.json"
    p.write_text(json.dumps({"sources": rows}))
    monkeypatch.setenv("PAIR_TRADING_SOURCES_PATH", str(p))


def _client(status=200, body=None, calls=None):
    def handler(request):
        if calls is not None:
            calls.append(request)
        return httpx.Response(status, json=body) if body is not None else httpx.Response(status, text="<html>")
    return httpx.Client(transport=httpx.MockTransport(handler))


def _ctx(ledger):
    return collector.Context(clock=lambda: NOW, sleep=lambda s: None, ledger=ledger)


def _fx(name):
    return json.loads((FIX / name).read_text())


def test_six_sources_two_shapes_one_host_each():
    assert {s: (v.host, v.shape) for s, v in si.SOURCES.items()} == {
        "status-kraken": ("status.kraken.com", "statuspage-v2"),
        "status-coinbase": ("status.coinbase.com", "statuspage-v2"),
        "status-solana": ("status.solana.com", "statuspage-v2"),
        "status-base": ("status.base.org", "statuspage-v2"),
        "status-arbitrum": ("status.arbitrum.io", "summary-v3-notices"),     # 05b Q-B7 probe shape
        "status-optimism": ("status.optimism.io", "summary-v3-notices")}
    assert si.SOURCES["status-kraken"].url == "https://status.kraken.com/api/v2/incidents.json"
    assert si.SOURCES["status-arbitrum"].url == "https://status.arbitrum.io/v3/summary.json"
    assert {s: v.coin_id for s, v in si.SOURCES.items() if v.coin_id} == {
        "status-solana": "solana", "status-arbitrum": "arbitrum", "status-optimism": "optimism"}


def test_statuspage_shape_projects_the_allow_list_only(tmp_path, monkeypatch):
    _approve(tmp_path, monkeypatch, "status-kraken")
    ledger, calls = Ledger(), []
    res = si.fetch(_ctx(ledger), "status-kraken", client_factory=lambda: _client(200, _fx("status_incidents_v2.json"),
                                                                                calls))
    assert res.ok and res.requests == 1 and ledger.acquired == ["status.kraken.com"]
    assert (res.status, res.body_keys) == (200, ("incidents", "page"))
    assert ledger.reports == [("status.kraken.com", 200)] and str(calls[0].url).endswith("/api/v2/incidents.json")
    first = res.records[0]
    assert first == {"title": "Delayed SOL withdrawals", "url": "https://stspg.io/abc1",
                     "published_at": "2026-12-09T10:00:00Z", "updated_at": "2026-12-09T10:10:00Z",
                     "source_state": "investigating, minor"}
    assert "BODY TEXT" not in json.dumps(res.records) and len(res.records) == 2


def test_summary_v3_notices_shape_from_the_05b_probe(tmp_path, monkeypatch):
    _approve(tmp_path, monkeypatch, "status-arbitrum")
    res = si.fetch(_ctx(Ledger()), "status-arbitrum",
                   client_factory=lambda: _client(200, _fx("status_summary_v3.json")))
    assert res.ok and res.body_keys == ("generalNotices", "page")
    assert res.records == [
        {"title": "Sequencer delays", "url": "https://status.arbitrum.io/notice/gn1",
         "published_at": "2026-12-09T09:00:00Z", "updated_at": "2026-12-09T09:30:00Z", "source_state": "HASISSUES"},
        {"title": "Bridge maintenance", "url": "https://status.arbitrum.io", "published_at": "2026-12-08T10:00:00Z",
         "updated_at": None, "source_state": "HASISSUES"}]
    assert "never stored" not in repr(res.records)


def test_notice_link_must_be_http(tmp_path, monkeypatch):
    # EVL-05b-2: the notice link becomes an outbound href; a non-http link falls back to the page's own link.
    _approve(tmp_path, monkeypatch, "status-arbitrum")
    body = {"page": {"url": "https://status.arbitrum.io", "status": "UP"}, "generalNotices": [
        {"id": "1", "name": "n", "url": "javascript:alert(1)", "createdAt": "2026-12-09T09:00:00Z"}]}
    res = si.fetch(_ctx(Ledger()), "status-arbitrum", client_factory=lambda: _client(200, body))
    assert res.ok and res.records[0]["url"] == "https://status.arbitrum.io"


def test_the_research_active_incidents_shape_is_no_longer_assumed(tmp_path, monkeypatch):
    _approve(tmp_path, monkeypatch, "status-arbitrum")
    body = {"page": {"url": "https://status.arbitrum.io"}, "activeIncidents": [
        {"name": "x", "started": "2026-12-09T09:00:00Z", "url": "https://status.arbitrum.io/i"}]}
    res = si.fetch(_ctx(Ledger()), "status-arbitrum", client_factory=lambda: _client(200, body))
    assert (res.ok, res.format_failed) == (False, True)


def test_page_only_body_like_optimism_is_a_format_failure(tmp_path, monkeypatch):
    _approve(tmp_path, monkeypatch, "status-optimism")
    body = {"page": {"name": "OP", "url": "https://status.optimism.io", "status": "UP"}}
    res = si.fetch(_ctx(Ledger()), "status-optimism", client_factory=lambda: _client(200, body))
    assert (res.ok, res.format_failed) == (False, True)


def test_no_request_without_approval_or_budget(tmp_path, monkeypatch):
    _approve(tmp_path, monkeypatch)
    calls, made = [], []
    res = si.fetch(_ctx(Ledger()), "status-base", client_factory=lambda: made.append(1))
    assert (res.reason, res.requests, made) == ("source_not_approved", 0, [])
    _approve(tmp_path, monkeypatch, "status-base")
    res = si.fetch(_ctx(Ledger("share-exhausted")), "status-base", client_factory=lambda: _client(calls=calls))
    assert (res.reason, res.requests, calls) == ("budget_exhausted", 0, [])


@pytest.mark.parametrize("sid,body", [("status-kraken", {"page": {}, "incidents": "nope"}),
                                      ("status-kraken", {"activeIncidents": []}),
                                      ("status-optimism", {"incidents": []}),
                                      ("status-optimism", None)])
def test_unknown_shape_is_unavailable_with_a_closed_reason(tmp_path, monkeypatch, sid, body):
    _approve(tmp_path, monkeypatch, sid)
    res = si.fetch(_ctx(Ledger()), sid, client_factory=lambda: _client(200, body))
    assert (res.ok, res.reason, res.format_failed, res.records) == (False, "source_unavailable", True, [])


def test_rate_limit_is_reported(tmp_path, monkeypatch):
    _approve(tmp_path, monkeypatch, "status-solana")
    ledger = Ledger()
    res = si.fetch(_ctx(ledger), "status-solana", client_factory=lambda: _client(429, {}))
    assert res.reason == "rate_limited" and ledger.reports == [("status.solana.com", 429)] and not res.format_failed


def test_every_reason_is_a_closed_code():
    assert set(si.REASONS) <= PAIR_TRADING_CLOSED_CODES
