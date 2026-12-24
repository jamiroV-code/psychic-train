---
name: plan:step-r-r1-audit
description: "Step R phase R1: Write-Audit-Publish audit before the cache writes of provider data (audit_batch), series semantic classes on DatasetSpec, the b3 checks, daily audit counters and sub-source rows in supervisor.sqlite3, the creator_disabled vs broken split, and a seeded incident corpus. Backend only; no UI, no second sources, no LLM."
date: 22-12-26
status: corrected 24-12-26 after the deep check, repaired after two rounds of the plan check (D-53); Gate line written 24-12-26; EXECUTE waits for PR 360 and the owner
metadata:
  node_type: memory
  type: plan
---

# Step R, phase R1: audit and invariants - PLAN

**Date**: 22-12-26, corrected 24-12-26  
**Status**: corrected 24-12-26, repaired after two rounds of the plan check (D-53). Gate line written 24-12-26; EXECUTE waits for PR 360 and the owner  
**Complexity**: COMPLEX (about 11 to 13 h, 12 steps, two additive store tables, one new dependency)

Spec: `process/research/specs/step-R-data-reliability-layer-spec.md` r3.6 or newer (sections b, d8, e, h); r3.5 still drops unclosed bars, so until
r3.6 is there this plan wins over b1, b3, b4 and b5. Decision: D-48. Written against `main` at `740ef160` (24-12-26). Order: R1 first, so that the audit protects Step 1's append-only lake from day one.

**Why corrected.** On 24-12-26 this plan was tried out in a throwaway copy of `main` and against all data on the owner's PC. The first
version would have refused nearly every price update: it quarantined a batch that ends in a bar that is still forming, and 19 of 19 pairs do on
15m and 1h. The list of changes with the measurement behind each: `deep-check-corrections_24-12-26.md`, part A. The first version stands
beside this file with `_before-24-12` in its name.

**Repaired after the plan check.** A fresh session tried the corrected version and found 14 points, and two more in a second round, no decision among them
(`r1-plan-check-findings_24-12-26.md`). All are in the text now. The repairs that change behaviour were tried in the throwaway copy. The equity,
LiqTide and on-chain writes were tried last (24-12-26, evening): they work as written, and the stock prices needed one rule more, a volume in every row
(coverage table, A20). Three rules go further than the check proposed, because its wording did not hold when tried:
the malformed newest value and two rows with one time (P2), and the MAD over hours with a trade (P7). One is new: `stuck` only for markets that never
close (P8).

## Overview

A wrong value that is well-formed (a 100x unit shift, a stuck feed, a challenge page parsed as data) is written to the cache today and reaches
pages. Validation exists at four call sites (`fred_adapter.py:201`, `defillama_adapter.py:147`, `supervisor_adapters.py:1538,1552`) and checks
shape only; no price feed has one. A failed validation is dropped silently. R1 puts one audit in front of the writes of provider data, refuses
what is malformed, counts every verdict, and keeps the last good value.

## Scope

In: `audit_batch`, series classes, the b3 checks that need no second source, daily counters, sub-source rows, the `creator_disabled` split in
the backend, the incident corpus, and wiring at every write in the coverage table below.

Out (later phases): second sources and the cross-venue half of "stuck" and "jump" (R2); UI, status API, SLO tables, digest (R3); any LLM (R4a);
sandbox PRs (R4b); the lake writer's own call (Step 1 PLAN). No lake column or `quality_flag` change. No file under `api/data/attention/`.

## Decisions taken in this plan (owner may override before EXECUTE)

