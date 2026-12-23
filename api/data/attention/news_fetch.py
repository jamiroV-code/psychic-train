"""Keyless HTTP fetchers for RSS/Atom feeds, Discourse forums, and HN Algolia (P1b WP3, AC-6, FR-13)."""
from __future__ import annotations

from collections.abc import Callable, Mapping
from dataclasses import dataclass
from datetime import date, datetime, timezone
import re
import time
from urllib.parse import urlsplit

import httpx

from api.data.attention import density, http_retry, llm_onboarding_overlay as ov, news_parse, source_halt
from api.data.attention.ledger_pacer import LedgerPacer, LedgerRefused
from api.data.attention.perp_fetch import SourceStopped
from api.data.pair_trading import sources

USER_AGENT = "my-site-news-feeds/1.0 (+https://github.com/jamiroV-code/psychic-train)"
FEED_MAX_BYTES = 4_000_000
FORUM_MAX_BYTES = 2_000_000
HN_MAX_BYTES = 2_000_000
DISCOURSE_PAGE_CAP = 2
HN_WINDOW_CAP = 8
HN_HITS_PER_PAGE = 1000
HN_URL = "https://hn.algolia.com/api/v1/search_by_date"

FEED_SOURCE_ID = "news-feeds"
FORUM_SOURCE_ID = "discourse-forums"
HN_SOURCE_ID = "hn-algolia"

FEED_LEDGER_KEY = "news_feeds"
FORUM_LEDGER_KEY = "discourse"
HN_LEDGER_KEY = "hn_algolia"
HN_HALT_MARKER = "nf_hn"

XML_CONTENT_TYPES = frozenset({
    "application/rss+xml",
    "application/atom+xml",
    "application/xml",
    "text/xml",
})
_RETRY_STATUSES = (500, 502, 503)


class OversizedBodyError(httpx.HTTPError):
    """Raised by `BoundedClient` when a streamed response exceeds `max_bytes` decoded bytes."""


class BoundedClient:
    """Wraps an `httpx.Client` to cap streamed decoded response bytes while staying compatible with `get_with_retry`."""

    def __init__(self, client: httpx.Client, *, max_bytes: int = FEED_MAX_BYTES) -> None:
        self._client = client
        self.max_bytes = max_bytes

    def get(self, url: str, **kwargs) -> httpx.Response:
        with self._client.stream("GET", url, **kwargs) as resp:
            chunks: list[bytes] = []
            total = 0
            for chunk in resp.iter_bytes():
                total += len(chunk)
                if total > self.max_bytes:
                    raise OversizedBodyError("response exceeded max_bytes")
                chunks.append(chunk)
            headers = {k: v for k, v in resp.headers.items() if k.lower() != "content-encoding"}
            return httpx.Response(
                status_code=resp.status_code,
                headers=headers,
                content=b"".join(chunks),
                request=resp.request,
            )


class FeedPacer(LedgerPacer):
    """LedgerPacer that never forwards per-feed 403/418/429 to the shared ledger row (X-1)."""

    def report(self, resp: httpx.Response) -> None:
        if resp.status_code in (403, 418, 429):
            return
        super().report(resp)


@dataclass(frozen=True)
class FeedRead:
    state: str  # "reached" | "not-reached" | "gone" | "moved" | "shallow" | "failed"
    items: tuple[news_parse.FeedItem, ...]
    moved_to: str | None = None


@dataclass(frozen=True)
class ForumRead:
    state: str  # "reached" | "not-reached" | "gone" | "moved" | "failed"
    topics: tuple[news_parse.ForumTopic, ...]
    moved_to: str | None = None


@dataclass(frozen=True)
class HnRead:
    state: str  # "reached" | "not-reached" | "failed"
    hits: tuple[news_parse.HnHit, ...]
    windows_used: int = 0


def entry_marker_name(entry_id: str) -> str:
    """Deterministic `source_halt` marker name `nf_<id>` (<= 40 chars, lowercase [a-z0-9_])."""
    norm = re.sub(r"[^a-z0-9_]", "_", str(entry_id).strip().lower().replace("-", "_"))
    norm = re.sub(r"_+", "_", norm).strip("_") or "entry"
    return f"nf_{norm}"[:40]


