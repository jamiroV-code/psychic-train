---
name: research:governance-d39-d42-draft
description: "Approved decision text for D-39 to D-52; D-43 stands in the ops spec, D-49 in the Step O spec (D-39 to D-42: deep bitemporal retention + DuckLake allowlist, Backtesting/Quant Mode exception, sandboxed AI Discovery, isolated deterministic execution + Tailscale-only Linux host), with the North Star non-goals and CI guards each one touches and the invariants that must not be weakened."
keywords: governance, decisions, d-39, d-40, d-41, d-42, ducklake, bitemporal, retention, quant mode, backtesting, ai discovery, execution, tailscale, linux host, guards, north star
date: 09-12-26
revision: r3 (09-12-26) — owner decisions on FRED key, extension install and experiments_queue applied after validator r2 PASS; syncs 10-12-26: D-40/D-41 with Step 8 r2.1, D-42 with Step 9 r2, Step 10 r2 and Step 11 r2.1
status: APPROVED 21-12-26 (owner decisions brief): D-39, D-40, D-41, D-42, D-45, D-48 approved (D-43 in the ops spec); D-44, D-46, D-47 approved earlier; D-49, D-50 approved 22-12-26; D-51 and D-52 approved 23-12-26. Not yet recorded in decisions.md or north-star.md: each is recorded with the first PR of its step.
---

# Governance: D-39 .. D-52 (approved)

**STATUS: APPROVED 21-12-26** — every decision in this file is approved by the owner (D-39 to D-42, D-45, D-48 on 21-12-26 with the syncs in each status line; D-44 on 14-12-26; D-46 on 18-12-26; D-47 on 19-12-26; D-49, Step O, on 22-12-26, text in the Step O spec; D-50, Step C, on 22-12-26, D-51, Step Q, and D-52, Step V, on 23-12-26, at the end of the decisions below). Validator r2 PASS; owner decisions of 09-12-26 applied.
The former POST-MERGE SYNC tags were re-checked against main 40987387 on 22-12-26 and are closed.

## Summary

The owner's decisions for the big upgrade, all approved. The file name still says "draft"; it stays, because other documents link to it. D-39 to D-42
come from the roadmap (§1.5), the later ones from the step that needed them. Each entry is
written in the exact `decisions.md` shape (Decision / Date / Reason / Alternatives / Consequences / Status) so an
entry can be appended verbatim. `decisions.md` is append-only: old entries are never edited except to mark
them superseded. North Star amendments are recorded as dated "Exception (D-n, …)" paragraphs, the pattern already used
for D-33 and D-34.

Only **D-39** gates Step 1 (bitemporal lakehouse). Step 1 implements nothing under D-40 to D-42.

