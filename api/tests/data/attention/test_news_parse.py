"""WP2 Step 21: Pure RSS/Atom, Discourse, and Hacker News parser tests (P1-10)."""
from __future__ import annotations

import ast
import json
from datetime import datetime, timezone
from pathlib import Path

import pytest

from api.data.attention import news_parse
from api.tests.network_guard import deny_network

FIXTURES = Path(__file__).resolve().parent / "fixtures" / "p1b"


@pytest.fixture(autouse=True)
def _no_network(monkeypatch):
    deny_network(monkeypatch)


def _fx_bytes(name: str) -> bytes:
    return (FIXTURES / name).read_bytes()


def test_rss_items_have_time_title_summary_and_link():
    res = news_parse.parse_feed(_fx_bytes("rss_basic.xml"))
    assert res is not None
    assert len(res.items) == 2
    it = res.items[0]
    assert it.time == datetime(2026, 12, 14, 14, 0, 0, tzinfo=timezone.utc)
    assert "Bitcoin BTC" in it.title
    assert "$BTC" in it.summary
    assert it.link == "https://sentinel.invalid/SENTINEL-URL/1"


def test_atom_entries_parse_with_the_namespaced_root():
    res = news_parse.parse_feed(_fx_bytes("atom_basic.xml"))
    assert res is not None
    assert len(res.items) == 2
    assert res.items[0].link == "https://sentinel.invalid/SENTINEL-URL/atom1"
    assert res.items[0].time == datetime(2026, 12, 14, 16, 30, 0, tzinfo=timezone.utc)
    # RDF / RSS 1.0 is refused
    rdf = b'<?xml version="1.0"?><rdf:RDF xmlns:rdf="http://www.w3.org/1999/02/22-rdf-syntax-ns#"></rdf:RDF>'
    assert news_parse.parse_feed(rdf) is None


def test_doctype_in_the_prolog_is_refused_before_any_parse(monkeypatch):
    called = False

    def _boom(*args, **kwargs):
        nonlocal called
        called = True
        raise AssertionError("expat should not be called")

    monkeypatch.setattr(news_parse.expat, "ParserCreate", _boom)
    assert news_parse.parse_feed(_fx_bytes("rss_doctype.xml")) is None
    assert not called


def test_doctype_after_a_comment_is_refused(monkeypatch):
    called = False

    def _boom(*args, **kwargs):
        nonlocal called
        called = True
        raise AssertionError("expat should not be called")

    monkeypatch.setattr(news_parse.expat, "ParserCreate", _boom)
    body = b'<?xml version="1.0"?><!-- benign comment --><!DOCTYPE rss [<!ENTITY a "b">]><rss><channel/></rss>'
    assert news_parse.parse_feed(body) is None
    assert not called


def test_doctype_inside_cdata_is_accepted():
    body = (
        b'<?xml version="1.0" encoding="UTF-8"?>'
        b'<rss version="2.0"><channel><item>'
        b'<title>CDATA test</title>'
        b'<link>https://example.org/1</link>'
        b'<pubDate>Mon, 14 Dec 2026 12:00:00 GMT</pubDate>'
        b'<description><![CDATA[Example <!DOCTYPE html> inside text]]></description>'
        b'</item></channel></rss>'
    )
    res = news_parse.parse_feed(body)
    assert res is not None
    assert len(res.items) == 1


def test_lowercase_doctype_is_a_failure():
    body = b'<?xml version="1.0"?><!doctype rss><rss><channel/></rss>'
    assert news_parse.parse_feed(body) is None


def test_the_expat_handler_refuses_any_doctype_or_entity_declaration():
    # Pad comment > 4 KB so the prolog scan stops before DOCTYPE and expat handler catches it
    pad = b"<!-- " + b"a" * 5000 + b" -->"
    body = b'<?xml version="1.0"?>' + pad + b'<!DOCTYPE rss [<!ENTITY x "y">]><rss><channel/></rss>'
    assert news_parse.parse_feed(body) is None


def test_utf16_bom_body_and_nul_byte_are_refused():
    assert news_parse.parse_feed(b"\xff\xfe<\x00r\x00s\x00s\x00>") is None
    assert news_parse.parse_feed(b"\xfe\xff\x00<\x00r\x00s\x00s\x00>") is None
    assert news_parse.parse_feed(b"<rss>\x00</rss>") is None
    assert news_parse.parse_feed(b'<?xml version="1.0" encoding="UTF-16"?><rss><channel/></rss>') is None
    assert news_parse.parse_feed(b'\xef\xbb\xbf<?xml version="1.0" encoding="UTF-16"?><rss><channel/></rss>') is None


