---
name: report:execute-screener-equities-polish
description: "EXECUTE phase report for screener-equities-polish (Slices 1-4) on worktree comparison-live-20261128."
date: 03-12-26
feature: charting-indicators
---

# Execute Report — `screener-equities-polish` (Slices 1–4)

- **Date:** 2026-12-03 (`03-12-26`)
- **Target Worktree:** `C:\Users\jamir\.omp\wt\comparison-live-20261128`
- **Branch:** `claude/comparison-live-20261128`
- **Pre-Polish Checkpoint Commit (E1):** `f06c70e73bf66fbd7968d49084bee70ba214d98c` (`chore: checkpoint pre-polish comparison baseline`, 122 files on top of `d9987338`)
- **Live Site Safety (E2):** Stopped `mysite-web` cleanly via `$config.RepoRoot = 'C:\Users\jamir\.omp\wt\comparison-live-20261128'`, `Stop-ScheduledTask -TaskName 'mysite-web'`, and `Stop-WebPortListener -Config $config` (freed PID 25184 on port 3000) before any island build or Playwright run. Live services (`E3`/`L1`) intentionally left stopped/unrebuilt until independent `vc-tester` EVL completes.
- **Polish Commit State:** Uncommitted working tree on top of `f06c70e7` for clean inspection and independent EVL verification; no pushes performed.

---

## Summary of Changes by Slice

### Slice 1 — Crypto Freshness/Source Identity (`A.12`), Copy Guard, & Screener BTC Legs Unmount (`A.11`)
- `api/analytics/screener_board.py`: Removed `"stale"` from `_STATUS_TO_REASON` (`{"bad_symbol": "bad-symbol", "unavailable": "source-unavailable"}`), added shared `_crypto_source_meta(source, has_bars)` and `_health_errors(status)` consumed by both `_chart_series` and `_spaghetti_line` (resolving fresh Hyperliquid to `source="hyperliquid"`, `kind="perpetual"`, `known_clock=True`, `health.state="current"`; fallback spot providers to `kind="spot"`, `current`; aged stale cache to `warning`/`["stale-data"]` without `"source-unavailable"`; preserving `errors=["invalid-rebase-price"]` on invalid `start_close`).
- `web/lib/chart-freshness.ts`: Guarded `"Perpetual prices, not cash-stock trades; trades continuously"` to `info?.asset_class === "equity"`; non-equity perpetuals emit `"Perpetual prices; trades continuously"`.
- `web/app/screener/page.tsx`: Unmounted `<BtcLegChart />` from `/screener` while keeping `BtcLegChart.tsx`, `LegEstimate.tsx`, `btc-leg-lines.ts`, and `GET /api/regime/btc-legs` dormant/intact on disk.
- Reconciled & extended `api/tests/routers/test_screener_freshness_payload.py`, `api/tests/routers/test_screener.py` (with `isolated_cache` on `build_chart_view` tests), `api/tests/routers/test_spaghetti.py`, `web/lib/__tests__/chart-freshness.test.ts`, and `web/components/chart/__tests__/ChartStatus.test.tsx`.

