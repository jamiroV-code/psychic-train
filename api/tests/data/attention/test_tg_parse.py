"""WP2 Step 19: Pure Telegram preview HTML parser tests (FR-17, AC-17)."""
from __future__ import annotations

import ast
from datetime import datetime, timezone
from pathlib import Path

import pytest

from api.data.attention import tg_parse
from api.tests.network_guard import deny_network

FIXTURES = Path(__file__).resolve().parent / "fixtures" / "p1b"


@pytest.fixture(autouse=True)
def _no_network(monkeypatch):
    deny_network(monkeypatch)


def _fx(name: str) -> str:
    return (FIXTURES / name).read_text(encoding="utf-8")


def test_each_message_yields_id_time_views_reactions_and_text():
    page = tg_parse.parse_page(_fx("tg_page_newest.html"), "cointelegraph")
    assert page.state == "ok"
    assert len(page.messages) == 2
    m0 = page.messages[0]
    assert m0.id == 1002
    assert m0.time == datetime(2026, 12, 14, 18, 0, 0, tzinfo=timezone.utc)
    assert m0.views == 7470
    assert m0.reactions == 1211  # 11 + 1.2K
    assert "$BTC rally update" in m0.text
    assert m0.forwarded_from is None
    assert m0.service is False


def test_counts_with_k_and_m_suffixes():
    assert tg_parse.parse_count("1.2K") == 1200
    assert tg_parse.parse_count("3M") == 3_000_000
    assert tg_parse.parse_count("12") == 12
    assert tg_parse.parse_count("7.47K") == 7470
    assert tg_parse.parse_count("") is None
    assert tg_parse.parse_count("   ") is None
    assert tg_parse.parse_count("not-a-number") is None


def test_time_is_utc_aware_and_offsets_are_converted():
    html = (
        '<section class="tgme_channel_history">'
        '<div class="tgme_widget_message" data-post="chan/10">'
        '<div class="tgme_widget_message_text">hi $BTC</div>'
        '<span class="tgme_widget_message_views">50</span>'
        '<time datetime="2026-12-14T20:30:00+02:00"></time>'
        '</div></section>'
    )
    page = tg_parse.parse_page(html, "chan")
    assert page.state == "ok"
    assert page.messages[0].time == datetime(2026, 12, 14, 18, 30, 0, tzinfo=timezone.utc)
    assert page.messages[0].time.tzinfo == timezone.utc


def test_older_link_gives_the_before_id_and_an_exhausted_page_gives_none():
    p_newest = tg_parse.parse_page(_fx("tg_page_newest.html"), "cointelegraph")
    assert p_newest.before == 1002
    p_ex = tg_parse.parse_page(_fx("tg_page_exhausted.html"), "cointelegraph")
    assert p_ex.state == "ok"
    assert p_ex.before is None


def test_class_names_come_only_from_the_TG_CLASSES_table():
    custom = {k: f"alt_{v}" for k, v in tg_parse.TG_CLASSES.items()}
    html = (
        f'<section class="{custom["history"]}">'
        f'<a class="{custom["more"]}" href="/s/mychan?before=42" data-before="42"></a>'
        f'<div class="{custom["message"]}" data-post="mychan/43">'
        f'<div class="{custom["text"]}">$BTC custom class</div>'
        f'<span class="{custom["views"]}">100</span>'
        f'<span class="{custom["reaction"]}"><i><b>E</b></i>5</span>'
        f'<time datetime="2026-12-14T12:00:00+00:00"></time>'
        f'</div></section>'
    )
    page = tg_parse.parse_page(html, "mychan", classes=custom)
    assert page.state == "ok"
    assert page.before == 42
    assert len(page.messages) == 1
    assert page.messages[0].id == 43
    assert page.messages[0].views == 100
    assert page.messages[0].reactions == 5
    assert "$BTC custom class" in page.messages[0].text


def test_class_match_is_by_whole_token_not_substring():
    html = (
        '<section class="tgme_channel_history">'
        '<div class="tgme_widget_message_text" data-post="chan/99">'
        '<time datetime="2026-12-14T12:00:00+00:00"></time>'
        '</div></section>'
    )
    # No whole-token tgme_widget_message -> wrapper present with no message -> drift
    page = tg_parse.parse_page(html, "chan")
    assert page.state == "drift"
    assert page.messages == ()


