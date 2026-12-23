---
name: research:step-03-synced-chart-stack-spec
description: "Step 3 SPEC of the quant-platform roadmap: the site-wide UTC epoch-ms bus (createEpochSync lifted from Pair Trading), a Lightweight Charts v5 N-pane synchronized stack fed by the Step 2 catalog, the /workbench research route, LayerChart per-layer imports and live props, island cursor bridging and route-scoped bundles, plus the requirements it locks on Step 2."
keywords: step 3, charts, lightweight charts, v5, panes, addPane, setStretchFactor, createEpochSync, epoch bus, crosshair, as_of, readout strip, workbench, catalog client, decimation refetch, min-max, markers, chart markers, brush, layerchart, per-layer imports, live props, panel-sync, island chunks, route-scoped bundles, D-40
date: 21-12-26
revision: r1.2 (22-12-26) — owner decisions S34-Q1..Q5 recorded (all A, no content change). r1.1 (21-12-26) — validation pass applied (1 HIGH: linear time axis over mixed and decimated points; 4 MEDIUM: ReadoutStrip moved not copied, FreshnessStrip without domain, island loader URLs, nav entry). r1: first draft after Narrative P5 (#316) and Pair Trading (#331) merged, before Step 2 PLAN (owner decision 11)
status: VALIDATED-DRAFT (r1.2, lean single-pass validation 21-12-26, owner decisions 22-12-26). No PLAN, no code. Depends on Step 2 (step-02-catalog-transforms-spec.md r3 + addendum S34), D-40 (approved 21-12-26). Step 4 builds on it.
---

# Step 3: Synchronized chart stack (charts frontend)

**STATUS: VALIDATED-DRAFT r1.2.** Owner decisions S34-Q1..Q5 taken 22-12-26 (all A). No PLAN, no code. Written now so the frontend contract locks Step 2's catalog API before Step 2
PLAN (owner decision 11, 21-12-26). Section (f) lists what Step 2 must provide; Step 2 carries them as addendum S34.

## Summary

Step 3 gives the site one way to stack any catalog series on one UTC time axis. (1) The Pair Trading epoch bus
(`createEpochSync`) becomes the site-wide bus. (2) A **Lightweight Charts v5** stack (`SyncedStack`) draws up to 8
panes from one `POST /api/catalog/query`, with one crosshair, a readout that shows each pane's latest observation at or
before the cursor with its own as-of date, chart markers on every pane, and server re-fetch on zoom. (3) A new research
route **`/workbench`** hosts the stack (D-40: research workspace, no directional labels, no backtest statistics). (4)
Existing LayerChart islands move to per-layer imports, all mounts gain live props (`update`) and a cursor bridge to the
bus, and the island bundle splits by route. Step 3 adds no transform UI, no Quant Mode change and no saved workspaces:
those are Step 4.

**Sources, in conflict order:** (1) `main` at `5f330572` (21-12-26); (2) governance D-40 (approved 21-12-26 with the
owner's two syncs), Step 2 SPEC r3, Pair Trading UI spec (`pair-trading-ui-upgrade_SPEC_12-12-26.md` 4.3, 5.4, 6.1-6.3,
8.7-8.9, 9.4); (3) roadmap §1.4, §4.1-4.2, §8.1 and Phase 1. Code read: `web/components/pair-trading/shared/epoch-sync.ts`,
`EpochSyncProvider.tsx`, `web/islands/{entry.js,pair-trading-entry.js,live-props.svelte.js,panel-sync.svelte.js}`,
`web/vite.islands.config.mjs`, `web/app/layout.tsx`, `web/e2e/route-inventory.ts`, `web/components/chart/ChartStatus.tsx`.
Library: Lightweight Charts 5.x (Apache-2.0; latest seen 5.4.0, December 2026).

**Markers:** `[SPIKE]` = library behaviour PLAN proves with a throwaway test first. `[PLAN VERIFY]` = a repo fact PLAN
re-reads before relying on it. `[STEP-2 REQ]` = a requirement on Step 2 (section f).

**Out of scope:** transform dock, Quant Mode site-wide, keymap and palette site-wide, `/api/workspaces` (Step 4);
backtests, event study launch targets beyond feature detection (Steps 5-6); any API change other than section (f);
rewriting `panel-sync.svelte.js` internals.

---

## Facts on `main` that shape Step 3

| # | Fact | Where |
|---|---|---|
| F1 | `createEpochSync` exists: `{rangeMs, cursorMs, anchorMs, asofMs}`, integer UTC ms (throws otherwise), one flush per rAF, not React state. | `web/components/pair-trading/shared/epoch-sync.ts` |
| F2 | Pair Trading islands already expose `setCursor(ms)` and take `onCursor`; the bus is wired on the Pair page. | `web/islands/pair-trading-entry.js` |
| F3 | Four older mounts (`mountSpreadChart`, `mountRegimePanel`, `mountPerpPane`, `mountNarrativePanel`) have no `createLiveProps`/`update`; four newer ones do. | `web/islands/entry.js:24-131` |
| F4 | Eight islands import the root `layerchart` barrel (comparison-lines, narrative-panel, onchain-overlay, onchain-panel, perp-pane, regime-panel, simple-lines, spread-chart); `mindshare-v2` already uses `layerchart/svg`. | `web/islands/*.svelte` |
| F5 | The island build has two entries (`spread-chart`, `pair-trading`); every non-PT page loads the whole `spread-chart.js`. | `web/vite.islands.config.mjs` |
| F6 | `panel-sync.svelte.js` couples onchain and perp panes by integer day index; `simple-lines` and `comparison-lines` use epoch ms with a `guideStore`. | `web/islands/` |
| F7 | `lightweight-charts` is not a dependency yet. | `web/package.json` |
| F8 | The site runs on plain http over Tailscale: no `crypto.subtle`, no `navigator.clipboard` (project lesson). StrictMode remounts must forget aborted requests (useTileLoader lesson). | project memory |
| F9 | `freshness-coverage-guard.test.ts` requires `<FreshnessStrip />` per page and `<ChartStatus />` per chart. | `web/lib/__tests__/` |

---

## (a) Site-wide epoch bus

- Move `epoch-sync.ts` and `EpochSyncProvider.tsx` to `web/lib/quant/epoch-sync.ts` and
  `web/components/quant/EpochSyncProvider.tsx`. The Pair Trading paths stay as one-line re-exports, so no PT import or
  test changes (`epoch-sync.test.ts` runs against both paths).
- The contract is unchanged (F1). Additions, all optional and backward compatible:
  - `brushMs: [number, number] | null`: a selected window that is not yet the range (Shift+drag, (c)).
  - `source` on `set` (`"pointer" | "keyboard" | "url" | "island:<id>"`), passed to listeners so a pane ignores its own
    echo and never loops.
- One bus per page. A page that has no stack and no island cursor creates none.

## (b) Lightweight Charts stack (`SyncedStack`)

**Placement.** Lightweight Charts is framework-free, so it is mounted from a React client component, not a Svelte island:
`web/components/quant/SyncedStack.tsx` + `web/lib/quant/stack/` (pure TS: request builder, response mapper, readout
lookup, marker layout). The library is loaded by dynamic `import("lightweight-charts")` inside the component, so only
routes that render a stack download it (gate S3-G8). No change to the Vite island build for this.

**Props.**
```
SyncedStack({ panes: PaneDef[], bus: EpochSync, scope: "monitoring" | "research",
              asOfMs?: number | null, height?: number, testid: string })
PaneDef = { pane_id, stretch: number (0.5-4, default 1), series: [ { ref_id, kind: "line" | "ohlc",
            series_id | ohlc_group, transforms?: [...], style?: "line" | "step" | "histogram" | "candles" } ] }
```
`scope` is passed through to Step 2 unchanged `[STEP-2 REQ R1]`; Step 3 callers on `/workbench` pass `research`.

**One chart, N panes.** One `createChart` per stack; pane 0 holds the first `PaneDef`, every other pane is created with
the v5 pane API (`addSeries(..., paneIndex)`; `panes()[i].setStretchFactor(stretch)`) `[SPIKE: 5.x pane API names and
per-pane price scales, pinned at PLAN]`. Limits follow Step 2: ≤ 8 panes, ≤ 6 series per pane, ≤ 24 series.
- **Time.** Catalog `timestamps_ms` are converted once to the library's `UTCTimestamp` (seconds); a series whose cadence
  is below 1 s does not exist in the catalog. All axis and readout text is UTC with the suffix; the readout adds the
  device's local time for the cursor (PT 5.4).
- **Linear time axis (validation H-1).** The library spaces every distinct time point equally (logical index), so a
  union of irregular times (gaps, weekly points, Min-Max points at their original timestamps) would bend the x axis.
  The client therefore draws on a **regular draw grid**: step `g` = the smallest of each series' `native_step_ms` (not
  decimated) or `bucket_ms / 2` (decimated), raised to at least `(to_ms − from_ms) / (4 · viewport_px)`; every drawn
  point is snapped to its grid slot (a Min-Max pair becomes the bucket's two half-slots, in time order, so a wick
  stays within one pixel of its true place), and empty slots are whitespace. The readout and markers use the
  unsnapped arrays. `[SPIKE: whitespace grid of 16k slots keeps S3-G9]`
