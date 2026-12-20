"""`/api/pair-trading/{section,universe,identity}` through the real app (shapes, states, paths)."""
from __future__ import annotations

from fastapi.testclient import TestClient

from api.analytics.attention import narratives
from api.data.pair_trading import identity, sources
from api.main import app
from api.tests.pair_trading.conftest import SNAPSHOT_DATE

client = TestClient(app)
PHASE_01_PATHS = {"/api/pair-trading/section", "/api/pair-trading/universe", "/api/pair-trading/identity",
                  "/api/pair-trading/collection",                     # Phase 02 G2 (shared entry R-1)
                  "/api/pair-trading/screen",                         # Phase 03 C2 (shared entry R-1)
                  "/api/pair-trading/screen/co-movement",             # Phase 03 CM6 (shared entry R-1)
                  "/api/pair-trading/screen/co-movement/grid",        # Phase 03 CM6 (shared entry R-1)
                  "/api/pair-trading/pair",                           # Phase 04 D2 (shared entry R-1)
                  "/api/pair-trading/pair/activity",                  # Phase 04 D2 (shared entry R-1)
                  "/api/pair-trading/pair/context",                   # Phase 04 D2 (shared entry R-1)
                  "/api/pair-trading/supply/unlocks",                 # Phase 06 S2a (shared entry R-1)
                  "/api/pair-trading/supply/unlocks/revisions",       # Phase 06 S2a (shared entry R-1)
                  "/api/pair-trading/supply/coverage"}                # Phase 06 S2a (shared entry R-1)
PHASE_01_PATHS |= {"/api/pair-trading/conditions",                   # Phase 08 B4 (shared entry R-1)
                   "/api/pair-trading/conditions/market",            # Phase 08 CG3 (shared entry R-1)
                   "/api/pair-trading/conditions/aggregate-prices"}  # Phase 08 CG3 (shared entry R-1)
PHASE_01_PATHS |= {"/api/pair-trading/supply/evidence"}             # Phase 06 S2b (shared entry R-1)
PHASE_01_PATHS |= {"/api/pair-trading/headlines"}                   # Phase 05a F2 (CR-P05-7)
PHASE_01_PATHS |= {"/api/pair-trading/timeline", "/api/pair-trading/evidence"}   # Phase 07 E5 (R-1)
PHASE_01_PATHS |= {"/api/pair-trading/timeline/events", "/api/pair-trading/timeline/ledger"}   # Timetable v2 1a
PHASE_01_PATHS |= {"/api/pair-trading/timeline/context"}                                         # Timetable v2 2
PHASE_01_PATHS |= {"/api/pair-trading/screen/events"}                                            # PT-UI-2b1
PHASE_01_PATHS |= {"/api/pair-trading/coverage"}                                                  # PT-UI-2c1
PHASE_01_PATHS |= {"/api/pair-trading/screen/pairs", "/api/pair-trading/screen/co-movement/matrix"}   # PT-UI-3
PHASE_01_PATHS |= {"/api/pair-trading/timeline/study", "/api/pair-trading/timeline/export"}       # Timetable v2 6
PHASE_01_PATHS |= {"/api/pair-trading/export"}                                                    # PT-UI-5 (8.6)


def _coins():
    return {c["symbol"]: c for c in client.get("/api/pair-trading/universe").json()["coins"]}


def test_only_three_pair_trading_paths_exist():
    paths = {p for p in app.openapi()["paths"] if p.startswith("/api/pair-trading")}
    assert paths == PHASE_01_PATHS


def test_universe_shape_and_envelopes(seeded):
    body = client.get("/api/pair-trading/universe").json()
    assert body["generated_at"].endswith("Z") and body["sources"]
    assert body["as_of"] == {"value": SNAPSHOT_DATE, "state": "ok", "reason": "", "unavailable_since": None,
                             "prov": body["as_of"]["prov"]}
    assert body["narratives_as_of"]["state"] == "ok"
    assert body["count"] == len(body["coins"]) and body["parity"]["match"] is True
    assert {n["id"] for n in body["narratives"]} == {"memecoins", "layer-2"}
    for c in body["coins"]:
        for env in (c["name"], c["price_source"]):
            assert env["state"] in ("ok", "missing", "no-market-data-source")
            assert (env["value"] is None) == (env["state"] != "ok")
        assert [m["source_id"] for m in c["markets"]] == [
            "binance-usdm", "binance-spot", "bybit-linear", "bybit-spot", "hyperliquid-perp"]


