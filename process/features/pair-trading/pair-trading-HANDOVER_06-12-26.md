---
name: handover:pair-trading-golive
description: "Pair Trading for the server/API upgrade session: what it is, how it plugs into the API, its processes, data layout, external hosts, web side, tests, invariants, go-live steps and gaps"
date: 06-12-26
feature: pair-trading
---

# Pair Trading - handover for the server/API upgrade (06-12-26)

Audience: an engineer or agent session upgrading the server, the API or the deployment. Branch
`claude/pair-trading-golive` (Phases 01-04 and 06 Stage 1, merged with the perps head `d9987338`). Contracts: the
REF `process/features/pair-trading/active/pair-trading_16-11-26/pair-trading-contracts_REF_16-11-26.md` (section
numbers below are REF sections). Ownership of every file: `.../phase-blast-radius-registry.md`. Program state:
`.../pair-trading-umbrella_PLAN_16-11-26.md`.

Pull requests (drafts, owner reviews and merges): perps branch `claude/perp-rfc002-s2` at `d9987338`,
https://github.com/jamiroV-code/psychic-train/pull/252, lands first; Pair Trading `claude/pair-trading-golive` builds
on it (its PR links back here).

## 1 What it is

A research section at `/pair-trading` for the attention/narrative coin list (74-76 coins). It shows measured facts
only: no signals, no verdicts, no direction (REF 13, no-verdict gate).

| View | Route | Phase | Endpoints (prefix `/api/pair-trading`) | Router file | Analytics |
|---|---|---|---|---|---|
| Coins (list, status panel, identity drawer) | `/pair-trading` (table under the chart) | 01, 02 | `GET /section`, `/universe`, `/identity`, `/collection` | `api/routers/pair_trading/universe.py`, `collection.py` | `api/analytics/pair_trading/universe.py`, `collection.py` |
| Screen (returns since an anchor, co-movement with BTC) | `/pair-trading` | 03 | `GET /screen`, `/screen/co-movement`, `/screen/co-movement/grid` | `api/routers/pair_trading/screen.py` | `screen.py`, `anchors.py`, `co_movement.py` |
| Pair (ratio of two legs, per-leg activity, context) | `/pair-trading/pair?long=&short=` | 04 | `GET /pair`, `/pair/activity`, `/pair/context` | `api/routers/pair_trading/pair.py` | `pair.py`, `activity.py`, `pair_context.py` |

Response models: `api/models/pair_trading/` (value envelope and missing states REF 4; endpoints REF 10 and 17.4).
The coin list is exactly the narrative page's eligible list (`api/data/pair_trading/universe.py` calls the attention
code; no second eligibility rule). Identity registry: `api/data/pair_trading/identity.json` (REF 5). Source registry
with approvals: `api/data/pair_trading/sources.json` (REF 6).

## 2 How it plugs into the API

- `api/main.py`: `from api.routers import pair_trading` and `app.include_router(pair_trading.router)` (after
  `pairs.router`). Those two lines are Pair Trading's; the file is held by the perps branch. The section router
  `api/routers/pair_trading/__init__.py` holds the prefix `/api/pair-trading` and includes the four modules.
- No lifespan hook, no in-process worker, no startup work: the API process only reads.
- Environment (REF 14):

| Variable | Read by | Meaning |
|---|---|---|
| `SCREENER_CACHE_ROOT` | API, collector, archive one-shot (`api/data/cache.py`) | cache root; everything of Pair Trading is under `<root>/pair_trading/`. Default `api/data/cache` of the code checkout |
| `PAIR_TRADING_COLLECTOR` | collector only (`api/data/pair_trading/collector.py`) | must be exactly `1` or the collector exits 2. The API never sets it; pytest and E2E set `0` |
| `PAIR_TRADING_COINGECKO_DEMO_KEY` | collector CoinGecko jobs, owner-run probe scripts | the owner's CoinGecko Demo key, a Windows **user** environment variable (`setx`). Sent only as header `x-cg-demo-api-key`. Never in a file, log, URL, archive or chat. The API does not need it |
| `PAIR_TRADING_IDENTITY_PATH`, `PAIR_TRADING_SOURCES_PATH` | everything, at call time | test/E2E overrides of `identity.json` / `sources.json`; unset in production |

