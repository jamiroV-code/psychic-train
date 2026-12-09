"""`announcement_events` (Phase 05a Step F; REF 11.3, 11.4, design decision 10): ids pinned for Phase 07."""
from __future__ import annotations

import pytest

from api.analytics.pair_trading import headlines as hl
from api.data.pair_trading import headline_store

START, END = "2026-12-01T00:00:00Z", "2026-12-31T00:00:00Z"


@pytest.fixture(autouse=True)
def _iso_cache(isolated_cache):
    return isolated_cache


def _tag(cid):
    return {"coin_id": cid, "symbol": cid.upper(), "rule": "cashtag", "matched_text": f"${cid.upper()}"}


def _item(iid, *, event="listing", scope="coin", coins=("pepe",), published="2026-12-09T10:00:00Z", story=None,
          source="bybit-announcements", scheduled=None):
    return {"id": iid, "lane": "exchange-announcement", "publisher_id": source, "publisher_label": "Bybit",
            "title": f"notice {iid}", "url": f"https://x.example/{iid}", "published_at": published,
            "first_seen_at": "2026-12-09T12:00:00Z", "coins": [_tag(c) for c in coins], "story_id": story or iid,
            "other_source_count": 0, "is_roundup": False, "event_type": event, "scope": scope,
            "scheduled_for": scheduled, "source_state": None, "starts_at": None, "ends_at": None}


def test_single_coin_listing_and_delisting_give_one_record_each_with_the_coin_id():
    headline_store.append([_item("l1"), _item("d1", event="delisting", coins=("shiba-inu",),
                                              scheduled="2026-12-20T00:00:00Z")])
    recs = {r.id: r for r in hl.announcement_events(["pepe", "shiba-inu"], START, END)}
    assert (recs["l1"].kind, recs["l1"].coin_id, recs["l1"].scheduled_for) == ("listing", "pepe", None)
    assert (recs["d1"].kind, recs["d1"].coin_id, recs["d1"].scheduled_for) == ("delisting", "shiba-inu",
                                                                              "2026-12-20T00:00:00Z")
    r = recs["l1"]
    assert (r.date_precision, r.start, r.announced_at, r.observed_at) == (
        "instant", "2026-12-09T10:00:00Z", "2026-12-09T10:00:00Z", "2026-12-09T12:00:00Z")
    assert r.prov.source_id == "bybit-announcements" and r.size is None


def test_venue_wide_and_batch_items_give_one_market_wide_record():
    headline_store.append([_item("m1", event="other", scope="market-wide", coins=()),
                           _item("b1", event="delisting", scope="market-wide", coins=("pepe", "shiba-inu"))])
    recs = hl.announcement_events(["pepe"], START, END)
    assert sorted((r.id, r.kind, r.coin_id) for r in recs) == [("b1", "market-wide", None),
                                                               ("m1", "market-wide", None)]
    assert {c["coin_id"] for c in headline_store.get("b1")["coins"]} == {"pepe", "shiba-inu"}


def test_ids_equal_item_ids_never_twice_and_a_clustered_story_yields_its_lead_only():
    headline_store.append([_item("n1"), _item("d9", source="bybit-instrument-changes", story="n1",
                                              published="2026-12-10T10:00:00Z")])
    recs = hl.announcement_events(["pepe"], START, END)
    assert [r.id for r in recs] == ["n1"]


def test_caution_notice_and_other_coins_and_range_yield_no_record_but_stay_in_the_lane():
    headline_store.append([_item("c1", event="caution-notice"), _item("x1", coins=("sui",)),
                           _item("o1", published="2026-11-01T00:00:00Z"), _item("u1", coins=())])
    assert hl.announcement_events(["pepe"], START, END) == []
    assert {i["id"] for i in headline_store.read(lane="exchange-announcement")} == {"c1", "x1", "o1", "u1"}


@pytest.mark.parametrize("lane,source", [("official", "sec-press"), ("protocol", "github-releases"),
                                         ("publisher", "gdelt-crypto")])
def test_05b_lane_items_never_yield_an_event_record(lane, source):
    headline_store.append([{**_item("x1", event=None, source=source), "lane": lane}])
    assert hl.announcement_events(["pepe"], START, END) == []
