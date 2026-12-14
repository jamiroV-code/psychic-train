# Validate Contract: narrative-zero-cost-pipeline-p0

**Branch:** `claude/narrative-p0-foundation`  
**Base:** `origin/main` `1c6bb9fd` merged cleanly at `7be4343b`  
**Plan:** `narrative-zero-cost-pipeline-p0_PLAN_14-12-26.md` (r4, Gate CONDITIONAL accepted 14-12-26)  

## Package & Step Gates

- **WP0 (Steps 1–6):** Anchor grep gate; branch `claude/narrative-p0-foundation`; out-of-tree baseline (`$env:P0_BASELINE_DIR`) + `baseline_compare.py` exit 0 + `N0` tracked baseline/junit count unchanged; 5 SPEC pre-merge baseline commands; Step 6 fixture gate (`test_registry.py`, `test_budget.py`, `test_weights_v2.py`).
- **WP1 (Steps 7–14):**
  - Step 7: `test_v3_hash_pin.py` (characterisation, green on unchanged tree; joined to every later gate).
  - Step 8–9: `test_source_catalog.py` + `test_pc_collector_guards.py` (`source_catalog.py` in `PURE_MODULES`).
  - Step 10: `discovery.py` derived constants + `test_discovery.py` + `test_v3_hash_pin.py`.
  - Step 11–14: `test_store_specs.py` + `test_pc_collector_guards.py` + `test_freshness_coverage_guards.py` + `test_p0_guards.py` + draft PR opened.
- **WP2 (Steps 15–24):** `test_web_evidence_points.py`, `test_evidence_required.py`, `test_sources_states.py`, `test_registry.py`, `test_discovery_history.py`, plus parity hash pin.
- **WP3 (Steps 25–40):**
  - Steps 25–32a: `test_scoring_settings.py`, `test_history_gate.py`, `test_breadth_floor.py` (`-k "not via_gather and not via_aggregate"`), `test_not_applicable.py` (`-k "not via_gather and not via_aggregate"`), `test_smoothed_change.py`, `test_discovery_v3_payload_keys.py`, `test_v3_differential_oracle.py` (characterisation).
  - Steps 33–40: `_gather` + `_aggregate` + `_coin_full`, `test_v3_parity_replay.py` (147 records, 9,675 rows, 27 sha-pinned), full `test_breadth_floor.py` and `test_not_applicable.py` without deselection.
- **WP4 (Steps 41–48):** `test_coin_matcher.py`, `test_coin_matcher_bench.py`, `test_coin_aliases.py`, `test_reddit_collector_guards.py`, `test_pc_collector_guards.py` (`coin_matcher.py` in `PURE_MODULES`).
- **WP5 (Steps 49–58):** `api/tests/pair_trading/test_budget*.py`, `test_budget_utc_day.py`, `test_budget_callers_remote.py`, `test_budget_isolation.py`, `test_ledger_pacer.py`, `test_http_retry.py`, `test_quota_simulation.py`.
- **WP6 (Steps 59–64):** `test_spacing.py` (`-k "not via_rolling_points"` at step 60; full from step 62), `test_pc_collector_guards.py` (`spacing.py` in `PURE_MODULES`).
- **WP7 (Steps 65–69):** `test_signal_snapshots_profile.py`, `test_signal_snapshots.py`.
- **WP8 (Steps 70–82):** `test_close_archive.py`, `test_close_fetch.py`, `test_refresh_attention_close_archive.py`, `test_attention_refresh_deploy_shape.py`, `test_p0_guards.py` (router/main import guard).
- **WP9 (Steps 83–86):** `test_v3_parity_suite.py`, `test_v3_hash_pin.py`, `test_v3_differential_oracle.py`, `test_v3_parity_replay.py`, `api/tests/tooling_guards -q`, out-of-tree `baseline_compare.py`.
- **WP10 (Steps 87–94):** 5 SPEC pre-merge commands verbatim; `all-context.md` + `all-tests.md` (step 89); single full `PYT api/ -q` before marking PR ready; independent review stop at `review` (step 91); merge gates + merge CI verification (step 92); rollout note (step 93) & owner checks OH-P0-01 to OH-P0-03 (step 94).

## Hard Rules

- `api/data/discovery.json`, `api/data/pair_trading/budget_shares.json`, and all 147 committed frozen records under `api/data/cache/attention/signals/` stay **unchanged**.
- Every new test file calls `deny_network(` in an autouse fixture.
- No `os.replace(` or `.to_parquet(` outside `cache.py`; `cache.cache_root()` only (never `cache.CACHE_ROOT`); no `sqlite3.connect(` or `duckdb.connect(`; no `first_seen` in new modules.
- Every new pure module (`source_catalog.py`, `scoring_settings.py`, `coin_matcher.py`, `spacing.py`) joins `PURE_MODULES` in `test_pc_collector_guards.py`.
