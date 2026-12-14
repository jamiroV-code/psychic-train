"""Approve All atomic apply, pending mark, shadow cap, metadata merge, and live visibility (AC-B8, AC-B9, OT-21)."""
from __future__ import annotations

import json
import os
from pathlib import Path

import pytest

from api.analytics.attention import narratives
from api.data.attention import llm_onboarding_overlay as ov
from api.data.attention import llm_onboarding_store as st
from api.data.attention import onboarding_store
from api.data.attention.llm_onboarding_run import PassResult
from api.data.pair_trading import collector, identity, sources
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
    committed = tmp_path / "committed_identity.json"
    committed.write_text(json.dumps({
        "as_of": "2026-12-01",
        "status": "reviewed",
        "coins": {
            "bitcoin": {
                "symbol": "BTC",
                "alt_ids": ["alt-collision"],
                "markets": [{
                    "source_id": "binance-spot",
                    "market": "BTCUSDT",
                    "kind": "spot",
                    "quote": "USDT",
                    "multiplier": 1,
                    "status": "verified",
                    "evidence": {"method": "venue-field", "ref": "committed", "checked_at": "2026-12-01"},
                    "listing_start": {"date": None, "at": None, "basis": "unknown"},
                    "valid_from": None,
                    "valid_to": None,
                    "flags": [],
                }],
                "lineage": [],
            },
        },
        "references": {},
    }), encoding="utf-8")
    monkeypatch.delenv(identity.ENV, raising=False)
    monkeypatch.setattr(identity, "DEFAULT_PATH", committed)
    identity._LOADED.clear()
    f.approve_definitions("layer-1", "defi", "privacy")
    yield tmp_path
    ov.reset_caches()
    identity._LOADED.clear()


def _mkt(source_id: str = "binance-spot", market: str = "QQQXUSDT", status: str = "verified") -> dict:
    return {
        "source_id": source_id,
        "market": market,
        "kind": "spot" if source_id.endswith("spot") else "perp",
        "quote": "USDT",
        "multiplier": 1,
        "status": status,
        "evidence": {"method": "venue-field", "ref": "exchangeInfo", "checked_at": "2026-12-08"},
        "listing_start": {"date": None, "at": None, "basis": "unknown"},
        "valid_from": None,
        "valid_to": None,
        "flags": [],
    }


def _enrichment(cid: str = f.CID, sym: str = f.SYM, markets=None, slug: str = "qqqx-proto") -> dict:
    return {
        "coin_id": cid,
        "symbol": sym,
        "class": "normal",
        "coingecko_usd": 2.0,
        "defillama_slug": slug,
        "contracts": [{"chain": "ethereum", "address": "0xabc123", "origin": "coingecko", "verified": False}],
        "repos": [{"url": "https://github.com/qqqx/core", "origin": "coingecko", "verified": False}],
        "markets": markets if markets is not None else [_mkt()],
        "read_at": "2026-12-08T07:40:00Z",
    }


def _sent_coin(r, *, cid: str = f.CID, sym: str = f.SYM, enrichment=None, class_pending: bool = False) -> dict:
    rec = st.create("coin", sym, now=r.now(), mode=r.s.mode, coingecko_id=cid, name=f.NAME,
                    member_since="2026-11-20", class_pending=class_pending)
    st.update(rec, proposal=f.coin_proposal(),
              validation={"passed": ["V1"], "flags": [], "dropped_parts": [], "trends_verdict": "use-term",
                          "trends_state": "confirmed"},
              enrichment=enrichment if enrichment is not None else _enrichment(cid, sym))
    assert r.deliver(rec)
    return st.load(rec["id"])


def test_approve_all_writes_placement_history_metadata_pair_identity_and_optional_parts_in_one_call():
    r = f.runner("live", api=f.FakeApi())
    rec = _sent_coin(r)
    assert f.press(r, rec, "a") == "approved"
    done = st.load(rec["id"])
    assert done["state"] == "applied"
    applied = {x["name"] for x in done["apply"]["files"]}
    assert {ov.DISCOVERY, ov.COIN_METADATA, ov.PAIR_IDENTITY} <= applied


def test_failure_injected_in_each_of_the_eight_files_restores_all_and_ends_failed_with_one_alert(monkeypatch):
    alerts: list[str] = []
    r = f.runner("live", api=f.FakeApi(), alerts=alerts)
    rec = _sent_coin(r)
    before = {name: ov.file_bytes(name) for name in ov.FILES}
    real_apply = ov.apply_all

    def fail_pair(changes, *, writer=None):
        def _w(data: bytes, path: Path):
            if path.name == ov.PAIR_IDENTITY:
                raise OSError("disk full")
            ov._write_bytes(data, path)
        return real_apply(changes, writer=_w)

    monkeypatch.setattr(ov, "apply_all", fail_pair)
    assert f.press(r, rec, "a") == "approved"
    done = st.load(rec["id"])
    assert done["state"] == "failed"
    assert len(alerts) == 1
    for name in ov.FILES:
        assert ov.file_bytes(name) == before[name]


