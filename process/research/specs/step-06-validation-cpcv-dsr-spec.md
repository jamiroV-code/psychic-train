---
name: research:step-06-validation-cpcv-dsr-spec
description: "Step 6 SPEC of the quant-platform roadmap: immutable append-only trial ledger in experiments.sqlite3 (returns logged before metrics), job polling and cancellation through mysite-research-worker, signal diagnostics (Rank IC/ICIR, conditional forward returns with Newey-West HAC and block-bootstrap CIs, triple-barrier labels, regime-stratified attribution), the anti-overfitting gate (purged and embargoed CPCV, anchored walk-forward, denoised ONC N_eff, DSR, PBO via CSCV, Low-N Prior Warning), the /backtest router and page, and the Step 6 hard exit gate."
keywords: step 6, validation, trial ledger, experiments.sqlite3, file drawer, float32 returns, rank ic, icir, newey-west, hac, block bootstrap, triple barrier, regime attribution, cpcv, purge, embargo, walk-forward, onc, n_eff, denoise, dsr, psr, pbo, cscv, low-n prior warning, backtest router, backtest page, freshness strip, chart status
date: 09-12-26
revision: r1 (09-12-26)
status: DRAFT (PENDING POST-MERGE SYNC). No PLAN, no code. Depends on Step 1 and Step 5 (VALIDATED-DRAFT) and on D-40 approval.
---

# Step 6: Validation, trial ledger and `/backtest`

**STATUS: DRAFT (PENDING POST-MERGE SYNC).** `[POST-MERGE SYNC]` tags are re-checked against `main` after the Narrative
and Pair Trading merges; `[STEP-1 SYNC]`, `[STEP-4 SYNC]` and `[STEP-5 SYNC]` against those steps' merged code, all
before PLAN.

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
spec (r3, branch `claude/quant-step5-backtest-spec`); (4) roadmap §2.2, §2.3, §5.3, §8.3 only.

| # | Lower source says | Higher source says | Spec follows |
|---|---|---|---|
| C1 | Ledger at `<SCREENER_DATA_ROOT>/experiments/trials.sqlite3` (§5.3). | Request and Step 1: extend `experiments.sqlite3` (`<SCREENER_DATA_ROOT>/state/`, WAL, its own `SQLITE_CONNECT_ALLOWLIST` entry). | New tables in `experiments.sqlite3`; no new database file. |
| C2 | Macro liquidity state: tightening `< 45`, neutral 45–55, expanding `> 55` (§2.2). | `/regime` composite on `main` is the **mean of expanding z-scores** (`liquidity_composite.py:93-103`), not a 0–100 score. | Thresholds in z units, default `< −0.5` / `[−0.5, 0.5]` / `> 0.5`, recorded per report. `[OWNER CHECK: confirm ±0.5]` |
| C3 | `/regime` composite as a mask. | `build_reduced_composite` reads latest-vintage FRED and caches directly (`mutable_warning` per Step 1). | Masks are rebuilt from lake reads (ALFRED, snapshots) with the composite's own pure helpers; parity-tested (H11). Components without causal history are absent, never zero (the composite's own rule). |
| C4 | skfolio provides `deflated_sharpe_ratio` and CPCV (§2.4, §8.3). | skfolio docs: `CombinatorialPurgedCV(n_folds, n_test_folds, purged_size, embargo_size)` uses one uniform purge size; no DSR function is documented. purgedcv 1.0.6 (MIT, Python ≥ 3.11) takes per-observation `prediction_times` / `evaluation_times`. | **purgedcv** supplies the splitters (CPCV, walk-forward, CSCV). **skfolio** supplies `DenoiseCovariance` (Marchenko–Pastur) for the ONC input. PSR/DSR/PBO/ONC are short in-house NumPy/SciPy/scikit-learn code with golden tests. |
| C5 | Romano–Wolf stepdown fed by `N_eff` (§5.3). | Request scope for Step 6. | Deferred (non-goal); the ledger stores what it needs. |
| C6 | Directional labels allowed on `/backtest` (D-40 draft). | `test_perp_label_scope.py` scans `web/app/`, `web/components/`, `web/lib/`, `api/routers/`, `api/models/`, `api/analytics/`, `api/data/`. | Step 6 uses the editor's own vocabulary (positive / neutral / negative, long / short, maker / taker) and takes **no** allowance; the guard's lists stay unchanged. |
| C7 | Quant Mode `T` shortcut. | No Quant Mode or global shortcut registry exists on `main`. | `T` is wired only through Step 4's registry when merged `[STEP-4 SYNC]`; otherwise Step 6 ships no global shortcut. |
| C8 | Step 1 matrix: `mysite-api` HTTP routes open `experiments.sqlite3` "none". | Request (d): the page polls and cancels jobs. | Amendment `[STEP-1 SYNC]`: `mysite-api` may **insert/read jobs, set `cancel_requested_utc`, read ledger tables** via `experiments_queue.py` / `trial_ledger.py`; it never writes ledger rows. D-39's allowlist entry is unchanged. |
| C9 | Step 5: "no parameter grid or sweep API (needs the Step 6 trial ledger)". | — | Step 6 adds a bounded sweep (≤ 50 variants per request), every variant one trial. |

