---
name: slice-1b-client-report
description: "Worker report for TTv2-1b, Timetable v2 Slice 1b: the Timeline page on the v2 read model with PAVA placement, culling, the two-phase gesture pipeline, the shared crosshair and readout strip, tiled detail loading; v1 off the /timeline route"
date: 13-12-26
metadata:
  domain: pair-trading
  task: TTv2-1b
  branch: claude/timetable-v2-slice-1b
---

# TTv2-1b report: Timetable v2 Slice 1b, placement, gestures and the v2 client

## 1. Task ID

TTv2-1b, Timetable v2 Slice 1b (PLAN `slice-1b-client_PLAN_13-12-26.md`, envelope `slice-1b-client_REF_13-12-26.md`).

## 2. Outcome

**Done, at review.** Steps 0 to 12 are built, committed and pushed in draft PR #292. After the last code edit (`e06752e`), every exit-gate check is green or within the R7 baseline. Step 0 stopped once, and the owner resolved it with B-1, B-2 and the `getJson` signal. Left for the owner: mark the PR ready after the preview on the data copy.

## 3. Summary

- Step 0 stopped the build at R1/R2 (ledger order) and R3 (conditions interval). The owner chose B-1 (seed agenda in the v2 stub order) and B-2 (`fetchConditions("1d")`), plus an optional `AbortSignal` on `getJson`. Steps 1 to 12 then ran.
- The page reads `/timeline` stubs once per legs, narrative filter or data version. It reads `/conditions?tf=1d` once per mount and data version, ledger pages from `/timeline/ledger`, and details from `/timeline/events`: per tile, into a 2,000-entry LRU, and on demand. No request on a pan, zoom, hover or lane toggle (T1b-9, DF-6).
- `placement.ts` ports the PAVA prototype: 0 failures on 10,000 seeded rows; 20,000 events in a mean of 2.7 ms, p99 5.1 ms. It runs over the query range on a zoom or new data only (TT-9).
- `culling.ts` and the dev assertion keep a 20,000-event fixture at or under 2,000 mark nodes from 1 to 731 days (TT-13).
- `useGesturePipeline.ts`: zero lane renders during wheel, drag and pinch and one commit on settle (TT-10); URL writes at most once per 250 ms (TT-11); reduced motion commits at once (T1b-12).
- `shared/useCrosshair.ts` and `shared/ReadoutStrip.tsx` (CR-UI-1): zero renders per pointer move, binary search within the bound (TT-12). In Chromium the units are registered and every mark is a matrix during a preview (TT-68).
- v1 has left `/timeline` (`response_model=TimelineResponseV2`; `v` ignored). `/evidence` is byte-identical to its route before the slice (T1b-2). `LegEvidencePanel.tsx`, `package.json`, the lockfiles, `pyproject.toml` and `uv.lock` are unchanged (T1b-4, T1b-10).
- Owner data copy: default payload 14.9 KB (35 stubs); `Server-Timing` `tot` p95 4.7 ms; a 2 s pan at 120 frames, p95 16.7 ms.

## 4. Files changed

New (web):
- Timeline modules: `components/pair-trading/timeline/{placement.ts, culling.ts, useGesturePipeline.ts, useTileLoader.ts, detail-cache.ts, stubs.ts, Timetable.tsx}`
- Shared: `components/pair-trading/shared/{useCrosshair.ts, ReadoutStrip.tsx}`
- Tests: `timeline/__tests__/{placement.test.ts, placement.bench.ts, culling.test.ts, useGesturePipeline.test.tsx, useTileLoader.test.ts, stubs.test.ts, Timetable.test.tsx, TimelineSwimlanesSvg.test.tsx, fixtures-v2.ts, prng.ts, pointer-events.ts}`, `shared/__tests__/{useCrosshair.test.tsx, ReadoutStrip.test.tsx}`, `lib/__tests__/pair-trading-timeline-api.test.ts`
- E2E: `e2e/pair-trading-timetable-gestures.spec.ts`

Changed (web):
- Timeline components: `TimelineSection.tsx`, `TimelineSwimlanesSvg.tsx` (adapter), `TimelineEventLedger.tsx`, `TimelineInspectorDrawer.tsx`, `TimelineBrushMinimap.tsx`, `layout.ts` (anchor clustering removed), `types.ts`
- Client: `lib/types/pair-trading/timeline.ts`, `lib/api/pair-trading/timeline.ts`, `lib/api/pair-trading/client.ts` (D-3)
- Styles: `app/pair-trading/pair-trading.css`
- Config: `playwright.config.ts` (`testMatch`)
- Tests: `timeline/__tests__/{TimelineSection.test.tsx, layout.test.ts}`, `__tests__/{ListMissing.test.tsx, list-missing.json}` (D-4), `lib/pair-trading/__tests__/pair-trading-css.test.ts` (D-5)

