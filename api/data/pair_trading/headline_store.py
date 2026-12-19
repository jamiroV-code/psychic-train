"""Headline store (Phase 05a Step D; contracts REF 11.1, CR-P05-5). Metadata only, 90 days rolling.

Layout under `cache.cache_root() / "pair_trading" / "headlines"`:
`items-YYYY-MM.json` (by `first_seen_at` month), `tagging_state.json`, `runs/<source_id>.json` (per-run log, the basis
of `announcement_coverage`), `instruments/<name>.json` (last instruments snapshot), `disabled/<source_id>.json` (a
source switched off after its format check failed; 05b: the marker carries `disabled_at` and expires after
`DISABLED_RETRY_S`, so the source retries once a day), `validators/<source_id>.json` (conditional-GET validators).
Every write goes through `cache._atomic_write_json`. Only `FIELDS` reach disk: no body, description or summary.
"""
from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone
from pathlib import Path

from api.data import cache

KEEP_DAYS = 90
DISABLED_RETRY_S = 86400                       # 05b Q-B6: a disabled source retries once a day
FIELDS = ("id", "lane", "publisher_id", "publisher_label", "title", "source_state", "url", "published_at",
          "first_seen_at", "coins", "story_id", "other_source_count", "is_roundup", "event_type", "scope",
          "scheduled_for", "starts_at", "ends_at")
UPDATABLE = ("story_id", "other_source_count", "is_roundup", "source_state")
TAG_FIELDS = ("coin_id", "symbol", "rule", "matched_text")


def root() -> Path:
    return cache.cache_root() / "pair_trading" / "headlines"


