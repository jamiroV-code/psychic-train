---
name: plan:step-6-proof
description: "Step 6 of the big upgrade: a ledger in which every try is written before its result can be read, one honest test against luck and against the market, the two grades of the trading strategies, and the page /backtest. Six PRs. No real result before the first campaign is locked."
date: 31-12-26
status: draft; waits for the answers to the outside questions, then for the check by agy
metadata:
  node_type: memory
  type: plan
---

# Step 6: proof - PLAN

**Date**: 31-12-26
**Complexity**: COMPLEX (statistics that decide about money, a new part of a database that may never be rewritten, six PRs)

Read with it, in this order; what stands higher wins: `trading-system-amendments_28-12-26.md` 3.1 and 4 "Step 6" (**TS**), `step-F-finder-btc-war-room-spec.md` 1.3, 1.7, 3.2, 3.3, 4.6 (**SF**), `step-V-direction-model-spec.md` (g) (**SV**), `momentum-factor_SPEC_14-12-26.md` section 9 (**MF**), `step-06-validation-cpcv-dsr-spec.md` (**S6**). All on the branch of the specs. The judgement of 28-12-26 on the ten changes of the test: `strategy-checks-judgement_28-12-26.md` in the owner's Documents.

## In plain words

The replay engine can now say what a rule would have earned. That is dangerous: whoever tries fifty rules always finds one that looked good. Step 6 does three things. It **writes down every try before anybody sees its result**, so that nothing can be forgotten. It asks of the best one: **would luck have done this too, with so many tries, and would simply holding the same coins have done it?** And it turns the answer into the two grades that the owner approved: small money after grade 1, more after grade 2.

## Measured for this plan (made-up prices only, `spa.py`, 31-12-26)

Days with swings that come in clusters and with fat tails, in a market that itself rose with a Sharpe ratio of 1.0. Versions that resemble each other for 70 %. The line is 10 %.

| Years | Versions tried | Luck passes when the question is "more than zero" | Luck passes when it is "more than holding the same amount" | Real edge of 1.0 beyond holding passes | Edge of 1.5 passes |
|---|---|---|---|---|---|
| 2 | 1 | **42 %** | 13 % | 54 % | 81 % |
| 2 | 3 | **44 %** | 12 % | 44 % | 66 % |
| 2 | 10 | **43 %** | 11 % | 30 % | 50 % |
| 4 | 1 | **49 %** | 10 % | 79 % | 94 % |
| 4 | 3 | **55 %** | 11 % | 61 % | 93 % |
| 4 | 10 | **59 %** | 10 % | 42 % | 82 % |

Luck with positions that last about 5 or 60 days in place of 20 passes in 8 and 12 %; with blocks of 1, 5 or 20 days in place of 9 in 9, 11 and 11 %. So neither the length of a position nor that of a block changes much here.


- **The comparison with holding matters more than any formula.** Without it a rule without any skill passes in nearly half of all cases, only because the market rose.
- The test keeps its promise: about 10 % at a line of 10 %. (400 runs a row for luck and 250 for an edge, so give or take 3 and 6.)
- Fewer versions help more than anything else.

## Scope

In: the ledger; the gate and its tests of itself; diagnostics of a signal; the reports and the two grades; `/api/backtest`; the page `/backtest`; the fields of MF-5 and of SV's campaigns; the opening of the lock on real prices, for registered tries only.
Out: running any real campaign (each has its own plan of one page, locked before its first result); the AI that searches (Steps 7, 8, 8A: they get the ledger and the test); `/research/finder` (F-6); orders.

## After the outside answer (Gemini Deep Research, `gemini-step6-proof_01-01-27.md`; calculated again by Claude, 01-01-27)

The report rests partly on simulations of its own that nobody can see. So every claim that changes this plan was calculated again with our own code, on made-up prices (ten coins that move together, drift 40 % a year, swings of 70 %, clustered and with fat tails; two years before and two years of test, 2,000 runs each).

**1. Our yardstick was unfair.** It took the average position of the same days that are tested, so it knew how those days ended. My simulation of 31-12-26 missed it, because its strategies did not react to prices.

