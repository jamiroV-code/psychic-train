"""WP6 Steps 43 & 44: refresh_attention runner wiring and defence-in-depth gate tests (AC-18, AC-19)."""
from __future__ import annotations

from datetime import date, datetime, timedelta, timezone
from pathlib import Path

import httpx
import pytest

from api.data.attention import (
    coin_aliases,
    coin_matcher,
    llm_onboarding_overlay as ov,
    news_gov,
    registry,
    store,
    telegram_channels,
    tg_fetch,
)
from api.scripts import refresh_attention
from api.tests.network_guard import deny_network
from api.tests.p1b_support import (
    FakeClock,
    approve_rows,
    counted_client,
    p1b_env,  # noqa: F401
    set_toggle,
    write_lists,
    write_universe,
)

TODAY = date(2026, 12, 15)
DAY = date(2026, 12, 14)
FIXTURES = Path(__file__).resolve().parent.parent / "data" / "attention" / "fixtures" / "p1b"


@pytest.fixture(autouse=True)
def _no_net(monkeypatch, p1b_env):
    deny_network(monkeypatch)


def _seed_small_lists() -> None:
    write_lists(
        telegram={
            "schema": ov.SCHEMAS[ov.TELEGRAM_CHANNELS],
            "entries": {
                "cointelegraph": {
                    "label": "CT", "kind": "news-wire", "niche": "news wire", "terms_host": "telegram.org",
                    "proposal_id": "tg-1", "decided_at": "2026-12-15T00:00:00+00:00", "canary": True,
                },
                "the_block_crypto": {
                    "label": "TB", "kind": "news-wire", "niche": "news wire", "terms_host": "telegram.org",
                    "proposal_id": "tg-1", "decided_at": "2026-12-15T00:00:00+00:00", "canary": True,
                },
            },
        },
        news={
            "schema": ov.SCHEMAS[ov.NEWS_SOURCES],
            "entries": {
                "feed-a": {
                    "label": "FA", "kind": "rss", "niche": "news", "url": "https://a.example.com/rss.xml",
                    "terms_host": "a.example.com", "origin": "independent", "proposal_id": "nf-1",
                    "decided_at": "2026-12-15T00:00:00+00:00", "canary": True,
                },
                "feed-b": {
                    "label": "FB", "kind": "rss", "niche": "news", "url": "https://b.example.com/rss.xml",
                    "terms_host": "b.example.com", "origin": "independent", "proposal_id": "nf-1",
                    "decided_at": "2026-12-15T00:00:00+00:00", "canary": True,
                },
                "forum-a": {
                    "label": "Forum A", "kind": "discourse", "niche": "gov", "url": "https://f.example.com/",
                    "terms_host": "f.example.com", "origin": "forum", "proposal_id": "nf-1",
                    "decided_at": "2026-12-15T00:00:00+00:00",
                },
            },
        },
    )


def _patch_small_bars_and_clock(monkeypatch) -> FakeClock:
    clock = FakeClock(1_797_294_900.0)  # 2026-12-15T00:35:00Z
    monkeypatch.setattr(telegram_channels, "DEFAULT_CLOCK", clock)
    monkeypatch.setattr(news_gov, "DEFAULT_CLOCK", clock)
    monkeypatch.setattr(telegram_channels, "MIN_SWITCH_ON_CHANNELS", 2)
    monkeypatch.setattr(telegram_channels, "MIN_EFFECTIVE_CHANNELS", 2)
    monkeypatch.setattr(news_gov, "MIN_SWITCH_ON_FEEDS", 2)
    monkeypatch.setattr(news_gov, "MIN_SWITCH_ON_FORUMS", 1)
    monkeypatch.setattr(news_gov, "MIN_EFFECTIVE_UNITS", 3)
    tbl = coin_matcher.AliasTable.from_entries([
        coin_matcher.AliasEntry("BTC", ("BTC", "Bitcoin")),
        coin_matcher.AliasEntry("DUP", ("DUP",)),
    ])
    monkeypatch.setattr(coin_aliases, "load_alias_table", lambda: tbl)
    return clock


def _run_main(argv: list[str], handler, clock: FakeClock) -> tuple[int, list[httpx.Request]]:
    client, reqs = counted_client(handler)
    rc = refresh_attention.main(argv, client=client, today=TODAY, sleep=clock.sleep)
    return rc, reqs


