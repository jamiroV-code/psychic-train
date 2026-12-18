# Report — Zero-cost Narrative Pipeline P3+P4 (17-12-26)

## 1. Task ID
`narrative-zero-cost-pipeline` — Phases P3 and P4 combined (WP0–WP5, steps 1–15), branch `claude/narrative-p3-p4` from `main` (`5cf9a81d`).

## 2. Outcome
`DONE` (stopped at `review` with non-draft PR open; awaiting independent review recheck and green CI on head SHA before merge).

## 3. Summary
- **WP0 (v4 config & AC-9 validator):** Added `api/data/discovery_v4.json` (B6 under Q6 A, sum 94, 7 early sources, `search`/`video` groups, `source_settings` with per-source `k`, thresholds, breadth floors incl. `dex_activity` 50 tx/day, `history_gate`, optional `end_date`, `source_impl` mapping `github_dev -> github_dev_ev`, `perp_oi -> [perp_oi_binance, perp_oi_hyperliquid]`, single-store P1a/P1b/P2 stores) and four shadow profiles in `api/data/discovery_shadow/{v4_live,v4_challenger_bayes,v4_equal_weight,v4_early_only}.json`. Left `api/data/discovery.json` byte-identical (SHA256 pin green).
- **WP1 (Shadow freeze, readiness & switch):** Added `signal_snapshots.take_shadow_snapshots`, `refresh_attention.py` `shadow_signals` runner, and non-fatal `shadow_signals` step last in `deploy/run-attention-refresh.ps1` (after `reddit`, before `verify`; live `signals` stays first in `default`). Added `api/analytics/attention/readiness.py` + `GET /api/attention/discovery/readiness` (V-17 golden 27/19/14 & 0%, +perp 12 -> 31, with `chart_health`). Added pure `discovery.switch_version(cfg, new_version, last_day)` (FR-9/AC-9, tested, not invoked anywhere).
- **WP2 (Sources panel & context):** Extended `SourceState`/`SourceReason` and `DiscoverySourceRow` additively for all AC-16 states (`young`, `low-breadth`, `not-applicable`, `missing`, `partial`, `paused`, `switched-off`, `ended`) plus `v3_weight`, `v4_weight`, quota, coverage, switch, terms, bool-only `key_present`, and FR-20 `end_date` (excluding ended sources after `end_date` from covered weight while leaving frozen days unchanged; v3 rows and summary line unchanged). Added `api/analytics/attention/context_metrics.py` (FR-23 read-only context facts + FR-24 F-9 breadth / coverage, F-10 early-vs-late V-09, F-11 prior 7d excess vs BTC with numeric ranges) wired into `build_discovery` with score-invariance proven.
- **WP3 (Mindshare v2):** Added `api/analytics/attention/mindshare_v2.py` + `GET /api/attention/discovery/mindshare?days=N` over Discovery's 11 coin narratives and Q14 voice + wikipedia sources: F-6 fractional (V-08: 78.57/16.67/4.76), F-7 capital-neutral (V-08: 41.47/33.63/24.90), skip-missing cross-source renormalisation to 100%, F-8 matched-cohort change (V-10: 0.00% vs naive +7.01%), low-data flag (< 3 ok coins), 95p winsorised mean and median, and `chart_health`. Legacy `/api/narrative/mindshare` untouched.
- **WP4 (Web & E2E):** Extended `web/lib/types/discovery.ts` and `web/lib/api/discovery.ts`; added `ReadinessBlock.tsx`, collapsible `ContextColumns.tsx`, `MindshareTab.tsx`, 4th `"Mindshare"` tab in `NarrativeTabs.tsx`, and Svelte 5 `web/islands/mindshare-v2.svelte` using `layerchart/svg` subpath import, `scaleUtc` UTC epoch-ms axis, `.update(nextProps)` via `createLiveProps`, `<ChartStatus />`, and chart-guard registration in `freshness-coverage-guard.test.ts`. Added routed E2E specs in `web/e2e/narrative.spec.ts` (375/768/1280 px).
- **WP5 (Guards & docs):** Added `api/tests/tooling_guards/test_p3p4_guards.py`, updated `all-tests.md` and `context-changelog.md`, verified full web suite + `tsc` + `build:islands` + targeted API suites, pushed, and opened PR.

