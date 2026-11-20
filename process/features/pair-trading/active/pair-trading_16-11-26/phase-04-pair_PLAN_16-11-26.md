---
name: plan:pair-trading-phase-04-pair
description: "Pair Trading - Phase 04: Pair view - ratio with real-width gaps, three separate figures in US dollars, per-venue trading activity, pair context"
date: 16-11-26
metadata:
  node_type: memory
  type: plan
  feature: pair-trading
  phase: phase-04
---

# Phase 04 - Pair (Ratio, Three Figures, Per-Venue Activity)

**Program:** pair-trading
**Umbrella plan:** process/features/pair-trading/active/pair-trading_16-11-26/pair-trading-umbrella_PLAN_16-11-26.md
**Date**: 16-11-26
**Complexity**: COMPLEX (one phase of a 9-phase program)
**Status**: ⏳ PLANNED
**Phase status:** ⏳ PLANNED
**Report destination:** process/features/pair-trading/active/pair-trading_16-11-26/phase-04-pair_REPORT_16-11-26.md (flat in the program task folder)
**SPEC (frozen):** process/general-plans/active/pair-trading_16-11-26/pair-trading_SPEC_16-11-26.md
**Contracts:** pair-trading-contracts_REF_16-11-26.md (sections 3, 6, 7, 8.3-8.6, 9, 10, 13, 14, 17). **Ownership:** phase-blast-radius-registry.md (Phase 04 rows)

