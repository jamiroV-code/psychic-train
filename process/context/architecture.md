---
name: context:architecture
description: "Essential architecture of my_site: repo layout, runtimes and their boundaries, data flow from providers to pages, and the patterns every change must keep."
keywords: architecture, layout, repository structure, stack, runtimes, fastapi, nextjs, svelte, islands, layerchart, adapters, cache, parquet, duckdb, data flow, patterns, invariants
date: 16-11-26
---

# Architecture

**Two halves split by the maths: a Python API (FastAPI) computes every number; a Next.js web app renders them, with charts as Svelte islands. Data comes from providers through adapters into a Parquet cache, then through analytics and routers to the pages.** Product direction: north-star.md. Commands and test rules: operating-instructions.md.

Carved out of all-context.md on 03-10-26. The earlier long-form layout, stack and pattern text is preserved in git history and in context-changelog.md.

## Repo layout

| Path | Holds |
|---|---|
| `web/app/` | Next.js App Router pages: `screener/`, `regime/`, `narrative/`, `pairs/` (plus `pairs/[a]/[b]/` detail), `onchain/`, candidate `perp/`, root `page.tsx` and `layout.tsx` |
| `web/components/` | React components per page (`screener/`, `regime/`, `narrative/`, `pairs/`, `onchain/`, `perp/`), plus `shell/` (app nav), `brand/` (OwlMark), `chart/` |
| `web/islands/` | Svelte 5 chart islands (LayerChart): regime, narrative, onchain, spread chart, Perp pane, shared panel sync |
| `web/lib/chart-viewport.ts` | custom chart viewport: Ctrl/Cmd+wheel and pinch zoom, drag pan, double-click reset; vector axis text over Canvas lines; `screener/SpaghettiChart.tsx` replaced the relative-performance chart |
| `web/lib/` | API clients (`api/`), types, formatters, `island-loader.ts`, view models |
| `web/e2e/` | Playwright specs (screener, regime, narrative, pairs, onchain, Perp, contrast) |
| `api/routers/` | `screener.py`, `regime.py`, `narrative.py`, `pairs.py`, `onchain_activity.py`, `watchlist.py`, `perp.py` |
| `api/analytics/` | `indicators/`, `regime/`, `narrative/`, `cointegration/`, `onchain/`, `perp/` (pure reductions, volatility, markers and read-only series assembly), `screener_board.py` |
| `api/data/` | provider adapters, `cache.py`, `freshness.py`, refresh workers, and `perp/` local snapshot/history store plus bounded provider adapters |
| `api/models/` | pydantic response models per router |
| `api/scripts/` | refresh, backfill, snapshot, compute and diagnostic scripts; `BOOTSTRAP.md` runbook |
| `api/tests/` | pytest: `analytics/`, `data/`, `routers/`, `scripts/`, `deploy/`, including offline `tests/perp/` coverage |
| `api/data/cache/` | Parquet cache; Perp files live under the configured Perp root (default `<cache root>/perp`) and are local data, not committed |
| `deploy/` | PowerShell launchers and runbook for the home PC (`start-api.ps1`, `start-web.ps1`, `build-web.ps1`, `register-tasks.ps1`, `run-perp-collector.ps1`, `README.md`) |
| `.github/workflows/` | `ci.yml` plus five nightly snapshot/refresh jobs |
| `process/` | agent harness: context, protocols, plans, `MASTER-PLAN.md` registry, archive index |

## Runtimes and boundaries

| Runtime | Role | Boundary |
|---|---|---|
| Python 3.12, FastAPI, uvicorn (managed by `uv`) | All data fetching, caching and maths | Binds `127.0.0.1` in dev; on the home PC `start-api.ps1` binds the Tailscale IP; CORS is an explicit origin list |
| Next.js 15 App Router, React 19, TypeScript (managed by `pnpm`) | Pages, layout, non-chart UI, formatting | Never computes an indicator or statistic |
| Svelte 5 islands with LayerChart, built by vite (`build:islands`) | Charts only | Mounted into React pages via `island-loader.ts`; no ordinary UI in Svelte |

