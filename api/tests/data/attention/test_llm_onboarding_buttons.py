"""Telegram card actions: class confirm/exclude, Edit Narrative, Approve Narrative Only, Reject/Exclude, pair actions (AC-B6, AC-B9, OT-22)."""
from __future__ import annotations

import inspect
import json

import pytest

from api.data.attention import coin_class
from api.data.attention import llm_onboarding_overlay as ov
from api.data.attention import llm_onboarding_store as st
from api.data.attention import llm_onboarding_telegram as tg
from api.data.pair_trading import identity, sources
from api.tests.data.attention import llm_onboarding_fakes as f
from api.tests.network_guard import deny_network


@pytest.fixture(autouse=True)
def _env(monkeypatch, isolated_cache, tmp_path):
    deny_network(monkeypatch)
    monkeypatch.setattr(ov, "ROOT_OVERRIDE", tmp_path / "llm_onboarding")
    ov.reset_caches()
    src_copy = tmp_path / "sources.json"
    src_copy.write_text(sources.DEFAULT_PATH.read_text(encoding="utf-8"), encoding="utf-8")
    monkeypatch.setenv(sources.ENV, str(src_copy))
    ident_copy = tmp_path / "identity.json"
    ident_copy.write_text(json.dumps({"as_of": "2026-12-01", "status": "reviewed", "coins": {}, "references": {}}),
                          encoding="utf-8")
    monkeypatch.setenv(identity.ENV, str(ident_copy))
    identity._LOADED.clear()
    f.approve_definitions("layer-1", "defi", "privacy")
    yield tmp_path
    ov.reset_caches()
    identity._LOADED.clear()


def _enrichment() -> dict:
    return {
        "coin_id": f.CID,
        "symbol": f.SYM,
        "class": "normal",
        "coingecko_usd": 2.0,
        "defillama_slug": "qqqx-proto",
        "contracts": [{"chain": "ethereum", "address": "0xabc123", "origin": "coingecko", "verified": False}],
        "repos": [{"url": "https://github.com/qqqx/core", "origin": "coingecko", "verified": False}],
        "markets": [{
            "source_id": "binance-spot",
            "market": "QQQXUSDT",
            "kind": "spot",
            "quote": "USDT",
            "multiplier": 1,
            "status": "verified",
            "evidence": {"method": "venue-field", "ref": "exchangeInfo", "checked_at": "2026-12-08"},
            "listing_start": {"date": None, "at": None, "basis": "unknown"},
            "valid_from": None,
            "valid_to": None,
            "flags": [],
        }],
        "read_at": "2026-12-08T07:40:00Z",
    }


def _sent_coin(r, *, class_pending: bool = False, with_enrichment: bool = True) -> dict:
    rec = st.create("coin", f.SYM, now=r.now(), mode=r.s.mode, coingecko_id=f.CID, name=f.NAME,
                    member_since="2026-11-20", class_pending=class_pending)
    st.update(rec, proposal=f.coin_proposal(),
              validation={"passed": ["V1"], "flags": [], "dropped_parts": [], "trends_verdict": "use-term",
                          "trends_state": "confirmed"},
              enrichment=_enrichment() if with_enrichment else None)
    assert r.deliver(rec)
    return st.load(rec["id"])


def _sent_pair(r) -> dict:
    rec = st.create("pair", f.SYM, now=r.now(), mode=r.s.mode, coingecko_id=f.CID,
                    member_since="2026-11-20", proposal={"markets": _enrichment()["markets"]},
                    enrichment=_enrichment())
    assert r.deliver(rec)
    return st.load(rec["id"])


def test_confirm_normal_writes_the_class_to_coin_metadata_and_shows_the_full_card():
    api = f.FakeApi()
    r = f.runner("live", api=api)
    rec = _sent_coin(r, class_pending=True)
    assert f.press(r, rec, "cn") == "class-confirmed"
    meta = ov.read_approved(ov.COIN_METADATA)
    assert meta["entries"][f.SYM]["class"]["value"] == "normal"
    assert meta["entries"][f.SYM]["class"]["kind"] == "confirmed"
    after = st.load(rec["id"])
    assert after["state"] == "sent" and after["class_pending"] is False
    # Edited card shows full 4-button keyboard
    _, _, _, markup = api.edits[-1]
    labels = [b["text"] for row in markup["inline_keyboard"] for b in row]
    assert labels == ["Approve All", "Edit Narrative", "Approve Narrative Only", "Reject / Exclude"]


def test_class_exclusion_writes_coin_metadata_and_ends_the_record_applied():
    r = f.runner("live", api=f.FakeApi())
    rec = _sent_coin(r, class_pending=True)
    assert f.press(r, rec, "cx", "st") == "excluded"
    after = st.load(rec["id"])
    assert after["state"] == "applied"
    assert after["decision"]["action"] == "exclude"
    meta = ov.read_approved(ov.COIN_METADATA)
    assert meta["entries"][f.SYM]["class"]["value"] == "stablecoin"
    assert meta["entries"][f.SYM]["class"]["kind"] == "excluded"