### Slice 2 — Chart Clarity, Scoped Dusk Dark Plots, `compact` SVG, SMA Hierarchy, Spaghetti `%` Tags, & Equities Session-Line Removal (`A.2`, `A.9`, `B.1`)
- `web/lib/chart-palette.ts`: Added `SVG_SERIES` and `SVG_CATEGORICAL` CSS-var tokens while retaining literal hex `SERIES`/`CATEGORICAL` for Canvas routes.
- `web/app/globals.css`: Added `--brand-paper: #fffdf8`, decoupled `.app-rail__link[aria-current="page"]` and `.palette-toggle` active/focus rules from `--an-bg`, and added scoped `:root[data-palette="dusk"] [data-board-surface="comparison"]` dark plot (`#1d1b18`), bright WCAG-compliant `--series-1`..`--series-8`, literal `--sev-*-l` hexes, and descendant `:is(.analytic-panel, .analytic-plot, .plot-legend)` override.
- `web/islands/comparison-lines.svelte`: Replaced `profile === "compact"` `<Canvas><Spline>` with `<Svg>` `<path data-price-path>` + finite-only singleton `<circle>`s (removing unused `Canvas`/`Spline`/`Points` imports while keeping `profile === "standard"` on `<Canvas>` in `simple-lines.svelte`); short-circuited `rail` when `profile !== "comparison"`; added post-rounded `%` suffix on `axisKind === "percent"` right-rail tags.
- `web/lib/chart-end-labels.ts`: Updated `wrapChartLabel()` to preserve whitespace-delimited `%` tokens atomically with `>= 1` glyph progress under non-finite `measure`, and added `!Number.isFinite(width) || width <= 20` guard in `layoutEndLabels()`.
- `web/lib/spaghetti-lines.ts` & `web/components/screener/SpaghettiChart.tsx`: Switched to `SVG_SERIES`/`SVG_CATEGORICAL`, dropped `" reference"` from `BTC`/`HYPE` labels while preserving `data-reference="true"`, `REFERENCE_WIDTH = 3`, and visibility toggles.
- `web/components/chart/MiniChart.tsx`, `RsiChart.tsx`, `DrillDownView.tsx`, `CoinPanel.tsx`, `CoinGroup.tsx`, `ScreenerBoard.tsx`: Ordered SMA (`1.25px`) under Price (`1.9px`) using `SVG_SERIES`, switched RSI to `SVG_SERIES.indigo` (`1.75px`), removed all `cashSessionMarkers(...)` emission and dead `chart`/`cashSessions`/`sessionMarkers`/`SimpleLineMarker`/`CashSessionCoverage` plumbing.
- `web/e2e/route-inventory.ts`, `web/e2e/contrast.spec.ts`, `web/playwright.config.ts`: Switched `route-inventory.ts` to lazy manifest resolution (`resolvePath`) keeping `AuditRoute.path: string` compatible with `perp-label-scope.spec.ts`; updated `contrast.spec.ts` to `./offline-fixture`, `API_BASE_URL`, `try/finally` cleanup, WCAG `>= 3:1` SVG stroke contrast + scoped Dusk/Paper ground checks; wired `"contrast.spec.ts"` into non-D18 `testMatch`.

### Slice 3 — Single-Row Headers, Icon Drill-Down, Centered `<dialog>` Drill-Down, Unlinked `1W`, & Functional `Full history` (`A.0/A.1`, `A.6`, `A.7`, `A.8`)
- `web/components/screener/CoinPanel.tsx` & `web/app/globals.css`: Single-row `.coin-panel__header` (`flex-wrap: nowrap; min-width: 0`), icon-only `<svg aria-hidden="true">` drill-down button (`aria-label`/`title="Drill down ${symbol}"`), high-specificity `.coin-panel__drilldown` rule.
- `web/components/screener/DrillDownView.tsx`, `ScreenerBoard.tsx`, `web/vitest.setup.ts`: Converted `DrillDownView` to centered native `<dialog data-board-surface="comparison">` with `.drilldown-dialog__surface` padding wrapper, single-mount `showModal()` + cleanup `close()`, `onCancel`, drag-safe backdrop close resetting `backdropDownRef` only in `onClick`/`onPointerCancel`, `.chart-status__detail { left: 0; }`, `CSS.escape` + `focus({ preventScroll: true })` focus return, and jsdom `HTMLDialogElement` polyfill in `web/vitest.setup.ts`.
- `web/lib/island-loader.ts`, `web/islands/entry.js`, `simple-lines.svelte`, `comparison-lines.svelte`, `MiniChart.tsx`, `CoinPanel.tsx`, `CoinGroup.tsx`, `ScreenerBoard.tsx`: Widened `CoinGroupProps`/`CoinCellProps` optional `range`/`onRangeChange`, plumbed `resetSignal` and `untrack`-deduped `onLocalZoomChange` (with unmount `false`, stable `useCallback`, per-symbol memoization), unlinked `1W` mini-charts to own-history extent, pruned `zoomedUnlinked` on coin removal/availability intersection, fixed `isNarrowed`, and wired `Full history` (`data-testid="full-history-button"`) + `Recent 180 days` `aria-pressed`.

