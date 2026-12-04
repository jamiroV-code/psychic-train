---
name: plan:screener-equities-comparison
description: Hyperliquid-first equities and readable annotated comparison charts on both boards.
date: 2026-11-27
feature: charting-indicators
metadata:
  node_type: memory
  type: plan
---

# Screener and equities comparison

Date: 27-11-26
Status: PLANNED; validation PASS for plan readiness. No source implementation.
Complexity: COMPLEX; one integrated plan and implementation owner, not a phase program.

## Overview

Authority: [frozen SPEC, AC-1–16](screener-equities-comparison_SPEC_27-11-26.md). Evidence: [CCXT offline probe](screener-equities-comparison-ccxt-offline_FEASIBILITY_27-11-26.md), [calendar offline probe](screener-equities-comparison-calendar_FEASIBILITY_27-11-26.md). Relevant routing: `process/context/all-context.md`, `process/context/tests/all-tests.md`, operating-instructions; follow their deeper command/context routing before operations.

Implement all approved changes across screener/equities. User choices: no silently mixed fallback intervals, intraday session lines, 180-calendar-day daily view. Preserve real prices, formulas and history. No new vendor/chart framework, backfill, trading action or unrelated redesign.

Validation corrections P01–P18 were accepted on 2026-11-27 through the form response `{"decision":"accept","notes":""}`. The baseline report in this folder records the findings. Acceptance permits these plan changes and focused closure review only, not implementation, deployment or provider requests.

## Phase Completion Rules

PLANNED is not implementation readiness. CODE DONE requires every caller migrated, no stub/shim. TESTING records exercised checks. VERIFIED requires independent gates/review, risk evidence and owner confirmation. RFCs sequence one complete deliverable, not partial releases. Latest “go” authorized PLAN; next VALIDATE, then explicit ENTER EXECUTE MODE.

## Execution Brief

One integration owner; sequential RFCs share contracts/board/island. Preserve dirty owner work: observed `claude/w8d3-local-x-config`, HEAD `2df12546ed6f6fc724ea02048c7a85e331a9efb8`, unrelated X/attention/harness changes. No reset/staging/commit of owner work or direct main push. Follow feature-branch/worktree protocol. Skip mid-flight builds/lint/tests/formatters; run scoped checks once after integration, then failed checks after fixes. No inline planner implementation.

### RFC-1 — acquisition, fallback and sessions

- Add a lazy reused CCXT XYZ client separate from crypto. Set `options.fetchMarkets.hip3.dexes=["xyz"]` before discovery; resolve actual active market/native `baseName`, not ticker guesses. Acquire native 15m/1h/4h/1d/1w, retaining forming/weekend bars. Bounded first acquisition, then overlap latest open for replacement. Normalize at ingestion; retain SDK rate limiting, no new transport/retry framework. Do not reuse generic crypto acquisition behavior that derives weekly, trims intraday or replaces disconnected history.
- Rename fallback facade to `equities_prices.py`, retaining reconstruction and moving HL transport out. `read_ticker(ticker,now)` captures one logical snapshot per ticker assembly, independent of requested interval. Price/chips/RSI/spaghetti consume that snapshot. Prefer usable current HL; use secondary when primary cannot serve the ticker, and disclose stale retained data. Isolated interval failure never splices providers. Migrate callers without aliases.
- Native root/generation `equities_hl_continuous_v2` stays separate from preserved legacy roots. Persist native provider/market/generation/capability/applicability facts plus per-interval last success, attempt, error and frame identity. Fetch outside locks; publish and capture snapshots under a short ticker-level synchronization boundary, never a network-held read lock. Missing/crash-inconsistent metadata stays unknown/unavailable, not fabricated unsupported/current data. Never relabel filtered daily/derived weekly, merge unproven weekly, concatenate sources, delete or backfill.
- Replace cash-only scheduling deliberately, not by changing one interval constant. Preserve locking/coalescing/shutdown and existing bounded failure handling. Scheduled worker disabling remains distinct from explicit manual refresh. Cache-only GETs never construct/discover exchanges.

| Source | Automatic due policy | Failure/overrun rule |
|---|---|---|
| Native primary | Every 15 minutes, independent of key, cash closure and selected fallback freshness | Record partial interval outcomes; retain other intervals; coalesce wakes and schedule the next future tick after a slow pass, never burst through missed ticks |
| LSE secondary | Only with its key and actual cash/provider due allowance | Retain existing bounded provider handling; do not call once per native interval or every primary tick |
| Reconstruction | Its reference-adapter fixing/refresh policy, not native cadence | Keep source-specific due/fetch evidence; unknown freshness is explicit rather than applying NYSE/continuous rules |

- Freshness follows source clock. Native weekly uses a genuine lower-interval heartbeat when present; otherwise actual native interval bounds and acquisition facts, not daily-age tests of weekly open or an assumed Monday anchor. A forming native week alone is not stale; genuinely old weekly data does not become current on a recent fetch. Missing evidence is unknown quality, not a fabricated heartbeat. Cash closure alone is not stale.
- Pin `exchange-calendars==4.13.3`, narrowly update lock. Calendar owns bounded XNYS schedules/year windows, not minute grids. Remove duplicate LSE rules, invert dependency and migrate session-helper callers without alias. Serialize aware UTC open/close, not naive session index; coverage failure explicit. Verified US stock/cash-index references may use XNYS; GOLD/COPPER/DXY and unknown instruments do not inherit it. Deduplicated schedules render exact applicable intraday boundaries, including DST/early/exceptional closes, without filtering continuous prices. Never edit user equities list.
- Gate A includes actual worker/fixture-SDK/cache/API behavior: keyless weekend acquisition, persisted forming replacement, partial failure, due/not-due secondary/reference work, manual/scheduled overlap, slow pass without catch-up burst, disable semantics and joined shutdown. Counts alone are not price/state proof.

