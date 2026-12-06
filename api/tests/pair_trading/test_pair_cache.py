"""Pair result cache (Phase 04 Step P5; P04-19): one compute per bar boundary and store token; the split and the
amount stay outside the key (the shared 16-entry cache is the Screen's too), so moving them never recomputes."""
from __future__ import annotations

import pytest

from api.analytics.pair_trading import pair, screen
from api.tests.pair_trading.fixtures.bars.helpers import install
from api.tests.pair_trading.test_pair_golden import NOW, build, path, registry, write, write_fx


@pytest.fixture(autouse=True)
def _setup(tmp_path, monkeypatch, isolated_cache):
    screen.clear_cache()
    install(tmp_path, monkeypatch, registry=registry())
    write("long-usdt", path(100, 120))
    write("short-usdt", path(50, 45))
    write_fx("usdt-usd")
    yield
    screen.clear_cache()


@pytest.fixture
def computes(monkeypatch):
    seen = []
    real = pair._compute

    def counting(*a, **k):
        seen.append(1)
        return real(*a, **k)

    monkeypatch.setattr(pair, "_compute", counting)
    return seen


def test_pair_cache_reuse_without_wl_n(computes):
    a = build("LGT", "SHT")
    b = build("LGT", "SHT")
    assert len(computes) == 1 and a == b
    c = build("LGT", "SHT", wl=0.7, n=2500.0)
    assert len(computes) == 1
    assert c.fixed_amount_result_fraction.value == pytest.approx(0.17)
    assert c.fixed_amount_result_usd.value == pytest.approx(425.0)            # 2500 * 0.17
    assert a.fixed_amount_result_fraction.value == pytest.approx(0.15)
    assert c.ratio == a.ratio and c.long_change == a.long_change


def test_a_bar_written_after_the_first_call_shows_in_the_second(computes):
    first = build("LGT", "SHT")
    write("long-usdt", {11: (118.0, 130.0)})                    # a re-fetched newest bar replaces the stored one
    second = build("LGT", "SHT")
    assert len(computes) == 2
    assert second.long_change.value == pytest.approx(0.3)       # 130/100 - 1
    assert first.long_change.value == pytest.approx(0.2)


def test_new_bar_boundary_is_a_new_entry(computes):
    build("LGT", "SHT")
    build("LGT", "SHT", now=NOW.replace(hour=13))
    assert len(computes) == 2


def test_context_split_moves_only_the_exposure_and_reuses_rows(tmp_path, monkeypatch):
    from api.analytics.pair_trading import pair_context
    from api.tests.pair_trading import test_co_movement_coverage as cov

    install(tmp_path, monkeypatch, registry=cov.registry())
    cov.write_store()
    seen = []
    real = pair_context._compute
    monkeypatch.setattr(pair_context, "_compute", lambda *a, **k: seen.append(1) or real(*a, **k))
    a = pair_context.build_context("FUL", "UCX", "1h", "30d", 0.5, cov.NOW, universe=cov.universe())
    b = pair_context.build_context("FUL", "UCX", "1h", "30d", 0.7, cov.NOW, universe=cov.universe())
    assert len(seen) == 1
    assert a.btc_exposure_at_split.value != b.btc_exposure_at_split.value
    assert a.model_copy(update={"wl": 0.7, "btc_exposure_at_split": b.btc_exposure_at_split}) == b


def test_a_new_row2_file_shows_in_the_next_activity_call(tmp_path, monkeypatch):
    from datetime import timedelta

    from api.analytics.pair_trading import activity
    from api.data.pair_trading import coingecko_store
    from api.tests.pair_trading import test_activity as ta
    from api.tests.pair_trading.cg_fakes import FakeCodec

    monkeypatch.setattr(coingecko_store, "DEFAULT_CODEC", FakeCodec())
    install(tmp_path, monkeypatch, registry=ta.registry())
    ta.approve_cg()
    ta.write_fx("usdt-usd")
    ta.write_spot("alpha-coin", "binance-spot", "ALPUSDT", "USDT")
    seen = []
    real = activity._compute
    monkeypatch.setattr(activity, "_compute", lambda *a, **k: seen.append(1) or real(*a, **k))
    first = ta.build()
    assert ta.build() == first and len(seen) == 1
    ta.store_cg(tickers=[ta.ticker("binance", "USDT", spread=0.07)], fetched=ta.NOW - timedelta(minutes=5))
    second = ta.build()
    assert len(seen) == 2 and second.legs.long.rows[1].spread.value == 0.07


def test_a_coingecko_failure_shows_in_the_next_activity_call(tmp_path, monkeypatch):
    from api.analytics.pair_trading import activity
    from api.data.pair_trading import coingecko_store, sources
    from api.tests.pair_trading import test_activity as ta
    from api.tests.pair_trading.cg_fakes import FakeCodec

    monkeypatch.setattr(coingecko_store, "DEFAULT_CODEC", FakeCodec())
    install(tmp_path, monkeypatch, registry=ta.registry())
    ta.approve_cg()
    ta.write_fx("usdt-usd")
    ta.write_spot("alpha-coin", "binance-spot", "ALPUSDT", "USDT")
    ta.store_cg(tickers=[ta.ticker("binance", "USDT")])
    assert ta.build().legs.long.rows[1].spread.state == "ok"
    sources.record_status(activity.TICKERS, ok=False, at="2026-11-19T12:20:00Z", reason="Demo key rejected")
    assert ta.build().legs.long.rows[1].spread.state == "source-unavailable"
