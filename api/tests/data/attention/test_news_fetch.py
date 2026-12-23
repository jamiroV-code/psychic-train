"""WP3 Step 28: News feeds, Discourse forums, and HN Algolia fetcher tests (AC-6, P1-10)."""
from __future__ import annotations

from datetime import date, datetime, timezone
import gzip
import importlib.util
import json
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

import httpx
import pytest

from api.data.attention import news_fetch, source_halt
from api.data.attention.perp_fetch import SourceStopped
from api.data.pair_trading import budget
from api.tests.network_guard import deny_network
from api.tests.p1b_support import FakeClock, approve_rows, counted_client, p1b_env  # noqa: F401

FIXTURES = Path(__file__).resolve().parent / "fixtures" / "p1b"
DAY = date(2026, 12, 14)
NOW = datetime(2026, 12, 15, 0, 35, 0, tzinfo=timezone.utc)
DAY_START = int(datetime(2026, 12, 14, 0, 0, tzinfo=timezone.utc).timestamp())
DAY_MID = DAY_START + 12 * 3600
DAY_END = DAY_START + 24 * 3600

FEED_ENTRY = {
    "id": "coindesk",
    "url": "https://www.coindesk.com/arc/outboundfeeds/rss/",
    "terms_host": "www.coindesk.com",
    "kind": "rss",
}
FORUM_ENTRY = {
    "id": "ethresear",
    "url": "https://ethresear.ch",
    "terms_host": "ethresear.ch",
    "kind": "discourse",
}


@pytest.fixture(autouse=True)
def _no_network(monkeypatch, p1b_env):
    deny_network(monkeypatch)


def _fx_bytes(name: str) -> bytes:
    return (FIXTURES / name).read_bytes()


def _xml_resp(body: bytes, *, ctype: str = "application/rss+xml; charset=utf-8", status: int = 200) -> httpx.Response:
    return httpx.Response(status, content=body, headers={"Content-Type": ctype})


def test_the_url_comes_only_from_the_approved_overlay_entry(tmp_path, monkeypatch):
    approve_rows(tmp_path, monkeypatch, ["news-feeds"])
    clock = FakeClock()
    client, reqs = counted_client(lambda req: _xml_resp(_fx_bytes("rss_basic.xml")))
    bad_entry = {**FEED_ENTRY, "url": "https://evil.invalid/rss.xml"}
    res = news_fetch.fetch_feed(bad_entry, DAY, client=client, sleep=clock.sleep, clock=clock, now=NOW)
    assert res.state == "failed"
    assert len(reqs) == 0


@pytest.mark.parametrize(
    "ctype,ok",
    [
        ("application/rss+xml", True),
        ("application/atom+xml; charset=utf-8", True),
        ("application/xml", True),
        ("text/xml", True),
        ("text/html; charset=utf-8", False),
    ],
)
def test_content_type_is_one_of_the_four_xml_tokens_and_text_html_is_a_failure(tmp_path, monkeypatch, ctype, ok):
    approve_rows(tmp_path, monkeypatch, ["news-feeds"])
    clock = FakeClock()
    client, _ = counted_client(lambda req: _xml_resp(_fx_bytes("rss_basic.xml"), ctype=ctype))
    res = news_fetch.fetch_feed(FEED_ENTRY, DAY, client=client, sleep=clock.sleep, clock=clock, now=NOW)
    assert (res.state == "reached") is ok


def test_doctype_feed_is_a_failure_and_never_parsed(tmp_path, monkeypatch):
    approve_rows(tmp_path, monkeypatch, ["news-feeds"])
    clock = FakeClock()
    client, _ = counted_client(lambda req: _xml_resp(_fx_bytes("rss_doctype.xml")))
    res = news_fetch.fetch_feed(FEED_ENTRY, DAY, client=client, sleep=clock.sleep, clock=clock, now=NOW)
    assert res.state == "failed"
    assert res.items == ()


def test_oversized_body_is_refused_without_reading_it_all(tmp_path, monkeypatch):
    approve_rows(tmp_path, monkeypatch, ["news-feeds"])
    clock = FakeClock()
    bytes_read = [0]
    chunk = b"a" * 65_536

    class _HugeStream(httpx.SyncByteStream):
        def __iter__(self):
            for _ in range(160):  # ~10 MB
                bytes_read[0] += len(chunk)
                yield chunk

    client, _ = counted_client(
        lambda req: httpx.Response(200, headers={"Content-Type": "application/xml"}, stream=_HugeStream())
    )
    res = news_fetch.fetch_feed(FEED_ENTRY, DAY, client=client, sleep=clock.sleep, clock=clock, now=NOW, max_bytes=200_000)
    assert res.state == "failed"
    assert bytes_read[0] <= 200_000 + len(chunk)


