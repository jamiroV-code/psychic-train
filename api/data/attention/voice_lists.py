"""Curated voice lists, batch builders, suspension, and auto-proposal builders (P1b WP5, Q10)."""
from __future__ import annotations

from collections.abc import Callable, Iterable, Mapping
import copy
from datetime import date, datetime, timedelta, timezone
import json
from pathlib import Path
from urllib.parse import urlsplit

import httpx

from api.data.attention import (
    llm_onboarding_overlay as ov,
    llm_onboarding_settings,
    llm_onboarding_store as st,
    tg_fetch,
    tg_parse,
    voice_commit,
)
from api.data.attention.perp_fetch import SourceStopped

EXCLUDED_HANDLES: frozenset[str] = frozenset({
    "arbitrum",
    "toncoin",
    "bnbchain",
    "seinetwork",
    "hyperliquid_announcements",
    "bybit_announcements",
    "binance_announcements",
    "bitget_announcements",
    "kucoin_news",
    "upbit_news",
    "alpha_feed",
    "laevitas",
    "msgeth",
    "misttrack_alert",
})

HELD_OUT_HANDLES: tuple[str, ...] = ("theblockbeats", "binanceresearch", "web3key_eng")

LIST_TO_OVERLAY: dict[str, str] = {
    "telegram": ov.TELEGRAM_CHANNELS,
    "news": ov.NEWS_SOURCES,
    "youtube": ov.YOUTUBE_CHANNELS,
    "youtube_channels": ov.YOUTUBE_CHANNELS,
    "farcaster": ov.FARCASTER_CHANNELS,
    "farcaster_channels": ov.FARCASTER_CHANNELS,
}
LIST_TO_KIND: dict[str, str] = {
    "telegram": "channel-list",
    "news": "feed-list",
    "youtube": "channel-list",
    "youtube_channels": "channel-list",
    "farcaster": "channel-list",
    "farcaster_channels": "channel-list",
}

MAX_BATCH_LINES = 45
MAX_CARD_CHARS = 3900
HEADER_CHARS = 240
MAX_REMOVAL_LINES = 5
MAX_CANDIDATES_PER_WEEK = 3
MAX_CANDIDATE_PROBES_PER_RUN = 3
REJECT_COOLDOWN_DAYS = 30
MIN_SWITCH_ON_TELEGRAM = 30
MIN_SWITCH_ON_FEEDS = 10
MIN_SWITCH_ON_FORUMS = 8
MIN_SWITCH_ON_YOUTUBE = 20
MIN_SWITCH_ON_FARCASTER = 10
DEFAULT_CANDIDATE_KINDS: tuple[str, ...] = ("aggregator", "research", "onchain")
XK_REASON_CODE = "project-or-exchange"
SEEDS_DIR = Path(__file__).resolve().parent / "list_seeds"


class BatchError(ValueError):
    """Raised when a voice-list batch fails validation at build time."""

    def __init__(self, reason_code: str, detail: str = "") -> None:
        self.reason_code = reason_code
        super().__init__(f"{reason_code}: {detail}" if detail else reason_code)


def _overlay_for(list_name: str) -> str:
    if list_name not in LIST_TO_OVERLAY:
        raise BatchError("invalid", f"unknown list {list_name!r}")
    return LIST_TO_OVERLAY[list_name]


def _kind_for(list_name: str) -> str:
    if list_name not in LIST_TO_KIND:
        raise BatchError("invalid", f"unknown list {list_name!r}")
    return LIST_TO_KIND[list_name]


def _empty_doc(list_name: str) -> dict:
    name = _overlay_for(list_name)
    return {"schema": ov.SCHEMAS[name], "entries": {}}


def read_telegram() -> dict:
    doc = ov.read_approved(ov.TELEGRAM_CHANNELS)
    if isinstance(doc, dict) and isinstance(doc.get("entries"), dict):
        return doc
    return _empty_doc("telegram")


