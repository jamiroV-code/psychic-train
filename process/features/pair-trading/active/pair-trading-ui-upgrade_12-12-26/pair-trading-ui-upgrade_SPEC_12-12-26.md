---
name: spec:pair-trading-ui-upgrade
description: "Section-wide UI upgrade of Pair Trading as a pattern-discovery workstation for a quant, within D-2. Reviews the owner's UI research against main at ce42f49 and the frozen Timetable v2 spec; one design system and one set of shared primitives for Screen, Pairs, Co-movement, Conditions, Coverage, the coin drawer and the Pair workbench; a discovery layer (pair scan, seriated correlation matrix, distribution tracks, research journal with honest look counts, reproducible permalinks, exports, quant-platform hand-off); a combined delivery plan interleaved with Timetable Slices 1a to 7. Revision 2 applies the owner audit: section Quant Mode, Headlines tab, market context bar, daily share_below with its own code, difference-mode bins, dependency-free splitter, island cursor contract, registered export router, journal storage rules, Files and Constraints sections."
date: 12-12-26
metadata:
  type: spec
  feature: pair-trading
  status: VALIDATED-DRAFT revision 2.3 (PT-UI-0 applied, QU-7 locked 12-12-26 13:22); PLAN per slice next
  companions: pair-trading-timetable-v2_SPEC_10-12-26.md (FROZEN rev 2.1); pair-trading-timetable-v2_slice-1a_SPEC_12-12-26.md
---

# Pair Trading UI upgrade: a pattern-discovery workstation (SPEC)

- **Date:** 12-12-26 (Europe/Brussels).
- **Status:** revision 2.3. The owner's audit (12-12-26 07:10), validation (11:43) and QU-7 decision (13:22) are applied, and PT-UI-0's repo checks ([report](pt-ui-0/PT-UI-0_repo-checks_12-12-26.md)) are folded in: token fixes, 15 pain-point gaps turned into spec changes with criteria UI-55 to UI-68, the measured islands bundle, and the list of interactions kept (Appendix B). The question PT-UI-0 raised, QU-7, is decided (yes, 13:22; section 15). Nothing is built; PLAN per slice is next.
- **Inputs:**
  - The owner's research "UI/UX Architecture, Design System and Phased Reconstruction of the Pair Trading Section" (12-12-26, 331 lines; "the research").
  - The frozen [Timetable v2 spec](../pair-trading-timetable-v2_10-12-26/pair-trading-timetable-v2_SPEC_10-12-26.md) (rev 2.1) and its [Slice 1a spec](../pair-trading-timetable-v2_10-12-26/pair-trading-timetable-v2_slice-1a_SPEC_12-12-26.md).
  - `main` at `ce42f49` (12-12-26, Phases 01 to 09 merged).
  - The quant-platform specs (Steps 1, 2, 5 and 6) and the Linux laptop ops spec.
  - The briefing zip `pair-trading-ui-briefing.zip` (main `bf6ac2f6`, 10-12-26): `01-inventory.md`, `06-constraints.md` and `07-goals-pain-points.md`, read in PT-UI-0; the screenshots were not needed.
- **Placement:** its own project after the Pair Trading program closeout, running alongside Timetable v2 (section 12 interleaves the two).
- **Four hard rules, unchanged:** D-2 data, not verdicts; zero new external collectors; Python computes every number; missing data is a closed reason code, never 0.

### Revision history

| Rev | When | What |
|---|---|---|
| 2.3 | 12-12-26 13:22, owner decision | QU-7 locked: PT-UI-4 gives Pair Trading its own islands entry with `./svg` imports, and `ChartCore` only after the geometry check (9.1, 12, 15, 17, 18). UI-69 no longer claims byte-identical code on other island pages, since a second entry changes the shared entry's emitted code and chunk hashes: it checks that they load zero Pair Trading chunks and pass every existing island and E2E test |
| 2.2 | 12-12-26, PT-UI-0 | Tokens reuse the site's `--sh-0`, `--sh-1`, `--sh-rule-soft`, `--control-rule` and `--focus` (the proposed blue focus ring had the long-leg hue) and `--an-ink-2` carries its real values; every plot stage dark in Dusk (5.1); slow and failed states, typed client errors, one failure note per block, request order (5.3); time rule (5.4); styled view tabs and a first-content budget (4.1); coin-table copy (7.1); drawer contents and widths (7.6); Pair page: market context bar instead of `ConditionsStrip`, placeholder box removed, one home per evidence list, activity cards, "Canvas width" label (7.7); 20 items per headline lane and a page-height budget (7.9); measured islands bundle, tick and end-label rules (9.1); QU-7 (own islands entry); UI-55 to UI-69; Appendix B |
| 2.1 | 12-12-26 11:43, owner validation | VALIDATED-DRAFT. 8.2 count reads "of 365 daily bars" |
| 2 | 12-12-26 07:10, owner audit | Section-scoped Quant Mode (Q) now (4.3); a Headlines tab replaces the lane at the bottom of every route, with Phase 05b AC-10's placement lifted and its content rules kept (7.9, 18); a one-line market context bar on `/pair-trading` (7.1); pair-scan `share_below` pinned to daily z values with its own closed code, and a measured cost (7.2); fixed bins and a contrast-checked sign hatch for the matrix difference mode, and the matrix stated as new next to the existing per-coin grid (5.2, 7.3); a drag splitter beside the presets with no new dependency (6.13, 7.7); LayerChart subpath imports measured in PT-UI-0 and the island cursor contract (6.3, 9.1); the export router registered (8.6, 9.2); journal gating opt-in, schema version and quota handling (8.4); "as known on" activated after Timetable Slice 2 (12); new sections 17 (Files) and 18 (Constraints: kept and lifted); decisions locked (15) |
| 1 | 12-12-26 06:38 | First draft from the UI research, cross-checked against the timetable specs |

---

## 0. Summary

1. **Purpose.** Make the whole section a place where you find structure across coins and pairs quickly, and can trust and reproduce what you found. The section stays descriptive (D-2). Inference, transforms with bands, and validation stay in the quant platform (Steps 2, 5 and 6), which the section hands work to.
2. **The research is mostly adopted:**
   - the Paper/Dusk tokens (re-verified here);
   - one shared chrome with an active-pair bar;
   - fixed readout strips instead of floating tooltips;
   - progressive drawers, Cleveland range tracks, sparklines and seriated matrices;
   - the 375 px layout, keyboard-first use and the WCAG 2.2 axe tag set;
   - the Supply price-date label, and the Q4 slot for the compact timetable.
3. **It is corrected in eleven places** (section 2):
   - real no-verdict word lists;
   - "confidence" and `pct_rank` would fail the gate;
   - an uneven matrix ramp;
   - library choices sized for far more rows than 74 coins (native tables kept; the split gets a dependency-free splitter);
   - site-wide Quant Mode, pane sync and saved workspaces belong to quant Steps 3 and 4 (the section ships its own Quant Mode now, which those steps adopt);
   - bar-reading routes cannot be `async`;
   - `lightweight-charts` is at 5.4.0;
   - and others.
4. **Four places under one shell:**
   - `/pair-trading` with tabs Screen, Pairs (new), Co-movement (new matrix), Conditions, Headlines (new) and Coverage, under a one-line market context bar;
   - the coin drawer;
   - `/pair-trading/pair` as a two-column workbench;
   - `/pair-trading/timeline`, frozen.
5. **Discovery layer** (section 8):
   - a pair scan over up to 435 pairs with standardised spread, correlation and stability columns, server-paged and user-sorted, never ranked;
   - a seriated correlation matrix with a difference mode that shows structure change;
   - distribution tracks that show where a value sits in its own history or the cross-section, without bands;
   - small multiples of the event-aligned view across pairs;
   - a research journal that records your question before the result and counts how many cohorts you looked at, so later validation can correct for them;
   - permalinks that pin "as known on" and reproduce any view (events and unlock revisions exactly; bars as currently stored, with export hashes for a bit-for-bit record);
   - one export format everywhere;
   - an "Open in quant workspace" hand-off.
