# Bootstrap: populating a fresh checkout's data cache

TL;DR: run the five commands in section 3, in order, once. Roughly 10-15
minutes (estimated), almost all of it network wait. Nothing in the data cache
is committed to git, so a fresh checkout always starts empty — this is the
documented route back to a working `/screener`, `/pairs` and `/regime`.

This file covers data only. It does not describe how to start the API or the
web app.

## 1. Purpose — what "populated" means

| Page | Needs | Populated when |
|---|---|---|
| `/screener` | `api/data/watchlist.json` + OHLCV bars for every watchlist coin across all five timeframes | `bootstrap_watchlist` then `refresh_cache` have run |
| `/pairs` | daily OHLCV for all 18 pairs-universe coins + the precomputed results cache | `refresh_cache` (or the deep backfill) then `compute_pairs` have run |
| `/regime` | the 5 primary FRED liquidity series | `backfill_primaries` has run |
| `/api/perp/*` and candidate `/perp` workbench | cached BTC/ETH daily OHLCV, forward-only S1 Hyperliquid snapshots, and S2 local history stores; optional explicitly configured BTC models/history | populate the standard caches, then use section 11 only after the separate verification/authorization gate; synthetic browser fixtures are section 12, never production population |

Until then the pages render honest "unavailable" / "insufficient" states
rather than wrong numbers — nothing crashes, but nothing is useful either.

## 2. Prerequisites

- `uv sync --project api` (installs the `api/` environment).
- Outbound network access to Hyperliquid (via `ccxt`) and
  `fred.stlouisfed.org`. Both are **keyless** — no secrets, no `.env` entries
  are needed for any command below.
- Run every command from the repository root.

## 3. Ordered command sequence

Order matters: `compute_pairs` only ever READS the OHLCV cache, so it must run
**after** whichever command last wrote bars.

```bash
# 1. Create api/data/watchlist.json from the checked-in example (idempotent;
#    never overwrites an existing watchlist).
uv run --project api python -m api.scripts.bootstrap_watchlist

# 2. Refresh OHLCV: watchlist coins + BTC/HYPE on all five timeframes, plus
#    every pairs-universe coin on 1d.
uv run --project api python -m api.scripts.refresh_cache

# 3. Refresh the 5 primary FRED liquidity series (/regime inputs).
uv run --project api python -m api.scripts.backfill_primaries

# 4. ONE-TIME, MANUAL: deep daily history for the 18 pairs-universe coins.
#    Not scheduled, not idempotent-cheap — see section 6 (Depth).
uv run --project api python api/scripts/backfill_pairs_universe.py

# 5. Precompute the pair statistics. Run this LAST, and again after any
#    later refresh_cache run (see section 10).
uv run --project api python -m api.scripts.compute_pairs
```

Exit codes for steps 2, 3 and 5: `0` = at least one item succeeded; `2` = the
script ran but nothing succeeded (degraded, worth investigating); `1` (or any
other code) = a crash.

## 4. What each step populates

| Directory / file | Filled by | Scheduled or manual |
|---|---|---|
| `api/data/watchlist.json` | `bootstrap_watchlist` | manual one-time (then hand-edited via `/screener`) |
| `api/data/cache/ohlcv/` | `refresh_cache`, and deep-seeded by `backfill_pairs_universe` | both — nightly via `pairs-refresh-snapshot.yml`, plus the manual one-time deep seed |
| `api/data/cache/liquidity/` | `backfill_primaries` | both — nightly via `liquidity-backfill-snapshot.yml`, plus manual |
| `api/data/cache/pairs/` | `compute_pairs` | both — nightly (second step of `pairs-refresh-snapshot.yml`), plus manual |

## 5. Expected wall-clock per step

Every figure below is **estimated**, not measured on your machine.

