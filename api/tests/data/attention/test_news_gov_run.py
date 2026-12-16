"""WP4 Step 34: News, newsletters, Discourse forums, and Hacker News collector tests (AC-4, P1-10)."""
from __future__ import annotations

from datetime import date, datetime, timedelta, timezone
import json
from pathlib import Path
import re

import httpx
import pytest

from api.data import cache
from api.data.attention import (
    coin_aliases,
    coin_matcher,
    llm_onboarding_overlay as ov,
    llm_onboarding_store as st,
    news_gov,
    registry,
    source_halt,
    store,
    voice_commit,
    web_evidence,
)
from api.data.supervisor_store import SupervisorStore
from api.data.telegram_notifier import TelegramNotifier
from api.tests.network_guard import deny_network
from api.tests.p1b_support import FakeClock, approve_rows, counted_client, p1b_env, write_lists  # noqa: F401

TODAY = date(2026, 12, 15)
DAY = date(2026, 12, 14)
NOW = datetime(2026, 12, 15, 0, 35, 0, tzinfo=timezone.utc)
DAY_START = int(datetime(2026, 12, 14, 0, 0, tzinfo=timezone.utc).timestamp())


@pytest.fixture(autouse=True)
def _no_network(monkeypatch, p1b_env):
    deny_network(monkeypatch)


def _feed_entry(idx: int, *, kind: str = "rss", canary: bool = False) -> dict:
    host = f"feed{idx}.example.com"
    e = {
        "label": f"Feed {idx}",
        "kind": kind,
        "niche": "crypto news",
        "url": f"https://{host}/rss.xml",
        "terms_host": host,
        "origin": "independent",
        "proposal_id": "nf-20261215a",
        "decided_at": "2026-12-15T00:00:00+00:00",
    }
    if canary:
        e["canary"] = True
    return e


def _forum_entry(idx: int) -> dict:
    host = f"forum{idx}.example.com"
    return {
        "label": f"Forum {idx}",
        "kind": "discourse",
        "niche": "governance forum",
        "url": f"https://{host}/",
        "terms_host": host,
        "origin": "forum",
        "proposal_id": "nf-20261215b",
        "decided_at": "2026-12-15T00:00:00+00:00",
    }


def _make_news_overlay(n_feeds: int = 4, n_forums: int = 2) -> None:
    entries: dict[str, dict] = {}
    for i in range(n_feeds):
        entries[f"feed-{i}"] = _feed_entry(i, canary=(i < 2))
    for i in range(n_forums):
        entries[f"forum-{i}"] = _forum_entry(i)
    res = write_lists(news={"schema": ov.SCHEMAS[ov.NEWS_SOURCES], "entries": entries})
    assert res.ok, res.error


def _rss_xml(title: str, summary: str, *, include_old: bool = True) -> bytes:
    old = (
        '<item><title>Old item</title><link>https://old.invalid/0</link>'
        '<pubDate>Sun, 13 Dec 2026 20:00:00 GMT</pubDate></item>'
        if include_old
        else ""
    )
    return (
        '<?xml version="1.0" encoding="UTF-8"?><rss version="2.0"><channel>'
        f'<item><title>{title}</title><link>https://item.invalid/{abs(hash(title))}</link>'
        f'<pubDate>Mon, 14 Dec 2026 12:00:00 GMT</pubDate><description>{summary}</description></item>'
        f'{old}</channel></rss>'
    ).encode("utf-8")


def _discourse_json(topics: list[dict]) -> dict:
    return {"topic_list": {"topics": topics}}


def _patch_small_bar(monkeypatch, *, feeds: int = 2, forums: int = 1, floor: int = 3) -> None:
    monkeypatch.setattr(news_gov, "MIN_SWITCH_ON_FEEDS", feeds)
    monkeypatch.setattr(news_gov, "MIN_SWITCH_ON_FORUMS", forums)
    monkeypatch.setattr(news_gov, "MIN_EFFECTIVE_UNITS", floor)


