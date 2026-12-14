# 01 - Inventory of the Pair Trading section

Source: repo `main` at commit `bf6ac2f6` (2026-12-10 14:15 +01:00). Line counts are of that commit. Everything below is the section as it exists today.

Routes (Next.js App Router, all under one layout `web/app/pair-trading/layout.tsx`):
- `/pair-trading` - Screen view (returns since anchor chart + co-movement tab + coin list with coin drawer)
- `/pair-trading/pair?long=X&short=Y` - Pair view (ratio chart, three figures, context, activity table, per-leg evidence with compact timeline strip)
- `/pair-trading/timeline?long=X&short=Y` - Timeline view (four swim lanes, brush minimap, inspector drawer, event ledger)

API: FastAPI, prefix `/api/pair-trading`, routers in the package `api/routers/pair_trading/` (one module per area), Pydantic models in the package `api/models/pair_trading/`.

## web/app/pair-trading (pages, layout, section CSS)

```
web/app/pair-trading/layout.tsx  (38 lines)
web/app/pair-trading/page.tsx  (20 lines)
web/app/pair-trading/pair-trading.css  (1213 lines)
web/app/pair-trading/pair/page.tsx  (18 lines)
web/app/pair-trading/pair/pair-view.css  (118 lines)
web/app/pair-trading/timeline/page.tsx  (15 lines)
```

## web/components/pair-trading (views and blocks, incl. tests)

```
web/components/pair-trading/CoinGeckoAttribution.tsx  (11 lines)
web/components/pair-trading/SectionNav.tsx  (36 lines)
web/components/pair-trading/SelectionBar.tsx  (39 lines)
web/components/pair-trading/ValueCell.tsx  (16 lines)
web/components/pair-trading/__tests__/CoinGeckoAttribution.test.tsx  (15 lines)
web/components/pair-trading/__tests__/CoinTable.test.tsx  (188 lines)
web/components/pair-trading/__tests__/CollectionStatus.test.tsx  (259 lines)
web/components/pair-trading/__tests__/ScreenView.test.tsx  (276 lines)
web/components/pair-trading/__tests__/SectionShell.test.tsx  (99 lines)
web/components/pair-trading/__tests__/SectionStatus.test.tsx  (34 lines)
web/components/pair-trading/__tests__/co-movement-fixtures.ts  (54 lines)
web/components/pair-trading/__tests__/co-movement-view.test.tsx  (239 lines)
web/components/pair-trading/__tests__/fixtures.ts  (175 lines)
web/components/pair-trading/co-movement/CoMoveBlock.tsx  (144 lines)
web/components/pair-trading/co-movement/CoMoveColumns.tsx  (111 lines)
web/components/pair-trading/co-movement/CoMoveProvider.tsx  (91 lines)
web/components/pair-trading/co-movement/CoMoveView.tsx  (164 lines)
web/components/pair-trading/coin/CoinDetail.tsx  (124 lines)
web/components/pair-trading/coins/CoinTable.tsx  (309 lines)
web/components/pair-trading/coins/MarketCell.tsx  (28 lines)
web/components/pair-trading/coins/UniverseProvider.tsx  (65 lines)
web/components/pair-trading/conditions/AggregatePriceCell.tsx  (61 lines)
web/components/pair-trading/conditions/ConditionsStrip.tsx  (262 lines)
web/components/pair-trading/conditions/__tests__/ConditionsStrip.test.tsx  (240 lines)
web/components/pair-trading/evidence/LegEvidencePanel.tsx  (220 lines)
web/components/pair-trading/evidence/__tests__/LegEvidencePanel.test.tsx  (142 lines)
web/components/pair-trading/headlines/CoinStatePhrase.tsx  (24 lines)
web/components/pair-trading/headlines/HeadlineList.tsx  (63 lines)
web/components/pair-trading/headlines/HeadlinesLane.tsx  (157 lines)
web/components/pair-trading/headlines/RefreshControl.tsx  (52 lines)
web/components/pair-trading/headlines/__tests__/headlines.test.tsx  (213 lines)
web/components/pair-trading/pair/ActivityTable.tsx  (87 lines)
web/components/pair-trading/pair/ContextBlock.tsx  (81 lines)
web/components/pair-trading/pair/Figure.tsx  (21 lines)
web/components/pair-trading/pair/PairCharts.tsx  (141 lines)
web/components/pair-trading/pair/PairView.tsx  (181 lines)
web/components/pair-trading/pair/SinceAnchorBox.tsx  (63 lines)
web/components/pair-trading/pair/__tests__/PairView.test.tsx  (240 lines)
web/components/pair-trading/pair/__tests__/pair-fixtures.ts  (100 lines)
web/components/pair-trading/pair/__tests__/ratio-geometry.test.ts  (69 lines)
web/components/pair-trading/pair/pair-format.ts  (98 lines)
web/components/pair-trading/pair/ratio-geometry.ts  (107 lines)
web/components/pair-trading/screen/ScreenChart.tsx  (121 lines)
web/components/pair-trading/screen/ScreenProvider.tsx  (93 lines)
web/components/pair-trading/screen/ScreenView.tsx  (236 lines)
web/components/pair-trading/screen/Segmented.tsx  (29 lines)
web/components/pair-trading/screen/SinceAnchorCell.tsx  (56 lines)
web/components/pair-trading/status/CollectionStatus.tsx  (252 lines)
web/components/pair-trading/status/SectionStatus.tsx  (79 lines)
web/components/pair-trading/supply/EvidenceBlock.tsx  (146 lines)
web/components/pair-trading/supply/SupplyBlock.tsx  (306 lines)
web/components/pair-trading/supply/__tests__/EvidenceBlock.test.tsx  (128 lines)
web/components/pair-trading/supply/__tests__/SupplyBlock.test.tsx  (216 lines)
web/components/pair-trading/timeline/TimelineBrushMinimap.tsx  (68 lines)
web/components/pair-trading/timeline/TimelineEventLedger.tsx  (78 lines)
web/components/pair-trading/timeline/TimelineInspectorDrawer.tsx  (113 lines)
web/components/pair-trading/timeline/TimelineSection.tsx  (256 lines)
web/components/pair-trading/timeline/TimelineSwimlanesSvg.tsx  (422 lines)
web/components/pair-trading/timeline/__tests__/TimelineSection.test.tsx  (305 lines)
web/components/pair-trading/timeline/__tests__/fixtures.ts  (107 lines)
web/components/pair-trading/timeline/__tests__/layout.test.ts  (222 lines)
web/components/pair-trading/timeline/layout.ts  (253 lines)
web/components/pair-trading/timeline/types.ts  (113 lines)
```

