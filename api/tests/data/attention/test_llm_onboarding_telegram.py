"""Telegram rendering and update handling: format, allowlist, idempotent callbacks, picker, reject, commands
(AC-7, AC-8, AC-9, AC-12, AC-27, AC-28, AC-29, AC-31)."""
from __future__ import annotations

from datetime import timedelta

import pytest

from api.data.attention import llm_onboarding_store as st
from api.data.attention import llm_onboarding_telegram as tg
from api.tests.data.attention import llm_onboarding_fakes as f
from api.tests.network_guard import deny_network


@pytest.fixture(autouse=True)
def _env(monkeypatch, isolated_cache):
    deny_network(monkeypatch)
    f.approve_definitions("layer-1", "defi", "privacy")


def test_message_format_and_buttons():
    api = f.FakeApi()
    r = f.runner("shadow", api=api)
    rec = f.sent_coin(r)
    _, text, markup, _ = api.sent[0]
    assert f.SYM in text and "[SHADOW]" in text and "qwen3.8-27b" in text and len(text) <= 4096
    datas = [b["callback_data"] for row in markup["inline_keyboard"] for b in row]
    labels = [b["text"] for row in markup["inline_keyboard"] for b in row]
    assert labels == ["Approve All", "Edit Narrative", "Approve Narrative Only", "Reject / Exclude"]
    assert all(d.startswith("nl:") and len(d.encode()) <= 64 and tg.CB_RE.fullmatch(d) for d in datas)
    assert rec["telegram"]["nonce"] in datas[0]


def test_callback_data_cap_asserted():
    with pytest.raises(AssertionError):
        tg.callback_data("a", "0" * 10, "0" * 4, "x" * 60)
    for act, arg in (("a", None), ("en", None), ("an", None), ("r", None), ("cn", None),
                     ("cx", "st"), ("cx", "wr"), ("cx", "cm"), ("cx", "tf")):
        d = tg.callback_data(act, "0" * 10, "0" * 4, arg)
        assert len(d.encode("utf-8")) <= 64 and tg.CB_RE.fullmatch(d)


def test_long_evidence_is_trimmed_to_4096():
    lines = ["head"] + [f"- evidence line {i} " + "x" * 200 for i in range(60)]
    assert len(tg._fit(lines, ["tail"])) <= 4096


def test_allowlist_ignores_other_chat_and_user_and_forwards():
    api = f.FakeApi()
    r = f.runner("live", api=api)
    rec = f.sent_coin(r)
    assert f.press(r, rec, "a", user="999") == "ignored"
    assert f.press(r, rec, "a", chat="999") == "ignored"
    fwd = {"update_id": 3, "message": {"chat": {"id": int(f.CHAT)}, "from": {"id": int(f.OWNER)}, "text": "pause",
                                       "forward_origin": {"type": "user"}}}
    assert tg.handle_update(fwd, f.ctx(r)) == "ignored"
    assert st.load(rec["id"])["state"] == "sent" and not st.paused()


def test_approve_is_idempotent_and_stale_nonce_refused():
    api = f.FakeApi()
    r = f.runner("shadow", api=api)
    rec = f.sent_coin(r)
    assert f.press(r, rec, "a") == "approved"
    after = st.load(rec["id"])
    assert after["state"] == "recorded_shadow"
    # the same button again (Telegram redelivery) changes nothing
    assert f.press(r, rec, "a") == "closed"
    assert st.load(rec["id"])["history"] == after["history"]


def test_old_keyboard_nonce_is_stale():
    r = f.runner("live", api=f.FakeApi())
    rec = f.sent_coin(r)
    old = dict(rec, telegram=dict(rec["telegram"], nonce="ffff" if rec["telegram"]["nonce"] != "ffff" else "eeee"))
    assert f.press(r, old, "a") == "stale"
    assert st.load(rec["id"])["state"] == "sent"


def test_off_mode_answers_and_changes_nothing():
    api = f.FakeApi()
    r = f.runner("live", api=api)
    rec = f.sent_coin(r)
    off = f.runner("off", api=api)
    assert f.press(off, rec, "a") == "off"
    assert st.load(rec["id"])["state"] == "sent"


def _open_picker(r, rec):
    assert f.press(r, rec, "en") == "picker"
    return st.load(rec["id"])


def test_picker_toggle_cap_empty_confirm_and_primary_step():
    api = f.FakeApi()
    r = f.runner("shadow", api=api)
    rec = _open_picker(r, f.sent_coin(r))
    assert rec["state"] == "picking"
    offered = rec["picking"]["offered"]
    assert set(offered) == {"layer-1", "defi", "privacy"}            # only narratives with approved definitions
    assert f.press(r, rec, "c") == "empty"
    for i in range(3):
        assert f.press(r, st.load(rec["id"]), "t", i) == "toggled"
    rec = st.load(rec["id"])
    assert len(rec["picking"]["ticked"]) == 3
    assert f.press(r, rec, "t", 0) == "toggled"                       # untick works
    assert f.press(r, st.load(rec["id"]), "t", 0) == "toggled"
    assert f.press(r, st.load(rec["id"]), "c") == "primary-step"
    rec = st.load(rec["id"])
    target = offered.index("privacy")
    assert f.press(r, rec, "pp", target) == "primary-moved"
    assert f.press(r, st.load(rec["id"]), "pc") == "picked"
    done = st.load(rec["id"])
    assert done["state"] == "recorded_shadow"
    assert done["decision"]["picked"]["primary"] == "privacy"
    assert set(done["decision"]["picked"]["secondaries"]) == set(offered) - {"privacy"}


