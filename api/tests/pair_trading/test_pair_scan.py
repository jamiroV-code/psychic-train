"""Pairs tab scan (PT-UI-3; UI spec 7.2; UI-21 to UI-24, UI-48): parity with the functions each column reuses,
`share_below` by its count definition, paging and sorting, the cache, the closed code and `asof`."""
from __future__ import annotations

import copy
import time
from datetime import datetime, timezone

import numpy as np
import pandas as pd
import pytest
from fastapi.testclient import TestClient
from hypothesis import given
from hypothesis import strategies as st

from api.analytics.pair_trading import co_movement as cm
from api.analytics.pair_trading import pair as pair_analytics
from api.analytics.pair_trading import pair_context, pair_scan, screen
from api.analytics.pair_trading import timeline_context as tc
from api.data.pair_trading import bar_store, sources
from api.data.pair_trading.universe import PairUniverse, UniverseRow
from api.data.supervisor_adapters import PAIR_TRADING_CLOSED_CODES
from api.main import app
from api.routers.pair_trading import screen as screen_router
from api.tests.pair_trading.fixtures.bars.helpers import REGISTRY, _m, install

client = TestClient(app)
URL = "/api/pair-trading/screen/pairs"
NOW = datetime(2026, 11, 18, 12, 30, tzinfo=timezone.utc)
UTC = "UTC"
DAY, HOUR = pd.Timedelta(days=1), pd.Timedelta(hours=1)
D_END = pd.Timestamp("2026-11-18", tz=UTC)              # close of the newest daily bar
H_END = pd.Timestamp("2026-11-18T12:00", tz=UTC)        # close of the newest hourly bar
N_D, N_H = 520, 130 * 24
COINS = {"aaa-fixture": ("AAA", "AAAUSD"), "bbb-fixture": ("BBB", "BBBUSD"), "ccc-fixture": ("CCC", "CCCUSD"),
         "new-fixture": ("NEW", "NEWUSD"), "gpx-fixture": ("GPX", "GPXUSD")}


def registry() -> dict:
    reg = copy.deepcopy(REGISTRY)
    reg["coins"] = {cid: {"symbol": s, "alt_ids": [], "lineage": [], "markets": [_m("binance-spot", m, "USD")]}
                    for cid, (s, m) in COINS.items()}
    return reg


def universe() -> PairUniverse:
    return PairUniverse(reason="snapshot", as_of="2026-11-16", memberships=None,
                        coins=[UniverseRow(symbol=s, coin_id=c, name=None, market_cap_rank=i + 1)
                               for i, (c, (s, _m_)) in enumerate(COINS.items())])


def _rows(cid: str, grid: pd.DatetimeIndex, closes: np.ndarray, keep) -> list[dict]:
    market = COINS[cid][1]
    out = []
    for i in keep:
        c = float(closes[i])
        o = float(closes[i - 1]) if i > 0 else c
        out.append({"ts_open": grid[i], "open": o, "high": max(o, c), "low": min(o, c), "close": c, "volume_base": 1.0,
                    "volume_quote": c, "trade_count": 1, "taker_buy_base": 0.5, "source_id": "binance-spot",
                    "market": market, "quote": "USD", "fetched_at": NOW})
    return out


