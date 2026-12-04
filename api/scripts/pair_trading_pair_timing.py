"""Read-only timing of the Phase 04 Pair endpoints and the mockup cross-check, on a copy of the pilot store (Step P4).

Refuses unless `SCREENER_CACHE_ROOT` is set and is a copy: not the real cache root, not the copy's own source
(`PT_TIMING_SOURCE`, default the pilot root), not the pilot root and not the owner checkout's `api/data/cache`
(PVL F1-3). Before timing it compares `st_mtime_ns` of three sampled partition files with the source to prove the
copy kept file times (`robocopy /E /COPY:DAT /DCOPY:T`). Each endpoint runs in a fresh process (`--one`): the first
call is the cold figure, the third the warm one; the time is `perf_counter` around `client.get` only. The OS file
cache is not flushed (stated in the output). `/collection` is timed for the B-i record only (no limit here).

The cross-check, run after the timings, computes SOL / ETH at the mockup's instant (anchor
2026-11-01 00:00 UTC, 1h, clock 2026-11-20 20:30 UTC so the newest bar is 19:00-20:00) through the real analytics
and prints each figure beside the mockup's displayed number. Nothing is written except the in-process cache.

    SCREENER_CACHE_ROOT=<copy> uv run --project api python -m api.scripts.pair_trading_pair_timing
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

PILOT_ROOT = Path(r"C:/Users/jamir/Documents/my_site-pair-trading-cache")
OWNER_CACHE = Path(r"C:/Users/jamir/Documents/my_site/api/data/cache")
LONG, SHORT = os.environ.get("PT_TIMING_LONG", "SOL"), os.environ.get("PT_TIMING_SHORT", "ETH")
LEGS = {"long": LONG, "short": SHORT}
ENDPOINTS = [  # (name, path, params, cold limit s, warm limit s)
    ("pair month 1h", "/api/pair-trading/pair", {**LEGS}, 8.0, 1.0),
    ("pair month 1h, split 0.7 (same cache entry)", "/api/pair-trading/pair", {**LEGS, "wl": "0.7"}, 8.0, 1.0),
    ("pair activity", "/api/pair-trading/pair/activity", {**LEGS}, 8.0, 1.0),
    ("pair context 1h 30d", "/api/pair-trading/pair/context", {**LEGS}, 8.0, 1.0),
    ("collection (B-i record)", "/api/pair-trading/collection", {}, None, None),
]
MOCKUP_NOW = datetime(2026, 11, 20, 20, 30, tzinfo=timezone.utc)
MOCKUP = {"ratio_0": "0.042356", "ratio_k": "0.042426", "ratio_change": "+0.17%", "long_change": "−28.61%",
          "short_change": "−28.73%", "p0_long": "$95.43", "last_long": "$68.12", "p0_short": "$2,252.94",
          "last_short": "$1,605.69", "fraction_0.5": "+0.059%", "usd_0.5": "+$0.59", "corr_long": "0.88",
          "beta_long": "1.241", "corr_short": "0.92", "beta_short": "1.222", "corr_legs": "0.89",
          "spread": "1.58% per day", "spread_bars": "720/720", "exposure": "+0.010"}


def _guard() -> Path:
    from api.data import cache

    raw = os.environ.get("SCREENER_CACHE_ROOT")
    if not raw:
        sys.exit("REFUSING: SCREENER_CACHE_ROOT is not set.")
    root = Path(raw).resolve()
    src = Path(os.environ.get("PT_TIMING_SOURCE", str(PILOT_ROOT))).resolve()
    for bad, why in ((cache.DEFAULT_CACHE_ROOT.resolve(), "the real cache"), (src, "the copy's own source"),
                     (PILOT_ROOT.resolve(), "the pilot root"), (OWNER_CACHE.resolve(), "the owner checkout's cache")):
        if root == bad:
            sys.exit(f"REFUSING: SCREENER_CACHE_ROOT points at {why} ({root}); time a robocopy copy instead.")
    return root


def _copy_check(root: Path) -> list[str]:
    src = Path(os.environ.get("PT_TIMING_SOURCE", str(PILOT_ROOT)))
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


def _fmt_rows() -> list[str]:
    """SOL / ETH at the mockup's instant through the real analytics, each beside the mockup's number."""
    from api.analytics.pair_trading import pair, pair_context

    p = pair.build_pair(LONG, SHORT, "2026-11-01T00:00Z", "1h", 0.5, 1000.0, MOCKUP_NOW)
    c = pair_context.build_context(LONG, SHORT, "1h", "30d", 0.5, MOCKUP_NOW)
    pct = lambda f, d=2: f"{'+' if f > 0 else '−'}{abs(f * 100):.{d}f}%"  # noqa: E731
    usd = lambda v: f"${v:,.2f}"  # noqa: E731
    last_ratio = next((v for v in reversed(p.ratio.values) if v is not None), None)
    got = {
        "ratio_0": f"{p.ratio.values[0]:.6f}" if p.ratio.values[0] else "none",
        "ratio_k": f"{last_ratio:.6f}" if last_ratio else "none",
        "ratio_change": pct(p.ratio_change.value) if p.ratio_change.value is not None else p.ratio_change.state,
        "long_change": pct(p.long_change.value) if p.long_change.value is not None else p.long_change.state,
        "short_change": pct(p.short_change.value) if p.short_change.value is not None else p.short_change.state,
        "p0_long": usd(p.legs.long.p0_usd or 0), "last_long": usd(p.legs.long.last_usd or 0),
        "p0_short": usd(p.legs.short.p0_usd or 0), "last_short": usd(p.legs.short.last_usd or 0),
        "fraction_0.5": pct(p.fixed_amount_result_fraction.value, 3) if p.fixed_amount_result_fraction.value
        is not None else "none",
        "usd_0.5": (("+" if p.fixed_amount_result_usd.value > 0 else "−") + usd(abs(p.fixed_amount_result_usd.value)))
        if p.fixed_amount_result_usd.value is not None else "none",
        "corr_long": f"{c.legs.long.corr_btc.value.r:.2f}" if c.legs.long.corr_btc.value else "none",
        "beta_long": f"{c.beta_long:.3f}" if c.beta_long is not None else "none",
        "corr_short": f"{c.legs.short.corr_btc.value.r:.2f}" if c.legs.short.corr_btc.value else "none",
        "beta_short": f"{c.beta_short:.3f}" if c.beta_short is not None else "none",
        "corr_legs": f"{c.corr_legs.value.r:.2f}" if c.corr_legs.value else "none",
        "spread": f"{c.pair_spread_vol_per_day.value * 100:.2f}% per day" if c.pair_spread_vol_per_day.value
        is not None else "none",
        "spread_bars": f"{c.spread_span.bars_used}/{c.spread_span.bars_expected}",
        "exposure": (("+" if c.btc_exposure_at_split.value >= 0 else "−") + f"{abs(c.btc_exposure_at_split.value):.3f}")
        if c.btc_exposure_at_split.value is not None else "none",
    }
    out = [f"mockup cross-check {LONG} / {SHORT}, anchor 2026-11-01 00:00 UTC, 1h, clock {MOCKUP_NOW:%Y-%m-%d %H:%M} UTC "
           f"(last joined bar closes {p.legs.long.last_at}):"]
    for k, want in MOCKUP.items():
        out.append(f"  {k}: {got[k]} (mockup {want}) {'equal' if got[k] == want else 'DIFFERS'}")
    return out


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
    for i, (name, _p, _q, cold_l, warm_l) in enumerate(ENDPOINTS):
        out = subprocess.run([sys.executable, "-m", "api.scripts.pair_trading_pair_timing", "--one", str(i)],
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
        print(f"{name}: HTTP {r['status']} cold {r['cold']:.2f} s, warm {r['warm']:.3f} s, {r['bytes']:,} bytes"
              f"{' (' + '; '.join(verdicts) + ')' if verdicts else ''}")
    print("\n".join(_fmt_rows()))
    print("all limits met" if ok else "A LIMIT WAS MISSED")
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