def test_gzip_bomb_is_refused_within_the_decoded_cap(tmp_path, monkeypatch):
    approve_rows(tmp_path, monkeypatch, ["news-feeds"])
    clock = FakeClock()
    raw = b"0" * 500_000
    compressed = gzip.compress(raw)
    assert len(compressed) < 10_000  # tiny compressed, huge decoded
    client, _ = counted_client(
        lambda req: httpx.Response(
            200,
            content=compressed,
            headers={"Content-Type": "application/xml", "Content-Encoding": "gzip"},
        )
    )
    res = news_fetch.fetch_feed(FEED_ENTRY, DAY, client=client, sleep=clock.sleep, clock=clock, now=NOW, max_bytes=100_000)
    assert res.state == "failed"


def test_the_delphi_sized_feed_2_04_MB_is_accepted_and_a_5_MB_feed_is_refused(tmp_path, monkeypatch):
    approve_rows(tmp_path, monkeypatch, ["news-feeds"])
    clock = FakeClock()
    pad = b"<!-- " + b"x" * 2_040_000 + b" -->"
    body_ok = (
        b'<?xml version="1.0" encoding="UTF-8"?><rss version="2.0"><channel>'
        + pad
        + b'<item><title>$BTC</title><link>https://e.org/1</link><pubDate>Mon, 14 Dec 2026 12:00:00 GMT</pubDate></item>'
        + b'<item><title>Old</title><link>https://e.org/0</link><pubDate>Sun, 13 Dec 2026 12:00:00 GMT</pubDate></item>'
        + b'</channel></rss>'
    )
    client_ok, _ = counted_client(lambda req: _xml_resp(body_ok))
    res_ok = news_fetch.fetch_feed(FEED_ENTRY, DAY, client=client_ok, sleep=clock.sleep, clock=clock, now=NOW)
    assert res_ok.state == "reached"

    body_big = b"<rss>" + b"x" * 5_000_000 + b"</rss>"
    client_big, _ = counted_client(lambda req: _xml_resp(body_big))
    res_big = news_fetch.fetch_feed(FEED_ENTRY, DAY, client=client_big, sleep=clock.sleep, clock=clock, now=NOW)
    assert res_big.state == "failed"


@pytest.mark.parametrize("status", [301, 308])
def test_a_redirect_is_moved_records_the_target_host_and_path_and_is_not_followed(tmp_path, monkeypatch, status):
    approve_rows(tmp_path, monkeypatch, ["news-feeds"])
    clock = FakeClock()
    client, reqs = counted_client(
        lambda req: httpx.Response(status, headers={"Location": "https://new.coindesk.com/rss/v2?feed=rss#frag"})
    )
    res = news_fetch.fetch_feed(FEED_ENTRY, DAY, client=client, sleep=clock.sleep, clock=clock, now=NOW)
    assert res.state == "moved"
    assert res.moved_to == "new.coindesk.com/rss/v2?feed=rss"
    assert len(reqs) == 1


@pytest.mark.parametrize("status", [404, 410])
def test_404_and_410_are_gone(tmp_path, monkeypatch, status):
    approve_rows(tmp_path, monkeypatch, ["news-feeds"])
    clock = FakeClock()
    client, _ = counted_client(lambda req: httpx.Response(status))
    res = news_fetch.fetch_feed(FEED_ENTRY, DAY, client=client, sleep=clock.sleep, clock=clock, now=NOW)
    assert res.state == "gone"


def test_5xx_is_a_failure_not_a_halt(tmp_path, monkeypatch):
    approve_rows(tmp_path, monkeypatch, ["news-feeds"])
    clock = FakeClock()
    client, _ = counted_client(lambda req: httpx.Response(503))
    res = news_fetch.fetch_feed(FEED_ENTRY, DAY, client=client, sleep=clock.sleep, clock=clock, now=NOW)
    assert res.state == "failed"
    halted, _ = source_halt.is_halted(news_fetch.entry_marker_name("coindesk"), NOW)
    assert halted is False


