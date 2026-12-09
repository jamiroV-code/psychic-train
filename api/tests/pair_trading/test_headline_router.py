"""`GET /api/pair-trading/headlines` (Phase 05a Step F; REF 11.1, CR-P05-4): store reads only, named states."""
from __future__ import annotations

from datetime import datetime, timezone

import pytest
from fastapi.testclient import TestClient

from api.data.pair_trading import headline_store, sources
from api.main import app
from api.routers.pair_trading import headlines as router_mod

client = TestClient(app)
NOW = datetime(2026, 11, 16, 23, 0, tzinfo=timezone.utc)
AT = "2026-11-16T22:55:00Z"                           # inside every 05a row's staleness threshold
URL = "/api/pair-trading/headlines"


def _tag(cid, sym):
    return {"coin_id": cid, "symbol": sym, "rule": "cashtag", "matched_text": f"${sym}"}


def _item(iid, *, lane="exchange-announcement", coins=(), scope="coin", published=AT, roundup=False, event="other"):
    return {"id": iid, "lane": lane, "publisher_id": "bybit-announcements" if lane != "service-status"
            else "status-kraken", "publisher_label": "Bybit", "title": f"Bearish words allowed in {iid}",
            "url": f"https://x.example/{iid}", "published_at": published, "first_seen_at": AT,
            "coins": [_tag(*c) for c in coins], "story_id": iid, "other_source_count": 0, "is_roundup": roundup,
            "event_type": event if lane == "exchange-announcement" else None, "scope": scope,
            "source_state": "investigating, minor" if lane == "service-status" else None, "scheduled_for": None,
            "starts_at": None, "ends_at": None}


@pytest.fixture
def store(seeded, monkeypatch):
    monkeypatch.setattr(router_mod, "_now", lambda: NOW)
    headline_store.append([
        _item("p1", coins=[("pepe", "PEPE")], event="listing"),
        _item("s1", coins=[("shiba-inu", "SHIB")]),
        _item("r1", coins=[("pepe", "PEPE"), ("shiba-inu", "SHIB"), ("sky", "SKY"), ("mantle", "MNT")],
              scope="market-wide", roundup=True),
        _item("k1", lane="service-status", scope="market-wide"),
        _item("old", coins=[("pepe", "PEPE")], published="2026-10-01T00:00:00Z")])
    headline_store.write_tagging_state("h", {"pepe": True, "shiba-inu": True, "mantle": True, "sky": False})
    headline_store.record_run("bybit-announcements", AT, ok=True)
    for sid in ("bybit-announcements", "bybit-instrument-changes", "status-kraken"):
        sources.record_status(sid, ok=True, at=AT)


def test_shape_sources_generated_at_and_default_period(store):
    body = client.get(URL).json()
    assert body["generated_at"] == "2026-11-16T23:00:00Z" and body["refresh_default_seconds"] == 300
    assert {s["source_id"] for s in body["sources"]} >= {"bybit-announcements", "status-kraken",
                                                         "okx-announcements"}
    assert {"announcements", "service-status"} <= {s["family"] for s in body["sources"]}          # + 05b families
    assert [i["id"] for i in body["items"]] == ["k1", "p1", "r1", "s1"]          # `old` is outside 7 days
    assert body["last_collected_at"] == AT and body["coin"] is None and body["chart_health"] is None
    assert all(i["pair_scope"] is None for i in body["items"])


def test_lane_since_and_hide_roundups(store):
    assert [i["id"] for i in client.get(URL, params={"lane": "service-status"}).json()["items"]] == ["k1"]
    assert "old" in [i["id"] for i in client.get(URL, params={"since": "2026-09-01"}).json()["items"]]
    body = client.get(URL, params={"hide_roundups": True}).json()
    assert "r1" not in [i["id"] for i in body["items"]] and body["hidden_roundups"] == 1


def test_coin_filter_and_empty_coin_carries_its_state(store):
    body = client.get(URL, params={"coin": "PEPE"}).json()
    assert [i["id"] for i in body["items"]] == ["p1", "r1"] and body["coin"] == "PEPE"
    body = client.get(URL, params={"coin": "SKY", "hide_roundups": True}).json()
    assert body["items"] == [] and body["coin_state"]["state"] == "cannot-be-collected"
    body = client.get(URL, params={"coin": "MNT", "hide_roundups": True}).json()
    assert body["items"] == [] and body["coin_state"]["state"] == "no-headlines-in-period"


def test_pair_scope_when_long_and_short_are_given(store):
    body = client.get(URL, params={"long": "PEPE", "short": "SHIB"}).json()
    got = {i["id"]: i["pair_scope"] for i in body["items"]}
    assert got == {"k1": "market-wide", "p1": "long-leg", "r1": "both-legs", "s1": "short-leg"}


@pytest.mark.parametrize("params,code", [({"coin": "QQQQ"}, 404), ({"coin": "bad coin!"}, 422),
                                         ({"lane": "rumours"}, 422), ({"since": "yesterday"}, 422),
                                         ({"long": "PEPE"}, 422), ({"long": "PEPE", "short": "NOPE"}, 404)])
def test_unknown_coin_404_and_malformed_422(store, params, code):
    assert client.get(URL, params=params).status_code == code


def test_the_request_calls_no_source(store, monkeypatch):
    from api.data.pair_trading import announcements_bybit
    monkeypatch.setattr(announcements_bybit, "gated_get", lambda *a, **k: pytest.fail("a request called a source"))
    assert client.get(URL).status_code == 200


# Phase 05b step 10: the new lanes filter; an official market-wide item reads `market-wide` for a pair.
def test_05b_lanes_filter_and_official_market_wide_pair_scope(store):
    headline_store.append([{**_item("o1", lane="exchange-announcement", scope="market-wide"), "lane": "official",
                            "publisher_id": "sec-press", "event_type": None},
                           {**_item("g1", coins=[("pepe", "PEPE")]), "lane": "protocol",
                            "publisher_id": "github-releases", "event_type": None}])
    assert [i["id"] for i in client.get(URL, params={"lane": "official"}).json()["items"]] == ["o1"]
    assert [i["id"] for i in client.get(URL, params={"lane": "protocol"}).json()["items"]] == ["g1"]
    assert client.get(URL, params={"lane": "publisher"}).json()["items"] == []
    got = {i["id"]: i["pair_scope"] for i in client.get(URL, params={"long": "PEPE", "short": "SHIB"}).json()["items"]}
    assert got["o1"] == "market-wide" and got["g1"] == "long-leg"
    fams = {s["family"] for s in client.get(URL).json()["sources"]}
    assert {"official", "publisher", "protocol"} <= fams
