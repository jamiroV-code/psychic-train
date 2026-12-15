"""Owner-only read-only probe P-02 for Telegram public channel previews (t.me/s/<handle>).

Never run by agents or CI. Prints structure, counts, and field names only — never message text,
usernames, titles, or tokens. Stops at the first 418, 429, 5xx, or non-HTML 200.
"""

from __future__ import annotations

import json
import re
import sys
import time
from collections.abc import Callable
from datetime import datetime, timezone
from html.parser import HTMLParser
from pathlib import Path

import httpx

USER_AGENT = "my-site-p02-telegram-probe/1.0 (+https://github.com/jamiroV-code/psychic-train)"
BASE_URL = "https://t.me/s"
SEED_REL = Path(__file__).resolve().parents[5] / "api" / "data" / "attention" / "list_seeds" / "telegram_channels.seed.json"
NONEXISTENT_HANDLE = "this_channel_does_not_exist_p02_probe_xyz999"


class _ProbeParser(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.posts: list[str] = []
        self.times: list[str] = []
        self.views_count = 0
        self.reactions_count = 0
        self.forwarded_count = 0
        self.before_href: str | None = None
        self.before_attr: str | None = None

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        amap = dict(attrs)
        cls = set((amap.get("class") or "").split())
        if tag == "div" and "tgme_widget_message" in cls and amap.get("data-post"):
            self.posts.append(str(amap["data-post"]))
        if tag == "time" and amap.get("datetime"):
            self.times.append(str(amap["datetime"]))
        if tag == "span" and "tgme_widget_message_views" in cls:
            self.views_count += 1
        if tag == "div" and "tgme_widget_message_reactions" in cls:
            self.reactions_count += 1
        if tag == "div" and "tgme_widget_message_forwarded_from" in cls:
            self.forwarded_count += 1
        if tag == "a" and "tme_messages_more" in cls:
            if amap.get("data-before"):
                self.before_attr = "data-before"
                self.before_href = str(amap["data-before"])
            elif amap.get("href"):
                self.before_attr = "href"
                self.before_href = str(amap["href"])


def _rate_headers(headers: httpx.Headers) -> dict[str, str]:
    return {
        k: v
        for k, v in headers.items()
        if any(tok in k.lower() for tok in ("limit", "remaining", "retry"))
    }


def _stop_status(status: int) -> bool:
    return status in (418, 429) or status >= 500


def _before_id(val: str | None) -> str | None:
    if not val:
        return None
    m = re.search(r"before=(\d+)", val)
    if m:
        return m.group(1)
    return val if val.isdigit() else None


def _canary_handles() -> list[str]:
    doc = json.loads(SEED_REL.read_text(encoding="utf-8"))
    return [h for h, meta in doc.get("entries", {}).items() if isinstance(meta, dict) and meta.get("canary")]


def main(
    *,
    client: httpx.Client | None = None,
    sleep: Callable[[float], None] = time.sleep,
) -> int:
    canaries = _canary_handles()
    own = client is None
    cli = client or httpx.Client(timeout=20.0, follow_redirects=False, headers={"User-Agent": USER_AGENT})
    try:
        first = True
        for handle in canaries:
            before: str | None = None
            for page_idx in range(2):
                if not first:
                    sleep(2.0)
                first = False
                url = f"{BASE_URL}/{handle}" + (f"?before={before}" if before else "")
                resp = cli.get(url, headers={"User-Agent": USER_AGENT}, follow_redirects=False)
                if _stop_status(resp.status_code):
                    print(f"STOP handle={handle} page={page_idx} status={resp.status_code}")
                    return 2
                ctype = (resp.headers.get("content-type") or "").lower()
                if resp.status_code == 200 and "html" not in ctype:
                    print(f"STOP handle={handle} page={page_idx} non-html content_type={ctype}")
                    return 2
                body = resp.text if resp.status_code == 200 else ""
                parser = _ProbeParser()
                parser.feed(body)
                prefix_ok = all(p.lower().startswith(f"{handle.lower()}/") for p in parser.posts) if parser.posts else True
                oldest = min(parser.times) if parser.times else None
                newest = max(parser.times) if parser.times else None
                call_utc = datetime.now(timezone.utc).isoformat()
                print(
                    f"tg handle={handle} page={page_idx} status={resp.status_code} ctype={ctype.split(';')[0]} "
                    f"msgs={len(parser.posts)} times={len(parser.times)} views={parser.views_count} "
                    f"reactions={parser.reactions_count} forwarded={parser.forwarded_count} "
                    f"prefix_ok={prefix_ok} before_attr={parser.before_attr} oldest={oldest} newest={newest} "
                    f"call_utc={call_utc} bytes={len(resp.content)} rate_headers={_rate_headers(resp.headers)}"
                )
                before = _before_id(parser.before_href)
                if not before:
                    break

        sleep(2.0)
        resp = cli.get(f"{BASE_URL}/{NONEXISTENT_HANDLE}", headers={"User-Agent": USER_AGENT}, follow_redirects=False)
        if _stop_status(resp.status_code):
            print(f"STOP gone_probe status={resp.status_code}")
            return 2
        loc = resp.headers.get("location") or ""
        loc_host = loc.split("/")[2] if loc.startswith(("http://", "https://")) and len(loc.split("/")) > 2 else ""
        print(f"gone_probe status={resp.status_code} redirect_host={loc_host} bytes={len(resp.content)}")
        return 0
    finally:
        if own:
            cli.close()


if __name__ == "__main__":
    sys.exit(main())
