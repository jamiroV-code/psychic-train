"""WP2 Step 7: Context facts (FR-23) and context metrics (FR-24, V-09, F-9..F-11, score invariance)."""
from __future__ import annotations

import math
from datetime import UTC, date, datetime, timedelta

import pytest

from api.analytics.attention import context_metrics as cm, discovery
from api.data.attention import store, web_evidence
from api.data.attention.types import SourceSeries
from api.tests.analytics.attention.conftest import TODAY
from api.tests.analytics.attention.test_discovery import END, gain, world
from api.tests.network_guard import deny_network


@pytest.fixture(autouse=True)
def _no_network(monkeypatch):
    deny_network(monkeypatch)


@pytest.mark.parametrize(
    "early_pct, late_pct, expected",
    [
        (40.0, 5.0, 0.2877),
        (40.0, -2.0, 0.3567),
        (40.0, 0.1, 0.3355),
        (-10.0, 20.0, -0.2877),
    ],
    ids=["e40-l5", "e40-lm2", "e40-l0.1", "em10-l20"],
)
def test_v09_early_vs_late_golden(early_pct, late_pct, expected):
    val = cm.early_vs_late(early_pct, late_pct)
    assert val is not None
    assert val == pytest.approx(expected, abs=0.0005)


def test_early_vs_late_missing_when_side_empty_or_non_positive_factor():
    assert cm.early_vs_late(None, 5.0) is None
    assert cm.early_vs_late(10.0, None) is None
    assert cm.early_vs_late(-100.0, 5.0) is None
    assert cm.early_vs_late(10.0, -100.0) is None


@pytest.mark.parametrize(
    "coin_ret, btc_ret, expected_range",
    [
        (1.05, 1.00, "<= +5%"),      # ln(1.05) = 0.04879 <= 0.05
        (1.06, 1.00, "+5% to +20%"),  # ln(1.06) = 0.05827
        (1.22, 1.00, "+5% to +20%"),  # ln(1.22) = 0.19885 <= 0.20
        (1.23, 1.00, "> +20%"),       # ln(1.23) = 0.20701 > 0.20
    ],
    ids=["at-5pct", "above-5pct", "at-20pct", "above-20pct"],
)
def test_f11_prior_7d_excess_return_ranges(coin_ret, btc_ret, expected_range):
    d1 = date(2026, 12, 16)
    d0 = d1 - timedelta(days=7)
    val, rng = cm.prior_7d_excess_vs_btc({d0: 100.0, d1: 100.0 * coin_ret}, {d0: 50000.0, d1: 50000.0 * btc_ret}, d1)
    assert val == pytest.approx(math.log(coin_ret) - math.log(btc_ret), abs=1e-9)
    assert rng == expected_range


def test_f9_participation_breadth_group_counts_once():
    groups = {"search": ["trends", "wikipedia"], "video": ["youtube_channels", "tiktok_rotated"]}
    thresholds = {"telegram_channels": 35.0, "trends": 10.0, "wikipedia": 10.0, "youtube_channels": 35.0}
    weights = {"telegram_channels": 16, "trends": 5, "wikipedia": 4, "youtube_channels": 3, "tiktok_rotated": 2}
    # Both trends and wikipedia rising -> search group counts ONCE (not twice)
    rg, gwd = cm.participation_breadth(
        {"telegram_channels": 40.0, "trends": 20.0, "wikipedia": 15.0, "youtube_channels": 5.0},
        groups,
        thresholds,
        10.0,
        weights,
    )
    assert gwd == 3  # telegram_channels, search, video
    assert rg == 2   # telegram_channels + search


def test_score_invariance_with_and_without_context_facts(isolated_cache, tmp_path, monkeypatch):
    """D3-7: attaching context facts and v4 metrics must never alter any score, weight, or trigger field."""
    world(tmp_path, monkeypatch, {"A": 5e7, "B": 5e7, "C": 5e7}, cats={"ai": ["A", "B", "C"]})
    gain("A")
    gain("B", factor=2.5)
    gain("C", factor=1.5)

    baseline = discovery.build_discovery(30, today=TODAY)

    # Seed context facts + close_1d for A and BTC
    d1 = END
    d0 = d1 - timedelta(days=7)
    store.write_series(SourceSeries("funding_binance", "A", [(d1, 0.0002)], "ok"), today=TODAY)
    store.write_series(SourceSeries("taker_ratio_binance", "A", [(d1, 1.15)], "ok"), today=TODAY)
    store.write_series(SourceSeries("close_1d", "A", [(d0, 10.0), (d1, 12.5)], "ok"), today=TODAY)
    store.write_series(SourceSeries("close_1d", "BTC", [(d0, 90000.0), (d1, 90000.0)], "ok"), today=TODAY)
    now_utc = datetime(TODAY.year, TODAY.month, TODAY.day, 12, 0, tzinfo=UTC)
    web_evidence.commit_points(
        "dex_activity",
        "A",
        [(d1, 100.0, False, "dexscreener", {"buys": 60, "sells": 40, "pools": 3})],
        now=now_utc,
        method="dexscreener-pools-24h",
    )

    with_ctx = discovery.build_discovery(30, today=TODAY)
    assert len(with_ctx.categories) == len(baseline.categories)
    for c_base, c_ctx in zip(baseline.categories, with_ctx.categories):
        assert (c_base.id, c_base.score, c_base.median, c_base.coins_used, c_base.gaining_count, c_base.ranked) == (
            c_ctx.id, c_ctx.score, c_ctx.median, c_ctx.coins_used, c_ctx.gaining_count, c_ctx.ranked
        )
        assert c_ctx.metrics is not None
        assert c_ctx.metrics.coverage_ratio == pytest.approx(1.0)
        for coin_b, coin_c in zip(c_base.coins, c_ctx.coins):
            assert (coin_b.symbol, coin_b.change, coin_b.raw_change, coin_b.covered_weight,
                    coin_b.rising_weight, coin_b.trigger) == (
                coin_c.symbol, coin_c.change, coin_c.raw_change, coin_c.covered_weight,
                coin_c.rising_weight, coin_c.trigger
            )

    coin_a = next(c for c in with_ctx.categories[0].coins if c.symbol == "A")
    assert coin_a.context is not None
    assert coin_a.context.funding_binance == pytest.approx(0.0002)
    assert coin_a.context.taker_ratio == pytest.approx(1.15)
    assert coin_a.context.buy_share == pytest.approx(0.6)
    assert coin_a.metrics is not None
    assert coin_a.metrics.prior_7d_excess_range == "> +20%"
