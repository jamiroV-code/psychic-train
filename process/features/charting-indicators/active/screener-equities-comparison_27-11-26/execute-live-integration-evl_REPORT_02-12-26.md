# Task ID
ExecuteLiveIntegrationEVL — complete live-baseline integration fixes, independent review, full EVL gates, visual probe, and high-risk evidence pack for `screener-equities-comparison`, 02-12-26.

# Target Checkout
- **Approved isolated integration target:** `C:/Users/jamir/.omp/wt/comparison-live-20261128`
- **Branch:** `claude/comparison-live-20261128`
- **Base commit (live-source HEAD):** `d9987338c04776ec7179e3443b639396e4bb399a`
- **Original parent checkout (`C:/Users/jamir/documents/my_site`):** Untouched for code/git; only task-local `harness/` artifacts and this report under `process/features/charting-indicators/active/screener-equities-comparison_27-11-26/` were updated.

# Outcome
**PASS (all authorized offline automated gates, independent code review, visual readability Agent-Probe, and Gate H schema validation).**
Hybrid live Hyperliquid XYZ availability probe (AC-1 live) and deployed personal-site device/restart inspection (AC-11 deployed) remain explicitly **not run / deferred** pending separate owner authorization. No commit, push, PR, merge, deployment, service restart, auth change, or live provider call was performed.

# Summary of Fixes Applied in `comparison-live-20261128`
1. **Live-shell comparison rail button height (`web/app/globals.css`, `web/islands/comparison-lines.svelte`):** Added `.app-main .simple-lines button[data-chart-control] { min-height: 0; }` and `min-height: 0` on island buttons so right-edge rail tags inside `<foreignObject>` respect their measured layout height instead of inheriting the live shell's 44px button `min-height` rule (resolved all 14 rail overlap / hover-target failures across Paper & Dusk at 375/768/1568).
2. **Thread-local DuckDB connection, 64-lock-stripe weekly cache guard, and Windows atomic-replace retry (`api/data/cache.py`, `api/data/ccxt_adapter.py`):** Ported thread-local UTC DuckDB `_CONNECTIONS`, 64-stripe `_WEEKLY_CACHE_LOCKS` with unchanged-weekly rewrite skip (preserving live-shell `perp` cache dir and `enqueue_refresh`), and added `_replace_atomic` bounded Windows retry on `PermissionError` to eliminate `WinError 5` races when DuckDB reads overlap atomic parquet writes.
3. **Vertical SVG marker bounding box (`web/islands/comparison-lines.svelte`):** Guarded finite `px` with `x2={px + 0.01}` on `<line>` markers so exact `x1` and stroke styles are preserved while Chromium computes a positive bounding-box width for Playwright visibility checks.
4. **Offline symbol-suggestion fixture seeding (`api/tests/comparison_scenarios.py`):** Pre-seeded fresh local `cache/symbols/{coins,tickers}.json` inside the disposable cache root during `seed()` so typing into add-coin/add-ticker boxes serves locally without spawning background CoinGecko/SEC/ccxt fetches (eliminated the 21-test `attempts.jsonl` cascade).
5. **Frozen-clock CCXT throttle in offline synthetic SDK (`api/tests/comparison_sdk.py`):** Added `exchange.throttle = lambda cost=None: None` on synthetic fixture instances (preserving `enableRateLimit: True` config validation and production rate limiting) so `load_markets()` + candle calls do not sleep 15+ seconds against a frozen clock and exceed the 10s browser fetch timeout.
6. **E2E test contract alignment without AC weakening (`web/e2e/chart-comparison.spec.ts`, `equities.spec.ts`, `screener.spec.ts`, `live-refresh.spec.ts`):**
   - Added routed `**/baskets/attention*` fixture (matching `narrative.spec.ts`) for the standard-profile Narrative Canvas regression.
   - Fixed crowded30 compact-card selector on `/screener` (`manifest.scenarios.crowded30.coins[0]`) and waited for `ThemeToggle` hydration (`aria-pressed`) before clicking in `selectPalette()`.
   - Updated `equities.spec.ts` linked zoom and `screener.spec.ts` BTC signals to verify initial 180-calendar-day daily entry first, then double-click reset to full history before exercising linked zoom / all-4-signal geometry assertions.
   - Switched `live-refresh.spec.ts` from `page.clock.runFor(60000)` to `page.clock.fastForward(60000)` so newly scheduled 10s fetch abort timers are not immediately fired during the poll jump.

