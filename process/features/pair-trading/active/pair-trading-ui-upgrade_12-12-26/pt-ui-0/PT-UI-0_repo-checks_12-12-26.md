---
name: report:pt-ui-0-repo-checks
description: "PT-UI-0 repo-side checks for the Pair Trading UI upgrade on main 545e24d: LayerChart import bundle measurement, component/prop/field inventory against the briefing zip, closure of every [BRIEFING-ZIP SYNC] tag, token corrections, and the trace of every pain point in the briefing's 07-goals-pain-points.md to a slice and criterion."
date: 12-12-26
metadata:
  type: report
  feature: pair-trading
  slice: PT-UI-0
  spec: ../pair-trading-ui-upgrade_SPEC_12-12-26.md (revision 2.2 applies this report)
  repo: jamiroV-code/psychic-train, main at 545e24d
---

# PT-UI-0: repo-side checks (12-12-26)

## 0. Outcome

| Check | Result |
|---|---|
| (b) LayerChart 2.5.0 imports, root vs `./svg` (and `ChartCore`) | Inside today's single islands bundle, subpath imports save nothing: +984 B raw, +247 B gzip. The saving comes from giving Pair Trading its **own islands entry**: −15.1 % initial gzip with root imports, −18.3 % with `./svg`, −30.3 % with `./svg` and `ChartCore`. Recommendation in section 1.4 (new owner question QU-7). |
| (a) Inventory against the briefing (`bf6ac2f6`) | 135 section files on main; all 132 briefing paths exist; 3 files are new; 17 files changed beyond the briefing's line-count convention. Component, prop and field inventory in section 2. |
| (a) `[BRIEFING-ZIP SYNC]` tags | 9 tags in the research body, all closed from the code (section 3). The other 3 occurrences are the tag's definition (line 4) and the PT-UI-0 task itself (line 190). |
| Tokens | Four errors in UI spec 5.1, fixed in revision 2.2: wrong `--an-ink-2` values; a proposed focus ring whose hue (209°) is the long-leg hue (210°); three proposed surface and border tokens that duplicate existing site tokens. With the site tokens reused, 26 of 26 contrast checks pass (section 4). |
| Pain points (UI-54) | 28 items traced. 15 gaps on main that the spec did not yet cover (raw error strings, per-row failure text, the placeholder box, unstyled view nav, light plots in Dusk, drawer and activity widths, label collisions, treasury lists, time zones, Pair-page conditions strip, duplicated evidence lists, missing drawer contents). Each becomes a spec change and a criterion (UI-55 to UI-68) in revision 2.2 (section 5). |

Scripts and raw numbers: [`scripts/measure_islands.py`](scripts/measure_islands.py), [`islands-bundle-results_12-12-26.jsonl`](islands-bundle-results_12-12-26.jsonl), [`scripts/tokcheck_pt-ui-0.py`](scripts/tokcheck_pt-ui-0.py).

---

## 1. Islands bundle: root vs subpath LayerChart imports

### 1.1 Method

- A scratch worktree of `main` (`545e24d`), `pnpm install --frozen-lockfile`, then `pnpm build:islands` (`vite.islands.config.mjs`: one library entry `islands/entry.js`, output `public/islands/spread-chart.js` plus hashed chunks; LayerChart pulls heavier marks in through dynamic imports).
- Each variant edits only the import lines named below, builds, and measures every `.js` / `.mjs` file in `public/islands/`: raw bytes and gzip level 9. "Initial" is `spread-chart.js` plus every chunk it reaches through static imports (what the browser must fetch before the first island mounts). "All" is every emitted file.
- The Pair Trading islands: `pair-trading-screen.svelte` and `pair-trading-ratio.svelte` import `Chart, Svg, Spline, Axis` from `layerchart`; `pair-trading-co-movement.svelte` uses no LayerChart (only `d3-scale`). `layerchart` 2.5.0 is installed and exports `.`, `./svg`, `./canvas`, `./html`.
- Variants P0 to P2 build a Pair-Trading-only entry (the three `mountPairTrading*` functions and their imports, copied from `entry.js`) to estimate what a separate entry would load on Pair Trading pages.

