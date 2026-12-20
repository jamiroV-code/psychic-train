---
name: spec:pair-trading-timetable-v2
description: "Pair Trading Timetable v2 (FROZEN, revision 2.1): the five-layer timetable as an engineered research instrument. Research analysis and traceability against shipped Phase 07; read model with O(log n) slicing, bounded-span clustering with PAVA placement, two-phase 60 fps gestures, enforced DOM budget, bitemporal and bar-close semantics; anchor-pinned L1 with spread standardisation and an L1b co-movement strip; per-event footprint with selectable alignment, event-aligned view with horizon presets and pair orientation, multi-family spans and deterministic research export. All within D-2, zero new collectors, Python computes every number, closed-code missing data."
date: 10-12-26
metadata:
  type: spec
  feature: pair-trading
  status: FROZEN (revision 2.1, owner 10-12-26 22:05)
---

# Pair Trading Timetable v2: the five-layer timetable (SPEC, revision 2.1, FROZEN)

- **Date:** 10-12-26 (Europe/Brussels). Revision 2.1 applies the owner's targeted fixes and Section 19 decisions of 21:47 (section R). Earlier revisions are kept in `archive/` ([rev 1](archive/pair-trading-timetable-v2_SPEC_10-12-26_rev1.md), [rev 2](archive/pair-trading-timetable-v2_SPEC_10-12-26_rev2.md)).
- **Status:** **FROZEN** 10-12-26 22:05 by the owner: revision 2.1 with the `z_fit` cache-key patch and two RESEARCH/PLAN notes (section R.0). Owner decisions Q1 to Q12 locked (section 19). Changes after this go through a change request. Nothing is built. Not yet in the repo.
- **Source research:** "Pair Trading Phase 07 (Timeline): In-depth UI Research and Plan Supplement" (2026-12-09, Dutch translation, 31 pages). Figures saved next to this file: [`references/research-five-layer-mockup.png`](references/research-five-layer-mockup.png), [`references/research-clustering-benchmark.png`](references/research-clustering-benchmark.png).
- **Code read:** `jamiroV-code/psychic-train`, `main` at `aafcca1c` (10-12-26 16:56, PR #281 Phase 07 closeout). File and line references are from that commit.
- **Placement:** its own project, started after the Pair Trading program (Phases 01 to 09) is merged and closed out (owner, 10-12-26). Proposed repo task folder: `process/features/pair-trading/active/pair-trading-timetable-v2_<dd-mm-yy>/`.
- **Four hard rules that bind every line of this spec** (owner, 21:03): **D-2 data, not verdicts**; **zero new external collectors**; **Python computes every number**; **missing data is a closed reason code, never 0**. Section 15 lists the rest that is kept and what is lifted.

---

## R. Revision history

### R.0 Freeze (owner, 22:05)

Approved as the frozen SPEC: Q1 to Q12, TT-1 to TT-77, Slices 1a and 1b through 7, the point-in-time days-of-volume fix, full-query-range placement and the L2/L3 90-day retention bands.

| # | Item | Where | Status |
|---|---|---|---|
| FZ-1 | `z_fit=same` is the default (matches ADR-4 on the cointegration page); `prior` stays selectable and both are in the export | 5.1, 5.6 | Confirmed; already specified |
| FZ-2 | Patch: `z_fit` added to the context tile cache key, so switching `same` and `prior` can never serve the wrong cached tile | 10.2 | Applied |
| FZ-3 | **Carry into Slice 2 PLAN:** centred `sliding_window_view` moments with NaN-aware reductions (`nanmean` / `nansum` over paired bars, a paired `valid_count ≥ 0.8 × L` per window, `ddof = 1` on the valid count), so an isolated missing bar neither zeroes a window nor spreads NaN across the next L bars | 5.1 | Note for PLAN |
| FZ-4 | **Carry into RESEARCH:** check whether `load_supply(coin, now)` gives point-in-time circulating supply for `asof`. If it holds only current supply, historical `size_pct` under `asof` gets a closed reason code, never today's figure. Pre-check at freeze: it takes the newest archived `coingecko-supply` snapshot dated on or before `now` (`unlock_measures.py:152`) and returns `unavailable-input` "no archived supply snapshot" before the first one (`:158`), so it looks point-in-time within the archive. RESEARCH confirms the archive's first date and coverage on owner data | 4.5, 5.3.1 | Note for RESEARCH |
| FZ-5 | Sync 14-12-26 with quant Step 1 r5 (owner standing rule: Pair Trading changes keep the quant specs in step): a bar's lakehouse event time is its open, and the export leaves the knowledge time, quality flag and source version to the ingest run | 4.6, Appendix A, Appendix D | Applied |

### R.1 Revision 2.1 (owner, 21:47): lock-ready fixes and decisions

| # | Request | Where | Result |
|---|---|---|---|
| R21-1 | Restore `change_pre_24h` | 5.3 | Added next to `change_pre_7d`. With Q10 the footprint has six horizons: [−7 d, 0], [−24 h, 0], [0, +24 h], [0, +72 h], [0, +7 d], [0, +14 d]. |
| R21-2 | Alignment on effective, known or announced time | 4.3, 4.4, 5.3, 5.4 | `align_by`. `announced_at` already exists on every `EventRecord` (`headlines.py:129`, `governance.py:147`, `supply.py:232`), so no new field. Found while specifying: an unlock's `known_at` is an archive day with no time, so it now means the end of that day (conservative), and the look-ahead exclusion is measured against the chosen instant (`known_after_alignment`). |
| R21-3 | Pair orientation, day-precision filter, horizon presets | 5.4 | `orient` = `long_minus_short` (default) or `event_leg_minus_other`, also applied to the ledger's pair footprint columns so sorting matches the view. Presets [−24 h, +72 h] and [−7 d, +14 d] at 1 h, [−14 d, +30 d] at 4 h. Day-precision events excluded by default in the two 1 h presets, counted. |
| R21-4 | Audit `unlock_days_of_adv` for look-ahead | 5.3.1 | **Look-ahead confirmed.** Phase 06 loads one price input per coin at `now` and applies it to every event (`supply.py:122, 140`; `unlock_measures.py:181-182`), so a past unlock gets today's price and today's 30-day volume. The timetable calls the same Phase 06 functions with the price date set to the last UTC day completed at t0. Phase 06's Supply tab has the same issue; listed as a follow-up (20). |
| R21-5 | `headlines_not_retained` and `zero_variance` codes | 3.5, 3.6, 5.1, 5.2, 7.4 | The band applies to L3 too: governance votes are read from the headline store's protocol lane (`governance.py:137`), which drops items first seen more than 90 days ago (`headline_store.py:18, 188-194`). `zero_variance` also covers correlation: Phase 08's point function returns NaN on a flat leg (`conditions.py:146`), and only its caller filters flat coins (`:396`). |
| R21-6 | PAVA without viewport bounds; cross-level merging; re-run | 9.4, `pava_proto.py` | Bounds removed; neighbouring points at different radius levels now merge; radius ceiling 60 px (proof updated, 90 px dropped). 10,000 rows, 3.53 M points: 0 overlaps, max displacement 14.99 px, at most 3 rounds, 40 px the largest radius used. **New finding:** a layout over the 3W loaded range is not pan-stable. When the next tile loaded, visible targets changed in 16 % of dense uniform rows (bursty 1.6 %, chains 0 %), by up to 14 px. The layout domain is now the full query range (stubs are light), so tile loads never move a target. |
| R21-7 | Centred window moments; β timing; `hedge-ratio` channel | 5.1, 5.2, 3.4 | Stress fixture (2 years of 1 h bars, spread sd 1e-4, 90-day window) against an extended-precision reference: z error 7.7e-4 with raw prefix sums, 1.1e-5 with revision 2's de-meaned prefix sums (would fail the 1e-9 golden), 9.8e-12 with centred windows; 6.9 ms for the largest tile. `z_fit` = `same` (β, mean and sd from the window ending at t, the site's ADR-4 convention) or `prior` (window ending at t − 1). |
| R21-8 | Lock-free reads, overscan at commit, CSS units | 10.2, 10.4, 10.5 | Immutable `IndexSnapshot` published by one reference swap; overscan sized at commit to the DOM budget; `--x` and `--tx` in px, `--k` unitless, all registered with `@property`. |
| R21-9 | Slice 5 / Slice 6 dependency | 16, 17 | TT-48 moved to Slice 6; new TT-73 keeps date, coin and kind sorting in Slice 5. |
| R21-10 | Owner decisions Q1 to Q12 | 19 | Locked; Q10 modified (1 h-native horizons, no +30 d in footprints). |

Acceptance criteria keep their IDs across revisions; the eleven new ones are TT-67 to TT-77, listed under their slices.

### R.2 Revision 2 (owner, 21:03)

The owner asked for six fixes to the draft itself, a quantitative research layer, and a new slice plan. Each request, where it lands, and any change made while specifying it:

| # | Request | Where | Notes from specifying it |
|---|---|---|---|
| R2-1 | Decouple the L1 anchor from the viewport; add "Anchor L1 here (t0 = 100)" | 3.3, 4.1, 7.1 | Default anchor is the section's default (`month`, `anchors.DEFAULT_ANCHOR`), so L1 equals the Pair chart by default and pans never move the curve. Rebasing stays in Python (invariant 2): a new anchor is one request, not a client calculation. |
| R2-2 | Replace the merge pass with bounded-span clustering plus O(n) PAVA placement, 1 px leader ticks and a hard displacement cap | 9.4 | Prototyped for this spec: 10,000 random rows (1.08 M points), 0 overlaps, max displacement 15 px = the cap, at most 3 coarsening rounds. Coarsening re-clusters only the violating PAVA block at the next bounded radius (never adjacency merging), with a proof of termination. Clustering runs over the whole row at each zoom, so panning is a pure transform and clusters never flicker (superseded in part by R21-6). |
| R2-3 | Fix warm latency at the root: pre-indexed, time-sorted read model, bisect slicing, ≤ 50 ms server compute | 10.1-10.3 | Partitioned by input file (the headline store is monthly JSON files), so a collector write reloads one partition, not the index. A profiling step at RESEARCH confirms where today's 1.6-2.4 s goes before the build. |
| R2-4 | Two-phase 60 fps gesture pipeline; debounced `replaceState`; binary-search crosshair | 9.1, 10.5 | Marks are positioned by CSS custom properties (`--k`, `--tx`), so a zoom preview frame writes two variables and one SVG matrix: zero React renders, no layout. |
| R2-5 | Make the ≤ 2,000 DOM node budget enforceable | 10.4, 10.6 | Horizontal bisect culling, vertical row virtualisation, columnar stubs on `/timeline`, lazy detail, server-paged ledger. A dev assertion counts mark nodes after every commit. |
| R2-6 | Bitemporal and bar-close semantics | 4 | `effective_at` and `known_at` on every event (unlock revisions dated by the archive day first seen), bar-close stamping, an `inside_bar` flag, and an "as known on" mode. The export maps them to the quant lakehouse's `event_ts_utc` and `knowledge_ts_utc` (Step 1 spec). |
| R2-7 | `spread-zscore`, rolling OLS hedge ratio, L1b strip (correlation, volatility ratio, volume impulse), extensible for perp funding and OI | 5.1, 5.2, 7.2 | **Renamed** `spread-standardized`: the no-verdict gate bans the substring "score" in field names and values (`no_verdict.py:27`, `FIELD_WORDS`), so "zscore" would fail CI. Hedge ratio reuses the cointegration page's closed-form `ols_fit` (`api/analytics/cointegration/stats.py`); an O(n) rolling-moment version was checked against it (max difference 7.3e-11). L1b reuses Phase 08's `mean_pair_correlation`, `volatility`, `relative_to_lookback`. |
| R2-8 | Per-event quantitative footprint and sortable ledger columns | 5.3, 7.3 | Days of 30d ADV already exists as Phase 06's `usd_vs_average_daily_volume` (30-day window, `unlock_measures.py:23, 109`) and is reused, not recomputed (superseded by R21-4: reused, but computed point-in-time). UI names avoid evaluative words: "abnormal volatility multiple" is shown as "spread volatility, first 24 h ÷ prior 20 days"; "pre-event drift" as "change over [−7 d, 0]". |
| R2-9 | Event-aligned superposition | 5.4, 7.4 | Descriptive only: paths, median, 25th-75th percentile band, exact n and missing per offset. No significance test, fitted line or extrapolation (inference belongs to the quant platform's Step 6 validation). Statistics hidden below n = 5, stated. |
| R2-10 | Confluence markers and deterministic export | 5.5, 5.6, 7.5 | Export is byte-deterministic (golden hash tests) and look-ahead-safe with `as_of`. Parquet is built in memory through a new `cache.py` helper, because the guard bans raw `.to_parquet(` outside `cache.py` (`test_freshness_coverage_guards.py:264-268`). |
| R2-11 | Re-slice: Slice 1 architecture, Slice 2 L1 + L1b, a late quant slice | 16 | Seven slices; Slice 1 ships as two PRs (1a server, 1b client). |

---

## 0. TL;DR

1. **Most of the research already shipped** in Phase 07 (PR #279 `8d275deb`, latency fix PR #282 `5c971d66`, owner preview "works" 10-12-26). Of 31 traced items, 11 shipped as specified, 11 partly or differently, 7 not built, 1 not needed, 1 not possible from stored data (section 2).
2. **The five-layer timetable is the frame:** L1 Context, L2 Headlines, L3 Governance, L4 Supply, L5 Overview, with a control deck above and a readout deck below (section 3). v2 adds **L1b**, a 48 px co-movement strip under L1.
3. **Engineering (Slice 1):** an in-memory, partitioned, time-sorted read model sliced by bisect (≤ 50 ms server compute for any window), columnar stubs with lazy detail, bounded-span clustering with PAVA placement over the full query range (no overlap, displacement ≤ 15 px, panning never moves a mark), a two-phase gesture pipeline (zero React renders while gesturing), and an enforced 2,000-node DOM budget.
4. **Time done right:** every series point sits at its bar close; every event has `effective_at` and `known_at`; an "as known on" mode shows only what was known at a date (section 4).
5. **Quant research layer, D-2 compliant:** anchor-pinned pair ratio, standardised log spread (20/60/90 d, optional rolling hedge ratio), L1b correlation, volatility ratio and relative volume; a per-event footprint (changes from 7 days before to 14 days after, volatility ratio, correlation change, relative volume, point-in-time unlock days of volume), aligned on effective, known or announced time; an event-aligned view with three horizon presets, pair orientation, median and quartile band; multi-family spans; and a deterministic JSON/CSV/Parquet export for offline backtests (section 5).
6. **Delivery:** seven slices (1a, 1b, then 2 to 7), 77 acceptance criteria, owner decisions Q1 to Q12 locked (section 19).

---

## 1. The research, analysed

### 1.1 What it argues

A read-only composition layer on one UTC axis over four local streams (headlines and announcements, Snapshot governance, supply events, market conditions), zero new calls. Architecture: a synchronised context chart, native SVG swim lanes (D3 scales), a brush minimap, anchor-bounded 1D clustering and sweep-line interval packing, and a linked keyboard-accessible event table as accessible twin and test oracle. Grounded in six libraries (Visx, Lightweight Charts v5, @gravity-ui/timeline, ECharts, uPlot, vis-timeline/react-chrono) and five reference products (Grafana shared crosshair and annotations, Perfetto and Jaeger, Tokenomist, TradingView marks and calendar, OpenStatus data-table-filters). Rules for neutral colour, missing data (Song and Szafir, IEEE VIS 2018), WCAG 2.2, a per-run burst audit and a TDD plan supplement.

### 1.2 The five-layer timetable

The mockup (`references/research-five-layer-mockup.png`; Dutch labels in Appendix B):

| Layer | Mockup label | Shows |
|---|---|---|
| L1 | Conditions | A continuous line with a hatched "Geen dekking" (no coverage) band and a `ChartStatus` chip |
| L2 | Headlines | Dots with a "4" cluster badge |
| L3 | Governance | Vote periods as rounded bars, packed into two sub-rows |
| L4 | Supply | Diamonds on stems labelled "Cliff" |
| L5 | Overzicht (overview) | The L1 line over the whole range with a two-handle window |

A control deck sits above (Asset A / Asset B / Pair, 30D/90D/180D, ‹ › − + Reset), a readout deck below (selected event, event list), a dashed "Gepland" (scheduled) line on the right, a crosshair across all layers, and one "Data provided by CoinGecko". The research text also calls its interaction stack (context chart, lanes, minimap, inspector, ledger) a five-layer structure; this spec builds both readings.

### 1.3 Kept from the research

SVG over canvas at these volumes; separate lanes instead of Lightweight Charts markers (which silently drop markers whose time is not a bar time); anchor-bounded clustering instead of single linkage; missing data as a named fact; a shared crosshair with a fixed readout; scroll pass-through; zero new calls.

### 1.4 Wrong or unknowable in the research

| # | Claim | Finding | Consequence |
|---|---|---|---|
| E-1 | Repo unreadable; repo facts `[unverified]` | Readable; Phase 07 PVL checked each item (RA-a to RA-p) | Cite code, not assumptions |
| E-2 | Palette verified on `#FAF8F5`/`#12151C` | Real plot grounds are `#fffdf8` and `#1d1b18` (`globals.css:89, 173`); leg inks exist (`--pt-ink-long` = `--series-1`, `--pt-ink-short` = `--series-7`) | Existing tokens, recomputed contrast (8.2) |
| E-3 | Violet for "both legs" | Long blue vs violet under deuteranopia: 0.115 (Paper), 0.044 (Dusk), below the research's own 0.25 | Both legs coded by a double ring |
| E-4 | Lane tints plus leg colours | Colour would encode two variables; the green token reads as "good" | Colour encodes the leg only |
| E-5 | Asset B as a striped line | Mark outline already encodes date basis | Leg coded on the row edge bar |
| E-6 | Badge spacing "aligns with 24 px" | Radius 26 px < target 28 px, badges at the member mean, no separation (DF-1) | 9.4 |
| E-7 | 0.317 ms per frame | Python benchmark, not browser | Browser budgets (10.6) |
| E-8 | "labella.js recommended"; "Perfect UI" | Translation artefacts (redundant; Perfetto) | Noted |
| E-9 | CR-P07-2 envelope | Conflicted with frozen `EventRecord`; reconciled in Phase 07 | Extend shipped shapes |
| E-10 | Snapshot choices and quorum | 05b stores metadata only (RA-f) | Deferred (track T-3) |
| E-11 | Visx | Not installed; owner chose React SVG + `d3-scale` | No new runtime package |

---

## 2. What Phase 07 shipped, traced against the research

### 2.1 Where it lives

| Part | Path at `aafcca1c` |
|---|---|
| View | `web/app/pair-trading/timeline/page.tsx` -> `TimelineSection` |
| Components | `web/components/pair-trading/timeline/{TimelineSection.tsx (255 lines), TimelineSwimlanesSvg.tsx (421), TimelineBrushMinimap.tsx (67), TimelineInspectorDrawer.tsx (112), TimelineEventLedger.tsx (77), layout.ts (252), types.ts (112)}` |
| Pair page strip | `LegEvidencePanel.tsx:158` (`TimelineSwimlanesSvg compact`) |
| API | `GET /api/pair-trading/timeline?start&end&long&short&narr&kinds`, `GET /api/pair-trading/evidence?long&short` |
| Composition | `api/analytics/pair_trading/timeline.py :: compose` |
| Tests at merge | pytest 1732 / 1 skipped; vitest 1037; E2E 53 (6 timeline tests) |
| Live speed after PR #282 | `/timeline` first 6.1 s, warm 1.6-2.4 s; view visible after 2.8 s |

### 2.2 Traceability matrix

| # | Research item | Status | Evidence | v2 |
|---|---|---|---|---|
| R-1 | Composite endpoint, zero new calls | Built | `/timeline`, `/evidence` | Extended |
| R-2 | Context chart, continuous with real breaks | **Deviated** | One readout of today's Phase 08 numbers; rest "not covered: no history carried" (PVL7-7) | WP-1 |
| R-3 | SVG lanes, sub-row per coin, legs pinned | Built | `buildLanes` | Kept |
| R-4 | Brush with handles | Partial | Click, drag-move, arrows; no handles, no draw, no line | WP-5 |
| R-5 | Anchor-bounded clustering | Partial | `layout.ts:84-99`; DF-1 | WP-0 |
| R-6 | Sweep-line packing | Built | `packIntervals` (2 px; research 4 px) | 4 px |
| R-7 | Shared crosshair with readout | Partial | Line and date only (`TimelineSwimlanesSvg.tsx:325-328`) | WP-2 |
| R-8 | Two-track state, rAF | Not built | `setCross` per move | WP-2 |
| R-9 | Scroll pass-through, swipe pan, pinch zoom | Not built | No wheel or touch handler | WP-3 |
| R-10 | Single-click alternatives (2.5.7) | Built | Presets, ‹ › + − Reset | Kept |
| R-11 | Inspector, Escape, focus return | Built | `TimelineInspectorDrawer.tsx` | Extended |
| R-12 | Linked table | Partial | Whole range, no facets or sort | WP-6 |
| R-13 | URL state | Built | `tl_from`, `tl_to`, `tl_lanes` | Extended |
| R-14 | Roving tabindex, Up/Down lanes, zoom keys | Partial | Up/Down = Left/Right (`:309`) | WP-3 |
| R-15 | Polite status region | Not built | none | WP-3 |
| R-16 | Reduced motion | Built | `pair-trading.css:935` | Kept |
| R-17 | Hatched gap with code | Partial | Dashed line on a flat band (`:703-718`) | WP-4 |
| R-18 | Double-coded palette | Deviated | One neutral ink | WP-4 (revised) |
| R-19 | Cliff stems, linear bars | Partial | `step-change` has no band | WP-7 |
| R-20 | Scheduled projection lines | Not built | Today rule only | WP-8 |
| R-21 | Asset A / B / Pair scope | Not built | Lane chips only | WP-9 |
| R-22 | Timeline on the Pair page | Deviated | Owner Q7: separate view | WP-11 |
| R-23 | Canvas fallback | Not needed | Low volumes | DOM budget |
| R-24 | axe in Playwright | Not built | Declined Q10 | WP-14 |
| R-25 | One CoinGecko attribution | Built | `layout.tsx` | Kept |
| R-26 | `ChartStatus`, `chart_health` | Built | `TimelineSection.tsx` | Per layer |
| R-27 | Presets 7D-All | Built | `PRESETS` | + 1Y |
| R-28 | Dusk on the plot | Built | EVL fix | Kept |
| R-29 | Snapshot choices, quorum | Not available | E-10 | Deferred |
| R-30 | Headlines and announcements lane | Partial | Only the exchange lane of five stored lanes (`headlines.py:22-30, 112-133`) | WP-10 |
| R-31 | Compact viewports | Not built | No responsive rule | WP-12 |

Tally: Built 11; Partial 8; Deviated 3; Not built 7; not needed 1; not available 1.

### 2.3 Defects in the shipped code

| ID | Severity | Where | What happens | Fixed by |
|---|---|---|---|---|
| DF-1 | Medium | `layout.ts:84-99`, `TimelineSwimlanesSvg.tsx:134-137` | 26 px radius, 28 px targets at the member mean, no separation: targets can overlap | 9.4 (Slice 1b) |
| DF-2 | Medium | `TimelineSwimlanesSvg.tsx:325-328` | Crosshair is React state: every pointer move re-renders every mark | 10.5 (Slice 1b) |
| DF-3 | Medium | `:317-319`, used per mark at `:218` | `who(ev)` scans all events per mark: O(n²) per render | Row label on the placed mark (Slice 1b) |
| DF-4 | Low | `:309` | Up/Down move along the flat list; no way between lanes | 9.2 (Slice 3) |
| DF-5 | Low | `TimelineSection.tsx` ledger | Ledger lists the whole range | 7.3, 10.4 (Slices 1a, 5) |
| DF-6 | Low | fetch keyed on `kindsKey` | A lane toggle refetches (1.6-2.4 s) | 10.3 (Slice 1b) |

### 2.4 Defects in the revision 1 draft (fixed in this revision)

| ID | Draft text | Problem | Revision 2 |
|---|---|---|---|
| DD-1 | `pair-ratio` rebased at the window start | Every pan or zoom moves the curve and busts the cache | Pinned anchor (3.3, 4.1) |
| DD-2 | DF-1 fixed by a left-to-right merge pass | Adjacency merging re-introduces chaining | Bounded-span clustering + PAVA + cap (9.4) |
| DD-3 | Query-keyed 64-entry LRU for latency | Every new window misses; does not fix the per-request store reads | Partitioned read model, bisect slices (10.1) |
| DD-4 | Crosshair by rAF only | Pan and zoom still re-rendered React on every wheel event | Two-phase gesture pipeline (10.5) |
| DD-5 | "≤ 2,000 nodes" as a test only | No mechanism enforced it | Culling, virtualisation, stubs, paging (10.4) |
| DD-6 | No time semantics | Coarse bars and late-known events create look-ahead illusions | Section 4 |

---

## 3. The five-layer timetable

### 3.1 Anatomy

```
┌ CONTROL DECK ──────────────────────────────────────────────────────────────────────────────┐
│ Scope [All | Legs | Long | Short]  [7D 30D 90D 180D 1Y All]  [‹ › + − Reset]  [Event view] [?] │
│ L1 [Pair ratio ▾] anchor 2026-12-01 [Anchor here]  L1b [corr ▾]  Layers [L1][L1b][L2][L3][L4]   │
│ As known on [ live ▾ ]   Spans ±[48] h   [Export ▾]                       filters on · reset   │
├ READOUT STRIP (fixed, rAF-updated) ────────────────────────────────────────────────────────────┤
│ bar close 2026-11-03 16:00 · ratio 104.2 · z(60d) −1.3 · corr(20d) 0.71 · L2 listing ARB · L4 — │
├──────────────┬────────────────────────────────────────────────────────────────┬───────────────┤
│ L1 Context   │ ~~~~/\~~~ ░░ not collected 11-29 to 12-06 ░░ ~~~\__~~           ┆today ┊sched. │
│ L1b co-move  │ ▁▂▃▅▆▇▆▅▃▂▁▂▃ (48 px)                                           ┆      ┊       │
├──────────────┼────────────────────────────────────────────────────────────────┼───────────────┤
│ L2 Headlines │ ▌ARB  ●  ●   (4)  ⬡   ● ●  [══ 3 families within 48 h ══]  ■     ┆      ┊       │
│ L3 Governance│ ▌ARB  ▬▬▬▬▬▬▬▬     ▬▬▬▬▬▬▬▬▬▬▬▬                                ┆      ┊       │
│ L4 Supply    │ ▌ARB      ◆         ◆═══ 1.2M tokens/yr (stated) ═══════════════┆══════┊◆      │
├──────────────┼────────────────────────────────────────────────────────────────┴───────────────┤
│ L5 Overview  │ ▁▂▃▅▆▅▃▂▁░░▂[▓▓▓▓▓▓ window ▓▓▓▓▓▓]▂▃▅▆▅▃   | | ||| |                          │
├──────────────┴────────────────────────────────────────────────────────────────────────────────┤
│ INSPECTOR (detail + footprint)                     │ LEDGER (server-paged, sortable, faceted)  │
└────────────────────────────────────────────────────────────────────────────────────────────────┘
```

`▌` is the leg edge bar; `┆` today; `┊` a scheduled line. "Event view" swaps L1-L4 for the event-aligned view (7.4).

### 3.2 Rules shared by all layers

1. One `scaleUtc` axis for every layer; crosshair, today and scheduled lines cross all.
2. One label column: 168 px (112 compact, 64 under 768 px).
3. Python computes every figure, count, state, rebased value, statistic and list; the web computes display geometry only (positions, clustering, PAVA, culling, path breaks).
4. Every empty stretch has a phrase from a closed code; never 0 or blank.
5. Each layer has a `ChartStatus` chip; one failed source marks only its layer.
6. Each layer can be hidden (no refetch); L5 and the readout strip are always shown.

### 3.3 L1 Context: anchor-pinned series

| Key | Drawn | Computed by | Unit, reference | Default when |
|---|---|---|---|---|
| `pair-ratio` | `100 × R_t / R_anchor`, `R = P_long / P_short` (USD, Phase 04 inner join) | New `ratio_index` in `timeline_context.py` on the same `bar_store.read_usd_bars_many` read and join rule as `pair.build_pair`; for `t ≥ anchor` equal to `100 × (1 + ratio_change)` (golden test) | Index; 100 | Both legs chosen |
| `leg-changes` | `100 × (P_t / P_anchor − 1)` per leg | Same read | %; 0 | Picked |
| `spread-standardized` | z of the log spread, window L, optional rolling hedge ratio (5.1) | 5.1 | z units; 0 | Picked |
| `btc-vs-average` | BTC distance from its own 200-bar 1d average | Phase 08 `average_distance` per day end | %; 0 | No legs |
| `share-above-average` | Share of universe coins above own 200-bar average | Phase 08 `share_above` per day end | % of coins (counts stated) | Picked |

**Anchor rules.**
- Default anchor: the section default `month` (`anchors.DEFAULT_ANCHOR`, first day of the current month 00:00 UTC), so the timetable and the Pair chart agree without any setting.
- The anchor changes only by "Anchor L1 here (t0 = 100)" (on any time via the L1 context menu or Shift+A, or on any event in the inspector, which anchors at the event's `t0`, 4.4) or by URL `tl_anchor` (custom instant, rounded up to the bar grid by `anchors.resolve_anchor`, the `selection.ts` form).
- Pan and zoom never change the anchor, the values, or the cache key. Bars before the anchor are drawn too (index below or above 100 relative to the anchor bar).
- `spread-standardized`, `btc-vs-average` and `share-above-average` do not depend on the anchor at all.

**Interval tiers.** 1h for windows up to 14 days, 4h up to 120 days, 1d beyond; hysteresis (switch coarser at 1.25 × a threshold, finer at 0.8 ×) so a zoom near a threshold does not flap. BTC and share are always 1d. Point counts stay under `anchors.MAX_POINTS` (2,000) per tile.

**Encoding.** Neutral ink line (`leg-changes`: long ink solid, short ink 6-3 dash). Real breaks at `null`. Hatched gap bands with the closed-code phrase. After the newest closed bar: nothing drawn; footer "after <bar close>: scheduled events only". No fill above or below the reference. Left y axis with unit.

### 3.4 L1b co-movement strip (48 px, toggleable)

The owner called it a regime sub-strip. It is named "co-movement" in the UI because it shows measures only, never a classified state, and the site's `/regime` page has an open verdict-wording audit (`north-star.md`). One channel at a time (picker) or up to three chosen channels stacked at 16 px ("stack").

| Channel | Definition | Reuse |
|---|---|---|
| `corr` | Pearson correlation of the legs' simple bar returns over the trailing window (20 d default; 60 d option) | Phase 08 `mean_pair_correlation([r_long, r_short])` |
| `vol-ratio` | `volatility(r_long) ÷ volatility(r_short)`, sample sd (`n − 1`), trailing 20 d; log y axis | Phase 08 `volatility` |
| `volume-relative` | Per leg: the day's USD volume over the mean of the 20 days before (two lines, leg inks); log y axis | Phase 08 `relative_to_lookback(values, 20)` (`LOOKBACK = 20`) |
| `hedge-ratio` | β_t of the rolling OLS of ln long on ln short over the L1 spread window L (5.1, `same` timing: the window ending at t) | `cointegration.stats.ols_fit` definition, centred windows (5.1) |

References: 0 for `corr`, 1 for the ratios and for `hedge-ratio` (the unit hedge). Flat windows are `zero_variance` (5.2). No shaded bands, no threshold lines, no words like "decoupled" (the gate bans `decoupl`, `decorrelat`, `strong`, `weak`; `no_verdict.py:106`).

### 3.5 L2 Headlines

All five stored lanes (`headlines.LANE_SOURCES`), read by new producers in `headlines.py`, no collector change:

| Sub-band | Kinds and shapes |
|---|---|
| Market-wide | `market-wide` exchange notice: tick with triangle cap (as now); `official-notice` (SEC, Fed, CFTC, BLS, ECB): tick with round cap |
| Coins | `listing` circle, `delisting` square (as now); `news` (GDELT, rekt.news): 10 px dot; `protocol-release`: hexagon; `security-advisory`: ring; `service-incident`: bar over `starts_at`..`ends_at` (open end arrow) |

News is drawn for the pinned legs only unless "news for all coins" is on. Items with `pair_scope = both-legs` get the double ring on both leg rows and appear once in the ledger. Titles are source text.

**Retention band (Q8).** The headline store drops items first seen more than 90 days ago (`headline_store.py:18, 188-194`). With the 731-day range, L2 draws a hatched band from the range start to the cutoff (now − 90 days) with the phrase of `headlines_not_retained`; items still stored inside it (first seen later) draw over it. Counts and the event-view header state the cutoff.

### 3.6 L3 Governance

As shipped, plus scheduled lines for future vote ends, the published state word in labels, 4 px packing gap. Coverage is the three mapped spaces; widening is track T-2. Votes are read from the same headline store (protocol lane, `governance.py:137`), so L3 draws the same `headlines_not_retained` band.

### 3.7 L4 Supply

As shipped, plus cliff stems under one-off diamonds, emission bands for `step-change` unlocks (from the step to the next step or an open end, labelled with `tokens_per_year` as stated; server field `emission_segments`), scheduled lines for the legs' next unlocks, and treasury or relock flags as text.

### 3.8 L5 Overview

40 px; the L1 series over the whole loaded range with gaps hatched; event density ticks (leg inks for legs); brush with two 24 px handles: drag body to move, handle to resize, drag on empty space to draw, click to centre, double-click to reset; keys Left/Right move, Shift+arrows resize right edge, Alt+arrows resize left edge, Home/End.

### 3.9 Cross-layer elements

- **Crosshair:** snaps to the last closed L1 bar at or before the pointer time (4.2).
- **Today rule:** as now.
- **Scheduled lines:** future scheduled items of the pinned legs, at most 8 in view, "+N scheduled" beyond; label "scheduled · unlock · ARB · 2026-12-16"; **never a countdown**.
- **Multi-family spans** (5.5): a thin neutral bracket under the sub-row, "3 families within 48 h".

### 3.10 Control and readout decks

Control deck: scope (`tl_scope`), presets incl. 1Y, ‹ › + − Reset, L1 picker (`tl_ctx`) with disabled options stating why, anchor control (`tl_anchor`), L1b picker (`tl_l1b`), layer chips (`tl_lanes`), news chip (`tl_news`), "as known on" (`tl_asof`), span window (`tl_span_h`), Event view toggle (`tl_mode=study`) with its preset (`tl_study_h`), alignment (`tl_align`) and orientation (`tl_orient`), L1 fit timing (`tl_z_fit`), Export menu, "?" key list, filled "filters on" marker with one-click reset.

Readout strip: bar close time, L1 and L1b values or gap phrase, nearest event per layer within 12 px; with no pointer, the selected event's summary or the window summary. Updated by `textContent` writes in rAF, never by React (10.5).

Inspector: detail (fetched lazily), footprint (5.3), "Anchor L1 here", "centre here", "show in ledger", revisions with their known dates, the scheduled list, and the named empty state "No event selected. Choose a mark or a ledger row."

Ledger: server-paged, sortable, faceted (7.3).

---

## 4. Time semantics

### 4.1 Bar-close stamping

- Every series value is stamped at its **bar close** `ts_close_utc = ts_open_utc + Δ` (Phase 04 already stamps `RatioSeries.times[i]` at the close of grid bar `i − 1`, `pair.py` docstring). A value is known no earlier than its close.
- The crosshair readout shows the last bar whose close is at or before the pointer time; it never shows a bar that closes after it.
- The L1 path draws each point at its close. A tooltip-free note in the "?" list explains: "each point is the close of its bar".

### 4.2 Events inside coarse bars

When an event's `effective_at` falls strictly inside an L1 bar (`ts_open < effective_at < ts_close`) at the current tier, its stub carries `inside_bar = true`. On hover, focus or selection, the containing bar is outlined on L1 with the phrase "this bar's close includes prices after the event". Footprints (5.3) always use 1h bars, so this flag never affects a footprint number.

### 4.3 Effective time and known time

Every event carries three instants. `known_at` is never earlier than the site could have known.

| Kind | `effective_at` | `known_at` | `announced_at` |
|---|---|---|---|
| listing, delisting, market-wide, official-notice, news, protocol-release, security-advisory | `scheduled_for` when the venue gives a structured date, else `published_at` | `first_seen_at` (the collector's first sight) | `published_at` |
| service-incident | `starts_at` | `first_seen_at` | `published_at` |
| governance-vote | `start` (period to `end`) | `first_seen_at` of the stored item | `published_at` (`governance.py:147`) |
| unlock | the schedule date (`date`, with `date_precision`) | the end of the archive day of the first snapshot containing the event (`schedule_recorded_on` + 1 day, 00:00 UTC, precision day), because the archive stores a day and no time; for events dated before the archive began, `reconstructed_from` and the flag `known_after_event` | `source_published_on` (day precision) when stated, else none |
| unlock revision | the revised value's date | the end of the archive day the change was first seen (`unlock_revisions.py`: "a change found across a gap is dated on the later archive day") | none |

`announced_at` already exists on every `EventRecord` (`headlines.py:129`, `governance.py:147`, `supply.py:232`); v2 only uses it. `publish_lag_s = known_at − announced_at` is shown in the inspector where both exist. `known_after_event = known_at > effective_at` is a flag, not a missing state. Confirm at RESEARCH whether the supply archive records a write time; if it does, `known_at` uses it instead of the end of the day.

### 4.4 Event alignment instant `t0` and `align_by`

- `align_by` (`tl_align`; API `align_by`) chooses the instant an event is aligned on: `effective_at` (default), `known_at` or `announced_at`. Listings and delistings set `effective_at = scheduled_for` (trading start), so their announcement reaction sits days before `t0` unless the view aligns on `known_at` or `announced_at`.
- `t0` is the close of the last **1h** bar that closed at or before the chosen instant. The price at `t0` was knowable at that instant, so pre and post windows are causal.
- Precision follows the chosen instant: an exact time aligns to the hour (`alignment = "hour"`); a date aligns at 00:00 UTC of its day (`"day-open"`); a day-precision `known_at` is already the end of its day (`"day-end"`). Month and quarter precision get no `t0` (`date_not_precise_enough`). An event without the chosen instant (most often no `announced_at`) gets `instant_not_stated`.
- `known_after_alignment = known_at > chosen instant` (always false for `align_by = known_at`). The event view excludes these by default (5.4).
- Every footprint and study response echoes `align_by`, and each event row carries its `alignment`.

### 4.5 "As known on" mode

`tl_asof=<ISO instant>` (control deck "As known on"):

- events with `known_at > asof` are hidden;
- unlock values are shown as of the newest revision with `known_at ≤ asof`;
- unlock size measures are computed with `now = asof` (both Phase 06 loaders take `now`), so no later supply snapshot, price or volume is used;
- a day-precision `known_at` counts as known at the end of its day;
- L1, L1b and footprints use only bars that closed at or before `asof`;
- a banner reads "As known on 2026-10-01 00:00 UTC. Events and values first seen later are hidden."

The read model applies it as a mask on the slice (10.2). The export honours the same parameter (5.6).

### 4.6 Mapping to the quant lakehouse

The quant platform's Step 1 lakehouse stores `(series_id, event_ts_utc, knowledge_ts_utc, value, quality_flag, source_version)` and rejects `event_ts_utc > knowledge_ts_utc` (Step 1 spec, rule W4). The export keeps its own column names, and its `manifest.json` states the mapping. An event maps as an announcement record: `event_ts_utc = known_at`, with `effective_at` as a value column. A bar maps as `event_ts_utc = ts_open_utc` (Step 1: a bar's event time is its open), with `ts_close_utc` kept as the earliest moment its value could be known. The export sets no `knowledge_ts_utc`, `quality_flag` or `source_version`: a lake ingest assigns them (its own commit time, never a fetch time or file mtime; Step 1 W4 to W6), so `event_ts_utc` never exceeds the knowledge time. *(FZ-5, 14-12-26: aligned with Step 1 r5. This paragraph earlier mapped a bar to its close and set the knowledge time in the export.)*

---

## 5. Quantitative research layer (D-2 compliant)

### 5.0 D-2 rules for every item in this section

1. Measured past numbers only: no forecast, fitted trend, extrapolation, probability or "expected" value.
2. No score, rank, signal, rating, confidence, verdict or threshold. No ±2σ bands, no colour by value, no "high/low", "strong/weak", "unusual", "abnormal", "edge" or "opportunity" in any field, value or rendered text.
3. User-driven sorting of a measured column is allowed (as the Screener does); no rank numbers are shown.
4. Every number states its window, interval, bars used and bars expected; a missing number states its closed code.
5. Field and key names pass the existing gate (`FIELD_WORDS`, `VALUE_WORDS`, `COMOVE_WORDS` in `no_verdict.py`). Names below were chosen for that: `spread-standardized`, not `spread-zscore`.
6. Statistics that need a minimum sample (quantiles) are shown only above it, with the reason stated (data-quality label, allowed by D-2's consequences).

### 5.1 Spread standardisation (`spread-standardized`)

Notation: legs A (long) and B (short), USD closes `P_A,t`, `P_B,t` at bar closes `t`; `a_t = ln P_A,t`, `b_t = ln P_B,t`.

- **Hedge mode** `tl_hedge`: `unit` (β = 1, the log ratio) or `ols` (rolling).
- **Window** L ∈ {20, 60, 90} days (`tl_z_l`), as bars at the current tier (L × bars per day); W_t = the paired bars with closes in (t − L days, t].
- **Fit timing** `tl_z_fit` (API `z_fit`); both are causal:
  - `same` (default): β, mean and sd from W_t, the window ending at t, which includes bar t. This is the site's existing convention (`zscore_latest`, ADR-4, `stats.py:128-130`: the latest point against the window that contains it). An in-window z is bounded by (n − 1)/√n (Samuelson's inequality), so very large moves are compressed.
  - `prior`: β, mean and sd from W_{t−1}, the window ending at the previous bar. Bar t is measured against parameters that did not see it, which is what an out-of-sample backtest computes.
- **Definitions**, with p = t for `same` and p = t − 1 for `prior`:
  - β_p = 1 (`unit`), or the slope of `cointegration.stats.ols_fit(y = a[W_p], x = b[W_p])` (`ols`). "β_t" always means the window ending at t;
  - s_t = a_t − β_p b_t; z_t = (s_t − mean(s[W_p])) / sd(s[W_p], ddof = 1), with s over W_p computed with the same β_p.
- **Causal by construction:** z_t uses only bars closed at or before t; never a full-sample β (that would leak the future). Test: perturbing any bar after t leaves z_t unchanged.
- **Coverage:** at least 80 % of the expected bars in the window must be paired (Phase 04's rule), else `null` with `window_coverage_below_80pct`; fewer than L days of history: `context_short_history`.
- **Flat windows:** `zero_variance` when b is constant over the window (β undefined in `ols` mode) or sd(s) ≤ 1e-12 × max(1, max |s|) (z undefined). Never NaN, ∞ or 0.
- **Computation: exact centred window moments.** For each output bar, the window means are taken first and the cross-products are summed on centred values (`numpy.lib.stride_tricks.sliding_window_view`): O(points × window) per tile. Tiles are small (at most 168 points at 1h, 186 at 4h, 92 at 1d, always under `MAX_POINTS`), and the largest case (168 points × a 2,160-bar window) took 6.9 ms. Prefix sums are not used: on a stress fixture (2 years of 1h bars, a tightly linked pair with spread sd 1e-4, 90-day window), the z error against an extended-precision reference was 7.7e-4 with raw prefix sums, 1.1e-5 with revision 2's first-value de-meaned prefix sums, and 9.8e-12 with centred windows (`references/prototypes/zcheck.py`). Golden tolerance 1e-9.
- Readout also shows β_p, the fit timing and the window's bar count. The y axis shows z units with plain ticks; no band is shaded.

### 5.2 L1b channels

As 3.4. Each value is computed at a bar close over its trailing window with the Phase 08 function named, and a golden test compares the rolling version with the point function at sampled ends. Coverage below 80 %: `window_coverage_below_80pct`. `hedge-ratio` is β_t from 5.1 (`same` timing, the L1 spread window), golden against `ols_fit`.

**Flat windows.** Phase 08's point functions do not guard a constant series: `np.corrcoef` returns NaN for a flat row (`conditions.py:146`), and a zero sd makes the volatility ratio divide by 0. Phase 08 filters flat coins at its caller (`conditions.py:396`). The rolling helpers apply that guard per window: when a leg's returns are all equal over the window, `corr` and `vol-ratio` are `null` with `zero_variance`; so is `hedge-ratio` when the short leg's log price is constant.

**Extensibility.** `ContextSeriesResponse` (7.2) carries channels with `{key, family, unit, axis: "primary" | "strip", lines[]}`. Keys reserved and not built: `perp-funding`, `perp-open-interest` (the repo has perp data under `api/data/cache/perp` and a `perp-pane` island); adding one is a new producer plus a registry entry, no contract change.

### 5.3 Per-event footprint

Computed in Python on 1h bars (retained 730 days, `bar_store.py:49-50`) from `t0` (4.4, with the request's `align_by`), for two subjects:

- `pair`: the log spread of the chosen legs (β = 1), oriented by `orient` (5.4): `long_minus_short`, x = a − b (default), or `event_leg_minus_other`; needs both legs, else `legs_not_chosen`;
- `coin`: the event coin's log price (absent for market-wide events).

Horizons are the owner's 1h-native set (Q10). No footprint field reaches beyond +14 d; longer windows live in the event-view presets (5.4).

| Field | Definition | UI label |
|---|---|---|
| `change_pre_7d` | x(t0) − x(t0 − 7 d) | change over [−7 d, 0] |
| `change_pre_24h` | x(t0) − x(t0 − 24 h) | change over [−24 h, 0] |
| `change_post_24h`, `_72h`, `_7d`, `_14d` | x(t0 + h) − x(t0) | change over [0, +24 h] / [0, +72 h] / [0, +7 d] / [0, +14 d] |
| `vol_ratio_24h_vs_20d` | sd(1h returns of x over (t0, t0 + 24 h]) ÷ sd(over (t0 − 20 d, t0]), ddof = 1 | volatility, first 24 h ÷ prior 20 days |
| `corr_change_7d_vs_30d` (pair only) | ρ(r_A, r_B) over (t0, t0 + 7 d] − ρ over (t0 − 30 d, t0], 1h simple returns, Phase 08 `mean_pair_correlation` | correlation, 7 days after minus 30 days before |
| `volume_relative_24h` (per leg, or the coin) | USD volume over (t0, t0 + 24 h] ÷ mean daily USD volume of the 20 days before t0's day: Phase 08 `relative_to_lookback([20 prior days..., post 24 h], 20)` | volume, first 24 h ÷ prior 20-day mean |
| `unlock_days_of_adv` (unlocks) | Phase 06 `usd_vs_average_daily_volume`, computed point-in-time (5.3.1) | unlock size in days of 30-day average volume, as of <price date> |

`change_pre_24h` and `change_pre_7d` are shown side by side, so the last day before the event is visible apart from the week's drift.

Each field is `Measured {value, unit: "log_return" | "ratio" | "correlation_diff" | "days", state, reason, window: {start, end}, bars_used, bars_expected}`; the response echoes `align_by` and `orient`, and each event carries its `alignment`. Changes are stored as log returns and shown as % (`100 × (e^x − 1)`), with the log value in the inspector. Under `event_leg_minus_other` a short-leg event's pair changes have the opposite sign to `long_minus_short`; the column header says which orientation is in use.

Closed codes: `horizon_not_reached` (t0 + h after the newest closed bar), `window_coverage_below_80pct`, `bars_not_retained` (window older than 1h retention), `date_not_precise_enough`, `instant_not_stated`, `legs_not_chosen`, `zero_variance` (a flat pre-window for `vol_ratio_24h_vs_20d`, a flat leg for `corr_change_7d_vs_30d`), the orientation exclusions of 5.4, plus the existing price and conversion states. Never 0. Flags carried alongside: `known_after_event`, `known_after_alignment`, `inside_bar` (informational).

Cost and caching: computed for the window's events on first need (ledger sort, inspector, study), vectorised per coin with bisect on the 1h close array, cached by (event id, legs, `align_by`, `orient`, bar partition fingerprints). Budget: 500 events cold ≤ 1 s, warm from cache.

#### 5.3.1 Audit: Phase 06 days-of-volume is not point-in-time

- **Finding.** `supply.unlocks()` loads one price input per coin at `now` (`supply.py:122`) and applies it to every event of that coin (`supply.py:140`). `load_price` defaults the price date to the last completed UTC day before `now`, and the volume window to the 30 days before that (`unlock_measures.py:181-182`). So a past unlock's USD value and its 30-day average volume are today's, not the event's. Reading the stored figure, as revision 2 proposed, would put today's market into a historical footprint. `pct_circulating` follows the same pattern through `load_supply(coin, now)` (`supply.py:121`).
- **Timetable rule.** `unlock_days_of_adv` calls the same Phase 06 functions with point-in-time inputs: `load_price(coin, now = t0, price_date = D)`, where D is the last UTC day completed at or before t0 (for a t0 after the newest closed bar, the last completed day, stated as "as of D"), then `usd_value` and `usd_vs_average_daily_volume`. The value is tokens × the daily close of D ÷ the mean daily USD volume of the 30 days ending the day before D, so every input closed before t0. Tokens are those of the schedule revision in force (live: newest; "as known on": the newest with `known_at ≤ asof`).
- **Why Phase 06's functions rather than a new formula.** One definition across the site: the Supply tab and the timetable give the same number for the same price date, and the pure function is reused unchanged. The price is the last daily close before t0 (at most 24 h earlier than the 1h close at t0), stated as `inputs.price_date`.
- Confirm at RESEARCH that `now` only drives freshness states in `bar_store.read_usd_bars`.
- Phase 06's own Supply tab keeps today's figure, labelled with its price date. Making it point-in-time there is a Phase 06 follow-up (20).

### 5.4 Event-aligned view (superposition)

A mode of the Timeline view (`tl_mode=study`), replacing L1-L4 with one chart; the ledger stays as the cohort list.

- **Subject:** `pair` or `coin` (5.3), log units, rebased to 0 at t0.
- **Alignment:** `align_by` (4.4), default `effective_at`; the header names it ("aligned by known time").
- **Orientation** (`orient`, `pair` subject only), descriptive:
  - `long_minus_short` (default): x = a − b for every event.
  - `event_leg_minus_other`: x = a − b for long-leg events and b − a for short-leg events, so a catalyst on either leg is measured from its own leg and long and short catalysts do not cancel. Events with `pair_scope = both-legs`, market-wide events and events on neither leg are excluded, with counts.
  - The same `orient` applies to the ledger's pair footprint columns, so sorting matches the view.
- **Horizon presets** (`tl_study_h`; Q10 keeps +30 d out of the footprint and in this view):

| Preset | Window | Grid step | Points | Day-precision events by default |
|---|---|---|---|---|
| `24h_72h` | [−24 h, +72 h] | 1 h | 97 | excluded |
| `7d_14d` (default) | [−7 d, +14 d] | 1 h | 505 | excluded |
| `14d_30d` | [−14 d, +30 d] | 4 h, sampled from 1h closes at t0 + 4k h | 265 | included (one day spans 6 steps; stated) |

- **Day precision:** a day-aligned event (`day-open` or `day-end`) smears an intraday move over 24 hourly offsets, so the 1 h presets exclude these events by default (`day_precision_in_hourly_view`, counted; toggle `include_day`).
- **Cohort:** the events matching the current ledger facets and scope within the query range, minus exclusions, each counted by code: `known_after_alignment` (default, toggle `known_after`), `date_not_precise_enough`, `instant_not_stated`, `day_precision_in_hourly_view` (1 h presets, toggle), and under `event_leg_minus_other` also `event_on_both_legs`, `event_market_wide` and `event_not_on_a_leg`. At most 1,000 events: above that the newest 1,000 of the selection are studied and the header says "the newest 1,000 of N selected events" (`cohort.selected`; amended 19-12-26, the default window of a busy pair held more than 1,000 and the view refused by default; `cohort_too_large` stays in the phrase table for older clients). When the range reaches before the headline retention cutoff, the header adds "headline events first seen before <date> are not stored".
- **Per offset (Python):** `n_τ` (paths with a value), `missing_τ` split by code, `median`, `q25`, `q75` via `numpy.quantile(method="linear")` (type 7; pinned and stated). Statistics are `null` where `n_τ < 5` (Q11), with the phrase "fewer than 5 paths here".
- **Paths:** sent at the grid step for cohorts up to 50 events, at 4 h above 50, omitted above 200 (`paths_omitted: true`, "paths hidden above 200; median and quartiles shown") to hold the DOM and payload budgets.
- **Overlap:** `overlapping_windows` = events whose preset window overlaps another cohort event's window on the same subject.
- **Header, always visible (Q11):** exact n, excluded counts by code and `overlapping_windows`, for example "n = 37 events · excluded 9 (known after alignment 3, day precision 5, month 1) · 12 overlapping windows · aligned by effective time · long minus short".
- **Never past the data:** offsets after the newest closed bar are missing with `horizon_not_reached`; no line continues beyond them.
- **Drawing:** translucent paths (6 % ink), median line in neutral ink, quartile band as a light neutral fill, vertical rule at τ = 0. Readout at the cursor: τ, n, median, q25, q75, missing.
- **Not included (on purpose):** t-statistics, p-values, cumulative abnormal returns against a model, confidence bands. Those are inference; they belong to the quant platform's validation step (Step 6: CPCV, DSR), not to a D-2 display.

### 5.5 Multi-family spans (confluence)

- Families: exchange, official, news, protocol, service-status, governance, supply.
- For each coin row (and the market-wide band), with events sorted by `effective_at`, a two-pointer sliding window of width 2H marks every window holding events of at least two distinct families; overlapping qualifying windows merge into spans. O(n) per row with a family count map. Python, in the read model.
- H default 48 h, allowed 6-168 h (`tl_span_h`); market-wide items count toward a coin row only when "include market-wide" is on.
- Output `spans: [{row_id, start, end, families[], event_ids[]}]`; drawn as a neutral bracket with "3 families within 48 h"; ledger facet "inside a multi-family span".
- Count of families is the only number; no intensity scale or colour.

### 5.6 Research export

`GET /api/pair-trading/timeline/export?format=json|csv|parquet&start&end&long&short&tf&anchor&kinds&scope&asof&...` (same filters as the view):

| File | Rows |
|---|---|
| `bars` | per leg and bar: `ts_open_utc`, `ts_close_utc`, `leg`, `coin_id`, `source_id`, `close_usd`, `volume_usd`, `usd_state` |
| `context` | per bar close: each drawn L1 and L1b line value (including `hedge-ratio`), z per L, hedge mode and fit timing, β_p |
| `events` | stub fields plus `effective_at`, `known_at`, `announced_at`, `scheduled_for`, `observed_at`, `date_precision`, `end`, size measures, `revisions` (JSON text), `title`, `url`, `source_id`, flags |
| `footprints` | one row per event and subject, every `Measured` as value, state, reason, bars used, bars expected; with `align_by`, `orient`, `alignment` and `t0` |
| `manifest.json` | schema version, query echo, code version, input fingerprints, `generated_at`, row counts, SHA-256 per data file, `content_sha256`, column dictionary with units, source attribution lines (including "Data provided by CoinGecko" where used), the query's `align_by`, `orient`, `z_fit` and study preset, lakehouse mapping (4.6, kept so a later import needs no re-mapping; Q12) |

**Determinism:** rows sorted by fixed keys; floats in CSV as the shortest round-trip `repr`; JSON with sorted keys, compact separators, `allow_nan=False` (missing is `null` plus its code column); Parquet through a new `api/data/cache.py :: parquet_bytes(table)` helper (pyarrow `write_table` to memory, fixed compression and options, the pinned `pyarrow>=17` from `api/pyproject.toml`); zip entries in fixed order with a fixed 1980-01-01 timestamp. `generated_at` lives only in the manifest and is excluded from `content_sha256`. Same inputs give identical data-file bytes.

**Look-ahead safety:** with `asof`, no event with `known_at > asof` and no bar closing after `asof` is written.

**Limits:** 50 MB per export (422 `export_too_large`); built in memory, never written to the store (F-3 unchanged). Code version: read once at startup from the checked-out commit (`git rev-parse HEAD` in the live checkout, or a version file written by `sync-main.ps1`; check at RESEARCH).

---

## 6. Scope

| WP | Title | Slice |
|---|---|---|
| WP-0 | Defects DF-1 to DF-6 | 1b, 3, 5 |
| WP-1 | L1 anchor-pinned series, tiers, tiles | 2 |
| WP-1b | L1b co-movement strip | 2 |
| WP-2 | Crosshair engine and readout strip | 1b |
| WP-3 | Keyboard map and live region | 3 |
| WP-4 | Visual language v2 | 3 |
| WP-5 | Overview v2 | 2 |
| WP-6 | Ledger v2 UI and the context twin table | 5 (paging server in 1a) |
| WP-7 | Supply v2 | 4 |
| WP-8 | Scheduled lines | 4 |
| WP-9 | Control deck v2 | 3 |
| WP-10 | Headlines v2 | 4 |
| WP-11 | Pair page compact timetable | 5 |
| WP-12 | Small screens and touch | 7 |
| WP-13 | Read model, stubs, culling, virtualisation, gesture pipeline | 1a, 1b |
| WP-14 | Quality gates (axe, screenshots, perf record, mutation) | 7 |
| WP-15 | Time semantics and "as known on" | 1a (fields), 2 (mode) |
| WP-16 | Footprint, event-aligned view, multi-family spans, export | 6 |

Out of scope: new sources or collector jobs (tracks T-1 to T-3 are separate tasks); any verdict, forecast or inference; `/pairs`; a canvas renderer.

---

## 7. Contracts

All additive or new. Every model joins the no-verdict gate with source-text fields marked.

### 7.1 `/timeline` v2: columnar stubs

Query: existing params plus `scope` (`all`, `legs`, `long`, `short`), `news` (`legs`, `all`), `asof`, `span_h`. Stubs cover the full query range (the layout domain, 9.4); context tiles and event detail use the loaded range (10.3).

```text
TimelineResponseV2
  range, counts, rows (no events inside), market_wide_rows, lane_health, families, sources, chart_health, generated_at
  index_as_of: str                      # newest input fingerprint time folded into the index (10.2)
  stubs: EventStubs                     # columnar, same order as the server's date order
  planned: list[PlannedLine]            # 3.9
  emission_segments: list[EmissionSegment]
  spans: list[FamilySpan]               # 5.5
  kind_codes: dict[int, EventKind]      # dictionary for stubs.kind

EventStubs (parallel arrays, length n)
  id: list[str]
  kind: list[int]                       # code -> kind_codes
  row: list[int]                        # index into rows / market_wide_rows
  start_ms: list[int]                   # effective_at (named start, not t0: t0 is the alignment instant of 4.4)
  end_ms: list[int | None]              # end for spans
  known_ms: list[int]                   # known_at
  prec: list[int]                       # instant | day | month | quarter
  basis: list[int]                      # bitmask announced=1, scheduled=2, observed=4
  scale: list[float | None]             # unlock draw_scale
  size_pct: list[float | None]          # printed unlock size, percent of circulating supply
  flags: list[int]                      # revised=1, inside_bar=2 (per tier, 4.2), known_after_event=4, both_legs=8, open_end=16, in_span=32
```

Everything the accessible name needs (kind, date, coin, basis, size) is in the stub; titles, links, provenance, revisions and footprints are not.

### 7.2 New endpoints

| Endpoint | Returns |
|---|---|
| `GET /timeline/events?ids=…` (≤ 200) | Full `TimelineEvent` per id (record, title, url, detail, `revisions[]` with `known_at`, `effective_at`, `known_at`, `announced_at`, `publish_lag_s`) and `footprint` (with `align_by`, `orient`) when legs are given |
| `GET /timeline/context?channels=…&tf&tile&anchor&long&short&z_l&hedge&z_fit&asof` (channels include `hedge-ratio`) | `ContextSeriesResponse`: `{tf, tile, anchor_resolved, channels: [{key, family, unit, axis, reference, lines: [{key, label, times (bar closes), values (null in gaps), gaps: [{start, end, reason_code, phrase}], state, reason, prov}], extra}]}`; `extra` holds β_t and bar counts for `spread-standardized` and coin counts for the share series |
| `GET /timeline/ledger?…&sort&dir&page&facets` | One page (100) of ids in server order: date, coin or kind (Slice 5), or a footprint column (Slice 6; with `align_by` and `orient`; nulls last, with their code); facet counts; `total`, `in_window` |
| `GET /timeline/study?…&subject&preset&align_by&orient&include_day&known_after` | `EventStudyResponse`: `offsets_h`, `cohort {n, excluded{code: k}, overlapping_windows, align_by, orient, preset, step_h}`, `paths {event_ids, values}` or `paths_omitted`, `stats {n[], missing{code: []}, median[], q25[], q75[], quantile_method, min_n}` |
| `GET /timeline/export?format&…` | 5.6 |

Tiles: 1d tiles are calendar quarters, 4h tiles calendar months, 1h tiles ISO weeks. Values in overlapping tiles are identical because each tile reads its lookback before the tile start (golden test).

### 7.3 Ledger contract

- Default: events overlapping the visible window, date ascending; "whole range" toggle; "N of M in this window".
- Sortable columns: date, coin and kind (Slice 5), and every footprint field (Slice 6, once the footprint module exists); all server-side, in Python. Facets: layer, kind, family, coin, date basis, known after event, inside a multi-family span.
- The id set is independent of sort and page (test). No rank numbers.

### 7.4 New closed reason codes

Added to `PAIR_TRADING_CLOSED_CODES` with phrases (wording reviewed at PLAN):

| Code | Phrase |
|---|---|
| `context_short_history` | "fewer than <L> days of history before this date" |
| `context_leg_unpriced` | "<leg> has no US-dollar close here" |
| `context_conversion_gap` | "quote-to-dollar conversion missing here" |
| `context_not_collected` | "not collected <start> to <end>" |
| `window_coverage_below_80pct` | "fewer than 80 % of the bars in this window" |
| `horizon_not_reached` | "this window has not closed yet" |
| `bars_not_retained` | "hourly bars are kept for 730 days; this window is older" |
| `date_not_precise_enough` | "date known only to the month or quarter" |
| `legs_not_chosen` | "choose both legs to see the pair numbers" |
| `cohort_too_large` | "more than 1,000 events; narrow the filters" |
| `fewer_than_min_paths` | "fewer than 5 paths here" |
| `family_not_collected_yet` | "this source has not run yet" |
| `export_too_large` | "the export would exceed 50 MB; narrow the range or use daily bars" |
| `headlines_not_retained` | "headlines first seen more than 90 days ago are not kept" |
| `zero_variance` | "the values do not vary in this window" |
| `instant_not_stated` | "the source states no <instant> for this event" |
| `known_after_alignment` | "first seen after the alignment time" |
| `day_precision_in_hourly_view` | "date known only to the day; left out of hourly views" |
| `event_on_both_legs` | "concerns both legs; no single leg to measure from" |
| `event_market_wide` | "market-wide; no single leg to measure from" |
| `event_not_on_a_leg` | "not about either chosen leg" |

---

## 8. Visual language

### 8.1 What colour means

| Role | Coding | Token |
|---|---|---|
| Long leg | Ink of marks and lines, solid 3 px row edge bar, label swatch | `--pt-ink-long` (= `--series-1`) |
| Short leg | Ink, striped edge bar (2 on, 2 off), swatch | `--pt-ink-short` (= `--series-7`) |
| Both legs | Double ring, neutral ink, on both leg rows | `--an-ink-1` |
| Other coins | Neutral ink | `--an-ink-2` |
| Kind | Shape | none |
| Date basis | Outline: observed filled, scheduled solid, announced dashed | none |
| Lane | Position, label, alternating ground | `--an-bg`, `--an-grid` |
| Missing | Hatch plus phrase | `--an-ink-3` |
| Event view | Paths 6 % neutral ink, median neutral ink, quartile band light neutral fill | `--an-ink-1`, `--an-grid` |

### 8.2 Contrast on the real grounds (computed)

| Token | Paper | ratio on `#fffdf8` | Dusk | ratio on `#1d1b18` |
|---|---|---|---|---|
| `--series-1` long | `#2463a0` | 6.13:1 | `#6db3f2` | 7.68:1 |
| `--series-7` short | `#8a6000` | 5.50:1 | `#eab849` | 9.37:1 |
| `--an-ink-1` | `#27211c` | 15.64:1 | `#f6eee3` | 14.94:1 |
| `--an-ink-3` hatch | `#65594d` | 6.69:1 | `#b8aa98` | 7.56:1 |
| `--an-axis` | `#857361` | 4.47:1 (graphics only) | `#9d9284` | 5.63:1 |
| `--an-grid` | `#ded5c8` | 1.43:1 (decoration) | `#332e29` | 1.28:1 |

Colour-blind separation (Machado 2009 full severity, Euclidean sRGB distance):

| Pair | Theme | Normal | Protan | Deutan | Tritan |
|---|---|---|---|---|---|
| long vs short | Paper | 0.744 | 0.658 | 0.661 | 0.625 |
| long vs short | Dusk | 0.825 | 0.758 | 0.727 | 1.010 |
| long vs violet `--series-4` | Paper | 0.224 | 0.187 | **0.115** | 0.284 |
| long vs violet `--series-4` | Dusk | 0.244 | 0.122 | **0.044** | 0.586 |

A vitest pins these from `globals.css`.

### 8.3 Hatch and motion

Hatch: SVG pattern per theme, 1 px lines at 45°, 6 px pitch (4 px for collection gaps), `--an-ink-3` at full opacity, no fill under it. Motion: window commits animate 160 ms ease-out unless reduced motion; gesture previews are direct (no easing); the crosshair never animates.

---

## 9. Interaction

### 9.1 Pointer, wheel, trackpad, touch

| Input over the plot | Action | `preventDefault` |
|---|---|---|
| Vertical wheel, no modifier | Page scrolls | no |
| Horizontal swipe (\|dx\| > \|dy\|) or Shift+wheel | Pan preview | yes |
| Ctrl/Cmd+wheel, trackpad pinch | Zoom preview at the cursor, `k = exp(−dy × 0.002)`, clamped to [1 hour, range] | yes, over the plot only |
| Drag on empty plot | Pan preview | yes |
| Double-click / Shift+double-click | Zoom in / out ×2 at the cursor (commit directly) | yes |
| Touch one finger horizontal | Pan preview; `touch-action: pan-y` | when horizontal |
| Touch pinch | Zoom preview at the pinch centre | yes |
| Hover | Crosshair and readout strip | no |
| Click a mark or badge | Inspector | no |
| Right-click or long-press on L1 | Menu: "Anchor L1 here (t0 = 100)", "Centre here" | yes |

Every preview commits through the two-phase pipeline (10.5).

### 9.2 Keyboard

One tab stop for marks (roving), one for L1, one for the overview brush, then the decks and the ledger. No trap, no `role="application"`.

| Key | Action |
|---|---|
| ← / → | Previous / next mark in the sub-row |
| ↑ / ↓ | Nearest mark in x on the sub-row above / below, across layers (fixes DF-4); mounts the row if virtualised |
| Page Up / Page Down | First mark of the previous / next layer |
| Home / End; Ctrl+Home / Ctrl+End | First / last in the sub-row; in the timetable |
| [ / ] | Previous / next event in time across rows |
| Enter / Space | Inspector |
| Escape, Escape | Close inspector (focus returns); then leave to the control deck |
| + = / − / 0 | Zoom in / out at the focused mark; reset |
| Shift+← / Shift+→ | Pan a quarter window |
| Shift+A | Anchor L1 at the focused mark's t0 (or the crosshair time on L1) |
| t | Centre on today |
| s | Toggle the event-aligned view |
| ? | Keys and gestures list |

### 9.3 Live region

One polite `role="status"`, debounced 500 ms: window, layer, scope, anchor and mode changes, "inspector closed".

### 9.4 Mark placement: bounded-span clustering with PAVA

Per sub-row, at each zoom commit and on new data, over **all** the row's events in the **query range** (the layout domain; stubs cover it, 7.1), in pixels of the current scale. Panning and tile loads never re-run it.

1. **Bounded-span clustering with levels.** Each point has a radius level in `R = (26, 40, 60)` px, starting at 26. Sort by x. A cluster starts at its leftmost (anchor) point; its radius `r_c` is the largest level radius among its members; the next point joins when it lies within `max(r_c, its own radius)` of the anchor, and `r_c` takes that value. The centre is the **span midpoint** `(first + last) / 2`. The span never exceeds `r_c`, so there is no chaining. Points at different levels merge (revision 2's prototype merged only equal levels, which could leave two targets 1 px apart at a level boundary).
2. **Unconstrained PAVA placement.** With targets of 28 px and spacing `d = 30` px, find y minimising `Σ (y_i − x_i)²` subject to `y_i − y_{i−1} ≥ d`, with no bounds: an off-screen target is never pushed into the viewport, and a dense row is never infeasible. Substitute `z_i = y_i − (i − 1)d`, `c_i = x_i − (i − 1)d`: this is isotonic regression of c, solved by the Pool Adjacent Violators Algorithm in O(n); `y_i = z_i + (i − 1)d`. A target near the plot edge may sit partly outside it and is clipped like any panned content; moving keyboard focus to it pans it fully into view.
3. **Displacement cap.** `δ_max = d/2 = 15` px. Every point of a PAVA block that holds a target with `|y_i − x_i| > δ_max` moves up one level, then steps 1 and 2 repeat. Coarsening is always re-clustering at a larger bounded radius, never merging of neighbours.
4. **Termination.** For consecutive clusters k and k + 1, the next anchor lies more than `r_k` after anchor k, and midpoint k lies at most `r_k / 2` after anchor k, so the two midpoints are more than `r_k / 2` apart. In a block whose points are all at 60 px (`= 2d`), every gap exceeds d, so `y = x` there and the block cannot break the cap. Each round with a violation therefore raises at least one point that is below the top level, and the loop ends; at the top level the displacement is 0.
5. **Leader ticks.** When `|y_i − x_i| > 1` px, a 1 px tick in neutral ink joins the target's bottom edge to the true x on the row baseline.
6. **Pan stability.** Positions depend only on the row's events in the query range and the zoom. Revision 2 ran the layout over the 3W loaded range; in the prototype, loading the next tile then changed a visible target's membership or position in 16 % of dense uniform rows (bursty 1.6 %, chains 0 %), by up to 14 px. Laying out over the full query range removes this by construction. Cost is O(n) per round: the prototype placed 3.5 M points in 0.83 s of pure Python (about 0.24 µs per point), so a 20,000-event range takes a few milliseconds.

Prototype (Python, `references/prototypes/pava_proto.py`, revision 2.1; to be ported to `placement.ts` with the same tests): 10,000 random rows, widths 320-1,400 px over a 3W domain, uniform (3,980), bursty (4,046) and 20 px-chain (1,974) inputs, 3.53 M points. Results: **0 overlaps, every point in exactly one target, every span ≤ its radius, max displacement 14.99 px**; 1 round in 84 % of rows, 2 in 16 %, 3 in 2 rows; largest radius used 40 px (60 px never needed); block-local coarsening keeps 1.2 % more targets than coarsening the whole row; leader ticks on 18 % of targets. The research's chain case (48 marks 20 px apart) gives 24 targets of at most 2 marks with zero displacement. The cross-level case (points 1 px apart at levels 1 and 0) gives one target.

Intervals keep sweep-line packing (4 px gap). Labels: right, else left, else hidden (shown on hover or focus, dismissible with Escape, hoverable: WCAG 1.4.13). Labels are hidden during gesture previews.

---

## 10. Systems architecture and performance

### 10.1 Step zero: measure before building

At RESEARCH, profile `/timeline` on the owner's data copy (`py-spy record` or `cProfile` around `compose`, 20 warm calls with different windows) and record where the 1.6-2.4 s goes (store reads, JSON parsing, coverage readers, pydantic serialisation). The read model below removes per-request store reads; serialisation is handled by columnar stubs. If the profile shows a different dominant cost, PLAN addresses it first.

### 10.2 Read model

`api/analytics/pair_trading/timeline_index.py` (new):

- **Partitions** keyed by input file fingerprint `(path, size, mtime_ns)`: each `headlines/items-YYYY-MM.json` month file, `headlines/runs/*.json` (coverage), the governance space map, `unlock_schedules/*.json`, the supply archive manifest, `identity.json` and the universe. Each partition holds parsed `EventRecord`s and coverage spans.
- **Index:** concatenated, sorted by `effective_at`, as NumPy columns: `start_ms` (int64), `end_ms`, `known_ms`, `ann_ms`, `kind` (uint8), `family`, `coin` (int32 row key), `basis`, `prec`, `scale`, `size_pct`, `flags`; plus `max_span_ms` per kind; plus per-coin coverage spans and the family spans (5.5).
- **Query** for [a, b]: `lo = searchsorted(start, a − max_span_ms)`, `hi = searchsorted(start, b, side="right")`, then vectorised masks on the slice: `end ≥ a` (spans) or `start ≥ a` (points), scope and narrative row filter, kinds, `known_ms ≤ asof`. O(log n + k).
- **Invalidation:** each request stats the input files (about 20 `stat` calls, under 1 ms); only changed partitions reload; the index is re-concatenated from cached partition arrays (O(n) memcpy, small). The current-month headline file is reloaded at most once per 15 s; the response's `index_as_of` states the fingerprint time used. Status files (`_status/*.json`) feed `chart_health` through a small overlay cached by their mtimes, not the index.
- **Lock-free reads.** The index is an immutable `IndexSnapshot` (frozen dataclass; NumPy arrays with `flags.writeable = False`; partitions in a read-only mapping). A request reads `snap = model.current` once and uses only that object, so it sees one consistent version from start to end. A rebuild (changed partitions only) runs under a single writer lock taken with a non-blocking acquire, builds a new snapshot beside the old one, and publishes it with one reference assignment, which is atomic in CPython. Readers never wait: while a rebuild runs, requests use the current snapshot and state its `index_as_of`; the old snapshot is freed when its last reader finishes. This matters because FastAPI runs sync endpoints in a thread pool.
- **Prewarm** on API start in a background thread; first request waits for it (cold ≤ 3 s).
- **Counts and coverage** per request: O(rows) from cached spans.
- **Serialisation:** columnar lists via pydantic `model_dump_json`; `Server-Timing: compute;dur=…, serialize;dur=…` header for live checks.
- **Equivalence:** responses equal a fresh full build byte for byte (test), and index slices equal brute-force filtering for 1,000 random windows (property test).

Context series use the same pattern: per (coin, tf) bar partitions fingerprinted through the bar store's partition summaries (`bar_store._save_summary`; confirm at RESEARCH), tile results cached by `(channel, legs, tf, tile, anchor-if-used, z_l, hedge, z_fit, asof, fingerprints)`.

### 10.3 Client loading: overscan and tiles

- Event stubs cover the whole query range (7.1, 9.4) and arrive once per range, scope or filter change. The client requests the **loaded range** = visible window ± one window width, aligned to tiles, for context tiles and event detail. Panning inside it needs no request; leaving the middle third requests only the adjacent tiles. A zoom that changes tier requests that tier's tiles.
- `AbortController` per request; superseded requests abort. Errors keep the last data with a dated note.
- Layer toggles never request (DF-6).
- Detail cache: `Map` by id, 2,000 entries, LRU.

### 10.4 DOM budget enforcement (≤ 2,000 mark nodes)

- **Horizontal culling and overscan:** per sub-row, placed targets sorted by x. At each commit, mount only those with x in `[−M, W + M]` of the committed view, found by two binary searches. M is chosen at commit: start at `W/2` and halve while the mounted count would exceed the 2,000 budget (counts per row by binary search, O(R log n)), with a floor of 200 px. Nothing is mounted or unmounted during a preview, so the preview stays at zero renders (TT-10); a drag past M shows the L1 path and bands at once and the marks at settle, 150 ms later.
- **Vertical virtualisation:** sub-row heights in a prefix-sum array; mount rows within the page viewport ± one viewport (page scroll position from a passive scroll listener, rAF-throttled); runs of unmounted rows become one spacer each. The label column follows the same set. Row labels state "row 12 of 74". Focus moving to an unmounted row mounts it and scrolls it into view.
- **Paged ledger:** 100 rows per page; details fetched per page.
- **Assertion:** a dev-build `useEffect` counts `[data-mark]` nodes after each commit and throws above 2,000 (vitest runs the dev build); production strips it.

### 10.5 Two-phase gesture pipeline (60 fps)

- **Phase A, preview (during an active wheel, pinch or drag):** input handlers only accumulate `tx` and `k` (around the pivot) in refs. One rAF callback per frame writes:
  - the SVG world group: `transform="matrix(k 0 0 1 tx 0)"`, strokes with `vector-effect: non-scaling-stroke`;
  - the marks container: CSS variables `--k` and `--tx`; each mark is styled `transform: translate3d(calc(var(--x) * var(--k) + var(--tx)), 0, 0)` with its committed `--x`, so positions move and glyphs keep their size; span bars use an inner element with `scaleX(var(--k))`;
  - labels and the crosshair are hidden by one class on the container.

  Zero React renders and no layout (transforms and custom properties only).
- **Units.** `--x` and `--tx` are lengths written with `px` (`el.style.setProperty("--x", x + "px")`); `--k` is a unitless number. `calc(var(--x) * var(--k) + var(--tx))` is then length × number + length, which is valid. A unitless `--x` would make it number + length, invalid at computed-value time, and the transform would silently fall back to `none` (every mark at x = 0). Two lengths are never multiplied. All three are registered with `@property` (`--x` and `--tx` as `<length>`, initial `0px`; `--k` as `<number>`, initial `1`; `--k` and `--tx` inherit from the container), so a wrong unit is rejected at the declaration (Chromium 85+, Safari 16.4+, Firefox 128+). Zoom about pivot p with pan Δ, in committed screen px: `tx = p (1 − k) + Δ`. `scaleX(var(--k))` on span bars takes the unitless `--k`.
- **Phase B, commit (on settle):** settle = 150 ms with no wheel input, or pointer up, or touch end. The new window goes into React state once; clustering, PAVA, culling and labels recompute; the CSS variables reset; tiles are requested if needed.
- **URL:** `history.replaceState` debounced to at most once per 250 ms (trailing).
- **Crosshair:** a passive `pointermove` stores the latest clientX; one rAF reads it, inverts the scale, finds the nearest target per visible row by binary search on that row's sorted x array (O(R log n)), writes `translate3d(x, 0, 0)` on the crosshair and `textContent` on the readout strip.
- **No inertia** by default (a precision instrument); reduced motion makes commits instant.

### 10.6 Budgets

| Measure | Today | Target | Check |
|---|---|---|---|
| `/timeline` server compute (incl. serialisation), any window ≤ 731 d, owner data | 1.6-2.4 s warm | ≤ 50 ms p95 over 200 random windows | `Server-Timing` in the timed live check |
| `/timeline` cold (index build) | 6.1 s | ≤ 3 s, prewarmed | Live check |
| `/timeline/context` per tile, warm | n/a | ≤ 30 ms | `Server-Timing` |
| `/timeline/events` (200 ids) | n/a | ≤ 20 ms | `Server-Timing` |
| Footprints, 500 events | n/a | cold ≤ 1 s, warm ≤ 30 ms | Test with timer on the data copy |
| `/timeline` default stub payload (stubs cover the query range) | unmeasured | ≤ 300 KB uncompressed on owner data at the default range | Live check |
| Placement at commit, 20,000 events in the query range | n/a | ≤ 8 ms | vitest bench, recorded (not a CI gate) |
| React renders of lanes during a gesture or pointer move | 1 per event | 0 | vitest render counter |
| Mark nodes in the DOM | unbounded | ≤ 2,000 on a 20,000-event fixture | Dev assertion in vitest |
| Frame time while gesturing, 2,000 mounted marks | unmeasured | ≤ 16.7 ms p95 | Playwright trace on the owner PC, recorded (not a CI gate) |
| Layer toggle | ~2 s | next frame | vitest |

The Phase 07 lesson stands: a live check times the request and confirms the page renders, not only HTTP 200.

---

## 11. Small screens, touch, print

| Width | Layout |
|---|---|
| ≥ 1200 px | Inspector docked right (360 px), ledger below |
| 768-1199 px | Inspector below left, ledger right (the mockup's arrangement) |
| < 768 px | 64 px label column; decks wrap; readout on two lines; ledger as cards; L1b in "one channel" mode |
| 375 px | No horizontal page scroll; every control and mark ≥ 24 × 24 px |

Print: current window, ledger page expanded, context twin table included, controls hidden.

---

## 12. Data-depth tracks (separate tasks)

| Track | What | Effort |
|---|---|---|
| T-1 Unlock curation B03-B08 | 21 of about 74 coins have schedules; fill the rest | Medium, no new host |
| T-2 Governance spaces | Add every universe coin with a verified Snapshot space; per-space paging instead of the 50-newest page | Small to medium; 05b collector change; burst check (`per-run-burst-vs-share_NOTE_09-12-26.md`) |
| T-3 Vote totals | Store choices and published totals | Deferred; collector change and D-2 wording review |

These change collection or curated data, so they stay outside this project's zero-new-collector rule. Owner decision Q6: T-1 starts now and T-2 after Slice 4, both targeted to finish before Slice 6 so event-view cohorts are well populated.

---

## 13. Accessibility summary (WCAG 2.2 AA)

1.1.1 text twins (ledger, context table, study table of n/median/quartiles per offset); 1.4.1 no colour-only meaning; 1.4.3 and 1.4.11 contrast (8.2); 1.4.13 hover labels dismissible and hoverable; 2.1.1 and 2.1.2 full keyboard, no trap; 2.3.3 reduced motion; 2.4.7 and 2.4.11 focus visible and not obscured (the inspector never covers the focused mark); 2.5.7 single-click alternatives to every drag; 2.5.8 targets ≥ 24 px with spacing guaranteed by 9.4; 4.1.3 status messages (9.3). Checked by vitest, keyboard E2E and axe (Slice 7).

---

## 14. Files

New: `api/analytics/pair_trading/{timeline_index.py, timeline_context.py, timeline_footprint.py, timeline_study.py, timeline_export.py}`; `api/data/cache.py :: parquet_bytes` (helper); `api/tests/pair_trading/{test_timeline_index.py, test_timeline_stubs.py, test_timeline_context.py, test_timeline_context_router.py, test_timeline_time_semantics.py, test_timeline_families.py, test_timeline_emission.py, test_timeline_planned.py, test_timeline_footprint.py, test_timeline_study.py, test_timeline_spans.py, test_timeline_export.py}`; `web/components/pair-trading/timeline/{placement.ts, culling.ts, useGesturePipeline.ts, useCrosshair.ts, TimelineReadoutStrip.tsx, TimelineContextLayer.tsx, TimelineCoMovementStrip.tsx, TimelineContextTable.tsx, TimelineProjectionLines.tsx, TimelineStudyView.tsx, TimelineExportMenu.tsx, TimelineShortcuts.tsx}`; `web/components/pair-trading/pair/PairTimetable.tsx`; `web/e2e/pair-trading-timetable.spec.ts`.

Changed: the seven files in `web/components/pair-trading/timeline/`; `LegEvidencePanel.tsx`; `web/app/pair-trading/pair/page.tsx`; `pair-trading.css`; `web/lib/types/pair-trading/timeline.ts`; `web/lib/api/pair-trading/timeline.ts`; `api/analytics/pair_trading/{timeline.py, headlines.py, conditions.py}` (rolling helpers that call the point functions); `api/models/pair_trading/{timeline.py, events.py}`; `api/routers/pair_trading/timeline.py`; the closed-code list; `no_verdict.py` and its test; the timeline seed; `web/playwright.config.ts` (`testMatch`); `web/package.json` and lockfile (dev dependency `@axe-core/playwright`, Slice 7).

Untouched: collectors, jobs, `sources.json`, budget files, stores' write paths, `/pairs`, `selection.ts`, `cointegration/stats.py` (imported, not edited).

---

## 15. Constraints: kept and lifted

**Kept:**

1. D-2 data, not verdicts (rules 5.0), enforced by the no-verdict gate over every new model and rendered copy.
2. Zero new external collectors and zero new external calls.
3. Python computes every number (rebasing, z, β, correlations, ratios, footprints, quantiles, spans, counts, coverage). The web does geometry only.
4. Missing data is a closed reason code with a phrase; never 0, NaN or blank.
5. Free tiers; no live provider calls in tests; synthetic fixtures; no DPAPI in Linux CI.
6. Freshness guards (`ChartStatus`, `chart_health`, router maps); atomic writes only through `cache.py` (the export writes nothing to disk); LF; no secrets.
7. One CoinGecko attribution per page; export manifests carry attribution lines.
8. Live checkout updated only by `sync-main.ps1`; API restart after merge is an owner-approved step.

**Lifted (owner, 10-12-26):** the program's "three views" closure (Pair page timetable, event view as a mode), "no new dependency" (one dev dependency), and the Phase 01/07 frozen file rows (v2 owns `events.py` and the timeline files after the closeout).

---

## 16. Delivery plan

Each slice: RESEARCH check of the "confirm at RESEARCH" items, PLAN, PVL, EXECUTE (failing tests first), EVL with review and mutation tests, owner preview on a data copy (API on `100.112.66.11:8150` with `SCREENER_REFRESH_WORKER=0` and `PAIR_TRADING_COLLECTOR=0`, web on `:3150`), merge, timed live check.

| Slice | Content | Exit criteria |
|---|---|---|
| **1a Read model (server)** | 10.1 profile; `timeline_index.py` with lock-free `IndexSnapshot`; columnar stubs over the query range; `/timeline/events`; `/timeline/ledger` paging; `effective_at`, `known_at`, `announced_at`, flags (4.3); `Server-Timing`; prewarm | TT-1 to TT-6, TT-67 |
| **1b Placement and gestures (client)** | `placement.ts` (9.4, query-range layout), `culling.ts` (10.4, overscan at commit), `useGesturePipeline.ts` (10.5, registered CSS units), `useCrosshair.ts` + readout strip, debounced URL, DF-1, DF-2, DF-3, DF-6, client loading (10.3) | TT-7 to TT-16, TT-68 |
| **2 L1 and L1b** | Anchor-pinned series, tiers and tiles, `spread-standardized` (centred windows, `z_fit`), L1b channels incl. `hedge-ratio`, `zero_variance`, bar-close stamping and `inside_bar` (4.1, 4.2), "as known on" mode (4.5), context twin table, overview sparkline | TT-17 to TT-30, TT-69 to TT-71 |
| **3 Look and interaction** | Visual language (8), keyboard (9.2, DF-4), live region, control deck incl. 1Y preset and 731-day range with the `headlines_not_retained` band (Q8) | TT-31 to TT-39, TT-72 |
| **4 Layers 2-4 depth** | Headline families, emission bands, cliff stems, scheduled lines | TT-40 to TT-46 |
| **5 Ledger UI and Pair page** | Window-linked, faceted ledger sorted by date, coin or kind (DF-5); compact timetable on the Pair page (Q4) | TT-47, TT-49 to TT-51, TT-73 |
| **6 Quant research (late)** | Footprint with `change_pre_24h` and `align_by` (5.3), point-in-time days of volume (5.3.1), ledger sorting by footprint columns, event-aligned view with presets and orientation (5.4), multi-family spans (5.5), export (5.6), all with golden numerical tests | TT-48, TT-52 to TT-62, TT-74 to TT-77 |
| **7 Small screens and gates** | Responsive, touch, axe, screenshots, perf record, mutation run | TT-63 to TT-66 |

Order (Q7): 1a, 1b, then 2 through 7. Slices 2 to 5 depend on 1a and 1b; slice 6 depends on 2 (bars and time semantics), 4 (families for spans) and 5 (the ledger UI its footprint columns extend); tracks T-1 and T-2 should finish before slice 6 (Q6); slice 7 last.

---

## 17. Acceptance criteria

| ID | Criterion | Proven by |
|---|---|---|
| **Slice 1a** | | |
| TT-1 | Server compute (incl. serialisation) ≤ 50 ms p95 over 200 random windows (1 day to 731 days) on the owner's data copy; cold ≤ 3 s | `Server-Timing`, recorded |
| TT-2 | Index slices equal brute-force filtering for 1,000 random windows, including spans starting before the window and `asof` masks | `test_timeline_index.py` property test |
| TT-3 | Changing one input file reloads only its partition; the response equals a fresh full build byte for byte; `index_as_of` stated | `test_timeline_index.py` |
| TT-4 | Stubs carry no title, link, provenance or footprint; `/timeline/events` returns the v1 `TimelineEvent` content for the same ids | `test_timeline_stubs.py` |
| TT-5 | Every event carries `effective_at` and `known_at` per table 4.3; unlock revisions carry the archive day first seen; `known_after_event` set correctly | `test_timeline_time_semantics.py` |
| TT-6 | Ledger pages: the union of ids across pages equals the window's id set for every sort and facet | router test |
| TT-67 | Lock-free reads: during a rebuild, 50 concurrent readers each see exactly one snapshot (old or new, never mixed) and none waits on the writer; snapshot arrays are read-only | `test_timeline_index.py` threaded test |
| **Slice 1b** | | |
| TT-7 | No two targets closer than 30 px; each event in exactly one target; displacement ≤ 15 px; cluster span ≤ its radius; radius ≤ 60 px; no viewport bounds; points at different levels merge; each round with a violation raises a level | `placement.test.ts`, property test (10,000 rows over a 3W domain), ported from the prototype |
| TT-8 | A 1 px leader tick exists exactly for targets displaced by more than 1 px | vitest |
| TT-9 | At a fixed zoom, panning and tile loads run no clustering and change no cluster membership or position (layout over the query range); placement runs only on zoom commit or new data | vitest spy; property test |
| TT-10 | Zero React renders of the lanes during wheel, pinch and drag sequences; exactly one commit on settle | vitest render counter |
| TT-11 | `history.replaceState` at most once per 250 ms during continuous gestures | vitest fake timers |
| TT-12 | Zero renders per pointer move; nearest-target lookup by binary search (comparisons ≤ R × ⌈log₂ n⌉ + R) | vitest spy |
| TT-13 | ≤ 2,000 mark nodes for a 20,000-event fixture at every tier; overscan sized at commit; nothing mounted or unmounted during a preview; rows outside viewport ± 1 not mounted; focus into an unmounted row mounts it | vitest with the dev assertion |
| TT-14 | Panning inside the loaded range makes no request; leaving it requests adjacent tiles only; superseded requests abort | vitest |
| TT-15 | Layer toggles make no request and apply next frame (DF-6); mark accessible names built in linear time (DF-3) | vitest |
| TT-16 | Phase 07 E2E scenarios still pass (ids, counts, inspector, keyboard) | E2E |
| TT-68 | CSS units: `--x` and `--tx` registered as `<length>` and `--k` as `<number>` with `@property`; during a preview frame every mounted mark's computed transform is a matrix, never `none` | Playwright (a real CSS engine; jsdom does not compute `calc`) |
| **Slice 2** | | |
| TT-17 | Pan and zoom never change L1 values or the anchor; values at a bar are identical across windows and tiles | vitest; `test_timeline_context.py` |
| TT-18 | "Anchor L1 here" and `tl_anchor` set the anchor (rounded to the bar grid); the default anchor equals the Pair view's default | E2E; router test |
| TT-19 | `pair-ratio` = `100 × R_t / R_anchor`; for t ≥ anchor equal to `100 × (1 + ratio_change)` from `build_pair` | golden test |
| TT-20 | `spread-standardized` equals the naive per-window `ols_fit` + `std(ddof=1)` within 1e-9 for L ∈ {20, 60, 90}, both hedge modes, both fit timings; on the stress fixture (2 years of 1h bars, spread sd 1e-4) within 1e-9 of an extended-precision reference | golden test |
| TT-21 | z_t is causal: perturbing any bar after t leaves z_t unchanged | property test |
| TT-22 | Windows under 80 % coverage or short history are null with their codes; never 0 | test |
| TT-23 | L1b `corr`, `vol-ratio`, `volume-relative` equal the Phase 08 point functions at sampled ends | golden test |
| TT-24 | Every series point is stamped at its bar close; the readout shows the last bar closed at or before the cursor | test; vitest |
| TT-25 | `inside_bar` is set exactly for events strictly inside a bar at the current tier; the containing bar is outlined with its phrase | test; vitest |
| TT-26 | "As known on" hides events with `known_at > asof`, shows revision values as of then, truncates series at `asof`, shows the banner | test; E2E |
| TT-27 | Tier switching uses hysteresis (no flapping at a threshold) | vitest |
| TT-28 | BTC and share series equal the Phase 08 point functions; share states its coin counts | golden test |
| TT-29 | Context twin table lists the drawn values for the window | vitest |
| TT-30 | Overview shows the L1 sparkline with gaps over the loaded range | vitest |
| TT-69 | `z_fit=same` uses β, mean and sd from the window ending at t; `z_fit=prior` from the window ending at t − 1; both causal | golden test; property test |
| TT-70 | Flat windows give `null` with `zero_variance` for `spread-standardized`, `hedge-ratio`, `corr` and `vol-ratio`; never NaN, ∞ or 0 | golden test |
| TT-71 | `hedge-ratio` equals the `ols_fit` slope per window; reference line at 1; no band | golden test; vitest |
| **Slice 3** | | |
| TT-31 | Colour encodes the leg only; kind by shape; date basis by outline | shape-per-kind contract test; vitest |
| TT-32 | Token contrast and CVD distances of 8.2 are pinned | token test |
| TT-33 | Both-legs items show the double ring on both leg rows and appear once in the ledger | vitest; E2E |
| TT-34 | Wheel pass-through, swipe and Shift+wheel pan, Ctrl/Cmd+wheel and pinch zoom at the cursor | vitest; E2E |
| TT-35 | Key map 9.2 incl. Up/Down across layers, Shift+A, double Escape | vitest; E2E |
| TT-36 | Polite status region announces window, layer, scope, anchor and mode changes | vitest |
| TT-37 | Scope changes rows and counts server-side and survives reload | router test; E2E |
| TT-38 | Disabled picker options state their reason | vitest |
| TT-39 | All `tl_*` params round-trip through the URL; the "filters on" marker resets them in one click | vitest; E2E |
| TT-72 | 1Y preset and 731-day range; L2 and L3 draw the hatched `headlines_not_retained` band before the cutoff (now − 90 days by first sight) with stored items over it; counts state the cutoff | vitest; E2E |
| **Slice 4** | | |
| TT-40 | The five headline families draw with the shapes of 3.5; official items in the market-wide band; incidents as periods | producer tests; vitest; E2E |
| TT-41 | News for legs only unless "news for all coins" | router test |
| TT-42 | Every kind has a lane, shape, phrase and no-verdict entry | contract test |
| TT-43 | Step-change bands run to the next step or an open end with the stated rate unchanged | `test_timeline_emission.py` |
| TT-44 | One-off unlocks draw as diamonds on stems | vitest |
| TT-45 | Scheduled lines for the legs' future items only; ≤ 8 in view, "+N scheduled" beyond | `test_timeline_planned.py`; vitest |
| TT-46 | No countdown or "days until" wording anywhere | word list; E2E copy check |
| **Slice 5** | | |
| TT-47 | Ledger shows the window by default with "N of M" and a whole-range toggle | vitest; E2E |
| TT-49 | The Pair page shows the compact five-layer timetable for the legs | vitest; E2E |
| TT-50 | On the Pair page, L1 at the default anchor equals the Pair chart's ratio change at the last bar | equality test |
| TT-51 | Links between the Pair page and the Timeline keep window, anchor and legs; one CoinGecko attribution per page | E2E |
| TT-73 | Ledger sorting by date, coin and kind is server-side; the id set is independent of sort and page | router test; vitest |
| **Slice 6** | | |
| TT-48 | Sorting by a footprint column is server-side (with `align_by` and `orient`); nulls last with their code; no rank numbers shown (moved from Slice 5) | router test; vitest |
| TT-52 | Footprint golden: hand-built 1h fixtures give exact `change_pre_7d`, `change_pre_24h`, `change_post_24h`, `_72h`, `_7d`, `_14d`, `vol_ratio_24h_vs_20d`, `corr_change_7d_vs_30d`, `volume_relative_24h`; t0 = last 1h close ≤ the chosen instant; day precision aligned at 00:00 UTC (`day-open`) or at the day's end (day-precision `known_at`) | `test_timeline_footprint.py` |
| TT-53 | Footprint missing states: future horizons `horizon_not_reached`; under 80 % `window_coverage_below_80pct`; older than 730 days `bars_not_retained`; month or quarter `date_not_precise_enough`; one leg missing `legs_not_chosen`; flat windows `zero_variance`; no chosen instant `instant_not_stated`; never 0 | test |
| TT-54 | `unlock_days_of_adv` is point-in-time: it equals Phase 06 `compute()` with `price_date` = the last UTC day completed at t0; changing any bar that closes after t0 leaves it unchanged; a past fixture event differs from the current-day Supply-tab figure | `test_timeline_footprint.py` golden and property test |
| TT-55 | Event-aligned golden: 3 to 7 hand-built paths give exact n, missing, median, q25 and q75 (numpy `linear`) per offset; statistics null where n < 5 with `fewer_than_min_paths` | `test_timeline_study.py` |
| TT-56 | Cohort exclusions by code with exact counts: `known_after_alignment`, `date_not_precise_enough`, `instant_not_stated`, `day_precision_in_hourly_view` and the orientation codes; `overlapping_windows` counted; n and overlap always in the header | test; vitest |
| TT-57 | No offset after the newest closed bar has a value; no path or statistic extends past it | test; vitest |
| TT-58 | Paths sent at the grid step up to 50 events, 4 h up to 200, omitted above with the flag; payload ≤ 1 MB for every preset | test |
| TT-59 | Multi-family spans golden: sliding ±H on hand-built events gives exact spans; H limited to 6-168 h; ≥ 2 distinct families | `test_timeline_spans.py` |
| TT-60 | Export determinism: two exports of the same fixture give identical data-file bytes and `content_sha256` in JSON, CSV and Parquet; changing one bar changes the hash | `test_timeline_export.py` |
| TT-61 | Export round trip: Parquet and JSON values equal CSV values exactly; `asof` export has no event with `known_at > asof` and no bar closing after `asof`; manifest complete (4.6 mapping, fingerprints, attribution) | test |
| TT-62 | No-verdict: every new model, key and rendered string passes the gate; study copy contains none of "expected", "likely", "will", "signal", "edge", "abnormal" | gate tests; vitest copy check |
| TT-74 | `align_by`: a fixture listing announced 3 days before `scheduled_for` gets t0 at the announcement hour (`announced_at`), first sight (`known_at`) or trading start (`effective_at`); a missing instant gives `instant_not_stated`; a day-precision `known_at` aligns at the day's end | `test_timeline_footprint.py`; `test_timeline_study.py` |
| TT-75 | Orientation: under `event_leg_minus_other` a short-leg event's path equals minus its `long_minus_short` path exactly; both-legs, market-wide and non-leg events are excluded with exact counts | `test_timeline_study.py` |
| TT-76 | Presets give grids of 97, 505 and 265 points; day-precision events are excluded by default in the two 1 h presets (counted) and included when toggled or in `14d_30d` | `test_timeline_study.py` |
| TT-77 | No footprint field reaches beyond +14 d; +30 d appears only in the `14d_30d` view preset (Q10) | contract test |
| **Slice 7** | | |
| TT-63 | At 375 px: no horizontal page scroll; controls and marks ≥ 24 px | E2E |
| TT-64 | axe: no serious or critical issue on Timeline, Pair and the event view, both themes, inspector open and filters on | E2E with `@axe-core/playwright` |
| TT-65 | Reduced motion makes commits and the inspector instant | vitest; E2E emulation |
| TT-66 | All existing Pair Trading gates stay green beyond the changes this spec names (pytest, vitest, tsc, islands build, E2E) | gates |

---

## 18. Risks

| Risk | Mitigation |
|---|---|
| The profile shows a different bottleneck than store reads | 10.1 runs first; PLAN re-targets |
| Read-model memory | Event counts are in the tens of thousands; NumPy columns, a few MB; measured at Slice 1a |
| Current-month headline file changes every minute | Partition reload debounced to 15 s, `index_as_of` stated |
| Readers take footprint numbers as predictions | 5.0 rules, neutral labels, windows always shown, no aggregate claim outside the event view, which states n and overlap |
| Event-view cohorts with overlapping windows overstate how many independent cases exist | `overlapping_windows` shown in the header |
| Look-ahead through late-known events | `known_at`, default exclusion, "as known on", `asof` export |
| Gesture preview distortion of span bars at large k | Previews are short; commit re-renders exactly; bars use inner `scaleX` |
| Virtualised rows invisible to screen readers | Paged ledger and twin tables are complete; rows announce "row N of M"; focus mounts rows |
| Export of CoinGecko-derived values | Personal, Tailscale-only use; manifest attribution; no redistribution |
| Headline-family cohorts cover only 90 days of retention | `headlines_not_retained` band and header note; longer retention is a collector-side change outside this project |
| Readers compare footprints across alignments or orientations | Every footprint and study states `align_by` and `orient`; the export carries them as columns |
| Layout over the whole query range at deep zoom | O(n) per commit, a few ms for 20,000 events (9.4); recorded budget (10.6) |

---

## 19. Owner decisions (locked 10-12-26, 21:47)

| # | Question | Decision | Where |
|---|---|---|---|
| Q1 | Colour on marks | Approved: leg-only colour (`--pt-ink-long`, `--pt-ink-short`), double ring for `both-legs`, others neutral | 8 |
| Q2 | Default L1 series | Approved: `pair-ratio` when both legs are chosen, `btc-vs-average` otherwise | 3.3 |
| Q3 | L2 families | Approved: all five headline families; `news` for the pinned legs only by default | 3.5 |
| Q4 | Pair page | Approved: the compact five-layer timetable replaces the current strip inside the evidence panel | WP-11, Slice 5 |
| Q5 | Dev dependency | Approved: `@axe-core/playwright`, dev only | 15, Slice 7 |
| Q6 | Data tracks | Approved: T-1 now and T-2 after Slice 4 as separate tasks, both targeted to finish before Slice 6 so cohorts are well populated | 12, 16 |
| Q7 | Slice order | Approved: 1a, 1b, then 2 through 7, with TT-48 in Slice 6 | 16 |
| Q8 | 1Y preset and 731-day range | Approved, with the hatched `headlines_not_retained` band before the 90-day cutoff (L2, and L3 because votes come from the same store) | 3.5, 3.6 |
| Q9 | Default L1 anchor | Approved: section default `month`, decoupled from pan and zoom, with "Anchor L1 here (t0 = 100)" | 3.3 |
| Q10 | Footprint horizons | Modified: [−7 d, 0], [−24 h, 0], [0, +24 h], [0, +72 h], [0, +7 d], [0, +14 d]; volatility 24 h vs 20 d; correlation 7 d vs 30 d; no +30 d in footprints (longer windows in the event-view presets) | 5.3, 5.4 |
| Q11 | Minimum n for quantiles | Approved: 5, with exact n and `overlapping_windows` always in the header | 5.4 |
| Q12 | Export destination | Approved: download only (read-only invariant kept); `manifest.json` keeps the Step 1 lakehouse field mapping | 4.6, 5.6 |

---

## 20. Considered and deferred

| Idea | Why not now |
|---|---|
| Canvas renderer | DOM budget enforced; SVG keeps native accessibility |
| Significance tests, CAR against a model, confidence bands in the event view | Inference, not display (D-2); belongs to the quant platform's Step 6 validation |
| ±2σ bands or entry/exit lines on the standardised spread | Thresholds are verdicts under D-2 |
| Perp funding and open interest channels | Reserved keys (5.2); a later producer, no contract change |
| Snapshot vote totals | Not stored (T-3) |
| Event pinning tray (Perfetto) | Inspector, ledger and anchor cover comparing events; revisit after use |
| Pan inertia | Precision instrument; reduced complexity |
| Visx | Not needed |
| Point-in-time days of volume on Phase 06's Supply tab | Same finding as 5.3.1, but it changes a shipped Phase 06 view, so it is its own small task |
| The 1h close at t0 for days of volume | Phase 06's daily-close definition is kept so both pages agree (5.3.1) |
| Footprint horizons beyond +14 d | Owner Q10; the `14d_30d` event-view preset covers longer windows |

---

## Appendix A: facts checked

| Fact | Where |
|---|---|
| Phase 07 VERIFIED, PR #279 `8d275deb`, PR #282 `5c971d66`, owner "works" 10-12-26; live 6.1 s cold, 1.6-2.4 s warm | `phase-07-timeline_REPORT_16-11-26.md` |
| CR-P07-6: research UI adopted, separate view, React SVG + `d3-scale` | `phase-07-timeline_PLAN_16-11-26.md` |
| Bar retention 1m 31 d, 15m 90 d, 1h 730 d, 1d forever | `bar_store.py:49-50` |
| `UsdBarSeries.frame` has `open_usd`, `close_usd`, `volume_usd`, `usd_state` | `bar_store.py:93-96` |
| Anchors: `month` default, custom instants, `MAX_POINTS = 2000` | `anchors.py` |
| `RatioSeries` stamped at bar closes, null in gaps | `pair.py` docstring, `models/pair_trading/pair.py` |
| Closed-form `ols_fit`, `zscore_latest` with `ddof=1`, Engle-Granger in log space | `api/analytics/cointegration/stats.py` |
| Spread volatility `std(r_L − r_S, n − 1) × sqrt(bars per day)` | `pair_context.py:52` |
| Phase 08: `average_distance`, `share_above`, `mean_pair_correlation`, `relative_to_lookback`, `volatility`, `LENGTH = 200`, `LOOKBACK = 20` | `conditions.py:43-45, 90, 118, 141, 152, 180` |
| Unlock measures incl. `usd_vs_average_daily_volume`, 30-day window | `unlock_measures.py:23, 109` |
| Revisions dated on the archive day first seen | `unlock_revisions.py` docstring |
| `UnlockEvent`: `one-off` or `step-change`, `tokens_per_year`, `schedule_recorded_on`, `reconstructed_from` | `models/pair_trading/supply.py:55-77` |
| Headline store: monthly `items-YYYY-MM.json`, 90-day keep, `first_seen_at`, `starts_at`, `ends_at`, `pair_scope` | `headline_store.py`, `models/pair_trading/headlines.py:20, 39-59` |
| Five headline lanes; only the exchange lane feeds the timeline | `headlines.py:22-30, 112-133` |
| No-verdict words incl. "score", "signal", "pressure", "overhang", "decoupl", "strong", "weak" | `api/tests/pair_trading/no_verdict.py:27-30, 106` |
| Guard bans raw `.to_parquet(` and `os.replace(` outside `cache.py` | `test_freshness_coverage_guards.py:11, 264-268` |
| `pyarrow>=17.0`, `duckdb>=1.0`, `pandas>=2.2`, `numpy>=1.26` | `api/pyproject.toml` |
| Lakehouse rows `(series_id, event_ts_utc, knowledge_ts_utc, …)`; `event_ts_utc > knowledge_ts_utc` rejected; a bar's event time is its open; the ingest run sets the knowledge time (W4 to W6, r5) | project file `quant-platform-step1_09-12-26/step-01-bitemporal-lakehouse-spec.md` |
| Leg inks and plot grounds | `chart-ink.test.ts:72-73`; `globals.css:89, 173` |
| Phase 06 measures use one price input per coin, loaded at `now`, for every event | `supply.py:121-122, 140`; `unlock_measures.py:177-182` |
| Headline store prunes items whose `first_seen_at` is older than 90 days | `headline_store.py:18, 188-194` |
| Governance votes come from the headline store's protocol lane; `announced_at = published_at` | `governance.py:137, 147` |
| `announced_at` on headline and unlock records | `headlines.py:129`; `supply.py:232` |
| `zscore_latest`: the latest point against the window that contains it | `stats.py:128-130` |
| `np.corrcoef` in the correlation point function; flat coins filtered only at the caller | `conditions.py:146, 396` |

## Appendix B: the mockup's Dutch labels

| Dutch | English |
|---|---|
| Geen dekking | No coverage |
| Gepland | Scheduled |
| Overzicht | Overview |
| Geselecteerde gebeurtenis | Selected event |
| Gebeurtenis details laden… | Loading event details… |
| Type: Onbekend | Type: unknown (replaced by a named empty state) |
| Tijdstip | Time |
| Gebeurtenissenlijst | Event list |
| Ankerbegrensde clustering | Anchor-bounded clustering |
| Kettingfout | Chaining error |

## Appendix C: research benchmark (as reported)

Anchor-bounded clustering at 960 px: 220 / 48 / 18 raw points give 33 / 22 / 10 nodes (single linkage 2 / 18 / 10), max 13 / 5 / 4 per cluster; 40 intervals in 6 / 4 / 4 sub-rows with 0 overlaps; 0.317 / 0.109 / 0.061 ms per frame in Python.

## Appendix D: owner's terms and the names used

| Owner's term | Name in contracts and UI | Why |
|---|---|---|
| spread-zscore | `spread-standardized`, "spread in standard deviations (z)" | "score" is a banned field substring |
| regime sub-strip | L1b co-movement strip | Measures only, no classified state |
| volume impulse | `volume-relative`, "volume ÷ prior 20-day mean" | Phase 08's own term |
| pre-event drift | `change_pre_7d`, "change over [−7 d, 0]" | Neutral |
| abnormal volatility multiple | `vol_ratio_24h_vs_20d`, "volatility, first 24 h ÷ prior 20 days" | "abnormal" is evaluative |
| post-event spread returns | `change_post_24h/72h/7d/14d`; pre-event `change_pre_24h` | Neutral |
| Days of 30d ADV | `unlock_days_of_adv` (Phase 06 `usd_vs_average_daily_volume`, point-in-time) | Reuse; Phase 06's stored figure has look-ahead (5.3.1) |
| Event study mode | Event-aligned view | Plain |
| Confluence markers | Multi-family spans | Counts families, no strength |
| `effective_at`, `known_at` | Same; `known_at` maps to `event_ts_utc`, `effective_at` stays a value column, and the ingest sets `knowledge_ts_utc` (4.6, FZ-5) | Lakehouse compatibility |
| `align_by` | `align_by` (`effective_at`, `known_at`, `announced_at`), "aligned by effective / known / announced time" | Plain |
| pair orientation | `orient` (`long_minus_short`, `event_leg_minus_other`), "long minus short" / "event leg minus other" | Plain |
