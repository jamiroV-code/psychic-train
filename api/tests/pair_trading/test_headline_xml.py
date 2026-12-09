"""Untrusted XML feeds (Phase 05b step 2; CR-P05-15): reject before parse, size cap, RSS/Atom allow-list."""
from __future__ import annotations

import pytest

from api.data.pair_trading import headlines_xml as hx

RSS = b"""<?xml version="1.0" encoding="UTF-8"?>
<rss version="2.0"><channel><title>Feed</title>
<item><title>  SEC charges   <b>firm</b> </title><link>https://www.sec.gov/news/press-release/2026-1</link>
<pubDate>Mon, 07 Dec 2026 14:30:00 -0500</pubDate><guid>g1</guid><category>Enforcement</category>
<description>Long body that must never be kept</description><score>9</score></item>
<item><title>Bad date</title><link>https://www.sec.gov/x</link><pubDate>not a date</pubDate></item>
</channel></rss>"""

ATOM = b"""<?xml version="1.0" encoding="utf-8"?>
<feed xmlns="http://www.w3.org/2005/Atom"><title>Releases</title>
<entry><id>tag:github.com,2008:Repository/1/v28.0</id><title>Bitcoin Core 28.0</title>
<link rel="alternate" type="text/html" href="https://github.com/bitcoin/bitcoin/releases/tag/v28.0"/>
<link rel="enclosure" href="https://example.invalid/bin"/>
<updated>2026-12-01T10:00:00Z</updated><content type="html">release notes body</content>
<category term="8-K"/><summary>summary text</summary></entry>
</feed>"""


def test_rss_allow_list_only():
    recs = hx.parse(RSS)
    assert recs == [{"title": "SEC charges firm", "url": "https://www.sec.gov/news/press-release/2026-1",
                     "published_at": "2026-12-07T19:30:00Z", "guid": "g1", "category": ["Enforcement"]}]


def test_atom_allow_list_and_alternate_link():
    (rec,) = hx.parse(ATOM)
    assert rec == {"title": "Bitcoin Core 28.0", "url": "https://github.com/bitcoin/bitcoin/releases/tag/v28.0",
                   "published_at": "2026-12-01T10:00:00Z", "guid": "tag:github.com,2008:Repository/1/v28.0",
                   "category": ["8-K"]}
    assert "release notes" not in repr(rec) and "summary text" not in repr(rec)


def test_atom_prefers_published_over_updated():
    body = ATOM.replace(b"<updated>", b"<published>2026-11-30T09:00:00Z</published><updated>")
    assert hx.parse(body)[0]["published_at"] == "2026-11-30T09:00:00Z"


@pytest.mark.parametrize("body", [
    b'<?xml version="1.0"?><!DOCTYPE rss [<!ENTITY a "x">]><rss><channel/></rss>',
    b'<?xml version="1.0"?><!doctype rss><rss><channel/></rss>',
    b'\xef\xbb\xbf<!DOCTYPE lolz [<!ENTITY lol "lol"><!ENTITY lol2 "&lol;&lol;&lol;">]><rss>&lol2;</rss>',
    b'<?xml version="1.0"?><!DOCTYPE r [<!ENTITY xxe SYSTEM "file:///etc/passwd">]><rss>&xxe;</rss>',
    b'<rss><channel><!ENTITY x "y"></channel></rss>',
])
def test_doctype_and_entity_rejected_before_parse(body, monkeypatch):
    def boom(*a, **k):
        raise AssertionError("parser reached")
    monkeypatch.setattr(hx.ET, "fromstring", boom)
    with pytest.raises(hx.FeedRejected) as e:
        hx.parse(body)
    assert e.value.cause == hx.HAS_DOCTYPE


def test_oversize_rejected():
    with pytest.raises(hx.FeedRejected) as e:
        hx.parse(b"<rss>" + b" " * hx.MAX_FEED_BYTES + b"</rss>")
    assert e.value.cause == hx.TOO_LARGE
    assert hx.MAX_FEED_BYTES == 2_000_000
    hx.check_size(hx.MAX_FEED_BYTES)                       # exactly at the cap is accepted


def test_atom_link_without_rel_is_the_alternate_link():
    body = (b"<feed xmlns='http://www.w3.org/2005/Atom'><entry><id>i</id><title>t</title>"
            b"<link rel='self' href='https://a.example/self'/><link href='https://a.example/page'/>"
            b"<updated>2026-12-01T10:00:00Z</updated></entry></feed>")
    assert hx.parse(body)[0]["url"] == "https://a.example/page"


@pytest.mark.parametrize("body", [b"<rss><channel>", b"<html><body/></html>", b"", b"{\"a\": 1}"])
def test_malformed_or_unknown_shape_is_feed_format(body):
    with pytest.raises(hx.FeedRejected) as e:
        hx.parse(body)
    assert e.value.cause == hx.FORMAT


def test_item_without_title_or_link_is_dropped_not_the_feed():
    body = b"<rss><channel><item><title>t</title><pubDate>Mon, 07 Dec 2026 14:30:00 GMT</pubDate></item>" \
           b"<item><title>ok</title><link>https://a.example/1</link><pubDate>Mon, 07 Dec 2026 14:30:00 GMT</pubDate>" \
           b"</item></channel></rss>"
    assert [r["title"] for r in hx.parse(body)] == ["ok"]


def test_title_capped_and_non_http_link_dropped():
    long = "x" * 400
    body = (f"<rss><channel><item><title>{long}</title><link>https://a.example/1</link>"
            "<pubDate>Mon, 07 Dec 2026 14:30:00 GMT</pubDate></item>"
            "<item><title>js</title><link>javascript:alert(1)</link><pubDate>Mon, 07 Dec 2026 14:30:00 GMT</pubDate>"
            "</item></channel></rss>").encode()
    recs = hx.parse(body)
    assert len(recs) == 1 and len(recs[0]["title"]) == hx.TITLE_MAX == 300


@pytest.mark.parametrize("enc", ["utf-16", "utf-16-be", "utf-32"])
def test_wide_encoding_cannot_hide_a_doctype(enc):
    # EVL-05b-1: a UTF-16/32 body spells `<!DOCTYPE` with NUL bytes between the letters, so the byte search
    # missed it and expat expanded the declared entity. Wide encodings are rejected before parse.
    body = (f'<?xml version="1.0" encoding="{enc.upper()}"?><!DOCTYPE r [<!ENTITY a "PLANTED">]>'
            "<rss><channel><item><title>&a;</title><link>https://a.example/1</link>"
            "<pubDate>Mon, 07 Dec 2026 14:30:00 GMT</pubDate></item></channel></rss>").encode(enc)
    with pytest.raises(hx.FeedRejected) as exc:
        hx.parse(body)
    assert exc.value.cause == hx.HAS_DOCTYPE
