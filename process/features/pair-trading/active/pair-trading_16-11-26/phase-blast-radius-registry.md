---
name: registry:pair-trading-phase-blast-radius
description: "Pair Trading program: exact source-file ownership per phase, shared entry points with holder and transfer order, forbidden files and dependencies."
date: 16-11-26
metadata:
  node_type: memory
  type: reference
  feature: pair-trading
---

# Pair Trading - Phase Blast-Radius Registry

**TL;DR:** Every source path this program may create or change has one owning phase, or, for a short list of shared entry files, one holder at a time with a recorded transfer order. All paths are PROPOSED (none exists on 16-11-26) unless marked EXISTING. A phase plan may list only paths from its own rows. Names and interfaces: `pair-trading-contracts_REF_16-11-26.md` (same folder).

Status: Phase 01 rows are built and ✅ VERIFIED (17-11-26, owner User Confirmation; code `9d424f0a`, review fixes `2f51f623`, reviewed registry `c3792419`). Phase 02 rows are built and ✅ VERIFIED (21-11-26, owner User Confirmation; code final `1cab2dac`, API certified `bc1c6660`; report `phase-02-collection_REPORT_16-11-26.md`). Phase 03 rows are built and ✅ VERIFIED (27-11-26, owner User Confirmation; code final `ffc3ee90`, API certified `689dfc97`; report `phase-03-screen_REPORT_16-11-26.md`). Phase 06 Stage 1 rows are built and ✅ VERIFIED (28-11-26, owner confirmation; code `31fbc4aa`; report `phase-06-supply_REPORT_16-11-26.md`, Stage 1 section); Phase 06 Stage 2 rows are `claimed (plan stage)`. Every other phase entry is `claimed (plan stage)`, and none of their files has been modified.

The finished workspace has exactly three views: Screen (`/pair-trading`), Pair (`/pair-trading/pair`), Timeline (`/pair-trading/timeline`), plus shared surfaces that are not views: the section status panel, the headline side lane, the coin detail drawer and the selection bar. API modules (`universe`, `collection`, `screen`, `pair`, `headlines`, `supply`, `timeline`, `conditions`) are separate files; they are not tabs.

## Rules

1. One owner per path. A shared entry file has one holder at a time; the holder changes only when the holding phase is VERIFIED and the next phase enters EXECUTE. A holder adds only its own lines and never rewrites another phase's lines.
2. Registration is explicit (one import and one call or include per module), as in `api/main.py` today. No discovery mechanism.
3. A phase needing a path outside its rows stops and asks the contract owner; it does not edit and report afterwards.
4. Test files follow their subject: a phase owns the tests for its own modules.
5. Plan, report and reference files of a phase are owned by that phase inside this folder and are not listed below.

## Forbidden for every phase (EXISTING, never edited)

- `/pairs`: `api/routers/pairs.py`, `api/models/pairs.py`, `api/analytics/cointegration/**`, `api/data/pairs_universe.json`, `api/data/pairs_universe.py`, `web/app/pairs/**`, `web/components/pairs/**`, `web/lib/api/pairs.ts`, `web/lib/types/pairs.ts`, `web/e2e/pairs.spec.ts`.
- Narrative eligibility and its data: `api/analytics/attention/**`, `api/data/attention/**`, `api/data/discovery.json`, `api/data/attention_narratives.json`, `api/data/attention_universe.json`, `api/routers/discovery.py`, `api/models/discovery.py`, `web/app/narrative/**`. Read through their public functions only.
- Screener and shared bar path: `api/data/ccxt_adapter.py`, `api/data/cache.py`, `api/data/freshness.py`, `api/data/refresh_worker.py`, `api/analytics/screener_board.py`, `api/models/screener.py`, `api/routers/screener.py`, `web/app/screener/**`, `web/components/screener/**`, `web/islands/simple-lines.svelte`.
- Existing guards: `api/tests/analytics/test_no_verdict_symbols.py`, `api/tests/routers/test_screener_no_verdict_contract.py`, `api/tests/analytics/test_no_narrative_verdict_fields.py`.
- Existing seeders: `api/scripts/seed_e2e_cache.py`, `api/scripts/seed_e2e_equities.py`.
- Perp lane: anything under `api/data/perp/`, `api/analytics/perp/`, `api/routers/perp.py`, `api/scripts/collect_perp.py`, `web/app/perp/**`, `api/data/cache/perp/**`, `process/general-plans/active/perp-stance_10-11-26/**`, and the worktree `my_site-perp-stance-s1`.
- Harness and shared config: `.github/**`, `.gitignore`, `CLAUDE.md`, `AGENTS.md`, `process/context/**`, `process/MASTER-PLAN.md`, `process/development-protocols/**`, `deploy/README.md`, `deploy/register-tasks.ps1`, `deploy/start-api.ps1`, `deploy/start-collector.ps1`, `api/pyproject.toml`, `api/uv.lock`, `web/package.json` (a new dependency is a stop-and-ask).
- The frozen SPEC `process/general-plans/active/pair-trading_16-11-26/pair-trading_SPEC_16-11-26.md`.

## Default execution order