def test_runners_hold_the_two_names_with_the_run_prefix():
    for name in ("telegram_channels", "news_gov"):
        assert name in refresh_attention.RUNNERS
        assert refresh_attention.RUNNERS[name].__name__ == f"_run_{name}"


def test_both_names_are_onboarding_style_steps_that_never_decide_the_exit_code():
    for name in ("telegram_channels", "news_gov"):
        assert name in refresh_attention.ONBOARDING_STEPS
        assert name in refresh_attention.NO_COINGECKO_STEPS


def test_main_runs_telegram_channels_end_to_end(tmp_path, monkeypatch, capsys):
    approve_rows(tmp_path, monkeypatch, ["telegram-preview"])
    set_toggle(tmp_path, monkeypatch, "attention_telegram_channels", enabled=True)
    _seed_small_lists()
    write_universe([
        {"id": "bitcoin", "symbol": "btc", "market_cap": 1_000_000, "volume_24h": 100_000},
        {"id": "dup-1", "symbol": "dup", "market_cap": 100, "volume_24h": 10},
        {"id": "dup-2", "symbol": "dup", "market_cap": 100, "volume_24h": 10},
    ], day=TODAY)
    clock = _patch_small_bars_and_clock(monkeypatch)
    tg_ex = (FIXTURES / "tg_page_exhausted.html").read_text(encoding="utf-8")

    def _h(req: httpx.Request) -> httpx.Response:
        ch = req.url.path.split("/")[-1]
        return httpx.Response(200, text=tg_ex.replace("cointelegraph", ch), headers={"Content-Type": "text/html"})

    rc, reqs = _run_main(["--sources", "telegram_channels", "--symbols", "BTC,DUP"], _h, clock)
    assert rc == 0
    out = capsys.readouterr().out
    assert "telegram_channels: ok " in out
    assert all(r.headers["user-agent"] == tg_fetch.USER_AGENT for r in reqs)
    s = registry.read_series("telegram_channels", "BTC", today=TODAY)
    assert s is not None and len(s.points) == 1
    assert store.read_points("telegram_channels", "DUP") == []


def test_main_runs_news_gov_end_to_end(tmp_path, monkeypatch, capsys):
    approve_rows(tmp_path, monkeypatch, ["news-feeds", "discourse-forums", "hn-algolia"])
    set_toggle(tmp_path, monkeypatch, "attention_news_gov", enabled=True)
    _seed_small_lists()
    write_universe([
        {"id": "bitcoin", "symbol": "btc", "market_cap": 1_000_000, "volume_24h": 100_000},
        {"id": "dup-1", "symbol": "dup", "market_cap": 100, "volume_24h": 10},
        {"id": "dup-2", "symbol": "dup", "market_cap": 100, "volume_24h": 10},
    ], day=TODAY)
    clock = _patch_small_bars_and_clock(monkeypatch)
    rss = (FIXTURES / "rss_basic.xml").read_bytes()
    disc = (FIXTURES / "discourse_page2.json").read_bytes()
    hn_a = (FIXTURES / "hn_window_a.json").read_bytes()
    hn_b = (FIXTURES / "hn_window_b.json").read_bytes()
    hn_i = [0]

    def _h(req: httpx.Request) -> httpx.Response:
        h = req.url.host or ""
        if h == "hn.algolia.com":
            hn_i[0] += 1
            return httpx.Response(200, content=hn_a if hn_i[0] == 1 else hn_b)
        if h == "f.example.com":
            return httpx.Response(200, content=disc)
        return httpx.Response(200, content=rss, headers={"Content-Type": "application/rss+xml"})

    rc, _ = _run_main(["--sources", "news_gov", "--symbols", "BTC,DUP"], _h, clock)
    assert rc == 0
    assert "news_gov: ok " in capsys.readouterr().out
    assert registry.read_series("news_gov", "BTC", today=TODAY) is not None
    assert store.read_points("news_gov", "DUP") == []


