"""WP3 Step 26: Telegram public preview fetcher tests (AC-4, AC-6)."""
from __future__ import annotations

from datetime import date, datetime, timezone
from pathlib import Path

import httpx
import pytest

from api.data.attention import source_halt, tg_fetch
from api.data.attention.perp_fetch import SourceStopped
from api.data.pair_trading import budget
from api.tests.network_guard import deny_network
from api.tests.p1b_support import FakeClock, approve_rows, counted_client, p1b_env  # noqa: F401

FIXTURES = Path(__file__).resolve().parent / "fixtures" / "p1b"
DAY = date(2026, 12, 14)
NOW = datetime(2026, 12, 15, 0, 35, 0, tzinfo=timezone.utc)


@pytest.fixture(autouse=True)
def _no_network(monkeypatch, p1b_env):
    deny_network(monkeypatch)


def _fx(name: str) -> str:
    return (FIXTURES / name).read_text(encoding="utf-8")


def _html_resp(body: str, *, status: int = 200, headers: dict[str, str] | None = None) -> httpx.Response:
    h = {"Content-Type": "text/html; charset=utf-8"}
    if headers:
        h.update(headers)
    return httpx.Response(status, text=body, headers=h)


def test_every_request_goes_through_the_pacer_key_telegram_preview_and_is_counted_including_empty_pages(tmp_path, monkeypatch):
    approve_rows(tmp_path, monkeypatch, ["telegram-preview"])
    clock = FakeClock(1_797_294_900.0)
    client, reqs = counted_client(lambda req: _html_resp(_fx("tg_page_empty.html")))
    res = tg_fetch.read_channel("cointelegraph", DAY, client=client, sleep=clock.sleep, clock=clock, now=NOW)
    assert res.state == "empty"
    assert res.pages == 1
    assert len(reqs) == 1
    u = budget.usage("telegram_preview", clock=clock)
    assert u["windows"][0]["used"] == 1


def test_urls_are_t_me_s_channel_then_before_id(tmp_path, monkeypatch):
    approve_rows(tmp_path, monkeypatch, ["telegram-preview"])
    clock = FakeClock(1_797_294_900.0)
    pages = [_fx("tg_page_newest.html"), _fx("tg_page_older.html")]
    idx = [0]

    def _handler(req: httpx.Request) -> httpx.Response:
        body = pages[idx[0]]
        idx[0] += 1
        return _html_resp(body)

    client, reqs = counted_client(_handler)
    res = tg_fetch.read_channel("cointelegraph", DAY, client=client, sleep=clock.sleep, clock=clock, now=NOW)
    assert res.state == "reached"
    assert [str(r.url) for r in reqs] == [
        "https://t.me/s/cointelegraph",
        "https://t.me/s/cointelegraph?before=1002",
    ]


def test_a_redirect_is_not_followed_and_the_channel_is_gone(tmp_path, monkeypatch):
    approve_rows(tmp_path, monkeypatch, ["telegram-preview"])
    clock = FakeClock(1_797_294_900.0)
    client, reqs = counted_client(lambda req: httpx.Response(302, headers={"Location": "https://t.me/other"}))
    res = tg_fetch.read_channel("cointelegraph", DAY, client=client, sleep=clock.sleep, clock=clock, now=NOW)
    assert res.state == "gone"
    assert len(reqs) == 1


@pytest.mark.parametrize("status", [404, 410])
def test_404_and_410_are_gone(tmp_path, monkeypatch, status):
    approve_rows(tmp_path, monkeypatch, ["telegram-preview"])
    clock = FakeClock(1_797_294_900.0)
    client, _ = counted_client(lambda req: httpx.Response(status))
    res = tg_fetch.read_channel("cointelegraph", DAY, client=client, sleep=clock.sleep, clock=clock, now=NOW)
    assert res.state == "gone"


