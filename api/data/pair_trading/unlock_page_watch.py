"""Cited-page watcher (Phase 06 Stage 1, S1-E1; decision 18; source `unlock-page-watch`).

Records only whether each project page cited by an effective curated entry changed: per URL the outcome, HTTP
status, `ETag`, `Last-Modified`, a body fingerprint (GET only) with its `hash_kind`, byte count and fetch time. The
fingerprint (REF 12.1, CR-P06-WATCH-TEXT) is SHA-256 of the visible text for HTML (`script`, `style`, `noscript`,
`template` contents and comments dropped, whitespace collapsed), of the whitespace-collapsed text for other text
types (`text/*`, JSON, XML, TOML), else of the raw bytes. Text is decoded with the header's charset; without one,
by a UTF-8/UTF-16 BOM, else strict UTF-8, else latin-1 (distinct bytes stay distinct; the kind never flips with the
bytes). A body is held in memory only for the hash and dropped; neither the body nor its text is ever written or
logged. A check whose `hash_kind` differs from the newest earlier hashed record's (or follows one without
`hash_kind`) is a baseline: no review item, check 1 of the varies rule.

Rules: robots.txt per host per run under RFC 9309 (product token `justowling-unlock-watch`, else `*`; longest
match wins, `Allow` wins a tie, `*` and `$`; 2xx parsed, 4xx no restriction, 5xx or unreachable everything
disallowed); the fixed User-Agent with no contact (owner item 5, 2026-11-18); one host at a time, one request at a
time, at least 10 s apart (or the host's `Crawl-delay`), at most 30 URLs per host per run (oldest-checked first),
a 30-minute stop; 401/403/429/503 or `cf-mitigated: challenge` = `refused`, no retry, the host's other URLs
`skipped-host-refused`; redirects followed by hand, at most 5, only inside approved hosts and only where robots
allow. A header change confirmed by an unchanged hash is `metadata-changed` and raises nothing. A URL on the owner's
manual re-check list (`manual_recheck` in this source's registry row) gets no request and a `manual-recheck`
record; once delisted, its next check is a baseline.
"""
from __future__ import annotations

import hashlib
import json
import re
import time
from dataclasses import asdict, dataclass, field
from datetime import date, datetime, timezone
from html.parser import HTMLParser
from itertools import takewhile
from urllib.parse import urljoin, urlsplit

import httpx

from api.data.pair_trading import sources
from api.data.pair_trading.unlock_schedules import CitedUrl, CuratedSet, cited_urls, normalize_url

SOURCE_ID = "unlock-page-watch"
PRODUCT = "justowling-unlock-watch"
USER_AGENT = "justowling-unlock-watch/1.0"
MIN_GAP_S = 10.0
MAX_URLS_PER_HOST = 30
MAX_RUN_S = 30 * 60
MAX_BYTES = 10 * 1024 * 1024
ROBOTS_BYTES = 500 * 1024
MAX_REDIRECTS = 5
TIMEOUT_S = 20.0
REFUSED = {401, 403, 429, 503}
VARIES_AFTER = 3                                # changed checks with unchanged validators before `content-varies`
HASH_VISIBLE = "visible-text-v1"
HASH_RAW = "raw-bytes"
HASH_KINDS = (HASH_VISIBLE, HASH_RAW)           # an earlier record outside these (none: before the fix) is no base
_HIDDEN = {"script", "style", "noscript", "template"}
_HTML_TYPES = {"text/html", "application/xhtml+xml"}
_TEXT_TYPES = {"application/json", "application/xml", "application/toml"}
_WS = re.compile(r"\s+")


@dataclass(frozen=True)
class PageRecord:
    url: str
    host: str
    outcome: str
    status: int | None
    etag: str | None
    last_modified: str | None
    sha256: str | None
    bytes: int | None
    fetched_at: str | None
    hash_kind: str | None = None                # "visible-text-v1" | "raw-bytes"; None without a body hash


@dataclass(frozen=True)
class ReviewItem:
    url: str
    kind: str                                   # content-changed | status-changed | validators-changed |
    earlier: dict | None                        # content-varies-each-fetch
    later: dict
    citations: list = field(default_factory=list)


def record_doc(r: PageRecord) -> dict:
    return asdict(r)


