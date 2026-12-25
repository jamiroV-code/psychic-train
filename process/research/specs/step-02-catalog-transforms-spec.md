---
name: research:step-02-catalog-transforms-spec
description: "Step 2 SPEC of the quant-platform roadmap: a unified cross-module Series Catalog API (GET /api/catalog/series, POST /api/catalog/query with typed transform inputs and viewport-aware OHLC / Min-Max / optional LTTB decimation) and a composable Python transform library (api/analytics/transforms/) with a hard feature / study / diagnostic split, exact window and gap rules, a Polars/Arrow execution path, dependency pins and the Step 2 hard exit gate."
keywords: step 2, series catalog, catalog api, page router contracts, chart health, decimation, min-max envelope, lttb, ohlc buckets, transforms, causal, retrospective, robust z-score, mad, percentile mid-rank, kalman beta, fisher z, page-hinkley, adwin, cusum, garman-klass, parkinson, yang-zhang, drawdown, event study, ccf, pre-whitening, block bootstrap, regime heatmap, distance correlation, ksg mutual information, pelt, matrix profile, polars, arrow, river, ruptures, stumpy, dcor, lake gate
date: 09-12-26
revision: r3 (09-12-26) — validator r2 PASS; 2 MEDIUM cleanups (event_composite warm-up per role, A2 hash-before-write). r2: owner review r1 (3 CRITICAL, 6 HIGH, 2 MEDIUM) patched and owner decisions 1–5 recorded; see "Owner decisions" and "Review log"
status: VALIDATED-DRAFT (SYNCED to main 40987387, 22-12-26). No PLAN, no code. Depends on Step 1 (step-01-bitemporal-lakehouse-spec.md r5, VALIDATED-DRAFT, incl. addendum A2) and D-39.
---

# Step 2: Series Catalog API and composable transform library

**STATUS: VALIDATED-DRAFT (SYNCED to main 40987387, 22-12-26)** — validator r2 PASS (0 CRITICAL, 0 HIGH); r3 applies its two
MEDIUM cleanups. No PLAN, no code. The former POST-MERGE SYNC tags were re-read on main 40987387 on 22-12-26 and are closed.

## Summary

Step 2 adds two server-side layers and no page change. (1) A thin **Series Catalog API**
(`api/routers/catalog.py`) indexes the series the site already holds, the Step 1 lake series first, under the Step 1
`series_id` grammar, and serves any set of them through one query endpoint as compact columnar arrays with per-series
`ChartHealth`, user markers and viewport-aware decimation that never hides a spike. (2) A **transform library**
(`api/analytics/transforms/`) in which every op has a class: **feature** (causal, per-bar, prefix-invariant, the only
class a backtest may use, covered automatically by Step 1's causal canary), **study** (`event_composite`: causal at a
cutoff, never a feature) or **diagnostic** (retrospective, badge `RETROSPECTIVE · EXPLORATORY ONLY`, runs only in
`mysite-research-worker`, mechanically blocked from any feature pipeline). Step 2 writes nothing to the lake (Step 5
Q2 = A).

**Sources, in conflict order:** (1) `main` at `916f1a58` (09-12-26); (2) `process/context/*`, Step 1 SPEC r5,
`api/tests/tooling_guards/` (`test_freshness_coverage_guards.py`, `test_tooling_isolation.py`,
`test_perp_label_scope.py`); (3) roadmap §3, §4.1, §8.2–8.3 only (formula images in the roadmap file did not render;
formulas below are the standard published definitions, pinned by reference tests). Code read:
`api/analytics/onchain/comparison.py`, `api/analytics/htf_evidence.py`, `api/analytics/pair_trading/co_movement.py`,
`api/routers/chart_markers.py` (+ `api/models/chart_markers.py`), `api/analytics/chart_health.py`,
`api/models/screener.py` (`ChartHealth`), `api/analytics/regime/components.py` (function list),
`api/analytics/direction_sources.py` (`build_catalogue`), `api/data/cache.py` (readers, `_atomic_write_bytes`),
`api/data/dataset_registry.py`, `api/main.py`, `api/pyproject.toml`, `api/uv.lock`. Cross-spec: Step 5 r3
(`claude/quant-step5-backtest-spec`, `3c3cee94`).

**Markers:** `[SYNCED 22-12-26]` = Narrative or Pair Trading detail re-read on main 40987387. `[STEP-5 SYNC]` = a
contract Step 5 PLAN must align with. `[SPIKE]` = an external library behaviour PLAN proves with a throwaway test
first. `[PLAN VERIFY]` = a repo fact PLAN confirms by reading one named function before relying on it.

**Out of scope (later steps):** Step 3–4 frontend charting, pane sync, Quant Mode, saved workspaces, keyboard flows,
any `web/` change; Step 5+ backtesting, labeling, CV/DSR, AI discovery, execution.

---

## Facts on `main` that shape Step 2

| # | Fact (file) | Consequence |
|---|---|---|
| F1 | `comparison.rolling_z_score`: EMA28 first, then trailing 180-point window `min_periods=180`, `ddof=1`; `std` NaN or `≤ 1e-12` ⇒ `0.0` (exact there: zero sample std means every window value equals the mean); `_clean` maps NaN/inf to `None`; nothing back-filled; a late series is flagged `rebased_late`. | Blueprint: trailing windows, explicit `None`, no back-fill. The flat guard does **not** carry over unchanged to robust scales (b, `robust_z`). |
| F2 | `htf_evidence.normalized(raw, eligibility, window=1460, minimum=365, lower=False)`: prior positions `[max(eligible, i−window), i)`, `n` = finite count, requires `n ≥ minimum` and `n ≥ 0.90·(i−lo)`; `p = (#prior < x + 0.5·#prior == x)/n`; output `2p−1` (or `1−2p`). | Generalised as `pct_rank` with bit-exact parity in `signed` mode. |
| F3 | `co_movement`: log return only between consecutive bars; pairwise deletion; `ddof = n−1`; coverage `bars_used·5 ≥ bars_expected·4`; `r` clipped to [−1, 1]; Fisher-z CI `tanh(atanh r ± 1.96/√(n−3))` for `n > 3`, `[r, r]` when `|r| = 1`; zero variance ⇒ unavailable; rolling history via `np.cumsum`; beta `s_xb/s_bb`. Reads `pair_trading/bar_store` `[SYNCED 22-12-26]`. | Generalised as `fisher_corr` + `kalman_beta` with parity tests. |
| F4 | `chart_markers`: global user markers, ≤ 128, exact UTC ms, `store.read_chart_markers()`; router in `UTILITY_ROUTERS`. | Catalog reads markers through the store; marker router untouched. User markers are hindsight inputs (b, studies). |
| F5 | Guard: every `api/routers/` file is in `PAGE_ROUTER_CONTRACTS` or `UTILITY_ROUTERS`; contract `domains` must be registered and `health_files` must contain `ChartHealth`/`chart_health`; connect allowlists; no raw `os.replace(`/`.to_parquet(` outside `cache.py`. `test_tooling_isolation.py` forbids tooling packages in `pyproject.toml`/`uv.lock` and pins wheel packages; `test_perp_label_scope.py` scans for banned label tokens. | `catalog.py` gets a page contract; the whole guard suite must stay green (S2-G1). |
| F6 | `ChartHealth` (`api/models/screener.py`) and `chart_health.chart_health_for_status(status, …, dataset_id=…)` exist. | Per-series health reuses them unchanged. |
| F7 | Step 1 r5: `catalog_store.as_of(series_ids, t0, *, ingest_cutoff, start, availability)`, `latest()` (not causal), `series_registry`, `CAUSAL_READERS`, a `CAUSAL_MODULES` tuple read by the canary; `mysite-research-worker` + `experiments_queue.py`; worker never opens `cache/`. **Addendum A2 / M7:** every in-process DuckDB lake connection goes through `catalog_store` under a per-process shared/exclusive lake gate; maintenance drains readers before its Python `sqlite3` window; a blocked reader gets `LakeBusy` after 5 s; matrix row for Step 2 catalog reads. | Catalog reads hold the shared gate; `LakeBusy` ⇒ `state="unavailable"`, reason `lake_maintenance`. |
| F8 | Python 3.12; universal `uv.lock` (has `python_full_version >= '3.14'` forks) with `numpy 2.5.3`, `pandas 3.0.6`, `scipy 1.18.1`, `statsmodels 0.15.0`, `pyarrow 25.0.1`, `duckdb 1.5.5` (moves to 2.0.1 in its own PR before Step 1, owner 25-12-26; on 2.0 Polars output comes from `con.sql(q).pl()`, never `execute(q).pl()`, which 2.0 removed), `narwhals`; no `polars`, `numba`, `river`, `ruptures`, `stumpy`, `dcor`. | New pins in (c). |
| F9 | PyPI (read 09-12-26): `polars 2.2.0` (MIT; 2.x uses `min_samples=`, `to_numpy(allow_copy=)`); `river 0.27.0` (BSD-3); `ruptures 1.1.10` (BSD-2, `<3.14`); `stumpy 1.14.1` (BSD-3, `numba>=0.61.2`); `numba 0.68.1` (`numpy<2.6`); `llvmlite 0.50.0`; `dcor 0.7` (**MIT**, verified). | Pins in (c). |
| F10 | Registered datasets used here (all present in `dataset_registry.py` on `main`): `screener_ohlcv` (l.212), `fred_liquidity` (l.276), `defillama_stablecoins` (l.292), `liqtide` (l.307), `regime_composite` (l.322), `htf_evidence` (l.339), `narrative_proxies` (l.373), `onchain_growth` (l.403), `perp_positioning` (l.418), `pair_trading_collector` (l.449). `direction_sources.build_catalogue()` returns **current single observations** per period (last closed close/change/SMA/RSI), not history; historical lane balances live only in `direction/history.sqlite3` (sole opener `direction_store.py`). | Direction is not indexed in Step 2 (owner decision 3). |
| F11 | Step 5 r3: its own `api/analytics/backtest/transforms.py` registry (`log_return`, `rolling_zscore`, `spread`, `rolling_beta`, `threshold_band`), and its gate G1 requires that a subprocess `import api.main` leaves `polars` and `api.analytics.backtest.*` (except `spec`) out of `sys.modules`. | `[STEP-5 SYNC]`: one registry (b); the catalog imports Polars lazily (S2-G10). |

