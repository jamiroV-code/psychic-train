"""Untrusted XML feed parsing (Phase 05b step 2; CR-P05-15, decision 12). Pure: no network, no I/O.

Order: size cap (`MAX_FEED_BYTES`) -> reject any `<!DOCTYPE` / `<!ENTITY` before a parser sees the bytes ->
stdlib `xml.etree.ElementTree.fromstring` (expat) -> allow-list projection. RSS 2.0 keeps `item/{title, link,
pubDate, guid, category}`; Atom keeps `entry/{title, link[alternate]/@href, published|updated, id, category/@term}`.
Everything else (description, content, summary, media, any score or rating element) is never read. A rejected body
raises `FeedRejected` with a module cause constant (CR-P05-17: the status reason stays a closed code; the cause is
only used in the marker file, logs and tests). An item with no title, http(s) link or readable time is dropped,
not the feed.
"""
from __future__ import annotations

import re
import xml.etree.ElementTree as ET
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime

MAX_FEED_BYTES = 2_000_000
TITLE_MAX = 300
TOO_LARGE = "feed-too-large"
HAS_DOCTYPE = "feed-has-doctype"
FORMAT = "feed-format"
ATOM_NS = "{http://www.w3.org/2005/Atom}"
_FORBIDDEN = re.compile(rb"<!\s*(doctype|entity)", re.IGNORECASE)
_TAG = re.compile(r"<[^>]*>")
_WS = re.compile(r"\s+")
RECORD_FIELDS = ("title", "url", "published_at", "guid", "category")


class FeedRejected(ValueError):
    def __init__(self, cause: str):
        super().__init__(cause)
        self.cause = cause


def check_size(n: int) -> None:
    if n > MAX_FEED_BYTES:
        raise FeedRejected(TOO_LARGE)


def text(raw: str | None) -> str:
    """Whitespace-normalised, markup removed."""
    return _WS.sub(" ", _TAG.sub(" ", raw or "")).strip()


def title(raw: str | None) -> str:
    return text(raw)[:TITLE_MAX].strip()


def http_url(raw) -> str | None:
    u = raw.strip() if isinstance(raw, str) else ""
    return u if u.startswith(("https://", "http://")) and not _WS.search(u) else None


def iso(t: datetime | None) -> str | None:
    if t is None or t.tzinfo is None:
        return None
    return t.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def rfc822(raw: str | None) -> str | None:
    try:
        return iso(parsedate_to_datetime((raw or "").strip()))
    except (TypeError, ValueError, IndexError):
        return None


def rfc3339(raw: str | None) -> str | None:
    try:
        return iso(datetime.fromisoformat((raw or "").strip().replace("Z", "+00:00")))
    except ValueError:
        return None


def _all_text(el: ET.Element | None) -> str:
    return "".join(el.itertext()) if el is not None else ""


def _record(t: str, url, published, guid: str, cats: list[str]) -> dict | None:
    t, url = title(t), http_url(url)
    if not (t and url and published):
        return None
    return {"title": t, "url": url, "published_at": published, "guid": text(guid) or url,
            "category": [c for c in (text(x) for x in cats) if c]}


def _rss(channel: ET.Element) -> list[dict]:
    out = []
    for it in channel.findall("item"):
        rec = _record(_all_text(it.find("title")), (it.findtext("link") or ""), rfc822(it.findtext("pubDate")),
                      it.findtext("guid") or "", [c.text or "" for c in it.findall("category")])
        if rec:
            out.append(rec)
    return out


def _atom_link(entry: ET.Element) -> str | None:
    for ln in entry.findall(f"{ATOM_NS}link"):
        if ln.get("rel") in (None, "alternate"):
            return ln.get("href")
    return None


def _atom(feed: ET.Element) -> list[dict]:
    out = []
    for e in feed.findall(f"{ATOM_NS}entry"):
        when = rfc3339(e.findtext(f"{ATOM_NS}published")) or rfc3339(e.findtext(f"{ATOM_NS}updated"))
        rec = _record(_all_text(e.find(f"{ATOM_NS}title")), _atom_link(e), when, e.findtext(f"{ATOM_NS}id") or "",
                      [c.get("term") or "" for c in e.findall(f"{ATOM_NS}category")])
        if rec:
            out.append(rec)
    return out


def parse(body: bytes) -> list[dict]:
    """RSS 2.0 or Atom bytes -> allow-listed records; raises `FeedRejected`."""
    check_size(len(body))
    # A NUL byte means a wide encoding (UTF-16/32), where the byte search cannot see `<!DOCTYPE`: rejected too.
    if b"\x00" in body or _FORBIDDEN.search(body):
        raise FeedRejected(HAS_DOCTYPE)
    try:
        root = ET.fromstring(body)
    except ET.ParseError:
        raise FeedRejected(FORMAT) from None
    if root.tag == "rss" and root.find("channel") is not None:
        return _rss(root.find("channel"))
    if root.tag == f"{ATOM_NS}feed":
        return _atom(root)
    raise FeedRejected(FORMAT)