def test_200_without_the_wrapper_is_empty_not_gone(tmp_path, monkeypatch):
    approve_rows(tmp_path, monkeypatch, ["telegram-preview"])
    clock = FakeClock(1_797_294_900.0)
    client, _ = counted_client(lambda req: _html_resp(_fx("tg_page_empty.html")))
    res = tg_fetch.read_channel("cointelegraph", DAY, client=client, sleep=clock.sleep, clock=clock, now=NOW)
    assert res.state == "empty"


@pytest.mark.parametrize("status", [418, 429])
def test_418_and_429_make_exactly_one_request_write_the_halt_marker_and_stop(tmp_path, monkeypatch, status):
    approve_rows(tmp_path, monkeypatch, ["telegram-preview"])
    clock = FakeClock(1_797_294_900.0)
    slept: list[float] = []
    client, reqs = counted_client(lambda req: httpx.Response(status))
    with pytest.raises(SourceStopped):
        tg_fetch.read_channel("cointelegraph", DAY, client=client, sleep=slept.append, clock=clock, now=NOW)
    assert len(reqs) == 1
    assert slept == []
    halted, reason = source_halt.is_halted("telegram_channels", NOW)
    assert halted is True
    assert str(status) in reason


def test_ledger_refused_is_a_stop_not_a_crash(tmp_path, monkeypatch):
    approve_rows(tmp_path, monkeypatch, ["telegram-preview"])
    clock = FakeClock(1_797_294_900.0)
    budget.report("telegram_preview", used_weight_header=None, status=429, clock=clock)
    client, reqs = counted_client(lambda req: _html_resp(_fx("tg_page_newest.html")))
    with pytest.raises(SourceStopped) as exc:
        tg_fetch.read_channel("cointelegraph", DAY, client=client, sleep=clock.sleep, clock=clock, now=NOW)
    assert exc.value.reason == "budget"
    assert len(reqs) == 0


def test_pending_row_makes_no_request(tmp_path, monkeypatch):
    clock = FakeClock(1_797_294_900.0)
    client, reqs = counted_client(lambda req: _html_resp(_fx("tg_page_newest.html")))
    with pytest.raises(SourceStopped):
        tg_fetch.read_channel("cointelegraph", DAY, client=client, sleep=clock.sleep, clock=clock, now=NOW)
    assert len(reqs) == 0


def test_wrong_content_type_is_a_failure_not_an_empty_page(tmp_path, monkeypatch):
    approve_rows(tmp_path, monkeypatch, ["telegram-preview"])
    clock = FakeClock(1_797_294_900.0)
    client, _ = counted_client(lambda req: httpx.Response(200, text="{}", headers={"Content-Type": "application/json"}))
    res = tg_fetch.read_channel("cointelegraph", DAY, client=client, sleep=clock.sleep, clock=clock, now=NOW)
    assert res.state == "failed"


def test_page_cap_leaves_the_channel_not_reached(tmp_path, monkeypatch):
    approve_rows(tmp_path, monkeypatch, ["telegram-preview"])
    clock = FakeClock(1_797_294_900.0)
    page_num = [100]

    def _handler(req: httpx.Request) -> httpx.Response:
        page_num[0] -= 1
        b = page_num[0]
        html = (
            f'<section class="tgme_channel_history">'
            f'<a class="tme_messages_more" href="/s/chan?before={b}" data-before="{b}"></a>'
            f'<div class="tgme_widget_message" data-post="chan/{b}">'
            f'<div class="tgme_widget_message_text">$BTC still in day</div>'
            f'<span class="tgme_widget_message_views">10</span>'
            f'<time datetime="2026-12-14T12:00:00+00:00"></time>'
            f'</div></section>'
        )
        return _html_resp(html)

    client, reqs = counted_client(_handler)
    res = tg_fetch.read_channel("chan", DAY, client=client, sleep=clock.sleep, clock=clock, now=NOW, page_cap=3)
    assert res.state == "not-reached"
    assert res.pages == 3
    assert len(reqs) == 3
    assert res.messages == ()