- **Mixed cadences on one time scale.** The library's time scale is the union of all series' times (all on the grid). Lines from slower
  series are drawn with `LineType.WithSteps` by default (a value holds until the next observation; nothing is
  interpolated between observations). A point with `gap_flags[i] = true` is preceded by a whitespace item, so the line
  breaks at a gap and never bridges it.
- **OHLC.** `kind="ohlc"` → candlestick series from the `ohlc` arrays; a null bar is whitespace. Volume, when shown, is
  a histogram in its own pane.
- **Scales.** Each pane gets its own right price scale; `default_scale` from `SeriesMeta` picks the mode
  (`log` → logarithmic; `percent`/`bps`/`zscore` → normal with unit suffix). No horizontal reference lines or bands are
  drawn by Step 3 in any scope.
- **Attribution.** The library's `attributionLogo` option stays at its default, or the licence NOTICE is shown in the
  site's credits; PLAN picks one and records it with the licence check (S3-G10).

**Data flow.**
1. On mount and on every committed range change, build one catalog request for the whole stack: `from_ms`/`to_ms` from
   the bus range, `viewport_px` = plot width in CSS px (rounded, clamped 50-4096), `as_of_ms` from the bus, all panes.
2. **Re-fetch on zoom/pan:** the library's visible-range change is debounced 250 ms; a request is sent only when the
   new range leaves the loaded range or when any series in view reports `decimation.method ≠ "none"` and the new span is
   ≤ 50 % of the loaded span. Old data stays drawn until the answer arrives.