- The web client calls `NEXT_PUBLIC_API_BASE_URL` (default `http://127.0.0.1:8000`) with a 10 s timeout
  (`web/lib/api/pair-trading/client.ts`). CORS needs nothing new (GET only).
- Result caches: `/screen`, co-movement and `/pair*` keep an in-process LRU (16 entries, 300 s cap, keyed by the
  newest closed bar and a store token of file mtimes). Per process; more uvicorn workers stay correct, only colder.

## 3 Processes

| Process | Entry | Started by | Writes |
|---|---|---|---|
| API (read path) | `api.main:app` | the live API launcher | no network. Only write: the bar store's `_summary.json` self-heal when a summary entry no longer matches its Parquet file (`bar_store.series_stats`, via `/collection`) |
| Collector (long-running) | `python -m api.data.pair_trading.collector` via `deploy/pair-trading/start-pair-collector.ps1` | Task `mysite-pair-collector` at logon (not registered yet) | bars, conversion bars, CoinGecko store, status, ledger, heartbeat |
| Daily archive (one-shot) | `api/scripts/pair_trading_archive_supply.py` via `deploy/pair-trading/start-pair-archive.ps1` | Task `mysite-pair-archive` daily 12:00 local, StartWhenAvailable (not registered yet) | `pair_trading/supply/archive/` |

Collector (`collector.py`, job list `collector_jobs.py`, read once at start; 10 s tick):
- `bars-1m/15m/1h/1d` every 300 / 900 / 3600 / 86400 s (1d at 00:05 UTC); Binance spot and Bybit spot only.
  Since 2026-12-19 a sweep is due at the clock slot (20 s after the bar close), not a cadence after its last run,
  and each interval's conversion runs right before its coin bars; within a tick: 1h, 15m, 1m, 1d.
  A sweep that missed a newest closed bar asks again after 300 s and 600 s, only for the series
  that are behind.
- `conversion-*` the same cadences for `usdt-usd` / `usdc-usd` from Kraken (`fx_kraken.py`), with a trades
  backfill manifest under `_backfill/`.
- backfill to the retention start (lowest priority); `prune` daily 00:15 UTC (retention 1m 31 d, 15m 90 d, 1h 730 d,
  1d all; `bar_store.RETENTION`); weekly identity probe (proposal only, never edits `identity.json`).
- CoinGecko: row 1 markets hourly (`supply_inputs_coingecko.py`), row 4 coin profile hourly check of coins older than
  23 h (`coingecko_coin_profile.py`), row 2 tickers hourly check (`activity_coingecko_tickers.py`), row 3
  derivatives every 4 h (`activity_coingecko_derivatives.py`). REF 16.1.
- Single instance per cache root: `pair_trading/_collector/collector.lock` (pid plus process creation time); a second
  collector on the same root exits 3. `heartbeat.json` (last tick, sweeps, last error) feeds the status panel
  (`running` / `not-running` / `not-started`); `job_runs.json` keeps daily/weekly runs across restarts.
- Budget ledger: `api/data/pair_trading/budget.py`, one file per host under `pair_trading/_budget/`, the only gate for
  every caller in the program (REF 9). Exit codes: 0 stopped, 2 flag off, 3 another collector, 4 start failed.

Archive one-shot (REF 12.1, Phase 06 Stage 1): members `curated-unlock-schedules` (from
`api/data/pair_trading/unlock_schedules/`), `coingecko-supply` (from the collector's newest row-1 snapshot within
24 h; never calls CoinGecko), `xrpl-escrow` (`xrplcluster.com`), `unlock-page-watch` (status/ETag/hash of cited
pages, robots.txt honoured, 10 s per host, no page kept). First write for a date wins; a missed day is a recorded
gap, never filled. Exit codes 0 done, 1 nothing written, 2 written with flagged items, 3 required source not
approved. `--review` prints open review items; `--dry-run` writes nothing (it still reads one XRPL page).

## 4 Data layout under the cache root

```
<cache root>/pair_trading/
  bars/<coin>/<source>/<market>/<interval>/   Parquet partitions + _summary.json (+ .write.lock while merging)
  _backfill/kraken-spot-trades/<market>.json  conversion backfill manifest
  _budget/<host>.json                         venue budget ledger (shared by every caller)
  _status/<source_id>.json                    per-source run status (last success, unavailable_since, reason)
  _collector/heartbeat.json, collector.lock, job_runs.json
  coingecko/<source_id>/                      CoinGecko store, every file DPAPI-encrypted (per Windows user)
  supply/archive/<source>/<YYYY-MM-DD>/       daily archive, first write wins, never rewritten, not rebuildable
```

