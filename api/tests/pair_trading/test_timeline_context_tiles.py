"""Timetable v2 Slice 2 tile builder (`timeline_context.build_context_tile`; PLAN step 3): anchor once on the 1h
grid, bar-close stamping, the anchor seam, `asof` truncation, tiles that agree with a whole-series computation,
the bounded thread-safe tile cache with `z_fit` in its key (TT-17, TT-19, TT-24 server, TT-26 series, T2-3, T2-4,
T2-8, T2-13, T2-14). Bars are written with the real writers into an isolated store."""
from __future__ import annotations

import copy
import threading
from datetime import datetime, timedelta, timezone

import numpy as np
import pandas as pd
import pytest

from api.analytics.pair_trading import conditions, pair, screen
from api.analytics.pair_trading import timeline_context as tc
from api.analytics.pair_trading.anchors import AnchorError
from api.data.pair_trading import bar_store
from api.data.pair_trading.universe import PairUniverse, UniverseRow
from api.tests.pair_trading.fixtures.bars.helpers import REGISTRY, _m, install

NOW = datetime(2026, 11, 19, 12, 30, tzinfo=timezone.utc)
H = timedelta(hours=1)
D = timedelta(days=1)
START_1H = pd.Timestamp("2026-08-11T00:00", tz="UTC")          # 100 days of 1h bars before the newest close
END_1H = pd.Timestamp("2026-11-19T12:00", tz="UTC")             # newest completed 1h bar closes here
COINS = {"long-usd": ("LGD", "binance-spot", "LGDUSD", "USD"), "short-usd": ("SHD", "binance-spot", "SHDUSD", "USD"),
         "long-usdt": ("LGT", "binance-spot", "LGTUSDT", "USDT")}
LEGS = (tc.Leg("LGD", "long-usd"), tc.Leg("SHD", "short-usd"))


def _registry() -> dict:
    reg = copy.deepcopy(REGISTRY)
    reg["coins"].update({cid: {"symbol": s, "alt_ids": [], "lineage": [], "markets": [_m(src, mkt, q)]}
                         for cid, (s, src, mkt, q) in COINS.items()})
    return reg


def _universe() -> PairUniverse:
    items = [(cid, v[0]) for cid, v in COINS.items()] + [("bitcoin", "BTC")]
    return PairUniverse(reason="snapshot", as_of="2026-11-16", memberships=None,
                        coins=[UniverseRow(symbol=s, coin_id=c, name=None, market_cap_rank=i + 1)
                               for i, (c, s) in enumerate(items)])


def _rows(cid, src, mkt, quote, interval, opens, closes, t0, skip=()) -> list[dict]:
    step = timedelta(seconds=bar_store.STEP_S[interval])
    return [{"ts_open": t0 + i * step, "open": float(o), "high": float(max(o, c)) * 1.001,
             "low": float(min(o, c)) * 0.999, "close": float(c), "volume_base": 10.0 + i % 7,
             "volume_quote": (10.0 + i % 7) * float(c), "trade_count": 3, "taker_buy_base": 4.0, "source_id": src,
             "market": mkt, "quote": quote, "fetched_at": NOW}
            for i, (o, c) in enumerate(zip(opens, closes)) if i not in skip]


def _walk(seed: int, n: int, level: float, gap_opens: bool = True) -> tuple[np.ndarray, np.ndarray]:
    rng = np.random.default_rng(seed)
    closes = level * np.exp(np.cumsum(rng.normal(0, 0.006, n)))
    opens = np.r_[level, closes[:-1]]
    if gap_opens:                                                # open differs from the previous close (D2-2 seam)
        opens = opens * (1 + rng.normal(0, 0.002, n))
    return opens, closes


