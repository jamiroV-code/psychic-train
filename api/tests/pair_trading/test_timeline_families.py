"""Timetable v2 Slice 4 step 1 (frozen 3.5, 7.1; TT-40, TT-41): the five headline kinds are served in the stubs, the
ledger, the facets and `/timeline/events`; news is drawn for the pinned legs only unless `news=all`, and without legs
`news=legs` serves none and says so in `families`."""
from __future__ import annotations

from datetime import datetime, timezone

import pytest
from fastapi.testclient import TestClient

from api.data.pair_trading import headline_store, sources
from api.main import app
from api.models.pair_trading.timeline import EVENT_KINDS, STUB_FLAGS
from api.routers.pair_trading import timeline as router_mod

client = TestClient(app)
NOW = datetime(2026, 11, 16, 23, 0, tzinfo=timezone.utc)
AT = "2026-11-16T22:55:00Z"
URL = "/api/pair-trading/timeline"
NEW_KINDS = ("official-notice", "news", "protocol-release", "security-advisory", "service-incident")


def _item(iid, lane, publisher, coins=(), scope="coin", **kw):
    doc = {"id": iid, "lane": lane, "publisher_id": publisher, "publisher_label": publisher.upper(),
           "title": f"Title {iid}", "url": f"https://x.example/{iid}", "published_at": "2026-11-15T10:00:00Z",
           "first_seen_at": AT,
           "coins": [{"coin_id": c, "symbol": s, "rule": "cashtag", "matched_text": f"${s}"} for c, s in coins],
           "story_id": iid, "other_source_count": 0, "is_roundup": False, "event_type": None, "scope": scope,
           "source_state": None, "scheduled_for": None, "starts_at": None, "ends_at": None}
    doc.update(kw)
    return doc


@pytest.fixture
def store(seeded, monkeypatch):
    monkeypatch.setattr(router_mod, "_now", lambda: NOW)
    headline_store.append([
        _item("off1", "official", "sec-press", scope="market-wide"),
        _item("news-pepe", "publisher", "gdelt-crypto", [("pepe", "PEPE")]),
        _item("news-mnt", "publisher", "gdelt-crypto", [("mantle", "MNT")]),
        _item("rel1", "protocol", "github-releases", [("pepe", "PEPE")]),
        _item("adv1", "protocol", "github-advisories", [("shiba-inu", "SHIB")]),
        _item("inc-open", "service-status", "status-kraken", scope="market-wide", starts_at="2026-11-14T08:00:00Z"),
        _item("inc-done", "service-status", "status-kraken", scope="market-wide", starts_at="2026-11-13T08:00:00Z",
              ends_at="2026-11-13T09:30:00Z"),
    ])
    for sid in ("sec-press", "gdelt-crypto", "github-releases", "github-advisories", "status-kraken"):
        headline_store.record_run(sid, AT, ok=True)
        sources.record_status(sid, ok=True, at=AT)


def _by_id(body):
    st = body["stubs"]
    codes = {int(k): v for k, v in body["kind_codes"].items()}
    return {i: {"kind": codes[k], "row": r, "end": e, "flags": f}
            for i, k, r, e, f in zip(st["id"], st["kind"], st["row"], st["end_ms"], st["flags"])}


def _row_of(body, stub):
    rows = body["market_wide_rows"] if stub["flags"] & STUB_FLAGS["market_row"] else body["rows"]
    return rows[stub["row"]]


def test_the_five_headline_kinds_are_served_by_default_in_kind_code_order():
    assert EVENT_KINDS[:5] == ("unlock", "listing", "delisting", "governance-vote", "market-wide")
    assert EVENT_KINDS[5:] == NEW_KINDS


def test_legs_news_only_official_in_the_market_band_incidents_as_periods(store):
    body = client.get(URL, params={"long": "PEPE", "short": "SHIB"}).json()
    assert body["kinds"] == list(EVENT_KINDS) and body["news"] == "legs"
    by = _by_id(body)
    assert set(by) == {"off1", "news-pepe", "rel1", "adv1", "inc-open", "inc-done"}           # TT-41: no MNT news
    assert {i: s["kind"] for i, s in by.items()} == {
        "off1": "official-notice", "news-pepe": "news", "rel1": "protocol-release", "adv1": "security-advisory",
        "inc-open": "service-incident", "inc-done": "service-incident"}
    assert _row_of(body, by["off1"])["row_id"] == "market-wide:sec-press"                     # the market-wide band
    assert _row_of(body, by["news-pepe"])["coin_id"] == "pepe"
    assert _row_of(body, by["adv1"])["coin_id"] == "shiba-inu"
    assert not by["news-pepe"]["flags"] & STUB_FLAGS["market_row"]
    assert by["inc-done"]["end"] == int(datetime(2026, 11, 13, 9, 30, tzinfo=timezone.utc).timestamp() * 1000)
    assert by["inc-open"]["end"] is None and by["inc-open"]["flags"] & STUB_FLAGS["open_end"]  # running: open end
    fam = {f["family"]: f for f in body["families"]}
    assert fam["news"]["drawn"] == "legs" and fam["news"]["reason"] is None
    assert fam["official"]["drawn"] == "all" and fam["official"]["state"] == "ok"
    assert set(fam["protocol"]["kinds"]) == {"governance-vote", "protocol-release", "security-advisory"}


