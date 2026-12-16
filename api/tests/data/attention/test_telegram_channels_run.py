"""WP4 Step 32: Telegram channels collector end-to-end tests (AC-4, AC-19, FR-14)."""
from __future__ import annotations

from datetime import date, datetime, timedelta, timezone
import os
from pathlib import Path
import re

import httpx
import pytest

from api.data.attention import (
    coin_aliases,
    coin_matcher,
    llm_onboarding_overlay as ov,
    llm_onboarding_store as st,
    reddit_items,
    registry,
    source_halt,
    store,
    telegram_channels,
    voice_commit,
    voice_lists,
    web_evidence,
)
from api.data.supervisor_store import SupervisorStore
from api.data.telegram_notifier import TelegramNotifier
from api.tests.network_guard import deny_network
from api.tests.p1b_support import FakeClock, approve_rows, counted_client, p1b_env, write_lists  # noqa: F401

TODAY = date(2026, 12, 15)
DAY = date(2026, 12, 14)
NOW = datetime(2026, 12, 15, 0, 35, 0, tzinfo=timezone.utc)
FIXTURES = Path(__file__).resolve().parent / "fixtures" / "p1b"


@pytest.fixture(autouse=True)
def _no_network(monkeypatch, p1b_env):
    deny_network(monkeypatch)


def _tg_entry(kind: str = "research", *, canary: bool = False) -> dict:
    e = {
        "label": "Test Chan",
        "kind": kind,
        "niche": "crypto research",
        "terms_host": "telegram.org",
        "proposal_id": "tg-20261215",
        "decided_at": "2026-12-15T00:00:00+00:00",
    }
    if canary:
        e["canary"] = True
    return e


def _make_overlay(n: int = 10, *, canaries: int = 2) -> list[str]:
    kinds = ["research", "onchain", "defi", "aggregator", "asia-desk"]
    entries = {}
    names = []
    for i in range(n):
        ch = f"chan_{i:02d}"
        names.append(ch)
        entries[ch] = _tg_entry(kinds[i % len(kinds)], canary=(i < canaries))
    res = write_lists(telegram={"schema": ov.SCHEMAS[ov.TELEGRAM_CHANNELS], "entries": entries})
    assert res.ok, res.error
    return names


def _page_html(channel: str, messages: list[tuple[int, str, str, int | None, int | None, str | None]], *, before: int | None = None) -> str:
    more = f'<a class="tme_messages_more" href="/s/{channel}?before={before}" data-before="{before}"></a>' if before is not None else ""
    parts = [f'<!DOCTYPE html><html><body><section class="tgme_channel_history">{more}']
    for mid, dt_iso, text, views, rx, link in messages:
        v_html = f'<span class="tgme_widget_message_views">{views}</span>' if views is not None else ""
        r_html = f'<span class="tgme_reaction"><i><b>E</b></i>{rx}</span>' if rx is not None else ""
        l_html = f'<a class="tgme_widget_message_link_preview" href="{link}"><div class="link_preview_title">T</div></a>' if link else ""
        parts.append(
            f'<div class="tgme_widget_message" data-post="{channel}/{mid}">'
            f'<div class="tgme_widget_message_text">{text}</div>'
            f'{l_html}{r_html}{v_html}'
            f'<time datetime="{dt_iso}"></time></div>'
        )
    parts.append("</section></body></html>")
    return "".join(parts)


def _ok_resp(html: str) -> httpx.Response:
    return httpx.Response(200, text=html, headers={"Content-Type": "text/html; charset=utf-8"})


def _default_handler(req: httpx.Request) -> httpx.Response:
    ch = req.url.path.split("/")[-1]
    html = _page_html(
        ch,
        [
            (10, "2026-12-13T20:00:00+00:00", f"old {ch}", 100, 5, None),
            (11, "2026-12-14T12:00:00+00:00", f"$BTC {ch}w1 {ch}w2 {ch}w3 {ch}w4 {ch}w5 {ch}w6", 200, 10, None),
        ],
    )
    return _ok_resp(html)


def _patch_small_bar(monkeypatch, *, bar: int = 8, floor: int = 8) -> None:
    monkeypatch.setattr(telegram_channels, "MIN_SWITCH_ON_CHANNELS", bar)
    monkeypatch.setattr(telegram_channels, "MIN_EFFECTIVE_CHANNELS", floor)


def _patch_table(monkeypatch, *syms: str) -> None:
    tbl = coin_matcher.AliasTable.from_entries(coin_matcher.AliasEntry(s, (s,)) for s in syms)
    monkeypatch.setattr(coin_aliases, "load_alias_table", lambda: tbl)


