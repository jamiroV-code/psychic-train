"""Timeline composition (Phase 07 step 4; D1-D5, D7; REF 11.4; CR-P07-1, CR-P07-6).

Hand-built producers: every reader `compose` uses is replaced on its own module, so the rows, counts, coverage notes
and `draw_scale` values below are exact. No network, no DPAPI.
"""
from __future__ import annotations

from datetime import datetime, timezone
from types import SimpleNamespace

import pytest

from api.analytics.pair_trading import conditions, governance, headlines, supply
from api.analytics.pair_trading import timeline as tl
from api.analytics.pair_trading.anchors import AnchorError
from api.data.pair_trading import headline_store
from api.data.pair_trading.universe import PairUniverse, UniverseRow
from api.models.pair_trading.common import Provenance, Sourced
from api.models.pair_trading.conditions import ConditionsResponse
from api.models.pair_trading.events import EventRecord
from api.models.pair_trading.headlines import CoverageGap, LaneCoverage
from api.models.pair_trading.supply import ScheduleCoverage

NOW = datetime(2026, 12, 9, 12, 0, tzinfo=timezone.utc)
START, END = "2026-12-01", "2026-12-31"
COINS = [("pepe", "PEPE"), ("shiba-inu", "SHIB"), ("aave", "AAVE"), ("sui", "SUI"), ("litecoin", "LTC"),
         ("monero", "XMR")]
PU = PairUniverse(reason="snapshot", as_of="2026-12-01",
                  coins=[UniverseRow(symbol=s, coin_id=c, name=s, market_cap_rank=i) for i, (c, s) in
                         enumerate(COINS, 1)],
                  memberships=SimpleNamespace(visible={"memes": {"PEPE", "SHIB"}, "defi": {"AAVE"}},
                                              unassigned={"XMR"}, names={"memes": "Memes", "defi": "DeFi"},
                                              primary={}, as_of="2026-12-01"))
PROV = Provenance(source_id="x", source_label="X", observed_at="2026-12-01T00:00:00Z", fetched_at=None)


def _ev(iid, kind, coin, start, *, end=None, precision="instant", announced=None, scheduled=None, observed=None,
        size=None, revision=None, source="x"):
    sz = None if size is None else (
        Sourced[float](value=size, state="ok", prov=PROV) if isinstance(size, float)
        else Sourced[float](value=None, state="unavailable-input", reason="no circulating supply"))
    return EventRecord(id=iid, kind=kind, coin_id=coin, date_precision=precision, start=start, end=end,
                       announced_at=announced, scheduled_for=scheduled, observed_at=observed, size=sz,
                       size_measure="pct_circulating" if sz is not None else None, revision=revision,
                       prov=PROV.model_copy(update={"source_id": source}))


LISTING = _ev("l-pepe", "listing", "pepe", "2026-12-05T10:00:00Z", announced="2026-12-05T10:00:00Z",
              observed="2026-12-05T11:00:00Z", source="bybit-announcements")
DELIST = _ev("d-aave", "delisting", "aave", "2026-12-08T09:00:00Z", announced="2026-12-08T09:00:00Z",
             scheduled="2026-12-20T00:00:00Z", source="bybit-announcements")
WIDE = _ev("m-1", "market-wide", None, "2026-12-07T08:00:00Z", announced="2026-12-07T08:00:00Z",
           source="bybit-announcements")
UNLOCK_DAY = _ev("sui:e1", "unlock", "sui", "2026-12-15", precision="day", scheduled="2026-12-15", size=0.5,
                 source="curated-unlock-schedules")
UNLOCK_MONTH = _ev("sui:e2", "unlock", "sui", "2026-12-01", end="2026-12-31", precision="month",
                   scheduled="2026-12-01", size="missing", source="curated-unlock-schedules")
UNLOCK_QUARTER = _ev("aave:q4", "unlock", "aave", "2026-10-01", end="2026-12-31", precision="quarter",
                     scheduled="2026-10-01", announced="2026-09-01", size=50.0, revision="moved",
                     source="curated-unlock-schedules")