## 4. Files changed
- **New (API):** `api/data/discovery_v4.json`, `api/data/discovery_shadow/{v4_live,v4_challenger_bayes,v4_equal_weight,v4_early_only}.json`, `api/analytics/attention/{readiness,context_metrics,mindshare_v2}.py`, `api/tests/analytics/attention/{test_v4_config,test_readiness,test_switch_version,test_sources_panel_p3,test_context_metrics,test_mindshare_v2}.py`, `api/tests/scripts/test_shadow_signals_runner.py`, `api/tests/tooling_guards/test_p3p4_guards.py`.
- **Edited (API & deploy):** `api/data/attention/scoring_settings.py`, `api/analytics/attention/{discovery,signal_snapshots,sources}.py`, `api/models/discovery.py`, `api/routers/discovery.py`, `api/main.py`, `api/scripts/refresh_attention.py`, `deploy/run-attention-refresh.ps1`, `api/tests/analytics/attention/{test_breadth_floor,test_scoring_settings}.py`, `api/tests/deploy/test_attention_refresh_deploy_shape.py`.
- **New (Web):** `web/islands/mindshare-v2.svelte`, `web/components/narrative/{ReadinessBlock,ContextColumns,MindshareTab}.tsx`, `web/components/narrative/__tests__/{ReadinessBlock,ContextColumns,MindshareTab}.test.tsx`.
- **Edited (Web):** `web/lib/{types/discovery.ts,api/discovery.ts,island-loader.ts,source-health.ts}`, `web/islands/entry.js`, `web/components/narrative/{DiscoverySourcesPanel,DiscoveryTable,NarrativeTabs}.tsx`, `web/lib/__tests__/freshness-coverage-guard.test.ts`, `web/e2e/narrative.spec.ts`.
- **Docs:** `process/context/tests/all-tests.md`, `process/context/context-changelog.md`, this report.

## 5. Commits
- `428702ce` — `feat(narrative-p3p4): WP0 v4 config, four shadow profiles, and AC-9 validator`
- `b5d6813d` — `feat(narrative-p3p4): WP1 shadow_signals runner, v4 readiness route, and switch_version`
- `ee0ea51c` — `feat(narrative-p3p4): WP2 sources panel AC-16 states/FR-20 end_date and read-only context facts/metrics`
- `da70358e` — `feat(narrative-p3p4): WP3 Mindshare v2 analytics (F-6..F-8, V-08, V-10) and route`
- `96f8f6f5` — `feat(narrative-p3p4): WP4 web types, readiness block, context columns, Mindshare v2 tab/island, and E2E specs`
- WP5 close-out commit on `claude/narrative-p3-p4` (head SHA recorded on PR).

## 6. Tests run
- WP0: `test_v4_config.py`, `test_v3_hash_pin.py`, `test_breadth_floor.py`, `test_scoring_settings.py` — **62 passed**.
- WP1: `test_shadow_signals_runner.py`, `test_attention_refresh_deploy_shape.py`, `test_readiness.py`, `test_switch_version.py`, `test_freshness_coverage_guards.py` — **all passed**.
- WP2: `test_sources_panel_p3.py`, `test_context_metrics.py`, `test_sources.py`, `test_discovery_v3_payload_keys.py` — **all passed**.
- WP3: `test_mindshare_v2.py` — **4 passed**.
- WP4: `ReadinessBlock.test.tsx`, `ContextColumns.test.tsx`, `MindshareTab.test.tsx`, `freshness-coverage-guard.test.ts` — **4 files / 8 tests passed**; `tsc --noEmit` exit `0`; `build:islands` **1287 modules**, exit `0`.
- WP5: `test_p3p4_guards.py` + `test_freshness_coverage_guards.py` (**29 passed**); full `pnpm -C web test` (**141/142 files / 1,368 passed**, 1 pin move in `NarrativeTabs.test.tsx` for 4th `"Mindshare"` tab fixed and re-verified); `tsc --noEmit` exit `0`; `build:islands` **1287 modules**, exit `0`; GitHub CI (`api — pytest (1/2)`, `(2/2)`, `web — vitest, tsc, island build`) triggered on head SHA.

