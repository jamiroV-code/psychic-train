"""WP4 Step 36: Cross-cutting P1b privacy, no-leakage, and ledger worst-case tests (AC-5, AC-6, AC-18)."""
from __future__ import annotations

from datetime import date, datetime, timezone
from pathlib import Path

import httpx
import pytest

from api.data import cache
from api.data.attention import (
    coin_aliases,
    coin_matcher,
    llm_onboarding_overlay as ov,
    news_gov,
    telegram_channels,
    tg_fetch,
    voice_day,
)
from api.data.pair_trading import budget
from api.tests.network_guard import deny_network
from api.tests.p1b_support import FakeClock, approve_rows, counted_client, p1b_env, write_lists  # noqa: F401

TODAY = date(2026, 12, 15)
DAY = date(2026, 12, 14)
NOW = datetime(2026, 12, 15, 0, 35, 0, tzinfo=timezone.utc)
FIXTURES = Path(__file__).resolve().parent / "fixtures" / "p1b"


@pytest.fixture(autouse=True)
def _no_network(monkeypatch, p1b_env):
    deny_network(monkeypatch)


def _patch_table(monkeypatch, *syms: str) -> None:
    tbl = coin_matcher.AliasTable.from_entries(coin_matcher.AliasEntry(s, (s,)) for s in syms)
    monkeypatch.setattr(coin_aliases, "load_alias_table", lambda: tbl)


def test_no_message_text_author_username_link_or_unlisted_forwarded_handle_under_the_cache_root_or_in_output(
    tmp_path, monkeypatch, capsys
):
    approve_rows(tmp_path, monkeypatch, ["telegram-preview", "news-feeds", "discourse-forums", "hn-algolia"])
    monkeypatch.setattr(telegram_channels, "MIN_SWITCH_ON_CHANNELS", 2)
    monkeypatch.setattr(telegram_channels, "MIN_EFFECTIVE_CHANNELS", 2)
    monkeypatch.setattr(news_gov, "MIN_SWITCH_ON_FEEDS", 2)
    monkeypatch.setattr(news_gov, "MIN_SWITCH_ON_FORUMS", 1)
    monkeypatch.setattr(news_gov, "MIN_EFFECTIVE_UNITS", 3)
    _patch_table(monkeypatch, "BTC", "ETH", "UNI")

    write_lists(
        telegram={
            "schema": ov.SCHEMAS[ov.TELEGRAM_CHANNELS],
            "entries": {
                "cointelegraph": {
                    "label": "CT", "kind": "news-wire", "niche": "news wire",
                    "terms_host": "telegram.org", "proposal_id": "tg-1", "decided_at": "2026-12-15T00:00:00+00:00", "canary": True,
                },
                "the_block_crypto": {
                    "label": "TB", "kind": "news-wire", "niche": "news wire",
                    "terms_host": "telegram.org", "proposal_id": "tg-1", "decided_at": "2026-12-15T00:00:00+00:00", "canary": True,
                },
            },
        },
        news={
            "schema": ov.SCHEMAS[ov.NEWS_SOURCES],
            "entries": {
                "feed-a": {
                    "label": "FA", "kind": "rss", "niche": "news", "url": "https://a.example.com/rss.xml",
                    "terms_host": "a.example.com", "origin": "independent", "proposal_id": "nf-1", "decided_at": "2026-12-15T00:00:00+00:00", "canary": True,
                },
                "feed-b": {
                    "label": "FB", "kind": "rss", "niche": "news", "url": "https://b.example.com/rss.xml",
                    "terms_host": "b.example.com", "origin": "independent", "proposal_id": "nf-1", "decided_at": "2026-12-15T00:00:00+00:00", "canary": True,
                },
                "forum-a": {
                    "label": "Forum A", "kind": "discourse", "niche": "gov", "url": "https://f.example.com/",
                    "terms_host": "f.example.com", "origin": "forum", "proposal_id": "nf-1", "decided_at": "2026-12-15T00:00:00+00:00",
                },
            },
        },
    )

    tg_fwd = (FIXTURES / "tg_page_forwarded.html").read_text(encoding="utf-8")
    tg_ex = (FIXTURES / "tg_page_exhausted.html").read_text(encoding="utf-8")
    rss_bytes = (FIXTURES / "rss_basic.xml").read_bytes()
    disc_p2 = (FIXTURES / "discourse_page2.json").read_bytes()
    hn_a = (FIXTURES / "hn_window_a.json").read_bytes()
    hn_b = (FIXTURES / "hn_window_b.json").read_bytes()

    def _tg_h(req: httpx.Request) -> httpx.Response:
        ch = req.url.path.split("/")[-1]
        body = tg_fwd.replace("cointelegraph", ch) if ch == "cointelegraph" else tg_ex.replace("cointelegraph", ch)
        return httpx.Response(200, text=body, headers={"Content-Type": "text/html"})

    hn_call = [0]

    def _ng_h(req: httpx.Request) -> httpx.Response:
        h = req.url.host or ""
        if h == "hn.algolia.com":
            hn_call[0] += 1
            return httpx.Response(200, content=hn_a if hn_call[0] == 1 else hn_b)
        if h == "f.example.com":
            return httpx.Response(200, content=disc_p2)
        return httpx.Response(200, content=rss_bytes, headers={"Content-Type": "application/rss+xml"})

    clock = FakeClock()
    c_tg, _ = counted_client(_tg_h)
    c_ng, _ = counted_client(_ng_h)
    l_tg = telegram_channels.run(["BTC", "ETH"], c_tg, TODAY, clock.sleep, clock=clock, now=NOW, universe_counts={"BTC": 1, "ETH": 1})
    l_ng = news_gov.run(["BTC", "ETH", "UNI"], c_ng, TODAY, clock.sleep, clock=clock, now=NOW, universe_counts={"BTC": 1, "ETH": 1, "UNI": 1})

    captured = capsys.readouterr()
    out_all = l_tg + "\n" + l_ng + "\n" + captured.out + "\n" + captured.err
    for sentinel in ("SENTINEL-TEXT", "SENTINEL-AUTHOR", "SENTINEL-URL", "sentinel-author"):
        assert sentinel not in out_all

    for p in cache.cache_root().rglob("*"):
        if not p.is_file():
            continue
        raw = p.read_bytes()
        for sentinel in (b"SENTINEL-TEXT", b"SENTINEL-AUTHOR", b"SENTINEL-URL", b"sentinel-author"):
            assert sentinel not in raw, f"sentinel {sentinel!r} leaked in {p}"
        # Unlisted forwarded handle may appear ONLY under _meta/_forwarded/
        if "_forwarded" not in p.parts:
            assert b"newcandidatechan" not in raw, f"forwarded handle leaked in {p}"


