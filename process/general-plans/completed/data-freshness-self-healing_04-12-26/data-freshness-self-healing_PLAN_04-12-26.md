# Data Freshness, Self-Healing & Server Organization — Implementation Plan

**Date**: 04-12-26
**Complexity**: COMPLEX (Multi-phase — 7 sequential phases: `RFC-000` reconciliation + `RFC-001`–`RFC-003`, `RFC-003b` Pair Trading convergence, `RFC-004`, `RFC-005`)
**Status**: ✅ VERIFIED (Archived 06-12-26)
**SPEC**: `process/general-plans/completed/data-freshness-self-healing_04-12-26/data-freshness-self-healing_SPEC_04-12-26.md`
**Context Anchors**: `process/context/all-context.md`, `process/context/architecture.md`, `process/context/operating-instructions.md`, `process/context/tests/all-tests.md`

> **TL;DR**: First reconcile all 5 live checkouts/worktrees into one canonical branch (`RFC-000`), build one declarative `FreshnessSupervisor` (`threading` + `Event` + priority `heapq`) backed by `<SCREENER_DATA_ROOT>/state/supervisor.sqlite3` (WAL), additive `chart_health` across all 9 routers + `X-Freshness-*` mutation headers (`RFC-001`–`RFC-003`), then merge **Pair Trading** (`claude/pair-trading-golive`) via `RFC-003b` with `cache.cache_root()` convergence and `observe_only` telemetry (`bar_store._connect()`, `no_verdict` safe), followed by root `FreshnessProvider` (`60s` idle `tick` / `1.5s` `in_flight` fast-poll decoupled from `tick`) + `<FreshnessStrip />` + `<ChartStatus />` across all 11 app pages + `/system` (`RFC-004`), DPAPI/`0600`-secured `httpx` Telegram escalation & daily Brussels digest, architectural fitness guards, and single-checkout 2-core-process (+ optional collector & Pair Trading archive/collector) deployment (`RFC-005`).

---

## Quick Links

