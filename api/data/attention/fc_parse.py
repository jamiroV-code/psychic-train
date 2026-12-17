"""Pure Neynar Farcaster channel feed parser (P2, D2-6).

No network I/O, no filesystem I/O, no hour/minute reads.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime, timezone


@dataclass(frozen=True)
class CastItem:
    fid: str
    channel_id: str
    timestamp: datetime
    text: str


def _parse_iso(raw: object) -> datetime | None:
    if not isinstance(raw, str) or not raw.strip():
        return None
    try:
        dt = datetime.fromisoformat(raw.strip().replace("Z", "+00:00"))
    except ValueError:
        return None
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def parse_channel_feed(
    payload: object,
    *,
    channel_id: str,
    target_day: date,
) -> tuple[list[CastItem], str | None, bool]:
    """Parse Neynar `/v2/farcaster/feed/channels` response into `(casts_on_target_day, next_cursor, reached_cutoff)`."""
    if not isinstance(payload, dict):
        return [], None, False
    casts_raw = payload.get("casts")
    if not isinstance(casts_raw, list):
        return [], None, False

    next_obj = payload.get("next")
    next_cursor = (
        next_obj.get("cursor")
        if isinstance(next_obj, dict) and isinstance(next_obj.get("cursor"), str) and next_obj.get("cursor")
        else None
    )

    out: list[CastItem] = []
    reached_cutoff = False
    for cast in casts_raw:
        if not isinstance(cast, dict):
            continue
        dt = _parse_iso(cast.get("timestamp"))
        if dt is None:
            continue
        cday = dt.date()
        if cday < target_day:
            reached_cutoff = True
            continue
        if cday != target_day:
            continue
        author = cast.get("author")
        fid_raw = author.get("fid") if isinstance(author, dict) else None
        if fid_raw is None or isinstance(fid_raw, bool):
            continue
        fid = str(fid_raw).strip()
        if not fid:
            continue
        text = str(cast.get("text") or "").strip()
        if not text:
            continue
        out.append(CastItem(fid=fid, channel_id=channel_id, timestamp=dt, text=text))
    return out, next_cursor, reached_cutoff
