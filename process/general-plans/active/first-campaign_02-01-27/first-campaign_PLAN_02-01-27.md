---
name: plan:first-campaign
description: "The first campaign of the trading system: the owner's three strategies and their combination, every number with its source, fixed before anybody has seen one result. Registered when the spreads are measured (about 20 January 2027)."
date: 02-01-27
status: draft; waits for the check by agy and the owner's sizes
metadata:
  node_type: memory
  type: plan
---

# The first campaign: three strategies and their combination - PLAN

**Date**: 02-01-27
**Complexity**: COMPLEX (it decides what may get money)

Read with it: `trading-system-amendments_28-12-26.md` 3 and 4 (**TS**), `step-F-finder-btc-war-room-spec.md` 3 (**SF**), the plans of Step 6 (D1, D5, D21) and Step 9. Research: `gemini_strategy-B_28-12-26.md` (**GB**), `gemini_risk-three-strategies_29-12-26.md` (**GR**), `gemini_seasons-legs_28-12-26.md` (**GS**), in the owner's Documents.

## In plain words

Whoever turns the knobs until the past looks good has found nothing. So every number stands here first, with the reason, and **no number comes from a result of ours**: nobody has seen one. They come from the approved specs, from published work, or they are the plainest choice there is. Then the campaign is registered, runs once, and the answer is what it is.

What the research lets us expect, said beforehand: most ideas of this kind fail. Trend following in large coins is the best supported; strong against weak the least (its short side loses). A combination helps mainly because the three do not lose at the same time.

## What runs

**Four candidates, and nothing else**, each of which may earn grade 1 by itself (D21): `trend_legs`, `strong_weak`, `spot_season`, and the three together. Four tries. All on the same days, the same load of the store, one fixed size.

**The seven that explain wait** until the decision is sealed: without the compass (x3), without shorts (x2), without layer 3 (x2). Then they are a campaign of their own, all `explains`, which can never earn a grade and carries these four looks (D11). Inside this campaign they would take 10 to 17 points of the chance to find a real edge (agy, made-up prices: for a true Sharpe of 1.0 from 56 to 46 in 100), and protect nothing, because nobody may choose them.

| | Choice | Why |
|---|---|---|
| Exchange of the prices | Binance perpetuals, 1 January 2020 to 31 December 2026; spot fees of Hyperliquid for the spot pocket | Seven years instead of three and a half. The tested half is then mid-2023 to the end of 2026: 3.5 years, with a rise, a top, a fall and the crash of October 2025. Hyperliquid alone gives 1.7 tested years, in which an edge of 1.0 is found in only about one case of four (measure again with PR 2 of Step 6) |
| Then, as a check and not as a second chance | The same four on Hyperliquid, **1 July 2024 to 31 December 2026**, its own coins alone (none of other makers) with the same names left out (B6). The four stand **in the same campaign**, with the role `robustness`: written down before the first look, run after it, and no tries of their own. So no day can be moved once an answer is there. 124 of its own coins had 120 days by then (counted by agy, no price read): net above zero, at 1.5 times the costs too, no liquidation. `leverage_above` is 0 there: our table of highest leverages is of 21 December 2026, and a coin may not be left out of 2024 for what it became later | SF 3.3, stage 2. It can only take away |
| Coins | **Every** USDT perpetual on a cryptocurrency Binance ever had, also those that are gone. Left out by what they are, never by how they did: stable and wrapped coins (the list `attention_universe.json`), gold and silver, indices (`BTCDOM`, `DEFI` and the like), stocks and other things outside crypto. The list with the reason per name is a file, whose digest stands in the campaign (B6) | TS 3.1: no list of today for a past day |
| Decision | 00:50 UTC, filled at the open of 01:00 | Step 9, D2: then the test and the program trade at the same moment. Binance has hours for BTC, ETH and SOL only. Another coin is filled at the open of the day, 50 minutes before the decision, at the price the signal was measured on (`fill-1d`); its stop is held against the high and the low of the whole day after it, so a loss on the first day counts. That gives away the first hour. How much that is, is measured on BTC, ETH and SOL, which have both, and stands beside the verdict (B7) |
| Costs | Taker; the spread by the one formula of B4; 1x counts, 1.5x must also be above zero | Step 6, D5 |
| Money | 2,000 dollars: 1,200 perpetuals, 800 spot | The size of grade 2, where the smallest order of 10 dollars is felt as it is live. A candidate that is one strategy has all the money of its pocket, so its figure is about the strategy and not about its share |

