"""Per-event footprint (Timetable v2 Slice 6, frozen 5.3, 5.3.1, 4.4; TT-52, TT-53, TT-54, TT-74, TT-77).

Hand-built 1h fixtures with exact expected numbers. The pair's log spread is x_i = 0.0006 i + d_i - e_i, with
a = 0.001 i + d_i and b = 0.0004 i + e_i (logs), d_i = 0.002 (i odd, up to t0) or 0.005 (i odd, after t0), e_i =
0.001 when i is a multiple of 3. t0 sits at an index that is a multiple of 6 and every change horizon (24, 72, 168,
336 h) is a multiple of 6, so d and e vanish at both ends: each change is 0.0006 x hours exactly. Volatility and
correlation are checked against an independent pure-Python construction (`statistics`), not the module's code.
"""
from __future__ import annotations

import json
import math
import os
import statistics
import sys
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from api.analytics.pair_trading import timeline_footprint as tf
from api.analytics.pair_trading import unlock_measures as um
from api.data.pair_trading import bar_store
from api.tests.pair_trading.fixtures.bars.helpers import REGISTRY, install

H = tf.H_MS
D = tf.DAY_MS
FIRST = int(pd.Timestamp("2026-09-01T01:00Z").value // 1_000_000)      # close of grid bar 0
N = 60 * 24
K0 = 40 * 24                                                            # t0 index (a multiple of 6)
T0 = FIRST + K0 * H


def _frame(newest_idx: int = N - 1, retained_idx: int = 0) -> tf.Frame:
    return tf.Frame(first_close_ms=FIRST, n=N, newest_close_ms=FIRST + newest_idx * H,
                    retained_from_ms=FIRST + retained_idx * H)


def _d(i: int) -> float:
    return (0.002 if i <= K0 else 0.005) if i % 2 else 0.0


def _e(i: int) -> float:
    return 0.001 if i % 3 == 0 else 0.0


def _legs(vol_a=lambda i: 3000.0 if i > K0 else 1000.0, vol_b=lambda i: 500.0):
    i = np.arange(N)
    a = np.exp(0.001 * i + np.array([_d(k) for k in i]))
    b = np.exp(0.0004 * i + np.array([_e(k) for k in i]))
    return (tf.Hourly(a, np.array([vol_a(k) for k in i], dtype=float)),
            tf.Hourly(b, np.array([vol_b(k) for k in i], dtype=float)))


def _al(t0=T0, **kw) -> tf.Alignment:
    return tf.Alignment(t0, "hour", None, t0, False, False) if not kw else tf.Alignment(**kw)


def _x(i: int) -> float:
    return 0.001 * i + _d(i) - (0.0004 * i + _e(i))


# --- TT-52: golden values ------------------------------------------------------------------------------------------

def test_pair_changes_are_exact():
    a, b = _legs()
    out = tf.pair_fields(_frame(), a, b, _al(), orient="long_minus_short", relation="long")
    want = {"change_pre_7d": 0.0006 * 168, "change_pre_24h": 0.0006 * 24, "change_post_24h": 0.0006 * 24,
            "change_post_72h": 0.0006 * 72, "change_post_7d": 0.0006 * 168, "change_post_14d": 0.0006 * 336}
    for k, v in want.items():
        m = out[k]
        assert m["value"] == pytest.approx(v, abs=1e-12), k
        assert (m["state"], m["reason"], m["unit"]) == ("ok", None, "log_return")
    m = out["change_post_7d"]
    assert m["window"] == {"start": tf.iso(T0), "end": tf.iso(T0 + 168 * H)}
    assert (m["bars_used"], m["bars_expected"]) == (169, 169)
    assert out["change_pre_24h"]["window"]["start"] == tf.iso(T0 - 24 * H)


def test_vol_ratio_against_an_independent_construction():
    a, b = _legs()
    out = tf.pair_fields(_frame(), a, b, _al(), orient="long_minus_short", relation="long")
    pre = [_x(i) - _x(i - 1) for i in range(K0 - 479, K0 + 1)]
    post = [_x(i) - _x(i - 1) for i in range(K0 + 1, K0 + 25)]
    want = statistics.stdev(post) / statistics.stdev(pre)
    m = out["vol_ratio_24h_vs_20d"]
    assert m["value"] == pytest.approx(want, rel=1e-9) and m["unit"] == "ratio"
    assert (m["bars_used"], m["bars_expected"]) == (504, 504)


def test_correlation_change_against_python_statistics():
    a, b = _legs()
    out = tf.pair_fields(_frame(), a, b, _al(), orient="long_minus_short", relation="long")

    def r(arr, lo, hi):
        return [arr[i] / arr[i - 1] - 1 for i in range(lo, hi + 1)]
    pre = statistics.correlation(r(a.close, K0 - 719, K0), r(b.close, K0 - 719, K0))
    post = statistics.correlation(r(a.close, K0 + 1, K0 + 168), r(b.close, K0 + 1, K0 + 168))
    m = out["corr_change_7d_vs_30d"]
    assert m["value"] == pytest.approx(post - pre, abs=1e-12) and m["unit"] == "correlation_diff"
    assert (m["bars_used"], m["bars_expected"]) == (888, 888)


def test_volume_relative_per_leg_is_exact():
    a, b = _legs()
    out = tf.pair_fields(_frame(), a, b, _al(), orient="long_minus_short", relation="long")
    assert out["volume_relative_24h_long"]["value"] == 3.0          # 72,000 / (24 x 1,000)
    assert out["volume_relative_24h_short"]["value"] == 1.0
    m = out["volume_relative_24h_long"]
    assert m["window"] == {"start": tf.iso(T0 - T0 % D - 20 * D), "end": tf.iso(T0 + 24 * H)}
    assert m["bars_expected"] == 504


def test_coin_subject_uses_the_coins_log_close():
    a, _ = _legs()
    out = tf.coin_fields(_frame(), a, _al())
    assert out["change_post_24h"]["value"] == pytest.approx(0.001 * 24, abs=1e-12)
    assert out["change_pre_7d"]["value"] == pytest.approx(0.001 * 168, abs=1e-12)
    assert out["volume_relative_24h"]["value"] == 3.0
    assert "corr_change_7d_vs_30d" not in out and "unlock_days_of_adv" not in out


def test_short_leg_orientation_flips_the_sign_exactly():
    a, b = _legs()
    base = tf.pair_fields(_frame(), a, b, _al(), orient="long_minus_short", relation="short")
    flip = tf.pair_fields(_frame(), a, b, _al(), orient="event_leg_minus_other", relation="short")
    for name, *_ in tf.CHANGES:
        assert flip[name]["value"] == -base[name]["value"]
    assert flip["vol_ratio_24h_vs_20d"]["value"] == pytest.approx(base["vol_ratio_24h_vs_20d"]["value"], rel=1e-12)
    same = tf.pair_fields(_frame(), a, b, _al(), orient="event_leg_minus_other", relation="long")
    assert same["change_post_24h"]["value"] == base["change_post_24h"]["value"]


# --- TT-74 and the 4.4 rules: t0 per align_by --------------------------------------------------------------------

def _ms(s: str) -> int:
    return int(pd.Timestamp(s).value // 1_000_000)


def test_listing_aligns_on_announcement_first_sight_or_trading_start():
    ev = dict(start_ms=_ms("2026-11-20T08:00Z"), known_ms=_ms("2026-11-17T10:45Z"),
              ann_ms=_ms("2026-11-17T10:17Z"), prec="instant", unlock=False)
    eff = tf.alignment(align_by="effective_at", **ev)
    kn = tf.alignment(align_by="known_at", **ev)
    an = tf.alignment(align_by="announced_at", **ev)
    assert (eff.t0_ms, eff.alignment, eff.known_after_alignment) == (_ms("2026-11-20T08:00Z"), "hour", False)
    assert (kn.t0_ms, kn.alignment, kn.known_after_alignment) == (_ms("2026-11-17T10:00Z"), "hour", False)
    assert (an.t0_ms, an.alignment) == (_ms("2026-11-17T10:00Z"), "hour")
    assert an.known_after_alignment is True and an.inside_bar is True       # first seen 28 minutes after
    none = tf.alignment(align_by="announced_at", **{**ev, "ann_ms": tf.INT64_MIN})
    assert (none.t0_ms, none.code) == (None, "instant_not_stated")


def test_day_precision_aligns_at_the_day_open_or_the_known_days_end():
    ev = dict(start_ms=_ms("2026-11-25T00:00Z"), known_ms=_ms("2026-11-11T00:00Z"),
              ann_ms=_ms("2026-11-03T00:00Z"), prec="day", unlock=True)
    assert (tf.alignment(align_by="effective_at", **ev).alignment, tf.alignment(align_by="effective_at", **ev).t0_ms) \
        == ("day-open", _ms("2026-11-25T00:00Z"))
    kn = tf.alignment(align_by="known_at", **ev)
    assert (kn.alignment, kn.t0_ms) == ("day-end", _ms("2026-11-11T00:00Z"))      # end of 10 Nov, its archive day
    an = tf.alignment(align_by="announced_at", **ev)
    assert (an.alignment, an.t0_ms) == ("day-open", _ms("2026-11-03T00:00Z"))
    month = tf.alignment(align_by="effective_at", **{**ev, "prec": "month"})
    assert (month.t0_ms, month.code) == (None, "date_not_precise_enough")


def test_t0_is_the_last_hourly_close_at_or_before_the_instant():
    al = tf.alignment(align_by="effective_at", start_ms=_ms("2026-11-20T08:59:59Z"), known_ms=0, ann_ms=0,
                      prec="instant", unlock=False)
    assert al.t0_ms == _ms("2026-11-20T08:00Z") and al.inside_bar


# --- TT-53: missing states, never 0 --------------------------------------------------------------------------------

def _assert_missing(m: dict, code: str):
    assert (m["value"], m["state"], m["reason"]) == (None, "missing", code), m


def test_future_horizons_are_not_reached():
    a, b = _legs()
    out = tf.pair_fields(_frame(newest_idx=K0 + 30), a, b, _al(), orient="long_minus_short", relation="long")
    assert out["change_post_24h"]["state"] == "ok"
    for k in ("change_post_72h", "change_post_7d", "change_post_14d", "corr_change_7d_vs_30d"):
        _assert_missing(out[k], "horizon_not_reached")


def test_coverage_below_80pct():
    a, b = _legs()
    close = a.close.copy()
    close[K0 - 100:K0 - 24] = np.nan                     # 76 of the 169 closes of [-7 d, 0] gone
    out = tf.pair_fields(_frame(), tf.Hourly(close, a.volume), b, _al(), orient="long_minus_short", relation="long")
    _assert_missing(out["change_pre_7d"], "window_coverage_below_80pct")
    assert out["change_pre_7d"]["bars_used"] == 169 - 76
    assert out["change_pre_24h"]["state"] == "ok"


def test_windows_older_than_retention():
    a, b = _legs()
    out = tf.pair_fields(_frame(retained_idx=K0 - 100), a, b, _al(), orient="long_minus_short", relation="long")
    _assert_missing(out["change_pre_7d"], "bars_not_retained")
    _assert_missing(out["vol_ratio_24h_vs_20d"], "bars_not_retained")
    assert out["change_pre_24h"]["state"] == "ok"


def test_alignment_codes_and_missing_legs_fill_every_field():
    a, b = _legs()
    month = tf.Alignment(None, None, "date_not_precise_enough", None, False, False)
    for m in tf.pair_fields(_frame(), a, b, month, orient="long_minus_short", relation="long").values():
        _assert_missing(m, "date_not_precise_enough")
    for m in tf.no_pair(_al()).values():
        _assert_missing(m, "legs_not_chosen")
    assert set(tf.no_pair(_al())) == set(tf.PAIR_FIELDS)
    nostate = tf.Alignment(None, None, "instant_not_stated", None, False, False)
    for m in tf.coin_fields(_frame(), a, nostate).values():
        _assert_missing(m, "instant_not_stated")


def test_flat_windows_are_zero_variance():
    i = np.arange(N)
    flat = tf.Hourly(np.full(N, 2.0), np.full(N, 10.0))
    moving = tf.Hourly(np.exp(0.001 * i + 0.002 * (i % 2)), np.full(N, 10.0))
    out = tf.pair_fields(_frame(), flat, flat, _al(), orient="long_minus_short", relation="long")
    _assert_missing(out["vol_ratio_24h_vs_20d"], "zero_variance")
    _assert_missing(out["corr_change_7d_vs_30d"], "zero_variance")
    assert out["change_post_24h"]["value"] == 0.0               # a measured zero change stays a value
    out = tf.pair_fields(_frame(), moving, flat, _al(), orient="long_minus_short", relation="long")
    _assert_missing(out["corr_change_7d_vs_30d"], "zero_variance")


def test_orientation_exclusions_carry_their_codes():
    a, b = _legs()
    for rel, code in (("both", "event_on_both_legs"), ("market", "event_market_wide"),
                      ("none", "event_not_on_a_leg")):
        out = tf.pair_fields(_frame(), a, b, _al(), orient="event_leg_minus_other", relation=rel)
        for name, *_ in tf.CHANGES:
            _assert_missing(out[name], code)


def test_unpriced_leg():
    a, b = _legs()
    nan = tf.Hourly(np.full(N, np.nan), np.full(N, np.nan), priced=False)
    out = tf.pair_fields(_frame(), a, nan, _al(), orient="long_minus_short", relation="long")
    _assert_missing(out["change_post_24h"], "context_leg_unpriced")
    _assert_missing(out["volume_relative_24h_short"], "context_leg_unpriced")


def test_no_missing_value_is_ever_zero_nan_or_infinite():
    a, b = _legs()
    for kw in ({"newest_idx": K0 + 5}, {"retained_idx": K0}, {}):
        out = tf.pair_fields(_frame(**kw), a, b, _al(), orient="long_minus_short", relation="long")
        for m in out.values():
            assert (m["value"] is None) == (m["state"] == "missing")
            assert m["value"] is None or math.isfinite(m["value"])
            assert m["state"] == "ok" or m["reason"]


# --- TT-77: no footprint field reaches beyond +14 d -----------------------------------------------------------------

def test_no_field_reaches_past_14_days():
    a, b = _legs()
    out = {**tf.pair_fields(_frame(), a, b, _al(), orient="long_minus_short", relation="long"),
           **tf.coin_fields(_frame(), a, _al())}
    for m in out.values():
        assert pd.Timestamp(m["window"]["end"]) - pd.Timestamp(tf.iso(T0)) <= pd.Timedelta(days=14)
    assert tf.MAX_HORIZON_H == 14 * 24
    assert not any("30d" in f and "post" in f for f in (*tf.PAIR_FIELDS, *tf.COIN_FIELDS))


# --- TT-54: point-in-time days of volume ------------------------------------------------------------------------------

NOW = datetime(2026, 12, 15, 6, 0, tzinfo=timezone.utc)
START = date(2026, 10, 1)


@pytest.fixture
def world(tmp_path, monkeypatch):
    install(tmp_path, monkeypatch, registry=json.loads(json.dumps(REGISTRY)))
    return tmp_path


def _write_days(closes: dict[date, float], volumes: dict[date, float]):
    rows = []
    for d0, c in sorted(closes.items()):
        rows.append({"ts_open": pd.Timestamp(d0, tz="UTC"), "open": c, "high": c, "low": c, "close": c,
                     "volume_base": 1.0, "volume_quote": volumes[d0], "trade_count": 1, "taker_buy_base": None,
                     "fetched_at": pd.Timestamp(NOW), "source_id": "binance-spot", "market": "DLXUSD",
                     "quote": "USD"})
    bar_store.write_bars("usd-coin-fixture", "binance-spot", "DLXUSD", "1d", rows, now=NOW)


def _days(n=70):
    return [START + timedelta(days=i) for i in range(n)]


def test_days_of_adv_equals_phase06_compute_at_the_price_date(world):
    days = _days()
    closes = {d0: 2.0 + i * 0.01 for i, d0 in enumerate(days)}
    vols = {d0: 1_000_000.0 + 10_000.0 * i for i, d0 in enumerate(days)}
    _write_days(closes, vols)
    t0 = _ms("2026-11-10T13:00Z")
    frame = tf.Frame(first_close_ms=FIRST, n=N, newest_close_ms=_ms("2026-12-15T06:00Z"), retained_from_ms=0)
    got = tf.days_of_adv("usd-coin-fixture", "5000000", t0, frame)
    d = date(2026, 11, 9)                                              # last day completed at 13:00 on 10 Nov
    assert got["price_date"] == "2026-11-09"
    i = (d - START).days
    want = 5_000_000 * closes[d] / (sum(vols[START + timedelta(days=j)] for j in range(i - 30, i)) / 30)
    assert got["value"] == pytest.approx(want, rel=1e-12) and got["unit"] == "days"
    ref, _ = um.compute("5000000", um.SupplyInput("missing"), um.load_price("usd-coin-fixture",
                        datetime.fromtimestamp(t0 / 1000, tz=timezone.utc), price_date=d))
    assert got["value"] == ref["usd_vs_average_daily_volume"].value
    today, _ = um.compute("5000000", um.SupplyInput("missing"), um.load_price("usd-coin-fixture", NOW))
    assert today["usd_vs_average_daily_volume"].value != pytest.approx(got["value"])   # not the Supply tab's figure


@pytest.mark.parametrize("after", [date(2026, 11, 10), date(2026, 11, 11), date(2026, 12, 1)])
def test_days_of_adv_ignores_any_bar_closing_after_t0(world, after):
    days = _days()
    closes = {d0: 3.0 for d0 in days}
    vols = {d0: 2_000_000.0 for d0 in days}
    _write_days(closes, vols)
    t0 = _ms("2026-11-10T13:00Z")
    frame = tf.Frame(first_close_ms=FIRST, n=N, newest_close_ms=_ms("2026-12-15T06:00Z"), retained_from_ms=0)
    before = tf.days_of_adv("usd-coin-fixture", "1000", t0, frame)["value"]
    _write_days({after: 99.0}, {after: 9e12})                          # the 10 Nov bar closes 11 Nov 00:00 > t0
    assert tf.days_of_adv("usd-coin-fixture", "1000", t0, frame)["value"] == before == 1000 * 3.0 / 2_000_000.0


def test_price_date_is_the_last_completed_day_and_caps_at_the_newest_close():
    assert tf.price_date(_ms("2026-11-10T00:00Z"), _ms("2026-12-01T00:00Z")) == date(2026, 11, 9)
    assert tf.price_date(_ms("2026-11-10T23:00Z"), _ms("2026-12-01T00:00Z")) == date(2026, 11, 9)
    assert tf.price_date(_ms("2026-12-20T00:00Z"), _ms("2026-12-01T05:00Z")) == date(2026, 11, 30)


# --- loader on a read-model snapshot and the ledger's footprint order (TT-48) ---------------------------------------

from api.analytics.pair_trading import timeline_context as tcx  # noqa: E402
from api.analytics.pair_trading import timeline_wire as wire  # noqa: E402
from api.tests.pair_trading import timeline_v2_world as w  # noqa: E402
from api.tests.pair_trading.fixtures.bars.helpers import _m  # noqa: E402

LNOW = datetime(2026, 12, 1, 12, 0, tzinfo=timezone.utc)
BASE = pd.Timestamp("2026-10-01T00:00Z")


def _alternating(cid: str, slope: float, i: int) -> float:
    return slope * i + (0.002 if i % 2 else 0.0) * (cid == "usd-coin-fixture")


def quad_log(cid: str, slope: float, i: int) -> float:
    """The long leg's log close grows as 1e-6 i^2 (bar i opens BASE + i h): a change depends on where the window
    sits, so a grid shifted by an hour or two gives a different number (the alternating series hides that)."""
    return 1e-6 * i * i if cid == "usd-coin-fixture" else slope * i


def store_legs(tmp_path, monkeypatch, log_close=_alternating):
    reg = json.loads(json.dumps(REGISTRY))
    reg["coins"]["usd-two-fixture"] = {"symbol": "TWX", "alt_ids": [], "lineage": [],
                                       "markets": [_m("binance-spot", "TWXUSD", "USD")]}
    install(tmp_path, monkeypatch, registry=reg)
    n = int((pd.Timestamp(LNOW) - BASE) / pd.Timedelta(hours=1))
    for cid, mkt, slope in (("usd-coin-fixture", "DLXUSD", 0.001), ("usd-two-fixture", "TWXUSD", 0.0004)):
        rows = []
        for i in range(n):
            c = math.exp(log_close(cid, slope, i))
            rows.append({"ts_open": BASE + pd.Timedelta(hours=i), "open": c, "high": c, "low": c, "close": c,
                         "volume_base": 1.0, "volume_quote": 1000.0, "trade_count": 1, "taker_buy_base": None,
                         "source_id": "binance-spot", "market": mkt, "quote": "USD", "fetched_at": pd.Timestamp(LNOW)})
        bar_store.write_bars(cid, "binance-spot", mkt, "1h", rows, now=LNOW)
    tcx.BARS.clear()
    tf.clear_cache()


@pytest.fixture
def two_legs(tmp_path, monkeypatch):
    store_legs(tmp_path, monkeypatch)
    yield
    tcx.BARS.clear()
    tf.clear_cache()


@pytest.fixture
def quad_legs(tmp_path, monkeypatch):
    store_legs(tmp_path, monkeypatch, quad_log)
    yield
    tcx.BARS.clear()
    tf.clear_cache()


def _snap():
    def at(s):
        return _ms(s)
    rows = [{"id": "e-early", "start": at("2026-11-01T06:30Z"), "known": at("2026-11-01T06:40Z"),
             "coin": "usd-coin-fixture"},
            {"id": "e-late", "start": at("2026-11-28T12:00Z"), "known": at("2026-11-28T12:10Z"),
             "coin": "usd-coin-fixture"},                                     # +7 d not closed yet at LNOW
            {"id": "e-short", "start": at("2026-11-10T00:00Z"), "known": at("2026-11-10T00:05Z"),
             "coin": "usd-two-fixture"},
            {"id": "e-mid", "start": at("2026-11-15T09:00Z"), "known": at("2026-11-15T09:30Z"),
             "coin": "usd-coin-fixture"}]
    return w.snapshot(rows, now=LNOW)


def test_compute_on_stored_bars_matches_the_series(two_legs):
    snap = _snap()
    pos = np.arange(snap.n)
    fps = tf.compute(snap, pos, legs=("usd-coin-fixture", "usd-two-fixture"), align_by="effective_at",
                     orient="long_minus_short", now=LNOW)
    by = {f["event_id"]: f for f in fps}
    early = by["e-early"]
    assert early["t0"] == "2026-11-01T06:00:00Z" and early["alignment"] == "hour" and early["inside_bar"]
    # bar closing at t0 opened at t0 - 1 h: index i = hours since BASE - 1; both ends even-hour offsets of 24 h
    assert early["pair"]["change_post_24h"]["value"] == pytest.approx(0.0006 * 24, abs=1e-9)
    assert early["coin"]["change_post_24h"]["value"] == pytest.approx(0.001 * 24, abs=1e-9)
    assert early["pair"]["volume_relative_24h_long"]["value"] == pytest.approx(1.0)
    assert by["e-late"]["pair"]["change_post_7d"]["reason"] == "horizon_not_reached"
    flip = tf.compute(snap, pos, legs=("usd-coin-fixture", "usd-two-fixture"), align_by="effective_at",
                      orient="event_leg_minus_other", now=LNOW)
    fb = {f["event_id"]: f for f in flip}
    assert fb["e-short"]["pair"]["change_post_24h"]["value"] == -by["e-short"]["pair"]["change_post_24h"]["value"]
    nolegs = tf.compute(snap, pos, legs=None, align_by="effective_at", orient="long_minus_short", now=LNOW)
    assert {m["reason"] for m in nolegs[0]["pair"].values()} == {"legs_not_chosen"}


def test_asof_caps_every_window_at_the_last_close_before_it(two_legs):
    snap = _snap()
    asof = _ms("2026-11-03T00:00Z")
    fps = tf.compute(snap, np.arange(snap.n), legs=("usd-coin-fixture", "usd-two-fixture"),
                     align_by="effective_at", orient="long_minus_short", now=LNOW, asof_ms=asof)
    early = next(f for f in fps if f["event_id"] == "e-early")
    assert early["pair"]["change_post_24h"]["state"] == "ok"
    assert early["pair"]["change_post_7d"]["reason"] == "horizon_not_reached"


def _params(**kw):
    return wire.ViewParams(start="2026-10-15", end="2026-12-01", default=False, long="usd-coin-fixture",
                           short="usd-two-fixture", narr=(), kinds=("listing",), **kw)


@pytest.mark.parametrize("direction", ["asc", "desc"])
def test_ledger_footprint_order_is_by_value_with_missing_last(two_legs, direction):
    snap = _snap()
    pos = np.arange(snap.n)
    order, vals = wire.footprint_order(snap, pos, "pair.change_post_7d", direction, p=_params(), now=LNOW,
                                       align_by="effective_at", orient="event_leg_minus_other")
    ids = [snap.id[k] for k in order.tolist()]
    values = [vals[k][0] for k in order.tolist()]
    present = [v for v in values if v is not None]
    assert present == sorted(present, reverse=direction == "desc")
    assert values[-1] is None and ids[-1] == "e-late" and vals[order[-1]][1] == "horizon_not_reached"
    assert sorted(ids) == sorted(snap.id)                             # the id set is independent of the sort
    assert next(v for k, v in vals.items() if snap.id[k] == "e-short")[0] < 0     # short-leg event, own leg first


# --- Bundle D step 16: guards from the mutation run (exact records, edges and thresholds) ----------------------------

T0_ISO = "2026-10-11T01:00:00Z"                                         # FIRST + 40 days
T0_DT = datetime(2026, 10, 11, 1, tzinfo=timezone.utc)
# field: (window start, window end) as hours from t0, and bars expected (spec 5.3: closes in [start, end])
WINDOWS = {"change_pre_7d": (-168, 0, 169), "change_pre_24h": (-24, 0, 25), "change_post_24h": (0, 24, 25),
           "change_post_72h": (0, 72, 73), "change_post_7d": (0, 168, 169), "change_post_14d": (0, 336, 337),
           "vol_ratio_24h_vs_20d": (-480, 24, 504), "corr_change_7d_vs_30d": (-720, 168, 888)}
VOLUME_FIELDS = ("volume_relative_24h_long", "volume_relative_24h_short", "volume_relative_24h")
UNIT = {**{k: "log_return" for k in WINDOWS if k.startswith("change")}, "vol_ratio_24h_vs_20d": "ratio",
        "corr_change_7d_vs_30d": "correlation_diff", **{k: "ratio" for k in VOLUME_FIELDS}}


def _iso(dt: datetime) -> str:
    return dt.strftime("%Y-%m-%dT%H:%M:%SZ")


def _want_window(field: str) -> dict:
    if field in VOLUME_FIELDS:                       # the 20 days before t0's day, then t0 + 24 h
        return {"start": "2026-09-21T00:00:00Z", "end": _iso(T0_DT + timedelta(hours=24))}
    h0, h1, _ = WINDOWS[field]
    return {"start": _iso(T0_DT + timedelta(hours=h0)), "end": _iso(T0_DT + timedelta(hours=h1))}


def _want_expected(field: str) -> int:
    return 504 if field in VOLUME_FIELDS else WINDOWS[field][2]


def test_every_field_record_on_a_full_grid_is_exact():
    assert tf.iso(T0) == T0_ISO
    a, b = _legs()
    pair = tf.pair_fields(_frame(), a, b, _al(), orient="long_minus_short", relation="long")
    coin = tf.coin_fields(_frame(), a, _al())
    for out in (pair, coin):
        for f, m in out.items():
            assert (m["state"], m["reason"], m["unit"]) == ("ok", None, UNIT[f]), f
            assert m["window"] == _want_window(f), f
            assert (m["bars_used"], m["bars_expected"]) == (_want_expected(f), _want_expected(f)), f


def test_missing_records_keep_their_windows_and_expected_bars():
    month = tf.Alignment(None, None, "date_not_precise_enough", None, False, False)
    a, b = _legs()
    for out in (tf.pair_fields(_frame(), a, b, month, orient="long_minus_short", relation="long"),
                tf.coin_fields(_frame(), a, month)):
        for f, m in out.items():
            assert (m["window"], m["bars_used"], m["bars_expected"]) == (None, 0, _want_expected(f)), f
    for f, m in tf.no_pair(_al()).items():                 # legs not chosen: windows from t0, nothing read
        assert (m["reason"], m["window"], m["bars_used"], m["bars_expected"]) \
            == ("legs_not_chosen", _want_window(f), 0, _want_expected(f)), f


def test_a_value_is_kept_only_when_finite_and_without_a_reason():
    assert tf.measured("change_post_24h", 1.5, T0, T0 + H, 2, 25, "zero_variance")["value"] is None
    for bad in (None, math.nan, math.inf):
        m = tf.measured("change_post_24h", bad, T0, T0 + H, 2, 25)
        assert (m["value"], m["state"], m["reason"]) == (None, "missing", "context_not_collected")
    assert tf.measured("change_post_24h", 0.25, None, T0, 0, 25)["window"] is None
    assert tf.measured("change_post_24h", 0.25, T0, None, 0, 25)["window"] is None
    assert tf.measured("change_post_24h", 0.25, T0, T0 + H, 2, 25)["value"] == 0.25


def test_windows_ending_at_the_newest_close_or_starting_at_retention_are_measured():
    a, b = _legs()
    out = tf.pair_fields(_frame(newest_idx=K0 + 24), a, b, _al(), orient="long_minus_short", relation="long")
    assert out["change_post_24h"]["state"] == "ok"                          # hi == newest close
    assert out["volume_relative_24h_long"]["state"] == "ok"
    _assert_missing(out["change_post_72h"], "horizon_not_reached")
    out = tf.pair_fields(_frame(retained_idx=K0 - 24), a, b, _al(), orient="long_minus_short", relation="long")
    assert out["change_pre_24h"]["state"] == "ok"                           # lo == oldest retained close
    _assert_missing(out["change_pre_7d"], "bars_not_retained")
    out = tf.pair_fields(_frame(retained_idx=K0 - 480), a, b, _al(), orient="long_minus_short", relation="long")
    assert out["vol_ratio_24h_vs_20d"]["state"] == "ok"
    out = tf.pair_fields(_frame(retained_idx=K0 - 479), a, b, _al(), orient="long_minus_short", relation="long")
    _assert_missing(out["vol_ratio_24h_vs_20d"], "bars_not_retained")
    out = tf.pair_fields(_frame(retained_idx=480), a, b, _al(), orient="long_minus_short", relation="long")
    assert out["volume_relative_24h_long"]["state"] == "ok"                 # first summed close == retained
    out = tf.pair_fields(_frame(retained_idx=481), a, b, _al(), orient="long_minus_short", relation="long")
    _assert_missing(out["volume_relative_24h_long"], "bars_not_retained")


def _gap(series: tf.Hourly, lo: int, hi: int, *, volume: bool = False) -> tf.Hourly:
    close, vol = series.close.copy(), series.volume.copy()
    (vol if volume else close)[lo:hi] = np.nan
    return tf.Hourly(close, vol, series.priced)


def test_coverage_threshold_is_80_percent_inclusive():
    a, b = _legs()
    run = lambda aa, bb=b: tf.pair_fields(_frame(), aa, bb, _al(), orient="long_minus_short", relation="long")
    m = run(_gap(a, K0 + 2, K0 + 7))["change_post_24h"]                    # 20 of 25 closes: exactly 80 %
    assert (m["state"], m["bars_used"]) == ("ok", 20) and m["value"] == pytest.approx(0.0006 * 24, abs=1e-12)
    m = run(_gap(a, K0 + 2, K0 + 8))["change_post_24h"]
    assert (m["reason"], m["bars_used"]) == ("window_coverage_below_80pct", 19)
    m = run(_gap(a, K0 - 300, K0 - 205))["vol_ratio_24h_vs_20d"]            # 95 closes: 96 returns gone, 384 left
    assert (m["state"], m["bars_used"]) == ("ok", 384 + 24)
    m = run(_gap(a, K0 - 300, K0 - 204))["vol_ratio_24h_vs_20d"]
    assert (m["reason"], m["bars_used"]) == ("window_coverage_below_80pct", 383 + 24)
    m = run(_gap(a, K0 + 5, K0 + 8))["vol_ratio_24h_vs_20d"]                # post: 20 of 24 returns
    assert m["state"] == "ok"
    m = run(_gap(a, K0 + 5, K0 + 9))["vol_ratio_24h_vs_20d"]
    assert m["reason"] == "window_coverage_below_80pct"
    m = run(_gap(a, K0 - 600, K0 - 457))["corr_change_7d_vs_30d"]           # 143 closes: 576 of 720 returns left
    assert m["state"] == "ok"
    m = run(_gap(a, K0 - 600, K0 - 456))["corr_change_7d_vs_30d"]
    assert (m["reason"], m["bars_used"]) == ("window_coverage_below_80pct", 575)
    m = run(_gap(a, K0 + 10, K0 + 42))["corr_change_7d_vs_30d"]             # post: 135 of 168 returns
    assert (m["state"], m["bars_used"]) == ("ok", 720 + 135)
    m = run(_gap(a, K0 + 10, K0 + 43))["corr_change_7d_vs_30d"]
    assert (m["reason"], m["bars_used"]) == ("window_coverage_below_80pct", 720 + 134)
    m = run(_gap(a, K0 - 300, K0 - 200, volume=True))["volume_relative_24h_long"]   # 404 of 504 bars: incomplete days
    assert (m["reason"], m["bars_used"]) == ("context_not_collected", 404)
    m = run(_gap(a, K0 - 300, K0 - 199, volume=True))["volume_relative_24h_long"]
    assert (m["reason"], m["bars_used"]) == ("window_coverage_below_80pct", 403)


def test_a_missing_end_close_is_not_collected_not_a_shorter_change():
    a, b = _legs()
    for gone in (K0, K0 + 24):
        m = tf.pair_fields(_frame(), _gap(a, gone, gone + 1), b, _al(), orient="long_minus_short",
                           relation="long")["change_post_24h"]
        assert (m["reason"], m["bars_used"]) == ("context_not_collected", 24)


def test_flat_pre_window_is_zero_variance_for_the_volatility_ratio():
    i = np.arange(N)
    a = tf.Hourly(np.where(i <= K0, 2.0, np.exp(0.01 * (i % 2))), np.full(N, 10.0))
    b = tf.Hourly(np.full(N, 3.0), np.full(N, 10.0))
    m = tf.pair_fields(_frame(), a, b, _al(), orient="long_minus_short", relation="long")["vol_ratio_24h_vs_20d"]
    _assert_missing(m, "zero_variance")


def test_correlation_change_is_post_minus_pre_with_a_correlated_pre_window():
    rng = np.random.default_rng(11)
    ra = rng.normal(0, 0.01, N)
    rb = np.where(np.arange(N) <= K0, ra * 0.8 + rng.normal(0, 0.002, N), rng.normal(0, 0.01, N))
    a = tf.Hourly(np.exp(np.cumsum(ra)), np.full(N, 10.0))
    b = tf.Hourly(np.exp(np.cumsum(rb)), np.full(N, 10.0))
    m = tf.pair_fields(_frame(), a, b, _al(), orient="long_minus_short", relation="long")["corr_change_7d_vs_30d"]

    def r(arr, lo, hi):
        return [arr[i] / arr[i - 1] - 1 for i in range(lo, hi + 1)]
    pre = statistics.correlation(r(a.close, K0 - 719, K0), r(b.close, K0 - 719, K0))
    post = statistics.correlation(r(a.close, K0 + 1, K0 + 168), r(b.close, K0 + 1, K0 + 168))
    assert pre > 0.9 and abs(post) < 0.5
    assert m["value"] == pytest.approx(post - pre, abs=1e-9)


def test_prices_below_one_dollar_are_measured():
    i = np.arange(N)
    tiny = tf.Hourly(1e-5 * np.exp(0.001 * i), np.full(N, 10.0))          # a PEPE-sized price
    m = tf.coin_fields(_frame(), tiny, _al())["change_post_24h"]
    assert m["value"] == pytest.approx(0.001 * 24, abs=1e-12)


def test_an_unpriced_coin_subject_names_it():
    nan = tf.Hourly(np.full(N, np.nan), np.full(N, np.nan), priced=False)
    out = tf.coin_fields(_frame(), nan, _al())
    _assert_missing(out["change_post_24h"], "context_leg_unpriced")
    _assert_missing(out["vol_ratio_24h_vs_20d"], "context_leg_unpriced")
    _assert_missing(out["volume_relative_24h"], "context_leg_unpriced")


def _price(state="ok", close=2.0, volumes=(1_000_000.0,) * 30):
    return lambda *_a, **_k: um.PriceInput(state, date(2026, 11, 9), "no price" if state != "ok" else "",
                                           close_usd=close, source_id="binance-spot", venue="binance-spot",
                                           quote="USD", fetched_at="2026-11-10T00:00:00Z",
                                           volumes_usd=tuple(volumes))


def test_days_of_adv_records_name_window_inputs_and_codes():
    t0 = _ms("2026-11-10T13:00Z")
    frame = tf.Frame(first_close_ms=FIRST, n=N, newest_close_ms=_ms("2026-12-15T06:00Z"), retained_from_ms=0)
    m = tf.days_of_adv("c", "1000", t0, frame, "date_not_precise_enough")
    assert (m["reason"], m["window"], m["bars_used"], m["bars_expected"]) == ("date_not_precise_enough", None, 0, 31)
    assert tf.days_of_adv("c", "1000", None, frame)["reason"] == "instant_not_stated"
    win = {"start": "2026-10-10T00:00:00Z", "end": "2026-11-10T00:00:00Z"}   # 30 days before 9 Nov, through 9 Nov
    m = tf.days_of_adv("c", None, t0, frame)
    assert (m["reason"], m["window"], m["bars_expected"], m["price_date"]) \
        == ("context_not_collected", win, 31, "2026-11-09")
    m = tf.days_of_adv("c", "1000", t0, frame, loader=_price())
    assert (m["value"], m["bars_used"], m["window"]) == (1000 * 2.0 / 1_000_000.0, 31, win)
    m = tf.days_of_adv("c", "1000", t0, frame, loader=_price(state="unavailable-input", close=None))
    assert (m["reason"], m["bars_used"]) == ("context_leg_unpriced", 30)
    m = tf.days_of_adv("c", "1000", t0, frame, loader=_price(volumes=(None,) * 7 + (1e6,) * 23))
    assert (m["reason"], m["bars_used"]) == ("window_coverage_below_80pct", 24)
    m = tf.days_of_adv("c", "1000", t0, frame, loader=_price(volumes=(0.0,) * 7 + (1e6,) * 23))
    assert (m["reason"], m["bars_used"]) == ("window_coverage_below_80pct", 24)       # a zero volume is not a day
    m = tf.days_of_adv("c", "1000", t0, frame, loader=_price(volumes=(None,) * 5 + (1e6,) * 25))
    assert (m["reason"], m["bars_used"]) == ("context_not_collected", 26)
    m = tf.days_of_adv("c", "1000", t0, frame, loader=_price(close=None))
    assert (m["reason"], m["bars_used"]) == ("context_not_collected", 30)


def test_footprint_flags_and_the_coin_block():
    a, b = _legs()
    base = dict(id="e", start_ms=T0, ann_ms=T0, prec="instant", unlock=False, coin_id="c", relation="long")
    same = tf.footprint(tf.EventRef(known_ms=T0, **base), _frame(), align_by="effective_at",
                        orient="long_minus_short", legs=(a, b), coin=a)
    assert (same["known_after_event"], same["known_after_alignment"], same["inside_bar"]) == (False, False, False)
    assert same["coin"] is not None and same["t0"] == T0_ISO and same["alignment"] == "hour"
    later = tf.footprint(tf.EventRef(known_ms=T0 + 1, **base), _frame(), align_by="effective_at",
                         orient="long_minus_short", legs=(a, b), coin=None)
    assert later["known_after_event"] is True and later["coin"] is None
    month = tf.footprint(tf.EventRef(known_ms=T0 + H, **{**base, "prec": "month"}), _frame(),
                         align_by="effective_at", orient="long_minus_short", legs=(a, b), coin=a)
    assert (month["t0"], month["reason"], month["known_after_alignment"], month["inside_bar"]) \
        == (None, "date_not_precise_enough", False, False)
    none = tf.footprint(tf.EventRef(known_ms=T0 + H, **{**base, "ann_ms": tf.INT64_MIN}), _frame(),
                        align_by="announced_at", orient="long_minus_short", legs=(a, b), coin=a)
    assert (none["reason"], none["known_after_alignment"], none["inside_bar"]) == ("instant_not_stated", False, False)


def test_limits_floor_to_the_hour_and_keep_730_days():
    now = datetime(2026, 12, 15, 6, 37, 12, tzinfo=timezone.utc)
    newest, retained = tf.limits(now, None)
    assert newest == _ms("2026-12-15T06:00Z")
    assert retained == _ms("2024-12-15T08:00Z")                            # first bar opening at or after now - 730 d
    assert tf.limits(datetime(2026, 12, 15, 6, 0, tzinfo=timezone.utc), None)[1] == _ms("2024-12-15T07:00Z")
    assert tf.limits(now, _ms("2026-12-10T10:30Z"))[0] == _ms("2026-12-10T10:00Z")
    assert tf.limits(now, _ms("2026-12-20T00:00Z"))[0] == newest            # asof after now: now's close


def test_footprints_are_reused_within_the_hour(two_legs, monkeypatch):
    snap = _snap()
    reads = []
    real = bar_store.read_usd_bars_many
    monkeypatch.setattr(bar_store, "read_usd_bars_many", lambda *a, **k: reads.append(1) or real(*a, **k))
    kw = dict(legs=("usd-coin-fixture", "usd-two-fixture"), align_by="effective_at", orient="long_minus_short")
    first = tf.compute(snap, np.arange(snap.n), now=LNOW + timedelta(minutes=2), **kw)
    again = tf.compute(snap, np.arange(snap.n), now=LNOW + timedelta(minutes=59, seconds=5), **kw)
    assert again == first and len(reads) == 1


def test_compute_rejects_an_unknown_alignment_or_orientation_alone(two_legs):
    snap = _snap()
    with pytest.raises(ValueError):
        tf.compute(snap, np.arange(snap.n), legs=None, align_by="nope", orient="long_minus_short", now=LNOW)
    with pytest.raises(ValueError):
        tf.compute(snap, np.arange(snap.n), legs=None, align_by="effective_at", orient="nope", now=LNOW)


def test_compute_reads_enough_history_for_every_window(two_legs):
    snap = _snap()
    fps = tf.compute(snap, np.arange(snap.n), legs=("usd-coin-fixture", "usd-two-fixture"), align_by="known_at",
                     orient="long_minus_short", now=LNOW)
    mid = next(f for f in fps if f["event_id"] == "e-mid")                 # t0 15 Nov: 30 d + 20 d of bars stored
    assert mid["alignment"] == "hour"                                       # a listing, not an unlock
    for f in ("vol_ratio_24h_vs_20d", "volume_relative_24h_long", "volume_relative_24h_short", "change_post_7d"):
        m = mid["pair"][f]
        assert m["state"] == "ok" and m["bars_used"] == m["bars_expected"], f
    # corr: all 720 pre returns are read; the short leg's smooth path makes them flat (no correlation)
    m = mid["pair"]["corr_change_7d_vs_30d"]
    assert (m["reason"], m["bars_used"]) == ("zero_variance", 720)


def test_a_leg_without_stored_bars_is_unpriced(two_legs):
    snap = _snap()
    fps = tf.compute(snap, np.arange(snap.n), legs=("usd-coin-fixture", "usd-nobars-fixture"),
                     align_by="effective_at", orient="long_minus_short", now=LNOW)
    _assert_missing(fps[0]["pair"]["change_post_24h"], "context_leg_unpriced")


# --- mutation-run guards (Bundle D step 16, second pass) -------------------------------------------------------------

def _i(t0_iso: str) -> int:
    """Index of the stored bar closing at t0 (bar i opens BASE + i h, closes an hour later)."""
    return int((pd.Timestamp(t0_iso) - BASE) / pd.Timedelta(hours=1)) - 1


def test_compute_places_every_event_on_the_stored_grid_exactly(quad_legs):
    snap = _snap()
    by = {f["event_id"]: f for f in tf.compute(snap, np.arange(snap.n), legs=("usd-coin-fixture", "usd-two-fixture"),
                                               align_by="effective_at", orient="long_minus_short", now=LNOW)}
    i = _i("2026-11-01T06:00Z")
    coin = 1e-6 * ((i + 24) ** 2 - i ** 2)
    assert by["e-early"]["coin"]["change_post_24h"]["value"] == pytest.approx(coin, abs=1e-12)
    assert by["e-early"]["pair"]["change_post_24h"]["value"] == pytest.approx(coin - 0.0004 * 24, abs=1e-12)
    pre = 1e-6 * (i ** 2 - (i - 168) ** 2)
    assert by["e-early"]["coin"]["change_pre_7d"]["value"] == pytest.approx(pre, abs=1e-12)
    j = _i("2026-11-28T12:00Z")                                             # the newest event: post windows read
    assert by["e-late"]["coin"]["change_post_72h"]["value"] == pytest.approx(1e-6 * ((j + 72) ** 2 - j ** 2), abs=1e-12)
    m = by["e-early"]["pair"]["corr_change_7d_vs_30d"]                     # oldest event: its 30 d lookback read
    assert (m["reason"], m["bars_used"]) == ("zero_variance", 720)        # the short leg's returns are constant


def test_missing_records_that_read_nothing_report_zero_bars():
    a, b = _legs()
    nan = tf.Hourly(np.full(N, np.nan), np.full(N, np.nan), priced=False)
    read_nothing = {"horizon_not_reached", "bars_not_retained", "context_leg_unpriced", "event_on_both_legs"}
    cases = [tf.pair_fields(_frame(newest_idx=K0 + 5), a, b, _al(), orient="long_minus_short", relation="long"),
             tf.pair_fields(_frame(retained_idx=K0), a, b, _al(), orient="long_minus_short", relation="long"),
             tf.pair_fields(_frame(), a, nan, _al(), orient="long_minus_short", relation="long"),
             tf.pair_fields(_frame(), a, b, _al(), orient="event_leg_minus_other", relation="both"),
             tf.coin_fields(_frame(newest_idx=K0 + 5), a, _al()),
             tf.coin_fields(_frame(retained_idx=K0), a, _al()), tf.coin_fields(_frame(), nan, _al()),
             tf.pair_fields(_frame(), a, b, tf.Alignment(T0, "hour", "known_after_alignment", T0, False, False),
                            orient="long_minus_short", relation="long")]
    read_nothing.add("known_after_alignment")
    seen = set()
    for out in cases:
        for f, m in out.items():
            if m["reason"] in read_nothing:
                seen.add(m["reason"])
                assert m["bars_used"] == 0 and m["bars_expected"] == _want_expected(f), (f, m)
    assert seen == read_nothing


def test_coin_fields_without_an_instant_carry_the_alignment_code():
    a, _ = _legs()
    month = tf.Alignment(None, None, "date_not_precise_enough", None, False, False)
    out = tf.coin_fields(_frame(), a, month)
    assert tuple(out) == tuple(f for f in tf.COIN_FIELDS if f != "unlock_days_of_adv")
    assert {m["reason"] for m in out.values()} == {"date_not_precise_enough"}
    adv = tf.measured("unlock_days_of_adv", None, None, None, 0, 31, "instant_not_stated")
    assert tf.coin_fields(_frame(), a, month, adv=adv)["unlock_days_of_adv"] is adv


T_ADV = "2026-11-10T13:00Z"                                                   # price date 9 Nov; window 10 Oct-8 Nov


def _adv_frame():
    return tf.Frame(first_close_ms=FIRST, n=N, newest_close_ms=_ms("2026-12-15T06:00Z"), retained_from_ms=0)


def test_days_of_adv_records_its_bars(world):
    days = _days()
    _write_days({d0: 2.0 for d0 in days}, {d0: 1_000_000.0 for d0 in days})
    got = tf.days_of_adv("usd-coin-fixture", "1000", _ms(T_ADV), _adv_frame())
    assert (got["state"], got["bars_used"], got["bars_expected"]) == ("ok", 31, 31)
    assert got["window"] == {"start": "2026-10-10T00:00:00Z", "end": "2026-11-10T00:00:00Z"}
    none = tf.days_of_adv("usd-coin-fixture", None, _ms(T_ADV), _adv_frame())
    assert (none["reason"], none["bars_used"], none["bars_expected"], none["price_date"]) \
        == ("context_not_collected", 0, 31, "2026-11-09")


@pytest.mark.parametrize("empty,reason", [(6, "context_not_collected"), (7, "window_coverage_below_80pct")])
def test_days_of_adv_coverage_counts_volume_days_and_the_close(world, empty, reason):
    days = _days()
    gone = {date(2026, 10, 10) + timedelta(days=k) for k in range(empty)}    # inside the 30-day window
    _write_days({d0: 2.0 for d0 in days}, {d0: 0.0 if d0 in gone else 1_000_000.0 for d0 in days})
    got = tf.days_of_adv("usd-coin-fixture", "1000", _ms(T_ADV), _adv_frame())
    assert (got["reason"], got["bars_used"], got["bars_expected"]) == (reason, 31 - empty, 31)


def test_days_of_adv_without_a_close_on_the_price_date_is_unpriced(world):
    days = [d0 for d0 in _days() if d0 != date(2026, 11, 9)]
    _write_days({d0: 2.0 for d0 in days}, {d0: 1_000_000.0 for d0 in days})
    got = tf.days_of_adv("usd-coin-fixture", "1000", _ms(T_ADV), _adv_frame())
    assert (got["reason"], got["bars_used"], got["bars_expected"]) == ("context_leg_unpriced", 30, 31)


def test_days_of_adv_without_a_close_on_the_price_date_is_unpriced(world):
    days = [d0 for d0 in _days() if d0 != date(2026, 11, 9)]
    _write_days({d0: 2.0 for d0 in days}, {d0: 1_000_000.0 for d0 in days})
    got = tf.days_of_adv("usd-coin-fixture", "1000", _ms(T_ADV), _adv_frame())
    assert (got["reason"], got["bars_used"], got["bars_expected"]) == ("context_leg_unpriced", 30, 31)


# --- golden: footprints byte for byte as before the speed work (PR #317 item 3) ---------------------------------------

GOLDEN_DIR = Path(__file__).parent / "fixtures" / "golden"


def _same(a, b, where: str = "") -> None:
    """Equal structure, keys, texts and integers; floats to 1e-12 relative or absolute (the platform's libm in the
    last bits; a correlation change near zero is the difference of two values near 1)."""
    assert type(a) is type(b) or {type(a), type(b)} <= {int, float}, where
    if isinstance(a, dict):
        assert a.keys() == b.keys(), where
        for k in a:
            _same(a[k], b[k], f"{where}.{k}")
    elif isinstance(a, list):
        assert len(a) == len(b), where
        for i, (x, y) in enumerate(zip(a, b)):
            _same(x, y, f"{where}[{i}]")
    elif isinstance(a, float):
        assert math.isclose(a, b, rel_tol=1e-12, abs_tol=1e-12), (where, a, b)     # differences of O(1) values
    else:
        assert a == b, where


def _golden(name: str, got: bytes) -> None:
    """Byte for byte on Windows, where the records were written by the code before the change (the same libm);
    elsewhere the same structure with floats to 1e-12 relative, since `log`/`exp` differ in the last bits by
    platform for the old code as much as for the new."""
    p = GOLDEN_DIR / name
    if os.environ.get("WRITE_GOLDEN") == "1":
        p.write_bytes(got)
    want = p.read_bytes()
    if sys.platform == "win32":
        assert got == want, name
    else:
        _same(json.loads(got), json.loads(want), name)


@pytest.mark.parametrize("store", ["two_legs", "quad_legs"])
def test_footprints_match_the_golden_record(store, request):
    request.getfixturevalue(store)
    snap = _snap()
    pos = np.arange(snap.n)
    runs = []
    for legs in (("usd-coin-fixture", "usd-two-fixture"), ("usd-two-fixture", "usd-coin-fixture"), None):
        for align_by in ("effective_at", "known_at"):
            for orient in ("long_minus_short", "event_leg_minus_other"):
                for asof in (None, _ms("2026-11-20T00:00Z")):
                    tf.clear_cache()
                    runs.append(tf.compute(snap, pos, legs=legs, align_by=align_by, orient=orient, now=LNOW,
                                           asof_ms=asof))
    _golden(f"footprints_{store}.json", json.dumps(runs, sort_keys=True, allow_nan=False).encode())


def test_field_functions_match_the_golden_record():
    a, b = _legs()
    i = np.arange(N)
    flat = tf.Hourly(np.full(N, 2.0), np.full(N, 10.0))
    rough = tf.Hourly(np.exp(0.001 * i + 0.003 * np.sin(i)), np.where(i % 7 == 0, np.nan, 5.0 + i % 11))
    out = []
    for frame in (_frame(), _frame(newest_idx=K0 + 30), _frame(retained_idx=K0 - 300)):
        for x, y in ((a, b), (b, a), (a, rough), (rough, flat)):
            for orient, rel in (("long_minus_short", "long"), ("event_leg_minus_other", "short"),
                                ("event_leg_minus_other", "both")):
                out.append(tf.pair_fields(frame, x, y, _al(), orient=orient, relation=rel))
        for c in (a, b, rough, flat):
            out.append(tf.coin_fields(frame, c, _al()))
    _golden("footprint_fields.json", json.dumps(out, sort_keys=True, allow_nan=False).encode())


# --- never stale: every cache key is made of live file stats (PR #317 item 3) ----------------------------------------

def _early(**kw) -> dict:
    snap = _snap()
    fps = tf.compute(snap, np.arange(snap.n), legs=("usd-coin-fixture", "usd-two-fixture"), align_by="effective_at",
                     orient="long_minus_short", now=LNOW + timedelta(minutes=5), **kw)
    return next(f for f in fps if f["event_id"] == "e-early")


def _rewrite(cid: str, mkt: str, hours: range, factor: float, start=BASE) -> None:
    rows = []
    for i in hours:
        c = math.exp(0.001 * i) * factor
        rows.append({"ts_open": start + pd.Timedelta(hours=i), "open": c, "high": c, "low": c, "close": c,
                     "volume_base": 1.0, "volume_quote": 1000.0, "trade_count": 1, "taker_buy_base": None,
                     "source_id": "binance-spot", "market": mkt, "quote": "USD", "fetched_at": pd.Timestamp(LNOW)})
    bar_store.write_bars(cid, "binance-spot", mkt, "1h", rows, now=LNOW)


def test_a_rewritten_partition_changes_the_next_answer(two_legs):
    before = _early()["coin"]["change_post_24h"]["value"]
    i = _i("2026-11-01T06:00Z")
    _rewrite("usd-coin-fixture", "DLXUSD", range(i + 24, i + 25), 2.0)          # the bar closing at t0 + 24 h
    after = _early()["coin"]["change_post_24h"]["value"]
    assert after == pytest.approx(before + math.log(2.0) - (0.002 if (i + 24) % 2 else 0.0), abs=1e-9)


def test_a_new_partition_file_changes_the_next_answer(two_legs, monkeypatch):
    reads = []
    real = bar_store.read_usd_bars_many
    monkeypatch.setattr(bar_store, "read_usd_bars_many", lambda *a, **k: reads.append(1) or real(*a, **k))
    _early()
    _early()
    assert len(reads) == 1                                                   # unchanged files: one read
    _rewrite("usd-coin-fixture", "DLXUSD", range(0, 1), 1.0, start=pd.Timestamp("2025-06-01T00:00Z"))
    _early()
    assert len(reads) == 2                                                   # a 2025 partition file appeared


def test_a_sources_edit_changes_the_next_answer(two_legs):
    assert _early()["pair"]["change_post_24h"]["state"] == "ok"
    p = Path(os.environ["PAIR_TRADING_SOURCES_PATH"])
    doc = json.loads(p.read_text())
    for r in doc["sources"]:
        if r["id"] == "binance-spot":
            r["approval"]["scope"]["display"] = False
    p.write_text(json.dumps(doc))
    assert _early()["pair"]["change_post_24h"]["reason"] == "context_leg_unpriced"
