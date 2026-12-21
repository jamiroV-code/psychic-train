"""Owner decision 21-12-26: exchange OI archive days count for the perp_oi history gate and scoring; calibration
and every other backfilled store keep excluding them. No network."""

from __future__ import annotations

from datetime import date, datetime, timedelta, timezone

import pytest

from api.analytics.attention.calibration import clean_days
from api.data.attention import registry, web_evidence
from api.tests.network_guard import deny_network

TODAY = date(2026, 12, 21)
NOW = datetime(2026, 12, 21, 7, 30, tzinfo=timezone.utc)
DAYS = [TODAY - timedelta(days=i) for i in range(60, 0, -1)]   # 60 backfilled days ending yesterday


@pytest.fixture(autouse=True)
def _no_network(monkeypatch):
    deny_network(monkeypatch)


def _commit(store_name: str, method: str, provider: str, *, backfilled: bool = True, sym: str = "BTC") -> None:
    rows = [(d, 1000.0 + i, backfilled, provider, {"window_end_utc": NOW.isoformat()}) for i, d in enumerate(DAYS)]
    assert web_evidence.commit_points(store_name, sym, rows, now=NOW, method=method, positive=True) == len(DAYS)


@pytest.mark.parametrize("store_name,method,provider", [
    ("perp_oi_binance", "binance-metrics-archive", "binance-vision"),
    ("perp_oi_binance", "binance-oi-hist-1d", "binance"),
    ("perp_oi_cex", "bybit-oi-1d", "bybit"),
    ("perp_oi_cex", "okx-oi-1d", "okx"),
    ("github_dev_ev", "github-graphql-28d", "github"),
])
def test_exchange_oi_archive_days_pass_the_history_gate(isolated_cache, store_name, method, provider):
    _commit(store_name, method, provider)
    series = registry.read_series(store_name, "BTC", TODAY, min_days=37)
    assert series.state == "ok"
    assert len(series.points) == len(DAYS)


@pytest.mark.parametrize("store_name,method,provider", [
    ("perp_oi_binance", "binance-metrics-archive", "binance-vision"),
    ("github_dev_ev", "github-graphql-28d", "github"),
])
def test_calibration_still_skips_backfilled_archive_days(isolated_cache, store_name, method, provider):
    _commit(store_name, method, provider)
    ok, why = clean_days._input_is_clean(store_name, "BTC", DAYS[10], evidence_cache={})
    assert (ok, why) == (False, "backfilled")


def test_other_backfilled_stores_are_unchanged(isolated_cache):
    # A backfilled row of another evidence store, even with an archive-like method, still never counts.
    _commit("dex_activity", "binance-metrics-archive", "dexscreener")
    assert registry.read_series("dex_activity", "BTC", TODAY, min_days=37).points == []
    # A perp_oi store row from a method that is not an exchange archive does not count either.
    _commit("perp_oi_hyperliquid", "hl-meta-and-ctxs", "hyperliquid")
    assert registry.read_series("perp_oi_hyperliquid", "BTC", TODAY, min_days=37).points == []


def test_only_the_named_stores_and_methods_are_exempt():
    assert set(registry.SCORING_ARCHIVE_METHODS) == {"perp_oi_binance", "perp_oi_cex", "github_dev_ev"}
    from api.data.attention import github_dev
    assert registry.SCORING_ARCHIVE_METHODS["github_dev_ev"] == frozenset({github_dev.METHOD})
    from api.data.attention import oi_archive, perp_oi_cex
    assert oi_archive.METHOD in registry.SCORING_ARCHIVE_METHODS["perp_oi_binance"]
    assert {"bybit-oi-1d", "okx-oi-1d"} == set(registry.SCORING_ARCHIVE_METHODS[perp_oi_cex.STORE_NAME])
