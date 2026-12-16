---
name: PT-UI-2c1_PLAN_15-12-26
description: "PT-UI-2c1 of the Pair Trading UI upgrade: the Coverage tab (UI spec 7.5). A new `GET /api/pair-trading/coverage` (per coin: bar coverage per interval against `bar_store` retention from the series summaries, supply curation, governance space; per family: stored headlines over the 90-day retention window from the timetable snapshot), the Coverage tab on `/pair-trading` with the `/collection` telemetry and no retry control, and the gates. Exit UI-18 and P2c1-1 to P2c1-10."
status: draft (owner decisions pending)
created: 15-12-26
---

# PT-UI-2c1: Coverage tab - PLAN

`U` = `F/pair-trading-ui-upgrade_SPEC_12-12-26.md` (rev 2.3), F = `process/features/pair-trading/active/pair-trading-ui-upgrade_12-12-26/`. Written against `main` at `c7a9b35` (PT-UI-2a, 2b1, 2b2 merged).

## Purpose

PT-UI-2c (2a PLAN D-P2-1) holds UI-18, UI-19, UI-51, UI-64, UI-66 and UI-67's drawer half. Like 2b, it splits (D-P2c-1): **2c1 (this PLAN)** is the Coverage tab, which needs one new API route; **2c2** is the coin drawer, the island cursor contract and the tick rules (web and islands only), planned after 2c1 merges because both edit `pair-trading.css` (`U` 12: one PR at a time).

Rule (`U` 7.1, 18): Python computes every figure; the web places it. No retry control (the pair collector is observe-only, `U` 7.5).

## Decisions taken in this plan (the owner may override before EXECUTE)

| ID | Question | Decision | Why |
|---|---|---|---|
| D-P2c-1 | PT-UI-2c is a backend route, a tab, the drawer, the island contract and the tick rules | Split: **2c1** Coverage tab (API + web, this PLAN); **2c2** coin drawer (UI-19, UI-64, UI-67 drawer half), island `setCursor`/`onCursor` (UI-51) and tick rules (UI-66), after 2c1 merges | Same reason as 2b: each PR reviewable and within the builder PC's memory; the CSS rule of `U` 12 |
| D-P2c-2 | Where per-coin bar coverage comes from | New `GET /api/pair-trading/coverage` in `routers/pair_trading/collection.py` (a utility router, like `/collection`), model in `models/pair_trading/collection.py`. Per universe coin, in universe order, per interval `1m`, `15m`, `1h`, `1d` of the coin's primary series (`bar_store.primary_series`): `source_id`, `market`, `first_bar`, `last_bar`, `stored` (bars in the series summary), `expected` (bars from `max(first_bar, now - RETENTION[interval])` to `last_bar` inclusive; `1d` from `first_bar`), `retention_days` (`null` for `1d`), `gap_count`; a coin with no primary series gets its state phrase code instead (`no-market-data-source`, `identity-unverified`, `not-collected-yet`). Read from the series summaries only (`_load_summary`; no parquet read); `sync def`, cached like `/screen` (`screen.cached`, key on the store token) | `U` 7.5 "bar coverage per interval against retention"; `/collection` serves only per-source totals; summaries make it cheap |
| D-P2c-3 | Supply and governance per coin | `supply`: the coin's `CurationState` and `ScheduleCoverage` exactly as `/supply/coverage` serves them (call the same analytics function, no second rule); `governance`: `mapped` / `not-mapped` / `map-unreadable` from the governance `SpaceMap` (`SpaceMapError` → `map-unreadable` for every coin) | One rule per fact; "supply curation (21 of about 74 coins)" and "governance space mapped or not" (`U` 7.5) |
| D-P2c-4 | Headline counts per family (`U` 7.5 "Counts") | Response-level `headline_families[]`: per family of 2b1 (`exchange`, `official`, `news`, `protocol`, `service-status`), the stored items with `start` in `[snap.retention_cutoff_ms, now]`, live versions (`known_mask`), `governance-vote` excluded, each item counted once (not per tagged coin), via `timeline_select.window` and `facet_counts`' `family` facet on the timetable snapshot; columnar `sources` and `states` and `counted` exactly as 2b1's `families[]` (a family with `counted` false gives `count: null`, never 0); `window_from` and `window_to` printed | Same snapshot and family rule as Screen group 4; AC-20 reads the columnar block as naming its sources (2b1 review) |
| D-P2c-5 | The tab | `ScreenTabs.tsx` adds `coverage` to the built tabs (its note for an unbuilt `coverage` goes away). The tab shows: the coin table (pinned coin column; one cell per interval "stored of expected" with a muted proportion bar, retention as "kept 31 days", first and last bar on hover and in the cell's accessible name; venues as today's `MarketCell` states, never summed; supply curation phrase; governance phrase); the headline family line; then `CollectionStatus` (the `/collection` block, which loads only when this tab or its disclosure opens, UI-56) and a link "Collector and jobs on /system". No retry or refresh button for the pair collector. One failure note per request | `U` 7.5; UI-18; UI-56 |
| D-P2c-6 | Gates | `test_universe_router.py` `PHASE_01_PATHS` one line; `no_verdict.py` `SEEDED_REQUESTS` and `SECTION_MODELS`; AC-20: per-interval rows carry `source_id` (they name their source); the supply block names its source as `/supply/coverage` does; `headline_families` is columnar; one `SUMMARY` row for `/coverage ... $.chart_health.` if the response has one; no `CONFORM` row. The freshness guard needs nothing (`collection.py` is a utility router; its models file already has `generated_at` and `sources`) | UI-20 style gates; the 2b1 lessons |

