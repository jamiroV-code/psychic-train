---
name: report:step-r-r1-audit
description: "Step R phase R1 build report: audit before every write of provider data, store tables, sub-source rows, corpus, coverage guard, measurements and deviations."
date: 25-12-26
metadata:
  node_type: memory
  type: report
---

# Step R, phase R1: build report

Plan: `step-r-r1-audit_PLAN_22-12-26.md` (Gate: PASS, 24-12-26). Branch `claude/step-r-r1-audit` from `main` `d6892964`. Built by one
session (D-53); a fresh session reviews before the merge.

## What was built

- `api/data/reliability/`: `classes.py` (P10), `contracts.py` (Pandera 0.37.1, one row mask per frame shape, P16), `checks.py` (soft-403,
  unit shift P4/P5, jump P7, shrunk P9, too old P8), `audit.py` (`audit_batch`, `audit_run`, scope of a shift P6, payload once a day P13),
  `status.py` (`data_state()`, P17).
- `supervisor_store.py`: `audit_results` and `dataset_subsources`, additive, `SCHEMA_VERSION` stays 1 (P15); `add_audit_counts`,
  `prune_audit_results` (called beside the event prune), `write_subsources`, `list_subsources`.
- `staging_quarantine.py`: reasons `soft-403` and `unit-shift`.
- `freshness_supervisor.py`: `_call_handler` opens the run and merges the audited sub-sources; `_finish_job` writes them, never raising.
- Wiring at every write in the coverage table: `ccxt_adapter`, `equities_hyperliquid`, `lse_adapter` (`audited_daily`), `equities_prices`,
  `fred_adapter`, `defillama_adapter`, `etf_flows_adapter`, `liqtide_adapter`, `snapshot_chain_growth`.
- `supervisor_adapters.py`: the six partial paths fill `subsources`; a note `audit:<check>` makes a pair fail (P14).
- Tests: `api/tests/data/reliability/` (6 files), corpus `api/tests/fixtures/reliability_incidents/` (8 incidents),
  `api/tests/tooling_guards/test_audit_coverage_guard.py`. `FixtureExchange` in `test_equities_hyperliquid.py`: the high follows the close.
- Documents: D-48 and D-50 recorded word for word in `decisions.md`; `retirement-ledger.md` created (TR-1 shadow mode, TR-2
  `gh_snapshot_sync`, plus the Step C starting rows); `north-star.md`, `current-state.md`, `big-upgrade-map.md`, `MASTER-PLAN.md` P18,
  router row in `all-context.md`.

## Acceptance criteria

| ID | Test |
|---|---|
| A1 | `test_checks.py` (pass and fail per check), `test_audit.py` contract cases |
| A2 | `test_audit.py::test_unit_shift_on_price_level_is_shadow_then_quarantine_in_enforce`, `::test_whole_history_in_another_unit_is_seen` |
| A3 | `test_audit.py::test_normal_market_data_passes`, `::test_rrp_quarter_end_peak_passes_the_audit`, `test_checks.py::test_jump_quiet_coin_...` |
| A4 | `test_audit.py::test_shift_on_one_of_three_...`, `::test_shift_on_every_judged_ticker_...`, `::test_one_ticker_on_four_timeframes_...` |
| A5 | `test_checks.py::test_weekly_bar_on_friday_...`, `test_audit.py::test_weekend_alt_bars_...`, `::test_lse_on_sunday_and_weekly_fred_...` |
| A6 | `test_audit_paths.py::test_turned_off_dataset_gives_no_fault_no_breaker_and_no_audit_row` |
| A7 | `test_audit_paths.py::test_refused_batch_leaves_the_cache_byte_identical`, `test_store_audit.py::test_refusals_keep_one_payload_a_day_across_runs` |
| A8 | `test_supervisor_store.py` (11 tables, version 1), `test_store_audit.py::test_version_1_file_gains_both_tables_...`, opener guards in `test_freshness_coverage_guards.py` |
| A9 | `test_audit.py::test_audit_of_1000_bars_against_1000_stored_is_fast` |
| A10 | `test_incident_corpus.py` |
| A11 | `git diff --name-only origin/main -- api/data/attention` is empty; no test calls a provider (fakes only) |
| A12 | `test_audit_paths.py` six partial paths, targeted run; `test_store_audit.py::test_targeted_run_...`, `::test_audit_reason_survives_...` |
| A13 | `test_audit_paths.py::test_a_tail_ending_in_a_forming_bar_is_written_byte_identical` |
| A14 | `test_audit.py::test_one_malformed_bar_not_the_newest_...`, `::test_two_rows_with_one_time_...`, `::test_feed_that_overwrites_its_file_...` |
| A15 | `test_audit_paths.py::test_refused_batch_with_an_empty_cache_...`, `::test_refused_batch_with_an_explicit_since_...` |
| A16 | `test_audit.py::test_forty_re_reads_of_one_jump_count_once`, `::test_six_refusals_of_one_bar_make_one_row_with_six_hits` |
| A17 | `test_audit_coverage_guard.py` (includes the planted new dataset and new writer) |
| A18 | `test_audit.py::test_internal_error_...`, `::test_failing_store_...`, `test_audit_paths.py::test_handler_exception_passes_on_...` |
| A19 | `test_audit.py::test_refused_newest_bars_leave_a_stale_last_bar_stuck`, `::test_one_refused_forming_bar_is_not_stuck`, `test_audit_feeds.py::test_fred_refused_newest_value_...` |
| A20 | `test_audit_feeds.py::test_lse_row_without_volume_old_...`, `::test_lse_newest_row_without_volume_...` |