def test_reached_means_a_message_older_than_the_day_start_or_an_exhausted_history(tmp_path, monkeypatch):
    approve_rows(tmp_path, monkeypatch, ["telegram-preview"])
    clock = FakeClock(1_797_294_900.0)
    client, _ = counted_client(lambda req: _html_resp(_fx("tg_page_exhausted.html")))
    res = tg_fetch.read_channel("cointelegraph", DAY, client=client, sleep=clock.sleep, clock=clock, now=NOW)
    assert res.state == "reached"
    assert len(res.messages) == 1


def test_a_channel_that_fails_midway_is_not_reached_and_returns_no_message(tmp_path, monkeypatch):
    approve_rows(tmp_path, monkeypatch, ["telegram-preview"])
    clock = FakeClock(1_797_294_900.0)
    calls = [0]

    def _handler(req: httpx.Request) -> httpx.Response:
        calls[0] += 1
        if calls[0] == 1:
            return _html_resp(_fx("tg_page_newest.html"))
        return httpx.Response(503)

    client, _ = counted_client(_handler)
    res = tg_fetch.read_channel("cointelegraph", DAY, client=client, sleep=clock.sleep, clock=clock, now=NOW)
    assert res.state == "failed"
    assert res.messages == ()


def test_a_page_with_a_foreign_data_post_prefix_is_drift_and_returns_no_message(tmp_path, monkeypatch):
    approve_rows(tmp_path, monkeypatch, ["telegram-preview"])
    clock = FakeClock(1_797_294_900.0)
    bad = _fx("tg_page_newest.html").replace('data-post="cointelegraph/', 'data-post="otherchan/')
    client, _ = counted_client(lambda req: _html_resp(bad))
    res = tg_fetch.read_channel("cointelegraph", DAY, client=client, sleep=clock.sleep, clock=clock, now=NOW)
    assert res.state == "drift"
    assert res.messages == ()


def test_forwarded_messages_are_not_returned_as_mentions_and_their_source_handles_are_returned_as_forwards(tmp_path, monkeypatch):
    approve_rows(tmp_path, monkeypatch, ["telegram-preview"])
    clock = FakeClock(1_797_294_900.0)
    client, _ = counted_client(lambda req: _html_resp(_fx("tg_page_forwarded.html")))
    res = tg_fetch.read_channel("cointelegraph", DAY, client=client, sleep=clock.sleep, clock=clock, now=NOW)
    assert res.state == "reached"
    assert res.messages == ()
    assert res.forwards == ("newcandidatechan",)


def test_cookies_are_cleared_after_every_response(tmp_path, monkeypatch):
    approve_rows(tmp_path, monkeypatch, ["telegram-preview"])
    clock = FakeClock(1_797_294_900.0)
    pages = [_fx("tg_page_newest.html"), _fx("tg_page_older.html")]
    idx = [0]

    def _handler(req: httpx.Request) -> httpx.Response:
        body = pages[idx[0]]
        idx[0] += 1
        return _html_resp(body, headers={"Set-Cookie": "stel_ssid=secret_cookie; Path=/"})

    client, reqs = counted_client(_handler)
    res = tg_fetch.read_channel("cointelegraph", DAY, client=client, sleep=clock.sleep, clock=clock, now=NOW)
    assert res.state == "reached"
    assert len(reqs) == 2
    assert "cookie" not in {k.lower() for k in reqs[1].headers.keys()}
    assert len(client.cookies) == 0


def test_user_agent_is_the_honest_one(tmp_path, monkeypatch):
    approve_rows(tmp_path, monkeypatch, ["telegram-preview"])
    clock = FakeClock(1_797_294_900.0)
    client, reqs = counted_client(lambda req: _html_resp(_fx("tg_page_exhausted.html")))
    tg_fetch.read_channel("cointelegraph", DAY, client=client, sleep=clock.sleep, clock=clock, now=NOW)
    assert reqs[0].headers["user-agent"] == tg_fetch.USER_AGENT
    assert "my-site-telegram-preview" in tg_fetch.USER_AGENT