VOTE = _ev("v-aave", "governance-vote", "aave", "2026-12-02T00:00:00Z", end="2026-12-06T00:00:00Z",
           announced="2026-12-01T09:00:00Z", scheduled="2026-12-02T00:00:00Z", observed="2026-12-06T00:00:00Z",
           source="snapshot-governance")


def _lane(sid, first="2026-11-01T00:00:00Z", last="2026-12-09T11:00:00Z", state="ok", gaps=()):
    return LaneCoverage(source_id=sid, state=state, first_collected_at=first, last_collected_at=last,
                        gaps=list(gaps))


def _sched(state, lo="2026-01-01", hi="2027-12-31"):
    return ScheduleCoverage(state=state, covered_from=lo if state != "no-schedule-in-source" else None,
                            covered_to=hi if state != "no-schedule-in-source" else None, prov=PROV)


SCHEDULES = {"sui": _sched("has-schedule"), "aave": _sched("has-schedule"), "litecoin": _sched("has-schedule"),
             "pepe": _sched("no-schedule-in-source"), "shiba-inu": _sched("zero-events")}
CONDITIONS = ConditionsResponse.model_construct(tf="1d")


@pytest.fixture
def producers(monkeypatch):
    p = SimpleNamespace(
        ann=lambda ids, s, e: [r for r in (LISTING, DELIST, WIDE) if r.coin_id is None or r.coin_id in ids],
        ann_cov=lambda now=None: {"bybit-announcements": _lane("bybit-announcements"),
                                  "bybit-instrument-changes": _lane("bybit-instrument-changes"),
                                  "status-kraken": _lane("status-kraken", state="unavailable")},
        unl=lambda ids, s, e, now=None: [r for r in (UNLOCK_DAY, UNLOCK_MONTH, UNLOCK_QUARTER) if r.coin_id in ids],
        sched=lambda now=None: SCHEDULES,
        votes=lambda ids, s, e: [r for r in (VOTE,) if r.coin_id in ids],
        vote_cov=lambda ids, now=None: {c: _lane("snapshot-governance", "2026-09-10T12:00:00Z",
                                                 "2026-12-09T11:55:00Z") for c in ids if c == "aave"},
        gov_state=lambda cid: "not-covered",
        cond=lambda tf, now: CONDITIONS,
        unlocks=lambda cid, sym, now: SimpleNamespace(events=[
            SimpleNamespace(id="aave:q4", source_url="https://docs.example/aave", recipient_label="Ecosystem reserve"),
            SimpleNamespace(id="sui:e1", source_url="https://docs.example/sui", recipient_label="Series B buying")]))
    monkeypatch.setattr(headlines, "announcement_events", lambda *a, **k: p.ann(*a, **k))
    monkeypatch.setattr(headlines, "announcement_coverage", lambda *a, **k: p.ann_cov(*a, **k))
    monkeypatch.setattr(supply, "unlock_events", lambda *a, **k: p.unl(*a, **k))
    monkeypatch.setattr(supply, "schedule_coverage", lambda *a, **k: p.sched(*a, **k))
    monkeypatch.setattr(supply, "unlocks", lambda *a, **k: p.unlocks(*a, **k))
    monkeypatch.setattr(governance, "vote_events", lambda *a, **k: p.votes(*a, **k))
    monkeypatch.setattr(governance, "vote_coverage", lambda *a, **k: p.vote_cov(*a, **k))
    monkeypatch.setattr(governance, "governance_state", lambda cid, m=None: p.gov_state(cid))
    monkeypatch.setattr(governance, "unavailable_since", lambda: "2026-12-09T00:00:00Z")
    monkeypatch.setattr(conditions, "build_conditions", lambda *a, stand_in: p.cond(*a) if not stand_in else 1 / 0)
    return p


def _compose(start=START, end=END, long="pepe", short="shiba-inu", narr=(), kinds=None):
    return tl.compose(start, end, long, short, list(narr), kinds, now=NOW, universe=PU)


def _cov(row, kind):
    return next(c for c in row.coverage if c.kind == kind)


