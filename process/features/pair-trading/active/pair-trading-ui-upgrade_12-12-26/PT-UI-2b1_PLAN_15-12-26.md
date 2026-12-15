---
name: PT-UI-2b1_PLAN_15-12-26
description: "PT-UI-2b1 of the Pair Trading UI upgrade: the Screen table's data, API only. Cross-sectional `distribution` blocks on `/screen` and `/screen/co-movement`, a per-coin `cross_section` on `/conditions` (the Conditions tab's dot strips), the Screen events group as `GET /screen/events` from the Timetable read model (headline counts by family per coin, the next scheduled unlock with its size), `Server-Timing` phases on the Screen routes, the no-verdict and AC-20 gates, and the TypeScript types. No UI: PT-UI-2b2 draws it after PT-UI-2a merges. Exit UI-12, UI-14, UI-20 and P2b1-1 to P2b1-11."
status: accepted 15-12-26 (owner review "feedback please.md" folded in, PVL cycle 2)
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
| 4 | `GET /screen/events?start&end&asof`: per coin, stored headlines in the window by family and the next scheduled unlock with its size, from the read model, with the source states that tell a failed collector from zero | `timeline_select.py` (two helpers), new `analytics/pair_trading/screen_events.py`, `routers/pair_trading/screen.py` |
| 5 | `Server-Timing` phases on `/screen`, `/screen/co-movement`, `/screen/events` | `middleware/server_timing.py`, the router |
| 6 | Gates: no-verdict lists and seeded requests, the route inventory, the AC-20 rule for the unlock size, golden tests | `api/tests/pair_trading/**` |
| 7 | TypeScript types only (new response fields optional) | `web/lib/types/pair-trading/screen.ts`, `co-movement.ts`, `conditions.ts` |

## Phase completion rules

Each step: its failing tests first, then the code, then only the tests that step touched (owner rule 15-12-26: per step, touched tests only; the full suites once before the PR; CI covers every push). One commit per step.

## Entry gate (to EXECUTE)

- Owner accepts D-P2b-1 to D-P2b-8: done 15-12-26, with the review patches of PVL cycle 2 (section "PVL").
- Branch `claude/pt-ui-2b1-screen-data` exists on origin: `main` plus one commit with this PLAN and its REF.
- Step 0 rows R1 to R7 recorded in the report.

## Decisions taken in this plan (accepted by the owner 15-12-26, with the review patches of PVL cycle 2)

