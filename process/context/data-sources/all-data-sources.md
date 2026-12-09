---
name: context:data-sources
description: "Market-data providers, free-tier limits, licensing, and analytics library choices"
keywords: provider, data source, adapter, fred, liqtide, defillama, ccxt, farside, etf, coingecko, pytrends, reddit, api key, rate limit, licence, license, redistribution, REA, scrapling, scrape, approval
date: 16-11-26
---

# Data Sources Context

Last updated: 2026-11-22 (PERP S5 offline approval, local/private-use and retained-data boundary).

Historical provider update: 2026-09-28 (pair screener v1 — deep-history ccxt/Hyperliquid fetch pattern, apparent
Hyperliquid history floor; supersedes the 2026-09-24 entry below, which is retained). LSE
verification findings (2026-09-24, ADOPT-WITH-LIMITS, private use) salvaged into this file on
2026-10-03 from `claude/exciting-meitner-hy50kn` (registry task R13).

Canonical entrypoint for the `data-sources` context group in my_site.

Read `process/context/all-context.md` first, then this file, before choosing, adding or
changing any market-data provider or analytics library.

## Scope

This group covers:

- which market-data providers my_site can use, and what their free tiers actually allow
- which open-source libraries do the charting, indicator and statistical work
- the rules for adding a new provider or paying for one
- licensing and redistribution constraints that follow from the "public later" goal

It does not cover:

- the implementation of the adapter layer itself (that lives in code under `api/data/`)
- feature-specific analytics design (see the relevant `process/features/*/_GUIDE.md`)
- secrets or key values — never recorded here

## Read When

Read this file when:

- adding a new data provider or replacing an existing one
- a fetch is failing, rate-limited, or returning short history
- deciding whether to pay for data
- picking a library for indicators, cointegration, regime or charting work
- estimating whether a feature is feasible on free data

## Standing Rules

1. **Keyless and open-source first.** Prefer a provider that needs no API key and a library
   with a permissive licence. Every key is a secret to manage and a signup to maintain.
2. **Pay only against a proven limit.** Do not move to a paid tier on a hunch. Record which
   specific limit was hit (rate, history depth, symbol coverage, licence) before proposing it.
3. **One adapter per provider.** Everything goes behind `api/data/` with a common interface.
   No provider name should ever appear in a route handler, a component, or an analytics function.
4. **Cache by default.** Free tiers are small. Historical bars are immutable once closed — cache
   them locally and only fetch the tail.
5. **Check redistribution before it matters.** Personal use and public use are different
   licences at almost every equity vendor. Anything that might be served to other users later
   needs its terms checked now, not after launch.
6. **Never trust a free tier's "real-time" claim.** Several advertise real-time and deliver
   15–20 minute delays. Verify against a known quote before building on freshness.
7. **Tag redistribution rights at the adapter boundary.** Some free data is personal-use only.
   Record per-provider whether its output may be shown to other users, so the public-launch
   decision is a configuration question rather than an audit. See Licensing under Equity Providers.
8. **Cache every third-party composite on arrival.** For any provider that publishes a derived
   index rather than raw inputs, store each daily payload locally. Derived feeds disappear; their
   history is not recoverable after the fact.

## Crypto Providers

| Provider | Key needed | Free-tier limits | History | Notes |
|---|---|---|---|---|
| **ccxt** (library, not a vendor) | No, for public data | Whatever the exchange allows | Exchange-dependent, often years | MIT licence, unified API across 100+ exchanges. **Recommended default.** Swapping exchanges becomes a config change. |
| Binance / Coinbase public REST | No | Generous per-IP limits | Deep | Reached through ccxt rather than directly. Best OHLCV quality for free. |
| CoinGecko | Optional (keyless or free key) | ~10,000 calls/month, ~100/min with a free key | 1 year at daily / hourly / 5-minute | Best for cross-asset coverage, market caps and trending lists rather than precise bars |
| CoinPaprika | Yes | ~20,000 calls/month | 1 year daily; ~24h for hourly/OHLCV | Has a "people"/project endpoint that is unusual and possibly useful for narrative work |
| DexScreener | No | ~60 calls/min | None | On-chain pairs only; no history, so not usable for the screener |
| CryptoDataDownload | No | Bulk CSV downloads | Since 2017 | Not an API — use it for a one-time historical backfill, then keep current via ccxt |

**Recommendation:** ccxt against a major exchange for all OHLCV; CoinGecko for cross-sectional
market data. Both are free and neither requires a key for what my_site needs.

### Perpetual market history (RFC-002 S2; Stage 0 evidence 16-11-26)

