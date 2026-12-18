---
name: research:step-12-portfolio-trade-tracking-spec
description: "Step 12 SPEC: /portfolio, the owner's own trade tracker. Every fill, funding payment and transfer of the owner's Hyperliquid account(s) is archived append-only from the public info API (address only, no key, nothing to sign), rebuilt in Python into round-trip trades with exact micro-USDC accounting, flow-neutral % NAV (TWR) next to money-weighted return, drawdown and Ulcer, per-trade % PnL three ways, MAE/MFE from archived 1-minute candles, execution and funding costs, a CSV import for other venues, a data-only yearly EUR export with ECB rates, and later (12C) a join with the Steps 9-11 exec ledger for decision-level TCA. Clean four-tab UI on the existing design system. Draft decision D-47."
keywords: step 12, portfolio, trade tracking, trade journal, pnl, % pnl, return on notional, nav units, twr, mwr, xirr, drawdown, ulcer index, round trip, startPosition, closedPnl, funding, userFillsByTime, userFunding, userNonFundingLedgerUpdates, clearinghouseState, candleSnapshot, mae, mfe, edge ratio, maker share, fees, csv import, ecb exr, eur export, belgium, d-47, d-2, d-33, step 9, step 11, exec ledger, kill request
date: 18-12-26
revision: r1 (18-12-26) — first draft from the owner's upload "Justowling Trade Tracking Cockpit" (18-12-26) and the owner's ask "spec this and add this in the quant upgrade, go deep, don't lower in quality, I need the best way to track all my trades, %pnl, etc in a clean/smooth UI".
status: DRAFT r1 (owner review pending). No PLAN, no code. 12A and 12B depend on nothing in Steps 1-11; 12C depends on Steps 9-11. Needs draft D-47.
---

# Step 12: `/portfolio`, the owner's trade tracker

**STATUS: DRAFT r1 (owner review pending).** No PLAN, no code. Tags: `[STEP-n SYNC]` = must match that step's merged
code; `[PLAN VERIFY]` = a fact PLAN confirms before relying on it; `[OWNER]` = an owner decision; `[OPS SYNC]` = an
addition to `ops-linux-laptop-server-spec.md`; `[P0 GUARD]` = the narrative P0 frozen-allowlist test.

## Summary

The owner wants one place that tracks **every trade**, its **% PnL** and the account's performance, in a clean UI.
The upload ("Trade Tracking Cockpit", 18-12-26) designs that page entirely on top of the Steps 9-11 exec ledger. That
ledger does not exist yet and will only ever see the trades the exec system makes. This spec keeps the upload's
accounting and UI ideas but changes the source:

- **12A Account archive and accounting (no dependency).** A light collector reads the owner's Hyperliquid account(s)
  through the **public** info API by address (no key, nothing signed, read-only by construction) and archives every
  fill, funding payment, deposit, withdrawal and transfer append-only, plus 1-minute candles of every traded coin while
  the venue still serves them. Python rebuilds round-trip trades from the venue's own `startPosition`, books money as
  integer micro-USDC, and computes flow-neutral % NAV, drawdown, trade statistics and costs. This covers manual
  trades, bot trades and, later, exec-system trades alike.
- **12B `/portfolio` cockpit.** Four tabs (Overview, Positions, Trades, Analytics), an inspector drawer per trade with
  a price replay and fill markers, a `$ | % NAV | R` unit switch, a privacy mask, a journal (owner tags, planned stop,
  note), a CSV import for other venues, and a data-only yearly export in EUR with ECB reference rates.
- **12C Exec join (after Steps 9-11).** The exec host sends signed per-order annotations (decision id, sleeve, decision
  mid) so exec trades gain decision-level TCA (Perold implementation shortfall, markouts), a live-vs-shadow parity
  line, and a safety bar with the existing Step 9 kill request. The PC still never opens the exec ledger.

The page is facts about the owner's own account, never advice (D-2). Showing own positions, sizes, leverage and
entry/exit prices on one page is new, so draft **D-47** scopes it.

## Source hierarchy and conflicts resolved

Order: (1) `main` @ `2133073` (fetched 18-12-26); (2) `process/context/*`, `api/tests/tooling_guards/`;
(3) decisions D-2, D-33 and the governance draft (D-40, D-42, D-46), Steps 9-11 and the ops spec as synced 18-12-26
(specs tree `85fe3b2`); (4) the owner's upload "Justowling Trade Tracking Cockpit" (18-12-26, "the upload").

