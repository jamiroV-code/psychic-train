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
**Status**: ⏳ PLANNED
**Phase status:** ⏳ PLANNED
**Report destination:** process/features/pair-trading/active/pair-trading_16-11-26/phase-02-collection_REPORT_16-11-26.md (flat in the program task folder)
**SPEC (frozen):** process/general-plans/active/pair-trading_16-11-26/pair-trading_SPEC_16-11-26.md
**Contracts:** pair-trading-contracts_REF_16-11-26.md (sections 6, 8.1-8.3, 8.6, 9, 10, 14). **Ownership:** phase-blast-radius-registry.md (Phase 02 rows)

**TL;DR:** After this phase your PC collects price bars for every eligible coin with a verified market, at 1m, 5m, 15m, 1h, 4h and 1d, inside a share of each exchange's request limit that you approved, and keeps real gaps as gaps. Every bar can be read in US dollars through a dated, sourced conversion bar, with no peg assumed; where the conversion bar is missing the value reads "conversion unavailable". The status panel gains a collection block showing what is covered, the gaps, the conversion coverage, the budget use and whether the collector is alive. No chart is built here. Four things must be settled by you before any build: where the collector runs (D-PT-2), how long bars are kept (D-PT-4), the caller inventory (P-PT-INV) and the conversion source (P-PT-FX).

