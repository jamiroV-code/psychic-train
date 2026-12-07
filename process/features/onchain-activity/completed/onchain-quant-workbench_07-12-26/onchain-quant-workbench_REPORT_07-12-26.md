# Execution Report — `/onchain` Quant Workbench & Chart Redesign (`onchain-quant-workbench`)

- **Date:** 2026-12-07
- **Branch:** `claude/onchain-quant-workbench`
- **Commit SHA:** `6cc0cd013f308eeb5b6573f29581443dd2e489dd` (`2026-12-07T17:01:41+01:00`)
- **Authoritative Plan:** `process/features/onchain-activity/active/onchain-quant-workbench_07-12-26/onchain-quant-workbench_PLAN_07-12-26.md`
- **Locked Spec:** `process/features/onchain-activity/active/onchain-quant-workbench_07-12-26/onchain-quant-workbench_SPEC_07-12-26.md`
- **Status:** `DONE_WITH_CONCERNS` (all `RFC-001`..`RFC-005` deliverables implemented and verified; full E2E passed `140/145` with pre-existing `e2e/chart-comparison.spec.ts:51:7` cold-start flake passing `1/1` isolated; full repo-wide `pytest api/` not run; EOL-only line-ending restoration applied to match `HEAD` before commit with post-EOL `build:islands`, `tsc`, `vitest`, `next build`, and targeted `pytest` re-verified green)

---

## 1. Summary by RFC

- **RFC-001 (`api/`):**
  - Added spike bounds computation (`SPIKE_MIN_OBS=30`, `SPIKE_PCTILE=0.98`, `SPIKE_RATIO_THRESHOLD=2.0`, `SPIKE_CAP_PCTILE_MULT=1.15`, `SPIKE_CAP_EMA_MULT=1.05`, `SpikeBounds`, `compute_spike_bounds(post, ema28)` with `math.isfinite` guard) in `api/analytics/onchain/growth.py`, keeping `detect_floor_ramp` and `post_launch` untouched.
  - Added `STATISTICAL_METHOD = "rolling-180d-z-ema28"`, `rolling_z_score(s)` (`min_periods=180`, `ddof=1`, flat-std `<= 1e-12 -> 0.0`, `np.isfinite` guard), `rolling_z_values` on `ComparisonSeries`, and `math.isfinite` guard in `_clean` in `api/analytics/onchain/comparison.py`.
  - Extended Pydantic contracts in `api/models/onchain_activity.py` (`y_cap`, `peak_value`, `peak_date`, `spike_dates` on `GrowthSeries`; `rolling_z_values` on `ComparisonSeriesModel`; `statistical_method` on `Comparison`) and populated/guarded them in `api/analytics/onchain/response.py`.
  - Updated `api/scripts/seed_e2e_cache.py` with in-place `2026-01-15` spike replacement (`ONCHAIN_SPIKE = ("base", "2026-01-15", 1_500_000.0)` -> `15_000_000` tx after multiplier) and `facts["spike"]`, and patched `api.analytics.onchain.response._utcnow` to fixture `EPOCH` inside `api/tests/comparison_e2e.py::serve()`.
- **RFC-002 (`web/lib/` & fixtures):**
  - Updated TypeScript contracts and view models (`web/lib/types/onchain.ts`, `web/lib/onchain-view-model.ts`, `web/lib/onchain-overlay-lines.ts`, `web/components/onchain/__tests__/fixtures.ts`).
  - Added pure relative-import chart math helpers in `web/lib/onchain-chart-math.ts` and unit/copy-guard coverage in `web/lib/__tests__/onchain-chart-math.test.ts` and `web/lib/__tests__/onchain-view-model.test.ts`.
- **RFC-003 (`web/islands/` & loader):**
  - Added `createHoverSync` and optional `hoverSync` delegation in `web/islands/panel-sync.svelte.js`, exported `createHoverSync` in `web/islands/entry.js`, and wrapped `mountOnchainOverlay` / `mountOnchainPanel` in `createLiveProps` (`.update(next)`) in `web/lib/island-loader.ts`.
  - Rebuilt `web/islands/onchain-overlay.svelte` with LayerChart `<Chart xNice={false} yNice={false}><Svg>` (`buildGeometryPoints` breaking only on `gapBefore`, `layoutEndLabels` right rail, `computeSparseLogTicks`, `[data-series-key]` spotlight dimming, linked crosshair, modifier-gated wheel zoom, drag-pan, dblclick reset, and `userZoomed`-gated top-left `Reset zoom` control).
  - Rebuilt `web/islands/onchain-panel.svelte` with `<Svg>` (axes/grid) -> `<Canvas>` (`EMA7`, `EMA28`, optional `Raw`, pre-launch, floor/ramp) -> `<Svg>` (linked crosshair + unclipped `▲` `onchain-spike-marker`), `computePanelYDomain`, `Linear | Log` scale, and wheel zoom + pan + dblclick reset.
