"""XML feed adapters (Phase 05b step 3; CR-P05-11, -13, -15, -17): gate -> ledger -> one request -> report."""
from __future__ import annotations

import json
import logging

import httpx
import pytest

from api.data.pair_trading import budget, collector, headline_store
from api.data.pair_trading import headlines_feeds as hf
from api.data.pair_trading import headlines_xml as hx
from api.data.supervisor_adapters import PAIR_TRADING_CLOSED_CODES

NOW = 1796817600.0
FAKE_UA = "TestAgent/1.0 contact-redacted"
RSS = (b"<rss version='2.0'><channel><item><title>Fed issues statement</title>"
       b"<link>https://www.federalreserve.gov/newsevents/pressreleases/a.htm</link>"
       b"<pubDate>Mon, 07 Dec 2026 14:30:00 GMT</pubDate><description>body</description></item></channel></rss>")
ATOM = (b"<feed xmlns='http://www.w3.org/2005/Atom'><entry><id>i1</id><title>v1.0</title>"
        b"<link rel='alternate' href='https://github.com/bitcoin/bitcoin/releases/tag/v1.0'/>"
        b"<updated>2026-12-01T10:00:00Z</updated><content>notes</content></entry></feed>")


@pytest.fixture(autouse=True)
def _iso(isolated_cache):
    return isolated_cache


class Ledger:
    def __init__(self, refuse=None):
        self.refuse, self.acquired, self.reports = refuse, [], []

    def acquire(self, host, weight, *, caller, timeout_s, clock=None, sleep=None):
        self.acquired.append((host, caller))
        return budget.Refused(host, self.refuse, None) if self.refuse else budget.Grant(host, weight, caller, NOW)

    def report(self, host, *, used_weight_header, status, clock=None):
        self.reports.append((host, status))


def _approve(tmp_path, monkeypatch, *ids, status="approved"):
    rows = [{"id": sid, "label": sid, "family": "headlines", "hosts": [hf.FEEDS[sid].host], "docs_url": None,
             "key_required": False, "phase": "05",
             "approval": {"status": status, "date": "2026-12-09" if status == "approved" else None,
                          "record_ref": "test" if status == "approved" else None,
                          "scope": {"collect": status == "approved", "retain": status == "approved",
                                    "display": status == "approved", "retain_raw": False}},
             "stale_after_seconds": 900} for sid in ids]
    p = tmp_path / "sources-feeds.json"
    p.write_text(json.dumps({"sources": rows}))
    monkeypatch.setenv("PAIR_TRADING_SOURCES_PATH", str(p))


def _client(status=200, body=RSS, calls=None, headers=None):
    def handler(request):
        if calls is not None:
            calls.append(request)
        return httpx.Response(status, content=body, headers=headers or {})
    return lambda: httpx.Client(transport=httpx.MockTransport(handler))


def _ctx(ledger):
    return collector.Context(clock=lambda: NOW, sleep=lambda s: None, ledger=ledger)


def test_feed_table_hosts_lanes_and_final_repo_list():
    assert {s: (f.host, f.lane) for s, f in hf.FEEDS.items()} == {
        "sec-press": ("www.sec.gov", "official"), "sec-filings": ("www.sec.gov", "official"),
        "fed-press": ("www.federalreserve.gov", "official"), "fed-speeches": ("www.federalreserve.gov", "official"),
        "cftc-press": ("www.cftc.gov", "official"), "bls-latest": ("www.bls.gov", "official"),
        "ecb-press": ("www.ecb.europa.eu", "official"), "rekt-news": ("rekt.news", "publisher"),
        "github-releases": ("github.com", "protocol")}
    assert hf.REPOS == ("bitcoin/bitcoin", "ethereum/go-ethereum", "anza-xyz/agave", "OffchainLabs/nitro",
                        "MystenLabs/sui", "near/nearcore", "ava-labs/avalanchego", "IntersectMBO/cardano-node",
                        "paritytech/polkadot-sdk", "smartcontractkit/chainlink")
    assert len(hf.FEEDS["github-releases"].urls) == 10
    assert {s for s, f in hf.FEEDS.items() if f.needs_ua} == {"sec-press", "sec-filings", "cftc-press", "bls-latest"}
    assert all(u.startswith("https://") for f in hf.FEEDS.values() for u in f.urls)


def test_pending_source_gets_no_client_and_sends_nothing(tmp_path, monkeypatch):
    _approve(tmp_path, monkeypatch, "fed-press", status="pending")
    ledger, calls = Ledger(), []
    res = hf.fetch(_ctx(ledger), "fed-press", client_factory=_client(calls=calls))
    assert (res.ok, res.reason, res.requests) == (False, "source_not_approved", 0)
    assert calls == [] and ledger.acquired == []


def test_budget_refusal_sends_nothing(tmp_path, monkeypatch):
    _approve(tmp_path, monkeypatch, "fed-press")
    ledger, calls = Ledger(refuse="halted"), []
    res = hf.fetch(_ctx(ledger), "fed-press", client_factory=_client(calls=calls))
    assert (res.ok, res.reason, res.requests) == (False, "halted", 0) and calls == [] and ledger.reports == []


