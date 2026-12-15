"""Pure Telegram public channel preview HTML parser (P1b WP2, FR-17).

Standard library only (html.parser); no network, no I/O, no logging, no .hour/.minute.
"""
from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field
from datetime import datetime, timezone
from html.parser import HTMLParser
import re
from urllib.parse import parse_qs, urlparse

TG_MAX_BYTES = 2_000_000

TG_CLASSES: dict[str, str] = {
    "history": "tgme_channel_history",
    "more": "tme_messages_more",
    "message": "tgme_widget_message",
    "service": "service_message",
    "text": "tgme_widget_message_text",
    "link_preview": "tgme_widget_message_link_preview",
    "link_preview_title": "link_preview_title",
    "views": "tgme_widget_message_views",
    "reaction": "tgme_reaction",
    "forwarded_from": "tgme_widget_message_forwarded_from",
    "forwarded_from_name": "tgme_widget_message_forwarded_from_name",
}

_COUNT_RE = re.compile(r"^\s*([0-9]+(?:\.[0-9]+)?)\s*([KMBkmb])?\s*$")
_FWD_POST_RE = re.compile(r"^/([A-Za-z][A-Za-z0-9_]{3,31})/(\d+)/?$")
_DATA_POST_RE = re.compile(r"^([A-Za-z0-9_]+)/(\d+)$")
_TG_HOSTS = frozenset({"t.me", "www.t.me", "telegram.me", "www.telegram.me"})
_VOID_TAGS = frozenset({"br", "img", "meta", "link", "hr", "input", "source", "wbr"})


@dataclass(frozen=True)
class Msg:
    id: int
    time: datetime
    views: int | None
    reactions: int | None
    text: str = field(repr=False)
    title: str = field(repr=False)
    link: str | None = field(repr=False)
    forwarded_from: str | None = None
    service: bool = False
    is_forward: bool = False


@dataclass(frozen=True)
class Page:
    state: str  # "ok" | "empty" | "drift" | "failed"
    messages: tuple[Msg, ...]
    before: int | None
    error: str | None = None


def parse_count(s: str | None) -> int | None:
    """Parse Telegram compact count strings like '1.2K', '3M', '12' -> int or None."""
    if not s:
        return None
    cleaned = s.replace(",", "").strip()
    m = _COUNT_RE.match(cleaned)
    if not m:
        return None
    num = float(m.group(1))
    suffix = (m.group(2) or "").upper()
    mult = {"": 1, "K": 1_000, "M": 1_000_000, "B": 1_000_000_000}[suffix]
    return int(round(num * mult))


def _parse_iso_utc(raw: str | None) -> datetime | None:
    if not raw:
        return None
    s = raw.strip()
    if s.endswith("Z"):
        s = s[:-1] + "+00:00"
    try:
        dt = datetime.fromisoformat(s)
    except ValueError:
        return None
    if dt.tzinfo is None:
        return None
    return dt.astimezone(timezone.utc)


def _is_external_url(href: str | None) -> bool:
    if not href:
        return False
    p = urlparse(href.strip())
    if p.scheme not in ("http", "https"):
        return False
    host = (p.hostname or "").lower()
    if not host or host in _TG_HOSTS:
        return False
    return True


def _extract_forward_handle(href: str | None) -> str | None:
    if not href:
        return None
    p = urlparse(href.strip())
    host = (p.hostname or "").lower()
    if host not in _TG_HOSTS:
        return None
    m = _FWD_POST_RE.match(p.path)
    if not m:
        return None
    return m.group(1).lower()


def _extract_before(attrs: dict[str, str]) -> int | None:
    raw = attrs.get("data-before")
    if raw and raw.isdigit():
        return int(raw)
    href = attrs.get("href") or ""
    qs = parse_qs(urlparse(href).query)
    vals = qs.get("before")
    if vals and vals[0].isdigit():
        return int(vals[0])
    return None


