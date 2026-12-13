"""Tests for held and needs_naming migration to proposed with cohort deliver_after (WP3 step 32, AC-A7, OT-07)."""
from __future__ import annotations

from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

import pytest

from api.data.attention import llm_onboarding_bot as bot
from api.data.attention import llm_onboarding_overlay as ov
from api.data.attention import llm_onboarding_record as rec_mod
from api.data.attention import llm_onboarding_store as st
from api.data.attention.llm_onboarding_run import PassResult
from api.tests.data.attention import llm_onboarding_fakes as f
from api.tests.network_guard import deny_network

BXL = ZoneInfo("Europe/Brussels")


@pytest.fixture(autouse=True)
def _env(monkeypatch, isolated_cache):
    deny_network(monkeypatch)


def _bxl(y: int, m: int, d: int, hh: int, mm: int) -> datetime:
    return datetime(y, m, d, hh, mm, tzinfo=BXL).astimezone(timezone.utc)


def test_held_and_needs_naming_move_to_proposed_once():
    clock = f.Clock(_bxl(2026, 12, 8, 7, 50))
    r = f.runner("live", api=f.FakeApi(), clock=clock)
    r1 = f.legacy_record("held", symbol="HLD1", created=_bxl(2026, 12, 1, 8, 0))
    r2 = f.legacy_record("needs_naming", symbol="NNM1", created=_bxl(2026, 12, 2, 8, 0))
    res = PassResult()
    r.sweep(res)
    for rec in (r1, r2):
        loaded = st.load(rec["id"])
        assert loaded["state"] == "proposed"
        assert loaded["history"][-1]["reason"] == "Trends no longer holds"
    assert res.skip_counts.get("sweep:migrated") == 2


def test_migrated_records_delivered_oldest_first_up_to_3_a_day():
    api = f.FakeApi()
    clock = f.Clock(_bxl(2026, 12, 8, 7, 50))
    r = f.runner("live", api=api, clock=clock)
    recs = [f.legacy_record("held", symbol=f"C{i}XX", created=_bxl(2026, 12, 1 + i, 8, 0)) for i in range(5)]
    r.sweep(PassResult())
    assert api.sent == []  # queued for 08:00

    # At 08:00 day 0: oldest 3 (C0XX, C1XX, C2XX) are sent
    clock.t = _bxl(2026, 12, 8, 8, 0)
    res1 = PassResult()
    r.sweep(res1)
    assert len(api.sent) == 3
    assert [st.load(x["id"])["state"] for x in recs] == ["sent", "sent", "sent", "proposed", "proposed"]
    assert res1.skip_counts.get("deliver:migrated") == 3

    # At 08:00 day 1: remaining 2 (C3XX, C4XX) are sent
    clock.t = _bxl(2026, 12, 9, 8, 0)
    r.sweep(PassResult())
    assert len(api.sent) == 5
    assert all(st.load(x["id"])["state"] == "sent" for x in recs)


def test_migrated_cap_is_on_top_of_3_new_proposals():
    f.approve_definitions("layer-1", "defi")
    clock = f.Clock(_bxl(2026, 12, 8, 8, 5))
    r = f.runner("live", api=f.FakeApi(), clock=clock, max_coins_per_day=3)
    for i in range(3):
        f.legacy_record("held", symbol=f"OLD{i}", created=_bxl(2026, 12, 1 + i, 8, 0))
    r.sweep(PassResult())
    # All 3 migrated records are proposed, and 3 new coins in ledger are still eligible today
    f.write_ledger({f"new-{i}": f.ledger_entry(f"NEW{i}", first_seen=f"2026-11-0{i+1}") for i in range(4)})
    assert len(r.eligible()) == 3


def test_migrated_use_cohort_deliver_after():
    clock = f.Clock(_bxl(2026, 12, 8, 7, 50))
    r = f.runner("live", api=f.FakeApi(), clock=clock)
    rec = f.legacy_record("held", symbol="C0XX", created=_bxl(2026, 12, 1, 8, 0))
    r.sweep(PassResult())
    due = st.parse_iso(st.load(rec["id"])["telegram"]["deliver_after"]).astimezone(BXL)
    assert (due.year, due.month, due.day, due.hour, due.minute) == (2026, 12, 8, 8, 0)


