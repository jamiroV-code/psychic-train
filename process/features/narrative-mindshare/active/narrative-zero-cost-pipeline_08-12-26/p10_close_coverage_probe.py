"""P-10 probe (read-only): how many scored Discovery coins already have daily price history.

Usage (PowerShell, from any folder; nothing is written anywhere):
    uv run --project <a worktree or clone of the repo>\api --frozen python p10_close_coverage_probe.py "<data root that holds attention\\universe.json>"

It reads only: attention/universe.json, ohlcv/<SYM>/1d.parquet (row counts from parquet metadata)
and the folder names under pair_trading/bars/. It makes no network call and opens no file for writing.
"""
import json
import sys
from pathlib import Path

import pyarrow.parquet as pq

root = Path(sys.argv[1])
snaps = json.loads((root / "attention" / "universe.json").read_text(encoding="utf-8"))["snapshots"]
latest = max(snaps, key=lambda s: s["date"])
coins = [c for c in latest["coins"] if isinstance(c, dict) and c.get("symbol")]
bars_root = root / "pair_trading" / "bars"


def ohlcv_rows(sym: str) -> int:
    p = root / "ohlcv" / sym.upper() / "1d.parquet"
    return pq.ParquetFile(p).metadata.num_rows if p.exists() else 0


def has_pair_bars_1d(cid: str) -> bool:
    d = bars_root / str(cid)
    return d.is_dir() and any(x.name == "1d" for x in d.glob("*/*/*"))


buckets = {"400+": 0, "1-399": 0, "none": 0}
pair_only = 0
rows = []
for c in coins:
    n = ohlcv_rows(c["symbol"])
    pb = has_pair_bars_1d(c.get("id", ""))
    key = "400+" if n >= 400 else ("1-399" if n else "none")
    buckets[key] += 1
    if not n and pb:
        pair_only += 1
    rows.append((c.get("rank"), c["symbol"], n, pb))

print(f"universe snapshot {latest['date']}: {len(coins)} coins; BTC 1d rows: {ohlcv_rows('BTC')}")
print(f"ohlcv 1d bars: 400+ = {buckets['400+']}, 1-399 = {buckets['1-399']}, none = {buckets['none']}")
print(f"no ohlcv 1d but pair_trading 1d bars: {pair_only}")
for r in sorted(rows, key=lambda x: (x[0] is None, x[0] or 0)):
    print(r)