**Why two runtimes.** Cointegration, regime and statistical work (`statsmodels`, pandas) have no serious JavaScript equivalent; the good charting libraries are browser libraries. The split follows the maths. Charts moved from `lightweight-charts` to LayerChart islands on 01-10-26 (Direction D); the reason for the split did not change. Cost recorded then: island entry chunk 185 kB gzipped vs 54 kB before.

**Key libraries:** pandas, numpy, pandas-ta-classic, pydantic, httpx, statsmodels (Engle-Granger, Johansen, Benjamini-Hochberg), ccxt, duckdb, pyarrow; Tailwind 4 and Skeleton for styling. `arch` is deliberately not installed.

## Data flow

```
providers (ccxt/Hyperliquid, FRED, DefiLlama, LiqTide, Farside, CoinGecko,
           pytrends, Reddit, L2BEAT, growthepie)
   -> adapters (api/data/*_adapter.py: common shape, ok / unavailable / stale status)
   -> cache.py (Parquet files, read with DuckDB; atomic temp-then-rename writes)
   -> analytics (api/analytics/*: indicators, regime, narrative, cointegration, onchain)
   -> routers (api/routers/*, pydantic models in api/models/)
   -> web (web/lib/api clients -> React pages -> Svelte chart islands)
```

- **Writers:** request-time fetches (cache-first), manual scripts in `api/scripts/`, and the scheduled jobs in `.github/workflows/`.
- **Precompute:** pair statistics are computed offline by `compute_pairs.py` and only read by the router.
- **Archives:** sources that keep no history (narrative attention, LiqTide, chain growth) are snapshotted nightly and committed, because a missed day cannot be re-fetched.
- **Deployment:** the user's home PC, reached only over Tailscale; the web app is a built bundle, so any `web/` change needs a rebuild before it shows. Details: operating-instructions.md and `deploy/README.md`.

**Perp history path (RFC-002 S2, approved 20-11-26; evidence in the task harness):** source adapters write append-only funding-event and closed-day CSV under the Perp root; the separate S1 `metaAndAssetCtxs` snapshot remains forward-only. A shared history lock and per-file lock protect collection and appends. `api/scripts/collect_perp.py` has `hl-snapshot`, `daily`, and resumable `backfill` jobs with sidecars; the PowerShell launcher preserves the S1 default and does not register Scheduler tasks. `/api/perp/series` and `/api/perp/markers` read those stores plus the existing price cache; price reads use cache-only mode with refresh enqueue disabled. See `api/scripts/BOOTSTRAP.md` and `deploy/README.md`.

**Perp confirmation path (RFC-003 S3, offline verified; owner-approved hand-over):** `registry.py` loads immutable, explicit BTC-only model specifications from a call-time module list, empty by default. Suggestions use only the S2 closed-daily reader. `confirmation_log.py` appends canonical hash-chained local events under one no-takeover lock; it never repairs history. `pending.py` replays each model independently and validates a fresh registry/suggestion inside the append lock. `handover.py` emits only registered, approved, confirmed readings; suggestion changes and rejection never overwrite a confirmation. `/api/perp/models`, `/history`, `/handover` and the four JSON-only model actions expose this contract. The opinion log lives outside cache at `api/data/local/perp/confirmations.jsonl` (call-time `SCREENER_PERP_LOG_PATH` override), remains private/ignored, and must be preserved on migration. Network-boundary verification is deferred until before live activation; CORS is not authentication.

**Perp workbench path (RFC-004 S4 APPROVED_OFFLINE_WITH_CONCERNS, 21-11-26):** `/perp` is linked from navigation and home. `web/lib/api/perp.ts` feeds `PerpWorkbench.tsx`; `perp-view-model.ts` selects four default panes (price, funding across three venues, Bybit/Binance OI, RV10) and permits two removable extra panes. `perp-pane.svelte` uses one shared logical date-grid store for range and hover, with additive pan/zoom/window/reset methods that leave existing consumers' zoom behavior unchanged. Presets are 3M/6M/1Y/2Y/All; the page fetches the default year then older available history through `closed_through`. Ctrl/Cmd-wheel zooms; plain wheel scrolls. Drag/pinch and explicit navigation controls share the range. Equal plot padding aligns panes; only the last pane labels x ticks.

