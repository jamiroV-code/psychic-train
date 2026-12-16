---
name: pt-ui-2c1-report
description: "Worker report for PT-UI-2c1 (Coverage tab): GET /api/pair-trading/coverage (bar coverage per coin and interval against retention from the series summaries, supply curation, governance space, headline families over the retention window) and the Coverage tab on /pair-trading with the /collection telemetry and no collector control."
date: 15-12-26
metadata:
  domain: pair-trading
  task: PT-UI-2c1
  branch: claude/pt-ui-2c1-coverage-tab
---

# PT-UI-2c1 report: Coverage tab

## 1. Task ID

PT-UI-2c1. PLAN: `PT-UI-2c1_PLAN_15-12-26.md`. Envelope: `PT-UI-2c1_REF_15-12-26.md`.

## 2. Outcome

**Done; stopped at review.** Steps 0 to 8 are committed and pushed, and the draft PR is open. The exit gate passes except for two known baseline E2E failures (`pair:221`, `headlines:82`) and the flaky tests named in heading 6.

## 3. Summary

- **The route.** `GET /api/pair-trading/coverage` is a sync route in `routers/pair_trading/collection.py`. It serves:
  - Per universe coin: its primary series. For each interval (1m, 15m, 1h, 1d): `stored`, `expected`, `first_bar`, `last_bar`, `gap_count`, `retention_days` and `source_id`, all read from `_summary.json` (no bar file read). A coin with no primary series gets a state code instead: `no-market-data-source`, `identity-unverified` or `not-collected-yet`.
  - `supply`: exactly what `/supply/coverage`'s own function serves for the coin.
  - `governance`: `mapped`, `not-mapped` or `map-unreadable`.
  - `headline_families`: counts over the 90-day window, each item counted once, in 2b1's columnar shape. A family that is not counted has `count: null`, never 0.
- **The tab.**
  - The Coverage tab is built (`ScreenTabs`).
  - Each interval cell shows "stored of expected", a muted `<meter>` and "kept N days". The first and last bar are in the cell's hover text and accessible name.
  - Venue cells reuse `MarketCell`. The tab also shows the supply and governance phrases and one headline-family line.
  - `CollectionStatus` sits in a closed disclosure and loads only when opened. A link points to `/system`.
  - A failed `/coverage` shows one note.
- R5: `/coverage` on the seeded stack takes 116 ms cold and 59 ms cached (median of 10).

### Step 0 records

| Check | Record |
|---|---|
| R1 | On `c7a9b35` (12:53 to 13:05 UTC):<br>• `test_universe_router`, the two no-verdict files and `test_section_source_failure` plus tooling guards: 429 passed and 74 errors in `test_section_source_failure` (fixture setup `AssertionError`). That run overlapped my step-1 pytest. Re-run on main code alone, `test_recorded_failure[gdelt-crypto]` passed. On the branch the whole file passed twice: 230/230 at 13:33 and inside the exit gate. I treat the errors as caused by two heavy runs at once, not as a baseline.<br>• `tsc`: clean.<br>• vitest `components/pair-trading`: 38 files, 398 passed. |
| R2 | `_load_summary` gives per partition `rows`, `first`, `last` and `gaps`. Stored = sum of rows. Gaps follow `series_stats`' rule. No parquet read: `test_route_reads_no_bar_file` patches `_read_files`, `_scan_parts`, `_connect`, `read_bars`, `series_stats` and `pd.read_parquet` to raise, and the route still answers. |
| R3 | Hand count over the test world: exchange 3, news 1. The served counts equal it (`test_families_count_each_item_once_and_match_the_hand_count`). |
| R4 | `supply_analytics.coverage(now, symbols)` is called once per request. It reads the archive manifest and snapshots only, with no provider call. Its cost is inside R5. |
| R5 | 116 ms cold, 59 ms cached (median of 10; min 57, max 63). 22 coins, 16 with bars. Under the 200 ms limit. |
| R6 | `CollectionStatus` mounts in `SectionStatus` (the shell status panel) and now in the Coverage tab. It is a closed `<details>` that fetches only in `useEffect` when `open` is true (UI-56). |

