# Bundle D REPORT (18-12-26): Parts 1 to 4 built; every gate run

Branch `claude/bundle-d`, PLAN `bundle-D_PLAN_18-12-26.md`, draft PR (see the PR link on the branch).

## Outcome

All four parts are built, one commit per step, pushed to `claude/bundle-d` (draft PR #317). Part 4 (Slice 7 +
PT-UI-6) added the axe dependency and helper, the a11y/375 px/touch/motion spec, the Appendix B interaction spec,
screenshots, the perf record, the mutation run and the final gates. The gate runs found five faults from earlier
parts; each is fixed (see "Faults found at the gates"). Remaining: CI on the head SHA, the independent review, and the
three perf budgets this bundle cannot meet inside its file limits (see "Perf record"). The independent review found
one blocker (the PLAN commit had reverted main's data-tracks files), two should-fix and two nits; all are fixed and
the reviewer confirmed "no findings" on `567aff79`.

## Part 1: Timetable Slice 6 (TT-48, TT-52 to TT-62, TT-74 to TT-77)

- Step 1 `timeline_footprint.py`: t0 by `align_by` (hour, day-open, day-end; `date_not_precise_enough`, `instant_not_stated`), pair and coin fields of 5.3 as `Measured`, `unlock_days_of_adv` through Phase 06 `compute()` with `load_price(now=t0, price_date=D)`. Checked: `now` only drives `_source_state` in `bar_store.read_bars`. Cached per (event, legs, align_by, orient, frame, bar fingerprints).
- Step 2: `footprint` in `/timeline/events` with both legs; ledger sort by `pair.<field>` / `coin.<field>` in Python with `align_by`, `orient`, values on the page as `sort_values`, missing last with their code, no rank. The 7.4 codes added to `PAIR_TRADING_CLOSED_CODES` (`supervisor_adapters.py`, a registry, not a collector or store).
- Step 3 `timeline_study.py` + `/timeline/study`: presets 97/505/265, exclusions by code, `overlapping_windows`, `numpy.quantile(method="linear")`, null below n 5, paths 50/200, never past the newest close, 422 `cohort_too_large`.
- Step 4 spans: `timeline_select.spans` (2H windows, two or more families, H 6-168, market items on coin rows only with `span_mw`), `in_span` stub bit and ledger facet.
- Step 5 `timeline_export.py` + `/timeline/export`: four tables plus manifest; `cache.parquet_bytes`; zip with fixed timestamps; 50 MB `export_too_large`; code version from `git rev-parse HEAD` at module load (D-D-3).
- Step 6 web: `TimelineStudyView` (`tl_mode=study`, key `s`), ledger footprint column and sort, span brackets and `tl_span_h`, `TimelineExportMenu`. Seed: eight news items on the screen-seeded QNT/XLM pair (bar clock).

## Part 2: PT-UI-5 (UI-35 to UI-40, UI-52, UI-53)

- Step 7 journal: `journal.ts` (`{v: 1}`, `migrate`, newer `v` never overwritten, 2 MB cap and `QuotaExceededError` kept in memory, all-or-nothing import with named reasons) and `JournalTray` (user text `data-user-text`, pre-register switch, one look per definition hash).
- Step 8 small multiples on the Pairs tab: one `/timeline/study` call per pair (at most 9), shared y scale, loaded when opened.
- Step 9 permalinks pin `tl_asof`; "Check again" compares `content_sha256` from `/export?hash_only=true`.
- Step 10 `routers/pair_trading/export.py` (included in `__init__.py`, in `UTILITY_ROUTERS`), views screen, pairs, co-movement, pair, timeline; `ExportManifest` validated on every package and walked by the gate; `/timeline/export` data bytes unchanged.
- Step 11 quant hand-off by feature detection of `/api/catalog/series`; the export is the hand-off until then.

## Part 3: PT-Supply-PIT (UI-41)

- Step 12: a past day-precision unlock in `supply.unlocks()` is valued with the step 1 point-in-time path; future and month-dated unlocks keep today's close with ", not as of the event"; `UnlockEvent.valued_at_event`.

## Part 4: Timetable Slice 7 + PT-UI-6 (TT-63 to TT-66, UI-42 to UI-44, UI-68)

- Step 13: `@axe-core/playwright` 4.14.1 (dev, exact, lockfile); one helper `web/e2e/axe.ts` (WCAG 2.0/2.1/2.2 A and AA tags; serious and critical fail).
- Steps 14-15: `pair-trading-a11y.spec.ts`: every view and state x paper/dusk x 1440/375 px: axe clean, no horizontal page scroll at 375, gate words absent (study list included); 44 px touch targets; reduced motion makes commits and the inspector instant (TT-65); no list rendered twice on the Pair page (UI-68). `pair-trading-interactions.spec.ts`: the Appendix B rows that had no E2E in their new home (I-1, I-5, I-6/I-9, I-7). Fixes: summaries and stand-alone links >= 24 px; links in running text underlined (SC 1.4.1); a 44 px coarse-pointer rule; the "As known on" form wraps under 768 px (closes the Bundle B 375 px follow-up); the context table in a keyboard-reachable scroller; inspector member buttons named by their visible text (SC 2.5.3).
- Step 16 screenshots: one per view, state, palette and width, written by the a11y spec to `web/e2e/artifacts/bundle-d/` (untracked, 75 files).
- Step 16 mutation run (throwaway AST runner, each mutant against the module's own golden tests, separate worktree):

| Module | First pass | After guards | Last pass + hand-checked |
|---|---|---|---|
| `timeline_footprint.py` | 142 / 297 (48 %) | 241 / 297 (81 %) | 260 / 297 (88 %) |
| `timeline_study.py` | not run | 79 / 107 (74 %) | 101 / 107 (94 %) |
| `timeline_export.py` | not run | 31 / 109 (28 %) | 82 / 109 (75 %) |

  Survivors left, all read and judged equivalent or without behaviour: dataclass flags; cache size and TTL; module constants (schema version, 50 MB value, zip timestamp, file mode); JSON encoder flags on values that are never NaN or unsorted; the git-hash lookup; thresholds that no whole bar count can equal (`< 0.8 x 24`, `x 31`, `x 504`); `_flat` threshold variants (zero variance stays zero); window-end checks whose NaN already yields `context_not_collected`; the `-1` shift in price returns before a correlation; frame margins wider than any window (30 d + 20 d + 1 h); `/` for `//` on an exact multiple; branches that cannot run (`t0 ... else 0` after the no-instant return; a volume field with an alignment code, which only exists without t0); `load_price(now=)` not read when a price date is given; the gap-code `start ==` fallback; context-row and attribution guards on states the build never produces.
- Step 16 perf record (below).
- Step 17 gates (below).

## Perf record (T 10.6; data copy `step0-copy/cache` of 12-12, API :8150, collectors and refresh worker off, legs BTC/ETH)

| Measure | Budget | Measured | |
|---|---|---|---|
| `/timeline` warm server total, p95 of 200 random windows <= 731 d | <= 50 ms | 13.7 ms (median 7.1) | met |
| `/timeline` cold (index build) | <= 3 s | 2.37 s | met |
| `/timeline` default payload | <= 300 KB | 141 KB | met |
| `/timeline/events`, 200 ids, warm p95 | <= 20 ms | 8.1 ms | met |
| `/timeline/context` per tile, warm p95 | <= 30 ms | 36.8 ms (median 29.3; first run 30.1) | missed |
| Footprints, 500 events, warm | <= 30 ms | 98 ms over 3 requests (2,068 ms before the cache fix) | missed |
| Footprints, 500 events, cold | <= 1 s | 8.9 s | missed |
| `/timeline/study` (no budget) | | 37 ms server | recorded |
| `/timeline/export` csv, default view (no budget) | | 16.1 s, 210 KB | recorded |

Causes, from profiles on the same copy: a warm context tile spends 31 of 43 ms in `sources.status_rows` reading 68
source-status files and 10 ms in bar fingerprints; footprints warm spend about a third in bar fingerprints (file
stats per coin, by design so a stale result is never served) and the rest in event items; footprints cold spend
4.3 of 8.5 s in the bar read (`bar_store._usd_tail`, `usd_conversion.convert`, row-by-row pandas iteration) and
1.4 s in the 500 events' arithmetic. `sources.py`, `bar_store.py` and `usd_conversion.py` are stores under
`api/data/**` (PLAN "Untouched"), so these stay follow-ups. `rolling_spread` does not run on a warm tile, so the
D-D-6 vectorising follow-up is not what this miss needs.

## Checks (UTC 18-12-26 and 19-12-26)

| Check | Result | SHA |
|---|---|---|
| `test_timeline_footprint.py` | 27 passed | 8addfc3a |
| router, wire, no-verdict, footprint files | 228 passed, 1 failed (wire dump of `footprint`), fixed, rerun green in the step 3 run | 8addfc3a |
| study, wire, paths, no-verdict | 147 passed | 9f07a330 |
| spans, select, wire, router, latency | 123 passed | 3e1ab506 |
| export, paths, no-verdict, freshness guards | 119 passed after 2 fixes (utility path, path guard) | 42295e54 |
| `tsc --noEmit` | clean (each web step) | 07fd6849 to c58ddd8f |
| vitest timeline folder | 190 passed | 07fd6849 |
| Part 1 E2E (study, context, timeline, gestures, headlines; `--trace off`) | 29 passed, 1 failed: `pair-trading-timeline.spec.ts:68` lists one hashed headline id the manifest's agenda does not (a seed-clock item; it passed in the first run) | 07fd6849 |
| export router (every view x format), export, no-verdict, guards, paths | 169 + 23 passed | d44da22c, f0caaaa9 |
| vitest `components/pair-trading` | 53 files, 522 passed | f0caaaa9 |
| discovery E2E (study spec, 7 tests) | 6 passed, UI-38 count fixed (dev-mode effect re-run); rerun 7 passed (3.9 min) | d56f5419 |
| supply and unlock-measures tests | 220 passed; `test_supply_pit.py` 5 passed; supply/pair vitest 67 passed | 3d7ac6ed |


Step 17 gates on the final code (`e3bbe228` and its parents):

| Gate | Result |
|---|---|
| api pytest, `api/tests/pair_trading` | 2,469 passed, 8 failed: 6 the payload gate on the section export (fixed, `ccf73bf9`); 2 load-sensitive under `-n` (`test_loop_side_cpu_stays_within_10_ms_p95...`, `test_budget_isolation...two_processes`), both green alone with the gate files (122 passed) |
| api pytest, the rest | 7,791 passed, 4 failed: `test_browser_host` (browser busy), `test_seed_narrative_fixture` x2 (DuckDB `Invalid data`), `test_api_process_smoke` (perp start-up); no bundle file in those areas |
| `tsc --noEmit` | clean |
| vitest, three full runs in a row | 1,447 / 1,447 each (after the token fix `b82d8f8a`, and again after `e3bbe228`) |
| island build | built |
| a11y + interactions spec alone | 75 / 75 (quiet machine) |
| full E2E, run 1 (`b82d8f8a`) | 297 passed, 16 failed: baseline onchain:291/462, headlines:82, system-status:6, timeline:68; timeline:181 and :242 (bundle faults, green on `main`, fixed in `e3bbe228`); 9 a11y cases stuck loading (75 / 75 alone) |
| full E2E, run 2 (`e3bbe228`, final) | 302 passed, 11 failed: baseline onchain:291, headlines:82, screen:114, system-status:6, timeline:68; chart-comparison:51, screen:476 and 4 a11y cases failed waiting for hydration or data (palette attribute empty, `aria-busy` after 60 s); rerun alone: chart-comparison + screen 57 / 57, a11y + interactions 75 / 75 |
| timeline + study specs after `e3bbe228` | 21 / 21 (timeline 14 / 14 also on `main` 2133073f) |

## Faults found at the gates (fixed)

- Footprint cache never hit across requests: `limits()` put the retention bound to the millisecond into the cache key. Now the first retained close on the hour grid (same comparisons for hourly closes); warm 500 events 2,068 ms to 98 ms. Test: two requests in one hour read bars once.
- `test_timeline_stubs` expected the version list last on the event model; Slice 6 appends the footprint after it.
- The payload gate walked the two zip routes; it now skips `UTILITY_PATHS` like the contract test.
- Study and span strokes used undefined `--text-*`/`--border` tokens (drawn in `currentColor`); now the section ink and axis tokens.
- The permalink line and the journal tray sat above the timetable plot and pushed it down: Ctrl+wheel landed at the fold (TT-34) and the lanes, mounted by viewport, left the incident row unmounted (TT-40/44). Both now below the ledger; the pre-registration notice says where the journal is.

## Independent review (reviewer agent, opus) and the fixes after it

- Blocker: `4a5e20ce` (the PLAN and REF commit) was written from a stale tree and reverted 66 paths that `main` has: the approved B03 unlock batch (55 schedules), `sources.json`, `governance_spaces.json`, `headline_tag_rules.json`, `headlines_json.py`, their tests and the data-tracks docs. `db090e96` restores every one from `origin/main`; `git diff origin/main...HEAD -- api/data` now lists only `cache.py` and `supervisor_adapters.py`.
- Should-fix: the journal recorded the hash at the press minute and checked it at the entry's creation minute (false "data changed"); both now pin the creation minute (`933ffcbf`, vitest with a 47-minute and a two-day gap).
- Should-fix: the section export's `view=timeline` ignored the view's settings; it now forwards scope, news, align_by, orient, preset, hedge, z_fit, anchor and narr like the export menu, and refuses an unknown tf, hedge or z_fit (`52c01e2f`, pytest against `/timeline/export`).
- Nits: `exportParamsFrom` leaves out values the view would replace with its default; `tiers.ts` moved to `lib/pair-trading/timeline-tiers.ts` (`567aff79`). Reviewer: no findings.
- CI on `567aff79` crossed midnight UTC: the study's `headlines_stored_from` came from the snapshot's build time and moved a day between two requests. It now uses the request clock, as `coverage.py` does (`6c75b30b`, route test).

Checks on the final code (`6c75b30b` and its parents):

| Check | Result |
|---|---|
| vitest, three full runs (`567aff79`) | 1,448 / 1,448 each |
| `tsc --noEmit` | clean |
| api pytest `pair_trading` + `tooling_guards` (`567aff79`, data restored) | 2,763 passed, 0 failed |
| study, source-failure, payload gate, router (`6c75b30b`) | 288 passed, 1 failed: the loop-CPU timing test while an E2E server started; alone 1 passed |
| export router | 28 passed |
| Pair Trading E2E specs (11 files) | 175 passed, 6 failed, 14 not run (serial blocks after a failure): `section:390` and `timeline:68` fail on `main` too at the same hour (with `screen:114`); `screen:241` and `headlines:64` pass alone; 2 a11y cases loading after 60 s (75 / 75 alone) |
| open PRs touching the same files | none (#316 shares no file) |


- D-1 Steps done 10 before 8 and 9 (the section export's `hash_only` serves step 9).
- D-2 `/export?hash_only=true` answers the hash as JSON: the API's CORS (`api/main.py`, Untouched) exposes no custom header, so `X-Content-SHA256` is sent but not readable cross-origin.
- D-3 Study paths are rounded to 1e-6 log units (0.0001 %) to hold the 1 MB payload at 200 paths in `14d_30d`; statistics are unrounded.
- D-4 The study seed uses QNT/XLM news (drawn for pinned legs only, TT-41) so other views' rows and counts do not change; its E2E aligns on known time (headlines are first seen after they are published).
- D-5 `no_verdict.UTILITY_PATHS` (the two zip routes) and the copy helper `forbiddenIn` now skip `data-user-text` (UI-44).

## Gate choices

`/timeline/study` in `PHASE_01_PATHS` and `SECTION_MODELS`; `/timeline/export` and `/export` in `PHASE_01_PATHS` and `UTILITY_PATHS`; `export.py` in `UTILITY_ROUTERS`; `ExportManifest` walked by the schema gate and `COMOVE_WORDS`.

## Follow-ups

- Perf: done in "Post-review fixes 2" (all three budgets met).
- `pair-trading-timeline.spec.ts:68` failed once in Part 1 and once in the first full run, passed in every other run: a seed-clock headline (same class as the baseline headlines:68/82).
- The lanes re-measure their mounted band only on scroll, resize or geometry change; a layout shift above the plot leaves the band stale until the next scroll (Bundle B virtualisation). Not hit after `e3bbe228`.
- Not folded (D-D-6): both-legs double ring on leg rows.


## E2E under a full run

Two full runs on the owner PC failed a different handful of page-load waits each time (palette attribute not set,
loading markers still on after 60 s, lanes not mounted), in specs this bundle changed and in specs it did not
(`/equities` comparison chart). Every one passed when its spec ran alone. Free memory was about 1 GB during the runs.
The new a11y spec loads 75 pages, so it meets this more often than older specs; its waits were not loosened.
CI's own run decides; if it shows the same, the next step is a hydration-ready wait in the shared E2E helpers.

## Post-review fixes 2 (19-12-26, envelope `pr317-review-fix_19-12-26`)

| Item | Fix | Commit |
|---|---|---|
| 1 Blocker UI-39 | A view on its default range left `tl_from`/`tl_to` out, and the server's default range moves with the clock, so "Check again" a day later hashed another window. `permalink()` (new `withRange`) and the journal's view URL pin the window on screen; an explicit range is kept; the server rule is unchanged. Tests: vitest range pinning, vitest journal record + check two days later with the real `dataHash` (network mocked); pytest `/export?view=timeline&hash_only=true` with explicit `asof`, `start`, `end` gives the same `content_sha256` with `_now()` moved two days. A browser test cannot run the server's default-range rule, so the server half is the API test. | `90504689` |
| 2 Should-fix | `view=pairs` exported page 1 (100 pairs); it now joins every page of the one cached scan, rows sorted by (long, short). The seeded universe has 8 coins, so the test cuts the page to 5: six pages, all n(n-1)/2 rows exported. | `74797180` |
| 3 Perf | Below. Owner exception: `sources.py`, `bar_store.py`, `usd_conversion.py`, `identity.py` for speed only. | `016a76d6` |

Perf record, same method and data copy as before (`bd_perf.py`: fresh API on :8150 over `step0-copy/cache`, collectors and refresh worker off, legs BTC/ETH; footprints are the 500 first ids of the default view in requests of 200, 200 and 100, server totals summed):

| Measure | Budget | Before (report record, `9bbfe482`) | After, 4 runs (`016a76d6`) |
|---|---|---|---|
| `/timeline/context` per tile, warm p95 | <= 30 ms | 36.8 ms | 13.6, 17.5, 18.9, 14.6 ms |
| Footprints, 500 events, cold | <= 1 s | 8,855 ms | 846, 824, 830, 809 ms |
| Footprints, 500 events, warm | <= 30 ms | 98 ms | 19.2, 22.2, 22.2, 23.7 ms |
| `/timeline` warm p95 (200 windows) | <= 50 ms | 13.7 ms | 9.4, 8.9, 9.4, 9.0 ms |
| `/timeline` cold | <= 3 s | 2.37 s | 0.70, 0.70, 0.58, 0.62 s |
| `/timeline/events`, 200 ids, warm p95 | <= 20 ms | 8.1 ms | 5.1, 4.8, 5.8, 3.7 ms |
| `/timeline` default payload | <= 300 KB | 141 KB | 141 KB |
| `/timeline/study` (no budget) | | 37 ms | 20, 15, 16, 16 ms |
| `/timeline/export` csv (no budget) | | 16.1 s | 3.8, 3.2, 3.2, 3.4 s |

What changed (output identical, nothing time-based; every key is live file stats):
- Status and registry files: `sources._read_status` and `sources.load` parse a file again only when its (mtime_ns, size) changes; `identity.load_registry` keys on the registry and overlay stats instead of reading their bytes.
- Store read: conversion by index lookup when the conversion timestamps are unique (the merge otherwise) and one vector `usd_state`; conversion-gap runs in one vector pass; each file's rows grouped once per batch; partition lists kept per folder mtime (the per-file `os.stat` stays and catches a rewrite in place); naive timestamps localised directly.
- Footprints: bars read on the events' grid only (start on a 30-day step, end the newest close; a request reuses a covering grid), kept per coin on the coin's own fingerprint; the whole answer cached per (snapshot generation, rows, key) and served as JSON; pair and coin blocks shared by events with the same t0, code and orientation; log closes and daily volume sums once per load; `np.corrcoef` on the arrays (the value `mean_pair_correlation` returns for two rows); one fingerprint pass per request, one stat per path.
- Never-stale gap closed on the way: an unlock's days of volume read daily bars, which were not in the key; the daily-bar files of coins with an unlock now are.
- Events payload: the visible version of every id from one mask.

Guards: golden records written by the code before item 3 (`74797180`) on the existing fixtures and checked byte for byte: converted bars of every case in `test_bar_store_many` (`usd_bars_many.json`), footprints on the stored two-leg and curved-price fixtures for both alignments, both orientations, `asof` and no legs, and the field functions on hand-built series. On the data copy: converted bars (1h, 4h, 1d), footprints (three settings), status rows and the events payload (with and without legs, live and `asof`) equal the pre-change module. The footprint records are checked byte for byte on Windows, where the pre-change code wrote them; CI (Linux) checks the same structure with every number to 1e-12 (relative, or absolute for values near zero such as a correlation change of two values near 1), because `log`/`exp` differ in the last bits between the platforms' math libraries for the old code as much as for the new (the first CI run on `fad53086` failed only on that). The converted-bars record is exact arithmetic and is checked byte for byte everywhere. A rewritten partition, a new partition file and a `sources.json` edit each change the next footprint answer. The bar_store, usd_conversion, sources, identity and timeline test files pass in full (693).

Final checks on `016a76d6` (code head; the docs commit after it changes no code):

| Check | Result |
|---|---|
| full api pytest (`api/`, parallel) | 10,284 passed, 35 skipped, 5 failed; each failed file re-run alone: `test_deploy_config_shape` (PowerShell subprocess timeout), `test_api_process_smoke` (Windows file lock) and `test_budget_isolation` (subprocess timeout) pass alone (49 passed with the narrative file); `test_seed_narrative_fixture` (DuckDB `Invalid data` reading a narrative parquet under load) passes alone on this branch and on `main` (5 / 5); none touches a file of this envelope; out of scope here, noted for the owner |
| full vitest | 153 files, 1,450 / 1,450 |
| `tsc --noEmit` | clean |
| `pnpm build:islands` | built |
| touched files during the work | export router 30, journal + timeline vitest 206, store/sources/identity/timeline 693, golden 4, never-stale 3 |