def test_rows_pin_the_legs_first_then_universe_order_and_one_row_per_coin_with_an_event(producers):
    r = _compose()
    assert [(row.coin_id, row.pinned) for row in r.rows] == [("pepe", "long"), ("shiba-inu", "short"),
                                                             ("aave", None), ("sui", None)]
    assert [e.record.id for e in r.rows[0].events] == ["l-pepe"]
    assert r.rows[1].events == []
    assert sorted(e.record.id for e in r.rows[2].events) == ["aave:q4", "d-aave", "v-aave"]
    assert [(m.row_id, m.coin_id, m.source_id) for m in r.market_wide_rows] == [
        ("market-wide:bybit-announcements", None, "bybit-announcements")]
    assert [e.record.id for e in r.market_wide_rows[0].events] == ["m-1"]


def test_records_are_embedded_unchanged_with_basis_month_quarter_spans_and_revision(producers):
    ev = {e.record.id: e for row in _compose().rows for e in row.events}
    assert ev["aave:q4"].record == UNLOCK_QUARTER and ev["aave:q4"].record.revision == "moved"
    assert (ev["sui:e2"].record.date_precision, ev["sui:e2"].record.end) == ("month", "2026-12-31")
    assert (ev["aave:q4"].record.date_precision, ev["aave:q4"].record.end) == ("quarter", "2026-12-31")
    assert ev["l-pepe"].date_basis == ["announced", "observed"]
    assert ev["d-aave"].date_basis == ["announced", "scheduled"]
    assert ev["v-aave"].date_basis == ["announced", "scheduled", "observed"]
    assert (ev["v-aave"].record.start, ev["v-aave"].record.end) == ("2026-12-02T00:00:00Z", "2026-12-06T00:00:00Z")


@pytest.mark.parametrize("pct,expected", [(0.05, 0.0), (50.0, 1.0), (0.01, 0.0), (80.0, 1.0), (0.5, 1 / 3),
                                          (5.0, 2 / 3)])
def test_draw_scale_golden_values_on_the_fixed_log_scale(pct, expected):
    assert tl.draw_scale(Sourced[float](value=pct, state="ok", prov=PROV)) == pytest.approx(expected)


def test_draw_scale_is_none_when_the_size_is_not_ok(producers):
    assert tl.draw_scale(None) is None
    assert tl.draw_scale(Sourced[float](value=None, state="unavailable-input")) is None
    ev = {e.record.id: e for row in _compose().rows for e in row.events}
    assert ev["sui:e2"].draw_scale is None
    assert ev["sui:e1"].draw_scale == pytest.approx(1 / 3) and ev["aave:q4"].draw_scale == 1.0
    assert ev["l-pepe"].draw_scale is None
    r = _compose()
    assert (r.draw_scale_limits.lower_pct, r.draw_scale_limits.upper_pct) == (0.05, 50.0)


def test_titles_links_and_recipient_labels_are_looked_up_by_id(producers):
    headline_store.append([{"id": "l-pepe", "lane": "exchange-announcement", "publisher_id": "bybit-announcements",
                            "publisher_label": "Bybit", "title": "New Listing: PEPEUSDT", "url": "https://b.example/l",
                            "published_at": "2026-12-05T10:00:00Z", "first_seen_at": "2026-12-05T11:00:00Z",
                            "coins": [], "story_id": "l-pepe", "other_source_count": 0, "is_roundup": False,
                            "event_type": "listing", "scope": "coin", "scheduled_for": None, "source_state": None,
                            "starts_at": None, "ends_at": None}])
    ev = {e.record.id: e for row in _compose().rows for e in row.events}
    assert (ev["l-pepe"].title, ev["l-pepe"].url) == ("New Listing: PEPEUSDT", "https://b.example/l")
    assert (ev["aave:q4"].url, ev["aave:q4"].detail.recipient_label) == ("https://docs.example/aave",
                                                                         "Ecosystem reserve")
    assert ev["d-aave"].title is None                     # nothing stored under that id: no title, never invented


def test_agenda_is_the_same_ids_in_date_order_and_no_id_twice(producers):
    r = _compose()
    assert r.agenda == ["aave:q4", "sui:e2", "v-aave", "l-pepe", "m-1", "d-aave", "sui:e1"]
    producers.votes = lambda ids, s, e: [VOTE, VOTE]
    with pytest.raises(ValueError, match="twice"):
        _compose()


