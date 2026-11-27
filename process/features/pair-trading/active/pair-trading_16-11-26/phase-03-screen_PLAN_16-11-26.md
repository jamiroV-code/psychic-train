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
**Status**: ✅ VERIFIED (owner User Confirmation 2026-11-27 "works" after the preview in the new Paper/Dusk UI; EVL PASS_WITH_CONCERNS 27-11-26 on `689dfc97`, final SHA `ffc3ee90`; EXECUTE 22-11-26 on base 3b0855dc; UI adoption O-UI-26 26-11-26; PVL 22-11-26: Gate PASS after fix cycles F1, F2)
**Phase status:** ✅ VERIFIED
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
| Axis percentile method (PVL F1-3) | The `p`-th percentile is linear interpolation between order statistics (numpy `percentile` default, `method="linear"`) over the lines that have at least one non-null value. A line whose extreme equals the axis bound is inside (not clipped). The edge boxes list clipped lines in universe order. With this method the top line stays out of the 90th percentile only when at least 11 lines are drawn. **Executor deviation (22-11-26, for the owner):** with fewer than 11 drawn lines the axis spans every line (min / max instead of the 10th / 90th percentile), so nothing is clipped; this is what D6's "5 lines plus a far line widen the axis" requires, which plain linear p90 would not give | Makes the D6 and E2E expectations exact; universe order keeps the list from reading as a value ranking (C-7) |
| Zero span (PVL F1-8) | `span_bars == 0` (for example `anchor=day&tf=1d`, or a custom instant that rounds up past the newest completed bar) answers 422 "no completed <tf> bar since the anchor yet" | Otherwise every line is a single 0 point |
| 422 order (PVL F1-8) | bad parameter, then retention, then span above `MAX_POINTS`, then zero span | With `MAX_POINTS` = 2,000 an anchor past retention at 1m, 5m or 15m also exceeds the span, so the retention message is reachable only when it is checked first |
| BTC line in `mode=btc` (PVL F1-9) | The line flagged `is_btc_reference` is exactly 0 at every bar of the BTC series (relative to itself, by construction); it is drawn as the dashed reference at 0% and labelled "BTC (reference)" | A fact of the formula, not a filled value |
| Stale and source-unavailable lines (PVL F1-9) | Drawn with their dated values (state and time in the list row), counted in `shown`; only states that draw nothing count as `unavailable` | AC-20 "last good data dated"; B5 sum |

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

Recommended: sequential, one agent per loop step, Opus for every loop step (owner: Opus only; umbrella Current Execution State); EVL by an independent tester. Cost guard not triggered. The owner confirms this before EXECUTE.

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
- [x] What was tested manually (owner preview on the PC 2026-11-27 in the new UI, ports 8150/3150 on a copy of the pilot store; earlier E3/CM11 on the store copy)
- [x] Data verified in the store (E3/CM11 figures and P4 timings; see the phase report)
- [x] Errors encountered and fixed (fix cycles 1-5, the UI cycle, review findings M1, M2, L1-L6, N1, N2 closed)
- [x] User confirmation received (2026-11-27, "works")

---

## Entry Gate

- Phases 01 and 02 are ✅ VERIFIED (Phase 02 on 21-11-26): real bars and real conversion bars are being collected on the owner's PC, and the BTC reference series exists in the store (`btc-reference` -> `bitcoin` binance-spot BTCUSDT, owner approval O-14).
- This plan's `## Validate Contract` is written (PVL 22-11-26, Gate CONDITIONAL, fix cycle F1). EXECUTE is legal only once conditions C1-C3 are met or the owner accepts the open ones; it covers the co-movement steps (CR-CM-1, Step CM) and the 21-11-26 supplement (Steps M, P, W).
- Decisions recorded 21-11-26: Q-P03-1 = A and Q-P03-2 = A (Main as contract coordinator); Q-P03-3 = A and Q-P03-4 = A answered by the owner's approval of the Screen mockup as drawn (2026-11-21, "yes, this is what I want"). R-P03-1 to R-P03-7 applied by the contract owner 22-11-26 (REF 8.3, 10, 15, 17.3, 17.4; registry; umbrella), checked by the PVL. PVL conditions C1-C3 recorded and Q-P03-5 answered (Validate Contract).
- The owner said "ENTER EXECUTE MODE" for Phase 03.
- No new source approval is needed: this phase calls no provider and adds no network source; prices come from Phase 02's store.
- A work branch `claude/pair-trading-p03-screen` from `cfecd481`. Baseline: Phase 02 exit numbers apply (pytest 4228 passed / 6 skipped / 8 deselected at `bc1c6660`; vitest 721 in 72 files; `tsc` rc 0; `build:islands` rc 0; `next build` rc 0; E2E spec set `pair-trading-screen pairs screener narrative contrast` 46 passed plus the 3 baseline failures `narrative.spec.ts:267`, `narrative.spec.ts:376`, `screener.spec.ts:59` and the known flakes `narrative.spec.ts:192`, `screener.spec.ts:79`/`:102`); API and web are unchanged since.
- Shared files received by transfer from the phase that last held them (registry transfer order).

---

## Blast Radius

Exact list: `phase-blast-radius-registry.md`, section "Phase 03". Summary:

- New: `api/analytics/pair_trading/anchors.py`, `screen.py`, `co_movement.py`; `api/models/pair_trading/screen.py`; `api/routers/pair_trading/screen.py`; `api/scripts/pair_trading_seed/screen.py`; `api/tests/pair_trading/test_anchors.py`, `test_screen*.py`, `test_co_movement*.py`, `test_seed_screen.py`; `web/components/pair-trading/screen/**`, `web/components/pair-trading/co-movement/**`; `web/islands/pair-trading-screen.svelte`, `pair-trading-co-movement.svelte`; `web/lib/pair-trading/screen-lines.ts`, `co-movement.ts`; `web/lib/api/pair-trading/screen.ts`, `co-movement.ts`; `web/lib/types/pair-trading/screen.ts`, `co-movement.ts`; vitest files for these.
- By transfer, own lines only: `api/routers/pair_trading/__init__.py` (one import, one include), `api/scripts/seed_e2e_pair_trading.py` (one call), `api/tests/pair_trading/no_verdict.py` and `test_no_verdict_contract.py` (own models and requests), `web/app/pair-trading/page.tsx` (chart, chart tab switch and controls beside the list), `web/lib/pair-trading/views.ts` and `web/components/pair-trading/SectionNav.tsx` (label "Screen"; still one view, so still no sub-navigation link), `web/islands/entry.js` (two mount exports), `web/e2e/pair-trading-screen.spec.ts`, `web/components/pair-trading/coins/CoinTable.tsx` (co-movement columns; 03 holds it before 08), `web/components/pair-trading/coin/CoinDetail.tsx` (one co-movement block mount; 03 holds it before 06 Stage 2), `web/lib/pair-trading/selection.ts` and `__tests__/selection.test.ts` (`chart` and `cm` lines only, CR-CM-1).
- Risk tier: RT4 (new public API endpoints and response schemas; `process/context/operating-instructions.md` RT table; PVL F1-1): all of RT3, `pnpm test:e2e` and an evidence pack (`vc-risk-evidence-pack`, Validate Contract "High-risk pack"). No provider call, no runtime or deploy change, no new dependency.
- Granted by transfer 21-11-26 (Q-P03-1 = A, Q-P03-2 = A; registry text R-P03-2, R-P03-5): `api/data/pair_trading/bar_store.py` (one added function `read_usd_bars_many` and its test file `api/tests/pair_trading/test_bar_store_many.py`; existing Phase 02 functions unchanged), `web/components/pair-trading/status/CollectionStatus.tsx` line 211 and `__tests__/CollectionStatus.test.tsx` line 138 (wording only).
- By shared entry R-1 (registry: each phase that adds a route adds only its own path; PVL F1-1): `api/tests/pair_trading/test_universe_router.py` `PHASE_01_PATHS`, own path lines only (`/screen` in the C2 commit, the two co-movement paths in the CM6 commit).
- Pending contract-owner text (condition C1): the "Since anchor" cell with its per-coin show / hide toggle in `CoinTable.tsx` (the registry transfer names the co-movement columns only).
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

- [x] P1. `api/data/pair_trading/bar_store.py` (by transfer, one added function, nothing existing changed): `read_usd_bars_many(coin_ids: list[str], interval, start, end, *, now=None) -> dict[str, UsdBarSeries]`. Same states, `gaps`, `first_bar`, `prov`, `conversion_gaps`, `reason` and `unavailable_since` as `read_usd_bars` for each id, built with one `identity.load_registry()`, one `sources.load()`, one `cache._connect()` for every coin file and one read per conversion series (`usdt-usd`, `usdc-usd`) shared by every coin of that quote; derived 5m/4h through `bar_derive.derive` exactly as `read_bars`; conversion through `usd_conversion.convert` (REF 8.6 rule unchanged). No fill, no carry.
  - PVL F1-5 (P1): reads no `_summary.json` and writes nothing (B-i stays out of the Screen path); `first_bar` per coin is the minimum over all of that series' files, as in `read_bars`, on the same connection; a DuckDB or OS read error on the batched query (a file replaced by the collector mid-read) retries the batch once, then re-reads only the failing coins one by one, so one bad file never fails the whole response.
- [x] P2. `api/tests/pair_trading/test_bar_store_many.py`: for each designed state (`ok`, `stale`, `source-unavailable` with `unavailable_since`, `identity-unverified`, `no-market-data-source` (also for a coin whose only verified market is on a source not approved for display: without `source_id` both readers give `no-market-data-source`; `source-not-approved` arises only from an explicit `source_id`, which `read_usd_bars_many` does not take; PVL F1-4), `not-collected-yet`, a two-bar gap, a missing conversion bar, `btc-reference` through `series_owner`, a derived 4h and 5m read, a USD, USDT and USDC coin) the result equals `read_usd_bars` field by field and frame by frame (`pd.testing.assert_frame_equal`); one test bounds the `cache._connect` calls (at most one for the coin files plus one per conversion series; an upper bound, not an exact wiring count; PVL F1-4).
- [x] P3. Result cache in `api/analytics/pair_trading/screen.py`: an in-process cache of finished responses keyed by the endpoint, its validated parameters and the newest completed bar boundary of the chosen interval (`now` floored to the `tf` step), so a response is reused only until the next bar closes; a `threading.Lock` per key makes concurrent first requests compute once (single flight). No file cache, no second copy of bars; a source state change is picked up at the next bar boundary at the latest (stated in the report). Test: two calls inside one bar compute once; a call after the boundary recomputes; a source turned `source-unavailable` shows on the next boundary.
  - PVL F1-5 (P3 validity, memory, tests): an entry is reused only while (a) the `tf` boundary is the same, (b) a store token is unchanged: the largest `st_mtime_ns` over the newest base-interval partition file of every series the entry read (coins, BTC reference, conversion series), each read source's status file (`sources.status_path`), `identity.json`, `sources.json` and the universe snapshot, and (c) the entry is younger than 300 s (a `stale_after_seconds` crossing changes no file). Reason: the collector's 1h sweep runs every 60 min, not at the bar close (`collector.py` docstring), so a boundary-only key can hide a newly written bar for up to one interval (a whole day at 1d). At most 16 entries in total, least recently used evicted, each key's lock dropped with its entry. The cache is per process (`deploy/start-api.ps1` starts one uvicorn process; with several workers each holds its own and correctness is unchanged). Tests: the cache is cleared by every API test module's autouse fixture (or keyed on `cache.CACHE_ROOT`), so two tests with the same `now` and parameters never share a response; a bar written after the first call shows in the second call inside the same boundary; a source status change shows on the next call; two concurrent first calls compute once.
- [x] P4. Timing gate `api/scripts/pair_trading_screen_timing.py` (read only; refuses unless `SCREENER_CACHE_ROOT` is set and is not the real cache root, as `seed_e2e_pair_trading._guard`): on a copy of the pilot store, made with file times kept (`robocopy /E /COPY:DAT /DCOPY:T` or `cp -rp`) from `C:/Users/jamir/AppData/Local/Temp/pt_p02preview/store` into `%TEMP%`, never writing the source, `C:/Users/jamir/Documents/my_site-pair-trading-cache` or the real cache, it calls each endpoint through FastAPI's `TestClient` in a fresh process and prints the first (cold) and the third (warm) time and the JSON size. Limits: every call, cold, under 8 s (the client timeout is 10 s); warm `/screen` (month, 1h, usd and btc) under 2 s, `/screen/co-movement?tf=1h&window=30d` under 3 s, `/screen/co-movement/grid` under 1.5 s; `/screen` at the largest allowed span (`MAX_POINTS`) under 3 MB. Numbers go in the report. A miss is fixed inside Phase 03's own files or stops the phase for the owner.
  - PVL F1-6 (P4): the time is `time.perf_counter()` around `client.get` only (app import and `TestClient` start excluded, stated in the output); one fresh process per endpoint for the cold figure; the OS file cache state is reported, not flushed; before timing the script compares `st_mtime_ns` of three sampled partition files with the source to prove the copy kept file times. If the `/screen` payload at `MAX_POINTS` passes 3 MB, values are rounded server-side to 8 decimals of a fraction (far below the 0.01% shown) and the golden tests compare at `1e-8`.
- [x] P5. B-i decision: Phase 03 records, does not fix. `/collection` is Phase 02's; the measured cause (summary self-heal after file times change) belongs to the B-h runbook: copy the pilot data with file times kept, or run `bar_store.rebuild_summaries()` once after the copy before the first page load. Proposed backlog text in the report (R-P03-6). Phase 03's endpoints do not read summaries, so B-i does not slow them; P4 includes one cold `/collection` call on the copy for the record.
- [x] P6. Run `uv run --project api pytest api/tests/pair_trading/test_bar_store_many.py api/tests/pair_trading/test_bar_store*.py -q` - green.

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
| Data-span lines (PVL F1-7): above the chart "<sources> <tf> bars, <anchor> → <newest close> UTC, in US dollars via <conversion source>"; above the list "<tf> bars, <window> = <n> returns ending <end> UTC". The words "Real data" and "(REF 17)" are mockup annotations and are not rendered | D4 (from `sources`, `anchor_resolved`, `times`, `fx_source_id`), CM7 (from the reference `WindowSpan`) | vitest D6 / CM8 text cases |
| Legend "Other coins: light grey, one line each (N)"; list header "universe order · click a header to sort" (PVL F1-7) | D3, D4 | vitest D6 |
| Mockup-only annotations: the "MOCKUP · drawn ..." banner, "Legs chosen for this mockup ...", "(second tab: scatter, see corr_display_mockup)", "13 of 73 shown (mockup crop)", the "What is real on this image" box (PVL F1-7) | not built (they describe the drawing) | E2 visible text has none of them |

PVL F1-7: the two caption rows ("Each point: close of a ... bar ..." and "Scaled by √24 ...") are proven by vitest assertions of the exact text per mode and bar size, not only by the forbidden-word check.

