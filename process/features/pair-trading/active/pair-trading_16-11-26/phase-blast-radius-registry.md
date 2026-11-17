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

Status of every phase entry: `claimed (plan stage)`. No file has been modified.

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

The program is supervised and advances one phase at a time. Default order: **01 -> 06 Stage 1 (archive only) -> 02 -> 03 -> 04 -> 08 -> 05 -> 06 Stage 2 -> 07 -> 09.** The owner may start 05 or 06 Stage 2 earlier, any time after 02, as long as only one phase is in EXECUTE or EVL. Phase 06 Stage 1 touches no shared entry file except its own rows in `sources.json` (`defillama-emissions`, and `coingecko-supply` if that supply-input candidate is chosen), so it may run while Phase 02 is being prepared; this is the only overlap allowed.

## Shared entry files: holder and transfer order

| File | First holder and edit | Transfer order (each adds its own lines only) |
|---|---|---|
| `api/main.py` (EXISTING) | 01: one import of `api.routers.pair_trading`, one `app.include_router(...)` after `pairs.router` | 02, only if the owner chooses the in-API collector: one `start_from_env()` and one `stop_worker()` in `lifespan`. No other phase. |
| `api/routers/pair_trading/__init__.py` | 01: router with prefix, includes `universe.router` | 02 (`collection`), 03 (`screen`), 04 (`pair`), 08 (`conditions`), 05 (`headlines`), 06 Stage 2 (`supply`), 07 (`timeline`); actual order follows execution order |
| `api/scripts/seed_e2e_pair_trading.py` | 01: guard, universe seed and check | same phases, one explicit call each |
| `api/data/pair_trading/sources.json` | 01: every candidate row, all `pending` | each phase edits or adds only its own rows; 06 Stage 1 may edit its `defillama-emissions` and `coingecko-supply` rows while another phase holds the file for a different row |
| `api/data/pair_trading/identity.json` | 01: eligible-coin rows, owner-reviewed | 02: owner-reviewed `references` rows (conversion markets, BTC reference). A later phase may add market rows only for its own approved sources, with the same review. |
| `api/data/pair_trading/collector_jobs.py` | 02: explicit job list (bar and conversion jobs) | 04: one line for its activity job |
| `api/data/pair_trading/budget_shares.json` | 02: one row per venue host its bar and conversion adapters call (P-PT-INV, owner-approved; REF 9) | 04 (only a host without a row, or an owner-approved share change), 05 (one row per announcement host without a row), 06 Stage 2 (one row per borrow host without a row); actual order follows execution order; `budget.py` stays 02's alone |
| `api/tests/pair_trading/no_verdict.py`, `test_no_verdict_contract.py` | 01: lists and the universe models and responses | each phase adds its own models, seeded requests and source-text fields |
| `web/components/shell/AppNav.tsx` (EXISTING) | 01: one `ROUTES` row | none |
| `web/playwright.config.ts` (EXISTING) | 01: one chained seeder command; env `PAIR_TRADING_IDENTITY_PATH`, `PAIR_TRADING_SOURCES_PATH`, `PAIR_TRADING_COLLECTOR: "0"` | a phase needing a new E2E env name adds it while it executes |
| `web/lib/pair-trading/views.ts`, `web/components/pair-trading/SectionNav.tsx` | 01: one surface, no sub-navigation rendered | 03 (label Screen), 04 (adds Pair), 07 (adds Timeline) |
| `web/app/pair-trading/layout.tsx` | 01: header, status panel, selection bar | 05 (mounts the headline side lane) |
| `web/app/pair-trading/page.tsx` | 01: coin list | 03 (chart and controls beside the list), 08 (conditions strip) |
| `web/app/pair-trading/pair/page.tsx` | 04 | 08 (conditions strip), 07 (evidence panel) |
| `web/components/pair-trading/status/SectionStatus.tsx` | 01: source status list | 02 (collection diagnostics block) |
| `web/components/pair-trading/coin/CoinDetail.tsx` | 01: identity detail | 06 Stage 2 (unlocks and supply block) |
| `web/islands/entry.js` (EXISTING) | 03: one mount export | 04, 07 |
| `web/e2e/pair-trading-screen.spec.ts` | 01 | 03, 08 |
| `web/e2e/pair-trading-pair.spec.ts` | 04 | 08, 07 |
| `api/models/pair_trading/common.py`, `events.py`, `web/lib/pair-trading/selection.ts`, `web/lib/types/pair-trading/common.ts` | 01 | frozen; changed only by the contract owner |

## Phase 01 - identity, universe, contracts

| Path | Purpose |
|---|---|
| `api/models/pair_trading/__init__.py`, `common.py`, `events.py`, `universe.py` | envelope, provenance, source status, coverage, `BarInterval`, event record, universe models |
| `api/data/pair_trading/__init__.py`, `identity.py`, `identity.json`, `sources.py`, `sources.json`, `universe.py` | identity registry, source registry and gate, universe composition over the narrative eligibility functions |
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

