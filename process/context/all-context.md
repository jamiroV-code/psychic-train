# my_site - All Context

Last updated: 2026-12-24. This is the root context router. Read it first, pick the smallest relevant doc from the tables
below, then load only that. It is not the full knowledge: follow its routes.

Current observed state (branch, commit, validator results): current-state.md. Task registry and
board: `process/MASTER-PLAN.md`. Decisions: decisions.md.

---

## What This Project Is

A personal market tracker for one trader, reached only over Tailscale: data, not verdicts. The approved
big upgrade adds research and order parts beside it; none of that is built yet. Direction, invariants
and non-goals: north-star.md.

## How This File Works (the `all-*.md` Convention)

Each group directory (`data-sources/`, `planning/`, `tests/`) has one `all-{group}.md` entrypoint. Root
docs sit directly in `process/context/`. Pick the smallest doc that fits the task; never load the whole
tree. History only, never by default: context-changelog.md.

## Current Root Entry Points

<!-- The two tables below (Root Entry Points + Context Groups) are GENERATED from each
     context doc's frontmatter by `discover-context.mjs --emit-routing`. Do NOT hand-edit
     between the GENERATED markers — your edits will be overwritten on the next rebuild.
     To change a row, edit the owning doc's frontmatter (description / keywords) and re-emit.
     `--check-routing` fails lint if this block drifts from the frontmatter on disk. -->

<!-- GENERATED:routing -->
| File | Read when |
|---|---|
| `process/context/all-context.md` | any substantial planning, research, review, or implementation task |
| `process/context/data-sources/all-data-sources.md` | Market-data providers, free-tier limits, licensing, and analytics library choices |
| `process/context/planning/all-planning.md` | Big upgrade build order and spec map; plan-shape calibration, SIMPLE vs COMPLEX conventions, planning references |
| `process/context/tests/all-tests.md` | Test runners, commands, verification order, debugging reference, and known gaps |

## Current Context Groups

| Group | Entry point | Scope |
|---|---|---|
| `data-sources/` | `process/context/data-sources/all-data-sources.md` | Market-data providers, free-tier limits, licensing, and analytics library choices |
| `planning/` | `process/context/planning/all-planning.md` | Big upgrade build order and spec map; plan-shape calibration, SIMPLE vs COMPLEX conventions, planning references |
| `tests/` | `process/context/tests/all-tests.md` | Test runners, commands, verification order, debugging reference, and known gaps |
<!-- /GENERATED:routing -->

## Task Routing Table

| If the task involves... | Load first | Then load |
|---|---|---|
| product scope, a page's purpose, whether a feature belongs | `all-context.md` | north-star.md, then decisions.md |
| what is true right now (branch, commit, tests, validators) | `all-context.md` | current-state.md (check its staleness rule) |
| any step of the big upgrade (R, O, 1 to 12, V, Q, C, ops, momentum) | `all-context.md` | `planning/big-upgrade-map.md`, then only that step's spec |
| what to work on next, task status, lanes | `all-context.md` | `process/MASTER-PLAN.md` |
| why something was decided | `all-context.md` | decisions.md |
| adding or removing something temporary (shadow mode, compatibility shim, one-time script) | `all-context.md` | retirement-ledger.md (D-50) |
| architecture, layout, stack, runtimes or data flow | `all-context.md` | architecture.md |
| adding a new page, router, chart, dataset, database, or collector (CI fitness contract) | `all-context.md`, architecture.md | operating-instructions.md, `api/tests/tooling_guards/test_freshness_coverage_guards.py`; a new feed also `test_audit_coverage_guard.py` (Step R audit before its writes) |
| commands, test tiers, worktree/branch/merge rules | `all-context.md` | operating-instructions.md |
| sourcing a new dataset: REA findings, scrapling, scrape approval | `all-context.md`, `data-sources/all-data-sources.md` | the section 'New dataset workflow' there |
| picking or changing a market-data provider | `all-context.md`, `data-sources/all-data-sources.md` | the provider's own docs |
| adding or changing an indicator / statistical method | `all-context.md`, architecture.md | `data-sources/all-data-sources.md`, the feature `_GUIDE.md` |
| charting work | `all-context.md`, architecture.md | `process/features/charting-indicators/_GUIDE.md` |
| pair / cointegration work | `all-context.md` | `process/features/cointegration-screener/_GUIDE.md` |
| regime or cycle work | `all-context.md` | `process/features/cycle-regime/_GUIDE.md` |
| Pair Trading or Timeline work | `all-context.md` | `process/features/pair-trading/_GUIDE.md` |
| on-chain work | `all-context.md` | `process/features/onchain-activity/_GUIDE.md` |
| narrative / mindshare work | `all-context.md`, `data-sources/all-data-sources.md` | `process/features/narrative-mindshare/_GUIDE.md` |
| data reliability / self-healing feeds (Step R) | `all-context.md`, architecture.md | `process/features/data-reliability/_GUIDE.md` |
| creating a new plan | `all-context.md`, `planning/all-planning.md` | the example PRD that matches the plan size |
| testing or verification | `all-context.md`, operating-instructions.md | `tests/all-tests.md` |
| fresh checkout to populated cache / manual refresh runbook | `all-context.md` | `api/scripts/BOOTSTRAP.md` |
| deploying to the home PC, `SCREENER_DATA_ROOT`, DPAPI Telegram & watchdog | `all-context.md`, operating-instructions.md | `deploy/README.md` |
| omp (PC planner agent) setup, git flow on the PC, PC sync scripts | `all-context.md` | omp-setup.md, then `scripts/pc-sync/README.md` |
| Master Planner posture, worker envelope, report template | `all-context.md` | `process/development-protocols/master-planner.md` |
| history of a change or a past finding | `all-context.md` | context-changelog.md |
| context maintenance | `all-context.md` | run `vc-audit-context` after edits |

