---
name: research:governance-d39-d42-draft
description: "DRAFT decision text for D-39..D-42 (deep bitemporal retention + DuckLake allowlist, Backtesting/Quant Mode exception, sandboxed AI Discovery, isolated deterministic execution + Tailscale-only Linux host), with the North Star non-goals and CI guards each one touches and the invariants that must not be weakened."
keywords: governance, decisions, d-39, d-40, d-41, d-42, ducklake, bitemporal, retention, quant mode, backtesting, ai discovery, execution, tailscale, linux host, guards, north star
date: 09-12-26
revision: r3 (09-12-26) — owner decisions on FRED key, extension install and experiments_queue applied after validator r2 PASS; syncs 10-12-26: D-40/D-41 with Step 8 r2.1, D-42 with Step 9 r2, Step 10 r2 and Step 11 r2.1
status: VALIDATED-DRAFT (PENDING POST-MERGE SYNC). Nothing recorded in decisions.md or north-star.md yet; each decision still needs the owner's explicit approval at UPDATE PROCESS.
---

# Governance draft: D-39 .. D-42

**STATUS: VALIDATED-DRAFT (PENDING POST-MERGE SYNC)** — validator r2 PASS; owner decisions of 09-12-26 applied.
Every `[POST-MERGE SYNC]` tag must be re-checked against main after the Narrative and Pair Trading merges.

## Summary

Four proposed owner decisions the quant-platform roadmap needs before feature code lands (roadmap §1.5). Each entry is
written in the exact `decisions.md` shape (Decision / Date / Reason / Alternatives / Consequences / Status) so an
approved entry can be appended verbatim. `decisions.md` is append-only: old entries are never edited except to mark
them superseded. North Star amendments are recorded as dated "Exception (D-n, …)" paragraphs, the pattern already used
for D-33 and D-34.

Only **D-39** gates Step 1 (bitemporal lakehouse). D-40..D-42 are drafted now so Step 1 does not close doors later;
Step 1 implements nothing under them.

