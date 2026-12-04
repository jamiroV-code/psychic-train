---
name: spec:screener-equities-polish
description: "User-facing polish requirements for Screener and Equities: clean card headers and icon drill-down, crisp high-contrast charts with dark Dusk plots, single global time-marker control with interactive Enter-locked line placement, weekly own-history framing, centered modal drill-down, functional Full history, spaghetti percentage tags, always-visible sort with streamlined Regroup, BTC legs removal on Screener, accurate crypto freshness/source reporting, and Equities parity without cash-session lines."
date: 02-12-26
feature: charting-indicators
metadata:
  node_type: memory
  type: spec
---

# Screener & Equities UI, Chart Clarity, Interactive Time Markers, and Freshness Polish — SPEC

Status: requirements drafted for owner review. Follow-up polish pass building on `screener-equities-comparison` (`27-11-26`). No source implementation is authorized by this document.

## Summary

Make the Screener and Equities boards noticeably cleaner, sharper, and faster to scan and compare. Card headers stay neatly aligned with an icon-only drill-down button that opens a centered popup right over the user's current view; mini-charts render crisp, high-contrast lines (with dark plot backgrounds and bright lines in Dusk mode); one global time-marker control replaces scattered per-card buttons and adds a movable vertical guide line that locks across every chart on `Enter`; weekly charts fill each card with that asset's own history; `Full history` works predictably whenever a view is zoomed or windowed; spaghetti right-rail tags show `%` change cleanly without redundant `"reference"` labels; per-group sorting stays visible by default while Regroup becomes uncluttered; the temporary BTC legs section is removed from Screener; fresh crypto coins report accurate green health and source details; and Equities shares every applicable improvement while dropping distracting cash-session vertical lines.

## User Stories / Jobs To Be Done

- As the user, I want every card header neatly aligned with a clean drill-down icon instead of wrapping text buttons, so scanning a full grid feels calm and consistent at any screen size.
- As the user, I want crisp, high-contrast price lines (with dark plot backgrounds and bright lines in Dusk mode), so mini-charts never look foggy or washed out.
- As the user, I want one global time-marker control for the whole board instead of repeated per-card buttons and a duplicate top-left counter, so I can mark shared events without visual clutter.
- As the user, I want to either move a vertical line directly across charts and press `Enter` to lock it immediately, or open a date/time popup for exact timestamps and labels, so comparing a reaction across assets is effortless.
- As the user, I want weekly (`1W`) cards to display each asset's own full available weekly history without blank leading space, while shorter timeframes keep aligned comparison framing, so newer assets remain readable on weekly views.
- As the user, I want clicking a card's drill-down icon to open a centered popup over my current scroll position, so I do not lose my place by scrolling to the bottom of the page.
- As the user, I want `Full history` to visibly appear and work whenever a view is windowed or zoomed (including unlinked weekly cards), so the button always behaves clearly and never feels broken.
- As the user, I want each spaghetti ticker tag to show its `%` change for the visible window and drop the word `"reference"` from `BTC` and `HYPE`, so I can read relative performance at a glance without visual noise.
- As the user, I want per-group sorting (`name`, `% change`, `RSI`) visible by default and an uncluttered Regroup experience, so routine sorting takes one click and organizing groups never floods the screen with inline buttons.
- As the user, I want the BTC legs section and its linked chart/markers removed from Screener for now, so the board stays focused on data that currently helps my workflow.
- As the user, I want fresh crypto coins on Screener to display a green current indicator with their real source (such as `hyperliquid`, continuous crypto perpetual) rather than an amber `"Source: unknown"` warning or equities-only wording, so I can trust data health at a glance.
- As the user, I want cash-session opening and closing vertical lines removed from Equities charts while receiving all the same layout, clarity, marker, drill-down, sort, and Regroup upgrades as Screener, so both boards feel unified and uncluttered.

## What The User Wants (Behavioral Outcomes)