def record_from(doc: dict) -> PageRecord:
    return PageRecord(**{k: doc.get(k) for k in PageRecord.__dataclass_fields__})


# --- body fingerprint ----------------------------------------------------------------------------------------------

class _VisibleText(HTMLParser):
    """Text nodes in document order outside `script`/`style`/`noscript`/`template`; comments are never reported."""

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.hidden = 0
        self.parts: list[str] = []

    def handle_starttag(self, tag, attrs):
        if tag in _HIDDEN:
            self.hidden += 1

    def handle_endtag(self, tag):
        if tag in _HIDDEN and self.hidden:
            self.hidden -= 1

    def handle_data(self, data):
        if not self.hidden:
            self.parts.append(data)


def _decode(body: bytes, content_type: str) -> str:
    """Text of a body: the header's charset (undecodable bytes replaced); without one (or an unknown one) a UTF-8 or
    UTF-16 BOM, else strict UTF-8, else latin-1. latin-1 never fails and maps each byte to its own character, so a
    non-UTF-8 page without a charset keeps `visible-text-v1` and a change in its non-ASCII bytes still changes the
    hash (the kind must not flip with the bytes, or that day would be a silent baseline)."""
    m = re.search(r"charset\s*=\s*[\"']?([\w.:-]+)", content_type, re.I)
    if m:
        try:
            return body.decode(m.group(1), "replace")
        except LookupError:
            pass
    if body.startswith(b"\xef\xbb\xbf"):
        codec = "utf-8-sig"
    elif body.startswith((b"\xff\xfe", b"\xfe\xff")):
        codec = "utf-16"
    else:
        codec = "utf-8"
    try:
        return body.decode(codec)
    except UnicodeDecodeError:
        return body.decode("latin-1")


def fingerprint(body: bytes, content_type: str | None) -> tuple[str, str]:
    """`(sha256 hex, hash_kind)` of a decoded body; nothing of the body or its text is kept."""
    ctype = content_type or ""
    mime = ctype.split(";")[0].strip().lower()
    is_html = mime in _HTML_TYPES
    if not (is_html or mime.startswith("text/") or mime in _TEXT_TYPES or mime.endswith(("+json", "+xml"))):
        return hashlib.sha256(body).hexdigest(), HASH_RAW
    text = _decode(body, ctype)
    if is_html:
        p = _VisibleText()
        p.feed(text)
        p.close()
        text = "".join(p.parts)
    return hashlib.sha256(_WS.sub(" ", text).strip().encode("utf-8")).hexdigest(), HASH_VISIBLE


# --- robots (RFC 9309) ---------------------------------------------------------------------------------------------

def _pattern(rule: str) -> re.Pattern:
    anchored = rule.endswith("$")
    body = rule[:-1] if anchored else rule
    return re.compile("".join(".*" if ch == "*" else re.escape(ch) for ch in body) + ("$" if anchored else ""))


@dataclass
class Robots:
    rules: list[tuple[bool, str]]               # (allow, path pattern) of the selected group(s)
    crawl_delay: float | None = None
    disallow_all: bool = False

    @classmethod
    def parse(cls, text: str) -> "Robots":
        groups: list[dict] = []
        current: dict | None = None
        last_was_agent = False
        for line in text.splitlines():
            line = line.split("#", 1)[0].strip()
            if ":" not in line:
                continue
            key, value = (s.strip() for s in line.split(":", 1))
            key = key.lower()
            if key == "user-agent":
                if current is None or not last_was_agent:
                    current = {"agents": [], "rules": [], "delay": None}
                    groups.append(current)
                current["agents"].append(value.lower())
                last_was_agent = True
                continue
            last_was_agent = False
            if current is None:
                continue
            if key in ("allow", "disallow"):
                if value:
                    current["rules"].append((key == "allow", value))
            elif key == "crawl-delay":
                try:
                    current["delay"] = float(value)
                except ValueError:
                    pass
        own = [g for g in groups if PRODUCT in g["agents"]]
        chosen = own or [g for g in groups if "*" in g["agents"]]
        rules = [r for g in chosen for r in g["rules"]]
        delays = [g["delay"] for g in chosen if g["delay"] is not None]
        return cls(rules, max(delays) if delays else None)

    def allowed(self, path: str) -> bool:
        if self.disallow_all:
            return False
        if path == "/robots.txt":
            return True
        best: tuple[int, bool] | None = None
        for allow, rule in self.rules:
            if _pattern(rule).match(path):
                cand = (len(rule), allow)
                if best is None or cand[0] > best[0] or (cand[0] == best[0] and allow):
                    best = cand
        return True if best is None else best[1]