## Facts on `main` that shape Step 6

| # | Fact | Consequence |
|---|---|---|
| F1 | `DirectionConfigEditor({snapshot, busy, onSave, onCancel})`; copy says "Save model configuration" and "Saving creates an immutable version"; ≤ 32 inputs; client-side checks lower < upper and one source per lane (`DirectionConfigEditor.tsx`). | Reused with two optional props (copy and submit label). Live rendering byte-identical by default. |
| F2 | `PAGE_ROUTER_CONTRACTS` maps each page router to registered domains and `health_files` that must mention `ChartHealth`/`chart_health`; unregistered routers fail (`test_freshness_coverage_guards.py:45-63, 180-206`). | `backtest.py` registered with domain `research_lake` (Step 1) and `models/backtest.py`. |
| F3 | Every `web/app/**/page.tsx` must mount `<FreshnessStrip` (directly, via layout or an imported `@/components` file); every listed and discovered `*Chart.tsx` must contain `<ChartStatus` (`freshness-coverage-guard.test.ts`). | `/backtest` page and every chart component comply; chart files named `*Chart.tsx`. |
| F4 | `test_approval_store_guard.py`: approval records never in the repo, folder git-ignored, gate modules stdlib-only and network-free (AST). | Same pattern for the ledger: no ledger file in the repo, `trial_ledger.py` stdlib-only. |
| F5 | `perp/volatility.py`: `rv10` = stdev(ddof=1) of 10 daily log returns × √365; `vol_ratio_10_30 = rv10/rv30`; `closed_bars` / `derive` are pure. | Reused for barrier width and the volatility axis. |
| F6 | `liquidity_composite.py`: weights net_liquidity 30, dollar 15, stables 25, btc_dom 10; expanding z (min 5); availability floor 0.60 of 80. | Reused constants and helpers for the macro axis (C3). |
| F7 | `direction.py` routes reject with 409 on conflicts; mutation routes require JSON (`_json` dependency). | `/api/backtest` POSTs use the same `_json` pattern; spec rejections are 400 (Step 5 (c)). |

## Dependencies

Step 1: `experiments.sqlite3` + `experiments_queue.py` + `research_worker` + lake `as_of` `[STEP-1 SYNC]`. Step 5:
`BacktestSpec`, `spec.validate()` error codes, the run's daily equity, lane results per `t_k`, fills, `run_digest`
`[STEP-5 SYNC]`. D-40 approved. New Python dependencies, pinned in `uv.lock`: `purgedcv`, `skfolio` (with its
scikit-learn and SciPy), all imported **only** in the worker (`[SPIKE: skfolio wheel footprint on Windows, incl. its
optimisation-solver dependencies]`).

---

## (a) Immutable trial ledger and job control

### Tables (added to `experiments.sqlite3`, `user_version` 1 → 2, one `BEGIN IMMEDIATE` migration run by the worker)

- `campaigns(seq PK, campaign_id UNIQUE, created_utc, name, hypothesis, instrument, kind, cadence, period_start,
  period_end, ingest_cutoff, prev_digest, digest UNIQUE)`. `hypothesis` (1–2,000 chars) is **required**: a
  pre-registered statement written before any trial. Trials must match the campaign's instrument, kind, cadence,
  period and cutoff (else 409 `campaign-mismatch`), so their return vectors align.
