# PVL iteration 004 report: narrative-onboarding-followup-a (slice A)

**Date**: 09-12-26
**Cycle**: 4 (outer PVL, closure check)
**Plan**: `narrative-onboarding-followup-a_PLAN_09-12-26.md`, r6 in, r7 out (482 lines; strict plan check 0 failures, 0 warnings)
**Validators**: the same two independent `vc-validate-agent` runs on sonnet (owner's choice on 09-12-26 at 02:55 UTC), limited to the closure of E1 to E15, a regression scan of the r6 changes and O2: Validator A4 (bot side) and Validator B4 (venue and Wikipedia side). Both read-only, no sub-agents, no network.
**Closure of cycle 3**: A4 closed 7 and left 1 partial (E6, finished by F2 and F3); B4 closed 8. O2 confirmed.
**Verdicts**: A4: CONDITIONAL (0 FAIL, 4 CONCERN). B4: CONDITIONAL (1 FAIL, 3 CONCERN). Merged and re-checked against the code at 8b406b9 by the orchestrator: 8 items (1 FAIL, 7 CONCERN). No item needed an owner decision.

## Gaps found (merged; full text in the cycle-4 merge file, summarised here)

| Id | Severity | Area | Gap | Fix applied |
|---|---|---|---|---|
| F1 | FAIL | WP7 step 59 branch (1) (AC-A10) | When nothing succeeded, the reason stayed the bare `network_error` and named no venue, although AC-A10 says the reason on /system names each failing venue with its count | Reason built by the step 52 reason builder, for example "network_error (binance: 2 coins, kraken: 2 coins)"; status, error code and breaker unchanged; the step 58 test asserts names and counts |
| F2, F3, F4 | CONCERN | WP1 steps 9, 10, 12, 33; SG-15 | Storing the delivery key beside the note would break the adjacency guard; the delivery table mapped a key declared only in step 33; two step 9 tests read the record before step 13 writes it | `note_key(..., rec_id=...)` fills `res.delivery` itself; the table holds exactly the five step-10 keys; those tests read the `PassResult` |
| F5 | CONCERN | WP2 step 22 | The `Bot.tick` test was outside the step 22 gate | Test in the bot-loop file, which the step 22 gate now runs |
| F6 | CONCERN | WP6 and WP7 steps 51, 52, 56, 57, 59 | How a stopped venue is counted was undefined | The coin that triggers a stop counts as failed and attempted; unasked coins count nowhere; reason counts are failed counts; "something failed" defined |
| F7 | CONCERN | WP7 steps 58, 59 | An empty symbol list would turn from `current` into a standing warning | The no-data branch needs a non-empty symbol list, as today; regression-guard test |
| F8 | CONCERN | Tests-first steps 35, 38, 49, 53, 56, 58 | Tests that pass at 8b406b9 were not called regression guards | Named per step; red evidence for the unclamped pace is the step 58 adapter test; facts-write seam named; step 49 file is red at import |

## Fixes applied versus backlogged
All 8 applied by the plan agent with the edit tool. The first fix run stopped at the account's usage limit after F2 to F4; a second run checked those and applied the rest. The orchestrator then corrected one example outside that run's sections (step 51: "kraken: 5 coins, rate limited" now reads "kraken: 1 coin, rate limited", matching the F6 counting rule). Nothing backlogged.

## Orchestrator check after the fix runs
Strict plan check: 0 failures, 0 warnings. Step 61 gate grep at 8b406b9: prints nothing (exit 1). Step 59 (five branches with the F1, F6 and F7 changes), step 57 (counting rule) and the F8 labels in steps 35, 38, 49, 53, 56 and 58 re-read.

## Verdict for this cycle
CONDITIONAL from both validators, all items fixed in r7 and checked by the orchestrator. Trend over four cycles: 35, 25, 15 and 8 items; FAIL-level 5, 5, 5 and 1. Next: the owner's acceptance (V5), then the Validate Contract (V6).
