# Does a crowded coin announce trouble? A test on the past (SIMPLE plan)

- **Date**: 01-01-27. **Status**: PLANNED, no result seen. **Written by**: Claude. **Checked by**: Gemini (reviewer).
- **Owner's decision, 01-01-27**: "we can test the warning, no conclusions yet, reddit stays as it stays a valid source to measure narrative, mindshare".

## In plain words

Two studies of the literature say: a crowd around a coin does not tell that it will rise, but it may tell that wild weeks or a fall come. Some signs of a crowd have years of history for free (trades and funding from 2020, open interest from December 2021). We test those on the past, with rules fixed here. The result says something about a **warning**. It says nothing about whether a source measures narrative or mindshare well: no source is removed or loses weight because of it.

## What cannot be tested yet

Telegram, Reddit, news, YouTube, TikTok and Farcaster have days or weeks of history. They get exactly this test later, unchanged, when 52 weeks are complete. Until then the page says "not tested".

## Data

| What | From | Size |
|---|---|---|
| Candles of a day: prices, high and low, dollars, number of trades | Binance Vision, USD-M, monthly files, all 935 USDT markets, also those that disappeared | BTC 0.18 MB; all together under 0.2 GB |
| Funding | same, monthly files | under 0.1 GB |
| Open interest in coins, all accounts and large traders, one file a week (Sunday) | same, `metrics`, only for a coin in a week in which it takes part, and the four Sundays before. **It begins on 1 December 2021** (looked up for twelve coins; only BTC goes back to September 2020) | about 6 KB a file, estimated under 0.6 GB |
| Wikipedia views by people (`agent=user`), English | Wikimedia, the article list we have | small |

Terms of Binance Vision 1.1 (21-12-26), clause 4.2, allow this for the owner's own use. Nothing goes into the live stores: one folder of its own on the PC, not in git.

**What is known on a Sunday:** everything with a time before Monday 00:00 UTC. The last candle is that of Sunday; funding with the stamp Monday 00:00 is left out; the last reading of `metrics` is that of 23:55 or earlier the same day.

## Who takes part

Each Sunday: the 76 USDT markets with the most dollars traded in the 30 days before, with at least 60 days of candles **and with trades on that Sunday itself**, without stablecoins, gold, stocks and indices (the list of excluded names is saved before the calculation, and is made from names only). Chosen with what was known that day, so dead coins take part, and only for as long as they trade: one that stopped on Wednesday is not in the choice of the next Sunday, however much it traded before.

## The five signs

Ratio = ln(sum of the last 7 days / 7) - ln(sum of the last 30 days / 30). High = more crowded.

| # | Sign | Exactly | Beside it, more than the controls below |
|---|---|---|---|
| S1 | Many small trades | ratio of the number of trades. Because the ratio of dollars is a control, this is the same question as "smaller trades"; so that is no sign of its own any more | ratio of dollars traded |
| S2 | More money traded | ratio of dollars traded | nothing |
| S3 | More open futures | ln(open interest in coins on Sunday) - ln(mean of the four Sundays before) | ratio of dollars traded |
| S4 | Buyers pay more | mean funding per day over 7 days | ratio of dollars traded |
| S5 | The public more bullish than large traders | ln(`count_long_short_ratio`) - ln(`sum_toptrader_long_short_ratio`) | ratio of dollars traded |

A sign that is missing, or that has a zero where a logarithm is taken, is left out for that coin and week, never filled. Then, **among the coins that are left for that sign on that day**, the sign and every control become normal scores: equal values share the mean of their ranks, the score is the inverse normal of (rank - 3/8) / (n + 1/4), and the mean of the column is taken away. So for S3 with 55 coins also the controls are scored anew among those 55.

**Wikipedia gets no verdict.** Our list of articles is made from coins that still live, so it knows who survived. Its numbers are calculated in the same way and shown apart, with that remark; they count in no correction and can never become "works". The honest test of Wikipedia, Telegram, Reddit and the others is the one on days from now on.

## The two questions

- **Y1, wild**: ln of the root mean square of the daily log returns of the next 7 days, with 0.0001 as a floor. A coin that stops trading counts with the days it has, when there are at least 3; a mean, not a sum, so fewer days do not look calmer.
- **Y2, fall**: 1 when the log return from Sunday's close to the last close of the next 7 days is below -1.5 x V30 x root(7), else 0. V30 is the root mean square of the last 30 daily log returns.
- **Coins that stop.** With fewer than 3 days after Sunday Y1 is missing. A coin without any day after Sunday is left out of both questions and both countings: it may have been settled on Sunday morning, and nobody could hold it in the week after. How many there are is reported. Everything is calculated a second time with every coin that stops between Monday and the end of that week counted as a fall, once. A verdict "works" on Y2 must hold both ways.