Done: AC-1–4. Offline installed SDK proof is not proof of current live listings/availability.

### RFC-2 — board and compact cards

- Migrate contracts below with unavailable source/capability/gap/clock/fetch facts. Missing cache is not unsupported. Native chips use actual interval opens/latest price; preserve formulas/rebase. Both assemblers separate price drawability from existing indicator eligibility. Serialize unavailable SMA as `[]`; preserve RSI's established eligibility/values independently of `chart.available`. Carry `chart.rsi_reason` for empty RSI so drilldown distinguishes warm-up, flat prices, source failure and unsupported interval. Gate empty/flat and non-flat 1/14/30/59/60-bar histories on both pages; no crash, premature eligibility or zero substitution.
- Retain query name `timeframe`. Only unresolved equity entry omits it; no wrapper default substitutes it. Resolve once to 4H where supported, 1D for known selected fallback-only sources, or provisional 4H for empty/unknown entry without claiming support. Response `timeframe` is actual resolved/plotted interval; explicit requests echo the requested interval even when unavailable. Keep request context locally rather than adding redundant requested-timeframe wire state.
- Adopt entry resolution once before dependent spaghetti requests, without a duplicate initial fetch. Later user choice survives refresh/return/recovery. Crypto entry becomes 4H. `available_timeframes` is the established support union of selected sources; retain a clearly selected unavailable/unknown current control when absent from that union. Unsupported fallback action switches the whole board; chips/independent drilldown offer genuine source capabilities. Replace page-wide date-only assumptions with interval/source-aware formatting.
- Monotonic request identity covers effect, live, add/remove and retry paths in board, drilldown and spaghetti. Ignore superseded replies, including same-interval overlap and 4H→1D→4H. Retain prior plots only on failed same-interval refresh, never beneath another selected interval. Prove pending/error states with actual plots.
- Regroup initially off; conditionally mount add/remove/move/group-select/rename/sort/delete/reorder, absent from layout/tab order otherwise. Inspection/intervals/markers/drilldown/legend remain; empty onboarding exposes editing. Keep layout persistence machinery mounted so leaving Regroup cannot discard queued saves/cancel/conflict/rollback.
- Health means quality, not provider identity: green=current usable data; yellow=usable stale/incomplete or genuinely unknown quality; red=no usable chart. Fresh complete fallback/reconstruction can be green; provenance stays in detail. Forming/normal closure alone is not stale. Accessible non-color status plus hover/focus/tap detail shows source/kind/interval/server-based age/fetch/forming/gap/errors. Backend derives quality once from source-clock facts, not frontend calendar guesses. Reclaim caption/edit/padding space, initially retain 120px mini height, measure gutters/chip count and preserve themes/fonts/grid/sidebar.

Done: AC-2–8,16.

### RFC-3 — durable exact global markers

- Create a separate versioned marker store, never layout recovery/reconciliation/reset semantics. Resolve `SCREENER_CHART_MARKERS_PATH` at call time, default beside resolved watchlist. Missing file reads revision0/[] without writing. Validate version/content; corrupt, unreadable or unknown version is a visible stable error, never empty authority. Under one process lock validate revision, mutate one ID and atomically temp/flush/fsync/replace. Increment only after successful replacement; failure preserves bytes/revision, last deletion retains incremented empty collection. Add surgical runtime JSON/temp ignores, preserving owner edits.
- Freeze strict nonnegative revisions; DELETE query uses canonical decimal digits. Check revision before ID lookup: stale DELETE409, current revision/missingID404. Structured detail codes distinguish revision-conflict(with current authority), marker-limit, storage-unavailable, ambiguous-local-time and nonexistent-local-time. Standard field-validation errors remain structured422 and are normalized by the marker client; domain ambiguity returns fold/offset_minutes/exact-UTC choices. Brussels/explicit UTC input round-trips with zoneinfo; accept only validated choice, no snap or silent precision rounding. UUID IDs and escaped plain labels.
- Bounds: at most128 retained markers, optional label128 Unicode code points, actual UTF-8 mutation request body4096 bytes before JSON/model allocation, extra fields forbidden. Oversized body413; malformed input422; capacity409 with distinct marker-limit code. Never evict/expire retained markers. Exact/over-limit/multibyte/unknown-large-field/final-slot-race tests preserve authority on rejection; explicit deletion frees capacity.
- One marker provider inside each LiveProvider encloses BTC and board on crypto and the actual equities composition. Revalidate on existing poll `tick`, not market dataVersion; no per-chart fetch/new timer. Marker list/load-error/retry remains reachable outside Regroup and chart-availability gates. Compact dialog/list has an explicit add action from each chart, not overloaded gestures.
- Publish confirmed state monotonically by revision; ignore stale/unmounted responses and serialize/disable pending mutation submissions. Delayed GET or conflict reload cannot overwrite newer POST/DELETE. Preserve drafts/errors and require explicit resubmission, never replay automatically. Test reversed GET/create/delete/conflict responses and cross-browser changes while market metadata stays unchanged.
- Every mini/drilldown price/RSI/spaghetti/BTC projects exact x, including gaps and empty visible price windows. Distinct manual/session/BTC ID/kind even same instant. Out-of-view markers stay stored/listed. Layout/ticker/visibility/range/interval/page/restart never delete; preserve overlays/signals. Prove bytes/folds/CAS/failure/fresh-process and max-accepted-marker usability.

Done: AC-10–11,16 through actual persistence/two browsers/fresh process/failure evidence.

### RFC-4 — geometry, axes and daily view

