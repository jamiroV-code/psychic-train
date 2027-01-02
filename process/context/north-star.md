---
name: context:north-star
description: "Product direction for my_site: a personal, Tailscale-only market tracker that shows data, not verdicts, and what the approved big upgrade adds to it. Pages, invariants, exceptions and non-goals."
keywords: north star, product direction, goal, purpose, personal use, tailscale, verdicts, screener, narrative, equities, non-goals, invariants, scope, big upgrade, research, execution
date: 24-12-26
---

# North Star

**my_site is a personal tool for one trader. It shows market data as clearly as possible so the user draws their own conclusions: data, not verdicts.** The approved big upgrade adds research, backtests and a separate order program beside it. It does not turn the tracker pages into advice.

Decided 02-10-26 by the user; why and what was rejected: decisions.md. Read this file when a task touches scope, a page's purpose, or whether a feature belongs. If a request conflicts with it, the user decides; record that in decisions.md.

## What the app is

- One user, reached only over Tailscale on the user's own machine. No public endpoint, now or planned.
- Its job is display: price, % change, RSI, attention, liquidity, pair statistics, perp data, on-chain data.
- It shows no bullish/bearish calls, confidence badges, signal agreement, trend tags, PASS/FAIL views or state labels, except in the places below.

## Exceptions in force

- **PERP section (D-33):** data-model signals and the owner's confirmed perp reading. Only confirmed readings from approved models count.
- **Direction area on `/` (D-34):** the owner's confirmed readings, weighted by the owner's own rules. No default model or reading is installed.
- **BTC legs chart (D-14, D-32):** leg label and BUY/SELL markers. The chart is off `/screener` for now (D-35).
- **Pages that answer first; checks that run in CI (D-51):** active for every page (Step Q E-1).
- **Research routes and Quant Mode (D-40):** `/workbench` (charts and verdict-free transforms only), `/backtest`, and `/research/*` (directional labels and backtest statistics on `/backtest` and `/research/*` only); D-2 stays in full force on every monitoring page. Recorded by Step 3 PR 1.
- **BTC war room (D-56):** `/btc-war-room` is a monitoring page (D-2 in full: no computed phase, score, vote or verdict colour) with Bitcoin's cycles, plain indicators, neutral measured-fact marks (off by default), and the owner's own drawings and notes; computed phases stand on `/research/btc-cycles` only. Recorded by Step F F-3 PR 1.

None of them allows confidence, probabilities, edge claims, sizing, leverage or price levels.

## Pages

`/` (direction), `/screener`, `/equities`, `/narrative`, `/regime`, `/bitcoin-context`, `/pairs`, `/onchain`, `/perp`, `/pair-trading`, `/system`. Each shows data with its source, age and quality. The screener holds at most 30 coins (D-3). Narrative and Pair Trading share one coin universe.

## The big upgrade: approved, not built

Nothing below is allowed in code until the owner says go and the step's own PR records its decision in decisions.md and here. Until then the non-goals apply as written. Built early, with the owner's yes: the archives of Hyperliquid history and of the owner's own account. Order and specs: P18 in `process/MASTER-PLAN.md`.

| Adds | Only here | Decision |
|---|---|---|
| Full, never rewritten history in a research lake | Under the data root; page caches keep lean retention. **In force (D-39):** the store exists and is turned off; no page reads it | D-39 |
| Backtests, scores and directional labels on past data | `/backtest`, `/research/*`. `/workbench` gets charts and neutral transforms only. **In force (D-40):** recorded by Step 3 PR 1; routes arrive in their own steps | D-40, D-44 |
| AI that proposes hypotheses, never decides | Research only; paid use capped, 5 USD a month | D-41, D-46 |
| Orders on Hyperliquid | A separate `mysite-exec` process, armed by the owner; never the API, a page or an LLM. **Approved 30-12-26 (D-55):** strategies the owner signed trade by themselves, long and short, in more coins than BTC and ETH, and spot BTC and ETH. The site may pause, close and stop, never start; only `/trade` shows sides, sizes and stops | D-42, D-55 |
| One Linux machine at home as host, with an outside heartbeat | Still Tailscale only | D-43, D-45 |
| The owner's own trades and PnL | `/portfolio` | D-47 |
| Feeds that check and repair themselves; free AI that adds coins | Behind the scenes; the owner merges code and can undo. **In force for R1 (D-48):** every write of provider data is audited first; malformed data is refused and the last good value stays. Second sources, repairs and AI come with R2 to R5 | D-48, D-49 |
| Calculated direction readings beside confirmed ones | Direction area on `/`, `/research/direction`; real money follows confirmed readings, or calculated ones for a strategy the owner signed (D-55) | D-52, D-55 |

## Invariants (the upgrade keeps all of them)

1. **Numbers are never silently wrong.** Missing, partial, stale or insufficient data shows an explicit state. Never 0, NaN, zero-fill or a silently shortened lookback.
2. **Python computes everything.** The web app formats and renders; it never re-implements a calculation.
3. **Providers sit behind adapters** under `api/data/`, so swapping one is a one-file change.
4. **Free tiers are a constraint.** Fetching is cached and rate-limited at the adapter layer.
5. **History that cannot be re-fetched is archived** by the scheduled jobs on the host. The pytrends partial-hour fix stays protected.
6. **No verdict logic returns under another name.** Every requirement stays testable.

## Data choices

- Crypto prices: ccxt (Hyperliquid), no key. Equities: London Strategic Edge, private use only.
- Provider terms matter for private use only.
- Storage: Parquet files queried with DuckDB. Lean retention: about 200 bars of 15m data per coin; nothing stored that no page shows.
- Exception (D-39, 21-12-26): the lean-retention data choice applies to page caches only. A separate append-only bitemporal lake under the data root keeps full history for research; it shows nothing on any page by itself and never rewrites an archived value.

## Non-goals

- Signal generation, scoring, ranking-as-advice, or any bullish/bearish output.
  - Exception (D-55, 30-12-26): one page, `/trade`, shows what the system trades and why: sides, sizes, stops, largest losses and results. No probability and no confidence anywhere.
- A computed "outperforming" label, rank text or "rising/hottest" verdict on any chart.
- Auth, billing, multi-tenancy or any second user.
- Public deployment or a publicly reachable URL.
- Trade execution or order placement.
  - Exception (D-42, 21-12-26, and D-55, 30-12-26): the separate program `mysite-exec` may place orders, switched on and sized by the owner's signature only. Never the site, a page, a model or an AI; the site can show it and stop it, never start it.
- A standalone charts/indicators page.
- A preset equities ticker list.
- New paid market-data feeds, and yfinance as a provider.
- Retroactive correction of already-archived narrative or LiqTide history.