- `coingecko_store.py` encrypts with `CryptProtectData` in user scope (REF 16.4). Another Windows user, a new PC or a
  forced password reset makes these files read `stored CoinGecko file unreadable` (never 0). Row 1 snapshots are
  pruned 48 h after fetch; rows 2 and 4 keep the newest copy per coin.
- Nothing here is in git; back up the whole cache root (the archive cannot be fetched again).
- Pilot data today: `C:/Users/jamir/Documents/my_site-pair-trading-cache` (bars, 1m history from 2026-11-16; Kraken
  conversion backfill; CoinGecko store; `_status`, `_budget`, `_collector`; archive date folders 2026-11-27 and
  2026-11-28 from the owner's hand runs). The live cache root has none of it yet.

## 5 External hosts and shares

Shares of each documented limit: `api/data/pair_trading/budget_shares.json` (REF 9; owner-approved):
`api.binance.com` 1,200 of 6,000 weight/60 s; `api.bybit.com` 50 of 600 req/5 s; `api.kraken.com` 10 of 60/60 s;
`www.bitstamp.net` 600 of 10,000/600 s (unused); `fapi.binance.com` 240 of 2,400 and `api.hyperliquid.xyz` 120 of
1,200 (identity probe only); `api.coingecko.com` 50 per 60 s and **9,500 per UTC month** of the Demo plan's 10,000
(planned 8,336, worst case 8,894; REF 16.2). Page-watch hosts and `xrplcluster.com` are listed on their
`sources.json` rows. Perp bar sources and venue activity sources are `pending`: nothing perp is collected.

## 6 Web side

- Routes: `web/app/pair-trading/page.tsx` (Screen + coin table), `web/app/pair-trading/pair/page.tsx` (Pair),
  `layout.tsx` (mounts `CoinGeckoAttribution` once, required by CoinGecko terms). Views list
  `web/lib/pair-trading/views.ts`; components `web/components/pair-trading/**`; API client `web/lib/api/pair-trading/`.
- Charts are Svelte islands: `web/islands/pair-trading-screen.svelte`, `pair-trading-co-movement.svelte`,
  `pair-trading-ratio.svelte`, exported from `web/islands/entry.js` (`mountPairTradingScreen`,
  `mountPairTradingCoMovement`, `mountPairTradingRatio`); `pnpm build:islands` must run before `next build`.
- Styling: justowling Paper/Dusk tokens only, scoped to `.pt-section` (`web/app/pair-trading/pair-trading.css`,
  `pair/pair-view.css`); legs use `--pt-ink-long` / `--pt-ink-short` set by `web/lib/pair-trading/chart-ink.ts`.
- Shared files held by the perps branch where Pair Trading owns only its own lines: `api/main.py` (import, include),
  `web/components/shell/AppNav.tsx` (the `/pair-trading` rail row), `web/islands/entry.js` (three mount exports),
  `web/playwright.config.ts` (three env settings, seeder command), `web/e2e/route-inventory.ts` (three rows).

## 7 Tests and E2E seeding

- Python: `api/tests/pair_trading/` (no network; autouse isolated cache; `no_verdict.py` +
  `test_no_verdict_contract.py` gate every response model and copy). Launcher text tests:
  `test_collector_deploy.py`, `test_supply_archive_launcher.py`.
- Vitest: `web/components/pair-trading/**/__tests__`, `web/lib/pair-trading/**`.
- E2E: `web/e2e/pair-trading-screen.spec.ts`, `pair-trading-pair.spec.ts`, plus `contrast.spec.ts` and
  `perp-label-scope.spec.ts` rows. Seeder `api/scripts/seed_e2e_pair_trading.py` (modules in
  `api/scripts/pair_trading_seed/`) writes through the real store writers into the E2E cache root with
  `PAIR_TRADING_IDENTITY_PATH` / `PAIR_TRADING_SOURCES_PATH` pointing at fixture copies and `PAIR_TRADING_COLLECTOR=0`;
  it refuses real paths. It writes `web/e2e/.pair-trading-manifest.json`, which is never committed (B-a).
- Gate set: `UV_FROZEN=1 uv run --project api pytest api/ -q`; `pnpm --filter web test`; `tsc --noEmit`;
  `pnpm build:islands`; `next build`; `pnpm test:e2e pair-trading-pair pair-trading-screen pairs screener narrative
  contrast perp perp-label-scope`. Known flake: `narrative.spec.ts:192`.
- Results on `71607517` (06-12-26): pytest 5364 passed / 16 skipped / 13 deselected, 1 failed
  (`test_htf_evidence.py::test_real_catalogue_htf_only_and_dated_correction_unbinds_without_new_decision`, perps
  Bitcoin Context, fails identically at `d9987338` in a temp worktree); vitest 845 in 85 files; tsc, islands,
  `next build` rc 0; E2E 105 passed, 1 failed (`perp-label-scope.spec.ts:62`: `/bitcoin-context` has no
  `route-inventory.ts` row; fails identically at `d9987338`). First E2E attempt timed out starting the web server
  while the baseline check ran in parallel; re-run alone as above.

## 8 Invariants an upgrade must keep

1. API, collector and archive run as the **same Windows user** (DPAPI per-user store) on the **same cache root**.
2. **One collector per cache root** (lock and ledger are per root; a second root spends the exchange limits twice).
3. Restart the collector after any deploy that changes `collector_jobs.py` or a job module (read once at start).
4. **No fills across sources**: a bar is never copied from another exchange; a gap stays a gap with real start/end;
   conversion missing reads "conversion unavailable".
5. **Missing data is never 0**: every value carries a state (REF 4); an unreadable CoinGecko file is
   `source-unavailable`, not 0.
6. **No verdict wording** in fields, values or copy (REF 13 lists; the contract test enforces it).
7. CoinGecko: one key, no keyless fallback, ledger cap 9,500/month, attribution on every page that shows its data;
   stored values encrypted and refreshed within 24 h.
8. The API stays read-only toward the network; collection lives only in the collector process.
9. Copy bar data only with file times kept (`robocopy /E /COPY:DAT /DCOPY:T`), else `/collection` recomputes every
   summary on its first call (B-i, ~8-29 s against a 10 s web timeout); or run `bar_store.rebuild_summaries()` once.

## 9 Deployment today and go-live steps (B-h)

Observed read-only on 2026-12-06: Task Scheduler `mysite-api` / `mysite-web` run
`%LOCALAPPDATA%/my_site/perp-site/start-api.ps1` / `start-web.ps1`. Their pinned `$source` is
`C:\Users\jamir\.omp\wt\comparison-live-20261128` (branch `claude/comparison-live-20261128`, `f06c70e7` =
`d9987338` plus one 122-file checkpoint commit, not on origin). Data root: the config `RepoRoot` (owner checkout
`C:/Users/jamir/Documents/my_site`), cache `api/data/cache` there unless `CacheRoot` is set. The perp collector task
already follows the code-root / cache-root split: `run-perp-collector.ps1 -RepoRoot <code worktree> -CacheRoot
<owner checkout cache>`.

Launchers (done on this branch): `start-pair-collector.ps1`, `start-pair-archive.ps1`, `register-collector-task.ps1`,
`register-archive-task.ps1` take optional `-RepoRoot` and `-CacheRoot`. Order: parameter, then config, then (cache
only) inherited `SCREENER_CACHE_ROOT`, then `api\data\cache` under the config `RepoRoot`. A registrar given
`-RepoRoot` runs that checkout's own launcher there and passes both values on. Only `-DryRun` has been run.

Go-live, all **owner HARD STOPs** (no agent registers tasks or writes the live data folder):
1. PR review: perps PR first, then the Pair Trading PR. Then the live source (the pinned perp-site source, or its
   successor after the upgrade) must contain Pair Trading; rebuild islands + web there and restart `mysite-api` /
   `mysite-web`. `f06c70e7`'s extra checkpoint commit must be reconciled by whoever owns it.
2. With no Pair collector running on either root (stop any hand-run pilot collector): copy `pair_trading/bars`,
   `_backfill`, `coingecko`, `supply/archive`, `_status` and `_budget` (keeps this month's CoinGecko count under the
   9,500 cap) from the pilot root into the live cache root with file times kept; not `_collector` (pid lock). Same
   Windows user. Then stop using the pilot root for collection (one collector, one ledger).
3. `register-collector-task.ps1 -RepoRoot <live code root> -CacheRoot <live cache root> -DryRun`, then without
   `-DryRun`; the same for `register-archive-task.ps1`. Log off/on (or `Start-ScheduledTask mysite-pair-collector`).
4. Check `/api/pair-trading/collection` reads `running` and the next archive run writes its date folder.
5. After every later deploy that changes job lines: restart `mysite-pair-collector`.

If the upgrade moves the API to another user, machine or cache root: move the cache root whole, keep the same Windows
profile (or accept that CoinGecko files and archive members become unreadable and refetch current values), and pass
the new roots to both registrars.

## 10 Integration with `claude/freshness-unified` (`67d0f5b6`, the API-server session)

Read-only analysis (06-12-26; nothing on that branch was edited). The branch (owner checkout
`C:/Users/jamir/Documents/my_site`, not on origin) is 73 commits past `main`; it already contains the perps head
`d9987338`, `f06c70e7` and reconcile/preserve merges, plus RFC-001..003 (`freshness_supervisor`, telemetry store,
`dataset_registry`, routers `chart_markers`, `freshness`, `system`, `X-Freshness-*` headers). It contains no Pair
Trading code (no change under `api/*/pair_trading`, `web/components/pair-trading`, `deploy/pair-trading`).

**Conflicts** (`git merge-tree --write-tree --name-only 67d0f5b6 claude/pair-trading-golive`): exactly four files.
Pair Trading's side of each is only its own lines (diff against `d9987338`, CR ignored):

| File | Pair Trading lines to keep | API-server change around them |
|---|---|---|
| `api/main.py` | `from api.routers import pair_trading`; `app.include_router(pair_trading.router)` | supervisor-based lifespan, new routers, `expose_headers`; Pair Trading needs no lifespan line |
| `web/islands/entry.js` | 3 imports, `mountPairTradingScreen`, `mountPairTradingCoMovement`, `mountPairTradingRatio` with their key lists | `SIMPLE_LINES_KEYS` extended |
| `web/e2e/route-inventory.ts` | rows `/pair-trading`, `/pair-trading/pair`, `/pair-trading/pair?long=AVAX&short=HBAR` | lazy `resolvePath` for the pair-detail row |
| `web/playwright.config.ts` | env `PAIR_TRADING_IDENTITY_PATH`, `PAIR_TRADING_SOURCES_PATH` (in the E2E cache root), `PAIR_TRADING_COLLECTOR: "0"`; seeder `api/scripts/seed_e2e_pair_trading.py` before the API starts | rewritten: env in `web/e2e/fixture-config.ts` (`fixtureEnv`), seeding in `api/tests/comparison_e2e.py seed`, fixed `E2E_EPOCH`, `testMatch` limited to 8 specs |

CRLF there: `api/main.py` 156 CR lines, `entry.js` 86, `playwright.config.ts` 94, `route-inventory.ts` none; keep
the holder's endings or follow the owner's normalisation decision (B-j).

**Changes that break or affect Pair Trading:**
1. **Was a break, fixed on Pair Trading's side in `71607517`: `cache._connect()` became a cached per-thread
   connection** (`threading.local`) there. Pair Trading used it as `with cache._connect() as conn:` (8 sites in
   `api/data/pair_trading/bar_store.py`); a DuckDB connection's context exit closes it (checked: DuckDB 1.5.5,
   `Connection already closed!` on the next use), so every later `_connect()` on that thread, Pair Trading's and the
   screener's, would have failed. Now `bar_store` opens and closes its own in-memory connection (`bar_store._connect`,
   `SET TimeZone='UTC'`) and never calls `cache._connect()`; behaviour unchanged. Guard:
   `api/tests/pair_trading/test_bar_store_connection.py` (two reads on one thread with a cached `cache._connect`
   stub; `cache._connect` never called; each own connection UTC and closed). Either merge order now works for this.
