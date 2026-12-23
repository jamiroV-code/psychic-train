---
name: research:step-12-portfolio-trade-tracking-spec
description: "Step 12 SPEC: /portfolio, the owner's own trade tracker. Every fill, funding payment and transfer of the owner's Hyperliquid account(s) is archived append-only from the public info API (address only, no key, nothing to sign), rebuilt in Python into round-trip trades with exact micro-USDC accounting, flow-neutral % NAV (TWR) next to money-weighted return, drawdown and Ulcer, per-trade % PnL three ways, MAE/MFE from archived 1-minute candles, execution and funding costs, a CSV import for other venues, a data-only yearly EUR export with ECB rates, and later (12C) a join with the Steps 9-11 exec ledger for decision-level TCA. Clean four-tab UI on the existing design system. Decision D-47 (approved 19-12-26)."
keywords: step 12, portfolio, trade tracking, trade journal, pnl, % pnl, return on notional, nav units, twr, mwr, xirr, drawdown, ulcer index, round trip, startPosition, closedPnl, funding, userFillsByTime, userFunding, userNonFundingLedgerUpdates, clearinghouseState, candleSnapshot, mae, mfe, edge ratio, maker share, fees, csv import, ecb exr, eur export, belgium, d-47, d-2, d-33, step 9, step 11, exec ledger, kill request
date: 18-12-26
revision: r1.1 (19-12-26) — owner review of r1 (2 CRITICAL, 3 HIGH, 4 MEDIUM) applied, see Review log; D-47 approved 19-12-26. r1 (18-12-26) — first draft from the owner's upload "Justowling Trade Tracking Cockpit" (18-12-26) and the owner's ask "spec this and add this in the quant upgrade, go deep, don't lower in quality, I need the best way to track all my trades, %pnl, etc in a clean/smooth UI".
status: VALIDATED-DRAFT r1.1.1 (validation 21-12-26 PASS); was DRAFT r1.1 (owner review 19-12-26 applied; D-47 approved). No PLAN, no code. 12A and 12B depend on nothing in Steps 1-11; 12C depends on Steps 9-11. D-47 approved 19-12-26.
---

# Step 12: `/portfolio`, the owner's trade tracker

**STATUS: VALIDATED-DRAFT r1.1.1 (validation 21-12-26 PASS; D-47 approved 19-12-26).** No PLAN, no code. Tags: `[STEP-n SYNC]` = must match that step's merged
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
entry/exit prices on one page is new, so **D-47** (approved 19-12-26) scopes it.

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
| U5 | Lightweight Charts v5 + LayerChart v2. | `web/package.json` on `main` has LayerChart 2.5 (Svelte islands) and no `lightweight-charts`. | LayerChart islands only on `/portfolio`, like Pair Trading; no second chart library on this page (section (h)). |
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
| F8 | Narrative P0 `test_p0_guards.py` pinned `len(SQLITE_CONNECT_ALLOWLIST) == 6`; 7 on main since PR #339, which holds 12A's opener. | 12A's opener (`api/data/portfolio/store.py`) and its raise of the pin are merged, so the rest of this step adds none `[P0 GUARD]`; Steps 1, 9 and O-1 bump it too, so PLAN uses the value on `main` at build time. |
| F9 | `cache._atomic_write_bytes` (cache.py:233; :268 on `main` 5f330572) writes via `mkstemp`, sets `0o644`, then `os.replace`. | JSON state files are readable by other site users; no extra mode handling. |
| F10 | Step 11 already specifies flow-neutral NAV units (`equity_marks.units_micro`, `capital_flows`, `ΔU = CF / NAV_{t−}`). | One pure module, `api/analytics/portfolio/nav_units.py`, owned here; Step 11 PLAN may import it instead of a second copy `[STEP-9/11 SYNC: Step 9's import boundary must list this pure module]`. |

---

## (a) Scope, accounts and the information boundary

- **Accounts.** An owner file `<DataRoot>/portfolio/accounts.json` (never written by software, never committed; bad file
  ⇒ collector `off`): `[{label, venue: "hyperliquid", network: "mainnet" | "testnet", address, include_dexes: "auto"
  | [names], active_from_utc}]`. Addresses stay out of the repo, logs and Telegram (shown on the page as the label and
  the first 6 + last 4 characters). The file is `root:mysite 0640` on the laptop (the API reads it, cannot change it)
  `[OPS SYNC]`. `[OWNER]` which addresses.
- **All mainnet rollup.** Besides each account, a virtual account `all-mainnet` sums every mainnet account (and every
  CSV venue that has transfers imported, section (e)). Transfers between the owner's own accounts (master ↔
  sub-account, by address match) are internal in the rollup and external in each single account. Testnet, paper and
  shadow modes are never in the rollup.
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
| `ledger_updates` | `(account, time_ms, hash, delta_type, token, amount_dec, raw_sha256)` | `usdc_micro` (signed; 0 when the delta is not USDC), `token` (`USDC` when absent), `amount_dec` (exact string, `"0"` when absent), `class ∈ {deposit, withdrawal, transfer_in, transfer_out, internal, spot_token_in, spot_token_out, fee, unknown}`, `raw_json`, `collected_at_utc`. Every key column is `NOT NULL` (SQLite treats NULLs as distinct in `UNIQUE`, so a nullable key would duplicate on every poll); `raw_sha256` separates two genuinely different deltas that share the rest (all-zero hashes exist). |
| `snapshots` | `(account, dex, time_ms)` | hourly `clearinghouseState` per dex and `spotClearinghouseState` (dex `spot`): account value, margin, per-position `szi, entry_px, unrealized_micro, liq_px, leverage, cum_funding`, spot balances `{token, total, hold}`, account mode, as JSON |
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
| Incremental | every 5 min | `userFillsByTime` (always `aggregateByTime: false`, so every partial fill is its own row), `userFunding`, `userNonFundingLedgerUpdates` from the last stored time minus 10 min (overlap dedups by key) |
| Snapshot | every 60 min and on demand from the page (≥ 60 s apart) | `clearinghouseState` per dex the account holds or traded in the last 30 days, `spotClearinghouseState` |
| 1-minute candles | every 6 h | for **BTC always** (benchmark, ATR, BTC-adjusted markouts) and each coin with a fill or an open position in the last 72 h: `candleSnapshot` 1m for the uncovered span (≤ 5,000 per call); also 1h and 1d once per day for BTC and every traded coin; spot tokens held get 1h for marking |

