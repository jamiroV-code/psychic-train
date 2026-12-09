"""XML feed adapters (Phase 05b step 3; CR-P05-10, -11, -13, -15, -17).

Nine sources: SEC press releases and current 8-K/S-1 filings, Fed press releases and speeches, CFTC press, BLS
latest, ECB press (lane `official`), rekt.news (`publisher`) and GitHub releases of the owner's 10 repos
(`protocol`). Every request (`gated_fetch`, shared with `headlines_json`): `ctx.permits` -> `sources.gated_client`
-> `ctx.ledger.acquire` (a refusal sends nothing) -> one streamed request capped at `MAX_FEED_BYTES` ->
`ctx.ledger.report` in a `finally` (403/429 halt the host). SEC, BLS and CFTC screen undeclared clients: the request
carries the `SEC_EDGAR_USER_AGENT` value, read at call time and never stored, logged or returned; a missing value
sends nothing. Conditional GET with the stored `ETag` / `Last-Modified` (a 304 parses nothing). Metadata only
(CR-P05-13): title, link, time and the feed's own categories (`source_tags`, tagging only).
"""
from __future__ import annotations

import logging
import os
from collections.abc import Callable
from dataclasses import dataclass, field

import httpx

from api.data.pair_trading import announcements_bybit as ab
from api.data.pair_trading import budget, headline_store, sources
from api.data.pair_trading import headlines_xml as hx

log = logging.getLogger(__name__)
UA_ENV = "SEC_EDGAR_USER_AGENT"
UA_MISSING = "user-agent-missing"
UA_HOSTS = frozenset({"www.sec.gov", "data.sec.gov", "www.bls.gov", "www.cftc.gov"})   # CFTC: D-P05b-3
STOP_REASONS = (ab.HALTED, ab.RATE_LIMITED, ab.BUDGET_EXHAUSTED)
REPOS = ("bitcoin/bitcoin", "ethereum/go-ethereum", "anza-xyz/agave", "OffchainLabs/nitro", "MystenLabs/sui",
         "near/nearcore", "ava-labs/avalanchego", "IntersectMBO/cardano-node", "paritytech/polkadot-sdk",
         "smartcontractkit/chainlink")                                   # owner final list 2026-12-09 (Q-B3)
_EDGAR = "https://www.sec.gov/cgi-bin/browse-edgar?action=getcurrent&type={}&count=40&output=atom"


@dataclass(frozen=True)
class Feed:
    host: str
    lane: str
    label: str
    urls: tuple[str, ...]
    tags: tuple[str, ...] = ()                   # per-url source tag (GitHub repo); empty = the feed's categories

    @property
    def needs_ua(self) -> bool:
        return self.host in UA_HOSTS


FEEDS: dict[str, Feed] = {
    "sec-press": Feed("www.sec.gov", "official", "SEC press releases",
                      ("https://www.sec.gov/news/pressreleases.rss",)),
    "sec-filings": Feed("www.sec.gov", "official", "SEC filings (8-K, S-1)",
                        (_EDGAR.format("8-K"), _EDGAR.format("S-1"))),
    "fed-press": Feed("www.federalreserve.gov", "official", "Federal Reserve Board press releases",
                      ("https://www.federalreserve.gov/feeds/press_all.xml",)),
    "fed-speeches": Feed("www.federalreserve.gov", "official", "Federal Reserve Board speeches",
                         ("https://www.federalreserve.gov/feeds/speeches.xml",)),
    "cftc-press": Feed("www.cftc.gov", "official", "CFTC press releases",
                       ("https://www.cftc.gov/RSS/RSSGP/rssgp.xml",)),
    "bls-latest": Feed("www.bls.gov", "official", "BLS latest releases",
                       ("https://www.bls.gov/feed/bls_latest.rss",)),
    "ecb-press": Feed("www.ecb.europa.eu", "official", "ECB press", ("https://www.ecb.europa.eu/rss/press.html",)),
    "rekt-news": Feed("rekt.news", "publisher", "rekt.news", ("https://rekt.news/rss/feed.xml",)),
    "github-releases": Feed("github.com", "protocol", "GitHub releases",
                            tuple(f"https://github.com/{r}/releases.atom" for r in REPOS), REPOS),
}
RECORD_FIELDS = ("title", "url", "published_at", "source_tags")


@dataclass(frozen=True)
class Got:
    ok: bool
    reason: str
    requests: int
    status: int = 0
    body: bytes | None = None
    headers: dict = field(default_factory=dict)
    cause: str = ""                              # module cause constant (marker file, log, tests); never shown


@dataclass
class FeedResult:
    ok: bool
    reason: str
    requests: int
    records: list[dict] = field(default_factory=list)
    format_failed: bool = False
    cause: str = ""
    status: int = 0
    retry_after_s: int | None = None


def _new_client() -> httpx.Client:
    return httpx.Client(timeout=ab.TIMEOUT_S, follow_redirects=False)


def _read_capped(r: httpx.Response) -> bytes:
    cl = r.headers.get("content-length")
    if cl and cl.isdigit():
        hx.check_size(int(cl))
    buf = bytearray()
    for chunk in r.iter_bytes():
        buf += chunk
        hx.check_size(len(buf))
    return bytes(buf)


def _retry_after(headers) -> int | None:
    v = headers.get("retry-after") if headers is not None else None
    return int(v) if isinstance(v, str) and v.strip().isdigit() else None


