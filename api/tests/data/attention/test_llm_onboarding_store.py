"""Proposal store: transitions, audit trail, restart safety, single send (AC-17, FR-7, FR-16)."""
from __future__ import annotations

from datetime import timedelta

import pytest

from api.data.attention import llm_onboarding_store as st
from api.data.attention import onboarding_store
from api.tests.data.attention import llm_onboarding_fakes as f
from api.tests.network_guard import deny_network


@pytest.fixture(autouse=True)
def _env(monkeypatch, isolated_cache):
    deny_network(monkeypatch)


def test_create_transition_history_and_log():
    now = f.NOON
    rec = st.create("coin", "QQQX", now=now, mode="shadow")
    assert rec["state"] == "proposed" and st.load(rec["id"]) == rec
    st.transition(rec, "sent", actor="system", reason="delivered", now=now)
    st.transition(rec, "approved", actor="owner", reason="approve", now=now + timedelta(minutes=1))
    again = st.load(rec["id"])
    assert [h["state"] for h in again["history"]] == ["proposed", "sent", "approved"]
    log = onboarding_store.read_log(now.date().isoformat())
    entries = [e for e in log.get("entries", []) if e.get("proposal") == rec["id"]]
    assert [e["state"] for e in entries] == ["proposed", "sent", "approved"]
    # no chat or user id is ever stored
    assert "chat" not in str(again).lower() and str(f.CHAT) not in str(again["history"])


def test_illegal_transition_refused():
    rec = st.create("coin", "QQQX", now=f.NOON, mode="live")
    with pytest.raises(st.TransitionError):
        st.transition(rec, "applied", actor="system", reason="skip", now=f.NOON)
    assert st.load(rec["id"])["state"] == "proposed"


def test_bad_id_never_touches_paths():
    with pytest.raises(ValueError):
        st._path("../../etc")
    assert st.load("not-an-id") is None


def test_open_for_and_blocking():
    rec = st.create("coin", "QQQX", now=f.NOON, mode="live")
    assert st.open_for("coin", "QQQX")["id"] == rec["id"]
    st.transition(rec, "invalid", actor="system", reason="V1", now=f.NOON)
    assert st.open_for("coin", "QQQX") is None


def test_restart_keeps_state_and_sends_once():
    api = f.FakeApi()
    r = f.runner("shadow", api=api)
    rec = st.create("coin", f.SYM, now=r.now(), mode="shadow", name=f.NAME)
    st.update(rec, proposal=f.coin_proposal(), validation={"passed": [], "flags": []})
    assert r.deliver(rec)
    # a "restarted" runner reads the same store and never sends again
    r2 = f.runner("shadow", api=api)
    assert not r2.deliver(st.load(rec["id"]))
    assert len(api.sent) == 1
    assert st.load(rec["id"])["telegram"]["message_id"] == api.sent[0][3]


def test_failed_send_stays_proposed_and_retries():
    api = f.FakeApi()
    api.fail_send = True
    r = f.runner("live", api=api)
    rec = st.create("coin", f.SYM, now=r.now(), mode="live", name=f.NAME)
    st.update(rec, proposal=f.coin_proposal(), validation={"passed": [], "flags": []})
    assert not r.deliver(rec)
    assert st.load(rec["id"])["state"] == "proposed"
    api.fail_send = False
    assert r.deliver(st.load(rec["id"]))


def test_utf8_round_trip_in_store():
    text = "Layer 1 – fast ’chain’ café"
    rec = st.create("coin", "QQQX", now=f.NOON, mode="live", name=text)
    raw = st._path(rec["id"]).read_bytes()
    assert text.encode("utf-8") in raw
    assert st.load(rec["id"])["name"] == text


def test_pause_and_requeue_flags():
    assert not st.paused()
    st.set_paused(True, f.NOON)
    assert st.paused()
    st.set_requeued({"coin": {"QQQX": "2026-12-08T00:00:00Z"}})
    assert st.requeued()["coin"]["QQQX"]


# --- requeued state (WP3 step 30, AC-A17) -------------------------------------------------------------------------

def test_requeued_is_terminal_and_not_blocking():
    assert "requeued" in st.STATES
    assert "requeued" in st.TERMINAL
    assert "requeued" not in st.BLOCKING
    assert "requeued" not in st.OPEN


@pytest.mark.parametrize("state", ["failed", "rejected", "expired", "held", "needs_naming"])
def test_requeue_transitions_from_each_open_state(state):
    rec = f.legacy_record(state, created=f.NOON)
    closed = st.close_requeued(rec, f.NOON + timedelta(minutes=5), actor="owner")
    assert closed["state"] == "requeued"
    assert st.load(rec["id"])["state"] == "requeued"
    assert st.load(rec["id"])["history"][-1]["state"] == "requeued"


def test_held_and_needs_naming_still_load():
    r_held = f.legacy_record("held", symbol="HLD1", created=f.NOON)
    r_nn = f.legacy_record("needs_naming", symbol="NNM1", created=f.NOON)
    assert st.load(r_held["id"])["state"] == "held"
    assert st.load(r_nn["id"])["state"] == "needs_naming"


def test_no_transition_value_contains_held_or_needs_naming():
    for src, targets in st.TRANSITIONS.items():
        assert "held" not in targets, f"{src} -> held still allowed"
        assert "needs_naming" not in targets, f"{src} -> needs_naming still allowed"


def test_held_and_needs_naming_lead_only_to_proposed_or_requeued():
    assert st.TRANSITIONS["held"] == {"proposed", "requeued"}
    assert st.TRANSITIONS["needs_naming"] == {"proposed", "requeued"}


def test_pair_is_a_known_kind_and_uses_the_symbol_as_subject():
    from datetime import datetime, timezone
    t0 = datetime(2026, 12, 12, 12, 0, tzinfo=timezone.utc)
    assert "pair" in st.KINDS
    rec = st.create("pair", "QQQX", now=t0, mode="live")
    assert rec["symbol"] == "QQQX"
    assert st.subject(rec) == "QQQX"
    assert st.records_for("pair", "QQQX")[0]["id"] == rec["id"]


def test_pair_record_has_the_same_states_and_blocks_like_a_coin():
    from datetime import datetime, timezone
    t0 = datetime(2026, 12, 12, 12, 0, tzinfo=timezone.utc)
    rec = st.create("pair", "QQQX", now=t0, mode="live")
    assert rec["state"] in st.BLOCKING and rec["state"] in st.OPEN
    st.transition(rec, "sent", actor="system", reason="delivered", now=t0)
    st.transition(rec, "approved", actor="owner", reason="ok", now=t0)
    st.transition(rec, "applied", actor="system", reason="written", now=t0)
    assert st.load(rec["id"])["state"] == "applied"
    assert st.open_for("pair", "QQQX") is None


def test_requeue_closes_a_pair_record():
    from datetime import datetime, timezone
    t0 = datetime(2026, 12, 12, 12, 0, tzinfo=timezone.utc)
    rec = st.create("pair", "QQQX", now=t0, mode="live")
    st.transition(rec, "sent", actor="system", reason="delivered", now=t0)
    st.transition(rec, "rejected", actor="owner", reason="wrong-market", now=t0)
    st.close_requeued(rec, now=t0)
    assert st.load(rec["id"])["state"] == "requeued"



