"""Per-coin onboarding ledger state machine (T223, D-31, Slice B rule v2). Pure: no I/O, no wall clock.

Document: {"rule_version": 2, "last_advanced_date", "seeded_at", "coins": {coin id: entry}}; entry keys include
ENTRY_KEYS plus optional `recent` (rolling window of up to `probation_days` snapshots) and `inactive_since`.
States: `watching` (probation), `member`, `inactive`. The day is always the snapshot's own date:
a snapshot dated on or before `last_advanced_date` changes nothing (a same-day rerun counts once), and a missing
snapshot day is neutral (there is simply no call). A snapshot without `exit_band_rank` contiguous ranks is
`unavailable` and changes nothing.

Rules (Slice B rolling probation, FR-B1, FR-B2; amendment A-CAND-1 21-12-26): a coin first seen at rank <=
`exit_band_rank` (120, a candidate) is `watching` from that day, so it is classified, placed and collected before
it can join (owner 21-12-26: "from that first day on the system should ... start collecting data on it");
over its last `probation_days` (14) snapshots it becomes a `member` when at least `probation_hits` (11) are at
rank <= `probation_rank` (105), none is above `exit_band_rank` (120) or null, the snapshots span at least
`probation_span_days` (12) calendar days inclusive, and today's rank is <= `probation_rank`.
A `member` outside the exit band for `exit_days` consecutive snapshots becomes `inactive` with `inactive_since`
stamped; a return to the band cancels that count. A `watching` coin outside the band for `exit_days` snapshots
is deleted and emits `dropped`. An `inactive` coin back in the top 100 becomes `watching` again, clears `recent`
and `inactive_since` before recording today as hit 1, and keeps its class.
"""
from __future__ import annotations

import copy
from dataclasses import dataclass, field
from datetime import date, timedelta
import re

from api.data.attention.onboarding_settings import SYMBOL_RE

ID_RE = re.compile(r"[a-z0-9][a-z0-9._-]{0,99}")
RULE_VERSION = 2


def valid_date(value) -> bool:
    if not isinstance(value, str):
        return False
    try:
        return date.fromisoformat(value).isoformat() == value
    except ValueError:
        return False


TOP = 100
MAX_UNUSABLE = 5   # ranks the snapshot may lack because the coin's symbol or id was refused at write time
STATES = ("watching", "member", "inactive")
ENTRY_KEYS = ("symbol", "state", "first_seen", "last_in_top100", "last_in_top120", "consecutive_top100",
              "consecutive_outside120", "class", "class_evidence", "class_source", "seeded", "updated")


@dataclass
class Result:
    ledger: dict
    status: str                     # advanced | seeded | same-date | unavailable | migrated | unchanged
    reason: str = ""
    events: list[tuple[str, str]] = field(default_factory=list)   # (event, coin id)
    dropped: list[dict] = field(default_factory=list)             # dropped watching rows for PIT staging


def empty() -> dict:
    return {"rule_version": RULE_VERSION, "last_advanced_date": None, "seeded_at": None, "coins": {}}


def recent_of(entry: dict) -> list[dict]:
    """Sanitized rolling window list `[{'d': ISO date, 'r': int | None}]`; malformed items are dropped."""
    raw = entry.get("recent") if isinstance(entry, dict) else None
    if not isinstance(raw, list):
        return []
    out: list[dict] = []
    for item in raw:
        if not isinstance(item, dict):
            continue
        d = item.get("d")
        r = item.get("r")
        if valid_date(d) and (r is None or (type(r) is int and r >= 1)):
            out.append({"d": d, "r": r})
    return out


def _record_recent(entry: dict, day: str, rank: int | None, window: int) -> list[dict]:
    rec = recent_of(entry)
    if not rec or rec[-1]["d"] != day:
        rec.append({"d": day, "r": rank})
    rec = rec[-max(1, window):]
    entry["recent"] = rec
    return rec


def _meets_probation(recent: list[dict], today_rank: int | None, settings) -> bool:
    if today_rank is None or today_rank > settings.probation_rank:
        return False
    if not recent:
        return False
    if any(item["r"] is None or item["r"] > settings.exit_band_rank for item in recent):
        return False
    hits = sum(1 for item in recent if item["r"] is not None and item["r"] <= settings.probation_rank)
    if hits < settings.probation_hits:
        return False
    span = (date.fromisoformat(recent[-1]["d"]) - date.fromisoformat(recent[0]["d"])).days + 1
    return span >= settings.probation_span_days


