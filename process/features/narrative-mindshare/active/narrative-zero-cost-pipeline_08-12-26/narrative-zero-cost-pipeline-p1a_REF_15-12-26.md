ROLE: WORKER
You are a WORKER in the direct lane. Do not orchestrate, and do not spawn sessions or subagent chains. Load only the files listed below. This overrides any orchestrator wording in CLAUDE.md, AGENTS.md or elsewhere.

Agent: the owner's builder is a Gemini agent (as for P0). Read AGENTS.md (repo root) first: its role block and the owner's standing permissions bind you. Claude-only items there (subagents, skills, slash commands, model names) do not apply to you.

Workspace: your own clone or worktree of jamiroV-code/psychic-train on the task branch.
- Never cd into, edit, pull, build or restart anything in the owner's live checkout.
- `uv run --project api --frozen` builds the clone's own environment.
- Run only git, gh, the plan's test commands and the pre-merge commands. Never run the bot, a refresh script, the launcher, a scheduled task, the probe scripts, or anything that calls a provider.
- For gh, pass -R jamiroV-code/psychic-train. If you cannot push or open the PR, stop and report.
- Run `grep`/`wc`/`sed` commands in Git Bash.

Line endings (first thing, before any edit): `git config core.autocrlf input`. Every file you write uses LF. Before every commit, `git diff --stat` must equal `git diff --ignore-cr-at-eol --stat`. Any byte-hash pin hashes CRLF-normalised bytes. This was a P0 review blocker.

Task: narrative-zero-cost-pipeline-p1a. Build P1a (keyless market sources: perp open interest and DEX activity, collect and register only) exactly as the plan says: WP0 to WP7, steps 1 to 56, one branch, one PR.
- No scoring change and no discovery.json edit; v4 scoring is P3.
- v3 numbers, records and the /discovery payload stay byte-identical.

Acceptance:
- Every step gate and the plan's pre-merge commands pass on the PR head, and CI is green on the head SHA.
- The report names the proving test (or owner check OH-P1a-01 to OH-P1a-04) for each AC the plan maps.
- Every changed file is in the plan's Touchpoints.

Owned files:
- Exactly the production and test files of the plan's Touchpoints section, each only in the steps that name it. This includes the named pin moves (steps 8, 12, 41, 43, 45), which keep exact equality.
- process/context/all-context.md and process/context/tests/all-tests.md (step 48 only).
- In the task folder: your REPORT and VALIDATE-CONTRACT files, the two probe scripts of step 3, and the plan's "Last completed step" line.

