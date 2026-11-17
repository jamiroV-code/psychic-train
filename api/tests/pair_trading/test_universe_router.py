"""`/api/pair-trading/{section,universe,identity}` through the real app (shapes, states, paths)."""
from __future__ import annotations

from fastapi.testclient import TestClient

from api.analytics.attention import narratives
from api.data.pair_trading import sources
from api.main import app
from api.tests.pair_trading.conftest import SNAPSHOT_DATE

client = TestClient(app)
PHASE_01_PATHS = {"/api/pair-trading/section", "/api/pair-trading/universe", "/api/pair-trading/identity"}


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
    assert set(body) == {"generated_at", "sources", "universe_as_of", "eligible_count", "identity_status"}
    assert body["universe_as_of"]["value"] == SNAPSHOT_DATE
    assert body["eligible_count"] == client.get("/api/pair-trading/universe").json()["count"]
    assert [s["source_id"] for s in body["sources"]] == list(sources.load())
    states = {s["source_id"]: s for s in body["sources"]}
    assert states["defillama-emissions"]["state"] == "not-approved"
    assert states["binance-usdm"]["covered"] == 1 and states["binance-usdm"]["total"] == body["eligible_count"]
    assert states["attention-universe"]["last_success_at"] == SNAPSHOT_DATE


def test_section_on_committed_registries_reads_everything_not_approved(isolated_cache):
    body = client.get("/api/pair-trading/section").json()
    assert body["identity_status"] == "proposed" and body["eligible_count"] == 0
    assert body["universe_as_of"]["state"] == "missing"
    assert {s["state"] for s in body["sources"] if s["family"] == "bars"} == {"not-approved"}


def test_identity_detail_shows_evidence_listing_start_and_lineage(seeded):
    body = client.get("/api/pair-trading/identity", params={"symbol": "POL"}).json()
    assert body["coin_id"] == "polygon-ecosystem-token" and body["alt_ids"] == ["matic-network"]
    rows = {m["row"]["market"]: m for m in body["markets"]}
    assert rows["POLUSDT"]["state"] == "ok"
    assert rows["POLUSDT"]["row"]["listing_start"]["basis"] == "venue-announcement"
    assert rows["MATICUSDT"]["state"] == "identity-unverified" and rows["MATICUSDT"]["row"]["status"] == "legacy"
    assert body["lineage"][0]["prior_symbol"] == "MATIC"
    assert body["sources"] and body["generated_at"]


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
    items = [i for i in request.session.items if "pair_trading" in str(i.path)]
    assert items and all("isolated_cache" in i.fixturenames and "_pair_trading_isolation" in i.fixturenames
                         for i in items)
