"""Daily pass: feature switch, eligibility, definitions/keywords first, quiet hours, expiry, held, budget stops
(AC-1, AC-13, AC-17, AC-21, AC-23 proposal half, AC-26)."""
from __future__ import annotations

from datetime import datetime, timedelta, timezone

import pytest

from api.data.attention import llm_onboarding_store as st
from api.data.attention.llm_client import LlmResult
from api.data.attention.llm_onboarding_run import PassResult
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
    # Rewritten in place (step 32): held records migrate to proposed with cohort deliver_after, never needs_naming
    alerts = []
    clock = f.Clock()
    r = f.runner("live", clock=clock, alerts=alerts, trends="untested")
    rec = f.legacy_record("held", created=r.now() - timedelta(days=1))
    r.sweep(PassResult())
    loaded = st.load(rec["id"])
    assert loaded["state"] == "proposed"
    assert loaded["telegram"]["deliver_after"] is not None
    assert alerts == []


def test_held_recheck_confirmed_is_delivered():
    # Rewritten in place (step 32): held record migrates to proposed and is delivered at its cohort 08:00 Brussels time
    from api.data.telegram_notifier import BRUSSELS_TZ

    api = f.FakeApi()
    clock = f.Clock(datetime(2026, 12, 8, 7, 50, tzinfo=BRUSSELS_TZ).astimezone(timezone.utc))
    r = f.runner("live", api=api, clock=clock, trends="use-term")
    rec = f.legacy_record("held", created=clock() - timedelta(days=1))
    r.sweep(PassResult())
    assert st.load(rec["id"])["state"] == "proposed" and api.sent == []
    clock.t = datetime(2026, 12, 8, 8, 0, tzinfo=BRUSSELS_TZ).astimezone(timezone.utc)
    r.sweep(PassResult())
    assert st.load(rec["id"])["state"] == "sent" and len(api.sent) == 1


# --- pass result, run outcomes, no_client (WP1 step 7, AC-A1) -----------------------------------------------------

def test_pass_result_skip_stop_note_derive_counts():
    from api.data.attention.llm_onboarding_record import K
    from api.data.attention.llm_onboarding_run import PassResult
    res = PassResult()
    res.stop(K.run_no_client)
    assert res.stops == ["run:no_client"]
    assert res.counts == {"checked": 0, "created": 0, "sent": 0, "queued": 0, "held": 0, "invalid": 0}
    assert res.skip_counts == {}


def test_run_outcome_keys_for_mode_off_paused_no_provider():
    r_off = f.runner("off", client=f.FakeClient())
    res_off = r_off.run_daily()
    assert res_off.outcome == "mode_off" and "run:mode_off" in res_off.stops

    st.set_paused(True, f.NOON)
    res_paused = f.runner("live", client=f.FakeClient()).run_daily()
    assert res_paused.outcome == "paused" and "run:paused" in res_paused.stops
    st.set_paused(False, f.NOON)

    res_no_prov = f.runner("shadow", client=f.FakeClient(availability="missing")).run_daily()
    assert res_no_prov.outcome == "no_provider" and "run:no_provider" in res_no_prov.stops


def test_run_no_client_is_recorded_not_silent():
    r = f.runner("live", client=None)
    res = r.run_daily()
    assert res.ran
    assert "run:no_client" in res.stops


def test_pass_result_reason_strings_are_kept():
    assert f.runner("off", client=f.FakeClient()).run_daily().reason == "mode off"
    st.set_paused(True, f.NOON)
    assert f.runner("live", client=f.FakeClient()).run_daily().reason == "paused"
    st.set_paused(False, f.NOON)
    assert f.runner("shadow", client=f.FakeClient(availability="missing")).run_daily().reason == "no provider"


def test_bare_run_daily_runs_a_normal_pass_without_a_ledger_day():
    r = f.runner("live", client=f.FakeClient())
    res = r.run_daily()
    assert res.ran


