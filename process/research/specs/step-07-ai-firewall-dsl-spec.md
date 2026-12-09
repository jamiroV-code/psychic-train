---
name: research:step-07-ai-firewall-dsl-spec
description: "Step 7 SPEC of the quant-platform roadmap: a physical 3-zone data firewall (api/data/research/zone_gateway.py) with immutable zone plans and a single-use Zone-3 seal in experiments.sqlite3 (schema 3 -> 4), a constrained typed causal expression AST DSL (api/analytics/research/dsl.py) compiled onto Step 2 feature ops with complexity caps, canonical serialization and an anti-homogenization gate, a deterministic Zone-1 feature pre-screener (Rank IC, dcor, KSG MI, ONC), isolation guards and the Step 7 hard exit gate."
keywords: step 7, ai firewall, zone gateway, zone 1, zone 2, zone 3, holdout vault, single-use seal, experiments.sqlite3, schema v4, dsl, expression ast, causal operators, rob_z, pct_rank, ema, delta, ratio, kalman_resid, corr, if_regime, clip, window grid, complexity cap, ast_canonical, structural similarity, anti-homogenization, compiler, feature_pipeline, backtestspec, causal canary, prescreen, rank ic, dcor, ksg, onc, isolation guards
date: 09-12-26
revision: r1 (09-12-26)
status: DRAFT SPEC (no PLAN, no code). Depends on D-41 approval and Steps 1 (r5), 2 (r3), 5 (r3), 6 (r2.2).
---

# Step 7: AI data firewall and causal expression DSL

**STATUS: DRAFT SPEC (PENDING VALIDATE AND POST-MERGE SYNC).** No PLAN, no code. `[POST-MERGE SYNC]` tags are
re-read on `main` after the Narrative and Pair Trading merges; `[STEP-n SYNC]` tags against that step's merged code,
all before PLAN.

## Summary

Step 7 builds the safety rails that AI discovery (Step 8) will run inside, and nothing that calls a model. (a) A
**zone gateway** splits one calendar timeline into an immutable Zone 1 (discovery, ~60%), Zone 2 (validation, ~25%)
and Zone 3 (sealed holdout, ~15%) and is the only way research code can read the lake; the limits are checked in
code on every read, never in a prompt. Zone 3 opens exactly once per frozen `spec_hash`, after an owner unlock made at
the PC's terminal. (b) A **typed causal expression DSL** lets a hypothesis be written as data (a small JSON tree of 9
audited operators on a coarse window grid), capped at 7 nodes and 3 numeric parameters, serialised canonically into
Step 6's `trials.ast_canonical`, rejected when it is more than 70% similar to an earlier trial, and compiled onto Step
2's feature ops, so Step 1's canary covers it. (c) A **deterministic pre-screener** (Zone 1 only, in the worker)
ranks candidate features by Rank IC, distance correlation and mutual information and collapses collinear proxies to
ONC cluster leaders. Step 7 adds no route, no page, no network client and no lake write.

## Source hierarchy and conflicts resolved

Order: (1) `main` @ `916f1a58`; (2) `process/context/{decisions,north-star,architecture}.md`,
`api/tests/tooling_guards/`; (3) `governance-d39-d42-draft.md` (D-41), Step 1 r5, Step 2 r3, Step 5 r3
(`claude/quant-step5-backtest-spec` @ `3c3cee94`), Step 6 r2.2 (`claude/quant-step6-validation-spec` @ `1776745e`);
(4) roadmap §5.1, §5.2, §8.3 only.

