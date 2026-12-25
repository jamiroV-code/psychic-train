---
name: research:step-01-bitemporal-lakehouse-spec
description: "Step 1 SPEC of the quant-platform roadmap: canonical bitemporal lakehouse (DuckDB + DuckLake, SQLite WAL catalog, immutable partitioned Parquet), deep retention and ingestion upgrades (ALFRED, deep OHLCV, immutable snapshots + first_seen_audit, Hyperliquid universe incl. delisted), research-worker process isolation with Windows/DuckDB rules, a zero-lookahead CI canary, and the Step 1 hard exit gate."
keywords: step 1, lakehouse, bitemporal, ducklake, duckdb, parquet, sqlite wal, alfred, fred vintages, ohlcv retention, gap-kept, first_seen_audit, snapshots, hyperliquid universe, isDelisted, survivorship, research worker, experiments.sqlite3, ntfs, causal canary, lookahead
date: 09-12-26
revision: r5 (09-12-26) — addendum A2: in-process lake gate so Step 2's catalog `READ_ONLY` reads in `mysite-api` never overlap maintenance's Python `sqlite3` window (M7, G8). r4: addendum A1: sixth lake dataset `lake_perp_mirror` (b5, G6b), so every lake write stays in Step 1 (Step 5 Q2 = A). r3: owner decisions 1–6 after validator r2 PASS
status: VALIDATED-DRAFT (SYNCED to main 40987387, 22-12-26). No PLAN, no code. Depends on D-39 (approved 21-12-26) (governance-d39-d42-draft.md).
---

# Step 1: Canonical bitemporal lakehouse

**STATUS: VALIDATED-DRAFT (SYNCED to main 40987387, 22-12-26)** — validator r2 PASS (0 CRITICAL, 0 HIGH); owner decisions
1–6 applied (09-12-26). Addendum A1 (r4) adds `lake_perp_mirror` (b5, gate G6b); addendum A2 (r5) adds the
in-process lake gate (M7) for Step 2's catalog reads. Neither re-checks an earlier gate nor weakens an invariant. The former POST-MERGE SYNC tags were re-checked against main 40987387 on 22-12-26, after the
Narrative and Pair Trading merges, and are closed.

## Summary

Step 1 adds one new, additive storage layer and nothing a page can see. A lake under `<SCREENER_DATA_ROOT>/lake/`
stores every observation as `(series_id, event_ts_utc, knowledge_ts_utc, value, quality_flag, source_version)`, so a
reader can ask "what was known at time t" and get exactly that, never a later revision. Four ingestion upgrades fill
it: full FRED/ALFRED vintages, every closed OHLCV bar the Screener ever sees (the 200-bar UI cache is untouched), an
immutable daily snapshot of each revisable feed with `first_seen_audit` wiring, and daily Hyperliquid universe
membership including delisted contracts, plus a read-only mirror of the existing `/perp` stores (funding events,
Hyperliquid impact spread and oracle price). A separate `mysite-research-worker` process and its own SQLite queue are
created now (with probe jobs only) so heavy research never runs inside FastAPI. A CI canary proves zero lookahead.

**Sources, in conflict order:** (1) `main` at `8b406b99` (09-12-26; addendum A1 read `api/data/perp/` at `916f1a58`); (2) `process/context/{current-state,decisions,
north-star,architecture}.md`, `api/tests/tooling_guards/test_freshness_coverage_guards.py` and the other guards;
(3) roadmap §1.1–1.3, §1.5, §8.2. Code read: `api/data/cache.py`, `ccxt_adapter.py`, `supervisor_store.py`,
`pair_trading/bar_store.py`, plus the callers they lead to (`fred_adapter.py`, `staging_quarantine.py`,
`supervisor_adapters.py`, `freshness_supervisor.py`, `dataset_registry.py`, `freshness.py`, `etf_flows_adapter.py`,
`defillama_adapter.py`, `hyperliquid_narrative_adapter.py`, `perp/hl_snapshot.py`, `direction_store.py`,
`web/lib/types/freshness.ts`).

**Markers:** `[SYNCED 22-12-26]` = Narrative (narrative-onboarding-followup slice A) or Pair Trading detail re-read on
`main` 40987387; see the last sync log. `[SPIKE]` = an external-tool behaviour PLAN must prove
with a throwaway test before relying on it (the documented fallback applies if the spike fails).

---

## Facts on `main` that shape Step 1

