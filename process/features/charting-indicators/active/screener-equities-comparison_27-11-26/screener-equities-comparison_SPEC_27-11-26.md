---
name: spec:screener-equities-comparison
description: "User-facing requirements for denser Screener and Equities comparison charts, Hyperliquid-primary equities, shared time markers, compact axes, and identifiable spaghetti lines."
date: 27-11-26
feature: charting-indicators
metadata:
  node_type: memory
  type: spec
---

# Screener and Equities Comparison Charts - SPEC

Status: requirements drafted for owner review. The owner authorized this SPEC, not source implementation.

## Summary

Make Screener and Equities faster to compare visually: give price plots more of each card, hide rearrangement controls until needed, start on 4H, reduce daily-chart clutter, replace long freshness captions with small status indicators, and abbreviate numeric axes. Prefer Hyperliquid for equity charts, with honest source and timeframe limits when a fallback is needed. Let the user place persistent time markers across charts, and identify each spaghetti line with a clear right-edge ticker tag and matching hover highlight.

## User Stories / Jobs To Be Done

- As the user, I want equity charts on the same intervals as crypto, so I can compare price structure without switching tools.
- As the user, I want cash-market opening and closing times marked on intraday equity charts, so I can distinguish the regular stock session from surrounding perpetual trading.
- As the user, I want fallback coverage to be explicit, so I never mistake daily prices for a 4H chart.
- As the user, I want larger plots in a dense comparison grid, so I can scan many charts without card controls taking most of the space.
- As the user, I want the page to start on 4H and clearly show the current interval, so the view is predictable.
- As the user, I want rearrangement controls only when I choose Regroup, so normal viewing is uncluttered.
- As the user, I want a compact data-health indicator next to each ticker, so I can recognize stale or missing data without reading repeated paragraphs.
- As the user, I want a shorter initial daily view while keeping older history accessible, so recent structure is readable without losing context or changing indicators.
- As the user, I want a time marker added from one chart to remain on all relevant charts until I remove it, so I can compare reactions to the same event.
- As the user, I want abbreviated numeric axes, so large prices take less space without losing useful precision.
- As the user, I want every spaghetti line named at its right end and highlighted when I point at its line or tag, so I can identify overlapping series quickly.

## What The User Wants (Behavioral Outcomes)

