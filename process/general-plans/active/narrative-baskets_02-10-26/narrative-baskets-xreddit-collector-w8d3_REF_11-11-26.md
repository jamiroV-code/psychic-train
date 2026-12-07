ROLE: WORKER

# W8d3 local-only X account config override — execution envelope

User authorization: explicit “ENTER EXECUTE MODE” received; recommended serial workflow confirmed. The owner approved a one-task GPT-6-Luna execution-model exception after the prior Fable executor launch was rejected before work began with HTTP 429 and a 4,092,000 ms retry delay. This supersedes the earlier Fable model selection only. Independent review and all plan gates remain mandatory. User has standing authorization to sync work to GitHub and merge only when all safety conditions are met. Work only on this W8d3 slice. The user separately noted a perp stance plan is active in another session; do not inspect or edit it.

## Read set
- `AGENTS.md`
- This envelope
- `process/general-plans/active/narrative-baskets_02-10-26/narrative-baskets-xreddit-collector_PLAN_21-10-26.md` — W8d3 supplement and its exact files, tests, RT4 gates, stop conditions
- `process/context/all-context.md`
- `process/context/tests/all-tests.md`
- `process/context/operating-instructions.md`
- `process/development-protocols/master-planner.md` §9 for the worker report format

## Goal and contract
Implement the validated W8d3 supplement exactly. Runtime X account configuration comes only from ignored local sibling `api/data/attention_queries.local.json`, paired `x_accounts`/`x_accounts_db_path`, or is disabled by absence/empty config. Invalid local config fails closed for X only; Reddit keeps using owner config. Preserve owner-only `load()`/`load_merged()` behavior and tracked identity metadata. Enforce repository containment and reject directory/child symlinks and Windows junction/reparse points across every account-directory I/O path. Invalid local config must be reported consistently by health/status without exposing private paths or settings. Follow the plan for all other detailed invariants and edge cases.

## Scope
Use the exact source, test, and host-guide file list in the W8d3 plan. Do not edit other slices, the plan registry, dependencies/lockfiles, `.github/`, unrelated files, or the perp stance work. Never read or log the user's real local JSON, database, cookies, or account settings; tests and probes use temporary fixtures only. No live provider calls.

Branch: `claude/w8d3-local-x-config`.

## Ordered execution
1. Red-first tests are already added. The first console-script command hit the Windows uv trampoline failure before pytest; the updated plan uses `python -m pytest`. The module-form red-first command ran: 160 passed, 58 expected failures, 12 skipped (52 missing runtime-loader cases; 6 readiness-guard cases). Do not rerun the red-first gate.
2. Main completed the required LSP reference preflight with user-level Pyright 1.1.414 (`pyright (ready)`). Results: `web_queries.load` 52 refs; `load_merged` 10; `x_pool.read_ready` 12; `write_ready` 8; `from_config` 11; `XPool.ready_today` 3. Preserve owner-only loader callers; migrate only the runtime consumers specified by the plan.
3. The owner approved a one-task GPT-6-Luna execution exception after the Fable request was rate-limited before the worker started. Proceed with GPT-6-Luna; do not stop over model availability. No other project policy, acceptance, testing, privacy, review, or merge requirement is waived.
4. Check current working-tree changes before editing and preserve any unexpected/user-owned changes. Implement the W8d3 contract. After all source edits are complete, run the exact updated post-change focused/API/web gates once, in plan order. Build and verify the required high-risk evidence pack. Do not make a third full API run; if post-run code change invalidates final evidence, stop and report.
5. Independent Sonnet tester/reviewer runs the plan's required EVL gates on the final commit and records an explicit review decision plus adversarial scenarios. Do not perform or claim that independent review yourself.

## Safety and delivery
Never push directly to `main`. Create a local commit on the task branch only after executor gates pass; do not push/open a PR or merge before the evidence pack is complete and the independent reviewer decision exists. The Master Planner will then push/open one draft PR and may merge only when it is no longer a draft, CI is green, all task gates pass without new failures beyond the saved baseline, independent review is complete with findings fixed, and no other open PR touches the same files. Do not access live providers or disclose account data. Stop on any plan/code mismatch, unexpected user changes, out-of-scope failure, or missing prerequisite; report exact evidence rather than guessing. Save the final worker report as `narrative-baskets-xreddit-collector-w8d3_REPORT_12-11-26.md` using all 11 §9 headings. Report changed files, exact commands/results, evidence-pack paths, risks, and any blocked gates.