def test_after_migration_no_record_in_held_or_needs_naming():
    clock = f.Clock(_bxl(2026, 12, 8, 7, 50))
    r = f.runner("live", api=f.FakeApi(), clock=clock)
    f.legacy_record("held", symbol="A1", created=_bxl(2026, 12, 1, 8, 0))
    f.legacy_record("needs_naming", symbol="A2", created=_bxl(2026, 12, 2, 8, 0))
    r.sweep(PassResult())
    assert not any(x["state"] in ("held", "needs_naming") for x in st.all_records())


def test_no_new_record_can_enter_held_or_needs_naming():
    rec = st.create("coin", f.SYM, now=f.NOON, mode="live")
    with pytest.raises(st.TransitionError):
        st.transition(rec, "held", actor="system", reason="x", now=f.NOON)
    with pytest.raises(st.TransitionError):
        st.transition(rec, "needs_naming", actor="system", reason="x", now=f.NOON)


def test_migration_is_idempotent_on_restart():
    clock = f.Clock(_bxl(2026, 12, 8, 7, 50))
    r1 = f.runner("live", api=f.FakeApi(), clock=clock)
    rec = f.legacy_record("held", symbol="IDEM", created=_bxl(2026, 12, 1, 8, 0))
    r1.sweep(PassResult())
    snap = st.load(rec["id"])

    r2 = f.runner("live", api=f.FakeApi(), clock=clock)
    res2 = PassResult()
    r2.sweep(res2)
    assert st.load(rec["id"]) == snap
    assert res2.skip_counts.get("sweep:migrated") is None


def test_stored_pick_is_cleared_and_never_applied_without_a_new_owner_action():
    api = f.FakeApi()
    clock = f.Clock(_bxl(2026, 12, 8, 7, 50))
    r = f.runner("live", api=api, clock=clock, trends="use-term")
    rec = f.legacy_record(
        "held", symbol=f.SYM, created=_bxl(2026, 12, 1, 8, 0),
        pick={"primary": "layer-1", "secondaries": ["defi"]}, message_id=555,
    )
    old_nonce = rec["telegram"]["nonce"]
    r.sweep(PassResult())
    migrated = st.load(rec["id"])
    assert migrated["state"] == "proposed"
    assert migrated["decision"] is None
    assert migrated["picking"] is None
    assert migrated["held_since"] is None
    assert migrated["telegram"]["nonce"] != old_nonce
    # Even after 08:00 delivery, nothing is applied without a new owner action
    clock.t = _bxl(2026, 12, 8, 8, 0)
    r.sweep(PassResult())
    assert st.load(rec["id"])["state"] == "sent"
    assert ov.read_approved(ov.DISCOVERY) is None


def test_old_card_is_edited_once_and_old_keyboard_is_stale():
    api = f.FakeApi()
    clock = f.Clock(_bxl(2026, 12, 8, 7, 50))
    r = f.runner("live", api=api, clock=clock)
    rec = f.legacy_record(
        "held", symbol=f.SYM, created=_bxl(2026, 12, 1, 8, 0),
        pick={"primary": "layer-1", "secondaries": []}, message_id=777,
    )
    old_rec_copy = dict(rec)
    r.sweep(PassResult())
    assert len(api.edits) == 1
    assert api.edits[0][1] == 777
    assert "not applied" in api.edits[0][2].lower()
    # Deliver the new card at 08:00; pressing a button on the old keyboard (old nonce) is stale
    clock.t = _bxl(2026, 12, 8, 8, 0)
    r.sweep(PassResult())
    assert st.load(rec["id"])["state"] == "sent"
    assert f.press(r, old_rec_copy, "a") == "stale"


def test_migrated_record_is_rechecked_with_fixed_trends_rule():
    clock = f.Clock(_bxl(2026, 12, 8, 7, 50))
    r = f.runner("live", api=f.FakeApi(), clock=clock, trends="untested")
    rec = f.legacy_record("held", symbol=f.SYM, created=_bxl(2026, 12, 1, 8, 0))
    r.sweep(PassResult())
    loaded = st.load(rec["id"])
    assert loaded["validation"]["trends_state"] == "unconfirmed"
    assert loaded["validation"]["trends_verdict"] == "untested"