1. **Clean, aligned card headers and icon drill-down.** On both Screener and Equities, each card header lays out the ticker, freshness dot, price/change readout, and drill-down control cleanly without awkward line breaks, overlap, or clipping across mobile, tablet, and desktop widths. The `"Drill down"` text label is replaced by a clean icon symbol that still carries an accessible label and tooltip.
2. **Crisp, high-contrast charts (dark Dusk plots scoped to these two boards).** Mini-charts and comparison charts render sharp, non-blurry lines with strong contrast against their backgrounds in both Paper and Dusk themes. In Dusk mode on Screener and Equities only, chart plot areas use dark backgrounds paired with bright, high-contrast lines. Paper mode stays crisp and legible. Other pages on the site remain unchanged.
3. **One global time-marker control.** Remove the `+ Time marker` button from every individual chart box and remove the separate top-left `Time markers (N)` status button. Provide a single global time-marker control for the whole board so all marker creation, viewing, and removal live in one predictable place. If loading saved markers fails, a clear error notice and recovery action remain visible.
4. **Exact date/time popup plus interactive movable vertical line locked with `Enter`.** From the global time-marker control, the user retains the detailed date/time popup to enter an exact timestamp, optional label, and manage or delete existing markers. In addition, the user can arm an interactive line-placement mode: moving across charts smoothly sweeps a vertical guide line paired with a live Brussels-time readout, pressing `Enter` immediately saves and fixates that timestamp as a global marker across all charts (with no extra confirmation popup), and pressing `Escape` cancels without saving. When placement mode is not armed, normal keyboard navigation, form inputs, open popups, and chart pan/zoom behave normally without interference. Saved markers remain shared across Screener and Equities and persist across reloads, restarts, and other devices.
5. **Weekly (`1W`) own-history framing.** On the weekly (`1W`) timeframe only, each card displays its own full available weekly history so shorter-history assets fill their chart box rather than showing empty leading space matched to older assets. On `15m`, `1H`, `4H`, and `1D`, the existing aligned comparison framing stays intact.
6. **Centered modal drill-down.** Clicking a card's drill-down icon opens the detailed price and RSI view as a centered popup over the user's current scroll viewport rather than appending it at the bottom of the page. Closing via the Close button, pressing `Escape`, or clicking the dimmed backdrop dismisses the popup, keeps the user's scroll position, and restores focus to the triggering card control.
7. **Self-evident, genuinely functional `Full history` control.** The `Full history` control is clearly available whenever the displayed view is narrower than full available history — such as the default 180-calendar-day daily view or after zooming into any chart (including unlinked weekly cards). It shows a clear active/reset state and always produces a visible transition when clicked, never sitting visibly enabled yet inert.
8. **Spaghetti right-rail `%` tags without `"reference"`.** On both Screener and Equities spaghetti charts, each visible ticker tag on the right rail displays its `%` change matching the currently visible chart window, formatted so numbers never wrap mid-value on narrow mobile screens. `BTC` and `HYPE` labels drop the word `"reference"` while retaining their distinct thicker visual reference styling and visibility toggles.
9. **Always-visible per-group sort and clean Regroup.** Compact sort controls (`name`, `% change`, `RSI`) appear by default on every group header on both Screener and Equities without opening Regroup, and sorting persists the group's chosen order. Opening `Regroup` presents a clean, uncluttered interface that removes the wall of per-group and per-card inline buttons while keeping full management of symbols and groups (add symbol, remove symbol, create/rename/reorder/delete group, move asset between groups, and reorder assets).
10. **BTC legs removed from Screener.** The BTC legs section — including its linked BTC chart, buy/sell leg markers, and leg estimates — is removed from the Screener view for now so the board stays focused on the user's active workflow.
11. **Accurate crypto freshness and source reporting.** Fresh Hyperliquid crypto coins show a green (`current`) freshness dot and identify their source accurately (`hyperliquid`, continuous crypto perpetual), matching healthy fallback spot coins like `PEARL` (`bigone`, spot, green), instead of showing an amber warning dot with `"Source: unknown"` or `"quality unknown"`. Aged cached crypto data reports a stale status cleanly without falsely claiming the source is unavailable, and crypto perpetual explanations never include equities-only `"not cash-stock trades"` wording.
12. **Equities parity without cash-session lines.** Automatic cash-session opening and closing vertical lines are removed from Equities charts across all intervals. Existing date-only daily/weekly gain tooltips and source-health disclosures remain intact, and every applicable improvement above (outcomes 1 through 9) works consistently on Equities.

