"""`/supply/unlocks`, `/supply/unlocks/revisions`, `/supply/coverage` (Phase 06 S2-F2/F3, Stage 2a; REF 10 row 06)."""
from __future__ import annotations

from datetime import date, datetime, timezone

import pytest
from fastapi.testclient import TestClient

from api.main import app
from api.routers.pair_trading import supply as supply_router
from api.scripts.pair_trading_seed.supply import approve, entry, event, write_curated_day
from api.tests.pair_trading.test_unlock_kinds import allow_display

client = TestClient(app)
NOW = datetime(2026, 11, 29, 6, 0, tzinfo=timezone.utc)
BASE = "/api/pair-trading/supply"


@pytest.fixture
def world(seeded, monkeypatch):
    monkeypatch.setattr(supply_router, "_now", lambda: NOW)
    allow_display()
    e1 = approve(entry("shiba-inu", "SHIB", "has-schedule", [event("cliff", tokens="100")]), "2026-11-26")
    e2 = approve(entry("shiba-inu", "SHIB", "has-schedule", [event("cliff", tokens="140")]), "2026-11-26")
    write_curated_day(date(2026, 11, 27), {"shiba-inu": e1, "pepe": None})
    write_curated_day(date(2026, 11, 28), {"shiba-inu": e2, "pepe": None})


def _check_envelope(body):
    assert body["generated_at"] == "2026-11-29T06:00:00Z" and body["chart_health"] is None
    assert {s["source_id"] for s in body["sources"]} == {"curated-unlock-schedules", "coingecko-supply",
                                                         "unlock-page-watch", "xrpl-escrow"}


def test_unlocks_shape(world):
    r = client.get(f"{BASE}/unlocks", params={"coin": "SHIB"})
    assert r.status_code == 200
    body = r.json()
    _check_envelope(body)
    (ev,) = body["events"]
    assert ev["id"] == "shiba-inu:cliff" and ev["tokens"] == "140" and ev["kind_text"] == "one-off"
    for k in ("pct_circulating", "pct_max_supply", "usd_value", "usd_vs_average_daily_volume"):
        assert ev[k]["value"] is None and ev[k]["state"] != "ok" and ev[k]["reason"]      # named, never 0


def test_revisions_and_coverage(world):
    body = client.get(f"{BASE}/unlocks/revisions", params={"coin": "SHIB"}).json()
    _check_envelope(body)
    assert [(x["change"], x["earlier"]["tokens"], x["later"]["tokens"], x["first_seen_on"]) for x in body["revisions"]] \
        == [("resized", "100", "140", "2026-11-28")]
    assert body["gaps"] == [] and body["first_effective_on"] == "2026-11-27"
    cov = client.get(f"{BASE}/coverage").json()
    _check_envelope(cov)
    assert cov["has_schedule"] == ["shiba-inu"] and cov["no_schedule_in_source"] == ["pepe"]
    pepe = next(c for c in cov["coins"] if c["coin_id"] == "pepe")
    assert pepe["symbol"] == "PEPE" and pepe["curation"]["reason"] == "no-file"


def test_a_coin_without_schedule_reads_its_state(world):
    body = client.get(f"{BASE}/unlocks", params={"coin": "PEPE"}).json()
    assert body["events"] == [] and body["coverage"]["state"] == "no-schedule-in-source"
    assert body["curation"]["reason"] == "no-file"


@pytest.mark.parametrize("path", ["/unlocks", "/unlocks/revisions"])
def test_unknown_and_malformed_coin(world, path):
    assert client.get(f"{BASE}{path}", params={"coin": "ZZZZ"}).status_code == 404
    assert client.get(f"{BASE}{path}", params={"coin": "shib!"}).status_code == 422
    assert client.get(f"{BASE}{path}").status_code == 422


# --- Phase 06 Stage 2b, S2-F1: /supply/evidence --------------------------------------------------------------------

def test_evidence_shape_and_named_states(world):
    r = client.get(f"{BASE}/evidence", params={"coin": "SHIB"})
    assert r.status_code == 200
    body = r.json()
    assert body["generated_at"] == "2026-11-29T06:00:00Z" and body["chart_health"] is None
    assert {s["source_id"] for s in body["sources"]} == {"bybit-margin", "coingecko-treasury"}
    assert body["coin_id"] == "shiba-inu" and body["symbol"] == "SHIB"
    assert [b["state"] for b in body["borrow"]] == ["not-collected-yet"]
    assert {t["state"] for t in body["treasury"]} == {"not-covered"}
    assert {f["family"] for f in body["not_built"]} == {"staking", "exchange-balances", "labelled-transfers",
                                                        "buyback-burn"}


def test_evidence_unknown_and_malformed_coin(world):
    assert client.get(f"{BASE}/evidence", params={"coin": "ZZZZ"}).status_code == 404
    assert client.get(f"{BASE}/evidence", params={"coin": "shib!"}).status_code == 422
