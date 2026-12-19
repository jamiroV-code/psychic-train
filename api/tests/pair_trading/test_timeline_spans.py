"""Multi-family spans (Timetable v2 Slice 6, frozen 5.5; TT-59): sliding windows of width 2H on hand-built events give
exact spans; H limited to 6-168 h; at least two distinct families; market-wide items count toward a coin row only
when asked."""
from __future__ import annotations

import numpy as np
import pytest

from api.analytics.pair_trading import timeline_select as sel
from api.analytics.pair_trading import timeline_wire as wire
from api.tests.pair_trading import timeline_v2_world as w

H = sel.H_MS
F = {f: i for i, f in enumerate(sel.SPAN_FAMILIES)}


def _spans(hours, fams, h=48):
    return sel.row_spans(np.array(hours, dtype=np.int64) * H, np.array([F[x] for x in fams]), h)


def test_two_families_within_2h_make_one_span():
    # 0 h exchange, 90 h news: 90 <= 96 -> one span [0, 1]
    assert _spans([0, 90], ["exchange", "news"]) == [(0, 1)]
    assert _spans([0, 97], ["exchange", "news"]) == []                     # 97 h > 2H
    assert _spans([0, 10, 20], ["news", "news", "news"]) == []             # one family is never a span


def test_overlapping_windows_merge_and_far_ones_stay_apart():
    hours = [0, 50, 100, 140, 400, 410, 900]
    fams = ["exchange", "exchange", "news", "supply", "official", "governance", "news"]
    # window from 0 reaches 96: {exchange} only, no; from 50 reaches 146: 50, 100, 140 -> 3 families;
    # from 100: 100, 140; from 400: 400, 410. 900 alone.
    assert _spans(hours, fams) == [(1, 3), (4, 5)]
    assert _spans(hours, fams, h=6) == [(4, 5)]                            # 2H = 12 h: only 400 and 410
    assert _spans(hours, fams, h=168) == [(0, 5)]                          # 336 h windows chain 0 to 410


def test_window_edge_is_inclusive():
    assert _spans([0, 96], ["exchange", "news"]) == [(0, 1)]


@pytest.mark.parametrize("h", [5, 169])
def test_h_outside_6_to_168_is_refused(h):
    with pytest.raises(ValueError, match="6 to 168"):
        _spans([0, 1], ["exchange", "news"], h=h)


def _snap():
    t = w.ms("2026-11-10T00:00:00Z")
    rows = [{"id": "a-ex", "start": t, "known": t, "coin": "coin-a", "kind": "listing"},
            {"id": "a-gov", "start": t + 20 * H, "known": t, "coin": "coin-a", "kind": "governance-vote"},
            {"id": "b-ex", "start": t, "known": t, "coin": "coin-b", "kind": "listing"},
            {"id": "mw-1", "start": t + 30 * H, "known": t, "coin": "market-wide:bybit-announcements",
             "kind": "market-wide"},
            {"id": "a-far", "start": t + 500 * H, "known": t, "coin": "coin-a", "kind": "listing"}]
    return w.snapshot(rows)


def test_rows_and_the_market_band():
    snap = _snap()
    pos = np.arange(snap.n)
    lut = wire._market_lut(snap)
    out, mask = sel.spans(snap, pos, h=48, market_lut=lut)
    assert [(s["row_id"], s["families"], sorted(s["event_ids"])) for s in out] == [
        ("coin-a", ["exchange", "governance"], ["a-ex", "a-gov"])]          # governance votes are their own family
    assert {snap.id[k] for k in pos[mask]} == {"a-ex", "a-gov"}
    out, mask = sel.spans(snap, pos, h=48, market_lut=lut, include_market=True)
    by = {s["row_id"]: s for s in out}
    assert sorted(by) == ["coin-a"]                       # coin-b with the market item: one family (exchange) only
    assert sorted(by["coin-a"]["event_ids"]) == ["a-ex", "a-gov", "mw-1"]
    assert {snap.id[k] for k in pos[mask]} == {"a-ex", "a-gov", "mw-1"}


def test_span_count_is_the_only_number():
    snap = _snap()
    out, _ = sel.spans(snap, np.arange(snap.n), h=48, market_lut=wire._market_lut(snap))
    assert set(out[0]) == {"row_id", "start", "end", "families", "event_ids"}
