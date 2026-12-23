# Narrative sync summary (14-12-26)

> **History (note of 23-12-26).** The Pair Trading items that this file calls pending or left open were closed on 22-12-26, when both sections had been merged (handover section 6).

Checked against `origin/main` **5d4b4b7e** (`5d4b4b7e4ab030b571f1b6d952a4dd00de466750`). Narrative slice A = PR #289, merge commit `91eb1ed5` (pre-slice-A parent `5c391563`). Slice B was planned, not built, when this sync was written (now merged, see the section 'Slice B merged (14-12-26, 1c6bb9fd)' at the end; branch `claude/narrative-onboarding-followup-b`, PLAN-B 13-12-26, read for Overview, Touchpoints and Public Contracts). Everything merged to main after slice A is Pair Trading Timetable v2 (PRs #291, #292): timeline router, seed script, web, tests; nothing in `api/data/pair_trading/**`, `api/analytics/**`, `dataset_registry.py`, `freshness_supervisor.py`, `cache.py` or the guard suites.

Row ids (S1-xx, S2-xx, ...) refer to the `## Narrative sync log (14-12-26)` section in each spec. The `l.NNN` references in the logs are line numbers of the files before this sync edit (three multi-line tags were collapsed to one line, so later lines shifted by up to 3). Status lines were not changed.

## Counts by spec and class

| Spec | Class 1 | Class 2 | Class 3 | Class 4 | Total | Edited |
|---|---|---|---|---|---|---|
| Step 1 (step-01-bitemporal-lakehouse-spec.md) | 10 | 2 | 5 | 2 | 19 | yes |
| governance-d39-d42-draft.md | 3 | 0 | 3 | 1 | 7 | yes |
| Step 2 | 3 | 2 | 2 | 0 | 7 | yes |
| Step 5 | 1 | 2 | 4 | 0 | 7 | yes |
| Step 7 | 1 | 0 | 2 | 0 | 3 | yes |
| Step 8 | 4 | 1 | 1 | 1 | 7 | yes |
| Step 9 | 0 | 2 | 1 | 0 | 3 | yes |
| **Total** | 22 | 9 | 18 | 4 | 53 | |

Checked, no narrative dependency, not edited: Step 6 (only the generic status-line tag; the narrative and pair_trading paths in its untouched list are not dependencies), Step 10 and Step 11 (generic status-line tags only).

## Class 4 items in full

### S1-07, Step 1 (step-01-bitemporal-lakehouse-spec.md)

- Where: Views table, l.231 `legacy_narrative`
- Fact on main: The glob misses `cache/narrative/coingecko_trending.parquet` (`cache.trending_snapshot_path`, depth 1, overwritten snapshot) and the JSON archive `cache/narrative/exchange/markets/<date>.json`. Every slice A feed lives outside `cache/narrative/`: spot volume in `cache/attention/{exchange_volume,coinbase_volume,kraken_volume}/<SYM>.parquet` (Binance store is named `exchange_volume`; `store.store_path` store.py:20-21), Wikipedia in `cache/attention/wikipedia/<SYM>.parquet`, venue status in `cache/attention/_status/spot_volume_last_run.json` (overwritten each run) and `spot_volume_facts_<venue>.json` (per day).
- Needed change: NEEDED SPEC CHANGE: state that `legacy_narrative` covers only `cache/narrative/*/*.parquet` plus the single trending file, and either add a `legacy_attention` view over `cache/attention/<store>/*.parquet` (columns date, value; one row per completed UTC day) or list it explicitly as out of scope. The slice A status JSON files are overwritten and must not be mirrored as series.

### S1-08, Step 1 (step-01-bitemporal-lakehouse-spec.md)

- Where: Section b3 feed table, l.364 `Upgraded Narrative feeds` (three cells)
- Fact on main: Slice A feeds on main: spot volume (3 venues, daily, quote USD, completed UTC days only, first observation wins, `store.write_series` mode `first`, so each stored day is already immutable), Wikipedia pageviews (same store, first-wins), venue status (JSON, overwrite, schema 1, not history), Wikimedia gate (`wikipedia.GATE`, 0.5 s spacing, hourly cap 300, no storage). Only Google Trends uses `replace-series` (the whole series is replaced per pull). Written by `spot_volume_refresh` and `refresh_attention`, read by Discovery. Slice B adds `attention/markets/<venue>/<date>.json` venue lists and `attention/universe_pit/<day>.parquet`, both first-write-wins.
- Needed change: NEEDED SPEC CHANGE: the three `[POST-MERGE SYNC]` cells cannot be filled as a snapshot feed because spot volume and Wikipedia are already append-only. Decide: (a) mirror them through a read-only view/mirror like `lake_ohlcv_mirror` (series e.g. `attention:binance-spot:<SYM>:1d:quote_volume_usd`), (b) snapshot only the replace-series Trends store, or (c) defer all of it. Recommended: (c) for Step 1 plus a single `[SLICE-B SYNC]` line, then (a) in a later step once slice B's PIT record exists.

