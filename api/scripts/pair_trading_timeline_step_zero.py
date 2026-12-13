"""Timetable v2 Slice 1a Step Zero: read-only profile of the v1 `/timeline` composition and the FZ-4 supply-archive
audit, on a copy of the owner's data (frozen Timetable v2 spec 10.1 and R.0 FZ-4; Slice 1a spec section 5).

Refuses unless `PAIR_TRADING_COLLECTOR` is exactly `0`, `SCREENER_CACHE_ROOT` names a copy (set, not the
checkout's own `api/data/cache`, and not the live root: `PT_STEP0_LIVE_ROOT`, default the owner PC's
`%LOCALAPPDATA%/my_site/data/cache`), and `--out-dir` lies outside that data root. It reads the data folder and writes
only `step_zero.json` and `step_zero.md` to `--out-dir`; it proves this by listing the data tree (path, size,
`st_mtime_ns`) before and after and reporting any difference.

Four parts:
- **inventory and check cost:** files and bytes per watched folder (Slice 1a 4.2), and the time of one discovery
  check (`os.scandir` of the watched folders plus `os.stat` of the hot files, Slice 1a 4.4 step 2);
- **collector write frequency:** from `headlines/runs/*.json`, the gaps between runs that added items, per source;
- **profile:** the first `compose` call in this process (cold; the OS page cache is not flushed, and that is stated),
  a second cold call after clearing the in-process caches under `cProfile` for the layer split, then `--calls` warm
  calls over the fixed window mix (7, 14, 30, 60, 90, 180, 365 and 731 days) and both scopes, timed without the
  profiler and again with it for call counts. Layers: file I/O, JSON decode, pydantic, other Python, and encoding
  (`model_dump_json`, timed outside `compose`). Timed calls run with `tracemalloc` off; a separate default-range
  call measures the `tracemalloc` peak, and process RSS is read after the cold call and at the end;
- **FZ-4 audit:** through `supply_archive` and the codec (DPAPI when run as the owner's Windows user; tests pass a
  fake codec), dates, counts and states only, never a CoinGecko value (F-3): first and last archive date overall
  and per coin, calendar gaps, the time granularity of `observed_at` and `fetched_at`, archive files written more
  than 24 h after their day ends, records without a time or without a positive circulating supply, and what
  `unlock_measures.load_supply` returns the day before each coin's first archived day. `observed_at` and
  `fetched_at` are a value time and a fetch time, both before the archive write, so `known_at` stays the end of
  the archive day whatever their granularity.

    PAIR_TRADING_COLLECTOR=0 SCREENER_CACHE_ROOT=<copy> uv run --project api python -m \
        api.scripts.pair_trading_timeline_step_zero --out-dir <dir outside the copy> [--long ARB --short OP]

Native frames (optional, frozen 10.1): `py-spy record --idle --native -o step0.svg -- <the command above>` (needs
Administrator on Windows, `CAP_SYS_PTRACE` on Linux).
"""
from __future__ import annotations

import argparse
import cProfile
import gc
import itertools
import json
import math
import os
import platform
import pstats
import statistics
import sys
import time
import tracemalloc
from collections import Counter, defaultdict
from collections.abc import Callable
from datetime import date, datetime, timedelta, timezone
from datetime import time as dtime
from pathlib import Path
from typing import Any

WINDOW_DAYS = (7, 14, 30, 60, 90, 180, 365, 731)
CHECK_REPEATS = 50
STUB_BYTES = 105            # bytes per event stub, absolute-ms columns (Slice 1a 4.9: 20,000 stubs, 2.1 MB)
PAYLOAD_BUDGET = 300_000    # Slice 1a 4.8: above this on owner data, PLAN switches to relative seconds
CHECK_BUDGET_MS = 5.0       # Slice 1a 5.3: a check above this widens the 1 s interval
DEBOUNCE_S = 15.0           # Slice 1a 4.4: hot-only debounce
LATE_AFTER = timedelta(hours=24)
FLAG = "PAIR_TRADING_COLLECTOR"
CACHE_ENV = "SCREENER_CACHE_ROOT"
LIVE_ENV = "PT_STEP0_LIVE_ROOT"     # the live data root to refuse; default: the owner PC's (phase-09 runbook)
LIVE_DEFAULT = Path.home() / "AppData" / "Local" / "my_site" / "data" / "cache"
REPORT_JSON, REPORT_MD = "step_zero.json", "step_zero.md"


# --------------------------------------------------------------------------------------------------- guards