def test_market_cells_show_states_and_names_only_when_verified(seeded):
    coins = _coins()
    shib = {m["source_id"]: m for m in coins["SHIB"]["markets"]}
    assert shib["binance-usdm"] | {} == {"source_id": "binance-usdm", "label": "Binance USD-M", "kind": "perp",
                                        "state": "ok", "registry_status": "verified", "market": "1000SHIBUSDT",
                                        "quote": "USDT", "multiplier": 1000.0}
    assert coins["SHIB"]["price_source"]["value"] == "Binance USD-M 1000SHIBUSDT"
    pump = {m["source_id"]: m for m in coins["PUMP"]["markets"]}
    assert pump["binance-usdm"]["state"] == "identity-unverified"
    assert pump["binance-usdm"]["market"] is None and pump["binance-usdm"]["multiplier"] is None
    assert pump["bybit-linear"]["market"] == "PUMPFUNUSDT"
    assert pump["hyperliquid-perp"]["state"] == "source-not-approved"
    pol = coins["POL"]
    assert [(r["prior_symbol"], r["change"]) for r in pol["lineage"]] == [("MATIC", "rename")]
    assert {m["source_id"]: m["market"] for m in pol["markets"]}["binance-spot"] == "POLUSDT"


def test_unassigned_coin_is_listed(seeded):
    qzx = _coins()["QZX"]
    assert qzx["unassigned"] is True and qzx["narratives"] == [] and qzx["primary_narrative"] is None
    assert _coins()["SHIB"]["narratives"] == ["memecoins"] and _coins()["SHIB"]["unassigned"] is False


def test_market_cap_rank_equals_snapshot_rank(seeded):
    assert _coins()["SHIB"]["market_cap_rank"] == 11 and _coins()["SKY"]["market_cap_rank"] == 22


def test_narratives_unavailable_state(seeded, tmp_path, monkeypatch):
    bad = tmp_path / "narratives-broken.json"
    bad.write_text("{not json")
    monkeypatch.setattr(narratives, "NARRATIVES_PATH", bad)
    body = client.get("/api/pair-trading/universe").json()
    assert body["narratives_as_of"]["state"] == "source-unavailable" and body["narratives_as_of"]["value"] is None
    assert body["narratives"] == [] and body["count"] > 0
    assert all(c["narratives"] == [] and c["unassigned"] is False for c in body["coins"])


def test_section_returns_date_count_and_one_status_row_per_source_and_no_view_list(seeded):
    body = client.get("/api/pair-trading/section").json()
    assert set(body) == {"generated_at", "sources", "universe_as_of", "eligible_count", "identity_status",
                         "headlines_24h"}                                              # PT-UI-2a D-P2-7
    assert body["universe_as_of"]["value"] == SNAPSHOT_DATE
    assert body["eligible_count"]["value"] == client.get("/api/pair-trading/universe").json()["count"]
    assert body["eligible_count"]["state"] == "ok" and body["eligible_count"]["prov"]["observed_at"] == SNAPSHOT_DATE
    assert [s["source_id"] for s in body["sources"]] == list(sources.load())
    states = {s["source_id"]: s for s in body["sources"]}
    assert states["defillama-emissions"]["state"] == "not-approved"
    assert states["binance-usdm"]["covered"] == 1
    assert states["binance-usdm"]["total"] == body["eligible_count"]["value"]
    assert states["attention-universe"]["last_success_at"] == SNAPSHOT_DATE


