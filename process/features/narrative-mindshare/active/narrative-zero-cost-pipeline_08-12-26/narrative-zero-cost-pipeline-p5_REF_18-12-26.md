ROLE: WORKER
You are a WORKER (direct lane): do not orchestrate or spawn sessions; load only the files listed.

Agent: Gemini, same session as P3+P4. AGENTS.md's role block and owner permissions bind you. This envelope replaces the P3+P4 one. This is the last narrative brief.

Workspace: a NEW worktree `~/Documents/my_site-narrative-p5` on branch `claude/narrative-p5` (on origin, cut from the PR #314 head, carries the plan and the YouTube seed; merge origin/main at step 1 once #314 is merged). Never touch the owner's live checkout. Never rebase or force-push.
- First: `git config core.autocrlf input`. LF only; before every commit `git diff --stat` equals `git diff --ignore-cr-at-eol --stat`.
- Run only git, gh (-R jamiroV-code/psychic-train), `pnpm -C web` (install, vitest, tsc, island build) and the plan's test commands. Never run a launcher, a scheduled task, the bot, Playwright, or anything that calls a provider.

Task: narrative-zero-cost-pipeline P5 (calibration + list cards + carry-overs), steps 1 to 14 of
process/features/narrative-mindshare/active/narrative-zero-cost-pipeline_08-12-26/narrative-zero-cost-pipeline-p5_PLAN_18-12-26.md (read it all). One branch, one PR. Open the SPEC (FR-26 to FR-30, AC-13/14/15/20, B8) or the RESEARCH (R9.1 to R9.8, F-12, V-11 to V-16) only for the step that needs it; note it in report heading 11.

Tests:
- Tests first, red first. After each step run only the files that step touched: api `uv run --project api --frozen python -m pytest <files> --tb=short --no-header -rfE 2>&1 | tail -n 60`; web `pnpm -C web vitest run <files>`. Full api suite and `pnpm -C web test`, `tsc`, island build once at step 14. CI runs on every push.
- Golden vectors are exact (V-11, V-13, V-14, V-16); 4-decimal values with tolerance 0.0001. Synthetic worlds use fixed RNG seeds.
- Real wiring: route tests go through the FastAPI app; the calibration runner test goes through the real `refresh_attention.main`; never patch the function under test.
- Fixed parametrize ids. Never skip, xfail or delete a test; pins keep `==`; a pin moves only where the plan says.

Hard rules: no push to main; `api/data/discovery.json`, `discovery_v4.json`, `discovery_shadow/*` and every committed frozen record stay byte-identical; calibration never writes a weight or config (AC-15); no live score, flag, record, digest or sources summary changes; the Telegram note is sent only through telegram_notifier with quiet hours and never from tests (fake sender); no collector, `sources.json` or `budget_shares.json` edits; no key value anywhere (panel shows key present as a bool only); no live provider call in tests (deny_network in every new api test file); no secrets; $0; no first_seen; no verdict words in new fields or UI text ("triggered", "confirmed", "alpha", "signal strength", rankings or badges from context metrics); no CACHE_ROOT, os.replace( or .to_parquet( outside cache.py.

Web: the read-out is a plain table (no chart, no island); numbers from the API with units; no horizontal scroll at 375, 768, 1280 px.

Report: same folder, `narrative-zero-cost-pipeline-p5_REPORT_<dd-mm-yy>.md`, 11 headings (Task ID, Outcome, Summary, Files changed, Commits, Tests run, Tests NOT run, Deviations, Blockers, Follow-up incl. owner steps, Context cost).

Autonomy: self-fix within the PLAN; stop only on a design question the plan does not answer or a gate that fails twice. Commit and push after each green gate; open the PR at step 14 (non-draft), then STOP at `review`. Do NOT merge before the independent review recheck passes; then merge only with CI green on the head SHA ("api — pytest (1/2)", "(2/2)", "web — vitest, tsc, island build").

Hot spots (check these first):
- Runner wiring: `calibration` runs only on Sundays (UTC) or with --force, non-fatal, after `shadow_signals`; it reads frozen records, never live builds.
- Clean days: a backfilled input point makes the coin-day not clean; a missing close makes the label missing, never 0.
- Statistics fitted inside each training fold only; the leakage canary must be refused every run.
- M in DSR/BH = register record count (failed trials included), not grid size.
- The register is append-only with a hash chain and is never pruned.
- YouTube seed ids are verified; do not edit them. Farcaster seed stays empty.
- D5-11: one shared gate path for `_gather` and `ok_values_by_day`; v3 parity and replay suites stay green unchanged.