| Step | Estimated duration |
|---|---|
| `bootstrap_watchlist` | estimated under 1 second |
| `refresh_cache` (~22 symbols x 4 fetched timeframes, plus derived weekly; ccxt-rate-limited) | estimated several minutes |
| `backfill_primaries` (5 FRED CSV downloads) | estimated under 1 minute |
| `backfill_pairs_universe` (18 sequential deep fetches) | estimated a few minutes |
| `compute_pairs` (153 pairs) | ~56 s (recorded from a real run; estimated to vary with machine) |
| **Total** | **estimated 10-15 minutes**, dominated by network wait |

## 6. Depth — nightly refresh is shallow, the deep history is manual

`refresh_cache` fetches at most `DEFAULT_LIMIT = 500` daily bars per coin. The
real pair-screener quality history is ~2,230 daily bars, reaching back to
Hyperliquid's apparent daily-history floor around 2020-08-19, and it comes
**only** from the one-time `backfill_pairs_universe.py` deep fetch
(`DEEP_LOOKBACK_LIMIT = 5000`). `fetch_ohlcv` merges into the cached tail, so
a deep-backfilled file keeps its history through every later nightly refresh.

Consequence: a pairs result computed on an ephemeral CI runner (which has no
deep history) is a **canary artifact, not a quality result** — at most 500
bars per coin. Judge pair statistics only against a locally deep-backfilled
cache.

Adding a coin to `api/data/pairs_universe.json` (hand-edited) also requires
running the deep backfill for that coin; otherwise its history stays shallow.

## 7. Cache strategy (D1) — nothing here is committed

`api/data/cache/ohlcv/`, `api/data/cache/liquidity/`, `api/data/cache/pairs/`
and `api/data/watchlist.json` are gitignored on purpose. Committing them was
estimated to add **~1.5-3.3 GB/year** to the repository (estimated:
~365 MB-1.1 GB/yr for OHLCV, ~1.1-2.2 GB/yr for pair spreads, ~36 MB/yr for
liquidity), because those files are fully overwritten on every run and so diff
every night. That is one to two orders of magnitude beyond the committed
archives that do exist (liqtide, narrative, on-chain — together well under
1 MB, and byte-identical on quiet nights).

The archives that ARE committed exist because their upstream data disappears.
ccxt and FRED are themselves the durable primary source, so re-fetching is the
recovery path — which is what this runbook is. Estimated full recovery time
from an empty checkout: see section 5 (estimated 10-15 minutes).

## 8. What the two new nightly workflows do today

`pairs-refresh-snapshot.yml` (11:17 UTC) and `liquidity-backfill-snapshot.yml`
(11:47 UTC) run the same scripts on a schedule. **Their commit steps are inert
today**: the runner is ephemeral and the owned directories are gitignored, so
nothing persists between runs and the commit step always reports "nothing new
to commit".

What they genuinely buy now is a nightly integration canary: a crash (any exit
code other than 0 or 2) fails the job loudly, which is real value given this
project's history of silent provider breakage. A total provider outage
(exit 2) raises a warning annotation only and does not fail the job.

Once a persistent disk exists, the schedule and safety shape become fully
functional with **zero rewrite** — either the host's own disk carries the
cache, or the paths are un-ignored and the same staging lines start committing
real changes.

## 9. Known limits

- Live fetches and real cron firing are **unverified** as of writing: the
  development container's egress proxy blocks ccxt/Hyperliquid and FRED, and a
  scheduled run cannot be observed before merge. The first scheduled or
  `workflow_dispatch` run after merge is the proof.
- No documented rate-limit ceiling exists for bulk Hyperliquid fetches. 18
  sequential deep fetches succeeded with no throttling in a prior real run;
  beyond that, behaviour is unknown.
- If `uv run` itself fails with exit code 2, the workflow reads it as
  "degraded" rather than a crash. Accepted known gap.
- Because commits are inert, `git log` on the cache directories shows nothing
  even when the workflows run fine. The observable is the Actions run history.

## 10. Staleness: always run `compute_pairs` after `refresh_cache`

