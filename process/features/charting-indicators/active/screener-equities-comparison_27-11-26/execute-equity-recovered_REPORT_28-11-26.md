# Task ID
RecoverEquityData — approved comparison RFC-1 / data-facing RFC-2 recovery, 28-11-26.

# Outcome
review — assigned source recovered into the parent working tree and completed. No integration gate, runtime, provider, or full-feature pass is claimed.

# Summary
Recovered actual saved source from C:/Users/jamir/.omp/wt/t6c2b744e1/m, not an inferred recreation. Scoped parent diff inspection showed no existing modifications in the assigned existing files before applying recovery. Applied source-only hunks; retained checkout remains untouched.

Dedicated lazy reused XYZ client discovers active native baseName markets, acquires all five advertised native intervals with bounded first fetch and open-bar overlap, and publishes immutable frame identities through the equities_hl_continuous_v2 ticker manifest. Fetches occur outside publication/read locks. Legacy roots are neither read as native nor deleted/backfilled.

TickerSnapshot selects one source independently of requested interval. Boards/chips/RSI/comparison consume that selection; chip opens use their native intervals and a coherent latest snapshot price. Missing metadata remains unknown; failed interval acquisition retains other frames. Reference/LSE publication and metadata identity checks prevent fabricated fetch quality. Invalid ticker cache paths are rejected. Unknown/invalid ticker reasons remain distinct from unsupported intervals.

The keyless primary worker runs every 900 seconds, schedules the next future tick after completion, coalesces requests, serializes passes, retains source-specific secondary/reference due/backoff evidence, and joins on shutdown. Explicit manual refresh remains available when scheduled work is disabled.

Maintained bounded XNYS schedules replace duplicate LSE holiday rules. Only explicitly classified US stock/index references carry XNYS applicability. Intraday envelopes carry deduplicated exact UTC sessions; unavailable coverage is explicit. GOLD/COPPER/DXY/unknown instruments do not inherit XNYS.

Both assemblers draw finite raw prices before the unchanged 60-bar indicator eligibility. SMA remains empty before eligibility; RSI values/formulas are unchanged, with chart.rsi_reason carrying warm-up/failure/flat reasons independently of price availability. Health is derived independently of provider identity: current→green, warning→yellow, unavailable→red is the consuming UI contract. Usable failed crypto acquisitions are warning rather than falsely current.

# Files changed
- api/data/equities_hyperliquid.py (new)
- api/data/equities_instruments.py (new)
- api/data/equities_prices.py (new replacement facade)
- api/data/equities_fallback.py (removed; no compatibility alias)
- api/data/equities_refresh.py
- api/data/equities_calendar.py
- api/data/lse_adapter.py
- api/analytics/equities_board.py
- api/analytics/screener_board.py
- api/analytics/chart_health.py (new)
- api/models/screener.py
- api/routers/equities.py
- api/routers/screener.py
- api/pyproject.toml
- api/uv.lock (only calendar dependency edges and the four newly required package records; reused resolved hashes)
- web/lib/types/screener.ts
- This report.

The inspected equities_dxy.py had no substantive difference and was not copied. No marker/main/island/React/API-client/test/seed/deployment files were changed.

# Commits
None. No parent branch/index/commit changes, publication, PR, merge, or dependency synchronization/resolution.

# Tests run
None, as instructed. Source inspection and scoped reference search only. No providers, startup, build, lint, formatter, or runtime checks.

# Tests NOT run
Main/integration owner must run Gate A from the selected plan after fixture migration; Gate T and the affected W/B1/B2 gates after UI/proof integration. Calendar/SDK/worker/cache/API behavioral proof, independent review and high-risk evidence remain unexercised here. No live listing/availability assertion is made.

# Deviations
The explicit recovery envelope authorizes direct source-only integration into the parent; no isolated auto-apply or branch creation was used. Tests/fixtures remain outside this worker's ownership. The lock was reused narrowly without re-resolution or sync.

# Blockers
No source implementation blocker within ownership. Outside-owned fixtures still reference removed interfaces and require migration before gates can run; this is not a runtime pass.

