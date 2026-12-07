---
name: spec:onchain-quant-workbench
description: "Product-discovery SPEC for the /onchain Quant Workbench & Chart Redesign — full-stack visual, analytical, and test-wiring overhaul for clear pattern recognition."
date: 07-12-26
metadata:
  node_type: spec
  feature: onchain-activity
---

# On-Chain Activity — Quant Workbench & Chart Redesign SPEC

## Summary

The `/onchain` dashboard already computes honest chain-growth data, but its current presentation is visually cluttered and makes pattern recognition difficult: hyper-growth late-start chains squash mature chains on the shared comparison chart, logarithmic axis ticks collide, noisy daily counts and single-day spikes obscure underlying trends on per-chain charts, mismatched controls and repeated source banners waste space, and the automated browser test suite is not wired into the standard offline test runner. This redesign upgrades `/onchain` into a clean, quant-grade workbench—with server-computed spike-aware bounds and a third normalized statistical comparison mode, interactive chain isolation and Core vs. Late-start filtering, crisp trend-first defaults (`EMA7` + `EMA28`) with optional raw and log/linear toggles, linked crosshairs across every chart on the page, de-cluttered shared provenance, and full offline E2E test coverage—so the eye catches real bottom-then-ramp patterns immediately with zero visual chaos.

## User Stories / Jobs To Be Done

**US-1 — Spot trends without hyper-growth outliers crushing the comparison chart**
When comparing chains on the normalized overview chart, I want to toggle individual chains on or off, isolate a single chain with one click, and filter between Core and Late-start chains, so that a newly launched hyper-growth chain does not flatten mature chains into an unreadable band at the bottom.

**US-2 — Read logarithmic scales and overlapping lines effortlessly**
When viewing the comparison chart across wide growth ranges, I want clean sparse logarithmic ticks, dimmed non-hovered lines on hover, and right-rail end-of-line labels, so that I can trace each chain's trajectory immediately without squinting at colliding axis numbers or tangled curves.

**US-3 — Compare chains on a bounded statistical scale**
When raw indexed growth still diverges sharply between chains of different maturity, I want an additional server-computed normalized comparison mode across each chain's available history, so that I can compare relative activity strength without extreme multi-thousand-percent outliers dominating the view.

**US-4 — See clean trends inside per-chain cards without hiding daily spikes**
When scanning individual chain panels, I want panels to default to smooth short- and medium-term trend lines (`EMA7` and `EMA28`), suppress single-day spike distortion via server-computed spike bounds while visibly marking spikes and showing the true peak value, and allow switching between Linear and Log scales or toggling the raw daily line, so that daily noise never hides a floor or ramp while real extremes remain transparent.

**US-5 — Align dates across the entire workbench without fighting page scroll**
When inspecting a specific turning point, I want a linked vertical crosshair cursor connecting the comparison chart and every per-chain card below, while keeping zoom ranges independent between the comparison view and the per-chain grid and requiring a modifier key (`Ctrl`/`Cmd`) for wheel zoom, so that I can line up exact dates effortlessly without accidental zooming while scrolling the page.

**US-6 — Read a calm, structured quant layout free of repetitive boilerplate**
When opening `/onchain`, I want a compact header, unified control heights, a hero comparison card with a structured readout grid and comparison table, taller framed 2-column chain cards with aligned plot tops, and a single shared provenance bar/drawer with per-card badges reserved only for chain-specific exceptions, so that my eyes go straight to the data and exceptions rather than repeated boilerplate.

**US-7 — Know every redesign behavior stays verified automatically**
As the owner maintaining this personal tracker, I want `/onchain` wired into the standard seeded offline browser test runner alongside contrast and freshness checks, so that visual regressions, broken interactions, or missing data-honesty states are caught automatically.

## What The User Wants (Behavioral Outcomes)

### Overall Page Layout & Workbench Hierarchy
- **Compact workbench header & unified toolbar:** A streamlined top header pairs with a single unified filter/control toolbar where metric, range, comparison mode, scale, and layer controls share consistent, balanced heights and spacing.
- **Hero comparison card:** A full-width hero card holds the normalized comparison chart, its chain filter/solo bar, a structured comparison readout grid (showing aligned values at the active or latest date), and a styled comparison summary table underneath.
- **Collapsible method & provenance drawer:** Detailed methodology explanations (EMA rules, floor/ramp criteria, 194-day history gate, and common source/counting definitions) sit cleanly in a collapsible drawer rather than crowding the main canvas.
- **2-column aligned chain grid:** Below the hero comparison card, live chains render in a balanced 2-column grid of framed cards with taller plots (~220px plot height). Card headers and exception notices are structured so the top edge of every chart plot aligns horizontally across each row.

