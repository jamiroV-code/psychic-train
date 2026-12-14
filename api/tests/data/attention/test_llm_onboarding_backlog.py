"""Backlog eligibility, shared daily slot cap, unknown-class cards, and pair delivery (AC-B6, AC-B10, OT-28)."""
from __future__ import annotations

import json
from datetime import timedelta

import pytest

from api.data.attention import llm_onboarding_overlay as ov
from api.data.attention import llm_onboarding_record as rec_mod
from api.data.attention import llm_onboarding_store as st
from api.data.attention import onboarding_store, web_queries
from api.data.attention.llm_onboarding_run import PassResult
from api.data.pair_trading import identity, sources
from api.tests.data.attention import llm_onboarding_fakes as f
from api.tests.network_guard import deny_network


@pytest.fixture(autouse=True)
def _iso(tmp_path, monkeypatch, isolated_cache):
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
    yield tmp_path
    ov.reset_caches()
    identity._LOADED.clear()


def _verified_market(source_id: str = "binance-spot", market: str = "BTCUSDT") -> dict:
    return {
        "source_id": source_id,
        "market": market,
        "kind": "spot" if source_id.endswith("spot") else "perp",
        "quote": "USDT",
        "multiplier": 1,
        "status": "verified",
        "evidence": {"method": "venue-field", "ref": "exchangeInfo", "checked_at": "2026-12-12"},
        "listing_start": {"date": None, "at": None, "basis": "unknown"},
        "valid_from": None,
        "valid_to": None,
        "flags": [],
    }


def _write_enrichment(coins: dict) -> None:
    onboarding_store.write_json("enrichment.json", {
        "schema": "coin-enrichment-v1",
        "as_of": "2026-12-08",
        "probe_started_at": "2026-12-08T07:40:00Z",
        "stopped": None,
        "keyed": True,
        "limited": False,
        "coins": coins,
        "checked": {},
    })


def test_unknown_class_members_reach_the_class_card_and_are_never_skipped_silently():
    f.approve_definitions("layer-1", "defi")
    f.write_ledger({"unk-1": f.ledger_entry("UNK1", cls="unknown")})
    r = f.runner("live")
    res = PassResult()
    got = r.eligible(res=res)
    assert len(got) == 1 and got[0][1] == "UNK1"
    assert got[0][2].get("class_pending") is True
    assert res.skip_counts.get("coin:class_card") == 1


def test_unknown_class_coin_builds_a_pack_and_validates():
    f.approve_definitions("layer-1", "defi")
    f.write_ledger({f.CID: f.ledger_entry(f.SYM, cls="unknown")})
    api = f.FakeApi()
    r = f.runner("live", client=f.FakeClient([f.coin_proposal()]), api=api)
    r.d.fetch_detail = lambda cid: {"name": f.NAME, "description": "Qqqx is a Layer 1 blockchain for apps",
                                    "categories": []}
    res = PassResult()
    r.coins(res)
    recs = st.records_for("coin", f.SYM)
    assert len(recs) == 1
    assert recs[0]["proposal"] is not None
    assert recs[0]["class_pending"] is True
    assert recs[0]["state"] == "sent"


def test_pair_delivery_records_coin_pair_sent_through_pair_delivery_only(monkeypatch):
    monkeypatch.setattr(web_queries, "placed_symbols", lambda: ["P1XX"])
    f.write_ledger({"p1-id": f.ledger_entry("P1XX", first_seen="2026-10-01")})
    _write_enrichment({"p1-id": {"coin_id": "p1-id", "symbol": "P1XX",
                                 "markets": [_verified_market("binance-spot", "P1XXUSDT")]}})
    api = f.FakeApi()
    r = f.runner("live", api=api)
    res = PassResult()
    r.backlog(res)
    assert res.skip_counts.get("deliver:pair_new") == 1
    assert any(c["symbol"] == "P1XX" and c["outcome"] == "coin:pair_sent" for c in res.candidates)
    assert rec_mod.K.PAIR_DELIVERY == {"deliver:pair_new": "coin:pair_sent"}


def test_a_validated_coin_delivered_without_an_enrichment_entry_notes_coin_no_enrichment():
    f.approve_definitions("layer-1", "defi")
    f.write_ledger({f.CID: f.ledger_entry(f.SYM)})
    r = f.runner("live", client=f.FakeClient([f.coin_proposal()]), api=f.FakeApi())
    r.d.fetch_detail = lambda cid: {"name": f.NAME, "description": "Qqqx is a Layer 1 blockchain for apps",
                                    "categories": ["Layer 1 (L1)"]}
    res = PassResult()
    r.coins(res)
    assert res.skip_counts.get("coin:no_enrichment") == 1