## Owner-approved recovery amendment (2026-11-11)

Owner approved a bounded recovery cycle after the failed executor full API run:
- Fix the W8d3 loader compatibility failure: `_runtime_config` must not assume an injected/test `load()` result has `.coins` when it only needs `.config`.
- Fix the Windows CLI guard scanner's directory exclusion so it does not scan its own tooling-guard directory because of path normalization/case differences.
- Run post-fix executor tests in a detached temporary checkout, not the user's active worktree. Do not copy ignored caches, local config, account DBs, or cookies. Set `SCREENER_CACHE_ROOT` to a fresh disposable directory for each full API/E2E run. Never inspect, restore, delete, or modify the original cache data.
- The initial recovery budget covered executor run 2 and independent tester run 3. The additional owner-approved cache-fixture recovery below supersedes that count: executor full API run 3 and independent tester run 4 must pass on the same final SHA. No fifth run without new owner approval.
- Run the remaining web, typecheck, islands build, E2E, file-set, hygiene/secret, banned-name, host-fixture, and high-risk evidence gates exactly as amended in the plan. No commit, push, PR, or merge until all executor gates pass, the five-artifact evidence pack is complete, and the independent review decision is APPROVE.

## Additional owner-approved cache-fixture recovery (2026-11-11)

The recovery focused gate passed, but isolated full API run 2 failed because the empty disposable `SCREENER_CACHE_ROOT` lacked two tracked discovery fixtures. The owner approved one additional executor full API run and the independent final run:
- Seed only tracked `attention/universe.json` and `attention/categories.json` from the detached test checkout into a fresh disposable cache root for each run. Never copy ignored/user cache data.
- Executor full API run 3 and independent tester full API run 4 must pass on the same final SHA. No fifth run or further code change without new owner approval.
- Keep the already-passed post-recovery focused gate; no source changes have followed it. Independent tester still runs its one focused gate on the final SHA.
- The active checkout cache remains untouched; no cache content inspection/restoration is permitted.

## Invalid run-3 setup attempt (2026-11-11)

A worker used PowerShell-style environment assignments in Bash; pytest started without the required `SCREENER_CACHE_ROOT`/`UV_FROZEN` environment and was canceled before a valid gate result. It was not counted as run 3. A later correctly configured run 3 passed: 3851 passed, 18 skipped, 5 deselected, 2 warnings (878.59s). The canceled attempt ran only in a disposable checkout; Main recreated that checkout and seeded root from tracked fixtures. No active-checkout cache data was accessed. Use POSIX Bash syntax `SCREENER_CACHE_ROOT=<path> UV_FROZEN=1 uv run ...`.

## Isolated frontend dependency provisioning (2026-11-11)

