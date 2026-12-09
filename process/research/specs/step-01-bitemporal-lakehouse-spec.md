---
name: research:step-01-bitemporal-lakehouse-spec
description: "Step 1 SPEC of the quant-platform roadmap: canonical bitemporal lakehouse (DuckDB + DuckLake, SQLite WAL catalog, immutable partitioned Parquet), deep retention and ingestion upgrades (ALFRED, deep OHLCV, immutable snapshots + first_seen_audit, Hyperliquid universe incl. delisted), research-worker process isolation with Windows/DuckDB rules, a zero-lookahead CI canary, and the Step 1 hard exit gate."
keywords: step 1, lakehouse, bitemporal, ducklake, duckdb, parquet, sqlite wal, alfred, fred vintages, ohlcv retention, gap-kept, first_seen_audit, snapshots, hyperliquid universe, isDelisted, survivorship, research worker, experiments.sqlite3, ntfs, causal canary, lookahead
date: 09-12-26
status: DRAFT SPEC (no PLAN, no code). Depends on D-39 approval (governance-d39-d42-draft.md).
---

# Step 1: Canonical bitemporal lakehouse

## Summary

Step 1 adds one new, additive storage layer and nothing a page can see. A lake under `<SCREENER_DATA_ROOT>/lake/`
stores every observation as `(series_id, event_ts_utc, knowledge_ts_utc, value, quality_flag, source_version)`, so a
reader can ask "what was known at time t" and get exactly that, never a later revision. Four ingestion upgrades fill
it: full FRED/ALFRED vintages, every closed OHLCV bar the Screener ever sees (the 200-bar UI cache is untouched), an
immutable daily snapshot of each revisable feed with `first_seen_audit` wiring, and daily Hyperliquid universe
membership including delisted contracts. A separate `mysite-research-worker` process and its own SQLite queue are
created now (with probe jobs only) so heavy research never runs inside FastAPI. A CI canary proves zero lookahead.

**Sources, in conflict order:** (1) `main` at `8b406b99` (09-12-26); (2) `process/context/{current-state,decisions,
north-star,architecture}.md`, `api/tests/tooling_guards/test_freshness_coverage_guards.py` and the other guards;
(3) roadmap §1.1–1.3, §1.5, §8.2. Code read: `api/data/cache.py`, `ccxt_adapter.py`, `supervisor_store.py`,
`pair_trading/bar_store.py`, plus the callers they lead to (`fred_adapter.py`, `staging_quarantine.py`,
`supervisor_adapters.py`, `dataset_registry.py`, `freshness.py`, `etf_flows_adapter.py`, `defillama_adapter.py`,
`hyperliquid_narrative_adapter.py`, `perp/hl_snapshot.py`, `direction_store.py`).

**Markers:** `[POST-MERGE SYNC]` = Narrative (narrative-onboarding-followup slice A) or Pair Trading detail that may
still change; re-read `main` after those merges, never guess. `[SPIKE]` = an external-tool behaviour PLAN must prove
with a throwaway test before relying on it.

---

## Facts on `main` that shape Step 1

| # | Fact (file) | Consequence |
|---|---|---|
| F1 | FRED is fetched keyless from `fredgraph.csv` (latest vintage) and cached overwrite-per-refresh in `cache/liquidity/{id}.parquet`; `run_fred_liquidity` fetches WALCL, WDTGAL, WTREGEN, RRPONTSYD, DTWEXBGS; `fred_adapter.record_first_seen` already writes `first_seen_audit` as `fred_<id>` (`fred_adapter.py`). | Vintages need the keyed FRED API (`api_key` is required by `fred/series/observations`). The keyless path stays as is. |
| F2 | `cache.write_ohlcv` dedupes `keep="last"` and trims to `freshness.RETAIN_BARS` = 200 for 15m/1h/4h; `ccxt_adapter._fetch_one` replaces sub-daily history on a non-contiguous tail (`note="gap-replaced"`), keeps daily (`gap-kept`); `1w` is derived from `1d`. | Deep bars must be captured outside the UI cache, which must not change. |
| F3 | `bar_store.py`: one series per `(coin_or_reference_id, source_id, market)`, completed bars on a fixed UTC grid only, a source gap stays a gap, never filled from another source, partitions day (1m) / month (15m) / year (1h) / single file (1d), `RETENTION` prunes 1m 31d, 15m 90d, 1h 730d; own UTC-pinned per-call DuckDB connection. | Step 1 mirrors these grid/gap rules for the lake and leaves `bar_store.py` and its pruning untouched. |
| F4 | `supervisor_store.first_seen_audit` = `(dataset_id, observation_key, first_seen_utc, last_revised_utc, revision_count, value_hash)`; written only through `staging_quarantine.record_first_seen_revisions` (callers today: FRED and HTF). It keeps the hash, not the value. | `first_seen_audit` is the revision *index*; the lake and the snapshot archive hold the *values*. Schema unchanged. |
| F5 | `etf_flows_adapter` overwrite-merges `cache/etf_flows/btc_spot.parquet` on date (path via legacy `cache.CACHE_ROOT`); it runs inside the `liqtide` dataset handler. `defillama_adapter` overwrites `cache/liquidity/stablecoin_supply.parquet`. `cache.merge_onchain_series` keeps one `previous_value`, revises only inside 14 days, counts older drift without storing it. | Daily immutable snapshots of these caches capture day-to-day revisions; out-of-window on-chain drift stays a known gap (see Open Questions). |
| F6 | `hyperliquid_narrative_adapter.parse_tickers` and `pair_trading_identity_probe._hyperliquid` skip `isDelisted: true`; `cache.write_exchange_market_snapshot` archives active names only; `perp/hl_snapshot.py` stores BTC/ETH contexts only. | No store keeps delisted contracts today: survivorship bias (roadmap §1.1). |
| F7 | `mysite-api` runs FastAPI and `FreshnessSupervisor` (`ThreadPoolExecutor(max_workers=4)`, 15 s heartbeat) in one process; `mysite-watch-api` (every 2 min, `watch-api.ps1` + `probe_api_health.py`) restarts it when unresponsive. | Correction to the brief: FastAPI is `mysite-api`; `mysite-watch-api` is its watchdog. Heavy compute in `mysite-api` would trip the watchdog (roadmap §1.3). |
| F8 | `supervisor.sqlite3`: WAL, `synchronous=NORMAL`, `busy_timeout=15000`, `BEGIN IMMEDIATE`, 8 jittered retries; 9 tables. `direction/history.sqlite3`: opened only by `direction_store.py` (`timeout=2`). | Step 1 adds no opener of either file. |
| F9 | `uv.lock` pins `duckdb==1.5.5`. DuckLake compatibility (ducklake.select release calendar, read 09-12-26): DuckDB 1.5.2+ → DuckLake extension 1.0 / spec 1.0; spec 1.1 ships with DuckDB 2.0. | Step 1 targets DuckLake spec 1.0 on DuckDB 1.5.x; no DuckDB upgrade (roadmap §8.2 "spec v1.0/1.1" reconciled). |
| F10 | DuckLake docs: SQLite catalog is the documented choice for "multiple local clients"; "SQLite allows only one writer at a time. DuckLake retries lock conflicts"; a DuckDB-file catalog allows one attaching process unless all are `READ_ONLY`. Time travel: `AT (VERSION => n)`, `AT (TIMESTAMP => …)`, `ATTACH … (SNAPSHOT_VERSION n)`. | SQLite catalog; one writer process by design; readers attach read-only. |
| F11 | Guards: `DUCKDB_CONNECT_ALLOWLIST` = `cache.py`, `pair_trading/bar_store.py`; `SQLITE_CONNECT_ALLOWLIST` = `cache.py`, `direction_store.py`, `htf_checkpoint.py`, `htf_store.py`, `supervisor_store.py`, `scripts/refresh_htf.py`; scans cover `api/{data,analytics,routers,scripts}`; wheel packages pinned to `analytics, data, models, routers`; `DatasetSpec.domain` must be in `VALID_DOMAINS` (11 domains). | New modules live in `api/data/` and `api/scripts/`; allowlist growth per D-39 only. |

