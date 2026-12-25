---
name: plan:step-q-e1
description: "Implementation plan for Step Q early part E-1 (Browser tests that run, 3 PRs): shared E2E base, humanClick + Anchor here fix, unlisted specs & inventory/skip guards, cross-platform CoinGecko test codec, standing clock + flake fixes, and sharded production-build Playwright CI."
date: 25-12-26
feature: ui-verification
complexity: COMPLEX
status: PLANNED
base_commit: d6892964
spec_source: "origin/claude/quant-step1-specs:process/research/specs/step-Q-ui-craft-and-verification-spec.md"
---

# Step Q, Early Part E-1: Browser Tests That Run — Implementation Plan

- **Date:** 25-12-26
- **Status:** `PLANNED` (awaiting fresh-session plan validation under D-53 and owner `ENTER EXECUTE MODE`)
- **Base commit verified against:** `origin/main` `d6892964` (PR #359)
- **Builder:** Antigravity (separate clone `agy-lane`; never touches the live checkout `C:\Users\jamir\Documents\my_site`)
- **Spec references:** `step-Q-ui-craft-and-verification-spec.md` §(c) E-1 (items 1–9), findings `F18`, `F19`, `F27`, `F28`, `F30`, defects `QD-4`, `QD-5`, `QD-18`, `QD-19`, `QD-22` (+ `PT-22` anchor fix), exit gate `Q-G1`, governance `D-51` (`governance-d39-d42-draft.md`).

---

## 1. Context, Goals, and Preconditions

### Goal
Make the entire browser E2E suite deterministic, cross-platform, complete, and enforced in CI on a production Next.js + Svelte islands build in at most 15 minutes — before Step 3 starts (and at the latest before Step 3 closes gates `S3-G5`, `S4-G7`, `S4-G11`).

### Entry Preconditions Before Any E-1 Code PR Opens
1. **Plan validation (`D-53`):** A fresh Claude session compares this plan against the Step Q spec and `origin/main` and writes `Gate: PASS` in the Validate Contract (§7).
2. **Role-update PR:** A small prerequisite PR updating `CLAUDE.md` and `AGENTS.md` (recording Antigravity as builder and Gemini as reviewer, with owner diff review) must merge before E-1 PR 1 opens.
3. **Owner approval:** Explicit `ENTER EXECUTE MODE` from the owner after `Gate: PASS`.
4. **Shared-file lock discipline:** Only one open PR at a time may touch `.github/workflows/ci.yml`, `api/uv.lock` / `api/pyproject.toml`, `AppNav.tsx`, or `web/e2e/route-inventory.ts`.
   - **PR 1** touches **none** of those shared files (can open immediately after the role-update PR, even while Claude's Step R phase R1 PR is open).
   - **PR 2** touches `api/pyproject.toml` and `api/uv.lock` (to add `time-machine` as a dev dependency): **must not open until Claude's R1 PR merges** (or no other open PR touches `api/pyproject.toml` / `api/uv.lock`).
   - **PR 3** touches `.github/workflows/ci.yml`: opens after PR 1 and PR 2 merge, with no other open PR touching `ci.yml`.

### Explicit Non-Goals and Boundaries
- **No layout, visual, or copy redesign** (belongs to E-2 and Q-2/Q-3). The only UI behavior change is repairing the broken "Anchor here" control (`F27` / `QD-18` / `PT-22`) so `humanClick` passes.
- **No `retries > 0`** in Playwright config; flakes are root-caused and fixed.
- **No new production dependencies** (`time-machine` is a `dev` dependency only, version >= 3 days old).
- **Not touched:** `api/execution/`, database schemas, data file formats, collectors/schedules, `no_verdict.py`, `AppNav.tsx`, `web/e2e/route-inventory.ts` (unless an unlisted route is found — none is missing today), `BtcLegChart.tsx` (D-35), live checkout `C:\Users\jamir\Documents\my_site`.
- **D-12 caps:** Do not grow `CLAUDE.md`, `AGENTS.md`, or the router section of `process/context/all-context.md`.

---

## 2. Grounding Against `origin/main` (`d6892964`)

Verified directly against `origin/main` on 25-12-26:

1. **E-1 Item 1 is already complete (PR #355):**
   - `web/playwright.config.ts` already includes `"perp-label-scope.spec.ts"`.
   - The route inventory lives at **`web/e2e/route-inventory.ts`** (note: not `web/lib/route-inventory.ts`) and already includes `/pair-trading/timeline`.
   - `web/lib/__tests__/route-inventory-guard.test.ts` already runs in CI (`vitest`) and fails if any `web/app/**/page.tsx` is missing from `createRouteInventory()`, if a planted page goes undetected, or if `"perp-label-scope.spec.ts"` is dropped from `playwright.config.ts`.
2. **Five unlisted E2E specs (`F18` / `QD-4`):**
   - `web/e2e/` contains 30 `*.spec.ts` files. `playwright.config.ts` runs 24 in standard `COMPARISON_E2E=1` mode + 1 (`daily-data-gap.spec.ts`) in `D18_E2E=1` mode = 25 listed.
   - Five files are in no run list:
     - `web/e2e/narrative.spec.ts` — already imports `API_BASE_URL` from `./fixture-config`; simply omitted from `testMatch`.
     - `web/e2e/perp.spec.ts` — reads stale `path.join(__dirname, ".fixture-manifest.json")` and imports `API_BASE_URL` from `../playwright.config` instead of `./fixture-config` (`E2E_FIXTURE_MANIFEST`, `API_BASE_URL`).
     - `web/e2e/regime.spec.ts` — reads stale `path.join(__dirname, ".fixture-manifest.json")` instead of `E2E_FIXTURE_MANIFEST`.
     - `web/e2e/pairs.spec.ts` — reads stale `path.join(__dirname, ".fixture-manifest.json")` instead of `E2E_FIXTURE_MANIFEST`.
     - `web/e2e/collector-status.spec.ts` — requires its own offline fixture/server (`api.tests.collector_status_e2e`), analogous to `daily-data-gap.spec.ts` (`D18_E2E=1`).
   - `web/playwright.live.config.ts` exists for read-only live-site checks (`pair-trading-layout.spec.ts`) and **must not count** toward CI coverage.
3. **Five Windows-only skipped tests (`F28` / `QD-19`):**
   - `api/data/pair_trading/coingecko_store.py:34` already exposes `DEFAULT_CODEC = None` (falls back to `DpapiCodec`, which raises `OSError` off `win32`).
   - Four seed modules check raw OS instead of codec availability:
     - `api/scripts/pair_trading_seed/supply.py:132, 232, 283` (`ON_WINDOWS`)
     - `api/scripts/pair_trading_seed/conditions.py:32, 99` (`ON_WINDOWS`)
     - `api/scripts/pair_trading_seed/pair.py:209` (`os.name == "nt"`)
     - `api/scripts/pair_trading_seed/section.py:230` (`not supply.ON_WINDOWS`)
   - Five `test.skip(...)` calls exist in `web/e2e/`:
     - `web/e2e/pair-trading-pair.spec.ts:143`
     - `web/e2e/pair-trading-screen.spec.ts:456`
     - `web/e2e/pair-trading-section.spec.ts:520`
     - `web/e2e/pair-trading-supply.spec.ts:47` and `:86`
4. **Standing clock (`F30` / `QD-22`) and `time-machine`:**
   - `api/tests/comparison_e2e.py:79-99` patches only 4 clock hooks in `serve()` (`ccxt_adapter._now`, `lse_adapter._now`, `ccxt_adapter._host_time`, `onchain_response._utcnow`) and does **not** freeze wall-clock time in `seed()` or `serve()`.
   - Seeders call real `datetime.now(timezone.utc)` directly (`api/scripts/seed_e2e_pair_trading.py:55`, `api/scripts/pair_trading_seed/screen.py:158`, `supply.py:220`, etc.).
   - `time-machine` is not yet in `api/pyproject.toml` `[dependency-groups].dev`.
5. **"Anchor here" bug (`F27` / `QD-18` / `PT-22`):**
   - `web/islands/pair-trading-ratio.svelte:71` runs `onpointerleave={() => report(null)}`, clearing `cursorMs` on `useEpochSync` the moment the pointer leaves the chart to travel to the button.
   - `web/components/pair-trading/pair/PairView.tsx:145-148` reads `bus?.get().cursorMs ?? null` on click, which is already `null` for a real mouse; button text is bare `"Anchor here"` with no date.
   - `web/e2e/pair-trading-pair.spec.ts:287` passed only because Playwright teleported directly from `mouse.move` to `pt-anchor-here.click()` without moving across the chart edge.
6. **Existing flake backlog (`F19` / `QD-5`):**
   - `process/general-plans/backlog/screener-weekly-bars-flake_NOTE_28-09-26.md` documents `web/e2e/screener.spec.ts:103` ("weekly bars are Monday 00:00 UTC") failing intermittently in full-suite runs.
   - `process/context/retirement-ledger.md` does not yet exist on `main`.

---

## 3. Governance: D-51 (Recorded in PR 1)

PR 1 appends the following decision **word for word** from `origin/claude/quant-step1-specs:process/research/specs/governance-d39-d42-draft.md` into `process/context/decisions.md`, moves the D-51 row in `process/context/north-star.md` from "approved, not built" to "Exceptions in force" / active governance, and updates `process/MASTER-PLAN.md` (row P18) and `process/context/current-state.md`:

> ### D-51 Pages that answer first, and checks that run
> - **Decision:**
>   1. Every page answers one question. Its main surface starts within the first screen budget. The numbers in the budget files may get stricter, not looser, without an owner decision.
>   2. A setting that changes how a number is calculated is visible whenever it is away from its default. Rows that are left out are counted. No control, number or panel disappears without the owner's yes.
>   3. A page says in words what is late and since when. A code or a colour alone is not enough.
>   4. Numbers and dates are written by one shared file, in one language, never in the browser's.
>   5. Every test that needs no network and no real account runs in CI. The exceptions stand on a written list with their reason, and a test file that no list names fails. Every visible promise in an approved UI spec has a check, or a line on the owner's list.
>   6. CI may use, next to D-50: Ruff's bug rules, Biome for two React hook rules, `svelte-check`, Schemathesis and Playwright. No formatter, no scheduled job, no paid service.
>   7. The capital limit of Step 11 is not raised until the tests of `api/execution/` have been measured on the running version, with nothing unread. The owner signs this in the rollout checklist, per commit.
> - **Extends D-50**, which allows only Ruff `F401` and `F841`, Knip and gitleaks in CI.
> - **Changes S34-Q4:** Workbench stands in the group Research and not after System (Q-D2). Until Q-2 builds the groups it stands where Step 4 puts it.
> - **Leaves as they are:** D-2, D-12, D-28, D-33 to D-36, D-39, D-40, D-42, D-44, D-47.
> - **Why:** pages that show their settings before their data, 91 flaws found on the live site, and tests that existed and never ran.
> - **Alternatives not chosen:** section (m) of the Step Q spec, column B.
> - **Status:** **APPROVED 23-12-26 by the owner**, all seven rules (rule 7 was asked on its own, Q-D8). Recorded in `decisions.md` with the first build PR of Step Q, which is the early part. Rule 7 is also in Step 11 (b3) and L15.

---

## 4. Three-PR Delivery Plan

### PR 1 — Shared E2E Base, `humanClick` + "Anchor here" Fix, Unlisted Specs & Inventory/Skip Guards, D-51 Governance
**Branch:** `agy/step-q-e1-pr1-base-guards`  
**Shared files touched:** None (`ci.yml`, `api/pyproject.toml`, `api/uv.lock`, `AppNav.tsx`, `web/e2e/route-inventory.ts` are untouched).

**Changes:**
1. **Governance & context (D-51):**
   - Append verbatim `D-51` to `process/context/decisions.md`.
   - Move `D-51` row in `process/context/north-star.md` to active/in-force.
   - Update `process/context/current-state.md` and `process/MASTER-PLAN.md` (row P18) within D-12 byte limits.
2. **Shared browser test base (`web/e2e/test-base.ts`):**
   - Unifies `web/e2e/offline-fixture.ts` and raw `@playwright/test` imports across all `web/e2e/*.spec.ts` files (keep `offline-fixture.ts` as a thin re-export if needed or migrate all imports cleanly).
   - Auto-fixture registers listeners **before** any `page.goto()`:
     - Loopback-only network enforcement (`localhost`, `127.0.0.1`, `[::1]`) + zero `attempts.jsonl` provider attempts.
     - Sets `localStorage["justowling.palette"]` (default `"paper"`, overridable via test options) and Quant Mode preference via `page.addInitScript` before navigation.
     - Fails the test on: any `pageerror` (uncaught exception), any `console.error`, any React/Next hydration mismatch (server vs. browser output difference — note: `freshness-all-pages.spec.ts` previously ignored `hydration-mismatch`; that silent ignore is removed!), or any HTTP response with `status >= 400`.
     - Explicit opt-in allowlist fixture (`allowExpectedErrors`: `{ console?: RegExp[]; http?: { url: RegExp; status: number }[]; reason: string }`) for tests that intentionally trigger 4xx/5xx/error states (e.g. 31st coin 409/400, unreadable layout, unreachable API, simulated failed source).
3. **`humanClick` + "Anchor here" repair (`F27` / `QD-18` / `PT-22`):**
   - Export `humanClick(page, locator)` from `web/e2e/test-base.ts`: resolves bounding box, moves pointer in steps (`steps: 10`) from current position to target center, waits `100 ms`, then clicks.
   - Support env toggle `E2E_HUMAN_CLICK_ALL=1` (for the deep set in Step Q §(e)) that wraps `locator.click()` / `page.click()` through `humanClick`.
   - Update `web/e2e/pair-trading-pair.spec.ts:287` (UI-30) to use `humanClick` on `pt-anchor-here` — **first verify it turns red on the unpatched code** (proving F27 reproduction).
   - Repair `web/components/pair-trading/pair/PairView.tsx` (and `useEpochSync` / `pair-trading-ratio.svelte` only if needed): retain the last non-null pointed bar timestamp (`lastCursorMs`) when the pointer leaves the chart so clicking "Anchor here" sets `tl_anchor` to that bar, and show the target date/time in or beside the "Anchor here" control (`PT-22`) while keeping live hover crosshair clearing intact.
   - Add unit test in `web/components/pair-trading/pair/__tests__/` covering pointer-leave retention + date label, plus green UI-30 E2E test with `humanClick`.
4. **Unlisted E2E specs (`F18` / `QD-4`):**
   - Fix `web/e2e/perp.spec.ts`, `web/e2e/regime.spec.ts`, `web/e2e/pairs.spec.ts` to read `E2E_FIXTURE_MANIFEST` (and `API_BASE_URL` for `perp.spec.ts`) from `./fixture-config` instead of stale `path.join(__dirname, ".fixture-manifest.json")`.
   - Add `"narrative.spec.ts"`, `"perp.spec.ts"`, `"regime.spec.ts"`, `"pairs.spec.ts"` to `testMatch` in `web/playwright.config.ts`.
   - Add `COLLECTOR_E2E=1` mode for `"collector-status.spec.ts"` in `web/playwright.config.ts`, `web/e2e/fixture-config.ts` (mutually exclusive with `COMPARISON_E2E` and `D18_E2E`, dedicated isolated ports e.g. `8005` / `3104`), `web/test-e2e-routing.mjs`, and `web/test-e2e.mjs` (running `api.tests.collector_status_e2e` seed + serve).
   - If any individual test inside those 5 files is genuinely obsolete/duplicated by a newer spec, document a 1-to-1 replacement table in the PR description naming the exact replacement test; never silently drop coverage.
5. **E2E inventory & skip guard (`E-1 item 3` / `D-51 rule 5` / `Q-G1`):**
   - Add `web/e2e/skipped-tests-allowlist.json` (in PR 1, temporarily lists ONLY the 5 Windows-only `F28` skips with reason `"F28/QD-19: removed in E-1 PR 2"`; PR 2 empties this list to `[]`).
   - Add `web/lib/__tests__/e2e-inventory-guard.test.ts` (runs in CI `vitest`):
     - Scans all `web/e2e/*.spec.ts` files on disk and asserts every single one is listed in at least one CI-executed mode of `web/playwright.config.ts` (`COMPARISON_E2E`, `D18_E2E`, or `COLLECTOR_E2E`). Explicitly ignores `playwright.live.config.ts`.
     - Scans all `web/e2e/*.spec.ts` files for `test.skip`, `test.fixme`, `test.describe.skip`, `test.only` and fails on any occurrence not matching an entry in `web/e2e/skipped-tests-allowlist.json` (with non-empty `reason`), and fails on stale allowlist entries that no longer exist.
     - Asserts every `web/e2e/*.spec.ts` imports `test` from `./test-base` (not directly from `@playwright/test`), guaranteeing listeners are attached before navigation.

---

### PR 2 — Cross-Platform CoinGecko Test Codec (`F28`), Standing Clock (`F30`), and Flake Root-Cause Fixes (`F19`)
**Branch:** `agy/step-q-e1-pr2-codec-clock-flakes`  
**Shared files touched:** `api/pyproject.toml`, `api/uv.lock` (opens ONLY after Claude's R1 PR merges).

**Changes:**
1. **Cross-platform CoinGecko test codec (`F28` / `QD-19`):**
   - Add a small deterministic test-only codec helper in `api/tests/comparison_e2e.py` (e.g., prefix + base64/XOR reversible codec — never plain JSON bytes, never used outside `COMPARISON_E2E=1`).
   - Install it on `coingecko_store.DEFAULT_CODEC` in **both** `api/tests/comparison_e2e.py:seed()` and `serve()`.
   - Update all four OS-gated seed checks to check codec availability (`coingecko_store.DEFAULT_CODEC is not None or ON_WINDOWS`) instead of raw `ON_WINDOWS` / `os.name == "nt"`:
     - `api/scripts/pair_trading_seed/supply.py:232, 283`
     - `api/scripts/pair_trading_seed/conditions.py:99`
     - `api/scripts/pair_trading_seed/pair.py:209`
     - `api/scripts/pair_trading_seed/section.py:230` (check `facts.get("supply", {}).get("supply_seeded") is False` instead of `not supply.ON_WINDOWS`)
   - Remove the 5 `test.skip(...)` calls in:
     - `web/e2e/pair-trading-pair.spec.ts:143`
     - `web/e2e/pair-trading-screen.spec.ts:456`
     - `web/e2e/pair-trading-section.spec.ts:520`
     - `web/e2e/pair-trading-supply.spec.ts:47, 86`
     Replace them with hard assertions (`expect(facts().coingecko_seeded).toBe(true)` / `expect(facts().supply_seeded).toBe(true)`).
   - Empty `web/e2e/skipped-tests-allowlist.json` to `[]` (zero skipped browser tests).
   - **Retirement ledger:** Create `process/context/retirement-ledger.md` (if not yet created by an earlier step) and add row `TQ-1` for the temporary `DEFAULT_CODEC` E2E test codec, retired when ops spec `e4` ships the cross-platform real codec with a test key. (Note: if `D-50` is not yet in `decisions.md`, coordinate with Step C / owner before recording `D-50` or note `TQ-1` as pending `D-50` per `big-upgrade-map.md`.)
2. **Standing clock with `time-machine` (`F30` / `QD-22`):**
   - Add `time-machine` (version >= 3 days old) to `api/pyproject.toml` `[dependency-groups].dev` and update `api/uv.lock` via `uv lock --project api`.
   - Wrap both `api/tests/comparison_e2e.py:seed()` and `serve()` in `time_machine.travel(EPOCH, tick=False)` (with dynamic travel update when `clock.json` is written by `comparison_scenarios` `advance`/`transition` actions, so scenario clock-advances still work).
   - Add `api/tests/tooling_guards/test_e2e_determinism.py`: runs `comparison_e2e` seeding + endpoint snapshots twice at different wall-clock instants (or verifies two seeded roots produce identical API payloads across core routes, excluding PID/log-size/file-mtime metadata).
3. **Root-cause and fix flaky browser tests (`F19` / `QD-5`):**
   - Reproduce and root-cause `web/e2e/screener.spec.ts:103` ("weekly bars are Monday 00:00 UTC") and any other test that fails across repeated full runs (including Conditions tab hour-boundary issues, which `time-machine` resolves).
   - Fix root causes (wait conditions, clock determinism, or state isolation) without weakening assertions or adding `retries`.
   - Update `process/general-plans/backlog/screener-weekly-bars-flake_NOTE_28-09-26.md` (or mark resolved in PR report).
   - **Proof required in PR 2 report:** Three consecutive full browser runs (`COMPARISON_E2E=1`, `D18_E2E=1`, `COLLECTOR_E2E=1`) with **0 failures and 0 skips**, executed at **two different times of day**, with **at least one run crossing a full hour boundary**.

---

### PR 3 — Sharded Production-Build Playwright CI (`.github/workflows/ci.yml`) + CI Workflow Guard
**Branch:** `agy/step-q-e1-pr3-ci-playwright`  
**Shared files touched:** `.github/workflows/ci.yml` (opens after PR 1 and PR 2 merge; no other open PR touches `ci.yml`).

**Changes:**
1. **Production-build & pre-seeded mode in `web/playwright.config.ts` and `web/e2e/fixture-config.ts`:**
   - Support `E2E_PREBUILT=1` (starts `pnpm start --hostname 127.0.0.1 --port ${WEB_PORT}` instead of `pnpm build:islands && pnpm dev ...`).
   - Support `E2E_PRESEEDED=1` (skips `comparison_e2e seed` in `webServer` command when `E2E_CACHE_ROOT` already contains the unpacked pre-seeded artifact and `web/e2e/.pair-trading-manifest.json` is present).
   - Local developer invocation (`pnpm test:e2e`) continues to work unchanged with zero extra flags.
2. **Add browser test jobs to `.github/workflows/ci.yml` (`E-1 item 6` / `Q-G1`):**
   - **`e2e-build` job** (`ubuntu-latest`):
     - Installs `api` (`uv sync --project api --frozen`) and `web` (`pnpm install --frozen-lockfile`).
     - Builds production web + islands once: `NEXT_PUBLIC_API_BASE_URL=http://127.0.0.1:8003 pnpm --filter web build`.
     - Runs `COMPARISON_E2E=1 E2E_CACHE_ROOT=/tmp/mysite-e2e-seed uv run --project api python -m api.tests.comparison_e2e seed` once (~28 s, ~3.4 MB packed).
     - Uploads two artifacts: `web-prod-build` (`web/.next`, `web/public/islands`) and `e2e-seed-data` (`/tmp/mysite-e2e-seed` + `web/e2e/.pair-trading-manifest.json`).
   - **`e2e` matrix job** (`ubuntu-latest`, `needs: [e2e-build]`, `fail-fast: false`, `shard: [1, 2, 3, 4, 5, 6, 7, 8]` — increase shard count if total CI exceeds 15 min, never drop tests):
     - Caches Playwright Chromium binary (`~/.cache/ms-playwright`, keyed by `web/pnpm-lock.yaml` Playwright version) and installs system deps cleanly.
     - Downloads `web-prod-build` and unpacks `e2e-seed-data` into the **exact same path** (`/tmp/mysite-e2e-seed` and `web/e2e/.pair-trading-manifest.json`).
     - Runs `COMPARISON_E2E=1 E2E_PREBUILT=1 E2E_PRESEEDED=1 E2E_CACHE_ROOT=/tmp/mysite-e2e-seed pnpm --filter web exec playwright test --shard=${{ matrix.shard }}/8`.
     - Uploads Playwright trace/screenshots on failure (`if: failure()`).
   - **`e2e-isolated` job** (`ubuntu-latest`, `needs: [e2e-build]`):
     - Runs `daily-data-gap.spec.ts` (`D18_E2E=1 E2E_PREBUILT=1`) and `collector-status.spec.ts` (`COLLECTOR_E2E=1 E2E_PREBUILT=1`) against the production build (with `NEXT_PUBLIC_API_BASE_URL` or dedicated build if ports differ — note: **important design check**: because `NEXT_PUBLIC_API_BASE_URL` is inlined at `next build` time, `D18_E2E` and `COLLECTOR_E2E` in `e2e-isolated` must run sequentially on the **same API port `8003`** via `E2E_API_PORT=8003` so they reuse the single `e2e-build` production bundle without needing a second `next build`!).
   - Update comment block at top of `.github/workflows/ci.yml` to remove the outdated "Deliberately NOT here: Playwright E2E" note.
   - Verify total CI wall-clock time on GitHub Actions is **<= 15 minutes** (if > 15 min, increase shard count to 10 or 12).
3. **CI workflow guard (`E-1 item 7`):**
   - Add `api/tests/tooling_guards/test_ci_workflow_guard.py` (runs in `api — pytest` CI shards):
     - Parses `.github/workflows/ci.yml` and asserts all required jobs and steps exist:
       - `api` (pytest shards 1/2, 2/2)
       - `web` (vitest, tsc, build islands)
       - `e2e-build` (`pnpm build` / production build + `comparison_e2e seed`)
       - `e2e` (sharded Playwright matrix with `E2E_PREBUILT=1` / `next start`, never `next dev`)
       - `e2e-isolated` (`daily-data-gap.spec.ts` and `collector-status.spec.ts`)
       - `retries: 0` in `web/playwright.config.ts`
     - Designed cleanly with a `REQUIRED_JOBS` / `REQUIRED_STEPS` list so Step C can append its Ruff/Knip/gitleaks steps later.
4. **Closeout context updates:**
   - Update `process/context/current-state.md` (CI checks list, E2E now in CI, Q-G1 closed) and `process/MASTER-PLAN.md` (row P18: E-1 merged, Q-G1 closed).

---

## 5. Proof List (Every E-1 Rule, Finding, Defect, and Exit Gate)

Every row below maps a spec requirement to its PR, the exact test/command that proves it, and the **planted mistake** that must fail (demonstrated once in the PR that introduces the check).

| ID / Rule | Requirement Summary | Target PR | Test / Command That Proves It | Planted Mistake That Must Fail |
|---|---|---|---|---|
| **E-1 #1** (`F18`, `QD-3`, `PR #355`) | D-33 guard (`perp-label-scope.spec.ts`) in normal run, `/pair-trading/timeline` in `web/e2e/route-inventory.ts`, CI fails if a page is missing | Already on `main` (#355); verified in PR 1 | `pnpm --filter web test -- route-inventory-guard` | Plant `web/app/(group)/unvisited-scope-proof/page.tsx` not in `route-inventory.ts` (already tested in `route-inventory-guard.test.ts`); remove `"perp-label-scope.spec.ts"` from `playwright.config.ts` |
| **E-1 #2** (`F18`, `QD-4`) | 5 unlisted specs (`narrative`, `perp`, `regime`, `pairs`, `collector-status`) join CI-executed run lists (`perp`/`regime`/`pairs` use `E2E_FIXTURE_MANIFEST`; `collector-status` gets `COLLECTOR_E2E=1`) | **PR 1** | `COMPARISON_E2E=1 pnpm --filter web test:e2e e2e/narrative.spec.ts e2e/perp.spec.ts e2e/regime.spec.ts e2e/pairs.spec.ts` + `COLLECTOR_E2E=1 pnpm --filter web test:e2e e2e/collector-status.spec.ts` | Delete `web/e2e/.fixture-manifest.json` (stale file) — `perp`/`regime`/`pairs` still pass using `E2E_FIXTURE_MANIFEST`; remove any of the 5 from `playwright.config.ts` -> `e2e-inventory-guard.test.ts` fails |
| **E-1 #3** (`F18`, `D-51 #5`, `Q-G1`) | Guard: every `web/e2e/*.spec.ts` stands in >= 1 CI run list (`playwright.live.config.ts` excluded); no `test.skip`/`fixme`/`only` without written allowlist reason | **PR 1** (allowlist emptied in **PR 2**) | `pnpm --filter web test -- e2e-inventory-guard` | (a) Plant an unlisted `web/e2e/orphan-proof.spec.ts` (even if listed in `playwright.live.config.ts`) -> guard fails; (b) plant `test.skip("planted", ...)` not in `skipped-tests-allowlist.json` -> guard fails; (c) leave an allowlist entry with empty `reason` -> guard fails |
| **E-1 #4** (`F28`, `QD-19`) | 5 Windows-only CoinGecko tests run everywhere via `coingecko_store.DEFAULT_CODEC` test codec in both `seed()` & `serve()`; OS checks in `supply.py`, `conditions.py`, `pair.py`, `section.py` ask for codec; retirement ledger row `TQ-1` | **PR 2** | `COMPARISON_E2E=1 pnpm --filter web test:e2e e2e/pair-trading-pair.spec.ts e2e/pair-trading-screen.spec.ts e2e/pair-trading-section.spec.ts e2e/pair-trading-supply.spec.ts` (on Linux in CI and locally) + `pnpm --filter web test -- e2e-inventory-guard` | Unset `DEFAULT_CODEC` in `serve()` (or leave `if not ON_WINDOWS:` in `supply.py:283`) on Linux -> tests fail loudly (no skip!) with `stored CoinGecko file unreadable` / `supply_seeded === false` |
| **E-1 #5** (`F19`, `F30`, `QD-5`, `QD-22`) | `time-machine` standing clock around `seed()` and `serve()`; flaky tests (`screener.spec.ts:103`, Conditions hour-boundary) root-caused & fixed; `retries: 0`; 3 consecutive full runs at 2 times of day (one crossing an hour boundary) | **PR 2** | `uv run --project api pytest api/tests/tooling_guards/test_e2e_determinism.py` + 3 full `pnpm --filter web test:e2e` runs (2 times of day, 1 across hour boundary) | Remove `time_machine.travel` from `serve()` -> `test_e2e_determinism.py` fails when comparing two runs separated by time; set `retries: 1` in `playwright.config.ts` -> guard fails |
| **E-1 #6** (`F19`, `Q-G1`) | Sharded Playwright E2E in `.github/workflows/ci.yml` on production build (`next build` + `build:islands` -> `next start`), seeded once & shared across ~8 shards + cached Chromium, total CI <= 15 min | **PR 3** | GitHub Actions CI run on PR 3 head SHA: all `e2e-build`, `e2e (1..8/8)`, `e2e-isolated` green, total duration <= 15 min | Break a route or island build (e.g. throw in a page component) -> `e2e` shard fails in CI; switch `webServer` back to `next dev` in CI mode -> `test_ci_workflow_guard.py` fails |
| **E-1 #7** | Guard names all required jobs/steps that `.github/workflows/ci.yml` must keep (extensible by Step C) | **PR 3** | `uv run --project api pytest api/tests/tooling_guards/test_ci_workflow_guard.py` | Delete the `e2e` job or `build islands` step from an in-memory/temp copy of `ci.yml` -> guard fails |
| **E-1 #8** | One shared browser test base (`web/e2e/test-base.ts`) listening **before** navigation: sets palette & Quant Mode, fails on `console.error`, `pageerror`, hydration mismatch, or HTTP >= 400 unless on per-test allowlist with reason | **PR 1** | `pnpm --filter web test -- e2e-inventory-guard` + unit/self-test spec in `web/e2e/` verifying each failure hook | Plant (a) `console.error("planted")`, (b) `throw new Error("planted")` via `pageerror`, (c) hydration mismatch warning, (d) un-allowlisted HTTP 500 response -> test base fails each one; import `@playwright/test` directly in a spec -> `e2e-inventory-guard.test.ts` fails |
| **E-1 #9** (`F27`, `QD-18`, `PT-22`) | `humanClick` (stepped pointer move + 100 ms rest, plus `E2E_HUMAN_CLICK_ALL=1` deep-set switch) used for "Anchor here" & chart/hover controls; "Anchor here" repaired to work by hand and show target date | **PR 1** | `COMPARISON_E2E=1 pnpm --filter web test:e2e e2e/pair-trading-pair.spec.ts -g "Anchor here"` + `pnpm --filter web test -- PairView` | Revert `PairView.tsx` last-cursor retention -> UI-30 test using `humanClick` turns red immediately (reproducing F27) |
| **D-51** | Verbatim D-51 recorded in `process/context/decisions.md` and activated in `process/context/north-star.md` in first E-1 build PR | **PR 1** | Diff check against `governance-d39-d42-draft.md` lines 457–480 + D-12 byte-budget check | Missing or altered D-51 rule text caught by fresh reviewer diff check |
| **Q-G1** (Exit Gate) | Every browser test file in >= 1 CI run list; 0 un-allowlisted skips; all run in CI on production build; 3 consecutive full runs pass | **PR 3** (closes Q-G1) | Full CI green on PR 3 head + `e2e-inventory-guard` + `route-inventory-guard` + `test_ci_workflow_guard` + 3-run proof from PR 2 | (1) Unlisted spec file, (2) unlisted `test.skip`, (3) page missing from `route-inventory.ts` — all three proven to fail |

---

## 6. Risks and Mitigations

1. **`NEXT_PUBLIC_API_BASE_URL` baked into `next build` for `D18_E2E` and `COLLECTOR_E2E`:**
   - Because Next.js inlines `NEXT_PUBLIC_API_BASE_URL` at build time, `e2e-build` builds with `http://127.0.0.1:8003`. In `e2e-isolated`, `daily-data-gap.spec.ts` and `collector-status.spec.ts` run **sequentially** (never concurrently) with `E2E_API_PORT=8003` so both reuse the exact same production build artifact cleanly.
2. **Absolute paths in `comparison_e2e` manifest/config across CI jobs:**
   - `e2e-build` seeds into a fixed POSIX path (`/tmp/mysite-e2e-seed`), and every `e2e` shard unpacks the artifact to `/tmp/mysite-e2e-seed` before running `comparison_e2e serve` — matching the spec's verified approach (61 tests passed on unpacked data).
3. **CI wall-clock budget (<= 15 minutes):**
   - If 8 shards + build + Chromium cache restore exceeds 15 minutes on GitHub-hosted runners, increase the matrix shard count (e.g. 10 or 12) rather than dropping any spec or weakening checks.
4. **Shared-file collision with Claude's R1 (`api/pyproject.toml`, `api/uv.lock`):**
   - PR 1 is deliberately structured to avoid `api/pyproject.toml`, `api/uv.lock`, and `.github/workflows/ci.yml`. PR 2 waits for R1 to merge before touching `api/pyproject.toml` and `api/uv.lock`.
5. **Pre-existing console errors or 4xx responses surfaced by the new strict `test-base.ts`:**
   - Migrating all 30 specs to `test-base.ts` in PR 1 may surface real silent console errors or unexpected 4xx calls. Each one is either fixed if trivial/test-side, or explicitly documented on the per-test allowlist with a written reason if intentional (e.g. error-state tests).

---

## 7. Validate Contract (To Be Completed by Fresh Validation Session per D-53)

- **Validator:** _(fresh Claude session — not the builder)_
- **Gate:** `PENDING`
- **Checked against:** `origin/claude/quant-step1-specs:process/research/specs/step-Q-ui-craft-and-verification-spec.md` and `origin/main`
- **Required gates for EXECUTE:**
  - [ ] Plan validation `Gate: PASS`
  - [ ] Role-update PR (`CLAUDE.md` / `AGENTS.md`) merged
  - [ ] Owner explicit `ENTER EXECUTE MODE`
