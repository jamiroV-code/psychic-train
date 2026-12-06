---
name: plan:pair-trading-phase-02-collection
description: "Pair Trading - Phase 02: venue budget ledger, bar store and collector for six intervals, quote-to-USD conversion, collection diagnostics in the status panel"
date: 16-11-26
metadata:
  node_type: memory
  type: plan
  feature: pair-trading
  phase: phase-02
---

# Phase 02 - Venue Budget, Bar Collection and US-Dollar Conversion

**Program:** pair-trading
**Umbrella plan:** process/features/pair-trading/active/pair-trading_16-11-26/pair-trading-umbrella_PLAN_16-11-26.md
**Date**: 16-11-26
**Complexity**: COMPLEX (one phase of a 9-phase program)
**Status**: ✅ VERIFIED
**Phase status:** ✅ VERIFIED (21-11-26: EXECUTE done, H2/H3 recorded, review findings closed, EVL PASS at `1cab2dac` (API certified `bc1c6660`), phase report written; owner User Confirmation 2026-11-21 "works" on the PC; logon-task registration owner-deferred to post-merge, O-18)
**Report destination:** process/features/pair-trading/active/pair-trading_16-11-26/phase-02-collection_REPORT_16-11-26.md (flat in the program task folder)
**SPEC (frozen):** process/general-plans/active/pair-trading_16-11-26/pair-trading_SPEC_16-11-26.md
**Contracts:** pair-trading-contracts_REF_16-11-26.md (sections 6, 8.1-8.3, 8.6, 9, 10, 14). **Ownership:** phase-blast-radius-registry.md (Phase 02 rows)

**TL;DR:** After this phase your PC collects price bars for every eligible coin with a verified market, at 1m, 5m, 15m, 1h, 4h and 1d, inside a share of each exchange's request limit that you approved, and keeps real gaps as gaps. Every bar can be read in US dollars through a dated, sourced conversion bar, with no peg assumed; where the conversion bar is missing the value reads "conversion unavailable". The status panel gains a collection block showing what is covered, the gaps, the conversion coverage, the budget use and whether the collector is alive. No chart is built here. You settled the entry questions on 17-11-26: the collector runs as its own process (D-PT-2), bars are kept per option A (D-PT-4), the caller inventory and three shares (P-PT-INV), and Bitstamp for conversion after a fill probe (P-PT-FX). The first build step is identity probe v2 (Step 0.10), so more coins and the perp markets get checked identities before any bar is collected.

