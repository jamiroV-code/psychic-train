# Task ID
IntegrateChartSurfaces — RFC2–5 caller migration, 28-11-26.

# Outcome
Review: owned source integration complete; runtime/type/browser acceptance remains unverified pending the parent's isolated gates.

# Summary
Mini/RSI/BTC explicitly select compact price/rsi axes; spaghetti selects comparison/percent. Narrative unchanged. All surfaces consume the shared exact manual-marker hook. Equity intraday annotations use only explicit source asset/calendar metadata and exact successful cash-session coverage; calendar/kind/day IDs deduplicate shared calendars without merging manual/BTC identities.

BTC, spaghetti and drilldown freeze daily180 from actual response server_time, retain real historical data extents, and enclose initial/history navigation. Spaghetti extent is computed before hidden-line filtering. Mounted island keys no longer depend on timeframe/height. Mini forwards common absolute board domains without clamping. Mini/RSI data series memoization is independent of annotation updates. Unavailable drilldown RSI/price and BTC retain the time-layer component rather than suppressing the island.

Spaghetti passes stable coin:/reference: keys and explicit reference labels to core accessible comparison geometry/rail. Removed nearest-sample highlight and percent formatter usage/export. Legend controls remain visibility-only. Existing formulas, overlays, BTC signals and backend RSI eligibility remain untouched.

Drilldown uses monotonic request IDs, cancellation, synchronous invalidation on changed selection, request-context gating of plots, actual response interval for axes/status, actual supported intervals and actual rsi_reason. A failed same-interval refresh retains its plot; changing interval never shows the previous plot. ChartStatus replaces ChartFreshness.

# Files changed
- web/components/chart/MiniChart.tsx
- web/components/screener/RsiChart.tsx
- web/components/screener/BtcLegChart.tsx
- web/components/screener/SpaghettiChart.tsx
- web/components/screener/DrillDownView.tsx
- web/lib/spaghetti-lines.ts
- web/lib/chart-session-markers.ts (new)
- This report.

# Commits
None. Direct parent-source integration authorized; no Git/index/branch/publication activity.

# Tests run
None; no checks, builds, formatter, app startup or network calls.

# Tests NOT run
Parent isolated W/T/B1/B2 gates, including source applicability/session UTC projection, hidden-all full extents, empty-y annotations, same-interval/ABA races, marker/resize navigation persistence and comparison geometry/accessibility.

# Deviations
Tests are not owned and were intentionally unchanged. No branch/PR operations under the overriding execution envelope. No board/cards/status/variant/API/island/data/marker-store edits.

# Blockers
No source-integration blocker. Runtime acceptance is not claimed.

# Follow-up
Exact APIs:
- MiniChart retains price,sma,height?,timeframe?,range?,onRangeChange?; adds chart?:ChartSeries,cashSessions?:Record<string,CashSessionCoverage>,initialRange?,sharedDataExtent?,navigationExtent? (each ChartRange|null). Board owner confirmed chart forwarding; no duplicate source prop.
- RsiChart retains points,timeframe,height?; adds initialRange?,sharedDataExtent?,navigationExtent?,sessionMarkers?:SimpleLineMarker[]. Shared manual markers are added internally.
- BtcLegChart/SpaghettiChart/DrillDownView public props unchanged.
- ChartStatus consumes {chart:ChartSeries,timeframe?:Timeframe}.
- cashSessionMarkers(timeframe,sources,coverage) returns SimpleLineMarker[]; chartDataExtent(series) returns ChartRange|null, including singleton actual bounds.
- SpaghettiPlotLine gains label; keys are coin:SYMBOL/reference:SYMBOL. formatPercentChange export is removed. Proof owner must migrate formatter imports/nearest-sample expectations and old key assertions to core compact formatter/accessible line identity behavior, and ChartFreshness/date-only assertions to ChartStatus/source facts.
- AddTimeMarkerButton is exposed in BTC/comparison/drilldown; no duplicate TimeMarkersControl/dialog is mounted. Compact card entry remains the board/card owner's responsibility.

# Context cost
Scoped contract/plan/SPEC, owned callers/builders and concrete source/core/marker/status contracts read. No broad repository audit or verification performed.
