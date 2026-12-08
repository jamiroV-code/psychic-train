"""One-time 365-day CoinGecko aggregate history backfill, row 5 (Phase 08 CG2; contracts REF 16.1-16.5; owner Q5).

    uv run --project api python api/scripts/pair_trading_coingecko_backfill.py [--dry-run] [--limit N]

Owner-run, as the same Windows user as the collector (the history is stored DPAPI-encrypted through
`coingecko_store`). For every coin of the Pair Trading list whose stored history is missing, unreadable or older than
30 days, one `/coins/{id}/market_chart?days=365&interval=daily` request through `coingecko_client.get`, so each call
passes the source gate, the Demo key and the shared ledger (`api.coingecko.com`, 9,500 a month). Requests are paced
1.5 s apart (at most 40 per 60 s) and the run stops at the first refusal (budget reached, halted, key missing or
rejected, 429). A rerun fetches only what is still due. `--dry-run` lists the coins and sends nothing.

Exit codes: 0 every due coin stored; 2 some coins failed (listed); 3 stopped by a refusal (reason printed).
"""
from __future__ import annotations

import argparse
import sys
from datetime import datetime, timezone
from pathlib import Path

_REPO_ROOT = Path(__file__).resolve().parents[2]
if str(_REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT))

from api.data.pair_trading import coingecko_market_chart as mc  # noqa: E402
from api.data.pair_trading import collector  # noqa: E402

PAUSE_S = 1.5


def run(ctx: collector.Context, *, dry_run: bool = False, limit: int | None = None, out=print) -> int:
    now = ctx.now()
    todo = mc.history_due(mc.eligible_ids(now.date()), now)
    if limit is not None:
        todo = todo[:limit]
    out(f"{len(todo)} coin(s) due for the 365-day history")
    if dry_run:
        for cid in todo:
            out(f"  would fetch {cid}")
        return 0
    failed: list[str] = []
    for i, cid in enumerate(todo):
        if i:
            ctx.sleep(PAUSE_S)
        try:
            res = mc.fetch(cid, "history", ctx=ctx, now=ctx.now())
        except ValueError:
            failed.append(f"{cid}: unreadable body")
            continue
        if res.stop:
            ctx.record_status(mc.SOURCE_ID, ok=False, at=mc.coingecko_store.iso(ctx.now()), reason=res.reason)
            out(f"stopped at {cid}: {res.reason}; {i} coin(s) stored before it")
            return 3
        if not res.ok:
            failed.append(f"{cid}: {res.reason}")
            continue
        out(f"  stored {cid}")
    ok = len(todo) - len(failed)
    if todo:
        ctx.record_status(mc.SOURCE_ID, ok=ok > 0, at=mc.coingecko_store.iso(ctx.now()), reason="; ".join(failed[:3]))
    out(f"{ok} stored, {len(failed)} failed")
    for f in failed:
        out(f"  failed {f}")
    return 2 if failed else 0


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--dry-run", action="store_true", help="list the coins due; send nothing")
    p.add_argument("--limit", type=int, default=None, help="at most this many coins")
    a = p.parse_args(argv)
    ctx = collector.Context()
    started = datetime.now(timezone.utc)
    code = run(ctx, dry_run=a.dry_run, limit=a.limit)
    print(f"finished in {(datetime.now(timezone.utc) - started).total_seconds():.0f} s, exit {code}")
    return code


if __name__ == "__main__":
    sys.exit(main())
