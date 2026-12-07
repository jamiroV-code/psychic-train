---
name: plan:onchain-quant-workbench
description: "COMPLEX implementation plan for the /onchain Quant Workbench & Chart Redesign (Option A: Split-Engine SVG Comparison + Canvas/SVG Hybrid Panels + Shared Hover Sync)."
date: 07-12-26
metadata:
  node_type: memory
  type: plan
---

# On-Chain Activity — Quant Workbench & Chart Redesign Plan

**Date**: 07-12-26
**Complexity**: COMPLEX (Standard Complex — single sequential execution stream across `api/`, `web/`, Svelte islands, CSS Module, and Playwright E2E)
**Status**: ⏳ PLANNED
**Implementation Approach**: Option A — Quant Workbench Split-Engine (SVG Hero Comparison + Canvas/SVG Hybrid Per-Chain Panels + Shared Hover Coordinator + CSS Subgrid Module)
**Locked SPEC**: `process/features/onchain-activity/active/onchain-quant-workbench_07-12-26/onchain-quant-workbench_SPEC_07-12-26.md`

---

## Overview

Redesign `/onchain` end-to-end into a calm, legible Quant Workbench without altering any existing floor/ramp detection math, pinned dates, 194-day gate, pre-launch isolation, or route contracts. The backend adds deterministic rolling 180-day Z-score comparison values (`rolling_z_values`) and post-launch spike-aware bounds (`y_cap`, `peak_value`, `peak_date`, `spike_dates`); pure TypeScript helpers in `web/lib/` own sparse `1-2-5` log ticks, cohort/solo filtering, spike y-domain clamping, and visible ceiling-spike projection; Svelte islands migrate the comparison chart to LayerChart `<Svg>` with right-rail end labels and hover spotlight while enhancing per-chain panels with `<Canvas>` + `<Svg>` linked crosshairs, `EMA7` + `EMA28` defaults, toggleable raw curves, Log/Linear scaling, and ceiling spike markers (`▲`); a dedicated `OnchainDashboard.module.css` implements the Paper/Dusk workbench with 2-column CSS `subgrid` alignment and shared provenance; and `web/e2e/onchain.spec.ts` is wired into `offline-fixture` and `web/playwright.config.ts`.