- `trials(seq PK, trial_id UNIQUE, campaign_id, initiator ∈ {human, llm_agent, pysr}, spec_json, spec_hash,
  ast_canonical NULL, run_digest, data_snapshot_id, code_commit, zone, job_id, started_utc, recorded_utc,
  status ∈ {completed, failed, cancelled, interrupted}, error_code, n_bars, raw_sharpe, skew, kurtosis, rank_ic,
  max_dd, turnover_ann, returns_codec, returns_start_day, returns_len, returns_blob, returns_sha256, prev_digest,
  digest UNIQUE)`. Step 6 writes only `initiator = 'human'`, `zone = 'research'`, `ast_canonical = NULL` (the other
  values belong to Steps 7–8). `data_snapshot_id = ingest_cutoff`. Statistics are **single-trial raw** values:
  daily Sharpe, skew, raw kurtosis, Rank IC of the signal lane, max drawdown, annualised turnover.
- `validation_reports(seq PK, report_id UNIQUE, campaign_id, trial_ids_json, n_raw, n_unknown, n_eff, onc_json,
  method_json, results_json, low_n_warning, created_utc, prev_digest, digest UNIQUE)`. Campaign-level DSR, PBO, CPCV
  and walk-forward results are **derived** values that change as the campaign grows, so each validation run appends a
  new report; reports are never rewritten.
- Immutability: per table `BEFORE UPDATE` and `BEFORE DELETE` triggers `RAISE(ABORT, 'append-only ledger')`;
  `digest = sha256(canonical(row without digest))`, `prev_digest` chains per table (`'empty'` first), the same scheme as
  `direction_store.py`. `trial_ledger.verify()` re-walks every chain on worker start and before each report
  (`LedgerIntegrityError` stops all ledger writes, preserves the file and turns the page state `unavailable`).
- Return vector: daily UTC log returns of the Step 5 headline cell (taker × 1), `float32` little-endian, `zlib` level
  9, `returns_codec = 'zlib+f32le/v1'`, `returns_sha256` of the raw bytes. Days before the effective start are absent,
  not zero.

### File-drawer rule (ordering is the contract)

1. `spec.validate()` (Step 5 (c)) runs in `mysite-api` before enqueue. A 400 rejection reads no data and is **not** a
   trial.
2. The worker claims a job and commits `jobs.data_read_utc` **before** its first `as_of` call.
3. After the replay it inserts the `trials` row (status `completed`, returns, raw stats) and commits.
4. Only then does it write `jobs.result_json`. The API serves metrics only for jobs whose `trials` row exists, joined
   on `job_id`.
5. A job with `data_read_utc` set that fails, is cancelled or loses its lease without a trial row gets one at that
   moment (status `failed` / `cancelled` / `interrupted`, no returns, `error_code`). The lease-takeover path writes it
   for a killed worker.
6. Trials without returns count in `n_unknown`; each adds **1** to `N_eff` (conservative: an unseen outcome is
   treated as an independent trial).

### Jobs, polling and cancellation