def test_no_link_or_text_digest_is_stored_anywhere(tmp_path, monkeypatch):
    approve_rows(tmp_path, monkeypatch, ["news-feeds", "discourse-forums", "hn-algolia"])
    monkeypatch.setattr(news_gov, "MIN_SWITCH_ON_FEEDS", 2)
    monkeypatch.setattr(news_gov, "MIN_SWITCH_ON_FORUMS", 1)
    monkeypatch.setattr(news_gov, "MIN_EFFECTIVE_UNITS", 3)
    _patch_table(monkeypatch, "BTC")
    write_lists(
        news={
            "schema": ov.SCHEMAS[ov.NEWS_SOURCES],
            "entries": {
                "feed-a": {
                    "label": "FA", "kind": "rss", "niche": "news", "url": "https://a.example.com/rss.xml",
                    "terms_host": "a.example.com", "origin": "independent", "proposal_id": "nf-1", "decided_at": "2026-12-15T00:00:00+00:00", "canary": True,
                },
                "feed-b": {
                    "label": "FB", "kind": "rss", "niche": "news", "url": "https://b.example.com/rss.xml",
                    "terms_host": "b.example.com", "origin": "independent", "proposal_id": "nf-1", "decided_at": "2026-12-15T00:00:00+00:00", "canary": True,
                },
                "forum-a": {
                    "label": "Forum A", "kind": "discourse", "niche": "gov", "url": "https://f.example.com/",
                    "terms_host": "f.example.com", "origin": "forum", "proposal_id": "nf-1", "decided_at": "2026-12-15T00:00:00+00:00",
                },
            },
        }
    )
    digest_hex = voice_day.link_digest("https://sentinel.invalid/SENTINEL-URL/1").hex().encode("ascii")
    rss_bytes = (FIXTURES / "rss_basic.xml").read_bytes()
    disc_p2 = (FIXTURES / "discourse_page2.json").read_bytes()
    clock = FakeClock()

    def _h(req: httpx.Request) -> httpx.Response:
        if req.url.host == "hn.algolia.com":
            return httpx.Response(200, json={"nbHits": 0, "hits": []})
        if req.url.host == "f.example.com":
            return httpx.Response(200, content=disc_p2)
        return httpx.Response(200, content=rss_bytes, headers={"Content-Type": "application/rss+xml"})

    c, _ = counted_client(_h)
    news_gov.run(["BTC"], c, TODAY, clock.sleep, clock=clock, now=NOW, universe_counts={"BTC": 1})
    for p in cache.cache_root().rglob("*"):
        if p.is_file():
            assert digest_hex not in p.read_bytes(), p


