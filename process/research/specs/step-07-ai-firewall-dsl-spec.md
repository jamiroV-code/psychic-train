---
name: research:step-07-ai-firewall-dsl-spec
description: "Step 7 SPEC of the quant-platform roadmap: a physical 3-zone data firewall (api/data/research/zone_gateway.py) with immutable zone plans, a zone-invariant candidate_hash and a single-use Zone-3 seal in experiments.sqlite3 (schema 3 -> 4), a constrained typed causal expression AST DSL (api/analytics/research/dsl.py) with explicit daily leaf alignment (reduce for exchange series, bounded carry for release-calendar series), compiled onto Step 2 feature ops with complexity caps, canonical serialization and a leaf-grounded anti-homogenization gate, a Zone-2 validation contract that carries the Zone-1 N_eff penalty, a deterministic Zone-1 feature pre-screener (Rank IC, dcor, KSG MI, ONC), isolation guards and the Step 7 hard exit gate."
keywords: step 7, ai firewall, zone gateway, zone 1, zone 2, zone 3, holdout vault, single-use seal, shared seal, candidate_hash, experiments.sqlite3, schema v4, dsl, expression ast, causal operators, rob_z, pct_rank, ema, delta, ratio, kalman_resid, corr, if_regime, clip, daily_align, carry_within_calendar, release calendar, window grid, complexity cap, ast_canonical, leaf-grounded similarity, anti-homogenization, compiler, feature_pipeline, as_of_dag, backtestspec, polarity, causal canary, zone-2 validation, n_eff_source, prescreen, rank ic, dcor, ksg, onc, isolation guards
date: 09-12-26
revision: r2.1 (09-12-26) — validator r2 review (PASS WITH PATCHES; 0 CRITICAL, 1 HIGH, 2 MEDIUM) applied: diagonal point-in-time panels (`panel_dag`), complete `LEAF_CALENDARS`, shared-seal minimums; owner answers 6–7 recorded. r2 (09-12-26) — validator r1 review (PASS WITH PATCHES; 5 CRITICAL, 6 HIGH, 1 MEDIUM) applied and owner answers to open questions 1–5 recorded; review log at the end. r1 (09-12-26) first draft.
status: VALIDATED-DRAFT (SYNCED to main 40987387, 22-12-26). No PLAN, no code. Depends on D-41 (approved 21-12-26) and Steps 1 (r5), 2 (r3), 5 (r3), 6 (r2.2).
---

# Step 7: AI data firewall and causal expression DSL

**STATUS: VALIDATED-DRAFT (SYNCED to main 40987387, 22-12-26).** No PLAN, no code. Narrative and Pair Trading facts are
synced to main 40987387 (22-12-26); `[STEP-n SYNC]` tags against that step's merged code;
`[PLAN VERIFY]` items are checked on `main` during PLAN, all before EXECUTE.

## Summary

Step 7 builds the safety rails that AI discovery (Step 8) will run inside, and nothing that calls a model. (a) A
**zone gateway** splits one calendar timeline into an immutable Zone 1 (discovery, 60%), Zone 2 (validation, the
rest) and Zone 3 (sealed holdout, 15–20%, or the shared global seal for a later-start plan) and is the only way research code can read the lake; the limits are checked
in code on every read, never in a prompt. A candidate keeps one zone-invariant identity, `candidate_hash`, from Zone 1
to Zone 3. Zone 2 validates a frozen candidate while carrying the whole Zone-1 multiple-testing penalty (`N_eff`).
Zone 3 opens exactly once per candidate, after an owner unlock made at the PC's terminal. (b) A **typed causal
expression DSL** lets a hypothesis be written as data (a small JSON tree of 9 audited operators on a coarse window
grid), with explicit daily alignment of every input (exchange series reduced per day, release-calendar series carried
within a bounded limit), capped at 7 nodes and 3 numeric parameters, serialised canonically into Step 6's
`trials.ast_canonical`, rejected when it is more than 70% similar (leaf-grounded) to an earlier trial, and compiled
onto Step 2's feature ops, so Step 1's canary covers it. (c) A **deterministic pre-screener** (Zone 1 only, in the
worker) ranks candidate features by Rank IC, distance correlation and mutual information and collapses collinear
proxies to ONC cluster leaders. Step 7 adds no route, no page, no network client and no lake write.

## Source hierarchy and conflicts resolved

Order: (1) `main` @ `916f1a58`; (2) `process/context/{decisions,north-star,architecture}.md`,
`api/tests/tooling_guards/`; (3) `governance-d39-d42-draft.md` (D-41), Step 1 r5, Step 2 r3, Step 5 r3
(`claude/quant-step5-backtest-spec` @ `3c3cee94`), Step 6 r2.2 (`claude/quant-step6-validation-spec` @ `1776745e`);
(4) roadmap §5.1, §5.2, §8.3 only.

| # | Lower source says | Higher source says | Spec follows |
|---|---|---|---|
| C1 | `ema`, `delta`, `ratio`, `if_regime`, `clip` are DSL operators (§5.2). | Step 2 r3 has no such feature ops; the brief says DSL operators map onto Step 2 primitives and never duplicate transform math. | Step 7 adds them, plus the leaf stage `daily_align`, as **Step 2 `feature` ops** in `api/analytics/transforms/causal/` (same registry, M1–M7, S2-G7, canary). `dsl.py` holds no arithmetic on data. `[STEP-2 SYNC]` |
| C2 | `corr` on any two series (§5.2). | Step 2 `fisher_corr` works on paired log returns only. | `fisher_corr` gains `on ∈ {log_returns, levels}` (version bump); the DSL picks `log_returns` only when both inputs are positive price-like series. `[STEP-2 SYNC]` |
| C3 | DSL compiles into `feature_pipeline`. | Step 2's chain is linear (one primary input, raw bound inputs). | Step 7 adds `feature_pipeline.run_dag(dag)` and the causal readers `feature_pipeline.as_of_dag(dag, t0, *, as_of_fn, ingest_cutoff)` and `feature_pipeline.panel_dag(dag, instants, *, as_of_fn, ingest_cutoff)` in `api/analytics/transforms/pipeline.py`: nodes are the same registered feature-op calls in topological order; still `feature`-only. `[STEP-2 SYNC]` |
| C4 | DSL compiles into a `BacktestSpec`. | Step 5 r3 `basket` signals are a direction lane or a `target_series` of lake weights through a registered causal transform with `threshold_band` (target `−sign(z)`, mean-reverting only). | New `basket` signal source `dsl` (`{ast_canonical, ast_hash, polarity}`), evaluated by `run_dag` over `decision_frame`, then Step 5's `threshold_band(entry, exit)`; `polarity = momentum` flips the sign of the band's target. `[STEP-5 SYNC]` |
| C5 | Step 5 `data.py` reads `catalog_store.as_of` directly. | Brief: zone limits must be enforced in code for every automated read. | `decision_frame` / `outcome_frame` take a required `gateway` argument for jobs whose `zone` is not `research`; reads then go through `ZoneGateway` only. Step 6 human campaigns (`zone='research'`) are unchanged. `[STEP-5 SYNC]` |
| C6 | Step 6 `ensure_schema` raises on `user_version > 3`; `trials` stores `zone` only; `campaigns` has one period. | Brief: Step 7 migrates `3 → 4`; zone trials must be linkable across zones. | Sequential migration `3 → 4` adds tables and nullable columns (`jobs.plan_id`, `jobs.zone`, `trials.plan_id`, `trials.candidate_hash`, `campaigns.plan_id`, `campaigns.zone`, `validation_reports.n_eff_source`, `validation_reports.n_eff_ref_json`); the raise moves to `> 4`. `trials.zone` gains `zone1`, `zone2`, `zone3`. `[STEP-6 SYNC]` |
| C7 | D-41: discovery traffic in `llm_discovery_client.py`; PySR optional. | Brief: Step 7 excludes the LLM client and PySR. | Step 7 ships **no** network module; S7-G10 asserts zero network imports with no exception. Step 8 adds one named exception, `llm_discovery_client.py`. |
| C8 | Step 2: `transforms/retrospective/` is imported only by the research worker (S2-G10, `test_transform_separation.py`). | (c) reuses `dependence` primitives. | The allowance widens to `api/analytics/research/prescreen.py`, itself worker-only; `test_transform_separation.py` is updated in the same change. `[STEP-2 SYNC]` |
| C9 | Step 5 d0: outcomes are read with `as_of(t0 = job start)` because Step 1 stamps backfilled exchange bars, funding and spreads with their backfill commit time. | A zone must never expose later-zone data. | Decision reads (`ZoneGateway.as_of`) keep `t0 ≤ H_Z`; outcome reads (`ZoneGateway.outcome_frame`) are limited to realized market-outcome families, read at `t0 = plan.created_utc` with the plan's `ingest_cutoff`, and hard-clamped to `event_ts_utc < E_Z` ((a) Gateway contract). |
| C10 | Step 6 `validation_run` deflates over the trials of **one** campaign. | A Zone-2 run validates one frozen candidate, which would give `N_eff = 1` and no deflation. | Zone-2 and Zone-3 reports take `N_eff` from the plan's Zone-1 trials and record `n_eff_source = 'zone1_plan'` ((a) Zone-2 validation contract). `[STEP-6 SYNC]` |
| C11 | Step 6 §(e) puts ONC in `validation/neff.py`, fed with trial **returns** (Pearson of standardised returns). | (c) needs ONC on a precomputed `|Spearman ρ|` matrix. | Step 6's `neff.py` exposes `denoise_and_onc_from_corr(corr, T, *, seed)`; its returns path calls it, and `prescreen.py` calls it directly. No second ONC. `[STEP-6 SYNC]` |
| C12 | D-41: `test_llm_modules_no_subprocess_no_git` (today `api/data/attention/llm_*.py` only) extends to `api/data/research/**` and the research worker. | Step 6 trials record `code_commit`, so the worker may mention git. | Step 7's own guard (check 2) applies the same `subprocess` / `os.system(` / `\bgit\b` detector to `api/data/research/**` and `api/analytics/research/**`; `test_freshness_coverage_guards.py` is not edited (Step 8 extends it under D-41). |

