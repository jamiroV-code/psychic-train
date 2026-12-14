# VALIDATE-CONTRACT: narrative-onboarding-followup-b

**Date**: 14-12-26  
**Branch**: `claude/narrative-onboarding-followup-b`  
**Base**: `main` (`5d4b4b7e`, merged into branch at `5eeb0c4f`)  
**Plan**: `narrative-onboarding-followup-b_PLAN_13-12-26.md` (r6, Gate CONDITIONAL accepted by owner 13-12-26)  
**Risk tier**: RT3  
**PYT**: `uv run --project api --frozen python -m pytest`

## Acceptance Criteria Gate Matrix (AC-B1 to AC-B18)

| AC | Short name | Strategy | Proving test / gate command |
|---|---|---|---|
| AC-B1 | Rolling probation and GV-1..GV-7 | Fully-Automated | OT-16: `PYT api/tests/data/attention/test_coin_ledger_golden.py api/tests/data/attention/test_coin_ledger.py api/tests/data/attention/test_onboarding_settings.py -q` |
| AC-B2 | Exit with history | Fully-Automated | OT-16 + OT-24 (`test_universe_pit.py`, `test_refresh_attention.py`) |
| AC-B3 | Inactive coins stop collecting, one digest line | Fully-Automated | OT-18 (`test_collector.py`) + OT-27 (`test_telegram_notifier.py`, `test_llm_onboarding_gates.py`) |
| AC-B4 | Pair identity overlay reaches the collector | Fully-Automated | OT-17 (`test_identity_overlay.py`, `test_identity.py`) + OT-18 (`test_collector.py`) |
| AC-B5 | Markets by the reviewed rules | Fully-Automated | OT-19: `PYT api/tests/data/attention/test_enrichment_probe.py api/tests/pair_trading/test_identity_probe.py -q` |
| AC-B6 | Unknown class goes to Telegram | Fully-Automated | OT-22 (`test_llm_onboarding_buttons.py`, `test_llm_onboarding_telegram.py`) + OT-31 (`test_coin_class.py`) |
| AC-B7 | One complete card | Fully-Automated + Agent-Probe | OT-20 (`test_llm_onboarding_card.py`, `test_llm_onboarding_telegram.py`) + OA-01 `d2-wording-review` |
| AC-B8 | Approve All is one step | Fully-Automated | OT-21: `PYT api/tests/data/attention/test_llm_onboarding_approve_all.py api/tests/data/attention/test_llm_onboarding_apply.py api/tests/data/attention/test_llm_onboarding_files.py -q` |
| AC-B9 | The other buttons | Fully-Automated | OT-22: `PYT api/tests/data/attention/test_llm_onboarding_buttons.py api/tests/data/attention/test_llm_onboarding_telegram.py -q` |
| AC-B10 | Backlog cards | Fully-Automated | OT-28: `PYT api/tests/data/attention/test_llm_onboarding_backlog.py api/tests/data/attention/test_llm_onboarding_branch_guard.py api/tests/data/attention/test_llm_onboarding_record.py -q` |
| AC-B11 | Three tradeability venues | Fully-Automated | OT-23: `PYT api/tests/data/attention/test_venue_lists.py api/tests/data/attention/test_tradeable_markets.py api/tests/analytics/attention/test_universe_classes.py -q` |
| AC-B12 | Work while watching | Fully-Automated | OT-29 (`test_enrichment_probe.py`, `test_coingecko_attention.py`, `test_refresh_attention.py`) + `test_attention_refresh_deploy_shape.py` |
| AC-B13 | Point-in-time record | Fully-Automated | OT-24: `PYT api/tests/data/attention/test_universe_pit.py api/tests/scripts/test_refresh_attention.py -q` |
| AC-B14 | Gate report | Fully-Automated | OT-26: `PYT api/tests/data/attention/test_llm_onboarding_gates.py api/tests/data/attention/test_llm_onboarding_status.py -q` |
| AC-B15 | Enforce parity ("not proven non-tradeable", OB-2) | Fully-Automated | OT-25: `PYT api/tests/pair_trading/test_universe_parity.py api/tests/analytics/attention/test_universe_classes.py -q` |
| AC-B16 | Approved-files contract | Fully-Automated | OT-30 (`test_llm_onboarding_files.py`) + guard suites |
| AC-B17 | Live end to end and Demo key | Hybrid | OH-03 `live-approve-all`, OH-04 `live-gate-report`, OH-05 `demo-key-plumbing` (step 64 on owner PC) |
| AC-B18 | Guards and pre-merge commands | Fully-Automated + Agent-Probe | Five SPEC B8 commands verbatim + step 58 pattern checks + OA-02 `llm-module-wording-review` |

## SPEC B8 Pre-Merge Commands (Verbatim — Step 3 Baseline & Step 61 Final)

1. `uv run --project api --frozen python -m pytest api/tests/data/attention api/tests/analytics/attention api/tests/analytics/narrative api/tests/pair_trading api/tests/scripts api/tests/data/test_telegram_notifier.py -q`
2. `uv run --project api --frozen python -m pytest api/tests/tooling_guards/test_freshness_coverage_guards.py api/tests/tooling_guards/test_no_github_data_jobs.py api/tests/deploy/test_deploy_config_shape.py api/tests/deploy/test_deploy_r12_guards_shape.py api/tests/deploy/test_llm_deploy_shape.py -q`
3. `pnpm --filter web test -- lib/__tests__/freshness-coverage-guard.test.ts`
4. `pnpm --filter web build:islands`
5. `pnpm --filter web exec tsc --noEmit`

## Additional Envelope & Merge Gates

- Full API suite once before marking PR ready (budget: 1): `uv run --project api --frozen python -m pytest api/ -q`
- Every new `test_llm_*.py` carries `deny_network(`.
- Word-guard rule: no `cache.CACHE_ROOT`, `os.replace(`, `.to_parquet(`, `Path(__file__).resolve().parents[` in new `api/data` / `api/analytics` files; no guarded 3-letter VCS word (any case) or `subprocess`/`os.system(` in any `llm_*.py` file.
- `PAIR_TRADING_COINGECKO_DEMO_KEY` is never logged, written to any record/card, or leaked outside `enrichment`.
- Draft PR opened after WP1 (step 14); marked ready after WP7 gates pass; stop at `review` for step 61 independent review; merge only after all step 62 gates are evidenced + verify CI on merge SHA.
