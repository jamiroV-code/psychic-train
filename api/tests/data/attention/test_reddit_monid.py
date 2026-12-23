"""Reddit through Monid (Q6 B): resumable subreddit sweep, distinct hashed authors per coin, written once complete."""

from __future__ import annotations

import json
from datetime import date, datetime, timezone

import httpx
import pytest

from api.data.attention import reddit_monid, store
from api.data.attention.web_queries import Queries
from api.tests.network_guard import deny_network
from api.tests.p1b_support import FakeClock, approve_rows

TODAY = date(2026, 12, 21)
DAY = date(2026, 12, 20)
NOW = datetime(2026, 12, 21, 2, 0, tzinfo=timezone.utc)
T_IN = "2026-12-20T12:00:00.000Z"   # the free tool's postedAt (ISO, UTC)
T_OLD = "2026-12-19T12:00:00.000Z"


@pytest.fixture(autouse=True)
def _no_network(monkeypatch):
    deny_network(monkeypatch)


def _queries():
    from api.data.attention import web_queries
    return Queries(web_queries.load_runtime_merged().config, ("CryptoCurrency",), {"reddit_web": frozenset({"SKY"})},
                   {"BTC": {"name": "Bitcoin"}, "SOL": {"name": "Solana"}, "SKY": {"name": "Sky"}})


def _posts(sub):
    return [
        {"id": f"{sub}1", "author": {"handle": "alice"}, "title": "Bitcoin breaking out", "postedAt": T_IN},
        {"id": f"{sub}2", "author": {"handle": "bob"}, "title": "why $BTC and Solana", "postedAt": T_IN},
        {"id": f"{sub}3", "author": {"handle": "alice"}, "title": "", "text": "more bitcoin", "postedAt": T_IN},
        {"id": f"{sub}4", "author": {"handle": "carol"}, "title": "bitcoin yesterday", "postedAt": T_OLD},
        {"id": f"{sub}5", "author": {"handle": "[deleted]"}, "title": "bitcoin", "postedAt": T_IN},
        {"id": f"{sub}6", "author": {"handle": "dave"}, "title": "Sky is ambiguous", "postedAt": T_IN},
    ]


def _handler(seen):
    def handler(req):
        body = json.loads(req.content)
        assert str(req.url) == "https://api.monid.ai/v1/run" and body["endpoint"] == reddit_monid.ENDPOINT
        seen.append(body["input"])
        assert body["provider"] == "sft" and body["input"]["limit"] <= 25
        sub = body["input"]["subreddit"]
        return httpx.Response(200, json={"status": "COMPLETED", "output": {"subreddit": sub, "posts": _posts(sub)}})
    return handler


def test_full_sweep_writes_distinct_authors_for_every_coin(isolated_cache, tmp_path, monkeypatch):
    monkeypatch.setenv("NARRATIVE_MONID_KEY", "fake-monid-key-r1")
    approve_rows(tmp_path, monkeypatch, ["monid"])
    monkeypatch.setattr(reddit_monid, "SUBREDDIT_COUNT", 2)
    seen = []
    clock = FakeClock(NOW.timestamp())
    with httpx.Client(transport=httpx.MockTransport(_handler(seen))) as c:
        line = reddit_monid.run(["BTC", "SOL", "ETH"], c, TODAY, clock.sleep, clock=clock, now=NOW,
                                queries=_queries())
    assert line.startswith("ok subreddits=2"), line
    assert len(seen) == 4
    assert seen[0]["sort"] == "new" and seen[1] == {"subreddit": seen[1]["subreddit"], "limit": 25, "sort": "top",
                                                    "postedWithin": "yesterday"}
    assert dict(store.read_points("reddit_monid", "BTC")) == {DAY: 2.0}   # alice, bob (old and deleted dropped)
    assert dict(store.read_points("reddit_monid", "SOL")) == {DAY: 1.0}
    assert dict(store.read_points("reddit_monid", "ETH")) == {DAY: 0.0}   # full sweep read: a real zero
    doc = json.loads(reddit_monid.day_path(DAY).read_text())
    assert doc["committed"] and doc["posts"] == {}
    assert "alice" not in reddit_monid.day_path(DAY).read_text()
    with httpx.Client(transport=httpx.MockTransport(_handler(seen))) as c:
        assert reddit_monid.run(["BTC"], c, TODAY, clock.sleep, clock=clock, now=NOW,
                                queries=_queries()) == "ok already-written"
    assert len(seen) == 4