## Facts on `main` and in validated specs that shape Step 7

| # | Fact | Consequence |
|---|---|---|
| F1 | `test_import_boundary.py`: AST helper `imported_modules()`, `NETWORK_ROOTS = {scrapling, urllib.request, http.client, httpx, requests, socket, playwright, curl_cffi, patchright}`; only named files may import them (today the tooling fetch tiers). | Same detector, applied to `api/data/research/**` and `api/analytics/research/**` with an empty allowance (S7-G10). |
| F2 | `test_approval_store_guard.py`: no `*.approval.json` in the repo, `.gitignore` covers `*.approval.json` and `**/approvals/`, gate modules stdlib-only (AST `non_stdlib_imports`), and the gate's constructor token `_TOKEN = object()` is never exported. | `zone_gateway.py` uses the same capability-token pattern; no zone file or seal artefact is ever tracked. |
| F3 | Step 1: `catalog_store.as_of(series_ids, t0, *, ingest_cutoff, start, availability)`; `effective_knowledge_ts`; `availability='exchange_close'` changes only `quality_flag='backfill'` rows before `first_live_mirror` with `interval ≠ '-'` (so never `funding:*` or `macro:fred:*`, which are `interval='-'`); backfilled rows otherwise carry their backfill commit time as knowledge; `run_seq` cutoffs; readers attach `READ_ONLY` and never take `.writer.lock`; `CAUSAL_READERS` / `CAUSAL_MODULES`; M7 lake gate; worker never opens `cache/`, no network. | Decision reads wrap `as_of` and check event **and** effective-knowledge time; outcome reads need their own rule (C9). |
| F4 | Step 2 r3: feature ops `robust_z(w, f=0.8)` (valid count `≥ ⌈f·w⌉`), `pct_rank(w, m, scale)` (`n ≥ m` and `n ≥ 0.90·(t−lo)`; `scale="signed"` ⇒ `2p−1`), `fisher_corr`, `kalman_beta` (field `residual`), `drift` ops, `vol_*`, `drawdown`; `feature_pipeline` accepts only `feature` ops; flattened canary schema; `dependence` (dCor, KSG `k = 5`, lags `0..K`, default `K = 20`, `P = 200` surrogates) is a worker diagnostic. | DSL operators map onto these (and the C1 additions); density rules require explicit daily alignment of non-24×7 inputs ((b) Leaves). |
| F5 | Step 5 r3: `BacktestSpec` (`kind`, `period.start/end`, `ingest_cutoff` required, basket legs, `threshold_band(entry, exit)` with target `−sign(z)` when `|z| ≥ entry`, `0` when `|z| ≤ exit`); `outcome_frame` reads at job start (d0); error codes incl. `noncausal-transform`, `mutable-series`, `ingest-cutoff-required`; worker-only engine. | Compiler target (C4); `period` differs per zone, so trial identity across zones needs `candidate_hash` ((a) Candidate identity). |
| F6 | Step 6 r2.2: `experiments.sqlite3` v3; `experiments_queue.py` sole opener with sequential idempotent `ensure_schema`; append-only hash-chained `campaigns` (one instrument, kind, cadence, period and cutoff per campaign, else 409 `campaign-mismatch`), `trials` (`initiator`, `spec_hash`, `ast_canonical`, `zone`), `validation_reports` (`n_raw`, `n_unknown`, `n_excluded`, `n_eff`); 409 `duplicate-trial` within a campaign; file-drawer rule (trial row before metrics); `validation/neff.py` (Marchenko–Pastur denoise, ONC via `scipy.cluster.vq.kmeans2` + NumPy silhouette, `N_eff = K_onc + n_unknown + n_excluded`); DSR with `V = max(V_clusters, V_null)`; Rank IC = `scipy.stats.spearmanr` semantics; worker liveness ⇒ 503 `worker-offline`. | Zone tables and columns extend the same file the same way; prescreen reuses Step 6 ONC and IC code. |
| F7 | D-41 (approved 21-12-26): proposals as schema-validated data, never code; zones physically separate; worker has no network; nothing machine-proposed reaches a page or owner file without owner approval. | Step 7 implements the zone and DSL parts. |
| F8 | `api/analytics/htf_evidence.py:69-85` `ema(values, length)`: SMA-seeded over the first `length` finite values, `α = 2/(length+1)`, and on any non-finite value resets `count`, `total` and `previous` (output NaN until re-seeded). Verified on `main` @ `916f1a58`. | The new `ema` op is bit-identical to it, including the reset; gaps that must not reset it are handled by leaf alignment, not by the op. |
| F9 | `test_freshness_coverage_guards.py:436-485` `find_llm_subprocess_or_git`: flags `import subprocess` / `from subprocess`, `os.system(`, and any case-insensitive `\bgit\b` in the scanned files (comments and docstrings included). | Check 2 reuses this detector unchanged for the research packages (C12). |

---

## (a) Physical 3-zone data firewall — `api/data/research/zone_gateway.py`

### Zone plans (immutable)