def read_news() -> dict:
    doc = ov.read_approved(ov.NEWS_SOURCES)
    if isinstance(doc, dict) and isinstance(doc.get("entries"), dict):
        return doc
    return _empty_doc("news")


def read_youtube() -> dict:
    doc = ov.read_approved(ov.YOUTUBE_CHANNELS)
    if isinstance(doc, dict) and isinstance(doc.get("entries"), dict):
        return doc
    return _empty_doc("youtube_channels")


def read_farcaster() -> dict:
    doc = ov.read_approved(ov.FARCASTER_CHANNELS)
    if isinstance(doc, dict) and isinstance(doc.get("entries"), dict):
        return doc
    return _empty_doc("farcaster_channels")


def read_list(list_name: str) -> dict:
    """Approved overlay doc for `list_name` (each list reads its own overlay, never another list's)."""
    overlay = _overlay_for(list_name)
    if overlay == ov.YOUTUBE_CHANNELS:
        return read_youtube()
    if overlay == ov.FARCASTER_CHANNELS:
        return read_farcaster()
    return read_telegram() if overlay == ov.TELEGRAM_CHANNELS else read_news()


def _load_seed(filename: str) -> dict:
    path = SEEDS_DIR / filename
    return json.loads(path.read_text(encoding="utf-8"))


def _batch_id(list_name: str, today: date, suffix: str = "") -> str:
    prefix = {"telegram": "tg", "youtube_channels": "yt", "farcaster_channels": "fc"}.get(list_name, "nf")
    bid = f"{prefix}-{today.strftime('%Y%m%d')}{suffix}"
    return bid[:40]


def _count_after(list_name: str, entries: Mapping[str, Mapping]) -> tuple[int, int, bool]:
    if list_name == "telegram":
        n = len(entries)
        return n, MIN_SWITCH_ON_TELEGRAM, n < MIN_SWITCH_ON_TELEGRAM
    feeds = sum(1 for e in entries.values() if e.get("kind") in ("rss", "newsletter"))
    forums = sum(1 for e in entries.values() if e.get("kind") == "discourse")
    total = len(entries)
    bar = MIN_SWITCH_ON_FEEDS + MIN_SWITCH_ON_FORUMS
    below = feeds < MIN_SWITCH_ON_FEEDS or forums < MIN_SWITCH_ON_FORUMS
    return total, bar, below


def batch_lines(proposal: Mapping[str, object]) -> list[str]:
    """Single source of compact card lines `<A|R|U> <id> <kind> <terms_host>` (never `'- '`)."""
    lines: list[str] = []
    below_bar = bool(proposal.get("below_bar"))
    remove_meta = proposal.get("remove_meta") if isinstance(proposal.get("remove_meta"), Mapping) else {}
    add_map = proposal.get("add") if isinstance(proposal.get("add"), Mapping) else {}
    rem_list = proposal.get("remove") if isinstance(proposal.get("remove"), list) else []
    upd_map = proposal.get("update") if isinstance(proposal.get("update"), Mapping) else {}
    kind_override = proposal.get("kind") if isinstance(proposal.get("kind"), str) else None
    is_cand = bool(proposal.get("candidate"))

    for ident in sorted(add_map.keys()):
        entry = add_map[ident]
        k = kind_override if (is_cand and kind_override) else str(entry.get("kind") or "")
        host = str(entry.get("terms_host") or "")[:28]
        lines.append(f"A {ident} {k} {host}")

    for ident in sorted(rem_list):
        meta = remove_meta.get(ident) if isinstance(remove_meta, Mapping) else None
        k = str((meta or {}).get("kind") or "")
        host = str((meta or {}).get("terms_host") or "")[:28]
        mark = " !" if below_bar else ""
        lines.append(f"R {ident} {k} {host}{mark}")

    for ident in sorted(upd_map.keys()):
        upd = upd_map[ident]
        old_host = str(upd.get("old_host") or "")[:28]
        new_host = str(upd.get("new_host") or "")[:28]
        new_path = str(upd.get("new_path") or "")[:40]
        lines.append(f"U {ident} {old_host} -> {new_host}{new_path}")

    return lines


