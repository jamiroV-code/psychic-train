---
name: handover:freshness-integration
description: "API/Freshness integration handover for the Pair Trading session (RFC-003b, 06-12-26): exact merged SHAs, resolved shared files, runtime/cache/telemetry invariants, and future merge coordination"
date: 06-12-26
feature: pair-trading
---

# Freshness Integration Handover for Pair Trading (`RFC-003b`, 06-12-26)

Audience: the Pair Trading Claude/Codex session (Phases 05–09) and reviewers reconciling `claude/pair-trading-golive` with `claude/freshness-unified`.

## 1. Snapshot & Merge Provenance

- **Companion final handover (`main` = `357e5e70` / PR #253):** See `pair-trading-FINAL-HANDOVER_06-12-26.md` (go-live state 06-12-26: `main` merged `357e5e70`, live `pair_trading` cache in `C:\Users\jamir\Documents\my_site\api\data\cache\pair_trading\`, `mysite-pair-collector` and `mysite-pair-archive` registered under `DESKTOP-3QG46B4\jamir`, and orphan port-`8000` `uvicorn` warning on `Stop-ScheduledTask mysite-api`). `origin/main` (`357e5e70`) is synced into `claude/freshness-unified` (`afb0cba0`).
- **Source worktree:** `C:\Users\jamir\Documents\my_site-pair-trading` on branch `claude/pair-trading-golive` at `71607517d43d9bfbf2d7759af6989551b46d9f6c` (`fix(pair-trading): bar store opens and closes its own DuckDB connection`).
- **Untouched source guarantee:** `C:\Users\jamir\Documents\my_site-pair-trading` (`HEAD`, index, working tree) was **never modified** (verified identical before and after via `git status --short` and `git rev-parse HEAD`).
- **Non-destructive snapshot:** Captured via an isolated temporary `GIT_INDEX_FILE` (`read-tree 71607517` + the two uncommitted doc updates `process/features/pair-trading/backlog/perps-branch-merge-coordination_NOTE_27-11-26.md` and `process/features/pair-trading/pair-trading-HANDOVER_06-12-26.md`, excluding generated `web/e2e/.pair-trading-manifest.json`):
  - Snapshot tree SHA: `02744b563fb03bc1061f4d474e5bfd990031f6b8`
  - Preservation commit SHA (`refs/heads/claude/preserve-pair-trading-golive`): `04bcc9ec5b5fa439fc269d4626c56463db3ac5c5`
- **Merge commit on `claude/freshness-unified`:** `91a2537a` (`merge(pair-trading): merge claude/preserve-pair-trading-golive into claude/freshness-unified (RFC-003b Stage 1)`).

## 2. Resolved Conflicts & E2E Fixture Wiring

All 4 expected shared-file conflicts were resolved keeping both sides intact:

| File | Resolution on `claude/freshness-unified` |
|---|---|
| `api/main.py` | Added `from api.routers import pair_trading` and `app.include_router(pair_trading.router)` after `pairs.router`. Kept `FreshnessSupervisor` as the sole lifespan worker (no Pair Trading lifespan hook) and preserved `CORSMiddleware` `expose_headers=["X-Freshness-Revision", "X-Freshness-In-Flight"]`. |
| `web/islands/entry.js` | Kept `PairTradingScreen`, `PairTradingCoMovement`, and `PairTradingRatio` imports, key lists, and `mountPairTradingScreen` / `mountPairTradingCoMovement` / `mountPairTradingRatio` exports alongside extended `SIMPLE_LINES_KEYS`. |
| `web/e2e/route-inventory.ts` | Kept `/pair-trading`, `/pair-trading/pair`, and `/pair-trading/pair?long=AVAX&short=HBAR` alongside `resolveSignificantPairPath()` and existing routes (`/system` deferred to `RFC-004`). |
| `web/playwright.config.ts` | Added `"pair-trading-screen.spec.ts"` and `"pair-trading-pair.spec.ts"` to `testMatch` (`P16`). |

Additional E2E / git hygiene wiring applied in `RFC-003b`:
- `.gitignore`: added `web/e2e/.pair-trading-manifest.json` (`P16`).
- `api/tests/comparison_fixture.py`, `api/tests/comparison_e2e.py`, and `web/e2e/fixture-config.ts`: wired `PAIR_TRADING_IDENTITY_PATH`, `PAIR_TRADING_SOURCES_PATH`, `PAIR_TRADING_COLLECTOR="0"`, and `seed_e2e_pair_trading.main()` inside `comparison_e2e.seed()`.
- **Playwright clock (`P17`):** `web/e2e/pair-trading-screen.spec.ts` and `web/e2e/pair-trading-pair.spec.ts` remain on `@playwright/test` directly without `offline-fixture.ts`'s frozen `2026-11-27` clock so Pair Trading real-date anchors (`new Date()` / `datetime.now(timezone.utc).date()`) remain valid.

## 3. Invariants Phases 05–09 MUST Preserve

1. **Path convergence via `cache.cache_root()` (`P13`):**
   - All 7 `api/data/pair_trading/*.py` helpers (`bar_store.py`, `budget.py`, `coingecko_store.py`, `collector_heartbeat.py`, `fx_kraken.py`, `sources.py`, `supply_archive.py`) and all 5 `api/analytics/pair_trading/*.py` modules (`activity.py`, `co_movement.py`, `pair.py`, `pair_context.py`, `screen.py`) now call `cache.cache_root()` instead of reading `cache.CACHE_ROOT` directly.
   - **Rule for Phases 05–09:** Every new storage helper or cache-key site under `api/data/pair_trading/` or `api/analytics/pair_trading/` MUST use `cache.cache_root()` (never bare `cache.CACHE_ROOT`), so `SCREENER_DATA_ROOT` (`<DataRoot>/cache/pair_trading`), `SCREENER_CACHE_ROOT`, and `isolated_cache` never split.
2. **Independent `bar_store._connect()`:**
   - `api/data/pair_trading/bar_store.py::_connect()` remains an independent per-call UTC-pinned DuckDB connection (`with _connect() as conn:`). **NEVER** route `bar_store` through `cache._connect()`, which is a thread-cached connection on `claude/freshness-unified` (`test_bar_store_connection.py`).
3. **Atomic writes everywhere:**
   - Use `cache._atomic_to_parquet`, `cache._atomic_write_json`, `cache._atomic_write_bytes`, or `cache._replace_atomic` for all mutable file writes (never raw `os.replace(` or `.to_parquet(`; `api/scripts/pair_trading_unlock_review.py` was also aligned to `cache._atomic_write_bytes`). `supply_archive.py` retains `os.link` for first-write-wins immutability.
4. **CoinGecko Demo key launcher scrub (`P14`):**
   - `deploy/start-api.ps1` and `deploy/start-web.ps1` explicitly clear `$env:PAIR_TRADING_COINGECKO_DEMO_KEY` at startup (`Remove-Item Env:PAIR_TRADING_COINGECKO_DEMO_KEY -ErrorAction SilentlyContinue`), so neither API nor Next.js inherits a user-level `setx` key. Only `mysite-pair-collector` and `mysite-pair-archive` resolve it.
5. **Observe-only supervisor & telemetry contract (`P14`, `P18`):**
   - `api/data/dataset_registry.py` registers `domain="pair_trading"` with `RecoveryMode="observe_only"`, `retryable_manually=False`, and two specs: `pair_trading_collector` and `pair_trading_supply_archive`.
   - `FreshnessSupervisor` **never** schedules or executes `observe_only` datasets. Instead, `supervisor_adapters.sync_pair_trading_telemetry` passively reads:
     - `pair_trading/_collector/heartbeat.json` (`pid`, `started_at`, `last_tick`, `last_sweep`, `last_error`, `last_notice`, `stopped_at`) -> `supervisor_heartbeat` row `pair-collector`
     - `pair_trading/_status/<source_id>.json` (`last_success_at`, `unavailable_since`, `last_attempt_at`, `reason`)
     - `pair_trading/_budget/<host>.json` (`events`, `halt_until`, `month`, `month_used`, `header`) -> `rolling_budgets` rows `pt:<host>`
     - `pair_trading/supply/archive/<source_id>/<YYYY-MM-DD>/` -> `pair_trading_supply_archive` `last_bar_utc` / `data_day` / `permanent_gaps`
   - **Rule for Phases 05–09:** Keep those file schemas and paths intact. Any `error` or `reason` strings written there are mapped onto the closed set `PAIR_TRADING_CLOSED_CODES` (`sanitize_pair_trading_reason`), stripping raw `str(exc)`, OS paths, URLs, secrets, and `no_verdict` banned words (`VALUE_WORDS`, `COMOVE_WORDS`, `profit`, `loss`).
   - **API contract (`P18`):** `GET /api/freshness/summary` reports `"pair_trading"` with `retry_allowed: false` and `retry_blocked_reason: "observe-only"`; `POST /api/freshness/retry` on `domain="pair_trading"` or either dataset returns HTTP `409 Conflict`; `GET /api/system/status` surfaces `pair-collector`, `pair_trading_*` datasets, and `pt:*` budgets cleanly. `TelegramNotifier` escalates faults and includes them in the daily Brussels digest without leaking secrets or banned words.
6. **Frontend freshness & `no_verdict` boundaries (`RFC-004` integrated on `claude/freshness-unified`):**
   - `api/main.py` exposes `X-Freshness-Revision` and `X-Freshness-In-Flight` via CORS.
   - `web/app/layout.tsx` mounts root `<FreshnessProvider>` (`tick` decoupled at `60_000 ms` from `1_500 ms` `in_flight` fast-poll).
   - `web/app/pair-trading/layout.tsx` renders `<FreshnessStrip domain="pair_trading" />` with retry permanently disabled (`retry_blocked_reason: "observe-only"`, `"Observe-only (managed by external collector)"`) alongside `<SectionStatus />` and singular `<CoinGeckoAttribution />` (`toHaveCount(1)`).
   - `web/components/pair-trading/screen/{ScreenChart,ScreenProvider}.tsx`, `web/components/pair-trading/co-movement/{CoMoveBlock,CoMoveView,CoMoveProvider}.tsx`, and `web/components/pair-trading/pair/{PairCharts,PairView}.tsx` mount `<ChartStatus />` and subscribe to `dataVersion`, preserving zero `FORBIDDEN_WORDS`, zero `COMOVE_WORDS`, and zero banned `profit|loss` tokens.
   - `web/components/shell/AppNav.tsx` adds `/system` alongside `/pair-trading`; `web/e2e/route-inventory.ts` includes `/system` and `/bitcoin-context` while keeping all Pair Trading routes; `web/e2e/freshness-all-pages.spec.ts` keeps `/pair-trading*` un-frozen (`P17`, no `offline-fixture.ts` `2026-11-27` clock).
7. **Deployment & merge discipline (`P19`):**
   - Keep `deploy/pair-trading/*.ps1` and `README-archive.md` ASCII + LF-only (`b"\r\n" not in raw`), and keep `mysite-pair-archive` manual / out of `deploy/register-tasks.ps1` (`test_collector_deploy.py`, `test_supply_archive_launcher.py`).
   - Any future Pair Trading phases (05–09) should land on top of or rebase onto `claude/freshness-unified` / `main` cleanly without reverting `cache.cache_root()`, `comparison_fixture.py` / `comparison_e2e.py` wiring, or `observe_only` supervisor integration.
