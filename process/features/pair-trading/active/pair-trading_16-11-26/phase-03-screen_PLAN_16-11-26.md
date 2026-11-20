---
name: plan:pair-trading-phase-03-screen
description: "Pair Trading - Phase 03: Screen view - anchored percent-return chart and list in US dollars and relative to BTC, late start, gaps, counts; co-movement with BTC tab, columns and drawer block (owner 2026-11-20)"
date: 16-11-26
metadata:
  node_type: memory
  type: plan
  feature: pair-trading
  phase: phase-03
---

# Phase 03 - Screen (Anchored Percent-Return Chart)

**Program:** pair-trading
**Umbrella plan:** process/features/pair-trading/active/pair-trading_16-11-26/pair-trading-umbrella_PLAN_16-11-26.md
**Date**: 16-11-26
**Complexity**: COMPLEX (one phase of a 9-phase program)
**Status**: ⏳ PLANNED
**Phase status:** ⏳ PLANNED
**Report destination:** process/features/pair-trading/active/pair-trading_16-11-26/phase-03-screen_REPORT_16-11-26.md (flat in the program task folder)
**SPEC (frozen):** process/general-plans/active/pair-trading_16-11-26/pair-trading_SPEC_16-11-26.md
**Contracts:** pair-trading-contracts_REF_16-11-26.md (sections 7, 8.3, 8.4, 8.6, 10, 13, 14, 17). **Ownership:** phase-blast-radius-registry.md (Phase 03 rows)

**TL;DR:** After this phase `/pair-trading` is the Screen view: beside the coin list from Phase 01 there is one chart with a line per coin showing percent return since a starting point you choose (today, this week, this month, N bars back, or your own date and time), in US dollars or relative to BTC, on the timeframe you choose. A coin that listed after the starting point starts at 0% at its own first bar and is kept apart; a coin whose bars simply do not reach back that far reads "anchor not covered" and is never dressed up as a late listing. Missing bars are breaks, never filled. Nothing is built until this plan passes validation and you say "ENTER EXECUTE MODE" for Phase 03.

**Added 20-11-26 (owner decision, CR-CM-1, REF 17):** the Screen view also gets a second chart tab "Co-movement with BTC" (one dot per coin: correlation of returns with BTC across, ratio volatility vs BTC up), co-movement columns in the coin list, and a co-movement block in the coin drawer. Default: 1h returns over 30 days; 7 and 90 days as context with BTC's own volatility beside them; a value only with at least 80% of the window's bars. Facts only: no badges, no colour by value, no direction arrows, no pair scores.