def test_budget_stop_resumes_without_writing_partial_values(isolated_cache, tmp_path, monkeypatch):
    from api.data.pair_trading import budget

    monkeypatch.setenv("NARRATIVE_MONID_KEY", "fake-monid-key-r2")
    approve_rows(tmp_path, monkeypatch, ["monid"])
    monkeypatch.setattr(reddit_monid, "SUBREDDIT_COUNT", 2)
    real = budget.acquire
    calls = {"n": 0}

    def capped(*a, **k):
        calls["n"] += 1
        return budget.Refused("monid", "share-exhausted", None) if calls["n"] == 3 else real(*a, **k)

    monkeypatch.setattr(budget, "acquire", capped)
    seen = []
    clock = FakeClock(NOW.timestamp())
    with httpx.Client(transport=httpx.MockTransport(_handler(seen))) as c:
        line = reddit_monid.run(["BTC"], c, TODAY, clock.sleep, clock=clock, now=NOW, queries=_queries())
        assert line.startswith("partial budget")
        assert store.read_points("reddit_monid", "BTC") == []
        line = reddit_monid.run(["BTC"], c, TODAY, clock.sleep, clock=clock, now=NOW, queries=_queries())
    assert line.startswith("ok"), line
    assert len(seen) == 4
    assert dict(store.read_points("reddit_monid", "BTC")) == {DAY: 2.0}


def test_gates_key_terms_and_halt(isolated_cache, tmp_path, monkeypatch):
    clock = FakeClock(NOW.timestamp())
    never = httpx.Client(transport=httpx.MockTransport(lambda _r: pytest.fail("no call expected")))
    monkeypatch.setenv("NARRATIVE_MONID_KEY", "fake-monid-key-r3")
    approve_rows(tmp_path, monkeypatch, ["monid"], status="pending")
    assert reddit_monid.run(["BTC"], never, TODAY, clock.sleep, clock=clock, now=NOW,
                            queries=_queries()) == "skipped unapproved"
    approve_rows(tmp_path, monkeypatch, ["monid"])
    monkeypatch.delenv("NARRATIVE_MONID_KEY")
    assert reddit_monid.run(["BTC"], never, TODAY, clock.sleep, clock=clock, now=NOW,
                            queries=_queries()) == "skipped key"
    monkeypatch.setenv("NARRATIVE_MONID_KEY", "fake-monid-key-r3")
    with httpx.Client(transport=httpx.MockTransport(lambda _r: httpx.Response(429))) as c:
        assert reddit_monid.run(["BTC"], c, TODAY, clock.sleep, clock=clock, now=NOW,
                                queries=_queries()).startswith("halted")


def test_subreddit_list_is_owner_first_and_capped_at_50():
    subs = reddit_monid.subreddits(["MyOwn", "bitcoin"])
    assert subs[0] == "MyOwn" and len(subs) == 50
    assert sum(1 for s in subs if s.lower() == "bitcoin") == 1
    assert "Hedera" in subs and "hyperliquid" in subs          # coin subreddits join (owner 22-12-26)


def test_night_calls_fill_the_free_monid_day_with_tiktok():
    """Owner 22-12-26: use the free quota. 34 x 2 views + 16 x newest = 84; with TikTok (<= 100) ~6 retries spare."""
    from api.data.attention import monid_parse
    subs = reddit_monid.subreddits()
    calls = sum(len(reddit_monid.views_for(i)) for i in range(len(subs)))
    assert len(subs) == 50 and calls == 84
    assert calls + monid_parse.MAX_CALLS_PER_DAY <= 190 - 6            # ~5% under Monid's 200, room for retries
    assert reddit_monid.views_for(33) == reddit_monid.VIEWS
    assert reddit_monid.views_for(34) == reddit_monid.VIEWS[:1]
    assert reddit_monid.ACQUIRE_WAIT_S >= 60                          # waits for the last pass's calls to age out


def test_second_page_failure_is_partial_and_keeps_monid_reason(isolated_cache, tmp_path, monkeypatch):
    """PC night 22-12: 11 of 25 'top yesterday' pages failed. The newest page still counts (partial, not failed)
    and Monid's own error text reaches the run line."""
    monkeypatch.setenv("NARRATIVE_MONID_KEY", "fake-monid-key-r3")
    approve_rows(tmp_path, monkeypatch, ["monid"])
    monkeypatch.setattr(reddit_monid, "SUBREDDIT_COUNT", 2)

    def handler(req):
        inp = json.loads(req.content)["input"]
        if inp["sort"] == "top":
            return httpx.Response(200, json={"status": "FAILED", "error": {"message": "subreddit  not found"}})
        return httpx.Response(200, json={"status": "COMPLETED",
                                         "output": {"subreddit": inp["subreddit"], "posts": _posts(inp["subreddit"])}})

    clock = FakeClock(NOW.timestamp())
    with httpx.Client(transport=httpx.MockTransport(handler)) as c:
        line = reddit_monid.run(["BTC", "SOL"], c, TODAY, clock.sleep, clock=clock, now=NOW, queries=_queries())
    assert line.startswith("ok subreddits=2"), line
    assert "failed=0 partial=2 errors=2" in line
    assert "reasons=run-failed:subreddit_not_found:2" in line
    assert "fake-monid-key-r3" not in line
    assert dict(store.read_points("reddit_monid", "BTC")) == {DAY: 2.0}


def test_first_page_failure_is_failed():
    st = {"read": 0, "done": False}
    reddit_monid._page_failed(st, "http-500")
    assert st == {"read": 0, "done": True, "failed": True, "reason": "http-500"}
