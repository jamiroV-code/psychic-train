"""Pair states (Phase 04 Step A6; P04-11): each leg state reaches the figures with the leg named; a late-start leg
reads `anchor-not-covered`; ratio levels are still drawn without an anchor value; a gap at the newest bar dates the
figures by the last bar where both legs are priced. Bars are written with `write_bars` and read back."""
from __future__ import annotations

from datetime import timedelta

import pytest

from api.analytics.pair_trading import screen
from api.data.pair_trading import sources
from api.data.pair_trading.universe import PairUniverse
from api.tests.pair_trading.fixtures.bars.helpers import _m, install
from api.tests.pair_trading.test_pair_golden import (N_BARS, NOW, build, path, registry, universe, write,
                                                     write_fx)

LATE = _m("binance-spot", "LATUSD", "USD")
LATE["listing_start"] = {"date": "2026-11-19", "at": None, "basis": "venue-announcement"}
EXTRA = {
    "unv-leg": {"symbol": "UNV", "alt_ids": [], "lineage": [], "markets": [_m("binance-spot", "UNVUSD", "USD",
                                                                              status="unverified")]},
    "nomkt-leg": {"symbol": "NMK", "alt_ids": [], "lineage": [], "markets": []},
    "quiet-leg": {"symbol": "QTL", "alt_ids": [], "lineage": [], "markets": [_m("binance-spot", "QTLUSD", "USD")]},
    "late-leg": {"symbol": "LAT", "alt_ids": [], "lineage": [], "markets": [LATE]},
    "zec-leg": {"symbol": "ZCX", "alt_ids": [], "lineage": [], "markets": [_m("binance-spot", "ZCXUSD", "USD")]},
}
EXTRA_U = tuple((cid, v["symbol"]) for cid, v in EXTRA.items())


def pu() -> PairUniverse:
    return universe(EXTRA_U)


def iso(t) -> str:
    return t.strftime("%Y-%m-%dT%H:%M:%SZ")


@pytest.fixture(autouse=True)
def _setup(tmp_path, monkeypatch, isolated_cache):
    screen.clear_cache()
    install(tmp_path, monkeypatch, registry=registry(EXTRA))
    write("long-usd", path(100, 120))
    yield
    screen.clear_cache()


FIGURES = ("ratio_change", "fixed_amount_result_usd", "fixed_amount_result_fraction", "long_change", "short_change")


def _no_figures(r, state, *words):
    for f in FIGURES:
        v = getattr(r, f)
        assert v.value is None and v.state == state, (f, v)
        for w in words:
            assert w in v.reason, (f, v.reason)


@pytest.mark.parametrize("short,state", [("UNV", "identity-unverified"), ("NMK", "no-market-data-source"),
                                         ("QTL", "not-collected-yet")])
def test_states_name_the_leg_and_own_start_reads_not_covered(short, state):
    r = build("LGD", short, pu=pu())
    _no_figures(r, state, f"short leg {short}")
    assert r.legs.short.state == state and all(v is None for v in r.ratio.values)
    assert [(g.start, g.end) for g in r.ratio.gaps] == [(r.ratio.times[0], r.ratio.times[-1])]


def test_own_start_leg_reads_anchor_not_covered_and_levels_are_drawn():
    write("late-leg", {i: (10.0 + i, 10.5 + i) for i in range(3, N_BARS)}, coin=("LAT", "binance-spot", "LATUSD", "USD"))
    r = build("LAT", "LGD", pu=pu())
    _no_figures(r, "anchor-not-covered", "long leg LAT", "started after the anchor", "listed 2026-11-19")
    assert r.legs.long.baseline_state == "own_start"
    assert r.ratio.values[0] is None
    assert r.ratio.values[4] == pytest.approx(13.5 / (100 + 5 / 3 * 4))          # bar opening 03:00
    assert all(c is None for c in r.legs.long.changes)


def test_no_bar_at_the_anchor_names_the_first_bar():
    write("zec-leg", {i: (5.0, 5.0) for i in range(2, N_BARS)}, coin=("ZCX", "binance-spot", "ZCXUSD", "USD"))
    r = build("LGD", "ZCX", pu=pu())
    _no_figures(r, "anchor-not-covered", "short leg ZCX: no bar at the anchor; first collected bar 2026-11-19T02:00:00Z")
    assert r.ratio.values[0] is None and r.ratio.values[3] is not None


def test_conversion_unavailable_at_the_anchor():
    write("short-usdc", path(50, 45))
    write_fx("usdc-usd", skip={0})
    r = build("LGD", "SHC", pu=pu())
    _no_figures(r, "conversion-unavailable", "short leg SHC", "no conversion bar at the anchor")
    assert r.ratio.values[0] is None and r.ratio.values[1] is None and r.ratio.values[2] is not None


@pytest.mark.parametrize("status", ["stale", "unavailable"])
def test_stale_and_unavailable_carry_dated_values(status):
    write("short-usd", path(50, 45))
    sources.record_status("binance-spot", ok=True, at=iso(NOW - timedelta(minutes=600 if status == "stale" else 5)))
    if status == "unavailable":
        sources.record_status("binance-spot", ok=False, at=iso(NOW - timedelta(minutes=2)), reason="HTTP 500")
    r = build("LGD", "SHD", pu=pu())
    want = "stale" if status == "stale" else "source-unavailable"
    for f in FIGURES:
        v = getattr(r, f)
        assert v.state == want and v.value is not None and v.prov.observed_at == "2026-11-19T12:00:00Z"
        if want == "source-unavailable":
            assert v.unavailable_since
    assert "long leg LGD" in r.ratio_change.reason


def test_gap_at_the_newest_bar_uses_the_last_joined_bar():
    write("short-usd", {i: v for i, v in path(50, 45).items() if i < N_BARS - 2})
    r = build("LGD", "SHD", pu=pu())
    assert r.ratio_change.state == "ok" and r.ratio_change.prov.observed_at == "2026-11-19T10:00:00Z"
    assert r.long_change.value == pytest.approx((100 + 20 / 12 * 10) / 100 - 1)      # close of bar opening 09:00
    assert r.legs.long.last_at == "2026-11-19T10:00:00Z"
    assert [(g.start, g.end) for g in r.ratio.gaps] == [("2026-11-19T10:00:00Z", "2026-11-19T12:00:00Z")]
    assert r.ratio_change.prov.source_id == "binance-spot" and "LGDUSD" in r.ratio_change.prov.source_label \
        and "SHDUSD" in r.ratio_change.prov.source_label
    assert r.long_change.prov.observed_at == "2026-11-19T10:00:00Z"

