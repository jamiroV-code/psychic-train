# Closeout Packet — `/onchain` Quant Workbench & Chart Redesign (`onchain-quant-workbench`)

**Date:** 2026-12-07  
**Branch:** `claude/onchain-quant-workbench` (branched from `main` `e3bb7148`)  
**Commits:** `6cc0cd013f308eeb5b6573f29581443dd2e489dd` (35 files, RFC-001..005) + `85695342d01ab288633d910958197f0b4926b82d` (`fix(onchain): out-specify globals.css button rules in overlay island`)  
**TL;DR:** `/onchain` Quant Workbench & Chart Redesign (`AC-1`..`AC-15`) is implemented, independently EVL-verified (`vc-tester` + code review fix `85695342`), live-deployed (`http://100.112.66.11:3000/onchain` HTTP 200), and archived to `completed/` with documented out-of-scope / Windows tooling residuals (`WITH_GAPS`).

---

## 1. Selected Plan Path

- `process/features/onchain-activity/completed/onchain-quant-workbench_07-12-26/onchain-quant-workbench_PLAN_07-12-26.md` (archived from `process/features/onchain-activity/active/onchain-quant-workbench_07-12-26/onchain-quant-workbench_PLAN_07-12-26.md`)
- Locked SPEC: `process/features/onchain-activity/completed/onchain-quant-workbench_07-12-26/onchain-quant-workbench_SPEC_07-12-26.md`
- Execution Report: `process/features/onchain-activity/completed/onchain-quant-workbench_07-12-26/onchain-quant-workbench_REPORT_07-12-26.md`
- EVL Verification Receipt: `process/features/onchain-activity/completed/onchain-quant-workbench_07-12-26/harness/verification.json`

## 2. Closeout Classification

**Ready for UPDATE PROCESS archival** (`WITH_GAPS` / `archive-ready`)

- Selected plan path matches the 35 files implemented in `6cc0cd01` plus the targeted specificity fix (`web/islands/onchain-overlay.svelte`) in `85695342`.
- Validate-contract (`Gate: CONDITIONAL`, user-accepted at V5 on 2026-12-07) is present in the plan and all required EVL and post-review gates passed.
- Documented residuals (`WITH_GAPS`) are explicit and non-blocking for archival (see §4 and §9).

## 3. What Was Finished

1. **RFC-001 (`api/`):**
   - Added `SpikeBounds` and `compute_spike_bounds(post, ema28)` (`SPIKE_MIN_OBS=30`, `SPIKE_PCTILE=0.98`, `SPIKE_RATIO_THRESHOLD=2.0`, `SPIKE_CAP_PCTILE_MULT=1.15`, `SPIKE_CAP_EMA_MULT=1.05`, `math.isfinite` guard) in `api/analytics/onchain/growth.py`, leaving `detect_floor_ramp` and `post_launch` untouched.
   - Added `STATISTICAL_METHOD = "rolling-180d-z-ema28"`, `rolling_z_score(s)` (`min_periods=180`, `ddof=1`, flat-std `<= 1e-12 -> 0.0`, `np.isfinite` guard), and `rolling_z_values` on `ComparisonSeries` in `api/analytics/onchain/comparison.py`.
   - Extended Pydantic schemas in `api/models/onchain_activity.py` (`y_cap`, `peak_value`, `peak_date`, `spike_dates` on `GrowthSeries`; `rolling_z_values` on `ComparisonSeriesModel`; `statistical_method` on `Comparison`) and wired them in `api/analytics/onchain/response.py`.
   - Added in-place `2026-01-15` synthetic spike on `base` (`1_500_000.0` / `15_000_000` tx) in `api/scripts/seed_e2e_cache.py` and deterministic `E2E_EPOCH` `_utcnow` patching in `api/tests/comparison_e2e.py::serve()`.
2. **RFC-002 (`web/lib/` & fixtures):**
   - Mirrored additive API fields in `web/lib/types/onchain.ts` and `web/components/onchain/__tests__/fixtures.ts`.
   - Added `"z"` comparison mode, `CohortFilter`, `PanelModel` spike metadata, and updated `methodNote` in `web/lib/onchain-view-model.ts` and `web/lib/onchain-overlay-lines.ts`.
   - Created pure relative-import chart-math helpers (`computeSparseLogTicks`, `computePanelYDomain`, `findVisibleCeilingSpikes`, `filterCohortAndSelection`) in `web/lib/onchain-chart-math.ts` with Vitest unit suites.
