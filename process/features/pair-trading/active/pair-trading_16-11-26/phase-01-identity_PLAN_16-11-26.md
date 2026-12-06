---
name: plan:pair-trading-phase-01-identity
description: "Pair Trading - Phase 01: section, universe, checked identity, source gate, value envelope, no-verdict gate"
date: 16-11-26
metadata:
  node_type: memory
  type: plan
  feature: pair-trading
  phase: phase-01
---

# Phase 01 - Identity, Universe and Honesty Contract

**Program:** pair-trading
**Umbrella plan:** process/features/pair-trading/active/pair-trading_16-11-26/pair-trading-umbrella_PLAN_16-11-26.md
**Date**: 16-11-26
**Complexity**: COMPLEX (one phase of a 9-phase program)
**Status**: ✅ VERIFIED
**Phase status:** ✅ VERIFIED (17-11-26: EVL passed; review findings fixed `2f51f623`; G6 done `c3792419`; G7 done; phase report written; owner User Confirmation 2026-11-17 "it works" on the PC)
**Report destination:** process/features/pair-trading/active/pair-trading_16-11-26/phase-01-identity_REPORT_16-11-26.md (flat in the program task folder)
**SPEC (frozen):** process/general-plans/active/pair-trading_16-11-26/pair-trading_SPEC_16-11-26.md
**Contracts:** pair-trading-contracts_REF_16-11-26.md. **Ownership:** phase-blast-radius-registry.md (Phase 01 rows)

**TL;DR:** After this phase you can open "Pair Trading" from the navigation and see every narrative-eligible coin with its narrative, and, per data source, whether that coin's market there is verified, unverified, legacy or absent, with the evidence and date. You can filter by narrative and pick a long and a short leg that later views will reuse. This coin list is the list that will sit beside the Screen chart; the finished workspace has exactly three views (Screen, Pair, Timeline) and this phase adds no tab or panel for anything not yet built. Nothing is built until this plan passes validation and you say "ENTER EXECUTE MODE" for Phase 01.

Quick links: [Purpose](#purpose) / [Entry Gate](#entry-gate) / [Checklist](#implementation-checklist) / [Acceptance Criteria](#acceptance-criteria) / [Exit Gate](#exit-gate) / [Verification Evidence](#verification-evidence) / [Handoff](#resume-and-execution-handoff)

---

## Purpose

Every later phase attaches numbers to coins. That is only safe if the coin list is exactly the narrative section's eligible list and if each source's market for a coin has been checked rather than matched by ticker text. This phase delivers that foundation as working behaviour: the section route and nav entry (AC-1), the universe with parity proof (AC-2), the checked identity registry with its three trap cases (AC-3), and the three shared mechanisms the later phases depend on: the value envelope with named missing states (opens AC-20), the per-source approval gate (C-12), and the no-verdict gate for this section (opens AC-19). It also creates the shared entry files (section router, seeder runner, layout, Screen page, status panel, coin drawer) that later phases extend one at a time in the registry's transfer order.

What this phase is not: no bars, no prices, no returns, no headlines, no unlocks. A coin's "price source" column states which approved source would serve it or reads "no market data source"; it shows no figure.

## Overview

Context loaded: `process/context/all-context.md` (router), `architecture.md`, `operating-instructions.md`, `north-star.md`, `decisions.md` (D-2, D-16, D-25, D-27, D-29, D-31, D-32), `data-sources/all-data-sources.md`, `tests/all-tests.md`; the frozen SPEC (sections 1, 8, AC-1..3, AC-19, AC-20, B1); the contracts REF.

Existing code read on 16-11-26 (must be re-read at RESEARCH):

| Fact | Where |
|---|---|
| Eligible list = `eligibility(load_config(), rows).eligible`, rows from `load_universe_rows()` | `api/analytics/attention/discovery.py` lines 426-442; `api/analytics/attention/universe.py` |
| Rows carry the CoinGecko `id`; snapshot date from `universe_store.read_latest()["date"]` | `api/data/attention/universe_store.py` |
| Narrative membership, primary narrative, Unassigned list | `api/analytics/attention/narratives.py :: memberships` |
| The narrative page's own counts come from `build_discovery` (`universe_size`, `eligible_size`, `unassigned`, `venue_lists`) | `api/analytics/attention/discovery.py` lines 473-527; `api/models/discovery.py` |
| Venue tradeability is fail-open and alias-based, not an identity check | `api/data/attention/tradeable_markets.py` docstring |
| Routers are included explicitly; `pairs.router` is at line 123 | `api/main.py` |
| Nav rows; `/pairs/` prefix does not match `/pair-trading` | `web/components/shell/AppNav.tsx` lines 18-25, 39 |
| A second chained E2E seeder already exists | `web/playwright.config.ts` lines 106-111 |
| Token scan over `api/` and `web/` source | `api/tests/analytics/test_no_verdict_symbols.py` |

### Execution strategy (vc-agent-strategy-compare, Simple Mode, recorded 16-11-26)

| Signal | Present | Evidence |
|---|---|---|
| S1 multi-package (3+) | No | `api/` and `web/` only |
| S2 schema/API surface | Yes | new public routes, identity and source schemas |
| S3 3+ viable directions | No | the open choices are fixed in the contracts REF |
| S4 phase program | Yes | 9 phases |
| S5 depth requested | No | |
| S6 high-risk class | Yes | public API, external-source trust boundary |
| S7 5+ files | Yes | about 55 new files, 3 one-line edits |

Score 4/7 (HIGH).

| Strategy | Agent count | Verdict |
|---|---|---|
| Sequential | 7 (one per loop step) | **Chosen.** The steps are a strict chain (models -> registry -> analytics -> router -> web -> E2E) over shared contract files; splitting would put two writers on `common.py`, `identity.py` and the layout. |
| Parallel subagents | 1 + 2 (api, web) + 1 merge = 4 for EXECUTE | Rejected: the web half cannot start before the response models are final, and the contract files are shared. |
| Workflow | P7 x A1 x I1 = 7 | Rejected: no workflow runner in this harness; item count is known. |
| Agent team | M3 x R1 = 3 | Right by score, but team tooling is unavailable here and supervision gates make live cross-talk unnecessary. |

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
- [x] What was tested manually: owner, 2026-11-17, on the PC via a local preview of the worktree build (`claude/pair-trading-p01-identity`) against a copy of the real store: `/pair-trading` with 74 coins, snapshot 2026-11-11, coin detail drawer, long/short leg selection surviving reload
- [x] Data verified in the store (show command + result): G7 read-only real-store check, parity `{narrative_eligible_count: 74, count: 74, match: true}`, `identity_status` reviewed, `payload_problems` [] (Verification Evidence, report section 6)
- [x] Errors encountered and fixed: fix cycles in the Execution Record; review findings M1-M2, m1-m9 fixed in `2f51f623`
- [x] User confirmation received: 2026-11-17, owner "it works" (User Confirmation)

---

## Entry Gate

- Phase 0 complete: all ten plan files exist, the single validator round has no blocking failure, and the owner approved the plan set.
- This plan's `## Validate Contract` is written by vc-validate-agent (inner PVL, 17-11-26, Gate: PASS); see the end of this file.
- The owner said "ENTER EXECUTE MODE" for Phase 01, or the owner's pre-authorization recorded 17-11-26 applies (EXECUTE starts automatically only when the contract reads Gate: PASS).
- No owner decision is needed to start. The identity verification rule is the technical default in the contracts REF section 5; the owner's gate is the one-time review of the registry content at Step G6.
- A work branch from an agreed clean base. The checkout on 16-11-26 had 31 unrelated modified files on `claude/w8d3-local-x-config`; this phase must not be built on top of them or touch them.
- A saved test baseline for the base commit (pytest, vitest, tsc, island build, `pairs.spec.ts`), so gates read "no failure beyond the baseline" (D-32).
- For Step G only (live probe): owner approval recorded 17-11-26 for each probe host, read-only instrument metadata only (CoinGecko coin detail and exchange tickers, Binance spot and USD-M `exchangeInfo`, Bybit instruments-info, Hyperliquid `meta`). Steps A-F need no provider call.

---

## Blast Radius

Exact list: `phase-blast-radius-registry.md`, section "Phase 01". Summary:

- New: `api/models/pair_trading/{__init__,common,events,universe}.py`; `api/data/pair_trading/{__init__,identity,sources,universe}.py`, `identity.json`, `sources.json`; `api/analytics/pair_trading/{__init__,universe}.py`; `api/routers/pair_trading/{__init__,universe}.py`; `api/scripts/pair_trading_identity_probe.py`, `seed_e2e_pair_trading.py`, `pair_trading_seed/{__init__,universe}.py`; `api/tests/pair_trading/**`; `web/app/pair-trading/{layout,page}.tsx`; `web/components/pair-trading/**` (`SectionNav`, `SelectionBar`, `ValueCell`, `status/SectionStatus`, `coin/CoinDetail`, `coins/`); `web/lib/pair-trading/**`; `web/lib/api/pair-trading/{client,universe}.ts`; `web/lib/types/pair-trading/{common,universe}.ts`; `web/e2e/pair-trading-screen.spec.ts`; `process/features/pair-trading/_GUIDE.md`.
- Edited, additive, one line each: `api/main.py` (import + include), `web/components/shell/AppNav.tsx` (one row), `web/playwright.config.ts` (one chained command + three env names).
- Risk tier: RT3 plus Playwright (shared entry files, public API, a new route). No deploy or runtime change, no new dependency, no scheduled task.
- Not touched: everything in the registry's forbidden list, in particular `/pairs`, `api/analytics/attention/**`, `api/data/attention/**`, the three existing guard tests, both existing seeders, `.github/**`, `.gitignore`, the perp lane.

---

## Implementation Checklist

Each step ends with its own test gate; fix inside the step before moving on. Names are from the contracts REF; do not rename.

### Step 0 - Pre-phase research (RESEARCH loop step; present findings and STOP)

- [x] 0.1 Re-read the EXISTING symbols in the Overview table and report any drift. (17-11-26, see Research Findings: R-1..R-9)
- [x] 0.2 Run `eligibility(load_config(), load_universe_rows()[0])` read-only and record the count and snapshot date (was 74 on 11-11-26). (17-11-26, worktree cache: 100 rows, snapshot 2026-11-16, 73 eligible, same with `today=` passed; Binance venue list `missing`, Hyperliquid `ok`. The owner-PC cache may differ; G7 records the real figure.)
- [x] 0.3 Confirm whether `SCREENER_CACHE_ROOT` alone redirects `attention/universe.json` and the venue lists for the E2E run, and which config files (`discovery.json`, `attention_narratives.json`) the seeded stack reads. Decide how the universe fixture is seeded without editing `seed_e2e_cache.py`. (R-5, D-4)
- [x] 0.4 Confirm how `api/main.py` and the existing routers register sub-routers, so the section router's explicit includes follow the same pattern. (R-6, D-3)
- [x] 0.5 Check the three existing guard tests against the planned file, symbol and copy names (no token from `TOKENS`), and confirm `market_cap_rank` is not caught by any of them. (R-8)
- [x] 0.6 Record the test baseline. Present findings to the owner. PAUSE.

### Step A - Shared models (the honesty contract)

- [x] A1. `api/models/pair_trading/common.py`: `ValueState`, `Provenance`, `Sourced[T]`, `SourceStatus`, `Coverage`, `BarInterval` exactly as REF section 4, with the five invariants as model validators.
- [x] A2. `api/models/pair_trading/events.py`: `EventRecord` as REF 11.4, validators: month or quarter precision requires `end`; a vote requires `end`; `size` requires `size_measure`.
- [x] A3. Tests `test_common_envelope.py`, `test_events_model.py`: each invariant has a passing and a failing case (for example `state="ok"` with `value=None` is rejected; `identity-unverified` with a value is rejected; a bare `0` cannot stand in for a missing value).
- [x] A4. Run `uv run --project api pytest api/tests/pair_trading/test_common_envelope.py api/tests/pair_trading/test_events_model.py -q` - green.

### Step B - Source registry and approval gate

- [x] B1. `api/data/pair_trading/sources.json` with every candidate row of REF section 6, all `pending` except the four "01 probe" rows (CoinGecko coin detail and exchange tickers; Binance `exchangeInfo` spot and USD-M; Bybit instruments-info; Hyperliquid `meta`), which carry the owner's approval of 17-11-26 (`status: approved`, `date: 2026-11-17`, scope `collect: true, retain: true, display: false, retain_raw: false`, `record_ref` = this plan's Validate Contract), plus the narrative universe snapshot as an internal source; schema as REF section 6. Identity-probe rows are separate ids from the same venues' bar or activity rows, so approving a probe row approves no price source. `sources.py`: `load()`, `get(source_id)`, `permits(source_id, action) -> bool`, `status_rows(...)`, `record_status(source_id, ...)` (per-source status files under `cache/pair_trading/_status/` that `/section` reads), path override `PAIR_TRADING_SOURCES_PATH` resolved at call time.
- [x] B2. Tests `test_sources_gate.py`: a `pending` source refuses and no HTTP client is constructed (the client factory is injected and asserted not called); a malformed file fails loudly with the row named; a duplicate id fails; the override is honoured when set after import; a recorded failure produces "unavailable since" with the last success time kept.
- [x] B3. Run the touched test file - green.

