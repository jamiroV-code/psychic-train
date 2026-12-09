---
name: research:step-02-catalog-transforms-spec
description: "Step 2 SPEC of the quant-platform roadmap: a unified cross-module Series Catalog API (GET /api/catalog/series, POST /api/catalog/query with viewport-aware OHLC / Min-Max / optional LTTB decimation) and a composable Python transform library (api/analytics/transforms/) with a hard causal / retrospective split, exact window and gap rules, a Polars/Arrow execution path, dependency pins and the Step 2 hard exit gate."
keywords: step 2, series catalog, catalog api, page router contracts, chart health, decimation, min-max envelope, lttb, ohlc buckets, transforms, causal, retrospective, robust z-score, mad, percentile mid-rank, kalman beta, fisher z, page-hinkley, adwin, cusum, garman-klass, parkinson, yang-zhang, drawdown, event study, ccf, pre-whitening, block bootstrap, regime heatmap, distance correlation, ksg mutual information, pelt, matrix profile, polars, arrow, river, ruptures, stumpy, dcor
date: 09-12-26
revision: r1 (09-12-26)
status: DRAFT SPEC (no PLAN, no code). Depends on Step 1 (step-01-bitemporal-lakehouse-spec.md, VALIDATED-DRAFT) and D-39.
---

# Step 2: Series Catalog API and composable transform library

**STATUS: DRAFT SPEC (PENDING VALIDATE AND POST-MERGE SYNC).** No PLAN, no code. Every `[POST-MERGE SYNC]` tag is
re-read on `main` after the Narrative and Pair Trading merges, before PLAN.

## Summary

Step 2 adds two server-side layers and no page change. (1) A thin **Series Catalog API**
(`api/routers/catalog.py`) indexes every series the site already holds, the Step 1 lake series first, under the Step 1
`series_id` grammar, and serves any set of them through one query endpoint as compact columnar arrays with per-series
`ChartHealth`, user markers and viewport-aware decimation that never hides a spike. (2) A **transform library**
(`api/analytics/transforms/`) in which every transform declares `causal: bool`. Causal transforms are online,
prefix-invariant and covered automatically by Step 1's causal canary; retrospective diagnostics are physically
separated, carry the `RETROSPECTIVE · EXPLORATORY ONLY` badge, run only in `mysite-research-worker`, and are
mechanically blocked from any backtest feature pipeline. Step 2 writes nothing to the lake (Step 5 Q2 = A: every lake
write lives in Step 1).

**Sources, in conflict order:** (1) `main` at `916f1a58` (09-12-26); (2) `process/context/*`, Step 1 SPEC (r4),
`api/tests/tooling_guards/test_freshness_coverage_guards.py`; (3) roadmap §3, §4.1, §8.2–8.3 only (formula images in
the roadmap file did not render; formulas below are the standard published definitions and are pinned by reference
tests). Code read: `api/analytics/onchain/comparison.py`, `api/analytics/htf_evidence.py`,
`api/analytics/pair_trading/co_movement.py`, `api/routers/chart_markers.py` (+ `api/models/chart_markers.py`),
`api/analytics/chart_health.py`, `api/models/screener.py` (`ChartHealth`), `api/analytics/regime/components.py`
(function list), `api/data/cache.py` (reader list), `api/main.py` (router registration), `api/pyproject.toml`,
`api/uv.lock`.

**Markers:** `[POST-MERGE SYNC]` = Narrative or Pair Trading detail that may still change. `[SPIKE]` = an external
library behaviour PLAN proves with a throwaway test first. `[PLAN VERIFY]` = a repo fact PLAN confirms by reading one
named function before relying on it (not guessed here).

**Out of scope (later steps):** Step 3–4 frontend charting, pane sync, Quant Mode, saved workspaces, keyboard flows,
any `web/` change; Step 5+ backtesting, labeling, CV/DSR, AI discovery, execution.

---

## Facts on `main` that shape Step 2

