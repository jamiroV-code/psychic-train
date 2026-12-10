"""Per-leg evidence (Phase 07 step 5; D6, D7; REF 10 row 07, AC-9).

Phase 05 and 06 readers are replaced on their own modules with hand-built responses; the blocks must carry exactly
what those readers return (P07-12: shown, never recomputed) and every empty block its stated reason.
"""
from __future__ import annotations

from datetime import datetime, timezone
from types import SimpleNamespace

import pytest

from api.analytics.pair_trading import evidence, headlines, supply
from api.analytics.pair_trading import timeline as tl
from api.data.pair_trading import sources
from api.data.pair_trading.universe import PairUniverse, UniverseRow
from api.models.pair_trading.common import Sourced
from api.models.pair_trading.headlines import HeadlineCoinState, HeadlineItem
from api.models.pair_trading.supply import BorrowSample, NotBuiltFamily, TreasuryHolding, UnlockEvent

NOW = datetime(2026, 12, 9, 12, 0, tzinfo=timezone.utc)
PU = PairUniverse(reason="snapshot", as_of="2026-12-01",
                  coins=[UniverseRow(symbol="AAVE", coin_id="aave", name="Aave", market_cap_rank=1),
                         UniverseRow(symbol="XMR", coin_id="monero", name="Monero", market_cap_rank=2)],
                  memberships=SimpleNamespace(visible={"defi": {"AAVE"}}, unassigned={"XMR"},
                                              names={"defi": "DeFi"}, primary={"AAVE": "defi"}))
MISSING = Sourced[float](value=None, state="unavailable-input", reason="no circulating supply")


def _unlock(eid, day, end=None, precision="day"):
    return UnlockEvent(id=f"aave:{eid}", coin_id="aave", event_id=eid, kind="one-off", kind_text="one-off",
                       date=day, date_precision=precision, end=end, tokens="100", tokens_per_year=None,
                       tokens_derivation="stated", recipient_label="Team", source_url="https://docs.example/a",
                       source_published_on=None, checked_at="2026-12-01", schedule_recorded_on="2026-12-08",
                       reconstructed_from=None, treasury_transfer=None, relocked=None, flag_basis=None,
                       flag_source_url=None, pct_circulating=MISSING, pct_max_supply=MISSING, usd_value=MISSING,
                       usd_vs_average_daily_volume=MISSING, inputs={})


UNLOCKS = {"aave": SimpleNamespace(events=[_unlock("q", "2026-10-01", "2026-12-31", "quarter"),   # producer order
                                           _unlock("past", "2026-11-01"), _unlock("next", "2026-12-20")],
                                   coverage=SimpleNamespace(state="has-schedule")),
           "monero": SimpleNamespace(events=[], coverage=SimpleNamespace(state="no-schedule-in-source"))}
ITEM = HeadlineItem(id="h1", lane="exchange-announcement", publisher_id="bybit-announcements",
                    publisher_label="Bybit", title="AAVE listing", url="https://b.example/h1",
                    published_at="2026-12-08T10:00:00Z", first_seen_at="2026-12-08T10:00:00Z", coins=[],
                    story_id="h1", other_source_count=0, is_roundup=False, event_type="listing", scope="coin")


def _borrow(state):
    return BorrowSample(venue_id="bybit-margin", label="Bybit hourly borrow rate (No VIP)",
                        cap_label="per-account borrow cap", state=state, sample_date="2026-12-08", fetched_at=None,
                        last_good_date=None, borrowable=True if state == "ok" else None,
                        hourly_borrow_rate=0.0001 if state == "ok" else None,
                        per_account_borrow_cap=10.0 if state == "ok" else None)


def _treasury(state):
    return TreasuryHolding(entity="companies", state=state, fetched_at=None, label="via CoinGecko", page_limit=5,
                           total_holdings=None, entries=[])