def hn_params(start_ts: int, end_ts: int) -> dict[str, object]:
    """Query parameters for one half-open HN Algolia window `[start_ts, end_ts)`."""
    return {
        "tags": "story",
        "hitsPerPage": HN_HITS_PER_PAGE,
        "page": 0,
        "numericFilters": f"created_at_i>={int(start_ts)},created_at_i<{int(end_ts)}",
    }


def _check_deadline(deadline: float | None, monotonic: Callable[[], float] | None) -> None:
    if deadline is not None:
        fn = monotonic or time.monotonic
        if fn() >= deadline:
            raise SourceStopped("budget")


def _gated_source_client(source_id: str, client: httpx.Client | None, *, host_check: str | None = None) -> tuple[httpx.Client | None, bool]:
    row = sources.load().get(source_id)
    if row is None:
        return None, False
    if host_check is not None and row.hosts and host_check not in row.hosts:
        return None, False
    own = client is None
    factory = (lambda: httpx.Client(timeout=15.0)) if own else (lambda: client)
    gated = sources.gated_client(source_id, "collect", factory)
    if gated is None:
        return None, False
    return gated, own


def _moved_target(location: str | None) -> str | None:
    if not location:
        return None
    p = urlsplit(location.strip())
    if p.scheme.lower() != "https" or not p.hostname:
        return None
    query = f"?{p.query}" if p.query else ""
    return f"{p.hostname.lower()}{p.path or '/'}{query}"


def _entry_host_ok(entry: Mapping[str, object], url: str) -> bool:
    host = (urlsplit(url).hostname or "").lower()
    terms_host = str(entry.get("terms_host") or "").strip().lower()
    return ov._host_matches_terms(host, terms_host)


# A feed whose first page does not reach back to the day start (busy sites list ~10-20 items) reads further pages
# with WordPress's `?paged=N` (PC night 23-12-26: 6 of 54 feeds were shallow, under the 90 % coverage bar).
MAX_FEED_PAGES = 5


def _read_feed_page(bounded, url, pacer, marker, now_dt, sleep, max_bytes):
    """One feed page: the parsed feed, or a FeedRead with the state that ends the read."""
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
        return FeedRead("failed", ())
    if resp.status_code in (301, 308):
        target = _moved_target(resp.headers.get("location"))
        if target is not None:
            return FeedRead("moved", (), moved_to=target)
        return FeedRead("failed", ())
    if resp.status_code in (404, 410):
        return FeedRead("gone", ())
    if resp.status_code in (403, 418, 429):
        source_halt.halt(marker, now_dt, reason=f"http_{resp.status_code}")
        return FeedRead("blocked", ())
    if resp.status_code != 200:
        return FeedRead("failed", ())
    ctype = (resp.headers.get("content-type") or "").split(";")[0].strip().lower()
    if ctype not in XML_CONTENT_TYPES:
        return FeedRead("failed", ())
    parsed = news_parse.parse_feed(resp.content, max_bytes=max_bytes, now=now_dt)
    if parsed is None:
        return FeedRead("failed", ())
    return parsed


