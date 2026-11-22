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
**Status**: ⏳ PLANNED (RESEARCH and PLAN-SUPPLEMENT done 21-11-26; Needs PVL)
**Phase status:** ⏳ PLANNED
**Report destination:** process/features/pair-trading/active/pair-trading_16-11-26/phase-03-screen_REPORT_16-11-26.md (flat in the program task folder)
**SPEC (frozen):** process/general-plans/active/pair-trading_16-11-26/pair-trading_SPEC_16-11-26.md
**Contracts:** pair-trading-contracts_REF_16-11-26.md (sections 7, 8.3, 8.4, 8.6, 10, 13, 14, 17). **Ownership:** phase-blast-radius-registry.md (Phase 03 rows)

**TL;DR:** After this phase `/pair-trading` is the Screen view: beside the coin list from Phase 01 there is one chart with a line per coin showing percent return since a starting point you choose (today, this week, this month, N bars back, or your own date and time), in US dollars or relative to BTC, on the timeframe you choose. A coin that listed after the starting point starts at 0% at its own first bar and is kept apart; a coin whose bars simply do not reach back that far reads "anchor not covered" and is never dressed up as a late listing. Missing bars are breaks, never filled. Nothing is built until this plan passes validation and you say "ENTER EXECUTE MODE" for Phase 03.

**Added 20-11-26 (owner decision, CR-CM-1, REF 17):** the Screen view also gets a second chart tab "Co-movement with BTC" (one dot per coin: correlation of returns with BTC across, ratio volatility vs BTC up), co-movement columns in the coin list, and a co-movement block in the coin drawer. Default: 1h returns over 30 days; 7 and 90 days as context with BTC's own volatility beside them; a value only with at least 80% of the window's bars. Facts only: no badges, no colour by value, no direction arrows, no pair scores.

**Supplement 21-11-26 (RESEARCH + PLAN-SUPPLEMENT on Phase 02's head `cfecd481`):** the plan now follows the owner-approved Screen mockup (`references/screen-view-mockup_21-11-26.png/.svg`, owner 2026-11-21: "yes, this is what I want") and the code Phase 02 actually shipped. Main changes: defaults (This month, 1h, US dollars, no legs, chart "Returns since anchor"); outliers clipped at the edge of an axis scaled to the bulk of coins and labelled there (owner 2026-11-21); a mockup-to-step map (Step M); a store read that is fast enough for the 10 s web timeout (Step P, needs a contract decision, Q-P03-1); the budget-table wording change (Step W, needs a transfer, Q-P03-2); the K1 collection-block E2E assertion; the B-i decision; performance acceptance on a copy of the pilot store. Findings: section "Research Findings (21-11-26)".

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
| US-dollar bars with `conversion_gaps`, `gaps`, `first_bar`, `prov`, `state`, `reason`, `unavailable_since` | `api/data/pair_trading/bar_store.py :: read_usd_bars(coin_id, interval, start, end, *, source_id=None, now=None)`, `read_bars` (same signature), `primary_series(coin_id, interval)`, `series_owner` (Phase 02, VERIFIED; `end` is exclusive on `ts_open`; 5m and 4h derived at read) |
| Listing start and its basis | per market, not per coin: `api/models/pair_trading/universe.py :: Market.listing_start` (`ListingStart`: `date`, `at`, `basis`), read through `api/data/pair_trading/identity.py :: verified_market(coin_id, source_id)` or `entry(coin_id)` (Phase 01). There is no `listing_start` function |
| Universe, narrative memberships | `api/data/pair_trading/universe.py :: load(today) -> PairUniverse` (`coins: list[UniverseRow]` with `symbol`, `coin_id`, `name`, `market_cap_rank`; `memberships`) (Phase 01) |
| `anchor`, `tf`, `mode`, `narr`, `long`, `short` parsing | `web/lib/pair-trading/selection.ts` (Phase 01, frozen; `anchor` and `tf` parse to `null` when absent, so the Screen applies its defaults without writing them to the URL) |
| Envelope, `Coverage`, `BarInterval` | `api/models/pair_trading/common.py` (Phase 01, frozen) |
| Existing island mount pattern | `web/islands/entry.js` (EXISTING; this phase adds one export) |
| Coin list, narrative chips, L/S leg buttons, drawer | `web/components/pair-trading/coins/CoinTable.tsx` (`pt-narr-*`, `pt-choose-long-<SYM>`, `pt-choose-short-<SYM>`, `pt-detail-<SYM>`), `SelectionBar.tsx`, `coin/CoinDetail.tsx` (Phase 01; reused, not rebuilt) |
| Line drawing with breaks | `layerchart` 2.5.0 `Spline` (has `defined`, so a `null` breaks the line) on Svelte 5, mounted through `web/islands/entry.js`; `web/lib/chart-viewport.ts` is pure range math (read only, not needed for this phase) |
| Web client timeout | `web/lib/api/pair-trading/client.ts :: getJson`, 10 s (`DEFAULT_TIMEOUT_MS`) |

### Frozen formulas used (REF 8.4; not restated differently anywhere)

- Anchor grid: `day` = 00:00 UTC today; `week` = Monday 00:00 UTC; `month` = first day 00:00 UTC; `bars:N` = open of the N-th most recent completed bar on the clock grid; a custom instant is rounded up to the grid.
- `P0` = `open_usd` of the bar whose `ts_open` equals the anchor. The point at the anchor is 0. Later points sit at each bar's close time: `r_t = close_usd_t / P0 - 1`.
- `mode=btc`: `r_rel_t = (1 + r_coin_t) / (1 + r_btc_t) - 1` on bars present in both series. Native prices may replace converted ones only when the coin's series and the BTC series have the same native quote.
- Late start: confirmed `listing_start` (basis not `unknown`) later than the anchor and first collected bar no later than one day after that date. Otherwise, with no bar at the anchor: `anchor-not-covered`.

### Technical defaults set by this plan (confirmed at INNOVATE)

| Item | Default | Reason |
|---|---|---|
| Points per line | `MAX_POINTS` = 2,000 bars per line (anchor-to-now span at the chosen `tf`); above it the server answers 422 with a plain message naming the limit and the bar count. Estimate: 1h this month at most 744 points, 15m this week at most 672, 1m today at most 1,440, all under; 15m this month passes 2,000 from about the 21st (up to 2,976) and is then refused, as is 1m this week. About 2,000 x 60 lines x ~15 bytes is ~1.8 MB of JSON, the upper bound; measured in Step P4 | The server never thins or averages a line (that would be a second calculation) |
| Anchor older than the interval's retention (REF 8.2: 1m and 5m 31 days, 15m 90 days) | 422 naming the retention ("1m bars are kept 31 days") | Otherwise every coin would read `anchor-not-covered` for a reason that is the store's rule, not the coin's history |
| Default view (owner mockup 2026-11-21) | `anchor` absent -> `month`; `tf` absent -> `1h`; `mode` default `usd` (`selection.ts`); `chart` default `returns`; no leg chosen (`long`/`short` absent). Defaults are applied by the Screen and the server; they are not written into the URL until the user changes a control | Mockup shows This month, 1h, US dollars; the owner note says the page starts with no legs chosen |
| Interval control | Buttons `1m`, `15m`, `1h`, `4h`, `1d` (mockup); `5m` stays a valid URL value (`selection.ts` is frozen and accepts it) and the server serves it | Mockup shows five intervals |
| Axis scaling and outliers (owner 2026-11-21) | Pure geometry in `screen-lines.ts`: y range = from the 10th percentile of the drawn lines' minima to the 90th percentile of their maxima, always widened to include 0, the whole BTC line and the whole of each chosen leg, then rounded out to the next 5% gridline. A line that leaves that range is clipped at the edge and named in a box at that edge with its highest (or lowest) value and its latest value, both as sent by the server ("Clipped at the top (axis stops at +15%): peak / end"). Every clipped line is listed; none is chosen as notable | Owner: keep the chart scaled to the bulk of coins and label outliers at the edge, as drawn |
| Line styles | BTC (the `bitcoin` coin, which is the `btc-reference` series) dark and dashed; long leg and short leg in two fixed leg colours with their names at the line end; every other line light grey; late-start lines dotted with a marker at their own first bar. No red or green meaning | Mockup |
| Per-coin show / hide | View state in the page, not a URL parameter; `narr` stays the shared filter | `selection.ts` is frozen and has no hidden-coin parameter |
| Listing on the anchor's own date | Exactly REF 8.4 "provably later": with `listing_start.at`, late start when `at > anchor`; date only, late start when the listing date is after the anchor's UTC date, or equals it and the anchor is exactly 00:00 UTC of that date; date only on the anchor's date with a mid-day anchor is `anchor-not-covered` | Rule stated by the contract owner (CR-PT-03-1, answered 16-11-26) |
| BTC reference missing | In `mode=btc` every coin reads `unavailable-input` naming the BTC series | A derived measure lacks an input (REF 4) |
| Time axis | UTC ticks and labels (anchors are UTC); not the screener's Brussels `chart-time-format` axis | REF 8.4 grid is UTC |
| "Open in Pair view" link (mockup) | Not rendered in Phase 03: `/pair-trading/pair` does not exist yet and `views.ts` forbids links to unbuilt views. Phase 04 adds it (proposed registry edit R-P03-4) | Phase boundary |
| Headline lane (mockup, collapsed placeholder) | Not rendered: Phase 05 owns it; no placeholder ("coming soon" is refused by the existing E2E) | Phase boundary |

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

### Research Findings (21-11-26)

RESEARCH read the Phase 02 code at `cfecd481` (API and web unchanged since `bc1c6660`/`1cab2dac`) and timed reads on a copy of Main's preview store (`C:/Users/jamir/AppData/Local/Temp/pt_p02preview/store` copied to `%TEMP%/p03perf/store`; the original and `my_site-pair-trading-cache` were not written). Copy: 64 series folders, 74 universe coins with a `coin_id`, 13 of them `no-market-data-source`, 62 with bars (all `stale` because the preview store's last sweep is old), BTC 1h from 2026-02-02.