@pytest.mark.parametrize("status", [403, 418, 429])
def test_403_418_429_write_a_per_feed_marker_and_the_next_feed_is_still_fetched(tmp_path, monkeypatch, status):
    approve_rows(tmp_path, monkeypatch, ["news-feeds"])
    clock = FakeClock()
    client1, _ = counted_client(lambda req: httpx.Response(status))
    r1 = news_fetch.fetch_feed(FEED_ENTRY, DAY, client=client1, sleep=clock.sleep, clock=clock, now=NOW)
    assert r1.state == "blocked"
    halted, _ = source_halt.is_halted(news_fetch.entry_marker_name("coindesk"), NOW)
    assert halted is True

    other = {**FEED_ENTRY, "id": "theblock", "url": "https://www.theblock.co/rss.xml", "terms_host": "www.theblock.co"}
    client2, reqs2 = counted_client(lambda req: _xml_resp(_fx_bytes("rss_basic.xml")))
    r2 = news_fetch.fetch_feed(other, DAY, client=client2, sleep=clock.sleep, clock=clock, now=NOW)
    assert r2.state == "reached"
    assert len(reqs2) == 1


def test_a_feed_with_a_live_marker_is_not_reached_and_makes_no_request(tmp_path, monkeypatch):
    approve_rows(tmp_path, monkeypatch, ["news-feeds"])
    clock = FakeClock()
    source_halt.halt(news_fetch.entry_marker_name("coindesk"), NOW, reason="http_429")
    client, reqs = counted_client(lambda req: _xml_resp(_fx_bytes("rss_basic.xml")))
    res = news_fetch.fetch_feed(FEED_ENTRY, DAY, client=client, sleep=clock.sleep, clock=clock, now=NOW)
    assert res.state == "blocked"
    assert len(reqs) == 0


def test_the_shared_row_is_not_halted_by_one_feeds_429(tmp_path, monkeypatch):
    approve_rows(tmp_path, monkeypatch, ["news-feeds"])
    clock = FakeClock()
    client, _ = counted_client(lambda req: httpx.Response(429))
    news_fetch.fetch_feed(FEED_ENTRY, DAY, client=client, sleep=clock.sleep, clock=clock, now=NOW)
    assert budget.snapshot(clock=clock)["news_feeds"].halted_until is None


def test_feed_reached_means_the_oldest_item_is_older_than_the_day_start_else_shallow(tmp_path, monkeypatch):
    approve_rows(tmp_path, monkeypatch, ["news-feeds"])
    clock = FakeClock()
    shallow_xml = (
        b'<rss version="2.0"><channel><item>'
        b'<title>Only today</title><link>https://e.org/1</link>'
        b'<pubDate>Mon, 14 Dec 2026 14:00:00 GMT</pubDate>'
        b'</item></channel></rss>'
    )
    client, reqs = counted_client(lambda req: _xml_resp(shallow_xml))
    res = news_fetch.fetch_feed(FEED_ENTRY, DAY, client=client, sleep=clock.sleep, clock=clock, now=NOW)
    assert res.state == "shallow"
    assert res.items == ()
    assert len(reqs) == 2          # page 2 tried once; the site ignored `paged`, so no older items exist


def _item(title: str, pub: str) -> bytes:
    return (f"<item><title>{title}</title><link>https://e.org/{title}</link><pubDate>{pub}</pubDate></item>"
            ).encode()


def test_a_shallow_feed_reads_wordpress_pages_until_it_reaches_the_day_start(tmp_path, monkeypatch):
    """PC night 23-12-26: busy sites list fewer items than they publish a day; `?paged=N` reaches the day start."""
    approve_rows(tmp_path, monkeypatch, ["news-feeds"])
    clock = FakeClock()
    pages = {
        None: _item("a", "Mon, 14 Dec 2026 20:00:00 GMT") + _item("b", "Mon, 14 Dec 2026 12:00:00 GMT"),
        "2": _item("b", "Mon, 14 Dec 2026 12:00:00 GMT") + _item("c", "Mon, 14 Dec 2026 06:00:00 GMT"),
        "3": _item("d", "Mon, 14 Dec 2026 01:00:00 GMT") + _item("e", "Sun, 13 Dec 2026 22:00:00 GMT"),
    }

    def handler(req):
        body = pages[req.url.params.get("paged")]
        return _xml_resp(b'<rss version="2.0"><channel>' + body + b"</channel></rss>")

    client, reqs = counted_client(handler)
    res = news_fetch.fetch_feed(FEED_ENTRY, DAY, client=client, sleep=clock.sleep, clock=clock, now=NOW)
    assert res.state == "reached"
    assert sorted(it.title for it in res.items) == ["a", "b", "c", "d"]      # b once; e is the day before
    assert [r.url.params.get("paged") for r in reqs] == [None, "2", "3"]