# --- skip branch map, delivery key mapping, note_key with rec_id (WP1 step 9, AC-A1) ------------------------------

def test_note_key_with_rec_id_fills_delivery():
    from api.data.attention.llm_onboarding_record import K
    from api.data.attention.llm_onboarding_run import PassResult
    res = PassResult()
    res.note_key(K.deliver_new, rec_id="r1")
    assert res.delivery == {"r1": "deliver:new"}
    res2 = PassResult()
    res2.note_key(K.deliver_new)
    assert res2.delivery == {}


def test_coin_delivery_outcome_follows_the_deliver_key():
    from api.data.attention.llm_onboarding_record import K
    from api.data.attention.llm_onboarding_run import PassResult

    assert K.COIN_DELIVERY == {
        "deliver:new": "coin:sent",
        "deliver:queued_quiet": "coin:queued_quiet",
        "deliver:not_due": "coin:not_due",
        "deliver:no_telegram": "coin:no_telegram",
        "deliver:send_failed": "coin:send_failed",
    }
    assert "deliver:not_proposed" not in K.COIN_DELIVERY

    def _run_one_coin(r, *, due_future: bool = False):
        f.approve_definitions("layer-1", "defi")
        f.write_ledger({f.CID: f.ledger_entry(f.SYM)})
        r.d.fetch_detail = lambda cid: {"name": f.NAME, "description": "Qqqx is a Layer 1 blockchain for apps",
                                        "categories": ["Layer 1 (L1)"]}
        res = PassResult()
        if due_future:
            orig_deliver = r.deliver

            def _pre_due(rec, res=None):
                st.update(rec, telegram={**rec["telegram"], "deliver_after": st.now_iso(r.now() + timedelta(hours=2))})
                return orig_deliver(rec, res=res)

            r.deliver = _pre_due
        r.coins(res)
        return res

    # 1. deliver:new -> coin:sent
    r1 = f.runner("live", client=f.FakeClient([f.coin_proposal()]), api=f.FakeApi())
    res1 = _run_one_coin(r1)
    assert any(v == "deliver:new" for v in res1.delivery.values())
    assert any(c["outcome"] == "coin:sent" for c in res1.candidates)

    # 2. deliver:queued_quiet -> coin:queued_quiet
    st.all_records()
    quiet_clock = f.Clock(datetime(2026, 12, 8, 23, 30, tzinfo=timezone.utc))
    r2 = f.runner("live", client=f.FakeClient([f.coin_proposal()]), api=f.FakeApi(), clock=quiet_clock)
    rec_q = st.create("coin", "Q2", now=quiet_clock(), mode="live", name="Q2")
    st.update(rec_q, proposal=f.coin_proposal(), validation={"passed": [], "flags": []})
    res2 = PassResult()
    assert not r2.deliver(rec_q, res=res2)
    assert res2.delivery[rec_q["id"]] == "deliver:queued_quiet"
    assert K.COIN_DELIVERY[res2.delivery[rec_q["id"]]] == "coin:queued_quiet"

    # 3. deliver:not_due -> coin:not_due
    res3 = PassResult()
    assert not r2.deliver(st.load(rec_q["id"]), res=res3)
    assert res3.delivery[rec_q["id"]] == "deliver:not_due"
    assert K.COIN_DELIVERY[res3.delivery[rec_q["id"]]] == "coin:not_due"

    # 4. deliver:no_telegram -> coin:no_telegram
    r4 = f.runner("live", api=None)
    r4.d.api = None
    rec4 = st.create("coin", "Q4", now=r4.now(), mode="live", name="Q4")
    st.update(rec4, proposal=f.coin_proposal(), validation={"passed": [], "flags": []})
    res4 = PassResult()
    assert not r4.deliver(rec4, res=res4)
    assert res4.delivery[rec4["id"]] == "deliver:no_telegram"
    assert K.COIN_DELIVERY[res4.delivery[rec4["id"]]] == "coin:no_telegram"

    # 5. deliver:send_failed -> coin:send_failed
    bad_api = f.FakeApi()
    bad_api.fail_send = True
    r5 = f.runner("live", api=bad_api)
    rec5 = st.create("coin", "Q5", now=r5.now(), mode="live", name="Q5")
    st.update(rec5, proposal=f.coin_proposal(), validation={"passed": [], "flags": []})
    res5 = PassResult()
    assert not r5.deliver(rec5, res=res5)
    assert res5.delivery[rec5["id"]] == "deliver:send_failed"
    assert K.COIN_DELIVERY[res5.delivery[rec5["id"]]] == "coin:send_failed"

    # 6. deliver:not_proposed is noted in delivery, never mapped in K.COIN_DELIVERY
    st.transition(rec5, "invalid", actor="system", reason="x", now=r5.now())
    res6 = PassResult()
    assert not r5.deliver(st.load(rec5["id"]), res=res6)
    assert res6.delivery[rec5["id"]] == "deliver:not_proposed"