## 4. Files changed

New:
- `api/analytics/pair_trading/coverage.py`
- `api/tests/pair_trading/test_coverage_router.py`
- `web/lib/api/pair-trading/coverage.ts`
- `web/lib/types/pair-trading/coverage.ts`
- `web/components/pair-trading/coverage/CoverageTab.tsx` and its test

Changed:
- `api/models/pair_trading/collection.py`
- `api/routers/pair_trading/collection.py`
- `api/tests/pair_trading/no_verdict.py`
- `api/tests/pair_trading/test_universe_router.py`
- `web/components/pair-trading/ScreenTabs.tsx`
- `web/components/pair-trading/__tests__/pt-ui-2a.test.tsx`
- `web/app/pair-trading/pair-trading.css`
- `web/e2e/pair-trading-section.spec.ts`

Docs: this report and the PLAN rows. `test_section_source_failure.py` needed no row.

## 5. Commits

| SHA | Step |
|---|---|
| `7fdf4f3a` | 1: intervals from the series summaries |
| `253f6a06` | 2: supply and governance per coin |
| `1a15e225` | 3: headline families |
| `630af6b0` | 4: route, cache, gates |
| `a82f786c` | 5: types and client |
| `6fbf6054` | 6: Coverage tab |
| `d6184a88` | 7: E2E |
| (this commit) | report and PLAN rows |

## 6. Tests run

Times are UTC on 15-12-26. All runs were in the worktree `my_site-pt-ui-2c1`; E2E used its own second stack.

| Command | Result | When | Code |
|---|---|---|---|
| step 1: `test_coverage_router.py -k intervals` | 4 passed | 12:5x | `7fdf4f3a` |
| step 2: `-k "supply or governance"` | 4 passed (after one test-data fix) | 13:0x | `253f6a06` |
| step 3: `-k families` | 2 passed | 13:1x | `1a15e225` |
| step 4: `test_coverage_router.py` + `test_universe_router.py` | 26 passed | 13:1x | `630af6b0` |
| step 4: no-verdict files + `test_section_source_failure.py`, run 1 | 74 failed: `/coverage` read the wall clock, so `generated_at` and the window moved between baseline and after | 13:09 to 13:20 | pre-`630af6b0` |
| step 4: same, run 2 (fix cycle 1) | 230 passed | 13:33 to 13:42 | `630af6b0` |
| step 5: `tsc --noEmit` | clean | 13:4x | `a82f786c` |
| step 6: vitest `coverage` + `pt-ui-2a` | 25 passed (after the test-hook fix in heading 8) | 14:1x | `6fbf6054` |
| step 7: E2E `pair-trading-section.spec.ts`, run 1 | 9 passed, 1 failed, 12 not run (2 `/coverage` requests under dev Strict Mode) | 14:17 to 14:21 | |
| step 7: run 2 (fix cycle 1) | 22 passed | 14:21 to 14:30 | `d6184a88` |
| exit: `pytest api/tests/pair_trading api/tests/tooling_guards` | 2460 passed, 1 skipped | 14:32 to 14:53 | `d6184a88` |
| exit: `tsc --noEmit` | clean | 14:53 | `d6184a88` |
| exit: vitest `components/pair-trading lib/pair-trading lib/__tests__` | 92 files, 922 passed | 14:53 to 14:55 | `d6184a88` |
| exit: full `pnpm test:e2e` | 199 passed, 6 failed (below) | 14:55 to 15:28 | `d6184a88` |
| exit: rerun of `system-status`, `onchain`, `timetable-context` | 28 passed, 1 failed (`system-status:6` again) | 15:28 to 15:32 | `d6184a88` |
| `system-status.spec.ts` alone on unchanged `main` `c7a9b35` (a throwaway detached worktree, now removed) | 1 passed | 15:33 to 15:37 | `c7a9b35` |
| `system-status.spec.ts` alone on this branch | 1 passed | 15:38 to 15:41 | `d6184a88` |
| untouched-files diff against the merge base (PLAN list plus `status/`, `timeline_*.py`, `supply.py`, `governance.py`) | empty | 14:55 | `d6184a88` |
| `git diff --check` | clean | 14:55 | `d6184a88` |