2. **Affects: cache root resolution.** `cache.CACHE_ROOT` is unchanged (`SCREENER_CACHE_ROOT`, else
   `api/data/cache`), but new `cache.cache_root()` / `data_root()` add `SCREENER_DATA_ROOT` (default
   `%LOCALAPPDATA%\my_site\data`). Pair Trading reads `cache.CACHE_ROOT` directly (7 path helpers: `bar_store`,
   `budget`, `collector_heartbeat`, `sources`, `coingecko_store`, `supply_archive`, `fx_kraken`; plus analytics
   cache keys). As long as every launcher sets `SCREENER_CACHE_ROOT` (that branch's `start-api.ps1` always does;
   the Pair Trading launchers always do) the roots agree. A deployment that sets only `SCREENER_DATA_ROOT` would
   split them (rest of the API in `<data root>\cache`, Pair Trading in `api\data\cache`). Recommended at
   integration: switch those helpers to `cache.cache_root()`.
3. **No effect:** `deploy/_common.ps1` (one comment line; `Import-MySiteConfig`, `Write-MySiteLog` unchanged);
   `config.example.psd1` (adds optional `CollectorQueriesPath`); `run-perp-collector.ps1` (line endings only, so the
   Pair Trading launchers still mirror its root order); `start-collector.ps1` / new `register-collector-tasks.ps1`
   (tasks `mysite-collector`, `mysite-collector-doctor`; no clash with `mysite-pair-collector` /
   `mysite-pair-archive`). Atomic-replace retry in `cache.py` is internal to its own writers.