def test_counts_partition_the_universe(producers):
    c = _compose().counts
    assert (c.coins_shown, c.coins_with_schedule_nothing_in_range, c.coins_without_schedule_source,
            c.coins_schedule_source_unavailable, c.hidden_by_filter, c.total) == (4, 1, 1, 0, 0, 6)


def test_narrative_filter_removes_non_leg_rows_only_and_keeps_the_market_wide_row(producers):
    r = _compose(narr=["defi"])
    assert [row.coin_id for row in r.rows] == ["pepe", "shiba-inu", "aave"]
    assert len(r.market_wide_rows) == 1
    c = r.counts
    assert (c.coins_shown, c.coins_with_schedule_nothing_in_range, c.coins_without_schedule_source,
            c.hidden_by_filter) == (3, 0, 0, 3)
    with pytest.raises(AnchorError):
        _compose(narr=["nope"])


def test_kinds_filter_changes_rows_coverage_and_counts_but_never_drops_the_legs(producers):
    r = _compose(kinds=["listing"])
    assert r.kinds == ["listing"]
    assert [row.coin_id for row in r.rows] == ["pepe", "shiba-inu"]
    assert r.market_wide_rows == []
    assert {c.kind for row in r.rows for c in row.coverage} == {"listing"}
    c = r.counts
    assert (c.coins_shown, c.coins_with_schedule_nothing_in_range, c.coins_without_schedule_source) == (2, 3, 1)
    r = _compose(kinds=["unlock"])
    assert [row.coin_id for row in r.rows] == ["pepe", "shiba-inu", "aave", "sui"]


def test_empty_leg_states_each_kind_reason(producers):
    shib = _compose().rows[1]
    assert (_cov(shib, "unlock").state, _cov(shib, "unlock").note) == ("ok", "schedule-has-no-events")
    assert (_cov(shib, "governance-vote").state, _cov(shib, "governance-vote").note) == (
        "not-covered", "no-governance-source")
    lst = _cov(shib, "listing")
    assert (lst.state, lst.note, lst.covered_from, lst.covered_to) == (
        "ok", "partly-covered", "2026-11-01T00:00:00Z", "2026-12-09T11:00:00Z")
    pepe = _compose().rows[0]
    assert (_cov(pepe, "unlock").state, _cov(pepe, "unlock").note) == ("not-covered", "no-unlock-schedule-in-source")
    assert _cov(pepe, "listing").note == "partly-covered"


def test_unverified_space_and_coin_outside_the_schedule_list_are_named(producers):
    producers.gov_state = lambda cid: "identity-unverified" if cid == "shiba-inu" else "not-covered"
    r = _compose(short="monero")
    xmr = [row for row in r.rows if row.coin_id == "monero"][0]
    assert (_cov(xmr, "unlock").state, _cov(xmr, "unlock").note) == ("not-covered", "not-covered")
    r = _compose()
    gv = _cov(r.rows[1], "governance-vote")
    assert (gv.state, gv.note) == ("identity-unverified", "governance-space-unverified")


def test_no_event_in_range_only_inside_the_covered_span_and_a_gap_is_named_with_its_dates(producers):
    r = _compose(start="2026-12-01", end="2026-12-04")
    lst = _cov(r.rows[1], "listing")
    assert (lst.state, lst.note) == ("ok", "no-event-in-range")
    gap = CoverageGap(start="2026-12-02T00:00:00Z", end="2026-12-03T12:00:00Z")
    producers.ann_cov = lambda now=None: {"bybit-announcements": _lane("bybit-announcements", gaps=[gap]),
                                          "bybit-instrument-changes": _lane("bybit-instrument-changes", gaps=[gap])}
    lst = _cov(_compose(start="2026-12-01", end="2026-12-04").rows[1], "listing")
    assert (lst.note, lst.gaps) == ("collection-gap", [gap])
    early = _cov(_compose(start="2026-08-01", end="2026-08-31").rows[1], "listing")
    assert (early.note, early.covered_from) == ("not-covered", "2026-11-01T00:00:00Z")
    gov = _cov(_compose(start="2026-12-01", end="2026-12-04").rows[2], "governance-vote")
    assert gov.note == "events-in-range"


