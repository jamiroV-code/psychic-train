"""`timeline_select.coin_family_counts` and `next_unlocks` (PT-UI-2b1 step 4; D-P2b-6; UI spec 7.1 group 4) on
hand-built snapshots: tag membership, market-wide rows with and without coin tags, `asof` versions, tombstones,
superseded rows, a window that starts at a cutoff; for unlocks open month and quarter spans, one dated today, ties by
`id_ord`, one known only after `asof`."""
from __future__ import annotations

import math

import numpy as np

from api.analytics.pair_trading import timeline_index as ti
from api.analytics.pair_trading import timeline_select as sel
from api.analytics.pair_trading import timeline_supply
from api.tests.pair_trading import timeline_v2_world as w

D = ti.DAY_MS
T0 = w.ms("2026-12-01T00:00:00Z")
FAMS = ("exchange", "official", "news", "protocol", "service-status")


def build(rows: list[dict]) -> ti.IndexSnapshot:
    """Rows: `id`, `start`, `known`; optional `end`, `kind`, `family`, `coin` (primary), `tags` (coin ids; default
    the primary), `prec`, `rev`, `tomb`."""
    ctx = ti.Context(coins={}, coin_list=[])
    b = ti._Rows()
    for r in rows:
        code = ctx.code(r.get("coin", "coin-a"))
        tags = tuple(ctx.code(t) for t in r.get("tags", ())) or (code,)
        b.add(id=r["id"], start=r["start"], end=r.get("end", r["start"]), known=r["known"], ann=None,
              kind=r.get("kind", "listing"), family=r.get("family", "exchange"), coin=code,
              prec=r.get("prec", "instant"), basis=0, revised=False, tokens=math.nan, rev_seq=r.get("rev", 0),
              tomb=r.get("tomb", False), tags=tags, amount=None, detail=(), frag=b"{}")
    arch, hist = timeline_supply.build([], {}, {}, None)
    cov = ti.CoverageInputs(lanes={}, spaces=None, sched={}, headlines_ok=True, governance_ok=True, supply_ok=True,
                            stale_after={})
    return ti.assemble([b.freeze("p0", (), ())], gen=1, now=w.utc(2026, 12, 20), ctx=ctx, states={},
                       universe=ti._EMPTY_VIEW, coverage=cov, supply_archive=arch, supply_hist=hist, recorded={},
                       fingerprints={})


def counts(snap, lo, hi, coins, asof=None):
    pos = sel.window(snap, lo, hi)
    pos = pos[sel.known_mask(snap, pos, asof)]
    return sel.coin_family_counts(snap, pos, coins, FAMS)


HEADLINES = [
    dict(id="a1", start=T0 + 1 * D, known=T0 + 1 * D, coin="pepe"),
    dict(id="a2", start=T0 + 2 * D, known=T0 + 2 * D, coin="pepe", family="news", kind="news"),
    dict(id="multi", start=T0 + 3 * D, known=T0 + 3 * D, coin="market-wide:bybit", kind="market-wide",
         tags=("pepe", "shiba-inu")),
    dict(id="wide", start=T0 + 3 * D, known=T0 + 3 * D, coin="market-wide:bybit", kind="market-wide"),
    dict(id="dup", start=T0 + 4 * D, known=T0 + 4 * D, coin="shiba-inu", tags=("shiba-inu", "shiba-inu")),
    dict(id="inc", start=T0 + 5 * D, known=T0 + 5 * D, end=T0 + 6 * D, coin="shiba-inu", family="service-status",
         kind="service-incident"),
    dict(id="rev", start=T0 + 6 * D, known=T0 + 6 * D, coin="pepe", family="official", kind="official-notice"),
    dict(id="rev", start=T0 + 7 * D, known=T0 + 8 * D, coin="pepe", family="official", kind="official-notice", rev=1),
    dict(id="gone", start=T0 + 2 * D, known=T0 + 2 * D, coin="pepe", family="protocol", kind="protocol-release"),
    dict(id="gone", start=T0 + 2 * D, known=T0 + 9 * D, coin="pepe", family="protocol", kind="protocol-release",
         rev=1, tomb=True),
    dict(id="sup", start=T0 + 2 * D, known=T0, coin="pepe", family="supply", kind="unlock", prec="day"),
]


def test_counts_follow_tags_once_per_row_and_never_market_wide_without_tags():
    snap = build(HEADLINES)
    got = counts(snap, T0, T0 + 30 * D, ["pepe", "shiba-inu", "mantle"])
    assert got.dtype == np.int64 and got.shape == (3, len(FAMS))
    pepe, shib, mnt = (dict(zip(FAMS, r.tolist())) for r in got)
    assert pepe == {"exchange": 2, "official": 1, "news": 1, "protocol": 0, "service-status": 0}   # a1, multi; rev v2
    assert shib == {"exchange": 2, "official": 0, "news": 0, "protocol": 0, "service-status": 1}   # multi, dup once
    assert mnt == dict.fromkeys(FAMS, 0)
    assert got.sum() == 7                      # `wide` (no coin tag) and the supply row count for nobody