## Flow / State Diagram

### 1. Global Time-Marker Control & Interactive Line Placement

```text
[Board Viewing (Screener or Equities)]
        |
        +--> [Marker Load Fails] --> [Inline Error Banner + Retry] --> (retries load)
        |
        +--> [Click Single Global Time-Marker Control]
                    |
                    +--> [Exact Date/Time Popup]
                    |       |
                    |       +--> Enter timestamp + optional label --> [Save] --> [Marker on All Charts (Both Pages)]
                    |       +--> Select existing marker --> [Remove] ----------> [Removed Across All Charts]
                    |       +--> [Close / Esc] --------------------------------> [Back to Board Viewing]
                    |
                    +--> [Arm Interactive Line Placement]
                            |
                            v
                    [Sweep Vertical Guide Across Charts]
                    (Live Brussels-time readout follows pointer)
                            |
                            +--> Press [Enter] ---> [Immediate Save (No Modal)] --> [Marker Locked on All Charts]
                            |                                                           |
                            |                                                           v
                            |                                               [Exit Placement Mode -> Normal Viewing]
                            |
                            +--> Press [Escape] --> [Discard Guide] --------------> [Exit Placement Mode -> Normal Viewing]
```

### 2. Card Scanning, Framing, Centered Drill-Down, Sort & Streamlined Regroup

```text
[Board Loaded (4H default)]
  |
  +--> [Card Header: Ticker | Freshness Dot | Price & % | Icon Drill-Down]
  |       |
  |       +--> Hover/Tap Dot -----> [Accurate Source & Freshness Detail (Green/Amber/Red)]
  |       +--> Click Icon --------> [Centered Modal Over Current Scroll Viewport]
  |                                    |
  |                                    +--> [Close / Esc / Backdrop] --> [Restore Focus & Scroll]
  |
  +--> [Timeframe Selection]
  |       |
  |       +--> 15m / 1H / 4H / 1D --> [Aligned Comparison Framing]
  |       |       (1D starts on 180-day window -> "Full history" active & functional)
  |       |
  |       +--> 1W ------------------> [Each Card Uses Own Full Weekly History (No Blank Lead)]
  |               (Zooming any card enables "Full history" reset clearly)
  |
  +--> [Always-Visible Per-Group Sort: Name | % Change | RSI] --> [Immediate Reorder + Persist]
  |
  +--> [Click Regroup] --> [Clean, Uncluttered Group & Asset Manager]
                              (Add/Remove Asset, Create/Rename/Reorder/Delete Group, Move/Reorder Assets)
                              |
                              +--> [Done / Exit Regroup] --> [Saved Layout Persists, Controls Hidden]
```

## Acceptance Criteria (Testable Outcomes)

- AC1: Every card header on Screener and Equities aligns the ticker, freshness dot, price/change values, and icon-only drill-down button cleanly without wrapping glitches, overlap, or clipping across mobile, tablet, and desktop widths; the drill-down button displays an icon with an accessible name and no `"Drill down"` text.
  proven by: card-header-alignment-and-icon-drilldown browser scenario at 375, 768, and 1568 pixels on both Screener and Equities
  strategy: Fully-Automated

- AC2: Charts on Screener and Equities render crisp, non-blurry price lines with strong contrast (meeting at least 3:1 contrast for chart strokes and readable text contrast) in both Paper and Dusk themes; in Dusk mode, Screener and Equities plot surfaces use dark backgrounds with bright high-contrast lines while unrelated site pages remain visually unchanged.
  proven by: chart-contrast-and-theme-scope browser scenario verifying stroke/text contrast ratios in Paper and Dusk on Screener, Equities, and an unrelated page
  strategy: Fully-Automated