- **Budget.** One bucket for the whole collector: capacity 150 weight, refill 60 weight a minute (5 % of the IP
  limit). A call is sent when the bucket holds the call's **base** weight; the extra weight the venue charges per item
  (per 20 fills or funding rows, per 60 candles) is debited from the answer's actual item count, so the bucket may go
  negative and the next call waits for it to refill. A full 2,000-fill page (≈ 120 weight) or 5,000-candle page
  (≈ 104) therefore always fits; a first run of 10,000 fills spreads over about 10 minutes. A 429 ⇒ exponential
  back-off from 30 s, `warning` state, never a tight loop.
- **Paging.** Time-ranged calls page with `startTime = last time in the previous page` (inclusive), and the primary
  key drops the overlap. If a whole page shares one millisecond (a sweep, or funding rows at the same hour), the next
  page starts at `last_time + 1` and a `page-ms-overflow` warning is recorded with that millisecond, so any dropped
  rows are visible; a page that adds no new row and does not advance time ends paging (no infinite loop).
- **Gaps.** If the newest stored fill is older than the venue's oldest returned fill on an incremental call (the
  10,000 horizon moved past it, e.g. the collector was off), the collector records a `fill-gap` row with the span and
  the page shows it on every affected chart; nothing is interpolated.
- **Health.** Each task writes `DatasetRunResult` like other datasets; `/system` and the page's `FreshnessStrip`
  show `portfolio_hl` age; a 2 h snapshot gap or 30 min incremental gap is `stale`.
- **Account mode** (standard, unified, portfolio margin) is read and stored with each snapshot
  `[PLAN VERIFY: which info request reports it]`; a mode change starts a new NAV segment (section (d)).
- **Testnet** accounts use `api.hyperliquid-testnet.xyz` and are never summed with mainnet.

## (d) Accounting (`api/analytics/portfolio/`, pure, no I/O)

**Round trips, perps** (`roundtrip.py`). Per `(account, dex, coin)` for **perp** fills only, in `(time_ms, tid)`
order. The venue's `startPosition` is the position before each fill, so the rule never trusts `dir` text:
- `startPosition = 0` ⇒ a new trade opens (`trade_id = sha256(account, coin, first tid)`).
- Same sign as the position ⇒ size added; average entry re-weighted over the **currently open** size only
  (`avg = (open_sz × avg + add_sz × px) / (open_sz + add_sz)`), so a scale-in after a partial close does not reuse
  sizes already closed.
- Opposite sign with `|sz| ≤ |startPosition|` ⇒ partial or full close; realized price PnL =
  `closed_sz × (exit_px − avg_entry) × sign`; the trade closes when the position reaches 0.
- Opposite sign with `|sz| > |startPosition|` (a flip) ⇒ the fill is split: fraction `c = |startPosition| / |sz|`
  closes the trade, `1 − c` opens a new one on the other side; fee micro-USDC split by largest remainder so the parts
  sum exactly.
- A sequence check: each fill's `startPosition` must equal the running position of the previous fill; a mismatch (a
  gap, a liquidation transfer, a fill from before `active_from_utc`) marks the trade `incomplete` with the reason and
  keeps it out of statistics.
- Cross-check (perps only): Σ realized price PnL per fill equals the venue's `closedPnl` within 1 micro-USDC
  `[PLAN VERIFY: closedPnl sign and fee treatment]`; any mismatch is listed on the page, never hidden.
- **Funding** belongs to the trade open on that coin at the funding time (a funding row at a time with no open trade
  is `orphan-funding`, shown, not dropped). **Fees** are per fill (`fee` includes builder fee; negative = maker
  rebate).

**Spot** (`spot_lots.py`), separate from perps: per token, average-cost lots changed by spot fills **and** by spot
token transfers (`spot_token_in/out`, valued at the 1h close at that time). A sale realises `qty × (px − avg_cost)`.
No `startPosition` chain and no `closedPnl` check (the venue reports `closedPnl = 0` for spot and balances also move
outside fills). A fee paid in the base token is converted to USDC at the fill price. A spot "trade" in the trade table
runs from a zero balance to the next zero balance.
- Per trade: entry/exit time and average price, max size, **opened notional** (Σ `px × sz` of every opening and
  adding leg), **peak notional** (largest open size × its average entry), holding time, gross price PnL, fees,
  funding, **net PnL**, maker share (`crossed = false` notional / total), number of fills, TWAP flag, liquidation flag.

**Three "% PnL" per trade**, always labelled:
1. **Return on notional** = net PnL / **opened notional** (Σ `px × sz` of every opening and adding leg), so a trade
   that scaled in is not overstated. The inspector also shows net PnL / peak notional, labelled.
2. **Contribution to NAV** = net PnL / account NAV at entry (what the trade did to the account). This is the default
   `%` on the page, because it is the one that adds up across trades.
3. **Return on margin** = net PnL / initial margin, shown only in the inspector and labelled leveraged.
Plus **R** = net PnL / planned risk, only when the journal holds a planned stop (section (g)).