def test_a_placed_member_with_a_verified_bar_market_is_skipped_with_backlog_not_needed_and_the_cap_skip_is_backlog_cap(
    tmp_path, monkeypatch
):
    ident_path = tmp_path / "identity.json"
    ident_path.write_text(json.dumps({
        "as_of": "2026-12-01",
        "status": "reviewed",
        "coins": {"has-bar": {"symbol": "HASB", "alt_ids": [], "lineage": [],
                              "markets": [_verified_market("binance-spot", "HASBUSDT")]}},
        "references": {},
    }), encoding="utf-8")
    identity._LOADED.clear()
    monkeypatch.setattr(web_queries, "placed_symbols", lambda: ["HASB", "P1XX", "P2XX"])
    f.write_ledger({
        "has-bar": f.ledger_entry("HASB", first_seen="2026-10-01"),
        "p1-id": f.ledger_entry("P1XX", first_seen="2026-10-02"),
        "p2-id": f.ledger_entry("P2XX", first_seen="2026-10-03"),
    })
    _write_enrichment({
        "p1-id": {"coin_id": "p1-id", "symbol": "P1XX", "markets": [_verified_market("binance-spot", "P1XXUSDT")]},
        "p2-id": {"coin_id": "p2-id", "symbol": "P2XX", "markets": [_verified_market("binance-spot", "P2XXUSDT")]},
    })
    r = f.runner("live", api=f.FakeApi(), max_coins_per_day=1)
    res = PassResult()
    r.backlog(res)
    assert res.skip_counts.get("backlog:not_needed") == 1
    assert res.skip_counts.get("backlog:cap") == 1
    assert len(st.records_for("pair", "P1XX")) == 1
    assert st.records_for("pair", "P2XX") == []


def test_members_not_placed_and_members_placed_without_pair_identity_are_candidates(monkeypatch):
    f.approve_definitions("layer-1", "defi")
    monkeypatch.setattr(web_queries, "placed_symbols", lambda: ["PLACED1"])
    f.write_ledger({
        "unplaced-1": f.ledger_entry("UNPL1", first_seen="2026-10-01"),
        "placed-1": f.ledger_entry("PLACED1", first_seen="2026-10-02"),
    })
    _write_enrichment({
        "placed-1": {"coin_id": "placed-1", "symbol": "PLACED1",
                     "markets": [_verified_market("binance-spot", "PLACED1USDT")]},
    })
    r = f.runner("live", api=f.FakeApi())
    assert [s for _, s, _ in r.eligible()] == ["UNPL1"]
    res = PassResult()
    r.backlog(res)
    assert len(st.records_for("pair", "PLACED1")) == 1


def test_a_placed_member_with_a_verified_market_in_the_merged_registry_is_not_a_candidate(tmp_path, monkeypatch):
    monkeypatch.delenv(identity.ENV, raising=False)
    committed = tmp_path / "committed.json"
    committed.write_text(json.dumps({"as_of": "2026-12-01", "status": "reviewed", "coins": {}, "references": {}}),
                         encoding="utf-8")
    monkeypatch.setattr(identity, "DEFAULT_PATH", committed)
    ov_doc = ov.empty(ov.PAIR_IDENTITY)
    ov_doc["entries"]["p1-id"] = {
        "symbol": "P1XX",
        "markets": [_verified_market("binance-spot", "P1XXUSDT")],
        "proposal_id": "p0",
        "decided_at": "2026-12-01T00:00:00Z",
    }
    assert ov.apply_all({ov.PAIR_IDENTITY: ov_doc}).ok
    identity._LOADED.clear()
    monkeypatch.setattr(web_queries, "placed_symbols", lambda: ["P1XX"])
    f.write_ledger({"p1-id": f.ledger_entry("P1XX")})
    _write_enrichment({"p1-id": {"coin_id": "p1-id", "symbol": "P1XX",
                                 "markets": [_verified_market("binance-spot", "P1XXUSDT")]}})
    r = f.runner("live", api=f.FakeApi())
    res = PassResult()
    r.backlog(res)
    assert st.records_for("pair", "P1XX") == []
    assert res.skip_counts.get("backlog:not_needed") == 1


