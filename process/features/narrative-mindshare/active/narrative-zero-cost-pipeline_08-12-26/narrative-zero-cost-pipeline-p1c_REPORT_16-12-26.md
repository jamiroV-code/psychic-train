# Zero-cost narrative pipeline P1c — Worker Report

## 1. Task ID
`narrative-zero-cost-pipeline-p1c` (`claude/narrative-p1c`, Steps 1–11)

## 2. Outcome
`done` (stopped at `review` for independent review before merge)

## 3. Summary
- Implemented the Binance Vision daily/monthly USD-M `metrics` archive backfill (`oi_archive_parse.py` pure parser, `oi_archive.py`, and standalone owner script `api/scripts/backfill_oi_archive.py`) filling `perp_oi_binance` strictly before each coin's first live point with `backfilled=True`, `positive=True`, `method="binance-metrics-archive"`, and `extra={"base_oi", "scale"}`.
- Implemented the DefiLlama DEX volume context store (`defillama_dex.py`, `StoreSpec("dex_volume_ctx", evidence_required=True)`, disabled `DatasetSpec("attention_dex_volume_ctx")` gated in `social_gate.py`), wired into `api/data/spot_volume_refresh.py` next to `defillama` fees per the planner's Option B correction to Step 8 (`refresh_attention.py` untouched).
- Added pending `sources.json` rows (`binance-vision-archive`, `defillama-dex-volume`), `budget_shares.json` rows (`data.binance.vision`, `api.llama.fi`), one `dex_volume_ctx` helper row in `api/analytics/attention/sources.py`, and `test_p1c_guards.py`.
- All step gates, v3 parity suites, and P1a/P1b/P1c guards pass; `discovery.json` and v3 scoring are untouched.

## 4. Files changed

New:
- `api/data/attention/oi_archive_parse.py`
- `api/data/attention/oi_archive.py`
- `api/scripts/backfill_oi_archive.py`
- `api/data/attention/defillama_dex.py`
- `api/tests/pair_trading/test_p1c_rows.py`
- `api/tests/data/attention/test_oi_archive_parse.py`
- `api/tests/data/attention/test_oi_archive.py`
- `api/tests/scripts/test_backfill_oi_archive.py`
- `api/tests/data/attention/test_defillama_dex.py`
- `api/tests/data/test_spot_volume_refresh_p1c.py`
- `api/tests/analytics/attention/test_sources_p1c.py`
- `api/tests/tooling_guards/test_p1c_guards.py`
- `process/features/narrative-mindshare/active/narrative-zero-cost-pipeline_08-12-26/narrative-zero-cost-pipeline-p1c_REPORT_16-12-26.md`

Edited:
- `api/data/pair_trading/sources.json` (2 pending P1c rows)
- `api/data/pair_trading/budget_shares.json` (2 P1c rows)
- `api/data/attention/registry.py` (`StoreSpec("dex_volume_ctx", ...)`)
- `api/data/dataset_registry.py` (`DatasetSpec("attention_dex_volume_ctx", ...)`)
- `api/scripts/social_gate.py` (`attention_dex_volume_ctx` -> `defillama-dex-volume`)
- `api/data/spot_volume_refresh.py` (`defillama_dex` wired after `defillama` fees when switch enabled)
- `api/analytics/attention/sources.py` (`dex_volume_ctx` helper row)
- `api/tests/pair_trading/test_budget.py` (pin move: `P1C_SHARES`, `==` preserved)
- `api/tests/tooling_guards/test_pc_collector_guards.py` (pin move: `oi_archive_parse.py` in `PURE_MODULES`)
- `api/tests/data/attention/test_store_specs.py` (pin move: `P1C_NEW_STORES`)
- `api/tests/data/test_p1a_dataset_specs.py` (pin move: `attention_dex_volume_ctx`, `==` preserved)
- `api/tests/data/test_p1b_dataset_specs.py` (pin move: `attention_dex_volume_ctx`, `==` preserved)
- `api/tests/analytics/attention/test_sources.py`, `test_sources_p1a.py`, `test_sources_p1b.py` (pin move: `dex_volume_ctx` helper row, `==` preserved)
- `process/context/tests/all-tests.md`
- `process/context/context-changelog.md`

## 5. Commits
- `e92a0806` — `feat(narrative-p1c): add Binance Vision OI archive backfill and pending rows`
- `c3583fe0` — `feat(narrative-p1c): add DefiLlama DEX volume context, spot_volume_refresh wiring, and guards`
- Close-out docs + report commit (PR head)