@pytest.fixture(autouse=True)
def store(tmp_path, monkeypatch, isolated_cache):
    screen.clear_cache()
    tc.TILES.clear(); tc.BARS.clear()
    install(tmp_path, monkeypatch, registry=_registry())
    n1 = int((END_1H - START_1H) / H)
    for k, (cid, (_, src, mkt, q)) in enumerate(COINS.items()):
        o, c = _walk(10 + k, n1, 50.0 + 20 * k)
        bar_store.write_bars(cid, src, mkt, "1h", _rows(cid, src, mkt, q, "1h", o, c, START_1H,
                                                         skip=(500,) if cid == "short-usd" else ()), now=NOW)
    n1d = 260
    d0 = pd.Timestamp("2026-11-19", tz="UTC") - n1d * D
    for k, cid in enumerate(("long-usd", "short-usd")):
        _, src, mkt, q = COINS[cid]
        o, c = _walk(40 + k, n1d, 40.0 + k)
        bar_store.write_bars(cid, src, mkt, "1d", _rows(cid, src, mkt, q, "1d", o, c, d0), now=NOW)
    o, c = _walk(50, n1d, 60000.0)
    bar_store.write_bars("bitcoin", "binance-spot", "BTCUSDT", "1d",
                         _rows("bitcoin", "binance-spot", "BTCUSDT", "USDT", "1d", o, c, d0), now=NOW)
    for interval, t0, n in (("1d", d0, n1d), ("1h", START_1H, n1)):
        ones = np.full(n, 1.0)
        bar_store.write_bars("usdt-usd", "bitstamp-spot", "usdtusd", interval,
                             _rows("usdt-usd", "bitstamp-spot", "usdtusd", "USD", interval, ones, ones, t0,
                                   skip=(n - 30,) if interval == "1h" else ()), now=NOW)
    yield
    tc.TILES.clear(); tc.BARS.clear()
    screen.clear_cache()


def tile(channels, tf="1h", tile_id="2026-W46", legs=LEGS, now=NOW, **kw):
    return tc.build_context_tile(tc.TileQuery(channels=tuple(channels), tf=tf, tile=tile_id, legs=legs, **kw), now,
                                 universe=_universe())


def series(resp, key, line=0) -> dict[str, float | None]:
    ch = next(c for c in resp.channels if c.key == key)
    ln = ch.lines[line]
    return dict(zip(ln.times, ln.values))


def iso(t) -> str:
    return pd.Timestamp(t).strftime("%Y-%m-%dT%H:%M:%SZ")


def frame(cid, interval="1h"):
    return bar_store.read_usd_bars(cid, interval, START_1H - 300 * D, END_1H, now=NOW).frame.set_index("ts_open")


# --- tiles and stamping ---------------------------------------------------------------------------------------------

@pytest.mark.parametrize("tf,tile_id,start,end", [("1h", "2026-W46", "2026-11-09", "2026-11-16"),
                                                    ("4h", "2026-10", "2026-10-01", "2026-11-01"),
                                                    ("1d", "2026-Q4", "2026-10-01", "2027-01-01")])
def test_tiles_are_calendar_weeks_months_and_quarters(tf, tile_id, start, end):
    a, b = tc.tile_bounds(tile_id, tf)
    assert (a, b) == (pd.Timestamp(start, tz="UTC"), pd.Timestamp(end, tz="UTC"))


@pytest.mark.parametrize("tf,tile_id", [("1h", "2026-12"), ("4h", "2026-W50"), ("1d", "2026-Q5"), ("1h", "2026-W54")])
def test_a_tile_of_another_tier_is_refused(tf, tile_id):
    with pytest.raises(tc.ContextInputError):
        tc.tile_bounds(tile_id, tf)


def test_every_point_is_a_bar_close_inside_the_tile_and_nothing_after_the_newest_closed_bar():
    r = tile(["pair-ratio", "corr"], tile_id="2026-W47")              # 2026-11-16 .. 23, now 11-19 12:30
    for ch in r.channels:
        times = [pd.Timestamp(t) for t in ch.lines[0].times]
        assert times[0] == pd.Timestamp("2026-11-16T01:00Z") and times[-1] == pd.Timestamp("2026-11-19T12:00Z")
        assert all((t - pd.Timestamp("2026-11-16T00:00Z")) % H == timedelta(0) for t in times)
    assert r.newest_close == "2026-11-19T12:00:00Z"