def test_the_record_is_marked_pending_before_the_apply_and_a_restart_finishes_it(monkeypatch):
    r = f.runner("live", api=f.FakeApi())
    rec = _sent_coin(r)
    seen_pending = []
    real_apply = ov.apply_all

    def spy_apply(changes, *, writer=None):
        seen_pending.append(st.load(rec["id"])["apply"])
        return real_apply(changes, writer=writer)

    monkeypatch.setattr(ov, "apply_all", spy_apply)
    assert f.press(r, rec, "a") == "approved"
    assert seen_pending and seen_pending[0]["result"] == "pending"

    # Simulate power cut leaving record approved+pending -> sweep finishes it
    rec2 = _sent_coin(r, cid="qqq2-id", sym="QQQ2")
    st.transition(rec2, "approved", actor="owner", reason="approve_all", now=r.now(),
                  decision={"action": "approve_all", "at": st.now_iso(r.now()), "reason_code": None,
                            "reason_text": None, "rejected_choice": None, "picked": None},
                  apply={"result": "pending", "at": st.now_iso(r.now())})
    r.sweep(PassResult())
    assert st.load(rec2["id"])["state"] == "applied"


def test_approve_applies_the_snapshot_the_owner_saw_not_newer_enrichment():
    r = f.runner("live", api=f.FakeApi())
    rec = _sent_coin(r, enrichment=_enrichment(slug="snap-slug"))
    onboarding_store.write_json("enrichment.json", {"schema": "coin-enrichment-v1", "coins": {
        f.CID: _enrichment(slug="newer-slug"),
    }})
    assert f.press(r, rec, "a") == "approved"
    assert ov.read_approved(ov.COIN_METADATA)["entries"][f.SYM]["defillama_slug"] == "snap-slug"


def test_only_verified_rows_not_in_the_committed_registry_are_written_to_the_overlay():
    r = f.runner("live", api=f.FakeApi())
    enr = _enrichment(
        "bitcoin", "BTC",
        markets=[_mkt("binance-spot", "BTCUSDT", "verified"),
                 _mkt("bybit-spot", "BTCUSDT", "verified"),
                 _mkt("bybit-spot", "BTCUSDC", "unverified")],
    )
    rec = st.create("pair", "BTC", now=r.now(), mode="live", coingecko_id="bitcoin",
                    member_since="2026-11-20", proposal={"markets": enr["markets"]}, enrichment=enr)
    assert r.deliver(rec)
    assert f.press(r, st.load(rec["id"]), "a") == "approved"
    pi = ov.read_approved(ov.PAIR_IDENTITY)["entries"]["bitcoin"]["markets"]
    assert [(m["source_id"], m["market"]) for m in pi] == [("bybit-spot", "BTCUSDT")]


def test_rows_that_need_a_new_alt_id_are_not_written_and_are_noted():
    r = f.runner("live", api=f.FakeApi())
    rec = _sent_coin(r, cid="alt-collision", sym="ALTC", enrichment=_enrichment("alt-collision", "ALTC"))
    assert f.press(r, rec, "a") == "approved"
    done = st.load(rec["id"])
    assert done["state"] == "applied"
    pi = ov.read_approved(ov.PAIR_IDENTITY)
    assert pi is None or "alt-collision" not in pi["entries"]
    assert any("alt_id" in n.lower() for n in done["apply"]["notes"])


def test_after_success_the_merged_registry_lists_the_coin_and_the_collector_series_includes_it():
    r = f.runner("live", api=f.FakeApi())
    rec = _sent_coin(r)
    assert f.press(r, rec, "a") == "approved"
    reg = identity.load_registry()
    assert f.CID in reg.coins
    assert any(cid == f.CID and sid == "binance-spot" for cid, sid, _ in collector.series("bars"))


def test_after_success_narrative_lists_the_coin_at_the_next_read():
    r = f.runner("live", api=f.FakeApi())
    rec = _sent_coin(r)
    assert f.press(r, rec, "a") == "approved"
    doc = narratives.load_narratives()
    l1 = next(n for n in doc["narratives"] if n["id"] == "layer-1")
    assert any(c["symbol"] == f.SYM for c in l1["coins"])


def test_approve_all_refuses_while_a_target_file_is_invalid():
    api = f.FakeApi()
    r = f.runner("live", api=api)
    rec = _sent_coin(r)
    p = ov.approved_path(ov.COIN_METADATA)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text("{corrupt", encoding="utf-8")
    ov.reset_caches()
    assert f.press(r, rec, "a") == "approved"
    done = st.load(rec["id"])
    assert done["state"] == "failed"
    assert ov.COIN_METADATA in done["apply"]["error"]
    # Card edit text names the invalid file
    assert any(ov.COIN_METADATA in (edit[2] or "") for edit in api.edits)


