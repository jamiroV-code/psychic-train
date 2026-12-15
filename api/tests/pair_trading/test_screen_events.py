"""`GET /screen/events` (PT-UI-2b1 step 5; D-P2b-5, D-P2b-6; UI-14, P2b1-4 to P2b1-6, P2b1-11).

A hand-built Timetable v2 world through the real writers and the real app: counts equal `window` + `known_mask` +
tag membership written out by hand; the retention cutoff in both cases; a family whose sources failed is `null`,
never 0; `next_unlock` equals `/timeline/events`' record for the same id, live and with `asof`; the 422 cases; no bar
or file read on the request.
"""
from __future__ import annotations

from datetime import date, timedelta

import numpy as np
import pytest
from fastapi.testclient import TestClient

from api.analytics.pair_trading import screen_events, timeline_index
from api.analytics.pair_trading.timeline_index import FAMILIES, KINDS
from api.data.pair_trading import sources
from api.main import app
from api.routers.pair_trading import timeline as timeline_router
from api.tests.pair_trading import timeline_v2_world as w

client = TestClient(app)
URL = "/api/pair-trading/screen/events"
NOW = w.utc(2026, 12, 10, 12)
FAMS = screen_events.FAMILIES
DAY = 86_400_000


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
        w.item("late", published="2026-12-08T10:00:00Z", first_seen="2026-12-08T10:01:00Z",
               coins=(("shiba-inu", "SHIB"),)),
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
    w.curated_day(date(2026, 11, 27), {"pepe": [w.unlock_ev("a", "2026-12-20", tokens="1000000"),
                                                w.unlock_ev("b", "2027-01-05", tokens="2000000")]})
    w.curated_day(date(2026, 12, 3), {"pepe": [w.unlock_ev("a", "2026-12-24", tokens="1500000"),
                                               w.unlock_ev("b", "2027-01-05", tokens="2000000"),
                                               w.unlock_ev("c", "2027-02-01", tokens="10")]})
    w.supply_day(date(2026, 11, 27), {"pepe": "400000000"})
    w.supply_day(date(2026, 12, 3), {"pepe": "500000000"})
    at = w.iso(NOW - timedelta(hours=1))
    for sid in ("bybit-announcements", "bybit-instrument-changes", "gdelt-crypto"):
        sources.record_status(sid, ok=True, at=at)
    sources.record_status("github-releases", ok=False, at=at)
    sources.record_status("github-advisories", ok=False, at=at)
    m = w.manager(NOW)
    timeline_index.reset_manager(m)
    monkeypatch.setattr(timeline_router, "_now", lambda: NOW)
    return m


def get(**params):
    r = client.get(URL, params=params)
    assert r.status_code == 200, r.text
    return r.json()


def by_coin(body):
    return {r["coin_id"]: r for r in body["rows"]}


def reference(snap, lo, hi, asof_ms, coin, families_counted):
    """UI-14 written out: overlap window, the version known at `asof`, no vote, tag membership."""
    code = snap.coins.index(coin)
    out = dict.fromkeys(FAMS, 0)
    for q in range(snap.n):
        if not (snap.start_ms[q] <= hi and snap.end_ms[q] >= lo) or KINDS[snap.kind[q]] == "governance-vote":
            continue
        if asof_ms is None:
            known = snap.superseded_ms[q] == timeline_index.INT64_MAX and not snap.tombstone[q]
        else:
            known = snap.known_ms[q] <= asof_ms < snap.superseded_ms[q] and not snap.tombstone[q]
        fam = FAMILIES[snap.family[q]]
        if known and fam in out and code in set(snap.tag_coin[snap.tag_ptr[q]:snap.tag_ptr[q + 1]].tolist()):
            out[fam] += 1
    return {f: (v if families_counted[f] else None) for f, v in out.items()}


