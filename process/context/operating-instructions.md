---
name: context:operating-instructions
description: "Day-to-day operating rules: dev, test, build and deploy commands, env names, risk-tier test rules RT0-RT4, branch/worktree/merge rules, session start and end checklist."
keywords: commands, run, dev, test, build, deploy, pytest, vitest, playwright, tsc, uv, pnpm, risk tier, test policy, branch, worktree, merge, commit, session start, session end, env
date: 06-12-26
---

# Operating Instructions

**Run the API with `uv run --project api`, the web app with `pnpm --filter web`; choose tests by risk tier (RT0-RT4); work on branches and PRs, and keep the PC `main` fast-forwarded from GitHub at least daily. Agents may merge their own PRs under the standing owner gates.** Full test detail: `process/context/tests/all-tests.md`. Worker and merge protocol: master-planner.md.

## Commands

| Task | Command |
|---|---|
| Install web deps (fresh checkout) | `cd web && pnpm install --frozen-lockfile` (inside `web/`, never the repo root) |
| Run API (dev) | `uv run --project api uvicorn api.main:app --reload --host 127.0.0.1 --port 8000` |
| Run web (dev) | `pnpm --filter web dev` |
| Backend tests | `uv run --project api pytest api/ -q` (network tests opt-in: `-m integration`). Runs in parallel by default (pytest-xdist via `addopts`): every core on CI, half the cores elsewhere so the PC keeps headroom for the live site; `PYTEST_XDIST_AUTO_NUM_WORKERS=<k>` sets the count, `-n 0` runs one process (pdb, one quick test). Agents: add `--tb=short --no-header -rfE` and read only the tail (`2>&1 | tail -n 60`): the pass dots, headers and long tracebacks are tokens with no information; open the full traceback of one failing test only when the short one is not enough. |
| Frontend unit tests | `pnpm --filter web test` |
| Typecheck | `pnpm --filter web exec tsc --noEmit` |
| Chart islands | `pnpm --filter web build:islands` |
| Full web build | `pnpm --filter web build` (islands, then `next build`) |
| E2E | `cd web && pnpm test:e2e` (cloud container: set `PLAYWRIGHT_CHROMIUM_PATH` first, see all-tests.md) |
| Populate caches | runbook `api/scripts/BOOTSTRAP.md` |

