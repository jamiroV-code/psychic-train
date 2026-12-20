"""JSON headline sources (Phase 05b step 4; CR-P05-11, -13, PVL-05b-8): recorded shapes, ratings dropped."""
from __future__ import annotations

import json

import httpx
import pytest

from api.data.pair_trading import budget, collector
from api.data.pair_trading import headlines_json as hj

NOW = 1796817600.0

GDELT = {"articles": [
    {"url": "https://news.example/a", "url_mobile": "", "title": "Bitcoin ETF flows rise", "seendate": "20261209T114500Z",
     "socialimage": "https://news.example/i.png", "domain": "news.example", "language": "English",
     "sourcecountry": "United States", "tone": -2.5},
    {"url": "javascript:x", "title": "bad link", "seendate": "20261209T114500Z", "domain": "x"}]}
ADVISORIES = [{"ghsa_id": "GHSA-aaaa-bbbb-cccc", "summary": "Overflow in go-ethereum p2p",
               "description": "long text", "html_url": "https://github.com/advisories/GHSA-aaaa-bbbb-cccc",
               "published_at": "2026-12-08T10:00:00Z", "severity": "critical", "cvss": {"score": 9.8},
               "cwes": [{"cwe_id": "CWE-190"}],
               "vulnerabilities": [{"package": {"ecosystem": "go", "name": "github.com/ethereum/go-ethereum"}}]}]
SNAPSHOT = {"data": {"proposals": [
    {"id": "0xabc", "title": "Aave: risk parameter update", "space": {"id": "aave.eth"}, "created": 1796810000,
     "start": 1796810000, "end": 1797000000, "state": "active", "link": "https://snapshot.box/#/aave.eth/proposal/0xabc",
     "scores": [1, 2], "votes": 99, "body": "long"}]}}


class Ledger:
    def __init__(self):
        self.acquired, self.reports = [], []

    def acquire(self, host, weight, *, caller, timeout_s, clock=None, sleep=None):
        self.acquired.append(host)
        return budget.Grant(host, weight, caller, NOW)

    def report(self, host, *, used_weight_header, status, clock=None):
        self.reports.append((host, status))


@pytest.fixture
def approve(tmp_path, monkeypatch):
    def go(*ids):
        rows = [{"id": sid, "label": sid, "family": "headlines", "hosts": [hj.SOURCES[sid].host], "docs_url": None,
                 "key_required": False, "phase": "05",
                 "approval": {"status": "approved", "date": "2026-12-09", "record_ref": "test",
                              "scope": {"collect": True, "retain": True, "display": True, "retain_raw": False}},
                 "stale_after_seconds": 900} for sid in ids]
        p = tmp_path / "sources-json.json"
        p.write_text(json.dumps({"sources": rows}))
        monkeypatch.setenv("PAIR_TRADING_SOURCES_PATH", str(p))
    return go


def _client(status=200, body=None, calls=None, headers=None, raw=None):
    def handler(request):
        if calls is not None:
            calls.append(request)
        content = raw if raw is not None else json.dumps(body).encode() if body is not None else b""
        return httpx.Response(status, content=content, headers=headers or {})
    return lambda: httpx.Client(transport=httpx.MockTransport(handler))


def _ctx(ledger):
    return collector.Context(clock=lambda: NOW, sleep=lambda s: None, ledger=ledger)


def test_source_table():
    assert {s: (v.host, v.lane) for s, v in hj.SOURCES.items()} == {
        "gdelt-crypto": ("api.gdeltproject.org", "publisher"),
        "github-advisories": ("api.github.com", "protocol"),
        "snapshot-governance": ("hub.snapshot.org", "protocol"),
        "sec-submissions": ("data.sec.gov", "official")}
    assert hj.SPACES == ("aave.eth", "uniswapgovernance.eth", "arbitrumfoundation.eth",
                         "ethenagovernance.eth", "etherfi-dao.eth", "morpho.eth", "bitdao.eth")
    assert hj.CIKS == ()                                                     # Q-B10: no CIK named, no job