**Sources and conflict order** (owner's brief): (1) code on `main` at `8b406b99` (09-12-26); (2)
`process/context/{decisions,north-star,architecture}.md` and `api/tests/tooling_guards/`; (3)
`process/research/quant-platform-roadmap.md` §1.1–1.3, §1.5, §8.2 (received as an upload 09-12-26; not yet on `main`).

**Markers.** `[SYNCED 22-12-26]`: a Narrative or Pair Trading fact re-read on main 40987387. `[ROADMAP CHECK]`: the roadmap sections read for this
draft do not settle the point; the owner or a later roadmap section must.

### Roadmap §1.5 corrections applied (higher-ranked source wins)

| Roadmap §1.5 says | Higher-ranked source says | Used here |
|---|---|---|
| D-39 "amends D-3's ~200-bar 15m storage cap" | D-3 is the **30-coin screener cap** (`decisions.md`). The ~200-bar retention is the North Star "Data choices → Storage: Lean retention" line, implemented by `freshness.RETAIN_BARS` and `cache.write_ohlcv(retain_bars=…)`. | D-39 amends the North Star data-choice line; **D-3 is untouched**. |
| D-40 "D-2 intact on all 10 monitoring pages" | `architecture.md` lists 11 app pages + `/system` (plus `/pairs/[a]/[b]` and `/pair-trading/pair`); the web guard expects ≥12 `page.tsx`. | Monitoring pages are enumerated by route below, not counted. |
| D-41 client at `api/data/research/llm_discovery_client.py` | `test_provider_hosts_only_in_llm_client` allows provider hosts **only** in `api/data/attention/llm_client.py`. | `llm_discovery_client.py` sends through `llm_client.py`, so `test_provider_hosts_only_in_llm_client` stays unchanged (one provider-host home) and the guard on importers names `llm_discovery_client.py` as the one that Step 8 adds (shared list `LLM_CLIENT_IMPORTERS`, Step O phase O-1). |
| D-42 code under `api/execution/` | `test_tooling_isolation.py::test_api_wheel_packages_unchanged` pins wheel packages to `analytics, data, models, routers`; every storage/DB guard scans only `data, analytics, routers, scripts`. | **Resolved (Step 9 r2 X1): `api/execution/`.** The wheel list and both scan tuples (`find_storage_and_db_violations`, `find_raw_atomic_write_violations`) gain `execution` in the same change. |
| "supervisor.sqlite3 … 8 tables" (`architecture.md`) vs "9 tables" (roadmap §1.2) | `supervisor_store.EXPECTED_TABLES` has 9 (adds `supervisor_events`). | 9 (code wins; `architecture.md` is stale on this line). |

---

## D-39 Deep bitemporal retention and DuckLake allowlist

### D-39 Deep bitemporal retention and DuckLake allowlist
- **Decision:** (owner, 21-12-26) my_site keeps a canonical, append-only **bitemporal lakehouse** at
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
  += `api/data/experiments_queue.py` (the only connection to `<SCREENER_DATA_ROOT>/state/research/experiments.sqlite3`; a
  separate named entry, approved by the owner 09-12-26).
- **Date:** 21-12-26. **Reason:** research is valid only on data as it was knowable at the time (roadmap §1.1).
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
- **Status:** **APPROVED 21-12-26 by the owner** (decisions brief, option A). Recorded in `decisions.md` with the Step 1 PR.

**North Star paragraph to add on approval:** "Exception (D-39, 21-12-26): the lean-retention data choice applies to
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
- **Decision:** (owner, 21-12-26) three research routes, **`/backtest`**, **`/research`** and **`/workbench`**
  (the cross-domain stacker) (`/backtest` and `/research` confirmed by the Step 6 and Step 8 SPECs; `[RESOLVED 21-12-26 by Step 3 r1 (c): /workbench is the catalog stacker,
  data and verdict-free transforms only]`), are research workspaces:
  for them only, the North Star non-goals "A standalone charts/indicators page" and "Signal generation, scoring…" are
  lifted. **Directional labels (including `bullish`/`bearish`) and strategy backtest results/statistics** are allowed
  on `/backtest` and `/research` only (not `/workbench`), computed in Python only from **point-in-time lake reads**
  that pass the causal canary; each result names its lake ingest cutoff, code commit and parameter hash and is
  labelled hypothetical. The site-wide **Quant Mode** may add **verdict-free descriptive/statistical transforms** on
  monitoring routes (the same class as `/onchain`'s existing `rolling-180d-z-ema28`, e.g. robust z-score, percentile,
  rolling beta, cross-correlation, structural-break markers; for research routes the list is Step 2 r3's feature-op
  registry plus Step 7's C1 ops; `[RESOLVED 21-12-26 by Step 4 r1 (c): the monitoring subset is `MONITORING_OPS` with band-free aliases, Step 2 addendum S34 R8-R9]`),
  computed in Python and shown as data with units; it never adds a directional label, signal score, ranking or
  backtest statistic there. **D-2 stays in full force on every monitoring page:** `/`, `/screener`, `/equities`,
  `/regime`, `/bitcoin-context`, `/narrative`, `/pairs` (+`/pairs/[a]/[b]`), `/onchain`, `/perp`, `/pair-trading`
  (+`/pair-trading/pair`, `/pair-trading/timeline`) and `/system` `[SYNCED 22-12-26: the list is complete for main 40987387; log G-01 is closed]`, apart from the label areas already approved (D-14, D-32, D-33 `/perp`, D-34
  `DirectionWorkbench.tsx`/`DirectionDial.tsx`). Nothing from the research routes feeds the D-33 Perp hand-over or the
  D-34 direction engine except through those flows' existing owner confirmation. (D-52, 23-12-26, amends D-34: a calculated reading may stand beside the confirmed one, and never replaces it.) Quant Mode collapses chrome visually
  but never unmounts `<FreshnessStrip />` or `<ChartStatus />`. `perp/registry.py`'s ban on unverified probability and
  leverage claims stays.
- **Date:** 21-12-26. **Reason:** the owner wants to test ideas against history (roadmap §2) without test output
  nudging the monitoring pages; confinement is the same mechanism as D-14/D-32/D-33/D-34.
- **Alternatives:** backtests on monitoring pages (rejected: widens D-2); a hide-toggle (rejected for D-2's reason:
  hidden logic survives); no backtesting (rejected by the roadmap).
- **Consequences:** `test_perp_label_scope.py` may gain a route-scoped label allowance for `/backtest` and `/research`
  (the Step 6 and Step 8 SPECs take none: their pages use positive / negative and long / short wording)
  files only; `/workbench` and Quant Mode on monitoring routes get **no** label allowance (transforms are numbers, not
  words). Backtests run in `mysite-research-worker`,
  never in `mysite-api`. Removing the routes removes the exception (guard-tested like D-33 S5).
- **Status:** **APPROVED 21-12-26 by the owner** (decisions brief, option A), with two owner syncs: (1) Quant Mode statistics on monitoring pages are band-free and pass the `no_verdict.py` gate (`api/tests/pair_trading/no_verdict.py` `FIELD_WORDS` bans `score`, `rank`, `signal`, ...): use names like `spread_standardized` and `share_below`, never `score`/`rank` substrings, and draw no ±2σ or 10/90 threshold bands; (2) monitoring pages are defined by a **rule**, not a list: every route except `/backtest`, `/research` (including every `/research/*` sub-route, e.g. `/research/momentum` under D-44) and `/workbench`. `/portfolio` (D-47) and every future page are therefore monitoring pages under D-2. Open question 1 below is closed by this rule.
- **Pair Trading sync (14-12-26):** `/pair-trading/timeline` (on `main` since Phase 07, rebuilt by Timetable v2
  Slices 1a and 1b) joins the monitoring list above. The Pair Trading UI upgrade ships a **section-scoped Quant
  Mode** before Steps 3–4 (owner decision QU-6; `pair-trading-ui-upgrade_12-12-26` spec 4.3 and 8.7; build slice
  PT-UI-1, merged to `main` 14-12-26: PR #295, merge `19546b1`; review fixes PR #296, merge `bee0712`). It is CSS only: the `q` key or a pill sets `data-quant-mode` on `<html>` at
  ≥ 1024 px, the choice is stored per device and the attribute is removed when the section unmounts. It hides the
  rail (`AppNav`'s `.app-rail`: visibility hidden, width 0) but keeps `AppNav`, `<FreshnessStrip />`, every `<ChartStatus />` and one CoinGecko attribution mounted, and
  it adds **no transform**. It comes with a keymap registry (`web/lib/pair-trading/keymap.ts`), a palette and an
  epoch bus (`web/components/pair-trading/shared/epoch-sync.ts`; its island half joins in PT-UI-2). Steps 3–4 adopt all four: they move the switch into the root layout, keep the `data-quant-mode`
  attribute and lift the registry site-wide. The verdict-free transforms this decision allows on monitoring routes
  arrive only with those steps.

| Touched rule | Effect | Must NOT be weakened |
|---|---|---|
| D-2 | Labels and backtest statistics on `/backtest`, `/research` only; verdict-free transforms allowed in Quant Mode everywhere. D-52 (23-12-26) adds one exception, for calculated readings in the direction area of `/` only. | All D-2 banned outputs stay deleted on monitoring pages; D-14/D-32/D-33/D-34/D-35 keep their exact scopes. |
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
- **Decision:** (owner, 21-12-26) an LLM may **propose** hypotheses only as constrained, schema-validated causal
  expressions (data, not code), with a mechanism statement and falsification criteria. Discovery LLM calls happen only
  in a short-lived, owner-started **proposer process** (`api/scripts/discover_propose.py`, launched by
  `deploy/run-discover-propose.ps1`, which loads only `GROQ_API_KEY`); it sends through
  **`api/data/research/llm_discovery_client.py`**, which sends through the existing `llm_client.py`, so
  `llm_client.py` stays the single provider-host home. The proposer never reads the lake and sees only Zone-1
  results, prior expressions and the zone plan's series-metadata snapshot. **Provider:** the D-38 Cloudflare free
  plan does not fit iterative search (about 500 neurons/day of headroom next to narrative's 9,000, below
  `llm_client`'s 1,600-neuron default reserve), so discovery uses the **Groq free plan** by default (or a provider approved under D-46 within its 5 USD/month cap; owner sync 21-12-26) (`openai/gpt-oss-120b`,
  already in `PROVIDER_HOSTS`; ≤ 18 calls/day on gpt-oss-120b (+ shared ≤ 10 overflow on qwen3.8-27b; Step O r2.3 A6, 22-12-26), ≤ 5.5K tokens per call, ≥ 60 s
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
- **Date:** 21-12-26. **Reason:** discovery is safe only if a proposal cannot touch code, network, holdout data or
  pages by itself; D-38 and architecture pattern 7 already say "the model only drafts; the owner approves".
- **Alternatives:** model-written Python in a subprocess sandbox (rejected: code-execution surface; conflicts with the
  `llm_*` no-subprocess guard); paid provider (rejected: D-38); Cloudflare sub-budget (rejected: does not fit the free
  plan next to narrative); a second provider-host home (rejected: weaker than routing through `llm_client.py`);
  PySR inside the worker (rejected: Julia memory and native sockets in a long-lived service); auto-promotion
  (rejected: D-2, D-31).
- **Consequences:** one provider-host home (`llm_client.py`); `llm_discovery_client.py` is the one importer that Step 8 adds
  to it; Groq is the second provider use after D-38; zone separation is enforced in CI.
- **Status:** **APPROVED 21-12-26 by the owner** (decisions brief, option A), with one owner sync: the provider clause reads "Groq free plan by default, or any provider approved under D-46 within its 5 USD/month cap, through `llm_client.py`, keys only in `/etc/my_site/discovery.env`", so D-41 and D-46 agree.

| Touched rule | Effect | Must NOT be weakened |
|---|---|---|
| D-38 | Discovery uses Groq free, not narrative's Cloudflare neurons. | Narrative's Cloudflare free plan, 9,000 cap and 14-call reserve untouched; OpenRouter dropped. |
| D-2, D-40 | Proposals and results are research-route only. | Nothing machine-proposed on monitoring pages. |
| D-31 / architecture pattern 7 | Applied to discovery. | Owner files in `api/data/` never edited by software. |

**Guards:** `test_provider_hosts_only_in_llm_client` / `LLM_CLIENT` stay; Step 8 does not touch `PROVIDER_HOSTS` (Step R4a adds the Gemini host, Step 8A
Anthropic's). One guard with the list `LLM_CLIENT_IMPORTERS` (built in O-1) names every importer of `llm_client`; Step 8 adds one, `llm_discovery_client.py`; `openrouter.ai` stays banned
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
- **Decision:** (owner, 21-12-26)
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
  4. **Host option (amended 14-12-26, Ops Q1 = B):** all live tranches (`P3` and `P4*`) run co-hosted on the single home
     Linux server laptop (`justowling`) reachable solely over Tailscale, using `deploy/systemd/` units,
     `exec-isolated.slice`, separate `/var/lib/my_site_exec*` roots, and Healthchecks.io off-host alerting (D-45). No
     second dedicated exec host or VPS is used. The hard stops stay: no cloud or paid hosting, no Tailscale Funnel, no
     port forwarding/dynamic DNS/subnet router/exit node, no bind to `0.0.0.0`. D-1 and "no public endpoint" unchanged.
     `mysite-exec` binds no IP socket and reaches only Hyperliquid, Telegram and the laptop's tailnet address. The
     Windows PC may run `live` for the Phase 3 tranche only (Step 11 r2.1, Q2).
- **Date:** 21-12-26. **Reason:** roadmap §1.3/§6; isolation keeps a fault in research or display from reaching an
  order; determinism makes every order auditable.
- **Alternatives:** execution inside the API (rejected: blast radius; "CORS is not authentication", Perp S3 note);
  public cloud host (rejected: D-1, North Star); no execution (keeps the non-goal; owner's choice).
- **Consequences:** North Star gains an "Exception (D-42, …)" paragraph. D-33's page rules (no sizing, leverage,
  levels, shorts on PERP) stay for pages; any execution beyond D-33's long-only scope needs its own decision.
- **Status:** **APPROVED 21-12-26 by the owner** (decisions brief, option A). Approval starts no build and moves no money: every live tranche, and any scope beyond BTC/ETH long-only, still needs its own explicit owner sign-off.

| Touched rule | Effect | Must NOT be weakened |
|---|---|---|
| Non-goal "Trade execution or order placement" | Scoped exception for `mysite-exec` only. | No order from any other process, route, model or LLM. |
| Non-goal "Public deployment or a publicly reachable URL"; D-1 | Kept. | Tailscale-only; all other `deploy/README.md` hard stops. |
| Non-goal "Auth, billing, multi-tenancy or any second user" | Kept. | One user. |
| `deploy/README.md` "Do NOT move this to a cloud host or anything paid" | Kept (Ops Q1 = B, 14-12-26: single home Linux laptop, no VPS). | Funnel, port forwarding, `0.0.0.0` binds, cloud/paid hosting stay forbidden. |
| D-33 | Kept for pages. | Pages never show size, leverage or levels. |
| D-28, D-36, D-37 | Kept. | No execution job on GitHub; nothing runs from the live checkout. |

**Execution scope (synced 10-12-26 from `step-09-execution-core-allocator-spec.md` r2, `step-10-nautilus-hyperliquid-paper-spec.md` r2 and `step-11-live-rollout-tca-decay-spec.md` r2.1; resolves this entry's `[ROADMAP CHECK]`):**

| Item | Resolution |
|---|---|
| Venues | Hyperliquid perps only, BTC and ETH. HIP-3, spot and other venues need a new decision. |
| Wallets | One isolated subaccount; one agent wallet per environment while the installed `nautilus_trader` (1.231.0) has no `scheduleCancel` call (Step 10 a5; a second wallet for that call only with a later version); the master key never on a my_site machine; agents cannot withdraw. |
| Sleeves | `htf` / `mtf` / `ltf`, long-only (`allow_short = false`, D-33). A live sleeve needs a Step 6 `clears` report or a Step 8 `approved_for_paper` dossier, carried into a signed `approve_rule_set` by hand (never automatic), plus a passing 42-day Phase 2 shadow report for the same strategy. |
| Limits | Firewall F1–F7; kill switches at 2 % / 4 % daily loss and 10 % drawdown on flow-neutral NAV units; capital tranches hard-coded in code: Phase 3 $500–$2,000 equity, $2,000 gross notional cap, 1.0×; Phase 4 $5k → $12.5k → $25k at 1.0×, one signed step at a time after ≥ 30 days, ≥ 20 fills, zero incidents and a passing 30-day TCA. Raising a ceiling is a code PR. |
| Rollout phases | Dry run (Step 9) → Phase 1 testnet ≥ 14 days + drills → Phase 2 mainnet-data shadow 42 days (Step 10) → Phase 3 micro-live → Phase 4 tranches (Step 11). |
| Package location (open question 1) | `api/execution/` (Step 9 r2 X1). |
| Paid host (open question 1) | Superseded 14-12-26 by Ops Q1 = B: single home Linux laptop (`justowling`) for `P3` and `P4*`; no second box or VPS. |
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

## Pair Trading sync (14-12-26)

Facts from Pair Trading work merged after r3 (Timetable v2 Slice 1a, merge `5c39156`; Slice 1b, merge `5d4b4b7`; Slice 2, merge `e53133d`)
that the D-39..D-42 guard tables and the step specs rely on:

| Change on `main` | Effect here |
|---|---|
| New package `api/middleware/` (`server_timing.py`: pure ASGI `Server-Timing`, the outermost middleware in `api/main.py`) | Outside the wheel list (`analytics, data, models, routers`) and outside both storage scan tuples; it opens no storage. Step 9's wheel-list edit (X1) still adds only `execution`. A later guard that expects every `api/` code package in the scans must list `middleware` too. |
| `api/main.py` lifespan starts the timeline index prewarm (skipped when `SCREENER_REFRESH_WORKER=0`) | Steps 2, 6 and 8 still add one `include_router` each; nothing else in `api/main.py` changes for them. |
| `api/pyproject.toml`: `orjson==3.11.9` (main) and `hypothesis==6.173.2` (group `dev`) | Baseline, not a step addition: the lock-diff gates (Step 2 S2-G14, Step 5 `polars`, Step 6 H20, Step 9 E17, Step 10 E15) compare against `main` at each step's PLAN. |
| `/api/pair-trading/timeline` serves only the v2 columnar contract | No quant step reads it. Timetable v2's research export (Slice 7) maps to Step 1's canonical row; see the Step 1 "Pair Trading ids" row. |
| Section Quant Mode, keymap registry, palette and epoch bus (PT-UI-1, merged 14-12-26: PR #295, review fixes PR #296) | D-40 "Pair Trading sync" note; Step 6 C7. |
| `GET /api/pair-trading/timeline/context` (Timetable v2 Slice 2, PR #298, merge `e53133d`): calendar tiles (1h ISO week, 4h month, 1d quarter) of the L1 context series (pair ratio, leg changes, standardised spread, BTC vs its 200-day average, share above average) and the L1b strip (`corr`, `vol-ratio`, `volume-relative`, `hedge-ratio`); pure numerics in `api/analytics/pair_trading/timeline_context.py` (`rolling_spread`, `rolling_corr`, `rolling_vol_ratio`, `rolling_relative`, `rolling_average_distance`) | No quant step reads it. L1b `corr` is Pearson on paired **simple** % returns over 20 or 60 days (`c_l`), so it is not Step 2's `fisher_corr` (log returns, Fisher-z CI) and S2-G8 parity does not cover it. A step that reuses `rolling_spread` (NaN-aware centred windows, `ddof = 1`, coverage `⌈0.8·N⌉`, `z_fit` same or prior, unit or OLS hedge) adds a parity test against it. |

## Open questions (owner: j)

Resolved 09-12-26 and removed: the FRED API key (approved, DPAPI) and the separate `experiments_queue.py` allowlist
entry (approved). Resolved 10-12-26 and removed: D-42 package location (`api/execution/`) and paid host (superseded 14-12-26 by Ops Q1 = B: single home Linux laptop for `P3` and `P4*`), see the D-42 execution scope table. Closed since:

1. ~~D-40: roadmap counts "10 monitoring pages"; this draft enumerates 11 routes + `/system`. Confirm the list.~~ Closed 21-12-26: monitoring pages are every route except `/backtest`, `/research/*` and `/workbench` (D-40 status).

---

## D-44 Momentum data on monitoring pages and a momentum research route (APPROVED by the owner 14-12-26; validated with the MF spec r1.2)

### D-44 Momentum data on monitoring pages and a momentum research route
- **Decision:** (owner, 14-12-26) (1) Monitoring pages may show **measured trailing returns** (fixed windows, with
  and without a one-day skip), return per unit of trailing volatility, distance to the recent high, funding paid over
  the same window and the return net of funding, for the Pair Trading universe and the equities list, computed in
  Python from completed bars, each with window, coverage and cross-section distribution. They never show a quintile,
  rank number, score, basket or universe membership, hysteresis state, weight or any label derived from these
  values; a column may be sorted by the user, never ordered by default. The owner accepts that sorting by return per
  unit of volatility orders coins as the research's raw score does: it is shown as data, never as a rank. (2)
  `/research/momentum` is a research route under D-40: it may show cross-sectional scores, percentile ranks,
  quintiles, states, weights and hypothetical backtest statistics for registered factor specs only, with the D-40
  header. (3) No factor output feeds the D-33 hand-over, the D-34 direction engine or any execution rule set.
- **Date:** 14-12-26. **Reason:** the owner wants momentum data across the universe and a factor workbench; D-2 bans
  momentum tags, D-40 already confines scores to research routes.
- **Alternatives:** factor terminal on `/screener` (rejected: D-2); no monitoring data (rejected: the owner's ask);
  no vol-scaled column on monitoring pages (rejected by the owner 14-12-26, Q9 = A).
- **Consequences:** a whole-word `MOMENTUM_WORDS` payload gate joins `api/tests/pair_trading/no_verdict.py`; D-40's
  research route list gains `/research/momentum` with **no** `LABEL_PATTERN` allowance; the Pair Trading constraint
  "zero new external collectors" is lifted once, for the funding and perp-close columns' lake read (Q4); PT-UI's
  keymap (8.7) gains key `5` for the new column group. Spec: `momentum-factor_14-12-26/momentum-factor_SPEC_14-12-26.md`.
- **Status:** approved by the owner (j) on 14-12-26; to be recorded in `decisions.md` with the MF-2a PR.

| Touched rule | Effect | Must NOT be weakened |
|---|---|---|
| D-2 | Clarified for one data family: past-return numbers are data; ranks, quintiles, states are verdicts | Every D-2 deletion stays; no momentum tag outside research routes |
| D-3 | Untouched | 30-coin screener cap |
| D-40 | `/research/momentum` added | D-40 header; no monitoring module imports research modules |
| D-42 | Untouched | Execution scope (BTC, ETH, long-only) |
| PT "zero new collectors" | Lifted once for the funding and perp-close columns' lake read (owner Q4 = A, 14-12-26) | Bars-derived columns read only `bar_store` |

## D-45 External dead-man's-switch heartbeat (APPROVED 21-12-26 by the owner; specified in the ops spec section (j))

- **Decision:** the single Linux production laptop (`justowling`) sends an outbound-only
  heartbeat to an external monitoring service (Healthchecks.io free plan, Q6 approved 14-12-26). The service alerts the owner's phone
  (Android) through Telegram, ntfy at urgent priority with Do Not Disturb override, and email when the pings stop.
- **Why:** every other alert path runs on the monitored host or on the Windows PC, so a power cut, hang or uplink loss
  is silent (incident 10-12-26: PC down 00:47 to 07:28, nobody told). It provides the independent off-host alerting for
  the single Linux laptop across `P3` and `P4*` (Ops Q1 = B, 14-12-26).
- **Boundaries:** outbound HTTPS only, no inbound port, no hosting of the site, D-1 and the deploy hard stops unchanged.
  The ping key is a bearer secret in `/etc/my_site/heartbeat.env` (root, 0600), read by three units only. No exec unit
  gets a new network path (`Q7` dropped under Ops Q1 = B).
- **Touches:** ops spec (j), a1, a2, d6, d7, e1, g3, i1 to i5; Step 11 a1, a6 and Hard Exit Gate L14; D-42 item 4 wording.
- **Supersedes:** `process/general-plans/active/external-heartbeat_10-12-26/` (Windows drafts on `main`).

## D-46 Scheduled research agent and capped paid LLM spend (APPROVED 18-12-26 by the owner; specified in `step-08a-research-agent-spec.md` r1.3.1)

- **Decision:** the Step 8 proposer may also run as a scheduled, budget-capped research agent
  (`mysite-research-agent`, Step 8A) on the Linux production laptop. It proposes only: Zone 1 only, no lake access,
  no Zone-2/3 outcome, no third-party names in prompts; Zone-2 validations and Zone-3 unlocks stay owner-run, with a
  fixed Zone-2 budget per zone plan. Paid LLM use is allowed for research only, through `llm_client.py` with
  Anthropic (`api.anthropic.com`) as a third provider host, under a hard local dollar cap in an owner file (default
  5 USD a month at 2 cycles a day, maximum 25). Narrative onboarding stays on free providers.
- **Why:** owner, 15-12-26: research upload "Autonomous Quant AI Agent Design" and "as cheap as possible, this is the
  only thing I will pay for besides the server laptop, don't overdo it".
- **Supersedes:** the 0 USD rule for research LLM calls only; D-41's alternative "paid provider (rejected: D-38)" for
  research; Step 8 non-goals "scheduled or unattended proposer runs" and "Cloudflare or a paid provider for
  discovery" (lifted for Step 8A only).
- **Touches:** D-41 (scheduled mode, Anthropic host), Step 7 check 4 (one non-TTY `zone1` caller, placebo ledger),
  Step 8 (initiator `research_agent`, schema 6, gate item), ops spec (unit, user, env file, AGENT profile).
- **Must not be weakened:** D-2, D-31, D-38, D-40, D-42; the worker's network ban; the zone firewall; owner-only
  Zone-2/3 actions; the single provider-host home.
- **Status:** **approved** by the owner 18-12-26 ("Approve as drafted"): 5 USD a month and 0.50 USD a day, 2 cycles a
  day, Sonnet 5.5 strategist and Opus 5.5 critic through the Batch API, Groq free analyst, 2 nominations a week.
  Groq Developer Plan not adopted (optional). Approval does not start a build: Step 8A PLAN and the builder brief wait
  until the owner asks, and Step 8A lands after Step 8 merges.

## D-47 Own-account portfolio page (APPROVED 19-12-26 by the owner, as drafted; specified in `step-12-portfolio-trade-tracking-spec.md` r1.1.1)

- **Decision:** a `/portfolio` page shows the owner's own account facts: positions, sizes, leverage, entry and
  exit prices, fills, PnL, costs and performance, read from the venue's public info API by address (no key), from
  owner CSV imports and, after Steps 9-11, from signed exec annotations. No advice, scores or predictions (D-2
  unchanged); no order placement or change; no venue key on the site host. The only exec control is Step 9's existing
  kill request (12C).
- **Why:** owner, 18-12-26: "I need the best way to track all my trades, %pnl, etc in a clean/smooth UI".
- **Touches:** D-33 (unchanged; nothing on `/perp`); Step 11 a5 (heartbeat stays size-free; sizes reach the PC only via
  12C annotations, for `/portfolio`); D-42 (exec boundary unchanged).
- **Must not be weakened:** D-2, D-31, D-33, D-40, D-42; the exec air gap; no keys on the site host.
- **Status:** approved 19-12-26 (owner review of Step 12 r1, "approve D-47 now"); r1.1 applies that review. PLAN only when the owner asks.

## D-48 Data reliability layer and 0 USD repair agent (APPROVED 21-12-26 by the owner; specified in `step-R-data-reliability-layer-spec.md` r3.5)

- **Decision:** software may quarantine bad batches before they are stored, fail over to a pre-verified second
  source written to its own series (never mixed, never rebased), run deterministic self-repair (dependency-upgrade
  probe, declarative field maps), send LLM diagnoses (Groq free, then Gemini free in the EEA), and later open Draft PRs
  inside a fixed allow-list. It never merges, never edits owner files, guards, `llm_client.py`, execution or narrative
  code, never replaces execution prices. `llm_client.py` gains the Gemini host only (narrative thread signs off: the
  file lives in `api/data/attention/`). Cost 0 USD.
- **Why:** owner, 19-12-26: feeds must heal themselves, data must be trustworthy, no supervision needed for repairs.
- **Owner answers already given (19-12-26):** Draft PR only, owner merges; no GitHub token on the laptop for the
  diagnosis phase, then only in an isolated publisher unit; Groq + Gemini, no SambaNova, no local model for now; first
  second sources for Hyperliquid perps, FRED liquidity, Screener/PT spot.
- **Must not be weakened:** D-2, D-31, D-38, D-41, D-42, D-46; Step 1's six lake columns and closed `quality_flag` set;
  "no live provider calls from tests".
- **Status:** **APPROVED 21-12-26 by the owner** (decisions brief, option A): build order R1-R3 (deterministic quarantine, badged fallback series, deterministic fixes) first; LLM Draft PRs (R4b) only after the read-only diagnostician (R4a) is ≥ 60 % right; no GitHub token on the laptop before R4b. R1 comes before Step 1 EXECUTE.
- **Amendment (owner, 22-12-26):** (1) Step R's Groq budget follows Step O r2.3 A6: gpt-oss-120b Step R 18 / Step 8 18 /
  Step 8A 12; gpt-oss-20b Step R 20 / Step O 50; qwen3.8-27b Step R 12 / Step O 25 / Step 8-8A overflow 10 / reserve 8;
  one shared ledger, `llm_buckets.sqlite3` (Step O phase O-1), enforces it; Step R L2 has queue priority P1 and may borrow Step O's Cloudflare
  share on outage days. (2) The Gemini host is added to `llm_client.py` for Step R only, disabled until the owner has
  checked the AI Studio free limits and EEA terms. (3) The R1 PLAN is written before Step 1 PLAN.

## D-50 What may be removed, and how (APPROVED 22-12-26 by the owner; specified in `step-C-repository-cleanup-spec.md` r3.2)

> **Decision:** Nothing on the protected list is removed, and no protected record is changed. Removal needs the four proofs and an approved
> deletion list. Every temporary item gets a row in the retirement ledger with a condition one can check. Git history is not
> rewritten; branches that hold unique work are tagged before removal. Allowlist pins and checks may get stricter, not looser,
> without an owner decision. CI may use Ruff (`F401` and `F841` only), Knip and gitleaks. This changes the note in `ci.yml` that the
> repository has no linter, for these checks only.

- **Protected list, four proofs, ledger:** sections (b), (c) and (d) of the Step C spec.
- **Amends D-12:** the ceiling "`CLAUDE.md` 16,000" becomes "`AGENTS.md` 12,000 and `CLAUDE.md` 1,000". The total of 56,000 stays.
- **Amends D-8:** both entry sets start with `AGENTS.md`, loaded through `CLAUDE.md` by one `@` import. The block that had to be
  identical in both files then exists once. D-8 rejected `@` imports because they pulled in extra documents; this one brings only the
  instruction text itself.
- **When the amendments take effect:** with the Step C PR that rewrites the two files (phase C4), after the owner's diff check. Until then the
  present ceilings and the identical block apply.
- **Must not be weakened:** D-28 and D-37 (changed by the ops spec, not here), D-35, D-39 (no trial, vintage or archive row is removed).
- **Why:** the owner wants a clean repository after the upgrade without losing failed trials, history or emergency code.
- **Status:** **APPROVED 22-12-26 by the owner** (C-Q2 to C-Q6, option A each). Recorded in `decisions.md` with the first build PR that adds a
  ledger row, at the latest with Step C phase C0. Extended by D-51 (23-12-26): more tools allowed in CI.

## D-51 Pages that answer first, and checks that run (APPROVED 23-12-26 by the owner; specified in `step-Q-ui-craft-and-verification-spec.md` r3.1)

> **Decision:**
> 1. Every page answers one question. Its main surface starts within the first screen budget. The numbers in the budget files may get
>    stricter, not looser, without an owner decision.
> 2. A setting that changes how a number is calculated is visible whenever it is away from its default. Rows that are left out are counted.
>    No control, number or panel disappears without the owner's yes.
> 3. A page says in words what is late and since when. A code or a colour alone is not enough.
> 4. Numbers and dates are written by one shared file, in one language, never in the browser's.
> 5. Every test that needs no network and no real account runs in CI. The exceptions stand on a written list with their reason, and a test
>    file that no list names fails. Every visible promise in an approved UI spec has a check, or a line on the owner's list.
> 6. CI may use, next to D-50: Ruff's bug rules, Biome for two React hook rules, `svelte-check`, Schemathesis and Playwright. No formatter,
>    no scheduled job, no paid service.
> 7. The capital limit of Step 11 is not raised until the tests of `api/execution/` have been measured on the running version, with nothing
>    unread. The owner signs this in the rollout checklist, per commit.

- **Extends D-50**, which allows only Ruff `F401` and `F841`, Knip and gitleaks in CI.
- **Changes S34-Q4:** Workbench stands in the group Research and not after System (Q-D2). Until Q-2 builds the groups it stands where Step 4 puts it.
- **Leaves as they are:** D-2, D-12, D-28, D-33 to D-36, D-39, D-40, D-42, D-44, D-47.
- **Why:** pages that show their settings before their data, 91 flaws found on the live site, and tests that existed and never ran.
- **Alternatives not chosen:** section (m) of the Step Q spec, column B.
- **Status:** **APPROVED 23-12-26 by the owner**, all seven rules (rule 7 was asked on its own, Q-D8). Recorded in `decisions.md` with the first build PR of Step Q, which is
  the early part. Rule 7 is also in Step 11 (b3) and L15.

## D-52 Calculated direction readings beside confirmed ones (APPROVED 23-12-26 by the owner; specified in `step-V-direction-model-spec.md` r3.1)

- **Decision:**
  1. The site may calculate direction readings from the owner's saved rules, every 4 hours. They are stored apart and always called "calculated". They never create, change or replace a confirmation, and `history.sqlite3` never receives one.
  2. **This amends D-34.** In the direction area of `/`, a calculated balance and reading may stand beside the confirmed one, and there is a fifth lane, Fast, that is only calculated.
  3. **This amends D-2, for that area only.** The words Bullish, Neutral and Bearish may also be used there for a calculated reading. They stay in the two files that may hold them today; the readout and the editor receive them from there.
  4. No overall reading, no count of lanes that agree and no name of a state appears on any monitoring page. States, results per state and the screener's associations appear only on `/research/direction` (D-40).
  5. The order program may use calculated readings in the dry run, on testnet and in the shadow, and there a brake only with a strategy with which it passed its test. Real money uses confirmed readings and no brake until a separate decision.
  6. A brake may only lower exposure. A market state may never raise it, also not after a passed test, without a separate decision.
  7. A new live input is a reviewed source definition in the repository. Nothing from a research page reaches the model unless the owner saves it.
  8. The calculations have one switch. Switched off, the page shows confirmed readings only. The listed sources do not hang on that switch, so a confirmed reading never disappears with it.
- **Stays as it is:** D-33 (the Perp hand-over holds confirmed models only), D-40, D-41, D-42, D-44, and D-51 with rule 7.
- **Alternatives:** only as a backtest (the owner cannot see where rules and hand differ); accepting suggestions automatically (a confirmation would lose its meaning); nothing (no automatic model is possible).
- **Status:** **APPROVED 23-12-26 by the owner** (V-Q1, A). Recorded in `decisions.md` with the first build PR of Step V that shows or uses a calculated reading (V-1).
  Then D-2 and D-34 each get one sentence there that points to D-52.

## Narrative sync log (14-12-26)

Checked against `origin/main` 5d4b4b7e (full 5d4b4b7e4ab030b571f1b6d952a4dd00de466750). Slice A = PR #289, merge commit 91eb1ed5 (pre-slice-A parent 5c391563). Slice B (branch `claude/narrative-onboarding-followup-b`, PLAN-B 13-12-26) is planned, not built, so class 3 rows describe the plan and must be rechecked after it merges. Class: 1 resolved by slice A, 2 unchanged by slice A and still pending Pair Trading or slice B, 3 affected by slice B, 4 real conflict or needed spec change. Summary and recheck list: `quant-platform-step1_09-12-26/narrative-sync_14-12-26.md`. The status line is unchanged.

| ID | Where (section, line) | Class | Fact on main | Effect on this step |
|---|---|---|---|---|
| G-01 | D-40 route enumeration, l.143-144 and the count correction, l.39 | 4 | `web/app/**/page.tsx` on main: `/`, `/screener`, `/equities`, `/regime`, `/bitcoin-context`, `/narrative`, `/pairs`, `/pairs/[a]/[b]`, `/onchain`, `/perp`, `/pair-trading`, `/pair-trading/pair`, `/pair-trading/timeline`, `/system` = 14. The page `/pair-trading/timeline` (`web/app/pair-trading/timeline/page.tsx`, router `api/routers/pair_trading/timeline.py`, in `PAGE_ROUTER_CONTRACTS`) is missing from the list. Slice A and slice B add no route or page (web untouched); the Timetable v2 slices (PRs #291, #292) only change the existing timeline page and add `/api/pair-trading/timeline/events` and `/ledger`. | NEEDED SPEC CHANGE: add `/pair-trading/timeline` to the enumerated monitoring routes and change '11 app pages + /system (plus ...)' to the 14 above. Otherwise D-40's 'D-2 intact' list would leave a live monitoring page unnamed. The Pair Trading `no_verdict` gate (api/tests/pair_trading/no_verdict.py) already covers it. |
| G-02 | D-39 table, l.69 narrative exchange snapshot drops delisted | 1 | `cache.write_exchange_market_snapshot` (cache.py:619) unchanged, still active names only. | No change. |
| G-03 | D-39, l.100-101 invariants and non-goal (narrative history archives) | 3 | Slice B adds new write-once stores (`attention/universe_pit/`, `attention/markets/<venue>/<date>.json`) and touches no existing archive or pytrends fix. | Invariant 5 'archived nightly' and the non-goal wording stay true; the new files are first-write-wins, so the 'append-only' language fits them. |
| G-04 | D-39 CI guards, l.113 allowlist | 1 | `DUCKDB_CONNECT_ALLOWLIST` :171-174 unchanged (cache.py, pair_trading/bar_store.py). | No change. |
| G-05 | D-41 l.40, l.228 `llm_*.py` guards | 3 | `test_provider_hosts_only_in_llm_client` :476 and `find_llm_subprocess_or_git` :437 unchanged; slice B adds `llm_onboarding_gates.py` (inside the glob) and follows the wording rule. | No change to D-41 text; see S7-02. |
| G-06 | D-38/D-41 Cloudflare budget, l.192-195, l.222 | 1 | `daily_neuron_cap` 9000, `FREE_NEURONS_PER_DAY` 10,000, reserve 1,600 / 14-call window unchanged (S8-01). | No change. |
| G-07 | D-44 draft, l.320 and l.330-331 `Pair Trading universe` | 3 | `pair_trading/universe.py` takes the discovery eligible list; slice B changes it by overlay exclusions and class resolution (both universe modes) and, after the owner flips the mode, by `enforce`. `api/tests/pair_trading/no_verdict.py` exists on main (edited by PR #292 for the timeline v2 shape only). | 'The Pair Trading universe' in D-44 means the live eligible list; it is not point in time. Momentum rows stored for research must use `universe_pit` states. `MOMENTUM_WORDS` still joins the existing `no_verdict.py`. |

### Slice B merged, 1c6bb9fd

Checked 14-12-26 against the merged code (PR #294, merge 1c6bb9fd, includes the review fixes after 755e9c96). Merged code, not the plan. Tags above changed from `[SLICE-B SYNC]` to `[SYNCED 14-12-26 (slice B, 1c6bb9fd): ...]`.

| Item | Result | Effect |
|---|---|---|
| G-05 | Guard suites unchanged (`test_freshness_coverage_guards.py` not in the slice B diff); `llm_onboarding_gates.py` is inside the `llm_*.py` glob; no new provider host in the guard file. Not executed here (`duckdb` missing). | Confirmed. No change to D-41 text. |
| G-07 | `universe.py` (pair_trading) not in the slice B diff itself; discovery eligibility now applies overlay exclusions only when `use_ledger` is true (`analytics/attention/discovery.py`, review fix) and `pair_trading_seed/universe.py` loads `load_registry(overlay=False)`. | Confirmed with a nuance: with the ledger off, overlay classes do not exclude coins. D-44 wording needs no change. |

## Post-merge sync log (22-12-26, main 40987387)

Re-read after the Narrative and Pair Trading sections were merged. Where this log and an older sync log differ, this one
wins.

| Item | Effect |
|---|---|
| Page routes | The 14 page routes on main equal the D-40 list |
| Decisions | D-39 to D-52 approved (D-51 and D-52 on 23-12-26); each is recorded in `decisions.md` with the first PR of its step. The last decision recorded on main is D-38 |
| D-49 (Step O) | **APPROVED 22-12-26 by the owner** (decision card). Text in the Step O spec (r2.1 section 8.1 as changed by r2.3 A1); recorded with the PR of phase O-1 |

## Audit fixes (22-12-26, checked against main 6e68b9db)

The owner had an agent audit the full set. Where this section and older text differ, this section wins.

| Point | Fix |
|---|---|
| D-39 | Path of the queue file corrected to `state/research/` (Step 1). |
| Importers of `llm_client.py` (D-41, D-46, D-48, D-49) | One shared list, `LLM_CLIENT_IMPORTERS` in `test_freshness_coverage_guards.py`, created by Step O phase O-1. Each later step adds only its own line. |
| New top-level packages | `api/execution/` (Step 9), `api/site_operator/` (Step O) and `api/research_agent/` (Step 8A) each join the wheel list and both guard scans in the PR that creates them. |
| Consistency check (23-12-26) | The text said "draft", "proposed" and "DD-MM" for decisions approved on 21-12-26. D-42 named two agent wallets where Step 10 has one; D-41 named 4K tokens per call (Step 8: 5.5K) and one importer of `llm_client.py` (each step adds its own). No decision changed. |