- AC3: Individual chart cards have no `+ Time marker` button and the separate top-left `Time markers (N)` status button is removed; one global time-marker control serves the whole board, and a marker load failure still shows a clear error state with a working recovery action.
  proven by: global-time-marker-control-and-error-recovery browser scenario covering normal load, global control access, and simulated marker-load failure recovery
  strategy: Fully-Automated

- AC4: From the global time-marker control, opening the exact date/time popup lets the user enter a timestamp and optional label, save a marker, and remove existing markers; saved markers appear at that exact instant across all relevant charts on both Screener and Equities and survive reload and service restart.
  proven by: exact-time-marker-dialog-and-persistence integration and browser scenario across Screener and Equities
  strategy: Fully-Automated

- AC5: Arming interactive marker placement lets the user sweep a vertical guide line freely across charts while seeing a live Brussels-time readout; pressing `Enter` immediately saves and fixates that marker across all charts without a confirmation popup, and pressing `Escape` cancels placement without saving.
  proven by: interactive-marker-sweep-enter-and-escape browser scenario verifying pointer sweep, Brussels-time readout, immediate Enter save, cross-chart rendering, and Escape cancel
  strategy: Fully-Automated

- AC6: When interactive marker placement is not armed, pressing `Enter` or moving the pointer never creates stray markers and does not hijack keyboard navigation, text entry in inputs, open dialogs, or standard chart pan and zoom.
  proven by: marker-placement-keyboard-isolation browser scenario exercising unarmed Enter presses, form inputs, open modals, and chart pan/zoom
  strategy: Fully-Automated

- AC7: On the weekly (`1W`) timeframe on both Screener and Equities, each card frames its own full available weekly history with no leading blank space caused by older assets; on `15m`, `1H`, `4H`, and `1D`, aligned comparison framing is preserved.
  proven by: weekly-own-extent-versus-aligned-intervals browser scenario comparing shorter-history and longer-history assets across 1W and aligned timeframes
  strategy: Fully-Automated

- AC8: Clicking a card's drill-down icon opens the detailed chart and RSI popup centered over the user's current scroll viewport (not appended at the bottom of the page) on both Screener and Equities; closing via the Close button, `Escape`, or backdrop click dismisses it, preserves scroll position, and restores focus to the triggering control.
  proven by: centered-drilldown-modal-viewport-and-focus browser scenario run after scrolling down Screener and Equities
  strategy: Fully-Automated

- AC9: On both Screener and Equities, `Full history` appears and works whenever the current chart window is narrower than full history (including the default 180-calendar-day daily view and after zooming any chart, including unlinked weekly cards), displays a clear active/reset state, and never presents an enabled button that has no visible effect.
  proven by: full-history-control-state-and-zoom-reset browser scenario across daily default, zoomed aligned charts, and zoomed unlinked weekly cards
  strategy: Fully-Automated

- AC10: On both Screener and Equities spaghetti charts, each visible right-rail ticker tag displays its `%` change matching the currently visible window without mid-number wrapping at narrow mobile widths, and `BTC` and `HYPE` labels omit the word `"reference"` while retaining their distinct thicker reference styling and visibility toggles.
  proven by: spaghetti-percent-tags-and-reference-labels integration and browser scenario at 375, 768, and 1568 pixels verifying visible-window percentages, non-wrapping layout, and reference styling/toggles
  strategy: Fully-Automated

- AC11: Compact per-group sort controls (`name`, `% change`, `RSI`) are visible by default on each group header on Screener and Equities without entering Regroup; selecting a sort immediately reorders the group's cards and persists across page reloads.
  proven by: always-visible-group-sort-persistence browser scenario across Screener and Equities
  strategy: Fully-Automated

- AC12: Opening Regroup on Screener or Equities presents a clean, uncluttered layout-management experience without flooding every group header and card with dense rows of inline buttons, while keeping all group and asset actions working and persistent (add symbol, remove symbol, create/rename/reorder/delete group, move asset between groups, and reorder assets).
  proven by: streamlined-regroup-management-and-persistence browser scenario exercising every group and asset mutation and reload persistence
  strategy: Fully-Automated