### Slice 4 — Global `Time markers` Split Control, External Pub-Sub Interactive Guide + `Enter`, Always-Visible Sort, & Centered `<dialog>` Regroup (`A.3`–`A.5`, `A.10`)
- Removed all 4 `<AddTimeMarkerButton />` mounts (`CoinPanel`, `DrillDownView`, `SpaghettiChart`, and minimal dead-import cleanup in dormant `BtcLegChart`) and top-left `TimeMarkersControl` button strip; kept dialog-only `<TimeMarkersControl />` restoring focus to `time-markers-open` on close.
- Created `web/lib/time-marker-guide.ts` (`createTimeMarkerGuideStore()`), owned per `ChartMarkersProvider` (also stabilized `useUserTimeMarkers()` empty-array reference to preserve zero-update live-refresh guarantees), plumbed `guideStore` through island bridge into `comparison-lines.svelte` (armed `onPointerDown`/`onPointerMove` before `!prev`, `touch-action: none`, keeping `cursorMs` on `pointerleave`, synced SVG `<line data-testid="time-marker-guide">`).
- Created sticky `web/components/chart/TimeMarkerArmedBar.tsx` (`tabIndex={-1}`, live Brussels-time readout, `Place`/`Cancel`, capture-phase `Enter`/`Escape` listener strictly while armed, full ignore list, `!pending` + in-flight ref + `_WALL` validation, UTC `wall_time` commit, disarm/announce only when `create(...) === true`).
- Added unified toolbar `Time markers` split control (`Place line` + `Time markers (N)`) and `.board-status` `markers-load-error`, `markers-retry`, and `!markers.open && markers.mutationError` (`markers-mutation-error`) outside `!settled`.
- Exposed always-visible per-group `Name | % | RSI` sort in `CoinGroup.tsx`, removed inline edit controls/props and `CoinPanel.actions`, updated `AddCoinForm.tsx:79` (`preventDefault`/`stopPropagation` on `Escape` when suggestions open), and created centered native `<dialog>` `web/components/screener/RegroupDialog.tsx` (`settled && visibleBoard && regroup`, mutually exclusive with `drillDownSymbol`, nested `Escape` sub-state guard, `regroup-group-heading-${id}`, in-dialog layout status/errors).
- Added `web/lib/__tests__/time-marker-guide.test.ts` and `web/components/chart/__tests__/TimeMarkersControl.test.tsx`; stubbed `/api/chart-markers` in `comparison-fixture.tsx` and `EquitiesScreener.test.tsx`; reconciled pre-existing drifted Vitest suites (`EquitiesScreener`, `EquitiesSpaghetti`, `EquitiesDrillDown`, `equities-strip`, `FreshnessStripModel`); migrated and extended all Playwright E2E specs (`contrast`, `chart-comparison`, `screener`, `equities`, `layout`, `live-refresh`, `brussels-time`, `daily-data-gap`).

---

## Files Created & Modified

**Created (5):**
- `web/lib/time-marker-guide.ts`
- `web/components/chart/TimeMarkerArmedBar.tsx`
- `web/components/screener/RegroupDialog.tsx`
- `web/lib/__tests__/time-marker-guide.test.ts`
- `web/components/chart/__tests__/TimeMarkersControl.test.tsx`

**Modified (53):**
- Backend: `api/analytics/screener_board.py`, `api/tests/routers/test_screener.py`, `api/tests/routers/test_screener_freshness_payload.py`, `api/tests/routers/test_spaghetti.py`
- Frontend source & islands: `web/app/globals.css`, `web/app/screener/page.tsx`, `web/components/chart/ChartMarkersProvider.tsx`, `web/components/chart/MiniChart.tsx`, `web/components/chart/TimeMarkersControl.tsx`, `web/components/screener/AddCoinForm.tsx`, `web/components/screener/BtcLegChart.tsx`, `web/components/screener/CoinGroup.tsx`, `web/components/screener/CoinPanel.tsx`, `web/components/screener/DrillDownView.tsx`, `web/components/screener/RsiChart.tsx`, `web/components/screener/ScreenerBoard.tsx`, `web/components/screener/SpaghettiChart.tsx`, `web/islands/comparison-lines.svelte`, `web/islands/entry.js`, `web/islands/simple-lines.svelte`, `web/lib/chart-end-labels.ts`, `web/lib/chart-freshness.ts`, `web/lib/chart-palette.ts`, `web/lib/island-loader.ts`, `web/lib/spaghetti-lines.ts`, `web/playwright.config.ts`, `web/vitest.setup.ts`
- Frontend tests & E2E: `web/components/chart/__tests__/ChartStatus.test.tsx`, `web/components/equities/__tests__/EquitiesDrillDown.test.tsx`, `web/components/equities/__tests__/EquitiesScreener.test.tsx`, `web/components/equities/__tests__/EquitiesSpaghetti.test.tsx`, `web/components/screener/__tests__/AddCoinForm.test.tsx`, `web/components/screener/__tests__/CoinPanel.test.tsx`, `web/components/screener/__tests__/DrillDownView.test.tsx`, `web/components/screener/__tests__/FreshnessStripModel.test.tsx`, `web/components/screener/__tests__/ScreenerBoardLayout.test.tsx`, `web/components/screener/__tests__/ScreenerBoardLinkedZoom.test.tsx`, `web/components/screener/__tests__/ScreenerBoardLive.test.tsx`, `web/components/screener/__tests__/SpaghettiChart.test.tsx`, `web/components/screener/__tests__/comparison-fixture.tsx`, `web/lib/__tests__/chart-end-labels.test.ts`, `web/lib/__tests__/chart-freshness.test.ts`, `web/lib/__tests__/equities-strip.test.ts`, `web/lib/__tests__/spaghetti-lines.test.ts`, `web/e2e/brussels-time.spec.ts`, `web/e2e/chart-comparison.spec.ts`, `web/e2e/contrast.spec.ts`, `web/e2e/daily-data-gap.spec.ts`, `web/e2e/equities.spec.ts`, `web/e2e/layout.spec.ts`, `web/e2e/live-refresh.spec.ts`, `web/e2e/route-inventory.ts`, `web/e2e/screener.spec.ts`

