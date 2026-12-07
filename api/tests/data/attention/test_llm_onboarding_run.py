"""Daily pass: feature switch, eligibility, definitions/keywords first, quiet hours, expiry, held, budget stops
(AC-1, AC-13, AC-17, AC-21, AC-23 proposal half, AC-26)."""
from __future__ import annotations

from datetime import datetime, timedelta, timezone

import pytest

from api.data.attention import llm_onboarding_store as st
from api.data.attention.llm_client import LlmResult
from api.tests.data.attention import llm_onboarding_fakes as f
from api.tests.network_guard import deny_network


@pytest.fixture(autouse=True)
def _env(monkeypatch, isolated_cache):
    deny_network(monkeypatch)


# --- feature switch ------------------------------------------------------------------------------------------------

def test_mode_off_does_nothing():
    client = f.FakeClient()
    r = f.runner("off", client=client)
    res = r.run_daily()
    assert not res.ran and res.reason == "mode off" and client.calls == [] and st.all_records() == []


def test_paused_does_nothing():
    st.set_paused(True, f.NOON)
    client = f.FakeClient()
    res = f.runner("live", client=client).run_daily()
    assert res.reason == "paused" and client.calls == []


def test_missing_model_alerts_and_makes_no_proposals():
    alerts = []
    client = f.FakeClient(availability="missing")
    res = f.runner("shadow", client=client, alerts=alerts).run_daily()
    assert res.reason == "no provider" and client.calls == [] and st.all_records() == []
    assert any("missing" in a for a in alerts) and any("no LLM provider" in a for a in alerts)


# --- eligibility (FR-1) --------------------------------------------------------------------------------------------

def test_eligible_needs_definitions_member_normal_unplaced():
    f.write_ledger({
        "qqqx-protocol": f.ledger_entry("QQQX", first_seen="2026-11-05"),
        "aaa-old": f.ledger_entry("AAAX", first_seen="2026-10-01"),
        "watch-coin": f.ledger_entry("WWWX", state="watching"),
        "stable-coin": f.ledger_entry("SSSX", cls="stablecoin"),
        "bitcoin": f.ledger_entry("BTC"),                 # already placed by the owner
    })
    r = f.runner("live")
    assert r.eligible() == []                              # no approved definitions yet
    f.approve_definitions("layer-1", "defi")
    assert [s for _, s, _ in r.eligible()] == ["AAAX", "QQQX"]   # oldest membership first


def test_eligible_cap_and_blocking():
    f.approve_definitions("layer-1")
    f.write_ledger({f"coin-{i}": f.ledger_entry(f"C{i}XX", first_seen=f"2026-11-0{i}") for i in range(1, 6)})
    r = f.runner("live", max_coins_per_day=2)
    assert [s for _, s, _ in r.eligible()] == ["C1XX", "C2XX"]
    rec = st.create("coin", "C1XX", now=r.now(), mode="live")
    st.transition(rec, "invalid", actor="system", reason="V1", now=r.now())   # created today: uses a slot
    assert [s for _, s, _ in r.eligible()] == ["C2XX"]
    st.create("coin", "C2XX", now=r.now(), mode="live")                     # blocking (proposed)
    assert [s for _, s, _ in r.eligible()] == []


def test_rejected_coin_blocked_until_requeue():
    f.approve_definitions("layer-1")
    f.write_ledger({"qqqx-protocol": f.ledger_entry("QQQX")})
    day1 = f.Clock(f.NOON - timedelta(days=3))
    r = f.runner("live", clock=day1)
    rec = st.create("coin", "QQQX", now=day1(), mode="live")
    st.transition(rec, "sent", actor="system", reason="x", now=day1())
    st.transition(rec, "rejected", actor="owner", reason="other", now=day1())
    r2 = f.runner("live")
    assert r2.eligible() == []
    st.set_requeued({"coin": {"QQQX": st.now_iso(f.NOON - timedelta(hours=1))}})
    assert [s for _, s, _ in r2.eligible()] == ["QQQX"]


# --- definitions (FR-20) and keywords (FR-21) ----------------------------------------------------------------------

DEF_OK = {"schema": "llm-narrative-definition-v1", "narrative_id": "layer-1",
          "definition": "Base blockchains that run their own consensus and apps.",
          "evidence": [{"source": "coingecko", "symbol": "SOL", "quote": "a fast base blockchain"}]}


def test_definitions_come_first_and_store_a_proposal(monkeypatch):
    f.write_ledger({"solana": f.ledger_entry("SOL")})
    client = f.FakeClient([DEF_OK])
    api = f.FakeApi()
    r = f.runner("shadow", client=client, api=api)
    monkeypatch.setattr(r.d, "fetch_detail", lambda cid: {"description": "Solana is a fast base blockchain.",
                                                          "categories": ["Layer 1 (L1)"]})
    monkeypatch.setattr(r, "names", lambda: {"layer-1": "Layer 1"})
    res = r.run_daily()
    assert client.calls and client.calls[0][0] == "definition"
    recs = st.records_for("definition", "layer-1")
    assert len(recs) == 1 and recs[0]["state"] == "sent" and recs[0]["id"] in res.sent
    assert "Layer 1" in api.sent[0][1]