3. **One request in flight per stack.** A new request aborts the previous one (`AbortController`); an aborted or
   superseded answer is dropped by request sequence number; a StrictMode remount starts clean (F8).
4. `state` per series is shown, never hidden: `empty`, `unavailable` (reason), `refused_mutable` ("Not recorded as known
   on that date"), `queued`/`failed` (diagnostics, Step 4 only). The pane keeps its slot with the phrase.
5. Every pane has a `<ChartStatus />` fed by that pane's `chart_health` (worst state of its series) (F9).

**Crosshair and readout.**
- Pointer moves set `cursorMs` on the bus with `source="pointer"` (at most once per frame). Every pane shows the same
  vertical line at that instant (`CrosshairMode.Magnet` on OHLC panes only `[SPIKE]`).
- The readout strip (PT 6.1 contract: `web/components/pair-trading/shared/ReadoutStrip.tsx` moves to
  `web/components/quant/ReadoutStrip.tsx`, the PT path re-exports it; no copy) has one line per pane: per series, the **latest observation with
  `timestamp ≤ cursorMs`** found by binary search on the series' own arrays (not the library's snapped point), its value
  with unit and its `as_of_dates` entry ("1d · 2026-12-20 · known 2026-12-21 06:10 UTC"). If that observation is older
  than 2 native steps, the line says how old it is. No React render per pointer move (textContent in rAF).
- Keyboard: when the stack has focus, Left/Right move the cursor one bar of the fastest series; Home/End to the range
  ends (the stack is a focusable `role="application"` region with an `aria-describedby` key hint and a hidden live region
  that announces the readout on keyboard moves only).