## Blast radius

**New:** `api/analytics/pair_trading/coverage.py` (`build_coverage(now) -> CoverageResponse`); `api/tests/pair_trading/test_coverage_router.py`; `web/lib/api/pair-trading/coverage.ts` (`fetchCoverage(signal)`); `web/lib/types/pair-trading/coverage.ts`; `web/components/pair-trading/coverage/CoverageTab.tsx`; its vitest file.

**Changed:** `api/models/pair_trading/collection.py` (`CoverageResponse` and its rows), `api/routers/pair_trading/collection.py` (the route), `api/tests/pair_trading/no_verdict.py`, `test_universe_router.py` (one line), `test_section_source_failure.py` (one `SUMMARY` row at most); `web/components/pair-trading/ScreenTabs.tsx` (built tabs), `web/app/pair-trading/pair-trading.css`, `web/e2e/pair-trading-section.spec.ts` (UI-18; the "not built yet" note for `coverage` updated).

**Untouched (P2c1-1):** `api/data/**` (read helpers are called, never changed; a missing helper is a stop), `api/main.py`, `api/analytics/pair_trading/timeline_*.py`, `supply.py`, `governance.py`, `api/pyproject.toml`, `api/uv.lock`; `web/app/pair-trading/layout.tsx`, `web/components/pair-trading/shared/**`, `coins/**`, `screen/**`, `timeline/**`, `pair/**`, `status/CollectionStatus.tsx` (used as is), `web/islands/**`, `view-params.ts`, `links.ts`, `web/package.json`, `web/pnpm-lock.yaml`, `.github/**`, the specs.

## Step 0 - RESEARCH checks (record each in the report)

| ID | Check | Record | Stop if |
|---|---|---|---|
| R1 | On `main`: the touched pytest files (`--tb=short --no-header -rfE`), tooling guards, `tsc`, vitest of `components/pair-trading` | pass counts | a failure on `main`: record as baseline, go on |
| R2 | A series summary (`_load_summary`) gives the stored bar count, first and last bar per series without a parquet read | the fields | it needs a parquet read: stop and report |
| R3 | `facet_counts(snap, pos)["family"]` over `window(snap, cutoff, now)` + `known_mask`, votes excluded, equals a hand count on the seed | both numbers | they differ: stop |
| R4 | The `/supply/coverage` function can be called per request for every coin without a provider call or a second rule | the call | it needs I/O beyond the store: report the cost |
| R5 | `/coverage` time on the seeded stack (cold and cached, 10 calls, median) | ms | over 200 ms cached: report |
| R6 | Where `CollectionStatus` mounts today and that it loads `/collection` only when opened | the mount points | it loads on page load: report (UI-56) |

## Ordered steps (failing test first, one commit each; after each, only that step's tests)

| Step | Work | Tests |
|---|---|---|
| 1 | Model and `coverage.py` per-coin intervals (D-P2c-2), with `expected` golden cases (each interval, a series younger than retention, `1d`, no series) | `test_coverage_router.py -k intervals` |
| 2 | Supply and governance per coin (D-P2c-3) | `-k "supply or governance"` |
| 3 | `headline_families` (D-P2c-4): counts equal R3's hand count; `counted` false gives `null` | `-k families` |
| 4 | Route, cache, gates (D-P2c-6) | `test_coverage_router.py`, `test_universe_router.py -k paths`, no-verdict tests, `test_section_source_failure.py` (full file once, about 10 min) |
| 5 | Types and `fetchCoverage` | `tsc` |
| 6 | `CoverageTab.tsx` and the tab in `ScreenTabs.tsx` (D-P2c-5) | the new vitest file, `ScreenTabs` vitest |
| 7 | E2E: UI-18 (per-interval cells against retention, no retry control, `/collection` loads only with the tab), the old "not built" note test updated | `pair-trading-section.spec.ts` only |
| 8 | Exit gate | all |

Pytest runs always use `--tb=short --no-header -rfE 2>&1 | tail -n 60` (owner rule 15-12-26).

## Acceptance criteria