1. **Shared page scope.** The card, controls, daily-view, freshness, axis and annotation improvements apply to both Screener and Equities. Right-edge line identification applies to both spaghetti charts. Unrelated site pages are unchanged.
2. **Hyperliquid-primary equities.** A listed, usable Hyperliquid equity market is the preferred price source for 15m, 1H, 4H, 1D and 1W. Its charts are identified as equity perpetuals, not cash-stock trades. The price view retains the actual perpetual trading history, including available out-of-session and weekend bars. Regular-market session lines annotate this history; they do not remove it.
3. **Honest fallback.** If Hyperliquid cannot serve a ticker, the existing secondary feed, or an existing explicitly identified reconstructed series where applicable, can serve its supported intervals. Only genuinely supported intervals are offered for that ticker. Daily bars are not relabelled, repeated or interpolated into intraday prices. A single continuous chart never silently combines cash-stock, perpetual and reconstructed prices.
4. **Consistent comparison intervals.** Confirmed by the owner: if an equity has only daily/weekly fallback data while the board is on 4H, its card says that 4H is unavailable and offers actions to switch the entire board to a supported interval. It does not silently display a daily chart beside 4H charts. Other usable 4H charts remain visible until the user changes the board interval.
5. **Cash-session boundaries.** Confirmed by the owner: automatic market-open and market-close lines appear on 15m, 1H and 4H equity charts only. They identify the underlying cash-market session, not a closure of the perpetual market. The session schedule accounts for daylight saving, exchange holidays and early closes; non-equity instruments do not receive invented stock-session boundaries.
6. **Plot-first cards.** More of each card is devoted to the plot on every interval. Reduce unnecessary internal whitespace and oversized axis margins, while keeping labels legible and unclipped. Preserve a dense, aligned comparison grid rather than replacing it with one large chart or making cards arbitrarily taller.
7. **4H entry and obvious selection.** Each new Screener entry starts on 4H. Equities starts on 4H wherever the available sources support it; a fallback-only board with no 4H coverage starts on an explicitly selected supported interval. The selected control is visibly distinct, including in both existing themes, and always matches the plotted interval. Refreshes and opening/closing a drill-down do not silently change the board interval.
8. **Regroup mode.** Normal viewing starts with editing mode off. A page-level Regroup control reveals the group and card editing controls, including rename, reorder/move, group selection, group sorting and removal. Leaving the mode hides them again without undoing saved edits. Adding symbols/groups remains available through this editing mode; existing empty-board onboarding remains usable. Opening a chart and ordinary chart interaction do not require Regroup mode.
9. **Compact freshness.** Replace each card's long last-bar paragraph with a small indicator beside its ticker. Green means usable, current data; yellow means usable data that is stale or has incomplete coverage; red means no usable chart data. A normally forming candle is not, by itself, a stale-data warning. A closed cash market is not, by itself, a stale-feed warning. Hover, keyboard focus or tap exposes a plain-language status and relevant source/time detail. Color is not the only accessible description. Existing missing-history and unavailable-data explanations remain discoverable and are not suppressed.
10. **Cleaner daily view.** Confirmed by the owner: daily charts initially show the most recent 180 calendar days, using a common comparison window rather than stretching each ticker's entire lifetime across a small plot. This is a display window, not a retention change or a new calculation period. Older history stays accessible by zooming/panning. Short-history instruments remain visibly short; no missing prices are manufactured.
11. **Shared user time markers.** From a chart, the user can add a vertical line for a specified date and time. The input clearly identifies its time zone and resolves to one exact instant; it does not snap to the nearest candle. The line appears at that instant on all time-based charts in Screener and Equities when the instant is inside their visible range, including overview, drill-down and spaghetti views. Existing BTC-leg and RSI time-based views within those pages receive the same user marker without changing their existing calculations or annotations.
12. **Marker lifetime.** User markers are shared across the two pages and survive navigation, refresh, application restart and use from another browser/device accessing the same personal site. Changing interval, hiding a spaghetti line, removing a symbol or panning a marker out of view does not delete it. Only an explicit user removal deletes the selected marker across the charts. Failed saving/removal is reported rather than appearing permanently successful.
13. **Compact numeric axes.** Numeric axis ticks use readable abbreviations, for example 1,000 becomes 1k, 1,500 becomes 1.5k and 1,000,000 becomes 1M. Preserve negative signs, units such as percentages, and useful small-price precision. Date/time axes remain date/time labels rather than abbreviated epoch numbers. This applies to the chart surfaces in these two pages, not an unrelated site-wide number-format redesign.
14. **Right-edge spaghetti tags.** Each visible spaghetti line has a readable ticker tag on the right side, associated with its visible endpoint using matching styling and a connector when needed. Include visible reference lines as well as coins/tickers. Separate crowded tags so none overlap, clip or become ambiguous at the supported maximum line count. Do not extend a stale or short series with fabricated price points just to reach its tag. Hidden or unavailable series have no endpoint tag; their existing visibility controls or unavailable explanation remain available.
15. **Spaghetti hover/focus identification.** Hovering a line or its ticker tag emphasizes the matching line and tag while dimming unrelated series. Leaving the target restores the normal view. Keyboard focus provides equivalent identification; touch has an explicit equivalent. Highlighting never changes saved line visibility, the chart interval or its price data. Tags remain associated with the correct series after zoom, pan, resize, hide/show and live refresh.

## Flow / State Diagram