### Step W - Budget-table wording (owner 2026-11-21; transfer R-P03-2 granted by Q-P03-2 = A)

- [x] W1. `web/components/pair-trading/status/CollectionStatus.tsx` line 211: "no monthly allowance" becomes, per host, `no monthly limit (per-minute limit only)` when the host's `window_seconds` is 60, else `no monthly limit (only the per-<window_seconds> s limit)` (today `api.bybit.com` "(only the per-5 s limit)", `www.bitstamp.net` "(only the per-600 s limit)"). The window comes from the row's `window_seconds` (from `budget_shares.json` through `/collection`), never from a host name; it stays one line (an expression inside the existing ternary). `web/components/pair-trading/__tests__/CollectionStatus.test.tsx` line 138 becomes one line asserting both the 60 s row (`api.binance.com`, the owner's exact words) and the 5 s row (`api.bybit.com`, already in the fixture at line 56). Nothing else in either file changes (transfer R-P03-2; owner answer Q-P03-5 = B, 2026-11-22).
  - PVL F2-1: Q-P03-5 answered B by the owner on 2026-11-22 (wording above). E2 K1 asserts the 60 s wording on `api.binance.com` (the E2E reads the real `budget_shares.json`).
- [x] W2. Run `pnpm --filter web test -- CollectionStatus` - green.

### Step A - Anchor resolution (shared with Phases 04 and 08)

- [x] A1. `api/analytics/pair_trading/anchors.py`: `resolve_anchor(anchor: str | None, tf: BarInterval | None, now) -> AnchorResolved` (`instant`, `kind`, `requested`, `rounded: bool`, `tf`), pure, clock injected. `None` anchor resolves to `month` and `None` tf to `1h` (Defaults table). `bars:N` is on the clock grid of `tf`, not per coin; `N` from 1 to `MAX_POINTS`, above that 422. Accepts exactly the `selection.ts` forms (F4). Also `span_bars(resolved, now) -> int` and `retention_ok(resolved, now) -> bool` (REF 8.2 table) used by the router for the two 422s.
  - PVL F1-8: 422 order and zero span as in the Defaults table; `bars:2000` is accepted and `bars:2001` refused at every `tf`; `span_bars` counts completed bars (`now` floored to the grid). The `month` span at 15m is exactly 2,000 at 2026-11-21T20:00Z (20 x 96 + 80): accepted there, refused at 20:15Z (A3b).
- [x] A2. `baseline(series: UsdBarSeries, anchor, market: Market) -> Baseline`, `market` = the series' own `Market` (its `listing_start`, F1): `ok` with `P0` = `open_usd` at the anchor bar; `own_start` with the coin's first bar and its listing date; `anchor-not-covered` with the first collected bar time; `conversion-unavailable` when the native bar exists at the anchor and its conversion bar does not.
- [x] A3. Tests `test_anchors.py`, with `now` = Wednesday 2026-11-18 12:30 UTC and `tf` = 1h: `day` -> 2026-11-18T00:00Z; `week` -> 2026-11-16T00:00Z (a Monday); `month` -> 2026-11-01T00:00Z; `bars:6` -> 2026-11-18T06:00Z (newest completed bar opens 11:00); custom `2026-11-17T09:20:00Z` -> 10:00Z with `rounded` true; a custom instant already on the grid is unchanged; the same inputs at `tf` = 4h and 1d land on those grids; `week` on a Monday at 00:00 resolves to that instant; a future instant, `bars:0`, a malformed string and an unknown `tf` are rejected.
- [x] A3b. Also in `test_anchors.py`: `resolve_anchor(None, None, now)` is `month` at `1h` (2026-11-01T00:00Z); `bars:2001` at any `tf` is refused (`MAX_POINTS`); `span_bars` for `month` on 2026-11-18 12:30 is 1,682 at 15m (17 days x 96 + 50; allowed) and 25,230 at 1m (17 days x 1,440 + 750; refused); `retention_ok` is false for a 1m anchor 32 days back and a 15m anchor 91 days back, true for 1h two years back.
  - PVL F1-8: plus `day` at `1d` -> zero span refused; a 1m custom anchor 32 days back answers the retention message, not the span message, through the router (C4).
- [x] A4. Late start versus anchor not covered, one case each in `test_anchors.py`:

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

- [x] A5. Run `uv run --project api pytest api/tests/pair_trading/test_anchors.py -q` - green.

### Step B - Screen analytics

- [x] B1. `api/analytics/pair_trading/screen.py :: build_screen(anchor, tf, mode, narr, now) -> ScreenResult`: for every universe coin (`universe.load(now.date())`) plus `btc-reference`, one `bar_store.read_usd_bars_many(ids, tf, anchor_instant, newest_close, now=now)` call (Step P; per-coin `read_usd_bars` is too slow, F3), resolve the baseline, and produce one value per shared time (`times[0]` is the anchor instant with value 0; `times[i]` is the close time of grid bar `i`). A missing bar or a missing conversion bar is `null` at that time. Nothing is filled, carried, interpolated or set to zero. `newest_close` = `now` floored to the `tf` grid (`end` is exclusive on `ts_open`, F2). The response goes through the Step P3 cache.
- [x] B2. `mode=btc`: relative return on bars present in both the coin and the BTC reference series; a BTC gap is a gap in every line. The same-quote shortcut is used only when both native quotes are equal; otherwise both are converted.
- [x] B3. States per coin: `ok`; `own_start` flag with date (values are `null` before the coin's first bar, 0 at its first bar's open); `anchor-not-covered`; `conversion-unavailable`; `identity-unverified`; `no-market-data-source`; `not-collected-yet`; `source-unavailable` with the last good values and `unavailable_since`; `stale`; `unavailable-input` (BTC mode without the BTC series). A coin that is not drawn counts as unavailable with its reason.
  - PVL F1-9: `stale` and `source-unavailable` lines are drawn with their dated values and counted in `shown`; `own_start` lines are drawn and counted in `shown`; `anchor-not-covered`, `conversion-unavailable` at the anchor, `identity-unverified`, `no-market-data-source`, `not-collected-yet` and `unavailable-input` draw nothing and are counted in `unavailable` and `unavailable_by_state`.
- [x] B4. `list[]`: same-period coins with their latest `change` as `Sourced[float]` and the time of that value. `own_start_list[]`: late-start coins with `change`, `own_start_date` and the text key for "started after anchor: own start date, not the same period as the other coins". No position, order or label field; sorting is a plain column sort in the browser on the number the server sent.
- [x] B5. `coverage: Coverage`: `shown` (drawn lines), `hidden` (excluded by `narr`), `unavailable` (states that draw nothing), `total` = universe count; `shown + hidden + unavailable == total` is asserted.
- [x] B6. Golden-value tests `test_screen_golden.py`. Fixture (1h bars, `now` = 2026-11-18 12:30 UTC, last completed bar closes 12:00): AAA quoted in USD, BBB in USDT, CCC in USDC, BTC reference in USDT; USDT/USD and USDC/USD conversion series that differ from 1 and move. Last closes: AAA 22.00; BBB 120 with USDT close 0.999 (119.88 US dollars); CCC 45 with USDC close 1.001 (45.045); BTC 52,000 with USDT close 0.999 (51,948).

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
- [x] B7. Conversion checks in the same file: the unconverted BBB day figure (+20.000%) and the unconverted CCC BTC-relative figure (-13.462%) are asserted **not** to be returned; the same-quote shortcut (BBB against BTC, both USDT) equals the fully converted path to floating tolerance on this moving-rate fixture; CCC against BTC (USDC against USDT) goes through conversion on both sides.
- [x] B8. `test_screen_states.py`: late-start coin DDD (USD quote, listing 2026-11-17, first bar open 2.00 at 08:00, last close 2.50, week anchor) reads 0 at its own first bar, +25.000% at the end, is in `own_start_list` with date 2026-11-17, is absent from `list`, and its values before 08:00 are `null`; the two other late-start rows of A4 (same date with a `day` anchor; `at` after a mid-day anchor) behave the same way with their own first bars; every row of A4 whose result is not `own_start` reads its stated state and draws nothing; a coin with a two-bar hole has exactly two `null` points with the neighbours unchanged; one missing conversion bar mid-line is one `null` in `mode=usd`; with the anchor's USDT conversion bar missing BBB is `conversion-unavailable` in `mode=usd` and still `ok` in `mode=btc` (same quote as BTC); BTC series absent gives `unavailable-input` for every coin in `mode=btc`; no value anywhere is 0 except the anchor point.
  - PVL F1-9: "no value anywhere is 0 except the anchor point" excludes the line flagged `is_btc_reference` in `mode=btc`, which is exactly 0 at every BTC bar by construction (asserted as such).
- [x] B9. `test_screen_store_roundtrip.py`: the golden fixture is written with `bar_store.write_bars` and read back through `read_usd_bars` before the analytics run (AC-4 "written to and read back from the store").
- [x] B10. Run the touched test files - green.

### Step C - Model, router, gate lists

- [x] C1. `api/models/pair_trading/screen.py`: `ScreenResponse` with `anchor_resolved` (incl. `requested`, `rounded`, `kind`, `tf`), `tf`, `mode`, `times[]`, `lines[]: {coin_id, symbol, values[] (null = gap), state, reason, quote, source_id, market, fx_source_id, own_start: {date} | null, first_bar, unavailable_since, observed_at}` (`market` per proposed REF edit R-P03-1), `list[]`, `own_start_list[]`, `coverage`, `unavailable_by_state` (count per state name, for the counts line), `universe_as_of`, `sources`, `generated_at`. Values are fractions; the model carries no price and no dollar amount. Rows in universe order; no position, order or label field.
  - PVL F1-9: each line also carries `is_btc_reference: bool` (same meaning as on `CoMoveRow`: true only for the coin whose series is the `btc-reference` series), so the web draws the dashed BTC line from the payload, never from a hard-coded coin id. REF 10 lists main fields; the contract owner mirrors the field there (condition C1).
- [x] C2. `api/routers/pair_trading/screen.py`: `GET /api/pair-trading/screen?anchor=&tf=&mode=&narr=` (every parameter optional; defaults per the Defaults table); store reads only; server-side validation of every parameter (422 on a bad `anchor`, `tf`, `mode`, unknown narrative id, a span above `MAX_POINTS`, or an anchor older than the interval's retention, each with a plain message). `_now()` seam as `universe.py`. `api/routers/pair_trading/__init__.py`: one import and one include after `collection`.
  - PVL F1-10: validation order as the Defaults table (bad value, retention, span, zero span). The route goes into the shared R-1 paths assertion `test_universe_router.py::PHASE_01_PATHS` in the same commit (one line per new path; CM6 adds the two co-movement paths in its commit).
- [x] C3. `no_verdict.py` and `test_no_verdict_contract.py`: add `ScreenResponse` and seeded requests for both modes.
- [x] C4. Tests `test_screen_router.py`: shapes; 422 cases; `narr` changes `coverage.hidden` and the drawn set; `narr=unassigned` works; the response contains no field holding a raw price or dollar amount (schema assertion); a failed bar source leaves its coins `source-unavailable` with the date while coins on other sources are unaffected; the path list under `/api/pair-trading/` is the earlier phases' paths plus `/screen`.
- [x] C5. Run the touched test files with the three existing guard tests - green.

### Step D - Web: chart, controls, list columns

- [x] D1. `web/lib/types/pair-trading/screen.ts`, `web/lib/api/pair-trading/screen.ts` (through the Phase 01 client).
- [x] D2. `web/lib/pair-trading/screen-lines.ts`: pure mapping from the response to the island's props (one series per coin, `null` kept as a break, late-start series starting at their own first time, percent formatting) and the axis geometry of the Defaults table: y range from the 10th / 90th percentiles of line minima / maxima, widened for 0, BTC and the chosen legs, rounded out to 5%; the list of clipped lines per edge with their extreme and latest values copied from the response. No arithmetic on values beyond multiplying a fraction by 100 for display and comparing values with the axis bounds.
- [x] D3. `web/islands/pair-trading-screen.svelte` (LayerChart `Chart` + `Spline` with `defined`, as `simple-lines.svelte` but a new file) and one mount export `mountPairTradingScreen` in `web/islands/entry.js`: percent axis, UTC time axis, a zero line, a marker labelled "anchor 0%" at the anchor, breaks at `null`, line styles per the Defaults table (BTC dark dashed with "BTC (reference)" and its latest value at the line end; long and short legs in leg colours labelled "SYM long" / "SYM short" with latest value; others light grey; late-start dotted with a start marker), clipped lines drawn to the edge and listed in an edge box "Clipped at the top (axis stops at +15%): peak / end". Exposes its series on `data-series` (JSON of coin id and value array) for the E2E break check. `role="img"` with a text summary. Colour carries identity only; no red or green meaning.
- [x] D4. `web/components/pair-trading/screen/**`: chart tabs "Returns since anchor" / "Co-movement with BTC" (CM7); interval buttons `1m 15m 1h 4h 1d` (default `1h`); anchor buttons Today / This week / This month (default) / Last N bars (number input) / Custom date and time (UTC input, never "picker"); mode US dollars (default) / Relative to BTC; all through `usePairSelection()`, defaults not written to the URL; the resolved anchor printed ("= 2026-11-01 00:00 UTC"), with a note when a custom time was rounded; header lines from `coverage`, `sources` and `universe_as_of` ("Screen · 73 coins · coin list of 2026-11-16 ..."); the counts line "Drawn N · hidden by narrative filter N · unavailable N (reasons) = total" from `coverage` and `unavailable_by_state`, plus the number of lines hidden by the per-coin toggles (view state); per-coin show / hide; the mode-specific caption ("Each point: close of a 1h bar in US dollars ÷ open of the anchor bar − 1. A gap breaks the line; it is never filled."); the "Since anchor" sortable number column added to the Phase 01 coin list; a separate "Started after anchor" list with each coin's own start date and the sentence from B4; an "Unavailable" list with each coin's stated reason; per-line source, market and age available from the list row. The 422 messages are shown in plain words. No "Open in Pair view" link and no headline element (phase boundaries).
  - PVL F1-11: the Screen sends `/screen` and `/screen/co-movement` only the narrative ids present in the universe's `narratives[]` (the set `CoinTable` already filters to), so a stale id in the URL gives the coin list's note, not a chart 422. The per-coin show / hide toggle sits in the "Since anchor" cell of the coin list (own lines in `CoinTable.tsx` after condition C1) and in the chart's line list; hiding a coin removes its line, raises the "hidden by you" count and never changes `coverage`. The clipped-line boxes list lines in universe order.
- [x] D5. `web/app/pair-trading/page.tsx`: chart, tabs and controls above the list as in the mockup. `views.ts` and `SectionNav.tsx`: label "Screen"; no link is added.
- [x] D6. Vitest: `screen-lines` mapping (null kept, late start offset, no fill); axis geometry (a fixture with 20 lines inside ±10% and one at +240% gives an axis ending at the next 5% above the 90th percentile, the +240% line is clipped and listed with its peak and end; a chosen leg outside the bulk widens the axis instead of being clipped; 0 and the whole BTC line are always inside; with every line inside nothing is listed); defaults (no `anchor`/`tf` in the URL renders This month and 1h selected and writes nothing to the URL); render branches (same-period, late start, `anchor-not-covered`, `conversion-unavailable`, `identity-unverified`, `no-market-data-source`, source unavailable since, stale, BTC series missing, API error keeps the last data with a dated note, 422 span and retention messages); the two lists never mix; sorting changes order only; rendered-copy check against the forbidden word list; mutation-check each distinct render branch once.
  - PVL F1-11: plus: the exact caption text per mode; a line whose extreme equals the axis bound is not clipped; with 11 bulk lines and one far line that line is clipped, with 5 lines and the same far line the axis widens instead (percentile rule as defined); the per-coin toggle changes the drawn set and the toggle count only; in `mode=btc` the BTC line is the dashed line at 0%; a `stale` and a `source-unavailable` line are drawn with their date.
- [x] D7. Run `pnpm --filter web test` for the touched files, `pnpm --filter web exec tsc --noEmit --incremental false`, `cd web && pnpm build:islands` - green.

### Step D2 - CoinGecko attribution (owner 19-11-26; REF 16.4, terms 4.3)

- [x] CG1. `web/components/pair-trading/CoinGeckoAttribution.tsx`: the text "Powered by CoinGecko" linked to https://www.coingecko.com (opens in a new tab, `rel="noopener noreferrer"`), neutral styling; one mount line in `web/app/pair-trading/layout.tsx` (by transfer) so the Screen view, the coin drawer and every later view carry it. The Phase 01 coin list already shows CoinGecko-sourced universe fields, so the mount does not wait for a CoinGecko row of this phase.
- [x] CG2. Tests: `web/components/pair-trading/__tests__/CoinGeckoAttribution.test.tsx` (text, link target, one instance per page); an assertion in `pair-trading-screen.spec.ts` that the attribution text and link are visible on `/pair-trading`.

### Step CM - Co-movement with BTC (owner 2026-11-20; CR-CM-1, REF 17)

Formulas, windows, coverage rule, display and wording are REF 17; do not restate them differently.

- [x] CM0. RESEARCH (inside Step 0): confirm the 1h, 4h and 1d `btc-reference` bars cover 90 days on the owner's PC; read the coin list's current `CoinTable.tsx` and `CoinDetail.tsx` to place the columns and the block with own lines only; check every planned field, enum and copy string against REF 13 including the co-movement word list.
- [x] CM1. `web/lib/pair-trading/selection.ts` (CR-CM-1, own lines): `chart` (`returns` default, `co-movement`) and `cm` (`<tf>-<window>`, default `1h-30d`, `1d-7d` refused with a visible note, unknown values dropped with a note); cases added to `selection.test.ts`.
- [x] CM2. `api/analytics/pair_trading/co_movement.py`: `co_movement_stats(r_coin, r_ref, bars_per_day) -> CoMoveStats` (pure), `paired_log_returns(series_a, series_b) -> (ra, rb, bars_used)` (log returns of `close_usd`, a return only where both bars and both conversion bars exist, pairwise deletion, never filled), `coverage_ok(bars_used, bars_expected)` (`bars_used >= ceil(0.8 * bars_expected)`), `build_co_movement(tf, window, narr, with_symbol, now) -> CoMoveResult` and `build_co_movement_grid(symbol, now)`. Ratio volatility may use native prices only when coin and BTC share a quote; correlation, beta and residual volatility always use converted returns. The OLS intercept stays internal.
  - PVL F1-12: the window ends at the close of the newest completed `btc-reference` bar at `tf` (never later than `now` floored to `tf`); `WindowSpan.end` and the list caption state it. Reason: the collector writes a 1h bar up to 60 min after it closes, so a window ending at the clock would read 719/720 for most coins most of the time, and the E2E manifest values would move with the test clock. The window holds `bars_expected` returns, so it reads `bars_expected + 1` closes (one lead-in bar). `coverage_ok` uses integers: `bars_used * 5 >= bars_expected * 4`. `r` is clamped to [-1, 1] before `atanh` and `1 - r^2` to >= 0; `|r| = 1` gives the range (r, r).
- [x] CM3. Golden values `test_co_movement_golden.py` on a six-return fixture (closes built from these log returns; expected values held as hand-worked fractions in comments, not as code output). BTC `r_b` = 0.010, -0.020, 0.030, 0.000, -0.010, 0.020; coin C `r_c` = 0.025, -0.035, 0.050, 0.010, -0.030, 0.040; coin S `r_s` = 0.005, -0.010, 0.020, -0.005, 0.000, 0.010; 1h bars (√24).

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
- [x] CM4. `test_co_movement_coverage.py`: 1h x 30d with 576 of 720 returns gives a value, 575 of 720 (79.86%) gives `not-enough-history` with 575, 720 and the first bar; 1h x 7d 135 of 168 gives a value, 134 does not; a two-bar hole removes exactly three returns from `bars_used` and nothing is filled (the rolling line has `null` there, never 0); a coin listed inside the window has fewer returns and no borrowed values; `tf=1d&window=7d` is refused; no `btc-reference` bars gives `unavailable-input` on every row naming the BTC series; no conversion bars at all for a quote gives `conversion-unavailable`, some missing conversion bars only lower `bars_used`.
- [x] CM5. `test_co_movement_usd.py`: a USDT coin with a moving USDT/USD rate: the correlation and beta from converted returns differ from the native ones and the converted values are returned; the same-quote ratio volatility equals the fully converted path to float tolerance; a USDC coin against the USDT BTC series is converted on both sides.
- [x] CM6. Models in `api/models/pair_trading/screen.py`: `CorrValue`, `WindowSpan`, `CoMoveRow`, `CoMoveResponse`, `CoMoveGridResponse` (REF 17.4), plus `market` and `is_btc_reference: bool` on `CoMoveRow` (R-P03-1; Q-P03-4 = A: true for the row whose series is the `btc-reference` series; its values are computed as for any coin: correlation 1, beta 1, residual and ratio volatility 0, and stay in the payload); `reference.btc_vol_per_day` for 7d and 90d as REF 17.4; no position, order, label or verdict field. `build_co_movement` reads every coin once at the chosen `tf` over 90 days plus the rolling line's lead-in (one `read_usd_bars_many` call, Step P) and slices 7d / 30d / 90d from it; `build_co_movement_grid` reads one coin and BTC at 1h (4h is derived from the same 1h read) and 1d. Router in `api/routers/pair_trading/screen.py`: `GET /screen/co-movement?tf=&window=&narr=&with=` and `GET /screen/co-movement/grid?symbol=`; 422 and 404 as REF 17.4; both through the Step P3 cache. Gate lists: the three models and seeded requests in `no_verdict.py` and `test_no_verdict_contract.py`, with the co-movement word list; a planted "rank", "confidence" or "decoupling" label must turn the gate red. `test_co_movement_router.py`: shapes, validation, `with=` adds `corr_with_leg`, `narr` changes `coverage`, a failed bar source marks only its coins, exactly one row has `is_btc_reference` true (the `bitcoin` row), `reference.btc_vol_per_day` carries 7d and 90d values, the path list is the earlier paths plus these two.
- [x] CM7. Web: `web/lib/types/pair-trading/co-movement.ts`, `web/lib/api/pair-trading/co-movement.ts`, `web/lib/pair-trading/co-movement.ts` (pure: sort on server numbers with rows without a value last in both directions, brushing filter of a rectangle in data space, sparkline geometry on the shared -0.2..1.0 scale with breaks at `null`); `web/islands/pair-trading-co-movement.svelte` (scatter per REF 17.3 and `references/co-movement-mockup_20-11-26.svg`: neutral dots, leg colours only for the chosen legs, no threshold lines, log y, brushing, `role="img"` summary) with one mount export `mountPairTradingCoMovement` in `entry.js`; `web/components/pair-trading/co-movement/**`: chart tab switch through `chart`, bar size and window control through `cm` showing each option's expected bar count; coin-list columns as the approved Screen mockup (Q-P03-3 = A): "Corr. of returns with BTC, 30d (95% range)" as `0.88 (0.87–0.90)`, "7d", "90d", "Beta", "Residual vol per day", "Ratio vol vs BTC per day", "Bars used" (`720/720`), "Series (quote → USD)" (`Binance spot SOLUSDT → Kraken USDT/USD`, from `source_id`, `market`, `fx_source_id` labels); BTC's own volatility shown once as context beside the 7d / 90d headers ("BTC vol 7d x%/day · 90d y%/day", from `reference.btc_vol_per_day`; its state phrase when missing; CR-CM-1 default); a state cell reads its phrase with bars used and needed and the first stored bar ("not enough history, 1376/2160 returns (needs 1,728 = 80%); first stored 1h bar 2026-09-24 11:00 UTC"); the BTC row (`is_btc_reference`, Q-P03-4 = A) reads "reference (1.00)" in the correlation cell, beta 1.00, "reference series" in the residual and ratio volatility cells; "Co-movement with <LEG>" column once a leg is chosen; caption "Scaled by √24 for 1h bars. Past data only; not a forecast."; drawer block with the 3 x 3 grid, the 90-day sparkline (rolling 30-day line with gaps), the change vs 90d, BTC's own 7d and 90d volatility next to the 7d and 90d values; own lines in `CoinTable.tsx` (columns) and `CoinDetail.tsx` (one block mount); `page.tsx` tab switch. The columns read `/screen/co-movement` at the `cm` value whichever chart tab is open.
  - PVL F1-13: the co-movement fetches in `CoinTable.tsx` and `CoinDetail.tsx` are optional injected props with the real client as default (the Phase 02 `fetchCollection` pattern, its E11); a failed or absent fetch renders the named state, never an unhandled rejection, so Phase 01's `CoinTable.test.tsx` and `SectionShell.test.tsx` pass unchanged (they inject only the universe and identity fetches).
- [x] CM8. Vitest `co-movement.test.ts` and `co-movement*.test.tsx`: sort changes order only and keeps rows without a value last in both directions with the caption count; brushing filters the list and Clear restores it; the sparkline breaks at `null`; cells have the same class whatever the value (no colour by value); the 95% range bar spans `low..high`; each state renders its phrase with bars used and expected; the 1d x 7d cell reads "not shown"; the list header shows BTC's own volatility once beside the 7d / 90d columns ("BTC vol 7d x%/day · 90d y%/day") from `reference.btc_vol_per_day`, and reads the state phrase when the reference is missing (never 0); the BTC row (`is_btc_reference`) reads "reference (1.00)" and "reference series" in the two volatility cells; the drawer shows the sparkline and change vs 90d; rendered copy has no word from REF 13 or the co-movement list; mutation-check each render branch once.
- [x] CM9. Seeder: `pair_trading_seed/screen.py` writes a 30-day 1h fixture through the real writers with an `ok` coin whose manifest values are hand-computed, a coin at 575 of 720 (`not-enough-history`), a gapped coin, a USDT coin with a moving rate, and `check()` fails naming any missing co-movement state (`test_seed_screen.py`).
  - PVL F1-14: the co-movement fixture holds 120 days plus one bar of 1h bars for the BTC reference, the manifest coin and the other drawn coins, so the 90d values, the change vs 90d and the 90-day rolling line (90 daily points of a 30-day window) exist; the grid coin also gets 91 1d bars; the `not-enough-history` coin has exactly 575 of 720 returns in the 30-day window ending at the newest seeded BTC bar. One write per series, merged with E1's span.
- [x] CM10. E2E in `pair-trading-screen.spec.ts`: switching to "Co-movement with BTC" updates `chart` in the URL and survives reload; changing `cm` updates the columns and the scatter; the manifest coin's correlation, 95% range and beta are shown; the list header shows "BTC vol 7d … · 90d …" with the manifest's BTC volatility values; the BTC row reads "reference (1.00)"; the `not-enough-history` coin is listed below the plot as not drawn and sits last in the sorted column; choosing a leg from a row button sets `long` or `short` in the URL, adds the "Co-movement with <LEG>" column and colours that dot; opening the drawer shows the 3 x 3 grid, the sparkline and the change vs 90d; no forbidden word is visible.
  - PVL F1-15: the BTC row ("reference (1.00)") is asserted in the E2E only if the seeded universe holds the coin whose series is the `btc-reference` series (E1 note: it does not); then it is proven by vitest CM8 and `test_co_movement_router.py`, and the report says so. "No forbidden word" uses the E2E `FORBIDDEN_WORDS` plus the REF 13 co-movement list (decoupl, decorrelat, alpha, opportunit, strong, weak, "will move", "likely"; "Past data only; not a forecast." is the one allowed "forecast"), case-insensitive, `[data-source-text]` removed.
- [x] CM11. Run the touched test files, `pnpm --filter web exec tsc --noEmit --incremental false`, `cd web && pnpm build:islands` - green. Owner-PC check: open the tab on the real store at `1h-30d`, record three coins' values, bars used and sources in the report.

### Step E - Seeder and E2E

- [x] E1. `api/scripts/pair_trading_seed/screen.py` (`seed`, `check`) and one explicit call in `seed_e2e_pair_trading.py`: extends the Phase 02 seed through the real writers and runs the real `build_screen`. Clock (F11): the E2E API uses the wall clock, so the seeder writes 1h bars from 00:00 UTC on the first day of the previous month up to the seed run's newest completed hour (and 1m bars for the last 2 days), so `day`, `week` and `month` have an anchor bar whenever the test runs on the seed day; the manifest's hand-computed values use a custom anchor instant inside the seeded range and the newest seeded bar, so they do not move with the test clock (a later hour without seeded bars is an honest end of line, not a value change). `check()` fails naming any missing designed state: same-period coins in USD, USDT and USDC quotes, a late-start coin, a gapped coin, an `anchor-not-covered` coin with listing unknown, a `conversion-unavailable` coin, an `identity-unverified` coin, a `no-market-data-source` coin, a clipped outlier coin (a line far above the bulk), and hand-computed manifest values for one coin in each mode. Test `test_seed_screen.py` proves `check()` fails when a state is removed.
  - PVL F1-14 (fixture universe and shared series; required outcome, the route is recorded in the report):
    - Lines: at least 12 drawn lines in `mode=usd` at the manifest anchor (the percentile rule clips the top line only with 11 or more lines; Phase 01's 8-coin fixture draws at most 5). The Phase 03 seed rewrites the E2E snapshot as Phase 01's `ROWS` (imported read-only) plus its own rows through `universe_store.write_snapshot`, and adds identity rows for its coins with the atomic writer the Phase 02 seed uses. Its coins follow Phase 01's rules: no collision with the screener watchlist (`BTC`, `ETH`, `THIN`), the narrative perps or the pairs fixture symbols; no REF 13 or co-movement word in a name; kept by the real class rules; none in the `memecoins` narrative or Unassigned, so `narrative_count` and `unassigned_count` stay as they are.
    - Phase 01 facts: the Phase 03 call line in the runner also refreshes `facts["universe"]["count"]` and `facts["universe"]["coins"]` from the real `/universe` analytics after the extension; `check()` fails if `narrative_count`, `unassigned_count`, `parity_match` or a Phase 01 designed state changed. Phase 01's E2E tests pass unchanged apart from the E2 narrowing; the narrative, screener and contrast specs show no failure beyond baseline, else stop and ask Main.
    - BTC: `bitcoin` is not added (screener watchlist symbol); `btc-reference` keeps its own folder in the E2E store (Phase 02 seed; REF 8.3 rule for a reference without a matching coin series) and the Phase 03 seed extends it to the full span, so `mode=btc` and the BTC volatility context run in the E2E; the dashed BTC line and the "reference (1.00)" row are proven by vitest and pytest (C1 and CM10 notes).
    - Shared series: the Phase 03 seed never rewrites a bar the Phase 02 seed wrote (it skips every `ts_open` already stored in `usdt-usd`, `usdc-usd`, `btc-reference` and the Phase 02 coins), so the SHIB 1m two-bar hole and the missing USDT 1m bar stay; it calls no `sources.record_status` (Phase 02 fix `37ab11ee`: a recorded status turned `binance-usdm` stale and broke the Phase 01 status test).
    - K1 and every E2E figure read facts written by the Phase 03 seed after all its writes (it re-runs `build_collection` for K1), never Phase 02's `collection` facts, which were taken before Phase 03's writes.
- [x] E2. `web/e2e/pair-trading-screen.spec.ts` (added scenarios; Phase 01's stay, with one narrowed): the Phase 01 test "nothing unbuilt is shown" is narrowed to what is still unbuilt (no ratio, headline, supply or conditions element; no `pt-section-nav`; no "Open in Pair view" link) and no longer forbids the chart's `svg`/`canvas`, `pt-chart*` or headings (F8). New: with no query, the page shows This month, 1h, US dollars, "Returns since anchor" and no leg chosen, and the URL has no `anchor`/`tf`/`mode`; each anchor choice updates the URL and the printed anchor time; the manifest coin's listed percent equals the hand-computed value in both modes; the late-start coin is in the "Started after anchor" list with its date and sentence and not in the main list; the `anchor-not-covered` coin is in the "Unavailable" list and is not called a late listing; the gapped line has a break (asserted on the island's `data-series`); the outlier coin is named in the edge box with its peak and end; choosing a long and a short leg from the row buttons labels and colours those two lines; counts add up to the universe total and change with the narrative filter; reload keeps anchor, timeframe and mode; no raw price appears on the chart; "Powered by CoinGecko" is visible once with its link; K1 (Phase 02 hand-off): the status panel, once opened, shows the collection block with a bar source, a gap count, the conversion coverage and, if W1 landed, "no monthly limit (per-minute limit only)"; still no sub-navigation link, no ratio, headline, supply or conditions element; visible text has no forbidden word.
  - PVL F1-15: K1 asserts the W1 wording without a condition (W1 is a required step; text per Q-P03-5). The visible-text word check includes the CM10 co-movement list. New: hiding one coin with its toggle removes it from `data-series` and the counts line names it as hidden by you (P03-30).
- [x] E3. Owner-PC check on real data: open the Screen view on the real store, each anchor type once in both modes, and record the counts and three coins' figures with their sources in the report.
- [x] E4. Full gates once (Exit Gate).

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
| P03-22 (mockup line styles) | BTC is dark dashed and labelled "BTC (reference)" (at 0% in `mode=btc`); chosen legs are coloured and labelled with their latest value; other lines are light grey; no colour means up or down | vitest D6; E2E E2 (legs; the BTC line per the E1 note) |
| P03-23 (owner 2026-11-21, outliers) | The axis is scaled to the bulk of coins; every line outside it is clipped at the edge and listed there with its peak and latest value; none is chosen as notable | vitest D6 axis cases; E2E outlier coin |
| P03-24 (mockup list columns, Q-P03-3 = A) | The coin list shows the mockup's columns with server numbers; "Series" names source, market and conversion source; the 90-day sparkline and change vs 90d are in the drawer | vitest CM8; E2E CM10 |
| P03-25 (Q-P03-4 = A) | The BTC row shows "reference (1.00)" and "reference series" from the `is_btc_reference` flag; the computed values stay in the payload; no invented value | vitest CM8; `test_co_movement_router.py` |
| P03-26 (performance, F3) | On a copy of the pilot store every Screen endpoint answers within the Step P4 limits, cold under 8 s; the batched reader returns exactly what `read_usd_bars` returns for every designed state | `test_bar_store_many.py`; P4 timing output in the report |
| P03-27 (owner wording 2026-11-21; R-P03-2) | The budget table reads "no monthly limit (per-minute limit only)" | `CollectionStatus.test.tsx`; E2E K1 |
| P03-28 (Phase 02 K1) | The status panel shows the collection block with a bar source, a gap count and the conversion coverage | E2E E2 |
| P03-29 (CR-CM-1 default, owner 2026-11-20) | BTC's own 7d and 90d volatility per day is shown once as context beside the 7d / 90d list headers and in the drawer, or its named missing state | vitest CM8; E2E CM10; `test_co_movement_router.py` |
| P03-30 (SPEC outcome 11; PVL F1-11) | Each coin can be hidden and shown again; the counts line states the coins hidden this way apart from the narrative filter; `coverage` is unchanged | vitest D6; E2E E2 |

---

## Exit Gate

Run once, after the last edit, from the repo root (RT4: all of RT3, Playwright and the evidence pack). `<base>` is the commit Main records as the EXECUTE base (the Phase 03 PVL commit or a process-only successor; API and web code equal `cfecd481`).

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

cd web && SCREENER_REFRESH_WORKER=0 pnpm test:e2e pair-trading-screen pairs screener narrative contrast
# Expected (the Phase 02 baseline spec set; no `--`, which ran the whole suite in Phase 02 H4 and pulled in the
# environmental daily-data-gap ENOENT): Phase 02's 46 passed plus this phase's new tests; only the baseline failures
# narrative.spec.ts:267, narrative.spec.ts:376, screener.spec.ts:59 (known flakes narrative.spec.ts:192,
# screener.spec.ts:79/:102 re-run once alone); pairs.spec.ts and the screener spec unmodified

SCREENER_CACHE_ROOT=<copy of the pilot store, file times kept> uv run --project api python -m api.scripts.pair_trading_screen_timing
# Expected: every Step P4 limit met; output pasted in the report

git diff --stat <base>..HEAD -- web/islands/simple-lines.svelte web/components/screener web/app/screener api/analytics/screener_board.py api/models/screener.py api/routers/screener.py api/data/ccxt_adapter.py api/data/cache.py api/data/freshness.py api/data/refresh_worker.py api/routers/pairs.py api/models/pairs.py api/analytics/cointegration api/data/pairs_universe.json api/data/pairs_universe.py web/app/pairs web/components/pairs web/lib/api/pairs.ts web/lib/types/pairs.ts web/e2e/pairs.spec.ts api/analytics/attention api/data/attention api/data/discovery.json api/data/attention_narratives.json api/data/attention_universe.json api/routers/discovery.py api/models/discovery.py web/app/narrative api/tests/analytics/test_no_verdict_symbols.py api/tests/routers/test_screener_no_verdict_contract.py api/tests/analytics/test_no_narrative_verdict_fields.py api/scripts/seed_e2e_cache.py api/scripts/seed_e2e_equities.py api/data/perp api/analytics/perp api/routers/perp.py api/scripts/collect_perp.py web/app/perp .github .gitignore CLAUDE.md AGENTS.md process/context process/MASTER-PLAN.md process/development-protocols deploy api/pyproject.toml api/uv.lock web/package.json process/general-plans/active/pair-trading_16-11-26 api/main.py web/components/shell/AppNav.tsx web/playwright.config.ts api/models/pair_trading/common.py api/models/pair_trading/events.py api/models/pair_trading/universe.py api/models/pair_trading/collection.py web/lib/types/pair-trading/common.ts api/analytics/pair_trading/collection.py api/routers/pair_trading/collection.py api/data/pair_trading/sources.json api/data/pair_trading/identity.json api/data/pair_trading/collector.py api/data/pair_trading/collector_jobs.py api/data/pair_trading/budget.py api/data/pair_trading/budget_shares.json api/data/pair_trading/usd_conversion.py api/data/pair_trading/bar_derive.py api/scripts/pair_trading_seed/universe.py api/scripts/pair_trading_seed/collection.py web/components/pair-trading/SelectionBar.tsx web/components/pair-trading/status/SectionStatus.tsx
# Expected: empty

git diff <base>..HEAD -- api/data/pair_trading/bar_store.py
# Expected: only the added read_usd_bars_many (R-P03-5)

git diff <base>..HEAD -- web/components/pair-trading/status/CollectionStatus.tsx web/components/pair-trading/__tests__/CollectionStatus.test.tsx
# Expected: only the wording lines (R-P03-2)

git diff <base>..HEAD -- web/lib/pair-trading/selection.ts
# Expected: only the `chart` and `cm` lines (CR-CM-1)

git diff <base>..HEAD -- api/tests/pair_trading/test_universe_router.py web/components/pair-trading/coins/CoinTable.tsx web/components/pair-trading/coin/CoinDetail.tsx api/scripts/seed_e2e_pair_trading.py
# Expected: test_universe_router.py only the three new PHASE_01_PATHS entries (R-1); CoinTable.tsx the Since-anchor
# cell with its toggle (after condition C1) and the co-movement columns; CoinDetail.tsx one block mount; the runner
# the Phase 03 call and its facts line

git status --porcelain web/e2e/.pair-trading-manifest.json
# Expected: "??" (generated, never staged)

git diff --check <base>..HEAD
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
- [x] 4. PVL — done 22-11-26 (P03Validate, Opus): Gate CONDITIONAL after F1; fix cycle F2 closed C1-C3 and Q-P03-5 = B: Gate PASS (3b0855dc); owner ENTER EXECUTE MODE 22-11-26
- [x] 5. EXECUTE — done 22-11-26 (P03Execute, Opus): all checklist items, per-step gates and the Exit Gate; see Execution Record and the phase report
- [x] 6. EVL — done 27-11-26 (P03EVL, Opus, independent): PASS_WITH_CONCERNS on `689dfc97`, final SHA `ffc3ee90`; see the EVL section below
- [x] 7. UPDATE PROCESS — done 27-11-26: phase report written (`phase-03-screen_REPORT_16-11-26.md`), umbrella and registry updated, owner User Confirmation 2026-11-27 recorded; commit by Main; STOP for the owner

**Validate-contract required before execute.** If step 4 (PVL) is unchecked or `## Validate Contract`
reads "(placeholder — vc-validate-agent writes this section before EXECUTE)", the orchestrator must
spawn vc-validate-agent first. A partial contract missing Plan updates applied / Execute-agent
instructions / Test gates is treated as a placeholder. This program is supervised: a written contract
is still not permission to execute.

---

## Touchpoints

- Created: the Phase 03 rows of `phase-blast-radius-registry.md` (listed under Blast Radius above).
- Edited by transfer, own lines only: `api/routers/pair_trading/__init__.py`, `api/scripts/seed_e2e_pair_trading.py`, `api/tests/pair_trading/no_verdict.py`, `test_no_verdict_contract.py`, `web/app/pair-trading/page.tsx`, `web/app/pair-trading/layout.tsx` (one attribution mount), `web/lib/pair-trading/views.ts`, `web/components/pair-trading/SectionNav.tsx`, `web/islands/entry.js`, `web/e2e/pair-trading-screen.spec.ts`, `web/components/pair-trading/coins/CoinTable.tsx`, `web/components/pair-trading/coin/CoinDetail.tsx`, `web/lib/pair-trading/selection.ts` and its test (`chart`, `cm`), `api/data/pair_trading/bar_store.py` (one added function, R-P03-5, granted and applied 22-11-26), `CollectionStatus.tsx` / its test (wording, R-P03-2, applied 22-11-26), and by shared entry R-1 the `PHASE_01_PATHS` lines of `api/tests/pair_trading/test_universe_router.py` (PVL F1-1).
- Registry rows (R-P03-5, applied 22-11-26): `api/tests/pair_trading/test_bar_store_many.py`, `api/scripts/pair_trading_screen_timing.py`.
- Read only: existing functions of `api/data/pair_trading/bar_store.py`, `usd_conversion.py`, `identity.py`, `universe.py`; `api/models/pair_trading/common.py`, `universe.py`; `simple-lines.svelte` for the island pattern; `web/lib/api/pair-trading/client.ts`.

---

## Public Contracts

- New: `GET /api/pair-trading/screen` (all parameters optional; defaults month / 1h / usd), `/screen/co-movement`, `/screen/co-movement/grid`; `anchors.resolve_anchor`, `anchors.span_bars`, `anchors.retention_ok` and `anchors.baseline`, read by Phases 04 and 08; `co_movement.py` (`co_movement_stats`, `paired_log_returns`, `coverage_ok`), read by Phase 04; `bar_store.read_usd_bars_many` (R-P03-5), read by Phases 04 and 08; selection parameters `chart`, `cm`; the Screen view on `/pair-trading`; island mount exports `mountPairTradingScreen`, `mountPairTradingCoMovement`.
- Unchanged: every existing route, response and page; the screener and its own chart; `/pairs`; `/collection`; `common.py`; every existing `bar_store.py` function; `selection.ts` apart from `chart` and `cm`; the Phase 01 coin list and status panel behaviour (the budget-table wording aside, R-P03-2).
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
- Last completed step: UPDATE PROCESS (27-11-26); Phase 03 ✅ VERIFIED (owner User Confirmation 2026-11-27); code final `ffc3ee90` on `claude/pair-trading-p03-screen` (API certified `689dfc97`), base 3b0855dc
- Validate-contract status: PASS (22-11-26, fix cycles F1 and F2)
- Supporting context files loaded: the umbrella plan; `pair-trading-contracts_REF_16-11-26.md`; `phase-blast-radius-registry.md`; the Phase 01 plan; the frozen SPEC. To load at RESEARCH: `process/context/all-context.md`, `architecture.md`, `operating-instructions.md`, `north-star.md`, `decisions.md`, `tests/all-tests.md`, the Phase 01 and Phase 02 reports
- Execute anchor: `process/features/pair-trading/active/pair-trading_16-11-26/phase-03-screen_PLAN_16-11-26.md`
- Supporting phase files: `process/features/pair-trading/active/pair-trading_16-11-26/pair-trading-contracts_REF_16-11-26.md`, `process/features/pair-trading/active/pair-trading_16-11-26/phase-blast-radius-registry.md`, `process/features/pair-trading/active/pair-trading_16-11-26/pair-trading-umbrella_PLAN_16-11-26.md`
- Contract questions: CR-PT-03-1 answered and applied 16-11-26; CR-CM-1 applied 20-11-26 (Step CM, P03-14 to P03-19). Q-P03-1 to Q-P03-4 answered 21-11-26 (section "Decisions"); edits R-P03-1 to R-P03-7 applied by the contract owner 22-11-26; C1 and Q-P03-5 (= B) closed 22-11-26. None open.
- Next step: none in this phase. Program next: **Phase 06 Stage 1** (on a branch from Phase 03's head; baseline = the Phase 03 EVL numbers; its PVL refresh and owner items first), then Phase 04. Report: phase-03-screen_REPORT_16-11-26.md.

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

Status: PASS (fix cycle F2, 22-11-26; was CONDITIONAL after F1)
Date: 22-11-26
date: 2026-11-22
generated-by: inner-pvl: phase-03 (worker P03Validate, Opus; independent of the RESEARCH / PLAN-SUPPLEMENT author)

**TL;DR:** The plan is sound and, after fix cycle F1 (sixteen plan-text fixes inside Phase 03's own sections, marked "PVL F1-n" above), executable against the real Phase 01/02 code. Every owner decision and mockup element maps to a step, a test and an acceptance row; the golden tables were recomputed by hand and are right; contracts match REF 7, 10 and 17 after R-P03-1..7. F1 left three conditions (C1 contract-owner text for the "Since anchor" cell and `is_btc_reference` on `/screen` lines; C2 owner question Q-P03-5 on the budget wording; C3 the EXECUTE base and baseline). Fix cycle F2 (22-11-26, below) found all three closed and applied the owner's Q-P03-5 = B wording to Step W: Gate PASS.

### PVL re-check 22-11-26 (fix cycle F2; worker P03Validate, Opus; HEAD `c392bad6`; plan text only: this section and Step W)

| Condition | Check | Result | Evidence |
|---|---|---|---|
| C1 (a) | `CoinTable.tsx` transfer covers the "Since anchor" cell and per-coin toggle | closed | `c392bad6`: registry shared-entry row (line 65) "03 (the "Since anchor" cell with its per-coin show/hide toggle, SPEC outcome 11 ...; the co-movement columns and the "Co-movement with <LEG>" column ...)", Phase 03 "by transfer" row (line 133); REF 3 row (line 95); REF 15 entry (line 700) |
| C1 (b) | REF 10 `/screen` `lines[]` has `is_btc_reference` | closed | REF line 466: `lines[]` ends `..., observed_at, is_btc_reference}` with the same meaning as `CoMoveRow` (17.4) |
| C2 | Owner answer Q-P03-5 | closed: B (owner 2026-11-22) | Step W1 rewritten (F2-1): 60 s hosts read "no monthly limit (per-minute limit only)"; others "no monthly limit (only the per-<window_seconds> s limit)" from the row's `window_seconds` (`budget_shares.json:7,17,27,37`); one line in each file, test asserts the 60 s and the 5 s row on line 138 (fixture `CollectionStatus.test.tsx:54,56`) |
| C3 | EXECUTE base and baseline | closed | base `c392bad6` (or the commit recording this re-check); at HEAD `c392bad6` `git diff --name-only 1cab2dac..HEAD -- api web deploy` and `git diff --name-only bc1c6660..HEAD -- api deploy` are both empty, so the Phase 02 exit numbers are the baseline: pytest 4228 passed / 6 skipped / 8 deselected (`bc1c6660`); vitest 721 in 72 files; tsc rc 0; build:islands rc 0; next build rc 0; E2E `pair-trading-screen pairs screener narrative contrast` 46 passed + 3 baseline failures (`narrative.spec.ts:267`, `:376`, `screener.spec.ts:59`), known flakes `screener.spec.ts:79`/`:102`, `narrative.spec.ts:192` |

Fixes applied in this cycle: F2-1 Step W1 wording and test line (Q-P03-5 = B); F2-2 Status, Gate and Accepted lines of this section. Nothing new found. Validators after F2: `validate-plan-artifact.mjs` 0 / 0, `validate-phase-stub.mjs` 0 / 0, `git diff --check` clean. Not edited by this cycle (outside the re-check scope): the plan header Status line, Phase Loop step 4 and the Resume handoff still describe the F1 CONDITIONAL state; Main updates them at commit. The umbrella's O-WORDING-03 row still carries the single 2026-11-21 wording; Main records the B answer there.

### V1 pre-check (22-11-26)

- Tier-0 restatement: validate `phase-03-screen_PLAN_16-11-26.md` (Screen view, co-movement with BTC, Steps P/M/W/A-E/CG/CM) on worktree `C:/Users/jamir/Documents/my_site-pair-trading`, branch `claude/pair-trading-p03-screen`, HEAD `bc275259` (code equal to `cfecd481`), against REF 2, 3, 4, 7, 8.2-8.6, 10, 13, 15, 16.4, 17, the registry's Phase 03 and shared-entry rows, the umbrella Owner Decisions (O-MOCKUP-03, O-WORDING-03, CR-CM-1, O-CG-STORE/O-CG-ENC), the frozen SPEC (outcomes 6-11, AC-4, AC-5, AC-19, AC-20, C-3, C-7, C-8, C-10), `references/screen-view-mockup_21-11-26.png`, the Phase 02 report and backlog B-h/B-i.
- `V1 RE-VALIDATE TRIGGERED`: the prior section was a placeholder ("Needs PVL"), so no `supersedes:`.
- Validators before the fixes: `validate-plan-artifact.mjs` 0 failures / 0 warnings; `validate-phase-stub.mjs` 0 / 0. Dependencies: Phase 01 and Phase 02 ✅ VERIFIED (umbrella lines 16, 434). The umbrella has `## Stable Program Goal`, so no Autonomous Goal Block here.
- Validators after fix cycle F1 (22-11-26): `validate-plan-artifact.mjs` 0 failures / 0 warnings (805 lines); `validate-phase-stub.mjs` 0 / 0; `git diff --check` clean. Only this plan file is modified; nothing staged or committed.
- Contract edits R-P03-1..7 found applied: REF 8.3 (`read_usd_bars_many`), REF 10 `/screen` row (`reason`, `market`, `first_bar`, `unavailable_since`, `observed_at`, `unavailable_by_state`, `universe_as_of`), REF 15 (CR-P03-5, R-P03-1/3/7), REF 17.3 (clipped-line rule, list columns), REF 17.4 (`market`, `is_btc_reference`); registry shared-entry rows for `CollectionStatus.tsx`/test, `SelectionBar.tsx` (04), `bar_store.py` (03 adds `read_usd_bars_many` only) and the Phase 03 rows for `test_bar_store_many.py` and the timing script; umbrella O-MOCKUP-03, O-WORDING-03 and the B-i text (umbrella lines 277, 278, 471).
- Mode: Deep, sequential inside one Opus worker (subagents not used). Read-only on source; no commit; nothing under the pilot cache or the owner checkout touched.

### PVL checklist results (the nine items this section asked for)

| # | Check | Result | Evidence |
|---|---|---|---|
| 1 | F1-F16 reflected; names and signatures match the code | PASS with F1-4 | `bar_store.py:403` `read_bars(..., source_id=None, now=None)`, `:462` `read_usd_bars(...)`, `:344` `primary_series`, `:358` `series_owner`; `models/pair_trading/universe.py:24-38` `ListingStart` (`date`, `at`, `basis`) on `Market`; `data/pair_trading/universe.py:41` `load(today)`; `selection.ts:42-43` `ANCHOR_RE` `bars:[1-9][0-9]{0,5}`, `INSTANT_RE`; `CoinTable.tsx:172,180,142` `pt-choose-long-*`, `pt-choose-short-*`, `pt-detail-*`; `client.ts:5` 10 s; LayerChart 2.5.0 `Spline.shared.svelte.d.ts:27-28` `defined`. One mismatch: P2 listed `source-not-approved`, which `read_bars` returns only for an explicit `source_id` (`bar_store.py:407-408`); fixed F1-4 |
| 2 | R-P03-1..7 applied; nothing outside the granted rows | CONDITIONAL (C1) | applied (V1 above). Outside the literal grant: the "Since anchor" cell in `CoinTable.tsx` (registry transfer text "co-movement columns" only); the R-1 paths line in `test_universe_router.py:11-12,20-22` was missing from the plan although the shared entry allows it (fixed F1-1) |
| 3 | Step M covers the mockup; boundary items asserted absent | PASS after F1-7 | missing rows added: data-span lines, legend, list header, mockup-only annotations; "Open in Pair view" and headline lane asserted absent in E2 |
| 4 | Outlier clipping complete, selection-free, consistent with REF 17.3 | PASS after F1-3 | percentile method was undefined (with nearest-rank and ≤ 9 lines nothing is ever clipped); method, bound equality and universe order fixed; REF 17.3 last bullet matches |
| 5 | `MAX_POINTS`, retention 422 and copy coherent | PASS after F1-8 | the retention 422 was unreachable when checked after the span (2,000 x 1m = 33 h, x 15m = 20.8 d, both inside retention); order fixed; zero span (`day` at `1d`) added; boundary 2,000 / 2,001 added |
| 6 | P4 executable; copy rule; B-i | PASS after F1-6 | both stores exist (`%TEMP%/pt_p02preview/store`, `%TEMP%/p03perf/store`); `_stat` compares `st_mtime_ns` and size (`bar_store.py:215-221`), so `/COPY:DAT /DCOPY:T` or `cp -rp` is the right rule; B-i: record only (P5), umbrella text applied |
| 7 | E1/E2 seed clock deterministic; narrowed Phase 01 test; K1 | CONDITIONAL until E1 note F1-14 is followed | see Layer 2 row E; Phase 01 test at `pair-trading-screen.spec.ts:116-126` narrowed as planned |
| 8 | Step CM (CM0-CM11) | PASS after F1-12..F1-15 | CM3 recomputed exactly (C: r 0.974939, range 0.782538..0.997364, beta 13/7, residual 0.038840, ratio 0.087636; S: 0.940256, 0.543175..0.993615, 19/35, 0.018016, 0.045607; BTC vol 0.091652); 575/720 = 79.86% refused, 576 accepted; co-movement word list now in E2E |
| 9 | Exit Gate and baselines | PASS after F1-2/F1-16 | baselines match umbrella line 469 (4228/6/8; 72/721; 46 + 3); `narrative.spec.ts:192` flake added; E2E command given the baseline spec set (Phase 02 H4 used `--` and ran the whole suite incl. the environmental `daily-data-gap` ENOENT, Phase 02 plan Execution Record H4) |

### Assignment checks with evidence

1. Owner decisions and mockup to step, test and AC: O-MOCKUP-03 columns (CM7, CM8, CM10, P03-24); BTC reference row (CM6/CM7, P03-25; E2E only via the reference series, F1-14/F1-15); clipped outliers with edge labels (D2, D3, D6, E2, P03-23, method F1-3); defaults This month / 1h / USD / no legs (Defaults table, D4, D6, E2, P03-21); CR-CM-1 defaults and the 80% rule (CM2, CM4, P03-15; integer test F1-12); BTC 7d/90d volatility (CM7, CM8, CM10, P03-29; 90-day seed span F1-14); log returns (CM2; the CM3 fixture builds closes from log returns, so a simple-return implementation fails it); no verdict wording (C3, CM6, D6, CM8, E2/CM10 with the co-movement list F1-15); missing data as named states (B3, B8, CM4, D6, CM8; draw/count rule F1-9); CoinGecko attribution (CG1, CG2, P03-13); budget wording O-WORDING-03 (W1, P03-27; Q-P03-5); K1 (E2, P03-28; unconditional F1-15). SPEC outcome 11 per-coin show / hide had a step but no test: P03-30 added (F1-11).
2. Contract consistency: `/screen` fields in C1 equal REF 10 after R-P03-1 plus `anchor_resolved`, `times`, `list`, `own_start_list`, `sources`, `generated_at` (REF 10 "main fields"); `is_btc_reference` added on lines (F1-9, C1 mirror). URL params `anchor`, `tf`, `mode`, `narr`, `chart`, `cm` match REF 7. `/screen/co-movement` and `/grid` fields match REF 17.4. Ownership: every new path is in the Phase 03 rows; transfers `bar_store.py` (add only), `CollectionStatus.tsx:211` / test `:138` (verified lines), `selection.ts` (`chart`, `cm`), `CoinTable.tsx`, `CoinDetail.tsx`, `layout.tsx` (attribution), router `__init__`, runner, gate lists, spec, `entry.js`, `views.ts` + `SectionNav.tsx` are all in the registry; gaps: the Since-anchor cell (C1) and the R-1 paths line (F1-1).
3. Feasibility: signatures as row 1; states map to `read_bars` exactly; `stale` comes from the source's last success (`sources.py:169-178`); the E2E seed records no source status (`pair_trading_seed/collection.py:92`) so bars read `ok`; Phase 01 E2E "nothing unbuilt" (`pair-trading-screen.spec.ts:116-126`) is narrowable as written; LayerChart `defined` confirmed; retention constants `bar_store.py:48-49`. Blocking finding fixed in F1-14: the E2E universe is Phase 01's 8 coins (`pair_trading_seed/universe.py:24-35`) with no `bitcoin` (BTC is a screener watchlist symbol, `seed_e2e_cache.py:43`), so E1 could not deliver a clipped outlier (needs ≥ 11 drawn lines), the BTC row, or Phase 03's extra states without extending the universe, and naive extension would break Phase 01's count facts and Phase 02's designed holes.
4. Performance: the batched read is sound (one registry and sources load, shared conversion reads; prototype 1.28 s for 90 days in Research). The cache as first written was not: keyed only on the `tf` boundary it would hide a bar written after the boundary for a whole interval, because the collector sweeps 1h every 60 min, not at the bar close (`collector.py:12`), and 1d at 00:05; no memory bound; no test isolation (a module-level cache would leak between tests sharing `now`). Fixed F1-5 (store token + 300 s cap + 16-entry LRU + test reset). Multi-worker: `deploy/start-api.ps1:33` starts one uvicorn process; per-process caches stay correct with more. Timing targets measurable after F1-6 (request-only timer, process per endpoint, copy check). Payload: 62 lines x 2,001 points x ~21 bytes of float text ≈ 2.6 MB, near the 3 MB limit [INFERENCE]; rounding fallback F1-6. B-i: recorded, not fixed, not on the Screen path (F1-5: no summary reads).
5. Test quality: B6 recomputed (AAA day +10.000% / +5.875%; BBB day +19.880% / +15.385%; CCC −9.910% / −13.288%; BBB week +49.551% / +38.462%; BBB month +100.200% / +53.846%; bars:6 +8.873% / +6.993%; custom +33.200% / +25.641%; BTC rows; unconverted +20.000% and −13.462%): all correct. Boundaries: 575/576 of 720 present; 2,000/2,001 added; 15m month span 1,682 and 2,000 checked (F1-8); `ceil(0.8 n)` safe in float for every cell but replaced by integers (F1-12). Clipping rule now exact. One wiring-style test softened (P2 connect count, F1-4). No tautology found: golden values are held as hand fractions.
6. Exit Gate: commands and baseline fixed (F1-16): spec set, flakes, `<base>` defined, `git diff --check <base>..HEAD`, forbidden list extended to the registry's full forbidden set plus the Phase 01/02 files Phase 03 does not hold, and checks for the R-1 line, `CoinTable`/`CoinDetail`/runner own lines and the never-staged manifest.
7. Risk tier: RT4, not RT3 (new public API and response schema; `operating-instructions.md:41`); evidence pack required (below).
8. SPEC: nothing the plan does is forbidden. Clipping is not fabrication and lists every clipped line in universe order (C-7); co-movement is an owner addition recorded outside the SPEC (REF 17); axis percentiles, sorting and brushing in TypeScript are display geometry on server numbers, no new figure (C-10). Uncovered before F1: outcome 11 per-coin hiding (now P03-30) and AC-20 "last good data dated" on the chart (F1-9).

### Layer 1 dimension findings

- Infra fit: CONCERN, fixed — collector cadence vs cache key (F1-5); store copy rule correct; one uvicorn process.
- Test coverage: FAIL, fixed in plan — seed universe cannot reach the designed states or ≥ 11 lines (F1-14); co-movement fixture 30 days cannot give 90d values or the rolling line (F1-14); retention 422 unreachable (F1-8); outcome 11 untested (F1-11); R-1 paths line missing (F1-1); co-movement words missing in the E2E list (F1-15).
- Breaking changes: CONCERN — Phase 01 `CoinTable.test.tsx:24` and `SectionShell.test.tsx:83` render `CoinTable`/`CoinDetail` with only the universe/identity fetch injected; new co-movement fetches must be optional injected props (F1-13). Phase 02 seed holes (SHIB 1m, USDT 1m) must survive Phase 03 writes (F1-14). `/collection` unchanged; the budget wording is a deliberate owner change.
- Security surface: PASS — read-only GET endpoints on the local store, no provider call, no secret, server-side validation of every parameter with 422; the timing script refuses the real cache root (`_guard` pattern); no file writes outside `SCREENER_CACHE_ROOT` in tests and seeds.

### Layer 2 per-section feasibility

| Section | Status | Mechanical feasibility | Gaps / conflicts | Highest-risk edit + mitigation |
|---|---|---|---|---|
| P batched read and cache | FAIL, fixed | `read_bars`/`read_usd_bars` logic is reproducible per id in one connection | P2 `source-not-approved` (F1-4); cache invalidation, memory, test leak (F1-5); mid-read replace (F1-5) | `bar_store.py` addition: parity test against `read_usd_bars` for every state; Exit Gate diff shows only the new function |
| M mockup map | CONCERN, fixed | — | four mockup items unmapped (F1-7) | — |
| W wording | CONDITIONAL (Q-P03-5) | `CollectionStatus.tsx:211`, test `:138` exist | wording untrue for `api.bybit.com` (5 s) and `www.bitstamp.net` (600 s), `budget_shares.json:17,27` | one-line change per file either way |
| A anchors | CONCERN, fixed | pure functions; REF 8.4 grid | zero span, 422 order, 2,000 boundary (F1-8) | shared with 04/08: complete tests before B |
| B analytics | CONCERN, fixed | states and baselines map to `UsdBarSeries` | stale/unavailable draw-and-count rule, BTC 0 line in `mode=btc` (F1-9) | golden values held as hand fractions (verified) |
| C model/router | CONDITIONAL (C1) | `__init__` include pattern, `_now()` seam (`routers/pair_trading/universe.py:19`) | R-1 paths line (F1-10); `is_btc_reference` mirror in REF 10 (C1) | gate lists: planted labels red |
| D web | CONCERN, fixed | `usePairSelection`, `getJson`, island mount pattern | narr ids sent to the API (F1-11); per-coin toggle placement (C1); percentile method (F1-3) | `page.tsx` shared with 08: own lines only |
| CG attribution | PASS | `layout.tsx` transfer in registry | — | — |
| CM co-movement | CONCERN, fixed | formulas verified | window end vs collector lag, integer threshold, `atanh(1)` (F1-12); fetch injection (F1-13); 120-day fixture (F1-14) | `CoinTable.tsx`/`CoinDetail.tsx`: optional props, Phase 01 tests unchanged |
| E seed and E2E | FAIL, fixed | runner one call per phase; real writers | universe too small, no BTC coin, Phase 01 facts, Phase 02 holes, no `record_status` (F1-14); K1 condition, toggle E2E (F1-15) | snapshot extension: `check()` guards Phase 01 facts; stop and ask on any narrative/screener/contrast regression |
| Exit Gate | FAIL, fixed | — | `pnpm test:e2e` unfiltered vs baseline set, flake list, forbidden list, `<base>` (F1-16) | — |

Totals (Layer 1 and Layer 2): 4 FAILs (all fixed in plan text) / 7 CONCERNs (fixed in plan text) / 2 CONDITIONAL items (C1, Q-P03-5) / 2 PASS (security, CG). Net gate: CONDITIONAL, because C1 sits in files this phase does not own and Q-P03-5 is the owner's.

### Plan updates applied (fix cycle F1, 22-11-26; plan text in Phase 03 sections only)

- [x] F1-1 Blast Radius and Touchpoints: RT4 with evidence pack; R-1 paths line in `test_universe_router.py`; transfers granted and applied 22-11-26 (no longer "pending"); C1 pending item named.
- [x] F1-2 Status line, Entry Gate (decisions applied, Validate Contract written, baseline spec set, `narrative.spec.ts:192` flake), Phase Loop step 4, Resume handoff, Public Contracts ("if granted" removed), model line Opus for every step (umbrella: Opus only).
- [x] F1-3 Defaults table: percentile method, bound equality, universe-order edge list, ≥ 11 lines note.
- [x] F1-4 P2: `source-not-approved` replaced by the reachable case; connect count as an upper bound.
- [x] F1-5 P1/P3: no summary reads, mid-read retry; cache validity token, 300 s cap, 16-entry LRU, per-process note, test isolation and tests.
- [x] F1-6 P4: timer scope, process per endpoint, copy check, payload rounding fallback.
- [x] F1-7 Step M: data-span lines, legend, list header, mockup-only annotations; caption text assertions.
- [x] F1-8 Defaults, A1, A3b: zero span, 422 order, 2,000/2,001 and the 15m-month boundary at 2026-11-21T20:00Z.
- [x] F1-9 Defaults, B3, B8, C1: stale/unavailable lines drawn and counted `shown`; BTC line 0 in `mode=btc`; `is_btc_reference` on `/screen` lines.
- [x] F1-10 C2: validation order; R-1 paths line in the same commit.
- [x] F1-11 D4, D6, P03-30: narrative ids filtered before the API call; per-coin toggle and its tests; universe-order clipped list.
- [x] F1-12 CM2: window end at the newest BTC reference bar, one lead-in bar, integer threshold, clamped `r`.
- [x] F1-13 CM7: optional injected co-movement fetches; Phase 01 vitest unchanged.
- [x] F1-14 CM9, E1: 120-day fixture, fixture-universe extension with Phase 01 fact guard, BTC through the reference folder, no overwrite of Phase 02 bars, no `record_status`, K1 facts from the Phase 03 seed.
- [x] F1-15 CM10, E2, P03-22: BTC-row E2E rule; co-movement word list in E2E; K1 unconditional; toggle E2E.
- [x] F1-16 Exit Gate: RT4 line, `<base>`, E2E spec set and flakes, full forbidden list, own-lines diffs, manifest check, `git diff --check <base>..HEAD`.

### Conditions

- C1 (contract owner / Main; registry and REF text, this phase does not edit them): (a) registry "Shared entry files" row for `CoinTable.tsx` and the Phase 03 "by transfer" text: `03 (the "Since anchor" cell with its per-coin show / hide toggle, and the co-movement columns and the "Co-movement with <LEG>" column, REF 17, CR-CM-1)`; same words in REF 3's `CoinTable.tsx` row. (b) REF 10 `/screen` row: append `is_btc_reference` to `lines[]` (same meaning as on `CoMoveRow`, REF 17.4). Without (a) the executor stops at D4 (registry rule 3); without (b) the field is still allowed ("main fields") but the REF lags the code.
- C2 (owner): answer Q-P03-5 before Step W. Steps P, A, B, C, CM may run before the answer.
- C3 (Main): record the EXECUTE base commit and confirm the baseline reuse (umbrella line 448: API unchanged since `bc1c6660`, web since `1cab2dac`; this branch's commits after `cfecd481` are `process/**` only), or record a fresh baseline with the spec set `pair-trading-screen pairs screener narrative contrast`.

### Owner question

> **Q-P03-5. Budget-table wording for hosts without a monthly limit.** You chose "no monthly allowance" -> "no monthly limit (per-minute limit only)" (O-WORDING-03). The cell appears for every host without a monthly cap, and two of them are not per-minute: Bybit's limit is per 5 seconds and Bitstamp's per 10 minutes (`budget_shares.json`), shown in the column right next to it ("50 requests per 5 s"). Options: **A** your wording on every row, as approved (two rows read wrong); **B** "no monthly limit (per-minute limit only)" where the window is 60 s and "no monthly limit (only the per-<window> limit)" elsewhere, for example "(only the per-5 s limit)" (still one line in each file); **C** "no monthly limit" alone. **Recommended: B** — your exact words on every 60-second host and a true sentence on the other two.

### Execute-agent instructions

Stop conditions (stop, report, do not work around):
- S1. C1 (a) not recorded: do not edit `CoinTable.tsx` beyond the co-movement columns; stop at the Since-anchor cell. C3 not recorded: do not start.
- S2. Q-P03-5 unanswered: do not start Step W.
- S3. A Step P4 limit missed and not fixable inside Phase 03's files; or the fixture-universe extension changes a Phase 01 fact or any narrative, screener or contrast E2E result beyond baseline (F1-14).
- S4. Any edit outside the Phase 03 rows, the granted transfers and the R-1 paths line, or to `common.py`, an existing `bar_store.py` function, `selection.ts` beyond `chart`/`cm`, the pilot cache `C:/Users/jamir/Documents/my_site-pair-trading-cache`, or the preview store: stop and ask Main.

Instructions:
- E1. Order: P (with its parity test first), A, B, C, W (after Q-P03-5), D, CG, CM, E. Each step's own test gate before the next; the Exit Gate once at the end.
- E2. Write the failing stubs below first in each test file (TDD), then the code.
- E3. Hold every golden value as the hand fraction in a comment (B6, CM3 tables verified in this PVL); never paste code output as an expectation.
- E4. The result cache: clear it in the module-level autouse fixture of every API test module that calls a Phase 03 endpoint (F1-5).
- E5. Seeds: follow F1-14 exactly; record in the report the coins added to the E2E universe, the Phase 01 facts before and after, and that no Phase 02 bar was rewritten.
- E6. Commits: R-1 paths line with the route it pins; `bar_store.py` addition alone with its parity test; never stage `web/e2e/.pair-trading-manifest.json`; nothing from any cache is committed.
- E7. Owner-PC checks E3, CM11 and P4 run read-only on a copy (P4) or the live API (E3, CM11); write figures, sources and times in the report.

### Test gates

Baseline: Phase 02 exit numbers (Entry Gate) on the EXECUTE base, or the fresh baseline of C3. Every suite-wide gate reads "no failure beyond baseline".

| criterion id | behavior | strategy | proving test | gap-resolution |
|---|---|---|---|---|
| P03-1, P03-2, P03-11 | 0% at every anchor; hand-computed USD and BTC-relative returns for USD/USDT/USDC with moving rates; no peg | Fully-Automated | `uv run --project api pytest api/tests/pair_trading/test_anchors.py api/tests/pair_trading/test_screen_golden.py api/tests/pair_trading/test_screen_store_roundtrip.py -q` | B |
| P03-4..P03-6, P03-10 | late start, anchor not covered, breaks, stale and unavailable dated | Fully-Automated | `uv run --project api pytest api/tests/pair_trading/test_screen_states.py -q` | B |
| P03-3, P03-7, P03-9 | no price field; counts sum and follow `narr`; 422 order; no verdict | Fully-Automated | `uv run --project api pytest api/tests/pair_trading/test_screen_router.py api/tests/pair_trading/test_no_verdict_contract.py api/tests/pair_trading/test_universe_router.py -q` | B |
| P03-14..P03-17, P03-25, P03-29 | co-movement values, 80% rule, states, BTC row, BTC volatility, no verdict | Fully-Automated | `uv run --project api pytest api/tests/pair_trading/test_co_movement_golden.py api/tests/pair_trading/test_co_movement_coverage.py api/tests/pair_trading/test_co_movement_usd.py api/tests/pair_trading/test_co_movement_router.py -q` | B |
| P03-26 | batched reader equals `read_usd_bars`; cache rules | Fully-Automated | `uv run --project api pytest api/tests/pair_trading/test_bar_store_many.py api/tests/pair_trading/test_screen_router.py -q` | B |
| P03-26 | timing and payload limits on a store copy | Hybrid | `SCREENER_CACHE_ROOT=<copy> uv run --project api python -m api.scripts.pair_trading_screen_timing`; precondition: copy with file times kept | B |
| P03-8, P03-17, P03-20..P03-24, P03-30 | mapping, axis and clipping, defaults, styles, sorting, brushing, toggles, captions, states | Fully-Automated | `pnpm --filter web test` (touched files) + `pnpm --filter web exec tsc --noEmit --incremental false` + `cd web && pnpm build:islands` | B |
| P03-27 | budget wording | Fully-Automated | `pnpm --filter web test -- CollectionStatus` (after Q-P03-5) | B |
| P03-13, P03-18, P03-21..P03-24, P03-28, P03-30, K1 | page behaviour end to end | Fully-Automated | `cd web && SCREENER_REFRESH_WORKER=0 pnpm test:e2e pair-trading-screen pairs screener narrative contrast` | B |
| seed | `check()` fails when a designed state is removed; Phase 01 facts guarded | Fully-Automated | `uv run --project api pytest api/tests/pair_trading/test_seed_screen.py -q` | B |
| P03-12, P03-19 | real data on the owner's PC | Hybrid | E3 and CM11; precondition: collector data in the store | B |
| regression | Phase 01/02 gates, `/pairs`, screener | Fully-Automated | the Exit Gate commands | B |

Failing stubs (TDD, written first):
- `def test_anchor_grid_for_every_kind_and_tf(): raise NotImplementedError("TDD stub: A3/A3b")`
- `def test_late_start_versus_anchor_not_covered_table(): raise NotImplementedError("TDD stub: A4")`
- `def test_golden_returns_usd_and_btc_three_quotes(): raise NotImplementedError("TDD stub: B6/B7")`
- `def test_breaks_states_and_btc_zero_line(): raise NotImplementedError("TDD stub: B8")`
- `def test_many_equals_single_reader_for_every_state(): raise NotImplementedError("TDD stub: P2")`
- `def test_cache_reuse_token_and_isolation(): raise NotImplementedError("TDD stub: P3")`
- `def test_422_order_and_zero_span(): raise NotImplementedError("TDD stub: C4")`
- `def test_co_movement_golden_six_returns(): raise NotImplementedError("TDD stub: CM3")`
- `def test_coverage_576_of_720_value_575_not(): raise NotImplementedError("TDD stub: CM4")`
- `def test_seed_check_names_missing_state_and_guards_phase01_facts(): raise NotImplementedError("TDD stub: E1/CM9")`
- vitest: `it.todo("axis percentile, bound equality, clipped list in universe order")`, `it.todo("per-coin toggle changes drawn set and toggle count only")`

What this coverage does NOT prove:
- That a coin read "anchor not covered" could not have been a late listing (blocker B-7: listing dates mostly `unknown`).
- Real timing on the live store under a running collector (P4 uses a copy; E3/CM11 are spot checks), or behaviour with several uvicorn workers.
- The dashed BTC line and the BTC row in a real browser on seeded data (proven by vitest and pytest; seen on the owner's PC at E3/CM11).
- Any direction of future moves (none is claimed; REF 17.5).

### High-risk pack

Required: yes (RT4: new public API endpoints and response schemas). Evidence for the phase report (`vc-risk-evidence-pack`): (1) baseline and exit numbers per suite with times; (2) P4 output (cold and warm per endpoint, payload size, copy-check line, source store path) and the cold `/collection` figure for B-i; (3) the Exit Gate `git diff` outputs (empty forbidden list; own-lines diffs for `bar_store.py`, `CollectionStatus.tsx`/test, `selection.ts`, `test_universe_router.py`, `CoinTable.tsx`, `CoinDetail.tsx`, runner); (4) the fixture-universe record (E5); (5) E3 and CM11 real figures with sources and times; (6) the owner's Q-P03-5 answer and User Confirmation.

### Backlog artifacts

None new. B-i stays recorded (R-P03-6 applied in the umbrella); its fix belongs to the B-h runbook. The test-only API clock idea stays in Test Infra Improvement Notes.

### Known gaps on record

- K1 E2E for the dashed BTC line and the BTC row uses the reference folder, not a BTC universe coin (screener watchlist collision); vitest and pytest carry them (F1-14, F1-15).
- K2 The 300 s cache cap delays a pure time-based `stale` flip by up to 5 minutes (F1-5).
- K3 Payload near 3 MB at `MAX_POINTS` [INFERENCE]; rounding fallback in F1-6.
- K4 B-7: late listings stay `anchor-not-covered` where the registry has no listing date.

Gate: PASS — fix cycle F1 (22-11-26): 4 FAILs and 7 CONCERNs fixed in plan text (F1-1 to F1-16); fix cycle F2 (22-11-26): C1 closed by contract-owner commit `c392bad6`, C2 closed by the owner's answer Q-P03-5 = B (Step W1, F2-1), C3 closed (base `c392bad6`, Phase 02 exit numbers as baseline, API/web/deploy unchanged since `1cab2dac`/`bc1c6660`). No open condition; known gaps K1-K4 remain named residuals.
Accepted by: the owner said "ENTER EXECUTE MODE" for Phase 03 on 2026-11-22, conditional on this re-check passing (relayed by Main); the re-check passed, so EXECUTE may start on base `c392bad6` (or the commit recording this re-check) under the stop conditions S1-S4 (S1 and S2 now satisfied) and instructions E1-E7.

## Execution Record (22-11-26, P03Execute, Opus)

Base 3b0855dc (Main's c119ad47 and 2aa95fa9 are process-only), branch claude/pair-trading-p03-screen, head b841511f. Order E1 followed: P, A, B (+P3), C, W, D, CG, CM, E. Full record, gates, P4 output, seed facts, owner-PC figures and deviations: `phase-03-screen_REPORT_16-11-26.md`.

| Commit | Step |
|---|---|
| d9542f4f | P1/P2 `read_usd_bars_many` + parity test (red 06:49Z) |
| 75dd1d0d | A anchors.py (red 06:53Z) |
| b7a5c49a | B + P3 screen analytics and result cache (red 06:56Z) |
| 553467a5 | C `/screen` router, gate lists, R-1 path |
| f1473f5c | W budget wording (Q-P03-5 = B; red 07:01Z) |
| 630c7ae6 | D Screen view |
| 41f3816d | CG attribution (red 07:09Z) |
| 72457d33 | CM1 selection `chart`/`cm` (red 07:10Z) |
| fe754959 | CM2-CM6 co-movement API, gate word list, R-1 paths, transfer T-P03-1 |
| c90cb1a5 | CM7-CM8 co-movement web |
| 4ece457f | E1/CM9 seed |
| 8692ab0c | P4 timing script |
| 33d31ca9 | E2/CM10 E2E |
| b841511f | chart readability fix |

Exit Gate (head b841511f): pytest api/ 4350 passed / 6 skipped / 8 deselected (baseline 4228 + 122); vitest 769 in 77 files; tsc rc 0; build:islands rc 0; next build rc 0; E2E spec set 57 passed + narrative.spec.ts:267, :376 (baseline) and :192 (known flake, passed alone on head 07:50Z); screener.spec.ts:59 passed. Forbidden-path diff empty; bar_store.py additions only; CollectionStatus.tsx/test one line each; selection.ts `chart`/`cm` lines only; manifest untracked; `git diff --check` clean. P4: all limits met (report). T-P03-1 (Main, 22-11-26): test_collection_router.py path test asserts its own route only.

### Fix cycle 2 (22-11-26, Main's mockup review and review P03Review: 0 Critical, 0 High, 2 Medium, 6 Low)

Commits 80a60189 (visual and review fixes), af61b5b3 (E2E waits and plan Defaults text), 28527443 (whitespace). Final SHA 28527443.
- **Visual changes, Main's points 1-8:**
  - Clipped-line notes now sit under the plot on the page background. They were white boxes painted over the plot.
  - Plot margins are wider, and tick labels read like the mockup ("Nov 01", "+10%").
  - Line drawing: BTC is dashed, 2.5 px, in the page text colour, and drawn above the grey lines. The legs are 2.75 px in leg colours and drawn on top. Grey lines are 0.8 px at 35% opacity.
  - "Unavailable" and "Started after anchor" are now one wrapped line each, grouped by state. The co-movement "Not drawn" list is one wrapped line too.
  - Control groups are segmented and separated, and the selected button is filled.
  - The drawer grid is a padded table with one cell per value. The sparkline is 240x60 on the fixed -0.2..1.0 scale, with ticks and window dates.
  - The co-movement window is a select.
  - Page order matches the mockup: the chart sits between the narrative chips and the coin list (CoinTable `chart` slot).
- **Coin list:**
  - Compact styling.
  - L/S labels on the leg buttons.
  - Short state phrases in the cells, with full reasons in footnotes under the list (as in the mockup).
  - Coins with no series read their state once across the co-movement columns.
- **T-P03-2 (Main, 22-11-26):** the per-source market columns and Price source stay in the DOM behind "Show market columns", which is off by default on the Screen view. No Phase 01 assertion changed and none needed the toggle: the Phase 01 E2E reads those cells by text.
- **Review fixes:**
  - M1: the "Co-movement with <LEG>" column matches coin and leg only. Red run 12:14Z showed 717, the fix gives 720.
  - M2: Since-anchor and co-movement cells read "loading" or "not loaded (failed at ...)", and the co-movement error is shown with its time.
  - L1: an empty partition no longer fails with a ValueError. Red run 12:14Z; parity test added.
  - L2: bars:N is refused in check(), after the narrative id. Red run 12:16Z.
  - L3: the legend text now matches the drawing.
  - L4: tests for the BTC window end and the btc-mode break.
  - L5: the hand value is used in the axis test.
  - L6: the sparkline keeps the shared fixed scale.
- **Gates:**
  - pytest api/: 4355 passed / 6 skipped / 8 deselected (12:23-12:49Z, 80a60189; API unchanged after it).
  - vitest: 773 in 77 files.
  - tsc, build:islands and next build: all rc 0 (12:23-12:25Z, 80a60189).
  - E2E spec set (12:25-12:31Z, 80a60189): 55 passed. Failures: narrative.spec.ts:267 and :376 (baseline), screener.spec.ts:59 (baseline), and pair-trading-screen.spec.ts:207 and :260. Those two were test faults: a regex broken by ";" inside reasons, and clicks racing the URL write. Both were fixed in af61b5b3, and the spec re-ran at 12:34Z with 19/19 passed.
  - Diff checks on 28527443: forbidden list empty; bar_store.py additions only; wording 1+1 lines; `git diff --check` clean; manifest untracked.
- **Full-page screenshots:** `%TEMP%/pt_p03shots/v2-*.png`.

### Fix cycle 3 (22-11-26, Main's coin-list review)

Commits: e500b925 (the coin list fits 1400 px; each state shown once) and cd646152 (an E2E break count that depended on the wall clock). Final SHA: see the closing process commit.

**What changed**
- **T-P03-2, extended by Main.** The toggle is now called "Show more columns" and is off by default on the Screen view. Behind it, besides the per-source market columns and Price source, are Phase 01's Name and Market-value position columns. Both stay in the page. The coin's name is the symbol button's title and is also in the drawer. The default order is unchanged: universe (market-value) order. No Phase 01 assertion changed or needed the toggle.
- **Other width fixes.**
  - Series is compact ("Binance spot SOLUSDT → Kraken"); the full label is the title.
  - Narratives wrap, the narrative chips row wraps, and cell padding is smaller.
- **Measured at 1400 px** (with the site sidebar, SOL long and ETH short chosen, so the extra "Co-movement with SOL" column is shown): the table is 1,196 px wide in a 1,196 px container, and the document is 1,400 px wide. Nothing scrolls sideways.
- **Each state shown once (Phase 02 rule).**
  - The Screen header announces each drawn source's state and the newest bar: "Binance spot: stale · Bybit spot: stale · newest bar 2026-11-20 20:00 UTC".
  - A "Since anchor" cell or a line-list entry shows its state only when it differs from its source's state.
  - A missing value still reads its named state.
  - Tested in vitest, in screen-lines and ScreenView.

**Gates**
| Gate | Result | UTC | SHA |
|---|---|---|---|
| pytest api/ | 4355 passed / 6 skipped / 8 deselected | 12:53-13:20Z | e500b925 |
| vitest | 775 passed in 77 files | 12:53Z | e500b925 |
| tsc / build:islands / next build | rc 0 | 12:54-12:56Z | e500b925 |
| E2E spec set | 56 passed; 4 failed | 12:56-13:02Z | e500b925 |
| E2E pair-trading-screen, re-run | 19/19 passed | 13:05Z | cd646152 code |
| diff checks | forbidden list empty; bar_store.py additions only; wording 1+1 lines; `--check` clean; manifest untracked | — | cd646152 |

The four E2E failures:
- narrative:267, narrative:376 and screener:59 are baseline failures.
- pair-trading-screen:207 was a test fault. It counted the hours after the seed's newest bar as breaks, and those hours exist because the E2E API reads the wall clock. Fixed in cd646152, then re-run (19/19 passed).

**Screenshots** (`%TEMP%/pt_p03shots/`):
- v3-1-default-full.png
- v3-2-sol-long-eth-short-full.png
- v3-3-co-movement-sol-eth-full.png
- v3-4-coin-list-1400.png

### Fix cycle 4 (22-11-26, Main: two small coin-list fixes)

- **Commit:** 319c777f.
- **Series cell:** reads "Binance SOLUSDT" on one line, with the full label as the title.
  - The conversion is named ("→ Kraken") only when a row's conversion differs from the one most rows use. The header already announces that one ("in US dollars via ...").
  - A native USD market reads "(USD)".
- **Leg buttons:** the chosen long leg's L button is filled blue and the short leg's S button orange, the same colours as the chart. aria-pressed is kept.
- **Tests:** two vitest cases, written alongside the change; no separate red run was recorded.
- **Gates (319c777f):**
  - vitest: 777 passed in 77 files.
  - tsc, build:islands, next build: rc 0 (13:21-13:24Z).
  - E2E `pair-trading-screen pairs`: 28 passed (13:24-13:26Z).
  - `git diff --check 3b0855dc..HEAD`: clean.
- **Layout at 1400 px:** the table is 1,196 px and the document 1,400 px wide. Rows take more than one line only where Narratives wrap.
- **Screenshot:** `%TEMP%/pt_p03shots/v4-coin-list-1400.png` (SOL long / ETH short).
- **Next:** the full Exit Gate is left to the independent EVL.

### Fix cycle 5 (22-11-26 and 26-11-26, review re-check P03Review: M1, M2, L1-L6 and T-P03-2 closed; new N1, N2)

- Commits 8b740fe2 (N1 and N2; red run 2026-11-22 13:33Z, 3 failing tests) and c6c3b875 (line endings).
- **N1 (Medium): a dated "since" was shown nowhere.**
  - The Screen header now gives, per drawn source, its state, "since <time>" when it is unavailable, and that source's own newest bar. Example: "Binance spot: unavailable since ... · newest bar ...; Bybit spot: ok · newest bar ...".
  - A line keeps its own "since <time>" (line list and "Since anchor" cell) whenever that time differs from its source's (`sinceNote`), outside the stateNote guard.
  - Tests: vitest in screen-lines and ScreenView.
- **N2 (Low-Medium): the merged cell hid the leg column and Series.**
  - The co-movement value columns merge into one cell only when the coin's own state draws nothing: no market data source, identity unverified, not collected yet.
  - Series and "Co-movement with <LEG>" always keep their own cells, so a leg value computed while BTC is unusable (after M1) stays visible.
  - Tests: vitest in co-movement-view.
- **Line endings.** The 8b740fe2 edits were written with CRLF in seven web files, and `git diff --check` flagged them. c6c3b875 restores LF only; `git diff --ignore-cr-at-eol 8b740fe2 c6c3b875` is empty.
- **Gates on c6c3b875 (2026-11-26 17:30-17:33Z)**:
  - vitest: 779 passed in 77 files.
  - tsc, build:islands, next build: all rc 0.
  - `git diff --check 3b0855dc..HEAD`: clean.
  - E2E and pytest: left to the independent EVL.

### UI adoption (owner 26-11-26; worker P03UiMerge, Opus)

- **Merge.** `e7dd98ed` = `git merge --no-ff 63169177` (perps branch `claude/perp-rfc002-s2`, justowling Paper/Dusk UI; the perps branch was only read). Four conflicts, all whole-file because the perps side committed these files with CRLF; resolved by a three-way merge on the CR-stripped perps side, kept LF:
  - `api/main.py`: both router sets (pair_trading import and include_router; perp and direction routers and the perp lifespan).
  - `web/components/shell/AppNav.tsx`: the new rail (OwlMark, ThemeToggle, app-rail classes) with one `ROUTES` row "Pair Trading" after "Pairs".
  - `web/islands/entry.js`: both mount sets (PerpPane; PairTradingScreen and PairTradingCoMovement with their live-props keys).
  - `web/playwright.config.ts`: the perps version plus Pair Trading's env (`PAIR_TRADING_IDENTITY_PATH`, `PAIR_TRADING_SOURCES_PATH`, `PAIR_TRADING_COLLECTOR=0`) and its seeder in the webServer chain.
  - Semantic fix in the merge commit: `web/e2e/route-inventory.ts` gets one `/pair-trading` row (ready `pt-chart`), so the perps route-coverage test and the contrast audit cover the page.
- **Restyle.** `0eb4528c` (Pair Trading files only; red run 18:15:32Z on `e7dd98ed`: chart-ink test unresolved import, leg-button test 1 failed):
  - `web/lib/pair-trading/chart-ink.ts` (new): identities as tokens: long `--series-1`, short `--series-7` (the two-leg pair of the perps simple-lines bands; neither the green nor the red slot), BTC `--an-ink-1` dashed, other coins `--an-ink-3` faint, text on a filled leg `--an-bg`; set once on the section as `--pt-ink-*`. Test `chart-ink.test.ts` reads `globals.css`: tokens only, same value in Paper and Dusk, legs and BTC at least 4.5:1 on the plot ground, mirrors `chart-palette.ts`.
  - `web/app/pair-trading/pair-trading.css` (new, imported by the section layout): layout and type on the shell tokens; underlined chart tabs; segmented controls with the label outside the box and the selected segment raised (sh-3, ink-1, accent rule); narrative chips; leg bar with line-identity swatches; tables; drawer; attribution. The coin list's inline `<style>` block moved here with token colours.
  - Both islands sit on `.analytic-plot` (light in both palettes); every stroke, fill and label comes from `--pt-ink-*` and `--an-*`. Time tick labels 6 px lower, scatter padding wider, drawer sparkline range labels separated: no text overlaps.
  - Wording kept except the legend "BTC (reference): dashed, page text colour" -> "dashed, dark ink" (in Dusk the plot ink no longer equals the page text). The leg-button vitest now expects the tokens.
- **Baseline (temp worktree at 63169177, LF, removed after) vs head `0eb4528c`:**

| Gate | Baseline 63169177 | Head 0eb4528c |
| --- | --- | --- |
| pytest `api/` | 4367 passed, 15 skipped, 5 deselected (38:23) | 4817 passed, 15 skipped, 8 deselected (43:36) |
| vitest | 662 passed, 70 files | 806 passed, 81 files |
| tsc | rc 0 | rc 0 |
| build:islands | rc 0 | rc 0 |
| next build | rc 0 (12 pages) | rc 0 (13 pages) |
| E2E (pairs, screener, narrative, contrast, perp, perp-label-scope; head also pair-trading-screen) | 58 passed, 12 failed | 79 passed, 13 failed: the same 12 plus PT "filter by narrative and list Unassigned coins" |

- **Failure classification:** the 12 shared failures are pre-existing on 63169177 (narrative My baskets x8, contrast "narrative with baskets and rows", screener weekly bars, thin-history symbol, BTC leg chart x2); none touch Pair Trading. The 13th failed once while the full pytest ran in parallel (shown 4, expected 1: the third click read the narrative filter before the second click's URL update landed); `pair-trading-screen.spec.ts` rerun alone at 19:03Z: 19 passed. The contrast audit passed for `/pair-trading` in Paper and Dusk, and perp-label-scope passed for it. Both E2E stacks first timed out starting the web server (120 s) while two pytest runs loaded the PC; the reruns started normally.
- **Preview checks (ports 8140/3140, mtime-preserving copy `%TEMP%/pt_uipreview/store` of `pt_p03preview/store`):** text-overlap audit (every visible text line box, 5 states x 2 palettes): 0 overlaps; contrast audit with the contrast-spec measurement: 0 offenders, minimum 5.50:1 in both palettes. Screenshots at 1400 px: `%TEMP%/pt_p03shots/ui-{paper,dusk}-{1-default,2-sol-long-eth-short,2b-screen-panel,3-co-movement,4-coin-list,5-drawer,5b-drawer-panel,6-status}.png`.
- **Whitespace:** `git diff --check e7dd98ed..0eb4528c` and `git diff --check 63169177 e7dd98ed` clean. `339e6f1d..e7dd98ed` shows the perps side's CRLF in 75 files plus 3 perps findings (blank line at EOF in the direction-instrument plan, trailing spaces in two font OFL texts), all identical to 63169177.
- **Registry:** new Pair Trading files `web/app/pair-trading/pair-trading.css`, `web/lib/pair-trading/chart-ink.ts` and its test, and the shared `web/e2e/route-inventory.ts` row need registry lines (Main).
- **Review follow-up (27-11-26, Main):** `pair-trading-css.test.ts` checks that every `var(--…)` in `pair-trading.css` is declared in `globals.css` or set by `inkVars()` (`--pt-ink-*`), and that the stylesheet has no colour literal. The token lookup moved to a shared test helper, `__tests__/css-tokens.ts`, which matches the `:root` and `:root[data-palette="dusk"]` blocks by regex, whatever their formatting; `chart-ink.test.ts` uses it. Red run 05:35:46Z (unresolved helper). Gates 05:36-05:38Z: `pnpm --filter web test` 810 passed in 82 files; tsc rc 0. E2E, pytest and builds were not run, because the independent EVL was using the full suite at the same time.

### EVL (independent tester P03EVL, 26-11-26, merged UI base)

Code under test: `689dfc97` (Phase 03 on the merged UI base: merge `e7dd98ed` of perps `63169177`, restyle `0eb4528c`). Final SHA `ffc3ee90` (test and process files only since `689dfc97`, certified below). Perps baseline `63169177`; Phase 03 EXECUTE base `3b0855dc`. Pinned worktree `%TEMP%/p03evl4` (`core.autocrlf=false`, `UV_LINK_MODE=copy`, `pnpm install --frozen-lockfile`), second worktree `%TEMP%/p03evl4-base` at `63169177` for the baseline checks. `UV_FROZEN=1`, times UTC (27-11-26), each gate run once, E2E only after pytest finished. Earlier attempts at `5d6bddbb` and `339e6f1d` were cut short (a 429, then a branch cleanup) and are superseded. Their partial results: `5d6bddbb` pytest 4355 passed, 6 skipped, 8 deselected, 0 failed.

| Gate | Result | UTC | Baseline (`63169177`) | Verdict |
|---|---|---|---|---|
| `UV_FROZEN=1 uv run --project api pytest api/ -q` (`689dfc97`) | 4817 passed, 15 skipped, 8 deselected, 0 failed | 05:31:24-06:11:49Z | 4367 passed / 15 skipped | PASS |
| `pnpm --filter web test` (`689dfc97`) | 81 files, 806 passed | 05:31:24-05:33:59Z | 70 / 662 | PASS |
| `pnpm --filter web exec tsc --noEmit --incremental false` (`689dfc97`) | rc 0 | 05:34:17Z | rc 0 | PASS |
| `cd web && pnpm build:islands` (`689dfc97`) | rc 0; `islands/entry.js` mounts `pair-trading-screen` and `pair-trading-co-movement` | 05:34:35Z | rc 0 | PASS |
| `pnpm --filter web build` (`689dfc97`) | rc 0 | 05:36:10Z | rc 0 | PASS |
| `cd web && pnpm test:e2e pair-trading-screen pairs screener narrative contrast perp perp-label-scope` (`689dfc97`; `test-e2e.mjs`, standard stack, `daily-data-gap` not collected) | 91 passed, 1 failed: narrative.spec.ts:192 (375 px) | 06:11:54-06:19:59Z | 58 passed, 12 failed | PASS (flake, proven below) |
| `git diff --name-only 63169177..689dfc97` | 471 files: Pair Trading paths, the 5 shared files, and ~240 committed cache snapshots (see concerns) | 05:31:23Z | - | CONCERN (scope note) |
| Shared files, `git diff --ignore-cr-at-eol 63169177..689dfc97` | `api/main.py` +2 (import, `include_router`); `AppNav.tsx` +1 (Pair Trading link); `islands/entry.js` +20 (two mounts); `playwright.config.ts` +4 (3 env keys, seed step); `route-inventory.ts` +1 row; nothing removed | 05:31:23Z | - | PASS |
| `git diff 3b0855dc..689dfc97 -- api/data/pair_trading/bar_store.py` | 179 insertions, 0 deletions (`read_usd_bars_many` and its helpers) | 05:32Z | - | PASS |
| `CollectionStatus.tsx` / test vs `3b0855dc` | one wording line each | 05:32Z | - | PASS |
| `selection.ts` vs `3b0855dc` | only `chart`/`cm` lines (plus their two closing braces) | 05:32Z | - | PASS |
| `git diff --check e7dd98ed..689dfc97` | clean | 05:32Z | - | PASS |
| `git diff --check 3b0855dc..689dfc97 -- '*pair-trading*' '*pair_trading*'` | clean | 05:32Z | - | PASS |
| `git status --porcelain web/e2e/.pair-trading-manifest.json` (main worktree) | `??` | 05:32Z | - | PASS |
| `validate-plan-artifact`, `validate-phase-stub` (this plan) | 0 failures, 0 warnings (at `689dfc97` and at `ffc3ee90`) | 05:32:20Z, 06:34Z | - | PASS |
| `validate-umbrella-state`, `validate-phase-reports` (umbrella) | 0 failures, 0 warnings (at `689dfc97` and at `ffc3ee90`) | 05:32:20Z, 06:34Z | - | PASS |
| `git diff --name-only 689dfc97..ffc3ee90` | test files only (`chart-ink.test.ts`, `css-tokens.ts`, `pair-trading-css.test.ts`) plus 4 process docs; `git diff --check` clean | 06:32:42Z | - | PASS |
| `pnpm --filter web test` (`ffc3ee90`) | 82 files, 810 passed | 06:32:42-06:34:03Z | 70 / 662 | PASS |
| `pnpm --filter web exec tsc --noEmit --incremental false` (`ffc3ee90`) | rc 0 | 06:34:14Z | rc 0 | PASS |

- **narrative.spec.ts:192** ("removing a coin in the screener names the basket at 375px"; `locator.click` hit the 30 s test timeout): a flake outside Pair Trading, not a regression. `narrative.spec.ts` alone on `689dfc97` passed 12/12 (06:20:09-06:23:28Z). On `63169177` it passed 12/12 (06:25:40-06:29:04Z), then failed the same test, 11 passed and 1 failed (06:29:04-06:32:33Z). The first base attempt (06:23:28Z) timed out starting the web server while uv built the new venv; it was discarded.
- **The executor's 12 baseline failures** (narrative My baskets x8, contrast on the narrative baskets page, screener weekly bars / thin-history / BTC leg chart) all passed in this run on `689dfc97`. They are machine- or time-dependent on the baseline side and none touch Pair Trading. So the head's failure set is a subset of the baseline set plus one known flake, which was reproduced on the base.
- **Pair Trading E2E:** every test of `pair-trading-screen.spec.ts` passed in the full run, including the K1 collection-block and co-movement CM10 tests. `/pair-trading` passed `contrast` and `perp-label-scope`.
- **Acceptance coverage (P03-1..P03-30):** each row's named proof exists at `ffc3ee90` and ran green above. Python: `test_screen_golden`, `test_anchors`, `test_screen_store_roundtrip`, `test_screen_router`, `test_screen_states`, `test_no_verdict_contract`, `test_co_movement_{golden,usd,coverage,router}`, `test_bar_store_many`, `test_seed_screen`. Vitest: `CoinGeckoAttribution`, `CoinTable`, `CollectionStatus`, `ScreenView`, `co-movement-view`, `co-movement`, `screen-lines`, `selection`, `chart-ink`. E2E: `pair-trading-screen.spec.ts` (E2 defaults, anchors, manifest values, late start / not covered / break / outlier, legs and counts, hide coin, CG2, K1, CM10, rendered-copy check). Recorded evidence in the report: P03-26 P4 timings (all limits met, cold at most 6.31 s; the restyle changed no API code); P03-12 / P03-19 owner-PC checks E3 and CM11 with figures and sources. These were taken on a store copy before the UI merge.
- **Gaps (not failures):** the Exit Gate's "owner confirmed the Screen view on the PC (User Confirmation)" is not yet recorded. E3/CM11 figures predate the restyle, so the owner's check should be on the new UI. B-i: cold `/collection` 8.18 s is recorded only (R-P03-6). The original Phase 03 forbidden-path list against `3b0855dc` no longer applies as written, because the merge brings perps changes into shared screener/narrative/pairs paths. It was replaced by the shared-lines check against `63169177` above.
- **Concerns:** (1) The diff against `63169177` also carries ~240 committed data snapshots under `api/data/cache/**` and `api/data/attention/probe_records.json`: the bot `chore:` snapshot commits of 2026-11-15/16 on the Pair Trading branch history. None of them changes in `3b0855dc..689dfc97`, so none is Phase 03 work. The merge order should expect them. (2) Four shared files (`api/main.py`, `AppNav.tsx`, `islands/entry.js`, `playwright.config.ts`) are CRLF at `63169177` and LF at head. A plain diff shows each as fully rewritten; with `--ignore-cr-at-eol` only the 28 added lines remain. A later merge into the perps branch or main will see the line-ending churn.
- No tracked file changed in either temp worktree. Both were removed and pruned at the end.
- Verdict: **PASS_WITH_CONCERNS** (no failure beyond the baseline; one proven flake outside Pair Trading; concerns: committed cache snapshots and CRLF→LF churn in four shared files against the perps commit; open: the owner's User Confirmation on the new UI).

### Owner User Confirmation (2026-11-27)

The owner previewed the Screen view in the new Paper/Dusk UI on the PC (preview API and web on ports 8150/3150 from this worktree, against a copy of the pilot store) and confirmed "works". Cold dev-server timings seen: chart loaded in 8.9 s, `/screen` 5.1 s, `/screen/co-movement` 4.2 s, `/collection` 10.0 s (B-i, Phase 02's; fix in the B-h runbook). Phase 03 ✅ VERIFIED; report `phase-03-screen_REPORT_16-11-26.md`.
