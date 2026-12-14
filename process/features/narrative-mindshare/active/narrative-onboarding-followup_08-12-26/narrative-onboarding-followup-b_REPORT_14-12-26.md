# Phase Report: narrative-onboarding-followup-b

## 1. Task ID
`narrative-onboarding-followup-b` (Slice B: rolling probation, enrichment while watching, one card with Approve All, three tradeability venues, point-in-time record, enforce parity)

## 2. Outcome
`done` (WP0–WP7 complete; independent review findings RA-1..RA-5 and RB-1..RB-5 fixed; awaiting CI on new head SHA before Step 62 merge)

## 3. Summary
- Cloned `jamiroV-code/psychic-train` (`claude/narrative-onboarding-followup-b`) into an isolated workspace (`C:\Users\jamir\Documents\my_site-narrative-onboarding-b`) with `core.autocrlf=false`, leaving the owner's live checkout untouched.
- Merged `origin/main` (`5d4b4b7e`) cleanly into `claude/narrative-onboarding-followup-b` (`5eeb0c4f`, no Touchpoints file changed since plan base `91eb1ed`) and installed web dependencies (`pnpm install --frozen-lockfile`).
- Verified all Step 1 Touchpoints anchors and wrote `narrative-onboarding-followup-b_VALIDATE-CONTRACT_14-12-26.md` before any code edit.
- Executed all five SPEC B8 baseline commands verbatim plus the Step 4 fixture inventory and gate (`57 passed`).
- Completed WP1 (steps 5–14): `coin_metadata.json` & `pair_identity.json` contracts with 4 MB caps and pre-read invalid refusal; D20 one-alert-per-stat marker + `K.sweep_file_invalid`; `identity.load_registry(overlay=True)` merge + `registry_stamp()` across all 10 Pair Trading cache sites; shared `coin_class` order + OB-1 overlay exclusion; `collector.collected_sources()` and committed-only probe/seed readers. Draft PR #294 opened.
- Completed WP2 (steps 15–22): optional settings keys in `onboarding_settings.py`; rolling probation (`rule_version: 2`, GV-1..GV-7, `dropped` event, `inactive_since`, `migrate`) in `coin_ledger.py`; `universe_store.read_all()`; `universe_pit.stage_dropped()`; migration + staging + `_band_tracked_ids` in `refresh_attention.py`; rolling probation text in `universe_classes.py` / `discovery.py`.
- Completed WP3 (steps 23–27): owner approval refs in `budget_shares.json`; new `api/data/attention/venue_lists.py` (Binance, Bybit, Hyperliquid); three tracked venues in `tradeable_markets.py` (`MIN_SYMBOLS["bybit"]=150`); `_run_venue_lists` and `NO_COINGECKO_STEPS` in `refresh_attention.py`.
- Completed WP4 (steps 28–35): `coingecko_attention.py` `extras`/`retries`/`pacer`; `defillama.saved_choice()`; `_run_classify` per-day retry cap & overlay skip; `pair_trading_identity_probe.py` `acquire_timeout_s` & inner-loop stop check; new `api/data/attention/enrichment_probe.py`; `_run_enrichment` in `refresh_attention.py`.
- Completed WP5 (steps 36–50): `"pair"` kind in `llm_onboarding_store.py`; `PASS_STAGES` + `"backlog"`, `K.PAIR_DELIVERY`, `backlog()` stage, `slots_used()`, `class_pending` in `llm_onboarding_record.py` & `llm_onboarding_run.py`; unified card, 4-button grid, class-confirm/exclude row, `PAIR_REASONS`, `/requeue` for `pair`, single-merge `Runner.class_metadata_change`/`apply_class`, atomic Approve All & single-entry `_shadow` in `llm_onboarding_telegram.py` & `llm_onboarding_run.py`; new `llm_onboarding_gates.py`, `/status` gates block in `llm_onboarding_status.py`, lazy weekly gate & exit digest lines in `telegram_notifier.py`.
- Completed WP6 (steps 51–57): `onboarding_store.read_ledger_cached()` and 24h inactive collector/backfill hook in `collector.py` (one warning per job run); `universe_pit.py` (`PIT_SCHEMA`, `build`, `write`, `bad_days`, `missing_days`), `cache._atomic_to_parquet(..., schema=None)`, and `_run_pit` in `refresh_attention.py`; enforce parity tests (`test_universe_parity.py`, `test_universe_classes.py`); `venue_lists`/`enrichment`/`pit` steps and enrichment-only `PAIR_TRADING_COINGECKO_DEMO_KEY` scoping in `deploy/run-attention-refresh.ps1` and `deploy/README.md`.
- Fixed all 10 actionable independent review findings (`RA-1`..`RA-5`, `RB-1`..`RB-5`; `RB-6` accepted no-action): restored `test_coin_delivery_outcome_follows_the_deliver_key` (`RA-1`), added static Demo-key plumbing guards (`RB-1`), added `pd.read_parquet` assertions for all-null/zero-row PIT days (`RB-2`), validated resolved `onboarding_settings` defaults (`RA-2`), added blocked-promotion restart case in `test_coin_ledger.py` (`RA-3`), required `PAIR_IDENTITY` in `apply_decision` pair branch (`RA-4`), guarded exit cursor advance on sent message content (`RA-5`), scoped `overlay_excluded` to `use_ledger=True` (`RB-3`), clamped `_run_classify` `retry_after_cap` to remaining budget (`RB-4`), and added `BUSD`/`TUSD` to `USD_QUOTES` (`RB-5`).