- **One plan, one calendar.** A zone plan splits one UTC calendar timeline `[timeline_start_day, timeline_end_day]`
  for every series at once (a single calendar split, so no series can leak another's later zone). Created only by the
  owner CLI `python -m api.scripts.zone_plan create --start YYYY-MM-DD --end YYYY-MM-DD [--z3 15] [--shared-seal]`
  (interactive terminal required, as for the Zone-3 unlock) and never by a worker job or route. `--start` is
  required; the spec fixes no date (owner answer 1).
- **Boundaries (integer arithmetic only).** `D` = number of days in `[start, end]`; `--z3` is an integer percent
  `p ∈ [15, 20]` (default 15). `z1_days = ⌊60·D / 100⌋`, `z3_days = ⌈p·D / 100⌉`, `z2_days = D − z1_days − z3_days`;
  a plan without `--shared-seal` is refused unless `D ≥ 730` and `z2_days ≥ ⌊20·D / 100⌋`. Then `z1_end_day = start + z1_days`, `z2_end_day =
  end + 1d − z3_days`. Zone 2 absorbs the rounding and `p` is honoured exactly (`z3_days / D ∈ [p/100, p/100 + 1/D)`).
  Zones are half-open: Zone 1 = `[start, z1_end_day)`, Zone 2 = `[z1_end_day, z2_end_day)`, Zone 3 = `[z2_end_day,
  end + 1d)`. Each zone has an exclusive end `E_z` (its end day at 00:00 UTC) and a **knowledge horizon** `H_z = E_z`.
- **Pinned data snapshot.** The plan stores `ingest_cutoff = latest_committed_run_seq()` at creation. `zone_plan.py`
  reads it through a `READ_ONLY` lake attach only (Step 1 reader rules: it never takes `lake/.writer.lock` and holds no
  connection after the read; `LakeBusy` during maintenance ⇒ the CLI exits with that message and writes nothing).
  Every read under the plan uses exactly that cutoff; a caller cannot pass another.
- **Never recycled (owner answer 2).** A day that is Zone 3 in any plan is Zone 3 in every later plan. Data after
  `timeline_end_day` belongs to no zone and is unreadable by research code until a new plan covers it. A later plan
  may only end at or after every earlier plan's end, and its Zone 1 and Zone 2 must end at or before the **global seal
  start** `S3 = min(z2_end_day)` over all earlier plans; `create` refuses otherwise and prints `S3`.
- **Shared seal (for a later timeline start, e.g. a Hyperliquid perp plan).** With `--shared-seal`, the new plan uses
  `z2_end_day = S3` and `timeline_end_day` = the latest earlier plan's end, and splits only `[start, S3)`: `z1_days =
  ⌊60·D'/85⌋` with `D'` = days in `[start, S3)`, Zone 2 the rest; Zone 3 is the existing sealed range, so its share of
  the new plan may exceed 20% (recorded, not refused). The `D ≥ 730` and `20%` checks do not apply; instead the CLI
  refuses unless `z1_days ≥ 365` and `z2_days ≥ 180`. `--z3` is refused with `--shared-seal`; the row stores
  `shared_seal = 1` and `z3_percent = round(100·z3_days / D)` (actual share, informational). Without earlier plans
  `--shared-seal` is refused (owner answer 6). Example: start `2023-06-08` with `S3 = 2025-11-23` gives `D' = 899`,
  `z1_days = 634`, `z2_days = 265`.
- **Storage** (`experiments.sqlite3`, `user_version` 3 → 4 by `experiments_queue.ensure_schema`, sequential and
  idempotent per Step 6; the raise moves to `> 4`; `SQLITE_CONNECT_ALLOWLIST` unchanged): `zone_plans(seq PK, plan_id
  UNIQUE, created_utc, timeline_start_day, timeline_end_day, z1_end_day, z2_end_day, z3_percent, shared_seal,
  ingest_cutoff, created_by='owner', prev_digest, digest UNIQUE)`; `BEFORE UPDATE/DELETE` triggers `RAISE(ABORT,
  'append-only zone plan')`; hash chain as Step 6.

### Schema 3 → 4: columns on existing tables

| Table | Added columns (all nullable, `ADD COLUMN … DEFAULT NULL`) | Rule |
|---|---|---|
| `jobs` (Step 1 queue, mutable status) | `plan_id`, `zone` (`research` when NULL) | Written at enqueue and validated against `zone_plans`; the dispatcher reads `(plan_id, zone)` only from here, never from job parameters. Index `(plan_id, zone)`. |
| `trials` | `plan_id`, `candidate_hash` | Required (non-NULL, checked in `append_trial`) when `zone ∈ {zone1, zone2, zone3}`; NULL for `research`. Index `(plan_id, candidate_hash)`. |
| `campaigns` | `plan_id`, `zone` | A zone campaign's `period` is its zone's replay period (below); Step 6's `campaign-mismatch` and `duplicate-trial` rules then apply per zone campaign unchanged. |
| `validation_reports` | `n_eff_source ∈ {campaign, zone1_plan}`, `n_eff_ref_json` | NULL means `campaign` (Step 6 behaviour). |

**Digest stability.** Step 6's `digest = sha256(canonical(row without digest))` is defined over the v3 columns plus
every v4 column whose value is **non-NULL**. Rows written before the migration have NULL in every v4 column, so their
digests and chains verify unchanged (S7-G11); triggers stay as they are (`ADD COLUMN` is DDL, not `UPDATE`).

### Candidate identity across zones

Step 5's `BacktestSpec` carries `period`, so a strategy's Step 6 `spec_hash` differs in each zone. Step 7 adds
`candidate_hash = sha256(canonical(BacktestSpec without period))`, computed by the same canonicaliser as `spec_hash`;
`zone` and `plan_id` are job/trial columns, not spec fields, so they never enter it. `ingest_cutoff` stays in (it is
the plan's, identical in every zone). `candidate_hash` links a Zone-1 trial → the Zone-2 job → `zone3_unlocks(plan_id,
candidate_hash)` → the Zone-3 job. Replay periods per zone: Zone 1 `[start, z1_end_day − 1d]`, Zone 2 `[start,
z2_end_day − 1d]`, Zone 3 `[start, end]` (all start at `timeline_start` so the engine's state warms up identically).
One campaign per hypothesis per zone; zone campaigns and zone jobs are appended by `experiments_queue` functions called
from the owner CLIs (`zone_plan.py` subcommands `campaign`, `eval`, `validate`; `zone3_unlock.py`). Step 8 adds the
proposer path.

### Gateway contract

`ZoneGateway` is constructible only with the module-private `_ZONE_TOKEN = object()` (never exported, F2), and only
`api/scripts/research_worker.py`'s dispatcher receives it, through `zone_gateway.open_for_job(conn, job_row,
_ZONE_TOKEN)`. The dispatcher derives `(plan_id, zone)` from the **job row's columns**, never from job parameters. A
gateway exposes only:

| Method | Rule (`Z` = the gateway's zone, `E_Z` its exclusive end, `H_Z` its knowledge horizon) |
|---|---|
| `as_of(series_ids, t0, *, availability='observed')` | **Decision and feature reads.** Requires `t0 ≤ H_Z`; calls `catalog_store.as_of(series_ids, t0, ingest_cutoff=plan.ingest_cutoff, start=plan.timeline_start, availability)`; then asserts every returned row has `event_ts_utc < E_Z` and `effective_knowledge_ts ≤ H_Z` (a row failing it raises, never filtered silently). |
| `outcome_frame(series_ids, start, end)` | **Realized outcomes only (labels, P&L).** `series_ids` must all be in the outcome families `ohlcv:*`, `funding:*`, `perp:*` (any other family, incl. `macro:*`, `flows:*`, ALFRED series and DSL features ⇒ `ZoneViolation('outcome-family')`). Requires `plan.timeline_start ≤ start ≤ end < E_Z`; a horizon window that would cross `E_Z` is refused (the label is `missing-forward-bar`, never read from the next zone). Reads `catalog_store.as_of(…, t0 = plan.created_utc, ingest_cutoff = plan.ingest_cutoff, start = plan.timeline_start)`, so backfilled bars, funding and spreads stamped with their backfill commit time are present (C9), then **hard-clamps** to `plan.timeline_start ≤ event_ts_utc < E_Z` and asserts the clamp before returning. Returns Step 5's typed `OutcomeFrame`, which never reaches signal code (Step 5 G1 AST guard). |
| `series_meta(series_ids)` | Registry metadata only (no observations). |
| `zone`, `plan_id`, `bounds()` | Read-only. |

Everything else raises `ZoneViolation(code)`: `t0` beyond `H_Z`; `start`/`end` beyond `E_Z`; any `ingest_cutoff`
argument; a non-aware or non-UTC timestamp; NaN or out-of-range values; an unknown zone; a plan created after the job;
a `mutable_warning` series (`mutable-series`); an outcome read outside the outcome families. `ZoneViolation` fails the
job, is logged in the job row and, when it happens after `data_read_utc`, ends the trial `failed` (Step 6 rule 5). No
research module imports `catalog_store`, `duckdb` or `api.analytics.backtest.data` except through the gateway (AST,
S7-G10); Step 5's `decision_frame`/`outcome_frame` require `gateway` for any job whose `zone ≠ research` (C5).

### Who may read which zone

| Zone | Readable range | Who | How it is reached |
|---|---|---|---|
| Zone 1 (discovery) | `[start, z1_end)` | `dsl_eval` (Step 5 replay over the Zone-1 period, writing a `zone1` trial), `prescreen` (Step 7); Step 8 proposers later | Enqueue with `zone='zone1'` (owner CLI `zone_plan.py eval` in Step 7). |
| Zone 2 (validation) | `[start, z2_end)`: Zone 2, plus Zone 1 for warm-up and for purged CPCV across Zones 1 + 2 | `zone2_validate` job only (deterministic worker; contract below) | Owner CLI `zone_plan.py validate --plan P --candidate C`, only when `C` has a `completed` `zone1` trial in plan `P`. Zone-2 metrics are written to the ledger first (file-drawer rule) and are readable by the owner only: no Zone-1 job can read `validation_reports` or Zone-2 trial statistics (the ledger reader API is gateway-scoped: Zone-1 callers see Zone-1 trials and every trial's `ast_canonical`, nothing else). |
| Zone 3 (holdout) | `[start, end]` | `zone3_holdout` job only | Owner unlock + single consumption (below). |

**Warm-up across boundaries (strictly causal).** A later zone's rolling windows may read earlier zones (Zone 2 and
Zone 3 gateways start at `timeline_start`); an earlier zone never reads a later one.

### Zone-2 validation contract

A `zone2_validate` job for candidate `C` in plan `P` runs, in this order:

1. **Zone-1 multiple-testing penalty.** From the ledger only (no lake read): every `zone1` trial of `P` (all its Zone-1
   campaigns, any status) gives `N_raw_z1`, `n_unknown_z1`, `n_excluded_z1`; Step 6's `neff.py` on the completed
   trials' Zone-1 return vectors (common window, `T ≥ 60`) gives `K_onc_z1`; `N_eff_z1 = K_onc_z1 + n_unknown_z1 +
   n_excluded_z1`, clamped as Step 6. `V_clusters_z1` comes from the same clustering. The Zone-1 campaign's latest PBO
   (CSCV) report id is referenced, not recomputed.
2. **Replay.** Step 5 replay of `C` over the Zone-2 period `[start, z2_end_day − 1d]` through the Zone-2 gateway, which
   appends a `zone2` trial (`candidate_hash = C`, own `spec_hash`) before any metric (file-drawer rule).
3. **Metrics.** Strict out-of-sample metrics on the return slice `[z1_end_day, z2_end_day)` only: `SR̂`, skew `γ₃`,
   kurtosis `γ₄`, `T_z2`. Purged CPCV and anchored walk-forward over `[start, z2_end_day)` with Step 6's purge and
   embargo around every test group plus an extra embargo of `E` days (Step 6 lane rule) after `z1_end_day`; CPCV and
   walk-forward are reported as the candidate's path distribution (PBO is `not-applicable` for one candidate and the
   Zone-1 PBO is cited instead).
4. **Deflation.** Step 6's DSR with `N_eff = N_eff_z1`, `V = max(V_clusters_z1, 1/(T_z2 − 1))` (`V_null` uses `T_z2`)
   and the Zone-2 `SR̂, γ₃, γ₄, T_z2`; `N_eff_z1 = 1` ⇒ `SR₀ = 0`, as in Step 6's formula. The second value that Step 6 has for `SR₀` since 24-12-26 is not used here: Zone 2's days had no part in the choice. Zone-1 campaign reports do use it.
5. **Report.** One `validation_reports` row on the Zone-2 campaign with `n_eff = N_eff_z1`, `n_eff_source =
   'zone1_plan'`, `n_eff_ref_json = {plan_id, zone1_trial_ids, k_onc_z1, n_unknown_z1, n_excluded_z1,
   zone1_pbo_report_id}`.

A `zone3_holdout` job uses the same contract over `[z2_end_day, end + 1d)` with `N_eff = N_eff_z1` and records in
`n_eff_ref_json` also `n_zone2_validated` (distinct candidates with a completed `zone2` trial in `P`).

### Zone 3 single-use seal

- **Unlock (owner only).** `python -m api.scripts.zone3_unlock --plan P --candidate C` refuses unless stdin and stdout
  are a TTY and the owner retypes the first 12 characters of `C`; `C` must have a `completed` `zone2` trial in plan
  `P`. It appends `zone3_unlocks(seq, unlock_id UNIQUE, plan_id, candidate_hash, created_utc, reason, UNIQUE(plan_id,
  candidate_hash), prev_digest, digest)`. No route, job or research module can append to `zone3_unlocks` (AST: only
  `zone3_unlock.py` and `experiments_queue.py` reference the insert).
- **Consume (once).** The `zone3_holdout` claim inserts `zone3_consumptions(seq, unlock_id UNIQUE, job_id UNIQUE,
  consumed_utc, prev_digest, digest)` in the same `BEGIN IMMEDIATE` as the claim; only then is a Zone-3 gateway
  issued. A second job for the same unlock fails the `UNIQUE` constraint ⇒ `Zone3SealConsumed`, no data read. A
  consumed seal is never retried, whatever happens to the job (a killed job ends `interrupted`, Step 6 rule 5); the
  holdout for that candidate is spent.
- Both tables are append-only with the same triggers and hash chain; `verify()` walks them with the ledger.
- Zone-3 results are readable by the owner only (CLI and Step 6 report readers), never by a Zone-1 or Zone-2 job.

---

## (b) Typed causal expression DSL — `api/analytics/research/dsl.py`

### Grammar (data, never code)

An expression is JSON, parsed by a strict schema (pydantic `StrictModel`, `extra="forbid"`, ≤ 4 KiB, depth ≤ 4).
Node kinds: `{"op": <name>, "args": [<node>, …], "params": {…}}` or leaf `{"series": <series_id>, "how": "last" |
"mean" | "sum"}` (`how` only where the leaf table below asks for it). Dispatch is a static dict from op name to a
`TransformSpec`; there is no `eval`, `exec`, `compile`, `__import__`, `importlib`, `getattr` on input strings,
`pickle` or `marshal` anywhere in the research packages (S7-G5). Step 7 evaluates on the **UTC daily grid** only
(owner answer 3; sub-daily DSL evaluation is deferred until deep live lake history exists).

### Leaves: explicit daily alignment (`daily_align`, a Step 2 feature op, C1)

Every leaf passes through exactly one alignment stage before any operator. Value for UTC day `D` is visible from
`D+1 00:00 UTC` (and never before the rows' own effective knowledge, which the gateway already enforces). The mode is
fixed by a static `LEAF_CALENDARS` table in `dsl.py`, keyed by series-id prefix; a leaf whose series matches no entry
is rejected at parse time (`unknown-calendar`). Entries cover every family Step 1 r5 registers (`ohlcv`, `funding`,
`perp`, `universe`, `onchain`, `stablecoins`, `flows`, `macro`); the FRED list is Step 1's `fred_alfred_adapter` set
`[PLAN VERIFY: re-check against the registry on main; a new series needs an entry before it can be a leaf]`:

| Calendar class | Prefixes (Step 1 registry) | Mode | Rule |
|---|---|---|---|
| `daily_native` | `ohlcv:*:*:1d:*`, `perp:*:*:1d:*` (e.g. `impact_spread_bps`), `stablecoins:*:*:1d:*`, `onchain:*:*:1d:*` | `native` | One value per UTC day; a missing day stays **null** (never carried: an exchange outage or a missed snapshot is a gap). |
| `exchange_24x7` sub-daily | `ohlcv:*:*:{15m,1h,4h}:*`, `perp:*:*:{15m,1h,4h}:*`, `funding:*:*:{1h,8h}:*` (MF-7a) | `reduce(how)` | Bars with `event_ts ∈ [D, D+1)`. `how="sum"` requires **100%** of the expected bars for the interval (96 / 24 / 6; `8h`: 3), else null. `how="mean"` requires **≥ 80%**, else null. `how="last"` takes the last bar that closes at or before `D+1 00:00 UTC` and lies inside `[D, D+1)`, else null. Zero bars ⇒ null. |
| `exchange_events` | `funding:*:*:-:*`, `perp:*:*:-:*` (e.g. `oracle_px`) | `reduce(how)` | `how ∈ {"mean", "last"}` with ≥ 1 event in `[D, D+1)`, else null. `how="sum"` is refused at parse time (`daily-sum-unsupported`): the expected event count is not registered, so a partial day could not be detected. |
| `release_business_daily` | `flows:farside:*`, `macro:fred:{RRPONTSYD,VIXCLS,VXVCLS,BAA10Y,T10Y2Y,DGS10,BAMLH0A0HYM2,SP500,NASDAQ100,DTB3}:-:value` (all but the first for Step V) | `carry(limit=5)` | See carry rule. |
| `release_weekly` | `macro:fred:{WALCL,WDTGAL,WTREGEN,WRESBAL}:-:value`, and `macro:fred:DTWEXBGS:-:value` (daily observation dates, published weekly on Mondays with a 3–10 day lag) | `carry(limit=10)` | See carry rule. |
| `release_monthly` / `release_quarterly` | none registered today | `carry(limit=40)` / `carry(limit=110)` | See carry rule. |
| excluded | `universe:*` (listing membership flags) | — | Refused as a leaf (`non-feature-series`): universe membership belongs to Step 5 universes, not to signals. |

**Carry rule (release calendars only).** Inside one evaluation at decision cutoff `t0` (one `as_of(t0)` frame, see
below), `daily_align` takes for each day `D ∈ [start, floor_day(t0))` the observation with the newest `event_day ≤ D`
in that frame and carries it while `D − event_day ≤ limit` days; otherwise null. The frame holds the `t0` vintage of
every event day, so the aligned series is strictly causal **for the instant `t0`** (same-vintage lookback); it is not
the history of what was known on each earlier day. A carried value is tagged `quality_flag = 'carry_within_calendar'`
in the flattened output, distinct from exchange gaps. Limits (owner answer 7): business-daily 5 d (a weekend, a
holiday and a one-day publication lag), weekly 10, monthly 40, quarterly 110 (the last three mirror Step 5's `PERIODS`
staleness). Carry never applies to a `daily_native`, `exchange_*` or excluded class. Effect: business-day and weekly
series reach full daily density inside their limit, so `robust_z` (`f = 0.8`), `pct_rank` (90%) and `ema` behave as
on a 24×7 series instead of going null.

**Evaluation semantics: terminal value vs. point-in-time panel.**

- `as_of_dag(dag, t0, …)` reads one `as_of(t0)` frame and runs `run_dag`; only its **terminal** value (the last day
  before `t0`) is a point-in-time signal. Earlier days of that output are `t0`-vintage values and must never be used
  as historical signals.
- `panel_dag(dag, instants, …)` returns the **diagonal** panel: entry `i` is the terminal value of
  `as_of_dag(dag, instants[i], …)`. Reference path: literally that call per instant (the oracle). Fast path: Step 5's
  knowledge-epoch evaluator, generalised: an epoch ends at any instant at which a row becomes visible for an event
  day earlier than the previous instant's day (a revision of a visible key, **or** a lagged first release such as a
  weekly FRED print or a late snapshot); within an epoch one `as_of` pass at the epoch's last instant, restricted per
  instant by `event_ts`, gives the same terminal values by prefix invariance (S2-G7). Fast ≡ reference byte for byte
  (S7-G9). Every multi-day use of a DSL or leaf series goes through `panel_dag`: the Step 5 `dsl` signal source
  (instants = Step 5 decision times) and the prescreen panel (instants = `D + 1d 00:00 UTC`). A single `as_of(H_Z)`
  read used as a multi-day panel is a defect (guard: `prescreen.py` and the `dsl` signal path never call `as_of_dag`
  or `gateway.as_of` directly, AST check in `test_dsl_compile.py`).

### Operators

| DSL op | Signature (types) | Maps to (Step 2 feature op) | Free numeric params |
|---|---|---|---|
| `rob_z` | `(x: series) -> score` | `robust_z(w, f=0.8)` | `w ∈ WINDOWS` |
| `pct_rank` | `(x: series) -> rank` | `pct_rank(w, m=max(5, ⌈w/4⌉), scale="signed")`, output in `[−1, +1]` | `w ∈ WINDOWS` |
| `ema` | `(x: series) -> same type` | new `ema(w)`: bit-identical to `htf_evidence.ema` (F8): SMA-seeded, `α = 2/(w+1)`, **resets on any null input** and re-seeds after `w` valid days. Because leaves are aligned first, a reset happens only on a real gap (exchange outage, or a release past its carry limit) | `w ∈ WINDOWS` |
| `delta` | `(x: series) -> same type` | new `delta(w)`: `x_t − x_{t−w}` on daily grid positions (calendar days), null if either is null (after alignment, a carried release value is not null) | `w ∈ WINDOWS` |
| `ratio` | `(x: series, y: series) -> generic` | new `ratio`: `x_t / y_t`, null when `|y_t| ≤ 1e-12` | none |
| `kalman_resid` | `(y: series, x: series) -> generic` | `kalman_beta(δ=1e-5, n₀=60, g=5, on)` field `residual`; `on="log_returns"` iff both are price-like | none |
| `corr` | `(x: series, y: series) -> corr` | `fisher_corr(w, on)` field `r` (C2); symmetric | `w ∈ WINDOWS` |
| `if_regime` | `(r: series, a: series, b: series) -> generic` | new `if_regime(c)`: `a_t` if `r_t ≥ c`, `b_t` if `r_t < c`, null if any needed input is null | `c ∈ CONSTS` |
| `clip` | `(x: series) -> same type` | new `clip(k)`: `min(max(x_t, −k), k)` | `k ∈ {1, 2, 3}` |

`WINDOWS = (7, 14, 28, 60, 90, 180, 365)` days; `CONSTS = (−3, −2, −1, −0.8, −0.6, −0.5, −0.4, −0.2, 0, 0.2, 0.4,
0.5, 0.6, 0.8, 1, 2, 3, 10, 20, 50, 80, 90)` (the `±0.2 … ±0.8` points serve `if_regime` on a signed rank).
Types: `price` (a lake series with `default_scale="log"` and positive values), `series` (any aligned leaf or op
output), `score`/`rank`/`corr`/`generic` (outputs). `ratio` denominators and `kalman_resid`/`corr` in `log_returns`
mode check types at parse time. Leaves must be lake series readable through the gateway (`mutable_warning` ⇒
`mutable-series`).

### Complexity caps and canonical form

- **AST caps:** nodes ≤ 7 (every operator and leaf counts; params do not), depth ≤ 4, **free numeric parameters
  ≤ 3 inside the AST** (every window, constant and clip bound counts; roadmap §5.2). Values off the grids are
  rejected, never snapped silently.
- **Execution thresholds are not AST parameters.** `compile_backtest` takes `entry`/`exit` from a fixed table per root
  type, at zero parameter cost: `score` `(1.0, 0.0)`, `rank` `(0.6, 0.2)`, `corr` `(0.5, 0.0)`. An override is
  allowed only from the same type's grid (`score`: entry `{1, 2, 3}`, exit `{0, 0.5, 1}`; `rank`: entry `{0.6, 0.8}`,
  exit `{0, 0.2, 0.4}`; `corr`: entry `{0.5, 0.6, 0.8}`, exit `{0, 0.2}`), must satisfy `entry > exit ≥ 0`, enters
  `candidate_hash`, and therefore is a separate trial that counts in `N_eff`. A root of type `generic` cannot be
  traded (`untyped-signal-root`): wrap it in `rob_z`, `pct_rank` or `corr` first.
- **`ast_canonical`**: UTF-8 JSON, keys sorted, no whitespace, numbers as the grid's exact decimal strings
  (`"0.5"`), leaf `how` omitted where the leaf table gives no choice; arguments of symmetric ops (`corr`) ordered by
  their own canonical strings. `ast_hash = sha256(ast_canonical)`. Canonicalisation is idempotent and stored in Step
  6's `trials.ast_canonical`; `spec_hash` and `candidate_hash` cover it.

### Anti-homogenization gate (leaf-grounded similarity)

- **Labels:** an operator node is labelled by its op name; a leaf by `series_id` + `how`. **Params are ignored**, so
  re-tuning a window or clip bound is "the same idea"; symmetric ops match either child order.
- **Grounded match size** for a node pair `(a, b)`: `G(a, b) = 0` if labels or arities differ; `G = 1` for two equal
  leaves; for two equal operators, `s = Σ G(child pairs)` (best order for symmetric ops) and `G = 1 + s` if `s > 0`,
  else `0`. So an operator chain matches only where it reaches a common leaf series.
- **Similarity:** `sim(A, B) = 2·max_{a∈A, b∈B} G(a, b) / (|A| + |B|)` with `|·|` the node count. Exact DP over node
  pairs (≤ 7 × 7). Examples: `clip(rob_z(ema(S₁)))` vs `clip(rob_z(ema(S₂)))`, `S₁ ≠ S₂` ⇒ `0.0`; the same expression
  with other windows or clip bound ⇒ `1.0`; `clip(rob_z(ema(S)))` vs `rob_z(ema(S))` ⇒ `2·3/7 ≈ 0.857`; `rob_z(S)` vs
  `delta(S)` ⇒ `0.5`; `corr(S₁, S₂)` vs `corr(S₁, S₃)` ⇒ `2·2/6 ≈ 0.667`.
- **Rule (owner answer 4):** a candidate is rejected (`ast-too-similar`, naming the closest trial) when `max sim >
  0.70` against every prior DSL trial (any status, any campaign, any zone) in the same zone plan, read from
  `trials.ast_canonical`. No override. Collinear proxies on different series (e.g. two price series) are not this
  gate's job; the prescreen's ONC clusters handle them.
- **Rejections are logged, not trials:** `dsl_rejections(seq, plan_id, campaign_id, ast_canonical, code, detail,
  created_utc, prev_digest, digest)` (append-only, v4) records every complexity, type, grid, calendar and similarity
  rejection; no data is read for a rejected candidate.

### Compiler

- `compile_feature(ast) -> FeatureDag`: one node per DSL node (each leaf's `daily_align` stage included), each a
  registered `feature` op call; evaluated by `feature_pipeline.run_dag(dag, frames)` (C3). A DAG is `feature`-only by
  construction; a non-feature op raises `NonFeatureTransformError`.
- `compile_backtest(ast, *, campaign, legs, polarity, entry=None, exit=None) -> BacktestSpec`: Step 5 `basket` with
  signal source `dsl` (`ast_canonical`, `ast_hash`, `polarity ∈ {mean_revert, momentum}`; `mean_revert` is Step 5's
  `−sign(z)`, `momentum` its negation), the zone campaign's period and the plan's `ingest_cutoff`, and Step 5's
  `threshold_band(entry, exit)` from the threshold table (C4). It validates the root type and `entry > exit ≥ 0`, then
  `spec.validate()` applies Step 5's checks.
- **Causality coverage without a lake import in `dsl.py`:** `dsl.py` imports no `catalog_store` (guard check 3).
  `dsl.as_of_dsl(ast, t0, *, as_of_fn, ingest_cutoff)` compiles and delegates to `feature_pipeline.as_of_dag(dag, t0,
  *, as_of_fn, ingest_cutoff)` in `api/analytics/transforms/pipeline.py`, whose module is already in Step 1's
  `CAUSAL_MODULES`; `as_of_dag` and `panel_dag` are registered in `CAUSAL_READERS`. The canary injects `catalog_store.as_of` as
  `as_of_fn`; in jobs the worker injects the gateway's `as_of`. The canary runs every single-operator AST (each leaf
  calendar class included) and 200 seeded random valid ASTs with Step 1's P1–P6 perturbations (flattened Step 2
  schema, `max diff == 0.0`). Each new feature op (C1) is also in Step 2's registry-driven S2-G7.

---

## (c) Deterministic feature pre-screener — `api/analytics/research/prescreen.py`

**Step V changes this screener for runs that name a lane; see the section at the end.**

Job kind `prescreen` in `mysite-research-worker`, **Zone 1 only** (the dispatcher refuses any other zone). Inputs: a
target instrument and horizons `h ∈ {1, 7, 30}` days, and ≤ 200 candidate features (lake series ids as aligned
leaves, and/or DSL ASTs that pass (b)). Domains: every lake domain readable through the gateway; Narrative and Pair
Trading factors are not candidates in the first release (no lake domain holds them) `[SYNCED 22-12-26]` `[SYNCED 14-12-26 (slice B, 1c6bb9fd): no lake domain for them; attention/universe_pit is forward-only from its first day and venue lists carry volume_24h, log S7-01]`.

1. **Panel (diagonal, point-in-time).** Each feature's Zone-1 daily panel is `panel_dag(feature_dag, instants = [D +
   1d 00:00 UTC for D in Zone 1], as_of_fn = gateway.as_of, …)` (a raw series is a one-leaf DAG), so day `D` uses only
   what was known at `D + 1d`, for every vintage class (`bitemporal_alfred` and `immutable_snapshot` revisions
   included); never one `as_of(H_1)` read reused across days. Forward log returns `R_h(t)` of the target from `outcome_frame` (no window crosses `z1_end_day`). Features with fewer than 250
   non-null Zone-1 days are excluded (listed). Pairwise deletion per statistic.
2. **Scores per feature and horizon:** Rank IC (Spearman, average ranks for ties; Step 6's IC function), ICIR (Step 6
   monthly rule), unbiased distance correlation and KSG MI (`k = 5`) through Step 2's `dependence` functions (C8)
   called with **`K = 0`** (lag 0 only: `R_h` already encodes the horizon), each with its circular-shift p-value (Step
   2's `P = 200`, seed fixed). No new statistic code.
3. **Collinearity clusters.** Spearman correlation of the feature panel over common Zone-1 days (≥ 250), absolute
   value (a sign-flipped proxy is still a proxy); Step 6's `denoise_and_onc_from_corr(|ρ|, T, seed=…)` in
   `validation/neff.py` (C11): Marchenko–Pastur denoise with `q = T/N`, distance `√(½(1 − ρ))`, ONC, including its
   collapse rule and degenerate-case rules. No `sklearn`, no `skfolio`.
4. **Cluster leaders.** Within each cluster, rank features by the mean of their ranks on `|IC_7|`, dCor_7 and MI_7;
   ties by fewer AST nodes, then `series_id`/`ast_hash` order. Output: leaders, membership, every score and p-value,
   exclusions, and the panel's `sha256`.
5. **Accounting.** One append-only `prescreen_runs(seq, run_id UNIQUE, plan_id, job_id UNIQUE, n_features,
   n_excluded, features_sha256, result_sha256, created_utc, prev_digest, digest)` row (v4) is committed **before** the
   result is readable (file-drawer rule). Prescreen runs are not trials; Step 8 decides how they count in
   multiple-testing accounting.

Budget: 200 features × 4 years in ≤ 10 min and ≤ 2 GB RSS in the worker (with `K = 0`: 200 × 3 horizons × 2
statistics × 201 evaluations ≈ 241,000 dependence evaluations on ≤ 1,460 pairs each).

---

## (d) Isolation guards, files, non-goals and the Hard Exit Gate

### Isolation guards (new `api/tests/tooling_guards/test_research_firewall.py`)

1. **No network:** `imported_modules()` / `is_network()` from `test_import_boundary.py` (F1), plus `aiohttp`,
   `websockets`, `urllib3`, over `api/data/research/**`, `api/analytics/research/**` and the Step 7 code paths of
   `api/scripts/research_worker.py`: zero hits, **no** allowance (Step 8 adds exactly one).
2. **No code execution, no subprocess, no git:** AST: no `eval`, `exec`, `compile`, `__import__`, `importlib`,
   `pickle`, `marshal`, `subprocess`, `os.system`, `os.popen`, `ctypes`, and no `getattr`/`globals()` lookups driven by
   non-literal strings in the research packages; plus F9's `find_llm_subprocess_or_git` detector (`subprocess`
   import, `os.system(`, case-insensitive `\bgit\b` anywhere in the file, `gitpython`/`pygit2`/`dulwich` imports
   included) over `api/data/research/**` and `api/analytics/research/**` (C12).
3. **One door to the lake:** in the research packages only `zone_gateway.py` imports `api.data.catalog_store`;
   none imports `duckdb`, `sqlite3` or `api.analytics.backtest.data` directly (`dsl.py` and `prescreen.py` included:
   lake access is the injected `as_of_fn` or the gateway object); `_ZONE_TOKEN` is module-private and not exported (F2
   pattern); only `research_worker.py` calls `open_for_job`.
4. **Owner-only actions:** only `zone_plan.py` and `zone3_unlock.py` (plus `experiments_queue.py`) reference the
   `zone_plans` / `zone3_unlocks` inserts and the zone-job enqueue functions; both scripts require a TTY; `zone_plan.py`
   attaches the lake `READ_ONLY` and never references `.writer.lock`.
5. **API stays clean:** a subprocess `import api.main` loads none of `api.data.research`, `api.analytics.research`,
   `polars`, `numba`, `stumpy`, `dcor`, `ruptures` (Step 2 S2-G10, Step 5 G1 compatible).
6. **Nothing in the repo:** no `*.sqlite3`, `job_blobs/`, zone plan or seal artefact is tracked (approval-store
   pattern, F2).
Each check has a planted violation that fails red.

### Touched (Step 7)

New: `api/data/research/{__init__,zone_gateway}.py`; `api/analytics/research/{__init__,dsl,prescreen}.py`;
`api/analytics/transforms/causal/{ema,arith,regime,daily_align}.py` (`ema`, `delta`, `ratio`, `clip`, `if_regime`,
`daily_align`); `api/scripts/{zone_plan,zone3_unlock}.py`; tests `api/tests/data/research/test_zone_gateway.py`,
`api/tests/analytics/research/test_{dsl_parse,dsl_align,dsl_canonical,dsl_similarity,dsl_compile,zone_validation,prescreen}.py`,
`api/tests/tooling_guards/test_research_firewall.py`.
Modified: `api/data/experiments_queue.py` (`ensure_schema` 3 → 4; tables `zone_plans`, `zone3_unlocks`,
`zone3_consumptions`, `dsl_rejections`, `prescreen_runs`; v4 columns on `jobs`, `trials`, `campaigns`,
`validation_reports`; job kinds `dsl_eval`, `prescreen`, `zone2_validate`, `zone3_holdout`; zone enqueue functions;
`trials.zone` values) `[STEP-6 SYNC]`; `api/data/trial_ledger.py` (v4 columns, NULL-omitting digest canonicaliser,
`candidate_hash`, gateway-scoped readers) `[STEP-6 SYNC]`; `api/analytics/backtest/validation/{neff,report}.py`
(`denoise_and_onc_from_corr`; `n_eff_source = 'zone1_plan'` path) `[STEP-6 SYNC]`; `api/scripts/research_worker.py`
(zone dispatch); `api/analytics/transforms/{registry,pipeline}.py` (new ops, `run_dag`, `as_of_dag`, `panel_dag`) and
`causal/corr.py` (`on`) `[STEP-2 SYNC]`; `api/analytics/backtest/{spec,data,signals}.py` (signal source `dsl` with
`polarity`, required `gateway` for zone jobs) `[STEP-5 SYNC]`; `api/tests/tooling_guards/test_causal_canary.py`
(`CAUSAL_READERS` entries for `as_of_dag` and `panel_dag`); `api/tests/tooling_guards/test_transform_separation.py` (C8 allowance for
`prescreen.py`) `[STEP-2 SYNC]`; `.gitignore` only if S7-G10 check 6 needs a new pattern.

### Strictly untouched

Every router and model (Step 7 adds no route); `api/main.py`; all of `web/**`; `api/data/attention/llm_*.py`,
`llm_client` and every D-38 path; `api/data/catalog_store.py` (wrapped, not changed); lake write paths and datasets;
Step 6's ledger triggers and existing columns (extended by new tables and nullable columns only);
`SQLITE_CONNECT_ALLOWLIST`, `DUCKDB_CONNECT_ALLOWLIST`; `test_import_boundary.py`, `test_approval_store_guard.py`,
`test_freshness_coverage_guards.py` (their patterns are reused, the files are not edited); `deploy/**`, `.github/**`.

### Step 7 non-goals

The LLM discovery HTTP client (`llm_discovery_client.py`), prompts, provider budgets and the hypothesis-to-AST
mechanism statement (Step 8); PySR and any `--group discovery`; Romano–Wolf stepdown and N_eff accounting of
prescreen runs (Step 8); hypothesis dossiers, hash-chained promotion, `/research` UI, Telegram or any notification;
any route or page; promoting anything into the live direction model; sub-daily DSL evaluation; transforms on DSL
outputs beyond the 9 operators and `daily_align`; an override for the similarity gate; a daily `sum` of event series.

### Hard Exit Gate (all must pass; numbers are measured)

| Gate | Test | Pass condition |
|---|---|---|
| S7-G1 Zone plans | `test_zone_gateway.py`, script tests | For 20 timeline lengths (`D` from 730 to 4,000) and both `p = 15` and `p = 20`: `z1_days = ⌊60·D/100⌋`, `z3_days = ⌈p·D/100⌉`, `z3_days/D ∈ [p/100, p/100 + 1/D)`, Zone 2 takes the remainder and is `≥ ⌊20·D/100⌋`, zones tile `[start, end]` with no gap or overlap; `--z3 14`, `21` or `D < 730` refused; `UPDATE`/`DELETE` on `zone_plans` abort; chain verifies and a tampered row fails; a later plan whose Zone 1/2 would reach past the global seal start `S3` is refused; `--shared-seal` puts `z2_end_day = S3`, splits `[start, S3)` 60/25, stores `shared_seal = 1` and the actual `z3_percent`, succeeds for a plan with `z3_days / D > 0.20` (e.g. the `2023-06-08` example, about 0.297), and is refused when `z1_days < 365` or `z2_days < 180` or with `--z3`; the plan pins `ingest_cutoff`; `zone_plan.py` opens the lake `READ_ONLY` and leaves no lake connection open (Step 1 G8 instrumentation), and exits cleanly on `LakeBusy`. |
| S7-G2 Zone 1 cannot read Zones 2/3 | `test_zone_gateway.py` (seeded lake fixture spanning all zones, incl. ALFRED revisions published in later zones, `exchange_close` backfill rows, and backfilled `ohlcv`/`funding`/`perp` rows whose knowledge time is after every zone) | 10,000 seeded crafted calls (t0 / start / end at, ±1 µs around and beyond `H_1`/`E_1`; huge, negative, naive and non-UTC times; extra `ingest_cutoff`; `availability='exchange_close'`; unknown series): every call either returns rows with `event_ts < E_1` **and** (for `as_of`) `effective_knowledge_ts ≤ H_1`, or raises `ZoneViolation`; zero rows from Zone 2/3 in total; a Zone-1 revision first published in Zone 2 is invisible to `as_of`. `outcome_frame`: backfilled Zone-1 execution bars, funding and spreads are **all** returned (row count equals the fixture's), rows with `event_ts ≥ E_1` never appear, a `macro:*`/`flows:*`/feature id raises `outcome-family`, an `end ≥ E_1` raises. Same matrix for a Zone-2 gateway against Zone 3. |
| S7-G3 Warm-up direction | `test_zone_gateway.py` | A Zone-2 `rob_z(w=365)` at `z1_end_day` uses Zone-1 rows and equals the full-history value; a Zone-1 label whose window crosses `z1_end_day` is `missing-forward-bar`; CPCV fold construction around `z1_end_day` applies the extra embargo. |
| S7-G4 Candidate identity and Zone 3 seal | `test_zone_gateway.py`, script tests | The same strategy replayed in Zones 1, 2 and 3 has three `spec_hash` values and one `candidate_hash`; changing `polarity`, a threshold or any AST param changes `candidate_hash`. No unlock ⇒ `ZoneViolation`, no read; `zone3_unlock` without a TTY or with a wrong retyped prefix refuses; an unlock for a candidate without a completed Zone-2 trial refuses; first consumption succeeds, the second raises `Zone3SealConsumed` with zero reads; a job killed after consumption is `interrupted` and never retried; triggers block `UPDATE`/`DELETE` on both tables; Zone-1 and Zone-2 trials of the plan sit in their own zone campaigns with no `campaign-mismatch`. |
| S7-G5 DSL is data | `test_dsl_parse.py` | Each rule (unknown key/op, nodes > 7, depth > 4, AST params > 3, off-grid window/constant/clip/threshold, `entry ≤ exit`, `generic` root traded, wrong type, `mutable_warning` leaf, unknown calendar, `how` missing or not allowed, `sum` on an event series, > 4 KiB, NaN/inf) has a negative case with its code; `rob_z(ema(x, 14), 180)` and `rob_z(delta(x, 7), 90)` compile with default thresholds (2 AST params); 100,000 seeded random JSON documents raise only `DslError`; guard check 2 green. |
| S7-G6 Leaf alignment | `test_dsl_align.py` | A business-day fixture (no weekends) with `carry(5)`: `ema(w)`, `rob_z(w)`, `pct_rank(w)`, `delta(w)` are non-null on ≥ 99% of days after warm-up for every `w ∈ WINDOWS`; a weekly fixture with `carry(10)` likewise; a release gap longer than the limit gives nulls from day `limit + 1` and `ema` resets there; within one `as_of(t0)` frame the carry uses the `t0` vintage of each event day; carried values carry `carry_within_calendar`; every registered Step 1 family resolves to a `LEAF_CALENDARS` class or to `non-feature-series` (`universe:*`), `perp:*:*:1d:*` is `daily_native`, and `DTWEXBGS` is `release_weekly` (a Monday-published week stays non-null through Sunday). A 24×7 daily series with a 2-day outage stays null on those days and `ema` resets (equal to `htf_evidence.ema`). Hourly `reduce`: 23 of 24 bars ⇒ `sum` null, `mean` value; 18 of 24 ⇒ `mean` null (75% < 80%); `last` takes the 23:00 bar. |
| S7-G7 Canonical form | `test_dsl_canonical.py` | Key order, whitespace and symmetric-argument order never change `ast_canonical`/`ast_hash`; canonicalisation is idempotent and round-trips; stored value equals `trials.ast_canonical`. |
| S7-G8 Originality | `test_dsl_similarity.py` | Identical ⇒ 1.0; `clip(rob_z(ema(S₁)))` vs `clip(rob_z(ema(S₂)))`, `S₁ ≠ S₂` ⇒ `≤ 0.50` (0.0) and accepted; the same on `S₁` with only window/clip params changed ⇒ 1.0 and rejected; 12 hand-computed pairs (incl. the (b) examples) match exactly; `sim = 0.70` passes and `> 0.70` fails; comparison covers every prior DSL trial in the plan, across campaigns and zones; each rejection appends one `dsl_rejections` row and reads no data. |
| S7-G9 Compiler and causality | `test_dsl_compile.py`, `test_causal_canary.py`, Step 2 S2-G7 | Every DSL op and `daily_align` mode maps to a registered `feature` op (registry check); compiled DAG output equals hand-composed Step 2 op calls bit for bit; `ema` equals `htf_evidence.ema` bit for bit; `pct_rank` output lies in `[−1, 1]` and a `momentum` and a `mean_revert` spec on the same AST produce both `+1` and `−1` targets on a fixture; new ops pass prefix invariance; `as_of_dag` and `panel_dag` pass the canary on every single-op AST (each calendar class) and 200 seeded ASTs with max diff `0.0`; `panel_dag` fast path ≡ reference path byte for byte on a fixture with ALFRED revisions, a lagged weekly release and a late snapshot; AST check: `prescreen.py` and the Step 5 `dsl` signal path call `panel_dag`, never `as_of_dag` or `gateway.as_of` for multi-day series; `dsl.py` imports no `catalog_store` (guard check 3); `compile_backtest` output passes Step 5 `spec.validate()` and a planted non-feature node fails with `noncausal-transform`. |
| S7-G10 Isolation | `test_research_firewall.py` | Checks 1–6 green, each with a planted violation failing red (check 2 incl. a planted `git` mention and a planted `import subprocess`). |
| S7-G11 Schema | `test_experiments_queue.py`, `test_trial_ledger.py` | `ensure_schema` migrates `v0 → v4` … `v3 → v4` from either process, ends schema-identical to a fresh v4 file (incl. the v4 columns and indexes), is idempotent on v4, survives two racing processes, and raises `SchemaVersionError` on v5 or negative without touching the file; a v3 ledger with 1,000 rows per table still passes `verify()` after migration (digests unchanged); a zone trial without `plan_id` or `candidate_hash` is refused. |
| S7-G12 Zone-2 contract | `test_zone_validation.py` | A plan with 44 Zone-1 trials (40 completed in 6 planted return clusters, 3 cancelled after data read, 1 excluded): the Zone-2 report has `n_eff = N_eff_z1 = 6 + 3 + 1 = 10`, `n_eff_source = 'zone1_plan'`, and `n_eff_ref_json` lists all 44 trial ids; DSR uses that `N_eff` and `V = max(V_clusters_z1, 1/(T_z2 − 1))` (matches a hand computation to 1e-12); OOS metrics use only `[z1_end_day, z2_end_day)` returns; PBO is `not-applicable` and cites the Zone-1 PBO report; the `zone2` trial row exists before the report; a Zone-1 job cannot read the report (reader API). |
| S7-G13 Prescreen | `test_prescreen.py` | Synthetic panel with 3 proxies (ρ ≈ 0.9, one sign-flipped) and 2 independent features ⇒ 3 clusters, leaders deterministic over 20 seeds; IC equals `scipy.stats.spearmanr`; dCor/MI come from Step 2's functions called with `K = 0` (call spy) and ONC from `denoise_and_onc_from_corr` (call spy); **a late-Zone-1 ALFRED revision (and a late `immutable_snapshot` row) planted for an early-Zone-1 date leaves that date's panel entry and every score computed only from earlier days bit-identical**, while the revised value appears from its knowledge day on; a `prescreen` job with `zone='zone2'` is refused; the `prescreen_runs` row exists before the result is readable; 200 features × 4 years ≤ 10 min, ≤ 2 GB RSS. |
| S7-G14 No regression | full `api/tests/tooling_guards/`, Steps 1, 2, 5, 6 suites, web tests | All green (incl. `test_transform_separation.py` with the C8 allowance and `test_freshness_coverage_guards.py` unchanged); no file under `api/routers/`, `api/models/`, `web/` changed; `SQLITE_CONNECT_ALLOWLIST` and `DUCKDB_CONNECT_ALLOWLIST` unchanged. |

---

## Owner answers (j, 09-12-26; 1–5 in r2, 6–7 in r2.1)

1. **Timeline and Zone-3 share.** `--start` is a required CLI parameter, not fixed in the spec; `--z3` defaults to 15
   and `[15, 20]` is honoured exactly ((a) Boundaries). Guidance for the first plan: `2020-01-01` suits BTC/ETH/macro
   daily discovery (about 4.2 y Zone 1, 1.75 y Zone 2, 1.05 y Zone 3); a Hyperliquid perp-execution plan starts at the
   earliest causal Hyperliquid history (`2023-06-08` or the backfill start) and, because of the never-recycled rule,
   is created with `--shared-seal` (answer 6).
2. **New data after the plan.** Confirmed: data after `timeline_end_day` stays unreadable to research code until a new
   plan covers it, and Zone-3 days are never recycled into Zone 1 or Zone 2.
3. **Daily-only DSL.** Confirmed: Step 7 evaluates on the UTC daily grid only; sub-daily (`4h`/`1h`) DSL evaluation is
   deferred until deep live lake history accumulates.
4. **Similarity scope.** Confirmed: every prior DSL trial in the same zone plan, across all campaigns, no override,
   with the leaf-grounded similarity of (b).
5. **D-41.** D-41 stays in `governance-d39-d42-draft.md`, its grammar and zone-split `[ROADMAP CHECK]` resolved by
   this r2, until Step 8 settles the LLM provider budget, PySR and Romano–Wolf items; it is then recorded in
   `decisions.md` before Step 7 EXECUTE.

6. **Shared seal.** Approved, with pre-seal minimums `z1_days ≥ 365` and `z2_days ≥ 180` instead of the 20%-of-`D`
   check. Never recycling Zone 3 across plans is non-negotiable; `--shared-seal` covers the `2023-06-08` Hyperliquid
   start.
7. **Carry limits.** Approved: business-daily 5, weekly 10, monthly 40, quarterly 110 days, with
   `macro:fred:DTWEXBGS:-:value` in `release_weekly` (weekly Monday publication).

No open questions remain.

## Narrative sync log (14-12-26)

Checked against `origin/main` 5d4b4b7e (full 5d4b4b7e4ab030b571f1b6d952a4dd00de466750). Slice A = PR #289, merge commit 91eb1ed5 (pre-slice-A parent 5c391563). Slice B (branch `claude/narrative-onboarding-followup-b`, PLAN-B 13-12-26) is planned, not built, so class 3 rows describe the plan and must be rechecked after it merges. Class: 1 resolved by slice A, 2 unchanged by slice A and still pending Pair Trading or slice B, 3 affected by slice B, 4 real conflict or needed spec change. Summary and recheck list: `quant-platform-step1_09-12-26/narrative-sync_14-12-26.md`. The status line is unchanged.

| ID | Where (section, line) | Class | Fact on main | Effect on this step |
|---|---|---|---|---|
| S7-01 | Prescreen domains, l.343-344 `Narrative and Pair Trading factors [SYNCED 22-12-26]` | 3 | No lake domain exists for Narrative or Pair Trading (Step 1 defers both, S1-08). Slice B's `universe_pit` is the first point-in-time Narrative-side data, forward only; venue lists carry `volume_24h` per day. | Until a later step ingests them, no Narrative or Pair Trading leaf exists, so the prescreen domain list stays 'lake domains only'. When ingested, `LEAF_CALENDARS` needs a family for them. Inline `[SLICE-B SYNC]` added. |
| S7-02 | Facts C12, l.52 `llm_*.py` glob | 3 | Guard `find_llm_subprocess_or_git` (:437) globs `api/data/attention/llm_*.py` and matches the whole file text. Slice A added `llm_onboarding_clock.py`, `llm_onboarding_record.py`, `llm_onboarding_status.py`; slice B adds `llm_onboarding_gates.py`. Guard unchanged. | Step 7's own guard on `api/data/research/**` and `api/analytics/research/**` is independent and unaffected. Same wording rule applies (the three-letter version-control word, any case, even in comments). |
| S7-03 | Strictly untouched list, l.418 `api/data/attention/llm_*.py` | 1 | Still the correct glob; Step 7 does not edit these files. | No change. |


### Slice B merged, 1c6bb9fd

Checked 14-12-26 against the merged code (PR #294, merge 1c6bb9fd, includes the review fixes after 755e9c96). Merged code, not the plan. Tags above changed from `[SLICE-B SYNC]` to `[SYNCED 14-12-26 (slice B, 1c6bb9fd): ...]`.

| Item | Result | Effect |
|---|---|---|
| S7-01 | No lake domain for Narrative or Pair Trading in Step 1; `attention/universe_pit` is forward only; venue lists carry `volume_24h` per symbol and day. | Confirmed. Prescreen domain list stays 'lake domains only'. |
| S7-02 | `test_freshness_coverage_guards.py` is unchanged vs 5d4b4b7e: `find_provider_host_leaks` :419, `find_llm_subprocess_or_git` :437, `find_llm_tests_without_deny_network` :449, `test_provider_hosts_only_in_llm_client` :476, `test_llm_modules_no_subprocess_no_git` :485. `llm_onboarding_gates.py` (8.8 KB) exists under `api/data/attention/` inside the `llm_*.py` glob and has no `subprocess` text. The guard tests were not executed here (`duckdb` missing in this sandbox). | Confirmed by diff and file read; no Step 7 change. |

## Review log

| # | Severity | Finding (validator r1) | Resolution in r2 |
|---|---|---|---|
| 1 | CRITICAL | `outcome_frame` at `t0 = H_Z` drops every backfilled bar, funding event and spread. | Outcome families only, `t0 = plan.created_utc` with the plan cutoff, hard clamp `start ≤ event_ts < E_Z`, `end < E_Z`; `as_of` keeps `t0 ≤ H_Z` (C9, Gateway contract, S7-G2). |
| 2 | CRITICAL | UTC daily grid + no-fill rules null out `ema`/`rob_z`/`pct_rank`/`delta` on business-day and weekly series. | Leaf `daily_align` with `LEAF_CALENDARS`: `carry(limit)` for release calendars, tagged `carry_within_calendar`, never for exchange series; `ema` gap rule explicit; `htf_evidence.ema` verified on `main` (F8, (b) Leaves, S7-G6). |
| 3 | CRITICAL | `zone2_validate` on one `spec_hash` gives `N_eff = 1`. | Zone-2 validation contract: `N_eff_z1` from all Zone-1 trials of the plan, OOS on Zone-2 days, CPCV with extra embargo, `n_eff_source = 'zone1_plan'` (C10, S7-G12). |
| 4 | CRITICAL | `spec_hash` differs per zone; v4 lacks zone columns. | `candidate_hash` (spec without period); v4 columns on `jobs`, `trials`, `campaigns`, `validation_reports`; per-zone campaigns; NULL-omitting digest rule (C6, (a) Schema and Candidate identity, S7-G4, S7-G11). |
| 5 | CRITICAL | Boundaries ignore `--z3`; Zone 3 absorbs rounding. | Integer formula with `z3_days = ⌈p·D/100⌉`, Zone 2 takes the remainder, assertion `z2_days ≥ ⌊20·D/100⌋`; S7-G1 tests `p = 15` and `20`. |
| 6 | HIGH | `as_of_dsl` in `dsl.py` would need `catalog_store`, breaking guard 3. | `as_of_dsl(…, as_of_fn, …)` delegates to `feature_pipeline.as_of_dag` (already in `CAUSAL_MODULES`); `dsl.py` stays lake-free (C3, Compiler, S7-G9). |
| 7 | HIGH | `entry`/`exit` in the 3-param cap blocks 2-op ASTs. | Cap counts AST params only; thresholds from a per-type default/grid table at zero cost, inside `candidate_hash` (Complexity caps, S7-G5). |
| 8 | HIGH | Rooted similarity rejects unrelated series sharing a wrapper chain. | Leaf-grounded match `G(a, b)` over all node pairs; worked examples; S7-G8 cases. |
| 9 | HIGH | `pct_rank` in `[0, 100]` cannot go long under `threshold_band`. | `scale="signed"`, `±0.2…±0.8` in `CONSTS`, `polarity ∈ {mean_revert, momentum}`, `entry > exit ≥ 0` (C4, Compiler, S7-G9). |
| 10 | HIGH | `daily_reduce` lacks completeness rules. | `daily_align` reduce rules: `sum` 100%, `mean` ≥ 80%, `last` inside the day, zero ⇒ null, `sum` refused on event series (S7-G6). |
| 11 | HIGH | Separation guard missing; `onc.py` vs `neff.py`; `K` unpinned. | `test_transform_separation.py` in Touched (C8); `validation/neff.py` + `denoise_and_onc_from_corr` (C11); `K = 0` and budget arithmetic in (c); S7-G13. |
| 12 | MEDIUM | `zone_plan.py` read mode; git not banned. | `READ_ONLY` attach, no writer lock, `LakeBusy` exit; guard check 2 adds F9's subprocess/git detector (C12, S7-G1, S7-G10). |
| r2-1 | HIGH | Validator r2: a single `as_of(H_1)` read reused as the prescreen panel leaks late-Zone-1 revisions backward; the carry rule mixed one-cutoff and per-day semantics. | Carry defined inside one `as_of(t0)` frame (same-vintage, causal for `t0` only); new `panel_dag` diagonal evaluator (reference per instant, epoch fast path with lagged-release boundaries, fast ≡ reference); prescreen and the Step 5 `dsl` signal use it; S7-G9 and S7-G13 planted-revision assertions. |
| r2-2 | MEDIUM | `LEAF_CALENDARS` missed `stablecoins`, `onchain`, `universe`; misclassified `perp:*:*:1d:*`; `DTWEXBGS` under-capped. | Table covers all 8 Step 1 families: `daily_native` for `ohlcv`/`perp`/`stablecoins`/`onchain` `1d`, `universe:*` excluded, FRED list explicit with `DTWEXBGS` weekly (S7-G6). |
| r2-3 | MEDIUM | `--shared-seal` failed the 20%-of-`D` check; `z3_percent` unspecified. | Shared-seal minimums `z1_days ≥ 365`, `z2_days ≥ 180`; `--z3` refused; `z3_percent` = actual share, `shared_seal = 1`; S7-G1 case with `z3_days / D > 0.20` (0.30 until 24-12-26, which the example itself does not reach). |

---

## Addendum MF-7a: momentum leaves (approved with D-41, validated with the MF spec r1.2)

Source: MF spec (`momentum-factor_14-12-26/momentum-factor_SPEC_14-12-26.md`, r1.2) section 11. Status: approved.
The existing prefixes already cover `ohlcv:*:*:1d:*` (`daily_native`) and `ohlcv/perp:*:*:{15m,1h,4h}:*`
(`exchange_24x7`). `LEAF_CALENDARS` gains only `funding:*:*:1h:*` and `funding:*:*:8h:*` under `exchange_24x7`
sub-daily (expected 24 and 3 per day; `how ∈ {sum, mean, last}` with the existing coverage rules, so a daily funding
`sum` needs every period and is null otherwise). No cross-sectional DSL operator is added (a later Step 7 revision
would have to re-price the complexity caps). Gate: MF spec AC-MF-37.

## Note: Step 8A (15-12-26)

`step-08a-research-agent-spec.md` (r1.3.1, D-46 approved 18-12-26) needs: `n_inspect_runs` in `N_eff_z1` (like prescreen
runs), one non-TTY `zone1` caller (`api/research_agent/cycle.py`, `dsl_eval` and `zone1_inspect` only), a placebo-ledger
exception for the worker, a Zone-2 budget per plan in `zone_plan.py validate`, and OI in `LEAF_CALENDARS` for two
agent families. All tagged `[STEP-7 SYNC]` there.

r1.2 (16-12-26, owner review) adds: a once-per-plan target-blind `zone1_profile` worker job (0 `N_eff`; counted
inspections are only target-touching or pairwise recipes); the Zone-2 budget `M` is bounded 1 to 25; the strategist
answers in a flat node list that Step 7's own parser and compiler validate (operator enum `[STEP-7 SYNC]`);
`pairs_cointegration` exists only in owner-defined 2-leg campaigns, since `compile_backtest` takes legs from the
campaign.

r1.3 (18-12-26, owner audit) adds: `zone_plan.py validate` runs a pre-committed **round** of up to 4 candidates whose
results stay hidden until the round ends (keeps Bonferroni valid against adaptive choice); check 4's agent caller may
enqueue `zone1_profile` too; confirm a later plan cannot validate on Zone-2 days an earlier plan used. The
return-correlation mark in Step 8A, not this step's AST similarity gate, is what catches algebraic rewrites.

## Post-merge sync log (22-12-26, main 40987387)

Re-read after the Narrative and Pair Trading sections were merged. Where this log and an older sync log differ, this one
wins.

| Item | On main | Effect |
|---|---|---|
| Narrative and Pair Trading factors | No lake domain holds them | S7-01 closed: lake domains only in the first release |
| `LEAF_CALENDARS` | MF-1a series are 1h, 4h and 1d exchange series | They follow the exchange-series rule once MF-1b registers them |

Every `[SPIKE]`, `[PLAN VERIFY]` and `[STEP-n SYNC]` marker left in this spec is a check that the PLAN of this step runs
itself (step zero), against pinned versions or the merged code of an earlier step. If one fails, the fallback in the text
applies; where the text names none, the PLAN takes the stricter option and records it. None is a question for the owner.

## Step V (approved 23-12-26): what changes in this spec

Step V (`step-V-direction-model-spec.md`, r3.1, final) builds on this step. Where this section and older text differ, this section wins. No PLAN and no build
follows from it without the owner's go.

| Point | Change |
|---|---|
| Screener per lane (phase V-3) | A run may name a `lane`. Then its horizons are: fast 1 day; ltf 1 and 7 days; mtf 7 days; cycle and htf none. A horizon `h` is judged only when `Zone-1 days / h ≥ 100`. The later range (`log(high / low)`) is a second target beside the later return. A run without a lane works as in (c). |
| One correction over the whole run | Only rank correlation can name an association. Each value is divided by its own standard error (Bartlett, 100 lags). The largest absolute value over all inputs, horizons and both targets is compared with the same largest value under **all** circular shifts that Zone 1 allows, one shift for all inputs together, at 5 %. This replaces the 200 shifts per feature of (c) step 2 for these runs. |
| Words | `association found in Zone 1`, `no association found`, `not testable`. Distance correlation and mutual information are shown as numbers beside the level that 95 % of unrelated inputs stay under, and get no word. There is no combined score and no ranking. |
| Calendar class | `release_business_daily` also covers the new FRED ids. Phase V-1 comes before this step and builds the same rule in `direction_sources`; one test checks that both give the same values. |
| DSL | It gets **no** market state and nothing from campaign T. That campaign reads days which this step seals. `if_regime` stays, learned inside Zone 1 alone. |
| Gate | V-G10 of the Step V spec: 300 runs with 50 unrelated inputs name something in at most 8 % of runs, and a planted link of 0.15 at 1 day is found in at least 75 %. |