def test_layout_drift_is_state_drift_not_empty():
    page = tg_parse.parse_page(_fx("tg_page_drift.html"), "cointelegraph")
    assert page.state == "drift"
    assert page.messages == ()


def test_foreign_data_post_prefix_is_drift():
    html = _fx("tg_page_newest.html").replace('data-post="cointelegraph/1002"', 'data-post="otherchannel/1002"')
    page = tg_parse.parse_page(html, "cointelegraph")
    assert page.state == "drift"
    assert page.messages == ()
    # Case-insensitive match is ok
    html_upper = _fx("tg_page_newest.html").replace('data-post="cointelegraph/', 'data-post="CoinTelegraph/')
    assert tg_parse.parse_page(html_upper, "cointelegraph").state == "ok"


def test_page_without_wrapper_and_without_messages_is_empty():
    page = tg_parse.parse_page(_fx("tg_page_empty.html"), "cointelegraph")
    assert page.state == "empty"
    assert page.messages == ()


def test_forwarded_message_carries_the_source_handle_and_a_service_message_advances_the_cursor_without_text():
    page = tg_parse.parse_page(_fx("tg_page_forwarded.html"), "cointelegraph")
    assert page.state == "ok"
    assert len(page.messages) == 2
    fwd, svc = page.messages
    assert fwd.id == 2001
    assert fwd.forwarded_from == "newcandidatechan"
    assert fwd.service is False
    assert svc.id == 2002
    assert svc.service is True
    assert svc.text == ""


def test_a_forward_without_a_post_id_gives_no_handle():
    html = (
        '<section class="tgme_channel_history">'
        '<div class="tgme_widget_message" data-post="chan/10">'
        '<div class="tgme_widget_message_forwarded_from">'
        '<a class="tgme_widget_message_forwarded_from_name" href="https://t.me/someperson">Person</a>'
        '</div>'
        '<div class="tgme_widget_message_text">forwarded from user</div>'
        '<time datetime="2026-12-14T12:00:00+00:00"></time>'
        '</div></section>'
    )
    page = tg_parse.parse_page(html, "chan")
    assert page.state == "ok"
    assert page.messages[0].forwarded_from is None


def test_text_is_the_message_text_and_a_photo_post_falls_back_to_the_link_preview_title_never_the_description():
    html = (
        '<section class="tgme_channel_history">'
        '<div class="tgme_widget_message" data-post="chan/11">'
        '<a class="tgme_widget_message_link_preview" href="https://example.org/story">'
        '<div class="link_preview_title">$SOL breakout title</div>'
        '<div class="link_preview_description">NEVER_INCLUDE_DESCRIPTION $DOGE</div>'
        '</a>'
        '<time datetime="2026-12-14T12:00:00+00:00"></time>'
        '</div></section>'
    )
    page = tg_parse.parse_page(html, "chan")
    assert page.state == "ok"
    m = page.messages[0]
    assert m.text == ""
    assert m.title == "$SOL breakout title"
    assert "NEVER_INCLUDE_DESCRIPTION" not in m.title
    assert "NEVER_INCLUDE_DESCRIPTION" not in m.text


def test_first_external_link_is_the_dedupe_link():
    html1 = (
        '<section class="tgme_channel_history">'
        '<div class="tgme_widget_message" data-post="chan/12">'
        '<div class="tgme_widget_message_text"><a href="https://t.me/other/1">tg</a> '
        '<a href="https://news.example.com/a">ext</a></div>'
        '<a class="tgme_widget_message_link_preview" href="https://preview.example.com/p">'
        '<div class="link_preview_title">T</div></a>'
        '<time datetime="2026-12-14T12:00:00+00:00"></time>'
        '</div></section>'
    )
    assert tg_parse.parse_page(html1, "chan").messages[0].link == "https://preview.example.com/p"

    html2 = (
        '<section class="tgme_channel_history">'
        '<div class="tgme_widget_message" data-post="chan/13">'
        '<div class="tgme_widget_message_text"><a href="https://t.me/other/1">tg</a> '
        '<a href="https://news.example.com/a">ext</a> '
        '<a href="https://news.example.com/b">ext2</a></div>'
        '<time datetime="2026-12-14T12:00:00+00:00"></time>'
        '</div></section>'
    )
    assert tg_parse.parse_page(html2, "chan").messages[0].link == "https://news.example.com/a"

    html3 = (
        '<section class="tgme_channel_history">'
        '<div class="tgme_widget_message" data-post="chan/14">'
        '<div class="tgme_widget_message_text"><a href="https://t.me/other/1">tg</a></div>'
        '<time datetime="2026-12-14T12:00:00+00:00"></time>'
        '</div></section>'
    )
    assert tg_parse.parse_page(html3, "chan").messages[0].link is None


