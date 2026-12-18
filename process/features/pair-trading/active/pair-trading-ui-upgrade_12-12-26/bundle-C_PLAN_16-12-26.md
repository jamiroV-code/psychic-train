# Bundle C PLAN: Timetable Slice 4 + PT-UI-4 (Pair workbench) + Timetable Slice 5 (16-12-26)

One branch `claude/bundle-c`, one draft PR, one report. Owner rule 16-12-26: bundle slices; the builder self-fixes within this PLAN and stops only on a design question, a needed Untouched file or a check failing twice.

Specs (normative): U = `pair-trading-ui-upgrade_SPEC_12-12-26.md` (rev 2.3); T = `../pair-trading-timetable-v2_10-12-26/pair-trading-timetable-v2_SPEC_10-12-26.md` (rev 2.1 frozen).
Base: `main` at 7cb5bd3 (Bundle B merged). Order: Part 1, Part 2, Part 3 (U 12 rows 8, 9, 10).

## Part 1: Timetable Slice 4, layers 2 to 4 depth (TT-40 to TT-46)
Read: T 3.5, 3.6, 3.7, 3.9 (scheduled lines), 7.1, 7.4 (codes), 8, 9.4.
Facts on main: `timeline_index.KINDS` already indexes `official-notice, news, protocol-release, security-advisory, service-incident` with families ("exposed from Slice 4"); the router still filters to `EVENT_KINDS` (`routers/pair_trading/timeline.py::_view`). `TimelineResponseV2` has no `planned` or `emission_segments` yet. `headlines_retained_from` exists (Bundle B).

Steps (tests first, one commit each):
1. Expose the five headline kinds: widen the view's kind set and the `EventKind` model; stubs, ledger and facets serve them. `news` query param (`legs` default, `all`), TT-41: news stubs only on the legs' rows unless `news=all`; without legs `news=legs` serves none and says so in `families`/status. Tests: router + `test_timeline_families.py` (new).
2. `emission_segments` (TT-43): from `step-change` unlock records of coins in scope, one segment per step, `start` = step date, `end` = next step date or null with `open_end`, `tokens_per_year` exactly as stated (no recomputation), `source_id` + `prov` per segment. Pure function in `timeline_supply.py`; `api/tests/pair_trading/test_timeline_emission.py`.
3. `planned` (TT-45): future (`start > now`, `asof`-aware) scheduled items of the pinned legs only (unlocks, governance vote ends), date order, each with kind, coin, date, prec, source; server sends all in range, client caps. No legs -> `[]`. `test_timeline_planned.py`.
4. Client marks (TT-40, TT-44): shapes per T 3.5 as `<symbol>` defs next to `HatchDefs`; official items in the market-wide band; incidents as bars `starts_at..ends_at` with open-end arrow; one-off unlocks diamond on a stem; `both_legs` double ring. Colour = leg only (TT-31); shape carries kind. vitest per shape and accessible name.
5. Emission bands and scheduled lines: bands labelled "<tokens_per_year> tokens a year (stated)"; scheduled lines labelled "scheduled · <kind> · <coin> · <YYYY-MM-DD>", at most 8 in view, then "+N scheduled". L3 governance: published state word in labels, scheduled vote-end lines, same `headlines_not_retained` band. "News for all coins" toggle in the control deck writes `news`.
6. TT-42 contract test: every kind in `KINDS` has a lane, a shape, a phrase and a no-verdict entry (one table, one test). TT-46: add countdown wording ("days until", "days left", "countdown", "T-minus", "in N days" as regex) to the web copy word list and the API no-verdict list; E2E copy check on the timetable.
Part 1 check: touched pytest files, touched vitest files, `tsc --noEmit`, the timetable E2E spec.

