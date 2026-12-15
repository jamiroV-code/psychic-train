---
name: pt-ui-2b1-report
description: "Worker report for PT-UI-2b1 (Screen table data, API and types only): distribution blocks on /screen and /screen/co-movement, /conditions cross_section, GET /screen/events from the Timetable read model, Server-Timing phases on the Screen routes, gates and TypeScript types. Stopped at review: the AC-20 source-failure walk fails on the new fields."
date: 15-12-26
metadata:
  domain: pair-trading
  task: PT-UI-2b1
  branch: claude/pt-ui-2b1-screen-data
---

# PT-UI-2b1 report: Screen table data (distributions, events group, Server-Timing)

## 1. Task ID

PT-UI-2b1, the data half of PT-UI-2b (PLAN `PT-UI-2b1_PLAN_15-12-26.md`, envelope `PT-UI-2b1_REF_15-12-26.md`).

## 2. Outcome

**Partial: stopped at review on one blocker (B-1).** Steps 1 to 8 are built, committed and pushed, and every step's own tests pass. In the exit gate, `pytest api/tests/pair_trading` failed 26 tests: the AC-20 source-failure walk (`test_section_source_failure.py`, `test_section_staleness.py`, and one test in `test_seed_section.py`) flags the new fields. The PLAN's design (D-P2b-2, D-P2b-4, D-P2b-6) can only pass that walk if the gate or the response shape changes. Both are owner decisions, and the PLAN lists "a gate can only pass by changing the gate" as a blocker (heading 9). The tooling guards, `tsc` and the diff gates are green.

## 3. Summary

- `distribution()` (`analytics/pair_trading/distribution.py`) uses NumPy linear quartiles and gives null points, never 0, when `n = 0`. It equals the pandas reference bit for bit (UI-12).
- `/screen` serves `distribution.change`. `/screen/co-movement` serves one block per numeric column, with `corr_with_leg` only when a leg is given. The D-P2b-2 exclusions apply: `ok` rows only, no BTC reference row, no own-start row, and not the leg's own row in `corr_with_leg`.
- `/conditions` serves `cross_section`: each coin's return, relative volume and volatility, in universe order, with null where the coin's measure is not `ok`. Its medians equal the served medians, and the dispersion recomputed from `return_pct` equals the served dispersion.
- `timeline_select.coin_family_counts` counts headlines per coin and family by tag membership with one `bincount`. `timeline_select.next_unlocks` applies the Pair evidence rule, with ties broken by `id_ord`.
- `GET /screen/events` (`async def`) reads only the pinned snapshot. It serves family states, the retention cutoff (`counted_from`, `headlines_not_retained`), and `next_unlock` with `start`, `end` and `size` equal to `/timeline/events`. It also serves `unlock_note` codes, `chart_health`, and a 422 for a bad instant, `start >= end`, or a window longer than 731 days.
- `Server-Timing`: `/screen` and `/screen/co-movement` send `read, compute, tot` on a miss and `compute, tot` on a hit. `/screen/events` sends the timetable's five names. The timetable's own header is unchanged.
- Gates: `/screen/events` is in `SEEDED_REQUESTS` live and with `asof`, `ScreenEventsResponse` is in `SECTION_MODELS`, `PHASE_01_PATHS` has one new line, and `CONFORM` has one new row.
- TypeScript types are added; the new fields on existing responses are optional.

## 4. Files changed

New (api):
- `api/analytics/pair_trading/distribution.py`
- `api/analytics/pair_trading/screen_events.py`
- Tests: `test_distribution.py`, `test_screen_distribution.py`, `test_conditions_cross_section.py`, `test_timeline_select_screen.py`, `test_screen_events.py`

Changed (api):
- `api/models/pair_trading/{common,screen,conditions}.py`
- `api/analytics/pair_trading/{screen,co_movement,conditions,timeline_select}.py`
- `api/routers/pair_trading/screen.py`
- `api/middleware/server_timing.py`
- Tests: `no_verdict.py`, `test_section_source_failure.py` (one `CONFORM` row), `test_universe_router.py` (one `PHASE_01_PATHS` line), `test_server_timing.py`, `test_conditions_router.py` (D-4)

Changed (web, types only): `web/lib/types/pair-trading/{screen,co-movement,conditions}.ts`.