`/pairs` provenance compares per-coin bar counts against the OHLCV cache. Any
`refresh_cache` run changes those counts, so **`/pairs` reads `stale` until
`compute_pairs` runs**. This is honest reporting, not a bug — but it means the
two commands belong together, which is exactly why the nightly workflow runs
them as two steps of one job.

## 11. Perp history (`/api/perp`, RFC-001/002)

Perp reads return closed daily data from local sources. The price series uses the existing OHLCV cache; the S1 `metaAndAssetCtxs` snapshots are forward-only and cannot be regenerated, while S2 funding/metrics histories can be backfilled. The Perp root is `SCREENER_PERP_ROOT` when set, otherwise `<SCREENER_CACHE_ROOT>/perp`. Keep it with the cache when migrating; never copy `.lock` or `.lock.takeover` files. See `deploy/README.md` for the 13:00 UTC daily collection schedule and Windows launcher details.

The following collector operations contact public providers; they are not part of the five-command bootstrap above and are **not** to be run until the offline gates and independent review pass and a separate owner-PC operation is authorized:

```bash
# One-time, potentially long and resumable S2 historical backfill:
uv run --project api python api/scripts/collect_perp.py --job backfill

# Daily catch-up; used by the documented home-PC launcher:
uv run --project api python api/scripts/collect_perp.py --job daily

# Read-only coverage report for S1 snapshots and S2 history:
uv run --project api python api/scripts/collect_perp.py --coverage --all
```

The existing `--job hl-snapshot` retains S1's forward-only behavior. S2 adds no Scheduler registration; `deploy/README.md` documents the future schedule without changing the real task. Provider terms remain unread/unverified and the data stays local; do not redistribute it.

## 12. Disposable Perp browser fixtures (S4 offline-approved, not production bootstrap)

`/perp` exists locally with nav/home links, four default panes (price, three-venue funding, Bybit/Binance OI, RV10; maximum six), shared logical-grid range/hover, one independent right-axis overlay, markers and raw-unit provenance/no-data readouts. BTC confirm/reject and feed approval/withdrawal are separate explicit actions; canonical state reloads even after stale failures, unreadable history disables decisions; ETH is display-only. S1/S2 approved; S3–S5 owner-approved offline with concerns. D33 approves narrow PERP governance only (D32 separately assigned), not a real model or framework resume. S5 independently verifies scoped guards, active/damaged-history pre-wipe refusal and actual removal in a separate source copy, retaining generic data/privacy safety. Parent API 4,352 passed; copy 3,817; type/build passed. Known Narrative failures and pre-existing package-driver diff remain disclosed, not all-green browser results; full exact gates/chronology in `process/context/tests/all-tests.md` and selected taskfolder `harness/rfc005-s5/`. This is not live activation or phone/network proof; positive/negative physical boundary testing remains mandatory pre-live. Never run synthetic seeding against real data.

**Never point `seed_e2e_cache.py` at real data.** It is an offline synthetic fixture writer, not a collector, recovery tool or way to populate the owner's workbench. It preserves the established core OHLCV fixture and writes separate sparse 730-day Perp history through real `append_daily`/`append_events` writers (cache writer only when the price fixture is absent). Across BTC/ETH there are 1,010 durable rows, two premium holes, two isolated old Bybit OI points plus recent data, stale Binance OI, unavailable account-ratio data, and two pending/unapproved synthetic models with empty history/hand-over. Real API builders and stored-row readbacks self-check the manifest's `perp` facts. Production model registration remains empty by default.

### Environment inheritance and explicit override

The actual S4 Stage 0 Playwright probe observed **inheritance**: an unoverridden webServer received the parent `SCREENER_PERP_ROOT`. A second server's explicit env value replaced that key while an unrelated parent sentinel stayed inherited. Do not assume Playwright sanitizes the environment.

`web/playwright.config.ts` explicitly supplies seed/API child values:

- `SCREENER_CACHE_ROOT = E2E_CACHE_ROOT`
- `SCREENER_PERP_ROOT = <E2E_CACHE_ROOT>/perp`
- `SCREENER_PERP_LOG_PATH = <E2E_CACHE_ROOT>/perp-local/confirmations.jsonl`
- `SCREENER_PERP_MODEL_MODULES` selects the two synthetic models for this test process only. The seeder loads the configured registry; it never selects/imports a fixture module itself and refuses unless exactly two models are configured.

