# Task ID
ResumeLayerChartCore — approved RFC-4/5 source integration.

# Outcome
review — assigned production source changes are written directly in the parent checkout. Integration gates and browser acceptance have not run.

# Summary
Preserved the original standard/default Narrative LayerChart branch, including scalar formatting and its existing navigation. Explicit compact/comparison profiles use the new comparison-lines component. Both retain LayerChart Chart/Svg; compact retains LayerChart Canvas/Spline/Points with linear original-sample segments. Comparison uses SVG within LayerChart Svg. Bound Chart context xScale/yScale/width/height project price geometry, axes, time annotations, signals, endpoints, connectors and finite hits. No raw Canvas renderer, new framework or dependency was introduced.

The new profiles separate initial/custom/full state, common history and enclosing navigation bounds. Linked concrete ranges are absolute and are not clamped per series; undefined is independent and null selects full history. Visibility is absent from the reset identity. Empty visible y-data leaves the time layer/x axis, without drawing synthetic prices or y labels. Clipping includes crossing segments and singletons and respects explicit breaks/invalid-reading breaks. Measured tick/time gutters and measured wrapped rail rows respond to resize/font readiness; comparison height is uncapped and its rail reserves positive plot width. Identity changes presentation attributes only, with independent pointer/focus/touch ownership, cancellation/Escape/outside-touch exits and excluded rail/control gestures.

Interfaces on SimpleLinesProps and the live entry whitelist:
- profile?: "standard" | "compact" | "comparison"; omitted stays standard.
- axisKind?: "price" | "percent" | "rsi".
- initialRange?, sharedDataExtent?, navigationExtent?: ChartRange | null.
- linkedRange?: ChartRange | null; ChartRange remains {from:number,to:number}, epoch milliseconds.
- SimpleLineSeries adds label?:string and point breakBefore?/gap_before?.
- SimpleLineMarker requires id, kind (manual/session-open/session-close/existing-BTC-boundary), timestamp, label:string|null.
- BTC markers carry btc-boundary:<date> IDs and existing-BTC-boundary kind. Manual/session IDs remain supplied by their owner; collocated timestamps are keyed by ID, not time.

Pure exports:
- chart-initial-range.ts: initialDailyRange(asOfIso:string):ChartRange; enclosingChartRange(...ranges):ChartRange|null. Daily range spans midnight(date-179) through next midnight in Europe/Brussels using civil-date arithmetic.
- chart-geometry.ts: GeometryPoint, ClippedGeometry, normalizeChartPoints, clipChartGeometry, paddedYDomain, geometryPath.
- chart-number-format.ts: ChartAxisKind, formatChartTicks, chartTickFormatter. Precision is selected across the whole tick set; signs/units/nonzero tiny values and distinct threshold ticks are retained.
- chart-end-labels.ts: EndLabelInput, EndLabelLayout, wrapChartLabel, layoutEndLabels. Packing is endpoint-y/key ordered, measured, forward/backward separated and uncapped.

Semantic hooks: root data-chart-profile/data-visible-from/data-visible-to/data-highlight/data-zoomed; comparison price paths/hits/connectors use data-price-path/data-price-hit/data-connector and data-series-key; named Highlight <label> buttons expose aria-pressed/data-chart-control/data-series-key. Markers expose data-marker-id/data-marker-kind/data-timestamp. Existing chart-reset and btc-signal-point hooks remain.

# Files changed
- web/islands/simple-lines.svelte
- web/islands/comparison-lines.svelte (new)
- web/islands/entry.js
- web/lib/island-loader.ts
- web/lib/chart-viewport.ts (finite timestamp filtering)
- web/lib/btc-leg-lines.ts
- web/lib/chart-geometry.ts (new)
- web/lib/chart-number-format.ts (new)
- web/lib/chart-initial-range.ts (new)
- web/lib/chart-end-labels.ts (new)
- This task-local report.

use-simple-lines.ts and live-props.svelte.js were read and intentionally unchanged: existing live getters/update preserve the island and forward the expanded entry whitelist. No React/global CSS/API/tests/process-context/registry files were edited.

# Commits
None. No Git branch/index/commit mutations, push, PR or publication. The direct-parent authorization supersedes the historical isolated-branch instruction. Source resides in C:/Users/jamir/documents/my_site; no patch auto-apply is required.

# Tests run
None, as explicitly instructed. No build, test, lint, formatter, production startup, provider request or credential access.

# Tests NOT run
Selected plan W, T, B1 and B2 gates; actual island compilation; mounted standard Narrative regression; browser Canvas/DPR and SVG geometry, font, resize, dense labels and ownership tests. Main/integration owns execution after all slices land. No red-first tests were authored because this assignment explicitly excludes test edits and all mid-flight checks.

# Deviations
The assigned comparison-lines.svelte is the complete nonstandard-profile component (compact Canvas and comparison SVG), rather than a rail-only child. This keeps standard production rendering unchanged and avoids adding an unowned third Svelte module. Useful pure helpers were recovered from the named prior patch; its raw Canvas replacement was not integrated. Installed LayerChart Chart, ChartChildren, Svg, context state and Spline APIs were inspected before integration.

# Blockers
No source-authoring blocker. Acceptance remains review pending the explicitly deferred integration gates; no runtime pass is claimed.

# Follow-up
Main should integrate wrapper callers with explicit compact/comparison profiles and supply stable manual/session identities, frozen backend as-of initialDailyRange, common full-history extent and enclosing navigation extent. Omitted profile intentionally preserves standard behavior. Preserve existing wrapper test IDs and mount keys. Run the selected W/T/B1/B2 gates and independent rendered review.

Limits to exercise, not hidden fallbacks: full singleton range is reported honestly while projection uses a one-day display span; empty history needs an explicit initial/shared/linked domain to place time annotations. No market history is invented. Label measurement uses inherited weight/family at the actual 11px/14px rail styling; rail width is adaptive up to 180px/38%, height has no count cap. At physically sub-glyph container widths text cannot be made readable; ordinary narrow layouts retain positive plot width. Standard/Narrative intentionally retains its old rendering/navigation semantics, rather than adopting compact formatting or comparison annotations.

# Context cost
Scoped execution contract, selected RFC/public/validation contracts, named previous patch, assigned files and installed LayerChart APIs read. No subagents, broad repository scan or checks.
