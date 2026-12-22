"""`GET /coverage` (PT-UI-2c1; D-P2c-2 to D-P2c-6; UI-18, P2c1-2 to P2c1-6).

Bars through the real writer on the seeded list; `stored`, `first_bar`, `last_bar` and `gap_count` equal the series
summaries (`bar_store.series_stats`) and `expected` equals the retention rule written out by hand for each interval.
"""
from __future__ import annotations

import json
from datetime import date, datetime, timedelta, timezone

import pandas as pd
import pytest
from fastapi.testclient import TestClient

from api.analytics.pair_trading import coverage, timeline_index
from api.analytics.pair_trading import supply as supply_analytics
from api.analytics.pair_trading.timeline_index import FAMILIES, KINDS
from api.data.pair_trading import bar_store, sources
from api.data.pair_trading import universe as universe_data
from api.main import app
from api.routers.pair_trading import timeline as timeline_router
from api.tests.pair_trading import timeline_v2_world as w
from api.tests.pair_trading.fixtures.bars.helpers import bars

client = TestClient(app)

NOW = datetime(2026, 11, 16, 23, 0, tzinfo=timezone.utc)          # the seeded stack's clock
SHIB = ("shiba-inu", "binance-usdm", "1000SHIBUSDT")


def _w(interval, start, n, **kw):
    cid, sid, market = SHIB
    bar_store.write_bars(cid, sid, market, interval, bars(start, n, interval, source_id=sid, market=market, **kw),
                         now=NOW)


@pytest.fixture
def store(seeded):
    _w("1m", NOW - timedelta(days=40), 3)                           # older than the 31-day retention
    _w("1m", NOW - timedelta(hours=1), 10, skip={4, 5})
    _w("15m", NOW - timedelta(hours=2), 4)                         # younger than its retention
    _w("1d", datetime(2026, 11, 10, tzinfo=timezone.utc), 3)


def _coins(now=NOW):
    return {c.symbol: c for c in coverage.bar_coverage(now)}


def _iso(t):
    return t.strftime("%Y-%m-%dT%H:%M:%SZ")


def test_intervals_equal_the_series_summaries(store):
    shib = _coins()["SHIB"]
    assert (shib.state, shib.source_id, shib.market) == ("ok", "binance-usdm", "1000SHIBUSDT")
    assert [iv.interval for iv in shib.intervals] == ["1m", "15m", "1h", "1d"]
    for iv in shib.intervals:
        assert iv.source_id == "binance-usdm"
        st = bar_store.series_stats(*SHIB, iv.interval)
        if st is None:
            assert iv.state == "not-collected-yet" and iv.interval == "1h"
            assert (iv.stored, iv.expected, iv.first_bar, iv.last_bar, iv.gap_count) == (None,) * 5
            continue
        assert (iv.first_bar, iv.last_bar, iv.gap_count) == (_iso(st[0]), _iso(st[1]), st[2])
    one = shib.intervals[0]
    assert one.stored == 8 and one.gap_count == 2   # 3 bars before the 31-day window are not counted (19-12-26), 8 in it; a hole between the chunks, one inside


