"""Identity registry merge with PC-local `pair_identity.json` overlay and `registry_stamp()` (AC-B4, OT-17)."""
from __future__ import annotations

import json
import os
from pathlib import Path

import pytest

from api.data.attention import llm_onboarding_overlay as ov
from api.data.pair_trading import collector, identity, sources
from api.tests.network_guard import deny_network


def _mkt(source_id: str = "binance-spot", market: str = "QQQXUSDT", *, quote: str = "USDT",
         status: str = "verified", ref: str = "venue-check") -> dict:
    return {
        "source_id": source_id,
        "market": market,
        "kind": "spot",
        "quote": quote,
        "multiplier": 1,
        "status": status,
        "evidence": {"method": "venue-field", "ref": ref, "checked_at": "2026-12-12"},
        "listing_start": {"date": "2026-11-01", "at": None, "basis": "venue-onboard-field"},
        "valid_from": None,
        "valid_to": None,
        "flags": [],
    }


def _committed_doc() -> dict:
    return {
        "as_of": "2026-12-01",
        "status": "reviewed",
        "coins": {
            "bitcoin": {
                "symbol": "BTC",
                "alt_ids": ["btc-legacy"],
                "markets": [_mkt("binance-spot", "BTCUSDT", ref="committed-btc")],
                "lineage": [],
            },
        },
        "references": {},
    }


_MTIME_STEP = 0


def _write_overlay(entries: dict) -> Path:
    global _MTIME_STEP
    _MTIME_STEP += 1
    doc = ov.empty(ov.PAIR_IDENTITY)
    doc["entries"] = entries
    p = ov.approved_path(ov.PAIR_IDENTITY)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_bytes(ov.encode(doc))
    st = p.stat()
    os.utime(p, ns=(st.st_atime_ns, st.st_mtime_ns + _MTIME_STEP * 10_000_000))
    return p


@pytest.fixture
def default_registry(tmp_path, monkeypatch):
    deny_network(monkeypatch)
    monkeypatch.setattr(ov, "ROOT_OVERRIDE", tmp_path / "llm_onboarding")
    ov.reset_caches()
    committed = tmp_path / "committed_identity.json"
    committed.write_text(json.dumps(_committed_doc()), encoding="utf-8")
    monkeypatch.delenv(identity.ENV, raising=False)
    monkeypatch.setattr(identity, "DEFAULT_PATH", committed)
    identity._LOADED.clear()
    yield committed
    ov.reset_caches()
    identity._LOADED.clear()


def test_committed_row_wins_per_coin_source_market(default_registry):
    _write_overlay({
        "bitcoin": {
            "symbol": "BTC",
            "markets": [
                _mkt("binance-spot", "BTCUSDT", ref="overlay-should-lose"),
                _mkt("bybit-spot", "BTCUSDT", ref="overlay-new-venue"),
            ],
            "proposal_id": "p1",
            "decided_at": "2026-12-12T00:00:00Z",
        },
    })
    reg = identity.load_registry()
    btc = reg.coins["bitcoin"]
    by_key = {(m.source_id, m.market): m for m in btc.markets}
    assert by_key[("binance-spot", "BTCUSDT")].evidence.ref == "committed-btc"
    assert ("bybit-spot", "BTCUSDT") in by_key
    assert by_key[("bybit-spot", "BTCUSDT")].evidence.ref == "overlay-new-venue"


def test_overlay_adds_new_coins_and_new_rows_only(default_registry):
    _write_overlay({
        "qqqx-protocol": {
            "symbol": "QQQX",
            "markets": [_mkt("binance-spot", "QQQXUSDT")],
            "proposal_id": "p2",
            "decided_at": "2026-12-12T00:00:00Z",
        },
        # Colliding with committed alt_ids must be skipped
        "btc-legacy": {
            "symbol": "BTCL",
            "markets": [_mkt("binance-spot", "BTCLUSDT")],
            "proposal_id": "p3",
            "decided_at": "2026-12-12T00:00:00Z",
        },
    })
    reg = identity.load_registry()
    assert "qqqx-protocol" in reg.coins
    assert reg.coins["qqqx-protocol"].alt_ids == []
    assert reg.coins["qqqx-protocol"].lineage == []
    assert "btc-legacy" not in reg.coins


