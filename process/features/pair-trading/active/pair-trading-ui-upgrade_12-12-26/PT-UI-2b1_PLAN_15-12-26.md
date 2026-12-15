---
name: PT-UI-2b1_PLAN_15-12-26
description: "PT-UI-2b1 of the Pair Trading UI upgrade: the Screen table's data, API only. Cross-sectional `distribution` blocks on `/screen` and `/screen/co-movement`, a per-coin `cross_section` on `/conditions` (the Conditions tab's dot strips), the Screen events group as `GET /screen/events` from the Timetable read model (headline counts by family per coin, the next scheduled unlock with its size), `Server-Timing` phases on the Screen routes, the no-verdict and AC-20 gates, and the TypeScript types. No UI: PT-UI-2b2 draws it after PT-UI-2a merges. Exit UI-12, UI-14, UI-20 and P2b1-1 to P2b1-10."
status: draft (owner decisions pending)
created: 15-12-26
---

# PT-UI-2b1: Screen table data (API) - PLAN

`U` = `F/pair-trading-ui-upgrade_SPEC_12-12-26.md` (rev 2.3), F = `process/features/pair-trading/active/pair-trading-ui-upgrade_12-12-26/`. `T1a` = the Timetable v2 Slice 1a spec (read model). Sections cited as `U` 7.1 and so on.

## Purpose

PT-UI-2b (`U` 12 row 5, second of the three PT-UI-2 PRs) rebuilds the Screen table. Its web half needs PT-UI-2a's shell and clients, which are still in review (PR #299), but its data half touches no file of PR #299. So 2b splits in two (D-P2b-1). **This PLAN is 2b1, the data, and starts now from `main`.** 2b2, the table itself (column groups and pinned columns, `RangeTrack` and `Sparkline` in cells, scatter, coin-table copy, Dusk inks on rows, the Conditions dot strips and UI-59's Screen-tab half), gets its own PLAN once PR #299 merges, written against the code 2a leaves.

The rule (`U` 7.1): every new figure comes from Python. The web places dots; it never computes a quantile, a count or a size.

## Overview

| # | Piece | Where |
|---|---|---|
| 1 | `Distribution {min, q25, median, q75, max, n}` and one pure function that builds it | `models/pair_trading/common.py`, new `analytics/pair_trading/distribution.py` |
| 2 | `distribution` on `/screen` (the since-anchor change) and `/screen/co-movement` (every numeric column) | `models/pair_trading/screen.py`, `analytics/pair_trading/screen.py`, `co_movement.py` |
| 3 | `cross_section` on `/conditions`: each coin's window return, relative volume and volatility, with their distributions | `models/pair_trading/conditions.py`, `analytics/pair_trading/conditions.py` |
| 4 | `GET /screen/events?start&end&asof`: per coin, stored headlines in the window by family and the next scheduled unlock with its size, from the read model | `timeline_select.py` (two helpers), new `analytics/pair_trading/screen_events.py`, `routers/pair_trading/screen.py` |
| 5 | `Server-Timing` phases on `/screen`, `/screen/co-movement`, `/screen/events` | `middleware/server_timing.py`, the router |
| 6 | Gates: no-verdict lists and seeded requests, the AC-20 rule for the unlock size, golden tests | `api/tests/pair_trading/**` |
| 7 | TypeScript types only | `web/lib/types/pair-trading/screen.ts`, `conditions.ts` |

## Phase completion rules

Each step: its failing tests first, then the code, then only the tests that step touched (owner rule 15-12-26: per step, touched tests only; the full suites once before the PR; CI covers every push). One commit per step.

## Entry gate (to EXECUTE)

- Owner accepts D-P2b-1 to D-P2b-8 (or changes them).
- Branch `claude/pt-ui-2b1-screen-data` exists on origin: `main` plus one commit with this PLAN and its REF.
- Step 0 rows R1 to R6 recorded in the report.

## Decisions taken in this plan (the owner may override before EXECUTE)