## The numbers

**Layer 3, who may take part and in which order**

| Setting | Value | Source |
|---|---|---|
| The 25 most traded coins, by the median of 30 days | and at least 5 million dollars a day | Approved in the momentum spec (A1, U7) from published work: strength works in large coins and turns around in small ones. A fixed line of 25 million gives about 16 coins in early 2020 and about 184 in 2025 (agy): another strategy every year. TS 3.1 wants no fixed number; this is the one place where this plan differs, and the owner is asked. **Chosen before any result, and not touched after** |
| History without a hole | 120 days | The longest rule below needs 21; the rest is for an honest list: no coin in its first months |
| Strength | Return of 14 days, the newest day left out, per unit of 30 days of movement | MF, M1: fixed there from published work, not from our data |
| Floor of the movement | 1 % a day | Keeps stable coins from winning by standing still |
| Largest leverage above 3 | Only live, and in replays of days from 21 December 2026 on | TS 3.1, and never a fact of today for a past day |

**`trend_legs`**

| Setting | Value | Source |
|---|---|---|
| In | Close at or above the highest high of the 20 days before (short: mirrored) | GS 2: of all fast rules the 20-day high held up best on unseen days; the base of SF 3.2 |
| Out | Close below the middle of the 20-day channel, at once | X0 of SF 3.2. The other exits (X1 to X5) are a campaign of their own, later |
| Stop at the exchange | 3 x the true range of 22 days, set at the entry and not moved | SF 3.2; GB, combination 3 |
| Places of the list, most legs | 5, 5 | Five coins are 1.5 separate bets (TS 10); more adds orders and no safety |
| Largest position, what a stop may cost, all its legs together (`most`) | 20 %, 1 %, 1.0 | Five times 20 is the whole; GR 6: 0.75 to 1.0 % |
| Return rule, funding brake | none | They are trials X4 and X5 |

**`strong_weak`**

| Setting | Value | Source |
|---|---|---|
| Chosen | Once a week, on the close of Monday | Not in the weekend, when the spread is twice as wide (MF A20) |
| Coins per side | 3 | With five per side a position in 500 dollars is below the smallest useful order |
| Long, short | 50 %, 50 % of its money | TS: shorts at most 0.5 |
| Stop | 3 x the true range of 22 days | As above: one rule, not two |

**`spot_season`**

| Setting | Value | Source |
|---|---|---|
| Coins | BTC 50 %, ETH 50 % | The plainest |
| Never sold | 50 % | **Owner.** GS 5: half is the middle road; the kept part reacts to nothing |
| Up, down | The slow reading of the compass: +1, -1. In between: nothing changes | TS 3.2 |

**The compass, as room**

| Slow reading | Room long | Room short |
|---|---|---|
| +1 | 1.0 | 0.5 |
| 0 | 0.5 | 0.5 |
| -1 | 0.5 | 1.0 |

The slow reading is the lane `htf` of `start_model.json`: the day close of BTC more than 2 % above or below its average of 200 days. Before July 2020 there is no such average: no reading, and nothing is opened. Half and whole, nothing in between and never zero: GB ("a gradual brake, never a switch"; a switch loses against the strategy alone as soon as the reading is five days late). "Without the compass" means: the averages of 50 and 200 days of BTC in its place.

**The combination:** spot 40 %, `trend_legs` 40 %, `strong_weak` 20 % of all the money (GR 5: fixed shares, never by recent results). In a tie for a coin `trend_legs` goes first: its edge is the better documented one. In the description the two shares are of the **perpetual** money: `0.666667` and `0.333333`, `initial_equity` 1,200, spot 800. A strategy alone: share 1.0, `initial_equity` 1,200; spot alone: `order` empty, `coins` [BTC], 800 in the spot pocket and `initial_equity` 800, which is not used.

**Limits:** the table "Trial" of the Step 9 plan, with one strategy per coin (D19 there), the three shocks at 15 %, and the brake at 15 %. The 15 dollars and 10 % are about **changing** a position (TS 4); opening one asks only for the 10 dollars of the exchange (B8). How many trades are still too small to open is counted and told, in 2,000 and in 500 dollars.

**Everything else a description asks for**, so that nothing is left to fill in when the prices are there:

| Field | Value |
|---|---|
| `history_days` of both strategies | 120, as in layer 3 |
| `max_age_hours` of the list, of the compass | 2, 8 |
| `sizing.mode`, `margin` | fixed size; isolated, leverage 1.0 |
| `select_by` | strength |
| `after_liquidation` | as the exchange does it |
| `late_hours` | 8 (the run beside it, in which everything comes eight hours later) |
| `wild_hour` | an hour that moves more than 10 %: BTC and ETH 3 %, others 10 % worse than the stop, never past the worst price (Step 5, T9) |
| `loss_budget`, `fall` | 20 % and 30 %; 15 %, 7.5 %, half the room |
| `limits.funding`, `funding_hours` | 50 % and 25 % a year, 48 hours |
| `limits.shock` | limit 0.15; `crash` BTC 0.20, ETH 0.25, `crash_others` 0.50, `shorts_that_stay` 0.5; `rise` BTC 0.15, ETH 0.20, `rise_others` 0.40; `one_coin` 1.0, `not_alone` BTC and ETH (TS 4, row "Common shock") |
| `limits.one_side`, `limits.one_strategy` | both true |
| `direction_config` | `start_model.json`, sha256 `f94ff15510842ae96a6fe1213738de0d983b17e5d7ad7c205520ff4e52680430` |
| `ingest_cutoff` | the load of the store on the day of registering |

## Against fooling ourselves

The owner asks for this above all else: no system that only fits its own past.

1. **Nothing here was chosen on a result, and nothing changes after one.** Not one number, coin, day or exchange. Who wants another number makes another campaign, which carries the looks of this one and has a higher bar.
2. **Four tries, one road.** What fails is not repaired. What explains it comes later and cannot win.
3. **The hole that stays.** Parts of the numbers (20 days, the shares, the brake) come from studies of 2023 to 2026, which saw a third to two thirds of our tested half. agy calculated what that does: a worthless strategy passes in 4 to 9 of 100 cases in place of 3. Four more come from looking at the same years, though at no strategy of ours: the 2 % band around the 200 days (chosen to halve the false turns), the 25 coins and the order of the two strategies (momentum studies), the three shocks (10 October 2025) and the spreads (December and January). No calculation on old prices repairs it. So **grade 1 means "may try with 500 dollars, of which at most 150 can be lost", and nothing more**. The report says so above the verdict.
4. **Only days after the lock are clean.** Grade 2, and every dollar above the trial, is decided by days that lie after the registration: pretend trading and the trial itself, under the same unchanged rules.
5. **The second exchange can only take away.** So can the higher costs.
6. **Few episodes is told before** (B5), not found afterwards as a reason.
7. **The answer "nothing" is a good answer.** It is written down in the same words and at the same place as a pass.
8. **What the seven explain may not come back.** Whoever has seen which change helped, knows it. No change that they suggest can earn grade 1 on 2020 to 2026, whatever number of looks is written beside it: only days after its own lock count. That holds too for a change that comes along inside another campaign on these years, such as the exits X1 to X5.
9. **The list of what is left for a person to decide after the prices are opened is empty.** B4, B5 and B6 are formulas, written here before their outcome is known.

## What must be built first