Tier 1 Perp history is fetched by bounded adapters and kept locally under the configured Perp root (default `<SCREENER_CACHE_ROOT>/perp`). The verified starts below are Stage 0 observations, not completeness guarantees; bounded scan limits and timestamp/source-shape findings were verified during the owner-accepted S2 history audit.

| Series/source | BTC start | ETH start | S2 treatment |
|---|---:|---:|---|
| Existing ccxt/Hyperliquid daily OHLCV cache | 2020-08-19 | 2020-08-19 | Price input; cache-only reads for the Perp API |
| Binance USD-M REST funding | 2020-01-01 | 2020-01-01 | Funding events; bounded time windows |
| Bybit V5 funding | 2020-03-25 | 2020-10-21 | Funding events; bounded timestamp windows (no cursor) |
| Hyperliquid `fundingHistory` | 2023-05-12 | 2023-05-12 | Funding events; preserve nullable raw `premium` as event `source_premium` only |
| Binance bulk `premiumIndexKlines` | 2019-12-24 | 2019-12-24 | Daily kline close; positional headered/headerless CSV |
| Binance bulk `metrics` (`sum_open_interest`, `count_long_short_ratio`) | 2020-09-01 | 2021-12-01 | Daily closing-row reductions; the two series remain venue-qualified |
| Bybit V5 daily open interest | 2020-08-04 (raw first stamp 2020-08-05T00:00Z) | 2020-10-21 (raw first stamp 2020-10-22T00:00Z) | Exact-midnight raw timestamp maps to the preceding UTC date and remains `as_of_utc`; other timestamps are rejected |
| S1 Hyperliquid `metaAndAssetCtxs` snapshots | First S1 day | First S1 day | Snapshot-only `hl_open_interest`, `hl_premium`, `hl_funding_snapshot`, and derived impact-price spread; event premium never supplies snapshot premium |

**Terms and sharing status (not a terms approval):** Stage 0 did not read the redistribution terms for Binance REST, Binance bulk, Bybit, or Hyperliquid. Their terms remain unread/unverified; keep all collected Perp data local and do not redistribute it. No terms were accepted. `source_premium` is internal raw event provenance, not a separate series or API output. S1 snapshots are forward-only; S2 source histories can be re-backfilled.

**S5 retained-data boundary (APPROVED_OFFLINE_WITH_CONCERNS, 22-11-26):** D33 narrow PERP governance (D32 separately assigned) authorizes neither provider collection nor data deletion. Actual independent source-only removal preserves generic protected-root/link and unmarked active/damaged-history refusal before the sole disposable wipe. All 46 original canonical Perp prefixes remain intact, no new data file or real confirmation log; 12 hourly appends per coin are consistent with independent S1. No global price-immutability claim. Parent model registry stays empty, framework PAUSED; no real producer/trigger, P&L/backtest/versioning or live operation. S1/S2 approved; S3–S5 owner-approved offline with concerns. Provider redistribution terms remain unread/unaccepted; data stays local. Phone/network positive/negative proof remains required pre-live; backup/server-OS risks remain open. Actual receipts/preservation: selected taskfolder `harness/rfc005-s5/`.

### Crypto OHLCV cache freshness (04-10-26, screener batch 1)

`ccxt_adapter` cache reads go through `api/data/freshness.py` (a forming candle is not fresh; staleness per timeframe; `1w` judged on its daily bar). Each `cache/ohlcv/<SYM>/<tf>.parquet` has a `<tf>.meta.json` sidecar holding `fetched_at`. 15m/1h/4h keep 200 bars, `1d` is never trimmed. An in-process refresh worker (`SCREENER_REFRESH_WORKER`) refreshes the watchlist about every 15 min; live behaviour awaits PC probes P-S1-1 and P-S8-1.

### Deep-history fetch pattern + Hyperliquid history floor (new, 28-09-26, pair screener v1)