def test_intervals_expected_by_the_retention_rule(store):
    ivs = {iv.interval: iv for iv in _coins()["SHIB"].intervals}
    last_1m = NOW - timedelta(hours=1) + timedelta(minutes=9)
    assert ivs["1m"].retention_days == 31
    assert ivs["1m"].expected == int((last_1m - (NOW - timedelta(days=31))).total_seconds() // 60) + 1  # 44,590
    assert ivs["1m"].expected == 44_590
    assert (ivs["15m"].stored, ivs["15m"].expected, ivs["15m"].retention_days) == (4, 4, 90)
    assert (ivs["1h"].retention_days, ivs["1d"].retention_days) == (730, None)
    assert (ivs["1d"].stored, ivs["1d"].expected) == (3, 3)           # 1d: from the first bar, no limit


def test_intervals_expected_off_grid_cutoff():
    first = datetime(2026, 1, 1, tzinfo=timezone.utc)
    now = datetime(2026, 11, 16, 23, 7, 30, tzinfo=timezone.utc)   # now - 31 d lands mid-minute
    last = pd.Timestamp("2026-11-16T23:05:00Z")
    lo = pd.Timestamp("2026-10-16T23:08:00Z")                       # the first whole minute at or after the cutoff
    assert coverage.expected_bars(pd.Timestamp(first), last, now, "1m") == (last - lo) // pd.Timedelta("1min") + 1


def test_intervals_coins_without_bars_name_their_state(store, tmp_path, monkeypatch):
    coins = _coins()
    order = [c.symbol for c in universe_data.load(NOW.date()).coins]
    assert list(coins) == order                                     # universe order
    assert coins["SKY"].state == "not-collected-yet" and coins["SKY"].source_id == "binance-spot"
    assert all(iv.state == "not-collected-yet" and iv.stored is None for iv in coins["SKY"].intervals)
    assert (coins["PEPE"].state, coins["PEPE"].intervals, coins["PEPE"].source_id) == ("no-market-data-source", [], None)
    ident = json.loads((tmp_path / "identity-seeded.json").read_text())
    ident["coins"]["sky"]["markets"][0]["status"] = "unverified"
    p = tmp_path / "identity-unverified.json"
    p.write_text(json.dumps(ident))
    monkeypatch.setenv("PAIR_TRADING_IDENTITY_PATH", str(p))
    assert _coins()["SKY"].state == "identity-unverified"


# --- step 2: supply and governance per coin (D-P2c-3, P2c1-4) -----------------------------------------------------

def _rows(now=NOW):
    rows, _ = coverage.coin_rows(now, coverage.bar_coverage(now))
    return {c.symbol: c for c in rows}


def test_supply_equals_supply_coverage_per_coin(seeded, tmp_path, monkeypatch):
    w.setup(monkeypatch)
    w.spaces(tmp_path, monkeypatch, {})
    w.curated_day(date(2026, 11, 10), {"pepe": [w.unlock_ev("a", "2026-12-20", checked="2026-11-05")]},
                  extra={"shiba-inu": None})                       # effective: checked and approved before the day
    coins = _rows()
    symbols = {c.coin_id: c.symbol for c in universe_data.load(NOW.date()).coins if c.coin_id}
    served = {r.coin_id: r for r in supply_analytics.coverage(NOW, symbols).coins}
    assert set(served) == {"pepe", "shiba-inu"}
    for c in coins.values():
        if c.coin_id in served:
            assert c.supply is not None and c.supply.source_id == supply_analytics.CURATED
            assert (c.supply.coverage, c.supply.curation) == (served[c.coin_id].coverage, served[c.coin_id].curation)
        else:
            assert c.supply is None                                  # not in the newest manifest
    assert coins["PEPE"].supply.coverage.state == "has-schedule"
    assert coins["SHIB"].supply.curation.reason == "no-file"


def test_governance_follows_the_space_map(seeded, tmp_path, monkeypatch):
    w.spaces(tmp_path, monkeypatch, {"pepe": [("pepe.eth", "verified")], "sky": [("sky.eth", "unverified")]})
    coins = _rows()
    assert coins["PEPE"].governance == "mapped"
    assert coins["SKY"].governance == "not-mapped"                  # an unverified row maps no space
    assert {c.governance for s, c in coins.items() if s != "PEPE"} == {"not-mapped"}


@pytest.mark.parametrize("body", ['{"status": "reviewed", "spaces": {"pepe": [{"space_id": ""}]}}', "{not json"])
def test_governance_map_unreadable_for_every_coin(seeded, tmp_path, monkeypatch, body):
    p = w.spaces(tmp_path, monkeypatch, {})
    p.write_text(body)
    assert {c.governance for c in _rows().values()} == {"map-unreadable"}


# --- step 3: headline families over the retention window (D-P2c-4, P2c1-5) ----------------------------------------

WNOW = w.utc(2026, 12, 10, 12)


@pytest.fixture
def world(seeded, tmp_path, monkeypatch):
    w.setup(monkeypatch)
    w.spaces(tmp_path, monkeypatch, {"pepe": [("pepe.eth", "verified")]})
    w.write_items([
        w.item("both", published="2026-12-01T09:30:00Z", first_seen="2026-12-01T09:35:00Z", scope="market-wide",
               event="other", coins=(("pepe", "PEPE"), ("shiba-inu", "SHIB"))),
        w.item("wide", published="2026-12-01T10:00:00Z", first_seen="2026-12-01T10:01:00Z", scope="market-wide",
               event="other"),
        w.item("pepe-l", published="2026-12-02T00:00:00Z", first_seen="2026-12-02T00:05:00Z",
               coins=(("pepe", "PEPE"),)),
        w.item("news1", lane="publisher", publisher="gdelt-crypto", published="2026-12-03T08:00:00Z",
               first_seen="2026-12-03T08:10:00Z", event=None, coins=(("pepe", "PEPE"),)),
        w.item("rel1", lane="protocol", publisher="github-releases", published="2026-12-04T08:00:00Z",
               first_seen="2026-12-04T08:10:00Z", event=None, coins=(("pepe", "PEPE"),)),
        w.item("vote1", lane="protocol", publisher="snapshot-governance", published="2026-12-02T08:00:00Z",
               first_seen="2026-12-02T08:05:00Z", event=None, coins=(("pepe", "pepe.eth"),), rule="source-tag",
               starts="2026-12-02T08:00:00Z", ends="2026-12-06T08:00:00Z", state="closed"),
    ], month="2026-12")
    w.write_items([w.item("old", published="2026-09-01T00:00:00Z", first_seen="2026-09-01T00:05:00Z",
                          coins=(("pepe", "PEPE"),))], month="2026-09")
    at = w.iso(WNOW - timedelta(hours=1))
    for sid in ("bybit-announcements", "bybit-instrument-changes", "gdelt-crypto"):
        sources.record_status(sid, ok=True, at=at)
    sources.record_status("github-releases", ok=False, at=at)
    sources.record_status("github-advisories", ok=False, at=at)
    m = w.manager(WNOW)
    timeline_index.reset_manager(m)
    return m


def hand_count(snap, lo, hi):
    """Each live, non-vote item overlapping [lo, hi] once, by its family (R3 written out)."""
    out = dict.fromkeys(coverage.screen_events.FAMILIES, 0)
    for q in range(snap.n):
        if not (snap.start_ms[q] <= hi and snap.end_ms[q] >= lo) or KINDS[snap.kind[q]] == "governance-vote":
            continue
        if snap.superseded_ms[q] != timeline_index.INT64_MAX or snap.tombstone[q]:
            continue
        fam = FAMILIES[snap.family[q]]
        if fam in out:
            out[fam] += 1
    return out


def test_families_count_each_item_once_and_match_the_hand_count(world):
    snap = world.current
    fams, rows, lo, hi = coverage.headline_families(snap, world.status, WNOW)
    assert lo == snap.retention_cutoff_ms and hi == w.ms("2026-12-10T12:00:00Z")
    by = {f.family: f for f in fams}
    hand = hand_count(snap, lo, hi)
    assert hand["exchange"] == 3 and hand["news"] == 1             # both, wide, pepe-l; `old` is before the cutoff
    for f in fams:
        assert f.count == (hand[f.family] if f.counted else None), f.family
    assert by["exchange"].count == 3 and by["news"].count == 1
    assert {r["source_id"] for r in rows} >= {"bybit-announcements", "gdelt-crypto", "github-releases"}


def test_families_without_a_usable_source_are_null_never_zero(world):
    fams, _, _, _ = coverage.headline_families(world.current, world.status, WNOW)
    by = {f.family: f for f in fams}
    assert (by["protocol"].counted, by["protocol"].count) == (False, None)    # rel1 exists, the lane failed
    assert by["protocol"].sources == ["github-releases", "github-advisories"]
    assert by["protocol"].states == ["source-unavailable", "source-unavailable"]
    assert (by["official"].count, by["service-status"].count) == (None, None)  # never collected


# --- step 4: the route (D-P2c-2, D-P2c-6; P2c1-3) ------------------------------------------------------------------

def _get():
    r = client.get("/api/pair-trading/coverage")
    assert r.status_code == 200, r.text
    return r.json()


def test_route_serves_coins_families_window_and_sources(world, monkeypatch):
    monkeypatch.setattr(timeline_router, "_now", lambda: WNOW)
    _w("1m", NOW - timedelta(hours=1), 10)
    body = _get()
    assert [c["symbol"] for c in body["coins"]] == [c.symbol for c in universe_data.load(WNOW.date()).coins]
    shib = next(c for c in body["coins"] if c["symbol"] == "SHIB")
    one = shib["intervals"][0]
    assert (one["interval"], one["source_id"], one["stored"], one["retention_days"]) == ("1m", "binance-usdm", 10, 31)
    assert one["expected"] == coverage.expected_bars(pd.Timestamp(one["first_bar"]), pd.Timestamp(one["last_bar"]),
                                                     WNOW, "1m")
    fams = {f["family"]: f for f in body["headline_families"]}
    assert (fams["exchange"]["count"], fams["protocol"]["count"]) == (3, None)
    assert body["window_from"] == timeline_index.iso_ms(w.ms("2026-12-10T12:00:00Z") - 90 * 86_400_000)
    assert body["window_to"] == "2026-12-10T12:00:00Z"
    ids = [s["source_id"] for s in body["sources"]]
    assert len(ids) == len(set(ids)) and {"binance-usdm", "curated-unlock-schedules", "gdelt-crypto"} <= set(ids)
    assert next(c for c in body["coins"] if c["symbol"] == "PEPE")["governance"] == "mapped"


def test_route_reads_no_bar_file(world, monkeypatch):
    monkeypatch.setattr(timeline_router, "_now", lambda: WNOW)
    _w("1m", NOW - timedelta(hours=1), 10)

    def boom(*_a, **_k):
        raise AssertionError("a bar file was read")
    for name in ("_read_files", "_scan_parts", "_connect", "read_bars", "read_usd_bars", "series_stats"):
        monkeypatch.setattr(bar_store, name, boom)
    monkeypatch.setattr(pd, "read_parquet", boom)
    shib = next(c for c in _get()["coins"] if c["symbol"] == "SHIB")
    assert shib["intervals"][0]["stored"] == 10


def test_stored_never_exceeds_expected_when_old_bars_are_still_stored(monkeypatch):
    """19-12-26: bars older than the retention window, stored until the next clean-up, printed 45,778 of 44,639."""
    step = 60
    cutoff = 1_000_020                                                     # on the grid
    parts = {"a": {"rows": 50, "first": cutoff - 50 * step, "last": cutoff - step},     # wholly before: no bar
             "b": {"rows": 30, "first": cutoff - 10 * step, "last": cutoff + 19 * step}}  # straddles: at most 20
    monkeypatch.setattr(coverage.bar_store, "_load_summary", lambda _d: parts)
    monkeypatch.setattr(coverage.bar_store, "series_dir", lambda *a: "x")
    rows, first, last, _ = coverage.summary_stats("c", "s", "m", "1m", cutoff=cutoff)
    assert rows == 20
    assert int(first.timestamp()) == cutoff - 50 * step                    # the oldest stored bar is still named
    now = datetime.fromtimestamp(cutoff, tz=timezone.utc) + coverage.bar_store.RETENTION["1m"]
    assert rows <= coverage.expected_bars(first, last, now, "1m")