def gated_fetch(ctx, source_id: str, host: str, url: str, *, method: str = "GET", headers: dict | None = None,
                json_body: dict | None = None,
                client_factory: Callable[[], httpx.Client] | None = None) -> Got:
    """One gated, budgeted, size-capped request returning raw bytes (callers parse)."""
    if not ctx.permits(source_id, "collect"):
        return Got(False, ab.NOT_APPROVED, 0)
    h = dict(headers or {})
    if host in UA_HOSTS:
        ua = os.environ.get(UA_ENV, "").strip()
        if not ua:
            log.warning("headlines: %s sends nothing (%s)", source_id, UA_MISSING)
            return Got(False, ab.FORMAT, 0, cause=UA_MISSING)
        h["User-Agent"] = ua
    client = sources.gated_client(source_id, "collect", client_factory or _new_client)
    if client is None:
        return Got(False, ab.NOT_APPROVED, 0)
    with client:
        grant = ctx.ledger.acquire(host, 1, caller=source_id, timeout_s=ab.ACQUIRE_TIMEOUT_S, clock=ctx.clock,
                                   sleep=ctx.sleep)
        if isinstance(grant, budget.Refused):
            return Got(False, ab.HALTED if grant.reason == "halted" else ab.BUDGET_EXHAUSTED, 0)
        status = 0
        try:
            with client.stream(method, url, headers=h, json=json_body) as r:
                status = r.status_code
                kept = {k: r.headers[k] for k in ("etag", "last-modified", "retry-after") if k in r.headers}
                if status == 304:
                    return Got(True, "", 1, status, None, kept)
                if status == 403:
                    return Got(False, ab.HALTED, 1, status, None, kept)
                if status == 429:
                    return Got(False, ab.RATE_LIMITED, 1, status, None, kept)
                if status >= 400:
                    return Got(False, ab.HTTP_5XX if status >= 500 else ab.HTTP_4XX, 1, status, None, kept)
                try:
                    body = _read_capped(r)
                except hx.FeedRejected as exc:
                    log.warning("headlines: %s body rejected (%s)", source_id, exc.cause)
                    return Got(False, ab.FORMAT, 1, status, None, kept, exc.cause)
                return Got(True, "", 1, status, body, kept)
        except httpx.TimeoutException:
            return Got(False, ab.TIMED_OUT, 1)
        except httpx.HTTPError:
            return Got(False, ab.NETWORK_ERROR, 1)
        finally:
            ctx.ledger.report(host, used_weight_header=None, status=status, clock=ctx.clock)


def _conditional(v: dict | None) -> dict:
    v = v or {}
    out = {}
    if v.get("etag"):
        out["If-None-Match"] = v["etag"]
    if v.get("last_modified"):
        out["If-Modified-Since"] = v["last_modified"]
    return out


def per_run(feed: Feed) -> int:
    """Urls one run reads. Rule: a feed whose url count fits its host's main-window share reads every url; a
    larger one reads `share - 1` (at least 1, one slot left for other callers) in rotation from a persisted
    cursor, so a run never waits past the acquire timeout and every url is read every ceil(urls / that) runs."""
    row = budget.load_shares().get(feed.host)
    share = row.windows[0].share if row else len(feed.urls)
    return len(feed.urls) if len(feed.urls) <= share else max(1, share - 1)


def fetch(ctx, source_id: str, *, client_factory: Callable[[], httpx.Client] | None = None) -> FeedResult:
    """The source's urls in order (a rotating slice for a feed larger than its share, `per_run`); a halt, rate
    limit or budget refusal stops the rest and the cursor resumes at that url next run. Records of urls read
    before a failure are kept (the job stores them and still reports the failure); reading the whole slice is ok."""
    feed = FEEDS[source_id]
    validators = headline_store.read_validators(source_id)
    total, n = len(feed.urls), per_run(feed)
    start = headline_store.read_cursor(source_id) % total if n < total else 0
    out = FeedResult(True, "", 0)
    changed = False
    done = 0
    for i in ((start + k) % total for k in range(n)):
        url = feed.urls[i]
        got = gated_fetch(ctx, source_id, feed.host, url, headers=_conditional(validators.get(url)),
                          client_factory=client_factory)
        out.requests += got.requests
        out.status = got.status
        if not got.ok:
            out.ok, out.reason, out.cause = False, out.reason or got.reason, out.cause or got.cause
            out.format_failed = out.format_failed or bool(got.cause and got.cause != UA_MISSING)
            out.retry_after_s = _retry_after(got.headers)
            if got.reason in STOP_REASONS or got.cause == UA_MISSING:
                break
            done += 1
            continue
        done += 1
        if got.body is None:                                   # 304: nothing parsed, validators kept
            continue
        try:
            recs = hx.parse(got.body)
        except hx.FeedRejected as exc:
            log.warning("headlines: %s body rejected (%s)", source_id, exc.cause)
            out.ok, out.reason, out.format_failed = False, out.reason or ab.FORMAT, True
            out.cause = out.cause or exc.cause
            continue
        tag = [feed.tags[i]] if feed.tags else None
        out.records += [{"title": r["title"], "url": r["url"], "published_at": r["published_at"],
                         "source_tags": tag if tag is not None else r["category"]} for r in recs]
        v = {k: got.headers[h] for k, h in (("etag", "etag"), ("last_modified", "last-modified"))
             if got.headers.get(h)}
        if v:
            validators[url] = v
            changed = True
    cursor = (start + done) % total if n < total else 0
    if changed or cursor != start:
        headline_store.write_validators(source_id, validators, cursor)
    return out


__all__ = ["FEEDS", "REPOS", "UA_ENV", "UA_MISSING", "Feed", "FeedResult", "Got", "fetch", "gated_fetch", "per_run"]