def test_gdelt_keeps_title_url_time_domain_only(approve):
    approve("gdelt-crypto")
    ledger, calls = Ledger(), []
    res = hj.fetch(_ctx(ledger), "gdelt-crypto", client_factory=_client(body=GDELT, calls=calls))
    assert res.ok and res.records == [{"title": "Bitcoin ETF flows rise", "url": "https://news.example/a",
                                       "published_at": "2026-12-09T11:45:00Z", "source_tags": [],
                                       "domain": "news.example"}]
    q = calls[0].url.params
    assert q["mode"] == "artlist" and q["format"] == "json" and q["maxrecords"] == "75" and q["timespan"] == hj.GDELT_TIMESPAN != "15min"
    assert "sourcelang:english" in q["query"] and "cryptocurrency" in q["query"]
    assert ledger.reports == [("api.gdeltproject.org", 200)]


# S9 (2026-12-12): GDELT answers a window with no matching article with HTTP 200 and `{}` (no `articles` key);
# that is an empty result, not a rejected body.
def test_gdelt_empty_window_is_ok_with_no_records(approve):
    approve("gdelt-crypto")
    res = hj.fetch(_ctx(Ledger()), "gdelt-crypto", client_factory=_client(raw=b"{}\n"))
    assert (res.ok, res.records, res.format_failed) == (True, [], False)


def test_gdelt_raw_control_character_in_a_title_is_read(approve):
    approve("gdelt-crypto")
    raw = (b'{"articles": [{"url": "https://news.example/a", "title": "Bitcoin\tETF flows rise", '
           b'"seendate": "20261209T114500Z", "domain": "news.example"}]}')
    res = hj.fetch(_ctx(Ledger()), "gdelt-crypto", client_factory=_client(raw=raw))
    assert res.ok and [r["url"] for r in res.records] == ["https://news.example/a"]


def test_advisory_rating_and_text_dropped_before_storage(approve):
    approve("github-advisories")
    res = hj.fetch(_ctx(Ledger()), "github-advisories", client_factory=_client(body=ADVISORIES))
    (rec,) = res.records
    assert rec == {"title": "Overflow in go-ethereum p2p", "url": "https://github.com/advisories/GHSA-aaaa-bbbb-cccc",
                   "published_at": "2026-12-08T10:00:00Z", "source_tags": ["github.com/ethereum/go-ethereum"]}
    for word in ("critical", "9.8", "CWE", "long text"):
        assert word not in json.dumps(res.records)


def test_github_retry_after_is_reported(approve):
    approve("github-advisories")
    ledger = Ledger()
    res = hj.fetch(_ctx(ledger), "github-advisories",
                   client_factory=_client(429, headers={"Retry-After": "120"}))
    assert (res.ok, res.reason, res.retry_after_s) == (False, "rate_limited", 120)
    assert ledger.reports == [("api.github.com", 429)]


def _per_space(calls=None, fail=None):
    """Answers each Snapshot request with one proposal of the space it asked for; `fail` maps space -> status."""
    def handler(request):
        if calls is not None:
            calls.append(request)
        space = json.loads(request.content)["variables"]["space"]
        if fail and space in fail:
            return httpx.Response(fail[space], content=b"")
        p = {**SNAPSHOT["data"]["proposals"][0], "id": f"0x{space}", "space": {"id": space},
             "link": f"https://snapshot.box/#/{space}/proposal/0x1"}
        return httpx.Response(200, content=json.dumps({"data": {"proposals": [p]}}).encode())
    return lambda: httpx.Client(transport=httpx.MockTransport(handler))


def _spaces_sent(calls) -> list[str]:
    return [json.loads(c.content)["variables"]["space"] for c in calls]


def test_snapshot_one_request_per_reviewed_space_and_allow_list(approve):
    approve("snapshot-governance")
    calls = []
    res = hj.fetch(_ctx(Ledger()), "snapshot-governance", client_factory=_per_space(calls))
    assert all(c.method == "POST" and str(c.url) == "https://hub.snapshot.org/graphql" for c in calls)
    assert _spaces_sent(calls) == list(hj.SPACES) and res.requests == len(hj.SPACES)
    q = json.loads(calls[0].content)["query"]
    assert "first: 50" in q and "where: {space: $space}" in q and 'orderDirection: desc' in q
    assert "scores" not in q and "votes" not in q and "body" not in q
    assert [r["source_tags"] for r in res.records] == [[s] for s in hj.SPACES]
    rec = res.records[0]
    assert rec["source_state"] == "active" and rec["published_at"] == "2026-12-09T09:53:20Z" and rec["ends_at"]
    assert "scores" not in rec and "votes" not in rec and "body" not in rec


