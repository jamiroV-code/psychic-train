"""JSON headline sources (Phase 05b step 4; CR-P05-11, -13, PVL-05b-8). Pattern: `status_incidents.SHAPES`.

`gdelt-crypto` (GDELT DOC 2.0 artlist, lane `publisher`), `github-advisories` (GitHub reviewed advisories,
`protocol`), `snapshot-governance` (Snapshot GraphQL proposals of the owner's reviewed spaces, `protocol`) and
`sec-submissions` (EDGAR submissions per CIK, `official`; no job until the owner names CIKs, Q-B10). Requests go
through `headlines_feeds.gated_fetch` (gate, ledger, size cap, report in `finally`). One shape function per source
projects an allow-list: title, link, time, the source's own tag (package, space, domain) and, for Snapshot, its
state and voting window. Ratings (`severity`, `cvss`, `scores`, tone), descriptions and bodies are never read. A body
without the recorded shape is `unexpected_format` with cause `feed-format`. GDELT answers a window without a match
with `{}` (an empty result) and may carry raw control characters inside titles (read, not rejected).
"""
from __future__ import annotations

import json
import logging
from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime, timezone

import httpx

from api.data.pair_trading import announcements_bybit as ab
from api.data.pair_trading import budget, headline_store
from api.data.pair_trading import headlines_feeds as hf
from api.data.pair_trading import headlines_xml as hx

log = logging.getLogger(__name__)
FORMAT = hx.FORMAT
GDELT_QUERY = ('(bitcoin OR ethereum OR crypto OR cryptocurrency OR stablecoin OR "crypto exchange") '
               "sourcelang:english")                                     # Q-B5
RATE_LIMIT_TEXT = b"please limit requests"                              # GDELT's throttle notice, sent on HTTP 200
# GDELT refuses a 15-minute window with HTTP 200 and the text "Timespan is too short." (checked from the owner PC on
# 19-12-26), so every run with "15min" was rejected; "60min" was accepted but empty and "1d" returned articles (its
# index lags), so the window is one day. Items repeat across runs; `headline_store.append` is idempotent on `id`.
GDELT_TIMESPAN = "1d"
GDELT_TIMEOUT_S = 45.0          # accepted answers took 10 to 25 s, past the shared 20 s client timeout
TIMESPAN_TEXT = b"timespan is too short"
# Owner final list 2026-12-09 (Q-B4); ethena, ether-fi, morpho, mantle approved 2026-12-17 (data tracks T-2).
SPACES = ("aave.eth", "uniswapgovernance.eth", "arbitrumfoundation.eth",
          "ethenagovernance.eth", "etherfi-dao.eth", "morpho.eth", "bitdao.eth")
CIKS: tuple[str, ...] = ()                                               # Q-B10: none named yet
# One request per space and run (data tracks T-2, D-T-4): the 50 newest proposals of that space, so a busy space never
# pushes another space's proposals out of a shared page.
SNAPSHOT_QUERY = ("query($space: String) { proposals(first: 50, where: {space: $space}, orderBy: \"created\", "
                  "orderDirection: desc) { id title space { id } created start end state link } }")
SNAPSHOT_ID = "snapshot-governance"


@dataclass(frozen=True)
class JsonSource:
    host: str
    lane: str
    label: str
    url: str
    method: str = "GET"


SOURCES: dict[str, JsonSource] = {
    "gdelt-crypto": JsonSource("api.gdeltproject.org", "publisher", "GDELT",
                               "https://api.gdeltproject.org/api/v2/doc/doc"),
    "github-advisories": JsonSource("api.github.com", "protocol", "GitHub security advisories",
                                    "https://api.github.com/advisories"),
    "snapshot-governance": JsonSource("hub.snapshot.org", "protocol", "Snapshot governance",
                                      "https://hub.snapshot.org/graphql", "POST"),
    "sec-submissions": JsonSource("data.sec.gov", "official", "SEC submissions",
                                  "https://data.sec.gov/submissions/CIK{cik}.json"),
}


def _epoch(v) -> str | None:
    if isinstance(v, bool) or not isinstance(v, int) or v <= 0:
        return None
    return hx.iso(datetime.fromtimestamp(v, tz=timezone.utc))