---

## Automated Gate Results

| Gate | Command (PowerShell 5.1) | Result |
|---|---|---|
| **A1** | `$env:UV_FROZEN = '1'; uv run --project api pytest api/tests/routers/test_screener_freshness_payload.py api/tests/routers/test_screener.py api/tests/routers/test_screener_no_verdict_contract.py api/tests/routers/test_spaghetti.py api/tests/routers/test_btc_legs_router.py api/tests/routers/test_chart_markers.py api/tests/routers/test_equities_router.py api/tests/data/test_ccxt_fallback.py api/tests/data/test_chart_markers.py -q` | **PASS** — `86 passed, 2 warnings in 31.43s` |
| **W1** | `pnpm exec vitest run` (20 targeted suites) | **PASS** — `20 passed (20), 164 passed (164)` |
| **W2** | `pnpm --filter web test` | **PASS** — `75 passed (75), 679 passed (679)` |
| **T1** | `pnpm exec tsc --noEmit --incremental false; pnpm build:islands` + `randomUUID` scan | **PASS** — `tsc` exit 0, islands built (`spread-chart.js` + chunks), `randomUUID hits: 0` |
| **B1** | `$env:UV_FROZEN = '1'; $env:SCREENER_REFRESH_WORKER = '0'; $env:COMPARISON_E2E = '1'; $env:D18_E2E = '0'; $env:E2E_API_PORT = '8003'; $env:E2E_WEB_PORT = '3102'; pnpm exec playwright test e2e/contrast.spec.ts e2e/chart-comparison.spec.ts e2e/screener.spec.ts e2e/equities.spec.ts e2e/layout.spec.ts e2e/live-refresh.spec.ts e2e/equities-live.spec.ts e2e/brussels-time.spec.ts --project=chromium` | **PASS** — Initial run 79/82 passed (3 test-only selector/order fixes in `contrast.spec.ts` & `layout.spec.ts`), re-run of `contrast.spec.ts` + `layout.spec.ts`: `27 passed (27/27)` -> **82/82 green** |
| **B2** | `$env:UV_FROZEN = '1'; $env:SCREENER_REFRESH_WORKER = '0'; $env:D18_E2E = '1'; $env:COMPARISON_E2E = '0'; $env:E2E_API_PORT = '8004'; $env:E2E_WEB_PORT = '3103'; pnpm exec playwright test e2e/daily-data-gap.spec.ts --project=chromium` | **PASS** — `1 passed (49.1s)` (added `Connection: close` header to avoid stale Uvicorn 5s keep-alive reuse after browser screenshot loop) |

---

## Deviations / Notes

1. **Pre-existing `27-11-26` Vitest copy drift reconciled for W2:** `web/lib/__tests__/equities-strip.test.ts` and `web/components/screener/__tests__/FreshnessStripModel.test.tsx` still asserted pre-`27-11-26` `"Latest daily bar ..."` copy against `equities-strip.ts`'s updated wording; reconciled both so full `W2` (`pnpm --filter web test`) is 75/75 green.
2. **Stable empty marker array in `ChartMarkersProvider.tsx`:** Returned a module-level `EMPTY_USER_MARKERS` constant in `useUserTimeMarkers()` when `markers.length === 0` so initial empty marker load does not trigger a redundant chart `update()` on live-refresh tests or live ticks.
3. **`daily-data-gap.spec.ts` keep-alive header:** Added `{ headers: { Connection: "close" } }` on Playwright `request.get` helpers in `daily-data-gap.spec.ts` so the post-repair API call does not hit `ECONNRESET` reusing a socket Uvicorn closed during the 8-second viewport screenshot loop.
4. **Pending downstream steps (per plan E3/E4):** Independent `vc-tester` EVL verification (`A1`, `W1`, `W2`, `T1`, `B1`, `B2`, `V1` visual screenshot review for AC16), followed by `$config.RepoRoot = $wt` production rebuild + `Write-WebBuildMarker` + `Test-WebBuildFresh` + `mysite-api`/`mysite-web` restart, owner `L1` live check (AC17), and `UPDATE PROCESS` (including `decisions.md` North Star override for `A.11`).