## web/lib/pair-trading (selection, formatting, chart ink, view list)

```
web/lib/pair-trading/__tests__/chart-ink.test.ts  (78 lines)
web/lib/pair-trading/__tests__/co-movement.test.ts  (59 lines)
web/lib/pair-trading/__tests__/css-tokens.ts  (31 lines)
web/lib/pair-trading/__tests__/format-value-state.test.ts  (49 lines)
web/lib/pair-trading/__tests__/pair-trading-css.test.ts  (35 lines)
web/lib/pair-trading/__tests__/screen-lines.test.ts  (201 lines)
web/lib/pair-trading/__tests__/selection.test.ts  (86 lines)
web/lib/pair-trading/chart-ink.ts  (23 lines)
web/lib/pair-trading/co-movement.ts  (90 lines)
web/lib/pair-trading/format-value-state.ts  (43 lines)
web/lib/pair-trading/screen-lines.ts  (219 lines)
web/lib/pair-trading/selection.ts  (183 lines)
web/lib/pair-trading/views.ts  (14 lines)
```

## web/lib/api/pair-trading (fetch clients)

```
web/lib/api/pair-trading/client.ts  (30 lines)
web/lib/api/pair-trading/co-movement.ts  (24 lines)
web/lib/api/pair-trading/collection.ts  (9 lines)
web/lib/api/pair-trading/conditions.ts  (22 lines)
web/lib/api/pair-trading/headlines.ts  (18 lines)
web/lib/api/pair-trading/pair.ts  (35 lines)
web/lib/api/pair-trading/screen.ts  (26 lines)
web/lib/api/pair-trading/supply.ts  (29 lines)
web/lib/api/pair-trading/timeline.ts  (27 lines)
web/lib/api/pair-trading/universe.ts  (18 lines)
```

## web/lib/types/pair-trading (TS contract types)

```
web/lib/types/pair-trading/co-movement.ts  (80 lines)
web/lib/types/pair-trading/collection.ts  (61 lines)
web/lib/types/pair-trading/common.ts  (77 lines)
web/lib/types/pair-trading/conditions.ts  (128 lines)
web/lib/types/pair-trading/headlines.ts  (76 lines)
web/lib/types/pair-trading/pair.ts  (132 lines)
web/lib/types/pair-trading/screen.ts  (61 lines)
web/lib/types/pair-trading/supply.ts  (229 lines)
web/lib/types/pair-trading/timeline.ts  (178 lines)
web/lib/types/pair-trading/universe.ts  (134 lines)
```

## web/islands (Pair Trading parts; entry.js is shared)