def test_counts_equal_window_known_mask_and_tags(world):
    snap = world.current
    body = get(start="2026-11-20T00:00:00Z", end="2026-12-10T00:00:00Z")
    fam = {f["family"]: f for f in body["families"]}
    counted = {f: fam[f]["counted"] for f in FAMS}
    assert counted == {"exchange": True, "official": False, "news": True, "protocol": False,
                       "service-status": False}
    assert fam["protocol"]["sources"] == {"github-releases": "source-unavailable",
                                          "github-advisories": "source-unavailable"}
    lo, hi = w.ms("2026-11-20T00:00:00Z"), w.ms("2026-12-10T00:00:00Z")
    rows = by_coin(body)
    for cid in ("pepe", "shiba-inu"):
        assert rows[cid]["headlines"] == reference(snap, lo, hi, None, cid, counted), cid
    assert rows["pepe"]["headlines"] == {"exchange": 2, "official": None, "news": 1, "protocol": None,
                                         "service-status": None}       # both + pepe-l; the vote is not counted
    assert rows["shiba-inu"]["headlines"]["exchange"] == 2              # both + late
    assert body["counted_from"] is None and body["headlines_reason"] is None
    assert [r["coin_id"] for r in body["rows"]] == [c.coin_id for c in snap.universe.coins if c.coin_id]
    assert body["chart_health"]["state"] == "warning"


def test_asof_counts_the_versions_known_then(world):
    snap = world.current
    body = get(start="2026-11-20T00:00:00Z", end="2026-12-10T00:00:00Z", asof="2026-12-05T00:00:00Z")
    counted = {f["family"]: f["counted"] for f in body["families"]}
    lo, hi, a = w.ms("2026-11-20T00:00:00Z"), w.ms("2026-12-10T00:00:00Z"), w.ms("2026-12-05T00:00:00Z")
    rows = by_coin(body)
    assert rows["shiba-inu"]["headlines"] == reference(snap, lo, hi, a, "shiba-inu", counted)
    assert rows["shiba-inu"]["headlines"]["exchange"] == 1               # `late` was first seen on 12-08
    assert body["asof"] == "2026-12-05T00:00:00Z"


def test_a_window_starting_before_the_cutoff_counts_from_the_cutoff(world):
    snap = world.current
    cutoff = snap.retention_cutoff_ms
    assert cutoff == w.ms("2026-12-10T12:00:00Z") - 90 * DAY
    body = get(start="2026-08-01T00:00:00Z", end="2026-12-10T00:00:00Z")
    assert body["headlines_reason"] == "headlines_not_retained"
    assert body["counted_from"] == timeline_index.iso_ms(cutoff)
    counted = {f["family"]: f["counted"] for f in body["families"]}
    pepe = by_coin(body)["pepe"]["headlines"]
    assert pepe == reference(snap, cutoff, w.ms("2026-12-10T00:00:00Z"), None, "pepe", counted)
    assert pepe["exchange"] == 2                                         # `old` (09-01) is before the cutoff


def test_a_window_ending_at_or_before_the_cutoff_is_null_never_zero(world):
    cutoff = world.current.retention_cutoff_ms
    body = get(start="2026-08-01T00:00:00Z", end=timeline_index.iso_ms(cutoff))
    assert body["headlines_reason"] == "headlines_not_retained" and body["counted_from"] is None
    assert all(r["headlines"] is None for r in body["rows"])


def test_a_family_whose_sources_all_failed_is_null_in_every_row(world):
    body = get(start="2026-11-20T00:00:00Z", end="2026-12-10T00:00:00Z")
    assert all(r["headlines"]["protocol"] is None for r in body["rows"])          # rel1 exists, the lane failed
    assert all(r["headlines"]["official"] is None for r in body["rows"])          # never collected


def _event(ids, asof=None):
    params = {"ids": ",".join(ids)} | ({"asof": asof} if asof else {})
    return {i["record"]["id"]: i["record"] for i in client.get("/api/pair-trading/timeline/events",
                                                                params=params).json()["items"]}