def _patch_table(monkeypatch, *syms: str) -> None:
    tbl = coin_matcher.AliasTable.from_entries(coin_matcher.AliasEntry(s, (s,)) for s in syms)
    monkeypatch.setattr(coin_aliases, "load_alias_table", lambda: tbl)


def _default_handler(req: httpx.Request) -> httpx.Response:
    host = req.url.host or ""
    if host == "hn.algolia.com":
        nf = req.url.params.get("numericFilters", "")
        a = int(nf.split(",")[0].split(">=")[1])
        return httpx.Response(
            200,
            json={
                "nbHits": 1,
                "hits": [
                    {
                        "objectID": f"hn_{a}",
                        "created_at_i": a + 60,
                        "author": "SENTINEL-AUTHOR",
                        "title": f"$BTC hn unique story {a} q1 q2 q3 q4",
                        "story_text": "",
                        "url": None,
                    }
                ],
            },
        )
    if host.startswith("forum"):
        return httpx.Response(
            200,
            json=_discourse_json([
                {
                    "id": 10,
                    "title": f"$BTC {host} topic alpha beta gamma delta",
                    "created_at": "2026-12-14T10:00:00Z",
                    "bumped_at": "2026-12-14T11:00:00Z",
                    "pinned": False,
                    "posters": [{"user_id": 42}, {"user_id": 99}],
                },
                {
                    "id": 9,
                    "title": "Old forum topic",
                    "created_at": "2026-12-12T10:00:00Z",
                    "bumped_at": "2026-12-13T20:00:00Z",
                    "pinned": False,
                    "posters": [{"user_id": 1}],
                },
            ]),
        )
    tag = host.split(".")[0]
    return httpx.Response(
        200,
        content=_rss_xml(f"$BTC {tag}a {tag}b {tag}c {tag}d {tag}e", f"{tag}f {tag}g {tag}h"),
        headers={"Content-Type": "application/rss+xml"},
    )


def test_voice_is_the_outlet_for_rss_and_newsletters_and_a_hashed_user_for_forums_and_hn(tmp_path, monkeypatch):
    approve_rows(tmp_path, monkeypatch, ["news-feeds", "discourse-forums", "hn-algolia"])
    _patch_small_bar(monkeypatch)
    _patch_table(monkeypatch, "BTC")
    _make_news_overlay(n_feeds=2, n_forums=1)
    clock = FakeClock()
    c, _ = counted_client(_default_handler)
    line = news_gov.run(["BTC"], c, TODAY, clock.sleep, clock=clock, now=NOW, universe_counts={"BTC": 1})
    assert line.startswith("ok ") and "day=written" in line
    row = web_evidence.read_rows("news_gov", "BTC")[DAY]
    # 2 feeds (2 outlet voices) + 1 forum user (d:forum-0:42) + 1 HN author (hn:sentinel-author) = 4 voices
    assert row.extra["voices"] == 4
    assert len(row.extra["voice_sketch"]) == 4


def test_a_forum_topic_created_before_the_day_but_bumped_inside_it_is_not_a_mention(tmp_path, monkeypatch):
    approve_rows(tmp_path, monkeypatch, ["news-feeds", "discourse-forums", "hn-algolia"])
    _patch_small_bar(monkeypatch)
    _patch_table(monkeypatch, "UNI")
    _make_news_overlay(n_feeds=2, n_forums=1)
    clock = FakeClock()

    def _handler(req: httpx.Request) -> httpx.Response:
        if (req.url.host or "").startswith("forum"):
            return httpx.Response(
                200,
                json=_discourse_json([
                    {
                        "id": 10,
                        "title": "$UNI created yesterday bumped today",
                        "created_at": "2026-12-13T10:00:00Z",
                        "bumped_at": "2026-12-14T15:00:00Z",
                        "pinned": False,
                        "posters": [{"user_id": 42}],
                    },
                    {
                        "id": 9,
                        "title": "Old",
                        "created_at": "2026-12-10T10:00:00Z",
                        "bumped_at": "2026-12-13T20:00:00Z",
                        "pinned": False,
                        "posters": [{"user_id": 1}],
                    },
                ]),
            )
        return _default_handler(req)

    c, _ = counted_client(_handler)
    news_gov.run(["UNI"], c, TODAY, clock.sleep, clock=clock, now=NOW, universe_counts={"UNI": 1})
    assert web_evidence.read_rows("news_gov", "UNI")[DAY].extra["mentions"] == 0


