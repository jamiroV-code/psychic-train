"""One-time owner-run Binance Vision OI archive backfill for `perp_oi_binance` (P1c, C-5).

Usage:
    uv run --project api --frozen python api/scripts/backfill_oi_archive.py --dry-run
    uv run --project api --frozen python api/scripts/backfill_oi_archive.py --symbols BTC,ETH --days 365

Never called from the launcher or scheduled tasks. Prints one fixed-token line per coin
and a total summary line. Refuses with exit code 2 when the universe snapshot is missing,
the source row is unapproved, the venue list is missing, or the run halts.
"""

from __future__ import annotations

import argparse
import sys
from collections.abc import Sequence
from datetime import date, datetime, timezone
from pathlib import Path

import httpx

if __package__ in (None, ""):  # direct invocation
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from api.data import cache  # noqa: E402
from api.data.attention import oi_archive, universe_store  # noqa: E402


def _universe_snapshot_rows() -> list[dict] | None:
    snap = universe_store.read_latest()
    if not isinstance(snap, dict):
        return None
    rows = snap.get("coins")
    if not isinstance(rows, list) or not rows:
        return None
    return [r for r in rows if isinstance(r, dict) and r.get("symbol")]


def _universe_counts(rows: list[dict] | None) -> dict[str, int] | None:
    if not rows:
        return None
    counts: dict[str, int] = {}
    for r in rows:
        sym = str(r.get("symbol") or "").strip().upper()
        if sym:
            counts[sym] = counts.get(sym, 0) + 1
    return counts or None


def main(
    argv: Sequence[str] | None = None,
    *,
    client: httpx.Client | None = None,
    today: date | None = None,
    now: datetime | None = None,
) -> int:
    parser = argparse.ArgumentParser(description="Backfill perp_oi_binance from Binance Vision daily metrics archives.")
    parser.add_argument("--symbols", default=None, help="comma-separated symbols (default: latest universe snapshot)")
    parser.add_argument("--days", type=int, default=oi_archive.MAX_DAYS, help="days back to fill (max 365)")
    parser.add_argument("--dry-run", action="store_true", help="print planned archive counts; zero network calls")
    args = parser.parse_args(list(argv) if argv is not None else None)
    cache.require_single_root()

    run_today = today or datetime.now(timezone.utc).date()
    run_now = now or datetime(run_today.year, run_today.month, run_today.day, 12, 0, tzinfo=timezone.utc)

    rows = _universe_snapshot_rows()
    counts = _universe_counts(rows)
    if args.symbols:
        symbols = [s.strip().upper() for s in args.symbols.split(",") if s.strip()]
    elif rows:
        symbols = list(dict.fromkeys(str(r["symbol"]).strip().upper() for r in rows))
    else:
        symbols = []

    result = oi_archive.backfill(
        symbols,
        today=run_today,
        now=run_now,
        days=args.days,
        client=client,
        universe_counts=counts,
        dry_run=args.dry_run,
    )

    for c in result.coins:
        print(
            f"coin={c.symbol} status={c.status} market={c.market or '-'} "
            f"planned={c.planned} fetched={c.fetched} written={c.written} "
            f"skipped404={c.skipped_404} errors={c.errors}"
        )
    print(
        f"total: coins={len(result.coins)} planned={result.total_planned} "
        f"written={result.total_written} stopped={result.stopped}"
    )
    return 0 if result.stopped == "none" else 2


if __name__ == "__main__":
    sys.exit(main())