3. **RFC-003 (`web/islands/` & loader):**
   - Added `createHoverSync` and optional `hoverSync` delegation in `web/islands/panel-sync.svelte.js`, exported via `web/islands/entry.js` with `createLiveProps` `.update(next)` in-place updates in `web/lib/island-loader.ts`.
   - Rebuilt `web/islands/onchain-overlay.svelte` on LayerChart `<Chart xNice={false} yNice={false}><Svg>` with sparse log ticks, right-rail end labels (`layoutEndLabels`), `[data-series-key]` hover spotlight, linked crosshair, modifier-gated wheel zoom, drag-pan, double-click reset, and `userZoomed`-gated reset control. Follow-up commit `85695342` out-specified `globals.css:1267` button rules in `onchain-overlay.svelte`.
   - Upgraded `web/islands/onchain-panel.svelte` to `<Svg>` (axes/grid) -> `<Canvas>` (`EMA7`, `EMA28`, optional `Raw`, pre-launch, floor/ramp) -> `<Svg>` (linked crosshair + unclipped `▲` `onchain-spike-marker`) with `Linear | Log` scale toggle, `computePanelYDomain`, and independent panel zoom/pan/reset.
4. **RFC-004 (`web/components/onchain/` & `web/app/onchain/`):**
   - Created `web/components/onchain/OnchainDashboard.module.css` with Paper/Dusk semantic tokens, unified `.toolbar`, shared `.provenanceBar` + collapsible `.methodDrawer`, `.heroCard`, `.readoutGrid`, `.compTable`, and 2-column `.panelsGrid` (`grid-template-rows: subgrid; grid-row: span 4` collapsing at `<= 960px`).
   - Refactored `OnchainDashboard.tsx`, `ComparisonOverlay.tsx`, `ComparisonReadout.tsx`, `ChainPanel.tsx` (4 permanent direct-child wrappers, `<h3>` titles, `Peak` disclosure chip, exception-only badges), `UnavailableChainCard.tsx`, `MetricSelector.tsx`, `RangePicker.tsx`, and unit tests.
5. **RFC-005 (`web/e2e/` & visual verification):**
   - Migrated `web/e2e/onchain.spec.ts` to `./offline-fixture` + `readFixtureManifest()` (`22` E2E tests covering `AC-1`..`AC-14` and `FORBIDDEN_WORDS`) and registered `"onchain.spec.ts"` in `web/playwright.config.ts`.

## 4. What Was Verified vs Still Unverified

### Verified (Observed Evidence)

- **Independent `vc-tester` EVL on `6cc0cd01` (`harness/verification.json`, `2026-12-07T16:03–16:18Z`):**
  - Ownership audit: `35` committed files match declared plan touchpoints; read-only references and unrelated dirty workspace files untouched (`PASS`).
  - Targeted backend & guard pytest (`api/tests/analytics/onchain/`, `test_onchain_activity_router.py`, `test_seed_onchain_fixture.py`, `test_freshness_coverage_guards.py`, `test_uniform_chart_health.py`): **`79 passed, 2 warnings`** (`33.34s`, exit `0`).
  - Frontend `build:islands`: **`1099 modules transformed`** (`14.72s`, exit `0`).
  - TypeScript (`tsc --noEmit --incremental false`): **exit `0`**.
  - Frontend Vitest (`pnpm --filter web test`): **`97` test files / `924` tests passed** (`109.36s`, exit `0`).
  - Next.js production build (`pnpm --filter web build`): **`16/16` static pages** (`/onchain` `12.3 kB / 120 kB`, `1099` modules `12.77s`, exit `0`).
  - Playwright targeted E2E (`e2e/onchain.spec.ts`, `e2e/freshness-all-pages.spec.ts`, `e2e/contrast.spec.ts`): **`54 passed`** (`22/22` onchain, `29/29` contrast, `3/3` freshness-all-pages, `6m44s`, exit `0`).
  - Read-only real-cache `AC-15` probe against copied home-PC `onchain` parquets (live `SCREENER_DATA_ROOT` untouched): zero console/page/API errors across `real_onchain_paper_all.png`, `real_onchain_paper_core.png`, `real_onchain_paper_z.png`, `real_onchain_dusk.png`.
