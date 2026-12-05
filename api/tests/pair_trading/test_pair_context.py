"""Pair context (Phase 04 Step B3; P04-9, P04-15; REF 17.1). Hand values on the Phase 03 six-return fixture through
the pure helpers; the window, coverage and parity rules on bars written to the store."""
from __future__ import annotations

import math

import numpy as np
import pytest

from api.analytics.pair_trading import co_movement as cm
from api.analytics.pair_trading import pair_context as pc
from api.analytics.pair_trading import screen
from api.data.pair_trading import bar_store
from api.tests.pair_trading.fixtures.bars.helpers import install
from api.tests.pair_trading.test_co_movement_coverage import END, NOW, H, registry, universe, write_store
from api.tests.pair_trading.test_co_movement_golden import R_B, R_C, R_S


def test_context_golden_six_returns():
    # long C, short S, BTC B; 1h bars (24 per day).
    legs = cm.co_movement_stats(R_C, R_S, 24)
    # S_cs / sqrt(S_cc * S_ss) = (13/8000) / sqrt(127/20000 * 7/12000)
    assert legs.r == pytest.approx(0.844322, abs=1e-6)
    assert (legs.low, legs.high) == (pytest.approx(0.104054, abs=1e-6), pytest.approx(0.982593, abs=1e-6))
    c, s = cm.co_movement_stats(R_C, R_B, 24), cm.co_movement_stats(R_S, R_B, 24)
    assert c.beta == pytest.approx(13 / 7) and s.beta == pytest.approx(19 / 35)          # S_cb/S_bb, S_sb/S_bb
    assert c.residual_vol_per_day == pytest.approx(0.038840, abs=1e-6)
    assert s.residual_vol_per_day == pytest.approx(0.018016, abs=1e-6)
    # spread returns 0.020, -0.025, 0.030, 0.015, -0.030, 0.030; variance 221/300000; times sqrt(24)
    assert pc.spread_vol(R_C, R_S, 24) == pytest.approx(math.sqrt(221 / 300000) * math.sqrt(24))
    assert pc.spread_vol(R_C, R_S, 24) == pytest.approx(0.132966, abs=1e-6)
    assert pc.btc_exposure(0.5, 13 / 7, 19 / 35) == pytest.approx(23 / 35)        # 0.5*13/7 - 0.5*19/35
    assert pc.btc_exposure(0.7, 13 / 7, 19 / 35) == pytest.approx(199 / 175)      # 0.7*13/7 - 0.3*19/35
    assert pc.btc_exposure(0.3, 13 / 7, 19 / 35) == pytest.approx(31 / 175)       # 0.3*13/7 - 0.7*19/35


def test_perfect_and_opposite_legs_and_zero_variance():
    assert cm.co_movement_stats(R_C, R_C, 24).r == 1.0
    assert cm.co_movement_stats(R_C, [-x for x in R_C], 24).r == -1.0
    assert cm.co_movement_stats(R_C, [0.01] * 6, 24).state == "unavailable-input"
    assert pc.spread_vol([0.01], [0.02], 24) is None


@pytest.fixture(autouse=True)
def _setup(tmp_path, monkeypatch, isolated_cache):
    screen.clear_cache()
    install(tmp_path, monkeypatch, registry=registry())
    yield
    screen.clear_cache()


def ctx(long, short, tf="1h", window="30d", wl=0.5):
    return pc.build_context(long, short, tf, window, wl, NOW, universe=universe())


def test_parity_with_the_screen_rows_and_exposure():
    write_store()
    for tf, window in (("1h", "30d"), ("4h", "90d")):
        r = ctx("FUL", "UCX", tf, window)
        rows = {x.symbol: x for x in cm.build_co_movement(tf, window, [], "UCX", NOW, universe=universe()).rows}
        for leg, sym in ((r.legs.long, "FUL"), (r.legs.short, "UCX")):
            row = rows[sym]
            for f in ("corr_btc", "corr_btc_7d", "corr_btc_90d", "beta_btc", "residual_vol_per_day", "span", "quote",
                      "source_id", "market", "fx_source_id"):
                assert getattr(leg, f) == getattr(row, f), (tf, sym, f)
        assert r.corr_legs == rows["FUL"].corr_with_leg
        assert r.beta_long == rows["FUL"].beta_btc.value and r.beta_short == rows["UCX"].beta_btc.value
        assert r.btc_exposure_at_split.value == pytest.approx(0.5 * r.beta_long - 0.5 * r.beta_short)
    r7 = ctx("FUL", "UCX", wl=0.7)
    assert r7.btc_exposure_at_split.value == pytest.approx(0.7 * r7.beta_long - 0.3 * r7.beta_short)
    r5 = ctx("FUL", "UCX")
    assert (r5.corr_legs, r5.pair_spread_vol_per_day, r5.legs) == (r7.corr_legs, r7.pair_spread_vol_per_day, r7.legs)
    assert r7.wl == 0.7