Full E2E failures, by name against the PLAN's baseline:
- `pair:221` and `headlines:82` (2a's `headlines:68`, moved by line): the known date-window baseline.
- `onchain:291`: in the PLAN's flaky list.
- `onchain:462` and `timetable-context:33` (TT-18): flaky in the 2b2 exit gate too, and passed on rerun there.
- `system-status:6`: console errors about a negative `<rect>` size (-1 × -32) after the `/screener` to `/system` navigation. It failed twice when run alongside other specs, and passed alone both on this branch and on `main`. It depends on run order or load, not on this branch: no file under `/system` or `/screener` changed. Under the "same failure twice" rule I stop at review and name it here.

## 7. Tests NOT run (and why)

- The full `test_section_source_failure.py` on unchanged main, alone. My R1 run of it overlapped another pytest run. One case re-run alone passed.

## 8. Deviations

- **Clock.** `/coverage` reads the timetable router's clock (`timeline._now`, as `/screen/events` does) instead of a new `_now` in `collection.py`. The headline window is `[now − KEEP_DAYS, now]` at that clock, not `snap.retention_cutoff_ms` (the same rule, taken at build time). Reason: the AC-20 stack pins only the routers it lists. With a wall-clock route, `generated_at` and the window moved between baseline and after, and all 74 failures came from that. Fixing it in the gate would have meant changing `test_seed_section.py`, which D-P2c-6 does not list.
- **Sync route and the snapshot.** The route stays a sync `def`. Before the first snapshot it waits for the shared build through `anyio.from_thread.run(m.ready)`.
- **Bar cache.** The bar part is cached with `screen.cached` on the store token, keyed to the minute, because `expected` moves with the retention window. Supply, governance and families are read on every request.
- **Collection loading.** `CollectionStatus` is used as is, so `/collection` loads when its disclosure opens, not when the tab opens. Opening the tab alone does not load it. The "Refresh" button inside the opened block reloads the telemetry; it does not touch the collector.
- **Rule copies.** `_no_series_state` copies `bar_store._plan`'s unverified-versus-no-market rule, because `api/data/**` is untouchable. The family loop copies 2b1's `families[]` construction over `screen_events.FAMILY_SOURCES` and `COUNTED_STATES`.
- **Test changes.**
  - `pt-ui-2a.test.tsx` and the E2E tab list now include Coverage.
  - The E2E counts answered `/coverage` requests. The dev server's Strict Mode mounts the tab twice and aborts the first request.
  - The UI-58 height test now includes the Coverage tab.
  - The first version of the CoverageTab test returned the mock from `beforeEach`. Vitest treats a returned function as a teardown and awaited its never-settling promise, so the worker died after each test. The hook now uses braces.
- **Process.**
  - While checking the R1 AC-20 errors I ran `git stash` around a test run, and an edit landed in between. I restored it with `git checkout` plus `git stash pop` plus `git apply`, with no loss. I will not use stash again.
  - The PLAN's phase-loop row said "pending" for D-P2c-1 to D-P2c-6. I relied on the envelope, which says the owner accepted them.

## 9. Blockers

None.

## 10. Follow-up

- `pair:221` and `headlines:82`: the date-window baseline.
- `system-status:6`: it fails when run together with other specs (a negative `<rect>` size during layout on `/screener` or `/system`). It is outside this task; the planner's cloud run can confirm.
- PT-UI-2c2: the coin drawer, the island cursor contract, the tick rules, and the leg-selection race.

## 11. Context cost

Entry set: CLAUDE.md, the envelope, the PLAN, and spec sections 5.3, 7.5, 13 and 18, plus the read-only files the envelope names.

Root context docs opened: none.