- AC13: The Screener page no longer renders the BTC legs section, its linked BTC chart, buy/sell markers, or leg estimates, while all remaining Screener groups, cards, spaghetti chart, markers, and drill-down interactions continue working normally.
  proven by: screener-without-btc-legs browser scenario verifying complete absence of BTC leg UI and intact Screener functionality
  strategy: Fully-Automated

- AC14: Fresh Hyperliquid crypto coins show a green (`current`) freshness dot and report `hyperliquid` (continuous crypto perpetual) instead of an amber warning dot with `"Source: unknown"` or `"quality unknown"`, matching healthy fallback spot coins like `PEARL`; aged cached crypto data reports stale status cleanly without falsely claiming source unavailable; crypto perpetual status text never includes equities-only `"not cash-stock trades"` copy.
  proven by: crypto-freshness-source-identity-and-copy integration and browser scenario covering fresh Hyperliquid, fallback spot (`PEARL`), aged/stale cache, and missing-data fixtures
  strategy: Fully-Automated

- AC15: Equities charts display no cash-session opening or closing vertical lines on any interval (`15m`, `1H`, `4H`, `1D`, `1W`), preserve date-only daily/weekly gain tooltips and all source-health disclosures, and exhibit parity with Screener on all applicable improvements (AC1–AC12).
  proven by: equities-no-session-lines-and-parity browser scenario verifying absence of cash-session lines, intact tooltips/disclosures, and shared polish behavior
  strategy: Fully-Automated

- AC16: Across Screener and Equities in both Paper and Dusk themes at mobile, tablet, and desktop widths, mini-charts, spaghetti percentage rails, card headers, centered drill-down modals, and streamlined Regroup controls appear crisp, uncluttered, and easy to read at a glance.
  proven by: visual-clarity-screenshot-review probe inspecting rendered Paper and Dusk screenshots at 375, 768, and 1568 pixels
  strategy: Agent-Probe

- AC17: On the owner's personal PC using live market data, all 16 active watchlist coins report green (`current`) freshness with accurate source attribution when fresh, and markers or layout edits made on one device appear cleanly on a second personal device over the private network.
  proven by: live-watchlist-freshness-and-second-device-check runbook executed on the owner's PC and second device
  strategy: Hybrid

## Out Of Scope

- Redesigning or changing visual styling on unrelated pages outside Screener and Equities.
- Redesigning, re-implementing, or deleting the underlying BTC legs analysis engine or its dormant components (only removing it from the Screener page view for now; future revision is a separate effort).
- Adding new market-data providers, changing indicator formulas (such as RSI or `%` change math), or altering retention/backfill rules.
- Adding trading, order execution, bullish/bearish verdicts, ranking-as-advice, user accounts, authentication, or public deployment.
- Re-introducing automatic cash-session lines on Equities charts or adding a user toggle for them.
- Choosing chart styling implementations, component structures, CSS tokens, or code changes inside this requirements document.

## Constraints

- **Personal Tailscale plain-HTTP boundary:** The site runs on the owner's home PC over plain HTTP via Tailscale (`isSecureContext === false`), with no public URL, auth, or billing. Browser interactions must not rely on secure-context-only Web APIs (such as `crypto.randomUUID` or `navigator.clipboard`).
- **North Star invariants preserved:**
  - *Data, not verdicts:* no bullish/bearish labels, scores, or advice; freshness colors indicate data health only.
  - *Numbers are never silently wrong:* missing, stale, or unavailable states remain explicit; never fabricate bars or zero-fill gaps.
  - *Python computes everything:* spaghetti `%` change tags display authoritative values already computed by the backend without introducing JavaScript rebasing or duplicate return math.
  - *Free-tier adapter boundary and live-cache safety:* automated tests use isolated fixtures and never make live provider calls or touch live caches/watchlists.