**Equity, the NAV numerator** (`equity.py`). Decided r1.1: **whole-account equity** in USD, labelled on the page
"Equity: whole account (perps on every dex + spot)". The perp-only alternative is not taken: it would turn every
spot ↔ perp transfer into a flow and hide spot holdings.
- **Standard mode:** `equity = Σ_dex accountValue(clearinghouseState(dex)) + Σ_token spot total × mark`, spot USDC at
  1.0, other tokens at the spot mid of the snapshot (between snapshots the 1h close). Perp collateral and spot USDC are
  separate balances in this mode, so each is counted once.
- **Unified account / portfolio margin:** collateral sits in the spot balances, so `equity = Σ_token spot total ×
  mark + Σ_dex Σ_positions unrealized PnL`; adding `accountValue` too would count the shared collateral twice.
  `[PLAN VERIFY with a recorded fixture of each mode before code: which fields carry the collateral]`.
- **`usdClassTransfer`** (spot ↔ perp) and own sub-account moves inside the rollup are class `internal`: never a
  flow, NAV per unit unchanged.
- **Golden check:** equity at each snapshot equals the last `accountValueHistory` point of the venue's `portfolio`
  answer within 0.1 %; a miss is an `equity-mismatch` state with both numbers on the page, never hidden.
- **Mode change** (standard ↔ unified ↔ portfolio margin) ends one NAV segment and starts the next at the same NAV per
  unit; the chart marks the seam.

**History before the collector started** is anchored **backward** from the first live snapshot `s0`:
`E(t) = E(s0) − PnL(t, s0] − Flows(t, s0]`, where PnL = realized + change in unrealized (marked at archived 1h closes)
+ funding − fees. Every reconstructed point carries `reconstructed` and is cross-checked against the `portfolio`
`allTime` series (a gap over 0.5 % is shown as `reconstruction-mismatch`). Before the oldest archived fill or candle
(fill horizon F1, 5,000-candle limit) the curve stops with `history-truncated`; the venue's own `allTime` series may
be drawn there dashed, labelled "venue series, not rebuilt".

**NAV units and returns** (`nav_units.py`). Daily (00:00 UTC) and hourly equity from snapshots; between snapshots
equity is marked at archived 1h closes (`reconstructed` flag). Units: `U` starts at `equity / 1.0`; each classified flow `CF` changes units by
`ΔU = CF / NAV_{t−}` at the flow time, so deposits and withdrawals never move NAV per unit (Step 11 F10 math).
- **TWR** over a period = `NAV_end / NAV_start − 1`. **MWR** = XIRR of the flows and end value. Periods under a year
  are never annualised (an XIRR for a shorter period is converted back with `(1 + XIRR)^{D/365} − 1`).
- An `unknown` ledger class blocks NAV from its time on (the curve stops with a `flow-unclassified` state) until the
  class table in code knows it. Only NAV-based numbers stop: positions, trades, trade statistics and costs do not use
  NAV and stay usable (the `% NAV` unit greys out with the reason); the offending deltas are listed in full on
  `/api/portfolio/accounts` and in the account panel.
- **Risk:** drawdown `1 − NAV / max NAV`, max drawdown with dates and duration, time under water, Ulcer index
  `sqrt(mean((100·DD)²))` (expanding high-water mark, labelled), daily return volatility, Sharpe and Sortino on daily
  returns (365 days, labelled per day and annualised only with ≥ 365 days), probabilistic Sharpe vs 0 with `n`;
  **UPI** (Ulcer performance index) = period return / Ulcer, no risk-free deduction (labelled "net, rf = 0"),
  annualised only with ≥ 365 days; a **worst 5 drawdowns** table: depth, peak, trough, recovery date (or `open`),
  days down, days to recover.
- **Benchmark:** BTC buy-and-hold over the same window, and the same flows invested in BTC (so a deposit's timing
  effect is visible).

**Trade statistics** (`stats.py`), over closed, complete trades, each with its `n` badge (`n < 30` grey "few trades",
`30-99`, `≥ 100`): win rate, average win and loss, payoff ratio, expectancy per trade ($ and % NAV), profit factor,
largest win/loss, longest win/loss streak, average holding time; split by coin, side, holding-time bucket, weekday and
hour of entry (Brussels time), leverage bucket, maker share bucket, tag (journal).

**Excursions** (`excursion.py`). From the archived candles over `[entry, exit]` at the finest interval available for
that span (1m, else 15m, else 1h; the interval is stored and shown): MFE and MAE in % of entry price and in R when a
planned stop exists; capture = exit gain / MFE; **ETD** (end-trade drawdown, giveback) = MFE − exit gain, a column in the trade table
and a mark in the replay; edge ratio = mean(MFE/ATR) / mean(MAE/ATR)
over a set (ATR(14) of 1h candles at entry). A post-exit excursion over 4 h is stored separately and shown as context
only. With fewer than 30 trades in a set, the scatter shows points but no summary line.

**Execution and costs** (`costs.py`), manual and bot trades: fees and rebates by coin and month; maker share; funding
paid vs received; **slippage proxy** = fill price vs the containing 1-minute candle's `(high + low) / 2`, signed by
side, in bps, labelled "proxy (no decision price)"; markout of maker fills at +5 min and +1 h from 1-minute closes,
signed so positive means the price moved in the fill's favour, shown **raw and BTC-adjusted** side by side (adjusted =
coin return − β × BTC return over the same horizon, β from the prior 30 days of 1h returns, clipped to [0, 3],
labelled; BTC's own fills show raw only). Decision-level shortfall needs 12C.

## (e) Other venues: CSV import

- A **CSV import** for any venue (owner uploads a file on the page; `POST /api/portfolio/import`, 5 MB max). PLAN
  ships parsers for a closed list of export formats the owner names `[OWNER]`, plus one documented **generic** format
  (`time_utc, venue, account_label, instrument, instrument_type, side, qty, price, fee, fee_ccy, realized_pnl?,
  funding?`) with `instrument_type ∈ {perp, spot, equity}`: `perp` rows use the round-trip rules, `spot` and `equity`
  rows the lot rules of `spot_lots.py`; an unknown type refuses the file.