def test_the_original_poster_is_the_voice_not_the_last_poster(tmp_path, monkeypatch):
    approve_rows(tmp_path, monkeypatch, ["news-feeds", "discourse-forums", "hn-algolia"])
    _patch_small_bar(monkeypatch)
    _patch_table(monkeypatch, "AAVE")
    _make_news_overlay(n_feeds=2, n_forums=1)
    clock = FakeClock()

    def _handler(req: httpx.Request) -> httpx.Response:
        if (req.url.host or "").startswith("forum"):
            return httpx.Response(
                200,
                json=_discourse_json([
                    {
                        "id": 20,
                        "title": "$AAVE proposal one alpha beta gamma delta",
                        "created_at": "2026-12-14T10:00:00Z",
                        "bumped_at": "2026-12-14T11:00:00Z",
                        "pinned": False,
                        "posters": [{"user_id": 7}, {"user_id": 100}],
                    },
                    {
                        "id": 21,
                        "title": "$AAVE proposal two epsilon zeta eta theta",
                        "created_at": "2026-12-14T12:00:00Z",
                        "bumped_at": "2026-12-14T13:00:00Z",
                        "pinned": False,
                        "posters": [{"user_id": 7}, {"user_id": 200}],
                    },
                    {
                        "id": 9,
                        "title": "Old",
                        "created_at": "2026-12-10T10:00:00Z",
                        "bumped_at": "2026-12-13T20:00:00Z",
                        "pinned": False,
                        "posters": [{"user_id": 1}],
                    },
                ]),
            )
        return _default_handler(req)

    c, _ = counted_client(_handler)
    news_gov.run(["AAVE"], c, TODAY, clock.sleep, clock=clock, now=NOW, universe_counts={"AAVE": 1})
    # Both topics have original poster user_id=7 (different last posters 100 vs 200) -> 1 voice!
    assert web_evidence.read_rows("news_gov", "AAVE")[DAY].extra["voices"] == 1


def test_replies_are_not_read_so_a_forum_coin_day_counts_new_topics_only(tmp_path, monkeypatch):
    approve_rows(tmp_path, monkeypatch, ["news-feeds", "discourse-forums", "hn-algolia"])
    _patch_small_bar(monkeypatch)
    _patch_table(monkeypatch, "BTC")
    _make_news_overlay(n_feeds=2, n_forums=1)
    clock = FakeClock()
    c, reqs = counted_client(_default_handler)
    news_gov.run(["BTC"], c, TODAY, clock.sleep, clock=clock, now=NOW, universe_counts={"BTC": 1})
    forum_paths = [r.url.path for r in reqs if (r.url.host or "").startswith("forum")]
    assert forum_paths == ["/latest.json"]


def test_hacker_news_counts_as_one_listed_unit_and_not_reached_counts_against_coverage(tmp_path, monkeypatch):
    approve_rows(tmp_path, monkeypatch, ["news-feeds", "discourse-forums", "hn-algolia"])
    _patch_small_bar(monkeypatch, feeds=2, forums=1, floor=3)
    _patch_table(monkeypatch, "BTC")
    _make_news_overlay(n_feeds=2, n_forums=1)  # 2 feeds + 1 forum + 1 HN = 4 units; HN fails -> 3/4 = 75% < 90%
    clock = FakeClock()

    def _handler(req: httpx.Request) -> httpx.Response:
        if req.url.host == "hn.algolia.com":
            return httpx.Response(503)
        return _default_handler(req)

    c, _ = counted_client(_handler)
    line = news_gov.run(["BTC"], c, TODAY, clock.sleep, clock=clock, now=NOW, universe_counts={"BTC": 1})
    assert line.startswith("partial ") and "feeds=3/4" in line and "day=missing" in line


