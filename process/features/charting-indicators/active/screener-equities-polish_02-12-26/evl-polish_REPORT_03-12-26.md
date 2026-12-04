# Independent EVL Verification Report — `screener-equities-polish`

- **Date (UTC):** 2026-12-03
- **Verifier Role:** `vc-tester` (`[MODE: EVL — INDEPENDENT VERIFICATION]`)
- **Plan & Validate Contract:** `C:\Users\jamir\documents\my_site\process\features\charting-indicators\active\screener-equities-polish_02-12-26\screener-equities-polish_PLAN_02-12-26.md`
- **Target Worktree:** `C:\Users\jamir\.omp\wt\comparison-live-20261128`
- **Git HEAD:** `f06c70e7` (with uncommitted `vc-execute-agent` working-tree changes; zero edits made by `vc-tester`)
- **Verdict:** **`EVL_FAILED`**

---

## Gate Summary

| Gate | Scope | Start (UTC) | End (UTC) | Exit Code | Result | Counts |
|---|---|---|---|---:|---|---|
| Pre-check | Port 3000 free (`mysite-web` stopped) | `2026-12-03T13:11:24Z` | `2026-12-03T13:11:27Z` | `0` | **PASS** | Port 3000 unbound |
| **A1** | API pytest suite (9 files) | `2026-12-03T13:11:28Z` | `2026-12-03T13:11:47Z` | `0` | **PASS** | `86 passed` (2 warnings, 15.24s) |
| **W2** (superset of W1) | Full Web Vitest suite (`pnpm --filter web test`) | `2026-12-03T13:11:45Z` | `2026-12-03T13:12:51Z` | `0` | **PASS** | `75 passed (75)` files, `679 passed (679)` tests (63.74s) |
| **T1** | TypeScript `tsc --noEmit --incremental false` + `pnpm build:islands` | `2026-12-03T13:13:09Z` | `2026-12-03T13:13:34Z` | `0` | **PASS** | `TSC_EXIT=0`, `BUILD_ISLANDS_EXIT=0` (built in 8.70s) |
| **T1 Scan** | `randomUUID` / `navigator.clipboard` / `crypto.subtle` in `web/public/islands/` & `web/{app,components,islands,lib}` | `2026-12-03T13:13:34Z` | `2026-12-03T13:13:34Z` | `0` | **PASS** | `0` hits in `public/islands/` & production source (`3` raw hits all in `web/lib/__tests__/time-marker-guide.test.ts` asserting `expect(randomUUID).not.toHaveBeenCalled()`) |
| **B1** | 8-spec Playwright suite (isolated ports `8003`/`3102`) | `2026-12-03T13:13:44Z` | `2026-12-03T13:31:07Z` | `1` | **FAIL** | `81 passed`, **`1 failed`** (17.4m) |
| **B2** | `e2e/daily-data-gap.spec.ts` (isolated ports `8004`/`3103`) | `2026-12-03T13:31:26Z` | `2026-12-03T13:32:23Z` | `0` | **PASS** | `1 passed` (56.1s) |

---

## Detailed Gate Records

### 1. Pre-check (Port 3000 & Worktree State)
- **Command:**
  ```powershell
  Get-NetTCPConnection -LocalPort 3000 -ErrorAction SilentlyContinue | Select-Object LocalAddress,LocalPort,State,OwningProcess
  Set-Location 'C:\Users\jamir\.omp\wt\comparison-live-20261128'; git rev-parse --short HEAD; git status --short
  ```
- **Outcome:** Port 3000 returned no active listener (`mysite-web` stopped). `HEAD` is `f06c70e7`.

### 2. Gate A1 — API Pytest Suite
- **Command (from `C:\Users\jamir\.omp\wt\comparison-live-20261128`):**
  ```powershell
  $env:UV_FROZEN = '1'; uv run --project api pytest api/tests/routers/test_screener_freshness_payload.py api/tests/routers/test_screener.py api/tests/routers/test_screener_no_verdict_contract.py api/tests/routers/test_spaghetti.py api/tests/routers/test_btc_legs_router.py api/tests/routers/test_chart_markers.py api/tests/routers/test_equities_router.py api/tests/data/test_ccxt_fallback.py api/tests/data/test_chart_markers.py -q
  ```
- **Timestamps (UTC):** `2026-12-03T13:11:28Z` → `2026-12-03T13:11:47Z`
- **Exit Code:** `0`
- **Result:** `86 passed, 2 warnings in 15.24s`

### 3. Gate W2 (Strict Superset of W1) — Full Vitest Suite
- **Command (from `C:\Users\jamir\.omp\wt\comparison-live-20261128`):**
  ```powershell
  pnpm --filter web test
  ```
