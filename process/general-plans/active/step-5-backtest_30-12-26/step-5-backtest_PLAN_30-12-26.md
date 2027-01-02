---
name: plan:step-5-backtest
description: "Step 5 of the big upgrade with MF-4 and the additions of the trading system: one replay engine that never sees the future, books money in whole micro-dollars, and runs a direction rule, a basket, several strategies on one account and the momentum factor. Seven PRs, no page, no real result before Step 6."
date: 30-12-26
status: PLANNED; plan check PASS (30-12-26); waits for ENTER EXECUTE MODE
metadata:
  node_type: memory
  type: plan
---

# Step 5 + MF-4: replay engine - PLAN

**Date**: 30-12-26
**Status**: PLANNED, plan check PASS. The Gate line is the checker's; the builder only copied it.
**Complexity**: COMPLEX (seven PRs, two new packages, no router, no page)

Specs, all on `claude/quant-step1-specs` (`153b67be`): `step-05-backtest-engine-spec.md` (**S5**), `trading-system-amendments_28-12-26.md` (**TS**), `step-F-finder-btc-war-room-spec.md` 1.3 and 3.2 (**SF**), `momentum-factor_SPEC_14-12-26.md` sections 3 to 5, 8 and 18 (**MF**), `step-V-direction-model-spec.md` (**SV**). Where they differ, TS and SF win over S5 and MF. They hold every formula, limit and gate. This plan does not repeat them; it fixes the order, the open points and the differences with today's code.

## Overview

The site can already say what the compass says now, and how often each market state occurred. It cannot say what a rule would have earned. Step 5 builds the engine that can: it walks through the past one decision at a time, knows at each moment only what was known then, fills later than it decides, and pays fees, slippage, funding and forced closing.

**It shows no result on real prices.** That stays closed until Step 6 has its ledger, because a look before the count makes every later test worthless. In Step 5 the engine proves itself on made-up prices.

## Scope

In: S5 (a) to (f), addendum MF-4, TS section 4 "Step 5", TS 3.1 step A and the price part of step B, TS 3.2 (the shared folder and the three strategies as code), the exit building blocks of SF 3.2.
Out: every non-goal of S5 except spot; the kind `trend_book` (SV, phase V-4); the locked numbers of any strategy (its own plan, with Step 6); campaigns, grades, statistics and the ledger (Step 6); orders (Step 9); any route or page.

## Facts checked for this plan (30-12-26, `main` `9e627e37`)