---

## (a) Unified Cross-Module Series Catalog API

### Files and contract

- `api/routers/catalog.py`: thin router, `prefix="/api/catalog"`, registered in `api/main.py`.
- `api/models/catalog.py`: strict Pydantic models (`extra="forbid"`), imports and embeds `ChartHealth`.
- `api/analytics/catalog/`: `registry.py` (sources, index), `sources.py` (one `CatalogSource` per domain), `query.py`
  (validate → read → transform → trim → decimate), `decimate.py`, `jobs.py` (diagnostic jobs, A2).
- Guard entry (the only change to `PAGE_ROUTER_CONTRACTS`):
  `"catalog.py": {"domains": CATALOG_DOMAINS, "health_files": ("models/catalog.py",)}`; `CATALOG_DOMAINS` is a literal
  tuple equal to the set of domains with a registered `CatalogSource` (S2-G1 checks both directions).
- The router opens no database, file or network itself. Lake reads go only through `catalog_store` context managers
  that hold the Step 1 **shared lake gate** (M7) for the life of each DuckDB lake connection; `LakeBusy` ⇒ the series
  returns `state="unavailable"`, reason `lake_maintenance`. Other reads use each domain's existing reader; freshness
  uses `chart_health_for_status`; markers use `api.data.chart_markers.read_chart_markers`. All compute runs in
  `run_in_threadpool`. `polars` and every `api.analytics.transforms` module are imported **inside** request handling,
  not at module import (Step 5 G1, S2-G10).

### Series identity

Step 1 grammar `{family}:{source_id}:{instrument}:{interval}:{field}`, regex
`^[a-z0-9_]+:[a-z0-9-]+:[A-Za-z0-9._-]+:(15m|1h|4h|8h|1d|1w|-):[a-z0-9_]+$` (Step 1's plus `1w`, which exists only as a
derived catalog series). In-house derived series use `source_id = justowling`. An **`ohlc_group`** is the first four
segments of a series whose five siblings `…:{open,high,low,close,volume}` all exist with one cadence
(e.g. `ohlcv:hyperliquid-perp:BTC:4h`). **One id, one entry:** when the lake holds a `series_id` and its dataset is on,
the lake copy is canonical; otherwise the same id is served from the existing cache reader as `mutable_warning`.
Turning the lake off never removes a series, it only downgrades its vintage class.

### Step 2 source inventory

| Domain | Source (read-only) | Series (examples) | Vintage class | `dataset_id` (F10) |
|---|---|---|---|---|
| `screener` | lake `ohlcv:hyperliquid-perp:*`; else `cache.read_ohlcv` | group `ohlcv:hyperliquid-perp:BTC:4h` | `raw_exchange` / `mutable_warning` | `screener_ohlcv` |
| `regime` | lake `macro:fred:*`; else `cache.read_liquidity_series`; derived via `components.build_net_liquidity`, `build_stablecoin_supply`, `build_broad_dollar`, `build_rrp_release`, `build_etf_flows`, all through the caches (see "Audit fixes", 24-12-26) | `macro:fred:WALCL:-:value`, `regime:justowling:net_liquidity:1d:value` | `bitemporal_alfred` / `mutable_warning` | `fred_liquidity`, `defillama_stablecoins`, `liqtide`, `regime_composite` |
| `bitcoin_context` | `htf_store.load_dataset()` raw factors; normalised via `htf_evidence.normalized` | `htf:justowling:BTC:1d:mvrv`, `…:mvrv_rank` | `mutable_warning` | `htf_evidence` |
| `onchain` | lake `onchain:*`; else `cache.read_onchain_series`; derived via `comparison.build_comparison_series` | `onchain:growthepie:base:1d:active_addresses`, `onchain_cmp:justowling:base:1d:rolling_z_180_ema28` | `immutable_snapshot` / `mutable_warning` | `onchain_growth` |
| `perp` | lake `funding:*`, `perp:hyperliquid:*` (Step 1 b5); else the same ids from `daily_store.read_events` / `snapshot_scan` | `funding:binance:BTC:-:rate`, `perp:hyperliquid:ETH:1d:impact_spread_bps` | lake classes / `mutable_warning` | `perp_positioning` |
| `research_lake` | lake `universe:*`, `flows:*`, `stablecoins:*` | `universe:hyperliquid-perp:LOOM:-:listed` | lake classes | Step 1 lake datasets |
| `narrative` | `cache.read_narrative_series(source, category_id)` for `source` in `pytrends`, `pytrends-blended`, `coingecko`, `coingecko-narrative`; `cache.read_exchange_series(category_id)` | `narrative:pytrends-blended:<category_id>:1d:raw_value`, `narrative:exchange:<category_id>:1d:volume_share`, `…:1d:new_listing_count` `[SYNCED 22-12-26]`. Never `normalized_value` (null on main) | `mutable_warning` | `narrative_proxies` `[SYNCED 14-12-26: dataset_registry.py:373, log S2-03]` |
| `pair_trading` | `bar_store` USD bars, `co_movement` rolling r | group `pt_bars:<source_id>:<coin_id>:1d:{open,high,low,close,volume}` (also `15m`, `1h`; `1m` is not indexed: not in the grammar), `co_movement:justowling:<coin_id>:1d:r_btc`; `source_id` as stored (today `binance-spot`, `bybit-spot`), `coin_id` = CoinGecko id, retention per `bar_store.RETENTION` `[SYNCED 22-12-26]` | `mutable_warning` | `pair_trading_collector` `[SYNCED 14-12-26: dataset_registry.py:449, observe_only, log S2-04]` |
| `direction`, `equities`, `pairs`, `attention` | **Not indexed in Step 2** (owner decision 3). Historical direction balances need a later `direction_store.read_events` contract under D-40 and `test_perp_label_scope.py`. | — | — | — |

Every `CatalogSource` implements `list_series() -> list[SeriesMeta]` and
`read(series_ids, from_ms, to_ms, *, warmup_points, as_of_ms, ingest_cutoff, availability) -> pl.DataFrame[ts_ms, value, known_ms]`
and passes the deny-network fixture (S2-G2). Sources never write, fetch or trigger a refresh.

### `GET /api/catalog/series`

Query: `q` (case-insensitive substring of `series_id`/`display_name`, ≤ 64 chars), `domain`, `vintage_class`,
`family`, `limit` (1–500, default 200), `cursor` (opaque, stable sort by `series_id`). Response
`CatalogSeriesList{generated_at, series: [SeriesMeta], next_cursor}`:

| Field | Type | Rule |
|---|---|---|
| `series_id` | str | Grammar above. |
| `domain` | str | One of `CATALOG_DOMAINS`. |
| `display_name`, `unit` | str | Plain English, no `BANNED_COPY_RE` token. |
| `cadence` | `15m│1h│4h│8h│1d│1w│event` | `event` for `interval = '-'`. |
| `default_scale` | `linear│log│percent│bps│zscore│rank_0_100` | Per source. |
| `vintage_class` | Step 1 closed set | Lake class when served from the lake, else `mutable_warning`. |
| `causal_availability_rule` | `as_of_knowledge_ts│exchange_close_backfill_opt_in│not_causal_mutable` | `exchange_close_backfill_opt_in` only for lake `raw_exchange` series with `interval ≠ '-'` (Step 1 read rule 4). |
| `first_event_ms`, `last_event_ms` | int │ null | Lake: catalog min/max `event_ts_utc`; others: reader span. |
| `dataset_id` | str | Registered `DatasetSpec` (F10). |
| `freshness` | `ChartHealth` | `chart_health_for_status(dataset state, dataset_id=…)`. |
| `source_kind` | `lake│cache│page_analytics` | |
| `ohlc_group` | str │ null | Set on each of the five siblings. |