| Path | Purpose |
|---|---|
| `api/data/pair_trading/budget.py`, `budget_shares.json` | venue budget ledger (first step) and the reviewed host share file it reads (shared entry file above) |
| `api/data/pair_trading/bar_store.py`, `bar_derive.py`, `usd_conversion.py`, `collector.py`, `collector_heartbeat.py`, `collector_jobs.py` | bar store (`read_bars`, `read_usd_bars`), derived intervals, quote-to-USD rule, collector core, explicit job list that `collector.py` reads |
| `api/data/pair_trading/bars_<source>.py` (one per approved bar source), `fx_<source>.py` (one per approved conversion source) | adapters; built only for validated and approved sources |
| `api/models/pair_trading/collection.py`, `api/analytics/pair_trading/collection.py`, `api/routers/pair_trading/collection.py` | `/collection` |
| `api/scripts/pair_trading_seed/collection.py`, `api/scripts/pair_trading_probe_bars.py` | seeded bars and conversion bars (USD, USDT and USDC quoted coins, moving rates, one missing conversion bar), owner-PC probes |
| `api/tests/pair_trading/test_budget*.py`, `test_bar_store*.py`, `test_bar_derive.py`, `test_usd_conversion.py`, `test_collector*.py`, `test_bars_*.py`, `test_fx_*.py`, `test_collection_router.py`, `fixtures/bars/**` | tests |
| `deploy/pair-trading/start-pair-collector.ps1`, `register-collector-task.ps1`, `README-collector.md` | only if the owner picks the separate process |
| `web/components/pair-trading/status/CollectionStatus.tsx`, `web/lib/api/pair-trading/collection.ts`, `web/lib/types/pair-trading/collection.ts`, vitest for these | collection diagnostics inside the status panel (no page, no tab) |
| by transfer | `api/routers/pair_trading/__init__.py`, seeder runner, `sources.json` rows, gate lists, `SectionStatus.tsx`, `api/main.py` (in-API option only) |

## Phase 03 - Screen

| Path | Purpose |
|---|---|
| `api/analytics/pair_trading/anchors.py`, `screen.py` | anchor resolution (also read by 04 and 08), US-dollar and BTC-relative returns, late start, gaps |
| `api/models/pair_trading/screen.py`, `api/routers/pair_trading/screen.py` | `/screen` |
| `api/scripts/pair_trading_seed/screen.py` | designed states: late start, gap, unavailable, anchor-not-covered, conversion-unavailable |
| `api/tests/pair_trading/test_anchors.py`, `test_screen*.py` | golden values, store round trip |
| `web/components/pair-trading/screen/**`, `web/islands/pair-trading-screen.svelte`, `web/lib/pair-trading/screen-lines.ts`, `web/lib/api/pair-trading/screen.ts`, `web/lib/types/pair-trading/screen.ts`, vitest | chart, controls, list columns |
| by transfer | router `__init__`, seeder runner, gate lists, `web/app/pair-trading/page.tsx`, `views.ts` + `SectionNav.tsx`, `web/islands/entry.js`, `pair-trading-screen.spec.ts` |

## Phase 04 - Pair

| Path | Purpose |
|---|---|
| `api/analytics/pair_trading/pair.py`, `activity.py`, `pair_context.py` | ratio and three figures from US-dollar prices, per-venue activity, co-movement |
| `api/data/pair_trading/activity_<source>.py`, `activity_store.py` | per-venue activity adapters and forward-only store; the activity job is added as one line in `collector_jobs.py` (by transfer); `collector.py` is not edited |
| `api/models/pair_trading/pair.py`, `api/routers/pair_trading/pair.py` | `/pair`, `/pair/activity`, `/pair/context` |
| `api/scripts/pair_trading_seed/pair.py`, `api/scripts/pair_trading_probe_activity.py` | seed (incl. the two-quote worked case), owner-PC shape probe |
| `api/tests/pair_trading/test_pair*.py`, `test_activity*.py`, `fixtures/activity/**` | tests |
| `web/app/pair-trading/pair/page.tsx`, `web/components/pair-trading/pair/**`, `web/islands/pair-trading-ratio.svelte`, `web/lib/api/pair-trading/pair.ts`, `web/lib/types/pair-trading/pair.ts`, `web/e2e/pair-trading-pair.spec.ts`, vitest | Pair view |
| by transfer | router `__init__`, seeder runner, `sources.json` rows, gate lists, `views.ts` + `SectionNav.tsx`, `web/islands/entry.js`, `budget_shares.json` (only a new host row or an owner-approved share change) |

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

Stage 1 (archive only, right after Phase 01, needs only the emissions source approval):