| Passes at a line of 10 % | Follows the trend, no skill | Follows, real skill | Goes against it, no skill |
|---|---|---|---|
| Average of the tested days (the plan until today) | 4.8 % | 22.9 % | **18.0 %** |
| Average of the two years before, frozen (Gemini) | 8.8 % | 33.5 % | 13.2 % |
| **Average of all days before (chosen)** | 8.7 % | 33.6 % | 12.7 % |
| The same positions moved in time (Gemini, as an extra) | 9.6 % | 32.9 % | 14.6 % |

The running average is as good as the frozen one. It was tried with two years of positions before the tested days; the plan asks for at least one (D1). It still lets a little too much through for a strategy that goes against the trend; the report names that when the average position falls after a rise.

**2. Two looks of 5 % are 8 % together.** Confirmed to the decimal. Kept, and said aloud. A stricter first look (1.3 % after 12 months, 7.6 % after 24) finds 50 instead of 46 of 100 good strategies in the end, but after 12 months only 11 instead of 26.

**3. The measure of a hidden crash** (two years of days):

| Refused | Harmless, fat tails | Harmless, very fat tails | Rare crash | Some crashes | Slide of four days |
|---|---|---|---|---|---|
| Worst against best twentieth of five days, 1.25 (the plan until today) | 8.3 % | 12.7 % | 66 % | 69 % | 82 % |
| **L-skewness, days or five days (chosen)** | 5.2 % | 12.6 % | 86 % | 99 % | 84 % |
| The same with 12 months of days (first look of grade 2) | 4.2 % | 10.3 % | 67 % | 90 % | 62 % |

**4. An edge that died a year ago.** The last twelve months above zero costs a living strategy 1.7 points (55.2 to 53.5 %) and brings a dead one from 55 to 40 %. The last six months, as the plan had it, cost 6.6 points for 36 %.

**5. What this whole test can do.** A strategy with a true Sharpe of 1.0 beyond holding passes D2 of grade 1 in 55 of 100 cases and D2 of both grades in about 25, **when it is tried alone**. With more strategies together, and with (b) to (f) on top, it is less. So "no grade" means "not shown", never "shown to be bad", and the report uses those words. How much money follows from how much evidence is decided in Step 9; D20 (4) is made for that, and D21 keeps the way open.

**6. More tries** (owner, 02-01-27: "more testing of strategies, combinations", "the heavy tester should be running a lot"). Calculated with the code of PR 2: two years of days with fat tails, 600 times, line 10 %. Three strategies, and the same three together as a fourth try:

| True Sharpe of the three | Move together | One of the three passes | One of the four passes | The combination itself | The combination as the only try |
|---|---|---|---|---|---|
| 0, 0, 0 (nobody has skill) | 0.2 | 9.5 % | 9.5 % | 3.7 % | 9.2 % |
| 1, 1, 1 | 0.2 | 71 % | 75 % | 68 % | 83 % |
| 1, 1, 1 | 0.6 | 59 % | 60 % | 51 % | 65 % |
| 1, 1, 0 | 0.2 | 57 % | 57 % | 39 % | 54 % |
| 1, 0, 0 | 0.2 | 39 % | 39 % | 16 % | 29 % |

The fourth try lets no more luck through, and costs each single strategy about 1 point. It costs the combination itself 12 to 15 points against being tried alone; that is the price of also hearing about the parts. (Round numbers: 600 runs, so up to 4 points either way. The combination is a plain average there; in a real book the strategies also share limits.) When only one of three is good, the combination still passes in 16 to 27 % of the cases: D21 (4).

**A machine that tries all day** was worked out and **not taken** (agy, 02-01-27). Two years of practice are too noisy for it: among 50 ideas a true Sharpe of 1.0 reaches the best five and then passes in 21 % of the cases, among 2,000 in 3 %, against 10 % for luck. And one exam that is used again and again fills up with luck: after five rounds of five worthless tries 21 to 24 % had a winner, although every round counted the ones before. **What was approved already is better and stays:** the road of a new strategy (TS 3.3) with its three closed zones, rounds of four and at most 12 per half year for all sources together (Steps 7, 8, 8A). What the worker can do all day meanwhile: try to break the candidates (other settings beside the registered ones, higher costs, later orders, coins left out one by one). Those are tries of the role `robustness`: they are kept apart, can only take a grade away, and never choose.

**Not taken over:** the bootstrap with weights, tests that may be looked at every day (they find far less within two years), the moved positions as a second verdict (no better than the running average, and worse against strategies that go against the trend: 14.6 %), a tested block length (it reacts to noise), and Treynor-Mazuy and Henriksson-Merton.