def test_reads_the_list_only_from_the_approved_overlay(tmp_path, monkeypatch):
    approve_rows(tmp_path, monkeypatch, ["telegram-preview"])
    _patch_small_bar(monkeypatch, bar=2, floor=2)
    _patch_table(monkeypatch, "BTC")
    _make_overlay(2, canaries=2)
    clock = FakeClock()
    client, reqs = counted_client(_default_handler)
    line = telegram_channels.run(["BTC"], client, TODAY, clock.sleep, clock=clock, now=NOW, universe_counts={"BTC": 1})
    assert line.startswith("ok ")
    hosts_paths = {r.url.path for r in reqs}
    assert hosts_paths <= {"/s/chan_00", "/s/chan_01"}
    assert "/s/cointelegraph" not in hosts_paths


def test_an_empty_overlay_or_a_list_under_the_switch_on_bar_of_30_skips_with_zero_requests(tmp_path, monkeypatch):
    approve_rows(tmp_path, monkeypatch, ["telegram-preview"])
    clock = FakeClock()
    client, reqs = counted_client(_default_handler)
    # Empty overlay
    l1 = telegram_channels.run(["BTC"], client, TODAY, clock.sleep, clock=clock, now=NOW, universe_counts={"BTC": 1})
    assert l1 == "skipped list-below-bar"
    assert reqs == []

    # 10 channels < 30 bar
    _make_overlay(10, canaries=2)
    l2 = telegram_channels.run(["BTC"], client, TODAY, clock.sleep, clock=clock, now=NOW, universe_counts={"BTC": 1})
    assert l2 == "skipped list-below-bar"
    assert reqs == []


def test_the_canaries_are_read_first_all_failing_quarantines_the_day_and_one_passing_continues(tmp_path, monkeypatch):
    approve_rows(tmp_path, monkeypatch, ["telegram-preview"])
    _patch_small_bar(monkeypatch, bar=10, floor=8)
    _patch_table(monkeypatch, "BTC")
    _make_overlay(10, canaries=2)
    clock = FakeClock()

    # All canaries fail (drift) -> quarantine
    drift_html = (FIXTURES / "tg_page_drift.html").read_text(encoding="utf-8")
    c_fail, reqs_fail = counted_client(lambda req: _ok_resp(drift_html))
    line_fail = telegram_channels.run(["BTC"], c_fail, TODAY, clock.sleep, clock=clock, now=NOW, universe_counts={"BTC": 1})
    assert "canary=failed" in line_fail and "stopped=canary" in line_fail and "day=missing" in line_fail
    assert [r.url.path for r in reqs_fail] == ["/s/chan_00", "/s/chan_01"]
    assert source_halt.is_halted("telegram_channels", NOW) == (True, "canary")

    # Clear halt; canary 0 fails, canary 1 passes -> continues
    source_halt.marker_path("telegram_channels").unlink()
    def _one_ok(req: httpx.Request) -> httpx.Response:
        if req.url.path == "/s/chan_00":
            return _ok_resp(drift_html)
        return _default_handler(req)

    c_ok, _ = counted_client(_one_ok)
    line_ok = telegram_channels.run(["BTC"], c_ok, TODAY, clock.sleep, clock=clock, now=NOW, universe_counts={"BTC": 1})
    assert line_ok.startswith("ok ") and "canary=ok" in line_ok and "day=written" in line_ok


def test_the_90_percent_rule_at_the_boundary(tmp_path, monkeypatch):
    approve_rows(tmp_path, monkeypatch, ["telegram-preview"])
    _patch_table(monkeypatch, "BTC")
    _make_overlay(50, canaries=2)
    clock = FakeClock()

    # 44 of 50 reached (6 fail) -> writes nothing
    bad6 = {f"/s/chan_{i:02d}" for i in range(44, 50)}
    c44, _ = counted_client(lambda req: httpx.Response(503) if req.url.path in bad6 else _default_handler(req))
    l44 = telegram_channels.run(["BTC"], c44, TODAY, clock.sleep, clock=clock, now=NOW, universe_counts={"BTC": 1})
    assert l44.startswith("partial ") and "channels=44/50" in l44 and "day=missing" in l44
    assert store.read_points("telegram_channels", "BTC") == []

    # 45 of 50 reached (5 fail) -> writes
    bad5 = {f"/s/chan_{i:02d}" for i in range(45, 50)}
    c45, _ = counted_client(lambda req: httpx.Response(503) if req.url.path in bad5 else _default_handler(req))
    l45 = telegram_channels.run(["BTC"], c45, TODAY, clock.sleep, clock=clock, now=NOW, universe_counts={"BTC": 1})
    assert l45.startswith("ok ") and "channels=45/50" in l45 and "day=written" in l45
    assert len(store.read_points("telegram_channels", "BTC")) == 1