@pytest.mark.parametrize("asof,want_id,want_start,size", [
    (None, "pepe:a", "2026-12-24", 0.3),                     # live: moved on 12-03, 1.5e6 / 5e8
    ("2026-12-01T00:00:00Z", "pepe:a", "2026-12-20", 0.25),  # as known on 12-01: 1e6 / 4e8 (11-27 day)
])
def test_next_unlock_equals_the_timeline_record(world, asof, want_id, want_start, size):
    body = get(start="2026-11-20T00:00:00Z", end="2026-12-10T00:00:00Z", **({"asof": asof} if asof else {}))
    nu = by_coin(body)["pepe"]["next_unlock"]
    rec = _event([nu["id"]], asof)[nu["id"]]
    assert nu["id"] == want_id and nu["start"] == rec["start"] == want_start
    assert nu["end"] == rec["end"] and nu["prec"] == rec["date_precision"]
    assert nu["size"] == rec["size"] and nu["size"]["value"] == pytest.approx(size)
    assert by_coin(body)["pepe"]["unlock_note"] is None


def test_unlock_notes_name_why_there_is_none(world):
    rows = by_coin(get(start="2026-11-20T00:00:00Z", end="2026-12-10T00:00:00Z"))
    assert rows["shiba-inu"]["next_unlock"] is None
    assert rows["shiba-inu"]["unlock_note"] == "no-unlock-schedule-in-source"


def test_unlock_note_when_the_schedule_has_nothing_ahead(seeded, tmp_path, monkeypatch):
    w.setup(monkeypatch)
    w.spaces(tmp_path, monkeypatch, {})
    w.curated_day(date(2026, 11, 27), {"pepe": [w.unlock_ev("a", "2026-11-20", tokens="1000000")]})
    w.supply_day(date(2026, 11, 27), {"pepe": "400000000"})
    timeline_index.reset_manager(w.manager(NOW))
    monkeypatch.setattr(timeline_router, "_now", lambda: NOW)
    rows = by_coin(get(start="2026-11-20T00:00:00Z", end="2026-12-10T00:00:00Z"))
    assert rows["pepe"]["next_unlock"] is None and rows["pepe"]["unlock_note"] == "schedule-has-no-upcoming-unlock"


@pytest.mark.parametrize("params", [
    {"start": "nope", "end": "2026-12-10"},
    {"start": "2026-12-10", "end": "2026-12-10"},
    {"start": "2026-12-11", "end": "2026-12-10"},
    {"start": "2024-12-08", "end": "2026-12-10"},             # 732 days
    {"start": "2026-11-01", "end": "2026-12-10", "asof": "yesterday"},
    {"end": "2026-12-10"},
])
def test_422(world, params):
    assert client.get(URL, params=params).status_code == 422


def test_731_days_pass(world):
    assert client.get(URL, params={"start": "2024-12-09", "end": "2026-12-10"}).status_code == 200


def test_no_bar_or_file_read_on_the_request(world, monkeypatch):
    from api.data import cache
    from api.data.pair_trading import bar_store, headline_store, supply_archive

    def boom(*_a, **_k):
        raise AssertionError("read on the request")
    for mod, names in ((bar_store, ("read_bars", "read_usd_bars", "read_usd_bars_many", "read_usd_markets_many")),
                       (cache, ("read_ohlcv",)), (headline_store, ("read",)), (supply_archive, ("read_day",)),
                       (sources, ("load",)), (timeline_index, ("read_bytes",))):
        for n in names:
            monkeypatch.setattr(mod, n, boom)
    body = get(start="2026-11-20T00:00:00Z", end="2026-12-10T00:00:00Z", asof="2026-12-05T00:00:00Z")
    assert by_coin(body)["pepe"]["next_unlock"]["id"] == "pepe:a"
    assert np.isfinite(by_coin(body)["pepe"]["next_unlock"]["size"]["value"])