def _path(url: str) -> str:
    p = urlsplit(url)
    return (p.path or "/") + (f"?{p.query}" if p.query else "")


# --- planning ------------------------------------------------------------------------------------------------------

def _skip(u: CitedUrl, outcome: str) -> PageRecord:
    return PageRecord(u.url, u.host, outcome, None, None, None, None, None, None)


MANUAL = "manual-recheck"                       # owner-listed URL: no request, the curation batch re-checks it
MANUAL_KEY = "manual_recheck"                   # list in the `unlock-page-watch` row of `sources.json`


def manual_recheck() -> dict[str, dict]:
    """Normalised URL -> entry of the owner's manual re-check list (`url`, `reason`, `decided_on` YYYY-MM-DD,
    `record_ref`), read from this source's row in the registry file at call time. A malformed entry raises
    `ValueError` naming the list; an absent list is empty."""
    doc = json.loads(sources.path().read_text(encoding="utf-8"))
    row = next((r for r in doc.get("sources", []) if isinstance(r, dict) and r.get("id") == SOURCE_ID), {})
    entries = row.get(MANUAL_KEY, [])
    if not isinstance(entries, list):
        raise ValueError(f"{SOURCE_ID}.{MANUAL_KEY} must be a list")
    out: dict[str, dict] = {}
    for i, e in enumerate(entries):
        where = f"{SOURCE_ID}.{MANUAL_KEY}[{i}]"
        norm = normalize_url(e.get("url")) if isinstance(e, dict) and isinstance(e.get("url"), str) else None
        if norm is None:
            raise ValueError(f"{where}: url must be an https URL")
        for key in ("reason", "record_ref"):
            if not isinstance(e.get(key), str) or not e[key].strip():
                raise ValueError(f"{where}: {key} must be a non-empty string")
        try:
            date.fromisoformat(e.get("decided_on"))
        except (TypeError, ValueError) as exc:
            raise ValueError(f"{where}: decided_on must be YYYY-MM-DD") from exc
        out[norm[0]] = e
    return out


def plan_rows(rows: list[CitedUrl], approved_hosts, manual=()) -> tuple[list[CitedUrl], list[PageRecord]]:
    """Watchable URLs (one row per URL; effective if any citing entry is), the owner's manual re-check URLs among
    them (`manual-recheck`, no request) and the `host-not-approved` ones."""
    hosts = set(approved_hosts)
    effective: dict[str, CitedUrl] = {}
    for u in rows:
        if u.effective and u.host in hosts and u.url not in effective:
            effective[u.url] = u
    skipped = [_skip(u, MANUAL) for url, u in effective.items() if url in manual]
    seen = set(effective)
    for u in rows:
        if u.url not in seen:
            seen.add(u.url)
            skipped.append(_skip(u, "host-not-approved"))
    return [u for url, u in effective.items() if url not in manual], skipped


def plan(curated: CuratedSet, approved_hosts) -> list[CitedUrl]:
    return plan_rows(cited_urls(curated), approved_hosts)[0]


def citations(rows: list[CitedUrl]) -> dict[str, list]:
    out: dict[str, list] = {}
    for u in rows:
        out.setdefault(u.url, []).append((u.coin_id, u.event_ids))
    return out


# --- checking ------------------------------------------------------------------------------------------------------

def _new_client() -> httpx.Client:
    return httpx.Client(timeout=TIMEOUT_S, follow_redirects=False)


class _Stop(Exception):
    def __init__(self, outcome: str):
        self.outcome = outcome


class Pacers:
    """One pacer per host for a whole run (created by the caller, shared by every `check_host` call): the clock time
    of the host's last request and its gap. A redirect to another approved host is paced as that host."""

    def __init__(self):
        self.last: dict[str, float] = {}
        self.gap: dict[str, float] = {}


