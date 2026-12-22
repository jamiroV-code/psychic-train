# my_site - All Context

Last updated: 2026-12-06 (Data Freshness, Self-Healing & Single-Checkout Cutover `RFC-000`–`RFC-005` + Pair Trading Option 1 merge `RFC-003b` complete and live-verified on `claude/freshness-unified` `dd4be554`: unified `FreshnessSupervisor` + `supervisor.sqlite3` WAL store, external `SCREENER_DATA_ROOT = C:\Users\jamir\AppData\Local\my_site\data`, creator-pause cascade + grouped plain-English Telegram digest with DPAPI `telegram.dat` active, `<FreshnessStrip />` + `<ChartStatus />` across all 11 pages + `/system`, and CI architectural fitness guards).

This file is the root context router. Read it first, pick the smallest relevant doc from the tables
below, then load only that. It is not the full knowledge: follow its routes.

Current observed state (branch, commit, validator results): current-state.md. Task registry and
board: `process/MASTER-PLAN.md`. Decisions: decisions.md.

---

**History:** every former "Changes Since Last Update" entry (2026-09-17 to 2026-10-01) now lives
whole in context-changelog.md (history only, not default load).

## What This Project Is

my_site is a personal-use data-tracking tool for one trader, reached only over Tailscale on the
user's home PC. It shows data as clearly as possible (price, % change, RSI, attention, liquidity,
pair statistics) so the user draws their own conclusions: data, not verdicts.

Full direction, pages, invariants and non-goals: north-star.md. Why it changed (02-10-26):
decisions.md (D-0 to D-2).

## How This File Works (the `all-*.md` Convention)

Every `process/context/` directory has one `all-*.md` entrypoint that routes for its domain. This
file is the top-level router; context groups (`data-sources/`, `planning/`, `tests/`) each have
their own `all-{group}.md`. Root docs sit directly in `process/context/`.

Quick start for any substantial task:

1. read this file first
2. choose the smallest relevant root doc or group entrypoint from the tables below
3. only then load deeper files; never load the whole `process/context/` tree

Each `all-{group}.md` states its scope, read-when rules, quick procedures, deeper sources, update
triggers and routing. Root docs: north-star.md (direction), current-state.md (observed state),
decisions.md (decision log), architecture.md (layout, runtimes, data flow, patterns),
operating-instructions.md (commands, RT0-RT4 test tiers, branch and merge rules),
context-changelog.md (history).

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
| `process/context/planning/all-planning.md` | Plan-shape calibration, SIMPLE vs COMPLEX conventions, planning references |
| `process/context/tests/all-tests.md` | Test runners, commands, verification order, debugging reference, and known gaps |

## Current Context Groups

| Group | Entry point | Scope |
|---|---|---|
| `data-sources/` | `process/context/data-sources/all-data-sources.md` | Market-data providers, free-tier limits, licensing, and analytics library choices |
| `planning/` | `process/context/planning/all-planning.md` | Plan-shape calibration, SIMPLE vs COMPLEX conventions, planning references |
| `tests/` | `process/context/tests/all-tests.md` | Test runners, commands, verification order, debugging reference, and known gaps |
<!-- /GENERATED:routing -->

## Task Routing Table

| If the task involves... | Load first | Then load |
|---|---|---|
| product scope, a page's purpose, whether a feature belongs | `all-context.md` | north-star.md, then decisions.md |
| what is true right now (branch, commit, tests, validators) | `all-context.md` | current-state.md (check its staleness rule) |
| what to work on next, task status, lanes | `all-context.md` | `process/MASTER-PLAN.md` |
| why something was decided | `all-context.md` | decisions.md |
| architecture, layout, stack, runtimes or data flow | `all-context.md` | architecture.md |
| adding a new page, router, chart, dataset, database, or collector (CI fitness contract) | `all-context.md`, architecture.md | operating-instructions.md, `api/tests/tooling_guards/test_freshness_coverage_guards.py` |
| commands, test tiers, worktree/branch/merge rules | `all-context.md` | operating-instructions.md |
| sourcing a new dataset: REA findings, scrapling, scrape approval | `all-context.md`, `data-sources/all-data-sources.md` | the section 'New dataset workflow' there |
| picking or changing a market-data provider | `all-context.md`, `data-sources/all-data-sources.md` | the provider's own docs |
| adding or changing an indicator / statistical method | `all-context.md`, architecture.md | `data-sources/all-data-sources.md`, the feature `_GUIDE.md` |
| charting work | `all-context.md`, architecture.md | `process/features/charting-indicators/_GUIDE.md` |
| pair / cointegration work | `all-context.md` | `process/features/cointegration-screener/_GUIDE.md` |
| regime or cycle work | `all-context.md` | `process/features/cycle-regime/_GUIDE.md` |
| narrative / mindshare work | `all-context.md`, `data-sources/all-data-sources.md` | `process/features/narrative-mindshare/_GUIDE.md`; slice A modules `llm_onboarding_{record,clock,status}.py`, `venue_{classifier,status,client}.py`, pass record `state/last_daily_pass.json`, venue status `attention/_status/spot_volume_last_run.json`; slice B modules `venue_lists.py`, `enrichment_probe.py`, `universe_pit.py`, `llm_onboarding_gates.py`, approved files `coin_metadata.json` & `pair_identity.json` (4 MB cap), `enrichment.json`, PIT folder `attention/universe_pit/`, launcher steps `venue_lists`, `enrichment`, `pit`; P1b keyless voices `tg_parse.py`, `news_parse.py`, `voice_day.py`, `tg_fetch.py`, `news_fetch.py`, `voice_commit.py`, `voice_lists.py`, `telegram_channels.py`, `news_gov.py`, overlays `telegram_channels.json` & `news_sources.json`, batch cards `channel-list` & `feed-list`, one-time seeding script `api/scripts/propose_list_change.py`, night launcher `deploy/run-attention-voices.ps1` & task `deploy/register-attention-voices-tasks.ps1` |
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