- Migrate props/live whitelist/callers together: stable marker ID/kind, compact/standard/comparison profile, numeric axis kind, initial range/shared data extent/navigation extent. Omitted profile stays standard, preserving Narrative attention formatting/full-range/visibility/navigation without comparison annotations. Both boards opt in explicitly; Narrative production component is intentionally unchanged, with one mounted standard-profile regression in the comparison browser spec.
- Canvas remains on mini/drilldown/RSI/BTC. Context scales own paths/axes/overlays, not guessed padding. Shared clipped geometry provides paths, hits and endpoints; include crossing segments even without an interior sample and preserve declared breaks. Singletons draw real points; flat/micro padding is relative, not +/-1. No smoothing/resampling/invention. Valid time-domain/bounds and annotations render even with no finite visible y-data.
- Whole-tick k/M/B/T formatting preserves signs/units/tiny nonzero values; normalize negative zero, raise precision until distinct ticks remain distinct at thresholds, scientific only when necessary. Measure actual font/labels for gutters. All numeric y axes in both compositions; unrelated standard profile and time-axis formatting remain unchanged.
- Initial daily domain is180 Brussels calendar dates ending backend as-of date, midnight(date-179) to next midnight exclusive, calendar arithmetic across DST and frozen entry reference. Separate data extent, full-history domain and permissible navigation bounds: bounds enclose initial domain and retained historical union, even when all data is short/stale; minimum-span logic cannot enlarge initial domain. Minis share absolute ranges, never per-series clamp/stretch.
- Track initial/custom/full per navigation owner. Null still means full history, not reinitialize; full uses the common available-history domain with honest singleton/empty handling. Visibility cannot redefine navigation extent or enter reset identity. Only minis share state; drilldown/RSI/spaghetti/BTC remain independent. Preserve return/custom/full through refresh/annotation/visibility/resize and retain older data/formulas/rebase. Replace obsolete per-series clamping expectations.
- Hover/focus changes presentation only: no normalization/sort/rail/path rebuild or island/viewport reset. Mounted browser gates prove empty-gap markers, all-short/sparse/point windows, unchanged eligible indicators, independent ranges and data/range/annotation/font/resize updates.

Done: AC-5,9–12,16.

### RFC-5 — spaghetti identity

SVG comparison layer inside existing island, no dependency. Tag every rendered visible available coin/reference, hidden/unavailable none; no tag when no geometry intersects the viewport. Path/hit/endpoint use the same clipped geometry. Connect the true rightmost endpoint, including early/stale/point data, without invented price extension; distinguish annotation connector styling from price. Preserve stable identity/colors/reference widths.

Stable endpoint-y/ID order and forward/backward separation use actual rendered font/wrapped rows/rail width. Recalculate to stable layout after font readiness/resize, preserve usable positive plot width and keep all tags inside. Grow comparison-only height for30+references;830px is illustrative, not a cap. Exercise equal endpoints/long names and narrow→wide→narrow in both themes.

Set line/connector `fill="none"`, finite stroke-only hit paths and bounded point targets, clipped to plot; rail controls stay outside that clip. Remove comparison nearest-sample hover. Explicitly exclude tag controls from pointer capture/pan/pinch/double-click/double-tap reset while normal plot gestures work.

One transient identity has explicit input ownership: the latest deliberate pointer, keyboard-focus or touch interaction owns it; associated path/connector/tag transitions preserve identity. Clear the owning state on exit/blur/cancel/Escape/outside touch or hidden/unavailable removal, without stale ownership or accidental legend mutations. Focus/Enter/Space/touch have visible accessible equivalents; no image-only accessibility subtree/title-only label. Highlight changes cached geometry's presentation attributes/classes only. Browser gates verify finite hits, exits, preserved range/focus/data/visibility and unchanged geometry during highlight; no implementation-counter/mount-spy test substitutes for this.

Done: AC-13–16 in actual browser.

### RFC-6 — proof and docs

Extend guarded seeded E2E, not a second platform. Run scoped gates once after integration. Migrate genuine legacy behavioral proofs rather than deleting them: enter Regroup, use actual intervals, preserve short-price indicator errors, replace spaghetti Canvas checks with SVG geometry and retain mini/RSI/BTC Canvas/DPR checks. After smoke update root README, deploy README and comment-only deployed LSE-key explanation; preserve key loading/bindings/CORS. Document marker path/env/backup/migration as irreplaceable user state, not regenerable cache. Remove incidental wording/default/source-copy/forwarding tests and probes. Record real review/results; no live providers in tests.

## Public Contracts

- Five intervals unchanged; relevant unsupported-timeframe reason differs from temporary source failure. ChartSeries/SpaghettiLine retain data/stale/timestamps. Source is actual provider or genuinely unknown null, never implicit default. `source_info` carries kind(spot/perpetual/reconstructed/unknown), asset_class(crypto/equity/equity-index/commodity/fx-reference/unknown), clock(continuous/cash-session/reference-daily/unknown), native market_id, supported_timeframes(list/null unknown), cash_calendar and cache_generation. Established facts only; unavailable retains metadata. `health` has current/warning/unavailable and reasons, distinct from stale/provenance. `ChartSeries.rsi_reason` is null for usable RSI, otherwise the actual backend reason.
- Query remains `timeframe`. Only initial unresolved equity board request may omit it. Response timeframe is actual resolved/requested plot interval; no redundant requested_timeframe field. available_timeframes is known selected-source support union. Partial chips reflect support; retain unrelated consumed legacy fields. Cash_sessions maps calendar to bounded coverage/status/session-date/exact UTC opens/closes, with per-line applicability; unused daily/weekly boundaries omitted.
- Marker file `{version:1,revision,markers:[{id,timestamp,label}]}`. GET `/api/chart-markers` returns authority; POST `{revision,wall_time,zone,fold?,label?}`; DELETE `/api/chart-markers/{id}?revision=N`; successful mutations return new authority. UTC timestamp precision must be chart-supported and exact. Typed error detail/choices/revision/capacity rules and128-marker/128-character/4096-byte limits are fixed by RFC-3. No bulk reset/TTL, wider accounts/CORS or distributed-lock claim.
- Chart props use `profile`(standard/compact/comparison), `axisKind`(price/percent/rsi), stable marker id/kind(manual/session-open/session-close/existing-BTC-boundary), initial/linked range, shared data extent and navigation extent. Existing null=full remains; standalone omitted linked range remains independent. Entry live whitelist and every actual consumer migrate together; transient identity never changes saved visibility or mount key.

