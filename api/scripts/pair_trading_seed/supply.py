"""Supply fixture writers for the Pair Trading E2E and the Phase 06 Stage 2a tests (S2-H1).

Every archive day goes through the real first-write-wins writer (`supply_archive.write_member`, run date injected);
the CoinGecko supply member is encrypted through `coingecko_store.encode_doc` (real DPAPI under Playwright, the fake
codec under pytest). The curated manifest is built with the real validator, so `effective` means what it means in
the daily one-shot.
"""
from __future__ import annotations

import copy
import hashlib
from datetime import date

from api.data.pair_trading import coingecko_store, supply_archive, unlock_schedules

CURATED, SUPPLY = "curated-unlock-schedules", "coingecko-supply"


def approve(entry: dict, on: str, batch: str = "B01") -> dict:
    """A copy of `entry` approved by the owner on `on`, with the content hash of its current content."""
    e = copy.deepcopy(entry)
    e["review"] = {"status": "approved", "batch": batch, "approved_on": on, "approved_by": "owner",
                   "content_sha256": None, "record_ref": "fixture"}
    e["review"]["content_sha256"] = unlock_schedules.content_sha256(e)
    return e


def write_curated_day(d: date, entries: dict[str, dict | None], *, universe: list[dict] | None = None) -> dict:
    """One `curated-unlock-schedules` day: `entries` maps coin id -> entry (None: a universe coin with no file).
    Returns the manifest's coin rows."""
    ids = set(entries)
    manifest = {}
    for cid, e in sorted(entries.items()):
        if e is None:
            manifest[cid] = {"has_file": False, "file_sha256": None, "status": "not-yet-researched",
                             "review_status": None, "approved_on": None, "batch": None, "effective": False,
                             "problems": []}
            continue
        raw = unlock_schedules.dump_entry(e)
        problems = unlock_schedules.validate_entry(e, coin_ids=ids, today=d, expected_id=cid)
        rv = e.get("review") or {}
        supply_archive.write_member(CURATED, d, f"schedules/{cid}.json", raw, {}, run_date=d)
        manifest[cid] = {"has_file": True, "file_sha256": hashlib.sha256(raw).hexdigest(), "status": e.get("status"),
                         "review_status": rv.get("status"), "approved_on": rv.get("approved_on"),
                         "batch": rv.get("batch"), "effective": not problems and rv.get("status") == "approved",
                         "problems": [str(p) for p in problems]}
    rows = universe if universe is not None else [{"symbol": cid.upper(), "coin_id": cid} for cid in sorted(ids)]
    supply_archive.write_member(CURATED, d, "universe.json", supply_archive.json_bytes(
        {"reason": "snapshot", "as_of": d.isoformat(), "coins": rows}), {}, run_date=d)
    supply_archive.write_member(CURATED, d, "manifest.json", supply_archive.json_bytes(
        {"read_at": f"{d.isoformat()}T12:00:00Z", "coins": manifest}), {}, run_date=d)
    return manifest


def write_supply_day(d: date, records: list[dict], *, codec=None) -> None:
    """One `coingecko-supply` day holding `records` (supply projection rows), encrypted like the one-shot writes it."""
    day = d.isoformat()
    member = {"format": supply_archive.FORMAT, "kind": "dated-history", "label": coingecko_store.LABEL,
              "archive_date": day, "snapshot_fetched_at": f"{day}T11:00:00Z",
              "records": [{**r, "date": day, "label": coingecko_store.LABEL} for r in records]}
    supply_archive.write_member(SUPPLY, d, "supply_inputs.json", coingecko_store.encode_doc(member, codec), {},
                                run_date=d)