| ID | Question | Decision | Why |
|---|---|---|---|
| D-P2b-1 | PT-UI-2b is the Screen table rebuild plus four backend pieces, and PR #299 (2a) is still in review | Split: **2b1** (this PLAN, API and types only, from `main` now) and **2b2** (the table, after PR #299 merges; UI-11, UI-13, UI-15, UI-16, UI-59 Screen half, UI-63, and the Conditions dot strips of `U` 7.4) | The builder can start today with no file shared with PR #299; each PR stays reviewable and fits the builder's PC; 2b2's PLAN is written against the shell 2a leaves |
| D-P2b-2 | What a `distribution` covers (`/screen`, `/screen/co-movement`) | The values the table shows for that column, one per coin, over the rows the response returns (after the `narr` filter: a filtered response describes the filtered set): rows whose value state is `ok` only (not `stale`, not a carried `source-unavailable` value); never the BTC reference row (`is_btc_reference`); on `/screen` never an own-start row (its change runs from its own first bar, not the anchor); in `corr_with_leg` never the `with` coin's own row (its correlation with itself is 1.0 and would pin `max`). Quartiles by linear interpolation (NumPy's default, the same as pandas' `Series.quantile`). `n` = values used. `n = 0` gives every field `null` and `n = 0`; `n >= 1` gives numbers (with `n = 1` all five equal). Plain Python `float`s, `-0.0` written as `0.0`; no rounding in Python | One cross-section per column, comparable by construction; the web prints `n` beside every `RangeTrack`, so a thin cross-section says so itself (8.2: positions, not thresholds) |
| D-P2b-3 | Where the blocks sit | `ScreenResponse.distribution: dict[str, Distribution]` with key `change`; `CoMoveResponse.distribution` with one key per numeric column: `corr_btc`, `corr_btc_7d`, `corr_btc_90d` (each over `r`), `corr_btc_change_vs_90d`, `beta_btc`, `residual_vol_per_day`, `ratio_vol_per_day`, and `corr_with_leg` only when `with` is given; `ConditionsResponse.cross_section: ConditionsCrossSection \| None` (below). Each block sits inside the response it describes, so it shares that response's cache entry and parameters | `U` 7.1 last bullet names `ScreenResponse` and `CoMoveResponse`; `U` 7.4 needs per-coin values for the dot strips, which `/conditions` computes today and discards |
| D-P2b-4 | `/conditions` per-coin values | `cross_section = {window, coin_ids[], return_pct[], relative_volume[], volatility[], distribution{return_pct, relative_volume, volatility}}`, columnar, in universe order, `null` where that coin's measure is not `ok` (its state is already counted in the existing `CoinCounts`). The coin set is exactly the inputs of today's served numbers: every universe coin with a `coin_id` (`_compute`'s `ids`; a BTC coin in the list is included, because today's medians include it; the separate `btc` figures stay separate). The three arrays are the exact per-coin inputs of `return_dispersion`, `relative_volume.universe_median` and `volatility.universe_median`, so the median in `distribution` equals the served median (test). D-P2b-2's BTC and own-start rules are about the Screen table's rows and do not apply here; the served medians do not change | The dot strips draw served values; one source of truth for the medians already on the page |
| D-P2b-5 | Group 4 transport | A separate `GET /api/pair-trading/screen/events?start=&end=&asof=` (`async def`, I/O-free on the pinned snapshot), not a field on `/screen`. `start` and `end` are ISO instants (the web sends the Screen's resolved anchor and its newest bar close); `asof` uses the timetable's `_asof` parser and rules. 422: a bad instant, `start >= end`, a span over `timeline.MAX_DAYS` days (731, the timetable's cap, imported, never a literal). It takes the snapshot exactly as `/timeline` does (`_snapshot()`: awaits `manager.ready()`, records `snap`, sets the generation). The route lives in `routers/pair_trading/screen.py` and imports the timetable router's `_snapshot`, `_asof`, `_off_loop` inside the handler, because `timeline.py` imports `SYMBOL_PATTERN` from `screen.py` (a module-level import would be circular). It moves the work to a thread with `_off_loop` only if R5 measures more than the 10 ms loop cap on the 20,000-event fixture | Loads only when group 4 is open (`U` 5.3 load order); no bar read; the same `asof` meaning and span cap as the timetable |
| D-P2b-6 | Group 4 content | **Headlines.** Per universe coin, in universe order, `headlines: dict[family, int \| null] \| null` over `exchange`, `official`, `news`, `protocol`, `service-status` (every kind of those families except `governance-vote`, the governance lane). A stored row counts for each coin in its tags (`tag_ptr`/`tag_coin`, the timetable's membership; a market-wide row with no coin tag counts for no coin) when `timeline_select.window(snap, from, end)` holds it (the timetable's overlap rule) and `known_mask(snap, pos, asof_ms)` keeps it (the version known at `asof`: no tombstone, not superseded). Under `asof` the window stays `[from, end]`, not clamped to `asof`: `known_mask` already keeps only what was known then, as on the timetable. **Retention.** The cutoff is `snap.retention_cutoff_ms` (the snapshot's build time minus `headline_store.KEEP_DAYS`), never `asof - 90 d`. `from = max(start, cutoff)`. When `start < cutoff`, the response carries `headlines_reason: "headlines_not_retained"` (`U` 7.1) and `counted_from` (ISO of `from`); when also `end <= cutoff` nothing of the window is retained: every row's `headlines` is `null` and `counted_from` is `null`. **Never 0 for missing data.** Each family maps to its headline lane (`headlines.LANE_SOURCES`: exchange = `exchange-announcement`, official = `official`, news = `publisher`, protocol = `protocol` without `snapshot-governance`, whose items are votes, service-status = `service-status`). The response's `families[]` gives `{family, sources: [source_id], states: [state], counted}` (columnar, same order; review 15-12-26: a block listing its source ids, as evidence blocks do, so AC-20 reads it as naming them), the states from `timeline_wire.status_rows` mapped by `timeline.SOURCE_STATE`; `counted` is true when at least one source of the family is `ok` or `stale`. A family with `counted` false is `null` in every row. **Next unlock.** `next_unlock`: the coin's `unlock` rows kept by `known_mask` at `asof` (live: newest versions), with `end_ms >=` the UTC day start of `at` (`at` = `asof` or now). This is the Pair evidence rule `(end or date) >= today` (`evidence._unlocks`): a month or quarter unlock carries its `end`, so one still open counts, and so does an unlock dated today. Earliest `start_ms` first, ties by `id_ord`. `{id, start, end, prec, size}`: `start` and `end` equal `/timeline/events`' `record.start` and `record.end` for that id; `size` is `timeline_supply.sourced(...)` at `at` (exactly `/timeline/events`' `record.size` for that id and `asof`). Every dated unlock counts, as the timetable draws them: the read model carries no one-off or step-change code, so the kind is not served (it stays in the event detail, which 2b2 links to). No unlock: `null` and `unlock_note`, one of the timetable's `UnlocksReason` codes (`schedule-has-no-upcoming-unlock`, `no-unlock-schedule-in-source`, `source-unavailable` when `snap.coverage.supply_ok` is false, `source-not-approved`), from the snapshot's `CoverageInputs.sched` and `timeline.HAS_SCHEDULE`. **Envelope** (as `TimelineResponseV2`): `snapshot_gen`, `index_as_of`, `asof`, `start`, `end`, `counted_from`, `headlines_reason`, `families`, `rows`, `generated_at`, `sources` (status rows of the families' sources, the supply sources and the coin-list rows, built as the timetable builds them), `chart_health` (`chart_health_for_status`, source `pair_trading_screen_events`: `unavailable` when no family is counted and the supply lane is down, `warning` when any family source or the supply lane is not `ok`, else `ok`). No countdown, no "soon" | Counts and dates only (`U` 7.1 group 4); the Screen and the timetable print the same size for the same date; a failed collector reads as a state, never as zero |
| D-P2b-7 | `Server-Timing` on the Screen routes (`U` 9.2) | The middleware keeps its contract for the timetable (the five names in their order when any of them was recorded). Otherwise it prints the recorded phases in recording order, then `tot`. `/screen` and `/screen/co-movement`: `compute` = the whole `build_*` call (the cache lookup included) and `read` = the bar store read inside it (a miss only), so a miss prints `read, compute, tot` (`read <= compute`) and a hit `compute, tot`. `/screen/events` records the timetable's `snap`, `slice`, `facets` (the bincounts), `ser`. Checked on `main` 15-12-26: `server_timing.py` keeps a mutable `Timing` holder in its `ContextVar`, so a sync `def` route on the threadpool records through `phase()` and a worker thread through `recorder()`; `Timing-Allow-Origin` is set by the middleware for every route. Neither needs a change | Measured phases for the perf record (TT 7 / PT-UI-6) without changing Slice 1a's header |
| D-P2b-8 | Gates | `no_verdict.py`: `/screen/events` live and with `asof` in `SEEDED_REQUESTS`; the new models in `SECTION_MODELS`; the distribution keys covered by `COMOVE_WORDS`. Route inventory: `test_universe_router.py`'s `PHASE_01_PATHS` gets one line for `/api/pair-trading/screen/events` after the `Timetable v2 2` line (its `test_only_three_pair_trading_paths_exist` fails otherwise); PR #299 changes the same file about 65 lines lower, so the two hunks merge cleanly. The freshness guard (`test_freshness_coverage_guards.py`) checks per router file, and `screen.py`'s models file already has `generated_at` and `sources`: no change. AC-20 (`test_section_source_failure.py`): one `CONFORM` row for `/screen/events ... $.rows[i].next_unlock.size` naming `coingecko-supply`, the same owner decision of 2026-12-10 as the existing `/timeline/events` row (a dated archive record), placed directly after that row so it does not touch PR #299's hunk at the end of `CONFORM`. Review 15-12-26 (planner decision on builder blocker B-1): four `SUMMARY` patterns for cross-coin summaries over values that name their own sources: `/screen` and `/screen/co-movement` `$.distribution.`, `/conditions` `$.cross_section.`, `/screen/events` `$.rows[i].headlines.` and `$.chart_health.` (the same treatment as the evidence and context chart health and PR #299's `headlines_24h`) | UI-20; AC-20 already settles dated supply records |

## Blast radius

**New (api):**
- `api/analytics/pair_trading/distribution.py`: `distribution(values: Iterable[float \| None]) -> Distribution` (drops `None` and non-finite; NumPy `percentile`, `method="linear"`; returns plain `float`s, `-0.0` as `0.0`).
- `api/analytics/pair_trading/screen_events.py`: `build_screen_events(snap, start_ms, end_ms, asof_iso, asof_ms, now) -> ScreenEventsResponse`.
- Tests: `test_distribution.py` (golden against pandas, UI-12), `test_screen_distribution.py` (`/screen`, `/screen/co-movement` blocks equal pandas on the seeded responses; exclusions, the `with` coin's own row included), `test_conditions_cross_section.py`, `test_screen_events.py` (UI-14 reference, retention both cases, `asof`, family states, unlock rule and size parity, 422, no bar read), additions to `test_server_timing.py`.

**Changed (api):**
- `api/models/pair_trading/common.py`: `Distribution` (additive).
- `api/models/pair_trading/screen.py`: `distribution` on `ScreenResponse` and `CoMoveResponse`; `ScreenEventsResponse`, `ScreenEventsRow`, `HeadlineFamily`, `NextUnlock` (D-P2b-6; `unlock_note` reuses `UnlocksReason` from `models/pair_trading/timeline.py`).
- `api/models/pair_trading/conditions.py`: `ConditionsCrossSection`, `ConditionsResponse.cross_section`.
- `api/analytics/pair_trading/screen.py`, `co_movement.py`, `conditions.py`: build the blocks from the values they already compute (no second bar read).
- `api/analytics/pair_trading/timeline_select.py`: `coin_family_counts(snap, pos, coins, families) -> np.ndarray` (one `bincount` per family over the tag table, `pos` already windowed and `known_mask`ed) and `next_unlocks(snap, coins, at_ms, asof_ms) -> positions` (D-P2b-6 rule); tests beside the existing ones.
- `api/routers/pair_trading/screen.py`: the `/screen/events` route; phases on the three routes.
- `api/middleware/server_timing.py`: D-P2b-7 header rule.
- `api/tests/pair_trading/no_verdict.py`, `test_section_source_failure.py` (one `CONFORM` row, D-P2b-8), `test_universe_router.py` (one `PHASE_01_PATHS` line, D-P2b-8), `test_server_timing.py`.

**Changed (web, types only):** `web/lib/types/pair-trading/screen.ts` (`Distribution`, `ScreenResponse.distribution`, the events types), `co-movement.ts` (`CoMoveResponse.distribution`; the type lives there, not in `screen.ts`), `conditions.ts` (`cross_section`). The new fields on the three existing responses are optional (`distribution?:`, `cross_section?:`): untouched test fixtures build full typed responses (`co-movement-fixtures.ts` `cmResponse`, `ScreenView.test.tsx`, `ConditionsStrip.test.tsx`, which PR #299 also changes), and a required field would fail `tsc` there. 2b2 may make them required when it edits those fixtures. The new events types follow the model as is.

**Untouched (P2b1-1):** every file PR #299 changes (`api/data/pair_trading/headline_store.py`, `api/analytics/pair_trading/headlines.py`, `api/analytics/pair_trading/universe.py`, `api/models/pair_trading/universe.py`, `test_section_headline_count.py`, every `web/**` file except the three types files), except the one `PHASE_01_PATHS` line in `test_universe_router.py` (D-P2b-8) and the one `CONFORM` row in `test_section_source_failure.py`, each in a hunk away from PR #299's; `api/analytics/pair_trading/evidence.py`, `api/middleware/` other than `server_timing.py`; `api/analytics/pair_trading/timeline_index.py`, `timeline_wire.py`, `timeline_supply.py`, `timeline_context.py`, `api/routers/pair_trading/timeline.py` (read only: the read model, the wire format and the size rule are reused, never changed); `api/data/**`; `api/main.py`; `api/pyproject.toml`, `api/uv.lock`; `web/package.json`, `web/pnpm-lock.yaml`; `.github/**`; the specs.

## Step 0 - RESEARCH checks (record each in the report)

| ID | Check | Record | Stop if |
|---|---|---|---|
| R1 | On `main`, the touched test files and `api/tests/tooling_guards`; that `test_universe_router.py::test_only_three_pair_trading_paths_exist` lists every route (so the new one needs its line) and that `test_freshness_coverage_guards.py` checks per router file (so it needs none) | pass counts; both facts | anything fails on `main`: record it as the baseline, go on |
| R2 | On the seeded stack: for one coin, `coin_family_counts` by hand (`window` + `known_mask` + tags) equals the number of that coin's headline rows the timetable's `/timeline` returns for the same window and families | both numbers | they differ: stop and report (the membership rule is not what this PLAN says) |
| R3 | `timeline_supply.sourced` and the arguments `/timeline/events` passes for an unlock id (`timeline_wire.py`: the partition's `amount` text, `at`, `live`) | the call | it needs I/O: stop and report |
| R4 | The schedule-coverage states the snapshot carries per coin (`CoverageInputs.sched`, `SchedCov.state`, `timeline.HAS_SCHEDULE`) and how they map to the `UnlocksReason` codes of D-P2b-6 | the mapping | a state maps to no code: report; serve `null` with no code |
| R5 | `/screen/events` time on the 20,000-event fixture (`timeline_v2_world.big_world`, as `test_timeline_wire.py`'s `big_world_manager`), all coins, a 30-day and a 731-day window, live and with `asof` (10 calls each, median), and once on the seeded stack | ms per phase | over 10 ms on the loop: use `_off_loop` (D-P2b-5); over 50 ms in total: report the phase split before Step 6 |
| R6 | `/conditions`: the per-coin lists behind `return_dispersion`, `relative_volume` and `volatility` are complete for every universe coin (left-out coins named); whether the seeded list holds a coin whose series is the BTC reference, and that today's medians include it (D-P2b-4) | the variable names; the BTC fact | a measure is computed without a per-coin list: report |
| R7 | `timeline_wire.status_rows(snap, status, now, total=..., wanted=...)` returns a row for every source of the five families (`headlines.LANE_SOURCES` of the five lanes), the supply sources and the coin-list rows, with no I/O | the rows | a family source is missing from `snap.registry`: stop and report |

## Ordered steps (failing test first, one commit each)

| Step | Work | Tests (run only these after the step) |
|---|---|---|
| 1 | `Distribution` and `distribution()`: golden cases (n = 0, 1, 2, 4, odd and even n, ties, negative values, `None` and NaN dropped, ±inf dropped) equal pandas `Series.dropna().quantile([.25, .5, .75], interpolation="linear")`, `min`, `max`, `count`, bit for bit; every field a plain `float` (never `np.float64`), `-0.0` returned as `0.0` | `test_distribution.py` |
| 2 | `/screen` `distribution.change` (D-P2b-2 exclusions) and `/screen/co-movement` blocks (D-P2b-3), built from the rows already in the response; cache entries unchanged in key. Tests include a `narr`-filtered response, `with=SHIB` (SHIB's own row left out of `corr_with_leg`), and a `-0.0` input | `test_screen_distribution.py`, the existing screen and co-movement router tests |
| 3 | `/conditions` `cross_section` (D-P2b-4); its three medians equal today's served medians; `return_pct` dispersion recomputed from the array equals `return_dispersion.value`; the coin set equals `_compute`'s `ids` | `test_conditions_cross_section.py`, the existing conditions tests |
| 4 | `timeline_select.coin_family_counts` and `next_unlocks` with unit tests on a built snapshot (tags, a market-wide row with and without coin tags, `asof` versions, tombstones, superseded rows, the retention cutoff; for unlocks: a month and a quarter unlock still open, one dated today, two on the same start (`id_ord` order), one known only after `asof`) | the `timeline_select` tests |
| 5 | `screen_events.py` and `GET /screen/events` (D-P2b-5, D-P2b-6): UI-14 reference (`window` + `known_mask` + `bincount` written out in the test), `start < cutoff <= end` (`counted_from`, `headlines_not_retained`, counts from the cutoff) and `end <= cutoff` (`headlines` null, never zeros), a family whose sources all failed (`counted` false, `null` counts), `next_unlock` `start`/`end`/`size` equal `/timeline/events`' record for the same id (live and one `asof`), `unlock_note` codes, the 422 cases (span 731 days passes, 732 fails), `bar_store` and the `cache` readers patched to raise (no bar or file read) | `test_screen_events.py` |
| 6 | `Server-Timing` (D-P2b-7): header names per route (a miss `read, compute, tot`, a hit `compute, tot`, `/screen/events` the timetable's five), `tot` last, the timetable's header unchanged | `test_server_timing.py` |
| 7 | Gates (D-P2b-8): seeded requests, models, `COMOVE_WORDS`, the `PHASE_01_PATHS` line, the `CONFORM` row | `no_verdict` tests, `test_universe_router.py -k paths`, `test_section_source_failure.py -k "coingecko-supply"` |
| 8 | TypeScript types (additive, matching the Pydantic models field for field; the new fields on the three existing responses optional) | `pnpm --filter web exec tsc --noEmit` |
| 9 | Exit gate below, once | all |

## Acceptance criteria

`U` 13 rows UI-12, UI-14, UI-20 are normative. Slice rows:

| ID | Criterion | Proven by |
|---|---|---|
| P2b1-1 | No file of the "Untouched" list changes | `git diff --exit-code` (exit gate) |
| P2b1-2 | Every `distribution` equals the pandas reference over exactly the D-P2b-2 rows (UI-12) | pytest golden |
| P2b1-3 | `/conditions` `cross_section` medians equal the served medians; arrays are in universe order with `null` for a coin whose measure is not `ok` | pytest |
| P2b1-4 | `/screen/events` counts equal `window` + `known_mask` + `bincount` on the read model (UI-14); a window starting before the cutoff carries `counted_from` and `headlines_not_retained` and counts only from the cutoff; a window ending at or before it gives `null` counts, never 0 | pytest |
| P2b1-5 | `next_unlock` follows D-P2b-6 (open month or quarter unlocks and today's count, ties by `id_ord`, `known_mask` at `asof`); its `start`, `end` and `size` equal `/timeline/events`' record for the same id, live and with `asof` | pytest |
| P2b1-6 | `/screen/events` reads no bar and no file (bar store and `cache` readers patched to raise) | pytest |
| P2b1-7 | `Server-Timing`: `/screen` and `/screen/co-movement` print `read, compute, tot` on a miss and `compute, tot` on a hit; `/screen/events` the timetable's five names; `/timeline`'s header is unchanged | pytest |
| P2b1-8 | No verdict word in any new field or value; the new route is in `SEEDED_REQUESTS` (UI-20) | `no_verdict` tests, `api/tests/tooling_guards` |
| P2b1-9 | AC-20 passes for every source with the one new `CONFORM` row | `test_section_source_failure.py` |
| P2b1-10 | The TypeScript types compile and match the models (field names; the new fields on `ScreenResponse`, `CoMoveResponse`, `ConditionsResponse` optional); no other `web/**` file changes | `tsc`; exit-gate diff |
| P2b1-11 | Missing data is never 0 on `/screen/events`: a family with no usable source and a window outside retention give `null`, and `families[]` names each source's state | pytest |

## PVL (self-check, 15-12-26)

- Every 2b data item of `U` 7.1, 7.4 and 9.2 maps to a step: distributions → 1, 2; Conditions dot-strip values → 3; group 4 → 4, 5; `Server-Timing` → 6; gates → 7; types → 8. Nothing of the table, the scatter or the copy is in this PLAN (2b2).
- `U` 18 kept: Python computes every figure; no new dependency (NumPy and pandas are already there); no verdict; the read model and the size rule are reused, never re-implemented (`U` 9.2 "shared code").
- No file of PR #299 is touched, so 2b1 and 2a merge in either order; if 2a merges first, merge `main` into this branch before the exit gate.
- Cycle 2 (15-12-26, owner review "feedback please.md", every point checked on `main`): added the route-inventory line (R1), the envelope and family source states (`null`, never 0), the `end <= cutoff` case, the next-unlock rule (Pair evidence's `(end or date) >= today`, `id_ord` ties), the `with` coin's own row out of `corr_with_leg`, plain floats, the 731-day cap from `timeline.MAX_DAYS`, the miss/hit header split, optional TS fields and the third types file `co-movement.ts`, R5 on the 20,000-event fixture, R7. Not taken: serving the unlock kind (the read model has none; changing it is outside this slice); a `ContextVar` fix in `server_timing.py` (it already uses a mutable holder); clamping the window to `asof` (the timetable does not).
- Open for 2b2 (not here): the web fetchers (2a changed the client files), group chips and keys, `RangeTrack`/`Sparkline` cells, the scatter, coin-table copy, Dusk row inks, the Conditions dot strips and UI-59's Screen-tab half (about 70 px for the Screen rows above the chart, 100 in Quant Mode; 2a PLAN "Handoffs").

## Exit gate

From the checkout root, once, after the last edit:

```
UV_FROZEN=1 uv run --project api python -m pytest api/tests/pair_trading -q      # full section suite, once
UV_FROZEN=1 uv run --project api python -m pytest api/tests/tooling_guards -q
pnpm --filter web exec tsc --noEmit
git diff --name-only origin/main -- web          # only the three types files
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
- R7 shows a family source missing from the snapshot's registry.
- `next_unlock.size` cannot equal `/timeline/events`' value without changing `timeline_supply.py`.
- A gate (no-verdict lists, label scope, freshness guard) can only pass by changing the gate.

## Phase loop progress

| Step | State | Evidence |
|---|---|---|
| PLAN | done 15-12-26 | this file |
| PVL | done 15-12-26 | section "PVL" |
| Owner decisions D-P2b-1 to D-P2b-8 | accepted 15-12-26 with review patches | owner review file "feedback please.md"; section "PVL" cycle 2 |
| PVL cycle 2 | done 15-12-26 | section "PVL" |
| Step 0 | done 15-12-26: R2 to R7 recorded (none stops); R1 not run separately | report heading 6 |
| Steps 1 to 9 | steps 1 to 8 built 15-12-26 (one commit each); step 9 exit gate: section suite 26 failed (B-1) | report headings 2, 6, 9 |
| Review | stopped at review on B-1 (AC-20 walk against the new fields' shapes) | report heading 9 |

## Verification evidence

| Step | Command | Result | Commit |
|---|---|---|---|
| 1 | `pytest test_distribution.py` | 15 passed | `753f3a40` |
| 2 | distribution, screen, co-movement tests | 80 passed | `4854cf2c` |
| 3 | conditions tests | 45 passed | `fdfc14e7` |
| 4 | `test_timeline_select_screen.py`, `test_timeline_select.py` | 8 + 4 passed | `76f2f912` |
| 5 | `test_screen_events.py` | 17 passed | `fd7ed4d8` |
| 6 | `test_server_timing.py` | 10 passed | `85c6528a` |
| 7 | no-verdict, paths; source failure `-k coingecko-supply` | 91 passed; 2 passed | `e7378e50` |
| 8 | `pnpm exec tsc --noEmit` | exit 0 | `0295163d` |
| 9 | `pytest api/tests/tooling_guards` | 213 passed | `0295163d` |
| 9 | `pytest api/tests/pair_trading` | 2,114 passed, 26 failed (B-1), 1 skipped | `0295163d` |
| 9 | `git diff` gates (web, untouched list, `--check`) | as expected | `0295163d` |

## Handoffs to later slices

- PT-UI-2b2: wire `/screen/events` and the `distribution` blocks into the table (fetchers with `AbortSignal`, as 2a's D-3), and take UI-59's Screen-tab half (2a PLAN "Handoffs").
- PT-UI-3 (Pairs tab, matrix) reuses `distribution()` for `distribution_short_history`; it adds no second quantile function.
- TT 7 / PT-UI-6 perf record reads the new `Server-Timing` phases.

## Resume and execution handoff

The builder works from `F/PT-UI-2b1_REF_15-12-26.md` on branch `claude/pt-ui-2b1-screen-data`. The planner reviews in the cloud and runs any E2E there.
