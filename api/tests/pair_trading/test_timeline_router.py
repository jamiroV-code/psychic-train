"""`GET /api/pair-trading/timeline` (Phase 07 step 6; E2, E5; REF 10 row 07; CR-P07-1; Timetable v2 Slices 1a and 1b):
snapshot reads only, one `TimelineResponseV2` shape."""
from __future__ import annotations

from datetime import datetime, timezone

import pytest
from fastapi.testclient import TestClient

from api.data.pair_trading import headline_store, sources
from api.main import app
from api.routers.pair_trading import timeline as router_mod

client = TestClient(app)
NOW = datetime(2026, 11, 16, 23, 0, tzinfo=timezone.utc)
AT = "2026-11-16T22:55:00Z"
URL = "/api/pair-trading/timeline"


def _item(iid, coins=(), scope="coin", event="listing"):
    return {"id": iid, "lane": "exchange-announcement", "publisher_id": "bybit-announcements",
            "publisher_label": "Bybit", "title": f"Notice {iid}", "url": f"https://x.example/{iid}",
            "published_at": "2026-11-15T10:00:00Z", "first_seen_at": AT,
            "coins": [{"coin_id": c, "symbol": s, "rule": "cashtag", "matched_text": f"${s}"} for c, s in coins],
            "story_id": iid, "other_source_count": 0, "is_roundup": False, "event_type": event, "scope": scope,
            "source_state": None, "scheduled_for": None, "starts_at": None, "ends_at": None}


@pytest.fixture
def store(seeded, monkeypatch):
    monkeypatch.setattr(router_mod, "_now", lambda: NOW)
    headline_store.append([_item("p1", [("pepe", "PEPE")]), _item("w1", scope="market-wide", event="other")])
    headline_store.record_run("bybit-announcements", "2026-11-01T00:00:00Z", ok=True)
    headline_store.record_run("bybit-announcements", AT, ok=True)
    sources.record_status("bybit-announcements", ok=True, at=AT)


def _walk(node, path="$"):
    if isinstance(node, dict):
        for k, v in node.items():
            yield from _walk(v, f"{path}.{k}")
    elif isinstance(node, list):
        for i, v in enumerate(node):
            yield from _walk(v, f"{path}[{i}]")
    else:
        yield path, node


def test_shape_default_range_sources_health_and_stub_parity(store):
    body = client.get(URL, params={"long": "PEPE", "short": "SHIB"}).json()
    assert body["generated_at"] == "2026-11-16T23:00:00Z" and body["sources"]
    assert body["range"] == {"start": "2026-08-18", "end": "2027-02-14", "default": True, "max_days": 731}
    assert body["kinds"] == ["unlock", "listing", "delisting", "governance-vote", "market-wide", "official-notice",
                             "news", "protocol-release", "security-advisory", "service-incident"]
    assert [(r["coin_id"], r["pinned"]) for r in body["rows"][:2]] == [("pepe", "long"), ("shiba-inu", "short")]
    st = body["stubs"]
    by = dict(zip(st["id"], zip(st["kind"], st["row"])))
    assert body["kind_codes"][str(by["p1"][0])] == "listing" and body["rows"][by["p1"][1]]["coin_id"] == "pepe"
    assert body["kind_codes"][str(by["w1"][0])] == "market-wide"
    assert [r["row_id"] for r in body["market_wide_rows"]] == ["market-wide:bybit-announcements"]
    assert sorted(st["id"]) == ["p1", "w1"] and len(st["id"]) == len(set(st["id"]))
    assert body["chart_health"]["state"] in ("current", "warning", "unavailable")
    assert {ln["lane"] for ln in body["lane_health"]} == {"headlines", "governance", "supply"}   # conditions: /conditions
    c = body["counts"]
    parts = (c["coins_shown"] + c["coins_with_schedule_nothing_in_range"] + c["coins_without_schedule_source"]
             + c["coins_schedule_source_unavailable"])
    assert parts == c["total"] - c["hidden_by_filter"]