def rendered_char_count(proposal: Mapping[str, object]) -> int:
    return HEADER_CHARS + sum(len(ln) + 1 for ln in batch_lines(proposal))


def check_card_size(proposal: Mapping[str, object]) -> None:
    lines = batch_lines(proposal)
    if len(lines) > MAX_BATCH_LINES or rendered_char_count(proposal) > MAX_CARD_CHARS:
        raise BatchError("too-large", f"lines={len(lines)} chars={rendered_char_count(proposal)}")


def _check_entry_independence(list_name: str, ident: str, entry: Mapping[str, object]) -> None:
    if list_name in ("telegram", "youtube", "youtube_channels", "farcaster", "farcaster_channels"):
        if list_name == "telegram" and ident.lower() in EXCLUDED_HANDLES:
            raise BatchError("xk", f"excluded handle {ident}")
        k = entry.get("kind")
        if k in ("project", "exchange") or k not in ov.TG_KINDS:
            raise BatchError("xk", f"disallowed kind {k!r}")
    else:
        k = entry.get("kind")
        if k not in ov.NEWS_KIND_CAPS:
            raise BatchError("xk", f"disallowed news kind {k!r}")
        origin = entry.get("origin")
        if k in ("rss", "newsletter") and origin != "independent":
            raise BatchError("xk", f"disallowed origin {origin!r}")
        if k == "discourse" and origin != "forum":
            raise BatchError("xk", f"disallowed forum origin {origin!r}")


def _map_overlay_error(exc: ValueError) -> BatchError:
    msg = str(exc).lower()
    if "(xk)" in msg:
        return BatchError("xk", str(exc))
    if "cap" in msg or "max" in msg:
        return BatchError("cap", str(exc))
    if "canar" in msg:
        return BatchError("canary", str(exc))
    return BatchError("invalid", str(exc))


def merged_doc(
    list_name: str,
    current_doc: Mapping | None,
    proposal: Mapping[str, object],
    decided_at: str,
) -> dict:
    """Apply `proposal` onto `current_doc`, stamp provenance on touched entries, and validate."""
    overlay_name = _overlay_for(list_name)
    base = copy.deepcopy(dict(current_doc)) if isinstance(current_doc, Mapping) else _empty_doc(list_name)
    base.setdefault("schema", ov.SCHEMAS[overlay_name])
    entries: dict[str, dict] = dict(base.get("entries") or {})
    batch_id = str(proposal.get("batch_id") or "")

    for ident in proposal.get("remove") or []:
        entries.pop(str(ident), None)

    upd_map = proposal.get("update") or {}
    if isinstance(upd_map, Mapping):
        for ident, upd in upd_map.items():
            if ident not in entries:
                raise BatchError("invalid", f"update target missing: {ident}")
            rec = copy.deepcopy(entries[ident])
            rec["url"] = str(upd["new_url"])
            rec["proposal_id"] = batch_id
            rec["decided_at"] = decided_at
            entries[ident] = rec

    add_map = proposal.get("add") or {}
    kind_override = proposal.get("kind") if isinstance(proposal.get("kind"), str) else None
    is_cand = bool(proposal.get("candidate"))
    if isinstance(add_map, Mapping):
        for ident, raw_entry in add_map.items():
            rec = copy.deepcopy(dict(raw_entry))
            if is_cand and kind_override:
                rec["kind"] = kind_override
            _check_entry_independence(list_name, str(ident), rec)
            rec["proposal_id"] = batch_id
            rec["decided_at"] = decided_at
            entries[str(ident)] = rec

    merged = {"schema": ov.SCHEMAS[overlay_name], "entries": entries}
    try:
        ov.validate(overlay_name, merged)
    except ValueError as exc:
        raise _map_overlay_error(exc) from exc
    return merged