## Points decided here

| # | Point | Choice | Differs from S6 |
|---|---|---|---|
| D1 | **What is tested** | The daily result in dollars at the fixed reference size, after all costs, **minus** what a slow mix earned on the same day: the same coins, each with the average net amount the strategy held **on all days before that day, from the start of the history** (changed 01-01-27, see "After the outside answer"), with its own costs. It always begins at the first day of the history, in grade 2 too: it is made of positions from before, never of results, so no day before the lock counts in the verdict. Before the tested days there must be at least 365 days of positions, else `not-applicable-short-history`. Perpetuals and spot added up. Never sums over several days. The constant mix of Step 5, with the average of the whole period, stays on the page of Step 5; it decides nothing | S6 tests the plain return |
| D2 | **The main test** | One: draw the days again in blocks, all versions together, and ask how often luck gives a best one as good as ours. Hansen's test for superior predictive ability, divided by its own spread (studentized, consistent centring); circular blocks of `ceil(T^(1/3))` days; **10,000 draws**; step by step (Romano and Wolf 2016, algorithm 4.1), so that a second good strategy is not hidden behind the first. **Every version gets its own adjusted p-value, and D5 (a) reads that of the named candidate**, also when another version is better; the seed comes from the digest of the campaign, so nobody can draw again until it fits | Takes the place of DSR, the second hurdle and `N_eff` as the thing that decides (changes 1, 2, 3; judged and agreed by agy on 28-12-26) |
| D3 | DSR, PBO, `N_eff` | Calculated and shown, never deciding for the campaigns of the owner's strategies, SV and SF. **For rules of the research agent (8A) S6's gate is what the specs still say;** that is decided in the plan of Step 7, not here. So the code of both exists, and the report names which one counted | Change 4. TS 4 has this already |
| D4 | A failed, cancelled or lost try | Adds one version of pure luck to the test: the series of the campaign's days, drawn with a seed from its own trial id, with the spread of the median version. `carried_looks` adds as many | S6 adds 1 to `N_eff` (change 7) |
| D5 | **Grade 1** (TS 4) | All of these, on the **second half** of the history, for the candidate that was named beforehand: (a) D2 over the strategies tried together, line 10 %; (b) net result above zero at 1x and at 1.5x costs; (c) the result above the yardstick over the **last 12 months** is above zero (the tested half must hold at least 12 months, else no grade); (d) it does not fall harder than it rises: Hosking's L-skewness (1990, formula 2.4) of the plain net results is not below `-3.3 x sqrt((0.1866 + 0.8/n)/n)` over days, and not below `-2.5 x` the same root over blocks of five days. The blocks are cut five times, each time one day later, what is left over at the end falls away, and the median of the five counts: with one cut the verdict on a strategy with a crash depends in a quarter of the cases on the day it begins; (e) no liquidation at 2x costs; (f) every series that the rules, layer 3 or the compass use has `trading_allowed = true` (TS 4, r15): else no grade, `source-not-for-trading` | New. (d) makes the owner's words measurable; agy judges it |
| D6 | **Grade 2** | Only days after the lock. Two looks, 12 and 24 months after the first day of the trial, each with a line of 5 % shared by all strategies that reached the trial (Holm). The second look counts all 24 months, the first 12 included. **Together that is a chance of 8 % on a false yes, not 5 %, and the report says so** (7.3 to 8.6 % when one year is much wilder than the other). Same conditions (b) to (f), and no unexplained difference between live and replay. A look is a try and stands in the ledger; a third look is refused by the code | New |
| D7 | CPCV and walk-forward | Our own splitter, about 60 lines of NumPy. The median path above zero, the walk-forward above zero, and its last two parts together above zero. They **show** for the strategies and **decide** where S6 or MF says so | `purgedcv` 1.0.9 needs scikit-learn (looked up on 31-12-26) and brings nothing we cannot write. **No new package at all.** Changes 5 and 6 |
| D8 | Comparing two books | The difference of two Sharpe ratios at equal risk, Ledoit and Wolf (2008), Newey-West over 20 days; Holm over the tries that belong together (SF 3.2: five long, three short apart; SV: per campaign) | As the audit of S6 says |
| D9 | **Side results stay closed** | The trials "without the compass", "without shorts", "without layer 3" explain and choose nothing (TS 4). Their numbers are written in the ledger and stay **sealed** until a report with `kind = decision` for that campaign stands in `validation_reports`. No row is ever changed for it. The API answers `sealed`, the files stand in a folder that the page does not serve | New; agy asked for it on 28-12-26 |
| D10 | **The lock on real prices** (Step 5, P7) | `only_made_up_prices` becomes `may_look(token)`. **(1)** Without a token everything is as today: a made-up store opens, a real one gives `needs-trial-ledger`. **(2)** `trial_ledger.open_trial` writes the row "this job begins to look" in a transaction of its own and commits it; only then does it make a token, and only after that does the job read anything at all, decisions included. The token names the look and stands in a set of the running process; `may_look` asks that set, not the shape of the token; the end of the job takes it out, in `finally`. **(3)** The parity command reads what was known (`decision_frame`) and never what happened, so it needs no way around, and gets none. The guard that only `data.py` makes an outcome gets a second half: only the worker's job asks for a token | Step 5 leaves this to us |
| D11 | Registered before run | A campaign holds the digests of all its descriptions, the candidate, the period, the cutoff, the stage and `human_prior_cutoff`, and is closed when it is made. A try that is not in it is refused (`unregistered-spec`). A change of one number is another campaign, which carries the looks of the one before | MF-5 asks this for momentum; here for all |
| D12 | A sweep | Not built. S6's sweep of 50 versions is the opposite of D11, and no approved campaign needs one. 8A brings its own | S6 (a), H17 partly |
| D13 | Two rows for one try | `looks` (written before the first price is read: job, campaign, digest, time) and `trials` (written before the result can be read). Both only grow. A look without a trial counts as a lost try | S6 has `data_read_utc` in the queue, which is no part of the chain |
| D14 | The database | `experiments.sqlite3` from version 2 to 3, in the way the module does it now (one step in one transaction, the table with a CHECK made anew). **Backup:** the file is in the nightly copy already; the digest of the newest row goes out with the daily Telegram message, so nobody can write a new history unseen | S6 (a), TS 5 |
| D15 | Diagnostics of a signal (S6 (b)) | Rank IC, forward returns, three barriers, the three axes of the market. **They describe and never decide.** For `direction_single` and `xs_factor` only; a book of strategies has no single signal | S6 says "each campaign" |
| D16 | Too few cases | S6's rule for yearly and quarterly inputs stays. New, **for stage 1 only:** fewer than 30 separate episodes (SF 3.3) gives `not-applicable-low-n` for a leg campaign. Stage 2 cannot reach 30 (14 and 27 were counted); it shows the number and asks what SF 3.3 asks: net above zero, at 1.5x costs too, no liquidation | SF 3.3 |
| D18 | Kinds of trials | `role` is one of `candidate`, `registered` (beside the candidate, counted), `explains` (sealed, counted), `robustness` (MF 9.3, not counted, from the generators only) and `look` (grade 2) | MF-5 has two |
| D19 | What of MF-5 is built here | The fields, the named candidate, the rules for robustness rows and their route `POST .../robustness` (PR 1, 3 and 5). The generators and the daily job `xs_factor_snapshot` come with the momentum factor (MF-6): without its kind they have nothing to run | - |
| D20 | **What stands beside the verdict and never decides** | (1) the same question with another method, the fixed-b test with cosines (Lazarus and others 2018; no drawing of lots); for the candidate only and with the same sharing of the line (its p-value times the number of versions); when it and D2 fall on different sides, the report says "borderline", which changes no verdict; (2) the result per block of two months, as many whole blocks as the tested days hold (6 in a year, 12 in two), the interval from those blocks (Ibragimov and Mueller 2010), and the result without the best block; (3) the slope against BTC; (4) **what to expect:** the measured Sharpe ratio **beyond the yardstick** times `0.36 Y / (1 + 0.36 Y)`, with Y the years that were tested (2 years: 0.42). It is calculated for the candidate that was named beforehand, never for the best of several | New. A strategy that passes looks better than it is: with a true Sharpe of 1.0 the ones that pass show 1.5 |
| D21 | **The strategies together** (changed 02-01-27, see "More tries") | A campaign of the owner's strategies may hold, beside the single ones, **one** combination of all of them: a `strategy_book` in which more than one of `trend_legs`, `strong_weak` and `spot_season` is filled. **(1)** In such a campaign every try of the role `candidate` may earn grade 1, each by its own adjusted p-value of D2: that is what the steps of Romano and Wolf are for. At most four candidates, all named when the campaign is registered; D20 (4) is then not calculated, because the best of several was chosen by this same test. **(2)** The combination is refused (`combination-after-the-look`) unless each of its parts is a candidate of the same campaign and **none of those strategies has ever had a look in another campaign of the same stage**, whatever its numbers were. The code asks this by the name of the strategy, read from the description itself, when the campaign is registered and again before the look. So it is now or never: whoever has seen `trend_legs` alone can combine it only on new days (grade 2) or by a decision of Step 9. **(3)** A registered try that was never run counts as a lost try (D4) in every report, except the role `robustness`. **(4)** The report shows the combination beside its best part; when it is not better, it says so, because one good strategy can carry two empty ones (with a true Sharpe of 1.5 in one of three it passes in 24 to 27 %, with 1.0 in 16 %). A grade of the combination says nothing about a part, and the money is decided in Step 9 | Owner, 02-01-27: he wants combinations tested. Pairs are left out: seven tries instead of four cost each strategy about 3 points |
| D17 | A rule from a drawing or a note | `human_prior_cutoff` on the campaign: days before it can only reject (SF 4.6). An unproven rule of the owner never gets a grade; its results stand in a list of their own | SF 4.6, TS 12 |