def test_overlay_row_for_a_committed_coin_with_alt_ids_or_lineage_is_rejected_whole_entry(default_registry):
    bad = ov.empty(ov.PAIR_IDENTITY)
    bad["entries"]["bitcoin"] = {
        "symbol": "BTC",
        "alt_ids": ["extra-alt"],
        "markets": [_mkt("bybit-spot", "BTCUSDT")],
        "proposal_id": "p4",
        "decided_at": "2026-12-12T00:00:00Z",
    }
    p = ov.approved_path(ov.PAIR_IDENTITY)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_bytes(ov.encode(bad))
    reg = identity.load_registry()
    assert len(reg.coins["bitcoin"].markets) == 1
    assert reg.coins["bitcoin"].alt_ids == ["btc-legacy"]


def test_bad_overlay_falls_back_to_the_committed_registry_and_never_raises(default_registry):
    p = ov.approved_path(ov.PAIR_IDENTITY)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text("{corrupt json", encoding="utf-8")
    reg = identity.load_registry()
    assert "bitcoin" in reg.coins
    assert len(reg.coins) == 1


def test_cache_key_is_committed_bytes_plus_overlay_bytes(default_registry, monkeypatch):
    calls = 0
    real_validate = identity._validate

    def spy_validate(doc, known=None):
        nonlocal calls
        calls += 1
        return real_validate(doc, known)

    monkeypatch.setattr(identity, "_validate", spy_validate)
    _write_overlay({
        "qqqx-protocol": {
            "symbol": "QQQX",
            "markets": [_mkt("binance-spot", "QQQXUSDT")],
            "proposal_id": "p1",
            "decided_at": "2026-12-12T00:00:00Z",
        },
    })
    reg1 = identity.load_registry()
    reg2 = identity.load_registry()
    assert reg1 is reg2
    assert calls == 1

    # Rewrite overlay with different bytes -> cache miss and re-validate
    _write_overlay({
        "qqqx-protocol": {
            "symbol": "QQQX",
            "markets": [_mkt("binance-spot", "QQQXUSDT"), _mkt("bybit-spot", "QQQXUSDT")],
            "proposal_id": "p2",
            "decided_at": "2026-12-12T00:00:00Z",
        },
    })
    reg3 = identity.load_registry()
    assert len(reg3.coins["qqqx-protocol"].markets) == 2
    assert calls == 2


def test_explicit_registry_path_setting_ignores_the_overlay(default_registry, monkeypatch):
    _write_overlay({
        "qqqx-protocol": {
            "symbol": "QQQX",
            "markets": [_mkt("binance-spot", "QQQXUSDT")],
            "proposal_id": "p1",
            "decided_at": "2026-12-12T00:00:00Z",
        },
    })
    monkeypatch.setenv(identity.ENV, str(default_registry))
    reg = identity.load_registry()
    assert "qqqx-protocol" not in reg.coins
    assert "bitcoin" in reg.coins


def test_overlay_false_returns_the_committed_registry_only(default_registry):
    _write_overlay({
        "qqqx-protocol": {
            "symbol": "QQQX",
            "markets": [_mkt("binance-spot", "QQQXUSDT")],
            "proposal_id": "p1",
            "decided_at": "2026-12-12T00:00:00Z",
        },
    })
    reg = identity.load_registry(overlay=False)
    assert "qqqx-protocol" not in reg.coins
    assert "bitcoin" in reg.coins


def test_merged_registry_passes_the_existing_validation_including_unknown_source(default_registry):
    # Overlay entry referencing a source not in the passed `rows` falls back to committed registry
    _write_overlay({
        "qqqx-protocol": {
            "symbol": "QQQX",
            "markets": [_mkt("bybit-spot", "QQQXUSDT")],
            "proposal_id": "p1",
            "decided_at": "2026-12-12T00:00:00Z",
        },
    })
    known = sources.load()
    subset = {"binance-spot": known["binance-spot"]}
    reg = identity.load_registry(rows=subset)
    assert "bitcoin" in reg.coins
    assert "qqqx-protocol" not in reg.coins