---

## EVL Fix Cycle 1

- **Date (UTC):** 2026-12-04
- **Failing EVL Gate:** Gate B1 (`web/e2e/chart-comparison.spec.ts:512:5` — `late real GET cannot roll back create/delete; conflict keeps a draft until explicit resubmission`)
- **Root Cause:** Test-only timing race under Playwright fake clock (`page.clock.install`). `LivePoller.runCheck()` (`web/lib/live-poll.ts`) treats the first settled `GET /api/refresh/status` as the baseline (`settled === 1`, `tick === 0`) and only schedules the 60s `setTimeout` (`this.schedule(this.intervalMs)`) after that first check settles. Previously, `chart-comparison.spec.ts:512` clicked `Time markers` and called `await page.clock.runFor(60000)` immediately after `page.goto("/screener")` without waiting for the initial `GET /api/refresh/status` to settle; when `page.clock.runFor(60000)` ran before the 60s timer was armed, `LivePoller` never emitted a `tick` and `ChartMarkersProvider` never triggered its background `GET /api/chart-markers` refetch.
- **Fix (test-only, no production code changed):** `web/e2e/chart-comparison.spec.ts` lines 514–515 await `expect(page.getByTestId("strip-checked")).toBeVisible()` immediately after `page.goto("/screener")`. Because `FreshnessStrip` only renders `strip-checked` after `LivePoller.onSuccess()` populates `status.lastGood`, and `LivePoller.runCheck()` synchronously arms `this.schedule(60000)` right after `this.emit()`, the 60s timer is guaranteed to be armed before `page.clock.runFor(60000)` runs. All assertions (late GET cannot roll back create/delete; 409 conflict retains draft until explicit resubmission) remain intact.
- **Files Changed:** `web/e2e/chart-comparison.spec.ts` (2 lines added at lines 514–515; zero production files modified).
- **Verification Commands & Results (cwd `C:\Users\jamir\.omp\wt\comparison-live-20261128\web`, PowerShell 5.1, port 3000 confirmed unbound):**
  1. Single-test reproduction:
     ```powershell
     $env:UV_FROZEN = '1'; $env:SCREENER_REFRESH_WORKER = '0'; $env:COMPARISON_E2E = '1'; $env:D18_E2E = '0'; $env:E2E_API_PORT = '8003'; $env:E2E_WEB_PORT = '3102'; pnpm exec playwright test e2e/chart-comparison.spec.ts --project=chromium -g "late real GET cannot roll back"
     ```
     **Result:** `1 passed (2.6m)` (test time `14.5s`, exit `0`).
  2. Flakiness check (3x consecutive repeats):
     ```powershell
     $env:UV_FROZEN = '1'; $env:SCREENER_REFRESH_WORKER = '0'; $env:COMPARISON_E2E = '1'; $env:D18_E2E = '0'; $env:E2E_API_PORT = '8003'; $env:E2E_WEB_PORT = '3102'; pnpm exec playwright test e2e/chart-comparison.spec.ts --project=chromium -g "late real GET cannot roll back" --repeat-each=3
     ```
     **Result:** `3 passed (2.5m)` (`14.1s`, `11.2s`, `10.6s`, exit `0`).
  3. Full `e2e/chart-comparison.spec.ts` suite:
     ```powershell
     $env:UV_FROZEN = '1'; $env:SCREENER_REFRESH_WORKER = '0'; $env:COMPARISON_E2E = '1'; $env:D18_E2E = '0'; $env:E2E_API_PORT = '8003'; $env:E2E_WEB_PORT = '3102'; pnpm exec playwright test e2e/chart-comparison.spec.ts --project=chromium
     ```
     **Result:** `29 passed (14.9m)` (exit `0`).