6. **One code base for both specs** (section 9):
   - shared primitives in `web/components/pair-trading/shared/`;
   - shared endpoints (timetable `/timeline/context` feeds the Pair workbench and Conditions; the Slice 1a read model feeds the Screen's event columns);
   - shared tokens and gates;
   - one section Quant Mode (`data-quant-mode` on `<html>`) that gives charts 214 px more width at 1440 px, adopted site-wide later by quant Steps 3 and 4.
7. **Delivery** (section 12): seven UI slices (PT-UI-0 to PT-UI-6) plus PT-Supply-PIT, interleaved with Timetable Slices 1a to 7. Each UI slice lands only after the timetable slice it reuses. There are 69 acceptance criteria; every owner question (CR-UI-1, QU-1 to QU-7) is decided (section 15).

---

## 1. Goal and principles

**Goal:** a workstation where a quant can:
- scan the universe and its pairs;
- see co-movement structure and how it shifts;
- line events up against prices;
- note a question;
- reproduce exactly what was seen;
- hand a candidate to proper validation.

All of that without the site ever saying what to trade.

| # | Principle | What it means in the UI |
|---|---|---|
| P1 | Data, not verdicts (D-2) | Measured past values, windows and counts only. No score, rank number, signal, threshold band, forecast or colour that judges |
| P2 | Discovery here, validation there | The section describes. Robust z-scores with bands, percentile transforms, tests, CPCV and DSR live in the quant platform (Steps 2, 5, 6), reached by export or deep link |
| P3 | Honest denominators | Every statistic shows its n, coverage, missing count and window. The event-aligned view shows overlapping windows. The journal shows how many cohorts were looked at |
| P4 | Reproducible by construction | Every view's state is in its URL, including "as known on". Exports carry fingerprints, so a pattern found today can be rebuilt bit for bit |
| P5 | Position before colour | Values are read by position on aligned scales (Cleveland and McGill). Hue is reserved for the long and short legs (timetable Q1). Missing data is hatched |
| P6 | One grammar across views | One time axis, one crosshair, one fixed readout strip, one set of closed-code phrases, one link grammar between views |

---

## 2. The research, checked

### 2.1 Adopted

| # | Research item | Here |
|---|---|---|
| U-A1 | Paper (`#fffdf8`) / Dusk (`#1d1b18`) grounds and the locked inks; extension tokens for surfaces, control borders (SC 1.4.11), row tints and focus ring | 5.1 (every value re-verified) |
| U-A2 | Shared shell with an active-pair bar (long: continuous 3 px edge; short: dashed edge; swap button) | 4.1 |
| U-A3 | Fixed single-line readout strips written by `textContent` in rAF, replacing floating tooltips (SC 1.4.13) | 6.1 |
| U-A4 | Progressive disclosure: one control deck, the canvas, then tabs and drawers | 7 |
| U-A5 | Cleveland aligned range tracks next to numeric columns; inline sparklines with true null breaks | 6.4, 6.5, 7.1 |
| U-A6 | Seriated co-movement matrix (angular order of eigenvectors, Friendly 2002) instead of alphabetical order | 7.3 |
| U-A7 | Column groups switched by keys 1 to 4, to stay within visual working memory | 7.1 |
| U-A8 | Coin detail drawer: right panel on desktop, bottom sheet under 768 px | 7.6 |
| U-A9 | Pair workbench in two columns, with the prepared slot for the timetable's compact view (Q4, Slice 5) | 7.7 |
| U-A10 | Supply tab price-date label now, point-in-time later (PT-Supply-PIT after Timetable Slice 6) | 7.7, 12 |
| U-A11 | 375 px as a design anchor; 1440, 1024 and 768 px layouts | 10 |
| U-A12 | axe with tags `wcag2a`, `wcag2aa`, `wcag21a`, `wcag21aa`, `wcag22a`, `wcag22aa` (needed for target size 2.5.8) | 11 |
| U-A13 | Pure ASGI Server-Timing for heavy read routes | 9.2 (from Slice 1a 4.11) |
| U-A14 | Quant Mode (Q): navigation collapsed, `FreshnessStrip` as a 28 px line, every guarded component still mounted | 4.3 (rev 2, owner decision QU-6); section-scoped until quant Steps 3 and 4 |
| U-A15 | Draggable two-column Pair workbench (68 / 32, 72 / 28 in Quant Mode) | 6.13, 7.7 (rev 2, owner decision QU-2): dependency-free splitter plus presets |
| U-A16 | LayerChart v2 subpath imports (`layerchart/svg`, `layerchart/canvas`) to trim the islands bundle | 9.1 (rev 2): measured in PT-UI-0, adopted where the bundle shrinks |
| U-A17 | A Headlines workspace tab | 7.9 (rev 2, owner decision QU-3) |

### 2.2 Corrected

| # | The research says | The facts | This spec |
|---|---|---|---|
| U-C1 | The no-verdict lists include buy, sell, expected, likely, will, edge, opportunity, abnormal | The gate's real lists are `FIELD_WORDS` (sentiment, score, rank, signal, verdict, rating, confidence, bullish, bearish, recommend, suggest, pick, leader, laggard, outperform, importance, pressure, overhang, resilien), `VALUE_WORDS` (adds aggressive, passive, buying, selling, dumping, accumulation) and `COMOVE_WORDS` (decoupl, decorrelat, alpha, opportunit, strong, weak, will move, likely) (`no_verdict.py:27-30, 106`). "Expected", "abnormal" and "edge" are banned only in the timetable's study copy (frozen TT-62) | Names below are checked against the real lists; the stricter copy list of TT-62 applies to every discovery view |
| U-C2 | "Pearson r, 95% confidence interval" in the Screen's co-movement group | "confidence" is a `FIELD_WORDS` entry; the repo already calls it "95% range (Fisher z)" (`CorrValue.low/high`, `models/pair_trading/screen.py:75-78`) | UI label "95% range"; fields `low`, `high` as today |
| U-C3 | Future dock with `robust_z`, `pct_rank`, `kalman_beta` | `pct_rank` contains "rank" and outputs a field named `rank` (Step 2 spec); `robust_z` ships static bands ±2 and ±3, `pct_rank` bands 10/90: thresholds are verdicts under D-2 | The section never embeds banded transforms. It hands series to the quant workspace (8.8). The section's own "position in history" measure is `share_below` with no band (6.4) |
| U-C4 | Five-step monochrome matrix scale (`#fffdf8 … #52483e`) | Re-measured: adjacent steps differ by 1.17, 1.25, 1.50 and 4.00 contrast, so the last step jumps and the first three blur | An OKLab-even ramp with adjacent contrasts 1.61 to 1.93 on Paper and 1.70 to 1.95 on Dusk (5.2) |
| U-C5 | TanStack Table v9 and TanStack Virtual for the Screen; `react-resizable-panels` for the split | The versions exist (npm, 12-12-26: `@tanstack/react-table` 9.3.1, `@tanstack/react-virtual` 3.14.34, `react-resizable-panels` 4.27.2), but the Screen has about 74 rows. Long lists (pair scan, ledger) are server-paged at 100, so nothing needs virtualising; the split needs single-click presets anyway (SC 2.5.7) | Owner decision QU-2 (hybrid): native `<table>` with `aria-sort` and server paging, so no TanStack; the Pair workbench keeps smooth drag resizing through a dependency-free splitter (6.13) beside the preset buttons and `[` / `]` keys. No new runtime dependency |
| U-C6 | Lightweight Charts v5.2.1 for future N-pane stacks | npm latest is 5.4.0 (12-12-26) | Deferred to quant Steps 3 and 4 (8.9); version re-checked then |
| U-C7 | Build Quant Mode (Q), Cmd+K and an epoch bus now, scaled site-wide later | Quant Step 2's own scope note puts "frontend charting, pane sync, Quant Mode, saved workspaces, keyboard flows" in Steps 3 and 4 | Owner decision QU-6: the section ships Quant Mode now, CSS only and scoped to the section (4.3), with the keymap, jump palette, epoch bus and `data-pt-dense`. Site-wide rollout, N-pane charts and saved workspaces stay in Steps 3 and 4, which adopt the same `data-quant-mode` attribute (8.9) |
| U-C8 | Reuse Slice 1a's `async def` pattern for `/screen`, `/screen/co-movement`, `/pair` | These routes read bars through DuckDB on each call (disk I/O) | Only I/O-free snapshot routes are `async`; bar routes stay sync `def` (9.2; Slice 1a C-12) |
| U-C9 | Register routes in `test_universe_router.py` | No such file; the guards are `PAGE_ROUTER_CONTRACTS` (`test_freshness_coverage_guards.py:45`; `screen.py` and `pair.py` registered) and the per-router tests | New page routes stay in existing router files; tests in `test_screen_router.py` and `test_co_movement_router.py`. One exception: the section export gets `routers/pair_trading/export.py`, registered as a utility router (8.6, 9.2) |
| U-C10 | `/pair-trading` has workspace tabs Screener, Co-Movement, Conditions, Universe, Headlines, Collection | Today it is one page: `ConditionsStrip`, then `CoinTable` with the `ScreenView` chart and co-movement columns; `HeadlinesLane` and `SectionStatus` sit in the section layout on every route (`app/pair-trading/layout.tsx`, `page.tsx`) | Owner decision QU-3: six tabs, Screen, Pairs, Co-movement, Conditions, Headlines and Coverage (Coverage merges Universe and Collection, 7.5). The lane leaves the bottom of every route; Phase 05b AC-10's placement is lifted and its content rules kept (7.9, 18) |
| U-C11 | Several `[BRIEFING-ZIP SYNC]` tags (component names, field names) | Most are resolved here from the code: section 3 inventory | Closed in PT-UI-0 (12-12-26): the nine tags are closed from main `545e24d`, and every pain point of the briefing's `07-goals-pain-points.md` is traced to a slice and criterion; the 15 gaps found are spec changes in revision 2.2 ([report](pt-ui-0/PT-UI-0_repo-checks_12-12-26.md), sections 3 and 5; UI-54) |

---

## 3. The section as built (`main` at `ce42f49`, re-checked at `545e24d`)

| Layer | What exists |
|---|---|
| Routes | `/pair-trading` (Screen), `/pair-trading/pair`, `/pair-trading/timeline` (`lib/pair-trading/views.ts`) |
| Shell | `layout.tsx`: title, `FreshnessStrip domain="pair_trading"`, `SectionStatus`, `SectionNav` (keeps the query across views), `UniverseProvider`, `SelectionBar`, the view, `HeadlinesLane`, one `CoinGeckoAttribution`; leg inks set once as `--pt-ink-*` (`chart-ink.ts`) |
| Screen | `ConditionsStrip withMarket`; `ScreenProvider` + `CoMoveProvider`; `CoinTable` (symbol, name, market-value position, narratives, since-anchor, market columns, co-movement columns, price source, leg buttons) with `ScreenView` (`ScreenChart`, segmented `returns` / `co-movement` chart tab) |
| Pair | `ConditionsStrip`, then `PairView`: ratio chart and legs chart (island `pair-trading-ratio.svelte`), `SinceAnchorBox`, `ContextBlock`, the 48 h inset, `ActivityTable` (11 columns), an "Events in this window" box with a "Placeholder" badge; then `LegEvidencePanel` (per leg: Next unlocks, Tagged headlines, Other supply evidence with `EvidenceBlock`, Narrative, Dated events; and the compact strip). `SupplyBlock` and `CoMoveBlock` render in the coin drawer (`CoinDetail`) |
| Timeline | Phase 07 components (`TimelineSection`, swimlanes SVG, brush, ledger, inspector) |
| Selection | `lib/pair-trading/selection.ts`, frozen after Phase 01: `long`, `short`, `narr`, `anchor` (`day`, `week`, `month`, `bars:n`, or an instant), `tf`, `mode` (`usd`/`btc`), `wl`, `n`, `chart` (`returns`/`co-movement`), `cm` (`1h`, `4h` or `1d` with `7d`, `30d` or `90d`; `1d-7d` not offered) |
| API | `/screen`, `/screen/co-movement`, `/screen/co-movement/grid`, `/pair`, `/pair/activity`, `/pair/context`, `/headlines`, `/conditions`, `/conditions/market`, `/conditions/aggregate-prices`, `/supply/unlocks`, `/supply/unlocks/revisions`, `/supply/coverage`, `/supply/evidence`, `/section`, `/universe`, `/identity`, `/collection`, `/timeline`, `/evidence` |
| Client | `web/lib/api/pair-trading/client.ts`: one `getJson(path)` with a fixed 10 s timeout; errors are English strings that include the path, which the views print verbatim |
| Measures already served | Since-anchor change per coin; `corr_btc` (7 d, window, 90 d), `corr_btc_change_vs_90d`, `beta_btc`, `residual_vol_per_day`, `ratio_vol_per_day`, `corr_with_leg`, each with `WindowSpan` (bars used and expected); pair `ratio_change`, leg changes, fixed-amount result, `corr_legs`, `pair_spread_vol_per_day`; conditions `btc_vs_average`, `share_above_average`, `return_dispersion`, `co_movement`, `relative_volume`, `relative_trade_count`, `volatility` |
| Dependencies (web) | Next 15.0.3, React ^19.0.0, Tailwind ^4.3.3, Skeleton (+React) ^5.0.1, Svelte ^5.57.1, LayerChart ^2.5.0, d3-scale ^4.0.2, Playwright ^1.48.0, Vitest ^2.1.4 |
| Gates | `freshness-coverage-guard.test.ts` (`FreshnessStrip` on every page, `ChartStatus` in every `*Chart.tsx`), `contrast.spec.ts`, `PAGE_ROUTER_CONTRACTS`, no-verdict gate, per-router tests |

---

## 4. Information architecture

### 4.1 Shared shell (`app/pair-trading/layout.tsx`)

```
┌ Pair Trading ─────────────── FreshnessStrip · section status ▾ ─────────────── [Q quant mode] ┐
│ [Screen] [Pair] [Timeline]        ▌LONG ARB  ⇄  ┆SHORT OP   anchor month   as known on: live │
│ Headlines: 14 stored in the last 24 h ›                [⌘K] [Journal 3] [Export ▾] [dense]   │
├───────────────────────────────────────────────────────────────────────────────────────────────┤
│ view                                                                                           │
├───────────────────────────────────────────────────────────────────────────────────────────────┤
│ Data provided by CoinGecko (once)                                                              │
└───────────────────────────────────────────────────────────────────────────────────────────────┘
```

- The active-pair bar is the existing `SelectionBar`, restyled: long with a continuous 3 px edge, short with a dashed edge, swap button `⇄`. It reads and writes only through `selection.ts`'s public API.
- `SectionStatus` collapses to one line with a disclosure. `FreshnessStrip` and every `ChartStatus` stay mounted (guard).
- **View tabs** (`SectionNav`): today three links with no styling, which read "ScreenPairTimeline". They become a tab row: each link at least 24 px high with at least 8 px between links, the current view marked by a 2 px underline in `--an-ink-1` and bold weight (not by colour alone), `aria-current="page"` and the kept query as today.
- **First-content budget:** at 1440 × 900 the top of the view's first chart or table is at most 400 px below the top of the page, 340 px in Quant Mode (UI-59); today the Screen chart starts about 1,100 px down (briefing). Every shell row that is not the view stays one line high.
- **No headline lane at the bottom of any route** (owner decision QU-3). The shell shows one line instead: the count of headlines stored in the last 24 hours, per the lanes' own runs, linking to the Headlines tab (7.9). On the Pair page the line links to the evidence Headlines tab. The count comes from `/headlines`; it is a count, never a selection.
- **"As known on"** is section-wide: one control writes one URL key, the timetable's own `tl_asof` (frozen 4.5), parsed by the timetable's exported parser on every page, so a link between views keeps it. It applies to the Timeline, the Pair page, the Screen events group, the pair scan, the matrix and exports. Views that read only live data (the Screen's change and co-movement columns) show "live values; 'as known on' does not apply here" in their `ChartStatus` instead of hiding the control. The banner reads exactly as frozen 4.5. The control appears once Timetable Slice 2 has merged; before that the parser accepts and keeps the key, and the control is absent (12, UI-10).
- Journal and Export (8.4, 8.6) live in the shell, so they work from every view.
- **Quant Mode** (4.3) is a pill in the top bar and the `Q` key.

### 4.2 Views

| Route | Tabs or panes | URL keys |
|---|---|---|
| `/pair-trading` | Market context bar (7.1), then tabs Screen (default) · Pairs · Co-movement · Conditions · Headlines · Coverage; coin drawer from any coin name | selection keys + `pt_tab`, `pt_cols` (column group), `pt_set` (pair-scan set), `pt_cmo` (matrix order), `pt_cmd` (matrix difference), `pt_coin` (open drawer), plus the shared `tl_asof` |
| `/pair-trading/pair` | Workbench: canvas column (deck, readout, ratio / legs / spread-standardized, L1b strip, compact timetable from Slice 5) and evidence column (Context · Activity · Supply · Headlines · Events) | selection keys + `pt_canvas`, `pt_split` (canvas share in percent, 40 to 80, or `full`; default 68, 72 in Quant Mode), `pt_ev`, plus the timetable's `tl_z_l`, `tl_hedge`, `tl_z_fit`, `tl_l1b` for the shared channels and `tl_asof` |
| `/pair-trading/timeline` | Frozen | `tl_*` (frozen) |

- `selection.ts` stays frozen. New keys are parsed by a new pure module `lib/pair-trading/view-params.ts` with the same rules: total, a bad value dropped and named in notes, never guessed.
- Quant Mode is a device preference, not view state, so it is not in the URL (4.3); a permalink reproduces the same data in either mode.
- The timetable's `tl_*` keys keep their own parser; the Pair page reads the four shared `tl_*` channel keys, and every page reads `tl_asof`, through the timetable's exported parser, so all pages agree.

### 4.3 Quant Mode (owner decision QU-6)

CSS only, scoped to the section, ready for quant Steps 3 and 4 to adopt site-wide.

- **Switch:** the `Q` key or the "Quant mode" pill (`aria-pressed`). A client component in the section layout sets `data-quant-mode="true"` or `"false"` on `<html>` and stores the choice in `localStorage` (`pt.quantMode`). It removes the attribute when the section unmounts, so other sections are never affected. A small inline script at the top of the section layout applies the stored choice before the section paints; the layout shift on a hard load is part of the perf record (CLS < 0.1).
- **Width ≥ 1024 px only.** Below 1024 px the rail is already a top bar or the layout is stacked, and Quant Mode changes nothing.
- **What changes** (rules in `pair-trading.css`, all keyed on `html[data-quant-mode="true"]`):
  - `.app-shell` columns become `0 1fr`; `.app-rail` gets `visibility: hidden`, zero width, padding and border. `visibility: hidden` takes the rail out of the tab order and the accessibility tree while `AppNav` stays mounted. The skip link still works.
  - `FreshnessStrip` shows only its `freshness-strip__bar` line (badges and clock) at 28 px; its alert items fold behind a count button. The schema-drift alert (`role="alert"`) is never folded.
  - `SectionStatus` shows its one-line summary only; the disclosure still opens it.
  - Pair workbench default split 72 / 28 instead of 68 / 32 (7.7); the Screen table takes the freed height.
- **What never changes:** `AppNav`, `FreshnessStrip`, every `ChartStatus` and the one `CoinGeckoAttribution` stay in the DOM (`freshness-coverage-guard.test.ts` stays green, and an E2E checks the DOM in both modes).
- **Measured on the repo's CSS at 1440 px** (`--rail-w: 214px`, `.app-main` padding 16 px): content width 1,194 px normally and 1,408 px in Quant Mode, 214 px more (+17.9 %). The Pair canvas grows from about 812 px (68 %) to about 1,014 px (72 %); the evidence column stays near 380 to 395 px. The research's +224 px assumed a 208 px rail and 24 px margins.
- **Single-key shortcut rule:** `Q` follows the section keymap (8.7): off in text fields and dialogs, and single-key shortcuts can be turned off in the key list (SC 2.1.4).
- **Hand-over:** quant Steps 3 and 4 move the switch into a site-wide `QuantModeProvider` in `web/app/layout.tsx` and keep the attribute name, the CSS and these tests.

---

## 5. Design system

### 5.1 Tokens (verified 12-12-26 with WCAG 2.x relative luminance; `pt-ui-0/scripts/tokcheck_pt-ui-0.py`: 26 pairs, 0 failures)

| Token | Paper | Dusk | Contrast (Paper / Dusk) | Rule |
|---|---|---|---|---|
| `--an-bg` (locked) | `#fffdf8` | `#1d1b18` | ground | Every plot and page ground |
| `--an-ink-1` (locked) | `#27211c` | `#f6eee3` | 15.64 / 14.94 | Primary text and figures; both-legs items with the double ring |
| `--an-ink-2` (locked) | `#55483d` | `#d7ccbe` | 8.68 / 10.86 | Secondary text, other coins |
| `--an-ink-3` (locked) | `#65594d` | `#b8aa98` | 6.69 / 7.56 | Units, timestamps, hatch lines |
| `--pt-ink-long` = `--series-1` (locked) | `#2463a0` | `#6db3f2` | 6.13 / 7.68 | Long leg only, with continuous edge |
| `--pt-ink-short` = `--series-7` (locked) | `#8a6000` | `#eab849` | 5.50 / 9.37 | Short leg only, with dashed edge |
| `--sh-0` (site, page ground) / `--sh-1` (site, raised) | `#f3eee5` / `#f9f5ed` | `#24221f` / `#2d2a26` | ink-1 13.76 / 13.79 on `--sh-0`, 14.62 / 12.41 on `--sh-1`; ink-3 5.88 / 6.98 and 6.25 / 6.28 | Page ground (`--sh-0`); decks, readout strips, sticky headers, drawer header (`--sh-1`); row hover on a plot-ground table (`--sh-0`) |
| `--sh-rule-soft` (site) | `#ded4c7` | `#454039` | 1.44 / 1.67 (decorative only) | Table rules, gridlines; never the only cue |
| `--control-rule` (site) | `#7a6c5e` | `#b0a08e` | 5.00 / 6.76 on `--an-bg`; 4.40 / 6.24 on `--sh-0` (≥ 3:1, SC 1.4.11) | Buttons, inputs, chips, handles, splitter |
| `--pt-tint-long` / `--pt-tint-short` | `#eef4fa` / `#fbf4e2` | `#1b2836` / `#2f2718` | long ink on tint 5.63 / 6.68; short 5.10 / 8.04 | Rows of the chosen legs, with the edge |
| `--focus` (site) | `#27211c` | `#f6eee3` | 15.64 / 14.94; at least 12.41 on every surface and tint | 2 px `:focus-visible` outline, 2 px offset. Not a blue ring: blue is the long leg's hue |

Rules:
- **Hue** means leg only (timetable Q1).
- **Shape** means event kind.
- **Outline** means date basis.
- **45° hatching** means missing or not retained, with the closed-code phrase: 6 px pitch for history that does not exist, 4 px for collection gaps.
- Violet stays excluded (CVD distance to the long ink is below 0.25; frozen 8.2).
- Numbers use `font-variant-numeric: tabular-nums`, right-aligned, with fixed decimals per unit.
- **Two new tokens only:** `--pt-tint-long` and `--pt-tint-short`, defined in `pair-trading.css`. Every other row above is an existing site token; `globals.css` gains or changes no token (briefing rule: its tokens change only with owner approval).
- **Dusk on every plot:** every plot stage in the section (Screen chart, scatter, matrix, Pair canvas and inset, distribution strip, drawer sparklines) carries `data-board-surface="comparison"`, as the Timeline stages have since Phase 07 EVL, so its `--an-*` ground turns dark in Dusk. Today only the Timeline and the evidence strip do; the Screen and Pair plots stay light inside dark cards (briefing). The site navigation's own Dusk colour is site-wide and out of scope; Quant Mode hides it inside the section.

### 5.2 Matrix ramp (owner decision QU-1)

Magnitude |r| by lightness on one warm-neutral hue, five steps evenly spaced in OKLab lightness (`references/prototypes/ramp.py`):

| Step | Paper | Dusk |
|---|---|---|
| 0 (\|r\| < 0.2) | `#fffdf8` | `#1d1b18` |
| 1 | `#cecac4` | `#45413b` |
| 2 | `#a09a92` | `#726c62` |
| 3 | `#736c63` | `#a39a8c` |
| 4 (\|r\| ≥ 0.8) | `#4a4138` | `#d6cab9` |

- Adjacent-step contrast: 1.61, 1.71, 1.86, 1.93 (Paper) and 1.70, 1.95, 1.87, 1.72 (Dusk). The darkest step against the ground is 9.82 / 10.64.
- Bins are equal-width in |r|, fixed and stated in the legend; they are not thresholds, because no bin is named or coloured as good or bad.
- **Sign** is shown by a fine hatch on negative cells: 135° lines, 1 px, 3 px pitch, drawn over the cell's fill. Missing data keeps its own grammar (45° hatch at 6 px or 4 px pitch on the bare ground, with the closed-code phrase), so the two never look alike: different angle, different pitch, and a missing cell has no fill.
- **Hatch colour** follows the fill, so the hatch stays visible on every step (computed, `references/prototypes/hatch.py`):

| Step | Paper hatch | Contrast on the step | Dusk hatch | Contrast on the step |
|---|---|---|---|---|
| 0 | `--an-ink-1` | 15.64 | `--an-ink-1` | 14.94 |
| 1 | `--an-ink-1` | 9.75 | `--an-ink-1` | 8.81 |
| 2 | `--an-ink-1` | 5.70 | `--an-ink-1` | 4.52 |
| 3 | `--an-bg` | 5.10 | `--an-bg` | 6.18 |
| 4 | `--an-bg` | 9.82 | `--an-bg` | 10.64 |

  Every step is at least 4.5:1, above the 3:1 that SC 1.4.11 asks of graphics.
- **Difference mode** (`pt_cmd`, 7.3): Δr = r(now) − r(90 days earlier) lies in [−2, 2]. Magnitude |Δr| uses the same five fills with fixed bins, stated in the legend: step 0 below 0.15, step 1 from 0.15, step 2 from 0.30, step 3 from 0.45, step 4 from 0.60. A fall in r (Δr < 0) carries the sign hatch. No bin is named, and the exact Δr is in the readout strip and the twin table. Hue stays reserved for the legs (timetable Q1).
- Every value is also in the readout strip and the twin table (SC 1.4.1).

### 5.3 States

- **Loading:** a skeleton with the shape of the content at once, never a spinner over data.
- **Slow:** after 3 s the block's head reads "Still loading, 4 s" (the seconds counted, written by `textContent`, announced once in the polite live region). A request never fails silently at a cap.
- **Failed:** one note per block, in plain words: "Trading activity did not load: the server did not answer within 10 s." (or "answered with an error", or "could not be reached"), with the time in UTC and a Retry button. The technical text (path, status, detail) sits in a closed "Technical details" disclosure. The last good data stays under the note, dated. Cells and rows never repeat the failure: they show the short "not loaded" mark on the 4 px hatch, and the block's note explains it.
- **Typed errors:** `web/lib/api/pair-trading/client.ts` throws `PairTradingFetchError {kind: "timeout" | "http" | "network", path, status, detail, timeoutMs}` instead of a bare string, and `getJson(path, {timeoutMs?, signal?})` takes an optional timeout (default 10 s, unchanged) and an outer abort signal. No request shape changes.
- **Load order:** the view's own data requests start first. The section status sources start after the first of them settles, and `/collection` (8.2 s cold, briefing B-i) loads only when the Collection disclosure or the Coverage tab opens.
- **Empty:** a named empty state with the closed-code phrase.
- **Stale:** `ChartStatus` and the section status.
- Reduced motion makes every transition instant.

### 5.4 Time

- Every time the section prints is UTC with the suffix ("2026-12-11 16:00 UTC"), as the timetable prints it (frozen 4.5). URL keys hold UTC instants only.
- The readout strip adds the device's local time for the bar under the pointer, in `--an-ink-3` ("16:00 UTC · 17:00 Brussels"), from `Intl.DateTimeFormat().resolvedOptions().timeZone` with the zone's city name. It is formatting only: never a key, never sent to the API.
- The site's `FreshnessStrip` keeps its Brussels clock as it reads today ("Brussels 14:40 CET"); it is site-wide and untouched. So the two clocks on screen always carry their zone (briefing: "two time zones on one screen").

---

## 6. Shared primitives (`web/components/pair-trading/shared/`)

One library for both specs. Timetable Slice 1b creates the first two pieces here, not in `timeline/` (CR-UI-1).

| # | Primitive | Contract | Used by |
|---|---|---|---|
| 6.1 | `ReadoutStrip` + `useReadout` | One line; slots written by `textContent` in one rAF; no React render per pointer move; shows the closed-code phrase where a value is missing | Timetable (frozen 3.10), Screen chart, Pair canvas, matrix, scatter |
| 6.2 | `useCrosshair` | Passive `pointermove`, latest clientX in a ref, rAF reads it, inverts the scale, binary search on sorted x (frozen 10.5) | Every time chart and the scatter |
| 6.3 | `createEpochSync` | One per page: `{rangeMs, cursorMs, anchorMs, asofMs}`; subscribers get changes in rAF; integer UTC milliseconds only; never React state for the cursor. **Island contract:** each LayerChart island's handle gains `setCursor(epochMs \| null)` next to `update()`, and its props gain `onCursor(epochMs \| null)`. The React wrapper subscribes the handle to the bus; the island calls `onCursor` from its own pointer handler, at most once per frame. Neither path updates props or React state (9.1) | Timetable, Pair canvas, L1b strip, compact timetable, the three Pair Trading islands |
| 6.4 | `RangeTrack` | Aligned dot on a min-to-max line with a q25 to q75 box. Python sends `{min, q25, median, q75, max, n}` and the value; no band colour; optional `share_below` text ("62 % of this pair's z values in the past 365 days were lower") | Screen columns, pair scan, Pair context, distribution strip |
| 6.5 | `Sparkline` | SVG path with real breaks at `null`, isolated valid point as a 3 px dot, shared y scale per column (stated), hatch for not-retained | Screen, pair scan, coin drawer |
| 6.6 | `HatchDefs` | One `<defs>` with the 6 px and 4 px patterns per theme | Every SVG |
| 6.7 | `LegEdge` | 3 px edge: continuous (long), dashed 2/2 (short), double ring (both legs) | Rows, chips, marks |
| 6.8 | `MatrixCanvas` | Canvas cells plus an SVG overlay for labels, focus and the leg outline; keyboard cell navigation; twin table | Co-movement tab |
| 6.9 | `Drawer` | Skeleton v5 Dialog (Zag): right 420 px from 1024 px, bottom sheet up to 85 dvh under 768 px; focus trap only while modal; Escape closes and returns focus | Coin drawer, inspector on small screens, the activity table (7.7) |
| 6.10 | `links.ts` | Pure builders for every cross-view link (8.1); tested round-trip | Everywhere |
| 6.11 | `ExportMenu` | One menu; formats JSON, CSV, Parquet; manifest as frozen 5.6 plus a `view` field; Timeline calls `/timeline/export`, other views `/api/pair-trading/export` | Every view (8.6) |
| 6.12 | `JournalTray` | 8.4 | Shell |
| 6.13 | `Splitter` | Dependency-free (about 100 lines). WAI-ARIA window splitter: `role="separator"`, `aria-orientation="vertical"`, `aria-valuenow` / `aria-valuemin` 40 / `aria-valuemax` 80, `aria-controls` on the canvas. Pointer capture on `pointerdown`, the width written in rAF as a CSS variable (no React render while dragging), committed on `pointerup`. Arrow keys move 1 %, Shift + arrow 10 %, Home and End go to 40 and 80, Enter toggles full canvas. The committed value goes to `pt_split` and to `localStorage` as the default for new visits. A 24 px hit area with a visible 2 px rule in `--control-rule` | Pair workbench |
| 6.14 | `MarketContextBar` | One passive line where the width allows (at most 32 px); whole figures wrap to a second line rather than being cut or covered by the button (owner 19-12-26), from the existing `/conditions` response: BTC against its average, share of coins above their average, return dispersion, co-movement and volatility, each with its window and the closed-code phrase where missing. A button opens the Conditions tab. No colour by value | `/pair-trading`, the Pair page (7.7) |

---

## 7. Views

Each view has the same three zones: a one-line control deck; the canvas or table with its readout strip and `ChartStatus`; then tabs or drawers.

### 7.1 Screen tab

- **Market context bar** (6.14) sits above the tabs on every `/pair-trading` tab, so the market's state stays in view while scanning, now that `ConditionsStrip` moves to the Conditions tab (7.4). It reuses the one `/conditions` request that tab makes.
- **Table:** a native `<table>`, sticky header with `scroll-padding-top` (SC 2.4.11), `aria-sort` on sortable headers, no rank numbers. Two pinned columns: coin, with its leg edge and quick "Long" and "Short" buttons (words, not today's "L" / "S"; 24 px minimum, each with its leg edge), and an inline sparkline of the since-anchor line. Then one of four column groups (keys 1 to 4, or chips):

| Group | Columns (served today unless marked new) | Encoding |
|---|---|---|
| 1 Change | since-anchor change (USD or BTC mode), window and first bar, own-start note | value + `RangeTrack` over the cross-section |
| 2 Co-movement | `corr_btc` (window, 7 d, 90 d) with 95 % range, `corr_btc_change_vs_90d`, `beta_btc`, `residual_vol_per_day`, `corr_with_leg` | values + `RangeTrack`; range as `low`–`high` text |
| 3 Liquidity and volatility | markets per venue (never summed), `ratio_vol_per_day`, bar coverage per interval (new: bars used / expected from `WindowSpan`) | coverage as a muted proportion bar with the count |
| 4 Events and supply (new) | stored headlines in the window by family, next scheduled unlock date, unlock size as % of circulating with its price date | counts and dates only; no countdown; `headlines_not_retained` before the cutoff |

- **Coin list head:** the registry summary (today one run-on sentence, "Registry rows (before approval): Binance USD-M 51 verified, 3 unverified, 18 without a row · …") becomes a short list, one line per venue: "Binance USD-M: 51 verified · 3 unverified · 18 without a row". A failed co-movement or market request shows one note above the table (5.3), and its cells show the "not loaded" mark, never "not loaded (failed at …)" in every row as today.
- **New fields come from Python:**
  - Unlock sizes in group 4 are the read model's live values, or its `tl_asof` values from the supply history (Slice 1a 4.6.1), so the Screen and the timetable print the same size for the same date.
  - Group 4 is computed from the Slice 1a read model on `manager.current` (`select` + `bincount` per coin; the next scheduled unlock per coin from the live revision rows), so it costs no disk I/O. PT-UI-2 adds the two helpers to `timeline_select.py` with their own tests; Slice 1a builds neither (its 4.7).
  - The cross-sectional `{min, q25, median, q75, max, n}` per column is a new `distribution` block in `ScreenResponse` and `CoMoveResponse`.
- **Scatter panel** (collapsible, 220 px): X and Y chosen from the served columns. Python sends the values; the client places points. Points of the legs carry their inks. Brushing selects rows and selecting rows highlights points. The readout strip shows the coin and both values. No fitted line.
- **The existing `ScreenView` chart** (since-anchor lines, `returns` / `co-movement` chart tab) stays above the table and gains the readout strip.

### 7.2 Pairs tab (new): the pair scan

The view for finding pairs worth a closer look, described only.

- **Set:** the chosen legs plus up to 30 coins picked by narrative, search or the Screen's current filter (`pt_set`). That is at most 435 pairs, ordered long/short as the user picks; the scan shows each unordered pair once with a ⇄ link.
- **Per pair** (Python; the scan's `tf` is 1d or 4h; `share_below` always uses daily values):

| Column | Definition | Source |
|---|---|---|
| `corr_legs` 20 / 60 / 90 d | Pearson r of bar returns, 95 % range, bars used and expected | Phase 04 `corr_legs` logic |
| `corr_change_20d_vs_90d` | r(20 d) − r(90 d) | same |
| `spread_vol_per_day` | sd of log-spread returns per day | Phase 04 `pair_spread_vol_per_day` |
| `spread_standardized` | Latest z of the log spread, window L (20/60/90), hedge `unit` or `ols`, fit timing `same` or `prior` | Timetable 5.1 (`timeline_context.py`: trailing window, exact centred moments) |
| `share_below` (daily) | Share of the pair's own **daily** z values (1d bars, same L, hedge and fit timing) with closes in the trailing 365 days that are below the latest daily z; ties count half. The column header says "daily" at every `tf` | Python; `null` with the new code `distribution_short_history` when fewer than 180 of those days have a z value |
| `hedge_ratio` | β of ln long on ln short over L | Timetable 5.2 |
| `ratio_change_since_anchor` | Since-anchor ratio change | Phase 04 |
| coverage | Bars used / expected for the pair | Phase 04 rule (≥ 80 %) |

- **New closed code** in `PAIR_TRADING_CLOSED_CODES` (`api/data/supervisor_adapters.py:758`): `distribution_short_history`, phrase "fewer than 180 days of z values in the past 365 days". It is separate from `context_short_history`, which keeps meaning "fewer than L days of history" for `spread_standardized` in the same row.
- **As known on:** with `tl_asof`, every bar read by the scan is truncated to `ts_close_utc ≤ asof` before any window is formed; the latest values are those at the last close at or before `asof`.
- **Behaviour:** server-paged (100), sortable by any column (Python orders, as the ledger), with nulls last and their codes. No rank numbers, no "top pairs" wording. Each row has a sparkline of the ratio, a `RangeTrack` for `share_below`, and links "Open pair", "Open in timetable", "Add to journal".
- **Endpoint:** `GET /api/pair-trading/screen/pairs?set=&tf=&z_l=&hedge=&z_fit=&sort=&dir=&page=&asof=`. Cached by `(set, tf, params, asof, bar fingerprints)`; the daily `share_below` part is cached by the daily bar fingerprints alone, so it is computed at most once per new daily bar.
- **Cost** (measured in this container with the frozen 5.1 method, centred moments over `sliding_window_view`): `share_below` for 435 pairs over 365 daily z values with `ols` and L = 90 takes 219 ms cold. Pinning it to daily values avoids the 4h case (435 pairs × 2,190 bars × 540-bar windows, about 514 million operations), which would not fit the budget. The other columns need only the latest window per pair. **Budgets:** ≤ 2 s cold and ≤ 50 ms warm per page, for 435 pairs at both `tf = 1d` and `tf = 4h` (recorded, UI-24). The route stays sync `def` (it reads bars). Its path joins `COMOVE_PATHS` and its models join `COMOVE_MODELS` (`no_verdict.py:107-111`), so it is checked with `COMOVE_WORDS` as well as the two base lists.

### 7.3 Co-movement tab (new matrix)

- **New, next to the existing grid.** `/screen/co-movement/grid` stays as it is: one coin's 3 × 3 table of r against BTC (1h, 4h, 1d × 7, 30, 90 days) plus its rolling line, used by the coin drawer (`routers/pair_trading/screen.py:57-61`). The matrix is the coin × coin table for one window. Neither replaces the other.
- **Matrix:** all coins of the current set (up to 74) at the chosen `cm` (`1h|4h|1d` × `7d|30d|90d`, the existing key). Python computes pairwise Pearson r with pairwise deletion and the Phase 04 coverage rule; pairs below coverage are hatched with `window_coverage_below_80pct`.
- **Order** (`pt_cmo`), computed in Python:
  - `aoe` (default): angular order of the first two eigenvectors of the r matrix, missing pairs set to 0 for ordering only (stated), ties by symbol;
  - `cluster`: average linkage on 1 − r with optimal leaf ordering (`scipy.cluster.hierarchy`, installed through `statsmodels`);
  - `symbol`: A to Z by symbol. (Not `alpha`: "alpha" is a `COMOVE_WORDS` entry, and the co-movement copy checks scan rendered text and payload strings.)
- **Difference mode** (`pt_cmd`): Δr = r(window ending now) − r(the same window ending 90 days earlier), drawn with the fixed |Δr| bins and the sign hatch of 5.2. Both windows must pass the coverage rule, else the cell is hatched as missing with `window_coverage_below_80pct`. This shows where structure moved, not where to trade.
- **As known on:** with `tl_asof`, bars are truncated to `ts_close_utc ≤ asof`, and "now" means the last close at or before `asof`.
- **Interaction:** hover writes the readout strip ("ARB × OP · r 0.71 · 95 % 0.63 to 0.78 · 708 of 720 bars"). Arrow keys move between cells. Enter opens the inspector: the pair's rolling r (existing co-movement history) with "Open pair" and "Open in timetable". The leg rows and columns get their 2 px leg outline.
- **Endpoint:** `GET /api/pair-trading/screen/co-movement/matrix?cm=&set=&order=&diff=&asof=` returns `{symbols[], order[], r[][], low[][], high[][], bars_used[][], bars_expected[][], states[][]}`. Cached by bar fingerprints and every parameter; ≤ 1 s cold for 74 coins at 1h-30d. The path joins `COMOVE_PATHS` and its model joins `COMOVE_MODELS` in `no_verdict.py`, so field names, enum values and payload strings are scanned with `COMOVE_WORDS`.

### 7.4 Conditions tab

- The existing `ConditionsStrip` (moved here from the top of `/pair-trading`) and market figures, plus the market series in the timetable's own language: `btc-vs-average` and `share-above-average` from `/timeline/context`. These are the same channels as timetable L1, so both pages draw identical numbers.
- Cross-sectional distributions (return dispersion, relative volume, volatility) are drawn as aligned dot strips from served values, with `RangeTrack`. No threshold lines.

### 7.5 Coverage tab

- **Universe:** per coin, bar coverage per interval against `bar_store` retention (1m 31 d, 15m 90 d, 1h 730 d, 1d unlimited), venues, supply curation (21 of about 74 coins today), governance space mapped or not.
- **Collection:** `/collection` (bar sources, conversion coverage, budgets per host, collector heartbeat) as passive telemetry. The pair collector runs observe-only, so there is no retry button; a link goes to `/system`.
- **Counts:** headlines per family over the 90-day retention window.

### 7.6 Coin drawer

Opened from any coin name, without losing scroll or sort, in the `Drawer` primitive (6.9): on the right from 1024 px, a bottom sheet under 768 px. Today `CoinDetail` opens inline under the list with a 9-column table and raw evidence URLs (942 px wide at 390 px; 7,081 px tall for BTC at 1440 px; briefing). Contents, in order; every part after the price is a disclosure, closed when the drawer opens:
- header with "Set as long", "Set as short", "Open in timetable" and Close (Escape);
- price and coverage sparkline with `ChartStatus`;
- **identity** (kept from `CoinDetail`): one definition list per registry row (source, market, registry status, state, unit factor, listing start and its basis, valid, notes) instead of a wide table; evidence as links named by host and method ("binance.com · exchange page · checked 2026-12-01") with the full URL as the link target and a copy button, never printed raw; lineage lines ("Renamed from MATIC") kept;
- markets per venue (never summed);
- **co-movement** (kept): the 3 × 3 grid from `/screen/co-movement/grid` (`CoMoveBlock`) and its rolling line, on the fixed −0.2 to 1.0 scale the owner accepted in Phase 03, with the readout strip printing the exact r under the pointer, so a flat line still reads;
- supply and unlocks (`SupplyBlock`) with the price-date label; treasury holders as served, the first 10, then "Show all n";
- the five newest stored headlines;
- "Events of this coin in the event-aligned view" (after Timetable Slice 6).

**Size:** no part is wider than the drawer at any width, so the page never scrolls sideways at 375 px; with its disclosures closed the drawer's content is at most 1.5 viewport heights at 1440 × 900 (UI-64).

### 7.7 Pair workbench

```
┌ deck: anchor [month ▾] [Anchor here]  tf [1h ▾]  canvas [Ratio | Legs | Spread z]  L [60] hedge [ols] fit [same]  width [⅔ | ½ | full] ┐
├ readout: bar close 2026-12-11 16:00 · ratio 104.2 · long +3.1 % · short −1.0 % · z(60d) −1.3 · β 0.84 · corr 0.71 ───────────────────┤
│ CANVAS (68 %)                                                    │ EVIDENCE (32 %)  [Context][Activity][Supply][Headlines][Events]   │
│ ratio / legs / spread z (island, null breaks, hatched gaps)      │ Context: corr with 95 % range, spread vol, β, coverage,           │
│ 15m inset (fixed panel under the main line)                      │   RangeTrack for z in its 365-day history                         │
│ L1b strip 48 px (corr · vol-ratio · volume-relative · hedge-ratio)│ Activity: per-venue rows per leg, never summed                    │
│ distribution strip: z histogram, today's bin outlined            │ Supply: cliffs vs emission segments, price date label             │
│ compact five-layer timetable (Slice 5 slot, min-height 260 px)   │ Headlines: by lane, each with status; both / long / short         │
│                                                                  │ Events: cohort of this pair's events → event-aligned view         │
└──────────────────────────────────────────────────────────────────┴───────────────────────────────────────────────────────────────────┘
```

- **Canvas modes:**
  - Ratio and Legs are today's `/pair` series.
  - Spread z and the L1b strip come from `/timeline/context` (timetable 5.1, 5.2), so the Pair page and the timetable show identical z, β and strip values.
  - The anchor default is `month` (timetable Q9). "Anchor here" sets the same anchor key both pages read.
- **Canvas width** (owner decision QU-2; not called "split", which already names the fixed-amount split `wl`): the `Splitter` (6.13) for smooth drag resizing between 40 % and 80 %, plus three preset buttons (⅔, ½, full canvas) and `[` / `]` to step through them. Default 68 / 32, 72 / 28 in Quant Mode. The value is in `pt_split`. It stacks under 1024 px.
- **Headlines tab** of the evidence column groups items by lane, each lane named with its own status and the refresh interval control, so Phase 05b AC-10's content rules hold on this page without a lane at the bottom (7.9, 18).
- **Market context bar, not `ConditionsStrip`:** the Pair page opens today with the full `ConditionsStrip` above the pair (`app/pair-trading/pair/page.tsx`). It gets the same one-line bar as `/pair-trading` (6.14) instead; its button opens the Conditions tab with the selection kept.
- **No placeholder:** the "Events in this window" box with its "Placeholder" badge (`PairView.tsx`, `EVENTS_SENTENCE` in `pair-format.ts`) is removed; the Events tab and the compact timetable slot hold that content. The E2E and vitest checks that read `pt-events` move to the Events tab.
- **One home per list:** `LegEvidencePanel` sits in the canvas column under the canvas, with its compact strip and its frozen Q4 props. Of its five blocks per leg, "Narrative" and "Dated events" stay in full; "Tagged headlines", "Next unlocks" and "Other supply evidence" show one line per leg with the count and a link to the evidence tab that holds the list (Headlines, Supply), and still state their reason when empty. No list appears twice on the page.
- **Activity:** today an 11-column table, clipped at 1440 px and 703 px wide at 390 px (briefing). In the evidence column, and under 768 px, it renders one card per venue row: venue and market as the card head, the values as a two-column definition grid, and each "via CoinGecko" row directly under its exchange row, as today. "Show as table" opens the full table in the `Drawer` at up to 1,200 px wide, inside a scroll container (`role="region"`, a label, `tabindex="0"`) with a sticky Venue column.
- **Supply tab lists:** treasury holders as served, the first 10, then "Show all n".
- **Since-anchor strip:** ratio change (neutral ink), long change (long ink + edge), short change (short ink + dashed edge), and the fixed-amount result labelled "before costs", as served. No red or green.
- **Distribution strip:** histogram of the pair's z values over the trailing 365 days. Python sends bin edges and counts, and today's bin is outlined. It states n and missing. No bands.
- **Q4 slot:** `LegEvidencePanel` reserves the compact timetable's slot with the props `{long, short, range, anchor, onAnchorChange}` and the 168 / 112 / 64 px label column. Timetable Slice 5 (WP-11, TT-49 to TT-51) fills it without a layout change.
- **Supply tab label until PT-Supply-PIT:** "valued at the close of 2026-12-11 UTC, not as of the event" in the header and `ChartStatus` (5.3.1 of the frozen spec explains why).

### 7.8 Timeline

Frozen (TT-1 to TT-77). It gains only the shared shell, `links.ts` targets, the section-wide "as known on" control (which maps to `tl_asof`), Quant Mode, and the Journal and Export entries. The headline lane at its bottom goes; L2 and the ledger already show the same items there.

### 7.9 Headlines tab (owner decision QU-3)

- **Where:** the fifth `/pair-trading` tab (`pt_tab=headlines`). It renders the existing `HeadlinesLane` component, moved out of the layout, unchanged inside except the 20-item cap below: the five lanes (exchange, official, news, protocol, service status) named separately, each with its status, the refresh interval control and source text marked `data-source-text`.
- **Gone:** the lane at the bottom of `/pair-trading`, `/pair-trading/pair` and `/pair-trading/timeline`. The shell's one-line count links here (4.1).
- **Kept from Phase 05b AC-10:** lanes named separately, each with its status, no verdict words, automatic refresh. Lifted: the placement on every view (18).
- **Length:** each lane shows its 20 newest items, then "Show 20 more" (over the served list, which `/headlines` returns whole; no new request shape). With that, no view or tab is taller than 6,000 px at 1440 px on the E2E seed (UI-58); today every page is 42,000 to 55,000 px tall, about 80 % of it the lane (briefing).
- **Tests move with it:** four E2E files find the lane by `pt-headlines` today (`pair-trading-headlines.spec.ts`, `pair-trading-screen.spec.ts:133`, `pair-trading-pair.spec.ts:185`, `pair-trading-section.spec.ts:88`). They change to the Headlines tab on `/pair-trading?pt_tab=headlines`, the Pair page's evidence Headlines tab, and the shell's one-line count; the lanes-named-separately and no-verdict text checks are unchanged.

---

## 8. Discovery layer

### 8.1 One question, many views

`links.ts` builds every cross-view link from one state object, so a pattern seen anywhere opens everywhere with the same context:
- legs, anchor and range;
- `tl_asof`;
- for events, the event id and alignment.

| From | To |
|---|---|
| Screen row, scatter point, matrix cell, pair-scan row | Pair, Timeline, coin drawer |
| Pair evidence (Headlines, Supply, Events) | Timeline at the event (`tl_*` with the event selected), event-aligned view with the cohort prefilled |
| Timeline inspector | Pair at the event's t0 anchor |

Round-trip tests prove a link reproduces the state it came from.

### 8.2 Positions, not thresholds

- **`RangeTrack`:** where a value sits in the cross-section or in its own history.
- **Distribution strip:** the shape of the history.
- **`share_below`:** one plain sentence, "62 % of this pair's z values in the past 365 days were lower", with the count beside it ("of 365 daily bars").

None of them is a band, alert or colour; they are the D-2 way to say "this is unusual for this series" without saying it.

### 8.3 Small multiples of the event-aligned view

From the Pairs tab or the Pair page's Events tab: the same cohort definition (frozen 5.4: facets, `align_by`, `orient`, preset) run for up to 9 pairs, as a 3 × 3 grid of the timetable's study chart. Each panel has its own n, excluded counts and overlapping windows, on a shared y scale. This calls the frozen `/timeline/study` once per pair, so there is no new statistics code. It answers "is this pattern general or one pair's accident?". Available after Timetable Slice 6.

### 8.4 Research journal (owner decision QU-4)

Client-side only: `localStorage` plus JSON export and import, so no new server write path.

- **Entry:** `{id, created_at, question, view_url, asof, index_as_of, content_sha256 (when exported), notes, outcome_text, looks: [...]}`.
- **Question first, opt-in** (owner audit): a "Pre-register the question first" switch, off by default, remembered per device. When on, the event-aligned view and the small multiples stay hidden until the open entry has a saved question; a one-click "View without pre-registering" shows them at once and logs that look with `preregistered: false`. When off, nothing is hidden. Casual exploration stays fast, and the record stays honest either way.
- **Look counting:** while an entry is open, every distinct cohort or scan definition you view is appended to `looks` (`{definition_hash, at, view, preregistered}`), and the tray shows "17 definitions viewed for this question". The count is descriptive, but it is exactly the number a later validation needs: the export carries it. The quant platform's Step 6 trial ledger counts every trial, including unflattering ones; the journal is the discovery-side counterpart of that file-drawer rule.
- Entries never leave the device unless exported. Across phone and desktop, use export and import (stated in the tray).
- **Storage format:** one `localStorage` key, `pt.journal`, holding `{v: 1, entries: [...]}`. A pure `migrate(doc)` upgrades older versions in order; an unknown or newer `v` is never overwritten and the tray says "journal written by a newer version; export it there". Import validates the schema and refuses a file with a named reason, never a partial import.
- **Size and quota:** the journal is capped at 2 MB of the origin's storage, which it shares with the site's other preferences. From 80 % of the cap the tray asks for an export. A write that raises `QuotaExceededError` keeps the entries in memory for the session, shows "not saved on this device: storage is full; export now", and never drops an entry silently.
- **User text is the user's own words:** `question`, `notes` and `outcome_text` render inside elements marked `data-user-text`. The section's copy checks skip those elements, as they skip headline source text (`data-source-text`), so writing "will ARB outperform?" in a private note never trips a gate (UI-44).

### 8.5 Reproducible permalinks

Every view's full state is in the URL, including `asof`. "Copy permalink" pins `tl_asof` to the moment of copying when the view is live, so the link shows the view as it was known then, and puts `index_as_of` beside it as plain text. `snapshot_gen` is not used here: it counts publishes inside one API process and restarts with it, so it only guards paging (Slice 1a 4.7).

What "as known on" can and cannot undo is stated in the tray: events and unlock revisions are bitemporal, so they replay exactly; bars carry no knowledge time, so a bar the collector re-fetched or corrected later shows its current value. For a bit-for-bit record, export the view (8.6) and keep its `content_sha256`; "Check again" in a journal entry re-runs the export and reports "same data" or "data changed since <date>".

### 8.6 One export format

The timetable's export writer (frozen 5.6: deterministic files, `manifest.json` with fingerprints, attribution and the lakehouse mapping, Q12 download only) is reused as a library by one new endpoint, `GET /api/pair-trading/export?view=…&format=…`, in a new `routers/pair_trading/export.py`. Registration: included in `routers/pair_trading/__init__.py` (which `api/main.py` already includes, so `main.py` does not change), added to `UTILITY_ROUTERS` in `test_freshness_coverage_guards.py` (it is a download, not a page), its manifest model added to the no-verdict models (and to `COMOVE_MODELS` for the matrix table), and its own router test `test_export_router.py`. `/timeline/export` stays exactly as frozen. The section manifest is the frozen manifest plus a `view` field; the per-view tables are:

| View | Tables |
|---|---|
| Screen | rows, distribution |
| Pairs | pairs |
| Co-movement | matrix (long form: a, b, r, low, high, bars) |
| Pair | context series |
| Timeline | as frozen 5.6 (the menu calls `/timeline/export`) |

Same determinism tests (TT-60, TT-61 pattern). The journal exports in the browser, not through the server (it never leaves the device otherwise): one JSON file with the same manifest fields, `view: "journal"`, sorted keys, and `content_sha256` from `crypto.subtle.digest`.

### 8.7 Keyboard-first

| Key | Action |
|---|---|
| `g s` / `g p` / `g t` | Screen / Pair / Timeline |
| `1` to `4` | Screen column group |
| `l` / `s` on a focused row | Set it as long / short |
| `x` | Swap legs |
| `/` | Focus the search |
| `j` | Add the current view to the open journal entry |
| `e` | Export |
| `Ctrl/Cmd+K` | Section jump palette (coins, pairs from the scan, views, saved journal entries); a WAI-ARIA combobox in a Skeleton Dialog, no new dependency |
| `q` | Quant Mode on or off (4.3) |
| `?` | Key list |

Single-key shortcuts are off while a text field or dialog has focus. The key list has a "Single-key shortcuts" switch (on by default, remembered per device), so they can be turned off (SC 2.1.4).

### 8.8 Hand-off to the quant platform

- **"Open in quant workspace"** passes the pair's Step 1 series ids, range and `asof` to the Step 2 catalog (`/api/catalog/series`, `POST /api/catalog/query`) and, once Step 5 exists, prefills a backtest config. Each control appears only when its route answers 200 (feature detection at load), so nothing points at something unbuilt. That is the same rule as `views.ts`.
- Until then, the export is the hand-off. Its manifest already maps to the lakehouse's `event_ts_utc` and leaves `knowledge_ts_utc` to the ingest run (frozen 4.6, FZ-5).
- Banded transforms (`robust_z` ±2/±3, `pct_rank` 10/90), lead-lag diagnostics (`ccf_prewhitened`), change-point detectors and inference stay there, under that platform's rules (U-C3).

### 8.9 Left to quant Steps 3 and 4

These pieces are left to quant Steps 3 and 4, which adopt the section's keymap, palette, epoch bus and Quant Mode attribute:
- Quant Mode for every route (the section's own Quant Mode ships now, 4.3; Steps 3 and 4 move its switch into the root layout and keep `data-quant-mode`);
- N-pane stacks (Lightweight Charts, re-checked at that step);
- pane sync across routes;
- saved workspaces.

The section ships `data-pt-dense="true|false"` now: tighter rows and margins, with no component removed, so the guards stay green.

---

## 9. Architecture and integration

### 9.1 Frontend data flow

- **Fetching:** fetchers per view with an `AbortController` per request; superseded requests abort; errors keep the last data with a dated note (as today's `useLoad` in `PairView`).
- **Layering:** one `createEpochSync` per page; React state only for committed values; pointer-driven values only in refs and the readout strip.
- **Islands:** the LayerChart islands keep their `.update()` handles. The epoch bus drives them through the 6.3 contract: the wrapper calls `handle.setCursor(ms)` from its bus subscription, and the island reports pointer moves through `onCursor(ms)`, coalesced per frame. The existing `createHoverSync` (`islands/panel-sync.svelte.js`) works in grid indices for other sections and is left as it is.
- **LayerChart imports (measured in PT-UI-0, [report](pt-ui-0/PT-UI-0_repo-checks_12-12-26.md) section 1):** inside today's single islands bundle, `layerchart/svg` imports save nothing (+247 B gzip), because the islands that mix `Canvas` and `Svg` keep the root graph in the same bundle. The saving comes from a separate Pair Trading islands entry: initial gzip 178.7 KB instead of 210.6 KB (−15.1 %) with root imports, 172.1 KB with `./svg` (−18.3 %), and 146.8 KB with `./svg` and `ChartCore` (−30.3 %). So the islands keep root imports while they share one entry (UI-51), and PT-UI-4 gives Pair Trading its own entry (QU-7, decided 12-12-26 13:22): `islands/pair-trading-entry.js`, a second library entry in `vite.islands.config.mjs` and a second URL in `lib/island-loader.ts`; `entry.js` loses only its Pair Trading lines; the Pair Trading islands move to `./svg` imports, with `ChartCore` only after a geometry check (UI-69). The split changes the shared entry's emitted code and chunk hashes, so UI-69 checks that other island pages load no Pair Trading chunk and still pass their tests, not that their bytes are unchanged. Upgrading LayerChart past 2.5.0 is a separate change.
- **Axis ticks and end labels (islands):** the tick count follows the plot width (one label per at least 80 px, d3 `ticks(width / 80)`), with a format that does not repeat the month on every tick; the two leg end labels dodge vertically by at least their line height and, if they still overlap or clip, move into the readout strip. Today the labels collide at 390 px ("Dec 01Dec 03…") and the end labels overlap (briefing; UI-66).
- **Client:** `getJson` gains typed errors and an optional per-call timeout (5.3); views phrase an error from its `kind` and never print its `message`.

### 9.2 Backend

| Item | Rule |
|---|---|
| Server-Timing | The Slice 1a middleware (its 4.11) applies site-wide; `/screen`, `/screen/pairs`, `/screen/co-movement/matrix` and `/pair` record their phases |
| Route style | I/O-free snapshot routes `async def` (Slice 1a); bar-reading routes stay sync `def` (U-C8) |
| Serialization | `orjson` with `OPT_SERIALIZE_NUMPY` (declared by Slice 1a, 4.9) on the new scan and matrix routes, columnar arrays, NaN written as `null`; an equivalence test against the Pydantic models as in Slice 1a T1a-17; `jsonable_encoder` and `ORJSONResponse` banned on these routes |
| Caching | Keys include bar partition fingerprints (`bar_store` summaries) and every parameter, including `z_fit` (frozen FZ-2) |
| New endpoints | `/screen/pairs`, `/screen/co-movement/matrix`, `distribution` blocks on `/screen` and `/screen/co-movement`, and the Screen events group (from the Slice 1a read model), all in `routers/pair_trading/screen.py` and registered in the no-verdict gate (and `COMOVE_WORDS`); plus `/export` in the new utility router `export.py` (8.6) |
| Shared code | Spread standardisation, hedge ratio and L1b channels are imported from the timetable's `timeline_context.py` (Slice 2), never re-implemented |

### 9.3 Timetable integration matrix

| Touchpoint | Timetable side | UI side | Rule |
|---|---|---|---|
| Tokens, hatch, leg edges | Frozen 8 | 5.1 | One CSS source (`pair-trading.css` + `globals.css`); `contrast.spec.ts` pins both |
| Readout strip, crosshair | Slice 1b (WP-2) | 6.1, 6.2 | Built once in `shared/` (CR-UI-1, approved) |
| Quant Mode | Timeline route inherits it (4.3) | 4.3 | The timetable's 168 / 112 / 64 px label column is unchanged; the plot gains the width |
| L1 and L1b channels, z, β | Slice 2 (`/timeline/context`) | Pair canvas, Pair scan, Conditions | Imported, identical numbers (equality test UI-17) |
| Read model | Slice 1a | Screen events group | `select` + `bincount`, no I/O |
| Compact timetable | Slice 5 (WP-11) | 7.7 slot | Slot contract fixed in PT-UI-4, filled by Slice 5 |
| Event-aligned view | Slice 6 (`/timeline/study`) | Small multiples, journal, Events tab | Same endpoint, no new statistics |
| Export manifest | Slice 6 (5.6) | 8.6 | Writer reused as a library; `/timeline/export` unchanged; section endpoint adds `view` |
| "As known on" | Slice 2 (4.5) | Section control | One key, `tl_asof`, across views |
| Retention band | Slice 3 (TT-72) | Headlines tab, Pair evidence Headlines tab, Screen group 4 | Same `headlines_not_retained` phrase |
| Point-in-time supply | Slice 6 (5.3.1) | PT-Supply-PIT | Same Phase 06 functions, point-in-time price date |
| axe and E2E gates | Slice 7 (TT-63 to TT-66) | PT-UI-6 | One shared axe helper and tag set |

### 9.4 Quant platform boundary

| Here (Pair Trading, D-2) | There (quant platform) |
|---|---|
| Measured values, windows, counts, distributions, orders | Transforms with bands, percentile ranks, Kalman β, detectors |
| Event-aligned medians and quartiles with n | Rank IC, Newey-West t, bootstrap intervals, triple-barrier labels |
| Research journal and look counts | Trial ledger, N_eff, DSR, PBO, CPCV |
| Export with fingerprints and lakehouse mapping | Lakehouse ingest (Step 1), catalog (Step 2), backtests (Step 5), validation (Step 6) |

### 9.5 Laptop server move

Nothing in this spec depends on Windows. The two Windows-specific notes are inherited from the code and Slice 1a: the CoinGecko DPAPI codec, and the file-lock retry. The ops spec owns the Linux equivalents.

---

## 10. Responsive layout

| Width | Shell | Screen | Pair |
|---|---|---|---|
| ≥ 1440 px | 214 px rail, 16 px padding: 1,194 px of content; timetable label column 168 px | Pinned columns + active group + scatter | 68 / 32 split, draggable 40 to 80 % (about 812 / 382 px) |
| ≥ 1440 px, Quant Mode | No rail, 16 px padding: 1,408 px of content | As above, more rows in view | 72 / 28 (about 1,014 / 394 px) |
| 1024 to 1439 px | 16 px padding; Quant Mode available | Pinned + group | Draggable split or stacked |
| 768 to 1023 px | 16 px; label column 112 px | Pinned + 3 values | Stacked: canvas, strip, compact timetable, then evidence tabs |
| < 768 px, 375 px anchor | 12 px margins (351 px usable); label column 64 px | Three columns + sparkline (128 + 74 + 74 + 75 = 351 px); a pill swaps the two values | Cards: pair header, since-anchor 2 × 2 grid, chart, evidence tabs; drawers as bottom sheets |

- No horizontal page scroll at 375 px.
- Charts use `touch-action: pan-y`, so vertical page scroll never freezes; a tap locks the crosshair and writes the readout.
- Targets are at least 24 px (SC 2.5.8), and 44 px on touch as the house rule.

---

## 11. Accessibility (WCAG 2.2 AA)

- No information by colour alone (hue is legs, with edges; matrix values in readout and twin table).
- Contrast pinned (5.1).
- No floating hover content (SC 1.4.13); fixed readouts instead.
- Every drag has a single-pointer alternative (split presets, brush buttons; SC 2.5.7), and the splitter is keyboard operable as a WAI-ARIA window splitter (6.13).
- Quant Mode hides the rail with `visibility: hidden`, so no focus can land in an invisible control; the pill states its state with `aria-pressed` (4.3).
- Single-key shortcuts can be turned off (SC 2.1.4, 8.7).
- Focus is visible and never covered by sticky headers (SC 2.4.11, `scroll-padding-top`).
- Native tables and no `role="application"`.
- Twin tables for the scatter, matrix, distribution strip and small multiples.
- Polite live region for view, tab, leg and `asof` changes.
- Checked by axe with the six tags on every view and state (drawers open, dense mode, both themes, 1440 and 375 px), plus keyboard E2E and reduced-motion emulation.

---

## 12. Combined delivery plan

Both programs follow RIPER-5. Each slice has RESEARCH checks, PLAN, PVL, EXECUTE (tests first), EVL, an owner preview on the data copy (API :8150 with `SCREENER_REFRESH_WORKER=0` and `PAIR_TRADING_COLLECTOR=0`, web :3150), merge and a timed live check. Rules:

- one PR at a time owns `pair-trading.css`, `layout.tsx` and `LegEvidencePanel.tsx`;
- a UI slice that reuses a timetable endpoint starts after that slice merges;
- the frozen timetable order (1a, 1b, then 2 to 7) never moves.

| Order | Slice | Content | Needs | Exit |
|---|---|---|---|---|
| 1 | **TT 1a** | Read model (Slice 1a spec) | none | TT-1 to TT-6, TT-67 |
| 1′ | **PT-UI-0** (parallel) | Inventory of components, props and fields; close the sync tags; trace every pain point of the briefing's `07-goals-pain-points.md` to a slice and criterion; build the islands bundle with root and subpath LayerChart imports and record the bytes; this spec's facts re-checked on `main` | none | **Done 12-12-26** ([report](pt-ui-0/PT-UI-0_repo-checks_12-12-26.md)): inventory filed, 9 tags closed, UI-54 traced with 15 gaps applied as revision 2.2, bundle bytes recorded |
| 2 | **TT 1b** | Placement, gestures, crosshair, readout (in `shared/`, CR-UI-1) | 1a | TT-7 to TT-16, TT-68 |
| 3 | **PT-UI-1** | Tokens (5.1, 5.2), shell (4.1) with the `tl_asof` parser only (no control yet) and the styled view tabs, Quant Mode (4.3), states and typed client errors (5.3), time rule (5.4), primitives 6.3 to 6.12 and 6.14, `view-params.ts`, `links.ts`, keymap and palette | 1b (6.1, 6.2) | UI-1 to UI-9, UI-45, UI-55, UI-60, UI-61 |
| 4 | **TT 2** | L1, L1b, z, "as known on" | 1b | TT-17 to TT-30, TT-69 to TT-71 |
| 5 | **PT-UI-2** | Market context bar and Screen tab (7.1, with the events group from 1a), Conditions (7.4), Headlines tab (7.9, the bottom lane removed), Coverage (7.5), coin drawer (7.6), `distribution` blocks; the "as known on" control (UI-10, after TT 2 built the mode); island cursor contract (root imports kept, PT-UI-0); coin-table copy (7.1), drawer contents (7.6), one failure note per block and the request order (5.3), Dusk plot stages, tick and end-label rules, the first-content budget | PT-UI-1, TT 2 | UI-10 to UI-20, UI-46, UI-47, UI-51, UI-56, UI-58, UI-59, UI-62 to UI-64, UI-66, UI-67 |
| 6 | **TT 3** | Look, keyboard, control deck, 1Y and retention band | 2 | TT-31 to TT-39, TT-72 |
| 7 | **PT-UI-3** | Pairs tab (7.2) with `distribution_short_history`, and Co-movement matrix (7.3) with the difference bins | PT-UI-1, TT 2 (z, β) | UI-21 to UI-28, UI-48, UI-49 |
| 8 | **TT 4** | Layers 2 to 4 depth | 3 | TT-40 to TT-46 |
| 9 | **PT-UI-4** | Pair workbench (7.7) with the Q4 slot, splitter (6.13), distribution strip, Supply label; market context bar instead of `ConditionsStrip`, placeholder removed, one home per evidence list, activity cards, treasury cap, Dusk stages and tick rules on the ratio island; the own Pair Trading islands entry with `./svg` imports (QU-7) | PT-UI-1, TT 2 | UI-29 to UI-34, UI-50, UI-56, UI-57, UI-59, UI-62, UI-65 to UI-67, UI-69 |
| 10 | **TT 5** | Ledger UI, compact timetable fills the slot | TT 4 (and PT-UI-4 when merged; see below) | TT-47, TT-49 to TT-51, TT-73 |
| 11 | **TT 6** | Footprint, event-aligned view, spans, export | TT 2, TT 4, TT 5 | TT-48, TT-52 to TT-62, TT-74 to TT-77 |
| 12 | **PT-UI-5** | Discovery layer: journal (8.4), small multiples (8.3), permalinks (8.5), section-wide export (8.6) with its registered router, quant hand-off (8.8) | TT 6 | UI-35 to UI-40, UI-52, UI-53 |
| 12′ | **PT-Supply-PIT** (parallel) | Supply tab point-in-time valuation (frozen 5.3.1 rule) | TT 6, FZ-4 audit | UI-41 |
| 13 | **TT 7 + PT-UI-6** | Small screens, touch, axe on every view, screenshots, perf record, mutation run | all | TT-63 to TT-66, UI-42 to UI-44, UI-68 |

Tracks T-1 (unlock curation) and T-2 (governance spaces) run as separate tasks (frozen Q6), finishing before TT 6, so Screen group 4 and the study cohorts are populated.

**If PT-UI-4 slips,** TT 5 does not wait: it fills the slot `LegEvidencePanel` has today (frozen Q4) with the same props, and PT-UI-4 later moves that component into the workbench without a change to it. The frozen order never depends on a UI slice.

**Dev dependency:** `@axe-core/playwright` arrives with TT 7 (frozen Q5, dev only); PT-UI-6 reuses it.

---

## 13. Acceptance criteria

| ID | Criterion | Proven by |
|---|---|---|
| **PT-UI-1** | | |
| UI-1 | Every token in 5.1 and every matrix step in 5.2 meets its stated contrast on both themes; `globals.css` gains or changes no token, and only `--pt-tint-long` and `--pt-tint-short` are new | `contrast.spec.ts` + token unit test; diff check |
| UI-2 | Hue appears only for legs; every leg mark also has its edge; both-legs uses the double ring | vitest; E2E |
| UI-3 | The shell shows exactly one `CoinGeckoAttribution`, one `FreshnessStrip` and every `ChartStatus` in every state, dense mode and Quant Mode included | `freshness-coverage-guard.test.ts`; vitest |
| UI-4 | `selection.ts` is unchanged; new keys parse totally in `view-params.ts` (bad values dropped and named) | diff check; vitest |
| UI-5 | `links.ts` round-trips every link in 8.1 to the same state | vitest |
| UI-6 | `ReadoutStrip` and `useCrosshair` cause zero React renders per pointer move in every view | vitest render counter |
| UI-7 | `createEpochSync` delivers integer UTC ms only and updates subscribers within one frame | vitest fake rAF |
| UI-8 | Keymap 8.7 works; single keys are off in text fields and dialogs; the palette is a WAI-ARIA combobox | vitest; E2E |
| UI-9 | No new runtime dependency (QU-2: native tables, dependency-free splitter) | `package.json` diff check |
| UI-45 | Quant Mode: `q` and the pill set `data-quant-mode` on `<html>` at ≥ 1024 px and persist it; `AppNav`, `FreshnessStrip`, every `ChartStatus` and one `CoinGeckoAttribution` stay in the DOM in both modes; the rail is not focusable while hidden; the schema-drift alert stays visible; content is 1,408 px wide at 1440 px; the attribute is gone after leaving the section; CLS < 0.1 on a hard load | `freshness-coverage-guard.test.ts`; E2E (DOM, focus walk, width, navigation away); perf record |
| UI-55 | Loading, slow and failed states: a skeleton at once; "Still loading" with seconds after 3 s; on failure one plain-language note per block with the UTC time, Retry and a closed "Technical details" disclosure; outside that disclosure no rendered string contains "API request", "ms:" or an `/api/` path; `getJson` throws `PairTradingFetchError` with its `kind`, and its default timeout stays 10 s | vitest (fake timers, mocked fetch); E2E with a delayed route |
| UI-60 | Every time the section prints ends in "UTC"; the readout adds the device's local time with its zone's city; no URL key holds a local time | vitest; E2E with `timezoneId: "Europe/Brussels"` |
| UI-61 | View tabs: each link at least 24 px high with at least 8 px between links; the current view has `aria-current="page"` and a 2 px underline; accessible names stay "Screen", "Pair", "Timeline"; the query is kept | vitest; E2E (bounding boxes) |
| **PT-UI-2** | | |
| UI-10 | Section-wide "as known on" writes `tl_asof`, applies in every supporting view, survives every `links.ts` link, shows the frozen banner, and live-only views say it does not apply | E2E |
| UI-11 | Screen column groups 1 to 4 switch by key and chip; pinned columns stay | vitest; E2E |
| UI-12 | `distribution` blocks equal a pandas reference for every column (min, q25, median, q75, max, n) | golden test |
| UI-13 | `RangeTrack` positions equal the served values; no band colour exists | vitest |
| UI-14 | Group 4 counts equal `select` + `bincount` on the read model, with `headlines_not_retained` before the cutoff | router test |
| UI-15 | Sparklines break at nulls and draw isolated points as dots | vitest |
| UI-16 | Scatter brushing links rows and points both ways; readout shows both values; no fitted line | vitest; E2E |
| UI-17 | Conditions' `btc-vs-average` and `share-above-average` equal the timetable's L1 channels | equality test |
| UI-18 | Coverage tab shows per-interval coverage against retention and no retry control | vitest; E2E |
| UI-19 | Coin drawer opens and closes without losing scroll or sort; focus returns; bottom sheet under 768 px | E2E |
| UI-20 | New Screen fields pass the no-verdict gate (all three lists) | gate tests |
| UI-46 | Headlines tab shows the five lanes named separately, each with its status and the refresh control; no `HeadlinesLane` at the bottom of any route; the shell's one-line count links to the tab (and on the Pair page to the evidence tab, which groups by lane with status) | E2E (the four moved specs); vitest |
| UI-47 | Market context bar on `/pair-trading` and on the Pair page (where it replaces `ConditionsStrip`): one line where the width allows, whole figures wrapping otherwise (owner 19-12-26), values equal `/conditions`, missing values show their phrase, the button opens the Conditions tab, one `/conditions` request per load | vitest; E2E |
| UI-51 | Islands: `setCursor` and `onCursor` move the cursor with zero React renders and zero prop updates per pointer move; LayerChart imports stay at the package root while the islands share one entry (PT-UI-0 measured no saving) | vitest render counter; build record |
| UI-56 | A failed request shows one note for its block; no table cell or row repeats failure text (no "failed at" in any cell); the section status sources start only after the view's first data request settles, and `/collection` only when its disclosure or the Coverage tab opens | vitest (request order); E2E with a failing route |
| UI-58 | Each headline lane renders at most 20 items until "Show 20 more"; on the E2E seed at 1440 px no view or tab is taller than 6,000 px | vitest; E2E (`scrollHeight`) |
| UI-59 | At 1440 × 900 the first chart or table of the Screen tab and of the Pair page starts at most 400 px below the page top (340 px in Quant Mode) | E2E (bounding box), both themes |
| UI-62 | Every plot stage in the section carries `data-board-surface="comparison"`; in Dusk each plot ground computes to the Dusk `--an-bg` | vitest (DOM scan); E2E (computed style) |
| UI-63 | Coin table: visible "Long" and "Short" button text with accessible names that include the coin; the registry summary reads one line per venue | vitest; E2E |
| UI-64 | Coin drawer: identity as definition lists with named links (no raw URL as visible text), lineage, the 3 × 3 grid and rolling line kept; no sideways page scroll at 375 px with the drawer open; with disclosures closed its content is at most 1.5 viewport heights at 1440 × 900 | vitest; E2E |
| UI-66 | Islands: at 375, 390, 768 and 1440 px no two x-axis tick labels overlap and no label clips the plot edge; the two leg end labels never overlap (otherwise they move to the readout) | E2E (bounding boxes) |
| UI-67 | Treasury holder lists show the first 10 as served, then "Show all n" with the right n, in the coin drawer and in the Supply tab | vitest |
| **PT-UI-3** | | |
| UI-21 | Pair scan values equal the timetable 5.1 / 5.2 functions and Phase 04 functions for sampled pairs | golden test |
| UI-22 | `share_below` (daily) equals the count definition on daily z values (ties half) at both scan `tf` values; `null` with `distribution_short_history` when fewer than 180 of the past 365 days have a z value; perturbing a bar after the latest close leaves it unchanged | golden test; property test |
| UI-23 | Scan paging: the union of pages equals the set for every sort; no rank numbers; nulls last with codes | router test; vitest |
| UI-24 | 435 pairs at `tf = 1d` and at `tf = 4h`: ≤ 2 s cold, ≤ 50 ms warm per page (recorded); the daily `share_below` part is not recomputed until a new daily bar arrives | `Server-Timing`, recorded; cache test |
| UI-25 | Matrix r equals pairwise Pearson with the coverage rule; hatched cells carry their code | golden test |
| UI-26 | AOE, cluster and symbol orders are deterministic (same input, same order, ties by symbol) | property test |
| UI-27 | Difference mode equals r(now) − r(90 d earlier) cell by cell | golden test |
| UI-28 | Matrix keyboard navigation, readout, inspector links, twin table | vitest; E2E; axe |
| UI-48 | `distribution_short_history` is in `PAIR_TRADING_CLOSED_CODES` with its phrase; with `tl_asof`, the scan and the matrix read no bar closing after `asof` | registry test; property test |
| UI-49 | Difference mode: \|Δr\| bins as stated (0.15, 0.30, 0.45, 0.60), sign hatch on Δr < 0, missing cells in the missing grammar; every hatch colour meets the 5.2 contrasts on its step in both themes; `/screen/co-movement/grid` unchanged | golden test; `contrast.spec.ts`; contract test |
| **PT-UI-4** | | |
| UI-29 | Pair canvas z, β and L1b values equal `/timeline/context` for the same parameters | equality test |
| UI-30 | Anchor default `month`; "Anchor here" sets the key the timetable reads | E2E |
| UI-31 | Split presets work by click and `[` / `]`; stacked under 1024 px | vitest; E2E |
| UI-32 | Distribution strip bins and today's bin equal the Python output; n and missing stated | golden test; vitest |
| UI-33 | The Q4 slot accepts `PairTimetable` with the fixed props and no layout shift (screenshot diff) | E2E |
| UI-34 | Supply valuation fields carry the price-date label until PT-Supply-PIT | vitest; copy check |
| UI-50 | Splitter: drag between 40 and 80 % with no React render during the drag, arrow and Shift + arrow steps, Home and End, Enter for full canvas; WAI-ARIA separator attributes; value in `pt_split` and as the device default | vitest render counter; E2E; axe |
| UI-57 | No "Placeholder" badge and no `EVENTS_SENTENCE` text on any view; the checks that read `pt-events` read the Events tab | vitest; E2E |
| UI-65 | Activity: one card per venue row in the evidence column and under 768 px, each "via CoinGecko" row directly under its exchange row; "Show as table" opens the full table in the drawer with a sticky Venue column inside a labelled, focusable scroll region; no sideways page scroll at 375 px | vitest; E2E; axe |
| UI-69 | Pair Trading pages load the own entry (`islands/pair-trading-entry.js`) and its chunks only, with initial gzip recorded before and after and smaller (QU-7); every other island page loads zero Pair Trading chunks (no module from `web/islands/pair-trading-*` in any chunk the shared entry reaches, and no request for the Pair Trading entry or its chunks) and passes all its existing island and E2E tests, while its emitted code and chunk hashes may change; with `ChartCore`, path `d` strings and axis tick positions equal the root build on the E2E seed | build record with the chunk graph per entry; E2E network check on each other island page; existing island tests and E2E; E2E geometry check |
| **PT-UI-5** | | |
| UI-35 | With "Pre-register the question first" on, the study views stay hidden until the open entry has a question, and "View without pre-registering" shows them and logs the look with `preregistered: false`; with it off (the default), nothing is hidden | vitest; E2E |
| UI-36 | Look counting appends one look per distinct definition hash; the export carries them | vitest |
| UI-37 | Journal data never leaves the device except by export; import restores entries exactly | vitest |
| UI-38 | Small multiples call `/timeline/study` per pair and show each panel's n, excluded and overlap | vitest; E2E |
| UI-39 | A permalink copied from a live view pins `tl_asof` and reproduces the view; "Check again" reports "same data" for an unchanged fixture and "data changed since" after one bar changes | E2E; vitest |
| UI-40 | Section exports are deterministic (same bytes and `content_sha256`) and carry `view` and the lakehouse mapping; `/timeline/export` output is byte-identical before and after this slice | `test_section_export.py`; TT-60 rerun |
| UI-52 | Journal storage: `{v: 1}` schema with `migrate`; a newer `v` is never overwritten; import refuses an invalid file with a named reason; at the 2 MB cap or on `QuotaExceededError` entries stay in memory and the tray says so | vitest with a fake `localStorage` |
| UI-53 | `export.py` is included in `routers/pair_trading/__init__.py`, listed in `UTILITY_ROUTERS`, its models pass the no-verdict gate, and `test_export_router.py` covers every view and format | guard tests; router test |
| **PT-Supply-PIT** | | |
| UI-41 | Historical unlock valuations equal Phase 06 `compute()` with the point-in-time price date; future ones are labelled with their close date; no bar after t0 is read | golden + property test |
| **PT-UI-6** | | |
| UI-42 | 375 px: no horizontal scroll on any view; targets ≥ 24 px (44 px touch) | E2E |
| UI-43 | axe: no serious or critical issue on every view and state, both themes, 1440 and 375 px, tags as 2.1 U-A12 | E2E with `@axe-core/playwright` |
| UI-44 | Copy check: no word from the three gate lists in any rendered string of any new or changed view, except text the user typed (`data-user-text`) and headline source text (`data-source-text`) (the existing Screen and co-movement copy checks extended to every tab); new study, journal and small-multiple copy also avoids TT-62's study list ("expected", "likely", "will", "signal", "edge", "abnormal"). Existing geometry copy such as "Drawn at the left edge" is outside that study list's scope, as in TT-62 | vitest copy check; E2E text scan |
| UI-68 | Every interaction in Appendix B works in its new home and has its E2E; on the Pair page no headline, unlock or supply-evidence list is rendered twice | E2E (Appendix B list); vitest |
| **PT-UI-0** | | |
| UI-54 | Every pain point in the briefing zip's `07-goals-pain-points.md` (and its screenshots) maps to a slice and a criterion here, or is listed as out of scope with a reason; any gap becomes a spec change before PLAN | traceability table filed with PT-UI-0 (done 12-12-26, [report](pt-ui-0/PT-UI-0_repo-checks_12-12-26.md) section 5) |

---

## 14. Risks

| Risk | Mitigation |
|---|---|
| Reading a scan sorted by `spread_standardized` as a list of trades | No rank numbers, no "top" wording, a neutral column header, the window always shown, and the journal's look counter beside every scan |
| Multiple looks at many cohorts produce patterns by chance | Look counting (8.4), small multiples with n (8.3), hand-off to Step 6 validation (8.8) |
| Two specs edit the same files | File-ownership rule and the interleaved order (12) |
| Matrix lightness read as a verdict | One neutral hue, fixed stated bins, no named bins, twin table (QU-1) |
| Pair scan cost | `share_below` pinned to daily values (219 ms cold for 435 pairs, measured); scan `tf` 1d or 4h with both budgeted (UI-24); 1h only after measurement |
| Quant Mode leaves someone without navigation | The pill stays visible in the top bar, `q` toggles back, the choice is per device, and the attribute is removed when leaving the section |
| Headlines are missed once the bottom lane is gone | The one-line count in the shell on every route links to the tab; the Pair page keeps its evidence Headlines tab; L2 and the ledger keep them on the Timeline |
| A pain point of the briefing is missed | Traced in PT-UI-0 (28 items; 15 gaps applied in revision 2.2); every interaction kept has its home and its E2E (Appendix B, UI-68) |
| `localStorage` journal lost on browser reset or full storage | Export and import; a reminder after 10 unexported entries and from 80 % of the 2 MB cap; quota errors keep entries in memory with a stated warning (8.4) |
| The second islands entry breaks another island page | UI-69: other island pages load zero Pair Trading chunks and pass every existing island and E2E test; the split lands in PT-UI-4 with the build record before and after |
| Quant Steps 3 and 4 redo the shell | They adopt the keymap, palette, epoch bus and the `data-quant-mode` attribute and CSS defined here (4.3, 8.9) |

---

## 15. Owner decisions (locked 12-12-26, 07:10; QU-7 13:22)

| # | Question | Decision | Applied in |
|---|---|---|---|
| CR-UI-1 | Slice 1b builds `useCrosshair` and the readout strip in `shared/` | Approved | 6, 9.3, 12 |
| QU-1 | Matrix encoding | Approved: OKLab-even neutral lightness by \|r\| with fixed stated bins and a sign hatch, values in the readout and twin table; difference mode gets fixed \|Δr\| bins (0.15, 0.30, 0.45, 0.60) with the same fills and hatch | 5.2, 7.3, UI-49 |
| QU-2 | Runtime dependencies | Hybrid: native `<table>` for the Screen, the pair scan and the ledger (no TanStack); smooth drag resizing on the Pair workbench beside the presets and `[` / `]`. This spec builds it dependency-free (6.13), so no new runtime dependency | 6.13, 7.7, UI-9, UI-50 |
| QU-3 | `/pair-trading` tabs and the headline lane | Six tabs: Screen, Pairs, Co-movement, Conditions, Headlines, Coverage; the lane leaves the bottom of every route; Phase 05b AC-10's placement lifted, its content kept | 4.1, 7.9, 18, UI-46 |
| QU-4 | Journal storage | `localStorage` with JSON export and import; pre-registration opt-in with a logged skip, user text exempt from copy checks, `{v: 1}` schema and quota handling | 8.4, UI-35, UI-44, UI-52 |
| QU-5 | Pair scan size | Up to 30 coins (435 pairs); `share_below` on daily values with `distribution_short_history` | 7.2, UI-22, UI-48 |
| QU-6 | Quant Mode and Cmd+K | Ship section-scoped, CSS-only Quant Mode now (navigation collapsed, `FreshnessStrip` as a 28 px line, every guarded component mounted), with the keymap and palette; site-wide rollout, N-pane charts and saved workspaces stay in quant Steps 3 and 4 | 4.3, 8.7, 8.9, UI-45 |
| QU-7 | Own Pair Trading islands entry (raised by PT-UI-0) | Yes, in PT-UI-4: `islands/pair-trading-entry.js` as a second library entry in `vite.islands.config.mjs` and a second URL in `lib/island-loader.ts`; `entry.js` loses only its Pair Trading lines; `./svg` imports, and `ChartCore` only after the geometry check. Initial gzip on Pair Trading pages falls from 210.6 KB to about 172.1 KB with `./svg` and 146.8 KB with `ChartCore` (measured) | 9.1, 12, 17, 18, UI-69 |

---

## 16. Considered and deferred

| Idea | Why not now |
|---|---|
| FINOS Perspective, heavy data grids | Browser-side aggregation breaks "Python computes every number"; large bundles on mobile |
| Half-life, cointegration p-values in the scan | Model-based inference; the existing `/pairs` page and the quant platform cover it |
| Alerts or watch-list notifications | Thresholds are verdicts under D-2 |
| Floating tooltips | SC 1.4.13 and occlusion; fixed readouts instead |
| Drag-and-drop widget layouts | Costs width at 1440 and 375 px; one splitter and presets instead |
| Site-wide Quant Mode, N-pane Lightweight Charts, saved workspaces | Quant Steps 3 and 4; the section's attribute and CSS are their starting point |
| `react-resizable-panels` | The splitter needs one separator; about 100 lines with no dependency do it (QU-2) |
| `layerchart/svg` imports inside the shared islands bundle | Measured in PT-UI-0: +247 B gzip; no saving while other islands mix `Canvas` and `Svg` in the same bundle (9.1) |
| Upgrading LayerChart (2.5.0 locked, 2.16.0 out) or `orjson` (3.11.9 locked, 3.13.0 out) | Separate changes with their own checks |
| Server-side journal | QU-4; a write path needs its own spec |

---

## 17. Files (new, changed, untouched)

Final names are confirmed in each slice's PLAN; PT-UI-0's inventory may split a file but not move a responsibility.

**New (web):**
- `web/components/pair-trading/shared/`: `epoch-sync.ts`, `RangeTrack.tsx`, `Sparkline.tsx`, `HatchDefs.tsx`, `LegEdge.tsx`, `MatrixCanvas.tsx`, `Drawer.tsx`, `ExportMenu.tsx`, `JournalTray.tsx`, `Splitter.tsx`, `QuantModeToggle.tsx`, `MarketContextBar.tsx` (`ReadoutStrip.tsx` and `useCrosshair.ts` come from Timetable Slice 1b, CR-UI-1).
- `web/islands/pair-trading-entry.js` (PT-UI-4, QU-7): the Pair Trading islands' own build entry.
- `web/lib/pair-trading/`: `view-params.ts`, `links.ts`, `keymap.ts`, `quant-mode.ts`, `journal.ts` (schema, `migrate`, storage).
- `web/components/pair-trading/pairs/PairScan.tsx`, `co-movement/MatrixView.tsx`, `coverage/CoverageView.tsx`, `headlines/HeadlinesTab.tsx`, `screen/ScatterPanel.tsx`, `screen/ColumnGroups.tsx`.
- `web/lib/api/pair-trading/{pairs.ts, matrix.ts, export.ts}` and `web/lib/types/pair-trading/{pairs.ts, matrix.ts, export.ts}`.
- Tests: vitest files next to each component; E2E `pair-trading-pairs.spec.ts`, `pair-trading-matrix.spec.ts`, `pair-trading-quant-mode.spec.ts`, `pair-trading-journal.spec.ts`.

**New (API):**
- `api/analytics/pair_trading/pair_scan.py`, `co_movement_matrix.py`, `distributions.py`, `section_export.py`.
- `api/routers/pair_trading/export.py`; `api/models/pair_trading/export.py`.
- Tests: `api/tests/pair_trading/{test_pair_scan.py, test_co_movement_matrix.py, test_distributions.py, test_section_export.py}`, `api/tests/routers/{test_screen_pairs_router.py, test_matrix_router.py, test_export_router.py}`.

**Changed:**
- `web/app/pair-trading/layout.tsx` (shell, Quant Mode boot script and toggle, headline count line, no `HeadlinesLane`), `page.tsx` (market context bar and tabs), `pair/page.tsx` (workbench), `pair-trading.css` (tokens, Quant Mode rules, splitter).
- `web/components/pair-trading/`: `SelectionBar.tsx`, `SectionStatus.tsx` (one line; request order), `SectionNav.tsx` (tabs), `coins/CoinTable.tsx` (button text, registry list, one failure note), `coin/CoinDetail.tsx` (drawer contents), `co-movement/CoMoveView.tsx`, `pair/PairView.tsx` and `pair/pair-format.ts` (placeholder removed), `pair/ActivityTable.tsx` (cards and drawer table), `evidence/LegEvidencePanel.tsx` (count lines for three blocks; slot props unchanged), `headlines/HeadlinesLane.tsx` and `headlines/HeadlineList.tsx` (moved; 20-item cap), the Supply blocks (price-date label; `supply/EvidenceBlock.tsx` first 10 holders).
- `web/lib/api/pair-trading/client.ts` (typed errors and optional timeout; request shapes unchanged); `web/app/pair-trading/pair/page.tsx` also loses `ConditionsStrip`.
- `web/islands/pair-trading-{screen,ratio,co-movement}.svelte` and `web/islands/entry.js` (`setCursor`, `onCursor`, tick and end-label rules; only the Pair Trading lines of `entry.js`). In PT-UI-4 (QU-7): `web/vite.islands.config.mjs` (a second library entry) and `web/lib/island-loader.ts` (a second URL); the Pair Trading islands switch to `layerchart/svg` imports.
- E2E: `pair-trading-headlines.spec.ts`, `pair-trading-screen.spec.ts`, `pair-trading-pair.spec.ts`, `pair-trading-section.spec.ts`; vitest `co-movement-view.test.tsx`.
- `api/routers/pair_trading/screen.py` (`/screen/pairs`, `/screen/co-movement/matrix`, `distribution`), `api/routers/pair_trading/__init__.py` (include `export`), `api/models/pair_trading/screen.py`, `api/analytics/pair_trading/screen.py` and `co_movement.py` (`distribution`), `api/analytics/pair_trading/timeline_select.py` (Screen group 4 helpers, after Slice 1a), `api/data/supervisor_adapters.py` (`distribution_short_history`), `api/tests/pair_trading/no_verdict.py` (models, `COMOVE_MODELS`, `COMOVE_PATHS`), `api/tests/tooling_guards/test_freshness_coverage_guards.py` (`UTILITY_ROUTERS` gains `pair_trading/export.py`).
- PT-Supply-PIT only: `api/analytics/pair_trading/supply.py` (point-in-time inputs to the Phase 06 functions).

**Untouched:** `web/lib/pair-trading/selection.ts` (frozen); `web/app/layout.tsx` and `web/components/shell/AppNav.tsx` (Quant Mode is CSS keyed on an attribute); `web/components/screener/FreshnessStrip.tsx` (compacted by CSS only); `web/app/globals.css` (no token added or changed); `web/playwright.config.ts` and `web/e2e/route-inventory.ts` (briefing: byte-identical); every file the frozen timetable spec owns in `web/components/pair-trading/timeline/`; `api/analytics/pair_trading/unlock_measures.py` and every collector, job and store write path; `sources.json`; `api/main.py`.

## 18. Constraints: kept and lifted

| Constraint | Status | Notes |
|---|---|---|
| D-2: data, not verdicts | Kept | No scores, rank numbers, thresholds, bands or judging colours; three word lists in every gate |
| Zero new external collectors | Kept | Every view reads data the section already collects |
| Python computes every number | Kept | Distributions, scan columns, matrix, orders and bins are served; the client only places them |
| Missing data is a closed reason code, never 0 | Kept | One new code, `distribution_short_history` |
| `selection.ts` frozen after Phase 01 | Kept | New keys live in `view-params.ts`; `tl_*` keys in the timetable's parser |
| `FreshnessStrip` on every page, `ChartStatus` in every chart, one `CoinGeckoAttribution` | Kept | Also in Quant Mode, where they are compacted, never removed |
| CoinGecko values in memory only (F-3) | Kept | Export tables carry no CoinGecko value beyond what the section already shows, with attribution |
| No new runtime dependency | Kept | QU-2 hybrid is met without one; `@axe-core/playwright` stays dev only (frozen Q5) |
| Bar-reading routes stay sync `def` | Kept | Only I/O-free snapshot routes are `async` (Slice 1a) |
| The frozen timetable spec | Kept | Changes only through CR-UI-1 (file location) |
| Briefing: `islands/entry.js` is shared | Kept | Only Pair Trading's lines change (its three `mountPairTrading*` functions and their imports, which move to `pair-trading-entry.js`) |
| Shared island build files `vite.islands.config.mjs` and `lib/island-loader.ts` | **Changed (QU-7)** | A second library entry and a second loader URL in PT-UI-4; other island pages load no Pair Trading chunk and pass their existing tests; their emitted code and chunk hashes may change (UI-69) |
| Briefing: `globals.css` tokens change only with owner approval | Kept | No token added or changed there; the two new tokens live in `pair-trading.css` (5.1) |
| Briefing: `AppNav.tsx`, `playwright.config.ts`, `route-inventory.ts` stay byte-identical | Kept | Quant Mode is CSS keyed on an attribute |
| Briefing: request shapes in `web/lib/api/pair-trading/**` | Kept | `client.ts` changes its error type and gains an optional timeout; every request stays the same (5.3) |
| Phase 07 EVL properties: Dusk stages, label placement, merged gap phrases, one-row conditions lane, URL window clamp | Kept | The frozen timetable keeps them; the Dusk rule extends to every section plot (5.1, UI-62) |
| Phase 03 owner decision: the drawer's co-movement line on a fixed −0.2 to 1.0 scale | Kept | The readout strip adds the exact value (7.6) |
| Phase 05b AC-10: headline lanes at the bottom of every view | **Lifted (placement only)** | Owner decision QU-3. The lanes move to the Headlines tab and the Pair evidence tab; named lanes, per-lane status, refresh and no-verdict text stay, with the tests moved (7.9) |
| `ConditionsStrip` at the top of `/pair-trading` (Phase 03 layout) and of the Pair page | **Lifted** | Moves to the Conditions tab; the one-line market context bar keeps a summary in view on both pages (7.1, 7.7) |
| New routes only in existing router files (U-C9) | **Lifted once** | `routers/pair_trading/export.py`, registered as a utility router (8.6) |
| Site navigation always visible | **Lifted inside the section** | Quant Mode can collapse it at ≥ 1024 px; site-wide in quant Steps 3 and 4 |

---

## Appendix A: facts checked (12-12-26)

| Fact | Where |
|---|---|
| Section shell, Screen composition, views list | `web/app/pair-trading/layout.tsx`, `page.tsx`; `web/lib/pair-trading/views.ts` |
| `selection.ts` frozen after Phase 01; keys and defaults | `web/lib/pair-trading/selection.ts:1-45` |
| No-verdict lists | `api/tests/pair_trading/no_verdict.py:27-30, 106` |
| `CorrValue` with `low` / `high` = "95 % range (Fisher z)" | `api/models/pair_trading/screen.py:75-78` |
| Co-movement row fields | `api/models/pair_trading/screen.py:94-112` |
| Pair and context responses | `api/models/pair_trading/pair.py:59-75, 141-156` |
| Conditions, collection, universe models | `api/models/pair_trading/{conditions.py:76-122, collection.py:61-67, universe.py:86-96}` |
| Routes | `api/routers/pair_trading/*.py` |
| `scipy` installed (through `statsmodels`) | `api/uv.lock` |
| npm latest on 12-12-26: `@tanstack/react-table` 9.3.1, `@tanstack/react-virtual` 3.14.34, `react-resizable-panels` 4.27.2, `lightweight-charts` 5.4.0, `@zag-js/dialog` 1.49.2 | `npm view` |
| Step 2 transforms: `robust_z` bands ±2/±3, `pct_rank` output `rank` and bands 10/90; Steps 3 and 4 own Quant Mode, pane sync, saved workspaces, keyboard flows | `quant-platform-step2_09-12-26/step-02-catalog-transforms-spec.md` |
| Step 6 trial ledger and file-drawer rule | `quant-platform-step6_09-12-26/step-06-validation-cpcv-dsr-spec.md` |
| Token contrasts and the OKLab ramp; sign-hatch contrasts | `references/prototypes/tokcheck.py`, `ramp.py`, `hatch.py` |
| Rail width `--rail-w: 214px`; `.app-main` padding 16 px; rail is `.app-rail` inside `.app-shell` | `web/app/globals.css:147, 276-300, 404-407`; `web/components/shell/AppNav.tsx:26` |
| `FreshnessStrip` parts: `freshness-strip__bar`, `__items`, schema-drift `role="alert"` | `web/components/screener/FreshnessStrip.tsx:98-133` |
| Islands: one bundle from `islands/entry.js`; Pair Trading islands import `Chart, Svg, Spline, Axis` from `layerchart`; handles expose `update()` | `web/vite.islands.config.mjs`; `web/islands/pair-trading-*.svelte:2`; `web/islands/entry.js:132-154` |
| `layerchart` 2.5.0 locked; it exports `./svg`, `./canvas`, `./html`; latest 2.16.0 | `web/pnpm-lock.yaml:1568`; npm registry, 12-12-26 |
| `/screen/co-movement/grid` is one coin's 3 × 3 r-against-BTC table plus its rolling line | `api/routers/pair_trading/screen.py:57-61`; `api/models/pair_trading/screen.py:137-151` |
| Section routers are included by `routers/pair_trading/__init__.py`; `UTILITY_ROUTERS` lists non-page routers | `api/routers/pair_trading/__init__.py`; `api/tests/tooling_guards/test_freshness_coverage_guards.py:66-79` |
| Closed codes registry | `api/data/supervisor_adapters.py:758` |
| Four E2E files find the lane by `pt-headlines` | `web/e2e/pair-trading-{headlines,screen,pair,section}.spec.ts` |
| Conditions response fields for the market context bar | `api/models/pair_trading/conditions.py:76-89` |
| Pair-scan `share_below` cost: 219 ms cold, 435 pairs, 365 daily z, `ols`, L = 90 | measured in this container, 12-12-26 |
| Client: fixed 10 s timeout; string errors with the path | `web/lib/api/pair-trading/client.ts` |
| Per-row failure text; "L" / "S" buttons | `web/components/pair-trading/coins/CoinTable.tsx:261, 289, 299` |
| Placeholder events box, read by two tests | `web/components/pair-trading/pair/PairView.tsx:174-175`, `pair-format.ts:11`; `web/e2e/pair-trading-pair.spec.ts:176`, `pair/__tests__/PairView.test.tsx:121` |
| Pair page order: `ConditionsStrip`, `PairView`, `LegEvidencePanel` | `web/app/pair-trading/pair/page.tsx` |
| `SectionNav` renders plain links with no class | `web/components/pair-trading/SectionNav.tsx` |
| Only the Timeline and evidence-strip stages carry `data-board-surface="comparison"` | `TimelineSection.tsx:245`, `LegEvidencePanel.tsx:163` |
| `LegEvidencePanel` blocks per leg | `web/components/pair-trading/evidence/LegEvidencePanel.tsx:71-118` |
| Coin drawer renders `CoMoveBlock`, `SupplyBlock` and lineage | `web/components/pair-trading/coin/CoinDetail.tsx:4-6, 102` |
| Treasury list unbounded | `web/components/pair-trading/supply/EvidenceBlock.tsx:138` |
| Site tokens reused (values) | `web/app/globals.css:75-93, 152-179` |
| Islands bundle bytes, six builds | `pt-ui-0/islands-bundle-results_12-12-26.jsonl` |
| Briefing inventory against main | `pt-ui-0/PT-UI-0_repo-checks_12-12-26.md` section 2 |

---

## Appendix B: interactions kept (briefing `07-goals-pain-points.md` section 5; UI-68)

Each row names where the interaction lives after the upgrade and the E2E that proves it. Removing one is a spec change.

| # | Interaction today | Home after the upgrade | E2E |
|---|---|---|---|
| I-1 | Leg selection from the coin table and the leg bar, kept in the URL across views; Clear per leg; notes for dropped URL values | `SelectionBar` (4.1) and the coin table's "Long" / "Short" buttons (7.1); `selection.ts` unchanged | `pair-trading-section.spec.ts`, `pair-trading-screen.spec.ts` |
| I-2 | Screen interval 1m to 1d | Screen control deck | `pair-trading-screen.spec.ts` |
| I-3 | Anchor: Today, This week, This month, Last N bars, custom UTC instant | Screen control deck; the Pair deck's "Anchor here" writes the same key | `pair-trading-screen.spec.ts`, `pair-trading-pair.spec.ts` |
| I-4 | Mode USD or relative to BTC | Screen control deck | `pair-trading-screen.spec.ts` |
| I-5 | Narrative chip filter | Screen control deck; also feeds the pair scan's set (7.2) | `pair-trading-screen.spec.ts`, `pair-trading-pairs.spec.ts` |
| I-6 | Hide one coin's line | `ScreenView` chart (kept) | `pair-trading-screen.spec.ts` |
| I-7 | Sortable columns | Native table with `aria-sort` (7.1) | `pair-trading-screen.spec.ts` |
| I-8 | "Show more columns" | Column groups 1 to 4 by key or chip; every column of today is in a group | `pair-trading-screen.spec.ts` |
| I-9 | Lines disclosure | `ScreenView` chart (kept) | `pair-trading-screen.spec.ts` |
| I-10 | Returns or Co-movement chart tab (`chart`, `cm`) | `ScreenView` chart (kept, 7.1) | `pair-trading-screen.spec.ts` |
| I-11 | Co-movement brush selection | Co-movement chart (kept); the scatter adds its own brushing (7.1) | `pair-trading-screen.spec.ts` |
| I-12 | Coin drawer: identity rows, evidence, lineage, co-movement grid and rolling line, supply evidence, Close | `Drawer` (7.6), every part kept; evidence as named links | `pair-trading-screen.spec.ts` |
| I-13 | Pair amount and the split slider (`wl`) | Since-anchor strip, fixed-amount result labelled "before costs" (7.7) | `pair-trading-pair.spec.ts` |
| I-14 | Pair interval | Workbench deck `tf` | `pair-trading-pair.spec.ts` |
| I-15 | Ratio chart with gap bands at their real width | Canvas, Ratio mode | `pair-trading-pair.spec.ts` |
| I-16 | Each leg since the anchor | Canvas, Legs mode | `pair-trading-pair.spec.ts` |
| I-17 | 48 h inset (15m, 192 bars) | Fixed panel under the main line (7.7) | `pair-trading-pair.spec.ts` |
| I-18 | Since-anchor figures | Since-anchor strip | `pair-trading-pair.spec.ts` |
| I-19 | Context table | Evidence column, Context tab | `pair-trading-pair.spec.ts` |
| I-20 | Activity table with "via CoinGecko" rows directly under each exchange row | Activity tab cards and the drawer table (7.7) | `pair-trading-pair.spec.ts` |
| I-21 | Per-leg evidence: five blocks, each with items or a stated reason; compact strip; link to the Timeline with the same selection | `LegEvidencePanel` in the canvas column; three blocks as count lines linking to their tab (7.7) | `pair-trading-pair.spec.ts` |
| I-22 | Timeline: presets, `<` `>` `+` `-` Reset, brush click-to-move, lane chips, inspector (Escape returns focus), roving tabindex, ledger and mark sync, `tl_from` / `tl_to` / `tl_lanes` survive reload | Frozen timetable spec | `pair-trading-timeline.spec.ts` |
| I-23 | Headlines: All coins or My two legs, hide round-ups, refresh interval | Headlines tab (7.9) and the Pair evidence Headlines tab | `pair-trading-headlines.spec.ts` |
| I-24 | Freshness strip, section status and sources, collection status, `ChartStatus` per chart, named missing states, one "Powered by CoinGecko" | Shell (4.1), also in Quant Mode (UI-3, UI-45) | `pair-trading-section.spec.ts` |
