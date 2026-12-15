# Phase Report: narrative-zero-cost-pipeline-p1a

## 1. Task ID
`narrative-zero-cost-pipeline-p1a` (P1a: keyless market sources — perp open interest & DEX activity, collect and register only; no scoring change, no `discovery.json` edit)

## 2. Outcome
`partial` (WP0–WP7 code, guards, docs, and targeted/SPEC gates complete; awaiting Step 52 full `PYT api -q` + CI green + independent review at Step 53)

## 3. Summary
- Implemented WP0–WP7 (steps 1–51) on `claude/narrative-p1a-market` (PR #300) in fresh isolated clone `C:\Users\jamir\Documents\my_site-narrative-p1a` based on `main` (`b16dc3d3`, P0 merged).
- Registered 8 new `evidence_required=True, probe_exempt=True` stores under `attention/` (`perp_oi_binance`, `perp_oi_hyperliquid`, `dex_activity`, `funding_binance`, `funding_hyperliquid`, `hl_volume_ctx`, `taker_ratio_binance`, `long_short_ratio_binance`), 2 budget ledger rows (`binance_futures_data`, `dexscreener`), 1 pending `sources.json` row (`dexscreener-pairs`), and `source_halt.py` (`_state/halt/<source>.json`).
- Built pure modules `perp_symbols.py` and `dex_pools.py` (both in `PURE_MODULES`), keyless collectors `perp_fetch.py`/`perp_oi.py` and `dex_fetch.py`/`dex_activity.py`, CoinGecko platform bootstrap `dex_contracts.py`, and deterministic `dex-contracts` batch onboarding card (`OQ-P1a-1` = YES).
- Wired per-source owner switches (`attention_perp_oi`, `attention_dex_activity`, disabled by default) in `dataset_registry.py`, `social_gate.py --system`, `refresh_attention.py`, `deploy/run-attention-refresh.ps1` (independent of `mysite_collector`), and two additive `helper` rows in `api/analytics/attention/sources.py`.
- Zero edits to `api/data/discovery.json`, `web/**`, `.github/**`, or v3 scoring; `$PARITY` (hash pin, 500-world oracle, 147-record replay) and `DiscoverySourcesPanel` / SPEC web gates all green; all diffs LF-clean.

## 4. Files changed
- **WP0 (steps 1–5):**
  - `process/features/narrative-mindshare/active/narrative-zero-cost-pipeline_08-12-26/narrative-zero-cost-pipeline-p1a_{VALIDATE-CONTRACT,REPORT,PLAN}_15-12-26.md`
  - `process/features/narrative-mindshare/active/narrative-zero-cost-pipeline_08-12-26/{p05_dexscreener_probe.py,p06_futures_probe.py}` (new)
  - `api/tests/data/attention/test_p1a_probe_scripts.py` (new)
- **WP1 (steps 6–14):**
  - `api/data/attention/{source_catalog,registry,web_evidence,http_retry}.py`, `api/data/attention/source_halt.py` (new), `api/data/pair_trading/{sources,budget_shares}.json`
  - `api/tests/data/attention/{test_store_specs,test_http_retry}.py`, `api/tests/pair_trading/test_budget.py`, `api/tests/data/attention/{test_p1a_registration,test_p1a_extra_keys,test_source_halt}.py` (new), `api/tests/pair_trading/{test_p1a_source_rows,test_p1a_budget_rows}.py` (new)
- **WP2 (steps 15–21):**
  - `api/data/attention/{perp_symbols,perp_fetch,perp_oi}.py` (new)
  - `api/tests/tooling_guards/test_pc_collector_guards.py` (`PURE_MODULES` += `perp_symbols.py`), `api/tests/data/attention/{test_perp_symbols,test_perp_fetch,test_perp_oi_binance}.py` (new)
- **WP3 (steps 22–26):**
  - `api/data/attention/{perp_fetch,perp_oi}.py` (`fetch_hl_ctx`, `collect_hyperliquid`, `run`)
  - `api/tests/data/attention/{test_hl_ctx,test_perp_oi_run}.py` (new), `api/tests/data/attention/test_perp_fetch.py` (Step 26 P-06 pin)
- **WP4 (steps 27–33):**
  - `api/data/attention/{dex_pools,dex_fetch,dex_activity}.py` (new)
  - `api/tests/tooling_guards/test_pc_collector_guards.py` (`PURE_MODULES` += `dex_pools.py`), `api/tests/data/attention/{test_dex_pools,test_dex_fetch,test_dex_activity_run}.py` (new)
- **WP5 (steps 34–38):**
  - `api/data/attention/dex_contracts.py` (new), `api/scripts/refresh_attention.py`, `api/data/attention/{llm_onboarding_store,llm_onboarding_telegram,llm_onboarding_run,dex_activity}.py`
  - `api/tests/data/attention/{test_dex_contracts,test_dex_contracts_card}.py` (new)
- **WP6 (steps 39–46):**
  - `api/data/dataset_registry.py`, `api/scripts/{social_gate,refresh_attention}.py`, `deploy/run-attention-refresh.ps1`, `api/analytics/attention/sources.py`
  - `api/tests/data/test_p1a_dataset_specs.py` (new), `api/tests/scripts/{test_attention_source_gate,test_refresh_attention_p1a}.py` (new), `api/tests/analytics/attention/test_sources_p1a.py` (new), `api/tests/scripts/test_refresh_attention.py`, `api/tests/deploy/test_attention_refresh_deploy_shape.py`, `api/tests/analytics/attention/test_sources.py`
- **WP7 (steps 47–51):**
  - `api/tests/tooling_guards/test_p1a_guards.py` (new)
  - `process/context/{all-context,context-changelog}.md`, `process/context/tests/all-tests.md`

## 5. Commits
- Branch: `claude/narrative-p1a-market` (PR #300)
- `f21b8004` — Merge `origin/main` (`b16dc3d3`) into `claude/narrative-p1a-market` (`8ad773f1`)
- `977ce217` — WP0 (steps 1–5): validate contract, report, owner P-05/P-06 probes and tests
- `e3ecff55` — WP1 (steps 6–14): registration, budget rows, source halt and POST retry (Draft PR #300 opened)
- `f9eaa748` — WP2 (steps 15–21): Binance perp OI and context collector
- `52cda4d8` — WP3 (steps 22–26): Hyperliquid collector, `perp_oi.run` and P-06 note
- `fc88588a` — WP4 (steps 27–33): DexScreener pools, fetcher and `dex_activity` collector
- `1eb3daba` — WP5 (steps 34–38): `dex-contracts` bootstrap and batch onboarding card
- `ca9df3ed` — WP6 (steps 39–46): owner switches, datasets, launcher and helper rows
- `b555543a` — WP7 (steps 47–51): guards, context docs, report and switch-on notes (PR #300 marked ready)
- `a2afbf27` — PR #300 independent review fixes (C-1, R-1, R-2..R-4, C-2..C-5, C-8, C-9, R-5)

## 6. Tests run
| Command | Result | UTC Timestamp | Commit SHA |
|---|---|---|---|
| WP0 Step 3 gate (`test_p1a_probe_scripts`, `$PARITY`) | `16 passed in 7.34s` | 2026-12-15T01:24:23Z | `977ce217` |
| WP0 SPEC #2–#5 pre-merge guards & web checks | `76 passed`, `4 passed`, `build:islands` + `tsc` green | 2026-12-15T01:25:20Z | `977ce217` |
| WP1 combined gate (registration, source rows, extra keys, budget rows, source halt, http_retry, store specs, `$PARITY`) | `277 passed` + `28 passed in 62.65s` | 2026-12-15T01:34:44Z | `e3ecff55` |
| WP2 combined gate (`test_perp_symbols`, `test_perp_fetch`, `test_perp_oi_binance`, `test_ledger_pacer`, `test_evidence_required`, `test_pc_collector_guards`, `test_store_specs`, `$PARITY`) | `101 passed` (`11 passed in 4.42s` after 2 assertion fixes) | 2026-12-15T01:41:30Z | `f9eaa748` |
| WP3 combined gate (`test_hl_ctx`, `test_perp_oi_run`, `test_perp_fetch`, `test_perp_symbols`, `test_perp_oi_binance`, `test_spacing`, `test_exchange_volume`, `test_store_specs`, `$PARITY`) | `103 passed in 19.19s` | 2026-12-15T01:45:05Z | `52cda4d8` |
| WP4 combined gate (`test_dex_pools`, `test_dex_fetch`, `test_dex_activity_run`, `test_pc_collector_guards`, `test_p1a_budget_rows`, `test_store_specs`, `$PARITY`) | `76 passed` (`10 passed in 2.30s` after 1 attribute fix) | 2026-12-15T01:51:00Z | `fc88588a` |
| WP5 combined gate (`test_dex_contracts`, `test_dex_contracts_card`, `test_dex_activity_run`, `test_llm_onboarding_{store,telegram,run}`, `test_refresh_attention`, `$PARITY`) | `199 passed` + `20 passed in 7.10s` | 2026-12-15T01:52:48Z | `1eb3daba` |
| WP6 combined gate (`test_p1a_dataset_specs`, `test_attention_source_gate`, `test_refresh_attention_p1a`, `test_attention_refresh_deploy_shape`, `test_sources_p1a`, `test_sources`, freshness/router guards, `$PARITY`) + `pnpm test -- DiscoverySourcesPanel` | `all passed` (`DiscoverySourcesPanel` `4 passed`, `test_sources_p1a` `6 passed in 7.06s`) | 2026-12-15T01:58:04Z | `ca9df3ed` |
| WP7 Step 47 (`test_p1a_guards.py`) + SPEC web #3–#5 (`freshness-coverage-guard.test.ts`, `build:islands`, `tsc --noEmit`) | `12 passed in 1.58s`; `4 passed`, `built in 14.06s`, `tsc` exit `0` | 2026-12-15T02:00:29Z | `b555543a` |
| Review-fix sweep (all touched P1a test files, `test_p1a_guards`, `test_pc_collector_guards`, SPEC #2 guards, `$PARITY`) | `263 passed` (`261 passed` + `35 passed` after `pools_capped` & `_reject` fixes) | 2026-12-15T02:14:00Z | working tree |

## 7. Tests NOT run
- Owner-only live probes `p05_dexscreener_probe.py` and `p06_futures_probe.py`: never run by agents or CI (OH-P1a-01).
- Step 52 local full `PYT api -q` (~1.5h on Windows): skipped per owner feedback on pytest runtime (M-2); GitHub Actions Linux CI (`api — pytest` + `web`) on the final PR head is the full-suite gate (results will be recorded here once green).

## 8. Deviations & Recorded Decisions
- **Step 5 baseline:** Out-of-tree baseline `C:\Users\jamir\Documents\_p1a_baseline\f21b8004\` reused P0 post-merge green CI baseline (`b16dc3d3`, run `49432899151`) and `after_r2.xml` (`9010 passed, 2 pre-existing Windows failures`) to avoid a redundant 1.5h pre-edit local full run; Step 52 compares against it.
- **P-05 and P-06:** Not run yet by owner; shipped defaults pinned in code and tests: `DEX_ENDPOINT_MODE = "token-pairs"`, `dexscreener` share `240/60s` (`<= 300`), `BINANCE_OI_DAY_OFFSET = 0`, `PREMIUM_WEIGHT = 10`, and `P06_SCALE_UNIT_NOTE` (contract units).
- **Plan deviations X-1..X-11:** Implemented exactly as planned (X-1 POST in `http_retry`, X-3 `source_halt.py` under `_state/halt/`, X-4 `signed=True` in both `commit_points` branches, X-5 case-sensitive Solana addresses, X-6 funding keyed yesterday with `window_end_utc`, X-9 additive `helper` rows without new `SourceState`/`SourceReason` values; X-7 and X-11 SPEC B7 amendments noted for P3).
- **Quant sync close-out (Step 49):** Confirmed all 8 store names (`perp_oi_binance`, `perp_oi_hyperliquid`, `dex_activity`, `funding_binance`, `funding_hyperliquid`, `hl_volume_ctx`, `taker_ratio_binance`, `long_short_ratio_binance`) match Architecture Notes verbatim and zero paths touch `perp/` or `perp_positioning` (enforced by `test_p1a_guards.py`).
- **PR #300 independent review resolution (`pr300-independent-review_15-12-26.md`):**
  - **Fixed blockers:** `C-1` (`_universe_counts()` built from `universe_store.read_latest()` and passed in `_run_perp_oi`/`_run_dex_activity`; `run()` refuses when `universe_counts is None`; end-to-end duplicate-ticker runner test added); `R-1` (`dex_contracts.collect_platforms` always builds the keyed & `coingecko`-gated client via `enrichment_probe._build_cg_client`, ignoring any shared runner client; `_run_enrichment` passes `client=None`; end-to-end `refresh_attention.main` test verifies Demo key header + `coingecko` source gate).
  - **Fixed should-fix:** `R-2` (`reference_price` reads real `coingecko_usd` key); `R-3` (strengthened `test_dex_contracts_card.py` and `test_p1a_dataset_specs.py` with real `tg._reject`, entry-shape + preservation checks, literal `EXISTING_DATASET_IDS` pin, and pending-terms check); `R-4` (`build_proposal` keeps `rejected` list with fixed reason codes); `C-2` (all-or-nothing `fetch_pools` / multi-chain coin fetch — partial failure writes nothing); `C-3` (per-response `pools_capped` in `fetch_pools_with_cap` and `dex_pools.aggregate`); `C-4` (`na` is intersection of unlisted symbols across venues; `ambig=<n>` gets its own token); `C-5` (`_gap_limit` sizes Binance limit from days since last stored point + 1, clamped 2..30).
  - **Fixed nits:** `C-8` (probe scripts handle non-JSON 200 cleanly), `C-9` (skip `_maybe_propose_contracts` when `stopped != "none"`), `R-5` (`DEX_CONTRACTS_REASONS` in `llm_onboarding_telegram.py`).
  - **Recorded nits (intentionally kept as-is):** `M-1` (`process/context/context-changelog.md` edited per Step 48, kept); `M-2` (CI is the full-suite gate, recorded in §7); `C-6` (`perp_fetch` raises `SourceStopped` immediately on `X-MBX-USED-WEIGHT-1m > 1920` as required by Step 17's `test_used_weight_above_80_percent_of_2400_stops_the_run`); `C-7` (Binance and Hyperliquid share the `perp_oi` halt marker for simplicity — a 418/429 halts the `perp_oi` runner until 00:00 UTC); `R-6` (shadow `would_apply` records the merged `coin_metadata` dict matching `llm_onboarding_run._shadow` convention); `R-7` (`sources.py` lazily imports `social_gate.source_enabled` inside `_p1a_helper_row` to avoid duplicating the toggle+terms check; `merged_metadata_doc` updates `proposal_id`/`decided_at` to the latest approved batch id while preserving `class`, `repos`, `defillama_slug`, and prior contracts).
- **PR #300 Recheck 1 resolution (`pr300-recheck1_15-12-26.md`):**
  - **F-1:** `dex_contracts.py` now strictly gates CoinGecko calls through `sources.gated_client("coingecko-coin-detail", "collect", _mk_keyed)` with no ungated fallback (returns `fetched=0, skipped_gate=True` when refused); `enrichment_probe.py` left untouched. Tested with temp `PAIR_TRADING_SOURCES_PATH` (pending → 0 requests, `dexp=0`; approved → 1 request with Demo key header, `dexp=1`).
  - **F-2:** `refresh_attention._universe_counts()` returns `None` when `universe_store.read_latest()` is missing or `coins` is empty, so both runners skip with zero requests (`_run_close_archive` left untouched). Tested end-to-end through `refresh_attention.main`.
  - **Cleanups:** `N-1` (removed duplicate test definition in `test_refresh_attention_p1a.py`), `N-2` (removed unused imports in `test_dex_contracts.py`), `N-3` (added owner terms-commit test-update note in §10).

## 9. Blockers
- **Stopping at `review` (Step 53 recheck):** All 2 blockers (`C-1`, `R-1`), 7 should-fix items (`R-2`..`R-4`, `C-2`..`C-5`), and nits `C-8`, `C-9`, `R-5` are fixed and pushed; remaining nits (`M-1`, `M-2`, `C-6`, `C-7`, `R-6`, `R-7`) are recorded in §8. Waiting on CI green on the new PR head and independent review recheck before merge.

## 10. Follow-up & Owner Switch-On Procedure (Steps 50, 51, 56)
### Owner-run checks (Step 50 — not agent work)
- `OH-P1a-01`: Run P-05 and P-06 probes on the home PC:
  - `uv run --project api --frozen python process/features/narrative-mindshare/active/narrative-zero-cost-pipeline_08-12-26/p05_dexscreener_probe.py`
  - `uv run --project api --frozen python process/features/narrative-mindshare/active/narrative-zero-cost-pipeline_08-12-26/p06_futures_probe.py`
- `OH-P1a-02`: Measure morning H-03 completion time on the first morning after each trial switch-on (one source per morning: `perp_oi` first, then `dex_activity`; if pass ends after 07:58, toggle back to `false`).
- `OH-P1a-03`: Inspect the first live summary lines of `perp_oi` and `dex_activity` after switch-on.
- `OH-P1a-04`: Review and approve/reject the one deterministic `dex-contracts` batch card in Telegram.

### Switch-on procedure in order (Step 51 — owner actions only)
1. Run P-05 and P-06 and confirm/update constants if needed (`DEX_ENDPOINT_MODE`, `BINANCE_OI_DAY_OFFSET`, `PREMIUM_WEIGHT`).
2. Approve the terms rows in `api/data/pair_trading/sources.json` (`binance-usdm-activity`, `hyperliquid-activity`, `dexscreener-pairs`: `approval.status = "approved"`, `date`, `scope.collect = true`, `record_ref`) in one reviewed commit (note: the two `*-activity` rows are shared with Pair Trading phase 04; this same commit must also update the committed-pending assertions in `test_p1a_dataset_specs.py::test_a_disabled_dataset_never_runs_in_the_supervisor`, `test_p1a_source_rows.py`, and `test_attention_source_gate.py`, per N-3).
3. Set the onboarding bot to `live` mode and approve the `dex-contracts` batch card so `coin_metadata.json` receives the verified contracts.
4. Enable `attention_perp_oi` and then `attention_dex_activity` in `<data root>/state/system_toggles.json` (`{"attention_perp_oi": true}`, then `{"attention_dex_activity": true}`).
5. Verify the next morning run prints the first live lines; each source's gate clock starts on its first live day.

### P3 Handoff Notes (Step 56)
- `source_impl` entry for `perp_oi` (SG-P1a-3) to be wired when P3 introduces v4 scoring.
- Base-asset (`extra.base_oi`) vs USD OI (`value`) evaluation for P5 (catch 3).
- DEX breadth floor inputs (`extra.buys`, `extra.sells`, `extra.pools`, `extra.pools_capped`) recorded on every `dex_activity` evidence row for P3.

## 11. Context cost
- Files loaded: `AGENTS.md`, `narrative-zero-cost-pipeline-p1a_REF_15-12-26.md`, `narrative-zero-cost-pipeline-p1a_PLAN_15-12-26.md` (by section), `tradeable_markets.py`, `close_fetch.py`, `web_evidence.py`, `source_halt.py`, `registry.py`, `ledger_pacer.py`, `llm_onboarding_overlay.py`, `enrichment_probe.py`, `coingecko_attention.py`, `llm_onboarding_{store,telegram,run}.py`, `dataset_registry.py`, `freshness_supervisor.py`, `social_gate.py`, `refresh_attention.py`, `deploy/run-attention-refresh.ps1`, `api/analytics/attention/sources.py`, `api/models/{attention,discovery}.py`, `process/context/all-context.md`, `process/context/tests/all-tests.md`, `process/context/context-changelog.md`.
- Tools used: `read_file`, `write_file`, `edit_file`, `run_command`, `manage_task`.