def test_latest_json_url_and_page_parameter(tmp_path, monkeypatch):
    approve_rows(tmp_path, monkeypatch, ["discourse-forums"])
    clock = FakeClock()
    pages = [_fx_bytes("discourse_latest.json"), _fx_bytes("discourse_page2.json")]
    idx = [0]

    def _handler(req: httpx.Request) -> httpx.Response:
        b = pages[idx[0]]
        idx[0] += 1
        return httpx.Response(200, content=b, headers={"Content-Type": "application/json"})

    client, reqs = counted_client(_handler)
    res = news_fetch.fetch_forum(FORUM_ENTRY, DAY, client=client, sleep=clock.sleep, clock=clock, now=NOW)
    assert res.state == "reached"
    assert [str(r.url) for r in reqs] == [
        "https://ethresear.ch/latest.json",
        "https://ethresear.ch/latest.json?page=1",
    ]


def test_reached_when_a_non_pinned_topic_was_bumped_before_the_day_start(tmp_path, monkeypatch):
    approve_rows(tmp_path, monkeypatch, ["discourse-forums"])
    clock = FakeClock()
    # Pinned old topic does NOT count as reached
    p0 = {
        "topic_list": {
            "topics": [
                {
                    "id": 1,
                    "title": "Pinned old",
                    "created_at": "2024-01-01T00:00:00Z",
                    "bumped_at": "2024-01-01T00:00:00Z",
                    "pinned": True,
                    "posters": [{"user_id": 1}],
                },
                {
                    "id": 2,
                    "title": "$ETH day topic",
                    "created_at": "2026-12-14T10:00:00Z",
                    "bumped_at": "2026-12-14T11:00:00Z",
                    "pinned": False,
                    "posters": [{"user_id": 2}],
                },
            ]
        }
    }
    p1 = {
        "topic_list": {
            "topics": [
                {
                    "id": 3,
                    "title": "Non-pinned old",
                    "created_at": "2026-12-12T10:00:00Z",
                    "bumped_at": "2026-12-13T23:00:00Z",
                    "pinned": False,
                    "posters": [{"user_id": 3}],
                }
            ]
        }
    }
    pages = [p0, p1]
    idx = [0]

    def _handler(req: httpx.Request) -> httpx.Response:
        obj = pages[idx[0]]
        idx[0] += 1
        return httpx.Response(200, json=obj)

    client, reqs = counted_client(_handler)
    res = news_fetch.fetch_forum(FORUM_ENTRY, DAY, client=client, sleep=clock.sleep, clock=clock, now=NOW)
    assert res.state == "reached"
    assert len(reqs) == 2
    assert [t.id for t in res.topics] == [2]


def test_page_cap_leaves_the_forum_not_reached(tmp_path, monkeypatch):
    approve_rows(tmp_path, monkeypatch, ["discourse-forums"])
    clock = FakeClock()
    client, reqs = counted_client(lambda req: httpx.Response(200, content=_fx_bytes("discourse_latest.json")))
    res = news_fetch.fetch_forum(FORUM_ENTRY, DAY, client=client, sleep=clock.sleep, clock=clock, now=NOW, page_cap=2)
    assert res.state == "not-reached"
    assert len(reqs) == 2
    assert res.topics == ()


def test_a_forum_page_2_failure_is_not_reached_and_contributes_no_topic(tmp_path, monkeypatch):
    approve_rows(tmp_path, monkeypatch, ["discourse-forums"])
    clock = FakeClock()
    calls = [0]

    def _handler(req: httpx.Request) -> httpx.Response:
        calls[0] += 1
        if calls[0] == 1:
            return httpx.Response(200, content=_fx_bytes("discourse_latest.json"))
        return httpx.Response(503)

    client, _ = counted_client(_handler)
    res = news_fetch.fetch_forum(FORUM_ENTRY, DAY, client=client, sleep=clock.sleep, clock=clock, now=NOW)
    assert res.state in {"not-reached", "failed"}
    assert res.topics == ()


