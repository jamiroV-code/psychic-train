"""T115 U2: reasoned exclusion, label-only volume, exchange tokens IN. Fixture = a COPY of the 2026-10-18 universe
snapshot (F14); the live nightly cache is never read. Shipped config and narratives file, read-only."""
from __future__ import annotations

import ipaddress
import json
import shutil
import socket
from datetime import timedelta
from pathlib import Path

import httpx
import pytest
from fastapi.testclient import TestClient

from api.analytics.attention import discovery as disc, sources as src, universe_classes as uc
from api.analytics.attention import universe as universe_mod
from api.data.attention import registry, tradeable_markets as tm
from api.tests.analytics.attention.conftest import TODAY
from api.tests.analytics.attention.test_discovery import cfg_base, gain, good, world

FIXTURE = Path(__file__).parent / "fixtures" / "universe_2026-10-18.json"
STABLES = {"USDT", "USDC", "USDS", "USDE", "DAI", "USD1", "PYUSD", "USDD", "USDG", "RLUSD", "USDF", "BFUSD", "USDGO",
           "OUSD", "GHO", "U"}
FUNDS = {"USDY", "BUIDL", "USYC", "USTB", "EUTBL", "EURSAFO", "BCAP", "FIGR_HELOC"}
# attention_universe.json lists as on main (Baskets reference, Q-V1): a change here or in load_universe fails.
MAIN_LISTS = {"USDT", "USDC", "DAI", "USDE", "FDUSD", "TUSD", "USDD", "PYUSD", "USDS", "USD1", "WBTC", "WETH", "STETH",
              "WSTETH", "WEETH", "CBBTC", "WBETH", "BSC-USD", "WBNB", "LEO", "OKB", "CRO", "GT", "KCS", "BGB", "MX"}


@pytest.fixture
def snap(isolated_cache, tmp_path, monkeypatch):
    """The fixture snapshot as the only universe snapshot; `reference` override empty; shipped config."""
    dest = isolated_cache / "attention" / "universe.json"
    dest.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy(FIXTURE, dest)
    u = tmp_path / "attention_universe.json"
    u.write_text(universe_mod.UNIVERSE_PATH.read_text())
    monkeypatch.setattr(universe_mod, "UNIVERSE_PATH", u)
    return universe_mod.load_universe_rows()[0]


def shipped(rows, venues=None) -> uc.Universe:
    return disc.eligibility(disc.load_config(), rows, venues)


def reasons(u: uc.Universe, reason: str) -> set[str]:
    return {s for s, (r, _) in u.out.items() if r == reason}


def test_fixture_is_the_full_top_100(snap):
    assert len(snap) == 100 and snap[0]["symbol"] == "BTC"


def test_stablecoin_count_is_16_on_fixture_snapshot(snap):
    assert reasons(shipped(snap), "stablecoin") == STABLES


def test_leaked_stablecoins_usdg_rlusd_u_excluded(snap):
    u = shipped(snap)
    leaked = ("USDG", "RLUSD", "U")
    assert {s: u.out[s] for s in leaked} == {s: ("stablecoin", "stablecoin") for s in leaked}


def test_tokenized_funds_reason_no_market(snap):
    u = shipped(snap)
    assert reasons(u, "no-market") == FUNDS
    assert {u.out[s][1] for s in FUNDS} == {"tokenized fund"}


def test_wrapped_staked_excluded_with_reason():
    rows = [{"symbol": s, "volume_24h": 5e7} for s in ("WBTC", "STETH", "BTC")]
    u = shipped(rows)
    assert (u.out, u.eligible) == ({"WBTC": ("wrapped-staked", "wrapped or staked"),
                                    "STETH": ("wrapped-staked", "wrapped or staked")}, ["BTC"])


def test_gold_backed_and_usd0_are_out_with_their_reasons():
    rows = [{"symbol": s, "volume_24h": 5e7} for s in ("PAXG", "XAUT", "USD0", "BTC")]
    u = shipped(rows)
    assert (u.out, u.eligible) == ({"PAXG": ("commodity-backed", "gold or commodity backed"),
                                    "XAUT": ("commodity-backed", "gold or commodity backed"),
                                    "USD0": ("stablecoin", "stablecoin")}, ["BTC"])


def venues(binance=None, hyperliquid=None, bybit=None) -> dict[str, tm.VenueList]:
    """None = that venue's list is missing; a dict = a fresh list (symbol -> 24h volume)."""
    return {name: tm.VenueList(name, "missing") if vols is None else tm.VenueList(name, "ok", "2026-10-25", vols)
            for name, vols in (("binance", binance), ("bybit", bybit), ("hyperliquid", hyperliquid))}