| # | Fact (file) | Consequence |
|---|---|---|
| F1 | `comparison.rolling_z_score`: EMA28 first, then trailing 180-point window `min_periods=180`, `ddof=1`; `std` NaN or `≤ 1e-12` ⇒ `0.0` (flat guard); non-finite ⇒ NaN; `_clean` maps NaN/inf to `None`; nothing back-filled; a late series is flagged `rebased_late`, never back-filled. | Blueprint for every causal transform: trailing windows, flat guard, explicit `None`, no back-fill. |
| F2 | `htf_evidence.normalized(raw, eligibility, window=1460, minimum=365, lower=False)`: for each finite current value, window of **prior positions** `[max(eligible, i−window), i)`, `n` = finite count, requires `n ≥ minimum` and `n ≥ 0.90·(i−lo)` (fixed expected positions, "never the last surviving non-null observations"); `p = (#prior < x + 0.5·#prior == x)/n`; output `2p−1` (or `1−2p`). | Generalised as `pct_rank` with bit-exact parity in `signed` mode. |
| F3 | `co_movement`: log return only between consecutive bars (no return spans a gap); pairwise deletion on `ts_open`; `ddof = n−1`; coverage `bars_used·5 ≥ bars_expected·4` (80%); `r` clipped to [−1, 1]; Fisher-z CI `tanh(atanh r ± 1.96/√(n−3))` when `n > 3`, degenerate `[r, r]` when `|r| = 1`; zero variance ⇒ unavailable; rolling history via `np.cumsum` sums; beta = `s_xb/s_bb`. Reads `pair_trading/bar_store` `[POST-MERGE SYNC]`. | Generalised as `fisher_corr` + `kalman_beta` with parity tests. |
| F4 | `chart_markers` router: global user markers, ≤ 128, exact UTC millisecond timestamps (`YYYY-MM-DDTHH:MM:SS.mmmZ`), `store.read_chart_markers()`; the router is in `UTILITY_ROUTERS`. | Catalog query reads markers through the store; marker router untouched. |
| F5 | Guard: every file under `api/routers/` is in `PAGE_ROUTER_CONTRACTS` or `UTILITY_ROUTERS`; a contract's `domains` must be registered domains and its `health_files` must contain `ChartHealth`/`chart_health`; `sqlite3.connect(`/`duckdb.connect(` only in allowlisted files; no raw `os.replace(`/`.to_parquet(` outside `cache.py`. | `catalog.py` gets a page contract; it opens no database itself. |
| F6 | `ChartHealth` (`api/models/screener.py`: `state ∈ {current, warning, unavailable}`, `reasons`, `source`, `as_of`, `fetched_at`, `reason`, `upstream_dataset`, `next_attempt_utc`) and `chart_health.chart_health_for_status(status, …, dataset_id=…)` already exist. | Per-series health reuses them unchanged. |
| F7 | Step 1: `catalog_store.as_of(series_ids, t0, *, ingest_cutoff, start, availability)`, `latest()` (diagnostic, not causal), `series_registry`, vintage classes, `CAUSAL_READERS` and a `CAUSAL_MODULES` tuple read by the canary's AST completeness check; `mysite-research-worker` + `experiments_queue.py` (WAL, leases); the worker never opens `cache/`; `mysite-api` HTTP routes never open `experiments.sqlite3` (Step 1 matrix). | Step 2 reads the lake only through `catalog_store`; heavy work goes to the worker (amendment A2 below). |
| F8 | Python 3.12 (`api/.python-version`); `uv.lock` is universal (has `python_full_version >= '3.14'` forks) with `numpy 2.5.3`, `pandas 3.0.6`, `scipy 1.18.1`, `statsmodels 0.15.0`, `pyarrow 25.0.1`, `duckdb 1.5.5`, `narwhals` present; **no** `polars`, `numba`, `river`, `ruptures`, `stumpy`, `dcor`. Wheel packages: `analytics, data, models, routers`. | New pins listed in (c); a `<3.14`-only package needs a marker. |
| F9 | PyPI (read 09-12-26): `polars 2.2.0` (MIT; 2.x removed `min_periods=` in favour of `min_samples=`, `to_numpy(zero_copy_only=)` became `allow_copy=`); `river 0.27.0` (BSD-3; needs `numpy>=2.2.5,<3`, `scipy>=1.14.1,<2`, `narwhals>=2.28`); `ruptures 1.1.10` (BSD-2; `requires_python >=3.9,<3.14`); `stumpy 1.14.1` (BSD-3; `numba>=0.61.2`); `numba 0.68.1` (BSD; `numpy<2.6`); `llvmlite 0.50.0`; `dcor 0.7` (**MIT**, verified; needs `numba`, `joblib`, `array-api-compat`). | Pins in (c); numba caps numpy below 2.6. |
| F10 | Domains (`VALID_DOMAINS`): direction, screener, equities, regime, bitcoin_context, narrative, pairs, onchain, perp, attention, pair_trading (+ `research_lake` from Step 1). Existing readers: `cache.read_ohlcv`, `read_liquidity_series`, `read_onchain_series`, `read_narrative_series`, `read_exchange_series`, `read_liqtide_history`; `htf_store.load_dataset`; `regime/components.build_net_liquidity`, `build_stablecoin_supply`, `build_broad_dollar`, `build_rrp_release`, `build_etf_flows`; `direction_sources.build_catalogue`. Routers are registered in `api/main.py` (`app.include_router`). | Source inventory below. |

---

## (a) Unified Cross-Module Series Catalog API

### Files and contract

- `api/routers/catalog.py`: thin router, `prefix="/api/catalog"`. Registered in `api/main.py`.
- `api/models/catalog.py`: strict Pydantic models (`extra="forbid"`), imports and embeds `ChartHealth`.
- `api/analytics/catalog/`: `registry.py` (source registry, index), `sources.py` (one `CatalogSource` per domain),
  `query.py` (read → transform → trim → decimate), `decimate.py`, `jobs.py` (diagnostic jobs, see A2).
- Guard entry (the only change to `PAGE_ROUTER_CONTRACTS`):
  `"catalog.py": {"domains": CATALOG_DOMAINS, "health_files": ("models/catalog.py",)}` where `CATALOG_DOMAINS` is a
  literal tuple equal to the set of domains with a registered `CatalogSource` (gate S2-G1 asserts equality both ways).
- The router opens no database, file or network itself: lake reads go through `catalog_store` (Step 1), other reads
  through each domain's existing reader, freshness through `chart_health_for_status`, markers through
  `api.data.chart_markers.read_chart_markers`. All compute runs in `run_in_threadpool`, never on the event loop.

### Series identity

One grammar for everything, Step 1's: `{family}:{source_id}:{instrument}:{interval}:{field}`, regex
`^[a-z0-9_]+:[a-z0-9-]+:[A-Za-z0-9._-]+:(15m|1h|4h|1d|1w|-):[a-z0-9_]+$` (Step 1's regex plus `1w`, which exists only
as a derived catalog series, never in the lake). In-house derived series use `source_id = justowling`.
**One id, one entry:** when the lake holds a `series_id` and its dataset is on, the lake copy is canonical; otherwise
the same id is served from the existing cache reader as `mutable_warning`. Turning the lake off therefore never
removes a series from the catalog (rollback-safe), it only downgrades its vintage class.

### Step 2 source inventory