**Sources and conflict order** (owner's brief): (1) code on `main` at `8b406b99` (09-12-26); (2)
`process/context/{decisions,north-star,architecture}.md` and `api/tests/tooling_guards/`; (3)
`process/research/quant-platform-roadmap.md` §1.1–1.3, §1.5, §8.2 (received as an upload 09-12-26; not yet on `main`).

**Markers.** `[POST-MERGE SYNC]`: depends on Narrative (narrative-onboarding-followup slice A) or Pair Trading work not
yet merged; re-read `main` after those merges, never guess. `[ROADMAP CHECK]`: the roadmap sections read for this
draft do not settle the point; the owner or a later roadmap section must.

### Roadmap §1.5 corrections applied (higher-ranked source wins)

| Roadmap §1.5 says | Higher-ranked source says | Used here |
|---|---|---|
| D-39 "amends D-3's ~200-bar 15m storage cap" | D-3 is the **30-coin screener cap** (`decisions.md`). The ~200-bar retention is the North Star "Data choices → Storage: Lean retention" line, implemented by `freshness.RETAIN_BARS` and `cache.write_ohlcv(retain_bars=…)`. | D-39 amends the North Star data-choice line; **D-3 is untouched**. |
| D-40 "D-2 intact on all 10 monitoring pages" | `architecture.md` lists 11 app pages + `/system` (plus `/pairs/[a]/[b]` and `/pair-trading/pair`); the web guard expects ≥12 `page.tsx`. | Monitoring pages are enumerated by route below, not counted. |
| D-41 client at `api/data/research/llm_discovery_client.py` | `test_provider_hosts_only_in_llm_client` allows provider hosts **only** in `api/data/attention/llm_client.py`. | `llm_discovery_client.py` sends through `llm_client.py`, so `test_provider_hosts_only_in_llm_client` stays unchanged (one provider-host home) and a new importer guard allows `llm_discovery_client.py` as the single named added importer. |
| D-42 code under `api/execution/` | `test_tooling_isolation.py::test_api_wheel_packages_unchanged` pins wheel packages to `analytics, data, models, routers`; every storage/DB guard scans only `data, analytics, routers, scripts`. | **Resolved (Step 9 r2 X1): `api/execution/`.** The wheel list and both scan tuples (`find_storage_and_db_violations`, `find_raw_atomic_write_violations`) gain `execution` in the same change. |
| "supervisor.sqlite3 … 8 tables" (`architecture.md`) vs "9 tables" (roadmap §1.2) | `supervisor_store.EXPECTED_TABLES` has 9 (adds `supervisor_events`). | 9 (code wins; `architecture.md` is stale on this line). |

---

## D-39 Deep bitemporal retention and DuckLake allowlist

### D-39 Deep bitemporal retention and DuckLake allowlist
- **Decision:** (owner, DD-MM-26) my_site keeps a canonical, append-only **bitemporal lakehouse** at
  `<SCREENER_DATA_ROOT>/lake/`: DuckDB + the DuckLake extension, a **SQLite catalog in WAL mode**, and **immutable,
  partitioned Parquet** data files. Every stored observation is one row
  `(series_id, event_ts_utc, knowledge_ts_utc, value, quality_flag, source_version)`; every series has exactly one
  `vintage_class` from the closed set `bitemporal_alfred | immutable_snapshot | raw_exchange | mutable_warning`. A
  revision is a new row with a later `knowledge_ts_utc`; application code never updates or deletes a lake row.
  The North Star data choice "Storage: … Lean retention: about 200 bars of 15m data per coin; nothing stored that no
  page shows" is **amended for the lake only**: the lake keeps full depth (full ALFRED vintages for FRED series, every
  closed exchange bar seen, an immutable daily snapshot of each revisable feed, daily Hyperliquid universe membership
  including `isDelisted` contracts) even where no page shows it yet. The 200-bar UI cache and every existing page
  cache keep their current behaviour.
  **Allowlist (by file name, nothing else):** `DUCKDB_CONNECT_ALLOWLIST` += `api/data/catalog_store.py` (the only
  lake connection and the only DuckLake `ATTACH`); `SQLITE_CONNECT_ALLOWLIST` += `api/data/catalog_store.py`
  (catalog bootstrap `journal_mode=WAL`, daily `wal_checkpoint(PASSIVE)` and online backup via the SQLite backup
  API, each only while the writer lock is held and every DuckDB lake connection in that process is closed) and
  += `api/data/experiments_queue.py` (the only connection to `<SCREENER_DATA_ROOT>/state/experiments.sqlite3`; a
  separate named entry, approved by the owner 09-12-26).
- **Date:** DD-MM-26. **Reason:** research is valid only on data as it was knowable at the time (roadmap §1.1).
  Today FRED is cached latest-vintage only (keyless `fredgraph.csv`, overwrite per refresh), sub-daily OHLCV is trimmed
  to 200 bars and gap-replaced, `onchain` keeps one `previous_value` per date inside a 14-day window, DefiLlama and
  Farside are overwrite-merged, `first_seen_audit` stores only a value hash, and the narrative exchange snapshot drops
  delisted perps. Each destroys history that cannot be re-fetched.
- **Alternatives:** keep lean retention and recompute on read (rejected: revisions and delistings are gone at the
  provider; the D-24 reasoning); a single `.duckdb` file (rejected: one read-write process only, roadmap §1.3);
  PostgreSQL catalog (deferred: a server to run; roadmap §8.2 "upgradeable to Postgres if multi-writer load grows");
  ArcticDB (rejected: BSL licence, §8.2); QuestDB/TimescaleDB (deferred: daemon overhead, §8.2); rewriting the seven
  existing stores (rejected: migration risk, §1.2).
