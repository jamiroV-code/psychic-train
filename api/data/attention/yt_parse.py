"""Pure YouTube Data API v3 response parsers (P2, D2-5).

No network I/O, no filesystem I/O, no hour/minute reads.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime, timezone


@dataclass(frozen=True)
class VideoItem:
    video_id: str
    channel_id: str
    published_at: datetime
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


def parse_uploads_playlist(payload: object) -> str | None:
    """Extract `contentDetails.relatedPlaylists.uploads` from a `channels.list` response."""
    if not isinstance(payload, dict):
        return None
    items = payload.get("items")
    if not isinstance(items, list) or not items:
        return None
    first = items[0]
    if not isinstance(first, dict):
        return None
    cd = first.get("contentDetails")
    rp = cd.get("relatedPlaylists") if isinstance(cd, dict) else None
    uploads = rp.get("uploads") if isinstance(rp, dict) else None
    if isinstance(uploads, str) and uploads.strip():
        return uploads.strip()
    return None


def parse_playlist_items(
    payload: object,
    *,
    target_day: date,
) -> tuple[list[tuple[str, date]], bool]:
    """Return `(matching_video_ids_for_target_day, reached_cutoff)` from `playlistItems.list`."""
    if not isinstance(payload, dict):
        return [], False
    items = payload.get("items")
    if not isinstance(items, list):
        return [], False
    out: list[tuple[str, date]] = []
    reached_cutoff = False
    for item in items:
        if not isinstance(item, dict):
            continue
        cd = item.get("contentDetails") if isinstance(item.get("contentDetails"), dict) else {}
        sn = item.get("snippet") if isinstance(item.get("snippet"), dict) else {}
        vid = cd.get("videoId") or (sn.get("resourceId") or {}).get("videoId")
        raw_dt = cd.get("videoPublishedAt") or sn.get("publishedAt")
        dt = _parse_iso(raw_dt)
        if dt is None:
            continue
        pub_day = dt.date()
        if pub_day < target_day:
            reached_cutoff = True
            continue
        if pub_day == target_day and isinstance(vid, str) and vid.strip():
            out.append((vid.strip(), pub_day))
    return out, reached_cutoff


def parse_videos(
    payload: object,
    *,
    channel_by_video: dict[str, str],
    target_day: date,
) -> list[VideoItem]:
    """Parse `videos.list` items into `VideoItem` records for `target_day`."""
    if not isinstance(payload, dict):
        return []
    items = payload.get("items")
    if not isinstance(items, list):
        return []
    out: list[VideoItem] = []
    for item in items:
        if not isinstance(item, dict):
            continue
        vid = item.get("id")
        if not isinstance(vid, str) or vid not in channel_by_video:
            continue
        sn = item.get("snippet")
        if not isinstance(sn, dict):
            continue
        dt = _parse_iso(sn.get("publishedAt"))
        if dt is None or dt.date() != target_day:
            continue
        title = str(sn.get("title") or "")
        desc = str(sn.get("description") or "")
        text = f"{title}\n{desc}".strip()
        if not text:
            continue
        out.append(VideoItem(video_id=vid, channel_id=channel_by_video[vid], published_at=dt, text=text))
    return out