- **RFC-004 (`web/components/onchain/` & `web/app/onchain/`):**
  - Added `web/components/onchain/OnchainDashboard.module.css` using Paper/Dusk semantic tokens, `.app-main` button specificity overrides, `.toolbar`, `.provenanceBar`, collapsible `.methodDrawer`, `.heroCard`, `.legendBar`, `.readoutGrid`, `.compTable`, 2-column `.panelsGrid` (`grid-template-rows: subgrid; grid-row: span 4` resetting at `max-width: 960px`), `.unavailableGrid/.unavailableCard`, and `overflow: visible` for `ChartStatus`.
  - Updated `web/app/onchain/page.tsx`, `OnchainDashboard.tsx`, `ComparisonOverlay.tsx`, `ComparisonReadout.tsx`, `ChainPanel.tsx` (strictly 4 permanent wrapper children inside `<section className={styles.chainCard}>`, `<h3>` titles, `Peak` disclosure chip, exception-only badges), `UnavailableChainCard.tsx` (`<h3>`), `MetricSelector.tsx`, `RangePicker.tsx`, and unit tests (`OnchainDashboard.test.tsx`, `ComparisonOverlay.test.tsx`).
- **RFC-005 (`web/e2e/` & visual verification):**
  - Updated `web/e2e/onchain.spec.ts` (22 tests covering Tests 1..16, `AC-1`..`AC-14`, `FORBIDDEN_WORDS`, `./offline-fixture`, and `readFixtureManifest()`) and registered `"onchain.spec.ts"` in `web/playwright.config.ts`.
  - Captured and visually inspected Desktop Paper, Desktop Dusk, and Mobile (375px) Paper screenshots.

---

## 2. Files Changed (35 Committed Files)

`git commit` SHA `6cc0cd013f308eeb5b6573f29581443dd2e489dd` (`35 files changed, 3494 insertions(+), 527 deletions(-)`):

### `api/` (10 modified)
- `api/analytics/onchain/comparison.py`
- `api/analytics/onchain/growth.py`
- `api/analytics/onchain/response.py`
- `api/models/onchain_activity.py`
- `api/scripts/seed_e2e_cache.py`
- `api/tests/analytics/onchain/test_comparison.py`
- `api/tests/analytics/onchain/test_growth.py`
- `api/tests/comparison_e2e.py`
- `api/tests/routers/test_onchain_activity_router.py`
- `api/tests/scripts/test_seed_onchain_fixture.py`

### `web/` (22 modified, 3 created)
- `web/app/onchain/page.tsx`
- `web/components/onchain/ChainPanel.tsx`
- `web/components/onchain/ComparisonOverlay.tsx`
- `web/components/onchain/ComparisonReadout.tsx`
- `web/components/onchain/MetricSelector.tsx`
- `web/components/onchain/OnchainDashboard.module.css` *(new)*
- `web/components/onchain/OnchainDashboard.tsx`
- `web/components/onchain/RangePicker.tsx`
- `web/components/onchain/UnavailableChainCard.tsx`
- `web/components/onchain/__tests__/ComparisonOverlay.test.tsx`
- `web/components/onchain/__tests__/OnchainDashboard.test.tsx`
- `web/components/onchain/__tests__/fixtures.ts`
- `web/e2e/onchain.spec.ts`
- `web/islands/entry.js`
- `web/islands/onchain-overlay.svelte`
- `web/islands/onchain-panel.svelte`
- `web/islands/panel-sync.svelte.js`
- `web/lib/__tests__/onchain-chart-math.test.ts` *(new)*
- `web/lib/__tests__/onchain-view-model.test.ts`
- `web/lib/island-loader.ts`
- `web/lib/onchain-chart-math.ts` *(new)*
- `web/lib/onchain-overlay-lines.ts`
- `web/lib/onchain-view-model.ts`
- `web/lib/types/onchain.ts`
- `web/playwright.config.ts`

Unrelated workspace dirty/untracked files (`process/context/decisions.md`, `process/features/charting-indicators/active/screener-equities-polish_02-12-26/`, `omp-auto.log`, `omp-session2.log`) were left completely untouched and unstaged.

---

## 3. Verification Commands & Results

### Post-EOL-Normalization Checks (Exact Committed Bytes — Commit `6cc0cd01`)