**Markers.**
- User chart markers come in the catalog response (`markers`, `kind="user"`) and are drawn on **every** pane as a
  vertical dashed line (one pane primitive per pane, same timestamp) with the label in the readout, not on the canvas.
- `change_point` and `event` markers belong to their `ref_id`'s pane only.
- Adding a marker (key `m`, Step 4) writes through the existing `/api/chart-markers` with its revision check; Step 3 only
  draws.

**Brush (Shift+drag).** Shift+drag across any pane sets `brushMs` on the bus and shows a shaded window across all panes
with three actions: "Zoom to selection" (sets `rangeMs`), "Clear", and on monitoring pages "Open in workbench"
(`/workbench?...` with the pane series and the window). On `/workbench`, "Event study" and "Backtest" appear only when
their routes answer 200 at load (PT 8.8 rule: nothing points at something unbuilt).

**URL state.** The stack does not own the URL. A host page may serialise `rangeMs`, `asofMs` and its panes; `/workbench`
does (c).

## (c) `/workbench` research route

- New route `web/app/workbench/page.tsx`: a research workspace under D-40 (route rule: every route except `/backtest`,
  `/research/*` and `/workbench` is a monitoring page). It shows **data and verdict-free transforms only**: D-40 gives
  `/workbench` no label allowance and no backtest statistics; `test_perp_label_scope.py` gains no allowance for it.
- Layout: `<FreshnessStrip />` without `domain` (the prop is optional; without it the strip shows global freshness,
  which fits a page that mixes domains; checked on `main`), a pane
  list (add, remove, reorder, stretch), a series picker on `GET /api/catalog/series` (search by `q`, filter by domain,
  family, cadence, vintage class; shows freshness and vintage class), the stack, and the readout.
- URL holds the state so a link reproduces the view: `panes` (compact JSON, base64url, ≤ 2 KB), `from`, `to`, `asof`
  (UTC ms). Over 2 KB the page says so and keeps the state in memory only; saved workspaces arrive in Step 4.
- "As known on" control (PT AsofControl pattern): sets `asofMs`; mutable series then show `refused_mutable`.
- Every series row shows its `vintage_class`, and `mutable_warning` series carry a visible "may be revised" tag.
- Added to `web/e2e/route-inventory.ts` and to the nav rail as one entry "Workbench" after "System" (`AppNav.tsx`
  is a flat list today; no group is added); D-40 header line on the
  page: "Research workspace: data and transforms, no signals."

## (d) Existing islands: cursor bridge, live props, per-layer imports

1. **Live props (F3).** `mountSpreadChart`, `mountRegimePanel`, `mountPerpPane`, `mountNarrativePanel` gain
   `createLiveProps` and return `{ update, setCursor }` like the newer mounts; their React wrappers call `update(next)`
   instead of unmount/remount, so user zoom survives a data refresh (gate S3-G5).
2. **Per-layer imports (F4).** Every island imports from `layerchart/svg` or `layerchart/canvas` (and the matching
   component sub-paths), never the root barrel; a lint guard fails on a root `from "layerchart"` import.
3. **Cursor bridge (F6).** Each island handle exposes `setCursor(epochMs | null)` and calls `onCursor(epochMs | null)` at
   most once per frame. For `panel-sync` islands the conversion is done at the boundary: `index → gridDates[index]` →
   ms out, ms → nearest index with `gridDate ≤ ms` in. Their internal index coupling is not rewritten (non-goal); a page
   with several islands then shares one cursor through the bus.
4. **Route-scoped bundles (F5).** Split the `spread-chart` entry into one entry per route family (`regime`, `onchain`,
   `perp`, `narrative`, `pairs`, `screener-lines`), keeping `spread-chart.js` as a thin compatibility entry until every
   wrapper points at its own entry (`web/lib/island-loader.ts` holds the URLs as constants: `ISLAND_URL`,
   `PAIR_TRADING_URL`, `ISLAND_CSS`; it gains one constant per entry). Shared code goes to hashed chunks. CSS stays one
   file (`cssCodeSplit: false`), so S3-G8 measures JavaScript only.

## (e) Files