def initial_batch(list_name: str, *, today: date | None = None) -> list[dict]:
    """Build initial seeding batch proposal(s) from the verbatim seed files; refused if overlay non-empty."""
    _overlay_for(list_name)
    cur = read_list(list_name)
    if cur.get("entries"):
        raise BatchError("not-empty", f"{list_name} overlay already has entries")
    day = today or datetime.now(timezone.utc).date()

    if list_name == "telegram":
        seed = _load_seed("telegram_channels.seed.json")
        entries = dict(seed.get("entries") or {})
        prop = {
            "batch_id": _batch_id("telegram", day),
            "list": "telegram",
            "initial": True,
            "add": entries,
            "remove": [],
            "remove_meta": {},
            "update": {},
        }
        # Dry-validate merge & size
        merged_doc("telegram", None, prop, "2026-12-15T00:00:00+00:00")
        check_card_size(prop)
        return [prop]

    if list_name in ("youtube", "youtube_channels"):
        seed = _load_seed("youtube_channels.seed.json")
        entries = dict(seed.get("entries") or {})
        if not entries:
            raise BatchError("empty-seed", "youtube_channels seed is empty")
        # A seed longer than one card (MAX_BATCH_LINES) is split into parts a, b, ... in seed order (canaries
        # first); each part is its own card and merges onto the parts approved before it.
        items = list(entries.items())
        chunks = [dict(items[i:i + MAX_BATCH_LINES]) for i in range(0, len(items), MAX_BATCH_LINES)]
        props: list[dict] = []
        doc: dict | None = None
        for n, chunk in enumerate(chunks):
            suffix = chr(ord("a") + n) if len(chunks) > 1 else ""
            prop = {
                "batch_id": _batch_id("youtube_channels", day, suffix),
                "list": "youtube_channels",
                "initial": True,
                "add": chunk,
                "remove": [],
                "remove_meta": {},
                "update": {},
            }
            doc = merged_doc("youtube_channels", doc, prop, "2026-12-18T00:00:00+00:00")
            check_card_size(prop)
            props.append(prop)
        return props

    if list_name in ("farcaster", "farcaster_channels"):
        seed = _load_seed("farcaster_channels.seed.json")
        entries = dict(seed.get("entries") or {})
        if not entries:
            raise BatchError("empty-seed", "farcaster_channels seed is empty")
        prop = {
            "batch_id": _batch_id("farcaster_channels", day),
            "list": "farcaster_channels",
            "initial": True,
            "add": entries,
            "remove": [],
            "remove_meta": {},
            "update": {},
        }
        merged_doc("farcaster_channels", None, prop, "2026-12-18T00:00:00+00:00")
        check_card_size(prop)
        return [prop]

    feeds_seed = _load_seed("news_feeds.seed.json")
    forums_seed = _load_seed("discourse_forums.seed.json")
    prop_a = {
        "batch_id": _batch_id("news", day, "a"),
        "list": "news",
        "initial": True,
        "part": "feeds",
        "add": dict(feeds_seed.get("entries") or {}),
        "remove": [],
        "remove_meta": {},
        "update": {},
    }
    prop_b = {
        "batch_id": _batch_id("news", day, "b"),
        "list": "news",
        "initial": True,
        "part": "forums",
        "add": dict(forums_seed.get("entries") or {}),
        "remove": [],
        "remove_meta": {},
        "update": {},
    }
    doc_a = merged_doc("news", None, prop_a, "2026-12-15T00:00:00+00:00")
    merged_doc("news", doc_a, prop_b, "2026-12-15T00:00:00+00:00")
    merged_doc("news", None, prop_b, "2026-12-15T00:00:00+00:00")
    check_card_size(prop_a)
    check_card_size(prop_b)
    return [prop_a, prop_b]


