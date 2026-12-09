"""Normaliser and clustering (Phase 05a Step C; design decisions 6-7, C2 restated for 05a)."""
from __future__ import annotations

from api.analytics.pair_trading import headline_dedupe as hd
from api.analytics.pair_trading import headline_tagging as ht


def _tag(cid="pepe", sym="PEPE"):
    return {"coin_id": cid, "symbol": sym, "rule": "bracketed-ticker", "matched_text": f"{sym}USDT"}


def _item(iid, source, published, *, lane="exchange-announcement", title=None, event="listing", coins=None,
          scope="coin"):
    title = title or f"notice {iid}"
    return {"id": iid, "lane": lane, "publisher_id": source, "publisher_label": source, "title": title, "url": "u",
            "published_at": published, "first_seen_at": published, "coins": [_tag()] if coins is None else coins,
            "story_id": iid, "other_source_count": 0, "is_roundup": False,
            "event_type": event if lane == "exchange-announcement" else None, "scope": scope}


def test_tracking_parameters_and_fragments_collapse_to_one_id():
    a = "https://Announcements.Bybit.com/en/article/new-listing-pepe/?utm_source=x&utm_medium=y#top"
    b = "https://announcements.bybit.com/en/article/new-listing-pepe?ref=abc"
    assert hd.canonical_link(a) == hd.canonical_link(b) == "https://announcements.bybit.com/en/article/new-listing-pepe"
    assert hd.item_id(a) == hd.item_id(b) and len(hd.item_id(a)) == 16
    assert hd.item_id(a, key="listing") != hd.item_id(a)


def test_query_parameters_that_matter_are_kept_sorted():
    assert hd.canonical_link("https://x.example/p?b=2&a=1&fbclid=z") == "https://x.example/p?a=1&b=2"


def test_normalise_title():
    assert hd.normalise_title("  New Listing:  PEPE/USDT!! ") == "new listing pepe usdt"


def test_bybit_notice_and_instruments_listing_share_one_story_earliest_shown():
    notice = _item("n1", "bybit-announcements", "2026-12-08T08:00:00Z", title="New Listing: PEPEUSDT Perpetual")
    diff = _item("d1", "bybit-instrument-changes", "2026-12-09T10:00:00Z", title="PEPEUSDT")
    out = {i["id"]: i for i in hd.assign_stories([diff, notice])}
    assert out["n1"]["story_id"] == out["d1"]["story_id"] == "n1"
    assert out["n1"]["other_source_count"] == 1


def test_listing_outside_the_window_or_another_coin_stays_apart():
    notice = _item("n1", "bybit-announcements", "2026-11-01T08:00:00Z")
    diff = _item("d1", "bybit-instrument-changes", "2026-12-09T10:00:00Z")
    other = _item("d2", "bybit-instrument-changes", "2026-11-01T09:00:00Z", coins=[_tag("sui", "SUI")])
    out = {i["id"]: i for i in hd.assign_stories([notice, diff, other])}
    assert {i["story_id"] for i in out.values()} == {"n1", "d1", "d2"}
    assert all(i["other_source_count"] == 0 for i in out.values())


def test_listing_window_is_seven_days_title_window_48_hours():
    notice = _item("n1", "bybit-announcements", "2026-12-03T10:00:00Z", title="New Listing: PEPEUSDT")
    diff = _item("d1", "bybit-instrument-changes", "2026-12-09T10:00:00Z", title="PEPEUSDT")   # 6 days later
    assert {i["story_id"] for i in hd.assign_stories([notice, diff])} == {"n1"}
    a = _item("a", "bybit-announcements", "2026-12-06T09:00:00Z", title="Wallet maintenance", event="other", coins=[])
    b = _item("b", "other-venue", "2026-12-09T10:00:00Z", title="Wallet maintenance", event="other",
              coins=[])                                                                             # 73 h later
    c = _item("c", "bybit-instrument-changes", "2026-12-07T08:00:00Z", title="Wallet maintenance", event="other",
              coins=[])                                                                             # 23 h later
    out = {i["id"]: i for i in hd.assign_stories([a, b, c])}
    assert (out["c"]["story_id"], out["b"]["story_id"]) == ("a", "b")