def test_migration_waits_while_paused_or_off():
    rec = f.legacy_record("held", symbol=f.SYM, created=_bxl(2026, 12, 1, 8, 0))
    # Mode off: run_daily returns early and bot skips sweep
    r_off = f.runner("off", api=f.FakeApi(), clock=f.Clock(_bxl(2026, 12, 8, 9, 5)))
    r_off.run_daily()
    assert st.load(rec["id"])["state"] == "held"

    # Paused: run_daily returns early and bot skips sweep
    st.set_paused(True, f.NOON)
    r_paused = f.runner("live", api=f.FakeApi(), clock=f.Clock(_bxl(2026, 12, 8, 9, 5)))
    r_paused.run_daily()
    assert st.load(rec["id"])["state"] == "held"

    # Unpaused: next sweep migrates
    st.set_paused(False, f.NOON)
    r_paused.sweep(PassResult())
    assert st.load(rec["id"])["state"] == "proposed"


def test_cohort_before_0800_starts_today():
    clock = f.Clock(_bxl(2026, 12, 8, 7, 59))
    r = f.runner("live", api=f.FakeApi(), clock=clock)
    rec = f.legacy_record("held", symbol="T1", created=_bxl(2026, 12, 1, 8, 0))
    r.sweep(PassResult())
    due = st.parse_iso(st.load(rec["id"])["telegram"]["deliver_after"]).astimezone(BXL)
    assert due.date().isoformat() == "2026-12-08"


def test_cohort_after_0800_starts_tomorrow():
    clock = f.Clock(_bxl(2026, 12, 8, 8, 0))
    r = f.runner("live", api=f.FakeApi(), clock=clock)
    rec = f.legacy_record("held", symbol="T2", created=_bxl(2026, 12, 1, 8, 0))
    r.sweep(PassResult())
    due = st.parse_iso(st.load(rec["id"])["telegram"]["deliver_after"]).astimezone(BXL)
    assert due.date().isoformat() == "2026-12-09"


def test_seven_records_spread_over_three_days_oldest_first():
    clock = f.Clock(_bxl(2026, 12, 8, 7, 50))
    r = f.runner("live", api=f.FakeApi(), clock=clock)
    recs = [f.legacy_record("held", symbol=f"S{i}", created=_bxl(2026, 12, 1 + i, 8, 0)) for i in range(7)]
    r.sweep(PassResult())
    days = [st.parse_iso(st.load(x["id"])["telegram"]["deliver_after"]).astimezone(BXL).date().isoformat() for x in recs]
    assert days == [
        "2026-12-08", "2026-12-08", "2026-12-08",
        "2026-12-09", "2026-12-09", "2026-12-09",
        "2026-12-10",
    ]


def test_migration_crash_part_way_keeps_three_a_day():
    clock = f.Clock(_bxl(2026, 12, 8, 7, 50))
    r = f.runner("live", api=f.FakeApi(), clock=clock)
    # First 2 records migrated in an earlier partial sweep
    first_two = [f.legacy_record("held", symbol=f"P{i}", created=_bxl(2026, 12, 1 + i, 8, 0)) for i in range(2)]
    r.sweep(PassResult())
    # Now 3 more legacy records remain (as if a crash interrupted mid-migration)
    rest = [f.legacy_record("held", symbol=f"P{i}", created=_bxl(2026, 12, 1 + i, 8, 0)) for i in range(2, 5)]
    r.sweep(PassResult())
    all_recs = first_two + rest
    days = [st.parse_iso(st.load(x["id"])["telegram"]["deliver_after"]).astimezone(BXL).date().isoformat() for x in all_recs]
    assert days == ["2026-12-08", "2026-12-08", "2026-12-08", "2026-12-09", "2026-12-09"]


def test_migrated_record_wikipedia_title_uses_fixed_rule():
    clock = f.Clock(_bxl(2026, 12, 8, 7, 50))
    aptos_page = {
        "canonical": "Aptos (blockchain)",
        "type": "standard",
        "description": "Layer 1 blockchain",
        "extract": "Aptos is a Layer 1 proof-of-stake blockchain.",
    }
    r = f.runner("live", api=f.FakeApi(), clock=clock)
    r.d.fetch_wiki = lambda t: aptos_page if t == "Aptos (blockchain)" else None
    prop = f.coin_proposal()
    prop["wikipedia_title"] = "Aptos (blockchain)"
    rec = f.legacy_record("held", symbol="APT", coingecko_id="aptos", name="Aptos",
                          created=_bxl(2026, 12, 1, 8, 0), proposal=prop)
    r.sweep(PassResult())
    loaded = st.load(rec["id"])
    assert loaded["state"] == "proposed"
    assert loaded["proposal"]["wikipedia_title"] == "Aptos (blockchain)"
    assert "wikipedia-ok" in loaded["validation"]["flags"]