def test_definition_redraft_limit_excludes_and_alerts(monkeypatch):
    alerts = []
    r = f.runner("shadow", client=f.FakeClient(), alerts=alerts, definition_redraft_limit=1)
    monkeypatch.setattr(r, "names", lambda: {"layer-1": "Layer 1"})
    for _ in range(2):
        rec = st.create("definition", "layer-1", now=r.now() - timedelta(days=1), mode="shadow")
        st.transition(rec, "sent", actor="system", reason="x", now=r.now() - timedelta(days=1))
        st.transition(rec, "rejected", actor="owner", reason="too-vague", now=r.now() - timedelta(days=1))
    r.run_daily()
    assert any("rejected more than 1" in a for a in alerts)
    assert r.d.client.calls == []


def test_budget_stop_ends_the_pass(monkeypatch):
    f.write_ledger({"solana": f.ledger_entry("SOL")})
    client = f.FakeClient([LlmResult(ok=False, error="neuron-cap")])
    r = f.runner("live", client=client)
    monkeypatch.setattr(r.d, "fetch_detail", lambda cid: {"description": "Solana is fast.", "categories": []})
    monkeypatch.setattr(r, "names", lambda: {"layer-1": "Layer 1", "defi": "DeFi"})
    res = r.run_daily()
    assert res.reason == "neuron-cap" and len(client.calls) == 1


def test_invalid_answer_recorded_never_sent(monkeypatch):
    f.write_ledger({"solana": f.ledger_entry("SOL")})
    bad = dict(DEF_OK, definition="short")
    api = f.FakeApi()
    r = f.runner("live", client=f.FakeClient([bad]), api=api)
    monkeypatch.setattr(r.d, "fetch_detail", lambda cid: {"description": "Solana is a fast base blockchain.",
                                                          "categories": []})
    monkeypatch.setattr(r, "names", lambda: {"layer-1": "Layer 1"})
    r.run_daily()
    rec = st.records_for("definition", "layer-1")[0]
    assert rec["state"] == "invalid" and api.sent == []


# --- quiet hours (AC-26) and expiry --------------------------------------------------------------------------------

@pytest.mark.parametrize("utc, expected_local", [
    (datetime(2026, 12, 8, 23, 30, tzinfo=timezone.utc), (2026, 12, 9, 8)),   # winter, after midnight Brussels
    (datetime(2026, 7, 8, 21, 30, tzinfo=timezone.utc), (2026, 7, 9, 8)),     # summer (CEST), 23:30 local
    (datetime(2026, 3, 29, 0, 30, tzinfo=timezone.utc), (2026, 3, 29, 8)),    # DST switch night
])
def test_quiet_hours_queue_until_delivery_time(utc, expected_local):
    from api.data.telegram_notifier import BRUSSELS_TZ
    api = f.FakeApi()
    clock = f.Clock(utc)
    r = f.runner("live", api=api, clock=clock)
    rec = st.create("coin", f.SYM, now=utc, mode="live", name=f.NAME)
    st.update(rec, proposal=f.coin_proposal(), validation={"passed": [], "flags": []})
    assert not r.deliver(rec) and api.sent == []
    due = st.parse_iso(st.load(rec["id"])["telegram"]["deliver_after"]).astimezone(BRUSSELS_TZ)
    assert (due.year, due.month, due.day, due.hour) == expected_local
    clock.t = due.astimezone(timezone.utc) + timedelta(minutes=1)
    assert r.deliver(st.load(rec["id"])) and len(api.sent) == 1


def test_expiry_sweep():
    api = f.FakeApi()
    clock = f.Clock()
    r = f.runner("live", api=api, clock=clock)
    rec = f.sent_coin(r)
    clock.t = f.NOON + timedelta(days=r.s.expiry_days, minutes=1)
    r.run_daily()
    assert st.load(rec["id"])["state"] == "expired"
    assert any("expired" in e[2] for e in api.edits)


def test_held_recheck_then_needs_naming():
    alerts = []
    clock = f.Clock()
    r = f.runner("live", clock=clock, alerts=alerts, trends="untested")
    rec = st.create("coin", f.SYM, now=r.now(), mode="live", name=f.NAME, coingecko_id=f.CID)
    st.update(rec, proposal=f.coin_proposal(), validation={"passed": [], "flags": []})
    st.transition(rec, "held", actor="system", reason="trends", now=r.now(), held_since=st.now_iso(r.now()))
    r.sweep(type("R", (), {"sent": []})())
    assert st.load(rec["id"])["state"] == "held"
    clock.t = f.NOON + timedelta(days=r.s.trends_hold_days)
    r.sweep(type("R", (), {"sent": []})())
    assert st.load(rec["id"])["state"] == "needs_naming" and any("Needs naming" in a for a in alerts)


def test_held_recheck_confirmed_is_delivered():
    api = f.FakeApi()
    r = f.runner("live", api=api, trends="use-term")
    rec = st.create("coin", f.SYM, now=r.now(), mode="live", name=f.NAME, coingecko_id=f.CID)
    st.update(rec, proposal=f.coin_proposal(), validation={"passed": [], "flags": []})
    st.transition(rec, "held", actor="system", reason="trends", now=r.now(), held_since=st.now_iso(r.now()))
    r.sweep(type("R", (), {"sent": []})())
    assert st.load(rec["id"])["state"] == "sent" and len(api.sent) == 1