def delta_batch(
    list_name: str,
    *,
    add: Mapping[str, Mapping[str, object]] | None = None,
    remove: Iterable[str] | None = None,
    update: Mapping[str, str] | None = None,
    today: date | None = None,
    suffix: str = "",
    candidate: bool = False,
    offered_kinds: list[str] | None = None,
) -> dict:
    """Build and pre-validate a delta batch proposal against the current approved overlay."""
    _overlay_for(list_name)
    cur = read_list(list_name)
    cur_entries = cur.get("entries") or {}
    day = today or datetime.now(timezone.utc).date()

    add_dict = {str(k): dict(v) for k, v in (add or {}).items()}
    rem_list = sorted({str(x) for x in (remove or []) if str(x) in cur_entries})
    rem_meta = {
        ident: {"kind": cur_entries[ident].get("kind", ""), "terms_host": cur_entries[ident].get("terms_host", "")}
        for ident in rem_list
    }
    upd_dict: dict[str, dict] = {}
    for ident, new_url in (update or {}).items():
        if ident not in cur_entries:
            raise BatchError("invalid", f"cannot update missing id {ident}")
        old_u = urlsplit(str(cur_entries[ident].get("url") or ""))
        new_u = urlsplit(str(new_url))
        upd_dict[str(ident)] = {
            "old_host": (old_u.hostname or "").lower(),
            "new_host": (new_u.hostname or "").lower(),
            "new_path": new_u.path or "/",
            "new_url": str(new_url),
        }

    # Check canary replacement explicitly
    if rem_list:
        removed_canaries = sum(1 for ident in rem_list if cur_entries[ident].get("canary") is True)
        added_canaries = sum(1 for e in add_dict.values() if e.get("canary") is True)
        if removed_canaries > added_canaries:
            raise BatchError("canary", "removing a canary requires a replacement canary in the same batch")

    for ident, entry in add_dict.items():
        _check_entry_independence(list_name, ident, entry)

    prop: dict[str, object] = {
        "batch_id": _batch_id(list_name, day, suffix),
        "list": list_name,
        "add": add_dict,
        "remove": rem_list,
        "remove_meta": rem_meta,
        "update": upd_dict,
    }
    if candidate:
        prop["candidate"] = True
        if offered_kinds:
            prop["offered_kinds"] = list(offered_kinds)
        if len(add_dict) == 1:
            only = next(iter(add_dict.values()))
            prop["kind"] = only.get("kind")

    merged = merged_doc(list_name, cur, prop, "2026-12-15T00:00:00+00:00")
    size_after, bar, below = _count_after(list_name, merged["entries"])
    if rem_list:
        prop["size_after"] = size_after
        prop["switch_on_bar"] = bar
        prop["below_bar"] = below
    check_card_size(prop)
    return prop


def _records_for_list(list_name: str) -> list[dict]:
    kind = _kind_for(list_name)
    return [r for r in st.all_records() if r.get("kind") == kind]


def has_open_record(list_name: str) -> bool:
    return any(r.get("state") in st.OPEN for r in _records_for_list(list_name))


def has_batch_today(list_name: str, today: date) -> bool:
    prefix = today.isoformat()
    return any(
        r.get("history") and str(r["history"][0].get("at") or "").startswith(prefix)
        for r in _records_for_list(list_name)
    )


def suspended_ids(list_name: str) -> frozenset[str]:
    """Entry ids currently listed for removal in an OPEN record for `list_name`."""
    out: set[str] = set()
    for r in _records_for_list(list_name):
        if r.get("state") not in st.OPEN:
            continue
        prop = r.get("proposal")
        if isinstance(prop, Mapping):
            for ident in prop.get("remove") or []:
                if isinstance(ident, str):
                    out.add(ident)
    return frozenset(out)


