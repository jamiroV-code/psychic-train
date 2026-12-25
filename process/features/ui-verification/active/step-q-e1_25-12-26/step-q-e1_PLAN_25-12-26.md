---
name: plan:step-q-e1
description: "Implementation plan for Step Q early part E-1 (Browser tests that run, 3 PRs): shared E2E base with frozen browser clock, humanClick + Anchor here fix, unlisted specs & B2_E2E mode, inventory/skip guards, cross-platform CoinGecko test codec, standing clock + flake fixes, and sharded production-build Playwright CI."
date: 25-12-26
feature: ui-verification
complexity: COMPLEX
status: PLANNED
base_commit: d6892964
spec_source: "origin/claude/quant-step1-specs:process/research/specs/step-Q-ui-craft-and-verification-spec.md"
---

# Step Q, Early Part E-1: Browser Tests That Run — Implementation Plan

- **Date:** 25-12-26 (repaired after D-53 independent plan checks r1–r3; `Gate: PASS` in `e1-plan-check-r3_25-12-26.md`)
- **Status:** `IN_PROGRESS` (owner `ENTER EXECUTE MODE`; N5 and N6 fixed before PR 1 build)
- **Base commit verified against:** `origin/main` `d6892964` (PR #359)
- **Builder:** Antigravity (separate clone `agy-lane`; never touches the live checkout `C:\Users\jamir\Documents\my_site`)
- **Spec references:** `step-Q-ui-craft-and-verification-spec.md` §(c) E-1 (L466–498), findings `F18`, `F19`, `F27`, `F28`, `F30`, defects `QD-4`, `QD-5`, `QD-18`, `QD-19`, `QD-22` (+ `PT-22` anchor fix), exit gate `Q-G1` (L1105), governance `D-50` & `D-51` (`governance-d39-d42-draft.md` L437–479), retirement ledger schema (`step-C-repository-cleanup-spec.md` §(d) L142–146).

---

## 1. Context, Goals, and Preconditions

### Goal
Make the entire browser E2E suite deterministic, cross-platform, complete, and enforced in CI on a production Next.js + Svelte islands build in at most 15 minutes — before Step 3 starts (and at the latest before Step 3 closes gates `S3-G5`, `S4-G7`, `S4-G11`).

### Entry Preconditions Before Any E-1 Code PR Opens
1. **Plan validation (`D-53`):** A fresh Claude session re-checks findings N1–N4 against the Step Q spec and `origin/main` and writes `Gate: PASS` in the Validate Contract (§7).
2. **Role-update PR:** A small prerequisite PR updating `CLAUDE.md` and `AGENTS.md` (recording Antigravity as builder and Gemini as reviewer, with owner diff review) must merge before E-1 PR 1 opens.
3. **Owner approval:** Explicit `ENTER EXECUTE MODE` from the owner after `Gate: PASS`.
4. **Shared-file lock discipline:** Only one open PR at a time may touch any of:
   - `.github/workflows/ci.yml`
   - `api/uv.lock` / `api/pyproject.toml`
   - `web/components/shell/AppNav.tsx`
   - `web/e2e/route-inventory.ts`
   - `process/context/current-state.md`
   - `process/MASTER-PLAN.md`

   Per `big-upgrade-map.md` L68–70, every build PR updates `process/MASTER-PLAN.md` (row P18) and `process/context/current-state.md`. Therefore:
   - **PR 1** touches `process/context/current-state.md` and `process/MASTER-PLAN.md` (plus `decisions.md`, `north-star.md`, and new `retirement-ledger.md`). Because Claude's Step R phase R1 build PR will also update `current-state.md` and `MASTER-PLAN.md` (alongside `api/pyproject.toml` and `api/uv.lock`), **PR 1 MUST NOT open until Claude's R1 PR merges** (or no other open PR touches `current-state.md` / `MASTER-PLAN.md`).
   - **PR 2** touches `api/pyproject.toml`, `api/uv.lock`, `process/context/current-state.md`, `process/MASTER-PLAN.md`, and `process/context/retirement-ledger.md`: opens only after PR 1 (and R1) have merged.
   - **PR 3** touches `.github/workflows/ci.yml`, `process/context/current-state.md`, and `process/MASTER-PLAN.md`: opens only after PR 1 and PR 2 have merged, with no other open PR touching `ci.yml`, `current-state.md`, or `MASTER-PLAN.md`.

### Explicit Non-Goals and Boundaries
- **No layout, visual, or copy redesign** (belongs to E-2 and Q-2/Q-3). The only UI behavior change is repairing the broken "Anchor here" control (`F27` / `QD-18` / `PT-22`) so `humanClick` passes and the control names its target date.
- **No `retries > 0`** in Playwright config; flakes are root-caused and fixed.
- **No new production dependencies** (`time-machine` is a `dev` dependency only, version >= 3 days old).
- **Not touched:** `api/execution/`, database schemas, data file formats, collectors/schedules, `no_verdict.py`, `AppNav.tsx`, `web/e2e/route-inventory.ts`, `BtcLegChart.tsx` (D-35), live checkout `C:\Users\jamir\Documents\my_site`.
- **D-12 caps:** Do not grow `CLAUDE.md`, `AGENTS.md`, or the router section of `process/context/all-context.md`.

---

## 2. Grounding Against `origin/main` (`d6892964`)

Verified directly against `origin/main` on 25-12-26:

1. **E-1 Item 1 is already complete (PR #355):**
   - `web/playwright.config.ts` already includes `"perp-label-scope.spec.ts"` (L21–29).
   - The route inventory lives at **`web/e2e/route-inventory.ts`** (not `web/lib/route-inventory.ts`) and already includes `/pair-trading/timeline`.
   - `web/lib/__tests__/route-inventory-guard.test.ts` already runs in CI (`vitest`) and fails if any `web/app/**/page.tsx` is missing from `createRouteInventory()`, if a planted page goes undetected, or if `"perp-label-scope.spec.ts"` is dropped from `playwright.config.ts`.
2. **Five unlisted E2E specs (`F18` / `QD-4`):**
   - `web/e2e/` contains 30 `*.spec.ts` files. `playwright.config.ts` runs 24 in standard `COMPARISON_E2E=1` mode + 1 (`daily-data-gap.spec.ts`) in `D18_E2E=1` mode = 25 listed.
   - Five files are in no CI run list:
     - `web/e2e/narrative.spec.ts` — already imports `API_BASE_URL` from `./fixture-config`; simply omitted from `testMatch`.
     - `web/e2e/perp.spec.ts` — reads stale `path.join(__dirname, ".fixture-manifest.json")` (L37) and imports `API_BASE_URL` from `../playwright.config` (L4) instead of `./fixture-config` (`E2E_FIXTURE_MANIFEST`, `API_BASE_URL`).
     - `web/e2e/regime.spec.ts` — reads stale `path.join(__dirname, ".fixture-manifest.json")` (L30) instead of `E2E_FIXTURE_MANIFEST`.
     - `web/e2e/pairs.spec.ts` — reads stale `path.join(__dirname, ".fixture-manifest.json")` (L54) instead of `E2E_FIXTURE_MANIFEST`.
     - `web/e2e/collector-status.spec.ts` — already uses the existing **`B2_E2E=1`** mode (`collector-status.spec.ts:70` and `:198`), invoked by `api/tests/cycle/acceptance.py:150` (`env.update(B2_E2E="1", ...)`) and pinned by `api/tests/cycle/test_ui_wiring.py:33`. Its 4 cycle tests are only defined when `CYCLE_E2E_ROOT` is set (`collector-status.spec.ts:8–10`), so the `B2_E2E=1` run in CI covers the non-cycle B2 tests only.
   - `web/playwright.live.config.ts` exists for read-only live-site checks (`pair-trading-layout.spec.ts`) and **must not count** toward CI coverage.
3. **Five Windows-only skipped tests (`F28` / `QD-19`):**
   - `api/data/pair_trading/coingecko_store.py:34` already exposes `DEFAULT_CODEC = None` (falls back to `DpapiCodec`, which raises `OSError` off `win32`).
   - Four seed modules check raw OS instead of codec availability:
     - `api/scripts/pair_trading_seed/supply.py:132, 232, 283` (`ON_WINDOWS`)
     - `api/scripts/pair_trading_seed/conditions.py:32, 99` (`ON_WINDOWS`)
     - `api/scripts/pair_trading_seed/pair.py:209` (`os.name == "nt"`)
     - `api/scripts/pair_trading_seed/section.py:230` (`not supply.ON_WINDOWS`; note `section.py:86` is a live-root safety guard and stays untouched)
   - Five `test.skip(...)` calls exist in `web/e2e/`:
     - `web/e2e/pair-trading-pair.spec.ts:143`
     - `web/e2e/pair-trading-screen.spec.ts:456`
     - `web/e2e/pair-trading-section.spec.ts:520`
     - `web/e2e/pair-trading-supply.spec.ts:47` and `:86`
4. **Standing clock (`F30` / `QD-22`) and `time-machine`:**
   - `api/tests/comparison_e2e.py:79–99` patches only 4 clock hooks in `serve()` (`ccxt_adapter._now`, `lse_adapter._now`, `ccxt_adapter._host_time`, `onchain_response._utcnow`) and does **not** freeze wall-clock time in `seed()` or `serve()`.
   - Seeders call real `datetime.now(timezone.utc)` directly (`api/scripts/seed_e2e_pair_trading.py:52`, `api/scripts/pair_trading_seed/screen.py:158`, `api/scripts/pair_trading_seed/supply.py:219`, etc.).
   - `time-machine` is not yet in `api/pyproject.toml` `[dependency-groups].dev`.
5. **"Anchor here" bug (`F27` / `QD-18` / `PT-22`):**
   - `web/islands/pair-trading-ratio.svelte:71` runs `onpointerleave={() => report(null)}`, clearing `cursorMs` on `useEpochSync` the moment the pointer leaves the chart to travel to the button.
   - `web/components/pair-trading/pair/PairView.tsx:145–148` reads `bus?.get().cursorMs ?? null` on click, which is already `null` for a real mouse; button text is bare `"Anchor here"` with no date.
   - `web/e2e/pair-trading-pair.spec.ts:285–287` passed only because Playwright teleported directly from `mouse.move` to `pt-anchor-here.click()` without moving across the chart edge.
6. **Existing flake backlog (`F19` / `QD-5`) and legacy fixtures:**
   - `process/general-plans/backlog/screener-weekly-bars-flake_NOTE_28-09-26.md` documents `web/e2e/screener.spec.ts:103` ("weekly bars are Monday 00:00 UTC") failing intermittently in full-suite runs.
   - `web/e2e/offline-fixture.ts` is currently imported by 11 spec files; PR 1 performs a clean cutover to `web/e2e/test-base.ts` and deletes `offline-fixture.ts`.
   - `process/context/retirement-ledger.md` does not yet exist on `main`.

---

## 3. Governance: D-50 and D-51 (Both Recorded in PR 1)

PR 1 appends **D-50** and **D-51** **word for word** from `origin/claude/quant-step1-specs:process/research/specs/governance-d39-d42-draft.md` (L437–455 and L457–479) into `process/context/decisions.md` (so D-51's "Extends D-50" points to an already-recorded decision and D-50 is recorded with the first PR that creates `process/context/retirement-ledger.md`), moves the D-51 row in `process/context/north-star.md` from "The big upgrade: approved, not built" to active/in-force, creates `process/context/retirement-ledger.md` in Step C §(d) format, and updates `process/MASTER-PLAN.md` (row P18) and `process/context/current-state.md`:

> ### D-50 What may be removed, and how (APPROVED 22-12-26 by the owner; specified in `step-C-repository-cleanup-spec.md` r3.2)
>
> **Decision:** Nothing on the protected list is removed, and no protected record is changed. Removal needs the four proofs and an approved deletion list. Every temporary item gets a row in the retirement ledger with a condition one can check. Git history is not rewritten; branches that hold unique work are tagged before removal. Allowlist pins and checks may get stricter, not looser, without an owner decision. CI may use Ruff (`F401` and `F841` only), Knip and gitleaks. This changes the note in `ci.yml` that the repository has no linter, for these checks only.
>
> - **Protected list, four proofs, ledger:** sections (b), (c) and (d) of the Step C spec.
> - **Amends D-12:** the ceiling "`CLAUDE.md` 16,000" becomes "`AGENTS.md` 12,000 and `CLAUDE.md` 1,000". The total of 56,000 stays.
> - **Amends D-8:** both entry sets start with `AGENTS.md`, loaded through `CLAUDE.md` by one `@` import. The block that had to be identical in both files then exists once. D-8 rejected `@` imports because they pulled in extra documents; this one brings only the instruction text itself.
> - **When the amendments take effect:** with the Step C PR that rewrites the two files (phase C4), after the owner's diff check. Until then the present ceilings and the identical block apply.
> - **Must not be weakened:** D-28 and D-37 (changed by the ops spec, not here), D-35, D-39 (no trial, vintage or archive row is removed).
> - **Why:** the owner wants a clean repository after the upgrade without losing failed trials, history or emergency code.
> - **Status:** **APPROVED 22-12-26 by the owner** (C-Q2 to C-Q6, option A each). Recorded in `decisions.md` with the first build PR that adds a ledger row, at the latest with Step C phase C0. Extended by D-51 (23-12-26): more tools allowed in CI.

> ### D-51 Pages that answer first, and checks that run (APPROVED 23-12-26 by the owner; specified in `step-Q-ui-craft-and-verification-spec.md` r3.1)
>
> **Decision:**
> 1. Every page answers one question. Its main surface starts within the first screen budget. The numbers in the budget files may get stricter, not looser, without an owner decision.
> 2. A setting that changes how a number is calculated is visible whenever it is away from its default. Rows that are left out are counted. No control, number or panel disappears without the owner's yes.
> 3. A page says in words what is late and since when. A code or a colour alone is not enough.
> 4. Numbers and dates are written by one shared file, in one language, never in the browser's.
> 5. Every test that needs no network and no real account runs in CI. The exceptions stand on a written list with their reason, and a test file that no list names fails. Every visible promise in an approved UI spec has a check, or a line on the owner's list.
> 6. CI may use, next to D-50: Ruff's bug rules, Biome for two React hook rules, `svelte-check`, Schemathesis and Playwright. No formatter, no scheduled job, no paid service.
> 7. The capital limit of Step 11 is not raised until the tests of `api/execution/` have been measured on the running version, with nothing unread. The owner signs this in the rollout checklist, per commit.
>
> - **Extends D-50**, which allows only Ruff `F401` and `F841`, Knip and gitleaks in CI.
> - **Changes S34-Q4:** Workbench stands in the group Research and not after System (Q-D2). Until Q-2 builds the groups it stands where Step 4 puts it.
> - **Leaves as they are:** D-2, D-12, D-28, D-33 to D-36, D-39, D-40, D-42, D-44, D-47.
> - **Why:** pages that show their settings before their data, 91 flaws found on the live site, and tests that existed and never ran.
> - **Alternatives not chosen:** section (m) of the Step Q spec, column B.
> - **Status:** **APPROVED 23-12-26 by the owner**, all seven rules (rule 7 was asked on its own, Q-D8). Recorded in `decisions.md` with the first build PR of Step Q, which is the early part. Rule 7 is also in Step 11 (b3) and L15.

---

## 4. Three-PR Delivery Plan

### PR 1 — Shared E2E Base (with Frozen Browser Clock), `humanClick` + "Anchor here" Fix, Unlisted Specs & `B2_E2E` Mode, Inventory/Skip Guards, D-50 & D-51 Governance
**Branch:** `agy/step-q-e1-pr1-base-guards`  
**Shared files touched:** `process/context/current-state.md`, `process/MASTER-PLAN.md` (waits for Claude's R1 PR to merge before opening; does **not** touch `.github/workflows/ci.yml`, `api/pyproject.toml`, `api/uv.lock`, `AppNav.tsx`, or `web/e2e/route-inventory.ts`).

**Changes:**
1. **Governance, retirement ledger, and context (`D-50`, `D-51`):**
   - Append verbatim `D-50` and `D-51` to `process/context/decisions.md`.
   - Move the `D-51` row in `process/context/north-star.md` to active/in-force.
   - Create `process/context/retirement-ledger.md` using the Step C §(d) schema (`Id | Item | Created by | May go when | Proof | Status`) and record row `TQ-0` for the temporary 5 F28 entries in `web/e2e/skipped-tests-allowlist.json` (`May go when`: E-1 PR 2 ships the cross-platform `DEFAULT_CODEC` test codec and removes all 5 `test.skip` calls).
   - Update `process/context/current-state.md` and `process/MASTER-PLAN.md` (row P18) within D-12 byte limits.
2. **Shared browser test base (`web/e2e/test-base.ts`) — clean cutover (delete `web/e2e/offline-fixture.ts`):**
   - Migrate all 11 specs currently importing `./offline-fixture` and all remaining specs importing `@playwright/test` directly to import `test`, `expect`, `humanClick`, `humanHover`, and `installBaseHooks` from `./test-base`. Delete `web/e2e/offline-fixture.ts` (no re-export shim).
   - Export `installBaseHooks(page, options?)` used automatically by the default `page` fixture **and** called on any manually created page/context so every page gets identical hooks without double-installing.
   - Auto-fixture registers listeners and state **before** any `page.goto()`:
     - **Mode-aware frozen browser clock (`E-1 #5`, `F30`):** installs Playwright's fake clock (`await page.clock.install({ time: new Date(resolvedEpoch) })`) before navigation for `COMPARISON_E2E=1` and `D18_E2E=1` (reading `clock.json` under `E2E_CACHE_ROOT` if present so scenario clock advances stay synchronized with the browser, else `E2E_EPOCH` `2026-11-27T17:30:00.000Z`). **Skips** `page.clock.install` when `CYCLE_E2E_ROOT` is set (real-time finished cycle acceptance via `api/tests/cycle/acceptance.py --ui`). In PR 1, also skips `page.clock.install` for `B2_E2E=1` because `collector_status_e2e.py:48` still seeds with real `datetime.now(UTC)` until PR 2 adds `time-machine`; PR 2 then freezes non-cycle `B2_E2E=1` on **both** server and browser at `E2E_EPOCH` so only `CYCLE_E2E_ROOT` skips clock installation.
     - **Existing per-test clock installs (all 6 sites on `main`):**
       - `web/e2e/freshness-all-pages.spec.ts:96` and `:200` — remove the duplicate `await page.clock.install(...)` calls on the default `page` fixture (keeping all `page.clock.runFor(...)` calls intact; `runFor` operates on the clock installed by `test-base.ts`).
       - `web/e2e/pair-trading-headlines.spec.ts:69` — remove the redundant `await page.clock.install()` call (which would otherwise reset the page clock to wall time) while keeping `await page.clock.runFor(61_000)` at L79 on the epoch clock installed by `test-base.ts`.
       - `web/e2e/chart-comparison.spec.ts:274` (`other` in `browser.newContext()`), `:386` (`page` in touch `browser.newContext()`), and `:734` (`tp` in `touchCtx`) — replace the raw `await <newPage>.clock.install(...)` calls with `await installBaseHooks(<newPage>)` so manually created pages/contexts receive the exact same frozen clock, loopback guard, and error listeners without double-installing (keeping `page.clock.runFor(60000)` at L287 intact).
     - **Loopback-only network enforcement:** allows only `localhost`, `127.0.0.1`, `[::1]` and asserts zero entries in `attempts.jsonl`.
     - **Pre-navigation UI state:** sets `localStorage["justowling.palette"]` (default `"paper"`, overridable per test/describe) and Quant Mode preference (`pt.quantMode`) via `page.addInitScript` before navigation.
     - **Strict runtime error assertions:** fails the test on any `pageerror` (uncaught exception), any `console.error`, any React/Next hydration mismatch (removing the silent `hydration-mismatch` ignore from `freshness-all-pages.spec.ts:26`), or any HTTP response with `status >= 400`.
     - **Per-test allowlist fixture:** `allowExpectedErrors: { console?: RegExp[]; http?: { url: RegExp; status: number }[]; reason: string }` for tests that intentionally trigger 4xx/5xx/error states (e.g. 31st coin cap, unreadable layout, unreachable API, simulated failed source).
   - **Self-test mechanism (no `test.fail()` or `test.skip()` in `web/e2e/`):** add `web/e2e-self-tests/test-base-hooks.spec.ts` + `web/e2e-self-tests/playwright.selftest.config.ts` (outside `web/e2e/`, so it never pollutes the production E2E suite or triggers the skip guard) driven by `pnpm --filter web test:e2e-selftest`. Each self-test spawns Playwright against a local static/fixture page with one planted fault (`console.error`, uncaught `pageerror`, hydration mismatch, un-allowlisted HTTP 500, and unfrozen `Date.now()`) and asserts that `test-base.ts` exits non-zero with the matching failure message (and passes when the error is declared on `allowExpectedErrors` with a reason). For the browser clock, the self-test asserts `Math.abs(Date.now() - Date.parse(E2E_EPOCH)) <= 5_000` (since `page.clock.install` lets virtual time tick forward as timers run, whereas an uninstalled real clock is weeks/months away) and also verifies `CYCLE_E2E_ROOT` passthrough mode (browser clock is not frozen at `E2E_EPOCH`).
3. **`humanClick`, `humanHover` + "Anchor here" repair (`F27` / `QD-18` / `PT-22` / `E-1 #9`):**
   - Export `humanClick(page, locator)` from `web/e2e/test-base.ts`: resolves bounding box, moves pointer in steps (`steps: 10`) to the target center, rests `100 ms`, then clicks.
   - Export `humanHover(page, locator)` from `web/e2e/test-base.ts`: resolves bounding box, moves pointer in steps (`steps: 10`) to the target center, and rests `100 ms` **without clicking** (for hover-only assertions where clicking would mutate state such as toggling a legend).
   - Support env toggle `E2E_HUMAN_CLICK_ALL=1` (for the Step Q §(e) deep set) that routes all `locator.click()` / `page.click()` calls through `humanClick`.
   - Convert all existing "Anchor here", chart-pointer, and hover/disclosure-menu interactions to `humanClick` / `humanHover`:
     - `web/e2e/pair-trading-pair.spec.ts:287` (`humanClick` on `pt-anchor-here` after chart hover, UI-30) — **first verify it turns red on unpatched `PairView.tsx`** (reproducing F27).
     - `web/e2e/chart-comparison.spec.ts` (`humanClick` for chart tag/legend clicks & chart pointer interactions around L141–180, L489, L706–716).
     - `web/e2e/pair-trading-timeline.spec.ts` (`humanClick` on timeline marks/lanes and hover-triggered inspector controls).
     - `web/e2e/pair-trading-timetable-gestures.spec.ts` (`humanClick` on chart controls around zoom/gesture preview).
     - `web/e2e/pair-trading-interactions.spec.ts` (`humanClick` on disclosure/menu controls `pt-screen-details`, `pt-line-list`, leg/filter controls).
     - `web/e2e/pair-trading-screen.spec.ts:543` (`humanHover` — **not** `humanClick` — on `pt-coin-row-${symbol}` for the `data-hover="true"` scatter-link assertion).
     - `web/e2e/onchain.spec.ts:433` (`humanHover` — **not** `humanClick` — on `onchain-toggle-ethereum` for the hover-spotlight opacity check without toggling the legend).
     - *(Note: the "Control without effect" sweep from Step Q §(d) stays with Q-3 and will reuse `humanClick`.)*
   - Repair `web/components/pair-trading/pair/PairView.tsx`: retain the last non-null pointed bar timestamp (`lastCursorMs`) when the pointer leaves the chart so clicking "Anchor here" sets `tl_anchor` to that bar, and render the target date/time on or beside the "Anchor here" control (`PT-22`) while keeping live hover crosshair clearing on `onpointerleave` intact.
   - Add unit tests in `web/components/pair-trading/pair/__tests__/PairView.test.tsx` proving both (a) pointer-leave retention sets `tl_anchor` and (b) the "Anchor here" control displays the pointed bar's date.
4. **Unlisted E2E specs & existing `B2_E2E` mode (`F18` / `QD-4` / `E-1 #2`):**
   - Fix `web/e2e/perp.spec.ts`, `web/e2e/regime.spec.ts`, and `web/e2e/pairs.spec.ts` to read `E2E_FIXTURE_MANIFEST` (and `API_BASE_URL` for `perp.spec.ts`) from `./fixture-config` instead of stale `path.join(__dirname, ".fixture-manifest.json")`.
   - Add `"narrative.spec.ts"`, `"perp.spec.ts"`, `"regime.spec.ts"`, and `"pairs.spec.ts"` to standard `testMatch` in `web/playwright.config.ts`.
   - **Reuse `B2_E2E=1`** (preserving `collector-status.spec.ts:70` & `:198`, `api/tests/cycle/acceptance.py:150`, and `api/tests/cycle/test_ui_wiring.py:33` unchanged):
     - Extend `web/e2e/fixture-config.ts` to accept exactly one of `COMPARISON_E2E=1`, `D18_E2E=1`, or `B2_E2E=1` (with dedicated default isolated ports for `B2_E2E`, e.g. `8005` / `3104`, while honoring caller-supplied `E2E_API_PORT` / `E2E_WEB_PORT` / `E2E_CACHE_ROOT` used by `api/tests/cycle/acceptance.py:150`).
     - Wire `B2_E2E=1` in `web/playwright.config.ts` (`testMatch: "collector-status.spec.ts"`, `webServer` running `api.tests.collector_status_e2e` seed + serve), `web/test-e2e-routing.mjs`, and `web/test-e2e.mjs`. In `web/test-e2e.mjs`, the B2 runner explicitly `delete`s `CYCLE_E2E_ROOT` (just as `test-e2e.mjs` already `delete`s `D18_E2E` and `COMPARISON_E2E`) so a stray environment variable can never silently switch `pnpm test:e2e` / CI `e2e-isolated` into cycle mode (`api/tests/cycle/acceptance.py:152` calls `pnpm exec playwright test` directly and is unaffected).
     - Note: the 4 cycle tests in `collector-status.spec.ts` are only defined when `CYCLE_E2E_ROOT` is set (`collector-status.spec.ts:8–10`), so the `B2_E2E=1` CI run covers the non-cycle B2 tests; `python -m api.tests.cycle.acceptance --ui` wiring remains verified by `api/tests/cycle/test_ui_wiring.py`.
   - If any individual test inside those 5 files is genuinely superseded by a newer spec, document an explicit 1-to-1 replacement table in the PR description naming the exact replacement test; never silently drop coverage.
5. **E2E inventory, skip, retries, and base-import guard (`E-1 #3`, `D-51 #5`, `Q-G1`):**
   - Add `web/e2e/skipped-tests-allowlist.json` (in PR 1, holds only the 5 temporary `F28` entries tracked by ledger row `TQ-0`; PR 2 empties it to `[]`).
   - Add `web/lib/__tests__/e2e-inventory-guard.test.ts` (runs in CI `vitest`):
     - Scans all `web/e2e/*.spec.ts` files on disk and asserts every file appears in at least one CI-executed mode of `web/playwright.config.ts` (`COMPARISON_E2E`, `D18_E2E`, or `B2_E2E`). Explicitly ignores `playwright.live.config.ts`.
     - Scans all `web/e2e/*.spec.ts` files and bans **every** skip/disable/focus form unless matched by an entry with non-empty `reason` in `web/e2e/skipped-tests-allowlist.json`: `test.skip`, `test.fixme`, `test.fail`, `test.only`, `test.describe.skip`, `test.describe.fixme`, `test.describe.only`, `testInfo.skip(`, `test.info().skip(`, `test.info().fixme(` (both unconditional and conditional `test.skip(cond, ...)`). Also fails on stale allowlist entries that no longer exist.
     - Asserts `retries: 0` in `web/playwright.config.ts`.
     - Asserts every `web/e2e/*.spec.ts` imports `test` from `./test-base` (not directly from `@playwright/test` and not from deleted `./offline-fixture`).

---

### PR 2 — Cross-Platform CoinGecko Test Codec (`F28`), Standing Clock (`F30`), and Flake Root-Cause Fixes (`F19`)
**Branch:** `agy/step-q-e1-pr2-codec-clock-flakes`  
**Shared files touched:** `api/pyproject.toml`, `api/uv.lock`, `process/context/current-state.md`, `process/MASTER-PLAN.md` (opens only after PR 1 and R1 have merged).

**Changes:**
1. **Cross-platform CoinGecko test codec (`F28` / `QD-19`):**
   - Add a deterministic test-only codec helper in `api/tests/comparison_e2e.py` (reversible non-plaintext encoding, used strictly inside `COMPARISON_E2E=1` fixture mode).
   - Install it on `coingecko_store.DEFAULT_CODEC` in **both** `api/tests/comparison_e2e.py:seed()` and `serve()`.
   - Update all four OS-gated seed checks to check codec availability (`coingecko_store.DEFAULT_CODEC is not None or ON_WINDOWS`) instead of raw `ON_WINDOWS` / `os.name == "nt"`:
     - `api/scripts/pair_trading_seed/supply.py:232, 283`
     - `api/scripts/pair_trading_seed/conditions.py:99`
     - `api/scripts/pair_trading_seed/pair.py:209`
     - `api/scripts/pair_trading_seed/section.py:230` (check `facts.get("supply", {}).get("supply_seeded") is False` instead of `not supply.ON_WINDOWS`)
   - Remove all 5 `test.skip(...)` calls in `web/e2e/pair-trading-pair.spec.ts:143`, `pair-trading-screen.spec.ts:456`, `pair-trading-section.spec.ts:520`, and `pair-trading-supply.spec.ts:47, 86`; replace them with hard assertions (`expect(facts().coingecko_seeded).toBe(true)` / `expect(facts().supply_seeded).toBe(true)`).
   - Empty `web/e2e/skipped-tests-allowlist.json` to `[]` (zero skipped browser tests).
   - Update `process/context/retirement-ledger.md`: mark `TQ-0` retired, and add row `TQ-1` for the temporary `DEFAULT_CODEC` E2E test codec (`May go when`: ops spec `e4` ships the cross-platform real CoinGecko codec and E2E switches to it with a test key).
2. **Standing clock with `time-machine` (`F30` / `QD-22`):**
   - Add `time-machine` (version >= 3 days old) to `api/pyproject.toml` `[dependency-groups].dev` and update `api/uv.lock` via `uv lock --project api`.
   - Wrap both `api/tests/comparison_e2e.py:seed()` and `serve()` in `time_machine.travel(EPOCH, tick=False)` (updating travel target dynamically when `clock.json` is written by `comparison_scenarios` `advance`/`transition` actions, matching `test-base.ts`'s browser clock).
   - Wrap both `api/tests/collector_status_e2e.py:seed()` and `serve()` in `time_machine.travel(E2E_EPOCH, tick=False)` **when `CYCLE_E2E_ROOT` is NOT set** (so `collector_status_e2e.py:48` seeds at `E2E_EPOCH`, while `seed_cycle` at `:178` keeps real `datetime.now(UTC)` in cycle mode). Enable `page.clock.install({ time: new Date(E2E_EPOCH) })` in `web/e2e/test-base.ts` for non-cycle `B2_E2E=1` as well, so browser and server match at `E2E_EPOCH` in `COMPARISON_E2E`, `D18_E2E`, and non-cycle `B2_E2E`, and both stay on real time only when `CYCLE_E2E_ROOT` is set.
   - Add checked-in allowlist `api/tests/tooling_guards/e2e_determinism_ignored_fields.json` listing the exact 3 permitted varying field kinds (`pid`, log file size, file write timestamps/mtimes; per Step Q spec L534).
   - Add `api/tests/tooling_guards/test_e2e_determinism.py`: reads `e2e_determinism_ignored_fields.json`, seeds and queries two independent `comparison_e2e` instances **and** two independent non-cycle `collector_status_e2e` instances at different real wall-clock instants, and asserts every non-listed field across all API responses is byte-identical.
3. **Root-cause and fix flaky browser tests (`F19` / `QD-5`):**
   - Reproduce and root-cause `web/e2e/screener.spec.ts:103` ("weekly bars are Monday 00:00 UTC") and any other test that fails across repeated full runs (including Conditions tab hour-boundary issues resolved by `time-machine`).
   - Fix root causes without weakening assertions or changing `retries: 0`.
   - Update `process/general-plans/backlog/screener-weekly-bars-flake_NOTE_28-09-26.md` with the root cause and fix commit.
   - **PR 2 dev-stack proof:** three consecutive full browser runs (`COMPARISON_E2E=1`, `D18_E2E=1`, `B2_E2E=1`) with 0 failures and 0 skips, executed at two different times of day, with at least one run crossing a full hour boundary.
   - Update `process/context/current-state.md` and `process/MASTER-PLAN.md` (row P18).

---

### PR 3 — Sharded Production-Build Playwright CI (`.github/workflows/ci.yml`) + CI Workflow Guard
**Branch:** `agy/step-q-e1-pr3-ci-playwright`  
**Shared files touched:** `.github/workflows/ci.yml`, `process/context/current-state.md`, `process/MASTER-PLAN.md` (opens only after PR 1 and PR 2 have merged; no other open PR touches `ci.yml`, `current-state.md`, or `MASTER-PLAN.md`).

**Changes:**
1. **Production-build & pre-seeded mode in `web/playwright.config.ts` and `web/e2e/fixture-config.ts`:**
   - Support `E2E_PREBUILT=1` (starts `pnpm start --hostname 127.0.0.1 --port ${WEB_PORT}` instead of `pnpm build:islands && pnpm dev ...`).
   - Support `E2E_PRESEEDED=1` (skips `comparison_e2e seed` in `webServer` when `E2E_CACHE_ROOT` already contains the unpacked pre-seeded artifact and `web/e2e/.pair-trading-manifest.json` is present).
   - Local developer invocation (`pnpm test:e2e`) continues to work unchanged with zero extra flags.
2. **Add browser test jobs to `.github/workflows/ci.yml` (`E-1 #6` / `Q-G1`):**
   - **`e2e-build` job** (`ubuntu-latest`):
     - `astral-sh/setup-uv@v3` + `uv sync --project api --frozen` (with uv cache).
     - `pnpm/action-setup@v4` (v10) + `actions/setup-node@v4` (node 22, pnpm cache) + `pnpm install --frozen-lockfile` in `web/`.
     - Builds production web + islands once: `NEXT_PUBLIC_API_BASE_URL=http://127.0.0.1:8003 pnpm --filter web build`.
     - Seeds once into fixed POSIX path: `COMPARISON_E2E=1 E2E_CACHE_ROOT=/tmp/mysite-e2e-seed uv run --project api python -m api.tests.comparison_e2e seed`.
     - Uploads artifacts `web-prod-build` (`web/.next`, `web/public/islands`) and `e2e-seed-data` (`/tmp/mysite-e2e-seed` + `web/e2e/.pair-trading-manifest.json`).
   - **`e2e` matrix job** (`ubuntu-latest`, `needs: [e2e-build]`, `fail-fast: false`, `shard: [1, 2, 3, 4, 5, 6, 7, 8]` — increase shard count if total CI exceeds 15 min, never drop tests):
     - `astral-sh/setup-uv@v3` + `uv sync --project api --frozen` (cached — required by `fixture-config.ts:20` and `comparison_e2e serve`).
     - `pnpm/action-setup@v4` + `actions/setup-node@v4` (node 22, pnpm cache) + `pnpm install --frozen-lockfile` in `web/`.
     - Restores cached Playwright Chromium (`~/.cache/ms-playwright`, keyed by `web/pnpm-lock.yaml`) + installs OS deps (`pnpm --filter web exec playwright install-deps chromium` / `install chromium` on cache miss).
     - Downloads `web-prod-build` and unpacks `e2e-seed-data` into the **exact same paths** (`/tmp/mysite-e2e-seed` and `web/e2e/.pair-trading-manifest.json`).
     - Runs `COMPARISON_E2E=1 E2E_PREBUILT=1 E2E_PRESEEDED=1 E2E_CACHE_ROOT=/tmp/mysite-e2e-seed pnpm --filter web exec playwright test --shard=${{ matrix.shard }}/8`.
     - Uploads Playwright traces/screenshots on failure (`if: failure()`).
   - **`e2e-isolated` job** (`ubuntu-latest`, `needs: [e2e-build]`):
     - Same `setup-uv` + `uv sync --project api --frozen`, `pnpm/action-setup` + `setup-node` + `pnpm install --frozen-lockfile`, Chromium cache restore, and `web-prod-build` download.
     - Runs sequentially on API port `8003` (matching `NEXT_PUBLIC_API_BASE_URL` baked into `web-prod-build`):
       1. `D18_E2E=1 E2E_PREBUILT=1 E2E_API_PORT=8003 pnpm --filter web test:e2e e2e/daily-data-gap.spec.ts`
       2. `B2_E2E=1 E2E_PREBUILT=1 E2E_API_PORT=8003 pnpm --filter web test:e2e e2e/collector-status.spec.ts`
   - Update the top comment block of `.github/workflows/ci.yml` to remove the outdated "Deliberately NOT here: Playwright E2E" note.
   - **Q-G1 production-build CI proof:** Run **three consecutive green CI runs** of the full workflow (all `e2e` shards + `e2e-isolated` + `api` + `web`) on the **exact PR 3 head SHA** (re-running the workflow), each run **<= 15 minutes**, and record all three GitHub Actions run IDs and durations in the PR 3 report.
3. **CI workflow guard (`E-1 #7`):**
   - Add `api/tests/tooling_guards/test_ci_workflow_guard.py`:
     - Parses `.github/workflows/ci.yml` and enforces `REQUIRED_JOBS` / `REQUIRED_STEPS` (extensible by Step C):
       - `api` (pytest shards 1/2, 2/2)
       - `web` (vitest, tsc, build islands)
       - `e2e-build` (`setup-uv`, `uv sync --project api --frozen`, `pnpm/action-setup`, `setup-node`, `pnpm install --frozen-lockfile`, `pnpm --filter web build`, `comparison_e2e seed`)
       - `e2e` (sharded Playwright matrix, `setup-uv`, `uv sync --project api --frozen`, `pnpm/action-setup`, `setup-node`, `pnpm install --frozen-lockfile`, `E2E_PREBUILT=1` / `next start`, never `next dev`)
       - `e2e-isolated` (`setup-uv`, `uv sync --project api --frozen`, `pnpm/action-setup`, `setup-node`, `pnpm install --frozen-lockfile`, `daily-data-gap.spec.ts` under `D18_E2E=1`, `collector-status.spec.ts` under `B2_E2E=1`)
       - `retries: 0` in `web/playwright.config.ts`
4. **Closeout context updates:**
   - Update `process/context/current-state.md` (CI checks list, E2E in CI, Q-G1 closed) and `process/MASTER-PLAN.md` (row P18: E-1 merged, Q-G1 closed).

---

## 5. Proof List (Every E-1 Rule, Finding, Defect, and Exit Gate)

Every row below maps a spec requirement to its PR, the exact test/command that proves it, and the **planted mistake** that must fail (demonstrated once in the PR that introduces the check).

| ID / Rule | Requirement Summary | Target PR | Test / Command That Proves It | Planted Mistake That Must Fail |
|---|---|---|---|---|
| **E-1 #1** (`F18`, `QD-3`, `PR #355`) | D-33 guard (`perp-label-scope.spec.ts`) in normal run, `/pair-trading/timeline` in `web/e2e/route-inventory.ts`, CI fails if a page is missing | Already on `main` (#355); verified in PR 1 | `pnpm --filter web test -- route-inventory-guard` | Plant `web/app/(group)/unvisited-scope-proof/page.tsx` not in `route-inventory.ts` (already tested in `route-inventory-guard.test.ts`); remove `"perp-label-scope.spec.ts"` from `playwright.config.ts` |
| **E-1 #2** (`F18`, `QD-4`) | 5 unlisted specs (`narrative`, `perp`, `regime`, `pairs`, `collector-status`) join CI-executed run lists (`perp`/`regime`/`pairs` use `E2E_FIXTURE_MANIFEST`; `collector-status` reuses `B2_E2E=1`) | **PR 1** | `COMPARISON_E2E=1 pnpm --filter web test:e2e e2e/narrative.spec.ts e2e/perp.spec.ts e2e/regime.spec.ts e2e/pairs.spec.ts` + `B2_E2E=1 pnpm --filter web test:e2e e2e/collector-status.spec.ts` | Re-introduce `path.join(__dirname, ".fixture-manifest.json")` in `web/e2e/perp.spec.ts` when no such file exists -> `perp.spec.ts` fails immediately; remove any of the 5 from `playwright.config.ts` -> `e2e-inventory-guard.test.ts` fails |
| **E-1 #2b** (`B2_E2E` cycle wiring & env hygiene) | Existing `python -m api.tests.cycle.acceptance --ui` wiring (`B2_E2E=1`, explicit isolated ports & `E2E_CACHE_ROOT`) remains intact; `web/test-e2e.mjs` deletes `CYCLE_E2E_ROOT` in its B2 runner | **PR 1** | `uv run --project api pytest api/tests/cycle/test_ui_wiring.py` + `pnpm --filter web test -- test-e2e-routing` | (a) Change `B2_E2E` env var name or reject caller-supplied `E2E_API_PORT` in `fixture-config.ts` / `acceptance.py` -> `test_ui_wiring.py` and `collector-status.spec.ts:70` fail; (b) pass stray `CYCLE_E2E_ROOT=/nonexistent` to `web/test-e2e.mjs` B2 runner -> env builder unit test / B2 run fails if `CYCLE_E2E_ROOT` is not stripped |
| **E-1 #3** (`F18`, `D-51 #5`, `Q-G1`) | Guard: every `web/e2e/*.spec.ts` stands in >= 1 CI run list (`playwright.live.config.ts` excluded); all skip/fixme/fail/only forms banned unless allowlisted with non-empty `reason`; `retries: 0`; `./test-base` import enforced | **PR 1** (allowlist emptied in **PR 2**) | `pnpm --filter web test -- e2e-inventory-guard` | (a) Plant unlisted `web/e2e/orphan-proof.spec.ts` (even if listed in `playwright.live.config.ts`) -> guard fails; (b) plant `test.skip("planted", ...)` or `test.info().skip()` not in allowlist -> guard fails; (c) leave an allowlist entry with empty `reason` -> guard fails; (d) plant conditional `test.skip(cond, "reason")` inside a test body -> guard fails; (e) set `retries: 1` in `playwright.config.ts` -> guard fails |
| **E-1 #4** (`F28`, `QD-19`) | 5 Windows-only CoinGecko tests run everywhere via `coingecko_store.DEFAULT_CODEC` test codec in both `seed()` & `serve()`; OS checks in `supply.py`, `conditions.py`, `pair.py`, `section.py` ask for codec; retirement ledger row `TQ-1` | **PR 2** | `COMPARISON_E2E=1 pnpm --filter web test:e2e e2e/pair-trading-pair.spec.ts e2e/pair-trading-screen.spec.ts e2e/pair-trading-section.spec.ts e2e/pair-trading-supply.spec.ts` (Linux + local) + `pnpm --filter web test -- e2e-inventory-guard` | Unset `DEFAULT_CODEC` in `serve()` (or leave `if not ON_WINDOWS:` in `supply.py:283`) on Linux -> tests fail loudly (no skip!) with `stored CoinGecko file unreadable` / `supply_seeded === false` |
| **E-1 #5** (`F19`, `F30`, `QD-5`, `QD-22`) | Standing clock at `E2E_EPOCH` on **both** browser (`test-base.ts` `page.clock.install`, mode-aware: skips when `CYCLE_E2E_ROOT` is set, and skips `B2_E2E` in PR 1 until PR 2 freezes B2 server) and server/seeder (`time-machine` in `comparison_e2e` and non-cycle `collector_status_e2e`); all 6 existing clock-install sites consolidated via `installBaseHooks`; checked-in `e2e_determinism_ignored_fields.json` (3 kinds); flaky tests (`screener.spec.ts:103`, Conditions) root-caused & fixed; `retries: 0`; 3 consecutive full runs at 2 times of day (1 across hour boundary) | **PR 1** (browser clock) + **PR 2** (server/seeder clock for comparison + B2 & flakes) | `uv run --project api pytest api/tests/tooling_guards/test_e2e_determinism.py` + `pnpm --filter web test:e2e-selftest` + 3 full `pnpm --filter web test:e2e` runs (2 times of day, 1 across hour boundary) | (a) Remove `page.clock.install` from `test-base.ts` -> self-test asserting `Math.abs(Date.now() - Date.parse(E2E_EPOCH)) <= 5_000` fails; (b) freeze clock even when `CYCLE_E2E_ROOT` is set -> `CYCLE_E2E_ROOT` passthrough self-test fails; (c) remove `time_machine.travel` from `comparison_e2e.serve()` or non-cycle `collector_status_e2e.seed()` -> `test_e2e_determinism.py` fails; (d) add an unlisted changing field to a response -> `test_e2e_determinism.py` fails |
| **E-1 #6** (`F19`, `Q-G1`) | Sharded Playwright E2E in `.github/workflows/ci.yml` on production build (`next build` + `build:islands` -> `next start`), seeded once & shared across ~8 shards + `e2e-isolated` (`D18_E2E`, `B2_E2E`) + `setup-uv` / `uv sync` / `pnpm` + cached Chromium, total CI <= 15 min | **PR 3** | 3 consecutive green GitHub Actions CI runs on PR 3 head SHA (each <= 15 min, run IDs recorded in PR report) | Throw in a page component -> `e2e` shard fails in CI; switch CI `webServer` back to `next dev` -> `test_ci_workflow_guard.py` fails |
| **E-1 #7** | Guard names all required jobs and steps (`api`, `web`, `e2e-build`, `e2e`, `e2e-isolated`, `setup-uv`, `uv sync --project api --frozen`, `setup-node`, `pnpm install --frozen-lockfile`, `next build`/`next start`, `retries: 0`) that `.github/workflows/ci.yml` must keep | **PR 3** | `uv run --project api pytest api/tests/tooling_guards/test_ci_workflow_guard.py` | Delete the `e2e` job, the `uv sync --project api --frozen` step, or the `build islands` step from a temp copy of `ci.yml` -> guard fails |
| **E-1 #8** | One shared browser test base (`web/e2e/test-base.ts`; `offline-fixture.ts` deleted) with `installBaseHooks` for manually created pages/contexts, listening **before** navigation: mode-aware browser clock at `E2E_EPOCH`, sets palette & Quant Mode, enforces loopback, fails on `console.error`, `pageerror`, hydration mismatch, or HTTP >= 400 unless on per-test allowlist with reason | **PR 1** | `pnpm --filter web test -- e2e-inventory-guard` + `pnpm --filter web test:e2e-selftest` (runs `web/e2e-self-tests/test-base-hooks.spec.ts`) | Plant (a) `console.error("planted")`, (b) `throw new Error("planted")` via `pageerror`, (c) hydration mismatch warning, (d) un-allowlisted HTTP 500 response, (e) unfrozen `Date.now()` (`Math.abs(Date.now() - Date.parse(E2E_EPOCH)) > 5_000`) -> self-test proves `test-base.ts` fails each one; import `@playwright/test` directly in a `web/e2e/*.spec.ts` -> `e2e-inventory-guard.test.ts` fails |
| **E-1 #9** (`F27`, `QD-18`, `PT-22`) | `humanClick` (stepped pointer move + 100 ms rest, plus `E2E_HUMAN_CLICK_ALL=1` deep-set switch) for "Anchor here", chart-pointer clicks, and hover/disclosure menus (`pair-trading-pair`, `chart-comparison`, `pair-trading-timeline`, `pair-trading-timetable-gestures`, `pair-trading-interactions`), plus `humanHover` (stepped move + 100 ms rest, no click) for hover-only checks (`pair-trading-screen.spec.ts:543`, `onchain.spec.ts:433`); "Anchor here" repaired to work by hand and show target date | **PR 1** | `COMPARISON_E2E=1 pnpm --filter web test:e2e e2e/pair-trading-pair.spec.ts -g "Anchor here"` + `pnpm --filter web test -- PairView` | (a) Revert `PairView.tsx` last-cursor retention -> UI-30 test using `humanClick` turns red immediately (reproducing F27); (b) remove the target date from the "Anchor here" control in `PairView.tsx` -> `PairView.test.tsx` fails |
| **D-50 & D-51** | Verbatim D-50 and D-51 recorded in `process/context/decisions.md`, D-51 activated in `process/context/north-star.md`, and `process/context/retirement-ledger.md` created in Step C §(d) format in PR 1 | **PR 1** | Scripted whitespace-normalized comparison (`uv run --project api python -c ...`) comparing the `D-50` and `D-51` blocks in `process/context/decisions.md` against `origin/claude/quant-step1-specs:process/research/specs/governance-d39-d42-draft.md` L437–455 and L457–479 + D-12 byte-budget check | Alter one word in the `D-50` or `D-51` block in `decisions.md` -> comparison script exits non-zero |
| **Q-G1** (Exit Gate) | Every browser test file in >= 1 CI run list; 0 un-allowlisted skips; all run in CI on production build; **3 consecutive green CI runs** on the PR 3 head SHA, each <= 15 min | **PR 3** (closes Q-G1) | 3 consecutive green CI runs on PR 3 head SHA (run IDs + timings in report) + `e2e-inventory-guard` + `route-inventory-guard` + `test_ci_workflow_guard` | (1) Unlisted spec file, (2) unlisted `test.skip`, (3) page missing from `route-inventory.ts` — all three proven to fail |

---

## 6. Risks and Mitigations

1. **`NEXT_PUBLIC_API_BASE_URL` baked into `next build` for `D18_E2E` and `B2_E2E`:**
   - Because Next.js inlines `NEXT_PUBLIC_API_BASE_URL` at build time, `e2e-build` builds with `http://127.0.0.1:8003`. In `e2e-isolated`, `daily-data-gap.spec.ts` (`D18_E2E=1`) and `collector-status.spec.ts` (`B2_E2E=1`) run **sequentially** (never concurrently) with `E2E_API_PORT=8003` so both reuse the exact same production build artifact cleanly.
2. **Absolute paths in `comparison_e2e` manifest/config across CI jobs:**
   - `e2e-build` seeds into a fixed POSIX path (`/tmp/mysite-e2e-seed`), and every `e2e` shard unpacks the artifact to `/tmp/mysite-e2e-seed` before running `comparison_e2e serve` — matching the spec's verified approach (61 tests passed on unpacked data).
3. **CI wall-clock budget (<= 15 minutes):**
   - If 8 shards + build + Chromium cache restore exceeds 15 minutes on GitHub-hosted runners, increase the matrix shard count (e.g. 10 or 12) rather than dropping any spec or weakening checks.
4. **Shared-file collision with Claude's R1 (`current-state.md`, `MASTER-PLAN.md`, `api/pyproject.toml`, `api/uv.lock`):**
   - Because PR 1 edits `current-state.md` and `MASTER-PLAN.md` (and PR 2 edits `api/pyproject.toml` and `api/uv.lock`), **PR 1 waits for Claude's R1 PR to merge before opening**, and PR 2 and PR 3 follow sequentially after PR 1 and PR 2 merge respectively.
5. **Pre-existing console errors or 4xx responses surfaced by the new strict `test-base.ts`:**
   - Migrating all 30 specs to `test-base.ts` in PR 1 may surface real silent console errors or unexpected 4xx calls. Each one is either fixed if trivial/test-side, or explicitly documented on the per-test `allowExpectedErrors` allowlist with a written reason if intentional (e.g. error-state tests).

---

## 7. Validate Contract (D-53)

- **Plan validator:** _(fresh Claude session — not the builder)_
- **Gate:** `PASS` (`e1-plan-check-r3_25-12-26.md`; minor items N5 and N6 fixed before PR 1 execution)
- **Checked against:** `origin/claude/quant-step1-specs:process/research/specs/step-Q-ui-craft-and-verification-spec.md` and `origin/main` `d6892964`

### Pre-EXECUTE Gates (Must All Hold Before PR 1 Opens)
- [ ] Plan validation `Gate: PASS`
- [ ] Role-update PR (`CLAUDE.md` / `AGENTS.md`) merged
- [ ] Claude's Step R phase R1 PR merged (releasing `current-state.md`, `MASTER-PLAN.md`, `api/pyproject.toml`, `api/uv.lock`)
- [ ] Owner explicit `ENTER EXECUTE MODE`

### Per-PR Verification Gates (Run by the Independent Reviewer on Each PR's Exact Head SHA per D-53 Point 3)

#### PR 1 Gates (Reviewer runs on PR 1 head SHA)
1. **Web unit & guard suite:**
   ```bash
   pnpm --filter web test
   pnpm --filter web exec tsc --noEmit
   pnpm --filter web build:islands
   ```
   Must pass: `e2e-inventory-guard.test.ts`, `route-inventory-guard.test.ts`, `PairView.test.tsx`, plus all existing Vitest suites.
2. **Test-base self-tests (proving failure hooks & frozen browser clock):**
   ```bash
   pnpm --filter web test:e2e-selftest
   ```
3. **Cycle UI wiring guard (proving `B2_E2E=1` compatibility):**
   ```bash
   uv run --project api pytest api/tests/cycle/test_ui_wiring.py
   ```
4. **Targeted E2E specs (5 newly listed specs + UI-30 `humanClick` + converted chart/menu specs):**
   ```bash
   COMPARISON_E2E=1 pnpm --filter web test:e2e e2e/narrative.spec.ts e2e/perp.spec.ts e2e/regime.spec.ts e2e/pairs.spec.ts e2e/freshness-all-pages.spec.ts e2e/pair-trading-pair.spec.ts e2e/chart-comparison.spec.ts e2e/pair-trading-timeline.spec.ts e2e/pair-trading-timetable-gestures.spec.ts e2e/pair-trading-interactions.spec.ts e2e/pair-trading-screen.spec.ts e2e/onchain.spec.ts
   B2_E2E=1 pnpm --filter web test:e2e e2e/collector-status.spec.ts
   ```
5. **Governance verbatim check (`D-50` & `D-51`) + D-12 budget:**
   - Scripted whitespace-normalized comparison against `governance-d39-d42-draft.md` L437–455 and L457–479 exits 0.
   - `web/e2e/offline-fixture.ts` is deleted.
   - CI green on PR 1 head SHA.

#### PR 2 Gates (Reviewer runs on PR 2 head SHA)
1. **Determinism guard & full API pytest suite:**
   ```bash
   uv run --project api pytest api/tests/tooling_guards/test_e2e_determinism.py
   uv run --project api pytest api/ -q
   ```
2. **Web guards (confirming `skipped-tests-allowlist.json` is empty `[]` and zero skips remain):**
   ```bash
   pnpm --filter web test -- e2e-inventory-guard
   pnpm --filter web test
   pnpm --filter web exec tsc --noEmit
   ```
3. **Four Pair Trading CoinGecko specs on Linux (zero skips, all 5 former Windows-only tests executed and green):**
   ```bash
   COMPARISON_E2E=1 pnpm --filter web test:e2e e2e/pair-trading-pair.spec.ts e2e/pair-trading-screen.spec.ts e2e/pair-trading-section.spec.ts e2e/pair-trading-supply.spec.ts
   ```
4. **Flake & hour-boundary 3-run proof:**
   - Three consecutive full E2E runs (`COMPARISON_E2E=1`, `D18_E2E=1`, `B2_E2E=1`) with 0 failures and 0 skips across two times of day (at least one crossing an hour boundary), logged in the PR 2 report.
   - `process/context/retirement-ledger.md` marks `TQ-0` retired and records `TQ-1`.
   - CI green on PR 2 head SHA.

#### PR 3 Gates (Reviewer runs on PR 3 head SHA — closes `Q-G1`)
1. **CI workflow guard & full API/web suites:**
   ```bash
   uv run --project api pytest api/tests/tooling_guards/test_ci_workflow_guard.py
   pnpm --filter web test
   pnpm --filter web exec tsc --noEmit
   pnpm --filter web build
   ```
2. **Q-G1 production-build CI 3-run proof:**
   - Three consecutive green GitHub Actions CI runs (`api`, `web`, `e2e-build`, all `e2e` shards, `e2e-isolated`) on the **exact PR 3 head SHA**, each run **<= 15 minutes**, with all three run IDs and durations recorded in the PR 3 report.