| # | Fact (file) | Consequence |
|---|---|---|
| F1 | FRED is fetched keyless from `fredgraph.csv` (latest vintage) and cached overwrite-per-refresh in `cache/liquidity/{id}.parquet`; `run_fred_liquidity` fetches WALCL, WDTGAL, WTREGEN, RRPONTSYD, DTWEXBGS; `fred_adapter.record_first_seen` writes `first_seen_audit` as `fred_<id>`. | Vintages need the keyed FRED API (`api_key` required). The keyless path stays as is. |
| F2 | `cache.write_ohlcv` dedupes `keep="last"` and trims to `freshness.RETAIN_BARS` = 200 for 15m/1h/4h; `ccxt_adapter._fetch_one` replaces sub-daily history on a non-contiguous tail (`gap-replaced`), keeps daily (`gap-kept`); `1w` is derived from `1d`; fallback providers are cached as `<TICKER>@<provider>`. | Deep bars must be captured outside the UI cache, which must not change. |
| F3 | `bar_store.py`: one series per `(coin_or_reference_id, source_id, market)`, completed bars on a fixed UTC grid only, a source gap stays a gap, never filled from another source; partitions day (1m) / month (15m) / year (1h) / single file (1d); `RETENTION` prunes 1m 31d, 15m 90d, 1h 730d; own UTC-pinned per-call DuckDB connection. | Step 1 mirrors these grid/gap rules for the lake and leaves `bar_store.py` untouched `[SYNCED 22-12-26]`. |
| F4 | `first_seen_audit` = `(dataset_id, observation_key, first_seen_utc, last_revised_utc, revision_count, value_hash)`; written only via `staging_quarantine.record_first_seen_revisions` (callers: FRED, HTF). It keeps the hash, not the value. | `first_seen_audit` is the revision *index*; lake and archive hold the *values*. Schema unchanged. |
| F5 | `etf_flows_adapter` overwrite-merges `cache/etf_flows/btc_spot.parquet` (via legacy `cache.CACHE_ROOT`; path from `cache_path()`), run inside the `liqtide` handler. `defillama_adapter` overwrites `cache/liquidity/stablecoin_supply.parquet`. `cache.merge_onchain_series` keeps one `previous_value`, revises only inside 14 days, counts older drift without storing it. | Daily immutable snapshots capture day-to-day revisions; on-chain drift older than 14 days stays a known gap. |
| F6 | `hyperliquid_narrative_adapter.parse_tickers` and `pair_trading_identity_probe._hyperliquid` skip `isDelisted: true`; `cache.write_exchange_market_snapshot` archives active names only; `perp/hl_snapshot.py` stores BTC/ETH contexts only `[SYNCED 14-12-26: slice A left these four unchanged on main 5d4b4b7e; probe skip at pair_trading_identity_probe.py:284, parse_tickers skip at hyperliquid_narrative_adapter.py:94; log S1-02]` `[SYNCED 14-12-26 (slice B, 1c6bb9fd): probe() gains keyword-only acquire_timeout_s (pair_trading_identity_probe.py:447); the isDelisted skip is kept, now at :286 (was :284); parse_tickers :94, cache.write_exchange_market_snapshot and perp/hl_snapshot.py untouched; log S1-04]`. | No store keeps delisted contracts today: survivorship bias (roadmap §1.1). |
| F7 | `mysite-api` runs FastAPI and `FreshnessSupervisor` (`ThreadPoolExecutor(max_workers=4)`, 15 s heartbeat) in one process; `mysite-watch-api` (every 2 min) restarts it when unresponsive. | FastAPI is `mysite-api`; `mysite-watch-api` is its watchdog. Heavy compute in `mysite-api` would trip the watchdog (roadmap §1.3). |
| F8 | `supervisor.sqlite3`: WAL, `synchronous=NORMAL`, `busy_timeout=15000`, `BEGIN IMMEDIATE`, 8 jittered retries; 9 tables. `direction/history.sqlite3`: opened only by `direction_store.py`. | Step 1 adds no new process that opens either file (the supervisor's own lake handlers reuse its existing store for `first_seen_audit`). |
| F9 | `uv.lock` pins `duckdb==1.5.5`. Releases (read 25-12-26): 1.5.6 (28-09-2026), 2.0.0 LTS (21-10-2026), 2.0.1 LTS (20-11-2026); DuckDB 1.5 is supported until 01-03-2027. DuckLake: DuckDB 1.5.2 to 1.5.6 → extension 1.0 / spec 1.0; DuckDB 2.0.0+ → extension 2.0 / spec 1.1 by default. No further DuckLake release for 1.5 is planned (DuckLake maintainer, issue 1825, 03-11-2026). A 1.5 reader cannot open a spec 1.1 catalog. | **Owner decision 25-12-26:** Step 1 is built on **DuckDB 2.0.1 LTS**. The pin moves in its own PR **before** Step 1's PLAN (the "DuckDB 2.0.1 pin" PR: whole test suite in CI, live check, because Pair Trading's bar store and `cache._connect` use DuckDB too). The catalog is written in **spec 1.0** (`DUCKLAKE_VERSION '1.0'`), so a way back to 1.5 stays open. Not 1.5.6: it fixes none of the DuckLake or SQLite gaps of Step 1. |
| F10 | DuckLake docs: SQLite catalog is the choice for "multiple local clients"; "SQLite allows only one writer at a time. DuckLake retries lock conflicts". ATTACH options include `DATA_PATH`, `DATA_INLINING_ROW_LIMIT` (default **10**, inlining on by default), `DUCKLAKE_VERSION`, `META_<param>` (passed to the catalog), `OVERRIDE_DATA_PATH`, `SNAPSHOT_VERSION`/`SNAPSHOT_TIME`. | Pin every option explicitly (section a). |
| F11 | Guards: `DUCKDB_CONNECT_ALLOWLIST` = `cache.py`, `pair_trading/bar_store.py`; `SQLITE_CONNECT_ALLOWLIST` = `cache.py`, `direction_store.py`, `htf_checkpoint.py`, `htf_store.py`, `supervisor_store.py`, `scripts/refresh_htf.py` (and since PR #339 `portfolio/store.py`: 7 on main); scans cover `api/{data,analytics,routers,scripts}`; wheel packages pinned to `analytics, data, models, routers`. Sync 14-12-26: `api/middleware/` (Timetable v2 Slice 1a, `5c39156`; pure ASGI, opens no storage) is in neither the scans nor the wheel list. `DatasetSpec.domain` must be in `VALID_DOMAINS` (`dataset_registry.py`, 11 domains); the web types the freshness summary's domains as `Record<string, DomainFreshnessSummary>` (`web/lib/types/freshness.ts:64`). | A new domain is a one-line `dataset_registry.py` change and needs no web type change. |
| F13 | (addendum A1, read on `main` at `916f1a58`) `api/data/perp/` stores BTC and ETH only (`paths.SYMBOLS`). Funding events: append-only header-less CSV `events/<venue>/<SYMBOL>/funding/<YYYY>.csv` (`funding_time_utc,rate,source_premium,collected_at_utc,origin`), venues `Binance`, `Bybit`, `Hyperliquid`, `origin ∈ {backfill, forward}` (forward = collected ≤ 48 h after the event); read with `daily_store.read_events`, which never parses torn or malformed lines and reports `conflict_times`. Hyperliquid snapshots: monthly JSONL `hl_snapshot/<COIN>/<YYYY-MM>.jsonl`, one verbatim `metaAndAssetCtxs` context per collection (`ctx.oraclePx`, `ctx.impactPxs`, …), collected by `perp_positioning` (TTL 1 h); `snapshot_scan.scan_snapshots` gives the strict per-day close-window value (latest record in `(23:00, 24:00]` UTC), with impact spread via `analytics.perp.volatility.impact_price_spread` (bps). Root: `perp.paths.perp_root()`. | The lake can mirror these stores through their own readers without touching `api/data/perp/**` or calling any provider. |
| F12 | `DatasetSpec.enabled` / `disabled_reason` and `<SCREENER_DATA_ROOT>/state/system_toggles.json` (`resolve_system_states`) turn systems off; turned-off systems are never scheduled, tripped or paged and show as turned off on `/system`. `DatasetRunResult.internal_gaps` (`freshness_supervisor.py:54`) is persisted to `dataset_state.internal_gaps_json` by the supervisor (`freshness_supervisor.py:1021`). | The lake's on/off switch is the existing toggle mechanism (no new config file); gap telemetry uses the existing result field. |

---

## (a) Canonical bitemporal lakehouse — `api/data/catalog_store.py`

### Layout

```
<SCREENER_DATA_ROOT>/
  lake/
    catalog.sqlite3            # DuckLake catalog, journal_mode=WAL (+ -wal, -shm)
    data/                      # DuckLake DATA_PATH: immutable Parquet, partitioned
    tmp/<process>/             # DuckDB temp_directory per process
    .writer.lock               # OS-level exclusive lock file (section c, M2)
  archive/
    snapshots/<dataset_id>/<YYYY>/<YYYY-MM-DD>.parquet   # write-once daily snapshot (+ .sha256.json)
    hl_universe/<YYYY>/<YYYY-MM-DD>.json.gz              # write-once raw metaAndAssetCtxs (+ .sha256.json)
  backups/lake/catalog-<YYYYMMDD>.sqlite3                # SQLite backup-API copies, newest 14 kept
  state/research/experiments.sqlite3                      # research queue (section c)
```

### Extensions and attach (runtime never installs)

- **Install (one-time, never at runtime):** `python -m api.scripts.install_duckdb_extensions` runs
  `INSTALL ducklake; INSTALL sqlite; INSTALL parquet;` for the pinned DuckDB version and verifies each with `LOAD`. It is run by the
  owner once per machine (documented in `deploy/README.md` / `BOOTSTRAP.md`) and by exactly one explicit step in
  `.github/workflows/ci.yml` (owner decision 2). Runtime code contains no `INSTALL`, only `LOAD` (guarded), so `mysite-research-worker` and `mysite-api` make no extension download.
- **Runtime load:** `LOAD parquet; LOAD sqlite; LOAD ducklake; SET TimeZone='UTC';` (ADR-6 / `cache._connect` precedent; parquet explicitly, because DuckLake issue 1943 is a crash on scan when parquet is not loaded). A failed
  `LOAD` makes lake datasets `unavailable` (`reason="duckdb_extension_missing"`) and the canary **fail**.
- **Catalog bootstrap (writer, first run only, under the writer lock, no DuckDB lake connection open):** Python
  `sqlite3` creates `catalog.sqlite3` and sets `PRAGMA journal_mode=WAL` (persistent in the file); then DuckDB 2.0.1
  attaches with `DUCKLAKE_VERSION '1.0'` (without it a new catalog is spec 1.1, which no 1.5 reader can open) and runs
  `CALL lake.set_option('data_inlining_row_limit', 0)`: a value saved in the catalog beats the attach option, and the docs
  give two defaults (attach 0, feature 10), so both are pinned. `[SPIKE: DuckDB 2.0.1 accepts DUCKLAKE_VERSION '1.0'
  and the catalog reports version 1.0 afterwards]`. (DuckDB 1.5.5 did not know `DUCKLAKE_VERSION`, tried 24-12-26.)
- **Attach (writer):**
  `ATTACH 'ducklake:sqlite:<ABS>/lake/catalog.sqlite3' AS lake (DATA_PATH '<ABS>/lake/data/', DATA_INLINING_ROW_LIMIT 0, META_BUSY_TIMEOUT 15000);`
  where `<ABS>` is `cache.data_root()` resolved to an absolute, canonical path (`Path.resolve()`, forward slashes,
  trailing `/` on `DATA_PATH`). Never a relative path, because `mysite-api` and `mysite-research-worker` start from
  different working directories. **A data-root move is not "override once":** `OVERRIDE_DATA_PATH true` applies to that
  attach only and does not rewrite the stored path (DuckLake docs, issue 1957). `[SPIKE before the laptop move: prove a
  path change that still holds on the next attach without any override: either every attach passes the option, or a
  documented catalog edit; record which in ingest_runs]`. `META_BUSY_TIMEOUT` is passed through to the SQLite catalog
  (DuckDB 2.0's sqlite extension documents `BUSY_TIMEOUT`, default 5000 ms) `[SPIKE: the value reaches the catalog
  connection; if not, rely on DuckLake's lock-conflict retries plus the single-writer lock (M2)]`. DuckLake does not
  retry a lock conflict on the final `COMMIT` of the SQLite catalog in any release (fix PR 1420 is on main only), so the
  single-writer lock (M2) stays the guard. `sqlite_keep_database_open` is not used.
  `META_JOURNAL_MODE 'WAL'` is also passed when supported `[SPIKE]`; the bootstrap pragma above makes WAL hold either way.
- **Attach (readers):** the same statement plus `READ_ONLY`. It works with a SQLite catalog and refuses writes; WAL set at bootstrap stays on (tried 24-12-26).
- **Inlining is off** (`DATA_INLINING_ROW_LIMIT 0`): every committed row lives in an immutable Parquet file, and the
  catalog holds metadata only, which keeps the SQLite WAL small. Small runs are batched (W1) so files stay few.

### Tables (DuckLake schema `lake.main`)

Observation tables, one per vintage class, **identical columns** (the canonical schema, exact):

| Column | Type | Null | Meaning |
|---|---|---|---|
| `series_id` | `VARCHAR` | no | Grammar below. |
| `event_ts_utc` | `TIMESTAMPTZ` | no | When the observed thing happened (bar open, observation date 00:00 UTC, snapshot moment). |
| `knowledge_ts_utc` | `TIMESTAMPTZ` | no | When this exact value became known (rules per class below). |
| `value` | `DOUBLE` | yes | `NULL` only with a non-`ok` `quality_flag`; never 0 for missing; NaN/±inf rejected. |
| `quality_flag` | `VARCHAR` | no | Closed set: `ok`, `missing`, `provider_flagged`, `seeded_from_cache`, `backfill`, `absent`. |
| `source_version` | `VARCHAR` | no | `<adapter_id>@<parser_version>#<payload_sha256[:16]>/r<run_seq>`; `run_seq` is the ingest run's sequence number (below). |

Tables: `obs_bitemporal_alfred`, `obs_immutable_snapshot`, `obs_raw_exchange`. (`mutable_warning` data is never written
to the lake; it exists only as virtual views.) Partitioning: `obs_raw_exchange` by
`(year(event_ts_utc), month(event_ts_utc))` (matches `bar_store`'s monthly 15m files); the other two by
`year(event_ts_utc)`. A union view `lake.observations` adds a derived `vintage_class` column.

Dimension and audit tables:

- `series_registry(series_id, vintage_class, family, source_id, instrument, interval, field, unit, dataset_id,
  display_name, registered_run_seq, copyrighted)`; `copyrighted` is `BOOLEAN NOT NULL DEFAULT false`, set `true` by the
  FRED adapter for a series whose FRED notes say "Copyright" (b1, terms line); every non-FRED series keeps `false`; `vintage_class` ∈ {`bitemporal_alfred`, `immutable_snapshot`, `raw_exchange`,
  `mutable_warning`}; `interval` ∈ {`15m`, `1h`, `4h`, `8h`, `1d`, `-`} (`8h` only for funding, A3). A series never changes class; a class change is a new
  `series_id`.
- `ingest_runs(run_seq, run_id, dataset_id, started_utc, committed_utc, source_version, payload_sha256, rows_seen,
  rows_inserted, rows_absent, status, error_code, meta_json)`. `run_seq` is a strictly increasing integer assigned under
  the writer lock. `meta_json` keeps provenance that is not knowledge (cache `fetched_at`, file mtimes, chunk windows,
  backfill cursor).
- `series_gaps(series_id, gap_start_utc, gap_end_utc, detected_run_seq, reason)`: half-open lake gaps, append-only
  (same `[first missing, first present)` convention as `bar_store`).
- `first_live_mirror(series_id, first_live_event_ts_utc, run_seq)`: the first bar each `raw_exchange` series received
  from the live mirror; backfill may only write strictly earlier bars (b2).

DuckLake enforces `NOT NULL` but not primary keys or `CHECK` `[SPIKE]`; uniqueness, closed vocabularies and the
`series_gaps` / `first_live_mirror` invariants are enforced by `catalog_store` and re-proven by tests (gate G2).

### series_id grammar and instrument normalization

`series_id = {family}:{source_id}:{instrument}:{interval}:{field}`, regex
`^[a-z0-9_]+:[a-z0-9-]+:[A-Za-z0-9._-]+:(15m|1h|4h|8h|1d|-):[a-z0-9_]+$`. `instrument` never contains `/`, `:` or `@`;
it comes only from `catalog_store.normalize_instrument(raw, source_id)`:

| Input | Rule | Example |
|---|---|---|
| Screener cache key for Hyperliquid (`<TICKER>`) | Resolve once per run through `ccxt_adapter.resolve_market_symbol(ticker, exchange)` → `markets[sym]["info"]["name"]` (the Hyperliquid universe name); `source_id = hyperliquid-perp`. | `BTC` → `BTC`; `PEPE` (ticker) → `kPEPE` `[SPIKE: k-prefixed contracts]` |
| Screener fallback key `<TICKER>@<provider>` | Split on `@`: `instrument = <TICKER>` upper-case, `source_id = <provider>-spot`. | `LEO@gate` → `gate-spot`, `LEO` |
| Hyperliquid `metaAndAssetCtxs` `universe[i].name` | Used verbatim (case kept). | `kPEPE`, `LOOM` |
| ccxt unified symbol (`BASE/QUOTE:SETTLE`) | Never stored; resolved to the venue's native name first. | `BTC/USDC:USDC` → `BTC` |
| FRED series id | Verbatim. | `WALCL` |
| Perp store symbol (`perp.paths.SYMBOLS`) | Verbatim (already the Hyperliquid universe name and the Binance/Bybit base coin). | `BTC`, `ETH` |
| Pair Trading ids | `[SYNCED 22-12-26]` `[SYNCED 14-12-26 (slice B, 1c6bb9fd): ids are CoinGecko ids; identity.load_registry(rows=None, *, overlay=True) merges the approved pair_identity.json overlay (skipped when PAIR_TRADING_IDENTITY_PATH is set); registry_stamp() returns (str(path), (mtime_ns, size) or None, overlay (mtime_ns, size) or None); log S1-05]` (not ingested in Step 1). Sync 14-12-26: Timetable v2's research export (download only; `pair-trading-timetable-v2_10-12-26` frozen spec 4.6 and 5.6, Slice 7) writes this table's mapping into its `manifest.json`: a bar's `event_ts_utc` is its open (`ts_open_utc`); an event's `event_ts_utc` is its `known_at`, with `effective_at` as a value column; `knowledge_ts_utc`, `quality_flag` and `source_version` are left to the ingest run (W4–W6). A change to the canonical columns, the `quality_flag` set or W4–W6 must update that spec. | — |

An unresolvable instrument is skipped and logged in `ingest_runs.meta_json`, never guessed. This makes
`ohlcv:hyperliquid-perp:<name>:…` and `universe:hyperliquid-perp:<name>:…` join on the same token. Examples:
`ohlcv:hyperliquid-perp:BTC:15m:close`, `macro:fred:WALCL:-:value`, `flows:farside:btc_spot:1d:net_flow_usd_m`,
`stablecoins:defillama:all:1d:circulating_usd`, `onchain:growthepie:arbitrum:1d:active_addresses`,
`universe:hyperliquid-perp:LOOM:-:listed`, `funding:binance:BTC:-:rate`, `perp:hyperliquid:ETH:1d:impact_spread_bps`.

### Write rules (append-only, batched)

W1. **One writer entry point, one transaction per ingest run:**
`catalog_store.append_batch(table_class, rows: DataFrame[series_id, event_ts_utc, value, quality_flag], *, knowledge_ts_utc: Series | scalar, source_version_base: str, run_meta: dict) -> RunResult`.
It takes the writer lock, allocates `run_seq`, stamps `source_version = base + "/r<run_seq>"`, applies W2–W6 for all
series in the batch at once (vectorised anti-join against current latest rows), inserts the survivors with one
`INSERT … SELECT` per table, writes the `ingest_runs` row, and commits **once**. A 15-minute OHLCV mirror run over
hundreds of series is one commit and a handful of Parquet files, not one per series. No `UPDATE`, `DELETE`,
`TRUNCATE`, `DROP` on lake tables anywhere in application code (guarded). Before W2 it calls Step R's `audit_batch` per series:
`time_column="event_ts_utc"`, `series_classes={"value": <class>}`, `closed_only=True` for bars, inside `audit_run(store, dataset_id, now)`. Refused rows are not inserted.
W2. **Change-only storage:** a row is inserted for `(series_id, event_ts_utc)` only if no row exists yet or the
incoming `(value, quality_flag)` differs from the row with the greatest `knowledge_ts_utc` (NULL = NULL; floats
compared exactly after the parser's canonical rounding). Re-ingesting an identical payload inserts 0 rows.
W3. A value that disappears from a provider's full-history payload becomes `value = NULL, quality_flag = 'absent'`;
the old row stays. (ALFRED retractions follow b1.) The lake never deletes, so a withdrawal that did not happen would stay in every later reading "as known on that day". Therefore (24-12-26):
- Withdrawn is judged on the payload **as it was received**: a row that the audit refused never becomes `absent`.
- **Cut-off answer.** When more than 3 rows and more than 1 % of a series' stored dates (those not already `absent`) are missing at once, the run writes no `absent` rows for that series, records
  `series_shrunk:<series_id>` in `ingest_runs.meta_json` and returns `warning`. In b4 the same limit counts names of the universe instead of dates.
- **Moving window.** Stored dates **before the first date of the answer** are never withdrawn and do not count for the limit: the provider shows a shorter past. FRED does so for
  `BAMLH0A0HYM2` (three years) and `SP500` (ten years); without this rule the lake would lose one day of them a day. The run records `window_moved:<series_id>`, without a warning.
- A period that ALFRED itself reports as ended (b1, "Retraction") is a statement of the provider and not a missing row; it is stored.
  `[PLAN VERIFY: whether ALFRED reports days that slid out of a moving window as ended. If it does, they count as moving window too, for the ids that the PLAN names as such]`
W4. **Strict knowledge monotonicity per key:** a new row's `knowledge_ts_utc` must be **greater** than every existing
row's `knowledge_ts_utc` for the same `(series_id, event_ts_utc)`; for forward-captured classes the writer uses
`max(committed_utc, previous_max + 1 µs)` per series, so no two rows of a key share a timestamp. An ALFRED row that
would violate it (a provider rewriting an old vintage) is written at `committed_utc` with
`quality_flag = 'provider_flagged'`, never back-dated. `event_ts_utc > knowledge_ts_utc` is rejected.
W5. **Seeding:** the first run of each dataset seeds every pre-existing cache row with
`quality_flag = 'seeded_from_cache'` and `knowledge_ts_utc` = that run's `committed_utc` (truthful: the lake did not
know earlier). Applies to OHLCV (b2) and every snapshot feed (b3). ALFRED seeds real vintage history (b1).
W6. **No back-dating of forward capture:** for `immutable_snapshot` and live `raw_exchange` rows,
`knowledge_ts_utc` is the run's commit time (W4), never a cache `fetched_at` or file mtime; those go to
`ingest_runs.meta_json`. Only `bitemporal_alfred` (provider vintage clock) and `backfill` rows carry a provider- or
fetch-derived time, and both are protected by the ingest cutoff in the read rules.

### knowledge_ts rules per class

| Class | `knowledge_ts_utc` |
|---|---|
| `bitemporal_alfred` | `realtime_start` (date) **+ 1 day, 00:00 UTC** (FRED releases land during US hours on `realtime_start`; D+1 00:00 UTC is after any same-day release; precedent `perp/daily_store.py` `as_of_utc ≥ D+1 00:00 UTC`). Retraction rows: see b1. |
| `immutable_snapshot` | Commit time of the run that first stored the value (W4/W6). |
| `raw_exchange` live mirror | Commit time of the mirror run (W4/W6). |
| `raw_exchange` backfill | Commit time of the backfill run, `quality_flag = 'backfill'`. |
| `mutable_warning` | Not trustworthy; causal readers refuse. |

### Read rules (the only causal API)

`catalog_store.as_of(series_ids, t0, *, ingest_cutoff: int | None = None, start=None, availability='observed') -> DataFrame`

1. Candidate rows: `run_seq(source_version) ≤ ingest_cutoff` (None = all committed runs; a run that consumes the lake
   records the cutoff it used, so its inputs never change after later appends or compaction).
2. For each `(series_id, event_ts_utc)` with `event_ts_utc ≤ t0`, take the row with the greatest
   `effective_knowledge_ts ≤ t0`. W4 makes ties impossible; a defensive tie-break uses the higher `run_seq`.
3. Drop keys whose chosen row is `absent`.
4. `effective_knowledge_ts = knowledge_ts_utc`, except `availability='exchange_close'`, an **explicit opt-in** policy
   (owner decision 4; the default is `observed`), which is allowed only for `raw_exchange` series with
   `interval ≠ '-'` (else `ValueError`) and changes only rows with `quality_flag = 'backfill'` whose
   `event_ts_utc < first_live_mirror.first_live_event_ts_utc`: their `effective_knowledge_ts = event_ts_utc + bar_step(interval) + 60 s`, where
   `bar_step` comes from `series_registry.interval`. Live rows always use their own time. Because backfill only writes
   bars strictly before `first_live_mirror` (b2) and rows are filtered by `ingest_cutoff`, a later backfill can never
   change an earlier recorded run's answer.
5. A `mutable_warning` series raises `MutableSeriesError`.

`catalog_store.latest(series_ids)` exists for diagnostics only and is **not** registered as causal.

### Rollback-safe virtual views over existing caches

Created per connection as `TEMP` views by `catalog_store.legacy_views(conn)`, never persisted, paths resolved at call
time through `cache.cache_root()` / adapter path functions. All are `vintage_class = mutable_warning`,
`knowledge_ts_utc = NULL`:

| View | Source | Notes |
|---|---|---|
| `legacy_ohlcv` | `cache/ohlcv/*/*.parquet` (`filename=true`) | Long form over `open..volume`; instrument via `normalize_instrument`. |
| `legacy_liquidity` | `cache/liquidity/*.parquet` | FRED latest vintage + DefiLlama. |
| `legacy_onchain` | `cache/onchain/*/*/*.parquet` | Extra columns `first_seen_utc`, `revised`, `previous_value`. |
| `legacy_etf_flows` | `etf_flows_adapter.cache_path()` | |
| `legacy_narrative` | `cache/narrative/*/*.parquet` | `[SYNCED 14-12-26: layout unchanged by slice A, log S1-06]` `[SYNCED 14-12-26, owner decision: scope is the per-category series `cache/narrative/<source>/<category_id>.parquet` only; `coingecko_trending.parquet` and the `exchange/markets/<date>.json` archive are out of this view; the slice A feeds under `cache/attention/` (spot volume, Wikipedia) get a later `legacy_attention` view, not created in Step 1; log S1-07]` |
| `legacy_pair_trading_bars` | `cache/pair_trading/bars/` | **Deferred, not created in Step 1** `[SYNCED 22-12-26]` `[SYNCED 14-12-26 (slice B, 1c6bb9fd): bar_store partitions unchanged; DIFFERS from the tag's assumption: identity._merge_overlay also appends verified market rows to an existing committed coin, not only new coins (class 4, no effect while deferred, log S1-19)]`. |

Rollback: nothing under `cache/` is moved, renamed, rewritten or opened for write. Turning the lake off, or deleting
`lake/`, leaves every endpoint byte-identical (gate G11).

### On/off switch

No new config file. All lake datasets and the research worker ship with `enabled=False`,
`disabled_reason="research lake off until the owner turns it on"` in `dataset_registry.py`. The owner turns them on through the
existing `<SCREENER_DATA_ROOT>/state/system_toggles.json` (or `SCREENER_DISABLED_SYSTEMS`), which
`resolve_system_states` already merges. Turned-off systems are never scheduled, tripped or paged and show as
"turned off" on `/system`; with everything off, no lake, archive or queue file is opened (gate G11).

---

## (b) Retention and ingestion upgrades

All new collection runs as FreshnessSupervisor datasets on the PC (D-36), under the domain **`research_lake`**, which
is already in `VALID_DOMAINS` on main (added by MF-1a, PR #338), `serves_sections=("/system",)`. The web types already
accept any domain key (F11), so no `web/` file changes; `/system` already lists the domain live
without a UI change (MF-1a runs on the PC since 21-12-26), so the former spike is closed. No monitoring page's freshness strip reads `research_lake`. Handlers live in
`supervisor_adapters.py` and are added to `build_default_handlers()` `[SYNCED 14-12-26: slice A edited run_attention_discovery (supervisor_adapters.py:532-594); build_default_handlers now :1376, log S1-09]`.

| Dataset id | Class | Recovery | Calendar / TTL | Upstream | Provider call |
|---|---|---|---|---|---|
| `lake_fred_alfred` | `bitemporal_alfred` | backfillable | `macro_lag_2bd`, 6 h | — | FRED API (new) |
| `lake_ohlcv_mirror` | `raw_exchange` | forward_only | `crypto_24x7`, 15 min | `screener_ohlcv` | none (reads cache) |
| `lake_snapshot_archive` | `immutable_snapshot` | forward_only | `daily_utc_window`, 6 h | `liqtide`, `defillama_stablecoins`, `onchain_growth` | none (reads caches) |
| `lake_hl_universe` | `immutable_snapshot` | forward_only | `daily_utc_window`, 6 h | — | Hyperliquid `info` (new) |
| `lake_perp_mirror` | `raw_exchange` (funding) + `immutable_snapshot` (impact spread, oracle) | forward_only | `crypto_24x7`, 1 h | `perp_positioning` | none (reads `perp_root()` stores) |
| `lake_maintenance` | — | derived | `daily_utc_window`, 24 h | all above | none |

### b1. Full ALFRED vintages for FRED

New `api/data/fred_alfred_adapter.py`. Series: WALCL, WDTGAL, WTREGEN, RRPONTSYD, DTWEXBGS (the `run_fred_liquidity`
set) plus WRESBAL. Step V adds nine ids (addendum A3-8).

**Vintage-cap-safe full pull** (FRED/ALFRED is limited to 2,000 vintage dates per request; daily series exceed it):
1. `GET fred/series/vintagedates` (`realtime_start=1776-07-04`, `realtime_end=9999-12-31`, `limit=10000`, page with
   `offset`) → sorted vintage list `V`.
2. Split `V` into windows of **≤ 1,500 vintages**: window *k* has `realtime_start = V[1500k]` (window 0:
   `1776-07-04`) and `realtime_end = V[1500(k+1)] − 1 day` (last window: `9999-12-31`).
3. For each window: `GET fred/series/observations` with `file_type=json`, `output_type=1`, that window,
   `limit=100000`, paged with `offset` until a short page (the end of paging). The number of rows, over all pages, must equal the `count` of the **first** page, else
   `error_code="alfred_count_mismatch"` and nothing is written `[PLAN VERIFY: FRED shows count beside limit (at most 100,000) but does not define it; probe WALCL, file_type=json, limit=10, offset=0 and offset=10: count equal on both. If it differs, the first page's value is used]`. Incremental runs do the same.
   Clamping `[PLAN VERIFY: WALCL, output_type=1, observation_start=2020-01-01, observation_end=2020-01-31, real-time window 2022-01-01 to 2022-01-31, compared with the full 1776-07-04 to 9999-12-31 pull]`; the stitch below stays defensive either way.
   Limits (read 25-12-26): 2,000 vintage dates per JSON request and `limit` up to 100,000 (https://fred.stlouisfed.org/docs/api/fred/series_observations.html); `vintagedates` `limit` up to 10,000 (https://fred.stlouisfed.org/docs/api/fred/series_vintagedates.html); 120 requests a minute, then 429 and a possible temporary block (https://fred.stlouisfed.org/docs/api/fred/errors.html).
4. **Stitch:** FRED reports a period that started before (or continues after) the window with
   `realtime_start` / `realtime_end` clamped to the window edge. A row in window *k* whose `realtime_start` equals the
   window start and whose value equals the value active at `window_start − 1 day` from window *k−1* is a continuation,
   not a new vintage; likewise for `realtime_end` at the window end. Every stitched boundary is verified (same
   observation set on both sides, else the run fails with `error_code="alfred_stitch_mismatch"` and writes nothing).

**Row mapping** (per observation date, periods sorted by `realtime_start`):
- Each period → `series_id = macro:fred:<ID>:-:value`, `event_ts_utc = date 00:00 UTC`,
  `knowledge_ts_utc = realtime_start + 1 day 00:00 UTC`, `value` (FRED `"."` → `NULL`, `quality_flag='missing'`).
- **Retraction:** if a period's `realtime_end < 9999-12-31` and no period of that date starts on `realtime_end + 1 day`,
  write `value = NULL, quality_flag = 'absent'` with `knowledge_ts_utc = (realtime_end + 1 day) + 1 day 00:00 UTC`
  (D+1 00:00 UTC of the first vintage on which the value no longer existed).
- `realtime_end` itself is not stored; it is implied by the next row of the same date (a later vintage or the
  `absent` row). Gate G3 reconstructs every `(realtime_start, realtime_end)` interval from stored rows.

**Incremental runs:** `vintagedates` with `realtime_start = last_stored_vintage + 1 day`. No new vintage → no-op. New
vintages → fetch `observations` (`output_type=1`) for `[first_new_vintage, 9999-12-31]` (chunked if > 1,500), then
compare with the lake's latest row per date: a row clamped to `first_new_vintage` with the same value is a
continuation (no write); a different value is a real change at that vintage; a date that is active in the lake but
missing from the response (within the limits of W3: cut-off answer, moving window), or whose period ends inside the window without a successor, gets an `absent` row (rule
above). The same continuation rule as the stitch applies, so clamped `realtime_start` values never create false
knowledge times. (Equivalent to `output_type=3` plus an explicit deletion check; `output_type=1` is used because it
also returns `realtime_end`.)

**Discipline and key:** at most **60 requests a minute** (half the documented 120), one token bucket for every FRED API
call in the process. On 429 the run stops at once, keeps what is committed and the next run continues (the MF-1a rule);
never retry into a 429. Only network errors and 5xx are retried, at most 3 times. The first full pull of about 15 series
(with Step V's ids, A3-8), one `fred/series` call each for the notes (copyright flag), `vintagedates` and one to three
`observations` pages per window, is about 60 to 90 requests: 1 to 2 minutes. Then incremental. On the first live pull
the run counts, for RRPONTSYD and DTWEXBGS, every period with `realtime_end < 9999-12-31` and no successor and every
`"."`, into `ingest_runs.meta_json` (G3). `FRED_API_KEY` (free key, owner decision 1) is stored with DPAPI by new `deploy/set-fred-key.ps1`
(pattern of `set-llm-keys.ps1`) and loaded only by `deploy/start-api.ps1`; on Linux it comes from the `0600`
`EnvironmentFile=` of `mysite-api.service` (today `/etc/my_site/api.env`). Never logged (existing redacting filter) or committed. No key ⇒ dataset `unavailable`,
`reason="fred_key_missing"`; the keyless `fred_liquidity` dataset is unaffected. Units unchanged (RRPONTSYD stays in
billions in the lake).

**Terms line, approved by the owner 25-12-26:** FRED® API Terms of Use (https://fred.stlouisfed.org/docs/api/terms_of_use.html, read in full 25-12-26). Scope: one person's private research store on the owner's machine, with the owner's own key. Series whose FRED notes say "Copyright" stay personal (Property Rights; Step V (c) item 6); any sharing needs the data owner's permission. **Notice (Requirements), owner 25-12-26:** from the PR that first uses the key, one small line at the bottom of every page (`web/app/layout.tsx`, which has no site-wide footer today): "This product uses the FRED® API but is not endorsed or certified by the Federal Reserve Bank of St. Louis." One test checks the text.

### b2. Deep OHLCV, decoupled from the Screener's 200-bar cap (`gap-kept`, never `gap-replaced`)

- **Live mirror** (`lake_ohlcv_mirror`, after each `screener_ohlcv` cycle): for every `cache/ohlcv/<KEY>/<tf>.parquet`
  with `tf ∈ {15m, 1h, 4h, 1d}`, read bars + `fetched_at` through `cache.read_ohlcv` / `cache.read_fetched_at`, keep
  **closed** bars only (`timestamp + step ≤ fetched_at`), normalise the instrument, and append them in **one batch**
  (5 series per bar: open, high, low, close, volume). `knowledge_ts_utc` = run commit time (W6); `fetched_at` goes to
  `ingest_runs.meta_json`. `1w` is not mirrored (derived from `1d`). The first live bar per series is recorded in
  `first_live_mirror`.
- **Gaps:** the cache holds 200 bars (50 h of 15m), so a mirror at least every 50 h loses nothing. When the newest
  stored lake bar and the oldest bar now in the cache are not contiguous, the missing span is appended to
  `lake.series_gaps` and also returned as `DatasetRunResult.internal_gaps` (existing field, persisted by the
  supervisor to `dataset_state.internal_gaps_json`; no supervisor code changes). Gaps are never filled from another
  source or by interpolation. Bars the UI cache later gap-replaces are already in the lake: the lake is **gap-kept
  for every timeframe**.
- **Backfill** (`api/scripts/lake_backfill_ohlcv.py`, manual CLI, resumable):
  - **Instrument list from config, never from the cache (owner decision 6):** the coins of
    `watchlist.read_watchlist()` (`api/data/watchlist.json`, same path resolution as the Screener) ∪
    `refresh_worker.BENCHMARK_SYMBOLS` for `{15m, 1h, 4h, 1d}`, plus the extras of `pairs_universe.load_universe()`
    (`api/data/pairs_universe.json`) for `1d` only, mirroring the `screener_ohlcv` plan. It never lists, reads or writes
    `cache/ohlcv/`.
  - Hyperliquid only, up to `DEEP_LOOKBACK_LIMIT = 5000` candles per (instrument, tf), through a lake-only fetch that
    never calls `cache.write_ohlcv`.
  - **Writes only bars strictly earlier than `first_live_mirror.first_live_event_ts_utc`** of that series (or, for a
    series with no live bar yet, earlier than the backfill run's own start); it never plugs gaps after live capture
    began. Rows carry `quality_flag='backfill'`.
  - Takes `lake/.writer.lock` like any writer and fails fast with `LakeWriterBusy` if the supervisor's lake jobs hold
    it; the runbook says to turn `research_lake` off in `system_toggles.json` during a long backfill.
  - Resume cursor lives in `lake.ingest_runs.meta_json` (last completed (instrument, tf, window)); it writes nothing to
    `supervisor.sqlite3`.
  - Survivorship note: the backfill covers the configured instruments at run time (watchlist + benchmarks + pairs
    universe extras), not historically delisted coins; that limitation is recorded in the run metadata.
- **Alignment with `bar_store.py`:** same UTC grid check, completed bars only, one source per series, gaps stay gaps,
  idempotent per W2. Pair Trading's deep series and pruning are **not** mirrored in Step 1 `[SYNCED 22-12-26]`.
- **Untouched:** `ccxt_adapter.py`, `cache.write_ohlcv`, `freshness.RETAIN_BARS`, `TAIL_LIMIT`, the `gap-replaced` /
  `gap-kept` notes, the refresh worker.

### b3. Immutable daily snapshots + `first_seen_audit` for revisable feeds

`lake_snapshot_archive` runs once per UTC day after its upstream datasets. For each feed it reads the current cache
through the owning module's reader and:
1. writes `archive/snapshots/<dataset_id>/<YYYY>/<YYYY-MM-DD>.parquet` **write-once** (exists ⇒ no-op, like
   `cache.write_exchange_market_snapshot`) through `cache._atomic_to_parquet`, columns
   `(ingested_at_utc, as_of_day, observation_key, value)` (roadmap §1.1 shape plus the key), and a `.sha256.json`
   manifest through `cache._atomic_write_json`;
2. appends changed values to `obs_immutable_snapshot` in one batch per run (W1–W6). **On a series' first run every
   row is `seeded_from_cache`** (W5), because the pre-Step-1 cache history was overwritten in place and its knowledge
   time is unknown; from the second run on, new or changed values are `ok` with the run's commit time;
3. calls `staging_quarantine.record_first_seen_revisions(ctx.store, dataset_id, {observation_key: value}, committed_utc)`
   so `first_seen_audit` counts revisions (same call path FRED and HTF already use).

| Feed | Snapshot / audit `dataset_id` | Enumeration and reader | Series |
|---|---|---|---|
| Farside ETF flows | `etf_flows_farside` | one file, `etf_flows_adapter.cache_path()` | `flows:farside:btc_spot:1d:net_flow_usd_m` |
| DefiLlama stablecoins | `defillama_stablecoins` | one series, `cache.read_liquidity_series("stablecoin_supply")` | `stablecoins:defillama:all:1d:circulating_usd` |
| On-chain growth | `onchain_growth_<source>_<chain>_<metric>` | **canonical walk** of `cache_root()/onchain/<source>/<chain>/<metric>.parquet` (the layout of `cache.onchain_series_path`), read with `cache.read_onchain_series` | `onchain:<source>:<chain>:1d:<metric>` |
| Upgraded Narrative feeds | Deferred, not in Step 1 (owner decision 14-12-26, log S1-08) | Spot volume and Wikipedia are already first-write-wins on main; venue status is overwrite state, not history; they join through the later `legacy_attention` view | — |

On-chain lifecycle: a new `(source, chain, metric)` file is registered and seeded on first sight. A file that
disappears is **not** a provider retraction: no `absent` rows are written; the run records
`series_missing:<series_id>` in `ingest_runs.meta_json` and returns a `warning`, and snapshots resume if the file
returns. BGeometrics ETF flow (HTF) already records `first_seen` through `htf_store` and is not duplicated.

**Accepted Step 1 gap (owner decision 3):** Farside, DefiLlama and on-chain are snapshotted from their **parsed
caches**; raw provider payloads are not archived and the existing adapters stay untouched. Because
`cache.merge_onchain_series` revises only inside 14 days, on-chain drift older than 14 days is never seen by the lake.
This is a documented, accepted gap for Step 1, recorded in every on-chain run's `ingest_runs.meta_json`
(`accepted_gap: onchain_drift_gt_14d`); closing it needs a later step and its own decision.

### b4. Daily Hyperliquid universe membership (including `isDelisted: true`)

- New `api/data/hl_universe_adapter.py`: `POST https://api.hyperliquid.xyz/info` body `{"type": "metaAndAssetCtxs"}`
  (default DEX only), once per UTC day; shape pinned like `perp/hl_snapshot.py` (list of 2; `[0].universe` by name,
  `[1]` contexts by position; never by fixed index). Bounded retries, 180 s deadline, 1 MiB response cap.
- Raw response archived write-once to `archive/hl_universe/<YYYY>/<YYYY-MM-DD>.json.gz` via
  `cache._atomic_write_bytes` + `.sha256.json`.
- One batch per run, `event_ts_utc` = capture time, `knowledge_ts_utc` = commit time (W6), for every universe entry
  including delisted: `universe:hyperliquid-perp:<name>:-:listed` (1.0 listed, 0.0 when `isDelisted` is true),
  `…:max_leverage`, `…:sz_decimals`, and from the context `…:mark_px`, `…:open_interest`, `…:day_ntl_vlm` (`NULL` +
  `missing` when null). A name present before and missing today gets `listed = NULL, quality_flag = 'absent'`,
  unless the answer was cut off (W3, counted over names).
- Listing/delisting timestamps are derived (first knowledge of `listed=1`, first of `listed=0`/`absent`) with daily
  precision, labelled as such; never stored as facts.
- Untouched: `hyperliquid_narrative_adapter.py`, `cache.write_exchange_market_snapshot`, `perp/hl_snapshot.py`,
  `pair_trading/identity.py` `[SYNCED 14-12-26: slice A left all four unchanged on main 5d4b4b7e, log S1-03]` `[SYNCED 14-12-26 (slice B, 1c6bb9fd): identity.py gained _merge_overlay and registry_stamp(), probe() gained acquire_timeout_s; Step 1 still only reads, log S1-04]`.

### b5. Perp store mirror (`lake_perp_mirror`, addendum A1)

Runs after each `perp_positioning` cycle. It only **reads** the existing perp stores through their own public readers
(`daily_store.read_events`, `snapshot_scan.scan_snapshots`, `hl_snapshot.read_snapshots`), never takes or breaks a
`textlog` lock, never writes under `perp_root()` and makes no provider call. A `StoreIntegrityError` from a reader fails
the run (`error`, nothing appended for that run, W1). Coins: `perp.paths.SYMBOLS` (BTC, ETH) `[SYNCED 14-12-26: perp.paths.SYMBOLS = ("BTC", "ETH") at paths.py:14 on main 5d4b4b7e; the coin list follows SYMBOLS, log S1-11]`.

| series_id | Class / table | Reader → row | Interval |
|---|---|---|---|
| `funding:{hyperliquid,binance,bybit}:<COIN>:-:rate` | `raw_exchange` / `obs_raw_exchange` | `read_events(venue, COIN)`: `event_ts_utc = event.time` (exchange instant as received), `value = float(rate)` | `-` (event-sampled) |
| `perp:hyperliquid:<COIN>:1d:impact_spread_bps` | `immutable_snapshot` / `obs_immutable_snapshot` | `scan_snapshots(COIN, closed_through = yesterday UTC, …).series["hl_impact_spread"].points[day]`: `event_ts_utc = day 00:00 UTC`, `value` = bps exactly as the scanner computes it; `None` ⇒ `NULL` + `missing` | `1d` |
| `perp:hyperliquid:<COIN>:-:oracle_px` | `immutable_snapshot` / `obs_immutable_snapshot` | each record of `read_snapshots(COIN, start, end)`: `event_ts_utc = collected_at_utc`, `value = ctx.oraclePx` parsed with `daily_store.parse_number`; non-positive or unparseable ⇒ `NULL` + `missing` | `-` |

Rules (all W1–W6 and the read rules apply unchanged):
- **Knowledge time** is the run's commit time for every row (W4/W6), never `collected_at_utc`, `as_of_utc` or a file
  mtime; those go to `ingest_runs.meta_json` (min/max per series). The first run seeds pre-existing store rows (W5).
- **Funding backfill, matching b2:** per funding series, `first_live_mirror.first_live_event_ts_utc` = the earliest
  `event.time` with store `origin = forward` that the mirror sees (set on the first run that sees one, never moved).
  Rows strictly earlier get `quality_flag = 'backfill'` (still commit-time knowledge); rows at or after it are live
  (`seeded_from_cache` on the first run, then `ok`). A store row with `origin = backfill` at or after the boundary (a
  later gap fill by `collect_perp --job backfill`) is written as a live row at commit time and counted
  (`late_store_backfill`) in `meta_json`; `backfill` rows therefore stay strictly before `first_live_mirror`. Because
  funding is `interval = '-'`, `availability='exchange_close'` raises `ValueError` (read rule 4 unchanged), so no
  funding row ever gets an assumed knowledge time.
- **Conflicts and bad lines:** if every stored row at one `event.time` has the same rate, that rate is written once
  (differing `source_premium` alone is not a value conflict); if rates differ, the key gets `value = NULL`,
  `quality_flag = 'provider_flagged'`, never a chosen rate. Torn, malformed and duplicate lines are never values;
  their counts go to `meta_json`.
- **Gaps:** a closed day with no close-window snapshot gets no `impact_spread_bps` row and is recorded in
  `series_gaps` and `internal_gaps` (b2 convention). Event-sampled (`-`) series record no gaps.
- **Change-only:** a re-run with unchanged stores inserts 0 rows (W2); one new funding event or snapshot inserts
  exactly one row per affected series.

### Storage budget

≤ 1 GB/year estimated (OHLCV mirror ≈ 30–60 instruments × 4 tf × 5 fields ≈ 7–14 M rows/yr; ALFRED ≈ 6 series ×
≤ 200 k rows once; snapshots change-only; universe ≈ 250 contracts × 6 fields daily, change-only; perp mirror ≈ 2 coins × (24 Hyperliquid + 2 × 3 Binance/Bybit
funding events + ~24 oracle snapshots) per day ≈ 40 k rows/yr plus a one-off seed of the existing perp history,
< 10 MB/yr). `lake_maintenance`
reports lake size; above 5 GB it returns a `warning`.

### Maintenance (`lake_maintenance`, writer process only)

Daily, in this order, under `lake/.writer.lock`:
1. With the DuckDB lake connection: `ducklake_merge_adjacent_files`, `ducklake_expire_snapshots` older than 30 days,
   `ducklake_cleanup_old_files` older than 7 days, `ducklake_delete_orphaned_files` older than 7 days: a failed insert leaves a Parquet file that no
   snapshot names, and only the last call finds it (both tried 24-12-26). (No inlined-data flush: inlining is off.)
2. **Detach and close every DuckDB lake connection in the process**, readers included: maintenance takes the
   in-process lake gate exclusively (M7), which stops new attaches and waits for every open `READ_ONLY` connection
   in `mysite-api` (Step 2 catalog reads) to close. Only then open `catalog.sqlite3` with Python `sqlite3` (two SQLite
   libraries never touch the file at once inside one process):
   `PRAGMA wal_checkpoint(PASSIVE)` (a busy result is logged, never fatal; `TRUNCATE`/`RESTART` are not used because
   reader processes may hold read marks), then an online backup with the SQLite backup API to
   `backups/lake/catalog-<YYYYMMDD>.sqlite3` (keep 14).
3. Release the gate; re-attach on the next job or read.

Compaction changes files, never rows: the row-multiset hash of each table is equal before and after (gate G2). Causal
reproducibility relies on in-row `knowledge_ts_utc` and `run_seq`, not on retained DuckLake snapshots.

---

## (c) Process and concurrency isolation

### Who opens what (Step 1)

| Process | lake catalog / data | `archive/` | `experiments.sqlite3` | `supervisor.sqlite3` | `direction/history.sqlite3` | `cache/` |
|---|---|---|---|---|---|---|
| `mysite-api` HTTP routes | none (Step 1); **Step 2 catalog router only: `READ_ONLY` through `catalog_store`, under the shared lake gate (M7, addendum A2)** | none | none in Step 1; Step 2 catalog router: enqueue/read jobs through `experiments_queue.py` (Step 2 A2) | existing use | existing use | existing use |
| `mysite-api` FreshnessSupervisor lake jobs | writer (holds `.writer.lock` per job) | write-once | none | existing store + `first_seen_audit` | none | read only (`lake_perp_mirror` also reads `perp_root()` through the perp readers only; never writes there) |
| `lake_backfill_ohlcv.py` (manual CLI) | writer (holds `.writer.lock`; fails fast if busy) | none | none | **never** | never | **never** (instrument list from `watchlist.json` + `BENCHMARK_SYMBOLS` + `pairs_universe.json`; no list, read or write of `cache/ohlcv/`) |
| `install_duckdb_extensions.py` (one-time CLI) | none | none | none | never | never | never |
| `mysite-research-worker` (new) | `READ_ONLY` | read | **sole consumer** | **never** | **never** | **never** |
| `research_worker enqueue` CLI | none | none | insert only | never | never | never |
| Step V jobs `direction_state` and `direction_sources` (in `mysite-api`, one thread each run) | `READ_ONLY` through `catalog_store`, under the shared lake gate | none | none | existing store | `direction_state` only, read through `direction.snapshot()`; never written | read only. Writes go to `state/direction_computed/`, which only `mysite-api` opens (these two jobs and its routes; not the worker, not the order program) |
| `mysite-research-worker`, Step V results | as above | as above | as above | **never** | **never** | **never**. Writes `research/direction/`; the API only reads it |
| `mysite-watch-api` | unchanged (none) | none | none | existing read | none | none |
| `mysite-pair-collector` / `-archive` | none | none | none | unchanged | none | `pair_trading/` unchanged |

At most one writer at a time, enforced by the lock (M2), whichever process it is.

### `mysite-research-worker`

- Entry `python -m api.scripts.research_worker run` (no new top-level package). Windows:
  `deploy/start-research-worker.ps1` + `deploy/register-research-worker-task.ps1` (logon trigger,
  `wscript.exe //B //Nologo deploy\run-hidden.vbs`, Limited principal, `BelowNormal` priority, restart on failure,
  separate from `register-tasks.ps1`). Linux: `deploy/systemd/mysite-research-worker.service` (`Nice=10`,
  `MemoryMax=`, `0600 EnvironmentFile=`).
- Registered as a `WorkerSpec` (`mysite_research_worker`, plain-English metadata, `serves_sections=("/system",)`,
  `enabled=False` by default), pausable through `system_toggles.json` like the other workers.
- Queue `api/data/experiments_queue.py` over `<SCREENER_DATA_ROOT>/state/research/experiments.sqlite3`: WAL,
  `synchronous=NORMAL`, `busy_timeout=15000`, `BEGIN IMMEDIATE` for every write, 8 jittered retries (same as
  `supervisor_store`), one short-lived connection per operation, no read transaction held across compute. Tables:
  `jobs(job_id, kind, params_json, params_sha256, ingest_cutoff, status ∈ {queued, claimed, done, failed, cancelled},
  lease_owner, lease_expires_utc, attempts, created_utc, started_utc, finished_utc, result_json, error_code)`,
  `worker_heartbeat(worker_name, pid, started_utc, beat_utc, code_version)`. Claim = atomic
  `UPDATE … WHERE status='queued' OR lease expired` in one `BEGIN IMMEDIATE`; lease 10 min, renewed with the 15 s
  heartbeat; max 3 attempts.
- Step 1 job kinds: `lake_probe` (row counts, min/max `knowledge_ts_utc` per class, read latency) and
  `canary_selftest` (runs the canary contract against a temp lake). Nothing else.
- Worker DuckDB settings: `threads = max(1, cpu_count − 2)`, `memory_limit = '2GB'` (configurable),
  `temp_directory = lake/tmp/research-worker/`. The worker imports no HTTP client and runs no `INSTALL` (guarded).

### Windows NTFS rules

N1. Data root on a local NTFS volume under `%LOCALAPPDATA%` (existing default); never a network share, OneDrive folder,
symlink or junction (`cache._validate_external_root` already refuses links/junctions and the checkout).
N2. Lake Parquet files are write-once: no process opens a committed lake file for write, and no `os.replace` targets a
lake file. Readers hold handles only for the duration of a query; the worker closes its connection between jobs.
N3. Only `lake_maintenance` deletes lake files (DuckLake cleanup, `older_than ≥ 7d`). A sharing violation
(`PermissionError` / WinError 32) is logged and retried on the next run, never forced, never fatal.
N4. Archive files are written through `cache._atomic_to_parquet` / `_atomic_write_bytes` (12-try `PermissionError`
retry) and only if the target does not exist.
N5. SQLite files (`catalog.sqlite3`, `experiments.sqlite3`) and their `-wal`/`-shm` siblings are never copied while
open; backups use the SQLite backup API, after all in-process DuckDB lake connections are closed (Maintenance step 2).
`deploy/migrate-data-root.ps1` (robocopy) must run with all services stopped `[PLAN: verify the script enforces this;
add a lake check if not]`.
N6. Each process has its own DuckDB `temp_directory`, emptied at process start.

### DuckDB multi-process rules

M1. No `.duckdb` database file exists in Step 1: every DuckDB connection is in-memory and attaches the lake through
`ducklake:sqlite:`.
M2. **Single writer by OS lock.** Every writer opens `lake/.writer.lock` and takes a non-blocking exclusive OS lock
(`msvcrt.locking(LK_NBLCK)` on Windows, `fcntl.flock(LOCK_EX | LOCK_NB)` on POSIX) before attaching read-write; it
writes `pid`, `process name` and `acquired_utc` into the file for humans only. The kernel releases the lock when the
process dies, so there is no stale-PID timer and the file is never deleted to "break" a lock. A second writer fails
fast with `LakeWriterBusy`. Inside `mysite-api` a process-local lock serialises supervisor threads; one DuckLake
transaction per ingest run (W1), target < 5 s.
M3. Readers attach `READ_ONLY`; `cache._connect()` never attaches the lake; `bar_store._connect()` is untouched.
M4. Writer connection in `mysite-api`: `threads = 1`, `memory_limit = '512MB'`, so lake jobs cannot starve HTTP routes
or the 15 s supervisor heartbeat.
M5. Versions pinned: `duckdb 2.0.1` (`uv.lock`, moved by the pin PR before Step 1) with the **`ducklake` (extension 2.0,
catalog written as spec 1.0), `sqlite` and `parquet` extensions**, all installed only by `install_duckdb_extensions.py`
(machine bootstrap) and the CI step; runtime only `LOAD`s them. The pin is reviewed again before 01-10-2027 (2.0 LTS
support ends 22-10-2027). Extra spikes for the PLAN: `SELECT sqlite_version()` on the installed sqlite extension;
`DUCKLAKE_VERSION '1.0'` and `BUSY_TIMEOUT` as above; orphan-file delete with `dry_run` and a trailing `/` on Windows
(source fix PR 863) before any real delete; a catalog made by 2.0.1 with `DUCKLAKE_VERSION '1.0'` opens and reads in
1.5.6 without that option (the way back of F9). **No silent move to spec 1.1:** `api/` never passes `AUTOMATIC_MIGRATION`
and never sets or resets `ducklake_default_version` (guard); after every attach the canary reads
`SELECT value FROM lake.options() WHERE option_name = 'version'` and fails unless it is `1.0` (G1).

M5a. **The DuckDB 2.0.1 pin PR** (its own PR before this step's PLAN; owner 25-12-26; change note judged 25-12-26). Scope
besides the pin: (1) open results: on 2.0, `fetchone()` leaves a result open, and a later `sql()`, `register()` or
`create_function()` on that connection raises `ResourceInUseException` (tried 25-12-26; the next `execute()` is fine).
`bar_store.py`'s `fetchone()` calls become `fetchall()` with a length check (or `con.complete()` follows), with a guard
and one test that reproduces the exception; (2) multi-file types (DuckDB issue 28070, open): one test with an `ns` and a
`us` Parquet file in both orders through `bar_store` and through `cache`'s LiqTide read gives the same dtype and values;
every multi-file `read_parquet` in `api/` casts its timestamp columns or uses `union_by_name = true` (guarded list);
(3) a search of `api/ scripts/ deploy/` for `~`, `!~`, factorial `!`, `X'`, `B'`, single-arrow lambdas, integer `//` or
`%` by a possible zero and `CREATE TABLE … AS SELECT NULL`, each hit fixed or explained in the PR; (4) no statement that
may fail inside an explicit transaction (2.0 aborts the whole transaction); (5) Linux: 2.0.1 holds the CVE-2026-97945
fix; a unit on any 1.5.x pin sets `DUCKDB_JE_MALLOC_CONF=muzzy_decay_ms:0`; (6) lake connections and
`mysite-research-worker` set `allow_extension_repositories = 'forbidden'`; (7) whole api suite in CI and a live check on
the PC: Screener, Pair Trading bars and LiqTide read the same row counts and last timestamps before and after.
M6. `[SPIKE]` before PLAN freezes: two processes (writer appending every 1 s, worker reading every 0.2 s) for 10 min
on Windows: zero failed commits after DuckLake's retries, zero reader errors, catalog WAL < 64 MB. This is a one-off
spike, not a CI test (CI runs the short burst in G7).
M7. **In-process lake gate (addendum A2).** Every DuckDB lake connection in a process (writer or `READ_ONLY`) is
created only through `catalog_store` context managers that hold a reference-counted reader/writer gate
(`catalog_store._LAKE_GATE`, one per process). Normal use holds it **shared**; `lake_maintenance` step 2 takes it
**exclusive**: new attaches wait, in-flight connections drain. Bounds: maintenance waits at most 30 s for the drain,
otherwise it skips that day's checkpoint and backup, logs `maintenance_readers_busy` and returns `warning` (never
opens Python `sqlite3` with a DuckDB lake connection open); a reader that finds the gate exclusive waits at most 5 s,
then raises `LakeBusy` (the Step 2 catalog reports `state="unavailable"`, reason `lake_maintenance`). The exclusive
window holds only the `PASSIVE` checkpoint and the backup. Different processes are not gated (SQLite handles
multi-process access; the hazard is two SQLite libraries inside one process).

---

## (d) Zero-lookahead CI canary — `api/tests/tooling_guards/test_causal_canary.py`

**Registry.** `catalog_store.CAUSAL_READERS: dict[str, Callable]` lists every causal reader (Step 1: `as_of` with
`availability='observed'`, and `as_of` with `availability='exchange_close'`). AST completeness check: every public
function in `api/data/catalog_store.py` (and later modules named in a `CAUSAL_MODULES` tuple) with a parameter named
`t0`, `as_of` or `knowledge_cutoff` must be registered, or the guard fails.

**Fixture.** One base lake (real DuckLake + SQLite catalog under `tmp_path`, no network), seeded deterministically
(fixed seed) with, per class `bitemporal_alfred`, `immutable_snapshot`, `raw_exchange` (live and `backfill` rows):
≥ 3 series, ≥ 200 events, revisions (2–4 knowledge rows per some events), `missing` and `absent` rows, an ALFRED
retraction, one event-sampled (`-`) `raw_exchange` series shaped like perp funding, and knowledge timestamps exactly
on the grid. A fixed `ingest_cutoff = C` covers all base rows.

**Grid.** 25 `t0` instants (first and last knowledge timestamps, every exact knowledge timestamp used, and ±1 µs around
three of them) are evaluated **against the base lake** for assertions 1–4 below.

**Perturbation contract (disk-backed, 7 cutoffs).** A perturbed lake is built for a deterministic subset of 7 cutoffs
(first, a mid-revision instant, three exact-boundary instants plus their ±1 µs neighbours evaluated on the same
perturbed lake, and the last), keeping CI within budget. For cutoff `t0`, only rows that satisfy
**`effective_knowledge_ts > t0` under the reader's availability policy, or `run_seq > C`**, change, all at once:
(P1) every such value × `1e6` + 1; (P2) half of them set `NULL`/`missing`; (P3) new late revisions for events with
`event_ts_utc ≤ t0`, each constrained to `effective_knowledge_ts > t0` (for `exchange_close`: written as live rows, or
as `backfill` rows with `run_seq > C`); (P4) new events with `event_ts_utc > t0`; (P5) 20% of them removed (by
building the copy, not by `DELETE` in a live lake); (P6) some duplicated in a later run with a different
`source_version`.

**Assertion.** For every registered reader `R`, every perturbed cutoff `t0`, with `ingest_cutoff = C`:
`A = R(base, t0)`, `B = R(perturbed, t0)`, both restricted to `event_ts_utc ≤ t0`:
1. identical `(series_id, event_ts_utc)` index and order;
2. identical null mask and `quality_flag`;
3. `max(|A.value − B.value|) == 0.0` over non-null cells, exact float equality (no tolerance, no `isclose`);
4. `A` contains no `event_ts_utc > t0`.
`mutable_warning` series: `R` raises `MutableSeriesError`. `exchange_close` on an `interval = '-'` series raises
`ValueError`.

**Non-vacuity.** (N1) a planted leaky reader that takes the latest row regardless of knowledge fails assertion 3;
(N2) a planted reader using `<` instead of `≤` fails on the boundary instants; (N3) an unregistered public function with
a `t0` parameter fails the registry check; (N4) the fixture contains ≥ 1 revision per class whose knowledge time lies
strictly between two grid points (asserted); (N5) a planted reader that ignores `ingest_cutoff` fails when P6 rows
exist. The test never calls `pytest.skip`; a missing extension is a failure. Runtime budget ≤ 60 s on CI.

---

## (e) Files, non-goals and the Hard Exit Gate

### Touched (Step 1)

New:
`api/data/catalog_store.py`, `api/data/fred_alfred_adapter.py`, `api/data/hl_universe_adapter.py`,
`api/data/lake_ingest.py` (mirror, snapshot and universe ingest helpers used by the handlers),
`api/data/experiments_queue.py`, `api/scripts/research_worker.py`, `api/scripts/lake_backfill_ohlcv.py`,
`api/scripts/install_duckdb_extensions.py`, `deploy/set-fred-key.ps1`, `deploy/start-research-worker.ps1`,
`deploy/register-research-worker-task.ps1`, `deploy/systemd/mysite-research-worker.service`; tests
`api/tests/data/test_catalog_store.py`, `test_fred_alfred_adapter.py`, `test_hl_universe_adapter.py`,
`test_lake_ingest.py`, `test_lake_backfill.py`, `test_lake_perp_mirror.py`, `test_experiments_queue.py`, `test_research_worker.py`,
`test_lake_rollback.py`, and `api/tests/tooling_guards/test_causal_canary.py`; a standalone soak script
`api/scripts/lake_soak.py` (manual, not collected by pytest).

Modified:
`api/data/dataset_registry.py` (`VALID_DOMAINS` already has `research_lake`; six new `DatasetSpec`s and one `WorkerSpec`, all
`enabled=False`) `[SYNCED 14-12-26: dataset_registry.py unchanged by slice A; VALID_DOMAINS still 11 domains at :18-30, log S1-12]`; `api/data/supervisor_adapters.py` (six handlers + `build_default_handlers`
entries) `[SYNCED 14-12-26: slice A edited run_attention_discovery; build_default_handlers now :1376, log S1-13]`; `api/tests/tooling_guards/test_freshness_coverage_guards.py` (D-39 allowlist entries and
the new lake guard only) `[SYNCED 14-12-26: guard file unchanged by slice A; allowlists at :162 and :171, log S1-14]`; `deploy/start-api.ps1` (load `FRED_API_KEY`); `deploy/README.md`,
`api/scripts/BOOTSTRAP.md` (runbook: extension install, key, toggles, backfill); `.github/workflows/ci.yml` (exactly one explicit
step running `install_duckdb_extensions.py`; no schedule, no push; guarded by the existing workflow guards). Process docs
change only at UPDATE PROCESS after D-39 is approved.

### Strictly untouched

`api/data/cache.py`; `api/data/ccxt_adapter.py`; `api/data/freshness.py`; `api/data/refresh_worker.py`;
`api/data/supervisor_store.py` (schema v1 unchanged); `api/data/staging_quarantine.py` (called, not changed);
`api/data/freshness_supervisor.py` (its existing `DatasetRunResult.internal_gaps` path is used as is)
`[SYNCED 14-12-26: slice A did not edit freshness_supervisor.py; lines 1078-1094 are identical to pre-slice-A, log S1-15]`; `api/data/fred_adapter.py`; `api/data/etf_flows_adapter.py`;
`api/data/defillama_adapter.py`; `api/data/growthepie_adapter.py`; `api/data/l2beat_adapter.py`;
`api/scripts/snapshot_chain_growth.py`; `api/data/hyperliquid_narrative_adapter.py`; `api/data/attention/**`;
`api/data/pair_trading/**`; `api/data/perp/**` and `api/scripts/collect_perp.py` (read through their readers only,
A1); `api/data/direction_store.py`; `api/data/htf_*`; all
`api/routers/**`, `api/models/**`, `api/analytics/**`; all of `web/**`; `deploy/register-tasks.ps1`,
`deploy/watch-api.ps1`, `api/scripts/probe_api_health.py`; every other tooling guard.

### Step 1 non-goals

Series Catalog API or any lake router/endpoint; Polars or any transform; charting, Quant Mode, `/workbench`,
`/backtest`, `/research`; backtesting, CPCV/DSR, trial ledger; AI discovery; execution (`mysite-exec`); the DuckDB pin
move itself (its own PR before Step 1); DuckLake spec 1.1; PostgreSQL catalog; migrating or rewriting any existing store or cache; changing the Screener's 200-bar
cache, `gap-replaced` behaviour or refresh path; Pair Trading deep storage, pruning or a `legacy_pair_trading_bars`
view; 1m bars, tick or L2 data; perp coins beyond `perp.paths.SYMBOLS`, perp daily series (premium, open interest,
long/short) and any new perp collection; HIP-3 DEX universes; backfilling delisted coins' OHLCV; raw-payload archiving for
ETF/DefiLlama/on-chain (parsed-cache snapshots only); watchdog probing of the research worker; any web change; recording
D-39..D-42 before owner approval.

### Prerequisite (roadmap §1.1, before EXECUTE)

Clean baseline on `main`: the full api and web suites pass on the exact start commit with all three CI checks green
(`api — pytest (1/2)`, `(2/2)`, `web — vitest, tsc, island build`), or a remaining failure is recorded as a saved baseline
(D-28 gate). The nine older failures no longer exist (22-12-26). Step R phase R1 is merged first (`audit_batch`).

### Hard Exit Gate (all must pass; numbers are measured)

| Gate | Test | Pass condition |
|---|---|---|
| G1 Schema & attach | `test_catalog_store.py` | The three observation tables have exactly the six columns, names, order and types above; `vintage_class` ⊆ the four classes; the writer rejects any other class, `quality_flag` or malformed `series_id` (one negative each); the catalog file reports `journal_mode=wal`; `lake.options()` reports `version` `1.0` and no module in `api/` names `AUTOMATIC_MIGRATION` or `ducklake_default_version` (guard); `DATA_PATH` stored absolute; a 1-row append produces a Parquet file and **no** inlined rows; runtime modules contain no `INSTALL` (guard). |
| G2 Append-only & batching | `test_catalog_store.py` | Same payload twice ⇒ 0 new rows; one changed value ⇒ exactly 1 new row with strictly later `knowledge_ts_utc`; dropped value ⇒ 1 `absent` row; 5 missing dates of 200 ⇒ no `absent` row, `series_shrunk` and a `warning`; a row refused by the audit ⇒ no `absent` row; 5 missing dates at the start of the series ⇒ no `absent` row and `window_moved`; a batch of 500 series is **one** `ingest_runs` row and one DuckLake snapshot; compaction leaves each table's row-multiset SHA-256 unchanged; the lake guard finds 0 `UPDATE/DELETE/COPY TO/write_parquet/ducklake:` outside `catalog_store.py` and fails red on a planted file; two rows of one key never share `knowledge_ts_utc`. |
| G3 ALFRED | `test_fred_alfred_adapter.py` (recorded JSON fixtures, `deny_network`) | For WALCL and RRPONTSYD fixtures, `as_of(t0)` equals the fixture value whose real-time period contains `date_utc(t0) − 1 day` for 100% of sampled `(date, t0)` pairs; a **retracted** observation (period ends, no successor) returns nothing after its retraction knowledge time; a fixture with **> 2,000 vintages** is fetched in ≥ 2 windows of ≤ 1,500 and stitched without duplicate or false vintages (clamped boundary rows recognised as continuations); a planted stitch mismatch fails the run with nothing written; incremental run with no new vintage makes 1 request and writes 0 rows; a row count unlike the API's `count` ⇒ `alfred_count_mismatch` and nothing written; a series whose first date moves up by one day a day keeps all its stored days in `as_of`; `"."` ⇒ `NULL` + `missing`; no key ⇒ `unavailable/fred_key_missing` and `fred_liquidity` output byte-identical to baseline. |
| G4 Deep OHLCV mirror | `test_lake_ingest.py` (fake exchange, fixed clock) | Simulated 72 h of 15m (288 slots) with one forced `gap-replaced` event covering `k` slots: the lake holds exactly `288 − k` closed bars × 5 fields, 0 duplicates; every forced-gap timestamp is absent (not interpolated) and recorded once in `series_gaps` and in `internal_gaps`; all pre-gap bars remain although the UI cache replaced them; the UI cache file has ≤ 200 rows and is byte-identical to a run with the lake off; forming bars never enter the lake. |
| G4b Backfill | `test_lake_backfill.py` | Interrupted after N windows and re-run ⇒ resumes from `ingest_runs.meta_json`, final row set identical to an uninterrupted run; second full run inserts 0 rows; all rows `backfill`; the instrument set equals watchlist ∪ benchmarks (+ pairs extras on `1d`) from config with `cache/ohlcv/` absent; a request for bars at or after `first_live_mirror` writes nothing and raises; with the writer lock held by another process it exits `LakeWriterBusy` without writing; `cache/ohlcv/` tree hash and `supervisor.sqlite3` bytes unchanged. |
| G5 Snapshots + audit | `test_lake_ingest.py` | First run: every row `seeded_from_cache`; second run on the same UTC day writes nothing (mtime and sha256 unchanged); manifest sha256 matches; each feed gets `first_seen_audit` rows; a revised value next day ⇒ `revision_count` +1 and one new `ok` row whose `knowledge_ts_utc` ≥ the run's commit time (never the cache mtime); an on-chain file that disappears ⇒ no `absent` rows, `series_missing` recorded, `warning`. |
| G6 Universe | `test_hl_universe_adapter.py` (recorded fixture with ≥ 2 `isDelisted: true` entries incl. a `k`-prefixed name) | Every entry, delisted included, appears with `listed` 1.0/0.0; a name removed next day ⇒ `absent`; half of the names missing ⇒ no `absent` row and a `warning`; raw archive write-once; `ohlcv:` and `universe:` series of the same coin share the normalised instrument; `hyperliquid_narrative_adapter.parse_tickers` on the same fixture still excludes delisted `[SYNCED 14-12-26: parse_tickers skip at hyperliquid_narrative_adapter.py:94 unchanged, log S1-16]`. |
| G6b Perp mirror | `test_lake_perp_mirror.py` (fixture perp root via `SCREENER_PERP_ROOT`, `deny_network`) | Exactly 10 series (6 funding, 2 impact spread, 2 oracle) with the classes above; re-run with unchanged stores inserts 0 rows; one appended forward event ⇒ exactly 1 new `ok` row with commit-time knowledge; `backfill` rows only before `first_live_mirror`, a late store backfill after it is a live row; a conflicting-rate instant ⇒ one `provider_flagged` `NULL`; torn/malformed lines never become values; each `impact_spread_bps` equals `scan_snapshots` for that day exactly and an open day has no row; `as_of(…, availability='exchange_close')` on funding or oracle raises `ValueError`; a `StoreIntegrityError` fixture ⇒ run `error`, 0 rows; `perp_root()` tree hash (bytes + mtimes) unchanged. |
| G7 Isolation | `test_research_worker.py` (fast) + static guard; `lake_soak.py` (manual) | Static: worker and queue modules reference no `supervisor.sqlite3`, `SupervisorStore`, `direction_store`, `history.sqlite3`, network module or `INSTALL` (fails red on a planted reference). Fast CI burst (≤ 15 s, fixed seed): writer + worker processes, 0 failed commits, 0 reader errors, 0 surfaced `database is locked`, every queued `lake_probe` done exactly once, lease takeover after a killed worker (fake clock). The 120 s–10 min contention run is `lake_soak.py`, run by hand (and by the M6 spike), not by `pytest api/`. |
| G8 NTFS | `test_catalog_store.py` (Windows marker on the PC; injected `PermissionError` on Linux CI) | A file held open by a reader is not deleted by cleanup, no exception escapes, it is deleted on the next run after release; maintenance never opens the catalog with Python `sqlite3` while a DuckDB lake connection is open in-process (asserted by instrumentation), **including under 8 concurrent `READ_ONLY` reader threads looping through `catalog_store` during maintenance: zero overlap recorded, readers during the window either wait or get `LakeBusy`, a reader held open past 30 s makes maintenance skip with `maintenance_readers_busy` (M7)**; `wal_checkpoint` is `PASSIVE`; the writer lock is released by process death (child process killed ⇒ next writer acquires immediately). |
| G9 Canary | `test_causal_canary.py` | All assertions in (d) pass with max diff exactly `0.0`; N1–N5 each fail red as specified; never skipped; ≤ 60 s. |
| G10 Guards | full `api/tests/tooling_guards/` + `pnpm --filter web test -- freshness-coverage-guard` | All green; the only diff in `test_freshness_coverage_guards.py` is the D-39 allowlist entries and the new lake guard; `LEGACY_*` allowlists unchanged; `VALID_DOMAINS` is unchanged (`research_lake` is already there); web guard file unchanged. |
| G11 Rollback | `test_lake_rollback.py` | With every lake system turned off (default), and again with `lake/` deleted: JSON responses of every page router in `PAGE_ROUTER_CONTRACTS` (seeded E2E cache) are byte-identical to a pre-Step-1 baseline; `/api/freshness/summary` differs only inside the existing `research_lake` domain entry, by this step's new datasets, which report the existing turned-off state (`turned_off_manual`, not degraded, not overdue, no alert); no lake or queue file and no new archive file is created (the MF-1a archives under `archive/lake_hl_*` keep running and are not touched). |
| G12 No page change | Playwright `freshness-all-pages.spec.ts` + `system-status.spec.ts`, Vitest | Same pass counts as the pre-Step-1 baseline; under `web/` only the FRED attribution line in `web/app/layout.tsx` and its test change (b1, terms line). |
| G13 Live soak (PC, owner-observed) | 72 h with the lake systems on | `mysite-watch-api` restarts of `mysite-api`: 0 attributable to lake jobs; `supervisor_heartbeat` max gap < 60 s; lake job p95 duration < 30 s (maintenance < 5 min); lake size growth within budget. |

---

## Owner decisions (j, 09-12-26)

All five r2 open questions are resolved; none remain for Step 1.

| # | Topic | Decision | Applied in |
|---|---|---|---|
| 1 | FRED API key | Approved: free key, DPAPI via `deploy/set-fred-key.ps1`, loaded only by `start-api.ps1`; `0600 EnvironmentFile=` on Linux. Terms line and notice at the bottom of every page approved 25-12-26. | b1 |
| 2 | DuckDB extensions | Approved: `api/scripts/install_duckdb_extensions.py` run once per machine and by one explicit `ci.yml` step; runtime `LOAD` only. | (a) attach, (e) touched |
| 3 | Raw payloads | Parsed-cache snapshots accepted for Step 1; adapters untouched; on-chain drift > 14 days is an accepted gap. | b3 |
| 4 | `exchange_close` | Kept as explicit opt-in, only for `quality_flag='backfill'` rows earlier than `first_live_mirror` with `interval ≠ '-'`. | Read rules |
| 5 | `experiments_queue.py` | Approved as a separate named `SQLITE_CONNECT_ALLOWLIST` entry. | (c), governance D-39 |
| A2 | Step 2 review CRITICAL 1: same-process dual-SQLite hazard | Matrix row for Step 2 catalog reads, M7 lake gate, maintenance step 2, G8 extended. | (b) Maintenance, (c) |
| A1 | Step 5 Q2 = A: every lake write stays in Step 1 | Added `lake_perp_mirror` (b5), F13, budget line, process-matrix note, G6b. | b5, (e) |
| 6 | Backfill instrument source (validator r2 MEDIUM) | `lake_backfill_ohlcv.py` reads `watchlist.json` + benchmarks + pairs extras config; never touches `cache/ohlcv/`. | b2, (c) matrix, G4b |

---

## Narrative sync log (14-12-26)

Checked against `origin/main` 5d4b4b7e (full 5d4b4b7e4ab030b571f1b6d952a4dd00de466750). Slice A = PR #289, merge commit 91eb1ed5 (pre-slice-A parent 5c391563). Slice B (branch `claude/narrative-onboarding-followup-b`, PLAN-B 13-12-26) is planned, not built, so class 3 rows describe the plan and must be rechecked after it merges. Class: 1 resolved by slice A, 2 unchanged by slice A and still pending Pair Trading or slice B, 3 affected by slice B, 4 real conflict or needed spec change. Summary and recheck list: `quant-platform-step1_09-12-26/narrative-sync_14-12-26.md`. The status line is unchanged.

| ID | Where (section, line) | Class | Fact on main | Effect on this step |
|---|---|---|---|---|
| S1-01 | Facts F3, l.48 `[SYNCED 22-12-26]` | 2 | Nothing under `api/data/pair_trading/**` changed between pre-slice-A (5c391563) and main. `bar_store.py`: `RETENTION` :49-50 (1m 31d, 15m 90d, 1h 730d, 1d none), partition key `_key` :123 (day / month / year / `all`), root `cache_root()/pair_trading/bars/<coin_id>/<source_id>/<market>/<interval>` (:109-120). Slice B does not edit `bar_store.py`. | Tag stays until Pair Trading finalization. Mirror rules (grid, gap, one source per series) still match the code; Step 1 keeps `bar_store.py` untouched. |
| S1-02 | Facts F6, l.51 (inline tag replaced) | 1 | Slice A left these unchanged: `hyperliquid_narrative_adapter.py` (`isDelisted is True` skip at :94), `cache.write_exchange_market_snapshot` (cache.py:619, active names only, path `cache/narrative/exchange/markets/<date>.json`), `perp/hl_snapshot.py`, and the probe's `_hyperliquid` (`pair_trading_identity_probe.py:284`, `isDelisted` skip). `perp.paths.SYMBOLS = ("BTC", "ETH")` (paths.py:14). | Survivorship claim holds: no store keeps delisted contracts, so b4 (`lake_hl_universe`) is still the only one. No change to Step 1. |
| S1-03 | Section b4 untouched list, l.390-391 (inline tag replaced) | 1 | Same four files as S1-02 plus `pair_trading/identity.py`: none edited by slice A or by anything merged since (only the Pair Trading timeline router, seed script and web, PRs #291 and #292). | Step 1 only reads or does not call them; the 'untouched' list stays true. |
| S1-04 | Facts F6 and l.390-391 untouched list | 3 | Slice B changes `identity.py` (`load_registry(rows=None, *, overlay=True)` merges approved `pair_identity.json`; new `registry_stamp()`), `pair_trading_identity_probe.probe()` (keyword-only `acquire_timeout_s`, rules and the `isDelisted` skip untouched), `cache._atomic_to_parquet(schema=None)` (keyword-only, default unchanged), `tradeable_markets.TRACKED_VENUES` (+bybit). | No Step 1 code change expected: defaults keep behaviour. Recheck after slice B merges: probe still skips `isDelisted` (G6 fixture), `load_registry()` default signature still callable without arguments, G6 `parse_tickers` fixture result unchanged. Inline tag `[SLICE-B SYNC]`. |
| S1-05 | Instrument table, l.154 `Pair Trading ids` | 3 | Pair Trading ids are CoinGecko ids (`identity.json` key; bar_store `coin_id`). Slice B adds approved overlay rows keyed by CoinGecko id (`pair_identity.json`, registry-shaped markets rows with method, evidence, checked_at) merged by `identity.load_registry(overlay=True)`; committed rows win. The `hyperliquid-perp` source row stays `pending` (sources.json: collect/retain/display false) and slice B keeps it pending (OD-B14); only `binance-spot` and `bybit-spot` are approved bar sources. | Still not ingested in Step 1. When ingested later the mapping coin id to Hyperliquid name must go through `normalize_instrument`, not through the identity registry (no approved `hyperliquid-perp` rows). If a lake row ever records an identity-derived mapping it must store `registry_stamp()` (committed plus overlay mtime and size) or a hash, because the registry now changes without a PR. Pair Trading finalization tag stays. |
| S1-06 | Views table, l.231 `legacy_narrative` (inline tag replaced) | 1 | Slice A did not touch `cache.py`. Layout unchanged: `cache/narrative/<source>/<category_id>.parquet` (columns date, raw_value, normalized_value, source_status; `cache.narrative_series_path` :535; sources pytrends, pytrends-blended, reddit, coingecko-narrative per supervisor_adapters.py:456) and `cache/narrative/exchange/<category_id>.parquet` (`EXCHANGE_SERIES_COLUMNS`, date, volume_share, volume_status, ...). | The glob `cache/narrative/*/*.parquet` still matches those two families. See S1-07 for what it misses. |
| S1-07 | Views table, l.231 `legacy_narrative` | 4 | The glob misses `cache/narrative/coingecko_trending.parquet` (`cache.trending_snapshot_path`, depth 1, overwritten snapshot) and the JSON archive `cache/narrative/exchange/markets/<date>.json`. Every slice A feed lives outside `cache/narrative/`: spot volume in `cache/attention/{exchange_volume,coinbase_volume,kraken_volume}/<SYM>.parquet` (Binance store is named `exchange_volume`; `store.store_path` store.py:20-21), Wikipedia in `cache/attention/wikipedia/<SYM>.parquet`, venue status in `cache/attention/_status/spot_volume_last_run.json` (overwritten each run) and `spot_volume_facts_<venue>.json` (per day). | NEEDED SPEC CHANGE: state that `legacy_narrative` covers only `cache/narrative/*/*.parquet` plus the single trending file, and either add a `legacy_attention` view over `cache/attention/<store>/*.parquet` (columns date, value; one row per completed UTC day) or list it explicitly as out of scope. The slice A status JSON files are overwritten and must not be mirrored as series. |
| S1-08 | Section b3 feed table, l.364 `Upgraded Narrative feeds` (three cells) | 4 | Slice A feeds on main: spot volume (3 venues, daily, quote USD, completed UTC days only, first observation wins, `store.write_series` mode `first`, so each stored day is already immutable), Wikipedia pageviews (same store, first-wins), venue status (JSON, overwrite, schema 1, not history), Wikimedia gate (`wikipedia.GATE`, 0.5 s spacing, hourly cap 300, no storage). Only Google Trends uses `replace-series` (the whole series is replaced per pull). Written by `spot_volume_refresh` and `refresh_attention`, read by Discovery. Slice B adds `attention/markets/<venue>/<date>.json` venue lists and `attention/universe_pit/<day>.parquet`, both first-write-wins. | NEEDED SPEC CHANGE: the three `[SYNCED 22-12-26]` cells cannot be filled as a snapshot feed because spot volume and Wikipedia are already append-only. Decide: (a) mirror them through a read-only view/mirror like `lake_ohlcv_mirror` (series e.g. `attention:binance-spot:<SYM>:1d:quote_volume_usd`), (b) snapshot only the replace-series Trends store, or (c) defer all of it. Recommended: (c) for Step 1 plus a single `[SLICE-B SYNC]` line, then (a) in a later step once slice B's PIT record exists. |
| S1-09 | Section b2/b4, l.254 handlers tag (inline tag replaced) | 1 | Slice A edited `supervisor_adapters.py` (39 insertions, 23 deletions): `run_attention_discovery` now :532-594 (venue_client.make_client, `venue_status.VenueReport`, `write_status`, fixed five-branch result using `skip_breaker`, `next_attempt_utc`, `reason`). `build_default_handlers` moved from :1360 to :1376; the `attention_discovery` entry is :1390. Sleeps are no longer capped at 0.25 s, so the handler now holds one of the 4 supervisor workers for the full paced run (Kraken 1.2 s per coin). | Adding six `research_lake` handlers is still a plain dict addition in `build_default_handlers`; rebase the line anchors only. Handler duration must assume one worker is often busy with `attention_discovery`. |
| S1-10 | Section b2, l.341 Pair Trading deep series not mirrored | 2 | Unchanged on main (S1-01). The collector keeps pruning via `RETENTION`. | Closed 22-12-26: unchanged on main after Pair Trading finished. |
| S1-11 | Section b5, l.398 perp coin list (inline tag replaced) | 1 | `perp.paths.SYMBOLS = ("BTC", "ETH")` at paths.py:14 on main; neither slice touches `api/data/perp/**`. | The rule 'the coin list follows SYMBOLS' stands, no change. |
| S1-12 | Files touched, l.599 `dataset_registry.py` (inline tag replaced) | 1 | `dataset_registry.py` unchanged by slice A and since. `VALID_DOMAINS` :18-30 still the 11 domains (no `research_lake`). `narrative_proxies` :373, `attention_discovery` :388, `pair_trading_collector` :449. | Edit stays one added domain plus the new specs. |
| S1-13 | Files touched, l.600 `supervisor_adapters.py` (inline tag replaced) | 1 | See S1-09. | Same as S1-09. |
| S1-14 | Files touched, l.601 and Facts F11, l.56 (inline tag replaced) | 1 | `test_freshness_coverage_guards.py` unchanged by slice A and since: `SQLITE_CONNECT_ALLOWLIST` :162-169, `DUCKDB_CONNECT_ALLOWLIST` :171-174 (cache.py, pair_trading/bar_store.py), `find_raw_atomic_write_violations` :252, `find_storage_and_db_violations` :272, `find_llm_subprocess_or_git` :437, `find_llm_tests_without_deny_network` :449, `PAGE_ROUTER_CONTRACTS` :45. `web/lib/types/freshness.ts:64` still `domains: Record<string, DomainFreshnessSummary>`. Slice B leaves the guard suites unchanged. | F11 is accurate as written. Allowlist edits (+`catalog_store.py`) apply on the same lines. |
| S1-15 | Strictly untouched list, l.611 (inline tag replaced) | 1 | Slice A did NOT edit `freshness_supervisor.py`. Lines 1078-1094 (the `warning` branch: `skip_breaker` at :1081, `next_attempt_utc` handling :1085-1087) are byte-identical to pre-slice-A. `DatasetRunResult` fields `internal_gaps` :54, `skip_breaker` :63; `internal_gaps` persisted :1021. What changed is that `run_attention_discovery` now returns `skip_breaker=True` and `next_attempt_utc`, which those lines already honour (new test `test_venue_wide_unavailable_takes_the_backoff_path_not_the_breaker`). | The file stays strictly untouched; F12's references (:54, :1021) are still correct. |
| S1-16 | Gate G6, l.645 (inline tag replaced) | 1 | `hyperliquid_narrative_adapter.parse_tickers` still skips `isDelisted is True` (:94); slice A did not edit it. | G6's assertion that `parse_tickers` on the same fixture still excludes delisted stays valid. |
| S1-17 | Section b4 and survivorship note, l.338-339, non-goal l.626, F6 | 3 | Slice B adds a Narrative point-in-time universe record `attention/universe_pit/<data day>.parquet` (never pruned, first write wins, pinned pyarrow schema; columns data_day, written_at, schema_version, coin_id, symbol, rank, state in {member, watching, inactive, excluded, dropped}, class, narrative_ids, probation_hits, probation_span_days, tradeable_venues, venue_status). Today the only universe store is `cache/attention/universe.json`, pruned to the last `KEEP_SNAPSHOTS = 14` (universe_store.py:15). The record starts on its first day and is never rebuilt for a missed day. | Not a replacement for `lake_hl_universe`: PIT is CoinGecko-rank membership (coin_id, symbol), b4 is Hyperliquid listing (`isDelisted`). Step 1 assumption: a future `legacy_universe_pit` view reads `attention/universe_pit/*.parquet` with the pinned schema; no backfill before the first file; a missing day is a gap, not an `absent`. Recheck after slice B merges: schema, column names, file location, state vocabulary. |
| S1-18 | Instrument normalisation, l.148-153 `kPEPE` spike | 3 | `tradeable_markets.ALIASES` (reviewed table: `KPEPE`->`PEPE`, `1000PEPE`->`PEPE`, `KBONK`, ..., `1MBABYDOGE`) maps scaled venue names to universe symbols. Slice B adds Binance spot and futures, Bybit and Hyperliquid venue lists `attention/markets/<venue>/<date>.json` (`{venue, as_of, status, markets: [{symbol, kind, volume_24h}]}`) and tracks three venues. | `normalize_instrument` keeps the Hyperliquid `universe[i].name` verbatim (`kPEPE`); do not reuse the Narrative alias table as a second normaliser. If a later step joins PIT symbols to lake instruments, it maps through `normalize_instrument`. Recheck the venue-list symbol field after slice B. |
| S1-19 | Process isolation table, l.467 `mysite-pair-collector` row `pair_trading/ unchanged` | 3 | Slice B adds a collector hook: `collector.series("bars")` skips a coin 24 h after its ledger entry turned `inactive` (also stops `_backfill`), failing open; `collected_sources` added. Bars already stored are kept. | Step 1 does not touch the collector, so the row stays true. A coin can stop receiving new bars while its history stays; lake mirrors of Pair Trading bars (later step) must treat that as a gap, not an error. |


### Slice B merged, 1c6bb9fd

Checked 14-12-26 against the merged code (PR #294, merge 1c6bb9fd, includes the review fixes after 755e9c96). Merged code, not the plan. Tags above changed from `[SLICE-B SYNC]` to `[SYNCED 14-12-26 (slice B, 1c6bb9fd): ...]`.

| Item | Result | Effect |
|---|---|---|
| F6 / S1-04: probe | `probe()` (pair_trading_identity_probe.py:444-447) gains keyword-only `acquire_timeout_s: Callable[[], float] \| None = None` (also a `ProbeResult` field, :157). `_hyperliquid` still skips `isDelisted` at :286 (was :284). `hyperliquid_narrative_adapter.py` is unchanged vs 5d4b4b7e (skip at :94). | None. Defaults keep behaviour; line anchor updated. |
| S1-04: identity | `load_registry(rows=None, *, overlay=True)` still callable with no arguments (identity.py:126); `registry_stamp()` (:91) returns `(str(path), (mtime_ns, size) or None, overlay (mtime_ns, size) or None)`; the overlay is ignored when `PAIR_TRADING_IDENTITY_PATH` is set. The four pair seed scripts now call `load_registry(overlay=False)`. | None for Step 1 (reads only). A reader that wants the committed registry alone must pass `overlay=False`. |
| S1-04: cache | `cache._atomic_to_parquet(df, path, *, schema=None)` (cache.py:172); `schema` is passed to `to_parquet` only when not None. | None. |
| S1-04: TRACKED_VENUES | `tradeable_markets.TRACKED_VENUES = ("binance", "bybit", "hyperliquid")` (:38). | None. |
| S1-05 | Overlay file `pair_identity.json` is in `llm_onboarding_overlay.FILES`; entries `{symbol, markets, proposal_id, decided_at}`, markets must be `verified` with method, evidence ref and checked_at. `hyperliquid-perp`, `binance-usdm`, `bybit-linear` still `pending` (sources.json unchanged vs 5d4b4b7e except two `approval_ref` strings). | Confirmed. Not ingested in Step 1. |
| S1-17: PIT record | `api/data/attention/universe_pit.py`: `PIT_SCHEMA` has 13 columns (data_day, written_at, schema_version int32, coin_id, symbol, rank int32 null, state, class null, narrative_ids list<string>, probation_hits int32 null, probation_span_days int32 null, tradeable_venues list<string>, venue_status string); path `cache/attention/universe_pit/<day>.parquet`; `write()` returns False if the day exists (first write wins); no prune code; `missing_days()` only reports. State vocabulary: ledger states `member`, `watching`, `inactive`, plus `excluded` (effective class not normal/unknown) and `dropped` (staged dropped watching coins). Written by `refresh_attention.py` step `pit` (`_run_pit`). `venue_status` is a string like `binance=ok;bybit=ok;hyperliquid=ok`. | Confirmed. Recorded as assumed in S1-17; Step 1 still ingests none of it. |
| S1-18: venue lists | `attention/markets/<venue>/<date>.json` is `{venue, as_of, status: "ok", markets: [{symbol, kind: "spot" or "perp", volume_24h}]}`, written by `venue_lists.refresh_venue` only when every part of the venue succeeds (venues binance [spot+usdm], bybit [spot+linear], hyperliquid). Quote stripping uses `USD_QUOTES = ("FDUSD", "USDT", "USDC", "BUSD", "TUSD", "USD")`, which lives in `venue_lists.py`, not `tradeable_markets.py`. `coin_ledger.RULE_VERSION = 2`; `tradeable_markets.ALIASES` unchanged. Failed venues write no file (the older day stays). | Class 4 note (location only): `USD_QUOTES` is in `venue_lists.py`. No Step 1 effect: the instrument-normalisation spike still reads `ALIASES` from `tradeable_markets`. BUSD and TUSD were added by the review fix, so a `BUSDUSDT`-style name is stripped at the first matching quote in tuple order. |
| S1-19: collector | `collector.series(kind="bars", *, now=None)` skips coins whose ledger entry is `inactive` for 24 h or more (`INACTIVE_GRACE`, `_inactive_over_grace`), fails open on an unreadable ledger; `_backfill` uses the same call; stored bars are kept. `collected_sources()` added. | Step 1 does not touch the collector; row stays true. |
| S1-19: overlay (class 4) | `identity._merge_overlay` skips a coin whose id is an existing `alt_id`, appends overlay market rows to an existing committed coin when `(source_id, market)` is not yet present, and adds new coins whole. The inline tag assumed overlay rows only add coins. | Class 4. Partition layout is unchanged, so `legacy_pair_trading_bars` stays deferred and correct. A future mapping from `coin_id` to bar series must read the merged registry, not only committed rows. |
| S1-07 / item 12 | Slice A paths `cache/attention/_status/spot_volume_last_run.json` and `spot_volume_facts_<venue>.json` are not touched by the slice B diff. | None. |

## Review log (r2, 09-12-26)

| # | Finding (severity) | Verified against | Resolution |
|---|---|---|---|
| 1 | ALFRED retractions, clamped incremental starts, 2,000-vintage cap (CRITICAL) | FRED docs (vintagedates endpoint; 2,000 limit on the FRED page series_observations.html, read 25-12-26; clamping not documented, handled defensively) | b1: vintagedates-driven windows ≤ 1,500, stitch/continuation rule, explicit retraction rows, incremental via vintagedates; G3 extended. |
| 2 | `exchange_close` breaks determinism (CRITICAL) | Read rules | Limited to `backfill` rows; backfill only before `first_live_mirror`; `bar_step` from `series_registry.interval`; `ingest_cutoff` added; P3 constrained; G4b. |
| 3 | Incomplete DuckLake/SQLite attach (CRITICAL) | DuckLake "connecting" and "data inlining" docs (inlining default 10; `META_*`, `DUCKLAKE_VERSION`, `OVERRIDE_DATA_PATH`) | Both extensions, absolute `DATA_PATH`, `DATA_INLINING_ROW_LIMIT 0`, WAL bootstrap, `META_BUSY_TIMEOUT`, version pin; spikes where 1.5.x support is unconfirmed. |
| 4 | Per-series writes (CRITICAL) | W1 | `append_batch`, one transaction per run; G2. |
| 5 | Back-dated knowledge (HIGH) | b2/b3 vs (a) | W6: commit-time knowledge, provenance in `meta_json`; first run `seeded_from_cache`; G5. |
| 6 | Dual SQLite libraries; checkpoint mode (HIGH) | Maintenance | Close DuckDB lake connections before Python `sqlite3`; `PASSIVE`; D-39 rationale updated; G8. |
| 7 | Backfill outside the matrix (HIGH) | (c), `job_checkpoints` in `supervisor.sqlite3` | Matrix row, writer lock, cursor in `ingest_runs`, survivorship note, G4b. |
| 8 | Runtime `INSTALL` (HIGH) | (a) attach | `install_duckdb_extensions.py`; runtime `LOAD` only; guard. |
| 9 | `research_lake` domain contract (HIGH) | `VALID_DOMAINS` (`dataset_registry.py`), `Record<string, …>` in `web/lib/types/freshness.ts`, turned-off handling | One-line domain addition, no web change; default `enabled=False` via existing toggles; G10–G12 restated. |
| 10 | D-40 `/workbench`, transforms (HIGH) | governance draft | D-40 patched (the roadmap check was closed on 21-12-26 by the specs of Steps 3 and 4). |
| 11 | `internal_gaps_json` path (HIGH) | `DatasetRunResult.internal_gaps`, `freshness_supervisor.py:54, 1021` | Existing field used; authoritative gaps in `lake.series_gaps`. |
| 12 | Tie-break, canary runtime (MEDIUM) | Read rules, (d) | Strict monotonic knowledge (W4); 7 disk-backed cutoffs, 25 base-lake instants. |
| 13 | Lock design (MEDIUM) | M2 | Pure OS lock, no stale timer. |
| 14 | Missing `[SYNCED 22-12-26]`, on-chain enumeration (MEDIUM) | F6, G6, views, b3 | Tags added; canonical walk + missing-file rule; D-40 route tags. |
| 15 | G4 arithmetic, G7 runtime (MEDIUM) | (e) | `288 − k`; fast burst + manual soak script. |
| 16 | D-41 roadmap check (MEDIUM) | governance draft | Closed: D-41 was approved on 21-12-26; Steps 6 to 8 settle the provider cap, PySR and the trial ledger. |
| 17 | Instrument normalization (MEDIUM) | `ccxt_adapter.resolve_market_symbol`, `<TICKER>@<provider>` keys, HL `universe[i].name` | `normalize_instrument` table and stricter regex; G6. |

---

## Addendum A3: momentum-factor datasets (approved 21-12-26 with D-39, validated with the MF spec r1.2)

Source: `momentum-factor_14-12-26/momentum-factor_SPEC_14-12-26.md` (MF spec, r1.2) sections 4 and 15. Status:
approved; the MF spec passed its validator (14-12-26, all patches applied); owner answered Q3, Q6, Q7 on 14-12-26 (all A). It
changes no earlier gate and weakens no invariant; W1–W6, the read rules and the causal canary apply to every row below.

| Dataset | Adapter (new) | Series | Class |
|---|---|---|---|
| `lake_hl_perp_bars` | `api/data/hl_perp_bars_adapter.py` | `ohlcv:hyperliquid-perp-all:<name>:{1h,4h,1d}:{open,high,low,close,volume}`, every default-DEX name incl. delisted (`volume` = HL base volume, the b2 field name) | `raw_exchange` |
| `lake_hl_funding_all` | `api/data/hl_funding_all_adapter.py` | `funding:hyperliquid-perp-all:<name>:1h:rate` | `raw_exchange` |
| `lake_hl_ctx_hourly` | `api/data/hl_ctx_hourly_adapter.py` | `perp:hyperliquid-ctx:<name>:1h:{impact_spread_bps,open_interest_usd,premium,oracle_px,mark_px,funding_pred,max_leverage}` | `immutable_snapshot` |
| `lake_xv_binance_usdm` | `api/data/binance_usdm_xv_adapter.py` | `ohlcv:binance-usdm:<SYM>:1d:{open,high,low,close,volume_quote}`, `funding:binance-usdm:<SYM>:8h:rate` | `raw_exchange` |

Amendments to this spec:
- **A3-0 One series, one dataset.** b2's `lake_ohlcv_mirror` keeps `ohlcv:hyperliquid-perp:*` (screener tickers); b5
  keeps `funding:{hyperliquid,binance,bybit}:<COIN>:-:rate` and `perp:hyperliquid:<COIN>:*`. The A3 datasets use the
  distinct source ids `hyperliquid-perp-all`, `hyperliquid-ctx`, `binance-usdm` (and `hyperliquid-xyz-all` /
  `hyperliquid-xyz-ctx`), so `first_live_mirror` and `series_gaps` stay per owner. `normalize_instrument` maps all of
  them to the same universe name; a CI test asserts BTC/ETH agree across b2/b5 and A3 series (closes exactly, funding
  hour by hour).
- **A3-1 Hourly-interval funding.** Unlike b5's event series (`interval '-'`), `funding:hyperliquid-perp-all:*:1h:rate`
  uses `event_ts_utc` = the hour opening the funding period `(h − 1h, h]`, so a `backfill` row is known at `h + 60 s`
  (read rule 4) and a live row at commit time. Events before 2023-06-08 are spread `r_h = rate / Δ` (Δ from event
  spacing, Step 5 d2) with `quality_flag = 'backfill'`, the spread hour ranges listed in
  `ingest_runs.meta_json.spread_ranges`; `|r| > 0.005` raises.
- **A3-2 HIP-3 instruments.** The three HL datasets also run for the `xyz` DEX restricted to the equities list (≤ 30);
  `normalize_instrument` maps `xyz:AAPL` → `xyz.AAPL` (no `:` in instruments).
- **A3-3 Archive first (MF-1a).** On day one a one-off candle backfill (1d, 4h, 1h, every name the endpoint serves) is
  archived write-once (`archive/<dataset>/<YYYY>/<YYYY-MM-DD>/<HH>.json.gz` + sha256 sidecar via
  `cache._atomic_write_bytes`), then the HL adapters keep writing the archive only, because 4h bars slide out of the
  5,000-candle window and 1h bars and hourly contexts cannot be re-fetched (Invariant 5). This is an early, archive-only
  application of D-39 and was approved by the owner on 14-12-26 (MF spec Q6 = A). When the lake goes live it ingests the archives
  first: **every archive-sourced row is written with `quality_flag = 'backfill'`** before the dataset's
  `first_live_mirror`, so read rule 4 makes it signal-usable at bar close + 60 s; archived `immutable_snapshot`
  contexts serve outcome reads only. `[SYNCED 21-12-26: built in PR #338 as .jsonl.gz files with cursors; see momentum spec 4.1 "MF-1a as built"]`
- **A3-4 Rate budget.** One token bucket for MF adapters: 300 weight/min of Hyperliquid's 1,200/min/IP; halve for
  10 min on a 429. Forward fetches every 4 h in the order 4h bars → funding → 1h bars (≈ 16 min each at 300/min, all
  committed by ≈ :35 after the close; ≈ 65 weight/min average). Factor decisions run at 17:00 UTC on the 16:00 bar.
  Backfill ≈ 700 k weight, resumable by `ingest_runs.meta_json.backfill_cursor`, ≈ 50 h in a nightly window
  (≈ 7 nights; the candle part, ≈ 4 h, on day one).
- **A3-5 Storage budget.** Estimated ≈ 0.9 GB/year forward and ≈ 0.8 GB once; the budget is raised from ≤ 1 GB/year
  to **≤ 2 GB/year plus ≤ 1 GB one-off**; the 5 GB maintenance warning is unchanged. Measured by MF AC-MF-7.
- **A3-6 Memory.** Each MF ingest job ≤ 150 MB RSS, one MF job at a time, deferred (`low-memory-deferred`) below
  512 MB available RAM (lowered from 1.5 GB in PR #340: the owner's 8 GB PC had 0.6 to 1.0 GB free on 24-12-26, two looks).
- **A3-7 `8h` interval.** `8h` joins the `series_id` regex, the registry's `interval` set and `bar_step`, for
  `funding:binance-usdm:<SYM>:8h:rate`: `event_ts_utc` = period open, `exchange_close` knowledge = period close + 60 s.
- **A3-8 Step V's data (V-0, approved 23-12-26).** Two PRs beside MF-1b, same writer, same rules W1 to W6. The table is section (c) of the Step V spec:
  - New dataset `lake_xv_binance_hourly` (`raw_exchange`, `api/data/binance_usdm_xv_hourly_adapter.py`, every 4 hours at :05; archive for the past, REST forward):
    `ohlcv:binance-usdm-hourly:{BTC,ETH,SOL}USDT:1h:{open,high,low,close,volume,taker_buy_volume}`,
    `perp:binance-usdm-metrics:{BTC,ETH,SOL}USDT:1h:open_interest_coin` and `perp:binance-usdm-metrics:{BTC,ETH}USDT:1h:premium_index`.
    Archive and REST must agree within 0.1 % on at least 20 days before it goes live (`venue-mismatch` stops the run). Open interest is in coins, the last
    5-minute value of the hour, not older than 15 minutes, else null. A missing hour stays a gap.
  - `lake_xv_binance_usdm` gains `volume` and `taker_buy_volume`; `lake_hl_perp_bars` gains 15-minute bars for BTC, ETH and SOL only.
  - `lake_fred_alfred` gains `VIXCLS`, `VXVCLS`, `BAA10Y`, `T10Y2Y`, `DGS10` and `BAMLH0A0HYM2` (kept from now on, badge `short-history`); with phase V-4 also
    `SP500`, `NASDAQ100`, `DTB3`. A business-day value is carried for at most 5 days (Step 7, `release_business_daily`). They stay on the owner's machine: copyright.
  - About 20 MB once and 5 MB a year; at most 150 MB of memory per job. Every id fits today's grammar.
  - The option price archive `direction_option_marks` (V-0a) needs no lake: it is written like MF-1a and may start before this step.
- Gates: MF spec AC-MF-2..AC-MF-7 and AC-MF-35 join this step's Hard Exit Gate for the A3 datasets.

## Post-merge sync log (22-12-26, main 40987387)

Re-read after the Narrative and Pair Trading sections were merged. Where this log and an older sync log differ, this one
wins.

| Item | On main | Effect on this step |
|---|---|---|
| Domain and MF datasets | `research_lake` is in `VALID_DOMAINS`; `lake_hl_perp_bars`, `lake_hl_funding_all`, `lake_hl_ctx_hourly` run since 21-12-26 (`api/data/hl_archive.py`, PRs #338, #340); `build_default_handlers` is at `supervisor_adapters.py:1603` | The domain is no longer added here; (b), G10, G11 changed. The three datasets keep their ids and gain lake ingest (MF-1b); the full funding backfill is part of MF-1b |
| DuckDB file cache | `cache._connect` and `bar_store._connect` set `enable_external_file_cache=false` (files rewritten in place could serve old bytes) | `catalog_store` sets the same on every connection that reads legacy views; one test rewrites a file in place and reads the new value |
| One data root | `cache.require_single_root()` (`cache.py:111`) | Every hand-run writer calls it first, also for `--dry-run`: `lake_backfill_ohlcv.py`, `lake_soak.py`, the `research_worker` CLIs; each joins `test_cache_split_roots.py` |
| Write audit | Step R phase R1 adds `audit_batch` | `append_batch` calls it before W2, per series (arguments in W1); EXECUTE starts after R1 is merged |
| Guard pins | SQLite openers pinned at 7 (since PR #339), DuckDB at 2 (`test_p0_guards.py`) | The PLAN raises both pins in the same change, counted from main after R1 |
| CI | pytest runs `-n auto --dist worksteal` in two shards | "Exactly one install step" means one step definition in the matrix job; tests that measure time or start processes (G7, G9) carry a `timing` marker and run in their own `-n 0` pytest step, deselected from the parallel run (worksteal ignores `xdist_group`) |
| Pair Trading | `bar_store` retention, partitions and `perp.paths.SYMBOLS` unchanged | S1-01, S1-10 closed; `legacy_pair_trading_bars` stays out of Step 1 |
| Narrative stores | Many more stores under `cache/attention/` (open interest, DEX, news, Telegram, GitHub, YouTube, Farcaster, TikTok, Reddit) | Unchanged owner decision of 14-12-26: a later `legacy_attention` view, not Step 1 |
| Sources | `sources.json` still lists `hyperliquid-perp`, `binance-usdm`, `bybit-linear` bars as pending | That file governs what Pair Trading shows. Research capture of Hyperliquid and Binance USD-M is approved by D-39 and momentum Q6, Q7, so nothing here waits for it |

Every `[SPIKE]`, `[PLAN VERIFY]` and `[STEP-n SYNC]` marker left in this spec is a check that the PLAN of this step runs
itself (step zero), against pinned versions or the merged code of an earlier step. If one fails, the fallback in the text
applies; where the text names none, the PLAN takes the stricter option and records it. None is a question for the owner.

## Audit fixes (22-12-26, checked against main 6e68b9db)

The owner had an agent audit the full set. Where this section and older text differ, this section wins.

| Point | Fix |
|---|---|
| Queue path | `experiments.sqlite3` lives in `state/research/` from the first build, as ops c4 and Step 8A (i) need. No later move. |
| Openers | This step adds two SQLite openers (`experiments_queue.py`, `catalog_store.py`) and one DuckDB opener (`catalog_store.py`). See the opener table in the handover, section 6. |
| `disabled_reason` text (Step C, T4) | D-39 is approved, so "until D-39 approval" is wrong. The text above now says `"research lake off until the owner turns it on"`. The switch itself does not change. |
| Step V (approved 23-12-26) | "Who opens what" has two new rows, b1 and addendum A3-8 have the new data. No new database opener. Gate V-G8 of the Step V spec joins the gates of the A3 datasets. |
| Consistency check (23-12-26) | The id grammar misses no interval any more: `8h` is in it, for the 8-hour funding series of A3. A3 is marked approved, two old roadmap checks are closed. |
| Deep check (24-12-26) | Three spikes are answered (bootstrap, `READ_ONLY`, files without a snapshot). **New in W3 and b1:** a cut-off answer, a refused row and a moving window write no withdrawals. Tests in G2, G3 and G6. Evidence: `briefs/deep-check-corrections_24-12-26.md`; the moving window was found while applying it. |
| For the PLAN (24-12-26) | Reading a `TIMESTAMPTZ` with `fetchone()` or `fetchall()` needs `pytz`, which is not in the lock; `ducklake_expire_snapshots` returns one, so the maintenance itself would stop on it. Read through `.df()` or Arrow. Backfills in parts of at most 200,000 rows: one part of 1 million took 477 MB, normal writes 151 to 172 MB. The 10-minute run on Windows (M6) is still to do; 60 s on Linux gave no error. |
