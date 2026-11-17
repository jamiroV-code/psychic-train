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
**Status**: ⏳ PLANNED
**Phase status:** ⏳ PLANNED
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
- [ ] What was tested manually
- [ ] Data verified in the store (show command + result)
- [ ] Errors encountered and fixed
- [ ] User confirmation received

---

## Entry Gate

- Phase 0 complete: all ten plan files exist, the single validator round has no blocking failure, and the owner approved the plan set.
- This plan's `## Validate Contract` is written by vc-validate-agent (PVL). Today it is a placeholder, so EXECUTE is blocked.
- The owner said "ENTER EXECUTE MODE" for Phase 01.
- No owner decision is needed to start. The identity verification rule is the technical default in the contracts REF section 5; the owner's gate is the one-time review of the registry content at Step G6.
- A work branch from an agreed clean base. The checkout on 16-11-26 had 31 unrelated modified files on `claude/w8d3-local-x-config`; this phase must not be built on top of them or touch them.
- A saved test baseline for the base commit (pytest, vitest, tsc, island build, `pairs.spec.ts`), so gates read "no failure beyond the baseline" (D-32).
- For Step G only (live probe): owner approval recorded for each probe host (CoinGecko coin detail and tickers, Binance spot and USD-M `exchangeInfo`, Bybit instruments-info, Hyperliquid `meta`). Steps A-F need no provider call and do not wait for this.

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

- [ ] 0.1 Re-read the EXISTING symbols in the Overview table and report any drift.
- [ ] 0.2 Run `eligibility(load_config(), load_universe_rows()[0])` read-only and record the count and snapshot date (was 74 on 11-11-26).
- [ ] 0.3 Confirm whether `SCREENER_CACHE_ROOT` alone redirects `attention/universe.json` and the venue lists for the E2E run, and which config files (`discovery.json`, `attention_narratives.json`) the seeded stack reads. Decide how the universe fixture is seeded without editing `seed_e2e_cache.py`.
- [ ] 0.4 Confirm how `api/main.py` and the existing routers register sub-routers, so the section router's explicit includes follow the same pattern.
- [ ] 0.5 Check the three existing guard tests against the planned file, symbol and copy names (no token from `TOKENS`), and confirm `market_cap_rank` is not caught by any of them.
- [ ] 0.6 Record the test baseline. Present findings to the owner. PAUSE.

### Step A - Shared models (the honesty contract)

- [ ] A1. `api/models/pair_trading/common.py`: `ValueState`, `Provenance`, `Sourced[T]`, `SourceStatus`, `Coverage`, `BarInterval` exactly as REF section 4, with the five invariants as model validators.
- [ ] A2. `api/models/pair_trading/events.py`: `EventRecord` as REF 11.4, validators: month or quarter precision requires `end`; a vote requires `end`; `size` requires `size_measure`.
- [ ] A3. Tests `test_common_envelope.py`, `test_events_model.py`: each invariant has a passing and a failing case (for example `state="ok"` with `value=None` is rejected; `identity-unverified` with a value is rejected; a bare `0` cannot stand in for a missing value).
- [ ] A4. Run `uv run --project api pytest api/tests/pair_trading/test_common_envelope.py api/tests/pair_trading/test_events_model.py -q` - green.

### Step B - Source registry and approval gate

- [ ] B1. `api/data/pair_trading/sources.json` with every candidate row of REF section 6, all `pending`, plus the narrative universe snapshot as an internal source; schema as REF section 6. `sources.py`: `load()`, `get(source_id)`, `permits(source_id, action) -> bool`, `status_rows(...)`, `record_status(source_id, ...)` (per-source status files under `cache/pair_trading/_status/` that `/section` reads), path override `PAIR_TRADING_SOURCES_PATH` resolved at call time.
- [ ] B2. Tests `test_sources_gate.py`: a `pending` source refuses and no HTTP client is constructed (the client factory is injected and asserted not called); a malformed file fails loudly with the row named; a duplicate id fails; the override is honoured when set after import; a recorded failure produces "unavailable since" with the last success time kept.
- [ ] B3. Run the touched test file - green.