| # | Decision | Why |
|---|---|---|
| P1 | Two modes per check id. `contract` and `soft-403` start in `enforce`; `unit-shift`, `jump` and `shrunk` in `shadow` (counted, written). A check moves to `enforce` in its own PR, and `unit-shift` only once the owner can accept a real change of unit without touching files | Replay on the PC, 24-12-26: the contract refuses 0 of 59,772 crypto bars and 0 rows in every other store; unit shift 0 false hits, except RRPONTSYD (P5) |
| P2 | **A bad row is refused alone.** More than 3 rows and more than 5 % bad, nothing left, missing columns or a challenge page refuse the whole batch. **So does a malformed newest value** of a series by date or of a feed that overwrites its file (FRED, DefiLlama, LSE, DXY, ETF flows, on-chain); `audit_batch` knows them by `timeframe is None` or `full_history=True`; a row dated after now does not count as the newest. Every row is judged, two rows with one time as well: the malformed one never comes into `accepted`, or the writer's `keep="last"` could store it. The stored row of a refused time comes from `ctx.history` and goes back into `accepted`, unless an accepted row has that time. Callers write and return `verdict.accepted`; when nothing is refused it is the input frame itself | FRED, DefiLlama, LSE and DXY overwrite the file, so a refused row would otherwise erase a good one. One broken old bar may not stop a coin's prices. A FRED file written without its newest value looks fresh for six hours, and the next run would say `ok` without asking again (tried) |
| P3 | **The page caches keep the bar that is still forming.** Refused is only a bar that opens later than `now_utc` + 120 s. `closed_only=True` leaves unclosed bars out; only the lake writer of Step 1 uses it | Pages show the current bar. Spec b3 says "dropped", never quarantined |
| P4 | Unit shift has two tests. Overlap: at least 3 common times, the median ratio new/stored over the last 24 of them, zeros left out. Newest: each value from the last stored time on, against the median of the last 24 stored values. Hit: within 0.08 of 10^k, k = ±2, ±3, ±6, ±9. Fewer than 24 stored rows: not judged | A feed that sends its whole history changes all of it at once; a median inside the batch cannot see that |
| P5 | RRPONTSYD (in billions, near 0 with quarter-end peaks) gets the overlap test only, plus a declared range of 0 to 10,000. Units of Treasury (millions) and NY Fed (dollars) come with R2, ALFRED with Step 1 | 22 false hits of the median rule on the PC, all on this series |
| P6 | The scope of a shift is decided at the end of the run and is the recorded check id: `unit-shift-provider` when at least 3 instruments of one provider were judged and all judged ones shifted, else `unit-shift-ticker` (L3). A coin with too little history is not judged and does not count. The instrument is the part of the sub-source id before the first `/` | One `audit_batch` call sees one ticker, and one coin on four timeframes is not a provider |
| P7 | Jump: 1h closes only, closed bars from the last stored one on, 8 rolling MADs over 168 h. The MAD is taken over the hours with a trade (return not 0), at least 48 of them, and is never set below 0.1 %. Counted as `unverified-extreme`, written | R2 brings the second source. Judging every re-read would count one jump all day. With the hours without a trade in it the MAD goes to 0: 67 to 400 hits per 1,000 hours on made-up prices of a quiet coin, 0 to 10 this way |
| P8 | Stuck is the existing `freshness.is_stale` on the last stored bar, only for bars that trade day and night (crypto, Hyperliquid's equities): the sub-source becomes `warning` with reason `stuck`. Nothing is quarantined. A stored `1w` bar (Hyperliquid's equities) is too old after 7 days and 900 seconds, as in `TickerSnapshot.facts`; `is_stale` is not used for it. This is the one rule for "too old" in P14 as well. LSE and ECB bars and series by date are not judged for it; their pages keep their own rule | There is no bad batch to refuse. The cross-venue half is R2. `is_stale` would call every LSE ticker stuck from Sunday to Monday night, and a weekly FRED series nearly always; it judges `1w` by the daily limit, so a real weekly bar would be stuck from Wednesday to Monday (all tried) |
| P9 | `shrunk` (new, shadow): a feed that sends its full history (FRED, DefiLlama, LSE, DXY) returns fewer than 90 % of the stored rows | b1 "the last good value stays" and invariant 1, "never a silently shortened lookback" |
| P10 | `DatasetSpec.series_classes: tuple[tuple[str, SeriesClass], ...] = ()`. The key is a column (bars) or a series id (one-value feeds); `classes.columns_for(dataset_id, series_id=None)` gives the mapping for the context | WALCL is `stock_macro`, DTWEXBGS `price_level`: one dataset, two classes |
| P11 | Counters, not one row per call: `audit_results` holds one row per dataset, sub-source, UTC day, check and verdict, with `hits`, first and last time. Written once per run, in one transaction | About 17,000 to 20,000 audits a day on the PC |
| P12 | The run is found through a `ContextVar`, opened once in `freshness_supervisor._call_handler` (:124). Outside a run (page reads, scripts) the checks work the same and the verdict goes to the log. Inside a run the run's dataset id is recorded; the series class is looked up by the dataset that the write site names. **Recording, the quarantine payload, closing the run and `write_subsources` never raise: they log and go on. An exception of the handler itself is passed on unchanged** | The write sites have no store handle; `_call_handler` is the one place both the direct and the pool path pass. A locked store at the end of a good run gave `unavailable`, an alert and a failure on the breaker (tried) |
| P13 | Quarantine: the first refusal per sub-source, check and day writes one bounded payload (`malformed-payload`, or the new reason `soft-403`); repeats only count. `unit-shift` is the second new reason, for later. `schema-drift` and `unit-mismatch` keep their "never clears by itself" rule | A feed that fails every 3 minutes would fill the 64 MB store |
| P14 | A refused batch counts as a failed pair or series, as a failed fetch does today. Single refused rows leave the dataset `current` and make only the sub-source `warning`. **But when rows were refused and the last bar left is too old (P8), the pair counts as failed** (note `audit:contract`). Series by date: see P2 | `warning` on `screener_ohlcv` blocks `pairs_cointegration`. Without the second rule `btc_1d` stayed `current` for 25 days while every new bar was refused; with it from the third day on it does not (tried) |
| P15 | Both tables are additive (`CREATE TABLE IF NOT EXISTS`); `SCHEMA_VERSION` stays 1; no new SQLite opener | The store refuses a file with a higher version, so a bump would break a revert |
| P16 | Pandera 0.37.1, exact pin: one `DataFrameSchema` per frame shape with one whole-row check that returns the row mask. The mask functions are plain numpy. Fallback without Pandera if the PC import takes over 2 s or 50 MB | Measured on 1,000 rows: 0.5 ms; `DataFrameModel` 2.3 ms |
| P17 | `turned_off_manual` and `turned_off_cascade` map to `creator_disabled` in `reliability.status.data_state()`; they never reach `record_fault`, the breaker or the audit. The UI keeps its labels until R3 | "Owner switches never alert" is a backend property |