def test_class_buttons_in_bot_shadow_mode_record_only():
    r = f.runner("shadow", api=f.FakeApi())
    rec = _sent_coin(r, class_pending=True)
    assert f.press(r, rec, "cn") == "class-confirmed"
    assert ov.read_approved(ov.COIN_METADATA) is None
    assert st.load(rec["id"])["class_apply"]["would_apply"]


def test_class_confirm_keeps_the_record_sent_with_a_rotated_nonce_that_the_edited_card_buttons_accept():
    r = f.runner("live", api=f.FakeApi())
    rec = _sent_coin(r, class_pending=True)
    old_nonce = rec["telegram"]["nonce"]
    assert f.press(r, rec, "cn") == "class-confirmed"
    # Redelivered cn with old nonce is stale and does not write twice
    assert f.press(r, rec, "cn") == "stale"
    fresh = st.load(rec["id"])
    assert fresh["telegram"]["nonce"] != old_nonce
    # New nonce accepts Approve All
    assert f.press(r, fresh, "a") == "approved"
    assert st.load(rec["id"])["state"] == "applied"


def test_edit_narrative_opens_the_picker_and_keeps_markets_and_metadata():
    r = f.runner("live", api=f.FakeApi())
    rec = _sent_coin(r)
    assert f.press(r, rec, "en") == "picker"
    rec = st.load(rec["id"])
    assert f.press(r, rec, "t", 0) == "toggled"
    assert f.press(r, st.load(rec["id"]), "c") == "picked"
    done = st.load(rec["id"])
    assert done["state"] == "applied"
    assert ov.read_approved(ov.COIN_METADATA)["entries"][f.SYM]["defillama_slug"] == "qqqx-proto"
    assert f.CID in ov.read_approved(ov.PAIR_IDENTITY)["entries"]


def test_edit_narrative_has_its_own_audit_action():
    r = f.runner("live", api=f.FakeApi())
    rec = _sent_coin(r)
    assert f.press(r, rec, "en") == "picker"
    hist = st.load(rec["id"])["history"]
    assert any("edit narrative" in h["reason"] for h in hist)


def test_approve_narrative_only_applies_everything_except_pair_identity_and_queues_the_markets():
    r = f.runner("live", api=f.FakeApi())
    rec = _sent_coin(r)
    assert f.press(r, rec, "an") == "approved"
    done = st.load(rec["id"])
    assert done["state"] == "applied"
    assert done["decision"]["action"] == "approve_narrative"
    assert ov.read_approved(ov.DISCOVERY) is not None
    assert ov.read_approved(ov.COIN_METADATA) is not None
    assert ov.read_approved(ov.PAIR_IDENTITY) is None


def test_reject_reason_wc_opens_the_class_row_and_a_cx_tap_writes_the_exclusion():
    r = f.runner("live", api=f.FakeApi())
    rec = _sent_coin(r)
    assert f.press(r, rec, "r") == "reason"
    assert f.press(r, st.load(rec["id"]), "rr", "wc") == "class-step"
    assert f.press(r, st.load(rec["id"]), "cx", "cm") == "excluded"
    done = st.load(rec["id"])
    assert done["state"] == "applied"
    assert done["decision"]["action"] == "exclude"
    assert done["decision"]["reason_code"] == "wrong-class"
    assert ov.read_approved(ov.COIN_METADATA)["entries"][f.SYM]["class"]["value"] == "commodity_backed"


def test_reject_reason_sw_opens_the_class_row_and_a_cx_tap_writes_the_exclusion():
    r = f.runner("live", api=f.FakeApi())
    rec = _sent_coin(r)
    assert f.press(r, rec, "r") == "reason"
    assert f.press(r, st.load(rec["id"]), "rr", "sw") == "class-step"
    assert f.press(r, st.load(rec["id"]), "cx", "wr") == "excluded"
    done = st.load(rec["id"])
    assert done["state"] == "applied"
    assert done["decision"]["reason_code"] == "stable-or-wrapped"
    assert ov.read_approved(ov.COIN_METADATA)["entries"][f.SYM]["class"]["value"] == "wrapped_staked"


def test_reject_reason_wc_and_sw_from_the_picker_route_reach_the_class_row():
    r = f.runner("live", api=f.FakeApi())
    for code, expected_rc in (("wc", "wrong-class"), ("sw", "stable-or-wrapped")):
        rec = _sent_coin(r)
        assert f.press(r, rec, "en") == "picker"
        assert f.press(r, st.load(rec["id"]), "rx") == "reason"
        assert f.press(r, st.load(rec["id"]), "rr", code) == "class-step"
        assert f.press(r, st.load(rec["id"]), "cx", "st") == "excluded"
        done = st.load(rec["id"])
        assert done["state"] == "applied" and done["decision"]["reason_code"] == expected_rc


def test_picker_class_step_back_returns_to_the_reason_step():
    r = f.runner("live", api=f.FakeApi())
    rec = _sent_coin(r)
    assert f.press(r, rec, "en") == "picker"
    assert f.press(r, st.load(rec["id"]), "rx") == "reason"
    assert f.press(r, st.load(rec["id"]), "rr", "wc") == "class-step"
    assert f.press(r, st.load(rec["id"]), "b") == "reason"
    assert st.load(rec["id"])["picking"]["step"] == "reason"