Top level: `web/` (Next.js app, Svelte chart islands, Playwright e2e), `api/` (FastAPI: routers, analytics, provider adapters, `FreshnessSupervisor`, Parquet/DuckDB cache and SQLite WAL stores, models, scripts, tests), `deploy/` (single-checkout home-PC PowerShell launchers, `migrate-data-root.ps1`, `set-telegram-key.ps1`, `watch-api.ps1`, `pair-trading/`, `systemd/`), `.github/workflows/` (`ci.yml` plus nightly snapshot/refresh jobs), `process/` (agent harness: context, protocols, plans, `MASTER-PLAN.md`, archive index), `.claude/`, `.codex/`, `.agents/` (agent and skill surfaces).

Routes span all 11 app pages (`/`, `/screener`, `/equities`, `/regime`, `/bitcoin-context`, `/narrative`, `/pairs`, `/pairs/[a]/[b]`, `/onchain`, `/perp`, `/pair-trading`, `/pair-trading/pair`) plus `/system`, all sharing root `<FreshnessProvider>`, `<FreshnessStrip />`, and per-chart `<ChartStatus />`. The private site at `http://100.112.66.11:3000` (API `:8000`) runs in a single canonical checkout (`C:\Users\jamir\Documents\my_site`) with external runtime storage under `SCREENER_DATA_ROOT` (`C:\Users\jamir\AppData\Local\my_site\data`) and DPAPI-protected Telegram credentials (`telegram.dat`) loaded only by `mysite-api` and `mysite-watch-api`. Route to current-state.md for live cutover evidence, architecture.md for runtime boundaries and the Platform Integration Contract, operating-instructions.md for run/deploy commands, tests/all-tests.md for current gates, and `deploy/README.md` for Windows/Linux operations.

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

## Open Decisions

Carry these into any plan that touches them. Do not resolve them silently.

| Decision | Status |
|---|---|
| Product direction | Settled 02-10-26: personal-use tracker, data not verdicts (north-star.md) |
| Crypto data | Settled and implemented: ccxt (Hyperliquid), no key |
| Macro liquidity / regime input | Implemented both ways: LiqTide endpoint and FRED-based reproduction |
| Equity data provider | Settled: London Strategic Edge, verdict ADOPT-WITH-LIMITS (2026-09-24), used under its private-use terms; adapter `api/data/lse_adapter.py` and `equities_store.py` merged (T33, private use, non-redistributable), live-shape probe pending; the equities page is queued as registry task P6 |
| Persistence layer | Settled and in use: Parquet + DuckDB |
| Narrative / mindshare data | Free proxies (CoinGecko, pytrends, Reddit, Hyperliquid volume); redesign to user-defined coin baskets queued as P5; each v1 signal needs a live probe on the user's PC |
| Testing strategy | Settled: pytest + vitest + Playwright; risk tiers RT0-RT4 in operating-instructions.md |
| Deployment target | Settled 01-10-26: home PC plus Tailscale, `deploy/` launchers; deploy fixes queued as R12 |
| Package managers | Settled: pnpm (web) + uv (api) |
| Control-surface self-merge, worker lane | Open user decisions (master-planner-recovery plan, Open Questions 10 and 12) |

## Open Questions

Still open, one line each (history and resolved items: context-changelog.md):

- `layer 2 crypto` / `l2s` pytrends values read 0.0 every night; `pytrends-blended/rwa` once wrote
  0.0 as `fresh` (registry T26). Partial-hour zeros are fixed in code (`isPartial` rows dropped in
  `api/data/pytrends_adapter.py`); whether that explains these series is not re-checked.