---

## (a) Canonical bitemporal lakehouse — `api/data/catalog_store.py`

### Layout

```
<SCREENER_DATA_ROOT>/
  lake/
    catalog.sqlite3            # DuckLake catalog, journal_mode=WAL (+ -wal, -shm)
    data/                      # DuckLake DATA_PATH: immutable Parquet, partitioned
    tmp/<process>/             # DuckDB temp_directory per process
    .writer.lock               # single-writer lease (pid, host, acquired_utc)
  archive/
    snapshots/<dataset_id>/<YYYY>/<YYYY-MM-DD>.parquet   # write-once daily snapshot (+ .sha256.json)
    hl_universe/<YYYY>/<YYYY-MM-DD>.json.gz              # write-once raw metaAndAssetCtxs (+ .sha256.json)
  backups/lake/catalog-<YYYYMMDD>.sqlite3                # SQLite backup-API copies, newest 14 kept
  state/experiments.sqlite3                               # research queue (section c)
```

Attach (writer): `INSTALL ducklake; LOAD ducklake; ATTACH 'ducklake:sqlite:<lake>/catalog.sqlite3' AS lake (DATA_PATH '<lake>/data/')`.
Attach (readers): same with `READ_ONLY` `[SPIKE: READ_ONLY with a SQLite catalog]`. Every connection runs
`SET TimeZone='UTC'` (ADR-6 / `cache._connect` precedent).

### Tables (all in DuckLake schema `lake.main`)

Observation tables, one per vintage class, **identical columns** (the canonical schema, exact):

| Column | Type | Null | Meaning |
|---|---|---|---|
| `series_id` | `VARCHAR` | no | Grammar below. |
| `event_ts_utc` | `TIMESTAMPTZ` | no | When the observed thing happened (bar open, observation date 00:00 UTC, snapshot moment). |
| `knowledge_ts_utc` | `TIMESTAMPTZ` | no | Earliest moment this exact value was knowable to my_site (rules per class below). |
| `value` | `DOUBLE` | yes | `NULL` only with a non-`ok` `quality_flag`; never 0 for missing; NaN/±inf rejected. |
| `quality_flag` | `VARCHAR` | no | Closed set: `ok`, `missing`, `provider_flagged`, `seeded_from_cache`, `backfill`, `absent`. |
| `source_version` | `VARCHAR` | no | `<adapter_id>@<parser_version>#<payload_sha256[:16]>`. |

