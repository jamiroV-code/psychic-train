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
import statistics
from datetime import date, datetime, timedelta, timezone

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


@pytest.fixture
def two_legs(tmp_path, monkeypatch):
    reg = json.loads(json.dumps(REGISTRY))
    reg["coins"]["usd-two-fixture"] = {"symbol": "TWX", "alt_ids": [], "lineage": [],
                                       "markets": [_m("binance-spot", "TWXUSD", "USD")]}
    install(tmp_path, monkeypatch, registry=reg)
    n = int((pd.Timestamp(LNOW) - BASE) / pd.Timedelta(hours=1))
    for cid, mkt, slope in (("usd-coin-fixture", "DLXUSD", 0.001), ("usd-two-fixture", "TWXUSD", 0.0004)):
        rows = []
        for i in range(n):
            c = math.exp(slope * i + (0.002 if i % 2 else 0.0) * (cid == "usd-coin-fixture"))
            rows.append({"ts_open": BASE + pd.Timedelta(hours=i), "open": c, "high": c, "low": c, "close": c,
                         "volume_base": 1.0, "volume_quote": 1000.0, "trade_count": 1, "taker_buy_base": None,
                         "source_id": "binance-spot", "market": mkt, "quote": "USD", "fetched_at": pd.Timestamp(LNOW)})
        bar_store.write_bars(cid, "binance-spot", mkt, "1h", rows, now=LNOW)
    tcx.BARS.clear()
    tf.clear_cache()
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
