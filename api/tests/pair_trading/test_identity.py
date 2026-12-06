"""Identity registry on the three AC-3 trap cases (fixture) plus the committed file's shape."""
from __future__ import annotations

import json
import shutil
from datetime import date
from pathlib import Path

import pytest

from api.data.pair_trading import identity, sources

FIXTURE = Path(__file__).parent / "fixtures" / "identity" / "identity.json"
BAR_SOURCES = ("binance-usdm", "binance-spot", "bybit-linear")


def approve(monkeypatch, tmp_path, ids=BAR_SOURCES):
    """A tmp copy of the real source file with the named bar sources approved (fixture only)."""
    doc = json.loads(sources.DEFAULT_PATH.read_text())
    for r in doc["sources"]:
        if r["id"] in ids:
            r["approval"] = {"status": "approved", "date": "2026-11-17",
                             "scope": {"collect": True, "retain": True, "display": True, "retain_raw": False},
                             "record_ref": "test fixture"}
    p = tmp_path / "sources-approved.json"
    p.write_text(json.dumps(doc))
    monkeypatch.setenv("PAIR_TRADING_SOURCES_PATH", str(p))


def test_collect_approval_without_display_reads_source_not_approved(tmp_path, monkeypatch):
    p = tmp_path / "identity-display.json"
    shutil.copyfile(FIXTURE, p)
    monkeypatch.setenv("PAIR_TRADING_IDENTITY_PATH", str(p))
    doc = json.loads(sources.DEFAULT_PATH.read_text())
    for r in doc["sources"]:
        if r["id"] == "binance-usdm":
            r["approval"] = {"status": "approved", "date": "2026-11-17", "record_ref": "test fixture",
                             "scope": {"collect": True, "retain": True, "display": False, "retain_raw": False}}
    s = tmp_path / "sources-collect-only.json"
    s.write_text(json.dumps(doc))
    monkeypatch.setenv("PAIR_TRADING_SOURCES_PATH", str(s))
    assert identity.state_for("shiba-inu", "binance-usdm") == "source-not-approved"     # the page needs display
    assert identity.state_for("shiba-inu", "binance-usdm", action="collect") == "ok"
    rows = sources.load()
    assert identity.state_for("shiba-inu", "binance-usdm", rows=rows) == "source-not-approved"
    p.write_text(json.dumps(doc))
    monkeypatch.setenv("PAIR_TRADING_SOURCES_PATH", str(p))


@pytest.fixture
def fixture_registry(tmp_path, monkeypatch):
    p = tmp_path / "identity-fixture.json"
    shutil.copyfile(FIXTURE, p)
    monkeypatch.setenv("PAIR_TRADING_IDENTITY_PATH", str(p))
    approve(monkeypatch, tmp_path)
    return p


def test_same_ticker_market_is_identity_unverified_with_no_figure(fixture_registry):
    assert identity.state_for("pump-fun", "binance-usdm") == "identity-unverified"
    assert identity.verified_market("pump-fun", "binance-usdm") is None
    assert identity.state_for("pump-fun", "bybit-linear") == "ok"
    assert identity.verified_market("pump-fun", "bybit-linear").market == "PUMPFUNUSDT"


def test_renamed_coin_is_one_coin_with_the_change_in_lineage(fixture_registry):
    reg = identity.load_registry()
    assert "matic-network" not in reg.coins
    new, old = identity.entry("polygon-ecosystem-token"), identity.entry("matic-network")
    assert new == old and new.symbol == "POL"
    assert [(r.prior_symbol, r.change) for r in new.lineage] == [("MATIC", "rename")]
    assert identity.verified_market("matic-network", "binance-spot").market == "POLUSDT"   # legacy row never wins
    assert [m.status for m in identity.markets_for("polygon-ecosystem-token", "bars")] == ["verified", "legacy"]


def test_thousand_unit_market_is_expressed_per_coin(fixture_registry):
    m = identity.verified_market("shiba-inu", "binance-usdm")
    assert m.multiplier == 1000
    # 1000SHIB trades at 0.012 USDT -> one SHIB is 0.000012 USDT (hand-computed)
    assert identity.to_coin_units(0.012, m) == pytest.approx(0.000012, rel=1e-12)
    assert identity.to_coin_units(1000 * 0.0000081, m) == pytest.approx(0.0000081, rel=1e-12)