## Coverage: every write of provider data

| Dataset | Audited before this write | Sub-source id | Contract besides time |
|---|---|---|---|
| `screener_ohlcv`, `btc_1d`, `eth_1d` | `ccxt_adapter._fetch_one`: one call after `_raw_to_df` (:649), when something came in, before :659 and :684, with the adapter's own `_now()`. Weekly :584 is derived | cache key and timeframe, so `X@gate/1h` stands apart from `X/1h` | OHLC order, prices > 0, volume ≥ 0 or empty |
| `equities_bars` | `equities_hyperliquid._refresh_ticker` after the numbers are read and before its own `dropna` (:169), which then finds nothing left to drop; refused: `error="audit:<check>"`. `lse_adapter._publish_daily` and `equities_prices.refresh_synthetic`, both `full_history`; refused: the existing reason `bad-payload`. Weekly from the accepted daily bars | `<ticker>/hyperliquid/<tf>`, `<ticker>/lse/1d`, `DXY/ecb/1d` | same, but a row with an empty volume is refused too: `_capture` and `read_cache_pair` drop a whole stored file for one empty volume |
| `fred_liquidity` | `fred_adapter.fetch_series` (:201 to :207), `payload_head` = first 4 KB, `full_history`. The call stands outside the parse: when parsing fails, `audit_batch` gets an empty frame and `payload_head`. Refused: `stale`, as after a failed fetch | series id | finite; balances ≥ 0, DTWEXBGS > 0 |
| `defillama_stablecoins` | `defillama_adapter.fetch_stablecoin_supply` (:147 to :153), the same way; `_fetch_with_backoff` hands up the head of a body that is not JSON | `stablecoin_supply` | ≥ 0 |
| `liqtide` (ETF flows) | `etf_flows_adapter.fetch_btc_spot_flows` before `merge_into_cache`; its own challenge markers stay. `run_liqtide` makes this call, once a day. Refused: the day's attempt is recorded as `audit:<check>`, so the flows are `stale` that day | `farside/btc_spot` | finite; negative flows are normal |
| `liqtide` | `liqtide_adapter.fetch_latest` before `write_liqtide_payload` (:216) and the raw copy | `latest` | `tide_score` in -1..1; `tide_value` in 0..100 or empty; other metrics finite or empty |
| `onchain_growth` | `snapshot_chain_growth._merge`; a refused batch gives `ok=False`, reason `audit:<check>` | `SeriesSummary.key` | ≥ 0 |

