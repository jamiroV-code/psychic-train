---
name: report:pair-trading-ui-upgrade-pt-ui-1
description: "Builder report for PT-UI-1 (shared look, shell and Quant Mode): Step 0 checks R1 to R5, steps 1 to 11, exit gate, deviations and follow-ups."
date: 14-12-26
metadata:
  node_type: memory
  type: report
  feature: pair-trading
  phase: pair-trading-ui-upgrade-pt-ui-1
---

# PT-UI-1 report (14-12-26)

## 1. Task ID

PT-UI-1: Pair Trading UI upgrade, slice 1 (shared look, shell and Quant Mode). Branch `claude/pt-ui-1-shell`, PLAN `PT-UI-1_PLAN_14-12-26.md`, briefing `PT-UI-1_REF_14-12-26.md`.

## 2. Outcome

**Done, at review.** Steps 0 to 11 are built, committed and pushed; one draft PR is open. Every exit-gate check is green or within the baseline on the last commit `13c85870`: the full E2E run had the two known baseline failures plus three that passed on a targeted rerun (heading 6). UI-55 does not yet hold in the frozen `LegEvidencePanel.tsx` (D-3), and the CLS record was not taken (heading 7). Left for the owner: review, the preview, and marking the PR ready.

## 3. Summary

- Two new tokens (`--pt-tint-long`, `--pt-tint-short`); a token test checks the 26 pairs of UI spec 5.1 and the 5.2 ramp from the stylesheets in both themes (UI-1).
- Leg edges (`LegEdge`, `.pt-edge--*`) on the selection bar, coin rows and leg buttons; leg swatches are continuous (long) or dashed (short) everywhere (UI-2).
- `client.ts` throws `PairTradingFetchError {kind, path, status, detail, timeoutMs}`; `message` and the 10 s default are unchanged (D-P1-4, D-P1-5).
- `BlockState`: skeleton, "Still loading, N s" after 3 s, one plain failure note per block with UTC time, Retry and a closed "Technical details"; 14 non-Timeline error sites moved to it (UI-55).
- Shell: styled tabs (UI-61), one-line section status (`/section` after the coin list, `/collection` on opening its disclosure), restyled selection bar with `⇄` and `x`.
- Quant Mode: boot script, pill, `q`, CSS on `html[data-quant-mode]` at ≥ 1024 px; measured 1,194 px → 1,408 px at 1440 px, guards mounted in both modes, attribute removed on leaving (UI-45).
- `view-params.ts` (with `tl_asof`), `links.ts`, `keymap.ts` with key list and Ctrl/Cmd+K palette, `createEpochSync`, and the primitives `RangeTrack`, `Sparkline`, `MatrixCanvas`, `Drawer`, `MarketContextBar` (built, not mounted).
- No API, island, Timeline, `globals.css`, `AppNav`, `FreshnessStrip`, `playwright.config.ts` or package change; the island bundle is byte-identical to `main`'s build. `selection.ts` changed once, by the owner-approved review fix D-10 (`selectionQuery` keeps the view keys on swap and Clear).

## 4. Files changed

New (web): `lib/pair-trading/{view-params,links,keymap,quant-mode,time}.ts`; `components/pair-trading/shared/{epoch-sync.ts, BlockState, LegEdge, HatchDefs, RangeTrack, Sparkline, MatrixCanvas, Drawer, MarketContextBar, QuantModeToggle, KeyList, Palette, SectionKeys}.tsx`; tests `lib/__tests__/pair-trading-client.test.ts`, `lib/pair-trading/__tests__/{view-params,links,time,keymap,tokens}.test.ts`, `components/pair-trading/shared/__tests__/{epoch-sync.test.ts, BlockState.test.tsx, primitives.test.tsx, shell.test.tsx}`.

