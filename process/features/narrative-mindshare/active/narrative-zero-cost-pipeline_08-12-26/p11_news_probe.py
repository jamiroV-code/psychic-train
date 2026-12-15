"""Owner-only read-only probe P-11 for RSS/Atom feeds, Discourse forums, and HN Algolia.

Never run by agents or CI. Prints counts, ages, and structural field names only — never titles,
text, authors, or tokens. Stops at the first 418, 429, 5xx, or malformed 200.
"""

from __future__ import annotations

import email.utils
import json
import sys
import time
from collections.abc import Callable
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from urllib.parse import urlsplit
from xml.parsers import expat

import httpx

USER_AGENT = "my-site-p11-news-probe/1.0 (+https://github.com/jamiroV-code/psychic-train)"
SEEDS_DIR = Path(__file__).resolve().parents[5] / "api" / "data" / "attention" / "list_seeds"
HN_URL = "https://hn.algolia.com/api/v1/search_by_date"
HN_WINDOW_CAP = 8
HN_HITS_PER_PAGE = 1000


def _stop_status(status: int) -> bool:
    return status in (418, 429) or status >= 500


def _parse_dt(raw: str) -> datetime | None:
    s = raw.strip()
    if not s:
        return None
    try:
        dt = datetime.fromisoformat(s.replace("Z", "+00:00"))
        return dt.astimezone(timezone.utc) if dt.tzinfo else dt.replace(tzinfo=timezone.utc)
    except ValueError:
        pass
    try:
        dt = email.utils.parsedate_to_datetime(s)
        return dt.astimezone(timezone.utc) if dt.tzinfo else dt.replace(tzinfo=timezone.utc)
    except (TypeError, ValueError):
        return None


def _inspect_xml(data: bytes) -> tuple[str, int, list[datetime], bool] | None:
    has_doctype = b"<!doctype" in data[:4096].lower()
    if has_doctype:
        return "", 0, [], True
    root_tag: list[str] = []
    item_count = [0]
    dates: list[datetime] = []
    in_date = [False]
    buf: list[str] = []

    def start(name: str, _attrs: dict) -> None:
        local = name.split(":")[-1].lower()
        if not root_tag:
            root_tag.append(local)
        if local in ("item", "entry"):
            item_count[0] += 1
        elif local in ("pubdate", "published", "updated"):
            in_date[0] = True
            buf.clear()

    def end(name: str) -> None:
        local = name.split(":")[-1].lower()
        if local in ("pubdate", "published", "updated") and in_date[0]:
            dt = _parse_dt("".join(buf))
            if dt is not None:
                dates.append(dt)
            in_date[0] = False
            buf.clear()

    def char(text: str) -> None:
        if in_date[0]:
            buf.append(text)

    p = expat.ParserCreate()
    p.StartElementHandler = start
    p.EndElementHandler = end
    p.CharacterDataHandler = char
    try:
        p.Parse(data, True)
    except expat.ExpatError:
        return None
    return (root_tag[0] if root_tag else ""), item_count[0], dates, False


def hn_window_params(start_ts: int, end_ts: int) -> dict[str, str | int]:
    """Build exact HN Algolia query params (shared contract with news_fetch)."""
    return {
        "tags": "story",
        "hitsPerPage": HN_HITS_PER_PAGE,
        "page": 0,
        "numericFilters": f"created_at_i>={int(start_ts)},created_at_i<{int(end_ts)}",
    }


def _probe_hn_day(
    cli: httpx.Client,
    day: date,
    sleep: Callable[[float], None],
) -> int:
    start = int(datetime(day.year, day.month, day.day, 0, 0, tzinfo=timezone.utc).timestamp())
    mid = start + 12 * 3600
    end = start + 24 * 3600
    queue: list[tuple[int, int]] = [(start, mid), (mid, end)]
    windows_used = 0
    while queue and windows_used < HN_WINDOW_CAP:
        a, b = queue.pop(0)
        sleep(2.0)
        resp = cli.get(HN_URL, params=hn_window_params(a, b), headers={"User-Agent": USER_AGENT}, follow_redirects=False)
        windows_used += 1
        if _stop_status(resp.status_code):
            print(f"STOP hn status={resp.status_code}")
            return 2
        if resp.status_code != 200:
            print(f"STOP hn unexpected status={resp.status_code}")
            return 2
        try:
            body = resp.json()
        except ValueError:
            print("STOP hn non-json")
            return 2
        if not isinstance(body, dict) or not isinstance(body.get("hits"), list) or not isinstance(body.get("nbHits"), int):
            print("STOP hn bad-shape")
            return 2
        nb = int(body["nbHits"])
        got = len(body["hits"])
        print(f"hn window={windows_used} span_h={(b - a) / 3600:.1f} nbHits={nb} len_hits={got}")
        if (got < nb or nb > HN_HITS_PER_PAGE) and (b - a) > 60:
            m = (a + b) // 2
            queue.insert(0, (m, b))
            queue.insert(0, (a, m))
    print(f"hn_summary windows={windows_used} remaining={len(queue)}")
    return 0


