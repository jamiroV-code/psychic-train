---
name: plan:pair-trading-ui-upgrade-pt-ui-1
description: "PT-UI-1 of the Pair Trading UI upgrade: tokens and the two leg tints, the section shell (one-line status with request order, styled view tabs, restyled selection bar, tl_asof kept on every link), Quant Mode (CSS on an html attribute, q key and pill), typed client errors and the loading, slow and failed states, the UTC time rule, view-params.ts, links.ts, keymap and the Ctrl/Cmd+K palette, and the shared primitives epoch-sync, RangeTrack, Sparkline, HatchDefs, LegEdge, MatrixCanvas, Drawer and MarketContextBar. Exit UI-1 to UI-9, UI-45, UI-55, UI-60, UI-61 and P1-1 to P1-10."
date: 14-12-26
metadata:
  node_type: memory
  type: plan
  feature: pair-trading
  phase: pair-trading-ui-upgrade-pt-ui-1
---

# PT-UI-1 - Shared look, shell and Quant Mode

**Program:** pair-trading, UI upgrade (runs interleaved with Timetable v2; combined order in UI spec section 12, row 3)
**Date:** 14-12-26
**Complexity:** COMPLEX. Tier RT4 (every Pair Trading page changes; a shared client changes its error type).
**Base:** `main` at `5d4b4b7` or later (Timetable Slice 1b merged as PR #292). PR #293 (Timeline conditions-lane retry) touches only Timeline files, which this plan does not edit; branch from `main` whether or not it has merged.
**Normative design:** `U` = `process/features/pair-trading/active/pair-trading-ui-upgrade_12-12-26/pair-trading-ui-upgrade_SPEC_12-12-26.md` (revision 2.3), sections 4.1, 4.2, 4.3, 5.1 to 5.4, 6 (rows 6.3 to 6.10 and 6.14), 8.1, 8.7, 9.1, 11, 13 (PT-UI-1 rows), 17 and 18. Where this plan and `U` differ, `U` wins unless this plan names the change under "Decisions taken in this plan".

## Purpose

The section today has a title, a long status panel, three unstyled links that read "ScreenPairTimeline", a selection bar, the view and a headline lane, in a 214 px rail layout. The Screen chart starts about 1,100 px down the page at 1440 × 900 (briefing). Errors print the client's English string with the API path ("API request timed out after 10000ms: /api/…").

PT-UI-1 lays the ground every later UI slice builds on: one token set, the shell, Quant Mode, plain-language states from typed errors, the UTC rule, the URL and link modules, the keymap and palette, and the shared primitives that PT-UI-2 to PT-UI-5 mount.

What this slice is not: no new view or tab (Screen tabs, Pairs, Co-movement matrix, Conditions and Headlines tabs, Coverage, coin drawer contents: PT-UI-2 and PT-UI-3); no "as known on" control (after Timetable Slice 2, UI-10); no headline-count line and no removal of the bottom `HeadlinesLane` (PT-UI-2 with the Headlines tab, 7.9); no island change (cursor contract PT-UI-2, own islands entry PT-UI-4); no splitter (PT-UI-4); no journal or export (PT-UI-5); no API change; no Timeline file.

## Overview

| Need | Where today (main `5d4b4b7`) | PT-UI-1 use |
|---|---|---|
| Section shell | `web/app/pair-trading/layout.tsx`: `h1`, `FreshnessStrip domain="pair_trading"`, `SectionStatus`, `SectionNav`, `UniverseProvider` > `SelectionBar`, view, `HeadlinesLane`, `CoinGeckoAttribution` | shell rows of `U` 4.1; Quant Mode boot script and toggle |
| View links | `web/components/pair-trading/SectionNav.tsx` (plain `Link`s, `aria-current`, keeps the query), `web/lib/pair-trading/views.ts` (`VIEWS`) | styled tabs (UI-61) |
| Status | `status/SectionStatus.tsx` (fetches `/collection` on mount, 8.2 s cold), `status/CollectionStatus.tsx` | one line with a disclosure; request order of `U` 5.3 |
| Site layout | `web/app/globals.css`: `--rail-w: 214px` (line 147), `.app-shell` grid (276), `.app-rail` (282, 342, 410, 2446); `FreshnessStrip.tsx` `.freshness-strip__bar` (104), schema-drift `role="alert"` (128) | Quant Mode rules in `pair-trading.css` only |
| Client | `web/lib/api/pair-trading/client.ts`: `getJson(path, signal?)`, 10 s timeout combined with the caller's signal (added in Slice 1b) | typed errors and `getJson(path, AbortSignal \| {timeoutMs?, signal?})` |
| Time | `lib/pair-trading/format-value-state.ts :: formatWhen` already prints "YYYY-MM-DD HH:MM UTC" | the rule checked everywhere; local-time helper for readouts |
| Leg inks | `lib/pair-trading/chart-ink.ts` (`inkVars()` sets `--pt-ink-*`) | `LegEdge`, tints |
| Selection | `lib/pair-trading/selection.ts` (frozen) | read and written only through its public API |
| Timeline URL keys | Slice 1b's Timeline reads `tl_from`, `tl_to`, `tl_lanes`; `tl_asof` has no parser yet | `view-params.ts` keeps `tl_asof` (D-P1-3) |
| Crosshair and readout | `shared/useCrosshair.ts`, `shared/ReadoutStrip.tsx` (Slice 1b, CR-UI-1) | reused, not rebuilt |

## Phase completion rules

RIPER-5: RESEARCH (Step 0 below) → PLAN (this file) → PVL → EXECUTE (failing test first, one step at a time) → EVL and review → owner preview → merge → `sync-main.ps1` → live check that opens each Pair Trading page. Web-only, so the sync rebuilds and restarts the web and no API restart is needed. The owner's PC rebooted twice on 13-12-26 under a web build plus a headless browser while it served the site: the builder runs heavy jobs one at a time (briefing), and the live check is the owner's look plus single requests, with no headless browser on the serving PC.

## Entry gate (to EXECUTE)

1. Timetable Slice 1b merged. Done (`5d4b4b7`).
2. PVL on this plan. Done 14-12-26 (section "PVL").
3. The owner's "ENTER EXECUTE MODE": given by the builder briefing `F/PT-UI-1_REF_14-12-26.md`.

## Decisions taken in this plan (the owner may override before EXECUTE)

| ID | Question `U` leaves open | Decision | Why |
|---|---|---|---|
| D-P1-1 | Row 3 of `U` 12 lists primitives 6.3 to 6.12; 6.11 `ExportMenu` needs `/api/pair-trading/export` and `/timeline/export` (PT-UI-5, Timetable 6), and 6.12 `JournalTray` needs `journal.ts` (8.4, PT-UI-5) | Build 6.3 to 6.10 and 6.14 here; `ExportMenu` and `JournalTray` move to PT-UI-5, where their endpoint and schema land. The shell gets no Journal or Export button yet | A primitive without its data path would guess a contract |
| D-P1-2 | Keymap 8.7 lists keys whose actions arrive later (`1` to `4` column groups, `j` journal, `e` export, `/` search) | `keymap.ts` is a registry. PT-UI-1 registers `g s`, `g p`, `g t`, `x`, `q`, `?` and `Ctrl/Cmd+K`, plus `l` and `s` on a focused coin row where the Screen table already offers Long and Short; each later slice registers its own keys. The key list shows only registered keys | No key that does nothing |
| D-P1-3 | `tl_asof` before the control exists (`U` 4.1, UI-10) | `view-params.ts` exports `readAsof` and `writeAsof` (UTC ISO instant, total, a bad value dropped and named); `links.ts` and `SectionNav` keep the key on every link. Timetable Slice 2 imports the same parser instead of writing its own; nothing reads it for data yet | One parser for every page, as 4.2 asks |
| D-P1-4 | UI-55 "no rendered string contains 'API request', 'ms:' or an `/api/` path" versus the Timeline's "Timeline unavailable: {message}" (frozen spec files) | `PairTradingFetchError.message` keeps today's text, so the Timeline reads as it does; every non-Timeline view phrases errors from `kind`. The Timeline moves to `kind` phrasing in Timetable Slice 3 (look and interaction). UI-55's E2E targets a non-Timeline block | The frozen timetable owns its files (`U` 17, 18) |
| D-P1-5 | `getJson` signature: `U` 5.3 says `getJson(path, {timeoutMs?, signal?})`; Slice 1b already calls `getJson(path, signal)` in `lib/api/pair-trading/timeline.ts` | The second parameter accepts an `AbortSignal` or `{timeoutMs?, signal?}`; no caller changes | Avoids touching the Timeline client during this slice |
| D-P1-6 | Quant Mode E2E file: `U` 17 names `pair-trading-quant-mode.spec.ts`, but `U` 18 keeps `web/playwright.config.ts` byte-identical (its `testMatch` lists every spec) | The Quant Mode, tab and state E2E tests go in `web/e2e/pair-trading-section.spec.ts`, which `testMatch` already lists | Keeps `playwright.config.ts` untouched |
| D-P1-7 | `MarketContextBar` (6.14) placement | Built and tested here; mounted in PT-UI-2 above the tabs (7.1) and in PT-UI-4 on the Pair page (7.7). The Pair page keeps `ConditionsStrip` until PT-UI-4 | The bar replaces `ConditionsStrip`, which moves with the Conditions tab (PT-UI-2) |
| D-P1-8 | Palette sources (8.7: coins, pairs from the scan, views, journal entries) | Coins (from `useUniverse()`) and views now; the pair scan (PT-UI-3) and journal (PT-UI-5) add their sources through the same registry | Only data that exists |

## Blast radius

**New (web):**
- `web/lib/pair-trading/view-params.ts` (keys of `U` 4.2 that later slices read: `pt_tab`, `pt_cols`, `pt_set`, `pt_cmo`, `pt_cmd`, `pt_coin`, `pt_canvas`, `pt_split`, `pt_ev`; and `readAsof`, `writeAsof`). Total parsing: a bad value is dropped and named in `notes`, never guessed. PT-UI-1 parses them; later slices act on them.
- `web/lib/pair-trading/links.ts` (8.1: one state object → every cross-view link; round-trip tests for each row of the 8.1 table whose target exists today: Screen row → Pair, Timeline; Pair evidence → Timeline at the event; Timeline inspector → Pair).
- `web/lib/pair-trading/keymap.ts` (registry, `U` 8.7 rules: single keys off in text fields and dialogs, a "Single-key shortcuts" switch remembered per device, `?` key list).
- `web/lib/pair-trading/quant-mode.ts` (read and write `pt.quantMode`, apply to `<html>`, remove on unmount; the inline boot script's source).
- `web/lib/pair-trading/time.ts` (`formatUtc(ms)`, `localTimeNote(ms)` = "17:00 Brussels" from `Intl.DateTimeFormat().resolvedOptions().timeZone`; formatting only).
- `web/components/pair-trading/shared/`: `epoch-sync.ts` (6.3, without the island half: islands join in PT-UI-2), `RangeTrack.tsx` (6.4), `Sparkline.tsx` (6.5), `HatchDefs.tsx` (6.6), `LegEdge.tsx` (6.7), `MatrixCanvas.tsx` (6.8), `Drawer.tsx` (6.9, Skeleton v5 Dialog), `MarketContextBar.tsx` (6.14), `QuantModeToggle.tsx`, `BlockState.tsx` (5.3 loading skeleton, slow counter, failed note with UTC time, Retry and a closed "Technical details" disclosure), `KeyList.tsx` and `Palette.tsx` (8.7; WAI-ARIA combobox inside the Skeleton Dialog).
- Tests next to each file (vitest), and additions to `web/e2e/pair-trading-section.spec.ts` (D-P1-6).

**Changed (web):**
- `web/app/pair-trading/layout.tsx`: Quant Mode boot script (first child, applies the stored choice before paint) and toggle; keymap provider; one-line `SectionStatus`; tabbed `SectionNav`; restyled `SelectionBar`. `HeadlinesLane` stays at the bottom (PT-UI-2 removes it).
- `web/app/pair-trading/pair-trading.css`: `--pt-tint-long`, `--pt-tint-short` (the only new tokens), Quant Mode rules keyed on `html[data-quant-mode="true"]` at `min-width: 1024px`, tab, edge, hatch and state styles.
- `web/components/pair-trading/SectionNav.tsx` (tabs, UI-61), `SelectionBar.tsx` (leg edges, swap `⇄`, through `selection.ts` only), `status/SectionStatus.tsx` (one line plus disclosure; `/collection` only when the Collection disclosure opens), `status/CollectionStatus.tsx` only if the disclosure needs a prop.
- `web/lib/api/pair-trading/client.ts`: `PairTradingFetchError {kind: "timeout" | "http" | "network", path, status, detail, timeoutMs}`; optional `timeoutMs`; `message` unchanged (D-P1-4); request shapes unchanged.
- Non-Timeline views that print a fetch error today (builder lists them in R3): phrase from `kind` through `BlockState`, keep the last data dated.
- Tests that assert the old error strings outside the Timeline.

**Untouched:** `web/lib/pair-trading/selection.ts`; `web/app/layout.tsx`; `web/components/shell/AppNav.tsx`; `web/components/screener/FreshnessStrip.tsx`; `web/app/globals.css`; `web/playwright.config.ts`; `web/e2e/route-inventory.ts`; everything under `web/components/pair-trading/timeline/`, `web/lib/api/pair-trading/timeline.ts`, `web/lib/types/pair-trading/timeline.ts`; `LegEvidencePanel.tsx`; `web/islands/**`, `vite.islands.config.mjs`, `lib/island-loader.ts`; `web/package.json` and `web/pnpm-lock.yaml`; all of `api/**`.

## Step 0 - RESEARCH checks (in-branch, before Step 1; record each in the report)

| ID | Check | Pass | If it fails |
|---|---|---|---|
| R1 | `pt-ui-0/scripts/tokcheck_pt-ui-0.py` (in `F`) reproduces `U` 5.1 and 5.2 contrasts from the hex values: 26 pairs, 0 failures; and `globals.css` still holds the site tokens `U` 5.1 names with those values | all match | stop and report the token that moved |
| R2 | At 1440 × 900 with `--rail-w: 214px` and `.app-main` padding 16 px, content width is 1,194 px; computed in a test page on the builder's machine (not the owner PC) | 1,194 px | record the real figure; UI-45's 1,408 px target moves by the same delta |
| R3 | Inventory: every place a non-Timeline component renders an error message, a time, or a leg hue (grep `message`, `err`, `String(err)`, `toLocale`, `--pt-ink-long`, `--pt-ink-short`, `pt-leg__swatch`) | list recorded | the list is the blast radius for steps 6 and 7 |
| R4 | `freshness-coverage-guard.test.ts` and `pair-trading-section.spec.ts` pass on `main` (baseline), and the Skeleton v5 Dialog is already used somewhere in `web/` (import path recorded) | pass; path found | stop if Skeleton Dialog is not available without a new dependency |
| R5 | Baseline on `main`: vitest total, E2E pass/fail list (known failures recorded in the Slice 1b report), `tsc` clean | recorded | the exit gate compares against it |

## Ordered steps (TDD: failing test first)

| # | Step | Files | Proves |
|---|---|---|---|
| 1 | Tokens: the two tints in `pair-trading.css`; a token unit test that parses `pair-trading.css` and `globals.css` and checks every pair of `U` 5.1 and every ramp step of 5.2 (WCAG 2.x relative luminance, both themes); `contrast.spec.ts` stays green | CSS, `__tests__/tokens.test.ts` | UI-1 |
| 2 | `LegEdge` and `HatchDefs`: 3 px continuous (long), dashed 2/2 (short), double ring (both); 6 px and 4 px 45° patterns per theme; then apply `LegEdge` wherever R3 found a leg hue without an edge (outside the Timeline) | `shared/LegEdge.tsx`, `shared/HatchDefs.tsx`, R3 files | UI-2 |
| 3 | Client: `PairTradingFetchError`, `getJson(path, AbortSignal \| {timeoutMs?, signal?})`, default 10 s unchanged; `message` unchanged | `client.ts`, test | UI-55 (client half), D-P1-5 |
| 4 | `BlockState` and `time.ts`: skeleton at once; "Still loading, 4 s" after 3 s by `textContent`, announced once in a polite live region; failed note "<Block> did not load: the server did not answer within 10 s." (or "answered with an error", "could not be reached") with the UTC time, Retry, closed "Technical details" (path, status, detail), last good data kept and dated; "not loaded" on the 4 px hatch for cells | `shared/BlockState.tsx`, `lib/pair-trading/time.ts`, tests | UI-55 (view half), UI-60 |
| 5 | `view-params.ts` and `links.ts`: total parsers for the `U` 4.2 keys and `tl_asof`; one state object → links; round-trip tests | `lib/pair-trading/*`, tests | UI-4, UI-5, D-P1-3 |
| 6 | Shell: `SectionNav` tabs (each link ≥ 24 px high, ≥ 8 px apart, current tab 2 px underline in `--an-ink-1` plus bold, `aria-current="page"`, names "Screen", "Pair", "Timeline", query kept including `tl_asof`); `SelectionBar` with edges and `⇄`; `SectionStatus` one line plus disclosure, view requests first and `/collection` only on opening its disclosure; non-Timeline error sites from R3 moved to `BlockState` | shell files | UI-61, UI-3, UI-55 (E2E with a delayed route) |
| 7 | Quant Mode: `quant-mode.ts`, inline boot script, `QuantModeToggle` pill (`aria-pressed`), `q` key; CSS of `U` 4.3 (rail `visibility: hidden` and zero width, `FreshnessStrip` bar only at 28 px with alerts behind a count, schema-drift alert never folded, `SectionStatus` summary only); attribute removed on leaving the section; nothing unmounted | `quant-mode.ts`, `QuantModeToggle.tsx`, `layout.tsx`, CSS | UI-45, UI-3 |
| 8 | Keymap, key list and palette (D-P1-2, D-P1-8): registry; single keys off in text fields and dialogs; switch in the key list; `Ctrl/Cmd+K` opens a combobox of coins and views | `keymap.ts`, `KeyList.tsx`, `Palette.tsx`, `layout.tsx` | UI-8 |
| 9 | `createEpochSync`: `{rangeMs, cursorMs, anchorMs, asofMs}`, integer UTC ms only (reject non-integers), subscribers notified in one rAF; no React state | `shared/epoch-sync.ts`, test with fake rAF | UI-7 |
| 10 | Primitives for later slices, each with its own tests and not mounted yet: `RangeTrack` (served `{min, q25, median, q75, max, n}` and the value; no band colour; optional `share_below` text), `Sparkline` (breaks at `null`, lone point as 3 px dot, hatch for not retained), `MatrixCanvas` (canvas cells plus SVG overlay, keyboard cell navigation, twin table; fills from `U` 5.2 and the sign hatch), `Drawer` (right 420 px from 1024 px, bottom sheet under 768 px; focus trap only while modal; Escape returns focus), `MarketContextBar` (one line ≤ 32 px from a `ConditionsResponse` prop, closed-code phrase where missing, button to the Conditions tab, no colour by value) | `shared/*` | P1-5 to P1-9 |
| 11 | E2E in `pair-trading-section.spec.ts`: tab geometry; Quant Mode DOM in both modes, focus walk skips the hidden rail, content width at 1440 px, attribute gone after navigating to `/screener`; a delayed route shows "Still loading" then the failed note; times end in UTC with `timezoneId: "Europe/Brussels"`; keymap and palette | E2E | UI-45, UI-55, UI-60, UI-61, UI-8 |

## Acceptance criteria

`U` 13's PT-UI-1 rows are normative: UI-1 to UI-9, UI-45, UI-55, UI-60, UI-61 (UI-6 is met by Slice 1b's tests until other views use the crosshair). Slice rows:

| ID | Criterion | Proven by |
|---|---|---|
| P1-1 | No file under `web/components/pair-trading/timeline/`, `lib/api/pair-trading/timeline.ts`, `lib/types/pair-trading/timeline.ts`, `LegEvidencePanel.tsx`, `selection.ts`, `globals.css`, `AppNav.tsx`, `FreshnessStrip.tsx`, `playwright.config.ts`, `route-inventory.ts`, `web/islands/**`, `package.json`, `pnpm-lock.yaml` or `api/**` changes | `git diff --exit-code` |
| P1-2 | The Timeline still reads its errors as before (D-P1-4) and its tests pass unchanged | vitest |
| P1-3 | Every existing E2E scenario passes, or fails only as in the R5 baseline | E2E |
| P1-4 | The boot script sets the stored mode before first paint; no hydration warning | vitest; E2E console check |
| P1-5 | `RangeTrack` draws only served numbers; a missing value shows its closed-code phrase, never 0 | vitest |
| P1-6 | `Sparkline` breaks at `null` and draws a lone valid point as a 3 px dot | vitest |
| P1-7 | `MatrixCanvas`: arrow keys move cell focus, the twin table holds every value, negative cells carry the 135° hatch and missing cells the 45° hatch with no fill | vitest |
| P1-8 | `Drawer`: focus trap only while modal; Escape closes and returns focus | vitest |
| P1-9 | `MarketContextBar`: one line, at most 32 px, each figure with its window, the phrase where missing, no colour by value | vitest |
| P1-10 | No verdict word in any new copy (the E2E `FORBIDDEN_WORDS`, `no_verdict.py` lists, and `test_perp_label_scope.py`, which forbids "passive" anywhere in tracked source) | E2E; pytest `api/tests/tooling_guards` |

## PVL (self-check, 14-12-26)

- Every PT-UI-1 item of `U` 12 row 3 maps to a step: tokens 5.1 and 5.2 → 1; shell 4.1 with the `tl_asof` parser and styled tabs → 5, 6; Quant Mode 4.3 → 7; states and typed errors 5.3 → 3, 4, 6; time 5.4 → 4, 11; primitives 6.3 to 6.10 and 6.14 → 2, 9, 10 (6.1, 6.2 exist from Slice 1b; 6.11, 6.12 moved by D-P1-1); `view-params.ts` and `links.ts` → 5; keymap and palette → 8.
- Every PT-UI-1 criterion maps to a test: UI-1 → `tokens.test.ts`, `contrast.spec.ts`; UI-2 → `LegEdge` tests and E2E; UI-3 → `freshness-coverage-guard.test.ts`; UI-4 → `view-params` tests and diff; UI-5 → `links` tests; UI-6 → Slice 1b tests; UI-7 → `epoch-sync` test; UI-8 → keymap tests and E2E; UI-9 → diff; UI-45, UI-55, UI-60, UI-61 → vitest and E2E (step 11).
- Constraints of `U` 18 kept: D-2, no new dependency, `selection.ts` frozen, guards mounted in both modes, `globals.css` and the byte-identical briefing files untouched, request shapes unchanged, the frozen timetable's files untouched.
- Open items for the owner: decisions D-P1-1 to D-P1-8. None blocks EXECUTE.

## Exit gate

From the checkout root, once after the last edit (record command, result, UTC time and SHA in report heading 6):

```powershell
cd web; pnpm exec tsc --noEmit
# Expected: no error
pnpm test
# Expected: all passed (R5 total plus the new tests)
pnpm build:islands
# Expected: built; island bundle bytes unchanged
pnpm test:e2e
# Expected: no failure beyond the R5 baseline
cd ..; $env:UV_FROZEN = "1"; uv run --project api python -m pytest api/tests/tooling_guards -q
# Expected: all passed
git diff --exit-code origin/main -- web/components/pair-trading/timeline web/lib/api/pair-trading/timeline.ts web/lib/types/pair-trading/timeline.ts web/components/pair-trading/evidence/LegEvidencePanel.tsx web/lib/pair-trading/selection.ts web/app/globals.css web/app/layout.tsx web/components/shell/AppNav.tsx web/components/screener/FreshnessStrip.tsx web/playwright.config.ts web/e2e/route-inventory.ts web/islands web/package.json web/pnpm-lock.yaml api
# Expected: no output
git diff --check origin/main
# Expected: no output
```

## Blockers that would justify BLOCKED

- An R-check fails where its row says stop.
- Quant Mode cannot meet UI-45 without editing `globals.css`, `AppNav.tsx` or `FreshnessStrip.tsx`.
- A guard (`freshness-coverage-guard.test.ts`, no-verdict lists, label scope) can only pass by changing the guard.
- Any need for a new dependency.

## Phase loop progress

| Step | State | Evidence |
|---|---|---|
| PLAN | done 14-12-26 | this file |
| PVL | done 14-12-26 | section "PVL" |
| Step 0 | done 14-12-26 | R1 to R5 passed or recorded; report heading 6, D-1 to D-3 |
| Steps 1 to 11 | done 14-12-26 | commits `c2ccc824` to `13c85870`; draft PR; report `PT-UI-1_REPORT_14-12-26.md` |
| EVL and review | exit gate run 14-12-26 (green or within baseline); independent review not started | report heading 6 |
| Owner preview | not started | |
| Merge and live check | not started | |

## Verification evidence

| Step | Command | Result | Commit |
|---|---|---|---|
| 0 | `tokcheck_pt-ui-0.py`; `pnpm test:e2e -- pair-trading-section`; `tsc`; `pnpm test` | 26 pairs 0 failures; 6 passed; clean; 1,110 passed | `66546464` |
| 1 | `vitest run tokens.test.ts pair-trading-css.test.ts` | 39 passed | `1791aa6d` |
| 2 | `vitest run primitives.test.tsx` (LegEdge, HatchDefs) | passed | `9eafff07` |
| 3 | `vitest run pair-trading-client.test.ts` | 7 passed | `c2ccc824` |
| 4 | `vitest run BlockState.test.tsx time.test.ts` | passed | `6fa97e60` |
| 5 | `vitest run view-params.test.ts links.test.ts` | passed | `a83b8613` |
| 6 | `vitest run components/pair-trading lib/pair-trading` | 465 passed | `fd1b0d55` |
| 7 | `vitest run shell.test.tsx` (Quant Mode) | 12 passed | `acf8d021` |
| 8 | `vitest run keymap.test.ts shell.test.tsx` | passed | `383b695c` |
| 9 | `vitest run epoch-sync.test.ts` | passed | `7dcd2d1d` |
| 10 | `vitest run primitives.test.tsx` | passed | `65768716` |
| 11 | `pnpm test:e2e -- pair-trading-section -g "PT-UI-1"` | 5 passed | `13c85870` |
| Exit gate | tsc; `pnpm test`; `build:islands`; `pnpm test:e2e`; pytest `tooling_guards`; diff checks | clean; 1,219 passed; byte-identical; 178 passed, 2 baseline + 3 passed on rerun; 202 passed; no output | `13c85870` |

## Resume and execution handoff

The builder works from `F/PT-UI-1_REF_14-12-26.md` on branch `claude/pt-ui-1-shell`, which holds `U`, the PT-UI-0 report and scripts, the prototypes, this plan and the briefing. `F` = `process/features/pair-trading/active/pair-trading-ui-upgrade_12-12-26/`.
