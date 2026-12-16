---
name: bundle-C-report
description: "Worker report for Bundle C (Timetable Slice 4, PT-UI-4 Pair workbench, Timetable Slice 5): all three parts built, part checks green, exit gate below."
date: 16-12-26
metadata:
  domain: pair-trading
  task: Bundle C
  branch: claude/bundle-c
---

# Bundle C report

## Outcome

All three parts are built on `claude/bundle-c`, one commit per step (`831046d2` to `c853019e`), plus three exit-gate fixes (`1a36d785`, `d93082ef`, `396a3535`). That is 28 commits with this report on `origin/main` `7cb5bd3`, which has not moved since. Each part check passed after at most one fix cycle. Exit gate: every failure left is on the baseline list or outside this bundle (below). The draft PR is opened with this report.

## Per part

| Part | Commits | What |
|---|---|---|
| 1 Timetable Slice 4 | `831046d2` `293af12e` `b33e2abb` `d83f01e7` `91205492` `09743137` `7e818ae5` `84608303` | Five headline kinds served and drawn (news, release, advisory, official, incident; `families`, `news` with `news=all`), news for the legs unless "News for all coins" (TT-40, TT-41); kind contract table and countdown words in both word lists (TT-42, TT-46); `emission_segments` bands with the rate as stated (TT-43); cliff stems, one-off and step-change shapes, open-ended incidents (TT-44); `planned` scheduled lines, 8 in view then "+N scheduled" (TT-45). |
| 2 PT-UI-4 | `eefb5a48` `097c3836` `0f7511af` `02edc46c` `7a9b789e` `c5bdd271` `9369c129` `2b2a848b` `8380028f` `656f4cdb` | Splitter and width presets (UI-50, UI-31); workbench with the context bar and the evidence tabs, events from `/timeline` (UI-57); canvas modes Ratio, Legs and Spread z from `/timeline/context`, "Anchor here" writes `tl_anchor` (UI-29, UI-30); `z_hist` and the distribution strip (UI-32); one home per list and the reserved Q4 slot (UI-33); activity cards with the table in a drawer (UI-65); treasury cap (UI-67); price-date label (UI-34); Dusk stages (UI-62); own islands entry (UI-69); `/section` after `/pair` (UI-56); first chart by 400 px (UI-59). |
| 3 Timetable Slice 5 | `1ad83357` `80ce0ce5` `3de81150` `c853019e` | TT-73 router test (no server change needed); window-linked ledger with "N of M in this window", "Whole range", server sort by date, coin or kind with `aria-sort`, and facets (TT-47); `PairTimetable` (the Timeline's `Timetable`, compact) in the Q4 slot (TT-49); the TT-50 equality pytest; links keep legs, window and anchor both ways, with one attribution per page (TT-51). |

Islands build (S14, gzip of each entry plus its static imports): Pair Trading pages **211,771 → 174,273 B**; other island pages **211,771 → 211,208 B**. `pair-trading.js` → `live-props` chunk only; `spread-chart.js` → 8 shared chunks. The E2E network check passes: `/screener` loads no Pair Trading chunk, and the Pair page loads no `spread-chart.js`.

## Checks run (UTC, 16-12-26)

| Check | Result | SHA |
|---|---|---|
| Part 1 pytest (touched) | 305 passed; section seed + source failure 147 passed | `84608303` |
| Part 1 vitest timeline, `tsc` | 176 passed; clean | `84608303` |
| Part 1 E2E timeline, timetable-context, timetable-gestures | 13 passed after the seed-day fix (`84608303`) | `84608303` |
| Part 2 vitest pair, evidence, timeline, islands callers | 37 + 43 + 56 + 84 passed; `tsc` clean; `build:islands` OK | `8380028f` |
| Part 2 E2E pair + chart-comparison (17:0x) | 41 passed, 7 failed → fix cycle 1: 4 test expectations updated (supply-block home, kept keys on the timeline link, default anchor needs a URL without `anchor`, UI-59 measured at the canvas box) and one layout fix (anchor line and width presets moved under the chart; it started at 509 px) | `8380028f` |
| Part 2 E2E rerun (17:2x) | 29 passed, 2 failed (`pt-leg-evidence-strip`, which Step 18 replaced; covered by the Part 3 run) | `656f4cdb` |
| Part 3 pytest TT-73 + TT-50 | 6 + 1 passed | `3de81150` |
| Part 3 vitest ledger, PairTimetable, evidence, timeline API | 191 + 11 passed | `3de81150` |
| Part 3 E2E pair + timeline (18:3x) | 34 passed, 1 failed (old manifest-ledger test read the rows before the window-linked page) → test waits for the page: timeline spec 14 passed | `c853019e` |

**Exit gate (HEAD `396a3535`):**

| Check | Result | UTC |
|---|---|---|
| pytest `api/tests` | Serial `-n0` hit the 3,500 s cap at 68%. `-n 2`: both workers went down at 94% (`node down: Not properly terminated`, then a GIL fatal error in the controller); the cause is not known. Rerun in parts: `pair_trading` up to `test_timeline_index` 1,834 passed, 13 failed; from `test_timeline_index` on 481 passed. Everything else (`-n 2`): 7,676 passed, 4 failed, 34 skipped. | 17:58–21:52 |
| ↳ mine, fixed | `test_web_word_list_equals_the_api_lists` (the countdown words are in the web list) and 12 × `test_family_aged_around_its_threshold` (a `families[]` state changed without naming its sources): `1a36d785` adds `families[].sources`, 45 passed. `test_perp_label_scope` ("passive" in a code comment): `d93082ef`, 44 passed. | 21:0x–21:52 |
| ↳ not this bundle | `perp/test_api_process_smoke` (WinError 32 file lock), `perp/test_plumbing_api`, `scripts/test_seed_narrative_fixture` (DuckDB `Invalid data`): the same environment failures as in the Bundle B gate | |
| `tsc --noEmit`; `build:islands` | clean; OK | 21:52 |
| `vitest run` (all) | 147 files, 1,419 passed | 21:52–21:55 |
| Full E2E | 227 + 1 passed, 4 failed. Baseline: `onchain:291` (flaky) and `headlines:82` (seed clock after 12:45 UTC). `screen:114` UI-19 (scroll after the drawer closes) passed when run alone, as it did in Bundle B (flaky). **Mine:** `timeline:68`: with the whole range in view, the window-linked ledger sent explicit days and got one extra id. Fixed in `396a3535` (a covering window asks as the stubs do); the timeline spec and `screen:114` then gave 15 passed. | 21:55–22:38 |
| Untouched diff | no Untouched file changed; Svelte changes only in `pair-trading-ratio.svelte` and `pair-trading-screen.svelte` | 18:0x |

## Deviations

- **Asof on the Pair page:** `tl_asof` applies to the Spread z context tiles only. `/pair` has no `asof` parameter and its math is Untouched, so the other blocks keep the `AsofNotApplied` note.
- **Distribution strip only in Spread z mode** (z has one home); Ratio mode makes no context request. `z_hist` is served only in the tile that holds the newest close.
- **Uint16 stub flags** (S4): 8-bit decoding dropped `inside_1d` and every Slice 4 bit; widened to `Uint16Array`.
- **CSS guard** in the pair-view test now allows custom properties declared in the same file (`--pt-canvas`).
- **Seed** (S6): Slice 4 headline items moved to separate days so they never cluster with the FIL listings; `github-advisories` left `STATUS_ONLY` (`7e818ae5`) because the timetable serves it now.
- **ChartCore not adopted (D-C-8):** no geometry comparison against the root build was run, so `layerchart/svg` `Svg` stays, as the decision allows.
- **UI-69 test location:** `playwright.config.ts` lists specs explicitly and is Untouched, so the network check sits in `pair-trading-pair.spec.ts`.
- **Q4 slot range** follows `tl_from`/`tl_to` when the URL carries them (TT-51 "window both ways"); otherwise the evidence window.
- **Ledger window:** it asks for the visible window's UTC days, 250 ms after the days change (first page at once).
- **Tool slips:** one `sed` no-op on a test import line and one `cat >>` that created an empty `timeline.css` (removed before commit); the edit tool should have been used.
- `web/e2e/artifacts/p07-*.png` are rewritten by E2E runs and left uncommitted.

## Gate choices

- New response fields: `families` (with `sources`), `news`, `emission_segments`, `planned` (`/timeline`), `extra.z_hist` (`/timeline/context`). Stub flags 512 `market_row`, 1024 `one_off`, 2048 `step_change`.
- AC-20: `extra.z_hist` is a `SUMMARY` row (a histogram of the pair's own served z, named by the tile's sources).
- No verdict word; countdown words (`T-minus`, "in N days" pattern and others) are in both word lists and in `payload_problems`.

## Follow-ups

- ChartCore geometry check (D-C-8) if the island size matters further.
- Full `api/tests` no longer fits one hour on this PC serially, and two xdist workers crashed at 94%; the cause is not known.
- `uvicorn` access-log `ValueError` noise from `api/tests/comparison_e2e.py` during E2E (no test impact).
- Headlines seed clock after 12:45 UTC (from Bundle B) still applies to `headlines:68/82`.