def test_a_403_forum_is_failed_and_halts_neither_the_shared_row_nor_the_next_forum(tmp_path, monkeypatch):
    approve_rows(tmp_path, monkeypatch, ["discourse-forums"])
    clock = FakeClock()
    c1, _ = counted_client(lambda req: httpx.Response(403))
    r1 = news_fetch.fetch_forum(FORUM_ENTRY, DAY, client=c1, sleep=clock.sleep, clock=clock, now=NOW)
    assert r1.state == "blocked"
    assert budget.snapshot(clock=clock)["discourse"].halted_until is None

    other = {**FORUM_ENTRY, "id": "aave-gov", "url": "https://governance.aave.com", "terms_host": "governance.aave.com"}
    c2, reqs2 = counted_client(lambda req: httpx.Response(200, content=_fx_bytes("discourse_page2.json")))
    r2 = news_fetch.fetch_forum(other, DAY, client=c2, sleep=clock.sleep, clock=clock, now=NOW)
    assert r2.state == "reached"
    assert len(reqs2) == 1


def test_hn_params_are_tags_story_hitsPerPage_1000_page_0_and_half_open_numeric_filters(tmp_path, monkeypatch):
    p = news_fetch.hn_params(DAY_START, DAY_MID)
    assert p["tags"] == "story"
    assert p["hitsPerPage"] == 1000
    assert p["page"] == 0
    assert p["numericFilters"] == f"created_at_i>={DAY_START},created_at_i<{DAY_MID}"


def test_the_closed_day_is_read_as_two_12_hour_windows_first(tmp_path, monkeypatch):
    approve_rows(tmp_path, monkeypatch, ["hn-algolia"])
    clock = FakeClock()
    client, reqs = counted_client(lambda req: httpx.Response(200, json={"nbHits": 0, "hits": []}))
    res = news_fetch.fetch_hn(DAY, client=client, sleep=clock.sleep, clock=clock, now=NOW)
    assert res.state == "reached"
    assert len(reqs) == 2
    q0 = parse_qs(urlsplit(str(reqs[0].url)).query)
    q1 = parse_qs(urlsplit(str(reqs[1].url)).query)
    assert q0["numericFilters"] == [f"created_at_i>={DAY_START},created_at_i<{DAY_MID}"]
    assert q1["numericFilters"] == [f"created_at_i>={DAY_MID},created_at_i<{DAY_END}"]


def test_a_1213_hit_day_is_accepted_through_two_windows_384_and_829(tmp_path, monkeypatch):
    approve_rows(tmp_path, monkeypatch, ["hn-algolia"])
    clock = FakeClock()

    def _mk_hits(n: int, base_ts: int, prefix: str) -> list[dict]:
        return [
            {"objectID": f"{prefix}{i}", "created_at_i": base_ts + i, "author": f"u{i}", "title": f"story {i}"}
            for i in range(n)
        ]

    payloads = [
        {"nbHits": 384, "hits": _mk_hits(384, DAY_START + 10, "a")},
        {"nbHits": 829, "hits": _mk_hits(829, DAY_MID + 10, "b")},
    ]
    idx = [0]

    def _handler(req: httpx.Request) -> httpx.Response:
        obj = payloads[idx[0]]
        idx[0] += 1
        return httpx.Response(200, json=obj)

    client, _ = counted_client(_handler)
    res = news_fetch.fetch_hn(DAY, client=client, sleep=clock.sleep, clock=clock, now=NOW)
    assert res.state == "reached"
    assert len(res.hits) == 1213
    assert res.windows_used == 2


def test_a_window_with_nbhits_over_1000_is_bisected_until_every_window_has_hits_equal_nbhits(tmp_path, monkeypatch):
    approve_rows(tmp_path, monkeypatch, ["hn-algolia"])
    clock = FakeClock()

    def _handler(req: httpx.Request) -> httpx.Response:
        nf = parse_qs(urlsplit(str(req.url)).query)["numericFilters"][0]
        parts = nf.split(",")
        a = int(parts[0].split(">=")[1])
        b = int(parts[1].split("<")[1])
        if a == DAY_START and b == DAY_MID:
            return httpx.Response(200, json={"nbHits": 1100, "hits": []})
        return httpx.Response(
            200,
            json={"nbHits": 1, "hits": [{"objectID": f"id_{a}", "created_at_i": a + 5, "author": "alice", "title": "$BTC"}]},
        )

    client, reqs = counted_client(_handler)
    res = news_fetch.fetch_hn(DAY, client=client, sleep=clock.sleep, clock=clock, now=NOW)
    assert res.state == "reached"
    assert len(reqs) == 4  # initial 12h (overflow) -> 2x6h + second 12h
    assert len(res.hits) == 3