The detached checkout initially lacked `node_modules`. Use the canonical fresh-worktree install `cd web && pnpm install --frozen-lockfile` there only for the already-approved web/E2E gates. Do not change package manifests/lockfiles or install dependencies in the active user checkout.
- E2E has two isolated invocations to cover the full suite. Both run from `web/`, use the existing managed Chromium via `PLAYWRIGHT_CHROMIUM_PATH`, set `SCREENER_REFRESH_WORKER=0`, choose checked-safe `E2E_API_PORT`/`E2E_WEB_PORT`, and do not reuse servers. Also set `NEXT_PUBLIC_API_BASE_URL=http://127.0.0.1:<same API port>` in the test-runner environment (the web-server env alone is not enough). First, normal specs excluding only `e2e/daily-data-gap.spec.ts`: set a fresh unique `E2E_CACHE_ROOT`, then run `pnpm exec playwright test --project=chromium --grep-invert "stored daily gaps persist across cache/reload, all widths, and disappear on repair offline"`; allow normal seeders only. Second, D18: set `D18_E2E=1`, a fresh `E2E_CACHE_ROOT` named `d18-e2e-*` directly beneath system temp, then run `pnpm exec playwright test e2e/daily-data-gap.spec.ts --project=chromium --workers=1`; configured D18 seeder/guard owns fixture setup. Never use the default `screener-e2e-cache` or seed tracked API cache fixtures for E2E; do not record local executable/cache paths.
- **Invalid E2E setup attempts (2026-11-12):** First, D18 was invoked with `SCREENER_CACHE_ROOT` instead of `E2E_CACHE_ROOT` and without `D18_E2E=1`; the daily-gap test could not find `manifest.json` under the default temporary cache. Second, the normal suite used a separate API port but omitted `NEXT_PUBLIC_API_BASE_URL` from the test-runner environment; `brussels-time.spec.ts` therefore requested default port 8001 and received `ECONNREFUSED` while the isolated server listened on port 18001. Neither attempt is valid product-test evidence. Main authorized one properly aligned invocation for each mode; do not repeat either aligned invocation.
- **Aligned normal E2E result (2026-11-12):** With the test-runner API base explicitly set to the isolated server, the normal suite reported 89 tests and failed at `e2e/layout.spec.ts:238:5`: expected the unreadable-layout notice text, but `data-testid="layout-notice"` remained empty after 15 seconds. This valid assertion failure stops execution before D18 and downstream gates; no retry or source changes.
- **Owner decisions and corrected D18 rerun (2026-11-13):** The owner accepted the exact normal-suite failure at `e2e/layout.spec.ts:238:5` as a documented gap (no rerun, no fix; E2E is not fully green). A later D18 attempt (relayed by Main) timed out after 180 s waiting for `/screener`, with a Next webpack cache allocation error and an erroneous extra `CI=1`. The owner authorized exactly one corrected D18 rerun: no `CI=1`, memory checked first, no source changes. Outcome: **NOT RUN** — the memory pre-check (five samples, 10:24-10:25Z) showed about 0.82-0.88 GB free physical memory of 7.9 GB and about 0.67-0.80 GB commit headroom, clearly insufficient; the executor stopped before starting any server. No flags changed, no processes stopped, no retry. The authorized rerun is unspent; D18 and downstream gates remain outstanding.
- **Corrected D18 rerun result (2026-11-13): PASS.** The owner freed memory and said to continue. Pre-check: 2906216 KB free physical memory, 4112316 KB commit headroom; ports 18001/13100 free; `CI` unset. One invocation from `web/` in the isolated detached checkout (its `api/`, `web/`, `.gitignore` diffs hash-identical to the task branch) with `D18_E2E=1`, a fresh unique `d18-e2e-*` `E2E_CACHE_ROOT` under system temp, `E2E_API_PORT=18001`, `E2E_WEB_PORT=13100`, `NEXT_PUBLIC_API_BASE_URL=http://127.0.0.1:18001`, `SCREENER_REFRESH_WORKER=0`, managed Chromium: `pnpm exec playwright test e2e/daily-data-gap.spec.ts --project=chromium --workers=1` reported `1 passed (58.8s)`, exit code 0 (`daily-data-gap.spec.ts:18:5`, 17.4 s). The authorized rerun is spent; do not repeat. The normal-suite gap at `e2e/layout.spec.ts:238:5` stays owner-accepted and unfixed. Host/security gates resume only in a separate task; no staging or commit.

## Pre-commit scope gates

After all isolated executor tests/probes pass, stage only the exact W8d3 source, test, guide, plan, REF, report, and evidence files. Run the amended W8d3 staged-diff gates before committing:
- `git fetch origin main && git diff --cached --name-only origin/main | sort`
- `git diff --cached --check origin/main` plus the G8 secret scan
- `git diff --cached -U0 origin/main | grep -niE "xscrape|kloxeld|gunkonchi"` (only the guard's split-string constants may match)

Never stage cache, local config, DB, cookies, or unrelated changes. Commit only after all executor gates pass. No push, PR, or merge before independent review.

## Host capability stop (2026-11-13)

BLOCKED: required harmless temporary file-symlink creation from the detached final-isolation checkout failed. Command: `PYTHONDONTWRITEBYTECODE=1 UV_FROZEN=1 uv run --project api python <temporary capability probe>`. `Path.symlink_to()` raised `OSError`, Windows `winerror=1314`, `errno=22`; exit 2. Synthetic target bytes unchanged; fixtures removed. Stop immediately: no remaining host/junction probes, staged scope/hygiene gates, staging or commit. A capable host or explicit reviewer/owner bounded-gap acceptance is required; no host PASS inferred. Local config metadata only: ignored=yes, absent; no contents/ACL read. PC-sync README preserved unstaged. D18 stays passed; normal E2E `e2e/layout.spec.ts:238:5` stays owner-accepted, not a proven baseline. Independent run 4 and final security review remain pending.