| # | The upload says | Higher source / check says | Spec follows |
|---|---|---|---|
| U1 | All data comes from `exec_ledger.sqlite3`, `tca.py`, `decay.py` (Steps 9-11). | Those are specs only; they will hold exec-system trades only. The owner asked to track **all** trades. | Primary source = the venue account itself (12A), read by address; the exec ledger only annotates exec trades (12C). |
| U2 | A signed push of a full ledger projection (sizes, positions) from `mysite-exec` to the PC (`POST /api/system/exec/view`). | Step 11 a5 keeps the heartbeat free of sizes, leverage and levels; the PC never reads the exec ledger. | 12A needs nothing from the exec host: positions and fills are public venue data for the address. 12C adds a small signed **annotation** post (no ledger mirror), allowed by D-47 (section (j)). |
| U3 | Join exec orders to fills by `cloid`. | Hyperliquid's info docs (read 18-12-26) list no `cloid` in the fill schema; fills carry `oid`. | Join by `oid`, which the exec records from the order response `[STEP-10 SYNC]`. |
| U4 | MAE/MFE from Step 11's 1-minute `market_sample`. | Step 11's `market_sample` is hourly (Step 11 l.396) and exists only for exec trades. Probed 18-12-26: `candleSnapshot` serves only the latest 5,000 candles per interval (1m ≈ 3.5 days, 15m ≈ 52 days). | The collector archives 1-minute candles for every coin with a fill or open position while they are still served (section (c)); older trades fall back to the finest interval still available, and the resolution is shown. |
| U5 | Lightweight Charts v5 + LayerChart v2. | `web/package.json` on `main` has LayerChart 2.5 (Svelte islands) and no `lightweight-charts`. | LayerChart islands only, like Pair Trading; no second chart library (section (h)). |
| U6 | Mode folders `dry_run`, `testnet`, `shadow_paper`, `live`. | Only real accounts exist before Steps 10-11. | 12A tracks accounts listed by the owner (mainnet, optionally testnet); paper and shadow fills arrive with 12C. Modes never mix in one total. |
| U7 | Hamilton largest-remainder netting across HTF/MTF/LTF sleeves. | Sleeves exist only in exec trades (Step 9). | Kept for 12C, computed from the exec's own allocation record, never re-derived on the PC `[STEP-9 SYNC]`. |
| U8 | Belgian tax regime details (rates, codes, case law). | D-2; not verifiable here; the owner needs facts for an accountant, not a classification. | Export carries data only (separate gross PnL, fees, funding, flows, ECB rate); no rates, codes or regime in the product (section (i)). |
| U9 | Kill button with a two-step dialog. | Step 9's `POST /api/system/exec/kill` exists only in the spec. | 12C only, reusing Step 9's route unchanged; no arm, approve or reset from the browser. |
| U10 | Server-side `orjson`, `Server-Timing`. | `api/middleware/server_timing.py` exists on `main`; orjson is not a stated dependency. | Reuse the middleware; serialisation choice is PLAN's `[PLAN VERIFY]`. |

## Facts that shape Step 12 (checked 18-12-26)

| # | Fact | Consequence |
|---|---|---|
| F1 | Hyperliquid info API (docs read 18-12-26): `userFillsByTime` returns ≤ 2,000 fills per call and **only the 10,000 most recent fills** of an address; fill fields `coin, px, sz, side, time, startPosition, dir, closedPnl, hash, oid, crossed, fee, feeToken, tid`, optional `builderFee` (`fee` includes it); TWAP slices have hash `0x000…`; HIP-3 fills appear without a `dex` parameter, coin prefixed (`xyz:XYZ100`). | Archive from day one and back-fill the 10,000 at first run; the archive, not the venue, is the record (section (b)). |
| F2 | `clearinghouseState` (weight 2) takes optional `dex` (default first perp dex) and returns `assetPositions[].position{coin, szi, entryPx, positionValue, unrealizedPnl, returnOnEquity, leverage, liquidationPx, marginUsed, maxLeverage, cumFunding{allTime, sinceOpen, sinceChange}}`, `marginSummary`, `crossMarginSummary`, `withdrawable`, `time`. Under unified account or portfolio margin, balances come from the spot endpoint. `perpDexs` lists dexes (probed: `null` first, then `xyz`, …). | Positions are read per dex: the first dex plus every HIP-3 dex the account has traded (section (c)). Account mode is recorded. |
| F3 | `userFunding` and `userNonFundingLedgerUpdates` take `startTime` (required) and `endTime`; funding deltas carry `coin, usdc, szi, fundingRate, nSamples` with `time, hash`. Time-range answers return at most 500 elements; page with the last time. Non-funding delta type names are not listed on the page. Step 11 W1 records the same endpoint for `capital_flows`. | Paging rule as documented; delta types are a `[PLAN VERIFY]` with an `unknown` bucket that blocks NAV until classified (section (d)). |
| F4 | Rate limit: 1,200 weight per minute per IP; `clearinghouseState` weight 2; `userFills*`, `userFunding`, `historicalOrders` weight 20 plus extra weight per 20 items. Agent-wallet addresses return empty results; the master or sub-account address is required. `userRole` tells which. | Budget ≤ 60 weight a minute; the setup check refuses an agent or vault address (section (c)). |
| F5 | `candleSnapshot` (probed 18-12-26): only the latest 5,000 candles per interval (1m 3.47 days, 15m 52.1 days). | 1-minute archive job, at least every 24 h (section (c)). |
| F6 | ECB SDMX `https://data-api.ecb.europa.eu/service/data/EXR/D.USD.EUR.SP00.A?format=csvdata` answered from the cloud 18-12-26 without a key; values are USD per 1 EUR on TARGET business days only. | EUR conversion for the export uses the last published rate on or before the day (section (i)). |
| F7 | `main`: LayerChart 2.5 + Svelte 5 islands; `ChartStatus.tsx`, `FreshnessStrip.tsx`, Pair Trading `epoch-sync.ts`, `keymap.ts`, `quant-mode.ts`; `api/middleware/server_timing.py`; `test_freshness_coverage_guards.py` with `PAGE_ROUTER_CONTRACTS` and a verdict-word regex; tokens `--brand-paper #fffdf8`, dark `#1d1b18` in `globals.css`; routes have no `/portfolio`. | Reuse all of them (section (h)); new router row in `PAGE_ROUTER_CONTRACTS`. |
| F8 | Narrative P0 `test_p0_guards.py` pins `len(SQLITE_CONNECT_ALLOWLIST) == 6`. | 12A adds one SQLite opener (`api/data/portfolio/store.py`) and raises the pin in the same change `[P0 GUARD]`; Steps 1, 6, 9, 10 bump it too, so PLAN uses the value on `main` at build time. |
| F9 | `cache._atomic_write_bytes` (cache.py:233) writes via `mkstemp`, sets `0o644`, then `os.replace`. | JSON state files are readable by other site users; no extra mode handling. |
| F10 | Step 11 already specifies flow-neutral NAV units (`equity_marks.units_micro`, `capital_flows`, `ΔU = CF / NAV_{t−}`). | One pure module, `api/analytics/portfolio/nav_units.py`, owned here; Step 11 PLAN may import it instead of a second copy `[STEP-9/11 SYNC: Step 9's import boundary must list this pure module]`. |