def fetch_feed(
    entry: Mapping[str, object],
    day: date,
    *,
    client: httpx.Client | None = None,
    sleep: Callable[[float], None] = time.sleep,
    clock: Callable[[], float] = time.time,
    now: datetime | None = None,
    deadline: float | None = None,
    monotonic: Callable[[], float] | None = None,
    max_bytes: int = FEED_MAX_BYTES,
) -> FeedRead:
    """Fetch and parse one RSS/Atom feed entry from the approved overlay."""
    now_dt = now or datetime.now(timezone.utc)
    gated, own = _gated_source_client(FEED_SOURCE_ID, client)
    if gated is None:
        raise SourceStopped("no_terms")

    try:
        entry_id = str(entry.get("id") or "")
        url = str(entry.get("url") or "").strip()
        if not url or not _entry_host_ok(entry, url):
            return FeedRead("failed", ())

        marker = entry_marker_name(entry_id)
        if source_halt.is_halted(marker, now_dt)[0]:
            return FeedRead("blocked", ())

        pacer = FeedPacer(FEED_LEDGER_KEY, weight=1, caller="news_gov", timeout_s=60.0, clock=clock)
        bounded = BoundedClient(gated, max_bytes=max_bytes)
        day_start, day_end = density.window(day)
        items: dict[tuple, news_parse.FeedItem] = {}
        oldest: datetime | None = None
        for page in range(1, MAX_FEED_PAGES + 1):
            _check_deadline(deadline, monotonic)
            page_url = url if page == 1 else str(httpx.URL(url).copy_merge_params({"paged": page}))
            got = _read_feed_page(bounded, page_url, pacer, marker, now_dt, sleep, max_bytes)
            if isinstance(got, FeedRead):
                # The first page decides the feed's state; a later page that fails only ends the paging.
                if page == 1:
                    return got
                break
            if got.oldest_time is None:
                break
            if oldest is not None and got.oldest_time >= oldest:
                break                      # the site ignores `paged` (same page again): no older items exist here
            oldest = got.oldest_time
            for it in got.items:
                items.setdefault((it.time, it.link, it.title), it)
            if oldest < day_start:
                day_items = tuple(it for it in items.values() if day_start <= it.time < day_end)
                return FeedRead("reached", day_items)
        return FeedRead("shallow", ())
    finally:
        if own:
            gated.close()


def fetch_forum(
    entry: Mapping[str, object],
    day: date,
    *,
    client: httpx.Client | None = None,
    sleep: Callable[[float], None] = time.sleep,
    clock: Callable[[], float] = time.time,
    now: datetime | None = None,
    deadline: float | None = None,
    monotonic: Callable[[], float] | None = None,
    page_cap: int = DISCOURSE_PAGE_CAP,
    max_bytes: int = FORUM_MAX_BYTES,
) -> ForumRead:
    """Fetch Discourse `/latest.json` pages for one approved forum entry."""
    now_dt = now or datetime.now(timezone.utc)
    gated, own = _gated_source_client(FORUM_SOURCE_ID, client)
    if gated is None:
        raise SourceStopped("no_terms")

    try:
        forum_id = str(entry.get("id") or "")
        base_url = str(entry.get("url") or "").strip().rstrip("/")
        if not base_url or not _entry_host_ok(entry, base_url):
            return ForumRead("failed", ())

        marker = entry_marker_name(forum_id)
        if source_halt.is_halted(marker, now_dt)[0]:
            return ForumRead("blocked", ())

        pacer = FeedPacer(FORUM_LEDGER_KEY, weight=1, caller="news_gov", timeout_s=60.0, clock=clock)
        bounded = BoundedClient(gated, max_bytes=max_bytes)
        day_start, day_end = density.window(day)
        seen_ids: set[int] = set()
        day_topics: list[news_parse.ForumTopic] = []

        for page_num in range(page_cap):
            _check_deadline(deadline, monotonic)
            url = f"{base_url}/latest.json" if page_num == 0 else f"{base_url}/latest.json?page={page_num}"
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
                return ForumRead("failed", ())

            if resp.status_code in (301, 308):
                target = _moved_target(resp.headers.get("location"))
                return ForumRead("moved", (), moved_to=target) if target else ForumRead("failed", ())
            if resp.status_code in (404, 410):
                return ForumRead("gone", ())
            if resp.status_code in (403, 418, 429):
                source_halt.halt(marker, now_dt, reason=f"http_{resp.status_code}")
                return ForumRead("blocked", ())
            if resp.status_code != 200:
                return ForumRead("not-reached" if page_num > 0 else "failed", ())

            try:
                obj = resp.json()
            except ValueError:
                return ForumRead("failed", ())

            parsed = news_parse.parse_discourse(obj, forum_id)
            if parsed is None:
                return ForumRead("failed", ())

            if not parsed.topics and page_num > 0:
                return ForumRead("reached", tuple(day_topics))

            reached_older = False
            for t in parsed.topics:
                if not t.pinned and t.bumped_at < day_start:
                    reached_older = True
                if day_start <= t.created_at < day_end and t.voice_ref is not None and t.id not in seen_ids:
                    seen_ids.add(t.id)
                    day_topics.append(t)

            if reached_older:
                return ForumRead("reached", tuple(day_topics))

        return ForumRead("not-reached", ())
    finally:
        if own:
            gated.close()


