# 07 - Goals and pain points

Sources: Phase 03 and 04 reports, Phase 07 plan (owner UI decision CR-P07-6 and the EVL + review of 10-12-26), the Pair Trading backlog notes, and my observations of the live site on 2026-12-10 (screenshots in `05-screenshots/`). "Obs" = my own observation from a screenshot; everything else cites its source.

## 1. Goal

The owner is disappointed with how the Pair Trading section looks and works today. The Phase 07 Timeline design (four swim lanes on one time axis, brush minimap, preset/pan/zoom buttons, inspector drawer, linked date-ordered ledger, named gap bands, dark plot in Dusk) is the quality bar he likes. Target: one coherent, polished UI across Screen, Pair, Timeline, the coin drawer, the status panels and the freshness strip, in Paper and Dusk, desktop and mobile, without changing API contracts or the "data, not verdicts" rules.

## 2. Broken or slow

- **Timeline view never loads on the live site.** `GET /api/pair-trading/timeline?long=ARB&short=AAVE` took 17.4-18.1 s on every repeat (no warm cache), `GET /evidence` 15.8 s; the web client aborts every request at 10 s (`web/lib/api/pair-trading/client.ts`). Result: "Timeline unavailable: API request timed out after 10000ms" and an empty Pair evidence panel (Obs, `pt-timeline-ARB-AAVE_*`). The `*-prefetched` screenshots show the built UI by serving JSON fetched minutes earlier from the same API. Fixing the endpoint speed is back-end work; the UI rewrite needs a loading/slow state and should not depend on a 10 s cap silently.
- **Timeouts on other blocks under load.** During the screenshot run `/screen`, `/screen/co-movement`, `/conditions` and `/collection` also hit the 10 s timeout on some loads, so the Screen view showed "not loaded (failed at ...)" in every row of the coin table and four separate error lines (Obs, `pt-screen_desktop1440_paper`). Single requests outside the run took 2-4 s.
- **B-i, cold `/collection`:** "cold `/collection` 8.2 s (P4) and 10.0 s on the owner's cold dev preview, at the 10 s web timeout" (Phase 03 report); "~8 s (7.87 s at P4) also slows the Pair view's status panel" (Phase 04 report). Status: done-with-gap; fix is a runbook step (copy with file times kept or `rebuild_summaries()`).
- **Pair view under the same load** (Obs, `pt-pair-SOL-ETH_desktop1440_dusk`): "Leg evidence: Evidence could not be loaded: API request timed out after 10000ms: /api/pair-trading/evidence?long=SOL&short=ETH"; in that load the context block and the activity table also timed out, each with its own raw error line. A box "Events in this window" carries a "Placeholder" badge and the text "Unlocks, headlines, listings, delistings and governance votes are added by later steps; nothing is collected for this box yet." although the Timeline and evidence strip are now built.
- **e2e seed drift (Low, open):** "Pair Trading E2E numeric assertions drift with the wall-clock time the seed runs" (pair spread 2.09 vs 2.10; BTC 1 h change -17.26 vs -17.37). Relevant because a UI rewrite re-runs these specs; a failure there is not a UI regression.
- **B-m (BLOCKED, not UI):** owner idea that the Screener reads Pair Trading's stored 1-minute bars to show 5-minute candles. Outside this program; listed so the external agent does not mistake it for UI work.
- **Drawer sparkline near-flat** (Phase 03 report): "on the fixed -0.2..1.0 scale ... a coin with steady high correlation draws an almost flat line. Accepted as drawn; any change is a new owner decision."

## 3. Noisy, dense, inconsistent (Obs unless cited)