def test_failed_venue_list_is_unknown_coin_stays_in():
    rows = [{"symbol": s, "volume_24h": 5e7} for s in ("BTC", "ETH")]
    partial = venues(hyperliquid={"BTC": 1e9})
    u = shipped(rows, partial)
    assert u.eligible == ["BTC", "ETH"] and u.tradeability == {"BTC": "tradeable", "ETH": "unverified"}
    assert tm.tradeability("ETH", partial, 5e7).status == "unknown"
    # every tracked list loaded and fresh and none has it: A-VEN-1 keeps it IN, tagged not_listed
    more = rows + [{"symbol": s, "volume_24h": 5e7} for s in ("SOL", "XRP")]
    u = shipped(more, venues(binance={"BTC": 1e9, "SOL": 1e8}, bybit={}, hyperliquid={"XRP": 1e8}))
    assert u.eligible == ["BTC", "ETH", "SOL", "XRP"] and u.out == {} and u.tradeability["ETH"] == "not_listed"
    assert u.listed_on["BTC"] == ["Binance"] and u.listed_on["ETH"] == [] and u.listed_on["XRP"] == ["Hyperliquid"]
    # nothing loaded at all: nothing is cut, every coin unverified
    assert shipped(rows, venues()).tradeability == {"BTC": "unverified", "ETH": "unverified"}


def test_zero_volume_coin_is_not_tradeable_with_detail():
    rows = [{"symbol": "BTC", "volume_24h": 5e7}, {"symbol": "ZVC", "volume_24h": 0},
            {"symbol": "NULL", "volume_24h": None}]
    u = shipped(rows, venues())
    assert u.out == {}                                     # A-VEN-1: zero volume is a tag, never a cut
    assert u.eligible == ["BTC", "ZVC", "NULL"]
    assert u.tradeability == {"BTC": "unverified", "ZVC": "not_listed", "NULL": "unverified"}


def test_class_reason_wins_over_zero_volume():
    """Tokenized funds keep their reason `no-market` (first match wins); only non-class coins get not-tradeable."""
    u = shipped([{"symbol": "BUIDL", "volume_24h": 0}, {"symbol": "USDT", "volume_24h": 0}], venues())
    assert u.out == {"BUIDL": ("no-market", "tokenized fund"), "USDT": ("stablecoin", "stablecoin")}


def test_force_include_beats_not_tradeable():
    c = disc.load_config()
    c["universe_rules"] = {**c["universe_rules"], "force_include": ["JAAA"]}
    u = disc.eligibility(c, [{"symbol": "JAAA", "volume_24h": 0}], venues(binance={}, hyperliquid={}))
    assert u.eligible == ["JAAA"] and u.tradeability == {"JAAA": "not_listed"}


def test_exchange_tokens_with_a_market_stay_in():
    rows = [{"symbol": s, "volume_24h": 3e6} for s in ("LEO", "CRO", "BNB")]
    u = shipped(rows, venues(binance={"LEO": 4e6, "CRO": None}, hyperliquid={"BNB": 1e8}))
    assert u.eligible == ["LEO", "CRO", "BNB"] and set(u.tradeability.values()) == {"tradeable"}


def test_alias_pepe_shib_found_on_hyperliquid_k_names():
    rows = [{"symbol": "PEPE", "volume_24h": 5e8}, {"symbol": "SHIB", "volume_24h": 2e8}]
    hl = {tm.canonical("kPEPE"): 1e7, tm.canonical("kSHIB"): 3e6}
    assert shipped(rows, venues(hyperliquid=hl)).tradeability == {"PEPE": "tradeable", "SHIB": "tradeable"}


def test_eligibility_reads_the_stored_lists_point_in_time(isolated_cache):
    """No `venues` passed: the stored lists are read for `today` (here: none stored -> unknown, nothing cut)."""
    from api.data import cache
    cache.write_exchange_market_snapshot("2026-10-15", ["BTC"] + [f"ZZFILL{i}" for i in range(tm.MIN_SYMBOLS["hyperliquid"])])
    rows = [{"symbol": "BTC", "volume_24h": 5e7}, {"symbol": "ETH", "volume_24h": 5e7}]
    c = disc.load_config()
    assert disc.eligibility(c, rows, today=TODAY).tradeability == {"BTC": "tradeable", "ETH": "unverified"}
    stale = TODAY + timedelta(days=tm.STALE_AFTER_DAYS + 1)
    assert disc.eligibility(c, rows, today=stale).tradeability == {"BTC": "unverified", "ETH": "unverified"}
    assert set(disc.eligibility(c, rows, today=TODAY).venues) == set(tm.TRACKED_VENUES)


def test_uni_jup_aero_cake_hype_eligible(snap):
    assert {"UNI", "JUP", "AERO", "CAKE", "HYPE", "ASTER"} <= set(shipped(snap).eligible)


def test_exchange_tokens_eligible_and_counts_on_fixture(snap):
    u = shipped(snap)
    assert {"BNB", "LEO", "CRO", "OKB", "BGB", "GT", "KCS", "WBT", "HTX"} <= set(u.eligible)
    assert len(u.eligible) == 74 and not reasons(u, "wrapped-staked")
    assert reasons(u, "commodity-backed") == {"PAXG", "XAUT"}


def test_no_volume_reason_and_thin_label_on_fixture(snap):
    u = shipped(snap)
    assert set(r for r, _ in u.out.values()) <= set(uc.REASONS) and u.volume["LEO"] == 244429
    assert u.thin["LEO"] and not u.thin["BTC"]