def test_the_canary_is_any_rss_entry_marked_canary(tmp_path, monkeypatch):
    approve_rows(tmp_path, monkeypatch, ["news-feeds", "discourse-forums", "hn-algolia"])
    _patch_small_bar(monkeypatch)
    _patch_table(monkeypatch, "BTC")
    _make_news_overlay(n_feeds=2, n_forums=1)
    clock = FakeClock()

    # Both RSS canaries fail -> quarantine
    c, reqs = counted_client(lambda req: httpx.Response(503))
    line = news_gov.run(["BTC"], c, TODAY, clock.sleep, clock=clock, now=NOW, universe_counts={"BTC": 1})
    assert "canary=failed" in line and "stopped=canary" in line and "day=missing" in line
    assert {r.url.host for r in reqs} == {"feed0.example.com", "feed1.example.com"}


def test_one_failed_feed_does_not_stop_the_others_and_is_not_reached(tmp_path, monkeypatch):
    approve_rows(tmp_path, monkeypatch, ["news-feeds", "discourse-forums", "hn-algolia"])
    _patch_small_bar(monkeypatch, feeds=8, forums=2, floor=3)
    _patch_table(monkeypatch, "BTC")
    _make_news_overlay(n_feeds=8, n_forums=2)  # 11 units total; 1 fails -> 10/11 = 90.9% >= 90%
    clock = FakeClock()
    c, _ = counted_client(lambda req: httpx.Response(503) if req.url.host == "feed7.example.com" else _default_handler(req))
    line = news_gov.run(["BTC"], c, TODAY, clock.sleep, clock=clock, now=NOW, universe_counts={"BTC": 1})
    assert line.startswith("ok ") and "feeds=10/11" in line and "day=written" in line
    doc = voice_commit.read_completeness("news_gov", DAY)
    assert doc["states"]["feed-7"] == "failed"


def test_a_moved_feed_is_reported_moved_not_reached_and_its_target_recorded(tmp_path, monkeypatch):
    approve_rows(tmp_path, monkeypatch, ["news-feeds", "discourse-forums", "hn-algolia"])
    _patch_small_bar(monkeypatch, feeds=8, forums=2, floor=3)
    _patch_table(monkeypatch, "BTC")
    _make_news_overlay(n_feeds=8, n_forums=2)
    clock = FakeClock()

    def _handler(req: httpx.Request) -> httpx.Response:
        if req.url.host == "feed7.example.com":
            return httpx.Response(301, headers={"Location": "https://new.feed7.example.com/v2/rss.xml"})
        return _default_handler(req)

    c, _ = counted_client(_handler)
    news_gov.run(["BTC"], c, TODAY, clock.sleep, clock=clock, now=NOW, universe_counts={"BTC": 1})
    doc = voice_commit.read_completeness("news_gov", DAY)
    assert doc["states"]["feed-7"] == "moved"
    assert doc["moved_to"]["feed-7"] == "new.feed7.example.com/v2/rss.xml"


def test_a_shallow_feed_is_not_reached_and_never_a_silent_zero(tmp_path, monkeypatch):
    approve_rows(tmp_path, monkeypatch, ["news-feeds", "discourse-forums", "hn-algolia"])
    _patch_small_bar(monkeypatch, feeds=2, forums=1, floor=3)
    _patch_table(monkeypatch, "BTC")
    _make_news_overlay(n_feeds=2, n_forums=1)
    clock = FakeClock()

    def _handler(req: httpx.Request) -> httpx.Response:
        if req.url.host == "feed1.example.com":
            return httpx.Response(
                200,
                content=_rss_xml("$BTC shallow", "only today", include_old=False),
                headers={"Content-Type": "application/rss+xml"},
            )
        return _default_handler(req)

    c, _ = counted_client(_handler)
    line = news_gov.run(["BTC"], c, TODAY, clock.sleep, clock=clock, now=NOW, universe_counts={"BTC": 1})
    assert line.startswith("partial ") and "feeds=3/4" in line and "day=missing" in line
    assert voice_commit.read_completeness("news_gov", DAY)["states"]["feed-1"] == "shallow"