### Comparison Chart Outlier & Detail Strategy
- **Interactive series toggles & solo isolation:** Legend/series pills let the user show or hide individual chains and isolate ("solo") a single chain with a single interaction, immediately recalculating the comparison chart's visible vertical domain to fit only active lines.
- **Core vs. Late-start separation filter:** A quick filter switches the comparison chart between All chains, Core chains (full-history / mature cohort), and Late-start / limited-history chains, preventing late-start hyper-growth curves from compressing mature chains.
- **Clean sparse logarithmic ticks:** In logarithmic mode, the vertical axis renders clean sparse power-of-10 / 1-2-5 ticks with clear spacing and restrained gridlines so labels never collide.
- **Hover spotlight & right-rail end labels:** Hovering a chain curve or legend control highlights that chain at full strength while dimming non-hovered lines; visible curves carry end-of-line labels neatly placed in a right-hand margin rail without colliding.
- **Third normalized comparison mode:** Alongside Index-100 and % Above 180-Day Low, the user can select a third server-computed normalized comparison mode that standardizes each chain across its available history onto a comparable statistical scale.

### Per-Chain Raw Chart Detail & Spike Handling
- **Trend-first view layers:** Per-chain panels default to displaying crisp 7-day and 28-day EMA lines (`EMA7` + `EMA28`). The daily raw series is muted/toggleable from the panel or toolbar so single-day chop does not mask the trend, while remaining one click away.
- **Spike-aware scaling with honest disclosure:** The backend computes spike-aware vertical bounds per chain/metric so an extreme isolated spike does not crush the rest of the chart's history into a flat line. Any day exceeding the capped plot ceiling is explicitly marked on the chart, and the panel readout always discloses the true unclipped peak value and date. Existing floor/ramp detection calculations and dates remain completely untouched.
- **Log / Linear scale toggle:** Per-chain raw panels support switching between Linear and Logarithmic vertical scaling (safely handling non-positive values when Log is active).

### Linked Crosshair & Zoom Behavior
- **Page-wide linked crosshair:** Moving the pointer over the hero comparison chart or any per-chain card moves a vertical crosshair cursor and updates date readouts across both the comparison chart and every per-chain card simultaneously.
- **Independent zoom scopes:** Panning or zooming on the comparison chart affects only the comparison viewport; panning or zooming on any per-chain card updates all per-chain cards together without altering the comparison chart's range.
- **Scroll-safe wheel zoom:** Mouse-wheel zooming on any chart engages only while holding `Ctrl` or `Cmd`; ordinary mouse-wheel scrolling moves the page normally.

### Provenance & Metadata De-cluttering
- **Shared provenance bar:** Common provider attribution and counting method (when shared across chains) appear once in the shared provenance header/drawer rather than repeating identically inside every card.
- **Exception-only card badges:** Individual chain cards display badges only for chain-specific exceptions or status—such as cross-check divergence notes, stale-data warnings, late-start / limited-history flags, non-redistributable source notices, and floor/ramp state labels—while keeping unavailable chains as explicit non-zero cards.

### Automated End-to-End Verification
- **Automatic offline E2E execution:** The `/onchain` browser test suite uses the shared offline fixture manifest and runs automatically as part of the standard seeded E2E test suite, with assertions updated to reflect the de-cluttered shared provenance and new workbench behaviors.

## Flow / State Diagram

