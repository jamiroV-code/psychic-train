---
name: slice-1a-read-model-pvl-iteration-001
description: "PVL cycle 1 of the Timetable v2 Slice 1a PLAN against the owner's Step Zero run (12-12-26, ARB/POL): six decisions recorded, five findings folded into the PLAN and slice spec rev 2.4, tool errata fixed"
date: 12-12-26
metadata:
  domain: plan
  iteration: 1
  loop_status: PASS
---

# PVL Iteration 001: Timetable v2 Slice 1a read model

**Result:** Gate: PASS, with five findings (0 FAIL), all folded into the [PLAN](slice-1a-read-model_PLAN_12-12-26.md) and the [slice spec](pair-trading-timetable-v2_slice-1a_SPEC_12-12-26.md) rev 2.4. The entry gate is met apart from the owner's "ENTER EXECUTE MODE". Input: the [Step Zero report](slice-1a-step-zero_REPORT_12-12-26.md) of the owner's data copy (12-12-26 12:27 UTC, ARB/POL, data tree unchanged).

**TL;DR:** The design holds on your data, and every Step Zero decision keeps its default. The run did find where v1's seconds go: per-coin Phase 06 loaders read the same archive days again and again (1,833 reads of 32 day folders in one call), open DuckDB 21 times, and build the conditions. v2 keeps all of that off the request path already. PVL makes the snapshot build avoid it too (read each file once, T1a-22), or the 3 s cold budget would be at risk. POL is a fine stand-in for OP.

## Step Zero decisions (slice spec 5.3)

| Measurement | Owner run | Decision |
|---|---|---|
| Default-range payload | 35 events, about 3.7 KB of stubs (estimate) | Absolute milliseconds |
| v1 encode at the default range | 0.9 ms (61 KB body) | Recorded; the 10 ms CPU cap is checked at step 11 (T1a-18) |
| Shortest gap between item-adding headline runs | 318 s (bybit-announcements); sec-filings median 616 s | Keep the 15 s hot-only debounce |
| Discovery check p95 | 4.27 ms (Windows; 6 folders, 62 entries, 36 stats) | Keep the 1 s check (PV-5) |
| Two years, all coins | 40 events, about 4.2 KB | Within 300 KB |
| Dominant cold layer | pandas and NumPy by time; per-coin loaders and conditions by call counts | Re-target the build (PV-1) |

FZ-4: point-in-time holds. 8 archive days, 27 Nov to 12 Dec 2026, with a gap from 29 Nov to 6 Dec; 580 records, none written late, none without a time or a positive circulating supply. The day before each coin's first day, `load_supply` gives `unavailable-input` for 73 coins, `missing` for 5 (four coins first archived on 7 Dec read "on 2026-11-28", one first archived on 10 Dec reads "on 2026-12-09") and the redenomination rule for 1. That confirms CR-1a-12 on real data: under the earlier wording, those 5 coins would have failed T1a-15.

## Findings

| # | Severity | Finding | Folded into |
|---|---|---|---|
| PV-1 | High | The cold cost sits in per-coin loaders, not in event volume. One v1 call reads archive days 1,833 times for 32 folders, decodes JSON 904 times and opens DuckDB 21 times. `supply.unlock_events` calls `supply.unlocks` for each of the 72 coins (schedule snapshots and revision history, plus `load_supply` and `load_price` for coins with a schedule), `_lookups` calls it again, and the Phase 08 conditions are built in the call. The price only feeds dollar measures the timetable never shows. A snapshot builder that reused these loaders would repeat this once per build (v1 cold: 13.2 s) | Slice spec 4.2 "ingest once", 4.6.1 live size from memory, new T1a-22; PLAN steps 3 to 5, blast radius (`supply.py`, `unlock_revisions.py`: pure mapper split, v1 unchanged) |
| PV-2 | Medium | The build reads every archive day folder once, and the folders grow by about four a day (one per source): 32 today, about 1,460 after a year and 2,900 after two. Using the cold profile's per-read cost, ingest is estimated at about 1 to 2 s at one year and 2 to 4 s at two years on Windows (an estimate, not a measurement) | Slice spec 8 risk with two levers in order (sha256 skip of unchanged curated members, then a two-stage prewarm where `asof` requests wait for the supply history); T1a-22 records the cold build on a synthetic two-year archive; PLAN step 11 records it on your data |
| PV-3 | Medium | The tool concluded "intraday time present: frozen 4.3 uses it for known_at". That is wrong: `observed_at` is the value time and `fetched_at` the fetch time, both before the archive write, and each run file records only `run_at`, the run's start. No write time is recorded, so frozen 4.3's condition is not met and `known_at` stays D+1 00:00 UTC, never earlier than the site could have known. A later gain is possible: if the archive job recorded a finish time per run, archive days could become known about 13 h earlier | Slice spec 5.2 item 2; tool wording fixed |
| PV-4 | Low | `tracemalloc` ran during every timed call and both `cProfile` passes, so the v1 times are upper bounds; RSS came out empty on Windows (the untyped `ctypes` call truncated the pseudo-handle on 64-bit Python). Call counts, and therefore PV-1, are unaffected | Tool fixed on the branch: timed calls without `tracemalloc`, one separate memory call, typed `ctypes`; tests added (7 pass). A rerun is optional; nothing waits on it |
| PV-5 | Low | The 1 s check costs 4.27 ms at p95 on Windows, a 15 % margin under the 5 ms budget, and listings grow by about four entries a day. On the Debian laptop `stat` is far cheaper. The check runs on the writer thread, never on the loop | Kept at 1 s; PLAN step 11 and the laptop preview re-measure it, and the tool's rule widens it to 2 s above 5 ms |

## Checked and unchanged

- **Legs:** ARB/POL is an acceptable stand-in. OP is not in the 12-12-26 top-100 universe snapshot, so it cannot be pinned in the app either. The legs only add pinned rows: pinned and unpinned calls cost the same within noise (default range 5.19 s against 4.35 s, single calls), and the FZ-4 audit covers all 79 archived coins regardless. The PLAN's command now reads ARB/POL; neither the script nor the universe changes.
- **Freshness guard:** the new routes live in the registered `pair_trading/timeline.py`, and the guard reads `generated_at` and `sources` from `models/pair_trading/timeline.py`, which v2 keeps. `PAGE_ROUTER_CONTRACTS` needs no entry.
- **Budgets on real data:** with 40 events over two years, TT-1 (50 ms p95) and the 300 KB payload are not at risk on today's data; the 20,000-event fixture still carries the scale tests (T1a-14, T1a-18).
- **The archive gap (29 Nov to 6 Dec):** "as known on" a date inside it uses the 28 Nov snapshot with Phase 06's staleness rule, and no size exists before 27 Nov. This is the data, not a defect.

Next: EXECUTE step 1 on the owner's "ENTER EXECUTE MODE".