- [Overview](#overview)
- [Phase Completion Rules](#phase-completion-rules)
- [Execution Brief](#execution-brief)
- [Phased Execution Workflow](#phased-execution-workflow)
- [Architecture Decisions (Locked & Hardened)](#architecture-decisions-locked--hardened)
- [Public Contracts](#public-contracts)
- [Touchpoints](#touchpoints)
- [Blast Radius](#blast-radius)
- [Phased Delivery Plan & RFCs (`RFC-000` .. `RFC-005`, incl. `RFC-003b`)](#phased-delivery-plan--rfcs)
- [Verification Evidence & Test Coverage Plan](#verification-evidence--test-coverage-plan)
- [Test Infra Improvement Notes](#test-infra-improvement-notes)
- [Resume and Execution Handoff](#resume-and-execution-handoff)
- [Validate Contract](#validate-contract)

---

## Overview

`my_site` currently suffers from two coupled structural problems:

1. **Fragmented freshness & fragile collection:** Only `/screener` and `/equities` run continuous workers (`refresh_worker.py`, `equities_refresh.py`) and render `FreshnessStrip`; `spot_volume_refresh.py` and `attention_pc_refresh.py` run separate loops; `refresh_htf.py`, `collect_perp.py`, `compute_pairs.py`, `snapshot_narrative.py`, `snapshot_liqtide.py`, and `snapshot_chain_growth.py` are external scripts or GitHub cron jobs. There is no unified dataset registry, no shared persistent circuit breaker or step-level checkpointing, no calendar-aware gap healer across all feeds, and inconsistent per-chart `ChartHealth` across the 9 pages (`/` Direction home, `/screener`, `/equities`, `/regime`, `/bitcoin-context`, `/narrative`, `/pairs`, `/onchain`, `/perp`).
2. **Fragmented host topology & uncommitted worktrees:** On the owner's Windows PC, 6 processes run across multiple checkouts with uncommitted local state across 5 directories (`my_site`: 164, `comparison-live-20261128`: 58, `my_site-perp-stance-s1`: 18, `my_site-perp-stance-s1-verify`: 7, `mysite-feeder`: 113), mixing runtime caches inside git-tracked paths and relying on Windows-specific scheduled scripts for jobs that should run inside one portable supervisor.

This plan delivers all 20 Acceptance Criteria (`AC1`–`AC20`) from `data-freshness-self-healing_SPEC_04-12-26.md` — plus Option 1 convergence for **Pair Trading** (`claude/pair-trading-golive`) — across 7 sequential, independently verifiable phases:

- **Phase 0 (`RFC-000`):** Pre-Execution Worktree & Branch Reconciliation — preserve and merge all 5 checkouts onto one canonical reconciled branch (`claude/freshness-unified` or reconciled base), preserve `test_cli_guard.py:89` `os.path.normcase(...)` and `CLAUDE.md`/`AGENTS.md` `ENTRY-SET` parity, and confirm baseline green tests before any feature code begins.
- **Phase 1 (`RFC-001`):** Core Telemetry Store (`supervisor.sqlite3`), Declarative Dataset Registry, Step Checkpointing, Persistent Circuit Breakers, Calendar/Lag Profiles, `htf_store`/`direction_store`/`data_root()` containment fixes, `isolated_cache` + Telegram env isolation, and Staging/Quarantine/Schema-Drift/First-Seen Audit Primitives (`api/`).
- **Phase 2 (`RFC-002`):** Unified `FreshnessSupervisor` (`threading` + `Event` + `heapq`), Adapter & Worker Migration (including `fred_adapter`/`defillama_adapter` `cached_reads_only()`, `pairs_response` lock + atomic swap, per-provider HTF checkpoints before `reserve_etf_request()`, worker-thread `collect_perp`, `direction` & `route_feeder` heartbeat), Gap Healing, DAG Propagation, External `SCREENER_DATA_ROOT` Atomic Writers, and Redacted `httpx` Telegram Escalation & Daily Brussels Digest (`api/`).
- **Phase 3 (`RFC-003`):** Unified API Freshness & System Endpoints (`/api/freshness/summary`, `/api/freshness/retry`, `/api/system/status`), Additive Optional `chart_health: ChartHealth | None = None` Across All 9 Routers + Legacy Worker Bridges + `X-Freshness-Revision`/`X-Freshness-In-Flight` Response Headers on Mutation Endpoints (`api/` + `web/lib/types/`).
- **Phase 3b (`RFC-003b`):** Pair Trading Branch Merge (`claude/pair-trading-golive`), Path Compatibility & Observe-Only Convergence — non-destructively snapshot and merge `my_site-pair-trading` into `claude/freshness-unified`, resolve the 4 shared-file conflicts (`api/main.py`, `web/islands/entry.js`, `web/e2e/route-inventory.ts`, `web/playwright.config.ts`), migrate all 7 `api/data/pair_trading/*.py` `cache.CACHE_ROOT` references to `cache.cache_root()` (keeping `bar_store._connect()` independent and UTC-pinned), register `"pair_trading"` as `recovery_mode="observe_only"` in `dataset_registry`/`supervisor_store`/`/api/freshness/summary`/`/api/system/status`/Telegram digest (with HTTP `409` on manual retry), and preserve `test_no_verdict_contract.py` + `test_collector_deploy.py` + `test_supply_archive_launcher.py`.
- **Phase 4 (`RFC-004`):** Unified Web Freshness Standard — Root `FreshnessProvider` (`60_000 ms` idle `tick` / decoupled `1_500 ms` `in_flight` fast-poll bumping `dataVersion` only on `freshness_revision` change or `in_flight` `true -> false`), `<FreshnessStrip />` on all 11 app pages (`/`, `/screener`, `/equities`, `/regime`, `/bitcoin-context`, `/narrative`, `/pairs`, `/onchain`, `/perp`, `/pair-trading`, `/pair-trading/pair`) + `/system`, `<ChartStatus />` on all charts (keeping `BtcLegChart` instrumented yet unmounted on `/screener`, and keeping `<CoinGeckoAttribution />` `toHaveCount(1)` and zero `FORBIDDEN_WORDS` on `/pair-trading*`), `shareStructure` non-masking of `chart_health.fetched_at`, `/system` live operations view, and E2E suite (`web/`).
- **Phase 5 (`RFC-005`):** Architectural Fitness Guards (`api/tests/tooling_guards/` + `web/` Vitest/TS guards, supporting `observe_only` and verifying `pair_trading` routes/charts/atomic writes), OS Dead-API Watchdog Probe (`probe_api_health.py` + `deploy/watch-api.ps1`), DPAPI/EnvironmentFile Telegram credential plumbing (`set-telegram-key.ps1` + `Import-TelegramConfig`), Non-Destructive Cache Migration (`robocopy /E /COPY:DAT /DCOPY:T`) & Single-Checkout 24/7 Process Consolidation (`deploy/`, `deploy/pair-trading/`, `deploy/systemd/`, `BOOTSTRAP.md`, and RT4 `vc-risk-evidence-pack`).

---

## Phase Completion Rules

A phase is NOT complete until:

1. **Integration Test** - Works with other system pieces
2. **Manual Test** - User can perform the action
3. **Data Verification** - Database/state changes confirmed
4. **Error Handling** - Failure cases handled gracefully
5. **User Confirmation** - User says "it works"

Status meanings:
- ⏳ PLANNED - Not started
- 🔨 CODE DONE - Written but not E2E tested
- 🧪 TESTING - Currently being tested
- ✅ VERIFIED - Tested AND confirmed working
- 🚧 BLOCKED - Has issues

After each phase, document:
- [x] What was tested manually
- [x] Data verified in DB (show query + result)
- [x] Errors encountered and fixed
- [x] User confirmation received

---

## Execution Brief

### Phase 0 (`RFC-000`): Pre-Execution Worktree & Branch Reconciliation
- **What happens:** Snapshot/commit and reconcile all uncommitted changes across the 5 active checkouts (`my_site`: 164, `comparison-live-20261128`: 58, `my_site-perp-stance-s1`: 18, `my_site-perp-stance-s1-verify`: 7, `mysite-feeder`: 113) onto one canonical branch (`claude/freshness-unified`), preserving `api/tests/tooling_guards/test_cli_guard.py:89` (`os.path.normcase(...)`) and syncing `CLAUDE.md`/`AGENTS.md` `ENTRY-SET` byte-identical parity.
- **Integration points:** Ensures all 9 pages, `route_feeder`, `htf`, `perp`, `direction`, and `comparison` changes exist in ONE checkout before `RFC-001` begins.
- **Test:** Run baseline `uv run --project api python -m pytest api/ -q`, `pnpm --filter web test`, `pnpm --filter web exec tsc --noEmit --incremental false`, `cd web && pnpm build:islands`.
- **Verify:** `git status --short` clean on the reconciled canonical checkout; `CLAUDE.md` and `AGENTS.md` `ENTRY-SET` blocks identical.
- **Done when:** All baseline suites pass on the single reconciled branch and user confirms readiness to enter `RFC-001`.

### Phase 1 (`RFC-001`): Telemetry Store, Registry, Checkpoints, Breakers & Validation Primitives
- **What happens:** Build the SQLite WAL telemetry database (`<SCREENER_DATA_ROOT>/state/supervisor.sqlite3`), declarative `DatasetSpec` registry, step-level checkpoint manager, persistent circuit breaker with hysteresis & monotonic cooldown, UTC/market-calendar staleness & gap engine, staging/quarantine/schema-drift/first-seen audit helpers, and fix `htf_store.private_root()`, `direction_store.database_path()`, `data_root()` precedence (`CACHE_ROOT != DEFAULT_CACHE_ROOT` before `SCREENER_DATA_ROOT`), and `api/tests/conftest.py` isolation.
- **Integration points:** Wraps `api/data/cache.py` atomic primitives (`_replace_atomic`), preserves `budget.sqlite3` 24h ETF rolling ledger semantics inside `rolling_budgets`, and allows sibling `<SCREENER_DATA_ROOT>/{cache,htf,direction,perp,state,quarantine,logs}` directories without raising `StoreError` or `HistoryError`.
- **Test:** Run `uv run --project api python -m pytest api/tests/data/test_supervisor_store.py api/tests/data/test_freshness_calendars.py api/tests/data/test_circuit_breaker.py api/tests/data/test_quarantine_staging.py -q`.
- **Verify:** Inspect `supervisor.sqlite3` schema tables (`dataset_state`, `job_checkpoints`, `circuit_breakers`, `rolling_budgets`, `first_seen_audit`, `alert_state`, `quarantine_log`, `supervisor_heartbeat`) and confirm WAL mode + `quarantine_path` strictly relative + zero live cache touches.
- **Done when:** All Phase 1 unit/contract tests pass and user confirms Phase 1 state verification.

### Phase 2 (`RFC-002`): Unified `FreshnessSupervisor`, Adapter Migration, Gap Healing, DAG & Telegram
- **What happens:** Implement `FreshnessSupervisor` (`threading` + `Event` + priority `heapq`), migrate all workers/adapters (`refresh_worker`, `equities_refresh`, `spot_volume_refresh`, HTF per-provider checkpointed steps before `reserve_etf_request()`, worker-thread `collect_perp`, `fred_adapter`/`defillama_adapter` `cached_reads_only()`, locked/atomic `pairs_response.compute_and_persist()`, `direction`, `route_feeder` heartbeat, optional read-only `gh_snapshot_sync`), harden remaining `os.replace` callers while preserving `test_cache_atomic_writes.py:164` (`.to_parquet(` count == 1), and add `httpx` Telegram escalation (with `follow_redirects=False` and URL/token redaction) + daily Brussels morning digest.
- **Integration points:** Replaces the 4 separate `start_from_env()` calls in `api/main.py` lifespan with unified supervisor startup/shutdown while keeping legacy worker bridges and `SCREENER_REFRESH_WORKER=0` test isolation intact.
- **Test:** Run `uv run --project api python -m pytest api/tests/data/test_freshness_supervisor.py api/tests/data/test_telegram_notifier.py api/tests/data/test_dag_propagation.py api/tests/data/test_atomic_concurrency.py -q`, then `uv run --project api python -m pytest api/ -q`.
- **Verify:** Query `dataset_state`, `job_checkpoints`, `quarantine_log`, `alert_state`, and `supervisor_heartbeat` in an isolated temp `SCREENER_DATA_ROOT` after simulated crash/restart, SQLite `BUSY` 2-writer contention, gap recovery, and mocked Telegram dispatch.
- **Done when:** All backend tests pass with zero live network/Telegram calls and user confirms Phase 2 verification.

### Phase 3 (`RFC-003`): Unified Freshness/System API Endpoints & Additive `chart_health` Across All 9 Routers
- **What happens:** Add `GET /api/freshness/summary`, `POST /api/freshness/retry` (strict JSON `415`, no query params `422`, `REGISTRY` enum validation, atomic cooldown + `409`/`429`), and `GET /api/system/status`; bridge `/api/refresh/status`, `/api/refresh/now`, and `/api/equities/refresh` through the same supervisor + retry guards; add additive optional `chart_health: ChartHealth | None = None` across all 9 page routers (preserving `DiscoverySourceRow.health`); return `X-Freshness-Revision` and `X-Freshness-In-Flight` HTTP response headers on mutation endpoints (`watchlist`, `equities`, `baskets`, `direction`) so exact-equality JSON router contracts stay unbroken.
- **Integration points:** Updates strict-contract backend tests (`test_series_api.py`, `test_no_narrative_verdict_fields.py`, `test_btc_legs_router.py`, `test_regime_components.py`, `test_discovery.py`, `test_sources.py`, `test_discovery_history.py`, `test_refresh_startup.py`) and `web/lib/types/*.ts`.
- **Test:** Run `uv run --project api python -m pytest api/tests/routers/ api/tests/perp/test_series_api.py api/tests/deploy/test_refresh_startup.py -q` and `uv run --project api python -m pytest api/ -q`.
- **Verify:** Hit every router's endpoint via FastAPI `TestClient` against seeded isolated fixtures; confirm uniform `chart_health` fields, `X-Freshness-*` headers on mutations, and non-blocking cached reads.
- **Done when:** All 9 router contracts pass schema/invariants checks and user confirms API responses.

### Phase 3b (`RFC-003b`): Pair Trading Merge, Path Compatibility & Observe-Only Freshness Integration
- **What happens:** Non-destructively snapshot uncommitted Pair Trading work (`bar_store.py`, `test_bar_store_*.py`, handover/backlog docs, excluding `web/e2e/.pair-trading-manifest.json`) using an isolated temporary `GIT_INDEX_FILE` without touching `C:\Users\jamir\Documents\my_site-pair-trading`, merge `claude/pair-trading-golive` into `claude/freshness-unified`, resolve the 4 shared-file conflicts (`api/main.py`, `web/islands/entry.js`, `web/e2e/route-inventory.ts`, `web/playwright.config.ts`), add `web/e2e/.pair-trading-manifest.json` to `.gitignore`, wire Playwright/E2E env + fixture seeding (`PAIR_TRADING_IDENTITY_PATH`, `PAIR_TRADING_SOURCES_PATH`, `PAIR_TRADING_COLLECTOR="0"`, `seed_e2e_pair_trading.main()` in `comparison_fixture.py` / `comparison_e2e.py` / `web/e2e/fixture-config.ts` / `web/playwright.config.ts`, keeping `pair-trading-*.spec.ts` on `@playwright/test` without `offline-fixture.ts`'s frozen `2026-11-27` clock), update all 7 `api/data/pair_trading/` `cache.CACHE_ROOT` references to `cache.cache_root()` (preserving `bar_store._connect()`), register `"pair_trading"` as `recovery_mode="observe_only"` so `mysite-pair-collector` (`heartbeat.json`, `job_runs.json`, `_status/*.json`, `_budget/*.json`) and `mysite-pair-archive` (`supply/archive/`) feed sanitized closed reason/status codes into `supervisor_store`, `/api/freshness/summary` (`retry_blocked_reason="observe-only"`), `/api/system/status`, and Telegram escalation/digest while returning HTTP `409` on manual retry, clear `$env:PAIR_TRADING_COINGECKO_DEMO_KEY` in `deploy/start-api.ps1`/`deploy/start-web.ps1`, and verify unit/deploy/`no_verdict` tests stay green.
- **Integration points:** Bridges Pair Trading's external `mysite-pair-collector` + `mysite-pair-archive` telemetry read-only into `FreshnessSupervisor` without scheduling `observe_only` datasets, tolerating missing/corrupt telemetry files, and without colliding with `no_verdict.py` (`FIELD_WORDS`/`VALUE_WORDS`/`COMOVE_WORDS`, zero `profit`/`loss` terms, zero raw `str(exc)`/OS paths).
- **Test:** Run `uv run --project api python -m pytest api/tests/pair_trading/ api/tests/routers/ api/tests/data/ -q`, `pnpm --filter web test`, `pnpm --filter web exec tsc --noEmit --incremental false`, `cd web; pnpm build:islands`.
- **Verify:** `C:\Users\jamir\Documents\my_site-pair-trading` `HEAD`/index/working tree unchanged; `GET /api/freshness/summary` & `GET /api/system/status` expose `pair_trading` (`retry_allowed=false`, `retry_blocked_reason="observe-only"`); `POST /api/freshness/retry` returns `409`; `<SCREENER_DATA_ROOT>/cache/pair_trading` resolves cleanly without split roots.
- **Done when:** Pair Trading backend/frontend/deploy/E2E-wiring suites pass alongside `RFC-003` tests on `claude/freshness-unified` and user confirms integration.

### Phase 4 (`RFC-004`): Root `FreshnessProvider`, Site-Wide `<FreshnessStrip />`, `<ChartStatus />`, `/system` & Auto-Refresh UI
- **What happens:** Generalize `LivePoller` (`web/lib/live-poll.ts`) and dual-mode `LiveProvider` into root `FreshnessProvider` in `web/app/layout.tsx` (`60_000 ms` idle `tick` decoupled from `1_500 ms` `in_flight` fast-poll; `dataVersion` increments ONLY on `freshness_revision` advance or `in_flight` `true -> false`); render `<FreshnessStrip />` (preserving `--ink-1` WCAG 4.5:1 contrast, existing `data-testid`s, and distinct failure/bootstrapping/degraded banners) on all 11 app pages (the original 9 pages plus `/pair-trading` & `/pair-trading/pair`, via `web/app/pair-trading/layout.tsx` alongside `SectionStatus`/`CollectionStatus` while keeping `<CoinGeckoAttribution />` `toHaveCount(1)` and zero `FORBIDDEN_WORDS`) + `/system`; render expandable `<ChartStatus />` (`Source`, `As of`, `Fetched`, `Reason`) on every chart (keeping `BtcLegChart` instrumented yet unmounted on `/screener` per `screener.spec.ts` / `brussels-time.spec.ts`, and wiring `ScreenChart`, `CoMoveBlock`, `PairCharts` cleanly); preserve `chart_health.fetched_at` through `shareStructure`; build `/system` page (zero banned verdict/stance words per `perp-label-scope.spec.ts`).
- **Integration points:** Connects `web/lib/api/` mutation callers to `FreshnessProvider.notifyMutation(headers)`, updates `web/e2e/route-inventory.ts` (preserving Pair Trading routes and adding `/bitcoin-context` + `/system`), `web/playwright.config.ts` `testMatch`, and `web/test-e2e.mjs::runDailyGap()` (`delete d18Env.COMPARISON_E2E`), and extends `api/tests/comparison_e2e.py` seeder for multi-domain + `supervisor.sqlite3` state.
- **Test:** Run `pnpm --filter web test`, `pnpm --filter web exec tsc --noEmit --incremental false`, `pnpm --filter web build`, and `cd web; $env:SCREENER_REFRESH_WORKER="0"; $env:COMPARISON_E2E="1"; pnpm test:e2e`.
- **Verify:** All 11 app pages (`/pair-trading*` included) + `/system` render `<FreshnessStrip />` and `<ChartStatus />` in Playwright without console/network errors, `no_verdict`/`FORBIDDEN_WORDS` scans, or duplicate `CoinGeckoAttribution`; `"Refreshing…"` → updated chart data flow and `page.route` abort `"API server unreachable (retrying…)"` pass end-to-end.
- **Done when:** Vitest, `tsc`, full web build, and Playwright E2E (including `pair-trading-screen.spec.ts` & `pair-trading-pair.spec.ts`) pass and user confirms UI visually.

### Phase 5 (`RFC-005`): Architectural Fitness Guards & Single-Checkout 24/7 Process Consolidation
- **What happens:** Add repository fitness guards in `api/tests/tooling_guards/test_freshness_coverage_guards.py` and `web/lib/__tests__/freshness-coverage-guard.test.ts` (supporting `observe_only` domains and rejecting unregistered datasets/routers/charts/pages — including `pair_trading` — and raw `os.replace`/`to_parquet` bypasses); add OS dead-API watchdog probe (`api/scripts/probe_api_health.py` + `deploy/watch-api.ps1`); add Windows DPAPI Telegram credential setup (`deploy/set-telegram-key.ps1` + `Import-TelegramConfig` in `_common.ps1`, inherited ONLY by `mysite-api` and `watch-api`, while `start-api.ps1` & `start-web.ps1` clear `$env:PAIR_TRADING_COINGECKO_DEMO_KEY`); add Linux `0600` `EnvironmentFile=` in `deploy/systemd/*.service`; add non-destructive data copy-migration script/runbook (`deploy/migrate-data-root.ps1` requiring stopped `mysite-*` tasks/processes, `ReparsePoint` symlink/junction rejection, `robocopy /E /COPY:DAT /DCOPY:T /XJ /XF *.lock *.tmp /XD .staging /R:2 /W:1`, `$LASTEXITCODE -lt 8` success) into `<DataRoot>`; align `deploy/pair-trading/start-pair-collector.ps1` & `deploy/pair-trading/start-pair-archive.ps1` (`DataRoot` -> `CacheRoot`, preserving ASCII + LF-only `b"\r\n" not in raw`, keeping `mysite-pair-archive` manual/out of `deploy/register-tasks.ps1`, preserving `test_collector_deploy.py` & `test_supply_archive_launcher.py`); retire `%LOCALAPPDATA%\my_site\perp-site\`, unregister legacy `mysite-htf-refresh`/`mysite-perp-collector`/`mysite-route-feeder` tasks in `register-tasks.ps1` while preserving `--frozen --group xreader` + SID/ACL + `CollectorQueriesPath` validation, and update `test_deploy_*.py` + `BOOTSTRAP.md`.
- **Test:** Run full RT4 gate: `uv run --project api python -m pytest api/ -q`, `pnpm --filter web test`, `pnpm --filter web exec tsc --noEmit --incremental false`, `pnpm --filter web build`, `cd web; $env:SCREENER_REFRESH_WORKER="0"; $env:COMPARISON_E2E="1"; pnpm test:e2e`, plus negative-case guard mutation checks and `-DryRun` deploy probes.
- **Verify:** Generate `vc-risk-evidence-pack` (RT4), verify single-checkout 2-core-process (+ optional collector & Pair Trading collector/archive) topology on Windows host (`Agent-Probe`), verify dead-API OS watchdog probe with mocked Telegram, and confirm zero processes running out of legacy worktrees.
- **Done when:** All automated suites, fitness guards, RT4 evidence pack, and live host probe pass with user sign-off.

### Expected Outcome
- All 5 legacy checkouts plus `claude/pair-trading-golive` reconciled into one canonical branch (`claude/freshness-unified`) with zero orphaned production tasks.
- Every one of the 11 app pages (`/` Direction, `/screener`, `/equities`, `/regime`, `/bitcoin-context`, `/narrative`, `/pairs`, `/onchain`, `/perp`, `/pair-trading`, `/pair-trading/pair`) plus `/system` shares one top `<FreshnessStrip />` and uniform expandable `<ChartStatus />` symbols.
- Browser tabs auto-refresh in place within ~1.5s of background/mutation completion without blocking page loads or manual reloads, and without disrupting 60s `tick` polling.
- `FreshnessSupervisor` self-heals transient errors, checkpoints multi-step rolling-budget jobs, protects providers with persistent circuit breakers, separates `backfillable`, `forward_only`, `derived`, and `observe_only` (`pair_trading`) domains, and only pages Telegram on unhealable faults + one daily Brussels morning digest with zero leaked secrets.
- One canonical git checkout runs 2 core processes (`mysite-api` + `mysite-web`) + 1 optional social/proxy collector (`mysite-collector` + `route_feeder`) + optional observe-only Pair Trading collector/archive (`mysite-pair-collector`, `mysite-pair-archive`) with all runtime data cleanly isolated in `SCREENER_DATA_ROOT`.

---

## Phased Execution Workflow

This plan uses a strict phase-by-phase execution model with built-in verification gates. **Do NOT proceed to the next phase until the current phase is ✅ VERIFIED.**

For each phase (`RFC-000`, `RFC-001`–`RFC-003`, `RFC-003b`, `RFC-004`, `RFC-005`):
1. **Step 1: Pre-Phase Research** — Read existing target files/patterns in the current checkout, verify assumptions and line references, identify blockers. **CRITICAL: Present findings and STOP. Wait for user approval before proceeding to Step 2/3. Do NOT bundle research + implementation into one agent call.**
2. **Step 2: Detailed Execution Check** — Confirm exact file edits, schemas, and test fixtures against the approved Validate Contract.
3. **Step 3: Implementation** — Implement the phase cleanly without modifying unrelated modules.
4. **Step 4: Testing & Verification** — Run the phase's scoped and full test commands, run SQLite/API verification queries, and verify error paths.
5. **Step 5: User Confirmation** — Present structured post-stage summary:
   ```text
   **What's Functional Now**: <what user can do/see after this stage>
   **What Was Tested**: <commands, counts, DB queries, API checks>
   **What You Can Test**: <exact commands/URLs/UI actions for user>
   **Ready For**: <next RFC / phase>
   ```

### Example Phase Execution (RFC-001)

```text
[Phase 1 — Step 1: Pre-Phase Research]
  1. Read api/data/cache.py, api/data/freshness.py, api/data/htf_store.py, api/data/direction_store.py,
     api/scripts/refresh_htf.py (reserve_etf_request), api/data/equities_calendar.py, and api/tests/conftest.py.
  2. Verify SQLite WAL pragma behavior on Windows and path containment rules for sibling <SCREENER_DATA_ROOT> folders.
  3. Present research summary and any schema deltas to user.
  >>> PAUSE: Wait for explicit user confirmation ("go" / "proceed to Step 3") <<<

[Phase 1 — Steps 2-4: Implement & Verify]
  1. Write failing tests first (TDD) in api/tests/data/test_supervisor_store.py, etc.
  2. Implement api/data/supervisor_store.py, api/data/dataset_registry.py, api/data/circuit_breaker.py,
     api/data/freshness_calendars.py, api/data/staging_quarantine.py, plus containment & isolation fixes.
  3. Run pytest on the new modules -> confirm green; verify supervisor.sqlite3 schema via sqlite3 CLI/query.

[Phase 1 — Step 5: User Confirmation]
  Present structured summary -> Wait for user confirmation -> Mark Phase 1 ✅ VERIFIED.
```

---

## Architecture Decisions (Locked & Hardened)

1. **AD-001 — Scheduling & Resilience Core (`FreshnessSupervisor` + SQLite WAL):**
   - Custom `FreshnessSupervisor` built on stdlib `threading.Thread`, `threading.Event`, and priority `heapq` (zero new Python dependencies in `api/pyproject.toml`).
   - Backed by a single SQLite WAL database at `<SCREENER_DATA_ROOT>/state/supervisor.sqlite3` (`PRAGMA journal_mode=WAL; PRAGMA synchronous=NORMAL; PRAGMA busy_timeout=5000;`) containing 8 tables: `dataset_state`, `job_checkpoints`, `circuit_breakers`, `rolling_budgets`, `first_seen_audit`, `alert_state`, `quarantine_log`, and `supervisor_heartbeat`.
   - Deadlines, calendars, and rolling budgets strictly use timezone-aware UTC (`datetime.now(timezone.utc)`); retry/cooldown backoff waits strictly use `time.monotonic()` so DST shifts or host sleep/wake jumps never cause negative/infinite sleeps.
   - `rolling_budgets` preserves the exact 24-hour (`86400s`) rolling BGeometrics ETF reservation invariant and `reserve_etf_request(now, path)` signature from `refresh_htf.py` (supporting `test_htf_sources.py` + one-time migration of `%LOCALAPPDATA%\my_site\htf-budget\budget.sqlite3`).
   - `RecoveryMode` supports `"backfillable" | "forward_only" | "derived" | "observe_only"` and `VALID_DOMAINS` includes `"pair_trading"`. Datasets declared `observe_only` (e.g., external `mysite-pair-collector` / `mysite-pair-archive`) are **never** scheduled or retried by `FreshnessSupervisor`; their telemetry (`heartbeat.json`, `job_runs.json`, `_status/*.json`, `_budget/*.json`, `supply/archive/`) is passively synchronized into `supervisor_store`, `/api/freshness/summary`, `/api/system/status`, and Telegram escalation/digest.
   - `api/data/pair_trading/bar_store.py::_connect()` remains an independent per-call UTC-pinned DuckDB connection (`with _connect() as conn:`), NEVER calling `cache._connect()`.

2. **AD-002 — Real-Time UI Completion Push & `tick` Decoupling (`FreshnessProvider`):**
   - Generalize `LivePoller` (`web/lib/live-poll.ts`) and dual-mode `LiveProvider` (`web/components/screener/LiveProvider.tsx`) into a root `FreshnessProvider` mounted once in `web/app/layout.tsx` (removing `<LiveProvider>` wrappers from `screener/page.tsx` and `EquitiesScreener.tsx`, while keeping `LiveProvider` isolated when custom `fetchStatus`/`mono`/`intervalMs` test props are passed).
   - Polls `GET /api/freshness/summary` at `60_000 ms` (`POLL_INTERVAL_MS`) for normal `tick` progression (preserving `ScreenerBoard`, `DrillDownView`, `ChartMarkersProvider`, `live-refresh.spec.ts`, and `chart-comparison.spec.ts`), while launching an independent `1_500 ms` (`FAST_POLL_INTERVAL_MS`) fast-poll loop whenever `summary.in_flight === true` or `notifyMutation(headers)` fires — **decoupled** from `tick` so fast-polling never inflates `tick`.
   - `dataVersion` increments ONLY when backend `freshness_revision` advances or `in_flight` transitions `true -> false`, triggering immediate in-place data refetches while preserving rendered charts and showing `"Refreshing…"`.
   - Mutation endpoints return `X-Freshness-Revision` and `X-Freshness-In-Flight` **HTTP response headers** (leaving JSON response bodies unchanged so exact-equality router tests stay intact).
   - `shareStructure` (`web/lib/same-data.ts`) must **not** mask `chart_health.fetched_at` consumed by `<ChartStatus />`, while keeping volatile top-level `server_time` / `next_attempt_utc` timestamps from churning chart island props.
   - Explicitly surfaces 4 distinct global banner states: `"API server unreachable (retrying…)"`, `"Supervisor stopped"`, `"Bootstrapping…"`, and `"Upstream provider degraded"`.

3. **AD-003 — External `SCREENER_DATA_ROOT`, Containment Fixes & Windows→24/7 Transition:**
   - All runtime caches, state DBs, logs, quarantines, HTF generations, direction history, perp stores, watchlist, and equities lists resolve under `SCREENER_DATA_ROOT` (`%LOCALAPPDATA%\my_site\data` on Windows, `/var/lib/my_site` on Linux/24-7 server) via call-time resolution:
     - `data_root()` & `cache.cache_root()` precedence: **`cache.CACHE_ROOT != cache.DEFAULT_CACHE_ROOT` FIRST** (so `isolated_cache` is never bypassed by an ambient env var), then explicit `SCREENER_CACHE_ROOT` (in `cache_root()`, honoring `-CacheRoot` in standalone Pair Trading collector/archive scripts when passed explicitly), then `SCREENER_DATA_ROOT` (`<SCREENER_DATA_ROOT>/cache`), then OS user-local default. All 7 `api/data/pair_trading/*.py` path helpers resolve via `cache.cache_root()` (never `cache.CACHE_ROOT`) so `SCREENER_DATA_ROOT` works without split roots.
     - Outside-repo + no-symlink / NTFS-junction (`0x400`) checks apply to `data_root()`, matching `htf_store` and `direction_store`.
     - Remove the `if cache.CACHE_ROOT.name == 'cache' and cache.CACHE_ROOT.parent.name == 'data': ... parents[2]` heuristic in `htf_store.private_root()` and `direction_store.database_path()`, protecting only the explicit checkout root (`Path(__file__).resolve().parents[2]`) and `cache.CACHE_ROOT` so `<SCREENER_DATA_ROOT>/{cache,htf,direction,perp,state,quarantine,logs}` siblings work cleanly without raising `StoreError` or `HistoryError`.
     - `api/tests/conftest.py::isolated_cache` sets `cache.CACHE_ROOT = tmp_path / "cache"` and `monkeypatch.setenv("SCREENER_DATA_ROOT", str(tmp_path))` (preventing cross-test leaks in `basetemp`), and an autouse fixture clears `TELEGRAM_BOT_TOKEN` & `TELEGRAM_CHAT_ID`.
   - Optional read-only `gh_snapshot_sync` uses `httpx` (`follow_redirects=False`, bounded byte cap, staging-validated, merge-only into `SCREENER_DATA_ROOT`, never `git pull` or `shell=True`).
   - All cache/store writers use `cache._replace_atomic` / `cache._atomic_write_bytes` / `cache._atomic_to_parquet` (with Windows `PermissionError` retry), explicitly migrating `etf_flows_adapter.py`, `watchlist.py`, `equities_store.py`, `lse_adapter.py`, `chart_markers.py`, `equities_hyperliquid.py`, `layout.py`, `x_raw.py`, `perp/securefs.py`, `perp/textlog.py`, `trends_campaign.py`, and `pairs_response.py`, while keeping `cache.py` `.to_parquet(` count at exactly `1` (`test_cache_atomic_writes.py:164`).

4. **AD-004 — Pre-Execution Worktree Reconciliation (`RFC-000`) & Process Consolidation (`RFC-005`):**
   - **Pre-execution (`RFC-000`):** Reconcile all 5 checkouts (`my_site`: 164, `comparison-live-20261128`: 58, `my_site-perp-stance-s1`: 18, `my_site-perp-stance-s1-verify`: 7, `mysite-feeder`: 113) onto one canonical branch before `RFC-001` starts, preserving `test_cli_guard.py:89` `os.path.normcase(...)` and `CLAUDE.md`/`AGENTS.md` `ENTRY-SET` parity.
   - **Cutover (`RFC-005`):** Consolidate 6 ad-hoc processes into **2 core processes** (`mysite-api` running FastAPI + integrated `FreshnessSupervisor`, and `mysite-web` running `next start`) + **1 optional isolated collector** (`mysite-collector` running X/Reddit + optional `route_feeder` worker reporting into shared `supervisor.sqlite3` WAL) + optional observe-only Pair Trading collector (`mysite-pair-collector`) + manual Pair Trading archive launcher (`deploy/pair-trading/start-pair-archive.ps1`, kept out of `deploy/register-tasks.ps1`, both aligned to `<DataRoot>\cache` under the same Windows user DPAPI isolation without Telegram credentials) from **ONE canonical checkout**, retiring `%LOCALAPPDATA%\my_site\perp-site\` and unregistering standalone `mysite-htf-refresh`, `mysite-perp-collector`, and `mysite-route-feeder` tasks after non-destructive `robocopy /E /COPY:DAT /DCOPY:T /XJ /XF *.lock *.tmp /XD .staging /R:2 /W:1` (`$LASTEXITCODE -lt 8`, stopped `mysite-*` preflight, `ReparsePoint` rejection) copy-migration into `<DataRoot>`.

5. **AD-005 — Smart Telegram Escalation, Secrets Hygiene & Dead-API Watchdog:**
   - In-Supervisor `TelegramNotifier` using `httpx.Client(follow_redirects=False)` (no-op when unset; mocked in all tests; `httpx` INFO logger suppressed/redacted so raw `bot<TOKEN>` URLs, `chat_id`, or raw `str(exc)` never appear in `alert_state`, `supervisor.sqlite3`, `GET /api/system/status`, logs, or stdout/stderr — closed error codes only).
   - **Credential storage:** Windows DPAPI blob at `%LOCALAPPDATA%\my_site\telegram.dat` managed by `deploy/set-telegram-key.ps1` and loaded via `Import-TelegramConfig` in `_common.ps1` (checked in `-DryRun` without decrypting, banned from `deploy.psd1`, inherited ONLY by `mysite-api` and `watch-api`, NEVER `start-web`, `start-collector`, `start-pair-collector`, or `start-pair-archive`); Linux uses `0600` outside-repo `EnvironmentFile=` in `deploy/systemd/*.service`. Both `deploy/start-api.ps1` and `deploy/start-web.ps1` explicitly clear `$env:PAIR_TRADING_COINGECKO_DEMO_KEY` at launcher startup so neither API nor Next.js inherits a user-level `setx` CoinGecko demo key (only `mysite-pair-collector` / `mysite-pair-archive` resolve DPAPI/key material).
   - **Escalation & Digest:** Transient errors heal silently; unhealable faults fire once after hysteresis + dedup (`alert_state`), respecting `23:00–07:00 Europe/Brussels` quiet hours for non-urgent warnings, plus one recovery notice; daily Brussels morning digest fires once per Brussels calendar day (`ZoneInfo("Europe/Brussels")`, DST-safe) guarded by `supervisor_heartbeat.last_digest_date_brussels`.
   - **Dead-API Watchdog (`AC19`, `AC14`):** `api/scripts/probe_api_health.py` + `deploy/watch-api.ps1` check `GET /api/health` + `supervisor_heartbeat` age; on API dead past hysteresis, fires Telegram `api_unreachable` inside Python (all Telegram URLs/secrets live in `probe_api_health.py`, never `deploy/*.ps1`) and restarts `mysite-api`.

---

## Public Contracts

### 1. SQLite Telemetry Store (`<SCREENER_DATA_ROOT>/state/supervisor.sqlite3`)

```sql
PRAGMA journal_mode=WAL;
PRAGMA synchronous=NORMAL;
PRAGMA busy_timeout=5000;

CREATE TABLE dataset_state (
  dataset_id TEXT PRIMARY KEY,
  domain TEXT NOT NULL,                    -- direction|screener|equities|regime|bitcoin_context|narrative|pairs|onchain|perp|attention|pair_trading
  recovery_mode TEXT NOT NULL,             -- backfillable | forward_only | derived | observe_only
  status TEXT NOT NULL,                    -- current | warning | unavailable | bootstrapping
  reason TEXT,                             -- closed reason code or inherited upstream reason
  upstream_dataset_id TEXT,                -- populated when failure is inherited via DAG
  last_success_utc TEXT,
  last_attempt_utc TEXT,
  last_bar_utc TEXT,
  next_refresh_utc TEXT,
  next_attempt_utc TEXT,
  budget_unlock_utc TEXT,
  action_required TEXT,                    -- null | set-api-key | refresh-credentials | inspect-schema-drift | check-proxy | takeover-guard-left
  auto_healed_count_24h INTEGER NOT NULL DEFAULT 0,
  consecutive_failures INTEGER NOT NULL DEFAULT 0,
  internal_gaps_json TEXT NOT NULL DEFAULT '[]',
  permanent_gaps_json TEXT NOT NULL DEFAULT '[]',
  schema_version TEXT,
  updated_at_utc TEXT NOT NULL
);

CREATE TABLE job_checkpoints (
  job_id TEXT PRIMARY KEY,
  dataset_id TEXT NOT NULL,
  run_id TEXT NOT NULL,
  step_index INTEGER NOT NULL,
  total_steps INTEGER NOT NULL,
  cursor_json TEXT NOT NULL,
  status TEXT NOT NULL,                    -- in_progress | completed | failed
  started_at_utc TEXT NOT NULL,
  updated_at_utc TEXT NOT NULL
);

CREATE TABLE circuit_breakers (
  provider TEXT PRIMARY KEY,
  state TEXT NOT NULL,                     -- closed | open | half_open
  consecutive_failures INTEGER NOT NULL DEFAULT 0,
  failure_threshold INTEGER NOT NULL DEFAULT 3,
  cooldown_seconds REAL NOT NULL DEFAULT 900.0,
  opened_at_utc TEXT,
  cooldown_until_utc TEXT,
  opened_mono REAL,
  last_error_code TEXT,                    -- closed error enum only, never raw str(exc) or URLs
  probe_in_flight INTEGER NOT NULL DEFAULT 0,
  updated_at_utc TEXT NOT NULL
);

CREATE TABLE rolling_budgets (
  budget_key TEXT PRIMARY KEY,             -- e.g. bg-etf, xsearch, reddit
  window_seconds INTEGER NOT NULL,         -- e.g. 86400
  max_units INTEGER NOT NULL,
  used_units INTEGER NOT NULL DEFAULT 0,
  window_started_utc TEXT NOT NULL,
  unlock_at_utc TEXT NOT NULL,
  last_attempt_utc TEXT NOT NULL
);

CREATE TABLE first_seen_audit (
  dataset_id TEXT NOT NULL,
  observation_key TEXT NOT NULL,
  first_seen_utc TEXT NOT NULL,
  last_revised_utc TEXT NOT NULL,
  revision_count INTEGER NOT NULL DEFAULT 0,
  value_hash TEXT NOT NULL,
  PRIMARY KEY (dataset_id, observation_key)
);

CREATE TABLE alert_state (
  alert_key TEXT PRIMARY KEY,
  severity TEXT NOT NULL,                  -- urgent | warning
  state TEXT NOT NULL,                     -- inactive | pending_hysteresis | active | suppressed_quiet_hours
  first_seen_utc TEXT NOT NULL,
  last_sent_utc TEXT,
  occurrence_count INTEGER NOT NULL DEFAULT 1,
  resolved_utc TEXT,
  last_payload_json TEXT NOT NULL          -- closed codes only, never secrets/URLs/raw exceptions
);

CREATE TABLE quarantine_log (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  dataset_id TEXT NOT NULL,                -- validated against ^[a-z0-9_]+$
  provider TEXT NOT NULL,
  reason TEXT NOT NULL,                    -- malformed-payload | empty-payload | partial-zero-trap | schema-drift | unit-mismatch
  quarantine_path TEXT NOT NULL,           -- STRICTLY relative to SCREENER_DATA_ROOT (never absolute OS path)
  payload_sha256 TEXT NOT NULL,
  created_at_utc TEXT NOT NULL
);

CREATE TABLE supervisor_heartbeat (
  worker_name TEXT PRIMARY KEY,            -- freshness-supervisor | attention-collector | route-feeder | pair-collector
  pid INTEGER NOT NULL,
  started_at_utc TEXT NOT NULL,
  last_tick_utc TEXT NOT NULL,
  last_tick_mono REAL NOT NULL,
  bootstrapping INTEGER NOT NULL DEFAULT 0,
  active_jobs_json TEXT NOT NULL DEFAULT '[]',
  revision INTEGER NOT NULL DEFAULT 1,
  last_digest_date_brussels TEXT
);
```

### 2. HTTP Endpoints (New, Bridged & Hardened)

- **`GET /api/freshness/summary`** (`api/routers/freshness.py`):
  Returns `FreshnessSummaryResponse`:
  ```json
  {
    "server_time": "2026-12-04T17:30:00Z",
    "freshness_revision": 42,
    "in_flight": false,
    "in_flight_datasets": [],
    "bootstrapping": false,
    "supervisor": {
      "running": true,
      "state": "ok",
      "disabled_reason": null,
      "last_heartbeat_utc": "2026-12-04T17:29:55Z",
      "heartbeat_age_seconds": 5.0,
      "heartbeat_threshold_seconds": 90.0,
      "last_refresh_utc": "2026-12-04T17:25:00Z",
      "next_refresh_utc": "2026-12-04T17:40:00Z",
      "collector_running": false,
      "collector_last_heartbeat_utc": null,
      "route_feeder_last_heartbeat_utc": null
    },
    "global_banner": "ok",
    "degraded_count": 0,
    "unavailable_count": 0,
    "domains": {
      "screener": {
        "status": "current",
        "last_refresh_utc": "...",
        "next_refresh_utc": "...",
        "budget_unlock_utc": null,
        "retry_allowed": true,
        "retry_cooldown_seconds": 0,
        "retry_blocked_reason": null,
        "action_required": null,
        "alerts": []
      }
    }
  }
  ```
  - `global_banner` enum: `"ok" | "refreshing" | "bootstrapping" | "supervisor_stopped" | "upstream_degraded"`.
  - Uses `freshness_revision` (avoiding collision with `BasketsResponse.revision`).
- **`POST /api/freshness/retry`** (`api/routers/freshness.py`):
  - Enforces `Content-Type: application/json` (`415`), rejects query params (`422`), validates `domain` / `dataset_id` against `REGISTRY` enum (`422`), checks observe-only domains/datasets (`409` with `action_required` / `observe_only`, never modifying enqueue/cooldown state), checks atomic SQLite cooldown (`429`), checks rolling budget locks & credential/geo blocks (`409` with exact `budget_unlock_utc` / `action_required`), checks supervisor liveness (`503`), and returns `202 Accepted` `{ "accepted": true, "freshness_revision": 43, "enqueued": [...] }`.
- **`GET /api/system/status`** (`api/routers/system.py`):
  - Returns `SystemStatusResponse` with supervisor/collector/route-feeder/`pair-collector` heartbeats, all registered dataset states (including `upstream_dataset_id`, `internal_gaps`, `permanent_gaps`, and observe-only `pair_trading` status + `supply/archive/` state), active circuit breakers, rolling budget usage + unlock times (incl. Pair Trading budgets), 24h auto-healed count, relative `quarantine_path` log entries (zero raw payloads or secrets), and disk/retention stats (`AC15`).
  - Copy invariant: zero occurrences of banned stance/verdict tokens (`\b(?:aggressive|delta-neutral|delta\s+neutral|passive|bullish|bearish)\b`).
- **Legacy Bridge & Guard Enforcement:**
  - `GET /api/refresh/status` preserves `STATUS_KEYS` (`running`, `disabled_reason`, `interval_seconds`, `last_tick_started`, `last_tick_finished`, `last_tick_ok`, `last_tick_failed`, `next_tick_at`, `queue_depth`, `backoff_seconds`, `server_time`) bridged from `FreshnessSupervisor`.
  - `POST /api/refresh/now` and `POST /api/equities/refresh` delegate through the same supervisor lock/budget/breaker/cooldown guards so legacy routes cannot bypass `409`/`429`.
- **Additive Optional `chart_health: ChartHealth | None = None` (`api/models/screener.py`, reused across all routers):**
  - Keep `ChartHealth` (`state`, `reasons`) and extend additively with `source: str | None = None`, `as_of: str | None = None`, `fetched_at: str | None = None`, `reason: str | None = None`, `upstream_dataset: str | None = None`, `next_attempt_utc: str | None = None`.
  - All non-Screener/Equities chart & series response models add `chart_health: ChartHealth | None = None` (default `None`, avoiding collision with `DiscoverySourceRow.health: DiscoverySourceHealth` and updating `PerpSeries` / `PerpSeriesResponse` `extra="forbid"` models + `api/tests/perp/test_series_api.py` + `api/tests/analytics/test_no_narrative_verdict_fields.py`).
  - Pair Trading response models (`ScreenResponse`, `CoMoveResponse`, `PairResponse` in `api/models/pair_trading/`) preserve `generated_at` and `sources` (`test_every_section_response_carries_generated_at_and_sources`); any additive `chart_health: ChartHealth | None = None` or status reason values emitted for Pair Trading MUST pass `api/tests/pair_trading/test_no_verdict_contract.py` (`no_verdict.py` `FIELD_WORDS`, `VALUE_WORDS`, `COMOVE_WORDS`, zero new `FACTUAL_EXCEPTIONS`).
- **Mutation Enqueue via HTTP Headers (`AC2`, preserving exact JSON contracts):**
  - `POST`/`DELETE` on `watchlist`, `equities`, `baskets`, and `direction` enqueue targeted supervisor refresh jobs and return `X-Freshness-Revision` and `X-Freshness-In-Flight` response headers without modifying JSON body shapes (`WatchlistResponse`, `EquitiesResponse`, `MoveCoinResponse`, `Layout`).

---

## Touchpoints

### Existing Production Files to Modify (All Verified on Disk)
- **Backend Core, Stores & Adapters (`api/`):**
  - `api/main.py` (`lifespan`, router inclusion for `freshness.router`, `system.router`, and merged `pair_trading.router`)
  - `api/data/cache.py` (`data_root()`, `CACHE_ROOT` call-time resolution, `_replace_atomic`, retention helpers)
  - `api/data/freshness.py` (calendar-aware and macro-lag helpers, gap-detection primitives)
  - `api/data/refresh_worker.py`, `api/data/equities_refresh.py`, `api/data/spot_volume_refresh.py`, `api/data/attention_pc_refresh.py`, `api/data/attention_collector.py` (supervisor bridges, `reads_cache_only_if_running`, `current_worker`, `_refresh_hook`, `source_outcome`)
  - `api/data/etf_flows_adapter.py` (atomic `.last_attempt` write via `cache._atomic_write_bytes`, staging validation)
  - `api/data/fred_adapter.py`, `api/data/defillama_adapter.py` (add `cached_reads_only()` support + `first_seen_audit` + staging validation)
  - `api/data/pytrends_adapter.py`, `api/data/liqtide_adapter.py`, `api/data/lse_adapter.py`, `api/data/equities_hyperliquid.py`, `api/data/equities_prices.py`, `api/data/ccxt_adapter.py` (staging validation, breaker checks, atomic writes)
  - `api/data/htf_store.py`, `api/data/htf_checkpoint.py`, `api/data/direction_store.py` (remove `CACHE_ROOT.parent.name == 'data'` `parents[2]` heuristic; protect explicit checkout root & `cache.CACHE_ROOT`; `first_seen_audit`)
  - `api/data/watchlist.py`, `api/data/equities_store.py`, `api/data/perp/paths.py`, `api/data/layout.py`, `api/data/chart_markers.py`, `api/data/attention/x_raw.py`, `api/data/perp/securefs.py`, `api/data/perp/textlog.py` (call-time `data_root()` resolution + atomic `cache._replace_atomic` migration/allowlist)
  - `api/data/pair_trading/bar_store.py`, `api/data/pair_trading/budget.py`, `api/data/pair_trading/coingecko_store.py`, `api/data/pair_trading/collector_heartbeat.py`, `api/data/pair_trading/fx_kraken.py`, `api/data/pair_trading/sources.py`, `api/data/pair_trading/supply_archive.py` (migrate `cache.CACHE_ROOT` -> `cache.cache_root()` for `SCREENER_DATA_ROOT` convergence while preserving `bar_store._connect()` independent UTC-pinned DuckDB connection and atomic-write guard compliance)
  - `api/models/pair_trading/screen.py`, `api/models/pair_trading/co_movement.py` (if present — verify exact filenames on merge: `api/models/pair_trading/{collection,common,events,pair,screen,universe}.py`), `api/analytics/pair_trading/{activity,anchors,collection,co_movement,pair,pair_context,screen,universe}.py`, `api/routers/pair_trading/{__init__,collection,pair,screen,universe}.py` (merge & preserve `no_verdict.py` `FIELD_WORDS`/`VALUE_WORDS`/`COMOVE_WORDS` & `generated_at`/`sources` contracts; optional additive `chart_health` if needed in `RFC-004`)
  - `api/scripts/refresh_htf.py` (per-provider checkpointed steps before `reserve_etf_request()`, preserving `reserve_etf_request(now, path)` signature)
  - `api/scripts/collect_perp.py`, `api/scripts/compute_pairs.py`, `api/scripts/trends_campaign.py`, `api/scripts/route_feeder.py`, `api/scripts/BOOTSTRAP.md`
- **Backend Analytics, Models & All Routers (`api/`):**
  - `api/analytics/chart_health.py` (extended `chart_health(...)` builder with `source`, `as_of`, `fetched_at`, `upstream_dataset`, `next_attempt_utc`, partial-zero/factor/overlap/history enforcement)
  - `api/models/screener.py`, `api/models/regime.py`, `api/models/narrative.py`, `api/models/discovery.py`, `api/models/onchain_activity.py`, `api/models/pairs.py`, `api/models/perp.py`, `api/models/htf.py`, `api/models/direction.py`
  - `api/analytics/screener_board.py`, `api/analytics/equities_board.py`, `api/analytics/regime/components.py`, `api/analytics/regime/components_response.py`, `api/analytics/regime/btc_legs.py`, `api/analytics/htf_view.py`, `api/analytics/narrative/history.py`, `api/analytics/narrative/mindshare.py`, `api/analytics/attention/sources.py`, `api/analytics/attention/discovery.py`, `api/analytics/attention/discovery_history.py`, `api/analytics/cointegration/pairs_response.py` (`threading.Lock` + atomic `_swap_into_place()`), `api/analytics/onchain/response.py`, `api/analytics/perp/series.py`, `api/analytics/direction.py`
  - `api/routers/refresh.py`, `api/routers/screener.py`, `api/routers/equities.py`, `api/routers/regime.py`, `api/routers/bitcoin_context.py`, `api/routers/narrative.py`, `api/routers/attention.py`, `api/routers/discovery.py`, `api/routers/pairs.py`, `api/routers/onchain_activity.py`, `api/routers/perp.py`, `api/routers/direction.py`, `api/routers/watchlist.py`, `api/routers/baskets.py`, `api/routers/layout.py`
- **Frontend (`web/`):**
  - `web/app/layout.tsx`, `web/components/shell/AppNav.tsx`
  - `web/lib/live-poll.ts`, `web/lib/refresh-strip.ts`, `web/lib/equities-strip.ts`, `web/lib/chart-freshness.ts`, `web/lib/same-data.ts`
  - `web/lib/api/watchlist.ts`, `web/lib/api/equities.ts`, `web/lib/api/layout.ts`, `web/lib/api/direction.ts`, `web/lib/api/attention.ts` (read `X-Freshness-Revision` / `X-Freshness-In-Flight` headers and call `FreshnessProvider.notifyMutation(headers)`)
  - `web/lib/types/refresh.ts`, `web/lib/types/screener.ts`, `web/lib/types/regime.ts`, `web/lib/types/discovery.ts`, `web/lib/types/attention.ts`, `web/lib/types/btc-legs.ts`, `web/lib/types/bitcoin-context.ts`, `web/lib/types/direction.ts`, `web/lib/types/onchain.ts`, `web/lib/types/pairs.ts`, `web/lib/types/perp.ts`
  - `web/components/screener/LiveProvider.tsx`, `web/components/screener/FreshnessStrip.tsx`, `web/components/chart/ChartStatus.tsx`, `web/components/chart/ChartMarkersProvider.tsx`
  - All 11 app pages & chart containers: `web/app/page.tsx` (`DirectionWorkbench`), `web/app/screener/page.tsx` (`ScreenerBoard`, `CoinPanel`, `DrillDownView`, `RsiChart`, `SpaghettiChart`, `BtcLegChart`), `web/app/equities/page.tsx` (`EquitiesScreener`), `web/app/regime/page.tsx` (`RegimeDashboard`), `web/app/bitcoin-context/page.tsx` (`BitcoinContext`), `web/app/narrative/page.tsx` (`NarrativeDashboard`), `web/app/pairs/page.tsx` (`PairsTable`), `web/app/pairs/[a]/[b]/page.tsx` (`PairDetailView`), `web/app/onchain/page.tsx` (`OnchainDashboard`), `web/app/perp/page.tsx` (`PerpWorkbench`), plus merged Pair Trading layout/pages/charts: `web/app/pair-trading/{layout,page}.tsx`, `web/app/pair-trading/pair/page.tsx`, `web/islands/entry.js`, `web/islands/pair-trading-{screen,co-movement,ratio}.svelte`, `web/components/pair-trading/{CoinGeckoAttribution,SectionNav,SelectionBar,ValueCell}.tsx`, `web/components/pair-trading/status/{CollectionStatus,SectionStatus}.tsx`, `web/components/pair-trading/screen/{ScreenView,ScreenChart}.tsx`, `web/components/pair-trading/co-movement/{CoMoveView,CoMoveBlock}.tsx`, `web/components/pair-trading/pair/{PairView,PairCharts}.tsx`, `web/lib/types/pair-trading/*.ts`, `web/lib/api/pair-trading/*.ts`
  - `web/e2e/route-inventory.ts`, `web/e2e/fixture-config.ts`, `web/playwright.config.ts`, `web/test-e2e.mjs`, `web/e2e/pair-trading-screen.spec.ts`, `web/e2e/pair-trading-pair.spec.ts`, `.gitignore` (ignore `web/e2e/.pair-trading-manifest.json`)
- **Deploy, Guards & Existing Contract/Fixture Tests (`deploy/`, `api/tests/`, `web/`):**
  - `deploy/_common.ps1`, `deploy/config.example.psd1`, `deploy/start-api.ps1`, `deploy/start-web.ps1`, `deploy/build-web.ps1`, `deploy/register-tasks.ps1`, `deploy/start-collector.ps1`, `deploy/README.md`, `deploy/pair-trading/start-pair-collector.ps1`, `deploy/pair-trading/register-collector-task.ps1`, `deploy/pair-trading/start-pair-archive.ps1`, `deploy/pair-trading/register-archive-task.ps1`, `deploy/pair-trading/README-collector.md`, `deploy/pair-trading/README-archive.md`
  - `api/tests/conftest.py`, `api/tests/comparison_fixture.py`, `api/tests/comparison_e2e.py`, `api/scripts/seed_e2e_pair_trading.py`, `api/tests/tooling_guards/test_cli_guard.py` (preserve line 89 `os.path.normcase(...)`)
  - Strict backend contract/deploy tests to audit & update carefully: `api/tests/perp/test_series_api.py`, `api/tests/analytics/test_no_narrative_verdict_fields.py`, `api/tests/pair_trading/test_no_verdict_contract.py`, `api/tests/pair_trading/test_collector_deploy.py`, `api/tests/pair_trading/test_supply_archive_launcher.py`, `api/tests/pair_trading/test_bar_store_*.py`, `api/tests/routers/test_watchlist.py`, `api/tests/routers/test_watchlist_cap.py`, `api/tests/routers/test_equities_router.py`, `api/tests/routers/test_baskets.py`, `api/tests/routers/test_layout.py`, `api/tests/routers/test_btc_legs_router.py`, `api/tests/routers/test_regime_components.py`, `api/tests/routers/test_discovery.py`, `api/tests/routers/test_discovery_history.py`, `api/tests/routers/test_refresh_router.py`, `api/tests/routers/test_equities_status_router.py`, `api/tests/analytics/attention/test_sources.py`, `api/tests/test_htf_sources.py`, `api/tests/data/test_layout_store.py`, `api/tests/data/test_cache_atomic_writes.py`, `api/tests/scripts/test_refresh_cache.py`, `api/tests/deploy/test_refresh_startup.py`, `api/tests/deploy/test_main_cors.py`, `api/tests/deploy/test_deploy_config_shape.py`, `api/tests/deploy/test_deploy_collector_shape.py`, `api/tests/deploy/test_deploy_r12_guards_shape.py`
  - Strict frontend test fixtures to update: `web/components/bitcoin-context/__tests__/BitcoinContext.test.tsx`, `web/components/onchain/__tests__/fixtures.ts`, `web/components/pairs/__tests__/fixtures.ts`, `web/components/perp/__tests__/PerpWorkbench.test.tsx`, `web/components/perp/__tests__/PerpBehavior.test.tsx`, `web/components/regime/__tests__/RegimeDashboard.test.tsx`, `web/components/regime/__tests__/Readout.test.tsx`, `web/components/screener/__tests__/BtcLegChart.test.tsx`, `web/components/screener/__tests__/ScreenerBoardLive.test.tsx`, `web/components/pair-trading/__tests__/CollectionStatus.test.tsx`, `web/components/pair-trading/__tests__/ScreenView.test.tsx`, `web/components/pair-trading/__tests__/co-movement-view.test.tsx`, `web/components/pair-trading/pair/__tests__/PairView.test.tsx`

### New Files to Create
- **Phase 1:** `api/data/supervisor_store.py`, `api/data/dataset_registry.py`, `api/data/circuit_breaker.py`, `api/data/freshness_calendars.py`, `api/data/staging_quarantine.py`
- **Phase 2:** `api/data/freshness_supervisor.py`, `api/data/supervisor_adapters.py`, `api/data/telegram_notifier.py`
- **Phase 3:** `api/models/freshness.py`, `api/routers/freshness.py`, `api/routers/system.py`
- **Phase 3b:** (merges `claude/pair-trading-golive` into `claude/freshness-unified` + `api/tests/data/test_pair_trading_freshness_integration.py` or `api/tests/routers/test_pair_trading_freshness.py`)
- **Phase 4:** `web/lib/api/freshness.ts`, `web/lib/types/freshness.ts`, `web/components/freshness/FreshnessProvider.tsx`, `web/components/system/SystemStatusView.tsx`, `web/app/system/page.tsx`
- **Phase 5:** `api/scripts/probe_api_health.py`, `deploy/set-telegram-key.ps1`, `deploy/watch-api.ps1`, `deploy/migrate-data-root.ps1`, `deploy/systemd/mysite-api.service`, `deploy/systemd/mysite-web.service`, `deploy/systemd/mysite-collector.service`, `api/tests/tooling_guards/test_freshness_coverage_guards.py`, `web/lib/__tests__/freshness-coverage-guard.test.ts`
- **New Test Files:** `api/tests/data/test_supervisor_store.py`, `api/tests/data/test_freshness_calendars.py`, `api/tests/data/test_circuit_breaker.py`, `api/tests/data/test_quarantine_staging.py`, `api/tests/data/test_freshness_supervisor.py`, `api/tests/data/test_telegram_notifier.py`, `api/tests/data/test_dag_propagation.py`, `api/tests/data/test_atomic_concurrency.py`, `api/tests/routers/test_freshness_router.py`, `api/tests/routers/test_system_router.py`, `api/tests/routers/test_uniform_chart_health.py`, `api/tests/routers/test_pair_trading_freshness.py`, `api/tests/scripts/test_probe_api_health.py`, `web/components/freshness/__tests__/FreshnessProvider.test.tsx`, `web/components/system/__tests__/SystemStatusView.test.tsx`, `web/e2e/freshness-all-pages.spec.ts`, `web/e2e/system-status.spec.ts`

---

## Blast Radius

- **Risk Tier:** **RT4 (High Risk)** — touches shared cache storage (`cache.py`), SQLite state/schema (`supervisor.sqlite3`), public API contracts across all 9 routers, root web layout/polling (`layout.tsx`), background worker lifecycle (`api/main.py`), secret handling (DPAPI / Linux `EnvironmentFile=`), and Windows/24-7 process deployment (`deploy/`).
- **Mandatory RT4 Controls (`process/context/operating-instructions.md`):**
  1. `uv run --project api python -m pytest api/ -q`
  2. `pnpm --filter web test`
  3. `pnpm --filter web exec tsc --noEmit --incremental false`
  4. `pnpm --filter web build` (runs `build:islands` + `next build`)
  5. `cd web; $env:SCREENER_REFRESH_WORKER="0"; $env:COMPARISON_E2E="1"; pnpm test:e2e`
  6. **Evidence Pack (`vc-risk-evidence-pack`):** Mandatory before finalizing/merging due to schema/data migration (`SCREENER_DATA_ROOT` + `supervisor.sqlite3`), public API contract changes across all 9 routers, secret isolation, and deploy/runtime consolidation.
  7. **Live Host Verification (`Agent-Probe` / User Acceptance):** Windows Task Scheduler / launcher `-DryRun` + live single-checkout 2-core-process supervision probe after Phase 5.
- **Scale:** ~55 existing production/test files touched, ~22 new runtime/guard modules, ~16 new test files across `api/`, `web/`, and `deploy/`.

---

## Phased Delivery Plan & RFCs

### Summary Status Table

| Phase | RFC | Scope | Status | Depends On |
|---|---|---|---|---|
| Phase 0 | RFC-000 | Pre-Execution Worktree & Branch Reconciliation across 5 checkouts | ✅ DONE (`faaed590`) | None |
| Phase 1 | RFC-001 | Telemetry Store, Registry, Checkpoints, Breakers, Calendars, Quarantine & Containment Fixes (`api/`) | ✅ CODE DONE (`5dfc9bde`) | RFC-000 |
| Phase 2 | RFC-002 | Unified `FreshnessSupervisor`, Adapter Migration, Gap Healing, DAG, `SCREENER_DATA_ROOT` & Telegram (`api/`) | ✅ CODE DONE (`d30ab70d`) | RFC-001 |
| Phase 3 | RFC-003 | Unified Freshness & System Endpoints + Additive `chart_health` Across All 9 Routers + `X-Freshness-*` Headers (`api/` + TS types) | ✅ CODE DONE (`cd80ac66`) | RFC-002 |
| Phase 3b | RFC-003b | Merge Pair Trading (`claude/pair-trading-golive`), Path Compatibility (`cache.cache_root()`) & Observe-Only Freshness Integration | ✅ CODE DONE (`5e9b7eeb`) | RFC-003 |
| Phase 4 | RFC-004 | Root `FreshnessProvider` (`60s` `tick` / decoupled `1.5s` `in_flight`), `<FreshnessStrip />` on All 11 App Pages, `<ChartStatus />`, `/system` (`web/`) | ✅ CODE DONE (`741624f6`) | RFC-003b |
| Phase 5 | RFC-005 | Architectural Fitness Guards, Creator-Pause Cascade, Grouped Digest, Dead-API Probe, DPAPI/EnvironmentFile Secrets & Single-Checkout Consolidation (`deploy/`) | 🟡 CODE DONE (pending `vc-tester` EVL + owner cutover) | RFC-004 |

---

### RFC-000 (Phase 0): Pre-Execution Worktree & Branch Reconciliation

- **Summary:** Reconcile all 5 dirty checkouts into ONE clean canonical branch (`claude/freshness-unified`) before any Phase 1 code is written, eliminating multi-worktree drift and preserving critical fixes already in-flight.
- **Dependencies:** None.

#### Stage 0: Pre-Phase Research (STOP & Confirm Before Step 3)
- Inspect `git status --short` and `git log -5 --oneline` across all 5 checkouts:
  1. `C:\Users\jamir\documents\my_site` (164 dirty paths; includes `test_cli_guard.py:89` `os.path.normcase(...)` fix)
  2. `C:\Users\jamir\.omp\wt\comparison-live-20261128` (58 dirty paths; `claude/comparison-live-20261128`)
  3. `C:\Users\jamir\Documents\my_site-perp-stance-s1` (18 dirty paths; `claude/perp-rfc002-s2`)
  4. `C:\Users\jamir\Documents\my_site-perp-stance-s1-verify` (7 dirty paths; `claude/perp-stance-s1`)
  5. `C:\Users\jamir\mysite-feeder` (113 dirty paths; `37804d14` `route_feeder.py`, `route_source.py`, `register-route-feeder-task.ps1`)
- **STOP:** Present exact commit/merge inventory to user before executing branch consolidation.

#### Implementation Stages
1. **Branch Preservation:** Snapshot/commit dirty tracked/approved files on each branch (excluding local logs like `omp-*.log`, runtime caches, or private files) onto preservation branches so zero work is lost.
2. **Canonical Branch Merge:** Create `claude/freshness-unified` from the agreed base, merge/cherry-pick the 5 branches in conflict-minimizing order, explicitly preserving `api/tests/tooling_guards/test_cli_guard.py:89` (`os.path.normcase(os.path.abspath(dirpath)) == os.path.normcase(THIS_DIR)`).
3. **Rule Surface Parity:** Verify `CLAUDE.md` and `AGENTS.md` share byte-identical `<!-- ENTRY-SET:BEGIN --> ... <!-- ENTRY-SET:END -->` blocks.

#### Post-Phase Testing (RFC-000)
- **Run commands:**
  - `uv run --project api python -m pytest api/ -q`
  - `pnpm --filter web test`
  - `pnpm --filter web exec tsc --noEmit --incremental false`
  - `cd web && pnpm build:islands`
- **Verification Queries:** `git status --short` (no unexpected dirty files); Python byte-compare of `ENTRY-SET` in `CLAUDE.md` vs `AGENTS.md`.
- **Done Criteria:** All baseline suites pass on the single reconciled branch and user confirms Phase 0.

#### Implementation Checklist (RFC-000)
- [x] Step 0: Audit dirty files across all 5 checkouts & pause for user sign-off
- [x] Preserve/commit dirty state per worktree and merge onto canonical `claude/freshness-unified`
- [x] Verify `test_cli_guard.py:89` `os.path.normcase` and `CLAUDE.md`/`AGENTS.md` `ENTRY-SET` parity
- [x] Run baseline pytest, vitest, `tsc`, and `build:islands` -> confirm green

---

### RFC-001 (Phase 1): Telemetry Store, Registry, Checkpoints, Breakers, Calendars & Containment Fixes

- **Summary:** Build the zero-dependency resilience foundation in `api/data/`, fix `htf_store`/`direction_store`/`data_root()` containment and precedence, and harden `api/tests/conftest.py` isolation.
- **Dependencies:** RFC-000 ✅ VERIFIED.

#### Stage 0: Pre-Phase Research (STOP & Confirm Before Step 3)
- Read `api/data/cache.py`, `api/data/freshness.py`, `api/data/equities_calendar.py`, `api/data/htf_store.py`, `api/data/direction_store.py`, `api/data/htf_checkpoint.py`, `api/scripts/refresh_htf.py::reserve_etf_request`, and `api/tests/conftest.py`.
- Confirm sibling directory layout `<SCREENER_DATA_ROOT>/{cache,htf,direction,perp,state,quarantine,logs}` satisfies outside-repo + no-symlink/junction checks.
- **STOP:** Present research confirmation and schema check to user before writing code.

#### Implementation Stages
1. **Path Precedence, Containment Fixes & Test Isolation (`cache.py`, `htf_store.py`, `direction_store.py`, `watchlist.py`, `api/tests/conftest.py`):**
   - Implement `data_root()` in `api/data/cache.py` with exact precedence:
     1. If `cache.CACHE_ROOT != cache.DEFAULT_CACHE_ROOT`, derive `cache.CACHE_ROOT.parent` (ensures `isolated_cache` ALWAYS wins over ambient `SCREENER_DATA_ROOT` env vars).
     2. Else if `os.environ.get("SCREENER_DATA_ROOT")` is set, validate outside-checkout + no-symlink/NTFS-junction (`0x400`) and return it.
     3. Else return `%LOCALAPPDATA%\my_site\data` (Windows) or `/var/lib/my_site` (or `~/.local/share/my_site/data` fallback).
   - Resolve `cache.CACHE_ROOT`, `watchlist.DEFAULT_WATCHLIST_PATH`, `equities_store.DEFAULT_EQUITIES_PATH`, and `perp/paths.perp_root()` at call time from `data_root()` when explicit env overrides are absent.
   - Update `htf_store.private_root()` and `direction_store.database_path()` to protect ONLY the explicit checkout root (`Path(__file__).resolve().parents[2]`) and `cache.CACHE_ROOT`, **removing** the `if cache.CACHE_ROOT.name == 'cache' and cache.CACHE_ROOT.parent.name == 'data': ... parents[2]` heuristic so sibling `<SCREENER_DATA_ROOT>/{htf,direction}` stores work without raising `StoreError` or `HistoryError`.
   - Update `api/tests/conftest.py::isolated_cache` to set `CACHE_ROOT = tmp_path / "cache"` and `monkeypatch.setenv("SCREENER_DATA_ROOT", str(tmp_path))` (preventing cross-test leaks across `basetemp`), update the two `CACHE_ROOT == tmp_path` canary assertions (`api/tests/data/test_cache_atomic_writes.py:168` and `api/tests/scripts/test_refresh_cache.py:28`) to `tmp_path / "cache"`, and add an autouse fixture clearing `TELEGRAM_BOT_TOKEN` & `TELEGRAM_CHAT_ID`.
2. **Telemetry Store (`api/data/supervisor_store.py`):**
   - Initialize `<data_root>/state/supervisor.sqlite3` with `PRAGMA journal_mode=WAL; PRAGMA synchronous=NORMAL; PRAGMA busy_timeout=5000;` and schema version `1` covering all 8 tables (`dataset_state`, `job_checkpoints`, `circuit_breakers`, `rolling_budgets`, `first_seen_audit`, `alert_state`, `quarantine_log`, `supervisor_heartbeat`).
   - Implement `migrate_legacy_etf_budget(legacy_db_path)` (idempotent import of `bg-etf` timestamp from `htf-budget/budget.sqlite3` without ever loosening or resetting the 24h lock) and atomic `reserve_budget(budget_key, window_seconds, max_units, now_utc)` via `BEGIN IMMEDIATE`.
3. **Declarative Dataset Registry (`api/data/dataset_registry.py`):**
   - Define `@dataclass(frozen=True) class DatasetSpec` (`dataset_id` validated against `^[a-z0-9_]+$`, `domain`, `provider`, `recovery_mode`, `calendar_profile`, `freshness_ttl_seconds`, `stale_after_seconds`, `proactive_lead_seconds`, `priority`, `upstream_ids`, `budget_key`, `required_factors`, `min_history_bars`, `min_overlap_days`, `is_credential_gated`, `retryable_manually`, `retry_cooldown_seconds`, `handler_id`) and cycle-checked DAG helpers (`topological_order()`, `dependents_of()`).
4. **Persistent Circuit Breaker (`api/data/circuit_breaker.py`):**
   - `closed`/`open`/`half_open` state machine backed by `circuit_breakers` table: hysteresis (`consecutive_failures >= failure_threshold`), persisted UTC `cooldown_until_utc` across restarts, `time.monotonic()` cooldown progression immune to wall-clock/DST jumps, single `half_open` probe (`probe_in_flight=1`), closed error codes only (no raw `str(exc)`).
5. **Calendar-Aware Staleness & Gap Detector (`api/data/freshness_calendars.py`):**
   - Profiles: `crypto_24x7`, `xnys_cash` (via `equities_calendar.py`), `macro_lag_2bd` (2-business-day macro lag), `daily_utc_window`.
   - `detect_series_gaps(...)` separates recoverable `backfillable` gaps from missed `forward_only` windows (recorded as explicit `permanent_gaps`, zero interpolation, zero zero-fill, zero historical retry loops).
6. **Staging, Quarantine, Schema Drift & First-Seen Audit (`api/data/staging_quarantine.py`):**
   - Validates staging payloads before replacing active cache (rejects empty/malformed/NaN/Inf/partial-zero artifacts; enforces `required_factors`, `min_history_bars`, `min_overlap_days`).
   - Compatible version bump -> `RECONCILE_COMPATIBLE`; breaking schema/unit/shape change -> quarantines **bounded response body only** (never request headers/`x-api-key`, never exposed via API) under `<data_root>/quarantine/<dataset_id>/<ts>.bin`, stores `quarantine_path` **strictly relative** to `SCREENER_DATA_ROOT` in `quarantine_log`, preserves active cache, raises `schema_drift_quarantined` flag.
   - `record_first_seen_revisions(...)` updates `first_seen_audit` preserving `first_seen_utc`; `prune_bounded_artifacts(...)` enforces per-payload + total-quarantine byte caps and retention days without deleting forward-only archives (`liqtide`, `narrative`, `onchain`, `perp`, `htf`).

#### Files/Modules Touched (RFC-001)
- Create: `api/data/supervisor_store.py`, `api/data/dataset_registry.py`, `api/data/circuit_breaker.py`, `api/data/freshness_calendars.py`, `api/data/staging_quarantine.py`
- Modify: `api/data/cache.py`, `api/data/htf_store.py`, `api/data/direction_store.py`, `api/data/watchlist.py`, `api/data/equities_store.py`, `api/data/perp/paths.py`, `api/tests/conftest.py`, `api/tests/data/test_cache_atomic_writes.py`, `api/tests/scripts/test_refresh_cache.py`
- Create tests: `api/tests/data/test_supervisor_store.py`, `api/tests/data/test_freshness_calendars.py`, `api/tests/data/test_circuit_breaker.py`, `api/tests/data/test_quarantine_staging.py`

#### Post-Phase Testing (RFC-001)
- **Run command:** `uv run --project api python -m pytest api/tests/data/test_supervisor_store.py api/tests/data/test_freshness_calendars.py api/tests/data/test_circuit_breaker.py api/tests/data/test_quarantine_staging.py -q`
- **Verification Queries:**
  - `PRAGMA journal_mode;` -> `wal`
  - `SELECT name FROM sqlite_master WHERE type='table' ORDER BY name;` -> all 8 tables
  - `SELECT dataset_id, quarantine_path FROM quarantine_log;` -> strictly relative path, zero OS root prefix
- **Done Criteria:** All Phase 1 tests pass (including `budget.sqlite3` edge cases & sibling `htf`/`direction` roots), DB schema verified, and user confirms Phase 1.

#### Implementation Checklist (RFC-001)
- [x] Step 0: Read target storage/calendar/conftest files and pause for user sign-off
- [x] Fix `data_root()` precedence, `htf_store`/`direction_store` sibling containment, and `conftest.py` (`isolated_cache` + Telegram env clear)
- [x] Write failing unit tests -> implement `supervisor_store.py`, `dataset_registry.py`, `circuit_breaker.py`, `freshness_calendars.py`, `staging_quarantine.py` -> verify green
- [x] Run Phase 1 pytest suite + DB schema/path verification -> present summary

---

### RFC-002 (Phase 2): Unified `FreshnessSupervisor`, Adapter Migration, Gap Healing, DAG & Telegram

- **Summary:** Implement `FreshnessSupervisor`, migrate all workers/adapters/scripts onto declarative registry jobs, wire non-blocking `cached_reads_only()` on FRED/DefiLlama, enforce atomic writes everywhere without violating `test_cache_atomic_writes.py:164`, and add redacted `httpx` Telegram escalation & daily Brussels digest.
- **Dependencies:** RFC-001 ✅ VERIFIED.

#### Stage 0: Pre-Phase Research (STOP & Confirm Before Step 3)
- Read `api/main.py`, `api/data/refresh_worker.py`, `api/data/equities_refresh.py`, `api/data/spot_volume_refresh.py`, `api/data/attention_pc_refresh.py`, `api/data/etf_flows_adapter.py`, `api/data/fred_adapter.py`, `api/data/defillama_adapter.py`, `api/analytics/cointegration/pairs_response.py`, `api/scripts/refresh_htf.py`, `api/scripts/collect_perp.py`, `api/scripts/route_feeder.py`, and all remaining `os.replace(` callers (`chart_markers.py`, `equities_hyperliquid.py`, `layout.py`, `x_raw.py`, `perp/securefs.py`, `perp/textlog.py`, `trends_campaign.py`).
- **STOP:** Present dataset DAG map, `os.replace` migration/allowlist table, and HTF per-provider checkpoint plan to user before editing code.

#### Implementation Stages
1. **Unified `FreshnessSupervisor` Engine (`api/data/freshness_supervisor.py`):**
   - Single scheduler thread using `heapq` (`(priority, due_monotonic, dataset_id)`) + `threading.Event` + bounded `ThreadPoolExecutor(max_workers=4)`.
   - Priority-staggered cold boot (`bootstrapping=1` until priority-1 live boards pass), pre-expiry proactive refresh (`expiry_utc - proactive_lead_seconds`), `15s` heartbeat (`supervisor_heartbeat`), DAG downstream recompute + exact `upstream_dataset_id`/`reason`/`next_attempt_utc` propagation, `forward_only` permanent-gap honesty, and bounded retention sweep.
2. **Adapter Migration, Completeness & Atomic Concurrency (`api/data/supervisor_adapters.py` + existing adapters):**
   - Register all domains including `direction` (`upstream_ids=("btc_1d", "eth_1d", "liqtide", "htf_evidence")`) and `route_feeder` heartbeat (syncing `<cache>/attention/_reports/route_source.json` -> `supervisor_heartbeat` row `route-feeder`).
   - Add `cached_reads_only()` context manager to `fred_adapter.py` and `defillama_adapter.py` so `regime` and `btc_legs` HTTP GETs never block on external fetches (`AC2`).
   - Add `threading.Lock` + atomic `_swap_into_place()` around `pairs_response.compute_and_persist()` / `recompute_if_needed()`.
   - Refactor `refresh_htf.py` into per-provider checkpointed steps (`coinmetrics`, `bitview`, `ofr`, `etf`) **before** `reserve_etf_request()`, preserving `reserve_etf_request(now, path)` signature for `test_htf_sources.py`.
   - Run `collect_perp.py` on a dedicated supervisor worker thread (never FastAPI's event loop due to `asyncio.run`), mapping exit `0`->`ok`, `2`->`warning` (preserving `takeover-guard-left` as operator-actionable), `1`->`error`/breaker.
   - Add read-only `gh_snapshot_sync` task (`httpx` with `follow_redirects=False`, bounded payload, staging-validated, merge-only into `SCREENER_DATA_ROOT`, never `git pull` or `shell=True`).
   - Migrate or allowlist all remaining `os.replace(` callers (`etf_flows_adapter.py`, `watchlist.py`, `equities_store.py`, `lse_adapter.py`, `chart_markers.py`, `equities_hyperliquid.py`, `layout.py`, `x_raw.py`, `perp/securefs.py`, `perp/textlog.py`, `trends_campaign.py`, `pairs_response.py`) through `cache._replace_atomic`, preserving `test_cache_atomic_writes.py:164` (`inspect.getsource(cache).count(".to_parquet(") == 1`) and updating `test_layout_store.py:165`.
   - Wire `api/main.py` lifespan to `FreshnessSupervisor` while keeping `SCREENER_REFRESH_WORKER=0` test isolation and bridging `refresh_worker` / `equities_refresh` / `spot_volume_refresh`.
3. **Hardened Telegram Notifier & Daily Brussels Digest (`api/data/telegram_notifier.py`):**
   - `httpx.Client(follow_redirects=False)`, suppressing `httpx` INFO URL logging and redacting bot tokens/chat IDs/raw exceptions (closed error codes only stored in `alert_state` and logs).
   - Hysteresis + dedup + quiet hours (`23:00–07:00 Europe/Brussels`) + single recovery notice (`AC19`) + scheduled Brussels morning digest (`AC20`) guarded by `last_digest_date_brussels`.

#### Files/Modules Touched (RFC-002)
- Create: `api/data/freshness_supervisor.py`, `api/data/supervisor_adapters.py`, `api/data/telegram_notifier.py`
- Modify: `api/main.py`, `api/data/{cache,etf_flows_adapter,fred_adapter,defillama_adapter,pytrends_adapter,liqtide_adapter,lse_adapter,equities_hyperliquid,watchlist,equities_store,layout,chart_markers,refresh_worker,equities_refresh,spot_volume_refresh,attention_pc_refresh}.py`, `api/data/attention/x_raw.py`, `api/data/perp/{securefs,textlog}.py`, `api/analytics/cointegration/pairs_response.py`, `api/scripts/{refresh_htf,collect_perp,trends_campaign}.py`, `api/tests/data/test_layout_store.py`
- Create tests: `api/tests/data/test_freshness_supervisor.py`, `api/tests/data/test_telegram_notifier.py`, `api/tests/data/test_dag_propagation.py`, `api/tests/data/test_atomic_concurrency.py`

#### Post-Phase Testing (RFC-002)
- **Run command:** `uv run --project api python -m pytest api/tests/data/test_freshness_supervisor.py api/tests/data/test_dag_propagation.py api/tests/data/test_telegram_notifier.py api/tests/data/test_atomic_concurrency.py -q` then `uv run --project api python -m pytest api/ -q`
- **Includes explicit tests for:** Windows `PermissionError` retry (`os.name="nt"`), SQLite WAL `BUSY` 2-writer contention, `budget.sqlite3` edge cases, `first_seen_audit` round-trip via `fred_adapter` & `htf_store`, per-provider HTF checkpoint before `reserve_etf_request()`, and `httpx` token/URL redaction.
- **Done Criteria:** Full `api/` pytest suite passes (`exit 0`), DB state verified, and user confirms Phase 2.

#### Implementation Checklist (RFC-002)
- [x] Step 0: Audit adapters, `os.replace` callers, and DAG map; pause for user sign-off
- [x] Write failing tests -> implement `freshness_supervisor.py`, `supervisor_adapters.py`, `dag_propagation`, and `telegram_notifier.py` (with URL/error redaction) -> verify green
- [x] Add `cached_reads_only()` to `fred_adapter`/`defillama_adapter`, lock `pairs_response`, checkpoint `refresh_htf.py`, wrap `collect_perp.py` on worker thread, harden `os.replace` callers -> verify `test_cache_atomic_writes.py` & `test_layout_store.py`
- [x] Wire `api/main.py` lifespan -> run full `uv run --project api python -m pytest api/ -q`

---

### RFC-003 (Phase 3): Unified API Freshness & System Endpoints + Additive `chart_health` Across All 9 Routers

- **Summary:** Expose `/api/freshness/summary`, `/api/freshness/retry`, and `/api/system/status`; add additive optional `chart_health: ChartHealth | None = None` across all 9 page routers; preserve exact-equality JSON mutation payloads using `X-Freshness-Revision` and `X-Freshness-In-Flight` response headers; bridge legacy worker endpoints.
- **Dependencies:** RFC-002 ✅ VERIFIED.

#### Stage 0: Pre-Phase Research (STOP & Confirm Before Step 3)
- Read all 9 routers/analytics/models plus strict contract tests (`test_series_api.py`, `test_no_narrative_verdict_fields.py`, `test_watchlist.py`, `test_watchlist_cap.py`, `test_equities_router.py`, `test_baskets.py`, `test_layout.py`, `test_btc_legs_router.py`, `test_regime_components.py`, `test_discovery.py`, `test_sources.py`, `test_discovery_history.py`, `test_refresh_router.py`, `test_equities_status_router.py`, `test_refresh_startup.py`).
- **STOP:** Present additive `chart_health` + `X-Freshness-*` header plan and strict test update list to user before editing code.

#### Implementation Stages
1. **Freshness & System Endpoints (`api/models/freshness.py`, `api/routers/freshness.py`, `api/routers/system.py`):**
   - Implement `GET /api/freshness/summary`, `POST /api/freshness/retry` (`415` non-JSON, `422` query params/invalid target, `409` locked budget or credential/geo-blocked, `429` cooldown via atomic SQLite check-and-set, `503` supervisor stopped, `202` accepted), and `GET /api/system/status` (relative `quarantine_path` only, zero raw secrets/payloads, zero banned verdict words).
   - Bridge `api/routers/refresh.py` (`STATUS_KEYS` preserved) and `POST /api/equities/refresh` through the same supervisor + retry/lock/cooldown guards.
   - Update `test_refresh_startup.py` and `test_series_api.py` explicitly where supervisor lifecycle replaces standalone worker internals.
2. **Additive `chart_health: ChartHealth | None = None` Across All 9 Routers (`AC3`, `AC4`, `AC11`):**
   - Extend `api/analytics/chart_health.py` to populate `state`, `reasons`, `source`, `as_of`, `fetched_at`, `reason`, `upstream_dataset`, `next_attempt_utc`.
   - Keep `ChartSeries.health` / `SpaghettiLine.health` on Screener & Equities, and add additive `chart_health: ChartHealth | None = None` to `BtcLegChartResponse`, `RegimeComponent`/`RegimeComponentsResponse`, `HtfEvidence` (or snapshot), `DiscoverySourceRow` (avoiding collision with `DiscoverySourceRow.health: DiscoverySourceHealth`), `NarrativeHistorySeries`/`NarrativeMindshareResponse`, `PairsResponse`/`PairDetailResponse`, `ChainGrowth`/`OnchainGrowthResponse`, `PerpSeries`/`PerpSeriesResponse` (strict `extra="forbid"`), and `Direction` snapshot models.
   - Update `web/lib/types/*.ts` and strict backend/TS test assertions listed in Touchpoints.
3. **Mutation Auto-Enqueue via HTTP Headers & CORS Exposure (`AC2`):**
   - `POST`/`DELETE` on `watchlist.py`, `equities.py`, `baskets.py`, `layout.py`, and `direction.py` enqueue targeted supervisor refresh jobs and attach `X-Freshness-Revision` and `X-Freshness-In-Flight` HTTP response headers, keeping JSON response bodies 100% unchanged.
   - Update `api/main.py::_cors_options` (`CORSMiddleware`) to set `expose_headers=["X-Freshness-Revision", "X-Freshness-In-Flight"]` so cross-origin `fetch()` (`:3000` -> `:8000`) can read both headers (compatible with `api/tests/deploy/test_main_cors.py`; verify cross-origin header readability in `test_freshness_router.py` and `freshness-all-pages.spec.ts`).

#### Files/Modules Touched (RFC-003)
- Create: `api/models/freshness.py`, `api/routers/freshness.py`, `api/routers/system.py`
- Modify: `api/main.py`, `api/analytics/chart_health.py`, all 9 router/analytics/model sets, `web/lib/types/*.ts`, and strict contract tests listed in Touchpoints.
- Create tests: `api/tests/routers/test_freshness_router.py`, `api/tests/routers/test_system_router.py`, `api/tests/routers/test_uniform_chart_health.py`

#### Post-Phase Testing (RFC-003)
- **Run command:** `uv run --project api python -m pytest api/tests/routers/ api/tests/perp/test_series_api.py api/tests/analytics/test_no_narrative_verdict_fields.py api/tests/deploy/test_refresh_startup.py -q` then `uv run --project api python -m pytest api/ -q` and `pnpm --filter web exec tsc --noEmit --incremental false`
- **Done Criteria:** All router/contract tests and `tsc` pass, `X-Freshness-*` headers verified on mutations, and user confirms Phase 3.

#### Implementation Checklist (RFC-003)
- [x] Step 0: Audit all 9 routers & strict contract tests; pause for user sign-off
- [x] Write failing tests -> implement `/api/freshness/summary`, `/api/freshness/retry`, `/api/system/status` + legacy bridges -> verify green
- [x] Add additive `chart_health` across all 9 routers + TS types + update strict contract tests -> verify green
- [x] Wire `X-Freshness-*` headers on mutation endpoints -> run full `api/` pytest & `tsc`

---

### RFC-003b (Phase 3b): Merge Pair Trading, Path Compatibility & Observe-Only Integration

- **Summary:** Non-destructively snapshot and merge `claude/pair-trading-golive` (`C:\Users\jamir\Documents\my_site-pair-trading`) into `claude/freshness-unified`, resolve the 4 shared-file merge conflicts (`api/main.py`, `web/islands/entry.js`, `web/e2e/route-inventory.ts`, `web/playwright.config.ts`), migrate all 7 `api/data/pair_trading/*.py` `cache.CACHE_ROOT` calls to `cache.cache_root()` (keeping `bar_store._connect()` independent), register `"pair_trading"` as `recovery_mode="observe_only"` into `dataset_registry`, `supervisor_store`, `/api/freshness/summary`, `/api/system/status`, and Telegram escalation/digest (returning HTTP `409` on manual retry), and preserve `test_no_verdict_contract.py`, `test_collector_deploy.py`, and `test_supply_archive_launcher.py`.
- **Dependencies:** RFC-003 (`✅ CODE DONE cd80ac66`).

#### Stage 0: Pre-Phase Research (STOP & Confirm Before Step 3)
- Non-destructively inspect `git status --short` and `git log -5 --oneline` in `C:\Users\jamir\Documents\my_site-pair-trading` (verifying `bar_store.py` `_connect()`, `test_bar_store_*.py`, `perps-branch-merge-coordination_NOTE_27-11-26.md`, `pair-trading-HANDOVER_06-12-26.md`, and ignoring `web/e2e/.pair-trading-manifest.json`).
- Read `api/data/dataset_registry.py`, `api/data/freshness_supervisor.py`, `api/data/supervisor_adapters.py`, `api/routers/freshness.py`, `api/routers/system.py`, `api/tests/comparison_fixture.py`, `api/tests/comparison_e2e.py`, `web/e2e/fixture-config.ts`, `deploy/start-api.ps1`, `deploy/start-web.ps1`, and `api/data/pair_trading/{bar_store,budget,coingecko_store,collector_heartbeat,fx_kraken,sources,supply_archive}.py`.
- **STOP:** Present exact non-destructive preservation command, conflict resolution diff, and `observe_only` registry design to user before merging/editing.

#### Implementation Stages
1. **Non-Destructive Snapshot, `.gitignore` & Branch Merge (`my_site-pair-trading` -> `claude/freshness-unified`):**
   - Use an isolated temporary `GIT_INDEX_FILE` + `git commit-tree` / `git update-ref` to snapshot any uncommitted Pair Trading files (`bar_store.py` `_connect()` fix if uncommitted, `test_bar_store_*.py`, `pair-trading-HANDOVER_06-12-26.md`, `perps-branch-merge-coordination_NOTE_27-11-26.md`, explicitly excluding `web/e2e/.pair-trading-manifest.json`) onto a preservation branch without touching `C:\Users\jamir\Documents\my_site-pair-trading`'s `HEAD`, index, or working tree.
   - Add `web/e2e/.pair-trading-manifest.json` to `.gitignore` (`P16`).
   - Merge into `claude/freshness-unified` in `C:\Users\jamir\documents\my_site` and resolve the 4 shared files:
     - `api/main.py`: include `from api.routers import pair_trading` + `app.include_router(pair_trading.router)` after `pairs.router` (no lifespan hook; `FreshnessSupervisor` stays sole lifespan worker).
     - `web/islands/entry.js`: keep Pair Trading's 3 island imports/exports (`mountPairTradingScreen`, `mountPairTradingCoMovement`, `mountPairTradingRatio`) alongside existing islands.
     - `web/e2e/route-inventory.ts`: keep Pair Trading's 3 routes (`/pair-trading`, `/pair-trading/pair`, `/pair-trading/pair?long=AVAX&short=HBAR`) alongside `/bitcoin-context` (leaving `/system` for `RFC-004`).
     - `web/playwright.config.ts`: keep Pair Trading's `testMatch` entries (`pair-trading-screen.spec.ts`, `pair-trading-pair.spec.ts`) directly in `RFC-003b`.
2. **Playwright/E2E Fixture Wiring (`P16`, `P17`) & Path Compatibility (`api/data/pair_trading/`):**
   - Wire `PAIR_TRADING_IDENTITY_PATH`, `PAIR_TRADING_SOURCES_PATH`, `PAIR_TRADING_COLLECTOR="0"`, and `seed_e2e_pair_trading.main()` seeding in `api/tests/comparison_fixture.py`, `api/tests/comparison_e2e.py`, `web/e2e/fixture-config.ts`, and `web/playwright.config.ts` directly inside `RFC-003b`. Keep `web/e2e/pair-trading-screen.spec.ts` and `web/e2e/pair-trading-pair.spec.ts` importing `@playwright/test` directly without `offline-fixture.ts`'s frozen `2026-11-27` clock (because `seed_e2e_pair_trading.py` and `pair-trading-screen.spec.ts` anchor against real browser `new Date()`).
   - Migrate all 7 `cache.CACHE_ROOT` references to `cache.cache_root()`: `bar_store.py:110`, `budget.py:153`, `coingecko_store.py:73`, `collector_heartbeat.py:32`, `fx_kraken.py:179`, `sources.py:138`, `supply_archive.py:64` so `SCREENER_DATA_ROOT` resolves cleanly to `<SCREENER_DATA_ROOT>/cache/pair_trading` without split roots, explicit `SCREENER_CACHE_ROOT` (`-CacheRoot` in standalone scripts) still resolves, and `isolated_cache` isolates cleanly.
   - Keep `api/data/pair_trading/bar_store.py::_connect()` as an independent per-call UTC-pinned DuckDB connection (`with _connect() as conn:`), NEVER routing it through `cache._connect()`.
   - Audit `api/data/pair_trading/*.py` for any raw `os.replace(` or `.to_parquet(` calls and route through `cache._replace_atomic` / `cache._atomic_to_parquet` (preserving atomic safety & `RFC-005` guard compatibility).
   - Clear `$env:PAIR_TRADING_COINGECKO_DEMO_KEY` at launcher startup in `deploy/start-api.ps1` and `deploy/start-web.ps1` (`P14`) so neither API nor Next.js inherits a user-level `setx` CoinGecko demo key (only `mysite-pair-collector` / `mysite-pair-archive` resolve DPAPI/key material).
3. **Observe-Only Integration, Sanitized Telemetry & Unit Tests (`AC12`, `AC15`, `AC19`, `AC20`):**
   - Update `api/data/dataset_registry.py`: add `"pair_trading"` to `VALID_DOMAINS`, expand `RecoveryMode = Literal["backfillable", "forward_only", "derived", "observe_only"]`, update `DatasetSpec.__post_init__`, and register `observe_only` Pair Trading specs (for `mysite-pair-collector` & `mysite-pair-archive`).
   - Update `api/data/freshness_supervisor.py` & `api/data/supervisor_adapters.py`: skip scheduling `recovery_mode == "observe_only"` datasets; passively sync Pair Trading telemetry (`heartbeat.json`, `job_runs.json`, `_status/*.json`, `_budget/*.json`, `supply/archive/`) into `supervisor_store` (`dataset_state`, `rolling_budgets`, `supervisor_heartbeat` row `pair-collector`); **sanitize/map** `pair_trading` `heartbeat.json` / `_status/*.json` `error` and `reason` fields to closed reason/status codes (no raw `str(exc)`, no OS file paths, and no `no_verdict.py` `VALUE_WORDS` or `profit`/`loss` terms) before returning `ChartHealth` or supervisor telemetry (`P14`).
   - Update `api/routers/freshness.py`, `api/routers/system.py`, and `api/data/telegram_notifier.py`: `GET /api/freshness/summary` reports `"pair_trading"` with `retry_allowed: false` and **`retry_blocked_reason: "observe-only"`** (pinned string value `"observe-only"` across endpoints and tests, while `RecoveryMode` stays `"observe_only"` — `P18`); `POST /api/freshness/retry` on `domain="pair_trading"` or any `observe_only` dataset returns HTTP `409 Conflict`; `GET /api/system/status` surfaces `pair_trading` datasets, `pair-collector` heartbeat, rolling budgets, and `supply/archive/` telemetry (zero banned words); Telegram escalation & daily Brussels digest monitor `pair_trading` health/breaker/budget faults with zero leaked tokens/URLs.
   - Write explicit unit tests in `api/tests/routers/test_pair_trading_freshness.py` (and/or `api/tests/data/test_freshness_supervisor.py`) proving: (a) `FreshnessSupervisor` **never** schedules `observe_only` datasets, (b) `supervisor_adapters` tolerates missing or corrupt Pair Trading telemetry files (`heartbeat.json`, `_status/*.json`), (c) `error`/`reason` fields are sanitized to closed codes without `str(exc)`, OS paths, `VALUE_WORDS`, or `profit`/`loss`, and (d) `retry_blocked_reason == "observe-only"` + HTTP `409` on retry (`P14`, `P18`).
   - Verify `api/tests/pair_trading/test_no_verdict_contract.py` (`no_verdict.py` `FIELD_WORDS`, `VALUE_WORDS`, `COMOVE_WORDS`, zero new `FACTUAL_EXCEPTIONS`, `generated_at` and `sources` on all `SECTION_MODELS`), plus optional additive `chart_health: ChartHealth | None = None` readiness cleanly vetted against `no_verdict.py` banned tokens, and verify `test_collector_deploy.py` & `test_supply_archive_launcher.py` pass unchanged.

#### Files/Modules Touched (RFC-003b)
- Merge from `claude/pair-trading-golive`: `api/{routers,models,analytics,data}/pair_trading/**`, `api/scripts/seed_e2e_pair_trading.py`, `api/tests/pair_trading/**`, `web/app/pair-trading/**`, `web/components/pair-trading/**`, `web/islands/pair-trading-*.svelte`, `web/lib/{api,types}/pair-trading/**`, `web/e2e/pair-trading-*.spec.ts`, `deploy/pair-trading/**`, `process/features/pair-trading/**`
- Resolve conflicts: `api/main.py`, `web/islands/entry.js`, `web/e2e/route-inventory.ts`, `web/playwright.config.ts`
- Modify: `.gitignore` (ignore `web/e2e/.pair-trading-manifest.json`), `api/tests/comparison_fixture.py`, `api/tests/comparison_e2e.py`, `web/e2e/fixture-config.ts`, `deploy/start-api.ps1`, `deploy/start-web.ps1`, `api/data/pair_trading/{bar_store,budget,coingecko_store,collector_heartbeat,fx_kraken,sources,supply_archive}.py`, `api/data/{dataset_registry,freshness_supervisor,supervisor_adapters,telegram_notifier}.py`, `api/routers/{freshness,system}.py`
- Create tests: `api/tests/routers/test_pair_trading_freshness.py`

#### Post-Phase Testing (RFC-003b)
- **Run commands:**
  - `uv run --project api python -m pytest api/tests/pair_trading/ api/tests/routers/ api/tests/data/ -q`
  - `pnpm --filter web test`
  - `pnpm --filter web exec tsc --noEmit --incremental false`
  - `cd web; pnpm build:islands`
- **Done Criteria:** `my_site-pair-trading` checkout untouched; `no_verdict`, deploy shape, `cache.cache_root()`, `bar_store._connect()`, `observe_only` summary/`409` retry/`/api/system/status`/Telegram tests, Vitest, `tsc`, and `build:islands` all exit `0`, and user confirms Phase 3b.

#### Implementation Checklist (RFC-003b)
- [x] Step 0: Inspect `my_site-pair-trading` status, `dataset_registry.py`, and 7 `CACHE_ROOT` helpers; pause for user sign-off
- [x] Snapshot uncommitted Pair Trading files via isolated temp `GIT_INDEX_FILE` and merge into `claude/freshness-unified` resolving the 4 shared files
- [x] Migrate all 7 `api/data/pair_trading/*.py` helpers to `cache.cache_root()` (preserving `bar_store._connect()`) & align atomic writes
- [x] Write failing tests -> add `observe_only` / `pair_trading` into `dataset_registry`, `supervisor_store`, `FreshnessSupervisor`, `/api/freshness/*`, `/api/system/status`, and Telegram -> verify all backend, Vitest, `tsc`, and `build:islands` gates pass

---

### RFC-004 (Phase 4): Root `FreshnessProvider`, `<FreshnessStrip />` on All 11 App Pages, `<ChartStatus />` & `/system`

- **Summary:** Mount root `FreshnessProvider` in `web/app/layout.tsx` (with `tick` at `60_000 ms` decoupled from `1_500 ms` `in_flight` fast-polling), deploy shared `<FreshnessStrip />` + expandable `<ChartStatus />` across all 11 app pages (the original 9 pages plus `/pair-trading` & `/pair-trading/pair`) + `/system`, preserve all existing E2E contracts (`BtcLegChart` unmounted on `/screener`, `--ink-1` WCAG contrast, `<CoinGeckoAttribution />` `toHaveCount(1)` and zero `FORBIDDEN_WORDS` on `/pair-trading*`, zero banned words on `/system`), and run Playwright E2E.
- **Dependencies:** RFC-003b (`✅ CODE DONE 5e9b7eeb`; merge `91a2537a`, `RFC-003` `cd80ac66`).

#### Stage 0: Pre-Phase Research (STOP & Confirm Before Step 3)
- Read `web/app/layout.tsx`, `web/components/shell/AppNav.tsx`, `web/lib/live-poll.ts`, `web/lib/same-data.ts`, `web/components/screener/LiveProvider.tsx`, `web/components/screener/FreshnessStrip.tsx`, `web/components/chart/ChartStatus.tsx`, `web/app/pair-trading/layout.tsx`, `web/components/pair-trading/status/{CollectionStatus,SectionStatus}.tsx`, `web/e2e/route-inventory.ts`, `web/playwright.config.ts`, `web/e2e/screener.spec.ts`, `web/e2e/perp-label-scope.spec.ts`, `web/e2e/pair-trading-{screen,pair}.spec.ts`, and `api/tests/comparison_e2e.py`.
- **STOP:** Present UI wiring + `tick`/`dataVersion` decoupling + E2E seeder plan to user before editing code.

#### Implementation Stages
1. **Root `FreshnessProvider` & `tick` Decoupling (`web/lib/live-poll.ts`, `web/components/freshness/FreshnessProvider.tsx`, `web/app/layout.tsx`):**
   - `LivePoller` keeps `tick` strictly on the `60_000 ms` idle poll loop (`ScreenerBoard`, `DrillDownView`, `ChartMarkersProvider`, `live-refresh.spec.ts`, `chart-comparison.spec.ts` unaffected).
   - Separate `1_500 ms` `in_flight` fast-poll timer runs only while `in_flight === true` or after `notifyMutation(headers)` (reading `X-Freshness-Revision` / `X-Freshness-In-Flight`), and increments `dataVersion` ONLY when `freshness_revision` advances or `in_flight` transitions `true -> false`.
   - Mount `<FreshnessProvider>` once in `web/app/layout.tsx`; remove `<LiveProvider>` wrappers from `web/app/screener/page.tsx` and `web/components/equities/EquitiesScreener.tsx` while keeping `LiveProvider` dual-mode (isolated `LivePoller` when custom `fetchStatus`/`mono`/`intervalMs` props are passed in unit tests).
   - Update `web/lib/same-data.ts` (`shareStructure`) so `chart_health.fetched_at` is **not** masked for `<ChartStatus />` while keeping volatile server/next-attempt clocks from churning chart island props.
2. **Unified `<FreshnessStrip />` Across All 11 App Pages (`AC1`, `AC2`, `AC5`, `AC7`, `AC8`):**
   - Preserve `.freshness-strip` `--ink-1` text (using coloured borders/badges for WCAG 4.5:1 `contrast.spec.ts`), preserve existing `data-testid`s and Screener/Equities copy, add distinct `"Refreshing…"`, `"API server unreachable (retrying…)"`, `"Supervisor stopped"`, `"Bootstrapping…"`, `"Upstream provider degraded"`, schema-drift quarantine alert, Brussels clock, and rate-limited retry button (disabled/hidden with unlock time or observe-only/operator action when locked/credential-gated).
   - Render `<FreshnessStrip domain="..." />` on all 11 app pages (`/` Direction, `/screener`, `/equities`, `/regime`, `/bitcoin-context`, `/narrative`, `/pairs`, `/pairs/[a]/[b]`, `/onchain`, `/perp`, plus `web/app/pair-trading/layout.tsx` covering `/pair-trading` & `/pair-trading/pair` alongside/enhancing `SectionStatus`/`CollectionStatus`) + `/system`.
   - On `/pair-trading*`, keep `<CoinGeckoAttribution />` strictly singular (`toHaveCount(1)`), preserve `CollectionStatus.test.tsx`, keep retry disabled/read-only (`observe_only`), and emit zero `FORBIDDEN_WORDS` / `profit|loss` tokens on `<main>` text (`pair-trading-screen.spec.ts`, `pair-trading-pair.spec.ts`).
3. **Uniform Expandable `<ChartStatus />` Everywhere (`AC3`, `AC4`):**
   - Preserve existing `summary[aria-label]` substrings in `ChartStatus.tsx`, render `Source`, `As of`, `Fetched`, `Reason` (plus `upstream_dataset` / `next_attempt_utc` when inherited), and attach `<ChartStatus />` to all chart containers across all 11 app pages — including Pair Trading's `ScreenChart.tsx`, `CoMoveBlock.tsx`, and `PairCharts.tsx` (ensuring status text obeys `FORBIDDEN_WORDS` / `no_verdict` rules) while keeping `BtcLegChart.tsx` instrumented as a component yet **unmounted** on `/screener` per `screener.spec.ts` / `brussels-time.spec.ts`.
   - Update affected TS test fixtures listed in Touchpoints (including `web/components/pair-trading/__tests__/*.test.tsx` if impacted).
4. **`/system` Live Operations View & E2E Harness (`AC15`):**
   - Create `web/components/system/SystemStatusView.tsx` and `web/app/system/page.tsx` + `AppNav.tsx` link (zero words matching `\b(?:aggressive|delta-neutral|delta\s+neutral|passive|bullish|bearish)\b`).
   - Add `/system` alongside `/bitcoin-context` and Pair Trading's routes (`/pair-trading`, `/pair-trading/pair`, `/pair-trading/pair?long=AVAX&short=HBAR`) in `web/e2e/route-inventory.ts` and preserve Pair Trading specs alongside new specs in `web/playwright.config.ts` `testMatch`; update `web/test-e2e.mjs::runDailyGap()` to `delete d18Env.COMPARISON_E2E` (symmetric with `standardEnv`'s `delete standardEnv.D18_E2E`) so running `pnpm test:e2e` with `COMPARISON_E2E=1` does not throw `Select exactly one offline fixture mode` during the `d18` pass; extend `api/tests/comparison_e2e.py` seeder for multi-domain + `supervisor.sqlite3` state (building atop `RFC-003b`'s `seed_e2e_pair_trading.main()` integration); test `"API server unreachable (retrying…)"` via Playwright `page.route` abort. Keep `/pair-trading*` un-frozen in `freshness-all-pages.spec.ts` (or assert `<FreshnessStrip />` / `<ChartStatus />` cleanly without `offline-fixture.ts`'s frozen `2026-11-27` clock so Pair Trading real-date anchors remain unbroken — `P17`), while `pair-trading-screen.spec.ts` and `pair-trading-pair.spec.ts` stay on `@playwright/test`.

#### Files/Modules Touched (RFC-004)
- Create: `web/lib/api/freshness.ts`, `web/lib/types/freshness.ts`, `web/components/freshness/FreshnessProvider.tsx`, `web/components/system/SystemStatusView.tsx`, `web/app/system/page.tsx`, `web/components/freshness/__tests__/FreshnessProvider.test.tsx`, `web/components/system/__tests__/SystemStatusView.test.tsx`, `web/e2e/freshness-all-pages.spec.ts`, `web/e2e/system-status.spec.ts`
- Modify: `web/app/layout.tsx`, `web/components/shell/AppNav.tsx`, `web/lib/{live-poll,refresh-strip,chart-freshness,same-data}.ts`, `web/lib/api/{watchlist,equities,layout,direction,attention}.ts`, `web/components/screener/{LiveProvider,FreshnessStrip,ScreenerBoard,CoinPanel,DrillDownView,RsiChart,SpaghettiChart,BtcLegChart}.tsx`, `web/components/chart/{ChartStatus,ChartMarkersProvider}.tsx`, remaining 8 original page components + `web/app/pair-trading/layout.tsx`, `web/components/pair-trading/status/{CollectionStatus,SectionStatus}.tsx`, `web/components/pair-trading/{screen/ScreenChart,co-movement/CoMoveBlock,pair/PairCharts}.tsx`, `web/components/pair-trading/__tests__/CollectionStatus.test.tsx`, `web/components/pair-trading/__tests__/ScreenView.test.tsx`, `web/components/pair-trading/__tests__/co-movement-view.test.tsx`, `web/components/pair-trading/pair/__tests__/PairView.test.tsx`, other TS test fixtures in Touchpoints, `web/e2e/route-inventory.ts`, `web/playwright.config.ts`, `web/test-e2e.mjs`, `api/tests/comparison_e2e.py`

#### Post-Phase Testing (RFC-004)
- **Run commands:**
  - `pnpm --filter web test`
  - `pnpm --filter web exec tsc --noEmit --incremental false`
  - `pnpm --filter web build`
  - `cd web; $env:SCREENER_REFRESH_WORKER="0"; $env:COMPARISON_E2E="1"; pnpm test:e2e`
- **Done Criteria:** Vitest, `tsc`, full Next/island build, and Playwright E2E (all 11 app pages incl. `pair-trading-screen.spec.ts` & `pair-trading-pair.spec.ts` + `/system` + `contrast.spec.ts` + `perp-label-scope.spec.ts` + `page.route` unreachable test) pass (`exit 0`) and user confirms UI visually.

#### Implementation Checklist (RFC-004)
- [x] Step 0: Read all 11 page wrappers (`pair-trading/` included), `live-poll.ts`, `same-data.ts`, `route-inventory.ts`, and `comparison_e2e.py`; pause for user sign-off
- [x] Write failing Vitest tests -> implement decoupled `FreshnessProvider`, `shareStructure` update, and `FreshnessStrip` states -> verify green
- [x] Instrument `<FreshnessStrip />` + `<ChartStatus />` + mutation `notifyMutation(headers)` across all 11 app pages (preserving `CoinGeckoAttribution` & `FORBIDDEN_WORDS` invariants on `/pair-trading*`) + update TS fixtures -> verify Vitest + `tsc`
- [x] Build `/system` view (`SystemStatusView.tsx` + `AppNav.tsx`) -> verify `pnpm --filter web build`
- [x] Extend `comparison_e2e.py`, `route-inventory.ts`, `playwright.config.ts` -> run Playwright E2E suite

---

### RFC-005 (Phase 5): Architectural Fitness Guards, Secrets Plumbing & Single-Checkout Consolidation

- **Summary:** Enforce drift-proof expansion with backend/frontend fitness guards, add DPAPI/EnvironmentFile Telegram credential plumbing and OS dead-API probe, migrate caches non-destructively into `<DataRoot>`, and consolidate onto ONE checkout with 2 core processes (`mysite-api`, `mysite-web`) + 1 optional collector (`mysite-collector` + `route_feeder`).
- **Dependencies:** RFC-004 ✅ VERIFIED.

#### Stage 0: Pre-Phase Research (STOP & Confirm Before Step 3)
- Read `api/tests/tooling_guards/_common.py`, `api/tests/tooling_guards/test_import_boundary.py`, `api/tests/deploy/test_deploy_config_shape.py`, `api/tests/deploy/test_deploy_collector_shape.py`, `api/tests/deploy/test_deploy_r12_guards_shape.py`, `deploy/_common.ps1`, `deploy/set-lse-key.ps1`, `deploy/register-tasks.ps1`, `deploy/README.md`, and `api/scripts/BOOTSTRAP.md`.
- Inspect current `deploy.psd1` paths (`CollectorQueriesPath` `P:` vs `C:` mismatch) and legacy `%LOCALAPPDATA%\my_site\perp-site\` task actions.
- **STOP:** Present guard design, DPAPI/EnvironmentFile security model, and copy-migration plan to user before editing code.

#### Implementation Stages
1. **Architectural Fitness Guards (`AC12`, `AC13`):**
   - `api/tests/tooling_guards/test_freshness_coverage_guards.py`: verifies every page router has a registered `DatasetSpec` (supporting `observe_only` domains such as `pair_trading`) and `chart_health`/`health: ChartHealth` (respecting `no_verdict` safety on `pair_trading`), verifies no raw `os.replace(` or `.to_parquet(` outside `cache.py` / allowlist (covering `api/data/pair_trading/*.py`), and includes negative-case fixture tests proving failure on omission.
   - `web/lib/__tests__/freshness-coverage-guard.test.ts`: scans `web/app/**/page.tsx` and chart components (including `/pair-trading`, `/pair-trading/pair`, `ScreenChart`, `CoMoveBlock`, `PairCharts`) for `<FreshnessStrip` (inherited from `layout.tsx` on `/pair-trading*` or directly on page) and `<ChartStatus`, with negative-case fixture tests proving failure on omission.
2. **DPAPI / EnvironmentFile Telegram Plumbing, Launcher Env Scrubbing & Dead-API Probe (`AC14`, `AC19`):**
   - Create `deploy/set-telegram-key.ps1` (DPAPI `%LOCALAPPDATA%\my_site\telegram.dat` storing encrypted bot token + chat ID, `-Status`/`-Remove`/`-Prompt`/`-FromClipboard`, restricted ACL) + `Import-TelegramConfig` in `deploy/_common.ps1` (checked in `-DryRun` without decrypting; banned from `deploy.psd1`; called ONLY by `start-api.ps1` and `watch-api.ps1`, NEVER `start-web.ps1`, `start-collector.ps1`, `deploy/pair-trading/start-pair-collector.ps1`, or `deploy/pair-trading/start-pair-archive.ps1`).
   - Ensure both `deploy/start-api.ps1` and `deploy/start-web.ps1` explicitly clear `$env:PAIR_TRADING_COINGECKO_DEMO_KEY` at launcher startup (`P14`) so neither process inherits a user-level `setx` CoinGecko demo key; only `mysite-pair-collector` / `mysite-pair-archive` resolve DPAPI/key material.
   - Create `api/scripts/probe_api_health.py` (probes `GET /api/health` + `supervisor_heartbeat` age; on dead API past hysteresis, sends Telegram `api_unreachable` inside Python via `TelegramNotifier` and exits non-zero — all Telegram URLs/secrets stay inside Python, never `deploy/*.ps1`) + `deploy/watch-api.ps1` (runs `probe_api_health.py` and restarts `mysite-api` if unhealthy).
3. **Single-Checkout 2-Core-Process Consolidation, Pair Trading Launcher Alignment & Data Migration (`AC14`, `AC16`):**
   - Create `deploy/migrate-data-root.ps1` (`P15`): require stopped `mysite-*` scheduled tasks and processes before migration, validate both source and destination paths against symlinks/junctions (`ReparsePoint` check), execute `robocopy /E /COPY:DAT /DCOPY:T /XJ /XF *.lock *.tmp /XD .staging /R:2 /W:1` for `api\data\cache`, `api\data\watchlist.json`, `api\data\equities.json`, `%LOCALAPPDATA%\my_site\{htf,htf-budget,direction}`, and any existing Pair Trading bars/supply-archive cache into `<DataRoot>`, and treat `$LASTEXITCODE -lt 8` (`0..7`) as success (`>= 8` fails) while preserving originals.
   - Update `deploy/config.example.psd1`, `deploy/_common.ps1`, `deploy/start-api.ps1`, `deploy/start-web.ps1`, `deploy/build-web.ps1` (including `Test-WebBuildFresh` alignment), `deploy/start-collector.ps1` (preserving `--frozen --group xreader`, SID/ACL, proxy clearing, and `CollectorQueriesPath` `P:`/`C:` validation, optionally supervising `route_feeder` in the same process), `deploy/register-tasks.ps1` (retiring `%LOCALAPPDATA%\my_site\perp-site\`, unregistering `mysite-htf-refresh`/`mysite-perp-collector`/`mysite-route-feeder`, registering `mysite-api` + `mysite-web` + optional `-IncludeCollector` `mysite-collector` + `-IncludeWatchdog` `mysite-watch-api`, while keeping `mysite-pair-archive` manual and OUT of `deploy/register-tasks.ps1` — `P19`), `deploy/README.md`, `api/scripts/BOOTSTRAP.md`.
   - Align `deploy/pair-trading/start-pair-collector.ps1`, `deploy/pair-trading/register-collector-task.ps1`, `deploy/pair-trading/start-pair-archive.ps1`, `deploy/pair-trading/register-archive-task.ps1`, `deploy/pair-trading/README-collector.md`, and `deploy/pair-trading/README-archive.md` to the single canonical checkout, resolving default `<DataRoot>\cache` (`CacheRoot` / `$env:SCREENER_CACHE_ROOT` convergence under the same Windows user DPAPI profile without granting Telegram access) while preserving `api/tests/pair_trading/test_collector_deploy.py` and `api/tests/pair_trading/test_supply_archive_launcher.py` contracts (including shared `_root_block`, `-RepoRoot`, `-CacheRoot`, `$env:SCREENER_CACHE_ROOT = $effectiveCacheRoot`, zero secret names, strict ASCII + LF-only `b"\r\n" not in raw` on archive/collector launcher checks, and keeping `mysite-pair-archive` manual/out of `deploy/register-tasks.ps1` — `P19`).
   - Create `deploy/systemd/mysite-api.service`, `deploy/systemd/mysite-web.service`, `deploy/systemd/mysite-collector.service` (`SCREENER_DATA_ROOT=/var/lib/my_site`, `EnvironmentFile=` pointing to `0600` file outside repo).
   - Update `api/tests/deploy/test_deploy_config_shape.py`, `test_deploy_collector_shape.py`, `test_deploy_r12_guards_shape.py` + verify `api/tests/pair_trading/test_collector_deploy.py` & `api/tests/pair_trading/test_supply_archive_launcher.py` + add `api/tests/scripts/test_probe_api_health.py` + `systemd` unit syntax/EnvFile guard tests.
4. **RT4 Evidence Pack & Host Cutover Probe:**
   - Generate `vc-risk-evidence-pack` inside `process/general-plans/active/data-freshness-self-healing_04-12-26/`.
   - Run `-DryRun` checks + live single-checkout Windows Task Scheduler / Tailscale supervision probe (`Agent-Probe`), including retiring any legacy worktree collector registrations outside the canonical checkout.

#### Files/Modules Touched (RFC-005)
- Create: `api/tests/tooling_guards/test_freshness_coverage_guards.py`, `web/lib/__tests__/freshness-coverage-guard.test.ts`, `api/scripts/probe_api_health.py`, `api/tests/scripts/test_probe_api_health.py`, `deploy/set-telegram-key.ps1`, `deploy/watch-api.ps1`, `deploy/migrate-data-root.ps1`, `deploy/systemd/mysite-{api,web,collector}.service`
- Modify: `deploy/_common.ps1`, `deploy/start-api.ps1`, `deploy/start-web.ps1`, `deploy/build-web.ps1`, `deploy/start-collector.ps1`, `deploy/register-tasks.ps1`, `deploy/pair-trading/start-pair-collector.ps1`, `deploy/pair-trading/register-collector-task.ps1`, `deploy/pair-trading/start-pair-archive.ps1`, `deploy/pair-trading/register-archive-task.ps1`, `deploy/pair-trading/README-collector.md`, `deploy/pair-trading/README-archive.md`, `deploy/config.example.psd1`, `deploy/README.md`, `api/scripts/BOOTSTRAP.md`, `api/tests/deploy/test_deploy_config_shape.py`, `api/tests/deploy/test_deploy_collector_shape.py`, `api/tests/deploy/test_deploy_r12_guards_shape.py`, `api/tests/pair_trading/test_collector_deploy.py`, `api/tests/pair_trading/test_supply_archive_launcher.py`

#### Post-Phase Testing (RFC-005 — Full RT4 Suite)
- **Run commands:**
  - `uv run --project api python -m pytest api/ -q`
  - `pnpm --filter web test`
  - `pnpm --filter web exec tsc --noEmit --incremental false`
  - `pnpm --filter web build`
  - `cd web; $env:SCREENER_REFRESH_WORKER="0"; $env:COMPARISON_E2E="1"; pnpm test:e2e`
- **Done Criteria:** All RT4 suites pass, negative-case guards proven red-on-omission, RT4 evidence pack committed, live host topology verified via `Agent-Probe`, and user confirms Phase 5.

#### Implementation Checklist (RFC-005)
- [x] Step 0: Sync `origin/main` (`357e5e70`, PR #253) cleanly (`afb0cba0`) & audit guards, deploy tests, `CollectorQueriesPath`, and legacy scheduled tasks without mutating live services
- [x] Stage 1: Implement creator-pause cascade (`DatasetSpec` / `WorkerSpec` / `resolve_system_states()`), plain-English grouped Telegram digest + deduped `[PAUSED]`/`[RESUMED]` notices, collector pause exits (`attention_collector.py`, `route_feeder.py`), supervisor/retry `409` handling, and `/system` UI
- [x] Stage 2: Write failing negative-case guards -> implement `test_freshness_coverage_guards.py` & `freshness-coverage-guard.test.ts` -> verify green
- [x] Stage 3: Implement `set-telegram-key.ps1`, `Import-TelegramConfig`, `Stop-ApiPortListener`, `probe_api_health.py`, `watch-api.ps1`, `migrate-data-root.ps1` -> verify tests green
- [x] Stage 3b: Update `deploy/` scripts, `deploy/pair-trading/*.ps1` (`DataRoot` + LF-only), `deploy/systemd/` units, `BOOTSTRAP.md`, `freshness-integration-HANDOVER_06-12-26.md`, and `test_deploy_*.py` -> verify green
- [x] Stage 4 (pre-cutover): Run RT4 gate + generate & validate 5-artifact `vc-risk-evidence-pack` (`harness/`) + execute Windows `-DryRun` & read-only `Get-ScheduledTask` probe
- [x] Stage 5 (live cutover, DPAPI Telegram & post-cutover EVL): Execute `migrate-data-root.ps1` -> `C:\Users\jamir\AppData\Local\my_site\data`, retire `perp-site`, register consolidated tasks + Pair Trading canonical roots, verify `Agent-Probe` & `12/12` web HTTP `200`, activate DPAPI `telegram.dat` (`PID 2196`), and pass clean post-cutover Gate 1 (`167 passed, 0 failed, 0 errors`)

---

## Verification Evidence & Test Coverage Plan

### High-Risk Classes (per `vc-test-coverage-plan`)

| Area | High-risk class | Minimum tier | Gap rationale if known-gap accepted |
|---|---|---|---|
| `supervisor.sqlite3` schema, WAL & `budget.sqlite3` migration | schema/data migrations or destructive writes | Hybrid | — (exercised via real SQLite WAL in temp `SCREENER_DATA_ROOT`, `BUSY` 2-writer contention, & `budget.sqlite3` migration tests) |
| Public HTTP contracts across all 9 routers + `/api/freshness/*` + `/api/system/status` | public API or external contract changes | Fully-Automated | — (verified via FastAPI `TestClient` + Playwright real browser↔API boundary) |
| `deploy/` launchers, Tailscale bind, `SCREENER_DATA_ROOT` & single-checkout process consolidation | deploy/runtime/container/proxy/gateway behavior | Hybrid | — (Windows Task Scheduler & live Tailscale process supervision verified via `Agent-Probe` on user PC; Linux CI lacks PowerShell/Tailscale) |
| Credential-gated feeds (`LSE_API_KEY`, Telegram DPAPI/`EnvironmentFile=`, X/Reddit secrets) | permission, secret, or trust-boundary logic | Fully-Automated | — (verified via env-unset/invalid-key contract tests, URL/token redaction tests, and mocked `httpx` transports) |

### Per-Area Test Plan (`vc-test-coverage-plan` 4-Tier Assignment)

#### Area 1: `api/data` — Telemetry Store, Calendars, Breakers, Quarantine & Supervisor

| Tier | Scenario | Command / Steps | What it proves | What it does NOT prove |
|---|---|---|---|---|
| Fully-automated | SQLite WAL store, 8 tables, 24h rolling budget lock, `budget.sqlite3` migration edge cases, sibling `htf`/`direction` containment, `data_root()` precedence | `uv run --project api python -m pytest api/tests/data/test_supervisor_store.py -q` exits 0 | Schema integrity, atomic `BEGIN IMMEDIATE` budget reservation, sibling `<SCREENER_DATA_ROOT>` store paths allowed, `isolated_cache` precedence (`AC9`, `AC16`) | Real BGeometrics HTTP 429 behavior over live internet |
| Fully-automated | Market calendars (`XNYS` weekends/holidays), 2-business-day macro lag, `backfillable` vs `forward_only` gaps | `uv run --project api python -m pytest api/tests/data/test_freshness_calendars.py -q` exits 0 | Non-trading days do not false-alarm; missed `forward_only` windows record permanent gaps with zero interpolation or retry loop (`AC6`, `AC17`) | Upstream exchange holiday changes beyond `exchange-calendars==4.13.3` |
| Fully-automated | Circuit breaker hysteresis, persistence across restarts, monotonic cooldown & single half-open probe | `uv run --project api python -m pytest api/tests/data/test_circuit_breaker.py -q` exits 0 | Trips after threshold, survives store reload, ignores wall-clock/DST jumps, closes only after probe success (`AC10`, `AC16`) | Real provider rate-limit recovery timing |
| Fully-automated | Staging validation, partial-zero rejection, compatible version bump vs breaking schema drift quarantine, relative `quarantine_path`, `first_seen_audit` adapter round-trip | `uv run --project api python -m pytest api/tests/data/test_quarantine_staging.py -q` exits 0 | Malformed/zero-trap payloads quarantined without secrets/headers; relative `quarantine_path`; `first_seen_utc` preserved on revision (`AC4`, `AC8`, `AC18`) | Live upstream payload changes not yet seen |
| Fully-automated | Staggered cold boot, pre-expiry proactive refresh, per-provider HTF checkpoint resume, DAG propagation, Windows `PermissionError` retry, SQLite WAL `BUSY` 2-writer contention, retention pruning | `uv run --project api python -m pytest api/tests/data/test_freshness_supervisor.py api/tests/data/test_dag_propagation.py api/tests/data/test_atomic_concurrency.py -q` exits 0 | Priority boot (`Bootstrapping…`), crash-resume without wasting rolling quota, upstream→downstream recompute/reason inheritance, Windows retry & WAL contention safety (`AC7`, `AC9`, `AC11`, `AC12`, `AC16`) | Multi-hour unattended OS sleep/wake cycle on physical Windows PC |
| Fully-automated | Smart Telegram escalation, `follow_redirects=False`, URL/token/error redaction & Brussels morning digest | `uv run --project api python -m pytest api/tests/data/test_telegram_notifier.py -q` exits 0 | Transient errors silent; unhealable faults alert once + clear once; zero token/URL/raw-exception leaks; daily digest accurate; no-op when unconfigured (`AC19`, `AC20`) | Real Telegram Bot API delivery (verified with `httpx.MockTransport`) |
| Hybrid | Live provider contract pins (`-m integration`) | `uv run --project api python -m pytest api/ -m integration -q` — precondition: owner PC with outbound internet access | Live ccxt/FRED/DefiLlama/LiqTide shapes match staging parsers | Automated CI execution |

```text
Failing stub:
test("should reserve 24h rolling budget once, migrate budget.sqlite3 edge cases, and allow sibling htf/direction under SCREENER_DATA_ROOT", () => {
  throw new Error("NOT IMPLEMENTED — TDD stub for: SQLite WAL store, 8 tables, 24h rolling budget lock, budget.sqlite3 migration edge cases, sibling htf/direction containment, data_root() precedence")
})
Failing stub:
test("should suppress false staleness on XNYS holiday and mark permanent gap on missed forward-only window", () => {
  throw new Error("NOT IMPLEMENTED — TDD stub for: Market calendars (XNYS weekends/holidays), 2-business-day macro lag, backfillable vs forward_only gaps")
})
Failing stub:
test("should persist open circuit breaker across restart and require single half-open probe success to close", () => {
  throw new Error("NOT IMPLEMENTED — TDD stub for: Circuit breaker hysteresis, persistence across restarts, monotonic cooldown & single half-open probe")
})
Failing stub:
test("should quarantine breaking schema drift with relative path and preserve first_seen_utc across fred_adapter/htf_store revisions", () => {
  throw new Error("NOT IMPLEMENTED — TDD stub for: Staging validation, partial-zero rejection, compatible version bump vs breaking schema drift quarantine, relative quarantine_path, first_seen_audit adapter round-trip")
})
Failing stub:
test("should stagger Bootstrapping cold boot, resume HTF provider checkpoint before ETF budget, handle WAL BUSY contention and Windows PermissionError retry", () => {
  throw new Error("NOT IMPLEMENTED — TDD stub for: Staggered cold boot, pre-expiry proactive refresh, per-provider HTF checkpoint resume, DAG propagation, Windows PermissionError retry, SQLite WAL BUSY 2-writer contention, retention pruning")
})
Failing stub:
test("should redact bot tokens/URLs/exceptions, escalate unhealable faults after hysteresis/quiet-hours, and emit daily Brussels digest via mocked transport", () => {
  throw new Error("NOT IMPLEMENTED — TDD stub for: Smart Telegram escalation, follow_redirects=False, URL/token/error redaction & Brussels morning digest")
})
```

#### Area 2: `api/routers` & `api/analytics` — Unified Endpoints, Additive `chart_health` & Mutation Headers

| Tier | Scenario | Command / Steps | What it proves | What it does NOT prove |
|---|---|---|---|---|
| Fully-automated | `/api/freshness/summary`, `/api/freshness/retry` (`415`/`422`/`409` incl. `retry_blocked_reason == "observe-only"`/`429`/`202`), `/api/system/status` (no banned words, relative paths), legacy `/api/refresh/*` & `/api/equities/refresh` bridges, `X-Freshness-*` mutation headers, `pair_trading` `cache.cache_root()`, `observe_only` never scheduled + corrupt/missing file tolerance + closed-code sanitization, & `no_verdict` parity | `uv run --project api python -m pytest api/tests/routers/test_freshness_router.py api/tests/routers/test_system_router.py api/tests/routers/test_pair_trading_freshness.py api/tests/pair_trading/ api/tests/deploy/test_refresh_startup.py -q` exits 0 | Non-blocking reads, expired heartbeat alerts, strict input/cooldown/lock/`observe-only` enforcement, `FreshnessSupervisor` skips `observe_only` and handles missing/corrupt telemetry, sanitized closed error/reason codes, exact-equality JSON mutation shapes, `bar_store._connect()` independence & zero `no_verdict` violations (`AC2`, `AC5`, `AC15`) | Browser rendering of payloads |
| Fully-automated | Additive `chart_health` & no-silent-fallback enforcement across all 9 page routers + `cached_reads_only` on FRED/DefiLlama | `uv run --project api python -m pytest api/tests/routers/test_uniform_chart_health.py api/tests/perp/test_series_api.py api/tests/analytics/test_no_narrative_verdict_fields.py -q` exits 0 | Every chart endpoint exposes `chart_health`/`health` (`Source`, `As of`, `Fetched`, `Reason`) and refuses `current` on stale/partial/short-history/missing-factor data (`AC3`, `AC4`, `AC11`) | Visual UI placement on each page |

```text
Failing stub:
test("should enforce 415/422/409/429 on POST /api/freshness/retry and emit X-Freshness-Revision headers on mutations without altering JSON bodies", () => {
  throw new Error("NOT IMPLEMENTED — TDD stub for: /api/freshness/summary, /api/freshness/retry (415/422/409/429/202), /api/system/status (no banned words, relative paths), legacy /api/refresh/* & /api/equities/refresh bridges, X-Freshness-* mutation headers")
})
Failing stub:
test("should emit additive chart_health on all 9 routers without colliding with DiscoverySourceRow.health or blocking on FRED/DefiLlama GETs", () => {
  throw new Error("NOT IMPLEMENTED — TDD stub for: Additive chart_health & no-silent-fallback enforcement across all 9 page routers + cached_reads_only on FRED/DefiLlama")
})
```

#### Area 3: `web/` — Root `FreshnessProvider`, `<FreshnessStrip />`, `<ChartStatus />`, `/system` & E2E

| Tier | Scenario | Command / Steps | What it proves | What it does NOT prove |
|---|---|---|---|---|
| Fully-automated | Decoupled `60s` `tick` / `1.5s` `in_flight` `FreshnessProvider`, `shareStructure` non-masking of `chart_health.fetched_at`, strip states, retry lock UI, `<ChartStatus />` fields, `/system` view & `tsc`/full build | `pnpm --filter web test` and `pnpm --filter web exec tsc --noEmit --incremental false` and `pnpm --filter web build` exit 0 | `tick` stays 60s while `dataVersion` updates on `freshness_revision` / completion; 4 distinct failure states; expandable `Source`/`As of`/`Fetched`/`Reason`; production build succeeds (`AC1`, `AC2`, `AC3`, `AC5`, `AC15`) | Real FastAPI↔Next.js network & browser DOM behavior |
| Hybrid | Cross-page browser E2E across all 11 app pages (`/pair-trading*` included, with `pair-trading-*.spec.ts` on `@playwright/test` without frozen `2026-11-27` clock & `freshness-all-pages.spec.ts` preserving `/pair-trading*` real-date anchors) + `/system` (incl. `page.route` abort unreachable test, `contrast.spec.ts`, `perp-label-scope.spec.ts`, `BtcLegChart` unmounted on `/screener`) | `cd web; $env:SCREENER_REFRESH_WORKER="0"; $env:COMPARISON_E2E="1"; pnpm test:e2e` — precondition: `PLAYWRIGHT_CHROMIUM_PATH` set in headless container; isolated `E2E_CACHE_ROOT` | Real browser renders `<FreshnessStrip />` with Brussels clock & `<ChartStatus />` on all 11 app pages + `/system`, stale/missing fixtures show `warning`/`unavailable`, singular `<CoinGeckoAttribution />`, zero `FORBIDDEN_WORDS` on `/pair-trading*`, mutation auto-refreshes in place (`AC1`–`AC5`, `AC7`, `AC8`, `AC15`) | Live provider updates & Windows Task Scheduler restarts |

```text
Failing stub:
test("should keep tick at 60000ms while fast-polling in_flight at 1500ms, bump dataVersion on revision change, and preserve chart_health.fetched_at in shareStructure", () => {
  throw new Error("NOT IMPLEMENTED — TDD stub for: Decoupled 60s tick / 1.5s in_flight FreshnessProvider, shareStructure non-masking of chart_health.fetched_at, strip states, retry lock UI, ChartStatus fields, /system view & tsc/full build")
})
```

#### Area 4: `api/tests/tooling_guards` & `deploy/` — Fitness Guards, Watchdog & Single-Checkout Consolidation

| Tier | Scenario | Command / Steps | What it proves | What it does NOT prove |
|---|---|---|---|---|
| Fully-automated | Fitness guards reject unregistered dataset/router/chart/page (incl. `observe_only` / `pair_trading`) + `probe_api_health.py` fault tests + DPAPI/EnvironmentFile, `deploy/pair-trading/` & `deploy/systemd/*.service` guards | `uv run --project api python -m pytest api/tests/tooling_guards/test_freshness_coverage_guards.py api/tests/scripts/test_probe_api_health.py api/tests/deploy/test_deploy_config_shape.py api/tests/deploy/test_deploy_collector_shape.py api/tests/deploy/test_deploy_r12_guards_shape.py api/tests/pair_trading/test_collector_deploy.py api/tests/pair_trading/test_supply_archive_launcher.py -q` and `pnpm --filter web test -- lib/__tests__/freshness-coverage-guard.test.ts` exit 0 | Negative-case proof that un-instrumented pages, charts, or datasets fail CI; Tailscale-only bind; external `SCREENER_DATA_ROOT`; secrets isolated from `deploy.psd1`/`web`/`collector`/Pair Trading scripts (`AC12`, `AC13`, `AC14`, `AC19`) | Live Windows PowerShell Task Scheduler registration |
| Agent probe | Single-checkout 2-core-process (+ optional collector) supervision & dead-API probe on Windows host | Run `deploy\start-api.ps1 -DryRun`, `deploy\start-web.ps1 -DryRun`, `deploy\migrate-data-root.ps1 -DryRun`, `Get-ScheduledTask mysite-*`, and `probe_api_health.py` against stopped API on owner PC | Only `mysite-api` & `mysite-web` (+ optional `mysite-collector`/`mysite-watch-api`) run from canonical checkout; legacy tasks & `perp-site` retired; external `SCREENER_DATA_ROOT` active (`AC14`, `AC19`) | Long-term multi-week soak |

```text
Failing stub:
test("should fail guard check on omitted page/chart/dataset/raw os.replace, and alert via probe_api_health when API heartbeat is stale", () => {
  throw new Error("NOT IMPLEMENTED — TDD stub for: Fitness guards reject unregistered dataset/router/chart/page + probe_api_health.py fault tests + DPAPI/EnvironmentFile & deploy/systemd/*.service guards")
})
```

### Gap Resolution Options

| Gap | Resolution options |
|---|---|
| Live Telegram delivery & live provider endpoints blocked in CI container | A) Mocked `httpx.MockTransport` contract tests + token/URL redaction assertions (included in Phase 2, 1h). B) Configure DPAPI Telegram key on owner PC & run `-m integration` + `--dry-run` smoke. C) Accept CI offline boundary as known-gap with mocked HTTP transport (chosen for CI; paired with live PC probe in Phase 5). D) Create `live-telegram-provider-probe_NOTE_04-12-26.md` in `process/general-plans/backlog/`. |
| Physical Windows Task Scheduler & PowerShell `-File` execution on Linux CI | A) Keep `test_deploy_config_shape.py` `os.name == "nt"` behavior tests + text guards (included in Phase 5). B) Add Windows CI runner (out of scope). C) Accept Linux CI PowerShell skip paired with `Agent-Probe` on owner PC (chosen). D) Document in `deploy/README.md`. |
| Multi-week 24/7 unattended soak / DST wall-clock jump | A) Simulated clock/monotonic unit tests in `test_circuit_breaker.py` & `test_telegram_notifier.py` (included in Phases 1–2). B) Deploy on 24/7 server post-cutover. C) Accept simulated DST/jump tests as pre-merge proof + monitor daily Brussels digest post-cutover (chosen). D) Track in `process/context/current-state.md` after Phase 5. |

### Missing Test Areas

| Area | Why untestable in this plan | Resolution chosen |
|---|---|---|
| Live physical phone over Tailscale UI refresh across sleep/wake | Requires physical mobile browser on owner's tailnet | Owner-executed verification step in Phase 4/5 using Tailscale URL |
| Live 24/7 Linux server `systemd` cutover | Requires target 24/7 Linux host provisioned outside this repo | Portable `deploy/systemd/*.service` templates verified by syntax/EnvFile guard; live cutover deferred to server provisioning |

### SPEC Acceptance Criteria Matrix (`AC1`–`AC20`)

| Gate / Scenario | Strategy | Proves SPEC criterion |
|---|---|---|
| Playwright `freshness-all-pages.spec.ts` + Vitest `FreshnessStrip.test.tsx` across all 11 app pages (`/pair-trading*` included) | Fully-Automated | `AC1` — Shared top status bar with live Brussels clock, last refresh, next scheduled/unlock time & alerts on all 11 app pages |
| Pytest `test_freshness_router.py` + Playwright `freshness-all-pages.spec.ts` (warm non-blocking reads, `X-Freshness-*` mutation enqueue, `"Refreshing…"` auto-update, disabled/hidden retry on locked/credential-gated feeds) | Fully-Automated | `AC2` — Non-blocking cache loads, targeted refresh on add, instant in-place UI update, safe retry lock/auth enforcement |
| Playwright `freshness-all-pages.spec.ts` + Vitest `ChartStatus.test.tsx` across all charts incl. Spaghetti & BTC-leg | Fully-Automated | `AC3` — Uniform `current`/`warning`/`unavailable` symbol + expandable `Source`, `As of`, `Fetched`, `Reason` on every chart |
| Pytest `test_uniform_chart_health.py` & `test_quarantine_staging.py` + Playwright stale/missing fixture tests | Fully-Automated | `AC4` — Never silently marks stale/partial/short-history/missing-factor/partial-zero data as `current` |
| Pytest `test_freshness_router.py` (expired heartbeat) + Playwright `freshness-all-pages.spec.ts` (`page.route` abort `"API server unreachable (retrying…)"`, `"Supervisor stopped"`, `"Bootstrapping…"`, `"Upstream provider degraded"`) | Fully-Automated | `AC5` — Expired supervisor heartbeat turns global top bar red/alerted and distinguishes all failure layers |
| Pytest `test_freshness_calendars.py` (XNYS weekends/holidays + 2-business-day macro lag) | Fully-Automated | `AC6` — Calendar-aware & release-lag-aware staleness avoids false alarms during expected non-trading/lag windows |
| Pytest `test_freshness_supervisor.py` (gap detection, bounded backfill, pre-expiry proactive refresh, priority-staggered boot) + Playwright `"Bootstrapping…"` test | Fully-Automated | `AC7` — Detects temporal staleness & internal gaps, proactively refreshes, backfills boundedly, staggers cold boot |
| Pytest `test_quarantine_staging.py` (empty/malformed quarantine with relative path, compatible version bump reconcile, breaking drift quarantine) + Playwright schema-drift alert test | Fully-Automated | `AC8` — Staging validation & quarantine preserve good data; compatible version bumps reconcile; breaking drift alerts |
| Pytest `test_freshness_supervisor.py` (simulated mid-run crash & per-provider HTF checkpoint resume before `reserve_etf_request()`) | Fully-Automated | `AC9` — Step-level checkpoints resume without re-fetching completed steps or wasting rolling rate-limit budgets |
| Pytest `test_circuit_breaker.py` (consecutive-failure trip, persistence across restart, monotonic cooldown, single half-open probe) | Fully-Automated | `AC10` — Persistent circuit breakers with hysteresis protect free-tier providers |
| Pytest `test_dag_propagation.py` (upstream update triggers downstream recompute; upstream breaker/stale propagates exact `reason` + `next_attempt_utc`) | Fully-Automated | `AC11` — Reactive DAG recomputation & exact upstream reason/next-attempt inheritance |
| Pytest `test_supervisor_store.py` & `test_freshness_supervisor.py` (registering a new fixture `DatasetSpec` drives scheduling, staleness, DAG & recovery) | Fully-Automated | `AC12` — Single declarative dataset registration + shared UI components onboard new datasets with zero custom scheduler wiring |
| Pytest `test_freshness_coverage_guards.py` + Vitest `freshness-coverage-guard.test.ts` (negative-case mock omission tests) | Fully-Automated | `AC13` — Automated repository guards reject un-instrumented pages, charts, or datasets |
| Pytest `test_deploy_*.py` + `test_collector_deploy.py` + `test_supply_archive_launcher.py` + `RFC-000`/`RFC-003b` reconciliation + `Agent-Probe` on Windows host | Hybrid | `AC14` — Consolidates 6 processes across legacy checkouts (plus Pair Trading collector/archive) into single-checkout 2-core-process (+ optional collectors) topology with external `SCREENER_DATA_ROOT` |
| Pytest `test_system_router.py` + Playwright `system-status.spec.ts` (`/system` view, zero banned stance words) | Fully-Automated | `AC15` — Unified live `/system` status view displays heartbeat, all datasets, breakers, budgets & recovery actions |
| Pytest `test_atomic_concurrency.py` (Windows `PermissionError` retry + WAL `BUSY` 2-writer contention), `test_quarantine_staging.py` (retention preserving forward-only history) & `test_circuit_breaker.py` (UTC vs monotonic DST/jump) | Fully-Automated | `AC16` — Atomic concurrent-safe swaps, bounded retention preserving history, UTC deadlines + monotonic cooldown clocks |
| Pytest `test_freshness_calendars.py` & `test_freshness_supervisor.py` (`forward_only` pre-close priority & permanent gap marking without interpolation/zero-fill/retry loops) | Fully-Automated | `AC17` — Explicit `backfillable` vs `forward-only` declarations and permanent-gap honesty |
| Pytest `test_quarantine_staging.py` (`first_seen_audit` preservation across `fred_adapter` & `htf_store` post-release revisions) | Fully-Automated | `AC18` — Original `first_seen_utc` remains auditable separately from revised historical values without distorting freshness |
| Pytest `test_telegram_notifier.py` & `test_probe_api_health.py` (hysteresis, dedup, quiet hours, recovery notice, unconfigured no-op, token/URL redaction, mocked `httpx`) | Fully-Automated | `AC19` — Smart Telegram escalation fires only on unhealable/action-required faults + recovery notice, zero live calls in tests |
| Pytest `test_telegram_notifier.py` (scheduled Brussels morning digest payload, DST-safe clock, unconfigured no-op, mocked `httpx`) | Fully-Automated | `AC20` — Daily Brussels morning Telegram health summary digest with 24h auto-healed count, breakers, budgets & health |

---

## Test Infra Improvement Notes

(none identified yet)

---

## Resume and Execution Handoff

1. **Selected plan file path:** `process/general-plans/completed/data-freshness-self-healing_04-12-26/data-freshness-self-healing_PLAN_04-12-26.md` (archived from `process/general-plans/active/data-freshness-self-healing_04-12-26/`)
2. **Last completed phase or step:** **ALL PHASES (`RFC-000`–`RFC-005`) + EVL + Live Cutover + DPAPI `telegram.dat` + `UPDATE PROCESS` ARCHIVED** on branch `claude/freshness-unified` (`dd4be554` + UPDATE PROCESS archival commit; `origin/main` `357e5e70` synced at `afb0cba0`; `RFC-000` `faaed590`, `RFC-001` `5dfc9bde`, `RFC-002` `d30ab70d`, `RFC-003` `cd80ac66`, `RFC-003b` `91a2537a`/`5e9b7eeb`, `RFC-004` `741624f6`, `RFC-005` `a3da3d87`/`dd4be554`). Verified gates: post-cutover Gate 1 (`167 passed, 0 failed, 0 errors`), `test_dag_propagation` + `test_atomic_concurrency` (`5 passed`), `vitest` (`96 files / 909 passed`), `tsc --noEmit --incremental false` (exit 0), `deploy\build-web.ps1` (`1096` island modules, `16` static routes + `/pairs/[a]/[b]`, exit 0), Playwright `test:e2e` (`123 passed, 1 failed` broad + `1/1` isolated rerun + `1/1` `daily-data-gap`), PowerShell AST (`PS_PARSE_ERRORS=0`), `validate-risk-artifacts.mjs` (`warnings: [], failures: []`), live `migrate-data-root.ps1` + Task Scheduler consolidation + `Agent-Probe` + `12/12` web routes HTTP `200`, and DPAPI `telegram.dat` active (`PID 2196`, `Telegram config: from key file`, `probe_api_health` exit `0`).
3. **Validate-contract status:** `Gate: PASS` (PVL Pass 3 + PVL Pass 5; 5-artifact `vc-risk-evidence-pack` validated in `harness/`; `vc-generate-closeout` packet written in `data-freshness-self-healing_CLOSEOUT_06-12-26.md`).
4. **Supporting context files loaded & updated:**
   - `process/general-plans/completed/data-freshness-self-healing_04-12-26/data-freshness-self-healing_SPEC_04-12-26.md`
   - `process/general-plans/completed/data-freshness-self-healing_04-12-26/data-freshness-self-healing_REPORT_06-12-26.md`
   - `process/general-plans/completed/data-freshness-self-healing_04-12-26/data-freshness-self-healing_CLOSEOUT_06-12-26.md`
   - `process/features/pair-trading/freshness-integration-HANDOVER_06-12-26.md`
   - `process/context/{all-context,current-state,architecture,operating-instructions}.md`, `process/context/tests/all-tests.md`, `process/MASTER-PLAN.md`
5. **Next step:** Push `claude/freshness-unified`, open/verify PR to `main` (green CI on exact head SHA), and observe post-cutover soak (multi-week sleep/wake + first 08:00 `Europe/Brussels` Telegram digest + owner physical-phone Tailscale check). Keep `C:\Users\jamir\Documents\my_site-pair-trading` untouched.

### Execute-Agent Instructions (`E1`–`E5`)

- **E1 (Start at `RFC-000`):** Execute `RFC-000` worktree & branch reconciliation across all 5 checkouts (`my_site`, `comparison-live-20261128`, `my_site-perp-stance-s1`, `my_site-perp-stance-s1-verify`, `mysite-feeder`) FIRST, preserving `test_cli_guard.py:89` `os.path.normcase(...)` and `CLAUDE.md`/`AGENTS.md` `ENTRY-SET` parity, and obtain a clean baseline test run (`pytest`, `vitest`, `tsc`, `build:islands`) before touching `RFC-001`. *(Completed `faaed590`; `RFC-001` `5dfc9bde`, `RFC-002` `d30ab70d`, `RFC-003` `cd80ac66`.)*
- **E2 (Non-Breaking Contract Discipline):** Preserve exact-equality JSON mutation responses by emitting `X-Freshness-Revision` and `X-Freshness-In-Flight` **HTTP response headers** (with `CORSMiddleware` `expose_headers=["X-Freshness-Revision", "X-Freshness-In-Flight"]` in `api/main.py::_cors_options`); add `chart_health: ChartHealth | None = None` additively without colliding with `DiscoverySourceRow.health`; keep `LivePoller` `tick` decoupled at `60_000 ms` from the `1_500 ms` `in_flight` fast-poll; keep `BtcLegChart` unmounted on `/screener` and `/system` free of banned stance/verdict words.
- **E3 (Secrets, Containment & Path Safety):** Store Telegram credentials strictly in DPAPI `%LOCALAPPDATA%\my_site\telegram.dat` (Windows, inherited only by `mysite-api` and `watch-api`, never `start-web.ps1`, `start-collector.ps1`, `deploy/pair-trading/start-pair-collector.ps1`, `deploy/pair-trading/start-pair-archive.ps1`, or `deploy.psd1`) or `0600` outside-repo `EnvironmentFile=` (Linux); clear `$env:PAIR_TRADING_COINGECKO_DEMO_KEY` at launcher startup in `deploy/start-api.ps1` and `deploy/start-web.ps1`; keep all Telegram URLs/calls inside Python (`httpx(follow_redirects=False)` with URL/token/error redaction), never `deploy/*.ps1`; remove the `parents[2]` heuristic in `htf_store`/`direction_store`; enforce `cache.CACHE_ROOT != DEFAULT_CACHE_ROOT` precedence ahead of `SCREENER_DATA_ROOT`; store strictly relative `quarantine_path` values.
- **E4 (RT4 Verification & Evidence Pack):** Execute all RT4 commands verbatim (`uv run --project api python -m pytest api/ -q`, `pnpm --filter web test`, `pnpm --filter web exec tsc --noEmit --incremental false`, `cd web; pnpm build:islands`, `pnpm --filter web build`, `cd web; $env:SCREENER_REFRESH_WORKER="0"; $env:COMPARISON_E2E="1"; pnpm test:e2e`), generate the `vc-risk-evidence-pack` inside `process/general-plans/active/data-freshness-self-healing_04-12-26/`, and complete the Windows `-DryRun` + live single-checkout `Agent-Probe` before claiming completion.
- **E5 (Pair Trading `RFC-003b` Non-Destructive Merge & Convergence Invariants):** Snapshot uncommitted Pair Trading edits (`bar_store.py`, `test_bar_store_*.py`, docs; exclude `web/e2e/.pair-trading-manifest.json`, and add `web/e2e/.pair-trading-manifest.json` to `.gitignore`) using an isolated temp `GIT_INDEX_FILE` so `C:\Users\jamir\Documents\my_site-pair-trading`'s `HEAD`, index, and working tree are NEVER modified; wire `PAIR_TRADING_IDENTITY_PATH`, `PAIR_TRADING_SOURCES_PATH`, `PAIR_TRADING_COLLECTOR="0"`, and `seed_e2e_pair_trading.main()` in `RFC-003b` while keeping `pair-trading-*.spec.ts` on `@playwright/test` without frozen `2026-11-27` clock (and keeping `/pair-trading*` date anchors intact in `freshness-all-pages.spec.ts`); migrate all 7 `api/data/pair_trading/*.py` `cache.CACHE_ROOT` sites to `cache.cache_root()` while keeping `bar_store._connect()` independent (`with _connect() as conn:`); register `"pair_trading"` as `RecoveryMode="observe_only"` (`retry_blocked_reason="observe-only"`, `409` on manual retry) with sanitized closed reason/status codes (no `str(exc)`, OS paths, `VALUE_WORDS`, or `profit`/`loss`); preserve `test_no_verdict_contract.py`, `FORBIDDEN_WORDS`, singular `<CoinGeckoAttribution />` (`toHaveCount(1)`), `test_collector_deploy.py`, and `test_supply_archive_launcher.py` (ASCII + LF-only, `mysite-pair-archive` manual/out of `register-tasks.ps1`); and harden `deploy/migrate-data-root.ps1` (stopped `mysite-*` check, `ReparsePoint` rejection, `robocopy /E /COPY:DAT /DCOPY:T /XJ /XF *.lock *.tmp /XD .staging /R:2 /W:1`, `$LASTEXITCODE -lt 8`).

---

## Validate Contract

Status: PASS
Date: 06-12-26 (baseline accepted 04-12-26; Pair Trading Option 1 delta locked 06-12-26)
Net Gate: PASS (PVL Pass 3 `7/7 PASS` baseline + PVL Pass 5 `4/4 PASS` on Pair Trading Option 1 delta after `P14`–`P19`; `0 FAILs / 0 CONCERNs`; `generated-by: outer-pvl`)
Gate: PASS — PVL Pass 5 — Pair Trading Option 1 integrated, 0 FAILs, 0 CONCERNs (`P1`–`P19` applied; ready for `ENTER EXECUTE MODE` at `RFC-003b` → `RFC-004` → `RFC-005` + independent `vc-tester` RT4 EVL).

### Validation Verdict Summary (PVL Pass 3 `7/7 PASS` + PVL Pass 5 `4/4 PASS`)

| Layer | Dimension / Section | Verdict | Notes |
|---|---|---|---|
| L1 | Infra fit | PASS (Pass 3 + Pass 5) | Single-checkout 2-core-process (+ optional collector & Pair Trading observe-only collector + manual archive) topology, Tailscale bind, external `SCREENER_DATA_ROOT`, `cache.cache_root()` convergence (`P13`), stopped `mysite-*` + `ReparsePoint` + `robocopy /E /COPY:DAT /DCOPY:T /XJ /XF *.lock *.tmp /XD .staging /R:2 /W:1` (`$LASTEXITCODE -lt 8`, `P15`), E2E wiring in `RFC-003b` (`P16`), explicit `start-pair-collector.ps1`/`start-pair-archive.ps1` LF-only & `mysite-pair-archive` manual (`P19`) |
| L1 | Test coverage | PASS (Pass 3 + Pass 5) | RT4 4-tier coverage maps `AC1`–`AC20`, `observe_only` (`retry_blocked_reason="observe-only"`), never-scheduled & missing/corrupt telemetry unit tests (`P18`), un-frozen `@playwright/test` clock on `pair-trading-*.spec.ts` / real-date anchor preservation in `freshness-all-pages.spec.ts` (`P17`), exact Pair Trading Jest/Vitest paths (`ScreenView.test.tsx`, `co-movement-view.test.tsx`, `pair/__tests__/PairView.test.tsx`, `P18`), `test_collector_deploy.py` & `test_supply_archive_launcher.py` (`P19`) |
| L1 | Breaking changes | PASS (Pass 3 + Pass 4) | Additive `chart_health: ChartHealth \| None = None` avoids `DiscoverySourceRow.health` collision & preserves `no_verdict.py`; `supervisor_adapters.py` sanitizes `heartbeat.json`/`_status/*.json` `error`/`reason` to closed codes (`P14`); `bar_store._connect()` stays independent (`P13`); `X-Freshness-*` headers + `expose_headers` (`P10`); `LivePoller` `tick` stays `60_000 ms` |
| L1 | Security surface | PASS (Pass 3 + Pass 5) | DPAPI `%LOCALAPPDATA%\my_site\telegram.dat` (isolated from `deploy/pair-trading/*.ps1`) / Linux `0600` `EnvironmentFile=`, `deploy/start-api.ps1` & `deploy/start-web.ps1` clear `$env:PAIR_TRADING_COINGECKO_DEMO_KEY` (`P14`), `httpx(follow_redirects=False)` with token/URL/error redaction, closed error codes (`P14`), `quarantine_path` strictly relative, symlink/`ReparsePoint`/`0x400` rejection (`P15`) |
| L2 | `RFC-000` / `RFC-001` / `RFC-002` | PASS (Pass 3) | Worktree/branch reconciliation first (`faaed590`); SQLite WAL `supervisor.sqlite3` (8 tables, `5dfc9bde`), `budget.sqlite3` non-resetting migration, `htf_store`/`direction_store` sibling containment, `cached_reads_only()`, `pairs_response` lock + atomic swap, HTF per-provider checkpoints, `collect_perp` worker thread (`d30ab70d`) |
| L2 | `RFC-003` / `RFC-003b` / `RFC-004` | PASS (Pass 3 + Pass 5) | `RFC-003` coded (`cd80ac66`); `RFC-003b` integrates Pair Trading merge, `.gitignore`, `comparison_fixture.py`/`comparison_e2e.py`/`fixture-config.ts` seeding (`P16`), `@playwright/test` clock safety (`P17`), `cache.cache_root()`, sanitized `observe_only` (`retry_blocked_reason="observe-only"`, `P14`, `P18`); `RFC-004` instruments all 11 app pages (`/pair-trading*` included) + `/system` + verified Pair Trading component test files (`P18`) |
| L2 | `RFC-005` | PASS (Pass 3 + Pass 5) | Backend/frontend fitness guards (incl. `observe_only` & `pair_trading`) with negative-case failure proofs, `probe_api_health.py` + `watch-api.ps1`, `set-telegram-key.ps1` + `Import-TelegramConfig`, launcher `$env:PAIR_TRADING_COINGECKO_DEMO_KEY` scrub (`P14`), hardened `migrate-data-root.ps1` (`P15`), explicit `start-pair-collector.ps1` & `start-pair-archive.ps1` LF-only / manual archive alignment (`P19`), `systemd` units |

### Parallel Strategy

Choice: sequential (phase-gated: `RFC-000` → `RFC-001` → `RFC-002` → `RFC-003` → `RFC-003b` → `RFC-004` → `RFC-005`, with bounded parallel subagent exploration allowed only within a phase where files are disjoint)
Signals: 5/7 (`S1` Multi-package scope `api/` + `web/` + `deploy/`, `S2` Schema/API surface touched, `S4` 7-phase program, `S6` High-risk classes: schema/migration, public API, secrets, deploy/runtime, `S7` 65+ files in blast radius)
Agent count: 1 primary `vc-execute-agent` per sequential phase + 1 independent `vc-tester` for EVL confirmation (capped per `operating-instructions.md` RT4 test budget)

### Plan Updates Applied (`P1`–`P19`)

- [x] **P1–P9 (PVL Pass 1 → Pass 2):** Resolved `RFC-000` multi-checkout reconciliation pre-step, `htf_store`/`direction_store` sibling `<SCREENER_DATA_ROOT>` containment, `data_root()` `CACHE_ROOT != DEFAULT_CACHE_ROOT` precedence, `refresh_htf.py` per-provider checkpoints before `reserve_etf_request()`, `fred_adapter`/`defillama_adapter` `cached_reads_only()`, `pairs_response` lock + atomic swap, `collect_perp` worker-thread execution, `X-Freshness-*` headers preserving JSON mutation equality, `LivePoller` `60_000 ms` `tick` decoupling, `shareStructure` non-masking of `chart_health.fetched_at`, DPAPI/Linux `EnvironmentFile=` Telegram credential isolation, and strict contract test update inventory.
- [x] **P10 (PVL Pass 2 → Pass 3):** Added `CORSMiddleware` `expose_headers=["X-Freshness-Revision", "X-Freshness-In-Flight"]` in `api/main.py::_cors_options` (`RFC-003`) and listed `web/lib/api/{watchlist,equities,layout,direction,attention}.ts` in `Touchpoints`.
- [x] **P11 (PVL Pass 2 → Pass 3):** Updated `RFC-004` to clean `delete d18Env.COMPARISON_E2E` inside `web/test-e2e.mjs::runDailyGap()` so `COMPARISON_E2E=1` Playwright runs do not collide with the `d18` pass.
- [x] **P12 (PVL Pass 2 → Pass 3):** Updated `RFC-001` & `Touchpoints` to update the two canary assertions (`api/tests/data/test_cache_atomic_writes.py:168` and `api/tests/scripts/test_refresh_cache.py:28`) from `tmp_path` to `tmp_path / "cache"`.
- [x] **P13 (Option 1 Pair Trading Convergence — 06-12-26):** Added `Phase 3b` (`RFC-003b`) to merge `claude/pair-trading-golive` non-destructively (via isolated `GIT_INDEX_FILE`), migrate all 7 `api/data/pair_trading/*.py` `cache.CACHE_ROOT` sites to `cache.cache_root()` (preserving `bar_store._connect()`), register `"pair_trading"` as `observe_only` (`409` on manual retry), preserve `test_no_verdict_contract.py` / `FORBIDDEN_WORDS` / singular `<CoinGeckoAttribution />` / `test_collector_deploy.py` / `test_supply_archive_launcher.py`, extend `<FreshnessStrip domain="pair_trading" />` + `<ChartStatus />` in `RFC-004`, and align `deploy/pair-trading/*.ps1` + `robocopy` migration in `RFC-005`.
- [x] **P14 (PVL Pass 4 Security):** Added `$env:PAIR_TRADING_COINGECKO_DEMO_KEY` clearing in `deploy/start-api.ps1` and `deploy/start-web.ps1`, and closed-code sanitization (`no raw str(exc)`, no OS paths, no `VALUE_WORDS`/`profit`/`loss`) in `api/data/supervisor_adapters.py` for Pair Trading `heartbeat.json` / `_status/*.json` `error` & `reason`.
- [x] **P15 (PVL Pass 4 Security + Infra):** Hardened `deploy/migrate-data-root.ps1` (`stopped mysite-*` preflight, `ReparsePoint` check, `robocopy /E /COPY:DAT /DCOPY:T /XJ /XF *.lock *.tmp /XD .staging /R:2 /W:1`, `$LASTEXITCODE -lt 8` success).
- [x] **P16 (PVL Pass 4 Infra + Test):** Moved Playwright/E2E env + `seed_e2e_pair_trading.main()` fixture wiring (`comparison_fixture.py`, `comparison_e2e.py`, `web/e2e/fixture-config.ts`, `web/playwright.config.ts`) into `RFC-003b` and added `web/e2e/.pair-trading-manifest.json` to `.gitignore` + Touchpoints.
- [x] **P17 (PVL Pass 4 Test):** Kept `pair-trading-screen.spec.ts` & `pair-trading-pair.spec.ts` on `@playwright/test` without `offline-fixture.ts`'s frozen `2026-11-27` clock, and ensured `freshness-all-pages.spec.ts` keeps `/pair-trading*` un-frozen or avoids breaking date anchors.
- [x] **P18 (PVL Pass 4 Test):** Pinned `retry_blocked_reason == "observe-only"` (`RecoveryMode == "observe_only"`), added explicit unit tests for never-scheduling `observe_only` & tolerating missing/corrupt Pair Trading telemetry files, and added `ScreenView.test.tsx`, `co-movement-view.test.tsx`, and `pair/__tests__/PairView.test.tsx` to `RFC-004` + Global Touchpoints.
- [x] **P19 (PVL Pass 4 Infra):** Listed explicit paths `deploy/pair-trading/start-pair-collector.ps1`, `deploy/pair-trading/start-pair-archive.ps1` (ASCII + LF-only `b"\r\n" not in raw`, `mysite-pair-archive` manual/out of `deploy/register-tasks.ps1`), `api/tests/pair_trading/test_collector_deploy.py`, and `api/tests/pair_trading/test_supply_archive_launcher.py` in `RFC-005` & Global Touchpoints.

### Pre-Execution Sequence (Strict Sequential Order)

1. **`RFC-000` (Phase 0 — Pre-Execution Worktree & Branch Reconciliation):** Audit and preserve/merge all 5 checkouts (`my_site`, `comparison-live-20261128`, `my_site-perp-stance-s1`, `my_site-perp-stance-s1-verify`, `mysite-feeder`) onto canonical `claude/freshness-unified`, preserve `api/tests/tooling_guards/test_cli_guard.py:89` `os.path.normcase(...)` and `CLAUDE.md`/`AGENTS.md` `ENTRY-SET` parity, and confirm baseline green tests before touching `RFC-001`. *(✅ DONE `faaed590`)*
2. **`RFC-001` (Phase 1 — Telemetry Store, Registry, Checkpoints, Breakers, Calendars & Containment):** Implement `supervisor.sqlite3` (WAL, 8 tables), `dataset_registry.py`, `circuit_breaker.py`, `freshness_calendars.py`, `staging_quarantine.py`, `data_root()` precedence, `htf_store`/`direction_store` sibling containment, and `conftest.py` isolation. *(✅ CODE DONE `5dfc9bde`)*
3. **`RFC-002` (Phase 2 — `FreshnessSupervisor`, Adapter Migration, Gap Healing, DAG & Telegram):** Implement `freshness_supervisor.py`, `supervisor_adapters.py`, `telegram_notifier.py`, `cached_reads_only()`, `pairs_response` lock + atomic swap, HTF per-provider checkpoints, `collect_perp` worker-thread bridge, `cache._replace_atomic` migration, and `api/main.py` lifespan. *(✅ CODE DONE `d30ab70d`)*
4. **`RFC-003` (Phase 3 — Unified Freshness & System Endpoints + Additive `chart_health` + Mutation Headers):** Implement `/api/freshness/summary`, `/api/freshness/retry`, `/api/system/status`, legacy bridges, additive `chart_health` across all 9 routers + TS types, `X-Freshness-*` mutation headers + `CORSMiddleware` `expose_headers`, and strict backend contract test updates. *(✅ CODE DONE `cd80ac66`)*
5. **`RFC-003b` (Phase 3b — Pair Trading Merge, E2E Fixture Wiring, Path Compatibility & Observe-Only Convergence):** Non-destructively snapshot/merge `claude/pair-trading-golive` into `claude/freshness-unified` (resolving the 4 shared files + `.gitignore`), wire `comparison_fixture.py`/`comparison_e2e.py`/`fixture-config.ts`/`playwright.config.ts` (`@playwright/test` clock-safe), migrate all 7 `api/data/pair_trading/*.py` helpers to `cache.cache_root()` (preserving `bar_store._connect()`), scrub `$env:PAIR_TRADING_COINGECKO_DEMO_KEY` in `start-api.ps1`/`start-web.ps1`, register `"pair_trading"` as `observe_only` (`retry_blocked_reason == "observe-only"`, `409` on retry, sanitized closed error/reason codes, corrupt/missing file tolerance), and keep `test_no_verdict_contract.py` + deploy guards green.
6. **`RFC-004` (Phase 4 — Root `FreshnessProvider`, `<FreshnessStrip />`, `<ChartStatus />`, `/system` & E2E):** Implement decoupled `FreshnessProvider`, `<FreshnessStrip />` and `<ChartStatus />` across all 11 app pages (`/pair-trading*` included with singular `<CoinGeckoAttribution />`, zero `FORBIDDEN_WORDS`, and un-frozen `/pair-trading*` clock anchors) + `/system`, `shareStructure` update, `web/test-e2e.mjs` `runDailyGap` cleanup, `comparison_e2e.py` multi-domain seeding, and Playwright E2E verification. *(✅ CODE DONE)*
7. **`RFC-005` (Phase 5 — Fitness Guards, Watchdog, DPAPI/EnvironmentFile Secrets & Single-Checkout Consolidation):** Implement backend/frontend coverage guards (supporting `observe_only`), `probe_api_health.py` + `watch-api.ps1`, `set-telegram-key.ps1` + `Import-TelegramConfig`, `start-api.ps1`/`start-web.ps1` CoinGecko key scrub, `migrate-data-root.ps1` (`stopped mysite-*`, `ReparsePoint`, `robocopy /E /COPY:DAT /DCOPY:T /XJ /XF *.lock *.tmp /XD .staging /R:2 /W:1`, `$LASTEXITCODE -lt 8`), `deploy/*.ps1`, explicit `deploy/pair-trading/start-pair-collector.ps1` + manual `deploy/pair-trading/start-pair-archive.ps1` (ASCII + LF-only), `deploy/systemd/*.service`, full RT4 gate, `vc-risk-evidence-pack`, and Windows `-DryRun` + live single-checkout `Agent-Probe`.

### Mandatory Execute-Agent Instructions

- **E1 (Start at `RFC-000`):** Reconcile all 5 checkouts onto `claude/freshness-unified` first, preserving `test_cli_guard.py:89` `os.path.normcase(...)` and `CLAUDE.md`/`AGENTS.md` `ENTRY-SET` parity; confirm baseline `pytest`, `vitest`, `tsc`, and `build:islands` green before any `RFC-001` edit.
- **E2 (Non-Breaking Contract & CORS Discipline):** Keep JSON mutation bodies unchanged and emit `X-Freshness-Revision` and `X-Freshness-In-Flight` as HTTP response headers; configure `CORSMiddleware` `expose_headers=["X-Freshness-Revision", "X-Freshness-In-Flight"]` in `api/main.py::_cors_options` so `:3000` → `:8000` `fetch()` can read them (updating/verifying `test_main_cors.py` and `test_freshness_router.py`); add `chart_health: ChartHealth | None = None` additively without colliding with `DiscoverySourceRow.health` or `no_verdict.py`; keep `LivePoller` `tick` decoupled at `60_000 ms` from the `1_500 ms` `in_flight` fast-poll; keep `BtcLegChart` unmounted on `/screener` and `/system` free of banned stance/verdict tokens.
- **E3 (Secrets, Containment & Path Safety):** Store Telegram credentials only in DPAPI `%LOCALAPPDATA%\my_site\telegram.dat` (Windows, loaded only by `start-api.ps1` and `watch-api.ps1`, never `start-web.ps1`, `start-collector.ps1`, `deploy/pair-trading/*.ps1`, or `deploy.psd1`) or `0600` outside-repo `EnvironmentFile=` (Linux); keep all Telegram HTTP calls/URLs inside Python (`httpx.Client(follow_redirects=False)` with URL/token/error redaction); enforce `cache.CACHE_ROOT != DEFAULT_CACHE_ROOT` precedence ahead of `SCREENER_DATA_ROOT` and `cache.cache_root()` across `pair_trading`; store strictly relative `quarantine_path` values.
- **E4 (Strict-Contract Test Discipline & RT4 Evidence Pack):** Audit and update every strict contract/fixture test listed in `Touchpoints` explicitly (never delete assertions or loosen guards); run all RT4 gates verbatim after the final edit, write the `vc-risk-evidence-pack` inside `process/general-plans/active/data-freshness-self-healing_04-12-26/`, and complete the Windows `-DryRun` + live single-checkout `Agent-Probe` before claiming completion.
- **E5 (Pair Trading Non-Destructive Preservation & Observe-Only Convergence):** Use an isolated temporary `GIT_INDEX_FILE` to snapshot `my_site-pair-trading` uncommitted work without modifying that worktree; keep `bar_store._connect()` independent and UTC-pinned; treat `pair_trading` strictly as `observe_only` (`409` on manual retry); preserve `test_no_verdict_contract.py`, singular `<CoinGeckoAttribution />`, `test_collector_deploy.py`, and `test_supply_archive_launcher.py`.

### RT4 Execution & EVL Verification Gates (Per `operating-instructions.md` & `all-tests.md`)

**Per-Phase Gates (run at each phase completion):**
- **RFC-000:** `uv run --project api python -m pytest api/ -q`, `pnpm --filter web test`, `pnpm --filter web exec tsc --noEmit --incremental false`, `cd web; pnpm build:islands`
- **RFC-001:** `uv run --project api python -m pytest api/tests/data/test_supervisor_store.py api/tests/data/test_freshness_calendars.py api/tests/data/test_circuit_breaker.py api/tests/data/test_quarantine_staging.py -q`
- **RFC-002:** `uv run --project api python -m pytest api/tests/data/test_freshness_supervisor.py api/tests/data/test_dag_propagation.py api/tests/data/test_telegram_notifier.py api/tests/data/test_atomic_concurrency.py -q` then `uv run --project api python -m pytest api/ -q`
- **RFC-003:** `uv run --project api python -m pytest api/tests/routers/ api/tests/perp/test_series_api.py api/tests/analytics/test_no_narrative_verdict_fields.py api/tests/deploy/test_refresh_startup.py -q`, `uv run --project api python -m pytest api/ -q`, `pnpm --filter web exec tsc --noEmit --incremental false`
- **RFC-003b:** `uv run --project api python -m pytest api/tests/pair_trading/ api/tests/routers/ api/tests/data/ -q`, `pnpm --filter web test`, `pnpm --filter web exec tsc --noEmit --incremental false`, `cd web; pnpm build:islands`
- **RFC-004:** `pnpm --filter web test`, `pnpm --filter web exec tsc --noEmit --incremental false`, `pnpm --filter web build`, `cd web; $env:SCREENER_REFRESH_WORKER="0"; $env:COMPARISON_E2E="1"; pnpm test:e2e`
- **RFC-005:** `uv run --project api python -m pytest api/tests/tooling_guards/test_freshness_coverage_guards.py api/tests/scripts/test_probe_api_health.py api/tests/deploy/test_deploy_config_shape.py api/tests/deploy/test_deploy_collector_shape.py api/tests/deploy/test_deploy_r12_guards_shape.py api/tests/pair_trading/test_collector_deploy.py api/tests/pair_trading/test_supply_archive_launcher.py -q`, `pnpm --filter web test -- lib/__tests__/freshness-coverage-guard.test.ts`

**Final RT4 Regression Suite (after all phases complete, from repo root with `UV_FROZEN=1`):**
1. Backend full suite (Fully-Automated): `uv run --project api python -m pytest api/ -q` exits 0
2. Frontend unit & coverage guard suite (Fully-Automated): `pnpm --filter web test` exits 0
3. TypeScript strict check (Fully-Automated): `pnpm --filter web exec tsc --noEmit --incremental false` exits 0
4. Chart islands build (Fully-Automated): `cd web; pnpm build:islands` exits 0
5. Full web production build (Fully-Automated): `pnpm --filter web build` exits 0
6. Cross-page Playwright E2E (Hybrid — precondition: `PLAYWRIGHT_CHROMIUM_PATH` set in headless container if needed, isolated `E2E_CACHE_ROOT`): `cd web; $env:SCREENER_REFRESH_WORKER="0"; $env:COMPARISON_E2E="1"; pnpm test:e2e` exits 0
7. High-risk evidence pack (`vc-risk-evidence-pack`): Required = **yes**; commit all 5 required pack artifacts in `process/general-plans/active/data-freshness-self-healing_04-12-26/` before phase closeout/PR merge.
8. Independent EVL & Live `Agent-Probe`:
   - Spawned independent `vc-tester` confirms every RT4 gate command/SHA/output and negative-case guard proofs.
   - Live Windows host `Agent-Probe` runs `deploy\start-api.ps1 -DryRun`, `deploy\start-web.ps1 -DryRun`, `deploy\migrate-data-root.ps1 -DryRun`, `Get-ScheduledTask mysite-*`, and `probe_api_health.py` against a stopped API, confirming single-checkout 2-core-process (+ optional collector) supervision and external `SCREENER_DATA_ROOT`.

### Hard Stops & Trust Boundaries

- **Zero live network / live Telegram calls in automated tests:** All CI/unit/E2E runs must use isolated fixtures and `httpx.MockTransport`; live provider checks (`-m integration`) are manual opt-in on the owner PC only.
- **Never touch live host state during tests:** Never read or mutate live `%LOCALAPPDATA%\my_site\htf*`, `%LOCALAPPDATA%\my_site\direction*`, or production `SCREENER_DATA_ROOT` during automated tests (`isolated_cache` + temp `SCREENER_DATA_ROOT` must always isolate).
- **Never reset or loosen `budget.sqlite3`:** `migrate_legacy_etf_budget()` must preserve the 24h rolling `bg-etf` lock timestamp identically across migration and retries.
- **Never log or persist Telegram secrets/URLs:** No raw bot tokens, chat IDs, Telegram API URLs, or unredacted exception strings in `supervisor.sqlite3`, logs, `quarantine_log`, `deploy/*.ps1`, `deploy.psd1`, or `/api/system/status`.
- **Strict Touchpoints & scope containment:** Do not modify files outside declared `Touchpoints` (and never push directly to `main`, never remove worktrees outside `RFC-000` user-approved steps, never bind API/web to `0.0.0.0` or Tailscale Funnel).

### Known Gaps on Record

- **Offline CI vs live Telegram / upstream providers:** Covered by `httpx.MockTransport` + redaction tests in CI; paired with manual `-m integration` and `--dry-run` / `Agent-Probe` on owner PC.
- **Windows Task Scheduler & PowerShell execution on Linux CI:** Covered by `test_deploy_*.py` shape/unit guards in CI; paired with Windows `Agent-Probe` in `RFC-005`.
- **Multi-week unattended soak & live mobile tailnet browser check:** Covered by simulated monotonic/DST unit tests; paired with post-cutover Brussels digest monitoring and owner Tailscale check.

### Accepted by

outer-pvl (PVL Pass 3, 2026-12-04: `7/7 PASS`, `0 FAILs`, `0 CONCERNs`, `P1`–`P12`) + outer-pvl (PVL Pass 5, 2026-12-06: `4/4 PASS` on Pair Trading Option 1 delta after `P14`–`P19`, `0 FAILs`, `0 CONCERNs`; `Gate: PASS` locked in `## Validate Contract`, awaiting user `"ENTER EXECUTE MODE"` / `"proceed with RFC-003b"` to resume EXECUTE on `claude/freshness-unified`).

---

**Next Instruction (RIPER-5 / Cursor Plan):** **ALL PHASES (`RFC-000`–`RFC-005`), EVL, Live Cutover, DPAPI `telegram.dat`, and `UPDATE PROCESS` archival COMPLETE** on `claude/freshness-unified`. Archived under `process/general-plans/completed/data-freshness-self-healing_04-12-26/`. Next: push `claude/freshness-unified`, open/verify PR to `main`.