| Check | Command | Timestamp (UTC) | Result |
|---|---|---|---|
| Island Bundle | `pnpm --filter web build:islands` | `2026-12-07T16:00:06Z` | **PASS** — `1099 modules transformed`, `✓ built in 15.55s` (exit `0`) |
| TypeScript | `pnpm --filter web exec tsc --noEmit --incremental false` | `2026-12-07T16:00:06Z` | **PASS** — exit `0` |
| Web Unit Tests | `pnpm --filter web test` (`vitest run`) | `2026-12-07T16:00:06Z` | **PASS** — `97` files passed, `924` tests passed, `0` failed (`124.64s`) |
| Next.js Prod Build | `pnpm --filter web build` (`pnpm build:islands && next build`) | `2026-12-07T16:01:36Z` | **PASS** — `1099` modules (`13.93s`), Next.js `15.0.3`, `16/16` static pages (`/onchain` `12.3 kB / 120 kB`), exit `0` |
| Backend & Guard Pytest (targeted) | `$env:UV_FROZEN="1"; uv run --project api python -m pytest api/tests/analytics/onchain/ api/tests/routers/test_onchain_activity_router.py api/tests/scripts/test_seed_onchain_fixture.py api/tests/tooling_guards/test_freshness_coverage_guards.py api/tests/routers/test_uniform_chart_health.py -q` | `2026-12-07T16:00:06Z` | **PASS** — `79 passed, 2 warnings in 50.23s`, exit `0` |

### Playwright E2E & Visual Inspection (Final Source Logic Prior to CRLF/LF EOL Match)

| Check | Command / Scope | Result |
|---|---|---|
| Full E2E Standard Suite | `Remove-Item Env:SCREENER_DATA_ROOT -ErrorAction SilentlyContinue; Push-Location web; $env:COMPARISON_E2E="1"; $env:SCREENER_REFRESH_WORKER="0"; pnpm test:e2e; Pop-Location` | **140 passed, 5 failed (32.6m)** — `e2e/onchain.spec.ts` **22/22 passed**, `e2e/contrast.spec.ts` **29/29 passed**, `e2e/freshness-all-pages.spec.ts` **3/3 passed**. Only 5 failures were `e2e/chart-comparison.spec.ts:51:7` 15s cold-start timeout (known flake in `process/context/tests/all-tests.md`). |
| Isolated Flake Re-Run | `pnpm test:e2e -- e2e/chart-comparison.spec.ts:51:7` | **1 passed (4.4m)** |
| Gap E2E (`daily-data-gap.spec.ts`) | Part of `pnpm test:e2e` (`SCREENER_E2E_FORCE_GAP=1`) | **1 passed (1.7m)** |
| Targeted E2E (pre-`userZoomed` tweak) | `pnpm test:e2e -- e2e/onchain.spec.ts e2e/freshness-all-pages.spec.ts e2e/contrast.spec.ts` | **54 passed (7.1m)** |

### Visual Inspection Screenshots (`AC-15`)
- `C:\Users\jamir\.gemini\antigravity-cli\brain\e2bbb1de-f5cf-4885-9c5f-7ace5bec1552\scratch\onchain_desktop_paper.png`
- `C:\Users\jamir\.gemini\antigravity-cli\brain\e2bbb1de-f5cf-4885-9c5f-7ace5bec1552\scratch\onchain_desktop_dusk.png`
- `C:\Users\jamir\.gemini\antigravity-cli\brain\e2bbb1de-f5cf-4885-9c5f-7ace5bec1552\scratch\onchain_mobile_paper.png`

---

## 4. Known Scope Notes / Concerns for EVL

1. **Pre-existing `api/tests/tooling_guards/` & full `api/` pytest:** Running the entire `api/tests/tooling_guards/` directory on Windows hits `test_attention_workflow_guard.py` (`bash` missing on PATH) and stalls on CLI/browser-host guard subprocesses; therefore the targeted on-chain + freshness/uniform-chart-health guard suite (`79 passed`) was run instead of full repo-wide `pytest api/`.
2. **E2E timing relative to EOL normalization:** Full Playwright E2E (`140/145`, `onchain.spec.ts` `22/22`) and screenshot capture ran against the final source logic immediately prior to restoring `\r\n`/`\n` line endings on staged files to match `HEAD`; `build:islands`, `tsc --noEmit`, `vitest`, `next build`, and targeted `pytest` all re-ran and passed after that EOL restoration on the exact committed bytes (`6cc0cd01`).
3. **Not pushed / merged:** Commit resides locally on `claude/onchain-quant-workbench` awaiting EVL verification and user/planner approval.
