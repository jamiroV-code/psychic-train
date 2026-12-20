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
T_IN = int(datetime(2026, 12, 20, 12, tzinfo=timezone.utc).timestamp())
T_OLD = int(datetime(2026, 12, 19, 12, tzinfo=timezone.utc).timestamp())


@pytest.fixture(autouse=True)
def _no_network(monkeypatch):
    deny_network(monkeypatch)


def _queries():
    from api.data.attention import web_queries
    return Queries(web_queries.load_runtime_merged().config, ("CryptoCurrency",), {"reddit_web": frozenset({"SKY"})},
                   {"BTC": {"name": "Bitcoin"}, "SOL": {"name": "Solana"}, "SKY": {"name": "Sky"}})


def _posts(sub):
    return [
        {"id": f"{sub}1", "author": "alice", "title": "Bitcoin breaking out", "created_utc": T_IN},
        {"id": f"{sub}2", "author": "bob", "title": "why $BTC and Solana", "created_utc": T_IN},
        {"id": f"{sub}3", "author": "alice", "selftext": "more bitcoin", "created_utc": T_IN},
        {"id": f"{sub}4", "author": "carol", "title": "bitcoin yesterday", "created_utc": T_OLD},
        {"id": f"{sub}5", "author": "[deleted]", "title": "bitcoin", "created_utc": T_IN},
        {"id": f"{sub}6", "author": "dave", "title": "Sky is ambiguous", "created_utc": T_IN},
    ]


def _handler(seen):
    def handler(req):
        body = json.loads(req.content)
        assert str(req.url) == "https://api.monid.ai/v1/run" and body["endpoint"] == reddit_monid.ENDPOINT
        seen.append(body["input"])
        sub = body["input"]["subreddit"]
        out = {"posts": _posts(sub)}
        if "after" not in body["input"]:
            out["after"] = "t3_next"
        return httpx.Response(200, json={"status": "SUCCEEDED", "output": out})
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
    assert len(seen) == 4 and seen[1]["after"] == "t3_next"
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


def test_subreddit_list_is_owner_first_and_capped_at_25():
    subs = reddit_monid.subreddits(["MyOwn", "bitcoin"])
    assert subs[0] == "MyOwn" and len(subs) == 25
    assert sum(1 for s in subs if s.lower() == "bitcoin") == 1