**Freshness/system APIs and Pair Trading.** `dataset_registry.VALID_DOMAINS` has no `pair_trading`; the supervisor
drives in-process refresh workers. Pair Trading must not be scheduled or retried by the supervisor: its collector is
a separate process and its budget ledger is the only gate for its hosts (REF 9), so `POST /api/freshness/retry` must
never reach it. Useful and safe: observe-only entries, e.g. a `pair_trading` domain in `/api/freshness/summary` and
`/api/system/status` that reads `pair_trading/_status/<source_id>.json` (last success, `unavailable_since`, state
per source: `binance-spot`, `bybit-spot`, `kraken-spot`, the four `coingecko-*` rows, the archive members) and
`pair_trading/_collector/heartbeat.json` (collector running / last tick). `X-Freshness-*` headers are not needed on
`/api/pair-trading/*` (every value already carries its own state, REF 4); add them only if the shell's global
freshness indicator should cover the section. Either is a later, separate change with its own owner decision.

**E2E on that branch** needs: the three env names in `fixtureEnv`; `seed_e2e_pair_trading` called from
`comparison_e2e.seed()` (it refuses real identity/sources paths); `pair-trading-screen.spec.ts` and
`pair-trading-pair.spec.ts` added to `testMatch`; the seeder's clock checked against `E2E_EPOCH`.