def test_missing_universe_snapshot_skips_both_runners_with_zero_requests(tmp_path, monkeypatch, capsys):
    approve_rows(tmp_path, monkeypatch, ["telegram-preview", "news-feeds", "discourse-forums", "hn-algolia"])
    set_toggle(tmp_path, monkeypatch, ["attention_telegram_channels", "attention_news_gov"], enabled=True)
    _seed_small_lists()
    clock = _patch_small_bars_and_clock(monkeypatch)
    rc, reqs = _run_main(["--sources", "telegram_channels,news_gov", "--symbols", "BTC"], lambda req: httpx.Response(500), clock)
    assert rc == 0
    out = capsys.readouterr().out
    assert "telegram_channels: skipped no-universe-snapshot" in out
    assert "news_gov: skipped no-universe-snapshot" in out
    assert reqs == []


def test_a_duplicate_ticker_is_never_stored_through_main(tmp_path, monkeypatch):
    approve_rows(tmp_path, monkeypatch, ["telegram-preview"])
    set_toggle(tmp_path, monkeypatch, "attention_telegram_channels", enabled=True)
    _seed_small_lists()
    write_universe([
        {"id": "dup-1", "symbol": "dup", "market_cap": 100, "volume_24h": 10},
        {"id": "dup-2", "symbol": "dup", "market_cap": 100, "volume_24h": 10},
    ], day=TODAY)
    clock = _patch_small_bars_and_clock(monkeypatch)
    tg_ex = (FIXTURES / "tg_page_exhausted.html").read_text(encoding="utf-8")
    _run_main(
        ["--sources", "telegram_channels", "--symbols", "DUP"],
        lambda req: httpx.Response(200, text=tg_ex.replace("cointelegraph", req.url.path.split("/")[-1]), headers={"Content-Type": "text/html"}),
        clock,
    )
    assert store.read_points("telegram_channels", "DUP") == []


def test_dry_run_prints_the_two_names_and_fetches_nothing(tmp_path, monkeypatch, capsys):
    clock = FakeClock()
    rc, reqs = _run_main(["--sources", "telegram_channels,news_gov", "--symbols", "BTC", "--dry-run"], lambda req: httpx.Response(500), clock)
    assert rc == 0
    out = capsys.readouterr().out
    assert "telegram_channels" in out and "news_gov" in out
    assert reqs == []


def test_the_real_switch_on_bar_refuses_a_two_entry_list_for_each_source(tmp_path, monkeypatch, capsys):
    approve_rows(tmp_path, monkeypatch, ["telegram-preview", "news-feeds", "discourse-forums", "hn-algolia"])
    set_toggle(tmp_path, monkeypatch, ["attention_telegram_channels", "attention_news_gov"], enabled=True)
    _seed_small_lists()
    write_universe([{"id": "bitcoin", "symbol": "btc", "market_cap": 1_000_000, "volume_24h": 100_000}], day=TODAY)
    clock = FakeClock(1_797_294_900.0)
    monkeypatch.setattr(telegram_channels, "DEFAULT_CLOCK", clock)
    monkeypatch.setattr(news_gov, "DEFAULT_CLOCK", clock)
    rc, reqs = _run_main(["--sources", "telegram_channels,news_gov", "--symbols", "BTC"], lambda req: httpx.Response(500), clock)
    assert rc == 0
    out = capsys.readouterr().out
    assert "telegram_channels: skipped list-below-bar" in out
    assert "news_gov: skipped list-below-bar" in out
    assert reqs == []


def test_an_exception_in_a_runner_prints_unavailable_error_class_only_and_never_changes_the_exit_code(
    tmp_path, monkeypatch, capsys
):
    approve_rows(tmp_path, monkeypatch, ["telegram-preview"])
    set_toggle(tmp_path, monkeypatch, "attention_telegram_channels", enabled=True)
    monkeypatch.setattr(telegram_channels, "run", lambda *a, **k: (_ for _ in ()).throw(RuntimeError("SECRET-BOOM")))
    clock = FakeClock()
    rc, _ = _run_main(["--sources", "telegram_channels", "--symbols", "BTC"], lambda req: httpx.Response(500), clock)
    assert rc == 0
    out = capsys.readouterr().out
    assert "telegram_channels: unavailable RuntimeError" in out
    assert "SECRET-BOOM" not in out


# --- Step 44: defence-in-depth gate tests through main ---


