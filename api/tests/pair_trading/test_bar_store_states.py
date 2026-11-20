"""Bar store states (Phase 02 Step B2): identity first, then not-collected-yet, stale, source-unavailable."""
from __future__ import annotations

from datetime import datetime, timedelta, timezone

import pytest

from api.data.pair_trading import bar_store, sources
from api.tests.pair_trading.fixtures.bars.helpers import NOW, bars, install, ts

DAY = datetime(2026, 11, 18, tzinfo=timezone.utc)
A, B = ts("2026-11-18"), ts("2026-11-19")


@pytest.fixture(autouse=True)
def _registry(tmp_path, monkeypatch, isolated_cache):
    install(tmp_path, monkeypatch)


def _iso(t):
    return t.strftime("%Y-%m-%dT%H:%M:%SZ")


def test_identity_unverified_returns_no_frame():
    s = bar_store.read_bars("unverified-fixture", "1m", A, B, now=NOW)
    assert s.state == "identity-unverified" and s.frame.empty and s.market is None


def test_no_market_data_source_returns_no_frame():
    for cid in ("nomarket-fixture", "not-in-the-registry"):
        s = bar_store.read_bars(cid, "1m", A, B, now=NOW)
        assert s.state == "no-market-data-source" and s.frame.empty


def test_verified_market_without_bars_reads_not_collected_yet():
    s = bar_store.read_bars("quiet-fixture", "1m", A, B, now=NOW)
    assert s.state == "not-collected-yet" and s.frame.empty and s.first_bar is None


def test_unapproved_source_reads_source_not_approved(tmp_path, monkeypatch):
    install(tmp_path, monkeypatch, approved=("bybit-spot",))
    s = bar_store.read_bars("bitcoin", "1m", A, B, source_id="binance-spot", now=NOW)
    assert s.state == "source-not-approved" and s.frame.empty


def test_stale_comes_from_the_last_successful_sweep_not_the_bar_age():
    bar_store.write_bars("bitcoin", "binance-spot", "BTCUSDT", "1d", bars(DAY - timedelta(days=30), 2, "1d"),
                         now=NOW)
    sources.record_status("binance-spot", ok=True, at=_iso(NOW - timedelta(minutes=5)))
    assert bar_store.read_bars("bitcoin", "1d", ts("2026-10-01"), B, now=NOW).state == "ok"
    sources.record_status("binance-spot", ok=True, at=_iso(NOW - timedelta(hours=3)))   # stale_after 7200 s
    assert bar_store.read_bars("bitcoin", "1d", ts("2026-10-01"), B, now=NOW).state == "stale"


def test_failed_source_keeps_last_good_bars_with_unavailable_since():
    bar_store.write_bars("bitcoin", "binance-spot", "BTCUSDT", "1m", bars(DAY, 3), now=NOW)
    sources.record_status("binance-spot", ok=True, at=_iso(NOW - timedelta(minutes=30)))
    sources.record_status("binance-spot", ok=False, at=_iso(NOW - timedelta(minutes=10)), reason="HTTP 500")
    s = bar_store.read_bars("bitcoin", "1m", A, B, now=NOW)
    assert s.state == "source-unavailable" and len(s.frame) == 3
    assert s.unavailable_since == _iso(NOW - timedelta(minutes=10))