def test_force_include_and_not_tradeable_both_is_config_error(tmp_path):
    p = tmp_path / "d.json"
    c = {**cfg_base(), **good()}
    c["universe_rules"].update(force_include=["XMR"], not_tradeable={"XMR": "delisted"})
    p.write_text(json.dumps(c))
    with pytest.raises(ValueError, match="XMR in both force_include and not_tradeable"):
        disc.load_config(p)


@pytest.mark.parametrize("rules", [
    {"classes": {"stablecoin": "USDT"}}, {"classes": {"gold": ["XAUT"]}}, {"not_tradeable": ["XMR"]},
    {"not_tradeable": {"../X": "bad"}}, {"force_include": ["btc"]}, {"thin_volume_label_below_usd": -1},
    {"classes": {"stablecoin": ["X"], "tokenized_fund": ["X"]}}, {"backup_floor_usd": 5_000_000},
])
def test_invalid_universe_rules_rejected(tmp_path, rules):
    p = tmp_path / "d.json"
    c = {**cfg_base(), **good()}
    c["universe_rules"].update(rules)
    p.write_text(json.dumps(c))
    with pytest.raises(ValueError, match="universe_rules|classes"):
        disc.load_config(p)


@pytest.mark.parametrize("key, value", [("min_volume_24h_usd", 20_000_000), ("exclude", ["LEO"]),
                                        ("exclude_category_ids", ["exchange-based-tokens"]),
                                        ("include_despite_category", ["BNB"])])
def test_removed_config_keys_rejected(tmp_path, key, value):
    p = tmp_path / "d.json"
    p.write_text(json.dumps({**cfg_base(), **good(), key: value}))
    with pytest.raises(ValueError, match=f"{key} is no longer read"):
        disc.load_config(p)


def test_shipped_config_has_no_removed_keys_or_floor():
    raw = disc.CONFIG_PATH.read_text()
    assert all(k not in json.loads(raw) for k in uc.REMOVED_KEYS) and "backup_floor_usd" not in raw
    assert json.loads(raw)["universe_rules"]["thin_volume_label_below_usd"] == 20_000_000


def test_not_tradeable_config_reason_and_force_include(snap):
    c = disc.load_config()
    c["universe_rules"] = {**c["universe_rules"], "not_tradeable": {"XMR": "delisted on all four venues"},
                           "force_include": ["PAXG", "USDC"]}
    u = disc.eligibility(c, snap)
    assert u.out["XMR"] == ("not-tradeable-config", "delisted on all four venues")
    assert "USDC" in u.eligible and "PAXG" in u.eligible


def test_excluded_counts_sum_to_universe_minus_shown(isolated_cache, tmp_path, monkeypatch):
    coins = {"USDT": 5e7, "W": 5e7, "F": 0, "X": 5e7, "NOCAT": 5e7, "HID": 5e7, "NODATA": 5e7, "A": 5e7, "B": None,
             "Z": 0}
    world(tmp_path, monkeypatch, coins, cats={"ai": ["USDT", "W", "F", "X", "NODATA", "A", "B", "Z"],
                                              "defi": ["HID"]},
          min_narrative_coins=2, rules={"classes": {"stablecoin": ["USDT"], "wrapped_staked": ["W"],
                                                    "tokenized_fund": ["F"]}, "not_tradeable": {"X": "no venue"}})
    gain("A"), gain("B"), gain("HID")
    res = disc.build_discovery(30, today=TODAY)
    assert res.excluded_counts == {"stablecoin": 1, "wrapped-staked": 1, "commodity-backed": 0, "no-market": 1,
                                   "not-tradeable-config": 1, "not-tradeable": 0, "unassigned": 0,
                                   # owner 20-12-26: NOCAT is auto-placed in `other` (1 coin < 2, so hidden)
                                   # A-VEN-1: Z (zero volume) stays IN; it has no source data yet
                                   "hidden-narrative": 2, "no-source-data": 2, "watching": 0, "inactive": 0,
                                   "unclassified": 0}
    assert res.shown_size == 2 and res.universe_size == 10
    assert res.shown_size + sum(res.excluded_counts.values()) == res.universe_size
    assert {c.symbol: c.reason for c in res.excluded_coins}["HID"] == "hidden-narrative"
    assert res.excluded.model_dump() == {"exclusion_list": 4, "below_volume_floor": 0, "no_category": 2,
                                         "no_source_data": 2}
    assert {c.symbol: c.reason for c in res.excluded_coins}["Z"] == "no-source-data"
    assert res.shown_size + sum(res.excluded.model_dump().values()) == res.universe_size


def test_basket_reference_unchanged_on_fixture(snap):
    """Q-V1 / AC-N8: Baskets scores depend on `load_reference` and `basket.py` (untouched); the reference on the
    fixture is the top 100 minus main's three lists, exchange tokens still out."""
    expect = [r["symbol"] for r in snap if r["symbol"] not in MAIN_LISTS]
    assert universe_mod.load_reference() == expect and len(expect) == 86
    assert json.loads(universe_mod.UNIVERSE_PATH.read_text())["exchange_tokens"] == [
        "LEO", "OKB", "CRO", "GT", "KCS", "BGB", "MX"]