## Architecture Decisions and Notes

Dedicated CCXT avoids duplicate transport; installed4.5.78 proof is offline. Snapshot/separate generation prevent cash/perp mixing. Maintained pinned schedule replaces owned rules. SVG only for comparison deliberately differs from Canvas to unify hit/tag/path geometry without another stack. Independent atomic store avoids layout-reset loss. Daily180 is viewport-only; dense minis stay compact, spaghetti alone grows.

## Touchpoints

NEW is proposed. Python exports require pyright references; TS LSP reported no server, use scoped consumer search/type check. Ownership:

- `api/data/{equities_refresh,equities_calendar,lse_adapter}.py`; rename equities_fallback to equities_prices; NEW equities_hyperliquid/equities_instruments. `api/analytics/{equities_board,screener_board}.py`, models/screener, routers/{equities,screener}, main; NEW analytics/chart_health and `{data,models,routers}/chart_markers.py`. Narrow pyproject/lock/.gitignore.
- `web/components/screener/{ScreenerBoard,CoinGroup,CoinActions,CoinPanel,DrillDownView,LiveProvider,RsiChart,BtcLegChart,SpaghettiChart}.tsx`, `web/components/equities/EquitiesScreener.tsx`, `web/app/screener/page.tsx`, chart/MiniChart and globals.css. Rename chart/ChartFreshness to ChartStatus; NEW chart/ChartMarkersProvider/TimeMarkersControl. Keep `components/narrative/BasketAttentionChart.tsx` production behavior unchanged; it is a known shared-island regression consumer.
- `web/lib/types/screener.ts`, api/{screener,equities}.ts, {screener-variant,chart-freshness,equities-freshness,equities-strip,btc-leg-lines,island-loader,use-simple-lines}.ts. NEW types/api chart-markers and chart-number-format/chart-initial-range/chart-end-labels/chart-geometry(clipping). Island simple-lines/entry, NEW comparison-lines; extend existing live-props path only if its actual whitelist behavior requires it.
- A/M/W/B tests below, api/tests/{conftest,equities_fixtures,daily_gap_e2e}, NEW api/tests/test_daily_gap_e2e.py, BOTH seed_e2e_cache.py/seed_e2e_equities.py and relevant tests, Playwright config and every selected spec. NEW shared test-only fixture configuration and adapter/marker/format/range/geometry/rail/status/browser tests; rename fallback test/remove incidental captions. Root/deploy README and deploy/_common.ps1 comment only; no deployment action. Evidence stays task-local.

References established for old facade reads/refresh, ChartSeries and old session helper. Migrate analytics/worker/seed/fixtures/tests. Additional Python exports require reference lookup at EXECUTE; preserve standard-profile consumers. Do not duplicate the misplaced equities composition or re-pin weekend-filter/source-copy/forwarding assertions.

## Blast Radius

High/RT4 across API/web: source contract, worker cadence/startup, generation, durable mutation, renderer. Preserve other pages/formulas/gaps/clock/BTC overlays/layout/live/linked-independent navigation. No production deletion/key/permission/universe change. Never test owner files. Unrelated baseline failures do not justify broad suite reruns/fixes.

## Risk Predictions

| Persona | Failure | Proof |
|---|---|---|
| Data engineer | Legacy relabel/source splice | Distinct values/retained roots |
| Session expert | Wrong DST/close/applicability | Exact times/projected x |
| UX/accessibility | Hidden tabs/color-only/hover hides | DOM/details/keys/touch/saved state |
| Persistence reviewer | Lost/shifted marker | CAS/fold/failure/restart/two browsers |
| Rendering reviewer | Collision/tiny plot/remount/stretch | Measured bounds/common domain/island state |

## Scenario Focus

Highest risk: 4H primary fails to daily-only fallback, user switches with marker/custom range, primary recovers: no splice/loss/reset. Additional matrix fixtures include missing key/listing/cache, unknown/isolated/all-source failure, legacy/stale, holiday/DST/early/exceptional close, short/flat/micro/gap/crossing data, rapid replies/cancel/failure, marker fold/conflict/corruption, max-count labels and navigation at375/768/1568 in Paper/Dusk.

## Acceptance Criteria

All frozen SPEC AC-1–16 remain mandatory. RFCs own implementation; matrix maps proof. No implementation pass claimed.

## Implementation Checklist

- [ ] XYZ five intervals/coherent source/native generation/caller migration.
- [ ] Continuous key-independent refresh/supported fallback/exact cash boundaries.
- [ ] Contracts/health/actual interval/4H entry/fallback resolution/active-loading state.
- [ ] Reclaimed card space/Regroup/accessibility/persistence-errors.
- [ ] Durable exact CAS markers on every chart across both pages.
- [ ] Geometry/compact distinct axes/common180-day daily view/full history.
- [ ] True-endpoint collision-free tags/hover-focus-touch/independent visibility.
- [ ] All16 AC/regressions; after smoke README/obsolete-test/probe cleanup/review/evidence.

## Verification Evidence

Future EXECUTE/independent-EVL checks, not run in VALIDATE except plan structure P. Extend behavior tests/new uncertain edges; no failing placeholders/mock echoes/source copies/forwarding/wording goldens/bare not-throw. Bash braces, root unless cwd specified; NEW targets must exist at execution. Run each gate once after integration, not after each RFC.