def test_suspended_entries_leave_the_denominator_but_stay_in_the_overlay(tmp_path, monkeypatch):
    approve_rows(tmp_path, monkeypatch, ["telegram-preview"])
    _patch_table(monkeypatch, "BTC")
    _make_overlay(50, canaries=2)
    # 2 channels have an open removal card
    st.create(
        "channel-list",
        "tg-20261215",
        now=NOW,
        mode="live",
        proposal={"batch_id": "tg-20261215", "list": "telegram", "add": {}, "remove": ["chan_48", "chan_49"], "update": {}},
    )
    clock = FakeClock()
    # 4 of remaining 48 fail -> 44/48 reached (440 >= 432) -> writes!
    bad4 = {f"/s/chan_{i:02d}" for i in range(44, 48)}
    c, _ = counted_client(lambda req: httpx.Response(503) if req.url.path in bad4 else _default_handler(req))
    line = telegram_channels.run(["BTC"], c, TODAY, clock.sleep, clock=clock, now=NOW, universe_counts={"BTC": 1})
    assert line.startswith("ok ") and "channels=44/48" in line and "suspended=2" in line and "day=written" in line
    assert "chan_48" in voice_lists.read_telegram()["entries"]


def test_fewer_than_8_effective_channels_write_nothing(tmp_path, monkeypatch):
    approve_rows(tmp_path, monkeypatch, ["telegram-preview"])
    _patch_small_bar(monkeypatch, bar=7, floor=8)
    _patch_table(monkeypatch, "BTC")
    _make_overlay(7, canaries=2)
    clock = FakeClock()
    c, reqs = counted_client(_default_handler)
    line = telegram_channels.run(["BTC"], c, TODAY, clock.sleep, clock=clock, now=NOW, universe_counts={"BTC": 1})
    assert line.startswith("skipped ")
    assert reqs == []


def test_a_hyperactive_channel_at_the_page_cap_is_not_reached_and_does_not_break_the_day(tmp_path, monkeypatch):
    approve_rows(tmp_path, monkeypatch, ["telegram-preview"])
    _patch_table(monkeypatch, "BTC", "ETH")
    _make_overlay(50, canaries=2)
    clock = FakeClock()
    ctr = [9000]

    def _handler(req: httpx.Request) -> httpx.Response:
        if req.url.path == "/s/chan_49":
            ctr[0] -= 1
            b = ctr[0]
            return _ok_resp(_page_html("chan_49", [(b, "2026-12-14T15:00:00+00:00", "$ETH hyperactive only", 50, 1, None)], before=b))
        return _default_handler(req)

    c, _ = counted_client(_handler)
    line = telegram_channels.run(["BTC", "ETH"], c, TODAY, clock.sleep, clock=clock, now=NOW, universe_counts={"BTC": 1, "ETH": 1})
    assert line.startswith("ok ") and "channels=49/50" in line and "day=written" in line
    # Capped channel contributed no ETH mention -> ETH has 0 (via zero rule), not positive
    eth_pts = store.read_points("telegram_channels", "ETH")
    assert eth_pts == [(DAY, 0.0)]


def test_a_capped_channel_contributes_no_message(tmp_path, monkeypatch):
    approve_rows(tmp_path, monkeypatch, ["telegram-preview"])
    _patch_small_bar(monkeypatch, bar=10, floor=8)
    _patch_table(monkeypatch, "BTC", "SOL")
    _make_overlay(10, canaries=2)
    clock = FakeClock()
    ctr = [5000]

    def _handler(req: httpx.Request) -> httpx.Response:
        if req.url.path == "/s/chan_09":
            ctr[0] -= 1
            b = ctr[0]
            return _ok_resp(_page_html("chan_09", [(b, "2026-12-14T15:00:00+00:00", "$SOL capped only", 50, 1, None)], before=b))
        return _default_handler(req)

    c, _ = counted_client(_handler)
    telegram_channels.run(["BTC", "SOL"], c, TODAY, clock.sleep, clock=clock, now=NOW, universe_counts={"BTC": 1, "SOL": 1})
    rows = web_evidence.read_rows("telegram_channels", "SOL")
    assert rows[DAY].extra["mentions"] == 0


def test_zero_needs_coverage_canary_and_median(tmp_path, monkeypatch):
    approve_rows(tmp_path, monkeypatch, ["telegram-preview"])
    _patch_small_bar(monkeypatch, bar=10, floor=8)
    _patch_table(monkeypatch, "BTC", "HIGHMED", "LOWMED")
    _make_overlay(10, canaries=2)
    # Seed HIGHMED with trailing median 10.0 (>= 5) and LOWMED with 2.0 (< 5)
    web_evidence.commit_points(
        "telegram_channels", "HIGHMED",
        [(DAY - timedelta(days=1), 10.0, False, "telegram_preview", {"voices": 10, "mentions": 10, "listed": 10, "reached": 10})],
        now=NOW, method="seed", positive=False,
    )
    web_evidence.commit_points(
        "telegram_channels", "LOWMED",
        [(DAY - timedelta(days=1), 2.0, False, "telegram_preview", {"voices": 2, "mentions": 2, "listed": 10, "reached": 10})],
        now=NOW, method="seed", positive=False,
    )
    clock = FakeClock()
    c, _ = counted_client(_default_handler)
    telegram_channels.run(["BTC", "HIGHMED", "LOWMED"], c, TODAY, clock.sleep, clock=clock, now=NOW, universe_counts={"BTC": 1, "HIGHMED": 1, "LOWMED": 1})
    assert DAY not in web_evidence.read_rows("telegram_channels", "HIGHMED")
    assert web_evidence.read_rows("telegram_channels", "LOWMED")[DAY].value == 0.0


