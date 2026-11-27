"""Row-1 allow-list and supply projection (Phase 06 Stage 1, S1-C2; job part S1-CG4). Hand-made fixtures."""
from __future__ import annotations

import json

from api.data.pair_trading import supply_inputs_coingecko as si

BODY = json.dumps([
    {"id": "bitcoin", "symbol": "btc", "name": "Bitcoin", "image": "https://x.test/i.png", "current_price": 91000.5,
     "market_cap": 1800000000000, "market_cap_rank": 1, "fully_diluted_valuation": 1900000000000,
     "total_volume": 30000000000, "price_change_percentage_24h": -1.25, "circulating_supply": 0,
     "total_supply": 21000000, "max_supply": 21000000, "ath": 126000, "roi": None,
     "last_updated": "2026-11-27T11:59:00.000Z"},
    {"id": "fake-btc-clone", "symbol": "btc", "current_price": 1, "circulating_supply": 5, "total_supply": 5,
     "max_supply": None, "last_updated": "2026-11-27T11:00:00.000Z"},
    {"id": "polygon", "symbol": "pol", "current_price": 0.2, "circulating_supply": 1, "total_supply": 10,
     "max_supply": None, "last_updated": "2026-11-27T11:00:00.000Z"},
]).replace('"circulating_supply": 0,', '"circulating_supply": 20030493.123456789012,')


def test_project_row1_keeps_the_allow_list_and_exact_decimals():
    rows = si.project_row1(BODY.encode())
    btc = rows[0]
    assert set(btc) == set(si.ROW1_FIELDS)
    for f in ("ath", "roi", "image", "fully_diluted_valuation", "market_cap_rank", "symbol", "name"):
        assert f not in btc
    assert btc["circulating_supply"] == "20030493.123456789012"
    assert btc["current_price"] == "91000.5" and btc["market_cap"] == "1800000000000"
    assert rows[1]["max_supply"] is None


def snapshot():
    return {"fetched_at": "2026-11-27T12:00:00Z", "rows": si.project_row1(BODY)}


def test_supply_projection_is_by_id_not_ticker_and_supply_only():
    out = si.supply_projection(snapshot(), wanted_ids=["bitcoin", "polygon-ecosystem-token"],
                               alt_ids={"polygon-ecosystem-token": ["polygon"]})
    by = {r["coin_id"]: r for r in out}
    assert set(by) == {"bitcoin", "polygon-ecosystem-token"}             # the same-ticker clone is ignored
    assert set(by["bitcoin"]) == {"coin_id", "circulating_supply", "max_supply", "total_supply", "observed_at",
                                  "fetched_at"}
    assert by["bitcoin"]["circulating_supply"] == "20030493.123456789012"
    assert by["bitcoin"]["observed_at"] == "2026-11-27T11:59:00.000Z"
    assert by["bitcoin"]["fetched_at"] == "2026-11-27T12:00:00Z"
    pol = by["polygon-ecosystem-token"]
    assert pol["max_supply"] is None and pol["total_supply"] == "10"   # never 0, never total supply


def test_supply_projection_without_a_wanted_list_keeps_every_row():
    assert {r["coin_id"] for r in si.supply_projection(snapshot())} == {"bitcoin", "fake-btc-clone", "polygon"}