| Domain | Source (read-only) | Series (examples) | Vintage class | `dataset_id` |
|---|---|---|---|---|
| `screener` | lake `ohlcv:hyperliquid-perp:*`; else `cache.read_ohlcv` | `ohlcv:hyperliquid-perp:BTC:4h:{open,high,low,close,volume}` | `raw_exchange` / `mutable_warning` | `screener_ohlcv` |
| `regime` | lake `macro:fred:*` (ALFRED); else `cache.read_liquidity_series`; derived via `components.build_net_liquidity`, `build_stablecoin_supply`, `build_broad_dollar`, `build_rrp_release`, `build_etf_flows` `[PLAN VERIFY: each builder reads caches only]` | `macro:fred:WALCL:-:value`, `regime:justowling:net_liquidity:1d:value` | `bitemporal_alfred` / `mutable_warning` | `fred_liquidity`, `defillama_stablecoins`, `liqtide`, `regime_composite` |
| `bitcoin_context` | `htf_store.load_dataset()` raw factors; normalised factors via `htf_evidence.normalized` | `htf:justowling:BTC:1d:mvrv`, `…:mvrv_rank` | `mutable_warning` | `htf_evidence` |
| `onchain` | lake `onchain:*` snapshots; else `cache.read_onchain_series`; derived via `comparison.build_comparison_series` | `onchain:growthepie:base:1d:active_addresses`, `onchain_cmp:justowling:base:1d:rolling_z_180_ema28` | `immutable_snapshot` / `mutable_warning` | `onchain_growth` |
| `perp` | lake `funding:*`, `perp:hyperliquid:*` (Step 1 b5); else the same ids from `daily_store.read_events` / `snapshot_scan` | `funding:binance:BTC:-:rate`, `perp:hyperliquid:ETH:1d:impact_spread_bps` | `raw_exchange`, `immutable_snapshot` / `mutable_warning` | `perp_positioning` |
| `research_lake` | lake `universe:*`, `flows:*`, `stablecoins:*` | `universe:hyperliquid-perp:LOOM:-:listed` | lake classes | Step 1 lake datasets |
| `narrative` | `cache.read_narrative_series`, `read_exchange_series` | `[POST-MERGE SYNC]` (slice A ids) | `mutable_warning` | `narrative_proxies` `[POST-MERGE SYNC]` |
| `pair_trading` | `bar_store` bars and `co_movement` rolling r | `[POST-MERGE SYNC]` (finalised ids) | `mutable_warning` | `pair_trading_collector` `[POST-MERGE SYNC]` |
| `direction` | `direction_sources.build_catalogue()` observations `[PLAN VERIFY: shape and cache-only]` | `direction:justowling:ltf:1d:balance` (roadmap example) | `mutable_warning` | `direction_workbench` |
| `equities`, `pairs`, `attention` | **Not indexed in Step 2** (open question 3). | — | — | — |

Every `CatalogSource` implements `list_series() -> list[SeriesMeta]` and
`read(series_ids, from_ms, to_ms, *, warmup_points, as_of_ms, ingest_cutoff) -> pl.DataFrame[ts_ms, value | ohlc, known_ms]`
and must pass the deny-network fixture (S2-G2). Sources never write, never fetch, never trigger a refresh.

### `GET /api/catalog/series`

Query: `q` (case-insensitive substring of `series_id`/`display_name`, ≤ 64 chars), `domain`, `vintage_class`,
`family`, `limit` (1–500, default 200), `cursor` (opaque, stable sort by `series_id`).
Response `CatalogSeriesList{generated_at, series: [SeriesMeta], next_cursor}`; `SeriesMeta`:

| Field | Type | Rule |
|---|---|---|
| `series_id` | str | Grammar above. |
| `domain` | str | One of `CATALOG_DOMAINS`. |
| `display_name`, `unit` | str | Plain English, no banned verdict tokens (same `BANNED_COPY_RE`). |
| `cadence` | `15m│1h│4h│1d│1w│event` | `event` for `interval = '-'`. |
| `default_scale` | `linear│log│percent│bps│zscore│rank_0_100` | Per source; prices `log`, rates `bps`/`percent`. |
| `vintage_class` | Step 1 closed set | Lake class when served from the lake, else `mutable_warning`. |
| `causal_availability_rule` | `as_of_knowledge_ts│exchange_close_backfill_opt_in│not_causal_mutable` | `exchange_close_backfill_opt_in` only for `raw_exchange` series with `interval ≠ '-'` (Step 1 read rule 4, unchanged). |
| `first_event_ms`, `last_event_ms` | int ms │ null | Lake: catalog min/max `event_ts_utc`; others: reader span. |
| `dataset_id` | str | Registered `DatasetSpec`; drives health. |
| `freshness` | `ChartHealth` | `chart_health_for_status(dataset state, dataset_id=…)`. |
| `source_kind` | `lake│cache│page_analytics` | |
| `ohlc_group` | str │ null | Shared prefix for the five OHLCV siblings, so a pane can request `kind="ohlc"`. |

