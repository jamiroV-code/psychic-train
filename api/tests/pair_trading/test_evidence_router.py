"""`GET /api/pair-trading/evidence` (Phase 07 step 6; E2, E5; REF 10 row 07, AC-9): store reads only."""
from __future__ import annotations

from datetime import datetime, timezone

import pytest
from fastapi.testclient import TestClient

from api.main import app
from api.routers.pair_trading import timeline as router_mod

client = TestClient(app)
NOW = datetime(2026, 11, 16, 23, 0, tzinfo=timezone.utc)
URL = "/api/pair-trading/evidence"


@pytest.fixture
def store(seeded, monkeypatch):
    monkeypatch.setattr(router_mod, "_now", lambda: NOW)


def test_five_blocks_per_leg_each_with_items_or_a_reason(store):
    body = client.get(URL, params={"long": "PEPE", "short": "SHIB"}).json()
    assert body["generated_at"] == "2026-11-16T23:00:00Z" and body["sources"] and body["chart_health"]
    assert [(leg["side"], leg["coin_id"], leg["symbol"]) for leg in body["legs"]] == [
        ("long", "pepe", "PEPE"), ("short", "shiba-inu", "SHIB")]
    for leg in body["legs"]:
        for block in ("unlocks", "headlines", "narrative"):
            b = leg[block]
            assert b["items"] or b["reason"], (leg["symbol"], block)
        assert leg["supply"]["state"] == "ok" or leg["supply"]["reason"]
        d = leg["dated_events"]
        assert d["row"]["pinned"] == leg["side"] and (d["row"]["events"] or d["reason"])
        assert (d["window_start"], d["window_end"]) == ("2026-11-16", "2027-02-14")
        assert {c["kind"] for c in d["row"]["coverage"]} == {"unlock", "listing", "delisting", "governance-vote"}


@pytest.mark.parametrize("params,code", [({}, 422), ({"long": "PEPE"}, 422), ({"long": "PEPE", "short": "PEPE"}, 422),
                                         ({"long": "NOPE", "short": "SHIB"}, 404),
                                         ({"long": "pe pe", "short": "SHIB"}, 422)])
def test_bad_requests(store, params, code):
    assert client.get(URL, params=params).status_code == code