EVIDENCE = {"aave": SimpleNamespace(borrow=[_borrow("ok")], treasury=[_treasury("not-covered")],
                                    not_built=[NotBuiltFamily(family="staking", state="not-built",
                                                              reason="no-approved-source")]),
            "monero": SimpleNamespace(borrow=[_borrow("not-covered")], treasury=[_treasury("not-covered")],
                                      not_built=[])}


@pytest.fixture
def readers(monkeypatch):
    p = SimpleNamespace(unlocks=lambda cid, sym, now: UNLOCKS[cid],
                        feed=lambda cid, lane, since, until, hide: ([ITEM] if cid == "aave" else [], 0),
                        state="no-headlines-in-period", ev=lambda cid, sym, now: EVIDENCE[cid], permits=True)
    monkeypatch.setattr(supply, "unlocks", lambda *a, **k: p.unlocks(*a, **k))
    monkeypatch.setattr(supply, "evidence", lambda *a, **k: p.ev(*a, **k))
    monkeypatch.setattr(headlines, "feed", lambda *a, **k: p.feed(*a, **k))
    monkeypatch.setattr(headlines, "source_rows", lambda now, total: [])
    monkeypatch.setattr(headlines, "coin_state", lambda cid, lane, since, until, rows: HeadlineCoinState(
        state=p.state, reason="", period_start=since, period_end=until, healthy_sources=[], unavailable_sources=[]))
    monkeypatch.setattr(sources, "permits", lambda sid, action, rows=None: p.permits)
    calls = []
    monkeypatch.setattr(tl, "compose", lambda *a, **k: calls.append((a, k)) or SimpleNamespace(
        rows=[_row("aave", "long", ["e1"]), _row("monero", "short", [])], sources=[], chart_health=None))
    p.compose_calls = calls
    return p


def _row(cid, side, ids):
    from api.models.pair_trading.timeline import KindCoverage, TimelineRow
    cov = [KindCoverage(kind="unlock", state="not-covered", note="no-unlock-schedule-in-source", covered_from=None,
                        covered_to=None)]
    evs = []
    if ids:
        from api.models.pair_trading.common import Provenance
        from api.models.pair_trading.events import EventRecord
        from api.models.pair_trading.timeline import TimelineEvent
        rec = EventRecord(id=ids[0], kind="listing", coin_id=cid, date_precision="instant",
                          start="2026-12-10T00:00:00Z", end=None, announced_at="2026-12-10T00:00:00Z",
                          scheduled_for=None, observed_at=None, size=None, size_measure=None, revision=None,
                          prov=Provenance(source_id="x", source_label="X", observed_at=None, fetched_at=None))
        evs = [TimelineEvent(record=rec, date_basis=["announced"], draw_scale=None)]
    return TimelineRow(row_id=cid, coin_id=cid, symbol=cid.upper(), pinned=side, events=evs, coverage=cov)


def _legs(**kw):
    r = evidence.leg_evidence("aave", "monero", now=NOW, universe=PU, **kw)
    return r.legs[0], r.legs[1]


def test_covered_leg_shows_the_producers_values_unchanged_in_all_five_blocks(readers):
    a, _ = _legs()
    assert (a.side, a.coin_id, a.symbol) == ("long", "aave", "AAVE")
    assert [e.id for e in a.unlocks.items] == ["aave:q", "aave:next"]          # upcoming only, producer order
    assert a.unlocks.items[1] == UNLOCKS["aave"].events[2] and a.unlocks.reason is None
    assert a.headlines.items == [ITEM] and a.headlines.reason is None
    assert (a.headlines.period_start, a.headlines.period_end) == ("2026-12-02T12:00:00Z", "2026-12-09T12:00:00Z")
    assert a.supply.borrow == EVIDENCE["aave"].borrow and a.supply.treasury == EVIDENCE["aave"].treasury
    assert a.supply.not_built == EVIDENCE["aave"].not_built and a.supply.reason is None
    assert [(m.id, m.name, m.primary) for m in a.narrative.items] == [("defi", "DeFi", True)]
    assert [e.record.id for e in a.dated_events.row.events] == ["e1"] and a.dated_events.reason is None
    assert (a.dated_events.window_start, a.dated_events.window_end) == ("2026-12-09", "2027-03-09")


