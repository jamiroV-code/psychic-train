"""Apply / shadow end to end: live writes approved files the real loaders read; shadow writes nothing; atomic
restore; no model, no subprocess, no owner-file change (AC-4, AC-10, AC-11, AC-13 apply half, AC-18, AC-23, AC-30)."""
from __future__ import annotations

import hashlib
import json
import subprocess

import pytest

from api.analytics.attention import narratives
from api.data.attention import llm_onboarding_overlay as ov
from api.data.attention import llm_onboarding_settings
from api.data.attention import llm_onboarding_store as st
from api.data.attention import web_queries
from api.tests.data.attention import llm_onboarding_fakes as f
from api.tests.network_guard import deny_network

OWNER_FILES = sorted(llm_onboarding_settings.DATA_DIR.glob("*.json"))


def _hashes():
    return {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in OWNER_FILES}


@pytest.fixture(autouse=True)
def _env(monkeypatch, isolated_cache):
    deny_network(monkeypatch)

    def no_subprocess(*a, **k):
        raise AssertionError("apply must not start a subprocess")
    monkeypatch.setattr(subprocess, "Popen", no_subprocess)
    monkeypatch.setattr(subprocess, "run", no_subprocess)
    f.approve_definitions("layer-1", "defi")
    ov.reset_caches()


def _placed(symbol):
    doc = narratives.load_narratives()
    return {n["id"]: [c["symbol"] for c in n["coins"]] for n in doc["narratives"] if
            any(c["symbol"] == symbol for c in n["coins"])}


def test_live_approve_end_to_end():
    before = _hashes()
    api = f.FakeApi()
    client = f.FakeClient()        # no answers queued: any model call fails the test
    r = f.runner("live", api=api, client=client)
    rec = f.sent_coin(r)
    assert f.press(r, rec, "a") == "approved"
    done = st.load(rec["id"])
    assert done["state"] == "applied", done["history"]
    assert {x["name"] for x in done["apply"]["files"]} >= {ov.DISCOVERY, ov.TRENDS, ov.QUERIES}
    placed = _placed(f.SYM)
    assert "layer-1" in placed and "defi" in placed
    assert f.SYM in web_queries.placed_symbols()
    assert client.calls == []
    assert _hashes() == before
    # only choices and provenance are written, never reasoning or evidence quotes
    disc = ov.approved_path(ov.DISCOVERY).read_text(encoding="utf-8")
    assert "Layer 1 blockchain for apps" not in disc and "owner-approved via Telegram" in disc
    assert any("Applied" in e[2] for e in api.edits)


def test_shadow_records_would_apply_and_writes_nothing():
    r = f.runner("shadow", api=f.FakeApi())
    rec = f.sent_coin(r)
    f.press(r, rec, "a")
    done = st.load(rec["id"])
    assert done["state"] == "recorded_shadow" and ov.DISCOVERY in done["apply"]["would_apply"]
    assert not ov.approved_path(ov.DISCOVERY).exists()
    assert _placed(f.SYM) == {}


def test_picker_apply_uses_owner_pick():
    r = f.runner("live", api=f.FakeApi())
    rec = f.sent_coin(r)
    f.press(r, rec, "en")
    rec = st.load(rec["id"])
    i = rec["picking"]["offered"].index("defi")
    f.press(r, rec, "t", i)
    assert f.press(r, st.load(rec["id"]), "c") == "picked"
    assert list(_placed(f.SYM)) == ["defi"]
    assert "owner-picked" in ov.approved_path(ov.DISCOVERY).read_text(encoding="utf-8")


def test_recheck_failure_fails_and_alerts():
    alerts = []
    r = f.runner("live", api=f.FakeApi(), alerts=alerts)
    rec = f.sent_coin(r, primary="privacy", secondaries=())     # privacy has no approved definition
    f.press(r, rec, "a")
    assert st.load(rec["id"])["state"] == "failed" and any("Apply failed" in a for a in alerts)
    assert not ov.approved_path(ov.DISCOVERY).exists()