def _read_json(p: Path) -> dict | None:
    try:
        doc = json.loads(p.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    return doc if isinstance(doc, dict) else None


def _write_json(doc: dict, p: Path) -> None:
    p.parent.mkdir(parents=True, exist_ok=True)
    cache._atomic_write_json(doc, p)


def _month_files() -> list[Path]:
    return sorted(root().glob("items-????-??.json"))


def _items(p: Path) -> list[dict]:
    doc = _read_json(p) or {}
    return [i for i in doc.get("items", []) if isinstance(i, dict)]


def _project(item: dict) -> dict:
    out = {k: item.get(k) for k in FIELDS}
    out["coins"] = [{k: t.get(k) for k in TAG_FIELDS} for t in item.get("coins") or []]
    return out


def _t(ts: str) -> datetime:
    return datetime.fromisoformat(ts.replace("Z", "+00:00"))


def append(items: list[dict]) -> int:
    """Idempotent on `id`: a new id is added to its `first_seen_at` month; a known id keeps everything but the
    `UPDATABLE` fields. Returns the number of new items."""
    known: dict[str, Path] = {}
    files: dict[Path, list[dict]] = {}
    for p in _month_files():
        files[p] = _items(p)
        for it in files[p]:
            known[it["id"]] = p
    changed: set[Path] = set()
    new = 0
    for raw in items:
        it = _project(raw)
        p = known.get(it["id"])
        if p is not None:
            row = next(r for r in files[p] if r["id"] == it["id"])
            upd = {k: it[k] for k in UPDATABLE if row.get(k) != it[k]}
            if upd:
                row.update(upd)
                changed.add(p)
            continue
        p = root() / f"items-{it['first_seen_at'][:7]}.json"
        files.setdefault(p, [])
        files[p].append(it)
        known[it["id"]] = p
        changed.add(p)
        new += 1
    for p in sorted(changed):
        _write_json({"items": files[p]}, p)
    return new


def read(since: str | None = None, until: str | None = None, lane: str | None = None,
         coin_id: str | None = None) -> list[dict]:
    """Items ordered by `published_at`, UTC; `since`/`until` are inclusive bounds on `published_at`."""
    lo = _t(since) if since else None
    hi = _t(until) if until else None
    out = []
    for p in _month_files():
        for it in _items(p):
            t = _t(it["published_at"])
            if (lo and t < lo) or (hi and t > hi) or (lane and it.get("lane") != lane):
                continue
            if coin_id and coin_id not in {c.get("coin_id") for c in it.get("coins") or []}:
                continue
            out.append(it)
    return sorted(out, key=lambda i: (i["published_at"], i["id"]))


def get(item_id: str) -> dict | None:
    return next((i for p in _month_files() for i in _items(p) if i.get("id") == item_id), None)


def _months(since: datetime, until: datetime) -> list[str]:
    """The `YYYY-MM` months from `since` to `until`, both included."""
    out, y, m = [], since.year, since.month
    while (y, m) <= (until.year, until.month):
        out.append(f"{y:04d}-{m:02d}")
        y, m = (y + 1, 1) if m == 12 else (y, m + 1)
    return out


def count_first_seen(since: str, until: str) -> int:
    """Stored items (every lane, round-ups included) whose `first_seen_at` lies in `(since, until]`. Opens only the
    month files the window touches: items are filed by their `first_seen_at` month."""
    lo, hi = _t(since), _t(until)
    n = 0
    for month in _months(lo, hi):
        for it in _items(root() / f"items-{month}.json"):
            seen = it.get("first_seen_at")
            if isinstance(seen, str) and lo < _t(seen) <= hi:
                n += 1
    return n


def write_tagging_state(rules_hash: str, collectable: dict[str, bool]) -> None:
    _write_json({"rules_hash": rules_hash, "collectable": collectable}, root() / "tagging_state.json")


def read_tagging_state() -> dict | None:
    return _read_json(root() / "tagging_state.json")


def _runs_path(source_id: str) -> Path:
    return root() / "runs" / f"{source_id}.json"


def record_run(source_id: str, at: str, *, ok: bool, reason: str = "", items: int = 0,
               baseline: bool = False) -> None:
    doc = _read_json(_runs_path(source_id)) or {"runs": []}
    doc["runs"].append({"at": at, "ok": ok, "reason": reason, "items": items, "baseline": baseline})
    _write_json(doc, _runs_path(source_id))


def runs(source_id: str) -> list[dict]:
    return list((_read_json(_runs_path(source_id)) or {}).get("runs", []))


def last_collected_at() -> str | None:
    best = None
    for p in sorted((root() / "runs").glob("*.json")):
        for r in (_read_json(p) or {}).get("runs", []):
            if r.get("ok") and (best is None or _t(r["at"]) > _t(best)):
                best = r["at"]
    return best


def read_snapshot(name: str) -> dict | None:
    return _read_json(root() / "instruments" / f"{name}.json")


def write_snapshot(name: str, doc: dict) -> None:
    _write_json(doc, root() / "instruments" / f"{name}.json")


def disable(source_id: str, at: str, reason: str, *, retry_s: int = DISABLED_RETRY_S, strikes: int | None = None) -> None:
    """Writes the marker. `retry_s` is how long it holds (default a day); `strikes` counts refusals in a row for a
    source that backs off step by step (GDELT, owner 19-12-26)."""
    doc = {"at": at, "disabled_at": at, "reason": reason, "retry_s": retry_s}
    if strikes is not None:
        doc["strikes"] = strikes
    _write_json(doc, root() / "disabled" / f"{source_id}.json")


def clear_disabled(source_id: str) -> None:
    """Removes the marker: the source answered again."""
    (root() / "disabled" / f"{source_id}.json").unlink(missing_ok=True)


def disabled(source_id: str, now: datetime | None = None) -> dict | None:
    """The marker, or None. With `now`, a marker older than its `retry_s` (default `DISABLED_RETRY_S`) is expired
    (one retry request; a still-bad answer writes a fresh marker; CR-P05-14, Q-B6)."""
    doc = _read_json(root() / "disabled" / f"{source_id}.json")
    if doc is None or now is None:
        return doc
    try:
        age = (now.astimezone(timezone.utc) - _t(doc.get("disabled_at") or doc.get("at"))).total_seconds()
    except (TypeError, ValueError, AttributeError):
        return doc
    return None if age >= float(doc.get("retry_s") or DISABLED_RETRY_S) else doc


def read_validators(source_id: str) -> dict:
    """Conditional-GET validators per url (`etag`, `last_modified`); empty when none stored."""
    return dict((_read_json(root() / "validators" / f"{source_id}.json") or {}).get("urls", {}))


def read_cursor(source_id: str) -> int:
    """Index of the next url a rotating multi-url feed reads (stored with its validators); 0 when none."""
    c = (_read_json(root() / "validators" / f"{source_id}.json") or {}).get("cursor", 0)
    return c if isinstance(c, int) and c >= 0 else 0


def write_validators(source_id: str, by_url: dict, cursor: int = 0) -> None:
    _write_json({"urls": by_url, "cursor": cursor}, root() / "validators" / f"{source_id}.json")


def prune(now: datetime, keep_days: int = KEEP_DAYS) -> int:
    """Drop items whose `first_seen_at` and runs whose `at` are older than `keep_days`; month files are rewritten
    atomically (an emptied file keeps an empty list). Returns the number of items dropped."""
    cut = now.astimezone(timezone.utc) - timedelta(days=keep_days)
    dropped = 0
    for p in _month_files():
        items = _items(p)
        kept = [i for i in items if _t(i["first_seen_at"]) >= cut]
        if len(kept) != len(items):
            dropped += len(items) - len(kept)
            _write_json({"items": kept}, p)
    for p in sorted((root() / "runs").glob("*.json")):
        rs = (_read_json(p) or {}).get("runs", [])
        kept_runs = [r for r in rs if _t(r["at"]) >= cut]
        if len(kept_runs) != len(rs):
            _write_json({"runs": kept_runs}, p)
    return dropped