def test_pair_ratio_is_the_index_of_usd_closes_over_the_anchor_bar_opens():
    r = tile(["pair-ratio"], tile_id="2026-W46")
    a = pd.Timestamp("2026-11-01T00:00Z")                              # default `month` on the 1h grid (D2-1)
    assert r.anchor_resolved.instant == iso(a) and r.anchor_resolved.kind == "month"
    fl, fs = frame("long-usd"), frame("short-usd")
    r0 = fl.loc[a, "open_usd"] / fs.loc[a, "open_usd"]
    got = series(r, "pair-ratio")
    t = pd.Timestamp("2026-11-12T08:00Z")
    assert got[iso(t)] == pytest.approx(100 * (fl.loc[t - H, "close_usd"] / fs.loc[t - H, "close_usd"]) / r0,
                                        rel=1e-15)


def test_the_anchor_point_is_exactly_100_from_the_opens_and_replaces_the_close_ending_there():
    r = tile(["pair-ratio", "leg-changes"], tile_id="2026-W44")         # Oct 26 .. Nov 2 holds the anchor instant
    a = iso(pd.Timestamp("2026-11-01T00:00Z"))
    assert series(r, "pair-ratio")[a] == 100.0
    assert series(r, "leg-changes", 0)[a] == 0.0 and series(r, "leg-changes", 1)[a] == 0.0
    fl, fs = frame("long-usd"), frame("short-usd")
    ending = fl.loc[pd.Timestamp(a) - H, "close_usd"] / fs.loc[pd.Timestamp(a) - H, "close_usd"]
    r0 = fl.loc[pd.Timestamp(a), "open_usd"] / fs.loc[pd.Timestamp(a), "open_usd"]
    assert 100 * ending / r0 != 100.0                                  # the replaced close differs (open != close)


def test_pair_ratio_equals_build_pair_after_the_anchor():
    """TT-19: for t >= anchor `100 x R_t / R_anchor` equals `100 x (1 + ratio_change)` of the Pair page."""
    p = pair.build_pair("LGD", "SHD", None, None, 0.5, 1000.0, NOW, universe=_universe())
    r = tile(["pair-ratio"], tile_id="2026-W47")
    last = series(r, "pair-ratio")[r.newest_close]
    assert last == pytest.approx(100 * (1 + p.ratio_change.value), rel=1e-12)
    assert p.anchor_resolved.instant == r.anchor_resolved.instant


def test_the_anchor_is_one_instant_at_every_tier_and_values_agree_at_shared_closes():
    """TT-17, T2-8: tiers never move the anchor; a 4h close equals the 1h close at the same instant."""
    h = tile(["pair-ratio", "spread-standardized"], tf="1h", tile_id="2026-W46")
    f = tile(["pair-ratio", "spread-standardized"], tf="4h", tile_id="2026-11")
    d = tile(["pair-ratio"], tf="1d", tile_id="2026-Q4")
    assert h.anchor_resolved == f.anchor_resolved == d.anchor_resolved
    hv, fv = series(h, "pair-ratio"), series(f, "pair-ratio")
    shared = [t for t in hv if t in fv and hv[t] is not None]
    assert len(shared) >= 40
    assert all(hv[t] == pytest.approx(fv[t], rel=1e-14) for t in shared)
    assert series(d, "pair-ratio")                                     # 1d reads its own daily bars, same anchor


def test_a_custom_anchor_inside_a_4h_bar_is_inserted_at_its_instant():
    r = tile(["pair-ratio"], tf="4h", tile_id="2026-11", anchor="2026-11-10T10:00Z")
    got = series(r, "pair-ratio")
    assert got["2026-11-10T10:00:00Z"] == 100.0
    times = list(got)
    assert times == sorted(times) and "2026-11-10T08:00:00Z" in got and "2026-11-10T12:00:00Z" in got


def test_spread_tiles_equal_the_whole_series_computation():
    """Each tile reads its own lookback, so adjacent tiles agree with one computation on the whole series."""
    fl, fs = frame("long-usd"), frame("short-usd")
    grid = pd.date_range(START_1H, END_1H - H, freq="1h")
    la = np.log(fl["close_usd"].reindex(grid).to_numpy(dtype="float64"))
    lb = np.log(fs["close_usd"].reindex(grid).to_numpy(dtype="float64"))
    z, beta, _, _ = tc.rolling_spread(la, lb, 60 * 24, "ols", "prior")
    whole = {iso(t + H): (None if np.isnan(v) else float(v)) for t, v in zip(grid, z)}
    for w in ("2026-W45", "2026-W46"):
        r = tile(["spread-standardized"], tile_id=w, hedge="ols", z_fit="prior")
        got = series(r, "spread-standardized")
        assert got and all(got[t] == whole[t] for t in got)
        ch = r.channels[0]
        assert ch.extra["bars_expected"] == 60 * 24 and ch.extra["hedge"] == "ols" and ch.extra["z_fit"] == "prior"