class _TgHTMLParser(HTMLParser):
    def __init__(self, classes: Mapping[str, str]) -> None:
        super().__init__(convert_charrefs=True)
        self._c = classes
        self.has_history = False
        self.before: int | None = None
        self.raw_messages: list[dict[str, object]] = []

        self._depth = 0
        self._msg: dict[str, object] | None = None
        self._msg_depth = -1
        self._text_depth = -1
        self._title_depth = -1
        self._views_depth = -1
        self._reaction_depth = -1
        self._reaction_buf: list[str] = []
        self._fwd_depth = -1
        self._skip_emoji_depth = -1

    def handle_startendtag(self, tag: str, attrs_list: list[tuple[str, str | None]]) -> None:
        if tag.lower() in _VOID_TAGS:
            if tag.lower() == "br" and self._msg is not None and self._text_depth >= 0:
                self._msg["text_parts"].append(" ")  # type: ignore[union-attr]
            return
        self.handle_starttag(tag, attrs_list)
        self.handle_endtag(tag)

    def handle_starttag(self, tag: str, attrs_list: list[tuple[str, str | None]]) -> None:
        tlow = tag.lower()
        if tlow in _VOID_TAGS:
            if tlow == "br" and self._msg is not None and self._text_depth >= 0:
                self._msg["text_parts"].append(" ")  # type: ignore[union-attr]
            return
        self._depth += 1
        attrs = {k: (v or "") for k, v in attrs_list}
        tokens = set(attrs.get("class", "").split())
        c = self._c

        if c["history"] in tokens:
            self.has_history = True

        if c["more"] in tokens and self.before is None:
            b = _extract_before(attrs)
            if b is not None:
                self.before = b

        if self._msg is None and c["message"] in tokens:
            self._msg = {
                "data_post": attrs.get("data-post", ""),
                "service": c["service"] in tokens,
                "time": None,
                "views_parts": [],
                "reactions": [],
                "text_parts": [],
                "title_parts": [],
                "preview_link": None,
                "first_ext_link": None,
                "forwarded_from": None,
                "is_forward": False,
            }
            self._msg_depth = self._depth
            return

        if self._msg is None:
            return

        if self._text_depth < 0 and c["text"] in tokens:
            self._text_depth = self._depth

        if c["link_preview"] in tokens:
            href = attrs.get("href")
            if self._msg["preview_link"] is None and _is_external_url(href):
                self._msg["preview_link"] = href.strip()

        if self._title_depth < 0 and c["link_preview_title"] in tokens:
            self._title_depth = self._depth

        if self._views_depth < 0 and c["views"] in tokens:
            self._views_depth = self._depth

        if self._reaction_depth < 0 and c["reaction"] in tokens:
            self._reaction_depth = self._depth
            self._reaction_buf = []
        elif self._reaction_depth >= 0 and self._skip_emoji_depth < 0 and tag == "i":
            self._skip_emoji_depth = self._depth

        if self._fwd_depth < 0 and c["forwarded_from"] in tokens:
            self._fwd_depth = self._depth
            self._msg["is_forward"] = True

        if tag == "a":
            href = attrs.get("href")
            if self._fwd_depth >= 0 or c["forwarded_from_name"] in tokens:
                self._msg["is_forward"] = True
                handle = _extract_forward_handle(href)
                if handle is not None and self._msg["forwarded_from"] is None:
                    self._msg["forwarded_from"] = handle
            elif self._text_depth >= 0 and self._msg["first_ext_link"] is None and _is_external_url(href):
                self._msg["first_ext_link"] = href.strip()

        if tag == "time" and self._msg["time"] is None:
            dt = _parse_iso_utc(attrs.get("datetime"))
            if dt is not None:
                self._msg["time"] = dt

        if tag == "br" and self._text_depth >= 0:
            self._msg["text_parts"].append(" ")  # type: ignore[union-attr]

    def handle_endtag(self, tag: str) -> None:
        if self._msg is not None:
            if self._skip_emoji_depth == self._depth:
                self._skip_emoji_depth = -1
            if self._reaction_depth == self._depth:
                cnt = parse_count("".join(self._reaction_buf))
                if cnt is not None:
                    self._msg["reactions"].append(cnt)  # type: ignore[union-attr]
                self._reaction_depth = -1
                self._reaction_buf = []
            if self._views_depth == self._depth:
                self._views_depth = -1
            if self._title_depth == self._depth:
                self._title_depth = -1
            if self._text_depth == self._depth:
                self._text_depth = -1
            if self._fwd_depth == self._depth:
                self._fwd_depth = -1
            if self._msg_depth == self._depth:
                self.raw_messages.append(self._msg)
                self._msg = None
                self._msg_depth = -1
        self._depth = max(0, self._depth - 1)

    def handle_data(self, data: str) -> None:
        if self._msg is None:
            return
        if self._text_depth >= 0:
            self._msg["text_parts"].append(data)  # type: ignore[union-attr]
        if self._title_depth >= 0:
            self._msg["title_parts"].append(data)  # type: ignore[union-attr]
        if self._views_depth >= 0:
            self._msg["views_parts"].append(data)  # type: ignore[union-attr]
        if self._reaction_depth >= 0 and self._skip_emoji_depth < 0:
            self._reaction_buf.append(data)


def parse_page(
    html: str,
    channel: str,
    *,
    classes: Mapping[str, str] | None = None,
    max_bytes: int = TG_MAX_BYTES,
) -> Page:
    """Parse a single `t.me/s/<channel>` HTML page into a `Page`."""
    if not isinstance(html, str):
        return Page("failed", (), None, error="TypeError")
    if len(html) > max_bytes or len(html.encode("utf-8")) > max_bytes:
        return Page("failed", (), None, error="OversizedInput")

    cls_map = TG_CLASSES if classes is None else classes
    parser = _TgHTMLParser(cls_map)
    try:
        parser.feed(html)
        parser.close()
    except Exception as exc:
        return Page("failed", (), None, error=type(exc).__name__)

    if not parser.has_history and not parser.raw_messages:
        return Page("empty", (), None)

    if not parser.raw_messages:
        return Page("drift", (), None)

    expected = channel.strip().lower()
    msgs: list[Msg] = []
    for raw in parser.raw_messages:
        dp = str(raw["data_post"])
        m = _DATA_POST_RE.match(dp)
        if not m:
            return Page("drift", (), None)
        prefix, id_str = m.group(1).lower(), m.group(2)
        if prefix != expected:
            return Page("drift", (), None)
        dt = raw["time"]
        if not isinstance(dt, datetime):
            return Page("drift", (), None)
        views = parse_count("".join(raw["views_parts"]))  # type: ignore[arg-type]
        rx_list: list[int] = raw["reactions"]  # type: ignore[assignment]
        reactions = sum(rx_list) if rx_list else None
        text = " ".join("".join(raw["text_parts"]).split())  # type: ignore[arg-type]
        title = " ".join("".join(raw["title_parts"]).split())  # type: ignore[arg-type]
        link = raw["preview_link"] or raw["first_ext_link"]
        msgs.append(
            Msg(
                id=int(id_str),
                time=dt,
                views=views,
                reactions=reactions,
                text="" if raw["service"] else text,
                title="" if raw["service"] else title,
                link=None if raw["service"] else (str(link) if link else None),
                forwarded_from=raw["forwarded_from"],  # type: ignore[arg-type]
                service=bool(raw["service"]),
                is_forward=bool(raw["is_forward"]),
            )
        )

    return Page("ok", tuple(msgs), parser.before)