Changed (web): `app/pair-trading/{layout.tsx, pair-trading.css}`; `components/pair-trading/{SectionNav, SelectionBar}.tsx`; `status/{SectionStatus, CollectionStatus}.tsx`; `lib/api/pair-trading/client.ts`; the R3 error and time sites: `coins/{CoinTable, UniverseProvider}.tsx`, `screen/{ScreenProvider, ScreenView, SinceAnchorCell, ScreenChart}.tsx`, `co-movement/{CoMoveProvider, CoMoveView, CoMoveBlock}.tsx`, `coin/CoinDetail.tsx`, `conditions/ConditionsStrip.tsx`, `headlines/{HeadlinesLane, RefreshControl}.tsx`, `pair/{PairView, SinceAnchorBox}.tsx`, `supply/{SupplyBlock, EvidenceBlock}.tsx`; tests that asserted the old error strings (`CoinTable`, `CollectionStatus`, `ScreenView`, `co-movement-view`, `ConditionsStrip`, `PairView`, `EvidenceBlock`, `SupplyBlock`), `__tests__/fixtures.ts` (`fetchError`, `shownText`), `lib/pair-trading/__tests__/{css-tokens.ts, pair-trading-css.test.ts}`; `e2e/pair-trading-section.spec.ts`.

Process: this report; the PLAN's phase-loop and evidence rows.

## 5. Commits

Branch `claude/pt-ui-1-shell` (on `66546464`, the PLAN commit on `main` `5d4b4b7`):

| SHA | Step |
|---|---|
| `c2ccc824` | 3: typed fetch errors, per-call time limit |
| `6fa97e60` | 4: `BlockState`, `time.ts` |
| `a83b8613` | 5: `view-params.ts`, `links.ts` |
| `7dcd2d1d` | 9: `createEpochSync` |
| `9eafff07` | 2: `LegEdge`, `HatchDefs` |
| `65768716` | 10: `RangeTrack`, `Sparkline`, `MatrixCanvas`, `Drawer`, `MarketContextBar` |
| `1791aa6d` | 1: tints, token test, section styles |
| `383b695c` | 8: keymap, key list, palette |
| `acf8d021` | 7: Quant Mode switch |
| `fd1b0d55` | 6: shell, tabs, one-line status, typed failure notes |
| `13c85870` | 11: E2E; UTC on both ends of three printed ranges; label-guard word out of two comments |

## 6. Tests run

Step 0 (14-12-26, at `66546464`, on the owner PC):

| ID | Command / method | Result | UTC |
|---|---|---|---|
| R1 | `uv run --project api python F/pt-ui-0/scripts/tokcheck_pt-ui-0.py` | 26 pairs, 0 failures; `tokens.test.ts` (step 1) confirms every 5.1 value from `globals.css` and `pair-trading.css` | 00:55 |
| R2 | `--rail-w: 214px`, `.app-main` padding 16 px: 1440 − 214 − 32 | 1,194 px; measured 1,194 px (normal) and 1,408 px (Quant Mode) by the step 11 E2E on the seeded stack | 01:30 |
| R3 | grep of non-Timeline components for error messages, times, leg hues | list in heading 8, D-3 | 01:10 |
| R4 | `pnpm test:e2e -- pair-trading-section` (`SCREENER_REFRESH_WORKER=0 COMPARISON_E2E=1`); `freshness-coverage-guard.test.ts` in the vitest run | 6 passed (00:58 to 01:09); guard passed. Skeleton Dialog: not used in `web/` yet, but `@skeletonlabs/skeleton-react` 5.0.1 is a dependency and exports `Dialog` and `Portal` (D-1) | 00:58 |
| R5 | `pnpm exec tsc --noEmit`; `pnpm test` | tsc clean; vitest 116 files, **1,110 passed**. E2E baseline: the Slice 1b report (D-2) | 00:55 to 00:58 |

Per step (working tree):

| Step | Check | Result |
|---|---|---|
| 1 | `vitest run tokens.test.ts pair-trading-css.test.ts` | 39 passed |
| 3 | `vitest run lib/__tests__/pair-trading-client.test.ts` | 7 passed |
| 2, 4, 5, 9, 10 | `vitest run` of their test files | all passed |
| 6, 7, 8 | `vitest run components/pair-trading lib/pair-trading …client.test.ts …freshness-coverage-guard.test.ts` | 465 passed after two test fixes (D-12) |
| all | `pnpm exec tsc --noEmit`; `pnpm test` | tsc clean; 126 files, 1,219 passed |
| 11 | `pnpm test:e2e -- pair-trading-section` | 9 passed, 1 failed (UI-60: section prints without "UTC", fixed, D-9); the PT-UI-1 block rerun three times while fixing UI-60; last rerun 5 of 5 passed (01:29 to 01:54) |

Exit gate (once after the last edit, `13c85870`):