**P:** `node .claude/skills/vc-generate-plan/scripts/validate-plan-artifact.mjs process/features/charting-indicators/active/screener-equities-comparison_27-11-26/screener-equities-comparison_PLAN_27-11-26.md --strict`

**A:** `UV_FROZEN=1 uv run --project api pytest api/tests/data/test_equities_{hyperliquid,prices,calendar,refresh,refresh_worker,catchup}.py api/tests/analytics/test_equities_board.py api/tests/routers/test_{equities_router,equities_status_router,screener,screener_freshness_payload,screener_gain_contract,screener_rsi,screener_daily_data_gap}.py api/tests/scripts/test_seed_e2e_equities.py api/tests/test_daily_gap_e2e.py -q`

**M:** `UV_FROZEN=1 uv run --project api pytest api/tests/data/test_chart_markers.py api/tests/routers/test_{chart_markers,layout,equities_layout_router}.py -q`

**W, cwd web:** `pnpm exec vitest run components/screener/__tests__/{ScreenerBoard,ScreenerBoardLive,ScreenerBoardLayout,ScreenerBoardLinkedZoom,CoinPanel,CoinActions,DrillDownView,SpaghettiChart,BtcLegChart}.test.tsx components/chart/__tests__/ChartStatus.test.tsx lib/__tests__/{chart-number-format,chart-initial-range,chart-end-labels,chart-geometry,chart-viewport,brussels-time,spaghetti-lines,btc-leg-lines,screener-api}.test.ts`

**T, cwd web:** `pnpm exec tsc --noEmit --incremental false`

**B1, cwd web:** `COMPARISON_E2E=1 D18_E2E=0 E2E_API_PORT=8003 E2E_WEB_PORT=3102 pnpm exec playwright test e2e/{chart-comparison,screener,equities,layout,live-refresh,equities-live,brussels-time}.spec.ts --project=chromium`

**B2, cwd web:** `D18_E2E=1 COMPARISON_E2E=0 E2E_API_PORT=8004 E2E_WEB_PORT=3103 pnpm exec playwright test e2e/daily-data-gap.spec.ts --project=chromium`

No real cache/reused server. Chosen nondefault ports exercise override propagation; occupied ports require unused overrides, never stopping owner services or rerunning identical default-port suites. Each browser invocation builds its own islands through existing webServer; no redundant standalone build. B1/B2 have separate guarded unique roots/manifests. Actual geometry/interactions/screenshots, not jsdom. **H, only after real implementation evidence exists:** `node .claude/skills/vc-risk-evidence-pack/scripts/validate-risk-artifacts.mjs process/features/charting-indicators/active/screener-equities-comparison_27-11-26/harness`.

| Gate / Scenario | Strategy | Proves SPEC criterion |
|---|---|---|
| A+B1: real SDK/XYZ/five native intervals/weekend/forming; source snapshot/publication/partial failure/recovery/legacy | Fully-Auto raw fixtures/network blocked/actual values and metadata | AC-1–3,16 |
| A: keyless worker/weekend15min/due secondary-reference/slow pass/coalescing/stop; native weekly heartbeat absent | Fully-Auto actual worker/cache/API with injected clock | AC-1,3,8 |
| A+W+B1: entry4H/fallback1D/unknown/whole-board action/same-interval and4H→1D→4H races | Fully-Auto wire/control/plot pending-error states | AC-2,6 |
| A+B1: DST/holiday/early/Carter/non-XNYS/coverage/projected boundary | Fully-Auto exact schedule/x | AC-4 |
| W+B1: themes/widths/intervals/short-flat-micro/threshold ticks/gutters | Fully-Auto geometry/captures plus Agent-Probe legibility | AC-5,12 |
| W+B1: Regroup/tab/empty/CRUD/order/sort/cancel/failure | Fully-Auto persistence/browser | AC-7,16 |
| A+W+B1: fresh fallback versus stale primary/forming/closed/gap/unknown/detail;1/14/30/59/60-bar eligibility | Fully-Auto values/reasons/keys/touch | AC-8–9 |
| W+B1:180 civil dates/DST/all-short-sparse-point/common domain/full/custom/visibility/independent ranges | Fully-Auto domains/older points/unchanged indicators | AC-9,16 |
| M+B1: exact marker/all charts/empty y/fold/collocation/two browsers/real process restart/atomic failure | Fully-Auto UTC/x/bytes/API | AC-10–11,16 |
| M+B1: bounds/multibyte/final-slot race/typed errors/stale DELETE precedence/reversed GET-mutation/empty board controls | Fully-Auto unchanged authority/drafts/removability | AC-10–11,16 |
| W+B1:30 usable+references/equal-long-early endpoints/font readiness/visibility/resize/zoom/pan/refresh | Fully-Auto bounds/attachment plus Agent-Probe clarity | AC-13–14 |
| W+B1: finite stroke/point/connector/tag hover/exit/focus/keys/touch/cancel/double-tap/unchanged legend and range | Fully-Auto mounted interaction | AC-15–16 |
| A+M+W+T+B1+B2: linked/independent charts/overlays/gaps/live/layout/standard Narrative profile; fixture paths/guards | Fully-Auto affected consumers only | AC-16 |
| Authorized live XYZ metadata + one bounded candle request per interval, and approved personal-site device/restart inspection | Hybrid separate explicit approval, no account/trade calls | AC-1 live availability; AC-11 actual deployment access |

Tests assert parser outcomes, no source splice, exact schedules, preserved bytes/CAS/fold/last-delete/fresh-app-process markers, unique threshold/tiny ticks, civil-date/common domains, clipped segment/relative padding and bounded max-count labels. Browser proves mounted updates/coordinates/interactions/persistence, not prop echoes.

## Test Infra Improvement Notes

