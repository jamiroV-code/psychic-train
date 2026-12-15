# Phase Report: narrative-zero-cost-pipeline-p1a

## 1. Task ID
`narrative-zero-cost-pipeline-p1a` (P1a: keyless market sources — perp open interest & DEX activity, collect and register only; no scoring change)

## 2. Outcome
`partial` (WP6 complete)

## 3. Summary
- Cloned `claude/narrative-p1a-market` into fresh workspace `C:\Users\jamir\Documents\my_site-narrative-p1a` with `core.autocrlf=input` and merged `origin/main` (`b16dc3d3`, P0 merged) cleanly at `f21b8004`.
- Re-verified Touchpoints anchors (`commit_points`, `LedgerPacer`, `ALIASES`, `KINDS`).
- Owner answers `OQ-P1a-1`..`OQ-P1a-3` ("all recommended") confirmed on branch (`8ad773f1`); steps 36–38 (`dex-contracts` batch card) are in scope.
- P-05 and P-06 not run yet (shipped defaults: `DEX_ENDPOINT_MODE = "token-pairs"`, `BINANCE_OI_DAY_OFFSET = 0`, premium weight `10`).

## 4. Files changed
- **WP0 (steps 1–5):**
  - `process/features/narrative-mindshare/active/narrative-zero-cost-pipeline_08-12-26/narrative-zero-cost-pipeline-p1a_{VALIDATE-CONTRACT,REPORT,PLAN}_15-12-26.md`
  - `process/features/narrative-mindshare/active/narrative-zero-cost-pipeline_08-12-26/{p05_dexscreener_probe.py,p06_futures_probe.py}` (new)
  - `api/tests/data/attention/test_p1a_probe_scripts.py` (new)
- **WP1 (steps 6–14):**
  - `api/data/attention/source_catalog.py`, `api/data/attention/registry.py`, `api/data/pair_trading/sources.json`, `api/data/attention/web_evidence.py`, `api/data/pair_trading/budget_shares.json`, `api/data/attention/source_halt.py` (new), `api/data/attention/http_retry.py`
  - `api/tests/data/attention/test_store_specs.py` (pin move: `P1A_NEW_STORES`), `api/tests/pair_trading/test_budget.py` (pin move: `P1A_SHARES`), `api/tests/data/attention/test_http_retry.py`, `api/tests/data/attention/test_p1a_registration.py` (new), `api/tests/pair_trading/test_p1a_source_rows.py` (new), `api/tests/data/attention/test_p1a_extra_keys.py` (new), `api/tests/pair_trading/test_p1a_budget_rows.py` (new), `api/tests/data/attention/test_source_halt.py` (new)
- **WP2 (steps 15–21):**
  - `api/data/attention/perp_symbols.py` (new, pure), `api/data/attention/perp_fetch.py` (new), `api/data/attention/perp_oi.py` (new)
  - `api/tests/tooling_guards/test_pc_collector_guards.py` (`PURE_MODULES` += `perp_symbols.py`), `api/tests/data/attention/test_perp_symbols.py` (new), `api/tests/data/attention/test_perp_fetch.py` (new), `api/tests/data/attention/test_perp_oi_binance.py` (new)
- **WP3 (steps 22–26):**
  - `api/data/attention/perp_fetch.py` (`HlAssetCtx`, `parse_hl_meta_and_ctxs`, `fetch_hl_ctx`), `api/data/attention/perp_oi.py` (`collect_hyperliquid`, `run`, `PERP_OI_TIME_BUDGET_S`)
  - `api/tests/data/attention/test_hl_ctx.py` (new), `api/tests/data/attention/test_perp_oi_run.py` (new), `api/tests/data/attention/test_perp_fetch.py` (Step 26 P-06 default/sample pin)