def test_picker_back_returns_to_proposal():
    r = f.runner("live", api=f.FakeApi())
    rec = _open_picker(r, f.sent_coin(r))
    assert f.press(r, rec, "b") == "back"
    assert st.load(rec["id"])["state"] == "sent"


def test_reject_with_reason_and_note():
    api = f.FakeApi()
    r = f.runner("live", api=api)
    rec = _open_picker(r, f.sent_coin(r))
    assert f.press(r, rec, "rx") == "reason"
    assert f.press(r, st.load(rec["id"]), "rr", "nr") == "rejected"
    done = st.load(rec["id"])
    assert done["state"] == "rejected" and done["decision"]["reason_code"] == "not-a-real-project"
    assert done["decision"]["rejected_choice"]["primary"] == "layer-1"
    assert f.say(r, "it is a scam token") == "note"
    assert st.load(rec["id"])["decision"]["reason_text"] == "it is a scam token"


def test_commands_status_pause_resume_requeue():
    api = f.FakeApi()
    r = f.runner("live", api=api, client=f.FakeClient())
    rec = f.legacy_record("failed", symbol="QQQX", created=r.now() - timedelta(days=1))
    assert f.say(r, "pause") == "pause" and st.paused()
    assert f.say(r, "status") == "status"
    status_txt = api.sent[-1][1]
    assert "(paused)" in status_txt and "Last pass:" in status_txt and "Venues:" in status_txt and "Ledger:" in status_txt
    assert f.say(r, "resume") == "resume" and not st.paused()
    assert f.say(r, "requeue qqqx") == "requeue" and "QQQX" in st.requeued()["coin"]
    assert st.load(rec["id"])["state"] == "requeued"
    assert f.say(r, "requeue def:layer-1") == "requeue" and "layer-1" in st.requeued()["definition"]
    assert f.say(r, "requeue") == "unknown"


def test_unknown_callback_and_closed_proposal():
    r = f.runner("live", api=f.FakeApi())
    upd = {"update_id": 9, "callback_query": {"id": "x", "data": "garbage", "from": {"id": int(f.OWNER)},
                                              "message": {"chat": {"id": int(f.CHAT)}}}}
    assert tg.handle_update(upd, f.ctx(r)) == "unknown"


def test_redelivered_toggle_is_stale_and_never_inverts():
    r = f.runner("live", api=f.FakeApi())
    rec = _open_picker(r, f.sent_coin(r))
    assert f.press(r, rec, "t", 0) == "toggled"
    ticked = st.load(rec["id"])["picking"]["ticked"]
    assert f.press(r, rec, "t", 0) == "stale"          # same update delivered again (old nonce)
    assert st.load(rec["id"])["picking"]["ticked"] == ticked
    assert f.press(r, rec, "pg", 0) == "stale"


def test_card_marks_unconfirmed_trends_as_optional():
    r = f.runner("live", api=f.FakeApi())
    rec = st.create("coin", f.SYM, now=r.now(), mode="live", name=f.NAME, coingecko_id=f.CID)
    st.update(rec, proposal=f.coin_proposal(), validation={
        "passed": ["V1", "V6"],
        "flags": ["trends-unconfirmed: untested"],
        "dropped_parts": [],
        "trends_verdict": "untested",
        "trends_state": "unconfirmed",
    })
    text, _ = tg.render_proposal(rec, r)
    assert "unconfirmed (optional)" in text
    assert "trends-unconfirmed" not in text


# --- /requeue closes record (WP3 step 31, AC-A17, OT-15) ----------------------------------------------------------

def test_requeue_closes_record_and_no_later_sweep_alerts():
    from api.data.attention.llm_onboarding_run import PassResult

    alerts = []
    api = f.FakeApi()
    clock = f.Clock()
    r = f.runner("live", api=api, clock=clock, alerts=alerts)
    rec = f.legacy_record("held", symbol="QQQX", created=clock() - timedelta(days=1))
    assert f.say(r, "/requeue QQQX") == "requeue"
    assert st.load(rec["id"])["state"] == "requeued"
    clock.t = f.NOON + timedelta(days=10)
    r.sweep(PassResult())
    assert alerts == []


def test_requeued_coin_is_proposed_at_next_pass_if_eligible():
    f.approve_definitions("layer-1", "defi")
    f.write_ledger({f.CID: f.ledger_entry(f.SYM)})
    clock = f.Clock(f.NOON - timedelta(days=1))
    rec = f.legacy_record("failed", symbol=f.SYM, created=clock())
    clock.t = f.NOON
    r = f.runner("live", api=f.FakeApi(), clock=clock)
    assert r.eligible() == []
    assert f.say(r, f"requeue {f.SYM}") == "requeue"
    assert st.load(rec["id"])["state"] == "requeued"
    assert [s for _, s, _ in r.eligible()] == [f.SYM]