The web child explicitly receives the loopback API URL. API and Next bind `127.0.0.1`; the browser origin is `localhost` with the matching process-only CORS origin. Existing servers are not reused. Outside-root synthetic ambient variable values in safety probes are **test baits**, not authorized destinations. Do not copy them into an operational environment or change real provider/model/cache/history settings.

### Fail-closed wipe and restart safety

Before the sole existing disposable-root wipe, `_guard()` rejects protected checkout/cache/private-history roots and their ancestors and any root within a Git checkout/worktree. Resolved Perp root and log must be explicitly set and strictly contained inside that root (unset log is refused). Symlinks/junctions/reparse points are refused so containment cannot be redirected.

An existing Perp tree containing files without its `_e2e_seeded` marker is refused before anything is removed; an absent/empty tree is allowed. The marker is written at the resolved Perp root immediately after cache bootstrap, before any Perp data. A stopped bootstrap is therefore rerunnable without manual Perp deletion. There is **no separate Perp delete step**: only the already-guarded disposable E2E root is wiped. Never add a marker to owner data to bypass refusal.

Unmarked active **or damaged** confirmation history must also be refused before that same wipe, even when it is outside the Perp subtree but inside the disposable root. An unreadable history is retained evidence, not an empty fixture. Never delete, repair or mark owner history to make seeding proceed. The generic removal contract preserves retained market stores, active/damaged history and unrelated caches/logs when code is removed; removal approval grants no data-deletion authority. Real models remain empty; this runbook authorizes no real producer/trigger, confirmation write, P&L/backtest/versioning implementation or framework resume.

### Reproducing the isolated browser run

From `web/`, use a new absolute disposable directory outside every checkout (replace the example path; it must not contain data to preserve):

```bash
E2E_CACHE_ROOT=/absolute/disposable/perp-s4-e2e E2E_API_PORT=8001 E2E_WEB_PORT=3100 NEXT_PUBLIC_API_BASE_URL=http://127.0.0.1:8001 SCREENER_REFRESH_WORKER=0 pnpm exec playwright test e2e/perp.spec.ts
```

This Bash-form invocation lets Playwright supply the explicit seed/API overrides above; do not invoke the seeder directly with inherited operational roots. Set `PLAYWRIGHT_CHROMIUM_PATH` only when using an installed browser. Repeat the identical command without manual deletion for repeat-safety evidence. For another port, also change the test process's `NEXT_PUBLIC_API_BASE_URL`. Unit/fixture commands and current passed-versus-pending evidence are in `process/context/tests/all-tests.md`; accepted S3 counts are not S4 totals. Known Narrative 375px accepted failures are not converted into green compatibility evidence.

## 13. Bitcoin Context — private HTF evidence

`/bitcoin-context` and `GET /api/bitcoin-context` read one retained generation. They do not fetch providers, initialize a store, install direction rules, or confirm readings. The homepage catalogue exposes one optional HTF-only source, `justowling_htf_bottom_evidence`; the detailed ledger/history are on the separate page, not a new Cycle page.

This independent sixteen-factor method is not a faithful BitcoinBottom replica or a calibrated probability. Coin Metrics fixings, Bitview's **150d** LTH/oracle-valued metrics, official OFR FSI and qualified reported/revisable BGeometrics ETF proxies have distinct definitions. ETF fund completeness and actual investor cost basis are not asserted. Keep the source qualifications/attribution visible; public/commercial use or redistribution requires a fresh review.

### Private roots and explicit commands

`SCREENER_HTF_ROOT` defaults to `%LOCALAPPDATA%/my_site/htf` on Windows (the user-local share directory elsewhere). It must be outside the source checkout and market cache, without linked/junction traversal. API and manual collector must use the same selected root. Raw responses, dated source data, checkpoints, evidence/history and audit metadata stay outside Git.