def test_success_projects_allow_list_and_reports_in_finally(tmp_path, monkeypatch):
    _approve(tmp_path, monkeypatch, "fed-press")
    ledger, calls = Ledger(), []
    res = hf.fetch(_ctx(ledger), "fed-press", client_factory=_client(calls=calls, headers={"ETag": '"e1"'}))
    assert res.ok and res.requests == 1 and ledger.acquired == [("www.federalreserve.gov", "fed-press")]
    assert ledger.reports == [("www.federalreserve.gov", 200)]
    assert res.records == [{"title": "Fed issues statement", "url": "https://www.federalreserve.gov/newsevents/"
                            "pressreleases/a.htm", "published_at": "2026-12-07T14:30:00Z", "source_tags": []}]
    assert "body" not in json.dumps(res.records)
    assert headline_store.read_validators("fed-press") == {hf.FEEDS["fed-press"].urls[0]: {"etag": '"e1"'}}


def test_report_runs_even_when_the_request_raises(tmp_path, monkeypatch):
    _approve(tmp_path, monkeypatch, "fed-press")
    ledger = Ledger()

    def boom(request):
        raise httpx.ConnectError("down")
    res = hf.fetch(_ctx(ledger), "fed-press",
                   client_factory=lambda: httpx.Client(transport=httpx.MockTransport(boom)))
    assert (res.ok, res.reason) == (False, "network_error") and ledger.reports == [("www.federalreserve.gov", 0)]


def test_304_parses_nothing_and_keeps_validators(tmp_path, monkeypatch):
    _approve(tmp_path, monkeypatch, "fed-press")
    url = hf.FEEDS["fed-press"].urls[0]
    headline_store.write_validators("fed-press", {url: {"etag": '"e1"', "last_modified": "Mon, 07 Dec 2026"}})
    calls = []
    res = hf.fetch(_ctx(Ledger()), "fed-press", client_factory=_client(304, b"", calls))
    assert res.ok and res.records == [] and res.requests == 1
    assert calls[0].headers["if-none-match"] == '"e1"' and calls[0].headers["if-modified-since"] == "Mon, 07 Dec 2026"
    assert headline_store.read_validators("fed-press") == {url: {"etag": '"e1"', "last_modified": "Mon, 07 Dec 2026"}}


@pytest.mark.parametrize("status,reason", [(403, "halted"), (429, "rate_limited"), (404, "http_4xx"),
                                           (503, "http_5xx")])
def test_error_status_is_reported_to_the_ledger(tmp_path, monkeypatch, status, reason):
    _approve(tmp_path, monkeypatch, "rekt-news")
    ledger = Ledger()
    res = hf.fetch(_ctx(ledger), "rekt-news", client_factory=_client(status, b""))
    assert (res.ok, res.reason) == (False, reason) and ledger.reports == [("rekt.news", status)]
    assert res.reason in PAIR_TRADING_CLOSED_CODES


def test_ua_from_env_is_sent_and_never_stored_or_logged(tmp_path, monkeypatch, caplog, isolated_cache):
    _approve(tmp_path, monkeypatch, "sec-press")
    monkeypatch.setenv(hf.UA_ENV, FAKE_UA)
    calls = []
    caplog.set_level(logging.DEBUG)
    res = hf.fetch(_ctx(Ledger()), "sec-press", client_factory=_client(calls=calls, headers={"ETag": "x"}))
    assert res.ok and calls[0].headers["user-agent"] == FAKE_UA
    bad = hf.fetch(_ctx(Ledger()), "sec-press", client_factory=_client(body=b"<!DOCTYPE x><rss/>"))
    assert not bad.ok
    assert FAKE_UA not in caplog.text and FAKE_UA not in repr(res) and FAKE_UA not in repr(bad)
    for p in isolated_cache.rglob("*"):
        if p.is_file():
            assert FAKE_UA not in p.read_text(encoding="utf-8", errors="ignore")


def test_missing_ua_sends_nothing(tmp_path, monkeypatch):
    _approve(tmp_path, monkeypatch, "bls-latest")
    monkeypatch.delenv(hf.UA_ENV, raising=False)
    ledger, calls = Ledger(), []
    res = hf.fetch(_ctx(ledger), "bls-latest", client_factory=_client(calls=calls))
    assert (res.ok, res.reason, res.requests, res.cause) == (False, "source_unavailable", 0, hf.UA_MISSING)
    assert calls == [] and ledger.acquired == []


def test_non_sec_host_carries_no_declared_ua(tmp_path, monkeypatch):
    _approve(tmp_path, monkeypatch, "ecb-press")
    monkeypatch.setenv(hf.UA_ENV, FAKE_UA)
    calls = []
    hf.fetch(_ctx(Ledger()), "ecb-press", client_factory=_client(calls=calls))
    assert calls[0].headers.get("user-agent") != FAKE_UA


@pytest.mark.parametrize("body,cause", [(b"<!DOCTYPE r [<!ENTITY a 'b'>]><rss/>", hx.HAS_DOCTYPE),
                                        (b"<html/>", hx.FORMAT)])
