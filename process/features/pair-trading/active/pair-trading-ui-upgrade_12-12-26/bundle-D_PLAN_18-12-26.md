# Bundle D PLAN (final): Timetable Slice 6 + PT-UI-5 + PT-Supply-PIT + Timetable Slice 7 / PT-UI-6 (18-12-26)

The last Pair Trading bundle: after it, every acceptance row of both specs is built. One branch `claude/bundle-d`, one draft PR, one report. Owner 18-12-26: "aim to finish the whole section soon"; standing rule: bundle, no drop in quality.

Specs (normative): U = `pair-trading-ui-upgrade_SPEC_12-12-26.md` (rev 2.3); T = `../pair-trading-timetable-v2_10-12-26/pair-trading-timetable-v2_SPEC_10-12-26.md` (rev 2.1 frozen).
Base: `main` at 60bdd4b (Bundle C #313 and data tracks #315 merged; 76 curated unlock entries; 7 Snapshot spaces). Order: U 12 rows 11, 12, 12′, 13.

## Part 1: Timetable Slice 6, quant research (TT-48, TT-52 to TT-62, TT-74 to TT-77)
Read: T 4.4, 4.6, 5.0 to 5.6 (incl. 5.3.1), 7.2 (`/timeline/events` footprint, `/timeline/ledger` footprint sort, `/timeline/study`, `/timeline/export`), 7.4 codes, 10.6 budgets, 14, 17 Slice 6 rows, 19 (Q10 to Q12).
Facts on main: no `timeline_footprint.py`, `timeline_study.py`, `timeline_export.py` yet; `api/data/cache.py` has no `parquet_bytes`; `pyarrow>=17` pinned; Phase 06 `unlock_measures.compute(tokens, SupplyInput, PriceInput)`.
Steps (golden tests first, each with hand-built fixtures and exact expected numbers):
1. `timeline_footprint.py` (5.3, 5.3.1): every `Measured` field with value, state, reason, bars used/expected; t0 rules of 4.4 and `align_by`; `unlock_days_of_adv` through Phase 06 `compute()` with point-in-time `load_price(now=t0, price_date=D)` (confirm `now` only drives freshness in `bar_store.read_usd_bars`, T 5.3.1). Tests: `test_timeline_footprint.py` (TT-52, TT-53, TT-54, TT-74, TT-77).
2. Footprint in `/timeline/events` (when legs given) and server-side ledger sort by footprint columns with `align_by`, `orient`, nulls last with code, no rank numbers (TT-48).
3. `timeline_study.py` + `GET /timeline/study` (5.4): presets 97/505/265 points, orientation, cohort exclusions by code, `overlapping_windows`, `numpy.quantile(method="linear")`, null below n 5, path thinning 50/200, never past the newest closed bar, payload ≤ 1 MB (TT-55 to TT-58, TT-75, TT-76).
4. `test_timeline_spans.py` + spans in `/timeline` (5.5; TT-59; H 6-168 h; ≥ 2 distinct families).
5. `timeline_export.py` + `GET /timeline/export` (5.6): bars, context, events, footprints, manifest; determinism rules; `cache.parquet_bytes`; `asof` look-ahead safety; 50 MB limit with `export_too_large`. Code version (D-D-3). Tests `test_timeline_export.py` (TT-60, TT-61).
6. Web: event-aligned view `tl_mode=study` (`TimelineStudyView.tsx`), ledger footprint columns and sort, spans bracket, export menu (`TimelineExportMenu.tsx`), key `s` in the keymap. TT-62 copy check (no "expected", "likely", "will", "signal", "edge", "abnormal").
Part 1 check: touched pytest/vitest, `tsc`, timetable E2E.

## Part 2: PT-UI-5, discovery layer (UI-35 to UI-40, UI-52, UI-53)
Read: U 8.1 to 8.8, 9.2, 12 row 12, 13 PT-UI-5 rows, 17.
7. Research journal (8.4): `{v: 1}` localStorage schema with `migrate`, never overwrite a newer `v`, 2 MB cap and `QuotaExceededError` handling, import/export with named refusal reasons; pre-register toggle (off by default) and look counting by definition hash (UI-35 to UI-37, UI-52).
8. Small multiples (8.3): one `/timeline/study` call per pair, each panel with n, excluded, overlap (UI-38).
9. Permalinks (8.5): copy pins `tl_asof`; "Check again" reports "same data" / "data changed since" from served fingerprints (UI-39).
10. Section export (8.6): `routers/pair_trading/export.py` registered in `routers/pair_trading/__init__.py`, listed in `UTILITY_ROUTERS`, models pass no-verdict, deterministic bytes and `content_sha256`, `view` and lakehouse mapping; `/timeline/export` bytes unchanged (TT-60 rerun) (UI-40, UI-53).
11. Quant hand-off (8.8) as the spec states (links/export only; no quant platform code).

## Part 3: PT-Supply-PIT (UI-41)
Read: T 5.3.1; U 12 row 12′, 13 UI-41.
12. Supply tab and coin drawer: historical unlock valuations use the same point-in-time path as step 1 (price date = last UTC day completed at the event's t0); future events keep the close-date label; the "valued at the close of <date> UTC, not as of the event" label is removed where the value is now point-in-time. Golden + property test: no bar after t0 is read (UI-41). Phase 06 `compute()` stays unchanged.

## Part 4: Timetable Slice 7 + PT-UI-6, small screens and final gates (TT-63 to TT-66, UI-42 to UI-44, UI-68)
Read: T 11, 13, 17 Slice 7 rows; U 10, 11, 13 PT-UI-6 rows, Appendix B.
13. Add the dev dependency `@axe-core/playwright` (frozen Q5, dev only, the ONE allowed package change: `pnpm add -D @axe-core/playwright` at an exact version, lockfile committed). One shared axe helper and tag set (U 12 row "axe and E2E gates").
14. 375 px: no horizontal page scroll on any Pair Trading view (this also closes the Bundle B follow-up: site rail, as-of form, status table on these pages); targets ≥ 24 px, 44 px touch (TT-63, UI-42). Reduced motion makes commits and the inspector instant (TT-65).
15. axe: no serious or critical issue on every view and state, both themes, 1440 and 375 px (TT-64, UI-43). Copy check over every new or changed view (UI-44). Appendix B interactions each have an E2E in their new home; no list rendered twice on the Pair page (UI-68).
16. Screenshots, perf record (10.6 budgets measured and written in the report), mutation run on the Slice 6 golden modules (report the score; fix surviving mutants in numerical code).
17. TT-66: every existing gate green (full pytest, vitest, tsc, island build, full E2E).

## Decisions (D-D-1 to D-D-6, owner to accept)
- D-D-1 One final bundle for everything left (Parts 1-4), one PR. The builder pushes after each part so CI runs, and writes the report once at the end.
- D-D-2 Quant figures are golden-tested on hand-built fixtures with exact numbers before any UI; no inference statistics (no t, p, CAR, confidence bands; T 5.4 "Not included").
- D-D-3 Export code version: `git rev-parse HEAD` read once at API start, fallback "unknown" stated in the manifest; no change to `sync-main.ps1`.
- D-D-4 PT-Supply-PIT reuses step 1's point-in-time path; Phase 06 `compute()` unchanged; the Supply tab label goes away only where the value is point-in-time.
- D-D-5 `@axe-core/playwright` is the only new package (dev). No runtime dependency.
- D-D-6 Follow-ups folded in: Bundle B 375 px page width (step 14) and key `s` (step 6). Not folded: both-legs double ring on leg rows (T 3.5) stays a follow-up unless step 6 already touches that placement; `rolling_spread` vectorising only if the perf record (step 16) shows a budget miss.

## Gates (pre-decided)
- New routes `/timeline/study`, `/timeline/export`, `/export` (section): lines in `PHASE_01_PATHS`, models in the no-verdict gate, `UTILITY_ROUTERS` for export.
- AC-20: footprints and study stats are SUMMARY rows over the pair's own series with a reason line; exports are not walked (utility). No CONFORM row.
- Seed: footprint, study and export fixtures with `bar_clock(facts)`; at least 7 events on one seeded pair so presets have n ≥ 5.

## Untouched
`api/main.py`, `api/pyproject.toml`, `api/uv.lock`, `.github/**`, specs, `CLAUDE.md`, `AGENTS.md`, `process/context/**`, `deploy/**`, `scripts/**`, collectors and stores under `api/data/**` (except `cache.py :: parquet_bytes`), `unlock_measures.compute`, curated data files. `web/package.json` and the lockfile only for step 13.

## Checks at the end
Owner 18-12-26: "make sure no more faults". So before the report: (1) run the full vitest suite three times in a row; any test that fails once is fixed, never re-run away; (2) no new test counts requests or renders after a 0 ms wait when the code under test has a timer or debounce: it waits past the named constant (as `settleLedger` does for `LEDGER_PAUSE_MS`); (3) the PR is reported ready only when all three CI checks are green on its head SHA.
Full api pytest (both halves), full vitest, `tsc --noEmit`, island build, full E2E once (`--trace off`), axe run, mutation run. E2E baseline: pair:140, pair:221, section:121, supply:44, supply:82; flaky onchain:291/462, headlines:68/82 (seed clock after 12:45 UTC), timetable-context:33, system-status:6, screen:114 (passes alone). Compare with main before blaming the bundle.

## Phase loop
| Phase | Result | When |
|---|---|---|
| PLAN | written by planner | 18-12-26 |
| Owner accept D-D-1..6 | accepted all six (card) | 18-12-26 07:42 UTC |
| EXECUTE | Parts 1-4 built; mutation, perf and step 17 gates run, 5 gate faults fixed; report `bundle-D_REPORT_18-12-26.md` | 19-12-26 |
| Review | independent review 19-12-26: 1 blocker (UI-39 default range), 1 should-fix (pairs export page 1), perf budgets folded in; fixed per the Addendum | 19-12-26 |

## Addendum (19-12-26): review fixes (`pr317-review-fix_19-12-26`)

1. Blocker, UI-39: a permalink or journal entry on the default date range left `tl_from`/`tl_to` out, and the server's default range moves with the clock. `permalink()` and the journal's view URL now pin the window on screen; an explicit range is kept. The server's default-range rule is unchanged.
2. Should-fix: the section export with `view=pairs` exported page 1 only; it now joins every page of the same cached scan, sorted by (long, short).
3. Perf, T 10.6: the warm context tile and the cold and warm footprint budgets are met with output byte-identical to before and no time-based staleness (every cache key is made of live file stats).
   Owner exception to the Untouched list (19-12-26, "no going lower in quality"): this item may edit `api/data/pair_trading/sources.py`, `bar_store.py`, `usd_conversion.py` and `identity.py`, for speed only, with no change in output. No new packages.