def test_new_narrative_suggestion_is_never_applied():
    r = f.runner("live", api=f.FakeApi())
    rec = f.sent_coin(r)
    p = dict(rec["proposal"], new_narrative_suggestion={"name": "Restaking", "reason": "x"})
    st.update(rec, proposal=p)
    f.press(r, st.load(rec["id"]), "a")
    doc = narratives.load_narratives()
    assert all(n["id"] != "restaking" for n in doc["narratives"])
    assert "Restaking" not in ov.approved_path(ov.DISCOVERY).read_text(encoding="utf-8")


def test_definition_approval_stored_in_shadow_too():
    r = f.runner("shadow", api=f.FakeApi())
    rec = st.create("definition", "privacy", now=r.now(), mode="shadow", name="Privacy")
    st.update(rec, proposal={"definition": "Coins that hide amounts or parties.", "narrative_id": "privacy",
                             "evidence": [{"source": "coingecko", "symbol": "ZEC", "quote": "shielded transactions"}]},
              validation={"passed": [], "flags": []})
    assert r.deliver(rec)
    assert f.press(r, st.load(rec["id"]), "a") == "approved"
    assert ov.approved_definitions()["privacy"] == "Coins that hide amounts or parties."


def test_apply_all_restores_on_failure():
    good = ov.read_approved(ov.DEFINITIONS)
    before = ov.file_bytes(ov.DEFINITIONS)
    disc = {"schema": ov.SCHEMAS[ov.DISCOVERY],
            "entries": [{"symbol": "QQQX", "narrative_id": "layer-1", "primary": True, "provenance": "test"}]}
    defs = dict(good, definitions={**good["definitions"], "privacy": {"text": "Changed definition text here.",
                                                                     "proposal_id": "1" * 10,
                                                                     "approved_at": "2026-12-08T00:00:00Z"}})
    calls = []

    def writer(data, path):
        calls.append(path.name)
        if path.name == ov.DISCOVERY:
            raise OSError("disk full")
        ov._write_bytes(data, path)

    res = ov.apply_all({ov.DEFINITIONS: defs, ov.DISCOVERY: disc}, writer=writer)
    assert not res.ok
    assert calls == [ov.DEFINITIONS, ov.DISCOVERY]
    assert ov.file_bytes(ov.DEFINITIONS) == before
    assert not ov.approved_path(ov.DISCOVERY).exists()


def test_no_reasoning_or_evidence_reaches_site_files():
    r = f.runner("live", api=f.FakeApi())
    rec = f.sent_coin(r)
    f.press(r, rec, "a")
    for name in ov.FILES:
        p = ov.approved_path(name)
        if p.exists():
            text = p.read_text(encoding="utf-8")
            doc = json.loads(text)
            assert "quote" not in text and "confidence" not in text and "reasoning" not in text
            if name != ov.PAIR_IDENTITY:
                assert "evidence" not in text
            else:
                for entry in (doc.get("entries") or {}).values():
                    for m in entry.get("markets") or []:
                        assert isinstance(m.get("evidence", {}).get("ref"), str)


def test_mode_flip_without_restart(tmp_path):
    """SPEC: settings are re-read on file change; a running bot needs no restart (off -> shadow -> live -> off)."""
    src = llm_onboarding_settings.SETTINGS_PATH.read_text(encoding="utf-8")
    cfg = tmp_path / "llm_onboarding.json"

    def set_mode(mode):
        doc = json.loads(src)
        doc["mode"] = mode
        cfg.write_text(json.dumps(doc), encoding="utf-8")

    set_mode("shadow")
    r = f.runner("shadow", api=f.FakeApi())
    r.d.settings_loader = lambda: llm_onboarding_settings.current(cfg)
    first, second, third = f.sent_coin(r), None, None
    set_mode("off")
    assert f.press(r, first, "a") == "off" and st.load(first["id"])["state"] == "sent"
    set_mode("shadow")
    assert f.press(r, st.load(first["id"]), "a") == "approved"
    assert st.load(first["id"])["state"] == "recorded_shadow" and not ov.approved_path(ov.DISCOVERY).exists()
    set_mode("live")
    st.set_requeued({"coin": {f.SYM: st.now_iso(r.now())}})
    second = f.sent_coin(r)
    assert f.press(r, second, "a") == "approved"
    assert st.load(second["id"])["state"] == "applied" and f.SYM in str(_placed(f.SYM))
    set_mode("off")
    assert r.s.mode == "off"
    cfg.write_text("{not json", encoding="utf-8")       # invalid file behaves as off
    assert r.s.mode == "off"