## The six PRs

| PR | Contents | Gates | Needs |
|---|---|---|---|
| 1 Ledger | Version 3 of the database; `api/data/trial_ledger.py` (campaigns, looks, trials, reports; chain, check, series of days); the token of D10; the job `backtest_run` writes its look and its trial; cancelling between phases; sealed results (D9); Step 5 gives the daily series of the headline, of both yardsticks, and per strategy | H2, H3, H19, U1, U2, U3, U9 (looks at nothing later), U10 (1) | Step 5 PR 6 |
| 2 The test | `validation/{blocks,spa,sharpe,splits,neff,dsr,pbo}.py`, pure NumPy and SciPy; the test of the test | H1, H1b, H4 to H8, U4, U5, U9 (passes) | Nothing: can be built beside PR 1 |
| 3 Grades and reports | Job `validation_run`; grade 1, grade 2 with its two looks; Holm; DSR and PBO beside it; low-N; the reports of MF-5 | H12, U6, U7, U8, U10 (2), AC-MF-25 to 28, 36 | PR 1 and 2 |
| 4 Diagnostics | `validation/{diagnostics,barriers,regimes}.py` | H9, H10, H11 | PR 2 |
| 5 API | `api/routers/backtest.py`, `api/models/backtest.py` | H13, H14, H16, H17 (without the sweep) | PR 3 |
| 6 Page | `/backtest`, one question: "Does this rule hold after costs, and after counting every try?" Built by Antigravity with the charts of Step 3 | H15, budget file of the page | PR 5, Step 3 merged |