def _inside(child: Path, parent: Path) -> bool:
    c = Path(os.path.normcase(os.path.abspath(child)))
    p = Path(os.path.normcase(os.path.abspath(parent)))
    return c == p or p in c.parents


def check_guards(env: dict[str, str], out_dir: Path, data_root: Path, default_root: Path) -> list[str]:
    """Every reason to refuse, in plain words; empty when the run may start."""
    reasons = []
    live = Path(env.get(LIVE_ENV) or LIVE_DEFAULT)
    if env.get(FLAG) != "0":
        reasons.append(f"{FLAG} must be exactly 0 (no collector may write while Step Zero reads); "
                       f"it is {env.get(FLAG)!r}")
    if not env.get(CACHE_ENV):
        reasons.append(f"{CACHE_ENV} is not set; point it at a copy of the data folder")
    elif os.path.normcase(os.path.abspath(data_root)) == os.path.normcase(os.path.abspath(default_root)):
        reasons.append(f"{CACHE_ENV} points at the checkout's own cache ({default_root}); use a copy")
    elif os.path.normcase(os.path.abspath(data_root)) == os.path.normcase(os.path.abspath(live)):
        reasons.append(f"{CACHE_ENV} points at the live data root ({live}); robocopy it and use the copy")
    if _inside(out_dir, data_root):
        reasons.append(f"--out-dir {out_dir} is inside the data root {data_root}; write reports elsewhere")
    return reasons


# --------------------------------------------------------------------------------------------------- helpers

def p95(values: list[float]) -> float | None:
    """Nearest-rank 95th percentile (index ceil(0.95 n) - 1)."""
    if not values:
        return None
    s = sorted(values)
    return s[max(0, math.ceil(0.95 * len(s)) - 1)]


def _ms(seconds: float) -> float:
    return round(seconds * 1000.0, 3)


def _summary(ms: list[float]) -> dict[str, Any]:
    if not ms:
        return {"n": 0}
    return {"n": len(ms), "p50_ms": round(statistics.median(ms), 3), "p95_ms": round(p95(ms), 3),
            "max_ms": round(max(ms), 3)}


def rss_mb() -> float | None:
    """Resident set size of this process; psutil when installed, else /proc (Linux) or psapi (Windows)."""
    try:
        import psutil  # type: ignore[import-not-found]
        return round(psutil.Process(os.getpid()).memory_info().rss / 2**20, 1)
    except ImportError:
        pass
    status = Path("/proc/self/status")
    if status.exists():
        for line in status.read_text().splitlines():
            if line.startswith("VmRSS:"):
                return round(int(line.split()[1]) / 1024, 1)
    if sys.platform == "win32":
        import ctypes
        from ctypes import wintypes

        class _Counters(ctypes.Structure):
            _fields_ = [("cb", wintypes.DWORD), ("PageFaultCount", wintypes.DWORD),
                        ("PeakWorkingSetSize", ctypes.c_size_t), ("WorkingSetSize", ctypes.c_size_t),
                        ("QuotaPeakPagedPoolUsage", ctypes.c_size_t), ("QuotaPagedPoolUsage", ctypes.c_size_t),
                        ("QuotaPeakNonPagedPoolUsage", ctypes.c_size_t), ("QuotaNonPagedPoolUsage", ctypes.c_size_t),
                        ("PagefileUsage", ctypes.c_size_t), ("PeakPagefileUsage", ctypes.c_size_t)]
        c = _Counters()
        c.cb = ctypes.sizeof(c)
        current = ctypes.windll.kernel32.GetCurrentProcess
        current.restype, current.argtypes = wintypes.HANDLE, []
        info = ctypes.windll.psapi.GetProcessMemoryInfo
        info.restype = wintypes.BOOL
        info.argtypes = [wintypes.HANDLE, ctypes.POINTER(_Counters), wintypes.DWORD]
        if info(current(), ctypes.byref(c), c.cb):
            return round(c.WorkingSetSize / 2**20, 1)
    return None


def tree_listing(root: Path) -> dict[str, tuple[int, int]]:
    """Every file under `root` as relative posix path -> (size, st_mtime_ns); symlinks are not followed."""
    out: dict[str, tuple[int, int]] = {}
    stack = [root]
    while stack:
        cur = stack.pop()
        try:
            with os.scandir(cur) as it:
                for e in it:
                    if e.is_dir(follow_symlinks=False):
                        stack.append(Path(e.path))
                    elif e.is_file(follow_symlinks=False):
                        st = os.stat(e.path, follow_symlinks=False)
                        out[Path(e.path).relative_to(root).as_posix()] = (st.st_size, st.st_mtime_ns)
        except (FileNotFoundError, PermissionError, NotADirectoryError):
            continue
    return out


