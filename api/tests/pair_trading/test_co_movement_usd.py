"""Co-movement uses US-dollar returns (Phase 03 Step CM5; REF 8.6, 17.1): no peg."""
from __future__ import annotations

import math

import numpy as np
import pytest

from api.analytics.pair_trading import co_movement as cm
from api.analytics.pair_trading import screen
from api.data.pair_trading import bar_store
from api.tests.pair_trading.fixtures.bars.helpers import install
from api.tests.pair_trading.test_co_movement_coverage import END, NOW, H, registry, universe, write_store


@pytest.fixture(autouse=True)
def _setup(tmp_path, monkeypatch, isolated_cache):
    screen.clear_cache()
    install(tmp_path, monkeypatch, registry=registry())
    write_store()
    yield
    screen.clear_cache()


def _native_vs_converted(cid):
    s = bar_store.read_usd_bars(cid, "1h", END - 721 * H, END, now=NOW)
    b = bar_store.read_usd_bars("btc-reference", "1h", END - 721 * H, END, now=NOW)
    conv = cm.paired_log_returns(s, b)
    native = []
    for x in (s, b):
        f = x.frame.copy()
        f["close_usd"] = f["close"]
        native.append(bar_store.UsdBarSeries(frame=f, state="ok", interval="1h"))
    nat = cm.paired_log_returns(*native)
    return conv, nat


def test_usdt_coin_uses_converted_returns_and_ratio_vol_shortcut_is_exact():
    (ca, cb, _), (na, nb, _) = _native_vs_converted("usdt-fixture")
    conv = cm.co_movement_stats(ca.to_numpy(), cb.to_numpy(), 24)
    nat = cm.co_movement_stats(na.to_numpy(), nb.to_numpy(), 24)
    assert conv.r != pytest.approx(nat.r, abs=1e-9) and conv.beta != pytest.approx(nat.beta, abs=1e-9)
    row = next(r for r in cm.build_co_movement("1h", "30d", [], None, NOW, universe=universe()).rows
               if r.symbol == "UTX")
    assert row.corr_btc.value.r == pytest.approx(conv.r, abs=1e-12)
    assert row.beta_btc.value == pytest.approx(conv.beta, abs=1e-12)
    # same quote as BTC: the native ratio volatility equals the converted one (the rate cancels exactly)
    assert row.ratio_vol_per_day.value == pytest.approx(
        float(np.std(na.to_numpy() - nb.to_numpy(), ddof=1)) * math.sqrt(24), rel=1e-9)
    assert row.corr_btc.prov.fx_source_id == "bitstamp-spot"


def test_usdc_coin_against_usdt_btc_is_converted_on_both_sides():
    (ca, cb, _), (na, nb, _) = _native_vs_converted("usdc-fixture")
    conv = cm.co_movement_stats(ca.to_numpy(), cb.to_numpy(), 24)
    nat = cm.co_movement_stats(na.to_numpy(), nb.to_numpy(), 24)
    row = next(r for r in cm.build_co_movement("1h", "30d", [], None, NOW, universe=universe()).rows
               if r.symbol == "UCX")
    assert row.corr_btc.value.r == pytest.approx(conv.r, abs=1e-12) != pytest.approx(nat.r, abs=1e-9)
    assert row.ratio_vol_per_day.value == pytest.approx(conv.ratio_vol_per_day, abs=1e-12)
    assert row.ratio_vol_per_day.value != pytest.approx(nat.ratio_vol_per_day, abs=1e-9)