def test_redenomination_without_ratio_leaves_earlier_history_unverified(fixture_registry):
    assert identity.state_for("sky", "binance-spot") == "ok"
    assert identity.history_state("sky", "binance-spot", date(2024, 9, 17)) == "identity-unverified"
    assert identity.history_state("sky", "binance-spot", date(2024, 9, 18)) == "ok"
    doc = json.loads(fixture_registry.read_text())
    doc["coins"]["sky"]["lineage"][0]["ratio"] = 24000
    fixture_registry.write_text(json.dumps(doc))
    assert identity.history_state("sky", "binance-spot", date(2024, 9, 17)) == "ok"


def test_unknown_coingecko_id_is_no_market_data_source_not_an_error(fixture_registry):
    assert identity.state_for("not-a-listed-coin", "binance-usdm") == "no-market-data-source"
    assert identity.state_for(None, "binance-usdm") == "no-market-data-source"
    assert identity.markets_for("not-a-listed-coin", "bars") == []


def test_absent_source_row_is_no_market_data_source(fixture_registry):
    assert identity.state_for("shiba-inu", "bybit-linear") == "no-market-data-source"


def test_unapproved_source_reads_source_not_approved_even_when_verified(fixture_registry, tmp_path, monkeypatch):
    approve(monkeypatch, tmp_path, ids=())
    assert identity.state_for("shiba-inu", "binance-usdm") == "source-not-approved"


@pytest.mark.parametrize("mutate,needle", [
    (lambda c: c["markets"][0].update(status="maybe"), "shiba-inu"),
    (lambda c: c["markets"][0].update(multiplier=0), "shiba-inu"),
    (lambda c: c["markets"][0].update(source_id="ghost-venue"), "shiba-inu.*ghost-venue"),
    (lambda c: c["markets"][0]["evidence"].update(method=None), "shiba-inu"),
    (lambda c: c.pop("symbol"), "shiba-inu"),
])
def test_bad_registry_row_fails_loudly_with_the_coin_named(fixture_registry, mutate, needle):
    doc = json.loads(fixture_registry.read_text())
    mutate(doc["coins"]["shiba-inu"])
    fixture_registry.write_text(json.dumps(doc))
    with pytest.raises(identity.IdentityError, match=needle):
        identity.load_registry()


def test_alt_id_used_twice_fails(fixture_registry):
    doc = json.loads(fixture_registry.read_text())
    doc["coins"]["sky"]["alt_ids"] = ["matic-network"]
    fixture_registry.write_text(json.dumps(doc))
    with pytest.raises(identity.IdentityError, match="matic-network"):
        identity.load_registry()


def test_committed_registry_is_the_owner_reviewed_probe_proposal():
    """G6 (owner approval 2026-11-17) plus the Phase 02 Step 0.10f differences of the probe-v2 run 2026-11-19 (owner
    approval 2026-11-19, six USD-quoted spot rows rejected); lineage kept with `ratio: null`; a multiplier other than
    1 is verified only from a venue field or the price check (rules 9, 10), else it carries the spelling flag."""
    reg = identity.load_registry()
    assert reg.status == "reviewed" and len(reg.coins) == 76
    # Phase 02 C5/C5a: reference rows approved by the owner 2026-11-20 (O-14)
    assert set(reg.references) == {"usdt-usd", "usdc-usd", "btc-reference"}
    assert [(m.source_id, m.market) for m in reg.references["usdt-usd"].markets] == [("kraken-spot", "USDTUSD")]
    assert [(m.source_id, m.market) for m in reg.references["usdc-usd"].markets] == [("kraken-spot", "USDCUSD")]
    assert all(m.status == "verified" and m.flags == [] for r in reg.references.values() for m in r.markets)
    assert len(reg.references["btc-reference"].markets) == 9
    rows = [m for c in reg.coins.values() for m in c.markets]
    assert sum(m.status == "verified" for m in rows) == 421
    assert sum(m.status == "unverified" for m in rows) == 29
    assert not any(m.quote == "USD" and m.status == "verified" for m in rows)
    for m in rows:
        assert m.evidence.checked_at in ("2026-11-17", "2026-11-19")
        if m.status == "verified":
            assert m.flags == []
            if m.multiplier != 1:
                assert m.evidence.method in ("venue-field", "price-consistency")
        elif m.multiplier != 1:
            assert "multiplier read from base-asset spelling; needs announcement" in m.flags
    for c in reg.coins.values():
        for r in c.lineage:
            assert r.ratio is None and "section 5 rule 7" in r.evidence.ref
    assert {c.symbol for c in reg.coins.values() if c.lineage} == {"GRAM", "SKY", "POL", "RENDER"}