def _dropped_row(cid: str, entry: dict, last_rank: int | None) -> dict:
    return {
        "coin_id": cid,
        "symbol": entry["symbol"],
        "last_rank": last_rank,
        "first_seen": entry["first_seen"],
        "window": recent_of(entry),
    }


def band_rows(snapshot, band: int) -> dict[str, dict] | None:
    """{coin id: row} when the snapshot reaches rank `band` and at most MAX_UNUSABLE ranks below it are missing, else None.

    The live markets answer can hold a coin whose symbol the snapshot refuses (non-ASCII, P-O0); that rank stays
    unused. A truncated snapshot (no row at rank `band`) or many gaps is still `unavailable`."""
    if not isinstance(snapshot, dict) or not valid_date(snapshot.get("date")):
        return None
    rows = snapshot.get("coins")
    if not isinstance(rows, list):
        return None
    by_rank: dict[int, dict] = {}
    ids = set()
    for r in rows:
        if not isinstance(r, dict):
            return None
        rank, cid, symbol = r.get("rank"), r.get("id"), r.get("symbol")
        if (type(rank) is not int or rank < 1 or rank in by_rank
                or not isinstance(cid, str) or not ID_RE.fullmatch(cid) or cid in ids
                or not isinstance(symbol, str) or not SYMBOL_RE.fullmatch(symbol)):
            return None
        by_rank[rank] = r
        ids.add(cid)
    missing = sum(1 for k in range(1, band + 1) if k not in by_rank)
    if band not in by_rank or missing > MAX_UNUSABLE:
        return None
    return {by_rank[k]["id"]: by_rank[k] for k in sorted(by_rank)}


def _entry(row: dict, day: str, *, state: str, count: int, seeded: bool = False, cls: str = "unknown",
           source: str = "auto") -> dict:
    return {"symbol": str(row.get("symbol", "")).upper(), "state": state, "first_seen": day, "last_in_top100": day,
            "last_in_top120": day, "consecutive_top100": count, "consecutive_outside120": 0, "class": cls,
            "class_evidence": {}, "class_source": source, "seeded": seeded, "updated": day}


def seed(snapshot, settings) -> Result:
    """Owner decision O7: every coin at rank 1..100 is a `member`, class `normal` (class_source `owner`)."""
    rows = band_rows(snapshot, settings.exit_band_rank)
    if rows is None:
        return Result(empty(), "unavailable", "snapshot without contiguous ranks")
    day = snapshot["date"]
    doc = {"rule_version": RULE_VERSION, "last_advanced_date": day, "seeded_at": day, "coins": {}}
    for cid, r in rows.items():
        if r["rank"] <= TOP:
            doc["coins"][cid] = _entry(r, day, state="member", count=settings.probation_days, seeded=True,
                                       cls="normal", source="owner")
    return Result(doc, "seeded", "", [("seeded", cid) for cid in doc["coins"]])


def _step_watching(cid: str, e: dict, day: str, rank: int | None, settings, coins: dict,
                   events: list[tuple[str, str]], dropped: list[dict]) -> None:
    in100 = rank is not None and rank <= TOP
    e["consecutive_top100"] = e["consecutive_top100"] + 1 if in100 else 0
    rec = _record_recent(e, day, rank, settings.probation_days)
    if e["consecutive_outside120"] >= settings.exit_days:
        dropped.append(_dropped_row(cid, e, rank))
        del coins[cid]
        events.append(("dropped", cid))
    elif _meets_probation(rec, rank, settings):
        e["state"] = "member"
        events.append(("joined", cid))