def test_covered_counts_shown_cells_the_same_way_everywhere(seeded, tmp_path, monkeypatch):
    """`SourceStatus.covered` counts cells in state ok (approved for display + current verified market) in every
    response; `coverage_by_source` keeps the registry count under its own fields."""
    import json
    import os
    doc = json.loads(open(os.environ["PAIR_TRADING_SOURCES_PATH"]).read())
    for r in doc["sources"]:
        if r["id"] == "binance-spot":
            r["approval"]["scope"]["display"] = False          # collect approved, display not
    p = tmp_path / "sources-no-display.json"
    p.write_text(json.dumps(doc))
    monkeypatch.setenv("PAIR_TRADING_SOURCES_PATH", str(p))
    uni = client.get("/api/pair-trading/universe").json()
    covered = {path: {s["source_id"]: s["covered"] for s in client.get(path, **kw).json()["sources"]}
               for path, kw in (("/api/pair-trading/section", {}), ("/api/pair-trading/universe", {}),
                                ("/api/pair-trading/identity", {"params": {"symbol": "POL"}}))}
    assert len({tuple(sorted(c.items())) for c in covered.values()}) == 1
    assert covered["/api/pair-trading/section"]["binance-spot"] == 0
    assert {c["symbol"]: c for c in uni["coins"]}["POL"]["markets"][1]["state"] == "source-not-approved"
    reg = {c["source_id"]: c for c in uni["coverage_by_source"]}
    assert (reg["binance-spot"]["verified"], reg["binance-spot"]["unverified"]) == (2, 0)   # POL, SKY rows
    assert (reg["binance-usdm"]["verified"], reg["binance-usdm"]["unverified"]) == (1, 1)   # SHIB; PUMP


def test_section_without_a_snapshot_reads_missing_count_and_parity_false(isolated_cache):
    body = client.get("/api/pair-trading/section").json()
    assert body["identity_status"] == identity.load_registry().status
    assert body["eligible_count"]["state"] == "missing" and body["eligible_count"]["value"] is None
    assert body["universe_as_of"]["state"] == "missing"
    assert {s["source_id"]: s["state"] for s in body["sources"] if s["family"] == "bars"} == {
        "binance-usdm": "not-approved", "binance-spot": "not-collected-yet", "bybit-linear": "not-approved",
        "bybit-spot": "not-collected-yet", "hyperliquid-perp": "not-approved"}   # Phase 02 D1 approvals
    parity = client.get("/api/pair-trading/universe").json()["parity"]
    assert parity["match"] is False and "no snapshot list" in parity["reason"]


def test_identity_detail_shows_evidence_listing_start_and_lineage(seeded):
    body = client.get("/api/pair-trading/identity", params={"symbol": "POL"}).json()
    assert body["coin_id"] == "polygon-ecosystem-token" and body["alt_ids"] == ["matic-network"]
    verified, legacy = body["markets"]
    assert (verified["market"], verified["state"], verified["multiplier"]) == ("POLUSDT", "ok", 1.0)
    assert verified["listing_start"]["basis"] == "venue-announcement"
    assert verified["evidence"]["method"] == "venue-announcement"
    assert (legacy["registry_status"], legacy["state"]) == ("legacy", "identity-unverified")
    assert legacy["market"] is None and legacy["multiplier"] is None             # withheld: not verified
    assert legacy["valid_to"] == "2024-09-10" and legacy["evidence"]["ref"]
    assert body["lineage"][0]["prior_symbol"] == "MATIC"
    assert body["sources"] and body["generated_at"]


def test_identity_withholds_unverified_market_name_and_unit_factor(seeded):
    body = client.get("/api/pair-trading/identity", params={"symbol": "PUMP"}).json()
    rows = {m["source_id"]: m for m in body["markets"]}
    assert rows["binance-usdm"]["registry_status"] == "unverified"
    assert rows["binance-usdm"]["market"] is None and rows["binance-usdm"]["multiplier"] is None
    assert rows["bybit-linear"]["market"] == "PUMPFUNUSDT"


def test_identity_for_coin_without_registry_rows(seeded):
    body = client.get("/api/pair-trading/identity", params={"symbol": "QZX"}).json()
    assert body["markets"] == [] and body["lineage"] == [] and body["coin_id"] == "quartzine-fixture"


def test_identity_unknown_symbol_is_404_and_malformed_is_422(seeded):
    assert client.get("/api/pair-trading/identity", params={"symbol": "NOPE"}).status_code == 404
    assert client.get("/api/pair-trading/identity", params={"symbol": "bad sym"}).status_code == 422
    assert client.get("/api/pair-trading/identity", params={"symbol": "../X"}).status_code == 422
    assert client.get("/api/pair-trading/identity").status_code == 422


def test_isolated_cache_setup_count_equals_collected(request):
    """all-tests rule 10: every collected Pair Trading test runs under `isolated_cache` (via the autouse fixture)."""
    from pathlib import Path

    pt_dir = Path(__file__).resolve().parent
    items = [i for i in request.session.items if Path(i.path).resolve().is_relative_to(pt_dir)]
    assert items and all("isolated_cache" in i.fixturenames and "_pair_trading_isolation" in i.fixturenames
                         for i in items)
