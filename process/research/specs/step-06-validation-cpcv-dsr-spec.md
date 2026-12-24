---
name: research:step-06-validation-cpcv-dsr-spec
description: "Step 6 SPEC of the quant-platform roadmap: immutable append-only trial ledger in experiments.sqlite3 (returns logged before metrics), job polling and cancellation through mysite-research-worker, signal diagnostics (Rank IC/ICIR, conditional forward returns with Newey-West HAC and block-bootstrap CIs, triple-barrier labels, regime-stratified attribution), the anti-overfitting gate (purged and embargoed CPCV, anchored walk-forward, denoised ONC N_eff, DSR, PBO via CSCV, Low-N Prior Warning), the /backtest router and page, and the Step 6 hard exit gate."
keywords: step 6, validation, trial ledger, experiments.sqlite3, file drawer, float32 returns, rank ic, icir, newey-west, hac, block bootstrap, triple barrier, regime attribution, cpcv, purge, embargo, walk-forward, onc, n_eff, denoise, dsr, psr, pbo, cscv, low-n prior warning, backtest router, backtest page, freshness strip, chart status
date: 09-12-26
revision: r2.2 (09-12-26) — validator r2.1 patches (1 HIGH, 2 MEDIUM): lane-based campaign embargo, sequential schema migrations, ONC degenerate-cluster rules and campaign cutoff check. r2.1: synced to Step 1 r5 (addendum A2, M7 lake gate) and Step 2 r2 (3cad22b). r2: owner review r1 (4 CRITICAL, 6 HIGH, 3 MEDIUM) patched; O1 confirmed, O2 = drop skfolio; see "Review log"
status: VALIDATED-DRAFT, locked at r2.2 (SYNCED to main 40987387, 22-12-26). No PLAN, no code. Depends on Steps 1, 2 (schema v2) and 5 and on D-40 (approved 21-12-26).
---

# Step 6: Validation, trial ledger and `/backtest`

**STATUS: VALIDATED-DRAFT (SYNCED to main 40987387, 22-12-26)** — owner review r1 PASS WITH PATCHES, all 13 patches applied in
r2; validator r2.1 patches applied in r2.2 (locked). Narrative and Pair Trading facts are synced to main 40987387 (22-12-26); `[STEP-1 SYNC]`,
`[STEP-2 SYNC]`, `[STEP-4 SYNC]` and `[STEP-5 SYNC]` against those steps' merged code, all before PLAN.

## Summary

Step 6 turns Step 5's replay engine into an honest validation workbench. (a) Every run that reads market data becomes
one **immutable, hash-chained trial row** in `experiments.sqlite3`, including its compressed Float32 daily return
vector, committed **before** any metric is visible, so failed, cancelled and unflattering runs are all counted. (b) Each
campaign gets signal diagnostics: Spearman Rank IC/ICIR and conditional forward returns over 1/3/7/14/30/90 days with
Newey-West HAC and stationary/circular block-bootstrap CIs, triple-barrier labels checked intrabar, and attribution
across three regime axes. (c) An anti-overfitting gate combines purged and embargoed CPCV, anchored walk-forward,
denoised-correlation ONC for `N_eff`, the Deflated Sharpe Ratio (a confidence gate, never an objective) and PBO via
CSCV, with a mandatory Low-N Prior Warning for 1y/1q sweeps. (d) A `/backtest` router (`PAGE_ROUTER_CONTRACTS`
compliant) and page reuse `DirectionConfigEditor`, mount `<FreshnessStrip />` and `<ChartStatus />`, and need **no**
label allowance. Heavy computation stays in `mysite-research-worker`; `mysite-api` only validates, enqueues, polls,
cancels and reads.

## Source hierarchy and conflicts resolved

Order: (1) `main` @ `916f1a5`; (2) `decisions.md`, `north-star.md`, `architecture.md`, `api/tests/tooling_guards/`,
`web/lib/__tests__/freshness-coverage-guard.test.ts`; (3) `governance-d39-d42-draft.md`, the Step 1 spec, the Step 5
spec (r3, branch `claude/quant-step5-backtest-spec`), and for schema and dependency precedents the Step 2 spec (r1,
branch `claude/quant-step2-catalog-spec`); (4) roadmap §2.2, §2.3, §5.3, §8.3 only.

