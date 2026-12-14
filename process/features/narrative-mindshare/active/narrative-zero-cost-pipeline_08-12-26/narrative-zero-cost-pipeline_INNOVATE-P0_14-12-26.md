# Zero-cost narrative pipeline: INNOVATE for P0 (Foundation)

- Phase: INNOVATE, program phase P0. Approach decisions only; no code. PLAN turns these into steps.
- Date: 14-12-26. Status: **approved** by the owner (14-12-26, 12:08 UTC) with six pins for PLAN (section "Owner approval and pins").
- Inputs: program SPEC v2.2 (READY, 09-12-26), RESEARCH v2, code read at the slice B head (PR #294, 755e9c96 = main plus narrative slices A and B, the base P0 builds on).
- Strategy (owner's order, SPEC Phase-End Gate option C, workflow): three innovate agents (sonnet), one per P0 part, then a barrier that reconciles their shared contracts (this document).
- Owner questions: none. All 17 SPEC questions are answered; nothing below changes an owner answer.

## Facts that shape P0 (found in the code)

1. **Config hash trap.** A frozen record embeds the whole Discovery config; `config_hash` is a sha256 over config plus narratives (`api/analytics/attention/signal_snapshots.py:60-66,83`), and `take_snapshot` reports `config-changed` when it differs (`:126`). Any key added to `api/data/discovery.json`, even with default values, changes the hash for the live v3 record. So **P0 does not edit `discovery.json`**: defaults live in code, and the v4 config arrives in P3.
2. **The live history gate is 90 days, not 30.** `MIN_HISTORY_DAYS = 90` (`api/data/attention/types.py:10`) applied in `registry.read_series` (`registry.py:112`); `min_history_days = 30` is the chart only (`discovery_history.py:153`).
3. **v3's early set breaks the new early-set rule** (trends, reddit, xsearch), so the rule must be opt-in for v4 and later.
4. **Evidence is optional today.** `registry._known_at_time` keeps points with no evidence row (`registry.py:78-93`), only the PC web stores write evidence, and the freezer calls `build_discovery` with `known_at_time=False` (`signal_snapshots.py:129`), so a backfilled value can reach a frozen record today (G-15).
5. **A ledger already exists.** `api/data/pair_trading/budget.py` is a per-key, file-backed, multi-process sliding-window ledger with an injected clock, a lock, and a fair queue; slice B's `venue_lists.py` and `enrichment_probe.py` already use it. The supervisor's own budget is tumbling (`supervisor_store.py:276-338`), which is the G-43 problem.
6. **The v3 freeze runs first** (launcher step 1, `run-attention-refresh.ps1:50`), before the later collection steps (G-44).

## Decisions

### Piece 1: scoring engine, Discovery config, matcher, v3 parity

| Id | Decision (chosen) | Rejected, and why |
|---|---|---|
| P0-1.1 | Per-source settings as a new per-version key `source_settings.<src>.{smoothing_k, rising_threshold_pct, breadth_floor, history_gate}`; absent means today's defaults in code; read through a new `settings_for_day(cfg, day)`; never added to the dict `weights_for_day` returns (stored in records and read by the T150 guard). | Flat top-level keys (not versioned, FR-1); a separate settings file (splits the hash). |
| P0-1.2 | Smoothing as a new pure `smoothed_change` ((mean_now+k)/(mean_base+k)-1, base+k <= 0 means none); the k=0 path keeps the original v3 expression untouched so floats stay identical. Per-source rising threshold through a lookup that falls back to the global `rising_threshold_pct`. | An optional `k` inside `_source_change` (float drift risk); smoothing the points first (changes the formula). |
| P0-1.3 | History gate as a `min_days` argument threaded into `registry.read_series` (default `MIN_HISTORY_DAYS` = 90) and `discovery_history._load`; the gate setting is a rule (`fixed:N` or `window_plus:7`, so Q4 gives 14, 37 and 90 days via min(7+window, 90)); only clean points count (see barrier B5). | Loosening 7 readers and gating in the engine (widest blast radius); an engine gate that can only tighten (cannot deliver Q4). |
| P0-1.4 | Breadth floor and not-applicable as an optional `state` on `DiscoverySource`; low-breadth and not-applicable rows are listed but never counted; not-applicable leaves the coverage denominator (`applicable_weight`); `state` is serialised only when not the default, so v3 bytes stay the same; floor 0 means off. | A new reader state in `types.State`; a wider `_coin` tuple (breaks `discovery_history.py:217`). |
| P0-1.5 | One declarative `source_catalog` (id, kind, early-eligible, late, store names, fetch side, applicability); today's tuples (`WEIGHTED_SOURCES`, `SOURCE_IMPLS`, `DEFAULT_FETCH_SIDE`) are derived from it and must equal today's, in order; validation uses `KNOWN_SOURCES`, while `fetch_side` keeps the legacy set until PL-16. | Appending to scattered tuples; declaring sources in `discovery.json` (hash trap). |
| P0-1.6 | Video group and the early-set rule (early set within the seven phase 1 to 3 slots; late set never early; groups disjoint) apply only to versions that carry `source_settings`, which is required from version 4. | Applying to all versions (rejects shipped v1 to v3); a hard "version >= 4" check. |
| P0-1.7 | New pure module `api/data/attention/coin_matcher.py` (aliases passed in, a separate loader); ambiguous coins (D-30, the 23 in `trends_keywords.json`) need a crypto context word; watching coins are matched but not scored; `effective_attention(mentions_by_voice) -> (A_eff, U, C3)` with C3 before the per-author cap and 3 or fewer voices = measured 0; the precision corpus lives in tests only, with a hold-out split; the module joins the pure-module guard list. | Logic in analytics; a new alias file. |
| P0-1.8 | v3 parity: split `_coin` into gather and a pure `_aggregate`; replay the 27 committed frozen records through `_aggregate`; plus a differential test against a verbatim copy of the v3 `_coin` and `_source_change` kept in tests, over synthetic worlds with no new keys; plus a pin that `snapshot_hash(load_config(), nsha)` is unchanged. | The existing hash test alone (does not test scoring). |

### Piece 2: request ledger, spacing rule, freeze

| Id | Decision (chosen) | Rejected, and why |
|---|---|---|
| P0-2.1 | Extend `pair_trading/budget.py` and `budget_shares.json`: one count per provider limit across supervisor, launcher, bot and Pair Trading. All new behaviour is opt-in per row. | A new SQLite ledger (grows the frozen SQLite allowlist); a table in `supervisor.sqlite3` (couples the launcher to the supervisor); a new JSON module (duplicate). |
| P0-2.2 | Keep the exact event log; add a `utc-day` calendar window (generalising `utc-month`), a per-row halt policy `halt: "utc-day"`, and a caller tag per event (`[t, weight, caller]`; old state files still load). | Fixed buckets (under-count at edges); token bucket (answers a different question). |
| P0-2.3 | A `LedgerPacer(key, weight, caller)` plugged into `http_retry.get_with_retry` as its pacer: the count is taken before every attempt, so retries and empty answers count; a refusal raises `LedgerRefused` and leaves that source partial or paused, never failing other sources. Collectors outside `get_with_retry` call `acquire`/`report` directly. | Every collector calling `acquire` itself (retries would be missed). |
| P0-2.4 | Keys are provider limits, not hosts: `monid` (3,600 s share 45 plus utc-day 200), `binance_futures_data` (300 s), `hyperliquid`, `github_graphql`, `youtube_units`, `telegram_preview`; each row carries `approval_ref`; the T-09 test asserts both the share and the documented limit. Rows are added by the phase whose source needs them; P0 ships the mechanism and its tests. | Hostname keys (Monid spans three sources). |
| P0-2.5 | Spacing rule as a pure read-time function: a point counts if its gap to the previous counted point is k x 24 h within 90 minutes (k >= 1; a skipped day stays missing); others are context only. Durations only, no clock-hour logic. Applies to new rolling sources from P1; the existing Hyperliquid volume series is not touched in P0. | Anchoring to the first point (re-anchoring after outages); a write-time gate (bakes a derived decision into an immutable store). |
| P0-2.6 | Freeze timing (Q15): the v3 freeze stays at launcher step 1, unchanged. P0 adds a `profile` parameter to `take_snapshot` and the newest-date field; the v4 shadow freeze step (last collection step, before verify) is registered in P3 with its PL-9 name, so P0 ships no dead launcher step. | Moving both freezes late (changes every future v3 record's lag); provisional plus final records (conflicts with first-write-wins). |
| P0-2.7 | Newest date per source as a top-level `sources_newest` key, aggregated from the scored rows' `as_of`, on new records only; outside `config`, so the hash and every score stay the same; readers default to absent. | Reading stores at freeze time (can report dates the scorer never used); a per-row key (changes row shape). |

### Piece 3: evidence, close archive, test baseline

| Id | Decision (chosen) | Rejected, and why |
|---|---|---|
| P0-3.1a | Evidence = the existing `_meta` sidecar (`web_evidence.py`), extended with `commit_point()` for non-density values and defaulted fields `source` and `extra{}` (holds `window_end_utc` and `counted` for rolling sources; validated; never an author or user key). `collected_at` is the commit time; the evidence row is written before the value. | A new append-only ledger per store (duplicates; `daily_facts` prunes); columns in the value parquet (changes every v3 store). |
| P0-3.1b | A per-store `EVIDENCE_REQUIRED` set, disjoint from the v3 stores: for those stores `read_series` is strict. A missing or unreadable sidecar, or a point without a row, refuses the whole series (new state `no-evidence`, shown as missing); a backfilled or late point drops that day only. A write-side guard test: no `store.write_series` for a required store outside `commit_point`. | Strict for every source (changes v3); refusing only inside calibration (frozen records stay contaminated). |
| P0-3.1c | One `StoreSpec` table in `registry.py` (name, evidence_required, known_lag_days, probe_exempt, kind) that derives `PROBE_EXEMPT`, `KNOWN_LAG_DAYS` and `EVIDENCE_REQUIRED` with today's values unchanged; a guard that every store with a `_meta` folder has a spec. | Scattered frozensets. |
| P0-3.2 | Daily close archive: a launcher step copies closed bars (date before today UTC) from `cache.read_ohlcv(sym, "1d")` for scored coins and BTC into a first-write-wins attention store `close_1d/<SYM>.parquet`, with evidence rows carrying the provider; seeding from deep history is flagged backfilled and only before the first live day; coverage per horizon over the scored coin-days from slice B's `universe_pit` (PL-17); calibration allowed at 95% or more (PL-7, K-18); the same provider at t and t+H, otherwise the label is missing; a missing close is never 0. | Hooking the screener cache or ccxt merge (RT4 risk on the screener path); a separate fetcher (duplicate traffic, can disagree with the cache). |
| P0-3.3 | Test baseline: a JSON record of per-test outcomes grouped by file (pytest `--junitxml`, vitest JSON, `tsc` and island build exit codes, commit sha, command), plus a compare script, both in the task folder, never in the repo; at each phase's EVL, new failing ids must be a subset of the baseline's and per-file passed counts must not drop; the attention subset runs twice to catch flakes. | Counts per file (hide a new failure in a file that already fails); an in-repo known-failures hook (weakens gates). |

## Barrier: shared contracts, reconciled

The three agents named the same things differently or each assumed another owned them. This is the single answer PLAN follows.

| # | Contract | Decision |
|---|---|---|
| B1 | Newest-date field name (pieces used `newest_by_source`, `sources_newest`, `newest_date_per_source`) | `sources_newest`, top-level, new records only (P0-2.7). |
| B2 | Shadow and v4 records | `take_snapshot(profile=...)`; profile absent means the live v3 record, path and name unchanged; any other profile writes under a sibling folder `attention/signals_shadow/<profile>/`, never a filename suffix (the reader globs `*_w*.json` and `v4_equal_weight` contains `_w`). Profile names and the launcher step land in P3 (PL-9). |
| B3 | Where a rolling source's window end lives | In the evidence row's `extra{}` as `window_end_utc` (P0-3.1a); the spacing function (P0-2.5) reads it there and marks points counted; the scorer consumes only counted points. No change to `SourceSeries` or `DiscoverySource` for it. |
| B4 | What the freezer reads | For stores in `EVIDENCE_REQUIRED`, the freezer and calibration always read with known-at-time on; v3 stores keep today's path, so v3 records are unchanged. |
| B5 | What the history gate counts | Only clean points: known at time, not backfilled. The SPEC's dated timeline (V-18, R9.4) already assumes live-only collection. |
| B6 | How a new source registers | Three declarations, one each: a `source_catalog` entry (scoring, P0-1.5) that names its stores; a `StoreSpec` per store (evidence, lag, probe-exempt, P0-3.1c); a ledger row in `budget_shares.json` per provider limit (P0-2.4). Dataset entries and probe records reference these by name. |
| B7 | State vocabulary | `not-applicable` (leaves the denominator), `low-breadth` (listed, adds nothing), `young` (with its count date), `no-evidence` (shown as missing); none of them is zero. The not-applicable state makes zero ledger requests. |
| B8 | Naming against the quant lake (Step 1) | Use `collected_at`, `backfilled`, `method`; never `first_seen` or `first_seen_audit` (a different Step 1 concept); keep store names stable (a rename becomes a new lake series id). The close archive sits under `cache/attention/`, inside Step 1's deferred `legacy_attention` view. |
| B9 | Parity rule for every P0 change | No edit to `discovery.json`; every new record key or row field is optional and written only when not default; the T-01 replay, the differential oracle and the hash pin (P0-1.8) cover all three pieces. |

## Dependencies before EXECUTE (operational, not owner decisions)

- **Owner probe P-10** (read-only, on the PC): how many scored coins already have 400 or more cached daily bars. It decides whether the close archive can rely on the 1d cache as it is, or whether scored coins must be added to the 1d fetch plan (a supervisor change PLAN would then add). PLAN will give the exact command.
- **Test baseline run** (P0-3.3) on the PC from a worktree, never the live checkout, at the sha P0 starts from (after slice B merges).
- **Slice B merged**: P0 builds on its `universe_pit`, `coin_metadata.json` and the ledger use in `venue_lists.py`.

## Risks carried into PLAN

| Risk | Mitigation |
|---|---|
| Hash drift from a config edit | No `discovery.json` edit in P0; the hash pin test. |
| A reader gate defaulting to 30 instead of 90 | An explicit test that the v3 default stays 90. |
| Float drift in the k=0 path | Keep the original expression; the differential oracle. |
| `budget.py` is shared with Pair Trading | All new behaviour opt-in per row; the full Pair Trading budget suites stay green. |
| Ledger file contention (up to about 1,000 events per 5 minutes for Binance futures data) | Measured in T-09. |
| Close discontinuity when the cache switches provider for a coin | The provider is stored per row; the same provider is required at t and t+H. |
| A circular matcher corpus | A hold-out split; assert zero false links, not recall. |

## Quant platform sync

Checked against the quant Step 1 spec under the owner's standing rule: no conflict. P0 adds no SQLite or DuckDB connection, keeps `cache/attention/<store>/*.parquet` with `date, value`, and maps cleanly onto Step 1's knowledge time (`collected_at`), quality flag (`backfilled`) and source version (`method`). No quant spec edit is needed for P0.

## Next

After the owner approves: PLAN for P0 (sequential, one plan agent, sonnet), then PVL, the owner gate, and EXECUTE by a worker envelope, as for slices A and B.

## Owner approval and pins (14-12-26, 12:08 UTC)

The owner approved this INNOVATE and asked PLAN-P0 to pin six items explicitly (full text: `narrative-zero-cost-pipeline_INNOVATE-P0-owner-review_14-12-26.md`, same folder):

1. **Spacing re-anchor and DST (P0-2.5).** A deterministic segment-reset rule, so one late first run cannot disqualify every later normal 07:40 Brussels run (for example: start a fresh counted segment after M consecutive out-of-band points, or when the gap exceeds the source's maximum lag; never bridge across a break). T-06 adds a CET to CEST 60-minute shift case.
2. **90-day gate math (P0-1.3).** Verify `_source_change`'s minimum point count at window 90 (90 points with an 83-day base, or 97); the gate rule must never let `read_series` pass a series that then scores None.
3. **Breadth-floor aggregation (P0-1.4, FR-3).** Pin the 7-day formula: mean daily voices, or a 7-day union of hashed voice ids kept in `extra{}`, so the same voices on 7 days cannot count as more.
4. **Close archive coverage (P0-3.2, P-10).** The read-only probe is `p10_close_coverage_probe.py` (same folder). PLAN designs for low 1d-cache coverage: a fallback to verified 1d bars from `pair_trading/bars/`, or a keyless 1d close fetch for the scored set, so the archive can reach the 95% gate.
5. **Ledger isolation and feedback (P0-2.1 to P0-2.4).** One state file per key with expired events pruned on write, never sharing a lock with Pair Trading keys; `LedgerPacer` supports post-response `report()` for `X-MBX-USED-WEIGHT-1m` and GitHub `rateLimit`; the ledger gate includes `api/tests/pair_trading/test_budget*.py`, the multi-process fairness test included.
6. **Hygiene.** `coin_matcher.py`: salted HMAC voice hashing under a neutral key, no author or user keys, no message text (AC-18); aliases also load slice B's PC-local overlays (`discovery_placements.json`, `coin_metadata.json`) and watching coins. P0-3.3 baseline artifacts live outside the git tree (under the data root or a git-ignored scratch folder), not in this tracked task folder. PL-16 (retiring the legacy fetch-side check) is tagged for P3 with the v4 `discovery.json` edit.