- Imported rows live in `imports` tables with their file `sha256`; re-importing the same file is a no-op; a different
  file overlapping the same span is refused with the overlap listed (no silent merge).
- **Reversal, not delete:** a wrong import is undone by an append-only `import_reversals` row (`import_id`,
  `reversed_utc`, reason); its rows drop out of every computation from then on and stay in the file for audit. A
  corrected file can then be imported over the same span.
- Imported venues get round trips and statistics with the same rules (position from the running sum, since there is
  no `startPosition`), are tagged by venue, and join NAV only when the owner also imports that venue's transfers;
  otherwise they appear in trade statistics only, flagged `no-equity-curve`.
- Read-only API-key sync for centralized exchanges is **not** in r1: it needs key storage rules and is a later slice
  under its own approval.

## (f) Read routes (`api/routers/portfolio.py`)

All `GET`, account in the path (`{acct}` is an account label or `all-mainnet`, the rollup of section (a);
`refresh` refuses the rollup), each answer with `chart_health` (new `PAGE_ROUTER_CONTRACTS` row
`"portfolio.py": {"domains": ("portfolio",), …}`) and `Server-Timing`; Python computes everything, the browser only
formats. Any hand-run writer CLI PLAN adds (e.g. a 1m candle catch-up) calls `cache.require_single_root()` first and
joins `test_cache_split_roots.py` (main #336) `[PLAN VERIFY]`.

| Route | Query | Returns |
|---|---|---|
| `/api/portfolio/accounts` | — | labels, masked addresses, network, account mode, collector state, last fill time, gaps, and every `unknown` ledger delta in full (time, type, token, amount, hash, raw fields without the address) so the owner sees what blocks NAV |
| `/api/portfolio/{acct}/summary` | `period=24h,7d,30d,ytd,all`, `basis=twr,mwr` | KPI strip, NAV and flows, drawdown now / max, Ulcer, fees, funding, trade counts |
| `/api/portfolio/{acct}/nav` | `from_ms, to_ms, res=1h,1d` | NAV per unit, equity, drawdown, BTC benchmarks, flow and gap markers |
| `/api/portfolio/{acct}/positions` | — | open positions per dex: size, notional, entry, mark, unrealized $ and %, leverage, margin, liquidation price and distance %, funding since open, open trade link |
| `/api/portfolio/{acct}/trades` | `page, page_size ≤ 100, coin, side, status, tag, from_ms, to_ms, sort` | server-paged round trips |
| `/api/portfolio/{acct}/trades/{trade_id}` | — | fills, costs, three % PnL, R, excursions (MAE, MFE, ETD), replay series (section (h)), journal, cross-links |
| `/api/portfolio/{acct}/analytics` | `set=…, split=…` | statistics, distributions, scatters with `n` |
| `/api/portfolio/{acct}/costs` | `period` | fees, rebates, funding, slippage proxy, markouts |
| `/api/portfolio/export` | `year, format=csv,json, ccy=eur` | section (i) |

Writes (owner data only): `POST /api/portfolio/journal`, `POST /api/portfolio/import`, `POST /api/portfolio/{acct}/refresh`
(snapshot now, rate-limited). Each write is audited (append-only), size-capped and refuses unknown fields.

## (g) Journal

- Per trade, append-only versions: `tags` (owner-defined list, each ≤ 24 chars, ≤ 8 per trade), `setup` (one tag),
  `planned_stop_px`, `planned_target_px`, `note ≤ 1,000 chars`. The journal never edits a fill or a computed number.
- Open trades are journaled from the **Positions** tab too (same editor), so a stop can be recorded while the trade
  runs.
- **R honesty:** each journal version stores `entered_utc`. A planned stop entered after the trade's entry is shown
  as "stop recorded +Xm after entry" (minutes, or hours/days past 120 min), and statistics in R can be filtered to
  stops recorded before entry.
- Notes are owner text; they are shown as plain text (escaped), never fed to a model.

## (h) UI (`/portfolio`, Next.js page, LayerChart islands)

Built on the existing system: Paper / Dusk tokens from `globals.css`, `ChartStatus` on every chart, `FreshnessStrip`
(domain `portfolio`), the Pair Trading epoch bus for linked crosshairs, the Pair Trading keymap pattern for page keys
`[STEP-3/4 SYNC: when Steps 3-4 lift Quant Mode site-wide, /portfolio adopts it; until then the page uses the section
pattern of PT-UI-1]`. Times shown in Brussels time with UTC on hover.

**Header (sticky; one line at ≥ 1024 px, two rows below):** row 1 account switcher (label + masked address, network
badge; testnet in a dashed frame; `All mainnet` first) and freshness; row 2 period pills `24h 7D 30D YTD All`, basis
`TWR | MWR`, unit switch `$ | % NAV | R`, privacy mask.

**Privacy mask** (`h`, for screen sharing): every USD amount and every size becomes `•••`: sizes, notional, margin,
equity, PnL $, fee and funding $, liquidation and entry/exit **prices stay** (they are market prices, not account
facts), the `$` Y-axis ticks and the crosshair readout; percentages and R stay. "CSV of the current view" is disabled
while masked. The state persists in `sessionStorage` (`portfolio.mask`), so a reload during a screen share stays
masked; a new browser session starts unmasked.

| Tab | Content |
|---|---|
| **Overview** | KPI strip (tabular figures): NAV per unit change, equity, net PnL, max drawdown, Ulcer, trades, win rate, fees + funding. Main chart: % NAV line with BTC benchmark and flow markers; second pane underwater drawdown. Calendar heatmap of daily % NAV (Brussels days). PnL waterfall for the period: gross price PnL → fees → funding → net. Gaps and `reconstructed` spans drawn hatched. |
| **Positions** | Read-only table (cards below 768 px): coin, side bar, size, notional, entry, mark, unrealized $ and %, leverage, liquidation distance %, funding since open, age. Click opens the open trade in the inspector. No close or cancel controls. |
| **Trades** | Server-paged round-trip table: entry time, coin, side, size, entry/exit, holding time, net $, % (unit switch), fees, funding, maker share, tags, status (`open`, `closed`, `incomplete`); expandable to fills; filters; CSV of the current view. **Inspector drawer** (420 px; bottom sheet ≤ 85 dvh on mobile): the **replay** (below), cost breakdown, three % PnL, R, excursions with interval used, journal editor, links (Pair Trading timeline `[entry − 48 h, exit + 48 h]` for that coin when it is in the Pair Trading universe, `/perp` context for BTC; `/workbench` `[entry − 24 h, exit + 24 h]` only once that route exists, D-40 / Steps 3-4). |
| **Analytics** | Distribution of trade % (histogram + median/mean), expectancy and win rate by split (coin, side, hour, weekday, holding time, leverage, tag), MAE vs final PnL and MFE vs capture scatters, streaks, costs over time (fees, funding, slippage proxy, markouts), every block with its `n` badge. |

**Replay contract** (LayerChart islands, no second chart library on `/portfolio`): two panes with one synced X axis through the Pair
Trading epoch bus (`epoch-sync.ts`); pane 1 price as candles over `[entry − 1 h, exit + 1 h]` (finest archived
interval, ≤ 2,000 bars, interval shown) with fill markers sized by fill size (hidden size under the mask), entry and
exit lines, the planned stop and target, and MAE / MFE / ETD marks; pane 2 open position size (or % of peak under the
mask) as a step line, with funding ticks. Candles are drawn with LayerChart rule + rect marks
`[PLAN VERIFY: whether LayerChart 2.5 ships an OHLC mark; if not, rule (wick) + rect (body)]`. Scrubbing with keys
`← →` steps one bar.

- **Smoothness:** each tab loads one consolidated route; tables page on the server; charts read pre-binned series
  (≤ 2,000 points per series); crosshair readout is a fixed one-line bar, not a floating tooltip; numbers use
  `tabular-nums`; colour is never the only carrier: long is `▲ Long`, short is amber `▼ Short` (text + glyph), a
loss is red with a minus sign, and the liquidation-distance badge is red with the text "liq. within X %" and an
outline, so short (amber) and danger (red) never rely on hue alone;
  contrast passes the existing `contrast.spec.ts` in both themes.
- **Mobile 375 px:** no horizontal page overflow; tables become cards; drawer becomes a bottom sheet with a ≥ 44 px
  close target; charts set `touch-action: pan-y`, so a vertical swipe scrolls the page and a horizontal drag scrubs
  the crosshair.
- **States:** empty (no account file), first-run back-fill progress, `stale`, `fill-gap`, `flow-unclassified`,
  `history-truncated`, `reconstruction-mismatch`, `equity-mismatch`, `page-ms-overflow`,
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
- a **year-end block** at 31 Dec 23:59:59 UTC: balances per token and open positions (size, entry, mark, unrealized)
  in USDC and EUR (the last ECB rate on or before 31 Dec), from the snapshot nearest before that second (its time is
  shown);
- fees paid in a non-USDC token (spot) are converted to USDC at that fill's price, column `fee_conv_px`.
- A header line says: data export, no tax classification. The product holds no tax rates, codes or regime logic.

## (j) 12C: exec join (after Steps 9-11; `[STEP-9/10/11 SYNC]`)

- **Annotations, not a ledger mirror.** On each order it sends, the exec host posts to the PC
  `POST /api/system/exec/annotation`, signed with the Step 11 exec host key (same verification path as the
  heartbeat, `exec_link.py`): `{kind, seq, ts_utc, mode, account_sha256, oid, side, decision_id, dossier_id,
  campaign_id, rule_set_id, sleeve, direction_snapshot_hash, decision_ts_utc, horizon_minutes, decision_mid,
  arrival_mid, intended_sz, order_type, client_id}` for `kind = order`; all numbers as decimal strings or integers (no floats).
- **Signing bytes** are the house canonical JSON of Steps 9 and 11 (sorted keys, `(",", ":")`, `allow_nan=False`, the
  `confirmation_log` / `direction_store` form on main), not RFC 8785: the exec host already signs commands and
  ledger digests in that form, one serializer avoids a second code path to get wrong, and with string/int values and
  ASCII keys the two forms give the same bytes anyway.
- **Acceptance:** `ts_utc` within ± 300 s of the PC clock; `seq` strictly increasing; a re-send of an already stored
  `(seq, payload_sha256)` returns 200 `duplicate` and changes nothing (safe retry); the same `seq` with a different
  sha, a lower `seq`, a bad signature or an unknown field is refused and counted. The PC stores them in `exec_annotations` (append-only) and
  joins fills by `oid`. The exec host never pulls anything new; the PC never opens `exec_ledger.sqlite3`.
- **Shadow fills** (corrected 23-12-26). An order annotation has no price, size or fee of a fill: for real orders those come from the venue. Nobody but
  exec knows a simulated fill, so in `shadow_paper` exec also sends, on the same route and with the same acceptance rules:
  - `kind = sim_fill`: `{kind, seq, ts_utc, mode, client_id, fill_no, instrument, side, px, sz, fee_usdc, liquidity ∈ {maker, taker}, reduce_only, cause ∈
    {order, protective_stop}, fill_ts_utc}`;
  - `kind = sim_funding`: `{kind, seq, ts_utc, mode, instrument, funding_hour_utc, rate, amount_usdc}`.
  They join on exec's own order number `client_id`, because there is no venue `oid`. The order annotation gets `client_id` as well, in every
  mode; its `oid` is null in `shadow_paper`. `UNIQUE(mode, client_id, fill_no)`. A `sim_fill` or `sim_funding` with any other mode is refused (`sim-kind-in-real-mode`).
  A shadow fill never enters a real account's round trips, NAV, export or rollup; it is shown under its mode only.
- **Late messages.** The sender keeps an outbox; `ts_utc` is the time of sending, `fill_ts_utc` the time of the fill. So a fill made while the site was down
  still arrives, and the ± 300 s rule keeps its meaning.
- **Testnet fills** are real venue data: 12A reads them by address from the testnet API when the owner lists that account. No `sim_fill`.
- **Key per process.** `mysite-exec-paper` cannot read the live exec's host key. It gets its own, made the same way, and the site accepts that key only with
  `mode = shadow_paper | testnet`, and the live key only with `mode = live`. `seq` counts per key.
- **Decision-level TCA** for exec trades: Perold implementation shortfall with side `s = +1` buy / `−1` sell (corrected 23-12-26: the sign was
  missing, so a sell came out reversed), split into delay (`s · (arrival − decision) · filled`), impact (`s · (fill − arrival) · filled`), fees, and the cost of the unfilled part
  `opportunity_at_horizon = s · (intended − filled) · (P_n − P_d)`, with
  `P_n` the close of the PC's archived 1-minute candle containing `decision_ts_utc + horizon_minutes`; the collector
  archives 1m candles for every coin with an annotation; before the horizon the cost is `pending`, without the candle
  `pn-missing` and not shown; partially filled IOC orders count their unfilled size, F1); markouts at 5 min and 1 h,
  raw and BTC-adjusted; averaged over rolling windows of ≥ 30 orders, never shown per single order as a result.