**Deploy (user's home PC, Tailscale only, consolidated 06-12-26):** Single-checkout topology out of `C:\Users\jamir\Documents\my_site` with external `SCREENER_DATA_ROOT` (`DataRoot = 'C:\Users\jamir\AppData\Local\my_site\data'`, `CacheRoot = 'C:\Users\jamir\AppData\Local\my_site\data\cache'` in `%LOCALAPPDATA%\my_site\deploy.psd1`; legacy `%LOCALAPPDATA%\my_site\perp-site` retired). See `deploy/README.md`:
- **Tasks (`deploy\register-tasks.ps1 [-IncludeCollector] [-IncludeWatchdog]`):** Registers core `mysite-api` (FastAPI + `FreshnessSupervisor`) and `mysite-web` (`next start`), plus optional `mysite-collector` (paused by default: `"due for fixing - choice by creator"`) and `mysite-watch-api` (`watch-api.ps1` every 2m running `probe_api_health.py` + `Stop-ApiPortListener`), and unregisters retired legacy tasks (`mysite-htf-refresh`, `mysite-perp-collector`, `mysite-route-feeder`).
- **Pair Trading tasks (`deploy\pair-trading\`):** `register-collector-task.ps1 -RepoRoot <canonical> -CacheRoot <DataRoot>\cache` (`mysite-pair-collector`) and manual `register-archive-task.ps1 -RepoRoot <canonical> -CacheRoot <DataRoot>\cache` (`mysite-pair-archive`, kept out of `register-tasks.ps1`). `start-api.ps1`, `start-web.ps1`, and `watch-api.ps1` explicitly clear `$env:PAIR_TRADING_COINGECKO_DEMO_KEY`.
- **Telegram DPAPI & data migration:** `deploy\set-telegram-key.ps1` encrypts `%LOCALAPPDATA%\my_site\telegram.dat` (inherited **only** by `start-api.ps1` and `watch-api.ps1`, never `start-web.ps1`, `start-collector.ps1`, `deploy.psd1`, or `deploy/pair-trading/*.ps1`). `deploy\migrate-data-root.ps1` (`-DryRun` first) refuses running `mysite-*` tasks, active ports, and `ReparsePoint` junctions, and runs non-destructive `robocopy /E /COPY:DAT /DCOPY:T /XJ`.
- **24/7 Linux templates:** `deploy/systemd/mysite-{api,web,collector}.service` (`SCREENER_DATA_ROOT=/var/lib/my_site`, `0600` outside-repo `EnvironmentFile=`).
- Normal PC `main` sync remains fast-forward-only; no Funnel, port forwarding, or `0.0.0.0`.

**Env names** (values never in git): `SCREENER_DATA_ROOT`, `SCREENER_CACHE_ROOT`, `SCREENER_DISABLED_SYSTEMS`, `TELEGRAM_BOT_TOKEN`, `TELEGRAM_CHAT_ID` (DPAPI/`EnvironmentFile=` only), `LSE_API_KEY`, `PAIR_TRADING_COINGECKO_DEMO_KEY` (collector/archive only), `REDDIT_CLIENT_ID`, `REDDIT_CLIENT_SECRET`, `LIQTIDE_ATTRIBUTION_URL`, `API_BASE_URL`, `API_PORT`; deploy also sets `SCREENER_CORS_ORIGINS` and `NEXT_PUBLIC_API_BASE_URL`.

## Risk-tier test rules (RT0-RT4)

RT = risk tier; T# is always a registry task. Run once, after the last edit, from the repo root.

| Tier | Change type | Required | Not required |
|---|---|---|---|
| RT0 Docs / low | markdown, process files, comments | `validate-plan-artifact.mjs <plan>` for plans; `validate-context-discovery.mjs` for context edits; `git diff --check` | pytest, vitest, Playwright |
| RT1 Localized UI | one component or page in `web/` | `pnpm --filter web test` (affected file, then suite); `pnpm --filter web exec tsc --noEmit` | pytest; Playwright unless a route or flow changed |
| RT2 Localized backend | one module or router in `api/` | `uv run --project api pytest <touched test file>`, then `uv run --project api pytest api/ -q` once | vitest, Playwright |
| RT3 Shared logic | `cache.py`, response models, adapters used by 2+ routes | `uv run --project api pytest api/ -q`; `pnpm --filter web test`; `pnpm --filter web exec tsc --noEmit`; `cd web && pnpm build:islands`; contract snapshots unmodified | Playwright unless a route changed |
| RT4 High risk | auth, secrets, schema, public API, deploy/runtime, destructive data ops | all of RT3 + `cd web && pnpm test:e2e` + evidence pack (`vc-risk-evidence-pack`) + user acceptance or a recorded agent-probe | none |

Validator scripts live under `.claude/skills/*/scripts/`. `web/tsconfig.tsbuildinfo` is untracked and ignored (T20, `54157e2`); `tsc` may still write it locally, harmless. Add `--incremental false` to avoid it. A clone that still has it tracked and modified: `git checkout -- web/tsconfig.tsbuildinfo` once before pulling. Set `UV_FROZEN=1` so `uv run` never rewrites `uv.lock`.

**Test budget:** full-suite runs RT0 0, RT1/RT2 1, RT3 2, RT4 2 plus one vc-tester confirmation.

**Bounded retry:** a worker gets at most 2 fix cycles per failing gate, then `blocked` or `needs_input`; the 10-cycle EVL ceiling in CLAUDE.md is the outer bound only. The same failure (same test or gate id and same first error line) in two consecutive runs stops the loop at once as `blocked` or `needs_input`, reported in heading 9. One isolated re-run may classify a flake; log it as a backlog note, never retry it again.

**No re-run of unchanged tests:** record each run in report heading 6 with command, result, UTC time and commit SHA. Before re-running a command, run `git diff --quiet <sha-of-the-last-run> HEAD -- <paths the task touched>`; exit 0 and a clean `git status --porcelain` for those paths means skip and cite the recorded run. A tester confirms from heading 6 and CI instead of re-running unchanged suites.

**CI Fitness Guard Obligations (new feature / page / DB / collector):** Any PR adding a page (`web/app/**/page.tsx`), chart (`*Chart.tsx`), router (`api/routers/*.py`), dataset, collector, or database store must satisfy `api/tests/tooling_guards/test_freshness_coverage_guards.py` and `web/lib/__tests__/freshness-coverage-guard.test.ts` (see `architecture.md` → *Platform Integration Contract*). Run `uv run --project api python -m pytest api/tests/tooling_guards/test_freshness_coverage_guards.py -q` and `pnpm --filter web test -- lib/__tests__/freshness-coverage-guard.test.ts` before review.

Live-provider checks are user-PC steps (container egress is blocked). CI (`ci.yml`) runs pytest, vitest, `tsc` and the island build; it has no e2e or lint job.

## Branch, worktree and merge rules

- **Default:** the Master Planner and direct user work commit/push on task branches and open PRs when requested. Nobody pushes directly to `main`; daily data workflows are the only direct-push exception. A responsible agent/session may merge its own eligible PR under the standing owner authorization after all gates pass; see AGENTS.md and master-planner.md.
- **Workers:** use `claude/<task-id>-<slug>`, one branch per task. Open a PR (draft until ready); the responsible session may mark it ready and merge after the exact-head CI, task gates, independent review, overlap and mergeability checks pass. No further confirmation is needed. Any diff touching CLAUDE.md or AGENTS.md still stops for the user's diff check.
- **Daily PC sync:** GitHub `main` is canonical. `scripts/pc-sync/sync-main.ps1` is scheduled every 15 minutes and must successfully fast-forward at least once per day. It pulls only on a clean `main`; if it skips for dirty or diverged state, preserve the work and surface the blocker—never discard local changes.
- **Worktrees:** git worktrees exist only on the user's PC and are user-driven. Cloud sessions are isolated by container plus branch. No session removes a worktree. On the owner PC omp may create isolated checkouts when `task.isolation.enabled` is on; they follow the same branch and PR rules; see omp-setup.md.
- **Branch deletion:** only worker task branches whose PR is merged and verified, under the 02-10-26 standing consent, with an Approvals Log row in `process/archive/index.md` first. Every other branch needs per-branch user approval. Measured 03-10-26: a cloud session cannot delete branches (git push --delete fails, REST DELETE returns 403 from the proxy, no MCP tool); the user deletes.
- **Shared files** (`.gitignore`, all-context.md, CLAUDE.md): one owning lane at a time.
- **Commits:** conventional prefix (`feat|fix|docs|spec|process|phase|chore|refactor|test`).

## Session start and end

Start: read your role's entry set (master-planner.md); check current-state.md for staleness; read the task row in `process/MASTER-PLAN.md` and the task brief; confirm owned files.

End: refresh current-state.md (planner only); update the registry row (planner only); write the report; commit or list any uncommitted work.