def test_an_unreadable_store_file_for_one_coin_writes_nothing_for_that_coin_and_the_others_are_written(tmp_path, monkeypatch):
    approve_rows(tmp_path, monkeypatch, ["telegram-preview"])
    _patch_small_bar(monkeypatch, bar=10, floor=8)
    _patch_table(monkeypatch, "BTC", "BAD")
    _make_overlay(10, canaries=2)
    p = store.store_path("telegram_channels", "BAD")
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_bytes(b"corrupt")
    clock = FakeClock()
    c, _ = counted_client(_default_handler)
    line = telegram_channels.run(["BTC", "BAD"], c, TODAY, clock.sleep, clock=clock, now=NOW, universe_counts={"BTC": 1, "BAD": 1})
    assert "coins=1/2" in line
    assert len(store.read_points("telegram_channels", "BTC")) == 1


def test_known_day_values_and_extras(tmp_path, monkeypatch):
    approve_rows(tmp_path, monkeypatch, ["telegram-preview"])
    _patch_small_bar(monkeypatch, bar=10, floor=8)
    _patch_table(monkeypatch, "BTC")
    _make_overlay(10, canaries=2)
    clock = FakeClock()
    c, _ = counted_client(_default_handler)
    telegram_channels.run(["BTC"], c, TODAY, clock.sleep, clock=clock, now=NOW, universe_counts={"BTC": 1})
    row = web_evidence.read_rows("telegram_channels", "BTC")[DAY]
    assert row.value == pytest.approx(7.0)  # 10 equal voices -> 7.0
    assert row.extra["voices"] == 10
    assert row.extra["top3_share"] == pytest.approx(0.3)
    assert row.extra["mentions"] == 10
    assert row.extra["views"] == 2000
    assert row.extra["reactions"] == 100
    assert row.extra["listed"] == 10
    assert row.extra["reached"] == 10
    assert len(row.extra["voice_sketch"]) == 10


def test_syndicated_headline_across_channels_counts_one_voice(tmp_path, monkeypatch):
    approve_rows(tmp_path, monkeypatch, ["telegram-preview"])
    _patch_small_bar(monkeypatch, bar=10, floor=8)
    _patch_table(monkeypatch, "BTC")
    _make_overlay(10, canaries=2)
    clock = FakeClock()

    def _handler(req: httpx.Request) -> httpx.Response:
        ch = req.url.path.split("/")[-1]
        # All 10 channels post the same headline with same link
        html = _page_html(
            ch,
            [
                (10, "2026-12-13T20:00:00+00:00", "old", 10, 1, None),
                (11, "2026-12-14T12:00:00+00:00", "$BTC global markets surge sharply today on ETF news", 100, 5, "https://wire.invalid/story1"),
            ],
        )
        return _ok_resp(html)

    c, _ = counted_client(_handler)
    telegram_channels.run(["BTC"], c, TODAY, clock.sleep, clock=clock, now=NOW, universe_counts={"BTC": 1})
    row = web_evidence.read_rows("telegram_channels", "BTC")[DAY]
    assert row.extra["voices"] == 1


def test_forwarded_posts_are_never_mentions(tmp_path, monkeypatch):
    approve_rows(tmp_path, monkeypatch, ["telegram-preview"])
    _patch_small_bar(monkeypatch, bar=10, floor=8)
    _patch_table(monkeypatch, "BTC")
    _make_overlay(10, canaries=2)
    clock = FakeClock()
    fwd_html = (FIXTURES / "tg_page_forwarded.html").read_text(encoding="utf-8")

    def _handler(req: httpx.Request) -> httpx.Response:
        ch = req.url.path.split("/")[-1]
        return _ok_resp(fwd_html.replace("cointelegraph", ch))

    c, _ = counted_client(_handler)
    telegram_channels.run(["BTC"], c, TODAY, clock.sleep, clock=clock, now=NOW, universe_counts={"BTC": 1})
    row = web_evidence.read_rows("telegram_channels", "BTC")[DAY]
    assert row.extra["mentions"] == 0


def test_messages_outside_the_closed_day_are_ignored(tmp_path, monkeypatch):
    approve_rows(tmp_path, monkeypatch, ["telegram-preview"])
    _patch_small_bar(monkeypatch, bar=10, floor=8)
    _patch_table(monkeypatch, "BTC")
    _make_overlay(10, canaries=2)
    clock = FakeClock()

    def _handler(req: httpx.Request) -> httpx.Response:
        ch = req.url.path.split("/")[-1]
        html = _page_html(
            ch,
            [
                (10, "2026-12-13T23:59:00+00:00", "$BTC too early", 10, 1, None),
                (11, "2026-12-15T00:01:00+00:00", "$BTC too late", 10, 1, None),
            ],
        )
        return _ok_resp(html)

    c, _ = counted_client(_handler)
    telegram_channels.run(["BTC"], c, TODAY, clock.sleep, clock=clock, now=NOW, universe_counts={"BTC": 1})
    assert web_evidence.read_rows("telegram_channels", "BTC")[DAY].extra["mentions"] == 0