| # | What | Where |
|---|---|---|
| B1 | A book on Binance's prices may have a spot pocket (today refused: "only Hyperliquid's spot fees are known"; those are what it pays anyway) | `spec.py`, one check |
| B2 | Up to 600 coins in a book. **Built 02-01-27**: what every decision knew takes 0.9 GB at the worst; the whole run is measured on a **made-up** store of 600 coins; on the real one nothing that reads a price of afterwards runs before registering | branch `claude/many-coins` |
| B3 | `one_strategy`. **Built** | the same |
| B4 | The spreads, by one formula: per class of daily turnover of `spread_prior.json`, **twice the 90th percentile of the half spread**, `half = impact_spread_bps / 2`, written as `half_spread_bps`, rounded up to a tenth. Over every hour of every own coin of Hyperliquid, without the names of B6, from **22 December 2026 00:00 to 20 January 2027 23:00 UTC**, 30 whole days. The class of a coin in an hour is its turnover (close x volume) of the day that closed before it. A class with fewer than 5 coins or 1,000 hours takes the number of `spread_prior.json`. Twice, because nobody measured 2020 to 2025, and they were wider. Binance takes the same table. The days of Hyperliquid that were measured themselves keep their own spread, as the engine does. No other statistic is looked at | 21 January |
| B5 | A count of episodes as SF 3.3 means them, without returns: stretches in which more than half of the coins that may take part are in a leg of `trend_legs` at once, long and short apart, over the seven years and over the tested half. Below 30 on a side is said in the report. For the other two there is no such line: they turn 13 times and choose 180 times. **Whatever the count, all four stay in**; nothing is taken out to make the bar lower | Script, no result shown |
| B6 | The names that are left out, by a rule and not by hand: (a) the exchange calls the contract something else than a coin (`underlyingType` other than `COIN`, or a sub-type index, stock, metal, currency); (b) the coin is among the `stablecoins` or `wrapped` of `attention_universe.json`, or on the list of those the exchange no longer describes or never did: `BUSD`, `USTC`, `USDP`, `USDEX`, `EUR`, `AEUR`, `USDBRL`, `PAXG`, `XAUT`, `DEFI`, `BTCDOM`, `BLUEBIRD`, `FOOTBALL`, `ANTHROPIC`, `BTCST`, and on Hyperliquid `NFTI`. **Everything else stays in**: coins of exchanges such as `BNB`, packs of thousand (`1000PEPE`, `kPEPE`), and every coin that fell to nothing. The list with its sha256 is approved by agy before registering; a test holds it against the rule | `spec.py`, a data file |
| B7 | The first hour: the same four on BTC, ETH and SOL, once with hours and once with days only. Calculated after registering, together with the rest | run beside the verdict |
| B8 | The smallest change does not hold back an opening | `book_rules.py`, one line |
| B9 | The 25 largest (`largest`) as a setting of the list, for the replay and live | `selection.py` |
| B11 | A campaign of `explains` alone; the second exchange as `robustness` over a part of the days; 1,200 coins in a description (Binance had 887); a coin with days without any trade in its 120 does not take part. **Built 02-01-27** | PR #503 |
| B13 | Two pasts that the store does not have yet: the funding of Hyperliquid before 14 December (`lake_hl_funding_backfill`, about 8 nights, **waits for the owner's yes**), and the rest of Binance's contracts (54 waited for the files of December, which are there since 1 January). Both complete before `ingest_cutoff` | the server |
| B12 | Step 6, parts 1 to 3, with D21. **On main since 2 January** | |
| B10 | No price of later in a day without hours; nothing of Hyperliquid in a replay on Binance. **Built** | branch `claude/many-coins` |

## What happens with the answer

| Answer | Then |
|---|---|
| A candidate passes, and holds on Hyperliquid | Grade 1. Its 42 days of pretend trading count; then 500 dollars, with the owner's signature |
| Passes, but not on Hyperliquid | No grade. The report says where it breaks |
| Nothing passes | That is the most likely single outcome, and no reason to turn a knob. Pretend trading goes on as a test of the program. The next ideas are separate campaigns with their own numbers: the exits X1 to X5, momentum (from 30 January), holding costs as an idea of its own |
| The combination passes and no part does | Allowed by D21, and the report says it in so many words |

**Pretend trading waits for one thing: the owner's choices below.** Once they are fixed it may start in January, before the verdict; else two weeks of live results would nudge them. Its 42 days count only for exactly the description that was registered.

## For the owner to fill in

1. The kept part of the spot pocket (advice 50 %).
2. The shares 40 / 40 / 20 (advice: as they stand).
3. The 25 most traded coins in place of a fixed line in dollars (advice: yes).
4. Nothing else. Sizes in dollars come with the first rule set.

## Validate Contract

Round 1 on `e2c7c2ee` (Antigravity, 02-01-27): BLOCKED, with calculations on made-up prices. Taken over: four tries; the 25 largest; no stable coins, gold, indices or stocks; no leverage of today; the price and the stop of a day without hours; nothing of Hyperliquid on Binance; every field of the description; the smallest change; the overlap with the studies said openly, with grade 1 as a trial only.

Round 2 on `334c51b7` (Antigravity, 02-01-27): CONDITIONAL, seven places where somebody could still choose afterwards. Each has a rule now: the formula of the spreads, the rule for the names, all four stay whatever the count, the second exchange with its days and registered together, no way back for what the seven explain, no run on real prices before registering, and pretend trading only after the owner's choices. Every field of the description is named.

Round 3 on `6a86e797` (Antigravity, 02-01-27): CONDITIONAL. The design is approved; left were exact formulas (B4, B5, B6) and what code and store still lacked: the second exchange in the ledger, 1,200 coins, flat days, and two pasts that are not complete. All in.

Gate: (waits for round 4)