def test_sources_eligible_size_is_the_in_set(snap, tmp_path, monkeypatch):
    probe = tmp_path / "probe.json"
    probe.write_text("{}")
    monkeypatch.setattr(registry, "PROBE_RECORDS_PATH", probe)
    src.clear_cache()
    res = src.build_sources(TODAY)
    assert (res.universe_size, res.eligible_size) == (100, 74)


def test_discovery_end_to_end_on_fixture(snap, tmp_path, monkeypatch):
    from api.main import app
    from api.routers import discovery as router_mod
    probe = tmp_path / "probe.json"
    probe.write_text(json.dumps({s: {"probed": True} for s in ("wikipedia", "coingecko", "trends")}))
    monkeypatch.setattr(registry, "PROBE_RECORDS_PATH", probe)
    monkeypatch.setattr(router_mod, "utc_today", lambda: TODAY)
    for s in shipped(snap).eligible:
        gain(s)

    def boom(*a, **k):
        raise AssertionError("handler must not reach the network")
    monkeypatch.setattr(httpx.HTTPTransport, "handle_request", boom)
    monkeypatch.setattr(httpx.AsyncHTTPTransport, "handle_async_request", boom)
    real_connect = socket.socket.connect

    def local_only(sock, address, *args, **kwargs):
        if (isinstance(address, tuple) and len(address) in (2, 4)
                and isinstance(address[0], str) and type(address[1]) is int
                and 0 <= address[1] <= 65535
                and (len(address) == 2 or all(type(v) is int and v >= 0 for v in address[2:]))):
            try:
                if ipaddress.ip_address(address[0]).is_loopback:
                    return real_connect(sock, address, *args, **kwargs)
            except ValueError:
                pass
        return boom()

    monkeypatch.setattr(socket.socket, "connect", local_only)
    body = TestClient(app).get("/api/narrative/discovery", params={"window": 30}).json()
    counts = body["excluded_counts"]
    assert body["status"] == "ok" and body["universe_size"] == 100 and body["eligible_size"] == 74
    assert (counts["stablecoin"], counts["no-market"], counts["unassigned"], counts["wrapped-staked"],
            counts["commodity-backed"]) == (16, 8, 0, 0, 2)   # M placed in Layer 1 (owner 20-12-26)
    assert body["unassigned"] == [] and set(counts) == set(uc.REASONS)
    assert body["shown_size"] + sum(counts.values()) == 100
    assert body["excluded"]["below_volume_floor"] == 0 and body["excluded"]["exclusion_list"] == 26
    shown = {c["symbol"]: c for n in body["categories"] for c in n["coins"]}
    assert {"LEO", "CRO", "GT", "PI", "NEXO", "BNB"} <= set(shown)
    assert shown["LEO"]["thin_volume"] is True and shown["LEO"]["tradeability"] == "unverified"
    assert shown["BTC"]["thin_volume"] is False and shown["BTC"]["volume_24h"] == 16391057565


def test_leo_cro_gt_pi_nexo_shown_without_force_include(snap):
    c = disc.load_config()
    assert c["universe_rules"]["force_include"] == []
    assert {"LEO", "CRO", "GT", "PI", "NEXO"} <= set(disc.eligibility(c, snap).eligible)


def test_discovery_on_fixture_with_zero_volume_fund_and_failed_venue_file(snap, isolated_cache, tmp_path, monkeypatch):
    """The 18-10 fixture plus a JAAA-like zero-volume fund (not in any class), a failed Binance store file and a
    fresh Hyperliquid perp list: JAAA is the only new exclusion; coins off Hyperliquid stay in, unverified."""
    from api.data import cache
    from api.data.attention import universe_store
    assert snap[-1]["symbol"] == "EUTBL"   # the 100th coin (a tokenized fund) makes room for JAAA at its cap
    rows = [*snap[:-1], {"id": "janus-henderson-anemoy-aaa-clo-fund", "symbol": "JAAA",
                         "market_cap": snap[-1]["market_cap"], "volume_24h": 0}]
    universe_store.write_snapshot("2026-10-19", rows)   # newer than the fixture copy
    hl = [r["symbol"] for r in snap if r["symbol"] not in {"LEO", "CRO", "GT", "PEPE", "SHIB"}] + ["kPEPE", "kSHIB"]
    cache.write_exchange_market_snapshot((TODAY - timedelta(days=1)).isoformat(), hl)
    failed = cache.CACHE_ROOT.joinpath(*tm.MARKETS_DIR, "binance", f"{TODAY.isoformat()}.json")
    failed.parent.mkdir(parents=True, exist_ok=True)
    failed.write_text(json.dumps({"venue": "binance", "status": "failed", "reason": "HTTP 451"}))
    probe = tmp_path / "probe.json"
    probe.write_text(json.dumps({s: {"probed": True} for s in ("wikipedia", "coingecko", "trends")}))
    monkeypatch.setattr(registry, "PROBE_RECORDS_PATH", probe)
    for s in shipped(snap).eligible:
        gain(s)
    res = disc.build_discovery(30, today=TODAY)
    out = {c.symbol: (c.reason, c.detail) for c in res.excluded_coins}
    # JAAA is a tokenized fund in the shipped classes since A-VEN-1 (owner 21-12-26)
    assert out["JAAA"] == ("no-market", "tokenized fund") and res.excluded_counts["not-tradeable"] == 0
    assert res.universe_size == 100 and res.eligible_size == 74 and res.excluded_counts["no-market"] == 8
    assert res.shown_size + sum(res.excluded_counts.values()) == res.universe_size
    assert res.excluded.exclusion_list == 16 + 8 + 2
    shown = {c.symbol: c for n in res.categories for c in n.coins}
    assert {"LEO", "CRO", "GT"} <= set(shown)
    assert {s: shown[s].tradeability for s in ("LEO", "PEPE", "SHIB", "BTC")} == {
        "LEO": "unverified", "PEPE": "tradeable", "SHIB": "tradeable", "BTC": "tradeable"}
    assert res.tradeability_unknown == sum(c.tradeability == "unverified" for c in shown.values()) >= 3
    assert [(v.venue, v.status) for v in res.venue_lists] == [
        ("binance", "failed"), ("bybit", "missing"), ("hyperliquid", "ok")
    ]