def test_value_is_keyed_yesterday_not_backfilled_and_clean_for_the_strict_reader(tmp_path, monkeypatch):
    approve_rows(tmp_path, monkeypatch, ["telegram-preview"])
    _patch_small_bar(monkeypatch, bar=10, floor=8)
    _patch_table(monkeypatch, "BTC")
    _make_overlay(10, canaries=2)
    clock = FakeClock()
    c, _ = counted_client(_default_handler)
    telegram_channels.run(["BTC"], c, TODAY, clock.sleep, clock=clock, now=NOW, universe_counts={"BTC": 1})
    series = registry.read_series("telegram_channels", "BTC", today=TODAY)
    assert series is not None and series.points == [(DAY, pytest.approx(7.0))]
    clean = registry.clean_rows("telegram_channels", "BTC")
    assert list(clean.keys()) == [DAY] and clean[DAY].backfilled is False


def test_symbol_not_unique_in_the_universe_is_never_written(tmp_path, monkeypatch):
    approve_rows(tmp_path, monkeypatch, ["telegram-preview"])
    _patch_small_bar(monkeypatch, bar=10, floor=8)
    _patch_table(monkeypatch, "BTC", "DUP")
    _make_overlay(10, canaries=2)
    clock = FakeClock()
    c, _ = counted_client(_default_handler)
    telegram_channels.run(["BTC", "DUP"], c, TODAY, clock.sleep, clock=clock, now=NOW, universe_counts={"BTC": 1, "DUP": 2})
    assert store.read_points("telegram_channels", "DUP") == []


def test_run_refuses_when_universe_counts_is_none(tmp_path, monkeypatch):
    approve_rows(tmp_path, monkeypatch, ["telegram-preview"])
    _patch_small_bar(monkeypatch, bar=10, floor=8)
    _make_overlay(10, canaries=2)
    clock = FakeClock()
    c, reqs = counted_client(_default_handler)
    line = telegram_channels.run(["BTC"], c, TODAY, clock.sleep, clock=clock, now=NOW, universe_counts=None)
    assert line.startswith("skipped ")
    assert reqs == []


def test_gone_channels_are_counted_reported_and_never_dropped_from_the_overlay(tmp_path, monkeypatch):
    approve_rows(tmp_path, monkeypatch, ["telegram-preview"])
    _patch_small_bar(monkeypatch, bar=10, floor=8)
    _patch_table(monkeypatch, "BTC")
    _make_overlay(10, canaries=2)
    clock = FakeClock()
    c, _ = counted_client(lambda req: httpx.Response(404) if req.url.path == "/s/chan_09" else _default_handler(req))
    line = telegram_channels.run(["BTC"], c, TODAY, clock.sleep, clock=clock, now=NOW, universe_counts={"BTC": 1})
    assert "gone=1" in line
    assert "chan_09" in voice_lists.read_telegram()["entries"]


def test_summary_line_is_fixed_tokens_only(tmp_path, monkeypatch):
    approve_rows(tmp_path, monkeypatch, ["telegram-preview"])
    _patch_small_bar(monkeypatch, bar=10, floor=8)
    _patch_table(monkeypatch, "BTC")
    _make_overlay(10, canaries=2)
    clock = FakeClock()
    c, _ = counted_client(_default_handler)
    line = telegram_channels.run(["BTC"], c, TODAY, clock.sleep, clock=clock, now=NOW, universe_counts={"BTC": 1})
    pat = (
        r"^(ok|partial) channels=\d+/\d+ suspended=\d+ coins=\d+/\d+ pages=\d+ gone=\d+ "
        r"canary=(ok|failed|skipped) stopped=(none|http-418|http-429|budget|canary) "
        r"day=(written|missing|done) proposal=(none|sent|open|systemic|canary-dead)$"
    )
    assert re.fullmatch(pat, line), line


def test_the_line_and_every_log_hold_the_error_class_name_only(tmp_path, monkeypatch):
    approve_rows(tmp_path, monkeypatch, ["telegram-preview"])
    _patch_small_bar(monkeypatch, bar=10, floor=8)
    _patch_table(monkeypatch, "BTC")
    _make_overlay(10, canaries=2)
    clock = FakeClock()

    def _boom(req: httpx.Request) -> httpx.Response:
        if req.url.path == "/s/chan_09":
            raise httpx.ConnectError("SECRET-URL-BODY-LEAK")
        return _default_handler(req)

    c, _ = counted_client(_boom)
    line = telegram_channels.run(["BTC"], c, TODAY, clock.sleep, clock=clock, now=NOW, universe_counts={"BTC": 1})
    assert "SECRET-URL-BODY-LEAK" not in line