### Step C - Identity registry

- [ ] C1. `api/data/pair_trading/identity.json` (status `proposed`) and `identity.py` with the interface in REF section 5; path override `PAIR_TRADING_IDENTITY_PATH`. Join on CoinGecko id, accepting `alt_ids`.
- [ ] C2. First real content: rows for the eligible coins from the 15-11-26 research matrix, each with `evidence.method` and `checked_at`; every ticker-only match, every disputed mapping (PUMP on Binance perp, SHIB on Binance perp, ADA on Hyperliquid, old Binance spot LIT) and every thousand-unit factor not read from a venue field is `unverified`. `listing_start.basis` is `unknown` unless a venue field was recorded. Rows are a proposal until the Step G probe and the owner's review; nothing is invented to fill a cell.
- [ ] C3. Fixture `api/tests/pair_trading/fixtures/identity/` with the three AC-3 cases: a same-ticker different-asset market, a renamed ticker with lineage, a thousand-unit market.
- [ ] C4. Tests `test_identity.py`: same-ticker market resolves to `identity-unverified` and yields no market; the renamed coin is one coin with the change in `lineage`; `to_coin_units(1000 x price, market)` returns the per-coin price (hand-computed); a redenomination without `ratio` leaves earlier history `identity-unverified`; an unknown CoinGecko id is `no-market-data-source`, not an error; a bad registry row fails loudly with the coin named.
- [ ] C5. Run the touched test file - green.

### Step D - Universe composition and API