**Recommended merge order:** (1) perps PR #252 (both branches contain it). (2) Pair Trading PR. (3)
`claude/freshness-unified` merges `main` afterwards. Reason: Pair Trading is verified and gated, touches the shared
files only by its own lines and is ready now; the freshness branch is still in progress (RFC-004 resume), is not on
origin and is far larger (73 commits), so its session resolves the four small conflicts once, with the Pair Trading
tests and E2E as the check, instead of Pair Trading re-merging a moving target. Item 1 no longer constrains the
order. If the owner lands freshness first instead, Pair Trading re-merges it, resolves the four files, applies item
2 and the E2E wiring, and re-runs every gate.

## 11 Known gaps and backlog (`process/features/pair-trading/backlog/`)

- B-a manifest `.gitignore`; B-b narrative E2E ranking-off state; B-c `next build` / Playwright in CI; B-d EURC
  eligibility; B-e perp market identity rule (perp sources pending); B-f CoinGecko trending; B-g BTC co-movement
  direction re-test (needs six months of 1h bars); B-h go-live (above); B-i cold `/collection`; B-j perps merge, CRLF
  (75 files CRLF on the perps side, `main` none; normalisation is the owner's call at review); B-k Ripple escrow statements; B-l
  status reason on the panel (Phase 06 Stage 2); B-m screener reads Pair Trading bars.
- Phase 04 open items: two-quote case proven on the seed only; CoinGecko activity has no history; `funding_rate` unit
  inferred, `basis` unit not pinned. Phase 06 Stage 1: curation batches B02-B08 open.
- Not built yet: Phases 05 (headlines), 06 Stage 2, 07 (timeline), 08 (conditions), 09 (integrated proof). Each adds
  its own job lines and endpoints; each needs a collector restart after deploy.