New: `web/lib/quant/{epoch-sync.ts, catalog-client.ts, stack/{request.ts, response.ts, readout.ts, markers.ts}}`,
`web/components/quant/{EpochSyncProvider.tsx, SyncedStack.tsx, ReadoutStrip.tsx (moved), BrushActions.tsx, SeriesPicker.tsx}`,
`web/app/workbench/{page.tsx, workbench.css}`; tests `web/lib/quant/__tests__/{stack-request, stack-response,
readout, catalog-client}.test.ts`, `web/components/quant/__tests__/synced-stack.test.tsx`,
`web/e2e/{workbench.spec.ts, stack-sync.spec.ts}`, `web/lib/__tests__/layerchart-imports-guard.test.ts`.
Modified: `web/package.json` + lockfile (`lightweight-charts` 5.x, exact pin), `web/islands/*.svelte` (imports, cursor
bridge), `web/islands/entry.js` (live props, entries), `web/vite.islands.config.mjs` (entries), the four wrappers of F3,
`web/lib/island-loader.ts`, PT `epoch-sync.ts`/`EpochSyncProvider.tsx`/`ReadoutStrip.tsx` (re-exports), `web/e2e/route-inventory.ts`,
`web/components/shell/AppNav.tsx` (one entry).
Untouched: every `api/` file (Step 2 owns the API); `web/app/layout.tsx` (Step 4); every PT component except the two
re-exports; `test_perp_label_scope.py`.

## (f) Requirements on Step 2 (`[STEP-2 REQ]`, carried as Step 2 addendum S34)

| # | Requirement | Why |
|---|---|---|
| R1 | Request field `scope: "monitoring" \| "research"`, **default `"monitoring"`**. Monitoring scope: only ops in `MONITORING_OPS` (Step 4 (c)), else 422 `op-not-allowed-in-scope`; output fields and op names use the monitoring aliases; `extras.static` carries no band constants; the response passes `no_verdict.py`'s payload check. | D-40 owner sync 1 (band-free, `no_verdict.py`). |
| R2 | `GET /api/catalog/series?ids=a,b,...` (≤ 48 ids) returns those entries in request order, unknown ids listed in `missing`. | Restoring a URL or a workspace without a search per series. |
| R3 | Each response series carries `cadence` and `native_step_ms` (null for `event`). | Step-line drawing, gap breaks and "how old" in the readout without a second request. |
| R4 | `decimation.native_points` and `output_points` are always present (already in r3) and `decimation.loaded_from_ms`/`loaded_to_ms` echo the trimmed window. | Re-fetch rule (b) step 2. |
| R5 | The `narrative` and `pair_trading` inventory rows (`[SYNCED 22-12-26]`) are resolved at Step 2 PLAN against `main` after #316 and #331. | Step 4 overlays on `/narrative` and `/pair-trading` need catalog ids. |
| R6 | User markers (`kind="user"`) are returned for every request regardless of pane, ≤ 512, so every pane can draw them. | (b) markers. |
| R7 | A 4xx body is `{code, field, message}` with a closed `code` set, so the UI prints a fixed phrase per code. | No raw error text in the UI (PT raw-code check). |

## (g) Non-goals

Transform dock, Quant Mode, site keymap and palette, workspaces API (Step 4); drawing tools (trend lines, Fibonacci);
WebSockets or streaming; any trading or order UI; labels, scores, ranks or backtest numbers anywhere; rewriting
`panel-sync.svelte.js`; replacing LayerChart on existing pages; server-side rendering of charts.

## (h) Hard Exit Gate