| # | Fact | Consequence |
|---|---|---|
| F1 | `direction_state/accept.py` is on `main` and is the only place with the rule for "accept" (V-G1). It has **no memory**: an old reading is not kept | S5's text "the earlier confirmation is kept" is out of date. P2 |
| F2 | `main` has `price_sources(today, daily)` (#434): 22 of the catalogue's sources from any daily bars, and `direction_replay.py`: all five lanes every 4 hours since 2021, from hourly Binance futures bars | `catalogue.py` and `lanes.py` of S5 become a few lines. `direction_replay.read` itself is **not** used: it knows no `ingest_cutoff` and starts in 2020 |
| F3 | `ohlcv:hyperliquid-perp:*` (S5's bars) is a copy of a page cache of 200 bars. The archive series `ohlcv:hyperliquid-perp-all:<coin>:{1h,4h,1d}` holds every coin, 208 days of hours and all days | P4 |
| F4 | `funding:hyperliquid-perp-all:<coin>:1h:rate` stands at the hour that **opens** the period, S5's event series at the payment. Old eight-hour payments are already divided over their hours by the store | P4. Read at the wrong end, funding is an hour late |
| F5 | The hourly archive since 21-12-26 holds the margin table of **all 235** names (7 tables, the same in all 257 files). BTC, ETH, SOL and HYPE have two tiers. 177 names are tradable, 90 of them with a highest leverage above 3; 8 are `strictIsolated` | S5 and MF expected BTC and ETH only and a guess for the rest. P5 |
| F6 | Half of the impact spread, middle value per coin over 9 days: 0.22 bp above 500 million dollars a day, 0.65 (100 to 500), 1.64 (25 to 100), 2.58 (5 to 25), 4.27 (1 to 5), 16.6 below 1. The largest single coin at 5 to 25 million: 57.5 | MF's prior (1, 3, 8, 20, 50) is on the careful side in the middle, not for every coin. P6 |
| F7 | The research worker on Linux can read the store only while the API has it open; S1's plan leaves the repair to this step | P15 |
| F8 | Polars, SciPy, the panel pipeline and MF-3's cross-section operations are on `main`. Of S5's five basket operations only `log_return` exists | PR 4 adds four |
| F9 | AC-MF-7 asks a measurement of the store after 30 days **before** MF-4. The store was switched on by the owner on 30-12-26. The spread prior is calibrated on 30 days of contexts, which end on 20-01-27 | **Changed 02-01-27 (owner: agreed):** PR 7 is cut in two. **7a, the program,** may be built at once, on made-up prices, with its own table `xs_factor/constants.json`, in which `"measured": false` stands. As long as that is so, `xs_factor` does not run on real prices: `run.run` refuses it beside `may_look`, before anything is read, with every token, and `campaigns.read` refuses it at registering (`prior-not-measured`; test: a real store, a valid token, zero values read). `strategy_book` has the same lock on its own file, `spread_prior.json` with `"frozen": false`, since Step 6 PR 1: so freezing that file on 20-01-27 opens the books and not the factor. **7b, the numbers:** not before about 30 January 2027 the prior is measured and frozen, AC-MF-7 (the size of the store after 30 days) is written down, and agy checks both; then the mark goes |
| F10 | The store holds no spot bars of BTC and ETH. Pair Trading's spot bars are a page store that the worker may not read | P9 |
| F11 | The PC has 7.9 GB, about 1.2 GB of it free with the site running. The owner lets heavy calculations wait for the server | P16 |

## Points decided here

| # | Point | Choice |
|---|---|---|
| P1 | One engine | **One core, five deciders.** `engine.replay(market, decisions, account, cost)` walks the bars, fills, pays and books. `direction_single`, `basket`, `strategy_book` and `xs_factor` only say which positions they want and when; V-4's `trend_book` will too. No kind has fills, costs or a ledger of its own |
| P2 | Lanes (differs from S5 (b)) | `accept()`, `price_sources()` and `direction_listed.observe()`, nothing of our own. An input that is late gives no reading, as on the site. S5's `confirmed` with a memory exists only in the parity command, for the owner's own past. **Sources:** the 22 price sources; the listed FRED sources (#433), whose series come through `decision_frame` with their FRED versions, with the clock of the page (period closed, counts from 12:00 UTC the next day, at most five days older). **Refused with `unsupported-source`:** `liqtide.*` (S5 (e) expected it in the store; no job stores it, so this differs from S5) and `justowling_htf_bottom_evidence` (as S5) |
| P3 | Bars for the compass (differs from S5 (e)) | The series and the daily bars of the Compass history: days with all 24 hours of `ohlcv:binance-usdm-hourly:{BTC,ETH}USDT:1h:close`, read through `backtest/data.py` with `decision_frame(..., ingest_cutoff=C, availability="exchange_close")`, made into days with `direction_replay.days_of`. Never `direction_replay.read` (F2). One question, one data set. The parity command compares with the page copy `ohlcv:hyperliquid-perp:BTC:1d` instead, because the stored readings of the owner came from it |
| P4 | Venues and series (differs from S5 (e)) | `hyperliquid`: bars and funding of `hyperliquid-perp-all` for every coin, BTC and ETH too. `binance`: `ohlcv:binance-usdm` (days) and `binance-usdm-hourly` (hours, three coins), `funding:binance-usdm:*:{1h,2h,4h,8h}`. One reader turns every funding series into "rate paid at the end of hour h". Fallback for a missing Hyperliquid hour as in S5 d2, BTC and ETH only. A cell with bars of two venues cannot be made. **Spread:** `perp:hyperliquid-ctx:<coin>:1h:impact_spread_bps`, the middle value of the last closed UTC day (MF 8.7), for every coin; for BTC and ETH before 21-12-26 `perp:hyperliquid:<coin>:1d:impact_spread_bps`. **Cap:** every Hyperliquid row is held against the cap of its date (constants imported from `lake_archive_ingest.py`), whatever its flag: a row marked `provider_flagged` is not skipped but raises `FundingIntegrityError` when it is above it |
| P5 | Margin tables (differs from S5 d3, MF 8.8) | `margin_tiers.json` holds per name a list of tables, each with `effective_from`, made from the archive in order of time by a small command that adds an entry when a table changes and never alters an old one; with source file and checksum. At moment `t` the newest entry with `effective_from <= t` counts. Before 21-12-26 the oldest one, marked `tier-table-backdated`. A name that is in no table: highest leverage 3, `assumed-margin-tier` |
| P6 | Spread | As S5 d1 and MF 8.7. `direction_single` and `basket` refuse a day without a measured spread (`impact-spread-gap`). `strategy_book` and `xs_factor` use the prior by traded volume, marked `assumed-spread`. The prior is one file; it is frozen, with its checksum in every result, when 30 days of contexts are in, and never below what F6 measured |
| P7 | **Real prices are locked** `[NEW]` | A result needs what happened **after** the decision, and that comes through one door: `outcome_frame`. It and the job `backtest_run` refuse every store, unless `lake/FIXTURE` stands in it **and** every row of `ingest_runs` has a `source_version` that begins with `made_up_store@`. A copy of the real store with the mark put in by hand is therefore refused too: `needs-trial-ledger`, before one value is read. Only `made_up_store.py` writes the mark and such runs, only in an empty folder that it makes itself. Only `data.py` can make an `OutcomeFrame`, and `engine.replay` takes nothing else (AST guard; tests are the exception). `decision_frame` is open: it gives what the compass said, as the page Compass history does, and the parity command needs it on the real store. That command may not import `engine`, `ledger`, `costs`, `funding`, `margin`, `report` or `outcome_frame` (AST guard). Step 6 replaces this one check by its ledger. No setting turns it off |
| P8 | Strategies are code without numbers | `api/analytics/strategies/` gets the building blocks and three strategies. **Every number is a required setting without a default.** Tests use made-up numbers. The locked numbers come with the plan of each strategy (TS, line 11). What the owner approved without a number is not filled in here |
| P9 | Spot | Spot legs: real spot fees of Hyperliquid (taker 0.070 %, maker 0.040 %), no funding, no margin. Prices of BTC and ETH: the hourly futures bars of P3, marked `spot-price-proxy`; the difference between the two is counted when F-1 brings Kraken's spot days. The prefix is a closed setting of the venue, so that change is one line |
| P10 | SV's `trend_rules.py` | Not made a second time. Channel, true range and the state of one position live in `strategies/rules.py`; V-4 imports them from there. SV's text gets that line |
| P11 | Rules of the account | One pure module, `strategies/book_rules.py`, that Step 9 imports too: one side per coin with a fixed order for ties, smallest change (15 dollars **and** 10 %), smallest order 10 dollars, total at most 1.0, shorts at most 0.5, funding limits (new long 50 %, new short 25 % a year over 48 hours), the common shock, half room from `D/2` to `D/4`. Each limit can be left out by name in a spec, and the report says which were on |
| P12 | Loss budget and pauses | **Reported, not applied.** Going on after a pause needs the owner's signature, which cannot be replayed. The report gives the day a strategy would have paused and its result from then on |
| P13 | Stops | On hour bars; where only days exist on day bars, marked `stop-check-1d`. In one bar the stop comes before a better price. Fill: the trigger, or the next open after a jump. In a wild hour (over 10 %; on day bars a wild day) 10 % worse than the trigger, BTC and ETH 3 %, but not past the bar's worst price. The report shows the result without that rule too |
| P14 | Leaving the exchange | `strategy_book` follows TS: the last known settlement price, else the worst price of the last day. `xs_factor` keeps MF 4.4 and 8.9, because its trials are written down that way |
| P15 | The store on Linux (differs from S5 "deploy untouched") | On Linux only, `catalog_store.py` keeps one read-only DuckDB connection with the store attached (limit 64 MB), **outside** `_LAKE_GATE.shared()`, so that `maintain()` never waits for it. Opened in the lifespan of `api/main.py` when `catalog.sqlite3` exists, else at the end of the first `_writer()` that made it. `maintain()` closes it just before `_LAKE_GATE.exclusive()` and opens it again in `finally`; the lifespan closes it at the end. **Not a handle of Python's `sqlite3`:** DuckDB has an SQLite of its own, and with two copies in one process on Linux, closing a file in one drops the locks of the other. The next DuckDB reader that closes would think it is the last one and delete `-wal` and `-shm`. (SQLite, "How To Corrupt An SQLite Database File", 2.2.1; it is also why `_LAKE_GATE` exists) |
| P16 | Where it runs | CI for every gate. The speed and memory gate (G16) on CI, and once on the server; that last run belongs to the closing of the step, not to the merge of PR 3. On the PC the worker stays off; a run by hand on made-up prices is allowed when 1.5 GB is free (`low-memory-deferred`) |
| P17 | Record of the price part of layer 3 (TS 7) | No daily file. The numbers follow from stored bars, and the store already knows when each bar became known. One function gives the list as it was on any day; a test proves that a later bar changes no earlier list |
| P18 | `target_series` in `basket` | Built and tested on made-up series, as S5 asks. No real one exists; a spec that names an unknown series is refused |
| P19 | Combinations of the exit trials | X0 to X5 and the short mirror are not kinds and not settings of the engine: they are choices of building blocks. The engine only has to be able to leave in steps, count a refused step below 10 dollars, and charge every step |

## The seven PRs

| PR | Contents | Gates | Needs |
|---|---|---|---|
| 1 Money | `spec.py` (models, codes), `costs.py`, `funding.py`, `margin.py` with its table and command, `ledger.py`. Pure: numbers in, numbers out | G10, G11, G12, G13 (parts without a replay), T1 | Nothing. Can start at once |
| 2 Time and compass | `data.py`, `clock.py`, `compass.py` (takes the place of S5's `catalogue.py` and `lanes.py`), `backtest_parity.py`, the lock of P7 with `made_up_store.py` | G3, G4, G5, G6, G8 (decisions), G9, T2 | PR 1 |
| 3 Engine | `engine.py`, `report.py`, `direction_single`, slow and fast path, job kind `backtest_run`, P15 | G1, G2, G7, G8 (future bars), G10 and G13 complete, G15, G16, T3 | PR 2 |
| 4 Basket | `basket`, BTC hedge, four operations in Step 2's registry | G14 | PR 3 |
| 5 Strategies | `strategies/{rules,room,selection,book_rules,spot_season,trend_legs,strong_weak}.py`, purity guard | T4, T5, T6 | Step 2 (merged). Can be reviewed beside PR 4 |
| 6 Strategy book | Kind `strategy_book`: several strategies on one account, spot and perpetuals, both sides, three shocks, `late_hours`, blocked trades, alone and together | T7 to T12 | PR 3 and 5 |
| 7a Momentum factor, the program (MF-4) | `xs_factor/{spec,universe,construct,hysteresis,weights,costs,report}.py`, `constants.json` with `"measured": false` | AC-MF-17 to AC-MF-24, MF 8.1, all on made-up prices; `prior-not-measured` on a real store with a valid token | PR 3, Step 6 PR 1 |
| 7b Momentum factor, the numbers | `spread_prior.json`, `constants.json`, `hyperps.json` | AC-MF-7 with the measured size; the frozen prior with its checksum; agy checks both | 7a; the 30 days of F9 |

S5's file list changes accordingly: `catalogue.py`, `lanes.py` and `signals.py` become `compass.py` and one small decider per kind; `transforms.py` is not made, because Step 2's `feature_pipeline` is that adapter already.

## Touchpoints

- **New:** `api/analytics/backtest/**`, `api/analytics/strategies/**`, `api/scripts/{backtest_parity,made_up_store,margin_tiers}.py`, the tests named in the proof list.
- **Changed:** `api/scripts/research_worker.py` and `api/data/experiments_queue.py` (one kind, `enqueue --spec`), `api/data/catalog_store.py` (one line in `CAUSAL_MODULES`; P15), `api/main.py` (lifespan, P15), `api/analytics/transforms/registry.py` with its closed list in `test_transform_separation.py` (PR 4), `test_causal_canary.py`.
- **Docs per PR:** `current-state.md` and `MASTER-PLAN.md` (P18). D-40 is approved but not in `decisions.md` yet: PR 3 records it, unless Step 3's first PR did. The spec branch gets the lines of P2 to P5 and P10 before PR 1 is merged.
- **Untouched:** all of `web/`, every router and model of the site, `direction.py`, `accept.py`, the state map, Pair Trading, Perp, Narrative, every dataset. No new package. `history.sqlite3` is only read, and only by the parity command.

## Blast Radius

- No answer of the site changes and no page is added. While the worker is off nothing runs.
- `api/main.py` and `catalog_store.py` (PR 3) need one restart of the API. On Windows P15 does nothing.
- **Shared files:** `experiments_queue.py` and `research_worker.py` follow the order Steps 1, 2, V-1, 5, 6. `test_causal_canary.py` and the transform registry are shared with F-5. `api/main.py` with F-2 and F-3. Whoever merges second takes over the first.
- Way back: turn the kind off by a revert. Results are files under `<data root>/research/backtests/<job_id>/`; nothing else is written.

## Implementation Checklist (failing test first, one commit each)

**Step zero (before PR 1; results go into the PR text)**
1. Read the fees once more in the venue's documents (one quick look-up): perpetuals 0.045 / 0.015 %, spot 0.070 / 0.040 %.
2. From the funding archive: the last hour above 0.5 %, for the dated cap. Until the full history is in, the range of the store's own constants (`CAP_LAST_ABOVE`, `CAP_LOWERED`) is taken over by import, not copied.
3. How long 69,000 hour bars with six cost cells take with a plain loop, on made-up numbers. This decides how much of the walk must work on whole stretches at once.

**PR 1 Money**
4. Models and codes of S5 (c), one failing spec per code. `spec.py` imports pydantic and `api.models.direction` only.
5. Ledger in whole micro-dollars with all kinds of entries; the identity; the hour check against the margin state; the golden three hours.
6. Open, add, reduce, turn, in the exact order of S5 d3; the golden partial fills.
7. Margin tables from the archive (P5); liquidation price, both formulas, two tiers; jump past the liquidation price; shortfall.
8. Funding per hour from every kind of series, with the end of the hour (F4), the dated cap, the fallback and its clamp.
9. Six cost cells, breakeven, spread of the last closed day, prior and its mark (P6).

**PR 2 Time and compass**
10. The lock (P7): the job and a direct `outcome_frame`, each on (a) a store without the mark, (b) a copy of a real store with the mark put in by hand, (c) a made-up store with one real run added. `made_up_store.py` refuses a folder that is not empty. The parity command works on a store without the mark and is refused by the guard when it imports something with money in it.
11. `decision_frame` and `outcome_frame`, two types that cannot be exchanged. `data.py` has its own `CAUSAL_READERS = {"decision_frame": decision_frame}` and its path joins `catalog_store.CAUSAL_MODULES`; `catalog_store` itself never imports it (`test_transform_separation.py`). `test_backtest_canary.py` runs the disturbances of the canary on `decision_frame`, with `ingest_cutoff`: a run added after the cutoff changes nothing.
12. The grid of decisions, fills after the decision, availability; `LookaheadError`.
13. The compass at every decision through `accept`, `price_sources` and `observe` (P2, P3), one failing spec per refused source, with the fast lane and the state for strategies that ask for it.
14. The parity command: lanes, and observations against the page copy. It reads, compares and prints counts; it has no profit in it (P7).

**PR 3 Engine**
15. The slow path: rebuild everything for each decision. Then the fast path, which skips a decision whose knowledge did not change. Both give the same bytes on 200 random specs.
16. The walk over the bars: funding, fills, liquidation at the open, liquidation inside the bar, closing at the end.
17. Report and files, `run_digest`, the label `hypothetical`, S5 d4's summary and SF 1.3's yardsticks (always long; constant mix with the same average exposure).
18. Worker job, isolation test with an audit hook, no network, only its own folder.
19. P15 with a test on Linux: worker as another process with no write right on the folder.
20. The four planted mistakes N1 to N4, each red.

**PR 4 Basket**
21. `rolling_zscore`, `rolling_beta` (equal to Pair Trading, bit for bit), `spread`, `threshold_band` in the registry, through the canary.
22. Weights, hedge, total including the hedge; a leg without a Hyperliquid perpetual is refused (`no-hl-perp`); one missing beta closes the basket for that decision; one liquidated leg closes all.

**PR 5 Strategies**
23. Purity guard: the standard library, NumPy and itself. Red on a planted `api.data`, a file, a clock and a network import.
24. Building blocks: channel top, middle and bottom; Wilder true range; votes of three averages, three channel middles, three weekly averages; stop that never moves back; entering again; steps of 100, 67, 33 and 0 %.
25. `room`: compass state to room per direction, from a table in the settings. Less room counts at once, more only for a new or larger trade. No reading or one older than 8 hours: nothing new and nothing larger.
26. `selection`: step A with its limits as settings, step B by price strength alone, two lists with reasons, a fixed order for ties. Listed and removed as known on that day.
27. The three strategies on those blocks, with worked examples by hand. `spot_season` never sells the kept part.
28. `book_rules` (P11), each limit with an example just inside and just outside.

**PR 6 Strategy book**
29. Several strategies on one account, each with its own book; same side adds up, opposite side is blocked by the first one in. The report gives the number blocked and what those trades would have made.
30. Each strategy also alone and never blocked, in the same job.
31. Stops (P13), leaving in steps with 10 dollars as the smallest order, leaving the exchange (P14), spot legs (P9).
32. The three shocks at every hour; the worst is named with day and book. Half of the shorts are taken away in the crash.
33. `late_hours = 8` for opening and enlarging, not for stops and closing.
34. One reference size; the report says up to which size its shares may be scaled (1 % of the trade in that hour) and refuses the statement when the shares between strategies change.

**PR 7a and 7b Momentum factor**
35. 7b: the measurement of AC-MF-7 and the frozen spread prior; then `measured` becomes true. 36 to 38 are 7a.
36. Universe U1 to U7 as known at the decision, with removed names. U5 (contracts without a spot market) needs an outside fact; see "Outside facts".
37. Score through `panel_pipeline`, buffer band, seven parts, weights with a cap, dead zone, twelve cost cells.
38. The six trials of MF 9.2 as specs that the closed grid accepts; every other combination is refused.

## Proof list

| Gate | Pass when | Test | PR |
|---|---|---|---|
| G1 | S5 G1; the folder list of the worker does not grow | `test_backtest_isolation.py` | 3 |
| G2 | One spec per code, no read of the store; among them `unsupported-source` (P2), `no-hl-perp`, `non-pit-universe` (S5-05) and an unknown `target_series` (P18) | `backtest/test_spec.py` | 1, 3 |
| G3 | 200 stored events, all states, byte for byte | `test_lane_parity.py` | 2 |
| G4, G6 | The owner's real history: 100 %, files unchanged | `backtest_parity.py` on the PC, by hand | 2 |
| G5 | 400 days: the same sources as the page, value for value | `test_compass_parity.py` | 2 |
| G7 | 200 random specs: slow path and fast path the same bytes | `test_fast_path.py` | 3 |
| G8 | Seven moments: later knowledge changes no decision, later bars change no earlier entry; N1 to N4 are red | `test_backtest_canary.py` | 2, 3 |
| G9 | 10,000 random clocks: every fill later than its decision and its knowledge | `test_clock.py` | 2 |
| G10 | 500 random runs: start plus price, funding and costs is the end, to the micro-dollar, per leg and in total; goldens | `test_ledger.py` | 1, 3 |
| G11 | S5 G11, and the payment at the end of the hour for each kind of series | `test_funding.py` | 1 |
| G12 | S5 G12 with the table of every coin that has two tiers | `test_margin.py` | 1 |
| G13 | S5 G13 | `test_costs.py` | 1, 3 |
| G14 | S5 G14 | `test_basket.py` | 4 |
| G15 | Same spec, same bytes; another commit, cutoff, table or package version gives another digest | `test_determinism.py` | 3 |
| G16 | 2019 to November 2026, one coin, six cells: at most 20 s and 1.5 GB on the server; CI suite at most 120 s | `test_perf.py` (`timing`), and once on the server | 3 |
| G17 | All guards green, no file under `web/` changed | CI | all |
| T1 `[NEW]` | Every name of the archive's newest answer has the same table as its newest entry in `margin_tiers.json`; a coin whose table changes on day D has the old one before D and the new one from D on. Planted: always the newest | `test_margin.py` | 1 |
| T2 `[NEW]` | The three stores of step 10: `needs-trial-ledger` with zero reads of values, for the job and `outcome_frame`; the guards on who may make an `OutcomeFrame` and on the imports of the parity command, each red on a planted way around | `test_real_prices_locked.py` | 2, the job in 3 |
| T3 `[NEW]` | Linux, two processes, the worker without write right on the folder: it reads with the API idle; after a reader inside the API has opened and closed; after `maintain()`; after a failed backup; and when the store is made only after the API started. `maintain()` does not wait for the kept connection. Red without P15, and red with a handle of Python's `sqlite3` in its place | `test_lake_open_on_linux.py` | 3 |
| T4 | The strategy folder is pure; a setting without a value is refused; no number stands in the code as a default | `test_strategies_pure.py` | 5 |
| T5 | Hand-made examples: SF's X0 to X5 and the short mirror of X0 to X3; SV's four examples (jump below the stop on the day of an add, jump up, long wick, total never above 1.0) | `strategies/test_rules.py` | 5 |
| T4b | `room` and `book_rules`: less room at once, more only for a new or larger trade; no compass or one older than 8 hours: nothing new, nothing larger. Every limit of P11 just inside and just outside: 15 dollars and 10 %, 10 dollars (counted), total 1.0, shorts 0.5, funding 50 % and 25 % over 48 hours, common shock, half room from `D/2` to `D/4` | `strategies/test_book_rules.py` | 5 |
| T6 | A list of a past day does not change when later bars, a removal or a listing are added | `strategies/test_selection.py` | 5 |
| T7 | Opposite wishes: first one in keeps the side, ties by the fixed order, counts and missed result exact; alone never blocked | `test_strategy_book.py` | 6 |
| T8 | Spot has no funding, no margin, no liquidation, and is not in the limit of the shock; both pockets add up to the micro-dollar | same | 6 |
| T9 | Stops: before the better price in one bar; jump; wild hour 10 % and 3 %, never past the worst price; the result without the rule beside it | same | 6 |
| T10 | The three shocks equal a sum by hand on three books, among them one with shorts and one with only spot | same | 6 |
| T11 | `late_hours`: openings eight hours later, closings on time | same | 6 |
| T12 | A coin that leaves: settlement price, else worst of the last day; a day before the removal nobody knows of it | same | 6 |
| T13 | The day on which a strategy would have paused at 30 % and its result before and after (P12); both yardsticks of SF 1.3 equal a sum by hand; the largest size at 1 % of the trade in an hour, and no such statement when the shares between strategies change | `test_strategy_book.py`, `test_report.py` | 3, 6 |
| AC-MF-7, 17 to 24, 35 | As MF. AC-MF-35 here: the share of names left out because their data was not known yet is counted, and above 2 % the run fails. Also the twelve cost cells of MF 8.7 (weekend twice the spread, half as maker), and another `constants.json` gives another digest | `xs_factor/test_*.py` | 7 |

Every row has at least one planted mistake that was seen red; the PR text names it.

## Risks

| Risk | What we do |
|---|---|
| A wrong sign or an hour too early looks like profit | Goldens worked out by hand before the code; F4 has its own test; the reviewer works out two of them himself |
| The made-up store is too friendly | It has revisions, gaps, jumps, a removal, a change of the funding period and a day with a missing hour, from a fixed seed |
| Hours reach back only 208 days at Hyperliquid | Known and shown: `fill-4h`, `fill-1d`, `stop-check-1d` with counts. Every day of capture makes it better |
| Somebody looks at a real result too early | P7. The mark is on the store, not in the spec, so a wrong spec cannot open it |
| The engine grows a second truth beside Step 9 | `strategies/` and `book_rules.py` are the only place; Step 9 imports them |

## Outside facts

None is needed for PR 1 to 6: fees, order minimum, stop tolerance, liquidation and settlement were checked at the source between 24 and 30 December, and the margin tables come from our own archive. For PR 7, ready to give to Gemini when January's measurement starts:

```text
Deep Research, primary sources only (exchange documentation, API answers, announcements), with the date of each source. Mark anything you cannot confirm UNVERIFIED. Also give the evidence against your answer.

Situation: a private research program replays trades on Hyperliquid perpetuals (since 2023) and Binance USD-M perpetuals (since 2020).
1. How can one tell from Hyperliquid's API which perpetuals are, or were on a past date, "hyperps" (no spot price behind them)? Is there a field, a list, or announcements with dates per coin?
2. Does Hyperliquid charge the taker fee on a liquidation by the order book, and on a backstop liquidation? What happens to the margin that is left?
3. Binance USD-M, regular user (VIP 0): maker and taker fee today, and every change since January 2020 with its date.
4. When a Hyperliquid perpetual is removed: is the settlement price published anywhere per coin, with its date?
Close with a table: question, answer, source with date, confirmed or UNVERIFIED.
```

## Open items for the owner

1. **Before the first real test (Step 6), not before the build:** the full funding history of Hyperliquid since 2023. Without it a replay on Hyperliquid starts in December 2026. By our own calculation about 7 million payments and 100 to 150 MB stored, over about 8 nights.
2. The locked numbers of the three strategies come as their own plans, one page each, before anyone sees a result.

## Entry gate (to EXECUTE)

1. The plan check gives `Gate: PASS`.
2. The owner types ENTER EXECUTE MODE.

## Resume and Execution Handoff

- One branch per PR from the newest `main`: `claude/step5-pr<n>-<slug>`.
- Read S5's top table, TS section 4 and the points above again before each PR; the code moves.
- Findings while building go under a heading of their own here, as in Step 2.

## Findings while building

**Outside facts (31-12-26).** Gemini's report was read in full and tested on our own archive; Antigravity approved the four changes (`step5-gemini-change-note-review_31-12-26.md`):

| # | Part | Change |
|---|---|---|
| V1 | 6, 7 | P14 and TS 4: a coin that leaves is settled at the oracle price that Hyperliquid keeps showing for it, when that is within 10 % of the last bar we have (`settlement-frozen-oracle`), else at the last closed bar (`settlement-proxy`). It may be read at the bar of the removal and never before. The result at the worst price of the last day always stands beside it |
| V2 | 3 | After a liquidation what is left is lost (default, careful), or `after_liquidation = by_the_exchange`: it stays with the trader when at least two thirds of the maintenance margin is left after the costs of closing. Above 100,000 dollars the exchange closes in steps: counted, not modelled |
| V3 | 3, 7 | A replay on Binance prices pays Binance's fees: 0.050 % and 0.020 %, for all years |
| V4 | 7 | Contracts without a market behind them always have a highest leverage of 3, so step A of the trading system keeps them out. Only the momentum factor needs `hyperps.json` with dates from announcements |

**Part 3 (31-12-26)**

- **The fast path** does not skip decisions: with one decision a day there is always something new. It reads the store once (`history`) and asks `closed_bars` again only for a period whose bars changed. Every number still comes from the function of the site. A reading takes about 7 ms on the PC in place of 500.
- `price_sources` got two doors, both off for the site: bars that are ready, and only the sources that are asked. The tokens of the sources, by which a page sees a change, are not made for a replay.
- A price entry stands at the moment its price was known, so no entry depends on a later bar.
- An order has to be filled before the next decision: waiting hours and parts together at most 24. Longer orders would be cancelled every day and never trade.
- `degraded_policy = trade` is gone: a lane without a reading gives nothing to trade on.
- At the end the position is sold, with costs.
- **P15, two corrections by measurement.** An idle DuckDB connection does not keep the catalog open: DuckDB closes the file after every question. An open transaction does. It is renewed after each write, and when `-wal` passes 32 MB the next writer has the file for itself for a moment. And it is a *writer* that closes, not a reader, that takes `-wal` away beside a handle of Python's `sqlite3`.
- A yardstick can meet a hole where the strategy had no position. It then says so (`not_possible`), and the result of the strategy stays.

**Part 4 (31-12-26)**

- `hedge` names the coin and the window of the beta (`window_days`), and `short_policy` of a basket has no default: a signal of -1 turns a basket around or closes it, and the description must say which.
- The beta is that of Pair Trading to the last bit, on the daily closes of the exchange that is replayed. The day before the decision must be there for every coin; in the live years it is stored at about 00:05:30, so a decision needs a later minute.
- No beta means flat, also with `degraded_policy = hold`.
- **One liquidated coin closes all:** the others are sold at the close of that hour, not at the unknown moment inside it, and pay the funding of that hour. Orders that wait are cancelled.
- Orders that make a position smaller go first within an hour: they free the money for the others. For one coin nothing changes.
- An order for nothing on a coin that is not held needs no price. Before, it stopped the replay when that coin had a hole.
- A stored series (P18) may go through the five operations and must give a position between -1 and 1. `max_age_hours` says how old it may be. A series is always read as it was known; only exchange prices of the first load count from their close.
- The yardsticks of a basket are `always-on` (signal +1 every day) and `constant-mix` (its average signal every day), with the same betas.
- A coin without a perpetual on Hyperliquid gives `no-hl-perp`, for one coin as well.

**Part 5 (31-12-26)**

- **One set of rules for both sides.** A short is a long on mirrored bars (high and low change places, below zero). So X-S, the mirror of X0 to X3, is not written a second time. X0 is an exit with one channel; X1, X2 and X3 are the same with more lines that vote.
- **The strategies keep nothing themselves.** They get their own book (only what was really filled) and give the legs they want, with a reason. A leg that comes back the same asks for no order, also when prices moved: a position is not made level every day.
- A leg that never got room, or lost it all, is over. It comes back only by a new start.
- **A fixed number of days** (`history_days`) goes into every level. Wilder's range depends on where the bars begin, so the order program with its own store of candles would otherwise give other numbers than the replay.
- X1 is taken by its words: a vote that is withdrawn gives the part back, and that counts as a larger trade (the room of that day, and only with a reading). X3 decides on the close of Sunday; a leg that begins on another day begins whole.
- X4 comes back only on the side of the last leg of that coin. X5 looks at what that side pays, so it holds for a short as well; an hour of funding that is missing opens nothing.
- `spot_season` counts in coins. The kept part grows with what was really bought and never becomes smaller. Up spends the free money of the spot pocket; any other state than up and down does nothing.
- `strong_weak` chooses nothing when a coin would stand at the top of both lists. A coin that changes sides goes out first and comes in at the next choice.
- **Limits look at trades that open or enlarge;** a position that is held is never cut by one. What becomes smaller goes first and makes place. The side of a coin is free one decision after the last one left. A refused trade takes no side and no place. A whole position may always be closed, also below 10 dollars: whether the exchange takes that is a question for Step 9.
- The loss of one coin alone is at most its margin (1 / leverage).
- The adding to a position (Step V, C3) stands in `rules.py` for V-4 and is for longs only, as there.

**Part 6 (31-12-26)**

- **A position is `strategy/coin`.** Two strategies in one coin have two positions, two stops and two margins. The exchange keeps one; what that changes (the step of the margin table, the price of a liquidation) is little at a leverage of 1.0 and always at most that. Perpetuals and spot are two accounts, so two replays of the same hours.
- An order can ask for a number of coins in place of dollars. Everything but an opening does so: half of a leg is half of its coins, whatever the price did.
- **Two bars of a decision:** the lists and levels come from daily bars as they were known; what happened comes from hours. A day without a single hour stands with its whole bar in the first hour and lies still at its close after that (`stop-check-1d`): a decision of that day is filled at its close, and a stop is held against the high and the low of the whole day.
- **A coin has left when no bar follows any more until the end of the period.** The store has no list of announcements with dates, so a replay never knows of a removal before it happens, and a coin falls off the list one day after it. A long hole at the end of a period looks the same; the mark (`settlement-frozen-oracle`, `settlement-proxy`) shows it. The exchange closes the position itself: the fee is charged and no spread.
- **A stop and a forced closing in one hour:** whichever price comes first. When the wild hour would fill a stop beyond the price of the forced closing, the exchange closes it.
- A wild hour is measured from the close of the hour before, so a jump counts.
- **What the blocked trades would have made:** each is followed in a replay of its own by the rules of its strategy until it ends, without limits. The report counts trades and the days on which they were asked.
- Moves of the brake on the fall are decided once a day, at the decision.
- The late run moves opening and enlarging by `late_hours`, spot too. No strategy turns a position around in one decision; one that did would do all of it later.
- **The yardsticks of a book:** always long is the largest total in equal parts over its coins (spot: all the money, by the weights); the constant mix holds every day the dollars per coin that the headline held on average, long minus short, all strategies together.
- The size: `fixed_notional` only. With `compounding` the shares between the strategies change with their results, and the report says so instead of a number.
- `spec.py` now loads NumPy, because the settings of a strategy stand beside its rules. The test that forbade it keeps forbidding pandas, DuckDB and httpx. The API loads NumPy at its start anyway.
- **The largest part of the time is opening the store** (0.8 seconds each on the PC, once per coin), not the replay: 92 days, 4 coins and 18 replays take 3 seconds.

## Validate Contract (D-53)

Written by the checker (Antigravity, 30-12-26), who did not write this plan. Copied by the builder from `step-5-plan-check-r2_30-12-26.md`.

- Round 1 on `c03c128a`: seven findings, two critical (the replay read without a cutoff; the lock on real prices). Round 2 on `78157cb4`: all resolved, one refusal accepted (no handle of Python's `sqlite3`, P15). "No new mistakes or contradictions were introduced by the repairs."

Gate: PASS (`APPROVE 78157cb4`)
