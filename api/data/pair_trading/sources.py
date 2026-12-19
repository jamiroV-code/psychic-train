"""Source registry and per-source approval gate (contracts REF section 6, C-12).

`sources.json` lists every candidate source with its approval record. `permits(source_id, action)` is the gate:
anything but an `approved` row whose scope grants the action is refused, an unknown id or action included (fail
closed). Adapters build their HTTP client only through `gated_client`, so a refused source never gets a client.

A malformed file fails loudly with the row named; it is never read as "nothing approved".

Per-source run status lives in `cache/pair_trading/_status/<source_id>.json` (written atomically, resolved at call
time so `SCREENER_CACHE_ROOT` and tests redirect it); `/section` reads it through `status_rows`. A failure keeps
the last success time and dates the outage with `unavailable_since`.

The registry path is `PAIR_TRADING_SOURCES_PATH` when set (read at call time), else the committed file.
"""
from __future__ import annotations

import json
import os
import re
from dataclasses import dataclass
from datetime import date, datetime, timezone
from pathlib import Path
from typing import Callable, TypeVar

from api.data import cache
from api.models.pair_trading.common import SourceStatus

ENV = "PAIR_TRADING_SOURCES_PATH"
DEFAULT_PATH = Path(__file__).resolve().parent / "sources.json"
ACTIONS = ("collect", "retain", "display", "retain_raw")
APPROVAL_STATES = ("pending", "approved", "rejected")
ID_RE = re.compile(r"^[a-z0-9]+(-[a-z0-9]+)*$")
C = TypeVar("C")


class SourcesError(ValueError):
    """The source registry is invalid or a source id is unknown; the message names the row."""


@dataclass(frozen=True)
class SourceRow:
    id: str
    label: str
    family: str
    hosts: tuple[str, ...]
    docs_url: str | None
    key_required: bool
    phase: str
    approval: dict
    stale_after_seconds: int | None


def path() -> Path:
    raw = os.environ.get(ENV)
    return Path(raw) if raw else DEFAULT_PATH


def _check(raw, index: int) -> SourceRow:
    sid = raw.get("id") if isinstance(raw, dict) else None
    where = f"sources: row {sid!r}" if isinstance(sid, str) else f"sources: row #{index}"
    if not isinstance(sid, str) or not ID_RE.fullmatch(sid):
        raise SourcesError(f"{where}: id must be kebab-case")
    for key in ("label", "family", "phase"):
        if not isinstance(raw.get(key), str) or not raw[key].strip():
            raise SourcesError(f"{where}: {key} must be a non-empty string")
    hosts = raw.get("hosts")
    if not isinstance(hosts, list) or not all(isinstance(h, str) and h for h in hosts):
        raise SourcesError(f"{where}: hosts must be a list of host names")
    if raw.get("docs_url") is not None and not isinstance(raw["docs_url"], str):
        raise SourcesError(f"{where}: docs_url must be a string or null")
    if not isinstance(raw.get("key_required"), bool):
        raise SourcesError(f"{where}: key_required must be true or false")
    stale = raw.get("stale_after_seconds")
    if stale is not None and (not isinstance(stale, int) or isinstance(stale, bool) or stale <= 0):
        raise SourcesError(f"{where}: stale_after_seconds must be a positive integer or null")
    ap = raw.get("approval")
    if not isinstance(ap, dict) or ap.get("status") not in APPROVAL_STATES:
        raise SourcesError(f"{where}: approval.status must be one of {', '.join(APPROVAL_STATES)}")
    scope = ap.get("scope")
    if not isinstance(scope, dict) or set(scope) != set(ACTIONS) or not all(
            isinstance(v, bool) for v in scope.values()):
        raise SourcesError(f"{where}: approval.scope must hold exactly {', '.join(ACTIONS)} as true or false")
    if ap["status"] == "approved":
        if not isinstance(ap.get("date"), str) or not ap["date"]:
            raise SourcesError(f"{where}: an approved row needs approval.date")
        try:
            date.fromisoformat(ap["date"])
        except ValueError as exc:
            raise SourcesError(f"{where}: approval.date {ap['date']!r} is not YYYY-MM-DD") from exc
        if not isinstance(ap.get("record_ref"), str) or not ap["record_ref"].strip():
            raise SourcesError(f"{where}: an approved row needs approval.record_ref")
    return SourceRow(id=sid, label=raw["label"], family=raw["family"], hosts=tuple(hosts),
                     docs_url=raw.get("docs_url"), key_required=raw["key_required"], phase=raw["phase"],
                     approval=ap, stale_after_seconds=stale)


_LOADED: dict[Path, tuple[tuple[int, int], dict[str, SourceRow]]] = {}


def load() -> dict[str, SourceRow]:
    """Every row, file order. Raises `SourcesError` naming the row on any defect. The rows are kept per path with the
    file's (mtime_ns, size): a request reads one stat, and a changed file is read and validated again."""
    p = path()
    try:
        st = os.stat(p)
        key = (st.st_mtime_ns, st.st_size)
        hit = _LOADED.get(p)
        if hit is not None and hit[0] == key:
            return dict(hit[1])
        doc = json.loads(p.read_bytes().decode("utf-8"))
    except (OSError, ValueError) as exc:
        raise SourcesError(f"sources: cannot read {p}: {exc}") from exc
    rows = doc.get("sources") if isinstance(doc, dict) else None
    if not isinstance(rows, list):
        raise SourcesError(f"sources: {p} must hold a 'sources' list")
    out: dict[str, SourceRow] = {}
    for i, raw in enumerate(rows):
        row = _check(raw, i)
        if row.id in out:
            raise SourcesError(f"sources: duplicate id {row.id!r}")
        out[row.id] = row
    _LOADED[p] = (key, out)
    return dict(out)