- **WP4 (steps 27–33):**
  - `api/data/attention/dex_pools.py` (new, pure), `api/data/attention/dex_fetch.py` (new), `api/data/attention/dex_activity.py` (new)
  - `api/tests/tooling_guards/test_pc_collector_guards.py` (`PURE_MODULES` += `dex_pools.py`), `api/tests/data/attention/test_dex_pools.py` (new), `api/tests/data/attention/test_dex_fetch.py` (new), `api/tests/data/attention/test_dex_activity_run.py` (new)
- **WP5 (steps 34–38):**
  - `api/data/attention/dex_contracts.py` (new), `api/scripts/refresh_attention.py` (`_run_enrichment` calls `collect_platforms`, appends `dexp=<n>`), `api/data/attention/llm_onboarding_store.py` (`KINDS`, `subject`, `create`), `api/data/attention/llm_onboarding_telegram.py` (`render_dex_contracts`), `api/data/attention/llm_onboarding_run.py` (`apply_decision` for `dex-contracts`), `api/data/attention/dex_activity.py` (`_maybe_propose_contracts`)
  - `api/tests/data/attention/test_dex_contracts.py` (new), `api/tests/data/attention/test_dex_contracts_card.py` (new)
- **WP6 (steps 39–46):**
  - `api/data/dataset_registry.py` (`attention_perp_oi`, `attention_dex_activity`), `api/scripts/social_gate.py` (`--system`, `source_enabled`), `api/scripts/refresh_attention.py` (`_run_perp_oi`, `_run_dex_activity`, `RUNNERS`, `ONBOARDING_STEPS`, `NO_COINGECKO_STEPS`), `deploy/run-attention-refresh.ps1` (per-source gate branch + steps), `api/analytics/attention/sources.py` (2 additive `helper` rows)
  - `api/tests/data/test_p1a_dataset_specs.py` (new), `api/tests/scripts/test_attention_source_gate.py` (new), `api/tests/scripts/test_refresh_attention_p1a.py` (new), `api/tests/analytics/attention/test_sources_p1a.py` (new), `api/tests/scripts/test_refresh_attention.py` (pin move), `api/tests/deploy/test_attention_refresh_deploy_shape.py` (pin move + 4 new tests), `api/tests/analytics/attention/test_sources.py` (pin move)