def write_store(perturb_after: pd.Timestamp | None = None) -> None:
    rng = np.random.default_rng(5)
    dgrid = pd.date_range(D_END - N_D * DAY, D_END - DAY, freq="1D")
    hgrid = pd.date_range(H_END - N_H * HOUR, H_END - HOUR, freq="1h")
    fd, fh = rng.normal(0, 0.03, N_D), rng.normal(0, 0.006, N_H)
    loads = {"aaa-fixture": 1.0, "bbb-fixture": 0.7, "ccc-fixture": -0.4, "new-fixture": 0.9, "gpx-fixture": 0.5}
    for k, (cid, b) in enumerate(loads.items()):
        rd = b * fd + rng.normal(0, 0.02, N_D)
        rh = b * fh + rng.normal(0, 0.004, N_H)
        cd, ch = (10.0 + k) * np.exp(np.cumsum(rd)), (10.0 + k) * np.exp(np.cumsum(rh))
        if perturb_after is not None:                      # bars closing after `asof` changed, nothing else
            cd = np.where(dgrid + DAY > perturb_after, cd * 3.0, cd)
            ch = np.where(hgrid + HOUR > perturb_after, ch * 3.0, ch)
        keep_d, keep_h = range(N_D), range(N_H)
        if cid == "new-fixture":                           # listed 120 days ago: under 180 daily z values
            keep_d, keep_h = range(N_D - 120, N_D), range(N_H - 120 * 24, N_H)
        if cid == "gpx-fixture":                           # a 40-day hole in the hourly bars: below 80 % at 90 d
            keep_h = [i for i in range(N_H) if not N_H - 60 * 24 <= i < N_H - 20 * 24]
        bar_store.write_bars(cid, "binance-spot", COINS[cid][1], "1d", _rows(cid, dgrid, cd, keep_d), now=NOW)
        bar_store.write_bars(cid, "binance-spot", COINS[cid][1], "1h", _rows(cid, hgrid, ch, keep_h), now=NOW)


@pytest.fixture(autouse=True)
def _setup(tmp_path, monkeypatch, isolated_cache):
    screen.clear_cache()
    install(tmp_path, monkeypatch, registry=registry())
    monkeypatch.setattr(pair_scan.universe_data, "load", lambda _today: universe())
    monkeypatch.setattr(screen_router, "_now", lambda: NOW)
    yield
    screen.clear_cache()


SET = ("AAA", "BBB", "CCC", "NEW", "GPX")


def _scan(**kw) -> dict:
    q = pair_scan.ScanQuery(symbols=kw.pop("symbols", SET), **{k: kw.pop(k) for k in list(kw)
                                                                if k in ("tf", "z_l", "hedge", "z_fit", "asof")})
    resp = pair_scan.build_scan(q, kw.pop("sort", "pair"), kw.pop("direction", "asc"), kw.pop("page", 1), NOW,
                                universe=universe())
    return {(r.long, r.short): r for r in resp.rows} | {"_resp": resp}


def _series(cid: str, tf: str, start, end) -> bar_store.UsdBarSeries:
    return bar_store.read_usd_bars_many([cid], tf, start, end, now=NOW)[cid]


# --- UI-21: every column equals the function it reuses ----------------------------------------------------------------

@pytest.mark.parametrize("tf", ["1d", "4h"])
def test_corr_and_spread_vol_equal_phase_04_on_sampled_pairs(tf):
    write_store()
    got = _scan(tf=tf)
    step = pd.Timedelta(seconds=bar_store.STEP_S[tf])
    cap = (D_END if tf == "1d" else H_END.floor("4h"))
    bpd = cm.BARS_PER_DAY[tf]
    for a, b in (("AAA", "BBB"), ("BBB", "CCC")):
        ca, cb = (next(c for c, (s, _) in COINS.items() if s == x) for x in (a, b))
        sa, sb = (_series(c, tf, cap - 200 * DAY, cap) for c in (ca, cb))
        ra, rb, _ = cm.paired_log_returns(sa, sb)
        for days, cell in zip((20, 60, 90), (got[(a, b)].corr_20d, got[(a, b)].corr_60d, got[(a, b)].corr_90d)):
            exp = days * bpd
            x, y = cm._slice(ra, cap, exp, step), cm._slice(rb, cap, exp, step)
            stt = cm.co_movement_stats(x.to_numpy(), y.to_numpy(), bpd)
            assert (cell.bars_used, cell.bars_expected) == (len(x), exp)
            assert cell.r == pytest.approx(stt.r, abs=1e-12) and cell.low == pytest.approx(stt.low, abs=1e-12)
        exp = 30 * bpd
        x, y = cm._slice(ra, cap, exp, step), cm._slice(rb, cap, exp, step)
        assert got[(a, b)].spread_vol_per_day.value == pytest.approx(
            pair_context.spread_vol(x.to_numpy(), y.to_numpy(), bpd), abs=1e-15)
        assert got[(a, b)].corr_change_20d_vs_90d.value == pytest.approx(
            got[(a, b)].corr_20d.r - got[(a, b)].corr_90d.r, abs=1e-15)