**What the price already tells** (the controls, always in): ln of the mean daily range, `ln(high / low)`, of 1, 7 and 30 days; ln of the root mean square of the daily returns of 7 and of 30 days; return of 7 and of 30 days; the size of the 7-day return without its direction; ln dollars traded of 30 days. Floors of 0.0001 under every logarithm of a movement. Ranges, because a single candle has no volatility and a flat Sunday has none at all.

## The sum

1. Every Sunday one regression over the coins, ordinary least squares, **with a constant**: Y on one sign plus the controls of that sign. Sign and controls are the normal scores above. **Controls may say the same:** in a week in which all coins rose, or all fell, the 7-day return and its size have the same order, or exactly the opposite one. So every regression, also those of the forecasts, takes the one solution with the smallest sum of squared coefficients (`numpy.linalg.lstsq`, singular values below 1e-8 of the largest are zero); it does not depend on the order of the columns, and the sign's own coefficient does not change by it. A control that is the same for all coins that day is a column of zeros and gets 0; a sign that is the same for all, or that the controls explain completely (what is left of it is below 1e-10), leaves the week out. **Y is never standardized**: Y1 stays a logarithm, Y2 stays 0 or 1. So a week without a single fall gives the coefficient 0 and stays in. One number per week: the coefficient of the sign. A week with fewer than 30 coins that have the sign and all controls is left out, which is known on the Sunday itself, except for coins that stop (above).
2. The mean of those numbers divided by its Newey-West error (Bartlett, 4 weeks), against Student's t with `floor(1.5 x weeks / 5)` degrees of freedom. On made-up independent weeks this gives 5.5 to 5.8 % for any false pass among ten; the normal line gives 6.8 to 8.2 %.
3. **First part: 2021-01-03 to 2024-12-22** (208 Sundays, both ends included; S3 and S5 from 2022-01-02, 156 Sundays). **Second part: 2025-01-05 to 2026-12-20** (103 Sundays). The second part is calculated once, after the first part is saved with its digest. One Sunday lies between them, so no outcome of the first part lies in the second.
4. 5 signs x 2 questions = **10 tests**. First part: one-sided 5 % after Holm over the 10. What passes goes to the second part: one-sided 5 % after Holm over those that passed.
5. **Large enough to matter**, in the second part: the most crowded tenth of the coins against the middle, which is the mean coefficient x 1.755, is at least **5 % wilder** (Y1: 0.0488) or falls at least **2 points of a hundred more often** (Y2: 0.02).
6. **It helps a forecast**, in the second part: for every week two forecasts of how much each coin differs from the average of that week, one from the controls alone and one from the controls and the sign. Each has its own coefficients, the mean of its own weekly regressions in the 104 weeks before, whose outcomes are all known on that Sunday. **Both are estimated and judged on exactly the same coins in the same weeks**: those that have the sign, all controls and the outcome. So the one without the sign is estimated anew for every sign. Per week the mean of the squared errors over its coins; then the mean over the weeks is lower with the sign than without. For Y2 this is the squared error of "fell or not, minus the share of that week", not the Brier score, in which the difference between weeks would drown everything.

**Warning works** for a sign and a question = points 3, 4, 5 and 6 all hold. Otherwise: "not shown". Nothing in between, and no second try with other windows; another rule is another test with its own plan, and the count of 10 goes on.

**What this can find** (made-up weeks, Y1 that differs between coins with a spread of 0.5 in its logarithm, controls that explain 40 %, an effect that changes from week to week by 0.15): of effects of 0.05, 0.08 and 0.10 standard deviations, 78, 99.7 and 100 % pass both lines, and 30, 90 and 99.5 % are also large enough. So an effect of 0.05 is seen and called too small; that is meant.

## Reported, decides nothing

Every one of the 10 outcomes with its interval, also the failures, and Wikipedia's apart; the same per year; how often a fall came in the 10 % most crowded coins against coins with the same movement (nearest neighbour on the three ranges); how many coins have each sign; the coins that stopped.

## What is not in it

No strategy, no position, no profit: no such number is calculated, so the rule "no strategy return before the ledger of Step 6" holds. The page and the score do not change; what we do with the result is a new decision of the owner.

## Steps

1. `api/analytics/attention/warning_test.py`: pure functions (signs, controls, outcomes, weekly regression, Newey-West, Holm, error out of sample). NumPy, and SciPy for Student's t and the inverse normal; both are in the project already.
2. `api/scripts/warning_test.py fetch | first | second | report`. `second` refuses without the saved first part and refuses a second run. `first` refuses when the code differs from a commit on `main`, and writes the commit, the digest of the data and the time.
3. Tests with made-up data (below), review, merge. **Only then** `fetch` (at most 0.9 GB, stops there), `first`, `second`, `report`, on the PC.

## Proof

