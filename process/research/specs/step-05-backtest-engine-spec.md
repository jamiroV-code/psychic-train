---
name: research:step-05-backtest-engine-spec
description: "Step 5 SPEC of the quant-platform roadmap: Tier-1 vectorized Polars + NumPy replay engine in mysite-research-worker, exact causal multi-frequency clock alignment with direction.py lane parity, rejection of non-causal inputs, Hyperliquid perp accounting (Tier-0 fees, impact-spread slippage ladder, hourly funding, tiered isolated-margin liquidation, integer 3-way PnL identity), single-asset and BTC-beta-hedged baskets, and the Step 5 hard exit gate."
keywords: step 5, backtest, tier 1, polars, numpy, research worker, causal clock, t_decision, as_of, staleness, lane parity, direction.py, history.sqlite3, hyperliquid, funding, impact spread, slippage ladder, breakeven, liquidation, maintenance margin, margin tiers, pnl decomposition, beta hedge, basket, canary
date: 09-12-26
revision: r3 (09-12-26) — liquidation clamp (`max(0, ·)`, `bankruptcy_credit`) added; r2: owner review r1 (2 CRITICAL, 3 HIGH, 1 MEDIUM) patched; Q1 = A and Q2 = A decided; see "Review log"
status: VALIDATED-DRAFT (SYNCED to main 40987387, 22-12-26). Owner review r1 PASS WITH PATCHES; all six patches applied in r2. No PLAN, no code. Depends on Step 1 (VALIDATED-DRAFT, branch claude/quant-step1-specs) and on D-40 (approved 21-12-26) (governance-d39-d42-draft.md).
---

# Step 5: Tier-1 backtest engine

**STATUS: VALIDATED-DRAFT (SYNCED to main 40987387, 22-12-26)** — owner review r1 PASS WITH PATCHES (2 CRITICAL, 3 HIGH,
1 MEDIUM), all patched in r2; Q1 = A, Q2 = A. The former POST-MERGE SYNC tags were re-checked against main
40987387 on 22-12-26 and are closed; every `[STEP-1 SYNC]` tag against the merged Step 1 code, before PLAN. Owner
decisions Q1 and Q2 are recorded at the end; the r1 review findings and their patches are in the "Review log".

## Summary

Step 5 adds a deterministic, read-only replay engine, `api/analytics/backtest/`, that runs only as a job kind
(`backtest_run`) inside `mysite-research-worker` (Step 1). It replays an owner `DirectionConfig` (or a basket target
series) over history at explicit UTC decision instants `t_decision`, reading market knowledge only through Step 1's
causal reader `catalog_store.as_of`, and evaluates lanes by **calling `api.analytics.direction.evaluate` itself**, so
live and replay share one aggregation code path. Positions are filled strictly after `t_decision` (next 1h open or a
post-decision TWAP). A Hyperliquid isolated-margin perp ledger applies Tier-0 fees, impact-spread slippage (1x / 1.5x /
2x ladder, maker and taker), exact hourly funding and intrabar liquidation against tiered maintenance margin, and keeps
money in integer micro-USDC so that `Δequity = Price PnL + Funding Carry PnL + Fee/Slippage Drag` holds with integer
equality. Non-causal transforms and `mutable_warning` series are rejected before any data read. No route, page, UI,
validation statistics (CPCV/DSR/PBO), trial ledger, AI discovery or execution is in scope.

## Source hierarchy and conflicts resolved

Order: (1) code on `main` @ `916f1a5`; (2) `decisions.md`, `north-star.md`, `architecture.md`,
`api/tests/tooling_guards/`; (3) roadmap §2.1, §2.4, §6.1, §8.2–8.3 (only these sections were read). The Step 1 spec
supplies the lake interface. Where sources disagree, the higher one wins:

| # | Roadmap / request says | Higher-ranked source says | Spec follows |
|---|---|---|---|
| C1 | Direction "readings" are replayed (§2.1). | `direction.evaluate` aggregates **owner-confirmed** readings; threshold suggestions are optional (`suggestion: null` allowed, `direction.py:39-45`); D-33/D-34: nothing is auto-accepted. | Replay uses an explicit **auto-accept replay policy** (b) that exists only in the worker and is never written to `history.sqlite3`. Every contributing input must carry a suggestion rule, else `missing-suggestion-rule`. |
| C2 | Tier 1 is "wired to skfolio / purgedcv" (§2.4, §8.3). | Request: no CPCV/DSR/PBO/trial ledger in Step 5. | skfolio and purgedcv are not added. |
| C3 | Funding includes "a 0.01%/8h interest component paid to shorts" (§2.4). | Hyperliquid docs: the interest component is part of the funding rate (0.00125%/h), and the cap is 0.5%/h. | Archived rates are used as paid; interest is **never added separately** (no double count). |
| C4 | Funding uses `oracle_price` (§2.4). | `main` archives no hourly oracle price: `perp/hl_snapshot.py` stores daily BTC/ETH `metaAndAssetCtxs` only. | Hourly `oracle_px` proxy = open of the Hyperliquid perp 1h bar at the funding instant, labelled `oracle-proxy` (d2). |
| C5 | Impact notional $20k for BTC/ETH and $6k for other perps (§2.4). | `hl_impact_spread` exists only for BTC/ETH (`perp/paths.py` `SYMBOLS`, `snapshot_scan.py:32`), one value per closed UTC day, forward-only. | Slippage needs a covered spread; other coins are rejected (`impact-spread-gap`) until data exists. No extrapolation. |
| C6 | ALFRED knowledge = `realtime_start` (§2.1). | Step 1: `realtime_start + 1 day 00:00 UTC`. | Step 1 rule (it is the interface). |
| C7 | `htf_evidence` replays at 12:35 UTC (§2.1). | `htf_evidence.score_history` is `modeled_lag` only and documented as "not an as-published performance backtest" (`htf_evidence.py:1-5, 531-535`); Step 1 does not ingest HTF evidence. | `justowling_htf_bottom_evidence` is **unsupported** in Step 5 (`unsupported-source`); `modeled_lag` is a `causal=False` transform. |
| C8 | Engine computes inside the "research worker" (§2.4). | Step 1 matrix: `mysite-research-worker` **never** opens `direction/history.sqlite3`; `mysite-api` runs FastAPI and `mysite-watch-api` is its watchdog. | Engine runs only in `mysite-research-worker`. Live-vs-history parity runs in a separate manual read-only CLI (Q1 = A). |
| C9 | Liquidation formula shown as an image (§2.4). | Hyperliquid docs (retrieved 08-12-26). | Formula copied from the docs and extended with the tier deduction (d3). |
| C10 | Backtests generate directional signals. | North Star non-goal "Signal generation"; D-2; D-40 (approved 21-12-26) allows research output only on its own routes. | Step 5 renders nothing and adds no route. |
| C11 | (none) | `test_perp_label_scope.py` scans `api/analytics/` for `aggressive`, `delta neutral/delta-neutral`, `passive`, `bullish`, `bearish`. | Backtest identifiers and strings avoid those words (`maker`, `beta_hedged`); the guard needs no allowance. |

## Facts on `main` that shape Step 5