One overlay is drawn on the price pane using superimposed Charts with independent numeric y scales and a right axis B, not normalized units. A single aligned values map supplies both pane and overlay. Missing values stay missing; isolated points are dots. Markers come from the API for a currently displayed series (including the overlay) and clear when that source disappears. Readouts retain API units and raw numeric data attributes, date, source/as-of, staleness, reason, backfill/forward origin and derived/display-only flags; absent values say “no data”. The page shows closed UTC daily values only, not live data.

BTC model cards preserve the five API states and old confirmation/approval version facts. ETH has no model cards/actions and is display-only. Confirm/reject are pending-only; approval/withdrawal are separate explicit actions. Models, history and hand-over are reloaded independently and canonically after every action, including stale failures; there is no optimistic confirmed state. Missing/unreadable history or hand-over disables decisions and confirmed claims, without throwing away charts or successful model reads. The production registry remains empty.

**Synthetic browser boundary:** `seed_e2e_cache.py` writes sparse independent 730-day Perp fixtures through real daily/event/cache writers without replacing the established BTC/ETH OHLCV fixtures. Its manifest comes from real series/marker/model/hand-over builders and stored readbacks. Playwright isolates root/log and activates synthetic registry modules explicitly; neither the seeder nor a production default selects a fixture module. See `tests/all-tests.md` and `api/scripts/BOOTSTRAP.md` for commands and fail-closed disposable-root guards, including pre-wipe refusal of unmarked active or damaged history. Historical S4 regression matches the two accepted Narrative375px failures, not an all-green result; cached-data desktop/width walkthroughs and owner offline visual approval passed. S5 is owner-approved offline with concerns; physical phone/network proof remains deferred pre-live.

**S5 governance/removal boundary (APPROVED_OFFLINE_WITH_CONCERNS, 22-11-26):** D33 is the narrow owner-approved PERP exception; D32 stays separately assigned. Parent `api/tests/tooling_guards/test_perp_label_scope.py` scans tracked production worktree literals with token-local exceptions and lexical multiline controls; `web/e2e/perp-label-scope.spec.ts` shares `web/e2e/route-inventory.ts` with contrast and discovers planted/new filesystem routes. Final source/rendered proofs pass, not a universal dynamic-string guarantee. The authorized independent removal copy actually removes runtime/API/UI/activation and retires D33 there only; `api/data/seed_paths.py` retains generic no-follow/destructive-root safety and private/legacy-history protection. Parent feature remains intact. All original real Perp prefixes and absent logs are preserved. This is not future direction implementation, provider collection, data-deletion permission or framework resume; real models remain empty. Evidence and owner receipt: selected taskfolder `harness/rfc005-s5/`.

## Patterns and invariants

1. **One source of numerical truth.** Every number is computed in Python and sent as data. TypeScript formats and renders; two implementations of one calculation is the most likely way to get quietly wrong numbers.
2. **Providers behind adapters.** No route, component or analytics function calls a vendor directly. Swapping a provider is a one-file change.
3. **Free tiers are a constraint.** Fetching is cached and rate-limited in the adapter layer; assume every limit will be hit.
4. **Numbers are never silently wrong.** Insufficient data, failed convergence or a stale cache returns an explicit state the UI shows as such. No NaN, no zero-fill, no silently shortened lookback.
5. **Data, not verdicts.** Analytics return data and data-quality states; they do not return market calls (north-star.md).
6. **Atomic cache writes.** Parquet writes in `cache.py` go through a temp file and `os.replace`. Known exception: `etf_flows_adapter.merge_into_cache`.

**Naming:** kebab-case files in `web/`, PascalCase React components, snake_case in `api/`.

## Deeper docs (on demand)

- north-star.md: product direction, pages, non-goals.
- operating-instructions.md: commands, test tiers RT0-RT4, branch and merge rules.
- `process/context/data-sources/all-data-sources.md`: providers, limits, terms, library choices.
- `process/context/tests/all-tests.md`: test runners and known gaps.
- Feature guides: `process/features/*/_GUIDE.md`.