### 1.2 Results

| Variant | What changed | Initial raw | Initial gzip | All files | All raw | All gzip |
|---|---|---:|---:|---:|---:|---:|
| B0 | Baseline: shared entry, root imports | 904,583 | 210,588 | 14 | 1,138,581 | 274,055 |
| B1 | Shared entry; the two PT islands import from `layerchart/svg` | 905,567 | 210,835 | 14 | 1,139,565 | 274,299 |
| B2 | Shared entry; every SVG-only island (also `onchain-overlay`, `spread-chart`) from `layerchart/svg` | 905,567 | 211,008 | 14 | 1,139,560 | 274,465 |
| P0 | Pair Trading entry only, root imports | 753,049 | 178,708 | 16 | 994,366 | 244,659 |
| P1 | Pair Trading entry only, `layerchart/svg` | 723,430 | 172,058 | 20 | 975,096 | 241,742 |
| P2 | Pair Trading entry only, `layerchart/svg` with `ChartCore as Chart` | 591,659 | 146,837 | 8 | 739,680 | 188,986 |

### 1.3 Reading

- **Shared bundle:** subpath imports do not shrink it (B1 +0.12 % gzip, B2 +0.20 %), because islands that mix `Canvas` and `Svg` (`narrative`, `onchain-panel`, `perp`, `regime`, `simple-lines`) keep the root graph alive in the same bundle. The research's 5 to 12 % applies to a bundle that contains only the migrated islands.
- **Own entry:** a Pair Trading page would fetch 178.7 KB gzip instead of 210.6 KB (−15.1 %) with no import change, 172.1 KB with `./svg` (−18.3 %), and 146.8 KB with `ChartCore` (−30.3 %, 63.8 KB less).
- **`ChartCore`:** the Pair Trading islands use `Chart` only for x and y scales, domains and padding (no tooltip, brush or highlight context), so `ChartCore` may be enough. It must be proven by a geometry check (same path `d` strings and axis tick positions before and after, on the E2E seed).
- P-variant numbers are an estimate: with two entries, Rollup moves shared code (Svelte runtime, LayerChart core) into common chunks, so the Pair Trading page's real initial set can differ by a few KB. PT-UI-4 re-measures the real build.

### 1.4 Recommendation (spec 9.1, 12, 16 and new owner question QU-7)

1. Keep root imports while the islands share one entry: UI-51's condition ("adopt subpath imports only if measured smaller") is not met, so PT-UI-2 and PT-UI-4 do not migrate imports inside the shared bundle.
2. **QU-7 (owner):** give Pair Trading its own islands entry in PT-UI-4 (when the ratio island changes anyway), with `./svg` imports, and `ChartCore` only if the geometry check passes. It changes two shared build files that the briefing does not list as perps-held but that every island page uses: `web/vite.islands.config.mjs` (a second library entry) and `web/lib/island-loader.ts` (a second URL). `islands/entry.js` loses only the Pair Trading lines (allowed by the briefing's rule: only Pair Trading's lines may change). Recommended: yes, with the build record before and after and a check that every other island page loads byte-identical code. **Decided 12-12-26 13:22: yes.** The byte-identical check was dropped, because a second Rollup entry changes the shared entry's emitted code and chunk hashes; spec UI-69 now checks that every other island page loads zero Pair Trading chunks and passes its existing island and E2E tests.

---

## 2. Inventory against the briefing (`01-inventory.md`, main `bf6ac2f6` → `545e24d`)

### 2.1 Files

- The briefing lists 132 paths in the section folders; **all exist on main**. Main has 135; the 3 new files are `web/components/pair-trading/__tests__/ListMissing.test.tsx`, `__tests__/list-missing.json` and `web/e2e/pair-trading-section.spec.ts` (the fourth E2E file that finds the headline lane, already named in spec 7.9).
- The briefing's line counts are one higher than `wc -l` for unchanged files (it counts the final line). Files with real edits since the briefing (main commits `4147ab8`, `5711548`, `6a6f00a`, `275dca6`, `ab4774e`: "source unavailable since", one status row per source, closed codes read their phrase, values follow their status row):