def main(
    *,
    client: httpx.Client | None = None,
    sleep: Callable[[float], None] = time.sleep,
    today: date | None = None,
) -> int:
    now = datetime.now(timezone.utc)
    day = (today or now.date()) - timedelta(days=1)
    feeds_doc = json.loads((SEEDS_DIR / "news_feeds.seed.json").read_text(encoding="utf-8"))
    forums_doc = json.loads((SEEDS_DIR / "discourse_forums.seed.json").read_text(encoding="utf-8"))

    own = client is None
    cli = client or httpx.Client(timeout=20.0, follow_redirects=False, headers={"User-Agent": USER_AGENT})
    try:
        first = True
        for fid, meta in feeds_doc.get("entries", {}).items():
            if not first:
                sleep(2.0)
            first = False
            url = str(meta["url"])
            resp = cli.get(url, headers={"User-Agent": USER_AGENT}, follow_redirects=False)
            if _stop_status(resp.status_code):
                print(f"STOP feed={fid} status={resp.status_code}")
                return 2
            loc = resp.headers.get("location") or ""
            redir_host = urlsplit(loc).hostname or "" if loc else ""
            ctype = (resp.headers.get("content-type") or "").split(";")[0].strip().lower()
            if resp.status_code != 200:
                print(f"feed={fid} status={resp.status_code} redirect_host={redir_host}")
                continue
            inspected = _inspect_xml(resp.content)
            if inspected is None:
                print(f"STOP feed={fid} malformed-xml ctype={ctype} bytes={len(resp.content)}")
                return 2
            root_tag, count, dts, has_doctype = inspected
            oldest_h = round((now - min(dts)).total_seconds() / 3600.0, 1) if dts else None
            newest_d = round((now - min(max(dts), now)).total_seconds() / 86400.0, 2) if dts else None
            print(
                f"feed={fid} status=200 ctype={ctype} root={root_tag} items={count} "
                f"oldest_age_h={oldest_h} newest_age_d={newest_d} bytes={len(resp.content)} "
                f"doctype={has_doctype} redirect_host={redir_host}"
            )

        for did, meta in forums_doc.get("entries", {}).items():
            sleep(2.0)
            base = str(meta["url"]).rstrip("/")
            resp = cli.get(f"{base}/latest.json", headers={"User-Agent": USER_AGENT}, follow_redirects=False)
            if _stop_status(resp.status_code):
                print(f"STOP forum={did} status={resp.status_code}")
                return 2
            ctype = (resp.headers.get("content-type") or "").split(";")[0].strip().lower()
            if resp.status_code != 200:
                print(f"forum={did} status={resp.status_code}")
                continue
            try:
                body = resp.json()
            except ValueError:
                print(f"STOP forum={did} non-json")
                return 2
            tl = body.get("topic_list") if isinstance(body, dict) else None
            topics = tl.get("topics") if isinstance(tl, dict) else None
            users = body.get("users") if isinstance(body, dict) else None
            has_poster_uid = bool(
                isinstance(topics, list)
                and topics
                and isinstance(topics[0], dict)
                and isinstance(topics[0].get("posters"), list)
                and topics[0]["posters"]
                and "user_id" in topics[0]["posters"][0]
            )
            print(
                f"forum={did} status=200 ctype={ctype} has_topics={isinstance(topics, list)} "
                f"has_users={isinstance(users, list)} topics={len(topics) if isinstance(topics, list) else 0} "
                f"has_more={bool(isinstance(tl, dict) and tl.get('more_topics_url'))} poster_uid={has_poster_uid}"
            )

        return _probe_hn_day(cli, day, sleep)
    finally:
        if own:
            cli.close()


if __name__ == "__main__":
    sys.exit(main())
