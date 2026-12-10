"""`GET /api/pair-trading/timeline` (Phase 07 step 6; E2, E5; REF 10 row 07; CR-P07-1): store reads only."""
from __future__ import annotations

from datetime import datetime, timezone

import pytest
from fastapi.testclient import TestClient

from api.data.pair_trading import headline_store, sources
from api.main import app
from api.routers.pair_trading import timeline as router_mod

client = TestClient(app)
NOW = datetime(2026, 11, 16, 23, 0, tzinfo=timezone.utc)
AT = "2026-11-16T22:55:00Z"
URL = "/api/pair-trading/timeline"


def _item(iid, coins=(), scope="coin", event="listing"):
    return {"id": iid, "lane": "exchange-announcement", "publisher_id": "bybit-announcements",
            "publisher_label": "Bybit", "title": f"Notice {iid}", "url": f"https://x.example/{iid}",
            "published_at": "2026-11-15T10:00:00Z", "first_seen_at": AT,
            "coins": [{"coin_id": c, "symbol": s, "rule": "cashtag", "matched_text": f"${s}"} for c, s in coins],
            "story_id": iid, "other_source_count": 0, "is_roundup": False, "event_type": event, "scope": scope,
            "source_state": None, "scheduled_for": None, "starts_at": None, "ends_at": None}


@pytest.fixture
def store(seeded, monkeypatch):
    monkeypatch.setattr(router_mod, "_now", lambda: NOW)
    headline_store.append([_item("p1", [("pepe", "PEPE")]), _item("w1", scope="market-wide", event="other")])
    headline_store.record_run("bybit-announcements", "2026-11-01T00:00:00Z", ok=True)
    headline_store.record_run("bybit-announcements", AT, ok=True)
    sources.record_status("bybit-announcements", ok=True, at=AT)


def _walk(node, path="$"):
    if isinstance(node, dict):
        for k, v in node.items():
            yield from _walk(v, f"{path}.{k}")
    elif isinstance(node, list):
        for i, v in enumerate(node):
            yield from _walk(v, f"{path}[{i}]")
    else:
        yield path, node


def test_shape_default_range_sources_health_and_agenda_parity(store):
    body = client.get(URL, params={"long": "PEPE", "short": "SHIB"}).json()
    assert body["generated_at"] == "2026-11-16T23:00:00Z" and body["sources"]
    assert body["range"] == {"start": "2026-08-18", "end": "2027-02-14", "default": True, "max_days": 731}
    assert body["kinds"] == ["unlock", "listing", "delisting", "governance-vote", "market-wide"]
    assert [(r["coin_id"], r["pinned"]) for r in body["rows"][:2]] == [("pepe", "long"), ("shiba-inu", "short")]
    assert [e["record"]["id"] for e in body["rows"][0]["events"]] == ["p1"]
    assert body["rows"][0]["events"][0]["title"] == "Notice p1"
    assert [r["row_id"] for r in body["market_wide_rows"]] == ["market-wide:bybit-announcements"]
    ids = [e["record"]["id"] for r in body["rows"] + body["market_wide_rows"] for e in r["events"]]
    assert sorted(ids) == sorted(body["agenda"]) and len(ids) == len(set(ids))
    assert body["chart_health"]["state"] in ("current", "warning", "unavailable")
    assert {ln["lane"] for ln in body["lanes"]} == {"conditions", "headlines", "governance", "supply"}
    c = body["counts"]
    parts = (c["coins_shown"] + c["coins_with_schedule_nothing_in_range"] + c["coins_without_schedule_source"]
             + c["coins_schedule_source_unavailable"])
    assert parts == c["total"] - c["hidden_by_filter"]


def test_no_zero_or_blank_stands_for_a_missing_value(store):
    body = client.get(URL, params={"long": "PEPE", "short": "SHIB"}).json()
    for part in ("rows", "market_wide_rows", "lanes"):
        for path, v in _walk(body[part]):
            if ".record." in path:
                continue                         # EventRecord is Phase 01's frozen model, embedded unchanged
            assert v != "", path
            if path.endswith((".draw_scale", ".covered_from", ".covered_to")):
                assert v != 0, path


def test_kinds_filter_and_explicit_range(store):
    body = client.get(URL, params={"long": "PEPE", "short": "SHIB", "kinds": "unlock,governance-vote",
                                   "start": "2026-11-01", "end": "2026-11-30"}).json()
    assert body["kinds"] == ["unlock", "governance-vote"] and body["market_wide_rows"] == []
    assert body["range"] == {"start": "2026-11-01", "end": "2026-11-30", "default": False, "max_days": 731}
    assert {c["kind"] for r in body["rows"] for c in r["coverage"]} == {"unlock", "governance-vote"}
    assert {ln["lane"] for ln in body["lanes"]} == {"conditions", "governance", "supply"}


def test_missing_legs_are_allowed(store):
    body = client.get(URL).json()
    assert all(r["pinned"] is None for r in body["rows"])


@pytest.mark.parametrize("params,code", [
    ({"long": "PEPE"}, 422),
    ({"long": "PEPE", "short": "PEPE"}, 422),
    ({"long": "pepe", "short": "SHIB"}, 422),
    ({"long": "NOPE", "short": "SHIB"}, 404),
    ({"kinds": "unlock,rumour"}, 422),
    ({"start": "2026-11-01"}, 422),
    ({"start": "2026-13-01", "end": "2026-12-01"}, 422),
    ({"start": "2026-11-01", "end": "2026-11-01"}, 422),
    ({"start": "2026-11-02", "end": "2026-11-01"}, 422),
    ({"start": "2024-01-01", "end": "2026-11-01"}, 422),
    ({"narr": "not-a-narrative"}, 422),
])
def test_bad_requests(store, params, code):
    assert client.get(URL, params=params).status_code == code