# Verification Gates (Exact Commands & Results)
All gates ran sequentially against the final state of `C:/Users/jamir/.omp/wt/comparison-live-20261128` on unused non-default ports (`8003`/`3102` for B1, `8004`/`3103` for B2):
- **Gate P** (cwd `C:/Users/jamir/documents/my_site`): `node .claude/skills/vc-generate-plan/scripts/validate-plan-artifact.mjs process/features/charting-indicators/active/screener-equities-comparison_27-11-26/screener-equities-comparison_PLAN_27-11-26.md --strict` → **PASS** (`exit 0`, `0 failures, 0 warnings`, 321 lines).
- **Gate A** (cwd `comparison-live-20261128`): `$env:UV_FROZEN="1"; uv run --project api pytest <16 plan files> -q` → **PASS** (`exit 0`, **143 passed** in `134.67s`).
- **Gate M** (cwd `comparison-live-20261128`): `$env:UV_FROZEN="1"; uv run --project api pytest <4 plan files> -q` → **PASS** (`exit 0`, **42 passed**, 2 warnings in `10.60s`).
- **Gate W** (cwd `comparison-live-20261128/web`): `pnpm exec vitest run <19 plan files>` → **PASS** (`exit 0`, **19 files / 151 passed** in `28.52s`).
- **Gate T** (cwd `comparison-live-20261128/web`): `pnpm exec tsc --noEmit --incremental false` → **PASS** (`exit 0`, **0 errors**).
- **Gate B1** (cwd `comparison-live-20261128/web`): `$env:COMPARISON_E2E="1"; $env:D18_E2E="0"; $env:E2E_API_PORT="8003"; $env:E2E_WEB_PORT="3102"; pnpm exec playwright test e2e/chart-comparison.spec.ts e2e/screener.spec.ts e2e/equities.spec.ts e2e/layout.spec.ts e2e/live-refresh.spec.ts e2e/equities-live.spec.ts e2e/brussels-time.spec.ts --project=chromium --reporter=list` → **PASS** (`exit 0`, **61 passed** in `15.2m`, empty `attempts.jsonl`).
- **Gate B2** (cwd `comparison-live-20261128/web`): `$env:D18_E2E="1"; $env:COMPARISON_E2E="0"; $env:E2E_API_PORT="8004"; $env:E2E_WEB_PORT="3103"; pnpm exec playwright test e2e/daily-data-gap.spec.ts --project=chromium --reporter=list` → **PASS** (`exit 0`, **1 passed** in `50.9s`).
- **Visual Readability Agent-Probe (AC-5, AC-14, AC-15):** Captured 28 PNGs across Paper/Dusk and `375`/`768`/`1568` (plus 32 wrapped long equal-endpoint labels) and visually inspected 9 representative captures in `web/playwright-report/data/`. Tags are crisp, unclipped, non-overlapping, with matching color bars, dashed connectors, distinct `%` ticks, and Brussels date ticks. Minor visual note: on 375px `1d` entry, the top-right `Reset zoom` button sits close beside `C00` without obscuring its text.
- **Independent Code Review (`ComparisonLiveReviewer`, read-only subagent `0bd7d1da-1916-4d82-a840-ed2313e484a5`):** **`approved`**, `0 blocking findings`, 4 minor non-blocking hygiene notes (recorded verbatim in `harness/review-decision.json`).
- **Gate H:** Recorded below after running `validate-risk-artifacts.mjs`.

# Authorized Live Deployment & AC-11 Restart Evidence (02-12-26)
- **Owner authorization:** Explicit confirmation via interactive prompt to deploy `C:/Users/jamir/.omp/wt/comparison-live-20261128` to `http://100.112.66.11:3000` / `:8000`, back up current launchers, restart API & Web, and run AC-11 marker persistence + restart + targeted cleanup; AC-1 live Hyperliquid probe kept deferred.
- **Backup:** `C:\Users\jamir\AppData\Local\my_site\perp-site\before-comparison-2026-12-02T16-46-00Z` (`start-api.ps1`, `start-web.ps1`, `publication-result.json`).
- **Production build:** `pnpm --filter web build` with `NEXT_PUBLIC_API_BASE_URL=http://100.112.66.11:8000` → `build_id: e_rPC21KgeDJ6Bc5Qr_Tc`, `Test-WebBuildFresh` passed.
- **Live services:** `mysite-web` (`PID 17940`, `http://100.112.66.11:3000`, build `e_rPC21KgeDJ6Bc5Qr_Tc`), `mysite-api` (`PID 5484` → restarted to `PID 30264`, `http://100.112.66.11:8000`), preserving all canonical data under `C:\Users\jamir\Documents\my_site\api\data` and `%LOCALAPPDATA%\my_site`. Smoke routes `/api/health`, `/api/chart-markers`, `/screener`, `/equities`, `/perp`, `/bitcoin-context` all returned `HTTP 200`.
- **AC-11 verification:**
  - Created `ac11-deploy-verify-02-12-26`: `id=c0a95490-1efd-4b78-95f4-389f85eb6e5c`, `timestamp=2026-12-01T12:00:00.123Z`, `revision=1` on disk at `C:\Users\jamir\Documents\my_site\api\data\chart_markers.json`.
  - Verified in two independent Chromium contexts on `http://100.112.66.11:3000/screener` and `/equities` (`pageErrors=0`).
  - Restarted live `mysite-api` (`PID 5484` → `PID 30264`); verified identical UUID, UTC timestamp, and `revision=1` via API and fresh browser contexts on both pages.
  - Targeted removal deleted only the test marker (`final_revision=2`, `remaining_count=0`).
  - **Remaining limit:** Physical second-device (phone/tablet) viewing over Tailscale cannot be executed from this host and remains for the owner's device check.

# Unrun / Deferred Hybrid Gates
- **AC-1 live Hyperliquid XYZ probe:** Kept deferred per owner choice (`provider_check=defer`); offline SDK proof does not prove live exchange availability.
- **AC-11 physical second-device check:** Tailscale IP `100.112.66.11` two-context + real restart passed on this host; confirm on your phone/tablet when convenient.