Extend daily_gap_e2e comparison mode while preserving D18's CLI/root/constructor guards. B1 comparison and B2 daily-gap run separately; no second platform or production offline mode.

- One shared test-only configuration allocates each correctly prefixed unique root once and propagates API URL/root/manifest/storage paths to config, specs, seeders, servers and CLI children. Manifest is inside that root, never a repository/shared-default reconstruction. Validate paths before corruption/restoration/deletion; prove old shared-root sentinels untouched on nondefault ports.
- Comparison epoch is `2026-11-27T17:30:00.000Z`. Seed data/acquisition/as-of, API test clock and installed browser clock share it; scenario time advances synchronously while polling timers advance deliberately. Fixed-clock specs compare against this contract, not Node's real Date.now. Interval updates advance the selected interval, not always a day. D18 keeps its declared clock contract.
- Comparison baseline composes the existing legacy manifest/BTC signal facts, WDTGAL/WTREGEN and equity baseline once, then activates max-count/source-transition/gap scenarios independently. Use real source writers/sidecars;30 registered-but-unavailable symbols do not prove crowded rendering. Never call root-deleting seed main after stores exist. Restoration changes only declared scenario price/list/layout state, not marker bytes or unrelated state inside persistence cases.
- D18 retains complete.parquet/gap manifest and targeted repair/restore; confirm exact gaps restored and unrelated4H values unchanged. Preserve source/gap/BTC overlay proofs while migrating Regroup, active intervals, thin prices and comparison SVG assertions. Retain other profiles' Canvas/DPR checks.
- Install comparison fixture-backed real SDK factory/raw-response seam before app import, explicitly permitting only intended fixture clients while denying other constructors, real sends and outbound sockets. D18 constructor ban remains. Synthetic request accounting is separate from forbidden-provider attempts; unknown fixtures fail closed. New subprocess/CLI guard tests prove cache reads construct no exchange and add/manual refresh passes actual parser/cache/API. Browser guards alone cannot prove server isolation; no live flags/keys.
- Worker disable remains effective. Fresh isolated Python/FastAPI/TestClient processes share the marker file for restart (not same-interpreter client recreation); two browser contexts prove convergence. Standard-profile regression uses actual mounted Narrative attention with existing seeded/routed fixture conventions, no broad Narrative suite or provider dependency. Missing required visual/live prerequisites remain explicit, never waived.

## High-Risk Evidence Contract

Require task-local `harness/{risk-gate,context-snippets,verification,review-decision,adversarial-validation}.json` before implementation finalization. Match the actual validator, not illustrative skill JSON: risk gate requires task/planPath/riskLevel/riskClasses[]/mustStopBeforeFinalize/humanApprovalRequired/why; snippets include task and real file:line content; verification requires task/commands[]/manualChecks[]/result; review requires task/decision/blockingFindings/nonBlockingFindings/notes. Machine decision is approved/approved-with-concerns/rejected with actual reviewer/rationale/time. Include adversarial revision/input/corruption/metadata/owner-file/provider isolation. `mustStopBeforeFinalize:true`; missing/rejected evidence blocks finalization. No fabricated implementation evidence or repo-wide hook.

## Resume and Execution Handoff

Selected plan is this exact file. User accepted P01–P18 corrections via V5 on2026-11-27. Focused independent closure reviews `CloseDataMarkerContracts` and `CloseChartsAndProof` returned PASS for all18 groups with no remaining concerns. Baseline and cycle001 reports plus results.tsv record the fix cycle. Inputs: plan/SPEC/feasibility/context routing; resolve future in-scope gaps here, no competing plan.

Signals S2/S3/S6/S7 give4/7; only API/web(two packages), single plan, no depth request. Sequential integration ownership is selected. Dispatch bounded, declared API/contract/UI/renderer/proof assignments under this same plan; shared interfaces come first and no partial cutover is shipped. Keep worker entry reads scoped to assigned RFCs/contracts under the repository caps. Implementation-worker count is frozen at execution preflight, not inferred from the baseline report's three integration/test/review roles. Independent tester/reviewer remain mandatory.

V5 approval is not ENTER EXECUTE MODE, deployment consent or provider opt-in. Later execution needs actual validation/PVL evidence, exact selected path, explicit mode command, safe ownership/worktree, frozen environment/isolated paths and required agent/model. Completion means all16AC with actual review/evidence, not a compiling subset/screenshot/phase boundary.

## Validate Contract

Status: PASS
Date: 27-11-26
date: 2026-11-27
generated-by: outer-pvl
Parallel strategy: sequential
Rationale:4/7 signals(public API,3+ directions,high-risk class,5+files); shared contracts/navigation favor one integration owner and ordered bounded assignments rather than independently shipped changes.

This gate is plan readiness only. A/M/W/T/B1/B2/H and live/deployed acceptance have NOT run. V5 authorized plan corrections, not implementation or networking.

### Accepted updates and closure

P01–P18 from `screener-equities-comparison-pvl-iteration-000_REPORT_27-11-26.md` are applied. Raw baseline was0 FAIL/10 CONCERN review verdicts; overlapping findings were consolidated into18 groups. `CloseDataMarkerContracts` independently closed P01–P08/P17–P18; `CloseChartsAndProof` closed P09–P16. Both reviewed snapshot57B1 and returned PASS. No accepted residual/known gap or scope reduction.

### Test gates

All rows are mandatory future proof. Gap-resolution B means the proving behavior/tests are included in this approved plan, not already passing. Do not install unconditional failing stubs; use meaningful behavior assertions in the named suites.