def test_pair_delivery_is_a_separate_map_and_coin_delivery_keeps_its_five_entries():
    from api.data.attention.llm_onboarding_record import K

    assert len(K.COIN_DELIVERY) == 5
    assert K.PAIR_DELIVERY == {"deliver:pair_new": "coin:pair_sent"}


def test_skip_branch_map_each_branch_forced_once(monkeypatch):
    from api.data.attention.llm_onboarding_run import PassResult

    # 1. coin:no_allowed_narratives
    r = f.runner("live")
    res = PassResult()
    assert r.eligible(res=res) == []
    assert res.skip_counts.get("coin:no_allowed_narratives") == 1

    # 2. coin:ledger_missing
    f.approve_definitions("layer-1", "defi")
    res = PassResult()
    assert r.eligible(res=res) == []
    assert res.skip_counts.get("coin:ledger_missing") == 1

    # 3. eligibility per-coin rules
    f.write_ledger({
        "c-watch": f.ledger_entry("WCH", state="watching"),
        "c-unk": f.ledger_entry("UNK", cls="unknown"),
        "c-stab": f.ledger_entry("STB", cls="stablecoin"),
        "c-btc": f.ledger_entry("BTC"),
        "c-held": f.ledger_entry("HLD"),
        "c-today": f.ledger_entry("TDY"),
        "c-exp": f.ledger_entry("EXP"),
        "c-ok1": f.ledger_entry("OK1", first_seen="2026-10-01"),
        "c-ok2": f.ledger_entry("OK2", first_seen="2026-10-02"),
    })
    f.legacy_record("held", symbol="HLD", created=r.now() - timedelta(days=2))
    rec_t = st.create("coin", "TDY", now=r.now(), mode="live")
    st.transition(rec_t, "invalid", actor="system", reason="V1", now=r.now())
    for d in (4, 3):
        rec_e = st.create("coin", "EXP", now=r.now() - timedelta(days=d), mode="live")
        st.transition(rec_e, "sent", actor="system", reason="s", now=r.now() - timedelta(days=d))
        st.transition(rec_e, "expired", actor="system", reason="e", now=r.now() - timedelta(days=d))

    r_cap = f.runner("live", max_coins_per_day=2)  # 1 already created today (TDY) -> 1 slot left -> OK2 and UNK hit daily_cap
    res = PassResult()
    got = r_cap.eligible(res=res)
    assert [s for _, s, _ in got] == ["OK1"]
    assert res.skip_counts.get("coin:not_member:watching") == 1
    assert "coin:class_unknown" not in res.skip_counts
    assert "coin:class_card" not in res.skip_counts
    assert res.skip_counts.get("coin:class_stablecoin") == 1
    assert res.skip_counts.get("coin:already_placed") == 1
    assert res.skip_counts.get("coin:blocking_held") == 1
    assert res.skip_counts.get("coin:attempted_today") == 1
    assert res.skip_counts.get("coin:expired_twice") == 1
    assert res.skip_counts.get("coin:daily_cap") == 2

    # Second forced case: 3 slots -> OK1, OK2, UNK all survive cap; UNK emits coin:class_card
    r_wide = f.runner("live", max_coins_per_day=4)
    res_wide = PassResult()
    got_wide = r_wide.eligible(res=res_wide)
    assert [s for _, s, _ in got_wide] == ["OK1", "OK2", "UNK"]
    assert res_wide.skip_counts.get("coin:class_card") == 1
    assert "coin:daily_cap" not in res_wide.skip_counts

    # 4. stage stop key
    client = f.FakeClient([LlmResult(ok=False, error="budget-exhausted")])
    r_stop = f.runner("live", client=client)
    monkeypatch.setattr(r_stop, "_members", lambda nid: [{"symbol": "SOL", "description": "Solana is fast.", "categories": []}])
    monkeypatch.setattr(r_stop, "names", lambda: {"ai": "AI"})
    res_stop = PassResult()
    stop = r_stop.definitions(res_stop)
    assert stop == "budget-exhausted"
    assert "stop:budget" in res_stop.stops