## Context Group Lifecycle

Context groups are durable knowledge domains, not feature folders. Create a group when a topic has
3+ durable docs, a single doc passes roughly 800 lines with separable subtopics, agents repeatedly
need only one slice of a large file, or the topic maps to a stable operational domain (tests, infra,
UI, workflows). Do not create one for temporary reports, plan or execution artifacts, or
feature-specific content (that belongs in `process/features/...`). Move or split one group at a
time and run the `vc-audit-context` skill after every context organization change.

## Naming Convention

There are no `README.md` files inside `process/context/`. Canonical entrypoints use `all-*.md`:
root `process/context/all-context.md`, group `process/context/{group}/all-{group}.md`. Root docs
use a kebab-case name and carry frontmatter (`name: context:<slug>`, `description`, `keywords`,
`date`).

## Context Update Protocol

When durable project knowledge changes:

1. update the smallest relevant context file (current facts go to current-state.md, decisions to
   decisions.md, history to context-changelog.md)
2. update this file if routing, ownership, naming, or groups changed
3. update the owning `all-{group}.md` entrypoint when a group exists
4. run `vc-audit-context`

## Repository Structure

Top level: `web/` (Next.js app, Svelte chart islands, Playwright e2e), `api/` (FastAPI: routers, analytics, provider adapters, `FreshnessSupervisor`, Parquet/DuckDB cache and SQLite WAL stores, models, scripts, tests), `deploy/` (single-checkout home-PC PowerShell launchers, `migrate-data-root.ps1`, `set-telegram-key.ps1`, `watch-api.ps1`, `pair-trading/`, `systemd/`), `.github/workflows/` (`ci.yml` only, D-36), `process/` (agent harness: context, protocols, plans, `MASTER-PLAN.md`, archive index), `.claude/`, `.codex/`, `.agents/` (agent and skill surfaces).

Routes span all 11 app pages (`/`, `/screener`, `/equities`, `/regime`, `/bitcoin-context`, `/narrative`, `/pairs`, `/pairs/[a]/[b]`, `/onchain`, `/perp`, `/pair-trading`, `/pair-trading/pair`) plus `/system`, all sharing root `<FreshnessProvider>`, `<FreshnessStrip />`, and per-chart `<ChartStatus />`. The private site at `http://100.112.66.11:3000` (API `:8000`) runs in a single canonical checkout (`C:\Users\jamir\Documents\my_site`) with external runtime storage under `SCREENER_DATA_ROOT` (`C:\Users\jamir\AppData\Local\my_site\data`) and DPAPI-protected Telegram credentials (`telegram.dat`) loaded only by `mysite-api` and `mysite-watch-api`. Route to current-state.md for what runs now, architecture.md for runtime boundaries and the Platform Integration Contract, operating-instructions.md for run/deploy commands, tests/all-tests.md for current gates, and `deploy/README.md` for Windows/Linux operations.

Detailed layout per folder: architecture.md (Repo layout).

## Technology Stack

- Backend: Python 3.12, FastAPI, uvicorn, managed by `uv`; pandas, numpy, pandas-ta-classic,
  statsmodels, pydantic, httpx, ccxt.
- Frontend: Next.js 15 App Router, React 19, TypeScript, Tailwind 4 with Skeleton, managed by
  `pnpm`; charts are Svelte 5 islands with LayerChart, built by vite.
- Storage: Parquet files read with DuckDB through `api/data/cache.py`; no database server.
- Tests: pytest (`api/`), vitest and Playwright (`web/`); CI runs pytest, vitest, `tsc` and the
  island build.
- Deployment: the user's home PC, reachable only over Tailscale.

Runtimes and boundaries: architecture.md. Commands: operating-instructions.md.

## Key Patterns and Conventions

One source of numerical truth (Python computes, the web renders), providers behind adapters, free
tiers as a constraint, numbers never silently wrong, data not verdicts. Full text: architecture.md
(Patterns and invariants). Naming: kebab-case in `web/`, PascalCase components, snake_case in
`api/`.

## Environment and Configuration

Env and config names (values never in git), and the deploy variables: operating-instructions.md.
The example env file at the repo root lists names only.

## Settled Choices

No owner decision is open (24-12-26). Do not reopen these silently; the reasons are in decisions.md.

| Subject | Choice |
|---|---|
| Direction | Personal tracker, data not verdicts; approved upgrade parts in north-star.md |
| Crypto prices | ccxt (Hyperliquid), no key |
| Liquidity and regime input | LiqTide endpoint and a FRED-based reproduction, both in use |
| Equities | London Strategic Edge, private use only, never redistributed |
| Narrative data | Weighted free sources, v4 weights live; feature guide and D-22 to D-31 |
| Storage | Parquet read with DuckDB, SQLite for state; the research lake comes with Step 1 (D-39) |
| Tests | pytest, vitest, Playwright; tiers RT0 to RT4 in operating-instructions.md |
| Host | The owner's Windows PC over Tailscale; a Linux laptop later (D-43) |
| Packages | pnpm (web), uv (api) |

## Open Questions

- `layer 2 crypto` / `l2s` pytrends values read 0.0 every night; `pytrends-blended/rwa` once wrote 0.0 as
  `fresh` (registry T26). Partial-hour zeros are fixed; whether that explains these series is not re-checked.
- Hyperliquid's apparent daily-history floor (~2020-08-19) is unverified.
- The 2017 leg-boundary backtest window has no usable composite coverage before 2018-01-11.
- The full-vs-reduced liquidity composite comparison waits on the LiqTide archive growing.
- One of six regime components still differs from LiqTide's published value; not root-caused.

## References

Older versions of this file, its references and scan notes: git history and context-changelog.md.