```mermaid
flowchart TD
    Entry[Open Screener or Equities] --> Interval[4H where supported; active selector visible]
    Interval --> Coverage{Ticker supports selected interval?}
    Coverage -->|Yes| View[Dense price-first cards]
    Coverage -->|No| Unavailable[Explain unsupported interval; offer supported board intervals]
    Unavailable -->|User selects interval| Interval
    View --> Edit[Regroup on: show editing controls]
    Edit -->|Regroup off| View
    View --> Mark[Add marker at an explicit date, time and zone]
    Mark --> Shared[Same instant across both pages; retained until explicit removal]
    View --> Hover[Hover or focus spaghetti line or right-edge ticker]
    Hover --> Identify[Emphasize that line and tag; dim others]
    Identify -->|Pointer or focus leaves| View
```

## Acceptance Criteria (Testable Outcomes)

- AC1: An equity served by Hyperliquid can display actual 15m, 1H, 4H, 1D and 1W data with the correct interval identified. It remains usable without a secondary-provider key. Available out-of-session/weekend perpetual bars are retained and are not represented as cash-market trades.
  proven by: equity-primary-five-intervals-and-weekend-history integration scenario, including secondary-key-absent and fresh-data browser cases
  strategy: Fully-Automated
- AC2: When an equity switches to a daily/weekly-only fallback, no intraday option is offered for that ticker and its 4H card explicitly reports the unsupported interval. Selecting its available daily/weekly action changes the whole board; no mixed 4H/1D comparison or fabricated intraday prices appear. A fallback-only board starts on a visibly selected supported interval.
  proven by: mixed-source-fallback-capabilities browser scenario with provider loss, supported-board switch and provider recovery
  strategy: Fully-Automated
- AC3: Source identity and data meaning stay accurate through primary/fallback/recovery transitions. Cash-stock, perpetual and reconstructed series are never silently spliced, and the source explanation agrees with the chart actually displayed.
  proven by: source-transition-isolation integration scenario and rendered-source-identity browser scenario
  strategy: Fully-Automated
- AC4: Automatic opening/closing lines occur at the real underlying cash-session instants on 15m, 1H and 4H equity charts, including DST transition weeks, holidays and early-close sessions. Daily/weekly charts have no automatic session lines, and instruments without an applicable stock session have no invented ones.
  proven by: session-boundary-calendar integration scenarios and intraday-boundaries-versus-daily browser scenario
  strategy: Fully-Automated
- AC5: Every selectable interval uses the available card plot area without oversized empty gutters or clipped axes. Cards remain aligned and usable at narrow, tablet and desktop widths in both themes.
  proven by: real-chart-card-geometry browser scenarios at 375, 768 and 1568 pixels, covering all five intervals, long/compact ticks and short histories
  strategy: Fully-Automated
- AC6: A fresh Screener entry starts on 4H and the active interval is visually and accessibly distinct. Equities follows the supported-entry rule. Interval changes, live refresh and drill-down return keep controls and plotted data consistent.
  proven by: entry-selection-and-refresh-consistency browser scenarios for crypto, Hyperliquid equities and fallback-only equities
  strategy: Fully-Automated
- AC7: With Regroup off, group/card mutation controls are absent from normal viewing and keyboard navigation. With it on, existing add, rename, sort, move, remove and group-edit operations work and persist; turning it off preserves edits. Empty-board onboarding remains possible.
  proven by: regroup-mode-and-persistent-layout browser scenarios, including empty layout, cancelled removal and failed save
  strategy: Fully-Automated
- AC8: A compact indicator next to each ticker exposes current, stale/incomplete and unavailable states without the repeated last-bar paragraph. Forming candles and closed cash sessions are not incorrectly marked stale. Source/time explanations are available by hover, focus and touch, and existing gap/error disclosures remain available.
  proven by: compact-freshness-state-and-accessibility scenarios with real-time, delayed, insufficient, missing, forming, market-closed and gap fixtures
  strategy: Fully-Automated
- AC9: On daily entry, the visible comparison window is the latest 180 calendar days for both pages. Older data can be viewed again. RSI, moving-average values, stored history and missing-history disclosures are unchanged by the display window.
  proven by: daily-window-versus-full-history browser scenario plus unchanged-indicator-value integration scenario
  strategy: Fully-Automated