class _Host:
    def __init__(self, client, clock, sleep, deadline, pacers: Pacers):
        self.client, self.clock, self.sleep, self.deadline, self.pacers = client, clock, sleep, deadline, pacers

    def wait(self, host: str) -> None:
        """Wait for `host`'s pacer, then mark the request time."""
        now = self.clock()
        last = self.pacers.last.get(host)
        at = now if last is None else max(now, last + self.pacers.gap.get(host, MIN_GAP_S))
        if self.deadline is not None and at >= self.deadline:
            raise _Stop("deferred")
        if at > now:
            self.sleep(at - now)
        self.pacers.last[host] = self.clock()

    def send(self, method: str, url: str):
        """One request: `(status, headers, sha256, hash_kind, bytes, too_large)`; the body is fingerprinted and
        dropped."""
        self.wait(urlsplit(url).hostname or "")
        headers = {"User-Agent": USER_AGENT}
        with self.client.stream(method, url, headers=headers, follow_redirects=False) as resp:
            if method == "HEAD" or not (200 <= resp.status_code < 300):
                return resp.status_code, resp.headers, None, None, None, False
            buf, n = bytearray(), 0
            for chunk in resp.iter_bytes():
                n += len(chunk)
                if n > MAX_BYTES:
                    return resp.status_code, resp.headers, None, None, n, True
                buf += chunk
            sha, kind = fingerprint(bytes(buf), resp.headers.get("content-type"))
            return resp.status_code, resp.headers, sha, kind, n, False


def _robots(host_io: _Host, host: str) -> Robots:
    url = f"https://{host}/robots.txt"
    try:
        for _ in range(MAX_REDIRECTS + 1):
            host_io.wait(host)
            with host_io.client.stream("GET", url, headers={"User-Agent": USER_AGENT},
                                       follow_redirects=False) as resp:
                if resp.status_code in (301, 302, 303, 307, 308) and resp.headers.get("location"):
                    nxt = urljoin(url, resp.headers["location"])
                    if urlsplit(nxt).hostname != host:
                        return Robots([], disallow_all=True)
                    url = nxt
                    continue
                if 200 <= resp.status_code < 300:
                    buf = b""
                    for chunk in resp.iter_bytes():
                        buf += chunk
                        if len(buf) >= ROBOTS_BYTES:
                            break
                    return Robots.parse(buf[:ROBOTS_BYTES].decode("utf-8", "replace"))
                if 400 <= resp.status_code < 500:
                    return Robots([])
                return Robots([], disallow_all=True)
        return Robots([], disallow_all=True)
    except _Stop:
        raise
    except Exception:  # noqa: BLE001 - unreachable or timed out: everything disallowed this run
        return Robots([], disallow_all=True)


def _refusal(status: int, headers) -> bool:
    return status in REFUSED or (headers.get("cf-mitigated") or "").lower() == "challenge"


def _since_manual(history: list[PageRecord]) -> list[PageRecord]:
    """Records newer than the newest `manual-recheck` one: after a listing is removed the next check is a baseline
    (no stale hash, status or validators from before the listing is compared)."""
    cut = next((i for i, r in enumerate(history) if r.outcome == MANUAL), None)
    return history if cut is None else history[:cut]


def _hashed(history: list[PageRecord]) -> list[PageRecord]:
    return [r for r in history if r.sha256]


def _base(history: list[PageRecord]) -> PageRecord | None:
    """The newest hashed record, if its `hash_kind` is a current one; else `None` (the next check is a baseline)."""
    hashed = _hashed(history)
    return hashed[0] if hashed and hashed[0].hash_kind in HASH_KINDS else None


def _varies_mode(history: list[PageRecord]) -> bool:
    base = _base(history)
    return base is not None and base.outcome == "content-varies-each-fetch"


def _with_validators(history: list[PageRecord]) -> PageRecord | None:
    """The newest record that carries `ETag` or `Last-Modified` (a deferred, refused or failed day has neither)."""
    return next((r for r in history if r.etag or r.last_modified), None)