- **Independent Code Review (`35bb1aff`) & Post-Fix Verification on `85695342`:**
  - Flagged `onchain-overlay.svelte` CSS specificity vs `globals.css:1267`; fixed in `85695342` (`17` lines in `web/islands/onchain-overlay.svelte`).
  - Post-fix checks verified on `85695342`: `build:islands` **`1099` modules (`13.20s`)**, `tsc --noEmit` **exit `0`**, Playwright `onchain.spec.ts` + `contrast.spec.ts` **`51 passed` (`22/22` + `29/29`)**.
- **Live Deployment Verification:**
  - `deploy\build-web.ps1` + `mysite-web` + `mysite-api` verified on `http://100.112.66.11:3000/onchain` (`HTTP 200`).
- **Pre-fix Full E2E Reference (`6cc0cd01` execute report):**
  - Full standard E2E suite passed `140/145` (`e2e/chart-comparison.spec.ts:51:7` pre-existing cold-start flake passed `1/1` isolated; `daily-data-gap.spec.ts` `1/1` passed).

### 4b. Validate-Contract Compliance

- **VALIDATE run:** Yes (`outer-pvl`, 2026-12-07).
- **`## Validate Contract` present in plan:** Yes (`onchain-quant-workbench_PLAN_07-12-26.md`, `Status: CONDITIONAL`, accepted by user at V5 on 2026-12-07).
- **Deviation / Gaps:** Full `api/` pytest and full `api/tests/tooling_guards/` were not run on Windows due to pre-existing Windows `bash` PATH gap in `test_attention_workflow_guard.py` and long subprocess guards; targeted `79/79` suite covered all on-chain, uniform chart health, and freshness coverage guards.

### Unverified / Known Gaps

- Full `api/tests/tooling_guards/` & full repo-wide `pytest api/` on Windows (`test_attention_workflow_guard.py` requires `bash` on PATH).
- `new_addresses` metric and `solana`/`bnb`/`tron` chains remain out-of-scope unavailable placeholders per locked SPEC `Out Of Scope`.
- GitHub PR push, CI run on remote PR, and merge to `main` are not yet performed (branch remains local `claude/onchain-quant-workbench`).

## 5. Cleanup Done vs Still Needed

- **Done in UPDATE PROCESS:**
  - Created `onchain-quant-workbench_CLOSEOUT_07-12-26.md` inside the task folder.
  - Moved task folder `process/features/onchain-activity/active/onchain-quant-workbench_07-12-26` -> `process/features/onchain-activity/completed/onchain-quant-workbench_07-12-26`.
  - Updated `process/features/onchain-activity/_GUIDE.md`, `process/archive/index.md`, `process/context/current-state.md`, and `process/MASTER-PLAN.md` (`P13` row).
  - Preserved unrelated dirty workspace items (`process/context/decisions.md`, `process/features/charting-indicators/active/screener-equities-polish_02-12-26/`, `omp-*.log`) untouched.
- **Still needed (future PR/merge step):**
  - Push `claude/onchain-quant-workbench`, run GitHub CI on the PR head SHA, and merge to `main` under standing owner merge gates.

## 6. Single Best Next Valid State

`Push claude/onchain-quant-workbench and open PR to main for CI verification and merge (no open task work remaining in onchain-quant-workbench_07-12-26).`

## 7. Commit-Checkpoint Recommendation

**Process commit belongs after UPDATE PROCESS** — code commits (`6cc0cd01`, `85695342`) are already landed on `claude/onchain-quant-workbench`; this UPDATE PROCESS pass commits only `process/features/onchain-activity/`, `process/archive/index.md`, `process/context/current-state.md`, and `process/MASTER-PLAN.md` onto `claude/onchain-quant-workbench`.

## 8. Regression Status

- Not a multi-phase program; single sequential 5-RFC feature plan.
- Sibling & cross-page regressions verified green:
  - Regression: `detect_floor_ramp` & pinned `TestRealDataRegression` + `/api/onchain/*` routes + `freshness_coverage_guards` + `uniform_chart_health` — **PASS** (`79 passed`, `33.34s`, `6cc0cd01`).
  - Regression: Full frontend Vitest (`97 files / 924 tests`, incl. `/regime`, `/perp`, `freshness-coverage-guard`) — **PASS** (`109.36s`, `6cc0cd01`).
  - Regression: Cross-route WCAG contrast (`contrast.spec.ts` `29/29`) & `freshness-all-pages.spec.ts` (`3/3`) — **PASS** (`6cc0cd01`), re-verified post-fix (`contrast.spec.ts` `29/29` + `onchain.spec.ts` `22/22` on `85695342`).

