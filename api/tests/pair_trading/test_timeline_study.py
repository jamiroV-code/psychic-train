"""Event-aligned view (Timetable v2 Slice 6, frozen 5.4; TT-55 to TT-58, TT-74 to TT-76). Hand-built paths and
events with exact expected numbers; quartiles by numpy `linear` (type 7), worked by hand in the comments."""
from __future__ import annotations

import json
from collections import Counter
from datetime import datetime, timezone

import numpy as np
import pandas as pd
import pytest

from api.analytics.pair_trading import timeline_footprint as tf
from api.analytics.pair_trading import timeline_study as ts

H = tf.H_MS
FIRST = int(pd.Timestamp("2026-09-01T01:00Z").value // 1_000_000)
N = 90 * 24


def _ms(s: str) -> int:
    return int(pd.Timestamp(s).value // 1_000_000)


def _frame(newest=N - 1, retained=0) -> tf.Frame:
    return tf.Frame(first_close_ms=FIRST, n=N, newest_close_ms=FIRST + newest * H, retained_from_ms=FIRST + retained * H)


def _ref(i, start, *, known=None, ann=tf.INT64_MIN, prec="instant", unlock=False, coin="coin-a", rel="long"):
    return tf.EventRef(id=i, start_ms=start, known_ms=start if known is None else known, ann_ms=ann, prec=prec,
                       unlock=unlock, coin_id=coin, relation=rel)


# --- TT-55: statistics per offset -------------------------------------------------------------------------------------

def test_quartiles_n_and_missing_are_exact():
    nan = np.nan
    values = np.array([[1, 10, 1, nan], [2, 0, 2, nan], [3, -10, 3, nan], [4, 20, 4, nan], [5, 5, nan, nan],
                       [6, nan, nan, nan], [7, nan, nan, nan]], dtype=float)
    H_, G = tf.HORIZON, tf.NOT_COLLECTED
    codes = np.array([[None, None, None, H_], [None, None, None, H_], [None, None, None, H_], [None, None, None, H_],
                      [None, None, G, H_], [None, G, G, H_], [None, G, H_, H_]], dtype=object)
    s = ts.summarise(values, codes)
    assert s["n"] == [7, 5, 4, 0]
    # column 0: 1..7, positions 1.5, 3, 4.5 -> 2.5, 4, 5.5; column 1: -10, 0, 5, 10, 20 -> 0, 5, 10
    assert (s["q25"][0], s["median"][0], s["q75"][0]) == (2.5, 4.0, 5.5)
    assert (s["q25"][1], s["median"][1], s["q75"][1]) == (0.0, 5.0, 10.0)
    assert s["median"][2] is None and s["q25"][2] is None and s["q75"][3] is None      # n < 5
    assert s["missing"] == {"context_not_collected": [0, 2, 2, 0], "horizon_not_reached": [0, 0, 1, 7]}
    assert (s["quantile_method"], s["min_n"], s["below_min_reason"]) == ("linear", 5, "fewer_than_min_paths")


def test_three_paths_on_a_hand_built_series():
    x = 0.01 * np.arange(N)                                   # x at grid index i is 0.01 i
    t0 = FIRST + 500 * H
    v, c = ts.path(_frame(), x, t0, ts.offsets("24h_72h"))
    assert v[0] == pytest.approx(-0.24) and v[24] == 0.0 and v[-1] == pytest.approx(0.72)
    assert all(code is None for code in c)
    members = [ts.Member(_ref(f"e{k}", FIRST + (500 + 100 * k) * H), FIRST + (500 + 100 * k) * H, 1.0)
               for k in range(3)]
    series = {"a": tf.Hourly(np.exp(x), np.ones(N)), "b": tf.Hourly(np.ones(N), np.ones(N))}
    out = ts.study(members, Counter(), _frame(), series, subject="pair", legs=("a", "b"), preset="24h_72h",
                   align_by="effective_at", orient="long_minus_short", include_day=False, known_after=False)
    assert out["stats"]["n"] == [3] * 97 and set(out["stats"]["median"]) == {None}       # 3 paths: under 5
    assert out["paths"]["values"][2][24 + 10] == pytest.approx(0.10)
    assert out["cohort"]["overlapping_windows"] == 0          # 100 h apart, 96 h windows: none overlaps


# --- TT-57: never past the newest closed bar -----------------------------------------------------------------------

def test_no_value_after_the_newest_close():
    x = 0.01 * np.arange(N)
    t0 = FIRST + 1000 * H
    v, c = ts.path(_frame(newest=1010), x, t0, ts.offsets("24h_72h"))
    after = (t0 + ts.offsets("24h_72h") * H) > FIRST + 1010 * H
    assert np.isnan(v[after]).all() and set(c[after]) == {"horizon_not_reached"}
    assert np.isfinite(v[~after]).all()
    members = [ts.Member(_ref(f"e{k}", t0), t0, 1.0) for k in range(6)]
    series = {"a": tf.Hourly(np.exp(x), np.ones(N)), "b": tf.Hourly(np.ones(N), np.ones(N))}
    out = ts.study(members, Counter(), _frame(newest=1010), series, subject="pair", legs=("a", "b"),
                   preset="24h_72h", align_by="effective_at", orient="long_minus_short", include_day=False,
                   known_after=False)
    for j, off in enumerate(out["offsets_h"]):
        late = t0 + off * H > FIRST + 1010 * H
        assert (out["stats"]["median"][j] is None) == late and (out["stats"]["n"][j] == 0) == late
        assert all((row[j] is None) == late for row in out["paths"]["values"])


# --- TT-56, TT-74, TT-76: cohort exclusions by code ----------------------------------------------------------------

def test_exclusions_are_counted_by_code():
    t = _ms("2026-10-10T10:00Z")
    refs = [_ref("ok", t),
            _ref("late-seen", t, known=t + 3 * H),                                    # known after alignment
            _ref("month", t, prec="month"),
            _ref("day", _ms("2026-10-11T00:00Z"), prec="day", known=_ms("2026-10-01T00:00Z")),
            _ref("both", t, rel="both"), _ref("mkt", t, rel="market", coin=None), _ref("other", t, rel="none"),
            _ref("short", t + H, rel="short")]
    members, ex = ts.cohort(refs, subject="pair", preset="7d_14d", align_by="effective_at",
                            orient="event_leg_minus_other", include_day=False, known_after=False, legs=True)
    assert [m.ref.id for m in members] == ["ok", "short"]
    assert ex == Counter({"known_after_alignment": 1, "date_not_precise_enough": 1, "day_precision_in_hourly_view": 1,
                          "event_on_both_legs": 1, "event_market_wide": 1, "event_not_on_a_leg": 1})
    members, ex = ts.cohort(refs, subject="pair", preset="7d_14d", align_by="effective_at", orient="long_minus_short",
                            include_day=True, known_after=True, legs=True)
    assert len(members) == 7 and ex == Counter({"date_not_precise_enough": 1})
    _, ex = ts.cohort(refs, subject="pair", preset="7d_14d", align_by="announced_at", orient="long_minus_short",
                      include_day=False, known_after=False, legs=True)
    assert ex["instant_not_stated"] == 8                                             # none states an announcement
    _, ex = ts.cohort(refs, subject="pair", preset="7d_14d", align_by="effective_at", orient="long_minus_short",
                      include_day=False, known_after=False, legs=False)
    assert ex["legs_not_chosen"] == 7 and ex["date_not_precise_enough"] == 1


@pytest.mark.parametrize("preset,points,day_in", [("24h_72h", 97, False), ("7d_14d", 505, False),
                                                   ("14d_30d", 265, True)])
def test_presets_and_day_precision(preset, points, day_in):
    assert len(ts.offsets(preset)) == points
    day = [_ref("d", _ms("2026-10-11T00:00Z"), prec="day", known=_ms("2026-10-01T00:00Z"))]
    members, ex = ts.cohort(day, subject="pair", preset=preset, align_by="effective_at", orient="long_minus_short",
                            include_day=False, known_after=False, legs=True)
    assert (len(members) == 1) == day_in and (ex["day_precision_in_hourly_view"] == 1) != day_in
    members, _ = ts.cohort(day, subject="pair", preset=preset, align_by="effective_at", orient="long_minus_short",
                           include_day=True, known_after=False, legs=True)
    assert len(members) == 1
    assert ts.offsets("14d_30d")[1] - ts.offsets("14d_30d")[0] == 4 and ts.offsets("14d_30d")[-1] == 720


def test_overlap_counts_events_on_the_same_subject():
    t = _ms("2026-10-10T00:00Z")
    ms = [ts.Member(_ref(f"e{k}", t + k * 200 * H, coin=c), t + k * 200 * H, 1.0)
          for k, c in enumerate(["a", "a", "b", "a"])]
    assert ts.overlapping_windows(ms, "24h_72h", "coin") == 0               # 96 h windows, 200 h apart
    assert ts.overlapping_windows(ms, "7d_14d", "pair") == 4                # 504 h windows: each overlaps one
    assert ts.overlapping_windows(ms, "7d_14d", "coin") == 3                # coin a: 0, 200, 600 h (gaps <= 504 h);
    #                                                                          coin b alone
    assert ts.overlapping_windows(ms[:1] + ms[3:], "7d_14d", "coin") == 0   # a: 0 and 600 h, 600 > 504


# --- TT-75: orientation -----------------------------------------------------------------------------------------------

def test_short_leg_path_is_exactly_minus_its_long_minus_short_path():
    i = np.arange(N)
    a = tf.Hourly(np.exp(0.003 * i + 0.01 * np.sin(i / 7)), np.ones(N))
    b = tf.Hourly(np.exp(0.001 * i), np.ones(N))
    t0 = FIRST + 900 * H
    ref = [_ref("s", t0, rel="short")]
    kw = dict(subject="pair", preset="7d_14d", align_by="effective_at", include_day=False, known_after=False, legs=True)
    m1, _ = ts.cohort(ref, orient="long_minus_short", **kw)
    m2, _ = ts.cohort(ref, orient="event_leg_minus_other", **kw)
    s = {"a": a, "b": b}
    p1 = ts.study(m1, Counter(), _frame(), s, subject="pair", legs=("a", "b"), preset="7d_14d",
                  align_by="effective_at", orient="long_minus_short", include_day=False, known_after=False)
    p2 = ts.study(m2, Counter(), _frame(), s, subject="pair", legs=("a", "b"), preset="7d_14d",
                  align_by="effective_at", orient="event_leg_minus_other", include_day=False, known_after=False)
    assert p2["paths"]["values"][0] == [-v for v in p1["paths"]["values"][0]]


# --- TT-58: path thinning and payload size ----------------------------------------------------------------------------

@pytest.mark.parametrize("count,step,omitted", [(50, 1, False), (51, 4, False), (200, 4, False), (201, None, True)])
def test_paths_thin_and_omit(count, step, omitted):
    x = 0.001 * np.arange(N)
    s = {"a": tf.Hourly(np.exp(x), np.ones(N)), "b": tf.Hourly(np.ones(N), np.ones(N))}
    t0s = [FIRST + (800 + 3 * k) * H for k in range(count)]
    members = [ts.Member(_ref(f"e{k}", t), t, 1.0) for k, t in enumerate(t0s)]
    out = ts.study(members, Counter(), _frame(), s, subject="pair", legs=("a", "b"), preset="7d_14d",
                   align_by="effective_at", orient="long_minus_short", include_day=False, known_after=False)
    assert out["paths_omitted"] is omitted and out["paths_step_h"] == step
    if not omitted:
        assert len(out["paths"]["values"]) == count
        assert len(out["paths"]["values"][0]) == len(out["paths_offsets_h"]) == (505 if step == 1 else 127)
    assert len(out["stats"]["median"]) == 505


@pytest.mark.parametrize("preset", list(ts.PRESETS))
def test_payload_stays_under_one_megabyte(preset):
    x = 0.001 * np.arange(N) + 0.0001234567 * np.sin(np.arange(N))
    s = {"a": tf.Hourly(np.exp(x), np.ones(N)), "b": tf.Hourly(np.ones(N), np.ones(N))}
    for count in (50, 200):
        members = [ts.Member(_ref(f"event-id-{k:05d}", FIRST + (900 + k) * H), FIRST + (900 + k) * H, 1.0)
                   for k in range(count)]
        out = ts.study(members, Counter({"known_after_alignment": 3}), _frame(), s, subject="pair", legs=("a", "b"),
                       preset=preset, align_by="effective_at", orient="long_minus_short", include_day=False,
                       known_after=False)
        assert len(json.dumps(out).encode()) <= 1_000_000, (preset, count)


def _capped(monkeypatch, t0s, newest):
    """The members `build` hands to `study` when `cohort` returns members at `t0s`."""
    from api.analytics.pair_trading import timeline_context as tc
    members = [ts.Member(_ref(f"e{k}", t), t, 1.0) for k, t in enumerate(t0s)]
    monkeypatch.setattr(ts, "cohort", lambda refs, **kw: (list(members), Counter()))
    monkeypatch.setattr(ts.tf, "event_refs", lambda *a: [])
    monkeypatch.setattr(ts.tf, "limits", lambda now, asof: (newest, None))
    monkeypatch.setattr(tc, "_read", lambda *a: {})
    seen = {}
    monkeypatch.setattr(ts, "study", lambda m, *a, **kw: seen.setdefault("m", m) and {"cohort": {}})
    snap = type("S", (), {"coins": [], "start_ms": np.zeros(len(t0s))})()
    ts.build(snap, np.arange(len(t0s)), legs=None, subject="pair", preset="7d_14d", align_by="effective_at",
             orient="long_minus_short", include_day=False, known_after=False,
             now=datetime(2026, 12, 20, tzinfo=timezone.utc))
    return [m.t0_ms for m in seen["m"]]


def test_cohort_above_1000_takes_the_newest_1000(monkeypatch):
    newest = 10_000 * H
    t0s = [k * H for k in range(1500)]
    assert _capped(monkeypatch, t0s, newest) == t0s[500:]


# --- the route (frozen 7.2) ---------------------------------------------------------------------------------------------

from fastapi.testclient import TestClient  # noqa: E402

from api.main import app  # noqa: E402
from api.routers.pair_trading import timeline as router_mod  # noqa: E402
from api.tests.pair_trading import timeline_v2_world as w  # noqa: E402

client = TestClient(app)
URL = "/api/pair-trading/timeline/study"
RNOW = w.utc(2026, 12, 10, 12)


@pytest.fixture
def world(seeded, tmp_path, monkeypatch):
    monkeypatch.setattr(router_mod, "_now", lambda: RNOW)
    w.setup(monkeypatch)
    w.spaces(tmp_path, monkeypatch, {})
    items = [w.item(f"i{k}", published=f"2026-11-{1 + k:02d}T10:00:00Z", first_seen=f"2026-11-{1 + k:02d}T10:30:00Z",
                    coins=((("pepe", "PEPE"), ("shiba-inu", "SHIB"), ("mantle", "MNT"))[k % 3],))
             for k in range(9)]
    w.write_items(items, month="2026-11")


def test_route_shape_header_and_echo(world):
    r = client.get(URL, params={"start": "2026-11-01", "end": "2026-11-30", "long": "PEPE", "short": "SHIB",
                                "preset": "24h_72h", "orient": "event_leg_minus_other", "align_by": "known_at"})
    assert r.status_code == 200, r.text
    b = r.json()
    assert len(b["offsets_h"]) == 97 and b["offsets_h"][0] == -24 and b["offsets_h"][-1] == 72
    c = b["cohort"]
    assert (c["preset"], c["orient"], c["align_by"], c["subject"]) == ("24h_72h", "event_leg_minus_other",
                                                                       "known_at", "pair")
    assert c["n"] == 6 and c["excluded"] == {"event_not_on_a_leg": 3} and c["excluded_total"] == 3   # MNT x3
    assert len(b["stats"]["n"]) == 97 and b["stats"]["quantile_method"] == "linear"
    assert b["paths_omitted"] is False and len(b["paths"]["event_ids"]) == 6
    assert "slice;dur=" in r.headers["server-timing"]
    assert b["headlines_stored_from"] is None                             # 1 Nov is inside the 90 stored days
    early = client.get(URL, params={"start": "2026-09-01", "end": "2026-11-30", "long": "PEPE", "short": "SHIB"}).json()
    assert early["headlines_stored_from"] == "2026-09-11"                 # RNOW - 90 d, not the snapshot's build day


def test_route_studies_the_newest_events_above_the_cap(world, monkeypatch):
    monkeypatch.setattr(ts, "MAX_COHORT", 3)
    r = client.get(URL, params={"start": "2026-11-01", "end": "2026-11-30"})
    assert r.status_code == 200
    c = r.json()["cohort"]
    assert c["selected"] > 3 and c["n"] <= 3


def test_above_the_cap_members_with_a_closed_bar_come_first(monkeypatch):
    """20-12-26, live: the newest 1,000 events by start were scheduled ones; the study drew no path at all."""
    newest = _ms("2026-12-19T23:00Z")
    t0s = [newest - 100 * H, newest - 50 * H, newest + 50 * H, newest + 100 * H]
    monkeypatch.setattr(ts, "MAX_COHORT", 2)
    assert _capped(monkeypatch, t0s, newest) == t0s[:2]


@pytest.mark.parametrize("params", [{"preset": "30d"}, {"subject": "basket"}, {"align_by": "now"},
                                    {"orient": "up"}])
def test_route_rejects_unknown_values(world, params):
    assert client.get(URL, params=params).status_code == 422


@pytest.mark.parametrize("route", ["", "/ledger", "/study", "/export"])
def test_every_timeline_route_names_an_unknown_narrative(world, route):
    """23-12-26: `/study` did not catch it, so a link with a narrative that no longer exists got a 500."""
    r = client.get(f"/api/pair-trading/timeline{route}", params={"narr": "not-a-narrative"})
    assert r.status_code == 422 and r.json()["detail"] == "Unknown narrative id: not-a-narrative."


# --- Bundle D step 16: guards from the mutation run ------------------------------------------------------------------

def test_two_members_with_touching_windows_overlap_and_one_hour_more_does_not():
    t = _ms("2026-10-10T00:00Z")
    span = 96                                                            # 24h_72h: [-24 h, +72 h]
    touch = [ts.Member(_ref("a", t), t, 1.0), ts.Member(_ref("b", t + span * H), t + span * H, 1.0)]
    assert ts.overlapping_windows(touch, "24h_72h", "pair") == 2         # closed windows share their edge
    apart = [touch[0], ts.Member(_ref("b", t + (span + 1) * H), t + (span + 1) * H, 1.0)]
    assert ts.overlapping_windows(apart, "24h_72h", "pair") == 0


def test_drawn_paths_are_rounded_to_six_decimals_and_the_statistics_are_not():
    x = 0.0012345678 * np.arange(N)
    s = {"a": tf.Hourly(np.exp(x), np.ones(N)), "b": tf.Hourly(np.ones(N), np.ones(N))}
    t0s = [FIRST + (800 + 7 * k) * H for k in range(5)]
    members = [ts.Member(_ref(f"e{k}", t), t, 1.0) for k, t in enumerate(t0s)]
    out = ts.study(members, Counter(), _frame(), s, subject="pair", legs=("a", "b"), preset="24h_72h",
                   align_by="effective_at", orient="long_minus_short", include_day=False, known_after=False)
    j = 24 + 1                                                          # +1 h: 0.0012345678 exactly
    assert out["paths"]["values"][0][j] == 0.001235
    assert out["stats"]["median"][j] == pytest.approx(0.0012345678, abs=1e-15)


# --- mutation-run guards (Bundle D step 16, second pass) -------------------------------------------------------------

def test_paths_at_the_edges_of_the_grid():
    x = 0.01 * np.arange(N)
    offs = ts.offsets("24h_72h")
    v, c = ts.path(_frame(), x, FIRST + 24 * H, offs)                       # first offset lands on grid bar 0
    assert v[0] == pytest.approx(-0.24) and c[0] is None
    v, c = ts.path(_frame(), x, FIRST, offs)                                 # t0 on bar 0: before it nothing
    assert v[24] == 0.0 and v[25] == pytest.approx(0.01) and set(c[:24]) == {"bars_not_retained"}
    v, c = ts.path(_frame(), x, FIRST + (N - 72) * H, offs)                  # last offset one past the grid
    assert c[-1] == "horizon_not_reached" and v[-2] == pytest.approx(0.71)
    v, c = ts.path(_frame(), x, FIRST + N * H, offs)                         # t0 one past the grid
    assert np.isnan(v).all() and set(c) == {"horizon_not_reached"}
    v, c = ts.path(_frame(retained=500), x, FIRST + 524 * H, offs)          # first offset on the oldest close
    assert c[0] is None and v[0] == pytest.approx(-0.24)
    gap = x.copy()
    gap[600] = np.nan
    v, c = ts.path(_frame(newest=600), gap, FIRST + 600 * H, offs)          # no close at t0 == newest
    assert set(c[:25]) == {"context_not_collected"} and set(c[25:]) == {"horizon_not_reached"}


def test_an_empty_cohort_has_offsets_and_no_counts():
    s = {"a": tf.Hourly(np.ones(N), np.ones(N)), "b": tf.Hourly(np.ones(N), np.ones(N))}
    for legs in (("a", "b"), None):
        out = ts.study([], Counter({"legs_not_chosen": 3}), _frame(), s, subject="pair", legs=legs,
                       preset="24h_72h", align_by="effective_at", orient="long_minus_short", include_day=False,
                       known_after=False)
        assert out["stats"]["n"] == [0] * 97 and out["stats"]["missing"] == {}
        assert out["paths"]["values"] == [] and out["cohort"]["excluded_total"] == 3


def test_pair_paths_subtract_the_short_leg_and_need_both_priced():
    i = np.arange(N)
    a = tf.Hourly(np.exp(0.01 * i), np.ones(N))
    b = tf.Hourly(np.exp(0.004 * i + 0.003 * (i % 5)), np.ones(N))
    t0 = FIRST + 700 * H
    m = [ts.Member(_ref("e", t0), t0, 1.0)]
    kw = dict(subject="pair", legs=("a", "b"), preset="24h_72h", align_by="effective_at", orient="long_minus_short",
              include_day=False, known_after=False)
    out = ts.study(m, Counter(), _frame(), {"a": a, "b": b}, **kw)
    want = (0.01 * 724 - 0.004 * 724 - 0.003 * (724 % 5)) - (0.01 * 700 - 0.004 * 700 - 0.003 * (700 % 5))
    assert out["paths"]["values"][0][24 + 24] == pytest.approx(want, abs=1e-6)
    gone = tf.Hourly(np.full(N, np.nan), np.full(N, np.nan), priced=False)
    out = ts.study(m, Counter(), _frame(), {"a": a, "b": gone}, **kw)
    assert out["stats"]["missing"] == {"context_leg_unpriced": [1] * 97}


def test_build_refuses_an_unknown_preset_or_subject_alone():
    kw = dict(legs=None, align_by="effective_at", orient="long_minus_short", include_day=False, known_after=False,
              now=datetime(2026, 12, 1, tzinfo=timezone.utc))
    with pytest.raises(ValueError):
        ts.build(None, np.arange(0), subject="pair", preset="nope", **kw)
    with pytest.raises(ValueError):
        ts.build(None, np.arange(0), subject="nope", preset="7d_14d", **kw)


@pytest.mark.parametrize("count,kept", [(1000, 1000), (1001, 1000)])
def test_the_cohort_cap_is_inclusive(monkeypatch, count, kept):
    assert len(_capped(monkeypatch, [k * H for k in range(count)], 10_000 * H)) == kept


from api.tests.pair_trading.test_timeline_footprint import LNOW, _i, _snap, quad_log, store_legs  # noqa: E402


@pytest.fixture
def quad_legs(tmp_path, monkeypatch):
    store_legs(tmp_path, monkeypatch, quad_log)
    yield
    from api.analytics.pair_trading import timeline_context as tcx
    tcx.BARS.clear()
    tf.clear_cache()


@pytest.mark.parametrize("subject", ["coin", "pair"])
def test_build_reads_the_grid_each_path_needs(quad_legs, subject):
    snap = _snap()
    out = ts.build(snap, np.arange(snap.n), legs=("usd-coin-fixture", "usd-two-fixture") if subject == "pair" else None,
                   subject=subject, preset="24h_72h", align_by="effective_at", orient="long_minus_short",
                   include_day=False, known_after=True, now=LNOW)
    rows = dict(zip(out["paths"]["event_ids"], out["paths"]["values"]))
    lin = 0.0 if subject == "coin" else 0.0004
    i = _i("2026-11-01T06:00Z")
    assert rows["e-early"][0] == pytest.approx(1e-6 * ((i - 24) ** 2 - i ** 2) + lin * 24, abs=1e-6)
    assert rows["e-early"][48] == pytest.approx(1e-6 * ((i + 24) ** 2 - i ** 2) - lin * 24, abs=1e-6)
    j = _i("2026-11-28T12:00Z")
    assert rows["e-late"][-1] == pytest.approx(1e-6 * ((j + 72) ** 2 - j ** 2) - lin * 72, abs=1e-6)
