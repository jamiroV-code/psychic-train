# Execution Report: RFC-005 (Phase 5) — Data Freshness Self-Healing, Creator-Pause Cascade & Single-Checkout Consolidation

- **Date:** 2026-12-06
- **Branch:** `claude/freshness-unified` (`origin/main` `#253` / `357e5e70` synced cleanly at `afb0cba0`)
- **Plan:** [data-freshness-self-healing_PLAN_04-12-26.md](data-freshness-self-healing_PLAN_04-12-26.md)
- **SPEC:** [data-freshness-self-healing_SPEC_04-12-26.md](data-freshness-self-healing_SPEC_04-12-26.md)
- **Status:** `DONE_WITH_CONCERNS` (Code, CI fitness guards, creator-pause cascade, grouped Telegram digest, deploy scripts, RT4 verification, `-DryRun` probes & 5-artifact `vc-risk-evidence-pack` complete; live Scheduled Task cutover & live data migration intentionally held pending independent `vc-tester` EVL and owner execution)

---

## 1. Summary of Changes

### Stage 0: `origin/main` (`357e5e70`) Sync & Deploy Audit
- Merged `origin/main` (`357e5e70`, Pair Trading go-live PR #253 + upstream fixes) cleanly into `claude/freshness-unified` (`afb0cba0`), preserving freshness convergence (`cache.cache_root()`, `observe_only`, `bar_store._connect()`) and `CLAUDE.md`/`AGENTS.md` `ENTRY-SET` parity.

### Stage 1: Creator-Pause ("Turned Off"), Dependency Cascade & Plain-English Grouped Digest
- **`api/data/dataset_registry.py`:**
  - Added plain-English metadata (`display_name`, `report_group`, `serves_sections`, `enabled`, `disabled_reason`) to `DatasetSpec` and all `DEFAULT_SPECS`.
  - Renamed `narrative_proxies` to `"Narrative Category Trends (Google Trends / CoinGecko / Exchange)"` and kept `attention_discovery` (`spot_volume_refresh`) `"Coin Spot Volume & Discovery"` enabled.
  - Added `WorkerSpec`, `SystemState`, and `DEFAULT_WORKERS`:
    - `mysite_collector` (`attention_collector`, X & Reddit Social Collector) defaults to `enabled=False`, `disabled_reason="due for fixing - choice by creator"`.
    - `mysite_route_feeder` (`route_feeder`, Free-Proxy Route Feeder) sets `depends_on_systems=("mysite_collector",)`, resolving automatically to `turned_off_cascade`.
    - Added `mysite_pair_collector` and `mysite_pair_archive`.
  - Implemented `resolve_system_states()` (topological sort with `CycleError` detection, merging defaults + `<SCREENER_DATA_ROOT>/state/system_toggles.json` + `SCREENER_DISABLED_SYSTEMS`).
- **`api/data/freshness_supervisor.py`, `api/data/attention_collector.py`, `api/scripts/route_feeder.py`:**
  - Supervisor never schedules, executes, trips breakers, or pages alerts for turned-off datasets.
  - Collectors inspect `resolve_system_states()` on startup; when paused (`turned_off_manual` or `turned_off_cascade`), they log `status=paused` + exact reason and exit `0` cleanly without starting scrape/proxy loops (preserving unit-test dependency overrides).
- **`api/data/telegram_notifier.py`:**
  - Hardened `redact_secrets()` (also masks Windows/Unix absolute paths).
  - Updated `build_digest_message()` with grouped plain-English `RUNNING:` lines (`[sections]`), expanded `TURNED OFF BY CREATOR:` lines with reasons/cascades, `DEGRADED / UNAVAILABLE:` items, `Auto-healed 24h`, `Breakers`, `Quotas`, and `< 4096`-char limit.
  - Added deduped `record_toggle_notice()` (`[PAUSED]` / `[RESUMED]`).
- **`api/models/freshness.py`, `api/routers/{freshness,system}.py`, `web/lib/{types/freshness.ts,refresh-strip.ts}`, `web/components/system/SystemStatusView.tsx`:**
  - Exposed `turned_off_manual` / `turned_off_cascade` dataset & worker states (`workers` field), returned HTTP `409` with exact disabled reason on `POST /api/freshness/retry`, and rendered companion collectors/feeders on `/system` with zero banned stance words.

### Stage 2: Architectural "Nothing Gets Worse" CI Fitness Guards (`AC12`, `AC13`)
- **`api/tests/tooling_guards/test_freshness_coverage_guards.py`:** Enforces router->dataset coverage (incl. `observe_only` `pair_trading`), `ChartHealth` emissions, plain-English `DatasetSpec`/`WorkerSpec` metadata & acyclic dependency DAGs, `api.telegram.org` host isolation in `telegram_notifier.py`, `os.replace` / `.to_parquet` write boundaries, `cache.CACHE_ROOT` & `parents[...]` path-hack bans, `sqlite3.connect` / `duckdb.connect` allowlists, and `bar_store.py` independence from `cache._connect()`, backed by negative-case failure tests.
- **`web/lib/__tests__/freshness-coverage-guard.test.ts`:** Enforces `<FreshnessStrip` coverage across all `web/app/**/page.tsx` routes and `<ChartStatus` coverage across chart components, backed by negative-case temp-dir fixture proofs.

### Stage 3: Secrets Plumbing, Watchdog, Migration & Single-Checkout Consolidation
- **`api/scripts/probe_api_health.py` & `deploy/watch-api.ps1`:** Dead-API probe (`/api/health` + `supervisor_heartbeat` hysteresis with Telegram escalation inside Python); `watch-api.ps1` calls `Stop-ApiPortListener` after `Stop-ScheduledTask` to clear orphan port-8000 `uvicorn` processes before restarting `mysite-api`.
- **`deploy/set-telegram-key.ps1` & `deploy/_common.ps1`:** Windows DPAPI `%LOCALAPPDATA%\my_site\telegram.dat` loader (`Get-TelegramConfigSource`, `Import-TelegramConfig`) wired exclusively into `deploy/start-api.ps1` and `deploy/watch-api.ps1` (never `start-web.ps1`, `start-collector.ps1`, or `deploy/pair-trading/*.ps1`).
- **`deploy/start-api.ps1`, `deploy/start-web.ps1`, `deploy/start-collector.ps1`, `deploy/config.example.psd1`:** Added optional external `DataRoot` (`SCREENER_DATA_ROOT`) and `$env:PAIR_TRADING_COINGECKO_DEMO_KEY` scrub in `start-api.ps1`, `start-web.ps1`, and `watch-api.ps1`.
- **`deploy/migrate-data-root.ps1`:** Refuses non-`-DryRun` execution if any `mysite-*` task is `Running` or `ApiPort`/`WebPort` has active listeners or any path crosses a `ReparsePoint`; runs non-destructive `robocopy /E /COPY:DAT /DCOPY:T /XJ /XF *.lock *.tmp /XD .staging _collector /R:2 /W:1` (fails on `$LASTEXITCODE -ge 8`).
- **`deploy/register-tasks.ps1` & `deploy/pair-trading/*` & `deploy/systemd/*`:** Registers `mysite-api`, `mysite-web`, optional `-IncludeCollector` (`mysite-collector`), optional `-IncludeWatchdog` (`mysite-api-watchdog`), retires `mysite-htf-refresh` / `mysite-perp-collector` / `mysite-route-feeder`, leaves `mysite-pair-archive` manual/untouched, aligns `deploy/pair-trading/*.ps1` (`<DataRoot>\cache`, ASCII + LF-only), adds `deploy/systemd/mysite-{api,web,collector}.service` (LF-only), updates `deploy/README.md`, `api/scripts/BOOTSTRAP.md`, `process/features/pair-trading/freshness-integration-HANDOVER_06-12-26.md`, and `api/tests/deploy/test_deploy_*_shape.py`.

---

## 2. Verification Results (Directly Observed)

| Check | Outcome | Notes |
|---|---|---|
| Targeted RFC-005 backend + guards + deploy shapes + Pair Trading connection/verdict (`pytest`, 15 files) | **164 passed, 3 teardown errors** | All 164 assertions passed; the 3 teardown errors are `_real_data_snapshot` / `_real_files_untouched` tripping from live host `mysite-pair-collector` touching `api/data/cache/pair_trading/*` |
| Full backend suite (`$env:UV_FROZEN="1"; uv run --project api python -m pytest api/ -q`) | **6998 passed, 30 skipped, 13 deselected, 15 failed, 47 errors (3659.98s)** | Zero RFC-005 failures. 47 teardown errors + 5 snapshot failures from concurrent live host collectors; 1 Windows `bash` PATH missing (`test_attention_workflow_guard.py`); 9 pre-existing failures outside RFC-005 scope (`test_sources_finish_status`, `test_seed_perp` x2, `test_seed_e2e_equities` x4, `test_perp_label_scope`, `test_perp_local_guards`) |
| Frontend Vitest (`pnpm --filter web test`) | **96 files passed / 909 tests passed** | Includes `freshness-coverage-guard.test.ts` (4/4) & `SystemStatusView.test.tsx` (2/2) |
| TypeScript check (`pnpm --filter web exec tsc --noEmit --incremental false`) | **Exit 0** | Clean |
| Svelte islands + Next.js production builds (`pnpm build:islands`, `pnpm --filter web build`) | **Exit 0** | `1096` island modules; `16/16` static pages + `/pairs/[a]/[b]` |
| Playwright E2E (`SCREENER_REFRESH_WORKER=0 COMPARISON_E2E=1 pnpm test:e2e`) | **124 passed, 0 failed (exit 0)** | `123 passed` (main spec suite incl. `system-status.spec.ts`) + `1 passed` (`daily-data-gap.spec.ts`) |
| PowerShell AST parse across `deploy/**/*.ps1` (19 files) | **`PS_PARSE_ERRORS=0`** | Clean |
| Read-only `-DryRun` probes (`start-api.ps1`, `watch-api.ps1`, `migrate-data-root.ps1`) & `Get-ScheduledTask mysite-*` | **Exit 0** | Exact host task & preflight inspection captured |
| `vc-risk-evidence-pack` validator (`validate-risk-artifacts.mjs harness`) | **`warnings: [], failures: []`** | All 5 required JSON artifacts present and valid |

---

## 3. Owner Live Cutover Runbook (To Execute ONLY After `vc-tester` EVL & Owner Sign-Off)

Live host scheduled tasks and caches were **NOT** touched during this execution run. Observed live tasks currently include `mysite-api` & `mysite-web` running out of `%LOCALAPPDATA%\my_site\perp-site\`, `mysite-collector`, `mysite-route-feeder`, `mysite-pair-collector` & `mysite-pair-archive` running out of `C:\Users\jamir\.omp\wt\comparison-live-20261128` against `C:\Users\jamir\Documents\my_site\api\data\cache`, plus `Ready` legacy tasks `mysite-htf-refresh` and `mysite-perp-collector`.

1. **Stop all running `mysite-*` scheduled tasks and verify no orphan port-8000 / port-3000 listeners remain:**
   ```powershell
   Get-ScheduledTask -TaskName 'mysite-*' | Where-Object { $_.State -eq 'Running' } | ForEach-Object { Stop-ScheduledTask -TaskName $_.TaskName }
   Start-Sleep -Seconds 2
   . .\deploy\_common.ps1
   $cfg = Import-MySiteConfig -LogName 'cutover'
   Stop-ApiPortListener -Config $cfg
   foreach ($pid8000 in (Get-WebPortListenerIds -Port 8000)) { Write-Host "Remaining 8000 PID: $pid8000" }
   foreach ($pid3000 in (Get-WebPortListenerIds -Port 3000)) { Stop-Process -Id $pid3000 }
   ```
2. **Dry-run then run non-destructive data migration into chosen `<DataRoot>` (for example `C:\Users\jamir\AppData\Local\my_site\data`):**
   ```powershell
   powershell -NoProfile -ExecutionPolicy Bypass -File deploy\migrate-data-root.ps1 -TargetDataRoot 'C:\Users\jamir\AppData\Local\my_site\data' -DryRun
   powershell -NoProfile -ExecutionPolicy Bypass -File deploy\migrate-data-root.ps1 -TargetDataRoot 'C:\Users\jamir\AppData\Local\my_site\data'
   ```
3. **Configure `DataRoot` in `deploy\deploy.psd1` and store DPAPI Telegram credentials:**
   - Set `DataRoot = 'C:\Users\jamir\AppData\Local\my_site\data'` inside `deploy\deploy.psd1` (untracked).
   - Run once as `jamir`:
     ```powershell
     powershell -NoProfile -ExecutionPolicy Bypass -File deploy\set-telegram-key.ps1
     ```
4. **Rebuild frontend production bundle & verify `-DryRun` on canonical repo `C:\Users\jamir\documents\my_site`:**
   ```powershell
   powershell -NoProfile -ExecutionPolicy Bypass -File deploy\build-web.ps1
   powershell -NoProfile -ExecutionPolicy Bypass -File deploy\start-api.ps1 -DryRun
   powershell -NoProfile -ExecutionPolicy Bypass -File deploy\watch-api.ps1 -DryRun
   ```
5. **Re-register consolidated scheduled tasks & re-point Pair Trading tasks to canonical repo + `<DataRoot>\cache`:**
   ```powershell
   powershell -NoProfile -ExecutionPolicy Bypass -File deploy\register-tasks.ps1 -IncludeWatchdog
   ```
   - Update `mysite-pair-collector` and `mysite-pair-archive` (kept daily 12:00 / outside `register-tasks.ps1`) to point `-RepoRoot C:\Users\jamir\Documents\my_site` and `-CacheRoot C:\Users\jamir\AppData\Local\my_site\data\cache` (leaving `deploy\pair-trading\README-*.md` runbooks matched).
6. **Start services and run read-only cutover smoke checks:**
   - Verify `http://<tailscale-ip>:8000/api/health`, `/api/system/status` (`turned_off_manual` / `turned_off_cascade` visible, zero secrets), and `/system` page in browser.