def _becomes_varies(history: list[PageRecord], new: PageRecord) -> bool:
    """Every hashed check so far changed the hash while `ETag`/`Last-Modified` stayed the same."""
    seq = list(reversed(list(takewhile(lambda r: r.hash_kind == new.hash_kind, _hashed(history))))) + [new]
    if len(seq) != VARIES_AFTER + 1:
        return False
    for a, b in zip(seq, seq[1:]):
        if a.sha256 == b.sha256 or (a.etag, a.last_modified) != (b.etag, b.last_modified):
            return False
    return True


def _check_url(io: _Host, u: CitedUrl, robots_for, approved: set[str], history: list[PageRecord],
               now_iso, manual=()) -> PageRecord:
    history = _since_manual(history)
    prev = _with_validators(history)
    base = _base(history)

    def rec(outcome, status=None, headers=None, sha=None, n=None, kind=None):
        h = headers or {}
        return PageRecord(u.url, u.host, outcome, status, h.get("etag"), h.get("last-modified"), sha, n, now_iso(),
                          kind)

    def follow(method: str):
        url = u.url
        for hop in range(MAX_REDIRECTS + 1):
            status, headers, sha, kind, n, big = io.send(method, url)
            if _refusal(status, headers):
                raise _Refused(rec("refused", status, headers))
            if status in (301, 302, 303, 307, 308) and headers.get("location"):
                if hop == MAX_REDIRECTS:
                    return rec("too-many-redirects", status, headers)
                target = normalize_url(urljoin(url, headers["location"]))
                if target is not None and target[0] in manual:        # never request a listed URL, not even here
                    return rec(MANUAL)
                if target is None or target[1] not in approved or not robots_for(target[1]).allowed(
                        _path(target[0])):
                    return rec("redirected-off-host", status, headers)
                url = target[0]
                continue
            if big:
                return rec("too-large", status, headers, None, n)
            return status, headers, sha, kind, n
        return rec("too-many-redirects")

    if _varies_mode(history):
        got = follow("HEAD")
        if isinstance(got, PageRecord):
            return got
        status, headers, _, _, _ = got
        if not headers.get("etag") and not headers.get("last-modified"):
            return rec("not-watchable", status, headers)
        same = prev is not None and (headers.get("etag"), headers.get("last-modified")) == (
            prev.etag, prev.last_modified)
        return rec("unchanged" if same else "validators-changed", status, headers)

    if base is not None:
        got = follow("HEAD")
        if isinstance(got, PageRecord):
            return got
        status, headers, _, _, _ = got
        et, lm = headers.get("etag"), headers.get("last-modified")
        if 200 <= status < 300 and (et or lm) and (et, lm) == (base.etag, base.last_modified):
            return rec("unchanged", status, headers)
    got = follow("GET")
    if isinstance(got, PageRecord):
        return got
    status, headers, sha, kind, n = got
    if not (200 <= status < 300):
        return rec("http-status", status, headers)
    if base is None or base.hash_kind != kind:                       # first check, or a new kind: a baseline
        return rec("fetched", status, headers, sha, n, kind)
    new = rec("changed" if sha != base.sha256 else "unchanged", status, headers, sha, n, kind)
    if sha != base.sha256 and _becomes_varies(history, new):
        return rec("content-varies-each-fetch", status, headers, sha, n, kind)
    if sha == base.sha256 and (new.etag, new.last_modified) != (base.etag, base.last_modified):
        return rec("metadata-changed", status, headers, sha, n, kind)
    return new


class _Refused(Exception):
    def __init__(self, record: PageRecord):
        self.record = record


def _last_checked(history: list[PageRecord]) -> str:
    done = [r.fetched_at for r in history if r.fetched_at]
    return max(done) if done else ""