def test_no_zero_or_blank_stands_for_a_missing_value(store):
    body = client.get(URL, params={"long": "PEPE", "short": "SHIB"}).json()
    for part in ("rows", "market_wide_rows", "lane_health"):
        for path, v in _walk(body[part]):
            assert v != "", path
            if path.endswith((".covered_from", ".covered_to")):
                assert v != 0, path


def test_kinds_filter_and_explicit_range(store):
    body = client.get(URL, params={"long": "PEPE", "short": "SHIB", "kinds": "unlock,governance-vote",
                                   "start": "2026-11-01", "end": "2026-11-30"}).json()
    assert body["kinds"] == ["unlock", "governance-vote"] and body["stubs"]["id"] == []
    assert body["range"] == {"start": "2026-11-01", "end": "2026-11-30", "default": False, "max_days": 731}


def test_scope_changes_rows_and_counts_server_side(store):
    """TT-37: `scope` narrows the rows, the stubs and the counts on the server; the counts still add up."""
    got = {sc: client.get(URL, params={"long": "PEPE", "short": "SHIB", "scope": sc}).json()
           for sc in ("all", "legs", "long", "short")}
    assert {sc: b["scope"] for sc, b in got.items()} == {sc: sc for sc in got}
    assert [r["coin_id"] for r in got["legs"]["rows"]] == ["pepe", "shiba-inu"]
    assert [r["coin_id"] for r in got["long"]["rows"]] == ["pepe"]
    assert [r["coin_id"] for r in got["short"]["rows"]] == ["shiba-inu"]
    assert "p1" in got["long"]["stubs"]["id"] and "p1" not in got["short"]["stubs"]["id"]
    assert got["all"]["counts"]["hidden_by_filter"] < got["legs"]["counts"]["hidden_by_filter"] \
        < got["long"]["counts"]["hidden_by_filter"]
    for b in got.values():
        c = b["counts"]
        assert (c["coins_shown"] + c["coins_with_schedule_nothing_in_range"] + c["coins_without_schedule_source"]
                + c["coins_schedule_source_unavailable"]) == c["total"] - c["hidden_by_filter"]


def test_missing_legs_are_allowed(store):
    body = client.get(URL).json()
    assert all(r["pinned"] is None for r in body["rows"])


@pytest.mark.parametrize("params,code", [
    ({"long": "PEPE"}, 422),
    ({"long": "PEPE", "short": "PEPE"}, 422),
    ({"long": "pepe", "short": "SHIB"}, 422),
    ({"long": "NOPE", "short": "SHIB"}, 404),
    ({"kinds": "unlock,rumour"}, 422),
    ({"start": "2026-11-01"}, 422),
    ({"start": "2026-13-01", "end": "2026-12-01"}, 422),
    ({"start": "2026-11-01", "end": "2026-11-01"}, 422),
    ({"start": "2026-11-02", "end": "2026-11-01"}, 422),
    ({"start": "2024-01-01", "end": "2026-11-01"}, 422),
    ({"narr": "not-a-narrative"}, 422),
])
def test_bad_requests(store, params, code):
    assert client.get(URL, params=params).status_code == code


# --- Timetable v2 Slice 1b (T1b-1, T1b-2): v1 has left the route ------------------------------------------------------

@pytest.mark.parametrize("v", [None, "1", "2"])
def test_the_route_serves_only_the_v2_shape_and_ignores_v(store, v):
    params = {"long": "PEPE", "short": "SHIB", **({"v": v} if v else {})}
    r = client.get(URL, params=params)
    assert r.status_code == 200
    assert r.content == client.get(URL, params={"long": "PEPE", "short": "SHIB"}).content
    TimelineResponseV2.model_validate_json(r.content)
    assert "agenda" not in r.json() and "conditions_context" not in r.json()


def test_openapi_names_the_v2_response(store):
    op = client.get("/openapi.json").json()["paths"]["/api/pair-trading/timeline"]["get"]
    ref = op["responses"]["200"]["content"]["application/json"]["schema"]["$ref"]
    assert ref.endswith("/TimelineResponseV2")
    assert "v" not in {p["name"] for p in op["parameters"]}