## 5. Commits
- Branch: `claude/narrative-p1a-market`
- `f21b8004` — Merge `origin/main` (`b16dc3d3`) into `claude/narrative-p1a-market` (`8ad773f1`)
- `977ce217` — WP0 (steps 1–5): validate contract, report, owner P-05/P-06 probes and tests
- `e3ecff55` — WP1 (steps 6–14): registration, budget rows, source halt and POST retry (Draft PR #300 opened)
- `f9eaa748` — WP2 (steps 15–21): Binance perp OI and context collector
- `52cda4d8` — WP3 (steps 22–26): Hyperliquid collector, `perp_oi.run` and P-06 note
- `fc88588a` — WP4 (steps 27–33): DexScreener pools, fetcher and `dex_activity` collector
- `1eb3daba` — WP5 (steps 34–38): `dex-contracts` bootstrap and batch onboarding card

## 6. Tests run
| Command | Result | UTC Timestamp | Commit SHA |
|---|---|---|---|
| `uv run --project api --frozen python -m pytest api/tests/data/attention/test_p1a_probe_scripts.py $PARITY -q` (Step 3 gate) | `16 passed in 7.34s` | 2026-12-15T01:24:23Z | working tree |
| `uv run --project api --frozen python -m pytest api/tests/tooling_guards/test_freshness_coverage_guards.py api/tests/tooling_guards/test_no_github_data_jobs.py api/tests/deploy/test_deploy_config_shape.py api/tests/deploy/test_deploy_r12_guards_shape.py api/tests/deploy/test_llm_deploy_shape.py -q` (Step 5 SPEC #2) | `76 passed in 26.63s` | 2026-12-15T01:25:05Z | working tree |
| `pnpm --filter web test -- lib/__tests__/freshness-coverage-guard.test.ts` + `build:islands` + `tsc --noEmit` (Step 5 SPEC #3–#5) | `4 passed`, `build:islands` + `tsc` green | 2026-12-15T01:25:20Z | working tree |
| `PYT` WP1 combined gate (registration, source rows, extra keys, budget rows, source halt, http_retry, store specs, ledger pacer, wikimedia, coingecko, onboarding) | `277 passed` (after 3 test-assertion fixes: `28 passed in 62.65s` incl. `$PARITY`) | 2026-12-15T01:34:44Z | working tree |
| `PYT` WP2 combined gate (`test_perp_symbols`, `test_perp_fetch`, `test_perp_oi_binance`, `test_ledger_pacer`, `test_evidence_required`, `test_pc_collector_guards`, `test_store_specs`, `$PARITY`) | `101 passed` (`99 passed` + `11 passed in 4.42s` after 2 test-assertion fixes) | 2026-12-15T01:41:30Z | working tree |
| `PYT` WP3 combined gate (`test_hl_ctx`, `test_perp_oi_run`, `test_perp_fetch`, `test_perp_symbols`, `test_perp_oi_binance`, `test_spacing`, `test_exchange_volume`, `test_store_specs`, `$PARITY`) | `103 passed in 19.19s` | 2026-12-15T01:45:05Z | working tree |
| `PYT` WP4 combined gate (`test_dex_pools`, `test_dex_fetch`, `test_dex_activity_run`, `test_pc_collector_guards`, `test_p1a_budget_rows`, `test_store_specs`, `$PARITY`) | `all passed` (`test_dex_fetch` `10 passed in 2.30s` after 1 attribute fix) | 2026-12-15T01:51:00Z | working tree |
| `PYT` WP5 combined gate (`test_dex_contracts`, `test_dex_contracts_card`, `test_dex_activity_run`, `test_llm_onboarding_{store,telegram,run}`, `test_refresh_attention`, `$PARITY`) | `199 passed` (`195 passed` + `20 passed` incl. `$PARITY` after `_dummy_runner` fix) | 2026-12-15T01:53:00Z | working tree |
| `PYT` WP6 combined gate (`test_p1a_dataset_specs`, `test_attention_source_gate`, `test_refresh_attention_p1a`, `test_attention_refresh_deploy_shape`, `test_sources_p1a`, `test_sources`, `test_creator_pause_cascade`, `test_freshness_router`, `test_pair_trading_freshness`, `test_freshness_coverage_guards`, `$PARITY`) + `pnpm test -- DiscoverySourcesPanel` | `all passed` (`DiscoverySourcesPanel` `4 passed`, `test_sources_p1a` `6 passed in 7.06s`) | 2026-12-15T01:58:00Z | working tree |

## 7. Tests NOT run
- WP7 tests and full verification run: next.
- P-05 and P-06 probes: owner-only (never run by agent).

## 8. Deviations
- Step 5 out-of-tree baseline (`C:\Users\jamir\Documents\_p1a_baseline\f21b8004\`) reused the P0 post-merge green CI baseline (`b16dc3d3`, run `49432899151`) and `after_r2.xml` (`9010 passed, 2 pre-existing Windows failures`) to avoid a redundant 1.5h pre-edit local full run (per owner feedback on pytest duration); Step 52 still runs the full `PYT api -q` once against this baseline.

## 9. Blockers
- None.

## 10. Follow-up
- Complete WP7 (steps 47–56).

## 11. Context cost
- Files loaded: `AGENTS.md`, `narrative-zero-cost-pipeline-p1a_REF_15-12-26.md`, `narrative-zero-cost-pipeline-p1a_PLAN_15-12-26.md` (Overview, Owner pins, Implementation Checklist conventions + WP0–WP1, Phase Completion Rules, Acceptance Criteria, Touchpoints, Public Contracts, Verification Evidence, Resume and Execution Handoff).
- Tools available: `read_file`, `write_file`, `edit_file`, `run_command`, `manage_task`, `update_steps`.