| Gate | Test | Pass condition |
|---|---|---|
| S3-G1 Bus | `epoch-sync.test.ts` on both import paths | Existing tests green unchanged; `brushMs` integer check; a listener never receives its own `source` echo loop (planted loop terminates after 1 flush). |
| S3-G2 Request/response | `stack-request.test.ts`, `stack-response.test.ts` | Request matches Step 2's model (validated against the generated OpenAPI schema); ms→s conversion exact; draw grid regular (x of a time is linear within 1 px at 1440 px on a fixture with gaps, weekly points and Min-Max pairs); whitespace inserted before every `gap_flags=true` point; null OHLC bar → whitespace; step lines on non-OHLC panes. |
| S3-G3 Readout | `readout.test.ts` (property, 500 seeded cases) | For a cursor `c`, each series shows the max timestamp `≤ c` and its own `as_of_dates` entry; never a point after `c`; never a value between two observations. |
| S3-G4 Sync E2E | `stack-sync.spec.ts` (fixture catalog: 15m OHLC + 1h funding + 1d on-chain + 1w macro, 6 panes) | One pointer move → the same x on every pane (±1 px at 1440 px); readout lines match the fixture; zoom in → one new request, `native_points` honoured; pan of one bucket → no request; 20 fast wheel steps → ≤ 2 requests answered, the last range wins. |
| S3-G5 Live props | wrapper tests + E2E on `/regime`, `/perp`, `/narrative`, `/pairs/[a]/[b]` (their tests are in no run list today; Step Q E-1 brings them back first) | After a data refresh, a user-zoomed island keeps its zoom; zero unmount calls on update. |
| S3-G6 Imports | `layerchart-imports-guard.test.ts` | No root `layerchart` import under `web/islands/`; fails red on a planted one. |
| S3-G7 Freshness | `freshness-coverage-guard.test.ts`, `freshness-all-pages.spec.ts` | Green; `/workbench` mounts `<FreshnessStrip />` and one `<ChartStatus />` per pane. |
| S3-G8 Bundles | build report + E2E network log | Routes without a stack fetch no `lightweight-charts` chunk; each non-PT page fetches only its own island entry (+ shared chunks); `spread-chart.js` initial transfer drops vs the `5f330572` baseline (number recorded). |
| S3-G9 Performance | `stack-sync.spec.ts` perf probe | 6 panes × 3,200 points (decimated at 1,600 px): first draw after response ≤ 150 ms, pointer move to readout ≤ 16 ms p95 (CI Chromium). |
| S3-G10 Licence and scope | licence check, `test_perp_label_scope.py`, route inventory | `lightweight-charts` Apache-2.0 recorded with its attribution choice; label guard unchanged and green; `/workbench` in the inventory; axe: 0 serious/critical on `/workbench` (light and Dusk). |
| S3-G11 No regressions | full web vitest + Playwright (all specs incl. PT E2E) + full api suite | Pass counts ≥ baseline at the Step 3 base commit; no API file changed. |

## Open questions

**Owner decisions (j, 22-12-26): S34-Q1 to S34-Q5 all A**, as recommended (brief
`briefs/steps-3-4-open-decisions_21-12-26.md`): Q1 monitoring statistics = the Step 4 (c) set, band-free and
`no_verdict.py`-compliant; Q2 ids with a banned word refused in monitoring scope, kept on `/workbench`; Q3 `?quant=`
is tab-only; Q4 `/workbench` is one rail entry after "System"; Q5 no Quant Mode layout change below 1024 px. Nothing
is open for the owner. Design calls made here (owner rule "you decide"): Lightweight Charts mounted from React, not Svelte
(framework-free library, Next splits it per route, no island build cost); step lines for every non-OHLC series (honest
"value holds until the next observation"); `/workbench` as one flat rail entry; a regular draw grid for a linear time axis.

## Audit fixes (22-12-26, checked against main 6e68b9db)

The owner had an agent audit the full set. Where this section and older text differ, this section wins.

| Point | Fix |
|---|---|
| Rail | `/workbench` is one of five new rail links (10 today, 15 at the end). The rules for the rail and the `g` keys are in Step 4, "Audit fixes". |
| Step Q (approved 23-12-26): colours | The PLAN of this step creates `web/lib/chart-theme.ts`. Lightweight Charts draws on a canvas and cannot read CSS colours, so its Paper and Dusk colours come from that file (Step Q F26, Q-D3: plots are dark in Dusk). |
| Step Q (approved 23-12-26): S3-G5 | The early part of Step Q (E-1) comes before this step and puts the tests of the four pages back into the normal run. |
| Step Q (approved 23-12-26): rail | `/workbench` stands after System, as decided (S34-Q4), until Step Q phase Q-2 moves it to the group Research (Q-D2). |
| Step Q (approved 23-12-26): page | The page question of `/workbench`: "How do these series line up in time?" Its main surface is the chart stack. Its PLAN also writes the budget file of the page (Step Q section (b); rule in handover section 7). No change of scope. |
