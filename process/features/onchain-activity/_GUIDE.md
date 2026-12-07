# onchain-activity

<!-- Part of my_site -->

## Scope

Tracks raw on-chain participant growth per chain — daily active addresses and transaction count (`new_addresses` plus `solana`/`bnb`/`tron` remain explicit unavailable placeholders) — across Ethereum, Robinhood Chain, Arbitrum, Base, Optimism, and Polygon, and presents `/onchain` as a Paper/Dusk Quant Workbench so floor-then-ramp patterns are immediately legible without visual clutter. Distinct from `cycle-regime` (macro liquidity backdrop) and `narrative-mindshare` (social/search attention proxies).

## Key Source Files

- **Backend (`api/`):**
  - `api/data/{growthepie,l2beat}_adapter.py` & `api/data/chains.json` — provider adapters and tracked-chain config
  - `api/analytics/onchain/growth.py` — `EMA7` / `EMA28`, 194-day gate, `detect_floor_ramp`, and spike-aware `compute_spike_bounds` (`y_cap`, `peak_value`, `peak_date`, `spike_dates`)
  - `api/analytics/onchain/comparison.py` — `Index = 100`, `% above 180-day low`, and `rolling_z_score` (`rolling-180d-z-ema28`, raw counts excluded)
  - `api/analytics/onchain/response.py`, `api/models/onchain_activity.py`, `api/routers/onchain_activity.py` — `/api/onchain/growth` and `/api/onchain/chains`
  - `api/scripts/snapshot_chain_growth.py` & `api/scripts/seed_e2e_cache.py` — collector snapshot & deterministic E2E spike fixture
- **Frontend (`web/`):**
  - `web/app/onchain/page.tsx` — mounts workbench shell + `<FreshnessStrip domain="onchain" />` + `<OnchainDashboard />`
  - `web/components/onchain/` — `OnchainDashboard.tsx`, `OnchainDashboard.module.css` (Paper/Dusk + 2-column CSS `subgrid`), `ComparisonOverlay.tsx`, `ComparisonReadout.tsx`, `ChainPanel.tsx`, `UnavailableChainCard.tsx`, `MetricSelector.tsx`, `RangePicker.tsx`
  - `web/islands/` — `onchain-overlay.svelte` (LayerChart `<Chart><Svg>`, sparse log ticks, right-rail end labels, hover spotlight, linked crosshair, zoom/pan), `onchain-panel.svelte` (`<Svg>` -> `<Canvas>` -> `<Svg>` hybrid with `EMA7`/`EMA28`/toggleable `Raw`, `Linear | Log`, `▲` spike markers), `panel-sync.svelte.js` (`createHoverSync` + independent zoom stores), `entry.js`
  - `web/lib/` — `onchain-view-model.ts`, `onchain-chart-math.ts`, `onchain-overlay-lines.ts`, `types/onchain.ts`, `island-loader.ts`
  - `web/e2e/onchain.spec.ts` — offline seeded Playwright E2E suite (registered in `web/playwright.config.ts`)

## Related Context

- `process/context/all-context.md` — root router, stack decisions, Open Decisions/Questions
- `process/context/data-sources/all-data-sources.md` — standing rules on free/keyless sources, On-chain Activity provider notes, adapter conventions
- `process/context/tests/all-tests.md` — runner split (`pytest`/`vitest`/`Playwright`), `isolated_cache`, `COMPARISON_E2E=1`
- `process/features/cycle-regime/_GUIDE.md` — sibling dashboard feature; same "reproduce from primaries + honest gap states" philosophy
- `process/features/narrative-mindshare/_GUIDE.md` — sibling dashboard feature; config-file pattern precedent

## Notes

- **2026-10-03 (`chain-growth_25-09-26`):** Initial on-chain activity pipeline, endpoints, and `/onchain` UI rescued & archived via T31 (`34e3bb3`).
- **2026-12-07 (`onchain-quant-workbench_07-12-26`):** Shipped full-stack Quant Workbench & Chart Redesign (`6cc0cd01` + `85695342`) on `claude/onchain-quant-workbench`: server-computed `y_cap`/peak/spike bounds + `rolling_z_values` (`"180d Std-Dev (σ)"`), `All | Core | Late-start` cohort filtering & `Solo` chain isolation, sparse `1-2-5` / power-of-10 log ticks, hover spotlight + right-rail end labels, trend-first `EMA7` + `EMA28` panels with toggleable `Raw` and `Linear | Log`, `▲` ceiling spike markers, linked crosshairs with independent comparison vs. panel zoom scopes and `Ctrl`/`Cmd` wheel gating, singular shared provenance bar + collapsible drawer, 2-column CSS `subgrid` alignment, and offline `onchain.spec.ts` integration. `new_addresses` and `solana`/`bnb`/`tron` remain out-of-scope unavailable placeholders.

## Current Status

Status: **Shipped & Archived** (`chain-growth_25-09-26` and `onchain-quant-workbench_07-12-26` both completed; `onchain-quant-workbench` verified on `http://100.112.66.11:3000/onchain` (`HTTP 200`), pending PR push/CI/merge of `claude/onchain-quant-workbench` to `main`).

## Folder Contents

```
process/features/onchain-activity/
  active/       -- currently empty
  completed/    -- archived completed plans:
    chain-growth_25-09-26/
    onchain-quant-workbench_07-12-26/
  backlog/      -- deferred/future plans; currently empty
```

All artifacts (plans, specs, reports, closeouts, verification receipts) colocate inside each `{slug}_{date}/` task folder. Do NOT create `reports/` or `references/` sibling dirs.