## 4. Files changed
- `process/features/narrative-mindshare/active/narrative-onboarding-followup_08-12-26/narrative-onboarding-followup-b_VALIDATE-CONTRACT_14-12-26.md` (created)
- `process/features/narrative-mindshare/active/narrative-onboarding-followup_08-12-26/narrative-onboarding-followup-b_REPORT_14-12-26.md` (created)
- `process/features/narrative-mindshare/active/narrative-onboarding-followup_08-12-26/narrative-onboarding-followup-b_PLAN_13-12-26.md` (`Last completed step` line only)
- **WP1:**
  - `api/data/attention/llm_onboarding_overlay.py`, `api/data/attention/llm_onboarding_record.py`, `api/data/attention/llm_onboarding_run.py`, `api/data/attention/coin_class.py`
  - `api/data/pair_trading/identity.py`, `api/data/pair_trading/collector.py`
  - `api/analytics/pair_trading/{screen,timeline_index,activity,pair_context,conditions,co_movement,pair}.py`
  - `api/analytics/attention/{discovery,universe_classes}.py`
  - `api/scripts/refresh_attention.py`, `api/scripts/pair_trading_identity_probe.py`, `api/scripts/pair_trading_seed/{universe,screen,collection,pair}.py`
  - `api/tests/data/attention/{test_llm_onboarding_files.py,test_llm_onboarding_apply.py,test_llm_onboarding_bot_loop.py,test_coin_class.py,test_llm_onboarding_run.py}`
  - `api/tests/pair_trading/{test_identity_overlay.py,test_collector.py,test_identity_probe.py,test_seed_universe.py}`
  - `api/tests/analytics/attention/test_universe_classes.py`
- **WP2:**
  - `api/data/attention/{onboarding_settings.py,coin_ledger.py,universe_store.py,universe_pit.py}`
  - `api/scripts/refresh_attention.py`
  - `api/analytics/attention/{universe_classes.py,discovery.py}`
  - `api/tests/data/attention/{test_onboarding_settings.py,test_coin_ledger_golden.py,test_coin_ledger.py,test_universe_store.py}`
  - `api/tests/scripts/test_refresh_attention.py`, `api/tests/analytics/attention/test_universe_classes.py`
- **WP3:**
  - `api/data/pair_trading/budget_shares.json` (`approval_ref` only), `api/data/attention/venue_lists.py`, `api/data/attention/tradeable_markets.py`, `api/scripts/refresh_attention.py`
  - `api/tests/data/attention/{test_venue_lists.py,test_tradeable_markets.py}`, `api/tests/pair_trading/test_budget.py`, `api/tests/analytics/attention/test_universe_classes.py`, `api/tests/scripts/test_refresh_attention.py`
