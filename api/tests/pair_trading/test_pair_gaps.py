"""Ratio gap geometry (Phase 04 Step A5; P04-1, P04-2). 1h bars, anchor 00:00, ten bars (opening 00:00 .. 09:00).
Bar-open notation: "missing the bar opening 03:00" means no bar with `ts_open` 03:00. Gap notation: `{start, end}` =
[open of the first missing bar, close of the last missing bar). `times[0]` is the anchor, `times[i]` the close of
grid bar `i - 1`. Long leg (USD) bar i: open 100 + i, close 100.5 + i; short leg (USD): open 50 + i, close 50.5 + i."""
from __future__ import annotations

from datetime import datetime, timezone

import pytest

from api.analytics.pair_trading import screen
from api.tests.pair_trading.fixtures.bars.helpers import install
from api.tests.pair_trading.test_pair_golden import build, registry, write, write_fx

NOW = datetime(2026, 11, 19, 10, 30, tzinfo=timezone.utc)
N = 10


def bars(price: float, skip=()) -> dict[int, tuple[float, float]]:
    return {i: (price + i, price + i + 0.5) for i in range(N) if i not in skip}


def at(h: int) -> str:
    return f"2026-11-19T{h:02d}:00:00Z"


@pytest.fixture(autouse=True)
def _setup(tmp_path, monkeypatch, isolated_cache):
    screen.clear_cache()
    install(tmp_path, monkeypatch, registry=registry())
    yield
    screen.clear_cache()


def ratio(long_skip=(), short_skip=()):
    write("long-usd", bars(100, long_skip))
    write("short-usd", bars(50, short_skip))
    return build("LGD", "SHD", now=NOW).ratio


def test_gap_runs_inner_leading_trailing_touching():
    full = ratio()
    assert full.gaps == [] and len(full.times) == N + 1
    assert full.times == [at(h) for h in range(N + 1)]             # constant one-hour spacing


def test_inner_gap_keeps_neighbours_and_times():
    r = ratio(long_skip={3, 4})
    assert [(g.start, g.end) for g in r.gaps] == [(at(3), at(5))]
    assert r.values[4] is None and r.values[5] is None             # close points 04:00 and 05:00
    assert r.values[3] == pytest.approx(102.5 / 52.5)              # bar opening 02:00 = 41/21
    assert r.values[6] == pytest.approx(105.5 / 55.5)              # bar opening 05:00 = 211/111
    assert r.values[0] == pytest.approx(100 / 50)                  # R_0 from the anchor opens
    assert r.times == [at(h) for h in range(N + 1)]                # identical to the ungapped fixture's times
    assert sum(v is None for v in r.values) == 2


def test_same_bars_on_both_legs_is_one_gap():
    r = ratio(long_skip={3, 4}, short_skip={3, 4})
    assert [(g.start, g.end) for g in r.gaps] == [(at(3), at(5))]


def test_overlapping_runs_merge():
    # long missing the bars opening 03:00 and 04:00, short missing 04:00 and 05:00 -> one gap {03:00, 06:00}
    r = ratio(long_skip={3, 4}, short_skip={4, 5})
    assert [(g.start, g.end) for g in r.gaps] == [(at(3), at(6))]
    assert r.values[3] is not None and r.values[7] is not None
    assert all(r.values[i] is None for i in (4, 5, 6))


def test_touching_runs_merge():
    # long missing the bar opening 03:00, short missing the bar opening 04:00 -> one gap {03:00, 05:00}
    r = ratio(long_skip={3}, short_skip={4})
    assert [(g.start, g.end) for g in r.gaps] == [(at(3), at(5))]


def test_leading_gap_before_a_legs_first_bar():
    # long's first bar opens 02:00: bars 00:00 and 01:00 missing -> gap {00:00, 02:00}; no anchor value
    r = ratio(long_skip={0, 1})
    assert [(g.start, g.end) for g in r.gaps] == [(at(0), at(2))]
    assert r.values[0] is None and r.values[1] is None and r.values[2] is None
    assert r.values[3] == pytest.approx(102.5 / 52.5)


def test_trailing_gap_after_a_legs_newest_bar():
    # short's newest bar opens 07:00: bars 08:00 and 09:00 missing -> gap {08:00, 10:00}
    r = ratio(short_skip={8, 9})
    assert [(g.start, g.end) for g in r.gaps] == [(at(8), at(10))]
    assert r.values[9] is None and r.values[10] is None and r.values[8] == pytest.approx(107.5 / 57.5)


def test_missing_conversion_bar_is_its_own_gap():
    # long USD missing 03:00, 04:00; short USDC with its USDC/USD bar opening 07:00 missing -> two gaps
    write("long-usd", bars(100, {3, 4}))
    write("short-usdc", bars(50))
    write_fx("usdc-usd", skip={7}, n=N)
    r = build("LGD", "SHC", now=NOW).ratio
    assert [(g.start, g.end) for g in r.gaps] == [(at(3), at(5)), (at(7), at(8))]
    assert r.values[8] is None and r.values[9] == pytest.approx(108.5 / 58.5)