| File | Lines (briefing → main) |
|---|---|
| `components/pair-trading/status/CollectionStatus.tsx` | 252 → 220 |
| `lib/pair-trading/format-value-state.ts` | 43 → 85 |
| `components/pair-trading/conditions/__tests__/ConditionsStrip.test.tsx` | 240 → 263 |
| `components/pair-trading/__tests__/CoinTable.test.tsx` | 188 → 201 |
| `components/pair-trading/evidence/__tests__/LegEvidencePanel.test.tsx` | 142 → 153 |
| `components/pair-trading/timeline/TimelineSection.tsx` | 256 → 263 |
| `components/pair-trading/evidence/LegEvidencePanel.tsx` | 220 → 225 |
| `components/pair-trading/coins/CoinTable.tsx` | 309 → 313 |
| `components/pair-trading/ValueCell.tsx` | 16 → 19 |
| `components/pair-trading/status/SectionStatus.tsx` | 79 → 75 |
| `components/pair-trading/conditions/ConditionsStrip.tsx` | 262 → 263 |
| `lib/types/pair-trading/timeline.ts` | 178 → 179 |
| `api/routers/pair_trading/{headlines, supply, timeline}.py` | 59 → 63, 61 → 64, 96 → 100 |
| `conditions/AggregatePriceCell.tsx`, `pair/ActivityTable.tsx`, `pair/ContextBlock.tsx`, `supply/EvidenceBlock.tsx`, `api/models/pair_trading/timeline.py` | same `wc -l` as the briefing's count (edited in place) |

None of these changes a prop signature the spec relies on. The briefing's frontend source copy (`03-frontend-source/`) is therefore stale for these 17 files; PLANs read main.

### 2.2 Components and props (main, non-test; 43 files under `web/components/pair-trading/`)

| Area | Exports (props) |
|---|---|
| Shell | `CoinGeckoAttribution()`, `SectionNav({views?})` (plain links, no class: the "ScreenPairTimeline" item), `SelectionBar()`, `ValueCell({value: Sourced, testId?})` |
| Screen | `ScreenProvider({children, fetchData?})` + `useScreen()`, `ScreenView()`, `ScreenChart`, `Segmented` (`SegButton`, `Group({label, children})`), `SinceAnchorCell({symbol, screen})`, `sinceAnchorValues(data)` |
| Coins | `CoinTable({chart?})`, `MarketCell({symbol, cell})`, `UniverseProvider({children, fetchData?})` + `useUniverse()` |
| Co-movement | `CoMoveProvider` + `useCoMove()`, `CoMoveView()`, `CoMoveBlock`, `cmColumns(data, leg)`, `btcVolLine(data)`, `cmFootnotes(data)` |
| Coin drawer | `CoinDetail({symbol, onClose, fetchData?, fetchCoMoveGrid?})` (inline, renders `SupplyBlock`) |
| Conditions | `ConditionsStrip` (`withMarket`), `ConditionsMarketBlock`, `AggregatePriceCell({symbol, fetchData?})`, `Num`, formatters `pct`, `share`, `ratio`, `usd` |
| Pair | `PairView({fetchers?})`, `RatioChart`, `LegsChart({data, title?})`, `ratioTitle(d)`, `SinceAnchorBox({data})`, `ContextBlock({data})`, `ActivityTable({data})`, `Figure` |
| Evidence | `LegEvidencePanel({fetchEvidence?})`: per leg five blocks "Next unlocks", "Tagged headlines", "Other supply evidence" (embeds `EvidenceBlock`), "Narrative", "Dated events", plus the compact strip (`pt-tl-stage--compact`, `data-board-surface="comparison"`) |
| Supply | `SupplyBlock`, `EvidenceBlock({symbol, fetchEvidence?, reloadKey?})` |
| Headlines | `HeadlinesPanel({fetchData?, long, short})`, `HeadlinesLane()`, `HeadlineList({lane, label, items, rows, health, collectedAt, states})`, `CoinStatePhrase({symbol, state})`, `RefreshControl({seconds, onChange, updatedAt, collectedAt, error, failedAt})`, `REFRESH_CHOICES_S`, `REFRESH_KEY` (`pt-headlines-refresh-s`), `DEFAULT_REFRESH_S` |
| Status | `SectionStatus({fetchData?, fetchCollection?})` (fetches `/collection` on mount), `CollectionStatus({fetchData?})`, `shortEntry(text)` |
| Timeline (frozen spec owns) | `TimelineSection({fetchTimeline?})`, `TimelineSwimlanesSvg`, `TimelineBrushMinimap({span, window, events, width, onMove})`, `TimelineEventLedger`, `TimelineInspectorDrawer({events, focusId, who, onPick, onClose})`, `useElementWidth`, `useReducedMotion` |