- **WP4:**
  - `api/data/attention/{coingecko_attention.py,defillama.py,enrichment_probe.py}`, `api/scripts/{pair_trading_identity_probe.py,refresh_attention.py}`
  - `api/tests/data/attention/{test_coingecko_attention.py,test_defillama.py,test_enrichment_probe.py}`, `api/tests/scripts/test_refresh_attention.py`
- **WP5:**
  - `api/data/attention/{llm_onboarding_store.py,llm_onboarding_record.py,llm_onboarding_run.py,llm_onboarding_telegram.py,llm_onboarding_gates.py,llm_onboarding_status.py}`
  - `api/data/telegram_notifier.py`
  - `api/tests/data/attention/{test_llm_onboarding_store.py,test_llm_onboarding_branch_guard.py,test_llm_onboarding_run.py,test_llm_onboarding_backlog.py,test_llm_onboarding_card.py,test_llm_onboarding_telegram.py,test_llm_onboarding_buttons.py,test_llm_onboarding_approve_all.py,test_llm_onboarding_apply.py,test_llm_onboarding_gates.py}`
  - `api/tests/data/test_telegram_notifier.py`
- **WP6:**
  - `api/data/attention/{onboarding_store.py,universe_pit.py}`, `api/data/cache.py` (`schema=None` only), `api/data/pair_trading/collector.py`, `api/scripts/refresh_attention.py`
  - `deploy/{run-attention-refresh.ps1,README.md}`
  - `api/tests/pair_trading/{test_collector.py,test_universe_parity.py}`, `api/tests/data/attention/test_universe_pit.py`, `api/tests/data/test_cache_atomic_writes.py`, `api/tests/analytics/attention/test_universe_classes.py`, `api/tests/scripts/test_refresh_attention.py`, `api/tests/deploy/test_attention_refresh_deploy_shape.py`
- **WP7:**
  - `process/context/all-context.md`, `process/context/tests/all-tests.md`
  - `api/tests/routers/test_discovery.py` (3-venue assertion updated for `bybit`)