def test_graduates_come_before_backlog_and_backlog_is_oldest_first(monkeypatch):
    f.approve_definitions("layer-1", "defi")
    monkeypatch.setattr(web_queries, "placed_symbols", lambda: ["OLD1", "NEW1"])
    f.write_ledger({
        "grad-1": f.ledger_entry("GRAD1", first_seen="2026-10-05"),
        "new-1": f.ledger_entry("NEW1", first_seen="2026-10-04"),
        "old-1": f.ledger_entry("OLD1", first_seen="2026-10-01"),
    })
    _write_enrichment({
        "new-1": {"coin_id": "new-1", "symbol": "NEW1", "markets": [_verified_market("binance-spot", "NEW1USDT")]},
        "old-1": {"coin_id": "old-1", "symbol": "OLD1", "markets": [_verified_market("binance-spot", "OLD1USDT")]},
    })
    r = f.runner("live", client=f.FakeClient([f.coin_proposal()]), api=f.FakeApi(), max_coins_per_day=2)
    r.d.fetch_detail = lambda cid: {"name": "Qqqx Protocol", "description": "Qqqx is a Layer 1 blockchain for apps",
                                    "categories": ["Layer 1 (L1)"]}
    res = PassResult()
    # Graduate takes slot 1; backlog takes slot 2 with OLD1 (oldest first), NEW1 capped
    st.create("coin", "GRAD1", now=r.now(), mode="live")
    r.backlog(res)
    assert len(st.records_for("pair", "OLD1")) == 1
    assert st.records_for("pair", "NEW1") == []
    assert res.skip_counts.get("backlog:cap") == 1


def test_slots_used_counts_coin_pair_and_reproposal_cards_for_the_day():
    r = f.runner("live")
    today = r._today_brussels()
    assert r.slots_used(today) == 0
    st.create("coin", "C1", now=r.now(), mode="live")
    st.create("pair", "P1", now=r.now(), mode="live")
    mig = st.create("coin", "M1", now=r.now() - timedelta(days=2), mode="live", migrated=True)
    st.update(mig, telegram={**mig["telegram"], "deliver_after": st.now_iso(r.now())})
    assert r.slots_used(today) == 3


def test_the_cap_is_shared_so_three_cards_in_total(monkeypatch):
    monkeypatch.setattr(web_queries, "placed_symbols", lambda: ["P1", "P2"])
    f.write_ledger({
        "p1": f.ledger_entry("P1", first_seen="2026-10-01"),
        "p2": f.ledger_entry("P2", first_seen="2026-10-02"),
    })
    _write_enrichment({
        "p1": {"coin_id": "p1", "symbol": "P1", "markets": [_verified_market("binance-spot", "P1USDT")]},
        "p2": {"coin_id": "p2", "symbol": "P2", "markets": [_verified_market("binance-spot", "P2USDT")]},
    })
    r = f.runner("live", api=f.FakeApi(), max_coins_per_day=3)
    st.create("coin", "C1", now=r.now(), mode="live")
    st.create("coin", "C2", now=r.now(), mode="live")
    res = PassResult()
    r.backlog(res)
    assert r.slots_used(r._today_brussels()) == 3
    assert len(st.records_for("pair", "P1")) == 1
    assert st.records_for("pair", "P2") == []


def test_a_pair_card_needs_an_enrichment_entry_else_no_proposal_key(monkeypatch):
    monkeypatch.setattr(web_queries, "placed_symbols", lambda: ["P1"])
    f.write_ledger({"p1": f.ledger_entry("P1")})
    r = f.runner("live", api=f.FakeApi())
    res = PassResult()
    r.backlog(res)
    assert st.records_for("pair", "P1") == []
    assert res.skip_counts.get("backlog:no_proposal") == 1


def test_backlog_requires_a_new_verified_non_pending_row_so_an_approved_hyperliquid_only_coin_is_never_requeued(
    tmp_path, monkeypatch
):
    ident_path = tmp_path / "identity.json"
    ident_path.write_text(json.dumps({
        "as_of": "2026-12-01",
        "status": "reviewed",
        "coins": {"hl-1": {"symbol": "HLX", "alt_ids": [], "lineage": [],
                           "markets": [_verified_market("hyperliquid-perp", "HLX")]}},
        "references": {},
    }), encoding="utf-8")
    identity._LOADED.clear()
    monkeypatch.setattr(web_queries, "placed_symbols", lambda: ["HLX"])
    f.write_ledger({"hl-1": f.ledger_entry("HLX")})
    _write_enrichment({"hl-1": {"coin_id": "hl-1", "symbol": "HLX",
                                "markets": [_verified_market("hyperliquid-perp", "HLX")]}})
    r = f.runner("live", api=f.FakeApi())
    res = PassResult()
    r.backlog(res)
    assert st.records_for("pair", "HLX") == []
    assert res.skip_counts.get("backlog:no_proposal") == 1