def _record_decision_time(rec: dict) -> datetime | None:
    hist = rec.get("history") or []
    for item in reversed(hist):
        if item.get("state") == "rejected" and item.get("at"):
            try:
                return datetime.fromisoformat(str(item["at"]))
            except ValueError:
                return None
    return None


def was_rejected_recently(list_name: str, ident: str, action: str, now: datetime, *, days: int = REJECT_COOLDOWN_DAYS) -> bool:
    """Return True if `ident` was in a rejected batch for `action` ('add'|'remove'|'update') within `days`."""
    cutoff = now.astimezone(timezone.utc) - timedelta(days=days)
    for r in _records_for_list(list_name):
        if r.get("state") != "rejected":
            continue
        dt = _record_decision_time(r)
        if dt is None or dt.astimezone(timezone.utc) < cutoff:
            continue
        prop = r.get("proposal")
        if not isinstance(prop, Mapping):
            continue
        if action == "remove" and ident in (prop.get("remove") or []):
            return True
        if action == "add" and ident in (prop.get("add") or {}):
            return True
        if action == "update" and ident in (prop.get("update") or {}):
            return True
    return False


def was_rejected_xk(ident: str) -> bool:
    """Return True if `ident` was ever rejected with `project-or-exchange` (`xk`)."""
    for r in _records_for_list("telegram"):
        if r.get("state") != "rejected":
            continue
        dec = r.get("decision")
        if not isinstance(dec, Mapping) or dec.get("reason_code") != XK_REASON_CODE:
            continue
        prop = r.get("proposal")
        if isinstance(prop, Mapping) and ident in (prop.get("add") or {}):
            return True
    return False


def available_tg_kinds(cur_entries: Mapping[str, Mapping]) -> list[str]:
    counts: dict[str, int] = {}
    for e in cur_entries.values():
        k = str(e.get("kind") or "")
        counts[k] = counts.get(k, 0) + 1
    ordered = (
        "news-wire", "research", "onchain", "trader", "defi",
        "memecoin", "airdrop", "ecosystem-community", "asia-desk", "aggregator",
    )
    return [k for k in ordered if counts.get(k, 0) < ov.TG_KIND_CAPS.get(k, ov.TG_DEFAULT_KIND_CAP)]


def _expire_open_candidate_only(list_name: str, now: datetime) -> bool:
    """Expire an open candidate-only card (from proposed/sent/picking) so a due removal/update can take priority."""
    expired_any = False
    for r in _records_for_list(list_name):
        if r.get("state") not in {"proposed", "sent", "picking"}:
            continue
        prop = r.get("proposal")
        if not isinstance(prop, Mapping) or not prop.get("candidate"):
            continue
        if prop.get("remove") or prop.get("update"):
            continue
        st.transition(r, "expired", actor="system", reason="superseded-by-maintenance", now=now)
        expired_any = True
    return expired_any


def _candidates_sent_last_7_days(now: datetime) -> int:
    cutoff = now.astimezone(timezone.utc) - timedelta(days=7)
    count = 0
    for r in _records_for_list("telegram"):
        prop = r.get("proposal")
        if not isinstance(prop, Mapping) or not prop.get("candidate"):
            continue
        hist = r.get("history") or []
        if not hist:
            continue
        try:
            created = datetime.fromisoformat(str(hist[0].get("at") or ""))
        except ValueError:
            continue
        if created.astimezone(timezone.utc) >= cutoff:
            count += 1
    return count


def _host_within_terms(new_host: str, terms_host: str) -> bool:
    nh = new_host.strip().lower()
    th = terms_host.strip().lower()
    return nh == th or nh.endswith("." + th)


def _create_record(list_name: str, proposal: dict, *, now: datetime, reason: str) -> dict:
    bot_mode = llm_onboarding_settings.current()[0].mode
    return st.create(
        _kind_for(list_name),
        str(proposal["batch_id"]),
        now=now,
        mode=bot_mode,
        reason=reason,
        proposal=proposal,
    )


