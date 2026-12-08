---
name: plan:pair-trading-phase-08-conditions
description: "Pair Trading - Phase 08: market-condition numbers as a strip on the Screen and Pair views, dated numbers only, no state name or suggestion"
date: 16-11-26
metadata:
  node_type: memory
  type: plan
  feature: pair-trading
  phase: phase-08
---

# Phase 08 - Market Conditions (Strip on Screen and Pair)

**Program:** pair-trading
**Umbrella plan:** process/features/pair-trading/active/pair-trading_16-11-26/pair-trading-umbrella_PLAN_16-11-26.md
**Date**: 16-11-26
**Complexity**: COMPLEX (one phase of a 9-phase program)
**Status**: ✅ VERIFIED (owner preview "works" 2026-12-08; PR #267 merged `d5fe50fd`; report `phase-08-conditions_REPORT_16-11-26.md`)
**Phase status:** ✅ VERIFIED 08-12-26. EXECUTE `6eb26b04`..`20dd4bb9`; EVL + review PASS at `7ef001aa` (mutation testing 26 of 30 killed, survivors covered `408cdda0`, `f7617b74`); PR #267 merged `d5fe50fd`, CI main green; owner preview "works" 2026-12-08.
**Report destination:** process/features/pair-trading/active/pair-trading_16-11-26/phase-08-conditions_REPORT_16-11-26.md (flat in the program task folder)
**SPEC (frozen):** process/general-plans/active/pair-trading_16-11-26/pair-trading_SPEC_16-11-26.md
**Contracts:** pair-trading-contracts_REF_16-11-26.md (sections 4, 8.3, 8.6, 10, 13, 14). **Ownership:** phase-blast-radius-registry.md (Phase 08 rows)

**TL;DR:** After this phase a narrow strip on the Screen view and on the Pair view shows dated numbers describing the market: BTC against its long moving average on several timeframes, the share of the universe above its own average, how spread out coin returns are, how closely coins move together, volume and trade count against their own recent history, and recent volatility. Each number shows its date, the window and how many coins or bars it used. The strip names no state, says nothing about conditions being good or bad, and suggests no timeframe. It adds no view and no tab, and it calls no outside source.

Quick links: [Purpose](#purpose) / [Entry Gate](#entry-gate) / [Checklist](#implementation-checklist) / [Acceptance Criteria](#acceptance-criteria) / [Exit Gate](#exit-gate) / [Verification Evidence](#verification-evidence) / [Handoff](#resume-and-execution-handoff)

---

## Purpose

The trader asked for timing context (US-11; SPEC outcomes 35-37). Research found no validated "good conditions" rule and no rule that picks a timeframe from tape speed (C-19), so this phase delivers the measurements only. It owns AC-18: each number matches a hand-computed value and the strip contains no state name, no good or bad wording and no timeframe suggestion. It is placed after Phase 04 because it adds lines to both pages that Phases 03 and 04 create.

What this phase is not: no regime label, no colour meaning, no threshold line, no computed "tape speed" category, no suggestion, no new source, no new view.

## Overview

Context loaded for this plan: the umbrella, the contracts REF (as amended 16-11-26), the registry, the Phase 01 plan and the frozen SPEC (outcomes 35-37, AC-18, AC-19, AC-20, C-3, C-7, C-8, C-10, C-19, C-20). To load at RESEARCH: the process context files in the handoff and the Phase 02-04 reports.

Inputs from earlier phases (re-read at RESEARCH):

| Need | Where |
|---|---|
| US-dollar bars with `volume_usd`, `trade_count`, gaps | `bar_store.read_usd_bars`, `read_bars`, `primary_series` (Phase 02) |
| `btc-reference` series | `identity.json` `references` block (Phase 02) |
| Universe | `api/data/pair_trading/universe.py :: load` (Phase 01) |
| `tf` | `web/lib/pair-trading/selection.ts` (frozen) |
| Pages and specs received by transfer | `web/app/pair-trading/page.tsx` (after 03), `pair/page.tsx` and `pair-trading-pair.spec.ts` (after 04), `pair-trading-screen.spec.ts` (after 03) |

### Definitions (this plan's technical defaults; confirmed at INNOVATE, each returned with its window and counts)

Every input is a US-dollar bar from a coin's primary series (REF 8.6). A coin whose inputs are incomplete is left out of a cross-coin number and counted as left out; it is never treated as zero or as "below". No bar is filled.

| Number | Definition | Missing state |
|---|---|---|
| BTC against its long moving average, per interval (`1h`, `4h`, `1d`) | `close` = newest completed `close_usd` of `btc-reference`; `average` = arithmetic mean of the newest `length` completed closes (default `length` 200); `distance_pct = close / average - 1`. Returns `close`, `average`, `length`, `distance_pct`, bar time. | `not-enough-history` when fewer than `length` bars are stored; `unavailable-input` when a bar or its conversion is missing inside the window, with the number missing |
| Share of the universe above its own average | At `tf`: among coins whose own average is computable, the count with `close > average`, the count computable, the count left out, and the share = above / computable | `unavailable-input` when no coin is computable |
| Return dispersion | At `tf` over the newest `window` bars: population standard deviation across coins of each coin's return over the window (`close_usd` at the end / `open_usd` at the window start - 1), with the coin count | `unavailable-input` under two coins |
| Co-movement | At `tf` over the same window: mean of the pairwise correlations of simple bar returns between coins with every bar of the window present, with the coin count and pair count | `not-enough-history` below the minimum bars; `unavailable-input` under two coins |
| Relative volume | Per coin: newest completed bar's `volume_usd` divided by the mean `volume_usd` of the `lookback` bars before it. Shown for `btc-reference` and as the median across universe coins with the coin count. Each coin uses its own single series; volumes of different venues are never added. | `unavailable-input` when a lookback bar or its conversion is missing |
| Relative trade count | Same, with `trade_count`, only for series whose source provides it; the count of coins whose source has no trade count is shown | `missing` when the source has no trade count |
| Volatility | At `tf` over the window: sample standard deviation of simple bar returns, per bar and not annualised, for `btc-reference` and as the median across universe coins with the coin count | `not-enough-history`, `unavailable-input` |
| Typical move next to a stated fee (SPEC outcome 37, "can show") | **Not built** (owner Q1, 08-12-26: no fee figure stated); recorded as not requested. | - |

Defaults for `length`, `window`, `lookback` and the minimum bars are fixed at INNOVATE from the stored history depth (Phase 02 retention) and are part of the response; they are not user-tunable in this phase.

### Execution strategy (vc-agent-strategy-compare, Simple Mode, recorded 16-11-26)

| Signal | Present | Evidence |
|---|---|---|
| S1 multi-package (3+) | No | `api/` and `web/` only |
| S2 schema/API surface | Yes | new public endpoint `/conditions` |
| S3 3+ viable directions | No | measures listed in REF 10; definitions above |
| S4 phase program | Yes | 9 phases |
| S5 depth requested | No | |
| S6 high-risk class | Yes | public API |
| S7 5+ files | Yes | about 14 new files, 8 files by transfer |

Score 4/7 (HIGH).

| Strategy | Agent count | Verdict |
|---|---|---|
| Sequential | 7 (one per loop step) | **Chosen.** A small strict chain (analytics -> model and router -> seed -> strip -> two pages -> two specs). |
| Parallel subagents | 1 + 2 (api, web) + 1 merge = 4 for EXECUTE | Rejected: too small to split; the web half needs the final model. |
| Workflow | P7 x A1 x I1 = 7 | Rejected: no workflow runner in this harness. |
| Agent team | M2 x R1 = 2 | Rejected: no mid-run coordination is needed and team tooling is unavailable. |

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

- Freshness rules (added 07-12-26): the plan supplement maps every step to umbrella rules F-1..F-8 (`## Global Constraints` > "Freshness and platform rules for Phases 05-09", RFC-004/005; base `main`). The conditions strip on Screen and Pair registers its CoinGecko rows 5-7 data as `DatasetSpec`(s) (`observe_only`), carries `chart_health`, mounts `<ChartStatus />`; new `collector_jobs.py` lines use the R-4 append form and need a collector restart (owner step); every CoinGecko call through `budget.acquire/report` within 9,500/month. PVL checks this.
- Phases 02, 03 and 04 are ✅ VERIFIED (and therefore 01).
- This plan's `## Validate Contract` is written by vc-validate-agent (PVL). Today it is a placeholder, so EXECUTE is blocked.
- The owner said "ENTER EXECUTE MODE" for Phase 08.
- No source approval is needed: this phase reads the bar store only.
- One optional owner input, asked at Step 0: whether to show typical move next to a fee, and if so the fee figure and its source. No answer means it is not built.
- A work branch from the agreed base with a saved test baseline; shared files received by transfer.

---

## Blast Radius

Exact list: `phase-blast-radius-registry.md`, section "Phase 08". Summary:

- New: `api/analytics/pair_trading/conditions.py`; `api/models/pair_trading/conditions.py`; `api/routers/pair_trading/conditions.py`; `api/scripts/pair_trading_seed/conditions.py`; `api/tests/pair_trading/test_conditions*.py`; `web/components/pair-trading/conditions/**`; `web/lib/api/pair-trading/conditions.ts`; `web/lib/types/pair-trading/conditions.ts`; vitest files.
- By transfer, own lines only: `api/routers/pair_trading/__init__.py` (one import, one include), `api/scripts/seed_e2e_pair_trading.py` (one call), `api/tests/pair_trading/no_verdict.py` and `test_no_verdict_contract.py`, `test_universe_router.py` (paths), `web/app/pair-trading/page.tsx` and `web/app/pair-trading/pair/page.tsx` (one strip mount each), `web/components/pair-trading/CoinTable.tsx` (one aggregate-price cell), `web/e2e/pair-trading-screen.spec.ts`, `web/e2e/pair-trading-pair.spec.ts`; `api/data/pair_trading/sources.json` (3 rows: `coingecko-market-chart`, `coingecko-global`, `coingecko-categories`) with `test_sources_gate.py` (`PHASE08_APPROVED_IDS`); `api/data/pair_trading/collector_jobs.py` (R-4 append form: imports + 3 factory lines) with `test_collector.py` (`PHASE08_JOB_FACTORIES` pin).
- Owner grants (Q4, 08-12-26), one line each: `api/tests/tooling_guards/test_freshness_coverage_guards.py::PAGE_ROUTER_CONTRACTS` (`pair_trading/conditions.py`), `web/lib/__tests__/freshness-coverage-guard.test.ts` (conditions chart/strip container list).
- Risk tier: RT3 plus Playwright (public API, two shared page files, collector job lines). CoinGecko calls only through `coingecko_client.get` (ledger acquire/report). No runtime or deploy change, no island, no new dependency. Owner live steps after merge: collector restart, one-time backfill.
- Not touched: `views.ts` and `SectionNav.tsx` (no view is added), `bar_store.py`, `anchors.py`, `selection.ts`, `common.py`, `budget.py`, `budget_shares.json`, `coingecko_client.py`, `coingecko_store.py`, `collector.py`, `api/data/dataset_registry.py` (Q3: existing `pair_trading_collector` spec already serves `/pair-trading` and `/pair-trading/pair`), and the registry's forbidden list (in particular `api/analytics/screener_board.py` and the screener's own indicators).

---

## Implementation Checklist

Each step ends with its own test gate. Names are from the contracts REF. Every number is computed in Python. Every API test module has a module-level autouse fixture depending on `isolated_cache`.

### Step 0 - Pre-phase research (RESEARCH loop step; present findings and STOP)

- [ ] 0.1 Re-read the Phase 02-04 reports and the inputs table; record drift. Record the real stored history depth per interval and which approved bar sources provide `trade_count`.
- [ ] 0.2 From that depth, propose `length`, `window`, `lookback` and the minimum bars, and say for which intervals the 200-bar average is computable today and from what date the others become computable.
- [ ] 0.3 Measure the cost of the cross-coin numbers for the eligible count at each `tf` (the pairwise correlation is the largest); decide whether the result is computed per request from the store or needs a small per-bar memo under `cache/pair_trading/` (a store read either way; no provider call).
- [ ] 0.4 Check every planned field name, text key and visible word against REF 13 and the three existing guard tests. Words that must not appear anywhere in this phase's schema, payload or copy, beyond the gate's lists: regime, state name of any kind, risk-on, risk-off, trending, choppy, favourable, good, bad, strong, weak, fast, slow, recommended, best timeframe.
- [ ] 0.5 Ask the owner the optional typical-move-and-fee question. Record the test baseline. Present findings. PAUSE.

### Step A - Analytics with golden values

- [ ] A1. `api/analytics/pair_trading/conditions.py :: build_conditions(tf, now) -> ConditionsResult`, one pure function per number in the definitions table, each taking bars and parameters and returning a value with its window start and end, counts and state. Parameters (`length`, `window`, `lookback`, minimum bars) are module constants echoed in every result.
- [ ] A2. Golden tests `test_conditions_golden.py`, small fixtures with the parameters passed explicitly so every expected value is worked by hand in a comment:

| Number | Fixture | Expected |
|---|---|---|
| BTC against its average (`length` 5) | closes 100, 102, 104, 106, 108 | `average` 104, `close` 108, `distance_pct` +3.846% |
| same, USDT-quoted BTC with a moving conversion | native closes 100 each, conversion closes 1.000, 0.999, 1.001, 1.000, 1.002 | `average` 100.04, `close` 100.20, `distance_pct` +0.160%; the unconverted result (0.000%) is asserted not returned |
| Share above own average | four coins: two above, one below, one with a missing bar in its window | above 2, computable 3, left out 1, share 66.667% |
| Return dispersion | three coins with window returns +10%, 0%, -10% | 8.165 percentage points (population standard deviation), coin count 3 |
| Co-movement | three coins, four bar returns each: A = (+1, -1, +1, -1)%, B = A, C = -A | pair correlations +1, -1, -1; mean -0.3333; coin count 3, pair count 3 |
| Relative volume (`lookback` 4) | coin A newest 300 after 100, 100, 100, 100; B 50; C 100 | A 3.00, B 0.50, C 1.00; median 1.00, coin count 3 |
| Relative volume, cross-quote | a USDT coin's `volume_quote` converted bar by bar with a moving rate | hand-computed ratio differs from the unconverted one, which is asserted not returned |
| Relative trade count | two coins with trade counts (ratios 2.00 and 1.00), one coin whose source has none | median 1.50, coin count 2, without trade count 1; that coin reads `missing` |
| Volatility | bar returns +1%, -1%, +1%, -1% | sample standard deviation 1.155% per bar; not annualised |

- [ ] A3. State tests `test_conditions_states.py`: fewer bars than `length` gives `not-enough-history` with the count, never a shorter average; one missing bar inside the BTC window gives `unavailable-input` and no average over the remaining bars; a coin with a gap is left out of each cross-coin number and counted; a coin `identity-unverified`, `no-market-data-source` or `conversion-unavailable` is left out and counted; `btc-reference` absent marks only the BTC numbers; a stale bar source marks the numbers `stale` with their bar time; a failed source keeps the last computed numbers dated with `unavailable_since`; no result is 0 because an input was missing; no volumes from two venues are added (each coin's series is one `(source, market)`).
- [ ] A4. `test_conditions_store_roundtrip.py`: one golden fixture written with `write_bars` and read back through `read_usd_bars` before computing.
- [ ] A5. Run the touched test files - green.

### Step B - Model, router, gate

- [ ] B1. `api/models/pair_trading/conditions.py`: `ConditionsResponse` with `tf`, `btc_vs_average[]` (per interval: `close`, `average`, `length`, `distance_pct`, `bar_time`), `share_above_average` (`above`, `computable`, `left_out`, `share`), `return_dispersion`, `co_movement`, `relative_volume` (`btc`, `universe_median`, `coin_count`), `relative_trade_count` (same plus `without_trade_count`), `volatility` (`btc`, `universe_median`, `coin_count`), `typical_move[]` and `stated_fee` only if the owner asked for them, `parameters`, `sources`, `generated_at`. Every number is `Sourced[float]`. The model has no string field other than ids, times, units and states: no label, description, category or wording field.
- [ ] B2. `api/routers/pair_trading/conditions.py`: `GET /api/pair-trading/conditions?tf=`; store reads only; 422 on a bad `tf`. `__init__.py`: one import and one include.
- [ ] B3. Gate: `ConditionsResponse` and a seeded request per `tf` added to `no_verdict.py` and `test_no_verdict_contract.py`. Extra test `test_conditions_no_state.py`: the schema has no enum or Literal other than `ValueState`, `BarInterval` and source status; every non-id, non-time, non-unit, non-state string field count is zero; the planted-label check goes red when a field named like a state, or a payload string such as a condition name, is planted in this model.
- [ ] B4. Tests `test_conditions_router.py`: shapes; 422; each number carries its date, window and counts; the response is identical in structure for every `tf` (no `tf` is marked or ordered as preferred); the path list is the earlier phases' paths plus `/conditions`.
- [ ] B5. Run the touched test files with the three existing guard tests - green.

### Step C - Web: the strip on both views

- [ ] C1. `web/lib/types/pair-trading/conditions.ts`, `web/lib/api/pair-trading/conditions.ts`.
- [ ] C2. `web/components/pair-trading/conditions/**`: `ConditionsStrip` showing each number with a plain measure name ("BTC vs 200-bar average, 1h", "Share of coins above own average", "Return spread across coins", "Co-movement (mean pair correlation)", "Volume vs own recent average", "Trade count vs own recent average", "Volatility per bar"), its value, its date, and on demand the window, counts, source and conversion source. Missing states through `ValueCell`. One neutral colour for every value: no red or green, no arrow, no icon, no threshold marker, no highlight that depends on the value. No sentence about conditions; the timeframe control stays the user's (the strip reads `tf` from `usePairSelection()` and offers no control of its own).
- [ ] C3. `web/app/pair-trading/page.tsx` and `web/app/pair-trading/pair/page.tsx`: one strip mount each. No link, tab or page is added; `views.ts` is not edited.
- [ ] C4. Vitest: each number renders with name, value and date; each missing state renders its phrase; the left-out and without-trade-count counts are visible; the class and style of a value cell are identical for a positive, a negative and a large value (no value-dependent styling); API error keeps the last data with a dated note; rendered-copy check against the gate's word lists plus the Step 0.4 words; mutation-check each distinct render branch once.
- [ ] C5. Run `pnpm --filter web test` for the touched files, then `pnpm --filter web exec tsc --noEmit --incremental false` - green.

### Step C2 - CoinGecko rows 5, 6 and 7 (owner 19-11-26; storage and cadence owner 20-11-26, O-CG-STORE and O-CG-ENC; REF 16)

- [ ] CG0. RESEARCH: re-read the Demo pages for `/coins/{id}/market_chart`, `/global`, `/coins/categories` and the terms; pin the short `days` value used for row 5's daily latest price (REF 16.1) and confirm row 5 stays at ~529 calls a month (76 monthly history + 14 no-market coins x ~32 daily refreshes; REF 16.2); if the no-market coin count or the calls differ, recompute REF 16.2 and stop for the contract owner if the total passes 9,500. Terms 6.1 is answered (O-CG-STORE 20-11-26): no further owner question.
- [ ] CG1. `sources.json`: `coingecko-market-chart`, `coingecko-global`, `coingecko-categories` written as REF 16.5 states; ids added to this phase's constant in the sources-gate assertion.
- [ ] CG2. Adapters through `coingecko_client.py`, stored only through Phase 06 Stage 1's `coingecko_store.py` (DPAPI-encrypted at rest; REF 16.4): `coingecko_market_chart.py` (row 5; series kind `coingecko-aggregate-daily`; the 365-day history is dated history, kept, each daily record stamped with its date and "via CoinGecko"; the latest daily price for `no-market-data-source` coins is a current value), `coingecko_global.py` (row 6), `coingecko_categories.py` (row 7) (rows 6 and 7: newest copy kept, older copies pruned after 48 h); `api/scripts/pair_trading_coingecko_backfill.py` for the one-time 365-day backfill (owner-run, inside the ledger, writes through the same store); job lines in `collector_jobs.py`: row 5 monthly history plus the daily latest price (hourly check, no-market coins whose newest price is older than 23 h, at most 1 per tick), row 6 hourly, row 7 daily (hourly check, older than 23 h). This phase's own lines in the shared job-list assertion `test_collector.py::test_the_committed_job_list_is_explicit_and_ordered` (registry R-4: one constant with its expected factories, appended after Phase 04's; no other phase's line changes). After the pull the owner restarts the collector so the new lines load.
- [ ] CG3. `api/analytics/pair_trading/coingecko_market.py` and routes `GET /conditions/market` (rows 6 and 7, dated, labelled "CoinGecko") and `GET /conditions/aggregate-prices` (row 5, only for coins whose state is `no-market-data-source`); each route added to the paths assertion. The aggregate series is never read by `read_bars` / `read_usd_bars` or by any `/conditions` number. A current value (row 5 latest price, rows 6 and 7) older than 24 h reads `stale` (`CoinGecko value older than 24 h`); a stored file that fails to decrypt reads `source-unavailable` (`stored CoinGecko file unreadable`), value `None`.
- [ ] CG4. Web: a CoinGecko market block beside the strip on Screen, and one "CoinGecko aggregate" price cell in `CoinTable.tsx` (by transfer) for no-market coins only, with its date and the stale state when past 24 h.
- [ ] CG5. Tests `test_coingecko_market_chart.py`, `test_coingecko_global.py`, `test_coingecko_categories.py`, `test_coingecko_market.py`, vitest for the block and the cell: projection drops every unlisted field; the three failure reasons; a coin with a verified market gets no aggregate price; a `/conditions` golden value is unchanged when the aggregate store holds data (no mixing); E2E: the no-market seed coin shows the labelled aggregate price, a market coin does not. Storage (fixed clock, fake codec): the latest aggregate price and a row 6 figure exactly 24 h old read `ok`, at 24 h + 1 s read `stale` with reason `CoinGecko value older than 24 h`; a 365-day history record older than 24 h stays dated history with its date and "via CoinGecko" (not `stale`); a row 6 copy exactly 48 h old is kept, one at 48 h + 1 s pruned, the newest never; an undecryptable file reads `source-unavailable` (`stored CoinGecko file unreadable`) with value `None`, never 0; the bytes on disk are not plain JSON.

### Step D - Seeder, E2E, real-data check

- [ ] D1. `api/scripts/pair_trading_seed/conditions.py` (`seed`, `check`) and one call in `seed_e2e_pair_trading.py`: through the real writers and the real analytics, enough bars for one interval's BTC average with a hand-computed manifest value, one interval with too few bars (`not-enough-history`), a coin left out by a gap, a coin whose source has no trade count, cross-quote coins with a moving conversion. `check()` fails naming any missing state; `test_seed_conditions.py` proves it.
- [ ] D2. `web/e2e/pair-trading-screen.spec.ts` and `web/e2e/pair-trading-pair.spec.ts` (added scenarios only): the strip is visible on both views with the same numbers for the same `tf`; the manifest BTC figure matches; the short-history interval reads "not enough history"; each number shows a date; changing `tf` on the page changes the strip's `tf` numbers and nothing in the strip changes `tf`; the strip's visible text contains no word from the gate's lists or the Step 0.4 list; the sub-navigation still shows exactly Screen and Pair.
- [ ] D3. Owner-PC check on the real store: open both views, record each number with its date and counts, and hand-check one of them (BTC against its average on one interval) from the exchange's own chart.
- [ ] D4. Full gates once (Exit Gate).

---

## Acceptance Criteria

| ID | Criterion | Proven by |
|---|---|---|
| P08-1 (AC-18) | BTC against its long moving average per timeframe matches a hand-computed value, with close, average, length and distance | market-conditions golden-value scenario: `test_conditions_golden.py` |
| P08-2 (AC-18) | Breadth, dispersion and co-movement match hand-computed values and state how many coins were used and left out | market-conditions golden-value scenario: `test_conditions_golden.py`, `test_conditions_states.py` |
| P08-3 (AC-18) | Relative volume, relative trade count and volatility match hand-computed values; a source without trade counts reads as a named missing state | market-conditions golden-value scenario: `test_conditions_golden.py` |
| P08-4 (AC-18, SPEC outcome 35) | Every number is dated and carries its window | conditions dated-numbers scenario: `test_conditions_router.py`; vitest; E2E |
| P08-5 (AC-18, SPEC outcome 36) | No state name, no good or bad wording, no timeframe suggestion, in the schema, the payload or the strip; no value-dependent colour | conditions no-state-name scenario: `test_conditions_no_state.py`, `test_no_verdict_contract.py`, vitest styling and copy checks, E2E copy check |
| P08-6 (REF 8.6) | All numbers come from US-dollar bars; unconverted results are proven not returned | `test_conditions_golden.py` cross-quote rows |
| P08-7 (C-3, C-8) | Too little history, a gap or a missing conversion gives a named state, never a shortened window, a fill or a zero | `test_conditions_states.py` |
| P08-8 (part of AC-19) | No verdict field, value or wording in `/conditions` or the strip | `test_no_verdict_contract.py` with this phase's lists; three existing guards |
| P08-9 (part of AC-20) | With a bar source or the conversion source failed or stale, the affected numbers are marked with their time and the rest are unaffected | conditions source-failure-and-staleness scenario: `test_conditions_states.py`, vitest |
| P08-10 (program rule) | The strip is shown on Screen and on Pair; the workspace still has exactly the views built so far (Screen, Pair) and no new tab | E2E on both specs |
| P08-11 (real data) | The strip shows real approved-source numbers on the owner's PC | owner-PC check D3 |
| P08-12 (REF 16 rows 5-7) | Global and category figures are dated and labelled CoinGecko; the CoinGecko aggregate price appears only for no-market coins, labelled, refreshed daily, and never feeds a ratio, return or condition number; current values are `stale` past 24 h; stored files are DPAPI-encrypted and a decrypt failure reads `source-unavailable`, never 0 (O-CG-STORE, O-CG-ENC 20-11-26) | Step CG5 tests, vitest, E2E |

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
# Expected: exit 0 (no island is added in this phase)

cd web && COMPARISON_E2E=1 SCREENER_REFRESH_WORKER=0 pnpm test:e2e -- pair-trading-screen pair-trading-pair pairs
# Expected: all pass; pairs.spec.ts unmodified

git diff --stat <base>..HEAD -- web/lib/pair-trading/views.ts web/components/pair-trading/SectionNav.tsx api/data/pair_trading/bar_store.py api/analytics/pair_trading/anchors.py web/lib/pair-trading/selection.ts api/models/pair_trading/common.py api/data/pair_trading/budget.py api/data/pair_trading/coingecko_client.py api/data/pair_trading/coingecko_store.py api/data/pair_trading/collector.py api/data/dataset_registry.py api/analytics/screener_board.py api/routers/pairs.py web/app/pairs .github
# Expected: empty

git diff <base>..HEAD -- api/data/pair_trading/collector_jobs.py api/data/pair_trading/sources.json api/tests/tooling_guards/test_freshness_coverage_guards.py web/lib/__tests__/freshness-coverage-guard.test.ts
# Expected: additions only, all Phase 08's own lines (R-4 append in collector_jobs.py; 3 sources.json rows; one line in each guard file); no removed line
```

- All checklist items checked; hand workings for every golden row are in the test file.
- Regression: Phase 01-04 gates and `/pairs` E2E pass unchanged; the Screen and Pair scenarios of earlier phases still pass in the two extended specs.
- Owner-PC check D3 recorded.
- Independent tester re-ran the gates; the owner confirmed the strip on both views (User Confirmation).
- Phase report written to the report destination above.

What green proves: AC-18. What it does not prove: that any of these numbers says anything about pair results (the SPEC lists that as an unproven research candidate).

---

## Blockers That Would Justify BLOCKED Status

- Phase 02, 03 or 04 not VERIFIED, the validate-contract still a placeholder, or no "ENTER EXECUTE MODE" from the owner.
- No `btc-reference` series with reviewed identity: the BTC numbers cannot be shown on real data.
- Stored history is shorter than `length` on every interval: the BTC average reads "not enough history" everywhere and AC-18 cannot be proven on real data until history accumulates; this goes to the owner rather than shortening the average silently.
- No approved bar source provides trade counts: relative trade count reads `missing` for every coin; reported to the owner as a coverage fact, and AC-18's trade-count number is proven on the seed only with that stated.
- A needed edit falls outside the Phase 08 registry rows.
- An existing guard test, `pairs.spec.ts` or an earlier phase's gate fails because of this phase's change.

---

## Phase Loop Progress

Orchestrator reads this before deciding which subagent to spawn next. The canonical 7-step inner loop
`R → I → P → PVL → E → EVL → UP` SKIPS SPEC (SPEC ran once in the outer program loop).

- [x] 1. RESEARCH — 08-12-26 (P06S2aCloseP08Research, Opus): code on `main` `5155165c` read; step map, F-1..F-8, budget, blast radius; findings in `## Phase 08 Research Findings and Plan Supplement (08-12-26)`; Step 0.1 store depth and 0.3 cost timing left to the owner-PC read (T0)
- [ ] 2. INNOVATE — innovate-agent: parameters and compute approach confirmed; Decision Summary written
- [x] 3. PLAN-SUPPLEMENT — 08-12-26, same section (proposed parameters for INNOVATE/PVL to confirm; owner Q1-Q6 pending). Step 2 INNOVATE: proposals in R8-6, confirmed at PVL with the owner's answers
- [x] 4. PVL — 08-12-26 (P08PVL): T0 measured, owner Q1-Q6 recorded, plan errors fixed, `## Validate Contract (Phase 08, 08-12-26)` written (last section); STOP for the owner
- [x] 5. EXECUTE — 08-12-26: 8 commits `6eb26b04`..`20dd4bb9`; deviation: tests after code in T2, T5, T8, T9 (mitigated by EVL mutations)
- [x] 6. EVL — 08-12-26: independent EVL + review PASS at `7ef001aa` (guards 131, pair_trading 1078/1/8, vitest 952/100, tsc/islands/next build 0, E2E 31; mutations 30/26 killed, 4 survivors covered `408cdda0`, `f7617b74`)
- [x] 7. UPDATE PROCESS — 08-12-26: report `phase-08-conditions_REPORT_16-11-26.md`, umbrella and registry updated, branch `claude/pair-trading-p08-closeout`

**Validate-contract required before execute.** If step 4 (PVL) is unchecked or `## Validate Contract`
reads "(placeholder — vc-validate-agent writes this section before EXECUTE)", the orchestrator must
spawn vc-validate-agent first. A partial contract missing Plan updates applied / Execute-agent
instructions / Test gates is treated as a placeholder. This program is supervised: a written contract
is still not permission to execute.

---

## Touchpoints

- Created: the Phase 08 rows of `phase-blast-radius-registry.md` (listed under Blast Radius above).
- Edited by transfer, own lines only: `api/routers/pair_trading/__init__.py`, `api/scripts/seed_e2e_pair_trading.py`, `api/tests/pair_trading/no_verdict.py`, `test_no_verdict_contract.py`, `web/app/pair-trading/page.tsx`, `web/app/pair-trading/pair/page.tsx`, `web/e2e/pair-trading-screen.spec.ts`, `web/e2e/pair-trading-pair.spec.ts`.
- Read only: `bar_store.py`, `identity.py`, `universe.py`, `common.py`, `selection.ts`, `ValueCell.tsx`.

---

## Public Contracts

- New: `GET /api/pair-trading/conditions?tf=`; the `ConditionsStrip` component mounted on `/pair-trading` and `/pair-trading/pair`.
- Unchanged: every existing route, response and page; the list of views; the screener's own indicators; `/pairs`; all Phase 01-04 contracts.
- Compatibility rule for later phases: Phase 07 adds its evidence panel to `pair/page.tsx` after this phase and does not move or restyle the strip; no later phase adds a label, state or suggestion to `ConditionsResponse`.

---

## Verification Evidence

| Gate / Scenario | Strategy | Proves SPEC criterion |
|---|---|---|
| market-conditions golden-value scenario: `test_conditions_golden.py` (BTC against its average, breadth, dispersion, co-movement, relative volume, relative trade count, volatility; cross-quote rows), `test_conditions_store_roundtrip.py` | Fully-Automated | AC-18 |
| conditions dated-numbers scenario: `test_conditions_router.py` (date, window, counts on every number), vitest, E2E on both views | Fully-Automated | AC-18 (dated numbers) |
| conditions no-state-name scenario: `test_conditions_no_state.py`, vitest value-independent styling and copy check, E2E copy check | Fully-Automated | AC-18 (no state name, no good or bad wording, no timeframe suggestion) |
| no-verdict wording gate: `test_no_verdict_contract.py` with this phase's model and requests + three existing guards | Fully-Automated | AC-18; part of AC-19 |
| `test_conditions_states.py` (not enough history, gaps, left-out counts, no fill, no zero) | Fully-Automated | C-3, C-8 |
| conditions source-failure-and-staleness scenario: `test_conditions_states.py`, vitest | Fully-Automated | part of AC-20 |
| E2E: strip on Screen and Pair, sub-navigation unchanged | Fully-Automated | program rule (three views, no extra tab) |
| Owner-PC check on the real store with one hand-checked number | Hybrid | real-data requirement for VERIFIED |
| `pairs.spec.ts` unchanged and green | Fully-Automated | AC-1 regression |

Manual test for the owner after EVL: open Screen and Pair, read the strip on each, change the timeframe and watch the numbers change, open one number's detail to read its date, window and coin counts, and confirm nothing in the strip tells you what to do.

---

## Test Infra Improvement Notes

(none identified yet)

---

## Resume and Execution Handoff

- Selected plan file path: `process/features/pair-trading/active/pair-trading_16-11-26/phase-08-conditions_PLAN_16-11-26.md`
- Last completed step: UPDATE PROCESS 08-12-26 (Phase 08 ✅ VERIFIED)
- Validate-contract status: Gate: PASS (08-12-26), used up
- Supporting context files loaded: the umbrella plan; `pair-trading-contracts_REF_16-11-26.md` (as amended 16-11-26); `phase-blast-radius-registry.md`; the Phase 01 plan; the frozen SPEC. To load at RESEARCH: `process/context/all-context.md`, `architecture.md`, `operating-instructions.md`, `north-star.md`, `decisions.md`, `tests/all-tests.md`, the Phase 02-04 reports
- Execute anchor: `process/features/pair-trading/active/pair-trading_16-11-26/phase-08-conditions_PLAN_16-11-26.md`
- Supporting phase files: `process/features/pair-trading/active/pair-trading_16-11-26/pair-trading-contracts_REF_16-11-26.md`, `process/features/pair-trading/active/pair-trading_16-11-26/phase-blast-radius-registry.md`, `process/features/pair-trading/active/pair-trading_16-11-26/pair-trading-umbrella_PLAN_16-11-26.md`
- Contract changes: `collector_jobs.py` holder transferred 08 -> 06 Stage 2 (registry); two Q4 guard lines and `test_universe_router.py` (PVL-F5) by transfer
- Next step: none for Phase 08 (closed). Next phase is the owner's choice: 06 Stage 2b, B03 curation, 05 or 07.

---

## Validate Contract

Superseded: see `## Validate Contract (Phase 08, 08-12-26)` at the end of this file.

## Phase 08 Research Findings and Plan Supplement (08-12-26)

Worker P06S2aCloseP08Research (Opus), branch `claude/pair-trading-p08-conditions`, base `main` `5155165c` (PR #265). Read-only: plan text only, no source edit, no network, no test run, no cache folder opened. Facts are from the code on `main`; inferences marked [INFERENCE].

### R8-1 Drift and stale text (facts)

| # | Finding | Action |
|---|---|---|
| D1 | Phases 02, 03, 04 ✅ VERIFIED; Phase 06 Stage 2a ✅ VERIFIED (supply router `supply.py` now present). Entry Gate prerequisite met. | none |
| D2 | Blast Radius "Not touched: ... `sources.json`, `collector_jobs.py`" and the Exit Gate forbidden-diff list (`collector_jobs.py`, `sources.json`) contradict Step C2 (CG1, CG2) and the registry (Phase 08 holds both by transfer). | PVL rewrites both: own lines allowed; forbidden diff keeps `bar_store.py`, `views.ts`, `SectionNav.tsx`, `selection.ts`, `common.py`, `anchors.py`, screener, `/pairs`, `.github`. |
| D3 | Freshness rules (07-12-26) postdate this plan: page routers must be listed in `api/tests/tooling_guards/test_freshness_coverage_guards.py::PAGE_ROUTER_CONTRACTS` (today `pair_trading/screen.py`, `pair.py`, `supply.py`); chart containers in `web/lib/__tests__/freshness-coverage-guard.test.ts` (today `ScreenChart.tsx`, `CoMoveBlock.tsx`, `PairCharts.tsx`). Neither file is in the Phase 08 registry rows. | Q4 (grant one line each, as Stage 2a Q5) |
| D4 | `collector_jobs.py` on main ends with Phase 04's two lines; pin `test_collector.py:295-297` = Phase 02 list `+ UNLOCK_STAGE1_JOB_FACTORIES + PHASE04_JOB_FACTORIES`. Phase 08 is the next holder; Phase 06 Stage 2b row 8 waits for Phase 08 to release it. | T6 appends `+ PHASE08_JOB_FACTORIES` |
| D5 | Identity: 76 coins, 14 with no verified market (`monero`, `leo-token`, `whitebit`, `rain`, `crypto-com-chain`, `memecore`, `okb`, `bitget-token`, `gatechain-token`, `pi-network`, `pearl-2`, `bitway`, `beldex`, `euro-coin`) = REF 16.2's counting basis; row 5 maths unchanged. | none |
| D6 | Only `pair_trading_collector` and `pair_trading_supply_archive` DatasetSpecs exist (both `observe_only`, `retryable_manually=False`); rows 1-4 CoinGecko data is served under `pair_trading_collector` (no per-row spec). | Q3 |
| D7 | `chart_health: ChartHealth \| None = None` exists only on supply models (`api/models/pair_trading/supply.py`, import from `api.models.screener`); `api/analytics/chart_health.py` builds it. | new models copy that pattern |
| D8 | Not measured here: stored history depth per interval (Step 0.1), `trade_count` coverage per approved bar source, cross-coin compute cost (0.3), live CoinGecko month count in `_budget/api.coingecko.com.json`. Needs a read-only owner-PC read of the live store (`<DataRoot>\cache\pair_trading`, F-6). | T0 |

### R8-2 Step-to-code map

| Plan step | Code on main | State |
|---|---|---|
| A analytics `conditions.py` | `api/analytics/pair_trading/` has `co_movement.py`, `screen.py`, `pair_context.py` (pattern for per-request store reads); no `conditions.py` | new |
| A inputs | `bar_store.read_usd_bars`, `read_bars`, `primary_series`; `identity.json` `references` | exists (read only) |
| B model / router | no `models/pair_trading/conditions.py`, no `routers/pair_trading/conditions.py`; `__init__.py` includes universe, collection, screen, pair, supply | new + one import/include line |
| B gate | `no_verdict.py`, `test_no_verdict_contract.py`, `test_universe_router.py` paths assertion | exists, own lines |
| C web strip | no `web/components/pair-trading/conditions/`; `web/components/chart/ChartStatus.tsx` exists; `page.tsx` (17 lines), `pair/page.tsx` (13 lines) | new + one mount each |
| CG1 sources | `sources.json` CoinGecko rows 1-4; `test_sources_gate.py` constants `UNLOCK_STAGE1_IDS`, `PHASE04_APPROVED_IDS` | own rows + `PHASE08_APPROVED_IDS` |
| CG2 adapters | `coingecko_client.get(source_id, path, params, ctx=...)` (budget acquire/report inside, failure states, `project`); `coingecko_store` `write`, `newest`, `prune`, `replace_newest`, `newest_key`, `age_state`, `DpapiCodec`; patterns `supply_inputs_coingecko.py`, `coingecko_coin_profile.py` | exists; three adapters + backfill script new |
| CG2 jobs | `collector_jobs.py` + pin | own lines |
| CG3 routes | none | new (`/conditions/market`, `/conditions/aggregate-prices`) |
| CG4 cell | `CoinTable.tsx` (306 lines, holders 01 -> 03 -> 08) has no CoinGecko cell | one cell by transfer |
| D seed / E2E | `api/scripts/pair_trading_seed/` (universe, collection, screen, pair, supply), `seed_e2e_pair_trading.py`; `pair-trading-screen.spec.ts`, `pair-trading-pair.spec.ts` | new seed module + own lines |

### R8-3 F-1..F-8 compliance per step

| Rule | How Phase 08 complies | Step |
|---|---|---|
| F-1 DatasetSpec | `/conditions` reads collector bars: served under `pair_trading_collector` (`observe_only`, `retryable_manually=False`). Rows 5-7 are collector jobs: same spec (Q3 A) or one new `pair_trading_coingecko_market` spec, `observe_only`, stale 24 h (Q3 B). Router listed in `PAGE_ROUTER_CONTRACTS` (Q4). | T3, T7 |
| F-2 health | `ConditionsResponse`, market and aggregate-price responses carry `chart_health: ChartHealth \| None = None`, vetted by `no_verdict.py`; `ConditionsStrip` and the market block mount `<ChartStatus />` and subscribe to `dataVersion`; listed in `freshness-coverage-guard.test.ts` (Q4). Pages inherit `<FreshnessStrip domain="pair_trading" />` from the layout (no edit). | T3, T8, T9 |
| F-3 storage | Bars via `bar_store` (own DuckDB connection). CoinGecko writes only through `coingecko_store` (DPAPI, atomic, `cache.cache_root()`); no `os.replace(`, no `.to_parquet(`, no `cache.CACHE_ROOT`. Optional memo via `cache._atomic_write_json`. | T2, T5 |
| F-4 telemetry | No schema change to heartbeat, `_status`, `_budget`; REF 16.3 failure reasons mapped through `sanitize_pair_trading_reason` (closed codes). | T5 |
| F-5 runtime | Every CoinGecko call through `coingecko_client.get` (`budget.acquire` before, `budget.report` after); job lines appended in R-4 form; **owner step: restart the collector after the merge** (as on 2026-12-08); backfill run as the same Windows user (DPAPI). | T5, T6, T11 |
| F-6 data root | Live reads and the backfill use `<DataRoot>\cache\pair_trading`; tests use `isolated_cache`. | T0, T11 |
| F-7 web | Paper/Dusk tokens, one neutral colour, no second `<CoinGeckoAttribution />` (layout mounts it), REF 13 + Step 0.4 word lists, LF, E2E off the `offline-fixture.ts` clock. | T8-T10 |
| F-8 owner rules | Opus only; free tier; numbers not verdicts; targeted tests per step, full gates once, combined EVL + review. | all |

### R8-4 CoinGecko budget, rows 5-7 (REF 16.2)

| Item | Calls / month | Working |
|---|---|---|
| Built today: rows 1, 2, 3, 4, 9 | 6,707 | 744 + 2,459 + 372 + 2,459 + 673 (row 3 measured, 2 pages) |
| Row 5 (monthly history + daily latest) | 529 | 76 + 14 x 32.35 (REF's working line shows 453 without the 76; its total uses 529) |
| Row 6 hourly | 744 | 24 x 31 |
| Row 7 daily | 32 | 1 x 32.35 |
| **After Phase 08** | **8,012** | 6,707 + 1,305; 1,488 under 9,500 |
| + row 8 (Stage 2b, later) | 8,336 | the measured REF total; 1,164 left (12%) |
| Worst case (row 3 at the 5-page cap) | 8,894 | 606 left |
| Backfill month (+76 one-time, paced) | 8,412 / worst 8,970 | 1,088 / 530 left |

Verdict: **rows 5-7 fit** under the 9,500 cap with the measured 8,336 baseline, normal and worst case, including the backfill month. Per minute: row 5 adds at most 1 call per hourly tick, rows 6 and 7 one each; the worst coinciding minute stays 23 of 50 (REF 16.2). The 76-call backfill runs alone, paced 1.5 s (40 / 60 s). [INFERENCE] the live month count was not read (no cache opened); T0 reads `_budget/api.coingecko.com.json` before the jobs are enabled. If a later measurement pushes the total past 9,500 (row 9 or row 3 paging), options in order: (a) row 6 every 2 h (372 saved, still inside the 24 h stale line), (b) row 5 latest price only for no-market coins in the universe snapshot, (c) defer row 7; each needs an owner decision; nothing is trimmed silently.

### R8-5 Blast radius (exact; transfers own lines only)

- New (api): `api/analytics/pair_trading/conditions.py`, `coingecko_market.py`; `api/models/pair_trading/conditions.py`; `api/routers/pair_trading/conditions.py`; `api/data/pair_trading/coingecko_market_chart.py`, `coingecko_global.py`, `coingecko_categories.py`; `api/scripts/pair_trading_coingecko_backfill.py`; `api/scripts/pair_trading_seed/conditions.py`; tests `test_conditions_golden.py`, `test_conditions_states.py`, `test_conditions_store_roundtrip.py`, `test_conditions_router.py`, `test_conditions_no_state.py`, `test_seed_conditions.py`, `test_coingecko_market_chart.py`, `test_coingecko_global.py`, `test_coingecko_categories.py`, `test_coingecko_market.py`, `fixtures/coingecko_market/**`.
- New (web): `web/components/pair-trading/conditions/**` (strip, market block, aggregate-price cell, `__tests__`), `web/lib/api/pair-trading/conditions.ts`, `web/lib/types/pair-trading/conditions.ts`.
- By transfer (registry): `api/routers/pair_trading/__init__.py`, `api/scripts/seed_e2e_pair_trading.py`, `no_verdict.py`, `test_no_verdict_contract.py`, `test_universe_router.py` (paths), `test_sources_gate.py` (`PHASE08_APPROVED_IDS`), `sources.json` (3 rows), `collector_jobs.py` (import + 3 lines), `test_collector.py` pin (`PHASE08_JOB_FACTORIES`), `web/app/pair-trading/page.tsx`, `pair/page.tsx`, `CoinTable.tsx` (one cell), `pair-trading-screen.spec.ts`, `pair-trading-pair.spec.ts`.
- Needs grant (Q4): one line in `test_freshness_coverage_guards.py::PAGE_ROUTER_CONTRACTS`; one line in `freshness-coverage-guard.test.ts`; Q3 B only: one `DatasetSpec` in `api/data/dataset_registry.py`.
- Not touched: `bar_store.py`, `views.ts`, `SectionNav.tsx`, `selection.ts`, `common.py` / `common.ts`, `anchors.py`, `budget.py`, `budget_shares.json`, `coingecko_client.py`, `coingecko_store.py`, `collector.py`, screener, `/pairs`, `.github`, deploy scripts.
- Risk tier RT3 + Playwright; owner live steps: collector restart and backfill run.

### R8-6 Proposed parameters (INNOVATE; confirmed at PVL)

`length` 200 bars (1h, 4h, 1d); `window` 30 bars; `lookback` 20 bars; minimum bars = `window`. Computed per request from the store; a memo only if T0 measures > 1 s at 76 coins (2,850 pairs for co-movement). The 1d 200-bar average needs 200 daily bars per coin [INFERENCE: available for BTC from the Phase 02 backfill; confirmed at T0].

### R8-7 Ordered TDD steps (red first; targeted tests only; `PT=api/tests/pair_trading`)

0. **T0 owner-PC read (read-only):** store depth per interval, `trade_count` coverage, compute timing, CoinGecko month count; answers to Q1-Q6. No code.
1. **T1 golden analytics:** `test_conditions_golden.py`, `test_conditions_store_roundtrip.py` red -> `conditions.py`. `uv run --project api pytest $PT/test_conditions_golden.py $PT/test_conditions_store_roundtrip.py -q`
2. **T2 states:** `test_conditions_states.py` red -> missing / stale / left-out handling. `uv run --project api pytest $PT/test_conditions_states.py -q`
3. **T3 model, router, gate, guard:** `test_conditions_router.py`, `test_conditions_no_state.py`, no-verdict and paths lines, `PAGE_ROUTER_CONTRACTS` line (Q4) red -> model (with `chart_health`), router, `__init__` line. `uv run --project api pytest $PT/test_conditions_router.py $PT/test_conditions_no_state.py $PT/test_no_verdict_contract.py $PT/test_universe_router.py api/tests/tooling_guards/test_freshness_coverage_guards.py -q`
4. **T4 sources rows:** `PHASE08_APPROVED_IDS` red -> 3 `sources.json` rows. `uv run --project api pytest $PT/test_sources_gate.py -q`
5. **T5 adapters + backfill:** `test_coingecko_market_chart.py`, `test_coingecko_global.py`, `test_coingecko_categories.py` (projection, three failure reasons, 24 h / 24 h + 1 s, 48 h prune, fake codec, ledger refusal -> `monthly-budget-reached`) red -> three adapters, backfill script. `uv run --project api pytest $PT/test_coingecko_market_chart.py $PT/test_coingecko_global.py $PT/test_coingecko_categories.py -q`
6. **T6 job lines (R-4):** pin `+ PHASE08_JOB_FACTORIES` red -> import + 3 lines in `collector_jobs.py`. `uv run --project api pytest $PT/test_collector.py -q`
7. **T7 market routes:** `test_coingecko_market.py` (no-market coins only; aggregate never in `/conditions`; decrypt failure `source-unavailable`) red -> `coingecko_market.py`, two routes. `uv run --project api pytest $PT/test_coingecko_market.py $PT/test_universe_router.py $PT/test_no_verdict_contract.py -q`
8. **T8 web strip:** types, client, `ConditionsStrip` with `<ChartStatus />`, guard-list line (Q4); vitest red -> green. `pnpm --filter web exec vitest run components/pair-trading/conditions lib/__tests__/freshness-coverage-guard.test.ts`
9. **T9 market block + aggregate cell:** vitest red -> block, `CoinTable.tsx` cell, page mounts. Same vitest command, then `pnpm --filter web exec tsc --noEmit --incremental false`
10. **T10 seed + E2E:** `test_seed_conditions.py` red -> seed module, runner line; spec scenarios. `uv run --project api pytest $PT/test_seed_conditions.py -q`; `cd web && SCREENER_REFRESH_WORKER=0 pnpm test:e2e -- pair-trading-screen pair-trading-pair`
11. **T11 exit gate once + owner live step:** Exit Gate (with D2 corrected); after the merge the owner restarts the collector and runs the backfill (paced, same Windows user); owner-PC check D3 with the hand-checked BTC number.

### R8-8 Owner questions (each with a recommended option)

- **Q1 Typical move next to a fee (SPEC outcome 37).** A: not built, recorded "not requested". B: built with an owner-stated fee and its source. **Recommend A** (no fee figure stated; keeps scope).
- **Q2 Row 5 short `days` value.** A: `days=2&interval=daily` (the last completed daily point plus today's). B: `days=1` (sub-daily points, needs picking). **Recommend A**, pinned against the real shape at CG0 on the owner's PC.
- **Q3 DatasetSpec for rows 5-7.** A: serve under the existing `pair_trading_collector` spec, as rows 1-4 are (no shared-registry edit). B: new `pair_trading_coingecko_market` spec (`observe_only`, `retryable_manually=False`, stale 24 h). **Recommend A**; B only if the freshness panel must show CoinGecko staleness apart from the bars.
- **Q4 Guard-list grants.** One line in `test_freshness_coverage_guards.py::PAGE_ROUTER_CONTRACTS` (`pair_trading/conditions.py`) and one in `freshness-coverage-guard.test.ts` (strip and market block). **Recommend grant** (as Stage 2a Q5).
- **Q5 Backfill timing.** A: run the one-time 76-call backfill right after the merge, this month. B: wait for the 1st. **Recommend A** (rows 5-7 not yet spending; over 1,000 calls of headroom; paced 1.5 s).
- **Q6 Parameters.** Accept R8-6 (`length` 200, `window` 30, `lookback` 20). **Recommend accept**; 1d may read "not enough history" until 200 daily bars exist.

### R8-9 Blockers

None for PVL. EXECUTE needs Q1-Q6 answered, PVL Gate PASS and the owner's "ENTER EXECUTE MODE" for Phase 08. Phase 06 Stage 2b row 8 stays blocked until Phase 08 merges its `collector_jobs.py` lines.

### R8-10 Owner answers and T0 measurement (08-12-26)

Owner answers 08-12-26: **Q1** typical move next to a fee: not built (recorded "not requested"). **Q2** row 5 short call `days=2&interval=daily`, confirmed by the owner against a real response on the PC. **Q3** reuse the `pair_trading_collector` DatasetSpec (it already has `serves_sections=("/pair-trading", "/pair-trading/pair")`, so no `dataset_registry.py` edit is needed). **Q4** one line granted in each of `test_freshness_coverage_guards.py` and `freshness-coverage-guard.test.ts`. **Q5** one-time 76-call backfill right after the merge, 1.5 s spacing. **Q6** `length` 200 bars, `window` 30 bars, `lookback` 20 bars (minimum bars = `window`) accepted. T0 approved read-only.

T0 (P08PVL, 08-12-26, read-only on `C:/Users/jamir/AppData/Local/my_site/data/cache/pair_trading`; `_summary.json` files, one parquet schema per source, `_budget/api.coingecko.com.json`; nothing written):

| Item | Result |
|---|---|
| Store layout | 64 coin folders with bars; stored intervals `1m`, `15m`, `1h`, `1d`; `4h` (and `5m`) derived at read from `1h` (`bar_store` docstring) |
| Depth `1h` | binance-spot 103 series: min 1,807 / median 17,537 bars; bybit-spot 100: min 7,852 / median 17,537; kraken-spot 2: 2,597. BTC `BTCUSDC` binance 1h from 2024-12-08 (17,537 bars). 200-bar average computable on every series |
| Depth `4h` (derived) | min 1h 1,807 -> >= 451 4h bars: computable everywhere |
| Depth `1d` | binance-spot 103 series median 1,054 (BTC 2,752 from 2018-12-15); 4 series under 200: HYPEUSDC/HYPEUSDT 75, GRAMUSDC/GRAMUSDT 159 (bybit HYPE has 515). bybit-spot min 327; kraken 738. Gaps flagged: 11 binance 1d series, 2 bybit 1d, 2 bybit 1h, 2 kraken 15m/1m. A short or gapped primary series reads `not-enough-history` / is left out and counted (A3), never shortened |
| Depth `15m` / `1m` | 15m min 7,229 (~90 days); 1m 23,520-45,720 (~31 days) |
| `trade_count` coverage | binance-spot and kraken-spot: column filled (0 nulls in sample); bybit-spot: column present, all null. 55 of 64 coins have a binance or kraken series; 9 coins are bybit-only (`canton-network`, `htx-dao`, `kaspa`, `kucoin-shares`, `lighter`, `mantle`, `pieverse`, `venice-token`, `xdce-crowd-sale`) -> `missing`, counted as `without_trade_count` [INFERENCE: exact count depends on which series `primary_series` picks per coin] |
| Cross-coin cost | `numpy.corrcoef` on 76 coins x 30 returns: 3.4 ms. Per-request compute; no memo (R8-6 threshold 1 s not approached; store read time measured at EXECUTE T1) |
| CoinGecko month | `month` 2026-12, `month_used` **1,126**, `last_status` 200, no halt |

Budget check (cap 9,500): steady month after Phase 08 8,012 (6,707 + 1,305); + row 8 later 8,336; worst case (row 3 at 5 pages) 8,894. December: 1,126 used by 08-12 + 23 remaining days x 216.4 (6,707 / 31) = 6,103; + rows 5-7 from ~09-12 (1,305 x 23 / 31 = 968) + backfill 76 = **7,147** (2,353 left); conservative (full 1,305 for rows 5-7) 7,484. Observed run rate so far (1,126 / ~7.9 days ≈ 143/day) is below the 216/day projection, so the projection is conservative. Budget math confirmed: fits.

## Validate Contract (Phase 08, 08-12-26)

**Status:** written by P08PVL (independent PVL, Opus) against `main` `5155165c` code and this plan at branch head `f3c69225` + this commit. Read-only: no source edit, no network, no test run.

**Plan updates applied (this commit):** Blast Radius now lists Phase 08's own `sources.json` rows (+ `test_sources_gate.py` `PHASE08_APPROVED_IDS`), `collector_jobs.py` R-4 append lines (+ `test_collector.py` pin `PHASE08_JOB_FACTORIES`), `CoinTable.tsx` cell, `test_universe_router.py` paths, and the two Q4 guard lines; Exit Gate forbidden diff no longer lists `collector_jobs.py` / `sources.json` and adds `budget.py`, `coingecko_client.py`, `coingecko_store.py`, `collector.py`, `dataset_registry.py`; an additions-only check covers the four transfer/grant files; E2E runs with `COMPARISON_E2E=1`; typical move marked not built (Q1); T0 and owner answers in R8-10.

**V-checks (concrete per step, against real code):**

| # | Check | Result |
|---|---|---|
| V1 | Each R8-7 step T1-T11 names files, a red test and a targeted command; every file is in the corrected Blast Radius | PASS |
| V2 | F-1: `/conditions` and rows 5-7 served under `pair_trading_collector` (`observe_only`, `retryable_manually=False`, `serves_sections` both pages, `dataset_registry.py:449`); router listed in `PAGE_ROUTER_CONTRACTS` (Q4) | PASS |
| V3 | F-2: models carry `chart_health: ChartHealth \| None = None` (pattern `models/pair_trading/supply.py`); strip and market block mount `<ChartStatus />`, listed in `freshness-coverage-guard.test.ts` (Q4) | PASS |
| V4 | F-3/F-4: writes only via `coingecko_store` (DPAPI); no `os.replace(`, `.to_parquet(`, `cache.CACHE_ROOT` (guard test enforces); reasons through `sanitize_pair_trading_reason`; no telemetry schema change | PASS |
| V5 | F-5 budget: every call through `coingecko_client.get`, which does `ctx.ledger.acquire(HOST, 1, …)` before and `ctx.ledger.report(HOST, …)` after (`coingecko_client.py:86,101`; ledger = `budget` module); `budget.Refused` -> `monthly-budget-reached` tested in T5. Adapters never call the ledger or HTTP directly | PASS |
| V6 | F-5 runtime: job lines appended in R-4 form after Phase 04's two lines (`collector_jobs.py` tail), pin `test_collector.py:295-297` extended; collector restart and backfill are **owner steps** after merge, same Windows user (DPAPI) | PASS |
| V7 | F-6/F-7/F-8: tests on `isolated_cache`; live store read-only; neutral colour, no second attribution, word lists; Opus only, free tier | PASS |
| V8 | No-verdict: `ConditionsResponse` + market/aggregate models in `no_verdict.py`; `test_conditions_no_state.py` planted-label red check; Step 0.4 word list in vitest and E2E copy checks | PASS |
| V9 | Budget (R8-10): December 7,147 projected, steady 8,012, worst 8,894, all under 9,500 | PASS |
| V10 | Observable acceptance: golden values (P08-1..3), E2E both views, owner-PC preview (below), D3 hand check | PASS |

**Execute-agent instructions:** follow R8-7 T1-T11 in order, red first, targeted command per step; parameters per Q6 as module constants echoed in the response; no typical-move or fee field (Q1); row 5 short call `days=2&interval=daily` (Q2); no `dataset_registry.py` edit (Q3); exactly one added line in each Q4 guard file; backfill script paces 1.5 s and stops on ledger refusal (Q5). Stop and report if any edit falls outside the Blast Radius.

**Test gates (ordered; run from the worktree root; `PT=api/tests/pair_trading`):**

1. Targeted per step: the R8-7 commands (T1-T10).
2. Guards + no-verdict: `uv run --project api pytest api/tests/tooling_guards/test_freshness_coverage_guards.py $PT/test_no_verdict_contract.py $PT/test_conditions_no_state.py $PT/test_sources_gate.py $PT/test_collector.py $PT/test_universe_router.py -q` — all passed.
3. Package: `uv run --project api pytest api/tests/pair_trading -q` — all passed.
4. Full API once at EVL: `UV_FROZEN=1 uv run --project api pytest api/ -q` — no failure beyond baseline.
5. `pnpm --filter web test` — no failure beyond baseline.
6. `pnpm --filter web exec tsc --noEmit --incremental false` — exit 0.
7. `cd web && pnpm build:islands` — exit 0.
8. `cd web && pnpm exec next build` — exit 0.
9. `cd web && COMPARISON_E2E=1 SCREENER_REFRESH_WORKER=0 pnpm test:e2e -- pair-trading-screen pair-trading-pair pairs` — all pass, `pairs.spec.ts` unmodified.
10. Exit Gate diff checks (forbidden diff empty; transfer/grant files additions only).

**Baseline (last measured):** pytest on `f1512e4c` 7106 passed / 34 skipped / 13 deselected / 2 failed (pre-existing, not Pair Trading: `test_browser_session.py::test_real_reddit_day_guard_cli_vs_worker_atomic_and_survives_restart`, `test_seed_narrative_fixture.py::test_seed_writes_what_the_manifest_says_via_the_real_readers`); vitest 939 passed in 99 files after Phase 06 Stage 2a; `api/tests/pair_trading` 991 passed at PR #265.

**Owner-PC preview (before User Confirmation, after EVL):** copy the live store to a scratch data root (robocopy `/COPY:DAT /DCOPY:T`, B-i), start the worktree API on port 8150 and web on port 3150 with `SCREENER_REFRESH_WORKER=0` and `PAIR_TRADING_COLLECTOR=0` against the copy (no provider call, no collector); open `/pair-trading` and `/pair-trading/pair`, record each strip number with date, window and counts, hand-check BTC vs 200-bar average on one interval from the exchange chart (D3); confirm no state name, colour meaning or suggestion. Post-merge owner steps: collector restart (Task Scheduler) on the live checkout, then the 76-call backfill (1.5 s spacing), then read `_budget/api.coingecko.com.json` once.

**High-risk pack:** public API (new routes) and provider job lines; evidence = targeted tests, guard tests, budget check above, owner-run restart and backfill. No secrets, no deploy change.

**Findings:**

- PVL-F1 (fixed in plan): Blast Radius and Exit Gate forbade `collector_jobs.py` / `sources.json`, which Step C2 and the registry require; corrected, plus test pin lines and Q4 grants.
- PVL-F2 (fixed in plan): E2E gate lacked `COMPARISON_E2E=1`; `fixture-config.ts` throws unless exactly one fixture mode is selected.
- PVL-F3 (note): "budget.acquire/report" is realised as `ctx.ledger.acquire/report` inside `coingecko_client.get`; adapters must not bypass the client.
- PVL-F4 (note): 4 binance 1d series (HYPE 75, GRAM 159 bars) and 9 bybit-only coins (no `trade_count`) produce named missing states on real data; not a blocker (C-3, Blockers section covers it).
- PVL-F5 (owner, process): `phase-blast-radius-registry.md` Phase 08 rows should carry the two Q4 grant lines and `test_universe_router.py`; update at UPDATE PROCESS (not a source file).

**Known gaps:** store read time at 76 coins not measured (only compute); `primary_series` choice per coin inferred for trade-count coverage.

**Accepted by:** pending owner "ENTER EXECUTE MODE" for Phase 08.

Gate: PASS

## EVL + Review (Phase 08, 08-12-26)

Independent tester + reviewer (P08EVLReview), head `20dd4bb9` plus the two EVL test commits below. Run once each, Windows worktree.

| Gate | Result |
|---|---|
| 2 Guards + no-verdict | 131 passed |
| 3 `api/tests/pair_trading` | 1078 passed, 1 skipped, 8 deselected |
| 4 Full API suite | covered by PR #267 CI (Linux), see the PR checks on the pushed head |
| 5 vitest | 952 passed in 100 files (baseline 939 + Phase 08) |
| 6 tsc | exit 0 |
| 7 `build:islands` | exit 0 |
| 8 `next build` | exit 0 |
| 9 E2E (`COMPARISON_E2E=1`) screen, pair, pairs | 31 passed; `pairs.spec.ts` unmodified |
| 10 Exit Gate diff | forbidden diff empty; transfer/grant files additions only (0 removed lines) |

**Mutation check (tests written after code, T2/T5/T8-T9):** 19 API mutations (T1-T2 numbers, T5 adapters, backfill pacing and stop) and 11 web mutations (strip and aggregate-cell render branches). 26 of 30 went red at first; 4 survived and were closed with tests, after which all 30 go red:

- EVL-F1 (Low, fixed `408cdda0`): aggregate cell rendering any text for a coin with a market survived (the check only looked for the test id); now asserts the cell renders nothing.
- EVL-F2 (Low, fixed `f7617b74`): `close > average` vs `>=` survived; a close equal to its average now pins "not above".
- EVL-F3 (Low, fixed `f7617b74`): a length-1 history boundary survived (would read `unavailable-input`); now pins `not-enough-history`.
- EVL-F4 (Low, fixed `f7617b74`): history refresh order (oldest copy first) survived; now pinned.

**Review notes (no change needed):** the two E2E "not built" pins drop only `pt-conditions`, which the same specs now assert positively; the `test_collector.py` pin adds `PHASE08_JOB_FACTORIES` only. Every CoinGecko call goes through `coingecko_client.get` (ledger, `x-cg-demo-api-key` header only, key never printed); the backfill paces 1.5 s, stops at the first refusal (exit 3), covers the universe (at most 76) and the row-5 job sends at most one call per hourly tick. No verdict word or value-dependent colour; missing states named; storage through `coingecko_store` (DPAPI, atomic, cache root); seed skips the CoinGecko copies off Windows; all changed files LF; no `dataset_registry.py` edit (Q3); `chart_health` optional with client-side `ChartStatus` health, the same pattern as the supply block. The uvicorn access-log `ValueError` in the E2E web-server log also hits `/api/health` and every older route, and Phase 08 touches no logging or server file: pre-existing, not from this phase.

EVL: PASS