@pytest.mark.parametrize("c_l", [20, 60])
def test_corr_and_vol_ratio_tiles_equal_the_whole_series_at_each_window(c_l):
    """The L1b return window is 20 d by default with a 60 d option (frozen 3.4, PLAN D2-8); each tile agrees with
    one computation on the whole series and names its window in the label."""
    fl, fs = frame("long-usd"), frame("short-usd")
    grid = pd.date_range(START_1H, END_1H - H, freq="1h")
    rl = tc.simple_returns_pct(fl["close_usd"].reindex(grid).to_numpy(dtype="float64"))
    rs = tc.simple_returns_pct(fs["close_usd"].reindex(grid).to_numpy(dtype="float64"))
    for key, fn in (("corr", tc.rolling_corr), ("vol-ratio", tc.rolling_vol_ratio)):
        vals, _, _ = fn(rl, rs, c_l * 24)
        whole = {iso(t + H): (None if np.isnan(v) else float(v)) for t, v in zip(grid, vals)}
        for w in ("2026-W45", "2026-W46"):
            r = tile([key], tile_id=w, c_l=c_l)
            got = series(r, key)
            assert got and all(got[t] == pytest.approx(whole[t], rel=1e-12, abs=1e-12) if whole[t] is not None
                               else got[t] is None for t in got)
            ch = r.channels[0]
            assert ch.window == f"{c_l} d · 1h bars · simple returns"
            assert ch.extra["window_days"] == c_l and ch.extra["bars_expected"] == c_l * 24


def test_the_60_day_return_window_differs_from_the_20_day_one():
    a, b = tile(["corr"], tile_id="2026-W46"), tile(["corr"], tile_id="2026-W46", c_l=60)
    assert b.channels is not a.channels and series(a, "corr") != series(b, "corr")


def test_another_return_window_is_refused():
    with pytest.raises(tc.ContextInputError, match="c_l is one of 20, 60"):
        tile(["corr"], tile_id="2026-W46", c_l=30)


def test_a_missing_leg_bar_reads_unpriced_and_a_missing_conversion_reads_the_conversion_gap():
    week = (START_1H + 500 * H).isocalendar()                          # bar 500 is missing on the short leg
    r = tile(["spread-standardized"], tile_id=f"{week[0]}-W{week[1]:02d}", z_l=20)
    gaps = r.channels[0].lines[0].gaps
    t500 = iso(START_1H + 500 * H + H)
    assert any(g.end == t500 and g.reason_code == "context_leg_unpriced" and g.phrase == "SHD has no US-dollar close "
               "here" for g in gaps)
    n1 = int((END_1H - START_1H) / H)
    gap_close = iso(START_1H + (n1 - 30) * H + H)
    r2 = tile(["pair-ratio"], tile_id="2026-W47", legs=(tc.Leg("LGT", "long-usdt"), tc.Leg("SHD", "short-usd")))
    g = [x for x in r2.channels[0].lines[0].gaps if x.end == gap_close]
    assert g and g[0].reason_code == "context_conversion_gap"
    assert series(r2, "pair-ratio")[gap_close] is None


def test_short_history_before_the_first_bars_is_a_code_never_zero():
    r = tile(["spread-standardized", "corr"], tile_id="2026-W34", z_l=90)    # 90 d window, 100 d of data
    for ch in r.channels:
        ln = ch.lines[0]
        assert all(v is None for v in ln.values[:24])
        assert ln.gaps[0].reason_code == "context_short_history"
        assert "fewer than" in ln.gaps[0].phrase
        assert 0.0 not in ln.values