Tables: `obs_bitemporal_alfred`, `obs_immutable_snapshot`, `obs_raw_exchange`. (`mutable_warning` data is never
written to the lake; it exists only as virtual views, below.) Partitioning:
`ALTER TABLE … SET PARTITIONED BY (year(event_ts_utc), month(event_ts_utc))` for `obs_raw_exchange` (matches
`bar_store`'s monthly 15m files), `year(event_ts_utc)` for the other two. A union view `lake.observations` adds a
derived `vintage_class` column from the source table.

Dimension and audit tables:

- `series_registry(series_id PK-by-writer, vintage_class, family, source_id, instrument, interval, field, unit,
  dataset_id, display_name, registered_knowledge_ts_utc)`; `vintage_class` ∈ {`bitemporal_alfred`,
  `immutable_snapshot`, `raw_exchange`, `mutable_warning`}. A series never changes class; a class change is a new
  `series_id`.
- `ingest_runs(run_id, dataset_id, started_utc, finished_utc, knowledge_ts_utc, source_version, payload_sha256,
  rows_seen, rows_inserted, rows_absent, status, error_code)`.

DuckLake enforces `NOT NULL` but not primary keys or `CHECK` `[SPIKE]`; uniqueness and closed vocabularies are
enforced by `catalog_store` before insert and re-proven by tests (gate G2).

**series_id grammar** (`^[a-z0-9_.-]+(:[A-Za-z0-9_.@-]+){4}$`):
`{family}:{source_id}:{instrument}:{interval or -}:{field}`. `source_id` reuses `bar_store.SOURCE_ORDER` names where
the venue matches (`hyperliquid-perp`, `binance-spot`, …) `[POST-MERGE SYNC: Pair Trading source vocabulary]`;
fallback OHLCV providers are their own `source_id` (`gate-spot`, `mexc-spot`, `kucoin-spot`), never mixed with
Hyperliquid (same rule as `ccxt_adapter`'s `<TICKER>@<provider>` cache keys). Examples:
`ohlcv:hyperliquid-perp:BTC:15m:close`, `macro:fred:WALCL:-:value`, `flows:farside:btc_spot:1d:net_flow_usd_m`,
`stablecoins:defillama:all:1d:circulating_usd`, `onchain:growthepie:arbitrum:1d:active_addresses`,
`universe:hyperliquid-perp:LOOM:-:listed`.

### Write rules (append-only)

W1. Rows are inserted only by `catalog_store.append_observations(series_id, rows, knowledge_ts_utc, source_version)`
inside one DuckLake transaction per ingest run. No `UPDATE`, `DELETE`, `TRUNCATE`, `DROP` on observation tables
anywhere in application code (guarded).
W2. **Change-only storage:** for each `(series_id, event_ts_utc)` a row is inserted only if no row exists yet, or the
incoming `(value, quality_flag)` differs from the row with the greatest `knowledge_ts_utc` (NULL = NULL; float compare
exact after the parser's canonical rounding). Re-ingesting an identical payload inserts 0 rows.
W3. A value that disappears from a provider's full-history payload becomes a row `value = NULL,
quality_flag = 'absent'` at the run's `knowledge_ts_utc`; the old row stays.
W4. `knowledge_ts_utc ≤ ingest run finish time` always; `event_ts_utc > knowledge_ts_utc` is rejected except in
`obs_immutable_snapshot` rows marked as provider forecasts (none in Step 1).
W5. First enable seeds each series from its current page cache with `quality_flag = 'seeded_from_cache'` and
`knowledge_ts_utc` = seed time (truthful: we did not know earlier). ALFRED seeds real history (section b1).

### knowledge_ts rules per class

| Class | `knowledge_ts_utc` | Precedent |
|---|---|---|
| `bitemporal_alfred` | `realtime_start` (date) **+ 1 day, 00:00 UTC** (FRED releases land during US hours on `realtime_start`; D+1 00:00 UTC is after any same-day release). | `perp/daily_store.py` `as_of_utc ≥ D+1 00:00 UTC`; HTF causal clocks. |
| `immutable_snapshot` | Finish time of the snapshot fetch that first contained the value. | `bitview_adapter` first_seen = retrieval time. |
| `raw_exchange` | `fetched_at` sidecar of the cache read that first contained the closed bar (mirror), or the fetch time (backfill, `quality_flag = 'backfill'`). | `cache.read_fetched_at`. |
| `mutable_warning` | Not trustworthy; causal readers refuse. | — |

### Read rules (the only causal API)

`catalog_store.as_of(series_ids, t0, *, start=None, availability='observed') -> DataFrame`:
for each `(series_id, event_ts_utc)` with `event_ts_utc ≤ t0`, return the row with the greatest
`effective_knowledge_ts ≤ t0` (ties: greatest `source_version`, then smallest row hash), dropping rows whose chosen
value is `absent`. `effective_knowledge_ts = knowledge_ts_utc`, except `availability='exchange_close'` (only for
`raw_exchange` series): the **earliest** row of each bar may use `min(knowledge_ts_utc, event_ts_utc + bar_step + 60 s)`;
later rows of that bar always use their own `knowledge_ts_utc`. Asking for a `mutable_warning` series raises
`MutableSeriesError`. Determinism: the answer depends only on rows with `effective_knowledge_ts ≤ t0`, so it is stable
across later appends and compaction; a run records `t0` (its knowledge cut-off) as its reproducibility key.
`catalog_store.latest(series_ids)` exists for diagnostics only and is **not** registered as causal.

### Rollback-safe virtual views over existing caches

Created per connection as `TEMP` views by `catalog_store.legacy_views(conn)`, never persisted in the catalog, paths
resolved at call time through `cache.cache_root()` / adapter path functions (data-root moves stay safe). All are
`vintage_class = mutable_warning`, `knowledge_ts_utc = NULL`, `quality_flag = 'ok'`:

| View | Source | Notes |
|---|---|---|
| `legacy_ohlcv` | `cache/ohlcv/*/*.parquet` (`filename=true` → symbol, timeframe, `@provider`) | Long form over `open..volume`; `source` column → `source_id`. |
| `legacy_liquidity` | `cache/liquidity/*.parquet` | FRED latest vintage + DefiLlama. |
| `legacy_onchain` | `cache/onchain/*/*/*.parquet` | Exposes `first_seen_utc`, `revised`, `previous_value` as extra columns. |
| `legacy_etf_flows` | `etf_flows_adapter.cache_path()` | |
| `legacy_narrative` | `cache/narrative/*/*.parquet` | `[POST-MERGE SYNC]` narrative cache layout after slice A. |

Rollback: views are created only when `catalog_mode = on`; nothing under `cache/` is moved, renamed, rewritten or
opened for write. Turning the mode off, or deleting `lake/`, leaves every endpoint byte-identical (gate G11).

### Switch

`api/data/lake.json` (owner file, committed): `{"catalog_mode": "off" | "on", "alfred_enabled": bool}`; default
`off`. `off` ⇒ every lake dataset handler returns without opening any lake or archive file.

---

## (b) Retention and ingestion upgrades

All new collection runs as FreshnessSupervisor datasets on the PC (D-36), registered in `dataset_registry.py` under a
new domain **`research_lake`** with `serves_sections=("/system",)`, so no monitoring page's freshness strip changes
`[SPIKE: confirm the web freshness summary types accept an extra domain; else the domain shows on /system only]`.
Handlers live in `supervisor_adapters.py` and are added to `build_default_handlers()` `[POST-MERGE SYNC: slice A edits
run_attention_discovery in the same file]`.

| Dataset id | Class | Recovery | Calendar / TTL | Upstream | Provider call |
|---|---|---|---|---|---|
| `lake_fred_alfred` | `bitemporal_alfred` | backfillable | `macro_lag_2bd`, 6 h | — | FRED API (new) |
| `lake_ohlcv_mirror` | `raw_exchange` | forward_only | `crypto_24x7`, 15 min | `screener_ohlcv` | none (reads cache) |
| `lake_snapshot_archive` | `immutable_snapshot` | forward_only | `daily_utc_window`, 6 h | `liqtide`, `defillama_stablecoins`, `onchain_growth` | none (reads caches) |
| `lake_hl_universe` | `immutable_snapshot` | forward_only | `daily_utc_window`, 6 h | — | Hyperliquid `info` (new) |
| `lake_maintenance` | — | derived | `daily_utc_window`, 24 h | all above | none |

### b1. Full ALFRED vintages for FRED

- New `api/data/fred_alfred_adapter.py`: `GET https://api.stlouisfed.org/fred/series/observations` with
  `series_id`, `api_key`, `file_type=json`, `realtime_start=1776-07-04`, `realtime_end=9999-12-31`,
  `output_type=1` (observations by real-time period), `limit=100000`, paging with `offset` until fewer than `limit`
  rows return. Series: WALCL, WDTGAL, WTREGEN, RRPONTSYD, DTWEXBGS (the `run_fred_liquidity` set) plus WRESBAL.
- Each API row `(date, realtime_start, realtime_end, value)` → lake row `series_id = macro:fred:<ID>:-:value`,
  `event_ts_utc = date 00:00 UTC`, `knowledge_ts_utc = realtime_start + 1 day 00:00 UTC`, `value` (FRED `"."` →
  `NULL`, `quality_flag='missing'`). `realtime_end` is not stored: it is implied by the next vintage, and storing it
  would require updates. A test reconstructs every `(realtime_start, realtime_end)` interval from the stored rows.
- Same rate discipline as the keyless path (3 retries, exponential backoff on 429, one full pull per series per run,
  incremental runs ask `realtime_start = last stored vintage date`).
- Key: `FRED_API_KEY` via new `deploy/set-fred-key.ps1` (DPAPI, pattern of `set-llm-keys.ps1`), loaded by
  `start-api.ps1` only; the key never appears in logs (existing redacting filter) or in the repo. No key ⇒ dataset
  `unavailable`, `reason="fred_key_missing"`; the keyless `fred_liquidity` dataset is unaffected.
- Unit handling unchanged (RRPONTSYD stays billions in the lake; conversion is an analytics concern).

### b2. Deep OHLCV, decoupled from the Screener's 200-bar cap (`gap-kept`, never `gap-replaced`)

- `lake_ohlcv_mirror` runs after each `screener_ohlcv` cycle: for every `cache/ohlcv/<KEY>/<tf>.parquet` with
  `tf ∈ {15m, 1h, 4h, 1d}`, read bars + `fetched_at` sidecar through `cache.read_ohlcv` / `cache.read_fetched_at`,
  keep **closed** bars only (`timestamp + step ≤ fetched_at`), and append them (5 series per bar: open, high, low,
  close, volume) with `knowledge_ts_utc = fetched_at`. `1w` is not mirrored (derived from `1d`).
- Coverage: the cache holds 200 bars (50 h of 15m), so a mirror run at least every 50 h loses nothing; a missed window
  is recorded in `dataset_state.internal_gaps_json` as a lake gap, never filled from another source or by
  interpolation. Bars that the UI cache later gap-replaces are already in the lake: the lake is **gap-kept for every
  timeframe**.
- One-time backfill (`api/scripts/lake_backfill_ohlcv.py`, manual, resumable, checkpointed in `job_checkpoints`):
  Hyperliquid up to `DEEP_LOOKBACK_LIMIT = 5000` candles per (coin, tf), via a lake-only fetch that never calls
  `cache.write_ohlcv`, rows `quality_flag='backfill'`, `knowledge_ts_utc` = fetch time.
- Alignment with `bar_store.py`: same UTC grid check, completed bars only, one source per series, gaps stay gaps,
  idempotent on `event_ts_utc` (here: change-only per W2). Pair Trading's own deep series and its pruning are **not**
  mirrored in Step 1 `[POST-MERGE SYNC: Pair Trading finalization may change bar_store RETENTION, partitions, source
  ids; decide mirroring in a later step]`.
- Untouched: `ccxt_adapter.py`, `cache.write_ohlcv`, `freshness.RETAIN_BARS`, `TAIL_LIMIT`, the `gap-replaced` /
  `gap-kept` notes, the refresh worker.

### b3. Immutable daily snapshots + `first_seen_audit` for revisable feeds

- `lake_snapshot_archive` runs once per UTC day after its upstream datasets. For each feed it reads the current cache
  through the owning module's reader, writes `archive/snapshots/<dataset_id>/<YYYY>/<YYYY-MM-DD>.parquet` **write-once**
  (exists ⇒ no-op, like `cache.write_exchange_market_snapshot`) through `cache._atomic_to_parquet` with columns
  `(ingested_at_utc, as_of_day, observation_key, value)` (roadmap §1.1 shape plus the key), writes a
  `.sha256.json` manifest through `cache._atomic_write_json`, appends changed values to `obs_immutable_snapshot`
  (W2/W3), and calls `staging_quarantine.record_first_seen_revisions(ctx.store, dataset_id, {observation_key: value},
  ingested_at_utc)` so `first_seen_audit` counts revisions.

| Feed | Snapshot `dataset_id` (audit) | Reader | Series |
|---|---|---|---|
| Farside ETF flows | `etf_flows_farside` | `etf_flows_adapter.cache_path()` | `flows:farside:btc_spot:1d:net_flow_usd_m` |
| DefiLlama stablecoins | `defillama_stablecoins` | `cache.read_liquidity_series("stablecoin_supply")` | `stablecoins:defillama:all:1d:circulating_usd` |
| On-chain growth | `onchain_growth_<source>_<chain>_<metric>` | `cache.read_onchain_series(...)` | `onchain:<source>:<chain>:1d:<metric>` |
| Upgraded Narrative feeds | `[POST-MERGE SYNC]` | `[POST-MERGE SYNC]` (slice A: spot volume, venue status, Wikipedia gate) | `[POST-MERGE SYNC]` |

  Snapshot `knowledge_ts_utc` = the cache file's write time capped at the run time; values revised by the provider
  appear as new rows on the day they are first seen. BGeometrics ETF flow (HTF) already records `first_seen` through
  `htf_store`; it is not duplicated.

### b4. Daily Hyperliquid universe membership (including `isDelisted: true`)

- New `api/data/hl_universe_adapter.py`: `POST https://api.hyperliquid.xyz/info` body `{"type": "metaAndAssetCtxs"}`
  (default DEX only), once per UTC day; shape pinned like `perp/hl_snapshot.py` (list of 2; `[0].universe` by name,
  `[1]` contexts by position; never by fixed index). Bounded retries, 180 s deadline, 1 MiB response cap.
- Raw response archived write-once to `archive/hl_universe/<YYYY>/<YYYY-MM-DD>.json.gz` via
  `cache._atomic_write_bytes` + `.sha256.json`.
- Lake rows per universe entry (including delisted), `event_ts_utc = knowledge_ts_utc = capture time`:
  `universe:hyperliquid-perp:<name>:-:listed` (1.0 listed, 0.0 when `isDelisted` is true), `…:max_leverage`,
  `…:sz_decimals`, and from the context `…:mark_px`, `…:open_interest`, `…:day_ntl_vlm` (`NULL` +
  `quality_flag='missing'` when null). A name present before and missing from today's universe gets `listed = NULL`,
  `quality_flag='absent'`.
- Listing/delisting timestamps are derived, never stored as facts: first knowledge of `listed=1` and first of
  `listed=0`/`absent`; precision is the daily capture (labelled as such).
- Untouched: `hyperliquid_narrative_adapter.py`, `cache.write_exchange_market_snapshot` (narrative keeps excluding
  delisted `[POST-MERGE SYNC]`), `perp/hl_snapshot.py`, `pair_trading/identity.py`.

### Storage budget

Estimated growth ≤ 1 GB/year (OHLCV mirror ≈ 30–60 coins × 4 tf × 5 fields ≈ 7–14 M rows/yr; ALFRED ≈ 6 series ×
≤ 200 k rows once; snapshots change-only; universe ≈ 250 contracts × 6 fields daily). `lake_maintenance` reports lake
size to `dataset_state`; above 5 GB it raises a `warning`.

### Maintenance (`lake_maintenance`, writer process only)

Daily: `ducklake_flush_inlined_data` (if inlining is enabled), `ducklake_merge_adjacent_files`,
`ducklake_expire_snapshots` older than 30 days, `ducklake_cleanup_old_files` older than 7 days,
`PRAGMA wal_checkpoint(TRUNCATE)` on the catalog, catalog backup via the SQLite backup API (keep 14). Compaction
changes files, never rows: a row-multiset hash of every observation table is equal before and after (gate G2).
Causal reproducibility relies on in-row `knowledge_ts_utc`, not on retained DuckLake snapshots.

---

## (c) Process and concurrency isolation

### Who opens what (Step 1)

| Process | lake catalog / data | `archive/` | `experiments.sqlite3` | `supervisor.sqlite3` | `direction/history.sqlite3` | `cache/` |
|---|---|---|---|---|---|---|
| `mysite-api` HTTP routes | none | none | none | existing use | existing use | existing use |
| `mysite-api` FreshnessSupervisor lake jobs | **sole writer** | write-once | none | existing store + `first_seen_audit` | none | read only |
| `mysite-research-worker` (new) | `READ_ONLY` | read | **sole consumer** | **never** | **never** | **never** |
| `research_worker enqueue` CLI | none | none | insert only | never | never | never |
| `mysite-watch-api` | unchanged (none) | none | none | existing read | none | none |
| `mysite-pair-collector` / `-archive` | none | none | none | unchanged | none | `pair_trading/` unchanged |

### `mysite-research-worker`

- Entry `python -m api.scripts.research_worker run` (no new top-level package). Windows: `deploy/start-research-worker.ps1`
  + `deploy/register-research-worker-task.ps1` (logon trigger, `wscript.exe //B //Nologo deploy\run-hidden.vbs`,
  Limited principal, `BelowNormal` priority, restart on failure, separate from `register-tasks.ps1`). Linux:
  `deploy/systemd/mysite-research-worker.service` (`Nice=10`, `MemoryMax=`, `0600 EnvironmentFile=`).
- Registered as a `WorkerSpec` (`mysite_research_worker`, plain-English metadata, `serves_sections=("/system",)`) so it
  can be paused by `system_toggles.json` like the other workers.
- Queue `api/data/experiments_queue.py` over `<SCREENER_DATA_ROOT>/state/experiments.sqlite3`: WAL,
  `synchronous=NORMAL`, `busy_timeout=15000`, `BEGIN IMMEDIATE` for every write, 8 jittered retries (same as
  `supervisor_store`), one short-lived connection per operation, no read transaction held across compute.
  Tables: `jobs(job_id, kind, params_json, params_sha256, knowledge_cutoff_utc, status ∈ {queued, claimed, done,
  failed, cancelled}, lease_owner, lease_expires_utc, attempts, created_utc, started_utc, finished_utc, result_json,
  error_code)`, `worker_heartbeat(worker_name, pid, started_utc, beat_utc, code_version)`. Claim = atomic
  `UPDATE … WHERE status='queued' OR lease expired` in one `BEGIN IMMEDIATE`; lease 10 min, renewed with the 15 s
  heartbeat; max 3 attempts.
- Step 1 job kinds: `lake_probe` (row counts, min/max `knowledge_ts_utc` per class, read latency) and
  `canary_selftest` (runs the canary contract against a temp lake). Nothing else.
- Worker DuckDB settings: `threads = max(1, cpu_count - 2)`, `memory_limit = '2GB'` (configurable),
  `temp_directory = lake/tmp/research-worker/`. The worker imports no HTTP client (guarded).

### Windows NTFS rules

N1. Data root on a local NTFS volume under `%LOCALAPPDATA%` (existing default); never a network share, OneDrive folder,
symlink or junction (`cache._validate_external_root` already refuses links/junctions and the checkout).
N2. Lake Parquet files are write-once: no process opens a committed lake file for write, and no `os.replace` targets
a lake file. Readers hold handles only for the duration of a query; the worker closes its connection between jobs.
N3. Only `lake_maintenance` deletes lake files (DuckLake cleanup with `older_than ≥ 7d`). A Windows sharing violation
(`PermissionError` / WinError 32) during cleanup is logged and retried on the next run, never forced and never fatal.
N4. Archive files are written through `cache._atomic_to_parquet` / `_atomic_write_bytes` (their 12-try `PermissionError`
retry applies) and only if the target does not exist.
N5. SQLite files (`catalog.sqlite3`, `experiments.sqlite3`) and their `-wal`/`-shm` siblings are never copied while
open; backups use the SQLite backup API. `deploy/migrate-data-root.ps1` (robocopy) must run with all services stopped
`[PLAN: verify the script enforces this; add a lake check if not]`.
N6. Each process has its own DuckDB `temp_directory`, emptied at process start.

### DuckDB multi-process rules

M1. No `.duckdb` database file exists in Step 1: every DuckDB connection is in-memory and attaches the lake through
`ducklake:sqlite:`.
M2. Exactly one lake **writer process**. `catalog_store` takes `lake/.writer.lock` (OS-level exclusive lock, pid +
acquired time; stale after 10 min with a dead pid) before attaching read-write; a second writer fails fast with
`LakeWriterBusy`. Inside the writer, a process-local lock serialises the supervisor threads; one DuckLake transaction
per ingest run, target < 5 s.
M3. Readers attach `READ_ONLY`; the API's `cache._connect()` thread-local connection never attaches the lake, and
`bar_store._connect()` is untouched.
M4. Writer connection in `mysite-api`: `threads = 1`, `memory_limit = '512MB'`, so lake jobs cannot starve HTTP
routes or the 15 s supervisor heartbeat.
M5. Versions pinned: `duckdb 1.5.5` (uv.lock) with DuckLake extension 1.0 / spec 1.0. `INSTALL ducklake` happens once
per machine; a missing extension makes lake datasets `unavailable` (`reason="ducklake_extension_missing"`) and makes
the canary **fail**, not skip.
M6. `[SPIKE]` before PLAN freezes: two processes (writer appending every 1 s, worker reading every 0.2 s) for 10 min
on Windows: zero failed commits after DuckLake's retries, zero reader errors, catalog WAL stays < 64 MB.

---

## (d) Zero-lookahead CI canary — `api/tests/tooling_guards/test_causal_canary.py`

**Registry.** `catalog_store.CAUSAL_READERS: dict[str, Callable]` lists every causal reader (Step 1: `as_of` with
`availability='observed'` and with `availability='exchange_close'`). AST completeness check: every public function in
`api/data/catalog_store.py` (and later modules named in a `CAUSAL_MODULES` tuple) whose signature has a parameter
named `t0`, `as_of` or `knowledge_cutoff` must be registered, or the guard fails.

**Fixture.** A temporary lake (real DuckLake + SQLite catalog under `tmp_path`, no network) seeded deterministically
(fixed seed) with, per class `bitemporal_alfred`, `immutable_snapshot`, `raw_exchange`: ≥ 3 series, ≥ 200 events,
revisions (some events with 2–4 knowledge rows), `missing` and `absent` rows, and knowledge timestamps exactly on the
`t0` grid. `t0` grid: 25 instants including the first and last knowledge timestamps, each exact knowledge timestamp
used, and ±1 µs around three of them.

**Perturbation contract.** For each `t0`, build a perturbed copy of the lake where only rows with
`effective_knowledge_ts > t0` change, all at once: (P1) multiply every such value by `1e6` and add 1; (P2) set half of
them to `NULL`/`missing`; (P3) insert new late revisions for events with `event_ts_utc ≤ t0`; (P4) insert new events
with `event_ts_utc > t0`; (P5) remove a random 20% of them (by rebuilding the copy, not by `DELETE` in a live lake);
(P6) duplicate some with a different `source_version`.

**Assertion.** For every registered reader `R` and every `t0`: `A = R(base, t0)`, `B = R(perturbed, t0)`, both
restricted to `event_ts_utc ≤ t0`:
1. identical `(series_id, event_ts_utc)` index, identical order;
2. identical null mask and `quality_flag`;
3. `max(|A.value − B.value|) == 0.0` over non-null cells, compared with exact float equality (no tolerance, no
   `isclose`);
4. `A` contains no `event_ts_utc > t0`.
`mutable_warning` series: `R` must raise `MutableSeriesError`.

**Non-vacuity.** (N1) a planted leaky reader that takes the latest row regardless of knowledge must fail assertion 3;
(N2) a planted reader that uses `<` instead of `≤` must fail on the boundary instants; (N3) an unregistered public
function with a `t0` parameter must fail the registry check; (N4) the fixture must contain ≥ 1 revision per class
whose `knowledge_ts_utc` lies strictly between two grid points (asserted). The test never calls `pytest.skip`; a
missing DuckLake extension is a failure. Runtime budget ≤ 60 s on CI.

---

## (e) Files, non-goals and the Hard Exit Gate

### Touched (Step 1)

New:
`api/data/catalog_store.py`, `api/data/lake.json`, `api/data/fred_alfred_adapter.py`, `api/data/hl_universe_adapter.py`,
`api/data/lake_ingest.py` (mirror, snapshot and universe ingest helpers used by the handlers),
`api/data/experiments_queue.py`, `api/scripts/research_worker.py`, `api/scripts/lake_backfill_ohlcv.py`,
`deploy/set-fred-key.ps1`, `deploy/start-research-worker.ps1`, `deploy/register-research-worker-task.ps1`,
`deploy/systemd/mysite-research-worker.service`, tests under `api/tests/data/` (`test_catalog_store.py`,
`test_fred_alfred_adapter.py`, `test_hl_universe_adapter.py`, `test_lake_ingest.py`, `test_experiments_queue.py`,
`test_research_worker.py`) and `api/tests/tooling_guards/test_causal_canary.py`.

Modified:
`api/data/dataset_registry.py` (domain `research_lake`, five `DatasetSpec`s, one `WorkerSpec`) `[POST-MERGE SYNC]`;
`api/data/supervisor_adapters.py` (five handlers + `build_default_handlers` entries) `[POST-MERGE SYNC]`;
`api/tests/tooling_guards/test_freshness_coverage_guards.py` (D-39 allowlist entries and the new lake-write guard only)
`[POST-MERGE SYNC]`; `deploy/start-api.ps1` (load `FRED_API_KEY`); `deploy/README.md`, `api/scripts/BOOTSTRAP.md`
(runbook sections); `.gitignore` only if a new local path needs it (all new paths are under the external data root).
`.github/workflows/ci.yml`: only if needed to pre-install the DuckLake extension (no schedule, no push; see Open
Questions). Process docs (`decisions.md`, `north-star.md`, `architecture.md`, `current-state.md`) change only at
UPDATE PROCESS after D-39 is approved.

### Strictly untouched

`api/data/cache.py`; `api/data/ccxt_adapter.py`; `api/data/freshness.py`; `api/data/refresh_worker.py`;
`api/data/supervisor_store.py` (schema v1 unchanged); `api/data/staging_quarantine.py` (called, not changed);
`api/data/freshness_supervisor.py` `[POST-MERGE SYNC: slice A edits 1078-1094]`; `api/data/fred_adapter.py`;
`api/data/etf_flows_adapter.py`; `api/data/defillama_adapter.py`; `api/data/growthepie_adapter.py`;
`api/data/l2beat_adapter.py`; `api/scripts/snapshot_chain_growth.py`; `api/data/hyperliquid_narrative_adapter.py`;
`api/data/attention/**`; `api/data/pair_trading/**` (incl. `bar_store.py`, `budget.py`, `identity.py`);
`api/data/perp/**`; `api/data/direction_store.py`; `api/data/htf_*`; all `api/routers/**`, `api/models/**`,
`api/analytics/**`; all of `web/**` (incl. `web/lib/__tests__/freshness-coverage-guard.test.ts`);
`deploy/register-tasks.ps1`, `deploy/watch-api.ps1`, `api/scripts/probe_api_health.py`; every other tooling guard.

### Step 1 non-goals

Series Catalog API or any router/endpoint for the lake; Polars or any transform; charting, Quant Mode, `/backtest`,
`/research`; backtesting, CPCV/DSR, trial ledger; AI discovery; execution (`mysite-exec`); DuckDB 2.0 / DuckLake 1.1
upgrade; PostgreSQL catalog; migrating or rewriting any existing store or cache; changing the Screener's 200-bar cache,
`gap-replaced` behaviour or refresh path; Pair Trading deep storage or pruning changes; 1m bars, tick or L2 data;
HIP-3 DEX universes; raw-payload archiving for ETF/DefiLlama/on-chain (parsed-cache snapshots only); watchdog probing of
the research worker; any web change; recording D-39..D-42 before owner approval.

### Prerequisite (roadmap §1.1, before EXECUTE)

Clean baseline on `main`: the nine residual pytest failures and the Windows `bash` PATH guard failure named in
`current-state.md` are fixed or recorded as a saved baseline (D-28 gate), so Step 1's gates are judged against a
known suite.

### Hard Exit Gate (all must pass; numbers are measured, not estimated)

| Gate | Test | Pass condition |
|---|---|---|
| G1 Schema | `test_catalog_store.py::test_schema_exact` | The three observation tables have exactly the six columns, names, order and types above; `series_registry.vintage_class` values ⊆ the four classes; writer rejects any other class or `quality_flag` (one negative case each). |
| G2 Append-only | `test_catalog_store.py` | Same payload twice ⇒ 0 new rows; one changed value ⇒ exactly 1 new row with later `knowledge_ts_utc`, old row intact; dropped value ⇒ 1 `absent` row; `lake_maintenance` compaction leaves the row-multiset SHA-256 of each table unchanged; new guard finds 0 `UPDATE/DELETE/COPY TO/write_parquet/ducklake:` outside `catalog_store.py` and fails red on a planted file. |
| G3 ALFRED | `test_fred_alfred_adapter.py` (recorded JSON fixtures, `deny_network`) | For WALCL and RRPONTSYD fixtures, `as_of(t0)` equals the fixture value whose real-time period contains `t0 − 1 day` for 100% of sampled `(date, t0)` pairs; paging over 100 000 rows tested; `"."` ⇒ `NULL` + `missing`; no key ⇒ `unavailable/fred_key_missing` and `fred_liquidity` output byte-identical to baseline. |
| G4 Deep OHLCV | `test_lake_ingest.py` (fake exchange, fixed clock) | Simulated 72 h of 15m refreshes incl. one forced `gap-replaced` event: lake holds all 288 closed 15m bars × 5 fields with 0 duplicates and the gap preserved as a gap; the UI cache file still has ≤ 200 rows and is byte-identical to a run with `catalog_mode=off`; forming bars never enter the lake. |
| G5 Snapshots + audit | `test_lake_ingest.py` | Second run on the same UTC day writes nothing (file mtime and sha256 unchanged); manifest sha256 matches; each feed gets `first_seen_audit` rows; a revised fixture value ⇒ `revision_count` +1 and one new lake row. |
| G6 Universe | `test_hl_universe_adapter.py` (recorded fixture with ≥ 2 `isDelisted: true` entries) | Every universe entry, delisted included, appears with `listed` 1.0/0.0; a name removed next day ⇒ `absent`; raw archive write-once; `hyperliquid_narrative_adapter.parse_tickers` output on the same fixture unchanged (still excludes delisted). |
| G7 Isolation | `test_research_worker.py` + static guard | Worker and queue modules contain no reference to `supervisor.sqlite3`, `SupervisorStore`, `direction_store`, `history.sqlite3` or any network import (guard fails red on a planted reference); two-process test (writer + worker, 120 s, fixed seed): 0 failed commits, 0 reader errors, 0 `database is locked` surfaced, every queued `lake_probe` done exactly once, lease takeover after a killed worker within 11 min of fake clock. |
| G8 NTFS | `test_catalog_store.py` (Windows marker on the PC; injected `PermissionError` on Linux CI) | A file held open by a reader is not deleted by cleanup, no exception escapes, and it is deleted on the next run after release; archive writes go through `cache._atomic_*` (static check). |
| G9 Canary | `test_causal_canary.py` | All assertions in (d) pass with max diff exactly `0.0`; N1–N4 each fail red as specified; never skipped; ≤ 60 s. |
| G10 Guards | full `api/tests/tooling_guards/` + `pnpm --filter web test -- freshness-coverage-guard` | All green; the only diff in `test_freshness_coverage_guards.py` is the D-39 allowlist entries and the new lake-write guard; `LEGACY_*` allowlists unchanged; web guard file unchanged. |
| G11 Rollback | `test_lake_rollback.py` | With `catalog_mode=off`, and again with `lake/` deleted, JSON responses of every page router in `PAGE_ROUTER_CONTRACTS` (seeded E2E cache) and `/api/freshness/summary` (excluding the new `research_lake` domain entry) are byte-identical to a pre-Step-1 baseline fixture. |
| G12 No page change | Playwright `freshness-all-pages.spec.ts`, Vitest | Same pass counts as the pre-Step-1 baseline; zero changed files under `web/`. |
| G13 Live soak (PC, owner-observed) | 72 h with `catalog_mode=on` | `mysite-watch-api` restarts of `mysite-api`: 0 attributable to lake jobs; `supervisor_heartbeat` max gap < 60 s; lake job p95 duration < 30 s (maintenance < 5 min); lake size growth within the budget above. |

---

## Open Questions (owner: j)

1. **FRED API key** for ALFRED (free, DPAPI-stored): approve? Without it b1 ships disabled.
2. **CI and the DuckLake extension:** allow a `ci.yml` step that pre-installs the pinned extension (no schedule, no
   push), or vendor it? The canary must not skip.
3. **Raw payloads** for Farside, DefiLlama and on-chain: Step 1 snapshots the parsed caches (adapters untouched), so
   on-chain drift older than 14 days stays unseen. Accept, or allow small adapter changes to expose raw bytes?
4. **New supervisor domain `research_lake`** (shown on `/system` only): acceptable, or should lake jobs report under
   existing domains (which would change those pages' freshness strips)?
5. **`exchange_close` availability policy** for backfilled exchange bars (treat a bar as known 60 s after close):
   accept as an explicit, opt-in assumption, or keep only `observed` knowledge times?
6. **Research worker in Step 1** (brief) vs the roadmap's "single allowlisted catalog_store.py": keep the separate
   named `experiments_queue.py` entry (recommended)?