def _moved_update_url(
    store_name: str,
    ident: str,
    entry: Mapping[str, object],
    day: date,
) -> str | None:
    """Return a valid update-url if `ident` was `moved` 3 consecutive non-late days to one https target within terms_host."""
    targets: list[str] = []
    checked = 0
    offset = 0
    while checked < 3 and offset < 14:
        doc = voice_commit.read_completeness(store_name, day - timedelta(days=offset))
        offset += 1
        if doc is None:
            return None
        if doc.get("late") is True:
            continue
        checked += 1
        st_map = doc.get("states") or {}
        mv_map = doc.get("moved_to") or {}
        if st_map.get(ident) != "moved" or not mv_map.get(ident):
            return None
        targets.append(str(mv_map[ident]))
    if len(targets) < 3 or len(set(targets)) != 1:
        return None
    target = targets[0]
    parsed = urlsplit(f"https://{target}")
    new_host = (parsed.hostname or "").lower()
    terms_host = str(entry.get("terms_host") or "")
    if not new_host or not _host_within_terms(new_host, terms_host):
        return None
    if entry.get("kind") == "discourse":
        return f"https://{new_host}/"
    return f"https://{target}"


def maybe_propose_removals(
    list_name: str,
    store_name: str,
    day: date,
    now: datetime,
    *,
    canary_ok: bool,
    states: Mapping[str, str],
) -> str:
    """Propose up to 5 removals for entries with >=3 consecutive bad days; returns none|sent|open|systemic|canary-dead."""
    if llm_onboarding_settings.current()[0].mode != "live":
        return "none"
    total = len(states)
    bad_today = sum(1 for s in states.values() if s in voice_commit.BAD_STATES)
    if not canary_ok or (total > 0 and bad_today * 5 >= total):
        return "systemic"

    cur = read_list(list_name)
    entries = cur.get("entries") or {}
    due: list[str] = []
    dead_canary = False
    for ident in sorted(entries.keys()):
        if ident in suspended_ids(list_name):
            continue
        if entries[ident].get("canary") is True:
            if voice_commit.bad_streak(store_name, ident, day) >= 3:
                dead_canary = True
            continue
        if list_name == "news" and _moved_update_url(store_name, ident, entries[ident], day) is not None:
            continue
        if voice_commit.bad_streak(store_name, ident, day) >= 3:
            if not was_rejected_recently(list_name, ident, "remove", now):
                due.append(ident)
        if len(due) >= MAX_REMOVAL_LINES:
            break

    if not due:
        if dead_canary:
            return "canary-dead"
        return "open" if has_open_record(list_name) else "none"

    _expire_open_candidate_only(list_name, now)
    if has_open_record(list_name):
        return "open"
    if has_batch_today(list_name, now.astimezone(timezone.utc).date()):
        return "none"

    try:
        prop = delta_batch(list_name, remove=due, today=now.astimezone(timezone.utc).date())
    except BatchError:
        return "none"
    _create_record(list_name, prop, now=now, reason="auto-removal-3d-bad")
    return "sent"


def maybe_propose_updates(
    store_name: str,
    day: date,
    now: datetime,
) -> str:
    """Propose URL updates for news entries moved 3 consecutive days to the same https target within terms_host."""
    if llm_onboarding_settings.current()[0].mode != "live":
        return "none"
    cur = read_news()
    entries = cur.get("entries") or {}
    updates: dict[str, str] = {}

    for ident in sorted(entries.keys()):
        new_url = _moved_update_url(store_name, ident, entries[ident], day)
        if new_url is None:
            continue
        if was_rejected_recently("news", ident, "update", now):
            continue
        updates[ident] = new_url

    if not updates:
        return "none"

    _expire_open_candidate_only("news", now)
    if has_open_record("news"):
        return "open"
    if has_batch_today("news", now.astimezone(timezone.utc).date()):
        return "none"

    try:
        prop = delta_batch("news", update=updates, today=now.astimezone(timezone.utc).date())
    except BatchError:
        return "none"
    _create_record("news", prop, now=now, reason="auto-update-url-3d-moved")
    return "sent"