def test_one_producer_failing_marks_only_its_kind_source_unavailable(producers):
    def boom(*a, **k):
        raise OSError("disk")
    producers.unl = boom
    r = _compose()
    ids = {e.record.id for row in r.rows for e in row.events}
    assert ids == {"l-pepe", "d-aave", "v-aave"}
    for row in r.rows:
        c = _cov(row, "unlock")
        assert (c.state, c.note, c.reason) == ("source-unavailable", "source-unavailable", "source_unavailable")
        assert _cov(row, "listing").state == "ok"
    lanes = {lane.lane: lane for lane in r.lanes}
    assert (lanes["supply"].state, lanes["supply"].reason) == ("source-unavailable", "source_unavailable")
    assert lanes["headlines"].state == "ok" and lanes["governance"].state == "ok"
    assert r.chart_health.state == "warning"


def test_schedule_coverage_failing_counts_coins_as_schedule_source_unavailable(producers):
    def boom(*a, **k):
        raise OSError("disk")
    producers.sched = boom
    c = _compose().counts
    assert (c.coins_shown, c.coins_schedule_source_unavailable, c.coins_with_schedule_nothing_in_range) == (4, 2, 0)


def test_failed_governance_source_keeps_its_events_dated(producers):
    producers.vote_cov = lambda ids, now=None: {c: _lane("snapshot-governance", "2026-09-10T12:00:00Z",
                                                         "2026-12-08T00:00:00Z", state="unavailable")
                                                for c in ids if c == "aave"}
    aave = _compose().rows[2]
    gv = _cov(aave, "governance-vote")
    assert (gv.state, gv.reason, gv.unavailable_since) == ("source-unavailable", "source_unavailable",
                                                          "2026-12-09T00:00:00Z")
    assert "v-aave" in {e.record.id for e in aave.events}


def test_conditions_context_is_the_phase_08_output_unchanged_and_its_failure_marks_only_that_lane(producers):
    seen = []
    producers.cond = lambda tf, now: seen.append((tf, now)) or CONDITIONS
    r = _compose()
    assert r.conditions_context is CONDITIONS and seen == [("1d", NOW)]

    def boom(tf, now):
        raise conditions.ConditionsInputError("x")
    producers.cond = boom
    r = _compose()
    lanes = {lane.lane: lane for lane in r.lanes}
    assert r.conditions_context is None
    assert (lanes["conditions"].state, lanes["conditions"].reason) == ("source-unavailable", "source_unavailable")
    assert all(lanes[k].state == "ok" for k in ("headlines", "governance", "supply"))
    assert r.chart_health.state == "warning"


def test_all_lanes_ok_is_current_and_all_failed_is_unavailable(producers):
    r = _compose()
    assert r.chart_health.state == "current" and r.conditions_context is not None

    def boom(*a, **k):
        raise OSError("disk")
    producers.ann = producers.unl = producers.votes = producers.cond = boom
    assert _compose().chart_health.state == "unavailable"


def test_no_leg_gives_no_pinned_rows(producers):
    r = _compose(long=None, short=None)
    assert [row.coin_id for row in r.rows] == ["pepe", "aave", "sui"]
    assert all(row.pinned is None for row in r.rows)


def test_a_coin_stated_without_a_schedule_counts_as_no_schedule_source(producers):
    producers.sched = lambda now=None: {**SCHEDULES, "monero": _sched("no-schedule-in-source")}
    c = _compose().counts
    assert (c.coins_with_schedule_nothing_in_range, c.coins_without_schedule_source) == (1, 1)


def test_a_leg_outside_the_universe_is_pinned_but_not_counted_as_shown(producers):
    out = _compose(long="not-in-universe")
    assert out.rows[0].coin_id == "not-in-universe"
    c = out.counts
    assert c.coins_shown == 4
    assert c.coins_shown + c.coins_with_schedule_nothing_in_range + c.coins_without_schedule_source == c.total