| Command | Result | UTC |
|---|---|---|
| `cd web; pnpm exec tsc --noEmit` | no error | 01:55 |
| `pnpm test` | 126 files, **1,219 passed** (R5 1,110 + 109 new) | 01:55 to 01:57 |
| `pnpm build:islands` | built; all 15 output files byte-identical (sha256) to the live `main` build at `5d4b4b7` | 01:57 |
| `pnpm test:e2e` (`SCREENER_REFRESH_WORKER=0 COMPARISON_E2E=1`), run 1 of 2 | 178 passed, 5 failed; D18 run 1 passed. Baseline failures: `pair-trading-pair.spec.ts:218`, `system-status.spec.ts:6`. Not in the baseline: `pair-trading-pair.spec.ts:200` and `pair-trading-screen.spec.ts:364` (BTC 1h figure −17.99 % against the manifest's −18.10 %; the page read the 02:00 bar, and the stack was seeded at 01:58, so the likely cause is the newest 1h bar changing between seeding and the test, not this slice, which changes no figure), `chart-comparison.spec.ts:315` (the browser session closed: "Protocol error … session closed"). The three passed on a targeted rerun on the same commit, 3 of 3 (02:37 to 02:41) | 01:58 to 02:37 |
| `uv run --project api python -m pytest api/tests/tooling_guards -q` (`UV_FROZEN=1`) | 202 passed (label guard included) | 02:41 to 02:45 |
| `git diff --exit-code origin/main -- <P1-1 list>` | no output | 02:45 |
| `git diff --check origin/main` | no output | 02:45 |

## 7. Tests NOT run (and why)

- CLS on a hard load (UI-45 "perf record"): no performance trace was recorded; the E2E proves the boot script applies the stored mode on a reload with no hydration warning.
- axe on the new states (spec 11): not in this slice's exit gate.
- The second full E2E run: not needed; the first run is within the baseline (budget 2).
- `contrast.spec.ts` beyond the full E2E run.

## 8. Deviations

- **D-1 (R4).** The Skeleton v5 Dialog was not used anywhere in `web/` before this slice. It is available without a new dependency (`@skeletonlabs/skeleton-react` 5.0.1, already in `package.json`, exports `Dialog` and `Portal`), so the stop condition did not apply. `Drawer`, the key list and the palette use it.
- **D-2 (R5).** The E2E baseline is the Slice 1b report's run at `87968c5` (176 passed, 2 failed: `pair-trading-headlines.spec.ts:68`, `pair-trading-pair.spec.ts:218`; its R7 also lists `system-status.spec.ts:6`), plus R4's run of the section spec on this branch's base. `main` at `5d4b4b7` holds the same code; a separate full baseline run would have spent one of the two E2E runs.
- **D-3 (R3 inventory).** Non-Timeline error sites: `CoinTable` (2), `UniverseProvider`, `ScreenProvider`/`ScreenView`, `SinceAnchorCell`, `CoMoveProvider`/`CoMoveView`, `CoMoveBlock`, `CoinDetail`, `ConditionsStrip` (2), `HeadlinesLane`/`RefreshControl`, `PairView` (3), `CollectionStatus`, `SectionStatus`, `SupplyBlock`, `EvidenceBlock`. All moved to `BlockFailed`. `LegEvidencePanel.tsx` also prints `err.message` ("Evidence could not be updated: …"), but the file is frozen for this slice (P1-1), so UI-55 does not yet hold there. Leg hue without an edge: `pt-leg__swatch` (SelectionBar, ActivityTable, ContextBlock, LegEvidencePanel, Timetable) and CoinTable's filled leg buttons. The swatch is restyled in `pair-trading.css` (long continuous, short dashed), which reaches the frozen files without editing them.
- **D-4.** Commit order follows dependencies (client, states, params, bus, edges, primitives, CSS, keys, Quant Mode, shell, E2E), not step numbers; each step is one commit.
- **D-5.** UI spec 4.2 names the view keys without their values; `view-params.ts` takes `pt_tab` = the 4.2 tab list, `pt_cols` = `1` to `4` (the group keys), `pt_cmo` = `aoe|cluster|symbol` (7.3), `pt_cmd` = `1`, `pt_canvas` = `ratio|legs|spread-z`, `pt_ev` = the five evidence tabs, `pt_split` = 40 to 80 or `full`. Nothing reads them yet; the slice that builds each view can change its values.
- **D-6.** The frozen timetable has no URL key for a selected event, so "Pair evidence → Timeline at the event" carries a `tl_from`/`tl_to` range that holds the event; selecting the event waits for a timetable key.
- **D-7.** In Dusk, `--pt-ink-*` resolve on `.pt-section` to the Paper series values outside plot surfaces (they are set from `--series-*`, which turn Dusk only under `data-board-surface="comparison"`; this predates the slice). The selection bar is now a leg surface that re-reads the inks, so the 5.1 Dusk pairs hold there. Coin-table rows and leg buttons still draw the Paper inks in Dusk; follow-up for PT-UI-2's table rebuild.
- **D-8.** A filled leg button shows its edge as a 3 px outline (solid long, dashed short); the browser draws the dash pattern, so it is close to but not exactly 2/2.
- **D-9 (UI-60).** The site-wide `ChartStatus` prints Brussels time with its zone label ("02:39 CET"), as the site's `FreshnessStrip` does; spec 5.4 names only the strip, but `ChartStatus` is a shared site component outside this slice, so it stays and the E2E leaves it out. Served reason text prints ISO instants ending in `Z` ("first collected bar 2026-12-14T00:00:00Z", from `api/`), which the E2E accepts as UTC. Island axis ticks are on a UTC scale without a suffix (tick rules are PT-UI-2's, UI-66). Three section prints dropped " UTC" from the first time of a range or printed a raw ISO instant; they now print UTC on both ends (Screen data span, Pair "Since anchor" heading, Screen chart summary).
- **D-10.** `selection.ts`'s writer keeps only selection keys, so Clear and swap drop `tl_*` and `pt_*` keys from the URL (as Clear did before). `selection.ts` is frozen; follow-up for its owner. **Fixed in review (owner decision 14-12-26, 03:09 UTC):** `selection.ts` gains `selectionQuery`, so `update` rewrites only the selection keys and keeps every other key in place; this is the one owner-approved exception to the P1-1 frozen list. Tests: `selection.test.ts` (2) and `shell.test.tsx` (swap and Clear on the Timeline keep `tl_*` and `pt_*`). Re-run: tsc clean; `pnpm test` 126 files, 1,222 passed.
- **D-11.** `HatchDefs` has one set of patterns drawn in `--an-ink-3`, which follows the theme, instead of one set per theme.
- **D-12.** Two shell unit tests were corrected before they passed: the swap test used a symbol outside the fixture list, and the key list closes with its Close button in jsdom (Zag's Escape handling is proven by the Drawer unit test and the E2E).
- **D-13.** `MatrixCanvas` keeps the 5.2 ramp and plot inks as constants (canvas needs colour values; `tokens.test.ts` checks them against `globals.css`) and places a served r into the fixed, stated 5.2 bins.
- **D-14.** The section status's "after the view's first request" signal is the coin list (`/universe`), which every view loads first through `UniverseProvider`.
- **D-15.** `time.ts` has the readout's local-time note, but no non-Timeline readout exists yet; the Screen chart readout mounts it in PT-UI-2.

## 9. Blockers

None.

## 10. Follow-up

- `LegEvidencePanel.tsx` error line to `BlockFailed` (UI-55), and the Timeline's errors to `kind` phrasing in Timetable Slice 3 (D-P1-4).
- Dusk leg inks on table rows and buttons (D-7), PT-UI-2.
- Owner decision: `ChartStatus` Brussels clock inside the section (D-9); API reason text with ISO instants.
- ~~`selection.ts` writer dropping other keys (D-10).~~ Fixed in review.
- A timetable URL key for a selected event (D-6).
- CLS record for Quant Mode on a hard load.

## 11. Context cost

Read: the briefing, the PLAN, UI spec sections 4.1 to 4.3, 5.1 to 5.4, 6, 7.1 to 7.3, 7.7, 8.1, 8.7, 9.1, 11, 13 (PT-UI-1 rows), 17, 18; PT-UI-0 report section 2 and `tokcheck_pt-ui-0.py`; the Slice 1b report's test sections; the code in the PLAN's read list plus the R3 sites, `globals.css` token and shell blocks, `FreshnessStrip.tsx` and `app/layout.tsx` (read only), the Skeleton React and Zag dialog types. Root context docs opened: none.