- [ ] D1. `api/data/pair_trading/universe.py`: `load() -> PairUniverse` built only from `discovery.eligibility`, `load_universe_rows`, `universe_store.read_latest` and `narratives.memberships`. No second eligibility rule, no exchange filter. When the narrative list is unavailable the result says so and offers no substitute list.
- [ ] D2. `api/analytics/pair_trading/universe.py`: per coin, the market state per source from `identity.state_for`, the price-source statement (`Sourced[str]`, `no-market-data-source` when no verified market on an approved price source), narrative memberships with primary and an `unassigned` flag, `coverage_by_source`, and `parity` (count from the narrative path vs this list, `match`).
- [ ] D3. `api/models/pair_trading/universe.py`, `api/routers/pair_trading/universe.py`: `GET /section`, `GET /universe`, `GET /identity?symbol=` (404 unknown symbol, 422 malformed). Store reads only.
- [ ] D4. `api/routers/pair_trading/__init__.py`: `router = APIRouter(prefix="/api/pair-trading")` with one explicit `router.include_router(universe.router)`. `api/main.py`: one import and one `include_router` after `pairs.router`. Later phases add their own include line while they hold the file (registry transfer order).
- [ ] D5. Tests `test_universe_parity.py` (seeded snapshot with one coin that has no market anywhere: list equals `eligibility(...).eligible` coin for coin and in order; count and date present; the no-market coin is present and reads `no-market-data-source`; changing the snapshot changes the list), `test_universe_router.py` (shapes, 404/422, an Unassigned coin is listed, narrative-unavailable state, `market_cap_rank` equals the snapshot's position, `/section` returns the date, the count and one status row per source and no view list, and only the three Phase 01 paths exist under `/api/pair-trading/`).
- [ ] D6. All tests in this step use a module-level autouse fixture depending on `isolated_cache`; verify with the `--setup-show` count check from all-tests.md rule 10.
- [ ] D7. Run the touched test files - green.

### Step E - No-verdict gate for the section

- [ ] E1. `api/tests/pair_trading/no_verdict.py` (word lists, the closed list of `source_text` fields, the single documented factual exception `market_cap_rank`, the explicit list of section models and seeded requests) and `test_no_verdict_contract.py` with the checks in REF section 13: schema field names, enum values and payload values. The rendered-copy check lives in the web tests (F5, G3). No test scans source code for words.
- [ ] E2. Planted-label check: the gate goes red for a planted field name, a planted enum value and a planted payload word, stays green for a `source_text` field containing the same word, and goes red if `market_cap_rank` appears on any model other than the universe coin or a second exception is added without a reason.
- [ ] E3. Run it together with the three existing guard tests - all green, existing files unmodified (`git diff --quiet` on them).

### Step F - Web: section shell and coin list

- [ ] F1. `web/lib/types/pair-trading/{common,universe}.ts` mirroring the models; `web/lib/api/pair-trading/client.ts` (the `getJson` pattern of `web/lib/api/pairs.ts`, copied, not imported) and `universe.ts`.
- [ ] F2. `web/lib/pair-trading/selection.ts` (all parameters of REF section 7, `mode` = `usd` | `btc`, pure parse and serialize, `usePairSelection`), `views.ts` (the list of built views; one entry in this phase), `format-value-state.ts` (one plain phrase per `ValueState`, for example "identity unverified", "no market data source", "conversion unavailable").
- [ ] F3. `web/app/pair-trading/layout.tsx`: section title "Pair Trading", universe count and list date, the status panel (`status/SectionStatus.tsx`: one row per source with state and dates from `/section`), selection bar (long leg, short leg). `SectionNav.tsx` renders nothing while `views.ts` has one entry. `AppNav.tsx`: one row.
- [ ] F4. `web/app/pair-trading/page.tsx` + `web/components/pair-trading/coins/**`: table of coins (symbol, name, market-value position, narratives, one cell per source showing the state and the venue's market name when verified, native quote and unit factor, rename marker), narrative filter with an "Unassigned" group, counts "shown / hidden / total", per-source coverage line. `coin/CoinDetail.tsx`: a detail drawer per coin from `/identity` showing evidence, listing-start basis and lineage. Choosing long and short writes the URL and survives reload. The web app computes nothing.
- [ ] F5. Vitest: selection parse/serialize round trip and rejection cases (an unknown `mode` is rejected); each `ValueState` phrase; table render branches (verified, unverified, legacy, none, unassigned, narrative-unavailable, API error keeps the last data with a dated note); a rendered-copy check that the text rendered by these components contains no word from the forbidden list. Mutation-check each distinct render branch once.
- [ ] F6. Run `pnpm --filter web test` for the touched files, then `pnpm --filter web exec tsc --noEmit --incremental false` - green.

### Step G - Seeder, E2E and the owner-PC identity probe

- [ ] G1. `api/scripts/seed_e2e_pair_trading.py` (guard against the real cache root and the real identity and source files, as `seed_e2e_cache._guard` does; one explicit call to the universe seed and its check), `pair_trading_seed/__init__.py`, `pair_trading_seed/universe.py`: writes the universe snapshot and fixture identity and source files through the real writers, calls the real `universe` analytics, and `check()` fails with the missing states unless all are present: verified, unverified (same-ticker), legacy with lineage, thousand-unit, no-market coin, Unassigned coin, one coin each quoted in USD, USDT and USDC (so later phases' conversion fixtures attach to real rows).
- [ ] G2. `web/playwright.config.ts`: chain the seeder after `seed_e2e_equities.py`; add `PAIR_TRADING_IDENTITY_PATH`, `PAIR_TRADING_SOURCES_PATH`, `PAIR_TRADING_COLLECTOR: "0"` to `apiEnv`.
- [ ] G3. `web/e2e/pair-trading-screen.spec.ts`: nav entry opens the section; count and date shown; the no-market coin is listed with its phrase; the unverified cell shows no market name or figure; the renamed coin is one row with the marker; the thousand-unit row shows the unit factor; narrative filter changes the shown count; leg selection persists across reload; the status panel lists each source with a state; no sub-navigation link and no chart, headline, supply or conditions element is present; visible page text contains no word from the forbidden list.
- [ ] G4. `test_seed_universe.py`: the seeder's `check()` is proven to fail when a designed state is removed.
- [ ] G5. `api/scripts/pair_trading_identity_probe.py` (owner-PC, read-only network, refuses any host whose source is not approved, stops at the first 429): fetches the venue instrument lists and the mapping, compares with `identity.json`, and writes a dated proposal and difference report under `cache/pair_trading/identity_probe/`. It never edits `identity.json`. `test_identity_probe.py` covers it with recorded-shape fixtures and an opt-in `-m integration` shape pin.
- [ ] G6. Owner runs the probe on the PC; the differences are reviewed; the owner approves the `identity.json` content, whose `status` becomes `reviewed` in a commit that cites the probe report. Coins still unresolved stay `unverified`.
- [ ] G7. Full gates once (Exit Gate), then `process/features/pair-trading/_GUIDE.md` status line updated.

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

cd web && SCREENER_REFRESH_WORKER=0 pnpm test:e2e -- pair-trading-screen pairs narrative
# Expected: all three spec files pass; pairs.spec.ts and narrative.spec.ts unmodified

git diff --stat <base>..HEAD -- api/routers/pairs.py web/app/pairs web/components/pairs api/analytics/attention api/data/attention .github
# Expected: empty
```

- All checklist items checked, including the owner-PC probe (G5-G6) with its report path recorded.
- The parity figure from the real store recorded in the report (count, snapshot date, `match: true`).
- Regression: `/pairs` and `/narrative` E2E pass unchanged.
- Independent tester re-ran the gates; the owner reviewed the identity registry content and confirmed the coin list on the PC (User Confirmation).
- Phase report written to the report destination above.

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

## Phase Loop Progress

Orchestrator reads this before deciding which subagent to spawn next. The canonical 7-step inner loop
`R → I → P → PVL → E → EVL → UP` SKIPS SPEC (SPEC ran once in the outer program loop).

- [ ] 1. RESEARCH — research-agent: Step 0 done; test context loaded; plan drift checked; findings shown to the owner
- [ ] 2. INNOVATE — innovate-agent: approach confirmed against the contracts REF; Decision Summary written
- [ ] 3. PLAN-SUPPLEMENT — plan-agent: this plan updated with research gaps; Inner Loop Refresh Note if sections changed (or "n/a — research clean")
- [ ] 4. PVL — vc-validate-agent: full V1-V7; validate-contract written per `.claude/skills/vc-validate-findings/references/example-validate-output.md` (Status / Gate / Plan updates applied / Execute-agent instructions / Test gates / High-risk pack / Backlog artifacts / Known gaps / Accepted by); then STOP for the owner
- [ ] 5. EXECUTE — only after the owner's "ENTER EXECUTE MODE" for Phase 01; all checklist items done; per-step test gates green
- [ ] 6. EVL — independent tester: all gates green; regression checked; EVL HANDOFF SUMMARY written
- [ ] 7. UPDATE PROCESS — phase report written, umbrella state updated, commit done; then STOP for the owner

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
- Last completed step: not started (plan drafted 16-11-26)
- Validate-contract status: pending
- Supporting context files loaded: `process/context/all-context.md`, `architecture.md`, `operating-instructions.md`, `north-star.md`, `decisions.md`, `data-sources/all-data-sources.md`, `tests/all-tests.md`; the umbrella plan; `pair-trading-contracts_REF_16-11-26.md`; `phase-blast-radius-registry.md`; the frozen SPEC
- Execute anchor: `process/features/pair-trading/active/pair-trading_16-11-26/phase-01-identity_PLAN_16-11-26.md`
- Supporting phase files: `process/features/pair-trading/active/pair-trading_16-11-26/pair-trading-contracts_REF_16-11-26.md`, `process/features/pair-trading/active/pair-trading_16-11-26/phase-blast-radius-registry.md`, `process/features/pair-trading/active/pair-trading_16-11-26/pair-trading-umbrella_PLAN_16-11-26.md`
- Next step: after Phase 0 exits and the owner approves the plan set, spawn the research agent for RESEARCH (Step 0). Do not run PVL-skipping shortcuts; do not execute without the owner's "ENTER EXECUTE MODE" for Phase 01 (RIPER-5).

---

## Validate Contract

(placeholder — vc-validate-agent writes this section before EXECUTE)