Forbidden:
- api/data/discovery.json.
- The existing `hyperliquid_volume` store and its writer's behaviour.
- Any write under the perp cache, and the dataset id `perp_positioning`.
- Any existing row of api/data/pair_trading/budget_shares.json and sources.json. Step 12 adds two new budget rows and step 9 one new pending source row, nothing else.
- Approving any sources.json row: that is the owner's terms record (A-02).
- api/data/llm_onboarding.json and api/data/coin_onboarding.json.
- The committed frozen records under api/data/cache/attention/signals/.
- web/**, .github/**, scripts/**.
- deploy/** except the launcher change of step 43.
- CLAUDE.md, AGENTS.md, process/MASTER-PLAN.md, process/context/current-state.md.
- Every other task-folder file (SPEC, RESEARCH, INNOVATE files, results-*.tsv, the P0 files, this REF).

Branch: claude/narrative-p1a-market (on origin, carrying the plan; check it out, do not create another).
- It is based on the P0 head. P0 is PR #297.
- If #297 is merged when you start, first merge origin/main into this branch. Never rebase or force-push.
- If #297 is not merged yet, build on the branch as it is, and merge origin/main after #297 merges, before step 52.

Read:
1. AGENTS.md first.
2. The plan, by section: process/features/narrative-mindshare/active/narrative-zero-cost-pipeline_08-12-26/narrative-zero-cost-pipeline-p1a_PLAN_15-12-26.md (it is large; get line ranges with `grep -n '^## \|^### ' <plan>`).
   - At start: Overview, Owner pins, the Implementation Checklist conventions paragraph, WP0, Phase Completion Rules, and Resume and Execution Handoff.
   - Before each package: only that package's section.
   - When a step cites them: Architecture Notes (incl. Deviations X-1 to X-11), Data Flow, Touchpoints, Public Contracts, Risks (Morning budget), Failure Modes, Verification Evidence, SPEC Gaps.
   - The SPEC and INNOVATE-P1 (same folder) only when a step's text is not enough.
3. all-context.md and all-tests.md only at step 48.

Note every extra file you open in report heading 11.

Owner question that blocks part of the work: OQ-P1a-1 (the `dex-contracts` batch card) blocks ONLY steps 36 to 38.
- Build steps 1 to 35 and 39 to 56 without waiting.
- If the owner has not answered by step 52, stop at `review` and ask.
- If the owner defers it, follow the plan's defer branch: skip steps 36 to 38, mark them not applicable, keep `proposal=none`.

Tests:
- Tests first, seen red before the edit; earlier gates stay green.
- PYT = `uv run --project api --frozen python -m pytest`. $PARITY = the three v3 parity files in every gate.
- Tests exercise the REAL wiring: the runner passes the right arguments, and the real overlay and sources loaders run on committed files. Fakes alone are not enough; these were P0 review blockers.
- Step 5 records the baseline OUTSIDE the git tree.
- The full suite runs once, at step 52 (budget: 1).
- Never skip, xfail or delete a test to get green. Rewritten tests keep their names, and pins keep `==`.

Retry budget: 2 fix cycles. The same failure twice stops.

Report:
- Same folder, narrative-zero-cost-pipeline-p1a_REPORT_<dd-mm-yy>.md, using the 11-heading template: 1 Task ID, 2 Outcome (done | partial | failed), 3 Summary (10 lines or fewer), 4 Files changed, 5 Commits, 6 Tests run (command, result, UTC time, SHA), 7 Tests NOT run (and why), 8 Deviations, 9 Blockers, 10 Follow-up, 11 Context cost.
- Update it after every package and set the plan's "Last completed step".
- Before the first code edit, write narrative-zero-cost-pipeline-p1a_VALIDATE-CONTRACT_<dd-mm-yy>.md: the gate list from this envelope and the plan.

Stop and report at `review` if: an irreversible or outward-facing action, scope expansion, an unverifiable condition, or any doubt.

Autonomy:
- Commit after each green package gate and push the task branch.
- Open the draft PR after WP1. Mark it ready when the step 52 gates pass.
- At step 53, request the independent review in report heading 9 and stop at `review` until the owner brings the findings back. You do not run your own reviewer.
- Fix every finding.
- Merge under the standing owner permission only when every merge gate is evidenced, then verify CI on the merge SHA.
- The PR description carries the step 51 switch-on procedure and the owner checks of step 50.
- No deploy step, deletion, spend or live probe.

Hard rules (never broken):
- No push to main, no force-push, no PR bypass.
- No live provider call from any test: every new test file carries the autouse deny_network fixture.
- No secrets in files, commits, prompts or logs.
- Never touch the owner's live checkout or run scripts/pc-sync/sync-main.ps1.
- No live probe; the owner runs P-05 and P-06.
- $0.
- No new SQLite or DuckDB connection.
- No os.replace( or .to_parquet( outside cache.py.
- New code uses cache.cache_root(), never CACHE_ROOT.
- Naming is collected_at/backfilled/method, never first_seen.
- A scope-changing finding goes back to the owner, never into the code.

Hot spots (most PVL findings):
- **418 and 429 are never retried.** `retry_statuses=(500, 502, 503)`. The first 418 or 429 raises `SourceStopped`, and `LedgerRefused` becomes `SourceStopped`. A Binance 418 bans the IP for Pair Trading too.
- **The launcher's per-source gate branch** is a leading `if (...) { ...; continue }` BEFORE the `$socialEnabled` skip. The gate logs are named gate_perp_oi and gate_dex_activity.
- **Store names in `web_evidence.commit_points(...)`** are string literals or module constants, never a variable; the AST guard enforces this.
- **Explicit `positive=True`** for OI, DEX, ratios and hl_volume_ctx (the code default is False). Funding uses `signed=True`, threaded through both commit_points branches.
- **Pin moves:**
  - test_budget.py `P1A_SHARES`
  - `RUNNERS`
  - the sources panel row list
  - `SOURCE_SETS`
  - `KNOWN_LAG_DAYS` stays equal (no new `known_lag_days` argument)
- **Scaled tickers** go through `tradeable_markets.ALIASES`, with the scale recorded. Never `f"{sym}USDT"`.
- **DexScreener:** count only pools whose base token is the contract (case-insensitive on EVM, exact on base58 chains), with liquidity of at least 50,000, deduplicated by pair address.
- **Hyperliquid:** the POST goes through `get_with_retry(method="POST", json=...)`, so the ledger counts it.