---

## (a) Scope, accounts and the information boundary

- **Accounts.** An owner file `<DataRoot>/portfolio/accounts.json` (never written by software, never committed; bad file
  ⇒ collector `off`): `[{label, venue: "hyperliquid", network: "mainnet" | "testnet", address, include_dexes: "auto"
  | [names], active_from_utc}]`. Addresses stay out of the repo, logs and Telegram (shown on the page as the label and
  the first 6 + last 4 characters). `[OWNER]` which addresses.
- **What the collector may do.** `POST https://api.hyperliquid.xyz/info` (and the testnet host for a testnet account)
  with request types from a closed list: `userRole`, `perpDexs`, `clearinghouseState`, `spotClearinghouseState`,
  `userFillsByTime`, `userFunding`, `userNonFundingLedgerUpdates`, `candleSnapshot`, `portfolio`. Nothing else: no
  `exchange` endpoint, no key, no signature, no WebSocket. A guard pins the list.
- **What the page may do.** Read routes, plus two owner-data writes: journal entries (section (g)) and CSV imports
  (section (e)). No route can create, change or cancel an order. 12C adds only Step 9's existing kill request.
- **What the page shows.** Own-account facts and arithmetic on them. No recommendation, rating, "good/bad trade", or
  prediction anywhere (D-2; verdict-word guard extended to `/portfolio`).

## (b) Storage (`api/data/portfolio/store.py`, the only opener)

One SQLite file `<DataRoot>/state/portfolio/portfolio.sqlite3` (WAL), opened only by `store.py` (allowlist +1, F8).
Raw tables are append-only (triggers refuse `UPDATE`/`DELETE`, as Step 6 tables) and keyed so a repeat fetch is a
no-op (`INSERT … ON CONFLICT DO NOTHING`):

| Table | Key (`UNIQUE`) | Columns |
|---|---|---|
| `fills` | `(account, tid, oid, coin)` | `time_ms, coin, dex, side, px_dec, sz_dec, start_position_dec, dir, closed_pnl_micro, fee_micro, fee_token, builder_fee_micro, crossed, hash, twap (hash all zeros), raw_json, collected_at_utc, backfilled` |
| `funding` | `(account, time_ms, coin, hash)` | `usdc_micro (signed), szi_dec, funding_rate_dec, n_samples, raw_json, collected_at_utc` |
| `ledger_updates` | `(account, hash, delta_type, usdc_micro)` | `time_ms, delta_type, class ∈ {deposit, withdrawal, transfer_in, transfer_out, internal, fee, unknown}, raw_json, collected_at_utc` |
| `snapshots` | `(account, dex, time_ms)` | hourly `clearinghouseState` (and spot state): account value, margin, per-position `szi, entry_px, unrealized_micro, liq_px, leverage, cum_funding` as JSON |
| `candles` | `(coin, interval, open_ms)` | `o, h, l, c, v` (Decimal strings), `collected_at_utc` |
| `imports` | `(import_id)` / rows `(import_id, row_no)` | CSV imports (section (e)), never mixed into Hyperliquid tables |
| `journal` | `(entry_id)` append-only versions | section (g) |