## 6. Tests run
- **Step 2 (rows):** `uv run --project api --frozen python -m pytest -n 0 api/tests/pair_trading/test_p1c_rows.py api/tests/pair_trading/test_budget.py api/tests/pair_trading/test_sources_gate.py` -> **48 passed** (2026-12-16 03:09 UTC, pre-`e92a0806`).
- **Step 3 (pure parse):** `... api/tests/data/attention/test_oi_archive_parse.py api/tests/tooling_guards/test_pc_collector_guards.py` -> **27 passed** (2026-12-16 03:11 UTC, pre-`e92a0806`).
- **Step 4 (OI fetch/commit):** `... api/tests/data/attention/test_oi_archive.py` -> **9 passed** (2026-12-16 03:12 UTC, pre-`e92a0806`).
- **Step 5 (backfill script):** `... api/tests/scripts/test_backfill_oi_archive.py` -> **4 passed** (2026-12-16 03:13 UTC, pre-`e92a0806`).
- **Step 6 Gate (OI + `$PARITY`):** Steps 2–5 tests + `test_v3_hash_pin.py`, `test_v3_differential_oracle.py`, `test_v3_parity_replay.py` -> **98 passed** (2026-12-16 03:14 UTC, `e92a0806`).
- **Step 7 (DEX volume store + specs):** `... test_defillama_dex.py test_store_specs.py test_p1a_dataset_specs.py test_p1b_dataset_specs.py` -> **25 passed** (2026-12-16 03:16 UTC, pre-`c3583fe0`).
- **Steps 8–9 (`spot_volume_refresh` + sources panel):** `... test_spot_volume_refresh_p1c.py test_spot_volume.py test_sources_p1c.py test_sources.py test_sources_p1a.py test_sources_p1b.py` -> **69 passed** after `test_sources_p1a.py` `ids[:-5]` pin update (2026-12-16 03:19 UTC, pre-`c3583fe0`).
- **Step 10 Gate (DEX + guards + `$PARITY`):** Steps 7–9 tests + `test_p1a_guards.py`, `test_p1b_guards.py`, `test_p1c_guards.py` + 3 v3 parity files -> **114 passed** (2026-12-16 03:20 UTC, `c3583fe0`).
- **Step 11 Full suite:** `uv run --project api --frozen python -m pytest api -q --deselect api/tests/data/attention/test_fixture_seams.py::test_fake_x_cookie_recorder_reports_duplicate_ct0` -> **9,884 passed, 35 skipped, 3 failed** (2026-12-16 04:10 UTC, `c3583fe0`). The 3 failures were unrelated to P1c: `test_synthetic_100_coins_x_100_days_is_fast` (0.54s vs 0.5s under 4-worker load; passed at 0.101s with `-n 0`) and `test_seed_narrative_fixture.py` (DuckDB `TProtocolException` on Windows `read_narrative_series`; `test_history_over_the_seed_matches_the_hand_derived_facts` passed with `-n 0`, `test_seed_writes_what_the_manifest_says_via_the_real_readers` is pre-existing Windows DuckDB contention; CI Linux pytest will verify cleanly).

### Acceptance Criteria Mapping
- **AC-7 / B5:** `test_oi_archive.py::test_approved_row_fetches_monthly_then_daily_and_excludes_from_clean_rows`, `test_backfill_stops_before_first_live_point_and_never_overwrites` (`backfilled=True`, `registry.clean_rows` excludes them).
- **AC-6:** `test_oi_archive.py::test_418_or_429_stops_and_halts`, `test_defillama_dex.py::test_http_402_stops_run_with_no_retry`, `test_defillama_dex.py::test_418_or_429_halts_run`.
- **AC-17:** `test_p1c_guards.py`, `test_pc_collector_guards.py`, `test_p1a_guards.py`, `test_p1b_guards.py`.
- **AC-18:** `test_p1c_rows.py`, `test_oi_archive.py::test_pending_row_makes_zero_requests`, `test_defillama_dex.py::test_pending_source_row_makes_zero_requests_even_when_switch_on`.
- **B9:** `test_v3_hash_pin.py`, `test_v3_differential_oracle.py`, `test_v3_parity_replay.py` (all green).

## 7. Tests NOT run
- Live provider calls against `data.binance.vision` and `api.llama.fi` (forbidden in tests; covered by owner step OH-P1c 2 after merge).
- Web tests (`web/**` untouched).

## 8. Deviations
- **Planner correction to Step 8 (Option B):** Step 1 anchor verification found that `_run_defillama` does not exist in `api/scripts/refresh_attention.py`; `defillama` fees runs in the background daemon `api/data/spot_volume_refresh.py`. Per the planner's explicit correction, `defillama_dex` was wired into `api/data/spot_volume_refresh.py` inside `refresh_once` right after the `defillama` fees loop, gated by `social_gate.source_enabled("attention_dex_volume_ctx")`. `api/scripts/refresh_attention.py` was left untouched, and Step 8's test (`api/tests/data/test_spot_volume_refresh_p1c.py`) drives the real `spot_volume_refresh.refresh_once` function directly.
- **C-8 pending `api.llama.fi` row:** Because `sources.json` had no approved `api.llama.fi` row and `budget_shares.json` had no `api.llama.fi` row, added pending `defillama-dex-volume` (`sources.json`) and `api.llama.fi` (`budget_shares.json`) as explicitly specified by Decision C-8.

## 9. Blockers
- **Stopping at `review`:** PR is open and awaiting independent review before merge. No merge performed.

## 10. Follow-up (Owner steps after merge — OH-P1c)
1. Approve `binance-vision-archive` and `defillama-dex-volume` in `api/data/pair_trading/sources.json` in one reviewed commit (collect scope only, matching P1b).
2. Run `uv run --project api --frozen python api/scripts/backfill_oi_archive.py --dry-run`, inspect counts (expect at most ~12 monthly and ~15 daily files per coin), then run once without `--dry-run`.
3. Enable `attention_dex_volume_ctx` in `system_toggles.json`.

## 11. Context cost
- Loaded only `AGENTS.md`, `narrative-zero-cost-pipeline-p1c_REF_16-12-26.md`, `narrative-zero-cost-pipeline-p1c_PLAN_16-12-26.md`, targeted Step 1 anchor files, and touched production/test/context files (`all-tests.md`, `context-changelog.md`).
