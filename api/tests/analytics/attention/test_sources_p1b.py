"""WP6 Step 47: P1b sources panel additive helper row tests (AC-16)."""
from __future__ import annotations

from datetime import date, datetime, timedelta, timezone

import pytest

from api.analytics.attention import sources as src
from api.data.attention import web_evidence
from api.scripts import social_gate
from api.tests.analytics.attention.test_sources import COINS, TODAY, row as _row, world
from api.tests.network_guard import deny_network

END = TODAY - timedelta(days=1)
NOW = datetime(TODAY.year, TODAY.month, TODAY.day, 0, 35, tzinfo=timezone.utc)


@pytest.fixture(autouse=True)
def _no_net(monkeypatch):
    deny_network(monkeypatch)


@pytest.fixture
def live(isolated_cache, tmp_path, monkeypatch):
    monkeypatch.delenv("X_LIVE", raising=False)
    world(tmp_path, monkeypatch, COINS, cats={"ai": list(COINS)})
    src.clear_cache()
    return tmp_path


def test_two_helper_rows_follow_the_p1a_rows_with_state_off_while_the_switch_is_off(live):
    resp = src.build_sources(TODAY)
    ids = [r.id for r in resp.sources]
    # Pin move (P1c step 9, P2 step 2): append dex_volume_ctx and P2 keyed rows.
    assert ids[-10:] == [
        "perp_oi", "dex_activity", "telegram_channels", "news_gov", "dex_volume_ctx",
        "github_dev_ev", "youtube_channels", "farcaster", "tiktok_rotated", "reddit_monid",
    ]
    for sid in ("telegram_channels", "news_gov"):
        r = _row(resp, sid)
        assert r.kind == "helper"
        assert r.weight is None
        assert r.state == "switched-off"  # P3 AC-16 panel states (pin move, P1b X-9)
        assert r.chart_health is not None


def _seed_clean_days(store_name: str, count: int) -> None:
    for c in COINS:
        for i in range(count):
            d = END - timedelta(days=i)
            now_d = datetime(d.year, d.month, d.day, 0, 35, tzinfo=timezone.utc) + timedelta(days=1)
            row = (d, 3.0, False, "p1b", {"voices": 3, "mentions": 3, "listed": 10, "reached": 10})
            web_evidence.commit_points(store_name, c, [row], now=now_d, method="test", positive=False)


def test_rows_never_enter_live_or_total_sources_or_live_weight(live, monkeypatch):
    base = src.build_sources(TODAY)
    monkeypatch.setattr(social_gate, "source_enabled", lambda sid, **kw: (True, "enabled by owner"))
    for sid in ("telegram_channels", "news_gov"):
        _seed_clean_days(sid, 95)
    src.clear_cache()
    after = src.build_sources(TODAY)
    assert after.live_sources == base.live_sources
    assert after.total_sources == base.total_sources
    assert after.live_weight == base.live_weight


def test_state_follows_the_strict_store_reader(live, monkeypatch):
    monkeypatch.setattr(social_gate, "source_enabled", lambda sid, **kw: (True, "enabled by owner"))
    # Empty -> unavailable
    r_unavail = _row(src.build_sources(TODAY), "telegram_channels")
    assert r_unavail.state == "missing"  # P3 AC-16 panel states (pin move)

    # 10 days -> insufficient-history
    _seed_clean_days("telegram_channels", 10)
    src.clear_cache()
    r_ins = _row(src.build_sources(TODAY), "telegram_channels")
    assert r_ins.state == "young"  # P3 AC-16 (pin move)
    assert r_ins.history_days == 10

    # 95 days -> ok
    _seed_clean_days("telegram_channels", 95)
    src.clear_cache()
    r_ok = _row(src.build_sources(TODAY), "telegram_channels")
    # P3 AC-16: 95 clean days, but the fixture carries no voice sketch, so breadth is under the floor of 8.
    assert r_ok.state == "low-breadth"


def test_no_new_state_or_reason_value(live):
    # P3 (AC-16) adds the nine panel states additively; the old values stay valid.
    allowed_states = {"ok", "off", "insufficient-history", "stale", "unavailable", "warning", "young", "low-breadth",
                      "not-applicable", "missing", "partial", "paused", "switched-off", "ended"}
    resp = src.build_sources(TODAY)
    for sid in ("telegram_channels", "news_gov"):
        assert _row(resp, sid).state in allowed_states


def test_response_adds_rows_only(live):
    resp = src.build_sources(TODAY)
    assert hasattr(resp, "sources")
    assert _row(resp, "telegram_channels").label == "Telegram channels (public preview)"
    assert _row(resp, "news_gov").label == "News, newsletters, forums and Hacker News"
