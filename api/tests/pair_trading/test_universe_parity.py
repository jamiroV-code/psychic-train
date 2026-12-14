"""AC-2: the section's list is the narrative page's eligible list for the same snapshot, coin for coin."""
from __future__ import annotations

import json
from datetime import date, datetime, timezone

from api.analytics.attention import discovery as disc
from api.analytics.attention import universe as universe_mod
from api.analytics.attention.universe import load_universe_rows
from api.analytics.pair_trading import universe as ua
from api.data.pair_trading import universe as ud
from api.tests.pair_trading.conftest import ROWS, SNAPSHOT_DATE

T = date(2026, 11, 17)
NOW = datetime(2026, 11, 17, 6, 0, tzinfo=timezone.utc)


def _eligible():
    rows, _ = load_universe_rows()
    return disc.eligibility(disc.load_config(), rows, today=T).eligible


def test_universe_equals_narrative_eligible_list_coin_for_coin(seeded):
    resp = ua.build_universe(T, NOW)
    expected = _eligible()
    assert [c.symbol for c in resp.coins] == expected
    assert "USDC" not in expected and len(expected) >= 8
    assert resp.count == len(expected) == disc.build_discovery(7, today=T).eligible_size
    assert resp.parity.match and resp.parity.narrative_eligible_count == len(expected)
    assert (resp.as_of.state, resp.as_of.value, resp.as_of.prov.source_id) == ("ok", SNAPSHOT_DATE,
                                                                              "attention-universe")


def test_coin_with_no_market_anywhere_is_listed_as_no_market_data_source(seeded):
    coin = next(c for c in ua.build_universe(T, NOW).coins if c.symbol == "QZX")
    assert coin.price_source.state == "no-market-data-source" and coin.price_source.value is None
    assert {m.state for m in coin.markets} == {"no-market-data-source", "source-not-approved"}
    assert all(m.market is None and m.registry_status is None for m in coin.markets)


def test_changing_the_snapshot_changes_the_list(seeded):
    before = [c.symbol for c in ua.build_universe(T, NOW).coins]
    seeded("2026-11-17", [r for r in ROWS if r["symbol"] != "PEPE"]
           + [{"id": "aptos", "symbol": "APT", "name": "Aptos", "market_cap": 1.5e9, "volume_24h": 5e7, "rank": 28}])
    resp = ua.build_universe(T, NOW)
    after = [c.symbol for c in resp.coins]
    assert "PEPE" in before and "PEPE" not in after and "APT" in after
    assert after == _eligible() and resp.as_of.value == "2026-11-17"


def test_enforce_ledger_with_exit_band_member_keeps_parity(seeded, tmp_path, monkeypatch):
    from api.data.attention import onboarding_settings, onboarding_store
    band = {"id": "band-fixture", "symbol": "BNDX", "name": "Band member", "market_cap": 1e6, "volume_24h": 3e7,
            "rank": 105}
    seeded(SNAPSHOT_DATE, [*ROWS, band])
    s = json.loads(onboarding_settings.SETTINGS_PATH.read_text())
    p = tmp_path / "onboarding.json"
    p.write_text(json.dumps({**s, "mode": "enforce"}))
    monkeypatch.setattr(onboarding_settings, "SETTINGS_PATH", p)

    def entry(symbol):
        return {"symbol": symbol, "state": "member", "first_seen": "2026-10-01", "last_in_top100": "2026-11-10",
                "last_in_top120": "2026-11-16", "consecutive_top100": 0, "consecutive_outside120": 0,
                "class": "normal", "class_evidence": {}, "class_source": "auto", "seeded": False,
                "updated": "2026-11-16"}
    led = {"last_advanced_date": "2026-11-16", "seeded_at": "2026-10-01",
           "coins": {"band-fixture": entry("BNDX"), **{r["id"]: entry(r["symbol"]) for r in ROWS}}}
    onboarding_store.write_ledger(led)
    expected = _eligible()
    resp = ua.build_universe(T, NOW)
    assert "BNDX" in expected
    assert [c.symbol for c in resp.coins] == expected
    assert resp.count == disc.build_discovery(7, today=T).eligible_size
    bndx = next(c for c in resp.coins if c.symbol == "BNDX")
    assert (bndx.coin_id, bndx.market_cap_rank) == ("band-fixture", 105)


def test_market_cap_rank_is_row_rank_else_list_position(seeded):
    coins = {c.symbol: c for c in ua.build_universe(T, NOW).coins}
    assert coins["SHIB"].market_cap_rank == 11
    rows, _ = load_universe_rows()
    assert coins["STX"].market_cap_rank == [r["symbol"] for r in rows].index("STX") + 1