### Step C - Identity registry

- [x] C1. `api/data/pair_trading/identity.json` (status `proposed`) and `identity.py` with the interface in REF section 5; path override `PAIR_TRADING_IDENTITY_PATH`. Join on CoinGecko id, accepting `alt_ids`.
- [x] C2. First real content (decision D-2): one entry per eligible coin keyed by the snapshot's CoinGecko `id`, with `symbol`, `alt_ids: []` and `markets: []`, plus `lineage` rows only for the renames named in REF section 5 rule 7 that concern an eligible coin (`evidence.ref` = that REF line, `ratio: null`, so earlier history stays `identity-unverified`). No market row is written before the Step G probe: the 15-11-26 research matrix is not a repo artifact (only its summary in REF section 5 rule 7 is), and no evidence `method` in the REF enum describes "named in program research, not re-read", so writing market rows now would invent evidence. Trap markets (PUMP, SHIB/PEPE thousand-unit, old LIT, ADA on Hyperliquid) live in the C3 fixture and enter the real file only through the probe proposal and the G6 review. `status: "proposed"`; nothing is invented to fill a cell.
- [x] C3. Fixture `api/tests/pair_trading/fixtures/identity/` with the three AC-3 cases: a same-ticker different-asset market, a renamed ticker with lineage, a thousand-unit market.
- [x] C4. Tests `test_identity.py`: same-ticker market resolves to `identity-unverified` and yields no market; the renamed coin is one coin with the change in `lineage`; `to_coin_units(1000 x price, market)` returns the per-coin price (hand-computed); a redenomination without `ratio` leaves earlier history `identity-unverified`; an unknown CoinGecko id is `no-market-data-source`, not an error; a bad registry row fails loudly with the coin named.
- [x] C5. Run the touched test file - green.

### Step D - Universe composition and API