def test_telegram_handlers_never_call_apply_all_and_both_class_paths_use_one_merge(monkeypatch):
    src = inspect.getsource(tg)
    assert "apply_all" not in src

    # Failure injected in COIN_METADATA alerts once and leaves _class_confirm record sent
    alerts: list[str] = []
    r = f.runner("live", api=f.FakeApi(), alerts=alerts)
    rec = _sent_coin(r, class_pending=True)
    monkeypatch.setattr(ov, "apply_all", lambda changes, **kw: ov.ApplyResult(False, error="disk full"))
    assert f.press(r, rec, "cn") == "failed"
    assert st.load(rec["id"])["state"] == "sent"
    assert len(alerts) == 1


def test_reject_reason_nr_writes_nothing_and_ends_rejected():
    r = f.runner("live", api=f.FakeApi())
    rec = _sent_coin(r)
    assert f.press(r, rec, "r") == "reason"
    assert f.press(r, st.load(rec["id"]), "rr", "nr") == "rejected"
    assert st.load(rec["id"])["state"] == "rejected"
    assert ov.read_approved(ov.COIN_METADATA) is None


def test_reject_reason_ot_writes_nothing_and_ends_rejected():
    r = f.runner("live", api=f.FakeApi())
    rec = _sent_coin(r)
    assert f.press(r, rec, "r") == "reason"
    assert f.press(r, st.load(rec["id"]), "rr", "ot") == "rejected"
    assert st.load(rec["id"])["state"] == "rejected"
    assert ov.read_approved(ov.COIN_METADATA) is None


def test_a_class_exclusion_takes_effect_at_once_in_shadow_and_enforce_universe_mode():
    r = f.runner("live", api=f.FakeApi())
    rec = _sent_coin(r, class_pending=True)
    assert f.press(r, rec, "cx", "st") == "excluded"
    assert coin_class.overlay_classes()[f.SYM] == ("stablecoin", "excluded")


def test_stale_nonce_and_closed_record_and_idempotent_taps_for_every_new_action():
    r = f.runner("live", api=f.FakeApi())
    rec = _sent_coin(r)
    stale = {**rec, "telegram": {**rec["telegram"], "nonce": "0000" if rec["telegram"]["nonce"] != "0000" else "1111"}}
    for act in ("en", "an", "cn"):
        assert f.press(r, stale, act) == "stale"
    assert f.press(r, rec, "an") == "approved"
    for act in ("a", "an", "en", "r"):
        assert f.press(r, rec, act) == "closed"


def test_allowlist_unchanged():
    r = f.runner("live", api=f.FakeApi())
    rec = _sent_coin(r)
    assert f.press(r, rec, "an", user="999") == "ignored"
    assert f.press(r, rec, "en", chat="999") == "ignored"


def test_pair_card_approve_and_reject():
    r = f.runner("live", api=f.FakeApi())
    rec = _sent_pair(r)
    assert f.press(r, rec, "a") == "approved"
    assert st.load(rec["id"])["state"] == "applied"
    assert f.CID in ov.read_approved(ov.PAIR_IDENTITY)["entries"]


def test_pair_reject_has_its_own_reason_set_and_writes_nothing():
    r = f.runner("live", api=f.FakeApi())
    rec = _sent_pair(r)
    assert f.press(r, rec, "r") == "reason"
    assert f.press(r, st.load(rec["id"]), "rr", "bm") == "rejected"
    done = st.load(rec["id"])
    assert done["state"] == "rejected"
    assert done["decision"]["reason_code"] == "wrong-market"
    assert done["decision"]["rejected_choice"] is None
    assert ov.read_approved(ov.PAIR_IDENTITY) is None


def test_reason_step_for_a_pair_record_renders_the_pair_reasons_and_the_rr_check_accepts_only_them():
    r = f.runner("live", api=f.FakeApi())
    rec = _sent_pair(r)
    assert f.press(r, rec, "r") == "reason"
    fresh = st.load(rec["id"])
    _, markup = tg.render_reason_step(fresh)
    codes = [b["callback_data"].rsplit(":", 1)[-1] for row in markup["inline_keyboard"] for b in row]
    assert set(codes) == set(tg.PAIR_REASONS)
    # Coin-only reason code refused as stale on a pair record
    assert f.press(r, fresh, "rr", "wc") == "stale"


def test_requeue_closes_a_pair_record_and_the_backlog_may_create_a_new_one():
    r = f.runner("live", api=f.FakeApi())
    rec = _sent_pair(r)
    assert f.press(r, rec, "r") == "reason"
    assert f.press(r, st.load(rec["id"]), "rr", "bm") == "rejected"
    assert f.say(r, f"requeue {f.SYM.lower()}") == "requeue"
    assert st.load(rec["id"])["state"] == "requeued"
    assert f.SYM in st.requeued().get("pair", {})