def test_switch_off_prints_skipped_disabled_by_owner_and_makes_no_request(tmp_path, monkeypatch, capsys):
    approve_rows(tmp_path, monkeypatch, ["telegram-preview", "news-feeds", "discourse-forums", "hn-algolia"])
    set_toggle(tmp_path, monkeypatch, ["attention_telegram_channels", "attention_news_gov"], enabled=False)
    clock = _patch_small_bars_and_clock(monkeypatch)
    rc, reqs = _run_main(["--sources", "telegram_channels,news_gov", "--symbols", "BTC"], lambda req: httpx.Response(500), clock)
    assert rc == 0
    out = capsys.readouterr().out
    assert "telegram_channels: skipped disabled by owner" in out
    assert "news_gov: skipped disabled by owner" in out
    assert reqs == []


def test_pending_terms_row_prints_skipped_no_terms_record(tmp_path, monkeypatch, capsys):
    set_toggle(tmp_path, monkeypatch, ["attention_telegram_channels", "attention_news_gov"], enabled=True)
    clock = _patch_small_bars_and_clock(monkeypatch)
    rc, reqs = _run_main(["--sources", "telegram_channels,news_gov", "--symbols", "BTC"], lambda req: httpx.Response(500), clock)
    assert rc == 0
    out = capsys.readouterr().out
    assert "telegram_channels: skipped no terms record" in out
    assert "news_gov: skipped no terms record" in out
    assert reqs == []


def test_an_approved_row_with_collect_scope_false_is_skipped(tmp_path, monkeypatch, capsys):
    approve_rows(tmp_path, monkeypatch, ["telegram-preview"], collect=False)
    set_toggle(tmp_path, monkeypatch, "attention_telegram_channels", enabled=True)
    clock = _patch_small_bars_and_clock(monkeypatch)
    rc, reqs = _run_main(["--sources", "telegram_channels", "--symbols", "BTC"], lambda req: httpx.Response(500), clock)
    assert rc == 0
    assert "telegram_channels: skipped no terms record" in capsys.readouterr().out
    assert reqs == []


def test_news_gov_with_two_of_three_rows_approved_is_skipped(tmp_path, monkeypatch, capsys):
    approve_rows(tmp_path, monkeypatch, ["news-feeds", "discourse-forums"])  # hn-algolia still pending
    set_toggle(tmp_path, monkeypatch, "attention_news_gov", enabled=True)
    clock = _patch_small_bars_and_clock(monkeypatch)
    rc, reqs = _run_main(["--sources", "news_gov", "--symbols", "BTC"], lambda req: httpx.Response(500), clock)
    assert rc == 0
    assert "news_gov: skipped no terms record" in capsys.readouterr().out
    assert reqs == []


@pytest.mark.parametrize("mode", ["off", "shadow"])
def test_non_live_llm_mode_creates_no_auto_proposal_through_main(tmp_path, monkeypatch, mode):
    from types import SimpleNamespace
    from api.data.attention import llm_onboarding_settings, llm_onboarding_store as st, voice_commit
    approve_rows(tmp_path, monkeypatch, ["telegram-preview"])
    set_toggle(tmp_path, monkeypatch, "attention_telegram_channels", enabled=True)
    _seed_small_lists()
    write_universe([{"id": "bitcoin", "symbol": "btc", "market_cap": 1_000_000, "volume_24h": 100_000}], day=TODAY)
    clock = _patch_small_bars_and_clock(monkeypatch)
    monkeypatch.setattr(llm_onboarding_settings, "current", lambda: (SimpleNamespace(mode=mode), False))
    for off in (1, 2):
        voice_commit.write_completeness(
            "telegram_channels",
            DAY - timedelta(days=off),
            {
                "listed_total": 2, "listed_effective": 2, "suspended": 0, "reached": 1,
                "states": {"the_block_crypto": "gone"}, "moved_to": {},
                "canary": True, "reason": "ok", "day_written": True, "late": False, "retry": False,
            },
        )
    tg_ex = (FIXTURES / "tg_page_exhausted.html").read_text(encoding="utf-8")
    rc, _ = _run_main(
        ["--sources", "telegram_channels", "--symbols", "BTC"],
        lambda req: httpx.Response(404) if req.url.path.endswith("the_block_crypto") else httpx.Response(200, text=tg_ex, headers={"Content-Type": "text/html"}),
        clock,
    )
    assert rc == 0
    assert [r for r in st.all_records() if r["kind"] == "channel-list"] == []