# --- central error conversion (WP1 step 11, AC-A1, AC-A14) --------------------------------------------------------

def test_run_error_writes_record_and_one_alert(monkeypatch):
    from api.data.attention import llm_onboarding_record as rec_mod

    alerts = []
    r = f.runner("live", client=f.FakeClient(), alerts=alerts)

    def boom(res):
        raise RuntimeError("boom")

    monkeypatch.setattr(r, "definitions", boom)
    res = r.run_daily()
    assert res.outcome == "error"
    assert "run:error:RuntimeError" in res.stops
    assert len([a for a in alerts if "RuntimeError" in a]) == 1
    doc = rec_mod.read_record()
    assert doc["last"] is not None
    assert doc["last"]["outcome"] == "error"
    assert "run:error:RuntimeError" in doc["last"]["stops"]


# --- record written for every pass outcome & sweep outcomes (WP1 step 13, AC-A1) ----------------------------------

def test_every_run_outcome_writes_exactly_one_record(monkeypatch):
    from api.data.attention import llm_onboarding_record as rec_mod

    # 1. mode_off
    f.runner("off", client=f.FakeClient()).run_daily()
    doc = rec_mod.read_record()
    assert len(doc["history"]) == 1 and doc["last"]["outcome"] == "mode_off"

    # 2. paused
    st.set_paused(True, f.NOON)
    f.runner("live", client=f.FakeClient()).run_daily()
    st.set_paused(False, f.NOON)
    doc = rec_mod.read_record()
    assert len(doc["history"]) == 2 and doc["last"]["outcome"] == "paused"

    # 3. no_provider
    f.runner("shadow", client=f.FakeClient(availability="missing")).run_daily()
    doc = rec_mod.read_record()
    assert len(doc["history"]) == 3 and doc["last"]["outcome"] == "no_provider"

    # 4. ran (even on a day with no work)
    f.runner("live", client=f.FakeClient()).run_daily()
    doc = rec_mod.read_record()
    assert len(doc["history"]) == 4 and doc["last"]["outcome"] == "ran"

    # 5. error
    r_err = f.runner("live", client=f.FakeClient())
    monkeypatch.setattr(r_err, "definitions", lambda res: (_ for _ in ()).throw(ValueError("bad")))
    r_err.run_daily()
    doc = rec_mod.read_record()
    assert len(doc["history"]) == 5 and doc["last"]["outcome"] == "error"

    # 6. ledger_stale
    f.runner("live", client=f.FakeClient()).run_daily(ledger_day="2026-12-07", ledger_stale=True)
    doc = rec_mod.read_record()
    assert len(doc["history"]) == 6 and doc["last"]["outcome"] == "ledger_stale"

    # 7. ledger_not_ready
    f.runner("live", client=f.FakeClient()).run_daily(ledger_day=None, ledger_not_ready=True)
    doc = rec_mod.read_record()
    assert len(doc["history"]) == 7 and doc["last"]["outcome"] == "ledger_not_ready"