def _evidence_reference() -> FastAPI:
    """`/evidence` as it was before Slice 1b, verbatim in behaviour (the byte reference for T1b-2)."""
    ref = FastAPI()

    @ref.get("/e", response_model=EvidenceResponse)
    def e(long: str, short: str) -> EvidenceResponse:
        now = router_mod._now()
        pu = universe_data.load(now.date())
        long_id, short_id = router_mod._legs(pu, long, short)
        if long_id is None:
            return evidence_analytics.list_missing(long, short, now=now)
        return evidence_analytics.leg_evidence(long_id, short_id, now=now, universe=pu)
    return ref


def test_evidence_is_byte_identical_to_its_route_before_the_slice(store):
    params = {"long": "PEPE", "short": "SHIB"}
    new = client.get("/api/pair-trading/evidence", params=params)
    old = TestClient(_evidence_reference()).get("/e", params=params)
    assert new.status_code == old.status_code == 200
    assert new.content == old.content and new.headers["content-type"] == old.headers["content-type"]


# --- Timetable v2 Slice 1a (T1a-1, T1a-18, TT-4 router half, TT-6) -----------------------------------------------------

import asyncio  # noqa: E402
import json  # noqa: E402
import os  # noqa: E402
import sys  # noqa: E402
import threading  # noqa: E402
import time  # noqa: E402
from datetime import date  # noqa: E402

import httpx  # noqa: E402
from fastapi import FastAPI  # noqa: E402

from api.analytics.pair_trading import evidence as evidence_analytics  # noqa: E402
from api.analytics.pair_trading import timeline as timeline_analytics  # noqa: E402
from api.analytics.pair_trading import timeline_index, timeline_wire  # noqa: E402
from api.data.pair_trading import universe as universe_data  # noqa: E402
from api.models.pair_trading.timeline import EvidenceResponse, TimelineEventV2, TimelineResponseV2  # noqa: E402
from api.tests.pair_trading import timeline_v2_world as w  # noqa: E402

EVENTS = f"{URL}/events"
LEDGER = f"{URL}/ledger"


def _on_loop() -> bool:
    try:
        asyncio.get_running_loop()
        return True
    except RuntimeError:
        return False


def test_v2_handlers_do_no_io_and_still_carry_health(store, monkeypatch):
    for path, params in ((URL, {"v": 2}), (EVENTS, {"ids": "p1,w1"}), (LEDGER, {})):
        assert client.get(path, params=params).status_code == 200            # warm: snapshot 1 built
    real_open, real_stat, real_scandir = open, os.stat, os.scandir

    def guard(real):                    # every thread but the index writer: the loop and the payload workers
        def f(*a, **k):
            if threading.current_thread().name != "timeline-index":
                raise AssertionError(f"I/O in a snapshot handler: {real.__name__}{a[:1]}")
            return real(*a, **k)
        return f
    import builtins
    monkeypatch.setattr(builtins, "open", guard(real_open))
    monkeypatch.setattr(os, "stat", guard(real_stat))
    monkeypatch.setattr(os, "scandir", guard(real_scandir))
    v2 = client.get(URL, params={"v": 2, "long": "PEPE", "short": "SHIB", "asof": "2026-11-16T00:00:00Z"})
    ev = client.get(EVENTS, params={"ids": "p1,w1,nope"})
    led = client.get(LEDGER, params={"sort": "coin", "facets": "kind:listing"})
    monkeypatch.undo()
    assert (v2.status_code, ev.status_code, led.status_code) == (200, 200, 200)
    body = v2.json()
    assert body["chart_health"] and body["lane_health"] and body["sources"]
    assert [i["record"]["id"] for i in ev.json()["items"]] == ["p1", "w1"] and ev.json()["missing_ids"] == ["nope"]