def test_uncovered_leg_states_every_block_reason(readers):
    _, x = _legs()
    assert (x.unlocks.items, x.unlocks.state, x.unlocks.reason) == ([], "not-covered", "no-unlock-schedule-in-source")
    assert (x.headlines.items, x.headlines.reason) == ([], "no-headlines-in-period")
    assert (x.supply.state, x.supply.reason) == ("not-covered", "not-covered")
    assert (x.narrative.items, x.narrative.reason) == ([], "unassigned")
    assert (x.dated_events.row.events, x.dated_events.reason) == ([], "no-dated-event-in-window")
    assert [c.note for c in x.dated_events.row.coverage] == ["no-unlock-schedule-in-source"]


def test_dated_events_are_one_composition_for_both_legs_over_the_forward_window(readers):
    _legs()
    [(args, kw)] = readers.compose_calls
    assert args[:6] == ("2026-12-09", "2027-03-09", "aave", "monero", [], None)
    assert kw["now"] == NOW and kw["universe"] is PU


@pytest.mark.parametrize("state,reason,block_state", [("cannot-be-collected", "cannot-be-collected", "not-covered"),
                                                      ("source-unavailable", "source-unavailable",
                                                       "source-unavailable")])
def test_headline_empty_state_is_the_phase_05_state(readers, state, reason, block_state):
    readers.state = state
    _, x = _legs()
    assert (x.headlines.reason, x.headlines.state) == (reason, block_state)


def test_schedule_without_upcoming_unlock_and_unapproved_source_and_failing_reader(readers):
    readers.unlocks = lambda cid, sym, now: SimpleNamespace(events=[_unlock("past", "2026-11-01")],
                                                            coverage=SimpleNamespace(state="has-schedule"))
    a, _ = _legs()
    assert (a.unlocks.items, a.unlocks.state, a.unlocks.reason) == ([], "ok", "schedule-has-no-upcoming-unlock")
    readers.permits = False
    a, _ = _legs()
    assert (a.unlocks.state, a.unlocks.reason) == ("source-not-approved", "source-not-approved")
    readers.permits = True

    def boom(*a, **k):
        raise OSError("disk")
    readers.unlocks = readers.ev = boom
    a, _ = _legs()
    assert (a.unlocks.state, a.unlocks.reason) == ("source-unavailable", "source-unavailable")
    assert (a.supply.state, a.supply.reason, a.supply.borrow) == ("source-unavailable", "source-unavailable", [])


@pytest.mark.parametrize("state,reason", [("source-unavailable", "source-unavailable"),
                                          ("not-collected-yet", "not-collected-yet"),
                                          ("not-covered", "not-covered")])
def test_supply_family_outside_coverage_is_named_never_zero(readers, state, reason):
    readers.ev = lambda cid, sym, now: SimpleNamespace(borrow=[_borrow(state)], treasury=[], not_built=[])
    a, _ = _legs()
    assert (a.supply.state, a.supply.reason) == (state, reason)
    assert a.supply.borrow[0].hourly_borrow_rate is None


def test_narrative_list_unavailable(readers):
    pu = PairUniverse(reason="snapshot", as_of=None, coins=PU.coins, memberships=None)
    r = evidence.leg_evidence("aave", "monero", now=NOW, universe=pu)
    assert (r.legs[0].narrative.state, r.legs[0].narrative.reason) == ("source-unavailable",
                                                                       "narrative-list-unavailable")


def test_an_empty_block_without_a_reason_cannot_be_built():
    from api.models.pair_trading.timeline import UnlocksBlock
    with pytest.raises(ValueError, match="reason"):
        UnlocksBlock(items=[], state="ok", sources=[])
