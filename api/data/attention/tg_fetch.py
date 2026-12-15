"""Keyless Telegram public preview (`t.me/s/<channel>`) HTTP fetcher (P1b WP3, AC-6, FR-13, FR-17)."""
from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from datetime import date, datetime, timezone
import time
from urllib.parse import urlsplit

import httpx

from api.data.attention import density, http_retry, source_halt, tg_parse
from api.data.attention.ledger_pacer import LedgerPacer, LedgerRefused
from api.data.attention.news_fetch import BoundedClient, OversizedBodyError
from api.data.attention.perp_fetch import SourceStopped
from api.data.pair_trading import sources

USER_AGENT = "my-site-telegram-preview/1.0 (+https://github.com/jamiroV-code/psychic-train)"
SOURCE_ID = "telegram-preview"
LEDGER_KEY = "telegram_preview"
HALT_SOURCE = "telegram_channels"
TELEGRAM_PAGE_CAP = 5
_BASE_URL = "https://t.me/s/"
_RETRY_STATUSES = (500, 502, 503)


@dataclass(frozen=True)
class ChannelRead:
    state: str  # "reached" | "not-reached" | "gone" | "empty" | "failed" | "drift"
    pages: int
    messages: tuple[tg_parse.Msg, ...]
    forwards: tuple[str, ...]


def _gated_client(url: str, client: httpx.Client | None) -> tuple[httpx.Client | None, bool]:
    host = urlsplit(url).hostname
    row = sources.load().get(SOURCE_ID)
    if row is None or host not in row.hosts:
        return None, False
    own = client is None
    factory = (lambda: httpx.Client(timeout=15.0)) if own else (lambda: client)
    gated = sources.gated_client(SOURCE_ID, "collect", factory)
    if gated is None:
        return None, False
    return gated, own


def _check_deadline(deadline: float | None, monotonic: Callable[[], float] | None) -> None:
    if deadline is not None:
        fn = monotonic or time.monotonic
        if fn() >= deadline:
            raise SourceStopped("budget")


def _fetch_one_page(
    gated: httpx.Client,
    url: str,
    *,
    pacer: LedgerPacer,
    sleep: Callable[[float], None],
    now: datetime,
    max_bytes: int = tg_parse.TG_MAX_BYTES,
) -> httpx.Response | None:
    bounded = BoundedClient(gated, max_bytes=max_bytes)
    try:
        resp = http_retry.get_with_retry(
            bounded,  # type: ignore[arg-type]
            url,
            sleep=sleep,
            retries=1,
            base=1.0,
            timeout=15.0,
            pacer=pacer,
            headers={"User-Agent": USER_AGENT},
            retry_statuses=_RETRY_STATUSES,
            follow_redirects=False,
        )
    except LedgerRefused as exc:
        raise SourceStopped("budget") from exc
    except (OversizedBodyError, httpx.HTTPError):
        return None
    finally:
        gated.cookies.clear()

    if resp.status_code in (418, 429):
        source_halt.halt(HALT_SOURCE, now, reason=f"http_{resp.status_code}")
        raise SourceStopped(f"http_{resp.status_code}")
    return resp


def _is_html(resp: httpx.Response) -> bool:
    ct = (resp.headers.get("content-type") or "").lower()
    return "text/html" in ct


def read_channel(
    channel: str,
    day: date,
    *,
    client: httpx.Client | None = None,
    sleep: Callable[[float], None] = time.sleep,
    clock: Callable[[], float] = time.time,
    now: datetime | None = None,
    deadline: float | None = None,
    monotonic: Callable[[], float] | None = None,
    page_cap: int = TELEGRAM_PAGE_CAP,
    max_bytes: int = tg_parse.TG_MAX_BYTES,
) -> ChannelRead:
    """Read a public Telegram channel preview backwards until `day` start is reached or exhausted."""
    now_dt = now or datetime.now(timezone.utc)
    first_url = f"{_BASE_URL}{channel}"
    gated, own = _gated_client(first_url, client)
    if gated is None:
        raise SourceStopped("no_terms")

    pacer = LedgerPacer(LEDGER_KEY, weight=1, caller=HALT_SOURCE, timeout_s=60.0, clock=clock)
    day_start, day_end = density.window(day)
    seen_ids: set[int] = set()
    day_msgs: list[tg_parse.Msg] = []
    forwards: set[str] = set()
    before_id: int | None = None
    pages = 0

    try:
        for _ in range(page_cap):
            _check_deadline(deadline, monotonic)
            url = first_url if before_id is None else f"{first_url}?before={before_id}"
            resp = _fetch_one_page(gated, url, pacer=pacer, sleep=sleep, now=now_dt, max_bytes=max_bytes)
            pages += 1
            if resp is None:
                return ChannelRead("failed", pages, (), ())
            if 300 <= resp.status_code < 400 or resp.status_code in (404, 410):
                return ChannelRead("gone", pages, (), ())
            if resp.status_code != 200 or not _is_html(resp):
                return ChannelRead("failed", pages, (), ())

            page = tg_parse.parse_page(resp.text, channel)
            if page.state == "drift":
                return ChannelRead("drift", pages, (), ())
            if page.state == "failed":
                return ChannelRead("failed", pages, (), ())
            if page.state == "empty":
                if pages == 1:
                    return ChannelRead("empty", pages, (), ())
                return ChannelRead("reached", pages, tuple(day_msgs), tuple(sorted(forwards)))

            saw_older = False
            for m in page.messages:
                if m.time < day_start:
                    saw_older = True
                    continue
                if m.time >= day_end:
                    continue
                if m.id in seen_ids:
                    continue
                seen_ids.add(m.id)
                if m.service:
                    continue
                if m.is_forward or m.forwarded_from is not None:
                    if m.forwarded_from is not None:
                        forwards.add(m.forwarded_from)
                    continue
                day_msgs.append(m)

            if saw_older or page.before is None:
                return ChannelRead("reached", pages, tuple(day_msgs), tuple(sorted(forwards)))
            if before_id is not None and page.before >= before_id:
                return ChannelRead("reached", pages, tuple(day_msgs), tuple(sorted(forwards)))
            before_id = page.before

        return ChannelRead("not-reached", pages, (), ())
    finally:
        if own:
            gated.close()


def read_canary(
    channel: str,
    *,
    client: httpx.Client | None = None,
    sleep: Callable[[float], None] = time.sleep,
    clock: Callable[[], float] = time.time,
    now: datetime | None = None,
    deadline: float | None = None,
    monotonic: Callable[[], float] | None = None,
) -> str:
    """Read one preview page for a canary channel; ok only with id, time, matching prefix, and views."""
    now_dt = now or datetime.now(timezone.utc)
    url = f"{_BASE_URL}{channel}"
    gated, own = _gated_client(url, client)
    if gated is None:
        raise SourceStopped("no_terms")

    pacer = LedgerPacer(LEDGER_KEY, weight=1, caller=HALT_SOURCE, timeout_s=60.0, clock=clock)
    try:
        _check_deadline(deadline, monotonic)
        resp = _fetch_one_page(gated, url, pacer=pacer, sleep=sleep, now=now_dt)
        if resp is None:
            return "failed"
        if 300 <= resp.status_code < 400 or resp.status_code in (404, 410):
            return "gone"
        if resp.status_code != 200 or not _is_html(resp):
            return "failed"
        page = tg_parse.parse_page(resp.text, channel)
        if page.state != "ok" or not page.messages:
            return "drift" if page.state in ("ok", "drift") else page.state
        if not any(m.views is not None for m in page.messages):
            return "drift"
        return "ok"
    finally:
        if own:
            gated.close()
