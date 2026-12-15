"""Pure RSS/Atom (expat-only), Discourse, and Hacker News parsers (P1b WP2, P1-10).

Standard library only (xml.parsers.expat, html.parser, email.utils); no ElementTree,
no network, no I/O, no logging, no .hour/.minute.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
from html.parser import HTMLParser
import re
from xml.parsers import expat

FEED_MAX_BYTES = 4_000_000
MAX_ITEMS = 5_000
MAX_DEPTH = 30
SUMMARY_MAX_CHARS = 1_000
HN_STORY_MAX_CHARS = 2_000
PROLOG_SCAN_BYTES = 4_096

_ATOM_NS = "http://www.w3.org/2005/Atom"
_CONTENT_NS = "http://purl.org/rss/1.0/modules/content/"
_DC_NS = "http://purl.org/dc/elements/1.1/"
_ALLOWED_ENCODINGS = frozenset({"utf-8", "us-ascii", "iso-8859-1"})
_XML_DECL_RE = re.compile(rb"^\s*<\?xml\b([^?]*)\?>", re.IGNORECASE)
_ENC_ATTR_RE = re.compile(rb"""encoding\s*=\s*["']([^"']+)["']""", re.IGNORECASE)


class _ForbiddenXml(Exception):
    pass


@dataclass(frozen=True)
class FeedItem:
    time: datetime
    title: str = field(repr=False)
    summary: str = field(repr=False)
    link: str | None = field(repr=False)


@dataclass(frozen=True)
class FeedParse:
    kind: str  # "rss" | "atom"
    items: tuple[FeedItem, ...]
    skipped_no_date: int
    oldest_time: datetime | None
    newest_time: datetime | None


@dataclass(frozen=True)
class ForumTopic:
    id: int
    created_at: datetime
    bumped_at: datetime
    pinned: bool
    title: str = field(repr=False)
    excerpt: str = field(repr=False)
    voice_ref: str | None = field(repr=False)


@dataclass(frozen=True)
class ForumParse:
    topics: tuple[ForumTopic, ...]


@dataclass(frozen=True)
class HnHit:
    object_id: str
    created_at: datetime
    title: str = field(repr=False)
    story_text: str = field(repr=False)
    url: str | None = field(repr=False)
    voice_ref: str = field(repr=False)


@dataclass(frozen=True)
class HnParse:
    nb_hits: int
    hits: tuple[HnHit, ...]


class _TagStripper(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self._parts: list[str] = []

    def handle_data(self, data: str) -> None:
        self._parts.append(data)

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag in ("p", "br", "div", "li", "tr"):
            self._parts.append(" ")

    def text(self) -> str:
        return " ".join("".join(self._parts).split())


def _strip_html(raw: str, max_chars: int) -> str:
    if not raw:
        return ""
    st = _TagStripper()
    try:
        st.feed(raw)
        st.close()
        cleaned = st.text()
    except Exception:
        cleaned = " ".join(raw.split())
    return cleaned[:max_chars]


def _parse_datetime(raw: str | None) -> datetime | None:
    if not raw:
        return None
    s = raw.strip()
    if not s:
        return None
    iso = s[:-1] + "+00:00" if s.endswith("Z") else s
    try:
        dt = datetime.fromisoformat(iso)
        if dt.tzinfo is None:
            return dt.replace(tzinfo=timezone.utc)
        return dt.astimezone(timezone.utc)
    except ValueError:
        pass
    try:
        dt = parsedate_to_datetime(s)
        if dt.tzinfo is None:
            return dt.replace(tzinfo=timezone.utc)
        return dt.astimezone(timezone.utc)
    except (TypeError, ValueError):
        return None


def _check_prolog(body: bytes) -> bool:
    """Return True if raw XML bytes pass BOM, NUL, encoding, and 4 KB prolog DOCTYPE/ENTITY checks."""
    if body.startswith((b"\xff\xfe", b"\xfe\xff", b"\x00\x00\xfe\xff")):
        return False
    if b"\x00" in body:
        return False
    pos = 3 if body.startswith(b"\xef\xbb\xbf") else 0
    m = _XML_DECL_RE.match(body, pos)
    if m:
        em = _ENC_ATTR_RE.search(m.group(1))
        if em:
            enc = em.group(1).decode("ascii", errors="ignore").strip().lower()
            if enc not in _ALLOWED_ENCODINGS:
                return False
        pos = m.end()

    end = min(len(body), pos + PROLOG_SCAN_BYTES)
    i = pos
    while i < end:
        ch = body[i:i + 1]
        if ch in (b" ", b"\t", b"\r", b"\n"):
            i += 1
            continue
        if body.startswith(b"<!--", i):
            close = body.find(b"-->", i + 4)
            if close < 0:
                return False
            i = close + 3
            continue
        if body.startswith(b"<?", i):
            close = body.find(b"?>", i + 2)
            if close < 0:
                return False
            i = close + 2
            continue
        if body.startswith(b"<!", i):
            head = body[i:i + 10].lower()
            if head.startswith(b"<!doctype") or head.startswith(b"<!entity"):
                return False
            return False
        if ch == b"<":
            # First element start reached; prolog is clean.
            return True
        return False
    return True


def _split_qname(name: str) -> tuple[str, str]:
    if " " in name:
        ns, local = name.rsplit(" ", 1)
        return ns, local
    return "", name


def parse_feed(
    body: bytes,
    *,
    max_bytes: int = FEED_MAX_BYTES,
    now: datetime | None = None,
) -> FeedParse | None:
    """Parse an RSS 2.0 or Atom 1.0 XML feed strictly with xml.parsers.expat."""
    if not isinstance(body, (bytes, bytearray)):
        return None
    raw = bytes(body)
    if not raw or len(raw) > max_bytes:
        return None
    if not _check_prolog(raw):
        return None

    state: dict[str, object] = {
        "depth": 0,
        "root_kind": None,
        "item_count": 0,
        "in_item": False,
        "item_depth": -1,
        "field": None,
        "field_depth": -1,
        "buf": [],
        "cur": None,
        "items": [],
        "skipped_no_date": 0,
    }

    def _refuse(*_args: object) -> None:
        raise _ForbiddenXml("forbidden xml construct")

    def _start(name: str, attrs: dict[str, str]) -> None:
        depth = int(state["depth"]) + 1  # type: ignore[arg-type]
        state["depth"] = depth
        if depth > MAX_DEPTH:
            raise _ForbiddenXml("depth exceeded")

        ns, local = _split_qname(name)
        if depth == 1:
            if local == "rss" and ns == "":
                state["root_kind"] = "rss"
            elif local == "feed" and ns == _ATOM_NS:
                state["root_kind"] = "atom"
            else:
                raise _ForbiddenXml("wrong root")
            return

        kind = state["root_kind"]
        if not state["in_item"]:
            if (kind == "rss" and local == "item" and ns == "") or (
                kind == "atom" and local == "entry" and ns == _ATOM_NS
            ):
                cnt = int(state["item_count"]) + 1  # type: ignore[arg-type]
                if cnt > MAX_ITEMS:
                    raise _ForbiddenXml("item cap exceeded")
                state["item_count"] = cnt
                state["in_item"] = True
                state["item_depth"] = depth
                state["cur"] = {
                    "title": None,
                    "description": None,
                    "content": None,
                    "link": None,
                    "link_rel_alt": False,
                    "date": None,
                    "updated": None,
                }
            return

        # Direct children of <item> / <entry>
        if depth == int(state["item_depth"]) + 1:  # type: ignore[arg-type]
            cur: dict[str, object] = state["cur"]  # type: ignore[assignment]
            if kind == "rss":
                if ns == "" and local in ("title", "description", "link", "pubDate"):
                    state["field"] = local
                    state["field_depth"] = depth
                    state["buf"] = []
                elif ns == _CONTENT_NS and local == "encoded":
                    state["field"] = "content"
                    state["field_depth"] = depth
                    state["buf"] = []
                elif ns == _DC_NS and local == "date":
                    state["field"] = "dc_date"
                    state["field_depth"] = depth
                    state["buf"] = []
            elif kind == "atom" and ns == _ATOM_NS:
                if local == "link":
                    href = (attrs.get("href") or "").strip()
                    rel = (attrs.get("rel") or "alternate").strip().lower()
                    if href:
                        if rel == "alternate" and not cur["link_rel_alt"]:
                            cur["link"] = href
                            cur["link_rel_alt"] = True
                        elif cur["link"] is None:
                            cur["link"] = href
                elif local in ("title", "summary", "content", "published", "updated"):
                    state["field"] = local
                    state["field_depth"] = depth
                    state["buf"] = []

    def _data(chunk: str) -> None:
        if state["field"] is not None:
            state["buf"].append(chunk)  # type: ignore[union-attr]

    def _end(name: str) -> None:
        depth = int(state["depth"])  # type: ignore[arg-type]
        if state["in_item"]:
            if state["field"] is not None and depth == int(state["field_depth"]):  # type: ignore[arg-type]
                val = "".join(state["buf"]).strip()  # type: ignore[arg-type]
                fld = str(state["field"])
                cur: dict[str, object] = state["cur"]  # type: ignore[assignment]
                if fld == "title" and cur["title"] is None:
                    cur["title"] = val
                elif fld in ("description", "summary") and cur["description"] is None:
                    cur["description"] = val
                elif fld == "content" and cur["content"] is None:
                    cur["content"] = val
                elif fld == "link" and cur["link"] is None:
                    cur["link"] = val
                elif fld in ("pubDate", "published") and cur["date"] is None:
                    cur["date"] = val
                elif fld in ("dc_date", "updated") and cur["updated"] is None:
                    cur["updated"] = val
                state["field"] = None
                state["field_depth"] = -1
                state["buf"] = []

            if depth == int(state["item_depth"]):  # type: ignore[arg-type]
                cur = state["cur"]  # type: ignore[assignment]
                dt = _parse_datetime(cur["date"]) or _parse_datetime(cur["updated"])  # type: ignore[arg-type]
                if dt is None:
                    state["skipped_no_date"] = int(state["skipped_no_date"]) + 1  # type: ignore[arg-type]
                else:
                    if now is not None and dt > now:
                        dt = now
                    raw_summary = cur["description"] if cur["description"] else (cur["content"] or "")
                    title = _strip_html(str(cur["title"] or ""), SUMMARY_MAX_CHARS)
                    summary = _strip_html(str(raw_summary), SUMMARY_MAX_CHARS)
                    link = str(cur["link"]).strip() if cur["link"] else None
                    state["items"].append(FeedItem(time=dt, title=title, summary=summary, link=link))  # type: ignore[union-attr]
                state["in_item"] = False
                state["item_depth"] = -1
                state["cur"] = None
        state["depth"] = depth - 1

    parser = expat.ParserCreate(namespace_separator=" ")
    parser.StartDoctypeDeclHandler = _refuse
    parser.EntityDeclHandler = _refuse
    parser.UnparsedEntityDeclHandler = _refuse
    parser.ExternalEntityRefHandler = lambda *_a: 0
    parser.StartElementHandler = _start
    parser.EndElementHandler = _end
    parser.CharacterDataHandler = _data

    try:
        parser.Parse(raw, True)
    except (expat.ExpatError, _ForbiddenXml):
        return None

    kind = state["root_kind"]
    if kind not in ("rss", "atom"):
        return None

    items = tuple(state["items"])  # type: ignore[arg-type]
    oldest = min((it.time for it in items), default=None)
    newest = max((it.time for it in items), default=None)
    return FeedParse(
        kind=str(kind),
        items=items,
        skipped_no_date=int(state["skipped_no_date"]),  # type: ignore[arg-type]
        oldest_time=oldest,
        newest_time=newest,
    )


def parse_discourse(obj: object, forum_id: str) -> ForumParse | None:
    """Parse a Discourse `/latest.json` payload."""
    if not isinstance(obj, dict):
        return None
    tl = obj.get("topic_list")
    if not isinstance(tl, dict):
        return None
    raw_topics = tl.get("topics")
    if not isinstance(raw_topics, list):
        return None

    topics: list[ForumTopic] = []
    for raw in raw_topics:
        if not isinstance(raw, dict):
            return None
        tid = raw.get("id")
        if not isinstance(tid, int):
            return None
        created = _parse_datetime(raw.get("created_at") if isinstance(raw.get("created_at"), str) else None)
        if created is None:
            return None
        bumped_raw = raw.get("bumped_at") or raw.get("last_posted_at")
        bumped = _parse_datetime(bumped_raw if isinstance(bumped_raw, str) else None) or created
        pinned = bool(raw.get("pinned", False))
        title = _strip_html(str(raw.get("title") or ""), SUMMARY_MAX_CHARS)
        excerpt = _strip_html(str(raw.get("excerpt") or ""), SUMMARY_MAX_CHARS)
        posters = raw.get("posters")
        voice_ref: str | None = None
        if isinstance(posters, list) and posters and isinstance(posters[0], dict):
            uid = posters[0].get("user_id")
            if isinstance(uid, int):
                voice_ref = f"d:{forum_id}:{uid}"
        topics.append(
            ForumTopic(
                id=tid,
                created_at=created,
                bumped_at=bumped,
                pinned=pinned,
                title=title,
                excerpt=excerpt,
                voice_ref=voice_ref,
            )
        )
    return ForumParse(topics=tuple(topics))


def parse_hn(obj: object) -> HnParse | None:
    """Parse a Hacker News Algolia `search_by_date` JSON response."""
    if not isinstance(obj, dict):
        return None
    nb_hits = obj.get("nbHits")
    raw_hits = obj.get("hits")
    if not isinstance(nb_hits, int) or isinstance(nb_hits, bool) or not isinstance(raw_hits, list):
        return None

    hits: list[HnHit] = []
    for raw in raw_hits:
        if not isinstance(raw, dict):
            return None
        oid = raw.get("objectID")
        ts = raw.get("created_at_i")
        if not isinstance(oid, str) or not oid or not isinstance(ts, (int, float)) or isinstance(ts, bool):
            return None
        title = _strip_html(str(raw.get("title") or ""), SUMMARY_MAX_CHARS)
        author = str(raw.get("author") or "").strip()
        if not title or not author or author.lower() == "[deleted]":
            continue
        story_text = _strip_html(str(raw.get("story_text") or ""), HN_STORY_MAX_CHARS)
        url_raw = raw.get("url")
        url = url_raw.strip() if isinstance(url_raw, str) and url_raw.strip() else None
        hits.append(
            HnHit(
                object_id=oid,
                created_at=datetime.fromtimestamp(float(ts), tz=timezone.utc),
                title=title,
                story_text=story_text,
                url=url,
                voice_ref=f"hn:{author.lower()}",
            )
        )
    return HnParse(nb_hits=nb_hits, hits=tuple(hits))