One branch per PR from the newest `main`: `claude/step6-pr<n>`.

## Touched files

New: the files above, `api/tests/data/test_trial_ledger.py`, `api/tests/analytics/backtest/validation/test_*.py`, `api/tests/routers/test_backtest_router.py`, `api/tests/tooling_guards/test_trial_ledger_guard.py`.
Changed: `api/data/experiments_queue.py`, `api/scripts/research_worker.py`, `api/analytics/backtest/{data,run,book_report}.py`, `api/main.py`, the guards for routers and openers (one line each).
**Not touched:** the engine, the ledger of money, costs, funding, margin and the strategies. If a number of Step 5 has to change, that is a PR of Step 5.

## Implementation checklist

**PR 1 Ledger**
1. Tables `campaigns`, `looks`, `trials`, `validation_reports`, each with `prev_digest`, `digest`, and triggers that refuse UPDATE and DELETE. The job status `interrupted`.
2. `trial_ledger.py`: only the standard library, no connection of its own. `verify()` walks all chains when the worker starts and before every report; a broken chain stops every write and says so on the page.
3. The order, fixed by tests: look on the disk, prices read, replay, trial with its daily series on the disk, and only then the answer of the job.
4. A job that looked is never taken over. Its lease runs out: status `interrupted` and one trial `interrupted`, in one transaction.
5. `may_look(token)` in place of the lock; the token names the look and dies with the job.
6. Sealed: a trial with `role = explains` gives only its digest until its campaign has a report with `kind = decision`.
7. The daily series: whole micro-dollars per day (`zlib+i64le/v1`), not returns, so that perpetuals, spot and yardsticks can be added up exactly; with its checksum and the money at the start. Daily returns for DSR, PBO, CPCV and 8A follow from it by one function: the change of the day through the account at the end of the day before (fixed size: through the reference size). A ruined account gives 0 after its ruin.

