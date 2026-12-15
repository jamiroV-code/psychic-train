ROLE: WORKER
You are a WORKER (direct lane): do not orchestrate or spawn sessions; load only the files listed.

Agent: Gemini. AGENTS.md's role block and owner permissions bind you; its Claude-only items do not.

Same session as P1a: start only after P1a is done (PR #300 merged, CI green on the merge SHA). This envelope replaces the P1a one; P1a files and instructions no longer apply. Workspace: a NEW worktree `~/Documents/my_site-narrative-p1b` on the task branch; never reuse an older folder.
- Run only git, gh, the plan's test and pre-merge commands. Never run the bot, a launcher, a scheduled task, the seeding or probe scripts, or anything that calls a provider.
- gh: pass -R jamiroV-code/psychic-train; if you cannot push or open the PR, stop. grep/wc/sed run in Git Bash.

Line endings (first thing, before any edit): `git config core.autocrlf input`. Write LF only; before every commit `git diff --stat` equals `git diff --ignore-cr-at-eol --stat`.

Task: narrative-zero-cost-pipeline-p1b. Build P1b (keyless voice sources: Telegram public channel previews and news_gov = RSS/newsletters, Discourse forums, Hacker News; collect and register only) exactly as the plan says: WP0 to WP7, steps 1 to 58, one branch, one PR.
- Execution order is 1-31, 38, 32-37, 39-58 (step 38 creates the list kinds the collectors need).
- No scoring change, no discovery.json edit; v3 stays byte-identical.

Acceptance:
- Every step gate and the plan's pre-merge commands pass on the PR head, and CI is green on the head SHA (after PR #301 merges: both "api — pytest (1/2)" and "(2/2)").
- The report names the proving test or owner check per AC; every changed file is in Touchpoints.

Owned files:
- Exactly the production and test files of the plan's Touchpoints section, each only in the steps that name it, including every "Pin move (named, same step)", which keeps exact equality.
- The two new deploy scripts and the launcher edits of steps 45 and 46 only.
- process/context/all-context.md and process/context/tests/all-tests.md (step 51 only).
- Task folder: your REPORT and VALIDATE-CONTRACT, the step 8 probes, the step 50 SPEC amendment, the plan's "Last completed step".

Forbidden:
- api/data/discovery.json and the frozen records under api/data/cache/attention/signals/.
- Any existing row of api/data/pair_trading/budget_shares.json and sources.json (the plan adds new rows only).
- Approving any sources.json row (the owner's terms record).
- api/data/llm_onboarding.json, api/data/coin_onboarding.json, the bot mode.
- Any write under the perp cache.
- web/**, .github/**, top-level scripts/**.
- deploy/** except steps 45 and 46.
- CLAUDE.md, AGENTS.md, MASTER-PLAN.md, current-state.md; every other task-folder file (PLAN body, LISTS).

Branch: claude/narrative-p1b-voices (on origin; it carries the plan and lists). It is based on the P1a head: first merge origin/main into it (P1a is in main). Never rebase or force-push.

Read:
1. AGENTS.md first.
2. The plan, by section: process/features/narrative-mindshare/active/narrative-zero-cost-pipeline_08-12-26/narrative-zero-cost-pipeline-p1b_PLAN_15-12-26.md (147 KB; get line ranges with `grep -n '^## \|^### ' <plan>`).
   - At start: Overview, Owner pins, Decisions taken, the Implementation Checklist conventions, WP0, Phase Completion Rules, and Resume and Execution Handoff.
   - Before each package: only that package's section.
   - Other sections only when a step cites them.
3. The LISTS file (same folder) at steps 3, 13 and 38 only: copy its three json blocks byte-for-byte.
4. SPEC/INNOVATE-P1 only when a step's text is not enough; context docs only at step 51.

Note every extra file you open in report heading 11.

Owner questions: OQ-P1b-1 to OQ-P1b-3 are listed in the plan. Build the recommended answers (night slot, switch-on bars, terms through the list cards). If the owner changes one, the planner sends a patch; no step waits on the owner.

Tests (owner rule, 15-12-26):
- Tests first, red first; earlier gates stay green.
- After each step, run ONLY the test files that step touched, plus $PARITY where the gate names it. Do not run the full suite per step.
- PYT = `uv run --project api --frozen python -m pytest --tb=short --no-header -rfE`; read only `2>&1 | tail -n 60`. $PARITY = the v3 parity trio.
- Full suite once, at step 55; CI runs it on every push.
- Parametrize ids are fixed strings (no uuid4, no random, no time): pytest-xdist is on.
- Tests exercise the REAL wiring. Steps 32 to 37 call `run(...)` directly; the through-`main` runner tests are in step 43. Gate tests use a real temp sources.json with ids that exist in the committed file; never spy on or patch `gated_client`, and never patch the function under test.
- Never skip, xfail or delete a test to get green; pins keep `==`.

Retry budget: 2 fix cycles. The same failure twice stops.

Report:
- Same folder, narrative-zero-cost-pipeline-p1b_REPORT_<dd-mm-yy>.md, using the 11-heading template: 1 Task ID, 2 Outcome (done | partial | failed), 3 Summary (10 lines or fewer), 4 Files changed, 5 Commits, 6 Tests run (command, result, UTC time, SHA), 7 Tests NOT run (and why), 8 Deviations, 9 Blockers, 10 Follow-up, 11 Context cost.
- Update it after every package; set the plan's "Last completed step". Before the first code edit, write narrative-zero-cost-pipeline-p1b_VALIDATE-CONTRACT_<dd-mm-yy>.md (the gate list).

Stop at `review` on any irreversible or outward action, scope expansion or doubt.

Autonomy:
- Commit and push after each green package gate.
- Open the draft PR after WP1. Mark it ready when the step 55 gates pass.
- Then request the independent review (report heading 9) and stop at `review` until the owner brings the findings. No own reviewer.
- Fix every finding.
- Merge only when every merge gate is evidenced; then verify CI on the merge SHA.
- The PR description carries the switch-on procedure and owner checks, incl. the bot `live` mode fact.
- No deploy step, no task registration, deletion, spend or live probe.

Hard rules (never broken):
- No push to main, no force-push, no PR bypass.
- No live provider call from any test: every new test file carries the autouse deny_network fixture.
- No secrets in files, commits, prompts or logs. The night launcher never reads Telegram credentials.
- Never touch the owner's live checkout or run scripts/pc-sync/sync-main.ps1.
- $0. No new dependency: stdlib `html.parser` and `xml.parsers.expat` only; never bs4, lxml or ElementTree for feeds.
- No message text, title, username or author is ever stored or logged; users are salted hashes; forwarded handles come only from `t.me/<handle>/<digits>` links.
- No new SQLite/DuckDB connection beyond the notifier test; no os.replace( or .to_parquet( outside cache.py; use cache.cache_root().
- Naming is collected_at/backfilled/method, never first_seen.
- A scope-changing finding goes back to the owner, never into the code.

Hot spots (most PVL findings):
- **Hacker News:** split the UTC day into windows until `len(hits) == nbHits` and `nbHits <= 1000` (cap 8). One call never covers a busy day.
- **Feeds:** 4 MB cap on decoded bytes; DOCTYPE/ENTITY refused by the byte pre-scan and expat handlers; UTF-16/32 BOM refused; redirects never followed.
- **90% rule:** a day below 90% coverage, a failed canary or more than 20% suspended writes nothing, not even positives. A partial page set is a channel that did not reach the day start.
- **Lists:** closed `kind` set; `project` and `exchange` refused with `xk`; at most 5 news-wire, 20 aggregator. Cards apply only in bot mode `live`.
- **Callback data:** the new verb `kp` fits `CB_RE` and 64 bytes; offered kinds stored on the record.
- **Deploy scripts:** no words merge, stash, rebase, authorization, bearer, credential, password, and no literal `https://`, even in comments (glob guards). One task, two UTC triggers, a lock, late-start cut-off 06:30 UTC.
- **Store names** in `commit_points` are literals or constants; explicit `positive=True`. Every named pin move happens in its step.
