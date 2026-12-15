---
name: plan:pair-trading-ui-upgrade-pt-ui-2a
description: "PT-UI-2a of the Pair Trading UI upgrade (first of three PT-UI-2 PRs): the /pair-trading tab row (Screen, Conditions, Headlines) with the market context bar above it on one shared /conditions request; the Conditions tab (ConditionsStrip moved there, plus the timetable's btc-vs-average and share-above-average series from /timeline/context); the Headlines tab (HeadlinesLane moved out of the layout, 20 items per lane then 'Show 20 more') and the shell's one-line headline count, computed in Python on `/section`; the section-wide 'As known on' control and banner, replacing the Timeline's own; live-only notes; plot stages on the comparison surface. Exit UI-10, UI-17, UI-46, UI-47 (/pair-trading), UI-56, UI-58, UI-62 and P2a-1 to P2a-12 (UI-59's Screen-tab half moved to 2b at review, 15-12-26)."
date: 14-12-26
metadata:
  node_type: memory
  type: plan
  feature: pair-trading
  phase: pair-trading-ui-upgrade-pt-ui-2a
---

# PT-UI-2a - Tabs, context bar, Conditions and Headlines tabs, "As known on"

**Program:** pair-trading, UI upgrade (interleaved with Timetable v2; `U` section 12, row 5, first of three PRs: D-P2-1)
**Date:** 14-12-26
**Complexity:** COMPLEX. Tier RT4 (every Pair Trading page changes: the headline lane leaves the layout, the shell gains a control; `/section` gains one field).
**Base:** `main` after Timetable Slice 2 (PR #298) has merged. Branch `claude/pt-ui-2a-tabs` = that `main` plus one commit holding this PLAN and its briefing.
**Normative design:** `U` = `F/pair-trading-ui-upgrade_SPEC_12-12-26.md` (revision 2.3), sections 4.1, 4.2, 5.3, 5.4, 6.14, 7.1 (first bullet only), 7.4 (first bullet only), 7.9, 9.1, 11, 12, 13 (rows named below), 17, 18. Frozen timetable spec `T` = `process/features/pair-trading/active/pair-trading-timetable-v2_10-12-26/pair-trading-timetable-v2_SPEC_10-12-26.md` section 4.5 (the banner wording). Where this plan and `U` differ, `U` wins unless this plan names the change under "Decisions".

`F` = `process/features/pair-trading/active/pair-trading-ui-upgrade_12-12-26/`.

## Purpose

Today `/pair-trading` stacks the market measures (`ConditionsStrip withMarket`), the Screen chart and the coin table, and every Pair Trading page ends with the five headline lanes, which make each page 42,000 to 55,000 px tall (briefing; about 80 % of it the lanes). Timetable Slice 2 built "As known on", but only the Timeline can set it.

PT-UI-2a gives the section its tab structure and moves the long blocks out of the way: one passive context line stays in view, the market measures and the headlines get their own tabs, the shell shows one headline-count line instead of the lanes, and one "As known on" control serves every page.

Owner review 14-12-26 (`feedback6.md`, 23:59 Brussels): D-P2-2, D-P2-3, D-P2-5, D-P2-6, D-P2-8 and D-P2-11 approved; D-P2-4, D-P2-9 and D-P2-10 approved with conditions; D-P2-7 modified. The table below carries the accepted text.

Not in this PR: the Screen table rebuild, column groups, `distribution` blocks, the events group, the scatter (PT-UI-2b); the Coverage tab, the coin drawer, the island cursor contract and tick rules (PT-UI-2c); the Pairs and Co-movement tabs (PT-UI-3); the Pair workbench, its context bar and evidence tabs (PT-UI-4). The only API change is the headline count on `/section` (D-P2-7).

## Overview

| Need | Where today (`main` after PR #298) | PT-UI-2a use |
|---|---|---|
| Screen page | `web/app/pair-trading/page.tsx`: `ConditionsStrip withMarket`, then `ScreenProvider` > `CoMoveProvider` > `CoinTable chart={<ScreenView />}` | tab row; Screen tab = the provider stack as it is |
| Context bar | `shared/MarketContextBar.tsx` (PT-UI-1, built and tested, not mounted) takes a `ConditionsResponse` prop | mounted above the tabs on a shared `/conditions` request |
| Market measures | `conditions/ConditionsStrip.tsx` fetches `/conditions` itself (`useLoad`); also mounted on the Pair page | Conditions tab, fed by the shared request; the Pair page keeps its own fetch until PT-UI-4 |
| Timetable market series | `/api/pair-trading/timeline/context` channels `btc-vs-average`, `share-above-average` (1d bars, 200-bar average, no legs needed; Slice 2); `getTimelineContext`, `mergeTiles`, `tileAt` in `components/pair-trading/timeline/context-tiles.ts` | Conditions tab series (UI-17) |
| Headline lanes | `layout.tsx` mounts `HeadlinesLane` after the view; `headlines/HeadlinesLane.tsx` (`HeadlinesPanel`, scope all/legs, round-ups, refresh), `HeadlineList.tsx` renders every item | Headlines tab; 20 per lane; shell count line |
| Pair headlines | `evidence/LegEvidencePanel.tsx` "Tagged headlines" block per leg (`data-testid="pt-leg-evidence-{side}-headlines"`, no `id`) | the Pair page's count line links there until PT-UI-4 |
| "As known on" | `view-params.ts` `readAsof`/`writeAsof`; the Timeline's own form (`TimelineContextControls.tsx`: `pt-tl-ctx-asof`, `-set`, `pt-tl-ctx-live`) and banner (`TimelineSection.tsx`: `pt-tl-asof-banner`); `TimelineSection` reads its settings once at mount (`useState(() => readSettings(params))`) and writes the URL with `history.replaceState` | one shell control and banner; the Timeline reads `tl_asof` from the URL |
| URL writer | `selection.ts` `usePairSelection().update` uses `router.replace(…, { scroll: false })` and keeps other keys (`selectionQuery`) | the shell control writes `tl_asof` the same way |
| Plot stages | `data-board-surface="comparison"` on the Timeline stage, the evidence strip, `MatrixCanvas`, the selection bar; missing on `pt-chart-host` (`ScreenChart.tsx`), `pt-cm-scatter-host` (`CoMoveView.tsx`), the `PairCharts.tsx` hosts | every plot stage (UI-62) |
| Load order | `SectionStatus` starts `/section` once `/universe` has settled (PT-UI-1 D-14); `CollectionStatus` loads `/collection` when its disclosure opens | the count line reads the same `/section` response |
| Headline store | `api/data/pair_trading/headline_store.py`: `items-YYYY-MM.json` keyed by `first_seen_at` month, `runs/<source_id>.json` (`at`, `ok`); `read()` filters on `published_at` and opens every month file; `api/analytics/pair_trading/headlines.py` `LANE_SOURCES`, `source_rows`; `/section` = `universe.build_section` → `SectionResponse` (`api/models/pair_trading/universe.py`) | `count_first_seen`, `headlines_24h` on `/section` (D-P2-7) |

## Phase completion rules

RIPER-5: RESEARCH (Step 0) → PLAN (this file) → PVL → EXECUTE (failing test first, one commit per step) → EVL and review → owner preview on the data copy (API :8150 with `SCREENER_REFRESH_WORKER=0` and `PAIR_TRADING_COLLECTOR=0`, web :3150) → merge → `sync-main.ps1` → live check that opens each Pair Trading page and each tab. The sync rebuilds the web and re-syncs nothing for the API (no dependency change); the API serves the new `/section` field only after the owner-approved `mysite-api` restart. Heavy jobs one at a time; no headless browser on the serving PC.

## Entry gate (to EXECUTE)

1. Timetable Slice 2 merged (PR #298). Not yet.
2. PVL on this plan. Done 14-12-26 (section "PVL").
3. The owner accepts or overrides D-P2-1 to D-P2-11. Done 14-12-26 (phase-loop row).
4. The owner's "ENTER EXECUTE MODE": given by the builder briefing `F/PT-UI-2a_REF_14-12-26.md`.

## Decisions taken in this plan (the owner may override before EXECUTE)

| ID | Question `U` leaves open | Decision | Why |
|---|---|---|---|
| D-P2-1 | `U` 12 row 5 puts about 25 criteria, a backend change and the island contract in one slice | PT-UI-2 ships as three PRs, in this order, each with its own PLAN: **2a** (this PLAN): tabs, context bar, Conditions and Headlines tabs, count line, "As known on", live-only notes, plot stages, load order. Exit UI-10, UI-17, UI-46, UI-47 (`/pair-trading`), UI-56, UI-58, UI-62 and the shell budget P2a-12 (review B-1, 15-12-26: UI-59's Screen-tab half moved to 2b). **2b**: Screen table: column groups and pinned columns, `distribution` blocks on `/screen`, `/screen/co-movement` and `/conditions` (the Conditions tab's dot strips, 7.4 second bullet), group 4 from the read model with its `tl_asof` values, `Server-Timing` on `/screen`, `RangeTrack` and `Sparkline` in the table, scatter, coin-table copy, Dusk inks on rows (PT-UI-1 D-7). Exit UI-11 to UI-16, UI-20, UI-63. **2c**: Coverage tab with its endpoint, coin drawer, island cursor contract, tick and end-label rules, the readout's local-time note on the Screen chart (PT-UI-1 D-15). Exit UI-18, UI-19, UI-51, UI-64, UI-66, UI-67 (drawer half) | Each PR stays reviewable and fits the builder's PC (Slice 2's local gate stopped at 48 % on memory); `pair-trading.css` has one owner at a time anyway (`U` 12), so the three run in sequence |
| D-P2-2 | Which tabs exist before their views | **Approved.** The tab row shows only built tabs: Screen, Conditions, Headlines (Coverage joins in 2c, Pairs and Co-movement in PT-UI-3), following `views.ts`'s rule that no link points at something unbuilt. `pt_tab` = `pairs`, `co-movement` or `coverage` (valid in `view-params.ts`) opens Screen with one neutral note: "The {name} tab is not built yet; showing Screen." The URL is not rewritten: `long`, `short`, `tl_asof` and every other key stay as they are | No guess, no dead link, no lost context |
| D-P2-3 | Tab mechanics | **Approved.** The tabs are links (`<a>` with `aria-current="page"` on the open one, the query kept), styled like `SectionNav` (≥ 24 px high, ≥ 8 px apart, 2 px underline in `--an-ink-1` plus bold). Only the open tab is mounted, so only its requests run; leaving a tab aborts its in-flight requests (an `AbortController` per request passed to `getJson`, aborted on unmount), and a response that arrives after its tab closed never sets state. A `ConditionsProvider` at page level makes the one `/conditions` request that the bar and the Conditions tab share (UI-47) | URL state as every other view key; no request for a closed tab |
| D-P2-4 | One control or two for `tl_asof` (`U` 4.1 says one) | **Approved with condition.** The shell gets the control (UTC date-time input, Set, Live) and the banner; the Timeline's own form and banner are removed. `TimelineSection` reads `tl_asof` from `useSearchParams()` on every render through `readAsof`, and its URL writer leaves `tl_asof` as it is. **Banner parity (condition):** the shell banner keeps every Slice 2 guarantee (TT-26, D2-7): it prints `T` 4.5's sentence exactly ("As known on 2026-12-05 00:00 UTC. Events and values first seen later are hidden.") and appends " The share uses today's coin list." whenever `share-above-average` is shown on the page, on the Timeline (as L1 or in the strip) or in the Conditions tab; a view reports that through a hook of the shell (`useAsofShareShown(active)`), so the text equals Slice 2's banner character for character. Slice 2's vitest and E2E move to the shell control's selectors with the same assertions. `T`'s control deck (its layout line "As known on [ live ▾ ]" and the deck list in 4.5's section) is Timetable Slice 3's: its PLAN shows the shell's value there or links to the shell control, and adds no second writer | One control writes one key; two writers would race. `U` 4.1 wins for the section's UI |
| D-P2-5 | Where a live-only view says "as known on does not apply" | **Approved.** A visible line "live values; 'as known on' does not apply here" (`data-testid="pt-asof-na"`) in the head of each live-only block, next to its `ChartStatus`, shown only while `tl_asof` is set; the shell's live figures carry it too (the context bar and the headline count line), never in a popover. `ChartStatus` (site component) is not changed: its `reason` sits in a popover, which would hide the note | Seen without a click; site component untouched |
| D-P2-6 | Which views apply `tl_asof` in 2a | **Approved.** The Timeline (Slice 2) and the Conditions tab series (`/timeline/context` takes `asof`). Live-only, with the D-P2-5 note: the context bar, the Screen chart, the coin table, the co-movement chart, the market measures, the Headlines tab, the count line, and on the Pair page the pair view and the leg evidence (`/pair` and `/evidence` gain `asof` in PT-UI-4, which must list "Pair page applies `tl_asof`" as an exit criterion; see "Handoffs") | Only what the API serves |
| D-P2-7 | The count line's number (`U` 4.1: "headlines stored in the last 24 hours, per the lanes' own runs") | **Modified by the owner's review.** Python computes the count; the web prints it. `/section` (the request the shell already makes on every page, after the view's first request settles) gains `headlines_24h: HeadlineCount` = `{stored: Sourced[int], window_start, window_end, lanes_collected, lanes_approved}`. `stored.value` = the stored items (every lane, round-ups included) whose `first_seen_at` lies in `(now − 24 h, now]`, read through a new `headline_store.count_first_seen(since, until)` that opens only the month files the window touches (`items-YYYY-MM.json` is keyed by `first_seen_at` month). A lane is approved when one of its `headlines.LANE_SOURCES` rows is not `not-approved`; it is collected when one of those sources has an `ok` run (`headline_store.runs`) with `at` in the window. `stored.state`: `ok` with the value when at least one approved lane is collected; `source-unavailable` with value `null` and `unavailable_since` = the newest `ok` run before the window when none is; the closed never-collected code (`not-collected-yet`; R7 confirms the name) with value `null` when no source ever had an `ok` run. The line reads "Headlines: 14 stored in the last 24 h ›", adds "(3 of 5 lanes collected)" when `lanes_collected < lanes_approved`, reads "Headlines: none stored in the last 24 h ›" only for a served `ok` 0, and reads the named state otherwise ("Headlines: unavailable since 2026-12-14 09:00 UTC ›", "Headlines: not collected yet ›"), never 0 for a failure. If `/section` itself fails, the line shows the plain link "Headlines ›" and the section status carries the failure note. Links: on `/pair-trading` and the Timeline to the Headlines tab (`links.ts` `tabHref`), on the Pair page to the leg evidence's "Tagged headlines" blocks in the page (D-P2-8) until PT-UI-4 builds the evidence Headlines tab. The count is live: while `tl_asof` is set the line carries the D-P2-5 note. No `/headlines` request outside the Headlines tab. Contract (review B-2, 15-12-26): the count is a summary over lanes; `stored.prov` names the newest collected run, and the AC-20 test reads `$.headlines_24h` as a summary (`SUMMARY`, and `CONFORM` for every `headlines.HEADLINE_SOURCES` id), because one lane's failure shows in `lanes_collected` and in that lane's status row, never as 0 | D-2: Python computes every number; no full `/headlines` payload on pages that do not show it (D-P2-3); a failure is named, never 0 |
| D-P2-8 | `LegEvidencePanel.tsx` (one owner per PR, `U` 12) | **Approved.** 2a owns it for two small edits only: an `id` equal to the `data-testid` on each `Block`, so `#pt-leg-evidence-long-headlines` can be linked; and its error line moved to `BlockFailed` (PT-UI-1 follow-up, closes UI-55 there). Nothing else: Timetable Slice 5 replaces its strip with `PairTimetable.tsx` | A link target and a known gap, both small; no throwaway work |
| D-P2-9 | How the Conditions tab draws the timetable series (`U` 7.4 "in the timetable's own language") | **Approved with condition.** New `conditions/MarketSeriesPanel.tsx`: the two channels over the 365 days ending at `tl_asof` or now, from 1d quarter tiles through Slice 2's own tile path (`context-tiles.ts` `contextTiles` and `mergeTiles`, `useTileLoader`, `getTimelineContext`; no legs), so the requests are the Timeline's tile requests and share its server bar-read cache (`BARS`; the server's tile cache is keyed by the channel set, so a tile is reused across views only for the same set); one SVG line each with the served unit, window label and reference value, gaps hatched (`HatchDefs` 4 px) with their served phrase, a `ReadoutStrip` with `useCrosshair` printing the bar-close date in UTC and the value as the Timeline formats it (`fmtValue`); a `ChartStatus` from the response's `chart_health` and `sources`; the share line always shows its served legend note ("today's coin list", T2-15) in both live and `asof` modes, and under `asof` the panel reports the share to the shell banner (D-P2-4). The web computes nothing | Same endpoint and formatter as the Timeline, so UI-17 holds by construction and is tested |
| D-P2-10 | Lane length (UI-58) | **Approved with condition.** `HeadlineList` shows the first 20 served items of its lane with the served total, "Showing 20 of 134 · Show 20 more" (adds 20 each click, the line updates, `aria-controls` on the list, focus stays on the button and moves to the first new item only if the button disappears); a lane with 0 items keeps its named empty or retention state (today's phrases); `HeadlinesPanel` is otherwise unchanged | `U` 7.9; no request change |
| D-P2-11 | E2E placement | **Approved.** In the existing spec files only (`pair-trading-section.spec.ts`, `pair-trading-headlines.spec.ts`, `pair-trading-screen.spec.ts`, `pair-trading-pair.spec.ts`, `pair-trading-timetable-context.spec.ts`); `playwright.config.ts` untouched; the new tests sit in named `describe` blocks ("PT-UI-2a tabs", "PT-UI-2a as known on", "PT-UI-2a headlines", "PT-UI-2a layout budgets") so a targeted run stays light | As PT-UI-1 D-P1-6 |

## Blast radius

**New (web):**
- `web/components/pair-trading/conditions/ConditionsProvider.tsx`: one `/conditions` request at the page's `tf` (from the selection), the `useLoad` state (data, error, failedAt, retry) in context.
- `web/components/pair-trading/conditions/MarketSeriesPanel.tsx` (D-P2-9).
- `web/components/pair-trading/ScreenTabs.tsx` (tab row, D-P2-2, D-P2-3) and the page body that mounts the open tab.
- `web/components/pair-trading/headlines/HeadlineCountLine.tsx` (D-P2-7; reads the `/section` response through the shell, makes no request of its own).
- `web/components/pair-trading/shared/AsofControl.tsx` (control and banner, D-P2-4) and `shared/AsofNotApplied.tsx` (D-P2-5).
- Tests next to each (vitest).

**Changed (api, D-P2-7 only):**
- `api/data/pair_trading/headline_store.py`: `count_first_seen(since, until) -> int` over the month files the window touches.
- `api/analytics/pair_trading/headlines.py`: `stored_count(now) -> HeadlineCount` (window, lanes approved and collected, state and value per D-P2-7).
- `api/models/pair_trading/universe.py`: `HeadlineCount`; `SectionResponse.headlines_24h`.
- `api/analytics/pair_trading/universe.py`: `build_section` fills it.
- Tests: `api/tests/pair_trading/` (a new `test_section_headline_count.py`: window edges at 23 h 59 min and 24 h 01 min, a month boundary inside the window, round-ups counted, partial lanes, all lanes failed → `source-unavailable` with `null`, never collected, a not-approved source ignored); the `/section` router test; the no-verdict gate lists if they cover `SectionResponse` field names.

**Changed (web):**
- `web/app/pair-trading/page.tsx`: `ConditionsProvider` > `MarketContextBar` > `ScreenTabs` > open tab (Screen: today's provider stack; Conditions: `ConditionsStrip withMarket` + `MarketSeriesPanel`; Headlines: `HeadlinesPanel` with the legs).
- `web/app/pair-trading/layout.tsx`: `HeadlinesLane` removed; `HeadlineCountLine` and `AsofControl` (with the banner) in the shell rows; shell rows stay one line each. Review B-1 (15-12-26): the 4.1 rows are title with view tabs and pill; the FreshnessStrip (its own line; in Quant Mode its bar joins the title line); legs with "As known on"; section status with the count line.
- `web/app/pair-trading/pair-trading.css`: tab row, count line, control, banner, note, plot-stage ground (Dusk `--an-bg` under `data-board-surface="comparison"`), Quant Mode rules for the new rows.
- `web/components/pair-trading/conditions/ConditionsStrip.tsx`: reads `ConditionsProvider` when present, else fetches as today (the Pair page); D-P2-5 note.
- `web/components/pair-trading/shared/MarketContextBar.tsx`: only if mounting needs a prop (loading, failed and live-only states); its PT-UI-1 tests stay green.
- `web/components/pair-trading/headlines/HeadlinesLane.tsx` (`HeadlinesLane` wrapper removed or kept unused; `HeadlinesPanel` gains the D-P2-5 note), `HeadlineList.tsx` (D-P2-10).
- `web/components/pair-trading/evidence/LegEvidencePanel.tsx` (D-P2-8 only).
- `web/components/pair-trading/screen/ScreenChart.tsx`, `co-movement/CoMoveView.tsx`, `pair/PairCharts.tsx`: `data-board-surface="comparison"` and the stage class on the host (UI-62); D-P2-5 notes in the Screen and co-movement heads.
- `web/components/pair-trading/pair/PairView.tsx`: D-P2-5 note only.
- `web/components/pair-trading/timeline/TimelineSection.tsx` (D-P2-4: `tl_asof` from the URL, writer leaves it, banner removed, share note kept) and `timeline/TimelineContextControls.tsx` (the "As known on" form removed); their tests.
- `web/lib/pair-trading/links.ts`: `tabHref(tab, state)` and `evidenceHeadlinesHref(state)`; round-trip tests.
- `web/lib/types/pair-trading/universe.ts`: `HeadlineCount`, `SectionResponse.headlines_24h`.
- `web/components/pair-trading/status/SectionStatus.tsx`: shares its `/section` response with the count line (one request).
- E2E: the five spec files of D-P2-11.
- Review follow-up (15-12-26, planner): `web/components/pair-trading/shared/QuantModeToggle.tsx` and its `shell.test.tsx` case (outside Quant Mode the strip's zone and help lines fold behind the same count button); `api/tests/pair_trading/test_section_source_failure.py` (B-2: the count is a summary over lanes, `SUMMARY` and `CONFORM` rows); builder deviation D-3: the four `web/lib/api/pair-trading/{screen,co-movement,conditions,headlines}.ts` clients and `ScreenProvider.tsx`, `CoMoveProvider.tsx` take an optional `AbortSignal` (P2a-11).

**Untouched (P2a-1):** every `api/**` file not listed under "Changed (api)"; `web/lib/pair-trading/selection.ts`, `view-params.ts` (the parser is complete; a change needs a stop and report); `web/app/globals.css`, `web/app/layout.tsx`, `web/components/shell/AppNav.tsx`, `web/components/screener/FreshnessStrip.tsx`, `web/components/chart/ChartStatus.tsx`; `web/playwright.config.ts`, `web/e2e/route-inventory.ts`; `web/islands/**`, `web/vite.islands.config.mjs`, `web/lib/island-loader.ts`; every other file under `web/components/pair-trading/timeline/`, `web/lib/api/pair-trading/timeline.ts`, every `web/lib/types/pair-trading/*` file except `universe.ts`; `web/package.json`, `web/pnpm-lock.yaml`; the specs.

## Step 0 - RESEARCH checks (in-branch, before Step 1; record each in the report)

| ID | Check | Pass | If it fails |
|---|---|---|---|
| R1 | Baseline on the branch base: `tsc`, vitest total, full E2E pass/fail list. Known failures on `main` 1c6bb9f in the cloud (14-12-26): `pair-trading-headlines.spec.ts:68`, `pair-trading-pair.spec.ts:140`, `:218`, `pair-trading-section.spec.ts:119`, `pair-trading-supply.spec.ts:44`, `:82` | recorded | the exit gate compares against it |
| R2 | `TimelineSection` reads its settings once at mount and writes `tl_asof` from its own state (`useState(() => readSettings(params))`, `writeUrl` → `writeAsof`) | confirmed | if it already follows the URL, Step 5 only removes the form and banner |
| R3 | A `router.replace` from the shell updates `useSearchParams()` inside `TimelineSection` without a remount (Next 15 app router) | a vitest or E2E probe shows the new `asof` reaching the Timeline's next context request | stop and report: D-P2-4 needs another channel |
| R4 | On the E2E seed at 1440 × 900, Paper: page height of `/pair-trading`, `/pair-trading/pair?long=PEPE&short=SHIB`, `/pair-trading/timeline` today, and the top of `pt-chart-host` on `/pair-trading`, normal and Quant Mode | recorded | the targets of UI-58 and UI-59 stay; the numbers show the gap Step 9 must close |
| R5 | `/timeline/context?channels=btc-vs-average,share-above-average&tf=1d&tile=<quarter>` with no legs: status 200 on the E2E seed and the time for the four or five quarters of 365 days, cold and warm | 200; times recorded | stop and report if refused |
| R6 | Every `pt-headlines` reference in `web/e2e/**` and `web/**/__tests__/**`, and every place that mounts `HeadlinesLane` | list recorded | the list is Step 4's and Step 9's blast radius |
| R7 | The never-collected `ValueState` code's name (`api/models/pair_trading/common.py`); `/section` time on the E2E seed before the change; the size of the newest `items-YYYY-MM.json` on the data copy (bytes, read time) | recorded | the D-P2-7 field adds at most two month-file reads; if one read takes over 50 ms on the data copy, stop and report |

## Ordered steps (TDD: failing test first, one commit each)

| # | Step | Files | Proves |
|---|---|---|---|
| 1 | `links.ts`: `tabHref(tab, state)` (`/pair-trading?pt_tab=…` with the selection and `tl_asof` kept; `screen` writes no `pt_tab`) and `evidenceHeadlinesHref(state)` (`/pair-trading/pair?…#pt-leg-evidence-long-headlines`); round-trip tests as the existing builders | `links.ts`, test | D-P2-7 |
| 2 | `ConditionsProvider`; `ConditionsStrip` reads it when present, else fetches as today; `MarketContextBar` mounted above the tabs with skeleton, failed note (5.3) and the D-P2-5 note; its button opens the Conditions tab with every other key kept | provider, strip, bar, tests | UI-47: one `/conditions` request per load (vitest request counter), one line ≤ 32 px, values equal the response, missing values show their phrase |
| 3 | `ScreenTabs` and the page body: tabs Screen, Conditions, Headlines (D-P2-2, D-P2-3); only the open tab mounted; unbuilt-tab note | `ScreenTabs.tsx`, `page.tsx`, CSS, tests | tab mechanics; no request from a closed tab |
| 4a | API (D-P2-7): `count_first_seen`, `stored_count`, `HeadlineCount`, `SectionResponse.headlines_24h`, `build_section`; pytest first (the cases listed under "Changed (api)") | api files, tests | P2a-6 |
| 4b | Headlines: `HeadlinesPanel` in the Headlines tab (legs from the selection, as `HeadlinesLane` passed them); `HeadlinesLane` out of the layout; `HeadlineList` "Showing 20 of N · Show 20 more" (D-P2-10); `HeadlineCountLine` in the shell from the shared `/section` response (D-P2-7); `LegEvidencePanel` ids and `BlockFailed` (D-P2-8) | headlines files, `SectionStatus.tsx`, `layout.tsx`, `LegEvidencePanel.tsx`, web type, tests | UI-46 (vitest half), UI-58 (vitest half), UI-55 on the evidence panel |
| 5 | "As known on": `AsofControl` (UTC input, Set, Live; `router.replace` with every other key kept; a value that is not a UTC instant is refused with the `readAsof` note) and the banner, exactly `T` 4.5's wording plus the share sentence while a view reports the share (D-P2-4), while `tl_asof` is set; `TimelineSection` and `TimelineContextControls` per D-P2-4; `AsofNotApplied` in every live-only block of D-P2-6 | shared files, `layout.tsx`, timeline files, live-only heads, tests | UI-10 (vitest half) |
| 6 | Conditions tab: `ConditionsStrip withMarket` then `MarketSeriesPanel` (D-P2-9), which honours `tl_asof` | `MarketSeriesPanel.tsx`, `page.tsx`, tests | UI-17: the panel's readout at a sampled bar close equals the served value of `/timeline/context` for that close, through the same `fmtValue` as the Timeline; the request has no legs and `tf=1d` |
| 7 | Plot stages: `data-board-surface="comparison"` and the stage ground on `pt-chart-host`, `pt-cm-scatter-host`, the `PairCharts` hosts and the Conditions series stage | those files, CSS, test | UI-62: a DOM scan finds no plot host without the attribute |
| 8 | Load order: the section status (and with it the count line, D-P2-7) starts after the view's first request settles; no `/headlines` request outside the Headlines tab; `/collection` only on its disclosure (kept); a failed request shows one note for its block and no cell repeats it | shell files, tests | UI-56 (vitest half) |
| 9 | E2E (D-P2-11): the four moved headline checks (`pair-trading-headlines.spec.ts` on `/pair-trading?pt_tab=headlines` and the Pair page's evidence headlines; `pair-trading-screen.spec.ts:133`, `pair-trading-pair.spec.ts:185`, `pair-trading-section.spec.ts:88` to the count line); the Timeline's "As known on" scenario (`pair-trading-timetable-context.spec.ts`) through the shell control; new in `pair-trading-section.spec.ts`: tabs, the control on every page and kept by every `links.ts` link, the banner, the live-only notes, the count line's link on each page, page heights ≤ 6,000 px on every view and tab (UI-58), the top of `pt-chart-host` ≤ 400 px and ≤ 340 px in Quant Mode at 1440 × 900 in both themes (UI-59), the Dusk ground of every plot stage (UI-62), one `/conditions` request (UI-47), a failing route's single note (UI-56) | E2E | UI-10, UI-46, UI-47, UI-56, UI-58, UI-59, UI-62 (E2E halves) |

## Acceptance criteria

`U` 13's rows are normative: UI-10, UI-17, UI-46, UI-47 (its `/pair-trading` half; the Pair page half is PT-UI-4's), UI-56, UI-58, UI-62. UI-59's Screen-tab half moved to PT-UI-2b at review (B-1, 15-12-26); its Pair page half is PT-UI-4's. Slice rows:

| ID | Criterion | Proven by |
|---|---|---|
| P2a-1 | No file of the "Untouched" list changes | `git diff --exit-code` (exit gate) |
| P2a-2 | No `HeadlinesLane` mounted at the bottom of any route; the five lanes appear only on the Headlines tab, named separately, each with its status and the refresh control | vitest; E2E |
| P2a-3 | Exactly one element writes `tl_asof` on any page (the shell control); the Timeline sends the URL's `tl_asof` on every request after a change made in the shell, without a reload | vitest; E2E |
| P2a-4 | The banner text equals `T` 4.5 ("As known on 2026-12-05 00:00 UTC. Events and values first seen later are hidden.") on every page while `tl_asof` is set, plus " The share uses today's coin list." exactly when the share is shown (Timeline L1 or strip, Conditions tab), and is absent while live | vitest; E2E |
| P2a-5 | Every live-only block of D-P2-6 shows "live values; 'as known on' does not apply here" while `tl_asof` is set, and nothing while live | vitest |
| P2a-6 | `/section` `headlines_24h` counts in Python the stored items with `first_seen_at` in `(now − 24 h, now]` (fixture items at 23 h 59 min and 24 h 01 min, one across a month boundary), names `source-unavailable` or the never-collected code with `null` instead of 0, and states `lanes_collected` of `lanes_approved`; the web prints exactly the served value and makes no `/headlines` request outside the Headlines tab | pytest; vitest (request counter) |
| P2a-7 | Each lane renders at most 20 items with "Showing 20 of N" (N served), then 20 more per click, never more than served; focus stays on the button | vitest |
| P2a-8 | The Conditions series request carries `asof` when `tl_asof` is set and draws no point after it | vitest |
| P2a-9 | No verdict word in any new copy (E2E `FORBIDDEN_WORDS`, `no_verdict.py` lists, `test_perp_label_scope.py`) | E2E; pytest `api/tests/tooling_guards` |
| P2a-10 | Every existing E2E scenario passes, or fails only as in the R1 baseline, or moved per Step 9 with the same assertions | E2E |
| P2a-11 | Leaving a tab aborts its in-flight requests; a late response from a closed tab sets no state | vitest |
| P2a-12 | Shell budget (review B-1, replaces UI-59's Screen-tab half here): at 1440 × 900 on the E2E seed, Paper and Dusk, the shell rows end by 260 px (165 in Quant Mode) on `/pair-trading`, the Pair page and the Timeline, and the `/pair-trading` tab content starts by 340 px (245) | E2E (bounding box) |

## PVL (self-check, 14-12-26)

- Every 2a item of D-P2-1 maps to a step: tabs → 3; context bar and one request → 2; Conditions tab (7.4 first bullet) → 2, 6; Headlines tab and count line (7.9, 4.1) → 4a, 4b; "As known on" (4.1, UI-10) → 5; load order (5.3) → 8; plot stages → 7; E2E → 9.
- Every criterion maps to a test: UI-10 → 5, 9; UI-17 → 6; UI-46 → 4b, 9; UI-47 → 2, 9; UI-56 → 8, 9; UI-58 → 4b, 9; UI-62 → 7, 9; P2a-1 to P2a-12 as listed.
- Every PT-UI-2 criterion of `U` 12 row 5 is placed: 2a above; 2b UI-11 to UI-16, UI-20, UI-63; 2c UI-18, UI-19, UI-51, UI-64, UI-66, UI-67 (drawer half). UI-47's and UI-59's Pair page halves and UI-67's Supply tab half stay with PT-UI-4, which lists them.
- `U` 18 kept: D-2 (no figure computed in the web, the headline count included; no verdict; no colour by value), no new dependency, one additive API field (D-P2-7), `selection.ts` and `view-params.ts` untouched, guards mounted (`freshness-coverage-guard.test.ts`), the frozen timetable's behaviour unchanged except where `U` 4.1 moves its "As known on" control into the shell (D-P2-4; Slice 2's tests move with it).
- Facts checked 14-12-26 against `main` 1c6bb9f and `origin/claude/timetable-v2-slice-2` `bed9c5a`: the files and test ids in "Overview"; `TimelineSection` settings at mount (line 194) and `history.replaceState` writer; `selection.ts` `router.replace`; `HeadlineItem.first_seen_at`; `LegEvidencePanel` blocks carry `data-testid` only; `MarketContextBar` unmounted; plot hosts without the attribute.
- Owner review applied 14-12-26 (`feedback6.md`): every decision approved, D-P2-4, D-P2-9, D-P2-10 with their conditions written in, D-P2-7 rewritten to a Python count on `/section`. The entry gate waits for PR #298.

## Exit gate

From the checkout root, once after the last edit (record command, result, UTC time and SHA in report heading 6):

```powershell
cd web; pnpm exec tsc --noEmit
# Expected: no error
pnpm test
# Expected: all passed (R1 total plus the new tests)
pnpm build:islands
# Expected: built; island bundle bytes unchanged (no island file changes)
pnpm test:e2e
# Expected: no failure beyond the R1 baseline
cd ..; $env:UV_FROZEN = "1"; uv run --project api python -m pytest api/tests/tooling_guards -q
# Expected: all passed
uv run --project api python -m pytest api/tests/pair_trading -q -k "section or headline"
# Expected: all passed
git diff --name-only origin/main -- api
# Expected: only the four api files of "Changed (api)" and api/tests/**
git diff --exit-code origin/main -- web/lib/pair-trading/selection.ts web/lib/pair-trading/view-params.ts web/app/globals.css web/app/layout.tsx web/components/shell/AppNav.tsx web/components/screener/FreshnessStrip.tsx web/components/chart/ChartStatus.tsx web/playwright.config.ts web/e2e/route-inventory.ts web/islands web/vite.islands.config.mjs web/lib/island-loader.ts web/lib/api/pair-trading/timeline.ts web/lib/types/pair-trading/timeline.ts web/lib/types/pair-trading/timeline-context.ts web/lib/types/pair-trading/headlines.ts web/lib/types/pair-trading/conditions.ts web/package.json web/pnpm-lock.yaml process/features/pair-trading/active/pair-trading-timetable-v2_10-12-26/pair-trading-timetable-v2_SPEC_10-12-26.md process/features/pair-trading/active/pair-trading-ui-upgrade_12-12-26/pair-trading-ui-upgrade_SPEC_12-12-26.md
# Expected: no output
git diff --name-only origin/main -- web/components/pair-trading/timeline
# Expected: only TimelineSection.tsx, TimelineContextControls.tsx and their __tests__ files
git diff --check origin/main
# Expected: no output
```

## Blockers that would justify BLOCKED

- R3 fails (the Timeline cannot follow a shell-written `tl_asof` without a remount).
- UI-59 or UI-58 cannot be met without editing a file of the "Untouched" list.
- A guard (`freshness-coverage-guard.test.ts`, no-verdict lists, label scope) can only pass by changing the guard.
- Any need for an API change beyond D-P2-7, or a new dependency.

## Phase loop progress

| Step | State | Evidence |
|---|---|---|
| PLAN | done 14-12-26 | this file |
| PVL | done 14-12-26 | section "PVL" |
| Owner decisions D-P2-1 to D-P2-11 | done 14-12-26: D-P2-1 by card (22:38 UTC); D-P2-2 to D-P2-11 by review `feedback6.md` (22:59 UTC), conditions applied, D-P2-7 modified | planner thread |
| Step 0 | done 14/15-12-26: R2, R3, R6, R7 recorded; R1 taken from the PLAN's cloud list; R4, R5 not measured (memory) | report headings 6, 7 |
| Steps 1 to 9 | built 15-12-26, draft PR; stopped at review on B-1 (UI-59) and B-2 (AC-20 vs D-P2-7) | report headings 2, 9 |
| Review and fixes (planner, cloud) | done 15-12-26: B-1 and B-2 decided (owner delegated, card 02:03 UTC: fixes in the cloud); shell rows, strip fold, contract test, serial-order fix | report heading 12 |
| EVL | full E2E in the cloud on the fix head | report heading 12 |
| Owner preview | not started | |
| Merge and live check | not started | |

## Verification evidence

| Step | Command | Result | Commit |
|---|---|---|---|
| 4a | `pytest test_section_headline_count.py` | 7 passed | `5dbc7d44` |
| 1-8 | `pnpm exec tsc --noEmit`; `pnpm test` | no error; 129 files, 1,278 passed | `064051e3` |
| exit | `pytest api/tests/tooling_guards` | 202 passed | `5dbc7d44` |
| exit | `pytest api/tests/pair_trading -k "section or headline"` | 440 passed, 3 failed (router field set fixed; B-2 x2) | `26fe4daa` |
| exit | `pnpm build:islands` | built; no island file changed | `26fe4daa` |
| 9 | E2E D-P2-11 files; then `pair-trading-section.spec.ts -g "PT-UI-2a"` | 56 passed / 3 failed (2 R1 baseline, 1 fixed); 8 passed / 1 failed (UI-59, B-1) | `064051e3`; report commit |
| exit | `git diff` gates (api list, P2a-1 list, timeline list, `--check`) | as expected, no output | `26fe4daa` |

## Handoffs to later slices

- PT-UI-2b takes UI-59's Screen-tab half (review B-1, 15-12-26): with 2a's shell the Screen tab starts at 330 px (233 in Quant Mode) on the E2E seed, so the Screen view's own rows above the chart get about 70 px (100 in Quant Mode). Today they take 416 px: narratives, three info lines, the sub-tabs, the interval, anchor and mode controls, and two count lines. 2b's table rebuild folds them into one deck line beside the sub-tabs and moves the info and count lines below the chart.
- PT-UI-4 exit criteria must include "the Pair page applies `tl_asof`" (`/pair` and `/evidence` with `asof`), so D-P2-6's interim note does not stay.
- Timetable Slice 3's control deck shows the shell's `tl_asof` or links to the shell control; it adds no second writer (D-P2-4).
- Timetable Slice 5 replaces the strip in `LegEvidencePanel.tsx`; the anchors of D-P2-8 move to PT-UI-4's evidence Headlines tab.

## Resume and execution handoff

The builder works from `F/PT-UI-2a_REF_14-12-26.md` on branch `claude/pt-ui-2a-tabs`, which holds this plan and the briefing on top of `main` after PR #298. PT-UI-2b's PLAN is written after 2a merges, against the code 2a leaves.
