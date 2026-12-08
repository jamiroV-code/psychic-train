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


# --- entry builders (fictional projects on `.test` hosts; every amount a string) -------------------------------------

def event(event_id: str, *, kind: str | None = "one-off", date: str = "2026-12-20", precision: str = "day",
          end: str | None = None, tokens: str | None = "10000000", per_year: str | None = None,
          rate_basis: str | None = None, kind_text: str | None = None, label: str = "Team and advisors",
          host: str = "docs.example.test", flag: tuple[str, bool] | None = None, checked_at: str = "2026-11-20",
          published: str | None = None) -> dict:
    """One curated event row in schema order. `flag` = ("treasury_transfer" | "relocked", value)."""
    return {"event_id": event_id, "kind": kind, "kind_text": kind_text, "date": date, "date_precision": precision,
            "end": end, "tokens": tokens, "tokens_derivation": "stated" if tokens is not None else None,
            "derivation_inputs": None, "tokens_per_year": per_year, "rate_basis": rate_basis,
            "recipient_label": label,
            "treasury_transfer": flag[1] if flag and flag[0] == "treasury_transfer" else None,
            "relocked": flag[1] if flag and flag[0] == "relocked" else None,
            "flag_basis": "project-statement" if flag else None,
            "flag_source_url": f"https://{host}/blog/statement" if flag else None,
            "source_url": f"https://{host}/tokenomics", "source_published_on": published, "checked_at": checked_at,
            "reviewer": "fixture-worker"}


def rate_row(event_id: str, *, rate: str = "5", host: str = "docs.example.test", valid_from: str = "2026-11-20",
             base: str = "total-supply", stated_amount: str | None = None) -> dict:
    stated = None if stated_amount is None else {
        "amount": stated_amount, "amount_text": f"{stated_amount} staked", "source_url": f"https://{host}/staking",
        "checked_at": valid_from}
    return {"event_id": event_id, "kind": unlock_schedules.RATE_KIND, "valid_from": valid_from, "rate_percent": rate,
            "rate_text": f"Issuance is {rate}% per year", "rate_base": base, "rate_base_text": "of the supply",
            "rate_base_source_url": None, "stated_rule": None, "stated_base": stated,
            "recipient_label": "Validators", "recipient_label_source_url": None,
            "source_url": f"https://{host}/issuance", "source_published_on": None, "checked_at": valid_from,
            "reviewer": "fixture-worker"}


def entry(coin_id: str, symbol: str, status: str, events: list[dict], *, host: str = "docs.example.test",
          checked_at: str = "2026-11-20") -> dict:
    outcome = "no-schedule-stated" if status == "no-schedule-published" else "used"
    return {"format": 1, "coin_id": coin_id, "symbol": symbol, "status": status,
            "project_domains": [{"host": host, "path_prefix": "/", "evidence_url": f"https://{host}/"}],
            "checked_sources": [] if status == "not-yet-researched" else [
                {"url": f"https://{host}/tokenomics", "checked_at": checked_at, "reviewer": "fixture-worker",
                 "outcome": outcome}],
            "events": events, "onchain_checks": [],
            "review": {"status": "proposed", "batch": "B01", "approved_on": None, "approved_by": None,
                       "content_sha256": None, "record_ref": None}}
