---
name: slice-2-context-report
description: "Worker report for TTv2-2, Timetable v2 Slice 2: L1 anchor-pinned context series and the L1b co-movement strip on the Timeline, the /timeline/context tile endpoint on timeline_context.py, interval tiers, bar-close stamping, per-tier inside_bar, 'as known on', the twin table and the overview sparkline"
date: 14-12-26
metadata:
  domain: pair-trading
  task: TTv2-2
  branch: claude/timetable-v2-slice-2
---

# TTv2-2 report: Timetable v2 Slice 2, L1 and L1b context

## 1. Task ID

TTv2-2, Timetable v2 Slice 2 (PLAN `slice-2-context_PLAN_14-12-26.md`, envelope `slice-2-context_REF_14-12-26.md`).

## 2. Outcome

**Done, at review; one local gate cut short.** Steps 0 to 13 are built, committed and pushed in draft PR [#298](https://github.com/jamiroV-code/psychic-train/pull/298). Step 0 stopped once at R2; the owner chose "other-legs" (D-1). CI is green on the code head `074ef013` (the whole api suite and the web job). Locally, the full E2E run and a complete pair-trading pytest run after the last code edit were not possible: free memory stayed between 0.5 and 1.5 GB while another agent's pytest runs held the PC, and the envelope says stop below 1.5 GB (heading 7). Left for the owner: the review, a full `pnpm test:e2e` on a machine with headroom, the preview on the data copy, marking the PR ready, and at merge the quant sync row of the governance draft.

## 3. Summary

- `api/analytics/pair_trading/timeline_context.py`: the pure numerics (`rolling_spread` ported from `zcheck.py`, `rolling_corr`, `rolling_vol_ratio`, `rolling_relative`, `rolling_average_distance`, `share_series`, `index_series`, `change_series`; arrays in, arrays and closed codes out, no I/O) and the tile builder (anchor once on the 1h grid, bar-close stamping, the D2-2 anchor seam, `asof` truncation, closed-code gaps, a bounded thread-safe tile cache keyed with `z_fit` and the bar-store fingerprints).
- `GET /api/pair-trading/timeline/context` (ISO week, month or quarter tiles per tier; 422 with plain text on a reserved key, a tile of another tier, a future anchor, a custom anchor after `asof` or a spread window other than 20, 60 or 90 days); compute off the event loop; `Server-Timing` with the fixed names `slice` and `ser`.
- The eight D2-12 codes are in `PAIR_TRADING_CLOSED_CODES`, each with its frozen phrase. Per-tier `inside_1h`, `inside_4h`, `inside_1d` stub bits (D2-4).
- Web: `tiers.ts` (14 d / 120 d with 1.25 / 0.8 hysteresis), `context-tiles.ts` (calendar tiles, merge, `lastAt`), the L1 band and the L1b strip drawn in the Timetable's SVG world group (zero lane renders during a gesture or pointer move with both mounted), readout slots for L1 and L1b at the last bar closed at or before the cursor, the inside-bar outline with its phrase on hover, focus or selection, the context controls (`tl_ctx`, `tl_anchor`, `tl_l1b`, `tl_z_l`, `tl_hedge`, `tl_z_fit`, `tl_asof`), "Anchor L1 here (t0 = 100)" in the inspector, the "as known on" banner with `asof` on every Timeline request, the twin table and the overview sparkline with hatched gaps. The conditions lane is gone (D2-10).
- Owner data copy (step 13): warm tile `Server-Timing` `tot` p50 7.1 ms, p95 8.6 ms; a cold 4h tile after the first 47 to 55 ms; the largest 1h spread tile (`z_l` 90, OLS hedge, with `hedge-ratio` and `corr`) 208 to 218 ms cold.

## 4. Files changed

New (api):
- `api/analytics/pair_trading/timeline_context.py`
- Tests: `api/tests/pair_trading/{test_timeline_context.py, test_timeline_context_tiles.py, test_timeline_context_router.py}`

Changed (api):
- `api/models/pair_trading/timeline.py` (context models, `CONTEXT_KEYS`, `L1_KEYS`, `L1B_KEYS`, reserved keys, `STUB_FLAGS` inside bits), `api/routers/pair_trading/timeline.py` (`/timeline/context`), `api/analytics/pair_trading/timeline_wire.py` (per-tier inside bits), `api/data/supervisor_adapters.py` (codes)
- Tests: `test_timeline_wire.py`, `test_universe_router.py` (path), `no_verdict.py` (models, seeded requests, co-movement paths), `test_section_source_failure.py` (D-9)

New (web):
- `components/pair-trading/timeline/{tiers.ts, context-tiles.ts, TimelineContextLayer.tsx, TimelineCoMovementStrip.tsx, TimelineContextControls.tsx, TimelineContextTable.tsx}`, `lib/types/pair-trading/timeline-context.ts`
- Tests: `timeline/__tests__/{tiers.test.ts, TimelineContextLayer.test.tsx, context-fixtures.ts}`; E2E `e2e/pair-trading-timetable-context.spec.ts`

Changed (web):
- `Timetable.tsx`, `TimelineSection.tsx`, `TimelineSwimlanesSvg.tsx`, `TimelineBrushMinimap.tsx`, `TimelineInspectorDrawer.tsx`, `useTileLoader.ts`, `lib/api/pair-trading/timeline.ts`, `lib/types/pair-trading/timeline.ts`, `app/pair-trading/pair-trading.css`, `playwright.config.ts`
- Tests: `TimelineSection.test.tsx`, `ListMissing.test.tsx`, `lib/__tests__/{pair-trading-timeline-api.test.ts, freshness-coverage-guard.test.ts}`, `e2e/pair-trading-timeline.spec.ts`

Unchanged (T2-9): `LegEvidencePanel.tsx`, `layout.tsx`, `selection.ts`, `view-params.ts`, `links.ts`, `globals.css`, `conditions.py`, `pair.py`, `anchors.py`, `stats.py`, `co_movement.py`, `timeline.py`, `timeline_index.py`, `timeline_select.py`, `timeline_supply.py`, `package.json`, `pnpm-lock.yaml`, `pyproject.toml`, `uv.lock`, `CLAUDE.md`, `AGENTS.md`, `.github/`, `process/context/`.

## 5. Commits

Branch `claude/timetable-v2-slice-2`:

| SHA | Step |
|---|---|
| `2b8d63bf` | 1 to 5 server: numerics, models and codes, tile builder and cache, endpoint, per-tier inside bits (D-2) |
| `f3b68520` | 3 tile builder: one whole-history bar read per series and tier, shared by every tile |
| `28e4984b` | 6 to 12 client and E2E (D-2) |
| `ff8e0653` | 4 endpoint: `z_l` from the query string; universe from the snapshot, not a file read on the loop |
| `c8b4d1ac` | LF line endings in `timeline_context.py` |
| `074ef013` | 3 and 4: lines name their sources; sources rows, `generated_at` and health `as_of` per request (D-9) |
| (this commit) | report and PLAN rows |

## 6. Tests run

Machine for every local run: the owner PC (Windows 10, 8 GB), worktree `my_site-ttv2-2`.

| Check | Result | UTC | SHA |
|---|---|---|---|
| R1 `zcheck.py` | FAILURES 0; largest 1h tile 26 ms; stress error 3.4e-11 against decimal-50 | 2026-12-14T11:27:51Z | `09ec34c7` |
| R3 golden (LINK/SUI, AVAX/FIL, TRX/SUI) | relative error 0.0; anchor point 100.0 | 14-12-26 | `09ec34c7` |
| R4 BTC equality | 1d both `not-enough-history` (91 bars); 1h exact (-17.05430975880863); share 1h 66.67 % (8 of 12, 10 left out) | 14-12-26 | `09ec34c7` |
| `pytest` context files + `test_section_source_failure.py` (after the last api edit) | 187 passed | 2026-12-14T15:00Z | `074ef013` (uncommitted then, same code) |
| `pytest api/tests/pair_trading api/tests/tooling_guards` (exit gate) | stopped at 48 % with no failure (about 1,070 tests, including the whole of `test_section_source_failure.py`): free memory fell to 0.46 GB | 2026-12-14T14:57Z to 15:28Z | `074ef013` |
| CI `api — pytest` (`pytest api/`, the whole suite) | pass, 23 m 46 s | 2026-12-14 | `074ef013` |
| CI `web — vitest, tsc, island build` | pass | 2026-12-14 | `074ef013` |
| `pnpm exec tsc --noEmit` (local) | no error | 2026-12-14T13:10Z | `28e4984b` |
| `pnpm test` (local, whole web suite) | 128 files, 1,244 tests passed; then the new `TimelineContextLayer`, `tiers` and client tests passed alone (7, 6, 7) | 2026-12-14T13:05Z to 13:15Z | `28e4984b` |
| E2E `pair-trading-timetable-context.spec.ts` + `pair-trading-timeline.spec.ts` | 11 passed | 2026-12-14T13:45Z | `28e4984b` |
| Step 13, owner data copy, API on 8150 (`SCREENER_REFRESH_WORKER=0`, `PAIR_TRADING_COLLECTOR=0`), LINK/AVAX | warm tile `tot` p50 7.13 ms, p95 8.6 ms (20 requests); first cold tile 1,168 ms, next 4h tiles 47 to 55 ms; largest 1h spread tile (`z_l` 90, OLS, with `hedge-ratio`, `corr`) 208 and 218 ms; `share-above-average` + `btc-vs-average` cold 3,188 ms first, 517 ms next | 2026-12-14T13:23Z | `ff8e0653` code |
| Frozen files `git diff --exit-code <merge-base> HEAD -- <T2-9 list>` | empty | 2026-12-14T16:29:55Z | `074ef013` |
| `git diff --check <merge-base> HEAD` | clean | 2026-12-14T16:29:55Z | `074ef013` |
| Merge with `origin/main` (`1c6bb9fd`) | `git merge-tree` clean | 2026-12-14T14:00Z | `ff8e0653` |

## 7. Tests NOT run (and why)

- `uv run --project api python -m pytest api -q -p no:cacheprovider` (the whole api suite) locally: `api/tests/pair_trading` plus `tooling_guards` alone take about an hour on this PC (R6: the first local run timed out at 3,000 s), and the envelope caps full-suite runs at two. CI ran `pytest api/` on `074ef013` and passed; that is the evidence for this row.
- The second half of the local `api/tests/pair_trading` + `tooling_guards` gate after the last code edit: stopped at 48 % when free memory fell to 0.46 GB (another agent's pytest runs on the same PC). CI's whole-suite pass on the same SHA covers these files.
- `pnpm test:e2e` (the full run) after the last code edit: free memory stayed under 1.5 GB for over an hour. The two specs this slice touches passed at `28e4984b`; the later commits change the endpoint (`z_l` parsing, the snapshot universe, `sources` on each line, per-request `sources` rows and `generated_at`) and add the `sources` field to the web type; no client behaviour changed. The owner or the next session should run the full E2E once with headroom before ready.
- `pnpm build:islands` locally: CI's island build passed on `074ef013`; no island file changed.
- Step 13's render check of L1 and L1b on port 3150 against the data copy: free memory was 1.6 to 2.6 GB with another agent's full pytest on the same PC, and a Next server plus a browser is the load the envelope warns about. L1 and L1b rendering is proven by the E2E on the seeded fixture.

## 8. Deviations

- **D-1 (R2, owner choice "other-legs").** The timeline seed has 121 days of FIL 1h bars, 32 FIL 1d bars, no POL bars (designed `not-collected-yet`) and 91 BTC 1d bars. The seed is unchanged; the context E2E uses the screen-seeded USD pair LINK/SUI through the URL legs. Early tiles and BTC 1d show their closed codes.
- **D-2.** Steps 1 to 5 are one commit and steps 6 to 12 one commit (the PLAN asks one per step). Every step's tests were written first and run before the commit.
- **D-3.** `corr` and `vol-ratio` use the 20-day window only; the PLAN has no URL key or parameter for a 60-day option, so none is exposed.
- **D-4 (R6).** The local baseline run of `api/tests/pair_trading` plus `tooling_guards` timed out at 3,000 s at about 74 % with one failure near 70 %, not identified. The baseline is CI on `19546b1` (green) and the PT-UI-1 E2E baseline (178 passed, 5 failed; known: `pair-trading-pair.spec.ts:218`, `system-status.spec.ts:6`).
- **D-5 (R1).** `zcheck.py` FAILURES 0; the largest 1h tile computes in 26 ms in the prototype, against the 12 ms the PLAN expected.
- **D-6.** Bar reads (`f3b68520`): each tile used to scan the legs' parquet files for its own range (about 200 ms a tile on the E2E fixture; under a 90-day window's tile burst the API stopped answering within 10 s and two E2E tests failed). Now one whole-history read per series, tier and newest close, in a bounded cache (`BARS`, 64 entries, 300 s) keyed like the tiles by the bar-store fingerprints, serves every tile; the anchor bar comes from the same 1h read.
- **D-7.** `z_l` (`ff8e0653`): a `Literal[20, 60, 90]` query parameter never matched the query string, so the client's `z_l=20` or `90` was a 422. It is an `int` checked against `Z_WINDOW_DAYS`, with router tests for all three and for a refusal.
- **D-8.** The endpoint takes the universe from the in-memory timeline snapshot (as `/timeline` does) instead of `universe.load` on the event loop: on the data copy that read took about 260 ms per request and held the loop.
- **D-9.** `test_section_source_failure.py` (AC-20) now covers `/timeline/context` through the seeded requests. Each `ContextLine` carries `sources` (the source ids of every series read, market and conversion), so a failed source traces to the lines that read it; the tile's `chart_health` is read as a panel summary, as for `/evidence`. A cached tile gets fresh `sources` rows, `generated_at` and health `as_of` on every request.
- **D-10.** Narrow gaps keep their phrase for assistive tech (visually hidden) where the run is too narrow to print it, as the event lanes do.
- **D-11.** The tier is shown next to the window ("context at 4h bars", testid `pt-tl-tier`), not inside the window text, so the window text keeps its Slice 1b form.

## 9. Blockers

None.

## 10. Follow-up

- The largest 1h spread tile computes in about 110 ms on the E2E fixture and 210 ms on the data copy, against the 50 ms of T2-5 (recorded, not a CI gate). Most of it is the NaN-aware window moments over 1,440 to 2,160-bar windows and the per-bar leg codes; the warm tile is well inside 30 ms.
- `share-above-average` reads every coin of the list on a cold tile (3.2 s for the first, 0.5 s after on the data copy). It is opt-in on L1b; a whole-history 1d read shared with `/conditions` would remove it.
- A 60-day `corr` and `vol-ratio` window (D-3) needs a URL key and a cache-key field.
- At merge: the quant sync row of the governance draft (PLAN "Quant sync").

## 11. Context cost

Read: the envelope, the PLAN, the frozen spec sections for Slice 2 (3.3, 3.4, 4.1, 4.2, 4.5, 5.1, 5.2, 7.1, 7.2, 7.4, 8, 10.2, 10.6, 13, 16), `zcheck.py`, the Phase 08 `conditions.py` point functions, `co_movement.py` (`coverage_ok`), `anchors.py`, `bar_store.py`, `usd_conversion.py`, `sources.py`, the timeline router, models and wire, the Timeline web code and tests, `view-params.ts`, the E2E config and fixtures, `test_seed_section.py`, `test_section_source_failure.py` and `no_verdict.py`. Root context docs opened: none.

## 12. Review follow-up (planner thread, 14-12-26, owner: "you decide")

- **D-3 closed.** `corr` and `vol-ratio` take `c_l` = 20 (default) or 60 days (frozen 3.4 "20 d default; 60 d option", PLAN D2-8): `TileQuery.c_l`, the cache key, a 422 on any other value, the window label and `extra.window_days`; on the web `tl_c_l` (left out at 20), `ContextQuery.c_l`, the "Correlation and volatility-ratio window" select. Tests: tile equals the whole-series computation at 20 and 60, own cache entry, refusal, router accept/422, vitest URL round trip with no stubs request, E2E `the 60-day correlation window asks its own tiles`.
- **T2-5 timing.** The window sums use zero-filled windows with a mask instead of the `np.nan*` calls (no per-call copies); `corr` and `vol-ratio` share one moments pass; leg codes, phrases and ISO times are vectorised or memoised. Output is unchanged: the 45-tile JSON snapshot (3 tiers, 5 settings each, every channel) is byte-identical before and after, 1,800 random `rolling_spread`/`rolling_corr`/`rolling_vol_ratio` cases are bit-identical, and `test_masked_window_sums_equal_the_nan_functions_bit_for_bit` keeps the reference. Tile compute with bars already read, unit fixture, cloud CPU: largest 1h spread tile (90 d, OLS, prior) 36 to 44 ms before, 26 ms after; every L1 and L1b channel at defaults 45 ms before, 38 ms after. Not re-measured on the data copy (owner machine).
- Re-run in the cloud on this change: context API tests 206 passed, tooling guards 202 passed, tsc clean, vitest 1,246 passed, E2E timeline, timetable-context (6), gestures all passed. Full E2E on f220590: 173 passed, 6 failed, all 6 fail identically on main 1c6bb9f (headlines:68, pair:140, pair:218, section:119, supply:44, supply:82).
- Still open: Step 13 render on the data copy (owner preview); `share-above-average` cold read (above); the quant sync row at merge.
