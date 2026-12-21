"""Tests for P1a helper rows in api.analytics.attention.sources (WP6 step 45, AC-16, X-9)."""

from __future__ import annotations

from datetime import date, datetime, timedelta, timezone
from typing import get_args

import pytest

from api.analytics.attention import sources as src
from api.data.attention import web_evidence
from api.models.discovery import SourceReason, SourceState
from api.scripts import social_gate
from api.tests.analytics.attention.test_sources import COINS, TODAY, row, world
from api.tests.network_guard import deny_network


@pytest.fixture(autouse=True)
def _no_net(monkeypatch):
    deny_network(monkeypatch)


@pytest.fixture
def live(isolated_cache, tmp_path, monkeypatch):
    monkeypatch.delenv("X_LIVE", raising=False)
    world(tmp_path, monkeypatch, COINS, cats={"ai": list(COINS)})
    src.clear_cache()
    return tmp_path


def test_two_helper_rows_are_added_after_the_existing_rows_with_state_off_while_the_switch_is_off(live):
    resp = src.build_sources(TODAY)
    ids = [r.id for r in resp.sources]
    # Pin move (P1c step 9, P2 step 2): append dex_volume_ctx and P2 keyed rows.
    assert ids[-10:] == [
        "perp_oi", "dex_activity", "telegram_channels", "news_gov", "dex_volume_ctx",
        "github_dev_ev", "youtube_channels", "farcaster", "tiktok_rotated", "reddit_monid",
    ]
    for sid in ("perp_oi", "dex_activity"):
        r = row(resp, sid)
        assert r.kind == "helper"
        assert r.weight is None
        assert r.state == "switched-off"  # P3 AC-16 panel states (pin move, P1a X-9)
        assert r.chart_health is not None


def test_rows_never_enter_live_or_total_sources_or_live_weight(live, monkeypatch):
    base = src.build_sources(TODAY)
    monkeypatch.setattr(social_gate, "source_enabled", lambda sid, **kw: (True, "enabled by owner"))
    now = datetime(TODAY.year, TODAY.month, TODAY.day, 7, 30, tzinfo=timezone.utc)
    for i in range(1, 35):
        d = TODAY - timedelta(days=i)
        web_evidence.commit_point("perp_oi_binance", "A", d, 1000.0 + i, now=now, method="test", positive=True)
    src.clear_cache()
    after = src.build_sources(TODAY)
    assert after.total_sources == base.total_sources
    assert after.live_sources == base.live_sources
    assert after.live_weight == base.live_weight


def test_existing_rows_and_their_order_are_unchanged(live):
    ids = [r.id for r in src.build_sources(TODAY).sources]
    assert ids[:-10] == [
        "wikipedia", "trends", "reddit", "xsearch", "exchange_activity", "github_dev", "defillama",
        "binance", "coinbase", "kraken", "hyperliquid", "coingecko", "universe", "narratives",
    ]


def test_row_state_follows_the_store_reader(live, monkeypatch):
    monkeypatch.setattr(social_gate, "source_enabled", lambda sid, **kw: (True, "enabled by owner"))
    src.clear_cache()
    # No data -> unavailable
    r0 = row(src.build_sources(TODAY), "perp_oi")
    assert r0.state == "missing"  # P3 AC-16 panel states (pin move)
    assert r0.reason == "missing"  # P3 AC-16 (pin move)

    # 5 days -> insufficient-history (each day collected on day + 1)
    for i in range(1, 6):
        d = TODAY - timedelta(days=i)
        col_now = datetime(d.year, d.month, d.day, 7, 30, tzinfo=timezone.utc) + timedelta(days=1)
        web_evidence.commit_point("perp_oi_binance", "A", d, 1000.0 + i, now=col_now, method="test", positive=True)
    src.clear_cache()
    r1 = row(src.build_sources(TODAY), "perp_oi")
    assert r1.state == "young"  # P3 AC-16 (pin move)
    assert r1.history_days == 5

    # 90+ days -> ok
    for i in range(6, 95):
        d = TODAY - timedelta(days=i)
        col_now = datetime(d.year, d.month, d.day, 7, 30, tzinfo=timezone.utc) + timedelta(days=1)
        web_evidence.commit_point("perp_oi_binance", "A", d, 1000.0 + i, now=col_now, method="test", positive=True)
    src.clear_cache()
    r2 = row(src.build_sources(TODAY), "perp_oi")
    # P3 AC-16: 90+ days but only coin A of the eligible coins has data -> "partial" (coverage < 90%).
    assert r2.state == "partial"
    assert r2.history_days >= 90


def test_no_new_state_or_reason_value(live):
    resp = src.build_sources(TODAY)
    states = set(get_args(SourceState))
    reasons = set(get_args(SourceReason))
    for r in resp.sources:
        assert r.state in states
        assert r.reason in reasons


def test_response_adds_rows_only(live):
    resp = src.build_sources(TODAY)
    assert set(resp.model_dump().keys()) == {
        "as_of", "universe_size", "eligible_size", "live_sources", "total_sources",
        "live_weight", "newest", "sources", "trends_keyword", "trends_watch", "collector", "chart_health",
    }
