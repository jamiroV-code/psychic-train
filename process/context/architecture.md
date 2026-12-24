---
name: context:architecture
description: "Essential architecture of my_site: repo layout, runtimes and their boundaries, data flow from providers to pages, and the patterns every change must keep."
keywords: architecture, layout, repository structure, stack, runtimes, fastapi, nextjs, svelte, islands, layerchart, adapters, cache, parquet, duckdb, data flow, patterns, invariants
date: 24-12-26
---

# Architecture

**Two halves split by the maths: a Python API (FastAPI) computes every number; a Next.js web app renders them, with charts as Svelte islands. Data comes from providers through adapters into a Parquet cache, then through analytics and routers to the pages.** Product direction: north-star.md. Commands and test rules: operating-instructions.md.

Carved out of all-context.md on 03-10-26. The earlier long-form layout, stack and pattern text is preserved in git history and in context-changelog.md.

## Repo layout

| Path | Holds |
|---|---|
| `web/app/` | Next.js App Router pages: `/` (Direction home), `screener/`, `equities/`, `regime/`, `bitcoin-context/`, `narrative/`, `pairs/` (plus `pairs/[a]/[b]/`), `onchain/`, `perp/`, `pair-trading/` (plus `pair-trading/pair/`), `system/`, and root `layout.tsx` |
| `web/components/` | React components per page (`direction/`, `screener/`, `equities/`, `regime/`, `bitcoin-context/`, `narrative/`, `pairs/`, `onchain/`, `perp/`, `pair-trading/`, `system/`), plus `freshness/` (`FreshnessProvider`), `chart/` (`ChartStatus`, `MiniChart`), `shell/` (`AppNav`), `brand/` (`OwlMark`) |
| `web/islands/` | Svelte 5 chart islands (LayerChart): regime, narrative, onchain, spread chart, Perp pane, Pair Trading (`PairTradingScreen`, `PairTradingCoMovement`, `PairTradingRatio`), shared panel sync |
| `web/lib/chart-viewport.ts` | custom chart viewport: Ctrl/Cmd+wheel and pinch zoom, drag pan, double-click reset; vector axis text over Canvas lines; `screener/SpaghettiChart.tsx` replaced the relative-performance chart |
| `web/lib/` | API clients (`api/`), types (`types/freshness.ts`, etc.), `live-poll.ts`, `refresh-strip.ts`, `chart-freshness.ts`, `same-data.ts`, `island-loader.ts`, view models, and `freshness-coverage-guard.test.ts` |
| `web/e2e/` | Playwright specs (screener, regime, narrative, pairs, onchain, Perp, Pair Trading, `freshness-all-pages.spec.ts`, `system-status.spec.ts`, `route-inventory.ts`, contrast) |
| `api/routers/` | `direction.py`, `screener.py`, `equities.py`, `regime.py`, `bitcoin_context.py`, `narrative.py`, `attention.py`, `discovery.py`, `pairs.py`, `onchain_activity.py`, `perp.py`, `pair_trading/{screen,pair,collection,universe,timeline,headlines,conditions,supply,export}.py`, `freshness.py`, `system.py`, `refresh.py`, `watchlist.py`, `baskets.py`, `chart_markers.py`, `layout.py`, `symbols.py` |
| `api/analytics/` | `indicators/`, `regime/`, `narrative/`, `attention/`, `cointegration/`, `onchain/`, `perp/`, `pair_trading/`, `direction.py`, `htf_view.py`, `screener_board.py`, `equities_board.py`, `chart_health.py` |
| `api/data/` | provider adapters, `cache.py` (atomic swaps + `data_root()`/`cache_root()`), `freshness_supervisor.py`, `supervisor_store.py`, `supervisor_adapters.py`, `dataset_registry.py`, `circuit_breaker.py`, `freshness_calendars.py`, `staging_quarantine.py`, `telegram_notifier.py`, `pair_trading/` (incl. independent `bar_store.py`), `perp/` |
| `api/models/` | pydantic response models per router (`freshness.py`, `screener.py` `ChartHealth`, etc.) |
| `api/scripts/` | refresh, backfill, snapshot, compute, `probe_api_health.py`, `route_feeder.py`, and diagnostic scripts; `BOOTSTRAP.md` runbook |
| `api/tests/` | pytest: `analytics/`, `data/`, `routers/`, `scripts/`, `deploy/`, `pair_trading/`, `perp/`, `tooling_guards/` (incl. `test_freshness_coverage_guards.py`) |
| `<SCREENER_DATA_ROOT>` | External runtime root (Windows `%LOCALAPPDATA%\my_site\data`, Linux `/var/lib/my_site`): `cache/`, `state/supervisor.sqlite3` (WAL), `htf/`, `htf-budget/`, `direction/`, `perp/`, `quarantine/`, `logs/` |
| `deploy/` | Single-checkout PowerShell launchers (`start-api.ps1`, `start-web.ps1`, `start-collector.ps1`, `build-web.ps1`, `watch-api.ps1`, `set-telegram-key.ps1`, `migrate-data-root.ps1`, `register-tasks.ps1`), `pair-trading/`, `systemd/` (`mysite-{api,web,collector}.service`), `README.md` |
| `.github/workflows/` | `ci.yml` only; no data collection on GitHub (D-36, guarded by `test_no_github_data_jobs.py`) |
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
           pytrends, L2BEAT, growthepie, LSE, GDELT; narrative:
           Monid, GitHub, YouTube, Farcaster, Telegram, news feeds, DexScreener,
           Binance, Bybit and OKX open interest)
   -> adapters (api/data/*_adapter.py: common shape, ok / unavailable / stale status)
   -> cache.py (Parquet files, read with DuckDB; atomic temp-then-rename writes)
   -> analytics (api/analytics/*: indicators, regime, narrative, cointegration, onchain)
   -> routers (api/routers/*, pydantic models in api/models/)
   -> web (web/lib/api clients -> React pages -> Svelte chart islands)
```

- **Writers:** request-time fetches (cache-first), manual scripts in `api/scripts/`, the PC freshness supervisor, and PC scheduled tasks (`mysite-attention-refresh`, `mysite-attention-voices`, `mysite-narrative-bot`, `mysite-pair-collector`, `mysite-pair-archive`).
- **Precompute:** pair statistics are computed offline by `compute_pairs.py` and only read by the router.
- **Archives:** sources that keep no history (narrative attention, LiqTide, chain growth) are snapshotted on the PC into the data root, because a missed day cannot be re-fetched.
- **Deployment:** the user's home PC, reached only over Tailscale; the web app is a built bundle, so any `web/` change needs a rebuild before it shows. Details: operating-instructions.md and `deploy/README.md`.

**Perp history path (RFC-002 S2, approved 20-11-26; evidence in the task harness):** source adapters write append-only funding-event and closed-day CSV under the Perp root; the separate S1 `metaAndAssetCtxs` snapshot remains forward-only. A shared history lock and per-file lock protect collection and appends. `api/scripts/collect_perp.py` has `hl-snapshot`, `daily`, and resumable `backfill` jobs with sidecars; the PowerShell launcher preserves the S1 default and does not register Scheduler tasks. `/api/perp/series` and `/api/perp/markers` read those stores plus the existing price cache; price reads use cache-only mode with refresh enqueue disabled. See `api/scripts/BOOTSTRAP.md` and `deploy/README.md`.

**Perp confirmation path (RFC-003 S3, offline verified; owner-approved hand-over):** `registry.py` loads immutable, explicit BTC-only model specifications from a call-time module list, empty by default. Suggestions use only the S2 closed-daily reader. `confirmation_log.py` appends canonical hash-chained local events under one no-takeover lock; it never repairs history. `pending.py` replays each model independently and validates a fresh registry/suggestion inside the append lock. `handover.py` emits only registered, approved, confirmed readings; suggestion changes and rejection never overwrite a confirmation. `/api/perp/models`, `/history`, `/handover` and the four JSON-only model actions expose this contract. The opinion log lives outside cache at `api/data/local/perp/confirmations.jsonl` (call-time `SCREENER_PERP_LOG_PATH` override), remains private/ignored, and must be preserved on migration. Network-boundary verification is deferred until before live activation; CORS is not authentication.

**Perp workbench path (RFC-004 S4 APPROVED_OFFLINE_WITH_CONCERNS, 21-11-26):** `/perp` is linked from navigation and home. `web/lib/api/perp.ts` feeds `PerpWorkbench.tsx`; `perp-view-model.ts` selects four default panes (price, funding across three venues, Bybit/Binance OI, RV10) and permits two removable extra panes. `perp-pane.svelte` uses one shared logical date-grid store for range and hover, with additive pan/zoom/window/reset methods that leave existing consumers' zoom behavior unchanged. Presets are 3M/6M/1Y/2Y/All; the page fetches the default year then older available history through `closed_through`. Ctrl/Cmd-wheel zooms; plain wheel scrolls. Drag/pinch and explicit navigation controls share the range. Equal plot padding aligns panes; only the last pane labels x ticks.

One overlay is drawn on the price pane using superimposed Charts with independent numeric y scales and a right axis B, not normalized units. A single aligned values map supplies both pane and overlay. Missing values stay missing; isolated points are dots. Markers come from the API for a currently displayed series (including the overlay) and clear when that source disappears. Readouts retain API units and raw numeric data attributes, date, source/as-of, staleness, reason, backfill/forward origin and derived/display-only flags; absent values say “no data”. The page shows closed UTC daily values only, not live data.

BTC model cards preserve the five API states and old confirmation/approval version facts. ETH has no model cards/actions and is display-only. Confirm/reject are pending-only; approval/withdrawal are separate explicit actions. Models, history and hand-over are reloaded independently and canonically after every action, including stale failures; there is no optimistic confirmed state. Missing/unreadable history or hand-over disables decisions and confirmed claims, without throwing away charts or successful model reads. The production registry remains empty.

**Synthetic browser boundary:** `seed_e2e_cache.py` writes sparse independent 730-day Perp fixtures through real daily/event/cache writers without replacing the established BTC/ETH OHLCV fixtures. Its manifest comes from real series/marker/model/hand-over builders and stored readbacks. Playwright isolates root/log and activates synthetic registry modules explicitly; neither the seeder nor a production default selects a fixture module. See `tests/all-tests.md` and `api/scripts/BOOTSTRAP.md` for commands and fail-closed disposable-root guards, including pre-wipe refusal of unmarked active or damaged history. Historical S4 regression matches the two accepted Narrative375px failures, not an all-green result; cached-data desktop/width walkthroughs and owner offline visual approval passed. S5 is owner-approved offline with concerns; physical phone/network proof remains deferred pre-live.

**S5 governance/removal boundary (APPROVED_OFFLINE_WITH_CONCERNS, 22-11-26):** D33 is the narrow owner-approved PERP exception; D32 stays separately assigned. Parent `api/tests/tooling_guards/test_perp_label_scope.py` scans tracked production worktree literals with token-local exceptions and lexical multiline controls; `web/e2e/perp-label-scope.spec.ts` shares `web/e2e/route-inventory.ts` with contrast and discovers planted/new filesystem routes. Final source/rendered proofs pass, not a universal dynamic-string guarantee. The authorized independent removal copy actually removes runtime/API/UI/activation and retires D33 there only; `api/data/seed_paths.py` retains generic no-follow/destructive-root safety and private/legacy-history protection. Parent feature remains intact. All original real Perp prefixes and absent logs are preserved. This is not future direction implementation, provider collection, data-deletion permission or framework resume; real models remain empty. Evidence and owner receipt: selected taskfolder `harness/rfc005-s5/`.

## Freshness, Self-Healing & Single-Checkout Topology (06-12-26)

- **Unified `FreshnessSupervisor` & SQLite WAL telemetry (`supervisor.sqlite3`):** `api/main.py` runs `FreshnessSupervisor` (`threading.Thread` + `Event` + priority `heapq`) against `<SCREENER_DATA_ROOT>/state/supervisor.sqlite3` (WAL mode, 9 tables: `dataset_state`, `job_checkpoints`, `circuit_breakers`, `rolling_budgets`, `first_seen_audit`, `alert_state`, `quarantine_log`, `supervisor_events`, `supervisor_heartbeat`). Deadlines, market calendars (`XNYS` weekends/holidays, 2-business-day macro lags), and rolling budgets use UTC; retry/cooldown waits use `time.monotonic()`.
- **External `SCREENER_DATA_ROOT` containment:** `cache.data_root()` and `cache.cache_root()` resolve in strict order: `cache.CACHE_ROOT != cache.DEFAULT_CACHE_ROOT` (preserving `isolated_cache` tests) -> explicit `SCREENER_CACHE_ROOT` -> `SCREENER_DATA_ROOT` -> OS user-local default. Sibling stores (`cache/`, `htf/`, `htf-budget/`, `direction/`, `perp/`, `state/`, `quarantine/`, `logs/`) resolve under `SCREENER_DATA_ROOT` outside version control; `quarantine_path` values in `supervisor.sqlite3` are strictly relative.
- **Creator-pause cascade & `observe_only` Pair Trading bridge:** `DatasetSpec` and `WorkerSpec` in `api/data/dataset_registry.py` define plain-English `display_name`, `report_group`, `serves_sections`, and dependency edges resolved by `resolve_system_states()` (topological sort with `CycleError` check, merging defaults + `<SCREENER_DATA_ROOT>/state/system_toggles.json` + `SCREENER_DISABLED_SYSTEMS`). Turned-off systems (`turned_off_manual` / `turned_off_cascade`) are never scheduled, tripped, or paged; `attention_collector.py` and `route_feeder.py` exit `0` cleanly when paused. `pair_trading` is registered as `recovery_mode="observe_only"` (`supervisor_adapters.sync_pair_trading_telemetry` reads collector/archive files passively with closed error-code sanitization; `POST /api/freshness/retry` returns HTTP `409`). `api/data/pair_trading/bar_store.py::_connect()` stays an independent per-call UTC-pinned DuckDB connection and never calls `cache._connect()`.
- **Grouped `TelegramNotifier`, DPAPI secrets & dead-API watchdog:** `api/data/telegram_notifier.py` sends redacted alerts (tokens, chat IDs, URLs, and local paths scrubbed; `httpx.Client(follow_redirects=False)`) only after hysteresis + dedup, respects `23:00–07:00 Europe/Brussels` quiet hours for warnings, sends one recovery notice, and sends one daily Brussels morning digest. On Windows, `%LOCALAPPDATA%\my_site\telegram.dat` (DPAPI via `deploy/set-telegram-key.ps1` + `Import-TelegramConfig`) is loaded **only** by `start-api.ps1` and `watch-api.ps1`; `api/scripts/probe_api_health.py` + `deploy/watch-api.ps1` probe `/api/health` + `supervisor_heartbeat`, clear orphan port-8000 listeners via `Stop-ApiPortListener`, and restart `mysite-api`.
- **Single-checkout 2-core + collector topology:** Canonical checkout runs `mysite-api` (FastAPI + `FreshnessSupervisor`) and `mysite-web` (`next start`), plus optional `mysite-collector` (paused by creator) and separate Pair Trading `mysite-pair-collector` / manual `mysite-pair-archive`, with portable `deploy/systemd/mysite-{api,web,collector}.service` units (`0600` `EnvironmentFile=`) for 24/7 Linux hosting.
- **Unified frontend freshness:** Root `FreshnessProvider` (`web/app/layout.tsx`) polls `GET /api/freshness/summary` (`60_000 ms` `tick` decoupled from `1_500 ms` `in_flight` fast-poll), updates `dataVersion` on `freshness_revision` or completion (`X-Freshness-Revision` / `X-Freshness-In-Flight` response headers), and pairs `<FreshnessStrip />` across all 11 app pages + `/system` with expandable `<ChartStatus />` (`Source`, `As of`, `Fetched`, `Reason`) without masking `chart_health.fetched_at` in `shareStructure`.

## Platform Integration Contract for Any New Feature / Database / Collector

Enforced mechanically in CI by `api/tests/tooling_guards/test_freshness_coverage_guards.py` and `web/lib/__tests__/freshness-coverage-guard.test.ts` ("nothing gets worse, only better"):

1. **Every new backend page router (`api/routers/*.py`)** must be added to `PAGE_ROUTER_CONTRACTS` (or `UTILITY_ROUTERS` if non-page), map to registered `DatasetSpec`(s) in `api/data/dataset_registry.py`, and emit `ChartHealth` / `chart_health` (or `generated_at` + `sources` for `observe_only` domains).
2. **Every new `DatasetSpec` / `WorkerSpec`** must declare non-empty plain-English `display_name`, `report_group`, `serves_sections`, acyclic dependencies (`CycleError`-free), and zero banned verdict/stance tokens (`aggressive`, `delta-neutral`, `passive`, `bullish`, `bearish`).
3. **Every new `web/app/**/page.tsx` route** must mount `<FreshnessStrip />` (directly, via layout, or via its root view component), and **every new `*Chart.tsx` component** must mount `<ChartStatus />`.
4. **All new storage helpers** under `api/data/` and `api/analytics/` must resolve paths via `cache.cache_root()` or `cache.data_root()` (never bare `cache.CACHE_ROOT` or `Path(__file__).resolve().parents[...]` path hacks) and perform mutable writes through `cache._replace_atomic`, `cache._atomic_write_bytes`, `cache._atomic_write_json`, or `cache._atomic_to_parquet` (never raw `os.replace(` or `.to_parquet(` outside `api/data/cache.py`).
5. **Database & Telegram boundaries:** Reuse `cache._connect()` or `SupervisorStore` instead of adding new `sqlite3.connect(` / `duckdb.connect(` call sites outside the explicit allowlist (and never route `pair_trading/bar_store.py` through `cache._connect()`); never reference `api.telegram.org` outside `api/data/telegram_notifier.py`.

## Patterns and invariants

1. **One source of numerical truth.** Every number is computed in Python and sent as data. TypeScript formats and renders; two implementations of one calculation is the most likely way to get quietly wrong numbers.
2. **Providers behind adapters.** No route, component or analytics function calls a vendor directly. Swapping a provider is a one-file change.
3. **Free tiers are a constraint.** Fetching is cached and rate-limited in the adapter layer; assume every limit will be hit.
4. **Numbers are never silently wrong.** Insufficient data, failed convergence or a stale cache returns an explicit state the UI shows as such. No NaN, no zero-fill, no silently shortened lookback.
5. **Data, not verdicts.** Analytics return data and data-quality states; they do not return market calls (north-star.md).
6. **Atomic cache writes.** All mutable Parquet/JSON/file writes go through `api/data/cache.py` atomic helpers (`_replace_atomic`, `_atomic_to_parquet`, `_atomic_write_bytes`) with Windows `PermissionError` retry, enforced by `test_freshness_coverage_guards.py`.
7. **LLM narrative onboarding (07-12-26).** The model only drafts; the owner approves in Telegram. Approved choices live in PC-local files under `<data root>/llm_onboarding/approved/` (outside the checkout, never committed, never written by GitHub jobs); the owner files in `api/data/` always win and are never edited by software. The narrative loaders merge the approved layer only on their default-path call. Provider hosts (`api.cloudflare.com`, `api.groq.com`) appear only in `api/data/attention/llm_client.py`; `api.telegram.org` still only in `telegram_notifier.py`; `llm_*` modules never start a subprocess or a repository command. All enforced by `test_freshness_coverage_guards.py`. The feature switch is `api/data/llm_onboarding.json` `mode` (`off` | `shadow` | `live`).

**Naming:** kebab-case files in `web/`, PascalCase React components, snake_case in `api/`.

## Deeper docs (on demand)

- north-star.md: product direction, pages, non-goals.
- operating-instructions.md: commands, test tiers RT0-RT4, branch and merge rules.
- `process/context/data-sources/all-data-sources.md`: providers, limits, terms, library choices.
- `process/context/tests/all-tests.md`: test runners and known gaps.
- Feature guides: `process/features/*/_GUIDE.md`.