@pytest.mark.parametrize("hedge,z_fit,z_l", [("unit", "same", 60), ("ols", "prior", 20), ("ols", "same", 90)])
def test_z_beta_and_daily_share_equal_the_timetable_function_over_the_whole_series(hedge, z_fit, z_l):
    write_store()
    got = _scan(tf="4h", hedge=hedge, z_fit=z_fit, z_l=z_l)
    step = pd.Timedelta(hours=4)
    cap = H_END.floor("4h")
    grid = pd.date_range(H_END - N_H * HOUR, cap - step, freq=step)
    dgrid = pd.date_range(D_END - N_D * DAY, D_END - DAY, freq="1D")

    def logs(cid, tf, g, end):
        s = tc._on_grid(_series(cid, tf, g[0], end), g, sources.load())
        with np.errstate(divide="ignore", invalid="ignore"):
            return np.log(s.close)
    for a, b in (("AAA", "BBB"), ("CCC", "AAA"), ("AAA", "NEW")):
        ca, cb = (next(c for c, (s, _) in COINS.items() if s == x) for x in (a, b))
        row = got.get((a, b)) or got[(b, a)]
        la, lb = (logs(c, "4h", grid, cap) for c in ((ca, cb) if (a, b) in got else (cb, ca)))
        z, beta, _v, code = tc.rolling_spread(la, lb, z_l * 6, hedge, z_fit)
        if np.isfinite(z[-1]):
            assert row.spread_standardized.value == pytest.approx(z[-1], abs=1e-12)
            assert row.hedge_ratio.value == pytest.approx(beta[-1], abs=1e-12)
        else:
            assert row.spread_standardized.value is None and row.spread_standardized.code == code[-1]
        da, db = (logs(c, "1d", dgrid, D_END) for c in ((ca, cb) if (a, b) in got else (cb, ca)))
        zd, *_ = tc.rolling_spread(da, db, z_l, hedge, z_fit)
        tail = zd[-365:]
        ok = tail[np.isfinite(tail)]
        if len(ok) < 180:
            assert (row.share_below.value, row.share_below.code) == (None, "distribution_short_history")
        else:
            want = ((ok < tail[-1]).sum() + 0.5 * (ok == tail[-1]).sum()) / len(ok)
            assert row.share_below.value == pytest.approx(want, abs=1e-15)
            assert row.share_below.days_with_z == len(ok) and row.share_below.dist.n == len(ok)


def test_ratio_change_since_anchor_equals_phase_04_pair():
    write_store()
    got = _scan(tf="4h")
    for a, b in (("AAA", "BBB"), ("BBB", "CCC")):
        p = pair_analytics.build_pair(a, b, None, "4h", 0.5, 1000.0, NOW, universe=universe())
        assert got[(a, b)].ratio_change_since_anchor.value == pytest.approx(p.ratio_change.value, abs=1e-12)
        assert got[(a, b)].ratio_spark[0] == 1.0 and len(got[(a, b)].ratio_spark) <= pair_scan.SPARK_POINTS


# --- UI-22, UI-48: share_below by definition; the closed code; asof --------------------------------------------------

def test_share_below_counts_ties_half_and_needs_180_days():
    z = np.array([np.nan] * 10 + [0.0] * 90 + [1.0] * 90 + [2.0] * 9 + [1.0])
    share, code, n = pair_scan.share_below(z)
    assert (n, code) == (190, None) and share == pytest.approx((90 + 0.5 * 91) / 190)
    assert pair_scan.share_below(np.r_[np.full(186, np.nan), np.arange(179.0)]) == (None, "distribution_short_history",
                                                                                    179)
    assert pair_scan.share_below(np.r_[np.arange(200.0), np.nan], "window_coverage_below_80pct")[1] == \
        "window_coverage_below_80pct"


@given(st.lists(st.floats(-5, 5, allow_nan=False), min_size=180, max_size=365))
def test_share_below_is_the_count_definition(values):
    z = np.array(values)
    share, code, n = pair_scan.share_below(z)
    assert code is None and n == len(z)
    assert share == pytest.approx(((z < z[-1]).sum() + 0.5 * (z == z[-1]).sum()) / len(z))