def _rec(title, url, published, tags, **extra) -> dict | None:
    t, u = hx.title(title if isinstance(title, str) else ""), hx.http_url(url)
    if not (t and u and published):
        return None
    return {"title": t, "url": u, "published_at": published, "source_tags": [s for s in tags if s], **extra}


def _gdelt(body) -> list[dict] | None:
    if body == {}:                                  # GDELT's answer for a window without a match
        return []
    arts = body.get("articles") if isinstance(body, dict) else None
    if not isinstance(arts, list):
        return None
    out = []
    for a in arts:
        if not isinstance(a, dict):
            return None
        try:
            seen = hx.iso(datetime.strptime(str(a.get("seendate")), "%Y%m%dT%H%M%SZ").replace(tzinfo=timezone.utc))
        except ValueError:
            seen = None
        dom = a.get("domain") if isinstance(a.get("domain"), str) else ""
        r = _rec(a.get("title"), a.get("url"), seen, [], domain=hx.text(dom))
        if r:
            out.append(r)
    return out


def _advisories(body) -> list[dict] | None:
    if not isinstance(body, list):
        return None
    out = []
    for a in body:
        if not isinstance(a, dict):
            return None
        pkgs = [((v.get("package") or {}).get("name")) for v in a.get("vulnerabilities") or [] if isinstance(v, dict)]
        r = _rec(a.get("summary"), a.get("html_url"), hx.rfc3339(a.get("published_at")),
                 [p for p in pkgs if isinstance(p, str)])
        if r:
            out.append(r)
    return out


def _snapshot(body) -> list[dict] | None:
    props = (body.get("data") or {}).get("proposals") if isinstance(body, dict) else None
    if not isinstance(props, list):
        return None
    out = []
    for p in props:
        if not isinstance(p, dict):
            return None
        space = (p.get("space") or {}).get("id") if isinstance(p.get("space"), dict) else None
        state = p.get("state") if isinstance(p.get("state"), str) else None
        r = _rec(p.get("title"), p.get("link"), _epoch(p.get("created")), [space if isinstance(space, str) else ""],
                 source_state=state, starts_at=_epoch(p.get("start")), ends_at=_epoch(p.get("end")))
        if r:
            out.append(r)
    return out


def _submissions(body) -> list[dict] | None:
    recent = ((body.get("filings") or {}).get("recent")) if isinstance(body, dict) else None
    if not isinstance(recent, dict):
        return None
    cols = [recent.get(k) for k in ("accessionNumber", "form", "filingDate", "primaryDocument")]
    if not all(isinstance(c, list) for c in cols) or len({len(c) for c in cols}) != 1:
        return None
    cik, name = str(body.get("cik", "")).lstrip("0"), hx.text(str(body.get("name") or ""))
    out = []
    for acc, form, day, doc in zip(*cols):
        url = f"https://www.sec.gov/Archives/edgar/data/{cik}/{str(acc).replace('-', '')}/{doc}"
        r = _rec(f"{name}: {form}", url, hx.rfc3339(f"{day}T00:00:00+00:00"), [])
        if r:
            out.append(r)
    return out


SHAPES: dict[str, Callable] = {"gdelt-crypto": _gdelt, "github-advisories": _advisories,
                               "snapshot-governance": _snapshot, "sec-submissions": _submissions}


def _request(source_id: str) -> tuple[str, dict, dict | None]:
    src = SOURCES[source_id]
    if source_id == "gdelt-crypto":
        q = httpx.QueryParams({"query": GDELT_QUERY, "mode": "artlist", "format": "json", "maxrecords": "75",
                               "timespan": GDELT_TIMESPAN, "sort": "datedesc"})
        return f"{src.url}?{q}", {"Accept": "application/json"}, None
    if source_id == "github-advisories":
        q = httpx.QueryParams({"type": "reviewed", "sort": "published", "direction": "desc", "per_page": "50"})
        return f"{src.url}?{q}", {"Accept": "application/vnd.github+json"}, None
    raise KeyError(source_id)


def snapshot_burst(count: int | None = None) -> int:
    """Spaces one run reads (the per-run burst rule, note per-run-burst-vs-share 09-12-26): every space while they
    fit the host's main-window share minus one slot of headroom, else `share - 1` (at least 1) in rotation from a
    persisted cursor. One run then never waits past the acquire timeout, and a full rotation over all spaces takes
    ceil(spaces / burst) runs. `count`: the number of spaces (default `SPACES`)."""
    count = len(SPACES) if count is None else count
    row = budget.load_shares().get(SOURCES[SNAPSHOT_ID].host)
    cap = max(1, row.windows[0].share - 1) if row else count
    return min(count, cap)