- **Consequences:** `<SCREENER_DATA_ROOT>` grows monotonically (sized in the Step 1 SPEC); the lake is outside the
  checkout, never committed, and written only by PC supervisor jobs (D-36). It is additive and rollback-safe:
  the lake systems ship turned off (existing `system_toggles.json` mechanism) and, off or with `lake/` deleted, every
  page and endpoint stays byte-identical. DuckDB extensions (`ducklake`, `sqlite`) are installed only by
  `api/scripts/install_duckdb_extensions.py`, run once per machine and by one explicit `ci.yml` step; runtime code
  only `LOAD`s them. ALFRED uses a free FRED API key stored with DPAPI by `deploy/set-fred-key.ps1` and loaded only
  by `start-api.ps1` (`0600 EnvironmentFile=` on Linux). Archived history is never
  corrected retroactively (North Star non-goal kept and generalised). The catalog file is backed up with the SQLite
  backup API, never by copying a live WAL file (§8.2 "must back up the SQL catalog database"). Step 1 SPEC:
  `process/research/specs/step-01-bitemporal-lakehouse-spec.md`.
- **Status:** proposed.

**North Star paragraph to add on approval:** "Exception (D-39, DD-MM-26): the lean-retention data choice applies to
page caches only. A separate append-only bitemporal lake under the data root keeps full history for research; it shows
nothing on any page by itself and never rewrites an archived value."

### D-39: North Star items touched

| North Star item | Effect | Must NOT be weakened |
|---|---|---|
| Data choices → Storage "Lean retention ~200 bars of 15m; nothing stored that no page shows" | Amended for the lake only. | `freshness.RETAIN_BARS = {15m,1h,4h: 200}`, `TAIL_LIMIT`, `cache.write_ohlcv(retain_bars=…)`, Screener refresh-on-load and the UI cache's `gap-replaced` behaviour stay byte-for-byte as on `main`. |
| Invariant 1 "Numbers are never silently wrong" | Strengthened: a missing provider value is stored `value = NULL` + `quality_flag`, never 0. | No zero-fill, NaN or silently shortened lookback, lake included. |
| Invariant 3 "Providers sit behind adapters" | Kept. Lake ingestion reads adapter results/caches; the two new provider calls (ALFRED, Hyperliquid `metaAndAssetCtxs`) live in new `*_adapter.py` modules. | No vendor call outside `api/data/*adapter*.py`. |
| Invariant 4 "Free tiers are a constraint" | Kept. ALFRED needs a **free** FRED API key (keyless CSV cannot return vintages). | Non-goal "new paid market-data feeds" kept; key DPAPI-stored like LLM/Telegram keys, never committed. |
| Invariant 5 "History that cannot be re-fetched is archived nightly" | Strengthened (more feeds, write-once). | Narrative, LiqTide and chain-growth archives and the pytrends partial-hour fix untouched. |
| Non-goal "Retroactive correction of already-archived narrative or LiqTide history" | Kept and generalised to every lake row. | Append-only; DuckLake compaction may rewrite files but never row contents (row-hash test). |

### D-39: decisions touched

D-3 (30-coin cap): untouched. D-24 (frozen signal snapshots): untouched; the lake may read them. D-28: branch + PR.
D-36: lake jobs are PC supervisor datasets only. D-37: the lake lives under `<SCREENER_DATA_ROOT>`, which
`cache._validate_external_root` already refuses inside the checkout.

### D-39: CI guards touched