def test_registry_stamp_changes_with_either_file(default_registry):
    s0 = identity.registry_stamp()
    p = _write_overlay({
        "qqqx-protocol": {
            "symbol": "QQQX",
            "markets": [_mkt("binance-spot", "QQQXUSDT")],
            "proposal_id": "p1",
            "decided_at": "2026-12-12T00:00:00Z",
        },
    })
    s1 = identity.registry_stamp()
    assert s1 != s0

    # Mutate committed file
    doc = _committed_doc()
    doc["as_of"] = "2026-12-02"
    default_registry.write_text(json.dumps(doc), encoding="utf-8")
    st = default_registry.stat()
    os.utime(default_registry, ns=(st.st_atime_ns, st.st_mtime_ns + 2_000_000))
    s2 = identity.registry_stamp()
    assert s2 != s1

    # Mutate overlay file again
    _write_overlay({
        "qqqx-protocol": {
            "symbol": "QQQX",
            "markets": [_mkt("binance-spot", "QQQXUSDT"), _mkt("bybit-spot", "QQQXUSDT")],
            "proposal_id": "p2",
            "decided_at": "2026-12-12T00:00:00Z",
        },
    })
    s3 = identity.registry_stamp()
    assert s3 != s2 and p.exists()


def test_registry_stamp_is_stable_when_nothing_changed(default_registry):
    _write_overlay({
        "qqqx-protocol": {
            "symbol": "QQQX",
            "markets": [_mkt("binance-spot", "QQQXUSDT")],
            "proposal_id": "p1",
            "decided_at": "2026-12-12T00:00:00Z",
        },
    })
    assert identity.registry_stamp() == identity.registry_stamp()


def test_overlay_coin_is_listed_by_collector_series(default_registry, tmp_path, monkeypatch):
    # Approve binance-spot for collect in tmp sources copy
    src_path = Path(os.environ["PAIR_TRADING_SOURCES_PATH"])
    doc = json.loads(src_path.read_text(encoding="utf-8"))
    for r in doc["sources"]:
        if r["id"] == "binance-spot":
            r["approval"] = {
                "status": "approved",
                "date": "2026-12-01",
                "scope": {"collect": True, "retain": True, "display": True, "retain_raw": False},
                "record_ref": "test",
            }
    src_path.write_text(json.dumps(doc), encoding="utf-8")
    _write_overlay({
        "qqqx-protocol": {
            "symbol": "QQQX",
            "markets": [_mkt("binance-spot", "QQQXUSDT")],
            "proposal_id": "p1",
            "decided_at": "2026-12-12T00:00:00Z",
        },
    })
    listed = collector.series("bars")
    assert any(cid == "qqqx-protocol" and sid == "binance-spot" and m.market == "QQQXUSDT" for cid, sid, m in listed)