- Job kinds: `backtest_run` (Step 5, one trial), `backtest_sweep` (expands into ≤ 50 `backtest_run` jobs at enqueue
  time, one per grid point; the grid is stored in each trial's `spec_json`), `validation_run` (one report).
- `experiments_queue` gains `cancel_requested_utc` and `data_read_utc` columns and a `phase` text column
  (`queued → reading → replay → ledger → diagnostics → done`) `[STEP-1 SYNC]`. Cancellation is cooperative: the
  worker checks between phases and at least every 2 s inside the replay loop, then applies rule 5. A queued job
  cancelled before claim ends `cancelled` with no trial.
- Polling: `GET /api/backtest/jobs/{id}` (client interval 2 s, backing off to 10 s, stopping on a terminal status).
  No websockets.
- `trial_ledger.py` lives in `api/data/` and imports only the standard library (`sqlite3`, `zlib`, `hashlib`, `json`,
  `array`); the API decodes return vectors with `array('f')`.

---

## (b) Signal diagnostics and triple-barrier labels

All diagnostics run in the worker on Step 5 outputs. Observation unit: each decision instant `t_k` whose
`signal_lane` status is `confirmed`. Forward returns are realized outcomes (Step 5 d0) measured from the entry fill
`f_k` (Step 5 R5: `f_k > t_k`): `R_h(k) = ln(open(f_k + h days) / open(f_k))` on the Hyperliquid 1h bars. An
assertion refuses any window that starts before `f_k` (`LookaheadError`).

### Rank IC, ICIR and conditional distributions

- **Rank IC** (per horizon `h ∈ {1, 3, 7, 14, 30, 90}` days) = Spearman ρ between the continuous lane balance and
  `R_h` (equal to `scipy.stats.spearmanr`, average ranks for ties). **ICIR** = mean / std(ddof = 1) of monthly ICs
  (calendar months with ≥ 15 observations; fewer than 6 such months ⇒ `insufficient`).
- **Conditional distributions** per discrete reading `{−1, 0, +1}`: n, mean, median, IQR, p5, p95, hit rate (share
  of `R_h > 0` for +1 and 0, `< 0` for −1), payoff ratio (mean gain / |mean loss|). Buckets with `n < 30` are flagged
  `insufficient`, not hidden.
- **Overlap-robust CIs** (95 %): Newey-West HAC standard error of the mean, Bartlett kernel, lag
  `L = max(h − 1, ⌊4 (T/100)^{2/9}⌋)`; and a stationary bootstrap (Politis–Romano) for means and medians, plus a
  circular block bootstrap for the IC (pairs resampled together). Expected / fixed block length `b = max(h, ⌈T^{1/3}⌉)`,
  2,000 resamples, percentile intervals, seed = `int(run_digest[:8], 16)`. Both implemented in NumPy (no new
  dependency).

### Triple-barrier labels (López de Prado)

- At each entry (target changes from 0 to non-zero, or flips sign) with fill `f_k` and reference entry price
  `P = open(f_k)`: daily vol `σ_d = rv10(t_k) / √365` from completed daily bars `≤ t_k` (or, if the spec says so,
  EWMA vol of daily log returns, `span = 20`, same completeness rule). Upper barrier `P · exp(+u · σ_d · √H)`, lower
  `P · exp(−d · σ_d · √H)`, vertical `f_k + H` days. Defaults `u = d = 2.0`, `H = 10`; `σ_d` unavailable ⇒ the entry
  is labelled `unavailable`.
- Barrier contact is checked **intrabar** on each 1h bar from `f_k`: first bar with `high ≥ upper` ⇒ `+1`, first with
  `low ≤ lower` ⇒ `−1`; both in the same bar ⇒ `−1` flagged `ambiguous` (conservative); vertical first ⇒ `0`. The
  label is expressed in position terms (a short's lower-barrier contact is `+1`). The label's exit time is its
  `evaluation_time` for purging in (c).
- Output per campaign trial: label counts, mean holding time, and the label distribution by reading and by regime.

### Regime-stratified attribution (3 axes, as known at `t_k`)

| Axis | Definition (all from completed bars / observations with knowledge `≤ t_k`) | Buckets |
|---|---|---|
| Volatility | `vol_ratio_10_30` (F5) | calm `< 0.85`; normal `0.85 ≤ x ≤ 1.25`; shock `> 1.25` |
| Macro liquidity | reduced composite rebuilt from lake reads (C2, C3) | tightening `< −0.5`; neutral `[−0.5, 0.5]`; expanding `> 0.5` `[OWNER CHECK]` |
| Trend | last completed BTC daily close vs SMA of the last 200 completed closes | above (`≥`); below (`<`) |

Every axis also has `unavailable`. The report gives one-dimensional marginals per axis (not the 18-cell product, to
keep `n` usable): n, mean daily return, daily Sharpe, hit rate, Rank IC (1d and 7d), bootstrap CIs; `n < 30` ⇒
`insufficient`. Masks pass the Step 5 decision canary (H11).

---

## (c) Anti-overfitting validation gate

The validation unit is a **campaign** with `N_raw ≥ 1` trials on one aligned daily grid of length `T`.

### Purged and embargoed CPCV, anchored walk-forward

- Splitter: `purgedcv.CombinatorialPurgedCV(n_splits = N, n_test_groups = k, prediction_times, evaluation_times)`.
  `prediction_time` = `t_k`; `evaluation_time` = the later of the next decision's fill and the triple-barrier exit (for
  diagnostics; for strategy returns, the end of that day's holding). Embargo = `max(1, ⌈0.01 · T⌉)` observations after
  each test group `[SPIKE: whether purgedcv 1.0.6's CPCV takes an embargo argument; otherwise a post-filter in
  validation/splits.py, asserted by H4]`.
- Presets (`C(N, k)` splits / `C(N−1, k−1)` paths): `CPCV(6,2)` 15 / 5 "fast preview"; `CPCV(8,2)` 28 / 7 for
  campaigns whose signal lane is `mtf`; `CPCV(10,2)` 45 / 9, the **default** for `ltf` and Perp-instrument campaigns;
  `CPCV(10,3)` 120 / 36 "deep", for 4h / 1h decision cadences (Step 5 decides daily, so it is available as an
  explicit option there). A preset with fewer than 20 observations per group is refused (`insufficient-history`).
- Selection inside each split (the only "training"): among the campaign's trials, pick the one with the highest
  **train-fold daily Sharpe** after purge and embargo; its test-group returns fill the paths. With `N_raw = 1` the
  report shows the single config's path distribution, flagged `single-config` (no selection effect measured).
- Output: the `C(N−1, k−1)` OOS paths, their Sharpe distribution (median, p5, p95), the share of paths with
  Sharpe `≤ 0`.
- **Anchored walk-forward:** `purgedcv.WalkForwardSplit(window = 'expanding', n_splits = 6, prediction_times,
  evaluation_times)`, the same selection rule and embargo; one chronological OOS path and its Sharpe. Always reported
  next to CPCV.

### N_eff: denoised correlation + ONC

1. Trials with returns (`completed`), aligned on common days (≥ 60 common days, else `insufficient`).
2. Correlation of standardised returns, denoised with `skfolio.moments.DenoiseCovariance` (Marchenko–Pastur,
   constant residual eigenvalues) and rescaled to a correlation matrix.
3. ONC (López de Prado): distance `√(½(1 − ρ))`; for `K = 2 … N − 1`, scikit-learn `KMeans` (`n_init = 10`, fixed
   seed); quality `q = mean(s) / std(s)` of silhouette scores; best `K`; recursive re-clustering of clusters whose
   quality is below the mean, as in the reference algorithm.
4. `N_eff = K_onc + n_unknown`, with `N_eff = N_completed + n_unknown` when `N_completed ≤ 2`, and
   `1 ≤ N_eff ≤ N_raw`.

### Deflated Sharpe Ratio (confidence gate only)

With daily Sharpe `SR̂`, skew `γ₃`, raw kurtosis `γ₄`, `T` bars, and `V` = variance across clusters of each cluster's
equal-weight return-series Sharpe:

- `PSR(SR*) = Φ( (SR̂ − SR*) · √(T − 1) / √(1 − γ₃ · SR̂ + (γ₄ − 1)/4 · SR̂²) )`.
- `SR₀ = √V · ( (1 − γ) · Φ⁻¹(1 − 1/N_eff) + γ · Φ⁻¹(1 − 1/(N_eff · e)) )`, `γ = 0.5772156649…`;
  `SR₀ = 0` when `N_eff = 1`.
- `DSR = PSR(SR₀)` for the campaign's selected trial (highest full-sample daily Sharpe; reported as the trial the
  owner would naturally pick, which is exactly the one DSR deflates).
- **Never an objective:** no endpoint, sort, filter, sweep or selection rule takes DSR or PBO as input. CPCV selection
  uses train-fold Sharpe only. DSR cannot detect lookahead, survivorship or missing costs; the report says so.

### PBO via CSCV

The `T × N_completed` return matrix (`N_completed ≥ 2`, else `not-applicable`) is cut into `S` equal contiguous
blocks, `S = 16` by default, lowered to the largest even `S ≥ 4` with ≥ 20 days per block (else `insufficient`). For
each of the `C(S, S/2)` splits: the in-sample best trial by Sharpe; its out-of-sample relative rank
`ω = rank / (N + 1)`; `λ = ln(ω / (1 − ω))`. `PBO = share of splits with λ ≤ 0`. The splits come from
`purgedcv.CombinatoriallySymmetricCV` or an equivalent in-house generator, asserted equal (H8).

### Confidence gate and the Low-N Prior Warning

- `confidence_gate = clears` only if `DSR ≥ 0.95`, `PBO ≤ 0.25` (or `N_completed = 1` with `single-config`), CPCV
  median path Sharpe `> 0` and walk-forward Sharpe `> 0`; `does-not-clear` otherwise; `not-applicable` when inputs are
  insufficient. The words are fixed copy and match no label pattern.
- **Low-N Prior Warning (mandatory):** `low_n_warning = true` whenever two trials of a campaign differ in any field
  that touches an input whose source period is `1y` or `1q` (its weight, suggestion thresholds, `higher_is_positive`
  or `contribute`), or in the boundary or Cycle influence of a lane containing such an input. Then
  `confidence_gate = not-applicable-low-n` (it can never clear), the report states the counts of non-overlapping
  years and quarters in the sample, and the page shows a non-dismissable banner. Empirical selection is reserved for
  `1w`, `1d`, intraday and Perp layers.

---

## (d) `/backtest` router and page

### API (`api/routers/backtest.py`, `api/models/backtest.py`)

Registered in `PAGE_ROUTER_CONTRACTS` as `"backtest.py": {"domains": ("research_lake",), "health_files":
("models/backtest.py",)}`. Imports allowed: FastAPI, pydantic, `api.analytics.backtest.spec`,
`api.data.experiments_queue`, `api.data.trial_ledger`, `api.analytics.chart_health`. Polars, NumPy-heavy engine
modules, purgedcv, skfolio, scikit-learn and SciPy are **never** loaded by `mysite-api` (H13).

| Method and path | Effect | Errors |
|---|---|---|
| `GET /api/backtest` | Page payload: worker heartbeat and toggle state, campaigns, recent jobs, `chart_health` (from lake and worker status; `unavailable` when the worker is turned off). | — |
| `POST /api/backtest/campaigns` | Append a campaign (name, hypothesis, instrument, kind, cadence, period, cutoff). | 400 validation |
| `POST /api/backtest/jobs` | `spec.validate()`, then enqueue `backtest_run` or `backtest_sweep` (≤ 50 grid points). Returns job ids. | 400 `{code, detail}` (Step 5 codes, incl. `noncausal-transform`, `mutable-series`); 409 `campaign-mismatch` |
| `GET /api/backtest/jobs/{id}` | Status, phase, progress; metrics only when the trial row exists. | 404 |
| `POST /api/backtest/jobs/{id}/cancel` | Sets `cancel_requested_utc`. | 404, 409 if terminal |
| `POST /api/backtest/campaigns/{id}/validate` | Enqueue `validation_run`. | 409 if a run is active |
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

Modified: `api/data/experiments_queue.py` (columns, cancel, schema v2) `[STEP-1 SYNC]`; `api/scripts/research_worker.py`
(job kinds `backtest_sweep`, `validation_run`, lease-takeover trial rule) `[STEP-1 SYNC]`; `api/main.py` (include the
router); `api/tests/tooling_guards/test_freshness_coverage_guards.py` (one `PAGE_ROUTER_CONTRACTS` entry)
`[STEP-1 SYNC]`; `api/tests/tooling_guards/test_perp_label_scope.py` (**tests only**: one planted-label negative case
under `web/app/backtest/`; `SOURCE_ROOTS`, `PERP_LABEL_ALLOWED`, `DIRECTION_LABEL_ALLOWED`, `LABEL_PATTERN`
unchanged); `web/lib/__tests__/freshness-coverage-guard.test.ts` (three chart files added to `CHART_COMPONENT_FILES`);
`web/components/direction/DirectionConfigEditor.tsx` (two optional props); `web/components/shell/AppNav.tsx`;
`web/e2e/route-inventory.ts`; `api/pyproject.toml` + `api/uv.lock`.

### Strictly untouched

`api/analytics/direction.py`, `direction_sources.py`, `htf_*`, `api/analytics/regime/**` (imported, not edited),
`api/analytics/perp/**`, `api/analytics/pair_trading/**`, `api/analytics/narrative/**`, `api/data/direction_store.py`,
`api/data/perp/**`, `api/data/pair_trading/**`, `api/data/cache.py`, `catalog_store.py`, all Step 5 engine modules
except new imports of their outputs, `web/components/direction/DirectionWorkbench.tsx` and `DirectionDial.tsx`, every
other page, `deploy/**`, `.github/**`, every other tooling guard. `history.sqlite3` is never opened by Step 6 code.

### Step 6 non-goals

AI discovery, AST DSL and `ast_canonical` content, PySR, `llm_agent` / `pysr` initiators (Steps 7–8); the Zone-3
holdout vault, hash-chained promotion dossiers; Romano–Wolf stepdown; `/research` and `/workbench`; Quant Mode itself
(Step 4); any label allowance; promotion of a backtested config into the live direction model (owner confirmation
flows stay as they are); NautilusTrader Tier 2; live or paper execution (Steps 9–10); notifications; DSR- or
PBO-driven search; 18-cell joint regime tables; unbounded sweeps.

### Prerequisites before EXECUTE

Step 1 and Step 5 merged; D-40 approved; `[OWNER CHECK]` on the liquidity thresholds; clean `main` baseline.

### Hard Exit Gate (all must pass; numbers are measured)

| Gate | Test | Pass condition |
|---|---|---|
| H1 Noise sweep (negative control) | `test_noise_sweep.py` (marker, CI) | 20 seeds; synthetic seeded lake of driftless random-walk BTC daily and 1h bars over 4 years with zero-mean funding; one campaign of 64 configs per seed. The best raw trial **looks** good (median best annualised Sharpe reported), yet `DSR ≥ 0.95` in **≤ 1 of 20** seeds; median `PBO ≥ 0.35` and `PBO > 0.25` in **≥ 18 of 20**; `confidence_gate = clears` in ≤ 1 of 20. |
| H1b Planted edge (positive control) | same | A reading-conditioned drift with true daily Sharpe 0.12 over 4 years: `DSR ≥ 0.95` in ≥ 16 of 20 seeds and `PBO ≤ 0.25` in ≥ 16 of 20. Proves the gate is not vacuous. |
| H2 Immutable logging | `test_trial_ledger.py`, `test_research_worker.py` | Every job with `data_read_utc` yields exactly one trial row (completed, failed, cancelled, interrupted); `trial.recorded_utc < result_json written` for 100 % of jobs (instrumented clock); `GET` before the trial commit returns no metrics; `UPDATE` and `DELETE` on all three tables raise; a planted one-byte edit fails `verify()`; a worker killed after `data_read_utc` produces an `interrupted` trial on lease takeover; a 400-rejected spec produces none. |
| H3 Return vector | `test_trial_ledger.py` | `decode(encode(x))` is bit-identical to `float32(x)` for 1,000 random vectors incl. ±inf rejection and NaN rejection; `returns_sha256` matches; vectors of 3,000 days ≤ 12 KB. |
| H4 CPCV splits | `test_splits.py` | (6,2) 15/5, (8,2) 28/7, (10,2) 45/9, (10,3) 120/36 splits/paths; no train observation's `[prediction, evaluation]` interval overlaps any test group's span; embargo of `⌈0.01 T⌉` after every test group; each observation appears in exactly `C(N−1, k−1)` paths. |
| H5 Walk-forward | `test_splits.py` | Every train index precedes its test block minus purge; train start fixed (anchored); test blocks chronological and disjoint. |
| H6 PSR/DSR | `test_dsr.py` | Two independent implementations agree to 1e-12; `N_eff = 1 ⇒ DSR = PSR(0)`; DSR strictly decreasing in `N_eff` for fixed inputs; the §2.3 hurdle table is recomputed and recorded (diagnostic, not pass/fail). |
| H7 ONC | `test_neff.py` | Block-correlated synthetic returns with `K ∈ {1..8}` true clusters (ρ_in 0.7, ρ_out 0): `N_eff = K` in ≥ 95 % of 50 seeds per `K`; 10 identical copies of one trial ⇒ `N_eff = 1`; `N ≤ 2` rule and `n_unknown` addition exact. |
| H8 PBO | `test_pbo.py` | One config dominating every block ⇒ `PBO = 0`; generator split count `C(S, S/2)` (12,870 for `S = 16`) and equality with the purgedcv CSCV splitter; `S` reduction rule exact. |
| H9 Diagnostics | `test_diagnostics.py` | IC equals `spearmanr`; on 500 simulated AR(1) series with overlapping `h = 7` returns, 95 % HAC and stationary-bootstrap CIs cover the true mean in `[0.92, 0.98]` of cases; no forward window starts before `f_k` (planted variant raises). |
| H10 Triple barrier | `test_barriers.py` | Golden paths: upper first `+1`, lower first `−1`, both in one bar `−1` + `ambiguous`, vertical `0`, short sign flip; perturbing bars after `t_k` never changes `σ_d` or barrier levels. |
| H11 Regime masks | `test_regimes.py` + Step 5 canary harness | Decision canary zero diff for all three masks; macro composite rebuilt from lake frames equals `build_reduced_composite` bit-for-bit on a fixture where every input has a single vintage; buckets at exactly 0.85 / 1.25 / ±0.5 / SMA-equal fall as specified. |
| H12 Low-N warning | `test_report.py` + Vitest | Campaign varying a `1y` input weight ⇒ `low_n_warning = true` and `not-applicable-low-n`; varying only `1d` inputs ⇒ false; the banner renders and has no dismiss control. |
| H13 Router and isolation | `test_backtest_router.py`, `test_freshness_coverage_guards.py`, subprocess import test | `find_unregistered_page_routers(API_DIR) == []` with `backtest.py`; `models/backtest.py` carries `chart_health`; after `import api.main`, none of `polars`, `purgedcv`, `skfolio`, `sklearn`, `scipy`, `api.analytics.backtest.engine`, `api.analytics.backtest.validation` is in `sys.modules`; `trial_ledger.py` passes a stdlib-only, network-free AST check (planted third-party import fails red); no `*.sqlite3` ledger file in the repo. |
| H14 No DSR objective | `test_backtest_router.py`, AST guard | No request model has a sort or filter field naming `dsr`, `pbo`, `sharpe`; `splits.py` selection keys only on train-fold Sharpe (a planted DSR-based selector fails red). |
| H15 Web guards | `pnpm --filter web test`, Playwright | `freshness-coverage-guard.test.ts` green with the `/backtest` page and three new charts; `test_perp_label_scope.py` green with unchanged allowance lists and a new planted `"bullish"` in `web/app/backtest/page.tsx` still flagged; `DirectionConfigEditor` existing tests unchanged and green, default render identical; Playwright `backtest.spec.ts` (seeded fixtures): create campaign → submit from the editor → poll to done → report renders with `FreshnessStrip` and `ChartStatus` visible; `freshness-all-pages.spec.ts` pass count +1 page. |
| H16 Live direction untouched | e2e + unit | Across the e2e run no request hits `POST /api/direction/*`; `history.sqlite3` sha256 unchanged. |
| H17 Cancel and poll | `test_backtest_router.py`, `test_research_worker.py` | Cancel while queued ⇒ `cancelled`, no trial; cancel after `data_read_utc` ⇒ `cancelled` trial counted in `n_unknown` and `N_eff`; poll p95 < 50 ms with 10,000 trials in the ledger. |
| H18 Performance | `test_perf.py` (marker) + PC timing | Campaign of 50 trials × 4 years daily on a synthetic fixture: diagnostics + CPCV(10,2) + walk-forward + ONC + DSR + PBO (`S = 16`) ≤ 60 s and ≤ 1.5 GB RSS in the worker. |
| H19 Guards | full `api/tests/tooling_guards/` + web tests | All green; the only guard-file diffs are those listed under Touched. |

---

## Open owner checks

| # | Item | Default used |
|---|---|---|
| O1 | Macro liquidity buckets in z units (C2). | `< −0.5`, `[−0.5, 0.5]`, `> 0.5`. |
| O2 | skfolio's dependency footprint on the Windows PC (C4). | Adopted for `DenoiseCovariance` only; if the spike fails, the same Marchenko–Pastur constant-residual method is implemented in NumPy and H7 still applies. |

## Sources checked (09-12-26)

[skfolio CombinatorialPurgedCV](https://skfolio.org/generated/skfolio.model_selection.CombinatorialPurgedCV.html)
(signature, uniform `purged_size`, BSD); [purgedcv on PyPI](https://pypi.org/project/purgedcv/) (1.0.6, MIT,
Python ≥ 3.11, `prediction_times` / `evaluation_times`, CPCV, walk-forward, CSCV).