def fetch_hn(
    day: date,
    *,
    client: httpx.Client | None = None,
    sleep: Callable[[float], None] = time.sleep,
    clock: Callable[[], float] = time.time,
    now: datetime | None = None,
    deadline: float | None = None,
    monotonic: Callable[[], float] | None = None,
    window_cap: int = HN_WINDOW_CAP,
    max_bytes: int = HN_MAX_BYTES,
) -> HnRead:
    """Fetch one closed UTC day of Hacker News stories via Algolia half-open window bisection."""
    now_dt = now or datetime.now(timezone.utc)
    hn_host = (urlsplit(HN_URL).hostname or "").lower()
    gated, own = _gated_source_client(HN_SOURCE_ID, client, host_check=hn_host)
    if gated is None:
        raise SourceStopped("no_terms")

    try:
        if source_halt.is_halted(HN_HALT_MARKER, now_dt)[0]:
            return HnRead("not-reached", (), 0)

        pacer = LedgerPacer(HN_LEDGER_KEY, weight=1, caller="news_gov", timeout_s=60.0, clock=clock)
        bounded = BoundedClient(gated, max_bytes=max_bytes)
        day_start_dt, day_end_dt = density.window(day)
        start_ts = int(day_start_dt.timestamp())
        end_ts = int(day_end_dt.timestamp())
        mid_ts = start_ts + 12 * 3600
        queue: list[tuple[int, int]] = [(start_ts, mid_ts), (mid_ts, end_ts)]
        by_id: dict[str, news_parse.HnHit] = {}
        windows_used = 0

        while queue:
            if windows_used >= window_cap:
                return HnRead("not-reached", (), windows_used)
            a, b = queue.pop(0)
            _check_deadline(deadline, monotonic)
            try:
                resp = http_retry.get_with_retry(
                    bounded,  # type: ignore[arg-type]
                    HN_URL,
                    sleep=sleep,
                    retries=1,
                    base=1.0,
                    timeout=15.0,
                    pacer=pacer,
                    params=hn_params(a, b),
                    headers={"User-Agent": USER_AGENT},
                    retry_statuses=_RETRY_STATUSES,
                    follow_redirects=False,
                )
            except LedgerRefused:
                return HnRead("not-reached", (), windows_used)
            except (OversizedBodyError, httpx.HTTPError):
                return HnRead("failed", (), windows_used)

            windows_used += 1
            if resp.status_code in (418, 429):
                source_halt.halt(HN_HALT_MARKER, now_dt, reason=f"http_{resp.status_code}")
                return HnRead("not-reached", (), windows_used)
            if resp.status_code != 200:
                return HnRead("failed", (), windows_used)

            try:
                obj = resp.json()
            except ValueError:
                return HnRead("failed", (), windows_used)

            parsed = news_parse.parse_hn(obj)
            if parsed is None:
                return HnRead("failed", (), windows_used)

            raw_hits = obj["hits"]
            for h in parsed.hits:
                ts = int(h.created_at.timestamp())
                if not (a <= ts < b):
                    return HnRead("failed", (), windows_used)

            if parsed.nb_hits > HN_HITS_PER_PAGE or len(raw_hits) < parsed.nb_hits:
                m = (a + b) // 2
                if m <= a:
                    return HnRead("not-reached", (), windows_used)
                queue.insert(0, (m, b))
                queue.insert(0, (a, m))
                continue

            for h in parsed.hits:
                by_id.setdefault(h.object_id, h)

        return HnRead("reached", tuple(by_id.values()), windows_used)
    finally:
        if own:
            gated.close()