def advance(ledger: dict, snapshot, settings, *, stamp: str | None = None) -> Result:
    rows = band_rows(snapshot, settings.exit_band_rank)
    if rows is None:
        return Result(ledger, "unavailable", "snapshot without contiguous ranks")
    day = snapshot["date"]
    last = ledger.get("last_advanced_date")
    if isinstance(last, str) and day <= last:
        return Result(ledger, "same-date", "snapshot already processed")
    doc = copy.deepcopy(ledger)
    doc["rule_version"] = RULE_VERSION
    coins: dict = doc.setdefault("coins", {})
    events: list[tuple[str, str]] = []
    dropped: list[dict] = []
    band = settings.exit_band_rank
    for cid in list(coins):
        e = coins[cid]
        r = rows.get(cid)
        rank = r["rank"] if r else None
        in100, in_band = rank is not None and rank <= TOP, rank is not None and rank <= band
        if r:
            e["symbol"] = str(r.get("symbol", e["symbol"])).upper()
        if in100:
            e["last_in_top100"] = day
        if in_band:
            e["last_in_top120"] = day
        e["consecutive_outside120"] = 0 if in_band else e["consecutive_outside120"] + 1
        e["updated"] = day
        if e["state"] == "watching":
            _step_watching(cid, e, day, rank, settings, coins, events, dropped)
        elif e["state"] == "member":
            e["consecutive_top100"] = e["consecutive_top100"] + 1 if in100 else 0
            if e["consecutive_outside120"] >= settings.exit_days:
                e["state"] = "inactive"
                e["inactive_since"] = stamp or f"{day}T00:00:00Z"
                events.append(("inactive", cid))
        elif e["state"] == "inactive" and in100:
            # Clear before append so day 1 of the return is hit 1 (hot spot).
            e.pop("inactive_since", None)
            e["recent"] = []
            _record_recent(e, day, rank, settings.probation_days)
            e.update(state="watching", consecutive_top100=1, consecutive_outside120=0)
            events.append(("returned", cid))
    for cid, r in rows.items():
        if cid not in coins and r["rank"] <= band:
            entry = _entry(r, day, state="watching", count=1 if r["rank"] <= TOP else 0)
            _record_recent(entry, day, r["rank"], settings.probation_days)
            coins[cid] = entry
            events.append(("entered", cid))
            if settings.probation_days <= 1:
                coins[cid]["state"] = "member"
    doc["last_advanced_date"] = day
    return Result(doc, "advanced", "", events, dropped)


def migrate(ledger: dict, snapshots: list[dict], settings, *, before: str) -> Result:
    """Pure one-time migration from rule v1 to v2. Writes nothing; returns migrated ledger and replay events."""
    if isinstance(ledger, dict) and ledger.get("rule_version") == RULE_VERSION:
        return Result(ledger, "unchanged", "", [])
    doc = copy.deepcopy(ledger)
    doc["rule_version"] = RULE_VERSION
    coins: dict = doc.setdefault("coins", {})
    events: list[tuple[str, str]] = []
    dropped: list[dict] = []
    band = settings.exit_band_rank

    # Stamp inactive_since on v1 inactive coins (last_in_top120 + exit_days, fallback updated).
    for e in coins.values():
        if e.get("state") == "inactive" and not e.get("inactive_since"):
            base_day = e.get("last_in_top120")
            if valid_date(base_day):
                stamp_day = (date.fromisoformat(base_day) + timedelta(days=settings.exit_days)).isoformat()
            elif valid_date(e.get("updated")):
                stamp_day = e["updated"]
            else:
                stamp_day = before
            e["inactive_since"] = f"{stamp_day}T00:00:00Z"

    watching_ids = [cid for cid, e in coins.items() if e.get("state") == "watching"]
    if watching_ids and snapshots:
        ordered = sorted(
            (s for s in snapshots if isinstance(s, dict) and valid_date(s.get("date")) and s["date"] < before),
            key=lambda s: s["date"],
        )
        # Reset recent for watching coins being replayed from snapshots.
        for cid in watching_ids:
            coins[cid]["recent"] = []
            coins[cid]["consecutive_top100"] = 0
            coins[cid]["consecutive_outside120"] = 0
        for s in ordered:
            rows = band_rows(s, band)
            if rows is None:
                continue
            day = s["date"]
            for cid in list(watching_ids):
                if cid not in coins or coins[cid].get("state") != "watching":
                    continue
                e = coins[cid]
                if day < e.get("first_seen", ""):
                    continue
                r = rows.get(cid)
                rank = r["rank"] if r else None
                in_band = rank is not None and rank <= band
                e["consecutive_outside120"] = 0 if in_band else e["consecutive_outside120"] + 1
                _step_watching(cid, e, day, rank, settings, coins, events, dropped)

    return Result(doc, "migrated", "", events, dropped)