LiqTide keeps the first answer of a day for good, and the on-chain archive never corrects a value older than 14 days: a wrong one there is permanent.

Not audited in R1, each with its reason in the guard test: `htf_evidence` (own store that refuses bad values); `perp_positioning` (own store, but it
refuses only what is not a finite number: a price or open interest of 0 or below still comes in, R2 closes that); the history series inside LiqTide's
raw copy (R2); `lake_hl_*` and `portfolio_hl` (raw copies; the lake audits on ingest); `narrative_proxies` and `attention_*` (narrative thread, F10);
`pair_trading_*` (own process, `observe_only`, joins with R2); derived datasets, `regime_composite` among them; `gh_snapshot_sync` (nothing calls it
since D-36: it keeps its two shape checks and gets a retirement-ledger row).

## Touchpoints

| File | Change |
|---|---|
| `api/data/reliability/{__init__,classes,contracts,checks,audit,status}.py` | New. Pure functions, except the run scope in `audit.py` |
| `api/data/dataset_registry.py` | `series_classes` with validation; values for every audited dataset |
| `api/data/supervisor_store.py` | Tables below; `add_audit_counts(rows)`, `prune_audit_results(retention_days=90)`, `write_subsources(dataset_id, rows, *, known_ids=None)`, `list_subsources(dataset_id)`; `EXPECTED_TABLES` 9 to 11 |
| `api/data/staging_quarantine.py` | Two reasons (P13); the prune is called beside `prune_events` (:353) |
| `api/data/freshness_supervisor.py` | `DatasetRunResult.subsources`; `_coerce_result` (:94) passes it on; `_call_handler` (:124) opens the run and merges its verdicts into `subsources`; `_finish_job` (:1011) writes the rows |
| `api/data/supervisor_adapters.py:113,197,263,292,495,607` | The six partial paths fill `subsources`, on failure and on full success; a result with note `audit:<check>` counts as failed |
| `api/data/ccxt_adapter.py`, `equities_hyperliquid.py`, `lse_adapter.py`, `equities_prices.py`, `fred_adapter.py`, `defillama_adapter.py`, `etf_flows_adapter.py`, `liqtide_adapter.py`, `api/scripts/snapshot_chain_growth.py` | Wiring, as in the coverage table |
| `api/pyproject.toml`, `api/uv.lock` | Pandera (P16); the `override-dependencies` of PR #347 stay |
| `api/tests/data/reliability/`, `api/tests/fixtures/reliability_incidents/`, `api/tests/tooling_guards/test_audit_coverage_guard.py` | New |
| `test_supervisor_store.py:104-105`, `test_quarantine_staging.py`, `test_logbook_and_hardening.py`, `test_ccxt_tail_fetch.py`, `test_ccxt_fallback.py`, `test_equities_hyperliquid.py:20`, `test_lse_adapter.py` (all under `api/tests/data/`) | 11 tables; new reasons; a version 1 file gains both tables on open; refused tail; audited fallback bars; the high of `FixtureExchange` follows its close; an empty volume |
| `process/context/`: `decisions.md` (D-48, and D-50 because of the ledger rows, word for word), `north-star.md` (D-48 is half in force: R1), `current-state.md`, `retirement-ledger.md` (new: shadow mode, `gh_snapshot_sync`), `planning/big-upgrade-map.md`; `process/MASTER-PLAN.md` row P18 | Documents of a build PR, within the D-12 sizes (`current-state.md` 8,000 and `MASTER-PLAN.md` 19,000 bytes) |

