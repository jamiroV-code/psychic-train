---
name: plan:pair-trading-timetable-v2-slice-1a
description: "Timetable v2 Slice 1a: server read model for /timeline (immutable IndexSnapshot, background refresh, bitemporal 'as known on', in-memory supply history, columnar v2 stubs, /timeline/events and /timeline/ledger, Server-Timing), preceded by the Step Zero profile and FZ-4 supply-archive audit"
date: 12-12-26
metadata:
  node_type: memory
  type: plan
  feature: pair-trading
  phase: timetable-v2-slice-1a
---

# Timetable v2 Slice 1a - Server read model

**Program:** pair-trading, Timetable v2 (its own project after the program closeout, PR #290)
**Date:** 12-12-26
**Complexity:** COMPLEX (first of eight slices: 1a, 1b, 2 to 7)
**Status:** PVL Gate: PASS 12-12-26 (iteration 001, [report](slice-1a-read-model-pvl-iteration-001_REPORT_12-12-26.md)); its amendments are folded in. The owner's Step Zero run is filed ([report](slice-1a-step-zero_REPORT_12-12-26.md)). Ready for EXECUTE on the owner's "ENTER EXECUTE MODE" for Slice 1a.
**SPEC (frozen):** [`pair-trading-timetable-v2_SPEC_10-12-26.md`](pair-trading-timetable-v2_SPEC_10-12-26.md) (rev 2.1, frozen 10-12-26 22:05)
**Slice spec:** [`pair-trading-timetable-v2_slice-1a_SPEC_12-12-26.md`](pair-trading-timetable-v2_slice-1a_SPEC_12-12-26.md) (VALIDATED-DRAFT rev 2.4)
**Report destination:** this folder, `slice-1a-read-model_REPORT_<dd-mm-yy>.md`
**Base:** `main` at `ec30b4d` (PR #290). The slice spec was checked at `ce42f49` and `545e24d`; `ec30b4d` adds headline-job and closeout changes outside the timeline path (`git diff --name-only 545e24d ec30b4d`).

**TL;DR:** `/timeline` stops re-reading every store on every request. One background writer keeps an immutable snapshot of all events in memory (NumPy columns plus pre-encoded details and each coin's supply history), checks the files once a second, and swaps in a new snapshot only for what changed. Requests read that snapshot with no disk access, answer in milliseconds, and can ask "as known on" any date with exact revisions and point-in-time unlock sizes. The v2 shape is served behind `?v=2`; the v1 shape stays the default until Slice 1b switches the client. Nothing is built until Step Zero has run on your data, PVL passes, and you say "ENTER EXECUTE MODE" for Slice 1a.

Quick links: [Step 0](#step-0-step-zero-research) / [Findings](#findings-from-building-step-zero) / [Steps](#ordered-steps-tdd-failing-test-first) / [Acceptance](#acceptance-criteria) / [Exit gate](#exit-gate) / [Owner decisions](#owner-decisions)

---

## Purpose

The v1 composition (`api/analytics/pair_trading/timeline.py :: compose`) reads the headline store, the unlock archive, the governance map, the supply archive and the status files, and embeds the Phase 08 conditions, on every request. Live it took 17.4 to 18.1 s under load before PR #282 and still costs seconds cold (briefing `07-goals-pain-points.md`; frozen 10.1). Slice 1a builds the read model of frozen spec 10.2 as corrected by the slice spec (CR-1a-1 to CR-1a-11), so every later slice (placement, context layers, ledger, footprints, event-aligned study) reads one consistent, fast, point-in-time index.

What this slice is not: no web change (Slice 1b owns the client), no context series (Slice 2), no new collector or source, no change to any store's write path.

## Overview

Context to load at PVL and EXECUTE: `process/context/all-context.md`, `architecture.md`, `north-star.md` (D-2), `decisions.md`, `tests/all-tests.md`; the frozen spec sections 4, 7, 10, R.0, 19; the slice spec in full; this plan.

| Need | Where today | Used by |
|---|---|---|
| Headline items and runs | `api/data/pair_trading/headline_store.py` (`root()`, `items-YYYY-MM.json`, `runs/<source>.json`) | partitions `headlines:YYYY-MM`, `headline-runs` |
| Governance map | `api/analytics/pair_trading/governance.py :: path()` | `gov-spaces` |
| Unlock archive | `api/data/pair_trading/supply_archive.py` (`dates`, `read_day`, `read_scope`, `archive_root`), `unlock_revisions.CURATED`, `supply.SUPPLY_SOURCES` | `unlocks:<day>` |
| Supply inputs | `supply_archive` + `coingecko_store.decode_doc` (codec), `unlock_measures.load_supply` | `supply-inputs:<day>`, `SupplyHistory` |
| Unlock measures and draw scale | `unlock_measures.compute`, `timeline.draw_scale` | live and `asof` sizes |
| Identity, universe | `identity.path()`, `universe_data.load` | row keys |
| Status overlay | `sources.status_path`, `_status/*.json` | `StatusOverlay` |
| v1 route and models | `api/routers/pair_trading/timeline.py`, `api/models/pair_trading/timeline.py` | v1 stays default |

## Phase completion rules

RIPER-5 as in the program: RESEARCH (Step Zero, this plan's Step 0) → PLAN (this file) → PVL → EXECUTE (tests first, one step at a time) → EVL and review → owner preview on the data copy (API :8150 with `SCREENER_REFRESH_WORKER=0` and `PAIR_TRADING_COLLECTOR=0`) → merge → timed live check. Nobody pushes to `main`; the live checkout updates only through `sync-main.ps1`.

## Entry gate (to EXECUTE)

1. Step Zero report filed in this folder (owner run, section "Step 0"), with the six decisions of slice spec 5.3 recorded in the table below. Done 12-12-26.
2. FZ-4 outcome read: "point-in-time holds", or every listed late day explained by the owner. Done: point-in-time holds, no late day.
3. CR-1a-12 decided: done, approved 12-12-26 13:22 (owner decisions).
4. PVL pass on this plan. Done 12-12-26 (iteration 001).
5. The owner's "ENTER EXECUTE MODE" for Slice 1a.

## Blast radius

**New:**
- `api/analytics/pair_trading/timeline_index.py` (`PartitionColumns`, `IndexSnapshot`, `IndexManager`)
- `api/analytics/pair_trading/timeline_select.py` (`TimelineQuery`, `select`, `facets`, `order`)
- `api/analytics/pair_trading/timeline_wire.py` (projection, detail assembly, encoding)
- `api/analytics/pair_trading/timeline_supply.py` (`SupplyHistory`, size at `asof`)
- `api/middleware/__init__.py`, `api/middleware/server_timing.py`
- Tests: `api/tests/pair_trading/{test_timeline_index.py, test_timeline_select.py, test_timeline_stubs.py, test_timeline_time_semantics.py, test_timeline_supply_asof.py, test_timeline_wire.py, test_server_timing.py, test_timeline_dependencies.py}`
- Done on the Step Zero branch: `api/scripts/pair_trading_timeline_step_zero.py`, `api/tests/pair_trading/test_timeline_step_zero.py`

**Changed:**
- `api/routers/pair_trading/timeline.py` (v2 behind `?v=2`; `/timeline/events`, `/timeline/ledger`; `async def` for the three snapshot routes)
- `api/models/pair_trading/timeline.py` (`TimelineResponseV2`, `EventStubs`, `TimelineEventsResponse`, `LedgerPage`)
- `api/main.py` (lifespan prewarm; middleware registration)
- `api/pyproject.toml`, `api/uv.lock` (`orjson==3.11.9` in `dependencies`; `hypothesis==6.173.2` in `dev`)
- `api/tests/pair_trading/no_verdict.py`, `api/tests/pair_trading/conftest.py` (Hypothesis profiles), `api/tests/pair_trading/test_timeline_router.py`
- `api/analytics/pair_trading/supply.py` and `unlock_revisions.py` (and `headlines.py` or `governance.py` where the same holds): the pure mapping split out of the loaders, which keep calling it, so v1 output is unchanged (PVL PV-1, T1a-22)
- `api/tests/tooling_guards/test_freshness_coverage_guards.py`: no change. PVL confirmed the new routes live in the registered `pair_trading/timeline.py`, and the guard reads `generated_at` and `sources` from `models/pair_trading/timeline.py`, which v2 keeps

**Untouched:** collectors, jobs and every store write path; `sources.json`; every web file; `selection.ts`; `api/analytics/pair_trading/unlock_measures.py` (its pure functions are reused; its loaders are not called by the build); `api/analytics/pair_trading/conditions.py`; the v1 `compose` (kept as the reference for TT-4 and as the default response).

---

## Step 0 - Step Zero (RESEARCH)

### What is built (branch `claude/timetable-v2-slice-1a-step-zero`)

`api/scripts/pair_trading_timeline_step_zero.py`, a read-only tool with the four changes slice spec 5.4 asks for:
- the supply audit goes through `supply_archive` and the codec (DPAPI as your Windows user; tests use `FakeCodec`), and reports only dates, counts and states, never a CoinGecko value (F-3);
- it refuses an `--out-dir` inside the data root;
- it refuses unless `PAIR_TRADING_COLLECTOR` is exactly `0`; it also refuses an unset `SCREENER_CACHE_ROOT`, the checkout's own `api/data/cache`, and the live root (`%LOCALAPPDATA%\my_site\data\cache`, or `PT_STEP0_LIVE_ROOT`);
- a seeded test runs it on the Phase 07 timeline seed world (`api/tests/pair_trading/test_timeline_step_zero.py`, 6 tests).

It lists the data tree (path, size, `st_mtime_ns`) before and after and reports any difference; the seeded run reports "data tree unchanged". Output: `step_zero.json` and `step_zero.md` in `--out-dir`.

Parts: inventory and check cost (slice spec 4.2, 4.4 step 2); collector write frequency from `headlines/runs`; profile (first cold call; a second cold call after clearing in-process caches under `cProfile`; `--calls` warm calls over 7, 14, 30, 60, 90, 180, 365 and 731 days and both scopes, timed without and then with the profiler; layers file I/O, JSON decode, pydantic, DuckDB, pandas and NumPy, other; encode time; payload bytes; event counts per kind; `tracemalloc` peak and RSS); FZ-4 audit (slice spec 5.2 items 1 to 5).

### Owner run (PowerShell, on the owner PC)

```powershell
cd C:\Users\jamir\Documents\my_site-pair-trading
git fetch origin; git switch --detach origin/claude/timetable-v2-slice-1a-step-zero

$live = "C:\Users\jamir\AppData\Local\my_site\data\cache"
$copy = "C:\Users\jamir\Documents\step0-copy\cache"
robocopy $live $copy /E /COPY:DAT /DCOPY:T /R:2 /W:1   # 2 retries, 1 s apart (the default is 1,000,000 x 30 s)
$rc = $LASTEXITCODE                                     # 0 to 7 is success; 8 or higher means a file was not copied
if ($rc -ge 8) { throw "robocopy failed (exit $rc): the copy is incomplete; do not run Step Zero" }
$env:SCREENER_CACHE_ROOT = $copy
$env:PAIR_TRADING_COLLECTOR = "0"
$env:SCREENER_REFRESH_WORKER = "0"
$env:UV_FROZEN = "1"
if ($rc -lt 8) { uv run --project api python -m api.scripts.pair_trading_timeline_step_zero --out-dir C:\Users\jamir\Documents\step0-report --long ARB --short POL } else { Write-Error "Step Zero not started (robocopy exit $rc)" }
# optional, native frames (Administrator):
# py-spy record --idle --native -o C:\Users\jamir\Documents\step0-report\step0.svg -- uv run --project api python -m api.scripts.pair_trading_timeline_step_zero --out-dir C:\Users\jamir\Documents\step0-report\pyspy --parts profile
```

The run of 12-12-26 used ARB/POL: OP is not in that day's top-100 universe snapshot, and the tool refuses a leg outside the universe. Any two listed coins serve, because the legs only add the pinned rows; every decision below and the FZ-4 audit (all 79 archived coins) are independent of them. Robocopy exits 0 to 7 on success (1 means files were copied) and 8 or higher when a file could not be copied, for example one held open by another process; in a saved script the `throw` stops it there, and when the lines are pasted one by one the guarded `uv run` line refuses to start, so Step Zero never runs on a partial copy. Run it in a fresh PowerShell process (the first call is the cold figure; the OS file cache is not flushed, which the report states). File `step_zero.md` (and `step_zero.json`) in this folder as `slice-1a-step-zero_REPORT_<dd-mm-yy>.md`. It contains no CoinGecko value by construction (tested).

### What the seeded run already shows (seed world, not your data)

| Measure | Seed value (run of 12-12-26 11:21 UTC) |
|---|---|
| Discovery check | 6 folders, 13 entries listed, 14 files stated; p95 0.07 ms (budget 5 ms) |
| v1 cold first call | 1,328 ms compose, 0.7 ms encode, 18 events, 40.7 KB |
| v1 warm, 20 calls | p50 442 ms, p95 600 ms |
| Cold layers (under `cProfile`, which inflates them) | pandas and NumPy 1,472 ms, other 867 ms, DuckDB 142 ms, file I/O 126 ms, JSON decode 17 ms, pydantic 10 ms |
| Most own time | `bar_store._query_files` 141 ms, `bar_store._connect` 121 ms (11 DuckDB connections, `_duckdb.connect` 115 ms), `bar_store._batch_frames` 108 ms, then pandas array work: the embedded Phase 08 conditions (`conditions.build_conditions("1d", now)`) |
| Repeated helper calls in one cold request | `cache.cache_root` 549, `sources.permits` 281, `sources._read_status` 208 (50 ms), `supply_archive._listing` 204 (34 ms) |

So on the seed the dominant v1 cost is the embedded conditions block, which the v2 stub response does not carry (frozen 7.1: conditions move to `/timeline/context` in Slice 2). Your data decides whether that also holds live (frozen 10.1: if another layer dominates, PLAN re-targets first).

### Owner run (12-12-26 12:27 UTC, ARB/POL, Windows 10, tool at `e1d53f4`)

Report: [slice-1a-step-zero_REPORT_12-12-26.md](slice-1a-step-zero_REPORT_12-12-26.md) (and `.json`). Data tree unchanged; copy of 11,955 files, 631 MB, 0 failed.

| Measure | Value |
|---|---|
| v1 cold first call | 13,246 ms compose, 1.6 ms encode, 35 events, 61 KB |
| v1 warm, 20 calls | p50 4,359 ms, p95 4,687 ms; 7 to 731 days and pinned or not all cost about the same |
| Why v1 is slow (cold call counts) | 1,833 archive-day reads for 32 day folders, 904 JSON decodes, 21 DuckDB connections; `supply.unlock_events` calls `supply.unlocks` for each of the 72 coins (schedule snapshots, revision history and, for coins with a schedule, `load_supply` and `load_price`), and the Phase 08 conditions are built in the call |
| Caveat | `tracemalloc` ran during every timed call and under `cProfile`, and RSS came out empty on Windows: the times above are upper bounds. Both are fixed in the tool (PVL PV-4); a rerun is optional, since no decision below depends on these times |

### Decisions Step Zero feeds (slice spec 5.3)

| Measurement | Default until the run | Decision rule | Value (owner run) and decision |
|---|---|---|---|
| Default-range payload (estimated stubs: events × 105 B) | absolute ms | relative seconds if above 300 KB | 35 events, about 3.7 KB: absolute ms |
| v1 encode time at the default range | recorded only | the 10 ms CPU cap (T1a-18) is checked on your data | 0.9 ms for the 61 KB v1 body; T1a-18 at step 11 |
| Shortest gap between item-adding headline runs | 15 s hot-only debounce | tune if two runs land within 15 s | 318 s (bybit-announcements; sec-filings median 616 s): keep 15 s |
| Discovery check p95 | 1 s check | widen if above 5 ms | 4.27 ms on Windows (6 folders, 62 entries, 36 stats): keep 1 s. Watch: 15 % margin, listings grow by about four entries a day; re-measured at step 11 and on the Linux laptop, widened to 2 s if above 5 ms (PV-5) |
| Two-year, all-coins event count | within 300 KB | relative encoding or paging matters there if above | 40 events, about 4.2 KB: within budget |
| Dominant cold layer | PLAN order below | re-target first if not covered by the design | pandas and NumPy by time; by call counts, the per-coin Phase 06 loaders and the embedded conditions. The request path already avoids both; the build is re-targeted by PV-1 (ingest once, T1a-22, steps 3 to 5) |

---

## Findings from building Step Zero

| # | Finding | Effect on this plan |
|---|---|---|
| F-1 | Slice spec 5.2 item 5 and T1a-15 say `load_supply` the day before a coin's first archived day returns `unavailable-input` "no archived supply snapshot". That holds only for coins present from the archive's first day. For a coin first archived later, Phase 06 `load_supply` finds an earlier day without that coin and returns `missing` "the source did not return this coin on <day>" (seen in the seeded audit: 1 coin `unavailable-input`, 5 coins `missing`). Both give no value, so point-in-time holds; but T1a-15 also demands equality with Phase 06 state and reason, so its two clauses conflict for those coins | CR-1a-12, approved 12-12-26 13:22 and applied in slice spec rev 2.3 (4.6.1, 5.2 item 5, T1a-15): the supply lookup mirrors Phase 06 exactly. Before the archive's first day: `unavailable-input` "no archived supply snapshot"; after it but before the coin's first day: `missing` "the source did not return this coin on <newest archive day ≤ asof>". A shared `SupplyArchive` holds the archive's day list, and each coin's `SupplyHistory` is aligned to it |
| F-2 | Phase 06 `load_supply` marks a snapshot `stale` when its observed time is older than `stale_after_seconds` relative to `now` | Under `asof`, `SupplyHistory` applies the same rule relative to `asof`, so T1a-15's "same state and reason" holds for stale days too (tested) |
| F-3 | The v1 response embeds the Phase 08 conditions; the v2 stubs do not (frozen 7.1) | Carry to the Slice 1b PLAN: the live Timeline's conditions lane (a Phase 07 EVL property to keep) must not disappear between Slice 1b and Slice 2. Either 1b keeps reading the v1 `conditions_context` until Slice 2, or v2 carries it until then. Slice 1a is unaffected (v1 stays the default) |
| F-4 | The repo's scripts are flat `api/scripts/pair_trading_*.py` (12 of them) | The tool is `api/scripts/pair_trading_timeline_step_zero.py`, not `api/scripts/pair_trading/…` (slice spec rev 2.2 records it) |
| F-5 | One cold v1 request calls `cache.cache_root` 549 times and reads status files 208 times on the seed | Not fixed in v1 (out of scope); the v2 path reads status from the in-memory `StatusOverlay` (T1a-1) |

PVL iteration 001 adds PV-1 to PV-5 (its report); their effects are folded into the steps above and below.

Carried from the freeze (R.0): FZ-3 (NaN-aware centred moments) belongs to the Slice 2 PLAN; FZ-4 is Step 0's audit.

---

## Ordered steps (TDD: failing test first)

Each step: write its failing tests, make them pass, run the step's tests and the pair-trading guards, commit. One commit per step; the PR opens after step 11.

| # | Step | Files | Tests first (IDs) |
|---|---|---|---|
| 1 | Dependencies and test profile: declare `orjson==3.11.9`; `hypothesis==6.173.2` in `dev`; Hypothesis profiles `ci` (derandomize, `deadline=None`, 200 examples, `print_blob`) and `dev` | `api/pyproject.toml`, `api/uv.lock`, `api/tests/pair_trading/conftest.py` | T1a-21 (`test_timeline_dependencies.py`: `uv export --frozen --no-dev` lists `orjson==3.11.9` with no marker; `hypothesis` only in `dev`) |
| 2 | Models: `EventStubs`, `TimelineResponseV2`, `TimelineEventsResponse` (`items`, `missing_ids`), `LedgerPage`; `snapshot_gen` and `index_as_of` | `api/models/pair_trading/timeline.py`, `no_verdict.py` | T1a-13; schema half of TT-4 (no title, link, provenance or footprint in stubs) |
| 3 | Partitions and ingest: one `PartitionColumns` builder per partition kind of slice spec 4.2; fingerprint `(rel_path, st_size, st_mtime_ns, st_ino)`; `effective_at` / `known_at` per frozen 4.3 (day precision known at D+1 00:00); ingest validation (`end < start`, missing `known_at` dropped and counted). Ingest once (slice spec 4.2, PV-1): each partition file read and decoded once; unlock and revision rows from the curated day entries through the pure mappers split out of `supply.unlocks` / `unlock_events` and `unlock_revisions.history` (v1 keeps calling them); no per-coin loader, no bar read, no conditions | `timeline_index.py`; `supply.py`, `unlock_revisions.py` (pure split) | TT-5 (`test_timeline_time_semantics.py`, one fixture per kind), T1a-9; the existing Phase 06 and 07 tests unchanged and green |
| 4 | Supply history: ingest `supply-inputs:<day>` through the codec into the shared `SupplyArchive` (`day`, `day_end_ms`, `day_state`, `day_reason`) and per-coin `SupplyHistory` (`returned`, `circulating`, `observed_ms`, `coin_rule`) aligned to it; vectorised size at `asof` with `searchsorted`, in Phase 06's order (slice spec 4.6.1, CR-1a-12); live sizes from the same arrays at `now` (no `load_supply` per coin); F-2 behaviour | `timeline_supply.py` | T1a-15 (golden against Phase 06 `compute` and Phase 07 `draw_scale` for every (unlock row, supply day) pair, states and reasons included; the fixture holds a coin present from the archive's first day, a coin first archived later, and a day with an unreadable member; Hypothesis: adding or changing a supply day after `asof` changes no value at `asof`) |
| 5 | Snapshot: concatenate and sort; intrinsic `iflags` (revised, known_after_event, open_end); interval index with the 30-day short/long split and prefix max (CR-1a-1); `rev_seq`, tombstones and `superseded_ms` (CR-1a-8); detail segments and revision fragments (4.8.2); arrays read-only; no reference cycle | `timeline_index.py` | T1a-8 (per-entity oracle, 1,000 seeded cases), T1a-7, T1a-14 (64 MB on the 20,000-event fixture), T1a-22 (each partition file opened once; DuckDB, the per-coin loaders and `build_conditions` patched to raise; cold build recorded on the seed and on a synthetic two-year archive) |
| 6 | Selection core: `select(snap, q)`, facets, order, server paging; one core for `/timeline` and `/timeline/ledger` | `timeline_select.py` | TT-2 (Hypothesis, 1,000 windows and `asof` values; boundaries as explicit examples), TT-6 |
| 7 | Wire: per-request projection of `row`, `inside_bar`, `both_legs`, `in_span` (4.8.1); detail assembly from segments; `orjson` encoder with `OPT_SERIALIZE_NUMPY` and a `_refuse` default; `notice_s` in detail and ledger | `timeline_wire.py` | T1a-16, T1a-17, T1a-11, TT-4 (detail equals v1 `compose` field by field; strict JSON), T1a-10, T1a-20 |
| 8 | Manager: `prewarm` on a daemon thread with a single-flight `asyncio.Event`; `poke` at most once a second; check = `scandir` of the watched folders + `os.stat` of hot and fixed files (never `DirEntry.stat`); refresh under a non-blocking lock; 15 s hot-only debounce, immediate reload for cold or new partitions; Windows `PermissionError` retries (10, 20, 40 ms); last-good partition with `stale` and its reason; `StatusOverlay` | `timeline_index.py` | TT-3 (`RuleBasedStateMachine`), TT-67 (barrier test, 50 readers), T1a-2 to T1a-6, T1a-19 |
| 9 | Server-Timing: pure ASGI middleware; phases `snap` (with `desc="g<gen>"`, the snapshot generation), `slice`, `facets`, `ser`, `tot`, exactly the names and order of slice spec 4.11; `Timing-Allow-Origin` echoes a configured origin only, with `Vary: Origin` | `api/middleware/` | T1a-12 (including the five names in order and `desc` holding only `g<gen>`) |
| 10 | Routes: `/timeline?v=2`, `/timeline/events` (≤ 200 ids, `asof`), `/timeline/ledger`; `async def`; v2 handlers read `manager.current` and `manager.status` once and do no I/O. `/timeline` stays one route, so its v1 branch (the default until Slice 1b; blocking store reads and DuckDB in `compose()`) runs as one function through `await anyio.to_thread.run_sync(...)`: universe load, leg, range and kind checks, `compose()`, and the encoding (`TypeAdapter(TimelineResponse)` validate, then `dump_json(by_alias=True)`), returned as a `Response`. The encoding goes in the thread too, because FastAPI 0.141 validates and serializes a returned model on the loop for an `async def` route. Same worker pool and 40-token limiter as today's sync route, same bytes, same 422s (slice spec 4.10); lifespan prewarm and middleware in `main.py` | `routers/pair_trading/timeline.py`, `main.py`, `test_timeline_router.py` | T1a-1 (I/O patched to raise on the v2 branch; v1 off the loop: `compose` and its encoding run on a worker thread, never the loop's thread; a `?v=2` request and `/api/health` complete while a v1 request is held inside a patched `compose`; v1 body byte-identical to the current sync route on the seeded fixture; v1 422 cases unchanged), T1a-18 (10 ms p95 CPU cap on the 731-day all-coins query), the router half of TT-4 and TT-6 |
| 11 | Timed check on the owner data copy | none | TT-1 (≤ 50 ms p95 over 200 random windows, cold ≤ 3 s) and T1a-18 recorded from `Server-Timing`; the cold build and the discovery check p95 recorded (PV-2, PV-5). A cold build above 3 s applies the levers of slice spec 8 in order before the PR |

If Step Zero names a dominant cold layer that steps 3 to 8 do not remove, that work moves to the front (frozen 10.1) and this table is re-ordered before EXECUTE.

## Acceptance criteria

The frozen TT-1 to TT-6 and TT-67, plus T1a-1 to T1a-22, exactly as in slice spec section 6 (T1a-15 as amended by CR-1a-12). Exit to Slice 1b per slice spec section 7: Step Zero report filed with its decisions; all criteria green, TT-1 and T1a-18 recorded on the owner's data copy; v1 kept as the default, off the event loop, with v2 behind `?v=2` until Slice 1b merges; all existing gates green.

## Exit gate

Run once after the last edit, from the worktree root:

```powershell
$env:UV_FROZEN = "1"
uv run --project api python -m pytest api/tests/pair_trading -q
# Expected: all passed (new and existing)
uv run --project api python -m pytest api/tests/tooling_guards -q
# Expected: all passed (202 on ec30b4d plus any new guard)
uv run --project api python -m pytest api/ -q
# Expected: no failure beyond the saved baseline (process/context/tests/all-tests.md)
uv run --project api ruff check api/analytics/pair_trading api/middleware api/routers/pair_trading api/scripts/pair_trading_timeline_step_zero.py
# Expected: All checks passed
uv export --project api --frozen --no-dev | Select-String "orjson|hypothesis"
# Expected: orjson==3.11.9 only, no marker
cd web; pnpm tsc --noEmit; pnpm vitest run; cd ..
# Expected: unchanged (no web file changed)
git diff --check
# Expected: empty
```

## Blockers that would justify BLOCKED

- Step Zero cannot run on the owner PC (DPAPI, robocopy or `uv` failure): the FZ-4 audit and decisions stay pending.
- The FZ-4 audit lists archive days written more than 24 h late that the owner cannot explain: point-in-time sizes would need a different `known_at` rule (frozen 4.3), which is an owner decision.
- `orjson` 3.11.9 fails to install on the Debian 13 laptop (checked on Linux x86_64 in this container; the laptop is checked at the owner preview).

## Owner decisions

No question is open. Decided 12-12-26 13:22:

| # | Decision | Applied in |
|---|---|---|
| CR-1a-12 | Approved: for a coin first archived after the archive began, a size "as known on" a date before its first day mirrors Phase 06 exactly: `unavailable-input` "no archived supply snapshot" before the archive's first day, `missing` "the source did not return this coin on <day>" after it | Slice spec 4.6.1, 5.2 item 5, T1a-15; Step 4 |
| v1 dispatch | The v1 branch of the shared `async def /timeline` route runs through `await anyio.to_thread.run_sync(...)`, encoding included, until Slice 1b removes it | Slice spec 4.10, T1a-1, exit criterion 3; Step 10 |
| Server-Timing names | `snap` (with `desc="g<gen>"`), `slice`, `facets`, `ser`, `tot`, as slice spec 4.11 | Step 9, T1a-12 |
| Step 0 copy | `robocopy … /R:2 /W:1` with an exit-code check (8 or higher stops the run) | Step 0 |

## Phase loop progress

| Step | State | Evidence |
|---|---|---|
| RESEARCH: Step Zero tool | Done 12-12-26 | `api/scripts/pair_trading_timeline_step_zero.py`; 6 tests pass; seeded report above |
| RESEARCH: Step Zero run on owner data | Done 12-12-26 12:27 UTC (ARB/POL) | `slice-1a-step-zero_REPORT_12-12-26.md` and `.json` |
| PLAN | Done; owner fixes of 12-12-26 13:22 and the PVL amendments applied (this file) | |
| PVL | Pass, iteration 001 (12-12-26) | `slice-1a-read-model-pvl-iteration-001_REPORT_12-12-26.md` |
| EXECUTE | Steps 1 to 11 done 12-12-26 (worker TTv2-1a, branch `claude/timetable-v2-slice-1a`, draft PR); at review for D-8 (section-wide gates) | [REPORT](slice-1a-read-model_REPORT_12-12-26.md) headings 5, 6, 8 |
| EVL and review | Not started: independent review and the EVL gate run | |
| Owner preview, merge, live check | Not started | |

## Touchpoints

- Slice 1b (client): v2 shape, `snapshot_gen`, `/timeline/events` for the inspector, `?v=2` removal, and F-3 (keep the conditions lane until Slice 2).
- UI upgrade spec (`pair-trading-ui-upgrade_12-12-26`, in the project files): reuses the read model for the Screen events group (its 7.1), the Server-Timing middleware and the encoder rules (its 9.2).
- Linux laptop move: `st_ino` in the fingerprint (T1a-6 on both platforms).

## Public contracts

- `GET /api/pair-trading/timeline?v=2` → `TimelineResponseV2` (frozen 7.1 with CR-1a-5, CR-1a-11)
- `GET /api/pair-trading/timeline/events?ids=&asof=` → `TimelineEventsResponse {items, missing_ids}` (frozen 7.2 with CR-1a-5, CR-1a-10)
- `GET /api/pair-trading/timeline/ledger` → `LedgerPage` (frozen 7.2)
- `Server-Timing` on every API response; `Timing-Allow-Origin` for configured origins only
- v1 `GET /api/pair-trading/timeline` unchanged (default)

## Verification evidence

Filled at EXECUTE (12-12-26, worker TTv2-1a); full detail in the [REPORT](slice-1a-read-model_REPORT_12-12-26.md) heading 6.

| Evidence | Value |
|---|---|
| Tests per step | T1a-21 4; models 7; TT-5/T1a-9 7; T1a-15 5 (incl. a Hypothesis property); index and writer 17 (incl. TT-3 state machine, TT-67, T1a-14, T1a-22); TT-2 4; wire 9; Server-Timing 7; router 84 with the existing router tests (incl. T1a-1, T1a-18, TT-6 over 60 sort/facet/asof cases); section-wide gates 171 of 171 after D-8 |
| Owner data copy, cold build | 1.887 s first process (cold OS cache), 0.62 to 0.72 s after; 1,334 rows, 22 partitions, 0 anomalies |
| TT-1 | `Server-Timing` `tot` p95 4.70 ms over 200 random windows (p50 3.02 ms) |
| T1a-18 | 731-day all-coins: loop side p95 0.08 ms, payload work p95 2.04 ms (worker thread, D-6) |
| Discovery check (PV-5) | p95 6.24 ms > 5 ms: check interval widened to 2 s (D-10) |
| Two-year synthetic archive (PV-2) | 15 to 16.6 s cold on Windows, 14.4 s of it `open()`; recorded, not a gate |
| Exit gate | REPORT heading 6 |

## Resume and execution handoff

Resume from the phase loop table. Step Zero and PVL are done. The next action is the owner's "ENTER EXECUTE MODE" for Slice 1a; then EXECUTE step 1 on a new branch `claude/timetable-v2-slice-1a`, from `claude/timetable-v2-slice-1a-step-zero` (it holds the tool, both specs and this PLAN) or from `main` once that branch is merged.