def test_body_over_the_cap_is_refused():
    assert news_parse.FEED_MAX_BYTES == 4_000_000
    body = b"<rss><channel/></rss>"
    assert news_parse.parse_feed(body, max_bytes=10) is None


def test_5001_items_and_nesting_deeper_than_30_are_refused():
    item = (
        b"<item><title>T</title><link>https://e.org/1</link>"
        b"<pubDate>Mon, 14 Dec 2026 12:00:00 GMT</pubDate></item>"
    )
    too_many = b"<rss><channel>" + item * 5001 + b"</channel></rss>"
    assert news_parse.parse_feed(too_many) is None

    deep = b"<rss>" + b"<a>" * 31 + b"</a>" * 31 + b"</rss>"
    assert news_parse.parse_feed(deep) is None


def test_wrong_root_is_a_shape_failure_not_an_empty_feed():
    assert news_parse.parse_feed(b"<catalog><item/></catalog>") is None


def test_html_body_is_a_failure():
    assert news_parse.parse_feed(_fx_bytes("rss_html_200.html")) is None


def test_item_without_a_date_is_skipped_and_counted():
    body = (
        b'<rss version="2.0"><channel>'
        b'<item><title>No date</title><link>https://e.org/0</link></item>'
        b'<item><title>With date</title><link>https://e.org/1</link>'
        b'<pubDate>Mon, 14 Dec 2026 12:00:00 GMT</pubDate></item>'
        b'</channel></rss>'
    )
    res = news_parse.parse_feed(body)
    assert res is not None
    assert len(res.items) == 1
    assert res.skipped_no_date == 1


def test_a_future_item_time_is_clamped_to_now():
    now = datetime(2026, 12, 15, 0, 30, 0, tzinfo=timezone.utc)
    body = (
        b'<rss version="2.0"><channel><item>'
        b'<title>Future</title><link>https://e.org/f</link>'
        b'<pubDate>Wed, 16 Dec 2026 12:00:00 GMT</pubDate>'
        b'</item></channel></rss>'
    )
    res = news_parse.parse_feed(body, now=now)
    assert res is not None
    assert res.items[0].time == now


def test_summary_tags_are_stripped_and_capped_at_1000_chars():
    long_html = "<p>" + ("<b>word</b> " * 400) + "</p>"
    body = (
        '<?xml version="1.0" encoding="UTF-8"?>'
        '<rss version="2.0"><channel><item>'
        '<title>Long</title><link>https://e.org/l</link>'
        '<pubDate>Mon, 14 Dec 2026 12:00:00 GMT</pubDate>'
        f'<description><![CDATA[{long_html}]]></description>'
        '</item></channel></rss>'
    ).encode("utf-8")
    res = news_parse.parse_feed(body)
    assert res is not None
    s = res.items[0].summary
    assert "<p>" not in s and "<b>" not in s
    assert len(s) <= 1000


def test_oldest_and_newest_item_times_are_reported():
    res = news_parse.parse_feed(_fx_bytes("rss_basic.xml"))
    assert res is not None
    assert res.oldest_time == datetime(2026, 12, 13, 20, 0, 0, tzinfo=timezone.utc)
    assert res.newest_time == datetime(2026, 12, 14, 14, 0, 0, tzinfo=timezone.utc)


def test_latest_json_gives_topics_with_created_at_bumped_at_pinned_and_the_original_poster_user_id():
    obj = json.loads(_fx_bytes("discourse_latest.json"))
    res = news_parse.parse_discourse(obj, "ethresear")
    assert res is not None
    assert len(res.topics) == 2
    t0 = res.topics[0]
    assert t0.created_at == datetime(2026, 12, 14, 15, 0, 0, tzinfo=timezone.utc)
    assert t0.bumped_at == datetime(2026, 12, 14, 16, 0, 0, tzinfo=timezone.utc)
    assert t0.pinned is False
    assert t0.voice_ref == "d:ethresear:42"


def test_original_poster_is_posters_0_and_a_topic_without_one_has_no_voice():
    obj = {
        "topic_list": {
            "topics": [
                {
                    "id": 1,
                    "title": "Has two posters",
                    "created_at": "2026-12-14T10:00:00Z",
                    "bumped_at": "2026-12-14T11:00:00Z",
                    "pinned": False,
                    "posters": [{"user_id": 7}, {"user_id": 99}],
                },
                {
                    "id": 2,
                    "title": "No posters",
                    "created_at": "2026-12-14T10:00:00Z",
                    "bumped_at": "2026-12-14T11:00:00Z",
                    "pinned": False,
                    "posters": [],
                },
            ]
        }
    }
    res = news_parse.parse_discourse(obj, "aave-gov")
    assert res is not None
    assert res.topics[0].voice_ref == "d:aave-gov:7"
    assert res.topics[1].voice_ref is None