def test_a_window_with_hits_short_of_nbhits_is_bisected_and_over_8_windows_is_not_reached_with_no_item(tmp_path, monkeypatch):
    approve_rows(tmp_path, monkeypatch, ["hn-algolia"])
    clock = FakeClock()
    # Always report nbHits > len(hits) -> forces bisection past HN_WINDOW_CAP = 8
    client, reqs = counted_client(lambda req: httpx.Response(200, json={"nbHits": 500, "hits": []}))
    res = news_fetch.fetch_hn(DAY, client=client, sleep=clock.sleep, clock=clock, now=NOW)
    assert res.state == "not-reached"
    assert res.hits == ()
    assert len(reqs) == news_fetch.HN_WINDOW_CAP


def test_every_hit_lies_inside_its_window_else_failure(tmp_path, monkeypatch):
    approve_rows(tmp_path, monkeypatch, ["hn-algolia"])
    clock = FakeClock()
    bad = {"nbHits": 1, "hits": [{"objectID": "1", "created_at_i": DAY_START - 10, "author": "alice", "title": "OOB"}]}
    client, _ = counted_client(lambda req: httpx.Response(200, json=bad))
    res = news_fetch.fetch_hn(DAY, client=client, sleep=clock.sleep, clock=clock, now=NOW)
    assert res.state == "failed"
    assert res.hits == ()


def test_hits_are_deduplicated_by_objectID_across_windows(tmp_path, monkeypatch):
    approve_rows(tmp_path, monkeypatch, ["hn-algolia"])
    clock = FakeClock()
    calls = [0]

    def _handler(req: httpx.Request) -> httpx.Response:
        calls[0] += 1
        ts = DAY_START + 10 if calls[0] == 1 else DAY_MID + 10
        return httpx.Response(
            200,
            json={"nbHits": 1, "hits": [{"objectID": "dup1", "created_at_i": ts, "author": "alice", "title": "$BTC"}]},
        )

    client, _ = counted_client(_handler)
    res = news_fetch.fetch_hn(DAY, client=client, sleep=clock.sleep, clock=clock, now=NOW)
    assert res.state == "reached"
    assert len(res.hits) == 1


def test_a_window_that_fails_midway_returns_no_items(tmp_path, monkeypatch):
    approve_rows(tmp_path, monkeypatch, ["hn-algolia"])
    clock = FakeClock()
    calls = [0]

    def _handler(req: httpx.Request) -> httpx.Response:
        calls[0] += 1
        if calls[0] == 1:
            return httpx.Response(
                200,
                json={"nbHits": 1, "hits": [{"objectID": "1", "created_at_i": DAY_START + 10, "author": "a", "title": "$BTC"}]},
            )
        return httpx.Response(503)

    client, _ = counted_client(_handler)
    res = news_fetch.fetch_hn(DAY, client=client, sleep=clock.sleep, clock=clock, now=NOW)
    assert res.state == "failed"
    assert res.hits == ()


def test_429_halts_hn_algolia_until_utc_midnight_and_marker_nf_hn_but_the_feeds_still_run(tmp_path, monkeypatch):
    approve_rows(tmp_path, monkeypatch, ["hn-algolia", "news-feeds"])
    clock = FakeClock()
    c_hn, _ = counted_client(lambda req: httpx.Response(429))
    r_hn = news_fetch.fetch_hn(DAY, client=c_hn, sleep=clock.sleep, clock=clock, now=NOW)
    assert r_hn.state == "not-reached"
    assert source_halt.is_halted("nf_hn", NOW)[0] is True
    assert budget.snapshot(clock=clock)["hn_algolia"].halted_until is not None

    c_feed, reqs_f = counted_client(lambda req: _xml_resp(_fx_bytes("rss_basic.xml")))
    r_feed = news_fetch.fetch_feed(FEED_ENTRY, DAY, client=c_feed, sleep=clock.sleep, clock=clock, now=NOW)
    assert r_feed.state == "reached"
    assert len(reqs_f) == 1