- **Numbers.** Venue strings are parsed with `Decimal`; money is stored as integer micro-USDC (`round_half_even`,
  1e-6), sizes and prices as exact Decimal strings. No float ever touches a stored value.
- **Naming.** `collected_at_utc` and `backfilled` (rows fetched at first run or after a gap), never `first_seen`.
- **Integrity.** A daily `PRAGMA integrity_check`; the weekly backup (ops g2) includes the file `[OPS SYNC]`; on the
  Windows PC the file lives under the existing data root. Losing the file loses history the venue no longer serves
  (F1), so the digest warns if the backup is older than 8 days.
- **Derived data** (round trips, NAV, statistics) is never stored as truth: a pure rebuild from raw tables, cached as a
  Parquet snapshot keyed by the raw tables' max `rowid` set; a rebuild is deterministic (same rows ⇒ same bytes).

## (c) Collector (`api/data/portfolio/hl_account.py`, supervisor dataset `portfolio_hl`)

Registered in `dataset_registry` with a handler in the supervisor like other datasets `[PLAN VERIFY: handler wiring
pattern on main]`. Runs in `mysite-api` on whichever host serves the site (PC today, laptop later). Light: no lake, no
heavy job.

| Task | Cadence | Calls (weight) |
|---|---|---|
| First run per account | once | `userRole` (must be `user` or `subAccount`; `agent`/`vault`/`missing` ⇒ refused with the reason), `perpDexs`, then pages of `userFillsByTime` from `active_from_utc` until the 10,000-fill horizon, `userFunding` and `userNonFundingLedgerUpdates` in 500-element pages, `portfolio` (stored once as a cross-check series) |
| Incremental | every 5 min | `userFillsByTime`, `userFunding`, `userNonFundingLedgerUpdates` from the last stored time minus 10 min (overlap dedups by key) |
| Snapshot | every 60 min and on demand from the page (≥ 60 s apart) | `clearinghouseState` per dex the account holds or traded in the last 30 days, `spotClearinghouseState` |
| 1-minute candles | every 6 h | for each coin with a fill or an open position in the last 72 h: `candleSnapshot` 1m for the uncovered span (≤ 5,000 per call); also 1h and 1d once per day for every traded coin |

- **Budget.** A token bucket of 60 weight a minute for the whole collector (5 % of the IP limit), shared with nothing
  else (a first run of 10,000 fills costs about 600 weight, so it spreads over about 10 minutes); a 429 ⇒ exponential back-off from 30 s, `warning` state, never a tight loop.
- **Gaps.** If the newest stored fill is older than the venue's oldest returned fill on an incremental call (the
  10,000 horizon moved past it, e.g. the collector was off), the collector records a `fill-gap` row with the span and
  the page shows it on every affected chart; nothing is interpolated.
- **Health.** Each task writes `DatasetRunResult` like other datasets; `/system` and the page's `FreshnessStrip`
  show `portfolio_hl` age; a 2 h snapshot gap or 30 min incremental gap is `stale`.
- **Testnet** accounts use `api.hyperliquid-testnet.xyz` and are never summed with mainnet.

## (d) Accounting (`api/analytics/portfolio/`, pure, no I/O)

**Round trips** (`roundtrip.py`). Per `(account, dex, coin)`, fills in `(time_ms, tid)` order. The venue's
`startPosition` is the position before each fill, so the rule never trusts `dir` text:
- `startPosition = 0` ⇒ a new trade opens (`trade_id = sha256(account, coin, first tid)`).
- Same sign as the position ⇒ size added; volume-weighted average entry updated.
- Opposite sign with `|sz| ≤ |startPosition|` ⇒ partial or full close; realized price PnL =
  `closed_sz × (exit_px − avg_entry) × sign`; the trade closes when the position reaches 0.
- Opposite sign with `|sz| > |startPosition|` (a flip) ⇒ the fill is split: fraction `c = |startPosition| / |sz|`
  closes the trade, `1 − c` opens a new one on the other side; fee micro-USDC split by largest remainder so the parts
  sum exactly.
- A sequence check: each fill's `startPosition` must equal the running position of the previous fill; a mismatch (a
  gap, a liquidation transfer, a fill from before `active_from_utc`) marks the trade `incomplete` with the reason and
  keeps it out of statistics.
- Cross-check: Σ realized price PnL per fill equals the venue's `closedPnl` within 1 micro-USDC
  `[PLAN VERIFY: closedPnl sign and fee treatment]`; any mismatch is listed on the page, never hidden.
- **Funding** belongs to the trade open on that coin at the funding time (a funding row at a time with no open trade
  is `orphan-funding`, shown, not dropped). **Fees** are per fill (`fee` includes builder fee; negative = maker
  rebate). Spot fills use average cost per token; a fee paid in the base token is valued at the fill price.
- Per trade: entry/exit time and average price, max size, notional at entry, holding time, gross price PnL, fees,
  funding, **net PnL**, maker share (`crossed = false` notional / total), number of fills, TWAP flag, liquidation flag.