| criterion id | behavior | strategy | proving test | gap-resolution |
|---|---|---|---|---|
| AC1,AC3 | Native identifiers/five intervals/weekend/forming replacement/source-generation isolation | Fully-Automated | A: test_equities_hyperliquid.py/test_equities_prices.py and real cached payload cases | B |
| AC1,AC3,AC8 | Keyless continuous worker, source-specific due state, partial failure/coalescing/slow pass/stop/weekly freshness | Fully-Automated | A: actual worker+fixture-SDK/cache/API clock scenarios | B |
| AC2,AC6 | Exact optional entry, fallback action, actual selection and all request races | Fully-Automated | A+W+B1: entry-selection-and-refresh-consistency/mixed-source-fallback-capabilities, including pending/error plots | B |
| AC4 | Applicable exact DST/holiday/early/exceptional session boundaries | Fully-Automated | A+B1: session-boundary-calendar and intraday-versus-daily projection | B |
| AC5,AC12 | Reclaimed plot, distinct compact signed/unit-aware ticks at all intervals/themes/widths | Fully-Automated | W+B1: formatter/geometry and actual mounted axis/gutter scenarios | B |
| AC7,AC16 | Regroup absent DOM/tab order, empty onboarding, persistent CRUD/order/sort/cancel/error | Fully-Automated | W+B1: real layout/Regroup scenarios | B |
| AC8,AC9 | Quality colors independent of provider; honest short prices/unchanged indicator eligibility and reasons | Fully-Automated | A+W+B1: fresh-fallback/stale-primary and empty/flat/1/14/30/59/60-bar cases | B |
| AC9,AC16 |180 civil dates/common domains/older history/initial-custom-full/independent navigation/standard profile | Fully-Automated | W+B1: daily-window-versus-full-history and Narrative standard-profile smoke | B |
| AC10,AC16 | Exact gap/empty-y/collocated markers on every chart, validated DST input | Fully-Automated | M+W+B1: exact-instant-marker and projected x cases | B |
| AC11,AC16 | Atomic durable authority/bounds/typed errors/reversed responses/two browsers/fresh-process restart | Fully-Automated | M+B1: cross-page-cross-context persistence, final-slot/stale DELETE/corruption/failed replace | B |
| AC13,AC14 | Every rendered visible line/reference tagged at true clipped endpoint; max-count/font/resize convergence | Fully-Automated | W+B1: endpoint identity/collision/viewport scenarios with30 drawable instruments+references | B |
| AC15,AC16 | Finite path/connector/tag hits, keyboard/touch exits, gesture and saved-visibility isolation | Fully-Automated | W+B1: real-rendered-spaghetti-hover-focus-touch and combined interaction | B |
| AC16 | Existing overlays/gaps/live/layout/independent charts; fixture isolation and guard preservation | Fully-Automated | A+M+W+T+B1+B2, including new test_daily_gap_e2e.py subprocess cases | B |
| AC5,AC14,AC15 | Dense grid and tag legibility/identity at375/768/1568 in Paper/Dusk | Agent-Probe | Inspect actual B1 captures/interactions for all intervals, long labels, focus and highlight; record evidence/rationale, not an automatic screenshot-pass claim | B |
| AC1 | Current listed XYZ equity actually serves five native intervals | Hybrid | Separate explicit provider double opt-in; read-only metadata and one bounded candle request per supported interval, actual IDs/timestamps/coverage recorded | B |
| AC11 | Actual personal-site second-device access after approved application restart | Hybrid | Explicit owner approval for any real restart/mutation; verify a named marker's UUID/UTC/revision via two devices and reload, then targeted removal only if authorized | B |

Legacy executable line form:
- acquisition/calendar/worker: Fully-automated: `UV_FROZEN=1 uv run --project api pytest api/tests/data/test_equities_{hyperliquid,prices,calendar,refresh,refresh_worker,catchup}.py api/tests/analytics/test_equities_board.py api/tests/routers/test_{equities_router,equities_status_router,screener,screener_freshness_payload,screener_gain_contract,screener_rsi,screener_daily_data_gap}.py api/tests/scripts/test_seed_e2e_equities.py api/tests/test_daily_gap_e2e.py -q` exits0.
- marker persistence/API/layout boundary: Fully-automated: `UV_FROZEN=1 uv run --project api pytest api/tests/data/test_chart_markers.py api/tests/routers/test_{chart_markers,layout,equities_layout_router}.py -q` exits0.
- unit behavior(cwd web): Fully-automated: `pnpm exec vitest run components/screener/__tests__/{ScreenerBoard,ScreenerBoardLive,ScreenerBoardLayout,ScreenerBoardLinkedZoom,CoinPanel,CoinActions,DrillDownView,SpaghettiChart,BtcLegChart}.test.tsx components/chart/__tests__/ChartStatus.test.tsx lib/__tests__/{chart-number-format,chart-initial-range,chart-end-labels,chart-geometry,chart-viewport,brussels-time,spaghetti-lines,btc-leg-lines,screener-api}.test.ts` exits0.
- types(cwd web): Fully-automated: `pnpm exec tsc --noEmit --incremental false` exits0.
- comparison integration(cwd web): Fully-automated: `COMPARISON_E2E=1 D18_E2E=0 E2E_API_PORT=8003 E2E_WEB_PORT=3102 pnpm exec playwright test e2e/{chart-comparison,screener,equities,layout,live-refresh,equities-live,brussels-time}.spec.ts --project=chromium` exits0.
- preserved daily-gap integration(cwd web): Fully-automated: `D18_E2E=1 COMPARISON_E2E=0 E2E_API_PORT=8004 E2E_WEB_PORT=3103 pnpm exec playwright test e2e/daily-data-gap.spec.ts --project=chromium` exits0.
- evidence artifact validation: Fully-automated: `node .claude/skills/vc-risk-evidence-pack/scripts/validate-risk-artifacts.mjs process/features/charting-indicators/active/screener-equities-comparison_27-11-26/harness` exits0 with actual reviewer approval and no missing required adversarial evidence.
- visual readability: agent-probe: actual screenshots/interactive surface as specified above.
- live provider/deployed device: hybrid: only with the explicit preconditions above; no provider/account/trade call from tests.