- **Timestamps (UTC):** `2026-12-03T13:11:45Z` → `2026-12-03T13:12:51Z`
- **Exit Code:** `0`
- **Result:** `Test Files 75 passed (75)`, `Tests 679 passed (679)`, `Duration 63.74s`

### 4. Gate T1 — TypeScript Check, Island Build & Secure-Context Scan
- **Command (from `C:\Users\jamir\.omp\wt\comparison-live-20261128\web`):**
  ```powershell
  pnpm exec tsc --noEmit --incremental false; if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }; pnpm build:islands
  ```
- **Timestamps (UTC):** `2026-12-03T13:13:09Z` → `2026-12-03T13:13:34Z`
- **Exit Code:** `0` (`TSC_EXIT=0`, `BUILD_ISLANDS_EXIT=0`, Vite built 1090 modules in `8.70s`)
- **Secure-Context Scan:**
  ```powershell
  $dirs = @('public/islands', 'app', 'components', 'islands', 'lib')
  Get-ChildItem -Path $dirs -Recurse -File -ErrorAction SilentlyContinue | Select-String -Pattern 'randomUUID|navigator\.clipboard|crypto\.subtle'
  ```
  - **`web/public/islands/`:** `0` matches.
  - **`web/{app,components,islands,lib}` production source:** `0` matches.
  - **Test-only matches (3 lines, all in one negative unit test):**
    - `web/lib/__tests__/time-marker-guide.test.ts:38`: `const randomUUID = vi.fn();`
    - `web/lib/__tests__/time-marker-guide.test.ts:39`: `vi.stubGlobal("crypto", { randomUUID });`
    - `web/lib/__tests__/time-marker-guide.test.ts:45`: `expect(randomUUID).not.toHaveBeenCalled();`

### 5. Gate B1 — 8-Spec Playwright Suite (**FAILED**)
- **Command (from `C:\Users\jamir\.omp\wt\comparison-live-20261128\web`):**
  ```powershell
  $env:UV_FROZEN = '1'; $env:SCREENER_REFRESH_WORKER = '0'; $env:COMPARISON_E2E = '1'; $env:D18_E2E = '0'; $env:E2E_API_PORT = '8003'; $env:E2E_WEB_PORT = '3102'; pnpm exec playwright test e2e/contrast.spec.ts e2e/chart-comparison.spec.ts e2e/screener.spec.ts e2e/equities.spec.ts e2e/layout.spec.ts e2e/live-refresh.spec.ts e2e/equities-live.spec.ts e2e/brussels-time.spec.ts --project=chromium
  ```
- **Timestamps (UTC):** `2026-12-03T13:13:44Z` → `2026-12-03T13:31:07Z`
- **Exit Code:** `1`
- **Result:** `81 passed`, **`1 failed`** (17.4m)
- **Failing Test:**
  `[chromium] › e2e\chart-comparison.spec.ts:512:5 › late real GET cannot roll back create/delete; conflict keeps a draft until explicit resubmission`
- **Exact Error Output:**
  ```text
  Error: expect(received).toBe(expected) // Object.is equality

  Expected: true
  Received: false

  Call Log:
  - Timeout 15000ms exceeded while waiting on the predicate

    527 |   });
    528 |   await page.clock.runFor(60000);
  > 529 |   await expect.poll(() => captured).toBe(true);
        |                                     ^
    530 |   await dialog.getByLabel("Time zone", { exact: true }).selectOption("UTC");
    531 |   await dialog.getByLabel("Date and time", { exact: true }).fill("2026-11-27T16:15:00.123");
    532 |   await dialog.getByLabel("Label (optional, 128 characters)", { exact: true }).fill("monotonic-create");
      at C:\Users\jamir\.omp\wt\comparison-live-20261128\web\e2e\chart-comparison.spec.ts:529:37
  ```