def tree_diff(before: dict, after: dict) -> dict[str, list[str]]:
    return {"added": sorted(set(after) - set(before)), "removed": sorted(set(before) - set(after)),
            "changed": sorted(k for k in set(before) & set(after) if before[k] != after[k])}


# --------------------------------------------------------------------------------------------------- inventory

def watched(today: date) -> tuple[list[Path], list[Path]]:
    """Slice 1a 4.2 discovery set: (folders listed every check, hot files stat-ed every check)."""
    from api.analytics.pair_trading import governance, supply
    from api.data import cache
    from api.data.pair_trading import headline_store, identity, supply_archive

    heads = headline_store.root()
    folders = [heads, heads / "runs", *(supply_archive.archive_root() / s for s in supply.SUPPLY_SOURCES)]
    hot = [heads / f"items-{today:%Y-%m}.json", governance.path(), identity.path(),
           cache.CACHE_ROOT / "attention" / "universe.json"]
    for folder in folders[2:]:
        day = folder / today.isoformat()
        if day.is_dir():
            hot.extend(p for p in day.rglob("*") if p.is_file())
    return folders, hot


def inventory(today: date) -> dict[str, Any]:
    folders, hot = watched(today)
    per = {}
    for f in folders:
        files = tree_listing(f) if f.is_dir() else {}
        per[f.as_posix()] = {"exists": f.is_dir(), "files": len(files), "bytes": sum(v[0] for v in files.values()),
                             "day_folders": len({k.split("/")[0] for k in files if len(k.split("/")[0]) == 10})}
    return {"folders": per, "hot_files": [h.as_posix() for h in hot if h.exists()]}


def check_cost(today: date, repeats: int = CHECK_REPEATS) -> dict[str, Any]:
    """One discovery check: scandir each watched folder, os.stat each hot file (never DirEntry.stat)."""
    folders, hot = watched(today)
    times, listed, stated = [], 0, 0
    for _ in range(repeats):
        listed = stated = 0
        t0 = time.perf_counter()
        for f in folders:
            try:
                with os.scandir(f) as it:
                    for _e in it:
                        listed += 1
            except FileNotFoundError:
                pass
        for h in hot:
            try:
                os.stat(h)
                stated += 1
            except FileNotFoundError:
                pass
        times.append(_ms(time.perf_counter() - t0))
    out = {**_summary(times), "entries_listed": listed, "files_stated": stated, "folders": len(folders)}
    out["decision"] = ("keep the 1 s check" if (out.get("p95_ms") or 0) <= CHECK_BUDGET_MS
                       else f"widen the check interval: p95 above {CHECK_BUDGET_MS} ms")
    return out


def write_frequency(now: datetime, days: int = 7) -> dict[str, Any]:
    """Gaps between headline runs that added items, per source, over the last `days` days."""
    from api.data.pair_trading import headline_store

    runs_dir = headline_store.root() / "runs"
    since = now - timedelta(days=days)
    per, gaps_all = {}, []
    for p in sorted(runs_dir.glob("*.json")) if runs_dir.is_dir() else []:
        stamps = []
        for r in headline_store.runs(p.stem):
            try:
                at = datetime.fromisoformat(str(r.get("at", "")).replace("Z", "+00:00"))
            except ValueError:
                continue
            at = at if at.tzinfo else at.replace(tzinfo=timezone.utc)
            if at >= since and r.get("ok") and (r.get("items") or 0) > 0:
                stamps.append(at)
        stamps.sort()
        gaps = [(b - a).total_seconds() for a, b in itertools.pairwise(stamps)]
        gaps_all.extend(gaps)
        per[p.stem] = {"runs_adding_items": len(stamps),
                       "median_gap_s": round(statistics.median(gaps), 1) if gaps else None,
                       "min_gap_s": round(min(gaps), 1) if gaps else None}
    hot = headline_store.root() / f"items-{now:%Y-%m}.json"
    shortest = min(gaps_all) if gaps_all else None
    return {"window_days": days, "sources": per,
            "hot_month_file": hot.name if hot.exists() else None,
            "shortest_gap_s": round(shortest, 1) if shortest is not None else None,
            "decision": ("keep the 15 s hot-only debounce" if shortest is None or shortest >= DEBOUNCE_S
                         else f"tune the debounce: two item-adding runs {shortest:.0f} s apart")}