| ID | Criterion | Proven by |
|---|---|---|
| P2c1-1 | No file of the "Untouched" list changes | exit-gate diff |
| P2c1-2 | `stored`, `expected`, `first_bar`, `last_bar`, `gap_count` equal the series summaries and the retention rule for every interval | pytest golden |
| P2c1-3 | `/coverage` reads no parquet file (bar reads patched to raise) | pytest |
| P2c1-4 | Supply per coin equals `/supply/coverage` for that coin; governance follows the space map, `map-unreadable` when it does not parse | pytest |
| P2c1-5 | `headline_families` counts equal the hand count; a family without a usable source is `null` | pytest |
| P2c1-6 | Gates: route list, no-verdict, AC-20 pass | pytest |
| P2c1-7 | The Coverage tab is built (no "not built" note); every interval cell shows stored of expected with retention; no retry or refresh control for the collector | vitest; E2E (UI-18) |
| P2c1-8 | `/collection` loads only when the Coverage tab or its disclosure opens | vitest (request log) |
| P2c1-9 | A failed `/coverage` shows one note; no cell repeats it | vitest |
| P2c1-10 | No verdict word in new visible text; "passive" nowhere in tracked source | E2E verdict scan; `test_perp_label_scope.py` |

## Exit gate

```
UV_FROZEN=1 uv run --project api python -m pytest api/tests/pair_trading api/tests/tooling_guards -q --tb=short --no-header -rfE 2>&1 | tail -n 60
pnpm --filter web exec tsc --noEmit
pnpm --filter web exec vitest run components/pair-trading lib/pair-trading lib/__tests__
COMPARISON_E2E=1 SCREENER_REFRESH_WORKER=0 PAIR_TRADING_COLLECTOR=0 UV_FROZEN=1 pnpm --filter web test:e2e -- --trace off   # second stack or cloud, never the live checkout
git diff --name-only origin/main -- api/data api/main.py api/pyproject.toml api/uv.lock web/app/pair-trading/layout.tsx web/components/pair-trading/shared web/components/pair-trading/coins web/components/pair-trading/screen web/islands web/package.json web/pnpm-lock.yaml   # empty
git diff --check origin/main
```

E2E failures are compared by name with the known baseline (`pair:140`, `pair:221`, `section:121`, `supply:44`, `supply:82`; `onchain:291`, `headlines:68` flaky).

## Blockers that would justify BLOCKED

- R2: coverage needs a parquet read. R3: the family count differs from a hand count.
- A gate can only pass by changing the gate beyond the rows D-P2c-6 names.

## Phase loop progress

| Step | State | Evidence |
|---|---|---|
| PLAN, PVL | done 15-12-26 | this file |
| Owner decisions D-P2c-1 to D-P2c-6 | accepted (the worker envelope records the owner's acceptance) | `PT-UI-2c1_REF_15-12-26.md` |
| Step 0 | done 15-12-26 | report heading 3 |
| Steps 1 to 7 | done 15-12-26 | commits `7fdf4f3a` to `d6184a88` |
| Step 8 (exit gate) | done 15-12-26: green except the known baseline (`pair:221`, `headlines:82`) and flaky E2E (`onchain:291`, `onchain:462`, `timetable-context:33`, `system-status:6`, the last passing alone on the branch and on main) | report heading 6 |
| Review | not started (draft PR open) | |

## Verification evidence

| Step | Command | Result | Commit |
|---|---|---|---|
| 0 (R1) | touched pytest files + tooling guards; `tsc`; vitest `components/pair-trading` on `c7a9b35` | 429 passed, 74 AC-20 setup errors (run overlapped another pytest; alone the case passes); clean; 398 passed | `097e48b4` |
| 1 | `test_coverage_router.py -k intervals` | 4 passed | `7fdf4f3a` |
| 2 | `-k "supply or governance"` | 4 passed | `253f6a06` |
| 3 | `-k families` | 2 passed | `1a15e225` |
| 4 | `test_coverage_router.py`, `test_universe_router.py`; no-verdict files + `test_section_source_failure.py` | 26 passed; 230 passed (fix cycle 1: the request clock) | `630af6b0` |
| 5 | `tsc --noEmit` | clean | `a82f786c` |
| 6 | vitest `coverage` + `pt-ui-2a` | 25 passed | `6fbf6054` |
| 7 | E2E `pair-trading-section.spec.ts` | 22 passed (fix cycle 1: Strict Mode request count) | `d6184a88` |
| 8 | `pytest api/tests/pair_trading api/tests/tooling_guards` | 2460 passed, 1 skipped | `d6184a88` |
| 8 | `tsc --noEmit`; vitest `components/pair-trading lib/pair-trading lib/__tests__` | clean; 92 files, 922 passed | `d6184a88` |
| 8 | full `pnpm test:e2e` | 199 passed, 6 failed (baseline and flaky, report heading 6) | `d6184a88` |
| 8 | untouched-files diff; `git diff --check` | empty; clean | `d6184a88` |

## Handoffs

- PT-UI-2c2: coin drawer (UI-19, UI-64, UI-67 drawer half), island `setCursor`/`onCursor` (UI-51), tick rules (UI-66); its PLAN is written after 2c1 merges. It also takes the leg-selection race the 2b2 builder found (a second leg chosen before the first's URL update lands can drop the first).