### G-01, governance-d39-d42-draft.md

- Where: D-40 route enumeration, l.143-144 and the count correction, l.39
- Fact on main: `web/app/**/page.tsx` on main: `/`, `/screener`, `/equities`, `/regime`, `/bitcoin-context`, `/narrative`, `/pairs`, `/pairs/[a]/[b]`, `/onchain`, `/perp`, `/pair-trading`, `/pair-trading/pair`, `/pair-trading/timeline`, `/system` = 14. The page `/pair-trading/timeline` (`web/app/pair-trading/timeline/page.tsx`, router `api/routers/pair_trading/timeline.py`, in `PAGE_ROUTER_CONTRACTS`) is missing from the list. Slice A and slice B add no route or page (web untouched); the Timetable v2 slices (PRs #291, #292) only change the existing timeline page and add `/api/pair-trading/timeline/events` and `/ledger`.
- Needed change: NEEDED SPEC CHANGE: add `/pair-trading/timeline` to the enumerated monitoring routes and change '11 app pages + /system (plus ...)' to the 14 above. Otherwise D-40's 'D-2 intact' list would leave a live monitoring page unnamed. The Pair Trading `no_verdict` gate (api/tests/pair_trading/no_verdict.py) already covers it.

### S8-04, Step 8

- Where: Gate S8-G10, l.518 `narrative LLM tests unchanged and green`
- Fact on main: Slice A modified 8 existing and added 7 `test_llm_onboarding_*` files (15 modified and 17 added test files in total); slice B plans to extend `test_llm_onboarding_run.py`, `_record`, `_branch_guard`, `_store`, `_telegram`, `_apply`, `_bot_loop`, `_status` and add six more.
- Needed change: NEEDED SPEC CHANGE (wording): 'unchanged' cannot be asserted against a moving main. Read it as 'green, and not edited by Step 8' (Step 8 edits none of them). A test that diffs the file list would fail as soon as slice B merges.

## Slice B recheck list (DONE 14-12-26 against 1c6bb9fd; results in the section 'Slice B merged' below)

Each item names the spec rows that depend on it.

1. `api/data/attention/universe_pit.py`: file location `attention/universe_pit/<data day>.parquet`, pinned `PIT_SCHEMA` (columns data_day, written_at, schema_version, coin_id, symbol, rank, state, class, narrative_ids, probation_hits, probation_span_days, tradeable_venues, venue_status), state vocabulary (member, watching, inactive, excluded, dropped), first-write-wins, never pruned, no rebuild of a missed day. Rows: Step 1 S1-17, Step 2 S2-07, Step 5 S5-05, Step 7 S7-01, Step 9 S9-03, governance G-07.
2. `api/data/pair_trading/identity.py`: `load_registry(rows=None, *, overlay=True)` default still callable with no arguments; `registry_stamp()` returns `(path, committed (mtime_ns, size), overlay (mtime_ns, size) or None)`; committed rows win; explicit `PAIR_TRADING_IDENTITY_PATH` ignores the overlay. Rows: S1-04, S1-05, S5-06.
3. The ten freshness-key sites now using `registry_stamp()` (`screen.py`, `timeline_index.py`, `activity.py`, `pair_context.py`, `conditions.py`, `co_movement.py:296,385`, `pair.py`): numerics of `co_movement_stats` (:65-90) and `btc_exposure` (pair_context.py:60) unchanged. Rows: S2-01, S2-02, S5-01, S5-02.
4. `api/scripts/pair_trading_identity_probe.py`: `probe()` only gains keyword-only `acquire_timeout_s`; `_hyperliquid` still skips `isDelisted` (:284); the G6 fixture result is unchanged. Rows: S1-02, S1-04.
5. `api/data/pair_trading/sources.json`: `hyperliquid-perp`, `binance-usdm`, `bybit-linear` still `pending` (OD-B14). If any becomes approved, Step 5 l.346 (bars are Binance/Bybit spot) and Step 9 sleeves change. Rows: S5-06, S9-03.
6. `coin_metadata.json` and `pair_identity.json` in `llm_onboarding_overlay.FILES` under `approved_dir()`; the overlay-location test (guard file :493) still names it. Rows: S8-05.
7. `coin_ledger.py` rule version 2 and `attention/markets/<venue>/<date>.json` venue lists (Binance spot and futures, Bybit, Hyperliquid; `{venue, as_of, status, markets: [{symbol, kind, volume_24h}]}`); `tradeable_markets.TRACKED_VENUES` three venues; alias table. Rows: S1-18.
8. `cache._atomic_to_parquet(df, path, *, schema=None)`: default behaviour unchanged. Rows: S1-04.
9. `collector.series("bars")` inactive-24h skip and `_backfill` stop; bars kept. Rows: S1-19.
10. Guard suites unchanged, `llm_onboarding_gates.py` inside the `llm_*.py` glob, no new provider host. Rows: S7-02, G-05, S8-03.
11. Slice A anchors that slice B also moves (rebase the line numbers): `refresh_attention.py` `RUNNERS`, `ONBOARDING_STEPS`; `supervisor_adapters.py` untouched by B.
12. Venue-wide behaviours from slice A that B reuses (`venue_client.make_client`, `http_retry`, `venue_status`): paths `cache/attention/_status/spot_volume_last_run.json` and `spot_volume_facts_<venue>.json`. Rows: S1-07.

## Still pending Pair Trading finalization (class 2, tags kept)

S1-01, S1-10, S2-01, S2-04, S5-01, S5-03, S9-01, S9-02. Re-read `bar_store.py` (RETENTION :49, `_key` :123), `co_movement.py` :65-90 and :226-245, `pair_context.py:60`, `universe.py` and `sources.json` once Pair Trading lands.


## Owner decisions (14-12-26, 01:30 UTC)

The owner chose "Apply all three" for the open class 4 items:
- S1-07: `legacy_narrative` keeps the per-category series scope; the slice A attention feeds get a later `legacy_attention` view, not created in Step 1.
- S1-08: the "Upgraded Narrative feeds" row is deferred out of Step 1.
- S8-04: gate S8-G10 reads "narrative LLM tests green and not edited by Step 8".
G-01 (the `/pair-trading/timeline` route) was already fixed by the Pair Trading sync note in the governance draft.


## Slice B merged (14-12-26, 1c6bb9fd)

Slice B = PR #294, merge commit `1c6bb9fd`, which includes the review fixes after `755e9c96` (commit 788ffc92: discovery eligibility applies overlay exclusions only under `use_ledger`, BUSD and TUSD added to `USD_QUOTES`, onboarding settings validated after defaults resolve). Checked against a detached worktree of that commit and `git diff 5d4b4b7e 1c6bb9fd`. Eight inline `[SLICE-B SYNC: ...]` tags (Step 1: 4, Step 5: 3, Step 7: 1) became `[SYNCED 14-12-26 (slice B, 1c6bb9fd): ...]`; the five bare `[SLICE-B SYNC]` mentions inside log rows are references and were left. Each affected spec has a `### Slice B merged, 1c6bb9fd` sub-section in its `## Narrative sync log (14-12-26)`. Guard tests were not run (`duckdb` is missing in this sandbox); results come from diffs and file reads.

| # | Item | Result |
|---|---|---|
| 1 | `universe_pit` | Confirmed. `api/data/attention/universe_pit.py`; path `cache/attention/universe_pit/<day>.parquet`; `PIT_SCHEMA` 13 columns exactly as listed; states member, watching, inactive (ledger), excluded (class not normal/unknown), dropped (staged); `write()` first write wins; no prune; `missing_days()` reports only. Written by the `pit` step of refresh_attention. |
| 2 | identity | Confirmed with a nuance. `load_registry(rows=None, *, overlay=True)`; `registry_stamp()` returns `(str(path), stat or None, overlay stat or None)`; overlay ignored when `PAIR_TRADING_IDENTITY_PATH` is set. "Committed rows win" holds only for duplicate `(source_id, market)` keys and alt_id collisions; see class 4 item 1. |
| 3 | Ten freshness sites | Count differs: seven use `registry_stamp()` (screen.py:164, activity.py:87, pair_context.py:85, conditions.py:360, co_movement.py:296 and :385, pair.py:100); three are overlay-mtime edits (screen.py:82, timeline_index.py:844 and :1104). `timeline_index.py` does not use `registry_stamp()`. Numerics unchanged (`co_movement_stats` :65, `btc_exposure` :60). |
| 4 | Probe | Confirmed. `probe()` keyword-only `acquire_timeout_s` (:447); `isDelisted` skip kept, now :286 (was :284); `parse_tickers` skip :94 unchanged. |
| 5 | sources.json | `hyperliquid-perp`, `binance-usdm`, `bybit-linear` still `pending`; file differs only in two `approval_ref` strings. See class 4 item 2. |
| 6 | Overlay FILES | Confirmed. `coin_metadata.json` and `pair_identity.json` in `FILES`; overlay-location test still at guard file :493. |
| 7 | coin_ledger and venue lists | `RULE_VERSION = 2`, ledger states watching, member, inactive. Venue file `{venue, as_of, status: "ok", markets: [{symbol, kind: spot or perp, volume_24h}]}`, written only when every part of the venue succeeds. `TRACKED_VENUES = (binance, bybit, hyperliquid)`; `ALIASES` unchanged. `USD_QUOTES = (FDUSD, USDT, USDC, BUSD, TUSD, USD)` is in `venue_lists.py`, not `tradeable_markets.py` (class 4 item 3). |
| 8 | `_atomic_to_parquet` | Confirmed, `(df, path, *, schema=None)`, default unchanged. |
| 9 | Collector | Confirmed. `series("bars", *, now=None)` skips coins `inactive` for 24 h (`INACTIVE_GRACE`), fails open; `_backfill` uses it; bars kept. |
| 10 | Guard suites | Unchanged (`test_freshness_coverage_guards.py` not in the diff; anchors :419 :437 :449 :476 :485 :493 hold). `llm_onboarding_gates.py` is inside the `llm_*.py` glob. `test_llm_onboarding_branch_guard.py` was edited by slice B (not a guard suite in the Step 7/8 sense). |
| 11 | refresh_attention anchors | `RUNNERS` at :914 (was :811), includes ledger, classify, resolve_wiki, resolve_trends, venue_lists, enrichment, pit; `ONBOARDING_STEPS` at :921 has those seven; `NO_COINGECKO_STEPS = (ledger, venue_lists, pit)`. `supervisor_adapters.py` untouched. Step docs that cite line numbers in refresh_attention.py need the new anchors. |
| 12 | Venue-wide slice A paths | `_status/spot_volume_last_run.json` and `spot_volume_facts_<venue>.json` not touched by the slice B diff. |

### Class 4 conflicts from slice B (in full)

1. S1-19, Step 1 l.232 (`legacy_pair_trading_bars`). Tag assumed "overlay rows only add coins". Merged `identity._merge_overlay` (data/pair_trading/identity.py:98) also appends overlay market rows to an existing committed coin when `(source_id, market)` is absent, adds new coins whole, and skips coins whose id is a committed alt_id. Effect: partitions unchanged, so the view stays deferred and the spec body is not wrong; a later coin-to-series mapping must read the merged registry.
2. S5-06, Step 5 l.346 (and S9-03, S1-05). Tag assumed the identity overlay cannot supply a Hyperliquid mapping. `llm_onboarding_overlay._check_pair_identity` only requires a known `source_id` (any approval status), and `llm_onboarding_run.pair_identity_change` keeps any verified row with a known source. The only protection is that `sources.json` keeps the three sources `pending` and `collector.collected_sources()` requires approval plus a fetcher. Effect: Step 5 and Step 9 must gate on source approval, not on overlay contents. The claim 'bars are Binance/Bybit spot' stays true in practice.
3. Recheck item 7, `USD_QUOTES` location. Lives in `api/data/attention/venue_lists.py:31`, not `tradeable_markets.py`. No spec step depends on the module; recorded in the Step 1 log (S1-18).
4. Recheck item 3, site count. Seven `registry_stamp()` call sites plus three overlay-mtime edits, not ten `registry_stamp()` sites; `timeline_index.py` is among the three. No numerics effect.
5. Surprise, not a conflict: `tradeable_markets.py` docstring still says "Binance has no stored list yet"; the merged `venue_lists.py` writes a Binance list. Docstring only, no spec effect.

Left open: Pair Trading finalization items (class 2) as listed above; guard tests were read, not run.