- AC10: A user can add a marker for an exact date/time from a chart with an explicit time-zone interpretation. The marker stays at the same instant across intervals, gaps and both pages' time-based charts; DST-ambiguous or nonexistent local times are resolved explicitly or rejected rather than guessed.
  proven by: exact-instant-marker browser scenarios including between-candle, missing-day and DST input cases
  strategy: Fully-Automated
- AC11: Multiple user markers remain after reload, navigation, application restart and access through a second browser context. Panning out of view, hiding a line or changing the symbol list does not remove them. Explicit removal of one marker removes only that marker everywhere; save/remove failures are visible.
  proven by: cross-page-cross-context-marker-persistence integration/browser scenario with restart, targeted removal and failed-write cases
  strategy: Fully-Automated
- AC12: Numeric axes display compact k/M/B values where appropriate, preserve signs and percentage units, and retain enough small-price precision to distinguish adjacent ticks. Crossing abbreviation boundaries does not produce duplicate indistinguishable labels. Time axes continue to show readable dates/times.
  proven by: compact-axis-boundary-and-small-price scenarios and rendered-axis browser scenario for price and percentage charts
  strategy: Fully-Automated
- AC13: Every visible spaghetti line, including visible references, has exactly one correctly associated right-edge ticker tag. Hidden/unavailable lines do not receive one. A short/stale line's tag remains connected to its real visible endpoint without invented data.
  proven by: endpoint-tag-series-identity browser scenarios for crypto/equity, reference, hidden, unavailable, short and stale lines
  strategy: Fully-Automated
- AC14: Spaghetti tags stay readable, non-overlapping and inside the chart surface with the maximum supported number of visible series, including coincident endpoints, long tickers and narrow screens. Tags update correctly after resize, zoom, pan and refresh.
  proven by: endpoint-tag-collision-and-viewport browser scenarios with 30 instruments and applicable reference lines at narrow/tablet/desktop widths
  strategy: Fully-Automated
- AC15: Hovering either a spaghetti line or its right-edge tag highlights the same series and dims the others; leaving restores normal styling. Keyboard/touch equivalents work, and highlight interactions do not toggle saved visibility or alter data.
  proven by: real-rendered-spaghetti-hover-focus-touch browser scenarios, including crossing/overlapping lines and hide/show during refresh
  strategy: Fully-Automated
- AC16: User markers, compact axes and endpoint identification do not break the existing linked small-chart zoom, independent spaghetti navigation, RSI/price alignment, visibility persistence, or existing BTC-leg/signal overlays.
  proven by: combined-chart-interaction browser scenario using the existing seeded Screener/Equities flows
  strategy: Fully-Automated

## Out Of Scope

- Trading, orders, financial recommendations, new market signals or changes to existing indicator/return formulas.
- A new market-data vendor, paid feed, expanded instrument universe or new exchange-listing policy.
- Automatic/manual history backfill, deleting old daily prices, smoothing away real price movement, inventing bars, or hiding known data gaps.
- Per-card interval overrides that silently create mixed-interval comparisons.
- Automatic session lines on daily/weekly charts; the owner selected intraday only.
- A site-wide visual rebrand, navigation redesign, unrelated pages, or redesigning the existing BTC-leg/signal feature.
- Choosing storage schemas, chart libraries or implementation steps in this requirements document.

## Constraints