| # | Fact (verified on `main` @ `916f1a5`) | Consequence |
|---|---|---|
| F1 | `direction.evaluate(state, catalogue, now)` is pure apart from `store.digest` and `store.HistoryError`; `now` is injectable (`direction.py:70`). | The engine imports and calls it; no re-implementation of lane math. |
| F2 | Input status: unconfirmed if binding or `source_version` changed; else the source status if not `ok`; else `stale` if `now.date() − confirmed.data_day > staleness_limit_days` (`direction.py:48-68`). Lane: any non-confirmed contributing input ⇒ `stale` (if any stale) else `insufficient`; Cycle `0` ⇒ `conflicted`; horizon Cycle influence > 0 with no Cycle reading ⇒ `cycle-unavailable`; balance clamped to `[−1, 1]` (`direction.py:84-121`). | This is the **lane degradation parity** contract. No re-weighting of surviving inputs. |
| F3 | `direction_sources.closed_bars` keeps only complete calendar periods (every daily candle present, `end ≤ today`) and truncates at the last discontinuity (`direction_sources.py:43-71`); `_observation` marks a value `unavailable` unless its period is the immediately previous one and `stale` past `PERIODS[p][3]` days (3, 10, 40, 110, 380). | Replay reuses `closed_bars`, `PERIODS` and `_observation` by import. |
| F4 | Catalogue sources: `btc.{1d,1w,1m,1q,1y}.{close,change,sma12,rsi14}`, `ethbtc.1w.ratio`, `liqtide.{1m,1w}.*`, and `justowling_htf_bottom_evidence` (`staleness_limit_days=2`) (`direction_sources.py:89-161`, `htf_view.py:55-74`). | Data contract table in (e). |
| F5 | Each `history.sqlite3` event stores `payload.state`, `payload.detail` and `payload.snapshot = evaluate(state, catalogue)` (wall-clock `now`) plus `created_utc`, hash-chained (`direction_store.py`, `direction.py:221-226`). The file is private, machine-local and never committed (D-33). | Lane parity can be re-derived per event from stored data alone (G3/G4). CI fixtures are synthetic. |
| F6 | Perp history is BTC/ETH only. Funding events `funding_time_utc,rate,source_premium,collected_at_utc,origin` for Binance, Bybit and Hyperliquid; Hyperliquid is hourly from `2023-06-08` and 3/day before (`reduce.HYPERLIQUID_HOURLY_FROM`); daily rows require `as_of_utc ≥ D+1 00:00 UTC` (`daily_store.py:1-17`). | Funding and spread data exist on disk but not in the Step 1 lake until Step 1's addendum `lake_perp_mirror` (Q2 = A; now in Step 1 (b5)). |
| F7 | `hl_impact_spread = |p1 − p0| / mid × 10⁴` bps from `impactPxs` (`volatility.py:98-111`). | Per-side slippage is half the spread. |
| F8 | Pair Trading beta = cov(r_coin, r_btc) / var(r_btc) on log USD returns, pairwise deletion, `n − 1`, 80 % coverage (`co_movement.py:1-12`); pair BTC exposure `wl·β_L − (1 − wl)·β_S` (`pair_context.py:60`). | The basket hedge reuses this definition `[SYNCED 22-12-26]`. |
| F9 | `api/pyproject.toml` has pandas, numpy and duckdb, but not Polars. | Step 2 adds `polars` (`==2.2.0`, pinned in `uv.lock`); Step 5 uses it. |

## Dependencies (interfaces only)

- **Step 1 `[STEP-1 SYNC]`:** `catalog_store.as_of(series_ids, t0, *, ingest_cutoff, start=None,
  availability='observed'|'exchange_close')` (the request's abstract signature plus Step 1's `ingest_cutoff`); raises
  `MutableSeriesError` on `mutable_warning`; `CAUSAL_READERS` / `CAUSAL_MODULES` registry and canary;
  `experiments_queue` (`jobs`, leases, `ingest_cutoff` column); `research_worker` job dispatch; series grammar
  `{family}:{source_id}:{instrument}:{interval}:{field}`; `normalize_instrument`.
- **Governance:** D-40 approved (backtest results allowed on research routes only; Step 5 adds no route).
- **Data prerequisites (Q2 = A):** the Step 1 addendum dataset `lake_perp_mirror` supplies perp funding, impact spread
  and daily oracle price (data contract in (e)). Step 5 writes nothing to the lake.

---

## (a) Tier-1 engine: `api/analytics/backtest/` in `mysite-research-worker`

### Placement and isolation

