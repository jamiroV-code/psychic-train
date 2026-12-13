# PVL iteration 001 report: narrative-onboarding-followup-a (slice A)

**Date**: 09-12-26
**Cycle**: 1 (outer PVL)
**Plan**: `narrative-onboarding-followup-a_PLAN_09-12-26.md`, r3 in, r4 out (471 lines; strict plan check 0 failures, 0 warnings)
**Validators**: two independent `vc-validate-agent` runs on sonnet (owner's choice on 09-12-26 at 02:55 UTC): Validator A (depth on WP1 to WP3) and Validator B (depth on WP4 to WP7). Both read-only, no sub-agents, no network.
**Verdicts**: A: REVISE (1 FAIL, 22 CONCERN). B: BLOCKED (4 FAIL, 16 CONCERN). Merged and re-checked against the code at 8b406b9 by the orchestrator: 35 items (5 FAIL, 30 CONCERN). No item needed an owner decision.

## Gaps found (merged; full text in the cycle-1 merge file, summarised here)

| Id | Severity | Area | Gap | Fix applied |
|---|---|---|---|---|
| M1 | FAIL | WP2 step 21 | OD-A7 read literally sends a 23:30 card at night and breaks `test_quiet_hours_queue_until_delivery_time` | Delivery window 23:00 to 08:00 Brussels; existing test kept unchanged; SG-11, D11 |
| M2 | FAIL | WP7 steps 56-57 | `test_pass_writes_every_venue_then_skips_coins_already_current` contradicts day-scoped fact memory and was in no rewrite list | Rewritten in place, same name, equally strict; counts dict keeps five keys; SG-12 |
| M3 | FAIL | WP6 steps 49-50 | Text-only classifier cannot see Kraken rate-limit strings or Binance -1121 (SPEC B4) | Fetcher-to-reason contract with a closed vocabulary; payload tests through the fetchers; SG-13 |
| M4 | FAIL | WP8 step 61 | Grep gate printed docstring hits at baseline | Guard's own import-anchored patterns; prints nothing at 8b406b9 |
| M5 | FAIL | WP1 steps 6, 12, 13 | Registry cross-check and ledger outcomes could not pass in WP1 | Each key declared in the step that first uses it |
| M6 to M12 | CONCERN | WP1, WP2 | Guard terms, result paths for `eligible`, `deliver` and the sweep, exact B3 names, `bot_day.json` legacy read, retry base, `ledger_not_ready` writer | Defined in steps 6-22 and Public Contracts |
| M13 | CONCERN (high) | WP2, rollout | The 15-minute PC sync never restarts the bot; new keys in the committed settings file would switch the old bot off | New keys optional with code defaults, JSON unchanged; rollout note (restart the bot once) in step 66, Handoff, R-11 |
| M14 to M22a | CONCERN | WP3 and others | Pause and mode off, cohort rule, apply-time Trends re-check, `select` inputs, legacy test helper, sweep stubs, `reason` kept, guard literals, missing test name | Steps 10, 20, 24-33; Public Contracts; Risks |
| M22b to M30 | CONCERN | WP4 to WP7 | Digest tests, `-k` gates, venue-wide rule and no supervisor edit, cold-run time and stop event residual, Kraken mock handler, DefiLlama rows, opt-in Retry-After, gate contract and cap owner, `wiki_verdict` compatibility and fetch state | Steps 35-59; Verification Evidence; Blast Radius; R-13 |
| M32 to M35 | CONCERN | Cross-cutting | Stale facts (Overview count, OD and SG ranges, `_status` precedent, record path, R-4), step 30 wording, `Task_Files` index, allowlist test | Corrected |

## Fixes applied versus backlogged
All 35 applied in two sequential plan-agent passes (bot side, then venue and Wikipedia side). Nothing backlogged. One residual named in the plan: the venue job cannot be stopped mid-run (no stop event in `JobContext`), R-13.

## Verdict for this cycle
REVISE, fixes applied. Next: PVL cycle 2, both validators, closure of M1 to M35 and a regression scan of the changed sections.