def test_news_all_draws_every_coins_news(store):
    body = client.get(URL, params={"long": "PEPE", "short": "SHIB", "news": "all"}).json()
    by = _by_id(body)
    assert body["news"] == "all" and {"news-pepe", "news-mnt"} <= set(by)
    assert _row_of(body, by["news-mnt"])["coin_id"] == "mantle"
    assert {f["family"]: f["drawn"] for f in body["families"]}["news"] == "all"


def test_without_legs_news_legs_serves_none_and_says_so(store):
    body = client.get(URL).json()
    assert not any(s["kind"] == "news" for s in _by_id(body).values())
    fam = {f["family"]: f for f in body["families"]}
    assert fam["news"]["drawn"] == "none" and fam["news"]["reason"] == "legs_not_chosen"
    assert {"off1", "inc-open"} <= set(_by_id(body))                                          # other families stay
    every = _by_id(client.get(URL, params={"news": "all"}).json())
    assert {"news-pepe", "news-mnt"} <= set(every)


def test_ledger_and_facets_use_the_same_news_rule(store):
    led = client.get(URL + "/ledger", params={"long": "PEPE", "short": "SHIB"}).json()
    assert set(led["ids"]) == {"off1", "news-pepe", "rel1", "adv1", "inc-open", "inc-done"}
    assert led["facet_counts"]["kind"]["news"] == 1 and led["facet_counts"]["kind"]["service-incident"] == 2
    assert led["facet_counts"]["layer"]["headlines"] == 6
    every = client.get(URL + "/ledger", params={"long": "PEPE", "short": "SHIB", "news": "all"}).json()
    assert "news-mnt" in every["ids"] and every["total"] == 7


def test_events_serve_the_new_kinds_with_source_text_titles(store):
    body = client.get(URL + "/events", params={"ids": "off1,news-pepe,rel1,adv1,inc-open,inc-done"}).json()
    assert body["missing_ids"] == []
    got = {e["record"]["id"]: e for e in body["items"]}
    assert got["news-pepe"]["record"]["kind"] == "news" and got["news-pepe"]["title"] == "Title news-pepe"
    assert got["off1"]["record"]["coin_id"] is None and got["off1"]["record"]["prov"]["source_id"] == "sec-press"
    assert got["inc-done"]["record"]["end"] == "2026-11-13T09:30:00Z"
    assert got["inc-open"]["record"]["end"] is None


def test_kinds_param_accepts_a_new_kind_and_news_rejects_others(store):
    body = client.get(URL, params={"long": "PEPE", "short": "SHIB", "kinds": "news"}).json()
    assert body["kinds"] == ["news"] and set(_by_id(body)) == {"news-pepe"}
    assert client.get(URL, params={"news": "some"}).status_code == 422


def test_every_kind_has_one_lane_one_family_and_passes_the_value_lists():
    """TT-42 (server half; the web half pins shape and phrase): the index dictionary is the served kind list, and every
    kind sits in exactly one lane and one family and carries no verdict or countdown word."""
    from api.analytics.pair_trading.timeline_index import KINDS
    from api.models.pair_trading.timeline import FAMILY_KINDS, LANE_KINDS
    from api.tests.pair_trading import no_verdict as nv

    assert KINDS == EVENT_KINDS
    for kind in EVENT_KINDS:
        assert [ln for ln, ks in LANE_KINDS.items() if kind in ks] != [] and \
            len([ln for ln, ks in LANE_KINDS.items() if kind in ks]) == 1, kind
        assert len([f for f, ks in FAMILY_KINDS.items() if kind in ks]) == 1, kind
        assert nv.hits(kind, nv.VALUE_WORDS + nv.COUNTDOWN_WORDS) == [] and not nv.COUNTDOWN_RE.search(kind)


def test_news_about_both_legs_is_news_for_the_legs(store):
    """Review fix (PR 313): `news=legs` tests the item's coin tags, not its drawn row. A story about both legs has
    two coins, so it sits on its publisher's market-wide row; it is still news for the legs and carries `both_legs`."""
    headline_store.append([_item("news-both", "publisher", "gdelt-crypto", [("pepe", "PEPE"), ("shiba-inu", "SHIB")]),
                           _item("news-other2", "publisher", "gdelt-crypto", [("mantle", "MNT"), ("dogecoin", "DOGE")])])
    by = _by_id(client.get(URL, params={"long": "PEPE", "short": "SHIB"}).json())
    assert "news-both" in by and by["news-both"]["flags"] & STUB_FLAGS["both_legs"]
    assert "news-other2" not in by
    ledger = client.get(URL + "/ledger", params={"long": "PEPE", "short": "SHIB"}).json()
    assert "news-both" in ledger["ids"] and "news-other2" not in ledger["ids"]