- The five snapshot crons fire (all `success` 27-31 Oct) but start ~4.5-6 h after their 11:17-13:17 UTC slots; the 10 h delay budget is not evidenced beyond that (registry T27).
- `web/e2e/screener.spec.ts:103` flake, not yet reproduced against a clean base.
- Hyperliquid's apparent daily-history floor (~2020-08-19) and its data terms are unverified.
- No adapter-level failure counting or circuit breaker exists (needs INNOVATE before any code).
- The 2017 leg-boundary backtest window has no usable composite coverage before 2018-01-11.
- The full-vs-reduced liquidity composite comparison waits on the LiqTide archive growing.
- One of six regime components still differs from LiqTide's published value; not root-caused.

## Narrative baskets (P5)

- /narrative has two tabs: My baskets (groups are baskets; attention chart and table) and Discovery (categories gaining attention).
- Attention store: `cache/attention/` under the PC data root (one row per completed UTC day per source); daily refresh by the PC task `mysite-attention-refresh` (`deploy/run-attention-refresh.ps1`; no GitHub workflow collects data since 2026-12-07); `api/scripts/record_probe.py` writes `<data root>/attention/probe_records.json` (seeded from the tracked `api/data/attention/probe_records.json`).
- **Zero-cost narrative pipeline P0 (14-12-26):**
  - Pure & catalog modules: `api/data/attention/source_catalog.py` (14 sources), `api/data/attention/scoring_settings.py` (`source_settings`, `SKETCH_K=16`, `union_breadth`, `smoothed_change`), `api/data/attention/coin_matcher.py` (`AliasTable`, `match`, `effective_attention`, `VoiceHasher`), `api/data/attention/spacing.py` (`counted_points`, `latest_segment`).
  - Impure & ledger modules: `api/data/attention/coin_aliases.py`, `api/data/attention/ledger_pacer.py` (`LedgerPacer`, `LedgerRefused`), `api/data/attention/close_archive.py` (`close_1d` store, 3 tiers `ohlcv`/`pair_bars`/`fetch` with `FETCH_ENABLED=True`, `coverage_report`, `calibration_allowed`), `api/data/attention/close_fetch.py` (spot-only venue reader + 2% overlap check).
  - Shadow snapshots & launcher: `signal_snapshots.shadow_dir(profile)` writes under `<cache>/attention/signals_shadow/<profile>/` (sibling of `signals/`), and `sources_newest` is recorded on new snapshots; `deploy/run-attention-refresh.ps1` runs `close_archive` after `pit`.
  - Carried to P1–P3: PL-16 (retire legacy GitHub `fetch_side` value), v4 `discovery.json` edit & hash-pin update, shadow profile names & launcher step (PL-9), DEX breadth rule (P1).
- **Zero-cost narrative pipeline P1a (15-12-26):**
  - Pure modules (`PURE_MODULES`): `api/data/attention/perp_symbols.py` (`SCALE`, `resolve`, `perp_names`, `not_applicable`), `api/data/attention/dex_pools.py` (`CHAIN_TABLE`, `qualifying_pools`, `aggregate`, `price_ok`).
  - Impure collectors & bootstrap: `api/data/attention/source_halt.py` (`<cache>/_state/halt/<source>.json`), `api/data/attention/perp_fetch.py` (`SourceStopped`, Binance USD-M + Hyperliquid `metaAndAssetCtxs`), `api/data/attention/perp_oi.py`, `api/data/attention/dex_fetch.py` (`token-pairs`/`tokens`), `api/data/attention/dex_activity.py`, `api/data/attention/dex_contracts.py` (CoinGecko platform bootstrap + `dex-contracts` batch onboarding card in `llm_onboarding_{store,telegram,run}.py`).
  - Stores (8, all `evidence_required=True`, `probe_exempt=True`): `perp_oi_binance`, `perp_oi_hyperliquid`, `dex_activity`, `funding_binance`, `funding_hyperliquid`, `hl_volume_ctx`, `taker_ratio_binance`, `long_short_ratio_binance`. All strictly under `attention/`, never under `perp/` or `perp_positioning`.
  - Owner switches & launcher: `dataset_registry.py` (`attention_perp_oi`, `attention_dex_activity`, both `enabled=False`), `api/scripts/social_gate.py --system <id>` (toggle + approved `sources.json` `collect` scope), `deploy/run-attention-refresh.ps1` runs `perp_oi` and `dex_activity` after `close_archive` and before `reddit` (independent of `mysite_collector`), `api/analytics/attention/sources.py` adds two `helper` rows (`perp_oi`, `dex_activity`).

## References

Former References and Scan Metadata (source files per amendment, HEAD notes): context-changelog.md.
This version was written on 2026-10-03 from all-context.md at commit `5878b16`, the two 02-10-26
SPECs and the master-planner-recovery plan.