def test_repr_never_shows_message_text_title_or_link():
    m = tg_parse.Msg(
        id=1,
        time=datetime(2026, 12, 14, 12, 0, tzinfo=timezone.utc),
        views=10,
        reactions=2,
        text="SECRET-MSG-TEXT",
        title="SECRET-TITLE-TEXT",
        link="https://secret.invalid/SECRET-LINK",
        forwarded_from=None,
        service=False,
    )
    r = repr(m)
    assert "SECRET-MSG-TEXT" not in r
    assert "SECRET-TITLE-TEXT" not in r
    assert "SECRET-LINK" not in r


def test_oversized_or_unclosed_input_is_bounded():
    assert tg_parse.TG_MAX_BYTES == 2_000_000
    huge = "x" * (tg_parse.TG_MAX_BYTES + 10)
    page = tg_parse.parse_page(huge, "chan")
    assert page.state == "failed"
    assert page.messages == ()
    # Unclosed tags do not hang
    unclosed = '<section class="tgme_channel_history">' + "<div>" * 500
    p2 = tg_parse.parse_page(unclosed, "chan")
    assert p2.state in {"drift", "empty", "failed"}


def test_a_parser_exception_prints_the_class_name_only_and_no_snippet(monkeypatch):
    def _boom(self, data):
        raise ValueError("SECRET-SNIPPET-BODY-SHOULD-NOT-LEAK")

    monkeypatch.setattr(tg_parse._TgHTMLParser, "feed", _boom)
    page = tg_parse.parse_page(_fx("tg_page_newest.html"), "cointelegraph")
    assert page.state == "failed"
    assert page.error == "ValueError"
    assert "SECRET-SNIPPET" not in repr(page)


def test_module_imports_no_network_and_no_third_party_parser():
    src = Path(tg_parse.__file__).read_text(encoding="utf-8")
    tree = ast.parse(src)
    mods: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            mods.update(a.name for a in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module:
            mods.add(node.module)
    for banned in ("httpx", "requests", "urllib.request", "bs4", "lxml", "selectolax", "logging"):
        assert not any(m == banned or m.startswith(banned + ".") for m in mods), banned


def test_hidden_name_forward_sets_is_forward_without_handle():
    html = (
        '<section class="tgme_channel_history">'
        '<div class="tgme_widget_message" data-post="chan/50">'
        '<div class="tgme_widget_message_forwarded_from">'
        'Forwarded from <span class="tgme_widget_message_forwarded_from_name">Hidden Name</span>'
        '</div>'
        '<div class="tgme_widget_message_text">$BTC hidden forward</div>'
        '<span class="tgme_widget_message_views">100</span>'
        '<time datetime="2026-12-14T12:00:00+00:00"></time>'
        '</div></section>'
    )
    page = tg_parse.parse_page(html, "chan")
    assert page.state == "ok"
    m = page.messages[0]
    assert m.is_forward is True
    assert m.forwarded_from is None


def test_unclosed_void_tags_do_not_corrupt_depth_or_leak_views_into_text():
    html = (
        '<section class="tgme_channel_history">'
        '<div class="tgme_widget_message" data-post="chan/51">'
        '<div class="tgme_widget_message_text">hello<br>world <img src="x.png"> $BTC<br/>end</div>'
        '<span class="tgme_widget_message_views">1.2K</span>'
        '<span class="tgme_reaction"><i><b>E</b></i>5</span>'
        '<time datetime="2026-12-14T12:00:00+00:00"></time>'
        '</div></section>'
    )
    page = tg_parse.parse_page(html, "chan")
    assert page.state == "ok"
    m = page.messages[0]
    assert m.text == "hello world $BTC end"
    assert "1.2K" not in m.text
    assert m.views == 1200
    assert m.reactions == 5