| # | Lower source says | Higher source says | Spec follows |
|---|---|---|---|
| C1 | `ema`, `delta`, `ratio`, `if_regime`, `clip` are DSL operators (§5.2). | Step 2 r3 has no such feature ops; the brief says DSL operators map onto Step 2 primitives and never duplicate transform math. | Step 7 adds them as **Step 2 `feature` ops** in `api/analytics/transforms/causal/` (same registry, M1–M7, S2-G7, canary). `dsl.py` holds no arithmetic on data. `[STEP-2 SYNC]` |
| C2 | `corr` on any two series (§5.2). | Step 2 `fisher_corr` works on paired log returns only. | `fisher_corr` gains `on ∈ {log_returns, levels}` (version bump); the DSL picks `log_returns` only when both inputs are positive price-like series. `[STEP-2 SYNC]` |
| C3 | DSL compiles into `feature_pipeline`. | Step 2's chain is linear (one primary input, raw bound inputs). | Step 7 adds `feature_pipeline.run_dag(dag)`: nodes are the same registered feature-op calls in topological order; still `feature`-only. `[STEP-2 SYNC]` |
| C4 | DSL compiles into a `BacktestSpec`. | Step 5 r3 `basket` signals are a direction lane or a `target_series` of lake weights through a registered causal transform with `threshold_band`. | New `basket` signal source `dsl` (`{ast_canonical, ast_hash}`), evaluated by `run_dag` over `decision_frame`, then Step 5's `threshold_band(entry, exit)`. `[STEP-5 SYNC]` |
| C5 | Step 5 `data.py` reads `catalog_store.as_of` directly. | Brief: zone limits must be enforced in code for every automated read. | `decision_frame` / `outcome_frame` take a required `gateway` argument for jobs whose `zone` is not `research`; reads then go through `ZoneGateway` only. Step 6 human campaigns (`zone='research'`) are unchanged. `[STEP-5 SYNC]` |
| C6 | Step 6 `ensure_schema` raises on `user_version > 3`. | Brief: Step 7 migrates `3 → 4`. | Sequential migration `3 → 4` added; the raise moves to `> 4`. `trials.zone` gains `zone1`, `zone2`, `zone3`. `[STEP-6 SYNC]` |
| C7 | D-41 draft: discovery traffic in `llm_discovery_client.py`; PySR optional. | Brief: Step 7 excludes the LLM client and PySR. | Step 7 ships **no** network module; S7-G10 asserts zero network imports with no exception. Step 8 adds the single named exception. |
| C8 | Step 2: `transforms/retrospective/` is imported only by the research worker. | (c) reuses `dependence` primitives. | The allowance widens to `api/analytics/research/prescreen.py`, itself worker-only. `[STEP-2 SYNC]` |

## Facts on `main` and in validated specs that shape Step 7

| # | Fact | Consequence |
|---|---|---|
| F1 | `test_import_boundary.py`: AST helper `imported_modules()`, `NETWORK_ROOTS = {scrapling, urllib.request, http.client, httpx, requests, socket, playwright, curl_cffi, patchright}`; only named files may import them (today the tooling fetch tiers). | Same detector, applied to `api/data/research/**` and `api/analytics/research/**` with an empty allowance (S7-G10). |
| F2 | `test_approval_store_guard.py`: no `*.approval.json` in the repo, `.gitignore` covers `*.approval.json` and `**/approvals/`, gate modules stdlib-only (AST `non_stdlib_imports`), and the gate's constructor token `_TOKEN = object()` is never exported. | `zone_gateway.py` uses the same capability-token pattern; no zone file or seal artefact is ever tracked. |
| F3 | Step 1: `catalog_store.as_of(series_ids, t0, *, ingest_cutoff, start, availability)`; `effective_knowledge_ts` (with `exchange_close` for backfill rows); `run_seq` cutoffs; `CAUSAL_READERS` / `CAUSAL_MODULES`; M7 lake gate; worker never opens `cache/`, no network. | The gateway wraps `as_of` and checks event **and** effective-knowledge time. |
| F4 | Step 2 r3: feature ops `robust_z`, `pct_rank`, `fisher_corr`, `kalman_beta` (field `residual`), `drift` ops, `vol_*`, `drawdown`; `feature_pipeline` accepts only `feature` ops; flattened canary schema; `dependence` (dCor, KSG) is a worker diagnostic. | DSL operators map onto these (and the C1 additions). |
| F5 | Step 5 r3: `BacktestSpec` (`kind`, `period`, `ingest_cutoff` required, basket legs, `threshold_band`); error codes incl. `noncausal-transform`, `mutable-series`, `ingest-cutoff-required`; worker-only engine. | Compiler target (C4); same error codes reused. |
| F6 | Step 6 r2.2: `experiments.sqlite3` v3; `experiments_queue.py` sole opener with sequential idempotent `ensure_schema`; append-only hash-chained `campaigns`, `trials` (`initiator`, `spec_hash`, `ast_canonical`, `zone`), `validation_reports`; file-drawer rule (trial row before metrics); `validation/onc.py` (Marchenko–Pastur denoise, ONC via `scipy.cluster.vq.kmeans2` + NumPy silhouette); Rank IC = `scipy.stats.spearmanr` semantics; worker liveness ⇒ 503 `worker-offline`. | Zone tables extend the same file the same way; prescreen reuses Step 6 ONC and IC code. |
| F7 | D-41 draft: proposals as schema-validated data, never code; zones physically separate; worker has no network; nothing machine-proposed reaches a page or owner file without owner approval. | Step 7 implements the zone and DSL parts; it is blocked on D-41 approval. |