## Measurements (owner's PC, Windows, Python 3.12)

- `audit_batch`, 1,000 bars against 1,000 stored (500 new closed 1h bars): best of 20 **4.1 ms** (target 10 ms). The first version took
  48 ms because the jump check computed one median per new bar; it is now one vectorised pass over an hourly grid. A comparison of the
  old and new jump function on 400 random series (gaps, quiet hours, NaN values) gave 0 differences.
- Pandera import: about 0.65 to 0.75 s and about +15 MB resident memory, below the fallback limits of 2 s and 50 MB (P16).

## Deviations from the plan

- The checklist asks for one commit per step, each with its failing test first. The build session crashed once; the work is in four
  commits, and most tests were written after the code. Every new test was run against the built code; see "Planted mistakes" below.
- A one-value feed without explicit `series_classes` now finds its class by its sub-source id (`audit.py`); found by the corpus incident
  `fred-unit-change`. The FRED and DefiLlama write sites already passed the class explicitly.
- `retirement-ledger.md` is created here, because R1 adds the first temporary item (TR-1). Step Q E-1's PR 1, which planned to create it,
  adds its rows instead.

## Planted mistakes (each must fail the new tests; `api/tests/data/reliability`, 101 tests)

| Planted mistake | Result |
|---|---|
| `contract` moved to `shadow` (nothing refused) | 16 fail |
| jump MAD taken over the hours without a trade too | 2 fail |
| `ccxt_adapter` writes a refused batch | 3 fail |
| bars up to a day in the future accepted | 1 fail |
| a new dataset neither audited nor exempt; a write site without its audit; a new module calling a write function | the guard's own test catches each |

## Test runs (owner's PC, after the last code change)

- `api/tests/data/reliability`: 101 passed. `api/tests/tooling_guards`: 287 passed. The six gate files of the Validate Contract: passed.
- Full api suite: 10,619 passed, 35 skipped, 5 failed. The five do not touch R1 code and fail for this PC: `test_p1a_dataset_specs::test_creator_pause_cascade_still_holds` and
  `test_register_attention_voices_tasks_shape` (also alone; local toggle state and Windows time format), `test_api_process_smoke`,
  `test_textlog::test_two_processes_lose_no_line` and `test_browser_host::test_machine_lock_...` (processes and the machine browser
  lock, which the live site holds). CI on the exact head decides.

## Review (D-53), round 1 on `81311c94`: CHANGES REQUESTED, both repaired

1. Equities sub-source rows said `unavailable` with the handler's reason even when bars were stored, and hid `audit:<check>`.
   Repair: a failed ticker is `warning` while it has stored bars (`_ticker_has_bars`); in `merge_subsources` an audited row with an
   `audit:` reason replaces a handler row that was not audited.
2. Several wired write paths had no test through their own adapter. Added `test_audit_wiring.py`: DefiLlama challenge page, ETF flows
   refusal, LiqTide malformed latest, on-chain `_merge` refusal, DXY newest bar, Hyperliquid equities (whole batch refused, one malformed
   bar with its stored row kept, P14 on 15m). Each fake writer raises if a refused batch reaches it.

CI on `81311c94`: all five checks green (api 1/2, api 2/2, web, CodeQL, Analyze).

## Open after the merge

- Live check on the PC, read only, 1 h and 24 h after the merge (plan, Verification Evidence).
- Moving `unit-shift`, `jump` and `shrunk` to `enforce`, each in its own PR (TR-1).