Pages: `/pair-trading/pair` renders `ConditionsStrip`, `PairView` and `LegEvidencePanel` in that order; the layout renders `h1`, `FreshnessStrip`, `SectionStatus`, `SectionNav`, `SelectionBar`, the view, `HeadlinesLane`, `CoinGeckoAttribution`.

Islands (`web/islands/entry.js`): `mountPairTradingScreen`, `mountPairTradingCoMovement`, `mountPairTradingRatio` (lines 132 to 154), each mounting with `live-props.svelte.js` and returning an `update()` handle.

Client (`web/lib/api/pair-trading/client.ts`): one `getJson(path)` with a fixed 10 s `AbortSignal.timeout`; errors are thrown as English strings that include the path ("API request timed out after 10000ms: /api/…"), which the views print verbatim.

---

## 3. `[BRIEFING-ZIP SYNC]` tags, closed

| # | Research line | Open point | Closed by (main `545e24d`) |
|---|---|---|---|
| T1 | 16 | Exact Phase 01 to 09 subcomponents | Section 2.2 above |
| T2 | 59 | Exact CSS variable names in `globals.css` and `pair-trading.css` | Site tokens: `--an-bg`, `--an-panel`, `--an-ink-1/2/3`, `--an-grid`, `--an-axis`, `--sh-0`, `--sh-1`, `--sh-rule-soft`, `--control-rule`, `--focus`, `--ink-*`, `--series-1..8`. The section CSS defines no tokens of its own; `--pt-ink-long/short` are set inline by `chart-ink.ts` (`inkVars()`). Section 4 for the values |
| T3 | 102 | Public API of `selection.ts` | `Mode`, `Tf` (`1m`, `5m`, `15m`, `1h`, `4h`, `1d`), `ChartTab` (`returns`, `co-movement`), `Selection`, `DEFAULT_SELECTION`, `ParamSource`, `parseSelection(params, universe?)`, `serializeSelection(s)`, `SelectionUpdate`, `usePairSelection(universe?)` |
| T4 | 116 | Existing query key for the active tab | None exists. `chart` switches the Screen chart only. The spec's new `pt_tab` (parsed in `view-params.ts`) is the first tab key |
| T5 | 122 | Field names for the column groups | `ScreenResponse` since-anchor rows; `CoMoveRow`: `coin_id`, `symbol`, `state`, `reason`, `corr_btc`, `corr_btc_7d`, `corr_btc_90d`, `corr_btc_change_vs_90d`, `beta_btc`, `residual_vol_per_day`, `ratio_vol_per_day`, `corr_btc_history`, `corr_with_leg`, `span` (`WindowSpan`: `start`, `end`, `bars_expected`, `bars_used`, `first_bar`), `quote`, `source_id`, `market`, `fx_source_id`, `is_btc_reference`; `CorrValue`: `r`, `low`, `high` |
| T6 | 133 | Uncovered matrix combinations | `CM_OPTIONS` (`web/lib/pair-trading/co-movement.ts:7`) offers 1h, 4h × 7, 30, 90 d and 1d × 30, 90 d; `1d-7d` is not offered and `parseSelection` drops it with "Co-movement 1d-7d is not shown: daily returns over 7 days." The matrix offers the same eight; the hatched not-covered cell applies only to coverage below 80 % |
| T7 | 137 | Snapshot governance in the Coverage tab | `governance_spaces.json` (`{as_of, status, note, spaces}`), 3 coins mapped today; the Coverage tab shows mapped or not per coin |
| T8 | 149 | Fixed-notional server fields | `PairResponse`: `fixed_amount_result_usd`, `fixed_amount_result_fraction`, `fixed_amount_label_key` (`"before-costs"`), with the request's `wl` (long share of the amount) and `n`; plus `ratio_change`, `long_change`, `short_change` |
| T9 | 153 | 15m inset parameters | `InsetSeries` with `tf = "15m"`, `INSET_BARS = 192` (48 h), `api/analytics/pair_trading/pair.py:38-39` |

