"""Read-only timing of the Phase 03 Screen endpoints on a copy of the pilot store (Phase 03 Step P4).

Refuses unless `SCREENER_CACHE_ROOT` is set and is not the real cache root (as `seed_e2e_pair_trading._guard`).
Before timing it compares `st_mtime_ns` of three sampled partition files with the source store
(`PT_TIMING_SOURCE`, default the Phase 02 preview store) to prove the copy kept file times. Each endpoint runs in a
fresh process (`--one`): the first call is the cold figure, the third the warm one; the time is `perf_counter`
around `client.get` only (app import and `TestClient` start excluded). The OS file cache is not flushed (stated in
the output). Nothing is written except the in-process result cache.

    SCREENER_CACHE_ROOT=<copy> uv run --project api python -m api.scripts.pair_trading_screen_timing
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
import time
from pathlib import Path

DEFAULT_SOURCE = Path(r"C:/Users/jamir/AppData/Local/Temp/pt_p02preview/store")
GRID_SYMBOL = os.environ.get("PT_TIMING_SYMBOL", "SOL")
ENDPOINTS = [  # (name, path, params, cold limit s, warm limit s or None, size limit bytes or None)
    ("screen month 1h usd", "/api/pair-trading/screen", {}, 8.0, 2.0, None),
    ("screen month 1h btc", "/api/pair-trading/screen", {"mode": "btc"}, 8.0, 2.0, None),
    ("screen at MAX_POINTS (bars:2000 1h)", "/api/pair-trading/screen", {"anchor": "bars:2000"}, 8.0, None, 3_000_000),
    ("co-movement 1h 30d", "/api/pair-trading/screen/co-movement", {"tf": "1h", "window": "30d"}, 8.0, 3.0, None),
    ("co-movement grid", "/api/pair-trading/screen/co-movement/grid", {"symbol": GRID_SYMBOL}, 8.0, 1.5, None),
    ("collection (B-i record)", "/api/pair-trading/collection", {}, None, None, None),
]


def _guard() -> Path:
    from api.data import cache

    raw = os.environ.get("SCREENER_CACHE_ROOT")
    if not raw:
        sys.exit("REFUSING: SCREENER_CACHE_ROOT is not set.")
    root = Path(raw).resolve()
    if root == cache.DEFAULT_CACHE_ROOT.resolve():
        sys.exit(f"REFUSING: SCREENER_CACHE_ROOT points at the real cache ({root}).")
    return root


def _copy_check(root: Path) -> list[str]:
    src = Path(os.environ.get("PT_TIMING_SOURCE", str(DEFAULT_SOURCE)))
    files = sorted((root / "pair_trading" / "bars").glob("*/*/*/1h/*.parquet"))
    sample = [files[0], files[len(files) // 2], files[-1]] if len(files) >= 3 else files
    out = []
    for p in sample:
        rel = p.relative_to(root)
        s = src / rel
        same = s.exists() and s.stat().st_mtime_ns == p.stat().st_mtime_ns
        out.append(f"  {rel.as_posix()}: mtime {'kept' if same else 'DIFFERS'}")
    return out


def _one(index: int) -> None:
    from fastapi.testclient import TestClient

    from api.main import app

    name, path, params, *_ = ENDPOINTS[index]
    client = TestClient(app)
    times, size, status = [], 0, 0
    for _ in range(3):
        t0 = time.perf_counter()
        r = client.get(path, params=params)
        times.append(time.perf_counter() - t0)
        size, status = len(r.content), r.status_code
    print(json.dumps({"name": name, "status": status, "cold": times[0], "warm": times[2], "bytes": size}))


def main() -> int:
    if len(sys.argv) == 3 and sys.argv[1] == "--one":
        _guard()
        _one(int(sys.argv[2]))
        return 0
    root = _guard()
    print(f"store copy: {root}")
    print("copy check (st_mtime_ns against the source):")
    print("\n".join(_copy_check(root)))
    print("timer: perf_counter around client.get only; app import and TestClient start excluded; one fresh process "
          "per endpoint; OS file cache not flushed (state as found)")
    ok = True
    for i, (name, _p, _q, cold_l, warm_l, size_l) in enumerate(ENDPOINTS):
        out = subprocess.run([sys.executable, "-m", "api.scripts.pair_trading_screen_timing", "--one", str(i)],
                             capture_output=True, text=True, env=os.environ.copy())
        line = (out.stdout.strip().splitlines() or ["{}"])[-1]
        try:
            r = json.loads(line)
        except ValueError:
            print(f"{name}: FAILED\n{out.stderr[-2000:]}")
            ok = False
            continue
        verdicts = []
        if cold_l is not None:
            verdicts.append(f"cold<{cold_l}s {'met' if r['cold'] < cold_l else 'MISSED'}")
            ok &= r["cold"] < cold_l
        if warm_l is not None:
            verdicts.append(f"warm<{warm_l}s {'met' if r['warm'] < warm_l else 'MISSED'}")
            ok &= r["warm"] < warm_l
        if size_l is not None:
            verdicts.append(f"size<{size_l / 1e6:.0f} MB {'met' if r['bytes'] < size_l else 'MISSED'}")
            ok &= r["bytes"] < size_l
        print(f"{name}: HTTP {r['status']} cold {r['cold']:.2f} s, warm {r['warm']:.3f} s, {r['bytes']:,} bytes"
              f"{' (' + '; '.join(verdicts) + ')' if verdicts else ''}")
    print("all limits met" if ok else "A LIMIT WAS MISSED")
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