| Guard (file) | Change | Invariant that must NOT be weakened |
|---|---|---|
| `DUCKDB_CONNECT_ALLOWLIST` (`test_freshness_coverage_guards.py`) | +`api/data/catalog_store.py`. | Frozen set otherwise. `pair_trading/bar_store.py` keeps its own per-call connection and never calls `cache._connect()`; `cache._connect()` never attaches the lake. |
| `SQLITE_CONNECT_ALLOWLIST` (same) | +`api/data/catalog_store.py` (bootstrap WAL pragma, `PASSIVE` checkpoint, backup API; never while a DuckDB lake connection is open in-process), +`api/data/experiments_queue.py`. | No other new `sqlite3.connect(`; `supervisor_store.py` stays the only opener of `supervisor.sqlite3`, `direction_store.py` the only opener of `direction/history.sqlite3`. |
| `find_raw_atomic_write_violations` (same) | None. Lake Parquet is written by DuckDB inside a catalog commit (new file, then metadata swap). | Zero raw `os.replace(`/`.to_parquet(` outside `cache.py`; every non-lake mutable file still uses `cache._atomic_*`. |
| New guard (same file) | **Added:** no `ducklake:` ATTACH, `COPY … TO`, `write_parquet(` or lake `INSERT` outside `catalog_store.py`; no `UPDATE`/`DELETE` against lake tables anywhere; no DuckDB `INSTALL` in runtime modules (only `api/scripts/install_duckdb_extensions.py`). | Strengthens the atomic-write rule for the new storage type. |
| `LEGACY_CACHE_ROOT_ALLOWLIST`, `LEGACY_PARENTS_ALLOWLIST` | None. | Never grow; new modules use `cache.data_root()` / `cache.cache_root()`. |
| Guard scan scope (`data, analytics, routers, scripts`) and `test_api_wheel_packages_unchanged` | None (new modules live in `api/data/` and `api/scripts/`). | No new top-level package under `api/` without extending every scan and the wheel list in the same change. |
| `find_registry_metadata_violations` | New lake `DatasetSpec`s must pass. | Plain-English `display_name`/`report_group`/`serves_sections`, no banned tokens, acyclic. |
| `test_no_github_data_jobs.py` | None. | Only `ci.yml`; no `schedule:`/`cron:`; no `git add/commit/push`; every former data workflow keeps its PC owner. |
| `test_tooling_isolation.py` | None (DuckLake is a DuckDB extension; Polars is not added in Step 1). | No scraping tooling in `api/pyproject.toml`/`uv.lock`. |
| `web/lib/__tests__/freshness-coverage-guard.test.ts` | None (Step 1 adds no page or chart). | ≥12 `page.tsx` mount `<FreshnessStrip />`; every `*Chart.tsx` mounts `<ChartStatus />`. |
| New `api/tests/tooling_guards/test_causal_canary.py` | Added in Step 1. | Max diff exactly `0.0` for all `event_ts_utc ≤ t_0`; unregistered as-of readers fail; never skipped. |

---

## D-40 Empirical backtesting and Quant Mode (D-2 kept on monitoring pages)