**TL;DR:** After this phase there is a second view, Pair, at `/pair-trading/pair`. With a long and a short leg chosen it shows the ratio of the two prices over time, with a missing bar on either leg left as a gap at its real width; three separately named figures since the anchor (the ratio change, the result of holding fixed dollar amounts with your split, and each leg's own change), all from US-dollar prices; trading activity per leg and per exchange, each exchange on its own row and never added together; and numbers for how the legs have moved together. The ratio is never called profit or loss, and the fixed-amount result is labelled "before fees, funding, borrowing and slippage". Activity sources need your approval before any call.

**Added 20-11-26 (owner decision, CR-CM-1, REF 17):** the pair context also shows each leg's beta to BTC and residual volatility, the pair's own trailing 30-day spread volatility, and the BTC exposure at your chosen split (`wl * beta_long - (1 - wl) * beta_short`, arithmetic printed). No "neutral" split is computed.

Quick links: [Purpose](#purpose) / [Entry Gate](#entry-gate) / [Checklist](#implementation-checklist) / [Acceptance Criteria](#acceptance-criteria) / [Exit Gate](#exit-gate) / [Verification Evidence](#verification-evidence) / [Handoff](#resume-and-execution-handoff)

---

## Purpose

The trader judges a pair, not two coins (US-4, US-5; SPEC outcomes 12-14, 16). This phase owns AC-6 (ratio only where both legs are priced, gaps at real width), AC-7 (three separately labelled figures that match hand-computed values where they differ) and AC-8 (activity per exchange, never summed, missing measures named). It creates the Pair page that Phase 08 (conditions strip) and Phase 07 (evidence panel) later add to, and it adds the activity collection job to the Phase 02 collector by one line in `collector_jobs.py`.

What this phase is not: no evidence panel (Phase 07, AC-9), no conditions strip (Phase 08), no computed pick, no sizing advice, no hedge ratio, no cointegration statistic (that is `/pairs`, untouched).

Leg co-movement context (owner decision 2026-11-20, CR-CM-1, REF 17): an owner-approved addition beyond the frozen SPEC's wording of outcome 16, recorded as an owner decision in the umbrella and REF 17, not as a SPEC edit. It reads Phase 03's `co_movement.py` and adds only pair-level figures. The research behind it found the pair's own trailing 30-day spread volatility to be the best predictor of its later spread swing; the site shows that number as a fact, with no forecast attached.

## Overview

Context loaded for this plan: the umbrella, the contracts REF (as amended 16-11-26), the registry, the Phase 01 plan and the frozen SPEC (outcomes 12-14, 16, AC-6, AC-7, AC-8, AC-19, AC-20, C-3, C-4, C-7, C-9, C-10, C-11, C-12, C-20). To load at RESEARCH: the process context files in the handoff and the Phase 01-03 reports.

Inputs from earlier phases (re-read at RESEARCH):

| Need | Where |
|---|---|
| US-dollar bars, gaps, conversion gaps | `api/data/pair_trading/bar_store.py :: read_usd_bars`, `read_bars`, `primary_series` (Phase 02) |
| Anchor and baseline states | `api/analytics/pair_trading/anchors.py :: resolve_anchor`, `baseline` (Phase 03) |
| Budget, source gate, collector job type and job list | `budget.py`, `sources.py`, `collector.py :: Job`, `collector_jobs.py` (Phase 02) |
| `long`, `short`, `anchor`, `tf`, `wl`, `n` | `web/lib/pair-trading/selection.ts` (Phase 01, frozen; `n` = gross dollar notional, default 1000) |
| `btc-reference` series | `identity.json` `references` block (Phase 02) |

### Frozen formulas used (REF 8.5)

On bars where both legs have a US-dollar bar (inner join on `ts_open`):

- `R_t = close_usd_L,t / close_usd_S,t`; `R_0 = open_usd_L / open_usd_S` at the anchor bar; ratio change `= R_t / R_0 - 1`.
- `r_L = close_usd_L,t / open_usd_L,0 - 1`, `r_S = close_usd_S,t / open_usd_S,0 - 1`.
- Fixed dollar amounts: `N * (w_L * r_L - w_S * r_S)` dollars and the fraction `w_L * r_L - w_S * r_S`; `w_L = wl`, `w_S = 1 - wl`, `N = n`. Both are always returned.
- Same native quote on both legs: the conversion cancels in the ratio and the native ratio is used. Different quotes: both legs are converted. A USDT price is never divided by a USDC price.

### Technical defaults set by this plan (confirmed at INNOVATE)

| Item | Default | Reason |
|---|---|---|
| Ratio time axis | `times[]` is the full fixed grid from the anchor to the newest completed bar; `values[i]` is `null` inside a gap; `gaps[]` lists `{start, end}` where `start` is the open time of the first missing bar and `end` the close time of the last missing bar | Missing time keeps its real width (AC-6) |
| Late-start leg | If either leg's baseline is `own_start`, `anchor-not-covered` or `conversion-unavailable`, the pair figures take that state and no figure is computed from a different start | REF 8.5: both legs must have the anchor bar |
| Buyer- and seller-initiated volume | Buyer-initiated = the source's taker-buy volume; seller-initiated = volume minus taker-buy volume from the same bar of the same venue, marked as derived from those two source fields | SPEC outcome 14, C-20 wording |
| Perp-to-spot gap | Computed only from a perp price and a spot price of the **same venue**, same timestamp bucket, both with verified identity; otherwise `unavailable-input` | Exchanges are never combined |
| Context window | `cm` (REF 7, 17.2): bar size `1h`/`4h`/`1d` and window `7d`/`30d`/`90d`, default `1h-30d`; a value needs at least 80% of the window's returns (`co_movement.coverage_ok`), otherwise `not-enough-history` with the counts; replaces the earlier "minimum set at RESEARCH" (owner 2026-11-20) | SPEC outcome 16; REF 17 |
| Activity history | Forward-only store; a measure before its first sample reads `not-collected-yet` | C-11 |

### Execution strategy (vc-agent-strategy-compare, Simple Mode, recorded 16-11-26)

| Signal | Present | Evidence |
|---|---|---|
| S1 multi-package (3+) | No | `api/` and `web/` only |
| S2 schema/API surface | Yes | three new endpoints, a new store |
| S3 3+ viable directions | No | formulas frozen; activity measures fixed by the REF |
| S4 phase program | Yes | 9 phases |
| S5 depth requested | No | |
| S6 high-risk class | Yes | public API, external-source trust boundary, a new job in a running collector |
| S7 5+ files | Yes | about 35 new files, 8 files by transfer |

Score 4/7 (HIGH).

| Strategy | Agent count | Verdict |
|---|---|---|
| Sequential | 7 (one per loop step) | **Chosen.** Pair analytics, activity and web all meet in one page, one seeder and one spec; activity adapters wait on owner approvals and pinned shapes. |
| Parallel subagents | 1 + 3 (pair analytics, activity, web) + 1 merge = 5 for EXECUTE | Rejected: the three slices share the model file, the seeder and the page; no subagent is allowed without the owner. |
| Workflow | P7 x A1 x I1 = 7 | Rejected: no workflow runner in this harness. |
| Agent team | M3 x R1 = 3 | Right by score, but team tooling is unavailable here. |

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

- Phases 01, 02 and 03 are ✅ VERIFIED.
- This plan's `## Validate Contract` is written by vc-validate-agent (PVL). Today it is a placeholder, so EXECUTE is blocked. The PVL must cover the co-movement context added 20-11-26 (CR-CM-1, Steps B1-B5).
- The owner said "ENTER EXECUTE MODE" for Phase 04.
- Activity source approvals recorded, one per source, each with `collect`, `retain` and `display` scope, after Step 0 presents the candidates. Steps A, B and the web for the ratio need no approval; Step C adapters are built only for approved sources.
- The host shares approved at Phase 02 (rows of `budget_shares.json`, REF 9) still hold with the activity job's added weight (shown at Step 0.4); if not, the owner approves a changed share or a slower cadence first. An activity source on a host without a row gets that row only after this phase records the host's caller inventory in its report and the owner approves the share.
- A work branch from the agreed base with a saved test baseline; shared files received by transfer.

---

## Blast Radius

Exact list: `phase-blast-radius-registry.md`, section "Phase 04". Summary:

- New: `api/analytics/pair_trading/pair.py`, `activity.py`, `pair_context.py`; `api/data/pair_trading/activity_<source>.py` (one per approved source), `activity_store.py`; `api/models/pair_trading/pair.py`; `api/routers/pair_trading/pair.py`; `api/scripts/pair_trading_seed/pair.py`, `api/scripts/pair_trading_probe_activity.py`; `api/tests/pair_trading/test_pair*.py`, `test_activity*.py`, `fixtures/activity/**`; `web/app/pair-trading/pair/page.tsx`; `web/components/pair-trading/pair/**`; `web/islands/pair-trading-ratio.svelte`; `web/lib/api/pair-trading/pair.ts`; `web/lib/types/pair-trading/pair.ts`; `web/e2e/pair-trading-pair.spec.ts`; vitest files.
- By transfer, own lines only: `api/routers/pair_trading/__init__.py` (one import, one include), `api/scripts/seed_e2e_pair_trading.py` (one call), `api/data/pair_trading/sources.json` (own activity rows), `api/data/pair_trading/collector_jobs.py` (one line), `api/tests/pair_trading/no_verdict.py` and `test_no_verdict_contract.py`, `web/lib/pair-trading/views.ts` and `web/components/pair-trading/SectionNav.tsx` (adds Pair; sub-navigation now renders two links), `web/islands/entry.js` (one mount export), and only if needed `api/data/pair_trading/budget_shares.json` (a row for a host without one, or an owner-approved share change recorded in that row; REF 9).
- Risk tier: RT4 (a new job in the running collector on the owner's PC, new external endpoints, new store) plus Playwright.
- Not touched: `collector.py`, `budget.py`, `bar_store.py`, `anchors.py`, `co_movement.py` (read only, Phase 03), `selection.ts`, `common.py`; the registry's forbidden list, in particular everything under `/pairs` (`api/routers/pairs.py`, `api/analytics/cointegration/**`, `web/app/pairs/**`, `web/lib/api/pairs.ts`) and `api/data/cache/perp/**`.

---

## Implementation Checklist

Each step ends with its own test gate. Names are from the contracts REF. Every figure is computed in Python. Every API test module has a module-level autouse fixture depending on `isolated_cache`; no test reaches the network.

### Step 0 - Pre-phase research (RESEARCH loop step; present findings and STOP)

- [ ] 0.1 Re-read the Phase 01-03 reports and the inputs table; record drift. Confirm `n` and `wl` parse as REF 7.
- [ ] 0.2 Read each activity candidate's documentation and terms (read-only), per REF 6: Binance USD-M and spot (kline taker-buy volume, open interest, funding, mark and index price), Bybit documented endpoints, Hyperliquid `metaAndAssetCtxs`. For each measure of REF 10 (`volume`, `buyer_initiated_volume`, `seller_initiated_volume`, `open_interest`, `funding_rate`, `perp_spot_gap`) record: which documented field provides it, its unit, whether history exists or it is a current-value snapshot only, request weight, and which measures the source does **not** provide. No data endpoint is called.
- [ ] 0.3 Re-read the perp lane's plan read-only: this phase collects its own `metaAndAssetCtxs` copy inside its share and reads nothing under `cache/perp/**` (D-PT-5 unanswered means separate copies).
- [ ] 0.4 Weight plan for the activity job: requests and weight per cycle per host for the eligible count, cadence, added to the Phase 02 steady state; show it fits each approved share.
- [ ] 0.5 Read `web/islands/pair-trading-screen.svelte` and the chart library's time-scale behaviour: confirm a true time axis (position proportional to time) is available without a new dependency.
- [ ] 0.6 Set the context window bounds and the minimum bar count; check planned field, enum and copy names against the guard tests and REF 13 (`buyer_initiated_volume` / `seller_initiated_volume` wording, no "pressure", no profit-or-loss label on the ratio).
- [ ] 0.7 Record the test baseline. Present the candidates, the measure-by-source table and the approval questions to the owner. PAUSE.

### Step A - Pair analytics (ratio, gaps, three figures)

- [ ] A1. `api/analytics/pair_trading/pair.py :: build_pair(long, short, anchor, tf, wl, n, now) -> PairResult`: resolve the anchor through `anchors.py`; read both legs with `read_usd_bars` on their primary series; inner-join on `ts_open`; `R_0` from the anchor bar opens; ratio values at bar close times on the full grid, `null` where either leg's bar or its conversion bar is missing; `gaps[]` with real start and end. Same-quote legs use the native ratio; different quotes convert both.
- [ ] A2. Three separately named results, each `Sourced[float]` with both legs' provenance including `fx_source_id` and `fx_observed_at`: `ratio_change`; `fixed_amount_result_fraction` and `fixed_amount_result_usd` (for `n`, echoed back with `wl`); `long_change` and `short_change`. The label key for the fixed-amount result resolves to "before fees, funding, borrowing and slippage". No field or text key names the ratio as profit or loss.
- [ ] A3. States: a leg `identity-unverified`, `no-market-data-source`, `not-collected-yet`, `source-unavailable` or `stale` propagates to the figures with the leg named; either leg's baseline `anchor-not-covered`, `own_start` or `conversion-unavailable` makes the pair figures that state with the reason naming the leg; if the newest bar is a gap the figures are computed at the last bar where both legs are priced and carry that bar's time. `long == short` and an unknown symbol are rejected by the router.
- [ ] A4. Golden tests `test_pair_golden.py`, both worked checks of REF 8.5, expected values written as hand-worked fractions in comments:

| Case | Inputs | `long_change` | `short_change` | `ratio_change` | 50/50 fraction (dollars at `n` = 1000) | 70/30 fraction (dollars at `n` = 1000) |
|---|---|---|---|---|---|---|
| one quote | L 100 -> 120, S 50 -> 45, both USDT, conversion constant at 1 | +20.000% | -10.000% | 2.0 -> 2.6667 = +33.333% | +15.000% (+150.00) | +17.000% (+170.00) |
| two quotes | L USDT 100 -> 120, USDT/USD 1.000 -> 0.999; S USDC 50 -> 45, USDC/USD 1.000 -> 1.001 | +19.880% (100.00 -> 119.88) | -9.910% (50.000 -> 45.045) | 2.0000 -> 2.6613 = +33.067% | +14.895% (+148.95) | +16.889% (+168.89) |

  The two-quote test also asserts the unconverted figures (+33.333%, +15.000%, +17.000%) are **not** returned; `n` = 2500 scales the dollar figure only (+372.375 at 50/50 in the two-quote case) and leaves the fraction unchanged; the three figures differ from each other in both cases; a one-quote case with a moving shared conversion rate gives the same `ratio_change` by the native path and by the converted path while `long_change` and `short_change` use the converted prices.
- [ ] A5. Gap-geometry test `test_pair_gaps.py` (1h bars, anchor 00:00, ten bars, long leg missing the bars opening 03:00 and 04:00): `gaps == [{start: 03:00, end: 05:00}]`; `values` are `null` exactly at the 04:00 and 05:00 close points; the values at 03:00 and 06:00 equal the hand-computed ratios for those bars; `times` has all eleven points (anchor plus ten closes) with constant one-hour spacing, identical to the ungapped fixture's `times`; a missing conversion bar on the short leg at another bar is a second gap with its own start and end; a gap on both legs over the same bars is one gap; nothing is carried across.
- [ ] A6. `test_pair_states.py`: one case per state in A3; store round trip (bars written with `write_bars`, read back, then computed).
- [ ] A7. Run the touched test files - green.

### Step B - Pair context (co-movement)

- [ ] B1. `api/analytics/pair_trading/pair_context.py :: build_context(long, short, cm, wl, now)`: through Phase 03's `co_movement.py` (`paired_log_returns`, `co_movement_stats`, `coverage_ok`; read only, never re-implemented): the correlation of log returns of the two legs; each leg's `corr_btc` with 95% range, `beta_btc` and `residual_vol_per_day` against `btc-reference`; each leg's BTC-relative change over the window (REF 8.4 `mode=btc` formula). Each result carries the window start and end, `bars_used` and `bars_expected`. Bars missing on either side are dropped pairwise, never filled; under 80% coverage gives `not-enough-history` with the counts.
- [ ] B2. Pair additions (REF 17.1): `pair_spread_vol_per_day` = `std(r_L - r_S) * sqrt(bars per day)` over the trailing 30 days at the `cm` bar size (native prices allowed only for same-quote legs, an exact cancellation); `btc_exposure_at_split` = `wl * beta_L - (1 - wl) * beta_S` with `wl` echoed and the arithmetic returned as a text key with the three numbers. Either beta missing makes the exposure `unavailable-input` naming the leg.
- [ ] B3. Tests `test_pair_context.py`, with the Phase 03 six-return fixture (expected values as hand-worked fractions in comments): long C, short S, BTC as in Phase 03 Step CM3, 1h bars.

| Figure | Hand working | Expected |
|---|---|---|
| leg-leg correlation | `S_cs / sqrt(S_cc * S_ss)` | 0.844322 |
| beta long, beta short | `S_cb / S_bb`, `S_sb / S_bb` | 13/7 = 1.857143, 19/35 = 0.542857 |
| residual volatility per day, long and short | as Phase 03 CM3 | 0.038840, 0.018016 |
| pair spread volatility per day | `std(r_c - r_s) * sqrt(24)`, spread returns 0.020, -0.025, 0.030, 0.015, -0.030, 0.030 | 0.132966 |
| BTC exposure at `wl` = 0.5 | `0.5 * 13/7 - 0.5 * 19/35` | 23/35 = 0.657143 |
| BTC exposure at `wl` = 0.7 | `0.7 * 13/7 - 0.3 * 19/35` | 199/175 = 1.137143 |

  Also: a perfectly co-moving pair gives 1 and an opposite pair -1; the bar count excludes a gapped bar's returns; 575 of 720 gives `not-enough-history`, 576 a value; a zero-variance leg gives `unavailable-input`, not a division error; BTC series absent gives `unavailable-input` for the BTC rows and the exposure only, while the leg-leg correlation and spread volatility still compute; same-quote spread volatility equals the converted path; changing `wl` changes only the exposure; the response has no "neutral split", hedge ratio or verdict field.
- [ ] B4. Run the touched test file - green.
- [ ] B5. Web (inside Step E): the context block shows per leg correlation with BTC and its 95% range, beta and residual volatility, the leg-leg correlation, "Pair spread volatility (30 days)" and "BTC exposure at this split" with its arithmetic ("0.5 x 1.86 - 0.5 x 0.54 = 0.66"), each with bars used and window; "Past data only; not a forecast."; the `cm` control shared with Screen; vitest for each state and for the exposure changing with `wl`, rendered copy checked against REF 13 and its co-movement word list.

### Step C - Per-venue activity (adapters only for approved sources)

- [ ] C1. `sources.json`: this phase's activity rows with approval records, `stale_after_seconds` and validated hosts; unapproved candidates stay `pending` with no adapter file.
- [ ] C2. `api/data/pair_trading/activity_store.py`: forward-only, append-only samples per `(coin_id, source_id, market, measure)` under `cache/pair_trading/activity/`, with the source's own time, fetch time and unit; atomic writes; UTC-pinned reads; nothing is back-filled or resampled. `read_latest(coin_id)` and `read_range(...)`.
- [ ] C3. `api/data/pair_trading/activity_<source>.py` per approved source: `sources.permits` (refusal builds no client), `budget.acquire`, request, `budget.report`; allow-list projection of the documented fields only; quantities expressed per coin through the identity `multiplier`; a field the source does not provide is absent from the projection, never defaulted.
- [ ] C4. `api/data/pair_trading/collector_jobs.py`: one line adding the activity job (cadence and priority below the bar sweeps). `collector.py` is not edited. The job samples every verified `(coin, venue market)` and records per-source status.
- [ ] C5. `api/analytics/pair_trading/activity.py :: build_activity(long, short, now)`: per leg, one row per venue with a verified market, each row naming the venue and market, with `volume`, `buyer_initiated_volume`, `seller_initiated_volume`, `open_interest`, `funding_rate`, `perp_spot_gap` as `Sourced` values with unit, period and observed time. States: `missing` (the source answered and has no such field for this coin), `not-collected-yet`, `identity-unverified` (no figure), `source-unavailable` with the last sample dated, `stale`, `unavailable-input` (perp-to-spot gap without a verified same-venue spot market), `source-not-approved`. The result type has no total, sum, average or combined field across venues, and no function in the module adds values from two venues.
- [ ] C6. Tests `test_activity_store.py` (write then read back; append-only; no sample invented between two samples), `test_activity_<source>.py` on recorded-shape fixtures under `fixtures/activity/` (projection, per-coin unit for a thousand-unit market, no client for an unapproved source, acquire before and report after, 429 handled) with one opt-in `-m integration` real-shape pin each, `test_activity.py` (per-venue-activity scenario: two exchanges with different values for the same coin appear as two named rows with their own values; a third exchange without open interest reads `missing` for it; the response schema is asserted to contain no field whose name holds total, sum, aggregate or combined; the seller-initiated figure equals volume minus taker-buy volume of the same venue, hand-computed; the perp-to-spot gap is hand-computed from one venue's two prices and is `unavailable-input` when the spot market is on another venue only), `test_activity_job.py` (fake clock: the job runs from `collector_jobs.py`, stays inside the share together with the bar sweeps, and its failure does not stop them).
- [ ] C7. `api/scripts/pair_trading_probe_activity.py` (owner PC, read-only network, approved sources only, through the ledger, stops at the first 429): fetches a small sample per source, compares real shapes with the fixtures, lists which measures each source really provides, writes a dated report under `cache/pair_trading/probe_activity/`.
- [ ] C8. Run the touched test files - green.

### Step D - Models, router, gate lists

- [ ] D1. `api/models/pair_trading/pair.py`: `PairResponse` (`ratio: {times[], values[], gaps[]}`, `ratio_change`, `fixed_amount_result_usd`, `fixed_amount_result_fraction`, `fixed_amount_label_key`, `long_change`, `short_change`, `anchor_resolved`, `tf`, `wl`, `n`, `sources`, `generated_at`), `PairActivityResponse`, `PairContextResponse` (with the REF 17.4 additions: per leg `corr_btc`, `beta_btc`, `residual_vol_per_day`; pair `pair_spread_vol_per_day`, `btc_exposure_at_split`, `wl`; each with its `WindowSpan`).
- [ ] D2. `api/routers/pair_trading/pair.py`: `GET /pair?long=&short=&anchor=&tf=&wl=&n=`, `GET /pair/activity?long=&short=`, `GET /pair/context?long=&short=&tf=&window=&wl=`; store reads only; 404 unknown symbol, 422 malformed, equal legs, `wl` outside (0, 1), `n` not positive, span above the Phase 03 point limit, `tf`/`window` outside REF 17.2 (incl. `1d` with `7d`). `__init__.py`: one import and one include.
- [ ] D3. Gate lists: the three response models and seeded requests added to `no_verdict.py` and `test_no_verdict_contract.py`.
- [ ] D4. Tests `test_pair_router.py`: shapes; validation cases; the three figures are three distinct fields with distinct label keys; one failed activity source marks only its venue rows; a failed bar source for one leg marks the pair figures with the leg named; the path list is the earlier phases' paths plus these three.
- [ ] D5. Run the touched test files with the three existing guard tests - green.

### Step E - Web: Pair view

- [ ] E1. `web/lib/types/pair-trading/pair.ts`, `web/lib/api/pair-trading/pair.ts`.
- [ ] E2. `web/components/pair-trading/pair/ratio-geometry.ts`: pure mapping from `times`, `values`, `gaps` to drawing data on a linear time scale (x proportional to time), line segments broken at `null`, and a shaded band per gap from its `start` to its `end`. `web/islands/pair-trading-ratio.svelte` and one mount export in `entry.js`.
- [ ] E3. `web/app/pair-trading/pair/page.tsx` and `web/components/pair-trading/pair/**`: leg header (long, short, each with source, quote and conversion source); ratio chart titled "Price ratio (long / short)"; split control (`wl`) and amount control (`n`) through `usePairSelection()`; three figure cards titled "Ratio change", "Fixed-amount result" and "Each leg's change", the second showing the dollar figure for `n`, the percent of `n`, the split, and the line "before fees, funding, borrowing and slippage"; a fixed sentence "The ratio change is not the profit or loss of a position"; activity table per leg with one row per exchange, the exchange named in each row, a unit and time per cell, and named missing states through `ValueCell`; no totals row; context block with window and bar count; an empty state asking for two legs when either is missing. `views.ts` and `SectionNav.tsx`: Pair is added, so the sub-navigation shows Screen and Pair.
- [ ] E4. Vitest: `ratio-geometry` (the x positions of the bars on both sides of a gap equal their positions in the ungapped fixture; the gap band's width equals two bar widths; no segment crosses the gap); figure cards (three distinct titles, the costs line present, dollar and percent both shown, the amount echoed); render branches (each state of A3 and C5, `not-enough-history`, API error keeps the last data with a dated note, no legs chosen); the activity table has no totals row for a two-venue fixture; rendered-copy check against the forbidden word list plus "profit" and "loss" appearing only inside the fixed sentence; mutation-check each distinct branch once.
- [ ] E5. Run `pnpm --filter web test` for the touched files, `pnpm --filter web exec tsc --noEmit --incremental false`, `cd web && pnpm build:islands` - green.

### Step E2 - CoinGecko rows 2 and 3 (owner 19-11-26; storage and cadence owner 20-11-26, O-CG-STORE and O-CG-ENC; REF 16)

- [ ] CG0. RESEARCH: re-read the Demo pages for `/coins/{id}/tickers` (with `depth=true`) and `/derivatives` and the terms (4.2(i), 4.3, 6.1); on the owner's PC record the pages per coin for row 2 (76 coins) and recompute REF 16.2: row 2 is budgeted at ~2,459 calls a month for one page per coin per daily refresh, with ~1,350 left under the 9,500 cap (about 41 extra coin-pages per daily cycle). The cadence cannot go below daily (O-CG-STORE); if the measured total passes 9,500, STOP and send the numbers to the contract owner for an owner choice (page limit per coin, an `exchange_ids` filter, or fewer coins). Nothing is trimmed silently.
- [ ] CG1. `sources.json`: `coingecko-tickers` and `coingecko-derivatives` written as REF 16.5 states (approved 2026-11-19, collect, retain, display, `retain_raw` false, `key_required` true); their ids added to this phase's constant in the sources-gate assertion (R-1 pattern).
- [ ] CG2. `api/data/pair_trading/activity_coingecko_tickers.py` (row 2) through Phase 06 Stage 1's `coingecko_client.py`: allow-list projection of REF 16.1 row 2, rows keyed by the requested CoinGecko id and labelled "<venue> via CoinGecko"; stored only through Phase 06 Stage 1's `coingecko_store.py` under source id `coingecko-tickers` (DPAPI-encrypted at rest; newest copy per coin kept, older copies pruned after 48 h; REF 16.4), never in clear text in the activity store; never joined to a verified bar market and never summed with a venue's own row. A value older than 24 h reads `stale` (`CoinGecko value older than 24 h`); a file that fails to decrypt reads `source-unavailable` (`stored CoinGecko file unreadable`), value `None`.
- [ ] CG3. `api/data/pair_trading/activity_coingecko_derivatives.py` (row 3): projection of row 3, stored the same way through `coingecko_store.py`; a ticker attaches to a coin only when (`market`, `symbol`) equals a `verified` perp row in `identity.json` (REF 5 rules 9 and 10); every other ticker is `identity-unverified` and yields no figure.
- [ ] CG4. Two job lines in `collector_jobs.py` (by transfer): row 2 daily (O-CG-STORE 20-11-26; was twice daily) as an hourly check that requests at most 4 coins whose newest stored copy is older than 23 h, oldest first (each extra page of a coin counts against the same tick); row 3 every 4 h. This phase's own lines in the shared job-list assertion `test_collector.py::test_the_committed_job_list_is_explicit_and_ordered` (registry R-4: one constant with its expected factories, appended after Phase 06 Stage 1's; no other phase's line changes). After the pull the owner restarts the collector so the new lines load.
- [ ] CG5. Tests `test_activity_coingecko_tickers.py`, `test_activity_coingecko_derivatives.py` (fixtures under `fixtures/activity/coingecko/`): projection drops `trust_score` and every unlisted field (REF 13 list); key only in the `x-cg-demo-api-key` header and never in logs; `Demo key missing`, `Demo key rejected` and `monthly-budget-reached` give `source-unavailable` with that reason and no request; an unmatched derivative symbol is `identity-unverified`; `/pair/activity` shows a "via CoinGecko" row next to a venue's own row without a total. Storage (fixed clock, fake codec): a ticker row with `observed_at` exactly 24 h old reads `ok`, at 24 h + 1 s reads `stale` with reason `CoinGecko value older than 24 h`; a stored copy exactly 48 h old is kept and one at 48 h + 1 s is pruned (the newest is never pruned); a damaged or undecryptable file reads `source-unavailable` (`stored CoinGecko file unreadable`) with value `None`, never 0; the bytes on disk are not plain JSON; the row-2 job takes at most 4 coins per tick, those older than 23 h.
- [ ] CG6. Owner-PC: one real call per row through `pair_trading_probe_activity.py`; shapes compared with the allow-lists and recorded, with the pages per coin for row 2.

### Step F - Seeder, E2E, owner-PC probe

- [ ] F1. `api/scripts/pair_trading_seed/pair.py` (`seed`, `check`) and one call in `seed_e2e_pair_trading.py`: through the real writers and the real analytics, a one-quote pair and the two-quote worked case with their manifest values, a leg with a two-bar gap, a pair whose short leg is `anchor-not-covered`, two venues with different activity values for one leg, a venue without open interest, an `identity-unverified` venue row, a pair with too few bars for context. `check()` fails naming any missing state; `test_seed_pair.py` proves it.
- [ ] F2. `web/e2e/pair-trading-pair.spec.ts`: the Pair link appears in the sub-navigation and opens the view with the legs chosen on Screen; the three cards show the manifest values for the two-quote case at 50/50 and after changing the split to 70/30; changing the amount changes the dollar figure and not the percent; the costs line and the ratio sentence are visible; the gap band is present and the neighbouring bars' positions (read from the island's exposed geometry) match the manifest; the activity table shows two exchange rows with different values, a named missing state, and no totals row; the `anchor-not-covered` pair shows its reason and no figure; reload keeps legs, anchor, timeframe, split and amount; no Timeline link, evidence panel, headline or conditions element; visible text has no forbidden word.
- [ ] F3. Owner runs `pair_trading_probe_activity.py` on the PC for each approved source; report path and the measure-by-source result recorded; fixtures corrected if a real shape differs, and the tests re-run.
- [ ] F4. Owner-PC check on real data: the activity job runs for at least one hour inside the shares; open the Pair view for two real pairs (one same-quote, one cross-quote if the approved sources provide both) and record the three figures, the conversion sources and the activity rows per exchange.
- [ ] F5. Full gates once (Exit Gate).

---

## Acceptance Criteria

| ID | Criterion | Proven by |
|---|---|---|
| P04-1 (AC-6) | The ratio is shown only for bars where both legs have a US-dollar price and matches hand-computed values | pair-ratio golden-value scenario: `test_pair_golden.py`, `test_pair_gaps.py` |
| P04-2 (AC-6) | A bar missing on either leg (or its conversion) is a gap with its real start and end; the line breaks; the time axis keeps the gap's width and the neighbouring bars keep their positions | pair-ratio golden-value scenario: `test_pair_gaps.py`; vitest `ratio-geometry`; E2E geometry assertion |
| P04-3 (AC-7) | Ratio change, fixed-amount result and each leg's change are three separately labelled figures matching both worked checks (one quote, two quotes) at 50/50 and 70/30 | ratio-versus-position-result golden-value scenario: `test_pair_golden.py`; E2E manifest values |
| P04-4 (AC-7, C-4) | The fixed-amount figure carries "before fees, funding, borrowing and slippage"; the ratio is nowhere labelled profit or loss | `test_pair_router.py` label keys; vitest; E2E |
| P04-5 (REF 8.5, 8.6) | Cross-quote legs are converted; unconverted figures are proven not returned; a USDT price is never divided by a USDC price | `test_pair_golden.py` two-quote assertions |
| P04-6 (AC-8) | Activity is shown per leg and per exchange with the exchange named; no figure is a sum across exchanges; no total field exists | per-venue-activity scenario: `test_activity.py` schema and two-venue cases; vitest no-totals; E2E |
| P04-7 (AC-8) | A measure a source does not provide reads as a named missing state, never zero or blank | per-venue-activity scenario: `test_activity.py`; vitest; E2E |
| P04-8 (AC-8 live leg) | Real response shapes are pinned on the owner's PC for each approved activity source | `pair_trading_probe_activity.py` report; opt-in integration pins (Hybrid) |
| P04-9 (SPEC outcome 16; owner decision 2026-11-20, REF 17) | Co-movement of the legs and of each leg against BTC is shown with window and bars used; under 80% coverage reads "not enough history"; each leg's beta and residual volatility, the pair's trailing 30-day spread volatility and the BTC exposure at the split match hand-computed values | `test_pair_context.py` (B3 table); vitest B5 |
| P04-15 (REF 17.3, 13; AC-19) | No neutral split, hedge ratio, pair score or forbidden co-movement word in `/pair/context` or the context block | `test_no_verdict_contract.py` with the co-movement list; vitest and E2E rendered copy |
| P04-10 (part of AC-19) | No verdict field, value or wording in the three endpoints or the Pair view; "buyer-initiated / seller-initiated volume" wording only | `test_no_verdict_contract.py` with this phase's lists; vitest and E2E rendered-copy checks; three existing guards |
| P04-11 (part of AC-20) | With one activity source, one bar source or the conversion source failed or stale, only that area is marked with its time, last good data stays dated | pair source-failure-and-staleness scenario: `test_pair_router.py`, `test_pair_states.py`, `test_activity.py`, vitest |
| P04-12 (C-12, C-10) | No request to an unapproved source; the activity job stays inside the host shares | `test_activity_<source>.py`, `test_activity_job.py`; owner-PC check F4 |
| P04-13 (C-9) | `collector.py` is unedited; nothing under `cache/perp/**` or `/pairs` is read or changed | `git diff --stat` gate |
| P04-14 (REF 16 rows 2, 3) | CoinGecko ticker and derivative rows are shown per venue labelled "via CoinGecko", never summed; a derivative row attaches only to a `verified` perp market; excluded fields never reach disk; the three failure reasons are named; row 2 refreshes daily; values are `stale` past 24 h; stored files are DPAPI-encrypted and a decrypt failure reads `source-unavailable`, never 0 (O-CG-STORE, O-CG-ENC 20-11-26) | Step CG5 tests; owner-PC record CG6 |

---

## Exit Gate

Run once, after the last edit, from the repo root (RT4 plus Playwright):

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
# Expected: exit 0, the pair-trading-ratio island built

cd web && SCREENER_REFRESH_WORKER=0 pnpm test:e2e -- pair-trading-pair pair-trading-screen pairs
# Expected: all pass; pairs.spec.ts unmodified

git diff --stat <base>..HEAD -- api/data/pair_trading/collector.py api/data/pair_trading/budget.py api/data/pair_trading/bar_store.py api/analytics/pair_trading/anchors.py api/analytics/pair_trading/co_movement.py web/lib/pair-trading/selection.ts api/models/pair_trading/common.py api/routers/pairs.py api/analytics/cointegration web/app/pairs web/lib/api/pairs.ts api/data/cache/perp .github
# Expected: empty
```

- All checklist items checked; hand workings for both worked checks and the gap case are in the test files.
- Activity source approvals, the probe report (F3) and the real-data check (F4) recorded.
- Regression: Phase 01-03 gates and `/pairs` E2E pass unchanged.
- Independent tester re-ran the gates; the owner confirmed the Pair view on the PC (User Confirmation).
- Phase report written to the report destination above.

What green proves: AC-6, AC-7 and AC-8 on seeded data and on real approved sources. What it does not prove: the evidence panel (AC-9, Phase 07); any result after fees, funding, borrowing or slippage; activity for venues whose source was not approved.

---

## Blockers That Would Justify BLOCKED Status

- Phase 01, 02 or 03 not VERIFIED, the validate-contract still a placeholder, or no "ENTER EXECUTE MODE" from the owner.
- No activity source approved: Steps A, B and the ratio web can finish, the phase stays at 🧪 TESTING; AC-8 is not passed on fixtures or on a blanket "unavailable" table.
- The activity job cannot fit the approved host shares at any useful cadence.
- A true time axis cannot be drawn without a new dependency.
- No cross-quote real pair exists on approved sources: the two-quote case is proven on the seed only and this is stated to the owner.
- A needed edit falls outside the Phase 04 registry rows, or would change `collector.py`, `bar_store.py`, `anchors.py`, `selection.ts` or `common.py`.
- An existing guard test, `pairs.spec.ts` or an earlier phase's gate fails because of this phase's change.

---

## Phase Loop Progress

Orchestrator reads this before deciding which subagent to spawn next. The canonical 7-step inner loop
`R → I → P → PVL → E → EVL → UP` SKIPS SPEC (SPEC ran once in the outer program loop).

- [ ] 1. RESEARCH — research-agent: Step 0 done; Phase 01-03 reports read; test context loaded; plan drift checked; candidates and findings shown to the owner
- [ ] 2. INNOVATE — innovate-agent: approach confirmed against the contracts REF; Decision Summary written
- [ ] 3. PLAN-SUPPLEMENT — plan-agent: this plan updated with the approved activity sources, the measure-by-source table and the window bounds; Inner Loop Refresh Note if sections changed (or "n/a — research clean")
- [ ] 4. PVL — vc-validate-agent: full V1-V7; validate-contract written per `.claude/skills/vc-validate-findings/references/example-validate-output.md` (Status / Gate / Plan updates applied / Execute-agent instructions / Test gates / High-risk pack / Backlog artifacts / Known gaps / Accepted by); then STOP for the owner
- [ ] 5. EXECUTE — only after the owner's "ENTER EXECUTE MODE" for Phase 04; all checklist items done; per-step test gates green
- [ ] 6. EVL — independent tester: all gates green; regression checked; EVL HANDOFF SUMMARY written
- [ ] 7. UPDATE PROCESS — phase report written, umbrella state updated, commit done; then STOP for the owner

**Validate-contract required before execute.** If step 4 (PVL) is unchecked or `## Validate Contract`
reads "(placeholder — vc-validate-agent writes this section before EXECUTE)", the orchestrator must
spawn vc-validate-agent first. A partial contract missing Plan updates applied / Execute-agent
instructions / Test gates is treated as a placeholder. This program is supervised: a written contract
is still not permission to execute.

---

## Touchpoints

- Created: the Phase 04 rows of `phase-blast-radius-registry.md` (listed under Blast Radius above).
- Edited by transfer, own lines only: `api/routers/pair_trading/__init__.py`, `api/scripts/seed_e2e_pair_trading.py`, `api/data/pair_trading/sources.json`, `api/data/pair_trading/collector_jobs.py`, `api/tests/pair_trading/no_verdict.py`, `test_no_verdict_contract.py`, `web/lib/pair-trading/views.ts`, `web/components/pair-trading/SectionNav.tsx`, `web/islands/entry.js`; only if needed, `api/data/pair_trading/budget_shares.json`.
- Read only: `bar_store.py`, `anchors.py`, `budget.py`, `sources.py`, `identity.py`, `collector.py`, `common.py`, `selection.ts`, the perp plan.
- External hosts (only after approval): the approved activity sources' hosts, through the venue budget.

---

## Public Contracts

- New: `GET /api/pair-trading/pair`, `/pair/activity`, `/pair/context` (with the REF 17.4 additions and `wl`); route `/pair-trading/pair`; cache subtrees `cache/pair_trading/activity/`, `probe_activity/`; one job line in `collector_jobs.py`; `activity_store.read_latest` / `read_range` for Phase 07's evidence panel if it needs them.
- Unchanged: every existing route and response; `/pairs` and its statistics; the Screen view; `collector.py`, `budget.py`, `bar_store.py`, `anchors.py`, `selection.ts`, `common.py`.
- Compatibility rule for later phases: Phase 08 adds its strip and Phase 07 its evidence panel to `pair/page.tsx` and `pair-trading-pair.spec.ts` with their own lines only; no later phase adds a cross-venue total.

---

## Verification Evidence

| Gate / Scenario | Strategy | Proves SPEC criterion |
|---|---|---|
| pair-ratio golden-value scenario: `test_pair_golden.py`, `test_pair_gaps.py` (one leg gapped; gap start and end; unchanged axis positions of neighbours), vitest `ratio-geometry`, E2E geometry | Fully-Automated | AC-6 |
| ratio-versus-position-result golden-value scenario: both REF 8.5 worked checks at 50/50 and 70/30, dollar figure for `n`, unconverted values not returned | Fully-Automated | AC-7 |
| label check: costs line present, ratio never labelled profit or loss (`test_pair_router.py`, vitest, E2E) | Fully-Automated | AC-7; C-4 |
| per-venue-activity scenario: `test_activity.py` (two exchanges with different values, one without the measure, no total field), vitest no-totals row, E2E table | Fully-Automated | AC-8 (automated leg) |
| Owner-PC `pair_trading_probe_activity.py` report + opt-in `-m integration` shape pins per approved source | Hybrid | AC-8 (live leg) |
| `test_pair_context.py` (hand-computed co-movement, beta, residual volatility, spread volatility, BTC exposure at 50/50 and 70/30, 80% coverage boundary) | Fully-Automated | SPEC outcome 16; owner decision 2026-11-20 |
| `test_no_verdict_contract.py` with this phase's models and requests + vitest and E2E rendered-copy checks + three existing guards | Fully-Automated | part of AC-19; C-20 |
| pair source-failure-and-staleness scenario: `test_pair_router.py`, `test_pair_states.py`, `test_activity.py`, vitest | Fully-Automated | part of AC-20 |
| `test_activity_job.py` fake-clock share check + owner-PC one-hour run | Hybrid | C-10, C-12 |
| `pairs.spec.ts` unchanged and green; `git diff --stat` on forbidden paths empty | Fully-Automated | AC-1 regression; SPEC Out Of Scope |

Manual test for the owner after EVL: on Screen pick a long and a short leg, open Pair, read the three figures, change the split to 70/30 and the amount to another number, check one leg's change against the exchange's own chart, and read the activity table to confirm each exchange has its own row and nothing is added up.

---

## Test Infra Improvement Notes

(none identified yet)

---

## Resume and Execution Handoff

- Selected plan file path: `process/features/pair-trading/active/pair-trading_16-11-26/phase-04-pair_PLAN_16-11-26.md`
- Last completed step: not started (plan drafted 16-11-26)
- Validate-contract status: pending
- Supporting context files loaded: the umbrella plan; `pair-trading-contracts_REF_16-11-26.md` (as amended 16-11-26: `n`, `collector_jobs.py`, `references`); `phase-blast-radius-registry.md`; the Phase 01 plan; the frozen SPEC. To load at RESEARCH: `process/context/all-context.md`, `architecture.md`, `operating-instructions.md`, `north-star.md`, `decisions.md`, `data-sources/all-data-sources.md`, `tests/all-tests.md`, the Phase 01-03 reports
- Execute anchor: `process/features/pair-trading/active/pair-trading_16-11-26/phase-04-pair_PLAN_16-11-26.md`
- Supporting phase files: `process/features/pair-trading/active/pair-trading_16-11-26/pair-trading-contracts_REF_16-11-26.md`, `process/features/pair-trading/active/pair-trading_16-11-26/phase-blast-radius-registry.md`, `process/features/pair-trading/active/pair-trading_16-11-26/pair-trading-umbrella_PLAN_16-11-26.md`
- Contract changes: CR-PT-04-1 answered 16-11-26 (notional is selection parameter `n`, default 1000, always returned); CR-05-1 resolved 17-11-26 (this phase adds a `budget_shares.json` row only for an activity host without one, or records an owner-approved share change; REF 9); CR-CM-1 applied 20-11-26 (owner decision: leg co-movement context, spread volatility and BTC exposure at the split, REF 17; Steps B1-B5, P04-9, P04-15; `co_movement.py` read only); none open
- Next step: after Phase 03 is VERIFIED and the owner confirms, spawn the research agent for RESEARCH (Step 0). Do not call any activity source before its approval; do not execute without the owner's "ENTER EXECUTE MODE" for Phase 04 (RIPER-5).

---

## Validate Contract

Needs PVL (20-11-26): the co-movement context addition (CR-CM-1, Steps B1-B5) came after drafting; vc-validate-agent validates it with the rest of the plan.

(placeholder — vc-validate-agent writes this section before EXECUTE)