`ccxt_adapter.fetch_ohlcv(symbol, "1d", since=<explicit early UTC date>, limit=5000)` is the
pattern for a one-time deep backfill (`DEEP_LOOKBACK_LIMIT = 5000`, first used by
`api/scripts/backfill_pairs_universe.py`). **The `since` argument must be explicit** — calling with
`since=None` against an already-populated cache only tops up forward from the last cached bar and
never reaches deep history, because the adapter is cache-first and merges new bars onto whatever is
already cached. Hyperliquid's `candleSnapshot` may also silently cap a response below the requested
window for an old `since`; ccxt has no built-in pagination loop for this exchange, so a deep-fetch
script must detect a capped-length response and page forward itself (re-call with `since` advanced
to the last returned bar's timestamp) until either the cap stops triggering or `now` is reached.

**Apparent history floor, unconfirmed:** a real deep fetch of 18 large-cap coins found BTC, ETH,
DOGE, LTC and ATOM's daily OHLCV all start on exactly the same date, **2026-08-19 minus ~6 years
(2020-08-19)** — five unrelated coins sharing an identical first bar is much more consistent with a
server-side history limit on Hyperliquid than five coincident listing dates, but this has not been
checked against Hyperliquid's own documentation (egress blocked in this container; user-PC step).
Treat "first cached date" as a possible floor artifact, not a reliable listing date, until
confirmed. The live cap-hit pagination path above was also never observed in practice (0/18 coins
hit it on the real run) — proven only by a mocked test — and bulk rate-limit/backoff behaviour
across 18 sequential deep-fetch calls is unstressed (all 18 succeeded with no throttling seen).

**Redistribution:** ccxt/Hyperliquid OHLCV carries no redistribution restriction for this feature —
unlike London Strategic Edge (equities) or Farside (ETF flows), crypto exchange OHLCV via ccxt is
not licensed personal-use-only; see the Crypto Providers table above and the ccxt entry ("MIT
licence... Recommended default", no redistribution caveat attached).

### Hyperliquid — display-only narrative attention proxy (new, 24-09-26)

`api/data/hyperliquid_narrative_adapter.py` (narrative-dashboard RFC-2), a keyless wrapper around
the existing `ccxt_adapter._exchange()` singleton — no new provider identity, no new credential.
`fetch_daily_market_snapshot()` calls `_exchange().fetch_tickers(params={"type":"swap"})`, keeps
only active, non-HIP-3 perps, and never raises. Two derived series: per-category volume share
(denominator = all active non-HIP-3 perps + an explicit `unmapped` bucket, shares sum to 1) and a
new-listing count from a day-over-day market-list diff (`no-baseline-yet` on day one, never a bare
`0`). It is **display-only** and feeds only `GET /api/narrative/history`
(`trigger.py`, `momentum.py` and `/api/narrative/categories|momentum` were deleted in P5).

**Ticker keying:** meme perps use a `k`-prefixed base that ccxt upper-cases (`kPEPE` → `KPEPE`);
the resolver checks `base == SYM` or `baseName == "k"+SYM`. Confirmed against the installed `ccxt`
4.5.78 source (`parse_ticker` maps `dayNtlVlm` → `quoteVolume`) — not yet confirmed against a real
live payload (container egress blocks Hyperliquid; user-PC step).

**Licensing:** `redistributable=false`, pending — Hyperliquid's terms of use for redistributing
market data were not checked (egress blocked at RFC-2 Stage 0). `HYPERLIQUID_REDISTRIBUTABLE` is a
single constant in the adapter file; flip to `true` only after the user reads Hyperliquid's ToU/API
docs directly. Until then this data is personal-use-only by default, same posture as London
Strategic Edge.

## Macro Liquidity

### LiqTide (liqtide.com) — recommended for the cycle/regime feature

Open daily JSON. No authentication, no key, no rate limit stated. Attribution (a link back to
liqtide.com) is the only stated condition.

```
GET https://liqtide.com/data/latest.json
```

Refreshes daily; observed `generated_utc` falls around 00:25–01:12 UTC (corrected 2026-09-27 — earlier docs said ~22:45 UTC). The archive is keyed by `generated_utc[:10]` and written on the owner PC by the API's freshness supervisor (dataset `liqtide`, which flags a failed `check_arithmetic` as a warning); the former GitHub `liqtide-snapshot.yml` was removed 2026-12-07. LiqTide only publishes "latest", so a day the PC never fetches is lost permanently. Top-level keys include `generated_utc`, `data_quality`,
`tide_index` (value, label, score, components, weights), `tide_series` (historical date/value
pairs), `regime`, `regime_plain`, `signals`, `sectors`, `lead_chart`, `fng`, and `metrics` —
the last carrying time series for net liquidity, WALCL, TGA, RRP, reserves, dollar index,
central-bank holdings, stablecoin supply and BTC.

**The published methodology matters more than the endpoint.** The LiqTide Score is a 0–100
composite of six impulses, each normalised to −1…+1:

| Component | Weight | Underlying source |
|---|---|---|
| US net liquidity, 4-week change | 30% | Federal Reserve H.4.1 / FRED |
| Stablecoin supply, 7-day change | 25% | DefiLlama |
| Broad dollar, inverted, 1-month | 15% | Stooq |
| ON-RRP release, 4-week | 10% | NY Fed Markets API |
| Spot-ETF flows, 5-day | 10% | Farside Investors |
| BTC dominance rotation, inverted, 30-day | 10% | CoinGecko |

Core identity: `NET LIQUIDITY = WALCL − TGA − RRP`.

Every underlying source in that table is itself free. So LiqTide is usable two ways, and the
second is what de-risks it:

1. **Consume the endpoint** — one HTTP call gives a finished regime read. Fastest path to a
   working cycle dashboard.
2. **Reproduce the composite** from FRED, the NY Fed Markets API, DefiLlama, Stooq, Farside and
   CoinGecko. More work, but it removes the dependency, makes the weights tunable to this
   project's own view, and allows a deeper backfill than the endpoint's own history.

Start with (1) and treat (2) as a migration path, not a rewrite. Shape the adapter so the swap
is invisible to everything above it.

**Risk:** the product describes itself as beta and free "while it's beta". Terms can change and
the endpoint can move. Cache every daily payload locally from the first fetch, so that a
discontinuation costs the future rather than the history.

**Per-series data-cadence reference (added 24-09-26):** every regime-dashboard series carries a
declared `max_gap_days` (its normal release cadence plus holiday slack) so real data holes can be
flagged (`gap_before: bool` per point) instead of silently interpolated. The authoritative table of
these values and their reasons lives in code, not here — `api/analytics/regime/components.py`'s
`MAX_GAP_DAYS_REASONS` — because the values are re-checked against live cadence and should not
drift out of sync with a duplicated doc copy. See `GET /api/regime/components` (§11 of
`process/features/cycle-regime/completed/regime-dashboard_24-09-26/regime-dashboard_PLAN_24-09-26.md`)
for the response shape that carries these flags.

### Farside Investors — spot-BTC ETF daily flows

New adapter, `api/data/etf_flows_adapter.py` (added 24-09-26, regime dashboard RFC-003). Scrapes
Farside's public flows table with stdlib `html.parser` — no API, no key. Cached, cache-first;
**at most one request per UTC day** (LiqTide's own archived index fills any gap between fetches,
so a missed day is not a data hole). `redistributable: false` — **personal use only**, per Standing
Rule 7 — checked at the RFC-001 Stage 0 gate before building (see
`regime-dashboard-farside_FEASIBILITY_24-09-26.md`). Data starts 2024-01-11 (the day US spot BTC
ETFs launched); no dates before that are meaningful for this series, and the regime dashboard marks
them `not_applicable` rather than `unavailable` — a real, structural distinction, not a gap.
Real-data check at RFC-003: cached 2024-01-11 → 2026-09-23 (677 days), only US holidays and the
current day missing.

**Standing Rule 8 implemented, 2026-09-20.** `api/scripts/snapshot_liqtide.py` archives each
day's payload to `api/data/cache/liqtide/` (now git-tracked via a `.gitignore` negation carve-out
— see `process/context/all-context.md` Environment and Configuration). Confirmed operationally,
not just in theory: LiqTide has no historical endpoint, so this archive is genuinely the only way
to ever get pre-today LiqTide history, and it can only grow one day at a time from whenever the
script is actually run. As of this note the archive holds a single day. A downstream consumer
(`api/scripts/compare_composite_variants.py`, checking full-vs-reduced liquidity-composite
agreement) needs materially more history than that before it can produce a meaningful answer —
see the Open Questions entry in `all-context.md` for the current state of that question.

## Equity Providers

There is no free equity feed with the quality of the free crypto feeds. This is a structural
difference, not a search failure.

**Verdict, 2026-09-24: London Strategic Edge is ADOPT-WITH-LIMITS (private use).** Verified via
`process/general-plans/completed/lse-data-verification_17-09-26/VERDICT.md` (and
`findings.md` in the same task folder). Adapter built 04-10-26 (T33): `api/data/lse_adapter.py` +
`equities_store.py`, private use, `redistributable=False`; live response shape unverified until the user runs
`s3-probe/lse_probe.py` (key in env `LSE_API_KEY`). The equities page is not built yet. The unverified caveat below is retired.

| Provider | Free-tier limits | Caveats |
|---|---|---|
| **London Strategic Edge** — verified 2026-09-24 | One free API key, no card required. `GET /vault/usage`: `bytes_cap_month` 53.7 GB, `bytes_cap_week` 16.1 GB, `exports_cap_hour` 5, `calls_per_minute` 200, `max_rows_per_request` 5000, `historical_data_months` unlimited, `vault_concurrency` 2. A 50-symbol full-history backfill costs ~0.06% of the monthly cap (~33 MB) and runs in ~2 minutes | **Redistribution prohibited without a separate licence — see Licensing below.** Verified: ~23 years of daily history on tested large-caps (AAPL/MSFT/SPY/XOM/KO/NVDA from 2003-09-10); 0 missing NYSE sessions but bars also appear on NYSE-closed days (holidays, weekends) — filter to a real exchange calendar before use; delisted tickers (SIVB, FRC) 404 — survivorship bias is present; default series is split-adjusted (confirmed on AAPL 2020 4:1 and NVDA 2024 10:1) but NOT dividend-adjusted; daily close can include extended-hours trading (last trade of the calendar day, not the official 4pm close) — cross-source diffs cluster on after-close earnings/news dates. Cross-checked against yfinance split-only basis: median abs. daily-close diff <0.3% on all 6 tested symbols. Python client `lse-data` on GitHub (MIT), PyPI 0.14.0 |
| Alpaca | Free tier with IEX-sourced data; key required | Practical starting point; IEX-only coverage is thinner than a consolidated feed |
| Finnhub | ~60 calls/min | Advertised as real-time; approximately 20-minute delay in practice. Limited history |
| Alpha Vantage | 5 calls/min | Daily bars only, ~15-minute delay. Reliable but too slow for a screener |
| Twelve Data | ~800 calls/day | Reported delays of several hours on the free tier |
| Polygon | Real-time is paid only | Free tier capped at 1 year of history — a hard limit for cointegration work, which needs long samples |
| Tiingo | Small free tier | Worth evaluating; end-of-day coverage is decent |

**Avoid:**

- **Yahoo Finance / `yfinance`** — no officially supported API; rate limits are enforced without
  warning. Used only as the 2026-09-24 LSE verification cross-check (Stooq's keyless CSV had gone
  404 by then), not adopted as a provider. See
  `process/general-plans/backlog/yfinance-equity-source_24-09-26.md`. Acceptable for a one-off
  cross-check, never as a dependency.
- **Stooq keyless CSV** — was the plan's intended primary cross-check source; returned 404 when
  tried on 2026-09-24. Treat as dead until re-checked; do not assume it still works.
- **IEX Cloud** — sunset in 2025. Do not build on it.

**Adapter rules for the `api/data/` equity adapter** (built as `lse_adapter.py`, T33; page = later plan
gated on this verdict):

1. Drop bars not on the real exchange calendar (LSE returns holiday/weekend bars).
2. Series are split-adjusted price only — dividends need a separate series for total return.
3. Close ≠ official exchange close (extended-hours inclusion) — flag it; be cautious around
   earnings/news dates.
4. Survivorship bias is present — no delisted-name history.
5. `redistributable=false` on every LSE-derived value, per Standing Rule 7.

### Licensing — the constraint that decides this

The `lse-data` client is MIT, but **the data is not**. Verbatim, from
`https://londonstrategicedge.com/terms/` ("Last updated: 19 January 2026", accessed 2026-09-24),
§6:

> "Redistribute or resell our data, or operate a competing feed, download service or API sourced
> from London Strategic Edge"

> "Using our data in your own research, trading, models or internal work, including for
> commercial purposes, is permitted and free of charge. The restrictions above concern
> redistribution: making our data available to third parties, whether in bulk or through a
> competing feed, download service or API. For redistribution or enterprise licensing, contact
> support@londonstrategicedge.com."

Also relevant: §7 (no derivative works without express written consent), §14 (terms can change at
any time), §8 (data "as is").

That splits my_site's two phases:

- **Personal use (now):** fully usable, including commercial internal use. Screener, backtests,
  research — all fine.
- **Public later (stated goal):** serving LSE-derived values to other users is redistribution.
  A public my_site cannot ship LSE data to its users without contacting LSE for a separate licence.

This is exactly why providers sit behind adapters. Keep every LSE-derived series flowing through
one adapter and tag it as non-redistributable at the boundary, so that the day the app opens up,
the question is "which adapter do we swap" and not "which of these numbers are we allowed to
show". Crypto via ccxt and exchange public endpoints does not carry this restriction; LiqTide
requires attribution but permits use.

Re-read the actual terms before the public launch decision — terms can change (§14) and this
note is a summary of the 19-01-26 version, not a licence.

## Narrative / Mindshare Data

This is the weakest link in the stack and should be treated as an open risk.

- There is no strong free tier for social/narrative data. LunarCrush is effectively paid.
  Santiment has a limited free tier. The vendors that do this well price accordingly.
- Free-ish partial substitutes: Google Trends (via the unofficial `pytrends`, which breaks
  periodically), CoinGecko trending endpoints, Reddit's API free tier, and exchange volume /
  new-listing data as a crude attention proxy.
**Decision, 2026-09-17: free proxies only, explicitly labelled.** Build the feature on Google
Trends (via the unofficial `pytrends`), the Reddit API free tier, CoinGecko trending endpoints,
and exchange volume / new-listing activity as a crude attention proxy. Every narrative value is
rendered with a visible data-quality caveat and carries less weight than price-derived signals in
any combined confidence read.

No paid vendor is bought until the signal has demonstrated, on this project's own history, that it
changes a sizing decision. That is the bar — not whether the chart looks interesting.

Practical consequences of building on proxies:

- `pytrends` is unofficial and breaks periodically. Treat a failed narrative fetch as a normal
  condition: the feature degrades to "unavailable", it does not take the dashboard down.
- Proxy series are not comparable across sources. Normalise within a source and compare changes
  over time, not levels across providers.
- Cache aggressively. These sources are the most likely to rate-limit or disappear without notice.

**pytrends backfill scale caveat (added 24-09-26, narrative-dashboard RFC-2/RFC-3):**
`api/scripts/backfill_pytrends_history.py` uses `pytrends.interest_over_time()` to pull one
269-day daily window per category on day one (`pytrends` is not a project dependency — every
invocation needs `uv run --project api --with pytrends ...`). Each Google Trends request is
independently rescaled 0-100 on its own request window, so a `backfill-269d` point and a
`nightly-7d` point (the daily forward-archive window) are **not on the same scale** even though
both come from the same source. Any consumer (composite maths, UI) must flag values spanning the
two variants as `mixed_scale` rather than treat them as directly comparable — do not silently mix
them into one line.

**Reddit-in-CI stance (added 24-09-26, narrative-dashboard RFC-4):** the nightly narrative-snapshot
workflow deliberately ships with **zero** secrets mapped into its job `env`. When
`REDDIT_CLIENT_ID`/`REDDIT_CLIENT_SECRET` are unset (the CI default), the nightly script writes
**no row at all** for Reddit that day — not an explicit `unavailable` row — so downstream readers
see Reddit's absence as "no archived data", distinct from a fetch that ran and failed. Turning
Reddit history on later needs **two** manual changes together, not one: adding the two GitHub
Actions repo secrets, AND a two-line `env:` mapping edit to the workflow file itself. Secrets alone
do nothing — this is a deliberate two-step gate, not an oversight.

## On-chain Activity

Added 2026-09-28 (chain-growth plan, `process/features/onchain-activity/completed/chain-growth_25-09-26/`;
RFC-1 VERDICT `chain-growth-feasibility_FEASIBILITY_25-09-26.md`). Feeds the `/onchain` page.
Chain list: `api/data/chains.json`. Cache: `api/data/cache/onchain/{source}/{chain}/{metric}.parquet`
(git-tracked carve-out; the live copy is under the PC data root), refreshed on the owner PC by the freshness supervisor (dataset `onchain_growth`).

### growthepie — primary source (`api/data/growthepie_adapter.py`)

- **Keyless.** Host `https://api.growthepie.xyz`.
- Endpoints: per-chain `/v1/metrics/chains/{chain}/{metric}.json`; bulk `/v1/export/{metric}.json`;
  `master.json` for the supported chain/metric list. `/v1/metrics/{metric}.json` returns 403 — don't use it.
- Chain keys used: `ethereum`, `base`, `arbitrum`, `optimism`, **`polygon_pos`** (Polygon),
  `robinhood` (Robinhood Chain, launched 2026-07-01). Metric keys `daa` → `active_addresses`,
  `txcount` → `transactions`. Full history comes back in one call, so there is no backfill script.
- **Licence: CC BY 4.0 → `redistributable=True`**, on condition of the attribution, verbatim and
  shown once per page: **"Source: growthepie, https://www.growthepie.com."**

### L2BEAT — cross-check only (`api/data/l2beat_adapter.py`)

- **Keyless.** Activity (transactions) for base, arbitrum, optimism and robinhood; Optimism's slug is
  **`op-mainnet`**; request full history with **`range=max`**.
- **Personal use → `redistributable=False`.** Raw values are archived but never served; the API
  exposes only a divergence % against growthepie (display-only).

### Rejected

- **Dune — NOT-VIABLE** (RFC-1): every API execute returned **HTTP 402** (datapoint limit), the
  user's free account is **read-only**, and Dune's terms make API output personal/internal only.
  No `DUNE_API_KEY` exists anywhere in the repo.
- **Etherscan V2, Artemis** — rejected as paid-gated for the needed volume/chains.
- **Consequence:** Solana, BNB Chain and Tron have **no free keyless source**; they stay in
  `chains.json` and render as "source unavailable". New-addresses is not tracked (no free source).

## Libraries

All free and open-source. Licences checked at setup on 2026-09-17.

| Purpose | Library | Licence | Notes |
|---|---|---|---|
| Charting | `tradingview/lightweight-charts` v5 | Apache-2.0 | Canvas-based, built for financial series. Not to be confused with TradingView's separate Charting Library, whose terms are different |
| Exchange access | `ccxt` | MIT | Unified API across 100+ exchanges |
| Statistics | `statsmodels` | BSD-3 | `coint` for Engle-Granger, `coint_johansen` (under `tsa.vector_ar.vecm`) for Johansen. The reason Python is in this stack |
| Volatility / GARCH | `arch` | NCSA | Volatility modelling, useful for regime work |
| Indicators | `pandas-ta` | MIT | Current line is a 0.4.x beta; pin the version deliberately |
| Indicators (alt) | `pandas-ta-classic` | MIT | Maintained community fork, 250+ indicators; the safer choice if `pandas-ta` beta instability bites |
| Indicators (alt) | `TA-Lib` | BSD | Fastest, C-based, but has real install friction. Only if profiling justifies it |

**Do not write a second implementation of an indicator in TypeScript** to avoid a round trip.
See "One source of numerical truth" in `all-context.md`.

## Source Paths

Deeper docs in this group, as they are created:

- (none yet — this entrypoint is currently self-contained)

Related:

- `process/context/all-context.md` — Open Decisions table tracks the unresolved provider choices
- `process/features/cointegration-screener/_GUIDE.md` — the feature most constrained by history depth
- `process/features/narrative-mindshare/_GUIDE.md` — the feature most constrained by data availability

## Update Triggers

Update this group when:

- a provider is chosen, added, dropped or replaced
- a free-tier limit changes, or one is hit in practice (record which, and when)
- a library is added, pinned to a new major version, or replaced
- a licence changes, or the public-launch plan changes what redistribution is needed
- a provider is deprecated or sunset

## Canonical Notes

Provider facts age quickly — limits and tiers on this page were checked in September 2026 and
should be re-verified before any decision that depends on an exact number. When one turns out
to be stale, correct it here rather than in a plan file.

## New dataset workflow

Tooling lives in `tools/data-integration` (owner-run, outside the API and CI). Run from the repo root as `python -m data_integration`. Cloud runs need the four conditions under Rules.

1. **REA findings.** Run `rea <command> [--confirm-source N] [--findings F] -- args`. The evidence note tags each finding VERIFIED or ASSUMED; REA cannot see server-side methodology.
2. **Alternatives.** List other sources (keyless API, file, existing adapter) before any scrape.
3. **Integrate the normal way.** One adapter in `api/data/`, cached, redistribution checked (Standing Rules).
4. **Scrapling only with a per-source approval record.** `approvals status`; `approvals add --source --tier --host --page --owner --rate --robots-checked [--alternative] [--days]`; non-interactive cloud runs add `--owner-statement TEXT` (the owner's chat approval, 20-500 ASCII chars naming the source and every host and resource host; needs `DIT_APPROVALS_DIR`); tier 2/3 pages that load scripts, styles or data from other hosts add `--resource-host H` (max 8, exact https names, only with `--owner-statement`). Browser: `/opt/pw-browsers` Chromium first (`DIT_BROWSER_EXECUTABLE`); `scrapling install` only if absent and the owner asked for that tier 2/3 run; never `playwright install`. A blocked host shows as `connection_failed` (exit 4): tell the owner which host to allow; retry once on their word. Output goes to gitignored `api/data/cache/ohlcv/` and is lost when the session ends. Then `run <recipe> [--dry-run] [--preview] [--refresh] [--replace] [--accept-baseline]` (see `recipes/example.recipe.json`).

Exit codes: 0 ok, 2 usage, 3 gate refused, 4 fetch failed, 5 validation failed, 6 changed or uncertain, 7 cache protection refused.

A selector miss prints a page outline, missing columns a table outline (no text).

### Rules

- Explicit developer-initiated scraping only; no background scraping.
- Approval records live in a private store outside the repo (`DIT_APPROVALS_DIR`, default under local app data), never committed; default expiry 90 days. Cloud runs need all four: the owner names the recipe, approved the site in chat, records outside the checkout, and widened network access.
- Back up approvals, the scrape store and the evidence folder.
- Install on demand: `uv sync --project tools/data-integration`; never in CI.
- REA only through the pinned `rea-agents@6.4.0` wrapper; never `rea-agents setup`; no MCP.
- No scraped data in git-tracked directories without a recorded redistribution check.
- The Farside on-demand refresh stays outside this tooling.

### Known limits

- Tiers 2 and 3 are not proven on a real protected site.
- Size caps are checked after the body is read.
- Redirects: each hop goes through `permits()`; robots is checked only on the requested and final URL (tier 2). Resource hosts: sub-resources only (script, stylesheet, font, image, xhr, fetch), never navigations; robots and politeness stay page-host only; listing a host is the owner's call; provenance `resource_hosts` lists approved, not contacted, hosts. A refusal names the blocked hosts.
- The approval file is forgeable by anyone who can write the store, and a statement cannot prove a human wrote it.
- Scrapling tests run outside CI.
- Windows and Python 3.12 are unverified until the owner runs the probes (AC-16/17/20: `scripts/probe_tier1.py`, `scripts/probe_tier2.py`).
- REA failures map to exit 5.
- `--refresh` does nothing in `--dry-run` and `--preview`.

## Attention sources (P5)

Wikipedia, CoinGecko, exchange volume (Binance, Hyperliquid), Google Trends, Reddit and X feed the attention store (`api/data/attention/`); X is low-trust and needs 90 own days. Ranking uses a top-100 market-cap reference (`universe`); Discovery reads `categories`. Daily refresh: the PC task `mysite-attention-refresh` (`deploy/run-attention-refresh.ps1`; Reddit and X only when the owner switch `mysite_collector` is on); probe states: `record_probe.py` into the data root.
Google Trends keywords (D-30): one term or topic per coin in `api/data/trends_keywords.json`; ambiguous coins (`_ambiguous`) are pulled by topic or an owner-approved term only (`approved` equals the term); the daily run file `trends_runs/<date>.json` records the keyword attempted; `probe_trends --report` proposes changes and writes nothing; the Sources response carries the waking-up watch list (`trends_watch`, not scored).
Coin onboarding (D-31): the daily `ledger` step reads the 120-row CoinGecko snapshot; owner-run or workflow-run `classify`, `resolve_wiki` and `resolve_trends` write sanitized bot overlays, `pending.json` and daily logs under `cache/attention/onboarding/`, stop at the first HTTP 429, and never decide the refresh exit code.
Collector identity pool (branch `claude/b2-validate`, default off, fixture-proven only): per-account X identities and a Reddit browser/GraphQL method set feed the same attention store through a loopback per-account relay; Reddit browser needs the owner's firewall rule (O-2) and a manual first login. See the finish-final REPORT for gates and owner actions.

## Pair Trading headline sources (Phase 05, 09-12-26)

Side lane on `/pair-trading` (titles, links and times only; no body, rating or score is stored; no verdict). Every request: `sources.json` approval -> `budget.acquire` -> one request -> `budget.report` (403/429 back off the host). Jobs run inside the Pair collector (`headlines_jobs.py`); items, run log, validators and disabled markers live under `<cache_root>/pair_trading/headlines/`, kept 90 days.

| Lane | Source id | Host | Cadence | Notes |
|---|---|---|---|---|
| exchange-announcement | `bybit-announcements`, `bybit-instrument-changes` | api.bybit.com | 300 s / 900 s | 05a |
| service-status | `status-kraken`, `-coinbase`, `-solana`, `-base`, `-arbitrum` | the status pages | 300 s | Arbitrum: `/v3/summary.json` notices (title, link, times, page status; `message` not stored). `status-optimism` pending, off (page-only body) |
| official | `sec-press`, `sec-filings` (8-K, S-1 Atom) | www.sec.gov | 300 s / 600 s | Declared `User-Agent` from env `SEC_EDGAR_USER_AGENT` (value never stored or logged); missing -> no request. `sec-submissions` (data.sec.gov) approved, no job until CIKs are named |
| official | `fed-press`, `fed-speeches` | www.federalreserve.gov | 300 s | Cite the Board |
| official | `cftc-press` | www.cftc.gov | 600 s | Feed live again (probe 09-12-26) |
| official | `bls-latest` | www.bls.gov | 300 s | Same env User-Agent |
| official | `ecb-press` | www.ecb.europa.eu | 300 s | Cite the ECB; links open in the full window |
| publisher | `gdelt-crypto` | api.gdeltproject.org | 900 s | Title, url, seendate, domain; a 429 switches it off for 24 h; cite and link GDELT |
| publisher | `rekt-news` | rekt.news | 300 s | RSS only; no logo |
| protocol | `github-releases` | github.com | 900 s | 10 repos (owner list), release body not stored |
| protocol | `github-advisories` | api.github.com | 1800 s | Keyless 60/h per IP; `severity` dropped |
| protocol | `snapshot-governance` | hub.snapshot.org | 300 s | Spaces aave.eth, uniswapgovernance.eth, arbitrumfoundation.eth; Phase 07 reuses the row |

XML feeds: stdlib ElementTree only; 2 MB cap (Content-Length and stream); any `<!DOCTYPE`/`<!ENTITY` or a wide (NUL-byte) encoding rejected before parse; RSS/Atom allow-list. A body that fails its format check writes `headlines/disabled/<id>.json`; the marker expires after 24 h (one retry a day). Status reasons stay `PAIR_TRADING_CLOSED_CODES`. Tagging rules: `api/data/pair_trading/headline_tag_rules.json` (ordinary-word coins tag only through supporting phrases).