def test_stranded_approved_is_finished_once_by_sweep():
    api = f.FakeApi()
    r = f.runner("live", api=api)
    rec = f.sent_coin(r)
    st.transition(rec, "approved", actor="owner", reason="approve", now=r.now(),
                  decision={"action": "approve", "at": st.now_iso(r.now()), "reason_code": None,
                            "reason_text": None, "rejected_choice": None, "picked": None})
    from api.data.attention.llm_onboarding_run import PassResult
    r.sweep(PassResult())                # crash happened before apply
    done = st.load(rec["id"])
    assert done["state"] == "applied"
    r.sweep(PassResult())
    assert st.load(rec["id"])["history"] == done["history"]   # applied exactly once


def test_apply_exception_ends_failed_with_one_alert(monkeypatch):
    from api.data.attention.llm_onboarding_run import PassResult
    alerts = []
    r = f.runner("live", api=f.FakeApi(), alerts=alerts)
    rec = f.sent_coin(r)

    def boom(rec):
        raise RuntimeError("disk gone")
    monkeypatch.setattr(r, "apply_decision", boom)
    assert f.press(r, rec, "a") == "approved"
    assert st.load(rec["id"])["state"] == "failed"
    r.sweep(PassResult())
    assert st.load(rec["id"])["state"] == "failed"
    assert len([a for a in alerts if "Apply failed" in a]) == 1


# --- apply Trends precondition relaxation & apply-time re-check (WP3 step 28, SG-1, AC-A5) ------------------------

def test_apply_without_trends_keyword_succeeds_and_reports():
    f.approve_definitions("layer-1", "defi")
    api = f.FakeApi()
    r = f.runner("live", api=api, trends="untested")
    rec = f.sent_coin(r)
    assert f.press(r, rec, "a") == "approved"
    done = st.load(rec["id"])
    assert done["state"] == "applied"
    applied_files = {x["name"] for x in done["apply"]["files"]}
    assert ov.TRENDS not in applied_files
    assert any("Trends not confirmed at apply" in n for n in done["apply"]["notes"])


def test_apply_confirmed_name_writes_keyword():
    f.approve_definitions("layer-1", "defi")
    api = f.FakeApi()
    r = f.runner("live", api=api, trends="use-term")
    rec = f.sent_coin(r)
    assert f.press(r, rec, "a") == "approved"
    done = st.load(rec["id"])
    assert done["state"] == "applied"
    applied_files = {x["name"] for x in done["apply"]["files"]}
    assert ov.TRENDS in applied_files
    tr = ov.read_approved(ov.TRENDS)
    assert tr["entries"][f.SYM]["term"] == "qqqx crypto"


def test_apply_duplicate_trends_name_at_apply_time_is_reported_not_written():
    f.approve_definitions("layer-1", "defi")
    # Another coin already claimed "qqqx crypto" in the overlay between proposal and apply
    tr_doc = ov.empty(ov.TRENDS)
    tr_doc["entries"]["OTHER"] = {"term": "qqqx crypto", "label": "Other", "source": "test", "resolved_at": "2026-12-01"}
    assert ov.apply_all({ov.TRENDS: tr_doc}).ok
    api = f.FakeApi()
    r = f.runner("live", api=api, trends="use-term")
    rec = f.sent_coin(r)
    assert f.press(r, rec, "a") == "approved"
    done = st.load(rec["id"])
    assert done["state"] == "applied"
    applied_files = {x["name"] for x in done["apply"]["files"]}
    assert ov.TRENDS not in applied_files
    assert any("Trends not confirmed at apply" in n for n in done["apply"]["notes"])


def test_apply_file_order_unchanged():
    # Pin move (P1b step 13, P2 step 6): append YOUTUBE_CHANNELS and FARCASTER_CHANNELS.
    assert ov.FILES == (
        ov.DEFINITIONS,
        ov.DISCOVERY,
        ov.HISTORY,
        ov.COIN_METADATA,
        ov.PAIR_IDENTITY,
        ov.TRENDS,
        ov.WIKI,
        ov.QUERIES,
        ov.TELEGRAM_CHANNELS,
        ov.NEWS_SOURCES,
        ov.YOUTUBE_CHANNELS,
        ov.FARCASTER_CHANNELS,
    )