### Execution instructions and prerequisites

- Explicit ENTER EXECUTE MODE, exact selected plan, safe feature-branch/ownership and required execution agent/model precede source edits. No Git cleanup of owner work.
- Freeze bounded worker ownership/interfaces at preflight; contract, source, persistence, board, renderer and fixture migrations stay one integrated cutover. No unready partial release or compatibility aliases.
- Install the approved pinned dependency through a narrow lock update in EXECUTE; frozen environment/browser availability is a prerequisite, not an unobserved pass from the offline probe.
- Run each automated group after integration, not per RFC. Preserve meaningful existing behaviors while removing incidental tests. Independent tester reruns the same contract gates at EVL; implementer reports do not replace that evidence.
- Enforce correctly prefixed unique roots, propagated paths/manifests, fixed comparison epoch and deny-by-default guards before any app startup/fixture mutation. Never reuse owner services/cache; occupied ports use unused overrides. B1/B2 are separate fixtures, not one weakened D18 run.
- Record actual values, bytes, projections, state/error transitions and readable capture evidence. No mock echoes, source-text parity, forwarded-prop or operation-counter tests.
- High-risk pack uses the actual schema in the preceding section. Missing/rejected evidence, an unmet required gate or denied external authorization stops finalization. Do not demote a required behavior to backlog to obtain a pass.

### Dimension findings

- Infra fit: PASS — INF1/INF2 closed by source-aware operational ownership and correct composition; no deployment action performed.
- Test coverage: PASS — TC1–TC5 closed by isolated configuration, split modes, actual renderer/lifecycle gates and fixed clocks; runtime gates remain future work.
- Breaking changes: PASS — BC1–BC3 closed by exact wire/request context, indicator decoupling and preserved standard-profile consumer.
- Security surface: PASS — SEC1 closed by owner-approved bounded non-evicting marker resource and explicit rejection gates.
- RFC-1 feasibility: PASS — native metadata/publication and source-specific due/freshness rules close D1–D3.
- RFC-2 feasibility: PASS — interval races, color semantics, entry and warm-up contracts closed.
- RFC-3 feasibility: PASS — typed atomic authority, provider/tick placement, monotonic responses and empty-y annotations closed.
- RFC-4 feasibility: PASS — navigation/data extents, explicit range state and independent time layer closed.
- RFC-5 feasibility: PASS — clipped endpoints, stable measured rail, finite hits, ownership/exits and presentation-only highlighting closed.
- RFC-6 feasibility: PASS — configuration/fixture inventory/SDK guards/legacy behaviors/operational docs closed.

Totals after accepted correction and independent closure:0 FAILs /0 CONCERNs /10 PASSes. Closure reviews are separate evidence, not additional dimension rows.

### What This Coverage Does NOT Prove

- P validates document structure, not semantic correctness or application behavior.
- A proves isolated SDK/worker/cache/payload outcomes, not current external listings/reachability or visible charts.
- M proves isolated atomic/API/process behavior, not actual host power-loss recovery, deployed-device connectivity or distributed multi-worker locking.
- W proves logic/React behavior, not mounted Svelte geometry; T proves types, not rendering or runtime correctness.
- B1/B2 prove the actual locally served Next/React/built-Svelte surface against synthetic offline data, not production deployment/build, live prices or the owner's phone/tailnet. Screenshots alone do not establish interaction correctness or human readability.
- H checks artifact schema, not truth of its contents or reviewer judgment.
- Agent-Probe judges captured/interacted surfaces only, not every browser/device or future font/data distribution.
- Hybrid market probe establishes the observed market/history/time only, not permanent availability/completeness. Device/restart probe establishes the explicitly exercised personal-site context only.

Open gaps: none in plan readiness. No known-gap acceptance or backlog deferral. Unexercised mandatory application/live/deployed gates remain execution prerequisites, not implementation passes.
Accepted by: user via V5 form `{"decision":"accept","notes":""}` on2026-11-27; all P01–P18 corrected and independently closed, no residual concern accepted.
Gate: PASS — no unresolved FAIL/CONCERN after accepted updates; implementation still requires explicit mode approval.

## Autonomous Goal Block

Stored dormant handoff only; Autopilot was not requested and execution consent is not granted. User chose not to print this block.

```text
SESSION GOAL: Implement all16 SPEC criteria for screener/equities comparison charts, preserving real source meaning, history, indicators and existing navigation.
CHARTER: Hyperliquid-primary five intervals; honest fallback/session context; compact plot-first cards,4H entry,Regroup,quality indicator;180-calendar-day initial daily window; durable exact shared markers; compact numeric axes; readable interactive spaghetti endpoint tags.
REFERENCE FOR LATEST STATE: process/features/charting-indicators/active/screener-equities-comparison_27-11-26/screener-equities-comparison_PLAN_27-11-26.md and its cycle001 validation report/results.tsv.
AUTONOMY RULES: This stored block does not activate a run. After explicit EXECUTE approval, use the selected plan and bounded ownership; fix only in-scope failures, preserve owner work and require independent EVL/review.
HARD STOPS: No source/build before ENTER EXECUTE MODE; no live provider or real deployment/device mutation without separate explicit point-of-risk approval; no main push,secret disclosure,data deletion,scope reduction,fake evidence or unready finalization.
NEXT PHASE: EXECUTE, awaiting the owner's explicit command.
CONTRACT SUMMARY: Plan Gate PASS after accepted P01–P18 and two independent closure reviews. Run exact A/M/W/T/B1/B2/H and Agent-Probe/authorized Hybrid gates from Validate Contract; no application or live pass exists yet.
EXECUTE START COMMAND: ENTER EXECUTE MODE
```