- Owner-confirmed choices: consistent board intervals during fallback; automatic cash-session lines on intraday only; a 180-calendar-day initial daily window; SPEC drafting only at this stage.
- Preserve a personal, dense comparison dashboard. Larger usable plots must come from reclaimed card space and efficient axes, not replacing the multi-chart overview.
- Status colors describe data quality only, never bullish/bearish price direction. Detailed status must be accessible without color vision or a mouse.
- The displayed source, interval, time-zone interpretation, price meaning and unavailable state must be honest. Fallback coverage must not be overstated.
- Hyperliquid availability is limited to listed markets and returned history. Documentation supports the requested intervals and limits retrieval to the most recent 5,000 candles; this is not a promise of a complete requested history for every ticker.
- Cash-session schedules and perpetual trading hours are different concepts. Stock-exchange closures must not suppress usable perpetual prices or automatically classify a continuously traded feed as fresh.
- All indicators/statistics remain calculated by the backend; presentation changes must not introduce a second numerical implementation or reduce calculation warm-up history.
- Preserve the existing symbol caps, group order/visibility persistence, cache isolation, source caveats and genuine data-gap disclosures. No credentials or personal data belong in artifacts/tests.
- Tests use isolated local data and must not make live provider calls. Real rendered chart geometry and interactions require browser-level verification; component mocks alone do not establish them.
- This SPEC changes no source, existing process/context file, user data, running service, deployment or unrelated worktree. A later validated plan and explicit ENTER EXECUTE MODE are still required for implementation.

## Open Questions

None for product intent. The owner resolved fallback comparison behavior, session-line density and daily-window length in the clarification form. Engineering choices and live-provider feasibility evidence belong to the subsequent design/validation phases; no unperformed probe is claimed here.

## Background / Research Findings

### Evidence and existing scope

- Research base: branch `claude/w8d3-local-x-config`, HEAD `2df12546ed6f6fc724ea02048c7a85e331a9efb8`. The checkout has unrelated owner changes. No source edits, builds, tests, provider queries or deployment actions were performed for this SPEC.
- The owner supplied a screenshot of dense card rows and explicitly added compact axis numbers, then right-edge spaghetti ticker tags with hover identification. All additions are included above.
- Existing equities plan `process/general-plans/active/screener-batch5-equities_12-10-26/screener-batch5-equities_PLAN_12-10-26.md` is marked executed/accepted with known gaps and intentionally excluded intraday. This new request supersedes its daily/weekly-only product boundary, not its unrelated tasks. The active BTC momentum SPEC is separate and its calculation/visual semantics are not redesigned here.
- `web/components/equities/EquitiesScreener.tsx:31-45` reuses `ScreenerBoard`; shared card improvements can cover both pages without a second UI convention. Its current private-use/source note names only London Strategic Edge and must not become misleading after source priority changes.
- `api/data/equities_fallback.py:135-156` currently selects fresh London Strategic Edge data before Hyperliquid; `:65-79` fetches only daily Hyperliquid bars, removes non-NYSE dates, and derives weekly bars. Source caches are already separate. The current behavior does not establish intraday equity support.
- `api/routers/equities.py:31,84-106` and `web/lib/screener-variant.ts:39-48` restrict equities to 1D/1W. `api/data/equities_calendar.py:16-17,44-47,104-115` explicitly lacks early-close support and schedules around a fixed regular close. The existing refresh path is not proof of a live intraday feed.
- `web/components/chart/MiniChart.tsx:36-49` uses a 120px default; `web/islands/simple-lines.svelte:64-66,402-405` reserves a 52px left gutter. `api/analytics/screener_board.py:187-206` sends the full display history rather than a daily viewport. This supports reclaiming space and shortening the visible daily window, not deleting/backfilling history.
- `web/lib/screener-variant.ts:24-28` starts crypto on 1D. The selector already carries `aria-pressed` (`ScreenerBoard.tsx:419-429`) and selected CSS exists (`globals.css:810-813`); the owner's reported lack of a clear highlight calls for stronger visible distinction, not merely adding semantic state.
- `web/islands/simple-lines.svelte:193-210,379-380` already places timestamp markers fractionally on the time axis and clips them to the visible range. This does not provide user creation, shared lifetime or persistence.
- `web/components/screener/SpaghettiChart.tsx:85-94,122-145` uses the same chart on both pages, enables nearest-line hover, and provides a separate legend but no endpoint tags. The island currently increases hovered stroke width (`simple-lines.svelte:296-300,413-419`); it does not establish tag hover, dimming, collision avoidance or keyboard/touch identification.

### Library/API findings