| # | Requirement | Test |
|---|---|---|
| T1 | Nothing from Monday on is used | Change every value with a time from Monday 00:00 on, funding and `metrics` of exactly 00:00 included: the choice of coins, the signs, the controls and the coefficients of the forecast for that Sunday stay the same to the last bit. A planted use of Monday's value fails |
| T2 | No false warnings | Made-up markets (Y1 differs between coins with a spread of 0.5; a third of the coins without S3 and S5) in which the signs follow movement and volume but add nothing, through the whole chain. In full: 1,000 markets, any pass in the first part at most 8 %, any "works" at the end at most 2 %. In CI: 60 markets, at most 6 and at most 2 |
| T3 | A real effect is found, for both questions | A planted coefficient of 0.06 on Y1 (0.12 of its spread of 0.5; the most crowded tenth 11 % wilder), and one that makes the most crowded tenth fall 5 points more often: "works", with all four points, in at least 80 % (in full 300 markets, in CI 20) |
| T4 | A too small effect is not called useful | A planted coefficient of 0.015 on Y1 (the most crowded tenth 2.7 % wilder): "works" in at most 10 % |
| T5 | Coins that stop | After 0, 2, 3 and 6 days, calm and falling: Y1 and Y2 by hand, both ways of counting; one that stopped on Wednesday is not chosen on the next Sunday and is counted as a fall once; a market that did not exist yet does not take part |
| T6 | The sums | Regression, Newey-West with its t, Holm and the two forecasts against a second, plain way of calculating, equal to 1e-10, with many equal values among them. The second way solves by pseudo-inverse through the eigenvalues, the first by `lstsq`. Both forecasts see the same coins: changing Y, and every control, of the coins that lack the sign leaves both errors the same to the last bit |
| T7 | Odd days | A week without any fall gives 0 and stays; a flat Sunday; a day without trades; a sign for 29 coins leaves the week out, for 30 keeps it; a control and a sign that are the same everywhere; a week in which all coins rose and one in which all fell, with the columns in two orders; the first and last Sunday of both parts, and their numbers 208, 156 and 103; missing is never zero |
| T8 | The order | `second` without `first`, twice, or with other data or code is refused |

The full numbers of T2 to T4 go into the report and are made **before** `fetch`.

## Risks

- Binance may have repaired old files later. The digest fixes what we used.
- Crowds on Binance futures are not all crowds.
- S3 and S5 have one rising and falling market less than the others.
- Found on 02-01-27 in the downloaded files, before any sign was put beside an outcome: for most of 2022 the archive has no number of the large traders. S5 then has about 105 weeks in the first part, S3 up to 156. The open interest is now read for itself; the public and the large traders come from one and the same moment. English Wikipedia articles exist for 11 to 17 of the 76 coins, below the 20 that the program asks of Wikipedia and the 30 of the other signs: no number for Wikipedia.

## Checks by the reviewer

Round 1 on `3448b8aa` (Gemini, 01-01-27): CHANGES NEEDED, seven findings, all right, all repaired: Y is not standardized any more; 1 % better could never be reached by the effect we look for, so "large enough" is now said in wildness and falls; stopped coins looked calm; Wikipedia's list knew who survived; four weeks and Student's t instead of eight and the normal line; two signs were one; the tests had holes.

Round 2 on `9547b972` (Gemini, 01-01-27): CHANGES NEEDED, five findings, all right, all repaired: the two forecasts must see the same coins; a coin that stopped stayed in the choice for weeks; the made-up spread of Y1 was not said; equal values and the range were not exact; 208 and not 207 Sundays, and SciPy.

Round 3 on `c53c04d6` (Gemini, 01-01-27): CHANGES NEEDED, two findings, both right, both repaired: in a week in which everything rises two controls are one, and the test of the same coins could not fail.

## Result of the first part (calculated once, 02-01-27, 07:08)

Commit `4f0d9646`, data `efe673bd82db`, 208 Sundays, 76 coins a week; the digest of `first.json` is `58b893a3dc6a982f`.

| Sign | Next week wilder: effect, p after Holm | A hard fall more often: effect, p after Holm |
|---|---|---|
| S1 many small trades | -0.006, 1.00 | -0.014, 1.00 |
| S2 more money traded | +0.011, 0.21 | +0.005, 0.13 |
| **S3 more open futures** | **+0.022, 0.0008: passes** | +0.007, 0.08 |
| S4 buyers pay more | +0.008, 0.13 | +0.002, 0.93 |
| S5 the public more bullish than the large traders | -0.008, 1.00 | -0.005, 1.00 |

**One of ten questions passes the first part, and none about falls.** S3 goes to the second part (2025 and 2026, from 4 January). Said beforehand, so that nobody is surprised: +0.022 makes the most crowded tenth 3.9 % wilder (`exp(0.0218 x 1.755)`); the line for "large enough" is 5 %. If the second part finds the same size, the answer is "real, and too small to use".

Wikipedia, shown apart and without a verdict: nothing (p 0.59 and 0.79).

## Validate Contract

Gate: (waits for the reviewer)