def test_pass_sweep_outcomes_are_in_the_pass_record():
    from api.data.attention import llm_onboarding_record as rec_mod

    api = f.FakeApi()
    clock = f.Clock()
    r = f.runner("live", api=api, clock=clock)
    rec = f.sent_coin(r)
    clock.t = f.NOON + timedelta(days=r.s.expiry_days, minutes=1)
    r.run_daily()
    doc = rec_mod.read_record()
    assert doc["last"] is not None
    assert doc["last"]["skip_counts"].get("sweep:expired") == 1


# --- deliver_after window 23:00 to 08:00 Brussels (WP2 step 21, SG-11, D11, AC-A14, AC-A7) ------------------------

@pytest.mark.parametrize("hh, mm", [(0, 0), (7, 30), (7, 59)])
def test_deliver_after_before_0800_is_0800_same_day(hh, mm):
    from api.data.telegram_notifier import BRUSSELS_TZ

    now = datetime(2026, 12, 8, hh, mm, tzinfo=BRUSSELS_TZ).astimezone(timezone.utc)
    r = f.runner("live", clock=f.Clock(now))
    later = r.deliver_after()
    assert later is not None
    local = later.astimezone(BRUSSELS_TZ)
    assert (local.year, local.month, local.day, local.hour, local.minute) == (2026, 12, 8, 8, 0)


@pytest.mark.parametrize("hh, mm", [(8, 0), (22, 59)])
def test_deliver_after_at_0800_is_creation(hh, mm):
    from api.data.telegram_notifier import BRUSSELS_TZ

    now = datetime(2026, 12, 8, hh, mm, tzinfo=BRUSSELS_TZ).astimezone(timezone.utc)
    r = f.runner("live", clock=f.Clock(now))
    assert r.deliver_after() is None


@pytest.mark.parametrize("hh, mm", [(23, 0), (23, 59)])
def test_deliver_after_from_2300_is_0800_next_day(hh, mm):
    from api.data.telegram_notifier import BRUSSELS_TZ

    now = datetime(2026, 12, 8, hh, mm, tzinfo=BRUSSELS_TZ).astimezone(timezone.utc)
    r = f.runner("live", clock=f.Clock(now))
    later = r.deliver_after()
    assert later is not None
    local = later.astimezone(BRUSSELS_TZ)
    assert (local.year, local.month, local.day, local.hour, local.minute) == (2026, 12, 9, 8, 0)


@pytest.mark.parametrize("day, hh, mm, expected_day", [
    ((2026, 3, 28), 23, 30, (2026, 3, 29)),
    ((2026, 3, 29), 7, 50, (2026, 3, 29)),
    ((2026, 10, 24), 23, 30, (2026, 10, 25)),
    ((2026, 10, 25), 7, 50, (2026, 10, 25)),
])
def test_deliver_after_at_dst_change(day, hh, mm, expected_day):
    from api.data.telegram_notifier import BRUSSELS_TZ

    now = datetime(day[0], day[1], day[2], hh, mm, tzinfo=BRUSSELS_TZ).astimezone(timezone.utc)
    r = f.runner("live", clock=f.Clock(now))
    later = r.deliver_after()
    assert later is not None
    local = later.astimezone(BRUSSELS_TZ)
    assert (local.year, local.month, local.day, local.hour, local.minute) == (*expected_day, 8, 0)


# --- ledger_stale, ledger_day, attempt in record (WP2 step 22, AC-A14, AC-A1) -------------------------------------

