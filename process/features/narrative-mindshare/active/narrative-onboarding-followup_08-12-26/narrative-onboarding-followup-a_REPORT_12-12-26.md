# REPORT: narrative-onboarding-followup-a

## 1. Task ID
`narrative-onboarding-followup-a` (slice A: live fixes, WP0–WP8, steps 1–66)

## 2. Outcome
`partial` (in progress — WP0, WP1, WP2 complete; Draft PR #289 open; proceeding to WP3)

## 3. Summary
- **WP0 (steps 1–4):** Isolated clone on `claude/narrative-onboarding-followup-a` (`30194669`, base `main` `ce42f497`); live checkout untouched. Wrote `VALIDATE-CONTRACT_12-12-26.md`, verified anchors, ran B8 baseline (all green after local `core.autocrlf=false`).
- **WP1 (steps 5–14):** Built `llm_onboarding_record.py`, extended `PassResult` and `llm_onboarding_run.py` with closed key registry, central error conversion, and no-allowlist AST branch guard (`test_llm_onboarding_branch_guard.py`). Opened Draft PR #289.
- **WP2 (steps 15–23):** Added optional settings keys (`wikimedia_hourly_cap=300`, `pass_fallback_time="09:00"`) in `llm_onboarding_settings.py` without editing `api/data/llm_onboarding.json`. Built pure pass clock `llm_onboarding_clock.py` (`due`, `read_day` legacy support, `write_day`, `LedgerDayReader`), wired `Bot.tick` and 600s/boundary cadence sweep + `append_sweeps`, updated `deliver_after()` to the 23:00–08:00 Brussels window (SG-11), and added `run:ledger_not_ready` and `run:ledger_stale` outcomes.
- WP2 gate passed: **2610 passed, 20 skipped** (`api/tests/data/attention` + `test_freshness_supervisor.py`).

## 4. Files changed
- `api/data/attention/llm_onboarding_record.py` (new; extended in WP2 with ledger keys)
- `api/data/attention/llm_onboarding_clock.py` (new)
- `api/data/attention/llm_onboarding_settings.py` (modified)
- `api/data/attention/llm_onboarding_bot.py` (modified)
- `api/data/attention/llm_onboarding_run.py` (modified)
- `api/tests/data/attention/test_llm_onboarding_record.py` (new)
- `api/tests/data/attention/test_llm_onboarding_branch_guard.py` (new)
- `api/tests/data/attention/test_llm_onboarding_clock.py` (new)
- `api/tests/data/attention/test_llm_onboarding_settings.py` (extended)
- `api/tests/data/attention/test_llm_onboarding_run.py` (extended; sweep stubs rewritten)
- `api/tests/data/attention/test_llm_onboarding_apply.py` (sweep stubs rewritten)
- `api/tests/data/attention/test_llm_onboarding_bot_loop.py` (extended; stubs & `test_daily_tick_runs_once_per_brussels_day` rewritten)
- `process/features/narrative-mindshare/active/narrative-onboarding-followup_08-12-26/narrative-onboarding-followup-a_VALIDATE-CONTRACT_12-12-26.md` (new)
- `process/features/narrative-mindshare/active/narrative-onboarding-followup_08-12-26/narrative-onboarding-followup-a_REPORT_12-12-26.md` (updated)
- `process/features/narrative-mindshare/active/narrative-onboarding-followup_08-12-26/narrative-onboarding-followup-a_PLAN_09-12-26.md` ("Last completed step" updated)

## 5. Commits
- Branch: `claude/narrative-onboarding-followup-a` (Draft PR #289)
- Base: `30194669` (on top of `main` `ce42f497`)
- `129ed8ee` — `chore(narrative): WP0 baseline, validate contract, and initial report`
- `53b0fc66` — `feat(narrative): WP1 pass record, key registry, and AST branch guard`
- WP2 commit: pending commit immediately after this update

## 6. Tests run

| Command | Result | UTC Timestamp | Commit SHA |
|---|---|---|---|
| B8 #1–#5 baseline (with `core.autocrlf=false`) | All green | 2026-12-12T06:24:20Z | `30194669` |
| WP1 Step 14 gate (`PYT api/tests/data/attention -q -k llm_onboarding`) | 154 passed, 4 skipped | 2026-12-12T06:31:58Z | `53b0fc66` |
| Step 16 gate (`PYT api/tests/data/attention/test_llm_onboarding_settings.py -q`) | 35 passed | 2026-12-12T06:34:00Z | working tree |
| Step 18 gate (`PYT api/tests/data/attention/test_llm_onboarding_clock.py -q`) | 17 passed | 2026-12-12T06:35:00Z | working tree |
| Steps 19–20 gate (`PYT api/tests/data/attention/test_llm_onboarding_bot_loop.py -q`) | 16 passed | 2026-12-12T06:35:45Z | working tree |
| Step 21 gate (`PYT api/tests/data/attention/test_llm_onboarding_run.py -q -k "deliver_after or quiet_hours"`) | 14 passed | 2026-12-12T06:36:15Z | working tree |
| Step 22 gate (`PYT ...clock.py ...run.py ...bot_loop.py ...branch_guard.py -q`) | 80 passed | 2026-12-12T06:37:00Z | working tree |
| Step 23 WP2 gate (`PYT api/tests/data/attention api/tests/data/test_freshness_supervisor.py -q`) | 2610 passed, 20 skipped | 2026-12-12T06:44:38Z | working tree |

## 7. Tests NOT run
- Full `api/` suite (`pytest api/ -q`): reserved for Step 64 (full-suite budget: 1).
- WP3–WP8 step gates: not yet implemented.

## 8. Deviations
- None in code or plan.

## 9. Blockers
- None.

## 10. Follow-up
- **WP2 tests added/rewritten:** Added 6 test functions (18 cases) in `test_llm_onboarding_settings.py`, 17 tests in `test_llm_onboarding_clock.py`, 6 new tests + rewritten `test_daily_tick_runs_once_per_brussels_day` in `test_llm_onboarding_bot_loop.py`, 6 new tests + extended 7-outcome `test_every_run_outcome_writes_exactly_one_record` in `test_llm_onboarding_run.py`.
- Next: WP3 (steps 24–34) — Trends rule, no-hold, migration, `requeued` state.

## 11. Context cost
- Files loaded: WP0–WP1 set plus WP3 plan section, `llm_onboarding_settings.py`, `test_llm_onboarding_settings.py`, `llm_onboarding_bot.py`, `onboarding_store.py`.
- Approximate tokens loaded: ~52k.
- Tools available: file read/write/edit, PowerShell command runner (`run_command`), git, gh, uv, pnpm.