```
[User opens /onchain]
        |
        v
[Loads compact header, unified toolbar, shared provenance bar, hero comparison card, 2-col chain grid]
        |
        +---> [Comparison Controls]
        |       |-- Switch mode: Index-100 / % Above 180d Low / Statistical Standardized
        |       |-- Filter cohort: All / Core / Late-start
        |       |-- Toggle or Solo chain -> Y-axis rescales to visible chains only
        |       '-- Hover line/legend -> Spotlight active line + dim others + right-rail labels
        |
        +---> [Per-Chain Panel Controls]
        |       |-- Default layers: EMA7 + EMA28 (Raw daily toggleable / muted)
        |       |-- Scale toggle: Linear <-> Log
        |       '-- Spike handling: Server-computed cap keeps trend readable
        |             |
        |             +--> {Value > spike cap?} --yes--> [Draw spike marker + show true peak readout]
        |                                        --no---> [Standard Y-bounds]
        |
        +---> [Crosshair & Viewport Sync]
        |       |-- Hover any chart --> Linked vertical crosshair + date readout across Comparison + ALL cards
        |       |-- Ctrl/Cmd+wheel on Comparison --> Zooms Comparison viewport only
        |       |-- Ctrl/Cmd+wheel on Chain card --> Zooms all Chain cards together (Comparison unchanged)
        |       '-- Plain wheel --> Scrolls page normally
        |
        +---> [Degraded / Special States]
                |-- Pre-launch history --> Muted shaded region ("not used in analytics")
                |-- Interior data gap  --> Explicit line break (never bridged or zero-filled)
                |-- Stale chain        --> Chain-specific stale badge + page banner
                '-- Unavailable chain  --> Explicit unavailable card (never zero-filled)
```

## Acceptance Criteria (Testable Outcomes)

- **AC-1 — Unified Quant Workbench layout and aligned 2-column card grid:**
  The `/onchain` page renders a compact header, a unified control toolbar with matching control heights, a full-width hero comparison card with a structured readout grid and styled comparison table, a collapsible method/source drawer, and a two-column grid of framed per-chain cards (~220px plot height) whose chart plot tops align horizontally across each row.
  proven by: onchain-workbench-layout-alignment-and-contrast
  strategy: Hybrid (DOM geometry alignment, control height parity, and WCAG 4.5:1 text contrast Fully-Automated; visual scannability Agent-Probe)

- **AC-2 — Comparison series toggles, solo isolation, and Core vs. Late-start cohort filter:**
  On the comparison card, users can toggle individual chains on or off, solo a single chain, and switch between All, Core, and Late-start cohorts; the chart immediately hides excluded lines and rescales its vertical axis to fit the active selection so late-start outliers do not compress mature chains.
  proven by: onchain-comparison-series-filter-and-solo
  strategy: Fully-Automated

- **AC-3 — Clean sparse logarithmic ticks and restrained gridlines:**
  When logarithmic scaling is active on the comparison chart, vertical axis ticks use clean sparse power-of-10 / 1-2-5 intervals with non-overlapping labels and clean gridlines across multi-order-of-magnitude ranges.
  proven by: onchain-comparison-clean-log-ticks
  strategy: Hybrid (sparse tick spacing and non-overlapping bounding boxes Fully-Automated; visual clarity Agent-Probe)

- **AC-4 — Hover spotlight and right-rail end-of-line labels:**
  Hovering a chain line or legend item emphasizes that chain while dimming non-hovered lines, and visible chains show non-colliding end-of-line labels aligned in a right-hand margin rail on the comparison chart.
  proven by: onchain-comparison-spotlight-and-end-labels
  strategy: Fully-Automated

- **AC-5 — Additive third server-computed normalized comparison mode:**
  Users can switch the comparison view to a third server-computed normalized statistical mode across each chain's available history alongside Index-100 and % Above 180-Day Low, and the comparison payload continues to omit all raw unnormalized count fields.
  proven by: onchain-comparison-third-mode-and-no-raw-contract
  strategy: Fully-Automated

- **AC-6 — Per-chain trend-first layer defaults (`EMA7` + `EMA28`) and Raw toggle:**
  Each live per-chain panel defaults to displaying `EMA7` and `EMA28` trend lines with daily raw noise muted or hidden, and lets the user toggle the raw daily line on or off without recomputing values in the browser.
  proven by: onchain-panel-layer-toggles-ema-default
  strategy: Fully-Automated

- **AC-7 — Server-computed spike-aware scaling with explicit spike markers and true peak readouts:**
  When a chain contains extreme single-day spikes, the backend supplies spike-aware vertical bounds so the underlying trend remains readable, the chart draws explicit markers where spikes exceed the capped ceiling, and the panel displays the true unclipped peak value and date.
  proven by: onchain-spike-bounds-and-true-peak-disclosure
  strategy: Fully-Automated