def test_backlog_queues_a_member_when_one_new_verified_bar_row_appears(tmp_path, monkeypatch):
    ident_path = tmp_path / "identity.json"
    ident_path.write_text(json.dumps({
        "as_of": "2026-12-01",
        "status": "reviewed",
        "coins": {"hl-1": {"symbol": "HLX", "alt_ids": [], "lineage": [],
                           "markets": [_verified_market("hyperliquid-perp", "HLX")]}},
        "references": {},
    }), encoding="utf-8")
    identity._LOADED.clear()
    monkeypatch.setattr(web_queries, "placed_symbols", lambda: ["HLX"])
    f.write_ledger({"hl-1": f.ledger_entry("HLX")})
    _write_enrichment({"hl-1": {"coin_id": "hl-1", "symbol": "HLX",
                                "markets": [_verified_market("hyperliquid-perp", "HLX"),
                                            _verified_market("binance-spot", "HLXUSDT")]}})
    r = f.runner("live", api=f.FakeApi())
    res = PassResult()
    r.backlog(res)
    assert len(st.records_for("pair", "HLX")) == 1


def test_blocking_state_and_attempted_today_apply_to_pair_records(monkeypatch):
    monkeypatch.setattr(web_queries, "placed_symbols", lambda: ["P1", "P2"])
    f.write_ledger({"p1": f.ledger_entry("P1"), "p2": f.ledger_entry("P2")})
    _write_enrichment({
        "p1": {"coin_id": "p1", "symbol": "P1", "markets": [_verified_market("binance-spot", "P1USDT")]},
        "p2": {"coin_id": "p2", "symbol": "P2", "markets": [_verified_market("binance-spot", "P2USDT")]},
    })
    r = f.runner("live", api=f.FakeApi())
    st.create("pair", "P1", now=r.now() - timedelta(days=1), mode="live")  # open/blocking
    rec2 = st.create("pair", "P2", now=r.now(), mode="live")
    st.transition(rec2, "sent", actor="system", reason="s", now=r.now())
    st.transition(rec2, "expired", actor="system", reason="e", now=r.now())
    res = PassResult()
    r.backlog(res)
    assert res.skip_counts.get("backlog:pair_open") == 1
    assert res.skip_counts.get("coin:attempted_today") == 1


def test_expired_twice_applies(monkeypatch):
    monkeypatch.setattr(web_queries, "placed_symbols", lambda: ["P1"])
    f.write_ledger({"p1": f.ledger_entry("P1")})
    _write_enrichment({"p1": {"coin_id": "p1", "symbol": "P1",
                              "markets": [_verified_market("binance-spot", "P1USDT")]}})
    r = f.runner("live", api=f.FakeApi())
    for d in (4, 3):
        rec = st.create("pair", "P1", now=r.now() - timedelta(days=d), mode="live")
        st.transition(rec, "sent", actor="system", reason="s", now=r.now() - timedelta(days=d))
        st.transition(rec, "expired", actor="system", reason="e", now=r.now() - timedelta(days=d))
    res = PassResult()
    r.backlog(res)
    assert res.skip_counts.get("coin:expired_twice") == 1


def test_requeue_reopens_a_backlog_candidate(monkeypatch):
    monkeypatch.setattr(web_queries, "placed_symbols", lambda: ["P1"])
    f.write_ledger({"p1": f.ledger_entry("P1")})
    _write_enrichment({"p1": {"coin_id": "p1", "symbol": "P1",
                              "markets": [_verified_market("binance-spot", "P1USDT")]}})
    r = f.runner("live", api=f.FakeApi())
    rec = st.create("pair", "P1", now=r.now() - timedelta(days=2), mode="live")
    st.transition(rec, "sent", actor="system", reason="s", now=r.now() - timedelta(days=2))
    st.transition(rec, "rejected", actor="owner", reason="wrong-market", now=r.now() - timedelta(days=2))
    st.close_requeued(rec, now=r.now() - timedelta(days=1))
    st.set_requeued({"pair": {"P1": st.now_iso(r.now() - timedelta(days=1))}})
    res = PassResult()
    r.backlog(res)
    assert len([x for x in st.records_for("pair", "P1") if x["state"] == "sent"]) == 1