def test_p11_probe_window_parameters_equal_the_collector_parameters():
    repo_root = Path(__file__).resolve().parents[4]
    probe_path = (
        repo_root
        / "process"
        / "features"
        / "narrative-mindshare"
        / "active"
        / "narrative-zero-cost-pipeline_08-12-26"
        / "p11_news_probe.py"
    )
    spec = importlib.util.spec_from_file_location("p11_probe_check", probe_path)
    assert spec and spec.loader
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    p_probe = mod.hn_window_params(DAY_START, DAY_MID)
    p_coll = news_fetch.hn_params(DAY_START, DAY_MID)
    assert p_probe["tags"] == p_coll["tags"]
    assert p_probe["hitsPerPage"] == p_coll["hitsPerPage"]
    assert p_probe["page"] == p_coll["page"]
    assert p_probe["numericFilters"] == p_coll["numericFilters"]


def test_every_request_uses_the_pacer_of_its_own_key(tmp_path, monkeypatch):
    approve_rows(tmp_path, monkeypatch, ["news-feeds", "discourse-forums", "hn-algolia"])
    clock = FakeClock()
    c_f, _ = counted_client(lambda req: _xml_resp(_fx_bytes("rss_basic.xml")))
    c_d, _ = counted_client(lambda req: httpx.Response(200, content=_fx_bytes("discourse_page2.json")))
    c_h, _ = counted_client(lambda req: httpx.Response(200, json={"nbHits": 0, "hits": []}))
    news_fetch.fetch_feed(FEED_ENTRY, DAY, client=c_f, sleep=clock.sleep, clock=clock, now=NOW)
    news_fetch.fetch_forum(FORUM_ENTRY, DAY, client=c_d, sleep=clock.sleep, clock=clock, now=NOW)
    news_fetch.fetch_hn(DAY, client=c_h, sleep=clock.sleep, clock=clock, now=NOW)
    assert budget.usage("news_feeds", clock=clock)["windows"][0]["used"] == 1
    assert budget.usage("discourse", clock=clock)["windows"][0]["used"] == 1
    assert budget.usage("hn_algolia", clock=clock)["windows"][0]["used"] == 2


def test_pending_rows_make_no_request(tmp_path, monkeypatch):
    clock = FakeClock()
    c1, r1 = counted_client(lambda req: _xml_resp(_fx_bytes("rss_basic.xml")))
    c2, r2 = counted_client(lambda req: httpx.Response(200, content=_fx_bytes("discourse_page2.json")))
    c3, r3 = counted_client(lambda req: httpx.Response(200, json={"nbHits": 0, "hits": []}))
    with pytest.raises(SourceStopped):
        news_fetch.fetch_feed(FEED_ENTRY, DAY, client=c1, sleep=clock.sleep, clock=clock, now=NOW)
    with pytest.raises(SourceStopped):
        news_fetch.fetch_forum(FORUM_ENTRY, DAY, client=c2, sleep=clock.sleep, clock=clock, now=NOW)
    with pytest.raises(SourceStopped):
        news_fetch.fetch_hn(DAY, client=c3, sleep=clock.sleep, clock=clock, now=NOW)
    assert r1 == [] and r2 == [] and r3 == []


def test_user_agent_is_the_honest_one(tmp_path, monkeypatch):
    approve_rows(tmp_path, monkeypatch, ["news-feeds"])
    clock = FakeClock()
    c, reqs = counted_client(lambda req: _xml_resp(_fx_bytes("rss_basic.xml")))
    news_fetch.fetch_feed(FEED_ENTRY, DAY, client=c, sleep=clock.sleep, clock=clock, now=NOW)
    assert reqs[0].headers["user-agent"] == news_fetch.USER_AGENT
    assert "my-site-news-feeds" in news_fetch.USER_AGENT


def test_deadline_stops_before_the_next_request(tmp_path, monkeypatch):
    approve_rows(tmp_path, monkeypatch, ["news-feeds"])
    clock = FakeClock()
    c, reqs = counted_client(lambda req: _xml_resp(_fx_bytes("rss_basic.xml")))
    with pytest.raises(SourceStopped) as exc:
        news_fetch.fetch_feed(FEED_ENTRY, DAY, client=c, sleep=clock.sleep, clock=clock, now=NOW, deadline=5.0, monotonic=lambda: 6.0)
    assert exc.value.reason == "budget"
    assert len(reqs) == 0


