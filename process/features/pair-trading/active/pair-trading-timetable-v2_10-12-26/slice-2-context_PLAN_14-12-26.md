---
name: plan:pair-trading-timetable-v2-slice-2
description: "Timetable v2 Slice 2: L1 anchor-pinned context series and the L1b co-movement strip on the Timeline, served by a new /timeline/context tile endpoint (timeline_context.py: pair ratio, leg changes, spread-standardized with centred NaN-aware windows and z_fit, hedge ratio, corr, vol-ratio, volume-relative, BTC vs average, share above average), interval tiers with hysteresis, bar-close stamping and inside_bar per tier, the 'as known on' mode on the Timeline, the context twin table and the overview sparkline. Exit TT-17 to TT-30, TT-69 to TT-71 and T2-1 to T2-12."
date: 14-12-26
metadata:
  node_type: memory
  type: plan
  feature: pair-trading
  phase: timetable-v2-slice-2
---

# Timetable v2 Slice 2 - L1 and L1b

**Program:** pair-trading, Timetable v2 (combined order in UI spec 12, row 4)
**Date:** 14-12-26
**Complexity:** COMPLEX. Tier RT4 (new public endpoint, the Timeline page changes, new numerical module).
**Base:** `main` at `19546b1` (PT-UI-1 merged as PR #295, which includes PR #293) plus `7b72298` (spec sync: FZ-5 in the frozen spec, one line of the UI spec 8.8), on branch `claude/timetable-v2-slice-2`.
**Normative design:** the frozen spec `F/pair-trading-timetable-v2_SPEC_10-12-26.md` (rev 2.1), sections 3.2 to 3.4, 3.8, 3.10, 4.1, 4.2, 4.5, 5.0 to 5.2, 7.1, 7.2 (context row), 7.4, 10.2 (context cache key, FZ-2), 10.3, 10.6, 16 and 17 (Slice 2 rows); freeze notes FZ-1 to FZ-5 (FZ-5, synced 14-12-26 in `7b72298`: a bar's lakehouse event time is its open and the export leaves the knowledge time to the ingest run; it changes the Slice 6 export only). UI spec rev 2.3 sections 4.2 (`tl_asof` parser), 13 rows UI-10 and UI-17, and its "shared code" rule (L1 and L1b numbers are imported from `timeline_context.py` by later UI slices, never re-implemented). Where this plan and the frozen spec differ, the frozen spec wins unless this plan names the change under "Decisions taken in this plan".

`F` = `process/features/pair-trading/active/pair-trading-timetable-v2_10-12-26/`. `U` = the UI spec.

## Purpose

After Slice 1b the Timeline draws four event lanes and a "conditions context" lane that prints today's `/conditions` figures. It has no price series, no co-movement measures and no "as known on" mode, although the server already masks stubs, details and unlock sizes by `asof` (Slice 1a). Slice 2 adds the context layers that let a quant read events against the pair:

- L1: one anchor-pinned series at a time (pair ratio, leg changes, standardised spread, BTC against its average, share of coins above their average), pinned to the section's default anchor (`month`) or a chosen one, never moving on pan or zoom.
- L1b: a 48 px co-movement strip (correlation, volatility ratio, relative volume, hedge ratio).
- Every value stamped at its bar close; events inside a coarse bar flagged; an "as known on" mode on the Timeline.
- Python computes every number in a new `timeline_context.py`, whose functions later UI slices import (Pair canvas, Pair scan, Conditions equality UI-17).

What this slice is not: no control-deck restyle, keyboard map, `Shift+A`, 1Y preset or 731-day range (Slice 3); no headline families, emission bands or scheduled lines (Slice 4); no ledger facets or Pair-page timetable (Slice 5); no footprint, event view, spans or export (Slice 6); no section-wide "as known on" control (PT-UI-2, UI-10); no perp channels (reserved keys only).

## Overview

| Need | Where today (`main` `19546b1`) | Slice 2 use |
|---|---|---|
| Anchor resolver | `api/analytics/pair_trading/anchors.py`: `resolve_anchor(anchor, tf, now)` rounds a custom instant up to the tf grid; `check()` refuses `retention`, `span` (> 2,000 bars), `zero`; `DEFAULT_ANCHOR = "month"`, `DEFAULT_TF = "1h"` | resolved once on the 1h grid (D2-1); `check()`'s span refusal not applied (tiles) |
| Pair ratio | `pair.build_pair` / `_compute`: `R_0` = ratio of the anchor bar's opens, `times[i]` = close of grid bar `i - 1`, inner join on `ts_open`, native prices when both legs share a quote | `pair-ratio` = `100 × R_t / R_0` with the same `R_0` (D2-1, D2-2) |
| Bars | `bar_store.read_usd_bars_many(ids, tf, start, end, now=)`; `RETENTION` 1h 730 d, 1d none; 4h derived from 1h at read; per-series `_summary.json` (`_load_summary`) | context reads; fingerprints for the tile cache key |
| Point functions | `conditions.py`: `average_distance` (all 200 closes required), `share_above`, `bar_returns_pct` (simple %), `mean_pair_correlation`, `volatility` (ddof 1), `relative_to_lookback` (all 21 values required) | rolling helpers call or mirror them; golden equality |
| Coverage rule | `co_movement.coverage_ok(used, expected)`: `used >= ceil(0.8 × expected)` in integers | the 80 % rule of 5.1 and 5.2 (FZ-3) |
| OLS | `api/analytics/cointegration/stats.py :: ols_fit(y, x)` | golden reference for β (imported, not edited) |
| Stubs and `asof` | `timeline_wire.project(..., tf, asof_ms)` sets `inside_bar` (bit 2) only for the requested `tf` (default `1d`); `timeline_select.known_mask` and `timeline_supply.sizes(..., asof_ms)` already apply `asof` (day D of the supply archive known at D+1 00:00 UTC) | per-tier bits (D2-4); the mode's server half exists |
| Router | `api/routers/pair_trading/timeline.py`: `/timeline`, `/timeline/events`, `/timeline/ledger` take `asof` (`_asof` parses ISO date or instant) | new `/timeline/context` |
| Closed codes | `api/data/supervisor_adapters.py :: PAIR_TRADING_CLOSED_CODES` (source-status vocabulary); none of the 7.4 codes exist yet | the codes Slice 2 emits (D2-12) |
| Web page | `TimelineSection.tsx` reads `tl_from`, `tl_to`, `tl_lanes`; requests `/timeline` without `tf`; the conditions lane reads `fetchConditions("1d")` with PR 293's one retry | L1 replaces the conditions lane (D2-10); stubs keep one request per range |
| Tiles | `useTileLoader.ts` (generic; 1b resource: detail prefetch) | context tiles join it with calendar tile ids (D2-3) |
| `tl_asof` parser | `web/lib/pair-trading/view-params.ts :: readAsof, writeAsof` (PT-UI-1, D-P1-3); `links.ts` keeps the key | imported, not rewritten |
| Prototype | `F/references/prototypes/zcheck.py` (added with this plan, revised after the owner's review): `rolling_spread` with centred NaN-aware windows; 36 golden cases against `ols_fit` + `std(ddof=1)` within 4.6e-13, causal check, one-hole check, scale-invariant flat-leg check (2.0, ln 1800, 0.3), leading-gap short-history check, stress fixture within 3.4e-11 of float128 and 2.2e-11 of a 50-digit decimal reference (the decimal reference runs where `longdouble` is plain float64, as on Windows x64), largest 1h tile 12 ms | ported into `timeline_context.py` with its checks |

## Research check (done 14-12-26 on `main` `19546b1`, code only)

| ID | Question | Finding | Consequence |
|---|---|---|---|
| RC-1 | Does the anchor stay one instant across tiers? | No. `resolve_anchor` rounds a custom anchor up to each tf's grid, so "Anchor here" at 10:00 would move to 12:00 at 4h and to the next midnight at 1d. `month`, `week` and `day` sit on every grid | D2-1: resolve once at 1h |
| RC-2 | Can `check()` be reused? | Its `span` refusal (more than 2,000 bars since the anchor) assumes one line from the anchor to now; the timetable draws tiles and bars before the anchor | Use `resolve_anchor` and `retention_ok` only |
| RC-3 | What is `R_anchor` on the Pair page? | `R_0` = long open ÷ short open of the bar opening at the anchor, at the Pair's tf (default 1h); native prices when both legs share a quote, else US-dollar prices; values only where both legs have a US-dollar close | D2-2 |
| RC-4 | Do the Phase 08 point functions accept partial windows? | No. `average_distance` and `relative_to_lookback` return `unavailable-input` on any missing value; `mean_pair_correlation` takes equal-length rows with no gaps | D2-5 |
| RC-5 | Which returns does the section's existing correlation use? | Two conventions exist: Phase 08 (`bar_returns_pct`, simple %), and the Screen and Pair co-movement (`co_movement.paired_log_returns`, log returns, `COVERAGE_RULE` "80% of expected returns") | D2-6 |
| RC-6 | Is `inside_bar` available per tier? | Only for the `tf` of the stubs request (default `1d`); a tier change would need a new stubs request | D2-4 |
| RC-7 | Is "as known on" already served? | Yes for stubs, details, ledger and unlock sizes (Slice 1a). FZ-4 in code: `load_supply` reads the newest snapshot dated on or before the UTC date of `now`; the timetable's own `timeline_supply.sizes` treats archive day D as known at D+1 00:00 UTC, which is stricter and has no same-day look-ahead | FZ-4 is met in code; R5 confirms the archive's first date and coverage on owner data |
| RC-8 | Does the share series have point-in-time membership? | No. `universe_data.load(today)` applies today's eligibility to today's list; no stored list history exists | D2-7 |
| RC-9 | Are the 7.4 codes known to the section? | No; `PAIR_TRADING_CLOSED_CODES` holds only source-status codes | D2-12 |
| RC-10 | Does a z prototype exist in the repo? | The frozen spec cites `references/prototypes/zcheck.py`, which was never committed. Rewritten for this plan (Overview row "Prototype"); on this machine the stress error is 3.4e-11 (the spec reported 9.8e-12; both are under the 1e-9 golden) | port it; the golden stays 1e-9 |
| RC-11 | Newer spec copies | Synced on 14-12-26 as `7b72298` (`claude/pair-trading-spec-sync-14-12-26`), which this branch contains: FZ-5 rewrites frozen 4.6 (a bar maps to `event_ts_utc = ts_open_utc`, `ts_close_utc` kept as the earliest moment its value could be known; the export sets no `knowledge_ts_utc`, `quality_flag` or `source_version`), Appendix A and D rows, and UI spec 8.8. Checked against this plan: nothing in Slice 2 exports, and frozen 4.1 (draw and read each value at its bar close) is unchanged, so no decision moves. `ContextLine.times` stay bar closes; Slice 6 derives each open as close minus the tier step | none for Slice 2; carried to Slice 6 |

## Quant sync (owner standing rule)

Checked 14-12-26 against `origin/claude/momentum-factor-spec` `process/research/specs/` (`d8384b7`): no step spec reads `/api/pair-trading/timeline` or a timetable series today (governance draft, "Pair Trading sync" table). Step 2 F3 generalises the Screen's `co_movement` correlation (log returns, pairwise deletion) as `fisher_corr`, which is not the L1b `corr` of D2-6 (Phase 08 simple returns). Nothing to edit at PLAN time. **At merge of Slice 2:** add one row to the governance draft's "Pair Trading sync" table (new route `/api/pair-trading/timeline/context`; `timeline_context.py` numerical functions; L1b `corr` uses simple returns, unlike Step 2's `fisher_corr`), re-reading the file first and telling the momentum and narrative threads, as the standing rule says.

## Phase completion rules

RIPER-5: RESEARCH (the check above, plus Step 0 below) → PLAN (this file) → PVL → EXECUTE (failing test first, one step at a time) → EVL and review → owner preview on the data copy (API :8150 with `SCREENER_REFRESH_WORKER=0` and `PAIR_TRADING_COLLECTOR=0`, web :3150) → merge → `sync-main.ps1` → `mysite-api` restart (API code changes; owner-approved step) → timed live check that opens the Timeline.

## Entry gate (to EXECUTE)

1. Slice 1b merged (`5d4b4b7`) and PT-UI-1 merged (`19546b1`). Done.
2. PVL on this plan. Done 14-12-26 (section "PVL").
3. The owner accepts or overrides D2-1 to D2-15. Done 14-12-26 (phase-loop row).
4. The owner's "ENTER EXECUTE MODE": given by the builder briefing `F/slice-2-context_REF_14-12-26.md`.

## Decisions taken in this plan (the owner may override before EXECUTE)

| ID | Question the specs leave open | Decision | Why |
|---|---|---|---|
| D2-1 | Anchor grid across tiers (RC-1, RC-2) | The anchor is resolved once with `resolve_anchor(tl_anchor or "month", "1h", now)`; `R_anchor` comes from the 1h bar opening at that instant; every tier divides by that one scalar. An anchor older than 1h retention (730 d, `retention_ok`) gives `pair-ratio` and `leg-changes` `null` with `bars_not_retained` and the anchor stated; the other channels are unaffected. A future or malformed anchor is a 422 with the resolver's text. `check()`'s `span` and `zero` refusals are not used. **Under `asof`** the anchor is resolved with `now = asof`, so `month`, `week` and `day` mean the month, week or day of `asof`, and a custom `tl_anchor` later than `asof` is a 422 ("the anchor is after the 'as known on' time"); no series is ever divided by a price that closed after `asof` (T2-4) | Pan, zoom and tier never move the anchor (TT-17); the default equals the Pair view's default (TT-18, TT-50) because both resolve `month` at 1h |
| D2-2 | Ratio prices and the anchor seam (RC-3) | `R_t` uses US-dollar closes at every tier and `R_anchor` US-dollar opens. For two legs with the same quote this equals the Pair's native ratio up to float rounding (the conversion cancels), so TT-19 is checked at a relative tolerance of 1e-12, not bit-equality. Caveat: where a quote-to-dollar conversion bar is missing, `pair-ratio` is `null` with `context_conversion_gap` (the Pair page masks native prices where the dollar close is missing, so it is missing there too; stated in the phrase list). **Anchor seam:** as on the Pair page (`times[0]`), the point at `t = anchor` is the anchor point, value exactly 100, from the anchor bar's opens; it replaces the close of the bar that ends at the anchor instant, whose close can differ when `open ≠ previous close`. Every other point is a bar close. The twin table labels that row "anchor: opens of the bar starting here"; R3 and the step 12 E2E read this point | One rule for every tier, whose primary series may use different markets |
| D2-3 | Tiles (frozen 7.2 vs the generic 1b loader) | Context tiles are calendar tiles as frozen 7.2 says (1h: ISO weeks, 4h: calendar months, 1d: calendar quarters). `useTileLoader` gets a `tilesFor(range, tier)` option; event-detail prefetch keeps its window-width tiles. Each tile reads its own lookback before the tile start, so overlapping tiles agree (golden) | Stable cache keys; frozen 7.2 |
| D2-4 | `inside_bar` per tier (RC-6) | `project()` adds three bits computed by the same rule as bit 2: `inside_1h` = 64, `inside_4h` = 128, `inside_1d` = 256. Bit 2 keeps its meaning (the request's `tf`). The client reads the bit of the current tier, so a tier change makes no stubs request | No refetch on zoom (frozen 10.3); Python still computes the flag |
| D2-5 | Coverage under the Phase 08 strict functions (RC-4) | Two families. (a) `btc-vs-average`, `share-above-average` and `volume-relative` keep Phase 08's strict rule, so TT-23, TT-28 and UI-17 hold exactly: Phase 08 `not-enough-history` maps to `context_short_history`, `unavailable-input` (a gap in the window) to `context_not_collected` with Phase 08's reason text kept in `reason`. (b) `spread-standardized`, `hedge-ratio`, `corr` and `vol-ratio` use paired bars with `coverage_ok` (`used >= ceil(0.8 × expected)`) and NaN-aware centred reductions (FZ-3; `ddof = 1` on the valid count); below that `window_coverage_below_80pct`. Their golden: at fully covered ends equal to the point function on the full window, at partly covered ends equal to the point function on the paired present values | Equality where the UI spec requires it; FZ-3 where the frozen spec requires it |
| D2-6 | Which returns `corr` and `vol-ratio` use (RC-5) | Frozen 3.4 stands: Phase 08 simple % returns (`bar_returns_pct`). The readout and the twin table state the window, the tier and the return type together, for example "20 d · 1h bars · simple returns", because the same 20-day correlation changes when the tier changes. The Pair page's correlation (log returns, 30 d) can therefore differ from L1b `corr` (20 d default) and is not compared | Frozen text; the windows differ anyway |
| D2-7 | Share membership (RC-8) | `share-above-average` uses today's coin list for every day and states it: `extra` carries `{above, computable, left_out}` per day and the line carries `label_note` "today's coin list", which the L1 legend and the readout print in live mode too, not only in a missing state. Under `asof` the same list is used and the banner adds "the share uses today's coin list". Point-in-time membership needs a stored list history (a separate task) | No hidden survivorship; no new store |
| D2-8 | Window lengths at a tier | `spread-standardized` and `hedge-ratio`: L ∈ {20, 60, 90} days × bars per day of the tier (`tl_z_l`, default 60). `corr` and `vol-ratio`: 20 days (60 option) × bars per day of the tier, on returns. `volume-relative`: always 1d bars (the day's US-dollar volume over the 20 days before), drawn as daily steps at every tier. BTC and share: always 1d, 200 bars | Frozen 3.3, 3.4 |
| D2-9 | "As known on" in this slice | The Timeline gets its own control (a UTC date-time input plus "live"), writing `tl_asof` through `writeAsof`; `readAsof` is the only parser. Every Timeline request passes `asof`; context lines end at the last bar closed at or before `asof`; the banner reads exactly frozen 4.5 (plus D2-7's note on the share series). The section-wide control on other pages is PT-UI-2 (UI-10) | Frozen 4.5 and WP-15; one parser (UI 4.2) |
| D2-10 | The conditions lane (D1b-1) | L1 replaces it. The Timeline's `/conditions` request, `conditionsReadout` and PR 293's retry leave `TimelineSection`; the default L1 series follows Q2 (`pair-ratio` with both legs, else `btc-vs-average`). Context tiles use the 1b loader's error rule (last data kept, dated note) plus one retry after 5 s per tile, as PR 293 did | The lane was a stand-in for L1 |
| D2-11 | Controls before Slice 3 | Plain native controls above L1: series picker (`tl_ctx`) with disabled options stating why, anchor field and "Anchor L1 here (t0 = 100)" in the inspector (event `t0` = last 1h close at or before `effective_at`, frozen 4.4) and in the readout strip (cursor bar close), L1b picker (`tl_l1b`, one channel or "stack" of up to three), `tl_z_l`, `tl_hedge`, `tl_z_fit`, L1 and L1b layer chips in `tl_lanes`. Defaults are left out of the URL. Styling, `Shift+A` and the key map are Slice 3 | TT-18 needs the action now; Slice 3 owns the deck |
| D2-12 | Closed codes (RC-9) | Add only the codes Slice 2 emits to `PAIR_TRADING_CLOSED_CODES`: `context_short_history`, `context_leg_unpriced`, `context_conversion_gap`, `context_not_collected`, `window_coverage_below_80pct`, `bars_not_retained`, `legs_not_chosen`, `zero_variance`. Phrases live in one table in `timeline_context.py` with the frozen 7.4 wording; gaps carry `{start, end, reason_code, phrase}` | Codes arrive with the slice that uses them |
| D2-13 | Tier choice | The client picks the tier from the committed window width (1h ≤ 14 d, 4h ≤ 120 d, 1d beyond; switch coarser at 1.25 × a threshold, finer at 0.8 ×) and sends `tf`. Choosing the tier is display geometry; every value comes from the server | Frozen 3.3; TT-27 |
| D2-15 | Tile cache and client tile keys | Server: the tile cache is its own instance of the `screen.cached` pattern (a guard lock, one lock per key, an `OrderedDict` LRU), bounded to 256 tiles with the 300 s TTL, its token from the bar-store fingerprints of the series read; not the shared 16-entry screen cache. Client: context tiles are keyed by `(tier, tile id, channels, anchor, z_l, hedge, z_fit, asof)`, so a change of `tl_asof` or `z_fit` never shows a stale tile. Each tile request carries the current L1 channel and the current L1b channel(s) even while L1b is hidden, so a layer toggle never requests; changing a picker requests that channel's tiles once | Memory on the owner PC (8 GB, reboots on 13-12-26); concurrent tiles off the event loop |
| D2-14 | Twin table and overview | The context twin table is a closed `<details>` under L1 listing, for the committed window, bar close (UTC), every drawn line's value or its phrase, and β and bar counts where served. The L5 overview draws the L1 series of the loaded tiles with gaps hatched | TT-29, TT-30 |

## Blast radius

**New (api):**
- `api/analytics/pair_trading/timeline_context.py`: pure functions (no I/O) that later slices import: `rolling_spread(a, b, n_bars, hedge, z_fit)` (port of `zcheck.py`), `rolling_corr`, `rolling_vol_ratio`, `rolling_relative`, `rolling_average_distance`, `index_series(r, r_anchor)`; then the tile builder `build_context_tile(channels, tf, tile, anchor, long, short, z_l, hedge, z_fit, asof, now)` that reads bars once per (coin, tf, tile + lookback), applies `asof` (no bar closing after it), and returns `ContextSeriesResponse`; the phrase table; the tile cache keyed by `(channel, legs, tf, tile, anchor-if-used, z_l, hedge, z_fit, asof, fingerprints)` (FZ-2) with fingerprints from the bar store's per-series summaries.
- `api/models/pair_trading/timeline.py` additions: `ContextSeriesResponse` (with `chart_health`, `sources` and `generated_at`, as every page response has them for the freshness guards), `ContextChannel {key, family, unit, axis, reference, lines, extra}`, `ContextLine {key, label, times, values, gaps, state, reason, prov}`, `ContextGap {start, end, reason_code, phrase}`; reserved keys `perp-funding`, `perp-open-interest` listed and refused with 422 "not built".
- Tests: `api/tests/pair_trading/{test_timeline_context.py, test_timeline_context_router.py, test_timeline_time_semantics.py}` (the last extended, if present, for the per-tier bits).

**Changed (api):** `api/routers/pair_trading/timeline.py` (`GET /timeline/context`, off-loop like the others, `Server-Timing`); `api/analytics/pair_trading/timeline_wire.py :: project` (D2-4 bits only); `api/models/pair_trading/timeline.py` (stub flag docs, new models); `api/data/supervisor_adapters.py` (D2-12 codes); `no_verdict.py` and its contract test (the new models, keys and phrases); `api/tests/pair_trading/test_universe_router.py` (its exact set of Pair Trading paths gains `/api/pair-trading/timeline/context`); `api/tests/tooling_guards/test_freshness_coverage_guards.py` only if its router map needs the new route (it already lists `pair_trading/timeline.py`); the timeline seed (`api/scripts/pair_trading_seed/timeline.py`, and `pair.py` or `conditions.py` only if R2 finds the legs or BTC lack bars over the default range).

**New (web):** `web/components/pair-trading/timeline/{TimelineContextLayer.tsx, TimelineCoMovementStrip.tsx, TimelineContextTable.tsx, TimelineContextControls.tsx, tiers.ts, context-tiles.ts}`; `web/lib/types/pair-trading/timeline-context.ts`; tests next to each; `web/e2e/pair-trading-timetable-context.spec.ts` (added to `testMatch`).

**Changed (web):** `TimelineSection.tsx` (tier, context tiles, `asof`, controls, banner; conditions lane removed per D2-10), `Timetable.tsx` (L1 and L1b rows, inside-bar outline), `TimelineBrushMinimap.tsx` (sparkline), `TimelineInspectorDrawer.tsx` ("Anchor L1 here"), `useTileLoader.ts` (`tilesFor`), `stubs.ts` (per-tier bit), `shared/ReadoutStrip.tsx` (L1 and L1b slots, bar-close rule), `web/lib/api/pair-trading/timeline.ts` (`getTimelineContext`, `asof` on every call), `web/lib/types/pair-trading/timeline.ts` (flag bits), `web/app/pair-trading/pair-trading.css` (L1, L1b, gap hatch, inside-bar outline, banner), `web/playwright.config.ts` (`testMatch`), `web/lib/__tests__/freshness-coverage-guard.test.ts` (its list of chart components gains `TimelineContextLayer.tsx` and `TimelineCoMovementStrip.tsx`, each of which mounts `<ChartStatus />` from the tile's `chart_health`, frozen 3.2 rule 5), the timeline E2E and unit tests that read the conditions lane.

**Untouched:** `LegEvidencePanel.tsx`; `web/app/pair-trading/layout.tsx`; `web/lib/pair-trading/{selection.ts, view-params.ts, links.ts}` (imported only); `globals.css`; `api/analytics/pair_trading/{conditions.py, pair.py, anchors.py, co_movement.py, timeline.py, timeline_index.py, timeline_select.py, timeline_supply.py}` (imported only); `api/analytics/cointegration/stats.py`; `/conditions`, `/pair`, `/evidence`; collectors, jobs, store write paths, `sources.json`; `api/pyproject.toml`, `api/uv.lock`, `web/package.json`, `web/pnpm-lock.yaml`; the islands.

Ownership: this slice owns `pair-trading.css` while its PR is open (U 12: one PR at a time for `pair-trading.css`, `layout.tsx` and `LegEvidencePanel.tsx`). The PT-UI-1 follow-up PR stays out of those files.

## Step 0 - RESEARCH checks (in-branch, before Step 1; record each in the report)

| ID | Check | Pass | If it fails |
|---|---|---|---|
| R1 | `zcheck.py` runs on the builder's machine (`uv run --project api python -I F/references/prototypes/zcheck.py`) | `FAILURES: 0` | stop and report |
| R2 | The E2E seed has 1h and 1d US-dollar bars for the timeline seed's legs over the default range plus a 90-day lookback, and 200 1d BTC bars | present | extend the seed (`api/scripts/pair_trading_seed/*`), never an assertion; say so in the report |
| R3 | `pair-ratio` at the default anchor equals `100 × (1 + ratio_change)` of `build_pair(long, short, None, None, …)` on the seed at the last common bar, and the anchor point equals 100 exactly | within 1e-12 relative; anchor point exact | stop and report (D2-1, D2-2 rest on it) |
| R4 | Conditions' `btc_average` (1d) and `share_above` on the seed equal `rolling_average_distance` and the share at the same day end | equal | stop and report (UI-17 rests on it) |
| R5 | FZ-4 on the owner's data copy (`C:\Users\jamir\Documents\step0-copy\cache`, read only, light job): first and last `coingecko-supply` archive dates, days missing between them, coins per day | recorded | record; no stop (the code path is point-in-time, RC-7) |
| R6 | Baseline on `main`: vitest total, E2E pass and fail list, `pytest api/tests/pair_trading` and `api/tests/tooling_guards` | recorded | the exit gate compares against it |

## Ordered steps (TDD: failing test first)

| # | Step | Files | Proves |
|---|---|---|---|
| 1 | Pure numerics: port `rolling_spread` and its checks; `rolling_corr` and `rolling_vol_ratio` on paired simple returns (D2-5 b, D2-6); `rolling_relative` and `rolling_average_distance` mirroring Phase 08 (D2-5 a); `index_series`. Golden tests: `ols_fit` + `std(ddof=1)` for L ∈ {20, 60, 90} × both hedges × both fit timings within 1e-9; stress fixture within 1e-9 of float128 (or `fractions` where float128 is absent); causality (perturb after t); one missing bar gives one null; flat leg gives `zero_variance`; corr, vol-ratio, relative and average distance equal the Phase 08 point functions at sampled ends; flat short legs at constants that are not exact in binary (`ln 1800`, 0.3) give `zero_variance` (scale-invariant test, as `zcheck.py`); leading missing bars of a recent listing give `context_short_history`, not the coverage code; `vol-ratio` is `zero_variance` when either leg is flat (its log axis cannot take 0); a one-bar price hole removes the two simple returns that touch it and never bridges the gap | `timeline_context.py`, `test_timeline_context.py` | TT-20, TT-21, TT-22, TT-23, TT-28 (functions), TT-69, TT-70, TT-71 |
| 2 | Models and codes: `ContextSeriesResponse` and friends; D2-12 codes and phrases; reserved keys; the no-verdict gate over the new models and phrases | models, `supervisor_adapters.py`, `no_verdict.py`, tests | T2-1, T2-2 |
| 3 | Tile builder and cache: anchor per D2-1; reads with lookback; bar-close stamping (`times` = closes); gaps as closed codes; `asof` truncation; cache key with `z_fit` (FZ-2) and fingerprints; overlapping tiles agree | `timeline_context.py`, tests | TT-17, TT-19, TT-24 (server), TT-26 (series half), T2-3, T2-4 |
| 4 | Endpoint `GET /timeline/context?channels&tf&tile&anchor&long&short&z_l&hedge&z_fit&asof` (tile = ISO week `2026-W50`, month `2026-12` or quarter `2026-Q4` per tier; 422 on a mismatch); `Server-Timing`; off the event loop; `chart_health`, `sources`, `generated_at`; the path added to `test_universe_router.py` | router, router test | T2-5, frozen 7.2 |
| 5 | Per-tier `inside_bar` bits (D2-4) | `timeline_wire.py`, model docs, test | TT-25 (server) |
| 6 | Web types and client: `getTimelineContext(q, tile, signal)`, `asof` on `getTimeline`, `getTimelineEvents`, `getTimelineLedger`; stub bits | `web/lib/*` | T2-6 |
| 7 | Tiers and tiles: `tiers.ts` (D2-13 with hysteresis), `context-tiles.ts` (calendar tiles), `useTileLoader` `tilesFor` | web, tests | TT-27, TT-14 still green |
| 8 | L1 and L1b drawing: neutral ink line (leg-changes: long solid, short 6-3 dash), breaks at `null`, hatched gaps with their phrase, nothing after the newest closed bar plus the footer "after <bar close>: scheduled events only", left y axis with unit, no fill and no band; L1b 48 px with one channel or a stack of three at 16 px, references 0 or 1, log axis for ratios; drawn in the SVG world group so gestures stay at zero renders | `TimelineContextLayer.tsx`, `TimelineCoMovementStrip.tsx`, `Timetable.tsx`, CSS | TT-17 (client), TT-10 and TT-12 still green |
| 9 | Readout strip and inside-bar: the strip shows the last bar closed at or before the cursor, L1 and L1b values or their phrase, β and bar count for the spread; an event with the current tier's bit outlines its containing bar on hover, focus or selection with "this bar's close includes prices after the event" | `ReadoutStrip.tsx`, `Timetable.tsx`, tests | TT-24, TT-25 |
| 10 | Controls, anchor and "as known on" (D2-9, D2-11), banner; conditions lane removed (D2-10) | `TimelineContextControls.tsx`, `TimelineSection.tsx`, `TimelineInspectorDrawer.tsx`, tests | TT-18, TT-26 |
| 11 | Twin table and overview sparkline (D2-14) | `TimelineContextTable.tsx`, `TimelineBrushMinimap.tsx`, tests | TT-29, TT-30 |
| 12 | E2E `pair-trading-timetable-context.spec.ts`: default anchor equals the Pair view's anchor; "Anchor L1 here" writes `tl_anchor` and the anchor point reads exactly 100 (D2-2 seam rule); pan and zoom keep the values (read by the twin table); `tl_asof` hides a later-known event and shows the banner; L1 and L1b chips toggle with no request; no verdict word | E2E, `playwright.config.ts` | TT-18, TT-26, T2-7 |
| 13 | Timed check on the owner's data copy, only if ports 8150 and 3150 are free and free memory stays above 1.5 GB: `/timeline/context` warm per tile (≤ 30 ms, `Server-Timing`), cold tile, the largest 1h spread tile; the Timeline renders L1 and L1b | none | frozen 10.6 rows, recorded |

## Acceptance criteria

The frozen rows TT-17 to TT-30 and TT-69 to TT-71 are normative and are not repeated here. Slice rows:

| ID | Criterion | Proven by |
|---|---|---|
| T2-1 | Every new model, key, phrase and rendered string passes the no-verdict gate; no "score", "signal", "strong", "weak", "decoupl", "abnormal" or "edge" anywhere | `test_no_verdict_contract.py`; vitest copy check |
| T2-2 | Every `reason_code` the endpoint can emit is in `PAIR_TRADING_CLOSED_CODES` and has a phrase; no value is 0, NaN or ∞ where a code applies | contract test |
| T2-3 | Switching `z_fit`, `z_l`, `hedge`, `anchor` or `asof` never serves a cached tile of another value (FZ-2) | cache test |
| T2-4 | Under `asof`, no series point closes after `asof`, in every tier and channel | test |
| T2-5 | `/timeline/context` warm ≤ 30 ms per tile on the test fixture; the largest 1h spread tile computes in ≤ 50 ms | timer test (recorded, not a CI gate) |
| T2-6 | Every Timeline request carries `asof` when `tl_asof` is set and none when live | vitest request spy |
| T2-7 | No request on an L1 or L1b layer toggle (the tiles already carry both, D2-15), on pan inside the loaded tiles, or on hover; a picker change requests that channel's tiles once; a tier change requests only that tier's tiles, never stubs | vitest request spy |
| T2-8 | The anchor is the same instant at every tier; an anchor older than 730 days gives `bars_not_retained` on the anchored series only | test |
| T2-9 | `LegEvidencePanel.tsx`, `layout.tsx`, `selection.ts`, `view-params.ts`, `links.ts`, `conditions.py`, `pair.py`, `anchors.py`, `stats.py` and the dependency files have empty diffs | `git diff --exit-code` |
| T2-10 | The Pair page, Screen and Conditions E2E and unit tests pass unchanged | vitest; E2E |
| T2-11 | Gesture and pointer budgets of Slice 1b hold with L1 and L1b mounted (zero lane renders during a gesture or pointer move) | vitest render counter |
| T2-13 | Under `asof`, `month`, `week` and `day` resolve against `asof`, and a custom anchor after `asof` is refused (D2-1) | router test |
| T2-14 | The tile cache holds at most 256 tiles and is safe under 50 concurrent requests for the same and different tiles (one compute per key) | threaded test |
| T2-15 | `share-above-average` shows "today's coin list" in its legend and readout in live mode; `corr` and `vol-ratio` labels name window, tier and return type | vitest |
| T2-12 | `timeline_context.py` functions take arrays and return arrays and codes, with no I/O, so later slices can import them (U "shared code") | import test without a cache root |

## PVL (self-check of this plan against the specs, 14-12-26)

- Every Slice 2 item of frozen 16 maps to a step: anchor-pinned series → 1, 3, 8, 10; tiers and tiles → 3, 4, 7; `spread-standardized` with centred windows and `z_fit` → 1, 3 (FZ-3 in D2-5); L1b incl. `hedge-ratio` → 1, 8; `zero_variance` → 1, 2; bar-close stamping and `inside_bar` → 3, 5, 9; "as known on" → 3, 10 (FZ-4 in RC-7 and R5); twin table and overview → 11.
- Every criterion maps to a test: TT-17 → steps 3 and 8 tests; TT-18 → router test and E2E; TT-19 → R3 and golden; TT-20, TT-21, TT-22, TT-69, TT-70, TT-71 → `test_timeline_context.py`; TT-23 and TT-28 → golden against Phase 08; TT-24 and TT-25 → server tests and vitest; TT-26 → server test and E2E; TT-27 → `tiers.test.ts`; TT-29 and TT-30 → vitest.
- Frozen constraints kept: D-2 (measures only, no band or threshold, no colour by value), zero new collectors, Python computes every number (the tier choice and drawing are geometry), closed codes, no new dependency, live checkout only through `sync-main.ps1`.
- Open items for the owner: none. D2-1 to D2-15 accepted with the review's adjustments (phase-loop row). Before the branch is cut, the newer spec copies (RC-11, FZ-5) are reconciled into this plan.
- Review pass (14-12-26, owner's review): six fixes applied (guard files and `chart_health`; `zcheck.py` flat test and decimal reference; short history on leading gaps; bounded thread-safe tile cache and client tile keys; `asof` anchor rule; anchor seam), plus the step 1 edge cases, T2-7, and T2-13 to T2-15.

## Exit gate

From the checkout root, once after the last edit (record command, result, UTC time and SHA in report heading 6):

```powershell
$env:UV_FROZEN = "1"
uv run --project api python -m pytest api/tests/pair_trading api/tests/tooling_guards -q
# Expected: all passed
uv run --project api python -m pytest api -q -p no:cacheprovider
# Expected: no failure beyond the R6 baseline
cd web; pnpm exec tsc --noEmit
# Expected: no error
pnpm test
# Expected: all passed (R6 total plus the new tests)
pnpm build:islands
# Expected: built, island bundle bytes unchanged
pnpm test:e2e
# Expected: no failure beyond the R6 baseline
cd ..; git diff --exit-code origin/main -- web/components/pair-trading/evidence/LegEvidencePanel.tsx web/app/pair-trading/layout.tsx web/lib/pair-trading/selection.ts web/lib/pair-trading/view-params.ts web/lib/pair-trading/links.ts web/app/globals.css api/analytics/pair_trading/conditions.py api/analytics/pair_trading/pair.py api/analytics/pair_trading/anchors.py api/analytics/cointegration/stats.py web/package.json web/pnpm-lock.yaml api/pyproject.toml api/uv.lock
# Expected: no output
git diff --check origin/main
# Expected: no output
```

## Blockers that would justify BLOCKED

- R1, R3 or R4 fails.
- A golden needs a tolerance looser than the frozen one (1e-9 for z and β).
- Zero lane renders during a gesture cannot hold with L1 mounted without editing a file outside the blast radius.
- Any need for a new dependency.

## Phase loop progress

| Step | State | Evidence |
|---|---|---|
| RESEARCH check | done 14-12-26 (code only) | section "Research check" |
| PLAN | done 14-12-26 | this file |
| PVL | done 14-12-26 | section "PVL" |
| Owner decisions D2-1 to D2-15 | accepted 14-12-26 05:28 Brussels, with the adjustments of the owner's review (D2-1 `asof` rule, D2-2 seam and caveat, D2-6 and D2-7 labels, D2-15 added) | owner's review file `feedback4.md` |
| Step 0 | done 14-12-26; stopped at R2, owner chose "other-legs" | report heading 6 and D-1 |
| Steps 1 to 13 | done 14-12-26, draft PR #298 | report headings 3 to 6 |
| EVL and review | CI green on `074ef013`; local full E2E and the second half of the local pytest gate not run (memory under 1.5 GB); review not started | report headings 6 and 7 |
| Owner preview | not started | |
| Merge and live check | not started | |

## Verification evidence

Filled at EXECUTE (owner PC; detail in the report, heading 6).

| Step | Check | Result | SHA |
|---|---|---|---|
| 0 | R1 `zcheck.py` | FAILURES 0, largest 1h tile 26 ms | `09ec34c7` |
| 0 | R3, R4 golden and BTC equality | relative error 0.0; anchor 100.0; 1h exact | `09ec34c7` |
| 1 to 5 | context pytest files + `test_section_source_failure.py` | 187 passed | `074ef013` |
| 1 to 12 | CI `pytest api/` and web (vitest, tsc, island build) | pass | `074ef013` |
| 6 to 11 | local `pnpm test`, `tsc` | 1,244 passed; no error | `28e4984b` |
| 12 | E2E context + timeline specs | 11 passed | `28e4984b` |
| 13 | data copy timing | warm p95 8.6 ms; 1h spread tile 208 to 218 ms cold | `ff8e0653` |
| exit | frozen-file diff, `git diff --check` | empty, clean | `074ef013` |

## Resume and execution handoff

The builder works from `F/slice-2-context_REF_14-12-26.md` on branch `claude/timetable-v2-slice-2`, which holds this plan, the briefing and `references/prototypes/zcheck.py` on top of `main`.