- **Two totals, two names.** Step 11's TCA report prices the unfilled part at the mid at cancel (`opportunity_at_cancel`), this page at the end of the horizon. Delay,
  impact, fees and funding must be equal to the micro-USDC in both; the last term and so the total differ by design. The page writes "Shortfall, unfilled part
  priced after <horizon>", never just "implementation shortfall", and shows no figure from the TCA report beside it without its own label.
- **Blocked and skipped intents:** `kind = intent_blocked` annotations (rule, decision id, reason code from Step 9's
  firewall / kill state) form an intents log next to the fills, so the page shows what the system did **not** trade.
- **Decay tracks:** `kind = decay_state`, one per rule set per day, carries Step 11's CUSUM and SPRT statistics and
  thresholds `[STEP-11 SYNC: field names]`; drawn as two small tracks under the exec NAV, with the threshold line,
  no colour-only state.
- **Links** from an exec trade to `/system` (exists) and to `/`, `/research`, `/backtest` for its dossier and
  campaign only once those routes exist at 12C build time (none of the three serves that today).
- **Sleeve view:** sleeve mix and per-sleeve PnL from the exec's own allocation record in the annotation (U7); the PC
  does not recompute netting.
- **Parity:** the exec trades' NAV next to Step 11's shadow replay of the same rule (`[STEP-11 SYNC: shadow series
  exposed through the same annotation channel as daily points]`).