- **Diagnostic Observation (from WebServer log during test #25):**
  During test #25, the server logged only:
  ```text
  [WebServer] INFO: 127.0.0.1:55675 - "GET /api/chart-markers HTTP/1.1" 200 OK
  [WebServer] INFO: 127.0.0.1:55677 - "GET /api/layout/crypto HTTP/1.1" 200 OK
  [WebServer] INFO: 127.0.0.1:55678 - "GET /api/chart-markers HTTP/1.1" 200 OK
  ```
  Notably, `GET /api/refresh/status` did **not** fire during test #25 before `page.clock.runFor(60000)` was called (so `LiveProvider` / `LivePoller` never emitted a `tick` to trigger a background `GET /api/chart-markers` refetch). This indicates a test-timing race or fake-clock interaction in `chart-comparison.spec.ts:512` (where the test opens the Time markers dialog immediately after `page.goto("/screener")` without waiting for initial `LiveProvider` hydration/poll or `coin-panel-BTC` readiness before calling `page.clock.runFor(60000)`).

### 6. Gate B2 — Daily Data Gap Playwright Spec
- **Command (from `C:\Users\jamir\.omp\wt\comparison-live-20261128\web`):**
  ```powershell
  $env:UV_FROZEN = '1'; $env:SCREENER_REFRESH_WORKER = '0'; $env:D18_E2E = '1'; $env:COMPARISON_E2E = '0'; $env:E2E_API_PORT = '8004'; $env:E2E_WEB_PORT = '3103'; pnpm exec playwright test e2e/daily-data-gap.spec.ts --project=chromium
  ```
- **Timestamps (UTC):** `2026-12-03T13:31:26Z` → `2026-12-03T13:32:23Z`
- **Exit Code:** `0`
- **Result:** `1 passed (56.1s)`

---

## Verdict & Next Steps

**`EVL_FAILED`**

- **Passing Gates:** `A1` (86/86), `W2` (679/679 across 75 files), `T1` (`tsc` + `build:islands` + 0 production secure-context API hits), `B2` (1/1).
- **Blocking Failure:** `B1` (`81/82` passed, `1` failed at `e2e/chart-comparison.spec.ts:512:5` — `await expect.poll(() => captured).toBe(true)` timed out after `page.clock.runFor(60000)` because no `GET /api/refresh/status` / `tick` fired to trigger a background `GET /api/chart-markers`).
- **Action Required:** Diagnose and fix the `chart-comparison.spec.ts:512` timing/clock readiness issue (or confirm whether `LiveProvider` / `ChartMarkersProvider` regressed on initial poll scheduling), then re-run Gate `B1` cleanly before proceeding to `E3` / `L1` / `V1`.

---

## EVL Cycle 2 — Gate B1 `e2e/chart-comparison.spec.ts` Re-Verification

- **Date (UTC):** 2026-12-04
- **Verifier Role:** `vc-tester` (`[MODE: EVL — INDEPENDENT VERIFICATION]`)
- **Scope:** Independent verification of the 1-line test-only fix in `web/e2e/chart-comparison.spec.ts:514-515` (`await expect(page.getByTestId("strip-checked")).toBeVisible();`).

### Delta Audit (Since EVL Cycle 1 End `2026-12-03T13:32:23Z`)
- Checked `git diff --name-only` (`53` tracked modified files) and file `LastWriteTimeUtc > 2026-12-03T13:33:00Z`.
- **Result:** Exactly **1** file modified since Cycle 1:
  - `2026-12-03T13:35:31Z  web/e2e/chart-comparison.spec.ts` (+2 lines: comment + `await expect(page.getByTestId("strip-checked")).toBeVisible();` at lines 514–515).
- **Zero** production files modified; prior verified gates (`A1` 86/86, `W2` 679/679 across 75 files, `T1` `tsc` + `build:islands` + 0 production secure-context hits, other 7 `B1` specs 53/53, `B2` 1/1) remain valid and untouched.

### Gate B1 Re-Run (`e2e/chart-comparison.spec.ts`)
- **Command (from `C:\Users\jamir\.omp\wt\comparison-live-20261128\web`):**
  ```powershell
  $env:UV_FROZEN = '1'; $env:SCREENER_REFRESH_WORKER = '0'; $env:COMPARISON_E2E = '1'; $env:D18_E2E = '0'; $env:E2E_API_PORT = '8003'; $env:E2E_WEB_PORT = '3102'; pnpm exec playwright test e2e/chart-comparison.spec.ts --project=chromium
  ```
- **Timestamps (UTC):** `2026-12-04T13:39:25Z` → `2026-12-04T13:54:52Z`
- **Exit Code:** `0`
- **Result:** **`29 passed (15.4m)`** (including `chart-comparison.spec.ts:512:5` `late real GET cannot roll back create/delete; conflict keeps a draft until explicit resubmission`).

### Final Combined Verdict (Cycle 1 + Cycle 2)

**`EVL_COMPLETE: PASS`**

| Gate | Status | Verified Counts |
|---|---|---|
| **A1** (API pytest, 9 files) | **PASS** | `86 passed` (exit `0`) |
| **W2** (Full Web Vitest, superset of W1) | **PASS** | `75 passed (75)` files, `679 passed (679)` tests (exit `0`) |
| **T1** (`tsc` + `build:islands` + secure-context scan) | **PASS** | `TSC_EXIT=0`, `BUILD_ISLANDS_EXIT=0`, `0` production hits |
| **B1** (8-spec Playwright suite) | **PASS** | `82/82` passed (`53/53` across 7 untouched specs in Cycle 1 + `29/29` in `e2e/chart-comparison.spec.ts` in Cycle 2, exit `0`) |
| **B2** (`e2e/daily-data-gap.spec.ts`) | **PASS** | `1 passed` (exit `0`) |