def test_deadline_stops_before_the_next_request(tmp_path, monkeypatch):
    approve_rows(tmp_path, monkeypatch, ["telegram-preview"])
    clock = FakeClock(1_797_294_900.0)
    client, reqs = counted_client(lambda req: _html_resp(_fx("tg_page_newest.html")))
    with pytest.raises(SourceStopped) as exc:
        tg_fetch.read_channel("cointelegraph", DAY, client=client, sleep=clock.sleep, clock=clock, now=NOW, deadline=10.0, monotonic=lambda: 10.5)
    assert exc.value.reason == "budget"
    assert len(reqs) == 0


def test_the_canary_read_needs_one_message_with_an_id_a_time_and_a_data_post_prefix_equal_to_the_canary_handle(tmp_path, monkeypatch):
    approve_rows(tmp_path, monkeypatch, ["telegram-preview"])
    clock = FakeClock(1_797_294_900.0)
    client, _ = counted_client(lambda req: _html_resp(_fx("tg_page_newest.html")))
    assert tg_fetch.read_canary("cointelegraph", client=client, sleep=clock.sleep, clock=clock, now=NOW) == "ok"

    bad = _fx("tg_page_newest.html").replace('data-post="cointelegraph/', 'data-post="wrongchan/')
    client2, _ = counted_client(lambda req: _html_resp(bad))
    assert tg_fetch.read_canary("cointelegraph", client=client2, sleep=clock.sleep, clock=clock, now=NOW) == "drift"


def test_a_canary_page_without_views_is_drift(tmp_path, monkeypatch):
    approve_rows(tmp_path, monkeypatch, ["telegram-preview"])
    clock = FakeClock(1_797_294_900.0)
    no_views = _fx("tg_page_newest.html").replace("tgme_widget_message_views", "renamed_views_class")
    client, _ = counted_client(lambda req: _html_resp(no_views))
    assert tg_fetch.read_canary("cointelegraph", client=client, sleep=clock.sleep, clock=clock, now=NOW) == "drift"


def test_hidden_name_forward_is_skipped_from_mentions_and_forwards(tmp_path, monkeypatch):
    approve_rows(tmp_path, monkeypatch, ["telegram-preview"])
    clock = FakeClock(1_797_294_900.0)
    html = (
        '<section class="tgme_channel_history">'
        '<div class="tgme_widget_message" data-post="chan/60">'
        '<div class="tgme_widget_message_forwarded_from">'
        '<span class="tgme_widget_message_forwarded_from_name">Private User</span>'
        '</div>'
        '<div class="tgme_widget_message_text">$BTC private forward</div>'
        '<span class="tgme_widget_message_views">10</span>'
        '<time datetime="2026-12-14T12:00:00+00:00"></time>'
        '</div></section>'
    )
    client, _ = counted_client(lambda req: _html_resp(html))
    res = tg_fetch.read_channel("chan", DAY, client=client, sleep=clock.sleep, clock=clock, now=NOW)
    assert res.state == "reached"
    assert res.messages == ()
    assert res.forwards == ()


def test_oversized_telegram_stream_is_refused(tmp_path, monkeypatch):
    approve_rows(tmp_path, monkeypatch, ["telegram-preview"])
    clock = FakeClock(1_797_294_900.0)
    chunk = b"a" * 65_536
    reads = [0]

    class _Huge(httpx.SyncByteStream):
        def __iter__(self):
            for _ in range(50):
                reads[0] += len(chunk)
                yield chunk

    client, _ = counted_client(lambda req: httpx.Response(200, headers={"Content-Type": "text/html"}, stream=_Huge()))
    res = tg_fetch.read_channel("chan", DAY, client=client, sleep=clock.sleep, clock=clock, now=NOW, max_bytes=100_000)
    assert res.state == "failed"
    assert reads[0] <= 100_000 + len(chunk)