def test_spread_vol_by_hand_and_same_quote_equals_converted():
    write_store()
    r = ctx("UTX", "BTC")
    s = bar_store.read_usd_bars_many(["usdt-fixture", "bitcoin"], "1h", END - 721 * H, END, now=NOW)
    a, b, n = cm.paired_log_returns(s["usdt-fixture"], s["bitcoin"])
    assert n == 720 and r.spread_span.bars_used == 720 and r.spread_span.bars_expected == 720
    assert r.pair_spread_vol_per_day.value == pytest.approx(float(np.std((a - b).to_numpy(), ddof=1)) * math.sqrt(24))
    native = [np.log(x.frame["close"]).diff().dropna().to_numpy()[-720:] for x in (s["usdt-fixture"], s["bitcoin"])]
    assert r.pair_spread_vol_per_day.value == pytest.approx(float(np.std(native[0] - native[1], ddof=1)) * math.sqrt(24))
    assert r.spread_span.end == "2026-11-18T12:00:00Z"


def test_spread_vol_coverage_575_not_576_and_seven_day_window_keeps_720():
    write_store()
    no = ctx("NSF", "FUL")
    assert no.pair_spread_vol_per_day.state == "not-enough-history" and no.pair_spread_vol_per_day.value is None
    assert "575/720 returns (needs 576 = 80%)" in no.pair_spread_vol_per_day.reason
    yes = ctx("NSX", "FUL")
    assert yes.pair_spread_vol_per_day.state == "ok" and yes.spread_span.bars_used == 576
    week = ctx("FUL", "UCX", window="7d")
    assert week.spread_span.bars_expected == 720 and week.legs.long.span.bars_expected == 168


def test_gapped_bar_drops_its_returns():
    write_store()
    assert ctx("GAP", "FUL").spread_span.bars_used == 717          # a two-bar hole removes three returns


def test_btc_absent_marks_btc_rows_and_exposure_only():
    write_store(no_btc=True)
    r = ctx("FUL", "UCX")
    assert r.legs.long.corr_btc.state == "unavailable-input" and r.legs.long.beta_btc.value is None
    assert r.btc_exposure_at_split.state == "unavailable-input" and "long leg FUL" in r.btc_exposure_at_split.reason
    assert r.corr_legs.state == "ok" and r.pair_spread_vol_per_day.state == "ok"
    assert r.reference.value is None


def test_no_neutral_split_or_hedge_field():
    names = " ".join(pc.PairContextResponse.model_fields).lower()
    for w in ("neutral", "hedge", "score", "verdict", "optimal"):
        assert w not in names


def test_one_store_read_per_context(monkeypatch):
    write_store()
    seen = []
    real = bar_store.read_usd_bars_many
    monkeypatch.setattr(bar_store, "read_usd_bars_many", lambda ids, *a, **k: seen.append(list(ids)) or real(ids, *a, **k))
    ctx("FUL", "UCX")
    assert seen == [["full-fixture", "usdc-fixture", "btc-reference"]]


def test_exposure_provenance_is_the_older_leg_and_names_both():
    write_store()
    r = ctx("FUL", "UCX")
    core = pc._Core(fields={}, rows=(
        r.legs.long.model_copy(update={"beta_btc": r.legs.long.beta_btc.model_copy(update={"prov": r.legs.long.beta_btc.prov.model_copy(update={"observed_at": "2026-11-18T12:00:00Z"})})}),
        r.legs.short.model_copy(update={"beta_btc": r.legs.short.beta_btc.model_copy(update={"prov": r.legs.short.beta_btc.prov.model_copy(update={"observed_at": "2026-11-18T10:00:00Z"})})})),
        symbols=("FUL", "UCX"))
    e = pc._exposure(0.5, core)
    assert e.prov.observed_at == "2026-11-18T10:00:00Z"                 # the older of the two betas
    assert e.prov.source_id == r.legs.short.beta_btc.prov.source_id
    assert "FUL" in e.prov.source_label and "UCX" in e.prov.source_label