def test_all_three_kinds_collect_through_run_with_three_rows_approved(tmp_path, monkeypatch):
    approve_rows(tmp_path, monkeypatch, ["news-feeds", "discourse-forums", "hn-algolia"])
    _patch_small_bar(monkeypatch)
    _patch_table(monkeypatch, "BTC")
    _make_news_overlay(n_feeds=2, n_forums=1)
    clock = FakeClock()
    c, _ = counted_client(_default_handler)
    line = news_gov.run(["BTC"], c, TODAY, clock.sleep, clock=clock, now=NOW, universe_counts={"BTC": 1})
    assert line.startswith("ok ") and "feeds=4/4" in line and "day=written" in line
    s = registry.read_series("news_gov", "BTC", today=TODAY)
    assert s is not None and len(s.points) == 1


def test_no_raw_author_or_username_in_any_written_file(tmp_path, monkeypatch):
    approve_rows(tmp_path, monkeypatch, ["news-feeds", "discourse-forums", "hn-algolia"])
    _patch_small_bar(monkeypatch)
    _patch_table(monkeypatch, "BTC")
    _make_news_overlay(n_feeds=2, n_forums=1)
    clock = FakeClock()
    c, _ = counted_client(_default_handler)
    news_gov.run(["BTC"], c, TODAY, clock.sleep, clock=clock, now=NOW, universe_counts={"BTC": 1})
    for p in cache.cache_root().rglob("*"):
        if p.is_file():
            raw = p.read_bytes()
            assert b"SENTINEL-AUTHOR" not in raw, p
            assert b"sentinel-author" not in raw, p


def test_a_written_day_makes_no_request_and_a_missing_day_is_retried(tmp_path, monkeypatch):
    approve_rows(tmp_path, monkeypatch, ["news-feeds", "discourse-forums", "hn-algolia"])
    _patch_small_bar(monkeypatch)
    _patch_table(monkeypatch, "BTC")
    _make_news_overlay(n_feeds=2, n_forums=1)
    clock = FakeClock()

    c1, reqs1 = counted_client(_default_handler)
    l1 = news_gov.run(["BTC"], c1, TODAY, clock.sleep, clock=clock, now=NOW, universe_counts={"BTC": 1})
    assert l1.startswith("ok ") and "day=written" in l1 and len(reqs1) > 0

    c2, reqs2 = counted_client(_default_handler)
    l2 = news_gov.run(["BTC"], c2, TODAY, clock.sleep, clock=clock, now=NOW, universe_counts={"BTC": 1})
    assert l2.startswith("ok ") and "day=done" in l2 and reqs2 == []


def test_budget_constants_match_the_documented_numbers():
    assert news_gov.NEWS_GOV_TIME_BUDGET_S == 600
    assert news_gov.MIN_SWITCH_ON_FEEDS == 10
    assert news_gov.MIN_SWITCH_ON_FORUMS == 8
    assert news_gov.MIN_EFFECTIVE_UNITS == 3