def test_asof_keeps_the_version_known_then_and_drops_later_tombstones():
    snap = build(HEADLINES)
    pepe = dict(zip(FAMS, counts(snap, T0, T0 + 30 * D, ["pepe"], asof=T0 + 7 * D)[0].tolist()))
    assert pepe["protocol"] == 1                # tombstoned only on day 9
    assert pepe["official"] == 1                # version 0 (version 1 known on day 8)
    early = dict(zip(FAMS, counts(snap, T0, T0 + 30 * D, ["pepe"], asof=T0 + 1 * D)[0].tolist()))
    assert early == {"exchange": 1, "official": 0, "news": 0, "protocol": 0, "service-status": 0}


def test_superseded_version_counts_where_it_now_sits():
    snap = build(HEADLINES)
    assert dict(zip(FAMS, counts(snap, T0 + 6 * D, T0 + 6 * D + 1, ["pepe"])[0].tolist()))["official"] == 0
    assert dict(zip(FAMS, counts(snap, T0 + 7 * D, T0 + 7 * D, ["pepe"])[0].tolist()))["official"] == 1


def test_a_window_from_a_cutoff_counts_only_from_there_and_overlap_counts():
    snap = build(HEADLINES)
    shib = dict(zip(FAMS, counts(snap, T0 + 5 * D + 1, T0 + 30 * D, ["shiba-inu"])[0].tolist()))
    assert shib == {"exchange": 0, "official": 0, "news": 0, "protocol": 0, "service-status": 1}   # incident overlaps


def test_empty_inputs_give_zero_shaped_arrays():
    snap = build(HEADLINES)
    assert sel.coin_family_counts(snap, np.zeros(0, np.int64), ["pepe"], FAMS).shape == (1, 5)
    assert sel.coin_family_counts(snap, sel.window(snap, T0, T0 + 30 * D), [], FAMS).shape == (0, 5)


# --- next_unlocks -----------------------------------------------------------------------------------------------

def unlock(iid, start, *, coin="pepe", end=None, prec="day", known=T0, **kw):
    return dict(id=iid, start=start, end=end if end is not None else start, known=known, coin=coin, family="supply",
                kind="unlock", prec=prec, **kw)


AT = T0 + 10 * D + 13 * 3_600_000                # 11 Dec 13:00 UTC; day start 11 Dec 00:00


def ids(snap, got):
    return [None if p < 0 else snap.id[p] for p in got.tolist()]


def test_open_month_and_quarter_spans_and_today_count():
    snap = build([
        unlock("pepe:past", T0 + 9 * D),
        unlock("pepe:month", T0, end=T0 + 30 * D, prec="month"),                 # December, still open
        unlock("shib:quarter", T0 - 60 * D, end=T0 + 29 * D, prec="quarter", coin="shiba-inu"),
        unlock("mnt:today", T0 + 10 * D, coin="mantle"),
        unlock("mnt:later", T0 + 12 * D, coin="mantle"),
        unlock("pol:yesterday", T0 + 9 * D, coin="pol"),
    ])
    got = sel.next_unlocks(snap, ["pepe", "shiba-inu", "mantle", "pol", "sky"], AT, None)
    assert ids(snap, got) == ["pepe:month", "shib:quarter", "mnt:today", None, None]


def test_ties_on_start_go_by_id_order():
    snap = build([unlock("pepe:b", T0 + 20 * D), unlock("pepe:a", T0 + 20 * D), unlock("pepe:c", T0 + 21 * D)])
    assert ids(snap, sel.next_unlocks(snap, ["pepe"], AT, None)) == ["pepe:a"]


def test_asof_uses_the_version_known_then():
    snap = build([
        unlock("pepe:a", T0 + 20 * D, known=T0),
        unlock("pepe:a", T0 + 25 * D, known=T0 + 5 * D, rev=1),                  # moved later on day 5
        unlock("pepe:b", T0 + 22 * D, known=T0 + 8 * D),                         # known only after asof
        unlock("shib:x", T0 + 20 * D, coin="shiba-inu", known=T0),
        unlock("shib:x", T0 + 20 * D, coin="shiba-inu", known=T0 + 2 * D, rev=1, tomb=True),
    ])
    asof = T0 + 3 * D
    got = sel.next_unlocks(snap, ["pepe", "shiba-inu"], asof, asof)
    assert ids(snap, got) == ["pepe:a", None]
    assert snap.start_ms[got[0]] == T0 + 20 * D and snap.rev_seq[got[0]] == 0
    live = sel.next_unlocks(snap, ["pepe", "shiba-inu"], AT, None)
    assert ids(snap, live) == ["pepe:b", None] and snap.start_ms[live[0]] == T0 + 22 * D