| Path | Purpose |
|---|---|
| `api/data/pair_trading/unlocks_defillama.py`, `supply_archive.py` | adapter with allow-list projection; immutable daily archive |
| `api/data/pair_trading/supply_inputs_<source>.py` (only if an approved supply-input source other than the emissions files is chosen; REF 12.1) | circulating and maximum supply snapshot, archived daily |
| `api/scripts/pair_trading_archive_supply.py` | daily one-shot |
| `deploy/pair-trading/start-pair-archive.ps1`, `register-archive-task.ps1`, `README-archive.md` | scheduler launcher |
| `api/tests/pair_trading/test_supply_archive*.py`, `test_unlocks_defillama.py`, `test_supply_inputs_<source>.py`, `fixtures/supply/archive/**`, `fixtures/supply/inputs/**` | tests |
| `sources.json`: the `defillama-emissions` row and, if chosen, the `coingecko-supply` row only | approval records |

Stage 2 (after Phase 02 for US-dollar measures and exchange-host adapters):

| Path | Purpose |
|---|---|
| `api/data/pair_trading/supply_staking_<chain>.py`, `supply_exchange_balances.py`, `supply_borrow_<venue>.py`, `supply_transfers.py`, `supply_buyback.py`, `supply_store.py` | supply adapters and forward stores; a family's adapter is built only with a validated, approved source |
| `api/data/pair_trading/unlock_annotations.json`, `unlock_annotations.py` | reviewed project-statement file for the `treasury_transfer` and `relocked` flags and its reader (REF 12.3) |
| `api/analytics/pair_trading/supply.py`, `unlock_measures.py`, `unlock_revisions.py` | four size measures (US-dollar ones through the conversion rule), kinds, revision diff, coverage, `unlock_events`, `schedule_coverage` |
| `api/models/pair_trading/supply.py`, `api/routers/pair_trading/supply.py` | `/supply/*` |
| `api/scripts/pair_trading_seed/supply.py`, `api/scripts/pair_trading_probe_supply.py` | seed, owner-PC probes |
| `api/tests/pair_trading/test_unlock*.py`, `test_supply*.py`, `fixtures/supply/**` (incl. `fixtures/supply/annotations/**`) | tests |
| `web/components/pair-trading/supply/**` (unlock table, revision list, supply evidence table, coverage list, dated research note), `web/lib/api/pair-trading/supply.ts`, `web/lib/types/pair-trading/supply.ts`, `web/e2e/pair-trading-supply.spec.ts`, vitest | components shown first in the coin drawer, reused by Phase 07 on Pair and Timeline (no page, no tab) |
| by transfer | router `__init__`, seeder runner, `sources.json` rows, gate lists, `web/components/pair-trading/coin/CoinDetail.tsx`, `budget_shares.json` (borrow host rows) |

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
| `api/models/pair_trading/conditions.py`, `api/routers/pair_trading/conditions.py` | `/conditions` |
| `api/scripts/pair_trading_seed/conditions.py` | seed |
| `api/tests/pair_trading/test_conditions*.py` | golden values |
| `web/components/pair-trading/conditions/**`, `web/lib/api/pair-trading/conditions.ts`, `web/lib/types/pair-trading/conditions.ts`, vitest | conditions strip (no page, no tab) |
| by transfer | router `__init__`, seeder runner, gate lists, `web/app/pair-trading/page.tsx`, `web/app/pair-trading/pair/page.tsx`, `pair-trading-screen.spec.ts`, `pair-trading-pair.spec.ts` |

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
| 06 Stage 1 | 01 | emissions source validated and approved (schedule archive); the supply-input source (REF 12.1 candidate A or B) validated and approved before its daily snapshot starts |
| 02 | 01 | D-PT-2 collector placement (process); D-PT-4 retention; P-PT-INV caller inventory; P-PT-FX conversion source validated and approved for each non-USD quote; bar source approvals |
| 03 | 01, 02 | none |
| 04 | 01, 02, 03 | activity source approvals |
| 08 | 02, 03, 04 | none |
| 05 | 01; 02 for exchange-host adapters (budget) | publisher and announcement source approvals; a `budget_shares.json` row per announcement host |
| 06 Stage 2 | 01, 02, 06 Stage 1 | supply source approvals per family; supply inputs archived from an approved source; a `budget_shares.json` row per borrow host |
| 07 | 04, 05, 06, 08 | governance source approval |
| 09 | 01-08 | all owner-PC probes recorded |

Compared with the approved kickoff graph, flagged for the owner in the umbrella: 04 follows 03 and 08 follows 04 because each adds to a page the earlier phase creates; 07 follows 08 on the Pair page; the exchange-host adapters of 05 and the US-dollar measures and exchange-host adapters of 06 wait for Phase 02. The Phase 06 archive still starts right after Phase 01.