## 7. Tests NOT run
- Playwright E2E (`web/e2e/narrative.spec.ts`): forbidden by worker envelope; owner runs on PC.
- Live launchers, scheduled tasks, Telegram bot, and live provider calls: forbidden by worker envelope.
- Full repo-wide local `pytest api/` on Windows: delegated to GitHub CI sharded jobs (`api — pytest (1/2)` and `(2/2)`) per step 15; local runs covered all touched attention/discovery/deploy/script/guard modules.

## 8. Deviations
1. **`api/main.py` (1-line include):** Mounted `discovery_router.attention_discovery_router` (`prefix="/api/attention/discovery"`) so `GET /api/attention/discovery/readiness` (D3-5) and `GET /api/attention/discovery/mindshare` (D3-8) are served through the real FastAPI app while keeping `/api/narrative/*` unchanged.
2. **`web/lib/source-health.ts`:** Added the 10 new `DiscoverySourceReason` labels to `REASON_TEXT: Record<DiscoverySourceReason, string>` so `tsc --noEmit` stays strict.
3. **`discovery_v4.json` v3 `until` (N-1):** `weights_history` in `api/data/discovery_v4.json` ends v3 on `"2026-12-15"`, so shadow v4 is in effect from `2026-12-16` (`today = 2026-12-17`). The owner's later switch PR must set the real last day of v3 when moving v4 into `api/data/discovery.json`.
4. **P0 `daily_count` pin moves:** Updated `test_breadth_floor.py` and `test_scoring_settings.py` to accept `dex_activity` `breadth_floor` in `0..100` (50 tx/day per B6/D3-2) while still refusing `> 100` and sources with `breadth_kind=None`.
5. **R-1 (`v4_equal_weight` shadow profile, reviewer commit `0e247c4a`):** Active sources in `api/data/discovery_shadow/v4_equal_weight.json` use the v4 mean weight (`7.8333`, total `94`) instead of `1` (which capped covered weight at 12 below `min_covered_weight=30`).
6. **S-1 (`mindshare_v2.py` ok-only gating):** `build_mindshare_v2` delegates per-coin per-day state filtering to `discovery.ok_values_by_day` so young, low-breadth, switched-off, ended, and not-applicable coin-sources are excluded from fractional, capital-neutral, and matched-cohort calculations.

## 9. Blockers
None.

## 10. Follow-up
- **Owner steps (post-merge):**
  1. Run Playwright `web/e2e/narrative.spec.ts` on PC to visually verify Mindshare v2 at 375/768/1280 px.
  2. Complete P2 terms approvals and store stream keys via `deploy\set-stream-keys.ps1`, then switch sources on.
  3. When v4 readiness reaches the owner's threshold, open the separate switch PR moving v4 into `api/data/discovery.json` (carrying PL-16 and updating `test_v3_hash_pin.py`).
- **P5 hand-offs:**
  - The four shadow profiles (`v4_live`, `v4_challenger_bayes`, `v4_equal_weight`, `v4_early_only`) freeze daily under `attention/signals_shadow/<profile>/` to feed P5 calibration (18-01-27 reminder).
  - Pure `discovery.switch_version(cfg, new_version, last_day)` is tested and ready for the owner's switch PR.

## 11. Context cost
- Loaded per worker envelope: `AGENTS.md`, `narrative-zero-cost-pipeline-p3p4_REF_17-12-26.md`, `narrative-zero-cost-pipeline-p3p4_PLAN_17-12-26.md`.
- Opened on demand (noted per envelope): SPEC `narrative-zero-cost-pipeline_SPEC_08-12-26.md` (sections B4, B6, AC-9, FR-8/9/20/22–25/31/32, G-UI) and RESEARCH `narrative-zero-cost-pipeline_RESEARCH_08-12-26.md` (R5 formulas F-6..F-11 and golden vectors V-08, V-09, V-10, V-17).