- **AC-8 — Existing floor/ramp math, 194-day gate, and pinned dates unchanged:**
  All existing floor/ramp detection calculations, the 194-day post-launch history gate, pre-launch exclusion, and historically pinned floor/ramp dates remain identical before and after the redesign.
  proven by: onchain-floor-ramp-regression-preservation
  strategy: Fully-Automated

- **AC-9 — Per-chain Log / Linear vertical scale toggle:**
  Users can switch per-chain raw panels between Linear and Logarithmic vertical scales, with non-positive values handled safely when Logarithmic scale is enabled.
  proven by: onchain-panel-log-linear-scale-toggle
  strategy: Fully-Automated

- **AC-10 — Linked vertical crosshair across comparison chart and all per-chain panels:**
  Hovering over the comparison chart or any per-chain panel displays a synchronized vertical crosshair cursor and updates date readouts across both the comparison chart and all live per-chain panels for that matching date.
  proven by: onchain-linked-crosshair-across-comparison-and-panels
  strategy: Fully-Automated

- **AC-11 — Independent zoom scopes and modifier-gated wheel zoom:**
  Zooming or panning the comparison chart affects only the comparison viewport; zooming or panning any per-chain panel moves all per-chain panels together without changing the comparison viewport; wheel zoom activates only when `Ctrl` or `Cmd` is held so plain wheel input scrolls the page.
  proven by: onchain-independent-zoom-and-modifier-wheel
  strategy: Fully-Automated

- **AC-12 — Shared provenance bar with exception-only per-card badges:**
  The common data source and counting method are displayed once in the shared provenance header/drawer rather than duplicated across every chain card, while per-chain cards preserve chain-specific exception badges (L2BEAT cross-check, stale warning, limited-history/late-start flag, non-redistributable indicator, and floor/ramp state).
  proven by: onchain-shared-provenance-and-exception-badges
  strategy: Fully-Automated

- **AC-13 — Honest states, existing routes, freshness, chart health, and no-verdict guards intact:**
  Pre-launch shading, interior data gaps, stale warnings, and unavailable chain cards remain explicit without zero-filling; existing on-chain endpoint paths remain unchanged; page freshness strip, per-chart health controls, WCAG 4.5:1 contrast, and automated no-verdict language checks (avoiding prohibited scoring/ranking terms in visible text) continue to pass.
  proven by: onchain-freshness-health-and-no-verdict-guards
  strategy: Fully-Automated

- **AC-14 — `/onchain` E2E integrated into the standard offline seeded runner:**
  The `/onchain` browser E2E spec runs against the shared offline fixture manifest and executes automatically as part of the standard seeded E2E test suite.
  proven by: onchain-e2e-standard-runner-integration
  strategy: Fully-Automated

- **AC-15 — Live-cache visual inspection confirms pattern clarity:**
  Against real cached chain data on the home PC, the redesigned comparison chart and per-chain cards clearly separate Core vs. Late-start activity, keep trends legible in the presence of daily spikes without hiding true peaks, and eliminate visual crowding.
  proven by: onchain-live-cache-workbench-visual-walkthrough
  strategy: Agent-Probe

## Out Of Scope

- Adding new blockchain data providers, paid data feeds, or modifying existing provider collection schedules or chain-list configuration semantics.
- Changing the underlying floor/ramp detection algorithm, thresholds (180-day low, 25% recovery, 14-day sustain, 194-day gate), or pre-launch exclusion rules.
- Removing or altering existing on-chain endpoint routes or returning raw unnormalized counts inside the cross-chain comparison structure.
- Adding automated buy/sell signals, bullish/bearish labels, conviction scores, or chain rankings-as-advice.
- Redesigning unrelated pages (`/screener`, `/bitcoin-context`, `/regime`, `/narrative`, `/pairs`, `/equities`, `/perp`, `/pair-trading`, `/system`).
- Choosing the exact statistical formula for the third normalized comparison mode (e.g., rolling z-score vs. percentile rank) or the exact spike-bound estimator (e.g., percentile cap vs. median-absolute-deviation cap) — those design choices belong to INNOVATE.

## Constraints

