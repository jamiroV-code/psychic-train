---
name: step-V-direction-model-spec
description: "Step V SPEC of the big upgrade, combined from two reviewed specs revised after two outside reviews and approved by the owner on 23-12-26: second version of the Direction Model. Calculated readings beside the owner's confirmed readings, a 4-hour fast lane with the owner's own limits, a fixed and complete map to seven market states, one fair test of market timing on two kinds of strategy, a sizing and exit campaign judged at equal risk, an input screener that says when nothing can be known, early capture of option prices, and a new home instrument and editor."
date: 23-12-26
revision: r3.1 (replaces r3, r2, Step V r1 and Step D r1)
status: "FINAL. Approved by the owner on 23-12-26, all questions of section (q) answered A, all defaults confirmed. No PLAN and no build follow from it without the owner's explicit go."
baseline: main f6bd9a94; big upgrade set r7 (23-12-26)
source: "Direction Model Quant Upgrade Specs" (PDF, 31 pages), called "the research"; "Step D: Direction Model v2" (owner's second spec, PDF, 41 pages), called "Step D"; Step V r1 and r2, called "r1" and "r2"
keywords: direction model, calculated readings, confirmed readings, fast lane, 4h clock, state map, seven states, timing test, equal risk, input screener, prescreen, curated sources, option marks, downside volatility, trailing exit, pyramid, instrument, astrolabe, editor, D-52
---

# Step V: Direction Model, second version

## Summary

Two specs were written from the same research. Two reviewers, who did not know who wrote which, tried to break both, and r2 was the one spec that came out of it. A third, outside reviewer then tried to break r2.
r3 was the answer: the same frame, with a repair for every flaw that held up, and with two parts of the research back that r2 had made too small. r3.1 is r3 with three small patches from a last outside review and with the owner's answers. The next section shows how.

The research asks for five things: a faster clock, seven market states instead of 81 combinations, sizing that does not cut winners, an engine that suggests inputs,
and a home instrument that explains itself. All five needs are real. Today's model has no automatic readings at all: every input counts only after the owner confirms it by
hand (D-33, D-34), and one late or unconfirmed input empties its whole lane. So everything here rests on a second, clearly separate kind of reading.

**Did the spec lose quality, or lose touch with the research?** Quality: no, but r2 had faults, and some were serious. Touch with the research: partly yes.
- *Too small in r2, repaired here:* "which strategy in which state" was tested only on positions that already follow a lane. Now it is also tested on a momentum strategy that does not, and the research page gets a table of every tested strategy per state.
  US shares were gone altogether; now the page shows what shares did in each state, as a description. The dial has a second, richer drawing.
- *Still different from the research, on purpose:* no leverage of 3x to 4.5x, no strategy that switches by state without a passed test, no shares through a broker. The reasons are measured or are approved decisions, and each stands in section (k).
- *What the ideas for bigger winners really do:* in our tests they soften bad months by 9 to 29 % and raise good months by at most 4 %. They protect. They do not make winners bigger once risk is equal.

**What Step V builds**

| Part | In one sentence | Phase |
|---|---|---|
| Early capture | BTC and ETH option prices every 4 hours: almost the only useful series that is really lost when nobody stores it | V-0a |
| Data | Hourly Binance bars with buyer and seller flow, open interest in coins, five more FRED series | V-0 |
| Calculated readings | The same rules and the same code as today, applied automatically, stored apart, never mixed with what the owner confirmed | V-1 |
| Fast lane | A fifth lane on closed 4-hour bars, with the owner's own inputs and limits | V-1 |
| Instrument and editor | A dial that shows balance, boundaries and where every input stands between its own limits; an editor with a draft, a preview and a warning for double counting | V-2 |
| Reviewed inputs | A list of new inputs, each with a definition and a reason; the owner can confirm them like today's | V-1 |
| Input screener | Step 7's screener, extended per lane, which also says "this cannot be known from this much history" | V-3 |
| Seven states | One fixed, complete map. A description, with a table of strategies and of US shares per state once the tests are done | V-1, V-4 |
| Three campaigns | Market timing on two kinds of strategy (8 trials), sizing and exits (6 trials), daily against 4-hourly decisions (2 trials), all at 1.0x | V-4 |
| Use by the order program | Calculated readings beside confirmed ones on testnet and in the shadow. A brake only for a strategy with which it passed, and it may only lower exposure | V-5 |

**Two blocks.** The core (V-0a to V-2, 13 pull requests) gives the owner the readings, the fast lane, the new inputs, the instrument and the editor. The second block (V-3 to V-5, 7 pull requests) needs a second go, after about 60 days of live history.

**What it does not build:** 3x to 4.5x leverage, live altcoin trades, US shares through a broker, 15-minute decisions, an overall verdict on the home page. The Annex keeps the facts and the entry conditions for the first three.

**Nine findings that shape the design** (section (b), scripts in `evidence/`):

1. **The seven states are a language, not a better forecast.** In made-up markets that really trend, a brake built on the three faster lanes helps a position that is always long. But the states' own rule beats a plain sum of
   those lanes in only 1 to 7 % of runs and loses to it in 5 to 21 % (E19).
   **Whether a brake helps depends on the strategy (E26).** On positions that already follow a trend it adds little: the whole test passes in 3 to 11 % of runs for the order program's sleeves and in 2 to 7 % for the channel ensemble.
   On the long side of a momentum strategy it passes in 9 to 61 % when all coins move together, and in 4 to 7 % when each coin has its own trend. So the test asks three things in a row: do the lanes know anything, what is the simplest rule that uses it, and for which strategy does that rule help?
2. **Both first maps contradicted themselves.** With the research's map 13 single improvements of a lane give a *worse* state, with r1's map 8. The map here has none.
3. **r1's test of the sizing ideas was wrong.** It would have kept downside volatility and adding to winners in 33 to 94 % of runs with rising trends, only because they hold a larger position. At equal risk it is 0 to 7 % for BTC and ETH.
   What they do deliver is softer bad months. **r2's rule for that was too loose:** it kept downside volatility in 61 % and adding to winners in 43 % of runs on prices without any pattern, and still in 33 and 27 % when the element really cost 0.10 in Sharpe ratio (E25). The rule here lets a real cost of 0.10 through in at most 6 %.
4. **The approved order program holds little.** With BTC volatility at 50 % a year it holds at most 0.25 times the account, whatever a state says. Leverage tiers cannot come out of it, and a cap on the outer bounds changes almost nothing.
5. **Taking less risk is not free.** If the states carry no information, a typical brake table halves the return (14.8 % to 7.2 % a year in our example) and lowers the deepest fall from 22 to 15 %.
6. **Most data is not lost.** Binance's free archive holds years of flow, open interest, order-book depth and a volatility index. Really forward-only are option prices per strike and liquidations.
7. **The input screener would recommend noise.** For slow series 60 to 88 % of unrelated random inputs pass the usual test at horizons of 14 days and more.
8. **Shares against cash while crypto falls cannot be tested.** That state covered 1.7 years of share sessions since 2020, in 76 stretches. Only a gain of 32 % a year or more could be shown (E27). So the page describes it and no rule rests on it.
9. **A 15-minute clock changes state about 3,100 times a year,** a 4-hour clock about 180 times with the rule used here, about 100 of them visible at a daily decision.

---

## How this spec was made

### r2: one spec out of two

The writer of this spec also wrote r1. To keep that from deciding anything:

- Both specs got the same neutral names ("spec A" was Step D, "spec B" was r1), a coin toss set the reading order, and telltale names were changed. Two reviewers worked apart, with the same scoring sheet, and were told to break both.
- Fixed before the reviews came back: per part, the version **both** reviewers prefer wins, and the writer may not overrule it. Where they differ, a check in the code, the source or a test decides. If that does not settle it, the version the writer did **not** write wins, or the owner decides.
- Every serious flaw got a verdict: accepted and repaired, or refused with proof. The list is `review/verdicts_23-12-26.md` in the package, beside both full reports.

**Scores** (out of 100): reviewer 1 gave Step D 31 and r1 70; reviewer 2 gave Step D 30.5 and r1 58. Both said: build on r1. Both also found critical mistakes in r1; all of them held up and are repaired here.

| Part | Reviewer 1 | Reviewer 2 | Used here | Taken from the other spec |
|---|---|---|---|---|
| Decision text | r1 | r1 | r1, rewritten (it hid what it changes) | List of guards that are touched; conditions for a later leverage decision |
| Confirmed against calculated | r1, clearly | r1, clearly | r1 | |
| Clocks | r1 | r1, weakly | r1: 4 hours | A limit for late data per lane; 15-minute bars as data; one trial of 4-hourly decisions |
| Data capture | **Step D, narrowly** | r1 | Checked: most data is not lost (E11), so r1's sources, and Step D's "capture first" for what is | Inventory of sources, each with a reason |
| Transforms | r1 | r1 | r1 | Channel breakout, coin open interest, flush at −8 % |
| State map | r1 | r1 | r1, redrawn | Readable names, playbook per state as hypotheses |
| Statistics | r1 | r1, clearly | r1, with a test that can pass and fail | Lower bound per state as a shown figure; tail figures |
| Sizing and exits | r1 | r1 for safety, Step D for ambition | r1's campaign | **A real add on top of a full position; stop on the average price; stop raised before the add** |
| Leverage, altcoins, shares | r1 | r1 | r1: not now | Liquidation, funding and broker facts (Annex) |
| Input suggestions | r1 | r1, clearly | r1 | Candidates per lane inside the editor, mechanism per input |
| Source list | r1 | r1 | r1 | Column "why it could matter" |
| Editor | even, slightly r1 | r1 | r1's safety | Histogram with handles, live shares, search with families, preview on the dial, example sets |
| Home instrument | r1 | r1 for rules, Step D for craft | r1's rules | **Star pointers per input, limb, rings by weight of time, keyboard path, readout per input** |
| Order program | r1 | r1 | r1, repaired | Order of stop and add |
| Changes in other steps | r1 | r1 | r1, with sizes | |
| Files and schemas | r1 | r1 | r1 | A written payload per input for the dial |
| Gates | r1 | r1 | r1, rewritten: 17 gates, a planted mistake in each | Browser walk from input to saved version |
| Build order | r1 | r1 | r1 | Capture first |
| Owner questions | r1 | r1 | Fewer, only designed options | |

### r3: the third review

An outside reviewer got the whole package of r2 and named seven flaws (four critical, three serious), three places where r2 had drifted from the research, answers to the eight questions of section (r), and better versions of three owner questions. Same rule as before: every point is checked in the code, the approved set or with a test before it gets a verdict, and a refusal needs proof.
The list is `review/verdicts_review-3_23-12-26.md`, the report `review/review_3.md`.

| Point | Result of the check | What changed |
|---|---|---|
| F1 The rule "kept for its shape" passes on noise | **Right.** We find 61 and 43 % where the reviewer finds 62.5 and 30.5 % | New rule in (g), stated as "not evidence"; r2's omitted row is now in (b). The reviewer's own rule would let a really helpful element through in at most 14 %, so it is not used |
| F2 The order program and the worker may not open the new folder | **Right** | Rows travel over HTTP; the worker's output lies in the worker's own folder; (d), (m) |
| F3 The off-switch breaks `/api/direction` | **Right** | New sources do not hang on the switch; (d), (f) |
| F4 Four faults in the reference code for adds and stops | **Right, all four** | Repaired, each with a worked example; results of E17 hardly move |
| F5 Brake with missing data, deadband, restart | **Right, all three** | Repaired, tested with an outage of 100 hours and restarts |
| F6 Three guards nobody listed | Two right, one already covered | (d), (n) |
| F7 Four smaller faults | Two right, one right with another cause, one partly | `long_value`; business days; Binance outage; the screener's level |
| The states lost their strategies | **Partly right** | Two trials more in campaign T, a table per strategy and state in (e). The channel ensemble does follow the lanes already (E26) |
| US shares are gone | **Right that nothing was left; a test is impossible** | A description per state, no rule |
| The AI may not see the states | **Partly right** | One fixed building block after a passed test; dropped again in r3.1, see below |
| The dial is thin | **Right** | A second drawing with the same content, V-Q5 |

### r3.1: the last review, and the owner's answers

The reviewer checked r3 and passed it "with three patches". All seven repairs and all five refusals held up. Each patch was checked again before it went in. The list is `review/verdicts_review-4_23-12-26.md`, with every changed place.

| Patch | Result of the check | What changed |
|---|---|---|
| P1 The building block `timed(child)` leaks a result from days that Step 7 keeps sealed | **Right.** Campaign T's stage 2 ends at the freeze date; Step 7 seals the last 15 % of its days, "never recycled", so the two overlap | Dropped. Step 7's own `if_regime` stays |
| P2 The core reads new series that nobody can use, because the list of sources comes only in block 2 | **Right,** and two more places depended on it: "Add an input" of V-2 and gate V-G5 | The list and `direction_sources` move to V-1; 13 and 7 pull requests |
| P3 Name the exact payload for the order program; show uncertainty first in the table per state | **Right** | Payload and rules in (i); order of a cell in (e) |
| Tip: measure beforehand whether coins move together | **Right idea, wrong measure.** Daily returns cannot tell the two markets apart (52 to 55 %, where 50 % is a coin toss); 30-day moves can (66, 85 and 98 %) | One figure in (g), test E29 |

---

## How to read this spec

- **Confirmed reading:** what the owner accepted by hand. **Calculated reading:** what the saved rules give, without a hand. The two words never replace each other.
- **Lane:** `cycle`, `htf`, `mtf`, `ltf` as on `main`, plus the new `fast`. **Perp** stays what it is: a separate hand-over of owner-approved models (D-33).
- **State:** RG0 to RG7 of section (e). The research calls them R1 to R7; Step R already has phases R1 to R5.
- **Brake:** a factor from 0 to 1 on the size the order program has already worked out. A brake can never add.
- **Equal risk:** two books are compared after both are scaled to the same volatility. Then a larger position is not a merit.
- Phases are V-0a to V-5, gates `V-G…`, owner questions `V-Q…`, tests `E…` (script in `evidence/scripts/`, output in `evidence/results/`).
- `[PLAN VERIFY]` is a check the PLAN runs itself. It is never a question for the owner.

## Source hierarchy and conflicts resolved

Higher wins: (1) code on `main` f6bd9a94; (2) `decisions.md`, `north-star.md`, the guards; (3) the approved r7 set; (4) provider documentation read on 22 and 23-12-26; (5) our tests; (6) the research and Step D.

| The research or Step D says | Higher source | Used here |
|---|---|---|
| "HOM-02" is a 360° wrap error of the compass | Step Q: HOM-02 is "API server unreachable" while the server is fine. The dial has three angles, −135°, −90° and −45°, and cannot wrap | No wrap fix. The real home findings (HOM-01, 03 to 06) are honoured |
| New package `api/analytics/direction/` | `api/analytics/direction.py` is a module. A folder with that name hides it and breaks every import (both reviewers reproduced it) | `api/analytics/direction_state/` |
| Decision number D-51 | D-51 was approved on 23-12-26. Its rule 7 forbids a higher capital limit until the tests of `api/execution/` are measured | D-52, and rule 7 stays |
| A `perp` lane in the model | `LANES` has four lanes. Perp is a list of owner-approved models, BTC only, daily, long-only. "Perp never rewrites them" (D-34) | A separate calculated lane `fast`. The Perp hand-over is unchanged |
| States every 15 minutes in `history.sqlite3` | The store refuses any schema but version 1, checks its whole hash chain on every read and stops at 100,000 events. The research worker may not open it | Private files beside it, section (d). `direction_store.py` is not touched |
| `promotions.jsonl` binds strategies to states | No such file. Step 8 keeps dossiers in `experiments.sqlite3`, Step 9 has signed rule sets | A brake per sleeve in the signed rule set, section (i) |
| Bullish and bearish are banned on `/` | `DirectionWorkbench.tsx` and `DirectionDial.tsx` have an approved allowance (D-34) | The instrument stays in those two files and keeps the owner's words |
| A needle with an overall consensus, "4/4", a seal when all agree | D-2 forbids signal agreement on monitoring pages; D-34: "horizons do not rewrite each other" | The needle shows the one lane the reader selected |
| A guard bans scikit-learn | `test_tooling_isolation.py` bans scrapling, playwright, patchright and rea-agents. Step 6 O2 is the rule without a guard | An import test on the new packages (V-G2) |
| Romano-Wolf test in Step 6 | Step 6 leaves it out on purpose (non-goal C5) | Holm's correction, section (g) |
| `scheduleCancel` dead-man's switch | The installed nautilus_trader 1.231.0 has no binding for it (Step 10) | Not used |
| `jumpmodels` package as stabiliser | Needs scikit-learn and matplotlib | "The lower of the last two answers", section (e) |
| 3.0x to 4.5x, top-25 altcoins, a broker | D-42: Hyperliquid, BTC and ETH, long-only, 1.0x, $2,000 | Annex |

---

## (a) Facts

### On `main` and in the approved set

| # | Fact | Where | Consequence |
|---|---|---|---|
| F1 | `evaluate(state, catalogue, now)` turns confirmed readings into lane balances. A lane with any contributing input that is not `confirmed` has no reading | `api/analytics/direction.py` | Reused as it is, for both kinds of reading |
| F2 | A suggestion is −1, 0 or +1 from `lower` and `upper`. It is never accepted automatically. An input may have no limits | same, `_suggest`; `SuggestionRule` may be `null` | An input without limits cannot be calculated. The page says which one |
| F3 | The editor adds a new input **without** limits and without a weight | `DirectionConfigEditor.tsx`, row "Add source input" | Most saved models cannot be calculated on day one. That must be visible, not silent |
| F4 | Daily sources feed only LTF, weekly only MTF, monthly, quarterly and yearly only Cycle and HTF. They go stale after 3, 10, 40, 110 and 380 days | `direction_sources.PERIODS` | A confirmed LTF lane empties within days. And MTF and LTF hold no quarterly or yearly input, which matters for the test in (g) |
| F5 | The catalogue has 26 sources: 20 on BTC, ETH/BTC, 4 liquidity, 1 bottom evidence. Only the present value, no perp data | `build_catalogue` | New sources need a reviewed definition |
| F6 | `baseline` is a lane's own balance and exists also when Cycle is unresolved; `balance` adds the Cycle influence | `evaluate` | The state map uses `baseline`, so Cycle counts once |
| F7 | At most 32 inputs; a source counts once per lane; the config accepts exactly four lanes | `api/models/direction.py` | The fast lane's settings are stored separately |
| F8 | The direction history refuses to live in the checkout or in the market cache | `direction_store.database_path` | Calculated readings follow private rules too, so they get the same protection |
| F9 | `/api/direction` has no response model; the dial is a React drawing of about 60 lines | routers, `DirectionDial.tsx` | The new endpoints get models; no new island is needed |
| F10 | The Hyperliquid archive keeps 1h, 4h and 1d bars, hourly funding and hourly context (open interest in USD, impact spread, mark, oracle, **predicted funding**) since 21-12-26 | `hl_archive.py`, MF-1a | Enough for a 4h lane from now on. Predicted funding and a cost measure of the book are already kept |
| F11 | Step 6 marks a campaign Low-N when `signal_lane` is `cycle`, or when two trials differ in a field that touches a yearly or quarterly input or Cycle's influence. Such a campaign "can never clear" | Step 6 | A test of all seven states can never pass. A test of M, S and P can |
| F12 | Step 5 has two kinds of backtest, one direction instrument or a basket, with fixed exposure. There is no volatility target, no stop and no add | Step 5 `BacktestSpec` | The campaigns of (g) need their own kind |
| F13 | Step 9 moves half of the gap a day, up **and** down. Only a breach of the Cycle bounds or a Tier 1 alarm goes in one step. Net exposure may reach 1.5 and gross 2.0; only Step 11 fixes 1.0x for real money | Step 9 "Clamp", "Partial adjustment"; Step 11 | r1 said the opposite twice. A lower brake gets its own one-step rule, section (i) |
| F14 | Step 11 already has a meta-labeller: `meta_label.py`, a factor from 0 to 1, from 100 closed trades on | Step 11 | Nothing to build for it here |
| F15 | Every write to the lake passes `audit_batch` with a class per series | Step R (b) | Every new series names its class, section (c) |

### Outside, read on 22 and 23-12-26

| # | Fact | Consequence |
|---|---|---|
| X1 | Hyperliquid: funding cap 0.5 % per hour; maintenance margin is half the initial margin at the tier's maximum leverage; BTC 40x, ETH 25x, SOL 20x; backstop below 2/3 of maintenance margin | The research's liquidation numbers are right. Step 5 has them already |
| X2 | Hyperliquid has **no public stream of liquidations**; they come per user address only | Liquidations can only come from other venues |
| X3 | Binance's stream sends only the largest liquidation per symbol per second; Bybit's sends all, every 500 ms | A sum of the two is not a total. Never call it one |
| X4 | Binance's free archive (all downloaded and read, E11): hourly bars with buyer volume; `metrics` with open interest in coins every 5 minutes, BTC from 01-09-2020, ETH and SOL from 01-12-2021; premium index per hour from 24-12-2019; order-book depth at fixed distances every 30 seconds from 01-01-2023; volatility index `BVOLIndex` for BTC and ETH from 20-06-2023. All a day late. Coins that were delisted stay in it (LUNA to 05-2022, SRM and BTS to 05-2024) | Years of flow, open interest, basis, depth and implied volatility without a socket. It also answers an open check of MF 3.4 |
| X5 | The same archive has liquidations only for coin-margined contracts and only from 25-06-2023 to 14-10-2024, and per-strike hourly option marks (`EOHSummary`: mark, Greeks, best bid and ask) for BTC and ETH only from 18-05 to 23-10-2023 (147 daily files each; 5,734 rows on 18-05-2023). After that date per-strike marks exist only if somebody stores them | Option prices and liquidations are the two things that exist only if somebody stores them now. The 2023 files may be downloaded as a labelled short sample, never as the 12-month test |
| X6 | Binance options: `GET /eapi/v1/mark`, public, no key, free, weight 5, `symbol` optional. Fields: `markPrice`, `bidIV` and `askIV` (implied volatility, **not** cash bid and ask), `markIV`, `delta`, `gamma`, `theta`, `vega`, `highPriceLimit`, `lowPriceLimit` (price bounds), `riskFreeInterest`. Present values only. Cash quotes are on `/eapi/v1/ticker` and are not stored. **Probe from the PC, 25-12-26:** HTTP 200 from Belgium; one call returned all 1,704 contracts (BTC 498 and ETH 392 with at most 100 days to run); used weight 6 of 400 a minute (`exchangeInfo` `rateLimits`) | Enough for option skew (25-delta, from `delta` and `markIV`), every 4 hours, without a key and at no cost |
| X7 | Deribit's membership terms: market data for personal use only (2.10), no "systematic or automated data collection" (27.1(i)) | Not used without Deribit's written yes. The research and Step D both planned to |
| X8 | FRED: the ICE high-yield spread (`BAMLH0A0HYM2`) shows only three years since April 2026. `BAA10Y` is daily since 1986. VIX and the 3-month index (`VIXCLS`, `VXVCLS`) are both there | `BAA10Y` for long tests; no new CBOE feed |
| X9 | Statistical jump model (arXiv 2402.05272): three stock indices, about two weeks of delay in noticing a change, no crypto test | Interesting, slow, unproven here |
| X10 | Open-interest study by MarketTrace: about 90 tests; the authors call the flush result "a lean, not a rule" | The research quotes p = 0.045 as "statistically significant" and leaves that sentence out |
| X11 | Downside against total volatility (Wang and Yan): better in most of 103 stock factors before costs; the advantage shrinks or disappears after costs. Barroso and Detzel: after costs, volatility management outside the market factor gives nothing | Worth one trial, no assumption |
| X12 | Channel ensemble (Zarattini, Pagani, Barbon 2025): the abstract reports a Sharpe ratio above 1.5 net of fees on the 20 most liquid coins. The rules themselves are not on the pages we could read | Our definition is written out in (g); the PLAN compares it with the paper |

---

## (b) What our tests show

Public Binance data, 17-08-2017 (daily) and 01-09-2020 (15m, 1h) to 30-11-2026. **We computed no return of any strategy on real prices.** Two checks did look at what the price did afterwards: rallies and falls after
a 20-day breakout (E4, E8) and moves after an open-interest flush (E6). Both count as prior looks (section (g)). E17 to E20, E23, E25, E26 and E29 use made-up prices, drawn from real days with random signs; E27 uses made-up returns of shares.

### The states

**Do seven states help at all? (E2)** Four made-up worlds, 300 trials each, six strategies to choose from. Mean Sharpe ratio out of sample, and how often it was below zero:

| Rule for choosing a strategy | Edges follow the 7 states | Edges follow the plain lane sum | Edges follow other groups | No effect of any state |
|---|---|---|---|---|
| Best per raw combination (81) | 0.29, 35 % | 0.35, 33 % | 0.27, 40 % | 0.23, 37 % |
| Best per state (7) | 0.80, 18 % | 0.52, 26 % | 0.37, 31 % | 0.71, 25 % |
| 7, with the research's fixed shrinkage | **0.82**, 18 % | 0.46, 28 % | **0.42**, 29 % | 0.90, 20 % |
| 7, shrinkage estimated from the data | 0.56, 16 % | 0.30, 15 % | 0.32, 18 % | 1.05, 12 % |
| Three groups by the sum of the lanes | 0.43, 33 % | **0.99**, 17 % | 0.31, 34 % | 0.93, 15 % |
| One strategy, no state at all | 0.50, 27 % | 0.23, 40 % | 0.39, 31 % | **1.11**, 11 % |

- The research is right about the danger: one strategy per raw combination looks brilliant in sample (6.8 to 7.0) and fails outside it in every world.
- Its own proposal, seven states with fixed shrinkage, wins clearly in one world of four, the one its simulation assumed. Without any state effect it scores 0.90 against 1.11: a cost, but a smaller one than r1's summary said (r1 quoted 0.71, the version without shrinkage).
- "Shrinkage estimated from the data" often chooses nothing at all (the median result is 0.00 in two worlds). Its low share of negative runs is partly just that.

**The states of this spec on real prices (E12, E13).** The lanes here are plain price stand-ins, not the owner's configuration. Map and rule are exactly those of section (e):

| BTC, 2020-09 to 2026-11 | Everything up | Uptrend moving | Uptrend pausing | No long direction, faster lanes up | Mixed | Rise in a downtrend | Falling |
|---|---|---|---|---|---|---|---|
| Share of the time | 6 % | 11 % | 30 % | 5 % | 18 % | 4 % | 26 % |

- 178 changes a year on the 4-hour clock, 97 as seen once a day. ETH: 172 and 95. If the state had to repeat three times instead of two: 151 and 90.
- The two best states together: 93 days in 2021, **none in 2022**, 101 in 2024, 3 in 2026. A strategy that waits for them is out of work for years.
- The long direction was up in only 29 separate stretches in six years. Days are many, independent episodes are few.
- BTC's state equals ETH's own state 60 % of the time and says the opposite 10 % of the time.
- With the map and clocks of the research, a 15-minute clock gave 3,145 changes a year, hourly 806, 4-hourly 225, daily 67 (E3).

**Can a test of market timing pass? (E19)** 4.7 years of made-up prices, a book that is always long at the volatility target, with and without a brake from the three faster lanes. "Passes" is the rule of section (g). The 20 coins are filled a day later, as MF does on daily bars:

| How strongly prices trend (Sharpe ratio of a plain trend book on 2 and on 20 coins) | 2 coins: any brake passes | 20 coins: any brake passes | States' rule better than the plain sum | Worse than the plain sum |
|---|---|---|---|---|
| Not at all | 2 % | 1 % | 5 and 9 % | 4 and 2 % |
| Weak (0.30 and 0.36) | 16 % | 28 % | 4 and 5 % | 5 and 8 % |
| Middle (0.67 and 0.85) | 45 % | 67 % | 6 and 5 % | 9 and 12 % |
| Strong (1.09 and 1.40) | 73 % | 94 % | 7 and 1 % | 8 and 21 % |

So the test must run on about 20 coins, and it is about *timing*, not about the seven names.

**For which strategy does such a brake help? (E23, E26)** Twenty coins, 4.7 years, 300 runs per row. "Passes" is the whole path of campaign T: the lanes know something, the simplest rule is chosen, and that rule helps this strategy after correction for two strategies.

| Made-up market | Lanes know something | Sleeves of the order program | Channel ensemble | Long side of momentum |
|---|---|---|---|---|
| No trends | 2 % | 1 % | 0 % | 0 % |
| All coins trend together: weak, middle, strong | 19, 59, 90 % | 5, 11, 8 % | 4, 7, 5 % | **9, 36, 61 %** |
| Half of each trend is the coin's own: weak, middle, strong | 16, 57, 99 % | 3, 9, 10 % | 2, 5, 4 % | 4, 6, 7 % |

- The sleeves and the channel ensemble are long only while a trend holds. A brake mostly repeats what they know: it moves their Sharpe ratio by −0.07 to +0.16, that of an always-long book by +0.18 to +1.49.
- Momentum buys the strongest of twenty coins and is always invested. When the whole market falls, it falls too, so there the lanes have something to say (+0.16 to +1.08). When coins go their own way, the choice of coins already does the work (−0.01 to +0.22).
- Which of the two markets is real can be guessed beforehand from how coins move together, but only over longer moves (E29). One number per market: the share of the common factor in the moves of 20 coins.

| Trend strength | Daily returns: common, own | How often it picks the right one of two markets | Sums over 30 days: common, own | How often right |
|---|---|---|---|---|
| Weak | 0.44, 0.44 | 52 % | 0.47, 0.44 | 66 % |
| Middle | 0.44, 0.44 | 53 % | 0.52, 0.42 | 85 % |
| Strong | 0.44, 0.44 | 55 % | 0.59, 0.41 | 98 % |

  Day by day all coins jump together in both markets; the noise hides the trend. Over a month the trend shows.

**What does a brake cost? (E18)** Example table 1, 1, 0.75, 0.5, 0.5, 0.25, 0 from the best to the worst state, on an always-long strategy:

| If the states … | Sharpe ratio | Return a year | Typical deepest fall |
|---|---|---|---|
| carry no information | 0.99 to 0.78 | 14.8 % to 7.2 % | 22 % to 15 % |
| really help | 0.49 to 0.91 | 7.4 % to 8.5 % | 34 % to 14 % |
| mislead | 0.90 to 0.14 | 13.5 % to 1.3 % | 26 % to 23 % |

### Screening inputs (E5, E9)

| Horizon (half-life of the input) | Unrelated inputs that pass a plain test at 5 % | With a circular-shift test | 95 % of unrelated inputs stay below: rank correlation | Mutual information (nats) |
|---|---|---|---|---|
| 1 day (1) | 2 % | 3 % | 0.04 | 0.01 |
| 3 days (3) | 22 % | 8 % | 0.09 | 0.01 |
| 14 days (14) | 60 % | 6 % | 0.17 | 0.09 |
| 30 days (30) | 74 % | 5 % | 0.26 | 0.18 |
| 90 days (60) | 88 % | 13 % | 0.41 | 0.46 |

- With four years and 80 % power one can detect a rank correlation of 0.07 at 1 day, 0.20 at 7 days, 0.41 at 30 days and 0.77 at 90 days. Real inputs rarely reach 0.10. **Statistics cannot choose inputs for the Cycle and HTF lanes.**
- Many tests need one correction. With 50 inputs, two horizons and 200 shifts, the usual one (Benjamini-Hochberg) can never name anything, because no p-value can fall below 0.005. Comparing the largest statistic of the whole run with its value under the shifts
  names something by accident in 11 % of runs and finds a real link of 0.10 in 38 % and of 0.15 in 88 %.
- **The level decides, not the number of shifts (E28).** Zone 1 allows only 757 different shifts, so 1,000 do not exist. With all 757 at the 10 % level the run still names something by accident in 11 %. At the 5 % level it is 5 %, at the price of finding a link of 0.10 in 32 % instead of 38 % and of 0.15 in 84 % instead of 88 %. This spec uses 5 %.

### Sizing, exits and leverage (E4, E8, E10, E15, E16, E17)

**At equal risk the ideas do not raise the return, they soften bad months (E17).** 300 runs of 4.7 years, BTC and ETH, three worlds with rising trends:

| Element | Average size against the base | Difference in Sharpe ratio at equal risk | Kept by r1's rule | Kept by "better at equal risk" | Worst tenth of 30-day windows | "Not worse than −0.25" can be shown |
|---|---|---|---|---|---|---|
| Downside volatility | 1.23 to 1.30 | −0.01 to +0.05 | 33 to 94 % | 0 to 7 % | better in 100 % of runs | 80 to 87 % |
| Trailing exit | 1.00 to 1.12 | −0.06 to −0.02 | 4 to 6 % | 1 to 2 % | better in 46 to 70 % | 26 to 37 % |
| Adding to a winner | 1.22 to 1.34 | −0.02 to +0.03 | 33 to 92 % | 1 to 4 % | better in 91 to 94 % | 83 to 98 % |


**Without any pattern in the prices (r2 left this row out):** downside volatility is better in the worst tenth of windows in 98 % of runs, adding to a winner in 93 %, the trailing exit in 30 %. So softer bad months follow from the rules themselves. They are a property, not a discovery, and no evidence of an edge.

**Which rule for "kept for its shape" is fair? (E25)** 600 runs per world over both stages, 1,701 and 843 days:

| Rule | Passes: downside volatility | Adding to a winner | Trailing exit | Passes although it really costs 0.10 | 0.15 |
|---|---|---|---|---|---|
| r2: not worse than −0.25 | 61 to 82 % | 43 to 75 % | 1 to 12 % | up to 57 % | up to 32 % |
| Reviewer 3: not worse than −0.05, never below 0, good months at least equal | 3 to 14 % | 1 to 9 % | 0 to 1 % | 0 % | 0 % |
| **Here: section (g)** | 28 to 52 % | 26 to 61 % | 2 to 9 % | at most 6 % | at most 2 % |

What the elements do at equal risk, from "no pattern" to "rising ever faster":

| Element | True difference in Sharpe ratio | Loss in the worst tenth of windows | Gain in the best tenth |
|---|---|---|---|
| Downside volatility | −0.01 to +0.06 | 15 to 29 % smaller | −1 to +4 % |
| Adding to a winner | −0.01 to +0.02 | 9 to 13 % smaller | −4 to +2 % |
| Trailing exit | −0.06 to +0.03 | 13 % larger to 22 % smaller | −1 to +5 % |

The standard error of the difference over both stages is 0.05 to 0.09 for the first two and 0.15 to 0.18 for the trailing exit. A cost below about 0.10 cannot be seen in this much history, whatever the rule.

Notes:
- Downside volatility counts only falls. For a symmetric series it is 1/√2 of ordinary volatility, so exchanging the two at the same target quietly raises exposure 1.4 times (on BTC the median is 1.48, the highest 6.30). With the √2 the average size is within 2 to 8 % for a book that is always long (E10).
  While a trend rule is long, falls are rarer, so it still holds 21 to 30 % more. That is why both must be compared at equal risk.
- A second entry with one stop at entry plus 0.5 % is not "funded by profits". A failed breakout costs 1.2 % of the base position at BTC's hourly range, 9.6 % at its daily range and 24.6 % at an altcoin's (in units of the first position; about 20 % of the money in the trade).
  With the stop on the **average** price plus costs, a fill at the stop loses exactly nothing for a fixed number of coins (E16). In the daily book, which goes back to its target weight every day, such trades end at +0.4 to +1.6 % of the base position. A gap through the stop still loses.
- **What the approved order program would hold (E15),** all three sleeves long, Cycle positive: 0.41 times the account at 30 % volatility, 0.25 at 50 %, 0.15 at 80 %. With three years of proof and an expected return of 20 % a year it is 0.24, 0.09 and 0.03.
- Falls within 30 days that liquidate an isolated long without a stop, all start days (days with a 20-day high in brackets): BTC 7 % (3 %) at 3x and 20 % (15 %) at 4.5x; ETH 16 % (13 %) and 31 % (26 %); SOL 25 % (23 %) and 45 % (38 %).
  The research reaches 4.5x only after a stop has moved up, so this is a warning about the size, not a test of its plan.
- After a 20-day breakout, a rise of 40 % within 30 days followed in 16 % (BTC), 25 % (ETH) and 32 % (SOL) of cases. The research's 35 % is for breakouts with all lanes positive, which is a narrower case. We did not count that one, because it would look at the result of the states.

**What can a test of the decision clock show? (E20)** Deciding every 4 hours instead of once a day costs about 0.6 % of the account a year more in fees with the states' own rule, 0.8 % with the plain sum. Between two books that differ only in the clock, chance alone moves the Sharpe ratio by 0.11 and 0.18.
So a true gain after costs of 0.26 and 0.45 can be shown in 80 % of cases.

### Shares while crypto falls, and the calendar of FRED (E27)

- State RG6 covered 427 share sessions since September 2020 (1.7 years) in 76 separate stretches. Against cash, only a gain of 32 % a year for the S&P 500 or 42 % for the Nasdaq-100 could be shown with 80 % power. A true gain of 7 % a year is found in 13 and 11 % of cases, hardly more than the 5 % of pure chance.
- FRED's daily series appear one business day late. At 00:40 UTC the newest value is 2 to 5 days old, never older, and on 31 % of all days older than the 3 days that today's rule for daily sources allows. Without its own calendar rule such a source would be "late" every weekend and Monday.

### Open interest (E6)

- **Confirmed:** open interest in USD follows the price (correlation over 24 hours 0.67 BTC, 0.74 ETH, 0.65 SOL); in coins hardly (0.19, 0.23, −0.05). Always use coins.
- **Confirmed for BTC, not for ETH:** 10 points more coin open interest goes with a 14 % wider range over the next 24 hours, after allowing for the current range (t = 4.9). SOL 5 % (t = 2.1), ETH 3 % (t = 0.8).
- **Weak:** after a fall of 8 % or more within 24 hours, 57 % of 72-hour windows ended higher, against 51 % of all windows. Counted once per event over the three coins the difference is not significant (p = 0.058), before any correction for the 27 combinations the source tried.

### Colours (E7, E21)

- The research's contrast numbers are right to two decimals. But its amber for "negative" and its red for "late" are the same colour for a reader with deuteranopia (OKLab distance 1.3), and it gives both a diagonal hatch.
- With the site's own inks positive and negative stay far apart (at least 17.7). Four pairs fall below 12 in at least one case: negative and late, negative and neutral, neutral and late, and late and ink (Dusk). Those four must differ in form **and** in words.

---

## (c) Data (V-0a, V-0)

### What is really lost by waiting

| Data | Can it be fetched later? | Decision |
|---|---|---|
| Prices, flow, open interest, basis, order-book depth, volatility index | Yes, from Binance's free archive, back to 2019 to 2023 (X4) | No hurry; fetched in V-0 or when a test needs it |
| Hyperliquid 1h, 4h, 1d bars, funding, hourly context with predicted funding | Already kept since 21-12-26 (F10) | Nothing to do |
| Hyperliquid 15-minute bars | Only 52 days back | Joins MF-1b; Binance's 15-minute history replaces it in tests |
| **Option prices per strike (skew)** | **No** | **Captured first, V-0a** |
| **Liquidations** | **No**, and only through a socket that never sleeps | After the laptop cutover (row 8 of the build order), with its own yes. Until then the flush of open interest stands in |

### V-0a Early capture of option prices

The smallest piece of this step. It may start before everything else, because it needs no lake and no laptop.

- Dataset `direction_option_marks`, one adapter `api/data/binance_option_marks_adapter.py`, on the PC, every 4 hours at :10. One call `GET /eapi/v1/mark` plus one `GET /eapi/v1/exchangeInfo` for the expiry dates (weight 6 together). BTC and ETH contracts with at most 100 days to run are kept, each with its fields as they come.
- **Zero cost, no key:** both addresses are public and free; no account, no paid plan, no API key. A source that starts to ask for a key or payment is a stop, not a workaround.
- **Capture without gaps:** a missed slot cannot be fetched later, so a failed slot is tried again at :25 and :40 of the same hour, then counted as lost (one `unavailable` row with its reason, an alert). On HTTP 429 the slot stops at once and waits for the next one; never retry into a 418 ban. HTTP 451 (blocked region) stops the capture and alerts. The freshness page shows the last slot and the lost slots of the last 7 days.
- Written like MF-1a: `<DataRoot>/archive/direction_option_marks/YYYY/YYYY-MM-DD/HH.jsonl.gz` with its sha256, write-once. Estimated 30 to 60 MB a year; the first week measures it and the limit is 150 MB.
- **It serves one hypothesis, H-V-SKEW:** when puts become dearer against calls (25-delta, 7 to 30 days), the range of the next 24 to 72 hours grows. Not tested before 12 months of capture. If the first test finds nothing, the capture stops.
- Probe from the PC done 25-12-26 (X6). **Terms line, approved by the owner 25-12-26:** Binance API Market Data Terms version 1.0 (04-12-2026), clauses 1.4, 3.1, 3.3, 4.1, 4.2, 4.3, 6.1 and 7.1, and the Prohibited Use Policy (05-01-2026) section I. Scope: one person's private, non-production research store on the owner's machine. **Not a live order input:** no order, no V-5 rule and no Step 11 decision may read this store unless data.licensing@binance.com says yes in writing (clause 6.1).
- Not Deribit: its terms forbid automated collection (X7).

### V-0 Datasets

Built with Step 1 addendum A3 and MF-1b, same writer, same rules (W1 to W6).

| Series | Source | Since | Class (Step 1) | Class (Step R) | Use |
|---|---|---|---|---|---|
| `ohlcv:binance-usdm-hourly:{BTC,ETH,SOL}USDT:1h:{open,high,low,close,volume,taker_buy_volume}` | New `lake_xv_binance_hourly`: archive for the past, REST klines forward, every 4 hours at :05 | 2020-01 | `raw_exchange` | prices `price_level`, volumes `flow_volume` | Fast lane, clock trial |
| `perp:binance-usdm-metrics:{BTC,ETH,SOL}USDT:1h:open_interest_coin` | Same dataset; archive `metrics`, REST `openInterestHist` forward (30 days deep) | BTC 2020-09, ETH and SOL 2021-12 | `raw_exchange` | `flow_volume` | Range and flush |
| `perp:binance-usdm-metrics:{BTC,ETH}USDT:1h:premium_index` | Same dataset | 2019-12 | `raw_exchange` | `rate_bounded` | Basis, watched only |
| `ohlcv:binance-usdm:<SYM>:1d:{volume,taker_buy_volume}` | MF's `lake_xv_binance_usdm`, two more fields of a file it already reads | 2020-01 | `raw_exchange` | `flow_volume` | Timing test on 20 coins |
| `ohlcv:hyperliquid-perp-all:{BTC,ETH,SOL}:15m:*` | `lake_hl_perp_bars`, one more interval for three names | 52 days back from the first run | `raw_exchange` | as its other bars | Research only |
| `macro:fred:{VIXCLS,VXVCLS,BAA10Y,T10Y2Y,DGS10}:-:value` | `lake_fred_alfred`, five more ids | 1986 to 2007 | `bitemporal_alfred` | `rate_bounded` | Slow lanes, research |
| `macro:fred:{SP500,NASDAQ100,DTB3}:-:value` | same, with V-4 | SP500: ten years only, from 2016-12; the others longer | same | `price_level`, `DTB3` `rate_bounded` | Only the table per state in (e). Price indices without dividends |
| `macro:fred:BAMLH0A0HYM2:-:value` | same | 26-12-2023 | same | `rate_bounded` | Kept from now on, badge `short-history`; never in a test that starts before 2024 |

Rules:
1. No change to the series grammar: every id fits today's pattern. 4-hour bars are added up from four complete hours when read; if one hour is missing there is no bar.
2. **When was a value known?** Archive rows before the first live row use `exchange_close` (known 60 seconds after the bar's end), later rows their real arrival time. FRED uses its vintages, and all its business-day series follow the rule of Step 7's calendar class `release_business_daily`: the newest value is carried for at most 5 days. This is Step 1's rule; a source without either has no past and says so (section (d), table of pasts).
3. The archive and the REST answers must agree on an overlap of at least 20 days before the dataset goes live. A difference above 0.1 % stops the run (`venue-mismatch`). The archive's `.CHECKSUM` is checked. A missing day stays a gap.
4. Open interest of an hour is the last 5-minute value at or before its end and not older than 15 minutes, else null. In coins, never in dollars.
5. **Later, each with its own yes and a hypothesis:** order-book depth (archive since 2023, about 0.55 MB a day per coin; read file by file, only 4-hourly averages kept), the volatility index `BVOLIndex` (archive since 2023), liquidation streams. Nothing is stored without a use.
6. Copyright: FRED marks VIX, VXVCLS, BAA10Y, the ICE series and both share indices as copyrighted. They stay on the owner's machine (D-1), out of the repository and every package.

7. **Flow comes from Binance, trades happen on Hyperliquid.** That dependency is named wherever it is used, section (i). A missing Binance bar gives a missing lane, never an old one.

Size: about 20 MB for the past and 5 MB a year in the lake. The jobs stream one file at a time, 150 MB of memory at most, same gate as MF.

---

## (d) Calculated readings (V-1)

### Principle

One model, two kinds of reading. The confirmed kind is unchanged: same file, same endpoints, same buttons. The calculated kind answers "what do the saved rules say right now, if nobody touches anything?" The backtest of Step 5 already does this in the worker.
Step V makes it one function and runs it live.

### Package `api/analytics/direction_state/`

| Module | Content |
|---|---|
| `accept.py` | `accept(config, catalogue, t)`: takes every suggestion that exists at `t` and calls `direction.evaluate`. **The only implementation, for live, replay, preview and Step 5** |
| `fast.py` | Fast sources and the fast lane |
| `state.py` | Long, medium, short and fast values, the state now, the state that counts |
| `state_map_v2.json` | All 81 combinations, one state each; its sha256 is pinned in a test |
| `profile.py` | `DirectionProfile` |

It imports `api.analytics.direction`, `api.models.direction` and pandas. It opens no store and never calls `direction.mutate`. Files are written and read by one new module, `api/data/direction_computed_store.py`. It gets its folder from `cache.cache_root()` and `cache._validate_external_root` and writes through `cache._atomic_*`,
because the guards refuse a path counted from `__file__`, a raw `os.replace` and a raw `.to_parquet` in new files.

**`accept` has no memory.** r1 passed the previous state along, and nothing said where that state lived after a restart. It is not needed: in 24,000 evaluations of random models with late and missing data, reading, balance and baseline were identical with and without memory (E14).
Only the word for an empty lane differed ("stale" against "insufficient"). So the calculated side sets its own word from the inputs themselves:

| Word on the page | Code | When |
|---|---|---|
| calculated | 0 | All contributing inputs gave a reading |
| needs limits | 1 | A contributing input has no limits. The page names it |
| late | 2 | A source is older than its limit |
| no data | 3 | A source is missing |
| open | 4 | Cycle lies between its boundaries, or the lane uses Cycle's influence while Cycle is open. That is an answer, not a fault |
| not set up | 5 | The lane has no contributing inputs |

If several apply, the first in the order 5, 1, 3, 2, 4 is shown and `blocked_by` names every input that is in the way.

### Profile

```
DirectionProfile {
  schema: 1
  config: DirectionConfig            # the owner's saved config, copied; or a research config
  config_version: digest             # equals the live config_version for the profile "live"
  fast: FastSettings | null          # null: the fast lane is not set up
  long_rule: "both" | "no_objection" # section (e)
  state_map: "v2"
}
profile_id = first 12 hex of sha256(canonical(profile))
```

The profile `live` follows the owner's saved model: a new version makes a new profile. Research profiles are made by worker jobs only. A profile is written once and never changed.

### Fast lane

Closed 4-hour bars, BTC. It is set up **like any other lane**: the owner chooses inputs, weights, limits and the boundary, and saves a version. Step 9 and the state map cannot use it before that.

```
FastSettings { inputs: [FastInput] (0..6), boundary: (0,1] }
FastInput    { id, source_id: "fast.*", contribute, weight, suggestion: SuggestionRule | null }   # same class as today
```

- Saved through `POST /api/direction/fast-settings` with `expected_version`; an older version answers 409. Every version stays on disk.
- Balance and reading follow the same formula as the other lanes. A test runs the same inputs through `evaluate` as `ltf` and demands the same numbers.
- No confirm button, no Cycle influence, no part in `DirectionConfig`, no contact with the Perp hand-over. The approved Perp models keep their own row on the page.

| Source | Definition | Example limits (a start, not a result) |
|---|---|---|
| `fast.move_24h_vol` | `(C_t / C_{t−6} − 1) / (σ_4h · √6)`, `σ_4h` = standard deviation of 4h log returns over 180 bars, at least 150 | ±0.5 |
| `fast.taker_flow_24h` | `Σ(2·taker_buy_volume − volume) / Σ volume` over the last 6 bars, Binance USD-M; null if one of the 6 is missing | ±0.02 |
| `fast.funding_24h_rel` | Hyperliquid funding paid over 24 hours, `robust_z` (Step 2) with a window of 540 bars | None. High funding is not treated as positive; the owner must choose the direction |
| `fast.oi_coin_24h` | 24-hour change of open interest in coins | None, watched only: it says something about range, not about direction |
| `fast.basis` | Premium index, average of 24 hours | None, watched only |

A bar older than 8 hours makes the lane late. A model without limits is not filled in silently (D-34: no invented default model). The button "Fill in the examples" writes them into the draft; the owner saves.

### When it runs

`direction_state` is a dataset of the FreshnessSupervisor inside `mysite-api` (domain `direction`, no provider call), **off by default**.

1. At 00:40, 04:40, 08:40, 12:40, 16:40 and 20:40 UTC, for the bar that closed 40 minutes earlier. Every evaluation calculates all five lanes with what is known then. The four slow lanes only move when a new daily bar has arrived.
2. If the fast bar is not there, it tries again after 20 and 40 minutes. Then the fast lane is "no data" for that evaluation. The row keeps both times: what it is about, and when it was known.
3. Also once right after the owner saves a new version.
4. Between two evaluations nothing moves. No interpolation, no half-closed bar.
5. Once a brake has passed campaign T, the 00:40 run also calculates the reference lanes `ref-1` and the 200-day average of section (g) for BTC and ETH, from the same Binance daily bars (there since 00:20), because a tested brake must use exactly what was tested.

The job reads the saved model through `direction.snapshot()` (read-only, as Step 9 does), the market cache through `build_catalogue()`, and the fast bars from the lake, read-only under the shared gate. It writes only its own folder.

### Where it is kept

Readings follow private rules, so they stay out of the market cache, out of the lake and out of every package. Two folders, because two programs with different rights write them:

**`<DataRoot>/state/direction_computed/`**, owner `mysite`, mode 2750. Only `mysite-api` opens it. Same refusal as today's history: not in the checkout, not in the cache, no links.

| File | Content | Written by |
|---|---|---|
| `profiles/<profile_id>.json`, `fast_settings/<version>.json` | Once, never changed | job, endpoint |
| `live/YYYY-MM.jsonl` | One line per evaluation: times, versions, five lanes, brake values, state now, state that counts. A half-written last line is dropped and written again | `direction_state` |
| `latest.json`, `fast_sources.json` | The last line plus the payload per input for the page; present values of the five fast sources, so that a preview needs no lake | `direction_state` |
| `sources.json` | Present values of the listed sources of (f) | `direction_sources`, a job of its own, see "The off-switch" |

**`<DataRoot>/research/direction/`**, inside the folder the research worker already has (mode 2770, files 0660). The API only reads it.

| File | Content | Written by |
|---|---|---|
| `replay/<profile_id>_<cutoff>.parquet` with a `.json` | Section below | worker |
| `source_history/<source_id>.json` | Up to 2,000 past values per source for the editor | worker |

- **The worker never opens `state/`.** Profile and fast settings travel inside the job request, so the request says exactly what was calculated.
- **The order program opens neither folder.** Its units may not see `/var/lib/my_site` at all. It gets the evaluation rows over HTTP, in the decision bundle of Step 11's `api/data/exec_feed.py` (`GET /api/system/exec/feed?part=decision`). Only Step 9's dry run, which runs inside the site's own process on the PC, reads them directly.
- r2 let both programs read `state/direction_computed/`. That could not have worked on the laptop (third review).

That is 2,190 lines a year. r1 had about 48,000 rows a year in the lake and a new series prefix; both are gone.

### History: the replay job

The state of today says nothing without a past. The worker job `direction_replay {profile, start, end}` calculates every evaluation again: for each time `t` it builds the catalogue with `catalogue_as_of(t)` (Step 5), the fast sources as of `t`, and calls the same `accept`, `fast` and `state`.
Not every input has a past:

| Input | Past | From |
|---|---|---|
| The 20 BTC inputs and ETH/BTC | Yes, daily bars | 2017 |
| Flow, 24-hour move | Yes | 2020-01 |
| Open interest in coins | Yes | 2020-09, ETH and SOL 2021-12 |
| Hyperliquid funding | Yes | the first hour in the lake (MF-1b) |
| FRED series | Yes, with their vintages | the start of the series |
| The 4 liquidity inputs of today's catalogue, stablecoin supply, BTC dominance, breadth | From the lake's first snapshot on | about the start of Step 1 |
| Bottom evidence, MVRV | No: the source overwrites its history | badge "no past" |

The owner starts it on `/research/direction`, about once per new version of the model. A second worker job, `direction_source_history`, writes the past values for the editor in the same run.
A lane starts on the first day on which all its contributing inputs have a past. The page names the input that shortens it. The replay writes per input its first day and the share of missing evaluations.

### API

| Endpoint | Answer |
|---|---|
| `GET /api/direction/computed` | `DirectionComputed` below, from `latest.json` |
| `POST /api/direction/preview` | The same shape for an unsaved draft. Calculates, stores nothing |
| `GET` and `POST /api/direction/fast-settings` | Read and save the fast lane |
| `GET /api/direction/sources/{id}/history?lower=&upper=&against=` | At most 60 bins, share of time and number of stretches per reading, last value, overlap with the sources in `against`. No later return, no judgement |

```
DirectionComputed {
  enabled, evaluated_for_utc, known_at_utc, next_evaluation_utc, config_version, fast_version, chart_health
  lanes: { cycle | htf | mtf | ltf | fast: {
    reading: −1|0|1|null, balance, boundary, status, blocked_by: [input id], data_to
    inputs: [{ id, label, value, unit, lower, upper, reading, weight_share, contribution,
               position,            # 0 halfway between its limits, ±1 at a limit, cut at ±2; + is always the positive side
               data_to, age_days, late_after_days, vintage }] } }
}
```

It contains no state, no name of a state, no count of lanes and no statistic. `GET /api/direction` keeps its shape.

### The off-switch, and what does not hang on it

**`direction_state` off:** nothing is calculated, `computed` answers `enabled: false`, and the page shows confirmed readings only, exactly as with a server that has never heard of calculated readings. One line in `state/system_toggles.json`, as for every dataset, no new release, tested (V-G5).

**The listed sources of (f) are something else.** The owner may *confirm* one, and a confirmed reading may not disappear because somebody switches the calculations off. In r2 the same job wrote both, and `direction.py` answers with an error for the whole page when a configured source no longer exists. So:

1. `sources.json` is written by a dataset of its own, `direction_sources`, built in V-1 together with the switch (00:35 and 12:35 UTC, read-only on the lake), which does not know the switch of `direction_state`.
2. `build_catalogue` always adds **every** listed source after today's 26. A missing file makes them `unavailable`, an old one `stale`. The page never fails because of them.
3. A listed source is never deleted. It gets `retired: true`: the editor no longer offers it, an existing model keeps it.
4. As long as no model is saved, today's health line turns to "partial sources" as soon as one source of the catalogue is not fresh. It will then count only the 26 of today. The date "data to" follows the 26 and the listed sources in use. Both are small changes in `snapshot()`.
5. So "byte for byte the same" means: with the switch on or off, `GET /api/direction` gives the same answer apart from its time stamp; and while the list is empty, the same as before Step V.

---

## (e) The seven states (V-1, V-4)

### What they are for

1. **A description:** one short name for a pattern of five lanes, on `/research/direction`.
2. **A table of what happened:** every tested strategy, and US shares, per state (below). To learn from, not to choose from.
   A brake in the order program comes from the timing test of (g), not from the names. A table per state signed by the owner was option B of V-Q2 and was not chosen.
3. **Not a forecast.** Our test gives no reason to expect the names to know more than the plain sum of the lanes. If the timing test of (g) says a simpler rule does as well, the simpler rule is used and the names stay a description.

### From five lanes to four values

| Value | Rule |
|---|---|
| L (long) | Cycle and HTF, each from its own `baseline` against its own boundary. Rule `both` (default): both +1 give +1, both −1 give −1, everything else 0. Rule `no_objection`: the sum is at least +1 or at most −1. An open Cycle counts as 0 (V-Q7) |
| M, S | MTF and LTF, from `baseline` against the boundary. The Cycle influence is left out, otherwise Cycle would count three times |
| P | The fast lane |
| missing | Any of the five not calculated (codes 1, 2, 3, 5) gives RG0. An open Cycle is not missing |

### The map

With T = M + S + P. The first line that fits wins; `state_map_v2.json` decides in case of doubt. The order is from worst to best: RG0, RG6, RG5, RG7, RG4, RG3, RG2, RG1.

| State | Name on the research page | Rule | Combinations | Name in Step D |
|---|---|---|---|---|
| RG1 | Everything up | L = +1 and T = 3 | 1 | Full Bull Ignition |
| RG2 | Uptrend, moving | L = +1, M ≥ 0 and S + P ≥ 1 | 5 | Bull Trend Active |
| RG3 | Uptrend, pausing or falling back | L = +1, the rest | 21 | Bull Pullback / Reset |
| RG4 | No long direction, faster lanes up | L = 0 and T ≥ 2 | 4 | Transition / Early Breakout |
| RG7 | Mixed | L = 0 and T from −1 to +1 | 19 | Conflict / Chop |
| RG5 | Rise inside a downtrend | L = −1, T ≥ 1 and (M = +1 or S = +1) | 9 | Bear Counter-Squeeze |
| RG6 | Falling | L = −1, the rest; and L = 0 with T ≤ −2 | 22 | Crypto Winter / Bear |
| RG0 | Unknown | A lane is missing | | (was part of Conflict / Chop) |

Checked over all 81 combinations: one state each, and none of the 216 single steps "one lane gets better" gives a worse state (E12). Against the research's map 22 combinations moved, for four reasons:
1. A long uptrend with a pause is not "chop": (+1, +1, 0, 0), (+1, +1, +1, −1) and (+1, +1, 0, −1) are RG3.
2. "No long direction and everything else falling" is RG6, not "mixed" (reviewer 2).
3. The fastest lane alone cannot lift a downtrend.
4. Missing data has its own state. Otherwise the results of "mixed" would partly measure broken feeds.

The map is fixed. No job may tune it. A different map is a new version, a new file and a new campaign.

### The state that counts

**The lower of the last two answers** (in the order above). A worse answer counts at once; a better one after it has been given twice; a missing evaluation gives RG0. It is a function of two rows, so a restart or a replay gives the same result and there is no counter to lose (checked on 20,000 random series).
r1 defined "lower" by state numbers, which could delay a worse state and speed up a better one (both reviewers).

### First look, then lock

Both specs fixed the map before anyone had seen it on the owner's own model. Here:

1. V-1 runs live for at least 60 days, and the replay fills the years before.
2. `/research/direction` shows only how the states *occur*: share of time, number of separate stretches, changes a year, which lane blocks how often, how often RG0. **No return, on no page, until the map is locked and campaigns T and C are finished or cancelled.** Otherwise the page would spoil them.
3. The owner locks the map and the long rule by merging a one-line PR (version and date), or asks for a change. A change is version 3 and starts again at 1.

### Which strategy in which state (V-4, after the lock and after the campaigns)

This is what the research is about, so it gets its own table on `/research/direction`. Heading: **"Description, not proof".**

- **Rows:** always long (T0), the order program's sleeves (T4), the long side of momentum (T6), the base of campaign C (C0), its kept elements, and later every strategy with a finished run in the ledger. A strategy appears by itself; nobody picks it.
- **Columns:** the states in their order, and "all days". Fewer than 10 separate stretches: only the counts.
- **What a cell shows, in this order,** so that the eye meets the doubt before the number:
  1. days and separate stretches ("142 days, 9 stretches" would stop here);
  2. the 95 % interval of the next day's return at equal risk, from blocks of days, "−0.21 to +0.34 %", in the main size and ink;
  3. below it, smaller and lighter, the mean pulled toward the strategy's own overall mean. The plain mean is not shown. No cell is coloured by its result.
- **Three rows more for what lies outside crypto:** the S&P 500, the Nasdaq-100 and cash (three-month US bills), from the close of the session on which the state was known to the next close. They answer the research's question "what did shares do while crypto was falling?" without a broker, a rule or a trial.
- **What the table may not do.** No sorting by result, no "best strategy" per state, no button to use anything. The order program and the AI do not read it.
- **What it may lead to:** a hypothesis, written down before it is tested. Its first Step 6 campaign starts with as many looks spent as the table has cells, because all of them were seen (`carried_looks`, Step 6 MF-5). That keeps the research's danger, seven states times many strategies, inside the count.

US shares per state stay a description for good reason: section (b), E27. Shares would have to gain 32 % a year in that state, more than four times their usual return, before 76 stretches could show it.

### Playbook: hypotheses per state

What the research and Step D would do in each state, tied to what the big upgrade really has. Nothing here is active.

| State | Kind of strategy they name | Who provides it, and where it is tested | Exposure they name, and what is allowed here |
|---|---|---|---|
| RG1 | Breakout, momentum leaders, adding to winners | Campaign C; T6 and T7; MF trials M1, M2 | 3.0 to 4.5x; here at most what the rule set gives, 1.0x |
| RG2 | Channel ensemble, long side of momentum | C0; T6 and T7; MF | 1.5 to 2.5x; same |
| RG3 | Buying after a flush of open interest | One Step 6 trial, H-V-FLUSH | 1 to 1.5x; same |
| RG4 | Small early position | (g), with a brake | 1 to 1.5x; lowered |
| RG7, RG0 | Market-neutral pairs or cash | Step 5 baskets, research only | 0.5 to 1x; lowered. RG0: no new risk |
| RG5 | Short squeezes, or nothing | None: no shorts | 0.5 to 1x; lowered |
| RG6 | No crypto; shares or cash | Cash. Shares are described in the table above | 0 |

Registered hypotheses, each one Step 6 campaign, none started in this step:
- **H-V-FLUSH:** BTC open interest in coins falls 8 % or more within 24 hours; the next 72 hours are better than usual. It starts with 28 looks already spent (27 by MarketTrace, 1 by us).
- **H-V-LEAD** ("leader long"): in RG1; BTC dominance falling over 20 days; at least 60 % of the top 50 above their 20-day average; top fifth by 14-day return without the last day, scaled by volatility; close at 90 % or more of its 28-day high; funding at most 75 % a year; at most four coins, 25 % each.
  Not tested before MF stage 2 is finished, breadth has 180 days of real history and RG1 has had 30 separate stretches. Tradeable only after a new decision on altcoins.
- **H-V-SKEW:** section (c).

---

## (f) Input screener (V-3) and reviewed sources (V-1)

Step 7 (c) already specifies the engine the research wants: rank correlation, unbiased distance correlation and mutual information through Step 2's functions, circular-shift p-values, Zone 1 only, clusters, an append-only record of every run. Step V adds four things and no second engine.

### 1. Per lane

A run names a lane. Horizons follow the lane, and a horizon that cannot be judged is not calculated:

| Lane | Horizons | What the screener may say |
|---|---|---|
| fast | 1 day | association with return, association with range |
| ltf | 1, 7 days | same |
| mtf | 7 days | same, with the smallest association that could have been found |
| cycle, htf | none | "Too few independent periods. Choose by reasoning." Coverage, overlap and distribution are still shown |

Rule: a horizon `h` is judged only when `Zone-1 days / h ≥ 100`. With 60 % of four years (876 days) that allows 1 and 7 days and not 30. The half-life of an input is shown as a hint for its lane and never used as a filter: the estimate is too low for slow series.

### 2. Many tests, one honest answer

- **Only rank correlation can name an association,** with the later return or with the later range (`log(high / low)`). Each value is divided by its own standard error (Bartlett's formula, 100 lags, floor 0.3/T).
  The largest absolute value over **all** inputs, horizons and both targets of the run is compared with the same largest value under **all** circular shifts that Zone 1 allows (757 in our test), one shift for all inputs together, at the 5 % level. The chance that a run names anything by accident is then about 5 % (E28).
- Smallest shift: `max(5h, 5 × half-life, 60)` days. An input whose half-life makes this exceed a quarter of Zone 1 is `not testable`.
- **Distance correlation and mutual information are shown as numbers beside the level that 95 % of unrelated inputs stay under.** They get no word. r1 gave them the word "hint" from a test per input; with 50 inputs that is 3 to 6 false hints per run (reviewer 2).
- Output words: `association found in Zone 1`, `no association found`, `not testable`. An input that only relates to range is marked "about range, not direction" and cannot be added as a contributing input.

### 3. Overlap instead of one score

The research ranks by relevance divided by redundancy. With a redundancy near zero that ratio explodes: a useless input with relevance 0.003 and redundancy 0.001 scores 3.0, a good one with 0.36 and 0.40 scores 0.9. So there is no combined score and no ranking.
The table shows the association and, next to it, the largest rank correlation with an active input of the same lane. At 0.80 and above it says "says almost the same as …".

### 4. Reviewed sources (V-1)

This part belongs to the core. The editor's "Add an input", the new FRED series and gate V-G5 all need it, and it needs nothing of the screener.

A live input must be a source with a definition. `api/data/direction_source_list.json` holds at most 60 entries:
`{id, series_id, transform, params, period, calendar, lanes, family, label, unit, staleness_limit_days, retired, mechanism}`. `mechanism` is one sentence that says why it could matter; without it the entry is refused. A new entry is a PR.

- The dataset `direction_sources` reads them from the lake as known at that moment and writes `sources.json`; `build_catalogue` adds them after today's 26 from that file, because an HTTP request may not open the lake. It does not hang on the switch of `direction_state`, and a listed source is retired, never deleted (section (d), "The off-switch"). `catalogue_as_of` uses the same list.
- **Business-day series** (`VIXCLS`, `VXVCLS`, `BAA10Y`, `T10Y2Y`, `DGS10`): the value of a day, a week or a month is the newest value that was known when that period closed, and it does not change afterwards, so a confirmation survives. Today's rule for daily sources asks for every calendar day and would call them late each weekend (E27). V-1 comes before Step 7, so the rule (carry at most 5 days) lives in `direction_sources`; when Step 7 brings its class `release_business_daily`, one test checks that both give the same values.
- A source whose data is not in the lake yet when V-1 is built joins the list later, with one line.
- **Levels are refused** (price, balance sheet, supply). The quarter mark of something that grows for years means nothing. Only changes, ratios, distances and standardised values.
- Existing ids, tokens and digests stay the same, so no confirmation is lost (V-G3).

First list. "Now" means the data is in the approved set or in (c).

| Lane | Input | Why it could matter | Decision |
|---|---|---|---|
| cycle, htf | Net liquidity, 13-week change (WALCL − TGA − RRP) | More dollars looking for a place | Now, `htf` |
| | `BAA10Y`, 3-month change | Lenders ask more when they fear losses | Now, instead of the high-yield spread (X8) |
| | Yield curve `T10Y2Y`; `DGS10`, change over 3 months | Growth and rate expectations | Now |
| | Stablecoin supply, 30 and 90-day change | Buying power inside crypto | Now, past from the lake's first snapshot |
| | BTC against its 200-day average | Long trend | Now |
| | MVRV | Holders' paper profit | Exists on `/bitcoin-context`; live use only, badge "no past" |
| mtf | Channel ensemble [5 … 90 days], share above the middle | Trends of several lengths at once | Now, as one input |
| | BTC dominance, 20-day change | Money moving between BTC and the rest | Now, past from the first snapshot |
| | ETH/BTC | Same | Exists |
| | Share of the top 50 above their 20-day average | How broad a rise is | Now; the daily list comes from `universe_pit`, so from December 2026 |
| | VIX / VIX3M | Stress today against stress expected later | Now, both from FRED |
| | Narrative breadth, change | How broad the attention is | Later: no lake domain yet; belongs to the Narrative thread |
| ltf | Volatility-scaled 24-hour move | Short trend | Now |
| | Funding across venues | What longs pay to stay long | Now |
| | Volatility index `BVOLIndex` | Expected movement | Later, (c) rule 5 |
| | Range compression | Quiet before movement; says nothing about the side | Research only, about range |
| fast | Taker flow. Its running sum (CVD) is the same information | Who is in a hurry | Now, one of the two |
| | Hyperliquid against Binance funding | Where the crowd is | Now, watched only |
| | Coin open interest, flush | Fuel for a move | Now, watched only |
| | Order-book depth, liquidations, option skew | Pressure close to the price; forced trades; price of fear | Later, (c) |

### Where the owner meets it

- **In the editor on `/`:** "Add an input" shows the sources of that lane in families, each with its mechanism, first day of data, distribution, overlap with the inputs that are already in, and "too little history to test" where that is true. No association numbers, no order of merit (D-40). This is the suggestion the owner asked for, without a promise the data cannot keep.
- **On `/research/direction`:** the screener's table with the associations.
- **"Copy to draft"** puts a source id into the browser's draft of the editor. No limit and no direction is filled in from later returns. The owner sets the limits, saves a version and confirms the input as today.

---

## (g) Three campaigns at 1.0x (V-4)

### One small engine

Step 5 cannot express a volatility target, a trailing stop or an add (F12). MF-4 set the example: a new kind with its own folder, inside Step 5's job and Step 6's ledger.

| Piece | Content |
|---|---|
| `api/analytics/trend_rules.py` | Pure functions: channel, ATR, the state machine of one position, volatility, brakes. Numbers in, numbers out. **Outside** `backtest/`, so that the order program may import the same code later. Written out as `code/trend_convex.py` and `code/brakes.py` in the package |
| `api/analytics/backtest/trend/{spec,panel,book,report}.py`, `constants.json` | Panel of coins, daily book, costs, result. The hash of `constants.json` is part of `run_digest` |
| `kind = "trend_book"` | One job is one trial. Closed fields, and only the trials below are accepted; every other combination is refused (`unregistered-combination`) |

`TrendBookSpec {universe: "btc-eth" | "btc-eth-sol" | "top20-pit", venue, base: "always_long" | "lane_sleeves" | "momentum_long" | "channel_ensemble", brake: "none" | "fast_states" | "lane_sum" | "sma200", volatility: "two_sided" | "downside", exit: "channel_middle" | "trail_3atr", add: "none" | "half_unit", clock: "daily" | "every_4h"}`

**Common to all:** long or flat; decision on closed daily bars at 00:05 UTC. The first fill is the first bar that opens after the decision: for BTC, ETH and SOL on Binance the 01:00 hourly bar; on Hyperliquid, whose hourly bars reach back only 208 days, the next 4-hour bar (`fill-4h`); where only daily bars exist the next daily open, almost a day later (`fill-1d`), as in MF. Size per coin `w = min(1, 0.15 / σ̂) / N` with `N` = number of places (2, 3 or 20) and `σ̂ = max(rv10, rv30)` as in Step 9; total at most 1.0, scaled down together (in campaign C, where an add or downside volatility can push it higher, this happens on at most 0.04 % of days, E17); costs from Step 5's ladder and MF 8.7, funding included.
**Stages** as in MF: stage 1 is Binance USD-M, 01-01-2020 to 31-08-2024. Stage 2 is Hyperliquid, 01-09-2024 to the freeze date, same rules, once, and only for what passed stage 1 and what it is compared with.
**`top20-pit`:** MF's own point-in-time rules U1 to U7 (MF 3.1, 3.4) with the 20 largest, renewed each quarter. A coin that leaves is sold; a delisted coin is booked out at its last price. Lengths that need days before a coin's first perp bar use the same coin's spot bars; a rule without enough days counts as flat.

### Judged at equal risk

For two daily books on the same days the difference of their Sharpe ratios is tested, with a standard error that allows for uneven volatility and for days that hang together (Ledoit and Wolf 2008; Newey-West over 20 days). A Sharpe ratio does not change with size, so a larger position is no merit.
For tail figures both books are scaled to the same volatility; the scale is fixed in stage 1.

### Campaign T: do the faster lanes know anything, and for which strategy is a brake worth it? (8 trials)

Twenty coins, each with its **own** three faster lanes, from a published reference profile `ref-1` that has a past for every coin. It is not the owner's model, so nothing about that model is given away or tuned:

| Lane | `ref-1` |
|---|---|
| M | Last weekly close (Sunday 24:00 UTC) against its 12-week mean: above +3 %, below −3 %, else 0 |
| S | Last daily close against its 12-day mean: ±1.5 % |
| P | Average of two readings, boundary 0.5: the last day's return divided by the standard deviation of the last 30 (±0.5), and the last day's taker flow (±0.02) |

| Trial | Book | Brake |
|---|---|---|
| T0 | Always long at the volatility target | None |
| T1 | same | `fast_states`, the states' own rule on M, S, P: 1 when M ≥ 0 and S + P ≥ 1; 0 when M + S + P ≤ −2; else one half |
| T2 | same | `lane_sum`: 1 when M + S + P ≥ 1, else 0 |
| T3 | same | `sma200`, one old rule: 1 when the last close is above its 200-day average, else 0 |
| T4 | **The order program's own sleeves:** the size of T0 times 0.27 while M is up, plus 0.15 while S is up (Step 9's weights; the `htf` sleeve rests on monthly values and is left out) | None |
| T5 | as T4 | The rule that won question 2 |
| T6 | **A strategy that does not look at the lanes: the long side of momentum.** MF's trial M2 without its hedge, on daily bars: the strongest fifth of the 20 by 14-day return without the last day, scaled by volatility, seven weekly parts, MF's own code. Size per coin as in T0, with the held coins as places | None |
| T7 | as T6 | The rule that won question 2, per coin on its own lanes |

- Everything comes from closed daily bars, once a day, because 20 coins have nothing finer. T1 and T2 use the lower of the last two daily answers.
- **The lanes are read from Binance USD-M bars in both stages, and later in use,** because Hyperliquid's bars do not show who bought. Only fills, costs and funding follow the stage's venue. In stage 2 a place goes only to a coin that has a perpetual on both.
- A coin takes part from the day on which all its lanes and its 200-day average exist, in all eight trials at once. Until then its place stays in cash. So the trials always hold the same coins.
- No yearly or quarterly input and no Cycle takes part, so Step 6's Low-N rule does not apply (F11). r1's version included L and could never have passed.

1. **Do the lanes know anything?** T1, T2 and T3 against T0, one-sided at 5 %, Holm's correction over the three, in stage 1. In stage 2 the difference must be above zero. This tests the Direction Model's own premise: better than simply holding.
2. **Which rule?** If several pass, the simplest: T3, then T2, then T1. A less simple one wins only if it beats the simpler one in the same test at 5 %.
3. **For which strategy does it help?** T5 against T4 and T7 against T6, one-sided at 5 % with Holm's correction over the two, in stage 1; above zero in stage 2. **A brake may be used only with a strategy with which it passed this.**
   The sleeves here follow `ref-1` and not the owner's own lanes; the side-by-side report of (i) shows how far the two differ.
4. **What follows from a pass.** For T5: the brake goes to the order program, section (i), as one extra pull request. For T7: the brake becomes part of that strategy's file and travels with it. The strategy itself must first pass MF's own stages, and trading 20 coins needs its own decision (D-42 allows BTC and ETH).
5. **If it stops anywhere,** nothing gets a brake and the states remain a description. No brake code stands in the order program before a pass.
6. **End date.** The campaign may be repeated once, after 12 more months, as a new look.

**Why the channel ensemble is not a third strategy here.** The third reviewer asked for it, as a strategy that does not follow the lanes. It does: it is long only while a trend holds, and the whole path passes in 2 to 7 % of runs (E26). A third strategy would also make the test harder for the other two.

**Expected, stated now:** question 1 passes if prices trend (E19: 28 to 94 %, E26: 16 to 99 %). T5 probably does not (3 to 11 %). T7 is open: 9 to 61 % if coins move together, 4 to 7 % if they go their own way. Then we know whether the lanes are worth following, and for what.

**What the AI gets from this campaign: nothing.** No building block, no line in a prompt, no starting idea. Stage 2 of campaign T runs to the freeze date, and Step 7 seals the last part of the same history ("never recycled"; in its own example from 23-11-2025 on), with its second zone just before it. A block that exists only because a rule passed there would carry the sealed days into every later search.
r3 had such a block, `timed(child)`; it is dropped. The AI loses little: Step 7's own `if_regime` already lets it write a condition on a coin's trend, learned inside zone 1 alone.

**One description before the campaign starts:** the share of the common factor in the 30-day moves of the 20 coins, over stage 1. No strategy, no lane and no result is in it, so it is not a look. Beside it stand the values of E29 for both made-up markets (0.47 to 0.59 with common trends, 0.41 to 0.44 with own ones).
It tells which result of T7 to expect. It decides nothing: no trial is added, dropped or judged differently because of it. The same figure on daily returns is not shown, because it cannot tell the two apart.

The first six trials are also run once on BTC and ETH alone, as a table that decides nothing (two coins are too few, E19).

What L adds (the season) cannot be tested in a lifetime of data: 29 stretches in six years. It is a description, and a prior the owner signs with open eyes.

### Campaign C: sizing and exits (6 trials)

BTC and ETH. The same six are also run once on the 20 coins, as a table that decides nothing.

- **Signal:** for each `n` in {5, 10, 20, 30, 60, 90, 150, 250, 360}: sub-model `n` goes long when the close reaches the highest high of the previous `n` days, and leaves when the close is below its stop. The stop is the middle of the `n`-day channel and never moves down. The size is the average over the nine.
- **Order of things on one day:** an order is not filled at or below its own stop; it is dropped, and an add may be tried again later. The entry price is the first fill, not the close before it. A close that is not above its own first stop gives no entry.
- **All stops are checked on the daily close** and filled at the next open. That needs no new stop machinery in the order program; Step 10's protective stop at the exchange stays as it is. A version with a stop that rests in the market is one extra row in the report.

| Trial | Difference from C0 | Exact rule |
|---|---|---|
| **C0** | none | The base |
| C1 | Downside volatility | `σ̂` becomes `max(s, 0.6 · σ̂)` with `s = max(√2 · σ₋(10), √2 · σ₋(30))`, `σ₋(n) = √(mean(min(r, 0)²))`, annualised. The √2 makes both nearly equal for a symmetric series; the floor limits the extra size to 1.67 times |
| C2 | Trailing exit | Stop = highest close since entry − 3 · ATR22 (Wilder), never down, instead of the channel middle |
| C3 | Adding to a winner | **The full base position first.** Once, when the close is at least entry + 2.5 · ATR22, half a unit more. Before the add, the stop moves to at least the **average** price after the add × (1 + c)/(1 − c), `c` = cost per side. After the fill the stop is raised once more, to the average price really paid × (1 + c)/(1 − c). No add if the close is not above that stop. The higher stop counts even if the add is not filled |
| C4 | C1 + C2 + C3 | Reported, never chosen |
| C5 | Always long, same volatility target | Reference, never chosen |

C3 is Step D's version. r1 started with half a position and called the second half "adding": that is easing in, and it can hardly beat a full position.

**Decision per element (C1, C2, C3):**
- *Better:* the difference in Sharpe ratio at equal risk is above zero, Holm at 5 %, in stage 1, and above zero in stage 2.
- *Kept for its shape, which is a preference and not evidence.* All of these:
  1. over both stages together the lower 95 % limit of the difference is above −0.10, and in neither stage is the difference itself below −0.10;
  2. the worst tenth of 30-day windows (by the return of C5) is less bad in both stages;
  3. the skew of 30-day returns is higher over both stages together;
  4. the best tenth of windows keeps at least 95 % of C0's gain over both stages together.
- Otherwise it is dropped.

**What this rule can and cannot say.** Softer bad months follow from the rules of C1 and C3 themselves, also on prices without any pattern (E17, E25). So "kept" means: *it does what it was made for, and we can exclude that it costs much.* It never means that it earns anything. The report prints that sentence, and beside the verdict how often the same element is kept on patternless prices (37 % for C1, 26 % for C3).
r2's version (−0.25) let a real cost of 0.10 through in up to 57 % of runs; this one in at most 6 %, and 0.15 in at most 2 % (E25). The third reviewer's own version (−0.05, never below zero, good months at least equal in both stages) keeps downside volatility in 3 to 4 % of runs, and in 14 % where it really helps: a test that hardly anything can pass.

**Stage 2** runs C0, C5 and each element that is still in the race after stage 1 (difference not below −0.10, worst tenth less bad), each alone. The candidate is the base plus exactly the kept elements; if that is a combination nobody has run yet, it is run once.
Because stage 2 takes part in this choice, Step 6's gate counts all seven possible combinations as trials for the candidate. (r2 judged elements in stage 2 that it did not run there.)

**Expected, stated now:** "better" for none of them; "kept for its shape" for C1 in 28 to 52 %, C3 in 26 to 61 %, C2 in 2 to 9 % of runs. To be traded, the candidate must also pass Step 6's ordinary gate, and with about 120 weeks in stage 2 only a net Sharpe ratio near 2 does (MF 9.6). "Not shown" is a normal end.

### Campaign K: once a day or every 4 hours? (2 trials)

BTC, ETH and SOL on hourly bars, always long at the volatility target, with the brake that won question 2. If that is `sma200`, which has no fast lane, or if nothing won, then with `fast_states`.
Both trials use the same 4-hourly answers: P from 4-hour bars, the lower of the last two. K0 acts only on the one of midnight, K1 on every one; the first fill is always the next full hour (01:00, 05:00, …). So only the clock differs. In stage 2, before Hyperliquid's hourly bars begin (May 2026), both fill at Binance's hourly price with Hyperliquid's costs and funding, marked `fill-xv`.
K1 is kept only if its Sharpe ratio after costs is higher, one-sided at 5 %, in stage 1, and above zero in stage 2.

This is the only step toward faster decisions. It can show a true gain of about 0.26 with `fast_states` and 0.45 with `lane_sum` (E20). Without it, decisions stay daily and the fast lane acts through the daily decision.

### Accounting

| Campaign | Trials | Looks already spent |
|---|---|---|
| T | 8 | 0 by us. The prices are MF's, but the question is new. `sma200` is famous because it once worked on BTC; no count repairs that, stage 2 and the other coins must |
| C | 6, then at most 6 in stage 2; the candidate carries all 7 combinations | 1, our count of what followed a breakout (E4, E8) |
| K | 2 | those of T |

Every trial is in the ledger before its result can be read. Beside the Sharpe ratio the report shows skew, the 95/5 tail ratio, the deepest fall, turnover, and the return in the best and the worst tenth of C5's 30-day windows, always both.

### From a kept element to a trade

1. The candidate passes Step 6's gate. 2. The report is exported and signed into a rule set, as Step 9 asks today. 3. A **later addendum to Step 9** adds the sleeve type `trend_book`, which calls the same `trend_rules.py`. 4. 42 days of shadow (D-42). 5. Real money by Step 11's tranches at 1.0x. Points 3 to 5 are not part of this step.

---

## (h) Home instrument and editor (V-2)

Sketches with made-up data, in `mock/`. **Two looks with exactly the same content. The owner chose the engraved one** (V-Q5, 23-12-26); the plain one stays in the package for comparison:

| Look | Character | Files |
|---|---|---|
| **Plain** | Thin lines, much white, one engraved limb | `instrument_{paper,dusk,phone,late,full}.png` |
| **Engraved** | A heavier limb with a mark every 2 degrees and an engraved scale from −1 to +1 in Fraunces, a throne with a ring, the sky lines of a real astrolabe plate (51° north), double lines round the two slow rings, small ticks on the Fast ring, a pierced pointer with a counterweight | `instrument_engraved_{paper,dusk,phone,full}.png` |

`late` shows late data, `full` the most inputs the model allows (32 and 6). `editor_paper.png` is the editor. The HTML files are there too; the engraved look is the same file with `?look=engraved`. It needs about 20 px more height and somewhat more drawing code, no new colour and no new data.
They show the content and the rules. The final look is approved at a preview.

The question of the page stays Step Q's: *What do my own confirmed readings say, and is any data late?* The instrument stays its main surface.

### What the drawing says

| Part | Meaning | From |
|---|---|---|
| Upper half: five rings, broad outside, thin inside | The balance of each lane from −1 (left) to +1 (right). Broad means slow and heavy: Cycle, HTF, MTF, LTF, Fast | Both specs; the widths are Step D's "inertia" |
| Two marks across every ring | The owner's boundary. One sees how close a lane is to changing. The research has no place for it | r1 |
| Lower half: the same five rings | **Where each input stands between its own two limits,** one mark per input | Step D's star pointers, on a scale that exists |
| Shaded sector between two engraved lines | "Between your limits", so neutral. Left of it the bearish side, right of it the bullish side, also for an input where higher is negative | New |
| Engraved words under the lower half | "your limit" at the two lines, "far past it" at the two ends. The key says: "Far past a limit means far from your own line, not a stronger signal" | Third review |
| Size of a mark | Weight, in three sizes. With more than six inputs in a lane all marks of that lane take the small size | r1's weight, simplified |
| Shape and colour | ▲ blue, ■ ink, ▼ ochre: the site's own `--series-1`, `--ink-1`, `--series-7` | r1 |
| Numbers 1 to n | The same number as in the list beside the dial, only on the lane that is selected | New; both reviewers: inputs had no name |
| Needle and hub | The balance and the name of the **one lane the reader selected**. Never a total | r1 |
| Broken ring | This lane has late data. Nothing is drawn on it | r1 |
| Ticks, sky lines, the ring at the top | Ornament, in both looks. Faint, still, never data | Step D, the research |

The research wants pointers at each input's "normalised score". No such score exists: an input is −1, 0 or +1. What does exist is its value and the owner's two limits, so that is the scale.
Python sends `position`: 0 halfway between the limits, ±1 at a limit, cut at ±2, which is as far past the limit as the limit is from the middle. It answers the question a trader has every day: which input is close to changing its mind?

### Rules

1. **Filled is confirmed, open is calculated.** Upper half: the filled mark stands at the confirmed balance; an open one appears only when today's balance differs. Lower half: a mark stands where the input is *today*; it is filled when the owner has confirmed that same reading, else open.
2. The word in bold in a row is always the owner's. What the rules say stands under it: "confirmed 14 Dec · your rules say today: Neutral". There is no button "accept all". Confirm, reject and revoke stay in the inspector under the instrument, one input at a time, as today.
3. **Fast** has a ring and a row, always open marks, and the words "calculated only". **Perp** has a row, apart, with the approved models, as today; no ring.
4. An input without limits stands at the owner's own reading, inside a dotted ring. If it is not confirmed either, it is not drawn, and the row names it.
5. Python sends reading, balance, boundary, position, weight and contribution. The page turns them into angles (80° for a balance of 1, 36° for one step of position) and calculates nothing else.
6. Marks that would overlap move 11 units across the ring, inward first, then outward. Never along the ring, because that would change what they say.
7. The drawing is `aria-hidden`. The list is the control: real buttons with `aria-pressed`, up and down for lanes, left and right for the inputs of the open lane, at least 24 px high and 44 px on the phone. Choosing one moves the needle or puts a ring round the mark.
8. One readout, always two lines high, `aria-live="polite"`: "BTC, week, distance from SMA 12: −1.8 % · limits −4.0 / +6.0 % · weight 2 of 4 · adds 0.00 today, −0.50 as confirmed · data to 20 Dec". It replaces every hover text.
9. Movement at most 420 ms, only after a choice or new data; none with `prefers-reduced-motion`. Colour never stands alone: shape, place and word say the same (E21).
10. The words are the owner's: Bull and Bear for Cycle, Bullish, Neutral and Bearish for the rest. They stay in the two files that may hold them; readout, editor and picker receive them as a property, also "Bearish below" and "Bullish above" in the editor. The sketch is plain HTML outside `web/` and shows the words as the reader will see them.
11. First screen (Step Q): the instrument starts at 300 px or above at 1440, 360 at 1024, 400 on the phone. It is at most 520 px high at 1440 × 900, and at least 300 px of it is visible at 1024, 250 on the phone. The list stands beside it from 1024 px on.
12. **Not on this page and not in its data:** an overall reading, how many lanes agree, a seal, a state or its name, any statistic about later returns.

### Bad days

| Situation | The row says | The dial shows |
|---|---|---|
| Not confirmed for weeks | "No confirmed reading · your rules say today: Neutral · last confirmed 2 Nov: Bullish" | Open marks only |
| Hand and rules differ | "**Bearish** · confirmed 14 Dec · your rules say today: Neutral" | Both marks |
| An input has no limits | "Your rules cannot say: 'BTC, day, RSI 14' has no limits", with a link into the editor | The filled mark only |
| Late data | "No current reading · Day data stops at 18 Dec, limit 3 days · last confirmed 18 Dec: Bullish" | Broken ring, no marks. The inputs in the list say "late" |
| Cycle between its boundaries | "No current reading · balance +0.10, between your boundaries" | The mark at +0.10 |
| A lane that uses Cycle's influence while Cycle is open | "No current reading · needs a clear Cycle" | No balance mark; its inputs stay |
| The last calculation is older than 8 hours | "calculated at 08:40, late" | The open marks go, the filled ones stay |
| Off-switch, or an older server | Nothing about rules. No Fast row | Four rings, confirmed marks only |
| Fast lane not set up | "Not set up", with a link into the editor | A thin empty ring |
| No model yet | "Choose your inputs", with a button | Empty rings, no needle |

So the answer to "which one do I read?" is always the same: the bold word is yours; the rest tells you when to look again.

### Editor

`DirectionConfigEditor.tsx`, a panel beside the instrument, on the phone a page of its own. Everything it can do today stays: name, contribute or only watch, sign, boundary and Cycle influence per lane, remove.

1. **Draft.** Everything happens in the browser until "Save as new version". Saving uses today's `POST /api/direction/config` with `expected_revision`; the fast lane its own endpoint. "Compare with saved" lists what changes and **which confirmations will be lost** (an input keeps its confirmation only while id, source, lane and limits stay the same).
2. A bar with the number of inputs, "13 of 32", and a tab per lane, Fast included ("2 of 6"). Under it, always visible: "**LTF cannot be calculated:** 'BTC, day, RSI 14' has no limits. You can still confirm it by hand."
3. **Per input** one sentence about what it measures, and the distribution of its own past, 48 px or higher, with two handles. Each handle has a number field and two small buttons beside it, so nobody has to drag (WCAG 2.5.7). Below it, live: the share of time bearish, neutral and bullish, the number of separate stretches, and the value now.
4. **"Fill in the 25th and 75th percentile"** does just that, from the input's own past, only when asked, with the sentence: "By construction this makes the input neutral half of the time." The direction is never filled in.
5. **Double counting:** from a rank correlation of 0.80 with another active input of the lane on: "Two inputs that say the same count double."
6. **Add an input:** search, families as filters (while the editor is open, Step 4's site palette also has the entry "Add an input"), and per source: what it measures and why it could matter, first day of data, "too little history to test" where that is true, and its largest overlap with the inputs that are in. In alphabetical order within a family. No association with later returns, no ranking.
7. **"Preview on the dial"** sends the draft to `POST /api/direction/preview` and shows the answer on the instrument with the badge "draft, not saved". Nothing is stored.
8. **"Test this draft"** opens `/backtest` with the draft in the browser's session storage, once Step 6 exists.
9. **Start from:** your saved model; a set of eight, one or two per force; empty. Weights 1, **no limits filled in** (D-34: no invented model). For the fast lane "Fill in the examples" writes the limits of section (d) into the draft.

### Page `/research/direction` (V-1 shell, V-3, V-4)

- **Question:** *Do my states occur the way I think, and what did each strategy do in them?* **Main surface:** the timeline of the states, later the comparison of the campaign's trials. **Budget file:** `web/e2e/budgets/research-direction.json` (D-51).
- Below it: occurrence per state and year, how often each lane blocks, the screener's table, the three campaigns, the table of strategies and US shares per state (section (e), when it may be shown), the replay button.
- A tab of `/research`, one endpoint with its own router (`GET /api/research/direction`, as MF-6 did, so that it can come before Step 8), finished results only, `<FreshnessStrip />` and `<ChartStatus />`. States appear as RG1 to RG7 with the names of section (e).

---

## (i) Use by the order program (V-5)

Everything here is off by default and refused with real money. It comes in two parts, and the second only if a test asks for it.

**Always in V-5 (1 pull request): which readings.** Two fields in a Step 9 rule set:

| Field | Values | Meaning |
|---|---|---|
| `lane_source` | `confirmed` (default), `computed` | Which readings the sleeves and the Cycle bounds use |
| `profile_id` | an id | Needed with `computed`. If the evaluation carries another id, it counts as no evaluation (`profile-mismatch`) |

**What the order program gets.** Step 11's `GET /api/system/exec/feed?part=decision` carries one block more. It is always there, and `null` when `direction_state` is off:

```
direction_computed: null | {
  enabled: true, profile_id, config_version, fast_version, evaluated_for_utc, known_at_utc,
  lanes: { cycle | htf | mtf | ltf | fast: { reading: −1|0|1|null, status, balance, boundary, data_to } },
  ref1_brakes: null | { BTC | ETH: { rule, factor, last_day } }     # null until a brake has passed T5
}
```

- It is the newest evaluation with `known_at_utc` at or before `t`, the time in the request. It is part of the hashed bundle, so a replay sees the same. No state, no input and no limit of the owner is in it.
- **With `lane_source = confirmed` the block is ignored.** Nothing in it can change an order, and a missing or broken block does not stop a decision.
- **With `lane_source = computed`** a status of `calculated` counts as Step 9's `confirmed`, `open` as `conflicted`, everything else as `insufficient`. Then Step 9's own rules do the rest.
- **It fails closed.** Block `null`, evaluation older than 8 hours, another `profile_id`, or a block that does not fit the schema: every lane counts as `insufficient` (`computed-unavailable`). By Step 9's rules nothing is bought, the bounds go to their narrowest values and the sleeves wind down by half of the gap a day.
  It **never** falls back to the confirmed readings by itself, because then nobody would know what the shadow had measured.
- Step 9's dry run on the PC gets the same block from the same function, in the same process.

**Only after a pass (1 pull request more): a brake.** One field, `sleeves[].brake`, a factor between 0 and 1 on that sleeve's size:

| Brake | When it is built | Lanes it uses | Factors | Dry run | Testnet, 42-day shadow | Real money |
|---|---|---|---|---|---|---|
| The one that won campaign T (`fast_states`, `lane_sum` or `sma200`) | **T5 passed.** Then only for the sleeves, because that is the strategy it was tested with | `ref-1` on each coin's own daily bars | Exactly the tested ones (`code/brakes.py`), nothing to fill in | yes | yes | refused |

- A table per state signed by the owner, for the dry run, was option B of V-Q2. It was not chosen and is not built.
- "Refused" means three times: at `approve_rule_set`, at `arm`, and at every decision (`computed-not-allowed-live`). Each field is checked alone.

The rest of this section describes the brake as it would work. It is written down now so that the test and a later build cannot drift apart.

### How it works

Step 9's order of calculation stays. One line is added after its step 2 and before the clamp: `A_{s,i} ← f_s · A_{s,i}`.

r1 put the factor on the Cycle bounds. That changes nothing in normal weeks: at 50 % volatility the program holds 0.25 times the account and the bound is 1.5, so only a factor below 0.16 would have done anything (E15). On the size it always acts.

1. **Down at once, up slowly.** If `f_s` is lower than at the last decision and the position is larger than the new aim, the sleeve goes to the aim in one step, on the same path as Step 9's THROTTLED cut (origin `brake`). This comes **before** the deadband, so a small step down (1.0 to 0.94) also counts. A higher factor uses the deadband and the normal half of the gap per day. Worked example: `code/brakes.py` (E24).
2. **When.** The decision must come after the evaluation it uses: with any calculated value `decision_time_utc` is 00:45 or later (`decision-before-evaluation`). The first fill in replays stays 01:00.
3. **When the answer is missing** (no block in the bundle, `ref1_brakes` empty, or no answer for the last closed day): the last factor stays and nothing is bought (`brake-missing`). Sales that the aim itself asks for go on, for example when the sleeve's own lane turns down. Nothing is sold *because* a feed broke.
   After 72 hours the lowest factor of the brake applies (`brake-expired`). For real money, if a later decision ever allows a brake there, at most 24 hours.
4. **After a restart** the program reads the last evaluation row and its own ledger. Every decision row stores the last valid factor **and the time of the evaluation it came from**; the 72 hours count from that time. So a restart in the middle of an outage cannot set the clock back (E24: 100 hours without an answer, a restart before every decision, the same orders).
   **An outage of Binance is the likely case,** because the lanes read who bought from Binance while orders go to Hyperliquid. Binance is *not* added to Step 9's `required_feeds`: a missing required feed closes every position after 300 seconds, and a brake may not do that. The rules above apply, and the gate tests exactly this outage (V-G16).
5. The allocator's other rules, the firewall and the kill switches do not change. `SnapshotProvider.direction(t)` returns the same shape for both sources: read in the same process in the dry run, over HTTP in the decision bundle on testnet, in the shadow and on the laptop (section (d)). And every decision records source, factor, evaluation time and the aim without the brake.

### What it adds, and what it costs

- A sleeve already goes flat when its own lane does. So a brake only adds the opinion of the *other* lanes, and in our made-up markets that was worth 0.16 in Sharpe ratio at best (E23, E26). That is why the campaign tests it on the sleeves themselves (T5).
- If the lanes carry no information, a brake halves the return and takes a third off the deepest fall (E18).
- It trades. On BTC and ETH since 2020 the states' own rule changes its factor on 68 to 81 days a year, the plain sum on 48 or 49, the 200-day average on 5 to 9. If all sleeves carry it, its trades cost about 0.4, 0.5 and 0.1 % of the account a year at 50 % volatility, and up to 0.9 % when the program holds more.
  With lanes read every 4 hours, as the owner's own states are, the first two cost about 0.6 and 0.7 %, at most 1.2 % (E22).
- The shadow reports weekly how often the brake changed an order and what its own trades cost. Above 1 % of the account a year the owner decides again.

### Two sources side by side

For the 42 days of the shadow, both kinds of reading run next to each other. That shows how often hand and rules differ, and what the difference would have cost. It is the evidence for a later decision about calculated readings with real money, which is not part of this step.

Not taken from the research: faster buying in RG1 (adjustment 0.65 to 1.0). Step 9 moves half of the gap a day in both directions; a faster start is a change of the size rule and would need its own trial.

---

## (j) Decision text: D-52 (approved by the owner on 23-12-26)

> ### D-52 Calculated direction readings beside confirmed ones
> - **Decision:**
>   1. The site may calculate direction readings from the owner's saved rules, every 4 hours. They are stored apart and always called "calculated". They never create, change or replace a confirmation, and `history.sqlite3` never receives one.
>   2. **This amends D-34.** In the direction area of `/`, a calculated balance and reading may stand beside the confirmed one, and there is a fifth lane, Fast, that is only calculated.
>   3. **This amends D-2, for that area only.** The words Bullish, Neutral and Bearish may also be used there for a calculated reading. They stay in the two files that may hold them today; the readout and the editor receive them from there.
>   4. No overall reading, no count of lanes that agree and no name of a state appears on any monitoring page. States, results per state and the screener's associations appear only on `/research/direction` (D-40).
>   5. The order program may use calculated readings in the dry run, on testnet and in the shadow, and there a brake only with a strategy with which it passed its test. Real money uses confirmed readings and no brake until a separate decision.
>   6. A brake may only lower exposure. A market state may never raise it, also not after a passed test, without a separate decision.
>   7. A new live input is a reviewed source definition in the repository. Nothing from a research page reaches the model unless the owner saves it.
>   8. The calculations have one switch. Switched off, the page shows confirmed readings only. The listed sources do not hang on that switch, so a confirmed reading never disappears with it.
> - **Stays as it is:** D-33 (the Perp hand-over holds confirmed models only), D-40, D-41, D-42, D-44, and D-51 with rule 7.
> - **Alternatives:** only as a backtest (the owner cannot see where rules and hand differ); accepting suggestions automatically (a confirmation would lose its meaning); nothing (no automatic model is possible).
> - **Status:** approved by the owner on 23-12-26 (V-Q1, A). In the governance file since 23-12-26, together with the changes of (m).

r1 said that D-2 stays as it is. That was wrong: a reading that nobody confirmed, on a monitoring page, is exactly what D-2 is about (reviewer 1).

**Guards that are touched**

| Guard | Change |
|---|---|
| `test_perp_label_scope.py` | None. Its two lists stay; new web files hold none of the words, not even in a comment |
| `test_freshness_coverage_guards.py`, `test_p0_guards.py` | The new datasets get their registry rows. Their count of database openers does not rise: this step opens no new database. The new store uses `cache.cache_root()`, `cache._validate_external_root` and `cache._atomic_*`: no `parents[2]`, no `cache.CACHE_ROOT`, no raw `os.replace` or `.to_parquet` |
| `test_systemd_units_guard.py` (ops) | One rule more: no unit of the order program or the worker may bind `state/direction_computed/` |
| `pair_trading/no_verdict.py` | None. The new answers get a test of their own on field names and values (V-G13) |
| `test_tooling_isolation.py` | None. V-G2 brings its own import test |
| Request budget, `sources.json` | One new host with its own row and its terms line: `eapi.binance.com` |

---

## (k) From the research: what is taken, changed and left

| # | Insight or proposal | Verdict | Where, or why not |
|---|---|---|---|
| 1 | 81 combinations starve every sample | **Taken,** confirmed twice | (b) E2, E3 |
| 2 | Seven fixed states, by reasoning and not by data | **Taken** as a language, map redrawn | (e) |
| 2b | A strategy for each state | **Tested** on two kinds of strategy with the rule that carries the information; **shown** for every strategy per state; no switching by state name without a passed test | (g) T4 to T7, (e) table |
| 3 | Shrinkage 60/40 as "Empirical Bayes" | **Only shown,** never used to choose | (e) |
| 4 | Count every test of a state in one ledger | **Taken;** Step 6 does it | (g) |
| 5 | A specialist needs 30 separate episodes | **Taken** as a figure: days and separate stretches side by side | (e) |
| 6 | A margin before switching strategy; a floor outside its state | **Not needed:** nothing switches. A brake lowers or it does not | (i) |
| 7 | Jump model as stabiliser | **Not now:** needs scikit-learn, notices changes two weeks late, no crypto evidence. "The lower of the last two" does the job | (e) |
| 8 | Two clocks, slow lanes hold still | **Taken,** 4 hours instead of 15 minutes, and a trial of 4-hourly decisions | (d), (g) K |
| 9 | Store intraday bars before they vanish | **Checked:** most can be fetched later; what cannot is captured first | (c) |
| 10 | Socket for order book and liquidations | **Later,** on the laptop, each with a hypothesis. Depth is in the archive anyway | (c) |
| 11 | Binance's archive for years of flow and open interest | **Taken;** its best practical find | (c) |
| 12 | Open interest is not a direction; count coins | **Taken,** confirmed | (b), (d) |
| 13 | A flush of open interest as a reset | **One registered trial.** The cited authors call it "a lean, not a rule" | (e) H-V-FLUSH |
| 14 | Range-based volatility | Exists in Step 2 | |
| 15 | One force per input, no copies of price | **Taken:** a reason per source, overlap warning | (f), (h) |
| 16 | Rank correlation, distance correlation, mutual information, clusters | **Taken** through Step 7, with the level that noise reaches | (f) |
| 17 | Rank by relevance over redundancy | **Not taken:** explodes near zero | (f) |
| 18 | Limits at the 25th and 75th percentile | **On request,** with the consequence stated | (h) |
| 19 | Upside jumps should not shrink a position | **Taken** as trial C1, rescaled and judged at equal risk. It softens bad months by 15 to 29 % and raises good ones by −1 to +4 % | (g), E25 |
| 20 | Trailing exit, adding to winners | **Taken** as C2 and C3, in Step D's form | (g) |
| 21 | Channel ensemble | **Taken** as the base of campaign C and as one `mtf` input | (g), (f) |
| 22 | Liquidation arithmetic | Right, and already in Step 5. It argues for *less* leverage than the research proposes | (b), Annex |
| 23 | 3.0 to 4.5x in the best state, altcoins at 2 to 3x | **Not now** | Annex, V-Q3a |
| 24 | US shares when crypto falls | **Described, not traded.** What the S&P 500, the Nasdaq-100 and cash did in each state stands on the research page. A test is impossible (E27). VIX against its 3-month index is an input. A broker: not now | (e), (f), Annex |
| 25 | No share perps on Hyperliquid overnight | Already so (D-42) | |
| 26 | Leader-long recipe | **Kept** as H-V-LEAD with entry conditions | (e) |
| 27 | Evolutionary search for Step 8A | **Not here.** Tested on Chinese shares; belongs to Step 8A. The AI gets nothing from campaign T, because its days overlap the sealed ones | (g) |
| 28 | Meta-labeller | **Exists:** Step 11, from 100 closed trades on. r1 said the opposite | F14 |
| 29 | Faster buying in the best state | **Not taken;** needs its own trial | (i) |
| 30 | Astrolabe, readout line, draft, histogram | **Taken,** in the engraved look | (h), V-Q5 |
| 31 | Needle with a total, seal of agreement, state on `/` | **Not taken** (D-2, D-34) | (h) |
| 32 | Command palette for inputs | **Taken** as one entry in Step 4's palette | (h) |
| 33 | Decay per state | **Later,** with Step 11's monitors, once a state is used | |
| 34 | Report skew, tail ratio, surge capture | **Taken,** always with the losing side beside it | (g) |

The research's own lists (G-1 to G-6, O-D1 to O-D6, D-G1 to D-G10) were answered line by line in r1; that table is in the package (`sources/step-V-r1.md`, section (k)). Changed since: G-1 also gets the trial of 4-hourly decisions; D-G3 is enforced by Step 11 at 1.0x, not by Step 9.

---

## (l) Place in the build order, and what it costs

A new step in seven pieces beside the main line, in **two blocks**. One big step at the end would be too late: the instrument must exist before Step Q measures the home page, and option prices are lost every day.

| Phase | Row | Needs | PRs | Content |
|---|---|---|---|---|
| **Block 1, the core** | | **The owner's go to build** | **13** | |
| V-0a | Any time after the go | Terms line (V-Q4) | 1 | Capture of option prices |
| V-0 | 2, with Step 1 and MF-1b | Step 1's writer, R1 | 2 | Hourly Binance dataset; FRED ids, two MF fields, 15-minute bars |
| V-1 | 5, beside Step 6 | Step 5, V-0 | 5 | `accept`, profile, map; fast lane and its settings; live job, files, API, switch; **list of sources and `direction_sources`**; replay and the page shell |
| V-2 | 6, beside Step 7 | V-1; Step Q's early part | 5 | Dial; list, readout, bad days; draft and compare; distribution; picker and preview |
| **Block 2, the tests** | | **A second go, after 60 days of live history** | **7** | |
| V-3 | 7, beside Step 8 | Step 7 | 2 | Screener per lane; its table |
| V-4 | 7, after V-3 | Steps 5 and 6, MF-4 and MF stage 1 (for T6) | 4 | Rules and panel; book and report; ledger kind and registration; page with the table per state |
| V-5 | 7, beside Step 10 | Step 9, V-1 | 1 | `lane_source`, `profile_id`, their refusals and the side-by-side report |

Only after a reason: 1 PR for the tested brake if T5 passes.

**20 PRs, and at most 1 more.** Seven of the 20 touch files of other steps (V-0 two, V-1 one, V-3 one, V-4 two, V-5 one). No row waits for Step V, but it takes building time that the other rows could use.

**Why two blocks.** The third reviewer would keep V-0a to V-2 and postpone the rest until there is live history and a strategy worth braking. That is right about the order: the core answers the owner's daily question and is useful without the rest. But the campaigns themselves need no live history, only Steps 5 and 6 and MF. So they wait for a second go, not for an event that may never come.
At that go the owner has seen 60 days of states and of hand against rules, and can lock the map.

Every phase is useful by itself, and the owner can stop after each one. **If block 2 gets too much, cut in this order:** campaign K, V-5, campaign C, the per-lane screener. Campaign T stays longest.

---

## (m) What changes in the approved specs

**Applied on all spec branches on 23-12-26** (handover section 16 says where). Size: S a few lines, M a section.

| Spec | Change | Size |
|---|---|---|
| Governance | D-52; one sentence each in D-2 and D-34 that points to it | S |
| Handover | Section 2: the rows of (l). Section 4: the answers of (q). Section 7: "calculated" and "confirmed" are never the same word | S |
| Step 1 | "Who opens what" gets a row `state/direction_computed/`: `mysite-api` only, for its two jobs and its routes. Not the worker, not the order program. A second row `research/direction/`: written by the worker, read by the API. The two jobs read the lake read-only under the shared gate, and `direction_state` reads the direction history through `direction.snapshot()` | M |
| Ops (laptop) | Directory list: `/var/lib/my_site/state/direction_computed` (`mysite:mysite`, 2750) and `/var/lib/my_site/research/direction` (as its parent, 2770, files 0660 through the worker's UMask 0007). Both in the backup. One rule in `test_systemd_units_guard.py`: no unit of the order program or the worker binds the first | S |
| Step 1 A3, MF | The rows of (c): one new dataset, nine FRED ids (three of them with V-4), the business-day ones with the carry rule of (f), 15-minute bars for three coins, two more fields in `lake_xv_binance_usdm` | M |
| Step 2 | One new `feature` op, `channel_share` (the ensemble of (g) as a number from 0 to 1). `direction` stays out of the catalog | S |
| Step 4 | One entry in the site palette while the editor is open: "Add an input" | S |
| Step 5 | `lanes.py` imports `direction_state.accept` instead of its own rule. New kind `trend_book` in its own folder, as MF-4 did | M |
| Step 6 | The new kind in the ledger; Holm's correction and the equal-risk test for its campaigns; a run of another kind stays refused | M |
| Step 7 | Screener: `lane`, the rule of 100 independent periods, one correction over the whole run at 5 % with all allowed shifts, range as a target, the words of (f). `release_business_daily` also for the new FRED ids. The class must give the same values as the rule already built in `direction_sources`. The DSL gets **no** state and nothing from campaign T | M |
| Step 8, 8A | Tab `/research/direction`. The AI does not see states, the table per state or any result of campaign T, neither as a building block nor in a prompt | S |
| MF | Its rules for M2's long leg are importable from `trend/panel.py`, so that T6 uses the same code | S |
| Step 9 | Two fields, `lane_source` and `profile_id`, the translation of statuses in (i), and the codes `computed-not-allowed-live`, `computed-unavailable`, `profile-mismatch`, `decision-before-evaluation`. **Only if a brake is built:** the field `brake`, the line after step 2, origin `brake`, the last valid factor and its time in every decision row, and the codes `factor-range`, `brake-missing`, `brake-expired`. Binance does not join `required_feeds` | M |
| Step 10 | The shadow runs both sources side by side. Its site data, evaluation rows included, comes over HTTP as today | S |
| Step 11 | The live rule set refuses the fields. The decision part of `exec_feed.py` carries the block `direction_computed` exactly as in (i), `null` when the switch is off; the shadow of Step 10 needs it too, so it comes with V-5 | M |
| Step Q | Home row: the instrument is V-2's; HOM-03 and HOM-04 are closed there; one budget file more; `/research/direction` in the table of questions | S |
| Step R | Classes for the new series (section (c)); `direction_state`, `direction_sources` and the option capture in the list of feeds | S |

---

## (n) Files

**New, Python:** `api/analytics/direction_state/{__init__,accept,fast,state,profile}.py` and `state_map_v2.json`; `api/analytics/trend_rules.py`; `api/analytics/backtest/trend/{__init__,spec,panel,book,report}.py` and `constants.json`; `api/data/{direction_computed_store,binance_option_marks_adapter,binance_usdm_xv_hourly_adapter}.py`; `api/data/direction_source_list.json`; `api/models/{direction_computed,research_direction}.py`; `api/routers/research_direction.py`.
**New, web:** `web/components/direction/{DirectionReadout,DirectionInputLimits,DirectionInputPicker}.tsx`; `web/app/research/direction/page.tsx`; `web/components/research/{DirectionStates,TrendCampaigns}.tsx`; `web/e2e/direction-instrument.spec.ts`; `web/e2e/budgets/research-direction.json`. Tests beside each.

**Changed:** `api/routers/direction.py`; `api/main.py` and the page-router contracts (one router more); `api/analytics/direction_sources.py` (reads the list after today's sources, never fails on a missing file); the health line in `snapshot()` of `api/analytics/direction.py` (counts the 26 when no model is saved, section (d)); `api/data/{dataset_registry,supervisor_adapters}.py`; `web/components/direction/{DirectionWorkbench,DirectionDial,DirectionConfigEditor}.tsx`; `web/lib/{api,types}/direction.ts`; the `direction-*` rules in `web/app/globals.css` (no new colour). Files of other steps as in (m). Storage follows the guards of (j): folder and writes only through `api/data/cache.py`.

**Not touched:** `api/data/direction_store.py`; `evaluate`, `_suggest`, `_binding` and `mutate` in `api/analytics/direction.py`; `api/models/direction.py`; `api/analytics/perp/**`; the two label lists; every Pair Trading and Narrative file; the opener pins.

**Not in this step:** exposure above the rule set; altcoins, shares, shorts; decisions faster than 4 hours; a socket; scikit-learn or `jumpmodels`; a language model that sees states; messages when a reading changes; changes to Perp models; a score, a rank or a total on any monitoring page.

---

## (o) Hard Exit Gate

Every gate has a planted mistake that must make it fail.

| Gate | Passes when | Planted mistake |
|---|---|---|
| V-G1 One function | Live job, replay, preview and Step 5 give identical lanes, byte for byte, for 90 days of fixtures with every status word. `accept.py` is the only place with the rule (AST test) | A copy of the rule in `lanes.py` |
| V-G2 Confirmed untouched | No Step V code changes the sha256 of `history.sqlite3` in any test or browser run. `direction_state` itself imports no store and no scikit-learn, and names `mutate` nowhere | A call to `mutate('confirm', …)` |
| V-G3 Old confirmations survive | With the source list added, every existing source keeps id, token and version for fixed data; an older history evaluates the same | A changed label in an old source |
| V-G4 No look ahead | Changing any bar, feed row or vintage after `t₀` changes no evaluation at or before `t₀`, live and in the replay. For every evaluation since the start, the replay gives the same row as the live job, or the difference is listed with a late arrival as its cause | A 4-hour bar that is still forming; a replay that reads by date instead of by arrival |
| V-G5 Off-switch | `direction_state` on or off: `GET /api/direction` differs in nothing but its time stamp, also with a **confirmed listed source** in the model (one of the new FRED series, so the gate can be passed in full at the end of V-1); while the list is empty it equals the answer from before Step V. Off: `computed` answers `enabled: false`, no Fast row, no open mark, no file of that job changes in 24 hours. On again: the first evaluation is RG0, the second is normal. `sources.json` missing, broken or old: the page still answers | A job that keeps writing; `sources.json` written by the switched-off job; a listed source removed from the list |
| V-G6 Complete map | 81 combinations, one state each, equal to the pinned file. Each lane missing in turn gives RG0. None of the 216 single steps up gives a worse state | Two rules in the wrong order |
| V-G7 The state that counts | Random series: a worse answer counts at once, a better one after two, a gap gives RG0, and starting at any row gives the same tail | A counter in memory; "worse" by state number |
| V-G8 Data | 20 days of overlap between archive and REST within 0.1 %; checksums checked; open interest is in coins; a missing day stays empty; `audit_batch` runs with the named class. A made-up business-day series gives no "late" on any weekend or US holiday from 2010 to 2030, and the value of a closed week never changes | A swapped column; a filled gap; dollars |
| V-G9 Option capture | 14 days on the PC: at least 82 of 84 captures present, the others explained; no file is ever written twice; yearly size estimated and under 150 MB; no key in any request | An overwritten file |
| V-G10 Screener | 300 runs with 50 unrelated inputs: at most 8 % name anything. A planted link of 0.15 at 1 day is found in at least 75 %. Cycle and HTF never get a verdict; distance correlation and mutual information never get a word | Plain p-values (names too much); Benjamini-Hochberg with 200 shifts (finds nothing) |
| V-G11 Campaign engine | The worked examples of `code/trend_convex.py` and `code/brakes.py` agree to 1e-12, with these four among them: a gap down below the stop on the day of the add buys nothing; after a gap up the stop stands at the average price really paid; a breakout with a long wick that closes below its own stop gives no entry; the total position never passes 1.0. A combination that section (g) does not name is refused. Every trial is in the ledger before its result can be read. **A copy of C0 at 1.4 times the size is judged "not better"** | The raw difference in return; √2 left out; the stop at the first entry instead of the average price |
| V-G12 The tests can pass and can fail | Before any real run both decision paths run on 300 made-up histories. **T:** question 1 passes in at most 5 % without trends and in at least 80 % with strong ones; question 3 for momentum in at most 5 % without trends and in at least 40 % when strong trends are common to all coins. **C, "kept for its shape":** an element with a planted true cost of 0.10 passes in at most 10 %, one without a cost in at least 20 %. The share on patternless prices is printed beside every verdict | r1's rule, which could never pass; r2's margin of 0.25, which passes 57 % of elements that cost 0.10 |
| V-G13 Home | Budgets of (h) at three widths in both palettes. Each of the ten bad days is a fixture with its text and its drawing. A calculated reading alone never draws a filled mark. No name of a state, count or total in any answer of `/api/direction*`. On `/research/direction` (V-4) every cell of the table per state shows counts, then the interval, then the smaller mean; under 10 stretches only the counts | "3 of 5 lanes bullish" in the readout; a late input that is drawn; a cell that starts with the mean |
| V-G14 Colours | Per palette and for three kinds of colour blindness, every pair of meanings is at least 12 apart (OKLab × 100), or it is on the list of four pairs that differ in form and in words | A late ring drawn like a bearish one |
| V-G15 Editor | By keyboard alone: add an input, set limits, preview, compare, save. Closing changes nothing, a preview stores nothing. The list of confirmations that will be lost equals what the server then drops. A lane that cannot be calculated is named with its input | A changed limit that keeps its confirmation |
| V-G16 Order program | `computed` is refused with real money at approval, at arm and at a decision, each checked alone. Neither the order program nor the worker can open `state/direction_computed/` on Linux; evaluation rows arrive over HTTP and fit the schema of (i). **Block `null`, too old, broken or with another `profile_id`:** a `computed` rule set buys nothing and winds down by Step 9's rules, never on confirmed readings; a `confirmed` rule set gives byte for byte the same orders with and without the block. **If a brake is built, also:** refused with real money in the same three places; a factor above 1 is refused; a lower factor goes in one step also inside the deadband, a higher one in halves. **Missing: nothing is bought; sales the aim itself asks for go on;** after 72 hours the lowest factor. An outage of Binance for 100 hours with a restart before every decision gives the same orders as without restarts and never reaches Tier 2 | `computed` accepted at arm; a silent fall back to confirmed readings; a broken block that stops a `confirmed` decision; the factor on the bound instead of on the size; a clock that starts again after a restart; Binance in `required_feeds` |
| V-G17 In use | 30 days on the PC: all 180 evaluations present or explained. The page lists where hand and rules differed, and how often RG0 came from which lane. The owner reads the list | One evaluation removed from the file |

---

## (p) How strong the evidence is

- **Strong:** facts about our code (read at f6bd9a94) and the approved specs; the map (all combinations counted); the arithmetic of stops, size and liquidation; what Binance's archive holds (downloaded and read).
- **Good:** open interest, breakout and drawdown counts, occurrence of the states with stand-in lanes. They cover one or two market cycles.
- **Indicative:** all made-up markets (E2, E17 to E20, E23, E25, E26, E29). They rest on our assumptions about how prices trend. E2 and r1's reading of it were partly unfair to the research; section (b) says where.
- **Not checked:** the full text of the channel paper; whether the PC can reach the option address; the research's figures on shares; the owner's own configuration, which we did not read.
- **Numbers of the research that held:** contrast ratios, liquidation distances, open interest in dollars against coins, the 5,000-candle limit, the collapse of the 81-state approach.

**What can pass, and when**

| Test | Chance to pass | Earliest |
|---|---|---|
| T, question 1: the lanes know something, 20 coins | 28 % if prices trend weakly, 67 % in the middle, 94 % if strongly; 1 % if not | With V-4; stage 2 needs data to the freeze date only |
| T, question 2: the states' own rule beats the plain sum | 1 to 7 % | same |
| T, question 3, sleeves of the order program | 3 to 11 % | same |
| T, question 3, long side of momentum | 9 to 61 % if coins trend together, 4 to 7 % if each has its own trend | same, after MF stage 1 |
| C: "better" for any element | 0 to 7 % | same |
| C: "kept for its shape" (a preference, no evidence) | C1 28 to 52 %, C3 26 to 61 %, C2 2 to 9 % | same |
| K: 4-hourly decisions | 80 % if the true gain in Sharpe ratio is 0.26 (`fast_states`) or 0.45 (`lane_sum`) | same |
| Screener: a real link of 0.10, of 0.15 | 32 %, 84 % per run | V-3 |
| US shares against cash in RG6 | 11 to 13 % for a gain of 7 % a year | never in useful time |
| H-V-SKEW | unknown | 12 months after V-0a starts |
| What the long lanes add to the states | cannot be shown: 29 stretches in six years | never |

---

## (q) Questions for the owner, answered

**The owner answered all seven with A on 23-12-26 and confirmed all six defaults.** The other options stay in the table, so that a later reader sees what was not chosen.

| # | Question | **A (chosen)** | B | C |
|---|---|---|---|---|
| V-Q1 | May the site calculate readings by itself? (D-52) | Yes: beside yours on Home, in research, in the dry run, on testnet and in the shadow. Real money keeps your confirmed ones | Only in research | No |
| V-Q2 | What may a market state do? | A description, with a table of every tested strategy per state. A brake only with a strategy with which it passed its test. Never raise | As A, and in the dry run also your own table per state, marked as not tested (1 pull request more) | A description only; no brake, also not after a pass |
| V-Q3a | Real leverage above 1x, altcoins, a broker for shares? | Not now. The Annex says when to look again | Write that decision now, with its conditions | Drop for good |
| V-Q3b | US shares in the research? | Yes, as a description per state, from free FRED data. No rule and no test, because a test cannot answer it | No shares at all | |
| V-Q4 | Start storing option prices right after your go? One public Binance address, no key, 30 to 60 MB a year | Yes. Every month without it is lost. Two things come first in its PLAN: a probe from the PC, and the terms line of `eapi.binance.com` | Later, with the rest | **Answered 25-12-26: yes.** Probe passed; terms line approved for private research only (V-0a) |
| V-Q5 | Which instrument? Both show the same, see `mock/` | The engraved look: closer to the astrolabe of your research | The plain look | Keep today's dial |
| V-Q6 | When is it built? | The core first (13 pull requests). Then a second go from you, after 60 days of live history, for the tests (7) | All seven pieces with one go, as their rows come up | One step after Step 11 |

**Defaults, confirmed:**
- **V-Q7:** the long direction is up only when Cycle *and* HTF are up. The other rule ("no objection": one up, the other not down) makes it up 56 % of the time instead of 47 %. The replay shows both before you lock the map.
- The fast lane and the states move every 4 hours, not every 15 minutes.
- Example sets come without limits.
- No messages when a lane or a state changes. Possible later: at most one line a day through the existing alerts.
- The states are those of BTC. The reference lanes of campaign T are each coin's own.
- An element "kept for its shape" may cost up to 0.10 in Sharpe ratio; less cannot be told apart from zero with this much history.

---

## (r) What the last review answered

The eight points that r3 asked a reviewer to attack, and how they ended. Details in `review/verdicts_review-4_23-12-26.md`.

| Point | Answer | In r3.1 |
|---|---|---|
| Are the five refusals proven? | Yes, all five | Unchanged |
| "Kept for its shape" with a margin of 0.10 | Honest enough, because it is called a preference and the share on patternless prices stands beside it | Unchanged |
| Can one know beforehand which market is real? | Yes, from how coins move together | With 30-day moves, not daily ones (E29) |
| Will a reader choose by the table per state? | Yes, people do. So show the doubt first | New order in a cell, (e) |
| Two folders and HTTP | Clean; name the payload | Payload in (i) |
| The off-switch | Closed, once `direction_sources` is in the core | Moved to V-1 |
| `timed(child)` | One look too many | Dropped |
| Does the core need something from block 2? | Only the list of sources | Moved to V-1 |

**What comes next.** (1) The changes of (m) in the approved set, in the thread that owns it. (2) The owner's go to build. Then a PLAN per phase, starting with V-0a. Neither has started.

---

## Annex: a later decision on leverage, altcoins and shares

Not part of this step. Step D and the research worked out facts that would otherwise have to be found again.

**When to look again.** All of these: Step 11 has finished its first tranche with real money without an incident; the tests of `api/execution/` are measured (D-51 rule 7); one strategy has passed Step 6's gate on Hyperliquid data; the kill switches have been worked out again for the new size (today: 2 % a day throttles, 4 % a day or 10 % from the top closes everything). At 4.5x a stop 10.5 % away costs 47 % of the account, at 3x 31 %. Then a new decision with a limit in dollars.

**Leverage on Hyperliquid** (checked, X1 and E8)
- A long with isolated margin is liquidated at `entry × (1 − 1/L) / (1 − m)`, `m` = 1 / (2 × highest leverage of the coin): 1.25 % for BTC, 2 % for ETH, 2.5 % for SOL. That is −32.5 % at 3x and −21.2 % at 4.5x for BTC.
- Step D's limits: at least 2.5 daily ranges between entry and liquidation; the stop never closer than 3.5 % above the liquidation price; the stop is raised and confirmed before anything is added. In Step 10 a rejected stop order closes everything, so that order needs its own rule.
- Funding comes out of the margin every hour. Step D blocks new positions above 75 % a year (0.00856 % an hour) or when 72 hours of funding would take more than 3 % of the margin.
- Without a stop, 7 % of all 30-day windows would have liquidated BTC at 3x and 20 % at 4.5x; for SOL 25 and 45 %.

**Altcoins:** only after MF stage 2 and with H-V-LEAD registered. Hyperliquid's own depth per coin must be measured first (the impact spread is archived since 21-12-26).

**US shares through a broker** (from the research and Step D, **not checked by us**)
- A second venue means a second account, ledger, tax file and set of kill switches. `mysite-exec` may reach only Hyperliquid, Telegram and the laptop (D-42).
- EU rules (PRIIPs) block private buyers from US funds such as SPY and QQQ; the Irish versions (CSPX, CSNDX, IB01 for short US government bonds) are open. SPY, QQQ and VIX then serve as signals only.
- Their entry rule: SPY above its 200-day average, VIX below its 3-month index, and the high-yield spread up by less than 0.75 points in 20 days; else cash.
- The trading library's broker adapter is said to refuse `post_only` and `reduce_only`, to accept only day, good-till-cancelled, immediate and at-the-close orders, and to need a client id that is not a multiple of 1,000.

---

## Sources

Read on 22 and 23-12-26. **Code:** `api/analytics/{direction,direction_sources}.py`, `api/data/{direction_store,hl_archive,dataset_registry,supervisor_adapters}.py`, `api/models/direction.py`, `api/routers/direction.py`, `web/components/direction/*`, `web/app/globals.css`, the guards in `api/tests/tooling_guards/`. **Specs:** the r7 set, the second spec, r1, r2, r3. **Outside:**
- Hyperliquid: [limits](https://hyperliquid.gitbook.io/hyperliquid-docs/for-developers/api/rate-limits-and-user-limits), [margin tiers](https://hyperliquid.gitbook.io/hyperliquid-docs/trading/margin-tiers), [liquidations](https://hyperliquid.gitbook.io/hyperliquid-docs/trading/liquidations), [funding](https://hyperliquid.gitbook.io/hyperliquid-docs/trading/funding), [subscriptions](https://hyperliquid.gitbook.io/hyperliquid-docs/for-developers/api/websocket/subscriptions)
- Binance: [option mark price](https://developers.binance.com/docs/derivatives/options-trading/market-data/Option-Mark-Price), [liquidation stream](https://developers.binance.com/docs/derivatives/usds-margined-futures/websocket-market-streams/All-Market-Liquidation-Order-Streams), [public data](https://github.com/binance/binance-public-data/)
- Bybit: [all liquidations](https://bybit-exchange.github.io/docs/v5/websocket/public/all-liquidation). Deribit: [membership terms](https://support.deribit.com/hc/en-us/articles/25944532191645-Deribit-Exchange-Membership-Terms-Deribit-FZE), [volatility index](https://docs.deribit.com/api-reference/market-data/public-get_volatility_index_data)
- FRED: [high-yield spread](https://fred.stlouisfed.org/series/BAMLH0A0HYM2/analysis-correlation-spy-vol), [VXVCLS](https://fred.stlouisfed.org/series/VXVCLS), [BAA10Y](https://fred.stlouisfed.org/series/BAA10Y), [SP500](https://fred.stlouisfed.org/series/sp500), [NASDAQ100](https://fred.stlouisfed.org/series/NASDAQ100), [DTB3](https://fred.stlouisfed.org/series/dtb3)
- Statistics: [Ledoit and Wolf 2008](https://ideas.repec.org/a/eee/empfin/v15y2008i5p850-859.html), [Barroso and Detzel](https://ideas.repec.org/a/eee/jfinec/v140y2021i3p744-767.html), [downside volatility](https://www.lehigh.edu/~xuy219/research/Downside.pdf), [jump model](https://arxiv.org/html/2402.05272v3), [jumpmodels package](https://pypi.org/project/jumpmodels)
- [MarketTrace on open interest](https://markettrace.ai/blog/open-interest-analysis), [channel ensemble](https://concretumgroup.com/catching-crypto-trends-a-tactical-approach-for-bitcoin-and-altcoins/), [QuantaAlpha](https://arxiv.org/abs/2602.07085), [IBKR on US funds](https://www.interactivebrokers.com/support/faq/content/options-eea-uk-retail-clients-691845113)