def check_host(host: str, urls: list[CitedUrl], *, transport: httpx.Client | None = None, clock=None,
               sleep=None, earlier: dict[str, list[PageRecord]] | None = None, approved_hosts=(),
               deadline: float | None = None, pacers: Pacers | None = None, manual=()) -> list[PageRecord]:
    """Check one host's cited URLs; one record per distinct URL. `earlier`: url -> records, newest first. Pass one
    `Pacers` to every call of a run so a host reached by a redirect keeps its spacing; `manual` (the owner's manual
    re-check URLs) is never requested, also not as a redirect target."""
    clock = clock or time.time
    sleep = sleep or time.sleep
    earlier = earlier or {}
    approved = set(approved_hosts)
    distinct: dict[str, CitedUrl] = {}
    for u in urls:
        distinct.setdefault(u.url, u)
    todo = list(distinct.values())
    if host not in approved:
        return [_skip(u, "host-not-approved") for u in todo]
    client = sources.gated_client(SOURCE_ID, "collect", lambda: transport if transport is not None else _new_client())
    if client is None:
        return [_skip(u, "source-not-approved") for u in todo]

    def now_iso() -> str:
        return datetime.fromtimestamp(clock(), tz=timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")

    todo.sort(key=lambda u: (_last_checked(earlier.get(u.url, [])), u.url))
    out: list[PageRecord] = [_skip(u, "deferred") for u in todo[MAX_URLS_PER_HOST:]]
    todo = todo[:MAX_URLS_PER_HOST]
    io = _Host(client, clock, sleep, deadline, Pacers() if pacers is None else pacers)
    robots_cache: dict[str, Robots] = {}

    def robots_for(h: str) -> Robots:
        if h not in robots_cache:
            robots_cache[h] = _robots(io, h)
            delay = robots_cache[h].crawl_delay
            if delay and delay > io.pacers.gap.get(h, MIN_GAP_S):
                io.pacers.gap[h] = delay
        return robots_cache[h]

    try:
        try:
            rb = robots_for(host)
        except _Stop:
            return out + [_skip(u, "deferred") for u in todo]
        for i, u in enumerate(todo):
            if not rb.allowed(_path(u.url)):
                out.append(_skip(u, "robots-disallowed"))
                continue
            try:
                out.append(_check_url(io, u, robots_for, approved, earlier.get(u.url, []), now_iso, manual))
            except _Stop:
                out.extend(_skip(x, "deferred") for x in todo[i:])
                break
            except _Refused as r:
                out.append(r.record)
                out.extend(_skip(x, "skipped-host-refused") for x in todo[i + 1:])
                break
            except Exception as exc:  # noqa: BLE001 - one URL failing never stops the others
                out.append(PageRecord(u.url, u.host, "failed", None, None, None, None, None, now_iso()))
                del exc
    finally:
        if transport is None:
            client.close()
    order = {u.url: i for i, u in enumerate(distinct.values())}
    return sorted(out, key=lambda r: order.get(r.url, 0))


def _class(status: int | None) -> int | None:
    return None if status is None else status // 100


NOT_A_CHECK = {"refused", "skipped-host-refused", "deferred", "failed", "robots-disallowed", "host-not-approved",
               "source-not-approved", MANUAL}          # no page outcome: never compared for a status-class change


def _completed(r: PageRecord) -> bool:
    """A record with a real HTTP outcome from a completed check (a refusal or a skipped day is not one)."""
    return r.status is not None and r.outcome not in NOT_A_CHECK


def changes(earlier: dict[str, list[PageRecord]], later: list[PageRecord],
            citations: dict[str, list] | None = None) -> list[ReviewItem]:
    """Review items: status class changed (between completed checks only: a refused, deferred, failed or skipped
    record is neither compared nor compared with), body hash changed (same `hash_kind` only: a new kind is a
    baseline), validators changed in validator-only mode, or a URL newly marked `content-varies-each-fetch`.
    `metadata-changed` raises nothing."""
    cites = citations or {}
    items = []
    for r in later:
        hist = _since_manual(earlier.get(r.url, []))
        last_status = next((h for h in hist if _completed(h)), None)
        last_hash = next((h for h in hist if h.sha256), None)
        kind, prev = None, None
        if r.outcome == "content-varies-each-fetch":
            kind, prev = "content-varies-each-fetch", last_hash
        elif r.outcome == "validators-changed":
            kind, prev = "validators-changed", _with_validators(hist)
        elif _completed(r) and last_status is not None and _class(r.status) != _class(last_status.status):
            kind, prev = "status-changed", last_status
        elif (r.sha256 and last_hash is not None and r.hash_kind == last_hash.hash_kind
              and r.sha256 != last_hash.sha256):
            kind, prev = "content-changed", last_hash
        if kind:
            items.append(ReviewItem(r.url, kind, record_doc(prev) if prev else None, record_doc(r),
                                    list(cites.get(r.url, []))))
    return items