Changed (api):
- Router: `routers/pair_trading/timeline.py`
- Seed: `scripts/pair_trading_seed/timeline.py` (B-1)
- Tests: `tests/pair_trading/{test_timeline_router.py, no_verdict.py, test_no_verdict_contract.py, test_section_payload_no_verdict.py, test_source_unavailable_values.py, test_timeline_seed.py}`

Process files: this report and the PLAN's phase-loop and evidence rows.

## 5. Commits

Branch `claude/timetable-v2-slice-1b`:

| SHA | Step |
|---|---|
| `85eb2ca` | Step 0 report (stopped) |
| `c45f2a9` | 1 types and client (incl. `getJson` signal) |
| `c342a6d` | B-1 seed agenda in the v2 order |
| `f3d07fe` | 2 stubs and names |
| `59e58fd` | 3 placement |
| `d7ef4c9` | 4 culling |
| `661b0f8` | 5 gesture pipeline |
| `e3006aa` | 6 Timetable, crosshair, readout, CSS |
| `74216ba` | 7 tile loader, detail cache |
| `8c6e114` | 8 page on v2 |
| `3b47c69` | 9 adapter |
| `2044d5b` | 10 v1 off the route |
| `87968c5` | 11 TT-68 |
| `4b6dd36` | exit gate: listener options without the label guard's word (D-12) |
| `e06752e` | exit gate: the unlock-size exemption moves to `/timeline/events` (D-13) |
| (this commit) | 12 report and PLAN rows |