```sql
audit_results(dataset_id, subsource_id, day_utc, check_id, verdict, hits, first_utc, last_utc, last_run_id,
              PRIMARY KEY (dataset_id, subsource_id, day_utc, check_id, verdict))      -- UPSERT adds to hits
dataset_subsources(dataset_id, subsource_id, status, reason, last_bar_utc, detail_json DEFAULT '{}', updated_at_utc,
                   PRIMARY KEY (dataset_id, subsource_id))
```

`write_subsources` updates the rows it gets. A full run (no `ctx.symbols`) also passes `known_ids`, every planned id with the skipped ones, and only ids
outside it are deleted. So a pair that was skipped because it is fresh keeps its row. A run without sub-sources and without an audit leaves the rows alone.

The run scope keeps the worst verdict per sub-source. `_call_handler` merges it into `subsources` before `_finish_job`, also for feeds whose result has no
note (FRED); a handler that reports no sub-sources (DefiLlama, LiqTide with the ETF flows) gets one row per audited sub-source. Single refused rows do
not set the note, except when the last bar left is too old (P14). A row is a planned pair (`X/1h`): the verdict of a fallback provider (`X@gate/1h`) counts for the coin
before the `@`. The reason `audit:<check>` goes away when that sub-source was audited again and passed, not when a run served it from its cache.

| Sub-source | Status | Reason |
|---|---|---|
| Good answer | `current` | - |
| Last stored bar too old | `warning` | `stuck` |
| Rows or batch refused | `warning`; `unavailable` when nothing is stored | `audit:<check>` |
| Fetch failed | `warning` when something is stored, else `unavailable` | the fetch status |

## Public Contracts

```python
audit_batch(dataset_id: str, df: pd.DataFrame, ctx: AuditContext) -> AuditVerdict
AuditVerdict(verdict: Literal["pass", "shadow_fail", "refused_rows", "quarantine"], reasons, accepted)
AuditContext(*, provider, subsource_id, now_utc, history=None, timeframe=None, time_column="timestamp",
             series_classes=None, payload_head=None, closed_only=False, full_history=False)      # keyword only
audit_run(store, dataset_id, now_utc)     # context manager; a process outside the supervisor opens it itself
```

- Never raises: a fault inside the audit gives `pass` with reason `audit-internal-error`, counted (open on audit bugs, never on data). See P12 for the store.
- Times may be UTC, naive or ISO dates; they are read as UTC. `escalate` is never returned: it is what the run
  records for a refused shift of one ticker (P6, only in `enforce`).
- Frozen at merge for Step 1: the verdict names and the meaning of the fields. New optional fields may be added.
- A refused price batch returns the stored bars, their old `fetched_at`, note `audit:<check>` and `_tail_status(cached)`; with an empty cache
  `unavailable`, because `fetch_ohlcv` only then tries the fallback providers. With an explicit `since` it is `unavailable` too, or `backfill_pairs_universe.py`
  would go on to the next page and leave a hole. The `Status` literal is unchanged.
- `/api/system/status` and `/api/freshness/*`: unchanged. Sub-sources are stored, not served (R3).

## Blast Radius

Backend only: nine write paths, the result type, two tables. Risks: (1) a false refusal hides a live value: only malformed rows are refused, the
replay found none, and the live check below is the last net; (2) a revert leaves two harmless tables; (3) time: about 7 ms per audit (1,000 rows
against 1,000 stored ones, idle container), about 35 audits per screener run, so roughly 0.3 s on 16.7 s; (4) `sync-main.ps1` runs `uv sync --frozen`, so the lock must hold Pandera.

## Phase Completion Rules