Quick links: [Purpose](#purpose) / [Entry Gate](#entry-gate) / [Checklist](#implementation-checklist) / [Acceptance Criteria](#acceptance-criteria) / [Exit Gate](#exit-gate) / [Verification Evidence](#verification-evidence) / [Handoff](#resume-and-execution-handoff)

---

## Purpose

This phase turns Phase 02's bars into the first comparison the trader asked for (US-3, SPEC outcomes 6-11). It owns AC-4 (0% at the anchor and hand-checked returns for every anchor type in both modes) and AC-5 (late start, breaks for missing bars, drawn / hidden / unavailable counts, narrative filter). It also creates `anchors.py`, the one anchor resolver that Phases 04 and 08 read, so the three places can never disagree about where "start of this week" is.

What this phase is not: no ratio, no pair figure, no activity, no conditions strip, no second view. The page keeps one view; `views.ts` gains only the label "Screen".

Co-movement with BTC (owner decision 2026-11-20, CR-CM-1, REF 17) is also this phase's. It is an owner-approved addition beyond the frozen SPEC's wording (the SPEC names pair co-movement only, outcome 16, for Phase 04); it is recorded as an owner decision in the umbrella and REF 17, not as a SPEC edit. It sits beside AC-4 and AC-5 as Screen context and is held to AC-19 (no verdict) and AC-20 (missing states). Phase 04 reads `co_movement.py` for the Pair view's leg context. Evidence behind the design: `research-btc-correlation.md` (pre-registered; low correlation goes with larger later moves against BTC but adds nothing beyond residual volatility; no direction survives costs) and `research-btc-correlation-display.md` (Option A, mockup `corr_display_mockup.svg`), both 19-20 Nov 2026, session artifacts of the owner's research.

## Overview

Context loaded for this plan: the umbrella, the contracts REF, the registry, the Phase 01 plan and the frozen SPEC (outcomes 6-11, AC-4, AC-5, AC-19, AC-20, C-3, C-7, C-8, C-10). To load at RESEARCH: the process context files listed in the handoff and the Phase 01 and Phase 02 reports.

Inputs from earlier phases (re-read at RESEARCH):

| Need | Where |
|---|---|
| US-dollar bars with `conversion_gaps`, `gaps`, `first_bar`, `prov` | `api/data/pair_trading/bar_store.py :: read_usd_bars`, `read_bars`, `primary_series` (Phase 02) |
| Listing start and its basis | `api/data/pair_trading/identity.py :: verified_market`, `listing_start` (Phase 01) |
| Universe, narrative memberships | `api/data/pair_trading/universe.py :: load` (Phase 01) |
| `anchor`, `tf`, `mode`, `narr` parsing | `web/lib/pair-trading/selection.ts` (Phase 01, frozen) |
| Envelope, `Coverage`, `BarInterval` | `api/models/pair_trading/common.py` (Phase 01, frozen) |
| Existing island mount pattern | `web/islands/entry.js` (EXISTING; this phase adds one export) |

### Frozen formulas used (REF 8.4; not restated differently anywhere)

- Anchor grid: `day` = 00:00 UTC today; `week` = Monday 00:00 UTC; `month` = first day 00:00 UTC; `bars:N` = open of the N-th most recent completed bar on the clock grid; a custom instant is rounded up to the grid.
- `P0` = `open_usd` of the bar whose `ts_open` equals the anchor. The point at the anchor is 0. Later points sit at each bar's close time: `r_t = close_usd_t / P0 - 1`.
- `mode=btc`: `r_rel_t = (1 + r_coin_t) / (1 + r_btc_t) - 1` on bars present in both series. Native prices may replace converted ones only when the coin's series and the BTC series have the same native quote.
- Late start: confirmed `listing_start` (basis not `unknown`) later than the anchor and first collected bar no later than one day after that date. Otherwise, with no bar at the anchor: `anchor-not-covered`.

### Technical defaults set by this plan (confirmed at INNOVATE)

| Item | Default | Reason |
|---|---|---|
| Points per line | A request whose anchor-to-now span exceeds `MAX_POINTS` bars at the chosen `tf` is refused with 422 and a plain message naming the limit | The server never thins or averages a line (that would be a second calculation); the limit is measured at RESEARCH against payload size for the full eligible count |
| Per-coin show / hide | View state in the page, not a URL parameter; `narr` stays the shared filter | `selection.ts` is frozen and has no hidden-coin parameter |
| Listing on the anchor's own date | Exactly REF 8.4 "provably later": with `listing_start.at`, late start when `at > anchor`; date only, late start when the listing date is after the anchor's UTC date, or equals it and the anchor is exactly 00:00 UTC of that date; date only on the anchor's date with a mid-day anchor is `anchor-not-covered` | Rule stated by the contract owner (CR-PT-03-1, answered 16-11-26) |
| BTC reference missing | In `mode=btc` every coin reads `unavailable-input` naming the BTC series | A derived measure lacks an input (REF 4) |

### Execution strategy (vc-agent-strategy-compare, Simple Mode, recorded 16-11-26)

| Signal | Present | Evidence |
|---|---|---|
| S1 multi-package (3+) | No | `api/` and `web/` only |
| S2 schema/API surface | Yes | new public endpoint `/screen` |
| S3 3+ viable directions | No | formulas and states are frozen in REF 8.4 |
| S4 phase program | Yes | 9 phases |
| S5 depth requested | No | |
| S6 high-risk class | Yes | public API |
| S7 5+ files | Yes | about 25 new files, 7 files by transfer |

Score 4/7 (HIGH).

| Strategy | Agent count | Verdict |
|---|---|---|
| Sequential | 7 (one per loop step) | **Chosen.** A strict chain (anchors -> analytics -> model and router -> seed -> web -> E2E) on one page file held by transfer. |
| Parallel subagents | 1 + 2 (api, web) + 1 merge = 4 for EXECUTE | Rejected: the web half needs the final response model and the seeded states; both halves meet in the seeder and the E2E spec. |
| Workflow | P7 x A1 x I1 = 7 | Rejected: no workflow runner in this harness. |
| Agent team | M3 x R1 = 3 | Right by score, but team tooling is unavailable here and no subagent is allowed without the owner. |

Recommended: sequential, one agent per loop step, opus only for EXECUTE, sonnet elsewhere; EVL by an independent tester. Cost guard not triggered. The owner confirms this before EXECUTE.

---

## Phase Completion Rules

A phase is NOT complete until:

1. **Integration Test** - Works with other system pieces
2. **Manual Test** - User can perform the action
3. **Data Verification** - Database/state changes confirmed
4. **Error Handling** - Failure cases handled gracefully
5. **User Confirmation** - User says "it works"

Status meanings:
- ⏳ PLANNED - Not started
- 🔨 CODE DONE - Written but not E2E tested
- 🧪 TESTING - Currently being tested
- ✅ VERIFIED - Tested AND confirmed working (user confirmed)
- 🚧 BLOCKED - Has issues

After each phase, document:
- [ ] What was tested manually
- [ ] Data verified in the store (show command + result)
- [ ] Errors encountered and fixed
- [ ] User confirmation received

---

## Entry Gate

- Phases 01 and 02 are ✅ VERIFIED: real bars and real conversion bars are being collected on the owner's PC, and the BTC reference series exists in the store.
- This plan's `## Validate Contract` is written by vc-validate-agent (PVL). Today it is a placeholder, so EXECUTE is blocked. The PVL must cover the co-movement steps added 20-11-26 (CR-CM-1, Step CM).
- The owner said "ENTER EXECUTE MODE" for Phase 03.
- No owner decision and no new source approval is needed: this phase calls no provider.
- A work branch from the agreed base with a saved test baseline for that commit.
- Shared files received by transfer from the phase that last held them (registry transfer order).

---

## Blast Radius

Exact list: `phase-blast-radius-registry.md`, section "Phase 03". Summary:

- New: `api/analytics/pair_trading/anchors.py`, `screen.py`, `co_movement.py`; `api/models/pair_trading/screen.py`; `api/routers/pair_trading/screen.py`; `api/scripts/pair_trading_seed/screen.py`; `api/tests/pair_trading/test_anchors.py`, `test_screen*.py`, `test_co_movement*.py`, `test_seed_screen.py`; `web/components/pair-trading/screen/**`, `web/components/pair-trading/co-movement/**`; `web/islands/pair-trading-screen.svelte`, `pair-trading-co-movement.svelte`; `web/lib/pair-trading/screen-lines.ts`, `co-movement.ts`; `web/lib/api/pair-trading/screen.ts`, `co-movement.ts`; `web/lib/types/pair-trading/screen.ts`, `co-movement.ts`; vitest files for these.
- By transfer, own lines only: `api/routers/pair_trading/__init__.py` (one import, one include), `api/scripts/seed_e2e_pair_trading.py` (one call), `api/tests/pair_trading/no_verdict.py` and `test_no_verdict_contract.py` (own models and requests), `web/app/pair-trading/page.tsx` (chart, chart tab switch and controls beside the list), `web/lib/pair-trading/views.ts` and `web/components/pair-trading/SectionNav.tsx` (label "Screen"; still one view, so still no sub-navigation link), `web/islands/entry.js` (two mount exports), `web/e2e/pair-trading-screen.spec.ts`, `web/components/pair-trading/coins/CoinTable.tsx` (co-movement columns; 03 holds it before 08), `web/components/pair-trading/coin/CoinDetail.tsx` (one co-movement block mount; 03 holds it before 06 Stage 2), `web/lib/pair-trading/selection.ts` and `__tests__/selection.test.ts` (`chart` and `cm` lines only, CR-CM-1).
- Risk tier: RT3 plus Playwright (public API, shared page file, island build). No provider call, no runtime or deploy change, no new dependency.
- Not touched: the registry's forbidden list, in particular `web/islands/simple-lines.svelte`, `web/components/screener/**`, `api/analytics/screener_board.py`, `/pairs`; and the frozen `common.py`, `bar_store.py`; `selection.ts` only for the `chart` and `cm` lines.

---

## Implementation Checklist

Each step ends with its own test gate; fix inside the step before moving on. Names are from the contracts REF; do not rename. Every figure is computed in Python; the web app formats only. Every API test module has a module-level autouse fixture depending on `isolated_cache`.

### Step 0 - Pre-phase research (RESEARCH loop step; present findings and STOP)

- [ ] 0.1 Re-read the Phase 01 and Phase 02 reports and the inputs table; confirm `read_usd_bars`, `UsdBarSeries`, `primary_series`, `listing_start` and the selection parameters match the REF; record drift.
- [ ] 0.2 Read `web/islands/entry.js` and one existing island to learn the mount and build pattern (`pnpm build:islands`), the chart library already in `web/package.json`, and how it draws a broken line and a time axis. No new dependency; if the existing library cannot break a line at a null, stop and ask.
- [ ] 0.3 Measure the `/screen` payload for the current eligible count at each `tf` and anchor; propose `MAX_POINTS`.
- [ ] 0.4 Confirm the `btc-reference` row in the `references` block of `identity.json` is owner-reviewed and has bars (REF 5 rule 8, REF 8.3), and whether BTC is in the eligible list on the current snapshot.
- [ ] 0.5 Confirm `listing_start.at` is present in the identity reader (REF 5 schema) and which real markets carry a time and which only a date.
- [ ] 0.6 Check planned field, enum and copy names against the three existing guard tests and REF 13 (in particular: no position, label or sort-order field; the words leader, laggard and outperform appear nowhere).
- [ ] 0.7 Record the test baseline. Present findings to the owner. PAUSE.

### Step A - Anchor resolution (shared with Phases 04 and 08)

- [ ] A1. `api/analytics/pair_trading/anchors.py`: `resolve_anchor(anchor: str, tf: BarInterval, now) -> AnchorResolved` (`instant`, `kind`, `requested`, `rounded: bool`), pure, clock injected. `bars:N` is on the clock grid of `tf`, not per coin; `N` is bounded and a bad value is rejected.
- [ ] A2. `baseline(series: UsdBarSeries, anchor, market) -> Baseline`: `ok` with `P0` = `open_usd` at the anchor bar; `own_start` with the coin's first bar and its listing date; `anchor-not-covered` with the first collected bar time; `conversion-unavailable` when the native bar exists at the anchor and its conversion bar does not.
- [ ] A3. Tests `test_anchors.py`, with `now` = Wednesday 2026-11-18 12:30 UTC and `tf` = 1h: `day` -> 2026-11-18T00:00Z; `week` -> 2026-11-16T00:00Z (a Monday); `month` -> 2026-11-01T00:00Z; `bars:6` -> 2026-11-18T06:00Z (newest completed bar opens 11:00); custom `2026-11-17T09:20:00Z` -> 10:00Z with `rounded` true; a custom instant already on the grid is unchanged; the same inputs at `tf` = 4h and 1d land on those grids; `week` on a Monday at 00:00 resolves to that instant; a future instant, `bars:0`, a malformed string and an unknown `tf` are rejected.
- [ ] A4. Late start versus anchor not covered, one case each in `test_anchors.py`:

| Case | Listing start | First collected bar | Anchor | Result |
|---|---|---|---|---|
| late listing | 2026-11-17, basis `venue-onboard-field` | 2026-11-17T08:00Z | week (16 Nov) | `own_start`, date 2026-11-17 |
| listing unknown | basis `unknown` | 2026-11-17T08:00Z | week | `anchor-not-covered`, first bar shown |
| listed before the anchor, store began later | 2026-10-01 | 2026-11-17T08:00Z | week | `anchor-not-covered` |
| listed after the anchor, bars began more than one day after listing | 2026-11-17 | 2026-11-19T00:00Z (with `now` moved) | week | `anchor-not-covered` |
| same date, `day` anchor (REF boundary 2) | 2026-11-18, date only | 2026-11-18T08:00Z | day (18 Nov 00:00) | `own_start`, date 2026-11-18 |
| same date, mid-day custom anchor, no `at` (REF boundary 3) | 2026-11-17, date only | 2026-11-17T12:00Z | custom 2026-11-17T10:00Z | `anchor-not-covered` (cannot be proven) |
| same date, mid-day custom anchor, `at` after the anchor (REF boundary 4) | 2026-11-17, `at` 2026-11-17T11:30Z | 2026-11-17T12:00Z | custom 2026-11-17T10:00Z | `own_start` |
| `at` before the anchor | 2026-11-17, `at` 2026-11-17T09:00Z | 2026-11-17T12:00Z | custom 2026-11-17T10:00Z | `anchor-not-covered` |
| conversion bar missing at the anchor | bars from before the anchor | native bar present, conversion bar absent | custom | `conversion-unavailable` |

  Rows "late listing" (REF boundary 1: date after the anchor date), "listed before the anchor" (REF boundary 5) and the three same-date rows are the five boundary cases of REF 8.4; all five are also written by `pair_trading_seed/screen.py` and required by its `check()` (Step E1). In every late-start case the second condition still applies: the first collected bar opens no later than one day after the listing.

- [ ] A5. Run `uv run --project api pytest api/tests/pair_trading/test_anchors.py -q` - green.

### Step B - Screen analytics

- [ ] B1. `api/analytics/pair_trading/screen.py :: build_screen(anchor, tf, mode, narr, now) -> ScreenResult`: for every universe coin take `primary_series`, read `read_usd_bars` from the anchor to the newest completed bar, resolve the baseline, and produce one value per shared time (`times[0]` is the anchor instant with value 0; `times[i]` is the close time of grid bar `i`). A missing bar or a missing conversion bar is `null` at that time. Nothing is filled, carried, interpolated or set to zero.
- [ ] B2. `mode=btc`: relative return on bars present in both the coin and the BTC reference series; a BTC gap is a gap in every line. The same-quote shortcut is used only when both native quotes are equal; otherwise both are converted.
- [ ] B3. States per coin: `ok`; `own_start` flag with date (values are `null` before the coin's first bar, 0 at its first bar's open); `anchor-not-covered`; `conversion-unavailable`; `identity-unverified`; `no-market-data-source`; `not-collected-yet`; `source-unavailable` with the last good values and `unavailable_since`; `stale`; `unavailable-input` (BTC mode without the BTC series). A coin that is not drawn counts as unavailable with its reason.
- [ ] B4. `list[]`: same-period coins with their latest `change` as `Sourced[float]` and the time of that value. `own_start_list[]`: late-start coins with `change`, `own_start_date` and the text key for "started after anchor: own start date, not the same period as the other coins". No position, order or label field; sorting is a plain column sort in the browser on the number the server sent.
- [ ] B5. `coverage: Coverage`: `shown` (drawn lines), `hidden` (excluded by `narr`), `unavailable` (states that draw nothing), `total` = universe count; `shown + hidden + unavailable == total` is asserted.
- [ ] B6. Golden-value tests `test_screen_golden.py`. Fixture (1h bars, `now` = 2026-11-18 12:30 UTC, last completed bar closes 12:00): AAA quoted in USD, BBB in USDT, CCC in USDC, BTC reference in USDT; USDT/USD and USDC/USD conversion series that differ from 1 and move. Last closes: AAA 22.00; BBB 120 with USDT close 0.999 (119.88 US dollars); CCC 45 with USDC close 1.001 (45.045); BTC 52,000 with USDT close 0.999 (51,948).

| Anchor | Coin | Anchor-bar open (native, conversion open) | `mode=usd` | `mode=btc` |
|---|---|---|---|---|
| day (18 Nov 00:00) | AAA | 20.00 (USD) | +10.000% | +5.875% |
| day | BBB | 100 (1.000) | +19.880% | +15.385% |
| day | CCC | 50 (1.000) | -9.910% | -13.288% |
| day | BTC | 50,000 (1.000) | +3.896% | - |
| week (16 Nov 00:00) | BBB | 80 (1.002) = 80.16 | +49.551% | +38.462% |
| week | BTC | 48,000 (1.002) = 48,096 | +8.009% | - |
| month (1 Nov 00:00) | BBB | 60 (0.998) = 59.88 | +100.200% | +53.846% |
| month | BTC | 40,000 (0.998) = 39,920 | +30.130% | - |
| bars:6 (18 Nov 06:00) | BBB | 110 (1.001) = 110.11 | +8.873% | +6.993% |
| bars:6 | BTC | 51,000 (1.001) = 51,051 | +1.757% | - |
| custom 17 Nov 09:20 -> 10:00 | BBB | 90 (1.000) | +33.200% | +25.641% |
| custom | BTC | 49,000 (1.000) | +6.016% | - |

  The test holds each expected value as an exact fraction worked by hand in a comment (for example BBB day: `120 x 0.999 / (100 x 1.000) - 1`), not as the output of the code under test. The percentages above are rounded for reading. For every anchor the value at the anchor is exactly 0 for every same-period coin in both modes.
- [ ] B7. Conversion checks in the same file: the unconverted BBB day figure (+20.000%) and the unconverted CCC BTC-relative figure (-13.462%) are asserted **not** to be returned; the same-quote shortcut (BBB against BTC, both USDT) equals the fully converted path to floating tolerance on this moving-rate fixture; CCC against BTC (USDC against USDT) goes through conversion on both sides.
- [ ] B8. `test_screen_states.py`: late-start coin DDD (USD quote, listing 2026-11-17, first bar open 2.00 at 08:00, last close 2.50, week anchor) reads 0 at its own first bar, +25.000% at the end, is in `own_start_list` with date 2026-11-17, is absent from `list`, and its values before 08:00 are `null`; the two other late-start rows of A4 (same date with a `day` anchor; `at` after a mid-day anchor) behave the same way with their own first bars; every row of A4 whose result is not `own_start` reads its stated state and draws nothing; a coin with a two-bar hole has exactly two `null` points with the neighbours unchanged; one missing conversion bar mid-line is one `null` in `mode=usd`; with the anchor's USDT conversion bar missing BBB is `conversion-unavailable` in `mode=usd` and still `ok` in `mode=btc` (same quote as BTC); BTC series absent gives `unavailable-input` for every coin in `mode=btc`; no value anywhere is 0 except the anchor point.
- [ ] B9. `test_screen_store_roundtrip.py`: the golden fixture is written with `bar_store.write_bars` and read back through `read_usd_bars` before the analytics run (AC-4 "written to and read back from the store").
- [ ] B10. Run the touched test files - green.

### Step C - Model, router, gate lists

- [ ] C1. `api/models/pair_trading/screen.py`: `ScreenResponse` with `anchor_resolved`, `tf`, `mode`, `times[]`, `lines[]: {coin_id, symbol, values[] (null = gap), state, reason, quote, source_id, fx_source_id, own_start: {date} | null, first_bar}`, `list[]`, `own_start_list[]`, `coverage`, `sources`, `generated_at`. Values are fractions; the model carries no price and no dollar amount.
- [ ] C2. `api/routers/pair_trading/screen.py`: `GET /api/pair-trading/screen?anchor=&tf=&mode=&narr=`; store reads only; server-side validation of every parameter (422 on a bad `anchor`, `tf`, `mode`, unknown narrative id, or a span above `MAX_POINTS`). `api/routers/pair_trading/__init__.py`: one import and one include.
- [ ] C3. `no_verdict.py` and `test_no_verdict_contract.py`: add `ScreenResponse` and seeded requests for both modes.
- [ ] C4. Tests `test_screen_router.py`: shapes; 422 cases; `narr` changes `coverage.hidden` and the drawn set; `narr=unassigned` works; the response contains no field holding a raw price or dollar amount (schema assertion); a failed bar source leaves its coins `source-unavailable` with the date while coins on other sources are unaffected; the path list under `/api/pair-trading/` is the earlier phases' paths plus `/screen`.
- [ ] C5. Run the touched test files with the three existing guard tests - green.

### Step D - Web: chart, controls, list columns

- [ ] D1. `web/lib/types/pair-trading/screen.ts`, `web/lib/api/pair-trading/screen.ts` (through the Phase 01 client).
- [ ] D2. `web/lib/pair-trading/screen-lines.ts`: pure mapping from the response to the island's props (one series per coin, `null` kept as a break, late-start series starting at their own first time, percent formatting). No arithmetic on values beyond multiplying a fraction by 100 for display.
- [ ] D3. `web/islands/pair-trading-screen.svelte` and one mount export in `web/islands/entry.js`: percent axis, time axis, a zero line, a marker at the anchor, breaks at `null`, late-start lines drawn in a distinct dash style with their start marked. Colour carries identity only (the two chosen legs are emphasised); no red or green meaning.
- [ ] D4. `web/components/pair-trading/screen/**`: anchor control (today, this week, this month, N bars back, date and time), timeframe control (`1m`, `5m`, `15m`, `1h`, `4h`, `1d`), mode control ("US dollars" / "relative to BTC"), all through `usePairSelection()`; per-coin show / hide; the counts line "drawn / hidden / unavailable of total" (server counts plus the number of lines hidden by the per-coin toggles, which is a count of view state, not a market figure); the resolved anchor time printed, with a note when a custom time was rounded; list columns for the percent return (sortable number) added to the Phase 01 coin list; a separate "Started after anchor" list with each coin's own start date and the sentence from B4; an "Unavailable" list with each coin's stated reason; per-line source and age available from the list row. The 422 span message is shown in plain words.
- [ ] D5. `web/app/pair-trading/page.tsx`: chart and controls beside the list. `views.ts` and `SectionNav.tsx`: label "Screen"; no link is added.
- [ ] D6. Vitest: `screen-lines` mapping (null kept, late start offset, no fill); render branches (same-period, late start, `anchor-not-covered`, `conversion-unavailable`, `identity-unverified`, `no-market-data-source`, source unavailable since, stale, BTC series missing, API error keeps the last data with a dated note, 422 span message); the two lists never mix; sorting changes order only; rendered-copy check against the forbidden word list; mutation-check each distinct render branch once.
- [ ] D7. Run `pnpm --filter web test` for the touched files, `pnpm --filter web exec tsc --noEmit --incremental false`, `cd web && pnpm build:islands` - green.

### Step D2 - CoinGecko attribution (owner 19-11-26; REF 16.4, terms 4.3)

- [ ] CG1. `web/components/pair-trading/CoinGeckoAttribution.tsx`: the text "Powered by CoinGecko" linked to https://www.coingecko.com (opens in a new tab, `rel="noopener noreferrer"`), neutral styling; one mount line in `web/app/pair-trading/layout.tsx` (by transfer) so the Screen view, the coin drawer and every later view carry it. The Phase 01 coin list already shows CoinGecko-sourced universe fields, so the mount does not wait for a CoinGecko row of this phase.
- [ ] CG2. Tests: `web/components/pair-trading/__tests__/CoinGeckoAttribution.test.tsx` (text, link target, one instance per page); an assertion in `pair-trading-screen.spec.ts` that the attribution text and link are visible on `/pair-trading`.

### Step CM - Co-movement with BTC (owner 2026-11-20; CR-CM-1, REF 17)

Formulas, windows, coverage rule, display and wording are REF 17; do not restate them differently.

- [ ] CM0. RESEARCH (inside Step 0): confirm the 1h, 4h and 1d `btc-reference` bars cover 90 days on the owner's PC; read the coin list's current `CoinTable.tsx` and `CoinDetail.tsx` to place the columns and the block with own lines only; check every planned field, enum and copy string against REF 13 including the co-movement word list.
- [ ] CM1. `web/lib/pair-trading/selection.ts` (CR-CM-1, own lines): `chart` (`returns` default, `co-movement`) and `cm` (`<tf>-<window>`, default `1h-30d`, `1d-7d` refused with a visible note, unknown values dropped with a note); cases added to `selection.test.ts`.
- [ ] CM2. `api/analytics/pair_trading/co_movement.py`: `co_movement_stats(r_coin, r_ref, bars_per_day) -> CoMoveStats` (pure), `paired_log_returns(series_a, series_b) -> (ra, rb, bars_used)` (log returns of `close_usd`, a return only where both bars and both conversion bars exist, pairwise deletion, never filled), `coverage_ok(bars_used, bars_expected)` (`bars_used >= ceil(0.8 * bars_expected)`), `build_co_movement(tf, window, narr, with_symbol, now) -> CoMoveResult` and `build_co_movement_grid(symbol, now)`. Ratio volatility may use native prices only when coin and BTC share a quote; correlation, beta and residual volatility always use converted returns. The OLS intercept stays internal.
- [ ] CM3. Golden values `test_co_movement_golden.py` on a six-return fixture (closes built from these log returns; expected values held as hand-worked fractions in comments, not as code output). BTC `r_b` = 0.010, -0.020, 0.030, 0.000, -0.010, 0.020; coin C `r_c` = 0.025, -0.035, 0.050, 0.010, -0.030, 0.040; coin S `r_s` = 0.005, -0.010, 0.020, -0.005, 0.000, 0.010; 1h bars (√24).

| Measure | Hand working | C | S |
|---|---|---|---|
| `S_bb`, `S_xb`, `S_xx` | sums of deviation products | 7/4000, 13/4000, 127/20000 | 7/4000, 19/20000, 7/12000 |
| correlation `r` | `S_xb / sqrt(S_xx * S_bb)` | 0.974939 | 0.940256 |
| 95% range (n = 6) | `tanh(atanh(r) -/+ 1.96/sqrt(3))` | 0.782538 .. 0.997364 | 0.543175 .. 0.993615 |
| beta | `S_xb / S_bb` | 13/7 = 1.857143 | 19/35 = 0.542857 |
| residual volatility per day | `sqrt(S_xx (1 - r^2) / 5) * sqrt(24)` | 0.038840 | 0.018016 |
| ratio volatility vs BTC per day | `std(r_x - r_b) * sqrt(24)` | 0.087636 | 0.045607 |
| BTC volatility per day | `sqrt(S_bb / 5) * sqrt(24)` | 0.091652 | 0.091652 |

  Also asserted: residual volatility equals `std(r_x) * sqrt(1 - r^2) * sqrt(24)` to float tolerance; a perfectly co-moving coin gives `r` = 1 and an opposite one -1 with the range collapsing to that value; zero variance gives `unavailable-input`, never a division error.
- [ ] CM4. `test_co_movement_coverage.py`: 1h x 30d with 576 of 720 returns gives a value, 575 of 720 (79.86%) gives `not-enough-history` with 575, 720 and the first bar; 1h x 7d 135 of 168 gives a value, 134 does not; a two-bar hole removes exactly three returns from `bars_used` and nothing is filled (the rolling line has `null` there, never 0); a coin listed inside the window has fewer returns and no borrowed values; `tf=1d&window=7d` is refused; no `btc-reference` bars gives `unavailable-input` on every row naming the BTC series; no conversion bars at all for a quote gives `conversion-unavailable`, some missing conversion bars only lower `bars_used`.
- [ ] CM5. `test_co_movement_usd.py`: a USDT coin with a moving USDT/USD rate: the correlation and beta from converted returns differ from the native ones and the converted values are returned; the same-quote ratio volatility equals the fully converted path to float tolerance; a USDC coin against the USDT BTC series is converted on both sides.
- [ ] CM6. Models in `api/models/pair_trading/screen.py`: `CorrValue`, `WindowSpan`, `CoMoveRow`, `CoMoveResponse`, `CoMoveGridResponse` (REF 17.4); no position, order, label or verdict field. Router in `api/routers/pair_trading/screen.py`: `GET /screen/co-movement?tf=&window=&narr=&with=` and `GET /screen/co-movement/grid?symbol=`; 422 and 404 as REF 17.4. Gate lists: the three models and seeded requests in `no_verdict.py` and `test_no_verdict_contract.py`, with the co-movement word list; a planted "rank", "confidence" or "decoupling" label must turn the gate red. `test_co_movement_router.py`: shapes, validation, `with=` adds `corr_with_leg`, `narr` changes `coverage`, a failed bar source marks only its coins, the path list is the earlier paths plus these two.
- [ ] CM7. Web: `web/lib/types/pair-trading/co-movement.ts`, `web/lib/api/pair-trading/co-movement.ts`, `web/lib/pair-trading/co-movement.ts` (pure: sort on server numbers with rows without a value last in both directions, brushing filter of a rectangle in data space, sparkline geometry on the shared -0.2..1.0 scale with breaks at `null`); `web/islands/pair-trading-co-movement.svelte` (scatter per REF 17.3: neutral dots, leg colours only for the chosen legs, no threshold lines, log y, brushing, `role="img"` summary) with one mount export in `entry.js`; `web/components/pair-trading/co-movement/**` (chart tab switch through `chart`, bar size and window control through `cm` showing each option's expected bar count, list columns, "Co-movement with <LEG>" column once a leg is chosen, drawer block with the 3 x 3 grid, rolling 30-day line with gaps, BTC's own 7d and 90d volatility next to the 7d and 90d values, "Past data only; not a forecast."); own lines in `CoinTable.tsx` (columns) and `CoinDetail.tsx` (one block mount); `page.tsx` tab switch.
- [ ] CM8. Vitest `co-movement.test.ts` and `co-movement*.test.tsx`: sort changes order only and keeps rows without a value last in both directions with the caption count; brushing filters the list and Clear restores it; the sparkline breaks at `null`; cells have the same class whatever the value (no colour by value); the 95% range bar spans `low..high`; each state renders its phrase with bars used and expected; the 1d x 7d cell reads "not shown"; rendered copy has no word from REF 13 or the co-movement list; mutation-check each render branch once.
- [ ] CM9. Seeder: `pair_trading_seed/screen.py` writes a 30-day 1h fixture through the real writers with an `ok` coin whose manifest values are hand-computed, a coin at 575 of 720 (`not-enough-history`), a gapped coin, a USDT coin with a moving rate, and `check()` fails naming any missing co-movement state (`test_seed_screen.py`).
- [ ] CM10. E2E in `pair-trading-screen.spec.ts`: switching to "Co-movement with BTC" updates `chart` in the URL and survives reload; changing `cm` updates the columns and the scatter; the manifest coin's correlation, 95% range and beta are shown; the `not-enough-history` coin is listed below the plot as not drawn and sits last in the sorted column; choosing a leg from a row button sets `long` or `short` in the URL, adds the "Co-movement with <LEG>" column and colours that dot; opening the drawer shows the 3 x 3 grid; no forbidden word is visible.
- [ ] CM11. Run the touched test files, `pnpm --filter web exec tsc --noEmit --incremental false`, `cd web && pnpm build:islands` - green. Owner-PC check: open the tab on the real store at `1h-30d`, record three coins' values, bars used and sources in the report.

### Step E - Seeder and E2E

- [ ] E1. `api/scripts/pair_trading_seed/screen.py` (`seed`, `check`) and one explicit call in `seed_e2e_pair_trading.py`: extends the Phase 02 seed through the real writers and runs the real `build_screen`; `check()` fails naming any missing designed state: same-period coins in USD, USDT and USDC quotes, a late-start coin, a gapped coin, an `anchor-not-covered` coin with listing unknown, a `conversion-unavailable` coin, an `identity-unverified` coin, a `no-market-data-source` coin, and hand-computed manifest values for one coin in each mode. Test `test_seed_screen.py` proves `check()` fails when a state is removed. The seeder pins `now` so week and month anchors are deterministic.
- [ ] E2. `web/e2e/pair-trading-screen.spec.ts` (added scenarios; Phase 01's stay): the chart is present; each anchor choice updates the URL and the printed anchor time; the manifest coin's listed percent equals the hand-computed value in both modes; the late-start coin is in the "Started after anchor" list with its date and sentence and not in the main list; the `anchor-not-covered` coin is in the "Unavailable" list and is not called a late listing; the gapped line has a break (asserted on the island's exposed series data); counts add up to the universe total and change with the narrative filter; reload keeps anchor, timeframe and mode; no raw price appears on the chart; the status panel shows the collection block with a source, a gap count and the conversion coverage (carried for Phase 02); still no sub-navigation link, no ratio, headline, supply or conditions element; visible text has no forbidden word.
- [ ] E3. Owner-PC check on real data: open the Screen view on the real store, each anchor type once in both modes, and record the counts and three coins' figures with their sources in the report.
- [ ] E4. Full gates once (Exit Gate).

---

## Acceptance Criteria

| ID | Criterion | Proven by |
|---|---|---|
| P03-1 (AC-4) | For each anchor type (day, week, month, bars back, custom instant) every drawn same-period coin reads 0% at the anchor | spaghetti-anchor golden-value scenario: `test_screen_golden.py`, `test_anchors.py` |
| P03-2 (AC-4) | The US-dollar return and the BTC-relative return match hand-computed values for USD, USDT and USDC quoted coins with a moving conversion rate, from values written to and read back from the store | spaghetti-anchor golden-value scenario: `test_screen_golden.py`, `test_screen_store_roundtrip.py`; E2E manifest values |
| P03-3 (AC-4) | Only percent returns are plotted; no raw price or dollar amount is in the response or on the chart | `test_screen_router.py` schema assertion; E2E |
| P03-4 (AC-5) | A coin with a confirmed listing after the anchor reads 0% at its own first bar, shows its start date and the "not the same period" marking, and sits in its own list | spaghetti-gaps-and-late-start scenario: `test_screen_states.py`, vitest, E2E |
| P03-5 (AC-5, REF 8.4) | A coin with no bar at the anchor and no confirmed later listing reads "anchor not covered" with its first collected bar, is not drawn and is never labelled a late listing | late-start-versus-anchor-not-covered scenario: `test_anchors.py` table, `test_screen_states.py`, E2E |
| P03-6 (AC-5) | Missing bars and missing conversion bars are breaks; nothing is filled, carried or shown as zero | spaghetti-gaps-and-late-start scenario: `test_screen_states.py`, vitest mapping test, E2E break assertion |
| P03-7 (AC-5) | Drawn, hidden and unavailable counts are shown, add up to the universe total, and follow the narrative filter | `test_screen_router.py`, E2E |
| P03-8 (SPEC outcome 10, C-7) | The list is a sortable number column with no position or label field and no leader / laggard / outperform wording | `test_no_verdict_contract.py`, vitest and E2E rendered-copy checks |
| P03-9 (part of AC-19) | No verdict field, value or wording in `/screen` or the Screen view | `test_no_verdict_contract.py` with this phase's lists; three existing guards |
| P03-10 (part of AC-20) | With a bar source or the conversion source failed or stale, its coins are marked with the time, the last good values stay dated, other coins are unaffected | `test_screen_router.py`, `test_screen_states.py`, vitest |
| P03-11 (REF 8.6) | No peg: the unconverted figures are proven not to be returned; the same-quote shortcut equals the converted path | `test_screen_golden.py` B7 |
| P03-12 (real data) | The Screen view shows real approved-source bars on the owner's PC | owner-PC check E3 |
| P03-13 (REF 16.4, CoinGecko terms 4.3) | "Powered by CoinGecko" with a link to coingecko.com is visible once on every section page | `CoinGeckoAttribution.test.tsx`; E2E Step CG2 |
| P03-14 (owner decision 2026-11-20, REF 17.1; context to AC-4/AC-5) | Correlation, 95% range, beta, residual volatility, ratio volatility and BTC volatility match hand-computed values; converted returns are used | `test_co_movement_golden.py`, `test_co_movement_usd.py` |
| P03-15 (REF 17.2; AC-20) | 80% coverage rule at its boundary (576/720 value, 575/720 `not-enough-history`); gaps are never filled; each missing state is named | `test_co_movement_coverage.py`; vitest states |
| P03-16 (REF 17.3, 13; AC-19) | No badge, colour by value, direction arrow, pair score or forbidden word in the co-movement payload or rendered copy; planted labels turn the gate red | `test_no_verdict_contract.py`; vitest and E2E rendered-copy checks |
| P03-17 (REF 17.3, C-7) | Sorting is on server numbers with rows without a value last; brushing filters the list; no position field | vitest `co-movement.test.ts`; `test_co_movement_router.py` schema |
| P03-18 (REF 7, 17.3) | Tab switch and `cm` persist in the URL; choosing a leg from a row adds the "with <LEG>" column | E2E CM10 |
| P03-19 (real data) | The co-movement tab shows real values on the owner's PC | owner-PC check CM11 |

---

## Exit Gate

Run once, after the last edit, from the repo root (RT3 plus Playwright):

```bash
uv run --project api pytest api/tests/pair_trading -q
# Expected: all passed

UV_FROZEN=1 uv run --project api pytest api/ -q
# Expected: no failure beyond the saved baseline

pnpm --filter web test
# Expected: no failure beyond the saved baseline

pnpm --filter web exec tsc --noEmit --incremental false
# Expected: exit 0

cd web && pnpm build:islands
# Expected: exit 0, the pair-trading-screen island built

cd web && SCREENER_REFRESH_WORKER=0 pnpm test:e2e -- pair-trading-screen pairs screener
# Expected: all pass; pairs.spec.ts and the screener spec unmodified

git diff --stat <base>..HEAD -- web/islands/simple-lines.svelte web/components/screener api/analytics/screener_board.py api/routers/pairs.py web/app/pairs api/data/pair_trading/bar_store.py api/models/pair_trading/common.py .github
# Expected: empty

git diff <base>..HEAD -- web/lib/pair-trading/selection.ts
# Expected: only the `chart` and `cm` lines (CR-CM-1)
```

- All checklist items checked; the golden table's hand workings are in the test file.
- Regression: Phase 01 and Phase 02 gates, `/pairs` E2E and the screener's own chart pass unchanged.
- Owner-PC check E3 recorded with real figures and sources.
- Independent tester re-ran the gates; the owner confirmed the Screen view on the PC (User Confirmation).
- Phase report written to the report destination above.

What green proves: AC-4 and AC-5 on seeded and real bars; the co-movement measures (owner decision 2026-11-20) on hand-computed values. What it does not prove: any pair figure; that a coin shown as "anchor not covered" could not have been a late listing (that needs a recorded listing date in the identity registry, blocker B-7); any direction of future moves (none is claimed; REF 17.5).

---

## Blockers That Would Justify BLOCKED Status

- Phase 01 or Phase 02 not VERIFIED, the validate-contract still a placeholder, or no "ENTER EXECUTE MODE" from the owner.
- No `btc-reference` series in the store, or its identity row not reviewed: `mode=btc` cannot be proven on real data.
- No approved conversion source for a quote in use: `mode=usd` reads "conversion unavailable" for those coins and AC-4 cannot be proven on real data for them.
- The existing chart library cannot draw a broken line or a late-starting line without a new dependency.
- A needed edit falls outside the Phase 03 registry rows, or would change `bar_store.py` or `common.py`, or `selection.ts` beyond the `chart` and `cm` lines.
- An existing guard test, `pairs.spec.ts` or an earlier phase's gate fails because of this phase's change.

---

## Phase Loop Progress

Orchestrator reads this before deciding which subagent to spawn next. The canonical 7-step inner loop
`R → I → P → PVL → E → EVL → UP` SKIPS SPEC (SPEC ran once in the outer program loop).

- [ ] 1. RESEARCH — research-agent: Step 0 done; Phase 01 and 02 reports read; test context loaded; plan drift checked; findings shown to the owner
- [ ] 2. INNOVATE — innovate-agent: approach confirmed against the contracts REF (`MAX_POINTS`, island drawing); Decision Summary written
- [ ] 3. PLAN-SUPPLEMENT — plan-agent: this plan updated with research gaps; Inner Loop Refresh Note if sections changed (or "n/a — research clean")
- [ ] 4. PVL — vc-validate-agent: full V1-V7; validate-contract written per `.claude/skills/vc-validate-findings/references/example-validate-output.md` (Status / Gate / Plan updates applied / Execute-agent instructions / Test gates / High-risk pack / Backlog artifacts / Known gaps / Accepted by); then STOP for the owner
- [ ] 5. EXECUTE — only after the owner's "ENTER EXECUTE MODE" for Phase 03; all checklist items done; per-step test gates green
- [ ] 6. EVL — independent tester: all gates green; regression checked; EVL HANDOFF SUMMARY written
- [ ] 7. UPDATE PROCESS — phase report written, umbrella state updated, commit done; then STOP for the owner

**Validate-contract required before execute.** If step 4 (PVL) is unchecked or `## Validate Contract`
reads "(placeholder — vc-validate-agent writes this section before EXECUTE)", the orchestrator must
spawn vc-validate-agent first. A partial contract missing Plan updates applied / Execute-agent
instructions / Test gates is treated as a placeholder. This program is supervised: a written contract
is still not permission to execute.

---

## Touchpoints

- Created: the Phase 03 rows of `phase-blast-radius-registry.md` (listed under Blast Radius above).
- Edited by transfer, own lines only: `api/routers/pair_trading/__init__.py`, `api/scripts/seed_e2e_pair_trading.py`, `api/tests/pair_trading/no_verdict.py`, `test_no_verdict_contract.py`, `web/app/pair-trading/page.tsx`, `web/lib/pair-trading/views.ts`, `web/components/pair-trading/SectionNav.tsx`, `web/islands/entry.js`, `web/e2e/pair-trading-screen.spec.ts`, `web/components/pair-trading/coins/CoinTable.tsx`, `web/components/pair-trading/coin/CoinDetail.tsx`, `web/lib/pair-trading/selection.ts` and its test (`chart`, `cm`).
- Read only: `api/data/pair_trading/bar_store.py`, `identity.py`, `universe.py`; `api/models/pair_trading/common.py`; one existing island for the pattern.

---

## Public Contracts

- New: `GET /api/pair-trading/screen`, `/screen/co-movement`, `/screen/co-movement/grid`; `anchors.resolve_anchor` and `anchors.baseline`, read by Phases 04 and 08; `co_movement.py` (`co_movement_stats`, `paired_log_returns`, `coverage_ok`), read by Phase 04; selection parameters `chart`, `cm`; the Screen view on `/pair-trading`; two island mount exports.
- Unchanged: every existing route, response and page; the screener and its own chart; `/pairs`; `common.py`, `bar_store.py`; `selection.ts` apart from `chart` and `cm`; the Phase 01 coin list and status panel behaviour.
- Compatibility rule for later phases: Phases 04 and 08 resolve anchors only through `anchors.py`; Phase 04 computes leg co-movement only through `co_movement.py`; Phase 08 adds its strip to `page.tsx` and its cell to `CoinTable.tsx` with its own lines; no later phase changes `ScreenResponse` or `CoMoveResponse` field meanings.

---

## Verification Evidence

| Gate / Scenario | Strategy | Proves SPEC criterion |
|---|---|---|
| spaghetti-anchor golden-value scenario: `test_anchors.py`, `test_screen_golden.py` (each anchor type, both modes, three quotes, moving conversion), `test_screen_store_roundtrip.py` | Fully-Automated | AC-4 |
| spaghetti-gaps-and-late-start scenario: `test_screen_states.py` (late-start own baseline +25.000% and label, gapped coin, unavailable coins), vitest branches, E2E lists and break | Fully-Automated | AC-5 |
| late-start-versus-anchor-not-covered scenario: `test_anchors.py` six-case table, E2E "Unavailable" list | Fully-Automated | AC-5 (late listing distinct from missing history, REF 8.4) |
| counts-and-narrative-filter scenario: `test_screen_router.py` coverage sums, E2E filter | Fully-Automated | AC-5 |
| no-peg check: unconverted values not returned; shortcut equals converted path | Fully-Automated | AC-4 (US-dollar figures) |
| `test_no_verdict_contract.py` with this phase's models and requests + vitest and E2E rendered-copy checks + three existing guards | Fully-Automated | part of AC-19 |
| screen source-failure-and-staleness scenario: `test_screen_router.py`, `test_screen_states.py`, vitest | Fully-Automated | part of AC-20 |
| E2E collection block assertion in the status panel | Fully-Automated | Phase 02 surface (program rule: diagnostics inside the status panel) |
| co-movement golden-value scenario: `test_co_movement_golden.py`, `test_co_movement_usd.py` | Fully-Automated | owner decision 2026-11-20 (context to AC-4 / AC-5) |
| co-movement coverage-and-gaps scenario: `test_co_movement_coverage.py` (79.86% / 80.0% boundary, gaps, states), vitest states | Fully-Automated | part of AC-20 |
| co-movement no-verdict scenario: gate lists with the co-movement word list, planted labels, vitest and E2E rendered copy | Fully-Automated | part of AC-19 |
| co-movement interaction scenario: vitest sort / brushing / missing-last, E2E tab switch, `cm`, leg set from a row | Fully-Automated | owner decision 2026-11-20 |
| Owner-PC check on the real store (each anchor type, both modes) | Hybrid | real-data requirement for VERIFIED |
| `pairs.spec.ts` and screener spec unchanged and green | Fully-Automated | AC-1 regression; SPEC Out Of Scope |

Manual test for the owner after EVL: open `/pair-trading`, choose "this week" at 1h in US dollars, read three coins' figures against the exchange's own chart for the same period, switch to "relative to BTC", pick a custom date and time, filter to one narrative, and read the drawn / hidden / unavailable counts.

---

## Test Infra Improvement Notes

(none identified yet)

---

## Resume and Execution Handoff

- Selected plan file path: `process/features/pair-trading/active/pair-trading_16-11-26/phase-03-screen_PLAN_16-11-26.md`
- Last completed step: not started (plan drafted 16-11-26)
- Validate-contract status: pending
- Supporting context files loaded: the umbrella plan; `pair-trading-contracts_REF_16-11-26.md`; `phase-blast-radius-registry.md`; the Phase 01 plan; the frozen SPEC. To load at RESEARCH: `process/context/all-context.md`, `architecture.md`, `operating-instructions.md`, `north-star.md`, `decisions.md`, `tests/all-tests.md`, the Phase 01 and Phase 02 reports
- Execute anchor: `process/features/pair-trading/active/pair-trading_16-11-26/phase-03-screen_PLAN_16-11-26.md`
- Supporting phase files: `process/features/pair-trading/active/pair-trading_16-11-26/pair-trading-contracts_REF_16-11-26.md`, `process/features/pair-trading/active/pair-trading_16-11-26/phase-blast-radius-registry.md`, `process/features/pair-trading/active/pair-trading_16-11-26/pair-trading-umbrella_PLAN_16-11-26.md`
- Contract questions: none open. CR-PT-03-1 (listing on the anchor's own date) answered and applied 16-11-26; the BTC reference series is `btc-reference` (REF 5 rule 8). CR-CM-1 (co-movement with BTC, REF 17, owner 2026-11-20) applied 20-11-26: Step CM, P03-14 to P03-19; the PVL must cover it.
- Next step: after Phase 02 is VERIFIED and the owner confirms, spawn the research agent for RESEARCH (Step 0). Do not execute without the owner's "ENTER EXECUTE MODE" for Phase 03 (RIPER-5).

---

## Validate Contract

Needs PVL (20-11-26): the co-movement addition (CR-CM-1, Step CM) came after drafting; vc-validate-agent validates it with the rest of the plan.

(placeholder — vc-validate-agent writes this section before EXECUTE)