def test_fallback_run_on_older_ledger_records_ledger_stale():
    from api.data.attention import llm_onboarding_record as rec_mod

    r = f.runner("live", client=f.FakeClient())
    res = r.run_daily(ledger_day="2026-12-07", ledger_stale=True, attempt=1)
    assert res.ran and res.outcome == "ledger_stale"
    doc = rec_mod.read_record()
    assert doc["last"]["outcome"] == "ledger_stale"
    assert doc["last"]["ledger_day"] == "2026-12-07"
    assert doc["last"]["ledger_stale"] is True
    assert doc["last"]["skip_counts"].get("run:ledger_stale") == 1


def test_record_carries_ledger_day_and_attempt():
    from api.data.attention import llm_onboarding_record as rec_mod

    r = f.runner("live", client=f.FakeClient())
    r.run_daily(ledger_day="2026-12-08", ledger_stale=False, attempt=2)
    doc = rec_mod.read_record()
    assert doc["last"]["ledger_day"] == "2026-12-08"
    assert doc["last"]["ledger_stale"] is False
    assert doc["last"]["attempt"] == 2


# --- Wikimedia gate integration in pass (WP4 step 38, AC-A9, AC-A1) -----------------------------------------------

def test_whole_pass_runs_under_pacer_zero(monkeypatch):
    from api.data.attention import llm_onboarding_bot as bot
    from api.data.attention import llm_onboarding_telegram as tg
    from api.data.attention import wikipedia

    seen = []
    monkeypatch.setattr(wikipedia, "set_hourly_cap", lambda n: seen.append(n), raising=True)
    r = f.runner("live", client=f.FakeClient(), api=f.FakeApi(), wikimedia_hourly_cap=250)
    r.run_daily()
    assert seen == [250]

    b = bot.Bot(runner=r, ctx=tg.Ctx(runner=r, api=r.d.api, chat_id=f.CHAT, owner_user_id=f.OWNER), pid=111)
    b.tick()
    assert seen[-1] == 250


def test_stop_gate_closed_is_noted_once_per_pass():
    from api.data.attention import llm_onboarding_record as rec_mod

    f.approve_definitions("layer-1", "defi")
    f.write_ledger({
        "c1": f.ledger_entry("C1XX", first_seen="2026-10-01"),
        "c2": f.ledger_entry("C2XX", first_seen="2026-10-02"),
    })
    p1 = {**f.coin_proposal(), "symbol": "C1XX", "coingecko_id": "c1", "wikipedia_title": "C1"}
    p2 = {**f.coin_proposal(), "symbol": "C2XX", "coingecko_id": "c2", "wikipedia_title": "C2"}
    r = f.runner("live", client=f.FakeClient([p1, p2]), api=f.FakeApi())
    r.d.fetch_detail = lambda cid: {"name": cid.upper(), "description": "Qqqx is a Layer 1 blockchain for apps", "categories": []}
    r.d.fetch_wiki = lambda title: None
    r.d.fetch_wiki_state = lambda title: "gate_closed"
    res = PassResult()
    r.coins(res)
    assert res.skip_counts.get("stop:gate_closed") == 1
    assert "stop:gate_closed" not in res.stops
    assert rec_mod.K.is_valid("stop:gate_closed")


def test_site_class_reads_the_overlay():
    from api.data.attention import llm_onboarding_overlay as ov
    f.write_ledger({"ov-coin": f.ledger_entry("OVCN", cls="unknown")})
    doc = ov.empty(ov.COIN_METADATA)
    doc["entries"]["OVCN"] = {
        "coin_id": "ov-coin",
        "class": {"value": "normal", "kind": "confirmed", "reason": "owner ok", "decided_by": "owner",
                  "decided_at": "2026-12-12T00:00:00Z"},
        "proposal_id": "p1",
        "decided_at": "2026-12-12T00:00:00Z",
    }
    assert ov.apply_all({ov.COIN_METADATA: doc}).ok
    r = f.runner("live")
    assert r.site_class("OVCN", "ov-coin") == "normal"