- **Data, not verdicts:** Every chart, label, and summary readout shows pure data without directional calls, rankings-as-advice, or verdict wording, and visible page copy must not trigger automated forbidden-word guards (including avoiding "score" or "rank" substrings in rendered UI text).
- **One source of numerical truth:** All normalization, EMAs, spike bounds, peak metadata, and comparison series are computed in Python on the backend; the frontend only formats, toggles visibility, and renders.
- **Numbers are never silently wrong:** Missing, stale, pre-launch, gapped, or clipped-spike data must always be surfaced explicitly—never zero-filled, bridged, or silently truncated.
- **Existing analytical & API contracts preserved:** Existing route paths, existing comparison fields, zero raw values in the comparison payload, pre-launch isolation, the 194-day history gate, and historically pinned floor/ramp dates remain intact.
- **Accessibility & palette invariants:** All visible text on both light analytical plots and dark/paper page shells must maintain WCAG 4.5:1 contrast (3:1 for large text), and unified toolbar controls must meet interactive sizing targets without clipping.
- **Platform freshness & health contracts:** The page must continue rendering the shared freshness strip and per-chart health status controls, with all backend and frontend coverage guards green.
- **Offline-first & no-live-provider testing:** All automated tests run offline against isolated temporary caches or seeded fixtures with zero live network calls.

## Open Questions

None

## Background / Research Findings

### User Problem & Locked Decisions (2026-12-07)
- **Visual audit (`C:\Users\jamir\Pictures\project\on chain.png`):** On the current `/onchain` page, late-start hyper-growth chains (e.g., Robinhood Chain reaching `3607.9` from `2026-07-01`) compress mature chains (`28.1`–`121.9`) on the comparison chart; log ticks collide around `100.0`–`1000.0` with excessive gridlines; raw daily spikes crush per-chain panels; chunky mismatched controls and duplicated per-card `"Source: growthepie / Method: ..."` boilerplate clutter the page.
- **Locked decisions confirmed by user:**
  1. **Full-stack scope (`web/` + `api/analytics/onchain/`):** Overhaul UI/charts AND add Python-computed spike bounds and a third normalized comparison view.
  2. **Comparison chart outlier & detail strategy:** Interactive series toggles (show/hide/solo) + Core vs. Late-start separation filter; clean sparse power-of-10 / 1-2-5 log ticks; hover spotlight (dimming non-hovered lines, thickening active line) + right-rail end-of-line labels; additive 3rd normalized comparison mode in Python (Rolling Z-Score or Percentile Rank over available history) alongside Index-100 and % Above 180-Day Low. *(Note: UI naming for the 3rd mode must account for `web/e2e/freshness-all-pages.spec.ts` `FORBIDDEN_WORDS`, which bans `"score"` and `"rank"` substrings in visible page text outside `[data-source-text]`.)*
  3. **Per-chain raw chart detail & spike handling:** Default view layers to crisp `EMA7 + EMA28` (`ema7` is already computed in Python on every post-launch `OnchainGrowthPoint`), with Raw daily toggleable/muted; Python-computed spike-aware y-scaling (e.g., P98 / MAD cap) with explicit spike markers & true peak readouts while leaving `detect_floor_ramp` math/dates untouched; Log / Linear scale toggle on per-chain panels.
  4. **Quant Workbench layout:** Inspired by `/bitcoin-context` craftsmanship — compact header + unified toolbar, full-width Hero Comparison card, 2-column taller (~220px plot) framed cards with aligned plot tops across rows, collapsible method/source drawer, structured comparison readout grid, and styled comparison table.
  5. **Crosshair & zoom sync:** Linked vertical crosshair cursor across the top Comparison chart AND all per-chain cards below, while keeping zoom ranges independent (Comparison owns comparison range; per-chain panels pan/zoom together; `Ctrl`/`Cmd`+wheel zoom so plain wheel scrolls the page).
  6. **Provenance & metadata de-cluttering:** Shared provenance bar / drawer displays common Source (`growthepie`) & counting method once; per-card badges kept only for chain-specific exceptions (`L2BEAT` cross-check, stale warning, late-start/limited-history flag, non-redistributable badge, floor/ramp state). Update `web/e2e/onchain.spec.ts` assertions accordingly.
  7. **E2E test wiring:** Wire `web/e2e/onchain.spec.ts` to `offline-fixture` / `E2E_FIXTURE_MANIFEST` (in `web/e2e/fixture-config.ts`) and include `"onchain.spec.ts"` in `web/playwright.config.ts` `testMatch`.

