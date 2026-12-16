---
name: bundle-B-report
description: "Worker report for Bundle B (PT-UI-2c2, Timetable Slice 3, PT-UI-3): all three parts built, part checks green, exit gate recorded below."
date: 16-12-26
metadata:
  domain: pair-trading
  task: Bundle B
  branch: claude/bundle-b
---

# Bundle B report

## Outcome

All three parts are built on `claude/bundle-b` (draft PR #309), and every part check passed. The exit gate is complete: the two new E2E failures of the first full run (`screen:114`, `timeline:152`) were test races, fixed in `f995d53b`. The full E2E rerun shows only failures from outside this bundle. The run paused once on the memory rule (03:55 to 05:00 UTC).

## Per part

| Part | Commits | What |
|---|---|---|
| 1 PT-UI-2c2 | `f8cf671d` `c24c09ee` `0b2443f0` `894e3079` `aeab6bb3` | Coin drawer from the Screen and Coverage tables (`pt_coin`, five lazy disclosures, treasury "Show all n"); one epoch-sync bus with `setCursor`/`onCursor` on the islands (UI-51); x ticks by width and narrow end labels (UI-66); the leg-selection race fixed with a function-form `update` (D-B-3). |
| 2 Timetable Slice 3 | `1e35df57` `1a35cca2` `c72502cf` `2a3c3cea` `91c01db8` | Colour is the leg only (`color`/`currentColor`, other coins neutral) and a both-legs item is drawn on both leg rows with a double ring (TT-31, TT-33); token contrast and CVD test (TT-32); the 9.2 key map as a pure `keyTarget` plus mark actions (TT-35); polite status region, 500 ms (TT-36); scope control sent to the server (TT-37, TT-38); every `tl_*` round-trips and a filled "filters on · reset" (TT-39); 1Y preset, the 731-day range asked once, the hatched `headlines_not_retained` band on headlines and governance and the cutoff in the counts (TT-72, D-B-4). |
| 3 PT-UI-3 | `5ab28aa7` `051f3830` | `/screen/pairs` and `/screen/co-movement/matrix` (sync `def`, `screen.cached`, fingerprints); `distribution_short_history` (D-B-7); Pairs and Co-movement tabs (D-B-8) with set editor, Python sort and pages, range track with the `share_below` sentence, ratio sparkline, ⇄ and "Open pair"/"Open in timetable"; matrix on `MatrixCanvas` with readout, inspector links, twin table, `pt_cmo`, `pt_cmd`. |

Step 0: R2 `/headlines?coin=` exists. R3 every reused function imports without I/O beyond bar reads (`rolling_spread`, `co_movement_stats`, `spread_vol`, `pair._prices`/`_ratio_on`; `scipy` 1.18.1 is installed). R4 `share_below` for 435 pairs cold, L = 90, `ols`: **1,450 ms** on this PC (spec: 219 ms in the cloud), under the 2 s stop line; most of it is `rolling_spread`'s per-bar Python loop. R5 `/timeline` did not serve the cutoff: one field added.

## Checks run (UTC, 16-12-26)

| Check | Result | Time | SHA |
|---|---|---|---|
| Part 1: `build:islands`; vitest `components/pair-trading lib/pair-trading` | OK; 566 passed | 05:11–05:21 | `398df0f2` |
| Part 1 E2E screen, section, supply | 47 passed, 2 failed → fixed (test scope); rerun 52 passed, 1 failed (cold API) → 4 passed | 05:21–05:47 | `aeab6bb3` |
| Part 2 vitest `components/pair-trading/timeline lib/pair-trading` | 309 passed | 06:1x | `1a35cca2` |
| pytest timeline router + wire | 96 passed | 06:1x | `1a35cca2` |
| Part 2 E2E timeline, timetable-context, timetable-gestures, contrast | 45 passed, 1 failed (hover after page scroll) → 1 passed | 06:24–06:36 | `c72502cf` |
| Part 3 pytest pair scan + matrix | 43 passed | 06:39 | pre-`5ab28aa7` |
| Part 3 pytest source failure, no-verdict, timeline wire | 228 passed (after 2 fix cycles) | 07:13–07:24 | `91c01db8` |
| Part 3 E2E section, screen, contrast | 83 passed, 1 failed (test-id clash) → 11 passed | 07:24–07:43 | `051f3830` |
| Exit gate | see below | | `47a4fb32` (main `e848ddfa` merged) |


**Exit gate on `47a4fb32` (main `e848ddfa` merged):**

| Check | Result | UTC |
|---|---|---|
| `pytest api/tests` | 9,909 passed, 32 failed, 35 skipped. Every failure is outside pair trading and fails again when run alone (perp seed "unique prefixed directory beneath temp", attention proxy health, browser lock, narrative seed duckdb, cycle wiring). Treated as unrelated: environment or main. | 07:43–08:21 |
| `tsc --noEmit` | clean | 08:25 |
| `build:islands` | OK | 08:26 |
| `vitest run` (all) | 139 files, 1,365 passed | 08:25–08:28 |
| Full E2E | 211 passed, 5 failed (08:29–09:00). Baseline or outside this bundle: `chart-comparison:51` (equities 375 px), `onchain:291` (flaky), `pair:221` (baseline). **New:** `screen:114` UI-19 (row order after the drawer closes); `timeline:152` TT-35 (the first mark took over 30 s to appear on a cold run, `focus` timed out; it passed in the Part 2 check) | 08:29–09:00 |
| Untouched diff, `git diff --check` | only the D-B-4 field (`timeline_wire.py`) and the D-B-7 code (`supervisor_adapters.py`); check clean | 08:3x |
| Fix `f995d53b` (tests only) | `screen:114`: the test sorted before `/screen` loaded, so the captured order was the universe order; it now waits for `pt-since-TRX`, as UI-11 does. `timeline:152`: 90 s budget and an explicit wait for the first mark. `pair-trading-screen.spec.ts` + `pair-trading-timeline.spec.ts`: 38 passed | 12:5x–13:1x |
| Full E2E rerun on `f995d53b` | 214 passed, 2 failed (13:18–13:52). `pair:221` is baseline. `headlines:82` fails because of the time of day, not this bundle. The seeder fixes the headline run at `min(today 12:00 UTC, now)` (`pair_trading_seed/headlines.py:95`), and `gdelt-crypto` goes stale after 2,700 s, so any run after 12:45 UTC reads the publisher lane as source-unavailable. It passed in the 08:29 run, and no Bundle B file touches headlines. Not fixed here (outside scope); a follow-up for the seed. | 13:18–13:52 |
| CI on `809a646e` | pytest shard 2 failed: `test_seed_conditions.py` off-Windows test (`a coin without trade count`), plus 58 setup errors in `test_section_source_failure.py`, whose `stack` fixture runs the same seed chain. Cause: each seed read its own wall clock, and the CI chain crossed 14:00 UTC after the screen seed wrote its bars. The conditions seed then rewrote 20 of SUI's bars instead of 21 and counted no coin without trade count, and the pair seed failed `context spread volatility` and `two venue rows`. Reproduced by giving those two seeds a clock one hour later. | 13:57 |
| Fix `b36f8087` | the pair and conditions seeds take the screen seed's bar clock (`screen.bar_clock(facts)`). New test `test_a_chain_that_crosses_the_hour_still_comes_out_as_designed` fails on the old seeds with the CI messages and passes now. Local: seed conditions/screen/section and `test_section_source_failure.py` 166 passed, `test_pair_seed.py` + `test_seed_supply.py` 22 passed. CI run 49824234968: all three jobs green. | 14:3x–15:4x |

**Next:** independent review, then mark PR #309 ready.

## Deviations

- **Leg ink without a token.** A `--pt-tl-ink` custom property broke UI-1 (pair-trading.css defines only the two tints); marks use `color` and `currentColor` instead.
- **Retention cutoff served from the request time** (`now − KEEP_DAYS`), not the snapshot's build time: AC-20 compares whole payloads after each snapshot rebuild, and the build-time instant moved. The two differ by at most the snapshot's age.
- **Every tab is built**, so the "tab not built yet" note and `openTab` are removed with their tests; an unknown `pt_tab` is already dropped with a note by `view-params.ts`.
- **Screen chart tabs renamed** `pt-chart-tab-*`: `pt-tab-co-movement` named both the chart tab and the new tab link.
- **Scope buttons** are named "Scope: All" etc.: "All" clashed with the window preset.
- **UI-64 at 375 px** asserts the drawer adds no page width. The page itself is wider than 375 px (site rail, as-of form, status table): pre-existing.
- **Matrix inspector** shows the cell readout and both links; the rolling r is reached through "Open in timetable" (L1b) rather than drawn in the inspector.
- **Tool slip.** One `sed` edit in Part 1 (drawer sparkline width) and one `sd` rename of three test ids, where the edit tool should have been used.
- `web/e2e/artifacts/p07-timeline-*-v2.png` are rewritten by the E2E run and left uncommitted.

## Gate choices

- New routes in `PHASE_01_PATHS`, `SECTION_MODELS`, `SEEDED_REQUESTS` (4 requests), `COMOVE_MODELS`, `COMOVE_PATHS`.
- AC-20: each scan row names its legs' sources (`rows[].sources`). The matrix is one `SUMMARY` pattern: a cross-coin table over every coin's own series, named by the response's status rows. No `CONFORM` row.
- "passive" appears nowhere; no verdict word in copy (the Pairs intro first said "no ranking" and was reworded).

## Follow-ups

- `rolling_spread` per-bar loop: vectorising it would bring R4 near the spec's 219 ms.
- Page width at 375 px (site rail, as-of form, status table): a responsive slice.
- `s` (event view) in the key map waits for Slice 6.