def test_no_universe_rows_gives_an_empty_list_with_the_reason(isolated_cache):
    resp = ua.build_universe(T, NOW)
    assert resp.coins == [] and resp.count == 0
    assert resp.as_of.state == "missing" and "reference-missing" in resp.as_of.reason
    assert ud.load(T).reason == "reference-missing"


def test_reference_override_gives_symbol_only_rows_and_a_missing_date(seeded, tmp_path, monkeypatch):
    doc = json.loads(universe_mod.UNIVERSE_PATH.read_text())
    doc["reference"] = ["SHIB", "MNT"]
    p = tmp_path / "attention_universe.json"
    p.write_text(json.dumps(doc))
    monkeypatch.setattr(universe_mod, "UNIVERSE_PATH", p)
    resp = ua.build_universe(T, NOW)
    assert [c.symbol for c in resp.coins] == _eligible() == ["SHIB", "MNT"]
    assert all(c.coin_id is None and c.price_source.state == "no-market-data-source" for c in resp.coins)
    assert resp.as_of.state == "missing" and resp.as_of.value is None


def test_pair_trading_list_equals_the_discovery_eligible_list_with_overlays(seeded, tmp_path, monkeypatch):
    from api.data.attention import llm_onboarding_overlay as ov

    monkeypatch.setattr(ov, "ROOT_OVERRIDE", tmp_path / "llm_ov")
    ov.reset_caches()
    doc = ov.empty(ov.COIN_METADATA)
    doc["entries"] = {
        "PEPE": {
            "coin_id": "pepe",
            "proposal_id": "rec-pepe-1",
            "decided_at": "2026-11-17T00:00:00Z",
            "class": {
                "value": "stablecoin",
                "kind": "excluded",
                "reason": "owner",
                "decided_by": "owner",
                "decided_at": "2026-11-17T00:00:00Z",
            },
        }
    }
    res = ov.apply_all({ov.COIN_METADATA: doc})
    assert res.ok, res.error
    expected = _eligible()
    resp = ua.build_universe(T, NOW)
    assert "PEPE" not in expected
    assert [c.symbol for c in resp.coins] == expected
    assert resp.parity.match
    ov.reset_caches()


def test_overlay_exclusion_removes_the_coin_from_both_lists_in_shadow_and_enforce(seeded, tmp_path, monkeypatch):
    from api.data.attention import llm_onboarding_overlay as ov, onboarding_settings, onboarding_store

    monkeypatch.setattr(ov, "ROOT_OVERRIDE", tmp_path / "llm_ov")
    ov.reset_caches()
    doc = ov.empty(ov.COIN_METADATA)
    doc["entries"] = {
        "PEPE": {
            "coin_id": "pepe",
            "proposal_id": "rec-pepe-2",
            "decided_at": "2026-11-17T00:00:00Z",
            "class": {
                "value": "wrapped_staked",
                "kind": "excluded",
                "reason": "owner",
                "decided_by": "owner",
                "decided_at": "2026-11-17T00:00:00Z",
            },
        }
    }
    assert ov.apply_all({ov.COIN_METADATA: doc}).ok

    # Shadow mode
    assert "PEPE" not in _eligible()
    assert "PEPE" not in [c.symbol for c in ua.build_universe(T, NOW).coins]

    # Enforce mode
    s = json.loads(onboarding_settings.SETTINGS_PATH.read_text())
    p = tmp_path / "onboarding.json"
    p.write_text(json.dumps({**s, "mode": "enforce"}))
    monkeypatch.setattr(onboarding_settings, "SETTINGS_PATH", p)
    onboarding_store.write_ledger({
        "rule_version": 2,
        "last_advanced_date": "2026-11-16",
        "coins": {
            r["id"]: {
                "symbol": r["symbol"], "state": "member", "first_seen": "2026-10-01",
                "last_in_top100": "2026-11-16", "last_in_top120": "2026-11-16",
                "consecutive_top100": 14, "consecutive_outside120": 0,
                "class": "normal", "class_evidence": {}, "class_source": "auto",
                "seeded": False, "updated": "2026-11-16", "resolver": {},
            }
            for r in ROWS
        },
    })
    assert "PEPE" not in _eligible()
    assert [c.symbol for c in ua.build_universe(T, NOW).coins] == _eligible()
    ov.reset_caches()

