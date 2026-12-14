# Pair Trading UI reconstruction: briefing package

For an external research agent that has no access to the repository, the site or the API. Everything you need is in this folder. Source: repo `main` at commit `bf6ac2f6` (2026-12-10). Live data and screenshots: taken read-only on 2026-12-10 between 13:39 and 14:10 UTC.

## 1. Goal

The owner (one user; a personal research tool reached only over Tailscale) is disappointed with the current Pair Trading UI. It grew phase by phase (Screen, Pair, Headlines, Supply, Conditions, Timeline). Each part works and is tested, but together it reads as long, dense and inconsistent. The **Phase 07 Timeline** design is the quality bar he likes: four swim lanes on one shared time axis, brush minimap, single-click preset/pan/zoom buttons, inspector drawer, a linked date-ordered ledger, named gap bands (never 0), and a dark plot in Dusk. See `05-screenshots/pt-timeline-ARB-AAVE-prefetched_*`.

Wanted: **one coherent, polished UI** for the whole section:
- the Screen view (returns chart, co-movement tab, coin table),
- the Pair view (ratio, legs, figures, context, activity, per-leg evidence),
- the Timeline view,
- the coin drawer,
- the status panels (section status, sources, collection),
- the shared freshness strip as it sits in the section,

in both palettes (Paper and Dusk), at 1440 px and 390 px. API contracts, the "data, not verdicts" rules and the guard tests stay as they are.

## 2. Deliverables expected back

1. **Research report**: what is wrong today and why (use `07-goals-pain-points.md` and the screenshots), patterns worth adopting (with sources), and a proposed information architecture per view: what is shown first, what is folded away, and where the status and headlines go.
2. **SPEC proposal** split into phases that can ship one at a time (e.g. shell + tokens + status, then Screen + drawer, then Pair, then Timeline alignment, then mobile). For each phase give:
   - the files touched, using only the in-scope list in `01-inventory.md`;
   - **acceptance criteria testable by vitest (component tests) and Playwright** (role/testid assertions plus screenshots in **both Paper and Dusk** at 1440 px and 390 px);
   - which existing tests change and why. Tests may only be updated where the behaviour is new; they are never narrowed.
3. **Owner questions**, each with 2-3 options and **one recommended option** (the owner answers short forms).

Hard limits: no API or model changes, no change to `selection.ts`, no new dependency unless you ask the owner as a question, Paper/Dusk tokens only (no colour literals), no verdict words, exactly one "Powered by CoinGecko". See `06-constraints.md`.

## 3. Index

| Path | What |
|---|---|
| `00-README.md` | this brief |
| `01-inventory.md` | directory trees with line counts; what is in scope to rewrite and what is untouched or frozen |
| `02-contracts/INDEX.md` | endpoint list, timings, state strings seen |
| `02-contracts/ts/*.ts` | verbatim TS contract types (`web/lib/types/pair-trading`) |
| `02-contracts/pydantic/*.py` | verbatim Pydantic models (`api/models/pair_trading`) |
| `02-contracts/samples/*.json` | one real live response per endpoint (truncated arrays, every field kept, degraded states included) plus `freshness-summary.json` (pair_trading part) |
| `03-frontend-source/web/...` | verbatim section source, all files in full (nothing cut): pages and layout, every component under `web/components/pair-trading` (tests excluded), the three Svelte islands and `entry.js`, `web/lib/api/pair-trading/*`, `web/lib/pair-trading/*` (incl. `selection.ts`), and the shared `FreshnessStrip.tsx`, `ChartStatus.tsx`, `AppNav.tsx`, `ThemeToggle.tsx`, `palette.ts`, `chart-palette.ts` |
| `04-visual-language/` | `globals.css` (full), `pair-trading.css`, `pair-view.css`, `chart-ink.ts`, `postcss.config.mjs`, `package.json`, `vite.islands.config.mjs`, `root-layout.tsx`, `NOTES.md` (stack, fonts, tokens, the Dusk inconsistency) |
| `05-screenshots/` | live screenshots (list below); `full/` holds full-page JPEGs; `mockups/` holds the two approved mockups from 21-11-26 (Screen, Pair) |
| `06-constraints.md` | guard rules quoted verbatim: word lists, freshness guards, token tests, label scope, route inventory, CoinGecko attribution, F-1..F-8, north star, time zone, WCAG, URL params, dependencies |
| `07-goals-pain-points.md` | what is broken, slow, noisy or missing; interactions to keep; an "Owner notes" section for the owner |