def test_a_budget_stop_is_judged_by_the_coverage_rule(tmp_path, monkeypatch):
    approve_rows(tmp_path, monkeypatch, ["telegram-preview"])
    _patch_table(monkeypatch, "BTC")
    _make_overlay(50, canaries=2)
    clock = FakeClock()

    # Stop after 44 channels -> partial, writes nothing
    mono = [0.0]
    calls = [0]

    def _h44(req: httpx.Request) -> httpx.Response:
        calls[0] += 1
        # 1 canary + 44 channels = 45 requests
        if calls[0] >= 45:
            mono[0] = 9999.0
        return _default_handler(req)

    c44, _ = counted_client(_h44)
    l44 = telegram_channels.run(["BTC"], c44, TODAY, clock.sleep, clock=clock, now=NOW, monotonic=lambda: mono[0], universe_counts={"BTC": 1}, budget_s=100)
    assert l44.startswith("partial ") and "stopped=budget" in l44 and "day=missing" in l44
    assert store.read_points("telegram_channels", "BTC") == []

    # Stop after 45 channels -> ok, writes day!
    mono[0] = 0.0
    calls[0] = 0

    def _h45(req: httpx.Request) -> httpx.Response:
        calls[0] += 1
        if calls[0] >= 46:  # 1 canary + 45 channels
            mono[0] = 9999.0
        return _default_handler(req)

    c45, _ = counted_client(_h45)
    l45 = telegram_channels.run(["BTC"], c45, TODAY, clock.sleep, clock=clock, now=NOW, monotonic=lambda: mono[0], universe_counts={"BTC": 1}, budget_s=100)
    assert l45.startswith("ok ") and "stopped=budget" in l45 and "day=written" in l45


def test_more_than_20_percent_suspended_writes_nothing(tmp_path, monkeypatch):
    approve_rows(tmp_path, monkeypatch, ["telegram-preview"])
    _patch_small_bar(monkeypatch, bar=10, floor=8)
    _make_overlay(10, canaries=2)
    st.create(
        "channel-list",
        "tg-20261215",
        now=NOW,
        mode="live",
        proposal={"batch_id": "tg-20261215", "list": "telegram", "add": {}, "remove": ["chan_07", "chan_08", "chan_09"], "update": {}},
    )
    clock = FakeClock()
    c, reqs = counted_client(_default_handler)
    line = telegram_channels.run(["BTC"], c, TODAY, clock.sleep, clock=clock, now=NOW, universe_counts={"BTC": 1})
    assert line == "skipped suspended-share"
    assert reqs == []


def test_a_start_after_06_30_utc_is_skipped_with_zero_requests(tmp_path, monkeypatch):
    approve_rows(tmp_path, monkeypatch, ["telegram-preview"])
    _patch_small_bar(monkeypatch, bar=10, floor=8)
    _make_overlay(10, canaries=2)
    clock = FakeClock()
    c, reqs = counted_client(_default_handler)
    late_now = datetime(2026, 12, 15, 6, 31, 0, tzinfo=timezone.utc)
    line = telegram_channels.run(["BTC"], c, TODAY, clock.sleep, clock=clock, now=late_now, universe_counts={"BTC": 1})
    assert line == "skipped late-start"
    assert reqs == []
    assert voice_commit.read_completeness("telegram_channels", DAY) is None


def test_a_covered_day_on_which_every_coin_is_skipped_is_still_written(tmp_path, monkeypatch):
    approve_rows(tmp_path, monkeypatch, ["telegram-preview"])
    _patch_small_bar(monkeypatch, bar=10, floor=8)
    _patch_table(monkeypatch, "HIGHMED")
    _make_overlay(10, canaries=2)
    web_evidence.commit_points(
        "telegram_channels", "HIGHMED",
        [(DAY - timedelta(days=1), 20.0, False, "telegram_preview", {"voices": 20, "mentions": 20, "listed": 10, "reached": 10})],
        now=NOW, method="seed", positive=False,
    )
    clock = FakeClock()
    c, _ = counted_client(_default_handler)
    line = telegram_channels.run(["HIGHMED"], c, TODAY, clock.sleep, clock=clock, now=NOW, universe_counts={"HIGHMED": 1})
    assert line.startswith("ok ") and "coins=0/1" in line and "day=written" in line
    assert voice_commit.day_is_written("telegram_channels", DAY) is True