def test_events_route_validates_ids_and_returns_v1_detail(store):
    assert client.get(EVENTS, params={"ids": ",".join(f"x{i}" for i in range(201))}).status_code == 422
    assert client.get(EVENTS, params={"ids": ",".join(f"x{i}" for i in range(200))}).status_code == 200
    assert client.get(EVENTS, params={"ids": "p1", "asof": "not-a-date"}).status_code == 422
    r = client.get(EVENTS, params={"ids": "p1,p1"})
    body = json.loads(r.content, parse_constant=lambda c: pytest.fail(c))
    (item,) = body["items"]
    TimelineEventV2.model_validate(item)
    pu = universe_data.load(NOW.date())
    start, end = timeline_analytics.default_range(NOW)
    v1 = timeline_analytics.compose(start, end, "pepe", "shiba-inu", [], None, now=NOW, universe=pu)
    v1_event = v1.rows[0].events[0].model_dump(mode="json")
    assert {k: item[k] for k in v1_event} == v1_event


def test_v2_shape_and_its_422_cases(store):
    r = client.get(URL, params={"v": 2, "long": "PEPE", "short": "SHIB"})
    body = TimelineResponseV2.model_validate_json(r.content)
    assert body.snapshot_gen >= 1 and body.index_as_of and "title" not in r.json()["stubs"]
    assert [x.row_id for x in body.rows[:2]] == ["pepe", "shiba-inu"]
    for params, code in (({"v": 2, "scope": "legs"}, 422), ({"v": 2, "asof": "x"}, 422),
                         ({"v": 2, "span_h": 2}, 422), ({"v": 2, "tf": "5m"}, 422), ({"v": 2, "long": "NOPE",
                                                                                      "short": "SHIB"}, 404),
                         ({"v": 2, "start": "2026-11-02", "end": "2026-11-01"}, 422),
                         ({"v": 2, "narr": "not-a-narrative"}, 422)):
        assert client.get(URL, params=params).status_code == code, params
    assert client.get(LEDGER, params={"start": "2026-11-02", "end": "2026-11-01"}).status_code == 422
    assert client.get(LEDGER, params={"facets": "rank:1"}).status_code == 422


# --- TT-6: ledger pages ----------------------------------------------------------------------------------------------

LNOW = w.utc(2026, 12, 10, 12)


@pytest.fixture
def many(seeded, tmp_path, monkeypatch):
    monkeypatch.setattr(router_mod, "_now", lambda: LNOW)
    w.setup(monkeypatch)
    w.spaces(tmp_path, monkeypatch, {})
    coins = (("pepe", "PEPE"), ("shiba-inu", "SHIB"), ("mantle", "MNT"))
    items = [w.item(f"i{k:03d}", published=f"2026-11-{1 + k % 28:02d}T{k % 24:02d}:00:00Z",
                    first_seen=f"2026-11-{1 + k % 28:02d}T{k % 24:02d}:30:00Z", coins=(coins[k % 3],),
                    event=("listing", "delisting")[k % 2]) for k in range(240)]
    items += [w.item(f"m{k}", published=f"2026-11-{1 + k:02d}T05:00:00Z", first_seen=f"2026-11-{1 + k:02d}T06:00:00Z",
                     scope="market-wide", event="other") for k in range(20)]
    w.write_items(items, month="2026-11")
    w.curated_day(date(2026, 11, 10), {"pepe": [w.unlock_ev("a", "2026-11-20"), w.unlock_ev("b", "2026-11-25")]})
    w.curated_day(date(2026, 11, 15), {"pepe": [w.unlock_ev("a", "2026-11-21")]})
    return timeline_index.manager()


@pytest.mark.parametrize("sort", ["date", "coin", "kind"])
@pytest.mark.parametrize("direction", ["asc", "desc"])
@pytest.mark.parametrize("facets", [None, "kind:listing", "coin:pepe,coin:mantle", "kind:unlock,basis:announced",
                                    "layer:headlines,known_after_event:false"])