- Entry: job kind `backtest_run` in `api/scripts/research_worker.py`; enqueued with
  `python -m api.scripts.research_worker enqueue backtest_run --spec <file.json>` (Step 1's CLI, insert only).
- `mysite-api` never imports the engine, Polars or NumPy-heavy modules from it (G1). No router, no endpoint. A later
  route (Step 6) may import only `backtest/spec.py`, which imports pydantic and `api.models.direction` and nothing else.
- The worker reads the lake `READ_ONLY` through `catalog_store.as_of`, writes only its job row and write-once result
  artifacts under `<SCREENER_DATA_ROOT>/research/backtests/<job_id>/` (via `cache.data_root()` and
  `cache._atomic_to_parquet` / `cache._atomic_write_json`, architecture rule 4). It never opens `history.sqlite3`,
  `supervisor.sqlite3` or `cache/`, and imports no network module.

### Modules

| Module | Role | Polars/NumPy |
|---|---|---|
| `spec.py` | `BacktestSpec` (pydantic `StrictModel`), error codes, pre-read validation (c). | none |
| `transforms.py` | Thin adapter over Step 2's one registry (`feature_pipeline`), no registry of its own; every entry declares `causal: bool` and `window='trailing'`. | NumPy |
| `data.py` | The only lake access: `decision_frame(series_ids, t0, ingest_cutoff, availability)` (registered causal reader) and `outcome_frame(series_ids, start, end, ingest_cutoff)` (realized history, d0). Returns typed `DecisionFrame` / `OutcomeFrame`. | Polars |
| `clock.py` | Decision grid, period-completeness and knowledge gates, fill schedule, lookahead assertions (b). | Polars |
| `catalogue.py` | `catalogue_as_of(t_decision)`: rebuilds catalogue entries from `DecisionFrame`s using `direction_sources.closed_bars`, `PERIODS`, `_observation` and `compute_rsi`. | pandas (same calls as live) |
| `lanes.py` | Auto-accept replay state (b); from Step V phase V-1 on it imports the rule from `api/analytics/direction_state/accept.py` + `direction.evaluate(state, catalogue, now=t_decision)`. | none |
| `signals.py` | Lane result → target; basket weights and BTC beta hedge (e). | NumPy |
| `costs.py` | Fee schedule, slippage, 6-cell ladder, breakeven (d1). | Polars |
| `funding.py` | Hourly funding replay and fallback (d2). | Polars |
| `margin.py` + `margin_tiers.json` | Tier table (versioned, `effective_from`, source URL), maintenance margin, liquidation price (d3). | NumPy |
| `ledger.py` | Integer micro-USDC ledger, identity check (d4). | NumPy int64 |
| `engine.py` | Orchestration, reference and fast paths (below). | both |
| `report.py` | `result_json` summary (≤ 256 KB) + Parquet artifacts + `run_digest`. | Polars |

### Spec (`BacktestSpec`, all fields required unless a default is given)

`kind ∈ {direction_single, basket}`; `direction_config: DirectionConfig` (the live pydantic model, ≤ 32 inputs);
`signal_lane ∈ {cycle, htf, mtf, ltf}`; `short_policy ∈ {flat, short}` (default `flat`); `degraded_policy ∈ {flat,
hold}` (default `flat`); `instrument` (Hyperliquid name via `normalize_instrument`); basket legs (e);
`period.start/end` (UTC dates); `ingest_cutoff` (int, required); `clock.decision_time_utc` (default `00:05`);
`execution.mode ∈ {next_open, twap}`, `execution.twap_bars ∈ [2, 24]`, `execution.latency_bars ≥ 0` (default 0);
`margin.mode = isolated`; `margin.leverage L`; `sizing.gross_exposure G ≤ L` (caps **total** gross notional across all
legs, BTC hedge included, (e)); `sizing.mode ∈ {compounding, fixed_notional}` (default `compounding`; `E_k := E_0` in
`fixed_notional`); `initial_equity_usdc` (default 10 000);
`liquidation_policy ∈ {backstop_forfeit, market_return}` (default `backstop_forfeit`); `funding.fallback_order`
(default `[Binance, Bybit]`). One job = one spec. **No parameter grid or sweep API** (that is multiple testing and
needs the Step 6 trial ledger).

### Reference path and fast path (bit-parity before speed)

- **Reference path:** for every `t_decision`, literally rebuild `catalogue_as_of(t)` from `decision_frame(…, t0=t)`
  and call `evaluate`. It is the oracle.
- **Fast path:** reads each series once and partitions decision instants into **knowledge epochs** (maximal runs of
  `t` in which no already-visible `(series_id, event_ts)` gains a new knowledge row). Within an epoch it computes
  bookkeeping (availability, period indices, segment starts after a break, fill schedule, ledger) vectorized in
  Polars/NumPy. **Rule V1:** every number that feeds a lane (close, change, SMA12 mean, RSI14, ratio, liqtide value)
  is produced by the **same function call on the same input slice** as `direction_sources` (e.g.
  `bars['close'].iloc[-12:].mean()`, `compute_rsi(segment)`), never by a rolling reimplementation. A revision visible
  at `τ` starts a new epoch.
- Gate G7 requires reference ≡ fast byte-for-byte. Lane evaluation is about 6k `evaluate` calls per 15 years of
  daily decisions with at most 32 inputs, so it is not the bottleneck.

### Determinism

`run_digest = sha256(canonical(spec) ‖ ingest_cutoff ‖ git commit ‖ polars, numpy, pandas versions ‖
sha256(margin_tiers.json))`. The same digest gives byte-identical artifacts (G15). Every result names its
`ingest_cutoff`, commit and parameter hash and carries `label = "hypothetical"` (D-40).

---

## (b) Exact causal multi-frequency clock

### Definitions

- `t_k = D_k + decision_time_utc` for each UTC day `D_k ∈ [start, end]` (one cadence: daily; weekly and longer lanes
  are re-evaluated daily and change only when a new period completes, exactly as live).
- `today_k = D_k 00:00 UTC` (what `build_catalogue(today)` uses).
- **Decision read:** `decision_frame(ids, t0=t_k, ingest_cutoff=C, availability=a(id))`, where `a` is
  `exchange_close` for `raw_exchange` OHLCV with `interval ≠ '-'` (explicit opt-in per Step 1 owner decision 4: only
  `backfill` rows before `first_live_mirror` use `event_ts + bar_step + 60 s`) and `observed` for everything else.
  The per-series availability is recorded in the result.

### Rules applied at every `t_k` (mechanical, all hard)

| Rule | Exact condition | Source |
|---|---|---|
| R1 Completed periods only | An observation's period satisfies `period_end_utc ≤ today_k` with every daily candle present; series truncated at the last discontinuity; value `unavailable` unless its period is the immediately previous one. | `closed_bars`, `_observation(required_period_end)` by import |
| R2 Knowledge gate | Every row used has `effective_knowledge_ts ≤ t_k` and `run_seq ≤ C`. | `catalog_store.as_of` |
| R3 Staleness | Source `stale` if `today_k − data_day > PERIODS[p][3]` (3/10/40/110/380 d); input `stale` if `t_k.date() − confirmed.data_day > staleness_limit_days`. | `_observation`, `direction._input` |
| R4 Lane degradation parity | Lane status and balance come only from `direction.evaluate(state_k, catalogue_k, now=t_k)`. | F1, F2 |
| R5 Post-decision entry | Every fill instant `f > t_k` strictly, and `f ≥ max(effective_knowledge_ts)` of every row decision `k` used. | `clock.py` assertion |
| R6 Clock vs availability | `decision_time_utc` must be ≥ the declared availability clock of every input class (e.g. `00:01` for `exchange_close` daily bars). Otherwise `clock-before-availability`. | spec validation |

Live-mirror rows carry their mirror commit time, so a `00:05` decision can find yesterday's bar not yet known. That
source is then `unavailable` for that day (true causality, not an error). The result reports the count per source.

### Auto-accept replay policy (rule mode)

At each `t_k`, for each configured input `i` (in config order):

1. `source = catalogue_k[i.source_id]`; `s = direction._suggest(i, source)`.
2. If `source.status == 'ok'` and `s is not None`, then `confirmed[i] = {reading: s, source, binding:
   direction._binding(i), confirmed_at_utc: iso(t_k), confirmation_id: digest([iso(t_k), i.id, s,
   source.token])}`. This replaces any earlier entry, which is what an owner who always accepts the suggestion
   immediately would hold.
3. Otherwise the earlier confirmation is kept (if any), so `evaluate` marks it `stale` / unavailable exactly as live.
4. `rejected = {}`. The state is held in worker memory only.

`reading_mode = recorded` (owner confirmations from history) exists **only** inside the parity CLI (G4), never in a
worker job.

### Target and fills

- `direction_single`: lane result `L = lanes[signal_lane]`. If `L.status == 'confirmed'`: target notional
  `N_k = r(L.reading) · G · E_k`, with `r(+1) = +1`, `r(0) = 0`, `r(−1) = −1` if `short_policy = short` else `0`.
  Otherwise `degraded_policy`: `flat ⇒ N_k = 0`; `hold ⇒ N_k = N_{k−1}`. `E_k` is ledger equity marked at the last
  1h close with bar end `≤ t_k`.
- Execution bars: `ohlcv:hyperliquid-perp:<COIN>:1h:{open,high,low,close}` (outcome read).
  `h₀ = first bar with open_ts > t_k`, shifted by `latency_bars`. `next_open`: one fill at `open(h₀)`. `twap`:
  `twap_bars` equal slices at the opens of consecutive bars from `h₀`. A new decision cancels unfilled slices and
  re-targets. `q_start` (position immediately before slice 0) and `N_k` are frozen when the schedule is created; every
  slice has the same `Δq = (N_k / open(h₀) − q_start) / slices`, so slices never decay geometrically. A re-target
  freezes a new `q_start` equal to the position at that moment.
- **Never on the signal-forming close:** the daily bar `D_k − 1` closes at `today_k ≤ t_k < f`. With 1h bars and
  `00:05` the earliest fill is `01:00`. `clock.assert_post_decision` raises `LookaheadError` (a hard bug, not a 400).

---

## (c) Rejection of non-causal inputs (fail closed, before any data read)

`spec.validate()` raises `BacktestSpecError(code)`. The CLI exits 2, the job ends `failed` with `error_code`, and a
future route must map it to **HTTP 400** with `{code, detail}`. Validation reads only `series_registry` metadata, never observations: it makes zero `as_of` calls (asserted).

| Code | Condition |
|---|---|
| `noncausal-transform` | Any transform with `causal=False`, or with no `causal` attribute. Registered as `causal=False`: centered or two-sided windows, full-sample normalization or ranking, interpolation, forward-fill across a gap, `htf_evidence` `modeled_lag`. |
| `mutable-series` | Any requested series whose `series_registry.vintage_class = mutable_warning` (pre-checked from the registry; `MutableSeriesError` from `as_of` maps to the same code if it ever fires at runtime). |
| `unsupported-source` | A configured `source_id` with no lake mapping (data contract in (e)), including `justowling_htf_bottom_evidence`. |
| `missing-suggestion-rule` | A contributing input with `suggestion: null` (the auto-accept policy cannot form a reading). |
| `series-not-in-lake` / `no-causal-history` | A mapped series is not registered, or has no row with knowledge `≤` `period.end`. The effective start is reported as `max(first causal observation)` per input. |
| `clock-before-availability` | R6. |
| `ingest-cutoff-required` | `ingest_cutoff` missing or greater than the newest committed `run_seq`. |
| `cross-margin-unsupported`, `leverage-exceeds-tier`, `unknown-instrument` | Margin mode ≠ isolated; `L` greater than the tier-0 max leverage for the instrument at `period.start`; normalization fails. |
| `funding-gap`, `impact-spread-gap`, `execution-bars-gap` | Raised at run time when an **open position** spans an hour with no funding coverage, no spread, or no bar. Gap ranges are listed. Flat hours need no data. Nothing is zero-filled (North Star invariant 1). |

---

## (d) Hyperliquid perpetual accounting (isolated margin per leg)

### d0. Outcome reads

Funding, impact spread, oracle snapshots and execution bars are **realized outcomes**, read once with
`outcome_frame` (`as_of(t0 = job start, ingest_cutoff = C)`). They never reach `catalogue.py`, `lanes.py` or the
target computation in `signals.py`; typed frames plus an AST import guard enforce this (G1). Sizing uses only the
ledger's own equity.

### d1. Fees, slippage, ladder, breakeven

- Fee rate `φ`: taker `0.00045`, maker `0.00015` (Hyperliquid Tier 0, base 14-day volume, verified 08-12-26). Fee =
  `|Δq| · p_fill · φ`.
- Spread `σ_d` = `hl_impact_spread` (bps) of the latest closed UTC day `d < day(f)`. Slippage rate
  `ψ = m · σ_d / 2 / 10⁴` (half-spread per side). `p_fill = open(h) · (1 + sign(Δq) · ψ)`. Slippage cost =
  `|Δq| · open(h) · ψ`. A fill notional above the impact notional (20 000 USDC for BTC/ETH) is counted as
  `exceeds-impact-notional`; it is not extrapolated.
- Ladder: 6 full replays `{taker, maker} × m ∈ {1, 1.5, 2}`. The headline cell is taker × 1. Maker cells assume the
  order fills at the reference open (fill risk is Tier 2, not modelled).
- Breakeven round-trip cost (headline cell), **first-order and uncompounded**: `T = Σ_f |Δq_f| · open(h_f)`;
  `c*_bps = 10⁴ · (PricePnL + FundingPnL) / (T / 2)`, holding the headline cell's fills fixed. It is exact only in
  `fixed_notional` mode without liquidation, where fills, Price PnL and Funding PnL do not depend on costs. In
  `compounding` mode costs change `E_k` and every later `Δq`, so `c*_bps` is reported as `first-order` (no bisection in
  Step 5). Undefined when `T = 0`; reported as `≤ 0` when the numerator is `≤ 0`; flagged `path-dependent` if any cell
  liquidated.

### d2. Hourly funding carry

- Per hour boundary `h` with position `q_{h−1}` held over `(h−1, h]`: `funding_h = −q_{h−1} · ô_h · r_h`, where `ô_h`
  is the `oracle-proxy` (open of the 1h perp bar at `h`) and `r_h` the hourly rate. Longs pay when `r_h > 0`.
- Source chain per hour: Hyperliquid event (hourly from `2023-06-08`) → `fallback_order` venues → else
  `funding-gap`. An event with interval `Δ` hours (derived from consecutive event instants, must be in `{1, 4, 8}`,
  else `FundingIntegrityError`) is spread evenly: `r_h = rate / Δ` for each hour in `(t − Δ, t]`. This covers
  Hyperliquid's pre-2023-06-08 3/day schedule and Binance/Bybit 8h events.
- Cap `|r_h| ≤ 0.005`: an archived **Hyperliquid** rate above it raises `FundingIntegrityError` (paid rates are
  already capped). Fallback-derived `r_h` is clamped and the clamp count reported. The interest component is never
  added (C3).
- Diagnostic only (not a gate): on days with a `perp:hyperliquid:<COIN>:-:oracle_px` snapshot, report
  `|snapshot / proxy − 1|`.
- `FundingPnL` is split into `funding_hl` and `funding_fallback` sub-buckets, with hour counts.

### d3. Maintenance margin and liquidation (intrabar)

- Tier table (`margin_tiers.json`, versioned by `effective_from`, source URL): per instrument a list of
  `(lower_notional, max_leverage)`. Verified 08-12-26: BTC `[0, 150M) → 40x`, `≥150M → 20x`; ETH `[0, 100M) → 25x`,
  `≥100M → 15x`. `mmr_n = 0.5 / max_leverage_n` (BTC 1.25 %, ETH 2.0 %); `ded_0 = 0`,
  `ded_n = ded_{n−1} + lower_n · (mmr_n − mmr_{n−1})`; `MM = notional · mmr_n − ded_n`. Periods before the earliest
  `effective_from` use the earliest table, flagged `tier-table-backdated`.
- **Leg state** `(q, p_avg, M)`: signed size, volume-weighted **reference** entry price (built from `open(h)`, never
  `p_fill`), and isolated margin balance. Account state adds free collateral `F`. Leg equity at price `p`:
  `E_leg(p) = M + q · (p − p_avg)`. Slippage and fees are debited from `M` once, as cash; unrealized PnL is marked
  from the reference price, so slippage is not counted twice.
- **Transitions** at a fill of `Δq` at reference `o = open(h)` (fee `|Δq|·p_fill·φ` and slippage `|Δq|·o·ψ` debited
  from `M` first in every case):
  - (i) open or add (`q = 0` or same sign): `p_avg ← (|q|·p_avg + |Δq|·o) / (|q| + |Δq|)`;
    `M ← M + |Δq|·o / L`, `F ← F − |Δq|·o / L`.
  - (ii) reduce (`|Δq| ≤ |q|`, opposite sign): `ρ = |Δq| / |q|`; realized `R = sign(q)·|Δq|·(o − p_avg)`;
    `F ← F + ρ·M + R`; `M ← (1 − ρ)·M`; `p_avg` unchanged. `ρ = 1` closes the leg (`M = 0`, `p_avg` undefined).
  - (iii) flip (`|Δq| > |q|`, opposite sign): (ii) with `ρ = 1`, then (i) for the remainder; fee and slippage are
    split pro rata between the two parts.
  - Funding: `M ← M + funding_h` (the signed cashflow of d2: a long paying positive funding lowers `M`, so its
    `liq` moves up, towards the market).
  - A fill that would need `F < 0` is cut to what `F` allows and counted (`margin-capped`).
- Liquidation price (Hyperliquid docs):
  `liq = price − side · margin_available / position_size / (1 − l · side)`, with `side = +1` long / `−1` short,
  `l = mmr` of the tier matching the position value **at the liquidation price**, and
  `margin_available = E_leg(price) − MM(price)`. Equivalent closed form used in code:
  `liq = (side · P − (E_leg(P) + ded) / n) / (side − l)` with `n = |q|`. The tier is chosen by iterating from tier 0
  until `n · liq` lies in that tier's band (monotone, at most #tiers steps).
- Order within each hour `h`: (1) settle funding for `(h−1, h]` into `M`; (2) fills at `open(h)` (transitions above);
  (3) recompute `liq` from `E_leg(open(h))`;
  (4) gap check: liquidated at `open(h)` if open is already beyond `liq`; (5) intrabar: long if `low(h) ≤ liq`, short
  if `high(h) ≥ liq` (inclusive), filled at `liq`. Within a constant-position segment `p_avg` is fixed and `M` changes
  only by funding, so `liq` is vectorized with a `cumsum` of `funding_h`.
- On liquidation: price PnL to the liquidation fill, taker fee plus `m`-scaled slippage on its notional, then
  the close follows transition (ii) with `ρ = 1` at reference `liq` (or the gap open). Let `X = M + R` be the leg's
  residual equity after the liquidation fill, fee and slippage. **Isolated loss is capped at the leg:**
  `liquidation_penalty = max(0, X)` under `backstop_forfeit` (default, conservative; nothing returns to `F`);
  `market_return` returns `max(0, X)` to `F` instead. If `X < 0` (a gap open beyond the bankruptcy price), the
  shortfall `bankruptcy_credit = −X > 0` is booked so that `F` and every other leg are untouched (the venue's
  insurance fund / ADL absorbs it), flagged `beyond-bankruptcy`. Neither amount is ever negative. Basket: all legs close at that bar (taker). Then flat until the next `t_k`. The
  position is fully liquidated even above 100 000 USDC, flagged `partial-liquidation-not-modelled`. Equity `≤ 0`
  ends the run (`ruined`).
- Bars are trade-price OHLC from the Hyperliquid perp, used as a mark proxy (`mark-proxy` flag). Wicks usually
  exceed mark extremes, which is conservative.

### d4. Integer ledger and 3-way decomposition

- Every entry `(ts, leg, kind, amount)` is computed in float64 and rounded once (`rint`, half-even) to **int64
  micro-USDC**. `kind ∈ {price, funding_hl, funding_fallback, fee, slippage, liquidation_penalty, bankruptcy_credit}`. Price entries per
  leg per hour: `q_h · (open(h+1) − open(h))`, where `q_h` is the position after the fills at `open(h)`. **Every `price`
  entry is marked against reference prices** (`open(h)`, the liquidation fill `liq` or gap open, and the last bar's
  close as terminal mark), never against `p_fill`; a liquidation bar books `q_h · (liq − open(h))` and nothing after.
  Slippage appears only as `kind = 'slippage'` = `|Δq|·open(h)·ψ`, fees only as `kind = 'fee'` = `|Δq|·p_fill·φ`, so
  Price PnL is pure zero-slippage mark-to-market.
- **Price PnL** = Σ price. **Funding Carry PnL** = Σ funding_*. **Fee/Slippage Drag** = −Σ(fee + slippage +
  liquidation_penalty) + Σ bankruptcy_credit (both `≥ 0` per entry; the credit only offsets a price loss beyond the
  isolated margin). Equity is the cumulative sum of the integer ledger. The identity
  `E_T − E_0 == PricePnL + FundingPnL + Drag` is asserted with **integer equality** per leg and in total at the end of
  every run (`LedgerIdentityError` otherwise). At every hour the float margin state is cross-checked against the
  ledger: `|(F + Σ E_leg(open(h))) − E_ledger(h)| ≤ 1 micro-USDC × ledger rows so far` (`MarginStateError`
  otherwise).
- Summary (descriptive, labelled hypothetical): the three components per ladder cell, turnover, fills, time in
  market, max drawdown, liquidations, funding hours by source, clamp counts, data coverage, and `c*_bps`. No DSR,
  PBO or CPCV (Step 6).

---

## (e) Single-asset and basket strategies

- `direction_single`: one leg, BTC or ETH (the coins with funding and spread data on `main`).
- `basket`: legs `[{instrument, weight w_i}]` with `Σ|w_i| = 1`, plus `hedge ∈ {none, btc_beta}`. The signal is a
  direction lane (target `= r(reading) · w_i · G_eff · E_k`) or `target_series`, which is registered lake series of
  per-leg target weights (none exists yet: Narrative and Pair Trading write no target weights, so the first release accepts only lake series registered by Steps 5 to 8) `[SYNCED 22-12-26]` read through `decision_frame`, optionally through a registered causal
  transform (`log_return`, `rolling_zscore(window)`, `spread(legs, hedge_ratio)`, `rolling_beta(window)`, with a
  `threshold_band(entry, exit)` rule: target `−sign(z)` when `|z| ≥ entry`, `0` when `|z| ≤ exit`, otherwise hold).
- `btc_beta` hedge: `β_i` from daily log returns of **completed** bars with knowledge `≤ t_k` over a trailing window,
  using the Pair Trading definition (F8) `[SYNCED 22-12-26]` `[SYNCED 14-12-26 (slice B, 1c6bb9fd): co_movement.py changed at :296 and :385 only (cache key uses identity.registry_stamp()); co_movement_stats :65 and pair_context.btc_exposure :60 unchanged, log S5-02]`. With `b = Σ_i w_i · β_i`,
  BTC hedge notional `= −b · G_eff · E_k` and `G_eff = G / (1 + |b|)` (with `hedge = none`, `G_eff = G`). Total gross
  notional is then exactly `G · E_k` and total isolated margin `G · E_k / L ≤ E_k`, so the hedge always has
  collateral. `b` is frozen per decision. Any unavailable `β_i` makes the whole basket flat for that decision (no
  partial hedge).
- Each leg is its own isolated-margin position (d3). Funding and spread coverage is required per leg (c).
- Universes: Pair Trading pairs and Narrative baskets (D-4) may be named as basket sources (both merged; the universe is 69 coins on 22-12-26 and is no longer limited to coins listed on Binance, Bybit or Hyperliquid, so a leg without a Hyperliquid perp is refused with `no-hl-perp`, never replaced)
  `[SYNCED 14-12-26: slice A left narrative_config.py and delisted handling unchanged on main 5d4b4b7e, log S5-04]` `[SYNCED 14-12-26 (slice B, 1c6bb9fd): api/data/attention/universe_pit.py writes cache/attention/universe_pit/<data_day>.parquet (13-column PIT_SCHEMA, first write wins, never pruned); baskets are point in time only from its first day; identity overlay merged by load_registry, log S5-05]` `[SYNCED 22-12-26]`. Pair Trading bars are Binance/Bybit spot; execution always uses Hyperliquid perp bars mapped
  by `normalize_instrument` `[SYNCED 22-12-26]` `[SYNCED 14-12-26 (slice B, 1c6bb9fd): hyperliquid-perp, binance-usdm and bybit-linear stay pending (sources.json unchanged); DIFFERS: overlay validation (llm_onboarding_overlay._check_pair_identity) only requires a known source_id, so an overlay row could name hyperliquid-perp; collector.collected_sources() still excludes it (class 4, log S5-06)]`.

### Data contract (series the engine reads)

| Use | series_id (Step 1 grammar) | Class / availability | In Step 1 lake? |
|---|---|---|---|
| `btc.*`, `ethbtc.1w.ratio` | `ohlcv:<source_id>:{BTC,ETH}:1d:{open,high,low,close}` `[SPIKE: map the Screener daily cache key and its source column to source_id]` | `raw_exchange` / `exchange_close` (backfill), `observed` (live) | yes (Step 1 b2) |
| `liqtide.*` | Step 1 b3 snapshot ids `[STEP-1 SYNC]` | `immutable_snapshot` / `observed`; causal history starts at lake go-live (first run `seeded_from_cache`) | yes, forward only |
| `justowling_htf_bottom_evidence` | none | — | no ⇒ `unsupported-source` |
| Execution bars, oracle proxy | `ohlcv:hyperliquid-perp:<COIN>:1h:{open,high,low,close}` `[SPIKE: 1h backfill depth]` | `raw_exchange` (outcome read) | yes (Step 1 b2) |
| Funding events | `funding:{hyperliquid,binance,bybit}:<COIN>:-:rate` (`event_ts` = funding instant) | `raw_exchange` (outcome) | yes: `lake_perp_mirror` (Q2 = A, Step 1 (b5)) |
| Impact spread | `perp:hyperliquid:<COIN>:1d:impact_spread_bps` | `immutable_snapshot` (outcome) | yes: `lake_perp_mirror` (Q2 = A, Step 1 (b5)) |
| Oracle snapshot (diagnostic) | `perp:hyperliquid:<COIN>:-:oracle_px` | `immutable_snapshot` (outcome) | yes: `lake_perp_mirror` (Q2 = A, Step 1 (b5)) |
| Max leverage cross-check | `universe:hyperliquid-perp:<name>:-:max_leverage` | `immutable_snapshot` | yes (Step 1 b4) |

A run's effective start is the latest first-causal-observation among its required series. Liqtide-based configs
therefore replay only from lake go-live; deep history is available for price-derived inputs only. Hyperliquid perp 1h
bars reach back at most `DEEP_LOOKBACK_LIMIT = 5000` candles (≈ 208 days) before the Step 1 backfill run, plus the
forward mirror, and Hyperliquid itself started in 2023. Real 1h-execution runs are therefore short until the mirror
accumulates history.

---

## (f) Files, non-goals and the Hard Exit Gate

### Touched (Step 5)

New: `api/analytics/backtest/{__init__,spec,transforms,data,clock,catalogue,lanes,signals,costs,funding,margin,ledger,engine,report}.py`,
`api/analytics/backtest/margin_tiers.json`; `api/scripts/backtest_parity.py` (manual owner CLI, read-only, Q1);
tests `api/tests/analytics/backtest/test_{spec,clock,catalogue_parity,lane_parity,fast_path,funding,margin,ledger,costs,basket,determinism,perf}.py`,
`api/tests/tooling_guards/test_backtest_isolation.py`, `api/tests/tooling_guards/test_backtest_canary.py`.

Modified: `api/scripts/research_worker.py` (register `backtest_run`) `[STEP-1 SYNC]`; Step 1's `CAUSAL_MODULES` tuple
(append `api.analytics.backtest.data`, one line) `[STEP-1 SYNC]`; `api/pyproject.toml` + `api/uv.lock` only if Step 2 has not added `polars` yet.
Per Q2 = A, no ingestion file is touched (`lake_perp_mirror` belongs to the Step 1 addendum). Process docs change only at UPDATE PROCESS.

### Strictly untouched

`api/analytics/direction.py`, `direction_sources.py`, `htf_evidence.py`, `htf_view.py`, `api/analytics/perp/**`,
`api/analytics/pair_trading/**`, `api/analytics/narrative/**`, `api/data/direction_store.py`, `api/data/perp/**`,
`api/data/pair_trading/**`, `api/data/cache.py`, `api/models/**`, `api/routers/**`, `api/main.py`, all of `web/**`
(including `DirectionConfigEditor.tsx`), `deploy/**`, `.github/**`, `catalog_store.py` apart from the one-line
`CAUSAL_MODULES` append, every other tooling guard. `history.sqlite3` is never written.

### Step 5 non-goals

CPCV, WalkForward, DSR, PBO, skfolio/purgedcv, trial ledger, parameter sweeps (Step 6); signal diagnostics and
triple-barrier labels (§2.2); any route, `/backtest` page or UI; AI discovery (Steps 7–8); NautilusTrader Tier 2,
ALO fill or queue simulation, latency models; cross margin, partial liquidation, ADL, liquidation cooldown; live or
paper execution (Steps 9–10); sub-hour execution; HIP-3 markets; HTF-evidence replay; changes to the live direction
engine or its history; any data ingestion (Q2 = A); compounded-breakeven bisection.

### Prerequisites before EXECUTE

Step 1 merged with the lake on, including the `lake_perp_mirror` addendum; D-40 approved; data prerequisites present for the instruments
under test; clean `main` baseline (D-28).

### Hard Exit Gate (all must pass; numbers are measured)

| Gate | Test | Pass condition |
|---|---|---|
| G1 Isolation | `test_backtest_isolation.py` | A subprocess `import api.main` leaves `polars` and every `api.analytics.backtest.*` except `spec` out of `sys.modules`; no module under `api/routers/` or `api/main.py` imports the engine; a `sys.addaudithook` run of a full job opens **no** path matching `history.sqlite3`, `supervisor.sqlite3` or `cache/` and makes no socket; AST: `catalogue.py`, `lanes.py` and the target code in `signals.py` never import `OutcomeFrame` or `outcome_frame`; backtest modules never call `direction_store.read_events/transaction/append/database_path` or any `catalog_store` writer. Each check fails red on a planted violation. |
| G2 Rejection | `test_spec.py` | One negative test per code in (c) returns that exact code; `causal=False` transform, a transform without `causal`, and a `mutable_warning` series are rejected **with zero `as_of` calls** (spy). |
| G3 Lane parity (CI) | `test_lane_parity.py` | A synthetic `history.sqlite3` in `tmp_path`, written through `direction.mutate` with a frozen clock and fixture catalogues: ≥ 200 events covering all five event kinds and every lane status (`confirmed`, `stale`, `insufficient`, `cycle-unavailable`, `conflicted`, `unconfigured`), clamping at ±1 and 32 inputs. For **100 %** of events, `canonical(evaluate(state, catalogue_from_snapshot_inputs, now=created_utc))` is byte-identical to `canonical(stored snapshot)`, through both reference and fast paths. |
| G4 Lane parity (owner PC, manual) | `backtest_parity.py --lanes` | On the real `history.sqlite3` opened via `direction_store.read_events` (`mode=ro`): 100 % of events byte-identical. The only exception is an event within 1 s after 00:00 UTC that matches with `now = created_utc − 1 s` (evaluate-then-append race), which is counted and listed. File sha256 unchanged before and after. The JSON report is kept out of git. |
| G5 Observation parity (CI) | `test_catalogue_parity.py` | Fixture cache and fixture lake seeded with the same daily bars (as `backfill`, read with `exchange_close`), ≥ 400 consecutive days including week, month, quarter and year ends, one missing day and one revision: for every `btc.*` and `ethbtc` source and every day, `(id, period, lanes, value, data_day, status, staleness_limit_days, reason)` from `catalogue_as_of(D + 00:05)` equals `build_catalogue(today=D)` bit-for-bit. |
| G6 Observation parity (owner PC, manual) | `backtest_parity.py --sources` | For every history event and every configured `btc.*` / `ethbtc` input whose lake coverage includes `created_utc`: stored `(value, data_day, status)` equals the replay 100 %. Coverage ratio reported; any mismatch fails with its event and source. |
| G7 Fast ≡ reference | `test_fast_path.py` | ≥ 200 seeded random specs over a fixture with revisions: decisions, lane JSON, targets, fills and ledger byte-identical. |
| G8 Canaries | `test_backtest_canary.py` | 7 cutoffs `c` (Step 1 selection). **Decision canary:** under Step 1 perturbations P1–P6 (knowledge `> c`), catalogue entries, lane JSON, targets and fill times for every `t_k < c` have **zero diff**. **Future-bar canary:** perturbing every row with `event_ts > c` (×1e6+1, NULL, deleted, duplicated) leaves every ledger row with `ts < c` bit-identical (`max |Δ| == 0`). Non-vacuity, each must fail red: N1 fill at the signal-forming close; N2 a reader that ignores knowledge; N3 `<` instead of `≤` on period end; N4 a centered rolling transform falsely marked `causal=True`. Never skipped; ≤ 90 s. |
| G9 Entry timing | `test_clock.py` | 10 000 randomized `(decision_time, latency, twap)` cases: every fill `f > t_k` and `f ≥` every used knowledge time; N1 raises `LookaheadError`. |
| G10 Accounting identity | `test_ledger.py` | ≥ 500 randomized runs (long/short, TWAP, liquidations, fallback funding, baskets): integer `E_T − E_0 == Price + Funding + Drag` per leg and in total, 0 exceptions. Golden: long 1 BTC for 3 h with fixed opens and rates matches hand-computed micro-USDC exactly. Golden slippage: one round trip with `ψ > 0` books slippage exactly once (Price PnL equals the zero-slippage reference run; Drag grows by exactly `Σ|Δq|·open·ψ` plus the fee difference). Margin-state cross-check holds at every hour of every run. Golden TWAP: 4 slices from `q_start = 0` to `N` give 4 equal `Δq` and final `q = N / open(h₀)`; scale-in, partial reduce and flip each match hand-computed `(q, p_avg, M, F)`. |
| G11 Funding | `test_funding.py` | Golden Hyperliquid hourly replay exact; one 8h event spread over 8 hours sums to the event amount (designed values, integer-exact); a Hyperliquid rate of 0.0051 raises; an interval of 3 h raises; no interest added (golden); an open position across a missing hour ⇒ `funding-gap`; flat across it ⇒ no error. |
| G12 Liquidation | `test_margin.py` | 10 000 random cases: the docs formula and the closed form agree within relative error ≤ 1e-12 in tier 0 and tier 1 (with deduction); the tier chosen is consistent; trigger is inclusive at `low == liq` / `high == liq`; gap-open liquidation fills at the open; flat after; `backstop_forfeit` books exactly `max(0, M + R)`. Golden beyond-bankruptcy: a gap open past the bankruptcy price gives `liquidation_penalty = 0`, `bankruptcy_credit = −(M + R) > 0`, `F` bit-identical to its pre-bar value, the account's loss on that bar exactly the leg's `M` at the bar open (in a two-leg basket the other leg's own close is booked separately and draws nothing from the shortfall), and the integer identity still holds; a planted unclamped variant fails red. Golden funding sign: a long paying positive funding over 24 h has `M` lowered by exactly `Σ q·ô·r` and its `liq` strictly **higher** (closer to the market) than with zero funding; a short paying negative funding moves its `liq` strictly lower. |
| G13 Ladder and breakeven | `test_costs.py` | All 6 cells present; with no liquidation, net PnL is monotone (taker 1x ≥ 1.5x ≥ 2x; maker ≥ taker at equal `m`); breakeven is tested on a **`fixed_notional`, no-liquidation** fixture: rerunning with `ψ = 0` and `φ = c*_bps / 2 / 10⁴` per side gives `|net| ≤` (ledger rows) micro-USDC; a `compounding` run reports `c*_bps` flagged `first-order`. |
| G14 Basket | `test_basket.py` | BTC hedge notional equals `−b · G_eff · E_k` with `G_eff = G/(1+|b|)`; total gross notional equals `G · E_k` and total isolated margin `≤ E_k` at `G = L` with `|b| > 0` (no `margin-capped` fills); `β_i` equals the Pair Trading definition on the fixture `[SYNCED 22-12-26]`; any missing `β_i` ⇒ flat; one leg liquidated ⇒ all legs closed in that bar. |
| G15 Determinism | `test_determinism.py` + PC rerun | Two runs of the same spec give the same `run_digest` and byte-identical artifacts (Linux CI, and twice on the PC). |
| G16 Performance | `test_perf.py` (marker) + PC timing | Against a **synthetic seeded lake fixture** (fixed seed; not live Hyperliquid backfill, which is ≈ 208 days of 1h bars and starts in 2023): one instrument, 2019-01-01 → 2026-11-30, daily decisions, ≈ 69 000 1h bars with funding and spread rows, 6-cell ladder: ≤ 20 s wall time and ≤ 1.5 GB peak RSS on the PC inside the worker (DuckDB `memory_limit` 2 GB); the CI fixture suite ≤ 120 s. |
| G17 Guards | full `api/tests/tooling_guards/` + `pnpm --filter web test` | All green; `test_perp_label_scope.py` unchanged and passing (no new allowance); zero changed files under `web/`. |

---

## Owner decisions (j, 09-12-26)

| # | Question | Decision (A, as recommended) |
|---|---|---|
| Q1 | Step 1 forbids `mysite-research-worker` from opening `history.sqlite3`, but live-vs-replay parity needs the real history. Where does that check run? | A separate manual CLI, `api/scripts/backtest_parity.py`, run by the owner, opens it read-only through `direction_store.read_events` and writes only a local JSON report. The worker stays isolated. |
| Q2 | Funding events, impact spread and oracle snapshots are on disk (`api/data/perp/**`) but not in the Step 1 lake. Who adds them? | A Step 1 addendum dataset `lake_perp_mirror` (`raw_exchange` funding events with commit-time knowledge, daily `immutable_snapshot` spread and oracle), so all lake writes stay in one spec and Step 5 stays read-only. |

## Sources checked (08–09-12-26)

[Liquidations](https://hyperliquid.gitbook.io/hyperliquid-docs/trading/liquidations), [Funding](https://hyperliquid.gitbook.io/hyperliquid-docs/trading/funding),
[Margin tiers](https://hyperliquid.gitbook.io/hyperliquid-docs/trading/margin-tiers),
[Margining](https://hyperliquid.gitbook.io/hyperliquid-docs/trading/margining),
[Fees](https://hyperliquid.gitbook.io/hyperliquid-docs/trading/fees).

Hyperliquid docs: liquidations (formula, `l = 1/MAINTENANCE_LEVERAGE`, margin_available, partial liquidation > 100k
USDC), funding (`position_size · oracle_price · funding_rate`, hourly, cap 0.5 %/h, interest 0.00125 %/h), margin
tiers (`maintenance_margin = notional · mmr − deduction`, BTC 40x/20x at 150M, ETH 25x/15x at 100M), margining
(maintenance = half of initial margin at max leverage), fees (Tier 0 perps taker 0.045 %, maker 0.015 %). Re-verify
`margin_tiers.json` and the fee schedule at PLAN time.

## Narrative sync log (14-12-26)

Checked against `origin/main` 5d4b4b7e (full 5d4b4b7e4ab030b571f1b6d952a4dd00de466750). Slice A = PR #289, merge commit 91eb1ed5 (pre-slice-A parent 5c391563). Slice B (branch `claude/narrative-onboarding-followup-b`, PLAN-B 13-12-26) is planned, not built, so class 3 rows describe the plan and must be rechecked after it merges. Class: 1 resolved by slice A, 2 unchanged by slice A and still pending Pair Trading or slice B, 3 affected by slice B, 4 real conflict or needed spec change. Summary and recheck list: `quant-platform-step1_09-12-26/narrative-sync_14-12-26.md`. The status line is unchanged.

| ID | Where (section, line) | Class | Fact on main | Effect on this step |
|---|---|---|---|---|
| S5-01 | Facts F8, l.61; basket hedge, l.338; Gate G14, l.421 (tags kept) | 2 | `co_movement.py` header (:1-12) definition unchanged (log USD returns, pairwise deletion, `n-1`, 80 % coverage); `pair_context.btc_exposure` still at pair_context.py:60-61. | Basket hedge may still reuse the definition; tag stays until Pair Trading finalization. |
| S5-02 | Same places, plus l.338 | 3 | Slice B changes only the freshness cache keys of co_movement.py (:296, :385) and pair_context.py:85 to `registry_stamp()`. | Beta numerics unaffected. Recheck after slice B merges that `co_movement.py` :65-90 and `btc_exposure` are unchanged. Inline `[SLICE-B SYNC]` added at l.338. |
| S5-03 | Strategies, l.334 `target_series ... [SYNCED 22-12-26]` | 2 | No Narrative or Pair Trading series is registered in the lake (Step 1 defers both). Nothing on main writes per-leg target weights. | Closed 22-12-26; per-leg target series from Narrative or Pair Trading cannot exist until a later step registers them. |
| S5-04 | Universes, l.344-347 (inline tag split) | 1 | Slice A left `api/analytics/narrative/narrative_config.py` (reads `api/data/narratives.json`) and delisted handling (S1-02) unchanged. `pair_trading/universe.py` builds its coin list from the Narrative page's own eligible list for the same snapshot (`discovery.eligibility`, `narratives.memberships`). | The slice A part of the tag is resolved: no Narrative change affects basket sources. The `pair_trading/universe.py` and bar_store partitions parts stay `[SYNCED 22-12-26]` (Pair Trading finalization). |
| S5-05 | Universes, l.344-347 survivorship and universe membership | 3 | Slice B: `attention/universe_pit/<day>.parquet` records one row per coin per data day with `state` (member, watching, inactive, excluded, dropped), `class`, `narrative_ids`, `rank`, `tradeable_venues`; `coin_ledger` becomes rolling-probation rule 2 (11 of the last 14 snapshots at rank 105 or better); an overlay class exclusion applies in both universe modes; the Pair Trading list equals the discovery eligible list with overlays and shifts when the owner flips the universe mode to `enforce`. | Step 5 assumptions after slice B: (1) a Narrative or Pair basket source is point-in-time ONLY from the first PIT day, using `state in (member)` and `narrative_ids` of that data day, never today's list; (2) the engine rejects a basket spec whose decision times precede the first PIT day (`non-pit-universe`), consistent with its fail-closed rule (c); (3) membership of a coin on a day with no PIT file is unknown, not out; (4) the current `universe.json` (14 snapshots) is not a valid history source. Recheck: column names, state vocabulary, file location, `schema_version`. |
| S5-06 | Universes, l.346-347 `normalize_instrument` and Pair Trading bars Binance/Bybit spot | 3 | Bar sources approved on main: `binance-spot`, `bybit-spot` only (`binance-usdm`, `bybit-linear`, `hyperliquid-perp` are `pending`, collect/retain/display false). Slice B keeps `hyperliquid-perp` pending and adds overlay identity rows (CoinGecko id to venue market rows, verified by the probe's rules). | The sentence 'Pair Trading bars are Binance/Bybit spot' is still true. A basket leg from a Pair Trading or Narrative coin id needs coin id -> Hyperliquid name via `normalize_instrument` plus the Step 1 universe `listed` flag; the identity overlay cannot supply a Hyperliquid mapping. Recheck whether OD-B14 changes before slice B ships. |
| S5-07 | Addendum MF-4 PIT universe, l.470 | 3 | MF-4's universe (listed, >= 60 days, active, no Hyperps/HIP-3, Top-N by 30-day notional) comes from Step 1 b4 (`universe:hyperliquid-perp:*:listed`) and bars, not from the Narrative record. | No conflict; slice B's PIT record is a separate, rank-based membership and must not be mixed into the MF-4 universe without a spec line. |


### Slice B merged, 1c6bb9fd

Checked 14-12-26 against the merged code (PR #294, merge 1c6bb9fd, includes the review fixes after 755e9c96). Merged code, not the plan. Tags above changed from `[SLICE-B SYNC]` to `[SYNCED 14-12-26 (slice B, 1c6bb9fd): ...]`.

| Item | Result | Effect |
|---|---|---|
| S5-02 | co_movement.py differs from 5d4b4b7e only at :296 and :385; `co_movement_stats` :65 and `btc_exposure` pair_context.py:60 unchanged. | Confirmed; beta numerics unaffected. S5-01 tag stays (Pair Trading finalization). |
| S5-05 | PIT record confirmed: `cache/attention/universe_pit/<data_day>.parquet`, 13 columns, `state` in {member, watching, inactive, excluded, dropped}, forward only, never rebuilt. `coin_ledger.RULE_VERSION = 2`. The review fix in `discovery.eligibility` applies `coin_class` overlay exclusions only when `use_ledger` is true. | Confirmed. Baskets are point in time from the first stored PIT day only; with `use_ledger=False` there are no overlay exclusions. |
| S5-06 (class 4) | `hyperliquid-perp`, `binance-usdm`, `bybit-linear` still `pending` (OD-B14). But `llm_onboarding_overlay._check_pair_identity` accepts any `source_id` present in `sources.load()` whatever its approval status, and `llm_onboarding_run.pair_identity_change` keeps any verified row with a known source id. `enrichment_probe.new_rows` ignores pending sources only when counting new rows. So the tag's claim 'overlay cannot supply a Hyperliquid mapping' is not enforced by the overlay code. | Class 4. Step 5 l.346 stays true in practice (bars are Binance/Bybit spot, and `collector.collected_sources()` needs an approved source with a fetcher), but the guarantee comes from `sources.json` status, not from the overlay. Step 5 must resolve the execution mapping from the committed registry or a gate on the source status, never from an overlay row alone. |

## Review log (r1 → r2, owner review 09-12-26, verdict PASS WITH PATCHES)

| # | Finding (severity) | Resolution |
|---|---|---|
| 1 | Funding sign inverted in `E_leg` (CRITICAL) | (d3): signed `funding_h` is added to `M`; `E_leg(p) = M + q·(p − p_avg)`. G12 golden: a long paying positive funding has its `liq` move up. |
| 2 | Slippage double-counted in `E_leg` and in price entries (CRITICAL) | (d3) unrealized PnL from the reference `p_avg`; (d4) every `price` entry marked against reference prices; slippage only in `kind = 'slippage'`. G10 golden. |
| 3 | Undefined margin and average entry for TWAP, partial changes and flips; `q` not frozen (HIGH) | (d3) transitions (i) open/add, (ii) reduce, (iii) flip; (b) `q_start` and `N_k` frozen per schedule. G10 goldens. |
| 4 | Basket hedge exceeds margin when `G ≈ L` (HIGH) | (a), (e): `G` caps total gross including the hedge; `G_eff = G / (1 + |b|)`. G14. |
| 5 | G13 breakeven rerun fails under compounding (HIGH) | (d1) `c*_bps` labelled first-order uncompounded; `sizing.mode = fixed_notional` added; G13 tested on a fixed-notional, no-liquidation fixture. |
| 6 | G16 2019–2026 1h benchmark impossible on real Hyperliquid data (MEDIUM) | G16 runs on a synthetic seeded lake fixture; data contract notes the ≈ 208-day 1h depth and the 2023 start. |
| — | Q1, Q2 | Both A: manual read-only `backtest_parity.py`; `lake_perp_mirror` as a Step 1 addendum. |
| r3 | Edge case (owner, 09-12-26): gap beyond bankruptcy could make `liquidation_penalty` negative or drain `F` | (d3) `liquidation_penalty = max(0, X)`, new `bankruptcy_credit = max(0, −X)` kind in Drag; G12 golden + planted unclamped variant. |

---

## Addendum MF-4: `kind = xs_factor` (approved with D-40, validated with the MF spec r1.2)

Source: MF spec (`momentum-factor_14-12-26/momentum-factor_SPEC_14-12-26.md`, r1.2) sections 5 and 8. Status: approved.
- `BacktestSpec.kind` gains `xs_factor`: a point-in-time cross-sectional long/short factor on Hyperliquid core perps
  (or Binance USD-M for validation stage 1). One job = one spec; every field from a closed grid (universe all /
  top25 / top50; grid 4h / 1d; measure `ret` / `px_to_high_28d` (with the second one lookback and skip are null; M3 only); lookback 7 / 14 d; skip 0 / 1 d; λ 0 / 0.25; construction; weights; rebalance weekly
  Saturday 01:00 / 7 tranches at **17:00 UTC** on the closed 16:00 bar; hysteresis; dead zone 0 / 0.015; gross 1.0;
  leverage per leg 2).
- Fills from the first bar opening at or after the decision on the finest grid with data (1h where it exists, else
  4h flagged `fill-4h`; stage 1 on 1d, `fill-1d`). R6 holds by construction.
- Pipeline per decision: PIT universe (listed, ≥ 60 days, active, no Hyperps, no HIP-3, Top-N by 30-day notional) →
  `panel_pipeline` (Step 2 addendum) → score `z(ret/vol) − λ·z(funding_5d)` ranked **inside** the universe →
  80/70–20/30 hysteresis per tranche (exit first, then entry by quintile, so a flip is exit + entry in one step) →
  capped inverse-vol legs (`w_cap_eff = max(w_cap, 1/k)`) → tranche mean → 1.5 % dead zone on netted weights.
- Costs: d1 constants plus a spread prior by notional bucket before contexts exist (`assumed-spread`), weekend
  spread × 2.0, maker-share 0.5 and `m ∈ {1, 1.5, 2}` ladder axes: **12 replays per trial**, headline taker × 1 ×
  weekend on. Fee table, spread prior, weekend multiplier and margin assumptions live in
  `api/analytics/backtest/xs_factor/constants.json`, whose sha256 joins `run_digest` (as `margin_tiers.json` does).
- Funding, margin and liquidation per d2–d4, each name its own isolated position. Oracle proxy on the 4h grid where no
  1h bar exists (`oracle-proxy-4h`); margin tiers per name from `max_leverage` in the context capture, else an assumed
  `max_leverage = 3` (`assumed-margin-tier`); 4h-only liquidation checks flagged `liquidation-check-4h`. Delisted names
  settle at the delisting price (proxy: last close, flagged `settlement-proxy`).
- **Amendment to (e):** for `xs_factor` only, an unavailable `β_i` drops that name from the long leg instead of
  flattening the whole basket; M2's long leg is `G_eff · E` with `G_eff = G / (1 + |b|)`.
- d0 and G1 unchanged: outcome frames never reach construction (AST guard). Ledger identity integer-exact per leg and
  tranche.
- Gates: MF spec AC-MF-17..AC-MF-24.

## Post-merge sync log (22-12-26, main 40987387)

Re-read after the Narrative and Pair Trading sections were merged. Where this log and an older sync log differ, this one
wins.

| Item | On main | Effect |
|---|---|---|
| Beta and co-movement | `co_movement_stats` and `pair_context.btc_exposure` (`:60`) unchanged | F8, G14, S5-01, S5-03 closed |
| Universe | 69 coins; coins without a Binance, Bybit or Hyperliquid market are now members, tagged with where they trade | Basket legs need a Hyperliquid perp, else `no-hl-perp` |
| Source approval | Hyperliquid bars pending in `sources.json` (Pair Trading display only) | Research use rests on D-39, D-40 and momentum Q6; not a gate for this step |
| CI | xdist, two shards | Timing gates (G8, G16) use the `timing` marker and the `-n 0` step from Step 1 |

Every `[SPIKE]`, `[PLAN VERIFY]` and `[STEP-n SYNC]` marker left in this spec is a check that the PLAN of this step runs
itself (step zero), against pinned versions or the merged code of an earlier step. If one fails, the fallback in the text
applies; where the text names none, the PLAN takes the stricter option and records it. None is a question for the owner.

## Step V (approved 23-12-26): what changes in this spec

Step V (`step-V-direction-model-spec.md`, r3.1, final) builds on this step. Where this section and older text differ, this section wins. No PLAN and no build
follows from it without the owner's go.

| Point | Change |
|---|---|
| One rule for "accept" | The rule under "Auto-accept replay policy" does not change. Phase V-1 comes after this step and moves it to `api/analytics/direction_state/accept.py`; `lanes.py`, the live job, the replay and the preview all import it from there. Gate V-G1 compares them byte for byte and refuses a second copy. |
| New kind `trend_book` | `BacktestSpec.kind` gains `trend_book` with phase V-4: long or flat, on a panel of coins, for the campaigns T, C and K only. Its own folder `api/analytics/backtest/trend/`, as MF-4 did for `xs_factor`; the hash of its `constants.json` is part of `run_digest`. Every combination of fields that the Step V spec does not name is refused (`unregistered-combination`). |
| Unchanged | The kinds, costs, funding, margin and gates of this step. Fills keep to the first bar that opens after the decision (`fill-4h`, `fill-1d` where nothing finer exists). |