The index is rebuilt at most every 60 s in-process (keyed by the lake's max `run_seq` and source generations); p95
≤ 300 ms on a 2,000-series fixture.

### `POST /api/catalog/query`

Body ≤ 64 KiB (bounded stream read, as in `chart_markers._bounded_body`), strict model:

```
{ "from_ms": int, "to_ms": int,                       # UTC epoch ms, from < to, span ≤ 20 years
  "viewport_px": int,                                 # 50–4096
  "as_of_ms": int | null,                             # knowledge cutoff (lake series only); null = latest knowledge
  "ingest_cutoff": int | null,                        # Step 1 run_seq cutoff; recorded in the response
  "panes": [ { "pane_id": str,
               "series": [ { "ref_id": str, "series_id": str, "kind": "line" | "ohlc",
                             "with": [series_id] | null,                   # second input for two-input transforms
                             "transforms": [ { "op": str, ...params } ],   # ≤ 6, applied left to right
                             "decimation": "auto" | "minmax" | "ohlc" | "lttb" | "none" } ] } ] }
```

Limits: ≤ 8 panes, ≤ 6 series per pane, ≤ 24 series per request, ≤ 2,000,000 native points read per request
(incl. warm-up), unknown `op` or param ⇒ 422, any limit + 1 ⇒ 422 (`413` for body size). When `as_of_ms` is set,
every series is read through `catalog_store.as_of(…, t0=as_of_ms, ingest_cutoff)`; a `mutable_warning` series in
such a request returns `state="refused_mutable"` and no data (never silently mixed). With `as_of_ms = null` lake series
use `latest()` and the response says `as_of_mode="latest"`.

Response `CatalogQueryResponse`:

```
{ "generated_at", "request_sha256", "as_of_mode": "as_of" | "latest", "as_of_ms", "ingest_cutoff",
  "panes": [ { "pane_id", "series": [ {
      "ref_id", "series_id", "kind", "state": "ok" | "empty" | "unavailable" | "refused_mutable" | "queued" | "failed",
      "job_id": str | null,                                     # diagnostics only (A2)
      "timestamps_ms": [int],                                   # strictly increasing, within [from_ms, to_ms]
      "values": [float | null] | null,                          # kind=line
      "ohlc": {"open": [...], "high": [...], "low": [...], "close": [...], "volume": [...]} | null,
      "gap_flags": [bool],                                      # true = a gap lies before this point (or inside its bucket)
      "as_of_dates": [str | null],                              # per point: effective knowledge time (ISO Z); null for mutable
      "transform_chain": [ {op, version, params} ], "causal": bool,
      "badge": null | "RETROSPECTIVE · EXPLORATORY ONLY",
      "decimation": {"method": "none" | "ohlc" | "minmax" | "lttb", "bucket_ms": int | null,
                     "native_points": int, "output_points": int},
      "extras": {...} | null,                                   # bands, CI, matrices, fans (typed per op)
      "chart_health": ChartHealth } ] } ],
  "markers": [ {"timestamp_ms": int, "kind": "user" | "change_point" | "event", "label": str | null,
                "ref_id": str | null, "op": str | null} ] }                        # ≤ 512, sorted
```

All arrays of one series have equal length. NaN, ±inf and missing values are `null` (never 0). `chart_health` is the
dataset health from F6 plus series reasons appended in fixed order: `vintage-mutable`, `gaps-in-window`,
`warmup-short` (first non-null output later than `from_ms` because history is short), `decimated`,
`budget-exceeded`. User markers come from `read_chart_markers()` filtered to `[from_ms, to_ms]`; change-point markers
from causal drift ops (exact timestamp of the confirming observation).

**Execution order (invariant):** read native rows for `[from_ms − warmup, to_ms]` → reindex to the cadence grid
(regular cadences) → transform chain at native resolution → trim to `[from_ms, to_ms]` → decimate. Transforms never run
on decimated data, and decimation never runs before a transform. A process-wide semaphore allows 2 concurrent
queries; a query whose estimated read exceeds the point cap returns `state="unavailable"`, reason `budget-exceeded`.

### Decimation (`api/analytics/catalog/decimate.py`)

- **Trigger:** native points in window `N`; `minmax` and `ohlc` decimate only when `N > 2·viewport_px`; `lttb` only when
  `N > viewport_px`. Otherwise `method="none"` and the native points are returned.
- **Bucket grid:** `bucket_ms = ceil((to_ms − from_ms)/viewport_px)`, rounded **up** to a multiple of the native step
  (regular cadences) and, at ≥ 1 day, to whole UTC days; buckets aligned to epoch multiples
  (`floor(ts/bucket_ms)·bucket_ms`) so panning never re-buckets overlapping data.
- **Exact OHLC buckets** (`kind="ohlc"`): open = first bar's open, high = max high, low = min low, close = last bar's
  close, volume = sum; timestamp = bucket start; a bucket with no bar emits nothing and sets `gap_flags` on the next
  bucket; equal to a pandas `resample(…, origin="epoch").agg(first, max, min, last, sum)` reference, bit for bit.
- **Min-Max Envelope** (default for funding, perp, on-chain, spreads, indicators and every transform output): per
  bucket emit the minimum and the maximum point **at their original timestamps**, in chronological order (one point if
  they coincide); an all-null bucket emits nothing and flags the next point. The global minimum and maximum of the
  window and every bucket extreme survive by construction.
- **LTTB:** only when the request says `"lttb"`; never chosen by `auto`; run per contiguous non-null segment (first and
  last points kept), output ≤ `viewport_px`. `auto` = `ohlc` for `kind="ohlc"`, otherwise `minmax`.
- Zooming in is a new request; the server always returns `native_points`, so the client (Step 3–4) knows when it has
  full resolution.

### Amendment A2 to Step 1 (process matrix), needed for diagnostics

Retrospective diagnostics use numba (`stumpy`, `dcor`) and super-linear algorithms; running them inside `mysite-api`
risks JIT stalls that trip `mysite-watch-api` (Step 1 F7). They run only in `mysite-research-worker`:
- the API materialises the (already causal-transformed) native inputs, writes them as one Arrow IPC blob, and enqueues
  a `diagnostic_transform` job through `experiments_queue.py` (WAL, `BEGIN IMMEDIATE`, short transactions);
- additive table `job_blobs(job_id, role ∈ {input, output}, sha256, bytes, arrow_ipc BLOB)` (≤ 8 MiB per blob),
  `experiments.sqlite3` schema version 1 → 2 (additive only); `params_sha256` = SHA-256 of op, params, input blob
  sha256 and transform `version`; an identical `done` job is reused (no recompute);
- the query returns `state="queued"` + `job_id`; `GET /api/catalog/jobs/{job_id}` returns status and, when done, the
  same series object shape; results older than 7 days are deleted by the worker's own housekeeping;
- the worker still never opens `cache/`, `supervisor.sqlite3` or `direction/history.sqlite3` and makes no network call
  (its inputs arrive in the blob).
This changes Step 1's matrix row "`mysite-api` HTTP routes → `experiments.sqlite3`: none" to "catalog router only:
enqueue and read through `experiments_queue.py`" (open question 2). No allowlist change: `experiments_queue.py` is
already the named D-39 entry.

---

## (b) Composable transform library (`api/analytics/transforms/`)

### Structure and metadata

```
api/analytics/transforms/
  base.py           TransformSpec, TransformResult, shared gap/window helpers
  registry.py       TRANSFORMS: dict[str, TransformSpec] (retrospective entries reference modules by dotted path, imported lazily)
  pipeline.py       run_chain(...) for the catalog; feature_pipeline(...) for later backtests (causal only)
  causal/           robust_z.py, pct_rank.py, kalman.py, corr.py, drift.py, volatility.py, drawdown.py, event_composite.py
  retrospective/    ccf.py, regime_heatmap.py, dependence.py, pelt.py, matrix_profile.py
```

`TransformSpec(op, version, causal: bool, inputs: 1|2, params_model, min_periods(params) -> int,
warmup_points(params) -> int, output ∈ {series, series_bands, markers, lag_profile, matrix, fan, segments},
cost_class ∈ {inline, worker}, badge)`. Rules enforced at import and by guards (S2-G10):
- `causal=True` ⇔ module under `causal/` ⇔ `cost_class="inline"` ⇔ `badge=None`.
- `causal=False` ⇔ module under `retrospective/` ⇔ `cost_class="worker"` ⇔ `badge="RETROSPECTIVE · EXPLORATORY ONLY"`.
- `feature_pipeline(chain)` (the only entry point Step 5 may use) raises `RetrospectiveTransformError` for any
  `causal=False` op, before reading data. A chain is causal only if every op is causal; a causal op downstream of a
  retrospective op is itself retrospective in the response.
- `causal/` modules import nothing from `retrospective/`, `ruptures`, `stumpy`, `dcor`, `numba`,
  `statsmodels.tsa`; `retrospective/` is imported only by the research worker; after `import api.main`, none of
  `numba`, `stumpy`, `dcor`, `ruptures` is in `sys.modules`.
- **Canary wiring:** Step 1's `CAUSAL_MODULES` gains `"api.analytics.transforms.causal"`, and
  `catalog_store.CAUSAL_READERS` gains one parametrised reader `as_of_transformed(series_ids, t0, *, chain,
  ingest_cutoff)` (= `as_of` then `run_chain`). The canary parametrises over every `causal=True` entry of `TRANSFORMS`,
  so a new causal transform is tested automatically, with the Step 1 P1–P6 perturbations and `max diff == 0.0`.

### Global window and missing-value rules (apply to every transform)

M1. **Grid first.** Regular cadences are reindexed to the full native grid before any window, so a missing bar is a
null position (windows count expected positions, F2), never a silently shorter window. Event series (`cadence=event`)
use observation-count windows.
M2. **No fill.** No forward fill, back-fill, interpolation or zero-fill, ever. Before `min_periods` the output is
`null` (zero back-fill). A null input position gives a null output at that position for pointwise and window outputs;
state-space and detector ops skip the update (below).
M3. **Explicit `None`.** NaN, ±inf and undefined results serialise as `null`.
M4. **Flat guard.** Any scale `≤ 1e-12` follows the op's stated fallback (never a division blow-up).
M5. **Pairwise deletion** for two-input ops; no return spans a gap (F3).
M6. **Prefix invariance.** For a causal op `T`, `T(x[:k+1])[k] == T(x)[k]` bit for bit for every `k`.
M7. **Determinism.** float64 throughout; fixed seeds for every random step; outputs identical across runs and
platforms within the same pinned versions (bootstrap/permutation included).

### Causal transforms (`causal=True`, inline)

| op | Definition (exact) | Params (default) | `min_periods` | Output |
|---|---|---|---|---|
| `robust_z` | Trailing window `W_t = x[t−w+1..t]` (current included, as F1). Valid count `n ≥ ⌈f·w⌉` else null. `med = median(W)`, `s = 1.4826·median(|W − med|)`; if `s ≤ 1e-12`: `s = (Q75 − Q25)/1.349` (linear quantiles); if still `≤ 1e-12`: output `0.0` (F1 flat guard). `z_t = (x_t − med)/s`; `x_t` null ⇒ null. | `w` (180; 20–2,000), `f` (0.8) | `⌈0.8·w⌉` | series + bands ±2, ±3 |
| `pct_rank` | Generalises F2: prior positions `[max(e, t−w), t)`, `n` finite; require `n ≥ m` and `n ≥ 0.90·(t − lo)`; `p = (#prior < x_t + 0.5·#prior == x_t)/n`. `scale="pct"` ⇒ `100p` (0–100); `scale="signed"` ⇒ `2p−1` (`lower=True` ⇒ `1−2p`). Invariant to strictly increasing maps of `x`. | `w` (1460), `m` (365), `scale` ("pct"), `lower` (false), `eligibility` (series start) | `m` | series + bands 10/90 |
| `fisher_corr` | Rolling Pearson `r` on paired log returns over the last `w` return positions; coverage `n·5 ≥ w·4`; `r` clipped to [−1, 1]; CI `tanh(atanh r ± 1.96/√(n−3))` for `n > 3` and `|r| < 1`, `[r, r]` when `|r| = 1`, null CI when `n ≤ 3`; zero variance ⇒ null. Same cumsum algorithm as `co_movement.history`. | `w` (30 days of bars) | `⌈0.8·w⌉` | series + CI bands |
| `kalman_beta` | State `a_t = (α_t, β_t)`, random walk `a_t = a_{t−1} + w_t`, `w_t ~ N(0, Q)`, `Q = δ/(1−δ)·I₂`; observation `y_t = α_t + β_t·x_t + v_t`, `v_t ~ N(0, R)`. Init on the first `n₀` paired points: `a₀` = OLS fit, `P₀` = OLS covariance, `R` = OLS residual variance (ddof 2); filtering starts at pair `n₀+1`. Standard predict/update; output **filtered** `β_{t│t}`, `α_{t│t}` only, never a smoother `a_{t│T}` (no RTS pass exists in the module; AST guard). Missing pair: predict only, output null, state kept; more than `g` consecutive missing pairs ⇒ re-initialise. Also returns residual `e_t = y_t − (α_{t│t} + β_{t│t}·x_t)` and innovation `ν_t = y_t − (α_{t│t−1} + β_{t│t−1}·x_t)` standardised by `√S_t`. Inputs `on="log_returns"` (F3 rules) or `"levels"`. | `δ` (1e-5), `n₀` (60), `g` (5), `on` ("log_returns") | `n₀ + 1` pairs | beta, alpha, residual, std. innovation |
| `page_hinkley` | `river.drift.PageHinkley`, updated once per non-null input; a marker at the exact timestamp of the update that sets `drift_detected`. Detector state after a detection follows river's own reset. | river defaults pinned in params `[SPIKE: 0.27 signature]` | `min_instances` | markers |
| `adwin` | `river.drift.ADWIN`, same marker rule. | `delta` (0.002), `clock` (32) `[SPIKE]` | `grace_period` | markers |
| `cusum` | Symmetric on standardised input `z`: `S⁺_t = max(0, S⁺_{t−1} + z_t − k)`, `S⁻_t = max(0, S⁻_{t−1} − z_t − k)`; alarm when `S⁺ > h` or `S⁻ > h`, marker at `t`, both reset to 0. Null `z_t`: no update. | `k` (0.5), `h` (5.0) | 1 | markers (+ `S⁺`, `S⁻` series) |
| `vol_parkinson` | `σ²_t = (ln(H_t/L_t))²/(4 ln 2)`, rolling mean over `w` bars. | `w` (20), `annualize` (false) | `w` | series |
| `vol_garman_klass` | `σ²_t = ½(ln(H_t/L_t))² − (2 ln 2 − 1)(ln(C_t/O_t))²`, rolling mean over `w`. | as above | `w` | series |
| `vol_yang_zhang` | Over window `n = w`: `σ² = σ²_o + k·σ²_c + (1−k)·σ²_RS`, `k = 0.34/(1.34 + (n+1)/(n−1))`, `σ²_o` = var(ln(O_t/C_{t−1}), ddof 1), `σ²_c` = var(ln(C_t/O_t), ddof 1), `σ²_RS` = mean(ln(H/C)·ln(H/O) + ln(L/C)·ln(L/O)). The overnight term needs consecutive bars; a bar after a gap has no `o` term and the window is null until refilled. | as above | `w` (+1 lead-in bar) | series |
| `drawdown` | `D_t = P_t / max_{s≤t, valid} P_s − 1`; `anchor="series_start"` (the server reads from the series' first point; capped at 500,000 native points) or `anchor="rolling"` (max over the last `w` positions). Null price ⇒ null, running max unchanged. | `anchor` ("series_start"), `w` (365 days) | 1 | series (≤ 0) |
| `event_composite` | Triggers: user markers (ids), explicit timestamps, or a causal condition on a series (e.g. `pct_rank ≥ 95` on funding) evaluated at each `t`. For each trigger `τ` with the **whole path `[τ−L, τ+H]` at or before the evaluation time** (the query's `to_ms`, or `t0` in the canary), path `r_h = y_{τ+h}/y_τ − 1` (or log); incomplete paths are excluded and counted. Output per `h ∈ [−L, H]`: quantiles 10/25/50/75/90, `n_h`. | `L` (10), `H` (30) bars, `log` (false), `max_events` (200) | 1 complete event | fan |

Unit tests pin each formula against a closed-form or library reference (S2-G9). `vol_*` with `annualize=true`
multiplies the variance by bars per year from cadence (`365 × bars/day` for `crypto_24x7`, 252 for `xnys_cash`
sessions).

### Retrospective diagnostics (`causal=False`, worker only, badge)

| op | Definition | Params (default) | Minimum input | Output |
|---|---|---|---|---|
| `ccf_prewhitened` | Box-Jenkins single-filter pre-whitening. Inputs made stationary (`diff="log_returns"` default, or `diff`, `none`), both demeaned. Fit AR(p) **on x only** (`statsmodels.tsa.ar_model.ar_select_order`, AIC, `p ≤ p_max`, no trend), then apply the **same** filter `φ(B)` to x and y: `ε_t = x_t − Σφ_i x_{t−i}`, `η_t = y_t − Σφ_i y_{t−i}`. `r_k = corr(ε_t, η_{t+k})`, `k ∈ [−K, K]`, positive `k` = x leads. CI: moving-block bootstrap of the aligned pairs per lag, block `b = ⌈n^{1/3}⌉`, `B` resamples, percentile 95%; also reports `±1.96/√n`. Pairwise deletion; segments shorter than `p+1` dropped. | `K` (30), `p_max` (10), `B` (1,000), seed 20261209 | 100 pairs | lag profile + CI |
| `regime_heatmap` | Two conditioning series binned into `q` bins by causal `pct_rank` at each `t`; target forward return over `h` steps (`y_{t+h}/y_t − 1`, hence retrospective). Per cell: `n`, median, mean, hit rate (`> 0`), IQR, Newey-West t-stat of the mean with lag `h−1`. Cells with `n < 15` are masked (values null, `masked=true`, `n` kept). | `q` (5), `h` (5), `w`/`m` as `pct_rank` | 15 per shown cell | matrix |
| `dependence` | Per lag `0..K`: Pearson `r`, unbiased distance correlation (`dcor.u_distance_correlation_sqr`, reported as its signed square root convention stated in the payload), and KSG mutual information (Kraskov algorithm 1, `k` neighbours, Chebyshev metric via `scipy.spatial.cKDTree`: `I = ψ(k) + ψ(N) − ⟨ψ(n_x+1) + ψ(n_y+1)⟩`, nats). p-values by `P` circular-shift surrogates (preserve autocorrelation), seeded. Above 5,000 aligned pairs the most recent 5,000 are used and the payload says so. | `K` (20), `k` (3), `P` (200) | 200 pairs | lag profile |
| `pelt` | `ruptures.Pelt(model, min_size, jump=1).fit(x).predict(pen)`; `model="l2"` default (`"rbf"`, `"normal"` allowed); default `pen = 2·σ̂²·ln n`, `σ̂ = 1.4826·MAD(diff(x))/√2`. Runs on non-null points; breakpoints mapped back to timestamps. | `model`, `min_size` (5), `pen` (auto) | 50 points | segments (start, end, mean) |
| `matrix_profile` | `stumpy.stump(T, m)`; NaN subsequences are excluded (stumpy semantics); top 3 motif pairs and top 3 discords with exclusion zone `⌈m/4⌉`. | `m` (30) | `4·m` points, max 20,000 | profile series + motif/discord spans |

Every diagnostic response has `causal=false`, the badge, `cost_class=worker`, and its inputs' SHA-256 in `extras`.

---

## (c) Execution path, dependencies, files, non-goals, Hard Exit Gate

### `min_periods` summary

| op | `min_periods` | warm-up read before `from_ms` |
|---|---|---|
| `robust_z` | `⌈0.8·w⌉` | `w − 1` positions |
| `pct_rank` | `m` (and 90% completeness) | `w` positions |
| `fisher_corr` | `⌈0.8·w⌉` returns | `w + 1` bars |
| `kalman_beta` | `n₀ + 1` pairs | `max(n₀ + 1, 2,000)` pairs (filter burn-in, so the first visible value does not depend on `from_ms` beyond that horizon; the response states the burn-in) |
| `page_hinkley`, `adwin`, `cusum` | per detector | detectors start at `from_ms − warmup` (2,000 points) and markers before `from_ms` are dropped |
| `vol_parkinson`, `vol_garman_klass` | `w` | `w − 1` |
| `vol_yang_zhang` | `w` + 1 lead-in bar | `w` |
| `drawdown` | 1 | series start (`series_start`) or `w − 1` (`rolling`) |
| `event_composite` | 1 complete event | `L` bars |
| chained ops | sum of the chain | sum of the chain |

`kalman_beta` and the detectors are path-dependent: their values depend on where filtering starts. To keep a value
stable across viewports, the server always starts them at a fixed anchor: the later of the series start and the
UTC-day boundary `from_ms − burn-in` rounded down to a multiple of 30 days. The anchor is in the response, and prefix
invariance (M6) holds for a fixed anchor.

### Polars / Arrow execution path

- **Lake reads:** `catalog_store.as_of` / `latest` gain `output="arrow"` (Step 2 change to a Step 1 file; read path
  only, same registered reader, same SQL) returning a `pyarrow.Table` from DuckDB's Arrow export; the catalog wraps it
  with `pl.from_arrow(table)` (no copy for primitive columns).
- **Cache reads:** existing readers return pandas; `pl.from_pandas` (copy accepted; these series are small).
- **Compute:** each input is materialised once as a contiguous float64 NumPy array (null ⇒ NaN): zero-copy through
  `Series.to_numpy(allow_copy=False)` when the column has no nulls, one explicit copy otherwise. Rolling
  mean/median/quantile use Polars expressions with `min_samples=`; MAD, mid-rank and windowed robust scales use
  `numpy.lib.stride_tricks.sliding_window_view` in blocks of 10,000 rows (bounded memory); state-space and detectors
  are explicit loops over NumPy arrays.
- **Response:** NumPy → Python lists with NaN/inf ⇒ `None`; timestamps as int64 ms.
- **Determinism:** no reductions whose order depends on thread count; S2-G7 runs every causal op with
  `POLARS_MAX_THREADS=1` and with the default and asserts identical bytes.

### Dependency pins (`api/pyproject.toml` main dependencies, `api/uv.lock` via `uv lock`, never `--upgrade`)

| Package | Pin | Licence | Why | Imported by |
|---|---|---|---|---|
| `polars` | `==2.2.0` | MIT | Arrow-native rolling compute (roadmap §8.2 ADOPT). | catalog, causal |
| `river` | `==0.27.0` | BSD-3 | Page-Hinkley, ADWIN (§8.3). | `causal/drift.py` only |
| `ruptures` | `==1.1.10 ; python_full_version < '3.14'` | BSD-2 | PELT (§8.3). Package caps Python below 3.14 (F9). | `retrospective/pelt.py` (worker) |
| `stumpy` | `==1.14.1` | BSD-3 | Matrix Profile (§8.3). | `retrospective/matrix_profile.py` (worker) |
| `dcor` | `==0.7` | MIT (verified) | Unbiased distance correlation (§8.3). | `retrospective/dependence.py` (worker) |
| `numba` / `llvmlite` | lock-resolved (`0.68.1` / `0.50.0` at time of writing) | BSD / BSD-2 + Apache-2.0-LLVM | Required by `stumpy`, `dcor`. Caps `numpy < 2.6`. | never in `mysite-api` |

No `scikit-learn`, `ennemi`, `MLflow` or Julia: KSG MI is implemented on `scipy` (already locked); AR fitting uses the
locked `statsmodels`. Existing locked versions must not change (S2-G14). `[SPIKE: uv lock resolves all pins with
cp312 win_amd64 wheels and the ≥ 3.14 fork stays resolvable with the ruptures marker.]`

### Touched (Step 2)

New: `api/routers/catalog.py`; `api/models/catalog.py`; `api/analytics/catalog/{__init__,registry,sources,query,
decimate,jobs}.py`; `api/analytics/transforms/{__init__,base,registry,pipeline}.py`;
`api/analytics/transforms/causal/{robust_z,pct_rank,corr,kalman,drift,volatility,drawdown,event_composite}.py`;
`api/analytics/transforms/retrospective/{ccf,regime_heatmap,dependence,pelt,matrix_profile}.py`; tests
`api/tests/analytics/transforms/test_{causal_ops,prefix_invariance,parity,retrospective_ops}.py`,
`api/tests/analytics/catalog/test_{decimate,sources,index}.py`, `api/tests/routers/test_catalog.py`,
`api/tests/tooling_guards/test_transform_separation.py`.
Modified: `api/main.py` (one `include_router`); `api/tests/tooling_guards/test_freshness_coverage_guards.py` (one
`PAGE_ROUTER_CONTRACTS` entry and the `CATALOG_DOMAINS` tuple only); `api/tests/tooling_guards/test_causal_canary.py`
(`CAUSAL_MODULES` entry, transform parametrisation); `api/data/catalog_store.py` (Arrow output option and
`as_of_transformed` registration; no write-path change); `api/data/experiments_queue.py` (job kind, `job_blobs`,
schema v2); `api/scripts/research_worker.py` (diagnostic dispatch); `api/pyproject.toml`, `api/uv.lock`.

### Strictly untouched

`api/analytics/onchain/comparison.py`, `api/analytics/htf_evidence.py`, `api/analytics/pair_trading/co_movement.py`
(generalised by new code, not refactored; parity tests import them); `api/routers/chart_markers.py`,
`api/data/chart_markers.py`, `api/models/chart_markers.py`; every other router and model; `api/analytics/chart_health.py`;
`api/models/screener.py`; `api/data/cache.py`, `freshness*.py`, `supervisor_*.py`, `dataset_registry.py` (no new
dataset or domain); all lake write paths and Step 1 datasets; `api/data/perp/**`, `api/data/pair_trading/**`; all of
`web/**`; `UTILITY_ROUTERS`, `LEGACY_*` allowlists and the D-39 connect allowlists.

### Step 2 non-goals

Any `web/` change, chart engine, pane sync, Quant Mode, saved workspaces, keyboard flows (Steps 3–4); backtests,
labels, CV, DSR, PBO, trial ledger, feature consumers of `feature_pipeline` (Step 5+); AI discovery; execution; any
lake write, new dataset, new provider call or new collection; refactoring existing page analytics onto the library;
on-disk result caches outside `experiments.sqlite3`; indexing `equities`, `pairs`, `attention` (open question 3);
WebSockets or streaming; auth or any public endpoint.

### Hard Exit Gate (all must pass; numbers are measured)

| Gate | Test | Pass condition |
|---|---|---|
| S2-G1 Contract | `test_freshness_coverage_guards.py`, `test_catalog.py` | All guards green; the only diff in the guard file is the `catalog.py` contract and `CATALOG_DOMAINS`; `CATALOG_DOMAINS` equals the set of registered source domains (both directions, fails red on a planted mismatch); `models/catalog.py` contains `ChartHealth`; `catalog.py` is not in `UTILITY_ROUTERS`. |
| S2-G2 Listing | `test_index.py`, `test_sources.py` (`deny_network`) | Every lake `series_registry` row and every source series appears exactly once; all `SeriesMeta` fields valid (regex, closed sets, `dataset_id` registered); lake off ⇒ same ids still listed as `mutable_warning`; no source writes a file (tree hash of the data root unchanged); p95 ≤ 300 ms at 2,000 series. |
| S2-G3 Query contract | `test_catalog.py` | Each limit + 1 ⇒ 422, body > 64 KiB ⇒ 413, unknown op/param or extra field ⇒ 422; equal-length arrays; strictly increasing `timestamps_ms` inside `[from_ms, to_ms]`; NaN/inf ⇒ `null`; property test (500 seeded cases): no output value at a position whose required inputs are all null, no value before `min_periods`. |
| S2-G4 Bitemporal | `test_catalog.py` + Step 1 canary fixture | With `as_of_ms`, values and `as_of_dates` equal `catalog_store.as_of` (+ chain) exactly; perturbing lake rows with knowledge `> as_of_ms` leaves the response bytes unchanged; a mutable series ⇒ `refused_mutable`; `exchange_close` only where Step 1 allows it. |
| S2-G5 OHLC buckets | `test_decimate.py` | 15m → 4h and 1h → 1d equal the pandas epoch-aligned reference bit for bit; panning by one bucket leaves all overlapping buckets identical; empty buckets emit nothing and flag the next bucket. |
| S2-G6 Min-Max | `test_decimate.py` | Output ≤ `2·viewport_px`; each bucket's min and max present with original timestamps, chronological; a single 100σ spike in 1,000,000 points survives at 800 px; `auto` never selects LTTB; LTTB output ≤ `viewport_px` with first/last kept. |
| S2-G7 Causality | `test_prefix_invariance.py`, `test_causal_canary.py` | For every `causal=True` op (registry-driven) on seeded fixtures with nulls and gaps, 50 cut points: prefix invariance bit for bit and future perturbation changes nothing at or before the cut; canary over `as_of_transformed` passes with max diff `0.0`; a planted centred-window op fails red; identical bytes with `POLARS_MAX_THREADS=1` and default. |
| S2-G8 Parity | `test_parity.py` | `pct_rank(scale="signed", w=1460, m=365)` equals `htf_evidence.normalized` bit for bit; `fisher_corr` equals `co_movement` rolling history bit for bit and `co_movement_stats` `r`/CI within 1e-12 `[POST-MERGE SYNC]`; `robust_z` flat input ⇒ `0.0` (F1 rule); `kalman_beta` with `δ = 1e-12` tracks expanding OLS β within 1e-6 after 500 pairs; the Kalman module has no smoother symbol (AST). |
| S2-G9 Formulas | `test_causal_ops.py` | Parkinson, Garman-Klass, Yang-Zhang (incl. `k`), drawdown, CUSUM equal closed-form references within 1e-12; CUSUM alarms at the first index past a planted 2σ mean shift as computed by hand; Page-Hinkley and ADWIN detect a planted shift within 200 points and raise ≤ 1 alarm on 10,000 seeded stationary points; `event_composite` never uses an incomplete path. |
| S2-G10 Separation | `test_transform_separation.py` | `feature_pipeline` raises for every `causal=False` op; the import guard fails red on a planted `causal/` → `retrospective/` or `stumpy`/`dcor`/`numba`/`ruptures` import and on a router importing `retrospective/`; after `import api.main` none of `numba`, `stumpy`, `dcor`, `ruptures` is loaded; every diagnostic payload has `causal=false` and the badge; heatmap cells with `n < 15` are masked. |
| S2-G11 Diagnostics | `test_retrospective_ops.py` (run in-process in tests, worker path in `test_research_worker.py`) | CCF: y = x lagged 3 + noise ⇒ peak at `k = +3` outside the CI; two independent AR(1) φ = 0.9 series over 100 seeds ⇒ pre-whitened false-positive rate at `k = 0` ≤ 10% (raw CCF reported for contrast); KSG MI on a bivariate Gaussian ρ = 0.6 (n = 2,000) within 0.03 nats of `−½ ln(1−ρ²)`; `dependence` dCor equals `dcor`'s reference call; PELT recovers 2 planted breaks within ±2 points; `matrix_profile` finds a planted motif pair; identical job ⇒ reused result; the API never runs a diagnostic in-process. |
| S2-G12 Performance | `test_catalog.py` (CI) + PC soak (owner-observed) | 6 series × 100,000 native points with `robust_z` + Min-Max at 1,600 px: p95 ≤ 1.5 s on CI; the point cap returns `budget-exceeded`, not a timeout; PC: 30 min of mixed queries and diagnostic jobs ⇒ 0 `mysite-watch-api` restarts of `mysite-api`, `supervisor_heartbeat` max gap < 60 s. |
| S2-G13 No page change | `test_lake_rollback.py` (Step 1) extended + Playwright baseline | Every existing page router's JSON is byte-identical to the pre-Step-2 baseline; zero files changed under `web/`; Playwright pass counts unchanged. |
| S2-G14 Dependencies | `uv lock --check`, licence check | Lock diff adds only the packages above and their transitive deps; no existing locked version changes; licences recorded in the PR. |

---

## Open questions (owner: j)

1. **ruptures and Python 3.14.** `ruptures 1.1.10` declares `<3.14`. Pin with the marker (PELT reports
   `unavailable` on 3.14 until ruptures updates; recommended), or narrow `requires-python` to `<3.14`?
2. **Amendment A2.** Allow the catalog router to enqueue and read diagnostic jobs in `experiments.sqlite3` through
   `experiments_queue.py`, so numba-based diagnostics never run inside `mysite-api` (recommended)? The alternative,
   capped in-process diagnostics, risks JIT stalls that trip the watchdog.
3. **Domain coverage.** Step 2 indexes screener, regime, bitcoin_context, onchain, perp, research_lake, narrative and
   pair_trading `[POST-MERGE SYNC]`, and direction. Add `equities`, `pairs` and `attention` now (each needs a verified
   cache-only reader), or in a later step?
4. **Regime heatmap.** The brief lists it as retrospective; roadmap §3 says "Yes (trailing bins)". The bins are causal
   but the forward return is not, so this SPEC follows the brief (`causal=False`). Confirm.
5. **Default display mode.** Without `as_of_ms`, lake series use latest knowledge (`as_of_mode="latest"`, display
   only). Keep, or require `as_of_ms` on every query?