### D-40 Backtesting and Quant Mode exception to D-2, confined to research routes
- **Decision:** (owner, DD-MM-26) three research routes, **`/backtest`**, **`/research`** and **`/workbench`**
  (the cross-domain stacker) (`/backtest` and `/research` confirmed by the Step 6 and Step 8 SPECs; `[ROADMAP CHECK
  §4.3: /workbench name and scope, Steps 3–4]`), are research workspaces:
  for them only, the North Star non-goals "A standalone charts/indicators page" and "Signal generation, scoring…" are
  lifted. **Directional labels (including `bullish`/`bearish`) and strategy backtest results/statistics** are allowed
  on `/backtest` and `/research` only (not `/workbench`), computed in Python only from **point-in-time lake reads**
  that pass the causal canary; each result names its lake ingest cutoff, code commit and parameter hash and is
  labelled hypothetical. The site-wide **Quant Mode** may add **verdict-free descriptive/statistical transforms** on
  monitoring routes (the same class as `/onchain`'s existing `rolling-180d-z-ema28`, e.g. robust z-score, percentile,
  rolling beta, cross-correlation, structural-break markers; for research routes the list is Step 2 r3's feature-op
  registry plus Step 7's C1 ops; `[ROADMAP CHECK §3, §4.3: Quant Mode subset, Step 4]`),
  computed in Python and shown as data with units; it never adds a directional label, signal score, ranking or
  backtest statistic there. **D-2 stays in full force on every monitoring page:** `/`, `/screener`, `/equities`,
  `/regime`, `/bitcoin-context`, `/narrative`, `/pairs` (+`/pairs/[a]/[b]`), `/onchain`, `/perp`, `/pair-trading`
  (+`/pair-trading/pair`) and `/system` `[POST-MERGE SYNC: new sub-routes under /narrative or /pair-trading from the
  in-flight branches join this list]`, apart from the label areas already approved (D-14, D-32, D-33 `/perp`, D-34
  `DirectionWorkbench.tsx`/`DirectionDial.tsx`). Nothing from the research routes feeds the D-33 Perp hand-over or the
  D-34 direction engine except through those flows' existing owner confirmation. Quant Mode collapses chrome visually
  but never unmounts `<FreshnessStrip />` or `<ChartStatus />`. `perp/registry.py`'s ban on unverified probability and
  leverage claims stays.
- **Date:** DD-MM-26. **Reason:** the owner wants to test ideas against history (roadmap §2) without test output
  nudging the monitoring pages; confinement is the same mechanism as D-14/D-32/D-33/D-34.
- **Alternatives:** backtests on monitoring pages (rejected: widens D-2); a hide-toggle (rejected for D-2's reason:
  hidden logic survives); no backtesting (rejected by the roadmap).
- **Consequences:** `test_perp_label_scope.py` may gain a route-scoped label allowance for `/backtest` and `/research`
  (the Step 6 and Step 8 SPECs take none: their pages use positive / negative and long / short wording)
  files only; `/workbench` and Quant Mode on monitoring routes get **no** label allowance (transforms are numbers, not
  words). Backtests run in `mysite-research-worker`,
  never in `mysite-api`. Removing the routes removes the exception (guard-tested like D-33 S5).
- **Status:** proposed (needed at the backtesting step, not Step 1).

| Touched rule | Effect | Must NOT be weakened |
|---|---|---|
| D-2 | Labels and backtest statistics on `/backtest`, `/research` only; verdict-free transforms allowed in Quant Mode everywhere. | All D-2 banned outputs stay deleted on monitoring pages; D-14/D-32/D-33/D-34/D-35 keep their exact scopes. |
| Non-goal "standalone charts/indicators page" | Lifted for `/backtest`, `/research`, `/workbench`. | Still a non-goal for every monitoring page (Quant Mode transforms overlay existing charts; they add no standalone page). |
| Non-goal "signal generation, scoring" | Lifted for `/backtest`, `/research` only. | Never on `/workbench` or monitoring pages. |
| Non-goal "computed 'outperforming' label, rank text or 'rising/hottest' verdict on any chart" | Kept on monitoring pages. | No such label leaks into monitoring routes. |
| D-32 ("no strategy statistics" on BTC legs) | Kept. | The dormant BTC legs strip (D-35) gains no backtest statistic. |
| D-33 (no confidence/probability, sizing, leverage, levels in PERP) | Kept. | `/perp` gains no backtest number. |

**Guards:** `test_perp_label_scope.py` (`LABEL_PATTERN`, `PERP_LABEL_ALLOWED`, `DIRECTION_LABEL_ALLOWED`,
`SOURCE_ROOTS`, route inventory `web/e2e/route-inventory.ts`): at most the `/backtest` and `/research` file scopes, and
only if a later step needs them (Steps 6 and 8 need none)
(not `/workbench`, not Quant Mode transform modules);
scan roots and the planted-label negative tests stay. `PAGE_ROUTER_CONTRACTS` / `find_unregistered_page_routers`:
research routers registered with a domain and `chart_health` like any page (no `UTILITY_ROUTERS` shortcut).
`BANNED_COPY_RE`: unchanged (dataset metadata stays verdict-free). `freshness-coverage-guard.test.ts`: no exemption;
research pages mount `<FreshnessStrip />`, research charts mount `<ChartStatus />`. New at that step: a guard that no
monitoring-page module imports research/backtest modules; every backtest data reader registered in the causal canary.

---

## D-41 Sandboxed AI hypothesis discovery (extends D-38)

### D-41 Sandboxed AI hypothesis discovery, extending D-38
- **Decision:** (owner, DD-MM-26) an LLM may **propose** hypotheses only as constrained, schema-validated causal
  expressions (data, not code), with a mechanism statement and falsification criteria. Discovery LLM calls happen only
  in a short-lived, owner-started **proposer process** (`api/scripts/discover_propose.py`, launched by
  `deploy/run-discover-propose.ps1`, which loads only `GROQ_API_KEY`); it sends through
  **`api/data/research/llm_discovery_client.py`**, which sends through the existing `llm_client.py`, so
  `llm_client.py` stays the single provider-host home. The proposer never reads the lake and sees only Zone-1
  results, prior expressions and the zone plan's series-metadata snapshot. **Provider:** the D-38 Cloudflare free
  plan does not fit iterative search (about 500 neurons/day of headroom next to narrative's 9,000, below
  `llm_client`'s 1,600-neuron default reserve), so discovery uses the **Groq free plan** (`openai/gpt-oss-120b`,
  already in `PROVIDER_HOSTS`; ≤ 20 calls/day, ≤ 40 if narrative also uses Groq, ≤ ~4K tokens per call, ≥ 60 s
  apart); Cloudflare is refused for discovery, so narrative onboarding's neurons and 14-call reserve are never
  touched. An optional **offline symbolic-regression runner** (PySR 2.7.x in `--group discovery`, Julia
  pre-provisioned and run offline) is a separate owner-started CLI (`api/scripts/run_pysr.py`) on Zone 1 only, never
  inside the research worker; installation is deferred until the LLM loop has Zone-2 candidates. Every tried
  hypothesis is recorded in the append-only, hash-chained trial ledger (`experiments.sqlite3`, outside the
  repository); multiple-testing accounting uses ONC `N_eff` (prescreen runs count as one look each) and Romano–Wolf
  stepdown on the Zone-1 and Zone-2 families. Evaluation runs only in `mysite-research-worker`, which has no network,
  against read-only lake data split into physically separate **Zone 1 (discovery sandbox), Zone 2 (validation gate),
  Zone 3 (one-shot holdout vault)**. Expression grammar and zone split: `step-07-ai-firewall-dsl-spec.md` r2.1
  (zone split dates are an owner CLI parameter). Candidates clearing Zone 2 become immutable promotion dossiers; the
  owner's decisions (`approve_zone3`, then `approved_for_paper | rejected | archived`) are hash-chained and change
  nothing else (`step-08-ai-discovery-dossiers-spec.md` r2.1). Approval records, ledgers and dossiers live outside the
  repository and are git-ignored. Nothing machine-proposed reaches a monitoring page, a hand-over or an owner file
  without explicit owner approval. Recorded in `decisions.md` before Step 7 EXECUTE (owner, 09-12-26 and 10-12-26).
- **Date:** DD-MM-26. **Reason:** discovery is safe only if a proposal cannot touch code, network, holdout data or
  pages by itself; D-38 and architecture pattern 7 already say "the model only drafts; the owner approves".
- **Alternatives:** model-written Python in a subprocess sandbox (rejected: code-execution surface; conflicts with the
  `llm_*` no-subprocess guard); paid provider (rejected: D-38); Cloudflare sub-budget (rejected: does not fit the free
  plan next to narrative); a second provider-host home (rejected: weaker than routing through `llm_client.py`);
  PySR inside the worker (rejected: Julia memory and native sockets in a long-lived service); auto-promotion
  (rejected: D-2, D-31).
- **Consequences:** one provider-host home (`llm_client.py`); `llm_discovery_client.py` is the one added importer of
  it; Groq is the second provider use after D-38; zone separation is enforced in CI.
- **Status:** proposed (needed at the AI-discovery step, not Step 1).

| Touched rule | Effect | Must NOT be weakened |
|---|---|---|
| D-38 | Discovery uses Groq free, not narrative's Cloudflare neurons. | Narrative's Cloudflare free plan, 9,000 cap and 14-call reserve untouched; OpenRouter dropped. |
| D-2, D-40 | Proposals and results are research-route only. | Nothing machine-proposed on monitoring pages. |
| D-31 / architecture pattern 7 | Applied to discovery. | Owner files in `api/data/` never edited by software. |

**Guards:** `test_provider_hosts_only_in_llm_client` / `LLM_CLIENT` / `PROVIDER_HOSTS`: unchanged; a new importer
guard allows exactly one added importer of `llm_client` (`llm_discovery_client.py`); `openrouter.ai` stays banned
everywhere. `test_llm_modules_no_subprocess_no_git` (today globs `api/data/attention/llm_*.py` only): extended to
`api/data/research/**`, `discover_propose.py` and `run_pysr.py`.
`test_llm_test_modules_apply_deny_network`: extended to discovery tests. `test_approval_store_guard.py`
(`*.approval.json` and `**/approvals/` ignored, none tracked): extended to trial ledgers.
`test_overlay_location_outside_checkout_and_git_add_paths`: discovery outputs also outside the checkout.
`test_import_boundary.py` pattern (network roots `httpx`, `requests`, `socket`, …): new guard that the research worker
and zone modules import none of them. New: Zone 3 path never readable by Zone 1 code.

---

## D-42 Isolated deterministic execution and private Tailscale-only Linux host

> Roadmap §1.3 and §1.5 make this **trade execution** on Hyperliquid (`mysite-exec`, `exec_ledger.sqlite3`). It
> reverses a North Star non-goal, so approval is the owner's alone; this draft is the narrowest form consistent with
> the roadmap sections read.

### D-42 Isolated deterministic execution; optional private Tailscale-only Linux host
- **Decision:** (owner, DD-MM-26)
  1. **Scoped exception** to the North Star non-goal "Trade execution or order placement": orders may be placed only
     by a dedicated **`mysite-exec`** process with its own ledger **`<SCREENER_DATA_ROOT>/state/exec_ledger.sqlite3`**,
     never by `mysite-api`, the FreshnessSupervisor, `mysite-research-worker`, a web route or an LLM.
  2. **Determinism:** the same (approved rule version, lake knowledge cut-off, market inputs, parameters) gives the
     same intended orders; every decision is recorded in the ledger with those inputs.
  3. **Isolation:** the execution package never imports an LLM module; `api/routers/` and `api/analytics/` never
     import Hyperliquid signing keys or the signing client. Keys encrypted at rest (DPAPI / `0600`
     `EnvironmentFile=`), never committed, unreadable by the API process. Off by default, armed only by an explicit
     owner action, dry-run first, with kill switches the API can trigger but not bypass. Venues, wallets, sleeves,
     limits and rollout phases are fixed by the Step 9–11 SPECs (execution scope table below); each still needs its
     own owner approval.
  4. **Host option:** the `deploy/README.md` hard stop "Do NOT move this to a cloud host or anything paid" is relaxed
     **only** for a private Linux execution host reachable solely over Tailscale, using `deploy/systemd/` units. The
     other hard stops stay: no Tailscale Funnel, no port forwarding/dynamic DNS/subnet router/exit node, no bind to
     `0.0.0.0`. D-1 and "no public endpoint" unchanged. The host runs only the `mysite-exec*` units, binds no IP
     socket, and reaches only Hyperliquid, Telegram and the PC's tailnet address. Default host: a home Linux
     mini-PC on UPS; a rented Tailscale-only VPS only with the owner's spend approval, same units and preflight gate.
     The Windows PC may run `live` for the Phase 3 tranche only (Step 11 r2.1, Q1–Q2).
- **Date:** DD-MM-26. **Reason:** roadmap §1.3/§6; isolation keeps a fault in research or display from reaching an
  order; determinism makes every order auditable.
- **Alternatives:** execution inside the API (rejected: blast radius; "CORS is not authentication", Perp S3 note);
  public cloud host (rejected: D-1, North Star); no execution (keeps the non-goal; owner's choice).
- **Consequences:** North Star gains an "Exception (D-42, …)" paragraph. D-33's page rules (no sizing, leverage,
  levels, shorts on PERP) stay for pages; any execution beyond D-33's long-only scope needs its own decision.
- **Status:** proposed (execution step, not Step 1).

| Touched rule | Effect | Must NOT be weakened |
|---|---|---|
| Non-goal "Trade execution or order placement" | Scoped exception for `mysite-exec` only. | No order from any other process, route, model or LLM. |
| Non-goal "Public deployment or a publicly reachable URL"; D-1 | Kept. | Tailscale-only; all other `deploy/README.md` hard stops. |
| Non-goal "Auth, billing, multi-tenancy or any second user" | Kept. | One user. |
| `deploy/README.md` "Do NOT move this to a cloud host or anything paid" | Relaxed for a Tailscale-only Linux execution host only. | Funnel, port forwarding, `0.0.0.0` binds stay forbidden. |
| D-33 | Kept for pages. | Pages never show size, leverage or levels. |
| D-28, D-36, D-37 | Kept. | No execution job on GitHub; nothing runs from the live checkout. |

**Execution scope (synced 10-12-26 from `step-09-execution-core-allocator-spec.md` r2, `step-10-nautilus-hyperliquid-paper-spec.md` r2 and `step-11-live-rollout-tca-decay-spec.md` r2.1; resolves this entry's `[ROADMAP CHECK]`):**

| Item | Resolution |
|---|---|
| Venues | Hyperliquid perps only, BTC and ETH. HIP-3, spot and other venues need a new decision. |
| Wallets | One isolated subaccount; two agent wallets per environment (trading; `scheduleCancel` control); the master key never on a my_site machine; agents cannot withdraw. |
| Sleeves | `htf` / `mtf` / `ltf`, long-only (`allow_short = false`, D-33). A live sleeve needs a Step 6 `clears` report or a Step 8 `approved_for_paper` dossier, carried into a signed `approve_rule_set` by hand (never automatic), plus a passing 42-day Phase 2 shadow report for the same strategy. |
| Limits | Firewall F1–F7; kill switches at 2 % / 4 % daily loss and 10 % drawdown on flow-neutral NAV units; capital tranches hard-coded in code: Phase 3 $500–$2,000 equity, $2,000 gross notional cap, 1.0×; Phase 4 $5k → $12.5k → $25k at 1.0×, one signed step at a time after ≥ 30 days, ≥ 20 fills, zero incidents and a passing 30-day TCA. Raising a ceiling is a code PR. |
| Rollout phases | Dry run (Step 9) → Phase 1 testnet ≥ 14 days + drills → Phase 2 mainnet-data shadow 42 days (Step 10) → Phase 3 micro-live → Phase 4 tranches (Step 11). |
| Package location (open question 1) | `api/execution/` (Step 9 r2 X1). |
| Paid host (open question 1) | Home mini-PC by default; a Tailscale-only VPS only with the owner's spend approval. |
| Feedback loops | TCA and alpha-decay reports are read-only; nothing changes rule sets, Step 5 constants or the lake automatically. A decay breach only throttles (Tier 1). |

**Guards:** new AST import-boundary guard modelled on `test_import_boundary.py`: the execution package imports no LLM
module; `api/routers/` and `api/analytics/` import no signing key/client (`test_execution_boundary.py`, Step 9 r2,
with Step 10/11 named exceptions `hl_info.py` and `feed_client.py` and no `bind` / `listen` in `api/execution/`).
`execution` is added to `test_api_wheel_packages_unchanged` and both scan tuples (corrections table). Unchanged and must stay green:
`test_git_flow_guard.py`, `test_no_github_data_jobs.py`, `test_cloud_guard.py`, `test_resource_host_guard.py`,
`test_perp_label_scope.py`, `test_perp_local_guards.py`. New at those steps: `api/tests/deploy/test_systemd_units_guard.py` (Step 11: per-unit profiles, no `0.0.0.0`
bind, no Funnel or exposure words, keys only in `0600 EnvironmentFile=`, `SocketBindDeny=any`);
`exec_ledger.sqlite3`'s single opener added to `SQLITE_CONNECT_ALLOWLIST` by name.

---

## Open questions (owner: j)

Resolved 09-12-26 and removed: the FRED API key (approved, DPAPI) and the separate `experiments_queue.py` allowlist
entry (approved). Resolved 10-12-26 and removed: D-42 package location (`api/execution/`) and paid host (home mini-PC
default; VPS only with spend approval), see the D-42 execution scope table. Still open, does not block Step 1:

1. D-40: roadmap counts "10 monitoring pages"; this draft enumerates 11 routes + `/system`. Confirm the list.
