---
name: report:pair-trading-timetable-v2-slice-1a-step-zero
description: "Timetable v2 Slice 1a Step Zero on the owner's data copy (12-12-26 12:27 UTC, ARB/POL): discovery check cost, headline write frequency, v1 profile, FZ-4 supply-archive audit. Filed as produced by the tool, with the errata PVL found."
date: 12-12-26
metadata:
  type: report
  feature: pair-trading
  phase: timetable-v2-slice-1a
---

# Timetable v2 Slice 1a: Step Zero report (owner data)

- **Run:** 12-12-26 12:27 UTC on the owner's Windows PC, by the machine session of the thread "Run timetable Step Zero on cache copy"; tool `api/scripts/pair_trading_timeline_step_zero.py` at `e1d53f4`, in a temporary worktree; data root a robocopy of the live cache (11,955 files, 631 MB, 0 failed).
- **Legs:** ARB/POL. The PLAN's ARB/OP stopped with "symbol not in the universe" (OP is not in that day's top-100 snapshot); the legs only add pinned rows, and no decision depends on them.
- **Raw output:** [`slice-1a-step-zero_REPORT_12-12-26.json`](slice-1a-step-zero_REPORT_12-12-26.json) (the tool's `step_zero.json`). Neither file holds a CoinGecko value (checked: counts, dates and timings only).
- **Read by:** [PVL iteration 001](slice-1a-read-model-pvl-iteration-001_REPORT_12-12-26.md).

**Errata (PVL PV-3, PV-4; fixed in the tool after this run):**
1. `tracemalloc` was on during every timed call and the `cProfile` passes, so the v1 times below are upper bounds. Call counts are unaffected.
2. `rss_mb` is empty: on 64-bit Windows the untyped `ctypes` call truncated the process pseudo-handle.
3. The FZ-4 line "intraday time present: frozen 4.3 uses it for known_at" is wrong. `observed_at` and `fetched_at` precede the archive write, and run files record only the run's start, so `known_at` stays the end of the archive day (slice spec 5.2 item 2, rev 2.4).

---

## Tool output (verbatim)

- Host: Windows-10-10.0.19045-SP0, Python 3.12.14
- Data root: `C:/Users/jamir/Documents/step0-copy/cache`
- Read-only: data tree unchanged

### Check cost (Slice 1a 4.4 step 2)

- 6 folders, 62 entries listed, 36 files stated
- p50 3.473 ms, p95 4.267 ms over 50 checks: keep the 1 s check

### Collector write frequency

| Source | Runs adding items | Median gap (s) | Shortest (s) |
|---|---:|---:|---:|
| bls-latest | 1 | None | None |
| bybit-announcements | 17 | 5956.0 | 318.0 |
| bybit-instrument-changes | 4 | 4752.0 | 2831.0 |
| cftc-press | 1 | None | None |
| ecb-press | 3 | 33719.5 | 18767.0 |
| fed-press | 4 | 78588.0 | 24247.0 |
| fed-speeches | 2 | 197798.0 | 197798.0 |
| gdelt-crypto | 0 | None | None |
| github-advisories | 19 | 1884.5 | 1678.0 |
| github-releases | 18 | 11327.0 | 1689.0 |
| rekt-news | 1 | None | None |
| sec-filings | 126 | 616.0 | 479.0 |
| sec-press | 6 | 13111.0 | 3067.0 |
| snapshot-governance | 1 | None | None |
| status-arbitrum | 1 | None | None |
| status-base | 1 | None | None |
| status-coinbase | 2 | 209454.0 | 209454.0 |
| status-kraken | 8 | 7920.0 | 3056.0 |
| status-optimism | 0 | None | None |
| status-solana | 1 | None | None |

Decision: keep the 15 s hot-only debounce

### Profile (frozen 10.1)

- Universe 72 coins; pinned legs ['ARB', 'POL']; default range ['2026-09-13', '2027-03-12']
- Cold first call: compose 13246.24 ms, encode 1.64 ms, 61126 B, 35 events (first call in this process; OS page cache not flushed)
- Warm (20 calls): p50 4359.351 ms, p95 4686.798 ms

| Layer | Cold (ms, under cProfile) | Warm total (ms, under cProfile) |
|---|---:|---:|
| io | 1406.525 | 24292.02 |
| decode | 1394.479 | 26707.853 |
| pydantic | 61.313 | 515.716 |
| duckdb | 800.169 | 9362.164 |
| pandas-numpy | 13388.72 | 22833.443 |
| other | 5714.492 | 54116.647 |

Most-called repo functions (cold):

| Function | Calls | Cumulative ms |
|---|---:|---:|
| `api/analytics/pair_trading/conditions.py:83 _num` | 13842 | 11.494 |
| `api/analytics/pair_trading/headlines.py:43 _t` | 10222 | 48.272 |
| `api/data/pair_trading/bar_store.py:385 <genexpr>` | 6318 | 3.469 |
| `api/analytics/pair_trading/unlock_revisions.py:41 _frozen` | 5228 | 16.719 |
| `api/data/pair_trading/unlock_schedules.py:130 _pairs` | 3003 | 11.2 |
| `api/data/pair_trading/headline_store.py:59 _t` | 2726 | 12.186 |
| `api/data/cache.py:40 _same_path` | 2674 | 155.991 |
| `api/data/cache.py:95 cache_root` | 2673 | 158.633 |
| `api/analytics/pair_trading/conditions.py:158 <genexpr>` | 2310 | 0.539 |
| `api/analytics/pair_trading/governance.py:110 _t` | 2247 | 10.103 |
| `api/data/pair_trading/supply_archive.py:67 archive_root` | 2140 | 336.262 |
| `api/analytics/pair_trading/unlock_revisions.py:77 effective` | 1895 | 5.787 |
| `api/data/pair_trading/supply_archive.py:174 _listing` | 1849 | 588.791 |
| `api/data/pair_trading/supply_archive.py:153 _day_dir` | 1833 | 411.264 |
| `api/data/pair_trading/supply_archive.py:213 read_day` | 1833 | 1173.57 |

Most own time (cold, any module):

| Function | Layer | Calls | Own ms |
|---|---|---:|---:|
| `C:/Users/jamir/AppData/Roaming/uv/python/cpython-3.12-windows-x86_64-none/Lib/json/decoder.py:344 raw_decode` | decode | 904 | 1358.228 |
| `~:0 <built-in method builtins.isinstance>` | other | 910900 | 896.816 |
| `pandas/core/arrays/arrow/array.py:778 __getitem__` | pandas-numpy | 9571 | 578.475 |
| `pandas/core/construction.py:531 sanitize_array` | pandas-numpy | 5365 | 522.922 |
| `pandas/core/arrays/datetimes.py:670 __iter__` | pandas-numpy | 21820 | 501.984 |
| `pandas/core/internals/managers.py:900 _slice_take_blocks_ax0` | pandas-numpy | 5724 | 468.654 |
| `api/data/pair_trading/bar_store.py:64 _connect` | other | 21 | 407.088 |
| `api/data/pair_trading/bar_store.py:565 _batch_frames` | other | 1 | 403.2 |
| `~:0 <built-in method _duckdb.connect>` | duckdb | 21 | 396.558 |
| `api/data/pair_trading/bar_store.py:172 _query_files` | other | 9 | 346.368 |
| `pandas/core/series.py:369 __init__` | pandas-numpy | 2662 | 339.458 |
| `pandas/core/arrays/string_arrow.py:134 __init__` | pandas-numpy | 8626 | 333.222 |

| Decision (Slice 1a 5.3) | Value |
|---|---|
| Payload encoding | absolute milliseconds (estimated 3675 B; 105 B per stub (Slice 1a 4.9 measurement) x events) |
| Two years, all coins | 40 events; within 300 KB |
| v1 encode at the default range | 0.899 ms |
| PLAN order | dominant cold layer: pandas-numpy |

### FZ-4 supply-archive audit (Slice 1a 5.2)

- Source `coingecko-supply`, approved for display: True
- 8 archive days, 2026-11-27 to 2026-12-12; 8 calendar gaps; 0 unreadable days
- 580 records; time granularity {'observed_at': {'instant': 580}, 'fetched_at': {'instant': 580}}; intraday time present: frozen 4.3 uses it for known_at
- Written more than 24 h after the day: none
- Records without observed_at or fetched_at: 0; without a positive circulating supply: 0
- `load_supply` the day before each coin's first day: {'unavailable-input: no archived supply snapshot': 73, 'missing: the source did not return this coin on 2026-11-28': 4, 'missing: the source did not return this coin on 2026-12-09': 1, 'unavailable-input: redenomination without a ratio: supply and schedule units differ': 1}
- Coins with a value or later snapshot before their first day: none
- Outcome: **point-in-time holds: no value before a coin's first archived day**