---

## (a) Physical 3-zone data firewall — `api/data/research/zone_gateway.py`

### Zone plans (immutable)

- **One plan, one calendar.** A zone plan splits one UTC calendar timeline `[timeline_start_day, timeline_end_day]`
  for every series at once (a single calendar split, so no series can leak another's later zone). Created only by the
  owner CLI `python -m api.scripts.zone_plan create --start YYYY-MM-DD --end YYYY-MM-DD --z3 0.15` (interactive
  terminal required, (a) Zone 3) and never by a worker job or route.
- **Boundaries.** With `D` = day count of the timeline: `z1_end_day = start + ⌊0.60·D⌋`, `z2_end_day = z1_end_day +
  ⌊0.25·D⌋`, Zone 3 = `[z2_end_day, end]` (`z3` ∈ [0.15, 0.20], default 0.15; Zone 2 absorbs the rounding). Zones are
  half-open: Zone 1 = `[start, z1_end_day)`, Zone 2 = `[z1_end_day, z2_end_day)`, Zone 3 = `[z2_end_day, end + 1d)`.
  Each zone also has a **knowledge horizon** `H_z` = its end day at 00:00 UTC.
- **Pinned data snapshot.** The plan stores `ingest_cutoff` = the newest committed lake `run_seq` at creation. Every
  read under the plan uses exactly that cutoff; a caller cannot pass another.
- **Never recycled.** A day that is Zone 3 in any plan is Zone 3 in every later plan (a later plan may only extend the
  timeline forward, and its Zone 1 and Zone 2 must end at or before the earliest earlier Zone 3 start). Data after
  `timeline_end_day` belongs to no zone and is unreadable by research code until a new plan covers it.
- **Storage** (`experiments.sqlite3`, `user_version` 3 → 4 by `experiments_queue.ensure_schema`, sequential and
  idempotent per Step 6; the raise moves to `> 4`; `SQLITE_CONNECT_ALLOWLIST` unchanged): `zone_plans(seq PK, plan_id
  UNIQUE, created_utc, timeline_start_day, timeline_end_day, z1_end_day, z2_end_day, z3_fraction, ingest_cutoff,
  created_by='owner', prev_digest, digest UNIQUE)`; `BEFORE UPDATE/DELETE` triggers `RAISE(ABORT, 'append-only
  zone plan')`; hash chain as Step 6. `trials.zone` accepts `zone1 | zone2 | zone3` in addition to Step 6's `research`;
  a zone trial also records `plan_id` in `spec_json`.

### Gateway contract

`ZoneGateway` is constructible only with the module-private `_ZONE_TOKEN = object()` (never exported, F2), and only
`api/scripts/research_worker.py`'s dispatcher receives it, through `zone_gateway.open_for_job(conn, job_row,
_ZONE_TOKEN)`. The dispatcher derives `(plan_id, zone)` from the **job row** (written at enqueue, validated), never from
job parameters. A gateway exposes only:

| Method | Rule (`Z` = the gateway's zone, `E_Z` its exclusive end day, `H_Z` its knowledge horizon) |
|---|---|
| `as_of(series_ids, t0, *, availability='observed')` | Requires `t0 ≤ H_Z`; calls `catalog_store.as_of(series_ids, t0, ingest_cutoff=plan.ingest_cutoff, start=plan.timeline_start, availability)`; then asserts every returned row has `event_ts_utc < E_Z` and `effective_knowledge_ts ≤ H_Z` (a row failing it raises, never filtered silently). |
| `outcome_frame(series_ids, start, end)` | Realized history for labels (Step 5 d0): requires `plan.timeline_start ≤ start ≤ end < E_Z`; reads with `t0 = H_Z`. A forward window that would cross `E_Z` is refused, so labels near a zone end are `missing-forward-bar`, never read from the next zone. |
| `series_meta(series_ids)` | Registry metadata only (no observations). |
| `zone`, `plan_id`, `bounds()` | Read-only. |

Everything else raises `ZoneViolation(code)`: `t0` beyond `H_Z`; `start`/`end` beyond `E_Z`; any `ingest_cutoff`
argument; a non-aware or non-UTC timestamp; NaN or out-of-range values; an unknown zone; a plan created after the job;
a `mutable_warning` series (`mutable-series`). `ZoneViolation` fails the job, is logged in the job row and, when it
happens after `data_read_utc`, ends the trial `failed` (Step 6 rule 5). No research module imports
`catalog_store`, `duckdb` or `api.analytics.backtest.data` except through the gateway (AST, S7-G10); Step 5's
`decision_frame`/`outcome_frame` require `gateway` for any job whose `zone ≠ research` (C5).

### Who may read which zone

| Zone | Readable range | Who | How it is reached |
|---|---|---|---|
| Zone 1 (discovery) | `[start, z1_end)` | `dsl_eval`, `prescreen` jobs (Step 7), Step 8 proposers later | Any enqueue with `zone='zone1'`. |
| Zone 2 (validation) | `[start, z2_end)`: Zone 2 plus Zone 1 for warm-up and for purged CPCV across Zones 1 + 2 | `zone2_validate` job only (deterministic worker: Step 5 replay + Step 6 `validation_run` restricted to the plan) | Owner CLI enqueue of a **frozen** `spec_hash` that has a `completed` Zone-1 trial in the same plan. Zone-2 metrics are written to the ledger first (file-drawer rule) and are readable by the owner only: no Zone-1 job can read `validation_reports` or Zone-2 trial statistics (the ledger reader API is gateway-scoped: Zone-1 callers see Zone-1 trials and every trial's `ast_canonical`, nothing else). |
| Zone 3 (holdout) | `[start, end]` | `zone3_holdout` job only | Owner unlock + single consumption (below). |

**Warm-up across boundaries (strictly causal).** A later zone's rolling windows may read earlier zones (Zone 2 and
Zone 3 gateways start at `timeline_start`); an earlier zone never reads a later one. Evaluation and metrics of a
Zone-2 job count only Zone-2 days, except the purged CPCV, which spans Zones 1 + 2 with Step 6's purge and embargo
around every test group and an extra embargo of `E` days (Step 6 lane rule) after `z1_end_day`.

### Zone 3 single-use seal

- **Unlock (owner only).** `python -m api.scripts.zone3_unlock --plan P --spec-hash H` refuses unless stdin and stdout
  are a TTY and the owner retypes the first 12 characters of `H`; `H` must have a `completed` `zone2` trial in plan
  `P`. It appends `zone3_unlocks(seq, unlock_id UNIQUE, plan_id, spec_hash, created_utc, reason, UNIQUE(plan_id,
  spec_hash), prev_digest, digest)`. No route, job or research module can append to `zone3_unlocks` (AST: only
  `zone3_unlock.py` and `experiments_queue.py` reference the insert).
- **Consume (once).** The `zone3_holdout` claim inserts `zone3_consumptions(seq, unlock_id UNIQUE, job_id UNIQUE,
  consumed_utc, prev_digest, digest)` in the same `BEGIN IMMEDIATE` as the claim; only then is a Zone-3 gateway
  issued. A second job for the same unlock fails the `UNIQUE` constraint ⇒ `Zone3SealConsumed`, no data read. A
  consumed seal is never retried, whatever happens to the job (a killed job ends `interrupted`, Step 6 rule 5); the
  holdout for that `spec_hash` is spent.
- Both tables are append-only with the same triggers and hash chain; `verify()` walks them with the ledger.
- Zone-3 results are readable by the owner only (CLI and Step 6 report readers), never by a Zone-1 or Zone-2 job.

---

## (b) Typed causal expression DSL — `api/analytics/research/dsl.py`

### Grammar (data, never code)

An expression is JSON, parsed by a strict schema (pydantic `StrictModel`, `extra="forbid"`, ≤ 4 KiB, depth ≤ 4).
Node kinds: `{"op": <name>, "args": [<node>, …], "params": {…}}` or leaf `{"series": <series_id>, "daily": "last" |
"mean" | "sum"}` (`daily` required unless the series' cadence is `1d`). Dispatch is a static dict from op name to a
`TransformSpec`; there is no `eval`, `exec`, `compile`, `__import__`, `importlib`, `getattr` on input strings,
`pickle` or `marshal` anywhere in the research packages (S7-G5). Step 7 evaluates on the **UTC daily grid** only.

| DSL op | Signature (types) | Maps to (Step 2 feature op) | Free numeric params |
|---|---|---|---|
| `rob_z` | `(x: series) -> score` | `robust_z(w, f=0.8)` | `w ∈ WINDOWS` |
| `pct_rank` | `(x: series) -> rank` | `pct_rank(w, m=max(5, ⌈w/4⌉), scale="pct")` | `w ∈ WINDOWS` |
| `ema` | `(x: series) -> same type` | new `ema(w)`: SMA-seeded, reset on any gap, `α = 2/(w+1)`; bit-parity with `htf_evidence.ema` (C1) | `w ∈ WINDOWS` |
| `delta` | `(x: series) -> same type` | new `delta(w)`: `x_t − x_{t−w}` on grid positions, null if either is null (C1) | `w ∈ WINDOWS` |
| `ratio` | `(x: series, y: series) -> generic` | new `ratio`: `x_t / y_t`, null when `|y_t| ≤ 1e-12` (C1) | none |
| `kalman_resid` | `(y: series, x: series) -> generic` | `kalman_beta(δ=1e-5, n₀=60, g=5, on)` field `residual`; `on="log_returns"` iff both are price-like | none |
| `corr` | `(x: series, y: series) -> corr` | `fisher_corr(w, on)` field `r` (C2); symmetric | `w ∈ WINDOWS` |
| `if_regime` | `(r: series, a: series, b: series) -> generic` | new `if_regime(c)`: `a_t` if `r_t ≥ c`, `b_t` if `r_t < c`, null if any needed input is null (C1) | `c ∈ CONSTS` |
| `clip` | `(x: series) -> same type` | new `clip(k)`: `min(max(x_t, −k), k)` (C1) | `k ∈ {1, 2, 3}` |
| leaf `daily` | `(event or sub-daily series) -> series` | new `daily_reduce(how)`: observations with `event_ts ∈ [D, D+1)`; the day's value is visible from `D+1 00:00 UTC` (and never before the rows' own effective knowledge) (C1) | none |

`WINDOWS = (7, 14, 28, 60, 90, 180, 365)` days; `CONSTS = (−3, −2, −1, −0.5, 0, 0.5, 1, 2, 3, 10, 20, 50, 80, 90)`.
Types: `price` (a lake series with `default_scale="log"` and positive values), `series` (any lake series),
`score`/`rank`/`corr`/`generic` (outputs). `ratio` denominators and `kalman_resid`/`corr` in `log_returns` mode check
types at parse time. Leaves must be lake series readable through the gateway (`mutable_warning` ⇒ `mutable-series`).

### Complexity caps and canonical form

- **Nodes ≤ 7** (every operator and leaf counts; params do not), **depth ≤ 4**, **free numeric parameters ≤ 3**
  (every window, constant and clip bound counts, **plus** the backtest rule's `entry` and `exit` when compiled to a
  `BacktestSpec`). Values off the grids are rejected, never snapped silently.
- **`ast_canonical`**: UTF-8 JSON, keys sorted, no whitespace, numbers as the grid's exact decimal strings
  (`"0.5"`), leaf `daily` omitted when the cadence is `1d`; arguments of symmetric ops (`corr`) ordered by their own
  canonical strings. `ast_hash = sha256(ast_canonical)`. Canonicalisation is idempotent and stored in Step 6's
  `trials.ast_canonical`; the trial's `spec_hash` covers it.

### Anti-homogenization gate

- **Similarity:** `sim(A, B) = 2·|M(A, B)| / (|A| + |B|)`, where `|·|` is the node count and `M` is the largest common
  rooted subtree found by top-down matching (node labels = op name, or `series_id` + `daily` for leaves; **params are
  ignored**, so re-tuning a window is "the same idea"; symmetric ops match either child order). Exact DP over node
  pairs (≤ 7 × 7).
- **Rule:** a candidate is rejected (`ast-too-similar`, naming the closest trial) when `max sim > 0.70` against every
  prior DSL trial (any status, any campaign) in the same zone plan, read from `trials.ast_canonical`. Identical
  canonical forms give 1.0.
- **Rejections are logged, not trials:** `dsl_rejections(seq, plan_id, campaign_id, ast_canonical, code, detail,
  created_utc, prev_digest, digest)` (append-only, v4) records every complexity, type, grid and similarity rejection;
  no data is read for a rejected candidate.

### Compiler

- `compile_feature(ast) -> FeatureDag`: one node per DSL node, each a registered `feature` op call; evaluated by
  `feature_pipeline.run_dag(dag, frames)` (C3). A DAG is `feature`-only by construction; a non-feature op raises
  `NonFeatureTransformError`.
- `compile_backtest(ast, *, campaign, legs, entry, exit) -> BacktestSpec`: Step 5 `basket` with signal source `dsl`
  (`ast_canonical`, `ast_hash`), the campaign's period and the plan's `ingest_cutoff`, and Step 5's
  `threshold_band(entry, exit)` (`entry`, `exit` ∈ `CONSTS`) (C4). `spec.validate()` then applies Step 5's checks.
- **Causality coverage:** `dsl.as_of_dsl(ast, t0, *, ingest_cutoff)` is registered in `dsl.py`'s own
  `CAUSAL_READERS`, and `"api.analytics.research.dsl"` is added to Step 1's `CAUSAL_MODULES`. The canary runs it over
  every single-operator AST and 200 seeded random valid ASTs with Step 1's P1–P6 perturbations (flattened Step 2
  schema, `max diff == 0.0`). Each new feature op (C1) is also in Step 2's registry-driven S2-G7.

---

## (c) Deterministic feature pre-screener — `api/analytics/research/prescreen.py`

Job kind `prescreen` in `mysite-research-worker`, **Zone 1 only** (the dispatcher refuses any other zone). Inputs: a
target instrument and horizons `h ∈ {1, 7, 30}` days, and ≤ 200 candidate features (lake series ids, with `daily`
where needed, and/or DSL ASTs that pass (b)). Domains: every lake domain readable through the gateway; Narrative and
Pair Trading factors `[POST-MERGE SYNC]`.

1. **Panel.** Daily values per feature from the Zone-1 gateway; forward log returns `R_h(t)` of the target from
   `outcome_frame` (no window crosses `z1_end_day`). Features with fewer than 250 non-null Zone-1 days are excluded
   (listed). Pairwise deletion per statistic.
2. **Scores per feature and horizon:** Rank IC (Spearman, average ranks for ties; Step 6's IC function), ICIR (Step 6
   monthly rule), unbiased distance correlation and KSG MI (`k = 5`) through Step 2's `dependence` functions (C8),
   each with its circular-shift p-value (Step 2's `P`, seed fixed). No new statistic code.
3. **Collinearity clusters.** Spearman correlation of the feature panel over common Zone-1 days (≥ 250), absolute
   value (a sign-flipped proxy is still a proxy); distance `√(½(1 − |ρ|))`; Step 6's Marchenko–Pastur denoise and ONC,
   including its collapse rule and degenerate-case rules. No `sklearn`, no `skfolio`.
4. **Cluster leaders.** Within each cluster, rank features by the mean of their ranks on `|IC_7|`, dCor_7 and MI_7;
   ties by fewer AST nodes, then `series_id`/`ast_hash` order. Output: leaders, membership, every score and p-value,
   exclusions, and the panel's `sha256`.
5. **Accounting.** One append-only `prescreen_runs(seq, run_id UNIQUE, plan_id, job_id UNIQUE, n_features,
   n_excluded, features_sha256, result_sha256, created_utc, prev_digest, digest)` row (v4) is committed **before** the
   result is readable (file-drawer rule). Prescreen runs are not trials; Step 8 decides how they count in
   multiple-testing accounting.

Budget: 200 features × 4 years in ≤ 10 min and ≤ 2 GB RSS in the worker.

---

## (d) Isolation guards, files, non-goals and the Hard Exit Gate

### Isolation guards (new `api/tests/tooling_guards/test_research_firewall.py`)

1. **No network:** `imported_modules()` / `is_network()` from `test_import_boundary.py` (F1), plus `aiohttp`,
   `websockets`, `urllib3`, over `api/data/research/**`, `api/analytics/research/**` and the Step 7 code paths of
   `api/scripts/research_worker.py`: zero hits, **no** allowance (Step 8 adds exactly one).
2. **No code execution:** AST: no `eval`, `exec`, `compile`, `__import__`, `importlib`, `pickle`, `marshal`,
   `subprocess`, `os.system`, `os.popen`, `ctypes`, and no `getattr`/`globals()` lookups driven by non-literal strings
   in the research packages.
3. **One door to the lake:** in the research packages only `zone_gateway.py` imports `api.data.catalog_store`;
   none imports `duckdb`, `sqlite3` or `api.analytics.backtest.data` directly; `_ZONE_TOKEN` is module-private and not
   exported (F2 pattern); only `research_worker.py` calls `open_for_job`.
4. **Owner-only actions:** only `zone_plan.py` and `zone3_unlock.py` (plus `experiments_queue.py`) reference the
   `zone_plans` / `zone3_unlocks` inserts; both scripts require a TTY.
5. **API stays clean:** a subprocess `import api.main` loads none of `api.data.research`, `api.analytics.research`,
   `polars`, `numba`, `stumpy`, `dcor`, `ruptures` (Step 2 S2-G10, Step 5 G1 compatible).
6. **Nothing in the repo:** no `*.sqlite3`, `job_blobs/`, zone plan or seal artefact is tracked (approval-store
   pattern, F2).
Each check has a planted violation that fails red.

### Touched (Step 7)

New: `api/data/research/{__init__,zone_gateway}.py`; `api/analytics/research/{__init__,dsl,prescreen}.py`;
`api/analytics/transforms/causal/{ema,arith,regime,daily_reduce}.py` (`ema`, `delta`, `ratio`, `clip`, `if_regime`,
`daily_reduce`); `api/scripts/{zone_plan,zone3_unlock}.py`; tests `api/tests/data/research/test_zone_gateway.py`,
`api/tests/analytics/research/test_{dsl_parse,dsl_canonical,dsl_similarity,dsl_compile,prescreen}.py`,
`api/tests/tooling_guards/test_research_firewall.py`.
Modified: `api/data/experiments_queue.py` (`ensure_schema` 3 → 4; tables `zone_plans`, `zone3_unlocks`,
`zone3_consumptions`, `dsl_rejections`, `prescreen_runs`; job kinds `dsl_eval`, `prescreen`, `zone2_validate`,
`zone3_holdout`; `trials.zone` values) `[STEP-6 SYNC]`; `api/scripts/research_worker.py` (zone dispatch);
`api/analytics/transforms/{registry,pipeline}.py` (new ops, `run_dag`) and `causal/corr.py` (`on`) `[STEP-2 SYNC]`;
`api/analytics/backtest/{spec,data}.py` (signal source `dsl`, required `gateway` for zone jobs) `[STEP-5 SYNC]`;
`api/tests/tooling_guards/test_causal_canary.py` (`CAUSAL_MODULES` entry); `.gitignore` only if S7-G10 check 6
needs a new pattern.

### Strictly untouched

Every router and model (Step 7 adds no route); `api/main.py`; all of `web/**`; `api/data/attention/llm_*.py`,
`llm_client` and every D-38 path; `api/data/catalog_store.py` (wrapped, not changed); lake write paths and datasets;
Step 6's ledger tables and their triggers (extended by new tables only); `SQLITE_CONNECT_ALLOWLIST`,
`DUCKDB_CONNECT_ALLOWLIST`; `test_import_boundary.py`, `test_approval_store_guard.py` (their patterns are reused,
the files are not edited); `deploy/**`, `.github/**`.

### Step 7 non-goals

The LLM discovery HTTP client (`llm_discovery_client.py`), prompts, provider budgets and the hypothesis-to-AST
mechanism statement (Step 8); PySR and any `--group discovery`; Romano–Wolf stepdown and N_eff accounting of
prescreen runs (Step 8); hypothesis dossiers, hash-chained promotion, `/research` UI, Telegram or any notification;
any route or page; promoting anything into the live direction model; sub-daily DSL evaluation; transforms on DSL
outputs beyond the 9 operators; an override for the similarity gate.

### Hard Exit Gate (all must pass; numbers are measured)

| Gate | Test | Pass condition |
|---|---|---|
| S7-G1 Zone plans | `test_zone_gateway.py` | Boundaries exact for 20 timeline lengths (`⌊0.60·D⌋`, `⌊0.25·D⌋`, remainder to Zone 3 within [15%, 20%]); `UPDATE`/`DELETE` on `zone_plans` abort; chain verifies and a tampered row fails; a later plan that would reuse any earlier Zone-3 day as Zone 1/2 is refused; the plan pins `ingest_cutoff`. |
| S7-G2 Zone 1 cannot read Zones 2/3 | `test_zone_gateway.py` (seeded lake fixture spanning all zones, incl. ALFRED revisions published in later zones and `exchange_close` backfill rows) | 10,000 seeded crafted calls (t0 / start / end at, ±1 µs around and beyond `H_1`/`E_1`; huge, negative, naive and non-UTC times; extra `ingest_cutoff`; `availability='exchange_close'`; unknown series): every call either returns rows with `event_ts < E_1` **and** `effective_knowledge_ts ≤ H_1`, or raises `ZoneViolation`; zero rows from Zone 2/3 in total; a Zone-1 revision first published in Zone 2 is invisible. Same matrix for a Zone-2 gateway against Zone 3. |
| S7-G3 Warm-up direction | `test_zone_gateway.py` | A Zone-2 `rob_z(w=365)` at `z1_end_day` uses Zone-1 rows and equals the full-history value; a Zone-1 label whose window crosses `z1_end_day` is `missing-forward-bar`; CPCV fold construction around `z1_end_day` applies the extra embargo. |
| S7-G4 Zone 3 seal | `test_zone_gateway.py`, script tests | No unlock ⇒ `ZoneViolation`, no read; `zone3_unlock` without a TTY or with a wrong retyped prefix refuses; an unlock for a `spec_hash` without a completed Zone-2 trial refuses; first consumption succeeds, the second raises `Zone3SealConsumed` with zero reads; a job killed after consumption is `interrupted` and never retried; triggers block `UPDATE`/`DELETE` on both tables. |
| S7-G5 DSL is data | `test_dsl_parse.py` | Each rule (unknown key/op, nodes > 7, depth > 4, params > 3, off-grid window/constant/clip, wrong type, `mutable_warning` leaf, missing `daily` on a non-`1d` leaf, > 4 KiB, NaN/inf) has a negative case with its code; 100,000 seeded random JSON documents raise only `DslError`; guard check 2 green. |
| S7-G6 Canonical form | `test_dsl_canonical.py` | Key order, whitespace and symmetric-argument order never change `ast_canonical`/`ast_hash`; canonicalisation is idempotent and round-trips; stored value equals `trials.ast_canonical`. |
| S7-G7 Originality | `test_dsl_similarity.py` | Identical ⇒ 1.0; window-only change ⇒ 1.0 ⇒ rejected; 12 hand-computed pairs match exactly; `sim = 0.70` passes and `> 0.70` fails; comparison covers every prior DSL trial in the plan; each rejection appends one `dsl_rejections` row and reads no data. |
| S7-G8 Compiler and causality | `test_dsl_compile.py`, `test_causal_canary.py`, Step 2 S2-G7 | Every DSL op maps to a registered `feature` op (registry check); compiled DAG output equals hand-composed Step 2 op calls bit for bit; `ema` equals `htf_evidence.ema` bit for bit; new ops pass prefix invariance; `as_of_dsl` passes the canary on every single-op AST and 200 seeded ASTs with max diff `0.0`; `compile_backtest` output passes Step 5 `spec.validate()` and a planted non-feature node fails with `noncausal-transform`. |
| S7-G9 Prescreen | `test_prescreen.py` | Synthetic panel with 3 proxies (ρ ≈ 0.9, one sign-flipped) and 2 independent features ⇒ 3 clusters, leaders deterministic over 20 seeds; IC equals `scipy.stats.spearmanr`; dCor/MI come from Step 2's functions (call spy); a `prescreen` job with `zone='zone2'` is refused; the `prescreen_runs` row exists before the result is readable; 200 features × 4 years ≤ 10 min, ≤ 2 GB RSS. |
| S7-G10 Isolation | `test_research_firewall.py` | Checks 1–6 green, each with a planted violation failing red. |
| S7-G11 Schema | `test_experiments_queue.py` | `ensure_schema` migrates `v0 → v4` … `v3 → v4` from either process, ends schema-identical to a fresh v4 file, is idempotent on v4, survives two racing processes, and raises `SchemaVersionError` on v5 or negative without touching the file. |
| S7-G12 No regression | full `api/tests/tooling_guards/`, Steps 1, 2, 5, 6 suites, web tests | All green; no file under `api/routers/`, `api/models/`, `web/` changed; `SQLITE_CONNECT_ALLOWLIST` and `DUCKDB_CONNECT_ALLOWLIST` unchanged. |

---

## Open questions (owner: j)

1. **Timeline and Zone-3 share.** Which `timeline_start_day` for the first plan, and 15% or 20% for Zone 3? (Default
   15%; a later start makes the zones shorter but cleaner.)
2. **New data after the plan.** Recommended: data after `timeline_end_day` stays unreadable to research code until a
   new plan, and Zone-3 days are never recycled. Confirm.
3. **Daily-only DSL in Step 7.** Sub-daily evaluation (e.g. 4h signals) is deferred. Confirm.
4. **Similarity scope.** Recommended: compare against every DSL trial in the same zone plan, across campaigns (not
   only the current campaign), with no override. Confirm.
5. **D-41.** Step 7 depends on D-41 approval; its `[ROADMAP CHECK]` items on the grammar and zone split are answered
   here (§5.1, §5.2). Record D-41 with this SPEC's zone and DSL rules, or keep it proposed until Step 8?