def test_a_multi_coin_batch_never_joins_by_event_type():
    two = [_tag(), _tag("sui", "SUI")]
    notice = _item("n1", "bybit-announcements", "2026-12-08T08:00:00Z", title="Delisting batch", event="delisting",
                   coins=two)
    diff = _item("d1", "bybit-instrument-changes", "2026-12-08T09:00:00Z", title="PEPEUSDT", event="delisting",
                 coins=two)
    assert {i["story_id"] for i in hd.assign_stories([notice, diff])} == {"n1", "d1"}


def test_same_title_in_another_lane_stays_apart():
    ann = _item("a1", "bybit-announcements", "2026-12-09T10:00:00Z", title="Pepe news", event="other", coins=[])
    pub = _item("p1", "some-publisher", "2026-12-09T10:05:00Z", lane="publisher", title="Pepe news", coins=[])
    assert {i["story_id"] for i in hd.assign_stories([ann, pub])} == {"a1", "p1"}


def test_status_incidents_never_merge_with_announcements_or_each_other():
    ann = _item("a1", "bybit-announcements", "2026-12-09T10:00:00Z", title="Degraded performance", event="other",
                coins=[], scope="market-wide")
    st1 = _item("s1", "status-kraken", "2026-12-09T10:05:00Z", lane="service-status", title="Degraded performance",
                coins=[], scope="market-wide")
    st2 = _item("s2", "status-coinbase", "2026-12-09T10:06:00Z", lane="service-status",
                title="Degraded performance", coins=[], scope="market-wide")
    out = {i["id"]: i for i in hd.assign_stories([ann, st1, st2])}
    assert [out[k]["story_id"] for k in ("a1", "s1", "s2")] == ["a1", "s1", "s2"]


def test_same_source_never_counts_as_another_source():
    a = _item("a", "bybit-announcements", "2026-12-09T10:00:00Z", title="Pepe news")
    b = _item("b", "bybit-announcements", "2026-12-09T11:00:00Z", title="Pepe news")
    out = {i["id"]: i for i in hd.assign_stories([a, b])}
    assert out["b"]["story_id"] == "b" and out["a"]["other_source_count"] == 0


def test_roundup_by_coin_count_or_category():
    rules = ht.parse_rules({"roundup_min_coins": 4, "roundup_categories": ["weekly-recap"], "coins": []})
    four = [_tag(c, c.upper()) for c in ("a", "b", "c", "d")]
    assert hd.is_roundup(four, [], rules) and not hd.is_roundup(four[:3], [], rules)
    assert hd.is_roundup([], ["Weekly-Recap"], rules)


# Phase 05b step 7: the publisher lane clusters across GDELT and rekt.news; official never joins another lane.
def test_gdelt_and_rekt_same_story_cluster_earliest_shown():
    g = _item("g1", "gdelt-crypto", "2026-12-09T10:00:00Z", lane="publisher", title="Protocol X drained for $5m")
    r = _item("r1", "rekt-news", "2026-12-09T09:00:00Z", lane="publisher", title="Protocol X Drained for $5M!")
    out = {i["id"]: i for i in hd.assign_stories([g, r])}
    assert out["g1"]["story_id"] == out["r1"]["story_id"] == "r1"
    assert out["g1"]["other_source_count"] == out["r1"]["other_source_count"] == 1


def test_official_never_merges_with_publisher():
    o = _item("o1", "sec-press", "2026-12-09T09:00:00Z", lane="official", title="SEC charges crypto firm")
    p = _item("p1", "gdelt-crypto", "2026-12-09T09:30:00Z", lane="publisher", title="SEC charges crypto firm")
    out = {i["id"]: i for i in hd.assign_stories([o, p])}
    assert out["o1"]["story_id"] == "o1" and out["p1"]["story_id"] == "p1"
    assert out["o1"]["other_source_count"] == out["p1"]["other_source_count"] == 0