def get(source_id: str) -> SourceRow:
    rows = load()
    if source_id not in rows:
        raise SourcesError(f"sources: unknown source id {source_id!r}")
    return rows[source_id]


def permits(source_id: str, action: str, rows: dict[str, SourceRow] | None = None) -> bool:
    """True only for an `approved` row whose scope grants `action`. Unknown id or action: False. `rows` lets a
    request pass the registry it loaded once, so every check in that request reads the same file state."""
    row = (load() if rows is None else rows).get(source_id)
    if row is None or action not in ACTIONS:
        return False
    return row.approval["status"] == "approved" and row.approval["scope"][action] is True


def gated_client(source_id: str, action: str, factory: Callable[[], C]) -> C | None:
    """The only way an adapter gets a client: `factory` runs only when `permits` says yes."""
    return factory() if permits(source_id, action) else None


def status_path(source_id: str) -> Path:
    return cache.cache_root() / "pair_trading" / "_status" / f"{source_id}.json"


# Parsed status files by path, kept with the file's (mtime_ns, size): a request reads each file's stat and parses it
# again only when a write changed it, so a recorded run is seen on the next call, as before.
_STATUS: dict[Path, tuple[tuple[int, int], dict | None]] = {}


def _read_status(source_id: str) -> dict | None:
    p = status_path(source_id)
    try:
        st = os.stat(p)
    except OSError:
        return None
    key = (st.st_mtime_ns, st.st_size)
    hit = _STATUS.get(p)
    if hit is None or hit[0] != key:
        try:
            doc = json.loads(p.read_text(encoding="utf-8"))
        except OSError:
            return None
        except ValueError:
            doc = None
        hit = _STATUS[p] = (key, doc if isinstance(doc, dict) else None)
    return dict(hit[1]) if hit[1] is not None else None


def record_status(source_id: str, *, ok: bool, at: str, reason: str = "") -> None:
    """Record one run: a success clears the outage; a failure keeps the last success and the first failure time.
    `reason` is stored either way (a success may carry a note, e.g. partial errors; T-P06-1, 2026-11-28)."""
    get(source_id)
    prev = _read_status(source_id) or {}
    if ok:
        doc = {"last_success_at": at, "unavailable_since": None, "last_attempt_at": at, "reason": reason}
    else:
        doc = {"last_success_at": prev.get("last_success_at"),
               "unavailable_since": prev.get("unavailable_since") or at, "last_attempt_at": at, "reason": reason}
    p = status_path(source_id)
    p.parent.mkdir(parents=True, exist_ok=True)
    cache._atomic_write_json(doc, p)


def _parse(ts: str) -> datetime:
    if len(ts) == 10:
        return datetime.fromisoformat(ts).replace(tzinfo=timezone.utc)
    return datetime.fromisoformat(ts.replace("Z", "+00:00"))


def _state(row: SourceRow, last_success: str | None, since: str | None, now: datetime) -> str:
    if row.approval["status"] != "approved":
        return "not-approved"
    if since:
        return "unavailable"
    if not last_success:
        return "not-collected-yet"
    if row.stale_after_seconds is not None and (now - _parse(last_success)).total_seconds() > row.stale_after_seconds:
        return "stale"
    return "ok"


def _reason_code(raw) -> str | None:
    """CR-P06-REASON: the stored reason as one closed code (`sanitize_pair_trading_reason`), None when empty."""
    if not isinstance(raw, str) or not raw.strip():
        return None
    from api.data.supervisor_adapters import sanitize_pair_trading_reason   # heavy module: load on first reason
    return sanitize_pair_trading_reason(raw)


INTERNAL_SOURCES = ("attention-universe", "attention-narratives")


def status_rows(*, total: int, covered: dict[str, int], now: datetime,
                internal_success: dict[str, str | None] | None = None,
                rows: dict[str, SourceRow] | None = None) -> list[SourceStatus]:
    """One `SourceStatus` per registry row, file order; the one status-row builder of every route (R-5).

    A source this site does not fetch itself (`INTERNAL_SOURCES`) takes its last success from the coin list (the
    universe snapshot date, the narratives file date), resolved here by `universe.internal_success` unless the caller
    passes `internal_success` from a list it already loaded. A recorded failure of such a source still turns its row
    `unavailable` with `unavailable_since` and the reason, as for every other source."""
    rows = load() if rows is None else rows
    internal = internal_success
    if internal is None and any(sid in rows for sid in INTERNAL_SOURCES):
        from api.data.pair_trading import universe as universe_data   # imports the attention stack: load on use
        internal = universe_data.internal_success()
    internal = internal or {}
    out = []
    for sid, row in rows.items():
        st = _read_status(sid) or {}
        last, since = st.get("last_success_at"), st.get("unavailable_since")
        reason = _reason_code(st.get("reason"))
        if sid in internal:
            last = internal[sid] or last
        if sid == INTERNAL_SOURCES[0] and not since:   # a snapshot file that gives no list (R-5/R-6)
            from api.data.pair_trading import universe as universe_data
            failed = universe_data.list_failure(now.date())
            if failed:
                since, reason = failed
        out.append(SourceStatus(source_id=sid, label=row.label, family=row.family,
                                state=_state(row, last, since, now), last_success_at=last,
                                unavailable_since=since, covered=covered.get(sid, 0), total=total,
                                reason=reason))
    return out
