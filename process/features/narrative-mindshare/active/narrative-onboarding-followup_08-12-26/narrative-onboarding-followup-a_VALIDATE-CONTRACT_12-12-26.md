# VALIDATE-CONTRACT: narrative-onboarding-followup-a

**Date**: 12-12-26  
**Branch**: `claude/narrative-onboarding-followup-a`  
**Base**: `main` (`ce42f497`)  
**Plan**: `narrative-onboarding-followup-a_PLAN_09-12-26.md` (r8, Gate CONDITIONAL accepted by owner 12-12-26)  
**Risk tier**: RT2  
**PYT**: `uv run --project api --frozen python -m pytest`

## Acceptance Criteria Gate Matrix (AC-A1 to AC-A17)

| AC | Short name | Strategy | Proving test / gate command |
|---|---|---|---|
| AC-A1 | Pass record, a key per branch | Fully-Automated | OT-01: `PYT api/tests/data/attention/test_llm_onboarding_record.py api/tests/data/attention/test_llm_onboarding_run.py api/tests/data/attention/test_llm_onboarding_bot_loop.py -q`<br>OT-02: `PYT api/tests/data/attention/test_llm_onboarding_branch_guard.py -q` |
| AC-A2 | Bot's own log | Fully-Automated | OT-03: `PYT api/tests/data/attention/test_llm_onboarding_log.py api/tests/deploy/test_llm_deploy_shape.py -q` |
| AC-A3 | `/status` explains the day | Fully-Automated | OT-04: `PYT api/tests/data/attention/test_llm_onboarding_status.py api/tests/data/attention/test_llm_onboarding_telegram.py -q` |
| AC-A4 | Digest line | Fully-Automated | OT-05: `PYT api/tests/data/test_telegram_notifier.py -q` |
| AC-A5, AC-A6 | Trends never holds; uses real verdicts | Fully-Automated | OT-06: `PYT api/tests/data/attention/test_llm_onboarding_trends_rule.py api/tests/data/attention/test_llm_onboarding_validate.py api/tests/data/attention/test_llm_onboarding_apply.py api/tests/data/attention/test_llm_onboarding_bot_loop.py -q` |
| AC-A7 | Stuck records come back | Fully-Automated | OT-07: `PYT api/tests/data/attention/test_llm_onboarding_migration.py api/tests/data/attention/test_llm_onboarding_run.py api/tests/data/attention/test_llm_onboarding_store.py -q` |
| AC-A8 | Wikipedia never blocks | Fully-Automated | OT-08: `PYT api/tests/data/attention/test_wikipedia_golden.py api/tests/data/attention/test_onboarding_resolver.py api/tests/data/attention/test_onboarding_sources.py api/tests/data/attention/test_llm_onboarding_validate.py api/tests/scripts/test_refresh_attention.py -q` |
| AC-A9 | Wikimedia polite and honest | Fully-Automated | OT-09: `PYT api/tests/data/attention/test_wikimedia_gate.py api/tests/data/attention/test_wikipedia.py api/tests/data/attention/test_onboarding_sources.py -q` |
| AC-A10 | Venue warning names the venue | Fully-Automated | OT-10: `PYT api/tests/data/attention/test_venue_status.py api/tests/data/test_logbook_and_hardening.py -q` |
| AC-A11 | Own pacing, over IPv4 | Fully-Automated | OT-11: `PYT api/tests/data/test_spot_volume.py api/tests/data/test_logbook_and_hardening.py -q` |
| AC-A12 | Remembered facts, daily retries | Fully-Automated | OT-12: `PYT api/tests/data/test_logbook_and_hardening.py api/tests/data/test_freshness_supervisor.py api/tests/data/test_spot_volume.py -q` |
| AC-A13 | Every venue answer has a class | Fully-Automated | OT-13: `PYT api/tests/data/attention/test_venue_classifier.py api/tests/data/test_spot_volume.py -q` |
| AC-A14 | Today's list, once | Fully-Automated | OT-14: `PYT api/tests/data/attention/test_llm_onboarding_clock.py api/tests/data/attention/test_llm_onboarding_bot_loop.py api/tests/data/attention/test_llm_onboarding_run.py api/tests/data/attention/test_llm_onboarding_settings.py -q` |
| AC-A15 | Live check on owner's PC | Hybrid | OH-01 `live-status-and-log`, OH-02 `first-delivery-after-migration` (post-deploy on owner PC after `mysite-narrative-bot` restart) |
| AC-A16 | Guards, wording review, B8 | Fully-Automated + Agent-Probe | Five SPEC B8 commands verbatim + step 61 grep + OA-02 `llm-module-wording-review` (step 62) |
| AC-A17 | Requeue closes the record | Fully-Automated | OT-15: `PYT api/tests/data/attention/test_llm_onboarding_store.py api/tests/data/attention/test_llm_onboarding_telegram.py -q -k requeue` |

## SPEC B8 Pre-Merge Commands (Verbatim — Step 3 Baseline & Step 64 Final)

1. `uv run --project api --frozen python -m pytest api/tests/data/attention api/tests/analytics/attention api/tests/analytics/narrative api/tests/pair_trading api/tests/data/test_spot_volume.py api/tests/data/test_logbook_and_hardening.py api/tests/data/test_telegram_notifier.py api/tests/data/test_freshness_supervisor.py -q`
2. `uv run --project api --frozen python -m pytest api/tests/tooling_guards/test_freshness_coverage_guards.py api/tests/tooling_guards/test_no_github_data_jobs.py api/tests/deploy/test_deploy_config_shape.py api/tests/deploy/test_deploy_r12_guards_shape.py api/tests/deploy/test_llm_deploy_shape.py -q`
3. `pnpm --filter web test -- lib/__tests__/freshness-coverage-guard.test.ts`
4. `pnpm --filter web build:islands`
5. `pnpm --filter web exec tsc --noEmit`

## Additional Envelope & Merge Gates

- Full API suite once before marking PR ready (budget: 1): `uv run --project api --frozen python -m pytest api/ -q`
- Every new `test_llm_*.py` carries `deny_network`.
- Word-guard rule E14: no `cache.CACHE_ROOT`, `os.replace(`, `.to_parquet(` in `api/data` files; no guarded 3-letter VCS word (any case) in any `llm_*.py` file (comments and docstrings included).
- Owned-files check: every changed file is in Owned; no Forbidden file touched.
- Draft PR opened after WP1 (step 14); marked ready after WP8 gates pass; independent review requested in report heading 9 and stopped at `review` until owner brings findings back; merge only when all step 65 gates are evidenced (non-draft, CI green on head SHA, all plan gates, review findings fixed, no overlapping open PR, mergeable) + verify CI on merge SHA.