- **North Star override to record:** Removing the BTC legs strip from `/screener` (item A.11) temporarily supersedes the `north-star.md` `/screener` description (`BTC leg strip on top`). Downstream `PLAN` / `UPDATE PROCESS` phases must record this user-approved override in `process/context/decisions.md` while keeping backend and dormant component code untouched for future revision.
- **Superseding prior SPEC (`27-11-26`) selectively:** This follow-up SPEC explicitly supersedes `screener-equities-comparison_SPEC_27-11-26.md` on four points: (1) removing cash-session open/close vertical lines from `/equities`, (2) making per-group sort always visible outside Regroup, (3) consolidating time-marker entry into one global control plus interactive `Enter`-locked line placement, and (4) removing the BTC legs strip from `/screener`. All other `27-11-26` invariants (4H entry, 180-day default daily window, Hyperliquid-primary equities with honest fallback, compact freshness indicator, abbreviated axes, right-edge spaghetti hover/focus/touch identification, and shared cross-page marker persistence) remain binding.
- **Owner-confirmed defaults:**
  - Dark plot backgrounds with bright high-contrast lines are scoped to `/screener` and `/equities` in Dusk mode only (Paper stays crisp; other pages untouched).
  - Interactive line placement saves immediately on `Enter` with no confirmation modal when armed, and cancels on `Escape`.
  - Always-visible sort uses compact per-group sort controls on each group header with persisted order.
  - `Full history` shows/enables cleanly whenever applicable (180-day daily default or any zoomed chart, including unlinked `1W` cards) with clear active/reset feedback.
- **Accessibility & responsiveness:** Status details remain accessible without color vision or a mouse; card headers, spaghetti rails, centered drill-down modal, and Regroup controls must remain usable across `375px`, `768px`, and `1568px` viewports.
- **Phase lock:** This SPEC modifies no source code, tests, plans, or existing context docs. Implementation requires subsequent INNOVATE, PLAN, VALIDATE, and explicit `ENTER EXECUTE MODE` approval.

## Open Questions

None. All four product-intent choices (Dusk dark-plot scope, immediate `Enter` save during interactive marker placement, `Full history` visibility/reset behavior, and per-group always-visible sort placement) were explicitly confirmed by the owner before SPEC finalization.

## Background / Research Findings

### Context & Target Checkout

- Target implementation checkout: `C:\Users\jamir\.omp\wt\comparison-live-20261128` on branch `claude/comparison-live-20261128` (HEAD `d9987338`).
- Builds directly on `process/features/charting-indicators/active/screener-equities-comparison_27-11-26/screener-equities-comparison_SPEC_27-11-26.md`.
- All 13 owner-requested items (`A.0`–`A.12` on `/screener` and `B.1` on `/equities`) plus the four confirmed defaults were gathered from direct owner feedback after reviewing the live comparison branch.

### Key Validated Findings Shaping Requirements