**PR 2 The test**
8. `spa(differences, *, line, seed)`: for every version its adjusted p-value and its studentized distance, which one is best, and the draws' 90 and 95 % line. Two implementations that agree to 1e-12: one with loops for reading, one fast.
9. Luck for lost tries (D4) and `carried_looks`.
10. `sharpe_difference` (D8), `holm`.
11. `splits`: purge and embargo by moments, CPCV (6,2), (8,2), (10,2), (10,3), anchored walk-forward with six parts.
12. `neff`, `dsr`, `pbo` as S6 (c), for the report.
13. **The test of the test**, in CI with fixed seeds and once in full on the server: luck with alike and with unlike versions; a rising and a falling market; an edge of 1.0 and of 1.5; a group of equally good versions; an edge that died a year ago; one series with rare crashes and one with rare gains.

**PR 3 Grades and reports**
14. `grade_1(campaign)` and `grade_2(campaign, look)`, each a pure function of ledger rows. The answer is a table of conditions with their numbers, never one word alone.
15. The report names: the question, how many tries, how many lost, what was looked at before, the two halves with their dates, and the chance that this test finds an edge of 1.0 with so many days.
16. The addendum MF-5: named candidate, robustness rows from the generators only, MinTRL, `E_xs`.

16b. D21: more than one `candidate` (at most four) in a campaign; the names of the strategies of every description stand in the ledger; `register` and `begin` ask whether one of them had a look in another campaign; every registered try without a trial is a lost try, `robustness` aside. The ledger has no column for one candidate: the roles stand in the descriptions.

**PR 4 Diagnostics**
17. As S6 (b), with D15.

**PR 5 API, PR 6 page**
18. As S6 (d) without the sweep; no route sorts or filters by a number of the test (H14).
19. The page shows first whether something was tested at all, then the conditions one by one, then the picture. A sealed result shows a lock and the reason.

## Proof list

Gates H1 to H20 are those of S6 (e), with these changes: H1 and H1b run on D2 (luck passes in 7 to 13 % at a line of 10 %, in 3 to 7 % at 5 %, on both kinds of campaign; an edge of 1.5 beyond holding over four years with one version passes in at least 88 %); H7 and H8 stay as tests of numbers that are only shown; H17 without the sweep and its duplicate points; **H3** on the series of point 7: 1,000 random series there and back to the last bit, a number that does not fit is refused, 3,000 days in at most 24 KB, and the same ruined account as S6; **H2** with `looks` in the place of `jobs.data_read_utc` (the queue gets no such column); H18 with `-n 0` and with the 10,000 draws inside its 60 seconds and 1.5 GB; H20 becomes: `uv.lock` does not change.

| Gate | Pass when | PR |
|---|---|---|
| U1 | No token, no price: a direct call, a forged token, a token of another job, of a finished job and of a look whose transaction was rolled back all give `needs-trial-ledger` with zero values read; a made-up store opens without a token; the look is on the disk before the first question to the store, `history` and `as_of` included. The AST guard is red on a planted second maker | 1 |
| U2 | A worker that is killed at each of eight points leaves: no look and a job that may run again; or a look and exactly one trial | 1 |
| U3 | A sealed trial: no number of it in any answer of the API, any file the site serves, any log. After the decision: all of them | 1, 5 |
| U4 | On 200 made-up campaigns the fast and the readable test agree; the same campaign gives the same p-value on Windows and Linux | 2 |
| U5 | The table "Measured for this plan" is made again by the code of PR 2 and lies within its margins | 2 |
| U9 | **The yardstick looks at nothing later:** changing any position or price from day t on changes no weight of the yardstick up to and including day t, and no result and no cost of it before day t. Made-up prices without any skill, drift 40 % a year, a strategy that follows the last 30 days and one that goes against them: at the line of 10 % between 6 and 15 % pass | 1 and 2 |
| U6 | Each of the conditions (a) to (f) just met and just missed, by hand; a candidate with one series that may not be traded on gets no grade | 3 |
| U10 | (1) A combination is refused with `combination-after-the-look`, at registering and again before its look: when a part is no candidate of the same campaign; when one of its strategies had a look in another campaign, also with another cutoff, period, share, amount of money or order of the coins; when that look came between registering and running. It passes when all are unseen. A fifth candidate and a pair beside three are refused. (2) A report refuses a combination whose parts are not in its campaign, also when its row was written by hand, and counts a try that was never run | 3 |
| U7 | Grade 2: a look one day early, a third look and a look at days before the lock are refused | 3 |
| U8 | One strategy gives the same answer alone and in a group of one; two strategies with the same series share the line | 3 |

