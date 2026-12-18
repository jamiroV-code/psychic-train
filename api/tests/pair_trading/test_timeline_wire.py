"""Timetable v2 Slice 1a wire layer (TT-4 detail half, T1a-10, T1a-11, T1a-16, T1a-17, T1a-20): event detail
from the store equals the v1 `compose` content field by field and is strict JSON; per-request projection changes only
the query-dependent columns; the `orjson` bytes decode equal to Pydantic's dump of the same model; `/timeline/events`
dedupes in order, names missing ids and honours `asof`; no banned encoder in the timeline modules."""
from __future__ import annotations

import json
import time
from datetime import date
from pathlib import Path

import numpy as np
import pytest
from pydantic import TypeAdapter

from api.analytics.pair_trading import timeline as v1
from api.analytics.pair_trading import timeline_wire as wire
from api.models.pair_trading.timeline import (EVENT_KINDS, LedgerPage, STUB_FLAGS, TimelineEvent,
                                              TimelineEventsResponse, TimelineEventV2, TimelineResponseV2)
from api.tests.pair_trading import timeline_v2_world as w

API = Path(__file__).resolve().parents[2]
QUERY_BITS = STUB_FLAGS["inside_bar"] | STUB_FLAGS["both_legs"] | STUB_FLAGS["in_span"]


def _strict(raw: bytes):
    return json.loads(raw, parse_constant=lambda c: pytest.fail(f"non-finite JSON constant {c}"))


def _params(**kw) -> wire.ViewParams:
    base = dict(start="2026-11-01", end="2027-06-30", default=False, long=None, short=None, narr=(),
                kinds=EVENT_KINDS)
    return wire.ViewParams(**{**base, **kw})


# --- TT-4: detail equals v1 compose on the Phase 07 seed world ---------------------------------------------------------

@pytest.fixture
def phase07(tmp_path, monkeypatch, isolated_cache):
    from api.data.pair_trading import headline_store
    now, pu, long, short = w.seed_phase07(tmp_path, monkeypatch)
    at = w.iso(now.replace(hour=8))
    headline_store.append([w.item("wide-seed", published=at, first_seen=at, scope="market-wide", event="other",
                                  coins=(("filecoin", "FIL"), ("polygon-ecosystem-token", "POL")))])
    yield now, pu, long, short, w.manager(now)
    w.clear_caches()


def test_event_detail_equals_v1_compose_field_by_field_and_is_strict_json(phase07):
    now, pu, long, short, m = phase07
    start, end = v1.default_range(now)
    ref = v1.compose(start, end, long, short, [], None, now=now, universe=pu)
    events = [e for r in ref.rows + ref.market_wide_rows for e in r.events]
    assert {e.record.kind for e in events} == set(EVENT_KINDS[:5])          # v1 compose: the Phase 07 kinds
    raw = wire.events_payload(m.current, m.status, [e.record.id for e in events], None, None, now)
    body = _strict(raw)
    TimelineEventsResponse.model_validate_json(raw)
    assert body["missing_ids"] == [] and len(body["items"]) == len(events)
    for e, item in zip(events, body["items"]):
        TimelineEvent.model_validate(item)
        TimelineEventV2.model_validate(item)
        want = e.model_dump(mode="json")
        assert {k: item[k] for k in want} == want, e.record.id


# --- T1a-20 and T1a-10 on a hand-built world with revisions ------------------------------------------------------------

NOW = w.utc(2026, 12, 10, 12)


@pytest.fixture
def world(seeded, tmp_path, monkeypatch):
    w.setup(monkeypatch)
    w.spaces(tmp_path, monkeypatch, {})
    w.write_items([
        w.item("both", published="2026-12-01T09:30:00Z", first_seen="2026-12-01T09:35:00Z", scope="market-wide",
               event="other", coins=(("pepe", "PEPE"), ("shiba-inu", "SHIB"))),
        w.item("pepe-l", published="2026-12-02T00:00:00Z", first_seen="2026-12-02T00:05:00Z",
               coins=(("pepe", "PEPE"),)),
        w.item("late", published="2026-12-08T10:00:00Z", first_seen="2026-12-08T10:01:00Z",
               coins=(("shiba-inu", "SHIB"),)),
    ], month="2026-12")
    w.curated_day(date(2026, 11, 27), {"pepe": [w.unlock_ev("a", "2026-12-20", tokens="1000000"),
                                                w.unlock_ev("b", "2027-01-05", tokens="2000000")]})
    w.curated_day(date(2026, 12, 3), {"pepe": [w.unlock_ev("a", "2026-12-24", tokens="1500000"),
                                               w.unlock_ev("b", "2027-01-05", tokens="2000000"),
                                               w.unlock_ev("c", "2027-02-01", tokens="10")]})
    w.supply_day(date(2026, 11, 27), {"pepe": "400000000"})
    w.supply_day(date(2026, 12, 3), {"pepe": "500000000"})
    return w.manager(NOW)