def test_late_start_suspended_share_and_below_bar_note_follow_the_telegram_rules(tmp_path, monkeypatch):
    approve_rows(tmp_path, monkeypatch, ["news-feeds", "discourse-forums", "hn-algolia"])
    _make_news_overlay(n_feeds=4, n_forums=2)
    clock = FakeClock()
    c, reqs = counted_client(_default_handler)

    # Late start
    late = datetime(2026, 12, 15, 6, 31, tzinfo=timezone.utc)
    assert news_gov.run(["BTC"], c, TODAY, clock.sleep, clock=clock, now=late, universe_counts={"BTC": 1}) == "skipped late-start"
    assert reqs == []

    # Below bar + 1/week note
    sends: list[httpx.Request] = []
    notifier = TelegramNotifier(
        SupervisorStore(tmp_path / "sup.sqlite3"),
        hysteresis_threshold=1,
        bot_token="t",
        chat_id="1",
        transport=httpx.MockTransport(lambda req: (sends.append(req), httpx.Response(200, json={"ok": True, "result": {"message_id": 1}}))[1]),
    )
    d1 = datetime(2026, 12, 15, 12, 0, tzinfo=timezone.utc)
    assert news_gov.run(["BTC"], c, d1.date() + timedelta(days=1), clock.sleep, clock=clock, now=d1, universe_counts={"BTC": 1}, notifier=notifier) == "skipped list-below-bar"
    assert len(sends) == 1

    # Suspended > 20%
    _patch_small_bar(monkeypatch, feeds=4, forums=2, floor=3)
    st.create(
        "feed-list",
        "nf-20261215",
        now=NOW,
        mode="live",
        proposal={"batch_id": "nf-20261215", "list": "news", "add": {}, "remove": ["feed-2", "feed-3"], "update": {}},
    )
    assert news_gov.run(["BTC"], c, TODAY, clock.sleep, clock=clock, now=NOW, universe_counts={"BTC": 1}) == "skipped suspended-share"
    assert reqs == []


def test_forum_moved_3_days_proposes_update_url_not_removal(tmp_path, monkeypatch):
    approve_rows(tmp_path, monkeypatch, ["news-feeds", "discourse-forums", "hn-algolia"])
    _patch_small_bar(monkeypatch, feeds=8, forums=2, floor=3)
    _patch_table(monkeypatch, "BTC")
    _make_news_overlay(n_feeds=8, n_forums=2)
    # Seed 2 prior moved days for forum-1
    for off in (1, 2):
        voice_commit.write_completeness(
            "news_gov",
            DAY - timedelta(days=off),
            {
                "listed_total": 11, "listed_effective": 11, "suspended": 0, "reached": 10,
                "states": {"forum-1": "moved"}, "moved_to": {"forum-1": "sub.forum1.example.com/latest.json"},
                "canary": True, "reason": "ok", "day_written": True, "late": False, "retry": False,
            },
        )
    clock = FakeClock()
    c, _ = counted_client(
        lambda req: httpx.Response(301, headers={"Location": "https://sub.forum1.example.com/latest.json"})
        if req.url.host == "forum1.example.com"
        else _default_handler(req)
    )
    line = news_gov.run(["BTC"], c, TODAY, clock.sleep, clock=clock, now=NOW, universe_counts={"BTC": 1})
    assert line.startswith("ok ") and "proposal=sent" in line
    recs = [r for r in st.all_records() if r["kind"] == "feed-list"]
    assert len(recs) == 1
    assert recs[0]["proposal"]["remove"] == []
    assert recs[0]["proposal"]["update"]["forum-1"]["new_url"] == "https://sub.forum1.example.com/"


def test_feed_blocked_403_for_3_days_proposes_removal(tmp_path, monkeypatch):
    approve_rows(tmp_path, monkeypatch, ["news-feeds", "discourse-forums", "hn-algolia"])
    _patch_small_bar(monkeypatch, feeds=8, forums=2, floor=3)
    _patch_table(monkeypatch, "BTC")
    _make_news_overlay(n_feeds=8, n_forums=2)
    for off in (1, 2):
        voice_commit.write_completeness(
            "news_gov",
            DAY - timedelta(days=off),
            {
                "listed_total": 11, "listed_effective": 11, "suspended": 0, "reached": 10,
                "states": {"feed-7": "blocked"}, "moved_to": {},
                "canary": True, "reason": "ok", "day_written": True, "late": False, "retry": False,
            },
        )
    clock = FakeClock()
    c, _ = counted_client(lambda req: httpx.Response(403) if req.url.host == "feed7.example.com" else _default_handler(req))
    line = news_gov.run(["BTC"], c, TODAY, clock.sleep, clock=clock, now=NOW, universe_counts={"BTC": 1})
    assert line.startswith("ok ") and "proposal=sent" in line
    recs = [r for r in st.all_records() if r["kind"] == "feed-list"]
    assert len(recs) == 1
    assert recs[0]["proposal"]["remove"] == ["feed-7"]