def test_pinned_topics_are_flagged():
    obj = {
        "topic_list": {
            "topics": [
                {
                    "id": 3,
                    "title": "Welcome",
                    "created_at": "2024-01-01T00:00:00Z",
                    "bumped_at": "2026-12-14T12:00:00Z",
                    "pinned": True,
                    "posters": [{"user_id": 1}],
                }
            ]
        }
    }
    res = news_parse.parse_discourse(obj, "uni")
    assert res is not None
    assert res.topics[0].pinned is True


def test_wrong_shape_is_a_failure():
    assert news_parse.parse_discourse({}, "uni") is None
    assert news_parse.parse_discourse({"topic_list": {"topics": "not-a-list"}}, "uni") is None
    assert news_parse.parse_hn({}) is None
    assert news_parse.parse_hn({"nbHits": "bad", "hits": []}) is None


def test_hits_give_title_story_text_author_time_and_nbhits():
    obj = json.loads(_fx_bytes("hn_window_a.json"))
    res = news_parse.parse_hn(obj)
    assert res is not None
    assert res.nb_hits == 1
    assert len(res.hits) == 1
    h = res.hits[0]
    assert h.object_id == "9001"
    assert h.voice_ref == "hn:sentinel-author"
    assert h.created_at == datetime.fromtimestamp(1797228000, tz=timezone.utc)
    assert "Bitcoin BTC" in h.title


def test_story_text_is_returned_for_matching_and_capped_at_2000_chars():
    obj = {
        "nbHits": 1,
        "hits": [
            {
                "objectID": "10",
                "created_at_i": 1797228000,
                "author": "Alice",
                "title": "Ask HN: $BTC",
                "story_text": "<p>" + ("x" * 3000) + "</p>",
                "url": None,
            }
        ],
    }
    res = news_parse.parse_hn(obj)
    assert res is not None
    assert len(res.hits[0].story_text) == 2000
    assert "<p>" not in res.hits[0].story_text


def test_hit_without_a_title_and_a_deleted_or_empty_author_are_skipped():
    obj = {
        "nbHits": 4,
        "hits": [
            {"objectID": "1", "created_at_i": 1797228000, "author": "alice", "title": ""},
            {"objectID": "2", "created_at_i": 1797228000, "author": "[deleted]", "title": "T"},
            {"objectID": "3", "created_at_i": 1797228000, "author": "", "title": "T"},
            {"objectID": "4", "created_at_i": 1797228000, "author": "Bob", "title": "Valid"},
        ],
    }
    res = news_parse.parse_hn(obj)
    assert res is not None
    assert [h.object_id for h in res.hits] == ["4"]
    assert res.hits[0].voice_ref == "hn:bob"


def test_item_repr_hides_text_link_and_voice_ref():
    fi = news_parse.FeedItem(
        time=datetime(2026, 12, 14, 12, 0, tzinfo=timezone.utc),
        title="SECRET-TITLE",
        summary="SECRET-SUMMARY",
        link="https://secret.invalid/SECRET-LINK",
    )
    ft = news_parse.ForumTopic(
        id=1,
        created_at=datetime(2026, 12, 14, 12, 0, tzinfo=timezone.utc),
        bumped_at=datetime(2026, 12, 14, 12, 0, tzinfo=timezone.utc),
        pinned=False,
        title="SECRET-FORUM-TITLE",
        excerpt="SECRET-EXCERPT",
        voice_ref="d:secret:42",
    )
    hh = news_parse.HnHit(
        object_id="1",
        created_at=datetime(2026, 12, 14, 12, 0, tzinfo=timezone.utc),
        title="SECRET-HN-TITLE",
        story_text="SECRET-STORY",
        url="https://secret.invalid/SECRET-HN",
        voice_ref="hn:secretauthor",
    )
    for obj, secrets in (
        (fi, ("SECRET-TITLE", "SECRET-SUMMARY", "SECRET-LINK")),
        (ft, ("SECRET-FORUM-TITLE", "SECRET-EXCERPT", "d:secret:42")),
        (hh, ("SECRET-HN-TITLE", "SECRET-STORY", "SECRET-HN", "hn:secretauthor")),
    ):
        r = repr(obj)
        for s in secrets:
            assert s not in r


def test_module_imports_only_the_standard_library_parsers():
    src = Path(news_parse.__file__).read_text(encoding="utf-8")
    tree = ast.parse(src)
    mods: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            mods.update(a.name for a in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module:
            mods.add(node.module)
    for banned in ("xml.etree", "lxml", "bs4", "feedparser", "defusedxml", "httpx", "requests", "logging"):
        assert not any(m == banned or m.startswith(banned + ".") for m in mods), banned