def _events(m, ids, asof=None):
    asof_ms = None if asof is None else w.ms(asof)
    return _strict(wire.events_payload(m.current, m.status, ids, asof, asof_ms, NOW))


def test_events_dedupe_in_first_seen_order_and_name_missing_ids(world):
    body = _events(world, ["pepe:b", "nope", "both", "pepe:b", "pepe:a"])
    assert [i["record"]["id"] for i in body["items"]] == ["pepe:b", "both", "pepe:a"]
    assert body["missing_ids"] == ["nope"] and body["snapshot_gen"] == world.current.gen


def test_events_as_known_on_show_the_version_and_size_known_then(world):
    live = {i["record"]["id"]: i for i in _events(world, ["pepe:a", "pepe:c", "late"])["items"]}
    assert len(live["pepe:a"]["revisions"]) == 2 and live["pepe:a"]["record"]["start"] == "2026-12-24"
    assert live["pepe:a"]["record"]["size"]["value"] == pytest.approx(0.3)            # 1.5e6 / 5e8 (12-03 day)
    body = _events(world, ["pepe:a", "pepe:c", "late"], asof="2026-12-01T00:00:00Z")
    (a,) = body["items"]
    assert body["missing_ids"] == ["pepe:c", "late"]                                  # known only later
    assert a["record"]["start"] == "2026-12-20" and [r["rev_seq"] for r in a["revisions"]] == [0]
    assert a["record"]["size"]["value"] == pytest.approx(0.25)                         # 1e6 / 4e8 (11-27 day)
    assert a["record"]["prov"]["observed_at"] == "2026-11-27T00:00:00Z"
    assert a["known_at"] == "2026-11-28T00:00:00Z" and a["notice_s"] > 0


def test_events_for_200_ids_stay_within_20_ms(big_world_manager):
    m, now = big_world_manager
    ids = list(m.current.id_rows)[:200]
    times = []
    for _ in range(7):
        t = time.perf_counter()
        wire.events_payload(m.current, m.status, ids, None, None, now)
        times.append((time.perf_counter() - t) * 1000)
    assert sorted(times)[3] <= 20, times


@pytest.fixture
def big_world_manager(seeded, tmp_path, monkeypatch):
    now = w.utc(2026, 12, 12, 12)
    w.big_world(tmp_path, monkeypatch, now)
    return w.manager(now), now


# --- T1a-16: per-request projection -----------------------------------------------------------------------------

def _payload(m, **kw):
    return _strict(wire.timeline_payload(m.current, m.status, _params(**kw), NOW))


def test_the_response_serves_the_headline_retention_cutoff(world):
    """D-B-4, TT-72: `headlines_retained_from` is KEEP_DAYS before the request, as the store keeps headlines."""
    from api.data.pair_trading import headline_store
    assert headline_store.KEEP_DAYS == 90
    assert _payload(world)["headlines_retained_from"] == "2026-09-11T12:00:00Z"   # NOW - 90 days


def test_only_row_and_the_query_bits_change_with_scope_legs_tier_and_span(world):
    base = _payload(world)
    variants = [_payload(world, long="pepe", short="shiba-inu"), _payload(world, tf="1h"), _payload(world, tf="4h"),
                _payload(world, span_h=48), _payload(world, long="pepe", short="shiba-inu", scope="legs")]
    s0 = base["stubs"]
    by_id = {i: k for k, i in enumerate(s0["id"])}
    for v in variants:
        s = v["stubs"]
        for k, i in enumerate(s["id"]):
            j = by_id[i]
            for col in ("kind", "start_ms", "end_ms", "known_ms", "prec", "basis", "scale", "size_pct"):
                assert s[col][k] == s0[col][j], (col, i)
            assert s["flags"][k] & ~QUERY_BITS == s0["flags"][j] & ~QUERY_BITS
    legs = variants[0]["stubs"]
    both = legs["flags"][legs["id"].index("both")]
    assert both & STUB_FLAGS["both_legs"] and not s0["flags"][by_id["both"]] & STUB_FLAGS["both_legs"]
    hourly = variants[1]["stubs"]
    assert hourly["flags"][hourly["id"].index("both")] & STUB_FLAGS["inside_bar"]   # 09:30 inside the 09-10 bar
    assert not hourly["flags"][hourly["id"].index("pepe-l")] & STUB_FLAGS["inside_bar"]   # on the hour
    assert s0["flags"][by_id["pepe-l"]] & STUB_FLAGS["inside_bar"] == 0 and s0["flags"][by_id["both"]] & 2
    rows = [r["row_id"] for r in variants[0]["rows"]]
    assert rows[:2] == ["pepe", "shiba-inu"]
    assert all(st["row"][k] < len(variants[0]["market_wide_rows" if st["kind"][k] == 4 else "rows"])
               for st in (variants[0]["stubs"],) for k in range(len(st["id"])))