| ID | Question | Decision | Why |
|---|---|---|---|
| D-P2b-1 | PT-UI-2b is the Screen table rebuild plus four backend pieces, and PR #299 (2a) is still in review | Split: **2b1** (this PLAN, API and types only, from `main` now) and **2b2** (the table, after PR #299 merges; UI-11, UI-13, UI-15, UI-16, UI-59 Screen half, UI-63, and the Conditions dot strips of `U` 7.4) | The builder can start today with no file shared with PR #299; each PR stays reviewable and fits the builder's PC; 2b2's PLAN is written against the shell 2a leaves |
| D-P2b-2 | What a `distribution` covers | The values the table shows for that column, one per coin: rows whose value state is `ok` only (not `stale`, not a carried `source-unavailable` value); never the BTC reference row (`is_btc_reference`); on `/screen` never an own-start row (its change runs from its own first bar, not the anchor). Quartiles by linear interpolation (NumPy's default, the same as pandas' `Series.quantile`). `n` = values used. `n = 0` gives every field `null` and `n = 0`; `n >= 1` gives numbers (with `n = 1` all five equal). No rounding in Python | One cross-section per column, comparable by construction; the web prints `n` beside every `RangeTrack`, so a thin cross-section says so itself (8.2: positions, not thresholds) |
| D-P2b-3 | Where the blocks sit | `ScreenResponse.distribution: dict[str, Distribution]` with key `change`; `CoMoveResponse.distribution` with one key per numeric column: `corr_btc`, `corr_btc_7d`, `corr_btc_90d` (each over `r`), `corr_btc_change_vs_90d`, `beta_btc`, `residual_vol_per_day`, `ratio_vol_per_day`, and `corr_with_leg` only when `with` is given; `ConditionsResponse.cross_section: ConditionsCrossSection \| None` (below). Each block sits inside the response it describes, so it shares that response's cache entry and parameters | `U` 7.1 last bullet names `ScreenResponse` and `CoMoveResponse`; `U` 7.4 needs per-coin values for the dot strips, which `/conditions` computes today and discards |
| D-P2b-4 | `/conditions` per-coin values | `cross_section = {window, coin_ids[], return_pct[], relative_volume[], volatility[], distribution{return_pct, relative_volume, volatility}}`, columnar, in universe order, `null` where that coin's measure is not `ok` (its state is already counted in the existing `CoinCounts`). The three arrays are the exact per-coin inputs of today's `return_dispersion`, `relative_volume.universe_median` and `volatility.universe_median`, so the median in `distribution` equals the served median (test) | The dot strips draw served values; one source of truth for the medians already on the page |
| D-P2b-5 | Group 4 transport | A separate `GET /api/pair-trading/screen/events?start=&end=&asof=` (`async def`, I/O-free on `manager.current`), not a field on `/screen`. `start` and `end` are ISO instants (the web sends the Screen's resolved anchor and its newest bar close); `asof` uses the timetable's `_asof` parser and rules. 422: a bad instant, `start >= end`, a span over 730 days. It takes the snapshot exactly as `/timeline` does (`_snapshot()`: awaits `manager.ready()`, records `snap`, sets the generation), and moves the work to a thread with `_off_loop` only if R5 measures more than the 10 ms loop cap | Loads only when group 4 is open (`U` 5.3 load order); no bar read; the same `asof` meaning as the timetable |
| D-P2b-6 | Group 4 content | Per universe coin, in universe order: `headlines: dict[family, int]` over the families `exchange`, `official`, `news`, `protocol`, `service-status` (every kind of those families except `governance-vote`, which is the governance lane), counted once per tagged coin (`tag_ptr`/`tag_coin`, the timetable's own membership), event time in `[from, end]`, the version known at `asof` (`known_mask`), market-wide rows never counted for a coin. `from = max(start, retention cutoff)`; when `start` is before the cutoff the row set carries `counted_from` (ISO) and `reason: "headlines_not_retained"` (`U` 7.1), so the web prints "since <date>" and never a full-window count it does not have. `next_unlock`: the earliest live `unlock` row of that coin with `start >= at` (`at` = `asof` or now), `{id, date, prec, size}` where `size` is `timeline_supply.sourced(...)` at `at` (exactly `/timeline/events`' `record.size` for that id and `asof`), else `null` with the coin's schedule-coverage code from the snapshot (`CoverageInputs`/`SchedCov`, the timetable's own words). No countdown, no "soon" | Counts and dates only (`U` 7.1 group 4); the Screen and the timetable print the same size for the same date |
| D-P2b-7 | `Server-Timing` on the Screen routes (`U` 9.2) | The middleware keeps its contract for the timetable (the five names in their order when any of them was recorded). Otherwise it prints the recorded phases in recording order, then `tot`. `/screen` and `/screen/co-movement` record `read` (bar store) and `compute` (a cache hit records `compute` only, so a hit is visible); `/screen/events` records the timetable's `snap`, `slice`, `facets` (the bincounts), `ser` | Measured phases for the perf record (TT 7 / PT-UI-6) without changing Slice 1a's header |
| D-P2b-8 | Gates | `no_verdict.py`: `/screen/events` live and with `asof` in `SEEDED_REQUESTS`; the new models in `SECTION_MODELS`; the distribution keys covered by `COMOVE_WORDS`. AC-20 (`test_section_source_failure.py`): one `CONFORM` row for `/screen/events ... $.rows[i].next_unlock.size` naming `coingecko-supply`, the same owner decision of 2026-12-10 as the existing `/timeline/events` row (a dated archive record), placed directly after that row so it does not touch PR #299's hunk at the end of `CONFORM` | UI-20; AC-20 already settles dated supply records |