Every row has at least one planted mistake that was seen red; the PR text names it.

## Risks

- **The market is one.** Two halves of one history of crypto are not two independent worlds. The report says how many separate episodes there were.
- **A test does not find leaks.** Step 5's canary does that, and it runs before every campaign.
- **Pressure to look again.** That is what D9, D11 and D13 are for. They cost comfort: a mistake in a description costs a look.
- **Little power.** With two years of days and three strategies an edge of 1.0 passes in fewer than half of the cases. That is no fault of the test; it is how little two years say. The page says it before the result.
- **The database cannot be repaired.** That is meant so. A fault in the code of the ledger is therefore the worst fault of this step: PR 1 is tried on a copy of the real file first.

## Outside questions (Gemini; the plan is final after them)

One prompt, eight questions; the three that can change this plan:

1. The best present form of the test D2 for few strategies with positions that last days to weeks, and what to do about blocks in years with few separate episodes.
2. Two looks at 12 and 24 months: which line keeps the total at 5 % or 8 %, and may the data of the first look count again in the second.
3. How "does not fall harder than it rises" is measured well with little data.

The prompt stands in `gemini-prompts-step6_31-12-26.md` in the owner's Documents.

## Way back

PR 1 is the only one with a file that stays: version 3 can be read by the code of version 2 only after the new tables are left alone, so the revert of PR 1 is a small PR that accepts version 3. Every other PR is a plain revert.

## Prerequisites

1. The owner's go for this plan, after the check (`Gate: PASS`).
2. Step 5 PR 6 merged. The server runs the site (wave 5).
3. The locked numbers of the three strategies come as their own plans, one page each, before anyone sees a result.

## Validate Contract

Round 1 on `3d97eaf0` (Antigravity, 31-12-26): the table was calculated again with other code and agrees; four high and two medium findings, all taken over (D5, D9, D10, D16, D18, D19, points 6 and 7, H2, H3, U1, U6).

Round 2 on `b1d4b59b` (Antigravity, 31-12-26): all six repaired; CONDITIONAL only for the outside answer.

Round 3 on `37c03bb9` (Gemini, 01-01-27, the first by this reviewer): four high, three medium and one low finding. All taken over: D1, D2, D5 (c) and (d), D20, D21, U9, point 8, H18 and the words of the new section. The start day of the five-day blocks and the line for 12 months were calculated again (3,000 runs each).

Round 4 on `abbdcc1c` (Gemini, 01-01-27): seven of eight solved; D21 was against D9, point 6 and U3. The account of all strategies is now left to Step 9 altogether.

Round 5 on `d35a3e63` (Gemini, 01-01-27): what the code refuses was not said exactly. D21 and U10 now name the kind and the fields, and U10 stands at PR 1 and PR 3.

Gate: (waits for round 6)

**Change of 02-01-27 (D2 and D5 read with D21; points 6 and 16b; U10):** wished by the owner. Round 1 by agy on `6497fd7b`: three critical, two high, one medium, one low. The practice half (D22) is gone; D21 is written anew. Until PR 3 the code of PR 1 stays stricter: every combination gives `not-before-step-9`. **New in PR 1:** a `strategy_book` gives `prior-not-measured`, at registering and in `run.run`, until `spread_prior.json` is measured and frozen (30 days of contexts are in on 20-01-27). Gate of this change: open