Draft PR: [#292](https://github.com/jamiroV-code/psychic-train/pull/292).

## 6. Tests run

Step 0 (13-12-26, about 15:40 to 15:55 UTC, at `3c429f0`): a throwaway pytest module (deleted) seeded the whole E2E stack and called the real app.

| ID | Result |
|---|---|
| R1 | **fail** before B-1. Same 21 ids, different order: the v2 order is by effective time (a delisting at its scheduled date) with ties by id; v1's `agenda` was by publication time with ties by row. After B-1 the manifest holds the v2 order, so R1 holds by construction |
| R2 | ledger pages concatenate to the stub order (1 page, 21 ids); failed only against v1's `agenda` |
| R3 | **fail** with no `tf` (the server's default is `1h`). `/conditions?tf=1d` equals v1's embedded `conditions_context` with no differing key, hence B-2 |
| R4 | pass: the three FIL notices span 1.2 to 2.6 px at plot widths of 600 to 1,280 px over today ± 20 days; seed unchanged |
| R5 | pass: HeadlessChrome 153 registers `<length>`/`<number>` (`matrix(1, 0, 0, 1, 205, 0)`; a unitless `--x` falls back to `0px`) |
| R6 | recorded: api router, `no_verdict.py`, `test_no_verdict_contract.py`, `test_section_payload_no_verdict.py`, `test_timeline_router.py`, `test_coin_list_states.py`, `test_source_unavailable_values.py`, `test_universe_router.py` (path only); web `TimelineSection`, the timeline client and types and their tests, and `ListMissing.test.tsx` (not in the PLAN's list) |
| R7 | baseline at `3c429f0`: vitest 106 files, **1,047 passed**. `pytest api/tests/pair_trading`: **1,929 passed**, 1 skipped (15:40 to 16:50). `SCREENER_REFRESH_WORKER=0 COMPARISON_E2E=1 pnpm test:e2e`: **174 passed, 3 failed** (`pair-trading-headlines.spec.ts:68`, `pair-trading-pair.spec.ts:218`, `system-status.spec.ts:6`, the three named in the PLAN), D18 run 1 passed (16:50 to 17:26) |

Per step (all from `web/` or the checkout root; vitest is the whole `pnpm test`):

| Step | Check | Result |
|---|---|---|
| 1 | tsc; vitest | 0 errors; 107 files, 1,052 passed |
| B-1 | `pytest test_timeline_seed.py test_timeline_latency.py` | 31 passed |
| 2, 3 | tsc; vitest; placement bench | 0; 109 files, 1,070 passed; 20,000 events in 90 rows: mean 2.71 ms, p99 5.06 ms |
| 4, 5 | tsc; vitest | 0; 111 files, 1,088 passed |
| 6 | Timetable, shared tests; vitest | 12 + 3 passed; 114 files, 1,103 (the CSS token guard failed once: D-5) |
| 7 | tile loader and cache tests; tsc | 8 passed; 0 |
| 8 | page tests; vitest | 32 passed; 115 files, 1,114 passed |
| 9 | vitest; `git diff --exit-code origin/main -- LegEvidencePanel.tsx` | 116 files, 1,110 passed (the anchor-clustering tests went with the code); empty |
| 10 | router, no-verdict, section payload, coin list, source-unavailable, universe, Server-Timing tests | 237 + 100 passed after two fixes (D-6, D-7) |
| 11 | `pnpm test:e2e -- pair-trading-timeline pair-trading-timetable-gestures pair-trading-pair` | 16 passed, 1 failed: `pair-trading-pair.spec.ts:218`, a known baseline failure |

Step 12, the timed check on the owner's data copy (13-12-26, about 16:41 to 16:44 UTC, at `87968c5`). API on `127.0.0.1:8150` with `SCREENER_CACHE_ROOT=…\step0-copy\cache`, `SCREENER_REFRESH_WORKER=0` and `PAIR_TRADING_COLLECTOR=0`; web `next dev` on `:3150`:

| Measure | Value | Budget |
|---|---|---|
| Default `/timeline` payload | 14,878 bytes, 35 stubs | ≤ 300 KB |
| `Server-Timing` `tot`, 20 warm requests | p50 3.9 ms, p95 4.7 ms | ≤ 50 ms |
| First request (snapshot built on request; prewarm is off under `SCREENER_REFRESH_WORKER=0`, 1a D-14) | 3.36 s `snap`, 3.57 s `tot`, with the machine under the parallel baseline runs | ≤ 3 s cold is a 1a budget, recorded |
| Page with marks, first load (dev server compiling) | 10.6 s | recorded |
| Marks mounted, All / 90D | 17 / 18 | ≤ 2,000 |
| 2 s Shift+wheel pan, frame times | 120 frames, p50 16.7 ms, p95 16.7 ms, max 16.8 ms (trace at `Documents\r7\step12-pan-trace.zip`) | ≤ 16.7 ms p95, recorded |
| Readout strip on hover | `2026-12-12 · headlines: 2 events from 2026-12-11 08:00 UTC, BTC · governance: no event within 12 px · supply: unlock, 2026-Q4 (date: quarter), HBAR` | n/a |

Exit gate. Run 1 at `87968c5`; run 2 after the last code edit at `e06752e`. Budget: 2 full runs.

| Command | Result | When (UTC) |
|---|---|---|
| `git diff --exit-code origin/main -- LegEvidencePanel.tsx web/package.json web/pnpm-lock.yaml api/pyproject.toml api/uv.lock` | no output | 16:45 |
| `git diff --check origin/main` | no output | 16:45 |
| `pnpm exec tsc --noEmit` | 0 errors (both runs) | 16:45, 19:15 |
| `pnpm test` | 116 files, 1,110 passed (both runs) | 16:47, 19:17 |
| `pnpm build:islands` | built; the entry chunk is unchanged (`entry-C7WuX_fy.mjs`, 903.94 kB) | 16:47 |
| `pnpm test:e2e` (`SCREENER_REFRESH_WORKER=0 COMPARISON_E2E=1`), run 1 | 176 passed, 2 failed (`pair-trading-headlines.spec.ts:68`, `pair-trading-pair.spec.ts:218`, both in the R7 baseline); D18 1 passed | 17:27 to 18:03 |
| E2E after the D-12 edit: timeline, gestures, section | 12 passed, 1 failed: TT-68 timed out with every section of the page still loading while the full API suite ran alongside; the retry of timeline and gestures gave 7 passed | 19:17 to 19:30 |
| `pytest api/tests/pair_trading api/tests/tooling_guards`, run 1 | 2,129 passed, 2 failed: the label guard (D-12) and `test_recorded_failure[coingecko-supply]` (D-13) | 16:47 to 17:52 |
| the same, run 2 | **2,131 passed**, 1 skipped | 19:35 to 20:23 |
| `pytest api` (full), run 1 | 8,395 passed, 2 failed: D-13, and `test_seed_narrative_fixture` (a DuckDB read error that also failed in Slice 1a's full run and passes alone) | 17:52 to 19:35 |
| `pytest api` (full), run 2 | **8,397 passed**, 34 skipped, 0 failed | 20:23 to 21:54 |

## 7. Tests NOT run (and why)

- The Phase 07 E2E on a Linux CI host, here or in CI: CI runs it when the PR is ready.
- T1b-6's "per `dataVersion`" half: the unit test proves one `/conditions` request per mount and none on pan, zoom or toggle. A `dataVersion` change needs the live provider, which the page tests do not mount; the effect lists `dataVersion` in its dependencies.

## 8. Deviations

- **D-1 (B-1, owner).** The E2E manifest's `agenda` is the v2 stub order (`_stub_order` in the seed). On the seed the delisting `fil-d1` sits at its scheduled date, so its ledger position and its mark name's date are the effective date. T1b-5 holds on the fixture (whose effective dates equal the v1 dates). On the seed, the names of events whose effective time differs from v1's `start` carry the effective date.
- **D-2 (B-2, owner).** The conditions lane reads `fetchConditions("1d")`, not `null`. On a cold first load of the data copy the request timed out (10 s client timeout while the API built its first snapshot and the dev server compiled), so the lane read "source unavailable" until the next mount; on a warm load it shows the figures. Lane health for conditions now comes from that request, since v2 `lane_health` has no conditions row.
- **D-3 (owner).** `getJson` takes an optional `AbortSignal` next to its 10 s timeout (`lib/api/pair-trading/client.ts`, outside the PLAN's list).
- **D-4.** `ListMissing.test.tsx` and `list-missing.json` (R6, outside the PLAN's list): the timeline entry now has the v2 shape.
- **D-5.** `pair-trading-css.test.ts` (the token guard) also accepts the names registered with `@property` in the same stylesheet; otherwise `var(--x)`, `var(--k)` and `var(--tx)` read as undefined tokens.
- **D-6.** `test_source_unavailable_values.py`: `/timeline` left the FX value routes, because it no longer embeds the conditions figures (`/conditions` is still checked).
- **D-7.** `no_verdict.py`: the section seed's served-value inventory had found `coingecko-supply` in the v1 `/timeline` unlock sizes. Those now come from `/timeline/events`, so a seeded request asks for two seeded unlock ids. The two `?v=2` requests from Slice 1a are gone, because the plain path now is v2.
- **D-8.** Steps 4 to 6 commit in dependency order: `culling.ts` (4) and the pipeline (5) with their own tests, `Timetable.tsx` with the TT-9, TT-10, TT-12 and TT-13 page tests in step 6, and the step 6 CSS. Step 1 kept a temporary `getTimelineV1` and a `phase07-wording.ts` so every commit compiles; steps 8 and 9 removed them.
- **D-9.** The readout strip is rendered by `Timetable` below the lanes (testid `pt-tl-readout-strip`). With no pointer it shows the selected event's name or the window dates, and the lane slots are hidden.
- **D-10.** Ledger rows of lanes toggled off are left out of the page they belong to, so a page can show fewer than 100 rows. "page N of M" stays the server's.
- **D-12.** `test_perp_label_scope` forbids the word "passive" in tracked source. The scroll, resize and pointer listeners drop that option (scroll and resize events cannot be cancelled, and the pointer listeners never cancel), and so does the wheel listener: it sits on the plot element, where it may cancel by default.
- **D-13.** `test_section_source_failure.py`: Phase 09's exemption that keeps a dated archive unlock size `ok` when coingecko-supply fails (owner decision of 2026-12-10, `CONFORM`) names `/timeline/events` now, since the size is served there. The `/timeline` path it named went with v1. I first reported this as a read-model gap and asked to fix `timeline_supply.py`. v1 behaves the same, so no product code changed.
- **D-11.** Clusters print "N events from <date>, <coin>"; the readout uses the same text for a cluster.

## 9. Blockers

None.

## 10. Follow-up

- The cold first load: `/conditions` and the first `/timeline` request run in parallel while the snapshot builds; with the prewarm off (tests, the preview) the lane can miss its figures once. Production prewarms. A retry of the conditions request on the next data version would cover it.
- Frame times on the owner PC with 2,000 mounted marks: the data copy mounts 18. Re-measure when the archive grows (frozen 10.6, recorded).
- Slice 2 adds the context tiles to `useTileLoader` and the L1 parts of the readout.

## 11. Context cost

Read: the envelope, the PLAN, the frozen spec sections 2.3, 3.10, 7.1, 9.1, 9.4, 10.3 to 10.6, 16 and the Slice 1b rows of 17, `pava_proto.py`, the timeline web code and tests, `lib/{types,api}/pair-trading/timeline.ts`, `client.ts`, the conditions client, the E2E timeline spec and `playwright.config.ts`, the v2 models and router, the seeds (`pair_trading_seed/timeline.py`, `section.py`), `seed_e2e_pair_trading.py`, `comparison_e2e.py`, and the api tests named in R6. Root context docs opened: none.
