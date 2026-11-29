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
**Date**: 16-11-26 (RESEARCH and PLAN-SUPPLEMENT 28-11-26)
**Complexity**: COMPLEX (one phase of a 9-phase program)
**Status**: ⏳ PLANNED (RESEARCH and PLAN-SUPPLEMENT done 28-11-26; decisions Q-P04-1 to Q-P04-4 answered and applied 29-11-26; Needs PVL)
**Phase status:** ⏳ PLANNED
**Report destination:** process/features/pair-trading/active/pair-trading_16-11-26/phase-04-pair_REPORT_16-11-26.md (flat in the program task folder)
**SPEC (frozen):** process/general-plans/active/pair-trading_16-11-26/pair-trading_SPEC_16-11-26.md
**Contracts:** pair-trading-contracts_REF_16-11-26.md (sections 2, 3, 4, 6, 7, 8.3-8.6, 9, 10, 13, 14, 16, 17). **Ownership:** phase-blast-radius-registry.md (Phase 04 rows)
**Mockup (owner-approved 2026-11-21):** `references/pair-view-mockup_21-11-26.png` / `.svg` (same folder; drawn from real Phase 02 bars, long SOL / short ETH)

**TL;DR:** After this phase there is a second view, Pair, at `/pair-trading/pair`. With a long and a short leg chosen it shows the ratio of the two prices over time, with a missing bar on either leg left as a gap at its real width; three separately named figures since the anchor (the ratio change, the result of holding fixed dollar amounts with your split, and each leg's own change), all from US-dollar prices; trading activity per leg and per exchange, each exchange on its own row and never added together; and numbers for how the legs have moved together. The ratio is never called profit or loss, and the fixed-amount result is labelled "before fees, funding, borrowing and slippage". Activity sources need your approval before any call.

**Added 20-11-26 (owner decision, CR-CM-1, REF 17):** the pair context also shows each leg's beta to BTC and residual volatility, the pair's own trailing 30-day spread volatility, and the BTC exposure at your chosen split (`wl * beta_long - (1 - wl) * beta_short`, arithmetic printed). No "neutral" split is computed.

**Supplement 28-11-26 (RESEARCH and PLAN-SUPPLEMENT, worker P04Plan, Opus; decisions applied 29-11-26):** the plan now matches the code on the base (Phases 01-03, Phase 06 Stage 1), the owner-approved Pair mockup (with the owner's 29-11-26 change to its exchange-table layout) and the Paper/Dusk UI. Findings F1-F24 are in [Research Findings](#research-findings-28-11-26). The read paths were timed on a copy of the pilot store and the mockup's real-data numbers were reproduced exactly from that copy (Step M). New Steps P (speed and caching) and M (mockup map); Steps A-F rewritten where the code differs; Step C builds the activity table from Phase 02 bars and CoinGecko rows 2 and 3 only (Q-P04-1 = A, owner 2026-11-29; no venue collectors in this phase). Decisions in [Decisions](#decisions-answered-29-11-26). Contract edits R-P04-1 to R-P04-12 are in their settled form for the contract owner (not applied by this plan).

Quick links: [Purpose](#purpose) / [Research Findings](#research-findings-28-11-26) / [Entry Gate](#entry-gate) / [Checklist](#implementation-checklist) / [Acceptance Criteria](#acceptance-criteria) / [Exit Gate](#exit-gate) / [Verification Evidence](#verification-evidence) / [Handoff](#resume-and-execution-handoff) / [Decisions](#decisions-answered-29-11-26) / [Contract edits](#contract-edits-for-the-contract-owner-settled-29-11-26)

---

## Purpose

The trader judges a pair, not two coins (US-4, US-5; SPEC outcomes 12-14, 16). This phase owns AC-6 (ratio only where both legs are priced, gaps at real width), AC-7 (three separately labelled figures that match hand-computed values where they differ) and AC-8 (activity per exchange, never summed, missing measures named). It creates the Pair page that Phase 08 (conditions strip) and Phase 07 (evidence panel) later add to, and it adds its two collection jobs (CoinGecko rows 2 and 3) to the Phase 02 collector through `collector_jobs.py`. No new venue collector and no new exchange limit (Q-P04-1 = A).

What this phase is not: no evidence panel (Phase 07, AC-9), no conditions strip (Phase 08), no headline lane (Phase 05), no computed pick, no sizing advice, no hedge ratio, no "neutral" split, no cointegration statistic (that is `/pairs`, untouched). The mockup's events strip stays a labelled placeholder until Phases 05-07 fill it.

Leg co-movement context (owner decision 2026-11-20, CR-CM-1, REF 17): an owner-approved addition beyond the frozen SPEC's wording of outcome 16, recorded as an owner decision in the umbrella and REF 17, not as a SPEC edit. It reads Phase 03's `co_movement.py` and adds only pair-level figures. The research behind it found the pair's own trailing 30-day spread volatility to be the best predictor of its later spread swing; the site shows that number as a fact, with no forecast attached.

## Overview

Context loaded for this plan: the umbrella (Current Execution State 28-11-26), the contracts REF (sections 2-4, 6-10, 13-17 as amended to 28-11-26), the registry, the Phase 01, 02, 03 and 06 reports, the Phase 03 plan (supplement precedent), the frozen SPEC (outcomes 12-16, AC-6, AC-7, AC-8, AC-19, AC-20, C-3, C-4, C-7, C-9, C-10, C-11, C-12, C-20), the Pair mockup, and the code listed in the inputs table. Process context files to load before EXECUTE: `process/context/all-context.md`, `architecture.md`, `operating-instructions.md`, `tests/all-tests.md`, `data-sources/all-data-sources.md` (read-only; this phase never edits them).

Inputs from earlier phases (read in source 28-11-26 on `claude/pair-trading-p06-supply-s1` at `bdf96531`; Phase 06 Stage 1 code certified `2477968a`):

| Need | Where (real signature) |
|---|---|
| US-dollar bars, gaps, conversion gaps | `api/data/pair_trading/bar_store.py :: read_usd_bars(coin_id, interval, start, end, *, source_id=None, now=None) -> UsdBarSeries`, `read_usd_bars_many(coin_ids, interval, start, end, *, now=None) -> dict[str, UsdBarSeries]`, `primary_series(coin_id, interval)`. `end` is exclusive on `ts_open`; `gaps` and `conversion_gaps` are half-open `[first missing ts_open, ts_open after the last missing bar)`; `frame` adds `open_usd`, `close_usd`, `volume_usd`, `usd_state`; `prov.observed_at` = close of the newest bar read; `state` from the source's sweep status (`stale`, `source-unavailable`), never from bar age. With `source_id=` it reads the first verified market of that source in USDT, USDC, USD order (no market choice; F3). Conversion today: `usdt-usd` and `usdc-usd` from `kraken-spot` (Bitstamp lost the fill probe, Phase 02 O-12) |
| Anchor, span checks, baseline | `api/analytics/pair_trading/anchors.py :: resolve_anchor(anchor, tf, now) -> AnchorResolved(instant, kind, requested, rounded, tf)`, `check(resolved, now) -> int` (raises `AnchorError` kinds `retention`, `span` above `MAX_POINTS` = 2000, `zero`), `newest_close(tf, now)`, `baseline(series, anchor, market) -> Baseline(state: ok / own_start / anchor-not-covered / conversion-unavailable, p0, at, own_start_date, first_bar)` |
| Result cache | `api/analytics/pair_trading/screen.py :: cached(key, intervals, compute)`, `store_token(intervals)`, `clear_cache()`, `CACHE_TTL_S` 300, `CACHE_MAX` 16 (shared with the Screen), `BTC_SERIES = "btc-reference"` |
| Co-movement | `api/analytics/pair_trading/co_movement.py :: build_co_movement(tf, window, narr, with_symbol, now) -> CoMoveResponse` (rows with `corr_btc`, `corr_btc_7d`, `corr_btc_90d`, `beta_btc`, `residual_vol_per_day`, `corr_with_leg`, `span: WindowSpan`), public helpers `co_movement_stats`, `log_returns`, `paired_log_returns`, `coverage_ok`, `bars_expected`, `BARS_PER_DAY`, `LegNotFound`; private `_Ctx`, `_read`, `_window_end`, `_slice`, `_validate` (F7) |
| Models | `api/models/pair_trading/common.py` (frozen: `ValueState`, `CARRIES_VALUE`, `Provenance`, `Sourced` with one `prov`, `SourceStatus`, `Coverage`), `screen.py :: CorrValue`, `WindowSpan`, `AnchorOut` |
| CoinGecko client and store | `coingecko_client.get(source_id, path, params, *, ctx, transport=None) -> CgResult(ok, status, body, reason, requests; .stop)` (permit, key, `budget.acquire`, request, `budget.report`; no response headers), `project(rows, allowed)`; `coingecko_store.write`, `newest`, `read`, `prune` (48 h, never the newest), `replace_newest(source_id, key, doc, *, fetched_at)`, `newest_key`, `keys`, `age_state(prov, now)` (24 h line), `UNREADABLE`, `STALE`, `LABEL = "via CoinGecko"`; job pattern `coingecko_coin_profile.py` (`due(ids, now)`, at most 4 coins per hourly tick, older than 23 h; `collector.Job(name, "api.coingecko.com", 3600, 9, run)`); fakes `api/tests/pair_trading/cg_fakes.py` |
| Collector job list | `collector_jobs.JOB_FACTORIES` (Phase 02 five factories, then Phase 06 Stage 1 `supply_inputs_coingecko.collector_jobs`, `coingecko_coin_profile.collector_jobs`); pin `test_collector.py:293-295` ends `+ UNLOCK_STAGE1_JOB_FACTORIES` (R-4 append form) |
| Sources | `sources.json`: `binance-spot`, `bybit-spot`, `kraken-spot`, `bitstamp-spot` approved; `binance-usdm`, `bybit-linear`, `hyperliquid-perp` (bars) and `binance-usdm-activity`, `bybit-activity`, `hyperliquid-activity` (family `activity`) pending; no `coingecko-tickers` / `coingecko-derivatives` row yet |
| Identity | `identity.json`: 76 coins; 218 verified perp rows on 59 coins (`binance-usdm` 71, `bybit-linear` 93, `hyperliquid-perp` 54); verified Binance and Bybit spot markets per coin: 4 for 38 coins, 3 for 9, 2 for 9, 1 for 6, 0 for 14 |
| Selection | `web/lib/pair-trading/selection.ts` (frozen): `wl` in (0, 1) default 0.5, `n` > 0 default 1000, `cm` default `1h-30d`, `anchor`, `tf`, legs must differ; `serializeSelection` drops defaults; `usePairSelection(universe)` needs `<Suspense>` |
| Web shell and ink | `layout.tsx` (status panel incl. `/collection`, `SectionNav`, `SelectionBar` in `<Suspense>`, attribution), `views.ts` (`VIEWS` = Screen only), `SectionNav.tsx` (renders nothing under two views; plain-path links), `SelectionBar.tsx`, `ValueCell.tsx`, `format-value-state.ts`, `chart-ink.ts` (`PT_INK.long` = `var(--series-1)` blue, `short` = `var(--series-7)` amber, `btc` = `var(--an-ink-1)`, set once as `--pt-ink-*`), `pair-trading.css` (Phase 03), client `getJson` with a 10 s timeout |
| Islands | `web/islands/entry.js` (perps-held; Pair Trading mounts use `createLiveProps`), `pair-trading-screen.svelte` (layerchart `Spline` with `defined`, d3 `scaleUtc`: a true UTC time axis, no new dependency) |
| E2E | `web/playwright.config.ts` chains `seed_e2e_pair_trading.py`; runner `web/test-e2e.mjs` (`pnpm test:e2e`); `web/e2e/route-inventory.ts` (perps-held) feeds `contrast.spec.ts` (Paper and Dusk) and `perp-label-scope.spec.ts` (its "browser inventory covers app pages" test fails for any page under `web/app` without an inventory row; F17) |

### Frozen formulas used (REF 8.5; not restated differently anywhere)

On bars where both legs have a US-dollar bar (inner join on `ts_open`):

- `R_t = close_usd_L,t / close_usd_S,t`; `R_0 = open_usd_L / open_usd_S` at the anchor bar; ratio change `= R_t / R_0 - 1`.
- `r_L = close_usd_L,t / open_usd_L,0 - 1`, `r_S = close_usd_S,t / open_usd_S,0 - 1`.
- Fixed dollar amounts: `N * (w_L * r_L - w_S * r_S)` dollars and the fraction `w_L * r_L - w_S * r_S`; `w_L = wl`, `w_S = 1 - wl`, `N = n`. Both are always returned.
- Same native quote on both legs: the conversion cancels in the ratio and the native ratio is used. Different quotes: both legs are converted. A USDT price is never divided by a USDC price.
- REF 17.1 for the context: log returns of US-dollar closes, pairwise deletion, `n - 1`, `pair_spread_vol_per_day = std(r_L - r_S) * sqrt(bars per day)` over the trailing 30 days, `btc_exposure_at_split = wl * beta_L - (1 - wl) * beta_S`, 80% coverage rule.

### Technical defaults set by this plan (confirmed at INNOVATE; revised 28-11-26)

| Item | Default | Reason |
|---|---|---|
| Ratio time axis | `times[]` is the full fixed grid: `times[0]` = anchor instant (value `R_0` from the opens), `times[i]` = close of grid bar `i - 1`; `values[i]` is `null` inside a gap; `gaps[]` lists `{start, end}` from `bar_store` gaps of either leg and conversion gaps, merged: `start` = open of the first missing bar, `end` = close of the last missing bar (the store's half-open end) | Missing time keeps its real width (AC-6); same grid convention as `/screen` |
| Ratio levels and the anchor | ratio levels are drawn wherever both legs have US-dollar closes, whatever the anchor state; `R_0`, the change axis and the three figures exist only when both legs' baseline is `ok` | A ratio level needs no anchor; the figures do (REF 8.5) |
| Late-start or uncovered leg | `anchors.baseline` `own_start` (not a `ValueState`; F5), `anchor-not-covered` or `conversion-unavailable` on either leg makes the three figures `anchor-not-covered` (own start or no bar) or `conversion-unavailable`, the reason naming the leg ("short leg ZEC: no bar at the anchor; first collected bar ...", "long leg LTC started after the anchor (listed ...)"); no figure from a different start | REF 8.5: both legs must have the anchor bar |
| Newest point | figures use the last bar where both legs are priced; that bar's close is the figures' `prov.observed_at`; a gap at the end is shown, never bridged | AC-6, AC-20 |
| Provenance of pair figures | `Sourced` has one `prov` (frozen REF 4; F6): `long_change` carries the long leg's provenance, `short_change` the short leg's; `ratio_change` and the two fixed-amount figures carry the provenance of the leg whose newest used bar is older (the limiting leg), with `source_label` naming both series; each leg's full provenance (source, market, quote, `fx_source_id`, `fx_observed_at`) is also in `legs.long` / `legs.short` | No change to the frozen envelope |
| Interval on Pair | buttons `15m`, `1h`, `4h`, `1d` (mockup), default `1h` (`tf` absent); `1m`/`5m` from the URL are accepted and refused by the server when the span passes `MAX_POINTS`, shown as the server's message | Mockup; shared `tf` with Screen |
| Anchor on Pair | read from the URL and printed ("This month = 2026-11-01 00:00 UTC"); changed on Screen (mockup has no anchor control on Pair) | Mockup; one anchor control in the section |
| Split and amount | split slider 5%-95% in 5% steps (any URL value in (0, 1) is honoured and shown); amount field accepts a positive number; both write `wl` / `n` through `usePairSelection()` | REF 7; mockup "(slider)", "(editable)" |
| Inset | `/pair` also returns the ratio at 15m over the last 48 hours (`inset`), whatever `tf` and the anchor are | Mockup inset; one request |
| Context window | `cm` (REF 7, 17.2) gives `tf` and `window` for `/pair/context`; default `1h-30d`; shown in the block title, changed on Screen's co-movement tab (mockup has no control on Pair); spread volatility is always the trailing 30 days at the `cm` bar size | REF 17.1, 17.2; mockup |
| Context numbers | per-leg numbers are the same numbers as the Screen's coin list for the same `cm`: one code path, `co_movement.leg_rows` (Q-P04-4 = C) | Two places never disagree |
| Venue rows (own bars) | per leg, one row per verified Binance or Bybit spot market (USDT and USDC markets each); last close in USD and 24 h figures from the last 24 completed 1h bars of that series: volume in USD (`volume_usd` sum), buyer-initiated volume = Binance taker-buy base volume (coins), seller-initiated volume = base volume minus taker-buy base volume of the same bars (coins, marked derived); a 24 h figure needs all 24 bars and their conversion bars, otherwise `unavailable-input` with "k of 24 hourly bars"; Bybit klines carry no taker-buy volume, so its two figures read `missing` | SPEC outcome 14, C-20; no partial sums |
| CoinGecko rows (Q-P04-2 = A, owner 2026-11-29: an owner-approved change to the mockup's table layout) | separate rows labelled "<venue> via CoinGecko", never merged into a venue row and never summed: directly under each exchange's own row, its row-2 ticker (spread, depth ±2% both sides, CoinGecko 24 h volume in USD, dated by its last trade); the rest of CoinGecko's first ticker page in a collapsed list; row-3 perp rows attached to a `verified` perp row (funding, open interest in USD, 24 h volume in USD, basis) | REF 16.1 rows 2, 3 ("never joined"); owner decision Q-P04-2 |
| Perp-to-spot gap | on a CoinGecko perp row = CoinGecko `basis`, labelled "basis: perp price vs its index, as CoinGecko states it" (unit pinned at CG6); on spot rows `not-covered` ("spot market"); no same-venue computed gap (no venue perp price source, Q-P04-1 = A) | SPEC outcome 14 "where the source provides them" |
| Activity history | current values only: own-bar rows from the bar store, CoinGecko rows from `coingecko_store` (newest copy, `stale` past 24 h) | C-11 satisfied by the bar store and REF 16.4 |
| Caching | `/pair` and `/pair/activity` through `screen.cached`; `/pair/context` rows cached by legs, `cm` and bar boundary, `wl` applied after the cache (Step P) | Phase 03 P3 pattern |
| Events strip | a box "Events in this window" with the label "Placeholder" and the sentence "Unlocks, headlines, listings, delistings and governance votes are added by later steps; nothing is collected for this box yet." No markers are drawn | Mockup; Phases 05-07 own the data |

### Execution strategy (vc-agent-strategy-compare, Simple Mode, recorded 16-11-26; revised 28-11-26)

| Signal | Present | Evidence |
|---|---|---|
| S1 multi-package (3+) | No | `api/` and `web/` only |
| S2 schema/API surface | Yes | three new endpoints |
| S3 3+ viable directions | No | formulas frozen; activity sources settled by Q-P04-1 = A |
| S4 phase program | Yes | 9 phases |
| S5 depth requested | No | |
| S6 high-risk class | Yes | public API, external-source trust boundary (CoinGecko), new jobs in a running collector |
| S7 5+ files | Yes | about 30 new files, 12 files by transfer |

Score 4/7 (HIGH).

| Strategy | Agent count | Verdict |
|---|---|---|
| Sequential | 7 (one per loop step) | **Chosen.** Pair analytics, activity and web meet in one page, one seeder and one spec. |
| Parallel subagents | 1 + 3 + 1 merge | Rejected: the slices share the model file, the seeder and the page; no subagent without the owner. |
| Workflow | P7 x A1 x I1 = 7 | Rejected: no workflow runner in this harness. |
| Agent team | M3 x R1 = 3 | Right by score, but team tooling is unavailable here. |

Recommended: sequential, one agent per loop step, **Opus for every step** (owner: Opus only, no Fable; on a 429 wait for the cooldown); EVL by an independent tester. The owner confirms this before EXECUTE.

### Research Findings (28-11-26)

RESEARCH read the code at `bdf96531` (API and web equal to Phase 06 Stage 1's certified `2477968a` plus process commits) and timed reads on a copy of the pilot preview store (`C:/Users/jamir/AppData/Local/Temp/pt_uipreview/store` copied with `robocopy /E /COPY:DAT /DCOPY:T` to `%TEMP%/p04perf/store`; the source, `my_site-pair-trading-cache` and the real cache were not written). No CoinGecko or venue data endpoint was called; CoinGecko's Demo documentation pages for `/coins/{id}/tickers` and `/derivatives` were read on 28-11-26.

Mismatches between the plan text (16-11-26 / 20-11-26) and the code or data, each fixed below where this plan owns the text:

| # | Plan said | Code / data / docs say | Where fixed |
|---|---|---|---|
| F1 | Step C builds venue activity adapters (Binance USD-M, Bybit, Hyperliquid) with their own store and job | Every perp and activity source is `pending` (`binance-usdm`, `bybit-linear`, `hyperliquid-perp`, `*-activity`); `fapi.binance.com` and `api.hyperliquid.xyz` have probe-only shares (O-19). Phase 02 bars already carry `volume_quote` and, for Binance, `taker_buy_base`; CoinGecko rows 2 and 3 (approved 19-11-26) give spread, depth, funding, open interest and basis per venue | Q-P04-1 = A (owner 2026-11-29): Step C rewritten; venue collectors not built in this phase; activity sources stay pending (R-P04-6) |
| F2 | Mockup venue table: spread, depth, funding, open interest as columns of each spot venue row | REF 16.1 row 2: CoinGecko rows are "never joined to a verified bar market"; funding and open interest belong to perp markets, which are not spot rows | Q-P04-2 = A (owner 2026-11-29, mockup table layout changed): Step M, C5, E3 |
| F3 | Venue rows read through `read_usd_bars` | `read_usd_bars(..., source_id=)` reads only the first verified market of a source (USDT first); the mockup's USDC venue rows (SOLUSDC, ETHUSDC) cannot be read; no function takes a market | Q-P04-3 = A (Main 2026-11-29): add-only `read_usd_markets_many` by transfer |
| F4 | `gaps[]` end = "close time of the last missing bar" | `bar_store` gaps are half-open `[first missing ts_open, ts_open after the last missing)`: the end equals the close of the last missing bar, as planned; conversion gaps are a separate list (`conversion_gaps`) | Defaults table; A1 merges both legs' price and conversion gaps |
| F5 | Late-start leg: "the pair figures take `own_start`" | `own_start` is a `Baseline.state`, not a `ValueState`; `Sourced.state` cannot hold it | Defaults table: figures read `anchor-not-covered` with the leg and its own start named (REF 8.5 allows exactly this) |
| F6 | Each figure "with both legs' provenance" | `Sourced.prov` is one `Provenance` (frozen REF 4) | Defaults table (limiting-leg provenance, both legs in `legs`); R-P04-1 |
| F7 | B1 "through `co_movement.py` (`paired_log_returns`, `co_movement_stats`, `coverage_ok`)" | The window end, slicing and per-coin states live in private `_Ctx`, `_window_end`, `_slice`; `build_co_movement` computes every universe coin (cold 5.1-5.8 s on the copy, warm 0.26 s); a three-series read is 0.23-0.42 s | Q-P04-4 = C (Main 2026-11-29): add-only public `leg_rows` by transfer; Step B, P |
| F8 | REF 17.4 `/pair/context` adds per leg `corr_btc` only | Mockup shows per leg 7d / 90d correlation and the SOL-ETH correlation; `CoMoveRow` has `corr_btc_7d`, `corr_btc_90d`, `corr_with_leg` already | R-P04-3; B1, D1 |
| F9 | B2 "arithmetic returned as a text key with the three numbers" | Mockup prints "= 0.50 × 1.241 (beta SOL) − 0.50 × 1.222 (beta ETH)" and "+0.010"; formatting belongs to the web, numbers to the server | B2 returns `wl`, `beta_long`, `beta_short` with the exposure; E3 formats |
| F10 | REF 16.1 row 2 "depth" | Docs: `depth=true` gives `cost_to_move_up_usd` / `cost_to_move_down_usd`, the cost to move the price **2%**; the mockup's "Depth ±1%" is wrong | Column "Depth +2% / −2% (USD)"; R-P04-4 |
| F11 | REF 16.2 row 2 "first page; paging to be measured" | Docs: 100 tickers per page, default order `volume_desc` (page 1 = the 100 highest-volume tickers by `converted_volume`), `exchange_ids` filters one exchange; DEX `base`/`target` are contract addresses unless `dex_pair_format=symbol`; `CgResult` exposes no response headers | CG0, CG2 (page 1 only with `depth=true&dex_pair_format=symbol`); R-P04-4 |
| F12 | REF 16.2 row 3 "1 call every 4 h (186 / month)" | Docs: `/derivatives` is paged (default 100, at most 250 per page) and takes `coin_ids` (at most 250), `exchange_ids` (comma list), `contract_type`; unfiltered it lists every derivatives ticker (many pages); each row has `exchange_id` and `coin_id`; `open_interest` and `volume_24h` are in USD; `price` is a string; `last_traded_at` is Unix seconds; only tickers traded in the last 24 h are listed | CG3 (filtered request, one page of 250 for the 59 coins / 218 perp rows today); R-P04-5 |
| F13 | REF 16.1 row 3 identity: "(`market`, `symbol`) equals a verified perp row" | `market` is a display name ("Binance (Futures)"); `identity.json` rows have `source_id` (`binance-usdm`) and `market` (`SOLUSDT`, `1000SHIBUSDT`, Hyperliquid `SOL`); a fixed map from CoinGecko `exchange_id` to `source_id` is needed, and the symbol form per venue must be pinned | CG3 map, pinned at CG6; R-P04-5 |
| F14 | `/pair` "store reads only"; endpoints simple | The client times out at 10 s; the Pair page also loads `/section`, `/universe` and `/collection` (status panel). Concurrent cold run on the copy: `/collection` 10.1 s next to `build_co_movement` 5.6 s (B-i watch); second run 1.1 s / 5.1 s | Step P (timing gate, cold-load record); B-i stays Phase 02's (B-h runbook) |
| F15 | `views.ts` + `SectionNav.tsx` by transfer only | Two Phase 01 tests assert one view: `format-value-state.test.ts:45-47` ("lists exactly one built view") and `SectionShell.test.tsx:42-45` ("renders nothing while one view exists") | Transfer request R-P04-9 (two test cases) |
| F16 | Screen spec untouched by Phase 04 | `pair-trading-screen.spec.ts:130` asserts `pt-section-nav` count 0 (holder 03 -> 08, not 04); line 133 ("open in pair view" absent) stays true because the test chooses no legs | Transfer request R-P04-9 (lines 125-126 comment, 130) |
| F17 | Route list and playwright untouched | `perp-label-scope.spec.ts` fails when a page under `web/app` has no `route-inventory.ts` row; its matcher needs the bare path (a query string never matches); `contrast.spec.ts` audits every row in Paper and Dusk | Two inventory rows (bare and with seeded legs), transfer R-P04-10; F2 E2E |
| F18 | `SectionNav` links open the view "with the legs chosen" | `SectionNav` links are plain paths (`/pair-trading/pair`), so switching views drops the URL selection | E3: links keep the current query (inner component under its own `<Suspense>`, so `layout.tsx` is not edited) |
| F19 | Nav row | `AppNav` marks "Pair Trading" current for every path under `/pair-trading/`, so no `AppNav.tsx` line is needed | Blast Radius (no AppNav edit) |
| F20 | Seeder adds rows freely | The Phase 03 seed rewrites the universe snapshot with its own rows and its facts (counts, coverage) are taken before Phase 04 runs; a later universe or collection change would make them stale | F1 rule: no earlier fact changes, proven by test |
| F21 | E2E command `pair-trading-pair pair-trading-screen pairs` | Baseline set is `pair-trading-screen pairs screener narrative contrast perp perp-label-scope` (92 passed) | Exit Gate |
| F22 | Plan model line "opus for EXECUTE, sonnet elsewhere" | Owner: Opus only for all roles | Execution strategy |
| F23 | Styles | `web/app/pair-trading/pair-trading.css` is a Phase 03 row; Pair styles need their own file | New `web/app/pair-trading/pair/pair-view.css` (registry R-P04-11) |
| F24 | `test_seed_pair.py`, timing script | Not covered by the Phase 04 rows (`test_pair*.py` pattern); no timing-script row | Names `test_pair_seed.py` (matches) and `api/scripts/pair_trading_pair_timing.py` (registry R-P04-11) |

Performance (copy of the pilot store, warm OS cache unless "cold", one process, `now` = 2026-11-20 21:30Z):

| Read | Time |
|---|---|
| `read_usd_bars_many(["solana", "ethereum"], "1h", month)`, cold / warm | 0.22 s / 0.10 s |
| Same two legs at 15m, last 48 h | 0.12 s |
| `read_usd_bars("solana", "1h", 25 h, source_id=...)`, one venue | 0.20 s per call (8 markets one by one ~1.6 s; batched per Q-P04-3 ~0.3 s [INFERENCE from `read_usd_bars_many`]) |
| `build_co_movement("1h", "30d", [], "ETH")`, cold / warm (payload 313 KB) | 5.76 s / 0.26 s |
| Three-series read (two legs + `btc-reference`, 121 days, `co_movement._read`) | 0.23 s (0.42 s under contention) |
| `screen.store_token(("1h",))` | 0.19 s |
| Concurrent cold set (`/collection`, `build_co_movement`, pair reads, three-series read) | 10.14 s wall (`/collection` 10.14 s); second run 5.1 s wall (`/collection` 1.13 s) |

Mockup cross-check (same copy, SOL / ETH, anchor 2026-11-01 00:00 UTC, 1h, 476 joined bars to the bar 19:00-20:00): ratio 0.042356 -> 0.042426 = +0.166% (native = converted, both USDT); SOL $95.43 -> $68.12 = −28.611%; ETH $2,252.94 -> $1,605.69 = −28.729%; 50/50 result +0.05915% = +$0.59 of $1,000; SOL corr with BTC 0.8836 (0.8664-0.8986), 7d 0.8988, 90d 0.8416, beta 1.2414, residual 1.586%/day; ETH 0.9217 (0.9100-0.9320), 7d 0.9427, 90d 0.8959, beta 1.2219, residual 1.239%/day; SOL-ETH 0.8859; spread volatility 1.5835%/day over 720/720 returns; exposure at 0.5 +0.0098; Binance SOLUSDT 24 h volume $259.66 M, last close $68.123. Every mockup number is reproduced at its displayed precision.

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

- Phases 01, 02 and 03 are ✅ VERIFIED (17-11, 21-11, 27-11-26); Phase 06 Stage 1 is ✅ VERIFIED 28-11-26 (EVL Run 4 PASS, code `31fbc4aa`, per the registry). Main creates the Phase 04 branch from Stage 1's head and records it as the EXECUTE base.
- This plan's `## Validate Contract` is written by vc-validate-agent (PVL). Today it reads "Needs PVL", so EXECUTE is blocked. The PVL covers the whole plan, including CR-CM-1 (Step B) and this supplement.
- Decisions Q-P04-1 to Q-P04-4 answered 29-11-26 (Decisions section); the contract owner has applied R-P04-1 to R-P04-12, with the registry transfers (R-P04-9 to R-P04-11, the `bar_store.py` and `co_movement.py` add-only grants) recorded.
- The owner said "ENTER EXECUTE MODE" for Phase 04.
- Baseline on the EXECUTE base, saved before the first edit (expected equal to Phase 06 Stage 1 EVL Run 3; the numbers of Run 4 replace them if they differ): pytest 5120 passed / 16 skipped / 11 deselected; vitest 810 in 82 files; `tsc`, `build:islands`, `next build` rc 0; E2E `pair-trading-screen pairs screener narrative contrast perp perp-label-scope` 92 passed (known flake `narrative.spec.ts:192`).
- Owner HARD STOPs inside EXECUTE (each needs the owner's explicit go at that moment; no worker runs them on its own): CG0 one-off row-2 measurement on the pilot root; CG6 one real call per CoinGecko row through the probe; F4 live collector run with the new job lines (the owner restarts the collector after the pull). No venue host is called by this phase (Q-P04-1 = A).

---

## Blast Radius

Exact list: `phase-blast-radius-registry.md`, section "Phase 04", plus the edits R-P04-9 to R-P04-11. Summary:

- New: `api/analytics/pair_trading/pair.py`, `activity.py`, `pair_context.py`; `api/data/pair_trading/activity_coingecko_tickers.py`, `activity_coingecko_derivatives.py`; `api/models/pair_trading/pair.py`; `api/routers/pair_trading/pair.py`; `api/scripts/pair_trading_seed/pair.py`, `api/scripts/pair_trading_probe_activity.py`, `api/scripts/pair_trading_pair_timing.py` (R-P04-11); `api/tests/pair_trading/test_pair*.py`, `test_activity*.py`, `fixtures/activity/**`; `web/app/pair-trading/pair/page.tsx`, `pair-view.css` (R-P04-11); `web/components/pair-trading/pair/**` (incl. `ratio-geometry.ts` and `__tests__/`); `web/islands/pair-trading-ratio.svelte`; `web/lib/api/pair-trading/pair.ts`; `web/lib/types/pair-trading/pair.ts`; `web/e2e/pair-trading-pair.spec.ts`.
- By transfer, own lines only: `api/routers/pair_trading/__init__.py` (one import, one include); `api/scripts/seed_e2e_pair_trading.py` (one call); `api/data/pair_trading/sources.json` (`coingecko-tickers`, `coingecko-derivatives`); `api/data/pair_trading/collector_jobs.py` (two lines) and the R-4 pin in `test_collector.py`; R-1 lines in `test_sources_gate.py` (`PHASE04_APPROVED_IDS`) and `test_universe_router.py` (`PHASE_01_PATHS`, three paths); `api/tests/pair_trading/no_verdict.py`, `test_no_verdict_contract.py`; `web/lib/pair-trading/views.ts`, `web/components/pair-trading/SectionNav.tsx` and their two test cases (R-P04-9); `web/components/pair-trading/SelectionBar.tsx` (one "Open in Pair view" link); `web/islands/entry.js` (one mount export, perps-held); `web/e2e/route-inventory.ts` (two rows, perps-held, R-P04-10); `web/e2e/pair-trading-screen.spec.ts` (lines 125-126, 130, R-P04-9); add-only `bar_store.py :: read_usd_markets_many` with its test `test_bar_store_markets.py` (Q-P04-3 = A); add-only `co_movement.py :: leg_rows` with its test `test_co_movement_legs.py` (Q-P04-4 = C).
- Not built in this phase (Q-P04-1 = A): `api/data/pair_trading/activity_<source>.py`, `activity_store.py`, a venue activity job; the `sources.json` rows `binance-usdm-activity`, `bybit-activity`, `hyperliquid-activity` stay `pending` and unedited (R-P04-6); no `budget_shares.json` row.
- Risk tier: RT4 (new jobs in the running collector on the owner's PC, new external endpoint use through CoinGecko, public API) plus Playwright and the evidence pack.
- Not touched: `collector.py`, `budget.py`, `budget_shares.json`, `anchors.py`, `screen.py`, `selection.ts`, `common.py`, `chart-ink.ts`, `pair-trading.css`, `layout.tsx`, `AppNav.tsx` (F19), `playwright.config.ts` (no new env name), `coingecko_client.py`, `coingecko_store.py`, the existing `bar_store.py` and `co_movement.py` functions; the registry's forbidden list, in particular everything under `/pairs` and `api/data/cache/perp/**`.

---

## Implementation Checklist

Each step ends with its own test gate. Names are from the contracts REF. Every figure is computed in Python; the web formats and lays out only. Every API test module has a module-level autouse fixture depending on `isolated_cache` and calling `screen.clear_cache()`; no test reaches the network.

### Step 0 - Pre-phase research (RESEARCH loop step; done 28-11-26)

- [x] 0.1 Phase 01, 02, 03 and 06 reports and the inputs table re-read; drift recorded as F1-F24. `n` and `wl` parse as REF 7 (`selection.ts`).
- [x] 0.2 Activity candidates: CoinGecko rows 2 and 3 documentation read (F10-F13); venue activity documentation not re-read: no venue source is used (Q-P04-1 = A, owner 2026-11-29).
- [x] 0.3 Perp lane: this phase reads nothing under `cache/perp/**` and collects no `metaAndAssetCtxs` copy (D-PT-5 stays unanswered).
- [x] 0.4 Weight plan: the only new host load is CoinGecko (REF 16.2): row 2 at most 4 calls per hourly tick (2,459 per month, page 1 only), row 3 one call per 4 h (186 per month with one page of 250); total 8,150 of 9,500 unchanged; worst coinciding minute 23 of 50 (REF 16.2). No venue host load.
- [x] 0.5 True time axis: `layerchart` `Spline` with `defined` and d3 `scaleUtc` (Screen island); no new dependency.
- [x] 0.6 Context window bounds are REF 17.2 (no extra minimum); names checked against `no_verdict.py` (`FIELD_WORDS`, `VALUE_WORDS`, `COMOVE_WORDS`): no planned field or value holds a listed word; "buyer-initiated" / "seller-initiated" wording; the ratio sentence is the only place with "profit or loss".
- [x] 0.7 Baseline taken from Phase 06 Stage 1 EVL (Entry Gate); questions Q-P04-1 to Q-P04-4 presented 28-11-26 and answered 29-11-26 (Decisions).

### Step P - Speed, caching and the cold-load record (F7, F14)

- [ ] P1. `/pair`: one `bar_store.read_usd_bars_many([long_id, short_id], tf, anchor, end, now=now)` and one at 15m for the inset; `cached(("pair", long, short, resolved.requested, resolved.instant, tf, wl, n, newest_close(tf), newest_close("15m"), CACHE_ROOT, identity path, sources path), (tf, "15m"), compute)`.
- [ ] P2. `/pair/activity`: one batched per-market read at 1h for the last 25 completed bars of every verified Binance and Bybit spot market of both legs (Q-P04-3), plus the CoinGecko store reads; `cached` key adds the names of the newest row-2 files of both legs and of the newest row-3 file (a directory listing, no decrypt), so a new CoinGecko fetch is seen at once.
- [ ] P3. `/pair/context`: per-leg rows from `co_movement.leg_rows` (Q-P04-4 = C) on a three-series read, cached by (`tf`, `window`, legs, `newest_close(tf)`); `wl` is applied after the cache (the exposure is computed per request from cached betas), so moving the split never recomputes correlations.
- [ ] P4. Timing gate `api/scripts/pair_trading_pair_timing.py` (read only; refuses unless `SCREENER_CACHE_ROOT` is set and is not the real cache root, as `seed_e2e_pair_trading._guard`; checks `st_mtime_ns` of three sampled partition files against the source to prove file times were kept): on a fresh copy of the pilot store made with `robocopy /E /COPY:DAT /DCOPY:T`, each endpoint through `TestClient` in a fresh process, `time.perf_counter()` around `client.get` only; prints cold (first) and warm (third) times and JSON size; then one concurrent cold run of the Pair page set (`/section`, `/universe`, `/collection`, `/pair`, `/pair/activity`, `/pair/context`) in threads, reporting each. Limits: every call cold under 8 s; warm `/pair` under 1 s, `/pair/activity` under 1.5 s, `/pair/context` under 1 s; `/pair` at `MAX_POINTS` under 1 MB. The cold `/collection` time is recorded for B-i (Phase 02's; fix in the B-h runbook: copy with file times kept or `bar_store.rebuild_summaries()` once before the first page load), not a Phase 04 limit. It also prints the mockup cross-check (Research Findings) for SOL / ETH so the report can compare. A miss is fixed in Phase 04's own files or stops the phase for the owner.
- [ ] P5. Tests `test_pair_cache.py`: two `/pair` calls inside one bar compute once; a bar written after the first call shows in the second (store token); a new row-2 file shows in the next `/pair/activity`; moving `wl` on `/pair/context` changes only the exposure and reuses the cached rows; every API test module clears the cache.

### Step M - Mockup elements mapped to steps and checks (owner mockup 2026-11-21)

| Mockup element | Built in | Proven by |
|---|---|---|
| Top bar "Pair Trading · Screen · Pair · Timeline" | `SectionNav` with Screen and Pair (Timeline is added by Phase 07; not shown, registry rule); links keep the query (F18) | P04-17; E2E F2 |
| Status line "Sources: ... ok · newest bar closed ... · collector last run ..." | existing status panel (Phase 01/02), unchanged | Phase 01/02 E2E (unchanged) |
| Long SOL / Short ETH chips "weight 50%" | existing `SelectionBar` chips; the weights are shown in the split control ("Long 50% / Short 50%") | P04-18 |
| "Notional $1,000 (editable) · Split 50 / 50 (slider)" | E3 amount field and split slider (`n`, `wl`) | P04-3; E2E F2 |
| "Anchor This month = 2026-11-01 00:00 UTC · both legs Binance spot, quote USDT → US dollars via Kraken USDT/USD" | E3 header line from `anchor_resolved` and `legs` (source, quote, `fx_source_id` label) | vitest E4 exact text |
| Interval 15m / 1h / 4h / 1d | E3 (`tf`) | P04-18 |
| Ratio chart "Ratio SOL / ETH (SOL price in ETH), 1h", left axis ratio, right axis change since anchor, anchor marker "anchor 0.042356", UTC date axis, data-span line "Binance spot SOLUSDT, ETHUSDT 1h · 2026-11-01 → 11-20 20:00 UTC" | A1, E2 ratio island, gap bands | P04-1, P04-2; vitest E4; E2E |
| "Each leg since anchor, in US dollars (1h)", two lines in leg colours with end labels "SOL −28.6%", "ETH −28.7%"; caption "same bars, × Kraken USDT/USD of the same hour" (without "Real data:") | A1 `legs.*.changes[]`; E2 reuses the Screen island `mountPairTradingScreen` with two series (kinds `long`, `short`) | P04-3; vitest E4 |
| "Since anchor (2026-11-01 00:00 → 11-20 20:00 UTC)" box: Long SOL $95.43 → $68.12 −28.61%; Short ETH ...; Ratio SOL/ETH 0.042356 → 0.042426 +0.17%; "Fixed dollar amounts, $1,000 split 50 / 50 +$0.59 (+0.059% of $1,000)"; "$1,000 × (0.5 × r_SOL − 0.5 × r_ETH); before fees, funding, borrowing and slippage."; "The ratio change is a price relation, not the profit or loss of a position." | A2, E3 (three separately labelled figures in one box; SPEC wording kept in the last sentence) | P04-3, P04-4; owner-PC P4 cross-check |
| "Leg context: co-movement with BTC (1h, 30d)": per leg corr with BTC (95% range), beta, residual vol per day, 7d / 90d corr; "Pair spread volatility, 30d 1.58% per day (720/720 returns)"; "Correlation SOL with ETH, 30d 0.89"; "BTC exposure at this split +0.010 = 0.50 × 1.241 (beta SOL) − 0.50 × 1.222 (beta ETH)"; "Volatility scaled by √24 (1h bars). Log returns in US dollars."; "Past data only; not a forecast." | B1-B2, B5 | P04-9, P04-15; vitest B5 |
| "Ratio SOL / ETH, 15m bars, last 48 hours" inset with start and end times | A1 `inset`, E2 ratio island (second mount, small) | vitest E4; E2E |
| "Where each leg trades": Leg, Venue, Market, Last close USD, 24h volume USD; caption "Volume = quote volume × Kraken USDT/USD or USDC/USD close of the same hour. Last close: bar 19:00–20:00 UTC." | C2, C5, E3 (own-bar rows); buyer- and seller-initiated volume columns added (SPEC outcome 14, not in the mockup) | P04-6, P04-7; E2E |
| Spread, Depth ±1%, Funding, Open interest (mockup placeholders) | real from CoinGecko rows 2 and 3 as separate "via CoinGecko" rows directly under each exchange's own row and as perp rows (Q-P04-2 = A, owner-approved change to the mockup's table layout 2026-11-29); depth is labelled ±2% (F10) | P04-14; vitest; E2E |
| Events strip "Events in this window ... Placeholder" | E3 labelled placeholder box, no markers | vitest; E2E (no marker element) |
| "Powered by CoinGecko" | existing layout attribution (Phase 03) | Phase 03 E2E; F2 asserts it on Pair |
| Mockup-only annotations: "MOCKUP · drawn ...", "Real data: ..." badges, "Placeholder: Phase 04 collects ...", "example marker", "What is real on this image and what is a placeholder" box | not built | E2E visible text has none of them |

### Step A - Pair analytics (ratio, gaps, three figures)

- [ ] A1. `api/analytics/pair_trading/pair.py :: build_pair(long, short, anchor, tf, wl, n, now, *, universe=None) -> PairResponse`: symbols to coin ids through `universe_data.load(now.date())` (unknown symbol -> `LegNotFound`); `resolve_anchor` + `check` (same refusal order as `/screen`); one `read_usd_bars_many` for both legs over `[anchor, anchor + span)`; inner join on `ts_open`; `ratio.values[0] = R_0` from the opens when both baselines are `ok` (else `null`), `ratio.values[i]` = close ratio of grid bar `i - 1` where both legs have US-dollar closes, else `null`; same-quote legs use native prices, different quotes the converted ones; `ratio.gaps` = merged half-open spans of both legs' `gaps` and `conversion_gaps` clipped to the grid; `legs.long|short`: `symbol`, `coin_id`, `source_id`, `market`, `quote`, `fx_source_id`, `first_bar`, `baseline_state`, `p0_usd`, `last_usd` (each `Sourced`), `changes[]` (that leg's own `r_t` on the grid, `null` at its own missing bars); `inset`: 15m ratio levels over the last 48 hours (`times`, `values`, `gaps`), the same rules.
- [ ] A2. Three separately named results, each `Sourced[float]` with provenance per the Defaults table: `ratio_change`; `fixed_amount_result_fraction` and `fixed_amount_result_usd` (for `n`, echoed back with `wl`); `long_change` and `short_change`. `fixed_amount_label_key` = `before-costs` (the web renders "before fees, funding, borrowing and slippage"). No field, key or value names the ratio as profit or loss.
- [ ] A3. States: a leg `identity-unverified`, `no-market-data-source`, `not-collected-yet`, `source-unavailable` or `stale` propagates to the figures with the leg named (`source-unavailable` and `stale` carry the dated last values); baseline `own_start` or `anchor-not-covered` -> `anchor-not-covered`, `conversion-unavailable` -> `conversion-unavailable`, reason naming the leg (Defaults table); if the newest bar is a gap the figures use the last bar where both legs are priced and carry that bar's time. `long == short` (422), an unknown symbol (404) and a malformed one (422) are rejected by the router.
- [ ] A4. Golden tests `test_pair_golden.py`, both worked checks of REF 8.5 written into an isolated store with the real writers (USDT and USDC legs with `usdt-usd` / `usdc-usd` conversion bars), expected values as hand-worked fractions in comments:

| Case | Inputs | `long_change` | `short_change` | `ratio_change` | 50/50 fraction (dollars at `n` = 1000) | 70/30 fraction (dollars at `n` = 1000) |
|---|---|---|---|---|---|---|
| one quote | L 100 -> 120, S 50 -> 45, both USDT, conversion constant at 1 | +20.000% | -10.000% | 2.0 -> 2.6667 = +33.333% | +15.000% (+150.00) | +17.000% (+170.00) |
| two quotes | L USDT 100 -> 120, USDT/USD 1.000 -> 0.999; S USDC 50 -> 45, USDC/USD 1.000 -> 1.001 | +19.880% = 497/2500 (100.00 -> 119.88) | -9.910% = -991/10000 (50.000 -> 45.045) | 2.0000 -> 2.661339 = +33.0669% | +14.895% (+148.95) | +16.889% (+168.89) |

  The two-quote test also asserts the unconverted figures (+33.333%, +15.000%, +17.000%) are **not** returned; `n` = 2500 scales the dollar figure only (+372.375 at 50/50 in the two-quote case) and leaves the fraction unchanged; the three figures differ from each other in both cases; a one-quote case with a moving shared conversion rate gives the same `ratio_change` by the native path and by the converted path while `long_change` and `short_change` use the converted prices; `wl` = 0.3 gives `0.3 * 497/2500 - 0.7 * (-991/10000)` = 0.12901 in the two-quote case. Boundaries: `wl` 0.05 and 0.95 accepted, 0 and 1 refused (422); `n` 0.01 accepted, 0, negative, `inf` and `nan` refused (422).
- [ ] A5. Gap-geometry test `test_pair_gaps.py` (1h bars, anchor 00:00, ten bars, long leg missing the bars opening 03:00 and 04:00): `gaps == [{start: 03:00, end: 05:00}]`; `values` are `null` exactly at the 04:00 and 05:00 close points; the values at 03:00 and 06:00 equal the hand-computed ratios for those bars; `times` has all eleven points (anchor plus ten closes) with constant one-hour spacing, identical to the ungapped fixture's `times`; a missing conversion bar on the short leg at another bar is a second gap with its own start and end; a gap on both legs over the same bars is one gap; a long gap at 03:00-04:00 and a short gap at 04:00-05:00 merge into one gap 03:00-06:00; nothing is carried across; the inset follows the same rules at 15m; `legs.long.changes` is `null` only at the long leg's own missing bars.
- [ ] A6. `test_pair_states.py`: one case per state in A3 (each with the leg named), an `own_start` leg reads `anchor-not-covered` with "started after the anchor" in the reason, the ratio levels still drawn for an anchor-not-covered pair while `ratio.values[0]` and the figures are `null`; a gap at the newest bar; store round trip (bars written with `write_bars`, read back, computed).
- [ ] A7. Run the touched test files - green.

### Step B - Pair context (co-movement)

- [ ] B1. `api/analytics/pair_trading/pair_context.py :: build_context(long, short, tf, window, wl, now) -> PairContextResponse`: per leg the Screen's own row numbers for the same `cm` through `co_movement.leg_rows([long_id, short_id], with_id=short_id, tf, window, now)` (Q-P04-4 = C): `corr_btc` with 95% range, `corr_btc_7d`, `corr_btc_90d` (`not-covered` at `1d` x `7d`), `beta_btc`, `residual_vol_per_day`, `span`; pair `corr_legs` = the long row's `corr_with_leg` against the short leg (correlation of returns with 95% range and its span); BTC reference span. Bars missing on either side are dropped pairwise, never filled; under 80% coverage `not-enough-history` with the counts.
- [ ] B1a. `api/analytics/pair_trading/co_movement.py` (by transfer, add only): `leg_rows(coin_ids, with_id, tf, window, now) -> list[CoMoveRow]` built with the same `_Ctx` code as `build_co_movement` on one `read_usd_bars_many(coin_ids + [with_id, BTC_SERIES], ...)`; `_validate` refusals as `build_co_movement`; no existing function or line changes. Test `test_co_movement_legs.py`: on the seeded store, every field of each returned row equals the same coin's row of `build_co_movement(tf, window, [], with_symbol=<with leg>)` for `1h-30d`, `4h-90d` and `1d-30d`, including `corr_with_leg` and the states (`not-enough-history`, `unavailable-input` without BTC, `no-market-data-source`).
- [ ] B2. Pair additions (REF 17.1): `pair_spread_vol_per_day` = `std(r_L - r_S) * sqrt(bars per day)` over the trailing 30 days at the `cm` bar size, window ending at the same end as the per-leg rows (`span.end`), 80% coverage of `30 * bars per day` returns, with its own `WindowSpan`; converted returns (the same-quote native path gives the same value and is allowed, REF 17.1); `btc_exposure_at_split` = `wl * beta_L - (1 - wl) * beta_S` with `wl`, `beta_long`, `beta_short` returned beside it as numbers. Either beta missing makes the exposure `unavailable-input` naming the leg.
- [ ] B3. Tests `test_pair_context.py`, with the Phase 03 six-return fixture (`R_B`, `R_C`, `R_S` of `test_co_movement_golden.py`; expected values as hand-worked fractions in comments): long C, short S, BTC B, 1h bars, through the pure helpers (the window rule is tested separately).

| Figure | Hand working | Expected |
|---|---|---|
| leg-leg correlation | `S_cs / sqrt(S_cc * S_ss)` = (13/8000) / sqrt(127/20000 * 7/12000) | 0.844322, 95% range (0.104054, 0.982593) |
| beta long, beta short | `S_cb / S_bb`, `S_sb / S_bb` | 13/7 = 1.857143, 19/35 = 0.542857 |
| residual volatility per day, long and short | as Phase 03 CM3 | 0.038840, 0.018016 |
| pair spread volatility per day | spread returns 0.020, -0.025, 0.030, 0.015, -0.030, 0.030; variance 221/300000; `sqrt(221/300000) * sqrt(24)` | 0.132966 |
| BTC exposure at `wl` = 0.5 | `0.5 * 13/7 - 0.5 * 19/35` | 23/35 = 0.657143 |
| BTC exposure at `wl` = 0.7 | `0.7 * 13/7 - 0.3 * 19/35` | 199/175 = 1.137143 |
| BTC exposure at `wl` = 0.3 | `0.3 * 13/7 - 0.7 * 19/35` | 31/175 = 0.177143 |

  Also: a perfectly co-moving pair gives 1 and an opposite pair -1; the bar count excludes a gapped bar's returns; 575 of 720 spread returns gives `not-enough-history` ("575/720 returns (needs 576 = 80%)"), 576 a value; at `cm` = `1h-7d` the spread volatility still uses 720 expected returns; a zero-variance leg gives `unavailable-input`, not a division error; BTC series absent gives `unavailable-input` for the BTC rows and the exposure only, while the leg-leg correlation and spread volatility still compute; same-quote spread volatility equals the converted path; changing `wl` changes only the exposure; per-leg values equal the Screen's `/screen/co-movement` row values for the same `cm` (parity, seeded store); the response has no "neutral split", hedge ratio or verdict field.
- [ ] B4. Run the touched test files - green.
- [ ] B5. Web (inside Step E): the context block as in Step M (two decimals for correlations, betas and the range; three decimals for the betas inside the exposure arithmetic; volatility in percent per day with two decimals; bars used "720/720 returns"); the scaling line names the factor for the `cm` bar size ("√24 (1h bars)", "√6 (4h bars)", "1 (1d bars)"); "Past data only; not a forecast."; vitest for each state, the 1d x 7d cell text "not shown: daily returns over 7 days", the exposure changing with `wl`, rendered copy checked against REF 13 and its co-movement word list.

### Step C - Per-venue activity (Q-P04-1 = A: own bars and CoinGecko rows 2 and 3 only)

- [ ] C1. Venue market list: per leg, every `verified` current market of the approved bar sources (`binance-spot`, `bybit-spot` today) from `identity.json`, in `SOURCE_ORDER` then USDT, USDC, USD; a leg without one reads `no-market-data-source`; an unverified market is listed as `identity-unverified` with no figure.
- [ ] C2. Own-bar rows (Defaults table): from `bar_store.read_usd_markets_many` at 1h (C2a): `last_close_usd` (newest bar), `volume` (24 h, USD), `buyer_initiated_volume` and `seller_initiated_volume` (24 h, coins; Bybit `missing` with reason "Bybit klines carry no taker-buy volume"), `open_interest`, `funding_rate`, `perp_spot_gap` `not-covered` ("spot market"); `prov.observed_at` = close of the newest bar used; the series' source state (`stale`, `source-unavailable` dated) carries over.
- [ ] C2a. `api/data/pair_trading/bar_store.py` (by transfer, add only; Q-P04-3 = A): `read_usd_markets_many(keys: list[tuple[coin_id, source_id, market]], interval, start, end, *, now=None) -> dict[tuple, UsdBarSeries]` with the same states, `gaps`, `first_bar`, `prov`, `conversion_gaps`, `reason` and `unavailable_since` per key as `read_usd_bars` would give for that market (approval and identity checks first, `series_owner`, derived intervals through `bar_derive`, conversion through `usd_conversion`), one registry load, one connection for the coin files, one read per conversion series, the batch-retry rule of `read_usd_bars_many`; no existing function or line changes. Test `test_bar_store_markets.py`: for each USDT-first key the result equals `read_usd_bars(coin, interval, start, end, source_id=...)` field by field and frame by frame; a USDC key equals a single-series read of that market built from the same rules; states `identity-unverified` (unverified market), `source-not-approved`, `not-collected-yet`, `source-unavailable`, a two-bar gap and a missing conversion bar; an upper bound on `cache._connect` calls.
- [ ] C3. `api/data/pair_trading/activity_coingecko_tickers.py` and `activity_coingecko_derivatives.py` (Step E2) supply the CoinGecko rows; C5 reads them only through `coingecko_store`.
- [ ] C4. No venue activity job (Q-P04-1 = A); `collector_jobs.py` receives only the two CoinGecko lines of CG4. `collector.py` is not edited.
- [ ] C5. `api/analytics/pair_trading/activity.py :: build_activity(long, short, now) -> PairActivityResponse`: per leg a list of rows, each with `row_kind` (`venue-bars` | `coingecko-ticker` | `coingecko-derivative`), `venue` (named in every row), `market`, `label` ("Binance spot", "Binance via CoinGecko", "Binance USD-M perp via CoinGecko"), `source_id`, and the measures `last_close_usd`, `volume`, `buyer_initiated_volume`, `seller_initiated_volume`, `open_interest`, `funding_rate`, `perp_spot_gap`, `spread`, `depth_up_usd`, `depth_down_usd`, each a `Sourced` with unit, period and observed time; a measure that does not apply to the row kind is `not-covered` with a reason. CoinGecko ticker rows of the leg's own venues (CoinGecko `market.identifier` `binance` -> `binance-spot`, `bybit_spot` -> `bybit-spot`, map pinned at CG6; `target` = the market's quote) are placed after that venue's own rows; the other first-page tickers go to `other_coingecko_tickers` (collapsed in the web) in CoinGecko's order. States: `missing` (the source answered without the value), `not-collected-yet` (no stored copy yet), `identity-unverified` (no figure), `source-unavailable` (dated; also `stored CoinGecko file unreadable`, `Demo key missing`, `Demo key rejected`, `monthly-budget-reached` from the source status), `stale` (`CoinGecko value older than 24 h`), `not-covered`. The result type has no total, sum, average, aggregate or combined field across venues, and no function in the module adds values from two rows.
- [ ] C6. Tests `test_activity.py` (per-venue-activity scenario, hand-computed: two venues with different values for the same coin are two named rows with their own values; 24 bars with `volume_quote` 1000 and `fx_close` 0.999 give 23,976.00 USD; taker-buy 600 of base volume 1,000 coins gives buyer-initiated 600 and seller-initiated 400 (derived) on Binance and `missing` on Bybit; 23 of 24 bars gives `unavailable-input` "23 of 24 hourly bars"; one missing conversion bar gives `unavailable-input`; a venue without open interest reads `not-covered` / `missing` as defined, never 0; the response schema contains no field whose name holds total, sum, aggregate or combined; a "via CoinGecko" row directly under a venue's own row keeps its own values and time; one failed CoinGecko source marks only its rows). No new store, so no store round-trip test.
- [ ] C7. `api/scripts/pair_trading_probe_activity.py` (owner PC, owner HARD STOP, read-only network, approved CoinGecko rows only, through `coingecko_client` and the ledger, stops at the first refusal): CG0 and CG6 modes; writes a dated report under `cache/pair_trading/probe_activity/` with no CoinGecko values in clear text (counts, field names, venue and symbol pairs, matches only).
- [ ] C8. Run the touched test files - green.

#### Venue activity collectors - not built in this phase

Q-P04-1 = A (owner 2026-11-29): "Use what's already collected or budgeted ... No new data collectors, no new exchange limits." The venue activity collectors of the 16-11-26 plan (Binance USD-M, Bybit and Hyperliquid funding, open interest, premium index; `activity_store.py`; a venue job line) are not built. The rows `binance-usdm-activity`, `bybit-activity`, `hyperliquid-activity` stay `pending` (R-P04-6); a later phase may propose them again with its own measure-by-source table, approvals and shares.

### Step D - Models, router, gate lists

- [ ] D1. `api/models/pair_trading/pair.py`: `PairResponse` (`anchor_resolved: AnchorOut`, `tf`, `wl`, `n`, `ratio: {times[], values[], gaps[]}`, `inset: {tf, times[], values[], gaps[]}`, `legs: {long, short}` (A1), `ratio_change`, `fixed_amount_result_usd`, `fixed_amount_result_fraction`, `fixed_amount_label_key`, `long_change`, `short_change`, `sources`, `generated_at`); `PairActivityResponse` (`legs: {long, short}` with `rows[]` and `other_coingecko_tickers[]`, `sources`, `generated_at`); `PairContextResponse` (`tf`, `window`, `coverage_rule`, `reference` span, per leg `corr_btc`, `corr_btc_7d`, `corr_btc_90d`, `beta_btc`, `residual_vol_per_day`, `span`, `quote`, `source_id`, `market`, `fx_source_id`; pair `corr_legs`, `pair_spread_vol_per_day` with `spread_span`, `btc_exposure_at_split`, `wl`, `beta_long`, `beta_short`; `sources`, `generated_at`). No field name or literal holds a word of `FIELD_WORDS`, `VALUE_WORDS` or `COMOVE_WORDS`.
- [ ] D2. `api/routers/pair_trading/pair.py`: `GET /pair?long=&short=&anchor=&tf=&wl=&n=`, `GET /pair/activity?long=&short=`, `GET /pair/context?long=&short=&tf=&window=&wl=`; store reads only (no provider call inside a request); `long` and `short` required with the Screen's `SYMBOL_PATTERN`; 404 unknown symbol; 422 malformed symbol, equal legs, `wl` outside (0, 1) or not finite, `n` not positive or not finite, the `AnchorError` kinds (retention, span above `MAX_POINTS`, zero span), `tf`/`window` outside REF 17.2 (incl. `1d` with `7d`). `__init__.py`: one import and one include.
- [ ] D3. Gate lists: `PairResponse`, `PairActivityResponse`, `PairContextResponse` in `SECTION_MODELS`; seeded requests for the three paths in `SEEDED_REQUESTS`; `PairContextResponse` in `COMOVE_MODELS` and `/api/pair-trading/pair/context` in `COMOVE_PATHS`; no `source_text` field is added (CoinGecko venue names stay checked payload values). R-1: the three paths appended to `PHASE_01_PATHS` in `test_universe_router.py`.
- [ ] D4. Tests `test_pair_router.py`: shapes; every validation case of D2; the three figures are three distinct fields with distinct label keys; one failed CoinGecko source marks only its rows; a failed bar source for one leg marks the pair figures with the leg named; the router asserts only that its own three paths are served (T-P03-1 rule).
- [ ] D5. Run the touched test files with the three existing guard tests and `test_no_verdict_contract.py` - green.

### Step E - Web: Pair view (Paper/Dusk UI)

- [ ] E1. `web/lib/types/pair-trading/pair.ts` (mirror of D1), `web/lib/api/pair-trading/pair.ts` (three getters through the Phase 01 `getJson`).
- [ ] E2. `web/components/pair-trading/pair/ratio-geometry.ts`: pure mapping from `times`, `values`, `gaps` to drawing data on a UTC time scale (x proportional to time), line segments broken at `null`, one band per gap from its `start` to its `end`, the left (ratio) and right (change since anchor, from `values[0]`) tick labels, and a JSON summary exposed as `data-geometry` for E2E (x of every drawn point and of each band edge). `web/islands/pair-trading-ratio.svelte` (layerchart `Spline` with `defined`, `scaleUtc`, bands in `--an-*` plot ink, line in plot ink, anchor marker "anchor <R_0>"; host `.analytic-plot`; no literal colours) and one mount export `mountPairTradingRatio` in `entry.js` (used for the main chart and the inset). The legs chart reuses `mountPairTradingScreen` with two series (kinds `long`, `short`, colours `--pt-ink-long` / `--pt-ink-short`) and its axis from a pure mapping in `ratio-geometry.ts`.
- [ ] E3. `web/app/pair-trading/pair/page.tsx` (+ `pair-view.css`, tokens only: `--sh-*`, `--control-rule`, `--sp-*`, `--fs-*`, `--radius-md`, `--series-*`, `--an-*`, `--pt-ink-*`) and `web/components/pair-trading/pair/**`: header line (Step M), interval buttons, amount field and split slider; ratio chart, legs chart, "Since anchor" box with the three figures, the costs line and the ratio sentence; context block (B5); 15m inset; activity table per leg (Step M, C5: own rows, "via CoinGecko" rows, collapsed "Other venues listed by CoinGecko (N)", perp rows; every cell through `ValueCell` with its named state, unit and time in its title; no totals row); events placeholder; an empty state "Choose a long and a short leg on Screen to see the pair." (`pt-pair-empty`) when a leg is missing; an API error keeps the last data with a dated note. `views.ts`: Pair added (`{ id: "pair", href: "/pair-trading/pair", label: "Pair" }`), so the sub-navigation shows Screen and Pair; `SectionNav.tsx`: links keep the current query (inner component using `useSearchParams` under its own `<Suspense>`, fallback the plain links). `SelectionBar.tsx`: one link "Open in Pair view" (`pt-open-pair`), shown on Screen only when both legs are chosen, carrying the current query.
- [ ] E4. Vitest: `ratio-geometry` (the x positions of the points on both sides of a gap equal their positions in the ungapped fixture; the band's width equals two bar widths; no segment crosses the gap; right-axis labels equal `v / R_0 - 1` of the left ticks); the "Since anchor" box (three distinct labels, the costs line, dollar and percent both shown, the amount and split echoed, the mockup's exact strings for a fixture equal to the mockup numbers); header line text; render branches (each state of A3 and C5, `not-enough-history`, API error keeps the last data with a dated note, no legs chosen); the activity table has no totals row for a two-venue fixture and shows "via CoinGecko" rows apart; `SectionNav` keeps the query and marks the current view; `SelectionBar` shows the link only with both legs; rendered-copy check against `FORBIDDEN_WORDS` and the co-movement list, with "profit" and "loss" only inside the ratio sentence; mutation-check each distinct branch once. Updated by transfer (R-P04-9): `format-value-state.test.ts` "lists exactly one built view" -> "lists the two built views, Screen and Pair"; `SectionShell.test.tsx` "renders nothing while one view exists" -> "renders the built views (Screen and Pair)".
- [ ] E5. Run `pnpm --filter web test` for the touched files, `pnpm --filter web exec tsc --noEmit --incremental false`, `cd web && pnpm build:islands` - green.

### Step E2 - CoinGecko rows 2 and 3 (owner 19-11-26; storage and cadence owner 20-11-26, O-CG-STORE and O-CG-ENC; REF 16)

- [ ] CG0. Budget measurement and stop rule (owner HARD STOP: one-off live run on the pilot root with the owner's go, through `pair_trading_probe_activity.py --cg0`). Planned design: row 2 page 1 only (O-CG-STORE "first page"; docs F11: the 100 highest-volume tickers), 76 coins x 32.35 = 2,459 calls per month; REF 16.2 total 8,150 of 9,500 (~1,350 headroom, ~41 extra coin-pages per daily cycle). Measurement: 76 page-1 calls (counted by the ledger) recording per coin the ticker count on page 1 (100 = more pages exist), whether each verified Binance and Bybit spot market of the coin appears on page 1, and the response bytes; no paging. Stop rule: (a) if this month's ledger count plus the 76 calls would pass 9,500 minus the month's still-planned calls, do not start; (b) Phase 04 ships page 1 only; any request for more pages (or an `exchange_ids` call per venue, 2 x 76 = 152 calls per cycle, 4,918 per month, total 10,609 > 9,500) needs more than 41 extra coin-pages per cycle and goes to the contract owner with the numbers for an owner choice; nothing is trimmed or added silently; (c) a coin whose verified venue market is not on page 1 shows that venue's CoinGecko cells as `missing` ("not on CoinGecko's first ticker page") and is listed in the report.
- [ ] CG1. `sources.json`: `coingecko-tickers` (label "CoinGecko tickers", `docs_url` `https://docs.coingecko.com/demo/reference/coins-id-tickers`) and `coingecko-derivatives` (label "CoinGecko derivatives", `docs_url` `https://docs.coingecko.com/demo/reference/derivatives-tickers`), both family `activity` (never `bars`, R-3), `phase` "04", `hosts` `["api.coingecko.com"]`, written as REF 16.5 states (status `approved`, date 2026-11-19, collect, retain, display, `retain_raw` false, `key_required` true, `record_ref` "pair-trading-contracts_REF_16-11-26.md section 16 (owner decision 2026-11-19)"), `stale_after_seconds` 172800 (source-level status: a 4 h job and an hourly check that may find no coin due; the 24 h value line is `coingecko_store.age_state`, REF 16.3); R-1: `PHASE04_APPROVED_IDS = {"coingecko-tickers", "coingecko-derivatives"}` with its two lines before the shared assertion in `test_sources_gate.py`.
- [ ] CG2. `api/data/pair_trading/activity_coingecko_tickers.py` (row 2) through `coingecko_client.get("coingecko-tickers", f"/coins/{id}/tickers", {"depth": "true", "dex_pair_format": "symbol", "page": "1"}, ctx=ctx)`: allow-list projection of REF 16.1 row 2 (`market.identifier`, `market.name`, `base`, `target`, `coin_id`, `target_coin_id`, `bid_ask_spread_percentage`, `cost_to_move_up_usd`, `cost_to_move_down_usd`, `volume`, `converted_volume.usd`, `last_traded_at`, `timestamp`, `is_stale`, `is_anomaly`); stored per coin with `coingecko_store.replace_newest("coingecko-tickers", coin_id, doc, fetched_at=now)` (newest copy per coin; older removed when a newer one is stored, so never older than 48 h); rows keyed by the requested CoinGecko id and labelled "<venue> via CoinGecko"; never joined to a verified bar market and never summed. Read side: `observed_at` = the ticker's `last_traded_at` (else `timestamp`, else `fetched_at`) through `coingecko_store.age_state` (24 h line); an undecryptable file reads `source-unavailable` (`stored CoinGecko file unreadable`), value `None`.
- [ ] CG3. `api/data/pair_trading/activity_coingecko_derivatives.py` (row 3): `GET /derivatives?coin_ids=<CoinGecko ids of coins with a verified perp row, at most 250>&exchange_ids=<the CoinGecko derivatives exchange ids of binance-usdm, bybit-linear, hyperliquid-perp>&contract_type=perpetual&per_page=250&page=<n>`, paging only while a page holds 250 rows (one page today: 59 coins, 218 perp rows); allow-list REF 16.1 row 3 plus `exchange_id` (R-P04-5); stored with `coingecko_store.write("coingecko-derivatives", doc, fetched_at=now)` and `prune` (48 h, never the newest). A ticker attaches to a coin only when (`exchange_id` mapped to `source_id`, `symbol`) equals a `verified` current perp row in `identity.json` (REF 5 rules 9 and 10); CoinGecko's `coin_id` is never used to attach; every other ticker is `identity-unverified` and yields no figure. Units: `open_interest`, `volume_24h` USD (docs); `funding_rate` and `basis` shown "as CoinGecko states it" with the unit pinned at CG6; `price` string parsed as a decimal; `last_traded_at` Unix seconds to ISO.
- [ ] CG4. Two job lines in `collector_jobs.py` (by transfer): row 2 `coingecko-tickers` as an hourly check (`collector.Job("coingecko-tickers", "api.coingecko.com", 3600, 9, run)`) requesting at most 4 coins whose newest stored copy is older than 23 h or unreadable, oldest first (`coingecko_coin_profile.due` pattern); row 3 `coingecko-derivatives` every 4 h (`Job(..., 14400, 9, run)`, one call per page). Pin: `PHASE04_JOB_FACTORIES = [activity_coingecko_tickers.collector_jobs, activity_coingecko_derivatives.collector_jobs]` appended as ` + PHASE04_JOB_FACTORIES` after `UNLOCK_STAGE1_JOB_FACTORIES` in `test_collector.py` (R-4). After the pull the owner restarts the collector so the new lines load (owner HARD STOP, live step F4).
- [ ] CG5. Tests `test_activity_coingecko_tickers.py`, `test_activity_coingecko_derivatives.py` (fixtures under `fixtures/activity/coingecko/` built from the documented example shapes, then corrected at CG6): projection drops `trust_score`, `trade_url`, `coin_mcap_usd`, `last_fetch_at`, `converted_last` and every unlisted field (REF 13 list), proven absent after projection and on disk; key only in the `x-cg-demo-api-key` header and never in logs; `Demo key missing`, `Demo key rejected` and `monthly-budget-reached` give `source-unavailable` with that reason and no request; the request params are exactly the CG2 / CG3 sets (no `exchange_ids` on row 2; `coin_ids` only for coins with a verified perp row); a 250-row page asks for page 2, a 249-row page does not; an unmatched derivative symbol or exchange is `identity-unverified`; a DEX ticker keeps its symbols. Storage (fixed clock, fake codec): a ticker with `observed_at` exactly 24 h old reads `ok`, at 24 h + 1 s `stale` with reason `CoinGecko value older than 24 h`; a derivatives file exactly 48 h old is kept and one at 48 h + 1 s pruned (the newest is never pruned); a damaged or undecryptable file reads `source-unavailable` (`stored CoinGecko file unreadable`) with value `None`, never 0; the bytes on disk are not plain JSON; the row-2 job takes at most 4 coins per tick, those older than 23 h, unreadable first; a failure of either job does not stop the bar sweeps (fake-clock `run_once`).
- [ ] CG6. Owner-PC (owner HARD STOP): one real call per row through `pair_trading_probe_activity.py --cg6` (row 2 for one coin, row 3 for the filtered list): shapes compared with the allow-lists and recorded; the `market.identifier` and `exchange_id` maps and the per-venue derivative symbol forms pinned; `funding_rate` and `basis` units pinned against the documented example and a venue's published value; fixtures corrected if a shape differs, tests re-run; one opt-in `-m integration` real-shape pin per row.

### Step F - Seeder, E2E, owner-PC checks

- [ ] F1. `api/scripts/pair_trading_seed/pair.py` (`seed(today, facts)`, `check(facts)`) and one call in `seed_e2e_pair_trading.py` after the screen seed: through the real writers and the real analytics, using the Phase 03 seed coins where they already hold a designed state (two-quote pair AVAX (USDT) / HBAR (USDC) on the moving seeded conversion bars; one-quote pair; the gapped coin BCH as a leg; ZEC (`anchor-not-covered`) as a short leg; ADA (575/720) for `not-enough-history`); for activity: two venue markets with different values for one leg, a Bybit row (`missing` buyer- and seller-initiated), CoinGecko row-2 and row-3 files written through `coingecko_store` (real DPAPI under Playwright; same Windows user for seeder and API), an unmatched derivative (`identity-unverified`), a stale CoinGecko copy. The manifest holds the expected figures hand-computed by the seed from the stored closes with plain arithmetic, independent of `pair.py`. Rule (F20): no Phase 01-03 manifest fact changes; if a needed identity or bar row would change one, the seed does not write it. `check()` fails naming any missing state; `test_pair_seed.py` proves `check()` and that the earlier facts are equal with and without the Phase 04 call.
- [ ] F2. `web/e2e/pair-trading-pair.spec.ts`: the Pair link appears in the sub-navigation and opens the view with the legs chosen on Screen (query kept); "Open in Pair view" appears on Screen with both legs and opens the same URL; the "Since anchor" box shows the manifest values for the two-quote pair at 50/50 and after changing the split to 70/30; changing the amount changes the dollar figure and not the percent; the costs line and the ratio sentence are visible; the gap band is present and the neighbouring points' x positions (from `data-geometry`) match the manifest; the 15m inset is drawn; the activity table shows two venue rows with different values, a "via CoinGecko" row apart from them, a named missing state, and no totals row; the `anchor-not-covered` pair shows its reason and no figure; the context block shows the manifest values and "not enough history" for the ADA leg; reload keeps legs, anchor, interval, split and amount; the events box is labelled placeholder and draws no marker; "Powered by CoinGecko" is visible; no Timeline link, evidence panel, headline or conditions element; no mockup-only text; visible text has no forbidden word. Transfer edits (R-P04-9, R-P04-10): `pair-trading-screen.spec.ts` line 130 becomes "the sub-navigation lists Screen and Pair, Screen current" (comment lines 125-126 updated); `route-inventory.ts` rows `{ name: "pair trading pair (no legs)", path: "/pair-trading/pair", ready: '[data-testid="pt-pair-empty"]' }` and `{ name: "pair trading pair", path: "/pair-trading/pair?long=<seed long>&short=<seed short>", ready: '[data-testid="pt-ratio-chart"] path' }` (seed symbols are fixed constants of the Phase 04 seed).
- [ ] F3. Owner runs `pair_trading_probe_activity.py` (CG0, CG6) on the PC with the owner's go; report paths and results recorded; fixtures corrected if a real shape differs, and the tests re-run.
- [ ] F4. Owner-PC check on real data (owner HARD STOP): after the pull and the collector restart, the two CoinGecko jobs run for at least 24 hours inside the ledger caps (ledger count before and after recorded); open the Pair view for two real pairs (one same-quote, one cross-quote if the identity allows) on a copy of the pilot store, record the three figures, the conversion sources, the venue rows and the "via CoinGecko" rows; run `pair_trading_pair_timing.py` and record the mockup cross-check against the mockup's numbers.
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
| P04-8 (AC-8 live leg) | Real response shapes are pinned on the owner's PC for each activity source used (CoinGecko rows 2 and 3) | `pair_trading_probe_activity.py` CG6 report; opt-in integration pins (Hybrid) |
| P04-9 (SPEC outcome 16; owner decision 2026-11-20, REF 17) | Co-movement of the legs and of each leg against BTC is shown with window and bars used; under 80% coverage reads "not enough history"; each leg's beta and residual volatility, the pair's trailing 30-day spread volatility and the BTC exposure at the split match hand-computed values | `test_pair_context.py` (B3 table); vitest B5 |
| P04-10 (part of AC-19) | No verdict field, value or wording in the three endpoints or the Pair view; "buyer-initiated / seller-initiated volume" wording only | `test_no_verdict_contract.py` with this phase's lists; vitest and E2E rendered-copy checks; three existing guards; `perp-label-scope.spec.ts` on both Pair rows |
| P04-11 (part of AC-20) | With one CoinGecko source, one bar source or the conversion source failed or stale, only that area is marked with its time, last good data stays dated | pair source-failure-and-staleness scenario: `test_pair_router.py`, `test_pair_states.py`, `test_activity.py`, vitest |
| P04-12 (C-12, C-10) | No request to an unapproved source; the CoinGecko jobs stay inside the ledger caps (4 coins per hourly tick, one row-3 page per 4 h) | `test_activity_coingecko_*.py` (fake clock); CG0 numbers; owner-PC check F4 ledger counts |
| P04-13 (C-9) | `collector.py` is unedited; nothing under `cache/perp/**` or `/pairs` is read or changed | `git diff --stat` gate |
| P04-14 (REF 16 rows 2, 3) | CoinGecko ticker and derivative rows are shown per venue labelled "via CoinGecko", never summed or merged into a venue row; a derivative row attaches only to a `verified` perp market; excluded fields never reach disk; the three failure reasons are named; row 2 refreshes daily, page 1 only; values are `stale` past 24 h; stored files are DPAPI-encrypted and a decrypt failure reads `source-unavailable`, never 0 (O-CG-STORE, O-CG-ENC 20-11-26) | Step CG5 tests; owner-PC records CG0, CG6 |
| P04-15 (REF 17.3, 13; AC-19) | No neutral split, hedge ratio, pair score or forbidden co-movement word in `/pair/context` or the context block | `test_no_verdict_contract.py` with the co-movement list; vitest and E2E rendered copy |
| P04-16 (Step M) | Every mockup element is built as mapped in Step M or deliberately not built (Timeline link, mockup annotations); depth is labelled ±2%; the events box is a labelled placeholder with no markers | vitest E4/B5 exact strings; E2E F2 |
| P04-17 (REF 7) | Switching between Screen and Pair keeps the URL selection; "Open in Pair view" appears only with both legs chosen | vitest E4; E2E F2 |
| P04-18 (Paper/Dusk UI) | The Pair view uses the section tokens and leg identities (`--pt-ink-long` blue, `--pt-ink-short` amber), no literal colour, and passes the contrast audit in Paper and Dusk | `contrast.spec.ts` on both Pair rows; vitest class checks |
| P04-19 (Step P, B-i watch) | Every Pair endpoint cold under 8 s and warm under its limit on a store copy with file times kept; the cold `/collection` time is recorded | `pair_trading_pair_timing.py` output in the report; `test_pair_cache.py` |
| P04-20 (mockup real data) | On the pilot copy, the SOL / ETH figures equal the mockup's numbers at displayed precision | `pair_trading_pair_timing.py` cross-check output (owner-PC, Hybrid) |
| P04-21 (registry) | Every shared file changed only in the lines granted (R-P04-9 to R-P04-11, R-1, R-4, the `bar_store.py` and `co_movement.py` add-only transfers) | Exit Gate own-lines diffs |

---

## Exit Gate

Run once, after the last edit, from the repo root (RT4: all of RT3, Playwright and the evidence pack). `<base>` is the commit Main records as the EXECUTE base.

```bash
uv run --project api pytest api/tests/pair_trading -q
# Expected: all passed

UV_FROZEN=1 uv run --project api pytest api/ -q
# Expected: no failure beyond the saved baseline (5120 passed / 16 skipped / 11 deselected plus this phase's new tests)

pnpm --filter web test
# Expected: no failure beyond the saved baseline (810 in 82 files plus this phase's new tests)

pnpm --filter web exec tsc --noEmit --incremental false
# Expected: exit 0

cd web && pnpm build
# Expected: exit 0 (runs build:islands, so the pair-trading-ratio island is built, then next build)

cd web && SCREENER_REFRESH_WORKER=0 pnpm test:e2e -- pair-trading-pair pair-trading-screen pairs screener narrative contrast perp perp-label-scope
# Expected: all pass (92 baseline + the new Pair spec + 4 contrast + 2 perp-label-scope cases); pairs.spec.ts unmodified; known flake narrative.spec.ts:192 re-run alone if it fails

git diff --stat <base>..HEAD -- api/data/pair_trading/collector.py api/data/pair_trading/budget.py api/data/pair_trading/budget_shares.json api/analytics/pair_trading/anchors.py api/analytics/pair_trading/screen.py web/lib/pair-trading/selection.ts web/lib/pair-trading/chart-ink.ts web/app/pair-trading/pair-trading.css web/app/pair-trading/layout.tsx web/components/shell/AppNav.tsx web/playwright.config.ts api/data/pair_trading/coingecko_client.py api/data/pair_trading/coingecko_store.py api/models/pair_trading/common.py api/routers/pairs.py api/analytics/cointegration web/app/pairs web/lib/api/pairs.ts api/data/cache/perp .github
# Expected: empty

git diff <base>..HEAD -- api/data/pair_trading/bar_store.py api/analytics/pair_trading/co_movement.py api/data/pair_trading/collector_jobs.py api/data/pair_trading/sources.json api/routers/pair_trading/__init__.py api/scripts/seed_e2e_pair_trading.py api/tests/pair_trading/test_collector.py api/tests/pair_trading/test_sources_gate.py api/tests/pair_trading/test_universe_router.py api/tests/pair_trading/no_verdict.py api/tests/pair_trading/test_no_verdict_contract.py web/lib/pair-trading/views.ts web/components/pair-trading/SectionNav.tsx web/components/pair-trading/SelectionBar.tsx web/islands/entry.js web/e2e/route-inventory.ts web/e2e/pair-trading-screen.spec.ts web/lib/pair-trading/__tests__/format-value-state.test.ts web/components/pair-trading/__tests__/SectionShell.test.tsx
# Expected: added lines only where granted; bar_store.py and co_movement.py add-only (no existing line changed); every other line unchanged

git diff --check <base>..HEAD
# Expected: empty
```

- All checklist items checked; hand workings for both worked checks, the gap case and the context table are in the test files.
- CG0 numbers, the CG6 probe report, the F4 real-data check and the P4 timing output recorded in the report; `web/e2e/.pair-trading-manifest.json` never staged.
- Regression: Phase 01-03 and Phase 06 Stage 1 gates and `/pairs` E2E pass unchanged.
- Independent tester re-ran the gates; the owner confirmed the Pair view on the PC (User Confirmation).
- Phase report written to the report destination above.

What green proves: AC-6, AC-7 and AC-8 on seeded data and on the real approved CoinGecko rows and Phase 02 bars. What it does not prove: the evidence panel (AC-9, Phase 07); any result after fees, funding, borrowing or slippage; venue activity from the exchanges' own futures APIs (not collected, Q-P04-1 = A); CoinGecko tickers beyond the first page.

---

## Blockers That Would Justify BLOCKED Status

- Phase 01, 02 or 03 not VERIFIED, the validate-contract still "Needs PVL", or no "ENTER EXECUTE MODE" from the owner.
- A needed transfer (R-P04-9 to R-P04-11, the `bar_store.py` or `co_movement.py` add-only grant) not recorded: the step that needs it stops.
- CG0 shows the planned row-2 design cannot fit 9,500 calls per month, or the owner asks for more pages than fit: stop for the owner's choice.
- No verified perp row matches any CoinGecko derivative ticker at CG6: funding and open interest read `identity-unverified` / `missing` for every coin; reported to the owner before acceptance of P04-8.
- A true time axis cannot be drawn without a new dependency (not expected: Step 0.5).
- No cross-quote real pair exists: the two-quote case is proven on the seed only and this is stated to the owner.
- A needed edit falls outside the Phase 04 registry rows and grants, or would change `collector.py`, `anchors.py`, `screen.py`, `selection.ts`, `common.py` or an existing `bar_store.py` / `co_movement.py` function.
- An existing guard test, `pairs.spec.ts`, a perps-branch spec or an earlier phase's gate fails because of this phase's change.

---

## Phase Loop Progress

Orchestrator reads this before deciding which subagent to spawn next. The canonical 7-step inner loop
`R → I → P → PVL → E → EVL → UP` SKIPS SPEC (SPEC ran once in the outer program loop).

- [x] 1. RESEARCH — research-agent (P04Plan, Opus, 28-11-26): Step 0 done; Phase 01-03 and 06 reports read; code mapped; plan drift F1-F24; timings and mockup cross-check on a store copy; questions answered 29-11-26 (Decisions below)
- [ ] 2. INNOVATE — not run as a separate step: the approach choices were Q-P04-1 to Q-P04-4, answered 29-11-26 (owner: Q-P04-1 = A, Q-P04-2 = A; Main: Q-P04-3 = A, Q-P04-4 = C) and applied in this plan; PVL checks them
- [x] 3. PLAN-SUPPLEMENT — plan-agent (P04Plan, Opus, 28-11-26; decisions applied 29-11-26): this plan updated for the code, the mockup (Step M), the Paper/Dusk UI, speed (Step P), CoinGecko rows 2 and 3, the registry transfers and the four decisions; Inner Loop Refresh Note below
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
- Edited by transfer, own lines only: `api/routers/pair_trading/__init__.py`, `api/scripts/seed_e2e_pair_trading.py`, `api/data/pair_trading/sources.json`, `api/data/pair_trading/collector_jobs.py`, `test_collector.py` (R-4), `test_sources_gate.py` and `test_universe_router.py` (R-1), `no_verdict.py`, `test_no_verdict_contract.py`, `views.ts`, `SectionNav.tsx`, `format-value-state.test.ts` and `SectionShell.test.tsx` (one case each, R-P04-9), `SelectionBar.tsx`, `web/islands/entry.js`, `web/e2e/route-inventory.ts` (R-P04-10), `web/e2e/pair-trading-screen.spec.ts` (R-P04-9); add-only `bar_store.py` (Q-P04-3 = A) and `co_movement.py` (Q-P04-4 = C).
- Read only: `anchors.py`, `screen.py` (`cached`, `store_token`), `budget.py`, `sources.py`, `identity.py`, `collector.py`, `common.py`, `selection.ts`, `chart-ink.ts`, `coingecko_client.py`, `coingecko_store.py`, the existing `bar_store.py` and `co_movement.py` functions.
- External hosts: `api.coingecko.com` only (through the ledger, after the owner's go for the live steps).

---

## Public Contracts

- New: `GET /api/pair-trading/pair` (with `legs` and `inset`), `/pair/activity` (rows per venue with `row_kind`), `/pair/context` (REF 17.4 additions plus `corr_btc_7d`, `corr_btc_90d`, `corr_legs`, `beta_long`, `beta_short`); route `/pair-trading/pair`; island mount `mountPairTradingRatio`; CoinGecko stores `cache/pair_trading/coingecko/coingecko-tickers/<coin_id>/` and `coingecko-derivatives/`; probe output `cache/pair_trading/probe_activity/`; two job lines in `collector_jobs.py`; add-only `bar_store.read_usd_markets_many` and `co_movement.leg_rows`, readable by Phases 07 and 08.
- Unchanged: every existing route and response; `/pairs` and its statistics; the Screen view (apart from the sub-navigation now showing Screen and Pair and the "Open in Pair view" link with both legs); `collector.py`, `budget.py`, `anchors.py`, `screen.py`, `selection.ts`, `common.py`; every existing `bar_store.py` and `co_movement.py` function.
- Compatibility rule for later phases: Phase 08 adds its strip and Phase 07 its evidence panel (and the events box content) to `pair/page.tsx` and `pair-trading-pair.spec.ts` with their own lines only; no later phase adds a cross-venue total.

---

## Verification Evidence

| Gate / Scenario | Strategy | Proves SPEC criterion |
|---|---|---|
| pair-ratio golden-value scenario: `test_pair_golden.py`, `test_pair_gaps.py` (one leg gapped; gap start and end; unchanged axis positions of neighbours), vitest `ratio-geometry`, E2E geometry | Fully-Automated | AC-6 |
| ratio-versus-position-result golden-value scenario: both REF 8.5 worked checks at 50/50, 70/30 and 30/70, dollar figure for `n`, unconverted values not returned | Fully-Automated | AC-7 |
| label check: costs line present, ratio never labelled profit or loss (`test_pair_router.py`, vitest, E2E) | Fully-Automated | AC-7; C-4 |
| per-venue-activity scenario: `test_activity.py` (two exchanges with different values, a measure not provided, "via CoinGecko" rows apart, no total field), vitest no-totals row, E2E table | Fully-Automated | AC-8 (automated leg) |
| Owner-PC `pair_trading_probe_activity.py` CG0 and CG6 reports + opt-in `-m integration` shape pins per CoinGecko row | Hybrid | AC-8 (live leg) |
| `test_pair_context.py` (hand-computed co-movement, beta, residual volatility, spread volatility, BTC exposure at 50/50, 70/30 and 30/70, 80% coverage boundary, parity with the Screen rows) | Fully-Automated | SPEC outcome 16; owner decision 2026-11-20 |
| `test_no_verdict_contract.py` with this phase's models and requests + vitest and E2E rendered-copy checks + three existing guards + `perp-label-scope.spec.ts` | Fully-Automated | part of AC-19; C-20 |
| pair source-failure-and-staleness scenario: `test_pair_router.py`, `test_pair_states.py`, `test_activity.py`, vitest | Fully-Automated | part of AC-20 |
| `test_activity_coingecko_*.py` fake-clock job checks + owner-PC 24-hour run with ledger counts | Hybrid | C-10, C-12 |
| `pair_trading_pair_timing.py` (cold, warm, concurrent set, mockup cross-check) | Hybrid | AC-6/AC-7 on real data; B-i record |
| `contrast.spec.ts` (Paper, Dusk) on both Pair rows | Fully-Automated | UI adoption O-UI-26 |
| `pairs.spec.ts` unchanged and green; `git diff --stat` on forbidden paths empty; own-lines diffs | Fully-Automated | AC-1 regression; SPEC Out Of Scope |

Manual test for the owner after EVL: on Screen pick a long and a short leg, open Pair (sub-navigation or "Open in Pair view"), read the three figures, change the split to 70/30 and the amount to another number, check one leg's change against the exchange's own chart, read the activity table to confirm each exchange and each "via CoinGecko" row stands alone and nothing is added up, and read the leg context against the Screen's coin list for the same window.

---

## Test Infra Improvement Notes

- The E2E API runs on the wall clock while the seeders pin their own `now` (Phase 03 F11); the Pair seed computes its manifest from the stored bars at seed time, so a run crossing an hour boundary can shift the newest bar. Same candidate as Phase 03: a test-only API clock (needs a REF 14 env name).
- Timing checks (Step P4) are a script, not a pytest gate, because they depend on the PC and a store copy.
- CoinGecko venue names are third-party labels checked as ordinary payload values by the no-verdict gate on seeded data only; a real venue name holding a listed word would show on the page but fail no test. Candidate for the contract owner (REF 13 `source_text` list), not built here.

---

## Resume and Execution Handoff

- Selected plan file path: `process/features/pair-trading/active/pair-trading_16-11-26/phase-04-pair_PLAN_16-11-26.md`
- Last completed step: RESEARCH and PLAN-SUPPLEMENT (28-11-26, P04Plan, Opus); plan edits uncommitted in worktree `C:/Users/jamir/Documents/my_site-pair-trading` (branch `claude/pair-trading-p06-supply-s1` at `bdf96531`), carried to the Phase 04 branch Main creates from Phase 06 Stage 1's head
- Validate-contract status: Needs PVL (see `## Validate Contract`)
- Supporting context files loaded: the umbrella plan (Current Execution State 28-11-26); `pair-trading-contracts_REF_16-11-26.md`; `phase-blast-radius-registry.md`; the Phase 01, 02, 03, 06 reports; the Phase 03 plan; the frozen SPEC; the Pair mockup. To load before EXECUTE: `process/context/all-context.md`, `architecture.md`, `operating-instructions.md`, `north-star.md`, `decisions.md`, `data-sources/all-data-sources.md`, `tests/all-tests.md`
- Execute anchor: `process/features/pair-trading/active/pair-trading_16-11-26/phase-04-pair_PLAN_16-11-26.md`
- Supporting phase files: `process/features/pair-trading/active/pair-trading_16-11-26/pair-trading-contracts_REF_16-11-26.md`, `process/features/pair-trading/active/pair-trading_16-11-26/phase-blast-radius-registry.md`, `process/features/pair-trading/active/pair-trading_16-11-26/pair-trading-umbrella_PLAN_16-11-26.md`, `process/features/pair-trading/active/pair-trading_16-11-26/references/pair-view-mockup_21-11-26.png`
- Contract changes: CR-PT-04-1 answered 16-11-26 (notional `n`); CR-05-1 resolved 17-11-26; CR-CM-1 applied 20-11-26; settled 29-11-26 for the contract owner to apply: R-P04-1 to R-P04-12 (below), including CR-P04-3 and CR-P04-4 (Main as contract coordinator)
- Next step: the contract owner applies R-P04-1 to R-P04-12 (REF, registry, umbrella); then spawn vc-validate-agent for PVL on this plan. Do not call CoinGecko or any venue host before the owner's go for CG0, CG6 and F4; do not execute without the owner's "ENTER EXECUTE MODE" for Phase 04 (RIPER-5).

---

## Inner Loop Refresh Note (28-11-26; decisions pass 29-11-26)

Sections changed by PLAN-SUPPLEMENT (28-11-26): header (date, status, contracts, mockup line, supplement paragraph, quick links); Purpose (jobs, not-list); Overview (context, inputs table with real signatures, Defaults table rows for ratio levels, late start, provenance, interval, anchor, split, inset, context window and numbers, venue rows, CoinGecko rows, perp-to-spot gap, activity history, caching, events strip; REF 17.1 line in the formulas); Execution strategy (Opus only); new Research Findings; Entry Gate; Blast Radius; Step 0 (done); new Steps P and M; A1-A6; B1-B3, B5; Step C rewritten; D1-D4; E2-E4; CG0-CG6; F1-F4; Acceptance Criteria P04-8, P04-10 to P04-12, P04-14, new P04-16 to P04-21; Exit Gate; Blockers; Phase Loop Progress; Touchpoints; Public Contracts; Verification Evidence; Test Infra notes; Resume handoff; this note; Contract Edits; Validate Contract. Unchanged: frozen REF 8.5 formulas, the A4 worked-check numbers (fractions added), the B3 expected values (one row and the leg-leg range added), Phase Completion Rules.

Decisions pass (29-11-26): the conditional branches the four answers settle are removed (venue collectors recorded as not built; `bar_store.py` and `co_movement.py` add-only steps C2a and B1a added; no `build_co_movement` fallback); header, Purpose, Defaults table (context numbers, CoinGecko rows, perp-to-spot gap, caching), F1-F3, F7, Entry Gate, Blast Radius, Step 0.2-0.4 and 0.7, P3, Step M row, B1, Step C, P04-8, P04-21, Exit Gate, Blockers, Phase Loop Progress, Touchpoints, Public Contracts, Resume handoff, Decisions (replaces the questions), Contract Edits (settled), Validate Contract item 1.

---

## Decisions (answered 29-11-26)

- **Q-P04-1 = A** (owner, 2026-11-29): "Use what's already collected or budgeted: our own exchange prices and volume, plus CoinGecko's daily liquidity data (spread, ±2% depth) and its 4-hourly futures data (funding, open interest). No new data collectors, no new exchange limits." Applied: Step C builds activity from Phase 02 bars and CoinGecko rows 2 and 3; the venue activity collectors (Binance USD-M, Bybit, Hyperliquid; `activity_store.py`; a venue job line) are recorded as not built; `binance-usdm-activity`, `bybit-activity`, `hyperliquid-activity` stay `pending` (R-P04-6); no `budget_shares.json` row; the perp-to-spot gap is CoinGecko's `basis` as stated.
- **Q-P04-2 = A** (owner, 2026-11-29): "Each exchange row shows our own price and volume. Directly underneath, a separate row labelled 'via CoinGecko' shows its spread and ±2% depth (dated), and futures rows show funding and open interest. Nothing is merged; depth is labelled ±2%." Recorded as an owner-approved change to the mockup's table layout (the mockup's Spread / Depth ±1% / Funding / Open interest columns on the spot rows are replaced by these separate rows). Applied: Defaults table, Step M, C5, E3, CG2, CG3.
- **Q-P04-3 = A** (Main as contract coordinator, 2026-11-29): add-only `bar_store.read_usd_markets_many` by transfer (CR-P04-3; Step C2a; test `test_bar_store_markets.py`); existing `bar_store.py` functions unchanged.
- **Q-P04-4 = C** (Main as contract coordinator, 2026-11-29): add-only `co_movement.leg_rows` by transfer (CR-P04-4; Step B1a; test `test_co_movement_legs.py`); existing `co_movement.py` functions unchanged.

---

## Contract Edits for the Contract Owner (settled 29-11-26)

Not applied by this plan: the REF, the registry and the umbrella are the contract owner's. Exact text per edit, in the form the 29-11-26 decisions settle.

- **R-P04-1 (REF 10, row 04 `/pair`):** replace the "Returns" cell with `` `anchor_resolved`, `tf`, `wl`, `n`, `ratio: {times[], values[], gaps[]}` (`values[0]` = `R_0` from the anchor opens when both legs have the anchor bar, else null; later values at bar closes), `inset: {tf: "15m", times[], values[], gaps[]}` (ratio levels over the last 48 hours), `legs: {long, short}` (each: `symbol`, `coin_id`, `source_id`, `market`, `quote`, `fx_source_id`, `first_bar`, `baseline_state`, `p0_usd`, `last_usd`, `changes[]`), `ratio_change`, `fixed_amount_result_usd` (for notional `n`, echoed back), `fixed_amount_result_fraction` (+ label text key), `long_change`, `short_change`, each `Sourced`; `long_change` / `short_change` carry their leg's provenance, the ratio and fixed-amount figures the provenance of the leg whose newest used bar is older, with both series named in `source_label` (REF 4 has one `prov` per value) ``.
- **R-P04-2 (REF 10, row 04 `/pair/activity`):** replace the "Returns" cell with `` per leg `rows[]` and `other_coingecko_tickers[]`; each row `row_kind` (`venue-bars` | `coingecko-ticker` | `coingecko-derivative`), `venue`, `market`, `label`, `source_id`, and `last_close_usd`, `volume`, `buyer_initiated_volume`, `seller_initiated_volume`, `open_interest`, `funding_rate`, `perp_spot_gap`, `spread`, `depth_up_usd`, `depth_down_usd`, each `Sourced` (a measure that does not apply to the row kind is `not-covered`); `venue-bars` rows are the leg's verified spot markets (every quote) with 24 h figures from the last 24 completed 1h bars (all 24 required; buyer-initiated = Binance taker-buy base volume, seller-initiated = base volume minus it, in coins); directly under each `venue-bars` row its "<venue> via CoinGecko" `coingecko-ticker` row (spread, depth ±2%, dated; owner 2026-11-29, Q-P04-2); `coingecko-derivative` rows attach to verified perp markets (funding, open interest, basis); `perp_spot_gap` on them is CoinGecko's `basis` as stated (owner 2026-11-29, Q-P04-1); nothing is merged and no cross-venue total field exists ``.
- **R-P04-3 (REF 17.4, `/pair/context` bullet):** replace `adds per leg `beta_btc`, `residual_vol_per_day`, `corr_btc` (from `co_movement.py`, not recomputed), and for the pair `pair_spread_vol_per_day` (trailing 30 days) and `btc_exposure_at_split` with `wl` echoed; each `Sourced` with its `WindowSpan`.` with `adds per leg `corr_btc`, `corr_btc_7d`, `corr_btc_90d`, `beta_btc`, `residual_vol_per_day` and `span` (the Screen's own row values for the same `cm`, through `co_movement.leg_rows`, not recomputed), and for the pair `corr_legs` (correlation of the two legs' returns with 95% range and span), `pair_spread_vol_per_day` (trailing 30 days, its own `WindowSpan`) and `btc_exposure_at_split` with `wl`, `beta_long` and `beta_short` echoed; each `Sourced` with its `WindowSpan`.`
- **R-P04-4 (REF 16.1 row 2; 16.2 row 2 working):** endpoint cell `GET /coins/{id}/tickers?depth=true&dex_pair_format=symbol`, page 1 only (default order `volume_desc`: the 100 highest-volume tickers by `converted_volume`; docs read 28-11-26); append to the allow-list cell `(cost_to_move_up_usd / cost_to_move_down_usd = cost to move the price 2%, labelled "Depth ±2%"; shown in a separate "<venue> via CoinGecko" row directly under the venue's own row, owner 2026-11-29)`; 16.2 row 2 working `76 x 32.35, page 1 only (O-CG-STORE); a second page or a per-exchange request (`exchange_ids` takes one exchange) is a new owner decision under the headroom rule`.
- **R-P04-5 (REF 16.1 row 3; 16.2 row 3 working):** endpoint cell `GET /derivatives?coin_ids=<CoinGecko ids of coins with a verified perp row (at most 250)>&exchange_ids=<CoinGecko derivatives exchange ids mapped to binance-usdm, bybit-linear, hyperliquid-perp>&contract_type=perpetual&per_page=250`, a next page only while a page holds 250 rows; allow-list adds `exchange_id`; identity rule cell `a row attaches to a coin only when (`exchange_id` mapped to `source_id`, `symbol`) equals a `verified` perp row of that coin in `identity.json` (section 5 rules 9 and 10; the map and the symbol forms pinned by Phase 04 CG6); CoinGecko's `coin_id` never attaches a row; otherwise `identity-unverified`, no figure`; units note `open_interest` and `volume_24h` in USD (docs); `funding_rate` and `basis` units pinned at Phase 04 CG6; 16.2 row 3 working `6 x 31, one page of 250 per run (59 coins, 218 verified perp rows on 28-11-26); each extra page per run adds 186`.
- **R-P04-6 (REF 6 approval table, new row after the `coingecko-tickers` row; REF 3 and REF 6 candidate table):** new row `| binance-usdm-activity, bybit-activity, hyperliquid-activity | fapi.binance.com, api.bybit.com, api.hyperliquid.xyz | pending; not built by Phase 04 | - | 2026-11-29 (owner, Q-P04-1 = A) | phase-04-pair_PLAN_16-11-26.md | per-venue activity comes from Phase 02 bars and CoinGecko rows 2 and 3 ("No new data collectors, no new exchange limits"); a later phase may propose these sources again with its own measure-by-source table, approvals and shares |`; in the REF 6 candidate table row "bars, activity" change `02 (bars), 04 (activity)` to `02 (bars); activity not collected from these venues (Phase 04 uses Phase 02 bars and CoinGecko rows 2 and 3, owner 2026-11-29)`; in REF 3, `collector_jobs.py` row, replace `04 adds one line for its activity job` with `04 adds its CoinGecko row 2 and row 3 job lines (no venue activity job, owner 2026-11-29)`, and in the `budget_shares.json` row replace `04 (only for a host without a row, or an owner-approved share change), ` with `` (Phase 04 adds no row, owner 2026-11-29).
- **R-P04-7 (REF 8.3, after `read_usd_bars_many`):** `def read_usd_markets_many(keys: list[tuple[str, str, str]], interval: BarInterval, start, end, *, now=None) -> dict[tuple[str, str, str], UsdBarSeries]   # (coin_id, source_id, market) keys; same result per key as read_usd_bars for that market; one registry load, one connection, one read per conversion series (Phase 04, CR-P04-3)`; REF 15 entry `CR-P04-3 (29-11-26, Main as contract coordinator, Q-P04-3 = A): section 8.3 adds read_usd_markets_many (Phase 04, by registry transfer of bar_store.py, add only; existing functions unchanged).`
- **R-P04-8 (REF 17.1, note after the measures table; REF 15):** after the table `Phase 04 reads the per-leg values through `co_movement.leg_rows(coin_ids, with_id, tf, window, now) -> list[CoMoveRow]`, which builds rows with the same code as `build_co_movement` for only the given coins (CR-P04-4).`; REF 15 entry `CR-P04-4 (29-11-26, Main as contract coordinator, Q-P04-4 = C): co_movement.py adds leg_rows (Phase 04, by registry transfer, add only; existing functions unchanged).`; REF 15 also records, in one entry dated 29-11-26, R-P04-1 to R-P04-6 (owner decisions Q-P04-1 = A, Q-P04-2 = A and the Phase 04 PLAN-SUPPLEMENT findings).
- **R-P04-9 (registry, "Shared entry files"):** in the `views.ts` + `SectionNav.tsx` row append `; 04 also changes the one-view test cases `web/lib/pair-trading/__tests__/format-value-state.test.ts` ("lists exactly one built view") and `web/components/pair-trading/__tests__/SectionShell.test.tsx` ("renders nothing while one view exists") to the two-view cases (Phase 01 files, those cases only)`; in the `web/e2e/pair-trading-screen.spec.ts` row change `03, 08` to `03, 04 (lines 125-126 comment and 130 only: the sub-navigation now lists Screen and Pair), 08`; in the `api/data/pair_trading/bar_store.py` row replace `03 (adds read_usd_bars_many only; existing Phase 02 functions unchanged)` with `03 (adds read_usd_bars_many only), 04 (adds read_usd_markets_many only, CR-P04-3; test test_bar_store_markets.py); existing functions unchanged`; new row `| api/analytics/pair_trading/co_movement.py | 03 | 04 (adds leg_rows only, CR-P04-4; test test_co_movement_legs.py); existing functions unchanged |`; in the `budget_shares.json` row replace `04 (only a host without a row, or an owner-approved share change), ` with `` (Phase 04 adds no row, owner 2026-11-29); in the `collector_jobs.py` row replace `04 (its activity job and CoinGecko rows 2 and 3)` with `04 (CoinGecko rows 2 and 3)`.
- **R-P04-10 (registry, `web/e2e/route-inventory.ts` row):** change `one `/pair-trading` row (Phase 03, O-UI-26)` to `one `/pair-trading` row (Phase 03, O-UI-26) and two `/pair-trading/pair` rows, without legs and with the seeded legs (Phase 04; `perp-label-scope.spec.ts` requires a row for every app page)`; the `web/islands/entry.js` row keeps `04` (one mount export `mountPairTradingRatio`).
- **R-P04-11 (registry, Phase 04 section and Dependencies):** in the Pair-view row replace `web/app/pair-trading/pair/page.tsx` with `web/app/pair-trading/pair/page.tsx`, `pair-view.css`; in the seed row add `, api/scripts/pair_trading_pair_timing.py (read-only endpoint timing and mockup cross-check on a store copy that keeps file times)`; delete the row `| api/data/pair_trading/activity_<source>.py, activity_store.py | ... |` (not built, owner 2026-11-29, Q-P04-1 = A); in the analytics row replace `per-venue activity` with `per-venue activity from Phase 02 bars and CoinGecko rows 2 and 3`; in the "by transfer" row remove `budget_shares.json (only a new host row or an owner-approved share change), ` and append `, bar_store.py (add-only read_usd_markets_many, CR-P04-3), co_movement.py (add-only leg_rows, CR-P04-4), the two one-view test cases (R-P04-9), web/e2e/pair-trading-screen.spec.ts lines 125-126 and 130 (R-P04-9), two web/e2e/route-inventory.ts rows (R-P04-10)`; Dependencies row 04, prerequisites cell: `none beyond CoinGecko rows 2 and 3 (approved 19-11-26); no venue activity source (owner 2026-11-29)`.
- **R-P04-12 (umbrella):** Current Execution State, add `Phase 04 RESEARCH and PLAN-SUPPLEMENT done 28-11-26, decisions applied 29-11-26 (worker P04Plan, Opus; plan edits uncommitted, carried to the Phase 04 branch); Needs PVL; contract edits R-P04-1 to R-P04-11 settled for the contract owner. Mockup real-data numbers reproduced on a pilot copy. B-i also affects the Pair view (its status panel loads /collection): concurrent cold run 10.1 s on a copy; fix stays in the B-h runbook.`; Owner Decisions table, rows `O-P04-ACTIVITY (Q-P04-1 = A, owner 2026-11-29): activity from own exchange bars and CoinGecko rows 2 and 3 only; no new data collectors, no new exchange limits; venue activity sources stay pending`, `O-P04-TABLE (Q-P04-2 = A, owner 2026-11-29): each exchange row shows own price and volume; directly underneath a separate "via CoinGecko" row with spread and ±2% depth (dated); futures rows with funding and open interest; nothing merged; an owner-approved change to the Pair mockup's table layout`, `CR-P04-3 / CR-P04-4 (Main as contract coordinator, 2026-11-29): add-only bar_store.read_usd_markets_many and co_movement.leg_rows by transfer`; in the "Later venue-host shares" row replace `Phase 04 only if a new host` with `Phase 04 none (owner 2026-11-29)`.

---

## Validate Contract

Needs PVL (20-11-26, supplemented 28-11-26, decisions applied 29-11-26): the co-movement context addition (CR-CM-1, Step B), the PLAN-SUPPLEMENT of 28-11-26 and the decisions of 29-11-26 came after drafting; vc-validate-agent validates the whole plan. The PVL must check at least:

1. The decisions Q-P04-1 = A, Q-P04-2 = A, Q-P04-3 = A and Q-P04-4 = C are applied everywhere (no venue collector, activity sources pending, separate "via CoinGecko" rows directly under each exchange row, Steps C2a and B1a add-only with parity tests), and R-P04-1 to R-P04-12 are in the REF, registry and umbrella before EXECUTE.
2. Every path and line in Blast Radius and Touchpoints is in the Phase 04 registry rows or a recorded grant (R-1, R-4, R-P04-9 to R-P04-11), including the perps-held `entry.js` and `route-inventory.ts` and the Screen spec line.
3. The inputs table and Research Findings F1-F24 against the code on the EXECUTE base (signatures, gap convention, `own_start` mapping, one-`prov` rule, private helpers, `perp-label-scope` inventory rule).
4. Golden values (A4, A5, B3, C6) by hand, including the fractions and the 30/70 case; boundaries (`wl` 0/1, `n` 0/`inf`, 575/576, 23/24 bars, 24 h and 48 h lines, 249/250-row pages).
5. Step M maps every mockup element to a step and an AC, the owner's table-layout change is applied, the depth label is ±2%, the events box is a placeholder without markers, and the mockup-only annotations are excluded.
6. CoinGecko rows: request parameters, allow-lists (REF 16.1 plus `exchange_id`), identity attachment by (`exchange_id` map, `symbol`), storage (`replace_newest` for row 2, `write` + `prune` for row 3), the 24 h stale line, DPAPI failure state, the job cadence and the R-4 append, the CG0 stop rule and budget arithmetic (2,459 + 186 within 8,150 of 9,500; 41 extra coin-pages per cycle).
7. Owner HARD STOPs (CG0, CG6, F4 and the collector restart) are stop points in the Execute-agent instructions; no worker calls CoinGecko or a venue host on its own.
8. Step P limits and the timing script's guards (store copy with file times, refusal on the real cache root), the cache keys (CoinGecko file names in the `/pair/activity` key; `wl` outside the `/pair/context` cache) and the B-i record.
9. The no-verdict lists (three models, three seeded requests, `/pair/context` in the co-movement lists), rendered-copy checks, `perp-label-scope` and `contrast` on both Pair rows, the Paper/Dusk tokens and leg colours.
10. The seed rule F20 (no earlier manifest fact changes) and `test_pair_seed.py`; `.pair-trading-manifest.json` never staged.
11. The Exit Gate: baseline numbers, the E2E set (baseline set plus `pair-trading-pair`), the forbidden list and the own-lines diffs (including add-only `bar_store.py` and `co_movement.py`).

(placeholder — vc-validate-agent writes this section before EXECUTE)