```
web/islands/entry.js  (155 lines)
web/islands/live-props.svelte.js  (24 lines)
web/islands/pair-trading-co-movement.svelte  (122 lines)
web/islands/pair-trading-ratio.svelte  (133 lines)
web/islands/pair-trading-screen.svelte  (204 lines)
```

## api/routers/pair_trading (package)

```
api/routers/pair_trading/__init__.py  (20 lines)
api/routers/pair_trading/collection.py  (18 lines)
api/routers/pair_trading/conditions.py  (45 lines)
api/routers/pair_trading/headlines.py  (59 lines)
api/routers/pair_trading/pair.py  (60 lines)
api/routers/pair_trading/screen.py  (64 lines)
api/routers/pair_trading/supply.py  (61 lines)
api/routers/pair_trading/timeline.py  (96 lines)
api/routers/pair_trading/universe.py  (42 lines)
```

## api/models/pair_trading (package)

```
api/models/pair_trading/__init__.py  (2 lines)
api/models/pair_trading/collection.py  (68 lines)
api/models/pair_trading/common.py  (96 lines)
api/models/pair_trading/conditions.py  (140 lines)
api/models/pair_trading/events.py  (36 lines)
api/models/pair_trading/headlines.py  (110 lines)
api/models/pair_trading/pair.py  (157 lines)
api/models/pair_trading/screen.py  (155 lines)
api/models/pair_trading/supply.py  (286 lines)
api/models/pair_trading/timeline.py  (245 lines)
api/models/pair_trading/universe.py  (171 lines)
```

## web/e2e Pair Trading specs

```
web/e2e/pair-trading-headlines.spec.ts  (97 lines)
web/e2e/pair-trading-pair.spec.ts  (246 lines)
web/e2e/pair-trading-screen.spec.ts  (404 lines)
web/e2e/pair-trading-supply.spec.ts  (154 lines)
web/e2e/pair-trading-timeline.spec.ts  (146 lines)
```

Also relevant, outside the section folders:
- `web/components/screener/FreshnessStrip.tsx` (shared, mounted in the section layout with `domain="pair_trading"`)
- `web/components/chart/ChartStatus.tsx` (shared per-chart health badge)
- `web/components/shell/AppNav.tsx`, `ThemeToggle.tsx` (site shell; perps-held shared files)
- `web/lib/palette.ts` (Paper/Dusk switch), `web/lib/chart-palette.ts`
- `web/app/globals.css` (site-wide tokens incl. Paper/Dusk), `web/app/layout.tsx` (root shell)
- `web/e2e/route-inventory.ts` (shared list of routes used by contrast and label-scope E2E)

## In scope to rewrite (web UI only)

- `web/app/pair-trading/**` page.tsx / layout.tsx composition and the two section stylesheets (`pair-trading.css`, `pair/pair-view.css`), keeping the same routes.
- `web/components/pair-trading/**` (all views, blocks, status panels, coin drawer, timeline components) and their vitest tests (tests are updated where the behaviour is intentionally new, never narrowed).
- `web/islands/pair-trading-*.svelte` (the three Svelte chart islands) and Pair Trading's own mount functions in `web/islands/entry.js`.
- `web/lib/pair-trading/format-value-state.ts`, `screen-lines.ts`, `co-movement.ts` (display helpers), `chart-ink.ts` (identity colour mapping, tokens only), `views.ts` (nav list).
- `web/e2e/pair-trading-*.spec.ts` (selectors may change with the UI; assertions on data/states must not be weakened).

## Untouched / frozen

- API contracts and models: `api/routers/pair_trading/**`, `api/models/pair_trading/**`, `web/lib/types/pair-trading/**` (TS mirrors), `web/lib/api/pair-trading/**` request shapes. A UI rewrite consumes these as-is; any change goes through the contract owner (REF) and is out of scope.
- `web/lib/pair-trading/selection.ts` - frozen after Phase 01 ("change only through the contract owner"). URL is the selection state.
- `web/islands/entry.js` is perps-held/shared: only Pair Trading's own lines (the three `mountPairTrading*` functions and imports) may change; lines for `/regime`, `/onchain`, `/perp`, narrative etc. stay byte-identical. Same rule for `AppNav.tsx`, `playwright.config.ts`, `route-inventory.ts`.
- `/pairs` and `/pairs/[a]/[b]` (`web/app/pairs/**`, `api/routers/pairs.py`): an older, separate cointegration section. Not Pair Trading; must stay unchanged.
- `web/app/globals.css`: change only via tokens (consume existing tokens; adding/changing tokens needs owner approval because every page reads them).
- `web/package.json`: no new dependency without owner approval.
- Backend analytics, data collectors, freshness registry, seeds (`api/analytics/pair_trading`, `api/data/pair_trading`, `api/scripts/pair_trading_seed`).