- **Page length.** Every Pair Trading page is 42,000-55,000 px tall at 1440 px. About 80 % of that is the Headlines lane, rendered in full under every view (layout.tsx mounts `HeadlinesLane` for all three views): hundreds of SEC/CFTC/ECB/Bybit items, no paging or height cap.
- **Status stack before content.** On Screen, before the chart: freshness strip (with "Upstream provider degraded"), list line, Sources (57) and Collection disclosures, view nav, leg bar, an 8-figure "Market measures" grid each with its own date and "Window and source" disclosure, CoinGecko market figures, 13 narrative chips, a Reload button, a 4-line coverage block. The chart starts ~1,100 px down at 1440 px.
- **Two time zones on one screen.** The freshness strip shows Brussels time ("Brussels 14:40 CET"); everything in the section shows UTC ("2026-12-10 13:41 UTC").
- **View nav reads "ScreenPairTimeline".** No visible spacing or tab styling between the three links.
- **Dusk is half-applied.** Page shell turns dark, but the Screen chart, co-movement scatter and Pair ratio/leg charts keep a light plot inside a dark card; the Timeline and evidence strip are dark (`data-board-surface="comparison"`). The left site nav stays light tan in Dusk on every page (site-wide shell, not Pair Trading only).
- **Error text as raw technical strings.** "API request timed out after 10000ms: /api/pair-trading/screen/co-movement?tf=1h&window=30d" is shown verbatim to the user.
- **Coin table:** each row repeats "not loaded (failed at 2026-12-10 13:41 UTC)" when one request fails; the registry summary is one 3-line run-on sentence ("Registry rows (before approval): Binance USD-M 51 verified, 3 unverified, 18 without a row · ..."). Leg buttons are single letters "L"/"S".
- **Coin drawer (BTC identity)** opens inline under the list as a wide table (Source, Market, Registry status, State, Unit factor, Evidence, Listing start, Valid, Notes); evidence cells hold raw URLs. At 390 px the drawer table widens the document to 942 px (horizontal scroll).
- **Pair view:** the "Where each leg trades" activity table (12+ columns, ~40 rows per leg) is clipped at the right edge of its card at 1440 px; at 390 px the page is 703 px wide (horizontal scroll). The x-axis labels of the ratio and leg charts collide at 390 px ("Dec 01Dec 03Dec 05..."), and the end labels of the two leg lines overlap. The evidence "Other supply evidence" lists every treasury holder (ETH: 50+ rows, many "0%").
- **Timeline (built UI, prefetched):** right-edge clipping of the last axis tick and of a supply label ("date: month · 0.69% of circulating supply"); row label truncated ("market-wide · Bybit an..."); at 390 px the label column takes ~half the width, the plot is cut off at the right and the ledger table is cut to two columns.
- **Other pages for comparison:** `/screener` (card grid, dark plots in Dusk, compact chips) and `/regime` (stacked full-width charts, one meta line each) are visibly more uniform than Pair Trading; `/pairs` is the older separate section.

- **Coin drawer size** (Obs, `pt-coin-drawer-BTC-element_*`): the BTC drawer alone is 7,081 px tall at 1440 px and 10,379 px at 390 px: 11-row identity table with full evidence URLs, co-movement 3 x 3 grid, a ~140 px wide rolling-correlation sparkline (light plot in Dusk), unlocks/supply text, then every treasury holder (50+ rows).

## 4. Fixed in Phase 07 EVL (verbatim, keep these properties)

> - High: Dusk did not reach the swim lanes (stage sat on the light `--an-*` ground). Stages opt into `data-board-surface="comparison"`; Dusk verified dark in both views.
> - Medium: label collisions/clipping. Mark labels placed right/left/hidden (hover, focus) with no overlap or edge clip; gap phrases placed only in free stretches; `today` label in its own footer.
> - Medium: noise. Gap segments merged per contiguous stretch, each phrase drawn once per row, quieter bands; undrawn phrases stay in the DOM (assistive tech) and as band tooltips, never 0.
> - Medium: conditions lane now one lane row, numbers on one line at their time (full text on hover), named states kept.
> - Medium: a URL window outside the data span gave an inverted window; now clamped or falls back to the default (tests added).

## 5. Interactions to preserve

- Leg selection (long/short) from the coin table and the leg bar, kept in the URL and across all three views; Clear per leg; notes for dropped URL values.
- Screen: interval 1m-1d, anchor (Today / This week / This month / Last N bars / custom UTC instant), mode USD vs relative to BTC, narrative chip filter, per-coin hide line, sortable columns, "Show more columns", Lines disclosure, Returns vs Co-movement tab (`chart`, `cm`), co-movement brush selection.
- Coin drawer: identity rows, evidence, lineage (e.g. "Renamed from MATIC"), co-movement grid and rolling line, supply evidence, Close.
- Pair: amount, split slider (wl), interval, ratio chart with gap bands at real width, leg-since-anchor chart, 48 h inset, since-anchor figures, context table, activity table with "via CoinGecko" rows directly under each exchange row, per-leg evidence (five blocks, each with items or a stated reason) with a compact timeline strip and a link to the Timeline with the same selection.
- Timeline: presets 7D/30D/90D/180D/All, `<` `>` `+` `-` Reset single-click buttons, brush click-to-move, lane filter chips, inspector (Escape returns focus), roving tabindex, ledger <-> mark sync, `tl_from`/`tl_to`/`tl_lanes` survive reload.
- Headlines: All coins / My two legs, hide round-ups, refresh interval control.
- Status: freshness strip, section status/sources, collection status, ChartStatus per chart, named missing states everywhere, one "Powered by CoinGecko".

## 6. Owner notes

_(For the owner: add here what feels wrong to you, what you use most, and what you would remove.)_

-
-
-