@pytest.mark.parametrize("asof", [None, "2026-11-12T00:00:00Z"])
def test_ledger_pages_union_equals_the_window_id_set(many, sort, direction, facets, asof):
    q = {"start": "2026-11-01", "end": "2026-11-30", "asof": asof} if asof else {"start": "2026-11-01",
                                                                                "end": "2026-11-30"}
    stubs = client.get(URL, params={**q, "v": 2}).json()
    window = set(stubs["stubs"]["id"])
    ids, gens, page, pages = [], set(), 1, 1
    while page <= pages:
        body = client.get(LEDGER, params={**q, "sort": sort, "dir": direction, "page": page,
                                          **({"facets": facets} if facets else {})}).json()
        ids += body["ids"]
        gens.add(body["snapshot_gen"])
        pages = body["pages"]
        assert body["in_window"] == len(window) and len(body["ids"]) <= 100
        page += 1
    assert len(ids) == len(set(ids)) == body["total"]
    assert gens == {stubs["snapshot_gen"]}
    if facets is None:
        assert set(ids) == window and body["facet_counts"]["kind"]
    else:
        assert set(ids) <= window
        wanted = {}
        for part in facets.split(","):
            n, v = part.split(":")
            wanted.setdefault(n, set()).add(v)
        if set(wanted) <= {"kind", "coin"}:
            snap = many.current
            kept = {snap.id[k] for k in range(snap.n) if snap.id[k] in window and all(
                (timeline_index.KINDS[snap.kind[k]] if n == "kind" else snap.coins[snap.coin[k]]) in vs
                for n, vs in wanted.items())}
            assert set(ids) == kept
    if sort == "date" and direction == "asc" and facets is None:
        assert ids == stubs["stubs"]["id"]                                   # server date order, both routes


@pytest.mark.parametrize("facets", [None, "kind:listing", "coin:pepe,coin:mantle"])
@pytest.mark.parametrize("asof", [None, "2026-11-12T00:00:00Z"])
def test_ledger_id_set_is_independent_of_sort_and_page(many, facets, asof):
    """TT-73: every sort and direction pages through the same id set, each id once, with the same counts; only the
    order differs, and reversing the direction reverses the order."""
    q = {"start": "2026-11-01", "end": "2026-11-30", **({"asof": asof} if asof else {}),
         **({"facets": facets} if facets else {})}

    def walk(sort, direction):
        ids, page, pages, counts = [], 1, 1, set()
        while page <= pages:
            body = client.get(LEDGER, params={**q, "sort": sort, "dir": direction, "page": page}).json()
            ids += body["ids"]
            pages = body["pages"]
            counts.add((body["total"], body["in_window"], body["pages"]))
            page += 1
        assert len(counts) == 1 and len(ids) == len(set(ids))
        return ids, counts.pop()

    runs = {(s, d): walk(s, d) for s in ("date", "coin", "kind") for d in ("asc", "desc")}
    first_ids, first_counts = runs["date", "asc"]
    if facets is None and asof is None:
        assert len(first_ids) > 100                                          # the walk crosses a page boundary
    for (s, d), (ids, counts) in runs.items():
        assert set(ids) == set(first_ids) and counts == first_counts, (s, d)
    for s in ("date", "coin", "kind"):
        assert runs[s, "desc"][0] == runs[s, "asc"][0][::-1], s