### Quick Links
- [Context Envelope](#context-envelope)
- [Phase Completion Rules](#phase-completion-rules)
- [Execution Brief](#execution-brief)
- [Phased Execution Workflow](#phased-execution-workflow)
- [Non-Goals and Constraints](#non-goals-and-constraints)
- [Architecture Decisions (Final)](#architecture-decisions-final)
- [Touchpoints](#touchpoints)
- [Public Contracts](#public-contracts)
- [Blast Radius](#blast-radius)
- [Verification Evidence](#verification-evidence)
- [Test Infra Improvement Notes](#test-infra-improvement-notes)
- [RFCs (Sequential Delivery)](#rfcs-sequential-delivery)
- [Resume and Execution Handoff](#resume-and-execution-handoff)
- [Validate Contract](#validate-contract)

---

## Context Envelope

```yaml
feature: onchain-activity
phase: VALIDATE
session-goal: "Deliver the /onchain Quant Workbench & Chart Redesign satisfying AC-1..AC-15 with zero regressions to floor/ramp math, freshness, contrast, or FORBIDDEN_WORDS."
branch: "claude/onchain-quant-workbench (reconcile/fast-forward main preserving dirty/untracked files, then create from main before EXECUTE; never commit/push directly to main)"
worktree: C:\Users\jamir\documents\my_site
context-group: "process/context/all-context.md, process/context/operating-instructions.md, process/context/tests/all-tests.md, process/context/architecture.md"
blast-radius-packages: "api/models, api/analytics/onchain, api/scripts, api/tests, web/app/onchain, web/components/onchain, web/lib, web/islands, web/e2e"
active-plan: process/features/onchain-activity/active/onchain-quant-workbench_07-12-26/onchain-quant-workbench_PLAN_07-12-26.md
test-runner: "pytest | vitest | tsc | build:islands | playwright"
validate-contract: CONDITIONAL (written 2026-12-07)
```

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
- ✅ VERIFIED - Tested AND confirmed working
- 🚧 BLOCKED - Has issues

After each phase, document:
- [ ] What was tested manually
- [ ] Data verified in DB / Parquet / JSON response (show command + result)
- [ ] Errors encountered and fixed
- [ ] User confirmation received

---

## Execution Brief

### RFC-001: Backend Analytics, Response Contract & Seeded Spike Fixture
- **What happens:** Add `compute_spike_bounds(post, ema28)` to `api/analytics/onchain/growth.py`, add `rolling_z_score(s)` (`STATISTICAL_METHOD = "rolling-180d-z-ema28"`) to `api/analytics/onchain/comparison.py`, extend `GrowthSeries` / `ComparisonSeriesModel` / `Comparison` in `api/models/onchain_activity.py`, wire both into `api/analytics/onchain/response.py`, and add a deterministic single-day synthetic spike on `base` (`2026-01-15`) in `api/scripts/seed_e2e_cache.py`.
- **Integration points:** Connects Python analytics -> Pydantic OpenAPI schemas -> FastAPI `/api/onchain/growth` -> E2E fixture manifest (`manifest["onchain"]["spike"]`).
- **Test:** Run `api/tests/analytics/onchain/test_growth.py`, `api/tests/analytics/onchain/test_comparison.py`, `api/tests/routers/test_onchain_activity_router.py`, and `api/tests/scripts/test_seed_onchain_fixture.py`.
- **Verify:** Confirm `TestRealDataRegression` pinned dates, `test_ac13_no_raw_value_field`, `test_existing_routes_unchanged`, and `test_freshness_coverage_guards.py` all pass without modifying `detect_floor_ramp`.
- **Done when:** All targeted backend tests and architectural guards pass green and `build_growth_response` emits `rolling_z_values`, `statistical_method`, `y_cap`, `peak_value`, `peak_date`, and `spike_dates`.

### RFC-002: Frontend TypeScript Contracts, View-Model & Pure Chart-Math Helpers
- **What happens:** Mirror the additive API fields in `web/lib/types/onchain.ts`, update `web/components/onchain/__tests__/fixtures.ts` in lockstep, extend `web/lib/onchain-view-model.ts` (`ComparisonMode = "index" | "pct" | "z"`, `CohortFilter = "all" | "core" | "late"`, `PanelModel` spike fields, updated `methodNote`), update `web/lib/onchain-overlay-lines.ts`, and extract pure testable chart-math functions into `web/lib/onchain-chart-math.ts` (relative imports only; zero `@/*` aliases because `web/vite.islands.config.mjs` has no `@/` alias).
- **Integration points:** Bridges FastAPI JSON responses to React workbench components and Svelte islands via pure, jsdom-testable TypeScript modules.
- **Test:** Run Vitest on `web/lib/__tests__/onchain-view-model.test.ts` and new `web/lib/__tests__/onchain-chart-math.test.ts`, plus `pnpm --filter web exec tsc --noEmit --incremental false`.
- **Verify:** Assert sparse `1-2-5` / power-of-10 log ticks satisfy `>= 26px` spacing, spike y-domain clamping works in both linear and log modes, visible ceiling-spike detection works independently of raw-layer visibility, and cohort/solo filtering isolates active series.
- **Done when:** Vitest unit tests and `tsc` exit 0 with compile-time `NormalisedOnly` protection preserved.

### RFC-003: Shared Hover Coordinator & Split-Engine Svelte Islands
- **What happens:** Add `createHoverSync` and optional `hoverSync` delegation to `web/islands/panel-sync.svelte.js`, export it via `web/islands/entry.js` (with `createLiveProps` `.update(next)` in-place updates on `mountOnchainOverlay` and `mountOnchainPanel`) and `web/lib/island-loader.ts`, migrate `web/islands/onchain-overlay.svelte` to LayerChart `<Chart xNice={false} yNice={false}><Svg>` (with direct `(gridDates, values, gapBefore)` `GeometryPoint[]`, `<circle>` 1-point dots, `layoutEndLabels`, sparse log ticks, `data-series-key` hover spotlight, linked crosshair, `store.zoomBy` + `{ passive: false }` wheel zoom, drag-pan, double-click reset), and upgrade `web/islands/onchain-panel.svelte` to `<Svg>` (axes/grid) -> `<Canvas>` -> `<Svg>` (crosshair & unclipped `▲` markers) hybrid.
- **Integration points:** Connects React `OnchainDashboard` / `ComparisonOverlay` / `ChainPanel` to Vite-built `public/islands/spread-chart.js` while leaving `/regime` and `/perp` stores unaffected.
- **Test:** Run `pnpm --filter web build:islands` and `pnpm --filter web exec tsc --noEmit --incremental false`, plus Vitest on `web/lib/__tests__/` and `web/components/regime/` / `web/components/perp/` compatibility tests.
- **Verify:** Verify `public/islands/spread-chart.js` and `public/islands/spread-chart.css` rebuild cleanly with zero Svelte compiler errors or regressions in sibling island mounts.
- **Done when:** `build:islands`, `tsc`, and Vitest pass green.

### RFC-004: Quant Workbench React UI & Dedicated CSS Module
- **What happens:** Create `web/components/onchain/OnchainDashboard.module.css` (Paper/Dusk tokens, `:global(.app-main)` specificity overrides for `globals.css:1267` buttons & `[data-chart-control]`, unified `.toolbar`, shared `.provenanceBar` with visible `SourceAttributionFooter` + collapsible `.methodDrawer`, `.heroCard`, structured `.readoutGrid`, `.compTable`, 2-column `.panelsGrid` with `grid-template-rows: subgrid; grid-row: span 4` and mobile `@media (max-width: 960px)` reset, `220px` plot height, `overflow: visible` for `ChartStatus`). Refactor `OnchainDashboard.tsx`, `ComparisonOverlay.tsx`, `ComparisonReadout.tsx`, `ChainPanel.tsx` (strictly 4 permanent direct-child wrappers), `UnavailableChainCard.tsx` (`<h3>` + `.unavailableCard`), `MetricSelector.tsx`, and `RangePicker.tsx`. Keep `web/app/onchain/page.tsx` mounting `<FreshnessStrip domain="onchain" />`.
- **Integration points:** Connects `OnchainDashboard` state and `rAF`-coalesced `hoverIndex` (cancelled & reset on `gridDates` change) to the rebuilt Svelte islands while satisfying `freshness-coverage-guard.test.ts` and `FORBIDDEN_WORDS`.
- **Test:** Run `pnpm --filter web test` (updating `OnchainDashboard.test.tsx`, `ComparisonOverlay.test.tsx`, `loadIslands` spy tests, and verifying `freshness-coverage-guard.test.ts`) and `pnpm --filter web build`.
- **Verify:** Confirm Next.js production build succeeds, zero `"score"` / `"rank"` substrings appear in visible UI text, and `<FreshnessStrip />` + `<ChartStatus />` coverage guards pass.
- **Done when:** Full Vitest suite, `tsc`, `build:islands`, and `next build` pass with zero errors.

### RFC-005: Standard Offline E2E Wiring, Contrast/Freshness Verification & Live-Cache Probe
- **What happens:** Patch `api.analytics.onchain.response._utcnow` to `E2E_EPOCH` in `api/tests/comparison_e2e.py::serve()`, migrate `web/e2e/onchain.spec.ts` to `./offline-fixture` and `readFixtureManifest()`, update both Test 2 (`:101`) and Test 10 (`:200`) provenance assertions + Test 1/Test 13 drawer assertions, add full automated E2E coverage for `AC-1`..`AC-14` (including drag-pan/double-click reset, axis rescaling/empty state, and `data-series-key` opacity spotlight), and register `"onchain.spec.ts"` in `web/playwright.config.ts` `testMatch`. Clear ambient `SCREENER_DATA_ROOT` and run `Push-Location web; pnpm test:e2e -- ...; Pop-Location` plus full backend/frontend gates and live-cache visual walkthrough (`AC-15`).
- **Integration points:** Exercises real FastAPI + DuckDB + Parquet seed + Next.js + built Svelte islands + Chromium end-to-end.
- **Test:** Run Playwright specs (`onchain.spec.ts`, `freshness-all-pages.spec.ts`, `contrast.spec.ts`, and full `COMPARISON_E2E=1` suite via `pnpm test:e2e`), full pytest, full vitest, `tsc`, and `build:islands`.
- **Verify:** Confirm `contrast.spec.ts` passes in both `paper` and `dusk` palettes on `/onchain`, `freshness-all-pages.spec.ts` passes with zero `FORBIDDEN_WORDS`, and live-cache visual walkthrough confirms pattern clarity (`AC-15`).
- **Done when:** Every automated gate passes and user confirms visual walkthrough on live cached data.

### Expected Outcome
- `/onchain` renders as a unified Paper/Dusk Quant Workbench with aligned 2-column subgrid chain panels, shared provenance bar + collapsible method drawer, and zero duplicated per-card source boilerplate.
- Comparison chart offers `Index = 100 at range start`, `% above 180-day low`, and `180d Std-Dev (σ)` (`rolling-180d-z-ema28`), interactive chain toggle/solo, `All | Core | Late-start` cohort filtering, sparse `1-2-5` / power-of-10 log ticks, hover spotlight dimming, and right-rail end labels.
- Per-chain panels default to `EMA7` + `EMA28` with toggleable `Raw`, `Linear | Log` scaling, server-computed spike-aware y-caps with explicit `▲` ceiling markers and true peak disclosure, linked crosshairs across every chart on the page, independent comparison vs. panel zoom scopes, and modifier-gated wheel zoom.
- `onchain.spec.ts` runs automatically inside the standard `COMPARISON_E2E=1` Playwright suite alongside `contrast.spec.ts` and `freshness-all-pages.spec.ts`.

---

## Phased Execution Workflow

**Pre-EXECUTE Git & Env Safety Preflight:**
- Before any `RFC-001` edits: reconcile/fast-forward `main` (preserving any existing dirty/untracked files without resetting/stashing-away work) or branch cleanly onto `claude/onchain-quant-workbench`, and keep unrelated dirty files strictly out of `claude/onchain-quant-workbench` commits.
- Before any Playwright E2E run (`RFC-005`): clear ambient `SCREENER_DATA_ROOT` (`Remove-Item Env:SCREENER_DATA_ROOT -ErrorAction SilentlyContinue`) so `comparison_fixture.py` never raises `RuntimeError("inconsistent isolated path: SCREENER_DATA_ROOT")`, and run `Push-Location web; pnpm test:e2e -- ...; Pop-Location` (instead of `pnpm exec playwright test`) so `test-e2e.mjs` strips ambient `D18_E2E`.

Execute **RFC-001 -> RFC-002 -> RFC-003 -> RFC-004 -> RFC-005** in strict sequential order. For each RFC:
1. **Step 1: Pre-Phase Research** — Read the exact target files named in the RFC, verify line numbers and symbols, and check for blockers. **CRITICAL: Present Pre-Phase Research findings and STOP for confirmation before proceeding to Step 2 when running interactively; never bundle research and unapproved code edits together.**
2. **Step 2: Detailed Implementation** — Implement only the files scoped to that RFC, keeping all math in Python (`api/analytics/onchain/`), all chart-math helpers pure in `web/lib/onchain-chart-math.ts`, and preserving every existing contract.
3. **Step 3: Testing & Verification** — Run the exact RFC test gate commands (remembering `pnpm --filter web build:islands` before `tsc` / `next build` / Playwright E2E whenever Svelte islands or `web/lib/` imported by islands change).
4. **Step 4: Post-Stage Summary** — Report:
   - **What's Functional Now**
   - **What Was Tested** (command, counts, commit SHA, UTC time)
   - **What You Can Test**
   - **Ready For** (next RFC)

Example pause pattern (modeled on `example-complex-prd.md`):
- In RFC-001 Step 1, read `growth.py`, `comparison.py`, `response.py`, `onchain_activity.py`, and `seed_e2e_cache.py` -> confirm `detect_floor_ramp` and `post_launch` stay untouched and confirm `base` spike parameters -> STOP / confirm alignment -> proceed to RFC-001 implementation -> run pytest gate -> report summary before starting RFC-002.

---

## Non-Goals and Constraints

- **Non-Goals:** No new data providers or collection schedule changes; no modifications to `detect_floor_ramp` thresholds (`180d`, `25%`, `14d`, `194d` gate) or `post_launch` exclusion; no changes to `/api/onchain/growth` or `/api/onchain/chains` URL paths; no raw counts inside `ComparisonSeries` / `ComparisonSeriesModel`; no buy/sell verdicts or scoring/ranking copy; no redesign of unrelated routes.
- **Hard Constraints:**
  - `FORBIDDEN_WORDS` (`web/e2e/freshness-all-pages.spec.ts`): NEVER emit `"score"`, `"rank"`, `"signal"`, `"leader"`, `"laggard"`, `"outperform"`, `"sentiment"`, `"verdict"`, `"rating"`, `"confidence"`, `"bullish"`, `"bearish"`, or any other forbidden token in visible `/onchain` DOM text outside `[data-source-text]`. Use `"180d Std-Dev (σ)"` for the 3rd comparison mode.
  - One source of numerical truth: Python computes `rolling_z_values`, `y_cap`, `peak_value`, `peak_date`, `spike_dates`, `ema7`, `ema28`; TypeScript only filters, clamps domains, generates axis ticks, formats, and renders.
  - Honest missing/stale/pre-launch/gapped/unavailable states: never zero-fill or bridge `gap_before`; preserve `UnavailableChainCard` non-zero checks.
  - Branch & commit discipline (`process/context/operating-instructions.md`): EXECUTE MUST create and work on a feature branch (e.g. `claude/onchain-quant-workbench`), never committing or pushing directly to `main`.
  - Rebuild islands (`pnpm --filter web build:islands`) after any change in `web/islands/` or `web/lib/` imported by islands, before running `tsc`, `next build`, or Playwright E2E.

---

## Architecture Decisions (Final)

- **AD-001 — Split-Engine Charting (`<Svg>` Comparison + `<Canvas>/<Svg>` Hybrid Panels):**
  - *Decision:* Migrate `web/islands/onchain-overlay.svelte` to LayerChart `<Chart><Svg>` (reusing `chart-geometry.ts` and `chart-end-labels.ts`), and keep `<Canvas>` in `web/islands/onchain-panel.svelte` with an `<Svg>` overlay layer for axes, linked crosshair, and ceiling spike markers (`▲`).
  - *Rationale:* Comparison displays <= 6 normalized lines where SVG enables sharp stroke hit-targets, hover opacity dimming, and an uncapped interactive right-rail label column (`layoutEndLabels`); per-chain panels render up to 10+ years of daily points where `<Canvas>` keeps frame times fast and preserves `route-inventory.ts` `[data-testid="onchain-chart-ethereum"] canvas`.
- **AD-002 — Rolling 180-Day Z-Score on Post-Launch `EMA28` (`AC-5`, `AC-13`):**
  - *Decision:* Compute `(ema28 - rolling_180d_mean) / rolling_180d_std` (`min_periods=180`, `ddof=1`, `std == 0 -> 0.0`, `<180d -> None`) in `api/analytics/onchain/comparison.py`, exposed as `rolling_z_values` with `statistical_method: "rolling-180d-z-ema28"`.
  - *Rationale:* Unlike percentile rank (which saturates at 100 during prolonged trends), Z-score preserves regime magnitude on a bounded comparable scale without exposing raw counts; UI radio label `"180d Std-Dev (σ)"` avoids `FORBIDDEN_WORDS` (`"score"`, `"rank"`). Log scale is disabled in Z-score mode because Z-scores cross zero.
- **AD-003 — Percentile-98 + EMA-Anchored Spike Bounds (`AC-7`, `AC-8`):**
  - *Decision:* Compute `compute_spike_bounds(post, ema28)` in `api/analytics/onchain/growth.py`: when `len(obs) >= 30`, `p98 > 0`, and `raw_max > 2.0 * p98`, set `y_cap = max(p98 * 1.15, max(ema28_post) * 1.05)` and collect `spike_dates`; always emit `peak_value` and `peak_date`.
  - *Rationale:* P98+EMA avoids MAD over-clipping legitimate multi-year organic growth while capping isolated single-day spikes cleanly. `detect_floor_ramp` and `post_launch` stay completely untouched.
- **AD-004 — Shared Hover Coordinator with Independent Zoom Scopes (`AC-10`, `AC-11`):**
  - *Decision:* Add `createHoverSync` in `web/islands/panel-sync.svelte.js` and pass it into both `comparisonSync` (for `ComparisonOverlay`) and `panelsSync` (for all `ChainPanel`s). React coalesces `hoverIndex` updates with `requestAnimationFrame`.
  - *Rationale:* Keeps zoom ranges strictly independent (Comparison vs. Per-Chain Grid) while synchronizing crosshairs at 60Hz inside Svelte `$state` without triggering 60Hz React tree re-renders.
- **AD-005 — Dedicated CSS Module with CSS `subgrid` & `<h3>` Card Titles (`AC-1`, `AC-12`, `AC-13`):**
  - *Decision:* Use `web/components/onchain/OnchainDashboard.module.css` with Paper/Dusk `--sh-*`, `--ink-*`, `--an-*` tokens, 2-column `grid-template-rows: subgrid; grid-row: span 4` on `.panelsGrid > section`, `overflow: visible` on cards, and `<h3>` for chain card titles.
  - *Rationale:* `subgrid` aligns chart plot tops horizontally across every 2-card row regardless of exception badges; `<h3>` avoids `globals.css`'s `.app-main section > div > strong` uppercase override; `overflow: visible` + fixed `.chart-status__detail` keeps `ChartStatus` popovers unclipped.

---

## Touchpoints

### Modified Files
- `api/models/onchain_activity.py` — add `y_cap`, `peak_value`, `peak_date`, `spike_dates` on `GrowthSeries`; `rolling_z_values` on `ComparisonSeriesModel`; `statistical_method` on `Comparison`.
- `api/analytics/onchain/growth.py` — add `SpikeBounds` dataclass, spike constants, and `compute_spike_bounds(post, ema28)`.
- `api/analytics/onchain/comparison.py` — add `STATISTICAL_METHOD`, `rolling_z_score(s)`, extend `ComparisonSeries` and `build_comparison_series`.
- `api/analytics/onchain/response.py` — populate spike bounds on `GrowthSeries`, `rolling_z_values` on `ComparisonSeriesModel`, and `statistical_method` on `Comparison`.
- `api/scripts/seed_e2e_cache.py` — inject single-day spike on `base` (`2026-01-15`) and emit `facts["spike"]` in `build_onchain_fixture()`.
- `api/tests/analytics/onchain/test_growth.py` — add `TestSpikeBounds` tests while leaving `TestRealDataRegression` untouched.
- `api/tests/analytics/onchain/test_comparison.py` — add rolling Z-score unit tests (`<180d -> None`, `std==0 -> 0.0`, z-value accuracy, `test_ac13_no_raw_value_field` check).
- `api/tests/routers/test_onchain_activity_router.py` — verify new JSON fields on `/api/onchain/growth`.
- `api/tests/scripts/test_seed_onchain_fixture.py` — assert `base` spike bounds (`peak_value_tx` / `ONCHAIN_TX_SCALE`) & preserved `floor` state / empty events.
- `api/tests/comparison_e2e.py` — patch `api.analytics.onchain.response._utcnow` to return `E2E_EPOCH` inside `serve()` so Test 11 (`optimism` `10 days ago` stale check) is deterministic regardless of wall-clock UTC.
- `web/lib/types/onchain.ts` — mirror new API fields on `OnchainGrowthSeries`, `ComparisonSeries`, `Comparison`.
- `web/lib/onchain-view-model.ts` — add `"z"` mode, `CohortFilter`, `filterSeriesByCohort`, `PanelModel` spike fields, updated `methodNote` (zero forbidden words).
- `web/lib/onchain-overlay-lines.ts` — include `label` and optional `activeIds` filter on `overlayLines`.
- `web/lib/island-loader.ts` — add `HoverSyncStore`, `createHoverSync`, and updated `mountOnchainOverlay` / `mountOnchainPanel` signatures.
- `web/islands/panel-sync.svelte.js` — add `createHoverSync` and optional `hoverSync` delegation in `createPanelSync`.
- `web/islands/entry.js` — export `createHoverSync`.
- `web/islands/onchain-overlay.svelte` — migrate to `<Chart><Svg>`, sparse log ticks, `layoutEndLabels` right rail, hover spotlight, linked crosshair, modifier-gated wheel zoom, drag-pan, double-click reset.
- `web/islands/onchain-panel.svelte` — keep `<Canvas>` + add `<Svg>` overlay for axes, linked crosshair, and ceiling spike markers (`▲`), trend-first `EMA7` + `EMA28` + optional `Raw`, Log/Linear toggle, spike `y_cap` clamping, modifier-gated wheel zoom, drag-pan, double-click reset.
- `web/app/onchain/page.tsx` — mount workbench header wrapper alongside `<FreshnessStrip domain="onchain" />` and `<OnchainDashboard />`.
- `web/components/onchain/OnchainDashboard.tsx` — wire CSS module, unified `.toolbar`, shared provenance bar + collapsible drawer, `hoverSync` + `rAF` readout coalescing, global `Raw` & panel scale controls, 2-column subgrid panels.
- `web/components/onchain/ComparisonOverlay.tsx` — hero comparison card, `180d Std-Dev (σ)` mode, `All | Core | Late-start` cohort filter, chain toggle + `Solo`, hover chain highlight sync, structured `ComparisonReadout`, styled comparison table.
- `web/components/onchain/ComparisonReadout.tsx` — structured `<dl>` readout grid matching CSS module.
- `web/components/onchain/ChainPanel.tsx` — CSS module card layout with strictly 4 permanent direct-child wrappers (`.cardHeader`, `.cardNotices`, `.cardPlot`, `.cardFooter`), `<h3>` title, `Linear | Log` + `Raw` toggles, `Peak` disclosure chip, exception-only badges (removing `SourceMethodBadge` per-card duplication).
- `web/components/onchain/UnavailableChainCard.tsx` — use `<h3>` + `.unavailableCard` CSS module class (escaping `globals.css:1285` `section > strong`).
- `web/components/onchain/MetricSelector.tsx` — remove conflicting inline layout styles in favor of unified `.toolbar` CSS module styling.
- `web/components/onchain/RangePicker.tsx` — remove conflicting inline layout styles in favor of unified `.toolbar` CSS module styling.
- `web/components/onchain/__tests__/fixtures.ts` — add `rolling_z_values`, `statistical_method`, `y_cap`, `peak_value`, `peak_date`, `spike_dates`.
- `web/components/onchain/__tests__/OnchainDashboard.test.tsx` — update shared-provenance assertions, add tests for global `Raw`/scale controls, `Peak` chip, `rAF` hover readout.
- `web/components/onchain/__tests__/ComparisonOverlay.test.tsx` — test `180d Std-Dev (σ)` mode, cohort filter, chain toggle & `Solo`, `NormalisedOnly` type guard.
- `web/lib/__tests__/onchain-view-model.test.ts` — test `"z"` mode formatting, `CohortFilter`, `PanelModel` spike fields, `methodNote` forbidden-word check.
- `web/e2e/onchain.spec.ts` — switch to `./offline-fixture` + `readFixtureManifest()`, update provenance assertions, add tests for `AC-1`..`AC-14` + `FORBIDDEN_WORDS`.
- `web/playwright.config.ts` — add `"onchain.spec.ts"` to `testMatch` when `!D18`.

### Created Files
- `web/lib/onchain-chart-math.ts` — pure chart-math helpers (`computeSparseLogTicks`, `computePanelYDomain`, `findVisibleCeilingSpikes`, `filterCohortAndSelection`).
- `web/lib/__tests__/onchain-chart-math.test.ts` — Vitest unit tests covering all pure chart-math helpers.
- `web/components/onchain/OnchainDashboard.module.css` — Paper/Dusk CSS module for `/onchain` workbench + 2-column `subgrid`.

### Read-Only Reference Files (Do Not Modify)
- `api/data/chains.json`
- `api/routers/onchain_activity.py` (routes `/api/onchain/growth` and `/api/onchain/chains` stay unchanged)
- `web/lib/chart-geometry.ts`, `web/lib/chart-end-labels.ts`, `web/lib/chart-viewport.ts`, `web/lib/chart-segments.ts`, `web/lib/chart-palette.ts`
- `web/e2e/route-inventory.ts`, `web/e2e/freshness-all-pages.spec.ts`, `web/e2e/contrast.spec.ts`
- `web/islands/regime-panel.svelte`, `web/islands/perp-pane.svelte` (compatibility-verified, not modified)

---

## Public Contracts

1. **HTTP API (`GET /api/onchain/growth`, `GET /api/onchain/chains`):**
   - Routes remain strictly `{"/api/onchain/growth", "/api/onchain/chains"}`.
   - Additive fields on `GrowthSeries`: `y_cap: float | None = None`, `peak_value: float | None = None`, `peak_date: str | None = None`, `spike_dates: list[str] = []`.
   - Additive fields on `ComparisonSeriesModel`: `rolling_z_values: list[float | None] = []` (forbidden raw field names `value`, `values`, `raw`, `raw_values`, `points` remain absent).
   - Additive field on `Comparison`: `statistical_method: str = "rolling-180d-z-ema28"`.
2. **Frontend TypeScript Contract (`NormalisedOnly` & `OnchainGrowthResponse`):**
   - `ComparisonSeries` includes `rolling_z_values: (number | null)[]`; `NormalisedOnly` continues to type `points?: never`, `value?: never`, `values?: never`, `raw?: never`.
3. **Island Boundary & Component Prop Contracts (`web/lib/island-loader.ts`, `web/islands/entry.js`, `web/components/onchain/`):**
   - `createHoverSync({ gridDates, onHover? })` returns `HoverSyncStore` (`state: { hoverIndex: number | null }`, `setHover(index: number | null)`). `createPanelSync` getter exposes reactive `hoverSync.state.hoverIndex` when `hoverSync` is supplied without double-firing `onHover`.
   - `mountOnchainOverlay` & `mountOnchainPanel` in `web/islands/entry.js` wrap props with `createLiveProps` and expose `.update(next)` so `hoveredChainId`, `showRaw`, and `logScale` changes update in-place without destroying/remounting `<Chart>`.
   - `mountOnchainOverlay` adds `hoveredChainId?: string | null` and `onHoverChain?: (id: string | null) => void`; line groups expose `data-series-key` and `opacity` / `stroke-opacity`.
   - `mountOnchainPanel` adds `chainId: string`, `ema7: (number | null)[]`, `showRaw?: boolean`, `logScale?: boolean`, `yCap?: number | null`, `spikeDates?: string[]`.
   - `ComparisonOverlayProps`: `{ comparison, chains, metric, range, hoverSync, statisticalMethod, ... }` with interactive `<button type="button" aria-pressed>` + `onFocus`/`onBlur`/`Escape` pills and cohort-change `soloId` reset.
   - `ChainPanelProps`: global `showRaw` / `logScale` defaults + per-card override state, exposing `data-show-raw` and `data-scale` DOM attributes on card/chart wrapper.
4. **Stable & New DOM `data-testid` Contracts:**
   - Preserved: `onchain-dashboard`, `onchain-filters`, `onchain-metric-{m}`, `onchain-range-{r}`, `onchain-stale-banner`, `onchain-method-note`, `onchain-attribution`, `onchain-attribution-text`, `onchain-comparison`, `onchain-comparison-chart`, `onchain-comparison-chart-status`, `onchain-comparison-mode-index`, `onchain-comparison-mode-pct`, `onchain-comparison-log-toggle`, `onchain-comparison-method`, `onchain-comparison-legend`, `onchain-legend-{id}`, `onchain-rebased-late-{id}`, `onchain-comparison-readout`, `onchain-comparison-table`, `onchain-panels` (`> section` children), `onchain-panel-{id}`, `onchain-panel-{id}-chart-status`, `onchain-panel-{id}-state`, `onchain-panel-{id}-stale`, `onchain-panel-{id}-redistribution`, `onchain-panel-{id}-limited-history`, `onchain-panel-{id}-prelaunch`, `onchain-chart-{id}` (`canvas` inside!), `onchain-panel-{id}-readout`, `onchain-panel-{id}-crosscheck`, `onchain-unavailable-{id}`.
   - Removed per-card boilerplate: `onchain-panel-{id}-source` (replaced by singular `onchain-shared-provenance` + `onchain-provenance-drawer`).
   - Added: `onchain-shared-provenance`, `onchain-provenance-drawer`, `onchain-comparison-mode-z`, `onchain-cohort-all`, `onchain-cohort-core`, `onchain-cohort-late`, `onchain-toggle-{id}`, `onchain-solo-{id}`, `onchain-comparison-crosshair`, `onchain-panel-{id}-crosshair`, `onchain-panel-{id}-scale-linear`, `onchain-panel-{id}-scale-log`, `onchain-panel-{id}-raw-toggle`, `onchain-panel-{id}-peak`, `onchain-spike-marker`, `onchain-global-raw-toggle`.
5. **Platform Freshness & No-Verdict Invariants:**
   - `<FreshnessStrip domain="onchain" />` on `web/app/onchain/page.tsx`, `<ChartStatus />` on `ComparisonOverlay` and every `ChainPanel`, zero `FORBIDDEN_WORDS` in visible `/onchain` DOM text.

---

## Blast Radius

- **Risk Class:** **RT4 (High Risk — shared/public API response models + cross-boundary TypeScript contracts + Vite island bundle + E2E test runner integration)** per `process/context/operating-instructions.md` (requires full pytest, full vitest, `tsc --noEmit`, `build:islands`, `next build`, Playwright E2E, and `vc-risk-evidence-pack` / live-cache Agent-Probe before merge).
- **Packages & File Count:**
  - `api/` (5 source files + 5 test files = 10 files)
  - `web/lib/` (4 modified + 1 new source + 3 test files = 8 files)
  - `web/islands/` (4 source files)
  - `web/app/onchain/` & `web/components/onchain/` (8 modified + 1 new CSS module + 3 test files = 12 files)
  - `web/e2e/` & `web/playwright.config.ts` (2 modified files)
  - **Total:** ~36 files across `api/` and `web/`.

---

## Acceptance Criteria

This plan implements and verifies all 15 locked Acceptance Criteria (`AC-1`..`AC-15`) from `onchain-quant-workbench_SPEC_07-12-26.md`:

- [ ] **AC-1** — Unified Quant Workbench layout, equal-height toolbar controls, collapsible method/source drawer, hero comparison card with readout grid & table, and 2-column CSS `subgrid` chain cards (`~220px` plot height) with horizontally aligned plot tops across each row.
- [ ] **AC-2** — Comparison series toggles, one-click `Solo` isolation, and `All | Core | Late-start` cohort filter rescaling the visible y-domain to active lines only.
- [ ] **AC-3** — Sparse `1-2-5` / power-of-10 logarithmic ticks (`>= 26px` vertical separation, power-of-10 priority for `>100x` spans) with non-overlapping labels and restrained gridlines.
- [ ] **AC-4** — Hover spotlight dimming non-hovered lines and right-rail end-of-line labels packed without overlap via `layoutEndLabels`.
- [ ] **AC-5** — Additive 3rd server-computed comparison mode (`"180d Std-Dev (σ)"`, `rolling_z_values`, `statistical_method: "rolling-180d-z-ema28"`, linear-only) with raw fields omitted from `ComparisonSeries` / `ComparisonSeriesModel`.
- [ ] **AC-6** — Per-chain trend-first layer defaults (`EMA7` + `EMA28`) with daily `Raw` toggleable per panel and globally without browser recomputation.
- [ ] **AC-7** — Server-computed spike-aware bounds (`y_cap`, `peak_value`, `peak_date`, `spike_dates`), SVG ceiling spike markers (`▲`) at `y = y_cap` even when `Raw` is hidden, and true unclipped peak readout chip.
- [ ] **AC-8** — Existing `detect_floor_ramp` math, 194-day gate, `post_launch` exclusion, and `TestRealDataRegression` pinned dates preserved identically.
- [ ] **AC-9** — Per-chain `Linear | Log` vertical scale toggle with safe positive filtering in Log mode.
- [ ] **AC-10** — Linked vertical crosshair and synchronized date readouts across Comparison and all live per-chain panels via shared `hoverSync`.
- [ ] **AC-11** — Independent Comparison vs. Per-Chain Panel zoom scopes, drag-pan when zoomed, double-click reset, and `Ctrl`/`Cmd`-wheel zoom gating so plain wheel scrolls the page.
- [ ] **AC-12** — Singular shared provenance bar / drawer and exception-only per-card badges (L2BEAT cross-check, stale, limited-history, non-redistributable, floor/ramp state).
- [ ] **AC-13** — Pre-launch shading, `gap_before` line breaks, stale warnings, unavailable non-zero cards, unchanged `/api/onchain/*` routes, `<FreshnessStrip domain="onchain" />`, `<ChartStatus />`, WCAG 4.5:1 contrast, and zero `FORBIDDEN_WORDS` in visible UI text.
- [ ] **AC-14** — `web/e2e/onchain.spec.ts` wired to `./offline-fixture` + `readFixtureManifest()` and included in `web/playwright.config.ts` `testMatch`.
- [ ] **AC-15** — Live-cache visual Agent-Probe on real home-PC data confirming pattern clarity in Paper & Dusk palettes.

---

## Verification Evidence

| Gate / Scenario | Strategy | Proves SPEC criterion |
|---|---|---|
| `onchain-workbench-layout-alignment-and-contrast`: Playwright geometry assertion verifying `.toolbar` uniform button heights, 2-column `onchain-panels` cards have equal `onchain-chart-{id}` `boundingBox().y` per row (`<= 2px`), `~220px` plot height, collapsible drawer, plus `contrast.spec.ts` (Paper & Dusk) and live-cache Agent-Probe (`AC-15`) | Hybrid (DOM geometry + `contrast.spec.ts` Fully-Automated; visual scannability Agent-Probe) | AC-1 |
| `onchain-comparison-series-filter-and-solo`: Vitest `onchain-chart-math.test.ts` (`filterCohortAndSelection`) + `ComparisonOverlay.test.tsx` + Playwright `onchain.spec.ts` toggling chains, clicking `Solo`, switching `All \| Core \| Late-start`, verifying active lines & axis rescaling | Fully-Automated | AC-2 |
| `onchain-comparison-clean-log-ticks`: Vitest `onchain-chart-math.test.ts` (`computeSparseLogTicks` `>= 26px` gap and power-of-10 priority for `>100x` span) + Playwright `onchain.spec.ts` verifying non-overlapping SVG left-axis tick bounding boxes + live-cache Agent-Probe | Hybrid (tick math & SVG bounding boxes Fully-Automated; visual clarity Agent-Probe) | AC-3 |
| `onchain-comparison-spotlight-and-end-labels`: Playwright `onchain.spec.ts` hovering a comparison line / right-rail tag, verifying `data-series-key` opacity dimming on non-hovered lines and non-colliding right-rail end-of-line labels via `layoutEndLabels` | Fully-Automated | AC-4 |
| `onchain-comparison-third-mode-and-no-raw-contract`: Pytest `test_comparison.py` (rolling 180d Z-score `<180d -> None`, `std<=1e-12 -> 0.0`, constant-tail / non-finite JSON serialization, `test_ac13_no_raw_value_field`), `test_onchain_activity_router.py`, Vitest `ComparisonOverlay.test.tsx` (`NormalisedOnly` + `"180d Std-Dev (σ)"` disabling log), Playwright `onchain.spec.ts` mode switch | Fully-Automated | AC-5 |
| `onchain-panel-layer-toggles-ema-default`: Vitest `OnchainDashboard.test.tsx` + Playwright `onchain.spec.ts` confirming `EMA7` + `EMA28` default with `Raw` toggle off by default and toggleable per-panel & globally without browser recomputation | Fully-Automated | AC-6 |
| `onchain-spike-bounds-and-true-peak-disclosure`: Pytest `test_growth.py::TestSpikeBounds` (empty, all-zero, `len==29` vs `30`, `ema_max * 1.05 > p98 * 1.15`, non-finite guard) + `test_seed_onchain_fixture.py` + Vitest `onchain-chart-math.test.ts` (`computePanelYDomain`, `findVisibleCeilingSpikes`) + Playwright `onchain.spec.ts` asserting `onchain-spike-marker` (`▲`) on `base` even with `Raw` hidden and `onchain-panel-base-peak` true peak readout | Fully-Automated | AC-7 |
| `onchain-floor-ramp-regression-preservation`: Pytest `api/tests/analytics/onchain/test_growth.py` (`TestConstants`, `TestGate`, `TestRealDataRegression` pinned ETH/Arbitrum/Base dates) + `test_seed_onchain_fixture.py` | Fully-Automated | AC-8 |
| `onchain-panel-log-linear-scale-toggle`: Vitest `onchain-chart-math.test.ts` (Log positive filtering/floor) + Playwright `onchain.spec.ts` toggling `Linear \| Log` on a chain panel without errors and preserving spike cap | Fully-Automated | AC-9 |
| `onchain-linked-crosshair-across-comparison-and-panels`: Playwright `onchain.spec.ts` moving pointer over `onchain-comparison-chart` and verifying `onchain-comparison-readout`, `onchain-panel-*-readout`, and crosshair lines move in lockstep to the matching date (and vice-versa from a panel) | Fully-Automated | AC-10 |
| `onchain-independent-zoom-and-modifier-wheel`: Playwright `onchain.spec.ts` asserting plain `mouse.wheel` scrolls the page without changing `data-visible-range`, `Ctrl`+wheel on comparison zooms only comparison (plus drag-pan & double-click reset), and `Ctrl`+wheel on `ethereum` panel zooms all per-chain panels without changing comparison | Fully-Automated | AC-11 |
| `onchain-shared-provenance-and-exception-badges`: Vitest `OnchainDashboard.test.tsx` + Playwright `onchain.spec.ts` verifying singular `onchain-shared-provenance` + `onchain-provenance-drawer`, zero `onchain-panel-*-source` duplication, and preserved L2BEAT, stale (`_utcnow` patched to `E2E_EPOCH`), limited-history, non-redistributable, and floor/ramp badges | Fully-Automated | AC-12 |
| `onchain-freshness-health-and-no-verdict-guards`: Pytest `test_existing_routes_unchanged`, `test_uniform_chart_health.py`, `test_freshness_coverage_guards.py`; Vitest `freshness-coverage-guard.test.ts` + `onchain-view-model.test.ts` (`FORBIDDEN_WORDS`); Playwright `freshness-all-pages.spec.ts`, `contrast.spec.ts`, and `onchain.spec.ts` `FORBIDDEN_WORDS` + pre-launch/gap/stale/unavailable assertions | Fully-Automated | AC-13 |
| `onchain-e2e-standard-runner-integration`: `Remove-Item Env:SCREENER_DATA_ROOT -ErrorAction SilentlyContinue; Push-Location web; $env:COMPARISON_E2E="1"; $env:SCREENER_REFRESH_WORKER="0"; pnpm test:e2e; Pop-Location` with `onchain.spec.ts` in `web/playwright.config.ts` `testMatch` and `readFixtureManifest()` | Fully-Automated | AC-14 |
| `onchain-live-cache-workbench-visual-walkthrough`: Manual/Agent-Probe visual walkthrough against real home-PC cached data (`http://100.112.66.11:3000/onchain` or local dev against `SCREENER_DATA_ROOT`) inspecting Core vs. Late-start separation, spike-capped panels, log ticks, and visual breathing room in Paper & Dusk | Agent-Probe | AC-15 |

---

## Test Infra Improvement Notes

- Pure chart-math helpers (`computeSparseLogTicks`, `computePanelYDomain`, `findVisibleCeilingSpikes`, `filterCohortAndSelection`) are isolated in `web/lib/onchain-chart-math.ts` (strictly relative imports; zero `@/*` aliases) so Vitest verifies all tick-spacing, domain-clamping, spike-marker, and cohort-filtering logic without mounting Svelte islands in jsdom.
- `api/scripts/seed_e2e_cache.py` (`build_onchain_fixture`) replaces `"2026-01-15"` **in-place** on `base` (`len(pts)` remains `1140`) and emits `peak_value_tx: 15_000_000.0` so `onchain.spec.ts` exercises server-computed spike-aware scaling and `▲` ceiling markers end-to-end without perturbing `arbitrum` floor/ramp dates, `base` gap (`2026-05-10..14`), or the 120-day L2BEAT cross-check window; `api/tests/comparison_e2e.py::serve()` patches `api.analytics.onchain.response._utcnow` to `E2E_EPOCH` so Test 11 (`optimism` `10 days ago` stale check) stays deterministic regardless of wall-clock UTC.
- Island bundle freshness prerequisite: `pnpm --filter web build:islands` MUST run before `tsc --noEmit`, `next build`, and Playwright E2E whenever `web/islands/` or `web/lib/` imported by islands changes.

---

## RFCs (Sequential Delivery)

### RFC-001: Backend Spike Bounds, Rolling 180d Z-Score & Seeded Spike Fixture
- **Status:** ⏳ PLANNED
- **Dependencies:** None (first phase; requires reconciling/fast-forwarding `main` without losing existing dirty/untracked files or branching cleanly onto `claude/onchain-quant-workbench`, and keeping unrelated dirty files out of branch commits)
- **Stage 0: Pre-Phase Research:**
  1. Read `api/analytics/onchain/growth.py`, `api/analytics/onchain/comparison.py`, `api/analytics/onchain/response.py`, `api/models/onchain_activity.py`, `api/scripts/seed_e2e_cache.py` lines 740–868, and `api/tests/comparison_e2e.py`.
  2. Confirm `detect_floor_ramp`, `post_launch`, and `MIN_HISTORY_DAYS = 194` will not be altered.
  3. Confirm `base` single-day spike on `2026-01-15` (`1_500_000` active addresses / `15_000_000` tx) leaves `floor` state, empty `events`, `ONCHAIN_GAP` (`2026-05-10..14`), and 120d L2BEAT divergence intact.
  4. **STOP** and present Pre-Phase Research summary before editing files.
- **Stage 1: Spike-Aware Bounds (`api/analytics/onchain/growth.py`):**
  1. Add module constants `SPIKE_MIN_OBS = 30`, `SPIKE_PCTILE = 0.98`, `SPIKE_RATIO_THRESHOLD = 2.0`, `SPIKE_CAP_PCTILE_MULT = 1.15`, `SPIKE_CAP_EMA_MULT = 1.05`.
  2. Add frozen dataclass `SpikeBounds(y_cap: float | None, peak_value: float | None, peak_date: date | None, spike_dates: list[date])`.
  3. Implement `compute_spike_bounds(post: pd.Series, ema28: pd.Series) -> SpikeBounds`:
     - Filter `obs = post.replace([np.inf, -np.inf], np.nan).dropna()` (using `math.isfinite` guard so `±inf` is stripped alongside `NaN`). If empty, return empty `SpikeBounds(None, None, None, [])`.
     - Compute `peak_idx = obs.idxmax()`, `peak_value = float(obs.loc[peak_idx])`, `peak_date = peak_idx.date()`.
     - If `len(obs) >= SPIKE_MIN_OBS`: compute `p98 = float(obs.quantile(SPIKE_PCTILE))` and `ema_clean = ema28.replace([np.inf, -np.inf], np.nan).dropna()`, `ema_max = float(ema_clean.max()) if not ema_clean.empty else 0.0`.
     - When `math.isfinite(p98) and p98 > 0 and peak_value > SPIKE_RATIO_THRESHOLD * p98`: set `y_cap = max(p98 * SPIKE_CAP_PCTILE_MULT, ema_max * SPIKE_CAP_EMA_MULT)` and `spike_dates = [d.date() for d, v in obs.items() if math.isfinite(float(v)) and float(v) > y_cap]`.
- **Stage 2: Rolling 180d Z-Score (`api/analytics/onchain/comparison.py`):**
  1. Add `STATISTICAL_METHOD = "rolling-180d-z-ema28"`.
  2. Implement `rolling_z_score(s: pd.Series) -> pd.Series`:
     - Return empty float `Series` if `s.dropna().empty`.
     - Compute `e = ema(s, EMA_SPAN).dropna()` and `roll = e.rolling(WINDOW_DAYS, min_periods=WINDOW_DAYS)`.
     - Compute `mean = roll.mean()` and `std = roll.std(ddof=1)`.
     - Where `mean.isna()` (`< 180` observations), stay `NaN` (`None` in JSON). Where `mean.notna()` and (`std.isna() | (std <= 1e-12)`), return `0.0`. Otherwise compute `z = (e - mean) / std` and apply `z.where(np.isfinite(z))`.
     - Guard `_clean` in `api/analytics/onchain/comparison.py` and `_round` in `api/analytics/onchain/response.py` with `math.isfinite` so `±inf` is stripped alongside `NaN` before JSON serialization.
  3. Add `rolling_z_values: list[float | None]` to `ComparisonSeries` and populate it in `build_comparison_series`.
- **Stage 3: Pydantic Models & Response Builder (`api/models/onchain_activity.py`, `api/analytics/onchain/response.py`):**
  1. Add `Field` import to `api/models/onchain_activity.py` (`from pydantic import BaseModel, Field`).
  2. Extend `GrowthSeries` with `y_cap: float | None = None`, `peak_value: float | None = None`, `peak_date: str | None = None`, `spike_dates: list[str] = Field(default_factory=list)`.
  3. Extend `ComparisonSeriesModel` with `rolling_z_values: list[float | None] = Field(default_factory=list)`.
  4. Extend `Comparison` with `statistical_method: str = "rolling-180d-z-ema28"`.
  5. Update `build_growth_response` in `api/analytics/onchain/response.py` to compute `compute_spike_bounds(post, growth.ema(post, growth.EMA_SPAN))` per live chain, round `y_cap` / `peak_value` with `_round` (`math.isfinite`-guarded), format ISO dates, pass `rolling_z_values` rounded to 4 decimals, and pass `statistical_method=STATISTICAL_METHOD`.
- **Stage 4: Seeded Spike Fixture & E2E Clock Determinism (`api/scripts/seed_e2e_cache.py`, `api/tests/comparison_e2e.py`):**
  1. In `build_onchain_fixture`, replace `"2026-01-15"` **in-place** on `"base"` `pts`: `pts = [(d, 1_500_000.0 if d == "2026-01-15" else v) for d, v in pts]` so `len(pts)` remains `1140` (before deriving `tx = pts * ONCHAIN_TX_SCALE` and `l2beat` last 120 days).
  2. Add `"spike": {"chain": "base", "peak_date": "2026-01-15", "peak_value": 1_500_000.0, "peak_value_tx": 15_000_000.0}` to `facts` (and scale assertions by `ONCHAIN_TX_SCALE` in parametrized `test_seed_onchain_fixture.py`).
  3. In `api/tests/comparison_e2e.py::serve()`, patch `api.analytics.onchain.response._utcnow` to return `E2E_EPOCH` so Test 11 (`optimism` `10 days ago` stale check) is deterministic regardless of wall-clock UTC.
- **Test Stage:**
  - **Test files:** `api/tests/analytics/onchain/test_growth.py`, `api/tests/analytics/onchain/test_comparison.py`, `api/tests/routers/test_onchain_activity_router.py`, `api/tests/scripts/test_seed_onchain_fixture.py`, `api/tests/tooling_guards/test_freshness_coverage_guards.py`, `api/tests/routers/test_uniform_chart_health.py`.
  - **What to test:** `TestSpikeBounds` (empty, all-zero, flat series -> `y_cap is None`, `len==29` vs `len==30` threshold boundary, `ema_max * 1.05 > p98 * 1.15`, `±inf` non-finite stripping, single 5x spike -> `y_cap` computed & spike date listed, untouched `TestRealDataRegression`); `rolling_z_score` (`<180d -> None`, constant-tail `std <= 1e-12 -> 0.0`, non-finite `±inf` JSON serialization safety, positive shift Z > 0, `test_ac13_no_raw_value_field`); router response fields & `test_existing_routes_unchanged`; seeder `base` spike bounds (`len(pts) == 1140`, active_addresses & tx_count) & preserved `floor` state.
  - **Run command:** `$env:UV_FROZEN="1"; uv run --project api python -m pytest api/tests/analytics/onchain/ api/tests/routers/test_onchain_activity_router.py api/tests/scripts/test_seed_onchain_fixture.py api/tests/tooling_guards/test_freshness_coverage_guards.py api/tests/routers/test_uniform_chart_health.py -q`
  - **Pass criteria:** Exit 0, zero failures, zero errors, `isolated_cache` count matches collected cache tests.
- **Verification Checklist:**
  - [ ] `main` reconciled/fast-forwarded (dirty/untracked files preserved) and feature branch `claude/onchain-quant-workbench` created with unrelated dirty files excluded
  - [ ] `TestRealDataRegression` passes with identical pinned dates
  - [ ] `test_ac13_no_raw_value_field` and `test_existing_routes_unchanged` pass
  - [ ] Targeted pytest command exits 0

---

### RFC-002: Frontend TypeScript Contracts, View-Model & Pure Chart-Math Helpers
- **Status:** ⏳ PLANNED
- **Dependencies:** RFC-001
- **Stage 0: Pre-Phase Research:**
  1. Read `web/lib/types/onchain.ts`, `web/lib/onchain-view-model.ts`, `web/lib/onchain-overlay-lines.ts`, `web/components/onchain/__tests__/fixtures.ts`, `web/vite.islands.config.mjs`, and `web/e2e/freshness-all-pages.spec.ts` (`FORBIDDEN_WORDS`).
  2. **STOP** and confirm field alignment with RFC-001 JSON output before editing.
- **Stage 1: Types, Fixtures & View-Model (`web/lib/types/onchain.ts`, `web/components/onchain/__tests__/fixtures.ts`, `web/lib/onchain-view-model.ts`, `web/lib/onchain-overlay-lines.ts`):**
  1. Add `y_cap`, `peak_value`, `peak_date`, `spike_dates` to `OnchainGrowthSeries`; `rolling_z_values` to `ComparisonSeries`; `statistical_method` to `Comparison`.
  2. Update `web/components/onchain/__tests__/fixtures.ts` IN THIS RFC (not deferred to RFC-004) with `rolling_z_values`, `statistical_method`, `y_cap`, `peak_value`, `peak_date`, `spike_dates` so `tsc --noEmit --incremental false` passes at RFC-002.
  3. Update `ComparisonMode = "index" | "pct" | "z"`.
  4. Update `comparisonValues(s, mode)` and `formatComparison(v, mode)` (`z` formats as `+1.42σ` / `-0.85σ`).
  5. Add `CohortFilter = "all" | "core" | "late"` and `filterSeriesByCohort(series, chains, cohort)` using `chain.limited_history` (unknown chain defaults `limited_history = false`).
  6. Extend `PanelModel` and `buildPanelModel` with `yCap`, `peakValue`, `peakDate`, `spikeDates`.
  7. Update `methodNote(params)` copy to preserve existing Test 1's 4 substrings while explaining `EMA7` + `EMA28` defaults, floor/ramp rule, 194-day gate, spike-cap disclosure, and zero `FORBIDDEN_WORDS` (`"score"`, `"rank"`, `"z-score"` etc.).
  8. Update `overlayLines(series, mode, gapBefore, labels?, activeIds?)` to carry `label` and optional `activeIds` filter.
- **Stage 2: Pure Chart-Math Module (`web/lib/onchain-chart-math.ts`):**
  - **Import rule:** Strictly relative imports only (`./types/onchain` etc.); `@/*` runtime imports are explicitly prohibited in `web/lib/onchain-chart-math.ts` (and any `web/lib/` module imported by islands) because `web/vite.islands.config.mjs` has no `@/` alias.
  1. `computeSparseLogTicks(min: number, max: number, plotHeight: number, minSpacingPx = 26): number[]`:
     - Guard `min <= 0 || max <= 0 || !Number.isFinite(min) || !Number.isFinite(max) || min >= max || plotHeight <= 0` -> return `[]`.
     - When `max / min < 10`: generate sub-decade `1-2-5` / linear fallback ticks within `[min, max]` filtered by `>= minSpacingPx`.
     - When `max / min > 100`: use two-pass selection — Pass 1 selects `10^k` ticks meeting `>= minSpacingPx`; Pass 2 fills `2x`/`5x` ticks meeting `>= minSpacingPx` against already-kept ticks. Otherwise greedily select `1-2-5` ticks with `>= minSpacingPx` separation.
  2. `computePanelYDomain({ visibleValues, yCap, logScale }: { visibleValues: readonly (number | null | undefined)[]; yCap: number | null; logScale: boolean }): [number, number] | null`:
     - Filter finite values (and `v > 0` in `logScale`); return `null` if no valid values remain.
     - Handle flat `min === max` with symmetric non-degenerate padding (positive floor in `logScale`).
     - In `logScale`, ignore `yCap !== null && yCap <= 0`. Guard against `yCap < min` domain inversion; when `max > yCap` (and valid `yCap`), clamp `hi >= yCap` (with slight headroom if needed so `▲` ceiling markers are not clipped).
  3. `findVisibleCeilingSpikes({ gridDates, lo, hi, value, spikeDates, yCap }): { i: number; date: string; value: number }[]` — resolves spike indices clamped to `[lo, hi]` as the union of `Set(spikeDates)` matches (primary) and `value[i] > yCap` (when `yCap !== null`), independent of whether `Raw` is plotted.
  4. `filterCohortAndSelection({ series, chains, cohort, hiddenIds, soloId }): ComparisonSeries[]` — deterministic selection helper for `All | Core | Late-start`, toggles (`all hidden -> []`), and `soloId` intersected with `cohort` (unknown chain defaults `limited_history = false`).
- **Test Stage:**
  - **Test files:** `web/lib/__tests__/onchain-view-model.test.ts`, `web/lib/__tests__/onchain-chart-math.test.ts` (new).
  - **What to test:** Sparse log ticks (invalid/degenerate guards -> `[]`, `<10x` sub-decade fallback, `>= 26px` separation across `[10, 100_000]`, two-pass power-of-10 priority on `>100x`), `computePanelYDomain` (`readonly (number | null | undefined)[]`, flat `min === max`, `yCap <= 0` in log, `yCap < min` inversion guard, `hi >= yCap` headroom, non-positive filtering in log), `findVisibleCeilingSpikes` (`Set(spikeDates)` union `> yCap` within `[lo, hi]`), `filterCohortAndSelection` (cohort + all hidden `-> []` + `soloId` intersection + unknown chain default), `formatComparison(..., "z")`, and a `FORBIDDEN_WORDS` unit check ensuring zero `"score"`/`"rank"`/`"z-score"` substrings in `methodNote`, `METHOD_COPY`, `<title>`, and drawers.
  - **Run command:** `pnpm --filter web test -- lib/__tests__/onchain-view-model.test.ts lib/__tests__/onchain-chart-math.test.ts` followed by `pnpm --filter web exec tsc --noEmit --incremental false`
  - **Pass criteria:** All Vitest assertions pass and `tsc --noEmit` exits 0.
- **Verification Checklist:**
  - [ ] All pure math helpers tested in Vitest without jsdom Svelte mounts
  - [ ] Zero `@/*` imports in `web/lib/` island-shared modules
  - [ ] `fixtures.ts` updated and `tsc --noEmit` exits 0
  - [ ] `methodNote` / `METHOD_COPY` verified free of `FORBIDDEN_WORDS`

---

### RFC-003: Shared Hover Coordinator & Split-Engine Svelte Islands
- **Status:** ⏳ PLANNED
- **Dependencies:** RFC-002
- **Stage 0: Pre-Phase Research:**
  1. Read `web/islands/panel-sync.svelte.js`, `web/islands/entry.js`, `web/lib/island-loader.ts`, `web/islands/onchain-overlay.svelte`, `web/islands/onchain-panel.svelte`, `web/islands/comparison-lines.svelte`, and `web/islands/perp-pane.svelte`.
  2. **STOP** and verify LayerChart `2.5.0` `Axis`, `<Svg>`, `<Canvas>`, `clipChartGeometry`, `layoutEndLabels`, `createLiveProps`, and `panel-sync` compatibility for `/regime` and `/perp`.
- **Stage 1: Shared Hover Sync & In-Place Live Props (`web/islands/panel-sync.svelte.js`, `web/islands/entry.js`, `web/lib/island-loader.ts`):**
  1. Add `createHoverSync({ gridDates, onHover } = {})` to `web/islands/panel-sync.svelte.js` holding `$state({ hoverIndex: null })` and `setHover(index)` (clamped to `[0, gridDates.length - 1]` or `null`, invoking `onHover`).
  2. Enhance `createPanelSync({ gridDates, gridTimes, initialRange, hoverSync, onHover, onRangeChange })`:
     - When `hoverSync` is provided, expose reactive `hoverIndex` getter reading `hoverSync.state.hoverIndex` and delegate `setHover(index)` to `hoverSync.setHover(index)` without double-firing `onHover`, while keeping `from`/`to` range strictly independent per store instance.
     - When `hoverSync` is omitted, preserve exact existing behavior for `/regime` and `/perp`.
  3. In `web/islands/entry.js`, export `createHoverSync` and wrap `mountOnchainOverlay` & `mountOnchainPanel` with `createLiveProps` returning `.update(next)` so `hoveredChainId`, `showRaw`, and `logScale` changes update in-place without destroying/remounting `<Chart>`. Update `web/lib/island-loader.ts` signatures accordingly.
- **Stage 2: Comparison SVG Island (`web/islands/onchain-overlay.svelte`):**
  1. Migrate rendering from `<Canvas>` to LayerChart `2.5.0` `<Chart xNice={false} yNice={false}><Svg>` (reusing `clipChartGeometry`, `geometryPath`, `layoutEndLabels`, `shouldHandleWheel`, `wheelFactor`, `store.zoomBy`, `store.panBy`).
  2. Build `GeometryPoint[]` directly from `(gridDates, values, gapBefore)` instead of `normalizeChartPoints` (to break only on `gapBefore`), use log-safe positive `yDomain` instead of linear `paddedYDomain`, and render `<circle>` dots for isolated 1-point segments.
  3. Compute right-rail end-of-line labels (`layoutEndLabels`) from the last visible point of each active series (`label + formatted latest value`) and resize host height if packed labels exceed `height`. Explicitly style `<foreignObject>` `[data-chart-control]` rail buttons (`min-height: 0; background: var(--an-panel); color: var(--an-ink-1);`) for Paper/Dusk `contrast.spec.ts` compliance.
  4. When `logScale` is true, compute ticks via `computeSparseLogTicks(yDomain[0], yDomain[1], plotHeight, 26)` and pass `ticks={logTicks}` to `<Axis placement="left" ... />`.
  5. Implement hover spotlight: wrap each series in a `<g data-series-key={line.key} opacity={...}>` (or `stroke-opacity`) where hovering a hit-path (`stroke-width="10"`), right-rail label button, or receiving `hoveredChainId` highlights that chain (`strokeWidth: 3`, `opacity: 1`) and dims other chains (`opacity: 0.22`).
  6. Draw linked vertical crosshair line `data-testid="onchain-comparison-crosshair"` (`pointer-events="none"`) at `store.state.hoverIndex` only when `hoverIndex >= bounds.lo && hoverIndex <= bounds.hi`.
  7. Gate wheel zoom with `shouldHandleWheel(event)` (`ctrlKey || metaKey`) on a `{ passive: false }` listener calling `store.zoomBy(fraction, wheelFactor(e.deltaY))` with `fractionAt` subtracting `padding.left` over `plotWidth` (excluding `[data-chart-control], [data-chart-rail]`), support drag-pan (`panBy`) while zoomed, and double-click `reset()`.
- **Stage 3: Hybrid Per-Chain Panel Island (`web/islands/onchain-panel.svelte`):**
  1. Render LayerChart `2.5.0` `<Chart xNice={false} yNice={false}>` with `<Svg>` axes/grid BEFORE `<Canvas>` (preserving `[data-testid="onchain-chart-ethereum"] canvas` for `route-inventory.ts`, default `height = 220`), and a second `<Svg>` AFTER `<Canvas>` for overlays.
  2. Accept `chainId`, `ema7`, `showRaw = false`, `logScale = false`, `yCap = null`, `spikeDates = []` (updatable in-place via `.update(next)`).
  3. Render `EMA7` (thin muted line) + `EMA28` (2.2px chain color) + pre-launch `<Area>` + floor/ramp `<Points>`; render `Raw` daily `<Spline>`/`<Points>` only when `showRaw === true`.
  4. Compute `yDomain` via `computePanelYDomain({ visibleValues, yCap, logScale })` (filtering non-positive points when `logScale` is true and passing `computeSparseLogTicks` when `logScale` is true).
  5. In the post-`<Canvas>` `<Svg>` overlay (`pointer-events="none"` for crosshair):
     - Linked vertical crosshair `<line data-testid={`onchain-panel-${chainId}-crosshair`} ... />` rendered only when `hoverIndex >= bounds.lo && hoverIndex <= bounds.hi`.
     - Unclipped ceiling spike markers (`▲`) anchored downward from `y = yScale(yCap)` (or slight top headroom) for every point returned by `findVisibleCeilingSpikes(...)` (`data-testid="onchain-spike-marker"`, visible even when `showRaw === false`, with `<title>` showing exact date and raw value).
  6. Gate wheel zoom via `{ passive: false }` listener + `shouldHandleWheel(event)` calling `store.zoomBy(fraction, wheelFactor(e.deltaY))` with `fractionAt` subtracting `padding.left` over `plotWidth`, support drag-pan when zoomed, and double-click `reset()`.
- **Test Stage:**
  - **Command:** `pnpm --filter web build:islands; if ($LASTEXITCODE -eq 0) { pnpm --filter web exec tsc --noEmit --incremental false }; if ($LASTEXITCODE -eq 0) { pnpm --filter web test -- lib/__tests__/ components/regime/ components/perp/ }`
  - **Pass criteria:** `public/islands/spread-chart.js` and `public/islands/spread-chart.css` build cleanly (exit 0), `tsc` exits 0, and sibling island unit tests stay green.
- **Verification Checklist:**
  - [ ] `build:islands` exits 0 and updates `public/islands/spread-chart.js`
  - [ ] `createPanelSync` without `hoverSync` keeps `/regime` and `/perp` untouched
  - [ ] `tsc` and unit tests exit 0

---

### RFC-004: Quant Workbench React UI, CSS Module & Shared Provenance
- **Status:** ⏳ PLANNED
- **Dependencies:** RFC-003
- **Stage 0: Pre-Phase Research:**
  1. Read `web/components/bitcoin-context/BitcoinContext.module.css`, `web/app/globals.css` (lines 650–665, 1193–1295, 1453–1500), `web/app/onchain/page.tsx`, `web/components/onchain/OnchainDashboard.tsx`, `ComparisonOverlay.tsx`, `ComparisonReadout.tsx`, `ChainPanel.tsx`, `UnavailableChainCard.tsx`, `MetricSelector.tsx`, and `RangePicker.tsx`.
  2. **STOP** and verify CSS specificity with `globals.css:1267` `(0,4,1)` standalone button + `44px` min-height rules, `globals.css:1285` `section > strong`, `.chart-status__detail`, and confirm zero `FORBIDDEN_WORDS` in planned copy.
- **Stage 1: Dedicated CSS Module (`web/components/onchain/OnchainDashboard.module.css`):**
  1. Mirror `BitcoinContext.module.css` Paper/Dusk tokens (`--sh-0..3`, `--ink-1..3`, `--an-*`, `--control-rule`, `--sh-rule`, `--sev-*`, `--radius-md`, `--sp-*`).
  2. Define `:global(.app-main)` specificity overrides defeating `globals.css:1267` `(0,4,1)` standalone button + `44px` min-height rules where needed for compact pill/rail controls, while keeping toolbar/control touch targets consistent.
  3. Define `.workbench`, `.pageHead`, `.toolbar` (uniform control height parity), `.provenanceBar`, `.methodDrawer` (`<details>`), `.heroCard` (`overflow: visible`), `.cohortControls`, `.legendBar`, `.readoutGrid`, `.compTableWrap`, `.compTable`, `.panelsGrid` (`grid-template-columns: repeat(2, minmax(0, 1fr))` collapsing to `1fr` at `@media (max-width: 960px)`), `.chainCard` (`display: grid; grid-template-rows: subgrid; grid-row: span 4; row-gap: ...; overflow: visible;`, resetting `grid-template-rows: auto; grid-row: auto;` inside `@media (max-width: 960px)`), `.cardHeader`, `.cardNotices`, `.cardPlot`, `.cardFooter`, `.peakChip`, `.unavailableGrid`, and `.unavailableCard`.
  4. Include `@media (forced-colors: active)` and `@media (max-width: 760px)` responsive rules.
- **Stage 2: Workbench Shell, Shared Provenance & `rAF` Hover Sync (`web/app/onchain/page.tsx`, `web/components/onchain/OnchainDashboard.tsx`, `MetricSelector.tsx`, `RangePicker.tsx`):**
  1. Update `web/app/onchain/page.tsx` to wrap `<h1>` + `<FreshnessStrip domain="onchain" />` cleanly inside the workbench container (`main`).
  2. Clean conflicting inline layout styles from `MetricSelector.tsx` and `RangePicker.tsx` so `.toolbar` controls align cleanly.
  3. In `OnchainDashboard.tsx`:
     - Build `hoverSync` via `island.createHoverSync({ gridDates: data.grid_dates, onHover: scheduleHover })` where `scheduleHover` coalesces `setHoverIndex` with `requestAnimationFrame`, cancels any pending `rAF` on cleanup AND on `data.grid_dates` change, and resets `hoverIndex` to `null` when `data.grid_dates` changes.
     - Build `panelsSync` via `island.createPanelSync({ gridDates, gridTimes, initialRange, hoverSync })` and pass `hoverSync` + `chains` + `statisticalMethod` to `ComparisonOverlay`.
     - Add unified `.toolbar` holding `MetricSelector`, `RangePicker`, global `Show daily raw` toggle (`data-testid="onchain-global-raw-toggle"`), and global `Linear | Log` panel scale default (managing global defaults + per-panel overrides cleanly).
     - Render singular shared `.provenanceBar` (`data-testid="onchain-shared-provenance"`) showing `Source: growthepie · Method: ...` and keeping `<SourceAttributionFooter />` visible outside the collapsed drawer, plus collapsible `<details data-testid="onchain-provenance-drawer">` housing `onchain-method-note`.
- **Stage 3: Hero Comparison Card & Structured Readout (`ComparisonOverlay.tsx`, `ComparisonReadout.tsx`):**
  1. Specify full `ComparisonOverlayProps` (`comparison`, `chains`, `metric`, `range`, `hoverSync`, `statisticalMethod`, etc.) and clean inline layout styles.
  2. Add 3rd mode radio button `data-testid="onchain-comparison-mode-z"` with visible label `"180d Std-Dev (σ)"`, forcing `logScale` off & disabled when `mode !== "index"`.
  3. Add `All | Core | Late-start` cohort radio group (`onchain-cohort-all`, `onchain-cohort-core`, `onchain-cohort-late`), clearing `soloId` whenever cohort changes.
  4. Render interactive per-chain visibility pills (`<button type="button" aria-pressed ...>` `onchain-toggle-{id}` with `onFocus`/`onBlur`/`Escape` handlers) and one-click `Solo` button (`onchain-solo-{id}`), dimming non-active legend pills and passing filtered `overlayLines` + `hoveredChainId` to `mountOnchainOverlay` (updating in-place via `.update(next)`).
  5. Render `ComparisonReadout` as a structured `<dl>` grid (`readoutGrid`) reflecting only active/visible series (or all when none filtered).
  6. Upgrade `onchain-comparison-table` into styled `.compTable` showing `Chain`, `Rebased on`, `Latest index`, `Latest % above low`, and `Latest 180d Std-Dev (σ)`.
- **Stage 4: Aligned Subgrid Chain Cards & Unavailable Cards (`ChainPanel.tsx`, `UnavailableChainCard.tsx`):**
  1. In `ChainPanel.tsx`'s `<section className={styles.chainCard}>`, render **exactly 4 permanent direct-child wrappers**: `.cardHeader`, `.cardNotices`, `.cardPlot`, `.cardFooter`. Place all conditional badges/notes (`FloorRampStateLabel`, stale badge, `RedistributionBadge`, `LimitedHistoryFlag`, `Peak`, `CrossCheckNote`) inside `.cardNotices` or `.cardFooter` so `subgrid` 4-row alignment never shifts.
  2. Use `<h3>` for chain title (`ChainTitle`) and update `UnavailableChainCard.tsx` to use `<h3>` + `.unavailableCard` (escaping `globals.css:1285` `section > strong`).
  3. Remove `<SourceMethodBadge />` per-card boilerplate.
  4. Add per-card `Linear | Log` toggle (`onchain-panel-${chain.id}-scale-linear`, `onchain-panel-${chain.id}-scale-log`) and `Raw` toggle (`onchain-panel-${chain.id}-raw-toggle`, synced with global default unless locally overridden), exposing `data-show-raw` and `data-scale` DOM attributes on the card/chart container and updating the mounted island in-place via `.update(next)`.
  5. Add `Peak` / spike disclosure chip (`data-testid={`onchain-panel-${chain.id}-peak`}`) inside `.cardFooter` / `.cardNotices` when `model.peakValue !== null && model.peakDate !== null` (showing `"Peak {formatCount(model.peakValue)} on {model.peakDate}"` plus `" · Capped at {formatCount(model.yCap)}"` when `model.yCap !== null`).
  6. Keep `<ChartStatus />` and pre-launch legend item inside the permanent wrappers.
- **Test Stage:**
  - **Test files:** `web/components/onchain/__tests__/OnchainDashboard.test.tsx`, `ComparisonOverlay.test.tsx`, `web/lib/__tests__/freshness-coverage-guard.test.ts` (`fixtures.ts` already updated in RFC-002).
  - **What to verify in unit tests:** `loadIslands` spy assertions verifying `.update(next)` is called on `showRaw`/`logScale`/`hoveredChainId` updates, shared provenance + visible `SourceAttributionFooter`, `Peak` chip, `rAF` hover readout & cancellation, `180d Std-Dev (σ)` mode, cohort + `soloId` reset, `NormalisedOnly` `@ts-expect-error`.
  - **Run command:** `pnpm --filter web build:islands; if ($LASTEXITCODE -eq 0) { pnpm --filter web test }; if ($LASTEXITCODE -eq 0) { pnpm --filter web exec tsc --noEmit --incremental false }; if ($LASTEXITCODE -eq 0) { pnpm --filter web build }`
  - **Pass criteria:** Full Vitest suite (including `freshness-coverage-guard.test.ts`), `tsc --noEmit`, `build:islands`, and `next build` all exit 0.
- **Verification Checklist:**
  - [ ] Zero `"score"` / `"rank"` or other `FORBIDDEN_WORDS` in `/onchain` components
  - [ ] `<FreshnessStrip domain="onchain" />` and `<ChartStatus />` coverage guards pass
  - [ ] `NormalisedOnly` `@ts-expect-error` compile-time guard passes
  - [ ] `pnpm --filter web build` exits 0

---

### RFC-005: Standard Offline E2E Wiring, Verification & Live-Cache Visual Probe
- **Status:** ⏳ PLANNED
- **Dependencies:** RFC-004
- **Stage 0: Pre-Phase Research:**
  1. Read `web/e2e/onchain.spec.ts`, `web/e2e/fixture-config.ts`, `web/e2e/offline-fixture.ts`, `web/e2e/freshness-all-pages.spec.ts`, `web/e2e/contrast.spec.ts`, `web/playwright.config.ts`, and `api/tests/comparison_e2e.py`.
  2. **STOP** and verify Playwright Chromium path / env variables (`Remove-Item Env:SCREENER_DATA_ROOT -ErrorAction SilentlyContinue`, `COMPARISON_E2E=1`, `SCREENER_REFRESH_WORKER=0`, `UV_FROZEN=1`).
- **Stage 1: E2E Wiring & Updated Workbench Specs (`web/e2e/onchain.spec.ts`, `web/playwright.config.ts`, `api/tests/comparison_e2e.py`):**
  1. Confirm `api/tests/comparison_e2e.py::serve()` patches `api.analytics.onchain.response._utcnow` to `E2E_EPOCH` for deterministic Test 11 stale checks.
  2. Update `web/e2e/onchain.spec.ts` to import `{ expect, test } from "./offline-fixture"` and `{ readFixtureManifest } from "./fixture-config"`.
  3. Update **both** Test 2 (`:101`) AND Test 10 (`:200`) to assert singular `onchain-shared-provenance` + `onchain-provenance-drawer` and zero `onchain-panel-*-source` duplication; update Test 1 / Test 13 for drawer visibility and attribution links (`SourceAttributionFooter` visible on `.provenanceBar`, `onchain-method-note` inside expandable drawer).
  4. Add E2E tests covering:
     - **Layout & Subgrid Alignment (`AC-1`):** At `1280x900`, verify `onchain-panels` renders 2 columns and pairs in each row share the same `onchain-chart-{id}` `boundingBox().y` (`Math.abs(yA - yB) <= 2`), plot height `~220px`, and uniform toolbar control heights.
     - **Cohort, Toggle, Solo, Axis Rescaling & Empty Selection (`AC-2`):** Click `onchain-cohort-core` (excludes `robinhood`), `onchain-cohort-late` (only `robinhood`), `onchain-cohort-all`, toggle chain pills (including all hidden -> empty selection state), click `Solo` (`onchain-solo-ethereum`), verify legend/chart state and visible y-axis domain rescale to active series only.
     - **Sparse Log Ticks (`AC-3`):** Inspect `[data-testid="onchain-comparison-chart"] svg` left-axis tick `<text>` bounding boxes and assert zero vertical overlap (`next.y >= prev.y + prev.height - 1` or `>= 20px` center distance).
     - **Hover Spotlight & End Labels (`AC-4`):** Hover a comparison curve/rail label and assert right-rail labels are visible without overlapping and `[data-series-key]` non-hovered line opacity dims (`< 0.5`) while hovered stays `1`.
     - **3rd Comparison Mode (`AC-5`):** Click `onchain-comparison-mode-z` (`"180d Std-Dev (σ)"`), verify `data-mode="z"`, `data-log-scale="false"`, log toggle disabled, and `"σ"` values in legend/readout.
     - **Trend-First Layers & Log/Linear Panel Toggle (`AC-6`, `AC-9`):** Verify `Raw` defaults off (`aria-pressed="false"`), toggle `onchain-panel-ethereum-raw-toggle` on/off (`data-show-raw`), toggle `onchain-panel-ethereum-scale-log` -> `linear` (`data-scale`).
     - **Spike Bounds, Ceiling Markers & Peak Disclosure (`AC-7`):** On seeded `base` spike (`facts.spike`), verify `onchain-chart-base` renders `onchain-spike-marker` (`▲`) even with `Raw` hidden, and `onchain-panel-base-peak` discloses `1.5M` on `2026-01-15`.
     - **Linked Crosshair (`AC-10`):** Move pointer over `onchain-comparison-chart` -> verify `onchain-comparison-crosshair` and `onchain-panel-ethereum-crosshair` appear and `onchain-comparison-readout` + `onchain-panel-ethereum-readout` + `onchain-panel-base-readout` update to the exact same hovered date; repeat starting from `onchain-chart-ethereum`.
     - **Independent Zoom, Drag-Pan, Double-Click Reset & Modifier Wheel (`AC-11`):** Plain `mouse.wheel` over `onchain-comparison-chart` scrolls `window.scrollY > 0` without mutating `data-visible-range`; `Control`+`wheel` zooms `onchain-comparison-chart` while leaving `onchain-chart-ethereum` `data-visible-range` unchanged; drag-pan shifts visible range and double-click resets it; `Control`+`wheel` over `onchain-chart-ethereum` updates all `onchain-chart-*` ranges without changing `onchain-comparison-chart`.
     - **`FORBIDDEN_WORDS` Guard (`AC-13`):** Assert zero forbidden words (`score`, `rank`, etc.) in `main` visible text outside `[data-source-text]`.
  5. Add `"onchain.spec.ts"` to `web/playwright.config.ts` `testMatch` (`!D18` list).
- **Test Stage (Full Verification Suite):**
  1. Backend full suite: `$env:UV_FROZEN="1"; uv run --project api python -m pytest api/ -q`
  2. Island build + Typecheck + Vitest: `pnpm --filter web build:islands; if ($LASTEXITCODE -eq 0) { pnpm --filter web exec tsc --noEmit --incremental false }; if ($LASTEXITCODE -eq 0) { pnpm --filter web test }`
  3. Targeted Playwright E2E: `Remove-Item Env:SCREENER_DATA_ROOT -ErrorAction SilentlyContinue; Push-Location web; $env:COMPARISON_E2E="1"; $env:SCREENER_REFRESH_WORKER="0"; pnpm test:e2e -- e2e/onchain.spec.ts e2e/freshness-all-pages.spec.ts e2e/contrast.spec.ts; Pop-Location`
  4. Full standard Playwright E2E suite: `Remove-Item Env:SCREENER_DATA_ROOT -ErrorAction SilentlyContinue; Push-Location web; $env:COMPARISON_E2E="1"; $env:SCREENER_REFRESH_WORKER="0"; pnpm test:e2e; Pop-Location`
  5. Live-cache visual Agent-Probe (`AC-15`): inspect `/onchain` against real cached data (`SCREENER_DATA_ROOT`) in Paper and Dusk palettes, verifying Core vs. Late-start legibility, spike-capped panels, sparse log ticks, and visual breathing room.
- **Verification Checklist:**
  - [ ] `onchain.spec.ts`, `freshness-all-pages.spec.ts`, and `contrast.spec.ts` pass 100%
  - [ ] Standard `COMPARISON_E2E=1` suite passes including `onchain.spec.ts`
  - [ ] Full pytest, vitest, `tsc`, and `build:islands` pass
  - [ ] Live-cache visual probe (`AC-15`) confirmed by user

---

## Rules (Project Standards)

- Follow `process/context/all-context.md`, `process/context/architecture.md`, `process/context/operating-instructions.md`, and `process/context/tests/all-tests.md`.
- Keep all mathematical calculations in Python (`api/analytics/onchain/`); TypeScript only formats, clamps domains, computes tick positions, and renders.
- Never bypass `isolated_cache` in tests or run destructive cache seeders against real user `SCREENER_DATA_ROOT`.
- Never commit or push directly to `main`; reconcile/fast-forward `main` preserving existing dirty/untracked files or branch cleanly onto `claude/onchain-quant-workbench`, keeping unrelated dirty files out of commits, and open a PR under `operating-instructions.md` standing gates.
- Always run `pnpm --filter web build:islands` before `tsc`, `next build`, or Playwright E2E after editing any Svelte island or shared module imported by islands.
- Always clear ambient `SCREENER_DATA_ROOT` (`Remove-Item Env:SCREENER_DATA_ROOT -ErrorAction SilentlyContinue`) and invoke Playwright via `Push-Location web; pnpm test:e2e -- ...; Pop-Location` (never bare `pnpm exec playwright test`) so `test-e2e.mjs` strips ambient `D18_E2E`.

---

## Change Management

If scope or design assumptions shift during EXECUTE (for instance, LayerChart SVG axis tick clipping or Playwright subgrid measurement variance):
1. Pause implementation at the failing RFC boundary.
2. Log the finding in the RFC's execution report inside `process/features/onchain-activity/active/onchain-quant-workbench_07-12-26/`.
3. If the change alters Public Contracts, `FORBIDDEN_WORDS` compliance, or `detect_floor_ramp` behavior, update this plan and re-run `validate-plan-artifact.mjs` before resuming.

---

## Resume and Execution Handoff

1. **Selected plan file path:** `process/features/onchain-activity/active/onchain-quant-workbench_07-12-26/onchain-quant-workbench_PLAN_07-12-26.md`
2. **Last completed phase or step:** `VALIDATE` completed (V1–V7 complete; all 9 CONCERN mitigations folded into plan; user accepted at V5 gate on `2026-12-07`).
3. **Validate-contract status:** `CONDITIONAL (written 2026-12-07, generated-by: outer-pvl, accepted by user at V5)`
4. **Supporting context files loaded:** `process/context/all-context.md`, `process/context/operating-instructions.md`, `process/context/tests/all-tests.md`, `process/context/current-state.md`, `process/context/architecture.md`, `process/development-protocols/plan-lifecycle.md`, `process/features/onchain-activity/active/onchain-quant-workbench_07-12-26/onchain-quant-workbench_SPEC_07-12-26.md`.
5. **Next step for a fresh agent picking up mid-execution:** Reconcile/fast-forward `main` (preserving dirty/untracked files) and create branch `claude/onchain-quant-workbench`, then enter `ENTER EXECUTE MODE` starting at `RFC-001`.

**Next Instruction (RIPER-5 / Cursor Plan):** Plan is **VALIDATED (`Gate: CONDITIONAL`, user-accepted at V5)**. Issue **`ENTER EXECUTE MODE`** to spawn `vc-execute-agent` (opus, sequential `RFC-001` -> `RFC-005`) on branch `claude/onchain-quant-workbench`, followed by independent `vc-tester` EVL verification and `AC-15` live-cache probe.

---

## Validate Contract

Status: CONDITIONAL
Date: 07-12-26
date: 2026-12-07
generated-by: outer-pvl
Parallel strategy: sequential
Rationale: 4/7 signals (S1 Multi-package api/+web/, S2 Public API & TS contracts, S6 High-risk RT4 shared API/island/E2E contracts, S7 ~36 files); shared-file coupling across sequential backend -> view-model -> Svelte islands -> React UI -> Playwright E2E pipeline makes 1 sequential vc-execute-agent (opus) + 1 independent vc-tester (sonnet) optimal.

### Test gates

| criterion id | behavior | strategy | proving test | gap-resolution |
|---|---|---|---|---|
| AC-1 | Unified Quant Workbench layout, equal-height toolbar controls, collapsible drawer, hero comparison readout/table, 2-column CSS `subgrid` chain cards (`~220px` plot height, horizontal row alignment), Paper/Dusk contrast | Hybrid | `Remove-Item Env:SCREENER_DATA_ROOT -ErrorAction SilentlyContinue; Push-Location web; $env:COMPARISON_E2E="1"; $env:SCREENER_REFRESH_WORKER="0"; pnpm test:e2e -- e2e/onchain.spec.ts e2e/contrast.spec.ts; Pop-Location` + AC-15 Agent-Probe | B |
| AC-2 | Comparison series toggles, one-click `Solo` isolation, `All \| Core \| Late-start` cohort filter rescaling visible y-axis to active lines & empty-selection handling | Fully-Automated | `pnpm --filter web test -- lib/__tests__/onchain-chart-math.test.ts components/onchain/__tests__/ComparisonOverlay.test.tsx` + `onchain.spec.ts` | B |
| AC-3 | Sparse `1-2-5` / power-of-10 logarithmic ticks (`>= 26px` vertical separation, two-pass power-of-10 priority for `>100x` spans, `<10x` sub-decade fallback) with non-overlapping labels | Hybrid | `pnpm --filter web test -- lib/__tests__/onchain-chart-math.test.ts` + `onchain.spec.ts` SVG axis tick bounding-box check + AC-15 Agent-Probe | B |
| AC-4 | Hover spotlight dimming non-hovered lines (`data-series-key` opacity) and non-colliding right-rail end-of-line labels packed via `layoutEndLabels` | Fully-Automated | `Push-Location web; $env:COMPARISON_E2E="1"; $env:SCREENER_REFRESH_WORKER="0"; pnpm test:e2e -- e2e/onchain.spec.ts; Pop-Location` (`AC-4` spotlight + right-rail overlap check) | B |
| AC-5 | Additive 3rd server-computed comparison mode (`"180d Std-Dev (σ)"`, `rolling_z_values`, `statistical_method: "rolling-180d-z-ema28"`, linear-only, constant-tail/non-finite safe) with raw fields omitted | Fully-Automated | `$env:UV_FROZEN="1"; uv run --project api python -m pytest api/tests/analytics/onchain/test_comparison.py api/tests/routers/test_onchain_activity_router.py -q` + `ComparisonOverlay.test.tsx` + `onchain.spec.ts` | B |
| AC-6 | Per-chain trend-first layer defaults (`EMA7` + `EMA28`) with daily `Raw` toggleable per panel (`data-show-raw`) and globally without browser recomputation | Fully-Automated | `pnpm --filter web test -- components/onchain/__tests__/OnchainDashboard.test.tsx` + `onchain.spec.ts` (`AC-6` raw toggle + `loadIslands` spy) | B |
| AC-7 | Server-computed spike-aware bounds (`y_cap`, `peak_value`, `peak_date`, `spike_dates`), SVG ceiling spike markers (`▲`) at `y = y_cap` even with `Raw` hidden, and true unclipped peak readout chip | Fully-Automated | `$env:UV_FROZEN="1"; uv run --project api python -m pytest api/tests/analytics/onchain/test_growth.py api/tests/scripts/test_seed_onchain_fixture.py -q` + `onchain-chart-math.test.ts` + `onchain.spec.ts` | B |
| AC-8 | Existing `detect_floor_ramp` math, 194-day gate, `post_launch` exclusion, and `TestRealDataRegression` pinned ETH/Arbitrum/Base dates unchanged | Fully-Automated | `$env:UV_FROZEN="1"; uv run --project api python -m pytest api/tests/analytics/onchain/test_growth.py api/tests/scripts/test_seed_onchain_fixture.py -q` | A |
| AC-9 | Per-chain `Linear \| Log` vertical scale toggle (`data-scale`) with safe positive filtering in Log mode | Fully-Automated | `pnpm --filter web test -- lib/__tests__/onchain-chart-math.test.ts` + `onchain.spec.ts` (`AC-9` linear/log toggle) | B |
| AC-10 | Linked vertical crosshair and synchronized date readouts across Comparison and all live per-chain panels via shared `hoverSync` | Fully-Automated | `Push-Location web; $env:COMPARISON_E2E="1"; $env:SCREENER_REFRESH_WORKER="0"; pnpm test:e2e -- e2e/onchain.spec.ts; Pop-Location` (`AC-10` bidirectional crosshair sync) | B |
| AC-11 | Independent Comparison vs. Per-Chain Panel zoom scopes, drag-pan when zoomed, double-click reset, and `Ctrl`/`Cmd`-wheel zoom gating so plain wheel scrolls the page | Fully-Automated | `Push-Location web; $env:COMPARISON_E2E="1"; $env:SCREENER_REFRESH_WORKER="0"; pnpm test:e2e -- e2e/onchain.spec.ts; Pop-Location` (`AC-11` zoom/pan/reset/wheel) | B |
| AC-12 | Singular shared provenance bar (with visible `SourceAttributionFooter`) + collapsible drawer and exception-only per-card badges (L2BEAT, stale with `_utcnow` pinned, limited-history, non-redistributable, floor/ramp) | Fully-Automated | `pnpm --filter web test -- components/onchain/__tests__/OnchainDashboard.test.tsx` + `onchain.spec.ts` (Tests 1, 2, 10, 11, 13) | B |
| AC-13 | Pre-launch shading, `gap_before` line breaks, stale warnings, unavailable non-zero cards, unchanged `/api/onchain/*` routes, `<FreshnessStrip domain="onchain" />`, `<ChartStatus />`, WCAG 4.5:1 contrast, and zero `FORBIDDEN_WORDS` | Fully-Automated | `$env:UV_FROZEN="1"; uv run --project api python -m pytest api/tests/routers/test_onchain_activity_router.py api/tests/routers/test_uniform_chart_health.py api/tests/tooling_guards/test_freshness_coverage_guards.py -q` + `pnpm --filter web test` + `onchain.spec.ts`, `freshness-all-pages.spec.ts`, `contrast.spec.ts` | B |
| AC-14 | `web/e2e/onchain.spec.ts` wired to `./offline-fixture` + `readFixtureManifest()` and executed in standard `web/playwright.config.ts` `testMatch` | Fully-Automated | `Remove-Item Env:SCREENER_DATA_ROOT -ErrorAction SilentlyContinue; Push-Location web; $env:COMPARISON_E2E="1"; $env:SCREENER_REFRESH_WORKER="0"; pnpm test:e2e; Pop-Location` | B |
| AC-15 | Live-cache visual inspection on real home-PC data confirming Core vs. Late-start clarity, spike-capped legibility, sparse log ticks, and visual breathing room in Paper & Dusk | Agent-Probe | Manual/Agent-Probe visual walkthrough against real `SCREENER_DATA_ROOT` cached data at `http://100.112.66.11:3000/onchain` (or local dev server) in Paper & Dusk | A |

```text
Failing stub:
test("should toggle chains, solo a chain, and filter Core vs Late-start cohorts while rescaling the y-axis to active lines", () => {
  throw new Error("NOT IMPLEMENTED — TDD stub for: Comparison series toggles, one-click Solo isolation, All | Core | Late-start cohort filter rescaling visible y-axis to active lines & empty-selection handling")
})
Failing stub:
test("should dim non-hovered comparison lines via data-series-key opacity and pack right-rail end labels without overlap", () => {
  throw new Error("NOT IMPLEMENTED — TDD stub for: Hover spotlight dimming non-hovered lines (data-series-key opacity) and non-colliding right-rail end-of-line labels packed via layoutEndLabels")
})
Failing stub:
test("should compute rolling 180d Z-score with std<=1e-12 -> 0.0, strip non-finite values, omit raw fields, and disable log scale in 180d Std-Dev (σ) mode", () => {
  throw new Error("NOT IMPLEMENTED — TDD stub for: Additive 3rd server-computed comparison mode (180d Std-Dev (σ), rolling_z_values, statistical_method: rolling-180d-z-ema28, linear-only, constant-tail/non-finite safe) with raw fields omitted")
})
Failing stub:
test("should default per-chain panels to EMA7 + EMA28 with Raw off and toggle Raw per-panel and globally via in-place island updates", () => {
  throw new Error("NOT IMPLEMENTED — TDD stub for: Per-chain trend-first layer defaults (EMA7 + EMA28) with daily Raw toggleable per panel (data-show-raw) and globally without browser recomputation")
})
Failing stub:
test("should compute spike bounds in Python, render ceiling spike markers (▲) at y_cap with Raw hidden, and disclose true peak date and value", () => {
  throw new Error("NOT IMPLEMENTED — TDD stub for: Server-computed spike-aware bounds (y_cap, peak_value, peak_date, spike_dates), SVG ceiling spike markers (▲) at y = y_cap even with Raw hidden, and true unclipped peak readout chip")
})
Failing stub:
test("should preserve detect_floor_ramp 194-day gate, post_launch exclusion, and TestRealDataRegression pinned dates unchanged", () => {
  throw new Error("NOT IMPLEMENTED — TDD stub for: Existing detect_floor_ramp math, 194-day gate, post_launch exclusion, and TestRealDataRegression pinned ETH/Arbitrum/Base dates unchanged")
})
Failing stub:
test("should toggle per-chain panels between Linear and Log scales while safely filtering non-positive values", () => {
  throw new Error("NOT IMPLEMENTED — TDD stub for: Per-chain Linear | Log vertical scale toggle (data-scale) with safe positive filtering in Log mode")
})
Failing stub:
test("should synchronize vertical crosshairs and date readouts bidirectionally across Comparison and all live per-chain panels", () => {
  throw new Error("NOT IMPLEMENTED — TDD stub for: Linked vertical crosshair and synchronized date readouts across Comparison and all live per-chain panels via shared hoverSync")
})
Failing stub:
test("should keep Comparison and panel zoom scopes independent, support drag-pan and double-click reset, and gate wheel zoom on Ctrl/Cmd", () => {
  throw new Error("NOT IMPLEMENTED — TDD stub for: Independent Comparison vs. Per-Chain Panel zoom scopes, drag-pan when zoomed, double-click reset, and Ctrl/Cmd-wheel zoom gating so plain wheel scrolls the page")
})
Failing stub:
test("should render singular shared provenance bar with visible attribution footer, collapsible method drawer, and exception-only card badges", () => {
  throw new Error("NOT IMPLEMENTED — TDD stub for: Singular shared provenance bar (with visible SourceAttributionFooter) + collapsible drawer and exception-only per-card badges (L2BEAT, stale with _utcnow pinned, limited-history, non-redistributable, floor/ramp)")
})
Failing stub:
test("should preserve pre-launch shading, gap_before breaks, stale/unavailable cards, /api/onchain/* routes, FreshnessStrip, ChartStatus, contrast, and zero FORBIDDEN_WORDS", () => {
  throw new Error("NOT IMPLEMENTED — TDD stub for: Pre-launch shading, gap_before line breaks, stale warnings, unavailable non-zero cards, unchanged /api/onchain/* routes, FreshnessStrip, ChartStatus, WCAG 4.5:1 contrast, and zero FORBIDDEN_WORDS")
})
Failing stub:
test("should run onchain.spec.ts inside the standard COMPARISON_E2E=1 offline fixture runner via readFixtureManifest()", () => {
  throw new Error("NOT IMPLEMENTED — TDD stub for: web/e2e/onchain.spec.ts wired to ./offline-fixture + readFixtureManifest() and executed in standard web/playwright.config.ts testMatch")
})
```

Legacy line form:
- backend: Fully-automated: `$env:UV_FROZEN="1"; uv run --project api python -m pytest api/ -q`
- frontend-unit-and-build: Fully-automated: `pnpm --filter web build:islands; if ($LASTEXITCODE -eq 0) { pnpm --filter web exec tsc --noEmit --incremental false }; if ($LASTEXITCODE -eq 0) { pnpm --filter web test }; if ($LASTEXITCODE -eq 0) { pnpm --filter web build }`
- e2e-offline: Hybrid: `Remove-Item Env:SCREENER_DATA_ROOT -ErrorAction SilentlyContinue; Push-Location web; $env:COMPARISON_E2E="1"; $env:SCREENER_REFRESH_WORKER="0"; pnpm test:e2e; Pop-Location` — precondition: Playwright Chromium available & isolated `E2E_CACHE_ROOT`
- live-cache-probe: Agent-probe: Visual walkthrough of `/onchain` against real `SCREENER_DATA_ROOT` cached data in Paper & Dusk palettes (`AC-15`)

Dimension findings:
- Infra fit: CONCERN — Reconcile/fast-forward `main` preserving dirty/untracked files before branching `claude/onchain-quant-workbench`, clear ambient `SCREENER_DATA_ROOT` and invoke `Push-Location web; pnpm test:e2e -- ...; Pop-Location` for E2E, and prohibit `@/*` aliases in `web/lib/onchain-chart-math.ts` (`vite.islands.config.mjs`); all folded into plan.
- Test coverage: CONCERN — Moved `fixtures.ts` update into `RFC-002`, patched `_utcnow` in `api/tests/comparison_e2e.py::serve()`, added `peak_value_tx` / `ONCHAIN_TX_SCALE` assertions, constant-tail/non-finite tests, `FORBIDDEN_WORDS` unit check, `loadIslands` `.update()` spy test, and `onchain.spec.ts` Test 2 + Test 10 + `AC-2`/`AC-4`/`AC-11` assertions; all folded into plan.
- Breaking changes: CONCERN — Preserved `Test 1` `methodNote` substrings, kept `SourceAttributionFooter` visible on `.provenanceBar`, enforced 4 permanent direct-child wrappers in `ChainPanel.tsx` for CSS `subgrid`, updated `UnavailableChainCard.tsx` (`<h3>` + `.unavailableCard`), and added `.update(next)` in-place prop sync for `mountOnchainOverlay`/`mountOnchainPanel`; all folded into plan.
- Security surface: CONCERN — Added `math.isfinite` non-finite stripping in `_round`/`_clean`/`compute_spike_bounds` and `std <= 1e-12 -> 0.0` in `rolling_z_score` plus `FORBIDDEN_WORDS` unit guard; raw counts remain excluded from `ComparisonSeries` / `ComparisonSeriesModel` and zero live calls in tests.
- RFC-001 feasibility: CONCERN — Added `Field` import in `api/models/onchain_activity.py`, in-place `"2026-01-15"` replacement keeping `len(pts) == 1140` in `seed_e2e_cache.py`, `math.isfinite` & `std <= 1e-12` guards, and `_utcnow` patch in `comparison_e2e.py`; folded into RFC-001.
- RFC-002 feasibility: CONCERN — Moved `fixtures.ts` to RFC-002, prohibited `@/*` runtime imports, hardened `computeSparseLogTicks` (guards, `<10x` fallback, two-pass `>100x`), `computePanelYDomain` (flat `min === max`, `yCap <= 0` in log, `yCap < min` inversion, `hi >= yCap`), `findVisibleCeilingSpikes` union, and `filterCohortAndSelection` edge cases; folded into RFC-002.
- RFC-003 feasibility: CONCERN — Added LayerChart `2.5.0` `xNice={false} yNice={false}`, `store.zoomBy` + `{ passive: false }` wheel + `fractionAt`, direct `(gridDates, values, gapBefore)` `GeometryPoint[]` + `<circle>` 1-point dots, `<Svg>` -> `<Canvas>` -> `<Svg>` layer ordering, `createLiveProps` `.update(next)`, and `[data-series-key]` spotlight; folded into RFC-003.
- RFC-004 feasibility: CONCERN — Enforced 4 permanent direct-child wrappers in `ChainPanel.tsx`, `:global(.app-main)` specificity overrides for `globals.css:1267` & `<foreignObject>` `[data-chart-control]` contrast styling, `UnavailableChainCard.tsx` `<h3>`, full prop contracts + `rAF` cleanup on `gridDates` change, and visible `SourceAttributionFooter`; folded into RFC-004.
- RFC-005 feasibility: CONCERN — Added `comparison_e2e.py::_utcnow` patch, updated both Test 2 & Test 10 + Test 1/Test 13 + `AC-2`/`AC-4`/`AC-11` specs, cleared `SCREENER_DATA_ROOT`, and mandated `pnpm test:e2e` via `Push-Location web`; folded into RFC-005.

Open gaps:
- Live-cache visual inspection (`AC-15`): Agent-Probe on real home-PC cached data (`SCREENER_DATA_ROOT`) in Paper & Dusk palettes cannot be executed inside offline CI; executed manually/via Agent-Probe in `RFC-005`.
- Out-of-scope residuals (per locked SPEC `Out Of Scope`): `new_addresses` metric and additional chains (`solana`, `bnb`, `tron`) remain explicitly out of scope and untouched.

What This Coverage Does NOT Prove:
- AC-1 / AC-3 / AC-15: Automated Playwright DOM geometry and `contrast.spec.ts` do not prove subjective pattern clarity or visual breathing room on real multi-year non-synthetic chain history in Paper & Dusk; that relies on the `AC-15` live-cache Agent-Probe.
- AC-2 / AC-4 / AC-10 / AC-11: Seeded fixture E2E exercises deterministic synthetic trajectories (`ethereum`, `arbitrum`, `base`, `optimism`, `robinhood`) and synthetic `base` spike, not arbitrary live upstream anomalies or real multi-decade browser scroll/zoom performance outside the fixture window.
- AC-5 / AC-7 / AC-8: Offline unit and router tests prove mathematical formulas, non-finite/constant-tail JSON safety, and pinned `TestRealDataRegression` dates against fixtures, not future upstream growthepie/L2BEAT schema shifts.
- AC-6 / AC-9 / AC-12 / AC-13 / AC-14: Vitest + `test-e2e.mjs` offline suite uses `E2E_EPOCH` clock freezing and `SCREENER_REFRESH_WORKER=0`; it does not prove live background refresh supervisor scheduling or real-time upstream ingestion latency.

Gate: CONDITIONAL
Accepted by: user ("accept" at V5 gate on 2026-12-07 — all 9 CONCERN mitigations folded into plan)

---

## Autonomous Goal Block

```text
SESSION GOAL: Deliver /onchain Quant Workbench & Chart Redesign (AC-1..AC-15) across 5 sequential RFCs (RFC-001..RFC-005) on branch claude/onchain-quant-workbench.
PLAN: C:\Users\jamir\documents\my_site\process\features\onchain-activity\active\onchain-quant-workbench_07-12-26\onchain-quant-workbench_PLAN_07-12-26.md
SPEC: C:\Users\jamir\documents\my_site\process\features\onchain-activity\active\onchain-quant-workbench_07-12-26\onchain-quant-workbench_SPEC_07-12-26.md
CHARTER: Single integrated COMPLEX plan (RFC-001 backend spike bounds & rolling 180d Z-score + seeded spike -> RFC-002 TS contracts, fixtures & pure chart-math -> RFC-003 shared hover sync & split-engine Svelte islands -> RFC-004 Quant Workbench UI, CSS subgrid & shared provenance -> RFC-005 offline E2E wiring, contrast/freshness gates & AC-15 live-cache probe).
AUTONOMY RULES: Execute RFC-001 -> RFC-005 sequentially with 1 vc-execute-agent (opus); reconcile/fast-forward main preserving dirty/untracked files and branch onto claude/onchain-quant-workbench before RFC-001; never use @/* aliases in web/lib/onchain-chart-math.ts; always run pnpm --filter web build:islands before tsc/next build/E2E after island or shared-lib edits; clear ambient SCREENER_DATA_ROOT and use Push-Location web; pnpm test:e2e -- ...; Pop-Location for Playwright; follow Pre-Phase Research STOP rules when interactive.
HARD STOPS: No source/test edits before explicit ENTER EXECUTE MODE; never push directly to main or force-push; never mutate live SCREENER_DATA_ROOT; never modify detect_floor_ramp, post_launch, MIN_HISTORY_DAYS=194, or /api/onchain/* route paths; never emit FORBIDDEN_WORDS in visible UI text; stop and report on any unresolvable gate failure.
NEXT PHASE: EXECUTE (awaiting explicit user "ENTER EXECUTE MODE") -> independent vc-tester EVL -> AC-15 live-cache probe -> UPDATE PROCESS.
VALIDATE CONTRACT: CONDITIONAL (07-12-26, outer-pvl, sequential, 9 CONCERN mitigations folded into plan, user accepted at V5 on 2026-12-07). Gates: pytest, build:islands, tsc, vitest, next build, Playwright E2E (onchain + freshness + contrast), AC-15 live-cache Agent-Probe.
EXECUTE START COMMAND: ENTER EXECUTE MODE
```