| # | Lower source says | Higher source says | Spec follows |
|---|---|---|---|
| C1 | Ledger at `<SCREENER_DATA_ROOT>/experiments/trials.sqlite3` (§5.3). | Request and Step 1: extend `experiments.sqlite3` (`<SCREENER_DATA_ROOT>/state/research/`, WAL, its own `SQLITE_CONNECT_ALLOWLIST` entry). | New tables in `experiments.sqlite3`; no new database file. `experiments_queue.py` (D-39's named `SQLITE_CONNECT_ALLOWLIST` entry, added by Step 1) stays the **sole opener**; `trial_ledger.py` never calls `sqlite3.connect` (AST guard). The allowlist is unchanged. |
| C2 | Macro liquidity state: tightening `< 45`, neutral 45–55, expanding `> 55` (§2.2). | `/regime` composite on `main` is the **mean of expanding z-scores** (`liquidity_composite.py:93-103`), not a 0–100 score. | Thresholds in z units: `< −0.5` / `[−0.5, 0.5]` / `> 0.5` (owner-confirmed O1, 09-12-26), recorded per report. |
| C3 | `/regime` composite as a mask. | `build_reduced_composite` reads latest-vintage FRED and caches directly (`mutable_warning` per Step 1). | Masks are rebuilt from lake reads (ALFRED, snapshots) with the composite's own pure helpers; parity-tested (H11). Components without causal history are absent, never zero (the composite's own rule). |
| C4 | skfolio provides `deflated_sharpe_ratio` and CPCV (§2.4, §8.3). | skfolio docs: `CombinatorialPurgedCV(n_folds, n_test_folds, purged_size, embargo_size)` uses one uniform purge size; no DSR function is documented. purgedcv 1.0.6 (MIT, Python ≥ 3.11) takes per-observation `prediction_times` / `evaluation_times`. | **purgedcv** supplies the splitters (CPCV, walk-forward, CSCV). **skfolio is not adopted** (O2): its solver stack is heavy for one helper. Marchenko–Pastur denoising, ONC (`scipy.cluster.vq.kmeans2` + NumPy silhouette), PSR/DSR and PBO are short in-house NumPy/SciPy code with golden tests. Our code never imports scikit-learn; it is present in the worker only, through `purgedcv`. |
| C5 | Romano–Wolf stepdown fed by `N_eff` (§5.3). | Request scope for Step 6. | Deferred (non-goal); the ledger stores what it needs. |
| C6 | Directional labels allowed on `/backtest` (D-40). | `test_perp_label_scope.py` scans `web/app/`, `web/components/`, `web/lib/`, `api/routers/`, `api/models/`, `api/analytics/`, `api/data/`. | Step 6 uses the editor's own vocabulary (positive / neutral / negative, long / short, maker / taker) and takes **no** allowance; the guard's lists stay unchanged. |
| C7 | Quant Mode `T` shortcut. | No site-wide Quant Mode or global shortcut registry exists on `main`. Sync 14-12-26: PT-UI-1 merged to `main` 14-12-26 (PR #295, review fixes PR #296), so `/pair-trading` has a section-scoped Quant Mode and a keymap registry (`web/lib/pair-trading/keymap.ts`: `g s`, `g p`, `g t`, `x`, `q`, `?`, Ctrl/Cmd+K, `l` and `s` on a focused coin row; later `1` to `4`, `j`, `e`, `/`). `T` is free there, and Step 4 lifts that registry site-wide (governance D-40, Pair Trading sync note). | `T` is wired only through Step 4's registry when merged `[STEP-4 SYNC]`; otherwise Step 6 ships no global shortcut. |
| C8 | Step 1 matrix: `mysite-api` HTTP routes open `experiments.sqlite3` "none". | Request (d): the page polls and cancels jobs. | Amendment `[STEP-1 SYNC]` (same shape as Step 2's A2): through `experiments_queue.py` only, `mysite-api` may insert and read jobs, set `cancel_requested_utc`, **append `campaigns` rows**, and read `trials` / `validation_reports`. It **never** writes `trials` or `validation_reports` (worker only). It also reads lake **metadata** (`series_registry`, newest committed `run_seq`) for spec validation, never observations `[STEP-2 SYNC]`. |
| C9 | Step 5: "no parameter grid or sweep API (needs the Step 6 trial ledger)". | — | Step 6 adds a bounded sweep (≤ 50 variants per request), every variant one trial. |
| C10 | Schema version `1 → 2` for the ledger. | Step 2 r2 (3cad22b) takes `experiments.sqlite3` `1 → 2`, additive: a `job_files` metadata table, blobs as files under `state/research/job_blobs/`. | Step 6 migrates `2 → 3`, additive; numbering confirmed against Step 2 r2, re-checked on merge `[STEP-2 SYNC]`. |
| C11 | `scipy` must not load in `mysite-api`. | `main` locks `statsmodels>=0.14` (which needs SciPy), imported by `api/analytics/cointegration/`. | The import ban covers only the research packages (H13); SciPy stays allowed. |

## Facts on `main` that shape Step 6

| # | Fact | Consequence |
|---|---|---|
| F1 | `DirectionConfigEditor({snapshot, busy, onSave, onCancel})`; copy says "Save model configuration" and "Saving creates an immutable version"; ≤ 32 inputs; client-side checks lower < upper and one source per lane (`DirectionConfigEditor.tsx`). | Reused with two optional props (copy and submit label). Live rendering byte-identical by default. |
| F2 | `PAGE_ROUTER_CONTRACTS` maps each page router to registered domains and `health_files` that must mention `ChartHealth`/`chart_health`; unregistered routers fail (`test_freshness_coverage_guards.py:45-63, 180-206`). | `backtest.py` registered with domain `research_lake` (Step 1) and `models/backtest.py`. |
| F3 | Every `web/app/**/page.tsx` must mount `<FreshnessStrip` (directly, via layout or an imported `@/components` file); every listed and discovered `*Chart.tsx` must contain `<ChartStatus` (`freshness-coverage-guard.test.ts`). | `/backtest` page and every chart component comply; chart files named `*Chart.tsx`. |
| F4 | `test_approval_store_guard.py`: approval records never in the repo, folder git-ignored, gate modules stdlib-only and network-free (AST). | Same pattern for the ledger: no ledger file in the repo, `trial_ledger.py` stdlib-only and never opens a connection itself. |
| F5 | `perp/volatility.py`: `rv10` = stdev(ddof=1) of 10 daily log returns × √365; `vol_ratio_10_30 = rv10/rv30`; `closed_bars` / `derive` are pure. | Reused for barrier width and the volatility axis. |
| F6 | `liquidity_composite.py`: weights net_liquidity 30, dollar 15, stables 25, btc_dom 10; expanding z (min 5); availability floor 0.60 of 80. | Reused constants and helpers for the macro axis (C3). |
| F7 | `direction.py` routes reject with 409 on conflicts; mutation routes require JSON (`_json` dependency). | `/api/backtest` POSTs use the same `_json` pattern; spec rejections are 400 (Step 5 (c)). |

## Dependencies

Step 1: `experiments.sqlite3` + `experiments_queue.py` + `research_worker` + lake `as_of` `[STEP-1 SYNC]`. Step 5:
`BacktestSpec`, `spec.validate()` error codes, the run's daily equity, lane results per `t_k`, fills, `run_digest`
`[STEP-5 SYNC]`. Step 2 r2: `experiments.sqlite3` schema v2 (`job_files`) and its amendment A2; Step 1 r5 addendum A2 (M7 lake gate) `[STEP-2 SYNC]`. D-40 approved. One new Python
dependency, pinned in `uv.lock`: `purgedcv` (MIT; it pulls scikit-learn and what that needs, such as `joblib` and `threadpoolctl`; recorded by H20), imported
**only** in the worker. SciPy and NumPy are already locked.

---

## (a) Immutable trial ledger and job control

### Tables (added to `experiments.sqlite3`, `user_version` 2 → 3 `[STEP-2 SYNC]`)

- **Schema ownership:** `experiments_queue.ensure_schema(conn)` runs on first open in **either** process
  (`mysite-api` or the worker) and applies **sequential, idempotent forward migrations** `0 → 1` (Step 1),
  `1 → 2` (Step 2), `2 → 3` (Step 6). Each step runs in its own `BEGIN IMMEDIATE`, re-reads `user_version`
  inside the transaction, applies only the step that matches it and sets the next version; so two processes racing
  never apply a step twice. `3` ⇒ nothing. Only an unknown or future version (`< 0` or `> 3`, e.g. `4`) raises
  `SchemaVersionError`; the file is preserved and the page state is `unavailable`. So `GET /api/backtest` works
  even if the worker has never started. The `2 → 3` step also widens Step 1's `jobs.status` set
  `{queued, claimed, done, failed, cancelled}` (and Step 2's `pending_input`, which stays) with `interrupted` `[STEP-1/2 SYNC]`.
- `campaigns(seq PK, campaign_id UNIQUE, created_utc, name, hypothesis, instrument, kind, cadence, period_start,
  period_end, ingest_cutoff, prev_digest, digest UNIQUE)`. `hypothesis` (1–2,000 chars) is **required**: a
  pre-registered statement written before any trial. Trials must match the campaign's instrument, kind, cadence,
  period and cutoff (else 409 `campaign-mismatch`). Appended by `mysite-api` (C8).
- `trials(seq PK, trial_id UNIQUE, campaign_id, job_id UNIQUE, sweep_id NULL, initiator ∈ {human, llm_agent, pysr},
  spec_json, spec_hash, ast_canonical NULL, run_digest, data_snapshot_id, code_commit, zone, started_utc,
  recorded_utc, status ∈ {completed, failed, cancelled, interrupted}, error_code, ruined, ruined_day, n_bars,
  raw_sharpe, skew, kurtosis, rank_ic, max_dd, turnover_ann, returns_codec, returns_start_day, returns_len,
  returns_blob, returns_sha256, prev_digest, digest UNIQUE)`. `UNIQUE(job_id)` makes jobs and trials 1:1. Step 6 writes
  only `initiator = 'human'`, `zone = 'research'`, `ast_canonical = NULL` (the other values belong to Steps 7–8).
  `data_snapshot_id = ingest_cutoff`. Statistics are **single-trial raw** values: daily Sharpe, skew, raw kurtosis,
  Rank IC of the signal lane, max drawdown, annualised turnover. Written by the worker only.
- `validation_reports(seq PK, report_id UNIQUE, campaign_id, trial_ids_json, n_raw, n_unknown, n_excluded, n_eff,
  common_start_day, common_days, onc_json, method_json, results_json, low_n_warning, created_utc, prev_digest,
  digest UNIQUE)`. Campaign-level DSR, PBO, CPCV and walk-forward results are **derived** and change as the campaign
  grows, so each validation run appends a new report; reports are never rewritten. Written by the worker only.
- **Connections:** `experiments_queue.py` is the only module that calls `sqlite3.connect` on this file (D-39 entry).
  `trial_ledger.py` exposes pure functions that take an open connection or a transaction context from
  `experiments_queue` (`append_campaign(tx, …)`, `append_trial(tx, …)`, `append_report(tx, …)`, readers, `verify(conn)`,
  codecs). It imports only the standard library (`sqlite3` for exception types only, `zlib`, `hashlib`, `json`,
  `array`); an AST guard rejects any `connect` call in it.
- **Immutability:** per table `BEFORE UPDATE` and `BEFORE DELETE` triggers `RAISE(ABORT, 'append-only ledger')`;
  `digest = sha256(canonical(row without digest))`; `prev_digest` chains per table (`'empty'` first), the scheme of
  `direction_store.py`. `verify()` re-walks every chain on worker start and before each report
  (`LedgerIntegrityError` stops all ledger writes, preserves the file and turns the page state `unavailable`).
- **Return vector:** daily UTC log returns of the Step 5 headline cell (taker × 1), `float32` little-endian, `zlib`
  level 9, `returns_codec = 'zlib+f32le/v1'`, `returns_sha256` of the raw bytes, contiguous from `returns_start_day`
  (the run's effective start) to `period_end`. NaN and ±inf are rejected. A **ruined** run (Step 5: equity `≤ 0`)
  records `ruined = 1`, `ruined_day`, and `0.0` for every day after ruin through `period_end` (a flat account earns
  nothing), so a ruined trial never shortens the campaign's common window.
- **Duplicate policy:** within one campaign, a new job whose `spec_hash` equals a `completed` trial's is rejected with
  409 `duplicate-trial`. A re-run is allowed when every earlier trial with that hash is `failed`, `cancelled` or
  `interrupted`; each attempt stays a trial. A sweep grid containing duplicate points is rejected with 400
  `duplicate-grid-point`.

### File-drawer rule (ordering is the contract)

1. `spec.validate()` (Step 5 (c)) runs in `mysite-api` before enqueue, using lake metadata only (d). A 400 rejection
   reads no observations and is **not** a trial.
2. The worker claims a job and commits `jobs.data_read_utc` **before** its first `as_of` call.
3. After the replay it inserts the `trials` row (status `completed`, returns, raw stats) and commits.
4. Only then does it write `jobs.result_json`. The API serves metrics only for jobs whose `trials` row exists, joined
   on the unique `job_id`.
5. A job with `data_read_utc` set **is never re-claimed or retried**. If it fails or is cancelled, the worker writes
   its trial (status `failed` / `cancelled`, no returns, `error_code`) and the terminal job status in one
   `BEGIN IMMEDIATE`. If its lease expires (worker killed), the lease sweep in `experiments_queue.py` sets job status
   `interrupted` and inserts the single `interrupted` trial in one `BEGIN IMMEDIATE`. Step 1's 3-attempt retry
   applies only to jobs with `data_read_utc IS NULL` `[STEP-1 SYNC]`. `validation_run` jobs read only the ledger, so
   they keep Step 1's retry rule and never create trials.
6. Trials without returns count in `n_unknown`; each adds **1** to `N_eff` (conservative: an unseen outcome is
   treated as an independent trial).

### Jobs, polling and cancellation

- Worker job kinds: `backtest_run` (Step 5, one trial) and `validation_run` (one report). A sweep is **not** a job
  kind: `experiments_queue.enqueue_sweep()` expands ≤ 50 grid points atomically, in one `BEGIN IMMEDIATE`, into
  ≤ 50 `backtest_run` jobs sharing a `sweep_id`.
- `experiments_queue` gains `cancel_requested_utc`, `data_read_utc`, `sweep_id` and `phase` columns
  (`queued → reading → replay → ledger → diagnostics → done`) in the same `2 → 3` migration `[STEP-1 SYNC]`.
  Cancellation is cooperative: the worker checks between phases and at least every 2 s inside the replay loop, then
  applies rule 5. A queued job cancelled before claim ends `cancelled` with no trial.
- **Worker availability:** `POST /api/backtest/jobs` and `/validate` return **503 `worker-offline`** and enqueue
  nothing when `mysite_research_worker` is turned off or its `worker_heartbeat.beat_utc` is older than 60 s; `detail`
  is `research_worker_off` or `research_worker_offline`, the same reasons Step 2 r2 uses.
- Polling: `GET /api/backtest/jobs/{id}` (client interval 2 s, backing off to 10 s, stopping on a terminal status).
  No websockets. The API decodes return vectors with `array('f')`.

---

## (b) Signal diagnostics and triple-barrier labels

All diagnostics run in the worker on Step 5 outputs. Observation unit: each decision instant `t_k` whose
`signal_lane` status is `confirmed`. Forward returns are realized outcomes (Step 5 d0) measured from the entry
reference `f_k` (Step 5 R5: `f_k > t_k`): `R_h(k) = ln(open(f_k + h days) / open(f_k))` on the Hyperliquid 1h bars.
**Entry reference:** `f_k = h₀`, the first fill bar, in both `next_open` and `twap` modes (`P = open(h₀)`, the same
reference price Step 5 uses for the first slice); realized VWAP is not used. **Gaps:** `R_h(k)` is excluded (counted
as `missing-forward-bar`, never forward-filled) when the bar at `f_k + h` is absent or later than `period_end`. An
assertion refuses any window that starts before `f_k` (`LookaheadError`).

### Rank IC, ICIR and conditional distributions

- **Rank IC** (per horizon `h ∈ {1, 3, 7, 14, 30, 90}` days) = Spearman ρ between the continuous lane balance and
  `R_h` (equal to `scipy.stats.spearmanr`, average ranks for ties). **ICIR** = mean / std(ddof = 1) of monthly ICs
  (calendar months with ≥ 15 observations; fewer than 6 such months ⇒ `insufficient`).
- **Conditional distributions** per discrete reading `{−1, 0, +1}`: n, mean, median, IQR, p5, p95, and
  `share_positive` (share of `R_h > 0`) for every reading. **Directional hit rate** exists only for `±1`: share of
  `R_h > 0` for `+1`, `< 0` for `−1`. **Payoff ratio** (mean gain / |mean loss|, in position terms, `±1` only) is
  `null` when there are no losing observations. Buckets with `n < 30` are flagged `insufficient`, not hidden.
- **Overlap-robust CIs** (95 %): Newey-West HAC standard error of the mean, Bartlett kernel, lag
  `L = max(h − 1, ⌊4 (T/100)^{2/9}⌋)`; and a stationary bootstrap (Politis–Romano) for means and medians, plus a
  circular block bootstrap for the IC (pairs resampled together). Expected / fixed block length `b = max(h, ⌈T^{1/3}⌉)`,
  2,000 resamples, percentile intervals, seed = `int(run_digest[:8], 16)`. Both implemented in NumPy (no new
  dependency).

### Triple-barrier labels (López de Prado)

- At each entry (target changes from 0 to non-zero, or flips sign) with entry reference `f_k = h₀` and
  `P = open(h₀)`: daily vol `σ_d = rv10(t_k) / √365` from completed daily bars `≤ t_k` (or, if the spec says so, EWMA
  vol of daily log returns, `span = 20`, same completeness rule). Price levels: `U = P · exp(+u · σ_d · √H)`,
  `D = P · exp(−d · σ_d · √H)`; vertical barrier `f_k + H` days. Defaults `u = d = 2.0`, `H = 10`. `σ_d` unavailable ⇒
  label `unavailable`.
- Scan the 1h bars **from the entry bar `[f_k, f_k + 1h)` inclusive** up to the vertical barrier. Mapping by side:

  | Side | `high ≥ U` first | `low ≤ D` first | both in one bar | vertical first |
  |---|---|---|---|---|
  | long | `+1` (profit-take) | `−1` (stop) | `−1`, flagged `ambiguous` | `0` |
  | short | `−1` (stop) | `+1` (profit-take) | `−1`, flagged `ambiguous` | `0` |

  A missing 1h bar before the label resolves, or a vertical barrier beyond `period_end`, ⇒ `unavailable` (no
  bridging). The resolving bar's end is the label's `exit_ts`.
- Output per trial: label counts (incl. `ambiguous`, `unavailable`), mean holding time, and the label distribution
  by reading and by regime.

### Regime-stratified attribution (3 axes, as known at `t_k`)

| Axis | Definition (all from completed bars / observations with knowledge `≤ t_k`) | Buckets |
|---|---|---|
| Volatility | `vol_ratio_10_30` (F5) | calm `< 0.85`; normal `0.85 ≤ x ≤ 1.25`; shock `> 1.25` |
| Macro liquidity | composite rebuilt from lake reads (C2, C3), two variants below | tightening `< −0.5`; neutral `[−0.5, 0.5]`; expanding `> 0.5` (O1) |
| Trend | last completed BTC daily close vs SMA of the last 200 completed closes | above (`≥`); below (`<`) |

**Macro liquidity variants.** Before the lake goes live only the ALFRED components (net liquidity 30, dollar 15) have
causal history: DefiLlama stablecoin supply is forward-only from Step 1's snapshot go-live, and BTC dominance has at
most forward-only LiqTide snapshots, no deep causal source. `45 / 80 = 0.5625` is below the composite's 0.60 floor, so
the `reduced` composite would be `unavailable` on every pre-lake day. Step 6 therefore reports two **separate**
variants, never pooled:
- `alfred2`: mean of the two ALFRED expanding z-scores (same helpers, `ZSCORE_MIN_PERIODS = 5`), available when both
  are present; badged `alfred-only-pre-lake`;
- `reduced`: the `main` composite rule (weights 30/15/25/10, floor 0.60), available only once enough lake components
  exist.

Each day is bucketed per variant where that variant is available; otherwise `unavailable`.

Every axis also has `unavailable`. The report gives one-dimensional marginals per axis and macro variant (not the
joint product, to keep `n` usable): n, mean daily return, daily Sharpe, directional hit rate, Rank IC (1d and 7d),
bootstrap CIs; `n < 30` ⇒ `insufficient`. Masks pass the Step 5 decision canary (H11).

---

## (c) Anti-overfitting validation gate

The validation unit is a **campaign** with `N_raw ≥ 1` trials.

### Common window

All `completed` trials share the campaign's period and cutoff, but their effective starts can differ (inputs with
later causal history). Common window = `[max(returns_start_day), period_end]`, `T` = its day count; ruined trials are
zero-padded (a), so they never shorten it. A trial whose own start is later than the earliest start by more than 25 %
of the campaign period is excluded from ONC / CPCV / PBO (`n_excluded`, listed) and, conservatively, adds **1** to
`N_eff`. Each report records `common_start_day` and `common_days`.

### Purged and embargoed CPCV, anchored walk-forward

Two separate splitter uses, never mixed:

1. **Campaign strategy returns** (the gate). Observation = one UTC day in the common window; for every trial the
   same envelope: `prediction_time` = day start, `evaluation_time` = end of the next day (a position decided on day
   `d` is held until the next decision's fill). Embargo, in days, after every test group:
   `E = max(⌈0.01 · T⌉, E_lane)`, where `E_lane` follows the persistence of the **traded** `signal_lane` (the lane
   whose status drives the position): `ltf` (and Perp-instrument campaigns) `1d` ⇒ 7; `mtf` `1w` ⇒ 14; `htf` `1m` ⇒
   31; `cycle` ⇒ 31 (capped; such campaigns are `not-applicable-low-n` anyway). If trials in one campaign trade
   different lanes, the largest `E_lane` applies. Slow `1q` / `1y` inputs do **not** set the embargo: they are
   governed by `low_n_warning` and `cycle_prior_note`, so a config that keeps a fixed `01 Cycle` input enabled still
   runs the default `CPCV(10,2)`. If `E` exceeds half of one group's length, the preset is refused
   (`insufficient-history`).
   Splitter: `purgedcv.CombinatorialPurgedCV(n_splits = N, n_test_groups = k, prediction_times, evaluation_times)`
   with the embargo applied `[SPIKE: whether purgedcv 1.0.6's CPCV takes an embargo argument; otherwise a post-filter
   in validation/splits.py, asserted by H4]`.
2. **Per-trial label diagnostics** (fold stability of IC and triple-barrier hit rates; informative, not part of the
   gate). Observation = one labelled entry; `prediction_time = t_k`, `evaluation_time = exit_ts` (triple barrier) or
   `f_k + h` (forward returns); embargo `max(H or h, ⌈0.01 · T⌉)` days. Run per trial, never pooled across trials.

- Presets (`C(N, k)` splits / `C(N−1, k−1)` paths): `CPCV(6,2)` 15 / 5 "fast preview"; `CPCV(8,2)` 28 / 7 for
  campaigns whose signal lane is `mtf`; `CPCV(10,2)` 45 / 9, the **default** for `ltf` and Perp-instrument campaigns;
  `CPCV(10,3)` 120 / 36 "deep", for 4h / 1h decision cadences (Step 5 decides daily, so it is available as an
  explicit option there). A preset with fewer than 20 observations per group is refused (`insufficient-history`).
- Selection inside each split (the only "training"): among the campaign's included trials, pick the one with the
  highest **train-fold daily Sharpe** after purge and embargo; its test-group returns fill the paths. With one
  included trial the report shows that config's path distribution, flagged `single-config` (no selection effect
  measured).
- Output: the `C(N−1, k−1)` OOS paths, their Sharpe distribution (median, p5, p95), the share of paths with
  Sharpe `≤ 0`.
- **Anchored walk-forward:** `purgedcv.WalkForwardSplit(window = 'expanding', n_splits = 6, prediction_times,
  evaluation_times)` on the same envelope, selection rule and embargo; one chronological OOS path and its Sharpe.
  Always reported next to CPCV.

### N_eff: denoised correlation + ONC

1. Included `completed` trials on the common window (`T ≥ 60`, else `insufficient`).
2. Correlation of standardised returns, denoised in NumPy by the Marchenko–Pastur constant-residual method (López de
   Prado): fit `σ²` of the MP distribution to the eigenvalues with `q = T / N`, replace every eigenvalue below
   `λ₊` by their mean, rebuild and rescale to unit diagonal (~35 lines, O2).
3. **Collapse rule (`K_onc = 1`):** if `N_completed ≥ 2` and the minimum off-diagonal denoised correlation is
   `≥ ρ_collapse = 0.5` (this also covers identical copies), then `K_onc = 1`. Calibration: H7's one-cluster case
   (`ρ_in = 0.7`) collapses; a case with any pair near `ρ_out = 0` never does.
4. Otherwise, if `N_completed ≤ 2`, `K_onc = N_completed`. Otherwise ONC (López de Prado): distance `√(½(1 − ρ))`;
   for `K = 2 … N − 1`, `scipy.cluster.vq.kmeans2` (`minit = '++'`, `missing = 'raise'`, 10 restarts with seeds
   `seed + r`) with silhouette scores in NumPy; quality `q = mean(s) / max(std(s), 1e-12)`; best `K`; recursive
   re-clustering of clusters whose quality is below the mean, as in the reference algorithm.
   **Degenerate cases:** a restart that raises `ClusterError` (empty cluster) or returns fewer than `K` distinct
   labels is skipped; a `K` with no valid restart is skipped; if every `K` is skipped, `K_onc = N_completed`
   (conservative) and the report records `onc_degenerate`. Silhouette uses the standard singleton rule: `s_i = 0`
   when `|cluster(i)| = 1`.
5. `N_eff = K_onc + n_unknown + n_excluded`, clamped to `1 ≤ N_eff ≤ N_raw`.

### Deflated Sharpe Ratio (confidence gate only)

With daily Sharpe `SR̂`, skew `γ₃`, raw kurtosis `γ₄` and `T` bars of the selected trial:

- `PSR(SR*) = Φ( (SR̂ − SR*) · √(T − 1) / √r )`, `r = 1 − γ₃ · SR̂ + (γ₄ − 1)/4 · SR̂²`.
  **Guards:** `T ≤ 1` or `r ≤ 1e-12` ⇒ `not-applicable` (never a number).
- `V` (variance of Sharpe estimates across independent trials): `V_clusters` = variance across clusters of each
  cluster's equal-weight return-series Sharpe when `K_onc ≥ 2`, undefined otherwise; null floor
  `V_null = 1 / (T − 1)`. **`V = max(V_clusters, V_null)`** whenever `N_eff > 1` (so `n_unknown` and `n_excluded`
  always deflate, even with one cluster).
- **The formula:** `SR₀ = √V · ( (1 − γ) · Φ⁻¹(1 − 1/N_eff) + γ · Φ⁻¹(1 − 1/(N_eff · e)) )`, `γ = 0.5772156649…`;
  `SR₀ = 0` when `N_eff = 1`.
- **What counts as `SR₀` (24-12-26)** is the larger of two values: the formula above, and the best daily Sharpe that the same trials reach on average without any edge. For the second one, take the daily
  returns of all completed trials over the campaign's common days, subtract each trial's own mean, draw the days again for all trials together (stationary bootstrap, mean block
  `⌈T^{1/3}⌉` days, `B = 400`, fixed seed), and average the highest daily Sharpe of each draw. With one completed trial there is nothing to choose from, so only the formula counts. The report
  shows both values and which one counted (`method_json`, `results_json`; no new column). This holds for every report of a Step 6 campaign, also one with a named candidate (momentum, 9.1), where the
  looks carried over from stage 1 count in the formula. Zone 2 and Zone 3 reports keep the formula with `N_eff_z1`: their days had no part in the choice.
  *Why:* `N_eff` counts groups of trials that move together. In a sweep on one coin nearly all variants do, so `N_eff` is about 2 for 42 to 64 variants and the formula's hurdle hardly rises, while the
  best of 42 to 64 is still picked. On made-up prices without any edge the formula alone let 9 to 17 % through instead of 5 %; with this rule 1 to 3 %.
- `DSR = PSR(SR₀)` for the campaign's selected trial (highest full-sample daily Sharpe; the trial the owner would
  naturally pick, which is exactly the one DSR deflates).
- **Never an objective:** no endpoint, sort, filter, sweep or selection rule takes DSR or PBO as input. CPCV selection
  uses train-fold Sharpe only. DSR cannot detect lookahead, survivorship or missing costs; the report says so.

### PBO via CSCV

The `T × N_included` return matrix on the common window (`N_included ≥ 2`, else `not-applicable`) is cut into `S`
equal contiguous blocks, `S = 16` by default, lowered to the largest even `S ≥ 4` with ≥ 20 days per block (else
`insufficient`). For each of the `C(S, S/2)` splits: the in-sample best trial by Sharpe; its out-of-sample relative
rank `ω = rank / (N + 1)`; `λ = ln(ω / (1 − ω))`. `PBO = share of splits with λ ≤ 0`. The splits come from
`purgedcv.CombinatoriallySymmetricCV` or an equivalent in-house generator, asserted equal (H8).

### Confidence gate and the Low-N Prior Warning

- `confidence_gate = clears` only if `DSR ≥ 0.95`, `PBO ≤ 0.25` (or one included trial with `single-config`), CPCV
  median path Sharpe `> 0` and walk-forward Sharpe `> 0`; `does-not-clear` otherwise; `not-applicable` when inputs are
  insufficient. The words are fixed copy and match no label pattern.
- **Low-N Prior Warning (mandatory):** `low_n_warning = true` and `confidence_gate = not-applicable-low-n` (it can
  never clear) when **either** (i) any trial's `signal_lane` is `cycle`, even with `N_raw = 1`; **or** (ii) two
  trials differ in any field that touches an input whose source period is `1y` or `1q` (its weight, suggestion
  thresholds, `higher_is_positive` or `contribute`), or in the boundary or Cycle influence of a lane containing such
  an input, or in any lane's Cycle influence. The report states the counts of non-overlapping years and quarters in
  the sample, and the page shows a non-dismissable banner. Empirical selection is reserved for `1w`, `1d`, intraday
  and Perp layers.
- **Cycle prior note (informational, non-blocking):** `cycle_prior_note = true` whenever any contributing input of
  any trial has source period `1y` or `1q`, with the same period counts.

---

## (d) `/backtest` router and page

### API (`api/routers/backtest.py`, `api/models/backtest.py`)

Registered in `PAGE_ROUTER_CONTRACTS` as `"backtest.py": {"domains": ("research_lake",), "health_files":
("models/backtest.py",)}`. Imports allowed: FastAPI, pydantic, `api.analytics.backtest.spec`,
`api.data.experiments_queue`, `api.data.trial_ledger`, `api.analytics.chart_health`, and **`api.data.catalog_store`
metadata helpers only**: `series_meta(series_ids)` (`series_registry` rows: class, interval, first knowledge) and
`latest_committed_run_seq()`, both `READ_ONLY`, one short-lived connection per call, opened only through the
`catalog_store` context manager that holds Step 1's **shared in-process lake gate** (r5 addendum A2, M7), exactly as
Step 2 r2's catalog router does. `LakeBusy` (gate exclusive for more than 5 s during maintenance) ⇒ `POST` routes
return **503 `lake-maintenance`** and enqueue nothing (no data read, so no trial). `GET` routes never touch the lake.
The worker is a separate process and is not gated by M7 `[STEP-1 SYNC]`. They let `spec.validate()` decide `mutable-series`, `series-not-in-lake`, `no-causal-history` and
`ingest-cutoff-required` synchronously. `backtest.py` never calls `catalog_store.as_of`, `latest`, or any writer (AST,
H13). Polars, the engine and validation modules and purgedcv are **never** loaded by `mysite-api` (H13); SciPy is
already loaded on `main` (C11) and stays allowed there, but `backtest.py` and `trial_ledger.py` do not import it.

| Method and path | Effect | Errors |
|---|---|---|
| `GET /api/backtest` | Page payload: worker heartbeat and toggle state, campaigns, recent jobs, `chart_health` (from lake and worker status; `unavailable` when the worker is turned off). | — |
| `POST /api/backtest/campaigns` | Validates `ingest_cutoff` now, through `catalog_store.latest_committed_run_seq()` under the M7 shared lake gate: the cutoff must be a committed `run_seq` ≤ the latest (the campaign freezes it for every trial). Then appends the campaign row (name, hypothesis, instrument, kind, cadence, period, cutoff) via `experiments_queue` (C8). `POST /jobs` still re-runs `spec.validate()` against the frozen cutoff. | 400 validation, `ingest-cutoff-required`, `ingest-cutoff-ahead`; 503 `lake-maintenance` (nothing appended) |
| `POST /api/backtest/jobs` | `spec.validate()` for the spec (or every grid point), then enqueue one `backtest_run` or an atomic sweep of ≤ 50 `backtest_run` jobs sharing a `sweep_id`. Returns job ids. | 400 `{code, detail}` (Step 5 codes, incl. `noncausal-transform`, `mutable-series`; `duplicate-grid-point`); 409 `campaign-mismatch`, `duplicate-trial`; 503 `worker-offline`, `lake-maintenance` |
| `GET /api/backtest/jobs/{id}` | Status, phase, progress; metrics only when the trial row exists. | 404 |
| `POST /api/backtest/jobs/{id}/cancel` | Sets `cancel_requested_utc`. | 404, 409 if terminal |
| `POST /api/backtest/campaigns/{id}/validate` | Enqueue `validation_run`. | 409 if a run is active; 503 `worker-offline` |
| `GET /api/backtest/campaigns/{id}/report` | Latest report plus the list of earlier report ids. | 404 |
| `GET /api/backtest/trials/{id}/returns` | Decoded daily returns for charts. | 404 |

POST routes use the existing `_json` content-type dependency pattern (F7). No route sorts or filters by DSR or PBO.
Nothing here writes to `direction/history.sqlite3` or calls `api.analytics.direction.mutate`.

### Page (`web/app/backtest/page.tsx`, `web/components/backtest/`)

- `BacktestWorkbench.tsx` mounts `<FreshnessStrip />` and reads the live `DirectionSnapshot` (existing
  `GET /api/direction`, read-only) for the catalogue. It reuses `DirectionConfigEditor` with new optional props
  `submitLabel` ("Run backtest") and `intro` (hypothetical-test copy). Defaults reproduce today's copy byte-for-byte,
  and `onSave` posts a job, never a live configuration.
- `CampaignPanel.tsx` (hypothesis required before the first run), `JobList.tsx` (poll, cancel),
  `ValidationReport.tsx`, `LowNWarning.tsx` (non-dismissable), `RegimeTable.tsx`, and charts `EquityPathsChart.tsx`
  (CPCV paths + walk-forward path), `ForwardReturnChart.tsx` (conditional distributions with CIs), `IcChart.tsx`
  (monthly IC), each mounting `<ChartStatus />`, plus `web/lib/api/backtest.ts` and `web/lib/types/backtest.ts`.
- Every result block is headed "Hypothetical backtest" with its ingest cutoff, code commit and spec hash (D-40).
  Readings show as positive / neutral / negative; costs as maker / taker; no LABEL_PATTERN word appears.
- `T` shortcut `[STEP-4 SYNC]`: registered through Quant Mode's shortcut registry, it opens `/backtest` prefilled with
  the current saved `DirectionConfig`. It is ignored inside inputs and does nothing on monitoring pages beyond
  navigation. Without Step 4 merged, no shortcut ships.
- One nav entry in `web/components/shell/AppNav.tsx`; `/backtest` added to `web/e2e/route-inventory.ts`.

---

## (e) Files, non-goals and the Hard Exit Gate

### Touched (Step 6)

New: `api/data/trial_ledger.py`; `api/analytics/backtest/validation/{__init__,diagnostics,barriers,regimes,splits,neff,dsr,pbo,report}.py`;
`api/routers/backtest.py`; `api/models/backtest.py`; `web/app/backtest/page.tsx`; `web/components/backtest/*`
(above); `web/lib/api/backtest.ts`; `web/lib/types/backtest.ts`; tests `api/tests/data/test_trial_ledger.py`,
`api/tests/analytics/backtest/validation/test_*.py`, `api/tests/routers/test_backtest_router.py`,
`api/tests/tooling_guards/test_trial_ledger_guard.py`, `web/components/backtest/__tests__/*`,
`web/e2e/backtest.spec.ts`.

Modified: `api/data/experiments_queue.py` (`ensure_schema` 2 → 3, columns, `enqueue_sweep`, cancel, the
no-retry-after-data-read lease sweep, campaign append) `[STEP-1 SYNC]` `[STEP-2 SYNC]`; `api/data/catalog_store.py`
(two read-only metadata helpers, if Step 1/2 do not already expose them) `[STEP-1 SYNC]`;
`api/scripts/research_worker.py` (job kind `validation_run`; `backtest_run` writes its trial) `[STEP-1 SYNC]`; `api/main.py` (include the
router); `api/tests/tooling_guards/test_freshness_coverage_guards.py` (one `PAGE_ROUTER_CONTRACTS` entry; `SQLITE_CONNECT_ALLOWLIST`
unchanged) `[STEP-1 SYNC]`; `api/tests/tooling_guards/test_perp_label_scope.py` (**tests only**: one planted-label negative case
under `web/app/backtest/`; `SOURCE_ROOTS`, `PERP_LABEL_ALLOWED`, `DIRECTION_LABEL_ALLOWED`, `LABEL_PATTERN`
unchanged); `web/lib/__tests__/freshness-coverage-guard.test.ts` (three chart files added to `CHART_COMPONENT_FILES`);
`web/components/direction/DirectionConfigEditor.tsx` (two optional props); `web/components/shell/AppNav.tsx`;
`web/e2e/route-inventory.ts`; `api/pyproject.toml` + `api/uv.lock` (`purgedcv` only).

### Strictly untouched

`api/analytics/direction.py`, `direction_sources.py`, `htf_*`, `api/analytics/regime/**` (imported, not edited),
`api/analytics/perp/**`, `api/analytics/pair_trading/**`, `api/analytics/narrative/**`, `api/data/direction_store.py`,
`api/data/perp/**`, `api/data/pair_trading/**`, `api/data/cache.py`, `catalog_store.py` apart from the two metadata
helpers, all Step 5 engine modules
except new imports of their outputs, `web/components/direction/DirectionWorkbench.tsx` and `DirectionDial.tsx`, every
other page, `deploy/**`, `.github/**`, every other tooling guard. `history.sqlite3` is never opened by Step 6 code.

### Step 6 non-goals

AI discovery, AST DSL and `ast_canonical` content, PySR, `llm_agent` / `pysr` initiators (Steps 7–8); the Zone-3
holdout vault, hash-chained promotion dossiers; Romano–Wolf stepdown; `/research` and `/workbench`; Quant Mode itself
(Step 4); any label allowance; promotion of a backtested config into the live direction model (owner confirmation
flows stay as they are); NautilusTrader Tier 2; live or paper execution (Steps 9–10); notifications; DSR- or
PBO-driven search; joint regime tables; unbounded sweeps; skfolio, and scikit-learn in our own code (O2).

### Prerequisites before EXECUTE

Steps 1, 2 and 5 merged; D-40 approved; clean `main` baseline.

### Hard Exit Gate (all must pass; numbers are measured)

| Gate | Test | Pass condition |
|---|---|---|
| H1 Noise sweep (negative control) | `test_noise_sweep.py` (marker, a CI step of its own) | **(a) The statistics, without the engine.** 200 seeds for each of two kinds of campaign (one input against a threshold; a weighted sum of inputs against a boundary), one campaign of 64 configs per seed, over 4 years of days on driftless random-walk prices. The test makes the daily returns of each config itself (its position after the close times the return of the next day) and hands them to the functions that write the report (`N_eff`, `SR₀`, DSR, PBO, CPCV and walk-forward, gate; the trials carry `signal_lane = ltf`). The best raw trial **looks** good (median best annualised Sharpe reported), yet `DSR ≥ 0.95` in **≤ 8 %** of the seeds of each kind (5 % is the target, the rest is room for chance: 5 % of 200 seeds can come out as 15); `confidence_gate = clears` in ≤ 5 %; `PBO > 0.25` in **≥ 75 %**; median `PBO ≥ 0.35`. **(b) The whole chain.** One campaign of each kind with 8 configs goes through the engine, the ledger and `validation_run` on a synthetic seeded lake of driftless random-walk BTC daily and 1h bars over 4 years with zero-mean funding; every number in its report equals what the functions of (a) give on the stored return vectors. |
| H1b Planted edge (positive control) | same | As H1 (a), on the threshold kind, with a reading-conditioned drift of true daily Sharpe 0.12: `DSR ≥ 0.95` in ≥ 80 % and `PBO ≤ 0.25` in ≥ 80 % of 200 seeds. Proves the gate is not vacuous. |
| H2 Immutable logging | `test_trial_ledger.py`, `test_research_worker.py`, `test_experiments_queue.py` | Every job with `data_read_utc` yields exactly one trial row (completed, failed, cancelled, interrupted), enforced by `UNIQUE(job_id)` (a second insert raises); `trial.recorded_utc < result_json written` for 100 % of jobs (instrumented clock); `GET` before the trial commit returns no metrics; `UPDATE` and `DELETE` on all three tables raise; a planted one-byte edit fails `verify()`; a worker killed after `data_read_utc` is **never re-claimed**: the lease sweep sets `interrupted` and inserts one `interrupted` trial in the same transaction (a crash injected between the two statements leaves neither); a job killed before `data_read_utc` is retried under Step 1's 3-attempt rule and still yields one trial; a 400-rejected spec produces none. |
| H3 Return vector | `test_trial_ledger.py` | `decode(encode(x))` is bit-identical to `float32(x)` for 1,000 random vectors; NaN and ±inf rejected; `returns_sha256` matches; vectors of 3,000 days ≤ 12 KB; a run ruined on day 100 of 1,000 records `ruined = 1`, `ruined_day` and 900 trailing `0.0` values; a campaign with one ruined trial has the same `common_start_day` / `common_days` as without it. |
| H4 CPCV splits | `test_splits.py` | (6,2) 15/5, (8,2) 28/7, (10,2) 45/9, (10,3) 120/36 splits/paths; no train observation's `[prediction, evaluation]` interval overlaps any test group's span; campaign embargo `E = max(⌈0.01 T⌉, E_lane)` after every test group: an `htf` (`1m`) campaign gets `E ≥ 31`, an `ltf` campaign with a fixed `1q` / `1y` Cycle input enabled gets `E = max(⌈0.01 T⌉, 7)` and `CPCV(10,2)` runs over 4 years; a short sample (`T = 400`, `CPCV(10,2)`, groups of 40 days, `htf` `E = 31 > 20`) ⇒ `insufficient-history`; per-trial label diagnostics use embargo `max(H or h, ⌈0.01 T⌉)` and never share a splitter call with the campaign envelope; each observation appears in exactly `C(N−1, k−1)` paths; the 25 % late-start rule excludes and counts exactly as specified. |
| H5 Walk-forward | `test_splits.py` | Every train index precedes its test block minus purge; train start fixed (anchored); test blocks chronological and disjoint. |
| H6 PSR/DSR | `test_dsr.py` | Two independent implementations agree to 1e-12; for the formula: `N_eff = 1 ⇒ SR₀ = 0`, and a campaign of one trial has `DSR = PSR(0)`; for `N_eff > 1`, `V = max(V_clusters, V_null)` (a campaign of one completed cluster plus 3 unknown trials gets `V = V_null > 0` and `SR₀ > 0`); DSR with the formula strictly decreasing in `N_eff` for fixed inputs; `SR₀` is never below the formula, and the same seed gives the same second value; a trial's own mean does not change the second value (add a constant to its returns); `T ≤ 1` or `r ≤ 1e-12` ⇒ `not-applicable`, never a number or exception; the §2.3 hurdle table is recomputed and recorded (diagnostic, not pass/fail). |
| H7 ONC | `test_neff.py` | A fixture forcing an empty cluster in a restart skips that restart; a fixture where every `K` is degenerate gives `K_onc = N_completed` and `onc_degenerate`; a singleton cluster contributes `s_i = 0`; Block-correlated synthetic returns with `K ∈ {1..8}` true clusters (ρ_in 0.7, ρ_out 0): `N_eff = K` in ≥ 95 % of 50 seeds per `K` (`K = 1` via the collapse rule, min off-diagonal denoised `ρ ≥ 0.5`); an uneven 9 + 1 case (nine at ρ 0.7, one independent) never collapses and gives `N_eff = 2`; 10 identical copies of one trial ⇒ `N_eff = 1`; Marchenko–Pastur denoising matches a hand-computed 4 × 4 golden matrix to 1e-10; silhouette `q` finite when `std(s) = 0`; `N ≤ 2` rule and the `n_unknown` + `n_excluded` additions and clamp exact. |
| H8 PBO | `test_pbo.py` | One config dominating every block ⇒ `PBO = 0`; generator split count `C(S, S/2)` (12,870 for `S = 16`) and equality with the purgedcv CSCV splitter; `S` reduction rule exact. |
| H9 Diagnostics | `test_diagnostics.py` | IC equals `scipy.stats.spearmanr`; on 500 simulated AR(1) series with overlapping `h = 7` returns, 95 % HAC and stationary-bootstrap CIs cover the true mean in `[0.92, 0.98]` of cases; no forward window starts before `f_k`, which equals `h₀` for both `next_open` and `twap` entries (planted variant raises); a missing `f_k + h` bar excludes the reading as `missing-forward-bar` (never forward-filled); `share_positive` reported for every reading, directional hit rate only for `±1`; `payoff` is `null` when there are no losing outcomes. |
| H10 Triple barrier | `test_barriers.py` | Golden paths per the side table: long upper first `+1`, long lower first `−1`, short upper first `−1`, short lower first `+1`, both in one bar `−1` + `ambiguous` for either side, vertical `0`; the entry bar is inclusive; a missing bar inside the window ⇒ `unavailable` (no label); perturbing bars after `t_k` never changes `σ_d` or barrier levels. |
| H11 Regime masks | `test_regimes.py` + Step 5 canary harness | Decision canary zero diff for all three masks; the `reduced` macro composite rebuilt from lake frames equals `build_reduced_composite` bit-for-bit on a fixture where every input has a single vintage; on a pre-lake fixture with no `btc_dom` the `reduced` variant is `unavailable` while `alfred2` is available and badged `alfred-only-pre-lake`; the two variants are reported in separate tables and never pooled (planted pooled table fails red); buckets at exactly 0.85 / 1.25 / ±0.5 / SMA-equal fall as specified; each report records the ±0.5 bucket bounds (O1). |
| H12 Low-N warning | `test_report.py` + Vitest | A single-trial campaign (`N_raw = 1`) whose `signal_lane` is `cycle` ⇒ `low_n_warning = true` and `not-applicable-low-n`; a campaign varying a `1y` input weight, or any lane's Cycle influence ⇒ the same; varying only `1d` inputs ⇒ false; a campaign that holds a `1q` input fixed ⇒ `cycle_prior_note = true` and `low_n_warning = false`; the banner renders and has no dismiss control. |
| H13 Router and isolation | `test_backtest_router.py`, `test_freshness_coverage_guards.py`, subprocess import test, AST guards | `find_unregistered_page_routers(API_DIR) == []` with `backtest.py`; `models/backtest.py` carries `chart_health`; after `import api.main`, none of `polars`, `purgedcv`, `sklearn`, `api.analytics.backtest.engine`, `api.analytics.backtest.validation` is in `sys.modules` (SciPy is allowed, C11); AST: `backtest.py` and `trial_ledger.py` import no `scipy`; `backtest.py` calls only `catalog_store.series_meta` and `latest_committed_run_seq`, never `as_of`, `latest` or a writer; `trial_ledger.py` is stdlib-only, network-free and has no `connect` call (each with a planted variant that fails red); `SQLITE_CONNECT_ALLOWLIST` unchanged; no `*.sqlite3` ledger file in the repo. |
| H14 No DSR objective | `test_backtest_router.py`, AST guard | No request model has a sort or filter field naming `dsr`, `pbo`, `sharpe`; `splits.py` selection keys only on train-fold Sharpe (a planted DSR-based selector fails red). |
| H15 Web guards | `pnpm --filter web test`, Playwright | `freshness-coverage-guard.test.ts` green with the `/backtest` page and three new charts; `test_perp_label_scope.py` green with unchanged allowance lists and a new planted `"bullish"` in `web/app/backtest/page.tsx` still flagged; `DirectionConfigEditor` existing tests unchanged and green, default render identical; Playwright `backtest.spec.ts` (seeded fixtures): create campaign → submit from the editor → poll to done → report renders with `FreshnessStrip` and `ChartStatus` visible; `freshness-all-pages.spec.ts` pass count +1 page. |
| H16 Live direction untouched | e2e + unit | Across the e2e run no request hits `POST /api/direction/*`; `history.sqlite3` sha256 unchanged. |
| H17 Cancel, poll and job control | `test_backtest_router.py`, `test_research_worker.py`, `test_experiments_queue.py` | Cancel while queued ⇒ `cancelled`, no trial; cancel after `data_read_utc` ⇒ `cancelled` trial counted in `n_unknown` and `N_eff`; poll p95 < 50 ms with 10,000 trials in the ledger; `enqueue_sweep` of 50 points is all-or-nothing (a failure injected at point 37 leaves zero jobs); a sweep with two identical grid points ⇒ 400 `duplicate-grid-point`; re-submitting a `spec_hash` with a `completed` trial ⇒ 409 `duplicate-trial`, while one whose earlier trials are all `failed` / `cancelled` / `interrupted` is accepted; worker toggle off or heartbeat older than 60 s ⇒ 503 `worker-offline` for `jobs` and `validate` with no row enqueued; with the M7 lake gate held exclusive, `POST /jobs` returns 503 `lake-maintenance` within 6 s, enqueues nothing and leaves no DuckDB connection open (Step 1 G8 harness). |
| H18 Performance | `test_perf.py` (marker) + PC timing | Campaign of 50 trials × 4 years daily on a synthetic fixture: diagnostics + CPCV(10,2) + walk-forward + ONC + DSR + PBO (`S = 16`) ≤ 60 s and ≤ 1.5 GB RSS in the worker. |
| H19 Guards and schema | full `api/tests/tooling_guards/` + web tests, `test_experiments_queue.py` | All green; the only guard-file diffs are those listed under Touched; `ensure_schema()` migrates `v0 → v3`, `v1 → v3` and `v2 → v3` fixtures from either process (each ends schema-identical to a fresh v3 file), is idempotent on `v3` (second call changes nothing), survives two processes racing on a v0 file, and raises `SchemaVersionError` on `v4` (and on a negative version) without modifying the file; the API starts and serves `/backtest` reads with the worker never started. |
| H20 Dependency gate | `uv lock --check`, lock-diff script (like S2-G14) | `uv lock --check` passes; the `uv.lock` diff adds only `purgedcv` and its transitive dependencies; no existing pin changes; licences recorded in the PR; the lock resolves for the `python ≥ 3.14` fork and has a `cp312-win_amd64` wheel or pure-Python wheel for every added package. |

---

## Owner decisions (resolved in r2)

| # | Item | Decision |
|---|---|---|
| O1 | Macro liquidity buckets in z units (C2). | Confirmed: `< −0.5`, `[−0.5, 0.5]`, `> 0.5`, recorded in every report's `method_json`; applied to both macro variants (`alfred2`, `reduced`, Defect 9). |
| O2 | skfolio (C4). | Dropped. Marchenko–Pastur denoising is in-house NumPy, ONC uses SciPy `kmeans2` plus a NumPy silhouette; `purgedcv` is kept for the splitters and brings scikit-learn into the worker (every version needs it). If the PLAN does not want that: own splitters, with `purgedcv` in the test group as the yardstick; H7 is unchanged in force. |

## Review log (r1 → r2)

| # | Sev | Finding | Fix in r2 |
|---|---|---|---|
| 1 | CRITICAL | `trial_ledger` opened its own connection outside `SQLITE_CONNECT_ALLOWLIST`. | C1, (a): `experiments_queue` is the sole opener; `trial_ledger` takes its connection or transaction; AST no-`connect` guard (H13); allowlist unchanged. |
| 2 | CRITICAL | Schema `1 → 2` collided with Step 2's v2; API wrote campaigns; worker-only migration. | C10: `2 → 3` `[STEP-2 SYNC]`; `ensure_schema` idempotent in either process; C8 lists the API's writes (jobs, cancel, campaigns only) (H19). |
| 3 | CRITICAL | ONC could not return `K = 1`; `V` could collapse to 0; PSR had no guard. | Collapse rule `ρ ≥ 0.5`; `V = max(V_clusters, V_null)` when `N_eff > 1`; `T ≤ 1` / `r ≤ 1e-12` ⇒ `not-applicable` (H6, H7). |
| 4 | CRITICAL | Lease retry could create two trials per job. | `UNIQUE(job_id)`; no re-claim after `data_read_utc`; lease sweep writes `interrupted` job + trial in one transaction (rule 5, H2). |
| 5 | HIGH | `spec.validate()` needed lake metadata in the API. | `catalog_store.series_meta` and `latest_committed_run_seq` only, read-only, under Step 1's M7 shared lake gate (r2.1); AST ban on `as_of` / `latest` / writers (H13). |
| 6 | HIGH | Ruined trials shortened the common window. | Zero-padding after ruin; `ruined`, `ruined_day`; reports record `common_start_day`, `common_days` (H3). |
| 7 | HIGH | One splitter envelope for two uses; embargo too small. | Campaign envelope (embargo revised in r2.2-1) vs per-trial label diagnostics with their own embargo (H4). |
| 8 | HIGH | Triple-barrier side mapping, gaps, twap entry, payoff null, hit-rate naming. | Side table; `f_k = h₀`; `missing-forward-bar`; `unavailable` on gaps; `share_positive` vs directional hit rate; `payoff = null` (H9, H10). |
| 9 | HIGH | Macro axis unavailable pre-lake (`btc_dom` absent). | Two separate variants: `alfred2` (badged `alfred-only-pre-lake`) and `reduced`; never pooled (H11). |
| 10 | HIGH | SciPy ban conflicted with `main`. | C11: SciPy allowed in `api`; only `backtest.py` / `trial_ledger.py` are SciPy-free (H13). |
| 11 | MEDIUM | Sweep was a job kind; no worker-offline path. | `enqueue_sweep` expands atomically into `backtest_run` jobs; 503 `worker-offline` (H17). |
| 12 | MEDIUM | Low-N missed `signal_lane == cycle` with `N = 1`. | Rule (i) for the cycle lane; `cycle_prior_note` (H12). |
| 13 | MEDIUM | No dependency gate; no duplicate `spec_hash` policy. | H20 (like S2-G14); 409 `duplicate-trial`, 400 `duplicate-grid-point` (H17). |
| r2.1 | SYNC | Step 1 r5 (A2, M7) and Step 2 r2 landed. | Metadata helpers take the shared lake gate; 503 `lake-maintenance`; `job_files` naming; `interrupted` added to `jobs.status`; offline `detail` reasons match Step 2 (H17). |
| r2.2-1 | HIGH | `P_max` from `1q` / `1y` inputs (92 / 366 days) refused default `CPCV(10,2)` whenever a fixed Cycle input was enabled. | Embargo from the traded lane: `max(⌈0.01T⌉, E_lane)`, `E_lane` 7 / 14 / 31; slow priors stay under `low_n_warning` / `cycle_prior_note` (H4). |
| r2.2-2 | MEDIUM | `ensure_schema()` text raised on v1 while also claiming to run `0 → 1 → 2`. | Sequential idempotent `0 → 1 → 2 → 3`, one transaction per step; raise only on `< 0` or `> 3` (H19). |
| r2.2-3 | MEDIUM | `kmeans2` empty clusters and singleton silhouettes unspecified; campaign cutoff check undefined. | `missing = 'raise'` with skipped restarts / `K`, conservative fallback, `s_i = 0` for singletons (H7); `POST /campaigns` validates the cutoff under M7, 503 `lake-maintenance` (d). |

## Sources checked (09-12-26)

[skfolio CombinatorialPurgedCV](https://skfolio.org/generated/skfolio.model_selection.CombinatorialPurgedCV.html)
(signature, uniform `purged_size`, BSD); [purgedcv on PyPI](https://pypi.org/project/purgedcv/) (1.0.6, MIT,
Python ≥ 3.11, `prediction_times` / `evaluation_times`, CPCV, walk-forward, CSCV).

---

## Addendum MF-5: momentum campaigns (approved with D-40, validated with the MF spec r1.2)

Source: MF spec (`momentum-factor_14-12-26/momentum-factor_SPEC_14-12-26.md`, r1.2) section 9. Status: approved; owner Q5 = A (14-12-26).
- **Schema, inside this spec's own 2 → 3 migration** (MF-5 lands with this step's PLAN, so the columns exist from the
  table's creation and no existing row's `canonical(row)` changes): `campaigns` gains `stage ∈ {none, stage1,
  stage2}`, `freeze_date`, `registered_specs_json` (sorted `spec_hash` list with trial id and role),
  `candidate_spec_hash`, `carried_looks` (default 0); `trials` gains `role ∈ {candidate, robustness}` and
  `parent_trial_id`. For `xs_factor` campaigns `instrument = 'xs:<venue>:<universe>'`. A trial whose `spec_hash` is
  not registered gets 409 `unregistered-spec`.
- **Selected trial:** when `candidate_spec_hash` is set, DSR, PBO rank and the confidence gate are computed for that
  trial, not the highest-Sharpe one; the report also prints the highest-Sharpe trial and its DSR.
- **Two stages:** stage 1 Binance USD-M 1d 2020-01-01 → 2024-08-31 (243 weeks), the six registered specs plus six
  element-off twins of M1 (`N_raw = 12`), may only reject an element of M1 by the pre-registered rule; stage 2
  Hyperliquid 4h (≈ 119 weeks to the freeze date), each surviving spec once (`N_raw ≤ 6`; M4 not registered, Q8 = B),
  plus `carried_looks = 6` added to `N_eff`.
- **Robustness rows** only through `POST /api/backtest/campaigns/{id}/robustness` (generators `offsets7`,
  `subuniverse50`, `loo1`; at most 57 per candidate and 6 per weekly spec; headline cost cell only).
  `trial_ledger.append_trial` rejects any other `robustness` row. They are chained, carry return vectors, are listed
  with their count in every report, and are excluded from ONC, PBO and DSR selection: the one exception to "every
  data-reading run adds to `N_eff`".
- **CPCV for `xs_factor`:** no `signal_lane`, so the lane-based embargo does not apply; `prediction_time = t_k`,
  `evaluation_time = t_k + 7 d`, embargo `E_xs = max(⌈0.01·T⌉, L + s + 7)` days, purging every training decision whose
  window overlaps a test fold.
- **Report additions:** MinTRL at the observed Sharpe on daily returns and on non-overlapping weekly sums (the larger
  shown), mean log return and ruin, leg attribution, short-leg jump count, a fourth regime axis "market state" (BTC
  90-day × 30-day return signs), dispersion-tercile buckets. The confidence gate is unchanged.
- **Snapshot job:** `xs_factor_snapshot` is a non-trial job kind (daily after the 17:00 decision, no return vector, no
  statistics, no ledger row, never in `N_eff`) that stores the as-of book of each registered spec for the research route.
- Separate campaigns, own `N`: H-CARRY and H-REV (≤ 2 trials each).
- Gates: MF spec AC-MF-25..AC-MF-28 and AC-MF-36.

## Post-merge sync log (22-12-26, main 40987387)

Re-read after the Narrative and Pair Trading sections were merged. Where this log and an older sync log differ, this one
wins.

| Item | On main | Effect |
|---|---|---|
| CI | xdist, two shards | The timing gate H18 uses the `timing` marker and the `-n 0` step from Step 1 |
| Guard pins | `test_p0_guards.py` pins the SQLite opener count | No change: `experiments_queue.py` from Step 1 stays the only opener, so this step adds none |
| Web | `@axe-core/playwright` is installed | The `/backtest` page can use it for its accessibility check; no new dependency |

Every `[SPIKE]`, `[PLAN VERIFY]` and `[STEP-n SYNC]` marker left in this spec is a check that the PLAN of this step runs
itself (step zero), against pinned versions or the merged code of an earlier step. If one fails, the fallback in the text
applies; where the text names none, the PLAN takes the stricter option and records it. None is a question for the owner.

## Audit fixes (22-12-26, checked against main 6e68b9db)

The owner had an agent audit the full set. Where this section and older text differ, this section wins.

| Point | Fix |
|---|---|
| Openers | This step adds 0 SQLite openers. The sync log said one; that was wrong and is corrected above. |
| Nav | `/backtest` gets the chord `g k` (Step 4). |
| Step Q (approved 23-12-26): page | The page question of `/backtest`: "Does this rule hold after costs, and after counting every try?" Its main surface is the result sheet. Its PLAN also writes the budget file of the page (Step Q section (b); rule in handover section 7). No change of scope. |
| Step V (approved 23-12-26): kind | `trend_book` joins the kinds of the ledger (phase V-4). A run of another kind in its campaigns stays refused, and every trial is in the ledger before its result can be read. |
| Step V (approved 23-12-26): tests | Its campaigns use Holm's correction and a test at equal risk: the difference of two Sharpe ratios with the standard error of Ledoit and Wolf (2008), Newey-West over 20 days. Both live in this step's validation package. Romano-Wolf stays deferred (C5). A follow-up campaign carries the earlier looks in MF-5's field `carried_looks`. |
| Step V (approved 23-12-26): gate | The confidence gate does not change. For the candidate of campaign C all seven possible combinations count as trials. |
| Consistency check (23-12-26) | The set of job statuses keeps Step 2's `pending_input`. Step V's text used a second name, `looks_carried`; there is one field, `carried_looks`. |
| Deep check (24-12-26): hurdle for luck | **A rule, not only words.** `SR₀` has a second value beside the formula, and H1, H1b and H6 follow it. Tried twice, by two sessions with their own code: noise passes in 9 to 17 % of campaigns with the formula alone, 1 to 3 % with the rule; a real edge of 0.12 a day on the threshold kind is still found in 96 % or more. The limits in H1 are a little wider than first proposed, because in the second trial (2,000 campaigns per kind) a right build would have missed `PBO > 0.25` in 80 % in 3 of 10 choices of seeds. H1 and H1b make the returns themselves: 600 campaigns through the engine would be 38,400 replays, many hours. Measured on one core: 1.3 to 3.5 s per campaign, nearly all of it ONC with every `K` up to `N − 1`, so about 10 minutes on four cores `[PLAN VERIFY: every run of CI, or only when the validation package changes; CPCV and walk-forward, which the gate also needs, were not in the measured time]`. |
| Deep check (24-12-26): a weakness to know, not repaired | When all variants share the same real edge, it is nearly chance which one is best, so PBO stays high: on the weighted kind a real edge has `PBO ≤ 0.25` in fewer than half of the campaigns (46 % and 19 % in the two trials). The gate then refuses something good; it never lets something bad through. The PLAN measures it on the real campaigns' shape and tells the owner. |
| Deep check (24-12-26): scikit-learn | It comes along with `purgedcv`, in the worker only. O2, H13 and the dependency list say so. |
