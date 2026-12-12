# REPORT: narrative-onboarding-followup-a

## 1. Task ID
`narrative-onboarding-followup-a` (slice A: live fixes, WP0–WP8, steps 1–66)

## 2. Outcome
`partial` (in progress — WP0, WP1, WP2, WP3 complete; Draft PR #289 open; proceeding to WP4)

## 3. Summary
- **WP0 (steps 1–4):** Isolated clone on `claude/narrative-onboarding-followup-a`; wrote `VALIDATE-CONTRACT_12-12-26.md`, verified anchors, B8 baseline green.
- **WP1 (steps 5–14):** Built `llm_onboarding_record.py`, extended `PassResult` & `llm_onboarding_run.py`, added AST guard `test_llm_onboarding_branch_guard.py`, opened Draft PR #289.
- **WP2 (steps 15–23):** Added optional settings keys (`wikimedia_hourly_cap`, `pass_fallback_time`), built pure clock `llm_onboarding_clock.py`, wired `Bot.tick` & cadence sweep, updated `deliver_after()` (23:00–08:00 Brussels), added ledger outcome keys.
- **WP3 (steps 24–34):** Rewrote `campaign_trends_verdict` to use `trends_select.select` on stored campaign records; removed V6/V13 Trends hold & apply-failure (apply re-checks Trends and writes only confirmed names); updated card text to "unconfirmed (optional)"; added closed `requeued` state and `/requeue` closure; implemented idempotent cohort migration of `held`/`needs_naming` -> `proposed` (3/day oldest first, stored picks cleared, old card edited once, nonce rotated, V6+V7 re-checked); retired `recheck_held` and removed all transitions into `held`/`needs_naming`.
- WP3 gate passed: **254 passed, 4 skipped** (`-k llm_onboarding`).

## 4. Files changed
- `api/data/attention/llm_onboarding_record.py` (new; WP1–WP3)
- `api/data/attention/llm_onboarding_clock.py` (new; WP2)
- `api/data/attention/llm_onboarding_settings.py` (WP2)
- `api/data/attention/llm_onboarding_bot.py` (WP2, WP3)
- `api/data/attention/llm_onboarding_run.py` (WP1–WP3)
- `api/data/attention/llm_onboarding_validate.py` (WP3)
- `api/data/attention/llm_onboarding_store.py` (WP3)
- `api/data/attention/llm_onboarding_telegram.py` (WP3)
- `api/tests/data/attention/fixtures/trends_campaign_realistic.json` (new; WP3)
- `api/tests/data/attention/llm_onboarding_fakes.py` (`legacy_record` helper; WP3)
- `api/tests/data/attention/test_llm_onboarding_{record,branch_guard,clock,trends_rule,migration}.py` (new; WP1–WP3)
- `api/tests/data/attention/test_llm_onboarding_{settings,run,apply,bot_loop,validate,store,telegram}.py` (extended/rewritten; WP1–WP3)
- Task folder: `VALIDATE-CONTRACT_12-12-26.md`, `REPORT_12-12-26.md`, `PLAN_09-12-26.md` ("Last completed step")

## 5. Commits
- Branch: `claude/narrative-onboarding-followup-a` (Draft PR #289)
- `129ed8ee` — WP0 baseline, validate contract, and initial report
- `53b0fc66` — WP1 pass record, key registry, and AST branch guard
- `7c6bd066` — WP2 optional settings keys and pure pass clock
- WP3 commit: pending commit immediately after this update

## 6. Tests run

| Command | Result | UTC Timestamp | Commit SHA |
|---|---|---|---|
| WP0 B8 #1–#5 baseline (with `core.autocrlf=false`) | All green | 2026-12-12T06:24:20Z | `30194669` |
| WP1 Step 14 gate (`-k llm_onboarding`) | 154 passed, 4 skipped | 2026-12-12T06:31:58Z | `53b0fc66` |
| WP2 Step 23 gate (`api/tests/data/attention` + `test_freshness_supervisor.py`) | 2610 passed, 20 skipped | 2026-12-12T06:44:38Z | `7c6bd066` |
| Step 25 gate (`test_llm_onboarding_trends_rule.py` + `bot_loop.py -k trends`) | 12 passed | 2026-12-12T06:46:40Z | working tree |
| Step 27 gate (`test_llm_onboarding_validate.py`) | 28 passed | 2026-12-12T06:47:45Z | working tree |
| Step 28 gate (`test_llm_onboarding_apply.py`) | 15 passed | 2026-12-12T06:48:45Z | working tree |
| Step 29 gate (`test_llm_onboarding_telegram.py`) | 14 passed | 2026-12-12T06:49:25Z | working tree |
| Step 30–31 gates (`test_llm_onboarding_store.py`, `telegram.py -k requeue`) | 15 passed / 3 passed | 2026-12-12T06:50:40Z | working tree |
| Step 33 gate (migration, store, telegram, run, branch_guard) | 94 passed | 2026-12-12T06:53:20Z | working tree |
| Step 34 WP3 gate (`PYT api/tests/data/attention -q -k llm_onboarding`) | 254 passed, 4 skipped | 2026-12-12T06:53:40Z | working tree |

## 7. Tests NOT run
- Full `api/` suite (`pytest api/ -q`): reserved for Step 64 (full-suite budget: 1).
- WP4–WP8 step gates: not yet implemented.

## 8. Deviations
- None in code or plan.

## 9. Blockers
- None.

## 10. Follow-up
- **WP3 tests added/rewritten:** Added `test_llm_onboarding_trends_rule.py` (11 tests + realistic fixture), `test_llm_onboarding_migration.py` (15 tests), 4 tests in `test_llm_onboarding_validate.py` (+3 rewrites), 4 tests in `test_llm_onboarding_apply.py`, 3 tests in `test_llm_onboarding_telegram.py` (+1 rewrite), 5 tests in `test_llm_onboarding_store.py`, and 2 rewrites in `test_llm_onboarding_run.py`.
- Next: WP4 (steps 35–41) — Wikipedia verdict and the Wikimedia gate.

## 11. Context cost
- Files loaded: WP0–WP2 set plus WP4 plan section, `trends_select.py`, `llm_onboarding_validate.py`, `test_llm_onboarding_validate.py`, `llm_onboarding_telegram.py`, `test_llm_onboarding_telegram.py`, `test_llm_onboarding_store.py`, `llm_onboarding_overlay.py`, `onboarding_resolver.py`, `onboarding_sources.py`, `wikipedia.py`, `http_retry.py`.
- Approximate tokens loaded: ~75k.
- Tools available: file read/write/edit, PowerShell command runner (`run_command`), git, gh, uv, pnpm.