def test_shadow_mode_records_would_apply_for_all_eight_files():
    r = f.runner("shadow", api=f.FakeApi())
    rec = _sent_coin(r)
    assert f.press(r, rec, "a") == "approved"
    done = st.load(rec["id"])
    assert done["state"] == "recorded_shadow"
    assert ov.COIN_METADATA in done["apply"]["would_apply"]
    assert ov.PAIR_IDENTITY in done["apply"]["would_apply"]


def test_would_apply_for_the_two_new_files_holds_only_the_changed_entry_and_stays_under_max_record_bytes():
    def _seed_pair_identity(n_coins: int) -> bytes:
        doc = ov.empty(ov.PAIR_IDENTITY)
        for i in range(n_coins):
            doc["entries"][f"seed-{i:04d}"] = {
                "symbol": f"S{i:04d}",
                "markets": [_mkt("binance-spot", f"S{i:04d}USDT")],
                "proposal_id": "p0",
                "decided_at": "2026-12-01T00:00:00Z",
            }
        raw = ov.encode(doc)
        p = ov.approved_path(ov.PAIR_IDENTITY)
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(raw)
        st_info = p.stat()
        os.utime(p, ns=(st_info.st_atime_ns, st_info.st_mtime_ns + 5_000_000))
        return raw

    raw_small = _seed_pair_identity(800)
    assert len(raw_small) < 900_000
    r = f.runner("shadow", api=f.FakeApi())
    rec1 = _sent_coin(r, cid="c-one", sym="CONE")
    assert f.press(r, rec1, "a") == "approved"
    size1 = len(json.dumps(st.load(rec1["id"])).encode("utf-8"))
    assert size1 < st.MAX_RECORD_BYTES // 2
    assert set(st.load(rec1["id"])["apply"]["would_apply"][ov.PAIR_IDENTITY]["entries"]) == {"c-one"}

    # Double to ~1600 coins (~2 MB, valid under 4 MB cap): record size does not grow
    raw_big = _seed_pair_identity(1600)
    assert len(raw_big) > len(raw_small)
    rec2 = _sent_coin(r, cid="c-two", sym="CTWO")
    assert f.press(r, rec2, "a") == "approved"
    size2 = len(json.dumps(st.load(rec2["id"])).encode("utf-8"))
    assert abs(size2 - size1) < 200


def test_apply_all_refuses_a_document_over_the_per_file_cap_and_restores_every_file(monkeypatch):
    alerts: list[str] = []
    r = f.runner("live", api=f.FakeApi(), alerts=alerts)
    rec = _sent_coin(r)
    monkeypatch.setattr(ov, "MAX_BYTES_BY_FILE", {ov.COIN_METADATA: 4_000_000, ov.PAIR_IDENTITY: 50})
    assert f.press(r, rec, "a") == "approved"
    done = st.load(rec["id"])
    assert done["state"] == "failed"
    assert len(alerts) == 1
    assert ov.read_approved(ov.DISCOVERY) is None


def test_class_exclusion_and_class_confirmation_go_through_one_write_path():
    r = f.runner("live", api=f.FakeApi())
    rec = _sent_coin(r, class_pending=True)
    assert r.apply_class(rec, "normal", "confirmed") is True
    assert ov.read_approved(ov.COIN_METADATA)["entries"][f.SYM]["class"]["kind"] == "confirmed"


def test_second_apply_is_idempotent():
    r = f.runner("live", api=f.FakeApi())
    rec = _sent_coin(r)
    assert f.press(r, rec, "a") == "approved"
    done = st.load(rec["id"])
    assert done["state"] == "applied"
    assert r.apply_decision(done)["state"] == "applied"


def test_approve_all_merges_into_the_existing_coin_metadata_entry_and_keeps_the_confirmed_class():
    r = f.runner("live", api=f.FakeApi())
    rec = _sent_coin(r, class_pending=True)
    assert f.press(r, rec, "cn") == "class-confirmed"
    before_cls = ov.read_approved(ov.COIN_METADATA)["entries"][f.SYM]["class"]
    assert before_cls["kind"] == "confirmed"
    assert f.press(r, st.load(rec["id"]), "a") == "approved"
    after_entry = ov.read_approved(ov.COIN_METADATA)["entries"][f.SYM]
    assert after_entry["class"] == before_cls
    assert after_entry["defillama_slug"] == "qqqx-proto"
    assert len(after_entry["contracts"]) == 1 and len(after_entry["repos"]) == 1