def test_bad_body_is_format_failure_with_a_closed_reason(tmp_path, monkeypatch, body, cause):
    _approve(tmp_path, monkeypatch, "ecb-press")
    res = hf.fetch(_ctx(Ledger()), "ecb-press", client_factory=_client(body=body))
    assert (res.ok, res.reason, res.format_failed, res.cause) == (False, "source_unavailable", True, cause)


def test_oversize_by_content_length_or_stream_is_rejected(tmp_path, monkeypatch):
    _approve(tmp_path, monkeypatch, "ecb-press")
    big = b"<rss>" + b" " * (hx.MAX_FEED_BYTES + 10) + b"</rss>"
    res = hf.fetch(_ctx(Ledger()), "ecb-press", client_factory=_client(body=big))
    assert (res.ok, res.cause) == (False, hx.TOO_LARGE)

    def streamed(request):
        return httpx.Response(200, stream=httpx.ByteStream(big))     # no Content-Length check path
    res = hf.fetch(_ctx(Ledger()), "ecb-press",
                   client_factory=lambda: httpx.Client(transport=httpx.MockTransport(streamed)))
    assert (res.ok, res.cause) == (False, hx.TOO_LARGE)


def test_oversize_stops_reading_at_the_cap():
    # EVL-05b mutation survivors: the adapter must stop at Content-Length or at the cap, not read everything.
    pulled = []

    class Endless(httpx.SyncByteStream):
        def __iter__(self):
            for _ in range(hx.MAX_FEED_BYTES // 65536 + 50):
                pulled.append(1)
                yield b" " * 65536

    with pytest.raises(hx.FeedRejected):
        hf._read_capped(httpx.Response(200, stream=Endless()))
    assert len(pulled) <= hx.MAX_FEED_BYTES // 65536 + 1
    pulled.clear()
    with pytest.raises(hx.FeedRejected):
        hf._read_capped(httpx.Response(200, headers={"content-length": str(hx.MAX_FEED_BYTES + 1)},
                                       stream=Endless()))
    assert pulled == []


def test_github_releases_one_budgeted_request_per_repo_with_repo_source_tag(tmp_path, monkeypatch):
    _approve(tmp_path, monkeypatch, "github-releases")
    ledger = Ledger()
    res = hf.fetch(_ctx(ledger), "github-releases", client_factory=_client(body=ATOM))
    n = hf.per_run(hf.FEEDS["github-releases"])
    assert res.ok and res.requests == n and len(ledger.acquired) == len(ledger.reports) == n
    assert [r["source_tags"][0] for r in res.records] == list(hf.REPOS[:n])


def test_a_rate_limit_stops_the_remaining_repos(tmp_path, monkeypatch):
    _approve(tmp_path, monkeypatch, "github-releases")
    ledger = Ledger()
    res = hf.fetch(_ctx(ledger), "github-releases", client_factory=_client(429, b""))
    assert (res.ok, res.reason, res.requests) == (False, "rate_limited", 1)


def _real_ledger_ctx():
    t = [NOW]

    def sleep(s):
        t[0] += s
    return collector.Context(clock=lambda: t[0], sleep=sleep, ledger=budget), t


def test_github_releases_rotate_within_the_real_github_share(tmp_path, monkeypatch):
    """10 repos against the 6-per-60 s github.com share: one run never waits past the acquire timeout; it reads
    a slice from a persisted cursor, and two runs 900 s apart cover every repo with the right source tag."""
    _approve(tmp_path, monkeypatch, "github-releases")
    share = budget.load_shares()["github.com"].windows[0].share
    assert len(hf.FEEDS["github-releases"].urls) > share
    seen = []
    for run in range(2):
        ctx, t = _real_ledger_ctx()
        t[0] = NOW + 900 * run
        calls = []
        res = hf.fetch(ctx, "github-releases", client_factory=_client(body=ATOM, calls=calls))
        assert res.ok and res.reason == "" and 0 < res.requests < share
        assert [str(c.url) for c in calls] == [u for u in hf.FEEDS["github-releases"].urls if str(u) in
                                               {str(c.url) for c in calls}]
        for c, r in zip(calls, res.records):
            assert r["source_tags"] == [hf.REPOS[hf.FEEDS["github-releases"].urls.index(str(c.url))]]
        seen += [str(c.url) for c in calls]
    assert sorted(seen) == sorted(hf.FEEDS["github-releases"].urls)


def test_rotation_cursor_resumes_at_the_url_a_stop_interrupted(tmp_path, monkeypatch):
    _approve(tmp_path, monkeypatch, "github-releases")
    urls = hf.FEEDS["github-releases"].urls
    n = hf.per_run(hf.FEEDS["github-releases"])
    hf.fetch(_ctx(Ledger()), "github-releases", client_factory=_client(body=ATOM))
    calls = []
    hf.fetch(_ctx(Ledger()), "github-releases", client_factory=_client(429, b"", calls=calls))
    assert [str(c.url) for c in calls] == [urls[n]]
    calls = []
    hf.fetch(_ctx(Ledger()), "github-releases", client_factory=_client(body=ATOM, calls=calls))
    assert [str(c.url) for c in calls] == list(urls[n:2 * n])