def test_no_market_safety_share_flags_data_suspect_and_keeps_coins():
    """Round 2: more than MAX_NO_MARKET_SHARE of the venue-checked coins at once = a data fault: the market rule
    excludes none, the universe is flagged, the zero-volume rule still applies."""
    rows = [{"symbol": "BTC", "volume_24h": 5e8}, {"symbol": "ZVC", "volume_24h": 0}] + [
        {"symbol": f"C{i}", "volume_24h": 5e7} for i in range(4)]
    u = shipped(rows, venues(binance={"BTC": 1e9}, bybit={}, hyperliquid={"BTC": 1e9}))
    assert u.data_suspect is True
    assert u.out == {}
    assert u.eligible == ["BTC", "ZVC", "C0", "C1", "C2", "C3"]
    assert u.tradeability == {"BTC": "tradeable", "ZVC": "unverified", **{f"C{i}": "unverified" for i in range(4)}}


def test_no_market_at_the_safety_share_still_excludes():
    n = 8
    rows = [{"symbol": f"T{i}", "volume_24h": 5e7} for i in range(n)]
    listed = {f"T{i}": 1e7 for i in range(n - int(n * tm.MAX_NO_MARKET_SHARE))}   # exactly the share is missing
    u = shipped(rows, venues(binance=listed, bybit={}, hyperliquid={}))
    assert u.data_suspect is False
    assert u.out == {} and sorted(s for s, v in u.tradeability.items() if v == "not_listed") == ["T6", "T7"]


def test_safety_share_counts_only_coins_that_reach_the_venue_check():
    """Stablecoins and config exclusions are not in the denominator nor the numerator."""
    rows = [{"symbol": s, "volume_24h": 5e7} for s in ("USDT", "USDC", "DAI", "BTC", "ETH", "SOL", "XRP", "GONE")]
    u = shipped(rows, venues(binance={"BTC": 1, "ETH": 1, "SOL": 1}, bybit={}, hyperliquid={"XRP": 1}))
    assert u.data_suspect is False and "GONE" not in u.out and u.tradeability["GONE"] == "not_listed"


def test_discovery_payload_carries_the_data_suspect_flag(isolated_cache, tmp_path, monkeypatch):
    world(tmp_path, monkeypatch, {"A": 5e7, "B": 5e7}, cats={"ai": ["A", "B"]})
    gain("A"), gain("B")
    assert disc.build_discovery(30, today=TODAY).tradeability_data_suspect is False
    monkeypatch.setattr(disc.universe_classes.tradeable_markets, "load_venues",
                        lambda today=None, symbols=None: venues(binance={"Q": 1}, bybit={}, hyperliquid={"Q": 1}))
    res = disc.build_discovery(30, today=TODAY)
    assert res.tradeability_data_suspect is True and res.excluded_counts["not-tradeable"] == 0 and res.shown_size == 2


def test_safety_share_uses_the_checked_coin_count():
    """2 of 6 checked coins without a market (33%) is over the 25% share: suspect, nothing cut."""
    rows = [{"symbol": f"S{i}", "volume_24h": 5e7} for i in range(6)]
    u = shipped(rows, venues(binance={f"S{i}": 1e7 for i in range(4)}, bybit={}, hyperliquid={}))
    assert u.data_suspect is True and u.out == {} and len(u.eligible) == 6


# --- T223 O2: the onboarding ledger at the eligibility choke point (shadow default, enforce on request) ---

def entry(state="member", cls="normal", source="auto", count=14, symbol=""):
    return {"symbol": symbol, "state": state, "first_seen": "2026-10-01", "last_in_top100": "2026-10-15",
            "last_in_top120": "2026-10-15", "consecutive_top100": count, "consecutive_outside120": 0, "class": cls,
            "class_evidence": {}, "class_source": source, "seeded": False, "updated": "2026-10-15"}