Mismatches between the plan text and the code (each fixed below where this plan owns the text):

| # | Plan said | Code / data says | Where fixed |
|---|---|---|---|
| F1 | `identity.py :: listing_start` | No such function; `listing_start` is per market (`Market.listing_start`: `date`, `at`, `basis`). Real data: 186 markets `venue-onboard-field`, all with `at`; 264 `unknown`; `btc-reference` `unknown` | Inputs table; A2 takes the coin's primary `Market` |
| F2 | `read_usd_bars(coin_id, interval, start, end, *, source_id)` (REF 8.3) | Also `now=` (drives `stale` / `source-unavailable`); `end` exclusive on `ts_open`; `first_bar` is the whole series' first bar (rounded up to the 4h/5m grid when derived); `prov.observed_at` = close of the newest bar read; `stale` comes from the source's last sweep, never from bar age | Inputs table; B1, B3 |
| F3 | `read_usd_bars` is cheap per coin | Each call opens 4 DuckDB connections (min and range read for the coin, again for the conversion series) and loads `identity.json` twice; ~150 ms per coin whatever the span | Step P |
| F4 | `selection.ts` gives an anchor and a tf | Both parse to `null` when absent; `ANCHOR_RE` allows `bars:1`..`bars:999999`; a custom instant must be `YYYY-MM-DDTHH:MM[:SS[.mmm]]Z` | Defaults table; A1 bounds `N` by `MAX_POINTS` |
| F5 | `tf` control lists `5m` | Mockup shows `1m 15m 1h 4h 1d`; `5m` stays valid in the URL | Defaults table; D4 |
| F6 | Plan silent on retention | 1m/5m bars are kept 31 days, 15m 90 days (REF 8.2) | Defaults table (422) |
| F7 | Coin list, narrative chips, L/S buttons to be built | Already in `CoinTable.tsx` (Phase 01) with their test ids; Phase 01's "Showing / hidden / total" line stays (Phase 01 lines) | Step M; D4 adds only Phase 03 columns and the chart counts line |
| F8 | E2E adds scenarios only | The Phase 01 test "nothing unbuilt is shown" asserts no `svg`/`canvas`, no `pt-chart*` and no `h2`/`h3` in `main`; Phase 03 must narrow it (own spec by transfer) | E2 |
| F9 | K1 "carried for Phase 02" | `pair-trading-screen.spec.ts` has no collection-block assertion today | E2 (K1) |
| F10 | Budget-table wording | `CollectionStatus.tsx:211` and `CollectionStatus.test.tsx:138` say "no monthly allowance"; both files are Phase 02 rows, not Phase 03 rows (registry rule 3) | Step W (needs transfer R-P03-2) |
| F11 | Seeder pins `now` | The E2E API uses the wall clock (`_now()` in the routers); the Phase 02 seed writes bars up to `today 12:00 UTC`. `day`/`week`/`month` resolve against the real clock at test time | E1 |
| F12 | Co-movement row has `source_id`, `quote`, `fx_source_id` | The mockup's "Series (quote -> USD)" column also names the market (`SOLUSDT`) and the conversion venue; neither `/screen` lines nor `CoMoveRow` carry `market` (REF 10, 17.4) | Proposed REF edit R-P03-1; C1, CM6 |
| F13 | REF 17.3 coin-list columns: correlation track, 90-day sparkline, change vs 90d, beta, residual vol, bars used | The approved mockup shows: since anchor, correlation 30d with 95% range, 7d, 90d, beta, residual vol, ratio vol vs BTC, bars used, series | Owner question Q-P03-3; CM7 follows the mockup pending the answer |
| F14 | REF 17.3 "not shown: auto-labelled extremes" | Owner 2026-11-21 asks for clipped lines to be labelled at the axis edge on the returns chart | Every clipped line is labelled (a fact about the axis, no selection); proposed REF edit R-P03-3 |
| F15 | BTC row | `bitcoin` is a universe coin and its series is the `btc-reference` series: correlation 1, beta 1, residual and ratio volatility 0 by construction; the mockup prints "reference (1.00)" | Owner question Q-P03-4; CM6 |
| F16 | Chart library | `layerchart` 2.5.0 `Spline` supports `defined` (breaks at `null`); no new dependency; the screener's axis helper is Brussels time | Defaults table (UTC axis) |

Performance (copy of the preview store, warm OS cache, one process, 75 ids incl. `btc-reference`):

| Read through today's `read_usd_bars`, every coin | Rows | Time |
|---|---|---|
| 1h, 30 days | 43,276 | 11.4-11.6 s |
| 1h, 90 days (co-movement 90d context and rolling line) | 131,795 | 12.3-12.6 s |
| 1m, 1 day | 14,322 | 12.2-12.5 s |
| 15m, 30 days | 173,538 | 12.7-12.9 s |
| 4h (derived), 90 days | 32,918 | 15.6-15.8 s |
| 1d, 365 days | 21,815 | 10.9-11.0 s |
| 5m (derived), 7 days | 79,482 | 22.3-23.0 s |
| 4 or 8 threads, 1h 90 days | | 8.2-8.9 s (GIL bound) |
| Prototype: one DuckDB query over all 64 primary 1h files plus both conversion series, 90 days | 136,010 | 1.28 s (incl. 75 `primary_series` lookups) |

Cost is per call (connections and registry parsing: profile ~50% `cache._connect`, ~20% `identity.load_registry`), not data volume. Every Phase 03 endpoint built on per-coin `read_usd_bars` would take 11-23 s before any arithmetic, beyond the web client's 10 s timeout. The arithmetic itself (returns on <= 2,000 x 60 values; correlations on 2,160 x 60 returns; 90 rolling points per coin) is milliseconds in numpy. Hence Step P.