- [Hyperliquid Info endpoint, Candle snapshot](https://hyperliquid.gitbook.io/Hyperliquid-docs/for-developers/api/info-endpoint.md): requested intervals are documented; only the most recent 5,000 candles are available; HIP-3 coin identifiers require their deployment prefix. Actual XYZ intraday retrieval through the installed adapter remains unprobed and needs evidence before source execution is approved.
- [Hyperliquid HIP-3](https://hyperliquid.gitbook.io/Hyperliquid-docs/hyperliquid-improvement-proposals-hips/hip-3-builder-deployed-perpetuals.md): builder-deployed instruments are perpetual markets, with deployment-specific oracle/contract definitions.
- [trade[XYZ] US stocks](https://docs.trade.xyz/perpetuals/markets/stocks/us/): regular and extended external stock-pricing sessions vary by instrument; a cash-session marker must not be described as closing the perpetual market.
- [NYSE hours and calendar](https://www.nyse.com/trade/hours-calendars): core stock hours are 09:30-16:00 ET, with listed exceptions including a 13:00 ET close on the day after Thanksgiving. A fixed 16:00 ET marker is insufficient.

### Test gap analysis and scenario inventory

Test context loaded: `process/context/tests/all-tests.md`, its operating-instructions route, existing equity data/calendar tests and chart/variant/spaghetti component tests. Runners are pytest, Vitest and Playwright. The current component tests frequently mock the island; they do not prove actual line/tag geometry or pointer targeting. The discovered plan validator validates PLAN artifacts, not SPECs; it must not be used to claim implementation validation here.

| Strategy | Required scenario families grounded in the researched surfaces | Limit |
|---|---|---|
| Fully-Automated | Primary/fallback source isolation and per-ticker interval coverage; no-secondary-key case; 24/7 versus cash-session behavior; holiday/DST/early-close instants; selector consistency; Regroup persistence/errors; freshness and gap states; 180-day viewport with unchanged calculations; exact marker creation, shared persistence, restart/removal failures; numeric abbreviation boundaries; right-edge tag identity/collisions; real line/tag hover/focus/touch; existing interaction regressions | Use real isolated cache/API boundaries and rendered islands where relevant, not forwarding-only mocks. Scenario names under AC1-AC16 must become concrete plan gates. |
| Hybrid | Controlled read-only check of one actually listed XYZ equity's five intervals, identifiers, timestamps and refresh behavior; actual personal-site access from a second device/browser after restart | Requires the running personal site and explicitly authorized provider access. Documentation and mocked responses do not prove live reachability or current listings. No live provider calls belong in tests. |
| Agent-Probe | Inspect dense overview and crowded spaghetti endpoint tags at narrow/tablet/desktop sizes in Paper and Dusk; judge whether structure is quick to compare and highlighted identity is unambiguous | Human-readable visual quality supplements, not replaces, automated geometry and interaction assertions. |

Uncovered new behavior: intraday equity capabilities/refresh, correct session boundaries, compact indicator interaction, persistent user markers, the daily initial viewport, compact axis boundaries, endpoint-tag layout and linked hover identification. Existing tests for old last-bar wording and incidental daily-only defaults must not be re-pinned as new behavior tests; retain coverage of real availability, values and transitions instead.

Infra improvement suggestions within later implementation scope: extend the existing isolated equity/Screener browser seed data with mixed-source, early-close, stale/short-history and crowded-line fixtures; use the actual built chart island in browser gates; exercise marker persistence across two browser contexts and a restarted test service. These are coverage needs, not authorization to build a separate testing platform. No behavior is accepted as a known gap in this SPEC.

Scenario review covers input extremes (zero, negative and sub-unit ticks, invalid/ambiguous dates), timing (refresh while hovering/editing, pending saves), scale (empty board through maximum lines), state transitions (fallback/recovery, edit/view, add/remove), environment (themes, mobile, keyboard/touch, DST), error cascades (provider/read/save failures), data integrity (source separation and exact marker instants), and integration (API/cache/rendered island). Multiple user roles, auth/billing changes, and public-data distribution are outside this personal-site request.
