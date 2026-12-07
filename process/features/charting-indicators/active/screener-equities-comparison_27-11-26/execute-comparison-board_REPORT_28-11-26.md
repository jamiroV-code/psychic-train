# Task ID

BuildComparisonBoard — RFC-2 / P09 / P11 integration slice.

# Outcome

Review: owned board/card/status integration implemented directly in the parent checkout. No verification or feature-wide acceptance claimed; integration gates and other-owner migrations remain under Main.

# Summary

- Crypto entry is 4H. Initial unresolved equities fetch omits timeframe; the authoritative response resolves selection, then subsequent requests are explicit. Established board/source capabilities govern controls; unknown capabilities are not presented as unsupported. Unsupported cards offer only established daily/weekly whole-board actions.
- One monotonically increasing request identity invalidates superseded effect/live/manual/add/delete/retry board responses, including same-interval overlap. Selecting another interval clears prior plots immediately; failed same-interval refresh retains valid existing plots.
- Regroup starts off. Add/group editing, group mutation controls and CoinActions are conditionally mounted only in Regroup; layout persistence and notices stay mounted. Drill-down and marker actions remain outside editing. Empty onboarding points to Regroup.
- ChartFreshness is renamed cleanly to ChartStatus, without alias/re-export. A compact authoritative health indicator beside the symbol exposes native keyboard/touch details plus hover/focus detail. Provenance, meaning, source clock, server-relative bar/fetch ages, forming state and reasons remain discoverable. Gap notices and RSI/gain readings are retained.
- Board owns the common absolute mini-chart range. Daily initial range uses initialDailyRange from the first authoritative entry clock, frozen across refresh. Explicit custom/full range survives later clocks; navigation encloses initial and actual shared data extent. No retained price history is sliced.
- Cards forward source context and session/range metadata to the wrapper, and add one AddTimeMarkerButton per card without mounting another provider/dialog. Source-aware gain titles no longer use a page-wide dateOnlyBars assumption.
- Scoped CSS reduces card padding, distinguishes selection, supports compact accessible health and responsive card/chip layouts. Completed marker CSS is untouched. Equity cadence help describes keyless primary 15-minute cadence versus source-due cash/reference refresh.

# Files changed

- web/components/screener/ScreenerBoard.tsx
- web/components/screener/CoinGroup.tsx
- web/components/screener/CoinPanel.tsx
- web/components/chart/ChartFreshness.tsx -> ChartStatus.tsx
- web/lib/chart-freshness.ts
- web/lib/equities-freshness.ts
- web/lib/screener-variant.ts
- web/lib/api/screener.ts
- web/lib/equities-strip.ts
- web/app/globals.css (board/card/status/chip/selection rules only)
- This report.

CoinActions.tsx intentionally unchanged: its existing controls/confirmation/focus behavior is preserved; CoinCell conditionally mounts the entire component.

# Commits

None. No Git commands, branch/index mutation, push or PR performed, per this integration assignment.

# Tests run

None. No builds, lint, formatting, provider calls, network/publication or source checks executed.

# Tests NOT run

Main owns the once-after-integration gates from the selected PLAN:

- W (cwd web): scoped Vitest board/live/layout/linked-range/card/action/drilldown/spaghetti/BTC/ChartStatus and chart helper/API tests, exactly as listed in PLAN line 166.
- T (cwd web): `pnpm exec tsc --noEmit --incremental false`.
- B1 (cwd web): `COMPARISON_E2E=1 D18_E2E=0 E2E_API_PORT=8003 E2E_WEB_PORT=3102 pnpm exec playwright test e2e/{chart-comparison,screener,equities,layout,live-refresh,equities-live,brussels-time}.spec.ts --project=chromium`.
- B2 (cwd web): `D18_E2E=1 COMPARISON_E2E=0 E2E_API_PORT=8004 E2E_WEB_PORT=3103 pnpm exec playwright test e2e/daily-data-gap.spec.ts --project=chromium`.
- Actual Paper/Dusk 375/768/1568 layout, health hover/focus/touch, interval race, short-history/common-domain/full-history and Regroup persistence inspection remains unrun.

# Deviations

No tests edited, including red-first tests: the latest assignment explicitly excludes tests and assigns proofs to another owner. Direct parent integration and no Git/publication override the older isolated-branch/PR envelope. No subagents invoked.

# Blockers

No owned implementation blocker. Feature-wide acceptance requires the assigned wrapper/proof owners and actual integration gates; this report is not evidence of passing runtime behavior.

# Follow-up

Exact wrapper contract:

- CoinPanel accepts existing panel/onOpenDrillDown/timeframe/range/onRangeChange/actions plus optional `initialRange?: ChartRange|null`, `sharedDataExtent?: ChartRange|null`, `navigationExtent?: ChartRange|null`, `cashSessions?: Record<string,CashSessionCoverage>`, `onSelectTimeframe?: (timeframe:Timeframe)=>void`.
- CoinGroup forwards those same optional props unchanged through CoinCell and additionally receives required `regroup:boolean`. Existing range/onRangeChange remain board-owned.
- MiniChart receives existing price/sma/timeframe/range/onRangeChange plus the optional range/cash props and `chart={panel.chart}`. Source information is inside ChartSeries, never duplicated as a source prop. IntegrateChartSurfaces confirmed this contract.
- `ChartStatus({chart:ChartSeries,timeframe?:Timeframe})`; `chartStatusDetails(chart,timeframe?,nowMs?)` and retained `formatAge(seconds)` exported from chart-freshness. Removed obsolete ChartFreshnessFields/freshnessCaption/sourceLabel and dateOnlyCaption; retained barDate/dateOnlyChipTitle.
- `ScreenerClient.fetchBoard(timeframe?:Timeframe)` omits query when absent. fetchScreenerBoard defaults to 4H; fetchEquitiesBoard is the direct optional client function (no wrapper default).

Other-owner migrations (do not add aliases):

- Runtime: web/components/screener/DrillDownView.tsx old ChartFreshness import/render -> ChartStatus. Main assigned IntegrateChartSurfaces.
- Proof: web/components/chart/__tests__/ChartFreshness.test.tsx -> meaningful ChartStatus behavior tests; web/lib/__tests__/chart-freshness.test.ts imports removed freshnessCaption; web/lib/__tests__/equities-freshness.test.ts imports removed dateOnlyCaption; web/lib/__tests__/screener-variant.test.ts refers to removed dateOnlyBars. Board/live/variant/drilldown tests asserting old captions, defaults or always-mounted edit controls need semantic migration by the proof owner.
- Equities composition source disclaimer is outside ownership; Main must ensure its old LSE-only description is migrated by its assigned owner.

# Context cost

Scoped PLAN/SPEC/contract, owned sources, shared screener/range types/helpers and targeted import/consumer searches only. No whole-repository audit, checks or runtime inspection.