LROWS = [{"id": f"id-{s.lower()}", "symbol": s, "volume_24h": 5e7} for s in ("A", "W", "I", "UQ", "S", "N")]
LEDGER = {"last_advanced_date": "2026-10-15", "seeded_at": "2026-10-01", "coins": {
    "id-a": entry(symbol="A"), "id-w": entry("watching", count=3, symbol="W"), "id-i": entry("inactive", symbol="I"),
    "id-uq": entry(cls="unknown", symbol="UQ"), "id-s": entry(cls="stablecoin", symbol="S"),
    "id-n": entry(cls="tokenized_fund", symbol="N")}}


def rules(**over):
    return {**disc.load_config()["universe_rules"], **over}


def test_enforce_ledger_states_and_auto_classes_are_out_with_reasons():
    u = uc.build(LROWS, rules(), venues(), ledger=LEDGER, mode="enforce")
    assert u.eligible == ["A"]
    assert u.out == {"W": ("watching", "in probation, 3 of 14 days at rank 105 or better"),
                     "I": ("inactive", "left the exit band"),
                     "UQ": ("unclassified", "class not known yet"), "S": ("stablecoin", "stablecoin"),
                     "N": ("no-market", "tokenized fund")}
    assert {"watching", "inactive", "unclassified"} <= set(uc.REASONS)


def test_shadow_and_no_ledger_change_nothing():
    base = uc.build(LROWS, rules(), venues())
    assert base.eligible == [r["symbol"] for r in LROWS]
    for kw in ({"ledger": LEDGER, "mode": "shadow"}, {"ledger": None, "mode": "enforce"}):
        u = uc.build(LROWS, rules(), venues(), **kw)
        assert (u.eligible, u.out) == (base.eligible, base.out)


def test_force_include_wins_and_owner_lists_beat_the_ledger():
    r = rules(force_include=["W"], classes={"stablecoin": ["UQ"]}, not_tradeable={"I": "delisted"})
    u = uc.build(LROWS, r, venues(), ledger=LEDGER, mode="enforce")
    assert "W" in u.eligible
    assert u.out["UQ"] == ("stablecoin", "stablecoin") and u.out["I"] == ("not-tradeable-config", "delisted")


def test_matching_is_by_id_and_rows_without_id_are_never_gated():
    rows = [{"symbol": "W", "volume_24h": 5e7}, {"id": "other", "symbol": "UQ", "volume_24h": 5e7}]
    assert uc.build(rows, rules(), venues(), ledger=LEDGER, mode="enforce").eligible == ["W", "UQ"]


def test_ledger_exclusions_do_not_skew_data_suspect():
    """Six watching coins with no listing would make the no-market rule look like a data fault if counted."""
    rows = [{"id": f"w{i}", "symbol": f"W{i}", "volume_24h": 5e7} for i in range(6)] + [
        {"id": "z", "symbol": "Z", "volume_24h": 5e7}] + [
        {"id": f"b{i}", "symbol": f"B{i}", "volume_24h": 5e7} for i in range(4)]
    listed = venues(binance={f"B{i}": 1e8 for i in range(4)}, bybit={}, hyperliquid={})
    led = {"coins": {f"w{i}": entry("watching", count=1) for i in range(6)}}
    u = uc.build(rows, rules(), listed, ledger=led, mode="enforce")
    assert u.data_suspect is False and "Z" not in u.out and u.tradeability["Z"] == "not_listed"
    assert uc.build(rows, rules(), listed).data_suspect is True     # today's count, ledger not applied


def _settings(tmp_path, monkeypatch, **over):
    from api.data.attention import onboarding_settings
    s = json.loads(onboarding_settings.SETTINGS_PATH.read_text())
    p = tmp_path / "s.json"
    p.write_text(json.dumps({**s, **over}))
    monkeypatch.setattr(onboarding_settings, "SETTINGS_PATH", p)


def test_confirmed_class_wins_over_auto(isolated_cache, tmp_path, monkeypatch):
    from api.data.attention import onboarding_store
    _settings(tmp_path, monkeypatch, mode="enforce", confirmed_classes={"UQ": "normal", "A": "wrapped_staked"})
    onboarding_store.write_ledger(LEDGER)
    u = disc.eligibility(disc.load_config(), LROWS, venues())
    assert "UQ" in u.eligible and u.out["A"] == ("wrapped-staked", "wrapped or staked")


def test_eligibility_loads_settings_and_ledger_itself(isolated_cache, tmp_path, monkeypatch):
    from api.data.attention import onboarding_store
    onboarding_store.write_ledger(LEDGER)
    assert disc.eligibility(disc.load_config(), LROWS, venues()).eligible == [r["symbol"] for r in LROWS]  # shadow
    _settings(tmp_path, monkeypatch, mode="enforce")
    assert disc.eligibility(disc.load_config(), LROWS, venues()).eligible == ["A"]
    assert len(disc.eligibility(disc.load_config(), LROWS, venues(), use_ledger=False).eligible) == 6