Each step is done when its failing test was written first, now passes, and is in its own commit. R1 is done when A1 to A20 hold, the full api suite
and the CI checks pass on the exact head SHA, the review of a fresh session is fixed (D-53), and the live check after the merge is good.
Post-phase testing follows `process/context/tests/all-tests.md` (router: `process/context/all-context.md`).

## Implementation Checklist (failing test first, one commit each)

1. `classes.py`, `series_classes` on `DatasetSpec` with its values.
2. `contracts.py` (Pandera, lock), row mask per frame shape; import time and memory recorded in the report.
3. `checks.py`: soft-403, unit shift (P4, P5), jump (P7), shrunk (P9). Pure tests per check, with the spec's negative cases.
4. Both tables, `add_audit_counts`, `write_subsources`, the prune, the two reasons.
5. `audit.py`: `audit_batch`, `accepted` with stored rows put back, `audit_run`, scope of a shift, quarantine once a day.
6. Run scope in `_call_handler`; `subsources` through `_coerce_result` and `_finish_job`.
7. Wire `ccxt_adapter`. First test: a tail that ends in a forming bar is written byte for byte as before. Then A19.
8. Wire the three equity writes. `FixtureExchange` sends a close above the high, so 8 existing tests in 4 files fail first. Let its high follow its close; no expectation changes.
9. Wire FRED, DefiLlama, ETF flows, LiqTide, on-chain. The challenge page is tested through `fetch_series`, not only on the pure check.
10. `subsources` in the six partial paths; `data_state()` (P17).
11. Incident corpus and coverage guard.
12. Full api suite, documents, report.

## Acceptance criteria (spec h, R1 row)

| ID | Criterion |
|---|---|
| A1 | Every check has at least one pass and one fail fixture test |
| A2 | Injected 100x, 1e-3x and 1e6x on a `price_level` series: `shadow_fail` in shadow, `quarantine` in enforce; also when the whole history changes at once |
| A3 | A 100x spike in volume, a −45 % price move, a negative ETF flow and an RRP quarter-end peak pass. A coin without a trade in 40 % of its hours gives no more `jump` hits than one that always trades |
| A4 | A shift on one of at least 3 judged tickers gives `unit-shift-ticker` (recorded as `escalate` in enforce); on all of them `unit-shift-provider`, also when a new coin with 5 bars stands beside them. One ticker on four timeframes is never provider-wide |
| A5 | Weekend bars of an alt with zero volume and equal prices are not `stuck`; nor is an LSE ticker on a Sunday, a weekly FRED series, or a weekly Hyperliquid equity bar on a Friday |
| A6 | A dataset that is turned off gives no `record_fault`, no breaker failure, no audit row |
| A7 | A refused batch leaves the cache byte-identical and writes one `quarantine_log` row; five repeats the same day write none |
| A8 | 11 tables, `user_version` 1, SQLite openers 7, DuckDB openers 2 |
| A9 | `audit_batch` on 1,000 bars with 1,000 stored ones: the best of 20 runs is recorded, target 10 ms; the test fails above 30 ms (CI runs other tests beside it) |
| A10 | Corpus: each incident gives its expected verdict. For the two partial incidents that is the sub-source row |
| A11 | No change under `api/data/attention/`, no lake column, no live provider call in any test |
| A12 | A partial run of each of the six handlers leaves one row per sub-source; a targeted run leaves the other rows alone; a full run that skips most pairs keeps their rows and removes only ids that left the list; an `audit:` reason survives a run from the cache |
| A13 | A tail that ends in a forming bar is written byte-identical to `main` |
| A14 | One malformed bar in a batch, not the newest: only that bar is refused, its stored value stays, the new bars come in; same for a feed that overwrites its file. Two rows with one time, one of them malformed: the good one is written, in either order |
| A15 | An empty cache with a refused batch gives `unavailable`, and the next provider is tried; so does a refused batch with an explicit `since` |
| A16 | 40 re-reads of one jump count it once; 6 refusals of one bar make one row with `hits` 6 |
| A17 | The coverage guard fails when an enabled dataset is neither audited nor on the exempt list, or when a new module calls one of the audited write functions |
| A18 | An exception inside the audit still writes the data and counts `audit-internal-error`. A store that fails while recording, while keeping the payload, when the run closes or in `write_subsources` leaves the result of the run as it was; an exception of the handler is passed on |
| A19 | Newest values refused. Bars that trade day and night: the pair counts as failed as soon as its last bar is too old (P8); one refused bar that is still forming leaves the dataset `current`. FRED: status `stale`, file byte-identical, and the retry asks the provider again |
| A20 | One LSE row without a volume, old or newest: the stock's daily history can still be read and no good row is lost. On `main` the refresh says `ok` and none of the 127 days can be read back |