def test_subdomain_terms_host_matches_for_coindesk_and_substack(tmp_path, monkeypatch):
    from api.data.attention import llm_onboarding_overlay as ov
    approve_rows(tmp_path, monkeypatch, ["news-feeds"])
    clock = FakeClock()
    for eid, url, th in (
        ("news-coindesk", "https://www.coindesk.com/arc/outboundfeeds/rss/", "coindesk.com"),
        ("nl-example", "https://example.substack.com/feed", "substack.com"),
    ):
        entry = {
            "id": eid,
            "label": eid,
            "kind": "rss",
            "niche": "crypto news",
            "url": url,
            "terms_host": th,
            "origin": "independent",
            "proposal_id": "nf-1",
            "decided_at": "2026-12-15T00:00:00+00:00",
        }
        # Must agree with ov.validate (include 2 rss canaries to satisfy overlay canary-count rule)
        assert news_fetch._entry_host_ok(entry, url) is True
        can_base = {
            "label": "Canary", "kind": "rss", "niche": "crypto news",
            "terms_host": "canary.invalid", "origin": "independent",
            "proposal_id": "nf-1", "decided_at": "2026-12-15T00:00:00+00:00", "canary": True,
        }
        ov.validate(ov.NEWS_SOURCES, {
            "schema": ov.SCHEMAS[ov.NEWS_SOURCES],
            "entries": {
                "c1": {**can_base, "url": "https://canary.invalid/1.xml"},
                "c2": {**can_base, "url": "https://canary.invalid/2.xml"},
                eid: {k: v for k, v in entry.items() if k != "id"},
            },
        })
        c, reqs = counted_client(lambda req: _xml_resp(_fx_bytes("rss_basic.xml")))
        res = news_fetch.fetch_feed(entry, DAY, client=c, sleep=clock.sleep, clock=clock, now=NOW)
        assert res.state == "reached"
        assert len(reqs) == 1


def test_all_committed_news_and_forum_seed_entries_pass_host_check_and_make_a_request(tmp_path, monkeypatch):
    approve_rows(tmp_path, monkeypatch, ["news-feeds", "discourse-forums"])
    seeds_dir = Path(__file__).resolve().parents[3] / "data" / "attention" / "list_seeds"
    feeds_doc = json.loads((seeds_dir / "news_feeds.seed.json").read_text(encoding="utf-8"))
    forums_doc = json.loads((seeds_dir / "discourse_forums.seed.json").read_text(encoding="utf-8"))
    clock = FakeClock()

    rss_bytes = _fx_bytes("rss_basic.xml")
    for eid, meta in feeds_doc["entries"].items():
        entry = {**meta, "id": eid}
        c, reqs = counted_client(lambda req: _xml_resp(rss_bytes))
        res = news_fetch.fetch_feed(entry, DAY, client=c, sleep=clock.sleep, clock=clock, now=NOW)
        assert res.state == "reached", eid
        assert len(reqs) == 1, eid

    disc_bytes = _fx_bytes("discourse_page2.json")
    for eid, meta in forums_doc["entries"].items():
        entry = {**meta, "id": eid}
        c, reqs = counted_client(lambda req: httpx.Response(200, content=disc_bytes))
        res = news_fetch.fetch_forum(entry, DAY, client=c, sleep=clock.sleep, clock=clock, now=NOW)
        assert res.state == "reached", eid
        assert len(reqs) == 1, eid


def test_forum_and_hn_oversized_streams_are_refused(tmp_path, monkeypatch):
    approve_rows(tmp_path, monkeypatch, ["discourse-forums", "hn-algolia"])
    clock = FakeClock()
    chunk = b"x" * 65_536

    class _Huge(httpx.SyncByteStream):
        def __init__(self, reads: list[int]) -> None:
            self.reads = reads

        def __iter__(self):
            for _ in range(50):
                self.reads[0] += len(chunk)
                yield chunk

    reads_f = [0]
    c_f, _ = counted_client(lambda req: httpx.Response(200, stream=_Huge(reads_f)))
    res_f = news_fetch.fetch_forum(FORUM_ENTRY, DAY, client=c_f, sleep=clock.sleep, clock=clock, now=NOW, max_bytes=100_000)
    assert res_f.state == "failed"
    assert reads_f[0] <= 100_000 + len(chunk)

    reads_h = [0]
    c_h, _ = counted_client(lambda req: httpx.Response(200, stream=_Huge(reads_h)))
    res_h = news_fetch.fetch_hn(DAY, client=c_h, sleep=clock.sleep, clock=clock, now=NOW, max_bytes=100_000)
    assert res_h.state == "failed"
    assert reads_h[0] <= 100_000 + len(chunk)