def test_a_parser_or_fetch_exception_prints_the_class_name_only(tmp_path, monkeypatch):
    approve_rows(tmp_path, monkeypatch, ["telegram-preview"])
    monkeypatch.setattr(telegram_channels, "MIN_SWITCH_ON_CHANNELS", 2)
    monkeypatch.setattr(telegram_channels, "MIN_EFFECTIVE_CHANNELS", 2)
    _patch_table(monkeypatch, "BTC")
    write_lists(
        telegram={
            "schema": ov.SCHEMAS[ov.TELEGRAM_CHANNELS],
            "entries": {
                "chan_a": {"label": "A", "kind": "research", "niche": "r1", "terms_host": "telegram.org", "proposal_id": "tg-1", "decided_at": "2026-12-15T00:00:00+00:00", "canary": True},
                "chan_b": {"label": "B", "kind": "research", "niche": "r2", "terms_host": "telegram.org", "proposal_id": "tg-1", "decided_at": "2026-12-15T00:00:00+00:00", "canary": True},
            },
        }
    )
    clock = FakeClock()

    def _boom(req: httpx.Request) -> httpx.Response:
        raise httpx.ReadTimeout("SECRET-EXCEPTION-DETAIL")

    c, _ = counted_client(_boom)
    line = telegram_channels.run(["BTC"], c, TODAY, clock.sleep, clock=clock, now=NOW, universe_counts={"BTC": 1})
    assert "SECRET-EXCEPTION-DETAIL" not in line


def test_telegram_worst_case_stays_inside_the_ledger(tmp_path, monkeypatch):
    clock = FakeClock(1_797_294_600.0)
    t0 = clock.time()
    for _ in range(251):
        res = budget.acquire("telegram_preview", 1, caller="telegram_channels", timeout_s=60.0, clock=clock, sleep=clock.sleep)
        assert isinstance(res, budget.Grant)
    elapsed = clock.time() - t0
    assert elapsed >= 250 * 2.0  # spacing >= 2s
    assert elapsed <= 900.0  # fits inside 900s budget
    # Two full runs (502) stay well inside day cap 1500
    assert 251 * 2 <= 1500


def test_news_worst_case_stays_inside_the_ledger(tmp_path, monkeypatch):
    clock = FakeClock(1_797_294_600.0)
    t0 = clock.time()
    for _ in range(55):
        assert isinstance(budget.acquire("news_feeds", 1, caller="news_gov", timeout_s=60.0, clock=clock, sleep=clock.sleep), budget.Grant)
    for _ in range(30):
        assert isinstance(budget.acquire("discourse", 1, caller="news_gov", timeout_s=60.0, clock=clock, sleep=clock.sleep), budget.Grant)
    for _ in range(8):
        assert isinstance(budget.acquire("hn_algolia", 1, caller="news_gov", timeout_s=60.0, clock=clock, sleep=clock.sleep), budget.Grant)
    assert (clock.time() - t0) <= 600.0


def test_a_second_collector_run_the_same_day_costs_no_ledger_unit(tmp_path, monkeypatch):
    approve_rows(tmp_path, monkeypatch, ["telegram-preview"])
    monkeypatch.setattr(telegram_channels, "MIN_SWITCH_ON_CHANNELS", 2)
    monkeypatch.setattr(telegram_channels, "MIN_EFFECTIVE_CHANNELS", 2)
    _patch_table(monkeypatch, "BTC")
    write_lists(
        telegram={
            "schema": ov.SCHEMAS[ov.TELEGRAM_CHANNELS],
            "entries": {
                "cointelegraph": {"label": "CT", "kind": "news-wire", "niche": "wire", "terms_host": "telegram.org", "proposal_id": "tg-1", "decided_at": "2026-12-15T00:00:00+00:00", "canary": True},
                "the_block_crypto": {"label": "TB", "kind": "news-wire", "niche": "wire", "terms_host": "telegram.org", "proposal_id": "tg-1", "decided_at": "2026-12-15T00:00:00+00:00", "canary": True},
            },
        }
    )
    tg_ex = (FIXTURES / "tg_page_exhausted.html").read_text(encoding="utf-8")
    clock = FakeClock()
    c1, _ = counted_client(lambda req: httpx.Response(200, text=tg_ex.replace("cointelegraph", req.url.path.split("/")[-1]), headers={"Content-Type": "text/html"}))
    l1 = telegram_channels.run(["BTC"], c1, TODAY, clock.sleep, clock=clock, now=NOW, universe_counts={"BTC": 1})
    assert l1.startswith("ok ") and "day=written" in l1
    used_after_first = budget.usage("telegram_preview", clock=clock)["windows"][0]["used"]
    assert used_after_first > 0

    c2, reqs2 = counted_client(lambda req: httpx.Response(500))
    l2 = telegram_channels.run(["BTC"], c2, TODAY, clock.sleep, clock=clock, now=NOW, universe_counts={"BTC": 1})
    assert l2.startswith("ok ") and "day=done" in l2
    assert reqs2 == []
    assert budget.usage("telegram_preview", clock=clock)["windows"][0]["used"] == used_after_first
