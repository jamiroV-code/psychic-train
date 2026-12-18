# Bundle D REPORT (18-12-26): Parts 1 to 3 built; Part 4 in progress (paused)

Branch `claude/bundle-d`, PLAN `bundle-D_PLAN_18-12-26.md`, draft PR (see the PR link on the branch).

## Outcome

Parts 1 (Timetable Slice 6), 2 (PT-UI-5) and 3 (PT-Supply-PIT) are built with their named tests and pushed, one commit per step. Part 4 (Slice 7 + PT-UI-6: `@axe-core/playwright`, 375 px, axe on every view, Appendix B E2E, screenshots, perf record, mutation run, every gate green) is not started. **Resume at step 13** on this branch. The no-flake gate (three full vitest runs, all CI checks green on the head SHA) belongs to the end of Part 4 and has not run.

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

## Checks (UTC 18-12-26)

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

Not run yet (Part 4 step 17): full api pytest, full vitest x3, island build, full E2E, axe, mutation, perf record.

## Deviations

- D-1 Steps done 10 before 8 and 9 (the section export's `hash_only` serves step 9).
- D-2 `/export?hash_only=true` answers the hash as JSON: the API's CORS (`api/main.py`, Untouched) exposes no custom header, so `X-Content-SHA256` is sent but not readable cross-origin.
- D-3 Study paths are rounded to 1e-6 log units (0.0001 %) to hold the 1 MB payload at 200 paths in `14d_30d`; statistics are unrounded.
- D-4 The study seed uses QNT/XLM news (drawn for pinned legs only, TT-41) so other views' rows and counts do not change; its E2E aligns on known time (headlines are first seen after they are published).
- D-5 `no_verdict.UTILITY_PATHS` (the two zip routes) and the copy helper `forbiddenIn` now skip `data-user-text` (UI-44).

## Gate choices

`/timeline/study` in `PHASE_01_PATHS` and `SECTION_MODELS`; `/timeline/export` and `/export` in `PHASE_01_PATHS` and `UTILITY_PATHS`; `export.py` in `UTILITY_ROUTERS`; `ExportManifest` walked by the schema gate and `COMOVE_WORDS`.

## Follow-ups

- Part 4 steps 13 to 17 (resume at 13). Then the no-flake gate.
- `pair-trading-timeline.spec.ts:68`: compare with `main` before blaming the bundle (one seed-clock headline id outside the agenda).
- Not folded (D-D-6): both-legs double ring on leg rows; `rolling_spread` vectorising (only on a perf miss).

## Part 4 progress (paused 18-12-26 for the owner; resume here)

Done and committed (this commit):
- Step 13: `@axe-core/playwright` 4.14.1 (dev, exact; lockfile); shared helper `web/e2e/axe.ts` (U-A12 tags).
- Steps 14-15: `web/e2e/pair-trading-a11y.spec.ts` (every view and state x paper/dusk x 1440/375: axe serious/critical,
  no horizontal scroll at 375, gate words incl. study list; touch 44 px; reduced motion TT-65; Pair page lists once
  UI-68) and `web/e2e/pair-trading-interactions.spec.ts` (Appendix B rows whose E2E was missing: I-1, I-5, I-6/I-9,
  I-7). Fixes: summaries and stand-alone links >= 24 px, links in running text underlined (SC 1.4.1), coarse-pointer
  44 px rule, "As known on" form wraps under 768 px, context table in a keyboard-reachable scroller, inspector member
  buttons named by their visible text (SC 2.5.3).
- Step 16 (part): mutation run on the Slice 6 golden modules started; footprint module complete: 297 mutants, 142
  killed (48 %) before guards. Guard tests added to `test_timeline_footprint.py` (exact records, window edges, 80 %
  thresholds, endpoints, correlated pre window, sub-dollar prices, days-of-ADV codes, flags, limits, compute history)
  and `test_timeline_study.py` (touching windows, path rounding). Both files green (43 and 25 passed).

Last a11y run (`bd_a11y5`): 67 of 75 passed; the 8 failures were pages stuck "Loading" while the mutation run and the
E2E shared the PC (API starved), plus one Next dev "Server Error" dialog. Rerun on a quiet machine first.

Resume order:
1. Rerun `node test-e2e.mjs e2e/pair-trading-a11y.spec.ts e2e/pair-trading-interactions.spec.ts --trace off` with
   nothing else running; fix any real finding.
2. Rerun the mutation run for footprint, study and export with the new guards (throwaway runner, separate worktree);
   kill remaining non-equivalent survivors; record the score and the equivalent ones (dataclass flags, cache size,
   unreachable `else 0` branches, constant shifts in price returns before a correlation).
3. Perf record (10.6) on the data copy `C:\Users\jamir\Documents\step0-copy\cache`, API :8150, collectors off.
4. Step 17 gates: full api pytest (two halves), full vitest x3, tsc, island build, full E2E once; then the report,
   CI on the head SHA, review.
