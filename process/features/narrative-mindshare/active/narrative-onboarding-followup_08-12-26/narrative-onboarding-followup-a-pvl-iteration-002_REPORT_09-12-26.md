# PVL iteration 002 report: narrative-onboarding-followup-a (slice A)

**Date**: 09-12-26
**Cycle**: 2 (outer PVL)
**Plan**: `narrative-onboarding-followup-a_PLAN_09-12-26.md`, r4 in, r5 out (473 lines; strict plan check 0 failures, 0 warnings)
**Validators**: the same two independent `vc-validate-agent` runs on sonnet (owner's choice on 09-12-26 at 02:55 UTC): Validator A2 (bot side, WP1 to WP3 and contracts) and Validator B2 (venue, Wikipedia, log and evidence, WP4 to WP8). Both read-only, no sub-agents, no network.
**Closure of cycle 1**: A2 closed 18 and left 3 partial (M6, M9, M13); B2 closed 13 and left 1 partial (M29). Every partial item reappears below with its fix.
**Verdicts**: A2: REVISE. B2: REVISE. Merged and re-checked against the code at 8b406b9 by the orchestrator: 25 items (5 FAIL, 20 CONCERN), ids C1 to C24 with C10 and C15 split by side (no C23). No item needed an owner decision.

## Gaps found (merged; full text in the cycle-2 merge file, summarised here)

| Id | Severity | Area | Gap | Fix applied |
|---|---|---|---|---|
| C1 | FAIL | WP4 steps 36, 37, 40 | Accepting redirects and the shape check break three existing tests named nowhere (`test_wiki_redirect_waits_without_overlay`, `test_wiki_and_queries_apply_and_log_through_refresh`, the redirect row of `test_wikipedia_refusals_wait_for_the_owner`) | SG-14; all three rewritten in place under the same names, equally strict; companion test for an applied redirect; the step 36, 37 and 40 gates run both files |
| C2 | FAIL | WP4 step 39 | `wikipedia.PACER.set_cap` raises under the autouse `Pacer(0)`; the closed-gate signal was undefined | `wikipedia.set_hourly_cap(n)` with a `getattr` guard; `GateClosed` from `wait` plus a `closed` attribute read with `getattr`; whole-pass test under `Pacer(0)` |
| C3 | FAIL | WP4 steps 36, 37 (AC-A9) | An unavailable pageview read reached the owner as "pageviews 0 of N days" through the unchanged script | `fetch_pageview_days` returns `(None, "unavailable")` for that case only; `wiki_verdict` reads None as pending "pageviews unavailable; retry next run"; script unchanged |
| C4 | FAIL | WP2 steps 17 to 19 | The step 18 gate tested day-file helpers that step 19 builds | Day-file reader, writer and state helpers are pure functions in `llm_onboarding_clock.py`, built in step 18 |
| C5 | FAIL | Touchpoints | The settings JSON was still listed as edited, against D7 and the rollout note | Row names `llm_onboarding_settings.py` only; JSON unchanged |
| C6 to C8, C10a, C15a, C18 to C22 | CONCERN | Bot side | `run_daily` keyword plumbing, explicit `if` blocks in `eligible` (D13), one key per branch and the `_call` stop map, parent-folder creation for the record and day file, stop keys declared in step 10, one day-file state set, missing gate file, `km is None` guard, a reader for the sweeps list, step 11 error-path writer | Steps 5 to 22 and 25, Public Contracts, Deviations |
| C9, C10b, C11 to C17, C24 | CONCERN | Venue and Wikipedia side | Opt-in `follow_redirects` on `get_with_retry`, `_status` folder creation, DefiLlama 4xx counted but not remembered, branch order and a minimum of 2 attempted coins for venue-wide, Binance 451 stops the venue, bounded in-run retries (2, at 1 s then 2 s), `cache.cache_root()` in new modules, the IPv4 test seam, handler idempotence test, six anchors corrected | Steps 39, 42, 49 to 59, Touchpoints, Blast Radius, Public Contracts, Verification Evidence |

## Fixes applied versus backlogged
All 25 applied in two sequential plan-agent passes (bot side, then venue and Wikipedia side). Nothing backlogged. Process note: in the second pass the plan agent made two of its replacements with a small string-replace script (each replacement asserted exactly one match) instead of the edit tool; it touched only the plan file, and the orchestrator re-read the changed steps.

## Orchestrator check after the fix passes
- Strict plan check: 0 failures, 0 warnings. Step 61 gate grep at 8b406b9: prints nothing (exit 1). `results.tsv` log check: clean.
- C1 and C3 text re-read against `wiki_verdict` (`onboarding_resolver.py:58-83`), the resolver test helpers (`test_onboarding_resolver.py:16-18`, `:81-82`, `:90-102`), `TestResolveStep` (`test_refresh_attention.py:636-664`), the script path (`refresh_attention.py:718-735`) and `fetch_wiki_page` and `fetch_pageview_days` (`onboarding_sources.py:130-158`): consistent.
- One new finding, carried into cycle 3 as O1 (FAIL): C12's fixed branch order in step 59 returns `warning` for a venue-wide failure, but SPEC-A AC-A12 says "a venue where every coin fails is unavailable and keeps the usual back-off". Because branch (1) comes first, the existing `unavailable`/`network_error` result for a run where nothing succeeded (`supervisor_adapters.py:547-559`) can no longer be reached, so a full outage would read as a warning.

## Verdict for this cycle
REVISE, fixes applied. Next: PVL cycle 3, both validators: closure of C1 to C24, a regression scan of the r5 changes, a literal check of each AC against the plan, and O1.