def test_corrupt_or_missing_ledger_and_bad_settings_keep_todays_behaviour(isolated_cache, tmp_path, monkeypatch):
    from api.data.attention import onboarding_settings, onboarding_store
    _settings(tmp_path, monkeypatch, mode="enforce")
    assert len(disc.eligibility(disc.load_config(), LROWS, venues()).eligible) == 6        # no ledger
    onboarding_store.ledger_path().parent.mkdir(parents=True, exist_ok=True)
    onboarding_store.ledger_path().write_text("{bad")
    assert len(disc.eligibility(disc.load_config(), LROWS, venues()).eligible) == 6        # corrupt
    onboarding_store.write_ledger(LEDGER)
    bad = tmp_path / "bad.json"
    bad.write_text("{}")
    monkeypatch.setattr(onboarding_settings, "SETTINGS_PATH", bad)
    assert len(disc.eligibility(disc.load_config(), LROWS, venues()).eligible) == 6        # settings refused


def test_member_at_rank_101_to_120_stays_scored_under_enforce_and_reference_unchanged(
        isolated_cache, tmp_path, monkeypatch):
    from api.data.attention import onboarding_store, universe_store
    rows = [{"id": f"c{i}", "symbol": f"C{i}", "market_cap": 1000 - i, "volume_24h": 5e7, "rank": i}
            for i in range(1, 121)]
    universe_store.write_snapshot("2026-10-15", rows)
    u_path = tmp_path / "attention_universe.json"
    u_path.write_text(universe_mod.UNIVERSE_PATH.read_text())
    monkeypatch.setattr(universe_mod, "UNIVERSE_PATH", u_path)
    led = {"c110": entry(symbol="C110"), "c111": entry("watching", symbol="C111"),
           "c5": entry("watching", count=2, symbol="C5")}
    onboarding_store.write_ledger({"last_advanced_date": "2026-10-15", "seeded_at": "2026-10-01", "coins": led})
    top, _ = universe_mod.load_universe_rows()
    assert len(top) == 100
    shadow = disc.eligibility(disc.load_config(), top, venues())
    assert "C110" not in shadow.eligible and "C5" in shadow.eligible
    _settings(tmp_path, monkeypatch, mode="enforce")
    u = disc.eligibility(disc.load_config(), top, venues())
    assert "C110" in u.eligible and "C111" not in u.eligible and "C5" not in u.eligible
    assert u.out["C5"] == ("watching", "in probation, 2 of 14 days at rank 105 or better")
    assert len(universe_mod.load_reference()) == 100 and "C110" not in universe_mod.load_reference()


def test_overlay_exclusion_gates_the_coin_in_shadow_and_enforce(isolated_cache, tmp_path, monkeypatch):
    from api.data.attention import llm_onboarding_overlay as ov

    monkeypatch.setattr(ov, "ROOT_OVERRIDE", tmp_path / "llm_onboarding")
    ov.reset_caches()
    doc = ov.empty(ov.COIN_METADATA)
    doc["entries"]["OVSTAB"] = {
        "coin_id": "ov-stab",
        "class": {"value": "stablecoin", "kind": "excluded", "reason": "pegged", "decided_by": "owner",
                  "decided_at": "2026-12-12T00:00:00Z"},
        "proposal_id": "p1",
        "decided_at": "2026-12-12T00:00:00Z",
    }
    doc["entries"]["OVFORCE"] = {
        "coin_id": "ov-force",
        "class": {"value": "wrapped_staked", "kind": "excluded", "reason": "wrapped", "decided_by": "owner",
                  "decided_at": "2026-12-12T00:00:00Z"},
        "proposal_id": "p2",
        "decided_at": "2026-12-12T00:00:00Z",
    }
    assert ov.apply_all({ov.COIN_METADATA: doc}).ok
    rows = [
        {"id": "ov-stab", "symbol": "OVSTAB", "market_cap": 1e9, "volume_24h": 5e7, "rank": 1},
        {"id": "ov-force", "symbol": "OVFORCE", "market_cap": 9e8, "volume_24h": 5e7, "rank": 2},
        {"id": "ok-coin", "symbol": "OKCOIN", "market_cap": 8e8, "volume_24h": 5e7, "rank": 3},
    ]
    c = disc.load_config()
    c["universe_rules"] = {**c["universe_rules"], "force_include": ["OVFORCE"]}
    # Shadow mode: overlay exclusion still gates OVSTAB, force_include still wins for OVFORCE
    u_shadow = disc.eligibility(c, rows, venues())
    assert "OVSTAB" not in u_shadow.eligible and "OVFORCE" in u_shadow.eligible and "OKCOIN" in u_shadow.eligible

    # Enforce mode: same
    _settings(tmp_path, monkeypatch, mode="enforce")
    u_enforce = disc.eligibility(c, rows, venues())
    assert "OVSTAB" not in u_enforce.eligible and "OVFORCE" in u_enforce.eligible
    ov.reset_caches()