def test_legs_not_chosen_and_the_daily_channels_without_legs():
    r = tile(["pair-ratio", "btc-vs-average"], legs=None, tile_id="2026-W46")
    pr = next(c for c in r.channels if c.key == "pair-ratio").lines[0]
    assert all(v is None for v in pr.values) and pr.gaps[0].reason_code == "legs_not_chosen"
    assert pr.gaps[0].phrase == "choose both legs to see the pair numbers"
    btc = series(r, "btc-vs-average")
    assert list(btc)[0] == "2026-11-10T00:00:00Z" and len(btc) == 7       # day closes of the week, as daily steps


def test_btc_vs_average_equals_conditions_1d_at_its_end():
    """TT-28, UI-17: the series equals Phase 08's 200-bar 1d average distance at the same day end."""
    c = conditions.build_conditions("1d", NOW, universe=_universe())
    b = next(x for x in c.btc_vs_average if x.interval == "1d")
    r = tile(["btc-vs-average"], legs=None, tile_id="2026-W47")
    assert b.distance_pct.value is not None
    assert series(r, "btc-vs-average")[b.bar_time] == b.distance_pct.value


def test_share_states_its_counts_and_todays_coin_list():
    r = tile(["share-above-average"], legs=None, tile_id="2026-W47")
    ch = r.channels[0]
    assert ch.lines[0].label_note == "today's coin list" and ch.extra["label_note"] == "today's coin list"
    assert len(ch.extra["computable"]) == len(ch.lines[0].values)
    i = ch.lines[0].times.index("2026-11-19T00:00:00Z")
    assert ch.extra["computable"][i] == 3 and ch.extra["left_out"][i] == 1     # long-usdt has no 1d bars
    assert ch.lines[0].values[i] == pytest.approx(100 * ch.extra["above"][i] / 3)


def test_volume_relative_is_daily_and_equals_phase_08():
    r = tile(["volume-relative"], tile_id="2026-W46")
    got = series(r, "volume-relative")
    fl = frame("long-usd", "1d")
    day = pd.Timestamp("2026-11-12T00:00Z")
    vals = fl["volume_usd"].reindex(pd.date_range(day - 21 * D, day - D, freq="1D")).tolist()
    assert got[iso(day)] == conditions.relative_to_lookback(vals, 20).value


# --- asof (D2-1, D2-9; T2-4, T2-13) ---------------------------------------------------------------------------------

def test_asof_truncates_every_channel_and_resolves_month_against_asof():
    asof = pd.Timestamp("2026-10-20T15:30Z")
    chans = ["pair-ratio", "leg-changes", "spread-standardized", "corr", "vol-ratio", "hedge-ratio", "btc-vs-average",
             "volume-relative", "share-above-average"]
    for tf, tid in (("1h", "2026-W43"), ("4h", "2026-10"), ("1d", "2026-Q4")):
        r = tile(chans, tf=tf, tile_id=tid, asof=asof)
        assert r.anchor_resolved.instant == "2026-10-01T00:00:00Z"
        for ch in r.channels:
            for ln in ch.lines:
                assert ln.times and all(pd.Timestamp(t) <= asof for t in ln.times), (tf, ch.key)


def test_a_custom_anchor_after_asof_is_refused():
    with pytest.raises(AnchorError, match="after the 'as known on' time"):
        tile(["pair-ratio"], anchor="2026-10-25T00:00Z", asof=pd.Timestamp("2026-10-20T00:00Z"))


def test_an_anchor_older_than_retention_nulls_only_the_anchored_series():
    later = NOW + timedelta(days=800)
    r = tile(["pair-ratio", "spread-standardized"], anchor="2026-09-01T00:00Z", now=later, tile_id="2026-W46")
    assert r.anchor_resolved.retained is False
    pr = next(c for c in r.channels if c.key == "pair-ratio").lines[0]
    assert {g.reason_code for g in pr.gaps} == {"bars_not_retained"}


# --- cache (FZ-2, D2-15; T2-3, T2-14) -------------------------------------------------------------------------------