## Blast radius

**New (api):**
- `api/analytics/pair_trading/distribution.py`: `distribution(values: Iterable[float \| None]) -> Distribution` (drops `None` and non-finite; NumPy `percentile`, `method="linear"`).
- `api/analytics/pair_trading/screen_events.py`: `build_screen_events(snap, start_ms, end_ms, asof_iso, asof_ms, now) -> ScreenEventsResponse`.
- Tests: `test_distribution.py` (golden against pandas, UI-12), `test_screen_distribution.py` (`/screen`, `/screen/co-movement` blocks equal pandas on the seeded responses; exclusions), `test_conditions_cross_section.py`, `test_screen_events.py` (UI-14 reference, retention, `asof`, unlock size parity, 422/503, no bar read), additions to `test_server_timing.py`.

**Changed (api):**
- `api/models/pair_trading/common.py`: `Distribution` (additive).
- `api/models/pair_trading/screen.py`: `distribution` on `ScreenResponse` and `CoMoveResponse`; `ScreenEventsResponse`, `ScreenEventsRow`, `NextUnlock`.
- `api/models/pair_trading/conditions.py`: `ConditionsCrossSection`, `ConditionsResponse.cross_section`.
- `api/analytics/pair_trading/screen.py`, `co_movement.py`, `conditions.py`: build the blocks from the values they already compute (no second bar read).
- `api/analytics/pair_trading/timeline_select.py`: `coin_family_counts(snap, pos, coins, families) -> np.ndarray` (one `bincount` per family over the tag table) and `next_unlocks(snap, coins, at_ms, asof_ms) -> positions`; tests beside the existing ones.
- `api/routers/pair_trading/screen.py`: the `/screen/events` route; phases on the three routes.
- `api/middleware/server_timing.py`: D-P2b-7 header rule.
- `api/tests/pair_trading/no_verdict.py`, `test_section_source_failure.py` (one `CONFORM` row, D-P2b-8), `test_server_timing.py`.

**Changed (web, types only):** `web/lib/types/pair-trading/screen.ts` (`Distribution`, the two `distribution` fields, the events types), `conditions.ts` (`cross_section`). Their type tests, if the folder has them.

**Untouched (P2b1-1):** every file PR #299 changes (`api/data/pair_trading/headline_store.py`, `api/analytics/pair_trading/headlines.py`, `api/analytics/pair_trading/universe.py`, `api/models/pair_trading/universe.py`, `api/tests/pair_trading/test_universe_router.py`, `test_section_headline_count.py`, every `web/**` file except the two types files); `api/analytics/pair_trading/timeline_index.py`, `timeline_wire.py`, `timeline_supply.py`, `timeline_context.py`, `api/routers/pair_trading/timeline.py` (read only: the read model, the wire format and the size rule are reused, never changed); `api/data/**`; `api/main.py`; `api/pyproject.toml`, `api/uv.lock`; `web/package.json`, `web/pnpm-lock.yaml`; `.github/**`; the specs.

## Step 0 - RESEARCH checks (record each in the report)