The following acquisition commands contact the approved providers. Run them only as an explicitly authorized owner-PC operation; this runbook does not activate production or register a task:

```bash
# Initial acquisition / full source-method reconciliation:
uv run --project api --frozen python -m api.scripts.refresh_htf --root /absolute/private/htf --backfill

# Normal bounded tail refresh (separate from page reads):
uv run --project api --frozen python -m api.scripts.refresh_htf --root /absolute/private/htf

# Resume a completed acquisition after scoring/interruption, with NO acquisition:
uv run --project api --frozen python -m api.scripts.refresh_htf --root /absolute/private/htf --resume

# Recompute the active retained dataset, with NO acquisition:
uv run --project api --frozen python -m api.scripts.refresh_htf --root /absolute/private/htf --offline

# Offline availability-first, revised-history descriptive research:
uv run --project api --frozen python -m api.scripts.assess_htf --root /absolute/private/htf --start YYYY-MM-DD --end YYYY-MM-DD
```

Replace the example root, not the protected source/cache paths. `--backfill --start YYYY-MM-DD` bounds a compatible acquisition; it cannot silently combine incompatible method versions. Missing older history does not redefine ATH/reference origins. An incompatible method requires reconciliation from the fixed origin. Backfills are explicitly bounded; a truncated response is an error, not silently shortened history.

### Budgets, failure and history

- CM is sequential at no faster than one request/second; Bitview requests are sequential/modest; OFR is one published aggregate CSV. There is no FRED/Farside substitution or generic retry framework in this feature.
- This model makes at most one attempted BGeometrics data query per rolling 24 hours, using the shared `%LOCALAPPDATA%/my_site/htf-budget/budget.sqlite3` ledger regardless of selected data root. Other consumers can still exhaust upstream quotas. Stop on 429; never delete/reset the ledger or rotate roots/hosts/IPs/keys to bypass a limit. A subsequent run may use retained ETF data with its original dates; it does not make it fresh.
- Completed acquisition is staged before scoring. `--resume` uses the saved inputs without re-fetching and refuses if another run has moved the active generation. Publication uses compare-and-swap and one atomic pointer; failure does not redate or overwrite active evidence. Existing generations/raw objects remain for audit; do not edit them to repair a score.
- Current reconstruction uses every applicable factor. The flow proxy independently needs 136 complete ETF sessions; the price proxy needs 126. Historical holes remain unavailable. Before 2024-01-11 the explicit historical profile has fourteen factors; after launch missingness never falls back to fourteen. OFR holes also propagate through required peak/reference windows.
- Data day, collection/first-seen/evaluation times and component measurement dates are different. The technical factor shows both weekly and monthly ends. A read rechecks the cached freshness boundary but never acquires/recalculates source data.
- Historical assessment is revised-history with modeled release lags and retrospectively selected weights, not certified as-published or out-of-sample performance. Check actual availability before interpreting any association/forward summary. The observed full-sixteen history is currently very short; do not infer validity from it or fill gaps to create a backtest.
- No recurring task is registered by these commands. The planned daily target is 12:30 UTC, subject to separately approved provider/root/schedule/deployment settings. No owner thresholds, configuration or confirmation is seeded.

### Owner-PC launcher

`deploy/run-htf-refresh.ps1` performs one normal bounded refresh through the configured absolute `UvPath` and frozen API lock. Its source defaults to the checkout containing that script, **not** the shared config's canonical repo; pass `-RepoRoot` and `-HtfRoot` explicitly in Scheduler. `-DryRun` prints those exact settings without contacting providers. It does not register tasks, retry, pull, change existing collectors, or create owner decisions.

```bash
powershell -NoProfile -ExecutionPolicy Bypass -File deploy/run-htf-refresh.ps1 -RepoRoot C:/Users/jamir/Documents/my_site-perp-stance-s1 -HtfRoot C:/Users/jamir/AppData/Local/my_site/htf -DryRun
```