B-i (`/collection` slow on a cold cache): reproduced on the copy. First `build_collection` 28.9 s, second 5.9 s, third 0.35 s. Cause: the copy did not keep file times, so every `_summary.json` entry mismatched its Parquet file and `series_stats` recomputed and re-saved each summary (Phase 02's designed self-heal). The same happens after the B-h pilot data copy unless file times are kept, and under heavy disk load. Phase 03 does not own `/collection`, `bar_store.py` or the B-h runbook; decision in Step P5.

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

- Phases 01 and 02 are ✅ VERIFIED (Phase 02 on 21-11-26): real bars and real conversion bars are being collected on the owner's PC, and the BTC reference series exists in the store (`btc-reference` -> `bitcoin` binance-spot BTCUSDT, owner approval O-14).
- This plan's `## Validate Contract` is written by vc-validate-agent (PVL). Today it reads "Needs PVL", so EXECUTE is blocked. The PVL must cover the co-movement steps (CR-CM-1, Step CM) and the 21-11-26 supplement (Steps M, P, W).
- Decisions recorded 21-11-26: Q-P03-1 = A and Q-P03-2 = A (Main as contract coordinator); Q-P03-3 = A and Q-P03-4 = A answered by the owner's approval of the Screen mockup as drawn (2026-11-21, "yes, this is what I want"). Before EXECUTE the contract owner applies R-P03-1 to R-P03-7 to the REF, registry and umbrella.
- The owner said "ENTER EXECUTE MODE" for Phase 03.
- No new source approval is needed: this phase calls no provider and adds no network source; prices come from Phase 02's store.
- A work branch `claude/pair-trading-p03-screen` from `cfecd481`. Baseline: Phase 02 exit numbers apply (pytest 4228 passed / 6 skipped / 8 deselected at `bc1c6660`; vitest 721 in 72 files; `tsc` rc 0; `build:islands` rc 0; `next build` rc 0; E2E 46 passed plus the 3 baseline failures `narrative.spec.ts:267`, `narrative.spec.ts:376`, `screener.spec.ts:59` and the known flakes `screener.spec.ts:79`/`:102`); API and web are unchanged since.
- Shared files received by transfer from the phase that last held them (registry transfer order).

---

## Blast Radius

Exact list: `phase-blast-radius-registry.md`, section "Phase 03". Summary:

- New: `api/analytics/pair_trading/anchors.py`, `screen.py`, `co_movement.py`; `api/models/pair_trading/screen.py`; `api/routers/pair_trading/screen.py`; `api/scripts/pair_trading_seed/screen.py`; `api/tests/pair_trading/test_anchors.py`, `test_screen*.py`, `test_co_movement*.py`, `test_seed_screen.py`; `web/components/pair-trading/screen/**`, `web/components/pair-trading/co-movement/**`; `web/islands/pair-trading-screen.svelte`, `pair-trading-co-movement.svelte`; `web/lib/pair-trading/screen-lines.ts`, `co-movement.ts`; `web/lib/api/pair-trading/screen.ts`, `co-movement.ts`; `web/lib/types/pair-trading/screen.ts`, `co-movement.ts`; vitest files for these.
- By transfer, own lines only: `api/routers/pair_trading/__init__.py` (one import, one include), `api/scripts/seed_e2e_pair_trading.py` (one call), `api/tests/pair_trading/no_verdict.py` and `test_no_verdict_contract.py` (own models and requests), `web/app/pair-trading/page.tsx` (chart, chart tab switch and controls beside the list), `web/lib/pair-trading/views.ts` and `web/components/pair-trading/SectionNav.tsx` (label "Screen"; still one view, so still no sub-navigation link), `web/islands/entry.js` (two mount exports), `web/e2e/pair-trading-screen.spec.ts`, `web/components/pair-trading/coins/CoinTable.tsx` (co-movement columns; 03 holds it before 08), `web/components/pair-trading/coin/CoinDetail.tsx` (one co-movement block mount; 03 holds it before 06 Stage 2), `web/lib/pair-trading/selection.ts` and `__tests__/selection.test.ts` (`chart` and `cm` lines only, CR-CM-1).
- Risk tier: RT3 plus Playwright (public API, shared page file, island build). No provider call, no runtime or deploy change, no new dependency.
- Granted by transfer 21-11-26 (Q-P03-1 = A, Q-P03-2 = A; registry text R-P03-2, R-P03-5): `api/data/pair_trading/bar_store.py` (one added function `read_usd_bars_many` and its test file `api/tests/pair_trading/test_bar_store_many.py`; existing Phase 02 functions unchanged), `web/components/pair-trading/status/CollectionStatus.tsx` line 211 and `__tests__/CollectionStatus.test.tsx` line 138 (wording only).
- Not touched: the registry's forbidden list, in particular `web/islands/simple-lines.svelte`, `web/components/screener/**`, `api/analytics/screener_board.py`, `/pairs`; the frozen `common.py`; every existing function of `bar_store.py`; `selection.ts` only for the `chart` and `cm` lines; `/collection` and `api/analytics/pair_trading/collection.py`.

---

## Implementation Checklist

Each step ends with its own test gate; fix inside the step before moving on. Names are from the contracts REF; do not rename. Every figure is computed in Python; the web app formats only. Every API test module has a module-level autouse fixture depending on `isolated_cache`.

### Step 0 - Pre-phase research (RESEARCH loop step; present findings and STOP)

- [x] 0.1 Phase 01 and 02 reports and the inputs table re-read; drift recorded as F1-F16 (Research Findings).
- [x] 0.2 Island pattern read (`entry.js`, `simple-lines.svelte`): `layerchart` 2.5.0 `Spline` with `defined` breaks lines at `null`; no new dependency.
- [x] 0.3 `MAX_POINTS` proposed (2,000, Defaults table) from bar counts and a byte estimate; the measured payload is Step P4.
- [x] 0.4 `btc-reference` is in `identity.json` `references` (status `reviewed`, binance-spot BTCUSDT, verified, O-14) and reads the `bitcoin` folder through `series_owner`; BTC 1h bars from 2026-02-02 on the preview copy.
- [x] 0.5 `listing_start.at` present on all 186 `venue-onboard-field` markets; 264 markets `unknown` (F1).
- [x] 0.6 Guard word lists read (`no_verdict.py` FIELD/VALUE words; E2E `FORBIDDEN_WORDS` incl. "pick", "rank", "score", "signal"): copy must not use "picker" ("Custom date and time"), "rank" or "score".
- [x] 0.7 Baseline: Phase 02 exit numbers apply (Entry Gate). Findings go to the owner with the questions in Resume handoff. PAUSE before EXECUTE.

### Step P - Store read fast enough for the Screen (Research F3; Q-P03-1 = A, 21-11-26)

Decided 21-11-26 (Q-P03-1 = A, Main as contract coordinator): `read_usd_bars_many` added to `bar_store.py` by registry transfer, plus the per-bar in-process cache.

- [ ] P1. `api/data/pair_trading/bar_store.py` (by transfer, one added function, nothing existing changed): `read_usd_bars_many(coin_ids: list[str], interval, start, end, *, now=None) -> dict[str, UsdBarSeries]`. Same states, `gaps`, `first_bar`, `prov`, `conversion_gaps`, `reason` and `unavailable_since` as `read_usd_bars` for each id, built with one `identity.load_registry()`, one `sources.load()`, one `cache._connect()` for every coin file and one read per conversion series (`usdt-usd`, `usdc-usd`) shared by every coin of that quote; derived 5m/4h through `bar_derive.derive` exactly as `read_bars`; conversion through `usd_conversion.convert` (REF 8.6 rule unchanged). No fill, no carry.
- [ ] P2. `api/tests/pair_trading/test_bar_store_many.py`: for each designed state (`ok`, `stale`, `source-unavailable` with `unavailable_since`, `identity-unverified`, `no-market-data-source`, `not-collected-yet`, `source-not-approved`, a two-bar gap, a missing conversion bar, `btc-reference` through `series_owner`, a derived 4h and 5m read, a USD, USDT and USDC coin) the result equals `read_usd_bars` field by field and frame by frame (`pd.testing.assert_frame_equal`); one test counts `cache._connect` calls (exactly one for the coin files plus one per conversion series).
- [ ] P3. Result cache in `api/analytics/pair_trading/screen.py`: an in-process cache of finished responses keyed by the endpoint, its validated parameters and the newest completed bar boundary of the chosen interval (`now` floored to the `tf` step), so a response is reused only until the next bar closes; a `threading.Lock` per key makes concurrent first requests compute once (single flight). No file cache, no second copy of bars; a source state change is picked up at the next bar boundary at the latest (stated in the report). Test: two calls inside one bar compute once; a call after the boundary recomputes; a source turned `source-unavailable` shows on the next boundary.
- [ ] P4. Timing gate `api/scripts/pair_trading_screen_timing.py` (read only; refuses unless `SCREENER_CACHE_ROOT` is set and is not the real cache root, as `seed_e2e_pair_trading._guard`): on a copy of the pilot store, made with file times kept (`robocopy /E /COPY:DAT /DCOPY:T` or `cp -rp`) from `C:/Users/jamir/AppData/Local/Temp/pt_p02preview/store` into `%TEMP%`, never writing the source, `C:/Users/jamir/Documents/my_site-pair-trading-cache` or the real cache, it calls each endpoint through FastAPI's `TestClient` in a fresh process and prints the first (cold) and the third (warm) time and the JSON size. Limits: every call, cold, under 8 s (the client timeout is 10 s); warm `/screen` (month, 1h, usd and btc) under 2 s, `/screen/co-movement?tf=1h&window=30d` under 3 s, `/screen/co-movement/grid` under 1.5 s; `/screen` at the largest allowed span (`MAX_POINTS`) under 3 MB. Numbers go in the report. A miss is fixed inside Phase 03's own files or stops the phase for the owner.
- [ ] P5. B-i decision: Phase 03 records, does not fix. `/collection` is Phase 02's; the measured cause (summary self-heal after file times change) belongs to the B-h runbook: copy the pilot data with file times kept, or run `bar_store.rebuild_summaries()` once after the copy before the first page load. Proposed backlog text in the report (R-P03-6). Phase 03's endpoints do not read summaries, so B-i does not slow them; P4 includes one cold `/collection` call on the copy for the record.
- [ ] P6. Run `uv run --project api pytest api/tests/pair_trading/test_bar_store_many.py api/tests/pair_trading/test_bar_store*.py -q` - green.

### Step M - Mockup elements mapped to steps and checks (owner 2026-11-21)

| Mockup element | Built in | Proven by |
|---|---|---|
| Section header: title, source states, newest bar, collector run | existing (Phase 01/02 status panel); nothing new | K1 E2E (E2) |
| "Screen · N coins · coin list of <date>" and "N coins with collected bars · N no market data source · conversion ..." lines | D4 (chart header from `/screen` `coverage`, `sources` and `universe_as_of`) | P03-7, P03-20 |
| Long leg / Short leg chips with clear | existing `SelectionBar.tsx` (Phase 01) | Phase 01 E2E (unchanged) |
| "Open in Pair view" link | not in Phase 03 (Defaults table; R-P03-4) | E2 asserts it is absent |
| Narrative chips | existing `CoinTable.tsx` filter; `/screen?narr=` follows the same URL value | P03-7 |
| Chart tabs "Returns since anchor" / "Co-movement with BTC" | CM7 tab switch (`chart`) | P03-18 |
| Interval 1m/15m/1h/4h/1d; default 1h | D4 | P03-21 |
| Anchor Today / This week / This month / Last N bars / Custom; default This month; resolved time printed ("= 2026-11-01 00:00 UTC") | D4, A1 | P03-1, P03-21 |
| Mode US dollars / Relative to BTC; default US dollars | D4 | P03-2, P03-21 |
| Counts line "Drawn · hidden by narrative filter · unavailable (reasons) = total" | D4 from `coverage` plus a per-reason count of unavailable lines | P03-7 |
| Spaghetti chart, % axis, 0% line, anchor marker, UTC date axis | D3 | P03-1, P03-3 |
| BTC dashed reference, legs coloured with labels and values, others grey | D3 (Line styles) | P03-22 |
| Clipped-line boxes at the axis edges with peak / end | D2 geometry, D3 drawing | P03-23 |
| Caption "Each point: close of a bar in US dollars ÷ open of the anchor bar − 1 ... a gap would break the line" | D4 static copy (mode-specific) | rendered-copy check |
| Headline lane (collapsed) | not in Phase 03 (Phase 05) | E2 asserts no `pt-headline*` |
| Coin list columns: Since anchor; Corr. of returns with BTC 30d (95% range); 7d; 90d; Beta; Residual vol per day; Ratio vol vs BTC per day; Bars used; Series (quote -> USD); BTC's own volatility shown once beside the 7d / 90d headers | D4 (since anchor), CM7 (the rest; Q-P03-3 = A) | P03-8, P03-14, P03-24, P03-29 |
| L / S buttons per row | existing `CoinTable.tsx` (`pt-choose-long-*`, `pt-choose-short-*`) | Phase 01 E2E; CM10 |
| Footnote: HYPE-style "not enough history, 1376/2160 returns (needs 1,728 = 80%); first stored 1h bar ..." | CM7 state cell text | P03-15 |
| "Scaled by √24 for 1h bars. Past data only; not a forecast." | CM7 caption | rendered-copy check |
| "Powered by CoinGecko" | CG1 | P03-13 |
| BTC row "reference (1.00)" / "reference series" | CM6/CM7 (`is_btc_reference`, Q-P03-4 = A) | P03-25 |

### Step W - Budget-table wording (owner 2026-11-21; transfer R-P03-2 granted by Q-P03-2 = A)

- [ ] W1. `web/components/pair-trading/status/CollectionStatus.tsx` line 211: "no monthly allowance" becomes "no monthly limit (per-minute limit only)"; `web/components/pair-trading/__tests__/CollectionStatus.test.tsx` line 138 asserts the new text. Nothing else in either file changes (transfer granted 21-11-26, R-P03-2).
- [ ] W2. Run `pnpm --filter web test -- CollectionStatus` - green.

### Step A - Anchor resolution (shared with Phases 04 and 08)

- [ ] A1. `api/analytics/pair_trading/anchors.py`: `resolve_anchor(anchor: str | None, tf: BarInterval | None, now) -> AnchorResolved` (`instant`, `kind`, `requested`, `rounded: bool`, `tf`), pure, clock injected. `None` anchor resolves to `month` and `None` tf to `1h` (Defaults table). `bars:N` is on the clock grid of `tf`, not per coin; `N` from 1 to `MAX_POINTS`, above that 422. Accepts exactly the `selection.ts` forms (F4). Also `span_bars(resolved, now) -> int` and `retention_ok(resolved, now) -> bool` (REF 8.2 table) used by the router for the two 422s.
- [ ] A2. `baseline(series: UsdBarSeries, anchor, market: Market) -> Baseline`, `market` = the series' own `Market` (its `listing_start`, F1): `ok` with `P0` = `open_usd` at the anchor bar; `own_start` with the coin's first bar and its listing date; `anchor-not-covered` with the first collected bar time; `conversion-unavailable` when the native bar exists at the anchor and its conversion bar does not.
- [ ] A3. Tests `test_anchors.py`, with `now` = Wednesday 2026-11-18 12:30 UTC and `tf` = 1h: `day` -> 2026-11-18T00:00Z; `week` -> 2026-11-16T00:00Z (a Monday); `month` -> 2026-11-01T00:00Z; `bars:6` -> 2026-11-18T06:00Z (newest completed bar opens 11:00); custom `2026-11-17T09:20:00Z` -> 10:00Z with `rounded` true; a custom instant already on the grid is unchanged; the same inputs at `tf` = 4h and 1d land on those grids; `week` on a Monday at 00:00 resolves to that instant; a future instant, `bars:0`, a malformed string and an unknown `tf` are rejected.
- [ ] A3b. Also in `test_anchors.py`: `resolve_anchor(None, None, now)` is `month` at `1h` (2026-11-01T00:00Z); `bars:2001` at any `tf` is refused (`MAX_POINTS`); `span_bars` for `month` on 2026-11-18 12:30 is 1,682 at 15m (17 days x 96 + 50; allowed) and 25,230 at 1m (17 days x 1,440 + 750; refused); `retention_ok` is false for a 1m anchor 32 days back and a 15m anchor 91 days back, true for 1h two years back.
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

- [ ] B1. `api/analytics/pair_trading/screen.py :: build_screen(anchor, tf, mode, narr, now) -> ScreenResult`: for every universe coin (`universe.load(now.date())`) plus `btc-reference`, one `bar_store.read_usd_bars_many(ids, tf, anchor_instant, newest_close, now=now)` call (Step P; per-coin `read_usd_bars` is too slow, F3), resolve the baseline, and produce one value per shared time (`times[0]` is the anchor instant with value 0; `times[i]` is the close time of grid bar `i`). A missing bar or a missing conversion bar is `null` at that time. Nothing is filled, carried, interpolated or set to zero. `newest_close` = `now` floored to the `tf` grid (`end` is exclusive on `ts_open`, F2). The response goes through the Step P3 cache.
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

- [ ] C1. `api/models/pair_trading/screen.py`: `ScreenResponse` with `anchor_resolved` (incl. `requested`, `rounded`, `kind`, `tf`), `tf`, `mode`, `times[]`, `lines[]: {coin_id, symbol, values[] (null = gap), state, reason, quote, source_id, market, fx_source_id, own_start: {date} | null, first_bar, unavailable_since, observed_at}` (`market` per proposed REF edit R-P03-1), `list[]`, `own_start_list[]`, `coverage`, `unavailable_by_state` (count per state name, for the counts line), `universe_as_of`, `sources`, `generated_at`. Values are fractions; the model carries no price and no dollar amount. Rows in universe order; no position, order or label field.
- [ ] C2. `api/routers/pair_trading/screen.py`: `GET /api/pair-trading/screen?anchor=&tf=&mode=&narr=` (every parameter optional; defaults per the Defaults table); store reads only; server-side validation of every parameter (422 on a bad `anchor`, `tf`, `mode`, unknown narrative id, a span above `MAX_POINTS`, or an anchor older than the interval's retention, each with a plain message). `_now()` seam as `universe.py`. `api/routers/pair_trading/__init__.py`: one import and one include after `collection`.
- [ ] C3. `no_verdict.py` and `test_no_verdict_contract.py`: add `ScreenResponse` and seeded requests for both modes.
- [ ] C4. Tests `test_screen_router.py`: shapes; 422 cases; `narr` changes `coverage.hidden` and the drawn set; `narr=unassigned` works; the response contains no field holding a raw price or dollar amount (schema assertion); a failed bar source leaves its coins `source-unavailable` with the date while coins on other sources are unaffected; the path list under `/api/pair-trading/` is the earlier phases' paths plus `/screen`.
- [ ] C5. Run the touched test files with the three existing guard tests - green.

### Step D - Web: chart, controls, list columns

- [ ] D1. `web/lib/types/pair-trading/screen.ts`, `web/lib/api/pair-trading/screen.ts` (through the Phase 01 client).
- [ ] D2. `web/lib/pair-trading/screen-lines.ts`: pure mapping from the response to the island's props (one series per coin, `null` kept as a break, late-start series starting at their own first time, percent formatting) and the axis geometry of the Defaults table: y range from the 10th / 90th percentiles of line minima / maxima, widened for 0, BTC and the chosen legs, rounded out to 5%; the list of clipped lines per edge with their extreme and latest values copied from the response. No arithmetic on values beyond multiplying a fraction by 100 for display and comparing values with the axis bounds.
- [ ] D3. `web/islands/pair-trading-screen.svelte` (LayerChart `Chart` + `Spline` with `defined`, as `simple-lines.svelte` but a new file) and one mount export `mountPairTradingScreen` in `web/islands/entry.js`: percent axis, UTC time axis, a zero line, a marker labelled "anchor 0%" at the anchor, breaks at `null`, line styles per the Defaults table (BTC dark dashed with "BTC (reference)" and its latest value at the line end; long and short legs in leg colours labelled "SYM long" / "SYM short" with latest value; others light grey; late-start dotted with a start marker), clipped lines drawn to the edge and listed in an edge box "Clipped at the top (axis stops at +15%): peak / end". Exposes its series on `data-series` (JSON of coin id and value array) for the E2E break check. `role="img"` with a text summary. Colour carries identity only; no red or green meaning.
- [ ] D4. `web/components/pair-trading/screen/**`: chart tabs "Returns since anchor" / "Co-movement with BTC" (CM7); interval buttons `1m 15m 1h 4h 1d` (default `1h`); anchor buttons Today / This week / This month (default) / Last N bars (number input) / Custom date and time (UTC input, never "picker"); mode US dollars (default) / Relative to BTC; all through `usePairSelection()`, defaults not written to the URL; the resolved anchor printed ("= 2026-11-01 00:00 UTC"), with a note when a custom time was rounded; header lines from `coverage`, `sources` and `universe_as_of` ("Screen · 73 coins · coin list of 2026-11-16 ..."); the counts line "Drawn N · hidden by narrative filter N · unavailable N (reasons) = total" from `coverage` and `unavailable_by_state`, plus the number of lines hidden by the per-coin toggles (view state); per-coin show / hide; the mode-specific caption ("Each point: close of a 1h bar in US dollars ÷ open of the anchor bar − 1. A gap breaks the line; it is never filled."); the "Since anchor" sortable number column added to the Phase 01 coin list; a separate "Started after anchor" list with each coin's own start date and the sentence from B4; an "Unavailable" list with each coin's stated reason; per-line source, market and age available from the list row. The 422 messages are shown in plain words. No "Open in Pair view" link and no headline element (phase boundaries).
- [ ] D5. `web/app/pair-trading/page.tsx`: chart, tabs and controls above the list as in the mockup. `views.ts` and `SectionNav.tsx`: label "Screen"; no link is added.
- [ ] D6. Vitest: `screen-lines` mapping (null kept, late start offset, no fill); axis geometry (a fixture with 20 lines inside ±10% and one at +240% gives an axis ending at the next 5% above the 90th percentile, the +240% line is clipped and listed with its peak and end; a chosen leg outside the bulk widens the axis instead of being clipped; 0 and the whole BTC line are always inside; with every line inside nothing is listed); defaults (no `anchor`/`tf` in the URL renders This month and 1h selected and writes nothing to the URL); render branches (same-period, late start, `anchor-not-covered`, `conversion-unavailable`, `identity-unverified`, `no-market-data-source`, source unavailable since, stale, BTC series missing, API error keeps the last data with a dated note, 422 span and retention messages); the two lists never mix; sorting changes order only; rendered-copy check against the forbidden word list; mutation-check each distinct render branch once.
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
- [ ] CM6. Models in `api/models/pair_trading/screen.py`: `CorrValue`, `WindowSpan`, `CoMoveRow`, `CoMoveResponse`, `CoMoveGridResponse` (REF 17.4), plus `market` and `is_btc_reference: bool` on `CoMoveRow` (R-P03-1; Q-P03-4 = A: true for the row whose series is the `btc-reference` series; its values are computed as for any coin: correlation 1, beta 1, residual and ratio volatility 0, and stay in the payload); `reference.btc_vol_per_day` for 7d and 90d as REF 17.4; no position, order, label or verdict field. `build_co_movement` reads every coin once at the chosen `tf` over 90 days plus the rolling line's lead-in (one `read_usd_bars_many` call, Step P) and slices 7d / 30d / 90d from it; `build_co_movement_grid` reads one coin and BTC at 1h (4h is derived from the same 1h read) and 1d. Router in `api/routers/pair_trading/screen.py`: `GET /screen/co-movement?tf=&window=&narr=&with=` and `GET /screen/co-movement/grid?symbol=`; 422 and 404 as REF 17.4; both through the Step P3 cache. Gate lists: the three models and seeded requests in `no_verdict.py` and `test_no_verdict_contract.py`, with the co-movement word list; a planted "rank", "confidence" or "decoupling" label must turn the gate red. `test_co_movement_router.py`: shapes, validation, `with=` adds `corr_with_leg`, `narr` changes `coverage`, a failed bar source marks only its coins, exactly one row has `is_btc_reference` true (the `bitcoin` row), `reference.btc_vol_per_day` carries 7d and 90d values, the path list is the earlier paths plus these two.
- [ ] CM7. Web: `web/lib/types/pair-trading/co-movement.ts`, `web/lib/api/pair-trading/co-movement.ts`, `web/lib/pair-trading/co-movement.ts` (pure: sort on server numbers with rows without a value last in both directions, brushing filter of a rectangle in data space, sparkline geometry on the shared -0.2..1.0 scale with breaks at `null`); `web/islands/pair-trading-co-movement.svelte` (scatter per REF 17.3 and `references/co-movement-mockup_20-11-26.svg`: neutral dots, leg colours only for the chosen legs, no threshold lines, log y, brushing, `role="img"` summary) with one mount export `mountPairTradingCoMovement` in `entry.js`; `web/components/pair-trading/co-movement/**`: chart tab switch through `chart`, bar size and window control through `cm` showing each option's expected bar count; coin-list columns as the approved Screen mockup (Q-P03-3 = A): "Corr. of returns with BTC, 30d (95% range)" as `0.88 (0.87–0.90)`, "7d", "90d", "Beta", "Residual vol per day", "Ratio vol vs BTC per day", "Bars used" (`720/720`), "Series (quote → USD)" (`Binance spot SOLUSDT → Kraken USDT/USD`, from `source_id`, `market`, `fx_source_id` labels); BTC's own volatility shown once as context beside the 7d / 90d headers ("BTC vol 7d x%/day · 90d y%/day", from `reference.btc_vol_per_day`; its state phrase when missing; CR-CM-1 default); a state cell reads its phrase with bars used and needed and the first stored bar ("not enough history, 1376/2160 returns (needs 1,728 = 80%); first stored 1h bar 2026-09-24 11:00 UTC"); the BTC row (`is_btc_reference`, Q-P03-4 = A) reads "reference (1.00)" in the correlation cell, beta 1.00, "reference series" in the residual and ratio volatility cells; "Co-movement with <LEG>" column once a leg is chosen; caption "Scaled by √24 for 1h bars. Past data only; not a forecast."; drawer block with the 3 x 3 grid, the 90-day sparkline (rolling 30-day line with gaps), the change vs 90d, BTC's own 7d and 90d volatility next to the 7d and 90d values; own lines in `CoinTable.tsx` (columns) and `CoinDetail.tsx` (one block mount); `page.tsx` tab switch. The columns read `/screen/co-movement` at the `cm` value whichever chart tab is open.
- [ ] CM8. Vitest `co-movement.test.ts` and `co-movement*.test.tsx`: sort changes order only and keeps rows without a value last in both directions with the caption count; brushing filters the list and Clear restores it; the sparkline breaks at `null`; cells have the same class whatever the value (no colour by value); the 95% range bar spans `low..high`; each state renders its phrase with bars used and expected; the 1d x 7d cell reads "not shown"; the list header shows BTC's own volatility once beside the 7d / 90d columns ("BTC vol 7d x%/day · 90d y%/day") from `reference.btc_vol_per_day`, and reads the state phrase when the reference is missing (never 0); the BTC row (`is_btc_reference`) reads "reference (1.00)" and "reference series" in the two volatility cells; the drawer shows the sparkline and change vs 90d; rendered copy has no word from REF 13 or the co-movement list; mutation-check each render branch once.
- [ ] CM9. Seeder: `pair_trading_seed/screen.py` writes a 30-day 1h fixture through the real writers with an `ok` coin whose manifest values are hand-computed, a coin at 575 of 720 (`not-enough-history`), a gapped coin, a USDT coin with a moving rate, and `check()` fails naming any missing co-movement state (`test_seed_screen.py`).
- [ ] CM10. E2E in `pair-trading-screen.spec.ts`: switching to "Co-movement with BTC" updates `chart` in the URL and survives reload; changing `cm` updates the columns and the scatter; the manifest coin's correlation, 95% range and beta are shown; the list header shows "BTC vol 7d … · 90d …" with the manifest's BTC volatility values; the BTC row reads "reference (1.00)"; the `not-enough-history` coin is listed below the plot as not drawn and sits last in the sorted column; choosing a leg from a row button sets `long` or `short` in the URL, adds the "Co-movement with <LEG>" column and colours that dot; opening the drawer shows the 3 x 3 grid, the sparkline and the change vs 90d; no forbidden word is visible.
- [ ] CM11. Run the touched test files, `pnpm --filter web exec tsc --noEmit --incremental false`, `cd web && pnpm build:islands` - green. Owner-PC check: open the tab on the real store at `1h-30d`, record three coins' values, bars used and sources in the report.

### Step E - Seeder and E2E

- [ ] E1. `api/scripts/pair_trading_seed/screen.py` (`seed`, `check`) and one explicit call in `seed_e2e_pair_trading.py`: extends the Phase 02 seed through the real writers and runs the real `build_screen`. Clock (F11): the E2E API uses the wall clock, so the seeder writes 1h bars from 00:00 UTC on the first day of the previous month up to the seed run's newest completed hour (and 1m bars for the last 2 days), so `day`, `week` and `month` have an anchor bar whenever the test runs on the seed day; the manifest's hand-computed values use a custom anchor instant inside the seeded range and the newest seeded bar, so they do not move with the test clock (a later hour without seeded bars is an honest end of line, not a value change). `check()` fails naming any missing designed state: same-period coins in USD, USDT and USDC quotes, a late-start coin, a gapped coin, an `anchor-not-covered` coin with listing unknown, a `conversion-unavailable` coin, an `identity-unverified` coin, a `no-market-data-source` coin, a clipped outlier coin (a line far above the bulk), and hand-computed manifest values for one coin in each mode. Test `test_seed_screen.py` proves `check()` fails when a state is removed.
- [ ] E2. `web/e2e/pair-trading-screen.spec.ts` (added scenarios; Phase 01's stay, with one narrowed): the Phase 01 test "nothing unbuilt is shown" is narrowed to what is still unbuilt (no ratio, headline, supply or conditions element; no `pt-section-nav`; no "Open in Pair view" link) and no longer forbids the chart's `svg`/`canvas`, `pt-chart*` or headings (F8). New: with no query, the page shows This month, 1h, US dollars, "Returns since anchor" and no leg chosen, and the URL has no `anchor`/`tf`/`mode`; each anchor choice updates the URL and the printed anchor time; the manifest coin's listed percent equals the hand-computed value in both modes; the late-start coin is in the "Started after anchor" list with its date and sentence and not in the main list; the `anchor-not-covered` coin is in the "Unavailable" list and is not called a late listing; the gapped line has a break (asserted on the island's `data-series`); the outlier coin is named in the edge box with its peak and end; choosing a long and a short leg from the row buttons labels and colours those two lines; counts add up to the universe total and change with the narrative filter; reload keeps anchor, timeframe and mode; no raw price appears on the chart; "Powered by CoinGecko" is visible once with its link; K1 (Phase 02 hand-off): the status panel, once opened, shows the collection block with a bar source, a gap count, the conversion coverage and, if W1 landed, "no monthly limit (per-minute limit only)"; still no sub-navigation link, no ratio, headline, supply or conditions element; visible text has no forbidden word.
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
| P03-20 (mockup 2026-11-21) | Every element of the approved Screen mockup is built by the step named in Step M or is absent by phase boundary ("Open in Pair view", headline lane), and those two are asserted absent | Step M table; E2E E2 |
| P03-21 (mockup defaults) | With no query the Screen shows This month, 1h, US dollars, "Returns since anchor" and no leg chosen; the URL stays clean until a control changes | vitest D6; E2E E2 |
| P03-22 (mockup line styles) | BTC is dark dashed and labelled "BTC (reference)"; chosen legs are coloured and labelled with their latest value; other lines are light grey; no colour means up or down | vitest D6; E2E E2 |
| P03-23 (owner 2026-11-21, outliers) | The axis is scaled to the bulk of coins; every line outside it is clipped at the edge and listed there with its peak and latest value; none is chosen as notable | vitest D6 axis cases; E2E outlier coin |
| P03-24 (mockup list columns, Q-P03-3 = A) | The coin list shows the mockup's columns with server numbers; "Series" names source, market and conversion source; the 90-day sparkline and change vs 90d are in the drawer | vitest CM8; E2E CM10 |
| P03-25 (Q-P03-4 = A) | The BTC row shows "reference (1.00)" and "reference series" from the `is_btc_reference` flag; the computed values stay in the payload; no invented value | vitest CM8; `test_co_movement_router.py` |
| P03-26 (performance, F3) | On a copy of the pilot store every Screen endpoint answers within the Step P4 limits, cold under 8 s; the batched reader returns exactly what `read_usd_bars` returns for every designed state | `test_bar_store_many.py`; P4 timing output in the report |
| P03-27 (owner wording 2026-11-21; R-P03-2) | The budget table reads "no monthly limit (per-minute limit only)" | `CollectionStatus.test.tsx`; E2E K1 |
| P03-28 (Phase 02 K1) | The status panel shows the collection block with a bar source, a gap count and the conversion coverage | E2E E2 |
| P03-29 (CR-CM-1 default, owner 2026-11-20) | BTC's own 7d and 90d volatility per day is shown once as context beside the 7d / 90d list headers and in the drawer, or its named missing state | vitest CM8; E2E CM10; `test_co_movement_router.py` |

---

## Exit Gate

Run once, after the last edit, from the repo root (RT3 plus Playwright):

```bash
uv run --project api pytest api/tests/pair_trading -q
# Expected: all passed

UV_FROZEN=1 uv run --project api pytest api/ -q
# Expected: no failure beyond the baseline (4228 passed / 6 skipped / 8 deselected at bc1c6660, plus this phase's new tests)

pnpm --filter web test
# Expected: no failure beyond the baseline (721 in 72 files, plus this phase's new tests)

pnpm --filter web exec tsc --noEmit --incremental false
# Expected: exit 0

cd web && pnpm build:islands
# Expected: exit 0, the pair-trading-screen and pair-trading-co-movement islands built

cd web && pnpm build
# Expected: exit 0 (next build)

cd web && SCREENER_REFRESH_WORKER=0 pnpm test:e2e
# Expected: Phase 02's 46 passed plus this phase's new tests; only the baseline failures narrative.spec.ts:267,
# narrative.spec.ts:376, screener.spec.ts:59 (known flakes screener.spec.ts:79/:102 re-run once); pairs.spec.ts
# and the screener spec unmodified

SCREENER_CACHE_ROOT=<copy of the pilot store, file times kept> uv run --project api python -m api.scripts.pair_trading_screen_timing
# Expected: every Step P4 limit met; output pasted in the report

git diff --stat <base>..HEAD -- web/islands/simple-lines.svelte web/components/screener api/analytics/screener_board.py api/routers/pairs.py web/app/pairs api/models/pair_trading/common.py api/analytics/pair_trading/collection.py .github
# Expected: empty

git diff <base>..HEAD -- api/data/pair_trading/bar_store.py
# Expected: only the added read_usd_bars_many (R-P03-5)

git diff <base>..HEAD -- web/components/pair-trading/status/CollectionStatus.tsx web/components/pair-trading/__tests__/CollectionStatus.test.tsx
# Expected: only the wording lines (R-P03-2)

git diff <base>..HEAD -- web/lib/pair-trading/selection.ts
# Expected: only the `chart` and `cm` lines (CR-CM-1)

git diff --check
# Expected: no output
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
- A needed edit falls outside the Phase 03 registry rows and the transfers granted for R-P03-2 and R-P03-5, or would change `common.py`, an existing function of `bar_store.py`, or `selection.ts` beyond the `chart` and `cm` lines.
- A Step P4 limit is missed and cannot be met inside Phase 03's own files.
- An existing guard test, `pairs.spec.ts` or an earlier phase's gate fails because of this phase's change.

---

## Phase Loop Progress

Orchestrator reads this before deciding which subagent to spawn next. The canonical 7-step inner loop
`R → I → P → PVL → E → EVL → UP` SKIPS SPEC (SPEC ran once in the outer program loop).

- [x] 1. RESEARCH — done 21-11-26 (Opus): Step 0 done; Phase 01 and 02 reports read; code mapped; drift F1-F16 and performance recorded in Research Findings
- [x] 2. INNOVATE — folded into PLAN-SUPPLEMENT 21-11-26: `MAX_POINTS`, island drawing, defaults, outliers, batched read and result cache recorded in the Defaults table and Step P; Q-P03-1 to Q-P03-4 answered 21-11-26
- [x] 3. PLAN-SUPPLEMENT — done 21-11-26: Inner Loop Refresh Note below; contract edits R-P03-1 to R-P03-7 listed for the contract owner (not applied); decisions Q-P03-1..4 = A recorded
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
- Edited by transfer, own lines only: `api/routers/pair_trading/__init__.py`, `api/scripts/seed_e2e_pair_trading.py`, `api/tests/pair_trading/no_verdict.py`, `test_no_verdict_contract.py`, `web/app/pair-trading/page.tsx`, `web/app/pair-trading/layout.tsx` (one attribution mount), `web/lib/pair-trading/views.ts`, `web/components/pair-trading/SectionNav.tsx`, `web/islands/entry.js`, `web/e2e/pair-trading-screen.spec.ts`, `web/components/pair-trading/coins/CoinTable.tsx`, `web/components/pair-trading/coin/CoinDetail.tsx`, `web/lib/pair-trading/selection.ts` and its test (`chart`, `cm`). Pending the contract owner: `api/data/pair_trading/bar_store.py` (one added function, R-P03-5) and `CollectionStatus.tsx` / its test (wording, R-P03-2).
- New and not yet in the registry (R-P03-5): `api/tests/pair_trading/test_bar_store_many.py`, `api/scripts/pair_trading_screen_timing.py`.
- Read only: existing functions of `api/data/pair_trading/bar_store.py`, `usd_conversion.py`, `identity.py`, `universe.py`; `api/models/pair_trading/common.py`, `universe.py`; `simple-lines.svelte` for the island pattern; `web/lib/api/pair-trading/client.ts`.

---

## Public Contracts

- New: `GET /api/pair-trading/screen` (all parameters optional; defaults month / 1h / usd), `/screen/co-movement`, `/screen/co-movement/grid`; `anchors.resolve_anchor`, `anchors.span_bars`, `anchors.retention_ok` and `anchors.baseline`, read by Phases 04 and 08; `co_movement.py` (`co_movement_stats`, `paired_log_returns`, `coverage_ok`), read by Phase 04; `bar_store.read_usd_bars_many` (if R-P03-5 is granted), read by Phases 04 and 08; selection parameters `chart`, `cm`; the Screen view on `/pair-trading`; island mount exports `mountPairTradingScreen`, `mountPairTradingCoMovement`.
- Unchanged: every existing route, response and page; the screener and its own chart; `/pairs`; `/collection`; `common.py`; every existing `bar_store.py` function; `selection.ts` apart from `chart` and `cm`; the Phase 01 coin list and status panel behaviour (the budget-table wording aside, if R-P03-2 is granted).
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
| mockup-conformance scenario: Step M map, defaults, line styles, outlier clipping, list columns (vitest D6/CM8, E2E E2/CM10) | Fully-Automated | owner mockup 2026-11-21 (context to AC-4/AC-5) |
| batched-read parity and timing: `test_bar_store_many.py`; Step P4 timing on a copy of the pilot store | Fully-Automated + Hybrid (timing on the PC) | P03-26; web 10 s timeout |

Manual test for the owner after EVL: open `/pair-trading` with no query and check it shows This month, 1h, US dollars, no legs, BTC dashed and outliers labelled at the edge; choose "This week" at 1h in US dollars, read three coins' figures against the exchange's own chart for the same period, switch to "Relative to BTC", choose a custom date and time, filter to one narrative, choose a long and a short leg, open the "Co-movement with BTC" tab, and read the drawn / hidden / unavailable counts and the budget-table wording in the status panel.

---

## Test Infra Improvement Notes

- The E2E API runs on the wall clock while the seeders pin their own `now` (F11). A test-only clock for the API would make week and month anchors fully deterministic; not built here (no new env name without a REF 14 change). Candidate for the contract owner.
- Timing checks (Step P4) are a script, not a pytest gate, because they depend on the PC and a store copy.

---

## Resume and Execution Handoff

- Selected plan file path: `process/features/pair-trading/active/pair-trading_16-11-26/phase-03-screen_PLAN_16-11-26.md`
- Last completed step: PLAN-SUPPLEMENT (21-11-26, RESEARCH and supplement in one Opus pass on `cfecd481`)
- Validate-contract status: Needs PVL
- Supporting context files loaded: the umbrella plan; `pair-trading-contracts_REF_16-11-26.md`; `phase-blast-radius-registry.md`; the Phase 01 plan; the frozen SPEC. To load at RESEARCH: `process/context/all-context.md`, `architecture.md`, `operating-instructions.md`, `north-star.md`, `decisions.md`, `tests/all-tests.md`, the Phase 01 and Phase 02 reports
- Execute anchor: `process/features/pair-trading/active/pair-trading_16-11-26/phase-03-screen_PLAN_16-11-26.md`
- Supporting phase files: `process/features/pair-trading/active/pair-trading_16-11-26/pair-trading-contracts_REF_16-11-26.md`, `process/features/pair-trading/active/pair-trading_16-11-26/phase-blast-radius-registry.md`, `process/features/pair-trading/active/pair-trading_16-11-26/pair-trading-umbrella_PLAN_16-11-26.md`
- Contract questions: CR-PT-03-1 answered and applied 16-11-26; CR-CM-1 applied 20-11-26 (Step CM, P03-14 to P03-19). Q-P03-1 to Q-P03-4 answered 21-11-26 (section "Decisions and Contract Edits"); edits R-P03-1 to R-P03-7 to be applied by the contract owner.
- Next step: the contract owner applies R-P03-1 to R-P03-7; then spawn vc-validate-agent (PVL). Do not execute without the owner's "ENTER EXECUTE MODE" for Phase 03 (RIPER-5).

---

## Inner Loop Refresh Note (21-11-26)

Sections changed by PLAN-SUPPLEMENT: header status and supplement paragraph; Overview inputs table; Technical defaults (MAX_POINTS value, retention 422, defaults, intervals, axis and outliers, line styles, UTC axis, Pair-view link and headline boundaries); new Research Findings; Entry Gate; Blast Radius; Step 0 (done); new Steps P, M, W; A1, A2, A3b; B1; C1, C2; D2-D6; CM6-CM8, CM10; E1, E2; Acceptance Criteria P03-20 to P03-29; Exit Gate; Blockers; Phase Loop Progress; Touchpoints; Public Contracts; Verification Evidence; Test Infra notes; Resume handoff; this note; Contract Edits; Decisions; Validate Contract. Second pass 21-11-26: Main's answers Q-P03-1..4 = A applied, R-P03-7 added, BTC volatility context (P03-29) added. Unchanged: frozen formulas, A4 table, golden tables B6/CM3, B2-B10 except B1, C3-C5, CG1-CG2, CM0-CM5, CM9, CM11, E3-E4.

---

## Contract Edits for the Contract Owner (21-11-26)

Not applied: the REF, the registry and the umbrella are the contract owner's. Decisions behind them are in the next section.

Edits (exact text):

- **R-P03-1 (REF section 10, row 03 `/screen`; REF 17.4 `CoMoveRow`):** in the `/screen` row replace `lines[]: {coin_id, symbol, values[] (null = gap), state, quote, source_id, fx_source_id, own_start}` with `lines[]: {coin_id, symbol, values[] (null = gap), state, reason, quote, source_id, market, fx_source_id, own_start, first_bar, unavailable_since, observed_at}`, and after `coverage: Coverage` add `, unavailable_by_state, universe_as_of`. In 17.4 replace `` `quote`, `source_id`, `fx_source_id` `` in `CoMoveRow` with `` `quote`, `source_id`, `market`, `fx_source_id`, `is_btc_reference` (true only for the row whose series is the `btc-reference` series; shown as "reference (1.00)" / "reference series", computed values kept) ``.
- **R-P03-2 (registry, "Shared entry files" table, new row):** `| web/components/pair-trading/status/CollectionStatus.tsx, web/components/pair-trading/__tests__/CollectionStatus.test.tsx | 02: collection diagnostics | 03 (owner wording 2026-11-21: the budget cell "no monthly allowance" becomes "no monthly limit (per-minute limit only)", one line in each file) |`; and in the Phase 03 "by transfer" row append `, CollectionStatus.tsx and its test (budget-cell wording only, owner 2026-11-21)`.
- **R-P03-3 (REF 17.3, last bullet "Not shown, anywhere"):** replace `auto-labelled extremes.` with `auto-labelled extremes (labels picked because a value is notable). On the returns chart (section 8.4 display, owner 2026-11-21) the axis is scaled to the bulk of coins and every line that leaves the axis is clipped at the edge and listed there with its peak and latest value; that list is complete, so it is a fact about the axis, not a selection.`
- **R-P03-4 (registry, Phase 04 section, new row or appended to its "by transfer" row):** `web/components/pair-trading/SelectionBar.tsx (one "Open in Pair view" link, shown when both legs are chosen; owner mockup 2026-11-21, added by Phase 04 because the route is Phase 04's)`; and in the "Shared entry files" table a row `| web/components/pair-trading/SelectionBar.tsx | 01: leg chips | 04 ("Open in Pair view" link) |`.
- **R-P03-5 (REF 8.3 and registry; Q-P03-1 = A):** REF 8.3, after `def read_usd_bars(...)` add `def read_usd_bars_many(coin_ids: list[str], interval: BarInterval, start, end, *, now=None) -> dict[str, UsdBarSeries]   # same result per id as read_usd_bars; one registry load, one connection, one read per conversion series (Phase 03, CR-P03-5)`. Registry: in the "Shared entry files" table a new row `| api/data/pair_trading/bar_store.py | 02 | 03 (adds read_usd_bars_many only; existing Phase 02 functions unchanged) |`; Phase 03 section new row `| api/tests/pair_trading/test_bar_store_many.py, api/scripts/pair_trading_screen_timing.py | batched-read parity test; read-only endpoint timing on a store copy that keeps file times |`. REF 15 change-control entry `CR-P03-5 (21-11-26, Main as contract coordinator)`.
- **R-P03-6 (umbrella backlog, B-i):** replace the B-i watch text with `B-i (cause found 21-11-26 by Phase 03 RESEARCH): the first /collection call recomputes every series summary when file times no longer match (28.9 s, then 5.9 s, then 0.35 s on a copy made without file times). Fix in the B-h runbook: copy the pilot data with file times kept (robocopy /COPY:DAT /DCOPY:T) or run bar_store.rebuild_summaries() once after the copy, before the first page load. Owner of the fix: Phase 02 runbook / Master Planner; Phase 03 endpoints do not read summaries.`
- **R-P03-7 (REF 17.3, second bullet "Coin list columns"; Q-P03-3 = A, owner mockup approval 2026-11-21):** replace the bullet's column list with `Coin list columns (owner mockup 2026-11-21): correlation of returns with BTC at the cm window with its 95% range as "0.88 (0.87–0.90)", 7d and 90d correlation, beta, residual volatility per day, ratio volatility vs BTC per day, bars used ("720/720"), series (source, market, quote -> conversion source); BTC's own 7d and 90d volatility shown once beside the 7d / 90d headers; the BTC row reads "reference (1.00)". The 90-day sparkline (rolling line) and the change vs 90d are in the coin drawer.` The rest of the bullet (sorting, missing last, "Co-movement with <LEG>") stays.

---

## Decisions (answered 21-11-26)

- **Q-P03-1 = A** (Main as contract coordinator, 2026-11-21): `read_usd_bars_many` added to `bar_store.py` by registry transfer (only that function and its test file; existing Phase 02 functions unchanged) plus the per-bar in-process cache; performance acceptance as Step P4 on a fresh store copy that keeps file times (`robocopy /COPY:DAT` or `cp -p`), cold < 8 s, warm `/screen` < 2 s.
- **Q-P03-2 = A** (Main, 2026-11-21): the two wording lines (`CollectionStatus.tsx:211` and `CollectionStatus.test.tsx:138`) transfer to Phase 03.
- **Q-P03-3 = A** (owner, by approving the Screen mockup as drawn, 2026-11-21): mockup columns in the list; 90-day sparkline and change vs 90d in the coin drawer (R-P03-7).
- **Q-P03-4 = A** (owner, same approval): the BTC row shows "reference (1.00)" / "reference series" from a real `is_btc_reference` flag (R-P03-1).
- **CR-CM-1 default check (owner 2026-11-20):** BTC's own 7d / 90d volatility next to the 7d / 90d correlation is kept: once as context beside the 7d / 90d list headers ("BTC vol 7d x%/day · 90d y%/day") and in the drawer (CM7, CM8, P03-29).

---

## Validate Contract

Needs PVL (21-11-26). PVL must check:

1. Every Research Finding F1-F16 is reflected in the steps, and every name, signature and path in Steps A-E, P, W and CM matches the code at `cfecd481` (`read_usd_bars(..., now=)`, `Market.listing_start`, `universe.load`, `selection.ts` null defaults, existing test ids).
2. The contract owner has applied R-P03-1 to R-P03-7 (decisions answered 21-11-26); no step edits a file outside the granted rows.
3. Step M covers every element of the approved mockup and each maps to an AC and an E2E or vitest check; the "Open in Pair view" link and the headline lane are absent by phase boundary.
4. Outlier clipping (Defaults table, D2, D6, P03-23) is complete and selection-free, and consistent with REF 17.3 after R-P03-3.
5. `MAX_POINTS` (2,000) and the retention 422 are coherent with A1, A3b and the 422 copy; the payload bound is measured in P4.
6. Step P4 limits and the store-copy rule (file times kept; never write the preview store, `my_site-pair-trading-cache` or the real cache) are executable as written; B-i handled per P5/R-P03-6.
7. E1/E2 seed-clock design (F11) gives deterministic manifest values; the narrowed Phase 01 "nothing unbuilt" test still guards what is unbuilt; K1 is asserted.
8. CR-CM-1 Step CM (CM0-CM11) is validated with the rest (co-movement word list, 80% rule, BTC reference row).
9. Exit Gate commands and baselines match Phase 02's exit numbers; the full Validate Contract (Status / Gate / Plan updates applied / Execute-agent instructions / Test gates / High-risk pack / Backlog artifacts / Known gaps / Accepted by) is then written here.

(placeholder — vc-validate-agent writes this section before EXECUTE)