def _real_ledger_ctx(at: float):
    t = [at]

    def sleep(s):
        t[0] += s
    return collector.Context(clock=lambda: t[0], sleep=sleep, ledger=budget), t


def test_snapshot_burst_stays_inside_the_share_and_rotation_covers_every_space(approve, monkeypatch):
    """25 spaces against the 10-per-60 s hub.snapshot.org share: a run sends at most share - 1 requests (one slot
    left for other callers), never waits past the acquire timeout, and ceil(25 / 9) runs 300 s apart read every
    space exactly once; the cursor is the only state carried between runs (a new process reads it back)."""
    approve("snapshot-governance")
    spaces = tuple(f"space{i:02d}.eth" for i in range(25))
    monkeypatch.setattr(hj, "SPACES", spaces)
    share = budget.load_shares()["hub.snapshot.org"].windows[0].share
    assert hj.snapshot_burst() == share - 1 < len(spaces)
    seen: list[str] = []
    runs = -(-len(spaces) // (share - 1))
    for run in range(runs):
        ctx, t = _real_ledger_ctx(NOW + 300 * run)
        calls = []
        res = hj.fetch(ctx, "snapshot-governance", client_factory=_per_space(calls))
        assert res.ok and 0 < res.requests <= share - 1
        assert t[0] - (NOW + 300 * run) < 30                     # no wait near the 30 s acquire timeout
        seen += _spaces_sent(calls)
    assert sorted(seen[:len(spaces)]) == sorted(spaces)          # one full cycle reads each space once, in order
    assert seen[len(spaces):] == list(spaces[:len(seen) - len(spaces)])   # the next cycle starts again at the top


def test_snapshot_fewer_spaces_than_the_share_read_all_each_run(approve):
    approve("snapshot-governance")
    for _ in range(2):
        calls = []
        hj.fetch(_ctx(Ledger()), "snapshot-governance", client_factory=_per_space(calls))
        assert _spaces_sent(calls) == list(hj.SPACES)


def test_snapshot_cursor_resumes_at_the_space_a_rate_limit_stopped(approve, monkeypatch):
    approve("snapshot-governance")
    spaces = tuple(f"space{i:02d}.eth" for i in range(20))
    monkeypatch.setattr(hj, "SPACES", spaces)
    n = hj.snapshot_burst()
    calls = []
    hj.fetch(_ctx(Ledger()), "snapshot-governance", client_factory=_per_space(calls))
    assert _spaces_sent(calls) == list(spaces[:n])
    calls = []
    res = hj.fetch(_ctx(Ledger()), "snapshot-governance",
                   client_factory=_per_space(calls, fail={spaces[n + 2]: 429}))
    assert (res.ok, res.reason) == (False, "rate_limited")
    assert _spaces_sent(calls) == list(spaces[n:n + 3]) and len(res.records) == 2   # read before the stop: kept
    calls = []
    hj.fetch(_ctx(Ledger()), "snapshot-governance", client_factory=_per_space(calls))
    assert _spaces_sent(calls)[0] == spaces[n + 2]


@pytest.mark.parametrize("sid,body", [("gdelt-crypto", {"nope": []}), ("github-advisories", {"message": "x"}),
                                      ("snapshot-governance", {"errors": [{"message": "x"}]}),
                                      ("gdelt-crypto", "Unexpected error")])
def test_unknown_shape_is_format_failure(approve, sid, body):
    approve(sid)
    res = hj.fetch(_ctx(Ledger()), sid, client_factory=_client(body=body))
    assert (res.ok, res.reason, res.format_failed, res.cause) == (False, "unexpected_format", True, hj.FORMAT)


# S9 review: GDELT throttles with HTTP 200 and a plain-text notice; that is a rate limit (429 handling), not a format.
@pytest.mark.parametrize("raw", [b"Please limit requests to one every 5 seconds.\n", b"PLEASE LIMIT REQUESTS"])
def test_gdelt_rate_limit_text_on_200_is_rate_limited(approve, raw):
    approve("gdelt-crypto")
    res = hj.fetch(_ctx(Ledger()), "gdelt-crypto", client_factory=_client(raw=raw))
    assert (res.ok, res.reason, res.format_failed, res.cause, res.status) == (False, "rate_limited", False, "", 200)


def test_gdelt_title_quoting_the_notice_is_an_item_not_a_rate_limit(approve):
    approve("gdelt-crypto")
    body = {"articles": [{**GDELT["articles"][0], "title": "Exchange says: please limit requests"}]}
    res = hj.fetch(_ctx(Ledger()), "gdelt-crypto", client_factory=_client(body=body))
    assert res.ok and [r["title"] for r in res.records] == ["Exchange says: please limit requests"]


def test_gdelt_200_notice_backs_it_off_for_an_hour_then_recovers(approve):
    from api.data.pair_trading import headline_store, headlines_jobs

    approve("gdelt-crypto")
    t, bodies, calls, st = [NOW], [b"Please limit requests to one every 5 seconds."], [], []
    fetch = lambda c: hj.fetch(c, "gdelt-crypto", client_factory=_client(raw=bodies[-1], calls=calls))  # noqa: E731
    ctx = collector.Context(clock=lambda: t[0], sleep=lambda s: None, ledger=Ledger(),
                            record_status=lambda sid, **kw: st.append(kw["reason"] if not kw["ok"] else "ok"),
                            fetchers={"gdelt-crypto": fetch})
    job = next(j for j in headlines_jobs.collector_jobs() if j.name == "gdelt-crypto")
    assert not job.run(ctx).ok and headline_store.disabled("gdelt-crypto")["reason"] == "rate_limited"
    held = headlines_jobs.BACKOFF_FIRST_S - headlines_jobs.BACKOFF_SLACK_S   # over before the next hourly run
    t[0] = NOW + held - 1
    assert job.run(ctx).notice and len(calls) == 1
    t[0], bodies[-1] = NOW + held, json.dumps(GDELT).encode()
    assert job.run(ctx).ok and len(calls) == 2
    assert st == ["rate_limited", "rate_limited", "ok"]


def test_sec_submissions_shape():
    body = {"cik": "1", "name": "Trust", "filings": {"recent": {
        "accessionNumber": ["0001-26-000001"], "form": ["8-K"], "filingDate": ["2026-12-08"],
        "primaryDocument": ["d.htm"]}}}
    (rec,) = hj.SHAPES["sec-submissions"](body)
    assert rec["title"] == "Trust: 8-K" and rec["published_at"] == "2026-12-08T00:00:00Z"
    assert rec["url"] == "https://www.sec.gov/Archives/edgar/data/1/000126000001/d.htm"
    assert hj.SHAPES["sec-submissions"]({"filings": {}}) is None


# 19-12-26: GDELT answers "Timespan is too short." (HTTP 200, text/html) to a 15-minute window; the request must not
# ask for one, and that answer stays a rejected body (the 24 h latch), never an empty result.
def test_gdelt_window_is_not_the_refused_15_minutes():
    assert hj.GDELT_TIMESPAN == "1d" and hj.GDELT_TIMEOUT_S > 25


def test_gdelt_default_client_uses_the_longer_timeout(approve, monkeypatch):
    approve("gdelt-crypto")
    seen = []

    def fake_gated_fetch(ctx, source_id, host, url, *, client_factory=None, **kw):
        seen.append(client_factory().timeout.read)
        return hj.hf.Got(False, hj.ab.RATE_LIMITED, 0)
    monkeypatch.setattr(hj.hf, "gated_fetch", fake_gated_fetch)
    hj.fetch(_ctx(Ledger()), "gdelt-crypto")
    assert seen == [hj.GDELT_TIMEOUT_S]


def test_gdelt_timespan_refusal_is_a_rejected_body(approve):
    approve("gdelt-crypto")
    res = hj.fetch(_ctx(Ledger()), "gdelt-crypto", client_factory=_client(raw=b"Timespan is too short.\n"))
    assert (res.ok, res.format_failed) == (False, True)