# Follow-up
## Exact interfaces
- equities_hyperliquid: CACHE_DIR = GENERATION = equities_hl_continuous_v2; SOURCE=hyperliquid; FETCH_LIMIT=500; ticker_lock(ticker), market_for(ticker, exchange), capture(ticker) -> (metadata, frames), refresh_ticker(ticker, exchange=None, now=None) -> {status, intervals, reason}.
- equities_prices: read_ticker(ticker, now=None) -> TickerSnapshot; snapshot fields ticker/source/frames/fetched/info/outcomes/now/listing_error, read(timeframe) -> (EquityOhlcvResult, fetched_at), facts(timeframe) -> stale/is_partial/errors/gaps. read_cached(ticker,timeframe,now=None), refresh_synthetic(ticker,now=None,client=None), reference_fixing_at(now), next_reference_refresh(now). No old native facade aliases.
- equities_calendar: is_nyse_session(date), session_close_utc(date), bar_due_at(date), last_due_session(now), bar_is_stale(last_bar_date,now), bar_is_partial(last_bar_date,now,timeframe='1d'), next_refresh_at(now), cash_session_coverage(start,end). Session helpers now belong here, not lse_adapter.
- lse_adapter: read_cache_pair(symbol,timeframe,root=CACHE_DIR) returns validated frame/fetch pair; _write_cache adds frame identity, and paired daily/weekly publication adds batch_identity.
- EquitiesRefreshWorker injection: clock/wake/fetch/tickers/first_delay_seconds; obsolete cash-only bar_date/fetched_at constructor hooks removed. start_from_env, stop_worker, current_worker, request_now, request_refresh_now, refresh_ticker, refresh_all, wait_until_idle, status remain real entry points.
- Equity board: build_board(timeframe=None,now=None) resolves omitted entry once to 4h when supported, 1d for established fallback-only support, otherwise provisional 4h. build_chart_view(ticker,timeframe='4h',now=None), build_spaghetti(timeframe='4h',now=None), build_panel(ticker,timeframe,now,snapshot=None).
- Equity board GET accepts optional timeframe only for unresolved entry. Other equity GETs and crypto board/spaghetti/chart default to 4h and preserve explicit requested intervals. Equity queries accept 15m/1h/4h/1d/1w. No requested_timeframe wire field.
- SourceInfo: kind spot|perpetual|reconstructed|unknown; asset_class crypto|equity|equity-index|commodity|fx-reference|unknown; clock continuous|cash-session|reference-daily|unknown; market_id:string|null; supported_timeframes:Timeframe[]|null; cash_calendar:string|null; cache_generation:string|null.
- ChartHealth: {state:current|warning|unavailable,reasons:string[]} on charts and comparison lines. source is the actual provider or null. ChartSeries.rsi_reason is RsiReason|null (including unsupported-timeframe).
- cash_sessions on board/chart/spaghetti: Record<string,{status:ok|unavailable,coverage_start:string,coverage_end:string,sessions:{session_date:string,open:string,close:string}[],reason?:string|null}>. Daily/weekly omit boundaries.
- Board available_timeframes is the established selected-source support union, ordered by TIMEFRAMES. Python and TS shapes match the frozen contract.

## Outside-owned migrations
Scoped reference search found api/tests/equities_fixtures.py:26, api/scripts/seed_e2e_equities.py:77 and api/tests/scripts/test_seed_e2e_equities.py:78 still calling lse_adapter.is_nyse_session; migrate to equities_calendar.is_nyse_session. Fixture writers must use coherent frame/batch sidecars; native fixtures must use v2 native publication, never relabel old cash-filtered/derived weekly caches.

api/tests/data/test_equities_fallback.py imports removed equities_fallback and asserts obsolete cash-filtered native/LSE-first behavior. Replace with the planned prices/native behavioral proofs, not aliases. api/tests/data/test_equities_refresh_worker.py and test_equities_catchup.py still inject removed bar_date/fetched_at cash-only hooks; migrate to continuous clock/fetch/cache evidence and source-specific due scenarios. Existing board/router short-history expectations must preserve indicator ineligibility while accepting drawable raw prices. Other proof/seed consumers should be searched by their owner before integration gates.

# Context cost
Scoped contract/plan and assigned actual-source recovery only; no subagents or unrelated checkout integration. Tool raw paging was handled explicitly for the large lock, and surgical edit responses supplied applied-change evidence, not test evidence.