def test_share_below_is_daily_at_both_tf_and_short_history_has_its_code():
    write_store()
    d, h = _scan(tf="1d"), _scan(tf="4h")
    assert d[("AAA", "BBB")].share_below == h[("AAA", "BBB")].share_below
    new = d[("AAA", "NEW")].share_below
    assert (new.value, new.code) == (None, "distribution_short_history") and new.days_with_z < 180
    assert d["_resp"].codes["distribution_short_history"] == "fewer than 180 days of z values in the past 365 days"
    assert "distribution_short_history" in PAIR_TRADING_CLOSED_CODES


def test_asof_reads_no_bar_closing_after_it(tmp_path):
    asof = pd.Timestamp("2026-10-01T10:00", tz=UTC)
    write_store()
    before = _scan(tf="4h", asof=asof)
    screen.clear_cache()
    write_store(perturb_after=asof)
    after = _scan(tf="4h", asof=asof)
    live = _scan(tf="4h")
    for key in (("AAA", "BBB"), ("CCC", "GPX")):
        assert before[key] == after[key]
    assert before["_resp"].newest_close == "2026-10-01T08:00:00Z"
    assert live[("AAA", "BBB")] != after[("AAA", "BBB")]


# --- UI-23, UI-24: paging, sorting, cache ------------------------------------------------------------------------------

@pytest.mark.parametrize("sort", pair_scan.SORTS)
def test_pages_union_is_the_set_for_every_sort_nulls_last(monkeypatch, sort):
    write_store()
    monkeypatch.setattr(pair_scan, "PAGE_SIZE", 3)
    for direction in ("asc", "desc"):
        seen = []
        first = client.get(URL, params={"set": ",".join(SET), "tf": "4h", "sort": sort, "dir": direction}).json()
        for page in range(1, first["pages"] + 1):
            b = client.get(URL, params={"set": ",".join(SET), "tf": "4h", "sort": sort, "dir": direction,
                                        "page": page}).json()
            seen += [(r["long"], r["short"]) for r in b["rows"]]
        assert len(seen) == len(set(seen)) == 10 == first["total"]
        assert "rank" not in str(first["rows"][0].keys())
        if sort != "pair":
            vals = [pair_scan._sort_value(pair_scan.PairScanRow.model_validate(r), sort) for r in
                    _all(sort, direction)]
            have = [v for v in vals if v is not None]
            assert vals[:len(have)] == have                  # every null after every value
            assert have == sorted(have, reverse=direction == "desc")


def _all(sort, direction):
    return client.get(URL, params={"set": ",".join(SET), "tf": "4h", "sort": sort, "dir": direction}).json()["rows"]


@pytest.mark.parametrize("params", [{"set": "AAA"}, {"set": "AAA,BBB", "tf": "1h"}, {"set": "AAA,BBB", "z_l": 30},
                                    {"set": "AAA,BBB", "sort": "rank"}, {"set": "AAA,BBB", "hedge": "x"},
                                    {"set": ",".join(f"C{i}" for i in range(31))}, {"set": "a b"}])
def test_bad_requests_are_422(params):
    assert client.get(URL, params=params).status_code == 422


def test_the_daily_part_is_computed_once_per_daily_bar(monkeypatch):
    write_store()
    calls = []
    real = pair_scan._share_all
    monkeypatch.setattr(pair_scan, "_share_all", lambda *a: calls.append(1) or real(*a))
    _scan(tf="4h")
    _scan(tf="1d")                                       # another tf: the daily part is reused
    _scan(tf="4h", sort="share_below")
    assert len(calls) == 1
    r = client.get(URL, params={"set": ",".join(SET), "tf": "4h"})
    assert "compute" in r.headers.get("server-timing", "")


def test_timing_is_recorded(capsys):
    """UI-24 record (not a gate here): cold and warm times of this fixture's scan; the 435-pair figures are measured
    on the seeded stack and written in the Bundle B report."""
    write_store()
    t0 = time.perf_counter()
    _scan(tf="4h")
    cold = time.perf_counter() - t0
    t0 = time.perf_counter()
    _scan(tf="4h", page=1)
    warm = time.perf_counter() - t0
    assert warm < cold