Corpus (`api/tests/fixtures/reliability_incidents/<id>/`): `gdelt-timespan`, `l2beat-partial`, `narrative-proxies-partial`, `gbp-gbx-100x`, a
challenge page, a FRED history in another unit, and normal data that must pass (A3, a forming tail). Payloads carry no key, no account
address and no IP address: the repository is public.

## Verification Evidence

| Gate / Scenario | Strategy | Proves |
|---|---|---|
| `uv run --project api pytest api/tests/data/reliability -q` | automated, fixtures only | A1 to A5, A9, A10, A14, A16, A18, A19 |
| `uv run --project api pytest api/tests/data/test_supervisor_store.py api/tests/data/test_quarantine_staging.py api/tests/data/test_logbook_and_hardening.py -q` | automated | A7, A8 |
| `uv run --project api pytest api/tests/data/test_freshness_supervisor.py api/tests/data/test_ccxt_tail_fetch.py api/tests/data/test_ccxt_fallback.py -q` | automated, fake notifier and exchange | A6, A12, A13, A15, A18, A19 |
| `uv run --project api pytest api/tests/data/test_equities_hyperliquid.py api/tests/data/test_equities_prices.py api/tests/data/test_lse_adapter.py -q` | automated, fake exchange and answers | A7, A14, A20 for stock prices |
| `uv run --project api pytest api/tests/tooling_guards -q`; `git diff --name-only origin/main -- api/data/attention` is empty | automated | A8, A11, A17 |
| Full api suite, then the CI checks green on the exact head SHA | automated | merge gate |
| **Live check on the PC, read only, about 1 h and again 24 h after the merge:** 11 tables; counters for every audited write path (`btc_1d` and `eth_1d` may have none: they share their files with the screener); the counters themselves are read, because a shrunk answer in shadow shows only there; the datasets that were `current` before still are; a screener run takes no more than 1 s longer; every refusal looked at by hand | hybrid, through Remote Control | the audit works live. If a healthy feed lost data, the PR is reverted |

The replay over the PC's stores was done on 24-12-26 (P1). It is not repeated before the merge.

## Entry gate (to EXECUTE)

PR 360 is merged, so that no test can call a provider. A fresh session checks this version and writes the contract below with its gate line; then the
owner says ENTER EXECUTE MODE for this plan. Branch:
`claude/step-r-r1-audit` from `main`. Opus builds, in one session without helpers; another fresh session reviews before the merge (D-53).

## Resume and Execution Handoff

1. Selected plan file: `process/features/data-reliability/active/step-r-r1-audit_22-12-26/step-r-r1-audit_PLAN_22-12-26.md`
2. Last completed step: corrected and repaired 24-12-26, last the stock prices (A20); nothing built.
3. Validate-contract status: written 24-12-26 for this version, PASS.
4. Supporting files: the Step R spec; `deep-check-corrections_24-12-26.md`; `r1-plan-check-findings_24-12-26.md`; `api/data/{staging_quarantine,supervisor_store,freshness_supervisor}.py`; `operating-instructions.md` (test tiers).
5. Next step for a fresh agent: see that the contract below holds its gate line. After the owner's ENTER EXECUTE MODE: branch from current `main`, re-check the cited lines, start at checklist step 1.

## Validate Contract