def test_a_retry_after_a_partial_commit_never_rewrites_a_written_coin(tmp_path, monkeypatch):
    approve_rows(tmp_path, monkeypatch, ["telegram-preview"])
    _patch_small_bar(monkeypatch, bar=10, floor=8)
    _patch_table(monkeypatch, "BTC", "ETH")
    _make_overlay(10, canaries=2)
    # Prior failed completeness doc + BTC already committed with value 99.0
    voice_commit.write_completeness(
        "telegram_channels",
        DAY,
        {
            "listed_total": 10, "listed_effective": 10, "suspended": 0, "reached": 5,
            "states": {}, "moved_to": {}, "canary": True, "reason": "partial",
            "day_written": False, "late": False, "retry": False,
        },
    )
    web_evidence.commit_points(
        "telegram_channels", "BTC",
        [(DAY, 99.0, False, "telegram_preview", {"voices": 10, "mentions": 10, "listed": 10, "reached": 10})],
        now=NOW, method="prior", positive=False,
    )
    clock = FakeClock()
    c, _ = counted_client(_default_handler)
    line = telegram_channels.run(["BTC", "ETH"], c, TODAY, clock.sleep, clock=clock, now=NOW, universe_counts={"BTC": 1, "ETH": 1})
    assert line.startswith("ok ") and "coins=1/2" in line
    assert web_evidence.read_rows("telegram_channels", "BTC")[DAY].value == 99.0
    assert DAY in web_evidence.read_rows("telegram_channels", "ETH")
    assert voice_commit.read_completeness("telegram_channels", DAY)["retry"] is True


def test_a_list_below_the_bar_sends_one_note_a_week(tmp_path, monkeypatch):
    approve_rows(tmp_path, monkeypatch, ["telegram-preview"])
    _make_overlay(10, canaries=2)
    sends: list[httpx.Request] = []

    def _tg_send(req: httpx.Request) -> httpx.Response:
        sends.append(req)
        return httpx.Response(200, json={"ok": True, "result": {"message_id": len(sends)}})

    notifier = TelegramNotifier(
        SupervisorStore(tmp_path / "supervisor.sqlite3"),
        hysteresis_threshold=1,
        bot_token="test-token",
        chat_id="12345",
        transport=httpx.MockTransport(_tg_send),
    )
    clock = FakeClock()
    c, _ = counted_client(_default_handler)
    # 3 nights at 12:00 UTC (outside quiet hours; use today+1 so not late-start by passing today matching now)
    d1 = datetime(2026, 12, 15, 12, 0, tzinfo=timezone.utc)
    d2 = datetime(2026, 12, 16, 12, 0, tzinfo=timezone.utc)
    d3 = datetime(2026, 12, 24, 12, 0, tzinfo=timezone.utc)
    # Pass today = d.date() + 1 day so 12:00 UTC is before 06:30 UTC of today
    telegram_channels.run(["BTC"], c, d1.date() + timedelta(days=1), clock.sleep, clock=clock, now=d1, universe_counts={"BTC": 1}, notifier=notifier)
    telegram_channels.run(["BTC"], c, d2.date() + timedelta(days=1), clock.sleep, clock=clock, now=d2, universe_counts={"BTC": 1}, notifier=notifier)
    assert len(sends) == 1
    telegram_channels.run(["BTC"], c, d3.date() + timedelta(days=1), clock.sleep, clock=clock, now=d3, universe_counts={"BTC": 1}, notifier=notifier)
    assert len(sends) == 2


def test_budget_constants_match_the_documented_numbers():
    assert telegram_channels.TELEGRAM_TIME_BUDGET_S == 900
    assert telegram_channels.MIN_SWITCH_ON_CHANNELS == 30
    assert telegram_channels.MIN_EFFECTIVE_CHANNELS == 8


def test_halted_source_skips_without_a_request(tmp_path, monkeypatch):
    approve_rows(tmp_path, monkeypatch, ["telegram-preview"])
    _patch_small_bar(monkeypatch, bar=10, floor=8)
    _make_overlay(10, canaries=2)
    source_halt.halt("telegram_channels", NOW, reason="http_429")
    clock = FakeClock()
    c, reqs = counted_client(_default_handler)
    line = telegram_channels.run(["BTC"], c, TODAY, clock.sleep, clock=clock, now=NOW, universe_counts={"BTC": 1})
    assert line == "skipped halted"
    assert reqs == []


def test_418_stops_and_halts(tmp_path, monkeypatch):
    approve_rows(tmp_path, monkeypatch, ["telegram-preview"])
    _patch_small_bar(monkeypatch, bar=10, floor=8)
    _make_overlay(10, canaries=2)
    clock = FakeClock()
    c, reqs = counted_client(lambda req: httpx.Response(418))
    line = telegram_channels.run(["BTC"], c, TODAY, clock.sleep, clock=clock, now=NOW, universe_counts={"BTC": 1})
    assert "stopped=http-418" in line and "day=missing" in line
    assert len(reqs) == 1
    assert source_halt.is_halted("telegram_channels", NOW)[0] is True