Untouched (P2b1-1): the exit gate's `git diff --exit-code` list (plus `evidence.py`) is empty, and `git diff --name-only origin/main -- web` lists only the three types files.

## 5. Commits

Branch `claude/pt-ui-2b1-screen-data`, on top of `87a77388` (PLAN and envelope):

| SHA | Step |
|---|---|
| `753f3a40` | 1 `Distribution`, `distribution()` |
| `4854cf2c` | 2 `/screen`, `/screen/co-movement` distributions |
| `fdfc14e7` | 3 `/conditions` `cross_section` |
| `76f2f912` | 4 `coin_family_counts`, `next_unlocks` |
| `fd7ed4d8` | 5 `GET /screen/events` |
| `85c6528a` | 6 `Server-Timing` |
| `e7378e50` | 7 gates |
| `0295163d` | 8 TypeScript types |
| (this commit) | report and PLAN rows |

## 6. Tests run

Machine: the owner PC (Windows 10), worktree `my_site-pt-ui-2b1`. Free memory was 1.0 to 1.6 GB, because of other agents' jobs.

| Check | Result | UTC | SHA |
|---|---|---|---|
| R2 (Phase 07 seed, default range, every coin) | tag count of the `exchange` family by hand equals the coin's `/timeline` row count for each coin with events (FIL 4 = 4). No multi-tag row is in the window. | 2026-12-15T03:0xZ | `4854cf2c` code |
| R3 | `timeline_supply.sourced(snap.supply_archive, snap.supply.get(coin), part.amount[seg_idx], at, live=live)` with `at` = now when live, else `asof` (`timeline_wire.event_item`). Pure: snapshot arrays only. | same | same |
| R4 | `CoverageInputs.sched` states on the seed: `has-schedule`, `zero-events`, `no-schedule-in-source`. Mapping: curated source `not-approved` → `source-not-approved`; `supply_ok` false → `source-unavailable`; state in `HAS_SCHEDULE` → `schedule-has-no-upcoming-unlock`; `no-schedule-in-source` or no entry → `no-unlock-schedule-in-source` (the Pair evidence order). Every state maps to a code. | same | same |
| R5 (`big_world`, 20,098 events, 10 calls, median; the seed's 8 coins) | 30 d live 0.75 ms (slice 0.13, facets 0.35, ser 0.21); 30 d `asof` 0.58 ms; 731 d live 1.26 ms (facets 0.73); 731 d `asof` 0.56 ms. Phase 07 seed (22 coins, 30 d): 1.07 ms. Under 10 ms, so the route stays on the loop (no `_off_loop`). | 2026-12-15T03:2xZ | `fd7ed4d8` code |
| R6 | `_compute`: `ids` = every universe coin with a `coin_id`. Return inputs are `ok` windows (`ret_pct`, formerly an inline list), relative volume is `rv`, volatility is `vols`. The seeded universe holds `bitcoin` and today's medians include it. No measure lacks a per-coin list. | 2026-12-15T02:4xZ | `4854cf2c` |
| R7 | `status_rows` returns a row for each of the 19 family sources, the 4 supply sources and the coin-list rows; none is missing from `snap.registry`; no I/O. | 2026-12-15T03:0xZ | same |
| Step 1 `test_distribution.py` | 15 passed | 02:3xZ | `753f3a40` |
| Step 2 distribution, screen and co-movement router, screen golden, states and cache tests | 80 passed | 02:5xZ | `4854cf2c` |
| Step 3 conditions tests (cross_section, router, states, golden, no_state, seed) | 45 passed | 03:0xZ | `fdfc14e7` |
| Step 4 `test_timeline_select_screen.py`; `test_timeline_select.py` | 8 passed; 4 passed | 03:1xZ | `76f2f912` |
| Step 5 `test_screen_events.py` | 17 passed | 03:2xZ | `fd7ed4d8` |
| Step 6 `test_server_timing.py` | 10 passed | 03:2xZ | `85c6528a` |
| Step 7 no-verdict contract, distribution and route-path tests; `test_section_source_failure.py -k coingecko-supply` | 91 passed; 2 passed | 03:28Z to 03:31Z | `e7378e50` code |
| Step 8 `pnpm exec tsc --noEmit` | exit 0 | 2026-12-15T03:31Z | `0295163d` code |
| Exit: `pytest api/tests/tooling_guards -q` | 213 passed | 03:51Z to 03:55Z | `0295163d` |
| Exit: `pytest api/tests/pair_trading -q` | **2,114 passed, 26 failed, 1 skipped** (B-1) | 03:55Z to 04:49Z | `0295163d` |
| Exit: `git diff --name-only origin/main -- web` | the three types files | 03:3xZ | `0295163d` |
| Exit: `git diff --exit-code origin/main -- <list>` | no output | same | same |
| Exit: `git diff --check origin/main` | no output | same | same |

The 26 failures:
- `test_recorded_failure[...]`, 18 tests: `binance-spot` and `kraken-spot` (`/screen` `$.distribution.change.*`), and 16 headline sources (`/screen/events` `$.families[i].sources.<id>`).
- `test_family_aged_around_its_threshold[...]`, 7 tests: under-protocol, over-announcements, over-bars, over-official, over-protocol, over-publisher, over-service-status. The flagged paths are `/screen/events` `$.rows[i].headlines.<family>`, `$.families[i].sources.<id>`, `$.chart_health.reasons`, and `/screen` `$.distribution`.
- `test_seed_section.py::test_the_failure_walk_does_not_depend_on_the_time_of_day`, 1 test: same cause.

`test_missing_store` passed for every source.

## 7. Tests NOT run (and why)

- R1 (the touched tests and the tooling guards on `main` before the change) was not run separately. The exit gate ran the full suites once, and every failure is on a field this PR adds.
- No E2E: there are no page changes (envelope).
- Memory: `tsc` (03:31Z) ran at 1.1 GB free, below the 1.5 GB rule. The full suite waited until 1.58 GB was free (03:51Z).

## 8. Deviations

- **D-1.** Step 1 was committed before the Step 0 rows were measured. R2 to R7 were measured before the steps that depend on them (R6 before step 3; R2, R3, R4 and R7 before step 4; R5 before step 6), and none stops the PLAN.
- **D-2.** Signatures:
  - `build_screen_events(snap, status, start_ms, end_ms, asof_iso, asof_ms, now, phase)` also takes the status overlay (the family states need it) and the timing recorder.
  - `coin_family_counts` and `next_unlocks` take coin ids, not codes.
- **D-3.** `next_unlock.start` and `end` come from the snapshot columns. `start` is the date of `start_ms`, as `supply.unlock_record` writes it. `end` is the date of `end_ms`, or null for a day unlock with no span. Parity with `/timeline/events`' `record.start`, `record.end` and `record.size` is tested live and with `asof`.
- **D-4.** `test_conditions_router.py::_shape` (outside the listed test files) now treats a number and null as one shape. `cross_section` arrays and quartiles hold null for a coin without the measure, and that test compares the first element's type across intervals.
- **D-5.** The helper tests are in a new file, `test_timeline_select_screen.py`, not in `test_timeline_select.py`.
- **D-6.** The PLAN leaves these open:
  - `/screen/events` rows are the universe coins with a `coin_id`, as in `/timeline`'s scope and `/conditions` `cross_section`.
  - `counted_from` is null when the whole window is retained.
  - `cross_section.window` is the return and volatility window; relative volume keeps its own window in `relative_volume.window`.
  - `chart_health.reasons` holds the `timeline.STATE_CODE` codes of the family and supply states that are not `ok`.
- **D-7.** In Python, the `distribution` fields on `ScreenResponse` and `CoMoveResponse` are required (always served). In TypeScript they are optional, as the PLAN says.
- **D-8.** `analytics/pair_trading/screen.py` and `co_movement.py` import `api.middleware.server_timing` to record `read`. The import is a no-op outside a request.
- **D-9.** One import line in `models/pair_trading/screen.py` was inserted with a script instead of the edit tool (a process slip; the content is the intended import).

## 9. Blockers

**B-1: the AC-20 source-failure walk does not accept the new fields' shapes.** `unexplained()` requires every leaf that changes when a source fails to sit under a dict that names that source: a `source_id`, `fx_source_id`, `publisher_id` or `venue_id` key, a `sources` list holding the id, or a `prov`. Otherwise the leaf must match one `SUMMARY` regex (chart health) or one `CONFORM` row. The PLAN's shapes name no source:

| Field (PLAN) | Why it changes when a source fails | Flagged in |
|---|---|---|
| `/screen` and `/screen/co-movement` `distribution` (D-P2b-2: `ok` values only) | a failed bar source's rows become carried `source-unavailable` values and leave the cross-section | `binance-spot`, `kraken-spot`, staleness over-bars |
| `/conditions` `cross_section` (D-P2b-4: null where not `ok`) | same | (in the same runs; truncated in the message) |
| `/screen/events` `families[].sources` (D-P2b-6: `{source_id: state}`) | the state of the failed source; a dict key is not a naming field | 16 headline sources, staleness, time-of-day test |
| `/screen/events` `rows[].headlines.<family>` and `chart_health` (D-P2b-6) | `counted` flips, so a count becomes null or a null becomes a count; `chart_health` is not a `SUMMARY` path for this route | staleness tests |

The PLAN allows exactly one `CONFORM` row in that file ("Nothing else in those two files"). It lists "a gate can only pass by changing the gate" as a blocker. Options for the owner:
1. Extend the gate: `SUMMARY` regexes for `/screen` and `/screen/co-movement` `$.distribution.`, `/conditions` `$.cross_section.`, and `/screen/events` `$.families.`, `$.rows[i].headlines.` and `$.chart_health.`. These would read as cross-section summaries of the rows and status rows that already name their sources, as the evidence and context chart health are read today. `test_section_staleness.py` extends `SUMMARY` the same way.
2. Change the shapes so each value names its sources:
   - `Distribution` gains `sources: list[str]`, the bar sources of the column's rows.
   - `families[].sources` becomes a list of `{source_id, state}`.
   - each row's `headlines` becomes per-family `{value, sources}`.

   The UI spec's `{min, q25, median, q75, max, n}` shape and D-P2b-6 change.
3. A mix of the two, for example option 2 for `families` and option 1 for the distributions.

I made no change to the gate or the shapes.

## 10. Follow-up

- After B-1 is decided: one fix cycle, then the full `api/tests/pair_trading` suite once more.
- An observation (not a blocker): on the hand-built world, a market-wide row tagged with two coins counts once for each tagged coin (D-P2b-6), while `/timeline` draws it on the market-wide row. The seed has no such row in the window, so R2 holds there.
- Handoffs from the PLAN are unchanged: 2b2 wires the fetchers and the table, PT-UI-3 reuses `distribution()`, and the perf record reads the new phases.

## 11. Context cost

Read:
- the envelope, the PLAN, and `U` 7.1, 8.2, 9.2 and 13 (UI-12, UI-14, UI-20);
- the blast-radius files;
- read only: `timeline_index.py` (snapshot fields, `_headline_row`, `_unlock_row`, `SchedCov`, `CoverageInputs`), `timeline_select.py`, `timeline_wire.py` (`status_rows`, `_tagged`, `event_item`), `timeline_supply.sourced`, `timeline.py` constants, `evidence._unlocks`, `supply.coverage_of` and `unlock_record`, `headlines.LANE_SOURCES`, `server_timing.py`, the timetable router helpers, `timeline_v2_world.py`, and the gate tests (`no_verdict.py`, `test_section_source_failure.py`, `test_section_staleness.py` header).

Root context docs opened: none.

## 12 Review follow-up (planner, cloud, 15-12-26)

- B-1 decided by the planner: a mix (option 3). `families[]` is columnar `{family, sources: [ids], states: [...], counted}`: the block lists its source ids, so AC-20 reads every change inside it as naming the source (a `{source_id, state}` row list would have counted the ids as served values in the section seed). Four `SUMMARY` patterns in `test_section_source_failure.py`: `/screen` and `/screen/co-movement` `$.distribution.`, `/conditions` `$.cross_section.`, `/screen/events` `$.rows[i].headlines.` and `$.chart_health.`. These are cross-coin summaries over values whose own provenance or status rows name the source; the same treatment as the evidence and context chart health and PR #299's `headlines_24h`.
- Deviations accepted: the `test_conditions_router.py` shape helper (number or null), dates derived from the snapshot (parity tested), the scripted import line.
- Observation kept as designed: a multi-coin headline counts for each tagged coin (D-P2b-6), where `/timeline` draws it on the market-wide row; 2b2 states the rule in the group 4 help text.
- Checks: `test_section_source_failure.py` 117 passed (9 min 38 s); `test_screen_events.py` 17 passed; no-verdict and route tests 116 passed; `tsc --noEmit` clean.
