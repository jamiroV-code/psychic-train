---
name: plan:pair-trading-timetable-v2-slice-1b
description: "Timetable v2 Slice 1b: the Timeline page moves to the v2 read model (columnar stubs, /timeline/events, /timeline/ledger), with bounded-span PAVA mark placement over the query range, culling with overscan, a two-phase gesture pipeline on registered CSS units, a shared crosshair and readout strip, tiled event-detail loading, client-side layer toggles; v1 leaves the /timeline route. Exit TT-7 to TT-16, TT-68 and T1b-1 to T1b-12."
date: 13-12-26
metadata:
  node_type: memory
  type: plan
  feature: pair-trading
  phase: timetable-v2-slice-1b
---

# Timetable v2 Slice 1b - Placement, gestures and the v2 client

**Program:** pair-trading, Timetable v2 (its own project after the program closeout)
**Date:** 13-12-26
**Complexity:** COMPLEX (second of eight slices: 1a, 1b, 2 to 7). Tier RT4 (public page, a route's response shape changes).
**Base:** `main` at `91eb1ed` (Slice 1a merged as `5c39156`, PR #291).
**Normative design:** the frozen spec `pair-trading-timetable-v2_SPEC_10-12-26.md` (rev 2.1), sections 3.10, 7.1, 9.1, 9.4, 10.3 to 10.6, 16 and 17 (Slice 1b rows). Where this plan and the frozen spec differ, the frozen spec wins unless this plan names the change in "Decisions taken in this plan".

## Purpose

Slice 1a built the read model, but the page still calls v1, which takes 2 to 5 s warm on the owner PC and has gone past the web's 10 s timeout once since the 1a merge. Slice 1b moves the page to v2 and replaces the Phase 07 drawing engine, whose defects DF-1, DF-2, DF-3 and DF-6 (frozen 2.3) it fixes:

- DF-1: targets can overlap (26 px radius at the member mean, no separation). Fixed by `placement.ts` (frozen 9.4).
- DF-2: the crosshair is React state, so every pointer move re-renders every mark. Fixed by `shared/useCrosshair.ts` (frozen 10.5).
- DF-3: `who(ev)` scans every event for every mark, O(n²) per render. Fixed by building names once from the row label in linear time.
- DF-6: a lane toggle refetches (2 s or more). Fixed by filtering stubs on the client.

What this slice is not: no L1 context series, no L1b, no "as known on" control, no `tl_scope` control (Slice 2 and 3); no keyboard model between lanes (DF-4, Slice 3); no faceted or window-linked ledger (Slice 5); no visual-language change (Slice 3, PT-UI-1 tokens). The four Phase 07 lanes stay: conditions context, headlines, governance, supply.

## Overview

| Need | Where today (main `91eb1ed`) | 1b use |
|---|---|---|
| v2 stubs | `GET /api/pair-trading/timeline?v=2` → `TimelineResponseV2` (`api/models/pair_trading/timeline.py:166-218`) | the page's one stubs request per range, scope, narrative filter or data version |
| Event detail | `GET /timeline/events?ids=` (≤ 200 ids, `MAX_EVENT_IDS`) → `{items, missing_ids, snapshot_gen}` | inspector, ledger page, tile prefetch |
| Ledger paging | `GET /timeline/ledger?sort=date&dir=asc&page=N` → `LedgerPage` (100 ids a page) | the ledger list (decision D1b-2) |
| Conditions figures | `GET /api/pair-trading/conditions` (`fetchConditions(null)`, `web/lib/api/pair-trading/conditions.ts:9`) | the conditions lane readout (decision D1b-1) |
| v1 route | `/timeline` default branch, `compose()` on a worker thread | removed from the route; `compose()` stays for `/evidence` and the E2E seed manifest |
| Page | `web/components/pair-trading/timeline/TimelineSection.tsx` (263 lines), `TimelineSwimlanesSvg.tsx` (421), `layout.ts` (252), `types.ts` (112) | rebuilt on the new modules |
| Pair page compact timetable | `web/components/pair-trading/evidence/LegEvidencePanel.tsx:164` renders `TimelineSwimlanesSvg` with v1 `TimelineRow`s from `/evidence` | keeps working through an adapter; `LegEvidencePanel.tsx` is not edited (decision D1b-4) |
| PAVA prototype | `F/references/prototypes/pava_proto.py` (rev 2.1, added with this plan) | ported to `placement.ts` with its cases |

`F` = `process/features/pair-trading/active/pair-trading-timetable-v2_10-12-26/`.

## Phase completion rules

RIPER-5 as in the program: RESEARCH (this plan's Step 0) → PLAN (this file) → PVL → EXECUTE (failing test first, one step at a time) → EVL and review → owner preview on the data copy (API :8150 with `SCREENER_REFRESH_WORKER=0` and `PAIR_TRADING_COLLECTOR=0`, web :3150) → merge → `sync-main.ps1` → timed live check that opens the page (frozen 10.6: time the request and confirm the page renders, not only HTTP 200).

## Entry gate (to EXECUTE)

1. Slice 1a merged on `main`. Done (`5c39156`).
2. PVL pass on this plan. Done 13-12-26 (self-check against the frozen spec rows, section "PVL").
3. The owner's "ENTER EXECUTE MODE" for Slice 1b: given by the builder briefing `F/slice-1b-client_REF_13-12-26.md`.

## Decisions taken in this plan (the owner may override before EXECUTE)

| ID | Question the specs leave open | Decision | Why |
|---|---|---|---|
| D1b-1 | v2 carries no `conditions_context`; L1 replaces the conditions lane only in Slice 2 | The conditions lane reads `fetchConditions(null)` once per mount and per `dataVersion`, and draws the same readout as today (`conditionsReadout`, unchanged text). No request on pan, zoom or toggle | The lane must not vanish for one slice; `/conditions` is the same `build_conditions` v1 embedded (Step 0 check R3) |
| D1b-2 | v2 carries no `agenda`; listing every id with its title would need one detail request per 200 ids | The ledger lists `/timeline/ledger?sort=date&dir=asc` pages of 100 over the query range, with "Previous page" and "Next page" buttons and "page N of M"; titles come from `/timeline/events` for that page. Sorting, facets and window linking stay in Slice 5 | DF-5 says a whole-range ledger is the defect; the server paging exists since 1a; Slice 5 builds on it |
| D1b-3 | Mark names: v1 printed the revision change text ("revised: date moved"); stubs carry only the `revised` flag (TT-4) | Names and mark labels say "revised"; the change text stays in the inspector, which has the detail | TT-4 keeps detail out of stubs by design |
| D1b-4 | `LegEvidencePanel.tsx` renders the swimlanes from v1 rows; one PR at a time owns it (UI spec section 12) and TT 5 or PT-UI-4 replaces that slot | `TimelineSwimlanesSvg` stays as a thin adapter with the same props: it maps v1 `SubRow` events into the new event model and renders the new `Timetable` without gestures (`interactive={false}`). `LegEvidencePanel.tsx` gets no edit, and its compact view gains the DF-1 to DF-3 fixes | Keeps the file free for TT 5 and PT-UI-4 |
| D1b-5 | v1 removal (the 1a plan's "before Slice 1b removes v1") | `/timeline` serves only `TimelineResponseV2`; the `v` parameter is removed (FastAPI ignores unknown query parameters, so `?v=2` links keep working); `response_model=TimelineResponseV2`. `compose()`, the v1 models and `/evidence` stay | Ends the 2 to 12 s v1 path on the live page; `/evidence` and the seed manifest still use `compose()` |
| D1b-6 | Which tiled resource 1b loads (frozen 10.3 names context tiles and event detail; context tiles arrive in Slice 2) | `useTileLoader` is generic (tile = one window width, aligned; loaded range = visible window ± one width; per-tile `AbortController`). In 1b its one resource is event-detail prefetch: one `/timeline/events` call per tile with the tile's first 200 ids in stub order; the rest load on demand. Slice 2 adds context tiles to the same loader | Makes TT-14 testable now with a real consumer |
| D1b-7 | Readout strip content before L1 exists (frozen 3.10) | With a pointer: the cursor time at the tier's resolution (`YYYY-MM-DD` at 1d), then per lane the nearest target within 12 px as its short name, or "no event within 12 px". Without a pointer: the selected event's name, else the window dates. No count is computed by the web | Frozen 3.10 minus the L1 and L1b parts, which Slice 2 adds; constraint 15.3 (Python computes every number) |
| D1b-8 | Counts under client-side toggles | The counts line no longer narrows when a lane is hidden (v1 sent `kinds` to the server). It keeps describing coins and schedules over the query range | DF-6 forbids a request on toggle; counts are server numbers |

## Blast radius

**New (web):**
- `web/components/pair-trading/timeline/placement.ts`: bounded-span clustering with levels `R = (26, 40, 60)` px, unconstrained PAVA with `d = 30` px, cap `δ_max = 15` px, leader-tick flag (frozen 9.4); interval sweep-line packing moves here from `layout.ts`.
- `web/components/pair-trading/timeline/culling.ts`: horizontal overscan `M` chosen at commit (start `W/2`, halve while mounted > 2,000, floor 200 px; counts per row by binary search), visible slice by two binary searches; vertical prefix sums and spacer runs (frozen 10.4).
- `web/components/pair-trading/timeline/useGesturePipeline.ts`: frozen 9.1 inputs and 10.5 phases A and B; `tx = p(1 − k) + Δ`; settle 150 ms, pointer up or touch end; URL write at most once per 250 ms, trailing; no inertia; reduced motion commits at once.
- `web/components/pair-trading/timeline/useTileLoader.ts` (D1b-6) and `detail-cache.ts` (`Map` LRU, 2,000 entries, by id).
- `web/components/pair-trading/timeline/stubs.ts`: decode `EventStubs` into typed arrays once per response; `TimetableEvent` model; lane and sub-row assembly with client-side layer filtering; accessible names in linear time (DF-3).
- `web/components/pair-trading/timeline/Timetable.tsx`: the new lanes component (SVG ground and axis, HTML marks positioned by `--x`, culling, roving focus, leader ticks, labels).
- `web/components/pair-trading/shared/useCrosshair.ts` and `web/components/pair-trading/shared/ReadoutStrip.tsx` (with `useReadout`): CR-UI-1 puts them in `shared/`, not `timeline/`. Contract (UI spec 6.1 and 6.2): passive `pointermove`, latest clientX in a ref, one rAF reads it, inverts the scale, binary search per visible row on its sorted x array; the strip's slots are written by `textContent` in that rAF; no React render per pointer move; a missing value shows its phrase.
- Tests: `web/components/pair-trading/timeline/__tests__/{placement.test.ts, placement.bench.ts, culling.test.ts, useGesturePipeline.test.tsx, useTileLoader.test.ts, detail-cache.test.ts, stubs.test.ts, Timetable.test.tsx, fixtures-v2.ts}`, `web/components/pair-trading/shared/__tests__/{useCrosshair.test.tsx, ReadoutStrip.test.tsx}`, `web/e2e/pair-trading-timetable-gestures.spec.ts` (TT-68, added to `testMatch`).

**Changed (web):**
- `TimelineSection.tsx` (v2 data flow, tile loader, conditions request, ledger pages, readout strip), `TimelineSwimlanesSvg.tsx` (thin adapter, D1b-4), `TimelineEventLedger.tsx` (page of ids plus details; pager), `TimelineInspectorDrawer.tsx` (details from the cache; "loading" and `missing_ids` phrases), `TimelineBrushMinimap.tsx` (from stub start and end), `layout.ts` (keeps scale, window, gap and label helpers; clustering moves out), `types.ts` (names and dates from `TimetableEvent`; the v1 `buildLanes` stays for the adapter).
- `web/lib/types/pair-trading/timeline.ts` (v2 types: `EventStubs`, `TimelineResponseV2`, `TimelineRowV2`, `TimelineEventV2`, `TimelineEventsResponse`, `LedgerPage`), `web/lib/api/pair-trading/timeline.ts` (`getTimeline` returns v2 and takes an `AbortSignal`; `getTimelineEvents`, `getTimelineLedger`; `getEvidence` unchanged).
- `web/app/pair-trading/pair-trading.css`: `@property --x` and `--tx` (`<length>`, initial `0px`), `--k` (`<number>`, initial `1`; `--k` and `--tx` inherit from the container), the mark transform rule, `scaleX(var(--k))` on span bars, the preview class that hides labels, axis text and the crosshair.
- Existing tests that read v1 shapes: `__tests__/TimelineSection.test.tsx`, `__tests__/layout.test.ts`, `__tests__/fixtures.ts`; `web/e2e/pair-trading-timeline.spec.ts` only where a v1-only field was read (TT-16 keeps its scenarios); `web/playwright.config.ts` (`testMatch`).

**Changed (api), D1b-5 only:**
- `api/routers/pair_trading/timeline.py`: drop the v1 branch, `_timeline_v1`, the `v` parameter and the v1 `TypeAdapter`; `response_model=TimelineResponseV2`.
- `api/tests/pair_trading/{test_timeline_router.py, test_timeline_latency.py, test_section_payload_no_verdict.py}` and `no_verdict.py` / `test_no_verdict_contract.py` where they request the v1 route shape; `api/scripts/pair_trading_timeline_step_zero.py` and its test only if they call the route (they may call `compose()` directly, which stays). Builder lists the exact files in Step 0 (R6).

**Untouched:** `LegEvidencePanel.tsx`, `web/app/pair-trading/pair/page.tsx`, `selection.ts`, `globals.css`, `api/analytics/pair_trading/timeline.py` (`compose`), `timeline_index.py`, `timeline_select.py`, `timeline_wire.py`, `timeline_supply.py`, `/evidence`, every collector, job, store write path, `sources.json`, `api/pyproject.toml`, `api/uv.lock`, `web/package.json` and its lockfile (no new dependency, runtime or dev), the islands build.

## Step 0 - RESEARCH checks (in-branch, before Step 1; record each in the report)

| ID | Check | Pass | If it fails |
|---|---|---|---|
| R1 | On the E2E seed, the v2 stub ids in stub order equal the manifest's `agenda` (v1 date order) | equal | stop and report: the ledger order contract differs |
| R2 | On the E2E seed, `/timeline/ledger?sort=date` pages concatenated equal `agenda`, and the seed's id count (100 a page) | equal | stop and report |
| R3 | `/conditions` with no `tf` returns the same `ConditionsResponse` that v1 embedded as `conditions_context` for the seed (compare JSON) | equal | stop and report (D1b-1 rests on it) |
| R4 | The manifest's `cluster` ids (three FIL notices) fall in one bounded span of 26 px at the E2E viewport width and default window | one target of 3 | adjust the seed's spacing in `api/scripts/pair_trading_seed/timeline.py`, never the assertion; say so in the report |
| R5 | Playwright's Chromium honours `@property` with `<length>` and `<number>` | registered | stop and report (TT-68 rests on it) |
| R6 | `git grep` for every caller of the v1 `/timeline` response (api tests, scripts, web, e2e, guards) | list recorded | the list is the D1b-5 blast radius |
| R7 | Baseline counts on `main` `91eb1ed`: vitest total, E2E pass/fail list (3 known failures: two headline-state specs and `/system` chart), pytest `api/tests/pair_trading` | recorded | the exit gate compares against it |

## Ordered steps (TDD: failing test first)

| # | Step | Files | Proves |
|---|---|---|---|
| 1 | Types and client: v2 types mirroring the Pydantic models field for field (`end_ms` and `scale` nullable; `flags` bits revised=1, inside_bar=2, known_after_event=4, both_legs=8, open_end=16, in_span=32; `basis` bits announced=1, scheduled=2, observed=4); `getTimeline(q, signal)` builds `start`, `end`, `long`, `short`, `narr` (no `kinds`, no `v`; until step 10 takes v1 off the route, only unit tests with an injected fetch exercise it, so E2E and manual checks come after step 10); `getTimelineEvents(ids ≤ 200, signal)`; `getTimelineLedger(q, page, signal)` | `web/lib/types/...`, `web/lib/api/...` | tsc; unit test of query strings |
| 2 | `stubs.ts`: decode once into typed arrays; `TimetableEvent {id, kind, row, startMs, endMs, prec, basis, scale, sizePct, flags}`; `isSpan` (end set and kind governance-vote, or prec month or quarter); date text from ms and `prec` with today's wording; size text "x.xx% of circulating supply" or "size unavailable"; basis style from the bitmask (observed > scheduled > announced); lanes and sub-rows: legs pinned first as the server orders `rows`, market-wide rows join headlines, a pinned leg keeps its row; layer filter on the client. Names built in one pass per row with the row label (DF-3), equal to v1 `markName` text except D1b-3 | `stubs.ts`, `types.ts`, `stubs.test.ts` | T1b-5; TT-15 second half (linear: a 20,000-event build calls the name builder exactly n times) |
| 3 | `placement.ts`: port `pava_proto.py` (`pava_blocks`, `place`, `cluster`, `layout` with block-local coarsening, the round limit of 12); output per target: ids, x, y, level, displaced (`|y − x| > 1` px → leader tick); spans keep sweep-line packing with a 4 px gap. Property test with a seeded PRNG (no new dependency): 10,000 rows, widths 320 to 1,400 px over a 3W domain, uniform, bursty and 20 px-chain inputs; the prototype's named cases (48 marks 20 px apart → 24 targets of at most 2 with zero displacement; two points 1 px apart at levels 1 and 0 → one target). Bench: 20,000 events ≤ 8 ms, recorded | `placement.ts`, `layout.ts`, tests | TT-7, TT-8 |
| 4 | `culling.ts` and the dev assertion: per row sorted x, mount `[−M, W + M]`; `M` chosen at commit; vertical mount within the page viewport ± one viewport with spacer runs; row labels "row 12 of 74"; focus moving to an unmounted row mounts it and scrolls it into view; a dev-only `useEffect` counts `[data-mark]` after each commit and throws above 2,000 (stripped in production) | `culling.ts`, `Timetable.tsx`, tests | TT-13 |
| 5 | `useGesturePipeline.ts`: inputs exactly as frozen 9.1 (vertical wheel scrolls the page; Shift+wheel or horizontal swipe pans; Ctrl/Cmd+wheel or pinch zooms at the cursor with `k = exp(−dy × 0.002)` clamped to [1 hour, query range]; drag on empty plot pans; double-click zooms ×2 in, Shift+double-click out, committed at once; one-finger horizontal touch pans with `touch-action: pan-y`; pinch zooms at its centre). Phase A writes only refs and, in one rAF, `matrix(k 0 0 1 tx 0)` on the SVG world group (strokes `vector-effect: non-scaling-stroke`) and `--k`, `--tx` on the marks container; labels, axis text and the crosshair hidden by one class. Phase B commits the window to React state once, re-runs placement (only on zoom change or new data, TT-9), culling and labels, resets the variables, asks the tile loader. URL `tl_from`, `tl_to`, `tl_lanes` via `history.replaceState` at most once per 250 ms. Pan is clamped to the query range | `useGesturePipeline.ts`, `Timetable.tsx`, `TimelineSection.tsx`, CSS | TT-9, TT-10, TT-11 |
| 6 | `shared/useCrosshair.ts` and `shared/ReadoutStrip.tsx`: the D1b-7 content; nearest target per visible row by binary search (comparisons ≤ R × ⌈log₂ n⌉ + R, counted by a spy) | `shared/*`, tests | TT-12 |
| 7 | `useTileLoader.ts` and `detail-cache.ts` (D1b-6): panning inside the loaded range makes no request; leaving the middle third requests only the adjacent tile(s); a superseded request aborts; an error keeps the last data and shows a dated note; the cache evicts least recently used past 2,000; `missing_ids` read "no longer in the index"; a `snapshot_gen` newer than the stubs' refetches the stubs once | `useTileLoader.ts`, `detail-cache.ts`, tests | TT-14 |
| 8 | Page assembly: `TimelineSection` on v2 (one stubs request per range, narrative filter, legs or `dataVersion`; never on pan, zoom or toggle), conditions request (D1b-1), ledger pages (D1b-2), inspector from the cache (a "Loading the details…" phrase until it arrives), minimap from stubs, `ChartStatus` from v2 `chart_health`; Phase 07 test ids kept (`pt-tl-*`, `pt-tl-mark-<id>`, `pt-tl-cluster-<first id>` with `data-count`, `pt-tl-ledger-row-<id>`, `pt-tl-inspector*`, `pt-tl-gap`, `pt-tl-counts`, `pt-tl-window`, `pt-tl-minimap`); keyboard as Phase 07 (flat order; focus on a target outside the mounted slice commits a pan that centres it, then focuses it) | `TimelineSection.tsx`, `Timetable.tsx`, ledger, inspector, minimap | TT-15 first half, TT-16, T1b-6 to T1b-9 |
| 9 | Adapter (D1b-4): `TimelineSwimlanesSvg` maps v1 rows to `TimetableEvent`s and renders `Timetable interactive={false}`; same exported props and `OpenTarget` | `TimelineSwimlanesSvg.tsx`, tests | T1b-4 |
| 10 | v1 leaves the route (D1b-5) and the R6 callers move to v2 | api files from R6 | T1b-1 to T1b-3 |
| 11 | Playwright: TT-68 (during a preview frame every mounted mark's computed transform is a matrix, never `none`; the three properties are registered) and the Phase 07 suite unchanged in scenarios | `pair-trading-timetable-gestures.spec.ts`, `playwright.config.ts` | TT-68, TT-16 |
| 12 | Timed check on the owner's data copy (only if ports 8150 and 3150 are free): v2 payload size at the default range (≤ 300 KB uncompressed), placement bench, one Playwright trace of a 2 s pan with frame times (recorded, not a gate), the page rendered with marks | none | frozen 10.6 rows, recorded |

## Acceptance criteria

The frozen rows TT-7 to TT-16 and TT-68 (frozen 17, Slice 1b) are normative and are not repeated here. Slice rows:

| ID | Criterion | Proven by |
|---|---|---|
| T1b-1 | `/api/pair-trading/timeline` returns only `TimelineResponseV2`; `?v=2` and `?v=1` both get that shape (the parameter is ignored); OpenAPI names `TimelineResponseV2` | router test |
| T1b-2 | `/evidence` is byte-identical before and after on the seed | router test against a golden captured in Step 0 |
| T1b-3 | Every existing guard passes: freshness coverage (`test_freshness_coverage_guards.py`), no-verdict contract, section staleness and source-failure tests, `freshness-coverage-guard.test.ts` | pytest, vitest |
| T1b-4 | `LegEvidencePanel.tsx` has an empty diff; its tests and the Pair E2E pass; its compact view has no overlapping targets (TT-7 holds on its rows) | `git diff --exit-code`, vitest, E2E |
| T1b-5 | For every seed event, the v2 name equals the v1 `markName` text, except "revised: <change>" becomes "revised" (D1b-3) | `stubs.test.ts` against v1 fixtures |
| T1b-6 | The conditions lane shows the same readout text as v1 for the same `ConditionsResponse`; one `/conditions` request per mount and per `dataVersion`, none on pan, zoom or toggle | vitest request spy |
| T1b-7 | The ledger shows page 1 of the date-sorted ids over the query range, "page N of M", and moves between pages; on the seed its ids equal `agenda` | vitest; E2E (ledger scenario) |
| T1b-8 | The inspector opens from a mark or a cluster; details come from the cache or one `/timeline/events` call; Escape returns focus to the trigger | vitest; E2E |
| T1b-9 | No request on pan or zoom inside the loaded range, on hover, or on a layer toggle; requests on a range, legs, narrative or `dataVersion` change are one stubs call (plus tiles) | vitest request spy |
| T1b-10 | No new dependency: `web/package.json`, the web lockfile, `api/pyproject.toml` and `api/uv.lock` unchanged | `git diff --exit-code` |
| T1b-11 | No verdict word in any new copy (`FORBIDDEN_WORDS` of the E2E spec and `no_verdict.py`) | E2E; `test_no_verdict_contract.py` |
| T1b-12 | Reduced motion: gestures commit at once with no preview transform | vitest with `matchMedia` stubbed |

## PVL (self-check of this plan against the specs, 13-12-26)

- Every frozen 1b item maps to a step: `placement.ts` → 3; `culling.ts` → 4; `useGesturePipeline.ts` with registered units → 5 and 11; `useCrosshair.ts` and the readout → 6 (in `shared/`, CR-UI-1); debounced URL → 5; DF-1 → 3; DF-2 → 6; DF-3 → 2; DF-6 → 2 and 8; client loading (10.3) → 7.
- Every criterion maps to a test file: TT-7 and TT-8 → `placement.test.ts`; TT-9 → `placement.test.ts` and `Timetable.test.tsx`; TT-10 and TT-11 → `useGesturePipeline.test.tsx`; TT-12 → `useCrosshair.test.tsx`; TT-13 → `culling.test.ts` and the dev assertion; TT-14 → `useTileLoader.test.ts`; TT-15 → `stubs.test.ts` and `Timetable.test.tsx`; TT-16 → `pair-trading-timeline.spec.ts`; TT-68 → `pair-trading-timetable-gestures.spec.ts`.
- Frozen constraints kept: D-2 (no verdict copy, no web-computed figure: the web does geometry and wording only); no new dependency; freshness guards; one attribution; the live checkout only through `sync-main.ps1`.
- Open items for the owner: the eight decisions above. None blocks EXECUTE; each is reversible in a later slice.

## Exit gate

From the checkout root, once after the last edit (record command, result, UTC time and SHA in report heading 6):

```powershell
$env:UV_FROZEN = "1"
uv run --project api python -m pytest api/tests/pair_trading api/tests/tooling_guards -q
# Expected: all passed
uv run --project api python -m pytest api -q -p no:cacheprovider
# Expected: no failure beyond the R7 baseline (known flaky timing tests named in the 1a report)
cd web; pnpm exec tsc --noEmit
# Expected: no error
pnpm test
# Expected: all passed (R7 total plus the new tests)
pnpm build:islands
# Expected: built, island bundle bytes unchanged
pnpm test:e2e
# Expected: no failure beyond the R7 baseline (the same three specs)
cd ..; git diff --exit-code origin/main -- web/components/pair-trading/evidence/LegEvidencePanel.tsx web/package.json web/pnpm-lock.yaml api/pyproject.toml api/uv.lock
# Expected: no output
git diff --check origin/main
# Expected: no output
```

## Blockers that would justify BLOCKED

- An R-check fails where its row says stop.
- TT-10 or TT-12 cannot reach zero renders without editing a file outside the blast radius.
- A Phase 07 E2E scenario can only pass by changing its assertion (other than R4's seed spacing).
- Any need for a new dependency.

## Phase loop progress

| Step | State | Evidence |
|---|---|---|
| PLAN | done 13-12-26 | this file |
| PVL | done 13-12-26 | section "PVL" |
| Step 0 | done 13-12-26: R1, R2, R3 failed and stopped the build; the owner chose B-1, B-2 and the `getJson` signal; R4, R5 pass; R6, R7 recorded | [REPORT](slice-1b-client_REPORT_13-12-26.md) heading 6 |
| Steps 1 to 12 | done 13-12-26 (worker TTv2-1b, draft PR #292); exit gate green at `e06752e` | REPORT headings 5, 6, 8 |
| EVL and review | not started | |
| Owner preview | not started | |
| Merge and live check | not started | |

## Verification evidence

Filled at EXECUTE (13-12-26, worker TTv2-1b); the detail is in the [REPORT](slice-1b-client_REPORT_13-12-26.md), heading 6.

| Step | Check | Result | SHA |
|---|---|---|---|
| 1 | tsc; vitest; client query-string tests | 0; 1,052 passed | `c45f2a9` |
| B-1 | seed and latency tests | 31 passed | `c342a6d` |
| 2 | stubs tests (T1b-5, TT-15 second half) | 9 passed; vitest 1,070 | `f3d07fe` |
| 3 | placement property tests (TT-7, TT-8, TT-9); bench | 9 passed; 20,000 events in a mean of 2.71 ms, p99 5.06 ms | `59e58fd` |
| 4 | culling tests | 7 passed | `d7ef4c9` |
| 5 | pipeline tests (TT-10, TT-11, T1b-12) | 11 passed; vitest 1,088 | `661b0f8` |
| 6 | Timetable (TT-9, TT-10, TT-12, TT-13, DF-1, TT-8), crosshair, readout | 12 + 3 passed | `e3006aa` |
| 7 | tile loader and cache (TT-14) | 8 passed | `74216ba` |
| 8 | page tests (T1b-6 to T1b-9, TT-15) | 32 passed; vitest 1,114 | `8c6e114` |
| 9 | adapter (T1b-4); `LegEvidencePanel.tsx` diff | 1 passed; empty | `3b47c69` |
| 10 | router (T1b-1, T1b-2) and gate lists | 337 passed | `2044d5b` |
| 11 | E2E timeline, TT-68, pair | 16 passed, 1 baseline failure | `87968c5` |
| 12 | data copy: payload, `Server-Timing`, 2 s pan | 14.9 KB; p95 4.7 ms; frame p95 16.7 ms | `87968c5` |
| Exit | tsc, vitest, islands, pytest pair_trading + guards, full api, E2E, diff checks | 0; 1,110; unchanged; 2,131; 8,397, 0 failed; 176 passed + the 2 baseline failures; clean | `e06752e` (E2E full run at `87968c5`) |

## Resume and execution handoff

The builder works from `F/slice-1b-client_REF_13-12-26.md` on branch `claude/timetable-v2-slice-1b`, which holds this plan, the briefing and the PAVA prototype.