# --------------------------------------------------------------------------------------------------- profile

LAYER_ORDER = ("io", "decode", "pydantic", "duckdb", "pandas-numpy", "other")


def _layer(func: tuple[str, int, str]) -> str:
    path, _line, name = func
    p = path.replace("\\", "/")
    if "pydantic" in p or "pydantic" in name:
        return "pydantic"
    if "duckdb" in p or "duckdb" in name or "pyarrow" in p or "pyarrow" in name:
        return "duckdb"
    if "/pandas/" in p or "/numpy/" in p or "pandas." in name or "numpy." in name:
        return "pandas-numpy"
    if p.endswith(("json/decoder.py", "json/__init__.py")) or "_json." in name or "orjson" in name \
            or name == "<method 'decode' of 'bytes' objects>":
        return "decode"
    if p == "~" and any(k in name for k in ("io.open", "posix.stat", "nt.stat", "scandir", "listdir",
                                            "posix.lstat", "nt.lstat", "_io.", "readinto", "<method 'read'")):
        return "io"
    if p.endswith(("pathlib.py", "pathlib/_local.py")) or "/pathlib/" in p:
        return "io"
    return "other"


def layer_split(stats: pstats.Stats) -> dict[str, float]:
    tot: dict[str, float] = defaultdict(float)
    for func, (_cc, _nc, tt, _ct, _callers) in stats.stats.items():  # type: ignore[attr-defined]
        tot[_layer(func)] += tt
    return {k: _ms(tot.get(k, 0.0)) for k in LAYER_ORDER}


def top_calls(stats: pstats.Stats, prefixes: tuple[str, ...] = ("api/data/", "api/analytics/"),
              n: int = 15) -> list[dict[str, Any]]:
    rows = []
    for (path, line, name), (_cc, nc, _tt, ct, _callers) in stats.stats.items():  # type: ignore[attr-defined]
        p = os.path.normpath(path).replace("\\", "/")
        hit = next((p[p.index(pre):] for pre in prefixes if pre in p), None)
        if hit:
            rows.append({"function": f"{hit}:{line} {name}", "calls": nc, "cum_ms": _ms(ct)})
    rows.sort(key=lambda r: (-r["calls"], r["function"]))
    return rows[:n]


def top_self(stats: pstats.Stats, n: int = 12) -> list[dict[str, Any]]:
    """Functions with the most own time (any module), to name what the "other" layer holds."""
    rows = []
    for (path, line, name), (_cc, nc, tt, _ct, _callers) in stats.stats.items():  # type: ignore[attr-defined]
        p = os.path.normpath(path).replace("\\", "/")
        short = p.split("site-packages/")[-1] if "site-packages/" in p else (p[p.index("api/"):] if "api/" in p else p)
        rows.append({"function": f"{short}:{line} {name}", "layer": _layer((path, line, name)), "calls": nc,
                     "self_ms": _ms(tt)})
    rows.sort(key=lambda r: (-r["self_ms"], r["function"]))
    return rows[:n]


def _clear_caches() -> None:
    """The in-process caches the read path keeps (as in `test_timeline_latency._clear`)."""
    from api.analytics.pair_trading import screen, unlock_revisions
    from api.data.pair_trading import identity, sources, supply_archive

    supply_archive.clear_cache()
    for mod, attr in ((sources, "_LOADED"), (identity, "_LOADED"), (unlock_revisions, "_PARSED")):
        cached = getattr(mod, attr, None)
        if hasattr(cached, "clear"):
            cached.clear()
    if hasattr(screen, "clear_cache"):
        screen.clear_cache()


def _kinds(resp) -> Counter:
    c: Counter = Counter()
    for row in [*resp.rows, *resp.market_wide_rows]:
        for e in row.events:
            c[e.record.kind] += 1
    return c