def _probe_candidate(
    handle: str,
    *,
    client: httpx.Client | None,
    sleep: Callable[[float], None],
    clock: Callable[[], float],
    now: datetime,
) -> bool:
    """One probe request to `t.me/s/<handle>`: 200, matching prefix, newest < 14d, 20 newest >= 2h span."""
    url = f"https://t.me/s/{handle}"
    gated, own = tg_fetch._gated_client(url, client)
    if gated is None:
        return False
    pacer = tg_fetch.LedgerPacer(tg_fetch.LEDGER_KEY, weight=1, caller=tg_fetch.HALT_SOURCE, timeout_s=60.0, clock=clock)
    try:
        resp = tg_fetch._fetch_one_page(gated, url, pacer=pacer, sleep=sleep, now=now)
        if resp is None or resp.status_code != 200 or not tg_fetch._is_html(resp):
            return False
        page = tg_parse.parse_page(resp.text, handle)
        if page.state != "ok" or not page.messages:
            return False
        newest = max(m.time for m in page.messages)
        if (now.astimezone(timezone.utc) - newest) > timedelta(days=14):
            return False
        if len(page.messages) >= 20:
            recent20 = sorted((m.time for m in page.messages), reverse=True)[:20]
            span = (recent20[0] - recent20[-1]).total_seconds()
            if span < 7200:  # >240 posts/day (20 posts in <2h)
                return False
        return True
    except SourceStopped:
        raise
    except Exception:
        return False
    finally:
        if own:
            gated.close()


def maybe_propose_candidates(
    store_name: str,
    day: date,
    now: datetime,
    *,
    client: httpx.Client | None = None,
    sleep: Callable[[float], None] = lambda _s: None,
    clock: Callable[[], float] = lambda: 0.0,
) -> str:
    """Propose at most 1 Telegram candidate card from 7-day forward tally (<=3/week, 1 open/list)."""
    if llm_onboarding_settings.current()[0].mode != "live":
        return "none"
    if has_open_record("telegram"):
        return "open"
    if has_batch_today("telegram", now.astimezone(timezone.utc).date()):
        return "none"
    if _candidates_sent_last_7_days(now) >= MAX_CANDIDATES_PER_WEEK:
        return "none"

    cur = read_telegram()
    entries = cur.get("entries") or {}
    avail = available_tg_kinds(entries)
    default_kind = next((k for k in DEFAULT_CANDIDATE_KINDS if k in avail), None)
    if default_kind is None:
        return "none"

    cands = voice_commit.forward_candidates(store_name, day)
    probed = 0
    for handle in sorted(cands.keys()):
        if probed >= MAX_CANDIDATE_PROBES_PER_RUN:
            break
        if handle in entries or handle in EXCLUDED_HANDLES or handle in HELD_OUT_HANDLES:
            continue
        if was_rejected_xk(handle):
            continue
        if was_rejected_recently("telegram", handle, "add", now):
            continue
        probed += 1
        try:
            ok = _probe_candidate(handle, client=client, sleep=sleep, clock=clock, now=now)
        except SourceStopped:
            break
        if not ok:
            continue
        add_entry = {
            handle: {
                "label": handle,
                "kind": default_kind,
                "niche": "candidate channel",
                "terms_host": "telegram.org",
            }
        }
        try:
            prop = delta_batch(
                "telegram",
                add=add_entry,
                today=now.astimezone(timezone.utc).date(),
                candidate=True,
                offered_kinds=avail,
            )
        except BatchError:
            continue
        _create_record("telegram", prop, now=now, reason="auto-candidate-forwards")
        return "sent"

    return "none"