def test_every_listed_cache_key_changes_when_the_overlay_changes(default_registry, monkeypatch):
    from datetime import date, datetime, timezone
    from api.analytics.pair_trading import (
        activity,
        co_movement,
        conditions,
        pair,
        pair_context,
        screen,
    )
    from api.analytics.attention import narratives
    from api.data.pair_trading import universe as universe_data

    now = datetime(2026, 12, 12, 12, 0, tzinfo=timezone.utc)
    pu = universe_data.PairUniverse(
        as_of="2026-12-12",
        reason="ok",
        coins=[
            universe_data.UniverseRow(symbol="BTC", coin_id="bitcoin", name="Bitcoin", market_cap_rank=1),
            universe_data.UniverseRow(symbol="QQQX", coin_id="qqqx-protocol", name="Qqqx", market_cap_rank=20),
        ],
        memberships=narratives.memberships(narratives.load_narratives(), 1),
    )

    def _bump(step_id: int) -> None:
        _write_overlay({
            "qqqx-protocol": {
                "symbol": "QQQX",
                "markets": [_mkt("binance-spot", "QQQXUSDT", ref=f"rev-{step_id}")],
                "proposal_id": f"p{step_id}",
                "decided_at": "2026-12-12T00:00:00Z",
            },
        })

    _bump(0)
    # 1. screen.store_token
    t0 = screen.store_token(("1h",))
    _bump(1)
    t1 = screen.store_token(("1h",))
    assert t1 != t0
    assert screen.store_token(("1h",)) == t1

    # Helper to verify a module's cached() recomputes on overlay rewrite and hits cache when unchanged
    def _check_site(name: str, mod, helper_attr: str, invoke):
        screen.clear_cache()
        calls = 0
        real = getattr(mod, helper_attr)

        def spy(*a, **k):
            nonlocal calls
            calls += 1
            return real(*a, **k)

        monkeypatch.setattr(mod, helper_attr, spy)
        _bump(10)
        invoke()
        invoke()
        assert calls == 1, f"{name}: expected cache hit on unchanged overlay, got {calls}"
        _bump(11)
        invoke()
        assert calls == 2, f"{name}: expected cache miss on changed overlay, got {calls}"

    _check_site("screen.build_screen", screen, "_compute",
                lambda: screen.build_screen("day", "1h", "usd", [], now, universe=pu))
    _check_site("activity.build_activity", activity, "_compute",
                lambda: activity.build_activity("BTC", "QQQX", now, universe=pu))
    _check_site("pair_context.build_context", pair_context, "_compute",
                lambda: pair_context.build_context("BTC", "QQQX", "1h", "30d", 0.5, now, universe=pu))
    _check_site("conditions.build_conditions", conditions, "_compute",
                lambda: conditions.build_conditions("1h", now, universe=pu))
    _check_site("co_movement.build_co_movement", co_movement, "_compute",
                lambda: co_movement.build_co_movement("1h", "30d", [], None, now, universe=pu))
    _check_site("co_movement.build_co_movement_grid", co_movement, "_grid",
                lambda: co_movement.build_co_movement_grid("BTC", now, universe=pu))
    _check_site("pair.build_pair", pair, "_compute",
                lambda: pair.build_pair("BTC", "QQQX", "day", "1h", 0.5, 1000.0, now, universe=pu))


def test_timeline_index_fingerprints_the_overlay_file(default_registry, tmp_path, monkeypatch):
    from datetime import date
    from api.analytics.pair_trading import timeline_index

    # data_key includes overlay path string (no I/O)
    dk1 = timeline_index.data_key()
    assert str(ov.approved_path(ov.PAIR_IDENTITY)) in dk1
    monkeypatch.setattr(ov, "ROOT_OVERRIDE", tmp_path / "llm_onboarding_other")
    dk2 = timeline_index.data_key()
    assert dk2 != dk1
    monkeypatch.setattr(ov, "ROOT_OVERRIDE", tmp_path / "llm_onboarding")

    # Manager Source for identity includes overlay file and fingerprint changes on rewrite
    _write_overlay({
        "qqqx-protocol": {
            "symbol": "QQQX",
            "markets": [_mkt("binance-spot", "QQQXUSDT", ref="tl-1")],
            "proposal_id": "p1",
            "decided_at": "2026-12-12T00:00:00Z",
        },
    })
    mgr = timeline_index.IndexManager()
    src1 = mgr.discover()["identity"]
    assert any(p == ov.approved_path(ov.PAIR_IDENTITY) for _rel, p in src1.files)
    fp1 = src1.fp

    _write_overlay({
        "qqqx-protocol": {
            "symbol": "QQQX",
            "markets": [_mkt("binance-spot", "QQQXUSDT", ref="tl-2")],
            "proposal_id": "p2",
            "decided_at": "2026-12-12T00:00:00Z",
        },
    })
    src2 = mgr.discover()["identity"]
    assert src2.fp != fp1

