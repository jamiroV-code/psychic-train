---
name: pt-ui-2a-report
description: "Worker report for PT-UI-2a: /pair-trading tabs with the market context bar on one shared /conditions request, the Conditions tab with the timetable's market series, the Headlines tab and the shell's headline count from /section, the section-wide 'As known on' control and banner, live-only notes, plot stages, load order"
date: 15-12-26
metadata:
  domain: pair-trading
  task: PT-UI-2a
  branch: claude/pt-ui-2a-tabs
---

# PT-UI-2a report: tabs, context bar, Conditions and Headlines tabs, "As known on"

## 1. Task ID

PT-UI-2a, first of three PT-UI-2 PRs (PLAN `PT-UI-2a_PLAN_14-12-26.md`, envelope `PT-UI-2a_REF_14-12-26.md`).

## 2. Outcome

**Partial, stopped at review on two blockers.** Steps 1 to 9 are built, committed and pushed in the draft PR. Two exit criteria fail, and neither can be fixed without a decision the specs and the PLAN do not make (heading 9):

- **B-1 (UI-59):** on the E2E seed at 1440 × 900 (Paper), the top of `pt-chart-host` is at 899 px. The budget is 400 px.
- **B-2 (AC-20 against D-P2-7):** the existing section source-failure test fails for `gdelt-crypto`, because the count's provenance names one source while the count covers every lane.

Everything else in the exit gate is green or within the R1 baseline. Heading 7 lists what was not run.

## 3. Summary

- `/section` gains `headlines_24h`, computed in Python: items first seen in `(now − 24 h, now]` across every lane, round-ups included, and lanes collected of lanes approved. A failure is a named state with `null`, never 0. `count_first_seen` reads only the month files the window touches. The web prints the value as served.
- `/pair-trading` has a market context bar and a tab row: Screen, Conditions and Headlines. The bar and the Conditions tab share one `/conditions` request through `ConditionsProvider`. Only the open tab is mounted, and leaving a tab aborts its requests. A tab that is not built yet opens Screen with one note.
- The Conditions tab shows `ConditionsStrip` and `MarketSeriesPanel`. The panel draws `btc-vs-average` and `share-above-average` from 1d quarter tiles of `/timeline/context`, with no legs, through the Timeline's own tile path and `fmtValue`.
- The headline lanes left the layout and moved to the Headlines tab. Each lane shows its 20 newest served items, then "Show 20 more". The shell shows one count line that links to the tab, or on the Pair page to the leg evidence's "Tagged headlines" blocks.
- "As known on" is one control plus a banner in the shell. The Timeline reads `tl_asof` from the URL on every render and no longer writes it, and its own form and banner are gone. Live-only blocks show "live values; 'as known on' does not apply here" while `tl_asof` is set.
- `data-board-surface="comparison"` is now on every plot host, with the Dusk plot ground. `LegEvidencePanel` blocks have ids, and its error line now goes through `BlockFailed`.

## 4. Files changed

New (web):
- `components/pair-trading/ScreenTabs.tsx`
- `components/pair-trading/conditions/{ConditionsProvider.tsx, MarketSeriesPanel.tsx}`
- `components/pair-trading/headlines/HeadlineCountLine.tsx`
- `components/pair-trading/shared/{AsofControl.tsx, AsofNotApplied.tsx}`
- Test: `components/pair-trading/__tests__/pt-ui-2a.test.tsx`

Changed (web):
- `app/pair-trading/{page.tsx, layout.tsx, pair-trading.css}`
- `conditions/ConditionsStrip.tsx`
- `headlines/{HeadlinesLane.tsx, HeadlineList.tsx}`
- `evidence/LegEvidencePanel.tsx`
- `screen/{ScreenChart.tsx, ScreenProvider.tsx}`
- `co-movement/{CoMoveView.tsx, CoMoveProvider.tsx}`
- `pair/{PairCharts.tsx, PairView.tsx}`
- `status/SectionStatus.tsx`
- `timeline/{TimelineSection.tsx, TimelineContextControls.tsx}`
- `lib/pair-trading/links.ts`
- `lib/types/pair-trading/universe.ts`
- `lib/api/pair-trading/{screen.ts, co-movement.ts, conditions.ts, headlines.ts}` (D-3)
- Tests: `links.test.ts`, `fixtures.ts`, `ConditionsStrip.test.tsx`, `ScreenView.test.tsx`, `co-movement-view.test.tsx`, `TimelineSection.test.tsx`, `TimelineContextLayer.test.tsx`, `freshness-coverage-guard.test.ts`
- E2E: `pair-trading-{section,headlines,screen,pair,timetable-context}.spec.ts`

