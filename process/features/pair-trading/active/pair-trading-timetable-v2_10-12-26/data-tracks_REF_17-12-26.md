ROLE: WORKER
You are a WORKER: direct lane. Do not orchestrate or spawn sessions or subagents; load only the files below. This overrides any orchestrator wording elsewhere. omp does not show you CLAUDE.md; its hard rules are below.

Task: Pair Trading data tracks, three parts in one run: Part 1 T-1 unlock curation of the 55 coins without a schedule file (batch B03), Part 2 T-2 governance spaces with per-space Snapshot paging, Part 3 watch-api startup grace.
Acceptance: `pair_trading_unlock_review.py check` 0 problems; review file written; after the owner's ticks, ticked B03 entries and spaces effective; per-space paging with the burst rule tested; watch-api grace with its guard test; full api pytest green or within the known baseline; one draft PR; one short report.
Approval: this envelope is the owner's ENTER EXECUTE MODE for the data tracks (decisions D-T-1 to D-T-5 accepted, as the PLAN's phase-loop row records). It is NOT approval of any curated entry, space or watch host: those are the owner's ticks.

Branch: `claude/pt-data-tracks` on origin (`main` plus the PLAN and this envelope). Check it out; if `main` moved, `git merge origin/main` first. Do not branch again.
Where: an omp isolated checkout or a new git worktree. Never the live checkout `C:\Users\jamir\Documents\my_site`, `my_site-pair-trading`, `my_site-narrative-onboarding-a`, or anything under `C:\Users\jamir\AppData\Local\my_site\data\cache`. With no remote: add `origin` = `https://github.com/jamiroV-code/psychic-train.git`, push only your branch; `gh` needs `-R jamiroV-code/psychic-train`.

Read (F = `process/features/pair-trading/active/pair-trading-timetable-v2_10-12-26/`):
1. `F/data-tracks_PLAN_17-12-26.md`: parts, steps, decisions, checks. It names the other sections to read.
2. Only the sections the PLAN names. Normative.
3. The code each step touches. Read a file only when the step needs it.

Forbidden: the PLAN's "Untouched" list (it includes every file of PR #313, which is open); the specs, `CLAUDE.md`, `AGENTS.md`, `.github/**`, `process/context/**`, `main`.

How to work (owner rules 15-16-12-26):
- Parts in order 1, 2, 3. While waiting for the owner's ticks after step 4, go on with Parts 2 and 3; finish Part 1's approve step when the ticks arrive.
- Tests first; after each step run ONLY that step's tests; one commit per step (curation: one commit per 10 coins is fine).
- Every pytest run: `--tb=short --no-header -rfE 2>&1 | tail -n 60`; open one full traceback only if needed. Full suite once, at the end.
- Fix failing checks yourself within the PLAN (2 fix cycles per check). Stop only for: a design question the PLAN does not answer, a needed Untouched file, a check failing twice, an irreversible or outward action, free memory under 1.5 GB.

Settled points:
- Sources are the project's own pages only; never an aggregator; quote labels in the page's exact wording; when a page cannot be read, record that outcome, never guess a schedule.
- No CoinGecko value in any file, log or test output (F-3). No live provider call in any test.
- Research reads pages politely (one request at a time per host, robots respected) and stores no page body; only URL, quoted label and the fields the format asks for.
- Quality bar: every coin gets an entry or a stated outcome; no coin is skipped to save time. If one cannot be done, list it with the reason.

Hard rules:
- Never push to `main`, force-push, merge, or mark the PR ready. One draft PR titled "Pair Trading data tracks: unlock batch B03, governance spaces, watch-api grace".
- Never approve an entry, space or watch host yourself; run `approve` only with the coins the owner ticked.
- Never run tests in the live checkout. No API restart, no service or Task Scheduler change, no edit of the live config.
- No secrets in files, commits, prompts or logs.
- Never `uv sync` (use `uv run --project api`, `UV_FROZEN=1`), `pnpm add` or `pnpm update`.

Report: `F/data-tracks_REPORT_<dd-mm-yy>.md`, at most two pages: outcome, per part what was done (coins by outcome, spaces found, burst and cycle length, grace logic), checks (command, result, UTC, SHA), deviations, follow-ups. Fill the PLAN's phase-loop row.
Autonomy: commit per step, push your branch, open the draft PR without asking. Nothing outside your checkout.