---

## 4. Token corrections (UI spec 5.1)

| Spec revision 2 | Problem found | Revision 2.2 |
|---|---|---|
| `--an-ink-2` `#4a4138` / `#d6cab9` (9.82 / 10.64) | Not the repo values | `#55483d` / `#d7ccbe` (8.68 / 10.86 on `--an-bg`) |
| `--pt-focus-ring` `#1a4f82` / `#8ec8ff` | Hue 209° in both themes, the long-leg hue (210° / 208°): breaks "hue means leg only" | Reuse the site's `--focus` (`#27211c` / `#f6eee3`, hue 27° / 35°): 15.64 / 14.94 on `--an-bg`, ≥ 12.4 on every section surface and tint |
| `--pt-border-ui` `#8b7f70` / `#8c8275` | Duplicates `--control-rule` | Reuse `--control-rule` (`#7a6c5e` / `#b0a08e`): 5.00 / 6.76 on `--an-bg`, 4.40 / 6.24 on `--sh-0`, 4.67 / 5.62 on `--sh-1` |
| `--pt-surface`, `--pt-surface-alt`, `--pt-border-hair` | Duplicate `--sh-1`, `--sh-0`, `--sh-rule-soft` | Reuse them; `--sh-rule-soft` is 1.44 / 1.67 on `--an-bg`, decorative only |
| `--pt-tint-long`, `--pt-tint-short` | None | Kept, the only new tokens, defined in `pair-trading.css` (never in `globals.css`, which the briefing reserves for owner-approved changes) |

`scripts/tokcheck_pt-ui-0.py` checks 26 pairs (every ink on `--an-bg`, `--sh-0`, `--sh-1` and the tints; `--control-rule` and `--focus` on every surface): 0 failures. The lowest text pair is the short-leg ink on `--sh-0` in Paper, 4.84.

---

## 5. Pain-point trace (`07-goals-pain-points.md`, UI-54)

"Main" says whether the item is still true on `545e24d`. "Spec" is where revision 2.2 handles it; new criteria are UI-55 to UI-68.