**Three "% PnL" per trade**, always labelled:
1. **Return on notional** = net PnL / entry notional (the trade's own price move after costs).
2. **Contribution to NAV** = net PnL / account NAV at entry (what the trade did to the account). This is the default
   `%` on the page, because it is the one that adds up across trades.
3. **Return on margin** = net PnL / initial margin, shown only in the inspector and labelled leveraged.
Plus **R** = net PnL / planned risk, only when the journal holds a planned stop (section (g)).

**NAV units and returns** (`nav_units.py`). Daily (00:00 UTC) and hourly equity from snapshots; between snapshots, and
for history before the collector started, equity is rebuilt from flows, fills, funding and archived marks (1h candle
closes; `reconstructed` flag). Units: `U` starts at `equity / 1.0`; each classified flow `CF` changes units by
`ΔU = CF / NAV_{t−}` at the flow time, so deposits and withdrawals never move NAV per unit (Step 11 F10 math).
- **TWR** over a period = `NAV_end / NAV_start − 1`. **MWR** = XIRR of the flows and end value. Periods under a year
  are never annualised (an XIRR for a shorter period is converted back with `(1 + XIRR)^{D/365} − 1`).
- An `unknown` ledger class blocks NAV from its time on (the curve stops with a `flow-unclassified` state) until the
  class table in code knows it.
- **Risk:** drawdown `1 − NAV / max NAV`, max drawdown with dates and duration, time under water, Ulcer index
  `sqrt(mean((100·DD)²))` (expanding high-water mark, labelled), daily return volatility, Sharpe and Sortino on daily
  returns (365 days, labelled per day and annualised only with ≥ 365 days), probabilistic Sharpe vs 0 with `n`.
- **Benchmark:** BTC buy-and-hold over the same window, and the same flows invested in BTC (so a deposit's timing
  effect is visible).

**Trade statistics** (`stats.py`), over closed, complete trades, each with its `n` badge (`n < 30` grey "few trades",
`30-99`, `≥ 100`): win rate, average win and loss, payoff ratio, expectancy per trade ($ and % NAV), profit factor,
largest win/loss, longest win/loss streak, average holding time; split by coin, side, holding-time bucket, weekday and
hour of entry (Brussels time), leverage bucket, maker share bucket, tag (journal).

**Excursions** (`excursion.py`). From the archived candles over `[entry, exit]` at the finest interval available for
that span (1m, else 15m, else 1h; the interval is stored and shown): MFE and MAE in % of entry price and in R when a
planned stop exists; capture = exit gain / MFE; giveback = MFE − exit gain; edge ratio = mean(MFE/ATR) / mean(MAE/ATR)
over a set (ATR(14) of 1h candles at entry). A post-exit excursion over 4 h is stored separately and shown as context
only. With fewer than 30 trades in a set, the scatter shows points but no summary line.

**Execution and costs** (`costs.py`), manual and bot trades: fees and rebates by coin and month; maker share; funding
paid vs received; **slippage proxy** = fill price vs the containing 1-minute candle's `(high + low) / 2`, signed by
side, in bps, labelled "proxy (no decision price)"; markout of maker fills at +5 min and +1 h from 1-minute closes,
signed so positive means the price moved in the fill's favour. Decision-level shortfall needs 12C.

## (e) Other venues: CSV import

- A **CSV import** for any venue (owner uploads a file on the page; `POST /api/portfolio/import`, 5 MB max). PLAN
  ships parsers for a closed list of export formats the owner names `[OWNER]`, plus one documented **generic** format
  (`time_utc, venue, account_label, instrument, side, qty, price, fee, fee_ccy, realized_pnl?, funding?`).
- Imported rows live in `imports` tables with their file `sha256`; re-importing the same file is a no-op; a different
  file overlapping the same span is refused with the overlap listed (no silent merge).
- Imported venues get round trips and statistics with the same rules (position from the running sum, since there is
  no `startPosition`), are tagged by venue, and join NAV only when the owner also imports that venue's transfers;
  otherwise they appear in trade statistics only, flagged `no-equity-curve`.
- Read-only API-key sync for centralized exchanges is **not** in r1: it needs key storage rules and is a later slice
  under its own approval.

## (f) Read routes (`api/routers/portfolio.py`)

All `GET`, account in the path, each answer with `chart_health` (new `PAGE_ROUTER_CONTRACTS` row
`"portfolio.py": {"domains": ("portfolio",), …}`) and `Server-Timing`; Python computes everything, the browser only
formats.

| Route | Query | Returns |
|---|---|---|
| `/api/portfolio/accounts` | — | labels, masked addresses, network, collector state, last fill time, gaps |
| `/api/portfolio/{acct}/summary` | `period=24h,7d,30d,ytd,all`, `basis=twr,mwr` | KPI strip, NAV and flows, drawdown now / max, Ulcer, fees, funding, trade counts |
| `/api/portfolio/{acct}/nav` | `from_ms, to_ms, res=1h,1d` | NAV per unit, equity, drawdown, BTC benchmarks, flow and gap markers |
| `/api/portfolio/{acct}/positions` | — | open positions per dex: size, notional, entry, mark, unrealized $ and %, leverage, margin, liquidation price and distance %, funding since open, open trade link |
| `/api/portfolio/{acct}/trades` | `page, page_size ≤ 100, coin, side, status, tag, from_ms, to_ms, sort` | server-paged round trips |
| `/api/portfolio/{acct}/trades/{trade_id}` | — | fills, costs, three % PnL, R, excursions, candles for replay (`[entry − 1h, exit + 1h]`, ≤ 2,000 points), journal, cross-links |
| `/api/portfolio/{acct}/analytics` | `set=…, split=…` | statistics, distributions, scatters with `n` |
| `/api/portfolio/{acct}/costs` | `period` | fees, rebates, funding, slippage proxy, markouts |
| `/api/portfolio/export` | `year, format=csv,json, ccy=eur` | section (i) |

Writes (owner data only): `POST /api/portfolio/journal`, `POST /api/portfolio/import`, `POST /api/portfolio/{acct}/refresh`
(snapshot now, rate-limited). Each write is audited (append-only), size-capped and refuses unknown fields.

## (g) Journal

- Per trade, append-only versions: `tags` (owner-defined list, each ≤ 24 chars, ≤ 8 per trade), `setup` (one tag),
  `planned_stop_px`, `planned_target_px`, `note ≤ 1,000 chars`. The journal never edits a fill or a computed number.
- **R honesty:** each journal version stores `entered_utc`. A planned stop entered after the trade's entry is shown
  with a "stop recorded after entry" mark, and statistics in R can be filtered to stops recorded before entry.
- Notes are owner text; they are shown as plain text (escaped), never fed to a model.

## (h) UI (`/portfolio`, Next.js page, LayerChart islands)

Built on the existing system: Paper / Dusk tokens from `globals.css`, `ChartStatus` on every chart, `FreshnessStrip`
(domain `portfolio`), the Pair Trading epoch bus for linked crosshairs, the Pair Trading keymap pattern for page keys
`[STEP-3/4 SYNC: when Steps 3-4 lift Quant Mode site-wide, /portfolio adopts it; until then the page uses the section
pattern of PT-UI-1]`. Times shown in Brussels time with UTC on hover.

**Header (sticky, one line):** account switcher (label + masked address, network badge; testnet in a dashed frame),
period pills `24h 7D 30D YTD All`, basis `TWR | MWR`, unit switch `$ | % NAV | R`, privacy mask (`h`: every amount
becomes `•••`, percentages stay; for screen sharing), freshness.

| Tab | Content |
|---|---|
| **Overview** | KPI strip (tabular figures): NAV per unit change, equity, net PnL, max drawdown, Ulcer, trades, win rate, fees + funding. Main chart: % NAV line with BTC benchmark and flow markers; second pane underwater drawdown. Calendar heatmap of daily % NAV (Brussels days). PnL waterfall for the period: gross price PnL → fees → funding → net. Gaps and `reconstructed` spans drawn hatched. |
| **Positions** | Read-only table (cards below 768 px): coin, side bar, size, notional, entry, mark, unrealized $ and %, leverage, liquidation distance %, funding since open, age. Click opens the open trade in the inspector. No close or cancel controls. |
| **Trades** | Server-paged round-trip table: entry time, coin, side, size, entry/exit, holding time, net $, % (unit switch), fees, funding, maker share, tags, status (`open`, `closed`, `incomplete`); expandable to fills; filters; CSV of the current view. **Inspector drawer** (420 px; bottom sheet ≤ 85 dvh on mobile): price replay with entry/exit/fill markers and the planned stop, MAE/MFE marks, cost breakdown, three % PnL, R, excursions with interval used, journal editor, links (Pair Trading timeline `[entry − 48 h, exit + 48 h]` for that coin when it is in the Pair Trading universe, `/perp` context for BTC). |
| **Analytics** | Distribution of trade % (histogram + median/mean), expectancy and win rate by split (coin, side, hour, weekday, holding time, leverage, tag), MAE vs final PnL and MFE vs capture scatters, streaks, costs over time (fees, funding, slippage proxy, markouts), every block with its `n` badge. |

- **Smoothness:** each tab loads one consolidated route; tables page on the server; charts read pre-binned series
  (≤ 2,000 points per series); crosshair readout is a fixed one-line bar, not a floating tooltip; numbers use
  `tabular-nums`; colour is never the only carrier (long/short and gains/losses also by sign, arrow and label);
  contrast passes the existing `contrast.spec.ts` in both themes.
- **Mobile 375 px:** no horizontal page overflow; tables become cards; drawer becomes a bottom sheet with a ≥ 44 px
  close target.
- **States:** empty (no account file), first-run back-fill progress, `stale`, `fill-gap`, `flow-unclassified`,
  `incomplete` trades and reconciliation mismatches are each visible text, never silent zeros.

## (i) Yearly export (data only)

`GET /api/portfolio/export?year=Y&format=csv|json&ccy=eur`, deterministic (same rows ⇒ same bytes), one file per
account and venue:
- one row per closed trade and one per funding day per coin, with separate columns: gross realized price PnL, fees
  (exchange, builder), funding paid, funding received, net; USDC and EUR;
- one row per deposit, withdrawal and transfer with hash, UTC and Brussels time;
- EUR = USDC ÷ (USD per EUR) using the ECB reference rate (F6) of the event's UTC date, or the last published rate
  before it (`rate_date` column shows which). Rates are archived on first use (`ecb_rates` table) so a later export
  repeats exactly. USDC is treated as USD 1:1, stated in the file header.
- A header line says: data export, no tax classification. The product holds no tax rates, codes or regime logic.

## (j) 12C: exec join (after Steps 9-11; `[STEP-9/10/11 SYNC]`)

- **Annotations, not a ledger mirror.** On each order it sends, the exec host posts to the PC
  `POST /api/system/exec/annotation`, signed with the Step 11 exec host key (same verification path as the
  heartbeat, `exec_link.py`): `{seq, ts_utc, mode, account_sha256, oid, decision_id, rule_set_id, sleeve,
  decision_ts_utc, decision_mid, arrival_mid, intended_sz, order_type}`. `seq` strictly increasing; replay or bad
  signature dropped and counted; unknown fields refused. The PC stores them in `exec_annotations` (append-only) and
  joins fills by `oid`. The exec host never pulls anything new; the PC never opens `exec_ledger.sqlite3`.
- **Paper and shadow fills** (Step 10 `sim_fills`) arrive the same way with `mode = shadow_paper | testnet` and are
  shown under their mode only.
- **Decision-level TCA** for exec trades: Perold implementation shortfall split into delay (`arrival − decision`),
  impact (`fill − arrival`), fees, and opportunity cost of the unfilled part (`(intended − filled) × (P_n − P_d)`, with
  `P_n` the mid at the decision's horizon; partially filled IOC orders count their unfilled size, F1); markouts at
  5 min and 1 h; averaged over rolling windows of ≥ 30 orders, never shown per single order as a result.
- **Sleeve view:** sleeve mix and per-sleeve PnL from the exec's own allocation record in the annotation (U7); the PC
  does not recompute netting.
- **Parity:** the exec trades' NAV next to Step 11's shadow replay of the same rule (`[STEP-11 SYNC: shadow series
  exposed through the same annotation channel as daily points]`).
- **Safety bar:** exec state and mode from Step 9's `GET /api/system/exec` and a two-step kill request dialog (pick
  Tier 1 pause or Tier 2 cancel-and-flatten, type `KILL`, confirm) that calls Step 9's existing
  `POST /api/system/exec/kill` unchanged. No arm, approve or reset from the browser.

## (k) Files, guards, non-goals and the Hard Exit Gate

**New (12A/12B):** `api/data/portfolio/{__init__,store,hl_account,ecb_rates,csv_import}.py`;
`api/analytics/portfolio/{roundtrip,nav_units,stats,excursion,costs,export}.py`; `api/routers/portfolio.py`;
`api/models/portfolio.py`; `web/app/portfolio/page.tsx`; `web/components/portfolio/*` (+ LayerChart islands);
`api/tests/portfolio/*`; `web/components/portfolio/__tests__/*`; `web/e2e/portfolio.spec.ts`.
**Modified:** `dataset_registry` + supervisor handler (`portfolio_hl`); `PAGE_ROUTER_CONTRACTS`; the web
freshness-coverage guard; navigation (one entry); `test_p0_guards.py` SQLite pin +1 `[P0 GUARD]`.
**12C adds:** `exec_annotations` table, the annotation route in `api/routers/system.py`, the exec-side sender
`[STEP-11 SYNC]`.

**Guards** (each with a planted violation that fails red):
1. Read-only venue access: `hl_account.py` builds requests only from the closed type list; no `/exchange` path, no
   signing import (`eth_account`, `nacl`, keys) in `api/data/portfolio/**`; a planted `{"type": "order"}` fails.
2. No address in the repo, logs or Telegram: log redaction of `0x[0-9a-fA-F]{40}` in the portfolio modules; a planted
   address in a log line fails.
3. Single opener: only `store.py` opens `portfolio.sqlite3`; raw tables refuse `UPDATE`/`DELETE`.
4. No float in money: stored money columns are integers; a planted float write fails.
5. D-2 on `/portfolio`: the verdict-word regex covers the page, its components and route strings.
6. No order controls: no route under `/api/portfolio` changes venue state; the page has no close/cancel control (DOM
   test).
7. 12C: `api/routers/portfolio.py` and `web/` never import `api.execution` or open `exec_ledger.sqlite3`; annotations
   verified by `load_pem_public_key` only.

**Non-goals:** placing or managing orders; trade advice, scores or grades; tax classification; CEX API keys (later
slice); social sharing; a second chart library; anything on `/perp` (D-33 stays as is).

**Hard Exit Gate** (fixtures and mocks in CI, no live provider call in any test):

| Gate | Pass condition |
|---|---|
| PF-G1 Archive | Recorded Hyperliquid answers (fixtures from a test account, addresses replaced): first run pages 10,000 fills in 5 calls; a repeated incremental adds 0 rows; a moved 10,000 horizon writes one `fill-gap`; an `agent` address is refused; 429 backs off; the weight bucket never exceeds 60 a minute (fake clock). |
| PF-G2 Round trips | Golden fixtures: add, partial close, full close, flip (fee split sums exactly), TWAP slices, a liquidation, a gap; property test over 5,000 random fill sequences: positions match `startPosition` chain, Σ realized = Σ `closedPnl` ± 1 micro per fill, every fee micro-USDC accounted once. |
| PF-G3 NAV | Golden: a deposit, a withdrawal and a transfer each leave NAV per unit unchanged at the flow time (0 micro); TWR over a period with flows equals the product of sub-period returns; XIRR matches a reference to 1e-9; no annualised figure under 365 days; an `unknown` flow stops the curve with `flow-unclassified`. |
| PF-G4 Statistics | Golden sets with known answers for win rate, expectancy, profit factor, Ulcer, PSR, MAE/MFE (1m, then 15m fallback), edge ratio; `n` badges correct at 29/30/99/100. |
| PF-G5 Export | Deterministic bytes; EUR uses the right `rate_date` across a weekend and a TARGET holiday; separate fee/funding/flow columns sum to net. |
| PF-G6 UI | Vitest for formatters and unit switch (no maths in the browser: a planted calculation fails a lint rule); Playwright on fixture data: four tabs, drawer, privacy mask hides every `$` amount, 375 px with 0 px horizontal overflow, `contrast.spec.ts` both themes, keyboard-only path through table → drawer → journal. |
| PF-G7 Guards | Guards 1-6 green with planted violations red (12C: 7). |
| PF-G8 No regression | Existing api and web suites green; `PAGE_ROUTER_CONTRACTS` and freshness guards include `portfolio`. |
| PF-G9 12C | Signed annotation fixture joins by `oid`; replayed or unsigned annotation dropped; IS golden case: intended 0.050 BTC, filled 0.035 at decision mid 100,000 → horizon mid 100,150 gives opportunity cost 2.25 USDC; kill dialog posts only to Step 9's route. |

Test runs follow the owner rule (15-12-26): during each build step only the touched tests; the full suites once before
the PR; CI runs both pytest halves. Pytest output with `--tb=short --no-header -rfE 2>&1 | tail -n 60`.

## Rollout

1. **12A** (archive + accounting + routes) can be built at any time: it needs no lake, no Step 1-11 code. Its
   collector should start as early as possible, because fills older than the venue's 10,000 horizon are lost (F1).
2. **12B** (page, journal, CSV import, export) right after 12A, same builder brief if the owner wants one brief.
3. **12C** after Steps 9-11 merge, inside or right after Step 11's build.

## Governance: draft D-47 (owner to approve)

- **Decision (draft):** a `/portfolio` page shows the owner's own account facts: positions, sizes, leverage, entry and
  exit prices, fills, PnL, costs and performance. They are read from the venue's public info API by address (no key),
  from owner CSV imports, and, after Steps 9-11, from signed exec annotations. The page gives no advice, scores or
  predictions (D-2 unchanged), places or changes no orders, and holds no venue key. Its only exec control is Step 9's
  existing kill request (12C).
- **Why:** owner, 18-12-26: "I need the best way to track all my trades, %pnl, etc in a clean/smooth UI".
- **Touches:** D-33 (unchanged; this exception lives on `/portfolio` only and puts nothing on `/perp`); Step 11 a5
  (the heartbeat stays size-free; sizes reach the PC only through 12C annotations, for `/portfolio`); D-42 (exec
  boundary unchanged).
- **Must not be weakened:** D-2, D-31, D-33, D-40, D-42; the exec air gap; no keys on the site host.

## Open questions (owner)

1. Decided 18-12-26 (owner card): **Hyperliquid + CSV import**. Hyperliquid account(s) synced by public address,
   CSV import for every other venue; CEX API-key sync stays out. Still `[OWNER]` at build time: the addresses (owner
   file only) and which venues' export formats get named parsers (the generic format works for all).
2. `[OWNER]` Approve D-47.

## Review log

r1 (18-12-26): first draft. Checked against `main` (web deps, routers, guards, tokens, cache writer) and the synced
specs (tree `85fe3b2`); Hyperliquid info, rate-limit and perpetuals docs read 18-12-26; `perpDexs` and
`candleSnapshot` limits probed from the cloud; ECB SDMX endpoint answered without a key.