Quick links: [Purpose](#purpose) / [Entry Gate](#entry-gate) / [Checklist](#implementation-checklist) / [Acceptance Criteria](#acceptance-criteria) / [Exit Gate](#exit-gate) / [Verification Evidence](#verification-evidence) / [Handoff](#resume-and-execution-handoff)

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

### Owner decisions and prerequisites asked at entry (none is answered)

| ID | Question | Options | Recommendation |
|---|---|---|---|
| D-PT-2 | Where does the collector run? | A: inside the API (started in `lifespan`). B: its own process with a launcher and heartbeat. | B. Minute bars are forward-only for some sources; under A every API restart is a hole. Cost of B: one more scheduled task on your PC. The plan is executable for either answer (Step F has an A branch and a B branch; only one is built). |
| D-PT-4 | How long are bars kept? | REF 8.2 table: 1m and 5m 31 days, 15m 90 days, 1h and 4h 2 years, 1d all available. Or the north-star "about 200 bars" note. | REF 8.2 table. The decision-log edit is made by the Master Planner, not by this phase. |
| P-PT-INV | Written inventory of every caller of each exchange host | Produced at Step 0.3 from source plus your answers about machines outside this checkout | You confirm it and approve a share per host. |
| P-PT-FX | A conversion source for each non-USD quote | Candidates are validated at Step 0.5; none is validated today | You approve one source per quote. Without it the phase cannot reach VERIFIED. |
| Source approvals | One per bar source and per conversion source | REF 6 workflow | Asked one at a time after Step 0. |

### Bar-source order per coin (technical default, not an owner question)

The rule is fixed here; the resulting order is written into this plan at PLAN-SUPPLEMENT from the evidence measured at Step 0.4 (REF 6). For each coin, among approved sources where the coin has a `verified` market, the primary series is the first by: (1) 1m history depth available by documented backfill, (2) presence of `trade_count` and `taker_buy_base` in the documented bar shape, (3) lowest request weight per bar, (4) a quote with an approved conversion source. Provisional order to confirm or replace with that evidence [INFERENCE, not measured]: Binance USD-M, Binance spot, Bybit, Hyperliquid. A coin's secondary sources are still collected as their own series when the share allows; series are never merged (REF 8.1).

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

- Phase 01 is ✅ VERIFIED (identity registry reviewed by the owner, `common.py` with `BarInterval` frozen, source gate working). Phase 06 Stage 1 may be running; it shares no file with this phase except its own `sources.json` rows (`defillama-emissions`, and `coingecko-supply` if chosen).
- This plan's `## Validate Contract` is written by vc-validate-agent (PVL). Today it is a placeholder, so EXECUTE is blocked.
- Before EXECUTE, all recorded in the phase report: D-PT-2 answered; D-PT-4 answered and entered in the decision log by the Master Planner; P-PT-INV inventory confirmed by the owner with a share per host; P-PT-FX conversion source validated and approved for every non-USD quote used by an approved bar source; at least one bar source approved with `collect`, `retain` and `display` scope.
- Contract changes accepted on 16-11-26 and 17-11-26 and now in the REF and registry: `api/data/pair_trading/collector_jobs.py` is a shared entry file (holder 02, then 04); `identity.json` transfers 01 -> 02 for the `references` block (REF 5 rule 8); host shares live in the shared entry file `api/data/pair_trading/budget_shares.json`, created here and later extended by 04 (conditional), 05 and 06 Stage 2 with rows for hosts they newly call (REF 9, CR-05-1).
- The owner said "ENTER EXECUTE MODE" for Phase 02.
- A work branch from the agreed base, with a saved test baseline for that commit (pytest, vitest, tsc, island build, `pairs.spec.ts`, `pair-trading-screen.spec.ts`).
- Step 0 (research) needs no approval for reading documentation and terms pages. It makes no call to any candidate's data endpoint.

---

## Blast Radius

Exact list: `phase-blast-radius-registry.md`, section "Phase 02". Summary:

- New: `api/data/pair_trading/{budget,bar_store,bar_derive,usd_conversion,collector,collector_heartbeat}.py`; `bars_<source>.py` and `fx_<source>.py`, one per approved source only; `api/models/pair_trading/collection.py`, `api/analytics/pair_trading/collection.py`, `api/routers/pair_trading/collection.py`; `api/scripts/pair_trading_seed/collection.py`, `api/scripts/pair_trading_probe_bars.py`; `api/tests/pair_trading/test_budget*.py`, `test_bar_store*.py`, `test_bar_derive.py`, `test_usd_conversion.py`, `test_collector*.py`, `test_bars_*.py`, `test_fx_*.py`, `test_collection_router.py`, `fixtures/bars/**`; `web/components/pair-trading/status/CollectionStatus.tsx`, `web/lib/api/pair-trading/collection.ts`, `web/lib/types/pair-trading/collection.ts` and their vitest files.
- Only under option B: `deploy/pair-trading/start-pair-collector.ps1`, `register-collector-task.ps1`, `README-collector.md`.
- By transfer, own lines only: `api/routers/pair_trading/__init__.py` (one import, one include), `api/scripts/seed_e2e_pair_trading.py` (one call), `api/data/pair_trading/sources.json` (own rows), `api/tests/pair_trading/no_verdict.py` and `test_no_verdict_contract.py` (own models and requests), `web/components/pair-trading/status/SectionStatus.tsx` (mounts the collection block). Only under option A: `api/main.py` (one `start_from_env()`, one `stop_worker()`).
- By transfer as well (accepted contract changes): `api/data/pair_trading/collector_jobs.py` (created here; Phase 04 later adds one line), `api/data/pair_trading/identity.json` (this phase adds owner-reviewed rows in the `references` block only: `usdt-usd`, `usdc-usd`, one per non-USD quote in use, and `btc-reference`) and `api/data/pair_trading/budget_shares.json` (created here with one owner-approved row per host this phase's bar and conversion adapters call; later phases add only rows for hosts they newly call, REF 9).
- Risk tier: RT4 (a new long-running process or worker on the owner's PC, new external hosts, new store). Registering a scheduled task is an owner action and a hard stop.
- Not touched: the registry's forbidden list, in particular `api/data/ccxt_adapter.py`, `api/data/cache.py`, `api/data/freshness.py`, `api/data/refresh_worker.py`, `cache/ohlcv/**`, `api/data/cache/perp/**`, `deploy/start-collector.ps1`, `deploy/register-tasks.ps1`, `deploy/README.md`, `.github/**`, `api/pyproject.toml`. `web/e2e/pair-trading-screen.spec.ts` is not held by this phase; the E2E assertion for the collection block is written by Phase 03 when it holds that file.

---

## Implementation Checklist

Each step ends with its own test gate; fix inside the step before moving on. Names are from the contracts REF; do not rename. No test reaches the network; every test module that can reach a cache path has a module-level autouse fixture depending on `isolated_cache`.

### Step 0 - Pre-phase research (RESEARCH loop step; present findings and STOP)

- [ ] 0.1 Re-read the EXISTING symbols in the Overview table and the Phase 01 report; record drift. Confirm `BarInterval`, `Sourced`, `Provenance` and `sources.permits` are as REF sections 4 and 6.
- [ ] 0.2 Re-read each candidate bar source's documentation and terms (read-only): documented rate limits and weights, kline shape, history depth per interval, maximum bars per request, whether `trade_count` and taker-buy volume exist, and the native quote of each market. Limits recorded on 15-11-26 to confirm: Hyperliquid 1200 weight per minute per IP with `candleSnapshot` 20 + 1 per 60 candles; Binance spot 6000 per minute; Binance USD-M 2400 per minute. For Hyperliquid, record from the venue's own documentation what the price is quoted in; do not assume it.
- [ ] 0.3 **P-PT-INV.** Write `phase-02-caller-inventory_REF_16-11-26.md` in the program folder: one row per caller per host (`api.binance.com`, `fapi.binance.com`, `api.bybit.com`, `api.hyperliquid.xyz`, each conversion candidate's host) with process, machine, cadence, weight per call and weight per minute at peak. Known from source: the refresh worker (900 s tick) and request-time fetches through `ccxt_adapter._exchange()`, `hyperliquid_narrative_adapter`, `attention/spot_volume.py` (daily), `attention/exchange_volume.py`, the perp lane's hourly snapshot (read its plan read-only). Listed as questions for the owner: APIs running from other worktrees, the `mysite-feeder` checkout, the future home server. End with a proposed share per host = documented limit minus the inventoried peak minus headroom, and the arithmetic shown.
- [ ] 0.4 Weight plan: for each interval and source, requests and weight per sweep for the current eligible count, the sweep cadence, and the one-time backfill cost for the D-PT-4 retention. Show that the steady state plus backfill pacing fits the proposed share with the arithmetic. Fill the bar-source order from this evidence.
- [ ] 0.5 **P-PT-FX.** For each non-USD quote used by a candidate bar source (expected USDT and USDC), list candidate conversion sources that have a real US-dollar market for that quote, and for each record: documented endpoint, intervals offered, history depth per interval, whether 1m, 15m, 1h and 1d all exist (5m and 4h are derived), terms read, rate limit. A candidate that lacks an interval makes that interval `conversion-unavailable` for that quote; say so. No candidate is validated today and none is named as chosen here.
- [ ] 0.6 Decide derive-at-read or derive-at-write for 5m and 4h (default: at read, from stored 1m and 1h bars, so there is no second copy to keep consistent), and the on-disk partition layout under `cache/pair_trading/bars/`.
- [ ] 0.7 Confirm with the perp plan (read-only) that nothing here reads, writes or locks `cache/perp/**` and that the section works with the perp lane absent.
- [ ] 0.8 Check planned file, field and copy names against the three existing guard tests and the section gate's word lists (REF 13).
- [ ] 0.9 Record the test baseline. Present findings, the inventory, the weight plan and the D-PT-2, D-PT-4, P-PT-INV, P-PT-FX and source-approval questions to the owner. PAUSE.

### Step A - Venue budget ledger (first build step; later phases depend on it)

- [ ] A1. `api/data/pair_trading/budget.py`: `acquire(host, weight, *, caller, timeout_s) -> Grant | Refused`, `report(host, *, used_weight_header, status)`, `snapshot() -> dict[str, HostBudget]`. File-backed ledger `cache/pair_trading/_budget/<host>.json` with a lock file; rolling one-minute window; injectable clock. Shares are read from `api/data/pair_trading/budget_shares.json` (REF 9 shape: documented limit, unit, window, approved share, documentation reference, adding phase, approval reference and date per host) through `load_shares(path=None)`; tests pass a fixture path, so no environment name is added. `budget.py` holds no host table of its own. An unknown host is refused, not defaulted; a malformed row fails loudly with the host named.
- [ ] A1a. `budget_shares.json`: one row per host this phase's approved bar and conversion adapters call, with the share from the P-PT-INV inventory (Step 0.3) and the owner's approval reference. Hosts of later phases are not pre-filled.
- [ ] A2. `report()`: a used-weight header is treated as the IP-wide figure, and when it is above the ledger's own count the ledger adopts it and slows down; status 429 or 418 halts that host for a back-off period for every caller of the ledger, with the halt time stored and returned by `snapshot()`.
- [ ] A3. Tests `test_budget.py` (fake clock): grants never exceed the share inside any rolling minute; a request above the remaining share waits then is `Refused` at `timeout_s`; the header above the local count slows grants; 429 and 418 halt the host and other hosts continue; halt ends after the back-off; the window rolls; an unknown host (no row in the share file) is refused; a malformed share row fails loudly; `snapshot()` reports share, used, halted-until and last header.
- [ ] A4. `test_budget_processes.py`: two processes acquiring against one ledger directory never jointly exceed the share (real lock file, temp directory); a stale lock left by a killed process is recovered.
- [ ] A5. The module docstring states the coordination scope exactly as REF 9: it counts only callers that import it. Run the touched test files - green.

### Step B - Bar store

- [ ] B1. `api/data/pair_trading/bar_store.py`: one series per `(coin_id, source_id, market)` under `cache/pair_trading/bars/`; row exactly as REF 8.1 (`ts_open`, `open`, `high`, `low`, `close` in native quote per one coin, `volume_base`, `volume_quote`, `trade_count`, `taker_buy_base`, `source_id`, `market`, `quote`, `fetched_at`); `write_bars(...)` atomic (temp file + `os.replace`), idempotent on `ts_open`, rejects a bar off the fixed grid, a bar not yet completed and a row with a quote different from the series' quote.
- [ ] B2. `read_bars(coin_id, interval, start, end, *, source_id=None) -> BarSeries` through a UTC-pinned connection; `gaps` computed on the fixed grid between `first_bar` and the newest completed bar; `state` from the identity state first (`identity-unverified` and `no-market-data-source` return no frame), then `not-collected-yet`, `stale` per the source's `stale_after_seconds`, `source-unavailable` with the last good bars and `unavailable_since`. `primary_series(coin_id, interval)` from the source order; `coverage(interval)`.
- [ ] B3. `api/data/pair_trading/bar_derive.py`: 5m from 1m and 4h from 1h on the UTC grid; a derived bar exists only when every constituent exists; open of the first, close of the last, max high, min low, summed volumes and counts, `null` where any constituent field is `null`.
- [ ] B4. Retention (D-PT-4): `prune(now)` removes bars older than the approved period per interval and nothing else; the retention table is one constant citing the decision-log entry. After pruning, `first_bar` moves forward and no gap is reported for the pruned span.
- [ ] B5. Tests `test_bar_store.py` (write then read back across the Parquet and DuckDB boundary with timestamps equal to the second and in UTC; idempotent rewrite; off-grid and incomplete bars rejected; a two-bar hole yields one gap with its exact start and end; no row is created for a gap; a series is never completed from another source), `test_bar_store_states.py` (each state above, one case each), `test_bar_store_retention.py` (boundary bar kept, older removed, per interval), `test_bar_derive.py` (hand-computed 5m and 4h bars; one missing constituent gives no derived bar; `null` propagation).
- [ ] B6. Run the touched test files - green.

### Step C - Quote to US-dollar conversion (REF 8.6, frozen rule)

- [ ] C1. `api/data/pair_trading/usd_conversion.py` and `bar_store.read_usd_bars(...) -> UsdBarSeries`: `quote == "USD"` gives factor exactly 1 with `fx_source_id` null; any other quote joins the verified `<quote>/USD` conversion bar with the same interval and the same `ts_open`: `open_usd = open * fx_open`, `close_usd = close * fx_close`, `volume_usd = volume_quote * fx_close`. A missing conversion bar gives null US-dollar values, a `conversion_gaps` entry and state `conversion-unavailable` for that bar. No earlier, later, daily or constant rate is ever substituted.
- [ ] C2. Conversion series are stored by `write_bars` as their own series; derived 5m and 4h conversion bars use `bar_derive` with the same all-constituents rule. `prov` on a converted series carries `quote`, `fx_source_id` and `fx_observed_at`.
- [ ] C3. A quote with no approved conversion source: native bars are still collected and readable through `read_bars`; `read_usd_bars` returns every bar `conversion-unavailable` with the reason naming the quote.
- [ ] C4. Tests `test_usd_conversion.py` with the REF 8.6 fixture set (one USD-quoted coin, one USDT-quoted coin, one USDC-quoted coin, conversion bars that differ from 1 and move, one missing conversion bar), hand-computed: USDT bar open 100 close 120 with conversion open 1.000 close 0.999 gives `open_usd` 100.00 and `close_usd` 119.88; USDC bar open 50 close 45 with conversion open 1.000 close 1.001 gives 50.000 and 45.045; `volume_quote` 1,000 with `fx_close` 0.999 gives `volume_usd` 999.0; the USD coin is unchanged with `fx_source_id` null; the bar whose conversion bar is missing has null US-dollar fields and the neighbouring bars are unaffected; a conversion bar one interval earlier is proven not to be used; a later corrected conversion bar changes the US-dollar read and leaves the stored native bar byte-identical.
- [ ] C5. `identity.json`, `references` block (REF 5 rule 8): rows `usdt-usd` and `usdc-usd` (one per non-USD quote in use) pointing at the approved conversion markets, and `btc-reference` (pointing at the same verified markets as BTC's universe row when BTC is eligible), each with the normal row shape, evidence and `checked_at`. The owner reviews these rows before they are used. Reference ids are never shown as universe coins and never counted in coverage; `read_bars`, `read_usd_bars`, `primary_series`, `markets_for` and `verified_market` accept them (REF 8.3). Tests in `test_usd_conversion.py` and `test_bar_store.py`: a reference id reads like any series; it is absent from `/universe` and from every coverage count; an `unverified` reference row yields `identity-unverified` and no conversion.
- [ ] C6. Run the touched test files - green.

### Step D - Source adapters (one per validated and approved source; none before approval)

- [ ] D1. `sources.json`: this phase's rows only. Each bar source and conversion source row gets its approval record (`status`, `date`, `scope`, `record_ref` pointing at the phase report), `stale_after_seconds` and validated hosts. A candidate the owner did not approve stays `pending` and gets no adapter file.
- [ ] D2. `bars_<source>.py` per approved bar source: `fetch_bars(market, interval, start, end) -> list[row]`. Order inside every call: `sources.permits(source_id, "collect")` (refusal returns `source-not-approved` and constructs no client), `budget.acquire(host, weight, ...)`, the request, `budget.report(...)`. Allow-list projection of the documented fields; prices divided by the identity `multiplier` through `identity.to_coin_units`; the still-open bar is dropped; only the fetched intervals 1m, 15m, 1h, 1d are requested.
- [ ] D3. `fx_<source>.py` per approved conversion source: same order and rules, producing conversion bars for 1m, 15m, 1h, 1d.
- [ ] D4. Tests `test_bars_<source>.py`, `test_fx_<source>.py` on recorded-shape fixtures under `fixtures/bars/`: projection keeps only the allow-listed fields; a thousand-unit market is stored per coin (hand-computed); the open bar is dropped; an unapproved source constructs no client (injected factory asserted not called); `acquire` is called before the request and `report` after it, including on an error status; a `Refused` grant makes no request; a 429 is reported and returns `source-unavailable`, not an exception that stops the sweep. One opt-in `-m integration` real-shape pin per adapter, never run by default.
- [ ] D5. `api/scripts/pair_trading_probe_bars.py` (owner PC, read-only network, approved sources only, goes through the ledger, stops at the first 429): fetches a small fixed sample per source and interval, compares the shape with the fixtures, measures history depth and used weight, writes a dated report under `cache/pair_trading/probe_bars/`. It writes nothing to the bar store.
- [ ] D6. Run the touched test files - green.

### Step E - Collector core (independent of FastAPI; usable for either D-PT-2 answer)

- [ ] E1. `api/data/pair_trading/collector.py`: `Job` (`name`, `host`, `cadence_s`, `priority`, `run(ctx) -> JobResult`), `run_once(now, jobs)`, `run_forever(jobs, *, clock, sleep, stop)`, `start_from_env()` / `stop_worker()` (thin wrappers used only by option A), and `main()` for `python -m api.data.pair_trading.collector` (option B). Clock, fetch and sleep are injected. No import of FastAPI or of `api/main.py`.
- [ ] E2. Built-in jobs: forward sweep per fetched interval over every `(coin, source, market)` with a verified identity; backfill at the lowest priority, paced so steady-state sweeps are never starved; conversion-series sweep with the same cadence as the price sweep of the same interval; prune once a day. A coin failing does not stop the sweep; a host halted by the ledger is skipped until its back-off ends and the skipped span is left as a gap.
- [ ] E3. `collector_heartbeat.py`: heartbeat file under `cache/pair_trading/_collector/` with last tick, last sweep per interval, last error, process id and placement (`in-api` or `process`); a single-instance lock so two collectors on one PC cannot run together. `PAIR_TRADING_COLLECTOR` off (the default under pytest and in the E2E env) means nothing starts.
- [ ] E4. **Job registration for Phase 04.** `api/data/pair_trading/collector_jobs.py` (shared entry file, REF 3): one explicit ordered list of job factories, read by `collector.py`; this phase writes the bar and conversion job lines. Phase 04 later adds one line for its activity job and never edits `collector.py`. No discovery mechanism. A job receives a context with the ledger, the clock, `sources.permits` and a status recorder, so an activity job follows the same permit, acquire, request, report order.
- [ ] E5. Tests `test_collector.py` (fake clock, fake adapters): a full simulated day of sweeps for the current eligible count stays inside every host share at every rolling minute; backfill yields to forward sweeps; a failed coin is recorded and the rest continue; a halted host is skipped and resumes; a restart leaves a real gap and does not fill it; an injected extra job registered through the hook runs on its cadence and its failure does not stop bar sweeps; with the flag off nothing runs. `test_collector_heartbeat.py`: heartbeat fields, stale heartbeat reads as not running, second instance refused.
- [ ] E6. Run the touched test files - green.

### Step F - Collector placement (build exactly one branch, per D-PT-2)

- [ ] F-A (option A, in-API). `api/main.py`: one `start_from_env()` and one `stop_worker()` in `lifespan`, nothing else. Test `test_collector_placement.py`: with the flag on the worker starts and stops with the app; with it off it does not. The report states that every API restart is a hole in forward-only minute data.
- [ ] F-B (option B, separate process; recommended). `deploy/pair-trading/start-pair-collector.ps1` (launches `python -m api.data.pair_trading.collector` with the same env pattern as the existing collector launcher), `register-collector-task.ps1` (written, **not run** by the worker), `README-collector.md` (start, stop, heartbeat location, what a gap after downtime looks like). `api/main.py` is not edited. Test: `main()` runs one tick with injected clock and exits cleanly on stop. Registering the scheduled task is done by the owner; the proposed text for `deploy/README.md` is handed to the Master Planner.
- [ ] F2. Run the touched test files - green.

### Step G - `/collection` and the status-panel block

- [ ] G1. `api/models/pair_trading/collection.py`, `api/analytics/pair_trading/collection.py`, `api/routers/pair_trading/collection.py`: `GET /api/pair-trading/collection` from the store, the ledger snapshot and the heartbeat only (no provider call): per source and interval coins covered, first and last bar, gap count; conversion coverage per quote and interval; last sweep; budget share, use and halt per host; collector state (`running`, `not-running`, `not-started`) with placement and last tick; `sources`, `generated_at`. Every figure that can be missing is `Sourced`.
- [ ] G2. `api/routers/pair_trading/__init__.py`: one import and one include. Gate lists in `no_verdict.py` and `test_no_verdict_contract.py`: this phase's models and seeded request.
- [ ] G3. Tests `test_collection_router.py`: shapes; a source with no bars reads `not-collected-yet`, not zero; a halted host is shown with its time; a stopped collector reads `not-running` with the last tick; a failed source reads `source-unavailable` with `unavailable_since` and the last good bar time while other sources are unaffected; conversion coverage shows the quote with a missing conversion bar; the path list under `/api/pair-trading/` is the Phase 01 paths plus `/collection`.
- [ ] G4. Web: `web/lib/types/pair-trading/collection.ts`, `web/lib/api/pair-trading/collection.ts`, `web/components/pair-trading/status/CollectionStatus.tsx`, mounted by one line in `SectionStatus.tsx`. It shows per source the intervals, coverage counts, newest bar age, gap count, conversion coverage per quote, budget use against the share, and the collector state. It is a block in the status panel: no page, no tab, no link in `views.ts`. The web app computes nothing.
- [ ] G5. Vitest: render branches (collected, `not-collected-yet`, stale, source unavailable since, host halted, collector not running, conversion unavailable for a quote, API error keeps the last data with a dated note); rendered-copy check against the forbidden word list; mutation-check each distinct branch once.
- [ ] G6. Run the touched API tests, `pnpm --filter web test` for the touched files, then `pnpm --filter web exec tsc --noEmit --incremental false` - green.

### Step H - Seeder, owner-PC probe and full gates

- [ ] H1. `api/scripts/pair_trading_seed/collection.py` (`seed(today) -> dict`, `check(facts) -> list[str]`), one explicit call added to `seed_e2e_pair_trading.py`. It writes through `write_bars`: bars at all four fetched intervals for the Phase 01 fixture coins quoted in USD, USDT and USDC and for the BTC reference series; conversion series for USDT and USDC that differ from 1 and move; one missing conversion bar; one coin with a two-bar gap; one verified coin with no bars; a ledger snapshot and a heartbeat. `check()` fails naming any missing state. Test `test_seed_collection.py` proves `check()` fails when a designed state is removed.
- [ ] H2. Owner runs `pair_trading_probe_bars.py` on the PC for each approved bar and conversion source; the report path, the measured history depths and the used weight are recorded.
- [ ] H3. Owner-PC collection probe: the collector runs for at least one full hour on the real approved sources in the chosen placement. Recorded: weight used per host against the share (peak rolling minute), bars written per interval, `/collection` output, one US-dollar read for a USDT coin and a USDC coin with the conversion bar shown, and that no file under `cache/ohlcv/` or `cache/perp/` changed.
- [ ] H4. Full gates once (Exit Gate). The E2E assertion that the status panel shows the collection block is carried by Phase 03 (which holds `pair-trading-screen.spec.ts` next); this phase's Playwright run is regression only.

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
| P02-9 (D-PT-2) | The collector core is the same code in either placement; with the flag off nothing starts | `test_collector.py`, the built branch of Step F |
| P02-10 (D-PT-4) | Retention removes only bars older than the approved period | `test_bar_store_retention.py` |
| P02-11 (job list) | A job added by one line in `collector_jobs.py` runs without any edit to `collector.py` | `test_collector.py` extra-job case |
| P02-12 (part of AC-19) | No verdict field, value or wording in `/collection` or the collection block | `test_no_verdict_contract.py` with this phase's lists; vitest rendered-copy check |
| P02-13 (C-9, Out Of Scope) | The screener's bar files, `cache.Timeframe`, `/pairs` and the perp cache are unchanged | `git diff --stat` gate; probe H3 file check |
| P02-14 (real data) | Real bars and real conversion bars from approved sources are in the store on the owner's PC | probes H2 and H3 (Hybrid) |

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

git diff --stat <base>..HEAD -- api/data/ccxt_adapter.py api/data/cache.py api/data/freshness.py api/data/refresh_worker.py api/routers/pairs.py web/app/pairs api/analytics/attention api/data/attention deploy/start-collector.ps1 deploy/register-tasks.ps1 .github
# Expected: empty
```

- All checklist items checked, with exactly one branch of Step F built and the other recorded as not built.
- D-PT-2, D-PT-4, P-PT-INV, P-PT-FX and each source approval recorded in the report with dates.
- Owner-PC probes H2 and H3 recorded: peak weight per host below the share, real bars and real conversion bars present, a USDT coin and a USDC coin readable in US dollars.
- Regression: Phase 01 gates, `/pairs` E2E and the screener tests pass unchanged.
- Independent tester re-ran the gates; the owner confirmed the collection block on the PC (User Confirmation).
- Phase report written to the report destination above.

What green proves: collection inside the approved share, an honest store, and the conversion rule. What it does not prove: any chart, return, ratio or activity figure; that callers outside the ledger stay within their own use.

---

## Blockers That Would Justify BLOCKED Status

- Phase 01 not VERIFIED, the validate-contract still a placeholder, or no "ENTER EXECUTE MODE" from the owner.
- D-PT-2, D-PT-4 or P-PT-INV unanswered.
- P-PT-FX: no conversion source validated and approved for a non-USD quote in use. Native bars can be collected, every US-dollar figure reads "conversion unavailable", and the phase stays below VERIFIED. A conversion source that lacks a needed interval is reported to the owner the same way.
- No bar source approved, or an approved source whose measured weight cannot fit the share for the eligible count.
- The owner has not reviewed the `references` rows in `identity.json` (Step C5): conversion and the BTC reference stay `identity-unverified`.
- The inventory shows the share cannot be set safely because a caller outside this checkout is unknown and the owner cannot state it.
- A needed edit falls outside the Phase 02 registry rows, or would change a forbidden file.
- An existing guard test, `pairs.spec.ts` or a Phase 01 gate fails because of this phase's change.

---

## Phase Loop Progress

Orchestrator reads this before deciding which subagent to spawn next. The canonical 7-step inner loop
`R → I → P → PVL → E → EVL → UP` SKIPS SPEC (SPEC ran once in the outer program loop).

- [ ] 1. RESEARCH — research-agent: Step 0 done; Phase 01 report read; test context loaded; plan drift checked; inventory and candidate findings shown to the owner
- [ ] 2. INNOVATE — innovate-agent: approach confirmed against the contracts REF (derive at read or write, partition layout); Decision Summary written
- [ ] 3. PLAN-SUPPLEMENT — plan-agent: this plan updated with the bar-source order, the approved shares, the chosen Step F branch and the approved source list; Inner Loop Refresh Note if sections changed (or "n/a — research clean")
- [ ] 4. PVL — vc-validate-agent: full V1-V7; validate-contract written per `.claude/skills/vc-validate-findings/references/example-validate-output.md` (Status / Gate / Plan updates applied / Execute-agent instructions / Test gates / High-risk pack / Backlog artifacts / Known gaps / Accepted by); then STOP for the owner
- [ ] 5. EXECUTE — only after the owner's "ENTER EXECUTE MODE" for Phase 02; all checklist items done; per-step test gates green
- [ ] 6. EVL — independent tester: all gates green; regression checked; EVL HANDOFF SUMMARY written
- [ ] 7. UPDATE PROCESS — phase report written, umbrella state updated, commit done; then STOP for the owner

**Validate-contract required before execute.** If step 4 (PVL) is unchecked or `## Validate Contract`
reads "(placeholder — vc-validate-agent writes this section before EXECUTE)", the orchestrator must
spawn vc-validate-agent first. A partial contract missing Plan updates applied / Execute-agent
instructions / Test gates is treated as a placeholder. This program is supervised: a written contract
is still not permission to execute.

---

## Touchpoints

- Created: the Phase 02 rows of `phase-blast-radius-registry.md` (listed under Blast Radius above); the reference file `phase-02-caller-inventory_REF_16-11-26.md` in the program folder.
- Edited by transfer, own lines only: `api/routers/pair_trading/__init__.py`, `api/scripts/seed_e2e_pair_trading.py`, `api/data/pair_trading/sources.json`, `api/tests/pair_trading/no_verdict.py`, `test_no_verdict_contract.py`, `web/components/pair-trading/status/SectionStatus.tsx`; `api/main.py` only under option A.
- Read only: `api/data/cache.py` helpers, `api/data/attention_collector.py`, `deploy/start-collector.ps1`, `api/data/ccxt_adapter.py`, `api/data/attention/spot_volume.py`, `exchange_volume.py`, the perp plan, `api/data/pair_trading/identity.py`, `sources.py`, `api/models/pair_trading/common.py`.
- External hosts (only after approval): the approved bar sources' hosts and the approved conversion sources' hosts.

---

## Public Contracts

- New: `GET /api/pair-trading/collection`; `bar_store.read_bars`, `read_usd_bars`, `primary_series`, `coverage` (REF 8.3), accepting the reference ids `usdt-usd`, `usdc-usd`, `btc-reference`; `budget.acquire`, `report`, `snapshot`, `load_shares` (REF 9) and the reviewed share file `budget_shares.json`; the collector `Job` type and the explicit job list `collector_jobs.py`; cache subtrees `cache/pair_trading/bars/`, `_budget/`, `_collector/`, `probe_bars/`; flag `PAIR_TRADING_COLLECTOR`; under option B the launcher `deploy/pair-trading/start-pair-collector.ps1`.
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
| `test_no_verdict_contract.py` with this phase's models and request + vitest rendered-copy check + three existing guards | Fully-Automated | part of AC-19 |
| Owner-PC `pair_trading_probe_bars.py` reports and the one-hour collection probe (peak weight below share, real bars and conversion bars) | Hybrid | C-10, C-12 on real sources; real-data requirement for VERIFIED |
| `git diff --stat` on forbidden paths empty; `pairs.spec.ts` unchanged and green | Fully-Automated | AC-1 regression; SPEC Out Of Scope |

Manual test for the owner after EVL: open `/pair-trading`, open the status panel, read the collection block (each source's newest bar age, gap count, conversion coverage, budget use against the share, collector state), then stop the collector for a few minutes, start it, and confirm the downtime shows as a gap and not as filled bars.

---

## Test Infra Improvement Notes

(none identified yet)

---

## Resume and Execution Handoff

- Selected plan file path: `process/features/pair-trading/active/pair-trading_16-11-26/phase-02-collection_PLAN_16-11-26.md`
- Last completed step: not started (plan drafted 16-11-26)
- Validate-contract status: pending
- Supporting context files loaded: the umbrella plan; `pair-trading-contracts_REF_16-11-26.md`; `phase-blast-radius-registry.md`; the Phase 01 plan; the frozen SPEC. To load at RESEARCH: `process/context/all-context.md`, `architecture.md`, `operating-instructions.md`, `north-star.md`, `decisions.md`, `data-sources/all-data-sources.md`, `tests/all-tests.md`, the Phase 01 report
- Execute anchor: `process/features/pair-trading/active/pair-trading_16-11-26/phase-02-collection_PLAN_16-11-26.md`
- Supporting phase files: `process/features/pair-trading/active/pair-trading_16-11-26/pair-trading-contracts_REF_16-11-26.md`, `process/features/pair-trading/active/pair-trading_16-11-26/phase-blast-radius-registry.md`, `process/features/pair-trading/active/pair-trading_16-11-26/pair-trading-umbrella_PLAN_16-11-26.md`
- Contract changes: CR-PT-02-1 (`collector_jobs.py`) and CR-PT-02-2 (`identity.json` `references` block) accepted by the contract owner on 16-11-26; CR-05-1 resolved 17-11-26 (host shares in the shared file `budget_shares.json`, created by this phase, read by `budget.py`); none open
- Next step: after Phase 01 is VERIFIED and the owner confirms, spawn the research agent for RESEARCH (Step 0). Do not call any candidate's data endpoint before its approval; do not execute without the owner's "ENTER EXECUTE MODE" for Phase 02 (RIPER-5).

---

## Validate Contract

(placeholder — vc-validate-agent writes this section before EXECUTE)
