ROLE: WORKER
You are a WORKER (direct lane): do not orchestrate or spawn sessions; load only the files listed.

Agent: Gemini, same session as P1c. AGENTS.md's role block and owner permissions bind you. This envelope replaces the P1c one.

Workspace: a NEW worktree `~/Documents/my_site-narrative-p2` on branch `claude/narrative-p2-keyed` (on origin, from main, carries the plan). Never touch the owner's live checkout. Never rebase or force-push.
- First: `git config core.autocrlf input`. LF only; before every commit `git diff --stat` equals `git diff --ignore-cr-at-eol --stat`.
- Run only git, gh (-R jamiroV-code/psychic-train), and the plan's test commands. Never run a key setter, the bot, a launcher, a scheduled task, or anything that calls a provider.

Task: narrative-zero-cost-pipeline-p2, steps 1 to 16 (WP0 to WP4) of
process/features/narrative-mindshare/active/narrative-zero-cost-pipeline_08-12-26/narrative-zero-cost-pipeline-p2_PLAN_16-12-26.md (short; read it all). One branch, one PR. Open the SPEC, INNOVATE-P1, or the P1a/P1b plans only when a step's text is not enough, and note it in report heading 11.

Tests:
- Tests first, red first. After each step run only the files that step touched: `uv run --project api --frozen python -m pytest <files> --tb=short --no-header -rfE 2>&1 | tail -n 60`. Full suite once, at step 16. CI runs on every push.
- Real wiring: runner tests go through the real `main`; gate tests use a real temp sources.json (P1b `approve_rows`); never patch the function under test or spy on `gated_client`. A missing universe snapshot means None and zero requests.
- Fixed parametrize ids. Never skip, xfail or delete a test; pins keep `==`.

Hard rules: no push to main; no key value in any file, log, test, commit or output (tests use fake env values); no live provider call in tests (deny_network in every new test file); no secrets; $0; never touch api/data/perp/**, deploy/run-attention-refresh.ps1 or API launcher key loading; existing sources/budget rows unchanged (new rows only, pending); no first_seen; no CACHE_ROOT, os.replace( or .to_parquet( outside cache.py; store names literal or constants; explicit positive=True.

Report: same folder, `narrative-zero-cost-pipeline-p2_REPORT_<dd-mm-yy>.md`, 11 headings (Task ID, Outcome, Summary, Files changed, Commits, Tests run, Tests NOT run, Deviations, Blockers, Follow-up incl. the owner steps OH-P2, Context cost).

Autonomy: commit and push after each green gate; open the PR at step 16 (non-draft), then STOP at `review`. Do NOT merge before the independent review recheck passes; then merge only with CI green on the head SHA ("api — pytest (1/2)", "(2/2)", web), and verify CI on the merge SHA.

Hot spots: keys only via env set by Import-StreamKeys for that one step, read inside the collector, never logged; 401 = skipped key, 403/418/429 rate limit = halt to 00:00 UTC; GitHub human filter and 28-day closed window, first-run backfill flagged; YouTube never search.list, quota assert <= 2,000 units; Monid ledger both windows (45/60 min, 200/UTC day), non-slot days missing never 0; list seeds stay EMPTY (YouTube, Farcaster); deploy guard words (no merge/stash/rebase/authorization/bearer/credential/password, no literal https://, even in comments); if the existing github_dev StoreSpec kind cannot change safely, use github_dev_ev and record it.