Status: PASS
Date: 2026-12-24
date: 2026-12-24
generated-by: outer-pvl
supersedes: 2026-12-22 (outer-pvl)

Gate: PASS

Written by a fresh session that wrote no part of the plan (D-53), against `main` at `740ef160`. Four rounds: 14 findings, then 4, then none, then the
stock prices (A20). The first 14 are in `r1-plan-check-findings_24-12-26.md`. This line says that the plan can be built. It is not the go to build: that is the owner's ENTER EXECUTE
MODE, after PR 360 is merged. If `main` changes a file named under Touchpoints before then, its lines are read again first.

**Findings of round 2, all repaired:** V1 a stored `1w` bar was judged by the daily limit and would be `stuck` from Wednesday to Monday (P8, A5). V2 part B of the
corrections still held the old rules, and the header gives way to spec r3.6 (part B). V3 the exception for the note (P14). V4 how `audit_batch` knows the
newest-value rule (P2).

**Round 4, stock prices:** the other session tried the stock price, LiqTide and on-chain writes and found that one LSE row without a volume makes the whole stored file
unreadable. The checker wired the three stock price writes separately and got the same: on `main` 0 of 127 days can be read back, with the rule all 127 for an old
row and the 126 stored ones for the newest. V5 the volume rule (coverage table, A20). V6 the made-up exchange in the tests (step 8): 8 tests fail before, all 103 stock price tests pass after.

**Tried by the checker** on main's own code with fake answers: the newest-value rules on BTC 1d and FRED, recovery after them, two rows with one time, stored
rows put back for FRED and ETF flows, `jump` on quiet coins, a challenge page through FRED's parser, a store that fails at the end of a run, which run
fetches the ETF flows, `is_stale` on `1w`.

**Test gates** (all must pass):
- Audit and checks, fully automated: `uv run --project api pytest api/tests/data/reliability -q`
- Store and quarantine, fully automated: `uv run --project api pytest api/tests/data/test_supervisor_store.py api/tests/data/test_quarantine_staging.py api/tests/data/test_logbook_and_hardening.py -q`
- Whole path from the supervisor to the file, fully automated with a fake exchange: `uv run --project api pytest api/tests/data/test_freshness_supervisor.py api/tests/data/test_ccxt_tail_fetch.py api/tests/data/test_ccxt_fallback.py -q`
- Equity path, fully automated: `uv run --project api pytest api/tests/data/test_equities_hyperliquid.py api/tests/data/test_equities_prices.py api/tests/data/test_lse_adapter.py -q`, with new cases for a malformed row that the adapter's own `dropna` used to hide, for a refused batch, and for an empty volume (A20)
- Guards, fully automated: `uv run --project api pytest api/tests/tooling_guards -q`; `git diff --name-only origin/main -- api/data/attention` is empty
- Merge, fully automated: the full api suite, then the CI checks on the exact head SHA
- Live, hybrid: the read-only check on the PC, 1 h and 24 h after the merge

**Dimension findings:**
- infra/setup-fit: PASS. Every cited file exists; no new SQLite or DuckDB opener; Pandera 0.37.1 can be installed on Python 3.12 or newer
- test-coverage: PASS. A1 to A20 each have an automated gate
- breaking-changes: PASS. Additive tables, no version bump, `Status` and the API answers unchanged
- security-surface: PASS. No new listener, key or outside call; payloads stay bounded; fixtures carry no key and no address

**Open gaps:** none.

**What This Coverage Does NOT Prove:** that no healthy live feed is refused, because fixtures are not the providers (the replay of 24-12-26 found none, and was not
repeated by the checker; the live check is the net); speed, memory and import time on the PC (step 2 and the live check); the checks in shadow on
real data, which is why they start in shadow; values that are well-formed and wrong by less than the limits, which need the second sources of R2.
One limit stays as it is on `main`: Hyperliquid's equity bars are asked for from the last stored bar on, so a new bar that is refused while a later one is good leaves a
hole that is not filled again. The page's `gaps` flag shows it.

**Accepted by:** the checking session, 2026-12-24. The owner's go is still to come.