def call_plan(today: date, calls: int, pinned: bool) -> list[tuple[str, str, str]]:
    """(label, start, end): each window of WINDOW_DAYS placed two thirds in the past, cycled across both scopes."""
    out = []
    for i in range(calls):
        days = WINDOW_DAYS[i % len(WINDOW_DAYS)]
        start = today - timedelta(days=round(days * 2 / 3))
        scope = "pinned" if (pinned and (i // len(WINDOW_DAYS) + i) % 2) else "all"
        out.append((f"{days}d {scope}", start.isoformat(), (start + timedelta(days=days)).isoformat()))
    return out


def _pick_legs(resp) -> tuple[str | None, str | None]:
    counts = sorted(((len(r.events), r.symbol or "", r.coin_id) for r in resp.rows if r.coin_id),
                    key=lambda t: (-t[0], t[1]))
    ids = [c for n, _s, c in counts if n > 0]
    return (ids[0] if ids else None, ids[1] if len(ids) > 1 else None)


def profile(now: datetime, long_sym: str | None, short_sym: str | None, calls: int,
            compose: Callable | None = None) -> dict[str, Any]:
    from api.analytics.pair_trading import timeline as tl
    from api.data.pair_trading import universe as universe_data

    compose = compose or tl.compose
    today = now.date()
    pu = universe_data.load(today)
    by_sym = {c.symbol: c.coin_id for c in pu.coins if c.coin_id}
    d_start, d_end = tl.default_range(now)

    def run(start, end, long, short, *, default=False):
        gc.collect()
        t0 = time.perf_counter()
        resp = compose(start, end, long, short, [], None, now=now, universe=pu, range_default=default)
        t1 = time.perf_counter()
        body = resp.model_dump_json()
        t2 = time.perf_counter()
        return resp, {"compose_ms": _ms(t1 - t0), "encode_ms": _ms(t2 - t1), "payload_bytes": len(body.encode()),
                      "events": sum(_kinds(resp).values()), "rows": len(resp.rows)}

    traced_before = tracemalloc.is_tracing()      # a caller's tracing slows every timed call; the report says so
    _clear_caches()
    first, cold = run(d_start, d_end, None, None, default=True)
    cold["rss_mb"] = rss_mb()
    long = by_sym.get(long_sym) if long_sym else None
    short = by_sym.get(short_sym) if short_sym else None
    if long_sym and long is None or short_sym and short is None:
        raise SystemExit(f"--long/--short: symbol not in the universe ({long_sym}, {short_sym})")
    if not (long_sym or short_sym):
        long, short = _pick_legs(first)

    _clear_caches()
    gc.collect()
    prof = cProfile.Profile()
    prof.enable()
    compose(d_start, d_end, None, None, [], None, now=now, universe=pu, range_default=True)
    prof.disable()
    cold_stats = pstats.Stats(prof)

    plan = call_plan(today, calls, pinned=bool(long or short))
    warm, per_window = [], defaultdict(list)
    for label, start, end in plan:
        pin = label.endswith("pinned")
        _resp, m = run(start, end, long if pin else None, short if pin else None)
        warm.append(m["compose_ms"])
        per_window[label].append(m)
    prof_w = cProfile.Profile()
    for label, start, end in plan:
        pin = label.endswith("pinned")
        gc.collect()
        prof_w.enable()
        compose(start, end, long if pin else None, short if pin else None, [], None, now=now, universe=pu)
        prof_w.disable()
    warm_stats = pstats.Stats(prof_w)

    default_all, m_all = run(d_start, d_end, None, None, default=True)
    default_pin = run(d_start, d_end, long, short, default=True)[1] if (long or short) else None
    y2_start = (today - timedelta(days=487)).isoformat()
    y2_end = (today + timedelta(days=244)).isoformat()
    full, m_full = run(y2_start, y2_end, None, None)

    started = not traced_before
    if started:
        tracemalloc.start()
    try:
        gc.collect()
        tracemalloc.reset_peak()
        compose(d_start, d_end, None, None, [], None, now=now, universe=pu, range_default=True)
        peak = round(tracemalloc.get_traced_memory()[1] / 2**20, 2)
    finally:
        if started:
            tracemalloc.stop()

    cold_layers = layer_split(cold_stats)
    dominant = max(LAYER_ORDER, key=lambda k: cold_layers[k])
    est_default = m_all["events"] * STUB_BYTES
    est_full = m_full["events"] * STUB_BYTES
    leg_symbols = {v: k for k, v in by_sym.items()}
    return {
        "universe_coins": len(pu.coins), "legs": [leg_symbols.get(long), leg_symbols.get(short)],
        "default_range": [d_start, d_end],
        "cold_first_call": {**cold, "note": "first call in this process; OS page cache not flushed"},
        "memory": {"tracemalloc_peak_mb_default_range": peak, "rss_mb_after_cold": cold["rss_mb"],
                   "rss_mb_end": rss_mb(), "tracemalloc_on_during_timing": traced_before},
        "cold_layers_ms_under_cprofile": cold_layers, "cold_dominant_layer": dominant,
        "cold_top_calls": top_calls(cold_stats), "cold_top_self": top_self(cold_stats),
        "warm": _summary(warm), "warm_calls": len(plan),
        "warm_by_window": {k: {"compose_ms": [m["compose_ms"] for m in v], "events": v[0]["events"],
                               "payload_bytes": v[0]["payload_bytes"]} for k, v in per_window.items()},
        "warm_layers_ms_under_cprofile": layer_split(warm_stats), "warm_top_calls": top_calls(warm_stats),
        "default_range_all": m_all, "default_range_pinned": default_pin,
        "default_range_kinds": dict(_kinds(default_all)),
        "two_year_all": {**m_full, "range": [y2_start, y2_end], "kinds": dict(_kinds(full))},
        "decisions": {
            "payload_encoding": {
                "estimated_stub_bytes_default_range": est_default,
                "estimated_stub_bytes_two_years": est_full,
                "basis": f"{STUB_BYTES} B per stub (Slice 1a 4.9 measurement) x events",
                "decision": ("absolute milliseconds" if est_default <= PAYLOAD_BUDGET
                             else "relative seconds (default range above 300 KB)"),
                "two_year_note": ("within 300 KB" if est_full <= PAYLOAD_BUDGET
                                  else "two years above 300 KB: the relative encoding or paging matters there")},
            "encode_ms_v1_default_range": m_all["encode_ms"],
            "plan_order": f"dominant cold layer: {dominant}"},
    }


# --------------------------------------------------------------------------------------------------- FZ-4 audit

def _has_time(v: Any) -> str:
    if not isinstance(v, str) or not v:
        return "missing"
    return "instant" if "T" in v or " " in v.strip() else "day-only"


def _positive(v: Any) -> bool:
    try:
        return float(v) > 0
    except (TypeError, ValueError):
        return False


def supply_audit(today: date, codec=None) -> dict[str, Any]:
    from api.analytics.pair_trading import unlock_measures as um
    from api.data.pair_trading import coingecko_store, sources, supply_archive

    src = um.SUPPLY_SOURCE
    days = supply_archive.dates(src)
    out: dict[str, Any] = {"source": src, "approved_for_display": sources.permits(src, "display"),
                           "archive_days": len(days),
                           "first_day": days[0].isoformat() if days else None,
                           "last_day": days[-1].isoformat() if days else None,
                           "calendar_gaps": [d.isoformat() for d in supply_archive.gaps(src, today)]}
    gran: dict[str, Counter] = {"observed_at": Counter(), "fetched_at": Counter()}
    coin_days: dict[str, list[date]] = defaultdict(list)
    late, unreadable, no_member = [], [], []
    records = missing_time = bad_circ = 0
    for d in days:
        member = supply_archive.archive_root() / src / d.isoformat() / "supply_inputs.json"
        raw = supply_archive.read_day(src, d).members.get("supply_inputs.json")
        if raw is None:
            no_member.append(d.isoformat())
            continue
        if member.exists():
            written = datetime.fromtimestamp(member.stat().st_mtime, tz=timezone.utc)
            day_end = datetime.combine(d + timedelta(days=1), dtime.min, tzinfo=timezone.utc)
            if written > day_end + LATE_AFTER:
                late.append({"day": d.isoformat(), "hours_after_day_end": round(
                    (written - day_end).total_seconds() / 3600, 1)})
        doc = coingecko_store.decode_doc(raw, codec, source_id=src)
        if doc.state != "ok":
            unreadable.append(d.isoformat())
            continue
        for rec in doc.value.get("records") or []:
            if not isinstance(rec, dict):
                continue
            records += 1
            for k, counter in gran.items():
                counter[_has_time(rec.get(k))] += 1
            if not rec.get("observed_at") and not rec.get("fetched_at"):
                missing_time += 1
            if not _positive(rec.get("circulating_supply")):
                bad_circ += 1
            if rec.get("coin_id"):
                coin_days[rec["coin_id"]].append(d)
    per_coin, before_first = {}, Counter()
    leaks = []
    for cid in sorted(coin_days):
        ds = sorted(set(coin_days[cid]))
        span = (ds[-1] - ds[0]).days + 1
        per_coin[cid] = {"first_day": ds[0].isoformat(), "last_day": ds[-1].isoformat(), "days": len(ds),
                         "days_missing_inside_span": span - len(ds)}
        probe = datetime.combine(ds[0] - timedelta(days=1), dtime(12, 0), tzinfo=timezone.utc)
        s = um.load_supply(cid, probe, codec=codec)
        before_first[f"{s.state}: {s.reason}"] += 1
        if s.circulating is not None or (s.day is not None and s.day > probe.date()):
            leaks.append(cid)
    out.update({
        "unreadable_days": unreadable, "days_without_member": no_member, "records": records,
        "time_granularity": {k: dict(v) for k, v in gran.items()},
        "known_at_basis": ("intraday observed_at or fetched_at present; both precede the archive write, so "
                           "known_at stays D+1 00:00 UTC"
                           if gran["observed_at"]["instant"] or gran["fetched_at"]["instant"]
                           else "day only: known_at = D+1 00:00 UTC"),
        "written_more_than_24h_after_day_end": late,
        "records_without_observed_or_fetched_at": missing_time,
        "records_without_positive_circulating_supply": bad_circ,
        "coins": len(per_coin), "per_coin": per_coin,
        "load_supply_day_before_first": dict(before_first),
        "later_snapshot_or_value_before_first_day": leaks,
        "outcome": ("point-in-time holds: no value before a coin's first archived day"
                    if not leaks and not late else "REPORT TO OWNER before PLAN closes"),
    })
    return out


# --------------------------------------------------------------------------------------------------- report

def _md(rep: dict[str, Any]) -> str:
    lines = [f"# Timetable v2 Slice 1a Step Zero ({rep['started_at']})", "",
             f"- Host: {rep['host']['platform']}, Python {rep['host']['python']}",
             f"- Data root: `{rep['data_root']}`", f"- Read-only: {rep['read_only']['verdict']}", ""]
    if "check_cost" in rep:
        c = rep["check_cost"]
        lines += ["## Check cost (Slice 1a 4.4 step 2)", "",
                  f"- {c['folders']} folders, {c['entries_listed']} entries listed, {c['files_stated']} files stated",
                  f"- p50 {c.get('p50_ms')} ms, p95 {c.get('p95_ms')} ms over {c['n']} checks: {c['decision']}", ""]
    if "write_frequency" in rep:
        w = rep["write_frequency"]
        lines += ["## Collector write frequency", "", "| Source | Runs adding items | Median gap (s) | Shortest (s) |",
                  "|---|---:|---:|---:|"]
        lines += [f"| {k} | {v['runs_adding_items']} | {v['median_gap_s']} | {v['min_gap_s']} |"
                  for k, v in w["sources"].items()]
        lines += ["", f"Decision: {w['decision']}", ""]
    if "profile" in rep:
        p = rep["profile"]
        lines += ["## Profile (frozen 10.1)", "",
                  f"- Universe {p['universe_coins']} coins; pinned legs {p['legs']}; default range {p['default_range']}",
                  (f"- Cold first call: compose {p['cold_first_call']['compose_ms']} ms, encode "
                   f"{p['cold_first_call']['encode_ms']} ms, {p['cold_first_call']['payload_bytes']} B, "
                   f"{p['cold_first_call']['events']} events ({p['cold_first_call']['note']})"),
                  f"- Warm ({p['warm_calls']} calls): p50 {p['warm'].get('p50_ms')} ms, p95 {p['warm'].get('p95_ms')} ms",
                  (f"- Memory: tracemalloc peak {p['memory']['tracemalloc_peak_mb_default_range']} MB (default range, "
                   f"own call); RSS {p['memory']['rss_mb_after_cold']} MB after the cold call, "
                   f"{p['memory']['rss_mb_end']} MB at the end; tracemalloc during timed calls: "
                   f"{'on (timings inflated)' if p['memory']['tracemalloc_on_during_timing'] else 'off'}"),
                  "", "| Layer | Cold (ms, under cProfile) | Warm total (ms, under cProfile) |", "|---|---:|---:|"]
        lines += [f"| {k} | {p['cold_layers_ms_under_cprofile'][k]} | {p['warm_layers_ms_under_cprofile'][k]} |"
                  for k in LAYER_ORDER]
        lines += ["", "Most-called repo functions (cold):", "", "| Function | Calls | Cumulative ms |", "|---|---:|---:|"]
        lines += [f"| `{r['function']}` | {r['calls']} | {r['cum_ms']} |" for r in p["cold_top_calls"]]
        lines += ["", "Most own time (cold, any module):", "", "| Function | Layer | Calls | Own ms |", "|---|---|---:|---:|"]
        lines += [f"| `{r['function']}` | {r['layer']} | {r['calls']} | {r['self_ms']} |" for r in p["cold_top_self"]]
        d = p["decisions"]
        lines += ["", "| Decision (Slice 1a 5.3) | Value |", "|---|---|",
                  (f"| Payload encoding | {d['payload_encoding']['decision']} (estimated "
                   f"{d['payload_encoding']['estimated_stub_bytes_default_range']} B; {d['payload_encoding']['basis']}) |"),
                  f"| Two years, all coins | {p['two_year_all']['events']} events; {d['payload_encoding']['two_year_note']} |",
                  f"| v1 encode at the default range | {d['encode_ms_v1_default_range']} ms |",
                  f"| PLAN order | {d['plan_order']} |", ""]
    if "supply_audit" in rep:
        a = rep["supply_audit"]
        lines += ["## FZ-4 supply-archive audit (Slice 1a 5.2)", "",
                  f"- Source `{a['source']}`, approved for display: {a['approved_for_display']}",
                  (f"- {a['archive_days']} archive days, {a['first_day']} to {a['last_day']}; "
                   f"{len(a['calendar_gaps'])} calendar gaps; {len(a['unreadable_days'])} unreadable days"),
                  f"- {a['records']} records; time granularity {a['time_granularity']}; {a['known_at_basis']}",
                  f"- Written more than 24 h after the day: {a['written_more_than_24h_after_day_end'] or 'none'}",
                  (f"- Records without observed_at or fetched_at: {a['records_without_observed_or_fetched_at']}; "
                   f"without a positive circulating supply: {a['records_without_positive_circulating_supply']}"),
                  f"- `load_supply` the day before each coin's first day: {a['load_supply_day_before_first']}",
                  (f"- Coins with a value or later snapshot before their first day: "
                   f"{a['later_snapshot_or_value_before_first_day'] or 'none'}"),
                  f"- Outcome: **{a['outcome']}**", ""]
    return "\n".join(lines) + "\n"


def run(out_dir: Path, *, now: datetime, long_sym: str | None = None, short_sym: str | None = None,
        calls: int = 20, codec=None, parts: tuple[str, ...] = ("inventory", "profile", "audit")) -> dict[str, Any]:
    from api.data import cache

    root = cache.cache_root()
    before = tree_listing(root)
    rep: dict[str, Any] = {"started_at": now.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
                           "data_root": root.as_posix(),
                           "host": {"platform": platform.platform(), "python": platform.python_version(),
                                    "asyncio_debug": os.environ.get("PYTHONASYNCIODEBUG")}}
    if "inventory" in parts:
        rep["inventory"] = inventory(now.date())
        rep["check_cost"] = check_cost(now.date())
        rep["write_frequency"] = write_frequency(now)
    if "profile" in parts:
        rep["profile"] = profile(now, long_sym, short_sym, calls)
    if "audit" in parts:
        rep["supply_audit"] = supply_audit(now.date(), codec=codec)
    diff = tree_diff(before, tree_listing(root))
    rep["read_only"] = {**diff, "verdict": "data tree unchanged" if not any(diff.values())
                        else "DATA TREE CHANGED: see added, removed and changed"}
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / REPORT_JSON).write_text(json.dumps(rep, indent=2, sort_keys=True, default=str) + "\n", encoding="utf-8")
    (out_dir / REPORT_MD).write_text(_md(rep), encoding="utf-8")
    return rep


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--out-dir", required=True, type=Path)
    ap.add_argument("--long")
    ap.add_argument("--short")
    ap.add_argument("--calls", type=int, default=20)
    ap.add_argument("--now", help="ISO UTC instant; default: now")
    ap.add_argument("--parts", default="inventory,profile,audit")
    a = ap.parse_args(argv)
    from api.data import cache

    reasons = check_guards(dict(os.environ), a.out_dir, cache.cache_root(), cache.DEFAULT_CACHE_ROOT)
    if reasons:
        for r in reasons:
            print(f"REFUSING: {r}", file=sys.stderr)
        return 2
    now = (datetime.fromisoformat(a.now.replace("Z", "+00:00")) if a.now else datetime.now(timezone.utc))
    now = now if now.tzinfo else now.replace(tzinfo=timezone.utc)
    rep = run(a.out_dir, now=now, long_sym=a.long, short_sym=a.short, calls=a.calls,
              parts=tuple(p.strip() for p in a.parts.split(",") if p.strip()))
    print(f"wrote {a.out_dir / REPORT_JSON} and {a.out_dir / REPORT_MD}; {rep['read_only']['verdict']}")
    return 0 if not any(rep["read_only"][k] for k in ("added", "removed", "changed")) else 1


if __name__ == "__main__":
    sys.exit(main())