Quick links: [Purpose](#purpose) / [Research Findings](#research-findings-17-11-26) / [Owner decision request](#owner-decision-request-draft-17-11-26) / [Entry Gate](#entry-gate) / [Checklist](#implementation-checklist) / [Acceptance Criteria](#acceptance-criteria) / [Exit Gate](#exit-gate) / [Verification Evidence](#verification-evidence) / [Handoff](#resume-and-execution-handoff)

---

## Purpose

Phases 03, 04, 06 Stage 2 and 08 all read bars, and every comparative figure in the section must be in US dollars (REF 8.6). This phase delivers that supply as working behaviour: a venue budget ledger that keeps this program inside an owner-approved share of each exchange host (C-10), a separate bar store that never widens or rewrites the screener's files, adapters for approved bar sources and approved conversion sources, a collector whose core runs unchanged inside the API or as its own process, a hook so Phase 04 can add its activity jobs without editing the collector, and a `/collection` endpoint shown inside the section status panel. It owns no SPEC criterion outright; it is what makes AC-4 to AC-8, AC-13 and AC-18 provable, and it owns its sources' part of AC-20.

What this phase is not: no chart, no return, no ratio, no per-venue activity (Phase 04), no page or tab. The collection block lives in the status panel.

## Overview

Context loaded for this plan: the umbrella, the contracts REF, the registry, the Phase 01 plan and the frozen SPEC (outcomes 38-39, AC-4..AC-8, AC-18, AC-20, C-1, C-3, C-8..C-12). To load at RESEARCH: `process/context/all-context.md`, `architecture.md`, `operating-instructions.md`, `north-star.md`, `decisions.md`, `data-sources/all-data-sources.md`, `tests/all-tests.md`.

Existing code this phase copies patterns from and never edits (REF section 1; re-read at RESEARCH):

| Fact | Where |
|---|---|
| Atomic Parquet and JSON writes, UTC-pinned DuckDB connection, `CACHE_ROOT` | `api/data/cache.py :: _atomic_to_parquet`, `_atomic_write_json`, `_connect` |
| In-API worker shape (`start_from_env` / `stop_worker` in `lifespan`) | `api/main.py`, `spot_volume_refresh` |
| Standalone process with heartbeat file | `api/data/attention_collector.py`, `deploy/start-collector.ps1` |
| Existing venue callers the ledger cannot see | `api/data/ccxt_adapter.py` (Hyperliquid), `api/data/attention/spot_volume.py`, `exchange_volume.py` (Binance), the perp lane's hourly job |
| Binance returns HTTP 451 to GitHub runners | `api/data/attention/spot_volume.py` |
| Test isolation and worker-off defaults | `api/tests/conftest.py :: isolated_cache` |

### Owner decisions and prerequisites asked at entry (answered 17-11-26)

| ID | Question | Options | Owner answer 2026-11-17 |
|---|---|---|---|
| D-PT-2 | Where does the collector run? | A: inside the API (started in `lifespan`). B: its own process with a launcher and heartbeat. | **B**, a separate process with its own Windows logon task. Step F-B is built; F-A is not built and `api/main.py` is not edited. |
| D-PT-4 | How long are bars kept? | A: REF 8.2 table (1m 31 days, 15m 90 days, 1h 2 years, 1d all). B: north-star "about 200 bars". C: 1m 8 days, rest as A. | **A**. About 9.2 million rows, roughly 0.4-0.6 GB today. The decision-log entry is written by the Master Planner, not by this phase. |
| P-PT-INV | Confirm the caller inventory and approve a share per host | [Inventory](#p-pt-inv-caller-inventory-step-03) | "Only the deployed site API, the attention collector and the perps collector on this PC. No VPN or exit node." Shares approved: api.binance.com 1,200 of 6,000 weight/min; api.bybit.com 50 of 600 requests per 5 s; www.bitstamp.net 600 of 10,000 requests per 10 min. fapi.binance.com and api.hyperliquid.xyz are asked later, with the perp bar sources. |
| P-PT-FX | One conversion source for USDT and USDC | [Candidates](#p-pt-fx-conversion-source-step-05) | **Bitstamp** `usdtusd` and `usdcusd`, after a one-time probe that keeps no data and measures 1m trade coverage (Step D0). A quote under 90% uses Kraken; no peg. |
| D-PT-PERP | Rule that turns a perp market `verified` | [Proposal](#d-pt-perp-perp-identity-rule-proposal) | **Go ahead** with the rule, now REF 5 rules 9 and 10. Hyperliquid passes only as a second venue, through the new method `price-consistency`. The probe fix runs first (Step 0.10). |
| Source approvals | One per bar source and per conversion source | REF 6 workflow | Approved (collect, retain, display): `binance-spot`, `bybit-spot` and the conversion source (Bitstamp, or Kraken for a quote the probe sends there). `binance-usdm`, `bybit-linear` and `hyperliquid-perp` wait until probe v2 verifies perp markets and their shares are approved. |

### Bar-source order per coin (technical default, not an owner question; filled from evidence 17-11-26)

The rule is fixed here (REF 6). For each coin, among approved sources where the coin has a `verified` market, the primary series is the first by: (1) 1m history depth available by documented backfill, (2) presence of `trade_count` and `taker_buy_base` in the documented bar shape, (3) lowest request weight per bar, (4) a quote with an approved conversion source; tie-break (5): the USDT market before the USDC market of the same source (the USDT market is the one every Binance-spot coin has today; history depth is re-checked by the probe D5). Evidence is in [Source facts](#source-facts-step-02). Resulting order: **Binance spot, Binance USD-M, Bybit spot, Bybit linear, Hyperliquid perp.** Binance spot beats Binance USD-M only on step 3 (weight 2 per 1,000 bars against 4 per 998 bars at limit 499); Bybit loses step 2 (no trade count, no taker volume); Hyperliquid loses step 1 (only the newest 5,000 candles, so 1m reaches back about 3.5 days). Today only the two spot sources have verified markets, so the primary series is Binance spot for 35 coins and Bybit spot for 7 (HTX, KAS, KCS, LIT, MNT, PIEVERSE, VVV); 31 registry coins have no verified market and read `identity-unverified` or `no-market-data-source`. A coin's secondary sources are still collected as their own series when the share allows; series are never merged (REF 8.1).

### Execution strategy (vc-agent-strategy-compare, Simple Mode, recorded 16-11-26)

| Signal | Present | Evidence |
|---|---|---|
| S1 multi-package (3+) | No | `api/` and `web/`; `deploy/` scripts only under option B |
| S2 schema/API surface | Yes | new store schema, `/collection` |
| S3 3+ viable directions | Yes | collector placement A or B, derive at read or at write, source order |
| S4 phase program | Yes | 9 phases |
| S5 depth requested | No | |
| S6 high-risk class | Yes | external-source trust boundary, new runtime process, public API |
| S7 5+ files | Yes | about 40 new files, 4 files by transfer |

Score 5/7 (HIGH).

| Strategy | Agent count | Verdict |
|---|---|---|
| Sequential | 7 (one per loop step) | **Chosen.** The build is a strict chain (budget -> store -> conversion -> adapters -> collector -> endpoint -> web), every adapter depends on the ledger interface, and four owner stops sit between steps. |
| Parallel subagents | 1 + 3 (store, adapters, web) + 1 merge = 5 for EXECUTE | Rejected: adapters cannot be written before the real shapes are pinned and the store row is final; two writers would meet in `collector.py`. |
| Workflow | P7 x A1 x I1 = 7 | Rejected: no workflow runner in this harness; owner stops are not automatable. |
| Agent team | M3 x R1 = 3 | Right by score, but team tooling is unavailable here and this program allows no subagent without the owner. |

Recommended: sequential, one agent per loop step, Opus for every step (owner rule 17-11-26: no Fable); EVL by an independent tester. Cost guard not triggered. The owner confirms this before EXECUTE.

---

## Research Findings (17-11-26)

Inner loop steps 1-3 (RESEARCH, INNOVATE, PLAN-SUPPLEMENT), Opus, worktree `C:/Users/jamir/Documents/my_site-pair-trading` at `3e3ca46b`. Read only: documentation and terms pages over HTTP, this worktree's source, the perp plan in `C:/Users/jamir/Documents/my_site-perp-stance-s1` (read only). No data endpoint of any candidate was called. `vc-context-discovery` and `vc-plan-discovery` were run for feature `pair-trading`.

### Drift record (step 0.1)

| # | What | REF / plan said | Found 17-11-26 | Effect |
|---|---|---|---|---|
| R1 | Perp code in this checkout | REF 1: no perp source code here | `api/data/perp/{hl_snapshot,paths,textlog}.py`, `api/scripts/collect_perp.py`, `deploy/run-perp-collector.ps1` exist (perp S1, merged PR #251) | Inventory row; store root `<cache>/perp` via `perp.paths.perp_root()`, no overlap with `<cache>/pair_trading` |
| R2 | Hyperliquid perp quote | identity rows: all 52 `hyperliquid-perp` rows `quote: USDC` (probe hard-codes it) | Hyperliquid contract specifications: oracle price is denominated in USDT with USDC collateral; only PURR and HYPE perps are USDC-denominated | Conversion of a Hyperliquid bar must use USDT/USD, not USDC/USD. Phase 01 data; sent to Main |
| R3 | Registry size | 74 eligible on the PC (G7) | `identity.json` has 73 coin entries (worktree snapshot 2026-11-16), no `alt_ids`; at least one PC-eligible coin has no entry | That coin reads `no-market-data-source`; coverage counts use the registry lookup, not a fixed 74 |
| R4 | Verified markets | (none stated) | 42 of 73 coins have a verified market (Binance spot 35 coins / 68 markets, Bybit spot 40 coins / 54 markets); 31 have none, including BNB, XRP, AVAX, whose venue spot rows are `unverified` with no flag [INFERENCE: the CoinGecko coin detail lists only part of the tickers] | Phase 02 can collect for 42 coins today. Phase 01 data; sent to Main |
| R5 | USD-quoted rows | REF 8.6: quote `USD` gives factor exactly 1 | 6 `unverified` rows with quote `USD` (Binance spot BTCUSD, ETHUSD, BNBUSD, SOLUSD; Bybit spot BTCUSD, ETHUSD) | Before any `USD` row is verified, the review must confirm the quote asset is the US dollar, not a dollar-named token |
| R6 | ccxt Hyperliquid cost | REF 9: `candleSnapshot` weight 20 + per 60 items | ccxt 4.5.78 `hyperliquid.py` gives `candleSnapshot` cost 4 against `rateLimit` 50 ms; documented weight is 20 | The screener's own throttle under-counts its Hyperliquid weight by about 5x [INFERENCE on the real peak]; forbidden file, observation only |
| R7 | EXISTING symbols (REF 4, 6) | `BarInterval`, `Sourced`, `Provenance`, `sources.permits` | `common.py:38 BarInterval = Literal["1m","5m","15m","1h","4h","1d"]`; `Provenance` has `quote`, `fx_source_id`, `fx_observed_at`; `sources.permits(source_id, action, rows=None)`, `gated_client(...)`, `record_status(...)`, `status_rows(...)`; `identity.to_coin_units(price, market)` | As REF; no drift |
| R8 | `sources.json` | REF 6 candidate list | Bar rows `binance-usdm`, `binance-spot`, `bybit-linear`, `bybit-spot`, `hyperliquid-perp` are `pending` with `docs_url: null`; no conversion candidate row exists | Phase 02 fills its bar rows and adds one row for the approved conversion source (REF 3 allows a row for a newly validated source) |
| R9 | Worker defaults | REF 9 lists callers | `refresh_worker` and `spot_volume_refresh` start in every API process unless `SCREENER_REFRESH_WORKER=0` / `SPOT_VOLUME_REFRESH=0` | Every API started from any worktree is a caller (unknown U1) |
| R10 | Backfill versus "restart leaves a gap" | Step E5 test: a restart leaves a real gap and does not fill it; REF 8.2: "grown forward where no backfill exists" | Binance spot and USD-M document `startTime` paging from listing; Bybit pages by `start`; Hyperliquid serves only the newest 5,000 candles | Decision I-3 below: a collector-downtime span is fetched again from the same source when that source still serves it; it stays a gap only where the source no longer serves it |

Test context: Phase 01 baseline on `149a6c91` was pytest 3905 passed / 6 skipped / 5 deselected, vitest 67 files / 642 tests, E2E baseline failures `narrative.spec.ts:267`, `narrative.spec.ts:376`, `screener.spec.ts:59`; after Phase 01 pytest 4022 passed. Phase 02's own baseline is taken on its EXECUTE base commit (Entry Gate); no suite was run in this research.

### Source facts (step 0.2)

Documentation read 17-11-26. "Depth" means what the documentation promises; measured depth comes from the probe D5 after approval.

| Source (host) | Documented limit | Bar endpoint, max per call, weight | Intervals | Documented 1m depth | Fields | Native quote |
|---|---|---|---|---|---|---|
| Binance spot (`api.binance.com`) | 6,000 REQUEST_WEIGHT per minute per IP (exchangeInfo example); 418 ban after ignored 429s, 2 min to 3 days; `X-MBX-USED-WEIGHT-1M` header [1] | `GET /api/v3/klines`, 1,000 bars, weight 2 | 1s, 1m, 3m, 5m, 15m, 30m, 1h, 2h, 4h, 6h, 8h, 12h, 1d, 3d, 1w, 1M | `startTime` paging, any time [1] | trade count, taker buy base and quote volume, quote volume | USDT, USDC per market |
| Binance USD-M (`fapi.binance.com`) | 2,400 REQUEST_WEIGHT per minute per IP (exchangeInfo example), same header and ban rules [2] | `GET /fapi/v1/klines`, max 1,500; weight 1 (<100), 2 (100-499), 5 (500-1000), 10 (>1000) | as spot | `startTime` paging [2] | as spot (12-field tuple) | USDT, USDC per contract |
| Bybit spot and linear (`api.bybit.com`) | 600 requests per 5 s per IP; "403 access too frequent" means stop all sessions for at least 10 min [3] | `GET /v5/market/kline`, 1,000 bars (default 200), one request | 1, 3, 5, 15, 30, 60, 120, 240, 360, 720, D, W, M [4] | `start`/`end` paging; depth not stated [4] | volume (base) and turnover (quote) only; no trade count, no taker volume | USDT, USDC per symbol |
| Hyperliquid perps (`api.hyperliquid.xyz`) | 1,200 weight per minute per IP; most `info` requests weight 20; `candleSnapshot` adds weight per 60 items returned [5] | `info` `candleSnapshot`, 500 per time-range response, "only the most recent 5000 candles are available" [6] | 1m ... 1M incl. 1m, 5m, 15m, 1h, 4h, 1d [6] | 5,000 candles: 1m about 3.5 days, 15m 52 days, 1h 208 days [6] | o, h, l, c, v (base), n (trade count); no quote volume, no taker volume [6] | Oracle in USDT, collateral USDC; PURR and HYPE in USDC [7] |

No used-weight header is documented by Hyperliquid or Bybit for the IP limit (Bybit's `X-Bapi-Limit-Status` is per UID and endpoint [3]), so only Binance lets `budget.report()` learn the IP-wide figure.

### P-PT-INV caller inventory (step 0.3)

Kept in this plan rather than a separate REF file (this batch may edit only this plan). Weights are per the documentation above; cadences are from source. "PC" = the owner's PC (one public IP, shared by every device behind the same router).

| # | Caller (file) | Process / machine | Host | Cadence | Weight per call | Peak per minute (estimate) |
|---|---|---|---|---|---|---|
| C1 | Screener refresh worker (`api/data/refresh_worker.py` -> `ccxt_adapter.fetch_ohlcv`) | every API process, PC | api.hyperliquid.xyz | tick every 900 s; refetches every (coin, 15m/1h/4h/1d) pair whose cache is older than `FORMING_TTL` (180-900 s), so in practice all of them; coins = watchlist (16 on the PC) + BTC, HYPE; pair-screener universe (18) adds 1d | `candleSnapshot` 200 bars: 20 + 3 = 23; 1d 500 bars: 20 + 8 = 28 | about 18 x (3 x 23 + 28) = 1,750 per tick, up to about 2,250 with the extra 1d pairs. Calls are serialised on one lock with ccxt pacing of 200 ms per call (R6), so a tick may land most of its weight inside one minute [INFERENCE] |
| C2 | Request-time chart fetches (`ccxt_adapter.fetch_ohlcv`, fallback `gate`, `mexc`, `kucoin`, pinned `bitfinex`, `bigone`) | every API process, PC | api.hyperliquid.xyz (+ other venues) | only when a page asks for a pair whose cache is not fresh | 23-28 | unknown; bounded by page use |
| C3 | Equities fallback (`equities_refresh` -> `equities_fallback`) | every API process with an LSE key, PC | api.hyperliquid.xyz | daily (86,400 s), only tickers LSE cannot serve | 20 + per 60 bars | small |
| C4 | Symbol index (`symbol_index.py`) | every API process, PC | api.hyperliquid.xyz (ccxt `load_markets`), api.coingecko.com `/coins/list`, gate, mexc, kucoin | once per 24 h, background thread | a few `info` calls at 20; CoinGecko 1 call | small |
| C5 | Spot volume worker (`spot_volume_refresh` -> `attention/spot_volume.py`) | every API process, PC | api.binance.com, api.exchange.coinbase.com, api.kraken.com, DefiLlama | daily 00:40 UTC, retry after 1 h on failure; one request per eligible coin (74) per venue, paced 0.1 s / 0.2 s / 1.2 s | Binance klines limit 120: weight 2 | Binance about 148 in one minute; Coinbase about 74; Kraken about 50 per minute for about 90 s |
| C6 | Perp S1 snapshot (`collect_perp.py --job hl-snapshot`) | Task Scheduler, PC (observed running 15-16 Nov) | api.hyperliquid.xyz | hourly at :55, up to 3 retries inside 180 s | `metaAndAssetCtxs` 20 | 20-80 |
| C7 | Perp S2 jobs (perp plan RFC-002; not authorized to run yet) | Task Scheduler, PC | fapi.binance.com (`fundingRate`, own 500 per 5 min limit), api.bybit.com (funding, open interest), api.hyperliquid.xyz (`fundingHistory`, 20 + per 20 items), data.binance.vision | daily 13:00 UTC; one long backfill run | small daily; backfill about 66 Hyperliquid windows per coin, serial | daily small; backfill run up to about 1,200 on Hyperliquid if unpaced [INFERENCE] |
| C8 | Phase 01 identity probe (`pair_trading_identity_probe.py`) | owner-run, PC | api.binance.com, fapi.binance.com, api.bybit.com, api.hyperliquid.xyz, api.coingecko.com | one-off, by hand | exchangeInfo 20 (spot) / 1 (USD-M); Bybit 1 request per page; `meta` 20; CoinGecko 1 per coin every 15 s | small |
| C9 | Attention refresh (`attention-refresh.yml` -> `refresh_attention.py`) | GitHub runner (other IP) | api.coingecko.com, api.binance.com via `ccxt.binance` (gets HTTP 451), api.hyperliquid.xyz (`fetch_tickers`) | daily 07:23 UTC | - | not on the PC's IP |
| C10 | Narrative snapshot (`narrative-snapshot.yml`) | GitHub runner | api.coingecko.com trending, api.hyperliquid.xyz | daily 12:47 UTC | - | not on the PC's IP |
| C11 | Pairs refresh (`pairs-refresh-snapshot.yml` -> `refresh_cache`, `compute_pairs`) | GitHub runner | api.hyperliquid.xyz (and fallbacks) | daily 11:17 UTC | - | not on the PC's IP |
| C12 | CoinGecko attention jobs (`coingecko_attention.py`), trending (`coingecko_adapter.py`) | GitHub runner (C9, C10); request-time trending on the PC [INFERENCE] | api.coingecko.com | daily; trending staleness 6 h | keyless, per-IP limit not stated (Demo key 100 calls/min) [8] | Phase 02 makes no CoinGecko call |
| C13 | Phase 02 collector (this plan) | PC (placement D-PT-2) | api.binance.com, api.bybit.com, conversion host; fapi.binance.com and api.hyperliquid.xyz only after D-PT-PERP | see the weight plan | see the weight plan | see the weight plan |

Unknowns (questions for the owner):

- U1 How many API processes run on the PC besides the deployed one (dev servers or previews from other worktrees)? Each one starts C1, C3, C4 and C5 by default (R9).
- U2 What does the `mysite-feeder` checkout run, where, and does it call any of these hosts?
- U3 Is the future EU home server running anything yet? If it shares the PC's public IP, its callers join this list.
- U4 Any other device or program behind the same router calling these hosts (another PC, a trading tool, a phone app using the API)? Limits are per public IP.
- U5 Does the PC use a VPN or a Tailscale exit node for outbound traffic? Then the public IP and its other users change.
- U6 When will the perp S2 daily job and its backfill run (C7)?

Owner answer 2026-11-17 (U1-U6): "Only the deployed site API, the attention collector and the perps collector on this PC. No VPN or exit node."
- U1: one API process (the deployed one) runs C1-C5.
- U2, U3, U4: `mysite-feeder`, a home server and other devices are not calling these hosts from this IP.
- U5: no VPN or exit node.
- U6: perp S2 (C7) is not running; when it is authorized, it falls in the headroom outside the shares.
- The attention collector calls only X and Reddit (`api/data/attention_collector.py` -> `attention_pc_refresh`, read 17-11-26), so it adds no exchange-host row.
- The perps collector is C6.

Proposed shares (one row per host in `budget_shares.json`; a host with no row is refused):

| Host | Documented limit (unit, window) | Others' known PC peak | Proposed share | Share / limit | Headroom left for unknowns |
|---|---|---|---|---|---|
| api.binance.com | 6,000 weight / 60 s | about 148 (C5 at 00:40 UTC) + 20 one-off (C8) | 1,200 weight / 60 s | 20% | 4,800 (about 32x the known peak) |
| api.bybit.com | 600 requests / 5 s | a few (C7, C8) | 50 requests / 5 s | 8.3% | 550 per 5 s |
| www.bitstamp.net (conversion, if chosen) | 10,000 requests / 600 s (and 400 per second) [9] | none in this repo | 600 requests / 600 s | 6% | 9,400 |
| fapi.binance.com (after D-PT-PERP) | 2,400 weight / 60 s | about 1 (C8); C7 funding uses its own 500 per 5 min limit | 480 weight / 60 s | 20% | 1,920 |
| api.hyperliquid.xyz (after D-PT-PERP) | 1,200 weight / 60 s | C1 about 1,750-2,250 per 900 s, possibly inside one minute; C6 20-80 per hour | 240 weight / 60 s | 20% | the screener alone may use the rest; see note |

Approved 17-11-26: the first three rows as proposed (Binance spot 1,200, Bybit 50, Bitstamp 600). The fapi.binance.com and api.hyperliquid.xyz rows stay proposals until the perp bar sources are asked. api.kraken.com has no row; one is asked only if Step D0 sends a quote to Kraken.

Note on Hyperliquid: the existing screener tick (C1) may by itself approach the documented limit in one minute and is not under the ledger. A 20% share keeps this program's own use small, but it cannot prevent a 429 caused by C1. The collector treats a 429 as a halt for that host (Step A2) and records the gap. This is a reason to start Hyperliquid collection only after D-PT-PERP and after the H3 probe has shown the real 429 rate.

### Weight plan (step 0.4)

Sweep cadence per fetched interval: 1m every 5 min (Hyperliquid: every 10 min), 15m every 15 min, 1h every 60 min, 1d once a day at 00:05 UTC. Requests per series per hour: 12 + 4 + 1 + 1/24 = 17.04 (Hyperliquid 11.04). Backfill is lowest priority and is held to half the share so sweeps are never starved. Retention for the backfill sums: D-PT-4 option A (1m 31 days = 44,640 bars, 15m 90 days = 8,640, 1h 2 years = 17,520, 1d up to about 3,400).

| Host | Series today | Steady average | Worst minute (all intervals due at 00:05 UTC) | Fits share? | One-time backfill |
|---|---|---|---|---|---|
| api.binance.com | 68 (35 primary USDT + 33 USDC) | 68 x 17.04 x 2 = 2,318 weight/h = 38.6/min | 68 x 4 x 2 = 544 | yes (1,200) | 45 + 9 + 18 + 4 = 76 requests x 2 = 152 weight per series; 68 x 152 = 10,336 weight; at 600/min about 17 min |
| api.bybit.com | 54 (7 primary + 47 secondary) | 54 x 17.04 = 920 requests/h = 1.3 per 5 s | 216 requests, spread by the ledger over about 22 s at 50 per 5 s | yes | 76 x 54 = 4,104 requests; at 25 per 5 s about 14 min |
| www.bitstamp.net | 2 (`usdtusd`, `usdcusd`) | 34 requests/h | 8 | yes (600 / 10 min) | 45 + 9 + 18 + 3 = 75 per pair = 150 requests, inside one 10-minute window |
| fapi.binance.com (after D-PT-PERP) | up to 38 | weight 1 per sweep call (<100 bars): 38 x 17.04 = 648/h = 10.8/min | 152 | yes (480) | at limit 499 (weight 2): 90 + 18 + 36 + 7 = 151 calls = 302 weight per series; 38 x 302 = 11,476; at 240/min about 48 min |
| api.hyperliquid.xyz (after D-PT-PERP) | up to 36 | 11.04 x 20 = 221 weight/h per series; 36 -> 7,950/h = 132.5/min | 144 calls x 20 = 2,880, paced by the ledger over about 12 min | average yes (240); peak only by pacing | the 5,000-candle cap bounds it: about 600 weight per series; 36 x 600 = 21,600; at 100/min about 3.6 h |

The collector test (Step E5) simulates a full day of these sweeps plus backfill against these shares with a fake clock.

### P-PT-FX conversion source (step 0.5)

Needed quotes: USDT and USDC (every verified market today is USDT or USDC; Hyperliquid perps are USDT-denominated, R2). Candidates, documentation read 17-11-26:

| Candidate | Pairs | 1m, 15m, 1h, 1d (5m, 4h) | Per call | Documented depth | Limit | Terms read | Notes |
|---|---|---|---|---|---|---|---|
| **Bitstamp** `GET /api/v2/ohlc/{market}/` (www.bitstamp.net) [9] | `usdtusd`, `usdcusd` (market pages exist [10]) | all, plus 5m and 4h natively (`step` 60, 300, 900, 3600, 14400, 86400) | 1,000 | `start`/`end` paging; first bar not stated; `exclude_current_candle` drops the open bar | 400 per s; 10,000 per 10 min | API page "Commercial Use of Bitstamp's Exchange Data": redistribution allowed; commercial use needs a data licence. Personal local use only here | Liquidity of the two pairs unknown; a third-party listing showed "No trades" for USDC/USD [10]. Minutes with no trade must read `conversion-unavailable`, not a carried price |
| Kraken `GET /0/public/OHLC` (api.kraken.com, EXISTING caller C5) [11] | `USDTUSD`, `USDCUSD` | all (1, 5, 15, 60, 240, 1440) | 720 | reference page: "up to 720 most recent entries, older data cannot be retrieved regardless of `since`" (1m = 12 h, 15m = 7.5 days, 1h = 30 days, 1d = about 2 years); the historical-data guide describes paging with `since` [12]: conflicting, to be measured | public per-IP limit not stated in the rate-limit page read (the per-key counter does not apply); this repo paces 1.2 s | Global terms not read | Each bar carries `count` (trades): a bar with count 0 is treated as missing. Last entry is the open bar: dropped |
| Coinbase Exchange `GET /products/{id}/candles` (api.exchange.coinbase.com, EXISTING caller C5) [13] | `USDT-USD` only | 60, 300, 900, 3600, 21600, 86400 (no 4h; 4h derived from 1h anyway) | 300 | `start`/`end` paging; "historical rate data may be incomplete; no data is published for intervals where there are no ticks" | 10 per s per IP, bursts 15 [14] | not read | No USDC market on this list [INFERENCE: Coinbase treats USDC as dollars 1:1, which would be a peg]. USDT only |
| Binance spot `USDCUSDT` (api.binance.com) | USDC/USDT cross | all | 1,000 | from listing | as Binance spot | - | Not a US-dollar market. Usable only multiplied by a USDT/USD bar from another source; REF 8.6 has no rule for a chained series. Rejected |
| CoinGecko USDT and USDC prices | aggregate price, not a market | 5-minute or hourly points, not same-interval bars | - | - | keyless per IP, shared with C9, C12 | - | Not a bar series. Rejected |

Recommendation: **Bitstamp, both quotes, one host**, because it is the only candidate that has a real US-dollar market for both quotes, offers every needed interval, documents history paging and its request limits, and states its data terms. Condition before approval of `collect` and `retain`: the owner approves a probe-only call (no retention) to measure, for each pair, the first available bar per interval and the share of 1m bars over the last 7 days with volume above zero. If either pair has a 1m share below 90% (proposed threshold), that quote switches to Kraken (forward collection; history beyond the 720-bar window stays `conversion-unavailable`). No peg is assumed in any case. Owner decision 17-11-26: as recommended; the probe is Step D0.

### D-PT-PERP perp identity rule (proposal)

Venue fields that exist (documentation read 17-11-26):

- Binance USD-M `exchangeInfo`: `contractType`, `status`, `baseAsset` (for example `1000SHIB`), `quoteAsset`, `marginAsset`, `underlyingType` (`COIN`), `underlyingSubType`, `onboardDate`. No contract-size or multiplier field for USD-M contracts [2]. `GET /fapi/v1/constituents?symbol=` (weight 2) lists the index constituents: `exchange`, `symbol`, `price`, `weight` [2].
- Bybit `instruments-info` (linear): `contractType`, `status`, `baseCoin` (for example `SHIB1000`), `quoteCoin`, `settleCoin`, `launchTime`, `isPreListing`, `displayName`, `fullName` (the underlying's full name) [15]. No contract size. `GET /v5/market/index-price-components?indexName=` lists `exchange`, `spotPair`, `multiplier`, `price`, `equivalentPrice`, `weight` [16].
- Hyperliquid `meta`: `name`, `szDecimals`, `maxLeverage`, `isDelisted`. No base-asset mapping and no multiplier field; the contract is "1 unit of underlying spot asset" on an oracle that is the weighted median of Binance, OKX, Bybit, Kraken, KuCoin, Gate, MEXC and Hyperliquid spot mids [7][17].

Proposed rule (method `venue-field`): a perp market P on venue V becomes `verified` for coin C only when all hold:

1. P is listed active as a perpetual on V (Binance `contractType == PERPETUAL`, `status == TRADING`, `underlyingType == COIN`; Bybit `contractType == LinearPerpetual`, `status == Trading`, `isPreListing == false`).
2. V's own index field names a spot market already `verified` for C: Binance `constituents` has an entry whose (`exchange`, `symbol`) is a verified Binance-spot or Bybit-spot row of C; Bybit `index-price-components` has an entry whose (`exchange`, `spotPair`) is such a row.
3. The multiplier comes from a venue field: Bybit `components[].multiplier`. Binance has none, so the multiplier is the power of ten m with `|indexPrice / (m * linked spot price) - 1| <= 0.5%`, both read from the venue in the same minute (`premiumIndex` weight 1, the linked spot ticker); the symbol spelling is used only to raise a flag when it disagrees.
4. Any disagreement (two different coins named, multiplier not a power of ten within 0.5%, constituent list empty) leaves P `unverified` with the reason as a flag.

Hyperliquid (method `price-consistency`, not in the REF 5 list today): `name` equals C's symbol or `k` + symbol, its `oraclePx` is within 1% of m x the verified spot price in the same minute (m a power of ten), and C's Binance or Bybit perp is already verified by the rule above. Otherwise it stays `unverified` (or the owner checks it by hand, method `owner-check`).

Coverage, upper bounds from today's `identity.json` (the probe gives the real count): of 61 coins with a perp row, 39 can pass, because the rule needs a verified spot row and 22 have none (ATOM, AVAX, BNB, BTW, CAKE, CC, CRO, GRAM, HBAR, INJ, JUP, M, OKB, ONDO, POL, QNT, RENDER, STX, WLD, XDC, XMR, XRP). Per venue: Binance USD-M up to 38 coins (34 with a verified Binance-spot row on the same venue), Bybit linear up to 38 (36 same-venue), Hyperliquid up to 36. The thousand-unit markets SHIB and PEPE (all three venues) are covered by Bybit's `multiplier` field and by the price check elsewhere. Probe cost: about 57 `constituents` calls x 2 = 114 weight on fapi.binance.com and about 60 Bybit calls, once.

Prerequisites, settled 17-11-26: the owner said "go ahead". The contract owner wrote the rule into REF 5 rules 9 and 10 (CR-PT-02-3, including the new method `price-consistency`) and the Hyperliquid quote and probe v2 into rules 11 and 12 (CR-PT-02-4). The registry transfers to this phase the probe, its test and probe fixtures, the `coins` block of `identity.json`, and the one-value `Evidence.method` change. All of it is built in Step 0.10. Until 0.10f is approved, every perp stays `unverified` and the perp bar sources stay unapproved.

### D-PT-2 and D-PT-4 restated with numbers

D-PT-2, collector placement:

| Option | What it costs | What it risks |
|---|---|---|
| A in-API | no new scheduled task | Collector work (about 1,160 Binance and 920 Bybit requests an hour plus backfill) runs in the API's threads; with decision I-3, a restart leaves a hole only where the source no longer serves it (Hyperliquid 1m after about 3.5 days; Kraken 1m after 12 h if Kraken is used), but every API process started with the flag on would try to start a collector (the single-instance lock refuses the second) |
| B separate process (recommended) | one more scheduled task the owner registers | survives API restarts and deploys; one place for the lock and heartbeat; same pattern as the attention collector |

D-PT-4, retention, storage for today's 124 series (122 verified spot markets + 2 conversion pairs) at 40-60 bytes per stored row [INFERENCE: 13 columns in compressed Parquet; measured at H3]:

| Option | Rows per series | Total rows | Disk | What it allows |
|---|---|---|---|---|
| A REF 8.2 (recommended) | 44,640 + 8,640 + 17,520 + up to 3,400 = about 74,200 | about 9.2 million | about 0.37-0.55 GB (about 0.7-1.05 GB once up to 112 perp series are added) | every anchor (day, week, month) at every interval; 2 years of 1h and 4h |
| B about 200 bars | 800 (200 per fetched interval) | about 99,000 | about 5 MB | 1m reaches back 3 h 20 min and 1h about 8 days: the day anchor at 1m and the month anchor at 1h are not possible |
| C 1m 8 days, rest as A | about 41,000 | about 5.1 million | about 0.2-0.3 GB | week anchor at 1m, not month |

5m and 4h are not stored (derived at read), so they add nothing. Write load (decision I-2): with 1m files per UTC day, a 5-minute sweep rewrites on average half a day file (about 36 KB) per series, about 4.5 MB per sweep for 124 series, about 1.3 GB written per day [INFERENCE].

### Other Step 0 items

- 0.6: derive at read (5m from stored 1m, 4h from stored 1h; no second copy). Layout in decision I-2.
- 0.7: the perp lane writes only under `perp_root()` (`SCREENER_PERP_ROOT` or `<cache>/perp`); nothing in this plan reads, writes or locks it, and the section works with the perp lane absent. Shared IP only: C6 and C7 are inventory rows.
- 0.8: planned names (REF 8.1 row fields, `HostBudget` fields, collector states `running`, `not-running`, `not-started`, placements `in-api`, `process`, state `conversion-unavailable`) contain none of `no_verdict.FIELD_WORDS` / `VALUE_WORDS` or the `TOKENS` of `test_no_verdict_symbols.py`. Copy rule for EXECUTE: say "taker buy volume", never "buying".

### Decision Summary (INNOVATE, 17-11-26)

| # | Decision | Chosen | Rejected and why |
|---|---|---|---|
| I-1 | 5m and 4h | derive at read from 1m and 1h | derive at write: a second copy to keep consistent; native 5m/4h fetch: more weight and a second series per interval |
| I-2 | On-disk layout | `cache/pair_trading/bars/<coin_or_reference_id>/<source_id>/<market>/<interval>/` with one Parquet file per UTC day for 1m (at most 1,440 rows), per month for 15m (at most 2,976), per year for 1h (at most 8,784) and one file for 1d; atomic temp + `os.replace` per file | one file per series: each 5-minute sweep would rewrite up to 2.2 MB per series (about 270 MB per sweep) |
| I-3 | Collector downtime | the backfill job fetches missing completed bars inside the retention window from the same source, when that source still serves them; spans it no longer serves stay gaps with their real start and end | "every restart is a permanent hole": throws away bars the source documents; filling from another source: forbidden (REF 8.1) |
| I-4 | Bar-source order | Binance spot, Binance USD-M, Bybit spot, Bybit linear, Hyperliquid perp (evidence above) | the provisional order with Binance USD-M first: loses on weight per bar, and no perp market is verified today |
| I-5 | Sources to approve first | `binance-spot`, `bybit-spot`, the conversion source | perp bar sources now: no verified market, they would collect nothing |
| I-6 | Conversion | one source for both quotes (Bitstamp), conditional on the 1m fill check | Coinbase (USDT only), Binance `USDCUSDT` (a cross, no rule), CoinGecko (not bars) |
| I-7 | Hyperliquid bar quote | per contract specifications: USDT for all perps except PURR and HYPE (USDC) | the probe's fixed `USDC`: contradicts the venue's documentation (R2) |
| O-1 | D-PT-2 (owner 17-11-26) | B: separate process with its own Windows logon task; Step F-B is built | A in-API: not chosen; F-A is recorded as not built |
| O-2 | D-PT-4 (owner 17-11-26) | A: 1m 31 days, 15m 90 days, 1h 2 years, 1d all; 5m and 4h derived | B (about 200 bars): no day anchor at 1m, no month anchor at 1h. C (1m 8 days): no month anchor at 1m |
| O-3 | P-PT-INV (owner 17-11-26) | Inventory confirmed by the U1-U6 answer; shares: api.binance.com 1,200 / 60 s, api.bybit.com 50 / 5 s, www.bitstamp.net 600 / 600 s | larger shares: less headroom for callers the ledger cannot see |
| O-4 | P-PT-FX (owner 17-11-26) | Bitstamp `usdtusd` and `usdcusd` after the Step D0 fill probe; a quote under 90% uses Kraken; no peg | Coinbase, Binance `USDCUSDT`, CoinGecko (I-6) |
| O-5 | Source approvals (owner 17-11-26) | `binance-spot`, `bybit-spot`, the conversion source: collect, retain, display | perp bar sources now: no verified perp market yet |
| O-6 | D-PT-PERP (owner 17-11-26) | Go ahead: REF 5 rule 9 (index constituents, venue multiplier) and rule 10 (Hyperliquid by `price-consistency`, second venue only) | keep perps unverified |
| O-7 | Probe fix (owner 17-11-26) | Identity probe v2 before any other build (Step 0.10). It uses per-exchange CoinGecko tickers, the Hyperliquid quote per its contract specifications, and the eligible list as the coin set; perp rules are applied, the probe is re-run, and the owner approves only the differences | collecting with today's registry: 31 coins would have no market and every Hyperliquid row would carry the wrong quote |
| O-8 | Caller answer (owner 17-11-26) | "Only the deployed site API, the attention collector and the perps collector on this PC. No VPN or exit node." | - |
| O-9 | Kraken fallback share | Asked only if Step D0 sends a quote to Kraken. HARD STOP before the first Kraken call | pre-approving a share for a host that may never be called |
| O-10 | CoinGecko Demo key (owner 2026-11-19, relayed by Main) | Free Demo-plan key in env `PAIR_TRADING_COINGECKO_DEMO_KEY` (10,000 calls/month, 100/min). Uses: (1) Phase 06 daily supply snapshot; (2) identity probe sends it only as header `x-cg-demo-api-key` (never query string, logs or reports), pause 1.5 s with the key, keyless 15 s; (3) weekly probe re-run in proposal-only mode as a job in `collector_jobs.py` (no new scheduled task; never edits `identity.json`); (4) `budget_shares.json` row for `api.coingecko.com` with two windows, 50 per 60 s and 8,000 per UTC calendar month, the ledger refusing with state `monthly-budget-reached` until the 1st, so the ledger supports a list of `{limit, window}` per host (tests: month rollover, both windows, refusal state). Contract owner mirrors REF 9, 12.1, 14 and the registry. | keyless only: about 40 minutes per probe run |
| O-11 | CoinGecko monthly cap (owner 2026-11-19, relayed by Main; supersedes the 8,000 in O-10) | `api.coingecko.com` row: 9,500 per UTC calendar month; per-minute share stays 50 per 60 s. The wider CoinGecko data plan the owner approved the same day (hourly market snapshot, liquidity depth, derivatives, coin details, history, global, categories, treasuries) is not Phase 02 scope: the contract owner assigns those jobs to later phases, which add their own `collector_jobs.py` lines and use this ledger | 8,000 per month (O-10) |
| O-12 | Kraken share (owner 2026-11-20, relayed by Main, at HARD STOP S3) | `api.kraken.com` 10 requests per 60 s in `budget_shares.json` (Kraken publishes no exact per-IP figure; its support page says 1 per second or less stays within the limits; existing caller C5 daily 00:40 UTC paced 1.2 s); `kraken-spot` approved (collect, retain, display; `retain_raw` false). Both USDT and USDC convert through Kraken `USDTUSD` / `USDCUSD` (D0 report `2026-11-20/055013`: 37.74% / 15.64% on Bitstamp) | Bitstamp for either quote |
| O-13 | Conversion backfill from Kraken public Trades (owner 2026-11-20) | One-time, background, resumable, idempotent, through the same 10 per 60 s share: complete 1m (and 15m, 1h) `usdt-usd` and `usdc-usd` bars for the retention window (1m 31 d, 15m 90 d, 1h 2 y; 1d from OHLC). Measure the request count first and STOP before running if the estimate exceeds 15,000 requests. Bars from trades follow the store rules (complete bars only; a minute without a trade is a gap); spans labelled `kraken-spot trades` | - |
| O-14 | References review C5/C5a (owner 2026-11-20, relayed by Main) | All reference rows approved as written: `usdt-usd` = Kraken `USDTUSD`, `usdc-usd` = Kraken `USDCUSD`, `btc-reference` = the nine reviewed BTC markets; made `verified`, review flag removed | - |
| O-15 | Backfill scope (owner 2026-11-20) | Kraken trades backfill for the last 90 days only (about 4,616 requests, about 7.7 h at 10 per 60 s), background, resumable, through the ledger. Older 1h conversion relies on Kraken OHLC (720 bars); beyond that reads "conversion unavailable". No 2-year run | full 2-year run (37,571 requests) |
| O-16 | Trade-built conversion bars (owner 2026-11-20) | Confirmed: 15m and 1h conversion bars are built from all trades in their slot (no every-minute requirement for trade-built bars); 5m/4h read-time derivation keeps the full-coverage rule. Co-movement uses log returns (Phases 03/04; no Phase 02 action) | - |
| O-17 | H2/H3 runner (owner 2026-11-20, relayed by Main) | The executor runs H2 and H3 on this PC by hand from this worktree with `SCREENER_CACHE_ROOT=C:/Users/jamir/Documents/my_site-pair-trading-cache` (the pilot cache root of the Kraken backfill), never the owner checkout or its cache; H3 only after the backfill finished; collector as a named background process for at least one hour, then stopped cleanly with its exit code recorded. Main's finding recorded: `start-pair-collector.ps1` does `Set-Location $config.RepoRoot` (the deployed checkout, without Phase 02 code), so registration before the merge would crash-loop; only `-DryRun` of both scripts may run | owner runs H2/H3 |
| O-18 | F-B registration (owner 2026-11-20) | Logon task registration deferred until Phase 02 is merged into the code the deployed checkout runs; the owner registers then. F-B reads "scripts built + dry-run; registration owner-deferred to post-merge (O-18)"; not a blocker for H4/EVL | register now |
| O-19 | Probe verification shares (owner 2026-11-21, relayed by Main; review finding L4) | `budget_shares.json` rows `fapi.binance.com` 240 weight / 60 s (documented 2,400) and `api.hyperliquid.xyz` 120 weight / 60 s (documented 1,200), for the identity probe's verification calls only; no collect or retain change. Every probe host (`api.coingecko.com`, `api.binance.com`, `fapi.binance.com`, `api.bybit.com`, `api.hyperliquid.xyz`) now goes through the ledger with its documented weight. REF 9/15 and umbrella updated by Main (`8ff82a63`) | probe venue calls outside the ledger |

Execution strategy recorded above stays: sequential, one agent per loop step, opus only (owner rule 17-11-26: no Fable).

### Inner Loop Refresh Note (PLAN-SUPPLEMENT, 17-11-26)

Sections changed: Status lines; Owner decisions table (recommendations, D-PT-PERP row); Bar-source order (filled); this Research Findings section (new); Step 0 (0.1-0.8 ticked, 0.3 now in this plan instead of a separate REF file); Step B1 (layout per I-2); Step E2 and E5 (downtime per I-3); manual test text; Touchpoints (no separate inventory file); Phase Loop Progress (steps 1-3); Resume handoff. Not changed: acceptance criteria IDs, Exit Gate commands, Public Contracts names. Pending outside this plan (Main routes): R2, R4 and the D-PT-PERP prerequisites; until they are settled Steps D and E cover only `binance-spot`, `bybit-spot` and the conversion source.

Decision record (17-11-26, contract owner, Opus): the owner's answers are recorded in these places:
- Status lines and TL;DR.
- The owner decisions table, the P-PT-INV answer and the approved shares, the P-PT-FX recommendation line, and the D-PT-PERP prerequisites.
- Decision Summary O-1 to O-9.
- Entry Gate, Blast Radius and Step 0.9.
- New Step 0.10 (identity probe v2), Step A1a (approved shares), Step C5a, new Step D0 (fill probe), Step D1 (approvals), Step F (branch B chosen).
- Acceptance Criteria P02-15 and P02-16, Exit Gate, Blockers, Touchpoints, Public Contracts, Verification Evidence and the Resume handoff.

REF sections 1, 2, 3, 5 (rules 9-12), 6, 8.2, 8.6, 9, 12.1, 14 and 15, the registry and the umbrella were updated the same day. Not changed: the earlier acceptance criteria IDs P02-1 to P02-14 and the Exit Gate commands.

Sources: [1] https://raw.githubusercontent.com/binance/binance-spot-api-docs/master/rest-api.md, https://developers.binance.com/en/docs/products/spot/rest-api.md; [2] https://developers.binance.com/en/docs/catalog/core-trading-derivatives-trading-usd-s-m-futures/api/rest-api/market-data, https://developers.binance.com/en/docs/products/derivatives-trading-usds-futures/general-info; [3] https://bybit-exchange.github.io/docs/v5/rate-limit; [4] https://bybit-exchange.github.io/docs/v5/market/kline; [5] https://hyperliquid.gitbook.io/hyperliquid-docs/for-developers/api/rate-limits-and-user-limits; [6] https://hyperliquid.gitbook.io/hyperliquid-docs/for-developers/api/info-endpoint; [7] https://hyperliquid.gitbook.io/hyperliquid-docs/trading/contract-specifications; [8] https://docs.coingecko.com/docs/errors-and-rate-limits; [9] https://www.bitstamp.net/api/ (Request limits, Commercial Use, OHLC); [10] https://www.bitstamp.net/markets/USDT/USD/, https://www.bitstamp.net/markets/usdc/usd/ (search result listing only), https://www.tradingview.com/symbols/USDCUSD/markets/?exchange=BITSTAMP (search snippet); [11] https://docs.kraken.com/api-reference/market-data/get-ohlc-data; [12] https://docs.kraken.com/exchange/guides/general/historical-data, https://docs.kraken.com/api/docs/guides/spot-rest-ratelimits; [13] https://docs.cdp.coinbase.com/api-reference/exchange-api/rest-api/products/get-product-candles; [14] https://docs.cdp.coinbase.com/exchange/introduction/rate-limits-overview; [15] https://bybit-exchange.github.io/docs/v5/market/instrument; [16] https://bybit-exchange.github.io/docs/v5/market/index-components; [17] https://hyperliquid.gitbook.io/hyperliquid-docs/hypercore/oracle.

### Owner decision request (draft, 17-11-26)

Short version for the owner; Main sends it.

Sent by Main and answered by the owner on 17-11-26; the answers are in the Decision Summary (O-1 to O-9).

1. **Where the collector runs (D-PT-2).** Recommended: its own process (one more scheduled task you register). Inside the API also works now, because missed bars are fetched again from the same exchange when it still has them. Answer A or B.
2. **How long bars are kept (D-PT-4).** Recommended: 1m 31 days, 15m 90 days, 1h 2 years, 1d all. That is about 9 million rows, roughly half a gigabyte today. Answer A, B (about 200 bars) or C (1m 8 days).
3. **Caller inventory (P-PT-INV).** Please confirm the list and answer U1-U6 (other running APIs, `mysite-feeder`, home server, other devices on your network, VPN or exit node, perp daily job timing). Then approve these shares: Binance spot 1,200 of 6,000 weight per minute; Bybit 50 of 600 requests per 5 seconds; Bitstamp 600 of 10,000 requests per 10 minutes. Binance futures and Hyperliquid shares are asked later, with the perp rule.
4. **Conversion source (P-PT-FX).** Recommended: Bitstamp for both USDT and USDC. First approve a one-time probe (no data kept) that checks how many 1-minute bars actually have trades; if under 90%, that quote uses Kraken instead.
5. **Source approvals now:** `binance-spot`, `bybit-spot` and the conversion source (collect, retain, display). The three perp bar sources wait.
6. **Perp identity rule (D-PT-PERP).** Proposed: a perp counts as the same coin when the exchange's own index list names a spot market we already verified, with the multiplier taken from the exchange (Bybit) or from the price ratio (Binance); Hyperliquid only as a second venue with a price check. Up to 39 coins could pass. Needs a contract change first; answer "go ahead" or "keep perps unverified".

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
- [x] What was tested manually (owner preview on the PC 2026-11-21: data, then the reworked collection block)
- [x] Data verified in the store (H2, H3 on the pilot cache root; see the phase report)
- [x] Errors encountered and fixed (Execution Record, review fix cycles, preview fixes)
- [x] User confirmation received (2026-11-21, "works")

---

## Entry Gate

- Phase 01 is ✅ VERIFIED (identity registry reviewed by the owner, `common.py` with `BarInterval` frozen, source gate working). Phase 06 Stage 1 may be running; it shares no file with this phase except its own `sources.json` rows (`coingecko-supply`, `curated-unlock-schedules`, `unlock-page-watch`, `xrpl-escrow`, and the `defillama-emissions` rejection record) and its own lines in the shared sources-gate assertion (R-1).
- This plan's `## Validate Contract` was written by vc-validate-agent (inner PVL, 18-11-26) with Gate CONDITIONAL. R-1 to R-3 were recorded in the registry and REF on 18-11-26 (contract owner, `process(pair-trading):` commit on base `1d195971`); EXECUTE stays blocked only until the fresh baseline below is saved.
- Before EXECUTE, recorded in this plan on 17-11-26 and copied into the phase report at UPDATE PROCESS: D-PT-2 answered (B, separate process); D-PT-4 answered (A), with its decision-log entry still to be written by the Master Planner; P-PT-INV confirmed by the owner with three approved host shares; P-PT-FX answered (Bitstamp after the Step D0 fill probe, Kraken fallback); `binance-spot`, `bybit-spot` and the conversion source approved with `collect`, `retain` and `display` scope; D-PT-PERP answered ("go ahead").
- Contract changes accepted on 16-11-26 and 17-11-26 and now in the REF and registry: `api/data/pair_trading/collector_jobs.py` is a shared entry file (holder 02, then 04); `identity.json` transfers 01 -> 02 for the `references` block (REF 5 rule 8) and for the `coins` block through identity probe v2 (CR-PT-02-4); the probe, its test and probe fixtures, and the one-value `Evidence.method` change in `api/models/pair_trading/universe.py` and `web/lib/types/pair-trading/universe.ts` transfer 01 -> 02 (CR-PT-02-3); host shares live in the shared entry file `api/data/pair_trading/budget_shares.json`, created here and later extended by 04 (conditional), 05 and 06 Stage 2 with rows for hosts they newly call (REF 9, CR-05-1).
- Inside EXECUTE, Step 0.10 (identity probe v2, including the owner's approval of its differences) is finished before Step A starts.
- Registry and REF items from PVL 18-11-26 (Validate Contract R-1 to R-3), recorded 18-11-26: R-1, the four Phase 01 test assertions are a shared registry entry with sequential holders, Phase 02 first, each holder editing only its own lines; R-2, `api/tests/pair_trading/test_seed_collection.py` and `web/components/pair-trading/__tests__/CollectionStatus.test.tsx` are in the Phase 02 rows; R-3, REF 6 names the family `conversion` for `bitstamp-spot` and `kraken-spot`, and REF 9 records the back-off lengths.
- The owner said "ENTER EXECUTE MODE" for Phase 02.
- A work branch from the agreed base, with a saved test baseline for that commit recorded by Main before EXECUTE (pytest, vitest, tsc, island build, `pairs.spec.ts`, `pair-trading-screen.spec.ts`). The Phase 01 baseline on `149a6c91` is not reused: Phase 01 added 117 pytest and 60 vitest tests after it.
- Step 0 (research) needs no approval for reading documentation and terms pages. It makes no call to any candidate's data endpoint.

---

## Blast Radius

Exact list: `phase-blast-radius-registry.md`, section "Phase 02". Summary:

- New: `api/data/pair_trading/{budget,bar_store,bar_derive,usd_conversion,collector,collector_heartbeat}.py`; `bars_<source>.py` and `fx_<source>.py`, one per approved source only (`bars_binance_spot.py`, `bars_bybit_spot.py`, `fx_bitstamp.py`, and `fx_kraken.py` only if Step D0 sends a quote to Kraken); `api/models/pair_trading/collection.py`, `api/analytics/pair_trading/collection.py`, `api/routers/pair_trading/collection.py`; `api/scripts/pair_trading_seed/collection.py`, `api/scripts/pair_trading_probe_bars.py`; `api/tests/pair_trading/test_budget*.py`, `test_bar_store*.py`, `test_bar_derive.py`, `test_usd_conversion.py`, `test_collector*.py`, `test_bars_*.py`, `test_fx_*.py`, `test_probe_bars.py`, `test_collection_router.py`, `fixtures/bars/**`; `web/components/pair-trading/status/CollectionStatus.tsx`, `web/lib/api/pair-trading/collection.ts`, `web/lib/types/pair-trading/collection.ts` and their vitest files.
- Chosen option B (D-PT-2, 17-11-26): `deploy/pair-trading/start-pair-collector.ps1`, `register-collector-task.ps1`, `README-collector.md`.
- By transfer, own lines only: `api/routers/pair_trading/__init__.py` (one import, one include), `api/scripts/seed_e2e_pair_trading.py` (one call), `api/data/pair_trading/sources.json` (own rows), `api/tests/pair_trading/no_verdict.py` and `test_no_verdict_contract.py` (own models and requests), `web/components/pair-trading/status/SectionStatus.tsx` (mounts the collection block). `api/main.py` is not edited.
- By transfer as well (accepted contract changes): `api/data/pair_trading/collector_jobs.py` (created here; Phase 04 later adds one line), `api/data/pair_trading/identity.json` (owner-reviewed rows in the `references` block: `usdt-usd`, `usdc-usd`, one per non-USD quote in use, and `btc-reference`; plus the owner-approved probe-v2 differences in the `coins` block) and `api/data/pair_trading/budget_shares.json` (created here with one owner-approved row per host this phase's bar and conversion adapters call; later phases add only rows for hosts they newly call, REF 9).
- By transfer from Phase 01 for Step 0.10 (CR-PT-02-3, CR-PT-02-4): `api/scripts/pair_trading_identity_probe.py`, `api/tests/pair_trading/test_identity_probe.py`, `api/tests/pair_trading/fixtures/identity/probe/**`, and one value in `api/models/pair_trading/universe.py` and `web/lib/types/pair-trading/universe.ts`.
- Risk tier: RT4 (a new long-running process or worker on the owner's PC, new external hosts, new store). Registering a scheduled task is an owner action and a hard stop.
- Not touched: the registry's forbidden list, in particular `api/data/ccxt_adapter.py`, `api/data/cache.py`, `api/data/freshness.py`, `api/data/refresh_worker.py`, `cache/ohlcv/**`, `api/data/cache/perp/**`, `deploy/start-collector.ps1`, `deploy/register-tasks.ps1`, `deploy/README.md`, `.github/**`, `api/pyproject.toml`. `web/e2e/pair-trading-screen.spec.ts` is not held by this phase; the E2E assertion for the collection block is written by Phase 03 when it holds that file.

---

## Implementation Checklist

Each step ends with its own test gate; fix inside the step before moving on. Names are from the contracts REF; do not rename. No test reaches the network; every test module that can reach a cache path has a module-level autouse fixture depending on `isolated_cache`.

### Step 0 - Pre-phase research (RESEARCH loop step; present findings and STOP)

- [x] 0.1 Re-read the EXISTING symbols in the Overview table and the Phase 01 report; record drift. Confirm `BarInterval`, `Sourced`, `Provenance` and `sources.permits` are as REF sections 4 and 6. Done 17-11-26: [Drift record](#drift-record-step-01) R1-R10.
- [x] 0.2 Re-read each candidate bar source's documentation and terms (read-only): documented rate limits and weights, kline shape, history depth per interval, maximum bars per request, whether `trade_count` and taker-buy volume exist, and the native quote of each market. Limits recorded on 15-11-26 to confirm: Hyperliquid 1200 weight per minute per IP with `candleSnapshot` 20 + 1 per 60 candles; Binance spot 6000 per minute; Binance USD-M 2400 per minute. For Hyperliquid, record from the venue's own documentation what the price is quoted in; do not assume it. Done 17-11-26: [Source facts](#source-facts-step-02); limits confirmed, Bybit 600 requests per 5 s added; Hyperliquid quotes in USDT except PURR and HYPE (R2). Venue terms for Binance, Bybit and Hyperliquid were not read in this pass; they are read with each source's approval request.
- [x] 0.3 **P-PT-INV.** Inventory with one row per caller per host (`api.binance.com`, `fapi.binance.com`, `api.bybit.com`, `api.hyperliquid.xyz`, each conversion candidate's host): process, machine, cadence, weight per call and weight per minute at peak; owner questions for callers outside this checkout; a proposed share per host with the arithmetic. Done 17-11-26 inside this plan ([P-PT-INV](#p-pt-inv-caller-inventory-step-03)), not as a separate REF file.
- [x] 0.4 Weight plan: for each interval and source, requests and weight per sweep for the current eligible count, the sweep cadence, and the one-time backfill cost for the D-PT-4 retention. Show that the steady state plus backfill pacing fits the proposed share with the arithmetic. Fill the bar-source order from this evidence. Done 17-11-26: [Weight plan](#weight-plan-step-04); bar-source order filled in the Overview.
- [x] 0.5 **P-PT-FX.** For each non-USD quote used by a candidate bar source (expected USDT and USDC), list candidate conversion sources that have a real US-dollar market for that quote, and for each record: documented endpoint, intervals offered, history depth per interval, whether 1m, 15m, 1h and 1d all exist (5m and 4h are derived), terms read, rate limit. A candidate that lacks an interval makes that interval `conversion-unavailable` for that quote; say so. Done 17-11-26: [P-PT-FX](#p-pt-fx-conversion-source-step-05); recommendation Bitstamp for both quotes, conditional on the 1m fill probe. Not validated until that probe and the owner's approval.
- [x] 0.6 Decide derive-at-read or derive-at-write for 5m and 4h (default: at read, from stored 1m and 1h bars, so there is no second copy to keep consistent), and the on-disk partition layout under `cache/pair_trading/bars/`. Done 17-11-26: decisions I-1 and I-2.
- [x] 0.7 Confirm with the perp plan (read-only) that nothing here reads, writes or locks `cache/perp/**` and that the section works with the perp lane absent. Done 17-11-26 ([Other Step 0 items](#other-step-0-items)).
- [x] 0.8 Check planned file, field and copy names against the three existing guard tests and the section gate's word lists (REF 13). Done 17-11-26: no hit.
- [x] 0.9 Record the test baseline. Present findings, the inventory, the weight plan and the D-PT-2, D-PT-4, P-PT-INV, P-PT-FX, D-PT-PERP and source-approval questions to the owner. PAUSE. Done 17-11-26: Main sent the [owner decision request](#owner-decision-request-draft-17-11-26) and the owner answered the same day (Decision Summary O-1 to O-9). The test baseline is taken on the EXECUTE base commit (Entry Gate), because no build happens before PVL.

### Step 0.10 - Identity probe v2 (first EXECUTE step; before Step A)

Owner-approved 17-11-26 (REF 5 rules 9-12; O-6, O-7). Files by transfer from Phase 01 (registry): `api/scripts/pair_trading_identity_probe.py`, `api/tests/pair_trading/test_identity_probe.py`, `api/tests/pair_trading/fixtures/identity/probe/**`, the `coins` block of `api/data/pair_trading/identity.json`, and one value in `api/models/pair_trading/universe.py` and `web/lib/types/pair-trading/universe.ts`. No item of Steps A-H starts before 0.10f is recorded.

- [x] 0.10a Per-exchange mapping (REF 5 rule 12.1). Replace the coin-detail ticker read with CoinGecko `GET /coins/{id}/tickers` filtered by `exchange_ids` (`binance`, `bybit_spot`). Use one exchange per request unless the documentation allows a list, and page until a page returns fewer tickers than the page size. Keep the 15 s pause and the stop at the first 429. Record the documentation URL and the page size read at this step. The matching rule (REF 5 rule 2) is unchanged. Done 19-11-26 (`6076f29a`): docs https://docs.coingecko.com/v3.0.1/reference/coins-id-tickers read 2026-11-19, page size 100, `exchange_ids` documented as one "Exchange ID" (no list form), so one exchange per request.
- [x] 0.10b Hyperliquid quote (REF 5 rule 11). Re-read the contract specifications page. Set `quote` to USDT for every Hyperliquid perp except the names the page lists as USDC-denominated (PURR and HYPE on 17-11-26). Keep those names in one constant with the page URL and read date; the fixed `"USDC"` for all rows goes. Done 19-11-26: page re-read 2026-11-19, still PURR and HYPE only (`HL_USDC_PERPS`, `HL_CONTRACT_SPEC_URL`, `HL_CONTRACT_SPEC_READ`).
- [x] 0.10c Coin set (REF 5 rule 12.3). Probe the eligible list of the PC's universe snapshot, read through Phase 01's `api/data/pair_trading/universe.py` (read only), plus every registry coin. An eligible coin with no registry entry gets a proposed entry under the same rules: symbol and CoinGecko id from the universe row, `alt_ids` empty unless the mapping names a second id. The report names each such coin. Done 19-11-26: `run(universe_loader=...)`; rows without a CoinGecko id are named under `without_id` (E4).
- [x] 0.10d Perp rules (REF 5 rules 9 and 10). The probe reads these sources:
  - Binance USD-M: the `exchangeInfo` filter, `GET /fapi/v1/constituents?symbol=` (weight 2), and `premiumIndex` (weight 1) with the linked spot ticker read in the same UTC minute.
  - Bybit linear: the `instruments-info` filter and `GET /v5/market/index-price-components?indexName=`.
  - Hyperliquid: `metaAndAssetCtxs` `oraclePx` with the spot ticker in the same minute, only for coins that have a rule-9 perp.

  Add `"price-consistency"` to `Evidence.method`, one value in the Python `Literal` and one in the TypeScript union. Every disagreement becomes a flag and leaves the row `unverified`. A perp linked to a spot row proposed in the same run carries that dependency in the proposal. The report records the call count per host (research estimate: about 114 weight on fapi.binance.com and about 60 Bybit requests).
- [x] 0.10e Tests in `test_identity_probe.py` (httpx MockTransport with recorded shapes, new fixtures under `fixtures/identity/probe/`, no network), including one `Evidence` model case in the same file, so no Phase 01 test file is edited in 0.10e (the committed-registry assertion in `test_identity.py` changes only at 0.10f, under R-1): Done 19-11-26: red first at `a0315fcb` (17:25:30Z, collection error); green 46 passed after the Demo-key tests (O-10) and fix cycle 1 (second CoinGecko id form as a proposed `alt_id`, Binance constituent `*1000` suffix), `tsc` rc 0. See [Execution Record](#execution-record-19-11-26).
  - Paging: a coin whose Binance tickers span two pages is verified from the second page. A 429 on page 2 stops the run with `stopped` set.
  - A coin missing from the coin-detail list but present on the per-exchange list is proposed verified (BNB-shaped fixture).
  - Hyperliquid quote: an ordinary perp gets `USDT`; PURR and HYPE get `USDC`.
  - Coin set: an eligible coin absent from the registry gets a proposed entry and is named in the report.
  - Rule 9, Binance:
    - A constituent names a verified spot row and exactly one m lies within 0.5%: the row is verified, method `venue-field`, multiplier from the ratio (a 1000SHIB-shaped fixture gives 1000).
    - Two candidate m values, or none: `unverified` with a flag.
    - Constituents naming another coin: `unverified`.
    - Spelling that disagrees with m: a flag.
  - Rule 9, Bybit:
    - The `multiplier` field is used (SHIB1000 gives 1000).
    - A multiplier that is not a power of ten raises a flag.
    - No constituent matching a verified spot row: `unverified`.
  - Rule 10, Hyperliquid:
    - With a rule-9 perp and `oraclePx` within 1%: verified, method `price-consistency`.
    - With no rule-9 perp: `unverified`, even with a perfect price.
    - A `k` prefix with m other than 1,000: a flag.
    - A price outside 1%: `unverified`.
  - Dependency: a perp whose linked spot row is only proposed in the same run carries that dependency.
  - The probe still never writes `identity.json`, and a refused source still constructs no client.
  - `Evidence` accepts `price-consistency` and still rejects an unknown method.
  - Difference list: `differences(reg, proposal)` returns rows added, status changes, quote changes, multiplier changes and new coin entries against the reviewed registry, each keyed by (`coin_id`, `source_id`, `market`); a hand-built fixture pair gives the exact list, and `report.md` prints it.
  - Applying approved differences: a pure function `apply_approved(doc, proposal, approved_keys) -> dict` returns the new registry document. Approved rows are added or changed; rejected rows are not; a perp row whose linked spot row is rejected is not written; `status` stays `reviewed`; proposal-only keys (`mapping_read`, coin-level `flags`) are dropped, so `identity.load_registry()` accepts the result. The function writes nothing, and the probe run still never writes `identity.json`.

  Run the touched test files and `pnpm --filter web exec tsc --noEmit --incremental false`; both must be green.
- [x] 0.10f Owner-PC re-run. The owner runs the probe (read-only network, approved hosts only). Recorded:
  - the run path under `cache/pair_trading/identity_probe/`, stop reason and errors;
  - verified, unverified and legacy counts per source;
  - a difference list against the reviewed registry: rows added, status changes, quote changes, multiplier changes, new coin entries.

  **HARD STOP:** the owner approves only the differences, by key from the difference list. The executor writes the result of `apply_approved(...)` to `identity.json` once, checks that `identity.load_registry()` loads it, and in the same commit updates the transferred assertion `test_identity.py::test_committed_registry_is_the_owner_reviewed_probe_proposal` (R-1) to the new reviewed counts. `status` stays `reviewed`. Rejected rows are not written, and neither is a perp row whose linked spot row is rejected. This change is committed on its own. Steps D and E take their series list from the registry after this step.

### Step A - Venue budget ledger (first build step; later phases depend on it)

- [x] A1. `api/data/pair_trading/budget.py`: `acquire(host, weight, *, caller, timeout_s) -> Grant | Refused`, `report(host, *, used_weight_header, status)`, `snapshot() -> dict[str, HostBudget]`. File-backed ledger `cache/pair_trading/_budget/<host>.json` (path built from `cache.CACHE_ROOT` at call time) with a lock file; a rolling window of each host's own `window_seconds` from the share file (60 s for Binance spot, 5 s for Bybit, 600 s for Bitstamp); injectable clock and sleep. The lock uses the standard library only (`os.open` with `O_CREAT | O_EXCL`, holder pid and time written inside), because `api/pyproject.toml` is forbidden and no lock package is installed. Shares are read from `api/data/pair_trading/budget_shares.json` (REF 9 shape: documented limit, unit, window, approved share, documentation reference, adding phase, approval reference and date per host) through `load_shares(path=None)`; tests pass a fixture path, so no environment name is added. `budget.py` holds no host table of its own. An unknown host is refused, not defaulted; a malformed row fails loudly with the host named.
- [x] A1a. `budget_shares.json`: one row per host this phase's approved bar and conversion adapters call, with the shares the owner approved on 17-11-26 (`approved_on` 2026-11-17, `approval_ref` the phase report, `added_by` 02). Rows: `api.binance.com` limit 6,000 weight per 60 s, share 1,200; `api.bybit.com` limit 600 requests per 5 s, share 50; `www.bitstamp.net` limit 10,000 requests per 600 s, share 600. No row for `fapi.binance.com`, `api.hyperliquid.xyz` or `api.kraken.com` until the owner approves one. Hosts of later phases are not pre-filled.
- [x] A2. `report()`: a used-weight header (only `X-MBX-USED-WEIGHT-1M` from `api.binance.com`; other hosts pass `None`) is treated as the IP-wide figure, and when it is above the ledger's own count the ledger adopts it and slows down. A halt applies to that host for every caller of the ledger, with the halt end stored and returned by `snapshot()`: status 429 halts for 60 s; 403 (Bybit "access too frequent", Binance WAF limit) halts for 600 s, the ten minutes Bybit documents; 418 halts for 3,600 s, doubled when the host's previous halt was also a 418, up to 3 days (Binance's longest documented ban). These back-off constants sit in `budget.py` with their documentation links; they are status rules, not a host table.
- [x] A3. Tests `test_budget.py` (fake clock): grants never exceed the share inside any rolling window of the host's own length (a 5 s window and a 600 s window roll at their own length); a request above the remaining share waits then is `Refused` at `timeout_s`; the header above the local count slows grants; 429, 403 and 418 halt the host for their back-off and other hosts continue; a repeated 418 doubles the halt; the halt ends after the back-off; an unknown host (no row in the share file) is refused; a malformed share row fails loudly; `snapshot()` reports share, used, halted-until and last header.
- [x] A4. `test_budget_processes.py`: two processes acquiring against one ledger directory never jointly exceed the share (real lock file, temp directory); a stale lock left by a killed process is recovered.
- [x] A5. The module docstring states the coordination scope exactly as REF 9: it counts only callers that import it. Run the touched test files - green.

### Step B - Bar store

- [x] B1. `api/data/pair_trading/bar_store.py`: one series per `(coin_id, source_id, market)` under `cache/pair_trading/bars/`; row exactly as REF 8.1 (`ts_open`, `open`, `high`, `low`, `close` in native quote per one coin, `volume_base`, `volume_quote`, `trade_count`, `taker_buy_base`, `source_id`, `market`, `quote`, `fetched_at`); `write_bars(...)` atomic (temp file + `os.replace`), idempotent on `ts_open`, rejects a bar off the fixed grid, a bar not yet completed and a row with a quote different from the series' quote. Layout per decision I-2: `bars/<coin_or_reference_id>/<source_id>/<market>/<interval>/` with one file per UTC day (1m), month (15m), year (1h) and one file for 1d; a write touches only the files its bars fall in.
- [x] B2. `read_bars(coin_id, interval, start, end, *, source_id=None) -> BarSeries` through a UTC-pinned connection; `gaps` computed on the fixed grid between `first_bar` and the newest completed bar; `state` from the identity state first (`identity-unverified` and `no-market-data-source` return no frame), then `not-collected-yet`, `stale` per the source's `stale_after_seconds`, `source-unavailable` with the last good bars and `unavailable_since`. `primary_series(coin_id, interval)` from the source order; `coverage(interval)`.
- [x] B3. `api/data/pair_trading/bar_derive.py`: 5m from 1m and 4h from 1h on the UTC grid; a derived bar exists only when every constituent exists; open of the first, close of the last, max high, min low, summed volumes and counts, `null` where any constituent field is `null`.
- [x] B4. Retention (D-PT-4): `prune(now)` removes bars older than the approved period per interval and nothing else; the retention table is one constant citing the decision-log entry. After pruning, `first_bar` moves forward and no gap is reported for the pruned span.
- [x] B5. Tests `test_bar_store.py` (write then read back across the Parquet and DuckDB boundary with timestamps equal to the second and in UTC; idempotent rewrite; off-grid and incomplete bars rejected; a two-bar hole yields one gap with its exact start and end; no row is created for a gap; a series is never completed from another source), `test_bar_store_states.py` (each state above, one case each), `test_bar_store_retention.py` (boundary bar kept, older removed, per interval), `test_bar_derive.py` (hand-computed 5m and 4h bars; one missing constituent gives no derived bar; `null` propagation).
- [x] B6. Run the touched test files - green.

### Step C - Quote to US-dollar conversion (REF 8.6, frozen rule)

- [x] C1. `api/data/pair_trading/usd_conversion.py` and `bar_store.read_usd_bars(...) -> UsdBarSeries`: `quote == "USD"` gives factor exactly 1 with `fx_source_id` null; any other quote joins the verified `<quote>/USD` conversion bar with the same interval and the same `ts_open`: `open_usd = open * fx_open`, `close_usd = close * fx_close`, `volume_usd = volume_quote * fx_close`. A missing conversion bar gives null US-dollar values, a `conversion_gaps` entry and state `conversion-unavailable` for that bar. No earlier, later, daily or constant rate is ever substituted.
- [x] C2. Conversion series are stored by `write_bars` as their own series; derived 5m and 4h conversion bars use `bar_derive` with the same all-constituents rule. `prov` on a converted series carries `quote`, `fx_source_id` and `fx_observed_at`.
- [x] C3. A quote with no approved conversion source: native bars are still collected and readable through `read_bars`; `read_usd_bars` returns every bar `conversion-unavailable` with the reason naming the quote.
- [x] C4. Tests `test_usd_conversion.py` with the REF 8.6 fixture set (one USD-quoted coin, one USDT-quoted coin, one USDC-quoted coin, conversion bars that differ from 1 and move, one missing conversion bar), hand-computed: USDT bar open 100 close 120 with conversion open 1.000 close 0.999 gives `open_usd` 100.00 and `close_usd` 119.88; USDC bar open 50 close 45 with conversion open 1.000 close 1.001 gives 50.000 and 45.045; `volume_quote` 1,000 with `fx_close` 0.999 gives `volume_usd` 999.0; the USD coin is unchanged with `fx_source_id` null; the bar whose conversion bar is missing has null US-dollar fields and the neighbouring bars are unaffected; a conversion bar one interval earlier is proven not to be used; a later corrected conversion bar changes the US-dollar read and leaves the stored native bar byte-identical.
- [x] C5. `identity.json`, `references` block (REF 5 rule 8): rows `usdt-usd` and `usdc-usd` (one per non-USD quote in use) pointing at the approved conversion markets, and `btc-reference` (pointing at the same verified markets as BTC's universe row when BTC is eligible), each with the normal row shape, evidence and `checked_at`. The owner reviews these rows before they are used. Reference ids are never shown as universe coins and never counted in coverage; `read_bars`, `read_usd_bars`, `primary_series`, `markets_for` and `verified_market` accept them (REF 8.3). Tests in `test_usd_conversion.py` and `test_bar_store.py`: a reference id reads like any series; it is absent from `/universe` and from every coverage count; an `unverified` reference row yields `identity-unverified` and no conversion.
- [x] C5a. The real `usdt-usd` and `usdc-usd` rows are written only after Step D0 has chosen the market per quote (Bitstamp, or Kraken for a quote under 90%), and the owner reviews them before use. Until then C5 is proven on fixture rows.
- [x] C6. Run the touched test files - green.

### Step D - Source adapters (one per validated and approved source; none before approval)

Order inside Step D: D1 first (the `sources.json` rows that D0's `permits` call and the `references` rows need), then D0, then D2 to D6.

- [x] D0. Conversion fill probe (P-PT-FX, owner-approved 17-11-26; no data kept). `api/scripts/pair_trading_probe_bars.py --fx-fill` runs on the owner's PC through `sources.permits("bitstamp-spot", "collect")` and the ledger (`www.bitstamp.net` share 600 per 600 s). For `usdtusd` and `usdcusd` it records the first available bar per interval (1m, 15m, 1h, 1d) and the share of 1m bars over the last 7 days (the last 10,080 completed minutes) with volume above zero. Nothing goes to the bar store; the dated report goes under `cache/pair_trading/probe_bars/` and holds counts, first-bar timestamps and the request count per host, never a price or volume value. The owner runs it: the executor stops after building and testing it, and resumes D3 and C5a only with the owner's D0 report. Per quote:
  - 90% or more: Bitstamp (`fx_bitstamp.py`), and its `references` row points at the Bitstamp market.
  - Under 90%: Kraken for that quote (`fx_kraken.py`). **HARD STOP before any Kraken call:** the owner approves a share for `api.kraken.com` (C5 already calls it daily at 00:40 UTC, paced 1.2 s), its `budget_shares.json` row is added, and `kraken-spot` is set to approved.

  Test `test_probe_bars.py` (fixtures, no network): hand-computed shares, for example 10,080 minutes with 9,072 traded gives 90.0% and Bitstamp, 9,071 gives 89.99% and Kraken. Also: no store file is written, the report contains no open, high, low, close or volume value, and an unapproved source constructs no client.
- [x] D1. `sources.json`: this phase's rows only.
  - `binance-spot`, `bybit-spot` and `bitstamp-spot` get their approval record: `status` approved, `date` 2026-11-17, `scope` collect, retain and display with `retain_raw` false, `record_ref` the phase report. Each also gets `stale_after_seconds` and its validated hosts. `bitstamp-spot` is a new row: family `conversion` (never `bars`: the coin list makes one price column per `bars` row, `api/analytics/pair_trading/universe.py :: PRICE_FAMILY`), host `www.bitstamp.net`, `docs_url` the OHLC documentation page, `key_required` false, phase `02`. The same commit updates the transferred assertions (R-1) `test_sources_gate.py::test_real_file_rows_pending_except_probe_and_internal` (approved set) and `test_universe_router.py::test_section_without_a_snapshot_reads_missing_count_and_parity_false` (bar-family states). In `test_real_file_rows_...` use the shared-entry pattern (registry R-1 row, 18-11-26): add a module constant `PHASE02_APPROVED_IDS` and, before the existing `assert approved == ...`, the two lines `assert PHASE02_APPROVED_IDS <= approved` and `approved -= PHASE02_APPROVED_IDS`; change no existing line, so Phase 06 Stage 1 can add its own pair the same way.
  - `kraken-spot` is added as `pending` with family `conversion` and host `api.kraken.com`, and changes only per D0.
  - `binance-usdm`, `bybit-linear` and `hyperliquid-perp` stay `pending` and get no adapter until probe v2 has verified perp markets and the owner approves those sources and their shares.
  - Before the first call, the venue terms of Binance and Bybit (not read at research) are read and summarised in the report. A term that forbids private local storage goes back to the owner.
- [x] D2. `bars_<source>.py` per approved bar source: `fetch_bars(market, interval, start, end) -> list[row]`. Order inside every call: `sources.permits(source_id, "collect")` (refusal returns `source-not-approved` and constructs no client), `budget.acquire(host, weight, ...)`, the request, `budget.report(...)`. Allow-list projection of the documented fields; prices divided by the identity `multiplier` through `identity.to_coin_units`; the still-open bar is dropped; only the fetched intervals 1m, 15m, 1h, 1d are requested.
- [x] D3. `fx_<source>.py` per approved conversion source: same order and rules, producing conversion bars for 1m, 15m, 1h, 1d. A bar with zero volume (or a trade count of 0 where the source gives one) is not stored, so a minute without trades reads `conversion-unavailable` and never carries an earlier rate.
- [x] D4. Tests `test_bars_<source>.py`, `test_fx_<source>.py` on recorded-shape fixtures under `fixtures/bars/`: projection keeps only the allow-listed fields; a thousand-unit market is stored per coin (hand-computed); the open bar is dropped; an unapproved source constructs no client (injected factory asserted not called); `acquire` is called before the request and `report` after it, including on an error status; a `Refused` grant makes no request; a 429 is reported and returns `source-unavailable`, not an exception that stops the sweep. One opt-in `-m integration` real-shape pin per adapter, never run by default.
- [x] D5. `api/scripts/pair_trading_probe_bars.py` (owner PC, read-only network, approved sources only, goes through the ledger, stops at the first 429): fetches a small fixed sample per source and interval, compares the shape with the fixtures, measures history depth and used weight, writes a dated report under `cache/pair_trading/probe_bars/`. It writes nothing to the bar store.
- [x] D6. Run the touched test files - green.

### Step E - Collector core (independent of FastAPI; usable for either D-PT-2 answer)

- [x] E1. `api/data/pair_trading/collector.py`: `Job` (`name`, `host`, `cadence_s`, `priority`, `run(ctx) -> JobResult`), `run_once(now, jobs)`, `run_forever(jobs, *, clock, sleep, stop)` and `main()` for `python -m api.data.pair_trading.collector`. `main()` starts nothing unless `PAIR_TRADING_COLLECTOR` is exactly `1` (exit 2), refuses while another collector holds the single-instance lock (exit 3), exits 0 after a clean stop and 4 on a start failure (the attention collector's codes). Clock, fetch and sleep are injected. No import of FastAPI or of `api/main.py`. No `start_from_env` / `stop_worker`: option A is not built (D-PT-2 B).
- [x] E2. Built-in jobs: forward sweep per fetched interval over every `(coin, source, market)` with a verified identity; backfill at the lowest priority, paced so steady-state sweeps are never starved and held to half the host share; conversion-series sweep with the same cadence as the price sweep of the same interval; prune once a day. A coin failing does not stop the sweep; a host halted by the ledger is skipped until its back-off ends. Per decision I-3, backfill later fetches a skipped or downtime span from the same source if that source still serves it inside the retention window; a span the source no longer serves (Hyperliquid beyond its newest 5,000 candles, a 720-bar Kraken window) stays a gap with its real start and end. Nothing is ever taken from another source.
- [x] E3. `collector_heartbeat.py`: heartbeat file under `cache/pair_trading/_collector/` with last tick, last sweep per interval, last error, process id and placement (`process`; `in-api` is not built); a single-instance lock file in the same folder (exclusive create with pid and start time; a lock whose pid is gone is taken over), so two collectors on one cache root cannot run together. `/collection` reads the state as: no heartbeat file gives `not-started`; a clean stop, a beat older than its freshness limit or a dead pid gives `not-running` with the last tick; otherwise `running`. `PAIR_TRADING_COLLECTOR` unset or anything but `1` (the default under pytest and in the E2E env) means nothing starts.
- [x] E4. **Job registration for Phase 04.** `api/data/pair_trading/collector_jobs.py` (shared entry file, REF 3): one explicit ordered list of job factories, read by `collector.py`; this phase writes the bar and conversion job lines. Phase 04 later adds one line for its activity job and never edits `collector.py`. No discovery mechanism. A job receives a context with the ledger, the clock, `sources.permits` and a status recorder, so an activity job follows the same permit, acquire, request, report order.
- [x] E5. Tests `test_collector.py` (fake clock, fake adapters): a full simulated day of sweeps plus backfill for the current series count (weight plan above) stays inside every host share at every rolling window; backfill yields to forward sweeps; a failed coin is recorded and the rest continue; a halted host is skipped and resumes; after a restart the downtime span is fetched again from the same source when the fake source still serves it, and stays a gap with its exact start and end when the fake source no longer serves it, with no bar from another source in either case; an injected extra job registered through the hook runs on its cadence and its failure does not stop bar sweeps; with the flag off nothing runs. `test_collector_heartbeat.py`: heartbeat fields, stale heartbeat reads as not running, second instance refused.
- [x] E6. Run the touched test files - green.

### Step F - Collector placement (build exactly one branch, per D-PT-2)

- [x] F-A (option A, in-API). **Not built:** the owner chose B on 17-11-26 (D-PT-2). `api/main.py` is not edited, and the report records this branch as not built.
- [x] F-B (option B, separate process; chosen 17-11-26) - scripts built + dry-run; registration owner-deferred to post-merge (O-18). Files:
  - `deploy/pair-trading/start-pair-collector.ps1` launches `python -m api.data.pair_trading.collector` the way `deploy/start-collector.ps1` launches the attention collector: it dot-sources `..\_common.ps1`, sets `SCREENER_CACHE_ROOT` from the config as the API does (so `/collection` reads the same heartbeat and ledger), sets `PAIR_TRADING_COLLECTOR=1` for its own process only, has `-DryRun`, logs the exit code, and carries the `UNRUN` header line until the owner has run it.
  - `register-collector-task.ps1` registers its own Windows scheduled task with an at-logon trigger and the settings of `deploy/register-tasks.ps1` (interactive user, no elevation, 3 restarts 1 minute apart, no time limit), with `-DryRun`. The worker writes it and does **not** run it.
  - `README-collector.md` covers start, stop, the heartbeat location, one collector per PC (the lock and the ledger are per cache root, so a collector started from another checkout with another cache root is not seen), and what a gap after downtime looks like.

  `api/main.py` is not edited. Tests: `main()` runs one tick with an injected clock and exits cleanly on stop; with the flag off it returns 2 and writes no heartbeat; with the lock held it returns 3; `test_collector_deploy.py` reads both scripts as text and asserts the flag line, the cache-root line, `-DryRun`, the at-logon trigger and that no key or secret name appears. **HARD STOP (owner):** the owner registers the scheduled task (the owner may run the launcher by hand for H3 before that); the report records the date. The proposed text for `deploy/README.md` goes to the Master Planner.
- [x] F2. Run the touched test files - green.

### Step G - `/collection` and the status-panel block

- [x] G1. `api/models/pair_trading/collection.py`, `api/analytics/pair_trading/collection.py`, `api/routers/pair_trading/collection.py`: `GET /api/pair-trading/collection` from the store, the ledger snapshot and the heartbeat only (no provider call): per source and interval coins covered, first and last bar, gap count; conversion coverage per quote and interval; last sweep; budget share, use and halt per host; collector state (`running`, `not-running`, `not-started`) with placement and last tick; `sources`, `generated_at`. Every figure that can be missing is `Sourced`.
- [x] G2. `api/routers/pair_trading/__init__.py`: one import and one include. Gate lists in `no_verdict.py` and `test_no_verdict_contract.py`: this phase's models and seeded request. The same commit updates the transferred assertion `test_universe_router.py::test_only_three_pair_trading_paths_exist` (R-1) to the Phase 01 paths plus `/collection`.
- [x] G3. Tests `test_collection_router.py`: shapes; a source with no bars reads `not-collected-yet`, not zero; a halted host is shown with its time; a stopped collector reads `not-running` with the last tick; a failed source reads `source-unavailable` with `unavailable_since` and the last good bar time while other sources are unaffected; conversion coverage shows the quote with a missing conversion bar; the path list under `/api/pair-trading/` is the Phase 01 paths plus `/collection`.
- [x] G4. Web: `web/lib/types/pair-trading/collection.ts`, `web/lib/api/pair-trading/collection.ts`, `web/components/pair-trading/status/CollectionStatus.tsx`, mounted by one line in `SectionStatus.tsx`. It shows per source the intervals, coverage counts, newest bar age, gap count, conversion coverage per quote, budget use against the share, and the collector state. It is a block in the status panel: no page, no tab, no link in `views.ts`. The web app computes nothing.
- [x] G5. Vitest: render branches (collected, `not-collected-yet`, stale, source unavailable since, host halted, collector not running, conversion unavailable for a quote, API error keeps the last data with a dated note); rendered-copy check against the forbidden word list; mutation-check each distinct branch once.
- [x] G6. Run the touched API tests, `pnpm --filter web test` for the touched files, then `pnpm --filter web exec tsc --noEmit --incremental false` - green.

### Step H - Seeder, owner-PC probe and full gates

- [x] H1. `api/scripts/pair_trading_seed/collection.py` (`seed(today) -> dict`, `check(facts) -> list[str]`), one explicit call added to `seed_e2e_pair_trading.py`. It writes through `write_bars`: bars at all four fetched intervals for the Phase 01 fixture coins quoted in USD, USDT and USDC and for the BTC reference series; conversion series for USDT and USDC that differ from 1 and move; one missing conversion bar; one coin with a two-bar gap; one verified coin with no bars; a ledger snapshot and a heartbeat. `check()` fails naming any missing state. Test `test_seed_collection.py` proves `check()` fails when a designed state is removed.
- [x] H2. Owner runs `pair_trading_probe_bars.py` on the PC for each approved bar and conversion source; the report path, the measured history depths and the used weight are recorded.
- [x] H3. Owner-PC collection probe: the collector runs for at least one full hour on the real approved sources in the chosen placement. Recorded: weight used per host against the share (peak rolling minute), bars written per interval, `/collection` output, one US-dollar read for a USDT coin and a USDC coin with the conversion bar shown, and that no file under `cache/ohlcv/` or `cache/perp/` changed.
- [x] H4. Full gates once (Exit Gate). The E2E assertion that the status panel shows the collection block is carried by Phase 03 (which holds `pair-trading-screen.spec.ts` next); this phase's Playwright run is regression only.

---

## Acceptance Criteria

| ID | Criterion | Proven by |
|---|---|---|
| P02-1 (C-10) | A full sweep, and a simulated day of sweeps with backfill, stay inside the approved share of every host; a 429 or 418 halts that host for every ledger caller | venue-budget scenario: `test_budget.py`, `test_budget_processes.py`, `test_collector.py`; owner-PC probe H3 |
| P02-2 (enables AC-4..AC-8, AC-18) | Bars for 1m, 15m, 1h, 1d are stored per series and read back exactly; 5m and 4h exist only where every constituent exists | bar-store round-trip scenario: `test_bar_store.py`, `test_bar_derive.py` |
| P02-3 (SPEC outcome 39, C-3) | A source gap is reported with its real start and end and is never filled, carried, interpolated or completed from another venue | bar-gap scenario: `test_bar_store.py`, `test_collector.py` restart case |
| P02-4 (REF 8.6) | US-dollar values equal hand-computed values with a moving conversion rate for USDT and USDC coins; a USD coin has factor 1; no peg is assumed | usd-conversion golden-value scenario: `test_usd_conversion.py` |
| P02-5 (REF 8.6) | A missing conversion bar reads "conversion unavailable" for that bar only, and no nearby rate is used | conversion-unavailable scenario: `test_usd_conversion.py` |
| P02-6 (C-12) | No request is made to an unapproved source; vendor fields outside the allow-list never reach disk | `test_bars_*.py`, `test_fx_*.py` |
| P02-7 (AC-3 carried) | A thousand-unit market is stored per one coin; an unverified market is never collected | `test_bars_*.py`, `test_collector.py` |
| P02-8 (part of AC-20) | With a bar source or the conversion source failed or stale, `/collection` and the status panel mark that source with its time, keep the last good data dated, and other sources are unaffected | collection source-failure-and-staleness scenario: `test_collection_router.py`, `test_bar_store_states.py`, vitest |
| P02-9 (D-PT-2) | The collector core runs as its own process through `main()`; with `PAIR_TRADING_COLLECTOR` not exactly `1` nothing starts; a second instance on the same cache root is refused | `test_collector.py`, `test_collector_heartbeat.py`, `test_collector_deploy.py`; owner-registered logon task (Hybrid) |
| P02-10 (D-PT-4) | Retention removes only bars older than the approved period | `test_bar_store_retention.py` |
| P02-11 (job list) | A job added by one line in `collector_jobs.py` runs without any edit to `collector.py` | `test_collector.py` extra-job case |
| P02-12 (part of AC-19) | No verdict field, value or wording in `/collection` or the collection block | `test_no_verdict_contract.py` with this phase's lists; vitest rendered-copy check |
| P02-13 (C-9, Out Of Scope) | The screener's bar files, `cache.Timeframe`, `/pairs` and the perp cache are unchanged | `git diff --stat` gate; probe H3 file check |
| P02-14 (real data) | Real bars and real conversion bars from approved sources are in the store on the owner's PC | probes H2 and H3 (Hybrid) |
| P02-15 (AC-3 carried; REF 5 rules 9-12) | Identity probe v2 reads per-exchange tickers with paging, sets the Hyperliquid quote from the venue page, covers every eligible coin, and verifies perps only by rules 9 and 10. The owner approved its differences before any bar is collected | `test_identity_probe.py`, `Evidence` model test, `tsc`; owner-PC re-run and difference approval 0.10f (Hybrid) |
| P02-16 (P-PT-FX) | The conversion market per quote follows the measured 1m fill share (90% threshold); no Kraken call happens without an approved share | `test_probe_bars.py`; owner-PC D0 report (Hybrid) |

---

## Exit Gate

Run once, after the last edit, from the repo root (RT4):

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

cd web && SCREENER_REFRESH_WORKER=0 pnpm test:e2e -- pair-trading-screen pairs
# Expected: both spec files pass unmodified (regression only)

git diff --stat <base>..HEAD -- api/main.py api/data/ccxt_adapter.py api/data/cache.py api/data/freshness.py api/data/refresh_worker.py api/routers/pairs.py web/app/pairs web/e2e/pairs.spec.ts api/analytics/attention api/data/attention api/data/perp api/scripts/collect_perp.py deploy/start-collector.ps1 deploy/register-tasks.ps1 deploy/README.md api/pyproject.toml api/uv.lock web/package.json .github
# Expected: empty
```

- All checklist items checked, Step F-B built and F-A recorded as not built (D-PT-2 = B).
- D-PT-2, D-PT-4, P-PT-INV, P-PT-FX, D-PT-PERP and each source approval recorded in the report with dates (all 2026-11-17), the Step 0.10f difference approval and the Step D0 result included.
- Owner-PC probes H2 and H3 recorded: peak weight per host below the share, real bars and real conversion bars present, a USDT coin and a USDC coin readable in US dollars.
- Regression: Phase 01 gates, `/pairs` E2E and the screener tests pass. The only Phase 01 test lines changed are the four assertions transferred under R-1, each changed in the step that changes its data (0.10f and C5a, D1, G2).
- Independent tester re-ran the gates; the owner confirmed the collection block on the PC (User Confirmation).
- Phase report written to the report destination above.

What green proves: collection inside the approved share, an honest store, and the conversion rule. What it does not prove: any chart, return, ratio or activity figure; that callers outside the ledger stay within their own use.

---

## Blockers That Would Justify BLOCKED Status

- Phase 01 not VERIFIED, the validate-contract still a placeholder, or no "ENTER EXECUTE MODE" from the owner.
- D-PT-2, D-PT-4 or P-PT-INV unanswered (all answered 17-11-26).
- P-PT-FX: no conversion source validated and approved for a non-USD quote in use. Bitstamp is approved (17-11-26) and validated per quote only by the Step D0 result. A quote that falls to Kraken stays without conversion until the owner approves a share for `api.kraken.com`. Native bars can be collected meanwhile, every US-dollar figure reads "conversion unavailable", and the phase stays below VERIFIED. A conversion source that lacks a needed interval is reported to the owner the same way.
- Step 0.10f not approved by the owner: the bar series list would rest on the old registry (31 coins without a market, wrong Hyperliquid quotes), so Steps A-H do not start.
- No bar source approved, or an approved source whose measured weight cannot fit the share for the eligible count.
- The owner has not reviewed the `references` rows in `identity.json` (Step C5): conversion and the BTC reference stay `identity-unverified`.
- The inventory shows the share cannot be set safely because a caller outside this checkout is unknown and the owner cannot state it.
- A needed edit falls outside the Phase 02 registry rows, or would change a forbidden file.
- An existing guard test, `pairs.spec.ts` or a Phase 01 gate fails because of this phase's change.

---

## Phase Loop Progress

Orchestrator reads this before deciding which subagent to spawn next. The canonical 7-step inner loop
`R → I → P → PVL → E → EVL → UP` SKIPS SPEC (SPEC ran once in the outer program loop).

- [x] 1. RESEARCH — research-agent: Step 0 done; Phase 01 report read; test context loaded; plan drift checked; inventory and candidate findings shown to the owner. Done 17-11-26 (P02Research, Opus): Step 0.1-0.8 in [Research Findings](#research-findings-17-11-26); showing them to the owner is item 0.9, drafted for Main.
- [x] 2. INNOVATE — innovate-agent: approach confirmed against the contracts REF (derive at read or write, partition layout); Decision Summary written. Done 17-11-26: [Decision Summary](#decision-summary-innovate-17-11-26) I-1 to I-7.
- [x] 3. PLAN-SUPPLEMENT — plan-agent: this plan updated with the bar-source order, the approved shares, the chosen Step F branch and the approved source list; Inner Loop Refresh Note if sections changed (or "n/a — research clean"). Done 17-11-26 with proposals; the owner's answers of 17-11-26 are recorded (Decision Summary O-1 to O-9; Step F-B chosen; shares and sources approved; Step 0.10 added as the first EXECUTE step).
- [x] 4. PVL — vc-validate-agent: full V1-V7; validate-contract written per `.claude/skills/vc-validate-findings/references/example-validate-output.md` (Status / Gate / Plan updates applied / Execute-agent instructions / Test gates / High-risk pack / Backlog artifacts / Known gaps / Accepted by); then STOP for the owner. Done 18-11-26 (P02Validate, Opus): Gate CONDITIONAL, P1-P14 applied, conditions R-1 to R-3 for Main, see [Validate Contract](#validate-contract).
- [x] 5. EXECUTE — only after the owner's "ENTER EXECUTE MODE" for Phase 02; all checklist items done; per-step test gates green. Done 19-21-11-26 (P02Execute, Opus): Steps 0.10, A-H, review and preview fixes; code final `1cab2dac`.
- [x] 6. EVL — independent tester: all gates green; regression checked; EVL HANDOFF SUMMARY written. Done 20-21-11-26 (P02EVL): first EVL PASS_WITH_CONCERNS, EVL delta runs 1-4, closing verdict PASS at `1cab2dac`.
- [x] 7. UPDATE PROCESS — phase report written, umbrella state updated, commit done; then STOP for the owner. Done 21-11-26: `phase-02-collection_REPORT_16-11-26.md`; owner User Confirmation 2026-11-21; commit by Main.

**Validate-contract required before execute.** If step 4 (PVL) is unchecked or `## Validate Contract`
reads "(placeholder — vc-validate-agent writes this section before EXECUTE)", the orchestrator must
spawn vc-validate-agent first. A partial contract missing Plan updates applied / Execute-agent
instructions / Test gates is treated as a placeholder. This program is supervised: a written contract
is still not permission to execute.

---

## Touchpoints

- Created: the Phase 02 rows of `phase-blast-radius-registry.md` (listed under Blast Radius above). The caller inventory lives in this plan ([P-PT-INV](#p-pt-inv-caller-inventory-step-03)); no separate inventory file.
- Edited by transfer, own lines only: `api/routers/pair_trading/__init__.py`, `api/scripts/seed_e2e_pair_trading.py`, `api/data/pair_trading/sources.json`, `api/tests/pair_trading/no_verdict.py`, `test_no_verdict_contract.py`, `web/components/pair-trading/status/SectionStatus.tsx`; for Step 0.10, `api/scripts/pair_trading_identity_probe.py`, `test_identity_probe.py`, `fixtures/identity/probe/**`, the `coins` block of `identity.json`, and one value in `api/models/pair_trading/universe.py` and `web/lib/types/pair-trading/universe.ts`. `api/main.py` is not edited.
- Edited by transfer under R-1 (assertion lines only, once Main records the transfer): `api/tests/pair_trading/test_identity.py::test_committed_registry_is_the_owner_reviewed_probe_proposal`, `test_sources_gate.py::test_real_file_rows_pending_except_probe_and_internal`, `test_universe_router.py::test_only_three_pair_trading_paths_exist` and `::test_section_without_a_snapshot_reads_missing_count_and_parity_false`.
- Read only: `api/data/cache.py` helpers, `api/data/attention_collector.py`, `deploy/start-collector.ps1`, `api/data/ccxt_adapter.py`, `api/data/attention/spot_volume.py`, `exchange_volume.py`, the perp plan, `api/data/pair_trading/identity.py`, `sources.py`, `api/models/pair_trading/common.py`.
- External hosts (only after approval): `api.binance.com`, `api.bybit.com`, `www.bitstamp.net` (approved 17-11-26); `api.kraken.com` only per Step D0 with an approved share; for Step 0.10 the five Phase 01 probe hosts.

---

## Public Contracts

- New: `GET /api/pair-trading/collection`; `bar_store.read_bars`, `read_usd_bars`, `primary_series`, `coverage` (REF 8.3), accepting the reference ids `usdt-usd`, `usdc-usd`, `btc-reference`; `budget.acquire`, `report`, `snapshot`, `load_shares` (REF 9) and the reviewed share file `budget_shares.json`; the collector `Job` type and the explicit job list `collector_jobs.py`; cache subtrees `cache/pair_trading/bars/`, `_budget/`, `_collector/`, `probe_bars/`; flag `PAIR_TRADING_COLLECTOR`; the launcher `deploy/pair-trading/start-pair-collector.ps1` and its logon task (option B, chosen 17-11-26); the evidence method value `price-consistency` (REF 5 rule 10).
- Unchanged: every existing route, response and env name; `cache.Timeframe`, `cache/ohlcv/**`, `RETAIN_BARS`; the screener's refresh worker; `/pairs`; the attention collector and its launcher; the perp lane's files and cache.
- Compatibility rule for later phases: readers call `read_usd_bars` for every comparative figure and never divide prices of different quotes; adapters that call a venue host (Phases 04, 05, 06) call `sources.permits` then `budget.acquire` before any request; a later phase that calls a host without a row adds that row to `budget_shares.json` (its own inventory and the owner's approval first) and never edits `budget.py`; Phase 04 adds its job only by one line in `collector_jobs.py`.

---

## Verification Evidence

| Gate / Scenario | Strategy | Proves SPEC criterion |
|---|---|---|
| venue-budget scenario: `test_budget.py`, `test_budget_processes.py`, `test_collector.py` simulated day (fake clock) | Fully-Automated | C-10 (pacing inside free limits); enables AC-4..AC-8, AC-18 |
| bar-store round-trip scenario: `test_bar_store.py` write then read across Parquet and DuckDB; `test_bar_derive.py` hand-computed 5m and 4h | Fully-Automated | enables AC-4, AC-6, AC-18 (values read back from the store) |
| bar-gap scenario: gap start and end reported, nothing filled; restart leaves a gap | Fully-Automated | enables AC-5, AC-6; C-3, C-8 |
| usd-conversion golden-value scenario: `test_usd_conversion.py` (USD, USDT, USDC coins, moving rate) | Fully-Automated | enables AC-4, AC-7, AC-13, AC-18 (US-dollar figures) |
| conversion-unavailable scenario: missing conversion bar, no substitute rate | Fully-Automated | part of AC-20; C-3 |
| collection source-failure-and-staleness scenario: `test_collection_router.py`, `test_bar_store_states.py`, vitest branches | Fully-Automated | part of AC-20 (this phase's sources) |
| `test_bars_*.py`, `test_fx_*.py`: no client for an unapproved source, allow-list projection, per-coin unit | Fully-Automated | C-12; AC-3 carried |
| Identity probe v2: `test_identity_probe.py` (paging, per-exchange mapping, Hyperliquid quote, coin set, rules 9 and 10), `Evidence` model test, `tsc`; owner-PC re-run with the difference approval (0.10f) | Fully-Automated + Hybrid | AC-3 carried; REF 5 rules 9-12 |
| Conversion fill probe: `test_probe_bars.py` (90% threshold, no store write); owner-PC D0 report | Fully-Automated + Hybrid | REF 8.6 (P-PT-FX) |
| `test_no_verdict_contract.py` with this phase's models and request + vitest rendered-copy check + three existing guards | Fully-Automated | part of AC-19 |
| Owner-PC `pair_trading_probe_bars.py` reports and the one-hour collection probe (peak weight below share, real bars and conversion bars) | Hybrid | C-10, C-12 on real sources; real-data requirement for VERIFIED |
| `git diff --stat` on forbidden paths empty; `pairs.spec.ts` unchanged and green | Fully-Automated | AC-1 regression; SPEC Out Of Scope |

Manual test for the owner after EVL: open `/pair-trading`, open the status panel, read the collection block (each source's newest bar age, gap count, conversion coverage, budget use against the share, collector state), then stop the collector for a few minutes and start it. For Binance and Bybit series the missed minutes come back from the same exchange once backfill has run (decision I-3); a span the exchange no longer serves stays a gap; no bar is ever copied from another exchange.

---

## Test Infra Improvement Notes

(none identified yet)

---

## Resume and Execution Handoff

- Selected plan file path: `process/features/pair-trading/active/pair-trading_16-11-26/phase-02-collection_PLAN_16-11-26.md`
- Last completed step: UPDATE PROCESS (inner loop step 7, 21-11-26) and owner User Confirmation 2026-11-21; status ✅ VERIFIED. Report: `process/features/pair-trading/active/pair-trading_16-11-26/phase-02-collection_REPORT_16-11-26.md`
- Validate-contract status: written 18-11-26 (inner-pvl: phase-02), Gate CONDITIONAL; conditions R-1 to R-3 and the baseline met before EXECUTE
- Supporting context files loaded: the umbrella plan; `pair-trading-contracts_REF_16-11-26.md` (sections 1, 3, 5, 6, 8, 8.6, 9); `phase-blast-radius-registry.md`; the Phase 01 report; `process/context/data-sources/all-data-sources.md` (provider rows); the perp plan (read only); the documentation pages listed under Research Findings
- Execute anchor: `process/features/pair-trading/active/pair-trading_16-11-26/phase-02-collection_PLAN_16-11-26.md`
- Supporting phase files: `process/features/pair-trading/active/pair-trading_16-11-26/pair-trading-contracts_REF_16-11-26.md`, `process/features/pair-trading/active/pair-trading_16-11-26/phase-blast-radius-registry.md`, `process/features/pair-trading/active/pair-trading_16-11-26/pair-trading-umbrella_PLAN_16-11-26.md`
- Contract changes: CR-PT-02-1 (`collector_jobs.py`) and CR-PT-02-2 (`identity.json` `references` block) accepted by the contract owner on 16-11-26. CR-05-1 resolved 17-11-26 (host shares in the shared file `budget_shares.json`, created by this phase, read by `budget.py`). CR-PT-02-3 (perp identity rule, evidence method `price-consistency`) and CR-PT-02-4 (Hyperliquid quote, identity probe v2 with its transfers) resolved 17-11-26. None open.
- Next step: Phase 02 is closed (✅ VERIFIED 2026-11-21). Next phase (owner decision 2026-11-21): Phase 03 - Screen (`phase-03-screen_PLAN_16-11-26.md`), on a branch from Phase 02's head; it starts with a mockup of the Screen and Pair views for the owner, then RESEARCH, PLAN-SUPPLEMENT and PVL. Phase 03's baseline may reuse Phase 02's EVL numbers (`api`/`deploy` unchanged since `bc1c6660`, `web` since `1cab2dac`). Phase 06 Stage 1 follows Phase 03, from Phase 03's head. After the merge the owner copies the pilot cache data and registers the collector task (O-18; backlog B-h).

---

## Validate Contract

Status: CONDITIONAL
Date: 18-11-26
date: 2026-11-18
generated-by: inner-pvl: phase-02

**TL;DR:** The plan is sound and, after fourteen fixes applied above (P1-P14), executable, with one exception it cannot fix itself: this phase's own data and route changes break four Phase 01 test assertions that the registry does not give to Phase 02, and its seed test has no registry row. Main records three registry and REF items (R-1 to R-3) and the fresh baseline; then the conditions are met and no re-validation is needed if the items are recorded as worded below. The probe v2 owner stop (0.10f), the Bitstamp fill probe and Kraken gate (D0), the ledger, the separate collector with its owner-registered logon task, the bar store and the conversion rule were checked against the current source and are executable as written.

### V1 pre-check (18-11-26)

- Tier-0 restatement: validating `phase-02-collection_PLAN_16-11-26.md` (Phase 02 - Venue Budget, Bar Collection and US-Dollar Conversion) of the pair-trading program, inner loop step 4, against the worktree `C:/Users/jamir/Documents/my_site-pair-trading` (branch `claude/pair-trading-p02-collection`, HEAD `f2df7928`), REF sections 2, 3, 5 (rules 9-12), 6, 8, 8.2, 8.6, 9, 10, 14, the registry's Phase 02 rows and SPEC AC-4 to AC-8, AC-18, AC-20.
- `V1 RE-VALIDATE TRIGGERED: Inner Loop Refresh Note dated 17-11-26 is newer than existing contract` (the prior section was a placeholder, so no `supersedes:`).
- `validate-plan-artifact.mjs` on this plan: 0 failures, 0 warnings. Dependency: Phase 01 ✅ VERIFIED (registry); no Phase Ordering dependency is BLOCKED. Umbrella has `## Stable Program Goal`, so BRANCH B: no Autonomous Goal Block in this plan.
- Paths: every EXISTING path named in the Overview, Touchpoints and Step 0.10 resolves (`sources.py` `permits`/`gated_client`/`record_status`, `identity.py`, `universe.py :: load(today)`, `pair_trading_identity_probe.py`, `api/tests/pair_trading/conftest.py`, `deploy/start-collector.ps1`, `deploy/register-tasks.ps1`, `SectionStatus.tsx`, `web/lib/api/pair-trading/client.ts`). New paths are in the Phase 02 registry rows except `test_seed_collection.py` (R-2).
- Mode: Deep (phase program; new long-running process). V2 ran sequentially inside one Opus worker (subagent spawning is disabled in this session): the four Layer 1 dimensions and one Layer 2 pass per plan step, each answering the four questions; `vc-security` STRIDE pass inline.

### Parallel strategy

Choice: sequential. Signals 5/7 (S2 store schema and `/collection`, S3, S4 phase program, S6 new process and new external hosts, S7 about 40 files); dominant: S6. Agent count: 1 EXECUTE agent per loop step (Opus), then 1 independent EVL tester. The build is a strict chain (ledger, store, conversion, adapters, collector, endpoint, web) with six owner stops between steps; parallel writers would meet in `collector.py` and `sources.json`. Cost guard not triggered.

### Layer 1 dimension findings

Dimension findings:
- Infra fit: CONCERN, fixed — D0 called `permits("bitstamp-spot")` before D1 created that row (P5); A1 had a one-minute window for hosts with 5 s and 600 s limits (P2); no lock package is installed and `api/pyproject.toml` is forbidden (P2, standard-library lock); the launcher had no cache-root rule, so the API could read another heartbeat and ledger than the collector writes (P11). The ledger and the single-instance lock are per cache root (known gap K3).
- Test coverage: FAIL, fixed in plan, condition R-1/R-2 for Main — four Phase 01 assertions break deterministically: `test_identity.py` pins 73 coins, `references == {}` and 122 verified rows (broken by 0.10f and C5a); `test_sources_gate.py` pins the approved set and `binance-spot` pending (broken by D1); `test_universe_router.py` pins exactly three paths (broken by G2) and all bar-family rows `not-approved` on the real source file copy (broken by D1). The plan said "Phase 01 gates pass unchanged". `test_seed_collection.py` (H1) matches no Phase 02 registry glob. Probe v2 lacked a tested way to turn the owner's approval into `identity.json` content (P7).
- Breaking changes: CONCERN, fixed — a conversion row with family `bars` would add a price column per coin to `/universe`, the coin list and the E2E page (`PRICE_FAMILY == "bars"`); P5 sets family `conversion` (R-3 for the REF). `/section` gains the `bitstamp-spot` and `kraken-spot` rows (additive). `/collection` is the only new route. `api/main.py` untouched (D-PT-2 B).
- Security surface: PASS — `vc-security` STRIDE inline: no secret or key (all three hosts keyless public endpoints); spoofing and elevation: the logon task is registered only by the owner, no elevation; tampering: `identity.json` changes only through the owner-approved difference list, the probe never writes it; information disclosure: none, the D0 report keeps no price values, `retain_raw` false; denial of service against the owner's IP (exchange bans): ledger shares, 429/403/418 halts (P3), probes stop at the first 429; tests cannot reach the network (`conftest._block_external_network` unless `-m integration`, deselected by `addopts`).

### Layer 2 per-section feasibility

| Section | Status | Mechanical feasibility | Gaps / conflicts | Highest-risk edit + mitigation |
|---|---|---|---|---|
| 0.10 probe v2 | CONCERN, fixed | `_client` checks the host against the row and `gated_client("collect")`; every new endpoint is on a host its probe row lists; `universe.load(today)` gives the eligible list; `Evidence.method` is one `Literal` and one TS union, no exhaustive switch elsewhere (grep) | no tested difference list or apply path (P7); the committed-registry test breaks (R-1); a universe row without a CoinGecko id cannot get an entry (E4) | writing `identity.json` from the approval: pure `apply_approved`, `load_registry()` check, own commit |
| A ledger | FAIL, fixed | new files only | window length per host (P2), Bybit 403 and back-off lengths missing (P3), no lock library (P2) | cross-process count: A4 with real processes on a temp cache root (E5) |
| B store | CONCERN | new files; `cache._atomic_to_parquet` and `cache._connect` exist for import | `BarSeries`, `UsdBarSeries`, `SeriesCoverage` have no home (E6); staleness of a 1d series (E7); Windows replace while a reader holds the file (E8) | the per-day/month/year split: write only the files a batch touches; round-trip test across the Parquet and DuckDB boundary |
| C conversion | PASS (condition R-1) | `Market.quote` accepts `USD` for the `usdtusd` and `usdcusd` rows; `identity._validate` needs `bitstamp-spot` in `sources.json` before a `references` row names it (ordered by P5) | C5a breaks `references == {}` in the Phase 01 test (R-1) | a nearby-rate substitution: the earlier-bar and later-bar tests in C4 |
| D adapters and probes | FAIL, fixed | new files; `permits`, `record_status`, `to_coin_units` exist | D0 before D1 (P5); conversion family (P5); D0 is an owner run (P6); the report must hold no prices (P6) | the first Bitstamp call: only through `--fx-fill`, the ledger and `permits` |
| E collector | CONCERN, fixed | new files | option-A wrappers would be dead code (P1); flag and exit codes (P1); lock and state rule (P10); `record_status` per sweep (E7) | backfill starving sweeps: simulated day in E5 |
| F placement | CONCERN, fixed | `deploy/pair-trading/` is new; the deploy shape tests glob only `deploy/*.ps1` | launcher cache root, `-DryRun`, `UNRUN`, settings of `register-tasks.ps1`, shape test (P11) | registering the task: owner HARD STOP, never run by the worker |
| G `/collection` and web | CONCERN, fixed | `__init__.py` include pattern exists; `SectionStatus` takes an injected fetch | paths assertion (R-1, P12); Phase 01 `SectionShell.test.tsx` renders `SectionStatus` without a collection fetch (E11) | mounting the block: optional `fetchCollection` passed through, failure branch catches |
| H seeder and gates | PASS (condition R-2) | `seed_e2e_pair_trading.py` takes one call | `test_seed_collection.py` needs a registry row (R-2) | none beyond the regression run |

Totals: 3 FAILs (all fixed in plan text) / 7 CONCERNs (fixed in plan or bound by execute-agent instructions) / 3 PASS. Net gate: CONDITIONAL, because R-1 to R-3 sit in files this phase does not own.

### Plan updates applied

- [x] P1 E1: `start_from_env` / `stop_worker` removed (option A not built); `main()` flag exactly `1`, exit codes 0/2/3/4 as the attention collector.
- [x] P2 A1: rolling window per host from `window_seconds`; injectable clock and sleep; standard-library lock.
- [x] P3 A2: Bybit/Binance 403 halt; back-off 429 60 s, 403 600 s, 418 3,600 s doubling to 3 days.
- [x] P4 A3: tests for the per-host windows, 403 and a repeated 418.
- [x] P5 Step D order D1, D0, D2-D6; D1 `bitstamp-spot` new row and `kraken-spot` with family `conversion`, never `bars`; R-1 assertion updates in the D1 commit.
- [x] P6 D0: the owner runs it; the executor stops and resumes D3 and C5a only with the report; the report holds counts, timestamps and request counts only; test asserts no price or volume value.
- [x] P7 0.10e/0.10f: `differences()` and pure `apply_approved()` with tests; the executor writes the approved result once, checks `load_registry()`, updates the R-1 assertion in the same commit.
- [x] P8 Entry Gate: placeholder line replaced; R-1 to R-3 and the fresh baseline (Phase 01 added 117 pytest and 60 vitest) required before EXECUTE.
- [x] P9 E3: single-instance lock file with pid takeover; state rule `not-started` / `not-running` / `running`.
- [x] P10 P02-9 restated for the separate process (flag, lock, deploy shape test, owner-registered task).
- [x] P11 F-B: launcher sets `SCREENER_CACHE_ROOT` from config and the flag for itself, `-DryRun`, `UNRUN`; registration script mirrors `register-tasks.ps1` settings with `-DryRun`; README covers one collector per PC; `test_collector_deploy.py`; owner HARD STOP for registration.
- [x] P12 G2: R-1 paths assertion updated in the G2 commit.
- [x] P13 Exit Gate: `git diff --stat` list adds `api/main.py`, `web/e2e/pairs.spec.ts`, the perp files, `deploy/README.md`, `api/pyproject.toml`, `api/uv.lock`, `web/package.json`; regression line names the four R-1 assertions as the only Phase 01 test lines changed.
- [x] P14 Status lines, model line (Opus for every step), Touchpoints, Phase Loop Progress step 4, Resume handoff.

### Conditions for Main (registry and REF; this phase does not edit those files)

- R-1 (registry, Phase 02 rows "by transfer", assertion lines only): `api/tests/pair_trading/test_identity.py::test_committed_registry_is_the_owner_reviewed_probe_proposal` (changed at 0.10f and C5a); `test_sources_gate.py::test_real_file_rows_pending_except_probe_and_internal` (changed at D1; Phase 06 Stage 1's `coingecko-supply` approval breaks the same assertion, so Main routes both lanes' lines, or makes this assertion a shared entry); `test_universe_router.py::test_only_three_pair_trading_paths_exist` (changed at G2; every later phase that adds a module breaks it again, so a shared-entry row with "each phase adds its own path" is the lasting form); `test_universe_router.py::test_section_without_a_snapshot_reads_missing_count_and_parity_false`, its bar-family state line (changed at D1).
- R-2 (registry, Phase 02 rows): add `api/tests/pair_trading/test_seed_collection.py`. Optional in the same edit: name `web/components/pair-trading/__tests__/CollectionStatus.test.tsx` as the "vitest for these" path.
- R-3 (REF 6): the conversion rows `bitstamp-spot` and `kraken-spot` have family `conversion` (not `bars`, which drives the coin-list price columns). Optional: record the P3 back-off lengths in REF 9 next to the Bybit 403 sentence.

### Execute-agent instructions

Stop conditions (stop, report, do not work around):
- S1. R-1, R-2 or R-3 not recorded, or no saved baseline for the EXECUTE base commit: do not start Step 0.10.
- S2. 0.10f: no item of Steps A-H before the owner's difference approval is recorded and committed.
- S3. D0: after building and testing `--fx-fill`, stop until the owner's run report exists; a quote under 90%: stop before any `api.kraken.com` call until the owner approves its share, its `budget_shares.json` row is added and `kraken-spot` is approved.
- S4. C5/C5a: the `references` rows are used only after the owner has reviewed them.
- S5. F-B: never run `register-collector-task.ps1` or `Register-ScheduledTask`; the owner registers.
- S6. Any needed edit outside the Phase 02 rows (after R-1 and R-2), or to a forbidden file: stop and ask Main (registry rule 3).

Instructions:
- E1. Entry: confirm R-1 to R-3 in the registry and REF and the baseline numbers in the phase report before Step 0.10.
- E2. 0.10a: one exchange per request unless the documentation read at that step allows a list; with the 15 s pause expect about 150 CoinGecko requests, about 40 minutes; state the count in the report.
- E3. 0.10d: read each venue's all-symbol endpoints in one burst inside one UTC minute (Binance `premiumIndex` without `symbol` and spot `ticker/price` without `symbol`; Bybit tickers by category; Hyperliquid `metaAndAssetCtxs` once), recording each read time; if a pair of reads crosses a minute boundary, re-read both once, else flag the row. The exchange-name mapping for constituents and index components (`binance` to `binance-spot`, `bybit` to `bybit-spot`, case-insensitive) is one constant checked against the recorded fixtures; any other exchange name never verifies a row. Re-read the documented weights at that step.
- E4. 0.10c: a universe row without a CoinGecko id (`reference` override) gets no proposed entry; the report names it.
- E5. Step A: the ledger path comes from `cache.CACHE_ROOT` at call time. In A4, child processes get `SCREENER_CACHE_ROOT` pointing at the test's temp root and a small share (for example 20 per 2 s) so the test is fast and never touches the real cache (`_real_files_untouched` checks it).
- E6. Step B: `BarSeries`, `UsdBarSeries` and `SeriesCoverage` are dataclasses in `bar_store.py` (`common.py` is frozen); response models live in `api/models/pair_trading/collection.py`. `write_bars` takes `now` for the completed-bar check. Reads go through `cache._connect()`, writes through `cache._atomic_to_parquet` (imported, never edited).
- E7. `stale` for a series comes from its source's last successful sweep (`sources.record_status`, called once per source per sweep by the collector) against `stale_after_seconds`, never from the age of a 1d bar.
- E8. A `PermissionError` from `os.replace` (Windows, a reader holds the file) is that series' error for the sweep; the next sweep or backfill writes it; one `test_collector.py` case with a patched replace.
- E9. Adapters take `ledger` and `client_factory` keyword arguments (defaults: the `budget` module and an `httpx.Client` factory) so tests inject fakes; only the Binance adapter passes `used_weight_header`.
- E10. D0 first-bar check: request from a fixed early `start`; if the response ignores `start`, record "not determinable" and do not page further back. About 30 requests in total, inside the 600 per 600 s share.
- E11. G4: `CollectionStatus` takes `fetchData`; `SectionStatus` gains an optional `fetchCollection` prop passed through; the Phase 01 `SectionShell.test.tsx` must pass unchanged, so the block catches a failed fetch without an unhandled rejection. Vitest file `web/components/pair-trading/__tests__/CollectionStatus.test.tsx`.
- E12. D0, D5, H2 and H3 run from the same checkout and cache root as the collector, so they share one ledger; H3 records that only one collector ran.
- E13. Commits: the 0.10f `identity.json` change on its own; nothing from the real cache is committed; untracked files that are not this phase's (for example `web/e2e/.pair-trading-manifest.json` until the seeder regenerates it) are never staged by hand.

### Test gates

Baseline: the EXECUTE base commit (HEAD `f2df7928` or its successor), recorded by Main before EXECUTE: `uv run --project api pytest api/tests/pair_trading -q`, `UV_FROZEN=1 uv run --project api pytest api/ -q`, `pnpm --filter web test`, `pnpm --filter web exec tsc --noEmit --incremental false`, `cd web && pnpm build:islands`, `cd web && SCREENER_REFRESH_WORKER=0 pnpm test:e2e -- pair-trading-screen pairs`. Expected about 4,022 pytest passed (3,905 + 117) and about 702 vitest tests (642 + 60) [INFERENCE: Phase 01 baseline plus its added tests]; the recorded numbers govern. Every suite-wide gate reads "no failure beyond baseline".

| criterion id | behavior | strategy | proving test | gap-resolution |
|---|---|---|---|---|
| P02-1 | grants stay inside each host's share in its own window; 429/403/418 halt every ledger caller | Fully-Automated | `uv run --project api pytest api/tests/pair_trading/test_budget.py api/tests/pair_trading/test_budget_processes.py -q` | B |
| P02-1 | a simulated day of sweeps plus backfill stays inside every share | Fully-Automated | `uv run --project api pytest api/tests/pair_trading/test_collector.py -q` | B |
| P02-2, P02-3 | round trip across Parquet and DuckDB; derived 5m/4h only from full constituents; gaps reported, never filled | Fully-Automated | `uv run --project api pytest api/tests/pair_trading/test_bar_store.py api/tests/pair_trading/test_bar_derive.py api/tests/pair_trading/test_bar_store_states.py -q` | B |
| P02-4, P02-5 | hand-computed US-dollar values with moving rates; missing conversion bar is `conversion-unavailable`, no nearby rate | Fully-Automated | `uv run --project api pytest api/tests/pair_trading/test_usd_conversion.py -q` | B |
| P02-6, P02-7 | no client for an unapproved source; allow-list projection; per-coin units; open bar dropped | Fully-Automated | `uv run --project api pytest api/tests/pair_trading -q -k "bars_ or fx_"` | B |
| P02-8 | failed or stale source dated, others unaffected | Fully-Automated | `uv run --project api pytest api/tests/pair_trading/test_collection_router.py -q` and `pnpm --filter web test -- CollectionStatus` | B |
| P02-9 | flag, lock, `main()` tick, deploy script shape | Fully-Automated | `uv run --project api pytest api/tests/pair_trading/test_collector_heartbeat.py api/tests/pair_trading/test_collector_deploy.py -q` | B |
| P02-9 | the logon task starts the collector and `/collection` reads `running` | Hybrid | owner registers the task, logs off and on; precondition: S5 owner stop | B |
| P02-10 | retention removes only bars older than the approved period | Fully-Automated | `uv run --project api pytest api/tests/pair_trading/test_bar_store_retention.py -q` | B |
| P02-11 | an extra job in `collector_jobs.py` runs without editing `collector.py` | Fully-Automated | `test_collector.py` extra-job case | B |
| P02-12 | no verdict field, value or wording | Fully-Automated | `uv run --project api pytest api/tests/pair_trading/test_no_verdict_contract.py -q` + vitest rendered-copy case | B |
| P02-13 | screener, perp and `/pairs` files unchanged | Fully-Automated | Exit Gate `git diff --stat` (empty) + H3 file check | B |
| P02-14 | real bars and conversion bars in the store, peak use under share | Hybrid | H2 and H3 on the owner's PC; precondition: approvals, D0 result, owner present | B |
| P02-15 | probe v2 paging, quote, coin set, rules 9 and 10, difference list, `apply_approved` | Fully-Automated | `uv run --project api pytest api/tests/pair_trading/test_identity_probe.py -q` + `pnpm --filter web exec tsc --noEmit --incremental false` | B |
| P02-15 | real differences approved by the owner | Hybrid | 0.10f owner run and approval (S2) | B |
| P02-16 | 90% threshold, no store write, no prices in the report | Fully-Automated | `uv run --project api pytest api/tests/pair_trading/test_probe_bars.py -q` | B |
| P02-16 | real fill share per quote | Hybrid | D0 owner run (S3) | B |
| H1 | seeder `check()` fails when a designed state is removed | Fully-Automated | `uv run --project api pytest api/tests/pair_trading/test_seed_collection.py -q` (after R-2) | B |
| regression | Phase 01 and existing suites no worse than baseline | Fully-Automated | the six Exit Gate commands | B |

Failing stubs (TDD, written first in each step's test file):
- `def test_grants_never_exceed_share_in_host_window(): raise NotImplementedError("TDD stub: share per host window")`
- `def test_simulated_day_inside_every_share(): raise NotImplementedError("TDD stub: simulated day")`
- `def test_round_trip_and_gap_never_filled(): raise NotImplementedError("TDD stub: store round trip and gaps")`
- `def test_usd_values_hand_computed_and_missing_fx_bar(): raise NotImplementedError("TDD stub: REF 8.6 fixture set")`
- `def test_unapproved_source_builds_no_client(): raise NotImplementedError("TDD stub: adapter gate")`
- `def test_failed_source_dated_others_unaffected(): raise NotImplementedError("TDD stub: /collection failure")`
- `def test_flag_off_and_lock_held_start_nothing(): raise NotImplementedError("TDD stub: main exit codes")`
- `def test_prune_keeps_boundary_bar(): raise NotImplementedError("TDD stub: retention")`
- `def test_extra_job_runs_without_collector_edit(): raise NotImplementedError("TDD stub: job hook")`
- `def test_collection_models_carry_no_verdict(): raise NotImplementedError("TDD stub: no-verdict lists")`
- `def test_probe_v2_differences_and_apply_approved(): raise NotImplementedError("TDD stub: probe v2")`
- `def test_fill_share_threshold_and_report_has_no_prices(): raise NotImplementedError("TDD stub: D0")`
- `def test_check_fails_when_designed_state_removed(): raise NotImplementedError("TDD stub: seed check")`

Legacy line form:
- budget: Fully-automated: `uv run --project api pytest api/tests/pair_trading/test_budget.py api/tests/pair_trading/test_budget_processes.py -q`
- store and conversion: Fully-automated: `uv run --project api pytest api/tests/pair_trading -q -k "bar_ or usd_"`
- collector: Fully-automated: `uv run --project api pytest api/tests/pair_trading -q -k collector` | hybrid: owner logon-task check
- `/collection` and web: Fully-automated: `uv run --project api pytest api/tests/pair_trading/test_collection_router.py -q`, `pnpm --filter web test`
- probes: Fully-automated: `test_identity_probe.py`, `test_probe_bars.py` | hybrid: 0.10f, D0, H2, H3 owner runs
- E2E collection block: known-gap: carried by Phase 03 Step E2 (gap-resolution C)

What this coverage does NOT prove:
- Ledger tests: callers that do not import `budget.py` (C1-C7, other checkouts, other machines; REF 9), and Binance's server-side minute versus the ledger's rolling window.
- Simulated day: real response times, real 429 rates and the real backfill depth (H2/H3 measure them).
- Store tests: disk use at full retention (about 0.4-0.6 GB [INFERENCE]) and a Windows reader holding a file during `os.replace` beyond the patched case.
- Conversion tests: the real fill of Bitstamp minutes (D0) and the real liquidity of the conversion markets.
- Adapter tests: shapes beyond the recorded fixtures; the opt-in `-m integration` pins run only by hand.
- Collector process tests: behaviour across a Windows logoff, sleep or reboot (owner check after registration).
- `/collection` and vitest: the block inside the real page (Phase 03 E2E carries it).
- Probe v2 tests: whether CoinGecko's per-exchange lists and the venues' constituent lists name every real market (the owner run shows the real counts).

### High-risk pack

Required: yes (RT4: a new long-running process on the owner's PC, new external hosts, a new store). Evidence for the phase report (`vc-risk-evidence-pack`): (1) the baseline and exit numbers per suite; (2) each owner stop with its date and answer: 0.10f difference approval (keys approved and rejected), D0 report path and per-quote share and choice, C5 references review, Kraken share if asked, task registration; (3) H2 report paths, measured history depth and used weight; (4) H3: peak rolling use per host against its share, bars written per interval, `/collection` output, one US-dollar read for a USDT coin and a USDC coin with the conversion bar shown, and an unchanged listing of `cache/ohlcv/` and `cache/perp/`; (5) the `git diff --stat` gate output (empty); (6) the four R-1 assertion diffs, each in the commit that changed its data.

### Backlog artifacts

None from this PVL. The E2E assertion for the collection block is already Phase 03 Step E2; the one-collector-per-PC rule goes into `README-collector.md` (F-B).

### Known gaps on record

- K1 E2E of the collection block: Phase 03 Step E2 (gap-resolution C).
- K2 Logon-task behaviour across logoff, sleep and reboot: owner check after S5 (Hybrid), not automatable here.
- K3 The ledger and the single-instance lock are per cache root: a collector or probe started from another checkout with another cache root is not seen. Stated in the README and REF 9's coordination scope; H3 records that one collector ran.
- K4 Callers outside the ledger (C1-C7) can still trigger a 429 on a shared host; the ledger halts and records the gap (REF 9).

Gate: CONDITIONAL (3 FAILs and 7 CONCERNs fixed in plan text P1-P14 or bound by S1-S6 and E1-E13; open only the external conditions R-1, R-2, R-3 and the fresh baseline)
Accepted by: not yet accepted. Main records R-1 (Phase 01 assertion transfer), R-2 (seed test row) and R-3 (`conversion` family) and the baseline; the owner accepts the contract by saying "ENTER EXECUTE MODE" for Phase 02. Known gaps K1-K4 are named residuals for that acceptance.
Conditions update (contract owner, 18-11-26): R-1, R-2 and R-3 recorded as worded (R-1 as a shared entry with sequential holders, Phase 02 first) in `phase-blast-radius-registry.md` and `pair-trading-contracts_REF_16-11-26.md` sections 6, 9, 13 and 15, in the `process(pair-trading):` commit on base `1d195971`. The Gate condition is met except the fresh baseline on the EXECUTE base.
Baseline (Main, recorded on `559d1664`; commit `0adb9de6` changed only `process/**`, so it applies to the EXECUTE base `0adb9de6`; UV_FROZEN=1, owner PC, 2026-11-18T08:06:36Z-08:38:32Z): pytest `api/` = 4028 passed, 6 skipped, 6 deselected, 0 failed (25m28s) | vitest = 71 files, 704 passed | tsc `--noEmit --incremental false` = rc 0 | build:islands = rc 0 | `pnpm --filter web build` = rc 0 | e2e `pair-trading-screen pairs screener narrative contrast` = 46 passed, 3 failed (baseline failures `narrative.spec.ts:267`, `narrative.spec.ts:376`, `screener.spec.ts:59`). Every suite-wide gate passes only with no failure beyond these.
Accepted by (2026-11-18): the owner said "ENTER EXECUTE MODE" for Phase 02, to start automatically once the baseline is recorded. With R-1 to R-3 recorded and the baseline above, the Gate condition is met; S1 no longer applies.

---

## Execution Record (19-11-26)

EXECUTE worker P02Execute (Opus), worktree `C:/Users/jamir/Documents/my_site-pair-trading`, branch `claude/pair-trading-p02-collection`, base `a0315fcb`. Stopped at the 0.10f owner HARD STOP; Steps A-H not started (S2).

- E1 entry check: R-1 (registry shared entry, line "Phase 01 data-pinning assertions"), R-2 (`test_seed_collection.py`, `CollectionStatus.test.tsx` in the Phase 02 rows), R-3 (REF 6 `conversion` family, REF 9 back-off lengths) recorded; baseline recorded above. Pass.
- Commits: `6076f29a` feat (probe v2, fixtures, `price-consistency` in `Evidence.method` and the TS union); `51c4d718` feat (Demo key header, 1.5 s pause, O-10); `d50d9946` fix (fix cycle 1 of 2 after the first real run: CoinGecko answers e.g. `binancecoin` with `coin_id: "bnb"`, now proposed as an `alt_id` that the rows verified through it depend on; Binance constituent symbols carry a `*<factor>` suffix such as `SHIBUSDT*1000`, now stripped and cross-checked against the ratio multiplier).
- Gates: red `uv run --project api pytest api/tests/pair_trading/test_identity_probe.py -q` collection error 17:25:30Z on `a0315fcb`; green 39 passed 17:28Z, `uv run --project api pytest api/tests/pair_trading -q` 148 passed 17:28:30Z, `pnpm --filter web exec tsc --noEmit --incremental false` rc 0 17:28:45Z (all before `6076f29a`); 40 passed 17:49:48Z (before `51c4d718`); 46 passed 18:11:41Z and `api/tests/pair_trading` 155 passed 18:12Z (before `d50d9946`).
- Probe runs on this PC (owner's PC), approved hosts only, universe from a read-only temp copy of the deployed store (`C:/Users/jamir/documents/my_site/api/data/cache` attention + narrative, as G7; snapshot 2026-11-11, 74 eligible), output copied to this worktree's cache:
  - `api/data/cache/pair_trading/identity_probe/2026-11-19/172930/` keyless, 17:29:30Z-18:09:29Z, before fix cycle 1: superseded, not for review.
  - `api/data/cache/pair_trading/identity_probe/2026-11-19/181216/` with the Demo key, 18:12:16Z-18:17:54Z, code `d50d9946`: **the run for the 0.10f review**. Stopped: no; refused: none; errors: 0. Requests: api.coingecko.com 152 (76 coins x 2 exchanges, no second page), fapi.binance.com 89 (exchangeInfo, 87 constituents, premiumIndex; about 185 weight against the research estimate of 114), api.bybit.com 102 (2 instrument lists, 99 index-components, 1 tickers), api.binance.com 2, api.hyperliquid.xyz 2. Price burst in one UTC minute (attempt 1).
  - Proposed rows per source: binance-spot 107 verified / 0 unverified; bybit-spot 102 / 0; binance-usdm 71 / 16; bybit-linear 93 / 6; hyperliquid-perp 54 / 1; legacy 0.
  - Differences (377): 286 status changes (all unverified to verified: binance-spot 33, bybit-spot 45, binance-usdm 68, bybit-linear 89, hyperliquid-perp 51), 51 Hyperliquid quote changes USDC to USDT, 20 rows added, 17 `alt_id` additions (bnb, xrp, canton, avalanche, gram, hedera, quant, ondo, worldcoin, polygon, jupiter, render, cosmos-hub, injective, xdc-network, pancakeswap, stacks), 3 new coin entries (`ether-fi`, `dash`, `pyth-network`: eligible on the PC, missing from the registry; no eligible row lacked a CoinGecko id), 0 rows removed, 0 multiplier changes.
  - Coins without a verified spot market: 31 before, 14 proposed (monero, leo-token, whitebit, rain, crypto-com-chain, memecore, okb, bitget-token, gatechain-token, pi-network, pearl-2, bitway, beldex, euro-coin).
  - Thousand-unit perps verified with the venue multiplier 1,000: SHIB (1000SHIBUSDT, 1000SHIBUSDC, SHIB1000PERP, SHIB1000USDT, kSHIB) and PEPE (1000PEPEUSDT, 1000PEPEPERP, 1000PEPEUSDT on Bybit, kPEPE).
  - Review point R5: six `USD`-quoted spot rows are proposed verified (Binance BTCUSD, ETHUSD, BNBUSD, SOLUSD; Bybit BTCUSD, ETHUSD). REF 8.6 gives a `USD` quote factor exactly 1, so the owner must confirm the quote asset is the US dollar before approving them, or reject them.
- Owner-approved additions recorded during this step: O-10 and O-11 (Decision Summary). Their ledger, share-row and weekly-job parts belong to Steps A and E and wait for 0.10f.
- 0.10f closed (2026-11-19): owner approval relayed by Main approved every difference of `181216/report.md` except the six USD-quoted spot keys (bitcoin, ethereum, binancecoin, solana on binance-spot; bitcoin, ethereum on bybit-spot), which stay unverified (Main checked the venues report quote asset `USD`, thin fiat markets). `apply_approved(...)` written once in `735345e9`: 76 coins, 421 verified, 29 unverified rows; `identity.load_registry()` loads it; R-1 assertion `test_identity.py::test_committed_registry_is_the_owner_reviewed_probe_proposal` updated in the same commit. `as_of` kept at 2026-11-17 (the function keeps the document date; rows carry `checked_at` 2026-11-19).

### Execution Record, continued (20-11-26)

- Step A (`2caaee3c`, 19-11-26): `budget.py` (file ledger per host under `<cache root>/pair_trading/_budget/`, standard-library lock with dead-pid and age takeover, per-host rolling windows plus an optional `utc-month` window, header adoption, 429/403/418 back-off with 418 doubling to 3 days, `load_shares`, `snapshot`), `budget_shares.json` (api.binance.com 1,200/60 s, api.bybit.com 50/5 s, www.bitstamp.net 600/600 s, api.coingecko.com 50/60 s and 9,500 per UTC month). Tests `test_budget.py` 16, `test_budget_processes.py` 2 (two real processes, stale lock): 18 passed 18:27Z-18:28Z 19-11-26 after two fix cycles (wait-then-refuse timing; Windows lock release `WinError 32`); process test re-run 3x green.
- Step B (`464c5830`): `bar_store.py`, `bar_derive.py`; tests `test_bar_store.py`, `test_bar_store_states.py`, `test_bar_store_retention.py`, `test_bar_derive.py`: red 05:40:04Z (collection errors), 27 passed 05:43:19Z after fixes (grid check on pandas datetime unit; DuckDB tz-aware reads need `pytz`, which is not installed and `api/pyproject.toml` is forbidden, so reads cast to naive UTC `TIMESTAMP` on the UTC-pinned connection; derived-gap upper bound). `gaps` are half-open spans between `first_bar` and the newest bar read; a trailing collection lag shows as staleness, not a gap. Shared test helpers at `api/tests/pair_trading/fixtures/bars/helpers.py` (inside the owned `fixtures/bars/**`).
- Step C (`327795bb`): `usd_conversion.py`, `bar_store.read_usd_bars` / `UsdBarSeries`; `test_usd_conversion.py` 9 passed 05:44:24Z (the red run was the missing module; not recorded separately). C5 proven on fixture reference rows (`usdt-usd`, `usdc-usd`, `btc-reference`): read like any series, excluded from `coverage`, an unverified reference gives `identity-unverified` and `conversion-unavailable`. C5 real rows and C5a wait (below).
- D1 (`01785ab7`): `binance-spot`, `bybit-spot` approved (2026-11-17, collect/retain/display, `retain_raw` false, docs URLs); `bitstamp-spot` added approved, family `conversion`; `kraken-spot` added pending, family `conversion`. R-1 assertions updated in the same commit (`test_sources_gate.py::test_real_file_rows_pending_except_probe_and_internal`, `test_universe_router.py::test_section_without_a_snapshot_reads_missing_count_and_parity_false`). Binance and Bybit venue terms are not read yet: they are read before the first Binance or Bybit adapter call (D2/D5), none made so far.
- D0 (`f6179b4a`): `pair_trading_probe_bars.py --fx-fill`, `test_probe_bars.py` 6 passed 05:49:28Z (red 05:48:17Z). `api/tests/pair_trading` 215 passed 05:49:28Z-05:50:07Z.
- **D0 run on this PC** 2026-11-20T05:50:13Z, report `api/data/cache/pair_trading/probe_bars/2026-11-20/055013/report.md` (+ `report.json`): 30 requests to www.bitstamp.net through the ledger, no stop, no errors, nothing stored. Window 2026-11-13T05:50Z to 2026-11-20T05:50Z (10,080 minutes): `usdtusd` 3,805 traded minutes = 37.74%; `usdcusd` 1,577 = 15.64%. Both under 90%, so both quotes go to Kraken (`kraken-spot`). First bar per interval: "not determinable" for every interval of both pairs (the answer to `start=0, limit=2` was the newest bars; per E10 no further paging back). No Kraken call made.
- S3 answered 2026-11-20 (O-12, O-13). `cda232b3`: `api.kraken.com` row (documented 60 per 60 s from Kraken's support page, share 10 per 60 s), `kraken-spot` approved; R-1 assertion `test_sources_gate.py::test_real_file_rows_pending_except_probe_and_internal` and `test_budget.py` share-file test updated in the same commit. `api/tests/pair_trading` 215 passed 05:58:32Z.
- D3 Kraken (`4803b41d`): `fx_kraken.py` with the OHLC adapter (`fetch_bars`: gated client, `acquire` then request then `report`, open bar and `count == 0` bars dropped, a rate-limit answer reported as 429 and returned as `source-unavailable`), `trades_to_bars` (a slot exists only when fully covered by the fetched trades and holding a trade; a boundary trade opens the next slot), resumable idempotent `backfill` (manifest `cache/pair_trading/_backfill/kraken-spot-trades/<market>.json`, label `kraken-spot trades`, resume cursor at the newest incomplete hour) and `estimate_backfill`. `test_fx_kraken.py` 12 passed 06:02:00Z (red 06:00:00Z); `api/tests/pair_trading` 227 passed 06:02:54Z. Interpretation recorded: a 15m or 1h bar from trades is the aggregate of the 1m bars inside it (empty minutes contribute nothing); the 5m/4h all-constituents rule applies only to read-time derived intervals. The `kraken-spot trades` label lives in the backfill manifest; the bars sit in the same `kraken-spot` series as OHLC bars (identical definition from the same trades).
- **O-13 estimate (3 requests, 06:03:01Z), `api/data/cache/pair_trading/probe_bars/2026-11-20/kraken-estimate-060301.json`:** from the daily OHLC trade counts (720 days served, the rest at the mean): USDTUSD about 24.24 million trades over 730 days (33,210 per day) = 24,244 requests; USDCUSD about 13.33 million (18,256 per day) = 13,327 requests; total **37,571 requests, about 62.6 hours** at 10 per 60 s. **Over the 15,000 limit: the backfill was not started (O-13 stop).** Partial spans for the owner: last 31 days 1,080,956 + 487,488 trades = about 1,570 requests (2.6 h); last 90 days 3,248,321 + 1,366,388 = about 4,616 requests (7.7 h). AssetPairs confirms `USDTUSD` base USDT and `USDCUSD` base USDC, quote ZUSD, status online.
- C5 (`6e8a984e`): `references` written for review: `usdt-usd` -> kraken-spot `USDTUSD`, `usdc-usd` -> kraken-spot `USDCUSD` (quote USD, multiplier 1, evidence AssetPairs + D0 report), `btc-reference` -> the nine reviewed verified BTC markets. Every reference row is `unverified` with the flag "awaiting owner review ..." so nothing uses them before the review; R-1 assertion `test_identity.py::test_committed_registry_is_the_owner_reviewed_probe_proposal` updated in the same commit; 227 passed 06:03:44Z.
- O-13 scope and C5/C5a answered 2026-11-20 (O-14, O-15, O-16).

### Execution Record, continued (20-11-26, afternoon)

- O-14 (`0b80b18c`): the eleven reference rows verified, review flag removed, evidence cites O-14; R-1 assertion in `test_identity.py` updated in the same commit; `api/tests/pair_trading` 227 passed 13:08:45Z.
- O-15 backfill: started 13:08Z as a background service (span fixed at 2026-08-22T13:00Z to 2026-11-20T13:00Z so a restart resumes). Its writes into the worktree's own cache tripped the Phase 01 `_real_files_untouched` guard of every test module, so at 13:26Z it was stopped and moved, with its manifest, bars and Kraken ledger file, to the dedicated cache root `C:/Users/jamir/Documents/my_site-pair-trading-cache` and resumed there (`SCREENER_CACHE_ROOT`). Progress at 13:59Z: USDTUSD 500 requests, cursor 2026-09-08T13:00Z, 1,628 15m and 407 1h bars written, no errors (1m bars start inside the last 31 days); USDCUSD follows. Estimated finish about 20:00 UTC. **The bars live under that cache root, not the deployed one**: before H3 the owner copies `pair_trading/bars/usdt-usd`, `usdc-usd` and `_backfill/` into the collector's cache root, or re-runs the resumable backfill there.
- Venue terms (D1, read before the first adapter call): Binance's Terms of Use page renders client-side and could not be read verbatim (its archived section III.1.b restricts commercial use and redistribution without consent; Binance Vision data CC BY-NC-SA 4.0); Bybit API Terms (16 Jan 2026) restrict repackaging, reselling, commercial exploitation and benchmarking of "Service Data" and do not address unauthenticated callers; neither addresses retention, and neither forbids private local storage for personal, non-commercial use. No term goes back to the owner on that ground; the section stays private to the owner (Tailscale). Source: https://cryptomarkets.tools/guides/exchange-api-terms (quoting the documents and their versions).
- D2/D4 (`df996d4a`): `bars_binance_spot.py`, `bars_bybit_spot.py` and tests (15 passed 13:12:46Z). Code was written before its tests here (no separate red run).
- D5 (`3ce77cfe`): `pair_trading_probe_bars.py --bars` (sample, null-field shape, first bar, ledger use per host); test 7 passed 13:13:53Z. Not run: it is H2 (owner).
- E (`eba2b9e0`): `collector.py` (`Job`, `run_once`, `run_forever`, `main()` exit codes 0/2/3/4, forward sweeps per interval, conversion sweeps, backfill held to half the share, prune, weekly identity probe needing the Demo key), `collector_heartbeat.py`, `collector_jobs.py` (explicit ordered list); `bar_store.last_bar`, `first_bar`, `series_stats`; the identity probe's CoinGecko calls now go through `budget.acquire` (REF 9 C14). Tests `test_collector.py` (12, including a simulated day over the 203 real verified spot series plus both conversion series inside every host share, 76 s) and `test_collector_heartbeat.py` (6).
- F-B (`6ec82e22`): `deploy/pair-trading/start-pair-collector.ps1`, `register-collector-task.ps1` (both UNRUN), `README-collector.md`; `test_collector_deploy.py` 3 passed. F-A not built (D-PT-2 B); `api/main.py` not edited.
- G (`2af7980e`, `f5680213`): `/api/pair-trading/collection` (models, analytics, router, one include line); gate lists gain `CollectionResponse` and the seeded request; R-1 paths assertion updated in the same commit; `CollectionStatus.tsx` mounted by `SectionStatus` (optional `fetchCollection`), 10 vitest cases; `test_collection_router.py` 7.
- H1 (`442d1698`): `pair_trading_seed/collection.py` and one call in `seed_e2e_pair_trading.py`; `test_seed_collection.py` 7 passed 13:31:14Z.
- Regression run (not the Exit Gate, which is H4 after H2/H3): `UV_FROZEN=1 uv run --project api pytest api/ -q` on `442d1698` 13:31:46Z-13:56:28Z: 4185 passed, 6 skipped, 8 deselected, 1 failed (`test_collection_router.py::test_a_stopped_collector_reads_not_running_with_its_last_tick`: the test took its clock at import, 25 minutes before it ran); fixed in `36bff074`, then `api/tests/pair_trading` 281 passed 13:56:55Z-13:59:09Z. `pnpm --filter web test` 72 files, 714 passed 13:31:49Z-13:33:21Z; `pnpm --filter web exec tsc --noEmit --incremental false` rc 0 13:30:03Z; `pnpm build:islands` rc 0 13:33:41Z. E2E not run (H4).
- O-17/O-18 answered 2026-11-20.

### Execution Record, continued (20-11-26, evening): H2, H3, H4

- O-15 backfill finished: service `kraken-backfill-90d-b` exit 0; USDTUSD done 18:35:05Z (3,254 requests; 1m 44,529, 15m 8,638, 1h 2,160 bars), USDCUSD done 20:51:03Z (1,357 requests; 1m 43,233, 15m 8,638, 1h 2,160 bars); 4,611 requests against the 4,616 estimate; no errors. Over the 31-day 1m window that is 99.75% (USDT) and 96.85% (USDC) of minutes with a trade; the rest are real gaps.
- F-B dry runs 16:30:08Z (Windows PowerShell 5.1): `start-pair-collector.ps1 -DryRun` rc 0 (prints `SCREENER_CACHE_ROOT` default, `PAIR_TRADING_COLLECTOR = 1`, command in `C:\Users\jamir\Documents\my_site`), `register-collector-task.ps1 -DryRun` rc 0 (at logon, Interactive, Limited, 3 restarts 1 min, no time limit); `Get-ScheduledTask mysite-pair-collector` count 0 (nothing registered). UNRUN notes replaced by the dry-run evidence (`e4f8595d`). README: the job list is read at start, restart after job-line changes (`09cb13c4`, Main's Phase 06 note).
- **H2** (`pair_trading_probe_bars.py --bars`, pilot cache root, 16:29:39Z, code `a4b41d9a`): report `C:/Users/jamir/Documents/my_site-pair-trading-cache/pair_trading/probe_bars/2026-11-20/bars-162939/report.md`. Shape ok for every source and interval (Bybit null `trade_count`, `taker_buy_base` as documented; Kraken null `taker_buy_base`). History depth: Binance spot BTCUSDT first bar 2017-08-17T04:00Z (1m, 15m, 1h) and 2017-08-17 (1d); Bybit not determinable with one request; Kraken newest 720 bars (1m from 2026-11-20T04:29Z, 15m from 2026-11-13T04:15Z, 1h from 2026-10-21T16:00Z, 1d from 2024-11-30). Used: api.binance.com 16 weight (8 requests), api.bybit.com 4 requests, api.kraken.com 4 requests (10/10 in that minute with the running backfill).
- **H3** (collector `python -m api.data.pair_trading.collector`, `PAIR_TRADING_COLLECTOR=1`, pilot cache root, code `e4f8595d`/`09cb13c4`, one collector only): started 20:51:22Z, evidence taken 21:52:29Z, stop signal (console CTRL+C event) 21:54:14Z, **exit code 0** at 22:01:53Z with `stopped_at` written and the lock released. Evidence `C:/Users/jamir/Documents/my_site-pair-trading-cache/_h3/` (`h3-report.json`, `collection.json`, `usd-reads.json`, `grants.jsonl` from a 10 s ledger sampler).
  - Peak rolling window per host against the share: api.binance.com 136 / 1,200 weight per 60 s (2,739 requests, 5,478 weight in the hour); api.bybit.com 12 / 50 per 5 s (1,881 requests); api.kraken.com 8 / 10 per 60 s (20 requests); api.coingecko.com 35 / 50 per 60 s (152 requests: the weekly identity probe ran at 21:00:48Z because the Demo key is set; month use 152 / 9,500); www.bitstamp.net 0.
  - Bars written in the hour (by `fetched_at`): 1m Binance 559,942 (103 markets), Bybit 542,756 (100), Kraken 1,046 (2); 15m 553,230 / 537,200 / 68; 1h 539,447 / 536,613 / 16; 1d 153,690 / 125,071 / 1,440. Most are backfill toward the retention start at half share.
  - `/collection` at 21:52:29Z: collector `running`, placement `process`, last tick 21:51:02Z; binance-spot and bybit-spot 1m newest bar 21:50Z, 0 gaps; conversion USDT 1m newest 21:42Z with 47 gaps, USDC 1m with 1,207 gaps (no-trade minutes of the trades backfill, kept as gaps); budget rows as above, no halt.
  - US-dollar reads with the conversion bar (1m, 21:40Z): BTCUSDT open 58,946.57 x usdt-usd open 0.99802 = 58,829.86 USD; BTCUSDC open 58,842.17 x usdc-usd open 0.9998 = 58,830.40 USD (the USDC read uses `usd_conversion.convert` on the BTCUSDC series, because `read_usd_bars` reads the primary USDT market). The newest minutes read `conversion-unavailable` until the 5-minute conversion sweep stores their Kraken bar (lag up to about 10 minutes).
  - Screener and perp caches: nothing under `ohlcv/` or `perp/` of the pilot cache root or this worktree's cache root; no Phase 02 module names those paths. The owner checkout's `api/data/cache/ohlcv` and `perp` belong to the deployed processes and were only listed, read-only, before the run (218 and 49 files); they are written by those processes, so "unchanged" cannot be shown there and is not claimed.
  - Findings, fixed in `55437799` (tests added): the heartbeat beat only after a whole tick (the first tick ran 20:51:25Z-21:09:36Z, so `/collection` would have read `not-running`), now after every job; a stop waited for the end of the tick (7.5 minutes), now the sweeps and the job loop end at the next series; `os.replace` of a ledger file failed once with `PermissionError [WinError 5]` while another process read it (the backfill job lost that tick), ledger and heartbeat writes now retry for up to 2 s; log times were local time with a `Z`, now UTC; httpx request lines silenced. Not fixed, recorded: the Bybit adapter makes one extra request when a page holds exactly 1,000 bars; the weekly probe proposal (`identity_probe/2026-11-20/210048`) lists the six owner-rejected USD rows again every week (plus one new change: `blockstack / bybit-spot / STXUSDC` verified to unverified), a remembered-rejection list would quiet that (backlog candidate).
- **H4 Exit Gate** (run once after the last edit; base `a0315fcb`):
  - `git diff --stat a0315fcb..HEAD -- <forbidden list>` empty, 22:04:31Z.
  - `pnpm --filter web test` 72 files, 714 passed (22:04:27Z-22:05:39Z); `tsc --noEmit --incremental false` rc 0 (22:05:50Z); `pnpm build:islands` rc 0 (22:06:04Z); `pnpm --filter web build` rc 0 (22:07:03Z); all on `55437799`.
  - E2E: the plan's form `pnpm test:e2e -- pair-trading-screen pairs` passes `--` through and ran the whole suite (98 tests, 22:07:11Z-22:13:58Z): 94 passed, 4 failed: `pair-trading-screen.spec.ts:104` (this phase: the collection seed recorded source statuses, so `binance-usdm` read stale instead of "not collected yet"; fixed in `37ab11ee`), two narrative screenshots (baseline failures), and `daily-data-gap` (ENOENT on a temp manifest, outside the pair-trading and pairs specs). Re-run `pnpm test:e2e pair-trading-screen pairs` after the fix: 17 passed (22:16:12Z-22:17:46Z, `37ab11ee`).
  - `uv run --project api pytest api/tests/pair_trading -q` 284 passed (22:02:03Z-22:04:14Z); `UV_FROZEN=1 uv run --project api pytest api/ -q` on `55437799`: 4189 passed, 6 skipped, 8 deselected, 0 failed (22:04:27Z-22:26:44Z; baseline 4028 passed). The later seed fix `37ab11ee` changes only `pair_trading_seed/collection.py`: `test_seed_collection.py` 7 passed and the E2E re-run above cover it.
- **Next:** EVL by an independent tester (Phase loop step 6), then UPDATE PROCESS (phase report). The owner registers the logon task after the merge (O-18).

### EVL (independent tester P02EVL, 20-11-26)

Code under test: HEAD `fa7b608d` (code last changed in `37ab11ee`), base `a0315fcb`. `UV_FROZEN=1`, times UTC, each gate run once.

| Gate | Result | UTC | Baseline | Verdict |
|---|---|---|---|---|
| `uv run --project api pytest api/ -q` | 4189 passed, 6 skipped, 8 deselected, 0 failed | 22:30:23-22:52:17Z | 4028 passed | PASS |
| `pnpm --filter web test` | 72 files, 714 passed | 22:30:23-22:31:34Z | 71 / 704 | PASS |
| `pnpm --filter web exec tsc --noEmit --incremental false` | rc 0 | 22:31:45Z | rc 0 | PASS |
| `cd web && pnpm build:islands` | rc 0 | 22:31:58Z | rc 0 | PASS |
| `pnpm --filter web build` | rc 0 | 22:33:10Z | rc 0 | PASS |
| `cd web && pnpm test:e2e pair-trading-screen pairs screener narrative contrast` | 46 passed, 3 failed: narrative.spec.ts:267, narrative.spec.ts:376, screener.spec.ts:59 | 22:33:16-22:37:26Z | same 3 | PASS (no failure beyond baseline) |
| `git diff --stat a0315fcb..HEAD -- <Exit Gate forbidden list>` | empty | 22:31:29Z | empty | PASS |
| `git diff --check a0315fcb..HEAD` | rc 2: `api/data/pair_trading/collector_heartbeat.py:123: new blank line at EOF` (from `eba2b9e0`/`55437799`) | 22:31:29Z | - | CONCERN (whitespace only) |
| `validate-plan-artifact`, `validate-phase-stub` (this plan) | 0 failures, 0 warnings | 22:31:39Z | - | PASS |
| `validate-umbrella-state`, `validate-phase-reports` (umbrella) | 0 failures, 0 warnings | 22:31:39Z | - | PASS |

- `daily-data-gap` (the executor's H4 4th failure): environmental, not a regression. The spec reads `<tmp>/screener-e2e-cache/manifest.json`, which only the `D18_E2E=1` web server (`api.tests.daily_gap_e2e seed`) writes; without `D18_E2E` it is never seeded. `pnpm test:e2e daily-data-gap` fails with the same ENOENT on `fa7b608d` (22:37:32-22:38:46Z) and on a temporary worktree of base `a0315fcb` (22:38:46-22:40:48Z, removed afterwards); `playwright.config.ts`, the spec and `daily_gap_e2e.py` are unchanged since the base.
- Acceptance: every Fully-Automated row of the test-gate table has its test file (`test_budget*`, `test_collector*`, `test_bar_store*`, `test_bar_derive`, `test_usd_conversion`, `test_bars_binance_spot`, `test_bars_bybit_spot`, `test_fx_kraken`, `test_collection_router`, `test_no_verdict_contract`, `test_identity_probe`, `test_probe_bars`, `test_seed_collection`, `test_extra_job_runs_without_collector_edit`, `CollectionStatus.test.tsx`), all inside the green pytest/vitest runs above. Hybrid evidence present (read-only): H2 `my_site-pair-trading-cache/pair_trading/probe_bars/2026-11-20/bars-162939/report.{md,json}`, H3 `my_site-pair-trading-cache/_h3/` (`h3-report.json`, `collection.json`, `usd-reads.json`, `grants.jsonl`). Owner stops O-1..O-18 each carry a recorded answer.
- Gaps (not failures): P02-9 logon task not registered (owner-deferred, O-18; K2); P02-13 "unchanged" shown by the empty diff gate only, the owner checkout's `ohlcv/`/`perp/` are live and not claimed (as recorded in H3); Exit Gate "owner confirmed the collection block on the PC (User Confirmation)" not yet recorded; K1 collection-block E2E carried by Phase 03.
- `web/e2e/.pair-trading-manifest.json` untracked and unstaged afterwards; no tracked file changed by any gate.
- Verdict: **PASS_WITH_CONCERNS** (no failure beyond baseline; concerns: the EOF blank line, the open User Confirmation, O-18 registration).

### Review fix cycle (P02Execute, 21-11-26)

Review findings from Main (2026-11-21), one fix cycle. Tests first: 15 new or changed tests red on the unfixed code (fixes stashed) 05:35:01Z, `8ff82a63` + tests: 15 failed, 103 passed (the L5 test was deselected from the red run, as on the unfixed code it pages towards the 1,000-bar off-grid edge and the run was cut). Green 05:37:42Z after two existing probe tests were adjusted to the L4 contract (every probe host now through the ledger).

- **H1** weekly probe rerun on restart: last runs of jobs with cadence >= 1 day persist in `<cache>/pair_trading/_collector/job_runs.json` (`collector_heartbeat.load_job_runs`/`save_job_run`); `run_forever` loads them at start. Test `test_a_restart_does_not_rerun_the_weekly_probe`.
- **H2** sweep recorded ok when every request failed: a source with attempts and no success is recorded unavailable with its first error. Test `test_a_source_whose_every_request_failed_is_recorded_unavailable`.
- **M1** CoinGecko 401/403 stops the probe with `Demo key rejected`; `_identity_probe` returns ok=False with the run's `stopped` reason. Tests `test_a_rejected_demo_key_stops_the_run`, `test_the_identity_probe_job_reports_a_stopped_run`.
- **M2** pid reuse: `collector.lock` records the holder's process creation time (`process_created`, Windows `GetProcessTimes`, Linux `/proc/<pid>/stat`); a live pid with another creation time is taken over. Test `test_a_lock_whose_pid_was_reused_by_another_process_is_taken_over`.
- **M3** heartbeat during long jobs: `Context.pulse()` (at most every 60 s) between series in sweeps and backfill and per probe coin; the stop event reaches the probe (`STOPPED`). Tests `test_the_heartbeat_beats_between_series_of_a_long_sweep`, `test_a_stop_event_ends_the_coin_loop_and_pulse_runs_per_coin`.
- **L1** Kraken non-JSON/non-object reply -> `source-unavailable`. **L2** a later success ends the 418 doubling. **L3** a ledger wait past the deadline is refused at once (the old test that expected a sleep before refusal now checks only the window wait). **L4 / O-19** two share rows plus per-path weights for every probe host. **L5** Bybit stops paging when no grid bar remains above an off-grid start (and on no progress). **L6** `OWNER_REJECTED` (the six USD rows of the 0.10f decision 2026-11-19) are shown as "previously rejected", not new, and are never applied without a new approval.
- `git diff --check` EOF blank line in `collector_heartbeat.py` removed.
- Found while running the suite: `test_seed_collection` failed before 12:00 UTC (the seed wrote the ledger on the real clock but read it at today 12:00); the seed now writes on its own clock (`ed26a430`).
- Commits: `ed26a430` (seed clock), `795b33a7` (review fixes + tests + README note on `job_runs.json` and the lock).
- Gates on `795b33a7`: focused review-fix files 119 passed (05:37:42Z run plus the one adjusted assert); `test_seed_collection` 7 passed 05:42:34Z; `UV_FROZEN=1 uv run --project api pytest api/ -q` 4204 passed, 6 skipped, 8 deselected, 0 failed (05:43:06Z-06:03:56Z); `pnpm test:e2e pair-trading-screen pairs` (from `web/`, the seed changed) 17 passed (06:04:05Z-06:05:37Z); `git diff --check a0315fcb..HEAD` clean. No web file changed (vitest/tsc not rerun).
- Review re-check (P02Review, 2026-11-21): all 11 findings closed; three new Low items fixed tests first (red 06:08:31Z on `d2da021e`: 3 failed; green 06:09:38Z: 77 passed), commit `ba73dd08`:
  - Low 1: daily/weekly jobs set and persist their last run only on an ok result. A failure without requests (Demo key missing) or a stop reruns at the next tick; a failure after requests retries in an hour (`FAILED_RETRY_S`). Test `test_a_failed_weekly_job_reruns_at_the_next_tick_and_is_not_persisted`.
  - Low 2: a keyless CoinGecko 401/403 stops the probe with `api.coingecko.com answered <status>`; `Demo key rejected` only when the key was sent. Test `test_a_keyless_401_stops_with_the_status_not_a_key_rejection` (keyed case: `test_a_rejected_demo_key_stops_the_run`).
  - Low 3: `bar_store.prune` skips partitions starting at or after the cutoff without reading them and calls `pulse` (the collector's `ctx.pulse`) per partition read. Test `test_prune_does_not_open_partitions_wholly_after_the_cutoff`; the boundary tests are unchanged and pass.
  - Gates on `ba73dd08`: `api/tests/pair_trading` 302 passed, 3 deselected (06:10:14Z-06:13:30Z); `UV_FROZEN=1 uv run --project api pytest api/ -q` 4207 passed, 6 skipped, 8 deselected, 0 failed (06:13:30Z-06:36:21Z); `git diff --check a0315fcb..HEAD` clean.
- Review re-check 2 (P02Review, 2026-11-21): Low 1-3 closed; the one-hour retry raised one Medium and two Lows, fixed tests first (red 06:39:08Z on `693008e6`: 4 failed, the 429 test passing as a guard; green 06:40:09Z), commit `9a9b5f3f`:
  - Medium: an exception in a daily/weekly job counts as requests unknown and retries after `FAILED_RETRY_S`, never at the next tick. Test `test_a_slow_job_that_raises_waits_the_failed_retry`.
  - Low A: `JobResult.retry_at` names the next run. `Demo key rejected` keeps the weekly cadence (in memory, not persisted, so a restart after a key fix reruns); `monthly-budget-reached` waits for the 1st UTC; 429 and transient ledger refusals keep the one-hour retry. Tests `test_a_rejected_demo_key_keeps_the_weekly_cadence`, `test_a_monthly_budget_refusal_waits_for_the_next_month`, `test_a_429_stop_retries_in_an_hour`.
  - Low B: `Demo key missing` (no request) is checked hourly and written to heartbeat `last_notice`, never `last_error`. Test `test_a_missing_demo_key_is_checked_hourly_and_does_not_mask_errors`.
  - Gates on `9a9b5f3f`: `api/tests/pair_trading` 307 passed, 3 deselected (06:40:34Z-06:43:33Z); `UV_FROZEN=1 uv run --project api pytest api/ -q` 4212 passed, 6 skipped, 8 deselected, 0 failed (06:43:33Z-07:07:42Z); `git diff --check a0315fcb..HEAD` clean.
- Review re-check 3 (P02Review, 2026-11-21): the three items of `9a9b5f3f` closed; one Low: `last_notice` never reached `/collection`. Fixed tests first (red 07:08:01Z on `9a9b5f3f`: 3 pytest, 1 vitest failed; green 07:09:04Z), commit `2b2de1aa`: `collector_heartbeat.state()` returns `last_notice`; `CollectorStatus.last_notice: str | None` (model and TS type); `CollectionStatus.tsx` shows ` · last notice <at>: <message>` beside the last error. Tests `test_state_returns_the_last_notice_apart_from_the_last_error`, `test_the_collector_notice_is_shown_apart_from_the_last_error`, vitest "a collector notice is shown on its own, apart from the last error"; the shape test and fixtures carry the new key.
  - Gates on `2b2de1aa`: `pnpm --filter web test` 72 files, 715 passed (07:10:16Z); `pnpm --filter web exec tsc --noEmit --incremental false` rc 0 (07:11:14Z); `pnpm build:islands` rc 0 (07:11:23Z); `pnpm --filter web build` rc 0 (07:11:33Z); `cd web && pnpm test:e2e pair-trading-screen pairs` 17 passed (07:12:19Z-07:13:46Z); `api/tests/pair_trading` 309 passed, 3 deselected (07:13:46Z-07:16:25Z); `git diff --check a0315fcb..HEAD` clean. Only pair_trading API code changed, so the full API suite was not rerun (per Main).

### EVL delta (P02EVL, 21-11-26)

Four runs, newest first. Run 4 (final): `1cab2dac`, web only (code `b00499cf`: `CollectionStatus.tsx` and its test). Run 3: `bc1c6660`, code `52578e52` (btc-reference resolves to the bitcoin series, per-series write lock, prune `OSError`) and `de243b8d` (`/collection` summaries, `sources[]` coverage). Run 2: `e52b0cd2`, code last changed in `2b2de1aa` (`9a9b5f3f` collector retry logic, `2b2de1aa` `last_notice` on `/collection` including web). Run 1: `ba73dd08` (review fixes `ed26a430`, `795b33a7` and the re-check Lows). Base `a0315fcb`. `UV_FROZEN=1`, times UTC. Each run's full suites ran in a pinned temporary worktree under `%TEMP%`, because the shared worktree changed during the first attempt (below). A Run 3 attempt at `c9c7d3d8` (15:58Z, 16:01Z) was stopped by Main: that SHA was superseded and no result was recorded.

**Run 4, `1cab2dac` (final, web only).** Pinned worktree, LF checkout, `UV_LINK_MODE=copy`.

| Gate | Result | UTC | Baseline | Verdict |
|---|---|---|---|---|
| `git diff --name-only bc1c6660..1cab2dac` | `CollectionStatus.tsx`, `CollectionStatus.test.tsx`, this plan (web only; pytest not re-run) | 17:07:46Z | - | n/a |
| `pnpm --filter web test` | 72 files, 721 passed | 17:08:49-17:10:14Z | 71 / 704 | PASS |
| `pnpm --filter web exec tsc --noEmit --incremental false` | rc 0 | 17:10:25Z | rc 0 | PASS |
| `cd web && pnpm build:islands` | rc 0 | 17:10:37Z | rc 0 | PASS |
| `pnpm --filter web build` | rc 0 | 17:11:49Z | rc 0 | PASS |
| `cd web && pnpm test:e2e pair-trading-screen pairs screener narrative contrast` | 46 passed, 3 failed: narrative.spec.ts:267, narrative.spec.ts:376, screener.spec.ts:59 | 17:18:59-17:23:34Z | same 3 | PASS (exactly the baseline) |
| `git diff --stat a0315fcb..1cab2dac -- <Exit Gate forbidden list>` | empty | 17:07:46Z | empty | PASS |
| `git diff --check a0315fcb..1cab2dac` | clean | 17:07:46Z | - | PASS |
| plan validators (4) | 0 failures, 0 warnings | 17:08:49Z | - | PASS |

**Run 3, `bc1c6660`.** Pinned worktree, LF checkout, `UV_LINK_MODE=copy`.

| Gate | Result | UTC | Baseline | Verdict |
|---|---|---|---|---|
| `git diff --name-only e52b0cd2..bc1c6660 -- web` | empty (API, tests, README, REF, this plan) | 16:31:14Z | - | n/a |
| `UV_FROZEN=1 uv run --project api pytest api/ -q` | 4228 passed, 6 skipped, 8 deselected, 0 failed (38 min, other suites running on the PC) | 16:32:33-17:11:25Z | 4028 passed | PASS |
| `cd web && pnpm test:e2e pair-trading-screen pairs screener narrative contrast` | 45 passed, 4 failed: narrative.spec.ts:267, narrative.spec.ts:376, screener.spec.ts:59, screener.spec.ts:102 | 17:11:25-17:15:30Z | 267, 376, screener.spec.ts:59 | PASS (102 flaky, below) |
| `git diff --stat a0315fcb..bc1c6660 -- <Exit Gate forbidden list>` | empty | 16:31:14Z | empty | PASS |
| `git diff --check a0315fcb..bc1c6660` | clean | 16:31:14Z | - | PASS |
| plan validators (4) | 0 failures, 0 warnings | 16:32:27Z | - | PASS |

- `screener.spec.ts:102` ("weekly bars are Monday 00:00 UTC"): flaky, not a regression. `board?timeframe=1w` returned 500 once. The run started while Run 4's `next build` was still running (to 17:11:49Z). `screener.spec.ts` run alone on `bc1c6660` passed 11/11 twice (17:15:43Z, 17:17:23Z), and it passed 11/11 twice on base `a0315fcb` at 07:45Z/07:47Z. The forbidden-path gate shows no screener file changed, and Run 4 (same API code) passed it.

**Run 2, `e52b0cd2`.** Pinned worktree checked out with `core.autocrlf=false`, venv `UV_LINK_MODE=copy`. The E2E ran after pytest, not beside it.

| Gate | Result | UTC | Baseline | Verdict |
|---|---|---|---|---|
| `UV_FROZEN=1 uv run --project api pytest api/ -q` | 4214 passed, 6 skipped, 8 deselected, 0 failed | 07:18:11-07:40:21Z | 4028 passed | PASS |
| `pnpm --filter web test` | 72 files, 715 passed | 07:18:11-07:19:26Z | 71 / 704 | PASS |
| `pnpm --filter web exec tsc --noEmit --incremental false` | rc 0 | 07:19:39Z | rc 0 | PASS |
| `cd web && pnpm build:islands` | rc 0 | 07:19:53Z | rc 0 | PASS |
| `pnpm --filter web build` | rc 0 | 07:21:04Z | rc 0 | PASS |
| `cd web && pnpm test:e2e pair-trading-screen pairs screener narrative contrast` | 46 passed, 3 failed: narrative.spec.ts:267, narrative.spec.ts:376, screener.spec.ts:79 | 07:40:24-07:44:09Z | 267, 376, screener.spec.ts:59 | PASS (79 flaky, below) |
| `git diff --stat a0315fcb..e52b0cd2 -- <Exit Gate forbidden list>` | empty | 07:18:11Z | empty | PASS |
| `git diff --check a0315fcb..e52b0cd2` | clean | 07:18:11Z | - | PASS |
| `validate-plan-artifact`, `validate-phase-stub` (this plan) | 0 failures, 0 warnings (LF checkout) | 07:18:11Z | - | PASS |
| `validate-umbrella-state`, `validate-phase-reports` (umbrella) | 0 failures, 0 warnings | 07:18:11Z | - | PASS |

- `screener.spec.ts:79` ("switching timeframe issues a new board request"): flaky, not a regression. It fails the same way as the baseline failure `screener.spec.ts:59`: `coin-panel-BTC` not visible within 15 s. `screener.spec.ts` run alone passed 11/11 twice on a temporary worktree of base `a0315fcb` (07:45:05Z, 07:47:20Z) and twice on `e52b0cd2` (07:48:48Z, 07:50:25Z). The baseline `:59` passes there too, so the board-load flake is environmental. Phase 02 changes no screener file: the web files changed since `ba73dd08` are `CollectionStatus.tsx`, its test and `web/lib/types/pair-trading/collection.ts`.

**Run 1, `ba73dd08`.**

| Gate | Result | UTC | Baseline | Verdict |
|---|---|---|---|---|
| `git diff --name-only fa7b608d..ba73dd08 -- web` | empty (no web file changed; vitest, tsc, islands, next build not re-run) | 06:33:37Z | - | n/a |
| `UV_FROZEN=1 uv run --project api pytest api/ -q` | 4207 passed, 6 skipped, 8 deselected, 0 failed | 06:33:31-06:58:25Z | 4028 passed | PASS |
| `cd web && pnpm test:e2e pair-trading-screen pairs screener narrative contrast` | 46 passed, 3 failed: narrative.spec.ts:192 (768px), narrative.spec.ts:267, narrative.spec.ts:376 | 06:33:31-06:38:43Z | 267, 376, screener.spec.ts:59 | PASS (192 flaky under load, below) |
| `git diff --stat a0315fcb..ba73dd08 -- <Exit Gate forbidden list>` | empty | 06:33:37Z | empty | PASS |
| `git diff --check a0315fcb..ba73dd08` | clean (the EOF blank line of the first EVL is fixed) | 06:33:37Z | - | PASS |
| `validate-plan-artifact`, `validate-phase-stub` (this plan) | 0 failures, 0 warnings | 06:33:57Z | - | PASS |
| `validate-umbrella-state`, `validate-phase-reports` (umbrella) | 0 failures, 0 warnings | 06:33:57Z | - | PASS |

- First attempt (shared worktree, started on `d2da021e`): E2E 06:08:07-06:12:22Z = 46 passed, the 3 baseline failures exactly. Full pytest 06:09:10-06:32:17Z = 4204 passed, 3 failed, discarded as torn: HEAD moved to `ba73dd08` at 06:10:10Z while it ran (the executor's red run of the Low tests was 06:08:31Z in the same worktree), and the 3 failures are exactly that commit's new tests (`test_prune_does_not_open_partitions_wholly_after_the_cutoff`, `test_a_failed_weekly_job_reruns_at_the_next_tick_and_is_not_persisted`, `test_a_keyless_401_stops_with_the_status_not_a_key_rejection`). All three pass in the pinned run.
- `narrative.spec.ts:192` ("removing a coin in the screener names the basket"): flaky under load, not a regression. It failed at 768px in the gate run and at 375px when re-run alone at 06:58:31Z, both while two full pytest suites ran on the PC; with the PC quiet it passed 3/3 twice on a temporary worktree of base `a0315fcb` (07:01:21Z, 07:03:25Z) and twice on `ba73dd08` (07:04:44Z, 07:06:06Z). It waits for the screener board's "remove ETH" button, the same board the baseline failure `screener.spec.ts:59` waits for. That test passed in the gate run. No web file and no screener or narrative path changed since `fa7b608d`.
- Validators: the pinned worktree checks files out with CRLF (`core.autocrlf=true`), and `validate-phase-stub` then fails on frontmatter (line 1 `---\r`). That comes from the checkout, not the plan: the result above is from the shared LF worktree at `ba73dd08`.
- Cleanup: all temporary worktrees removed from git and pruned. Run 2's folders (`p02evl-final`, `p02evl-base3`, venvs copied with `UV_LINK_MODE=copy`) deleted fully. `%TEMP%\p02evl-run3c` and `%TEMP%\p02evl-run4` each keep one file that could not be deleted: the `@next/swc-win32-x64-msvc` native binary. Run 1 left 184 `.pyd`/`.dll` files of its uv venvs under `%TEMP%\p02evl-delta` and `%TEMP%\p02evl-base2`. [INFERENCE] Those 184 are hardlinks to the uv cache that running processes have loaded (for example the deployed API), and the two swc binaries are still loaded by some process. All can be deleted once those processes stop.
- `web/e2e/.pair-trading-manifest.json` untracked and unstaged; no tracked file changed by any gate.
- Closing verdict for Phase 02 EVL: **PASS** at the final `1cab2dac` (API code certified at `bc1c6660`, unchanged since). Runs 1-4 show no failure beyond the baseline. The extra E2E failures (`narrative.spec.ts:192`, `screener.spec.ts:79`, `screener.spec.ts:102`) were each shown to be flaky: they pass alone on head and on base. Still open from the first EVL: User Confirmation, and O-18 registration after the merge.

### Preview fix: `/collection` speed and `sources[]` coverage (P02Execute, 21-11-26)

Main's pre-confirmation preview (`e52b0cd2`, API on a copy of the G7 store plus the H3 pilot `pair_trading` folder) found `/collection` taking 21-37 s (the web block timed out at 10 s) because every request read every Parquet file, and `sources[]` carrying `covered = 0` of 76 for every source. Tests first: red 15:13:26Z on `91fa5362`: 7 failed (6 summary tests, 1 router test; the empty-folder and concurrent-writer tests passed on the old code as guards). Commit `de243b8d`.

- `bar_store`: each series folder keeps `_summary.json`: per partition file its mtime and size, row count, first and newest bar, and the gaps inside it. `write_bars` and `prune` update it; `series_stats` (used by `/collection` and `coverage`) combines the entries in time order, adding one gap where the next partition's first bar is more than one step after the previous newest bar. An entry whose file's mtime or size no longer matches (a lost update between writers, a file changed by hand) or a missing summary is recomputed from that file alone and saved; a failed save (Windows sharing violation) only leaves an entry the next read recomputes. `rebuild_summaries()` brings a whole store up to date on one DuckDB connection; the collector runs it at start. `prune` removes a folder once no Parquet file is left.
- `/collection` `sources[]`: `covered` = coins (bar sources) or reference ids (conversion sources) with at least one stored bar on that source; a conversion source's `total` is the number of reference ids it serves (2 for kraken-spot), a bar source's stays the registry coin count.
- Tests (`test_bar_store_summary.py`): summary updated on write and on prune with no bar-file read afterwards, pruned-empty folder removed, rebuild from files, a lost update corrected, gap count at a day boundary (00:00 no gap, 00:01 one gap), four concurrent writers on one series; router `test_sources_count_coins_with_stored_bars_never_a_false_zero`. Two `test_fx_kraken` tests globbed `*` in a series folder and now glob `*.parquet`.
- Equivalence (throwaway script under `%TEMP%\pt_p02eq`, on a fresh copy of Main's preview store; the pilot cache and Main's copy were only read): 820 series folders, 2,106 Parquet files. `series_stats` old (every file) == new (summary) for 820 of 820 folders. `build_collection(now)` with the old vs the new `series_stats`: `bar_sources`, `conversion`, `budget`, `collector`, `generated_at` identical; `sources[]` identical except the intended `covered`/`total` (binance-spot 53/76, bybit-spot 59/76, kraken-spot 2/2, the others 0 because nothing is stored for them). In process: old 25.0 s, new 0.47 s. `rebuild_summaries()` on the store without summaries: 13.9 s (one connection; 44 s with one connection per folder in a first draft).
- HTTP on that copy (uvicorn on 127.0.0.1:8120, `SCREENER_CACHE_ROOT` = the copy): with summaries present, first call after start 0.59 s, then 0.40-0.43 s (5 calls). Without summaries (all `_summary.json` deleted, collector not started): first call 36.2 s (it builds and saves every summary once), then 2.9 s and 0.58 s. The collector start rebuild covers this; the README says so.
- Gates on `de243b8d` (code identical to the tested tree, plus the fx_kraken glob fix): full `UV_FROZEN=1 uv run --project api pytest api/ -q` 15:26:43Z-15:50:28Z: 4221 passed, 6 skipped, 8 deselected, 2 failed (the two fx_kraken glob tests, fixed in the same commit; `test_fx_kraken.py` 14 passed after); `api/tests/pair_trading` 318 passed, 3 deselected (15:51:34Z-15:54:20Z); `cd web && pnpm test:e2e pair-trading-screen pairs` 17 passed (15:54:20Z-15:56:06Z); `git diff --check a0315fcb..HEAD` clean. No web file changed (vitest, tsc, islands, next build not rerun).
- Review of `c9c7d3d8` (P02Review, 2026-11-21): the `/collection` fix closed; one High and two Lows outside the diff, fixed tests first (red 16:00:54Z on `c9c7d3d8`: 3 failed in `test_bar_store_reference.py`; the no-matching-market and no-collector-request tests passed as guards), commit `52578e52`:
  - High (`btc-reference` never collected; contract ruling REF 5 rule 8): `bar_store.series_owner()` resolves a reference whose market is a universe coin's verified current market to that coin's series folder (`btc-reference` binance-spot BTCUSDT -> `bitcoin/binance-spot/BTCUSDT`), with no second copy and no extra request; `read_bars` (and with it `read_usd_bars`) and the `/collection` conversion rows use it. A reference market no coin holds keeps its own folder and reads `not-collected-yet`. The collector already fetched only coins and `usdt-usd`/`usdc-usd`; a test pins that. The E2E fixture registry has no `bitcoin`, so its seeded `btc-reference` folder still serves (seed unchanged).
  - Low 1: `write_bars` takes a per-series lock file (`.write.lock`, `budget._Lock(path=...)`: stale-holder takeover, Windows unlink retry) around read-merge-replace and the summary entry, one partition at a time (held well under `LOCK_STALE_S`); `prune` takes it per partition too. Test: eight writers into one day file, all 48 bars survive, no gap.
  - Low 2: `prune` logs and leaves an empty series folder it cannot remove (Windows `PermissionError`) for the next run. Test.
  - Gates on `52578e52`: `api/tests/pair_trading` 323 passed, 3 deselected (16:03:08Z-16:05:54Z); `cd web && pnpm test:e2e pair-trading-screen pairs` 17 passed (16:05:54Z-16:07:50Z); `UV_FROZEN=1 uv run --project api pytest api/ -q` 4228 passed, 6 skipped, 8 deselected, 0 failed (16:07:50Z-16:30:38Z); `git diff --check a0315fcb..HEAD` clean. No web file changed.
- Collection block readability (owner request 2026-11-21 via Main, after viewing the preview of `bc1c6660`): only `CollectionStatus.tsx` and its test changed. Tests first: red 16:51:46Z on `bc1c6660`: 8 vitest cases failed; green 16:53:00Z (15 passed). The visual check then showed two more problems (paths written with doubled backslashes were not shortened; the conversion tables repeated "(stale)" because their heading did not name the conversion source's state): two more cases red 17:00:18Z, green 17:00:43Z (17 passed). Commit `b00499cf`.
  - Tables use inline styles, as the other pair-trading components do (no new styling system, no colour): left-aligned captions, column padding, numbers right-aligned, `th scope="col"` headers and `th scope="row"` interval/host cells.
  - A cell names its state only when it differs from the state in its heading (bar sources: the source state; conversion tables: the conversion source's state from `sources[]`, now in the heading). A missing figure still reads its state phrase; budget cells read "no monthly allowance" / "not halted" instead of blank.
  - A source or conversion with no bar in any interval is one line naming the state, e.g. "Binance USD-M: not approved (not collected yet for 1m, 15m, 1h, 1d)".
  - Last error and last notice: a native `<details>` whose summary is time, job and a short reason (the exception type and message, paths cut to the file name, at most 140 characters); the full text is in the expanded body.
  - Visual check: own preview, API 127.0.0.1:8120 on a copy of Main's preview store (`%TEMP%\pt_p02vis\store`; the pilot cache untouched), web on :3120; Playwright screenshot of the expanded block at 1400 px: `C:/Users/jamir/AppData/Local/Temp/pt_p02vis/collection-block-1400.png`.
  - Gates on `b00499cf`: `pnpm --filter web test` 72 files, 721 passed (17:01:14Z); `tsc --noEmit --incremental false` rc 0 (17:02:49Z); `pnpm build:islands` rc 0 (17:03:05Z); `pnpm --filter web build` rc 0 (17:03:25Z); `pnpm test:e2e pair-trading-screen pairs` 17 passed (17:04:45Z-17:06:59Z); `git diff --check a0315fcb..HEAD` clean. No API file changed (pytest not rerun).
