---
name: PT-UI-2b2_PLAN_15-12-26
description: "PT-UI-2b2 of the Pair Trading UI upgrade: the Screen table itself, web only. One Screen deck line and the chart within UI-59's 400 px, the coin table with two pinned columns and four column groups (keys 1 to 4 and chips, `pt_cols`), `RangeTrack` cells from 2b1's `distribution` blocks, the since-anchor sparkline, group 4 from `GET /screen/events`, the scatter panel with two-way brushing, the coin-table copy (Long and Short words, one registry line per venue), and the Conditions dot strips from `cross_section`. Exit UI-11, UI-13, UI-15, UI-16, UI-59 (Screen half), UI-63, UI-56 (Screen blocks), UI-62 (new plot stages) and P2b2-1 to P2b2-12."
status: accepted 15-12-26 (owner card "Accept all nine")
created: 15-12-26
---

# PT-UI-2b2: Screen table (web) - PLAN

`U` = `F/pair-trading-ui-upgrade_SPEC_12-12-26.md` (rev 2.3), F = `process/features/pair-trading/active/pair-trading-ui-upgrade_12-12-26/`. Written against `main` at `a390763` (PR #299 PT-UI-2a, PR #301 parallel tests, PR #302 PT-UI-2b1 merged).

## Purpose

PT-UI-2b2 is the second half of PT-UI-2b (`U` 12 row 5; 2b1 PLAN D-P2b-1). 2b1 served the data: `distribution` on `/screen` and `/screen/co-movement`, `cross_section` on `/conditions`, `GET /screen/events`. This PLAN draws it: the Screen table of `U` 7.1, the Conditions dot strips of `U` 7.4, and UI-59's Screen-tab half (2a PLAN "Handoffs": the Screen rows above the chart get about 70 px, 100 in Quant Mode; today 416 px).

The rule (`U` 7.1, 18): the web places served values. It computes no quantile, count, size or correlation; sorting and positions are the only arithmetic.

## Overview

| # | Piece | Where |
|---|---|---|
| 1 | One Screen deck line (sub-tabs, interval, anchor, mode, "Last n bars", custom anchor behind one disclosure) and the info and count lines moved below the chart | `screen/ScreenView.tsx`, `pair-trading.css` |
| 2 | The coin table: pinned coin column (leg edge, Long and Short words) and since-anchor sparkline; four column groups by chip and keys 1 to 4, kept in `pt_cols` | `coins/CoinTable.tsx`, new `screen/ScreenColumns.tsx`, `screen/ColumnGroupChips.tsx` |
| 3 | `RangeTrack` cells from the `distribution` blocks (groups 1 to 3) | `screen/ScreenColumns.tsx`, `co-movement/CoMoveColumns.tsx` |
| 4 | Group 4 from `/screen/events`: counts by family, next unlock date and size, retention and source-state phrases | new `lib/api/pair-trading/screen-events.ts`, `screen/ScreenEventsProvider.tsx` |
| 5 | Scatter panel (220 px, collapsible): X and Y from served columns, brushing linked both ways with the rows, readout strip | new `screen/ScreenScatter.tsx` |
| 6 | Coin-table copy: "Long" and "Short" words with the coin in their names; registry summary one line per venue; one failure note per block | `coins/CoinTable.tsx` |
| 7 | Conditions dot strips from `cross_section` | new `conditions/DotStrip.tsx`, `conditions/ConditionsStrip.tsx` |
| 8 | Tests: vitest per piece; the E2E Screen and section specs moved to the new table; UI-59 bounding box | `web/components/pair-trading/**/__tests__`, `web/e2e/pair-trading-screen.spec.ts`, `pair-trading-section.spec.ts` |

## Phase completion rules

Each step: its failing tests first, then the code, then only the tests that step touched (owner rule 15-12-26). One commit per step. Vitest runs one file or folder (`pnpm --filter web exec vitest run <path>`); pytest, if ever needed, runs with `--tb=short --no-header -rfE 2>&1 | tail -n 60` (owner rule 15-12-26). The full web suites and the E2E run once, in the exit gate.

## Entry gate (to EXECUTE)

- Owner accepts D-P2b2-1 to D-P2b2-9: done 15-12-26.
- Branch `claude/pt-ui-2b2-screen-table` exists on origin: `main` (`a390763`) plus one commit with this PLAN and its REF.
- Step 0 rows R1 to R6 recorded in the report.

## Decisions taken in this plan (the owner may override before EXECUTE)

| ID | Question | Decision | Why |
|---|---|---|---|
| D-P2b2-1 | Where the table lives | `CoinTable.tsx` stays the one table (no second table, no new route); its column code moves into `screen/ScreenColumns.tsx` (one `Column` record per column: key, group, header, cell, sort value, `distribution` key). `CoMoveColumns.tsx` keeps building the co-movement columns and gains their `distribution` keys. The co-movement chart tab of `ScreenView` (`CoMoveView`, its island) is untouched | Keeps every leg, narrative and drawer behaviour that E2E covers today; one place per column |
| D-P2b2-2 | Pinned columns and groups (`U` 7.1) | Pinned: (a) coin, with its leg edge, rename note, the coin's name as `title`, and the "Long" and "Short" buttons; (b) the since-anchor sparkline (served `ScreenResponse` line values, `Sparkline` with the column's shared y domain stated in the header). Groups: **1 Change** = since-anchor change + `RangeTrack(distribution.change)`, own-start note, narratives; **2 Co-movement** = today's co-movement columns (window, 7 d, 90 d with the 95 % range as `low`–`high` text, change vs 90 d, beta, residual vol, with-leg), each numeric one with its `RangeTrack`; **3 Liquidity and volatility** = the five venue market cells (never summed), `ratio_vol_per_day` with its `RangeTrack`, bar coverage (bars used / expected from `WindowSpan`, a muted proportion bar with the count text), market-value position, price source; **4 Events and supply** = D-P2b2-4. Default group 1. Chips and keys `1` to `4` (`useKeyBinding`, listed in the key list) write `pt_cols` through `view-params.ts` (key exists; default omitted, so the default URL stays clean) | The spec's four groups; every column served today keeps a home; the name moves to `title` and the drawer, which already shows it |
| D-P2b2-3 | `RangeTrack` input | A served `Distribution` with `n = 0` (all fields `null`) maps to `dist: null` with the phrase "no coin with this number"; otherwise the block as served. The row's own value: the cell's served value when its state is `ok`, else `value: null` with its `VALUE_STATE_PHRASE`. `n` is printed beside every track ("of n coins"). A missing block (an older API answer without `distribution`) shows the block's "not loaded" mark once in the header, never per cell | `U` 6.4, 8.2; 2b1 D-P2b-2 (`n = 0` gives nulls); the optional TS fields |
| D-P2b2-4 | Group 4 cells | Fetched only while group 4 is open (`U` 5.3 load order), one `GET /screen/events?start=&end=&asof=` with `start` = the Screen's resolved anchor instant, `end` = its newest bar close, `asof` = the shell's `tl_asof` when set; aborted on change. Columns: one count per family (`exchange`, `official`, `news`, `protocol`, `service-status`); a `null` count reads "source unavailable" when that family's `counted` is false, "not retained" when the response's `headlines` is null; with `counted_from` set, the header reads "since <date>" and a note names `headlines_not_retained`. Next unlock: the date in its precision (day; "Dec 2026"; "Q4 2026"), and the size as "x % of circulating" with its supply date (`size.prov.observed_at`), or its state phrase; no countdown, no "soon"; else the `unlock_note` phrase. One note per failed request (UI-56). The family's source states (`families[].sources`, `states`) show in the header's help text | `U` 7.1 group 4; 2b1 D-P2b-6; counts and dates only |
| D-P2b2-5 | Screen deck and UI-59 | One deck line: the chart sub-tabs (returns, co-movement), interval, anchor (Today, This week, This month), mode, and one "More" disclosure holding "Last n bars" and the custom date. The four info lines (header, sources, coverage, data span) and the two count lines move into one muted line plus a "Details" disclosure **below** the chart. Narrative chips move into the table's head row (beside the group chips). Target at 1440 × 900 on the E2E seed, Paper and Dusk: the chart host starts by 400 px (340 Quant Mode); P2b2-1 | 2a PLAN handoff; UI-59 |
| D-P2b2-6 | Scatter panel (`U` 7.1) | A collapsible panel (closed by default, 220 px open) under the chart sub-tabs, plain SVG in React (at most the universe's coins; no island, no new dependency). X and Y are two `<select>`s over the served numeric columns of groups 1 to 3 (default X `corr_btc`, Y since-anchor change). Points: served values only; a coin with either value missing is not drawn and is counted ("n not drawn"). Leg points carry their inks and `LegEdge` marks. Brushing (pointer drag, or keyboard: arrows move a focus point, Space adds it) selects coins; the table then shows only those rows with today's brush note and Clear. Hovering or focusing a row outlines its point. The readout strip (`ReadoutStrip`, `useReadout`) shows the coin and both values. No fitted line, no regression, no quadrant labels. The plot stage carries `data-board-surface="comparison"` (UI-62) | UI-16; D-2; one brush model (today's co-movement brush stays for its own chart) |
| D-P2b2-7 | Coin-table copy (UI-63, UI-56) | Buttons read "Long" and "Short" (24 px min), accessible names "Set <SYM> as the long leg" / "short leg", `aria-pressed` kept; the filled leg style stays. Registry summary: one line per venue, "Binance USD-M: 51 verified · 3 unverified · 18 without a row". A failed co-movement, screen or events request shows one note above the table; its cells show `NotLoaded` only | `U` 7.1 copy; UI-56 |
| D-P2b2-8 | Conditions dot strips (`U` 7.4) | Under each of return dispersion, relative volume and volatility on the Conditions tab: a `DotStrip`, one dot per coin with a value (served `cross_section` arrays, x by value on the `RangeTrack` scale of that measure's `distribution`), the legs' dots in their inks, the `RangeTrack` box and median tick behind, `n` printed, nulls counted ("n without a value"). No threshold line, no colour by value. Keyboard: the strip is one focusable image with a text alternative listing min, median, max and the legs' values; the full per-coin list is in a "Values" disclosure | `U` 7.4; served values only |
| D-P2b2-9 | Test ids | Every `data-testid` the E2E specs use today keeps its meaning where its element survives (`pt-coin-table`, `pt-coin-row-*`, `pt-choose-long-*`, `pt-choose-short-*`, `pt-cm-*`, `pt-sort-*`, `pt-detail-*`, `pt-narr-*`, the Screen header and list ids). An element that moves keeps its id at its new place. An assertion on removed text (the "L"/"S" labels, the run-on registry sentence, cells repeating failures) is updated in the same step that removes it, and listed in the report | The E2E specs stay the safety net; no silent test loss |

## Blast radius

**New (web):** `web/components/pair-trading/screen/ScreenColumns.tsx`, `ColumnGroupChips.tsx`, `ScreenEventsProvider.tsx`, `ScreenScatter.tsx`; `web/components/pair-trading/conditions/DotStrip.tsx`; `web/lib/api/pair-trading/screen-events.ts` (`fetchScreenEvents(q, signal)`, typed client errors as the 2a clients); `web/lib/pair-trading/screen-columns.ts` (pure helpers: unlock date by precision, family phrases, distribution mapping, scatter domain); their vitest files.

**Changed (web):** `coins/CoinTable.tsx`, `screen/ScreenView.tsx`, `co-movement/CoMoveColumns.tsx`, `conditions/ConditionsStrip.tsx`, `app/pair-trading/pair-trading.css` (this PR owns it, `U` 12), `web/e2e/pair-trading-screen.spec.ts`, `web/e2e/pair-trading-section.spec.ts` (UI-59 Screen half and moved assertions), the touched components' existing vitest files.

**Untouched (P2b2-1):** `api/**` (2b1 served everything; a missing field is a stop, not an API edit); `web/app/pair-trading/layout.tsx`, `web/components/pair-trading/evidence/LegEvidencePanel.tsx`, `ScreenTabs.tsx`, `shared/**` (primitives used as they are; a primitive bug is a stop), `timeline/**`, `pair/**`, `islands/**`, `web/lib/types/**` (2b1's types are used as they are), `web/lib/pair-trading/view-params.ts` and `links.ts` (`pt_cols` exists), `web/package.json`, `web/pnpm-lock.yaml`, `.github/**`, the specs.

## Step 0 - RESEARCH checks (record each in the report)

| ID | Check | Record | Stop if |
|---|---|---|---|
| R1 | On `main`: `tsc`, vitest of `web/components/pair-trading` and `web/lib/pair-trading`, and the two E2E specs (cloud or a second stack, never the live checkout) | pass counts; E2E baseline failures by name | anything fails on `main`: record as the baseline, go on |
| R2 | Inventory: every `data-testid` and visible-text assertion on the coin table, the Screen header lines and the co-movement cells in the two E2E specs and the vitest files | the list with each id's D-P2b2-9 fate (kept, moved, text updated) | an assertion has no home in D-P2b2-2 or D-P2b2-5: stop and report |
| R3 | At 1440 × 900 on the E2E seed, Paper and Quant Mode: the top of the Screen chart host and of the tab panel today | px | the tab panel starts below 330 px (233): the shell grew; report |
| R4 | `/screen/events` on the seed: one call with the Screen's anchor and newest close returns rows for every coin, `families` and either counts or `headlines: null` | the response's shape | a field of the 2b1 model is missing: stop |
| R5 | `distribution` keys present on the seeded `/screen` and `/screen/co-movement` (with and without `with`) and `cross_section` on `/conditions` | the keys | a key named in D-P2b2-2 is missing: stop |
| R6 | `Sparkline`, `RangeTrack`, `ReadoutStrip`, `LegEdge`, `useKeyBinding` APIs as on `main` (props used by this PLAN exist) | the props used | a needed prop is missing: stop and report (no change to `shared/**`) |

## Ordered steps (failing test first, one commit each)

| Step | Work | Tests (run only these after the step) |
|---|---|---|
| 1 | `screen-columns.ts` helpers and `ScreenColumns.tsx` column records (D-P2b2-2, D-P2b2-3): distribution mapping, unlock date by precision, family phrases, sort values | their vitest files |
| 2 | `CoinTable.tsx`: pinned columns, group chips and keys 1 to 4 on `pt_cols`, groups 1 to 3 with `RangeTrack` cells, the since-anchor sparkline (UI-11, UI-13, UI-15) | `CoinTable` and `ScreenColumns` vitest |
| 3 | Coin-table copy (D-P2b2-7): Long and Short words and names, registry lines, one note per failed block (UI-63, UI-56) | the same vitest files |
| 4 | `screen-events.ts` client and `ScreenEventsProvider.tsx`, group 4 cells (D-P2b2-4): loads only with group 4 open, aborts on change, `tl_asof` passed | their vitest files (request order, abort, phrases) |
| 5 | `ScreenView.tsx` deck line and the lines below the chart (D-P2b2-5) | `ScreenView` vitest |
| 6 | `ScreenScatter.tsx` (D-P2b2-6): points, missing count, brush both ways, keyboard brush, readout, no fitted line (UI-16) | `ScreenScatter` vitest |
| 7 | `DotStrip.tsx` in `ConditionsStrip.tsx` (D-P2b2-8) | `ConditionsStrip` and `DotStrip` vitest |
| 8 | E2E: the two specs moved per R2; new tests for UI-11 (chips and keys, pinned columns stay), UI-16 (brush links rows and points), UI-63, and UI-59's Screen half (chart host by 400 px, 340 Quant Mode, Paper and Dusk) | the two E2E specs only |
| 9 | Exit gate below, once | all |

## Acceptance criteria

`U` 13 rows UI-11, UI-13, UI-15, UI-16, UI-59 (Screen tab), UI-63, and UI-56 and UI-62 for the Screen blocks are normative. Slice rows:

| ID | Criterion | Proven by |
|---|---|---|
| P2b2-1 | No file of the "Untouched" list changes | exit-gate diff |
| P2b2-2 | At 1440 × 900 on the E2E seed, Paper and Dusk, the Screen chart host starts by 400 px (340 in Quant Mode) | E2E bounding box |
| P2b2-3 | Group chips and keys 1 to 4 switch the columns and write `pt_cols`; the pinned columns and the sort stay; the default URL has no `pt_cols` | vitest; E2E |
| P2b2-4 | Every `RangeTrack` places the served value and distribution; `n = 0` shows the phrase; no band colour | vitest |
| P2b2-5 | The since-anchor sparkline breaks at nulls and draws a lone value as a dot | vitest |
| P2b2-6 | `/screen/events` is requested only while group 4 is open, with the anchor, newest close and `tl_asof`; a change aborts the old request | vitest (request log) |
| P2b2-7 | Group 4: `null` counts read their phrase, never 0; `counted_from` shows "since <date>"; the unlock date follows its precision; the size names its supply date; no countdown word | vitest |
| P2b2-8 | Scatter: served values only, missing values counted, brushing filters the rows and a focused row outlines its point, readout shows the coin and both values, no fitted line, plot stage `data-board-surface="comparison"` | vitest; E2E |
| P2b2-9 | "Long" and "Short" visible with names naming the coin; the registry summary is one line per venue | vitest; E2E |
| P2b2-10 | A failed co-movement, screen or events request shows one note; no cell repeats failure text | vitest |
| P2b2-11 | Conditions dot strips: one dot per served value, legs inked, nulls counted, no threshold line | vitest |
| P2b2-12 | No verdict word in any new visible text (the section's E2E verdict scan and `COMOVE_WORDS`); "passive" nowhere in tracked source | E2E; `test_perp_label_scope.py` |

## PVL (self-check, 15-12-26)

- Every 2b2 row of `U` 7.1, 7.4 and the 2a handoff maps to a step: deck and UI-59 → 5, 8; groups, pins, tracks, sparkline → 1, 2; copy and failure notes → 3; group 4 → 4; scatter → 6; dot strips → 7. The coverage tab, coin drawer and island cursor contract stay in PT-UI-2c.
- `U` 18 kept: no new dependency, no figure computed in the web, no verdict; 2b1's API is used as served (Untouched `api/**`).
- One PR owns `pair-trading.css` (`U` 12): this one; PT-UI-2c starts after it merges.
- The scatter is plain SVG: at most the universe's coins (about 100), so no canvas or island is needed; the readout updates by `textContent` in one rAF (`useReadout`).

## Exit gate

From the checkout root, once, after the last edit:

```
pnpm --filter web exec tsc --noEmit
pnpm --filter web exec vitest run components/pair-trading lib/pair-trading lib/__tests__
UV_FROZEN=1 uv run --project api python -m pytest api/tests/tooling_guards -q --tb=short --no-header -rfE 2>&1 | tail -n 60
COMPARISON_E2E=1 SCREENER_REFRESH_WORKER=0 PAIR_TRADING_COLLECTOR=0 UV_FROZEN=1 pnpm --filter web test:e2e -- --trace off   # cloud or a second stack; never the live checkout
git diff --name-only origin/main -- api web/lib/types web/app/pair-trading/layout.tsx web/components/pair-trading/shared web/components/pair-trading/timeline web/components/pair-trading/pair web/islands web/package.json web/pnpm-lock.yaml   # empty
git diff --check origin/main
```

E2E failures are compared with R1's baseline by name; a new failure is a blocker.

## Blockers that would justify BLOCKED

- R2 finds an E2E assertion with no home in the new layout.
- A served field this PLAN reads is missing (R4, R5), or a shared primitive lacks a needed prop (R6).
- UI-59's 400 px cannot be met without changing `layout.tsx` (2a's file).

## Phase loop progress

| Step | State | Evidence |
|---|---|---|
| PLAN | done 15-12-26 | this file |
| PVL | done 15-12-26 | section "PVL" |
| Owner decisions D-P2b2-1 to D-P2b2-9 | accepted 15-12-26 | owner card "Accept all nine", 10:28 UTC |
| Step 0 | done 15-12-26 (R3 measured in step 8; R1's E2E baseline taken from the 2a report) | report heading 3 |
| Steps 1 to 8 | done 15-12-26 | commits `8c546295` to `9a5826d9` |
| Step 9 (exit gate) | done 15-12-26: green except one known date-window baseline E2E failure | report heading 6 |
| Review | not started (draft PR open) | |

## Verification evidence

| Step | Command | Result | Commit |
|---|---|---|---|
| 0 (R1) | `tsc --noEmit`; `vitest run components/pair-trading lib/pair-trading` on main | clean; 44 files, 511 passed | `a3907634` |
| 1 | `vitest run` screen-columns + ScreenColumns | 13 passed | `8c546295` |
| 2 | `vitest run` CoinTable, co-movement-view, screen-table, ScreenColumns | passed | `acc503b9` |
| 3 | same files + ScreenView | passed | `88138728` |
| 4 | `vitest run` screen-events + CoinTable | passed (6 new) | `9c888418` |
| 5 | `vitest run` ScreenView | passed | `9f3947c4` |
| 6 | `vitest run` screen-scatter; `tsc --noEmit` | 6 passed; clean | `ca458b7d` |
| 7 | `vitest run components/pair-trading/conditions`; `tsc --noEmit` | 21 passed; clean | `a050a846` |
| 8 | E2E `pair-trading-screen.spec.ts` + `pair-trading-section.spec.ts` (3 runs, 2 fix cycles) | run 1: 37 passed, 3 failed (chart host at 476 px, two test races); run 2: 46 passed, 1 failed (a leg-click race); run 3 (screen spec): 26 passed | `9a5826d9` |
| 9 | `tsc --noEmit` | clean | `9a5826d9` |
| 9 | `vitest run components/pair-trading lib/pair-trading lib/__tests__` | 91 files, 916 passed | `9a5826d9` |
| 9 | `pytest api/tests/tooling_guards` | 241 passed | `9a5826d9` |
| 9 | full `pnpm test:e2e` | 200 passed, 4 failed (Dusk contrast of pinned cells: fixed; onchain AC-11 and timeline TT-18: passed on rerun; `pair-trading-pair.spec.ts:221`: 2a's R1 date-window baseline) | `9a5826d9` |
| 9 | rerun contrast, onchain, pair, timetable-context specs | 66 passed, 1 failed (`pair:221`, baseline) | `6147c2ae` |
| 9 | untouched-files diff vs merge base; `git diff --check` | empty; clean | `6147c2ae` |

## Handoffs to later slices

- PT-UI-2c (Coverage tab, coin drawer, island cursor contract) starts after this PR merges (it owns `pair-trading.css` next).
- PT-UI-3 reuses `ScreenColumns`' `RangeTrack` cell for the pair scan and `DotStrip` where a cross-section is drawn.
- TT 7 / PT-UI-6 runs axe on the new table, scatter and dot strips.

## Resume and execution handoff

The builder works from `F/PT-UI-2b2_REF_15-12-26.md` on branch `claude/pt-ui-2b2-screen-table`. The planner reviews in the cloud and runs the full E2E there.