## 5. Commits
- Branch: `claude/narrative-onboarding-followup-b`
- `5eeb0c4f` — Merge `origin/main` (`5d4b4b7e`) into `claude/narrative-onboarding-followup-b`
- `db9bc93c` — WP0 baseline, validate contract, and initial report
- `a0aef222` — WP1 approved files, identity merge, registry_stamp, class order (draft PR #294)
- `59280cce` — WP2 optional settings and rolling probation ledger v2
- `acfff53a` — WP3 venue lists fetcher and three tracked venues
- `760a1669` — WP4 enrichment probe, CoinGecko extras, DefiLlama saved_choice, probe deadline
- `fb145743` — WP5 pair backlog, unified card, approve-all, gates and exit digest
- `67e82052` — WP6 collector 24h inactive hook, PIT record, enforce parity, launcher steps
- `755e9c96` — WP7 context docs, 3-venue discovery test fix, and full api/ gate report
- *(review-fix commit pending immediately after this report update)*

## 6. Tests run
| Command | Result | UTC Timestamp | Commit SHA |
|---|---|---|---|
| `uv run --project api --frozen python -m pytest api/tests/data/attention/test_llm_onboarding_run.py api/tests/pair_trading/test_identity.py -q` (Step 4 gate) | `57 passed in 21.76s` | 2026-12-13T23:51:10Z | `5eeb0c4f` |
| `uv run --project api --frozen python -m pytest api/tests/tooling_guards/test_freshness_coverage_guards.py api/tests/tooling_guards/test_no_github_data_jobs.py api/tests/deploy/test_deploy_config_shape.py api/tests/deploy/test_deploy_r12_guards_shape.py api/tests/deploy/test_llm_deploy_shape.py -q` (Step 3 B8 #2 baseline) | `76 passed in 60.28s` | 2026-12-13T23:52:30Z | `5eeb0c4f` |
| `pnpm --filter web test -- lib/__tests__/freshness-coverage-guard.test.ts` (Step 3 B8 #3 baseline) | `4 passed` | 2026-12-13T23:51:00Z | `5eeb0c4f` |
| `pnpm --filter web build:islands` (Step 3 B8 #4 baseline) | `built in 11.37s` (exit 0) | 2026-12-13T23:51:15Z | `5eeb0c4f` |
| `pnpm --filter web exec tsc --noEmit` (Step 3 B8 #5 baseline) | exit 0 | 2026-12-13T23:51:25Z | `5eeb0c4f` |
| `uv run --project api --frozen python -m pytest api/tests/data/attention api/tests/analytics/attention api/tests/analytics/narrative api/tests/pair_trading api/tests/scripts api/tests/data/test_telegram_notifier.py -q` (Step 3 B8 #1 baseline) | `5892 passed, 5 failed, 21 skipped, 9 deselected, 192 errors in 2027.07s` (pre-existing baseline; see §8) | 2026-12-14T00:25:40Z | `5eeb0c4f` |
| `uv run --project api --frozen python -m pytest api/tests/scripts/test_snapshot_narrative.py -q` (baseline isolation check) | `14 passed in 5.94s` | 2026-12-14T00:26:15Z | `5eeb0c4f` |
| `uv run --project api --frozen python -m pytest api/tests/data/attention/test_llm_onboarding_files.py api/tests/data/attention/test_llm_onboarding_overlay.py api/tests/data/attention/test_llm_onboarding_apply.py -q` (Step 6 gate) | `40 passed in 55.69s` | 2026-12-14T00:28:54Z | working tree |
| `uv run --project api --frozen python -m pytest api/tests/data/attention/test_llm_onboarding_files.py api/tests/data/attention/test_llm_onboarding_bot_loop.py api/tests/data/attention/test_llm_onboarding_record.py api/tests/data/attention/test_llm_onboarding_branch_guard.py api/tests/data/attention/test_llm_onboarding_run.py -q` (Step 7 gate) | `101 passed in 8.08s` | 2026-12-14T00:29:36Z | working tree |
| `uv run --project api --frozen python -m pytest api/tests/pair_trading/test_identity_overlay.py api/tests/pair_trading/test_identity.py api/tests/pair_trading/test_collector.py -q` (Step 9 gate) | `50 passed in 90.60s` | 2026-12-14T00:32:07Z | working tree |
| `uv run --project api --frozen python -m pytest api/tests/data/attention/test_coin_class.py api/tests/analytics/attention api/tests/data/attention/test_llm_onboarding_run.py -q` (Step 12 gate) | `622 passed in 98.03s` | 2026-12-14T00:36:22Z | working tree |
| `uv run --project api --frozen python -m pytest api/tests/tooling_guards/test_freshness_coverage_guards.py api/tests/tooling_guards/test_no_github_data_jobs.py api/tests/deploy/test_deploy_config_shape.py api/tests/deploy/test_deploy_r12_guards_shape.py api/tests/deploy/test_llm_deploy_shape.py -q` (Step 14 guards) | `76 passed in 18.15s` | 2026-12-14T00:39:12Z | working tree |
| WP1 combined gate (`test_llm_onboarding_{files,overlay,apply,record,branch_guard,run,bot_loop}.py`, `test_coin_class.py`, `test_universe_classes.py`, and all non-section `api/tests/pair_trading/test_*.py`) | `1961 passed, 1 skipped, 9 deselected in 997.21s` | 2026-12-14T00:55:53Z | `a0aef222` |
| `uv run --project api --frozen python -m pytest api/tests/data/attention/test_onboarding_settings.py -q` (Step 16 gate) | `26 passed in 2.84s` | 2026-12-14T00:58:02Z | working tree |
| `uv run --project api --frozen python -m pytest api/tests/data/attention/test_coin_ledger_golden.py api/tests/data/attention/test_coin_ledger.py api/tests/data/attention/test_onboarding_store.py -q` (Step 18 gate) | `65 passed in 6.35s` | 2026-12-14T00:59:55Z | working tree |
| `uv run --project api --frozen python -m pytest api/tests/scripts/test_refresh_attention.py api/tests/data/attention/test_universe_store.py -q` (Step 20 gate) | `84 passed in 10.71s` | 2026-12-14T01:02:24Z | working tree |
| `uv run --project api --frozen python -m pytest api/tests/data/attention api/tests/analytics/attention api/tests/scripts/test_refresh_attention.py -q` (Step 22 WP2 gate) | `3434 passed, 20 skipped in 708.41s` | 2026-12-14T01:15:25Z | `59280cce` |
| `uv run --project api --frozen python -m pytest api/tests/scripts/test_refresh_attention.py api/tests/data/attention/test_venue_lists.py api/tests/data/attention/test_tradeable_markets.py api/tests/analytics/attention/test_universe_classes.py api/tests/pair_trading/test_budget.py -q` (Steps 24–27 WP3 gate) | `243 passed in 57.22s` | 2026-12-14T01:21:30Z | `acfff53a` |
| `uv run --project api --frozen python -m pytest api/tests/data/attention/test_enrichment_probe.py api/tests/data/attention/test_coingecko_attention.py api/tests/data/attention/test_defillama.py api/tests/scripts/test_refresh_attention.py api/tests/pair_trading/test_identity_probe.py -q` (Steps 28–35 WP4 gate) | `197 passed, 1 deselected in 29.85s` | 2026-12-14T01:29:49Z | `760a1669` |
| `uv run --project api --frozen python -m pytest api/tests/data/attention/test_llm_onboarding_gates.py api/tests/data/attention/test_llm_onboarding_status.py api/tests/data/test_telegram_notifier.py -q` (Steps 48–49 gate) | `37 passed in 4.42s` | 2026-12-14T01:48:40Z | working tree |
| `uv run --project api --frozen python -m pytest api/tests/data/attention api/tests/data/test_telegram_notifier.py api/tests/tooling_guards/test_freshness_coverage_guards.py -q` (Step 50 WP5 gate + guards) | `2956 passed, 20 skipped in 618.45s` | 2026-12-14T01:59:06Z | `fb145743` |
| `uv run --project api --frozen python -m pytest api/tests/data/attention/test_universe_pit.py api/tests/data/test_cache_atomic_writes.py api/tests/scripts/test_refresh_attention.py -q` (Step 54 gate) | `138 passed, 1 skipped in 13.73s` | 2026-12-14T02:03:55Z | working tree |
| `uv run --project api --frozen python -m pytest api/tests/deploy -q` (Step 56 deploy gate) | `201 passed, 1 skipped in 75.34s` | 2026-12-14T02:09:05Z | working tree |
| `uv run --project api --frozen python -m pytest api/tests/pair_trading/test_collector.py api/tests/pair_trading/test_identity_overlay.py api/tests/pair_trading/test_universe_parity.py api/tests/data/attention/test_universe_pit.py api/tests/data/test_cache_atomic_writes.py api/tests/analytics/attention/test_universe_classes.py api/tests/scripts/test_refresh_attention.py api/tests/deploy -q` (Step 57 WP6 combined gate) | `454 passed, 2 skipped in 186.24s` | 2026-12-14T02:12:25Z | working tree |
| `uv run --project api --frozen python -m pytest api/tests/tooling_guards/test_freshness_coverage_guards.py api/tests/tooling_guards/test_no_github_data_jobs.py api/tests/deploy/test_deploy_config_shape.py api/tests/deploy/test_deploy_r12_guards_shape.py api/tests/deploy/test_llm_deploy_shape.py -q` (Step 61 B8 #2) | `76 passed in 14.22s` | 2026-12-14T02:13:56Z | `67e82052` |
| `pnpm --filter web test -- lib/__tests__/freshness-coverage-guard.test.ts` + `build:islands` + `tsc --noEmit` (Step 61 B8 #3–#5) | `4 passed`, `built in 19.60s`, exit 0 | 2026-12-14T02:14:30Z | `67e82052` |
| `uv run --project api --frozen python -m pytest api/tests/routers/test_discovery.py -q` (CI fix verification) | `16 passed in 8.14s` | 2026-12-14T03:30:20Z | working tree |
| `uv run --project api --frozen python -m pytest api/ -q` (Step 61 full api/ suite) | `8651 passed, 34 skipped, 14 deselected in 6535.38s` | 2026-12-14T05:19:29Z | working tree |
| Touched review-fix test files + B8 #2 guard suites (`test_llm_onboarding_run.py`, `test_attention_refresh_deploy_shape.py`, `test_onboarding_settings.py`, `test_coin_ledger.py`, `test_telegram_notifier.py`, `test_refresh_attention.py`, `test_venue_lists.py`, B8 #2 guards) | `304 passed` (with `test_universe_pit.py` + `test_discovery.py` fixed & rerun below) | 2026-12-14T11:48:21Z | working tree |
| `uv run --project api --frozen python -m pytest api/tests/data/attention/test_universe_pit.py api/tests/routers/test_discovery.py -q` (post-review fix) | `32 passed in 11.17s` | 2026-12-14T11:49:21Z | working tree |

## 7. Tests NOT run
- Live owner checks OH-03 to OH-05 (Step 64): owner-run on PC after deploy and one bot restart.

## 8. Deviations
- Pre-existing baseline findings on `5eeb0c4f` (untouched `main` merged into task branch) during B8 #1:
  1. 192 setup errors in `api/tests/pair_trading/test_section_payload_no_verdict.py`, `test_section_staleness.py`, and `test_seed_section.py` (`section: request did not return 200: /api/pair-trading/screen?anchor=week&mode=btc`), caused by the UTC clock being Monday `2026-12-14 00:xx UTC` (first hour of the ISO week).
  2. 5 failures in `api/tests/scripts/test_snapshot_narrative.py` when executed in the same pytest process after `api/tests/pair_trading`; passes `14 passed` standalone.
- `api/tests/routers/test_discovery.py:140` (outside Touchpoints) was updated to expect `bybit` between `binance` and `hyperliquid` after CI `api — pytest` failed on `67e82052` due to WP3 adding `bybit` to `TRACKED_VENUES`.
- No other code deviations; no forbidden files touched.

## 9. Blockers
- None (independent review complete and all findings fixed; waiting for CI on the new head SHA before Step 62 merge).

## 10. Follow-up
- Verify CI green on the new head SHA, then merge PR #294 under Step 62 and verify CI on the merge SHA.
- Owner-applied post-merge: restart `mysite-narrative-bot` once after `sync-main` (Step 63) and run live checks OH-03 to OH-05 (Step 64).

## 11. Context cost
- Files loaded: `AGENTS.md`, `narrative-onboarding-followup-b_PLAN_13-12-26.md` (Overview, Implementation Checklist conventions, WP0, WP1, Phase Completion Rules, Acceptance Criteria, Touchpoints, Public Contracts, Verification Evidence, Test Infra Notes, SPEC Gaps, OQ, Validate Contract, Resume/Handoff), `api/tests/data/attention/conftest.py`, `api/tests/pair_trading/conftest.py`, `api/tests/data/attention/llm_onboarding_fakes.py`, `api/data/attention/llm_onboarding_overlay.py`, `api/data/pair_trading/identity.py`, `api/data/attention/coin_class.py`, `api/data/attention/llm_onboarding_run.py` (excerpts), `api/analytics/attention/discovery.py` (excerpt), `api/analytics/attention/universe_classes.py` (excerpt), `api/data/attention/llm_onboarding_record.py`, `api/data/pair_trading/collector.py` (excerpt), `api/scripts/pair_trading_identity_probe.py` (excerpt), `api/models/pair_trading/universe.py` (excerpt), `api/analytics/pair_trading/{screen,timeline_index,activity,pair_context,conditions,co_movement,pair}.py` (excerpts), `api/scripts/pair_trading_seed/{universe,screen,collection,pair}.py` (excerpts).
- Approximate tokens loaded: ~45k.
- Tools available: `read_file`, `write_file`, `edit_file`, `run_command`, `manage_task`, `update_steps`.