def test_z_fit_z_l_hedge_anchor_and_asof_each_get_their_own_tile():
    base = dict(tile_id="2026-W46")
    a = tile(["spread-standardized", "pair-ratio"], **base)
    assert tile(["spread-standardized", "pair-ratio"], **base).channels is a.channels      # served from the cache
    others = [tile(["spread-standardized", "pair-ratio"], z_fit="prior", **base),
              tile(["spread-standardized", "pair-ratio"], z_l=20, **base),
              tile(["spread-standardized", "pair-ratio"], hedge="ols", **base),
              tile(["spread-standardized", "pair-ratio"], anchor="2026-11-05T00:00Z", **base),
              tile(["spread-standardized", "pair-ratio"], asof=pd.Timestamp("2026-11-12T00:00Z"), **base)]
    for o in others:
        assert o.channels is not a.channels
        assert series(o, "spread-standardized") != series(a, "spread-standardized") \
            or series(o, "pair-ratio") != series(a, "pair-ratio")


def test_a_new_bar_write_changes_the_fingerprint_and_the_tile():
    a = tile(["pair-ratio"], tile_id="2026-W47")
    _, src, mkt, q = COINS["long-usd"]
    bar_store.write_bars("long-usd", src, mkt, "1h", _rows("long-usd", src, mkt, q, "1h", [1.0], [2.0],
                                                           pd.Timestamp("2026-11-19T11:00Z")), now=NOW)
    b = tile(["pair-ratio"], tile_id="2026-W47")
    assert b is not a and series(b, "pair-ratio")[r_last := b.newest_close] != series(a, "pair-ratio")[r_last]


def test_tiles_of_one_tier_share_one_bar_read_and_agree_with_separate_reads(monkeypatch):
    calls: list[tuple] = []
    real = bar_store.read_usd_bars_many
    monkeypatch.setattr(bar_store, "read_usd_bars_many", lambda ids, tf, *a, **k: calls.append((tuple(ids), tf)) or real(ids, tf, *a, **k))
    tiles = [tile(["pair-ratio", "corr"], tile_id=t) for t in ("2026-W44", "2026-W45", "2026-W46")]
    assert calls.count((("long-usd", "short-usd"), "1h")) == 1                # legs once, anchor bar from the same read
    tc.TILES.clear(); tc.BARS.clear()
    alone = tile(["pair-ratio", "corr"], tile_id="2026-W45")
    assert alone.channels == tiles[1].channels


def test_tile_cache_is_bounded_and_computes_once_per_key_under_50_threads():
    cache = tc.TileCache(max_entries=256)
    calls: dict[int, int] = {}
    lock = threading.Lock()
    barrier = threading.Barrier(50)

    def compute(k):
        with lock:
            calls[k] = calls.get(k, 0) + 1
        return object()
    results: dict[int, list] = {}

    def worker(i):
        k = i % 5
        barrier.wait()
        v = cache.get((k,), lambda: compute(k))
        with lock:
            results.setdefault(k, []).append(v)
    threads = [threading.Thread(target=worker, args=(i,)) for i in range(50)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    assert calls == {k: 1 for k in range(5)}
    assert all(len({id(v) for v in vs}) == 1 for vs in results.values())
    for k in range(300):
        cache.get(("bulk", k), object)
    assert len(cache) == 256


def test_z_hist_equals_the_histogram_of_daily_z_from_the_stored_daily_closes():
    """UI-32 (golden): the served `z_hist` is `z_histogram(daily_z(...))` over the legs' own 1d closes at the request's
    window, hedge and fit; only the tile that holds the newest close carries it."""
    newest = tile(["spread-standardized"], tile_id="2026-W47", z_l=20, hedge="ols", z_fit="prior")
    assert "z_hist" not in next(c for c in tile(["spread-standardized"]).channels).extra       # 2026-W46
    got = next(c for c in newest.channels).extra["z_hist"].model_dump()
    dcap = pd.Timestamp("2026-11-19T00:00", tz="UTC")
    a, b = (np.log(frame(cid, "1d")["close_usd"].reindex(
        pd.date_range(dcap - (tc.Z_HIST_DAYS + 21) * D, dcap - D, freq="1D")).to_numpy(dtype="float64"))
        for cid in ("long-usd", "short-usd"))
    want = tc.z_histogram(tc.daily_z(a, b, 20, "ols", "prior"))
    assert got == want and got["n"] > 150 and got["today_bin"] is not None
