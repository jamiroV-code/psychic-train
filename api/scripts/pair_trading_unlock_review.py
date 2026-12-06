"""Review and approval of the curated unlock-schedule files (Phase 06 Stage 1, S1-A2; decision 17). No network.

    uv run --project api python api/scripts/pair_trading_unlock_review.py show --batch B01
    uv run --project api python api/scripts/pair_trading_unlock_review.py approve --batch B01 --coins bitcoin,ripple \
        --record-ref "<report section>" --on 2026-11-28
    uv run --project api python api/scripts/pair_trading_unlock_review.py check

`show` prints one table per coin of a batch (every event field, the validation result and the hosts the page
watcher would add). `approve` runs only after the owner's written answer: it writes each named coin's `review`
block (`approved_by = "owner"`, `content_sha256`) in the one fixed file format and never changes an event; it
refuses an invalid entry, a coin outside the batch and a future date. `check` validates the whole folder and exits
non-zero on any problem. Every command takes `--root` (default: the committed folder).
"""
from __future__ import annotations

import argparse
import os
import sys
from datetime import date, datetime, timezone
from pathlib import Path

_REPO_ROOT = Path(__file__).resolve().parents[2]
if str(_REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT))

from api.data.pair_trading import unlock_schedules as us  # noqa: E402


def _today() -> date:
    return datetime.now(timezone.utc).date()


def _coin_ids() -> set[str]:
    from api.data.pair_trading import identity
    return us.coin_ids_of(identity.load_registry())


def _entries(root: Path, today: date) -> dict[str, us.CoinEntry]:
    if not root.is_dir():
        return {}
    ids = _coin_ids()
    return {p.stem: us.load_entry(p, coin_ids=ids, today=today) for p in sorted(root.glob("*.json"))}


def _batch(c: us.CoinEntry) -> str | None:
    rv = (c.entry or {}).get("review")
    return rv.get("batch") if isinstance(rv, dict) else None


def _show(root: Path, batch: str, out) -> int:
    today = _today()
    entries = {k: v for k, v in _entries(root, today).items() if _batch(v) == batch}
    if not entries:
        print(f"no entry in batch {batch} under {root}", file=out)
        return 1
    curated = us.CuratedSet(root=root, coins=entries, folder_exists=True)
    for cid, c in entries.items():
        e = c.entry or {}
        rv = e.get("review") or {}
        print(f"== {cid} ({e.get('symbol')}) status={e.get('status')} review={rv.get('status')} "
              f"batch={rv.get('batch')} approved_on={rv.get('approved_on')}", file=out)
        for d in e.get("project_domains") or []:
            print(f"   domain {d.get('host')}{d.get('path_prefix')}  evidence {d.get('evidence_url')}", file=out)
        for ch in e.get("checked_sources") or []:
            print(f"   checked {ch.get('checked_at')} {ch.get('outcome')} {ch.get('url')} ({ch.get('reviewer')})",
                  file=out)
        for ev in e.get("events") or []:
            if isinstance(ev, dict) and ev.get("kind") == us.RATE_KIND:
                print("   rate " + " | ".join(f"{k}={ev.get(k)!r}" for k in us.RATE_EVENT_KEYS), file=out)
            else:
                print("   event " + " | ".join(f"{k}={ev.get(k)!r}" for k in us.EVENT_KEYS), file=out)
        for oc in e.get("onchain_checks") or []:
            print(f"   onchain {oc.get('kind')} accounts={len(oc.get('accounts') or [])} "
                  f"source {oc.get('accounts_source_url')}", file=out)
        print("   validation: " + ("ok" if not c.problems else "; ".join(map(str, c.problems))), file=out)
        print("   watcher hosts: " + ", ".join(us.project_hosts(
            us.CuratedSet(root=root, coins={cid: c}, folder_exists=True))), file=out)
    print(f"batch {batch}: watcher would add hosts: {', '.join(us.project_hosts(curated, batch)) or '(none)'}",
          file=out)
    return 0


def _approve(root: Path, batch: str, coins: list[str], record_ref: str, on: str, out) -> int:
    today = _today()
    try:
        day = date.fromisoformat(on)
    except ValueError:
        print(f"--on {on!r} is not YYYY-MM-DD", file=out)
        return 2
    if day > today:
        print(f"--on {on} is in the future", file=out)
        return 2
    if not record_ref.strip():
        print("--record-ref is empty", file=out)
        return 2
    entries = _entries(root, today)
    ready: list[tuple[Path, dict]] = []
    for cid in coins:
        c = entries.get(cid)
        if c is None or c.entry is None:
            print(f"{cid}: no readable entry under {root}", file=out)
            return 2
        if _batch(c) != batch:
            print(f"{cid}: not in batch {batch} (batch {_batch(c)})", file=out)
            return 2
        bad = [p for p in c.problems if p.where != "review"]
        if bad:
            print(f"{cid}: invalid entry: " + "; ".join(map(str, bad)), file=out)
            return 2
        ready.append((root / f"{cid}.json", c.entry))
    for path, e in ready:
        e["review"] = {"status": "approved", "batch": batch, "approved_on": on, "approved_by": "owner",
                       "content_sha256": us.content_sha256(e), "record_ref": record_ref}
        tmp = path.with_suffix(".json.tmp")
        tmp.write_bytes(us.dump_entry(e))
        os.replace(tmp, path)
        print(f"{path.stem}: approved {on} ({e['review']['content_sha256']})", file=out)
    return 0


def _check(root: Path, out) -> int:
    entries = _entries(root, _today())
    bad = 0
    for cid, c in entries.items():
        if c.problems:
            bad += 1
            print(f"{cid}: " + "; ".join(map(str, c.problems)), file=out)
    print(f"{len(entries)} entries, {bad} with problems, "
          f"{sum(c.effective for c in entries.values())} effective", file=out)
    return 1 if bad else 0


def main(argv: list[str] | None = None, *, out=None) -> int:
    out = out or sys.stdout
    ap = argparse.ArgumentParser(prog="pair_trading_unlock_review")
    sub = ap.add_subparsers(dest="cmd", required=True)
    for name in ("show", "approve", "check"):
        p = sub.add_parser(name)
        p.add_argument("--root", type=Path, default=us.DEFAULT_ROOT)
        if name in ("show", "approve"):
            p.add_argument("--batch", required=True)
        if name == "approve":
            p.add_argument("--coins", required=True)
            p.add_argument("--record-ref", required=True)
            p.add_argument("--on", required=True)
    a = ap.parse_args(argv)
    if a.cmd == "show":
        return _show(a.root, a.batch, out)
    if a.cmd == "approve":
        return _approve(a.root, a.batch, [c.strip() for c in a.coins.split(",") if c.strip()], a.record_ref,
                        a.on, out)
    return _check(a.root, out)


if __name__ == "__main__":
    sys.exit(main())
