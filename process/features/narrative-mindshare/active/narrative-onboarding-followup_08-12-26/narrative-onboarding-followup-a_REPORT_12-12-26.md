# REPORT: narrative-onboarding-followup-a

## 1. Task ID
`narrative-onboarding-followup-a` (slice A: live fixes, WP0–WP8, steps 1–66)

## 2. Outcome
`partial` (in progress — WP0–WP4 complete; Draft PR #289 open; proceeding to WP5)

## 3. Summary
- **WP0–WP3 (steps 1–34):** Baseline, pass record + key registry + AST guard, Draft PR #289, optional settings keys + pure clock + 23:00–08:00 delivery window, Trends no-hold + `trends_select.select` + `requeued` state + idempotent cohort migration.
- **WP4 (steps 35–41):** Updated `wiki_verdict` (`onboarding_resolver.py`) to strip trailing parentheticals, accept redirects under the remaining checks, read `pageview_days=None` as pending unavailable, and read `fetch_state` (`capped`/`unavailable`/`gate_closed`). Added shape check (`type` + `titles`) in `fetch_wiki_page`, `(None, "unavailable")` in `fetch_pageview_days`, `Deps.fetch_wiki_state` / `CoinContext.wiki_state`, and shared `WikimediaGate(Pacer)` (0.5s, hourly cap, Retry-After, 503 opt-in, `follow_redirects` opt-in, 429 cool-off, `stop:gate_closed` note key). Added autouse `Pacer(0)` isolation fixture in `test_refresh_attention.py`.
- WP4 gate passed: **2683 passed, 20 skipped** (`api/tests/data/attention`); `test_refresh_attention.py` + `test_onboarding_resolver.py` passed (**95 passed in 7.82s**).

## 4. Files changed
- WP0–WP3 files plus:
- `api/data/attention/onboarding_resolver.py` (WP4)
- `api/data/attention/onboarding_sources.py` (WP4)
- `api/data/attention/wikipedia.py` (WP4)
- `api/data/attention/http_retry.py` (WP4)
- `api/data/attention/llm_onboarding_{record,run,validate,bot}.py` (WP4 additions)
- `api/tests/data/attention/fixtures/wiki/w{1,2,4,5,7}_*.json` (new; WP4)
- `api/tests/data/attention/test_wikipedia_golden.py` (new; WP4)
- `api/tests/data/attention/test_wikimedia_gate.py` (new; WP4)
- `api/tests/data/attention/test_{onboarding_resolver,onboarding_sources,llm_onboarding_validate,llm_onboarding_migration,llm_onboarding_run,llm_onboarding_branch_guard}.py` (extended/rewritten; WP4)
- `api/tests/scripts/test_refresh_attention.py` (SG-14 rewrites + E3 `Pacer(0)` fixture; WP4)

## 5. Commits
- Branch: `claude/narrative-onboarding-followup-a` (Draft PR #289)
- `129ed8ee` — WP0 baseline, validate contract, and initial report
- `53b0fc66` — WP1 pass record, key registry, and AST branch guard
- `7c6bd066` — WP2 optional settings keys and pure pass clock
- `c56828f0` — WP3 Trends no-hold, campaign verdicts, requeued state, and migration
- WP4 commit: pending commit immediately after this update

## 6. Tests run

| Command | Result | UTC Timestamp | Commit SHA |
|---|---|---|---|
| WP0 B8 #1–#5 baseline | All green | 2026-12-12T06:24:20Z | `30194669` |
| WP1 Step 14 gate | 154 passed, 4 skipped | 2026-12-12T06:31:58Z | `53b0fc66` |
| WP2 Step 23 gate | 2610 passed, 20 skipped | 2026-12-12T06:44:38Z | `7c6bd066` |
| WP3 Step 34 gate | 254 passed, 4 skipped | 2026-12-12T06:53:40Z | `c56828f0` |
| Steps 36–37 gate (`wikipedia_golden`, `resolver`, `sources`, `validate`, `migration`, `refresh_attention`) | 159 passed | 2026-12-12T06:57:24Z | working tree |
| Step 39 gate (`wikimedia_gate`, `wikipedia`, `sources`, `branch_guard`, `run`, `refresh_attention`) | 154 passed | 2026-12-12T06:59:50Z | working tree |
| Step 40 gate (`test_refresh_attention.py`, `test_onboarding_resolver.py`) | 95 passed (7.82s) | 2026-12-12T06:59:12Z | working tree |
| Step 41 WP4 gate (`PYT api/tests/data/attention -q`) | 2683 passed, 20 skipped | 2026-12-12T07:07:33Z | working tree |

## 7. Tests NOT run
- Full `api/` suite (`pytest api/ -q`): reserved for Step 64 (full-suite budget: 1).
- WP5–WP8 step gates: not yet implemented.

## 8. Deviations
- None in code or plan.

## 9. Blockers
- None.

## 10. Follow-up
- **WP4 tests added/rewritten:** Added `test_wikipedia_golden.py` (11 tests + 5 wiki fixtures), `test_wikimedia_gate.py` (16 tests), 2 tests in `test_llm_onboarding_validate.py`, 1 test in `test_llm_onboarding_migration.py`, 3 tests in `test_onboarding_sources.py`, 2 tests in `test_llm_onboarding_run.py`, 1 test in `test_llm_onboarding_branch_guard.py`, 2 new + 2 rewritten tests + `Pacer(0)` fixture in `test_refresh_attention.py`, and 1 rewritten row in `test_onboarding_resolver.py`.
- Next: WP5 (steps 42–48) — Bot log, `/status`, digest line.

## 11. Context cost
- Files loaded: WP0–WP3 set plus WP5 plan section, `logging_config.py`, `telegram_notifier.py` (`build_digest_message`), `test_onboarding_resolver.py`, `test_onboarding_sources.py`, `test_refresh_attention.py`.
- Approximate tokens loaded: ~92k.
- Tools available: file read/write/edit, PowerShell command runner (`run_command`), git, gh, uv, pnpm.