The program is supervised and advances one phase at a time. Default order: **01 -> 02 -> 03 -> 06 Stage 1 -> 04 -> 08 -> 05 -> 06 Stage 2 -> 07 -> 09** (owner decision 2026-11-21: Phase 03 follows Phase 02 and Phase 06 Stage 1 runs after Phase 03 on a branch from Phase 03's head; earlier, 20-11-26 R-4, Stage 1 followed Phase 02 directly). The owner may start 05 or 06 Stage 2 earlier, any time after 02, as long as only one phase is in EXECUTE or EVL. Phase 06 Stage 1 touches no shared entry file except its own rows in `sources.json` (`coingecko-supply`, approved 17-11-26; `coingecko-coin-profile`, approved 19-11-26; `curated-unlock-schedules`, `unlock-page-watch` and `xrpl-escrow`, the unlock source the owner chose on 18-11-26; and the rejection record of `defillama-emissions`), its own line in the shared sources-gate assertion below, and its own row-1 and row-4 lines in `collector_jobs.py` and in the shared job-list assertion below.

CoinGecko free plan (owner 19-11-26, REF 16): every CoinGecko Demo-key call goes through Phase 02's `budget.acquire`, so Phase 06 Stage 1's CoinGecko steps (rows 1 and 4, the shared client and store) run after Phase 02 is VERIFIED (done 21-11-26); Stage 1 runs after Phase 03 on a branch from Phase 03's head (owner decision 2026-11-21). Rows: 1 and 4 -> 06 Stage 1; 2 and 3 -> 04; 5, 6 and 7 -> 08; 8 -> 06 Stage 2; 9 -> 02. Attribution component -> 03. Storage (owner 20-11-26, REF 16.4, CR-CG-2 and CR-CG-3): every stored CoinGecko response value is written only through 06 Stage 1's `coingecko_store.py` (Windows DPAPI per-user encryption, 24 h stale line, 48 h prune, newest profile only); later CoinGecko rows import it and never write CoinGecko values themselves.

## Shared entry files: holder and transfer order

| File | First holder and edit | Transfer order (each adds its own lines only) |
|---|---|---|
| `api/main.py` (EXISTING) | 01: one import of `api.routers.pair_trading`, one `app.include_router(...)` after `pairs.router` | none. The owner chose the separate collector process (D-PT-2 B, 17-11-26), so Phase 02 does not edit this file. Since the UI adoption (O-UI-26, 26-11-26) the perps branch `claude/perp-rfc002-s2` is the holder of this file; Pair Trading adds only its own lines (the router import and include) |
| `api/routers/pair_trading/__init__.py` | 01: router with prefix, includes `universe.router` | 02 (`collection`), 03 (`screen`), 04 (`pair`), 08 (`conditions`), 05 (`headlines`), 06 Stage 2 (`supply`), 07 (`timeline`); actual order follows execution order |
| `api/scripts/seed_e2e_pair_trading.py` | 01: guard, universe seed and check | same phases, one explicit call each |
| `api/data/pair_trading/sources.json` | 01: every candidate row, all `pending` | each phase edits or adds only its own rows; 06 Stage 1 may edit its `coingecko-supply`, `curated-unlock-schedules`, `unlock-page-watch`, `xrpl-escrow` and `defillama-emissions` (rejection record) rows while another phase holds the file for a different row |
| `api/data/pair_trading/identity.json` | 01: eligible-coin rows, owner-reviewed (VERIFIED 17-11-26) | 02: owner-reviewed `references` rows (conversion markets, BTC reference) and, by transfer of the `coins` block (CR-PT-02-4), the owner-approved differences from identity probe v2 (REF 5 rules 9-12). A later phase may add market rows only for its own approved sources, with the same review. |
| `api/scripts/pair_trading_identity_probe.py`, `api/tests/pair_trading/test_identity_probe.py`, `api/tests/pair_trading/fixtures/identity/probe/**` | 01 (built, VERIFIED 17-11-26) | 02 for identity probe v2 (REF 5 rule 12, CR-PT-02-4): per-exchange CoinGecko tickers, Hyperliquid quote, eligible-list coin set, perp rules 9 and 10 |
| `api/models/pair_trading/universe.py`, `web/lib/types/pair-trading/universe.ts` | 01 (VERIFIED 17-11-26) | 02: only the added value `"price-consistency"` in `Evidence.method` and in the TypeScript `Evidence` union (CR-PT-02-3); no other line |
| Phase 01 data-pinning assertions (shared entry, R-1 18-11-26): `api/tests/pair_trading/test_identity.py::test_committed_registry_is_the_owner_reviewed_probe_proposal`, `test_sources_gate.py::test_real_file_rows_pending_except_probe_and_internal`, `test_universe_router.py::test_only_three_pair_trading_paths_exist`, `test_universe_router.py::test_section_without_a_snapshot_reads_missing_count_and_parity_false` | 01 (VERIFIED 17-11-26); the rest of each test file stays 01's | sequential holders, each editing only its own lines in that assertion: `test_committed_registry_...`: 02 (probe v2 differences, `references`). `test_real_file_rows_...`: 02 and 06 Stage 1 in execution order (18-11-26: 02 first, then 06 Stage 1), then each later phase that approves a row; every holder adds one module constant with its own approved ids (`PHASE02_APPROVED_IDS`, `UNLOCK_STAGE1_IDS`, ...) and two lines placed before the shared `assert approved == ...`: `assert <ITS_IDS> <= approved` and `approved -= <ITS_IDS>`; no existing line changes. `test_only_three_..._paths_exist`: each phase that adds a route adds only its own path (02 first) to the shared list `PHASE_01_PATHS` in `test_universe_router.py`; that list is the only exact `/api/pair-trading` path set in the test suite (T-P03-1, 22-11-26): no other test may hold an exact `/api/pair-trading` path set, a router test asserts only that its own paths are served. `test_section_without_a_snapshot_...`: 02 (`bars` rows and collection fields) |
| `api/data/pair_trading/collector_jobs.py` | 02: explicit job list (bar and conversion jobs; its identity-probe job, REF 16 row 9) | in execution order: 06 Stage 1 (CoinGecko rows 1 and 4, REF 16), 04 (CoinGecko rows 2 and 3), 08 (CoinGecko rows 5, 6, 7), 06 Stage 2 (CoinGecko row 8); each adds only its own job lines. Hand-off from 02 (R-4 20-11-26): the collector reads this file at start, so the owner restarts the collector after any pull that adds job lines; each later holder's live step names that restart |
| Job-list pin (shared entry, R-4 20-11-26; Phase 06 Stage 1 condition C4): `api/tests/pair_trading/test_collector.py::test_the_committed_job_list_is_explicit_and_ordered` | 02 (the assertion and its expected Phase 02 jobs); the rest of `test_collector.py` stays 02's | sequential holders, the `collector_jobs.py` chain: 02 -> 06 Stage 1 -> 04 -> 08 -> 06 Stage 2. Each holder appends only its own expected job factories, in its own order, from its own constant (same pattern as R-1 for `test_sources_gate.py`), and never edits or reorders another phase's lines. Append form (Phase 06 PVL refresh F5, 27-11-26): the pin is a literal list (`assert collector_jobs.JOB_FACTORIES == [collector.bar_sweep_jobs, ..., collector.identity_probe_jobs]`, `test_collector.py` lines ~290-293); each later holder defines one module constant with its own factories in order (for example `PHASE06_S1_FACTORIES = [supply_inputs_coingecko.collector_jobs, coingecko_coin_profile.collector_jobs]`) and appends ` + <ITS_FACTORIES_CONSTANT>` after the closing `]` of Phase 02's last line (later holders append after the previous holder's constant). Each factory returns a list of `collector.Job` |
| `api/data/pair_trading/budget_shares.json` | 02: one row per venue host its bar and conversion adapters call (P-PT-INV, owner-approved; REF 9), plus the `api.coingecko.com` row (owner 19-11-26: 9,500 per UTC month, 50 per 60 s; REF 16) | 05 (one row per announcement host without a row), 06 Stage 2 (one row per borrow host without a row); actual order follows execution order (Phase 04 adds no row, owner 2026-11-29); `budget.py` stays 02's alone; no later phase edits the `api.coingecko.com` row |
| `api/tests/pair_trading/no_verdict.py`, `test_no_verdict_contract.py` | 01: lists and the universe models and responses | each phase adds its own models, seeded requests and source-text fields |
| `web/components/shell/AppNav.tsx` (EXISTING) | 01: one `ROUTES` row | none. Since O-UI-26 (26-11-26) the perps branch `claude/perp-rfc002-s2` is the holder (new rail); Pair Trading adds only its own lines (one Pair Trading row in the rail) |
| `web/playwright.config.ts` (EXISTING) | 01: one chained seeder command; env `PAIR_TRADING_IDENTITY_PATH`, `PAIR_TRADING_SOURCES_PATH`, `PAIR_TRADING_COLLECTOR: "0"` | a phase needing a new E2E env name adds it while it executes. Since O-UI-26 (26-11-26) the perps branch `claude/perp-rfc002-s2` is the holder; Pair Trading adds only its own lines (the 3 Pair Trading env settings and the `seed_e2e_pair_trading.py` seeder command) |
| `web/e2e/route-inventory.ts` (perps branch, merged 26-11-26) | perps branch `claude/perp-rfc002-s2` (holder) | Pair Trading adds only its own lines: one `/pair-trading` row (Phase 03, O-UI-26) and two `/pair-trading/pair` rows, without legs and with the seeded legs (Phase 04; `perp-label-scope.spec.ts` requires a row for every app page) |
| `web/lib/pair-trading/views.ts`, `web/components/pair-trading/SectionNav.tsx` | 01: one surface, no sub-navigation rendered | 03 (label Screen), 04 (adds Pair), 07 (adds Timeline); 04 also changes the one-view test cases `web/lib/pair-trading/__tests__/format-value-state.test.ts` ("lists exactly one built view") and `web/components/pair-trading/__tests__/SectionShell.test.tsx` ("renders nothing while one view exists") to the two-view cases (Phase 01 files, those cases only) |
| `web/app/pair-trading/layout.tsx` | 01: header, status panel, selection bar | 03 (one mount of `CoinGeckoAttribution`, REF 16.4), 05 (mounts the headline side lane) |
| `web/app/pair-trading/page.tsx` | 01: coin list | 03 (chart and controls beside the list), 08 (conditions strip; CoinGecko market block) |
| `web/components/pair-trading/coins/CoinTable.tsx` | 01: coin list | in execution order: 03 (the "Since anchor" cell with its per-coin show/hide toggle, SPEC outcome 11, Phase 03 PVL C1 22-11-26; the co-movement columns and the "Co-movement with <LEG>" column, REF 17, CR-CM-1 20-11-26; T-P03-2 22-11-26, extended the same day, granted by Main as contract coordinator: one "Show more columns" toggle, default off on the Screen view (owner-approved mockup O-MOCKUP-03), over the Phase 01 columns Name and Market-value position and the per-source registry columns Binance USD-M, Binance spot, Bybit linear, Bybit spot, Hyperliquid perps and Price source; the cells stay in the DOM; the name stays reachable as the symbol's title and in the coin drawer, and per-coin market info stays in the coin drawer; the default row order stays universe order; Phase 01 tests that assert those cells by default may only gain a one-line toggle setup, never a weakened assertion), then 08 (one "CoinGecko aggregate" price cell for `no-market-data-source` coins, REF 16.4); each phase adds only its own lines |
| `web/app/pair-trading/pair/page.tsx` | 04 | 08 (conditions strip), 07 (evidence panel) |
| `web/components/pair-trading/status/SectionStatus.tsx` | 01: source status list | 02 (collection diagnostics block) |
| `web/components/pair-trading/coin/CoinDetail.tsx` | 01: identity detail | in execution order: 03 (one mount of the co-movement block, REF 17, CR-CM-1 20-11-26), then 06 Stage 2 (unlocks and supply block). 03 runs before 06 Stage 2 under the default order; if the owner starts 06 Stage 2 earlier, 06 Stage 2 holds first and 03 follows it |
| `web/islands/entry.js` (EXISTING) | 03: one mount export | 04 (one mount export `mountPairTradingRatio`), 07. Since O-UI-26 (26-11-26) the perps branch `claude/perp-rfc002-s2` is the holder; Pair Trading adds only its own lines (its mount exports) |
| `web/e2e/pair-trading-screen.spec.ts` | 01 | 03, 04 (lines 125-126 comment and 130 only: the sub-navigation now lists Screen and Pair), 08 |
| `web/e2e/pair-trading-pair.spec.ts` | 04 | 08, 07 |
| `api/models/pair_trading/common.py`, `events.py`, `web/lib/pair-trading/selection.ts`, `web/lib/types/pair-trading/common.ts` | 01 | frozen; changed only by the contract owner. CR-CM-1 (20-11-26): the contract owner assigns Phase 03 the `chart` and `cm` parameter lines in `selection.ts` and their cases in `web/lib/pair-trading/__tests__/selection.test.ts` (REF 7), own lines only |
| web/components/pair-trading/status/CollectionStatus.tsx, web/components/pair-trading/__tests__/CollectionStatus.test.tsx | 02: collection diagnostics | 03 (owner wording 2026-11-21: the budget cell "no monthly allowance" becomes "no monthly limit (per-minute limit only)", one line in each file) |
| web/components/pair-trading/SelectionBar.tsx | 01: leg chips | 04 ("Open in Pair view" link) |
| api/data/pair_trading/bar_store.py | 02 | 03 (adds read_usd_bars_many only), 04 (adds read_usd_markets_many only, CR-P04-3; test test_bar_store_markets.py); existing functions unchanged |
| api/analytics/pair_trading/co_movement.py | 03 | 04 (adds leg_rows only, CR-P04-4; test test_co_movement_legs.py); existing functions unchanged |

Note (O-UI-26, 26-11-26): the merge commit `e7dd98ed` (perps branch `claude/perp-rfc002-s2` at `63169177` into `claude/pair-trading-p03-screen`; conflicts in `api/main.py`, `AppNav.tsx`, `islands/entry.js` and `playwright.config.ts` resolved keeping both sides) is not an ownership edit: it brings the perps branch's files and lines in as they are, and no Pair Trading phase owns them through the merge. Pair Trading's own lines in those files are recorded in the rows above; every other perps-branch file stays outside this registry.

## Phase 01 - identity, universe, contracts

Status: built, ✅ VERIFIED 17-11-26 (report `phase-01-identity_REPORT_16-11-26.md`). Transferred to Phase 02 on 17-11-26: the identity probe, its test and probe fixtures, the `identity.json` `coins` block, and the one-value `Evidence.method` change in `universe.py` / `universe.ts` (shared entry table above).

| Path | Purpose |
|---|---|
| `api/models/pair_trading/__init__.py`, `common.py`, `events.py`, `universe.py` | envelope, provenance, source status, coverage, `BarInterval`, event record, universe models |
| `api/data/pair_trading/__init__.py`, `identity.py`, `identity.json`, `sources.py`, `sources.json`, `universe.py` | identity registry, source registry and gate, universe composition over the narrative eligibility functions. `sources.py`: transferred to Phase 06 Stage 1 (T-P06-1, 28-11-26, granted by Main as contract coordinator): one behaviour line, `record_status(ok=True, reason=...)` keeps the caller's reason instead of writing `""`, plus the `record_status` docstring lines noting that change (comment only, no behaviour; recorded 29-11-26 after EVL Runs 3 and 4); plus its lines in the sources-gate test; nothing else in the file changes |
| `api/analytics/pair_trading/__init__.py`, `universe.py` | per-coin market states, coverage counts, parity check |
| `api/routers/pair_trading/__init__.py`, `universe.py` | section router; `/section`, `/universe`, `/identity` |
| `api/scripts/pair_trading_identity_probe.py` | owner-PC identity matrix probe (proposal output only) |
| `api/scripts/seed_e2e_pair_trading.py`, `api/scripts/pair_trading_seed/__init__.py`, `universe.py` | seeder runner, universe fixture with self-check |
| `api/tests/pair_trading/__init__.py`, `conftest.py`, `no_verdict.py`, `test_no_verdict_contract.py`, `test_common_envelope.py`, `test_events_model.py`, `test_identity.py`, `test_sources_gate.py`, `test_universe_parity.py`, `test_universe_router.py`, `test_seed_universe.py`, `test_identity_probe.py`, `fixtures/identity/**` | Phase 01 tests and fixtures |
| `web/app/pair-trading/layout.tsx`, `page.tsx` | section shell and the coin list |
| `web/components/pair-trading/SectionNav.tsx`, `SelectionBar.tsx`, `ValueCell.tsx`, `status/SectionStatus.tsx`, `coin/CoinDetail.tsx`, `coins/**` | shared pieces, status panel, coin drawer, coin list |
| `web/lib/pair-trading/selection.ts`, `views.ts`, `format-value-state.ts` | shared selection, view list, state wording |
| `web/lib/api/pair-trading/client.ts`, `universe.ts`; `web/lib/types/pair-trading/common.ts`, `universe.ts` | client and types |
| `web/lib/pair-trading/__tests__/**`, `web/components/pair-trading/__tests__/**` (shared pieces and coin list only) | vitest |
| `web/e2e/pair-trading-screen.spec.ts`, `web/e2e/.pair-trading-manifest.json` (generated) | E2E |
| `api/main.py`, `web/components/shell/AppNav.tsx`, `web/playwright.config.ts` | shared entry files above |
| `process/features/pair-trading/_GUIDE.md` | feature guide |

## Phase 02 - venue budget, bar collection, US-dollar conversion

Status: built, ✅ VERIFIED 21-11-26 (report `phase-02-collection_REPORT_16-11-26.md`). Holder handoffs done: Phase 02's own lines are in `api/routers/pair_trading/__init__.py` (`collection`), `seed_e2e_pair_trading.py` (one call), `sources.json` (`binance-spot`, `bybit-spot`, `bitstamp-spot`, `kraken-spot`), `identity.json` (probe-v2 `coins` differences, `references`), `universe.py`/`universe.ts` (`price-consistency`), the four R-1 assertions, `no_verdict.py`/`test_no_verdict_contract.py`, `SectionStatus.tsx` (collection block); first-holder files created: `collector_jobs.py`, the job-list pin, `budget_shares.json` (rows api.binance.com, api.bybit.com, www.bitstamp.net, api.kraken.com, api.coingecko.com, and the O-19 probe-only rows fapi.binance.com, api.hyperliquid.xyz). Each file passes to its next holder in the transfer order above when that phase enters EXECUTE; `api/main.py` not edited. Post-merge owner step (O-18): register the collector task and restart it after any pull that adds job lines.

| Path | Purpose |
|---|---|
| `api/scripts/pair_trading_identity_probe.py`, `api/tests/pair_trading/test_identity_probe.py`, `api/tests/pair_trading/fixtures/identity/probe/**` (by transfer from 01, VERIFIED) | identity probe v2, Step 0.10 (REF 5 rule 12): per-exchange CoinGecko tickers, Hyperliquid quote, eligible-list coin set, perp rules 9 and 10 |
| `api/data/pair_trading/identity.json` `coins` block (by transfer from 01, VERIFIED) | only the owner-approved differences from probe v2; the `references` block as before |
| `api/models/pair_trading/universe.py`, `web/lib/types/pair-trading/universe.ts` (by transfer, one value) | `price-consistency` in `Evidence.method` (REF 5 rule 10) |
| `api/data/pair_trading/budget.py`, `budget_shares.json` | venue budget ledger (first step) and the reviewed host share file it reads (shared entry file above) |
| `api/data/pair_trading/bar_store.py`, `bar_derive.py`, `usd_conversion.py`, `collector.py`, `collector_heartbeat.py`, `collector_jobs.py` | bar store (`read_bars`, `read_usd_bars`), derived intervals, quote-to-USD rule, collector core, explicit job list that `collector.py` reads |
| `api/data/pair_trading/bars_<source>.py` (one per approved bar source), `fx_<source>.py` (one per approved conversion source) | adapters; built only for validated and approved sources |
| `api/models/pair_trading/collection.py`, `api/analytics/pair_trading/collection.py`, `api/routers/pair_trading/collection.py` | `/collection` |
| `api/scripts/pair_trading_seed/collection.py`, `api/scripts/pair_trading_probe_bars.py` | seeded bars and conversion bars (USD, USDT and USDC quoted coins, moving rates, one missing conversion bar), owner-PC probes |
| `api/tests/pair_trading/test_budget*.py`, `test_bar_store*.py`, `test_bar_derive.py`, `test_usd_conversion.py`, `test_collector*.py`, `test_bars_*.py`, `test_fx_*.py`, `test_probe_bars.py`, `test_collection_router.py`, `test_seed_collection.py`, `fixtures/bars/**` | tests (`test_probe_bars.py`: the Step D0 conversion fill probe; `test_seed_collection.py`: the collection seed, R-2 18-11-26) |
| `deploy/pair-trading/start-pair-collector.ps1`, `register-collector-task.ps1`, `README-collector.md` | the owner chose the separate process (D-PT-2 B, 17-11-26): launcher, Windows logon-task registration script (written by the worker, run only by the owner), README |
| `web/components/pair-trading/status/CollectionStatus.tsx`, `web/lib/api/pair-trading/collection.ts`, `web/lib/types/pair-trading/collection.ts`, `web/components/pair-trading/__tests__/CollectionStatus.test.tsx` (R-2 18-11-26), vitest for these | collection diagnostics inside the status panel (no page, no tab) |
| by transfer | `api/routers/pair_trading/__init__.py`, seeder runner, `sources.json` rows (`binance-spot`, `bybit-spot`, `bitstamp-spot`, `kraken-spot` if the fallback triggers, the perp bar rows once verified, and the approval record of the identity-probe rows for v2), gate lists, `SectionStatus.tsx`, the four Phase 01 data-pinning assertions (shared entry above, R-1), plus the identity-probe, `identity.json` and `Evidence` rows above. `api/main.py` is not edited (separate process chosen). |

## Phase 03 - Screen

Status: built, ✅ VERIFIED 27-11-26 (report `phase-03-screen_REPORT_16-11-26.md`; code final `ffc3ee90`). Holder handoffs done: Phase 03's own lines are in `api/routers/pair_trading/__init__.py` (`screen`), `seed_e2e_pair_trading.py` (one call), `no_verdict.py` / `test_no_verdict_contract.py` (screen and co-movement models), `views.ts` + `SectionNav.tsx` (label Screen), `layout.tsx` (attribution mount and O-UI-26 styling lines), `page.tsx` (chart and controls), `islands/entry.js` (two mount exports), `pair-trading-screen.spec.ts`, `CoinTable.tsx` (Since anchor, co-movement columns, T-P03-2), `CoinDetail.tsx` (co-movement block mount, styling lines), `selection.ts` (`chart`, `cm`), `CollectionStatus.tsx` and its test (wording line), `bar_store.py` (`read_usd_bars_many`), `test_collection_router.py` (T-P03-1), and the perps-held `api/main.py`, `AppNav.tsx`, `playwright.config.ts`, `route-inventory.ts` (Pair Trading lines only). Next holders per the transfer order: `selection.ts` back to the contract owner; `CoinTable.tsx`, `page.tsx`, `pair-trading-screen.spec.ts` -> 08; `CoinDetail.tsx` -> 06 Stage 2; `islands/entry.js` and `views.ts` + `SectionNav.tsx` -> 04; `CollectionStatus.tsx` and `bar_store.py` back to 02's rows (no open transfer).

| Path | Purpose |
|---|---|
| `api/analytics/pair_trading/anchors.py`, `screen.py` | anchor resolution (also read by 04 and 08), US-dollar and BTC-relative returns, late start, gaps |
| `api/models/pair_trading/screen.py`, `api/routers/pair_trading/screen.py` | `/screen` |
| `api/scripts/pair_trading_seed/screen.py` | designed states: late start, gap, unavailable, anchor-not-covered, conversion-unavailable |
| `api/tests/pair_trading/test_anchors.py`, `test_screen*.py` | golden values, store round trip |
| `web/components/pair-trading/screen/**`, `web/islands/pair-trading-screen.svelte`, `web/lib/pair-trading/screen-lines.ts`, `web/lib/api/pair-trading/screen.ts`, `web/lib/types/pair-trading/screen.ts`, vitest | chart, controls, list columns |
| `api/analytics/pair_trading/co_movement.py`, `api/tests/pair_trading/test_co_movement*.py` | co-movement measures (REF 17.1, CR-CM-1 20-11-26): correlation of log returns with BTC, 95% range, beta, residual and ratio volatility, BTC's own volatility, rolling line, 80% coverage rule; also read by Phase 04 |
| `api/models/pair_trading/screen.py` (co-movement models `CoMoveResponse`, `CoMoveRow`, `CoMoveGridResponse`), `api/routers/pair_trading/screen.py` (`/screen/co-movement`, `/screen/co-movement/grid`) | same Phase 03 files, extended; no new router module and no new `__init__` include |
| `api/scripts/pair_trading_seed/screen.py` (co-movement states), `api/tests/pair_trading/test_seed_screen.py` | seeded co-movement states and their check |
| `web/components/pair-trading/co-movement/**` (columns, sparkline, range bar, drawer block, chart tab switch), `web/islands/pair-trading-co-movement.svelte`, `web/lib/pair-trading/co-movement.ts` (pure mapping: sort with missing last, brushing filter, sparkline geometry), `web/lib/api/pair-trading/co-movement.ts`, `web/lib/types/pair-trading/co-movement.ts`, `web/components/pair-trading/__tests__/co-movement*.test.tsx`, `web/lib/pair-trading/__tests__/co-movement.test.ts` | co-movement chart tab, list columns, drawer block |
| `web/components/pair-trading/CoinGeckoAttribution.tsx`, `web/components/pair-trading/__tests__/CoinGeckoAttribution.test.tsx` | "Powered by CoinGecko" attribution with link (REF 16.4, terms 4.3), mounted once in the section layout |
| api/tests/pair_trading/test_bar_store_many.py, api/scripts/pair_trading_screen_timing.py | batched-read parity test; read-only endpoint timing on a store copy that keeps file times |
| `web/app/pair-trading/pair-trading.css`, `web/lib/pair-trading/chart-ink.ts`, `web/lib/pair-trading/__tests__/chart-ink.test.ts` | Paper/Dusk restyle of the section (O-UI-26, 26-11-26; commit `0eb4528c`): section styles and the chart ink colours read from the new UI's tokens, with their test. Depends on perps-branch names it does not own: classes `.app-main` and `.analytic-plot`; tokens `--sh-*`, `--control-rule`, `--sp-*`, `--fs-*`, `--radius-md`, `--series-*`, `--an-*`; and `SERIES` in `web/lib/chart-palette.ts`. A token-definition test guards that these names exist; a rename on the perps branch is a contract change for this row |
| by transfer (O-UI-26 styling, 26-11-26; commit `0eb4528c`) | class names and token colours only, no behaviour change: `web/components/pair-trading/SelectionBar.tsx` and `web/components/pair-trading/coins/MarketCell.tsx` (Phase 01 files), `web/components/pair-trading/status/SectionStatus.tsx` (Phase 02 holder), and styling lines in `web/components/pair-trading/coin/CoinDetail.tsx` and `web/app/pair-trading/layout.tsx` beyond their "one mount" transfers |
| by transfer | router `__init__`, seeder runner, gate lists, `web/app/pair-trading/page.tsx`, `web/app/pair-trading/layout.tsx` (one attribution mount), `views.ts` + `SectionNav.tsx`, `web/islands/entry.js` (two mount exports: returns chart and co-movement scatter), `pair-trading-screen.spec.ts`, `web/components/pair-trading/coins/CoinTable.tsx` (co-movement columns and the "Since anchor" cell with its per-coin show/hide toggle, SPEC outcome 11; the "Show more columns" toggle, default off on the Screen view, over the Phase 01 Name, Market-value position and per-source registry columns, cells kept in the DOM, name kept as the symbol's title and in the drawer, default row order unchanged (universe order), T-P03-2 22-11-26; own lines only), Phase 01 tests that assert those cells by default (one-line toggle setup only, never a weakened assertion; T-P03-2), `web/components/pair-trading/coin/CoinDetail.tsx` (one co-movement block mount), `selection.ts` and its test (`chart`, `cm` lines only, CR-CM-1), CollectionStatus.tsx and its test (budget-cell wording only, owner 2026-11-21), `api/tests/pair_trading/test_collection_router.py::test_the_paths_are_the_phase_01_paths_plus_collection` (Phase 02 file; T-P03-1, granted 22-11-26 by Main as contract coordinator: its 3 lines change so it asserts only that `/api/pair-trading/collection` is served; the exact path set stays solely in the R-1 shared list `PHASE_01_PATHS` in `test_universe_router.py`; nothing else in the file changes), and on the perps-branch files after the UI adoption (O-UI-26, 26-11-26; perps branch is the holder, Pair Trading's own lines only): `web/e2e/route-inventory.ts` (one `/pair-trading` row), `web/components/shell/AppNav.tsx` (one Pair Trading row in the new rail) |

## Phase 04 - Pair

Status: built, ✅ VERIFIED 06-12-26 (report `phase-04-pair_REPORT_16-11-26.md`; code final `4161679e`). Holder handoffs done: Phase 04's own lines are in `api/routers/pair_trading/__init__.py` (`pair`), `seed_e2e_pair_trading.py` (three lines: import, seed call, check line), `sources.json` (rows `coingecko-tickers`, `coingecko-derivatives`), `no_verdict.py` / `test_no_verdict_contract.py` (pair models and requests), `test_sources_gate.py` and `test_universe_router.py` (R-1 `PHASE04_APPROVED_IDS` and paths), `collector_jobs.py` (import, two job lines, docstring) and the job-list pin in `test_collector.py` (R-4), `views.ts` + `SectionNav.tsx` (label Pair, query kept), `SelectionBar.tsx` ("Open in Pair view"), `islands/entry.js` (`mountPairTradingRatio`), two `route-inventory.ts` rows (R-P04-10), the two R-P04-9 one-view cases, `SectionShell.test.tsx` line 9 mock (`useSearchParams`, Main 04-12-26), `pair-trading-screen.spec.ts` (4 granted lines), add-only `bar_store.py` (`read_usd_markets_many`) and `co_movement.py` (`leg_rows`). Next holders per the transfer order: `collector_jobs.py` and the job-list pin -> 08 -> 06 Stage 2; `bar_store.py` and `co_movement.py` back to their owners' rows (no open transfer); `pair/page.tsx` and `pair-trading-pair.spec.ts` take 08's and 07's own lines.

| Path | Purpose |
|---|---|
| `api/analytics/pair_trading/pair.py`, `activity.py`, `pair_context.py` | ratio and three figures from US-dollar prices, per-venue activity from Phase 02 bars and CoinGecko rows 2 and 3, co-movement; `pair_context.py` reads Phase 03's `co_movement.py` for each leg's correlation, beta and residual volatility and adds the pair's trailing 30-day spread volatility and BTC exposure at the split (REF 17, CR-CM-1 20-11-26); `co_movement.py` is read through its existing functions plus the add-only `leg_rows` Phase 04 adds by transfer (CR-P04-4, shared-entry row above); existing functions unchanged |
| `api/data/pair_trading/activity_coingecko_tickers.py`, `activity_coingecko_derivatives.py`, `api/tests/pair_trading/test_activity_coingecko_tickers.py`, `test_activity_coingecko_derivatives.py`, `fixtures/activity/coingecko/**` | CoinGecko rows 2 and 3 (REF 16): per-venue spread, depth, volume, stale and anomaly flags via CoinGecko; derivatives funding, open interest, basis, volume per venue, attached only to `verified` perp rows; two job lines in `collector_jobs.py` |
| `api/models/pair_trading/pair.py`, `api/routers/pair_trading/pair.py` | `/pair`, `/pair/activity`, `/pair/context` |
| `api/scripts/pair_trading_seed/pair.py`, `api/scripts/pair_trading_probe_activity.py`, api/scripts/pair_trading_pair_timing.py (read-only endpoint timing and mockup cross-check on a store copy that keeps file times) | seed (incl. the two-quote worked case), owner-PC shape probe |
| `api/tests/pair_trading/test_pair*.py`, `test_activity*.py`, `fixtures/activity/**` | tests |
| `web/app/pair-trading/pair/page.tsx`, `pair-view.css`, `web/components/pair-trading/pair/**` (incl. the leg co-movement context block), `web/islands/pair-trading-ratio.svelte`, `web/lib/api/pair-trading/pair.ts`, `web/lib/types/pair-trading/pair.ts`, `web/e2e/pair-trading-pair.spec.ts`, vitest | Pair view |
| by transfer | router `__init__`, seeder runner, `sources.json` rows (incl. `coingecko-tickers`, `coingecko-derivatives`), gate lists, `views.ts` + `SectionNav.tsx`, `web/islands/entry.js`, `collector_jobs.py`, its own lines in the job-list pin `test_collector.py::test_the_committed_job_list_is_explicit_and_ordered` (R-4), web/components/pair-trading/SelectionBar.tsx (one "Open in Pair view" link, shown when both legs are chosen; owner mockup 2026-11-21, added by Phase 04 because the route is Phase 04's), bar_store.py (add-only read_usd_markets_many, CR-P04-3), co_movement.py (add-only leg_rows, CR-P04-4), the two one-view test cases (R-P04-9), web/e2e/pair-trading-screen.spec.ts lines 125-126 and 130 (R-P04-9), two web/e2e/route-inventory.ts rows (R-P04-10) |

## Phase 05 - headlines and exchange announcements (side lane)

| Path | Purpose |
|---|---|
| `api/data/pair_trading/headlines_feeds.py`, `announcements_<venue>.py` (one per approved venue), `headline_store.py`, `headline_tag_rules.json` | adapters, store, reviewed tagging config |
| `api/analytics/pair_trading/headlines.py`, `headline_tagging.py`, `headline_dedupe.py` | tagging ladder, dedupe, round-ups, per-coin states, `announcement_events` incl. market-wide scope |
| `api/models/pair_trading/headlines.py`, `api/routers/pair_trading/headlines.py` | `/headlines` |
| `api/scripts/pair_trading_collect_headlines.py`, `api/scripts/pair_trading_seed/headlines.py`, `api/scripts/pair_trading_headline_accuracy.py` | one-shot collection, seed, accuracy measurement |
| `api/tests/pair_trading/test_headline*.py`, `test_announcement*.py`, `fixtures/headlines/**` (incl. the hand-labelled sample) | tests |
| `deploy/pair-trading/start-pair-headlines.ps1`, `register-headlines-task.ps1`, `README-headlines.md` | scheduler launcher |
| `web/components/pair-trading/headlines/**` (side lane, refresh control, per-coin states), `web/lib/api/pair-trading/headlines.ts`, `web/lib/types/pair-trading/headlines.ts`, `web/e2e/pair-trading-headlines.spec.ts`, vitest | headline side lane (no page, no tab) |
| by transfer | router `__init__`, seeder runner, `sources.json` rows, gate lists, `web/app/pair-trading/layout.tsx`, `budget_shares.json` (announcement host rows, Step I) |

## Phase 06 - unlock and supply archive and evidence

Stage 1 (right after Phase 01): the curated unlock-schedule file and its daily snapshot (owner 2026-11-18), the cited-page watcher, the XRPL escrow check, and the supply-input snapshot (`coingecko-supply`, approved 17-11-26).

Note 18-11-26: the owner chose the curated schedule file as the unlock source (umbrella B-11 resolved). The DefiLlama names (`unlocks_defillama.py`, `test_unlocks_defillama.py`) are removed; `defillama-emissions` stays only as a rejection record in `sources.json`. The annotation file planned for Stage 2 is withdrawn (flags live in the curated file).

Status (Stage 1): built, ✅ VERIFIED 28-11-26 (owner confirmation; EVL Run 4 PASS; code `31fbc4aa`; report `phase-06-supply_REPORT_16-11-26.md`, Stage 1 section). Holder handoffs done: Stage 1's own lines are in `sources.json` (rows `curated-unlock-schedules`, `unlock-page-watch` with its B01/B01b hosts and the `manual_recheck` list, `xrpl-escrow`, `coingecko-supply`, `coingecko-coin-profile`, `defillama-emissions`), `test_sources_gate.py` (R-1: `UNLOCK_STAGE1_IDS`, two assertion lines; T-P06-1 test), `collector_jobs.py` (import, row-1 and row-4 factory lines) and the job-list pin in `test_collector.py` (R-4: `UNLOCK_STAGE1_JOB_FACTORIES` and the one appended closing line), `sources.py` (T-P06-1: reason line plus docstring note). The next holders of `collector_jobs.py` and the job-list pin are 04 -> 08 -> 06 Stage 2 (R-4). Curated files under `unlock_schedules/` stay this phase's through Stage 2 (S1-G3). S1-H7 (post-merge archive task, B-h) is owner-only and outside the file rows.

| Path | Purpose |
|---|---|
| `api/data/pair_trading/unlock_schedules/<coin_id>.json` | reviewed curated schedule, one file per coin, added batch by batch with the owner's approval per entry (REF 12.1) |
| `api/data/pair_trading/unlock_schedules.py`, `api/scripts/pair_trading_unlock_review.py` | schema validator and reader; batch review table, approval writer and folder check |
| `api/data/pair_trading/supply_archive.py` | immutable daily archive (first write wins) |
| `api/data/pair_trading/supply_inputs_coingecko.py`, `onchain_xrpl_escrow.py`, `unlock_page_watch.py` | supply-input snapshot (REF 16 row 1, hourly collector job since 19-11-26), XRPL escrow evidence check, cited-page watcher (metadata only) |
| `api/data/pair_trading/coingecko_client.py`, `coingecko_store.py`, `coingecko_coin_profile.py`, `api/tests/pair_trading/test_coingecko_client.py`, `test_coingecko_store.py`, `test_coingecko_coin_profile.py`, `fixtures/coingecko/**` | shared CoinGecko Demo-key client (header, `budget.acquire`, REF 16.3 failure states, allow-list projection), per-row store, row 4 coin profile (contract addresses, links, categories); read by phases 04, 08 and 06 Stage 2 |
| `api/scripts/pair_trading_archive_supply.py` | daily one-shot (`--dry-run`, `--review`) |
| `deploy/pair-trading/start-pair-archive.ps1`, `register-archive-task.ps1`, `README-archive.md` | scheduler launcher |
| `api/tests/pair_trading/test_unlock_schedules.py`, `test_unlock_schedules_committed.py`, `test_unlock_review_script.py`, `test_supply_archive*.py`, `test_supply_inputs_coingecko.py`, `test_onchain_xrpl_escrow.py`, `test_unlock_page_watch.py`, `fixtures/supply/schedules/**`, `fixtures/supply/archive/**`, `fixtures/supply/inputs/**`, `fixtures/supply/xrpl/**`, `fixtures/supply/watch/**` | tests |
| `sources.json`: the rows `curated-unlock-schedules`, `unlock-page-watch` (its `hosts` grow with each approved batch; its `manual_recheck` list, CR-P06-MANUAL-RECHECK, 28-11-26), `xrpl-escrow`, `coingecko-supply` (REF 16 row 1), `coingecko-coin-profile` (REF 16 row 4), and `defillama-emissions` (rejection record) only; `collector_jobs.py` by transfer: the row 1 and row 4 job lines only; the job-list pin `test_collector.py::test_the_committed_job_list_is_explicit_and_ordered` by transfer: its own row 1 and row 4 lines only (R-4, condition C4 closed 20-11-26); `api/data/pair_trading/sources.py` by transfer (T-P06-1, 28-11-26, granted by Main as contract coordinator; Phase 01 file): one behaviour line, so `record_status(ok=True, reason=...)` keeps the caller's reason instead of writing `""` (the watcher's "N cited pages changed: review needed" and "<n> refused, <n> robots-disallowed" counts reach the status file; the panel shows them only after Stage 2, B-l), plus the `record_status` docstring lines noting that change (comment only, no behaviour; amended 29-11-26 after EVL Runs 3 and 4), plus its lines in the sources-gate test | approval records, job lines and their pin lines; the `record_status` reason line and its docstring lines |

Stage 2 (after Phase 02 for US-dollar measures and exchange-host adapters):

| Path | Purpose |
|---|---|
| `api/data/pair_trading/supply_staking_<chain>.py`, `supply_exchange_balances.py`, `supply_borrow_<venue>.py`, `supply_transfers.py`, `supply_buyback.py`, `supply_store.py` | supply adapters and forward stores; a family's adapter is built only with a validated, approved source |
| `api/data/pair_trading/supply_treasury_coingecko.py`, `api/tests/pair_trading/test_supply_treasury_coingecko.py`, `fixtures/supply/treasury/**` | CoinGecko row 8 (REF 16): public treasury holdings and transactions by coin, daily job line in `collector_jobs.py` (O-CG-STORE 20-11-26; stored through `coingecko_store.py`) |
| `api/data/pair_trading/unlock_schedules/<coin_id>.json` (continued) | curation batches keep adding and re-approving coin files through Stage 2; flags `treasury_transfer` and `relocked` live in these files (REF 12.3), no separate annotation file |
| `api/analytics/pair_trading/supply.py`, `unlock_measures.py`, `unlock_revisions.py` | four size measures (US-dollar ones through the conversion rule), kinds, revision diff, coverage, `unlock_events`, `schedule_coverage` |
| `api/models/pair_trading/supply.py`, `api/routers/pair_trading/supply.py` | `/supply/*` |
| `api/scripts/pair_trading_seed/supply.py`, `api/scripts/pair_trading_probe_supply.py` | seed, owner-PC probes |
| `api/tests/pair_trading/test_unlock*.py`, `test_supply*.py`, `fixtures/supply/**` (incl. `fixtures/supply/annotations/**`) | tests |
| `web/components/pair-trading/supply/**` (unlock table, revision list, supply evidence table, coverage list, dated research note), `web/lib/api/pair-trading/supply.ts`, `web/lib/types/pair-trading/supply.ts`, `web/e2e/pair-trading-supply.spec.ts`, vitest | components shown first in the coin drawer, reused by Phase 07 on Pair and Timeline (no page, no tab) |
| by transfer | router `__init__`, seeder runner, `sources.json` rows (incl. `coingecko-treasury`), gate lists, `web/components/pair-trading/coin/CoinDetail.tsx`, `budget_shares.json` (borrow host rows), `collector_jobs.py` (row 8 line), its own line in the job-list pin `test_collector.py::test_the_committed_job_list_is_explicit_and_ordered` (R-4) |

Pending transfers for Stage 2 (backlog B-l, owner Phase 06 Stage 2 by Main as contract coordinator 2026-11-28; NOT granted yet: granted at Stage 2 PVL, after the Stage 2 plan includes them):

- Contract-owner change (not a phase edit): `reason: str = ""` on `SourceStatus` in REF 4 and in the frozen `api/models/pair_trading/common.py` and `web/lib/types/pair-trading/common.ts`, with a REF 15 entry.
- `web/components/pair-trading/status/SectionStatus.tsx` (holder chain 01 -> 02, Phase 03 styling): the reason lines only, rendering a source's status reason as plain text next to its state.
- `web/components/pair-trading/status/CollectionStatus.tsx` (holder chain 02 -> 03): the reason lines only, where it lists sources.
- Their tests (`web/components/pair-trading/__tests__/SectionStatus*.test.tsx`, `CollectionStatus.test.tsx`) and the `/section` reason fill in Phase 01's `api/analytics/pair_trading/universe.py` / router as the Stage 2 plan names them, own lines only, with the no-verdict gate covering the reason text.

## Phase 07 - Timeline and leg evidence

| Path | Purpose |
|---|---|
| `api/data/pair_trading/governance_adapter.py`, `governance_store.py`, `governance_spaces.json` | governance collector and reviewed space map |
| `api/analytics/pair_trading/governance.py`, `timeline.py`, `evidence.py` | `vote_events`, event composition and coverage counts, per-leg evidence with stated reasons |
| `api/models/pair_trading/timeline.py`, `api/routers/pair_trading/timeline.py` | `/timeline`, `/evidence` |
| `api/scripts/pair_trading_collect_governance.py`, `api/scripts/pair_trading_seed/timeline.py` | one-shot collection, seed |
| `api/tests/pair_trading/test_governance*.py`, `test_timeline*.py`, `test_evidence*.py`, `fixtures/governance/**` | tests |
| `deploy/pair-trading/start-pair-governance.ps1`, `register-governance-task.ps1`, `README-governance.md` | scheduler launcher |
| `web/app/pair-trading/timeline/page.tsx`, `web/components/pair-trading/timeline/**`, `web/components/pair-trading/evidence/**`, `web/islands/pair-trading-timeline.svelte`, `web/lib/api/pair-trading/timeline.ts`, `web/lib/types/pair-trading/timeline.ts`, `web/e2e/pair-trading-timeline.spec.ts`, vitest | Timeline view and the evidence panel (uses Phase 05 and 06 components) |
| by transfer | router `__init__`, seeder runner, `sources.json` rows, gate lists, `views.ts` + `SectionNav.tsx`, `web/app/pair-trading/pair/page.tsx`, `web/islands/entry.js`, `pair-trading-pair.spec.ts`, `web/playwright.config.ts` (one env name, `PAIR_TRADING_GOVERNANCE_SPACES_PATH`) |

## Phase 08 - market conditions (strip on Screen and Pair)

| Path | Purpose |
|---|---|
| `api/analytics/pair_trading/conditions.py` | numbers only, from US-dollar bars |
| `api/data/pair_trading/coingecko_market_chart.py`, `coingecko_global.py`, `coingecko_categories.py`, `api/scripts/pair_trading_coingecko_backfill.py` | CoinGecko rows 5, 6, 7 (REF 16); one-time 365-day backfill command for row 5; three job lines in `collector_jobs.py` |
| `api/analytics/pair_trading/coingecko_market.py` | row 5 aggregate-price selection (no-market coins only) and the dated row 6 and 7 figures |
| `api/models/pair_trading/conditions.py`, `api/routers/pair_trading/conditions.py` | `/conditions`, `/conditions/market`, `/conditions/aggregate-prices` |
| `api/scripts/pair_trading_seed/conditions.py` | seed |
| `api/tests/pair_trading/test_conditions*.py`, `test_coingecko_market_chart.py`, `test_coingecko_global.py`, `test_coingecko_categories.py`, `test_coingecko_market.py`, `fixtures/coingecko_market/**` | golden values, adapters, separation of the aggregate series |
| `web/components/pair-trading/conditions/**` (incl. the CoinGecko market block and the aggregate-price cell), `web/lib/api/pair-trading/conditions.ts`, `web/lib/types/pair-trading/conditions.ts`, vitest | conditions strip and CoinGecko market block (no page, no tab) |
| by transfer | router `__init__`, seeder runner, gate lists, `sources.json` rows (`coingecko-market-chart`, `coingecko-global`, `coingecko-categories`), `collector_jobs.py` (row 5, 6, 7 lines), its own lines in the job-list pin `test_collector.py::test_the_committed_job_list_is_explicit_and_ordered` (R-4), `web/app/pair-trading/page.tsx`, `web/components/pair-trading/coins/CoinTable.tsx` (one cell), `web/app/pair-trading/pair/page.tsx`, `pair-trading-screen.spec.ts`, `pair-trading-pair.spec.ts` |

## Phase 09 - integrated proof

| Path | Purpose |
|---|---|
| `api/tests/pair_trading/test_section_source_failure.py`, `test_section_staleness.py`, `test_section_payload_no_verdict.py`, `test_probe_all.py`, `test_seed_section.py` | each source failed in turn (incl. the conversion source), stale case, full payload gate, tests of the two Phase 09 modules |
| `api/scripts/pair_trading_seed/section.py` | failure-injection seeds; one explicit call added to the seeder runner |
| `api/scripts/pair_trading_probe_all.py` | runs the recorded owner-PC probes of phases 01, 02, 04, 05, 06 and Phase 07's governance real-shape pin, and collects their outputs |
| `web/e2e/pair-trading-section.spec.ts` | whole-section E2E: exactly three views, side lane, status panel, `/pairs` unchanged |
| proposed text for `deploy/README.md`, `process/context/**` and the registry row | handed to the Master Planner; not edited by the phase |

## Dependencies

| Phase | Needs VERIFIED | Entry prerequisites |
|---|---|---|
| 01 | Phase 0 (plans validated, owner approval) | approvals for the probe hosts before the live probe (Step G only) |
| 06 Stage 1 | 01; 02 for the CoinGecko steps (budget ledger and `api.coingecko.com` row, REF 16) | answered 18-11-26: unlock source = curated schedule file, page watcher, on-chain checks (XRP first); XRPL server `xrplcluster.com` approved (`s2.ripple.com` fallback only) and XRP in batch B01. Answered 19-11-26: CoinGecko rows 1 and 4 approved (REF 16), Demo key set as a Windows user env variable. Answered 20-11-26: Q-CG-1 (O-CG-STORE, "pragmatic") and Q-CG-2 (O-CG-ENC, "dpapi"), REF 16.4; condition C4 recorded (R-4, job-list pin above). PVL refresh on the merged base 27-11-26: Gate PASS `2d8734ac` (F5; covers the 20-11-26 CoinGecko storage changes), EXECUTE running under the owner's pre-authorization. Still open: batch B01 approved entry by entry before the first real snapshot |
| 02 | 01 | answered 17-11-26: D-PT-2 B (separate process), D-PT-4 A, P-PT-INV and three host shares, P-PT-FX (Bitstamp after its fill probe, Kraken fallback), approvals `binance-spot`, `bybit-spot` and the conversion source. Still open inside the phase: Step 0.10 identity probe v2 with the owner's approval of its differences (before Step A), and the conversion fill probe (Step D0) |
| 03 | 01, 02 | none (attribution component, REF 16.4) |
| 04 | 01, 02, 03 | none beyond CoinGecko rows 2 and 3 (approved 19-11-26); no venue activity source (owner 2026-11-29) |
| 08 | 02, 03, 04 | none (CoinGecko rows 5, 6, 7 approved 19-11-26) |
| 05 | 01; 02 for exchange-host adapters (budget) | publisher and announcement source approvals; a `budget_shares.json` row per announcement host |
| 06 Stage 2 | 01, 02, 06 Stage 1 | supply source approvals per family (CoinGecko row 8 approved 19-11-26); supply inputs archived from an approved source; a `budget_shares.json` row per borrow host; `display` for `curated-unlock-schedules` (`coingecko-supply` display approved 19-11-26); curation complete or each remaining coin decided by the owner |
| 07 | 04, 05, 06, 08 | governance source approval |
| 09 | 01-08 | all owner-PC probes recorded |

Compared with the approved kickoff graph, flagged for the owner in the umbrella: 04 follows 03 and 08 follows 04 because each adds to a page the earlier phase creates; 07 follows 08 on the Pair page; the exchange-host adapters of 05 and the US-dollar measures and exchange-host adapters of 06 wait for Phase 02. Since 18-11-26 the whole of Phase 06 Stage 1 (archive included) runs after Phase 02 (default order above).