@pytest.mark.parametrize("sort", ["pair.change_post_24h", "coin.change_pre_7d", "coin.unlock_days_of_adv"])
def test_ledger_footprint_sort_is_server_side_with_codes_and_no_rank(many, sort):
    """TT-48: a footprint column sorts in Python with `align_by` and `orient` echoed; the page carries each id's
    value or its code (missing last), never a rank number; the id set equals the date sort's."""
    q = {"start": "2026-11-01", "end": "2026-11-30", "long": "PEPE", "short": "SHIB"}
    body = client.get(LEDGER, params={**q, "sort": sort, "align_by": "known_at",
                                      "orient": "event_leg_minus_other"})
    assert body.status_code == 200, body.text
    b = body.json()
    assert (b["sort"], b["align_by"], b["orient"]) == (sort, "known_at", "event_leg_minus_other")
    assert len(b["sort_values"]) == len(b["ids"])
    vals = [v["value"] for v in b["sort_values"]]
    first_none = next((i for i, v in enumerate(vals) if v is None), len(vals))
    assert all(v is None for v in vals[first_none:])
    assert all(v["reason"] for v in b["sort_values"] if v["value"] is None)
    assert not any("rank" in k for k in b)
    every = []
    for page in range(1, b["pages"] + 1):
        every += client.get(LEDGER, params={**q, "sort": sort, "page": page}).json()["ids"]
    dates = []
    for page in range(1, b["pages"] + 1):
        dates += client.get(LEDGER, params={**q, "page": page}).json()["ids"]
    assert sorted(every) == sorted(dates)


def test_ledger_rejects_an_unknown_sort_column(many):
    assert client.get(LEDGER, params={"sort": "pair.score"}).status_code == 422
    assert client.get(LEDGER, params={"sort": "pair.change_post_30d"}).status_code == 422


def test_events_carry_a_footprint_only_with_both_legs(many):
    ids = "i000,i001,m0"
    plain = client.get(f"{URL}/events", params={"ids": ids}).json()
    assert all(it.get("footprint") is None for it in plain["items"])
    body = client.get(f"{URL}/events", params={"ids": ids, "long": "PEPE", "short": "SHIB",
                                               "align_by": "announced_at"}).json()
    fps = {it["record"]["id"]: it["footprint"] for it in body["items"]}
    assert set(fps) == {"i000", "i001", "m0"}
    for iid, fp in fps.items():
        assert fp["event_id"] == iid and fp["align_by"] == "announced_at" and fp["orient"] == "long_minus_short"
        for m in fp["pair"].values():
            assert (m["value"] is None) == (m["state"] == "missing") and (m["value"] is not None or m["reason"])
    assert fps["m0"]["coin"] is None                                     # market-wide: no coin subject


# --- T1a-18: CPU cap -----------------------------------------------------------------------------------------------

def test_loop_side_cpu_stays_within_10_ms_p95_on_the_20000_event_fixture(seeded, tmp_path, monkeypatch):
    """The work each handler does on the event loop: for `/timeline?v=2` and `/timeline/ledger` the parameters and the
    snapshot read (their payloads run on a worker thread, slice spec 4.10, and are recorded here), for
    `/timeline/events` the whole 200-id body."""
    now = w.utc(2026, 12, 12, 12)
    w.big_world(tmp_path, monkeypatch, now)
    m = w.manager(now)
    snap, status = m.current, m.status
    # Thread time; on Windows that clock ticks every 15.6 ms (whatever it reports), so there the wall time of the same
    # single-threaded body is used, an upper bound of its CPU time.
    clock = time.perf_counter_ns if sys.platform == "win32" else time.thread_time_ns

    def p95(fn, n=40):
        times = []
        for _ in range(n):
            t = clock()
            fn()
            times.append((clock() - t) / 1e6)
        times.sort()
        return round(times[len(times) // 2], 2), round(times[int(len(times) * 0.95) - 1], 2)
    out = {}
    for label, asof in (("live", None), ("asof", "2026-06-01T00:00:00Z")):
        view = lambda asof=asof: router_mod._view(snap, now, "2024-12-12", "2026-12-12", None, None, None,  # noqa
                                                  None, "all", asof, "1d", None)
        out[f"loop {label}"] = p95(view)
        p = view()
        out[f"worker payload {label}"] = p95(lambda p=p: timeline_wire.timeline_payload(snap, status, p, now))
    ids = list(snap.id_rows)[:200]
    out["events 200 ids"] = p95(lambda: timeline_wire.events_payload(snap, status, ids, None, None, now))
    print(f"\n[T1a-18] 731-day all-coins query, ms via {clock.__name__} (p50, p95): {out}")
    assert all(v[1] <= 10 for k, v in out.items() if not k.startswith("worker")), out