def test_per_tier_inside_bits_do_not_depend_on_the_requested_tier(world):
    """D2-4, TT-25 (server): an instant event strictly inside a bar carries that tier's bit in every response, so a
    tier change needs no stubs request; `inside_bar` (2) keeps the requested tier's meaning."""
    tiers = {tf: _payload(world, tf=tf)["stubs"] for tf in ("1h", "4h", "1d")}
    for tf, s in tiers.items():
        i = s["id"].index("both")                                       # 09:30: inside its 1h, 4h and 1d bar
        assert s["flags"][i] & STUB_FLAGS["inside_1h"] and s["flags"][i] & STUB_FLAGS["inside_4h"]
        assert s["flags"][i] & STUB_FLAGS["inside_1d"]
        j = s["id"].index("pepe-l")                                     # on the hour
        assert not s["flags"][j] & STUB_FLAGS["inside_1h"]
    for k, start in enumerate(tiers["1h"]["start_ms"]):
        if tiers["1h"]["prec"][k] == 0:
            for tier, ms in (("1h", 3_600_000), ("4h", 14_400_000), ("1d", 86_400_000)):
                assert bool(tiers["1h"]["flags"][k] & STUB_FLAGS[f"inside_{tier}"]) == (start % ms != 0)


def test_stub_sizes_follow_asof(world):
    live = _payload(world)["stubs"]
    past = _payload(world, asof="2026-12-01T00:00:00Z", asof_ms=w.ms("2026-12-01T00:00:00Z"))["stubs"]
    a_live, a_past = live["id"].index("pepe:a"), past["id"].index("pepe:a")
    assert live["size_pct"][a_live] == pytest.approx(0.3) and past["size_pct"][a_past] == pytest.approx(0.25)
    assert "pepe:c" in live["id"] and "pepe:c" not in past["id"] and "late" not in past["id"]


# --- T1a-17: encoder equivalence ----------------------------------------------------------------------------------

def test_orjson_bytes_decode_equal_to_the_pydantic_dump_of_the_same_model(world):
    m = world
    cases = [
        (TimelineResponseV2, wire.timeline_payload(m.current, m.status, _params(long="pepe", short="shiba-inu"), NOW)),
        (TimelineResponseV2, wire.timeline_payload(m.current, m.status, _params(asof="2026-12-01T00:00:00Z",
                                                                               asof_ms=w.ms("2026-12-01T00:00:00Z")),
                                                   NOW)),
        (TimelineEventsResponse, wire.events_payload(m.current, m.status, ["pepe:a", "both", "x"], None, None, NOW)),
        (LedgerPage, wire.ledger_payload(m.current, m.status, _params(), sort="coin", direction="desc", number=1,
                                         facets={}, now=NOW)),
    ]
    for model, raw in cases:
        body = _strict(raw)
        dumped = TypeAdapter(model).dump_json(model.model_validate(body))
        assert json.loads(dumped) == body, model.__name__


def test_the_encoder_refuses_unknown_types():
    with pytest.raises(TypeError):
        wire.encode({"x": object()})
    with pytest.raises(TypeError):
        wire.encode({"x": np.array([object()], dtype=object)})
    assert wire.encode({"x": np.array([1.0, np.nan])}) == b'{"x":[1.0,null]}'


def test_no_banned_encoder_in_the_timeline_modules():
    for rel in ("routers/pair_trading/timeline.py", "analytics/pair_trading/timeline_wire.py",
                "analytics/pair_trading/timeline_select.py", "analytics/pair_trading/timeline_index.py"):
        text = (API / rel).read_text(encoding="utf-8")
        assert "jsonable_encoder" not in text and "ORJSONResponse" not in text, rel