def fetch_snapshot(ctx, spaces: tuple[str, ...], *,
                   client_factory: Callable[[], httpx.Client] | None = None) -> hf.FeedResult:
    """`spaces` in order from the cursor; a halt, rate limit or budget refusal stops the rest and the next run
    resumes at that space. Records of spaces read before a failure are kept, as for the rotating feeds. The cursor
    is written only when the spaces do not all fit one run."""
    src, total, n = SOURCES[SNAPSHOT_ID], len(spaces), snapshot_burst(len(spaces))
    start = headline_store.read_cursor(SNAPSHOT_ID) % total if n < total else 0
    out = hf.FeedResult(True, "", 0)
    done = 0
    for i in ((start + k) % total for k in range(n)):
        got = hf.gated_fetch(ctx, SNAPSHOT_ID, src.host, src.url, method=src.method,
                             headers={"Accept": "application/json"},
                             json_body={"query": SNAPSHOT_QUERY, "variables": {"space": spaces[i]}},
                             client_factory=client_factory)
        out.requests += got.requests
        out.status = got.status
        if not got.ok:
            out.ok, out.reason, out.cause = False, out.reason or got.reason, out.cause or got.cause
            out.format_failed = out.format_failed or bool(got.cause)
            out.retry_after_s = hf._retry_after(got.headers)
            if got.reason in hf.STOP_REASONS:
                break
            done += 1
            continue
        done += 1
        try:
            records = _snapshot(json.loads(got.body or b"", strict=False))
        except ValueError:
            records = None
        if records is None:
            log.warning("headlines: %s body rejected (%s)", SNAPSHOT_ID, FORMAT)
            out.ok, out.reason, out.format_failed, out.cause = False, out.reason or hf.REJECTED, True, FORMAT
            continue
        out.records += records
    cursor = (start + done) % total if n < total else 0
    if cursor != start:
        headline_store.write_validators(SNAPSHOT_ID, {}, cursor)
    return out


def fetch(ctx, source_id: str, *, client_factory: Callable[[], httpx.Client] | None = None) -> hf.FeedResult:
    if source_id == SNAPSHOT_ID:
        return fetch_snapshot(ctx, SPACES, client_factory=client_factory)
    src = SOURCES[source_id]
    url, headers, body = _request(source_id)
    if client_factory is None and source_id == "gdelt-crypto":
        client_factory = lambda: httpx.Client(timeout=GDELT_TIMEOUT_S, follow_redirects=False)  # noqa: E731
    got = hf.gated_fetch(ctx, source_id, src.host, url, method=src.method, headers=headers, json_body=body,
                         client_factory=client_factory)
    if not got.ok:
        return hf.FeedResult(False, got.reason, got.requests, cause=got.cause, format_failed=bool(got.cause),
                             status=got.status, retry_after_s=hf._retry_after(got.headers))
    try:
        doc = json.loads(got.body or b"", strict=False)
    except ValueError:
        if source_id == "gdelt-crypto" and RATE_LIMIT_TEXT in (got.body or b"").lower():
            log.warning("headlines: %s rate-limit notice on HTTP %s", source_id, got.status)
            return hf.FeedResult(False, ab.RATE_LIMITED, got.requests, status=got.status)
        if source_id == "gdelt-crypto" and TIMESPAN_TEXT in (got.body or b"").lower():
            log.warning("headlines: %s refused the query window (%s)", source_id, GDELT_TIMESPAN)
        doc = None
    try:
        records = None if doc is None else SHAPES[source_id](doc)
    except ValueError:
        records = None
    if records is None:
        log.warning("headlines: %s body rejected (%s)", source_id, FORMAT)
        return hf.FeedResult(False, hf.REJECTED, got.requests, format_failed=True, cause=FORMAT, status=got.status)
    return hf.FeedResult(True, "", got.requests, records, status=got.status)


__all__ = ["CIKS", "SHAPES", "SNAPSHOT_ID", "SOURCES", "SPACES", "JsonSource", "fetch", "fetch_snapshot",
           "snapshot_burst"]