| ID | Check | Record | Stop if |
|---|---|---|---|
| R1 | On `main`, the touched test files and `api/tests/tooling_guards` | pass counts | anything fails on `main`: record it as the baseline, go on |
| R2 | On the seeded stack: for one coin, `coin_family_counts` by hand (`select` + tags) equals the number of that coin's headline rows the timetable's `/timeline` returns for the same window and families | both numbers | they differ: stop and report (the membership rule is not what this PLAN says) |
| R3 | `timeline_supply.sourced` and the arguments `/timeline/events` passes for an unlock id (`timeline_wire.py`: the partition's `amount` text, `at`, `live`) | the call | it needs I/O: stop and report |
| R4 | The schedule-coverage codes the snapshot carries for a coin without a schedule source (`CoverageInputs`, `SchedCov`) | the code names | none exists: report; serve `null` with no code |
| R5 | `/screen/events` time on the seeded stack with a 30-day window, live and with `asof` (10 calls, median) | ms | over 50 ms: report the phase split before Step 6 |
| R6 | `/conditions`: the per-coin lists behind `return_dispersion`, `relative_volume` and `volatility` are complete for every universe coin (left-out coins named) | the variable names | a measure is computed without a per-coin list: report |

## Ordered steps (failing test first, one commit each)

| Step | Work | Tests (run only these after the step) |
|---|---|---|
| 1 | `Distribution` and `distribution()`: golden cases (n = 0, 1, 2, 4, odd and even n, ties, negative values, `None` and NaN dropped, ±inf dropped) equal pandas `Series.dropna().quantile([.25, .5, .75], interpolation="linear")`, `min`, `max`, `count`, bit for bit | `test_distribution.py` |
| 2 | `/screen` `distribution.change` (D-P2b-2 exclusions) and `/screen/co-movement` blocks (D-P2b-3), built from the rows already in the response; cache entries unchanged in key | `test_screen_distribution.py`, the existing screen and co-movement router tests |
| 3 | `/conditions` `cross_section` (D-P2b-4); its three medians equal today's served medians; `return_pct` dispersion recomputed from the array equals `return_dispersion.value` | `test_conditions_cross_section.py`, the existing conditions tests |
| 4 | `timeline_select.coin_family_counts` and `next_unlocks` with unit tests on a built snapshot (tags, `asof` versions, tombstones, superseded rows, market-wide rows, the retention cutoff) | the `timeline_select` tests |
| 5 | `screen_events.py` and `GET /screen/events` (D-P2b-5, D-P2b-6): UI-14 reference (`select` + `bincount` written out in the test), `headlines_not_retained` with `counted_from`, `next_unlock.size` equals `/timeline/events` `record.size` for the same id and `asof` (live and one `asof`), the 422 cases, `bar_store` patched to raise (no bar read) | `test_screen_events.py` |
| 6 | `Server-Timing` (D-P2b-7): header names per route, `tot` last, the timetable's header unchanged | `test_server_timing.py` |
| 7 | Gates (D-P2b-8): seeded requests, models, `COMOVE_WORDS`, the `CONFORM` row | `no_verdict` tests, `test_section_source_failure.py -k "coingecko-supply"` |
| 8 | TypeScript types (additive, matching the Pydantic models field for field) | `pnpm --filter web exec tsc --noEmit` |
| 9 | Exit gate below, once | all |

## Acceptance criteria

`U` 13 rows UI-12, UI-14, UI-20 are normative. Slice rows:

| ID | Criterion | Proven by |
|---|---|---|
| P2b1-1 | No file of the "Untouched" list changes | `git diff --exit-code` (exit gate) |
| P2b1-2 | Every `distribution` equals the pandas reference over exactly the D-P2b-2 rows (UI-12) | pytest golden |
| P2b1-3 | `/conditions` `cross_section` medians equal the served medians; arrays are in universe order with `null` for a coin whose measure is not `ok` | pytest |
| P2b1-4 | `/screen/events` counts equal `select` + `bincount` on the read model (UI-14); a window starting before the retention cutoff carries `counted_from` and `headlines_not_retained` and counts only from the cutoff | pytest |
| P2b1-5 | `next_unlock.size` equals `/timeline/events` `record.size` for the same id, live and with `asof` | pytest |
| P2b1-6 | `/screen/events` reads no bar and no file (bar store and `cache` readers patched to raise) | pytest |
| P2b1-7 | `Server-Timing`: `/screen` and `/screen/co-movement` print `read`, `compute`, `tot`; `/screen/events` the timetable's five names; `/timeline`'s header is unchanged | pytest |
| P2b1-8 | No verdict word in any new field or value; the new route is in `SEEDED_REQUESTS` (UI-20) | `no_verdict` tests, `api/tests/tooling_guards` |
| P2b1-9 | AC-20 passes for every source with the one new `CONFORM` row | `test_section_source_failure.py` |
| P2b1-10 | The TypeScript types compile and match the models (field names and optionality) | `tsc`; a type test if the folder has one |

## PVL (self-check, 15-12-26)

- Every 2b data item of `U` 7.1, 7.4 and 9.2 maps to a step: distributions → 1, 2; Conditions dot-strip values → 3; group 4 → 4, 5; `Server-Timing` → 6; gates → 7; types → 8. Nothing of the table, the scatter or the copy is in this PLAN (2b2).
- `U` 18 kept: Python computes every figure; no new dependency (NumPy and pandas are already there); no verdict; the read model and the size rule are reused, never re-implemented (`U` 9.2 "shared code").
- No file of PR #299 is touched, so 2b1 and 2a merge in either order; if 2a merges first, merge `main` into this branch before the exit gate.
- Open for 2b2 (not here): the web fetchers (2a changed the client files), group chips and keys, `RangeTrack`/`Sparkline` cells, the scatter, coin-table copy, Dusk row inks, the Conditions dot strips and UI-59's Screen-tab half (about 70 px for the Screen rows above the chart, 100 in Quant Mode; 2a PLAN "Handoffs").

## Exit gate

From the checkout root, once, after the last edit:

```
UV_FROZEN=1 uv run --project api python -m pytest api/tests/pair_trading -q      # full section suite, once
UV_FROZEN=1 uv run --project api python -m pytest api/tests/tooling_guards -q
pnpm --filter web exec tsc --noEmit
git diff --name-only origin/main -- web          # only the two types files
git diff --exit-code origin/main -- api/data api/main.py api/pyproject.toml api/uv.lock \
  api/analytics/pair_trading/timeline_index.py api/analytics/pair_trading/timeline_wire.py \
  api/analytics/pair_trading/timeline_supply.py api/analytics/pair_trading/timeline_context.py \
  api/routers/pair_trading/timeline.py api/analytics/pair_trading/headlines.py \
  api/analytics/pair_trading/universe.py api/models/pair_trading/universe.py api/data/pair_trading/headline_store.py
git diff --check origin/main
```

No E2E run is needed (no page changes); CI runs `api — pytest` and the web job on every push.

## Blockers that would justify BLOCKED

- R2 shows the timetable counts a coin's headlines differently from D-P2b-6.
- `next_unlock.size` cannot equal `/timeline/events`' value without changing `timeline_supply.py`.
- A gate (no-verdict lists, label scope, freshness guard) can only pass by changing the gate.

## Phase loop progress

| Step | State | Evidence |
|---|---|---|
| PLAN | done 15-12-26 | this file |
| PVL | done 15-12-26 | section "PVL" |
| Owner decisions D-P2b-1 to D-P2b-8 | pending | planner thread |
| Step 0 | not started | |
| Steps 1 to 9 | not started | |
| Review | not started | |

## Verification evidence

| Step | Command | Result | Commit |
|---|---|---|---|

## Handoffs to later slices

- PT-UI-2b2: wire `/screen/events` and the `distribution` blocks into the table (fetchers with `AbortSignal`, as 2a's D-3), and take UI-59's Screen-tab half (2a PLAN "Handoffs").
- PT-UI-3 (Pairs tab, matrix) reuses `distribution()` for `distribution_short_history`; it adds no second quantile function.
- TT 7 / PT-UI-6 perf record reads the new `Server-Timing` phases.

## Resume and execution handoff

The builder works from `F/PT-UI-2b1_REF_15-12-26.md` on branch `claude/pt-ui-2b1-screen-data`. The planner reviews in the cloud and runs any E2E there.