## 4. Your six requests, answered

1. **Repository inventory / file map**: `01-inventory.md`. The section is 3 routes, about 45 component files, 3 Svelte islands, 10 API client modules, 10 TS type modules, 9 router modules and 11 model modules.
2. **API contracts and real data**: `02-contracts/`. The types and models are verbatim. Every endpoint the UI calls has a live sample. Each sample keeps every field and at least one degraded state where the live data had one (named `state` strings, `reason`, nulls, `chart_health`). The `state` and `reason` strings seen in the full responses are listed in `02-contracts/INDEX.md`.
3. **Current frontend source**: `03-frontend-source/`. Every file is included in full; none was cut (the largest is 422 lines).
4. **Visual language / design tokens**: `04-visual-language/`. Tailwind v4 has no config file and no `@theme`; the tokens are CSS custom properties in `globals.css`, lines 1-210.
5. **Screenshots of the current UI and of other pages**: `05-screenshots/` (list in section 6).
6. **Constraints and guard rules**: `06-constraints.md`. Goals and pain points are in `07-goals-pain-points.md`.

## 5. Corrections to assumptions (facts from the repo)

- **Routes:** `/pair-trading` (Screen), `/pair-trading/pair?long=&short=` (Pair) and `/pair-trading/timeline?long=&short=` (Timeline). One shared layout `web/app/pair-trading/layout.tsx` mounts, in this order: title, FreshnessStrip, SectionStatus, SectionNav, SelectionBar, the view, HeadlinesLane, CoinGeckoAttribution. There are no other routes and no `[coin]` route. The coin "drawer" is the `CoinDetail` component, opened from the coin table and rendered inline.
- **API packages:** `api/routers/pair_trading/` and `api/models/pair_trading/` are **packages** with one module per area, not single files. The prefix is `/api/pair-trading`. Exact paths: `/section`, `/universe`, `/identity?symbol=`, `/collection`, `/screen`, `/screen/co-movement`, `/screen/co-movement/grid?symbol=`, `/pair`, `/pair/activity`, `/pair/context`, `/conditions?tf=`, `/conditions/market`, `/conditions/aggregate-prices`, `/supply/unlocks?coin=`, `/supply/unlocks/revisions?coin=` (not `/supply/revisions`), `/supply/coverage`, `/supply/evidence?coin=`, `/headlines`, `/timeline`, `/evidence?long=&short=`. Freshness lives outside the section at `/api/freshness/summary`.
- **`api/tests/tooling_guards/test_perp_label_scope.py` exists.** It is a site-wide lexical guard over production source in `web/app`, `web/components`, `web/lib`, `web/islands` and the api folders. **Pair Trading is in scope** (only the Perp files and two direction components are allowed), so the words `aggressive`, `passive`, `bullish`, `bearish` and `delta neutral` must not appear anywhere in Pair Trading source, comments and class names included.
- **`/pairs` and `/pairs/[a]/[b]` exist** (`web/app/pairs/page.tsx`, `web/app/pairs/[a]/[b]/page.tsx`). They are a **separate, older section** (cointegration screen of a fixed coin list, own API `api/routers/pairs.py`, own E2E `pairs.spec.ts`, own freshness domain `pairs`). They are not part of Pair Trading, are not linked from it, and **must stay unchanged**. Its route-inventory rows are "pairs table" and "pair detail".
- **Charts:** the Screen chart, co-movement scatter and Pair ratio are **Svelte 5 islands** using `layerchart` + `d3-scale`, mounted from React through `web/islands/entry.js` (a shared, perps-held file: only Pair Trading's own lines may change). The Timeline swim lanes are hand-written **React SVG**. No React chart library is installed.
- **Time zone:** the section displays **UTC** (`YYYY-MM-DD HH:MM UTC`) everywhere, while the shared FreshnessStrip above it shows **Brussels** time. The north star does not pin a zone.
- **Timeline in the live site does not load today.** `/timeline` takes about 18 s and `/evidence` about 16 s against a 10 s client timeout (see `07`). The `*-prefetched` screenshots show the built UI with those two answers served from data fetched minutes earlier.
- **`route-inventory.ts`** lists `/pair-trading`, `/pair-trading/pair` and `/pair-trading/pair?long=AVAX&short=HBAR`. It has **no Timeline row**.

## 6. Screenshots (`05-screenshots/`)

How they were taken: headless Chromium (repo's Playwright 1.63); palette set like `applyPalette()` (localStorage `justowling.palette` before load plus `html[data-palette]`); page loads only; viewport 1440x900 (desktop) and 390x844 (mobile), full page. Pair Trading pages are 42,000-66,000 px tall, so each one is delivered as `<name>_top.png` (the first 2,600 px on desktop, 3,400 px on mobile) plus the full page as `full/<name>.jpg`. One page over 60,000 px is split into `_partN.jpg`. Every name exists in `paper` and `dusk` variants and, unless noted, in `desktop1440` and `mobile390`.

| File stem | Notes (facts only) |
|---|---|
| `pt-screen_*` | Screen with no legs. Above the chart: freshness strip, status, 8 market-measure cards, CoinGecko figures, 13 narrative chips. Nav reads "ScreenPairTimeline". In the paper desktop capture `/screen`, `/co-movement`, `/conditions` and `/collection` timed out (10 s): every coin row shows "not loaded (failed at ...)" and four raw error lines appear. In Dusk the chart plot stays light. Below the content sits the full Headlines lane (≈80 % of the page height). |
| `pt-screen-drawer-BTC_*` | Same page after clicking BTC's detail button; the drawer opens inline above the table. The sticky site nav appears mid-page in the full-page capture (a capture artefact of `position: sticky`). At 390 px (paper) the page is 942 px wide (horizontal overflow from the drawer table). |
| `pt-coin-drawer-BTC-element_*` | Element screenshot of the drawer alone: 7,081 px tall on desktop and 10,379 px on mobile. It holds an identity table with raw evidence URLs, the co-movement grid, a small sparkline (light in Dusk) and every treasury holder. |
| `pt-pair-SOL-ETH_*` | Live Pair view. Evidence, context and activity timed out in some captures. "Events in this window" shows a "Placeholder" badge. The activity table is clipped at the right of its card on desktop. At 390 px the page is 703 px wide, x-axis labels collide and the two leg end labels overlap. |
| `pt-pair-SOL-ETH-prefetched_*` | Same view with `/timeline` and `/evidence` served from prefetched live JSON. It shows the evidence strip (dark in Dusk) beside light ratio/leg charts, and the per-leg treasury tables with 50+ rows. |
| `pt-timeline-ARB-AAVE_*` | Live Timeline: only "Timeline unavailable: API request timed out after 10000ms ...", followed by the Headlines lane. |
| `pt-timeline-ARB-AAVE-prefetched_*` | **The quality bar**: the Phase 07 Timeline with real data (prefetched). Remaining flaws: the last axis tick and one supply label are clipped at the right edge, and "market-wide · Bybit an..." is truncated. At 390 px the label column takes about half the width, the plot is cut off and the ledger shows two columns. |
| `cmp-screener_*` | Screener for comparison: card grid, compact chips, dark plots in Dusk. |
| `cmp-regime_*` | Regime: stacked full-width charts, one meta line per chart. |
| `cmp-onchain_*` | On-chain growth page. |
| `cmp-pairs_*` | The older `/pairs` section (unchanged scope; for style comparison only). |
| `cmp-home_*` | Homepage `/`. |
| `mockups/screen-view-mockup_21-11-26.png`, `mockups/pair-view-mockup_21-11-26.png` | Mockups the owner approved before Phases 03/04 (pre-UI-adoption styling). |

Site-wide observation: the left site nav stays light tan in Dusk on every page.

## 7. Could not be provided

- A working live Timeline and evidence panel: both endpoints exceed the 10 s web timeout. The prefetched screenshots are the substitute.
- The Phase 07 EVL's own screenshots (`web/e2e/artifacts/p07-*-v2.png`) were never committed.
- No secrets, keys, e-mail addresses or host credentials are in this package. The live host address is not needed and is not given.