- [x] D1. `api/data/pair_trading/universe.py`: `load(today) -> PairUniverse` built only from `load_universe_rows()`, `eligibility(load_config(), rows, today=today)` (the same call and the same `today` as `build_discovery`, which the router passes as UTC today), `universe_store.read_latest()` and `narratives.memberships(eligible, min_narrative_coins(cfg), doc)` (the narrative page passes the eligible list, not all rows). The CoinGecko `id` and `market_cap_rank` come from the matching row of `u.rows` (which includes exit-band members under `enforce`); `market_cap_rank` is the row's `rank` when present, else the 1-based position in `load_universe_rows` order. No second eligibility rule, no exchange filter. Two distinct missing cases: universe rows missing (`load_universe_rows` returns `[]` with its reason) gives an empty list with that reason and no substitute; the narratives file failing to load lists the coins with narratives marked unavailable. A `reference` override in `attention_universe.json` gives symbol-only rows with no `id`: every coin then reads `no-market-data-source` and the list date reads `missing` (not the snapshot date).
- [x] D2. `api/analytics/pair_trading/universe.py`: per coin, the market state per source from `identity.state_for`, the price-source statement (`Sourced[str]`, `no-market-data-source` when no verified market on an approved price source), narrative memberships with primary and an `unassigned` flag, `coverage_by_source`, and `parity` (count from the narrative path vs this list, `match`).
- [x] D3. `api/models/pair_trading/universe.py`, `api/routers/pair_trading/universe.py`: `GET /section`, `GET /universe`, `GET /identity?symbol=` (404 unknown symbol, 422 malformed). Store reads only.
- [x] D4. `api/routers/pair_trading/__init__.py`: `router = APIRouter(prefix="/api/pair-trading")` with one explicit `router.include_router(universe.router)`. `api/main.py`: one import and one `include_router` after `pairs.router`. Later phases add their own include line while they hold the file (registry transfer order).
- [x] D5. Tests `test_universe_parity.py` (seeded snapshot with one coin that has no market anywhere: list equals `eligibility(load_config(), rows, today=T).eligible` coin for coin and in order, and its length equals `build_discovery(window, today=T).eligible_size` on the same seeded cache; count and date present; the no-market coin is present and reads `no-market-data-source`; changing the snapshot changes the list; an `enforce` ledger with an exit-band member keeps parity), `test_universe_router.py` (shapes, 404/422, an Unassigned coin is listed, narrative-unavailable state, `market_cap_rank` equals the snapshot row's `rank`, `/section` returns the date, the count and one status row per source and no view list, and only the three Phase 01 paths exist under `/api/pair-trading/`).
- [x] D6. Every Phase 01 test module (Steps A-G) runs under one autouse fixture in `api/tests/pair_trading/conftest.py` that depends on `isolated_cache`, redirects `api.data.watchlist.DEFAULT_WATCHLIST_PATH` to `tmp_path`, sets `PAIR_TRADING_IDENTITY_PATH` and `PAIR_TRADING_SOURCES_PATH` to `tmp_path` copies, and blocks the network (pattern `block_network` in `api/tests/data/attention/`). Verify with the `--setup-show` count check from all-tests.md rule 10 (SETUP count of `isolated_cache` == collected tests in `api/tests/pair_trading`) and a before/after size + mtime + sha256 snapshot of the real `api/data/cache/`, `api/data/watchlist.json`, `api/data/pair_trading/identity.json` and `sources.json`.
- [x] D7. Run the touched test files - green.

### Step E - No-verdict gate for the section

- [x] E1. `api/tests/pair_trading/no_verdict.py` (word lists, the closed list of `source_text` fields, the single documented factual exception `market_cap_rank`, the explicit list of section models and seeded requests) and `test_no_verdict_contract.py` with the checks in REF section 13: schema field names, enum values and payload values. The rendered-copy check lives in the web tests (F5, G3). No test scans source code for words.
- [x] E2. Planted-label check: the gate goes red for a planted field name, a planted enum value and a planted payload word, stays green for a `source_text` field containing the same word, and goes red if `market_cap_rank` appears on any model other than the universe coin or a second exception is added without a reason.
- [x] E3. Run it together with the three existing guard tests - all green, existing files unmodified (`git diff --quiet` on them).

### Step F - Web: section shell and coin list

- [x] F1. `web/lib/types/pair-trading/{common,universe}.ts` mirroring the models; `web/lib/api/pair-trading/client.ts` (the `getJson` pattern of `web/lib/api/pairs.ts`, copied, not imported) and `universe.ts`.
- [x] F2. `web/lib/pair-trading/selection.ts` (all parameters of REF section 7, `mode` = `usd` | `btc`, pure parse and serialize, `usePairSelection`), `views.ts` (the list of built views; one entry in this phase), `format-value-state.ts` (one plain phrase per `ValueState`, for example "identity unverified", "no market data source", "conversion unavailable").
- [x] F3. `web/app/pair-trading/layout.tsx`: section title "Pair Trading", universe count and list date, the status panel (`status/SectionStatus.tsx`: one row per source with state and dates from `/section`), selection bar (long leg, short leg). `SectionNav.tsx` renders nothing while `views.ts` has one entry. `AppNav.tsx`: one row. Every component that calls `usePairSelection` (and so `useSearchParams`) renders inside a `<Suspense>` boundary; this is the repo's first `useSearchParams` use and Next 15 `next build` fails without it.
- [x] F4. `web/app/pair-trading/page.tsx` + `web/components/pair-trading/coins/**`: table of coins (symbol, name, market-value position, narratives, one cell per source showing the state and the venue's market name when verified, native quote and unit factor, rename marker), narrative filter with an "Unassigned" group, counts "shown / hidden / total", per-source coverage line. `coin/CoinDetail.tsx`: a detail drawer per coin from `/identity` showing evidence, listing-start basis and lineage. Choosing long and short writes the URL and survives reload. The web app computes nothing.
- [x] F5. Vitest: selection parse/serialize round trip and rejection cases (an unknown `mode` is rejected); each `ValueState` phrase; table render branches (verified, unverified, legacy, none, unassigned, narrative-unavailable, API error keeps the last data with a dated note); a rendered-copy check that the text rendered by these components contains no word from the forbidden list. Mutation-check each distinct render branch once.
- [x] F6. Run `pnpm --filter web test` for the touched files, then `pnpm --filter web exec tsc --noEmit --incremental false`, then `pnpm --filter web build` (islands + `next build`; compared with the same command run once on the base commit before Step F) - green.

### Step G - Seeder, E2E and the owner-PC identity probe

- [x] G1. `api/scripts/seed_e2e_pair_trading.py` (guard against the real cache root and the real identity and source files, as `seed_e2e_cache._guard` does; one explicit call to the universe seed and its check), `pair_trading_seed/__init__.py`, `pair_trading_seed/universe.py`: writes the universe snapshot and fixture identity and source files through the real writers, calls the real `universe` analytics, and `check()` fails with the missing states unless all are present: verified, unverified (same-ticker), legacy with lineage, thousand-unit, no-market coin, Unassigned coin, one coin each quoted in USD, USDT and USDC (so later phases' conversion fixtures attach to real rows).
- [x] G2. `web/playwright.config.ts`: chain the seeder after `seed_e2e_equities.py`; add `PAIR_TRADING_IDENTITY_PATH`, `PAIR_TRADING_SOURCES_PATH`, `PAIR_TRADING_COLLECTOR: "0"` to `apiEnv`.
- [x] G3. `web/e2e/pair-trading-screen.spec.ts`: nav entry opens the section; count and date shown; the no-market coin is listed with its phrase; the unverified cell shows no market name or figure; the renamed coin is one row with the marker; the thousand-unit row shows the unit factor; narrative filter changes the shown count; leg selection persists across reload; the status panel lists each source with a state; no sub-navigation link and no chart, headline, supply or conditions element is present; visible page text contains no word from the forbidden list.
- [x] G4. `test_seed_universe.py`: the seeder's `check()` is proven to fail when a designed state is removed.
- [x] G5. `api/scripts/pair_trading_identity_probe.py` (owner-PC, read-only network, refuses any host whose source is not approved, stops at the first 429): fetches the venue instrument lists and the mapping, compares with `identity.json`, and writes a dated proposal and difference report under `cache/pair_trading/identity_probe/`. It never edits `identity.json`. `test_identity_probe.py` covers it with recorded-shape fixtures and an opt-in `-m integration` shape pin.
- [x] G6. Owner runs the probe on the PC; the differences are reviewed; the owner approves the `identity.json` content, whose `status` becomes `reviewed` in a commit that cites the probe report. Coins still unresolved stay `unverified`. (Owner approval 2026-11-17 "approve as proposed"; commit `c3792419` cites `api/data/cache/pair_trading/identity_probe/2026-11-17/report.md`; 122 verified / 308 unverified rows exactly as proposed; perp identity rule deferred to Phase 02.)
- [x] G7. Full gates once (Exit Gate). On the PC, against the real store and read-only: record the parity figure (count, snapshot date, `match: true`) and run the `no_verdict.py` payload-value check over the real `/universe` and `/section` responses (real coin and narrative names). Then `process/features/pair-trading/_GUIDE.md` status line updated. (Main, 2026-11-17T15:49:54Z, SHA `ca4d411a`, read-only on a temporary copy of the owner's real store `C:/Users/jamir/documents/my_site/api/data/cache` attention + narrative: `/universe` 200, parity `{narrative_eligible_count: 74, count: 74, match: true}`, snapshot 2026-11-11, narratives 2026-10-18; `/section` `eligible_count` 74, `identity_status` reviewed; `payload_problems` [] on `/universe` and `/section`; `eligible_discovery_symbols()` = 74. Full gates: EVL `5a4e404c` and EVL delta `c4ece126`, no failure beyond baseline. `_GUIDE.md` status line updated 17-11-26.)

---

## Acceptance Criteria

| ID | Criterion | Proven by |
|---|---|---|
| P01-1 (AC-1) | The navigation shows "Pair Trading" and it opens; `/pairs` keeps its name, address and content | `pair-trading-screen.spec.ts` nav scenario; `web/e2e/pairs.spec.ts` passing with no edit |
| P01-2 (AC-2) | The list equals the narrative eligible list for the same snapshot, coin for coin; count and list date shown; a coin with no market on any source is present and reads "no market data source" | `test_universe_parity.py`; E2E |
| P01-3 (AC-3) | Data attaches only through a verified identity; an unconfirmed source reads "identity unverified" with no figure; a renamed coin is one identity with the change marked; a thousand-unit market is expressed per coin | `test_identity.py` on the three-case fixture; E2E; owner-PC probe report (Hybrid) |
| P01-4 (SPEC outcome 5) | Coins can be filtered by narrative; coins in no narrative are in an "Unassigned" group | vitest + E2E |
| P01-5 (opens AC-20) | Every value in the phase's responses is an envelope with source and date or a named missing state; no zero or blank stands in | `test_common_envelope.py`; `test_universe_router.py` |
| P01-6 (opens AC-19) | No verdict field, value or wording in the section's schemas, payloads or rendered copy; the only rank-like field is the documented factual `market_cap_rank`; the gate goes red on a planted label; existing guards unchanged | `test_no_verdict_contract.py`; vitest and E2E rendered-copy checks; three existing guard tests |
| P01-7 (C-12) | No request is made to a source without an approval record | `test_sources_gate.py`; probe refusal test |
| P01-8 | Nothing is shown for a view or panel that is not built: no sub-navigation link, no chart, headline, supply or conditions element, and no API path beyond the three of this phase | `test_universe_router.py` path assertion; E2E absence assertions |
| P01-9 | The narrative page's own output is unchanged | narrative E2E and discovery tests pass with no edit under `api/analytics/attention/`, `api/data/attention/`, `web/app/narrative/` |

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

pnpm --filter web build
# Expected: exit 0, or no failure beyond the same command on the base commit (first useSearchParams use; next build is the deploy path)

cd web && SCREENER_REFRESH_WORKER=0 pnpm test:e2e -- pair-trading-screen pairs screener narrative contrast
# Expected: pair-trading-screen.spec.ts passes; pairs, screener, narrative and contrast specs show no failure beyond the base-commit run and are unmodified

node .claude/skills/vc-generate-plan/scripts/validate-plan-artifact.mjs process/features/pair-trading/active/pair-trading_16-11-26/phase-01-identity_PLAN_16-11-26.md
node .claude/skills/vc-generate-phase-program/scripts/validate-umbrella-artifact.mjs process/features/pair-trading/active/pair-trading_16-11-26/pair-trading-umbrella_PLAN_16-11-26.md
# Expected: 0 failures each

git diff --stat <base>..HEAD -- api/routers/pairs.py web/app/pairs web/components/pairs api/analytics/attention api/data/attention .github
# Expected: empty
```

- [x] All checklist items checked, including the owner-PC probe (G5-G6) with its report path recorded.
- [x] The parity figure from the real store recorded in the report (count, snapshot date, `match: true`).
- [x] Regression: `/pairs` and `/narrative` E2E pass unchanged.
- [x] Independent tester re-ran the gates; the owner reviewed the identity registry content and confirmed the coin list on the PC (User Confirmation 2026-11-17, "it works").
- [x] Phase report written to the report destination above.

What green proves: the section exists, its list is the narrative list, identity is checked and visible, and the shared mechanisms work. What it does not prove: any price, bar, return or evidence figure; contract-level venue identity beyond what the probe could read.

---

## Blockers That Would Justify BLOCKED Status

- Phase 0 not exited, the validate-contract still a placeholder, or no "ENTER EXECUTE MODE" from the owner.
- The owner has not reviewed the identity registry content (Step G6): the phase stays at 🧪 TESTING.
- Parity cannot hold without changing a file under `api/analytics/attention/` or `api/data/attention/`.
- The E2E universe fixture cannot be seeded without editing `seed_e2e_cache.py` or the narrative config files (found at Step 0.3).
- A probe host is not approved: Steps A-F can finish, the phase stays at 🧪 TESTING until the probe runs; it is not marked VERIFIED on fixtures alone.
- An existing guard test or `pairs.spec.ts` fails because of this phase's change.
- A needed edit falls outside the Phase 01 registry rows.

---

## Research Findings (Step 0, 17-11-26)

Read in the worktree `C:/Users/jamir/Documents/my_site-pair-trading` (branch `claude/pair-trading-p01-identity`, base `origin/main` ba5a3f5 + 149a6c91). No source file was changed. Drift against the Overview table and REF sections 1-5, 7, 13, 14:

| # | Fact | Finding | Effect |
|---|---|---|---|
| R-1 | `eligibility` signature and lines | `discovery.py:426`, signature as REF 1. `build_discovery` at 473 calls `eligibility(cfg, urows, today=today)` (line 486) with `today = utc_today()` from `api/routers/discovery.py:34`, not the bare call in the Overview. | D1/D5 pass the same `today` (D-1). |
| R-2 | Eligibility is not a pure function of the rows | `_onboarding_view` (394) reads `onboarding_settings.safe_load()` (`api/data/coin_onboarding.json`, mode `shadow` today) and the ledger under `CACHE_ROOT/attention/onboarding`; under `enforce` exit-band members (rank 101..band) are appended to the rows. REF 1 omits this. | Parity must call `eligibility` itself, never re-filter rows; id/rank looked up in `u.rows` (D-1). Not a contract error, no REF edit. |
| R-3 | `.eligible` content | A list of upper-case symbols in universe order, not ids. The CoinGecko `id` is on the row dicts. | Join symbol -> row -> `id` (D-1). |
| R-4 | `narratives.memberships` | Fields match REF 1. `build_discovery` passes the eligible list and `min_narrative_coins(cfg)`; `unassigned` is therefore within the eligible list. `load_narratives` raises on a missing or invalid file. | D1 uses the same arguments and catches the load failure as "narratives unavailable". |
| R-5 | E2E paths | `universe_store` (`attention/universe.json`), the onboarding ledger and the venue lists (`tradeable_markets`) resolve from `cache.CACHE_ROOT` at call time, so `SCREENER_CACHE_ROOT` redirects them. `discovery.json`, `attention_narratives.json`, `attention_universe.json` and `coin_onboarding.json` are fixed repo paths with no env override: the seeded stack reads the real ones. `seed_e2e_cache.py` writes no attention universe snapshot. `narrative.spec.ts` route-mocks `/api/narrative/discovery`. `symbol_index._universe_ranks` reads the snapshot only to break name ties. | Seeding is possible without touching `seed_e2e_cache.py` (D-4). |
| R-6 | Router registration | `api/main.py` 114-126: thirteen top-level `app.include_router` calls, `pairs.router` at 123 (matches). No router in `api/routers/` uses `router.include_router`; each declares its own `APIRouter(prefix=...)`. | Nested include is a first in this repo (D-3). |
| R-7 | Nav and Playwright | `AppNav.tsx` `ROUTES` lines 18-25, six rows, active rule at 39 (matches). No test asserts the nav row count. `playwright.config.ts` webServer command (106-111) has a `D18` branch (`daily_gap_e2e seed && serve`) and the normal chain `seed_e2e_cache.py && seed_e2e_equities.py && uvicorn`; `apiEnv` lines 31-55. | G2 chains only into the non-D18 branch. |
| R-8 | Existing guards | `test_no_verdict_symbols.py` scans `.py/.ts/.tsx/.svelte/.css/.js` under `api/` and `web/` for exact `TOKENS` (e.g. `narrative_state`, `leg_context`, `/scalp`, `confidence-badge`); `market_cap_rank` matches none. `test_no_narrative_verdict_fields.py` checks openapi schemas whose names start with `NarrativeHistory`/`NarrativeMindshare`/`NarrativeComposite` and scans only the narrative package. `test_screener_no_verdict_contract.py` covers screener models only. No planned REF name collides with an existing pydantic model name in `api/` (checked `SourceStatus`, `Coverage`, `Provenance`, `Sourced`, `EventRecord`, `Pair*`, `Universe*`, `Identity*`, `Section*`; only non-model dataclasses share names). | No planned name trips a guard; new code must avoid the identifier `narrative_state` and the model-name prefixes above. |
| R-9 | Identity evidence | The "15-11-26 research matrix" cited by C2 is not in the repo; only its summary (REF 5 rule 7) is. `tradeable_markets.ALIASES` is a ticker-alias table (REF 1 says so). | C2 rewritten (D-2). |

Other Overview rows (`load_universe_rows`, `TOP_N = 100`, `universe_store.read_latest()["date"]`, `web/lib/api/pairs.ts :: getJson` 10 s timeout, `conftest.isolated_cache` opt-in patching `cache.CACHE_ROOT`) match. Eligible count: 73 on the worktree cache (snapshot 2026-11-16).

## Decision Summary (INNOVATE, 17-11-26)

| # | Question | Chosen | Rejected |
|---|---|---|---|
| D-1 | How universe parity reads the same snapshot as `/api/narrative/discovery` | `pair_trading/universe.load(today)` makes the identical calls `build_discovery` makes (`load_universe_rows()`, `eligibility(load_config(), rows, today=today)`, `memberships(eligible, min_narrative_coins(cfg), load_narratives())`), with `today` = UTC today in the router. `parity` = `len(eligible_discovery_symbols())` vs the list length with `match`; the test additionally proves equality with `build_discovery(...).eligible_size` on one seeded cache and under an `enforce` ledger. | Calling `build_discovery` at request time (reads every attention series; slow, couples to scoring); copying the class rules (a second eligibility rule); a new shared helper in `discovery.py` (forbidden path). |
| D-2 | `identity.json` initial content | Eligible coins keyed by snapshot `id`, `markets: []`, `lineage` only for REF-5-rule-7 renames with `ratio: null`; `status: proposed`. Market rows arrive only via the Step G probe proposal and the G6 review. Before that, and while every source is `pending`, cells read `source-not-approved` and the price-source line `no-market-data-source`. | Market rows marked `unverified` from the research summary (no truthful `evidence.method` exists for them; would invent evidence); rows from `tradeable_markets.ALIASES` (ticker-only by its own docstring). |
| D-3 | Router and seeder registration | `api/routers/pair_trading/__init__.py` holds `router = APIRouter(prefix="/api/pair-trading")`; each module router has no prefix and is added with one `router.include_router(<module>.router)`; `api/main.py` gets one import and one `app.include_router(pair_trading.router)` after line 123. `seed_e2e_pair_trading.py` calls `pair_trading_seed.universe.seed()`/`check()` explicitly. The router test asserts the set of `/api/pair-trading/` paths in `app.openapi()`. | Auto-discovery of modules (hidden registration); a prefix per module router (double prefix risk). |
| D-4 | E2E universe fixture | The pair seeder writes the snapshot with `universe_store.write_snapshot` under `SCREENER_CACHE_ROOT` (guarded like `_guard`), with fixture symbols chosen so that the real `discovery.json` class rules keep them and the real `attention_narratives.json` gives at least one member and one Unassigned coin; `check()` re-runs `eligibility` and fails if a designed coin is not eligible. Identity and source files go to `PAIR_TRADING_*_PATH` fixture paths. | Editing `seed_e2e_cache.py` or the narrative config files (forbidden); route-mocking the API in the E2E (would not prove parity). |
| D-5 | No-verdict gate | Typed boundaries only, as REF 13: openapi schema field names and enum/Literal values for paths under `/api/pair-trading/`, string values of seeded responses minus the closed `source_text` list, rendered text in vitest and E2E (excluding `data-source-text`). Lists and the single `market_cap_rank` exception with its reason live in `no_verdict.py`; the planted-label test builds throwaway pydantic models and payloads. | Any source-file word scan (REF 13 forbids it; the existing token scan stays the only one). |
| D-6 | Layout and coin-list surface | `layout.tsx` renders header (title, count, date), `SectionStatus` and `SelectionBar`; `SectionNav` returns `null` while `views.ts` has one entry; `page.tsx` renders only the coin table, narrative filter, counts and coverage line; `CoinDetail` is a drawer opened from a row, not a tab or route. No placeholder panel, tab, link or "coming soon" text for Screen chart, Pair, Timeline, headlines, supply or conditions. | A tab strip with disabled future views; a separate `/pair-trading/coins` route (REF 2: the list is not a view). |

## Inner Loop Refresh Note (17-11-26)

Changed by RESEARCH/INNOVATE/PLAN-SUPPLEMENT: Step 0 items 0.1-0.5 ticked with results; C2 rewritten (D-2); D1 and D5 tightened (D-1, R-1..R-4). Unchanged: REF, registry, umbrella (no contract fact is wrong; R-2 is an omission recorded here, not a contract change). Items for PVL to check:

1. Test baseline (0.6) is not recorded; it must be saved on the base commit before EXECUTE.
2. D-3 introduces the repo's first nested `include_router`; PVL confirms the openapi paths come out as `/api/pair-trading/{section,universe,identity}`.
3. D-4 depends on the real `discovery.json` and `attention_narratives.json`; if a later edit to those files drops a fixture coin, `check()` fails loudly rather than the spec passing on a smaller list.
4. Writing `attention/universe.json` into the shared E2E cache also feeds `symbol_index` name tie-breaks; PVL confirms `screener.spec.ts` is unaffected (fixture ids should not collide with the screener's seeded symbols).
5. Before G6 the real page shows every cell as `source-not-approved`; the owner should expect that on the PC until the probe review and the price-source approvals (Phase 02).

## Phase Loop Progress

Orchestrator reads this before deciding which subagent to spawn next. The canonical 7-step inner loop
`R → I → P → PVL → E → EVL → UP` SKIPS SPEC (SPEC ran once in the outer program loop).

- [x] 1. RESEARCH — research-agent: Step 0 done (0.1-0.5; 0.6 baseline is an EXECUTE precondition, not run here by instruction); test context loaded; plan drift checked (R-1..R-9, 17-11-26); findings go to the owner with the PVL stop
- [x] 2. INNOVATE — innovate-agent: approach confirmed against the contracts REF; Decision Summary written (D-1..D-6, 17-11-26)
- [x] 3. PLAN-SUPPLEMENT — plan-agent: this plan updated with research gaps; Inner Loop Refresh Note written (C2, D1, D5 and Step 0 changed; 17-11-26)
- [x] 4. PVL — vc-validate-agent: full V1-V7 (inner PVL, 17-11-26); validate-contract written per `.claude/skills/vc-validate-findings/references/example-validate-output.md`; Gate: PASS; 7 plan fixes applied (P1-P7 in the contract)
- [x] 5. EXECUTE — Steps A-F and G1-G5 done 17-11-26 on `claude/pair-trading-p01-identity` (code commit `9d424f0a`); per-step gates green; final gates no failure beyond baseline; live probe run (stopped at the first CoinGecko 429, proposal under `api/data/cache/pair_trading/identity_probe/2026-11-17/`). See Execution Record. G6 and G7 open.
- [x] 6. EVL — independent tester (P01EVL, 17-11-26): every gate re-run on `9d424f0a`, no failure beyond baseline; forbidden paths and guards unchanged; changed paths all inside the Phase 01 registry rows. See EVL HANDOFF SUMMARY.
- [x] 7. UPDATE PROCESS — phase report `phase-01-identity_REPORT_16-11-26.md` written, umbrella state updated, backlog notes B-a..B-e written, process commit done (17-11-26); STOP for the owner

**Validate-contract required before execute.** If step 4 (PVL) is unchecked or `## Validate Contract`
reads "(placeholder — vc-validate-agent writes this section before EXECUTE)", the orchestrator must
spawn vc-validate-agent first. A partial contract missing Plan updates applied / Execute-agent
instructions / Test gates is treated as a placeholder. This program is supervised: a written contract
is still not permission to execute.

---

## Touchpoints

- Created: the Phase 01 rows of `phase-blast-radius-registry.md` (listed under Blast Radius above).
- Edited: `api/main.py`, `web/components/shell/AppNav.tsx`, `web/playwright.config.ts` (additive, one owner).
- Read only: `api/analytics/attention/discovery.py`, `universe.py`, `narratives.py`, `universe_classes.py`; `api/data/attention/universe_store.py`, `tradeable_markets.py`; `api/data/cache.py` helpers; `api/scripts/seed_e2e_cache.py` (`_guard` pattern); `web/lib/api/pairs.ts` (pattern).

---

## Public Contracts

- New: `GET /api/pair-trading/section`, `/universe`, `/identity`; route `/pair-trading`; env `PAIR_TRADING_IDENTITY_PATH`, `PAIR_TRADING_SOURCES_PATH`; the shared models and selection parameters that later phases rely on (contracts REF sections 3-7, 11.4, 13, 14).
- Unchanged: every existing route, response, page and env name; `/pairs`; narrative eligibility and its page; the screener; the three existing guard tests.
- Compatibility rule for later phases: `common.py`, `events.py` and `selection.ts` are frozen after this phase and change only through the contract owner. The section router, the seeder runner, `sources.json`, the gate lists, the layout, the Screen page, the status panel, the coin drawer and `views.ts` pass to later phases in the registry's transfer order; each adds its own lines only.

---

## Verification Evidence

| Gate / Scenario | Strategy | Proves SPEC criterion |
|---|---|---|
| `pair-trading-screen.spec.ts` nav scenario + `pairs.spec.ts` unchanged | Fully-Automated | AC-1 |
| `test_universe_parity.py` (seeded list incl. a coin with no market; compared with `eligibility`) + E2E count and date | Fully-Automated | AC-2 |
| `test_identity.py` on the same-ticker, renamed and thousand-unit fixture + E2E cells | Fully-Automated | AC-3 (automated leg) |
| Owner-PC `pair_trading_identity_probe.py` report reviewed; `identity.json` set to `reviewed` | Hybrid | AC-3 (live leg) |
| `test_common_envelope.py`, `test_universe_router.py` (named states, no zero stand-in) | Fully-Automated | opens AC-20; C-3, C-8 |
| `test_no_verdict_contract.py` (schema names, enum values, payload values, planted-label check, factual-exception check) + rendered-copy checks in vitest and E2E + existing guards | Fully-Automated | opens AC-19 |
| `test_sources_gate.py` (no client built for an unapproved source) | Fully-Automated | C-12 |
| `test_universe_router.py` path assertion + E2E absence assertions | Fully-Automated | nothing unbuilt is shown (program rule) |
| narrative E2E and discovery tests unmodified and green | Fully-Automated | SPEC Out Of Scope (eligibility unchanged) |

Manual test for the owner after EVL: open `/pair-trading` over Tailscale, read the count and date against the narrative page's Discovery tab, open three coins of your choice in the detail drawer (one renamed, one thousand-unit, one with no market), pick two legs, reload.

---

## Test Infra Improvement Notes

(none identified yet)

---

## Resume and Execution Handoff

- Selected plan file path: `process/features/pair-trading/active/pair-trading_16-11-26/phase-01-identity_PLAN_16-11-26.md`
- Last completed step: UPDATE PROCESS (inner loop step 7, 17-11-26) and owner User Confirmation 2026-11-17; status ✅ VERIFIED
- Validate-contract status: written 17-11-26, Gate: PASS (inner-pvl: phase-01)
- Supporting context files loaded: `process/context/all-context.md`, `architecture.md`, `operating-instructions.md`, `north-star.md`, `decisions.md`, `data-sources/all-data-sources.md`, `tests/all-tests.md`; the umbrella plan; `pair-trading-contracts_REF_16-11-26.md`; `phase-blast-radius-registry.md`; the frozen SPEC
- Execute anchor: `process/features/pair-trading/active/pair-trading_16-11-26/phase-01-identity_PLAN_16-11-26.md`
- Supporting phase files: `process/features/pair-trading/active/pair-trading_16-11-26/pair-trading-contracts_REF_16-11-26.md`, `process/features/pair-trading/active/pair-trading_16-11-26/phase-blast-radius-registry.md`, `process/features/pair-trading/active/pair-trading_16-11-26/pair-trading-umbrella_PLAN_16-11-26.md`
- Next step: Phase 01 is closed (✅ VERIFIED 2026-11-17). Phase 06 Stage 1 RESEARCH and Phase 02 RESEARCH, both started 2026-11-17 (research only; no EXECUTE before each phase's PVL and the owner's "ENTER EXECUTE MODE"). Phase 06 Stage 1 still needs the emissions source approved; Phase 02 needs D-PT-2, D-PT-4, P-PT-FX, P-PT-INV and the D-PT-PERP rule from its research, per the umbrella Join Conditions.

## Execution Record (EXECUTE, 17-11-26)

Branch `claude/pair-trading-p01-identity`, base `bfac9ee7`, code commit `9d424f0a`. Times UTC.

| Gate | Command | Result | Time |
|---|---|---|---|
| A4 | `pytest test_common_envelope.py test_events_model.py` | 26 passed | 17-11-26 |
| B3 | `pytest test_sources_gate.py` | 14 passed (fix cycle 1: test clock vs 1 h stale threshold) | 17-11-26 |
| C5 | `pytest test_identity.py` | 14 passed (fix cycle 1: `is` -> `==` in test) | 17-11-26 |
| D6/D7 | `pytest api/tests/pair_trading` + `--setup-show` | 73 passed; `isolated_cache` SETUP 73 == 73 collected (fix cycle 1: Windows asyncio self-pipe is a loopback socketpair, so the conftest blocks every non-loopback connect instead of all connects) | 17-11-26 |
| E3 | pair-trading gate + three guards; `git diff --quiet bfac9ee7` on guards | 35 passed; rc 0 | 17-11-26 |
| F6 | vitest touched files; tsc; `pnpm --filter web build` | 60 passed; rc 0; rc 0 (`/pair-trading` static, 4.83 kB) | 17-11-26 |
| F5 mutation | 12 render-branch mutations (MarketCell, CoinTable, UniverseProvider, SectionNav, ValueCell, SectionStatus, CoinDetail) | 12/12 killed | 17-11-26 |
| G4/G5 | `pytest api/tests/pair_trading` | 117 passed, 1 deselected (integration pin) | 17-11-26 |
| G3 | `pnpm test:e2e pair-trading-screen` | 8/8 after fix cycle 1 (absence selector matched the `coingecko-supply` status row; anchored to `pt-` prefixes) | 17-11-26 |
| Exit | `UV_FROZEN=1 uv run --project api pytest api/ -q` | 4022 passed, 6 skipped, 6 deselected, 0 failed (baseline 3905/6/5) | 03:35-03:58Z |
| Exit | `pnpm --filter web test` | 71 files, 702 passed (baseline 67/642) | 03:35-03:37Z |
| Exit | `pnpm --filter web exec tsc --noEmit --incremental false` | rc 0 | 03:37Z |
| Exit | `cd web && pnpm build:islands` | rc 0 | 03:37Z |
| Exit | `pnpm --filter web build` | rc 0 | 03:38Z |
| Exit | `pnpm test:e2e pair-trading-screen pairs screener narrative contrast` | 46 passed, 3 failed = exactly the baseline failures (`narrative.spec.ts:267`, `narrative.spec.ts:376`, `screener.spec.ts:59`); pair-trading-screen 8/8 | 03:38-03:43Z |
| Exit | forbidden-path `git diff --stat bfac9ee7` and guard/spec `git diff --quiet` | empty; rc 0 | 03:44Z |

- Source ids (E13): internal `attention-universe`, `attention-narratives` (approved, internal stores); probe rows `coingecko-coin-detail`, `binance-spot-instruments`, `binance-usdm-instruments`, `bybit-instruments`, `hyperliquid-meta` (approved 17-11-26, collect/retain only); pending: `binance-usdm`, `binance-spot`, `bybit-linear`, `bybit-spot`, `hyperliquid-perp` (bars), `binance-usdm-activity`, `bybit-activity`, `hyperliquid-activity`, `defillama-emissions`, `coingecko-supply`, `defillama-exchange-balances`, `bybit-margin`, `okx-margin`, `bybit-announcements`, `okx-announcements`, `kucoin-announcements`, `bitget-announcements`, `bithumb-announcements`, `snapshot-governance`. REF 6 rows with no named candidate (conversion source, per-chain staking, publishers, labelled transfers) get their row when their phase names one.
- OpenAPI path set: `/api/pair-trading/identity`, `/section`, `/universe` (asserted in `test_only_three_pair_trading_paths_exist`).
- Isolation: session fixture compares size+mtime of the real `api/data/cache/` tree and sha256 of the real `watchlist.json`, `identity.json`, `sources.json` before/after; the pair-trading suite passes with it.
- `identity.json`: 73 eligible coins of the worktree snapshot 2026-11-16, `markets: []`, lineage for GRAM (TON), SKY (MKR, redenomination), POL (MATIC), RENDER (RNDR), `ratio: null`, `status: proposed`.
- Live probe (Step G5 code + run, 03:58:13Z): no host refused; all four venue lists read; CoinGecko answered 429 after 5 of 73 coins, so the run stopped as designed. Proposal: 11 verified, 419 unverified, 0 legacy rows (verified only where the CoinGecko tickers were read). Files: `api/data/cache/pair_trading/identity_probe/2026-11-17/{proposal.json,report.md}`. `identity.json` not edited. G6 needs a full re-run when the CoinGecko free limit allows (for example `--sleep 15`).
- `web/e2e/.pair-trading-manifest.json` untracked and unstaged after every E2E run (E12); backlog B-a stands.
- Deviations: (1) `sources.json` also has an internal `attention-narratives` row so the narratives date has a source id; (2) `UniverseMarket` carries `registry_status` and `SectionResponse` carries `identity_status` beyond the REF main fields (needed for the legacy marker and the registry state on the page); (3) the conftest blocks non-loopback connects rather than all connects (Windows asyncio needs a loopback socketpair); (4) the shared `UniverseProvider` lives under `coins/**` so the selection bar and the list share one `/universe` load.

### Review follow-up and G6 (17-11-26)

Review findings (agent P01Review on `9d424f0a`) fixed in `2f51f623`; G6 in `c3792419`. Times UTC.

- M1 `CoinTable`: the narrative filter applies only ids listed in `/universe` narratives plus `unassigned`, and nothing while narratives are unavailable; each ignored id gets a visible note. Vitest: hidden/unknown id and narratives-unavailable cases.
- M2 conftest: the real-state check is module-scoped; cache tree limited to `cache/pair_trading/**`; sha256 kept on `watchlist.json`, `identity.json`, `sources.json`.
- m1 `SourceStatus.covered` = cells in state ok (approved for display + current verified market), identical in `/section`, `/universe`, `/identity`; `coverage_by_source` keeps the registry counts (current verified row first), shown as "Registry rows (before approval)".
- m2 `identity.state_for` gates on `display` by default (`action=` parameter for adapters).
- m3 `IdentityMarket` is flat: `market` and `multiplier` are null unless the row is verified; the drawer reads "withheld until verified" / "not verified".
- m4 probe: rows with multiplier ≠ 1 carry the flag "multiplier read from base-asset spelling; needs announcement" (`Market.flags`, shown in the drawer). `evidence.method` stays `venue-field` because it describes the instrument-list listing, not the multiplier.
- m5 probe output `<date>/<HHMMSS>`, refuses to overwrite; default pause 15 s.
- m6 `Parity.match` is false with a `reason` when there is no snapshot list or it is empty; `SectionResponse.eligible_count` is `Sourced[int]` (missing state, never a bare 0).
- m7 `sources.json` loaded once per request (`_Ctx`), passed to `permits`/`state_for`/`status_rows`/`load_registry`.
- m8 the `-m integration` shape pin builds every client through the probe's gate (`_client` -> host check + `sources.gated_client`).
- m9 `payload_problems` walks the response schema; the `source_text` exemption is keyed on (schema, field). Test plants a word in `UniverseNarrative.name` (exempt) and in `Sourced_str_.reason` (red).
- G6: `identity.json` markets merged from `identity_probe/2026-11-17/proposal.json` (run started 04:00:21Z, not stopped, no refusals, no errors): 122 verified, 308 unverified, 0 legacy; lineage and `references` preserved; 10 spelling-multiplier rows flagged; `status: reviewed`.

| Gate (after the last edit, SHA `c3792419`) | Result | Time |
|---|---|---|
| `UV_FROZEN=1 uv run --project api pytest api/tests/pair_trading -q` | 123 passed, 1 deselected | 15:41Z |
| `pnpm --filter web test` | 71 files, 704 passed | 15:41-15:43Z |
| `pnpm --filter web exec tsc --noEmit --incremental false` | rc 0 | 15:44Z |
| `pnpm --filter web build` | rc 0 (`/pair-trading` 5.05 kB) | 15:45Z |
| `cd web && pnpm test:e2e pair-trading-screen` | 8 passed | 15:45-15:47Z |

Full `pytest api/` not re-run: only files under `api/**/pair_trading/**` and `api/scripts/pair_trading*` changed. `web/e2e/.pair-trading-manifest.json` untracked, unstaged.

## EVL HANDOFF SUMMARY (independent tester, 17-11-26)

Worktree `my_site-pair-trading`, branch `claude/pair-trading-p01-identity`, HEAD `9ae2a848`, code under test `9d424f0a` (process-only commit on top). `UV_FROZEN=1`. Times UTC, each command run once from the worktree root.

| Gate | Command | Result | Baseline | Verdict | Time |
|---|---|---|---|---|---|
| pytest | `uv run --project api pytest api/ -q` | 4022 passed, 6 skipped, 6 deselected, 0 failed, rc 0 (19m41s) | 3905/6/5, 0 failed (+117 new Phase 01 tests, +1 deselected integration pin) | PASS | 15:05:40-15:25:26 |
| vitest | `pnpm --filter web test` | 71 files, 702 passed, rc 0 | 67 files, 642 passed (+4 files, +60 tests) | PASS | 15:25:26 |
| tsc | `pnpm --filter web exec tsc --noEmit --incremental false` | rc 0 | rc 0 | PASS | 15:26:36 |
| islands | `(cd web && pnpm build:islands)` | built, rc 0 | rc 0 | PASS | 15:06:12 |
| next build | `pnpm --filter web build` | compiled, rc 0; `/pair-trading` static 4.83 kB | rc 0 | PASS | 15:06:30-15:07:38 |
| E2E | `(cd web && pnpm test:e2e pair-trading-screen pairs screener narrative contrast)` | 46 passed, 3 failed: `narrative.spec.ts:267`, `narrative.spec.ts:376`, `screener.spec.ts:59` | same 3 baseline failures | PASS (no failure beyond baseline) | 15:26:50-15:31:15 |
| forbidden paths | `git diff --stat bfac9ee7 9d424f0a -- api/analytics/attention api/data/attention api/routers/pairs.py web/app/pairs web/components/pairs .github .gitignore` | empty | empty | PASS | 15:05:34 |
| guards / protected files | `git diff --stat bfac9ee7 9d424f0a` on `test_no_verdict_symbols.py`, `test_no_narrative_verdict_fields.py`, `test_screener_no_verdict_contract.py`, `seed_e2e_cache.py`, `seed_e2e_equities.py`, `discovery.json`, `attention_narratives.json`, `pyproject.toml`, `web/package.json`, `pairs.spec.ts` | empty | unchanged | PASS | 15:05 |
| registry scope | `git diff --name-only bfac9ee7 9d424f0a` | 65 paths, every one inside the registry's Phase 01 rows (probe fixtures under `fixtures/identity/**`) | Phase 01 rows only | PASS | 15:05:34 |

- `web/e2e/.pair-trading-manifest.json` untracked and unstaged after the E2E run; no tracked file changed by any gate.
- Verdict: **PASS**. Still open (not EVL scope): G6 owner registry review, G7 real-store check, the concurrent code review.

### EVL DELTA (review fixes + G6) (independent tester P01EVL2, 17-11-26)

Code under test: `2f51f623` (fixes) + `c3792419` (G6), HEAD `ca4d411a`. `UV_FROZEN=1`, times UTC.

- Scope: `git diff --name-only 5a4e404c c3792419` = 19 paths, all under `api/**/pair_trading/**`, `api/scripts/pair_trading_*`, `web/**/pair-trading/**` (Phase 01 rows); full `pytest api/` not required.
- Findings: M1, M2, m1-m9 all FIXED. Tests: M1 `CoinTable.test.tsx` (hidden/unknown narr ignored with note); m1 `test_covered_counts_shown_cells_the_same_way_everywhere`; m2 `test_collect_approval_without_display_reads_source_not_approved`; m3 `test_identity_withholds_unverified_market_name_and_unit_factor`; m4/m5 `test_identity_probe.py` (flag asserts, `test_a_rerun_never_overwrites_an_earlier_proposal`); m6 `test_section_without_a_snapshot_reads_missing_count_and_parity_false`; m9 `test_source_text_exemption_follows_the_schema_of_the_real_response` + planted (schema, field) test. M2 is a change to the guard fixture itself (module scope, `cache/pair_trading/**`); no test asserts the narrower window (observation, not a defect). m8 integration test is opt-in, not run.
- identity.json: `status: reviewed`; 122 verified / 308 unverified / 0 legacy; `references`, coin set, `alt_ids` and lineage identical to `5a4e404c`; 10 flagged rows, each multiplier ≠ 1 and unverified, no unflagged multiplier ≠ 1; the 430 (coin, source_id, market, status) tuples equal `identity_probe/2026-11-17/proposal.json` exactly (0 extra, 0 missing).

| Gate | Result | Baseline | Verdict |
|---|---|---|---|
| `uv run --project api pytest api/tests/pair_trading -q` | 123 passed, 1 deselected | green | PASS |
| `pnpm --filter web test` | 71 files, 704 passed | green | PASS |
| `pnpm --filter web exec tsc --noEmit --incremental false` | exit 0 | clean | PASS |
| `cd web && pnpm build:islands` | exit 0 | ok | PASS |
| `pnpm --filter web build` | exit 0 | ok | PASS |
| `cd web && pnpm test:e2e pair-trading-screen pairs narrative contrast screener` | 46 passed, 3 failed: narrative.spec.ts:267, narrative.spec.ts:376, screener.spec.ts:59 | same 3 | PASS (no failure beyond baseline) |

- Run 15:49:36-16:00:41Z (all six, exit codes as above); pytest, vitest and E2E re-run 16:00:47-16:08:03Z only to capture counts (first run's logs were not kept), same exit codes.
- `web/e2e/.pair-trading-manifest.json` untracked and unstaged afterwards; no tracked file changed by any gate.
- Verdict: **PASS**. Still open: G7 real-store check.

---

## Validate Contract

Status: PASS
Date: 17-11-26
date: 2026-11-17
generated-by: inner-pvl: phase-01

**TL;DR:** The plan is executable as written after seven small fixes (applied above). No FAIL, no open CONCERN. Two checks run after the code exists and do not block EXECUTE: the owner-PC live identity probe (Step G5) and the owner's registry review (Step G6). Until G6 the phase stops at 🧪 TESTING.

**Gate: PASS** — 0 FAILs; 9 CONCERNs found, all resolved: 7 by plan fixes (P1-P7), 2 by execute-agent instructions (E9, E12) with a backlog note. Reasons: every edit target exists and matches the REF (verified in source 17-11-26); the three shared-file edits are additive and inside the Phase 01 registry rows; the source gate fails closed and the probe approvals are now recorded; parity, identity, envelope and no-verdict behaviour each has an automated gate; the live identity leg is a Hybrid gate after EXECUTE, by design (SPEC AC-3).

### V1 pre-check (17-11-26)

- Tier-0 restatement: validating `phase-01-identity_PLAN_16-11-26.md` (Phase 01 - Identity, Universe and Honesty Contract) of the pair-trading program, inner loop step 4, against the worktree `C:/Users/jamir/Documents/my_site-pair-trading` (branch `claude/pair-trading-p01-identity`, HEAD `149a6c91` on `ba5a3f5d`).
- `V1 RE-VALIDATE TRIGGERED: Inner Loop Refresh Note dated 17-11-26 is newer than existing contract` (the prior section was a placeholder, so no `supersedes:`).
- `validate-plan-artifact.mjs` on this plan: 0 failures, 0 warnings. `validate-phase-stub.mjs` on this plan: 0/0. `validate-umbrella-artifact.mjs` on the umbrella: 0/0. (`validate-findings-output.mjs` is for a standalone findings artifact; not run on the plan, whose prose contains the words FAIL/BLOCKED by design.)
- Paths: every EXISTING path in the Overview and Touchpoints resolves; every new path is in the registry's Phase 01 rows. No Phase Ordering dependency is BLOCKED (Phase 01 depends only on Phase 0). Umbrella has `## Stable Program Goal`, so BRANCH B: no Autonomous Goal Block in this phase plan.
- Worktree state: only this plan is modified; an untracked root `package.json` (an `npm init` stub, not from this phase) exists. `pnpm --filter web ...` still resolves to `web/` with it present (checked). It is not this phase's file: never stage it (E11).

### Inner Loop Refresh Note items (all five checked)

| # | Item | Result |
|---|---|---|
| 1 | Test baseline (0.6) not recorded | Being recorded by Main on the base commit. EXECUTE stop condition S1 below until it is on record; gates read "no failure beyond baseline". |
| 2 | First nested `include_router` | Proven: FastAPI 0.141.1 (the api env) with `APIRouter(prefix="/api/pair-trading")` + `router.include_router(<no-prefix router>)` + `app.include_router(...)` yields exactly `/api/pair-trading/identity`, `/section`, `/universe` in `app.openapi()` (probe run 17-11-26, no file written). D5's path-set assertion pins it. |
| 3 | D-4 depends on the real `discovery.json` and `attention_narratives.json` | Confirmed safe: both are fixed paths, read-only here; `check()` re-runs `eligibility` and fails loudly. Also confirmed: the E2E cache has a Hyperliquid exchange-market snapshot from `seed_e2e_cache.py` (fixed dates, so `stale`) and no Binance list, so tradeability reads `unknown`, never `not_tradeable`; a fixture coin with `volume_24h == 0` is OUT, so fixture rows need `volume_24h > 0` (E7). |
| 4 | `attention/universe.json` in the shared E2E cache vs `screener.spec.ts` | `screener.spec.ts` unaffected: `symbol_index._universe_ranks` is called only inside `build_coins`, which first needs a live CoinGecko list (no network in E2E) and screener.spec never searches symbols; the screener board does not read the snapshot. One real side effect elsewhere: `basket.load_reference` reads the snapshot, so in the seeded stack the narrative "as shipped" scenario now reads "No attention data yet." instead of "...Ranking is off: the reference is missing." `narrative.spec.ts` asserts only `attention-nodata` and the group count, so it still passes; narrative and contrast specs are added to the E2E gate (P4). |
| 5 | Before G6 every price cell reads `source-not-approved` | Correct and expected; with P1 the four probe rows are approved but they are identity rows, not price sources, so the price-source line still reads "no market data source" until Phase 02 approvals. Owner told in the phase report. |

### Parallel strategy

Choice: sequential. Signals 4/7 (S2 schema/API, S4 phase program, S6 public API + external-source trust boundary, S7 ~55 files); dominant: S6. Agent count: 1 EXECUTE agent (opus), then 1 independent EVL tester. Team tooling unavailable; steps are a strict chain over shared contract files (`common.py`, `identity.py`, layout), so parallel writers would collide. Cost guard not triggered.

### Layer 1 dimension findings

Dimension findings:
- Infra fit: PASS — no port, worker, deploy or dependency change; `SCREENER_CACHE_ROOT` redirects every `pair_trading` and attention store (R-5, re-checked); webServer chain gains one command in the non-D18 branch; `next build` (deploy path) now gated (P3).
- Test coverage: PASS (after P2, P3, P4) — every AC has an automated gate; isolation now covers all Phase 01 test modules with the rule-10 count check; no Parquet/DuckDB store is created in this phase (status, identity, proposal and snapshot files are JSON), so all-tests rule 5 is met by JSON write-then-read tests through the real writers (B2 status files, G4 seeder, G5 proposal file).
- Breaking changes: PASS — additive only: one import + one include in `api/main.py` after line 123, one `ROUTES` row in `AppNav.tsx` (`/pairs` active rule unaffected: `/pairs/` is not a prefix of `/pair-trading`), one chained seeder + three env names in `playwright.config.ts`. No existing route, model, env name or guard test changes. Shared E2E cache gains a universe snapshot (Refresh item 4).
- Security surface: PASS (after P1) — fail-closed `permits()` before any client; probe hosts are the four owner-approved read-only metadata hosts; no key, no secret, no write to `identity.json` by the probe; `/identity?symbol=` validated by the `_TICKER`-style pattern (no path built from input); `PAIR_TRADING_*_PATH` overrides are operator-set env only and refused by the seeder when they point at the real files.

| Finding | Severity | Resolution |
|---|---|---|
| B1 left every row `pending`, so G5's probe (refuses unapproved hosts) could never run, although the owner approved the probe hosts on 17-11-26 | CONCERN | P1 (B1 records the four scoped approvals; probe rows are separate ids from bar rows) |
| D6 put the `isolated_cache` autouse only on Step D tests; rule 10 also needs the watchlist redirect and the real-file snapshot | CONCERN | P2 (package conftest autouse for A-G + network block + real-file sha256 check) |
| First `useSearchParams` in the repo; Next 15 `next build` (the deploy path, `deploy/build-web.ps1`) fails without a Suspense boundary; no gate ran `next build` | CONCERN | P3 (Suspense in F3; `pnpm --filter web build` gate in F6 and Exit Gate) |
| Exit Gate E2E omitted `screener.spec.ts` (envelope) and `contrast.spec.ts` (visits `/narrative`, whose seeded output now changes) | CONCERN | P4 |
| Forbidden-word lists are substring lists (`resilien`): ordinary UI words contain them (`generating`/`operating` ⊃ `rating`, `Frank` ⊃ `rank`, "pick a leg" ⊃ `pick`) | CONCERN | E9 (copy and fixture names chosen to avoid them; planted labels avoid the token guard's `TOKENS`) |
| Real coin and narrative names reach payloads and are not `source_text` (REF 13 closed list); only fixture names are gated | CONCERN | P5 (G7 Hybrid check on the real store) |
| `web/e2e/.pair-trading-manifest.json` (REF 14) is not gitignored and `.gitignore` is forbidden | CONCERN | E12 (never stage it) + backlog note B-a |
| Entry Gate and loop step 5 did not reflect the owner's 17-11-26 approvals and pre-authorization | CONCERN | P6 |
| Exit Gate lacked the plan validators named by the inner loop | CONCERN | P7 |
| Same-day `today`: list uses `eligibility(..., today=UTC today)`, parity reference `eligible_discovery_symbols()` uses `today=None` (= UTC date) | ✅ PASS | — (identical date; D5 proves equality with `build_discovery(...).eligible_size`) |
| Planned names vs the three existing guards; `market_cap_rank` vs `TOKENS` | ✅ PASS | — (R-8 re-checked: no collision) |
| `attention_universe.json` `reference` override is empty today (snapshot path in use); D1 already states the override case | ✅ PASS | — |

### Layer 2 per-section feasibility

| Section | Status | Mechanical feasibility | Gaps / conflicts | Highest-risk edit + mitigation |
|---|---|---|---|---|
| A Shared models | PASS | New files; REF 4 and 11.4 are complete pydantic specs | none | `Sourced[T]` generic + validators: test each invariant pass/fail (A3) before B-D use it |
| B Source registry | PASS (after P1) | New files; schema in REF 6 | probe approvals (P1) | `permits()` must be called before any client exists: injected client factory asserted not called (B2) |
| C Identity registry | PASS | REF 5 interface complete; snapshot ids present on rows (R-3) | none; worktree snapshot (73 eligible, 2026-11-16) may differ from the PC: unknown id is `no-market-data-source`, not an error (C4) | C2 content: no market rows before G5/G6 (D-2) |
| D Universe + API | PASS (after P2) | `eligibility`, `load_universe_rows`, `memberships`, `min_narrative_coins`, `build_discovery(window, *, today)` signatures match (read 17-11-26); nested router proven | none | `api/main.py` include: one import + one line after `pairs.router`; path-set assertion in D5 |
| E No-verdict gate | PASS | REF 13 lists complete | substring semantics (E9) | planted-label test must build throwaway models, never edit the three guards (`git diff --quiet` on them) |
| F Web | PASS (after P3) | `getJson` pattern exists in `web/lib/api/pairs.ts`; vitest default include picks `__tests__` | Suspense / `next build` (P3) | layout + `useSearchParams`: Suspense, then `pnpm --filter web build` |
| G Seeder, E2E, probe | PASS (after P1, P4) | `_guard` pattern exists; chain point `playwright.config.ts` line 109-111 (non-D18 branch) | manifest not ignored (E12); fixture volumes (E7) | webServer chain: append `uv run --project api python api/scripts/seed_e2e_pair_trading.py && ` before uvicorn, after equities; `check()` exit non-zero fails startup loudly |

Net gate derivation: Layer 1 dimensions 4 PASS; Layer 2 sections 7 PASS; open CONCERNs 0 (9 resolved). **Totals: 0 FAILs / 0 open CONCERNs / 11 PASSes → Net Gate: PASS.** Vacuous-green check: every developed behaviour has a Fully-Automated or Hybrid gate; no behaviour rests on Known-Gap alone.

### Plan updates applied

- [x] P1 B1: the four "01 probe" source rows carry the owner's 17-11-26 approval, scope `collect`/`retain` only, `display: false`, `retain_raw: false`; identity-probe ids separate from bar ids.
- [x] P2 D6: one autouse fixture in `api/tests/pair_trading/conftest.py` for every Phase 01 test module (isolated_cache, watchlist redirect, `PAIR_TRADING_*_PATH` to tmp copies, network blocked) + rule-10 `--setup-show` count + real-file sha256 before/after.
- [x] P3 F3/F6/Exit Gate: `<Suspense>` around every `usePairSelection` consumer; `pnpm --filter web build` gate against a base-commit run.
- [x] P4 Exit Gate E2E: `pair-trading-screen pairs screener narrative contrast`.
- [x] P5 G7: Hybrid read-only check on the real store: parity figure + `no_verdict.py` payload-value check over real `/universe` and `/section`.
- [x] P6 Entry Gate, loop step 5, Resume handoff: owner approvals and pre-authorization of 17-11-26 recorded; contract status updated.
- [x] P7 Exit Gate: plan and umbrella validators added.

### Execute-agent instructions

Stop conditions (stop, report, do not work around):
- S1. No test baseline for base commit `149a6c91` (pytest, vitest, tsc, build:islands, and the five E2E specs) on record in this plan or the phase report: do not start Step A. Specs or commands missing from Main's baseline (for example `pnpm --filter web build`, `screener`, `narrative`, `contrast`) are run once on the base commit before the step that first needs them, and recorded.
- S2. A needed edit outside the Phase 01 registry rows, or any edit under `api/analytics/attention/**`, `api/data/attention/**`, `api/data/discovery.json`, `api/data/attention_narratives.json`, `api/scripts/seed_e2e_cache.py`, `seed_e2e_equities.py`, the three guard tests, `/pairs` files, `.github/**`, `.gitignore`, `api/pyproject.toml`, `web/package.json`.
- S3. Parity cannot hold without a second eligibility rule or a change to attention code.
- S4. The seeder's `check()` cannot make every designed state eligible under the real `discovery.json` and `attention_narratives.json`.
- S5. Any gate still red after 2 fix cycles, or the same first error line twice in a row (operating-instructions bounded retry).
- S6. A provider call from any test, the seeder or a request handler; any write to the real cache, `watchlist.json`, `identity.json` or `sources.json` during tests (sha256 check).
- S7. Step G5 live run and G6 review are owner-PC steps: write the probe and its tests, then stop at 🔨 CODE DONE / 🧪 TESTING; never run the probe from a sandbox; never edit `identity.json` from probe output.

Order and files (exact; names from the REF; do not rename):

| # | Instruction | Trigger |
|---|---|---|
| E1 | Step A: `api/models/pair_trading/{__init__,common,events}.py`; tests `api/tests/pair_trading/{__init__,conftest}.py`, `test_common_envelope.py`, `test_events_model.py`. Write the P2 conftest first, so every later test runs isolated. Gate A4. | Step A entry |
| E2 | Step B: `api/data/pair_trading/{__init__,sources}.py`, `sources.json` (P1), `test_sources_gate.py`. Ids: one row per REF 6 table row and venue product, kebab-case like the REF example `binance-usdm`; identity-probe rows get their own ids (for example `<venue>-instruments`). Status files written with the existing atomic JSON helper, read back in the test. | Step B entry |
| E3 | Step C: `identity.py`, `identity.json` (D-2: snapshot ids of the worktree cache's eligible coins, `markets: []`, rename `lineage` rows with `ratio: null`), `fixtures/identity/**`, `test_identity.py`. | Step C entry |
| E4 | Step D: `api/data/pair_trading/universe.py`, `api/analytics/pair_trading/{__init__,universe}.py`, `api/models/pair_trading/universe.py`, `api/routers/pair_trading/{__init__,universe}.py`, then `api/main.py` (one import, one `app.include_router(pair_trading.router)` directly after line 123 `pairs.router`). For the `enforce` test reuse the settings-redirect pattern of `api/tests/analytics/attention/test_universe_classes.py::_settings`; for narratives-unavailable patch `narratives.NARRATIVES_PATH` (read at call time). Gate D6 + D7. | Step D entry |
| E5 | Step E: `no_verdict.py`, `test_no_verdict_contract.py`; then run them with the three guards and `git diff --quiet` on the guards. | Step E entry |
| E6 | Step F: `web/lib/types/pair-trading/{common,universe}.ts`, `web/lib/api/pair-trading/{client,universe}.ts`, `web/lib/pair-trading/{selection,views,format-value-state}.ts`, `web/app/pair-trading/{layout,page}.tsx`, `web/components/pair-trading/{SectionNav,SelectionBar,ValueCell}.tsx`, `status/SectionStatus.tsx`, `coin/CoinDetail.tsx`, `coins/**`, tests under `web/lib/pair-trading/__tests__/` and `web/components/pair-trading/__tests__/`; then `AppNav.tsx` one row `{ href: "/pair-trading", label: "Pair Trading" }` (after the `/pairs` row). Gate F6 incl. `pnpm --filter web build`. | Step F entry |
| E7 | Step G1-G4: `api/scripts/seed_e2e_pair_trading.py`, `api/scripts/pair_trading_seed/{__init__,universe}.py`, `test_seed_universe.py`. Snapshot written with `universe_store.write_snapshot` under the guarded `SCREENER_CACHE_ROOT`; fixture rows have `id`, `rank`, `volume_24h > 0`; symbols do not collide with the screener watchlist or pairs fixture symbols. Facts to `web/e2e/.pair-trading-manifest.json`. Then `playwright.config.ts`: append the seeder to the non-D18 chain before uvicorn and add `PAIR_TRADING_IDENTITY_PATH`, `PAIR_TRADING_SOURCES_PATH` (both under `E2E_CACHE_ROOT`), `PAIR_TRADING_COLLECTOR: "0"` to `apiEnv`. Then `web/e2e/pair-trading-screen.spec.ts`. | Step G entry |
| E8 | Step G5: `api/scripts/pair_trading_identity_probe.py`, `test_identity_probe.py` (httpx MockTransport with recorded shapes; refusal test for a `pending` host; 429 stop test; `-m integration` pin deselected by default). Output only under `cache/pair_trading/identity_probe/`. | Step G5 |
| E9 | Wording: forbidden-word matching is case-insensitive substring. UI copy, `reason` strings, fixture coin names, narrative fixture choices and seeded labels must not contain any REF 13 word as a substring (avoid "pick", "rank", "rating" incl. "generating"/"operating", "signal", "score", "leader", "pressure"); the column header is "market-value position", the legs are "Long leg"/"Short leg" with "Choose". Planted labels in E2 must not contain any `TOKENS` string of `test_no_verdict_symbols.py` (for example never plant `leg_context` or `confidence-badge`). | Steps E, F, G |
| E10 | Each step: run only its own gate; full suites once at the Exit Gate (RT3 test budget 2). `UV_FROZEN=1` on every `uv run`; `tsc --incremental false`. | every step |
| E11 | Commit only explicit paths from the registry rows (`git add <paths>`); never `git add -A`; never stage the root `package.json` or the generated manifest. No push to main, no merge. | each commit |
| E12 | After every E2E run, confirm `web/e2e/.pair-trading-manifest.json` is untracked and unstaged; record the backlog note B-a in the phase report. | Step G and Exit Gate |
| E13 | Record in the phase report: the source ids chosen, the base-commit baselines, the `--setup-show` count, the sha256 snapshots, and the openapi path set. | UPDATE PROCESS |

### Test gates

Baseline: base commit `149a6c91` (on `ba5a3f5d`), run by Main from 2026-11-17T02:38:35Z (Step 0.6). Every suite-wide gate reads **no failure beyond baseline** (D-32). **EXECUTE precondition (S1): the line below must be filled before Step A starts.**

**Baseline figures (recorded by Main on base `149a6c91`, Windows owner PC, UV_FROZEN=1):** pytest `api/` = 3905 passed, 6 skipped, 5 deselected, 0 failed (2026-11-17T02:38Z, 21m58s) | vitest = 67 files, 642 passed | tsc `--noEmit --incremental false` = rc 0 | build:islands = built, rc 0 | `pnpm --filter web build` = rc 0 (2026-11-17T03:02Z) | e2e `pairs screener narrative contrast` = 38 passed, 3 failed (baseline failures: `narrative.spec.ts:267` "every state at 375px: no horizontal scroll, screenshots"; `narrative.spec.ts:376` "coin and category charts at 375px (routed data)"; `screener.spec.ts:59` "the board renders one panel per watchlist symbol, from a real request"). A gate passes only with no failure beyond these.

| criterion id | behavior | strategy | proving test | gap-resolution |
|---|---|---|---|---|
| P01-1 (AC-1) | nav row opens `/pair-trading`; `/pairs` unchanged | Fully-Automated | `pair-trading-screen.spec.ts` nav scenario + `pairs.spec.ts` unmodified and green | B |
| P01-2 (AC-2) | list equals narrative eligible list, count + date, no-market coin present | Fully-Automated | `test_universe_parity.py` (incl. `build_discovery(...).eligible_size` and `enforce` exit-band case) + E2E count/date | B |
| P01-2 live | real-store parity on the PC | Hybrid | G7: `/universe` `parity.match == true`, count and date recorded | B |
| P01-3 (AC-3) | identity-gated attach; unverified shows no figure; rename one row; thousand-unit per coin | Fully-Automated | `test_identity.py` three-case fixture + E2E cells | B |
| P01-3 live | real venue identity | Hybrid | G5 probe report on the owner PC + G6 owner review, `identity.json` `status: reviewed` | C (post-code hybrid gate, this phase) |
| P01-4 | narrative filter + Unassigned group | Fully-Automated | vitest render branches + E2E filter count | B |
| P01-5 (opens AC-20) | envelope invariants; named missing states; no zero stand-in; "unavailable since" kept | Fully-Automated | `test_common_envelope.py`, `test_sources_gate.py`, `test_universe_router.py` | B |
| P01-6 (opens AC-19) | no verdict in schemas, enums, payloads, rendered copy; `market_cap_rank` sole exception; planted labels go red | Fully-Automated | `test_no_verdict_contract.py` + vitest/E2E rendered-copy + 3 guards unmodified | B |
| P01-6 live | real coin and narrative names in payloads | Hybrid | G7 payload-value check on the real store | B |
| P01-7 (C-12) | no request without approval | Fully-Automated | `test_sources_gate.py` (factory not called) + probe refusal test | B |
| P01-8 | nothing unbuilt shown; only three API paths | Fully-Automated | D5 openapi path-set assertion + E2E absence assertions | B |
| P01-9 | narrative page output unchanged | Fully-Automated | `git diff --stat` empty on attention paths + `narrative.spec.ts`, `contrast.spec.ts`, discovery pytest no failure beyond baseline | B |
| regression | deploy build | Fully-Automated | `pnpm --filter web build` vs base | B |
| isolation | tests never touch real files or network | Fully-Automated | `--setup-show` count == collected; sha256 before/after; network blocked in conftest | B |

Failing stubs (TDD skeletons for the Fully-Automated rows; EXECUTE replaces each with the real test):
- `test("should open /pair-trading from the nav and leave /pairs unchanged", () => { throw new Error("NOT IMPLEMENTED — TDD stub: AC-1 nav") })`
- `def test_universe_equals_narrative_eligible_list_coin_for_coin(): raise NotImplementedError("TDD stub: AC-2 parity")`
- `def test_same_ticker_market_is_identity_unverified_with_no_figure(): raise NotImplementedError("TDD stub: AC-3 identity")`
- `test("should filter by narrative and list Unassigned coins", () => { throw new Error("NOT IMPLEMENTED — TDD stub: P01-4") })`
- `def test_ok_state_without_value_is_rejected(): raise NotImplementedError("TDD stub: AC-20 envelope")`
- `def test_planted_verdict_field_turns_gate_red(): raise NotImplementedError("TDD stub: AC-19 gate")`
- `def test_pending_source_builds_no_client(): raise NotImplementedError("TDD stub: C-12 gate")`
- `def test_only_three_pair_trading_paths_exist(): raise NotImplementedError("TDD stub: P01-8 paths")`
- `def test_isolated_cache_setup_count_equals_collected(): raise NotImplementedError("TDD stub: isolation")`

Exact commands (from the repo root unless `cd web`; RT3 plus Playwright):

```bash
UV_FROZEN=1 uv run --project api pytest api/tests/pair_trading -q            # all passed
UV_FROZEN=1 uv run --project api pytest api/tests/pair_trading -q --setup-show  # isolated_cache SETUP count == collected
UV_FROZEN=1 uv run --project api pytest api/tests/analytics/test_no_verdict_symbols.py api/tests/routers/test_screener_no_verdict_contract.py api/tests/analytics/test_no_narrative_verdict_fields.py -q
UV_FROZEN=1 uv run --project api pytest api/ -q                                # no failure beyond baseline
pnpm --filter web test                                                          # no failure beyond baseline
pnpm --filter web exec tsc --noEmit --incremental false                         # exit 0
cd web && pnpm build:islands                                                    # exit 0
pnpm --filter web build                                                         # exit 0 or no failure beyond base
cd web && SCREENER_REFRESH_WORKER=0 pnpm test:e2e -- pair-trading-screen pairs screener narrative contrast   # pair-trading-screen green; others no failure beyond baseline
node .claude/skills/vc-generate-plan/scripts/validate-plan-artifact.mjs process/features/pair-trading/active/pair-trading_16-11-26/phase-01-identity_PLAN_16-11-26.md   # 0 failures
node .claude/skills/vc-generate-phase-program/scripts/validate-umbrella-artifact.mjs process/features/pair-trading/active/pair-trading_16-11-26/pair-trading-umbrella_PLAN_16-11-26.md   # 0 failures
git diff --quiet <base> -- api/tests/analytics/test_no_verdict_symbols.py api/tests/routers/test_screener_no_verdict_contract.py api/tests/analytics/test_no_narrative_verdict_fields.py web/e2e/pairs.spec.ts web/e2e/screener.spec.ts web/e2e/narrative.spec.ts
git diff --stat <base>..HEAD -- api/routers/pairs.py web/app/pairs web/components/pairs api/analytics/attention api/data/attention .github .gitignore   # empty
```

Legacy line form:
- api models/data/analytics/router: Fully-automated: `UV_FROZEN=1 uv run --project api pytest api/tests/pair_trading -q` then `pytest api/ -q` (no failure beyond baseline)
- web: Fully-automated: `pnpm --filter web test`; `pnpm --filter web exec tsc --noEmit --incremental false`; `cd web && pnpm build:islands`; `pnpm --filter web build`
- E2E: Fully-automated: `cd web && SCREENER_REFRESH_WORKER=0 pnpm test:e2e -- pair-trading-screen pairs screener narrative contrast`
- identity live leg: hybrid: owner-PC `uv run --project api python api/scripts/pair_trading_identity_probe.py` + G6 review; precondition: P1 approvals in `sources.json`, owner present
- real-store parity and wording: hybrid: G7 read-only check on the PC; precondition: real cache with a snapshot
- owner manual test: agent-probe/owner: the plan's Verification Evidence manual steps over Tailscale

What this coverage does NOT prove:
- `test_universe_parity.py` / E2E: parity on the owner's real cache and onboarding mode (G7 does); a future `enforce` switch with a real ledger beyond the seeded case.
- `test_identity.py` / E2E: that any real venue market is the same asset (G5/G6 do, within what venue fields expose; contract-level identity beyond the probe stays unproven, umbrella B-6).
- `test_no_verdict_contract.py` / rendered-copy checks: wording of real coin names not seen at G7 time; copy added by later phases (each extends the lists).
- `test_sources_gate.py`: that later adapters call `permits()` (each phase's own gate test).
- E2E: behaviour on the deployed `next start` build over Tailscale (owner manual test); D18 E2E branch (not chained).
- `pnpm --filter web build`: runtime behaviour of the built app.

### High-risk pack

Class: public API (3 new GET routes), external-source trust boundary (source gate, owner-PC probe), shared entry files (`api/main.py`, `AppNav.tsx`, `playwright.config.ts`), shared E2E cache content. Evidence for the phase report (`vc-risk-evidence-pack`): (1) diff of the three shared files, each additive; (2) openapi path set under `/api/pair-trading/` = exactly three; (3) `test_sources_gate.py` and probe refusal/429 test outputs; (4) `--setup-show` count + sha256 before/after of the real cache, `watchlist.json`, `identity.json`, `sources.json`; (5) forbidden-path `git diff --stat` empty and guard `git diff --quiet` exit 0; (6) every gate's command, exit code and counts vs baseline; (7) G5 probe report path and G6 owner approval with commit SHA; (8) rollback: all new files plus three additive lines, reverted by reverting the phase commits; no data migration, no deploy step.

### Backlog artifacts (created at UPDATE PROCESS, in `process/features/pair-trading/backlog/`)

| Artifact | What it tracks |
|---|---|
| B-a `pair-trading-manifest-gitignore_NOTE_17-11-26.md` | `.gitignore` line for `web/e2e/.pair-trading-manifest.json` (forbidden for phases; Master Planner) |
| B-b `narrative-e2e-ranking-off-state_NOTE_17-11-26.md` | the seeded stack now has a universe snapshot, so the live "ranking is off" basket state is reachable only by route mock (narrative.spec already mocks it) |
| B-c `next-build-in-ci_NOTE_17-11-26.md` | CI runs no `next build`; the deploy path is gated only by agents |
| B-d `eurc-narrative-eligibility_NOTE_17-11-26.md` | EURC (euro stablecoin) passes narrative eligibility; narrative section owner decides; Pair Trading keeps mirroring |
| B-e `perp-market-identity-rule_NOTE_17-11-26.md` | perp-market identity rule needed before Phase 02/04 perp data (all perps unverified; owner deferral 17-11-26) |

### Known gaps (named residuals, not PVL blockers)

- G5 live probe and G6 owner registry review are Hybrid gates after EXECUTE; the phase stops at 🧪 TESTING until both are recorded, and is never VERIFIED on fixtures alone.
- Contract-level venue identity beyond what instrument lists and the mapping expose (umbrella B-6).
- The PC's eligible count may differ from the worktree's 73 (snapshot 2026-11-16); G7 records the real figure; coins added since get `no-market-data-source` until reviewed.
- CI runs no Playwright and no `next build` (B-c).

Gate: PASS (no FAILs, plan updated: P1-P7 applied; E1-E13 and S1-S7 bind EXECUTE)
Accepted by: session (inner PVL, 17-11-26) — no CONDITIONAL concern left to accept. Owner approvals recorded 17-11-26 by Main: probe hosts for read-only metadata (CoinGecko coin detail + exchange tickers, Binance spot + USD-M `exchangeInfo`, Bybit instruments-info, Hyperliquid `meta`); EXECUTE pre-authorized to start automatically only on Gate: PASS.