| # | Pain point (briefing section) | Main | Spec | Criterion |
|---|---|---|---|---|
| PP-1 | Timeline 17.4 to 18.1 s, `/evidence` 15.8 s, against the 10 s web abort (2) | True | Speed: Timetable Slice 1a (read model). UI: slow and failed states, no silent cap (5.3, G-1) | TT-4, TT-67; **UI-55** |
| PP-2 | Timeouts on `/screen`, `/screen/co-movement`, `/conditions`, `/collection` under load; "not loaded (failed at …)" in every coin-table row; four error lines (2) | True (`CoinTable.tsx:261`) | One failure note per block; status telemetry fetched after the view's data, `/collection` only on demand (5.3, G-2) | **UI-56** |
| PP-3 | Cold `/collection` 8.2 s (B-i, 2) | Runbook fix, done-with-gap | Out of UI scope (runbook); the on-demand fetch of G-2 takes it off the first load | UI-56 |
| PP-4 | Pair evidence, context and activity each fail with a raw error line (2) | True (`PairView` `ErrorNote`) | G-1, G-2 | UI-55, UI-56 |
| PP-5 | "Events in this window" box with a "Placeholder" badge (2) | True (`PairView.tsx:175`, `pair-format.ts:11`) | Removed; its role is the Events tab and the compact timetable slot (7.7, G-3) | **UI-57** |
| PP-6 | E2E seed drift with wall-clock time (2) | Open, Low | Out of UI scope (test seed); a drift failure in a moved spec is reported as non-UI | none |
| PP-7 | B-m: Screener reads 1-minute bars (2) | Blocked | Out of scope (not this section's UI) | none |
| PP-8 | Coin-drawer co-movement line near-flat on the fixed −0.2 to 1.0 scale (2) | Accepted by the owner | Kept as drawn (owner decision); the readout strip prints the exact r under the pointer, so a flat line still reads (7.6) | UI-64 |
| PP-9 | Pages 42,000 to 55,000 px tall, 80 % headline lane, no paging (3) | True | Lane leaves every route (QU-3); the Headlines tab shows 20 items per lane with "Show 20 more"; a page-height budget (7.9, G-4) | UI-46; **UI-58** |
| PP-10 | Status stack: chart starts about 1,100 px down at 1440 px (3) | True | Shell compaction (4.1), `ConditionsStrip` to the Conditions tab with the one-line bar; a measured budget for the first chart or table (G-5) | **UI-59** |
| PP-11 | Two time zones on one screen (3) | True | Every section time in UTC with the suffix; the readout strip adds the device's local time; the site strip's Brussels clock stays (site-wide) (5.4, G-6) | **UI-60** |
| PP-12 | View nav reads "ScreenPairTimeline" (3) | True (`SectionNav.tsx`, no class) | Styled as tabs with gaps and a current-view underline (4.1, G-7) | **UI-61** |
| PP-13 | Dusk half-applied: Screen chart, co-movement scatter, Pair charts light inside dark cards; site nav light (3) | True (only the Timeline stages carry `data-board-surface="comparison"`) | Every section plot stage opts in (5.1, G-8). The site nav is site-wide (out of scope); Quant Mode hides it in the section | **UI-62** |
| PP-14 | Raw technical error strings (3) | True (`client.ts`) | Plain sentence, Retry, technical text in a disclosure (5.3, G-1) | UI-55 |
| PP-15 | Coin table: per-row failure text; run-on registry sentence; leg buttons "L" / "S" (3) | True (`CoinTable.tsx:261, 289, 299`) | G-2; registry summary as a per-venue list; buttons read "Long" and "Short" (7.1, G-9) | UI-56; **UI-63** |
| PP-16 | Coin drawer inline, wide 9-column table, raw URLs; 942 px wide at 390 px (3) | True (`CoinDetail.tsx`) | Drawer primitive (6.9); identity as a definition list per registry row; links named by host with the full URL on copy; no element wider than the viewport (7.6, G-10) | UI-19; **UI-64** |
| PP-17 | Pair activity table 12+ columns clipped at 1440 px; 703 px page at 390 px (3) | True (`ActivityTable.tsx`, 11 columns) | Cards per venue in the evidence column and under 768 px; the full table in the drawer with a sticky first column; "via CoinGecko" rows stay under their exchange row (7.7, G-11) | **UI-65** |
| PP-18 | Axis labels collide at 390 px; the two leg end labels overlap (3) | True (islands) | Tick count from width; end labels dodge, else move to the readout (9.1, G-12) | **UI-66** |
| PP-19 | "Other supply evidence" lists every treasury holder (ETH 50+, many 0 %) (3) | True (`EvidenceBlock.tsx:138`) | First 10 as served, then "Show all n" (7.6, 7.7, G-13) | **UI-67** |
| PP-20 | Timeline: right-edge clipping, truncated row label, 390 px cut (3) | True | Frozen timetable spec (placement and small screens) | TT-7 to TT-16, TT-63 to TT-66 |
| PP-21 | Other pages look more uniform (3) | True | One design system and one three-zone view layout (5, 6, 7) | UI-1, UI-2 |
| PP-22 | BTC coin drawer 7,081 px tall at 1440 px, 10,379 px at 390 px (3) | True | G-10 and G-13; sections of the drawer are disclosures, closed except the header and price | UI-64, UI-67 |
| PP-23 to PP-27 | Phase 07 EVL fixes to keep: Dusk stages, label placement, gap noise merge, one-row conditions lane, URL window clamp (4) | Kept on main | Constraint row in 18; frozen timetable keeps them; UI-62 extends the Dusk rule to every view | UI-62; frozen TT criteria |
| PP-28 | Interactions to preserve (5) | Present on main | Appendix B lists each with its new home and its E2E. Two gaps found: the coin drawer's identity rows, lineage and co-movement grid were missing from 7.6, and the Pair page's evidence lists would appear twice (G-14, G-15) | **UI-68** |
| — | Owner notes (6) | Empty | Nothing to trace | none |

Also found while tracing (not in the briefing's list):
- **PP-29**: the Pair page also opens with a full `ConditionsStrip` (`app/pair-trading/pair/page.tsx`), adding to the status stack. Revision 2.2 replaces it with the same one-line market context bar (7.7, G-16, UI-47 extended).
- **Label clash**: the workbench's "split" control (canvas width) would share a word with the existing fixed-amount split (`wl`, long share of the amount). Revision 2.2 names the canvas control "Canvas width" (7.7).

### 5.1 Gaps turned into spec changes (revision 2.2)

| Gap | Change | Section | Criterion | Slice |
|---|---|---|---|---|
| G-1 | Loading, slow and failed states; `client.ts` gives typed errors (`timeout`, `http`, `network`) with an optional per-call timeout (default 10 s unchanged) | 5.3, 9.1 | UI-55 | PT-UI-1 |
| G-2 | One failure note per block, never per row; status telemetry after the view's first data; `/collection` only when its disclosure or the Coverage tab opens | 5.3 | UI-56 | PT-UI-2 (Screen), PT-UI-4 (Pair) |
| G-3 | Remove the placeholder box and `EVENTS_SENTENCE` | 7.7 | UI-57 | PT-UI-4 |
| G-4 | Headlines tab: 20 items per lane, "Show 20 more"; page-height budget | 7.9 | UI-58 | PT-UI-2 |
| G-5 | First chart or table within 400 px of the page top at 1440 × 900 (340 px in Quant Mode) | 4.1 | UI-59 | PT-UI-2, PT-UI-4 |
| G-6 | UTC everywhere with suffix; local time in the readout | 5.4 (new) | UI-60 | PT-UI-1 |
| G-7 | `SectionNav` as styled tabs | 4.1 | UI-61 | PT-UI-1 |
| G-8 | `data-board-surface="comparison"` on every section plot stage | 5.1 | UI-62 | PT-UI-2, PT-UI-4 |
| G-9 | Registry summary as a per-venue list; "Long" and "Short" buttons | 7.1 | UI-63 | PT-UI-2 |
| G-10 | Coin drawer contents and widths | 7.6 | UI-64 | PT-UI-2 |
| G-11 | Activity cards and the drawer table | 7.7 | UI-65 | PT-UI-4 |
| G-12 | Axis tick density and end-label dodge in the islands | 9.1 | UI-66 | PT-UI-2, PT-UI-4 |
| G-13 | Treasury lists capped at 10 with "Show all n" | 7.6, 7.7 | UI-67 | PT-UI-2, PT-UI-4 |
| G-14 | Coin drawer keeps identity rows with evidence, lineage, the 3 × 3 grid and rolling line | 7.6 | UI-64, UI-68 | PT-UI-2 |
| G-15 | One home per list on the Pair page: `LegEvidencePanel`'s "Tagged headlines", "Next unlocks" and "Other supply evidence" show a one-line count per leg linking to the tab that holds the list | 7.7 | UI-68 | PT-UI-4 |
| G-16 | Market context bar replaces `ConditionsStrip` on the Pair page | 7.7 | UI-47 | PT-UI-4 |

### 5.2 Constraints from the briefing that revision 2.2 adds to section 18

- `web/islands/entry.js` is shared: only Pair Trading's own lines change (the three `mountPairTrading*` functions and their imports).
- `web/app/globals.css`: no token added or changed; the two new tokens live in `pair-trading.css`.
- `web/package.json`: no new dependency (already the spec's rule).
- `AppNav.tsx`, `playwright.config.ts`, `route-inventory.ts`: untouched (Quant Mode is CSS keyed on an attribute).