Index rebuilt at most every 60 s in-process (keyed by the lake's max `run_seq` and source generations); p95 ≤ 300 ms
on a 2,000-series fixture.

### `POST /api/catalog/query`

Body ≤ 64 KiB (bounded stream read, as `chart_markers._bounded_body`), strict model:

```
{ "from_ms": int, "to_ms": int,                    # UTC epoch ms, from < to, span ≤ 20 years
  "viewport_px": int,                              # 50–4096
  "as_of_ms": int | null,                          # knowledge cutoff; null = latest knowledge (display only)
  "ingest_cutoff": int | null,                     # Step 1 run_seq cutoff
  "panes": [ { "pane_id": str,
               "series": [ { "ref_id": str,
                             "kind": "line" | "ohlc",
                             "series_id": str | null,          # required when kind = "line"
                             "ohlc_group": str | null,         # required when kind = "ohlc"
                             "availability": "observed" | "exchange_close",   # default "observed"
                             "transforms": [ { "op": str,
                                               "inputs": { "<role>": "<series_id>" } | null,   # secondary roles, per step
                                               ...params } ],                                   # ≤ 6, left to right
                             "decimation": "auto" | "minmax" | "ohlc" | "lttb" | "none" } ] } ] }
```

Validation (all ⇒ 422 unless noted): ≤ 8 panes, ≤ 6 series per pane, ≤ 24 series and ≤ 48 distinct read series per
request (bound inputs included), ≤ 2,000,000 native points read (incl. warm-up, else `budget-exceeded`); body > 64 KiB
⇒ 413; unknown op/param or extra field; `series_id` and `ohlc_group` both or neither set, or the wrong one for `kind`;
an `ohlc_group` whose five siblings are not all present with one cadence; a missing or unknown role in `inputs`; an
op whose `input_kind` differs from the chain's current kind (`kind-mismatch`); a terminal op (below) that is not
last; `availability="exchange_close"` on a series whose rule is not `exchange_close_backfill_opt_in`
(`availability-not-allowed`); `decimation` `minmax`/`lttb` on an OHLC output or `ohlc` on a line output.

**Reading.** With `as_of_ms` set, every read series (primary and bound inputs) goes through
`catalog_store.as_of(…, t0=as_of_ms, ingest_cutoff, availability)` with the request's per-series `availability`; a
`mutable_warning` series in such a request returns `state="refused_mutable"`, no data. With `as_of_ms = null`, lake
series use `latest()`, `availability` must be `observed`, and the response says `as_of_mode="latest"`. For
`kind="ohlc"` the five siblings are read together and aligned on `event_ts`; a bar is valid only if `open, high, low,
close > 0`, `high ≥ max(open, close, low)` and `low ≤ min(open, close)` (volume ≥ 0 or null); an invalid or
incomplete bar becomes a null bar, never a partial one. Bound inputs are read with the same `as_of_ms`,
`ingest_cutoff` and grid as the primary series; transforms on a bound input are not supported in Step 2 (request it
as its own series instead).

**Kinds and roles.** The chain's current value starts as the requested series (`line`) or OHLC bars (`ohlc`). Each op
declares `input_roles` (first role = the current value; the others bound in `inputs`), `input_kind` and
`output_kind`; `vol_*` change `ohlc → line`; every other op is `line → line`. **Terminal ops** (`markers`,
`lag_profile`, `matrix`, `fan`, `segments` outputs) must be last; for a marker op the response series carries the
values of the chain before it and the markers go to `markers` with the series' `ref_id`.

Response `CatalogQueryResponse`:

```
{ "generated_at", "request_sha256", "as_of_mode": "as_of" | "latest", "as_of_ms", "ingest_cutoff",
  "panes": [ { "pane_id", "series": [ {
      "ref_id", "series_id" | "ohlc_group", "kind": "line" | "ohlc",
      "state": "ok" | "empty" | "unavailable" | "refused_mutable" | "queued" | "failed",
      "job_id": str | null,                                     # diagnostics only (A2)
      "timestamps_ms": [int],                                   # strictly increasing, within [from_ms, to_ms]
      "values": [float | null] | null,                          # kind = line
      "ohlc": {"open": [...], "high": [...], "low": [...], "close": [...], "volume": [...]} | null,
      "gap_flags": [bool],                                      # a gap lies before this point or inside its bucket
      "as_of_dates": [str | null],                              # ISO Z; rule below; null for mutable series
      "transform_chain": [ {op, version, op_class, inputs, params} ], "causal": bool,
      "badge": null | "RETROSPECTIVE · EXPLORATORY ONLY",
      "decimation": {"method": "none" | "ohlc" | "minmax" | "lttb", "bucket_ms": int | null,
                     "native_points": int, "output_points": int},
      "extras": { "aligned": { "<name>": [float | null] },     # same length as timestamps_ms
                  "static":  { ... } } | null,                  # bands constants, CI per lag, matrices, fans, segments
      "anchor_ms": int | null,                                  # path-dependent ops (c)
      "chart_health": ChartHealth } ] } ],
  "markers": [ {"timestamp_ms": int, "kind": "user" | "change_point" | "event", "label": str | null,
                "ref_id": str | null, "op": str | null} ] }                        # ≤ 512, sorted
```

All arrays of one series have equal length; NaN, ±inf and missing values are `null`. `chart_health` = dataset health
(F6) plus series reasons in fixed order: `vintage-mutable`, `gaps-in-window`, `warmup-short`, `robust-scale-fallback`,
`decimated`, `lake_maintenance`, `budget-exceeded`.

**`as_of_dates` rule (never understated).** A native point's date is its row's `effective_knowledge_ts`. A transform
output point's date is the running maximum of `effective_knowledge_ts` over every input row (all roles) at or before
its timestamp. An OHLC bucket's date is the maximum over all bars and all five fields in the bucket; a Min-Max or LTTB
point keeps the date of the original point it is.

**Execution order (invariant):** read native rows for `[from_ms − warmup, to_ms]` → reindex to the cadence grid
(regular cadences) → chain at native resolution → trim to `[from_ms, to_ms]` → decimate. Transforms never run on
decimated data. A process-wide semaphore allows 2 concurrent queries.

### Decimation (`api/analytics/catalog/decimate.py`)

- **Trigger:** native points `N`; `minmax`/`ohlc` decimate only when `N > 2·viewport_px`, `lttb` only when
  `N > viewport_px`; otherwise `method="none"`.
- **Bucket grid:** `bucket_ms = ceil((to_ms − from_ms)/viewport_px)`, rounded up to a multiple of the native step
  (regular cadences) and, at ≥ 1 day, to whole UTC days; buckets aligned to epoch multiples so panning never re-buckets
  overlapping data.
- **Exact OHLC buckets:** open = first valid bar's open, high = max high, low = min low, close = last valid bar's close,
  volume = sum; timestamp = bucket start; an empty bucket emits nothing and flags the next one; equal to a pandas
  `resample(origin="epoch")` first/max/min/last/sum reference, bit for bit.
- **Min-Max Envelope** (`auto` for every line output): per bucket emit the minimum and maximum of `values` at their
  original timestamps, chronological (one point if they coincide); an all-null bucket emits nothing and flags the
  next point.
- **LTTB:** only on explicit request, never by `auto`; per contiguous non-null segment (first and last kept); output
  ≤ `viewport_px`.
- **Aligned extras:** the indices are chosen from `values` only; every `extras.aligned` array is sampled at exactly
  those indices, so lengths stay equal (band and CI extremes between chosen points are not preserved, and the
  response says `decimated`). `extras.static` is never decimated.
- Zooming in is a new request; `native_points` tells the client (Step 3–4) when it has full resolution.

### Amendment A2 (diagnostic jobs in `mysite-research-worker`)

Retrospective diagnostics use numba (`stumpy`, `dcor`) and super-linear algorithms; inside `mysite-api` they risk JIT
stalls that trip `mysite-watch-api`. They run only in the worker:

1. **Liveness first.** Before enqueuing, the catalog checks that the worker system is active in `system_toggles`
   and that `worker_heartbeat.beat_utc` is ≤ 60 s old; otherwise the series returns `state="unavailable"`, reason
   `research_worker_off` or `research_worker_offline`. Nothing is enqueued.
2. **Hash before write.** The API serialises the inputs to Arrow IPC **in memory**, computes `input_sha256` on those
   bytes and `params_sha256` = SHA-256 of op, `version`, params and `input_sha256`. Nothing is written to disk yet.
3. **Dedup including in-flight, then write.** In one `BEGIN IMMEDIATE`, an existing `queued`, `claimed` or `done` job
   with that `params_sha256` is returned and no file is written (a `failed` job may be retried once per hour). Only
   when a new job row is actually inserted does the API write `<SCREENER_DATA_ROOT>/state/research/job_blobs/<job_id>/in.arrow`
   (write-once, `cache._atomic_write_bytes`); the row stays `pending_input` (new `jobs.status` value, schema v2) until the file is written and its
   `sha256` re-checked, then becomes `queued` in a second short transaction. If the write fails or the insert loses a
   race (unique `params_sha256` among non-failed jobs), the row is rolled back or marked `failed` and the folder is
   unlinked, so repeated requests never leave orphan files. The worker writes `out.arrow` the same way and verifies
   `in.arrow`'s `sha256` before computing. `experiments.sqlite3` stores only `job_files(job_id, role ∈ {in, out},
   rel_path, bytes, sha256)` (schema v1 → v2, additive). Caps: 8 MiB per file; when `job_blobs/` exceeds 2 GiB the
   catalog returns `state="unavailable"`, reason `job_storage_full`. Worker housekeeping also deletes any
   `job_blobs/<job_id>/` folder with no `queued`/`claimed`/`done` row older than 1 hour.
4. **Polling.** The query returns `state="queued"` + `job_id` (canonical UUID4); `GET /api/catalog/jobs/{job_id}`
   validates the id with `^[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$` (else 422) and
   returns status and, when done, the same series object.
5. **Housekeeping.** The worker deletes job rows and blob folders older than 7 days (folder by folder, NTFS rules N1–N6
   of Step 1).
6. **Isolation unchanged.** The worker still never opens `cache/`, `supervisor.sqlite3` or `direction/history.sqlite3`
   and makes no network call; it reads only its `in.arrow` and the lake `READ_ONLY`.

This amends Step 1's process matrix (recorded in Step 1 r5's `mysite-api` row): the catalog router enqueues and reads
jobs through `experiments_queue.py` (already the named D-39 allowlist entry; no allowlist change) and writes only
`state/research/job_blobs/<job_id>/in.arrow`.

---

## (b) Composable transform library (`api/analytics/transforms/`)

### Structure and metadata

```
api/analytics/transforms/
  base.py           TransformSpec, TransformResult, shared gap/window helpers
  registry.py       TRANSFORMS (diagnostic entries reference modules by dotted path, imported lazily)
  pipeline.py       run_chain(...), feature_pipeline(...), as_of_transformed(...), CAUSAL_READERS
  causal/           robust_z.py, pct_rank.py, corr.py, kalman.py, drift.py, volatility.py, drawdown.py, event_composite.py
  retrospective/    ccf.py, regime_heatmap.py, dependence.py, pelt.py, matrix_profile.py
```

`TransformSpec(op, version, op_class ∈ {feature, study, diagnostic}, causal: bool | "per_trigger", input_roles:
tuple[str, ...], input_kind ∈ {line, ohlc}, output_kind ∈ {line, markers, lag_profile, matrix, fan, segments},
output_fields: tuple[str, ...], params_model, min_periods(params), warmup_points(params), cost_class ∈ {inline,
worker}, badge)`.

| Class | Rules |
|---|---|
| `feature` | `causal=True`; module under `causal/`; `inline`; per-bar output on the input grid (markers ops also emit a per-bar 0/1 `alarm` field); satisfies M6; the **only** class `feature_pipeline` accepts. |
| `study` | `event_composite` only; module under `causal/`; `inline`; output is a fan, not a per-bar series; never in `feature_pipeline`; exempt from M6; tested by cutoff invariance (S2-G7b). `causal` is decided per request: `true` only when every trigger is a causal expression; user-marker or explicit-timestamp triggers make the result `causal=false` with the badge. |
| `diagnostic` | `causal=False`; module under `retrospective/`; `worker`; badge `RETROSPECTIVE · EXPLORATORY ONLY`; never in `feature_pipeline`. |

Enforced at import and by guards (S2-G10): `feature_pipeline(chain)` raises `NonFeatureTransformError` for any op
whose class is not `feature`, before reading data; a chain is `causal=true` only if every op is causal; `causal/`
modules import nothing from `retrospective/`, `ruptures`, `stumpy`, `dcor`, `numba`, `statsmodels.tsa`;
`retrospective/` is imported only by the research worker; `api/data/catalog_store.py` imports nothing from
`api.analytics`.

**`[STEP-5 SYNC]` one registry.** `TRANSFORMS` in `api/analytics/transforms/registry.py` is the canonical registry
and `feature_pipeline` the canonical feature contract. Step 5's basket ops (`log_return`, `rolling_zscore`, `spread`,
`rolling_beta`, `threshold_band`) are registered as `feature` ops under `transforms/causal/` at Step 5 PLAN time (with
Step 5's own definitions and tests), and `api/analytics/backtest/transforms.py` becomes a thin adapter over
`feature_pipeline`, not a second registry. Step 5's G1 (`import api.main` loads no `polars`) holds because the
catalog imports Polars lazily.

**Canary wiring (no layer inversion).** `as_of_transformed(series_ids, t0, *, chain, ingest_cutoff, availability)` is
defined in `api/analytics/transforms/pipeline.py` (= `catalog_store.as_of` then `run_chain`), and that module exposes
its own `CAUSAL_READERS = {"as_of_transformed": as_of_transformed}`. Step 1's `CAUSAL_MODULES` gains
`"api.analytics.transforms.pipeline"`; the canary merges `CAUSAL_READERS` from every module in `CAUSAL_MODULES`, so
`api/data/` never imports `api/analytics/`. Reader outputs are compared in one **flattened long schema**
`(event_ts_utc, output_field, value, quality_flag)`: one row per output field per timestamp (e.g. `kalman_beta` ⇒
`beta`, `alpha`, `residual`, `std_innovation`; `fisher_corr` ⇒ `r`, `ci_low`, `ci_high`; markers ops ⇒ `alarm`
plus one row `("marker", 1.0)` per marker timestamp). Step 1 assertions 1–4 apply per `output_field`. The canary is
parametrised over every `feature` op in `TRANSFORMS`, so a new feature op is tested automatically with P1–P6 and
`max diff == 0.0`.

### Global window and missing-value rules

M1. **Grid first.** Regular cadences are reindexed to the full native grid before any window; a missing bar is a null
position (fixed expected positions, F2). Event series use observation-count windows.
M2. **No fill.** No forward fill, back-fill, interpolation or zero-fill. Before `min_periods` the output is null. A
null input position gives a null output at that position; state-space ops and detectors skip the update.
M3. **Explicit `None`.** NaN, ±inf and undefined results serialise as `null`.
M4. **Flat guards.** Every division by a scale or variance checks `≤ 1e-12` first and follows the op's stated rule;
a guard never turns a non-zero deviation into `0.0`.
M5. **Pairwise deletion, no difference across a gap.** Two-input ops use pairwise deletion; no return, difference or
lag row spans a missing grid position (F3).
M6. **Prefix invariance** (feature ops): `T(x[:k+1])[k] == T(x)[k]` bit for bit for every `k`, for a fixed anchor.
M7. **Determinism.** float64; fixed seeds for every random step; identical bytes across runs and thread counts.

### Feature ops (`op_class=feature`, causal, inline)

| op | Roles / kinds | Definition (exact) | Params (default) | `min_periods` | Output fields |
|---|---|---|---|---|---|
| `robust_z` | `x`; line→line | Window `W_t = x[t−w+1..t]` (current included, as F1); valid count `n ≥ ⌈f·w⌉` else null; `med = median(W)`. Scale cascade: `s = 1.4826·median(|W−med|)`; if `s ≤ 1e-12`, `s = (Q75−Q25)/1.349` (linear quantiles); if still `≤ 1e-12`: **if `|x_t − med| ≤ 1e-12` ⇒ `0.0`** (truly flat), **else if `sd = std(W, ddof=1) > 1e-12` ⇒ `z_t = (x_t − med)/sd`** with reason `robust-scale-fallback`, **else null**. Otherwise `z_t = (x_t − med)/s`. | `w` (180; 20–2,000), `f` (0.8) | `⌈0.8·w⌉` | `z`, `scale_source` (0 MAD, 1 IQR, 2 std); static bands ±2, ±3 |
| `pct_rank` | `x`; line→line | F2 generalised: prior positions `[max(e, t−w), t)`, `n` finite, require `n ≥ m` and `n ≥ 0.90·(t−lo)`; `p = (#prior < x_t + 0.5·#prior == x_t)/n`; `scale="pct"` ⇒ `100p`; `scale="signed"` ⇒ `2p−1` (`lower` ⇒ `1−2p`). | `w` (1460), `m` (365), `scale` ("pct"), `lower` (false), `eligibility` (series start) | `m` | `rank`; static bands 10/90 |
| `fisher_corr` | `y`, `x`; line→line | Rolling Pearson `r` on paired log returns over the last `w` return positions (M5); coverage `n·5 ≥ w·4`; clip to [−1, 1]; CI `tanh(atanh r ± 1.96/√(n−3))` for `n > 3`, `|r| < 1`; `[r, r]` at `|r| = 1`; null CI for `n ≤ 3`; either variance `≤ 1e-12` ⇒ null. Same cumsum algorithm as `co_movement.history`. | `w` (30 days of bars) | `⌈0.8·w⌉` | `r`, `ci_low`, `ci_high` |
| `kalman_beta` | `y`, `x`; line→line | State `a_t = (α_t, β_t)`, `a_t = a_{t−1} + w_t`, `Q = δ/(1−δ)·I₂`; `y_t = α_t + β_t·x_t + v_t`, `v_t ~ N(0, R)`. Init on the first `n₀` valid pairs: OLS `a₀`, `P₀`, `R` = residual variance (ddof 2); **if `R ≤ 1e-12` the init window slides forward one pair at a time** (outputs null) until `R > 1e-12`. Predict/update; **if innovation variance `S_t ≤ 1e-12`, skip the update** (predict only; outputs null at `t`). Outputs filtered `β_{t│t}`, `α_{t│t}` only (no smoother anywhere in the module, AST guard); residual `e_t = y_t − (α_{t│t} + β_{t│t}·x_t)`; `std_innovation = ν_t/√S_t`, `ν_t = y_t − (α_{t│t−1} + β_{t│t−1}·x_t)`. Missing pair: predict only, null outputs; more than `g` consecutive missing pairs ⇒ re-initialise. `on="log_returns"` (M5) or `"levels"`. | `δ` (1e-5), `n₀` (60), `g` (5), `on` | `n₀ + 1` pairs | `beta`, `alpha`, `residual`, `std_innovation` |
| `page_hinkley` | `x`; line→markers (terminal) | `river.drift.PageHinkley`, one update per non-null input; marker at the exact timestamp of the update that sets `drift_detected`; reset per river. | pinned river params `[SPIKE: 0.27 signature]` | `min_instances` | markers, `alarm` |
| `adwin` | `x`; line→markers (terminal) | `river.drift.ADWIN`, same rule. | `delta` (0.002), `clock` (32) `[SPIKE]` | `grace_period` | markers, `alarm` |
| `cusum` | `z`; line→markers (terminal) | `S⁺_t = max(0, S⁺_{t−1} + z_t − k)`, `S⁻_t = max(0, S⁻_{t−1} − z_t − k)`; alarm when either `> h`, marker at `t`, both reset to 0; null `z_t`: no update. | `k` (0.5), `h` (5.0) | 1 | markers, `alarm`, `s_pos`, `s_neg` |
| `vol_parkinson` | `ohlc`; ohlc→line | Per valid bar `v_t = (ln(H/L))²/(4 ln 2)`; `σ_t = √max(0, mean(v over last w bars))`, null unless all `w` bars valid. | `w` (20, ≥ 1), `annualize` (false) | `w` | `vol` |
| `vol_garman_klass` | `ohlc`; ohlc→line | `v_t = ½(ln(H/L))² − (2 ln 2 − 1)(ln(C/O))²`; `σ_t = √max(0, mean(v over w))`. | `w` (20, ≥ 1) | `w` | `vol` |
| `vol_yang_zhang` | `ohlc`; ohlc→line | **`w ≥ 2`** (else 422). Over `n = w` consecutive valid bars plus the valid bar before: `σ² = σ²_o + k·σ²_c + (1−k)·σ²_RS`, `k = 0.34/(1.34 + (n+1)/(n−1))`, `σ²_o` = var(ln(O_t/C_{t−1}), ddof 1), `σ²_c` = var(ln(C_t/O_t), ddof 1), `σ²_RS` = mean(ln(H/C)·ln(H/O) + ln(L/C)·ln(L/O)); `σ = √max(0, σ²)`; any invalid or missing bar in the window or its lead-in ⇒ null. | `w` (20) | `w` + 1 lead-in | `vol` |
| `drawdown` | `p`; line→line | `D_t = p_t / max_{s≤t, valid} p_s − 1`; `anchor="series_start"` reads from the series' first point and **returns `state="unavailable"`, reason `budget-exceeded` if that exceeds 500,000 native points (never a truncated anchor)**; `anchor="rolling"` uses the last `w` positions. Null price ⇒ null, running max unchanged. | `anchor` ("series_start"), `w` (365 days) | 1 | `drawdown` (≤ 0) |

Invalid OHLC bars (see Reading) are null for every `vol_*`. `annualize=true` multiplies `σ` by `√bars_per_year`
(`365 × bars/day` for `crypto_24x7`, 252 for `xnys_cash` sessions).

### Study (`op_class=study`, inline)

`event_composite`, roles `y` (+ optional trigger series `x`), line → fan (terminal).
- **Triggers:** (a) a causal expression evaluated at each `t` on `x` with a feature op, e.g. `pct_rank(x) ≥ 95`
  (crossing from below; at most one trigger per `L + H` bars); (b) user markers by id; (c) explicit timestamps. (b) and
  (c) are hindsight inputs: any request using them returns `causal=false` and the badge.
- **Search window:** triggers are searched in `[from_ms, to_ms]` only (the visible window, so the sample is what the
  user sees).
- **Warm-up per role:** `y` reads `L` bars before `from_ms` (pre-event path); the trigger series `x` reads
  `L + trigger_op.warmup_points(params)` bars before `from_ms`, so the causal trigger expression is fully warmed up
  at the first bar where a path could start.
- **Evaluation time:** `t_eval = to_ms` (or `t0` in tests). Only triggers whose whole path `[τ−L, τ+H]` lies at or
  before `t_eval` are used; incomplete paths are excluded and counted.
- **Output:** per `h ∈ [−L, H]`, path `r_h = y_{τ+h}/y_τ − 1` (or log); quantiles 10/25/50/75/90 and `n_h`; static.
- **Test (S2-G7b):** for causal-expression triggers, perturbing any input row with `event_ts > t_eval` or knowledge
  `> t_eval` leaves the fan bit-identical.
- Params: `L` (10), `H` (30) bars, `log` (false), `max_events` (200).

### Diagnostics (`op_class=diagnostic`, worker only, badge)

| op | Roles | Definition | Params (default) | Minimum input | Output |
|---|---|---|---|---|---|
| `ccf_prewhitened` | `y`, `x` | Box-Jenkins single filter. Stationarise (`diff="log_returns"` default, `diff`, `none`; M5) and demean both. **AR order selection and fit on gap-free lag rows only:** row `t` is used iff `x_t … x_{t−p_max}` are all present on consecutive grid positions; for `p = 0 … p_max`, OLS on the common row set (rows valid for `p_max`), pick `p` by AIC; `p = 0` ⇒ no filter (`ε = x`, `η = y`). Filter both with the same `φ`: `ε_t = x_t − Σφ_i x_{t−i}`, `η_t = y_t − Σφ_i y_{t−i}`, defined only where the `p` lags are present and consecutive. `var(ε)` or `var(η) ≤ 1e-12` ⇒ `state="unavailable"`, reason `flat-series`. `r_k = corr(ε_t, η_{t+k})`, `k ∈ [−K, K]`, positive `k` = x leads. CI: moving-block bootstrap of aligned pairs per lag, block `⌈n^{1/3}⌉`, `B` resamples, percentile 95%; plus `±1.96/√n`. Implemented in NumPy (no `ar_select_order`, which needs one contiguous array). | `K` (30), `p_max` (10), `B` (1,000), seed 20261209 | 100 pairs | lag profile + CI |
| `regime_heatmap` | `cond_a`, `cond_b`, `target` | `cond_a` and `cond_b` binned into `q` bins by causal `pct_rank` at each `t`; `target` forward return over `h` steps (`target_{t+h}/target_t − 1`; forward, hence retrospective). Per cell: `n`, median, mean, hit rate (`> 0`), IQR, Newey-West t-stat (lag `h−1`). Cells with `n < 15` masked (values null, `masked=true`, `n` kept). | `q` (5), `h` (5), `w`/`m` as `pct_rank` | 15 per shown cell | matrix |
| `dependence` | `y`, `x` | Per lag `0..K`: Pearson `r`; unbiased distance correlation (`dcor.u_distance_correlation_sqr`, reported with its sign convention in the payload); KSG mutual information (Kraskov algorithm 1, **`k = 5`**, following roadmap §3 as cited by the owner review; the formula image did not render), Chebyshev metric via `scipy.spatial.cKDTree`: `I = ψ(k) + ψ(N) − ⟨ψ(n_x+1) + ψ(n_y+1)⟩` in nats. **Ties:** each margin gets seeded jitter `1e-10·std` (Kraskov's recommendation), and marginal counts use the strict open ball `< ε_i` (`query_ball_point` radius `nextafter(ε_i, 0)`). p-values by `P` circular-shift surrogates, seeded. Above 5,000 aligned pairs the most recent 5,000 are used and the payload says so. | `K` (20), `k` (5), `P` (200) | 200 pairs | lag profile |
| `pelt` | `x` | `ruptures.Pelt(model, min_size, jump=1)` on non-null points; default `pen = 2·σ̂²·ln n`, `σ̂ = 1.4826·MAD(d)/√2` where `d` are differences **only between consecutive grid positions that are both present** (M5); breakpoints mapped back to timestamps. | `model` ("l2"; "rbf", "normal"), `min_size` (5), `pen` (auto) | 50 points | segments |
| `matrix_profile` | `x` | `stumpy.stump(T, m)`; NaN subsequences excluded (stumpy semantics); top 3 motif pairs and top 3 discords, exclusion zone `⌈m/4⌉`. | `m` (30) | `4·m` points, max 20,000 | profile + spans |

Every diagnostic payload has `causal=false`, the badge, `cost_class=worker` and its input `sha256` in `extras.static`.

---

## (c) Execution path, dependencies, files, non-goals, Hard Exit Gate

### `min_periods` and warm-up

| op | `min_periods` | Warm-up read before `from_ms` |
|---|---|---|
| `robust_z` | `⌈0.8·w⌉` | `w − 1` positions |
| `pct_rank` | `m` (+ 90% completeness) | `w` positions |
| `fisher_corr` | `⌈0.8·w⌉` returns | `w + 1` bars |
| `kalman_beta` | `n₀ + 1` pairs | from the anchor (below) |
| `page_hinkley`, `adwin`, `cusum` | per detector | from the anchor; markers before `from_ms` dropped |
| `vol_parkinson`, `vol_garman_klass` | `w` | `w − 1` |
| `vol_yang_zhang` | `w` + 1 lead-in | `w` |
| `drawdown` | 1 | series start (cap 500,000 points) or `w − 1` |
| `event_composite` | 1 complete event | `y`: `L` bars; trigger series `x`: `L + trigger_op.warmup_points(params)` bars |
| chained ops | sum of the chain | sum of the chain |

**Anchor for path-dependent ops** (`kalman_beta`, detectors): start at the later of the series start and
`floor_30d(from_ms − burn_in)`, where `burn_in = max(n₀ + 1, 2,000)` points and `floor_30d` rounds down to a multiple of
30 UTC days since the epoch. The anchor is returned as `anchor_ms`; M6 holds for a fixed anchor.

### Polars / Arrow execution path

- **Lake reads:** `catalog_store.as_of` / `latest` gain `output="arrow"` (read path only, same registered reader, same
  SQL; no import of `api.analytics`) returning a `pyarrow.Table` from DuckDB's Arrow export, under the shared lake
  gate; wrapped with `pl.from_arrow(table)`.
- **Cache reads:** existing readers return pandas; `pl.from_pandas` (copy accepted; small series).
- **Compute:** each input is materialised once as a contiguous float64 NumPy array (null ⇒ NaN):
  `Series.to_numpy(allow_copy=False)` when there are no nulls, one explicit copy otherwise. Rolling
  mean/median/quantile use Polars with `min_samples=`; MAD, mid-rank and robust scales use
  `numpy.lib.stride_tricks.sliding_window_view` in blocks of 10,000 rows; state-space ops and detectors are explicit
  loops over NumPy arrays.
- **Response:** NumPy → lists with NaN/inf ⇒ `None`; timestamps int64 ms.
- **Imports:** `polars`, `pyarrow` compute and `api.analytics.transforms` are imported inside request handling only.
- **Determinism:** S2-G7 runs every feature op with `POLARS_MAX_THREADS=1` and the default and asserts identical bytes.

### Dependency pins (`api/pyproject.toml` main dependencies; `api/uv.lock` via `uv lock`, never `--upgrade`)

| Package | Pin | Licence | Why | Imported by |
|---|---|---|---|---|
| `polars` | `==2.2.0` | MIT | Arrow-native rolling compute (§8.2 ADOPT). | catalog, feature ops (lazily) |
| `river` | `==0.27.0` | BSD-3 | Page-Hinkley, ADWIN (§8.3). | `causal/drift.py` only |
| `ruptures` | `==1.1.10 ; python_full_version < '3.14'` | BSD-2 | PELT (§8.3); package caps Python below 3.14 (owner decision 1). | `retrospective/pelt.py` (worker) |
| `stumpy` | `==1.14.1` | BSD-3 | Matrix Profile (§8.3). | `retrospective/matrix_profile.py` (worker) |
| `dcor` | `==0.7` | MIT (verified) | Unbiased distance correlation (§8.3). | `retrospective/dependence.py` (worker) |
| `numba` / `llvmlite` | lock-resolved (`0.68.1` / `0.50.0` today) | BSD / BSD-2 + Apache-2.0-LLVM | Required by `stumpy`, `dcor`; caps `numpy < 2.6`. | never in `mysite-api` |

No `scikit-learn`, `ennemi`, MLflow or Julia; KSG uses the locked `scipy`, the AR filter is NumPy. Existing locked
versions must not change, except `narwhals` (`river` 0.27.0 needs 2.28 or newer: 2.26.0 becomes 2.31.0), and no `test_tooling_isolation.py` forbidden package may appear (S2-G14).
`[SPIKE: uv lock resolves all pins with cp312 win_amd64 wheels and the ≥ 3.14 fork stays resolvable with the ruptures
marker.]` On Python ≥ 3.14 `pelt` reports `state="unavailable"`, reason `dependency-unavailable`.

### Touched (Step 2)

New: `api/routers/catalog.py`; `api/models/catalog.py`; `api/analytics/catalog/{__init__,registry,sources,query,
decimate,jobs}.py`; `api/analytics/transforms/{__init__,base,registry,pipeline}.py`;
`api/analytics/transforms/causal/{robust_z,pct_rank,corr,kalman,drift,volatility,drawdown,event_composite}.py`;
`api/analytics/transforms/retrospective/{ccf,regime_heatmap,dependence,pelt,matrix_profile}.py`; tests
`api/tests/analytics/transforms/test_{feature_ops,prefix_invariance,study,parity,retrospective_ops}.py`,
`api/tests/analytics/catalog/test_{decimate,sources,index,jobs}.py`, `api/tests/routers/test_catalog.py`,
`api/tests/tooling_guards/test_transform_separation.py`.
Modified: `api/main.py` (one `include_router`); `api/tests/tooling_guards/test_freshness_coverage_guards.py` (one
`PAGE_ROUTER_CONTRACTS` entry and `CATALOG_DOMAINS` only); `api/tests/tooling_guards/test_causal_canary.py`
(`CAUSAL_MODULES` entry, merged `CAUSAL_READERS`, flattened schema, feature-op parametrisation);
`api/data/catalog_store.py` (Arrow output option only; the lake gate itself is Step 1 M7); `api/data/experiments_queue.py`
(`diagnostic_transform` kind, `job_files`, schema v2, in-flight dedup); `api/scripts/research_worker.py` (diagnostic
dispatch, blob housekeeping); `api/pyproject.toml`, `api/uv.lock`.

### Strictly untouched

`api/analytics/onchain/comparison.py`, `api/analytics/htf_evidence.py`, `api/analytics/pair_trading/co_movement.py`
(generalised, not refactored; parity tests import them); `api/analytics/direction_sources.py`, `api/data/direction_store.py`;
`api/routers/chart_markers.py`, `api/data/chart_markers.py`, `api/models/chart_markers.py`; every other router and
model; `api/analytics/chart_health.py`; `api/models/screener.py`; `api/data/cache.py` (its `_atomic_write_bytes` is
called, not changed), `freshness*.py`, `supervisor_*.py`, `dataset_registry.py` (no new dataset or domain); all lake
write paths and Step 1 datasets; `api/data/perp/**`, `api/data/pair_trading/**`; all of `web/**`; `UTILITY_ROUTERS`,
`LEGACY_*` allowlists and the D-39 connect allowlists.

### Step 2 non-goals

Any `web/` change, chart engine, pane sync, Quant Mode, saved workspaces, keyboard flows (Steps 3–4); backtests,
labels, CV, DSR, PBO, trial ledger, Step 5 ops themselves (registered at Step 5 PLAN); AI discovery; execution; any lake
write, new dataset, provider call or collection; refactoring existing page analytics onto the library; result caches
outside `experiments.sqlite3` + `state/research/job_blobs/`; indexing `direction`, `equities`, `pairs`, `attention`; transforms
on bound inputs; WebSockets or streaming; auth or any public endpoint.

### Hard Exit Gate (all must pass; numbers are measured)

| Gate | Test | Pass condition |
|---|---|---|
| S2-G1 Guards | full `api/tests/tooling_guards/` | Every guard green, explicitly `test_freshness_coverage_guards.py`, `test_perp_label_scope.py`, `test_tooling_isolation.py` and Step 1's lake and canary guards; the only diff in `test_freshness_coverage_guards.py` is the `catalog.py` contract and `CATALOG_DOMAINS`; `CATALOG_DOMAINS` equals the registered source domains (both directions, fails red on a planted mismatch); `models/catalog.py` contains `ChartHealth`. |
| S2-G2 Listing | `test_index.py`, `test_sources.py` (`deny_network`) | Every lake `series_registry` row and every source series appears exactly once; every field valid, every `dataset_id` registered; `ohlc_group` set on exactly the complete five-sibling sets; lake off ⇒ same ids listed as `mutable_warning`; no source writes a file (data-root tree hash unchanged); p95 ≤ 300 ms at 2,000 series. |
| S2-G3 Query contract | `test_catalog.py` | Each validation rule in (a) has a negative case (422/413, `kind-mismatch`, `availability-not-allowed`, terminal-op order, OHLC group incomplete, role missing); equal-length arrays incl. `extras.aligned`; strictly increasing `timestamps_ms` inside the window; NaN/inf ⇒ `null`; property test (500 seeded cases): no value where all required inputs are null, none before `min_periods`; an invalid OHLC bar is a null bar. |
| S2-G4 Bitemporal | `test_catalog.py` + Step 1 canary fixture | With `as_of_ms`, values equal `catalog_store.as_of` (+ chain) exactly for `availability` `observed` and, on an allowed series, `exchange_close`; `as_of_dates` follow the rule and are never earlier than the true max input knowledge; perturbing lake rows with knowledge `> as_of_ms` leaves response bytes unchanged; mutable series ⇒ `refused_mutable`. |
| S2-G5 OHLC buckets | `test_decimate.py` | 15m → 4h and 1h → 1d equal the pandas epoch-aligned reference bit for bit; bucket `as_of_dates` = max over its bars; panning by one bucket leaves overlapping buckets identical; empty buckets emit nothing and flag the next. |
| S2-G6 Min-Max | `test_decimate.py` | Output ≤ `2·viewport_px`; each bucket's min and max of `values` present at original timestamps with their own `as_of_dates`, chronological; every `extras.aligned` array sampled at the same indices; a 100σ single-point spike in 1,000,000 points survives at 800 px; `auto` never selects LTTB. |
| S2-G7 Feature causality | `test_prefix_invariance.py`, `test_causal_canary.py` | For every `feature` op (registry-driven), seeded fixtures with nulls and gaps, 50 cut points, fixed anchor: prefix invariance bit for bit on every output field; future perturbation changes nothing at or before the cut; canary over `as_of_transformed` in the flattened schema passes with max diff `0.0`; a planted centred-window op fails red; identical bytes with `POLARS_MAX_THREADS=1` and default. |
| S2-G7b Study | `test_study.py` | `event_composite` with causal-expression triggers: perturbing rows with `event_ts > t_eval` or knowledge `> t_eval` ⇒ bit-identical fan; incomplete paths excluded and counted; user-marker or timestamp triggers ⇒ `causal=false` + badge; `feature_pipeline` rejects it. |
| S2-G8 Parity | `test_parity.py` | `pct_rank(scale="signed", w=1460, m=365)` equals `htf_evidence.normalized` bit for bit; `fisher_corr` equals `co_movement` rolling history bit for bit and `co_movement_stats` `r`/CI within 1e-12 `[SYNCED 22-12-26]`; `robust_z` on a fully flat window ⇒ `0.0`; `kalman_beta` with `δ = 1e-12` tracks expanding OLS β within 1e-6 after 500 pairs; no smoother symbol in the Kalman module (AST). |
| S2-G9 Formulas and guards | `test_feature_ops.py` | Parkinson, Garman-Klass, Yang-Zhang (incl. `k`) and drawdown equal closed-form references within 1e-12, outputs are `σ` (not `σ²`); `vol_yang_zhang` with `w = 1` ⇒ 422; invalid bars (`H < L`, non-positive) ⇒ null; **179 flat points then a breakout ⇒ `robust_z ≠ 0.0`** (std fallback, reason `robust-scale-fallback`) and a flat window with zero std and `x_t ≠ med` cannot occur without a null; `kalman_beta` with constant `y` (R = 0) ⇒ nulls, no exception, and with a forced `S_t = 0` ⇒ skipped update; drawdown over 500,000 points ⇒ `budget-exceeded`; CUSUM alarms at the hand-computed index; Page-Hinkley and ADWIN detect a planted shift within 200 points with ≤ 1 alarm on 10,000 seeded stationary points. |
| S2-G10 Separation | `test_transform_separation.py` | `feature_pipeline` raises for every `study` and `diagnostic` op; import guard fails red on a planted `causal/` → `retrospective/` or `stumpy`/`dcor`/`numba`/`ruptures` import, on a router importing `retrospective/`, and on `catalog_store.py` importing `api.analytics`; a subprocess `import api.main` leaves `polars`, `numba`, `stumpy`, `dcor`, `ruptures` and `api.analytics.transforms` out of `sys.modules` (Step 5 G1 compatible); every diagnostic payload has `causal=false` + badge; heatmap cells with `n < 15` masked. |
| S2-G11 Diagnostics | `test_retrospective_ops.py`, `test_jobs.py` | CCF: y = x lagged 3 + noise ⇒ peak at `k = +3` outside the CI; a fixture with gaps never forms a lag row across a gap (asserted on the design matrix); `p = 0` and flat inputs handled; two independent AR(1) φ = 0.9 series over 100 seeds ⇒ pre-whitened false-positive rate at `k = 0` ≤ 10%; KSG (`k = 5`) on a bivariate Gaussian ρ = 0.6 (n = 2,000) within 0.03 nats of `−½ ln(1−ρ²)`, and on a heavily tied fixture deterministic and finite; dCor equals `dcor`'s reference call; PELT σ̂ ignores cross-gap differences and recovers 2 planted breaks within ±2 points; `matrix_profile` finds a planted motif. Jobs: worker off or heartbeat > 60 s ⇒ `unavailable` and nothing enqueued; two identical requests while the first is `queued` ⇒ one job and exactly one `in.arrow` (the second writes no file); a forced write failure or lost insert race leaves no folder under `job_blobs/`; blobs exist only as files with matching `sha256`, never as SQLite BLOBs; a non-UUID4 `job_id` ⇒ 422; the API never runs a diagnostic in-process. |
| S2-G12 Performance and lake gate | `test_catalog.py` (CI) + Step 1 G8 + PC soak | 6 series × 100,000 native points with `robust_z` + Min-Max at 1,600 px: p95 ≤ 1.5 s on CI; the point cap returns `budget-exceeded`, not a timeout; 8 concurrent catalog queries running while `lake_maintenance` executes ⇒ zero overlap between any open DuckDB lake connection and the Python `sqlite3` window (Step 1 G8 instrumentation), blocked queries return `lake_maintenance` within 5 s; PC: 30 min of mixed queries and diagnostic jobs ⇒ 0 `mysite-watch-api` restarts of `mysite-api`, `supervisor_heartbeat` max gap < 60 s. |
| S2-G13 No page change | Step 1 `test_lake_rollback.py` extended + Playwright baseline | Every existing page router's JSON byte-identical to the pre-Step-2 baseline; zero files changed under `web/`; Playwright pass counts unchanged. |
| S2-G14 Dependencies | `uv lock --check`, `test_tooling_isolation.py`, licence check | Lock diff adds only the packages above and their transitive deps; no existing locked version changes, except `narwhals` (needed by `river` 0.27.0; 2.26.0 becomes 2.31.0); licences recorded in the PR. |

---

## Owner decisions (j, 09-12-26)

| # | Question | Decision | Applied in |
|---|---|---|---|
| 1 | ruptures and Python 3.14 | Pin with the marker `ruptures==1.1.10 ; python_full_version < '3.14'`; the lock stays universal. | (c) pins |
| 2 | Amendment A2 | Approved with review patch 7: diagnostics only in the worker, blobs as atomic files under `state/research/job_blobs/`, fail fast when the worker is off or stale. | (a) A2, Step 1 r5 matrix |
| 3 | Domain coverage | `equities`, `pairs`, `attention` and historical `direction` balances deferred to a later step. | (a) inventory |
| 4 | Regime heatmap | `causal=False` worker diagnostic: forward returns must never enter `feature_pipeline`. | (b) diagnostics |
| 5 | Default display mode | `as_of_mode="latest"` stays the default for browsing; any causal replay or backtest call must pass `as_of_ms` and `ingest_cutoff` (`feature_pipeline` and `as_of_transformed` require both). | (a) Reading, (b) |

No open questions remain for Step 2.

---

## Narrative sync log (14-12-26)

Checked against `origin/main` 5d4b4b7e (full 5d4b4b7e4ab030b571f1b6d952a4dd00de466750). Slice A = PR #289, merge commit 91eb1ed5 (pre-slice-A parent 5c391563). Slice B (branch `claude/narrative-onboarding-followup-b`, PLAN-B 13-12-26) is planned, not built, so class 3 rows describe the plan and must be rechecked after it merges. Class: 1 resolved by slice A, 2 unchanged by slice A and still pending Pair Trading or slice B, 3 affected by slice B, 4 real conflict or needed spec change. Summary and recheck list: `quant-platform-step1_09-12-26/narrative-sync_14-12-26.md`. The status line is unchanged.

| ID | Where (section, line) | Class | Fact on main | Effect on this step |
|---|---|---|---|---|
| S2-01 | Facts F3, l.53 and Gate S2-G8, l.484 `[SYNCED 22-12-26]` (tags kept) | 2 | `co_movement.py` unchanged on main: `co_movement_stats` :65 (Fisher z at :83-84 with `Z95 = 1.96`, `ddof = 1` :90), rolling history via `np.cumsum` :233, reads `bar_store.read_usd_bars_many`. | Parity targets in S2-G8 are still correct. Tag stays until Pair Trading finalization. |
| S2-02 | Same F3 and S2-G8 | 3 | Slice B edits `api/analytics/pair_trading/co_movement.py` :296 and :385 only to build its freshness cache key from `identity.registry_stamp()` instead of `identity.path()` (plus 8 sibling sites). Numerics unchanged. | Parity tests keep comparing `fisher_corr` to `co_movement` bit for bit. Recheck after slice B merges that :65-90 and :226-245 are unchanged and that `co_movement_stats` signature is intact. |
| S2-03 | Source inventory, l.103 `narrative` row (dataset tag replaced) | 1 | `cache.read_narrative_series` (cache.py:539) and `cache.read_exchange_series` (:648) unchanged; `narrative_proxies` is at dataset_registry.py:373 (domain `narrative`, `forward_only`, TTL 21600). Slice A changed neither reader nor the layout (S1-06). | Dataset id tag resolved. The series-id example cell stays `[SYNCED 22-12-26]`: pick the example from the Step 1 grammar when the narrative family is named (no id invented here). |
| S2-04 | Source inventory, l.104 `pair_trading` row (dataset tag replaced) | 2 | `pair_trading_collector` is at dataset_registry.py:449 (domain `pair_trading`, `observe_only`, `handler_id=""`). `bar_store` and `co_movement` unchanged (S1-01, S2-01). | Dataset id tag resolved; the series example cell stays `[SYNCED 22-12-26]` pending Pair Trading finalization. |
| S2-05 | Facts F10, l.60 dataset line numbers | 1 | All ten cited line numbers re-read on main: screener_ohlcv 212, fred_liquidity 276, defillama_stablecoins 292, liqtide 307, regime_composite 322, htf_evidence 339, narrative_proxies 373, onchain_growth 403, perp_positioning 418, pair_trading_collector 449. | No edit needed. |
| S2-06 | Source inventory, l.105 `attention` not indexed (owner decision 3) | 1 | Every slice A feed (spot volume, venue status, Wikipedia gate) belongs to domain `attention` (`attention_discovery`, dataset_registry.py:388, `VALID_DOMAINS`). | Decision 3 stands: Step 2 indexes none of them. Slice B's venue lists and `universe_pit` are also `attention`-domain files, so they stay unindexed in Step 2. |
| S2-07 | Addendum MF-3 universe mask `U(t)`, l.532 | 3 | For Narrative/Pair universes the only point-in-time mask will be `attention/universe_pit/<day>.parquet` (forward only, see S1-17); the existing `universe.json` keeps 14 snapshots. | MF-3 masks over Narrative or Pair universes may use PIT rows only from slice B's first day; earlier history has no membership record. Hyperliquid masks stay with Step 1 b4. |


### Slice B merged, 1c6bb9fd

Checked 14-12-26 against the merged code (PR #294, merge 1c6bb9fd, includes the review fixes after 755e9c96). Merged code, not the plan. Tags above changed from `[SLICE-B SYNC]` to `[SYNCED 14-12-26 (slice B, 1c6bb9fd): ...]`.

| Item | Result | Effect |
|---|---|---|
| S2-01 / S2-02 | Only `co_movement.py` :296 and :385 changed (cache key built from `identity.registry_stamp()`); `co_movement_stats` is at :65 and `pair_context.btc_exposure` at :60, both unchanged. Seven sites use `registry_stamp()` (screen.py:164, activity.py:87, pair_context.py:85, conditions.py:360, co_movement.py:296 and :385, pair.py:100). The tenth-site count in the recheck list is seven plus three overlay-file mtime edits: screen.py:82 (`_mtime(ov.approved_path(ov.PAIR_IDENTITY))`) and timeline_index.py:844 and :1104. `timeline_index.py` does not call `registry_stamp()`. | Class 4 (counting only). No numerics change; S2-G8 parity targets stay valid. The tag on F3 and S2-G8 stays until Pair Trading finalization. |
| S2-07 | `attention/universe_pit/<day>.parquet` confirmed (13-column `PIT_SCHEMA`; states member, watching, inactive, excluded, dropped; first write wins; never rebuilt for a missed day). | Confirmed. MF-3 masks may use PIT rows only from the first stored day. |

## Review log (r2, 09-12-26)

| # | Finding (severity) | Verified against | Resolution |
|---|---|---|---|
| 1 | Same-process dual-SQLite hazard (CRITICAL) | Step 1 maintenance, matrix, G8 | Step 1 r5 addendum A2: M7 per-process lake gate, matrix row, maintenance drain, G8 concurrency; here (a) contract, F7, S2-G12. |
| 2 | Input arity, OHLC id, `with` binding (CRITICAL) | (a), (b) | `input_roles` incl. `cond_a`/`cond_b`/`target`; per-step `inputs`; `ohlc_group` lookup and bar validity; `input_kind`/`output_kind` with `ohlc → line` for `vol_*`; terminal ops; S2-G3. |
| 3 | `event_composite` as a feature (CRITICAL) | M6, S2-G7 | New `study` class, excluded from `feature_pipeline` and M6; hindsight triggers ⇒ `causal=false` + badge; search window `[from_ms, to_ms]`; S2-G7b. |
| 4 | Direction source, dataset ids (HIGH) | `direction_sources.build_catalogue` (current observations only); `dataset_registry.py` | Direction removed and deferred. The ten dataset ids were checked on `main` and all exist (line numbers in F10), so they are cited rather than tagged; narrative and pair-trading ones keep `[SYNCED 22-12-26]`. |
| 5 | `robust_z` flat fallback erases breakouts (HIGH) | F1 vs robust scales | `0.0` only when `|x_t − med| ≤ 1e-12`; else sample-std fallback with reason, else null; S2-G9 negative test. |
| 6 | `as_of_transformed` in the data layer (HIGH) | layering, canary schema | Moved to `transforms/pipeline.py` with its own `CAUSAL_READERS`; canary merges per module; flattened `(event_ts_utc, output_field, value, quality_flag)` schema; `catalog_store` imports no analytics (S2-G10). |
| 7 | 8 MiB BLOBs, offline worker, in-flight dedup (HIGH) | A2 | Files under `state/research/job_blobs/` via `cache._atomic_write_bytes`, `job_files` metadata only; liveness check; dedup over `queued`/`claimed`/`done`; UUID4 validation; S2-G11. |
| 8 | `availability`, extras decimation, bucket `as_of_dates` (HIGH) | (a) | Per-series `availability` with validation; `extras.aligned` sampled at the chosen indices; `as_of_dates` rule (running max; bucket max; original point); S2-G4–G6. |
| 9 | Six math/gap defects (HIGH) | (b) tables | `vol_*` output `σ = √max(0, ·)`, `w ≥ 2` for YZ, bar validity; CCF gap-free lag rows, `p = 0`, flat; Kalman `R`/`S_t` guards; KSG jitter + strict ball, `k = 5`; PELT σ̂ without cross-gap differences; drawdown `budget-exceeded`. |
| 10 | Two transform registries (MEDIUM) | Step 5 r3 (`3c3cee94`) | `[STEP-5 SYNC]`: one canonical registry; Step 5 ops register as `feature` ops at Step 5 PLAN; lazy Polars import keeps Step 5 G1 green (F11). |
| r3-1 | `event_composite` warm-up per role (validator r2 MEDIUM) | (b) study, (c) | `y`: `L` bars; trigger `x`: `L + trigger_op.warmup_points`. |
| r3-2 | Orphan `in.arrow` on dedup (validator r2 MEDIUM) | A2 | Hash in memory, dedup in `BEGIN IMMEDIATE` before any write, `pending_input` state, unlink on failure/race; S2-G11. |
| 11 | S2-G1 scope (MEDIUM) | `test_tooling_isolation.py`, `test_perp_label_scope.py` | S2-G1 requires the full `tooling_guards/` suite, naming both. |

---

## Addendum MF-3: cross-sectional feature ops (approved with D-40 and D-44, validated with the MF spec r1.2)

Source: MF spec (`momentum-factor_14-12-26/momentum-factor_SPEC_14-12-26.md`, r1.2) section 7. Status: approved.
- Two new `op_class` values: **`derive`** (causal, prefix-invariant, declares an output grid different from its input
  grid; first op `daily_notional` = Σ `volume × close` over the day's six 4h bars, null unless all six exist, output
  on the 1d grid, known when its last 4h bar is) and **`xs_feature`** (input a panel `(t, instrument)` plus a
  universe mask `U(t)`; output at `t` depends only on panel row `t` and the mask at `t`; null outside `U(t)`).
- Plain `feature` ops under `causal/`: `simple_return(L, s)`, `log_return(L, s)` (version 2 of Step 5's op;
  `L = 1, s = 0` reproduces it bit for bit), `rolling_std_logret(w)`, `rolling_sum(w)`, `rolling_mean(w)`,
  `rolling_max(w)`, `px_to_high(D)`. `xs_feature` ops under `causal/xs/`: `xs_rank_within(mask)`, `xs_floor_pct(p=5)`,
  `xs_zscore_winsor(clip=3.5)`, `xs_pct_rank(method=average)`, `xs_quantile_bin(q=5)`. M1–M7 apply.
- One registry (`TRANSFORMS`). `feature_pipeline` still accepts only `feature`; a new `panel_pipeline` runs a fixed
  stage order: 0 `derive` → 1 per-instrument `feature` → 2 masks (eligibility U1–U6, then size U7 via
  `xs_rank_within`) → 3 cross-section ops inside the stage-2 mask. `diagnostic` stays barred from both.
- Canary: a **panel test** joins S2-G7: perturbing any row with `event_ts > t₀` of any instrument leaves every
  output at `≤ t₀` bit-identical. S2-G10 import guards cover `causal/xs/` and `causal/derive/`.
- Names with `rank`/`score` stay in `api/analytics/transforms/` and research models; never in monitoring payloads.
- Gates: MF spec AC-MF-15, AC-MF-16.

## Addendum S34: frontend contract from Steps 3-4 (approved 22-12-26)

Source: `step-03-synced-chart-stack-spec.md` r1 (f) and `step-04-quant-mode-workspaces-spec.md` r1 (f), written before
Step 2 PLAN so the catalog matches the chart stack and Quant Mode (owner decision 11, 21-12-26). Status: approved; Step 2
PLAN takes all rows. Owner decisions S34-Q1 (monitoring set) and S34-Q2 (banned-word ids refused) = A, 22-12-26. D-40 (approved 21-12-26) sync 1 is the reason for R1, R8 and R9.

| # | Change to Step 2 |
|---|---|
| R1 | `POST /api/catalog/query` gains `scope: "monitoring" \| "research"`, default `"monitoring"`. Monitoring scope accepts only `MONITORING_OPS` (else 422 `op-not-allowed-in-scope`), uses the alias names, sends no band constants. |
| R2 | `GET /api/catalog/series?ids=…` (≤ 48) returns those entries in order plus `missing`. |
| R3 | Every response series carries `cadence` and `native_step_ms` (null for `event`). |
| R4 | `decimation` gains `loaded_from_ms`, `loaded_to_ms`. |
| R5 | The `narrative` and `pair_trading` inventory rows are resolved at PLAN against `main` after #316 and #331. |
| R6 | User markers are returned for every request, independent of panes, ≤ 512. |
| R7 | 4xx bodies are `{code, field, message}` with a closed `code` set. |
| R8 | New `api/analytics/transform_scope.py` (stdlib-only, outside `transforms/`, so S2-G10's import check holds when the workspaces router imports it; a test asserts `MONITORING_OPS ⊆ TRANSFORMS`): `MONITORING_OPS = {robust_z, pct_rank, kalman_beta, fisher_corr, vol_parkinson, vol_garman_klass, vol_yang_zhang, drawdown, cusum, page_hinkley, adwin}` (+ MF-3 `simple_return`, `log_return` when they land), aliases (`robust_z` → `standardized_robust` with field `z` → `standardized`; `pct_rank` → `share_below` with field `rank` → `share_below`), monitoring limits (`pct_rank` `scale="pct"`, `lower=false`), `check_scope()`; also used by the Step 4 workspaces router. |
| R9 | Monitoring-scope responses pass `no_verdict.py` schema and payload checks for every op in the set (new test in S2-G3); a series or group id containing a `VALUE_WORDS` word (e.g. `…:mvrv_rank`) is refused in monitoring scope with 422 `series-not-allowed-in-scope`; `badge` null; no `xs_*`, `derive`, `study` or `diagnostic` op in the set, ever. |

Gates: S2-G3 gains the R1/R7 negative cases and the R9 check; S2-G2 gains the `ids` lookup.

## Post-merge sync log (22-12-26, main 40987387)

Re-read after the Narrative and Pair Trading sections were merged. Where this log and an older sync log differ, this one
wins.

| Item | On main | Effect |
|---|---|---|
| Narrative and Pair Trading rows | Readers unchanged (`cache.py:578`, `:687`; `bar_store`; `co_movement_stats` now `:67`) | Inventory rows filled in with ids and readers; S34 R5, S2-01, S2-04, S2-G8 closed |
| Registry lines | `narrative_proxies` :374, `pair_trading_collector` :630; new `pair_trading_feeds`, `pair_trading_supply_archive` and `attention_*` datasets | Ids are cited, not lines. The new datasets are not indexed; `attention` stays out (owner decision 3) |
| File cache | See Step 1 | Catalog readers use the owning module's connection, so they inherit the setting |

Every `[SPIKE]`, `[PLAN VERIFY]` and `[STEP-n SYNC]` marker left in this spec is a check that the PLAN of this step runs
itself (step zero), against pinned versions or the merged code of an earlier step. If one fails, the fallback in the text
applies; where the text names none, the PLAN takes the stricter option and records it. None is a question for the owner.

## Audit fixes (22-12-26, checked against main 6e68b9db)

The owner had an agent audit the full set. Where this section and older text differ, this section wins.

| Point | Fix |
|---|---|
| Job files | `job_blobs/` moves with the queue to `state/research/job_blobs/`. On the laptop the research worker's unit cannot see the old path `state/job_blobs/`. |
| Second audit: folder mode | The API sets each new `job_blobs/<job_id>/` to `2770`, so the worker (another user on the laptop) can write `out.arrow` and delete the folder. |
| Step V (approved 23-12-26) | One new `feature` op, `channel_share`: the ensemble of Step V section (g) as a number from 0 to 1, causal, with its own unit test and the canary like every op. It comes with the Step V phase that needs it first and is not in `MONITORING_OPS`. The `direction` domain stays out of the catalog. |
| Consistency check (23-12-26) | `8h` joins the id grammar and `cadence`, for the 8-hour funding series of Step 1 A3. MF-3 and S34 are marked approved. |
| Deep check (24-12-26): reads of `regime` | On main `740ef160` the builders do **not** read caches only. `build_net_liquidity`, `build_stablecoin_supply`, `build_broad_dollar` and `build_rrp_release` fetch when their cache is old, unless they run inside `cached_reads_only()`; `fetch_btc_spot_flows()` asks Farside once per UTC day, also on a GET. The catalog runs every builder inside `cached_reads_only()` of `fred_adapter` **and** `defillama_adapter`, and gives `build_etf_flows` an `EtfFlowsResult` made from `etf_flows_adapter.read_cached()` (which returns only the table; its status follows from the age of the newest day). Test: a catalog request with old caches makes no outside call. |
| Deep check (24-12-26): lock | `narwhals` is the one locked version that may change; without that exception S2-G14 could not pass. |
