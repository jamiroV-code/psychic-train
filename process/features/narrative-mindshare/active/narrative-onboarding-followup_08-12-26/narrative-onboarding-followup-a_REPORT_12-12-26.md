# REPORT: narrative-onboarding-followup-a

## 1. Task ID
`narrative-onboarding-followup-a` (slice A: live fixes, WP0–WP8, steps 1–66)

## 2. Outcome
`partial` (in progress — WP0–WP5 complete; Draft PR #289 open; proceeding to WP6)

## 3. Summary
- **WP0–WP4 (steps 1–41):** Baseline, pass record + key registry + AST guard, Draft PR #289, settings + pure clock + 23:00–08:00 delivery window, Trends no-hold + `trends_select.select` + `requeued` + migration, Wikipedia verdict + shared `WikimediaGate`.
- **WP5 (steps 42–48):** Added rotating bot log (`Bot.attach_log` default False, `main` True) with idempotent `LlmKeyRedactingFilter` attached after the lock (`llm_onboarding_bot.py`). Built pure read-only `/status` renderer `llm_onboarding_status.py` (mode/pause, waiting-for-ledger clock state, top skips, stuck with reasons, requeued, sweeps today, venue health, ledger counts, LLM budget, <=4096 chars, no D-2 verdict words) and wired `_command` (`llm_onboarding_telegram.py`). Added lazy-imported digest stuck line in `telegram_notifier.build_digest_message` (module import graph unchanged).
- WP5 gate passed: **2714 passed, 20 skipped** (`api/tests/data/attention` + `test_telegram_notifier.py`).

## 4. Files changed
- WP0–WP4 files plus:
- `api/data/attention/llm_onboarding_status.py` (new; WP5)
- `api/data/attention/llm_onboarding_bot.py` (WP5 rotating log + filter)
- `api/data/attention/llm_onboarding_telegram.py` (WP5 `/status` wiring)
- `api/data/telegram_notifier.py` (WP5 lazy digest stuck line)
- `api/tests/data/attention/test_llm_onboarding_log.py` (new; WP5)
- `api/tests/data/attention/test_llm_onboarding_status.py` (new; WP5)
- `api/tests/data/attention/test_llm_onboarding_telegram.py` (WP5 status assertions)
- `api/tests/data/test_telegram_notifier.py` (WP5 7 digest tests)

## 5. Commits
- Branch: `claude/narrative-onboarding-followup-a` (Draft PR #289)
- `129ed8ee` — WP0 baseline, validate contract, and initial report
- `53b0fc66` — WP1 pass record, key registry, and AST branch guard
- `7c6bd066` — WP2 optional settings keys and pure pass clock
- `c56828f0` — WP3 Trends no-hold, campaign verdicts, requeued state, and migration
- `39fe9b5f` — WP4 Wikipedia verdict fixes and shared WikimediaGate
- WP5 commit: pending commit immediately after this update

## 6. Tests run

| Command | Result | UTC Timestamp | Commit SHA |
|---|---|---|---|
| WP0 B8 #1–#5 baseline | All green | 2026-12-12T06:24:20Z | `30194669` |
| WP1 Step 14 gate | 154 passed, 4 skipped | 2026-12-12T06:31:58Z | `53b0fc66` |
| WP2 Step 23 gate | 2610 passed, 20 skipped | 2026-12-12T06:44:38Z | `7c6bd066` |
| WP3 Step 34 gate | 254 passed, 4 skipped | 2026-12-12T06:53:40Z | `c56828f0` |
| WP4 Step 41 gate | 2683 passed, 20 skipped | 2026-12-12T07:07:33Z | `39fe9b5f` |
| Step 43 gate (`test_llm_onboarding_log.py`, `test_llm_deploy_shape.py`) | 11 passed | 2026-12-12T07:09:31Z | working tree |
| Step 45 gate (`test_llm_onboarding_status.py`, `test_llm_onboarding_telegram.py`) | 29 passed | 2026-12-12T07:10:40Z | working tree |
| Step 47 gate (`test_telegram_notifier.py`) | 11 passed | 2026-12-12T07:12:30Z | working tree |
| Step 48 WP5 gate (`api/tests/data/attention` + `test_telegram_notifier.py`) | 2714 passed, 20 skipped | 2026-12-12T07:19:09Z | working tree |

## 7. Tests NOT run
- Full `api/` suite (`pytest api/ -q`): reserved for Step 64 (full-suite budget: 1).
- WP6–WP8 step gates: not yet implemented.

## 8. Deviations
- None in code or plan.

## 9. Blockers
- None.

## 10. Follow-up
- **WP5 tests added:** `test_llm_onboarding_log.py` (7 tests), `test_llm_onboarding_status.py` (13 tests), 7 tests in `test_telegram_notifier.py`, status assertions in `test_llm_onboarding_telegram.py`.
- Next: WP6 (steps 49–55) — Venue answer classifier, status contract, IPv4 client factory.

## 11. Context cost
- Files loaded: WP0–WP4 set plus WP6–WP8 plan sections, `spot_volume.py`, `spot_volume_refresh.py`, `supervisor_adapters.py` (`run_attention_discovery`), `test_spot_volume.py`.
- Approximate tokens loaded: ~110k.
- Tools available: file read/write/edit, PowerShell command runner (`run_command`), git, gh, uv, pnpm.