def test_overlay_exclusion_reason_text():
    rows = [
        {"id": "c1", "symbol": "OVSTAB", "market_cap": 1e9, "volume_24h": 5e7, "rank": 1},
        {"id": "c2", "symbol": "OVWRAP", "market_cap": 9e8, "volume_24h": 5e7, "rank": 2},
        {"id": "c3", "symbol": "OVGOLD", "market_cap": 8e8, "volume_24h": 5e7, "rank": 3},
        {"id": "c4", "symbol": "OVFUND", "market_cap": 7e8, "volume_24h": 5e7, "rank": 4},
    ]
    u = uc.build(
        rows,
        {"classes": {}, "not_tradeable": {}, "force_include": []},
        venues(),
        overlay_excluded={
            "OVSTAB": "stablecoin",
            "OVWRAP": "wrapped_staked",
            "OVGOLD": "commodity_backed",
            "OVFUND": "tokenized_fund",
        },
    )
    assert u.out["OVSTAB"] == uc.CLASS_REASON["stablecoin"]
    assert u.out["OVWRAP"] == uc.CLASS_REASON["wrapped_staked"]
    assert u.out["OVGOLD"] == uc.CLASS_REASON["commodity_backed"]
    assert u.out["OVFUND"] == uc.CLASS_REASON["tokenized_fund"]


def test_ledger_reason_counts_hits_from_recent_and_falls_back_to_the_streak_without_it():
    with_recent = {
        "state": "watching",
        "consecutive_top100": 1,
        "recent": [
            {"d": "2026-10-10", "r": 95},
            {"d": "2026-10-11", "r": 104},
            {"d": "2026-10-12", "r": 110},
            {"d": "2026-10-13", "r": 105},
            {"d": "2026-10-14", "r": 112},
        ],
    }
    assert uc.ledger_reason(with_recent, 14, 105) == (
        "watching", "in probation, 3 of the last 5 days at rank 105 or better"
    )
    without_recent = {"state": "watching", "consecutive_top100": 4}
    assert uc.ledger_reason(without_recent, 14, 105) == (
        "watching", "in probation, 4 of 14 days at rank 105 or better"
    )


def test_enforce_discovery_eligible_equals_normal_members_not_proven_untradeable_plus_force_includes():
    rows = [
        {"id": "c-ok", "symbol": "OKC", "volume_24h": 5e7, "rank": 1},
        {"id": "c-watch", "symbol": "WTC", "volume_24h": 5e7, "rank": 2},
        {"id": "c-inact", "symbol": "INC", "volume_24h": 5e7, "rank": 3},
        {"id": "c-nt", "symbol": "NTC", "volume_24h": 0, "rank": 4},
        {"id": "c-fi", "symbol": "FRC", "volume_24h": 0, "rank": 5},
    ]
    led = {"rule_version": 2, "coins": {
        "c-ok": {"state": "member", "class": "normal"},
        "c-watch": {"state": "watching", "class": "normal"},
        "c-inact": {"state": "inactive", "class": "normal"},
        "c-nt": {"state": "member", "class": "normal"},
        "c-fi": {"state": "watching", "class": "normal"},
    }}
    rules = {"classes": {}, "not_tradeable": {}, "force_include": ["FRC"]}
    u = uc.build(rows, rules, venues(binance={"OKC": 1e8, "WTC": 1e8, "INC": 1e8}), ledger=led, mode="enforce")
    assert u.eligible == ["OKC", "NTC", "FRC"] and u.tradeability["NTC"] == "not_listed"   # A-VEN-1: a tag


def test_coins_missing_from_the_ledger_stay_in_under_enforce():
    rows = [{"id": "c-missing", "symbol": "MIS", "volume_24h": 5e7, "rank": 1}]
    u = uc.build(rows, {"classes": {}, "not_tradeable": {}, "force_include": []},
                 venues(binance={"MIS": 1e8}), ledger={"rule_version": 2, "coins": {}}, mode="enforce")
    assert u.eligible == ["MIS"]


def test_a_stale_venue_list_keeps_coins_in_under_enforce():
    rows = [{"id": "c-ok", "symbol": "OKC", "volume_24h": 5e7, "rank": 1}]
    led = {"rule_version": 2, "coins": {"c-ok": {"state": "member", "class": "normal"}}}
    stale_venues = {
        "binance": tm.VenueList("binance", "stale", "2026-01-01", {}),
        "bybit": tm.VenueList("bybit", "ok", TODAY.isoformat(), {}),
        "hyperliquid": tm.VenueList("hyperliquid", "ok", TODAY.isoformat(), {}),
    }
    u = uc.build(rows, {"classes": {}, "not_tradeable": {}, "force_include": []},
                 stale_venues, ledger=led, mode="enforce")
    assert u.eligible == ["OKC"] and u.tradeability["OKC"] == "unverified"


def test_a_watching_coin_is_out_under_enforce_and_in_under_shadow():
    rows = [{"id": "c-watch", "symbol": "WTC", "volume_24h": 5e7, "rank": 1}]
    led = {"rule_version": 2, "coins": {"c-watch": {"state": "watching", "class": "normal", "consecutive_top100": 3}}}
    rules = {"classes": {}, "not_tradeable": {}, "force_include": []}
    v = venues(binance={"WTC": 1e8})
    assert uc.build(rows, rules, v, ledger=led, mode="shadow").eligible == ["WTC"]
    u_enf = uc.build(rows, rules, v, ledger=led, mode="enforce")
    assert u_enf.eligible == [] and u_enf.out["WTC"][0] == "watching"