### Codebase & Invariant Grounding
- **Backend (`api/`):**
  - `api/analytics/onchain/{growth,comparison,response}.py`, `api/models/onchain_activity.py`, `api/routers/onchain_activity.py`, `api/data/chains.json`.
  - `ema7` is already emitted on post-launch `OnchainGrowthPoint` records (`ema7: number | null` in `web/lib/types/onchain.ts`).
  - `MIN_HISTORY_DAYS = 194` gate and D2 pre-launch isolation (`pre_launch=True`, `ema7=None`, `ema28=None`) are pinned by `api/tests/analytics/onchain/test_growth.py` (`TestConstants`, `TestGate`, `TestRealDataRegression`).
  - AC-13 (`test_ac13_no_raw_value_field` in `api/tests/analytics/onchain/test_comparison.py`) forbids `value`/`values`/`raw`/`raw_values`/`points` on `ComparisonSeries`, mirrored on the frontend by `NormalisedOnly` in `web/components/onchain/ComparisonOverlay.tsx`.
  - `test_existing_routes_unchanged` in `api/tests/routers/test_onchain_activity_router.py` pins `{"/api/onchain/growth", "/api/onchain/chains"}`.
  - `api/tests/tooling_guards/test_freshness_coverage_guards.py` and `test_uniform_chart_health.py` enforce `DatasetSpec` mapping and `ChartHealth` / `chart_health` coverage on the `onchain` domain.
- **Frontend (`web/`):**
  - `web/app/onchain/page.tsx`, `web/components/onchain/{OnchainDashboard,ComparisonOverlay,ComparisonReadout,ChainPanel,MetricSelector,RangePicker,SourceAttributionFooter,SourceMethodBadge,CrossCheckNote,FloorRampStateLabel,LimitedHistoryFlag,UnavailableChainCard}.tsx`.
  - `web/islands/{onchain-overlay,onchain-panel}.svelte` and `web/islands/panel-sync.svelte.js` (currently `ComparisonOverlay` creates its own `PanelSyncStore` separate from `OnchainDashboard`'s `sync` store, and `onwheel` calls `event.preventDefault()` unconditionally without checking `ctrlKey || metaKey`).
  - `web/lib/{onchain-view-model,onchain-overlay-lines,types/onchain,chart-end-labels,chart-viewport}.ts`.
  - `web/app/globals.css` governs the Paper/Dusk light-plot analytical surface, `.app-main` 44px button/control rules, `.app-main section > div > strong` sizing, `FreshnessStrip`, and `ChartStatus` detail positioning.
  - `web/lib/__tests__/freshness-coverage-guard.test.ts` enforces `<FreshnessStrip` and `<ChartStatus` coverage.
- **Test Surfaces Grounded in `process/context/tests/all-tests.md`:**
  - **Backend pytest:** `api/tests/analytics/onchain/test_growth.py`, `api/tests/analytics/onchain/test_comparison.py`, `api/tests/routers/test_onchain_activity_router.py`, `api/tests/routers/test_uniform_chart_health.py`, `api/tests/tooling_guards/test_freshness_coverage_guards.py`, `api/tests/scripts/test_seed_onchain_fixture.py` (invoked with `UV_FROZEN=1; uv run --project api python -m pytest ...`, using `isolated_cache`).
  - **Frontend unit/type/build:** `pnpm --filter web test` (Vitest, including `web/components/onchain/__tests__/OnchainDashboard.test.tsx`, `ComparisonOverlay.test.tsx`, `web/lib/__tests__/onchain-view-model.test.ts`, `freshness-coverage-guard.test.ts`), `pnpm --filter web exec tsc --noEmit --incremental false`, `pnpm --filter web build:islands`.
  - **Playwright E2E:** `web/e2e/onchain.spec.ts` (currently reads `.fixture-manifest.json` and is absent from `web/playwright.config.ts` `testMatch`), `web/e2e/contrast.spec.ts` (WCAG 4.5:1 text contrast on all routes including `/onchain`), and `web/e2e/freshness-all-pages.spec.ts` (`FreshnessStrip`, `ChartStatus`, and `FORBIDDEN_WORDS`).