## 9. SPEC Achievement (`AC-1`..`AC-15`)

| Criterion | Status | Evidence Summary |
|---|---|---|
| **AC-1** Unified Quant Workbench layout & aligned 2-col subgrid | **met** | `onchain.spec.ts` geometry + `contrast.spec.ts` (`29/29`) + `AC-15` subgrid probe |
| **AC-2** Comparison series toggles, Solo isolation & Core/Late-start filter | **met** | `onchain-chart-math.test.ts` + `ComparisonOverlay.test.tsx` + `onchain.spec.ts` (`22/22`) |
| **AC-3** Sparse `1-2-5` / power-of-10 log ticks & clean gridlines | **met** | `computeSparseLogTicks` unit tests + `onchain.spec.ts` SVG bbox check + `AC-15` probe |
| **AC-4** Hover spotlight & right-rail end-of-line labels | **met** | `onchain.spec.ts` (`data-series-key` opacity + `layoutEndLabels`) + `85695342` CSS fix |
| **AC-5** Additive 3rd comparison mode (`180d Std-Dev (σ)`) & no raw fields | **met** | `test_comparison.py` (`test_ac13_no_raw_value_field`) + `ComparisonOverlay.test.tsx` + `onchain.spec.ts` |
| **AC-6** Per-chain trend-first (`EMA7` + `EMA28`) defaults & Raw toggle | **met** | `OnchainDashboard.test.tsx` (`loadIslands` spy) + `onchain.spec.ts` (`data-show-raw`) |
| **AC-7** Spike-aware scaling (`y_cap`), `▲` markers & true peak disclosure | **met** | `test_growth.py::TestSpikeBounds` + `test_seed_onchain_fixture.py` + `onchain.spec.ts` + `AC-15` |
| **AC-8** Floor/ramp math, 194-day gate & pinned dates unchanged | **met** | `test_growth.py` (`TestConstants`, `TestGate`, `TestRealDataRegression`) |
| **AC-9** Per-chain `Linear | Log` vertical scale toggle | **met** | `onchain-chart-math.test.ts` + `onchain.spec.ts` (`data-scale`) |
| **AC-10** Linked vertical crosshair across Comparison & all panels | **met** | `onchain.spec.ts` bidirectional crosshair & date readout assertions |
| **AC-11** Independent zoom scopes, drag-pan, dblclick reset & Ctrl/Cmd wheel | **met** | `onchain.spec.ts` (`data-visible-range` + `window.scrollY`) |
| **AC-12** Shared provenance bar/drawer & exception-only card badges | **met** | `OnchainDashboard.test.tsx` + `onchain.spec.ts` (`onchain-shared-provenance`, pinned `_utcnow`) |
| **AC-13** Honest states, routes, freshness, chart health, contrast & no-verdict | **met** | `79/79` pytest + `freshness-coverage-guard.test.ts` + `freshness-all-pages.spec.ts` (`3/3`) + `contrast.spec.ts` (`29/29`) |
| **AC-14** `/onchain` E2E wired into standard offline seeded runner | **met** | `web/e2e/onchain.spec.ts` (`./offline-fixture`) in `web/playwright.config.ts` `testMatch` (`22/22`) |
| **AC-15** Live-cache visual inspection in Paper & Dusk | **met** | `vc-tester` read-only real-cache probe (`real_onchain_paper_*.png`, `real_onchain_dusk.png`, 0 errors) + live `:3000/onchain` HTTP 200 |

**Out-of-scope / backlog notes:** `new_addresses` metric and `solana`/`bnb`/`tron` chains remain unavailable placeholders per locked SPEC `Out Of Scope` (handled by `chain-growth_25-09-26` scope boundaries; no new backlog note required).

---

**Drift score:** `0/4` (zero harness, protocol, or agent control files modified; `LOW` protocol drift — `"UPDATE PROCESS available if you want."`, executed now to archive `onchain-quant-workbench_07-12-26` and sync `current-state.md` / `MASTER-PLAN.md` / `archive/index.md`).