- **Safety bar:** exec state and mode from Step 9's `GET /api/system/exec` and a two-step kill request dialog (pick
  Tier 1 pause or Tier 2 cancel-and-flatten, type `KILL`, confirm) that calls Step 9's existing
  `POST /api/system/exec/kill` unchanged. No arm, approve or reset from the browser.

## (k) Files, guards, non-goals and the Hard Exit Gate

**New (12A/12B):** `api/data/portfolio/{__init__,store,hl_account,ecb_rates,csv_import}.py` (`__init__`, `store` and `hl_account` are merged with PR #339);
`api/analytics/portfolio/{roundtrip,spot_lots,equity,nav_units,stats,excursion,costs,export}.py`; `api/routers/portfolio.py`;
`api/models/portfolio.py`; `web/app/portfolio/page.tsx`; `web/components/portfolio/*` (+ LayerChart islands);
`api/tests/portfolio/*`; `web/components/portfolio/__tests__/*`; `web/e2e/portfolio.spec.ts`.
**Modified:** `dataset_registry` + supervisor handler (`portfolio_hl`); `PAGE_ROUTER_CONTRACTS`; the web
freshness-coverage guard; navigation (one entry); `test_p0_guards.py` SQLite pin +1 `[P0 GUARD]` (dataset, handler and pin are merged with PR #339).
**12C adds:** `exec_annotations` table, the annotation route in `api/routers/system.py`, the exec-side sender
`[STEP-11 SYNC]`.

**Guards** (each with a planted violation that fails red):
1. Read-only venue access: `hl_account.py` builds requests only from the closed type list; no `/exchange` path, no
   signing import (`eth_account`, `nacl`, keys) in `api/data/portfolio/**`; a planted `{"type": "order"}` fails.
2. No address in the repo, logs or Telegram: log redaction of `0x[0-9a-fA-F]{40}` in the portfolio modules; a planted
   address in a log line fails.
3. Single opener: only `store.py` opens `portfolio.sqlite3`; raw tables refuse `UPDATE`/`DELETE`.
4. No float in money: stored money columns are integers; a planted float write fails.
5. D-2 on `/portfolio`: the page, its components and route strings pass `BANNED_COPY_RE`
   (`tooling_guards/test_freshness_coverage_guards.py`: aggressive, delta-neutral, passive, bullish, bearish; so the
   page says **maker / taker**, never "passive") plus a `/portfolio` verdict list (word-bounded: recommend, suggest,
   signal, score, rating, grade, verdict, confidence, outperform, "good trade", "bad trade"). The Pair Trading E2E
   list (which also bans profit, loss, buying, selling) is **not** reused: it applies to Pair Trading pages only, and
   account facts need those words. The guard pins a whitelist of neutral account terms that must stay allowed:
   profit, loss, net PnL, win rate, profit factor, payoff ratio, expectancy, edge ratio, maker, taker, long, short,
   liquidation, drawdown.
6. No order controls: no route under `/api/portfolio` changes venue state; the page has no close/cancel control (DOM
   test).
7. 12C: `api/routers/portfolio.py` and `web/` never import `api.execution` or open `exec_ledger.sqlite3`; annotations
   verified by `load_pem_public_key` only.

**Non-goals:** placing or managing orders; trade advice, scores or grades; tax classification; CEX API keys (later
slice); social sharing; a second chart library; anything on `/perp` (D-33 stays as is).

**Hard Exit Gate** (fixtures and mocks in CI, no live provider call in any test):

| Gate | Pass condition |
|---|---|
| PF-G1 Archive | Recorded Hyperliquid answers (fixtures from a test account, addresses replaced): first run pages 10,000 fills in 5 calls; every fills request carries `aggregateByTime: false`; a repeated incremental adds 0 rows; a page that is all one millisecond records `page-ms-overflow` and ends; a moved 10,000 horizon writes one `fill-gap`; an `agent` address is refused; 429 backs off; the bucket never holds more than 150 and refills at most 60 weight a minute, a full 2,000-fill page is sent and debited after the answer (fake clock); BTC 1m candles are archived with no BTC position. |
| PF-G2 Round trips | Golden fixtures: add, partial close, full close, flip (fee split sums exactly), TWAP slices, a liquidation, a gap; property test over 5,000 random fill sequences: positions match `startPosition` chain, Σ realized = Σ `closedPnl` ± 1 micro per perp fill, every fee micro-USDC accounted once; scale-in after a partial close re-weights over the open size only; spot lots golden (buy, token transfer in, partial sale, fee in base token) never run the perp checks; return on notional uses opened notional. |
| PF-G3 NAV | Golden: a deposit, a withdrawal and a transfer each leave NAV per unit unchanged at the flow time (0 micro); TWR over a period with flows equals the product of sub-period returns; XIRR matches a reference to 1e-9; no annualised figure under 365 days; an `unknown` flow stops the curve with `flow-unclassified` while trades and statistics still answer; recorded standard and unified fixtures give equity within 0.1 % of `accountValueHistory`; a `usdClassTransfer` leaves NAV per unit unchanged; a mode change starts a segment at the same NAV per unit; backward anchoring matches a reference rebuild, and points before the fill horizon carry `history-truncated`; the rollup treats own-account transfers as internal. |
| PF-G4 Statistics | Golden sets with known answers for win rate, expectancy, profit factor, Ulcer, UPI, worst 5 drawdowns (incl. an open one), PSR, MAE/MFE/ETD (1m, then 15m fallback), edge ratio, BTC-adjusted markout; `n` badges correct at 29/30/99/100. |
| PF-G5 Export | Deterministic bytes; EUR uses the right `rate_date` across a weekend and a TARGET holiday; separate fee/funding/flow columns sum to net; year-end block at 31 Dec 23:59:59 UTC in USDC and EUR; a base-token fee converted at its fill price; a reversed import drops out and the corrected file imports; an unknown `instrument_type` refuses the file. |
| PF-G6 UI | Vitest for formatters and unit switch (no maths in the browser: a planted calculation fails a lint rule); Playwright on fixture data: four tabs, drawer, privacy mask hides every `$` amount, size, notional, margin and `$` axis tick and survives a reload (sessionStorage), header is two rows at 1023 px and one at 1024 px, a vertical swipe on a chart scrolls the page at 375 px, short and liquidation badges carry text + glyph, 375 px with 0 px horizontal overflow, `contrast.spec.ts` both themes, keyboard-only path through table → drawer → journal. |
| PF-G7 Guards | Guards 1-6 green with planted violations red (12C: 7). |
| PF-G8 No regression | Existing api and web suites green; `PAGE_ROUTER_CONTRACTS` and freshness guards include `portfolio`. |
| PF-G9 12C | A `sim_fill` joins by `client_id`, shows under `shadow_paper` only and changes no real figure; the same message with `mode = live`, or signed with the other process's key, is refused; a fill made 2 hours before sending is stored with its own time. Signed annotation fixture joins by `oid`; an identical re-send returns `duplicate`, a changed payload with the same `seq`, a stale `ts_utc` (> 300 s) or an unsigned annotation is refused; `P_n` read from the archived 1m candle, `pending` before the horizon; `intent_blocked` and `decay_state` fixtures render; IS golden case: intended 0.050 BTC, filled 0.035 at decision mid 100,000 → horizon mid 100,150 gives `opportunity_at_horizon` 2.25 USDC, and −2.25 USDC for the same order as a sell; kill dialog posts only to Step 9's route. |

Test runs follow the owner rule (15-12-26): during each build step only the touched tests; the full suites once before
the PR; CI runs both pytest halves. Pytest output with `--tb=short --no-header -rfE 2>&1 | tail -n 60`.

## Rollout

1. **12A** (archive + accounting + routes) can be built at any time: it needs no lake, no Step 1-11 code. Its
   collector should start as early as possible, because fills older than the venue's 10,000 horizon are lost (F1).
2. **12B** (page, journal, CSV import, export) right after 12A, same builder brief if the owner wants one brief.
3. **12C** after Steps 9-11 merge, inside or right after Step 11's build.

## Governance: D-47 (APPROVED 19-12-26 by the owner, as drafted)

- **Decision:** a `/portfolio` page shows the owner's own account facts: positions, sizes, leverage, entry and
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
2. Decided 19-12-26: D-47 approved as drafted (owner review of r1).
3. Decided in r1.1 (owner review offered either): equity is whole-account (perps on every dex + spot), not perp-only.

## Review log

r1 (18-12-26): first draft. Checked against `main` (web deps, routers, guards, tokens, cache writer) and the synced
specs (tree `85fe3b2`); Hyperliquid info, rate-limit and perpetuals docs read 18-12-26; `perpDexs` and
`candleSnapshot` limits probed from the cloud; ECB SDMX endpoint answered without a key.

r1 → r1.1 (19-12-26), owner review of r1 ("PASS WITH PATCHES"; D-47 approved). Every point checked against `main`
(`origin/main` 2133073 and later), the synced specs (tree `38f9316`) and the Hyperliquid docs before it was taken.

| Review point | Result |
|---|---|
| C1 equity formula per account mode, whole-account vs perp-only, backward anchoring, `history-truncated` | Taken: whole-account chosen (section (d) Equity); formulas for standard and unified/PM with a fixture `[PLAN VERIFY]`; golden check vs `accountValueHistory` 0.1 %; backward anchor from the first snapshot with a 0.5 % cross-check vs `allTime`; mode change = new segment. |
| C2 ledger key with token/amount; perps-only `startPosition` / `closedPnl`; % on opened or peak notional; avg entry over open size | Taken: key `(account, time_ms, hash, delta_type, token, amount_dec, raw_sha256)` all NOT NULL; separate `spot_lots.py`; opened notional default, peak in the inspector; re-weighting over the open size. |
| H1 bucket ≥ 150 with debit after the answer, `aggregateByTime: false`, same-ms paging, BTC candles always | Taken (section (c), PF-G1). |
| H2 All-mainnet rollup; BTC-adjusted markouts; UPI; worst 5 drawdowns; ETD; 2-row header < 1024 px; 2-pane synced replay; touch scroll; non-colour short vs danger | Taken. LayerChart candle mark is a `[PLAN VERIFY]` with a rule + rect fallback (no second chart library). |
| H2 `/workbench` link `[entry − 24 h, exit + 24 h]` | Taken with a condition: `/workbench` does not exist on `main` (D-40 / Steps 3-4 open), so the link appears only once the route exists. |
| H3 12C links to `/`, `/research`, `/backtest`, `/system`; intents log; CUSUM/SPRT tracks | Taken: `intent_blocked` and `decay_state` annotation kinds; `/system` link now; `/research` and `/backtest` do not exist on `main`, so those links wait for their routes. |
| H3 `P_n` source; payload fields side, horizon_minutes, dossier_id, campaign_id, direction_snapshot_hash; ± 300 s; idempotent re-send | Taken. |
| H3 RFC 8785 JCS signing | Not taken: Steps 9 and 11 and `main` (`confirmation_log.py`, `direction_store.py`) use one house canonical JSON (sorted keys, compact separators, `allow_nan=False`); a second serializer adds risk, and with string/int values and ASCII keys both give the same bytes. |
| H3 [OPS SYNC] `BindReadOnlyPaths` / `BindPaths` for `mysite-api` | Not needed: the ops spec's `mysite-api` unit already has `ReadWritePaths=/var/lib/my_site` (the whole data root), so `portfolio/accounts.json` and `state/portfolio/` are reachable without a unit change. Kept: `accounts.json` `root:mysite 0640`. No unit file changes, so no new units-guard row. |
| M1 privacy mask covers sizes, notional, margin, fee/funding $, `$` ticks; sessionStorage | Taken (prices stay visible: market data, not account facts). |
| M2 unknown deltas exposed, other tabs usable | Taken: listed in `/api/portfolio/accounts`; only NAV-based numbers stop. |
| M3 CSV `instrument_type`; append-only `import_reversals` | Taken. |
| M4 year-end balances and positions in USDC + EUR; non-USDC spot fee at fill price | Taken (section (i), PF-G5). |
| M5 journal open trades from Positions; "+Xm after entry" | Taken. |
| M6 whitelist neutral terms in Guard 5 | Taken with a correction: `BANNED_COPY_RE` on `main` bans "passive", so the page says maker / taker; the Pair Trading E2E word list (bans profit, loss, selling) is not reused; the guard pins a neutral-term whitelist. |

r1.1 → r1.1.1 (validation against `main` 5f330572, 21-12-26; Gate PASS, 0 CRITICAL, 0 HIGH): F9 line cite; hand-run CLI rule
(main #336) in (f). `PAGE_ROUTER_CONTRACTS` row was already in (f). Report: `validation-step08a-step12_21-12-26.md`.

## Audit fixes (22-12-26, checked against main 6e68b9db)

The owner had an agent audit the full set. Where this section and older text differ, this section wins.

| Point | Fix |
|---|---|
| Chart library | The rule "no second chart library" covers `/portfolio` only. Step 3 brings Lightweight Charts to `/workbench` by dynamic import; the two do not conflict. |
| PR #339 and the guard count | #339 (the archive half of 12A) was merged on 22-12-26. The pin on main is now 7; Steps 1, 9 and O-1 count from there. 12A's accounting and routes, and 12B, are not built. |
| Nav | `/portfolio` has the chord `g l` (Step 4). |
| Shadow fills in 12C (found 23-12-26) | They could not "arrive the same way", because the signed message had no field for them and refuses unknown fields. Two message kinds added in (j), a join on `client_id`, and a separate key for the paper process. |
| Shortfall formula in 12C (23-12-26) | Side sign added to every term; the last term is named `opportunity_at_horizon`, because Step 11 measures it at cancel. |
| Step Q (approved 23-12-26): page | The page question of `/portfolio`: "What do I hold, and what did it make or lose?" Its main surface is positions and net value. Its PLAN also writes the budget file of the page (Step Q section (b); rule in handover section 7). No change of scope. |
| Consistency check (23-12-26) | The status said draft r1.1; the file list and F8 now say which part PR #339 has already brought to main. |