Private logs: `%LOCALAPPDATA%/my_site/logs/htf-refresh.log` (dated outcomes) plus `htf-refresh.last.stdout.log` / `.last.stderr.log` (latest pass). Nonzero collector status propagates to the task. Task-level `IgnoreNew` prevents overlapping scheduled launches; the provider budget and generation CAS still protect manual/other concurrent operations.

The owner explicitly selected `deploy_and_daily` on 2026-11-26. **Registered and exercised:** `mysite-htf-refresh`, 12:30 UTC year-round and at logon with missed-run catch-up, interactive current user/Limited, no wake or automatic retries, `IgnoreNew`, 30-minute limit. The first manual Scheduler firing returned 0; future timed/logon firing has not yet been observed. Deployment/served-page proof, exact command/boundary and rollback are in `deploy/README.md` under Bitcoin Context private publication. No other collectors or owner decisions were changed.


### Core 13 and retained BTC price history (2026-11-27)

The owner-selected `comparison` cache is a separate content-addressed artifact in the same atomic generation. It contains actual retained Coin Metrics daily fixings plus one **fixed thirteen-factor research profile**, excluding OFR and both ETF factors for every date. Denominator 7.71, every included factor required; no splicing, imputation or replacement of the primary full-16/pre-ETF-14 score. It is not a Direction catalogue source.

For an existing retained dataset, run the explicit `refresh_htf --root <same-private-root> --offline` command once. A missing comparison or changed comparison method forces a full-origin replay from retained inputs **without provider requests**. Normal compatible refreshes replace only the affected dated tail; a comparison method change cannot retain an incompatible prefix. Existing archived generations are preserved. An absent artifact is honestly shown as “not materialized”; API reads never build it.

The history UI has separate score 0–100 and BTC USD axes, log/linear price scaling, independent visibility controls, UTC date inspection and distinct primary/Core13 coverage. Price is D's CM fixing at 00:00 UTC D+1; the reconstructed score is available at D+1 12:30 UTC. This is visual revised-history research, not a causal strategy backtest with executable entries/fees or a calibrated forecast.

The actual offline migration retained all **5,975** primary points unchanged and materialized **4,211** valid Core13 days, 2015-05-17–2026-11-25, with source-matching prices on all retained days. Genuine earlier warmup remains unavailable. The primary method/evidence identity and collection timestamp were unchanged; a subsequent compatible one-day offline tail pass also succeeded. No source data was fetched or budget reset during either operation.

Missing-source recovery findings are in the selected source REF under “Missing-observation recovery investigation”. Checked official JSON/revision and archived CSV copies did not recover the OFR holes; the located ETF archive was the preceding date, not a missing observation. This does not establish impossibility. Never silently replace missing observations with a different provider, vintage, definition or zero.

## 14. External `SCREENER_DATA_ROOT` & Unified `FreshnessSupervisor`

When `SCREENER_DATA_ROOT` is set (e.g., `%LOCALAPPDATA%\my_site\data` on Windows via `DataRoot` in `deploy.psd1`, or `/var/lib/my_site` on Linux `systemd`), all runtime stores resolve under it cleanly without colliding with git-tracked files:

- `<SCREENER_DATA_ROOT>/cache/` — OHLCV, liquidity, pairs, attention, equities, and `pair_trading/` (`cache.cache_root()`)
- `<SCREENER_DATA_ROOT>/state/supervisor.sqlite3` — SQLite WAL telemetry DB (8 tables, checkpoints, circuit breakers, rolling budgets, alert state, heartbeats) and optional `system_toggles.json`
- `<SCREENER_DATA_ROOT>/{htf,htf-budget,direction,perp,quarantine,logs}/` — private HTF generations, Direction history, Perp snapshots, relative-path quarantine payloads, and logs

To migrate an existing repo-local cache non-destructively while preserving originals and `pair_trading/supply/archive` timestamps, stop all `mysite-*` tasks and run `deploy\migrate-data-root.ps1` (`-DryRun` first).


