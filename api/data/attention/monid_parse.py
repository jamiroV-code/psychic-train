"""Pure Monid TikTok response shape validator and deterministic rotation schedule (P2, D2-7).

No network I/O, no filesystem I/O, no hour/minute reads.
"""

from __future__ import annotations

import math
from collections.abc import Iterable
from datetime import date, datetime, timedelta, timezone

# Owner 22-12-26 ("use the free daily quota to the full"): every rank 1-100 coin daily (was 45: a 3-day cycle).
MAX_CALLS_PER_DAY = 100
WINDOW_SECONDS = 86400


def slot_symbols(
    symbols: Iterable[str],
    day: date,
    *,
    max_per_day: int = MAX_CALLS_PER_DAY,
) -> list[str]:
    """Deterministically select today's rotation slice (`ceil(N/max_per_day)`-day cycle)."""
    uniq = sorted({str(s).strip().upper() for s in symbols if str(s).strip()})
    if not uniq:
        return []
    cap = max(1, int(max_per_day))
    cycle_days = max(1, math.ceil(len(uniq) / cap))
    slot = day.toordinal() % cycle_days
    return [sym for idx, sym in enumerate(uniq) if idx % cycle_days == slot][:cap]


def _parse_ts(raw: object) -> datetime | None:
    if isinstance(raw, (int, float)) and not isinstance(raw, bool):
        try:
            return datetime.fromtimestamp(float(raw), tz=timezone.utc)
        except (ValueError, OverflowError, OSError):
            return None
    if isinstance(raw, str) and raw.strip():
        try:
            dt = datetime.fromisoformat(raw.strip().replace("Z", "+00:00"))
        except ValueError:
            return None
        if dt.tzinfo is None:
            return dt.replace(tzinfo=timezone.utc)
        return dt.astimezone(timezone.utc)
    return None


def parse_creator_ids(payload: object, *, window_end_utc: datetime) -> list[str]:
    """Validate Monid response shape and return distinct creator IDs active in the last 24 h.

    Raises `ValueError("invalid-monid-shape")` when the payload is not a dict with an
    `items`/`videos`/`posts` list (a 200 with the wrong shape is a failure).
    """
    from api.data.attention import monid_client

    items = monid_client.items(payload)

    end_utc = window_end_utc.astimezone(timezone.utc)
    start_utc = end_utc - timedelta(seconds=WINDOW_SECONDS)
    seen: set[str] = set()
    out: list[str] = []
    for item in items:
        if not isinstance(item, dict):
            raise ValueError("invalid-monid-shape")
        author = item.get("author")
        raw_cid = (
            item.get("creator_id")
            or item.get("author_id")
            or (author.get("id") or author.get("handle") or author.get("username")
                if isinstance(author, dict) else None)
            or (author if isinstance(author, str) else None)
        )
        if raw_cid is None or isinstance(raw_cid, bool):
            continue
        cid = str(raw_cid).strip()
        if not cid:
            continue
        ts = _parse_ts(item.get("postedAt") or item.get("create_time") or item.get("created_at")
                       or item.get("timestamp"))
        if ts is None or ts < start_utc or ts > end_utc:
            continue
        if cid not in seen:
            seen.add(cid)
            out.append(cid)
    return out
