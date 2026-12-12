# PVL iteration 003 report: narrative-onboarding-followup-a (slice A)

**Date**: 09-12-26
**Cycle**: 3 (outer PVL)
**Plan**: `narrative-onboarding-followup-a_PLAN_09-12-26.md`, r5 in, r6 out (482 lines; strict plan check 0 failures, 0 warnings)
**Validators**: the same two independent `vc-validate-agent` runs on sonnet (owner's choice on 09-12-26 at 02:55 UTC): Validator A3 (bot side) and Validator B3 (venue and Wikipedia side). Both read-only, no sub-agents, no network.
**Closure of cycle 2**: A3 closed 10 and left 2 partial (C6, C8); B3 closed 11 and left 1 partial (C12). The partial items are covered by E1, E4, E5, E6 and E7 below.
**Verdicts**: A3: REVISE (2 FAIL, 4 CONCERN). B3: BLOCKED (3 FAIL, 7 CONCERN; it confirmed the orchestrator's O1). Merged and re-checked against the code at 8b406b9 by the orchestrator: 15 items (5 FAIL, 10 CONCERN); one validator note dropped (a `cache.py` line number that was in fact right). No item needed an owner decision: E1 and E10 follow the SPEC text literally, and E11 is an addition that OD-A11 allows.

## Gaps found (merged; full text in the cycle-3 merge file, summarised here)

| Id | Severity | Area | Gap | Fix applied |
|---|---|---|---|---|
| E1 (O1) | FAIL | WP7 steps 58, 59 (AC-A12, AC-A10) | The venue result order made `network_error` unreachable, hid no-report failures as `no_venue_data`, gave `warning` where AC-A12 says a venue where every coin fails is unavailable, and left the count out of the venue-wide reason | Five-branch order: nothing succeeded gives `unavailable`/`network_error` as today; a venue-wide failure gives `unavailable` with `skip_breaker=True` (usual back-off, and one venue never opens the breaker that would stop the healthy ones); coin-level gives `warning` with the next daily slot; then `no_venue_data`; then `current`. Counts in every reason; `partial_venue_failure` removed; step 58 tests renamed and added, including a supervisor back-off test |
| E2 | FAIL | WP7 steps 56 to 59 | The step 57 gate ran adapter tests that only pass after step 59; two places claimed to write the status file | Adapter tests moved to step 58; the adapter is the one status writer; a failed status or facts write never changes the result |
| E3 | FAIL | WP4 steps 38 to 40 | The real Wikimedia gate breaks `test_first_429_stops_following_network_sources` (script tests have no `Pacer(0)` fixture) | Unconditional autouse `Pacer(0)` fixture in `test_refresh_attention.py`; that test named as kept unchanged; `wikipedia.GATE` keeps the installed gate so a test can check it |
| E4 | FAIL | WP1 steps 10, 11 | The `eligible` stub in `test_heartbeat_advances_during_multi_coin_pass` breaks; the `run_daily` stub lacked fields | Stub rewritten in place and the file added to the step 10 gate; the `:112` stub returns `PassResult(ran=True)` |
| E5 | FAIL | WP1 steps 5, 6, 9, 10 | The STUCK_KEYS test could not pass at the step 6 gate | Test moved to step 9; STUCK_KEYS defined in step 10 |
| E6 to E9 | CONCERN | Bot side | Delivery keys had no mechanism and `deliver:retry` could not be detected; nothing told `run_daily` the ledger was not ready; a test wording contradiction; Data Flow wording | `res.delivery` plus `K.COIN_DELIVERY`, `deliver:retry` dropped, SG-15; keyword `ledger_not_ready=False` set only by the bot's clock; wording fixed |
| E10 to E15 | CONCERN | Venue and Wikipedia side | Kraken rate limit stopped at once against B4's "back-off within the run, then venue stopped"; a timing-out venue could hold a job thread for over an hour; two tests could not be seen red; guards match comments too; the log key filter was not idempotent | One Kraken back-off and retry before the stop (SG-8); a venue stops after 3 consecutive network or server failures; red checks named; one wording rule in Architecture Notes; filter attached only when absent |

## Fixes applied versus backlogged
All 15 applied in one plan-agent pass, with the edit tool only. Nothing backlogged. The orchestrator then changed one count outside the pass's sections ("SG-1 to SG-14" became "SG-1 to SG-15" in Goals and Scope).

## Orchestrator check after the fix pass
- Strict plan check: 0 failures, 0 warnings. Step 61 gate grep at 8b406b9: prints nothing (exit 1).
- Step 59 (five branches, `skip_breaker`, no-report rule) and step 58 (renamed and new tests, moved adapter tests) re-read: consistent with the code. Steps 6, 10 and 11 (E4, E5, E7) re-read: consistent.
- One small item carried to cycle 4 as O2: `test_venue_job_runs_sequentially_with_real_pacing` now drives `refresh_once` directly, which already sleeps each venue's declared pace (`spot_volume_refresh.py:79-80`), so it is green at birth in a tests-first step and should be called a regression guard.

## Verdict for this cycle
REVISE, fixes applied. Next: PVL cycle 4, both validators, limited to the closure of E1 to E15, a regression scan of the r6 changes, and O2.