Changed (api):
- `api/data/pair_trading/headline_store.py`, `api/analytics/pair_trading/headlines.py`, `api/models/pair_trading/universe.py`, `api/analytics/pair_trading/universe.py`
- Tests: `api/tests/pair_trading/test_section_headline_count.py` (new), `test_universe_router.py`

Untouched (P2a-1): every file of the exit gate's `git diff --exit-code` list (empty diff). Under `timeline/`, only `TimelineSection.tsx`, `TimelineContextControls.tsx` and their test files changed.

## 5. Commits

Branch `claude/pt-ui-2a-tabs`:

| SHA | Step |
|---|---|
| `5dbc7d44` | 4a API: `headlines_24h` on `/section` |
| `06d2dfdb` | 1 `links.ts` |
| `064051e3` | 2, 3, 4b, 5, 6, 7, 8 web (D-2) |
| `26fe4daa` | 9 E2E |
| (this commit) | `/section` router field set; E2E "As known on" waits for the new value; report and PLAN rows |

## 6. Tests run

Machine: the owner PC (Windows 10, 8 GB), worktree `my_site-pt-ui-2a`. Free memory was 0.4 to 1.7 GB throughout, because other agents' pytest runs and a `next build` in the live checkout were running.

| Check | Result | UTC | SHA |
|---|---|---|---|
| R2 | confirmed: `TimelineSection` read its settings once (`useState(() => readSettings(params))`) and wrote `tl_asof` back from its own state | 14-12-26 | `9313d7ac` |
| R3 | vitest: the shell control's `router.replace` reaches the mounted Timeline, the next stubs and context requests carry the new `asof`, and the lanes element stays the same node. E2E: the new value's stubs request with no page load | 15-12-26 | code at `064051e3` |
| R6 | `pt-headlines` in `pair-trading-headlines.spec.ts`, `pair-trading-screen.spec.ts:133`, `pair-trading-pair.spec.ts:185`, `pair-trading-section.spec.ts:88` and `:258` (UI-60 walk); `HeadlinesLane` mounted only in `layout.tsx` | 14-12-26 | `9313d7ac` |
| R7 | never-collected code `not-collected-yet`; newest `items-2026-12.json` on the data copy: 753,956 bytes, 1,362 items, read in 35.5 ms (< 50 ms) | 14-12-26 | n/a |
| `pnpm exec tsc --noEmit` | no error | 2026-12-15T00:00Z | `064051e3` code |
| `pnpm test` | 129 files, 1,278 tests passed | 2026-12-15T00:00Z to 00:04Z | `064051e3` code |
| `pnpm build:islands` | built; no island, vite config or loader file changed (empty diff), entry chunk 903.94 kB / 212.75 kB gzip | 2026-12-15T01:3xZ | `26fe4daa` |
| `pytest api/tests/tooling_guards -q` | 202 passed | 2026-12-15T00:04Z to 00:09Z | code at `5dbc7d44` |
| `pytest api/tests/pair_trading -q -k "section or headline"` | 440 passed, 3 failed: `test_universe_router` field set (fixed, then 1 passed alone); `test_section_source_failure[gdelt-crypto]` recorded and missing-store (B-2) | 2026-12-15T00:49Z to 01:26Z | `26fe4daa` |
| `pytest test_section_headline_count.py` | 7 passed | 2026-12-14 | `5dbc7d44` |
| E2E run 1: the five D-P2-11 files | 56 passed, 3 failed, 5 not run (the serial section file stops at its first failure). Failed: `pair-trading-headlines.spec.ts:82` and `pair-trading-pair.spec.ts:221` (the R1 baseline's `headlines:68` and `pair:218`, moved by line; same "source unavailable" vs "no headlines in this period" date-window failure), and the new "As known on" test (it caught the in-flight request with the old value; fixed to wait for the new one) | 2026-12-14T23:5xZ to 2026-12-15T00:1xZ | `064051e3` code |
| E2E run 2: `pair-trading-section.spec.ts -g "PT-UI-2a"` | 8 passed, 1 failed (UI-59 Paper: `pt-chart-host` top 899 px > 400; B-1), 1 not run (Dusk, after the serial stop). UI-58 (every view and tab ≤ 6,000 px) passed | 2026-12-15T01:28Z to 01:33Z | code of this commit |
| `git diff --name-only origin/main -- api` | only the four api files of "Changed (api)" (plus `api/tests/**`) | 2026-12-15T01:0xZ | `26fe4daa` |
| `git diff --exit-code origin/main -- <P2a-1 list>` | no output | same | same |
| `git diff --name-only origin/main -- web/components/pair-trading/timeline` | `TimelineSection.tsx`, `TimelineContextControls.tsx` and their two `__tests__` files | same | same |
| `git diff --check origin/main` | no output | same | same |

## 7. Tests NOT run (and why)

- **The full `pnpm test:e2e` (exit gate):** free memory stayed under 1.5 GB, so per the envelope only the D-P2-11 files ran; the planner runs the full suite in the cloud. A full R1 baseline run was not made either; the R1 list in the PLAN (cloud, `main` 1c6bb9f) is the comparison.
- **UI-59 in Dusk and both themes in Quant Mode:** they did not run, because the serial section file stops at the Paper failure (B-1).
- **R4 (page heights and chart top before the change) and R5 (`/timeline/context` cold and warm times for the market quarters):** not measured, because they need a second server pair on the low-memory PC. The E2E after the change gives the numbers that count: every view and tab is ≤ 6,000 px, and the Screen chart's top is at 899 px. The market panel's requests are the Timeline's 1d tiles; Slice 2's step 13 timings apply.
- The `/section` time before and after the change (R7, part two): not measured, same reason.

## 8. Deviations

- **D-1 (D-P2-10 against `U` 7.9).** `/headlines` serves a lane oldest first, so "the first 20 served items" (D-P2-10) would be the 20 oldest. `U` 7.9 asks for the 20 newest, so the lane shows the end of the served list in served order, and "Show 20 more" adds the 20 before them. When the last click removes the button, focus moves to the first item that click added. No request change, and the web picks items by position only.
- **D-2.** Steps 2 to 8 are one commit, and step 4b's web half is in it (the PLAN asks for one commit per step). Shared files (`pair-trading.css`, `layout.tsx`, the test file) change in several steps.
- **D-3.** Outside the blast radius: the four `lib/api/pair-trading/{screen,co-movement,conditions,headlines}.ts` clients and `ScreenProvider.tsx` / `CoMoveProvider.tsx`. They take an optional `AbortSignal` passed to `getJson`, so leaving a tab aborts its requests (D-P2-3, P2a-11). Request shapes are unchanged (`U` 18). Three existing tests now expect the second argument.
- **D-4.** `TimelineSection` reports the share to the banner when it is the L1 series or one of the L1b channels. Its `useAsofShareShown` call sits before the component's error return (hooks rule).
- **D-5.** The context bar's loading state is one muted line ("Market context loading…"). Its failure note is a `BlockFailed` block, so it sits outside the 32 px line.

## 9. Blockers

- **B-1, UI-59 (Screen tab half).** At 1440 × 900 in Paper on the E2E seed, `pt-chart-host` starts at 899 px. The budget is 400 px (340 in Quant Mode). Above the chart are about 430 px of shell (title, the site `FreshnessStrip` at about 140 px, section status, view tabs, legs with "As known on", count line, context bar, tab row), then about 470 px of the Screen view itself (narrative chips, three info lines, the "Returns since anchor / Co-movement" sub-tabs, interval, anchor and mode controls, the drawn-count line). Meeting the budget needs one or both of:
  - (a) moving the Screen view's control rows below the chart or into one deck line. That means editing `ScreenView.tsx` and `CoinTable.tsx`, which are outside 2a's blast radius and are the Screen table rebuild of PT-UI-2b.
  - (b) folding the `FreshnessStrip` outside Quant Mode. `U` 17 allows that by CSS only, but no rule is specified for normal mode.

  The PLAN's blocker rule applies ("UI-59 ... cannot be met without editing a file of the Untouched list"), so I stopped here. Options for the owner:
  1. Move the UI-59 Screen-tab half to PT-UI-2b, with the table rebuild.
  2. Allow 2a to fold the Screen view's controls into one deck line now.
- **B-2, AC-20 against D-P2-7.** `test_section_source_failure.py` fails each value whose provenance names a source unless that value turns `source-unavailable` when the source fails. The count's `stored.prov` names the source of the newest `ok` run in the window (on the seed, `gdelt-crypto`). D-P2-7 keeps the count `ok` while any approved lane is collected, so a failed `gdelt-crypto` leaves it `ok`, and the test fails (recorded and missing-store forms). Fixing it means one of:
  1. reading the count as a panel summary in that test (`SUMMARY` and `CONFORM` entries for `/section` `$.headlines_24h.`), as the evidence chart health is read;
  2. a different provenance contract for an aggregate over lanes.

  Either one changes a contract test or the provenance rule, which is an owner decision. I did not change the test.

## 10. Follow-up

- After B-1 and B-2 are decided: one full `pnpm test:e2e` with headroom (cloud), and UI-59 in Dusk and Quant Mode.
- Handoffs from the PLAN are unchanged:
  - PT-UI-4 lists "the Pair page applies `tl_asof`".
  - Timetable Slice 3 shows the shell's `tl_asof` and adds no second writer.
  - Timetable Slice 5 moves the D-P2-8 anchors.

## 11. Context cost

Read: the envelope, the PLAN, `U` 4.1, 4.2, 5.3, 5.4, 6.14, 7.1 (first bullet), 7.4 (first bullet), 7.9, 9.1, 11, 12 (row 5), 13 (the named rows), 17 and 18, `T` 4.5, PT-UI-1 report headings 8 and 10, the blast-radius files, and read-only `common.py`, `context-tiles.ts`, `view-params.ts`, `timeline.ts` (client) and the freshness guard. For B-2 also `test_section_source_failure.py`, `test_seed_section.py` and `sources.py` (`_state`). Root context docs opened: none.

## 12. Review follow-up (planner, cloud, 15-12-26)

The owner delegated both blockers and chose, by card (02:03 UTC), to have the fixes made in the cloud.

- **B-1 decided: UI-59's Screen-tab half moves to PT-UI-2b; 2a holds the shell to the 4.1 rows (new P2a-12).**
  - Measured at 1440 × 900 on the E2E seed, the shell alone ended at 483 px (420 in Quant Mode), so no change to the Screen view could reach 400 (340).
  - The 60 px between the two UI-59 budgets is the strip fold of Quant Mode, so the strip keeps its badge, clock and alert items in normal mode.
  - The rows now are:
    - the title with the view tabs and the Quant Mode pill;
    - the FreshnessStrip (its own line; in Quant Mode its bar sits on the title line);
    - the legs with "As known on" (32 px controls, no outer margin);
    - the section status with the count line.
  - Outside Quant Mode, only the strip's two fixed lines that explain the clock (zone and help) fold, behind the same count button (`QuantModeToggle.tsx`). The context bar's Conditions button stays in view at the end of its scrolling line.
  - Result: the Screen tab content starts at 330 px (233 in Quant Mode). The Pair view starts at 258 (161) and the Timeline at 268 (171). The Screen chart now starts at 746 px (649); 2b gets about 70 px (100) for the Screen rows above it (PLAN handoffs).
- **B-2 decided: the count is a summary over lanes in the AC-20 test.** `SUMMARY` gains `/section $.headlines_24h.`, and `CONFORM` gains `$.headlines_24h.stored` for every `headlines.HEADLINE_SOURCES` id. A lane's failure shows in `lanes_collected` and in its status row, never as 0. `test_section_source_failure.py`: 117 passed (11 min 44 s).
- **Full E2E on `63f5431` (cloud):** 174 passed, 7 failed, 18 did not run.
  - Five failures are the R1 baseline: pair:140, pair:221, section:121, supply:44, supply:82. headlines:68 passed.
  - onchain:291 passes alone on this head and on main, so it is flaky.
  - timeline:42 was new: the taller shell pushed the Timeline's eighth row past the mount band (viewport ± one viewport). It passes with the tighter shell.
  - The 18 that did not run sat behind section:121 in the serial file, including every PT-UI-1 and PT-UI-2a section test. The Phase 09 block now runs last, so those run first. `pair-trading-section.spec.ts` plus `pair-trading-timeline.spec.ts`: 23 passed, 1 failed (section:121 baseline), 3 did not run (after it).
- **Checks on the fix:** `tsc --noEmit` no error; vitest `components/pair-trading lib/pair-trading lib/__tests__` 85 files, 877 passed; `pytest api/tests/pair_trading -k "section or headline"` without the AC-20 file 326 passed (with it, above, 117); `pytest api/tests/tooling_guards` 202 passed; `git diff --check` clean.
- **Full E2E on `9583b81` (cloud, 02:30 to 02:45 UTC):** 190 passed, 6 failed, 3 did not run. The failures are the five R1 baseline tests (pair:140, pair:221, section:425 (was 121), supply:44, supply:82) and the flaky onchain:291. The three that did not run are the Phase 09 tests after section:425. Every PT-UI-1 and PT-UI-2a section test passed, and timeline:42 passed.
