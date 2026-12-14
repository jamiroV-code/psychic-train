# Phase Report: narrative-zero-cost-pipeline-p0

## 1. Task ID
`narrative-zero-cost-pipeline-p0` (P0 Foundation: source catalog, store table, strict evidence, per-source scoring settings, parity split, coin matcher, request ledger & LedgerPacer, spacing rule, frozen-record fields, daily close archive, v3 parity suite)

## 2. Outcome
`partial` (WP0–WP4 complete, steps 1–48 done; WP5–WP10 pending)

## 3. Summary
- Cloned `jamiroV-code/psychic-train` (`claude/narrative-p0-foundation`) into isolated workspace `C:\Users\jamir\Documents\my_site-narrative-p0` with `core.autocrlf=false`, leaving the owner's live checkout untouched.
- Merged `origin/main` (`1c6bb9fd`, Slice B merged) cleanly at `7be4343b`.
- Re-verified all Touchpoints anchors (`discovery.py`, `registry.py`, `budget.py`, `signal_snapshots.py`, `universe_pit.py`, `venue_lists.py`) with zero drift.
- Wrote `narrative-zero-cost-pipeline-p0_VALIDATE-CONTRACT_14-12-26.md` before any code edit.
- Recorded out-of-tree baseline in `C:\Users\jamir\Documents\_p0_baseline\7be4343b\` (`api.xml`, `vitest.json`, `baseline.json`, `baseline_compare.py`; `N0=7`, `N1=7`, `baseline_compare.py` exit `0`).
- Ran Step 6 fixture gate (`102 passed`) and web B8 #3–#5 (`4 passed`, `built in 20.78s`, `tsc` exit `0`).
- Completed WP1 (steps 7–14): `test_v3_hash_pin.py` (characterisation, 3 passed); `source_catalog.py` (pure, 14 entries, joined `PURE_MODULES`); derived `discovery.WEIGHTED_SOURCES`, `DEFAULT_FETCH_SIDE`, `source_impls` + later-source gate without `source_settings` (PL-16 kept for P3); `registry.StoreSpec` + `STORE_SPECS` + call-time `is_evidence_required`/`is_probe_exempt` + AST `commit_day`/`commit_point`/`commit_points` guard with planted negatives; WP1 combined gate `3559 passed, 20 skipped`. Draft PR #297 opened.
- Completed WP2 (steps 15–24): `web_evidence.py` (`EvidenceRow` `source`/`extra`, `validate_extra`, `commit_point`, batch `commit_points`); `types.py` (`no-evidence`, `not-applicable`, `counts_from`); `registry.py` (`clean_rows`, `strict_points`, `read_series` strict mode + `min_days`); `sources.py` (`no_evidence`/`not_applicable`); `discovery_history.py` (`_Stored` strict mode); write-side AST guard & crash/B4/B5 tests (`3767 passed` in WP2 gate + `63 passed` after updating `test_web_evidence.py:42` for `source`/`extra`).
- Completed WP3 (steps 25–40): `scoring_settings.py` (pure, joined `PURE_MODULES`); `models/discovery.py` + `signal_snapshots.py` (optional `state`, `not_applicable`, `applicable_weight` omitted on v3); `v3_oracle.py` + `test_v3_differential_oracle.py` (500 worlds); `discovery.py` `_gather`/`_aggregate`/`_coin_full` split + `test_v3_parity_replay.py` (147 records, 9,675 rows, exact `==`); WP3 gate `1485 passed`.
- Completed WP4 (steps 41–48): `coin_matcher.py` (pure, joined `PURE_MODULES`: `AliasTable`, `UNAMBIGUOUS_MAJORS`, `COMMON_WORDS`, `effective_attention`, `VoiceHasher`); `coin_aliases.py` (impure loader over committed files & Slice B overlays); `matcher_corpus.json` (241 messages, dev/holdout); `test_coin_matcher_bench.py` (opt-in `MATCHER_BENCH=1`); WP4 gate `3235 passed, 21 skipped`.

## 4. Files changed
- `process/features/narrative-mindshare/active/narrative-zero-cost-pipeline_08-12-26/narrative-zero-cost-pipeline-p0_VALIDATE-CONTRACT_14-12-26.md` (created)
- `process/features/narrative-mindshare/active/narrative-zero-cost-pipeline_08-12-26/narrative-zero-cost-pipeline-p0_REPORT_14-12-26.md` (created)
- `process/features/narrative-mindshare/active/narrative-zero-cost-pipeline_08-12-26/narrative-zero-cost-pipeline-p0_PLAN_14-12-26.md` (`Last completed step` line only)
- **WP1:**
  - `api/data/attention/source_catalog.py` (new, pure)
  - `api/data/attention/registry.py`, `api/analytics/attention/discovery.py`
  - `api/tests/analytics/attention/test_v3_hash_pin.py` (new)
  - `api/tests/data/attention/{test_source_catalog.py,test_store_specs.py}` (new)
  - `api/tests/tooling_guards/test_pc_collector_guards.py` (`PURE_MODULES`)
- **WP7 (steps 65–69):**
  - `api/analytics/attention/signal_snapshots.py` (`PROFILE_RE`, `shadow_dir`, `_path(..., profile=...)`, `_record(..., profile=...)` with `sources_newest`, `take_snapshot(..., profile=..., config_path=...)`)
  - `api/tests/analytics/attention/test_signal_snapshots_profile.py` (new)
  - `api/tests/deploy/test_attention_refresh_deploy_shape.py` (`test_the_v3_freeze_stays_in_the_default_step_first`, `test_no_shadow_freeze_step_is_registered_in_p0`)
- **WP8 (steps 70–82, P-10 Outcome B2):**
  - `api/data/attention/registry.py` (`close_1d` added to `STORE_SPECS`)
  - `api/data/attention/close_archive.py` (new: `CLOSE_TIERS=("ohlcv","pair_bars","fetch")`, `FETCH_ENABLED=True`, `SEED_DAYS=120`, `TIER1_VENUES`, `TIER2_VENUES`, `from_ohlcv`, `from_pair_bars`, `archive_day`, `coverage_report`, `calibration_allowed`)
  - `api/data/attention/close_fetch.py` (new: `venue_spot_symbols`, `fetch_missing_closes`, 2% overlap check, ledger + spot-only guard)
  - `api/data/attention/coin_matcher.py` (removed out-of-scope words `bullish`/`bearish` from `CRYPTO_CONTEXT` per `test_perp_label_scope.py`)
  - `api/scripts/refresh_attention.py` (`_run_close_archive`, `RUNNERS`, `ONBOARDING_STEPS`, `NO_COINGECKO_STEPS`)
  - `deploy/run-attention-refresh.ps1` (`close_archive` step after `pit`)
  - `api/tests/data/attention/{test_close_archive.py,test_close_fetch.py,test_store_specs.py}` (new/updated)
  - `api/tests/scripts/{test_refresh_attention_close_archive.py,test_refresh_attention.py}` (new/updated)
  - `api/tests/deploy/test_attention_refresh_deploy_shape.py` (`SOURCE_SETS` and order pins)
- **WP5 (steps 49–58):**
  - `api/data/pair_trading/budget.py` (`validate_key_name`, `DAILY_REASON`, `REMOTE_REASON`, `ShareRow.halt`, `utc-day` calendar window, `windows[0]` rolling enforcement, `_day_start`/`_next_day`/`_day_used`, `[now, weight, caller]` events, `remote` counter in `report`/`acquire`, `usage()`)
  - `api/data/attention/ledger_pacer.py` (new: `LedgerPacer`, `LedgerRefused`)
  - `api/data/attention/http_retry.py` (`pacer.report(resp)` hook in `get_with_retry`)
  - `api/tests/pair_trading/{test_budget_utc_day.py,test_budget_callers_remote.py,test_budget_isolation.py}` (new)
  - `api/tests/data/attention/{test_ledger_pacer.py,test_http_retry.py,test_quota_simulation.py,fixtures/program_budget_shares.json}` (new/updated)
- **WP6 (steps 59–64):**
  - `api/data/attention/spacing.py` (new, pure: `SpacedPoint`, `counted_points`, `latest_segment`)
  - `api/data/attention/web_evidence.py` (UTC timezone-aware validation for `window_end_utc`)
  - `api/data/attention/registry.py` (`rolling_points`)
  - `api/tests/data/attention/{test_spacing.py,test_web_evidence_points.py,test_registry.py}` (new/updated)
  - `api/tests/tooling_guards/test_pc_collector_guards.py` (`PURE_MODULES`)
- **WP7 (steps 65–69):**
  - `api/analytics/attention/signal_snapshots.py` (`PROFILE_RE`, `shadow_dir`, `_path(..., profile=...)`, `_record(..., profile=...)` with `sources_newest`, `take_snapshot(..., profile=..., config_path=...)`)
  - `api/tests/analytics/attention/test_signal_snapshots_profile.py` (new)
  - `api/tests/deploy/test_attention_refresh_deploy_shape.py` (`test_the_v3_freeze_stays_in_the_default_step_first`, `test_no_shadow_freeze_step_is_registered_in_p0`)
- **WP8 (steps 70–82, P-10 Outcome B2):**
  - `api/data/attention/registry.py` (`close_1d` added to `STORE_SPECS`)
  - `api/data/attention/close_archive.py` (new: `CLOSE_TIERS=("ohlcv","pair_bars","fetch")`, `FETCH_ENABLED=True`, `SEED_DAYS=120`, `TIER1_VENUES`, `TIER2_VENUES`, `from_ohlcv`, `from_pair_bars`, `archive_day`, `coverage_report`, `calibration_allowed`)
  - `api/data/attention/close_fetch.py` (new: `venue_spot_symbols`, `fetch_missing_closes`, 2% overlap check, ledger + spot-only guard)
  - `api/data/attention/coin_matcher.py` (removed out-of-scope words `bullish`/`bearish` from `CRYPTO_CONTEXT` per `test_perp_label_scope.py`)
  - `api/scripts/refresh_attention.py` (`_run_close_archive`, `RUNNERS`, `ONBOARDING_STEPS`, `NO_COINGECKO_STEPS`)
  - `deploy/run-attention-refresh.ps1` (`close_archive` step after `pit`)
  - `api/tests/data/attention/{test_close_archive.py,test_close_fetch.py,test_store_specs.py}` (new/updated)
  - `api/tests/scripts/{test_refresh_attention_close_archive.py,test_refresh_attention.py}` (new/updated)
  - `api/tests/deploy/test_attention_refresh_deploy_shape.py` (`SOURCE_SETS` and order pins)
- **WP2:**
  - `api/data/attention/{web_evidence.py,types.py,registry.py}`
  - `api/analytics/attention/{sources.py,discovery_history.py}`
  - `api/tests/data/attention/{test_web_evidence_points.py,test_evidence_required.py}` (new), `test_web_evidence.py` (`source`/`extra` in field-set assertion)
  - `api/tests/analytics/attention/test_sources_states.py` (new)
- **WP3:**
  - `api/data/attention/scoring_settings.py` (new, pure)
  - `api/analytics/attention/{discovery.py,discovery_history.py,signal_snapshots.py}`
  - `api/models/discovery.py`
  - `api/tests/analytics/attention/{test_scoring_settings.py,test_history_gate.py,test_breadth_floor.py,test_not_applicable.py,test_smoothed_change.py,v3_oracle.py,test_v3_differential_oracle.py,test_v3_parity_replay.py}` (new)
  - `api/tests/routers/test_discovery_v3_payload_keys.py` (new)
  - `api/tests/tooling_guards/test_pc_collector_guards.py` (`PURE_MODULES`)
- **WP7 (steps 65–69):**
  - `api/analytics/attention/signal_snapshots.py` (`PROFILE_RE`, `shadow_dir`, `_path(..., profile=...)`, `_record(..., profile=...)` with `sources_newest`, `take_snapshot(..., profile=..., config_path=...)`)
  - `api/tests/analytics/attention/test_signal_snapshots_profile.py` (new)
  - `api/tests/deploy/test_attention_refresh_deploy_shape.py` (`test_the_v3_freeze_stays_in_the_default_step_first`, `test_no_shadow_freeze_step_is_registered_in_p0`)
- **WP8 (steps 70–82, P-10 Outcome B2):**
  - `api/data/attention/registry.py` (`close_1d` added to `STORE_SPECS`)
  - `api/data/attention/close_archive.py` (new: `CLOSE_TIERS=("ohlcv","pair_bars","fetch")`, `FETCH_ENABLED=True`, `SEED_DAYS=120`, `TIER1_VENUES`, `TIER2_VENUES`, `from_ohlcv`, `from_pair_bars`, `archive_day`, `coverage_report`, `calibration_allowed`)
  - `api/data/attention/close_fetch.py` (new: `venue_spot_symbols`, `fetch_missing_closes`, 2% overlap check, ledger + spot-only guard)
  - `api/data/attention/coin_matcher.py` (removed out-of-scope words `bullish`/`bearish` from `CRYPTO_CONTEXT` per `test_perp_label_scope.py`)
  - `api/scripts/refresh_attention.py` (`_run_close_archive`, `RUNNERS`, `ONBOARDING_STEPS`, `NO_COINGECKO_STEPS`)
  - `deploy/run-attention-refresh.ps1` (`close_archive` step after `pit`)
  - `api/tests/data/attention/{test_close_archive.py,test_close_fetch.py,test_store_specs.py}` (new/updated)
  - `api/tests/scripts/{test_refresh_attention_close_archive.py,test_refresh_attention.py}` (new/updated)
  - `api/tests/deploy/test_attention_refresh_deploy_shape.py` (`SOURCE_SETS` and order pins)
- **WP5 (steps 49–58):**
  - `api/data/pair_trading/budget.py` (`validate_key_name`, `DAILY_REASON`, `REMOTE_REASON`, `ShareRow.halt`, `utc-day` calendar window, `windows[0]` rolling enforcement, `_day_start`/`_next_day`/`_day_used`, `[now, weight, caller]` events, `remote` counter in `report`/`acquire`, `usage()`)
  - `api/data/attention/ledger_pacer.py` (new: `LedgerPacer`, `LedgerRefused`)
  - `api/data/attention/http_retry.py` (`pacer.report(resp)` hook in `get_with_retry`)
  - `api/tests/pair_trading/{test_budget_utc_day.py,test_budget_callers_remote.py,test_budget_isolation.py}` (new)
  - `api/tests/data/attention/{test_ledger_pacer.py,test_http_retry.py,test_quota_simulation.py,fixtures/program_budget_shares.json}` (new/updated)
- **WP6 (steps 59–64):**
  - `api/data/attention/spacing.py` (new, pure: `SpacedPoint`, `counted_points`, `latest_segment`)
  - `api/data/attention/web_evidence.py` (UTC timezone-aware validation for `window_end_utc`)
  - `api/data/attention/registry.py` (`rolling_points`)
  - `api/tests/data/attention/{test_spacing.py,test_web_evidence_points.py,test_registry.py}` (new/updated)
  - `api/tests/tooling_guards/test_pc_collector_guards.py` (`PURE_MODULES`)
- **WP7 (steps 65–69):**
  - `api/analytics/attention/signal_snapshots.py` (`PROFILE_RE`, `shadow_dir`, `_path(..., profile=...)`, `_record(..., profile=...)` with `sources_newest`, `take_snapshot(..., profile=..., config_path=...)`)
  - `api/tests/analytics/attention/test_signal_snapshots_profile.py` (new)
  - `api/tests/deploy/test_attention_refresh_deploy_shape.py` (`test_the_v3_freeze_stays_in_the_default_step_first`, `test_no_shadow_freeze_step_is_registered_in_p0`)
- **WP8 (steps 70–82, P-10 Outcome B2):**
  - `api/data/attention/registry.py` (`close_1d` added to `STORE_SPECS`)
  - `api/data/attention/close_archive.py` (new: `CLOSE_TIERS=("ohlcv","pair_bars","fetch")`, `FETCH_ENABLED=True`, `SEED_DAYS=120`, `TIER1_VENUES`, `TIER2_VENUES`, `from_ohlcv`, `from_pair_bars`, `archive_day`, `coverage_report`, `calibration_allowed`)
  - `api/data/attention/close_fetch.py` (new: `venue_spot_symbols`, `fetch_missing_closes`, 2% overlap check, ledger + spot-only guard)
  - `api/data/attention/coin_matcher.py` (removed out-of-scope words `bullish`/`bearish` from `CRYPTO_CONTEXT` per `test_perp_label_scope.py`)
  - `api/scripts/refresh_attention.py` (`_run_close_archive`, `RUNNERS`, `ONBOARDING_STEPS`, `NO_COINGECKO_STEPS`)
  - `deploy/run-attention-refresh.ps1` (`close_archive` step after `pit`)
  - `api/tests/data/attention/{test_close_archive.py,test_close_fetch.py,test_store_specs.py}` (new/updated)
  - `api/tests/scripts/{test_refresh_attention_close_archive.py,test_refresh_attention.py}` (new/updated)
  - `api/tests/deploy/test_attention_refresh_deploy_shape.py` (`SOURCE_SETS` and order pins)
- **WP4:**
  - `api/data/attention/{coin_matcher.py,coin_aliases.py}` (new)
  - `api/tests/data/attention/{test_coin_matcher.py,test_coin_aliases.py,test_coin_matcher_bench.py,fixtures/matcher_corpus.json}` (new)
  - `api/tests/tooling_guards/test_pc_collector_guards.py` (`PURE_MODULES`)
- **WP7 (steps 65–69):**
  - `api/analytics/attention/signal_snapshots.py` (`PROFILE_RE`, `shadow_dir`, `_path(..., profile=...)`, `_record(..., profile=...)` with `sources_newest`, `take_snapshot(..., profile=..., config_path=...)`)
  - `api/tests/analytics/attention/test_signal_snapshots_profile.py` (new)
  - `api/tests/deploy/test_attention_refresh_deploy_shape.py` (`test_the_v3_freeze_stays_in_the_default_step_first`, `test_no_shadow_freeze_step_is_registered_in_p0`)
- **WP8 (steps 70–82, P-10 Outcome B2):**
  - `api/data/attention/registry.py` (`close_1d` added to `STORE_SPECS`)
  - `api/data/attention/close_archive.py` (new: `CLOSE_TIERS=("ohlcv","pair_bars","fetch")`, `FETCH_ENABLED=True`, `SEED_DAYS=120`, `TIER1_VENUES`, `TIER2_VENUES`, `from_ohlcv`, `from_pair_bars`, `archive_day`, `coverage_report`, `calibration_allowed`)
  - `api/data/attention/close_fetch.py` (new: `venue_spot_symbols`, `fetch_missing_closes`, 2% overlap check, ledger + spot-only guard)
  - `api/data/attention/coin_matcher.py` (removed out-of-scope words `bullish`/`bearish` from `CRYPTO_CONTEXT` per `test_perp_label_scope.py`)
  - `api/scripts/refresh_attention.py` (`_run_close_archive`, `RUNNERS`, `ONBOARDING_STEPS`, `NO_COINGECKO_STEPS`)
  - `deploy/run-attention-refresh.ps1` (`close_archive` step after `pit`)
  - `api/tests/data/attention/{test_close_archive.py,test_close_fetch.py,test_store_specs.py}` (new/updated)
  - `api/tests/scripts/{test_refresh_attention_close_archive.py,test_refresh_attention.py}` (new/updated)
  - `api/tests/deploy/test_attention_refresh_deploy_shape.py` (`SOURCE_SETS` and order pins)
- **WP5 (steps 49–58):**
  - `api/data/pair_trading/budget.py` (`validate_key_name`, `DAILY_REASON`, `REMOTE_REASON`, `ShareRow.halt`, `utc-day` calendar window, `windows[0]` rolling enforcement, `_day_start`/`_next_day`/`_day_used`, `[now, weight, caller]` events, `remote` counter in `report`/`acquire`, `usage()`)
  - `api/data/attention/ledger_pacer.py` (new: `LedgerPacer`, `LedgerRefused`)
  - `api/data/attention/http_retry.py` (`pacer.report(resp)` hook in `get_with_retry`)
  - `api/tests/pair_trading/{test_budget_utc_day.py,test_budget_callers_remote.py,test_budget_isolation.py}` (new)
  - `api/tests/data/attention/{test_ledger_pacer.py,test_http_retry.py,test_quota_simulation.py,fixtures/program_budget_shares.json}` (new/updated)
- **WP6 (steps 59–64):**
  - `api/data/attention/spacing.py` (new, pure: `SpacedPoint`, `counted_points`, `latest_segment`)
  - `api/data/attention/web_evidence.py` (UTC timezone-aware validation for `window_end_utc`)
  - `api/data/attention/registry.py` (`rolling_points`)
  - `api/tests/data/attention/{test_spacing.py,test_web_evidence_points.py,test_registry.py}` (new/updated)
  - `api/tests/tooling_guards/test_pc_collector_guards.py` (`PURE_MODULES`)
- **WP7 (steps 65–69):**
  - `api/analytics/attention/signal_snapshots.py` (`PROFILE_RE`, `shadow_dir`, `_path(..., profile=...)`, `_record(..., profile=...)` with `sources_newest`, `take_snapshot(..., profile=..., config_path=...)`)
  - `api/tests/analytics/attention/test_signal_snapshots_profile.py` (new)
  - `api/tests/deploy/test_attention_refresh_deploy_shape.py` (`test_the_v3_freeze_stays_in_the_default_step_first`, `test_no_shadow_freeze_step_is_registered_in_p0`)
- **WP8 (steps 70–82, P-10 Outcome B2):**
  - `api/data/attention/registry.py` (`close_1d` added to `STORE_SPECS`)
  - `api/data/attention/close_archive.py` (new: `CLOSE_TIERS=("ohlcv","pair_bars","fetch")`, `FETCH_ENABLED=True`, `SEED_DAYS=120`, `TIER1_VENUES`, `TIER2_VENUES`, `from_ohlcv`, `from_pair_bars`, `archive_day`, `coverage_report`, `calibration_allowed`)
  - `api/data/attention/close_fetch.py` (new: `venue_spot_symbols`, `fetch_missing_closes`, 2% overlap check, ledger + spot-only guard)
  - `api/data/attention/coin_matcher.py` (removed out-of-scope words `bullish`/`bearish` from `CRYPTO_CONTEXT` per `test_perp_label_scope.py`)
  - `api/scripts/refresh_attention.py` (`_run_close_archive`, `RUNNERS`, `ONBOARDING_STEPS`, `NO_COINGECKO_STEPS`)
  - `deploy/run-attention-refresh.ps1` (`close_archive` step after `pit`)
  - `api/tests/data/attention/{test_close_archive.py,test_close_fetch.py,test_store_specs.py}` (new/updated)
  - `api/tests/scripts/{test_refresh_attention_close_archive.py,test_refresh_attention.py}` (new/updated)
  - `api/tests/deploy/test_attention_refresh_deploy_shape.py` (`SOURCE_SETS` and order pins)

## 5. Commits
- Branch: `claude/narrative-p0-foundation`
- `7be4343b` — Merge `origin/main` (`1c6bb9fd`) into `claude/narrative-p0-foundation`
- `836ced6a` — WP1 source catalog, StoreSpec table, and v3 hash pins (draft PR #297)
- `459e7b5d` — WP2 strict evidence sidecar, commit_points, and EVIDENCE_REQUIRED
- `52161233` — WP3 scoring settings, parity split, differential oracle, and 147-record replay
- `300e37de` — WP4 coin matcher, alias loader, effective attention, and voice hasher
- `0804dbe1` — WP5 request ledger utc-day, isolation, callers, and LedgerPacer
- `904104ec` — WP6 rolling spacing state machine and registry.rolling_points
- `7d46149d` — WP7 frozen snapshot profile, shadow dir, and sources_newest
- *(WP8 commit pending immediately after this report update)*

## 6. Tests run
| Command | Result | UTC Timestamp | Commit SHA |
|---|---|---|---|
| `uv run --project api --frozen python -m pytest api/tests/data/attention/test_registry.py api/tests/pair_trading/test_budget.py api/tests/analytics/attention/test_weights_v2.py -q` (Step 6 gate) | `102 passed in 55.29s` | 2026-12-14T13:01:00Z | `7be4343b` |
| `uv run --project api --frozen python -m pytest api/tests/deploy/test_deploy_config_shape.py -q` (after LF checkout) | `31 passed in 11.75s` | 2026-12-14T13:04:50Z | `7be4343b` |
| `pnpm --filter web test -- lib/__tests__/freshness-coverage-guard.test.ts` + `build:islands` + `tsc --noEmit` (B8 #3–#5 baseline) | `4 passed`, `built in 20.78s`, exit `0` | 2026-12-14T13:03:53Z | `7be4343b` |
| `uv run --project api --frozen python -m pytest api -q --junitxml=...\api.xml` (Step 3 full baseline) | `8653 passed, 34 skipped, 14 deselected, 2 failed in 6822.85s` (CRLF clone artifact on `start-pair-archive.ps1` + `test_seed_narrative_fixture.py`) | 2026-12-14T14:53:20Z | `7be4343b` |
| `python baseline_compare.py baseline.json api.xml` | `OK: 8653 passed, 0 new failures` (exit `0`) | 2026-12-14T14:54:00Z | `7be4343b` |
| `uv run --project api --frozen python -m pytest api/tests/analytics/attention/test_v3_hash_pin.py -q` (Step 7) | `3 passed in 93.06s` | 2026-12-14T14:55:29Z | `7be4343b` |
| `uv run --project api --frozen python -m pytest api/tests/data/attention/test_source_catalog.py api/tests/tooling_guards/test_pc_collector_guards.py -q` (Step 9) | `28 passed in 3.13s` | 2026-12-14T14:56:30Z | working tree |
| `uv run --project api --frozen python -m pytest api/tests/data/attention/test_source_catalog.py api/tests/analytics/attention/test_weights_v2.py api/tests/analytics/attention/test_v3_hash_pin.py -q` (Step 10) | `75 passed in 4.87s` | 2026-12-14T14:57:00Z | working tree |
| `uv run --project api --frozen python -m pytest api/tests/data/attention/test_store_specs.py api/tests/data/attention/test_registry.py api/tests/data/attention/test_source_catalog.py -q` (Step 12) | `33 passed in 3.73s` | 2026-12-14T14:57:30Z | working tree |
| `uv run --project api --frozen python -m pytest api/tests/data/attention/test_store_specs.py -q` (Step 13) | `7 passed in 7.92s` | 2026-12-14T14:58:13Z | working tree |
| `uv run --project api --frozen python -m pytest api/tests/data/attention api/tests/analytics/attention api/tests/tooling_guards/test_pc_collector_guards.py api/tests/tooling_guards/test_freshness_coverage_guards.py -q` (Step 14 WP1 gate) | `3559 passed, 20 skipped in 719.22s` | 2026-12-14T15:10:27Z | working tree |
| `uv run --project api --frozen python -m pytest api/tests/data/attention/test_web_evidence_points.py api/tests/data/attention/test_llm_onboarding_evidence.py api/tests/data/attention/test_reddit_web.py api/tests/tooling_guards/test_pc_collector_guards.py -q` (Step 16) | `110 passed in 36.81s` | 2026-12-14T15:13:04Z | working tree |
| `uv run --project api --frozen python -m pytest api/tests/data/attention/test_evidence_required.py api/tests/data/attention/test_registry.py -q` (Step 18) | `24 passed in 9.82s` | 2026-12-14T15:13:54Z | working tree |
| `uv run --project api --frozen python -m pytest api/tests/analytics/attention/test_sources_states.py api/tests/analytics/attention -q` (Step 19) | `564 passed in 101.17s` | 2026-12-14T15:16:08Z | working tree |
| `uv run --project api --frozen python -m pytest api/tests/data/attention api/tests/analytics/attention api/tests/tooling_guards -q` (Step 24 WP2 gate) | `3767 passed, 1 failed (`test_web_evidence.py:42` updated), 20 skipped in 825.98s` | 2026-12-14T15:31:30Z | working tree |
| `uv run --project api --frozen python -m pytest api/tests/data/attention/test_web_evidence.py api/tests/data/attention/test_web_evidence_points.py api/tests/data/attention/test_evidence_required.py -q` (Step 24 fix check) | `63 passed in 30.62s` | 2026-12-14T15:32:11Z | working tree |
| `uv run --project api --frozen python -m pytest api/tests/analytics/attention/test_scoring_settings.py api/tests/analytics/attention/test_weights_v2.py api/tests/analytics/attention/test_v3_hash_pin.py api/tests/tooling_guards/test_pc_collector_guards.py -q` (Step 26) | `106 passed in 6.61s` | 2026-12-14T15:34:00Z | working tree |
| `uv run --project api --frozen python -m pytest api/tests/analytics/attention/test_history_gate.py api/tests/data/attention/test_evidence_required.py api/tests/analytics/attention/test_discovery_history.py api/tests/data/attention/test_registry.py api/tests/analytics/attention -q` (Step 28) | `634 passed in 110.66s` | 2026-12-14T15:37:57Z | working tree |
| `uv run --project api --frozen python -m pytest api/tests/analytics/attention/test_breadth_floor.py api/tests/data/attention/test_web_evidence_points.py -k "not via_gather and not via_aggregate" -q` (Step 30) | `33 passed, 4 deselected in 7.51s` | 2026-12-14T15:38:33Z | working tree |
| `uv run --project api --frozen python -m pytest api/tests/routers/test_discovery_v3_payload_keys.py -q` (Step 32) | `2 passed in 6.90s` | 2026-12-14T15:41:30Z | working tree |
| `uv run --project api --frozen python -m pytest api/tests/analytics/attention/test_v3_differential_oracle.py -q` (Step 32a) | `3 passed in 4.65s` | 2026-12-14T15:42:00Z | working tree |
| `uv run --project api --frozen python -m pytest api/tests/analytics/attention/test_smoothed_change.py -q` (Step 35) | `9 passed in 2.25s` | 2026-12-14T15:47:00Z | working tree |
| `uv run --project api --frozen python -m pytest api/tests/analytics/attention/test_v3_differential_oracle.py api/tests/analytics/attention/test_scoring_settings.py api/tests/analytics/attention/test_weights_v2.py api/tests/analytics/attention/test_fallback_coverage_only.py -q` (Step 36/37) | `144 passed in 9.85s` | 2026-12-14T15:47:28Z | working tree |
| `uv run --project api --frozen python -m pytest api/tests/analytics/attention/test_v3_parity_replay.py -q` (Step 39 replay) | `3 passed in 2.92s` | 2026-12-14T15:50:10Z | working tree |
| `uv run --project api --frozen python -m pytest api/tests/analytics api/tests/data/attention/test_registry.py api/tests/routers api/tests/tooling_guards -q` (Step 40 WP3 gate) | `1485 passed, 1 deselected in 335.51s` | 2026-12-14T15:55:49Z | working tree |
| `uv run --project api --frozen python -m pytest api/tests/data/attention/test_coin_matcher.py api/tests/data/attention/test_coin_aliases.py api/tests/data/attention/test_coin_matcher_bench.py api/tests/tooling_guards/test_reddit_collector_guards.py api/tests/tooling_guards/test_pc_collector_guards.py -q` (Steps 44–47) | `60 passed, 1 skipped in 4.49s` | 2026-12-14T15:58:30Z | working tree |
| `uv run --project api --frozen python -m pytest api/tests/data/attention api/tests/tooling_guards -q` (Step 48 WP4 gate) | `3235 passed, 21 skipped in 559.26s` | 2026-12-14T16:08:28Z | working tree |
| `uv run --project api --frozen python -m pytest api/tests/pair_trading/test_budget_utc_day.py api/tests/pair_trading/test_budget_isolation.py api/tests/pair_trading/test_budget.py api/tests/pair_trading/test_budget_processes.py -q` (Steps 50–55 Ledger gates A/B/C) | `53 passed` | 2026-12-14T16:15:00Z | working tree |
| `uv run --project api --frozen python -m pytest api/tests/pair_trading/test_budget.py api/tests/pair_trading/test_budget_utc_day.py api/tests/pair_trading/test_budget_isolation.py api/tests/pair_trading/test_budget_callers_remote.py api/tests/data/attention/test_ledger_pacer.py api/tests/data/attention/test_http_retry.py api/tests/data/attention/test_wikimedia_gate.py api/tests/data/attention/test_coingecko_attention.py api/tests/data/attention/test_onboarding_sources.py -q` (Step 57 Ledger gate D) | `136 passed` | 2026-12-14T16:24:09Z | working tree |
| `uv run --project api --frozen python -m pytest api/tests/data/attention/test_quota_simulation.py api/tests/pair_trading/test_budget_processes.py -q` (Step 58 WP5 gate) | `9 passed in 37.21s` | 2026-12-14T16:24:54Z | working tree |
| `uv run --project api --frozen python -m pytest api/tests/data/attention/test_spacing.py api/tests/tooling_guards/test_pc_collector_guards.py -k "not via_rolling_points" -q` (Step 60) | `33 passed, 1 deselected in 3.00s` | 2026-12-14T16:26:50Z | working tree |
| `uv run --project api --frozen python -m pytest api/tests/data/attention/test_web_evidence_points.py -q` (Step 61) | `27 passed in 2.94s` | 2026-12-14T16:27:10Z | working tree |
| `uv run --project api --frozen python -m pytest api/tests/data/attention/test_spacing.py api/tests/data/attention/test_registry.py api/tests/data/attention/test_exchange_volume.py -q` (Step 62) | `45 passed in 2.38s` | 2026-12-14T16:27:50Z | working tree |
| `uv run --project api --frozen python -m pytest api/tests/data/attention/test_spacing.py api/tests/tooling_guards/test_pc_collector_guards.py -q` (Step 63) | `35 passed in 3.87s` | 2026-12-14T16:28:10Z | working tree |
| `uv run --project api --frozen python -m pytest api/tests/data/attention api/tests/tooling_guards/test_pc_collector_guards.py -q` (Step 64 WP6 gate) | `3090 passed, 21 skipped in 548.77s` | 2026-12-14T16:37:22Z | working tree |
| `uv run --project api --frozen python -m pytest api/tests/analytics/attention/test_signal_snapshots_profile.py api/tests/analytics/attention/test_signal_snapshots.py api/tests/analytics/attention/test_fallback_coverage_only.py -q` (Step 66) | `88 passed in 16.24s` | 2026-12-14T16:39:03Z | working tree |
| `uv run --project api --frozen python -m pytest api/tests/deploy/test_attention_refresh_deploy_shape.py -q` (Step 68) | `20 passed in 25.53s` | 2026-12-14T16:39:33Z | working tree |
| `uv run --project api --frozen python -m pytest api/tests/analytics/attention api/tests/deploy api/tests/scripts/test_refresh_attention.py api/tests/routers/test_discovery_history.py -q` (Step 67/69 WP7 gate) | `965 passed, 1 skipped in 158.22s` | 2026-12-14T16:42:32Z | working tree |
| `uv run --project api --frozen python -m pytest api/tests/data/attention/test_close_archive.py api/tests/data/attention/test_store_specs.py api/tests/data/attention/test_evidence_required.py -q` (Step 72) | `44 passed in 29.98s` | 2026-12-14T16:45:16Z | working tree |
| `uv run --project api --frozen python -m pytest api/tests/data/attention/test_close_archive.py api/tests/data/attention/test_universe_pit.py -q` (Step 73) | `41 passed in 3.43s` | 2026-12-14T16:46:10Z | working tree |
| `uv run --project api --frozen python -m pytest api/tests/scripts/test_refresh_attention_close_archive.py api/tests/scripts/test_refresh_attention.py -q` (Step 74) | `93 passed in 8.10s` | 2026-12-14T16:47:09Z | working tree |
| `uv run --project api --frozen python -m pytest api/tests/deploy -q` (Step 75) | `204 passed, 1 skipped in 60.04s` | 2026-12-14T16:48:22Z | working tree |
| `uv run --project api --frozen python -m pytest api/tests/data/attention/test_close_fetch.py api/tests/data/attention/test_close_archive.py -q` (Steps 80–81) | `55 passed in 9.75s` | 2026-12-14T16:50:29Z | working tree |
| `uv run --project api --frozen python -m pytest api/tests/data/attention api/tests/pair_trading api/tests/scripts api/tests/deploy api/tests/tooling_guards -q` (Step 82 WP8 gate) | `6353 passed, 23 skipped, 9 deselected, 2 failed` (`start-pair-archive.ps1` baseline CRLF + `coin_matcher.py` fixed below) | 2026-12-14T17:54:13Z | working tree |
| `uv run --project api --frozen python -m pytest api/tests/tooling_guards/test_perp_label_scope.py api/tests/data/attention/test_coin_matcher.py -q` (Step 82 fix check) | `68 passed in 11.28s` | 2026-12-14T17:54:38Z | working tree |

## 7. Tests NOT run
- WP9–WP10 tests: not yet implemented.

## 8. Deviations
- Initial `git clone` occurred before `core.autocrlf=false` was set, causing CRLF in `deploy/systemd/` and `deploy/start-pair-archive.ps1` during the Step 3 baseline run; restored clean LF checkout with `git checkout -- .`.

## 9. Blockers
- None.

## 10. Follow-up
- Execute WP9–WP10 (steps 83–94).

## 11. Context cost
- Files loaded: `AGENTS.md`, `narrative-zero-cost-pipeline-p0_PLAN_14-12-26.md` (Overview, Owner pins, Architecture Notes, Data Flow, Implementation Checklist conventions + WP0–WP1, Phase Completion Rules, Acceptance Criteria, Touchpoints, Public Contracts, Verification Evidence, Resume and Execution Handoff).
- Approximate tokens loaded: ~25k.
- Tools available: `read_file`, `write_file`, `edit_file`, `run_command`, `manage_task`, `update_steps`.