## Part 2: PT-UI-4, the Pair workbench (UI-29 to UI-34, UI-50, UI-56, UI-57, UI-59, UI-62, UI-65 to UI-67, UI-69)
Read: U 6.13, 7.7, 9.1, 12 row 9, 13 PT-UI-4 rows, 17, 18; T 5.1, 5.2.
Steps:
7. `Splitter` in `shared/` per U 6.13 (no dependency, rAF CSS variable, no React render while dragging, ARIA separator, keys); presets ⅔ / ½ / full and `[` `]`; value in `pt_split` (already parsed) and `localStorage` default; 68/32, 72/28 in Quant Mode; stacked under 1024 px. vitest with a render counter (UI-50, UI-31).
8. Workbench layout (U 7.7): deck, readout, canvas column, evidence column with tabs Context / Activity / Supply / Headlines / Events. `MarketContextBar` replaces `ConditionsStrip` on the Pair page. Remove the "Placeholder" box and `EVENTS_SENTENCE`; tests reading `pt-events` read the Events tab (UI-57). Events tab: this pair's events from `/timeline` with `scope=legs`, link "Open in timetable"; the event-aligned view link waits for Slice 6 and says so.
9. Canvas modes Ratio / Legs (today's `/pair`) and Spread z + L1b strip read `/timeline/context` with the same params (UI-29 equality test: no second computation in web or a new Python path). Anchor default `month`; "Anchor here" writes `tl_anchor`, the key the timetable reads (UI-30). The Pair page applies `tl_asof` (handoff from 2b). Wire `PairCharts` to the island `setCursor`/`onCursor` contract through `EpochSyncProvider` (handoff from Bundle B).
10. Distribution strip (UI-32): Python adds `z_hist` to the `spread-standardized` channel's `extra` in `timeline_context.py`: daily z over the trailing 365 days at the request's `z_l`, `hedge`, `z_fit`; fixed edges −4 to +4 in 0.5 steps plus two open tails (18 bins); `{edges, counts, today_bin, n, missing, window_days: 365}`; `today_bin` null when today's z is missing. One pure function, golden test. Web draws counts as served, outlines `today_bin`, states n and missing, no bands.
11. One home per list: `LegEvidencePanel` keeps its own props (`fetchEvidence` on main) and sits in the canvas column; "Tagged headlines", "Next unlocks", "Other supply evidence" become one line per leg with count + link to the tab; empty states keep their reason. It reserves the compact timetable slot: a child with the fixed slot props `{long, short, range, anchor, onAnchorChange}`, min-height 260 px, 168/112/64 px label column (UI-33; screenshot diff with a stub of the same props, no layout shift).
12. Activity cards (UI-65): one card per venue row in the evidence column and under 768 px, "via CoinGecko" row under its exchange; "Show as table" opens the full table in `Drawer` (≤1,200 px, labelled focusable scroll region, sticky Venue). Supply tab: treasury first 10, "Show all n" (UI-67); price-date label "valued at the close of <date> UTC, not as of the event" in header and `ChartStatus` (UI-34). Headlines tab grouped by lane with status and refresh control (U 7.9 rules).
13. Ratio island: Dusk plot stage `data-board-surface="comparison"` (UI-62), tick and end-label rules (UI-66) as on the other two islands.
14. Own islands entry (QU-7, UI-69): `web/islands/pair-trading-entry.js`, a second library entry in `vite.islands.config.mjs` with stable file names (`spread-chart.js` unchanged, new `pair-trading.js`), second URL in `lib/island-loader.ts`; `entry.js` loses only its three Pair Trading lines; Pair Trading islands use `layerchart/svg`. `ChartCore` only if the E2E geometry check (path `d` and tick positions equal the root build on the seed) passes; otherwise keep `Svg` and record why. Build record (initial gzip before/after, chunk graph per entry) in the report; E2E network check that other island pages load no Pair Trading chunk.
15. UI-56 request order and one failure note per block on the Pair page; UI-59 first chart ≤ 400 px (340 in Quant Mode) at 1440 × 900, both themes.
Part 2 check: touched vitest/pytest, `tsc`, island build, pair + islands E2E specs.

## Part 3: Timetable Slice 5, ledger UI and compact timetable (TT-47, TT-49 to TT-51, TT-73)
Read: T 3.10, 7.1 ledger row, 7.2, 16 row 5, 17 Slice 5 rows, DF-5, Q4.
Facts: `/timeline/ledger` already pages 100 with `sort` date/coin/kind and facets (`timeline_select.py`).
16. TT-73 router test: id set independent of sort and page; fix the server only if it fails.
17. Ledger UI (TT-47): window-linked by default with "N of M" and a whole-range toggle; facets; sort by date, coin, kind (server-side, no client sort); detail via `/timeline/events`.
18. `web/components/pair-trading/pair/PairTimetable.tsx` (T 14): compact five-layer timetable for the legs filling the Q4 slot with the frozen props, reusing `Timetable` (no fork). TT-49 E2E; TT-50 equality test: L1 at the default anchor equals the Pair chart's ratio change at the last bar; TT-51 links keep window, anchor and legs both ways, one CoinGecko attribution per page.
Part 3 check: touched tests, `tsc`.

## Decisions (D-C-1 to D-C-8, owner to accept)
- D-C-1 Bundle = TT 4 + PT-UI-4 + TT 5 (owner asked for more steps together). TT 6 + PT-UI-5 + PT-Supply-PIT form the next bundle (they need tracks T-1/T-2 and golden quant work).
- D-C-2 News for legs only by default, `news=all` opt-in, and nothing without legs (T 3.5, TT-41).
- D-C-3 Emission rate shown exactly as stated, never recomputed; open end drawn as an arrow, no extrapolation.
- D-C-4 `planned` served uncapped; the 8-line cap and "+N scheduled" are view rules in the client.
- D-C-5 Countdown words join both word lists (TT-46).
- D-C-6 `z_hist` lives in `/timeline/context` extra (one home for z, UI-29), fixed 18 bins −4..+4 by 0.5 with open tails.
- D-C-7 The Q4 slot props `{long, short, range, anchor, onAnchorChange}` are fixed (U 7.7); `LegEvidencePanel` keeps its own props and only its three list blocks shrink to one line per leg ("one home per list").
- D-C-8 `ChartCore` only after the geometry check passes; otherwise `./svg` alone.

## Gates (pre-decided)
- New routes: none. New fields: `planned`, `emission_segments`, `z_hist`, new kinds. Models pass the no-verdict gate; `PHASE_01_PATHS` unchanged.
- AC-20: `emission_segments[]` and `planned[]` items name `source_id`; `z_hist` is a SUMMARY pattern over the pair's own series with a reason line; no CONFORM row.
- Facts checked on main 16-12-26: unlock kinds `one-off, step-change, continuous-emission` (`unlock_schedules.py:28`); votes carry `starts_at`/`ends_at` (`governance.py:137`); the Pair page renders `ConditionsStrip` (`app/pair-trading/pair/page.tsx:12`); `pt_split`, `pt_canvas` already parsed in `view-params.ts`; the timetable anchor key is `tl_anchor`.
- Seed: extend the E2E seed with one step-change unlock, one future unlock for a seeded leg and one item per headline kind; seed clock uses `bar_clock(facts)` (Bundle B fix).

## Untouched
`api/main.py`, `api/pyproject.toml`, `api/uv.lock`, `web/package.json`, lockfiles, `.github/**`, specs, `CLAUDE.md`, `AGENTS.md`, `process/context/**`, `api/data/**` (collectors, stores, sources.json), `headline_store.py`, `pair/**` analytics math (`pair.py`, `pair_context.py`) except reading it, other island Svelte files outside Pair Trading.

## Checks at the end
Full api pytest (both shards' worth locally once), full vitest, `tsc --noEmit`, island build, full E2E once (`--trace off`). E2E baseline: pair:140, pair:221, section:121, supply:44, supply:82; flaky onchain:291/462, headlines:68/82 (seed clock after 12:45 UTC), timetable-context:33, system-status:6. Compare with main before blaming the bundle.

## Phase loop
| Phase | Result | When |
|---|---|---|
| PLAN | written by planner | 16-12-26 |
| Owner accept D-C-1..8 | accepted all eight (card) | 16-12-26 15:36 UTC |
| EXECUTE | builder: three parts built, part checks green; exit gate leaves only baseline or out-of-bundle failures (`bundle-C_REPORT_16-12-26.md`); HEAD `396a3535`, draft PR | 16-12-26 22:4x UTC |
| Review | planner | |