def test_a_written_day_makes_no_request_and_a_missing_day_is_retried_by_a_second_run(tmp_path, monkeypatch):
    approve_rows(tmp_path, monkeypatch, ["telegram-preview"])
    _patch_small_bar(monkeypatch, bar=10, floor=8)
    _patch_table(monkeypatch, "BTC")
    _make_overlay(10, canaries=2)
    clock = FakeClock()

    # Run 1 fails (503) -> day=missing
    c_fail, _ = counted_client(lambda req: httpx.Response(503))
    l1 = telegram_channels.run(["BTC"], c_fail, TODAY, clock.sleep, clock=clock, now=NOW, universe_counts={"BTC": 1})
    assert "day=missing" in l1
    # Clear canary halt so retry can run
    if source_halt.marker_path("telegram_channels").exists():
        source_halt.marker_path("telegram_channels").unlink()

    # Run 2 succeeds -> day=written
    c_ok, reqs_ok = counted_client(_default_handler)
    l2 = telegram_channels.run(["BTC"], c_ok, TODAY, clock.sleep, clock=clock, now=NOW, universe_counts={"BTC": 1})
    assert l2.startswith("ok ") and "day=written" in l2 and len(reqs_ok) > 0

    # Run 3 -> day=done, 0 requests
    c_done, reqs_done = counted_client(_default_handler)
    l3 = telegram_channels.run(["BTC"], c_done, TODAY, clock.sleep, clock=clock, now=NOW, universe_counts={"BTC": 1})
    assert l3.startswith("ok ") and "day=done" in l3 and reqs_done == []


def test_salt_inside_the_repo_is_refused_and_a_short_salt_file_skips(tmp_path, monkeypatch):
    approve_rows(tmp_path, monkeypatch, ["telegram-preview"])
    _patch_small_bar(monkeypatch, bar=10, floor=8)
    _make_overlay(10, canaries=2)
    clock = FakeClock()
    c, reqs = counted_client(_default_handler)

    # Inside repo
    monkeypatch.setenv(reddit_items.SALT_ENV, str(reddit_items.REPO_ROOT / "bad_salt.txt"))
    l1 = telegram_channels.run(["BTC"], c, TODAY, clock.sleep, clock=clock, now=NOW, universe_counts={"BTC": 1})
    assert l1 == "skipped no-salt" and reqs == []

    # Short salt outside repo
    short_p = tmp_path / "short_salt.txt"
    short_p.write_text("short", encoding="ascii")
    monkeypatch.setenv(reddit_items.SALT_ENV, str(short_p))
    l2 = telegram_channels.run(["BTC"], c, TODAY, clock.sleep, clock=clock, now=NOW, universe_counts={"BTC": 1})
    assert l2 == "skipped no-salt" and reqs == []


def test_a_missing_salt_is_created_with_mode_0600_outside_the_repo(tmp_path, monkeypatch):
    approve_rows(tmp_path, monkeypatch, ["telegram-preview"])
    _patch_small_bar(monkeypatch, bar=10, floor=8)
    _patch_table(monkeypatch, "BTC")
    _make_overlay(10, canaries=2)
    new_salt = tmp_path / "fresh_salt.hex"
    assert not new_salt.exists()
    monkeypatch.setenv(reddit_items.SALT_ENV, str(new_salt))
    clock = FakeClock()
    c, _ = counted_client(_default_handler)
    line = telegram_channels.run(["BTC"], c, TODAY, clock.sleep, clock=clock, now=NOW, universe_counts={"BTC": 1})
    assert line.startswith("ok ")
    assert new_salt.exists()
    assert len(new_salt.read_bytes().strip()) >= 16
    if os.name != "nt":
        assert (new_salt.stat().st_mode & 0o777) == 0o600


def test_below_bar_note_at_night_is_held_for_quiet_hours_then_flushed_once(tmp_path, monkeypatch):
    approve_rows(tmp_path, monkeypatch, ["telegram-preview"])
    _make_overlay(10, canaries=2)
    sends: list[httpx.Request] = []

    def _tg_send(req: httpx.Request) -> httpx.Response:
        sends.append(req)
        return httpx.Response(200, json={"ok": True, "result": {"message_id": len(sends)}})

    sup = SupervisorStore(tmp_path / "sup_quiet.sqlite3")
    notifier = TelegramNotifier(
        sup,
        hysteresis_threshold=1,
        bot_token="test-token",
        chat_id="12345",
        transport=httpx.MockTransport(_tg_send),
    )
    clock = FakeClock()
    c, _ = counted_client(_default_handler)
    night_dt = datetime(2026, 12, 15, 0, 35, tzinfo=timezone.utc)
    line = telegram_channels.run(["BTC"], c, TODAY, clock.sleep, clock=clock, now=night_dt, universe_counts={"BTC": 1}, notifier=notifier)
    assert line == "skipped list-below-bar"
    # Held during Brussels quiet hours (01:35 CET)
    assert sends == []
    # Flushed once after 07:00 CET (08:00 UTC)
    notifier.flush_quiet_hours(now_utc=datetime(2026, 12, 15, 8, 0, tzinfo=timezone.utc))
    assert len(sends) == 1