- **Card header & drill-down (`A.0`, `A.1`, `A.7`):** Wrapping `"Drill down"` text buttons crowd narrow card headers and push drill-down detail to the bottom of the page, forcing scroll loss. Replacing the text button with a labeled icon and presenting drill-down as a centered viewport modal resolves both scanning alignment and context preservation.
- **Chart clarity & Dusk contrast (`A.2`):** Mini-chart lines currently look foggy/low-contrast, especially in Dusk mode. Scoped high-contrast strokes and dark plot backgrounds on `/screener` and `/equities` in Dusk (with WCAG >= 3:1 graphical contrast checks in both Paper and Dusk) directly address legibility without causing regressions on unrelated pages.
- **Time-marker consolidation & interactive placement (`A.3`, `A.4`, `A.5`):** Repeating `+ Time marker` on every card alongside a separate `Time markers (N)` counter adds visual noise while the user's goal is cross-chart comparison of a shared timestamp. One global control plus an armed sweep-and-`Enter` placement mode (with live Brussels-time readout and strict keyboard isolation when unarmed) preserves exact timestamp entry/management while making visual alignment fast.
- **Weekly framing & `Full history` clarity (`A.6`, `A.8`):** Syncing `1W` cards to the oldest coin's start date leaves large blank leading gaps on newer assets. Unlinking `1W` to each asset's own full history (while keeping `15m`/`1H`/`4H`/`1D` aligned) eliminates empty space; making `Full history` react accurately to both the 180-day daily default and any zoomed card (including unlinked `1W` cards) prevents an inert button state.
- **Spaghetti right rail (`A.9`):** Displaying the visible-window `%` change beside each right-rail ticker tag—using already-computed backend `%` values with no client-side rebasing and no mid-number wrapping at `375px`—makes relative moves immediately readable; removing the word `"reference"` from `BTC`/`HYPE` reduces clutter while keeping their visual prominence.
- **Always-visible sort & cleaner Regroup (`A.10`):** Hiding routine sorting inside Regroup slowed down daily scanning, while Regroup itself surfaced 7–8 inline buttons per group header plus 3–4 inline buttons per card. Surfacing compact persisted sort controls on every group header and decluttering Regroup separates frequent viewing actions from occasional layout reorganization.
- **Temporary BTC legs removal (`A.11`):** The owner confirmed BTC legs currently provide no practical edge on `/screener` and will be revisited later; removing it from `/screener` UI while keeping backend and dormant component code untouched preserves future optionality and requires a `decisions.md` entry noting the temporary North Star override.
- **Crypto freshness & source metadata bug (`A.12`):** Fresh Hyperliquid crypto coins currently surface an amber warning dot with `"Source: unknown"` / `"quality unknown"` (while fallback coins like `PEARL` show green/`bigone`), and crypto perpetual status text risks leaking equities-only `"not cash-stock trades"` copy. Fixing freshness/source resolution must preserve clean stale-cache reporting without falsely reporting source-unavailable.
- **Equities session-line removal & parity (`B.1`):** Cash-session vertical lines on `/equities` proved visually noisy in live use; removing them while retaining date-only daily/weekly gain tooltips, source-health disclosures, and all shared `/screener` polish items (`A.0`–`A.10`) aligns both boards.

### Grounded Test Coverage & Verification Matrix

Grounded in `process/context/tests/all-tests.md` (pytest for `api/`, Vitest + `tsc` + island build for `web/`, and Playwright seeded-stack E2E with `SCREENER_REFRESH_WORKER=0` and isolated cache fixtures) plus Layer 1 test-coverage validation:

| Strategy | Grounded Verification Scope | Residual Justification |
|---|---|---|
| **Fully-Automated** | Automated Playwright E2E + pytest/Vitest unit & API gates covering AC1–AC15: 375/768/1568 header & rail overflow checks; WCAG text & stroke >= 3:1 contrast in Paper & Dusk; single global marker control + load-error recovery; exact dialog + pointer-sweep/`Enter`/`Escape` placement + unarmed keyboard isolation; `1W` own-extent vs aligned `15m`–`1D`; centered drill-down modal over scrolled viewport + focus restore; `Full history` state across daily 180d and zoomed aligned/unlinked cards; spaghetti `%` tags without `"reference"` or mid-number wrap; always-visible persisted per-group sort + streamlined Regroup CRUD persistence; BTC legs absent from `/screener`; crypto freshness green/`hyperliquid`/stale-cache/no-equity-copy-leak; `/equities` session lines absent + parity. | Primary verification layer — no automatable behavior deferred. |
| **Agent-Probe** | AC16: Visual clarity, crispness, and scannability review of rendered screenshots across `/screener` and `/equities` in Paper and Dusk at `375`, `768`, and `1568` pixels. | Supplements automated geometry/contrast assertions with qualitative visual review of perceived "fogginess" and clutter. |
| **Hybrid** | AC17: One-shot live-API check on the owner's personal PC confirming all 16 live watchlist coins report green (`current`) freshness with accurate sources when fresh, plus owner second-device verification over Tailscale. | Automated tests are strictly prohibited from making live provider calls or touching live caches; Tailscale cross-device confirmation requires the owner's second device. |
